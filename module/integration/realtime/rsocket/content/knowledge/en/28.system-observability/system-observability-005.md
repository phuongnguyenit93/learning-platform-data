# Integrating Micrometer and Application Monitoring Tools

An RSocket application can keep many connections and streams open for long periods. Logging only when errors occur is not enough to tell where the system is slowing down, whether an instance is overloaded, whether clients are reconnecting repeatedly, or whether streams are being cancelled before completion. Micrometer provides a unified metrics API for applications to record counts, durations, sizes, and resource states; Spring Boot Actuator exposes those figures via management endpoints; Prometheus and Grafana collect, query, visualize, and alert on them.

System observability should combine three signals:

- **Metrics:** system-wide trends and severity, such as p95 latency, open connections, or error rates.
- **Logs:** specific events with context, such as a connection closed by peer timeout or a rejected request.
- **Traces:** the path of a single request across a Gateway, RSocket services, and downstream dependencies.

Micrometer is a metrics facade, not a storage or dashboarding system. `MeterRegistry` records meters; a registry implementation such as Prometheus determines how metrics are exported. For tracing, Micrometer Observation/Tracing provides the API and integrates with backends such as OpenTelemetry, Zipkin, or Jaeger.

## 1. Observability Architecture for an RSocket Application

A typical monitoring pipeline:

```mermaid
flowchart LR
    A[RSocket server/client] --> B[Micrometer meters]
    A --> C[Micrometer Observation]
    B --> D[MeterRegistry]
    C --> E[Tracing bridge]
    D --> F[Actuator metrics endpoint]
    F --> G[Prometheus]
    E --> H[OTel Collector / tracing backend]
    G --> I[Grafana dashboards and alerts]
    H --> I
    A --> J[Structured application logs]
    J --> I
```

Metrics show overall trends; traces and logs help diagnose the root cause of a specific request. Do not try to turn metrics into logs by adding connection IDs or user IDs as tags, because cardinality can grow unboundedly.

## 2. Adding Micrometer and Spring Boot Actuator

With Gradle, add Actuator and the registry for your collection system. Example using Prometheus:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Spring Boot dependency management should manage the Micrometer version compatible with your Spring Boot line. Avoid pinning a different Micrometer version manually unless you have verified compatibility.

Actuator provides endpoints such as health, info, metrics, and prometheus. Example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: ${spring.application.name}
    distribution:
      percentiles-histogram:
        rsocket.server.requests: true
```

`/actuator/prometheus` exports metrics in Prometheus format when the registry dependency is present. The `metrics` endpoint lets you inspect a specific meter during troubleshooting. Exposure configuration only decides which endpoints are published over the web; it does not secure them. Restrict access with network policies, authentication, and authorization. Never expose sensitive metrics or configuration to the public Internet.

If the RSocket server runs on a separate TCP port, Actuator HTTP endpoints are still typically served via the management web server. Configure ports, ingress, and firewalls for management endpoints independently from the RSocket port.

## 3. Micrometer Meter Types

Micrometer provides core meter types:

| Meter | Measures | Examples in RSocket |
|---|---|---|
| `Counter` | Monotonically increasing total events | Reconnects, authorization denials, cancelled streams |
| `Timer` | Execution count and duration | Request-response latency, connect duration, discovery refresh |
| `Gauge` | Value at the time of observation | Active connections, active streams, queue depth |
| `DistributionSummary` | Distribution of non-time values | Payload size, batch item counts |
| `LongTaskTimer` | Elapsed duration and count of long-running active tasks | Request-stream or request-channel lifetimes |
| `FunctionCounter` / `FunctionTimer` | Reads cumulative counts or times from an existing object | Task totals or timings from external libraries |

Prefer `Timer` over manually creating both a counter and a gauge for the same request. A Timer already supplies count and total time, and can export histograms or percentiles depending on the registry. Gauge fits current state, not historical cumulative event counts.

## 4. Metric Naming and Low-Cardinality Tags

Metric names should describe what is measured and use consistent units. Examples:

- `rsocket.server.requests` — duration and count of server-handled requests.
- `rsocket.client.connect` — time to open a connection.
- `rsocket.connections.active` — currently active connections.
- `rsocket.streams.active` — currently open streams.
- `rsocket.payload.size` — payload size in bytes.
- `rsocket.reconnects` — number of reconnects.
- `rsocket.authorization.denied` — number of denied authorizations.
- `rsocket.discovery.refresh` — time spent refreshing the instance list.

Tags are classification dimensions on a meter. Use a finite, stable value set:

| Recommended Tag | Examples |
|---|---|
| `route` | `devices.status`, `telemetry.watch` |
| `interaction` | `request-response`, `request-stream`, `request-channel`, `fire-and-forget` |
| `transport` | `tcp`, `websocket` |
| `outcome` | `success`, `error`, `cancelled` |
| `service` | `device-service`, `telemetry-service` |
| `exception` | Normalized exception class name or bounded error category |

Do not use values that vary per request as tags:

- User ID, tenant ID, device ID, or order ID.
- Connection ID, stream ID, trace ID, or correlation ID.
- Full URLs, cursors, tokens, exception messages, or query strings.
- Arbitrary client-supplied payload fields.

Each tag combination creates a distinct time series. Attaching unique IDs per connection or event causes series counts to scale with request volume, exhausting Prometheus memory, CPU, and storage. Put detailed IDs into structured logs or traces instead of metric labels.

## 5. Recording a Timer for Request-Response

A request-response typically produces one outcome or one error. You can measure the time from when the publisher is subscribed to until complete/error/cancel using `Timer.Sample`:

```java
import java.util.function.Supplier;

@Component
public class RSocketRequestMetrics {
    private final MeterRegistry registry;

    public RSocketRequestMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> Mono<T> measureRequestResponse(
            String route,
            Supplier<Mono<T>> resultSupplier) {

        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);
            return resultSupplier.get().doFinally(signal -> {
                String outcome = switch (signal) {
                    case ON_COMPLETE -> "success";
                    case ON_ERROR -> "error";
                    case CANCEL -> "cancelled";
                    default -> "other";
                };

                sample.stop(Timer.builder("rsocket.server.requests")
                    .description("RSocket server request duration")
                    .tag("route", route)
                    .tag("interaction", "request-response")
                    .tag("outcome", outcome)
                    .register(registry));
            });
        });
    }
}
```

`Mono.defer` creates a sample per subscription, avoiding sharing a single sample if the publisher is subscribed to multiple times. `doFinally` runs once when the subscription terminates, capturing complete, error, and cancel. In real code, pass only routes from a defined allowlist rather than arbitrary client-supplied strings.

Handlers can use this wrapper:

```java
@MessageMapping("devices.status")
public Mono<DeviceStatus> status(@Payload DeviceQuery query) {
    return metrics.measureRequestResponse(
        "devices.status",
        () -> deviceService.getStatus(query.deviceId()));
}
```

If you need to distinguish empty completions from responses carrying data, add an outcome at the result-handling layer or use a dedicated business metric. `ON_COMPLETE` only indicates the publisher finished normally; it does not assert that the response contained an element.

## 6. Measuring Connections and Session Lifecycles

For long-lived connections, track:

- Currently active connections.
- Total connections opened successfully and failed.
- Handshake/setup duration.
- Connections closed normally, by peer, by timeout, or by transport error.
- Protocol resume successes/failures and reconnects creating new sessions.
- Connections draining during shutdown or rollouts.

A Gauge can read from a state counter updated along the lifecycle:

```java
@Component
public class RSocketConnectionMetrics {
    private final AtomicInteger activeConnections = new AtomicInteger();
    private final Counter opened;
    private final Counter closed;

    public RSocketConnectionMetrics(MeterRegistry registry) {
        Gauge.builder("rsocket.connections.active",
                activeConnections, AtomicInteger::get)
            .description("Active RSocket connections")
            .register(registry);

        opened = Counter.builder("rsocket.connections.opened")
            .register(registry);
        closed = Counter.builder("rsocket.connections.closed")
            .register(registry);
    }

    public void onConnected() {
        activeConnections.incrementAndGet();
        opened.increment();
    }

    public void onClosed() {
        activeConnections.updateAndGet(value -> Math.max(0, value - 1));
        closed.increment();
    }
}
```

This is an illustrative component; the lifecycle owner must call `onConnected()` once when a connection is accepted and `onClosed()` once when the connection ends. If callbacks can fire multiple times, guard with connection state so the gauge is not decremented twice. Keep a strong reference from the Gauge to the `AtomicInteger` throughout the bean's lifetime.

Do not monitor connection count alone. One connection can carry many streams and vastly different traffic from another; combine active streams, request rates, and byte rates.

## 7. Measuring Request-Stream and Request-Channel

Streams usually live longer than request-responses. A regular timer records only when the stream finishes; to see how many streams are currently open and how long they have been running, use `LongTaskTimer` or an active stream gauge.

Example measuring request-stream lifetime:

```java
public Flux<TelemetryPoint> measureStream(
        Flux<TelemetryPoint> source) {

    return Flux.defer(() -> {
        LongTaskTimer.Sample sample = LongTaskTimer
            .builder("rsocket.streams.duration")
            .tag("route", "telemetry.watch")
            .tag("interaction", "request-stream")
            .register(registry)
            .start();

        return source
            .doOnNext(point -> emittedEvents.increment())
            .doFinally(signal -> sample.stop());
    });
}
```

This snippet assumes `registry` and `emittedEvents` are injected/initialized on the component. Each subscription gets a `LongTaskTimer.Sample`; `doFinally` stops the sample on complete, error, or cancel. Route/interaction tags use finite values.

For request-channel, separate inbound and outbound payload counts:

- `rsocket.channel.messages.in` — payloads sent by the client.
- `rsocket.channel.messages.out` — payloads emitted by the server.
- `rsocket.channels.active` — currently active channels.
- `rsocket.channels.duration` — channel lifetime.
- `rsocket.channels.cancelled` — cancelled channels.

Do not merge both directions into one counter if you need to diagnose producer/consumer speed mismatches. Demand and backpressure can be observed through Reactor/transport instrumentation if available; without reliable hooks, do not infer demand counts from emitted payloads.

## 8. Fire-and-Forget and the Meaning of Completion

With fire-and-forget, client-side completion typically only means the send operation completed at the API/transport boundary as defined. It does not prove the server committed to a database or a downstream consumer finished processing.

Measure separately:

- Client publish attempts and send failures.
- Server payloads received and handler execution outcomes.
- Business commands accepted, committed, rejected, or failed.
- Outbox backlog and consumer lag if commands are forwarded to a broker.

Do not name a client metric `commands.committed` if the client only knows its send publisher completed. Metrics must reflect the exact boundary where the event is observed.

## 9. Tracking Payload Size and Traffic

`DistributionSummary` is suited for recording payload size distributions:

```java
DistributionSummary payloadSize = DistributionSummary.builder(
        "rsocket.payload.size")
    .baseUnit("bytes")
    .tag("route", "telemetry.ingest")
    .tag("direction", "inbound")
    .register(registry);

payloadSize.record(payloadBytes);
```

You can record inbound/outbound bytes, payloads per stream, batch sizes, and limit violations. Capture byte counts at a boundary where they can be measured accurately; Java object size does not necessarily equal serialized bytes or wire bytes.

Do not put actual payloads into tags or metrics. For sensitive data, record only sizes and normalized content types. Payload limits must be enforced at the transport/decoder/application layer; metrics only provide visibility and do not replace validation.

## 10. Micrometer Observation and Tracing

Metrics aggregate across many requests; tracing follows the path of an individual request across components. Micrometer Observation provides a unified API for creating observations and can feed configured metrics/tracing handlers.

An observation should carry low-cardinality key values such as:

- `rsocket.route=devices.status`
- `rsocket.interaction=request-response`
- `rsocket.transport=tcp`
- `outcome=success`

High-cardinality values such as trace ID, connection ID, or resource ID can be useful in traces/logs, but should not become metric labels. Separate low-cardinality and high-cardinality values according to Micrometer Observation conventions.

Spring Boot may auto-configure certain observations for supported components depending on version and dependencies. Do not assume every RSocket handler, custom requester, or transport automatically creates spans. Verify actual instrumentation and add observations at application boundaries for critical routes.

In reactive pipelines, never use a synchronous wrapper that calls `.block()` just to create a span. Use Reactor/Spring-compatible instrumentation and ensure Observation/trace context propagates via Reactor Context across scheduler switches. When implementing observation lifecycles manually, create one observation per subscription and stop it on complete/error/cancel, verifying scope/context propagation for your Micrometer version.

## 11. Propagating Trace Context over RSocket

A request may travel from an HTTP Gateway to an RSocket service and then call other services. For continuous traces, trace context must be injected into metadata when sending and extracted on the receiving side.

W3C Trace Context commonly uses values such as `traceparent` and `tracestate`. However, RSocket does not automatically translate metadata into HTTP headers. You must configure a propagation mechanism or metadata convention tailored to your RSocket requester/responder.

Logical flow example:

1. Gateway receives an HTTP request and creates/continues a trace.
2. RSocket client injects trace context into the request's metadata.
3. RSocket server extracts metadata and continues the trace inside the handler.
4. Downstream services propagate context according to their respective protocols.
5. Logs record trace ID/span ID integrated with the logging context.

Do not blindly forward all baggage or user data in metadata if unnecessary. Never place bearer tokens, passwords, or personal data in trace attributes. Trace context arrives over the network and must be size-limited, validated at trust boundaries per policy, and never used in place of authentication.

## 12. Choosing a Tracing Backend and Exporter

Micrometer Tracing integrates with corresponding bridges and exporters. A common deployment stack:

| Component | Role |
|---|---|
| Micrometer Observation | Creates observations at the application boundary |
| Micrometer Tracing bridge | Connects the tracing API to implementations like OpenTelemetry or Brave |
| OTLP exporter | Sends traces to a collector/backend over OpenTelemetry Protocol |
| OpenTelemetry Collector | Receives, processes, samples/routes, and exports telemetry |
| Jaeger, Tempo, or Zipkin | Stores and queries traces depending on the stack |
| Prometheus | Collects metrics |
| Grafana | Dashboards and alerting over metrics/traces/logs by datasource |

You do not need to deploy every tool at once. Choose backends matching your existing infrastructure and retention policies. Configure controlled sampling so trace volume does not grow indefinitely; retain higher sampling rates for errors or critical routes if your platform supports tail-based sampling.

## 13. Prometheus Scraping and Grafana Dashboards

Prometheus periodically scrapes the `/actuator/prometheus` endpoint. Abbreviated example configuration:

```yaml
scrape_configs:
  - job_name: device-gateway
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - device-gateway-1.internal:8081
          - device-gateway-2.internal:8081
```

In Kubernetes, use Prometheus service discovery instead of static target lists. Management ports and endpoints should be exposed only over a dedicated monitoring network path.

An RSocket dashboard should cover:

- Request rate, error rate, and p50/p95/p99 latency by route/interaction.
- Active connections, active streams, and active channels.
- Setup/connect duration, reconnect/resume counts, and connection close reasons.
- Payload bytes, payload size distribution, and bidirectional channel message rates.
- Discovery refreshes, ready endpoint count, pool size, and connection failures.
- Scheduler queues, worker utilization, event-loop delay, and blocking detection if instrumented.
- JVM heap, non-heap/direct memory, GC pauses, thread counts, and CPU.
- Downstream dependency latency, pool saturation, and circuit breaker state.

Dashboards must allow drilling down from the overall service to routes and instances without introducing high-cardinality metric labels. Use logs/traces to locate a specific connection or request.

## 14. Designing Alerts Around SLIs/SLOs

Do not alert merely because a counter increments. Define SLIs aligned with business needs:

| SLI | Question | Example Alert |
|---|---|---|
| Availability | What ratio of valid requests complete successfully? | Error ratio exceeds threshold over a sufficient window |
| Latency | How long do request-responses take? | p95/p99 exceeds SLO |
| Stream health | Are streams failing or cancelling abnormally? | Sudden spike in stream error/cancel ratio |
| Connection health | Are clients reconnecting repeatedly? | Reconnect rate or setup failures rising |
| Capacity | Are pools/queues nearing exhaustion? | Active connections, workers, or queues hitting thresholds |
| Freshness | Are consumers keeping up with realtime data? | Event lag or oldest item age exceeding limits |

Specific thresholds must be grounded in your system's SLOs and baselines. A cancelled stream can be normal when a user leaves a screen; distinguish intentional cancellations from transport failures. Likewise, normal connection closes during deployments should not trigger outage pages.

Prioritize alerting on user-impacting symptoms: error ratios, latency, stream freshness, and zero ready endpoints. Cause-based alerts such as GC pauses, scheduler saturation, or discovery failures aid investigation and should be tied to impact severity.

## 15. Combining Metrics, Logs, and Traces

All three signals should share context:

| Signal | Should Contain | Should Not Contain |
|---|---|---|
| Metrics | Route, interaction, transport, outcome, service | User ID, trace ID, connection ID, raw payload |
| Structured logs | Timestamp, route, connection ID if needed, trace ID, error class, state transition | Tokens, passwords, private keys, secret payloads |
| Traces | Span operation, route, dependency, duration, status, context propagation | Secrets, unnecessary personal data, full payloads |

Logs can carry connection IDs to investigate a session; traces link spans belonging to the same request. Metrics must keep low-cardinality tags. Enforce retention policies and expirations for correlation IDs.

When an error occurs, a typical investigation workflow is:

1. Dashboards identify which route/instance shows elevated errors or latency.
2. Select the time range and inspect a failing trace.
3. The trace reveals whether time was spent in the RSocket handler or a downstream dependency.
4. Structured logs show connection state, close reason, and normalized business context.
5. Scheduler/JVM/network metrics pinpoint resource bottlenecks.

## 16. Securing Monitoring Endpoints

Actuator and Prometheus endpoints can expose topology, routes, dependencies, exceptions, or internal state. You must:

- Expose only required endpoints, typically health/metrics/prometheus per operational needs.
- Restrict management ports via private networks, firewalls, or service accounts.
- Protect endpoints with Spring Security if reachable from untrusted networks.
- Avoid exposing `env`, `configprops`, `heapdump`, `threaddump`, or sensitive endpoints unless explicitly needed and strictly controlled.
- Never put secrets or payloads into tags, logs, or trace attributes.
- Configure retention, RBAC, and auditing for monitoring systems.

Even public health endpoints should return minimal details. Never expose internal hostnames, detailed credential statuses, or stack traces to external callers.

## 17. Testing Metrics and Instrumentation

Use `SimpleMeterRegistry` to unit test meter recording without running Prometheus:

```java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
RSocketRequestMetrics metrics = new RSocketRequestMetrics(registry);

StepVerifier.create(metrics.measureRequestResponse(
        "devices.status", () -> Mono.just("ok")))
    .expectNextCount(1)
    .verifyComplete();

Timer timer = registry.find("rsocket.server.requests")
    .tag("route", "devices.status")
    .tag("interaction", "request-response")
    .tag("outcome", "success")
    .timer();

assertThat(timer).isNotNull();
assertThat(timer.count()).isEqualTo(1);
```

This illustrative test verifies that a successful subscription records a timer. A production test suite should also cover error, cancel, empty completion, multiple subscriptions, and ensuring tags do not grow with dynamic IDs.

Integration tests should verify:

1. `/actuator/prometheus` returns metrics properly when the registry is configured.
2. Meters have names, units, and tags following conventions.
3. Request-response records timers on success/error/cancel.
4. Streams/channels increment and decrement active counts per lifecycle.
5. Fire-and-forget client completion is not misrecorded as a business commit.
6. Connection open/close never drives gauges negative or leaves them leaking upward.
7. Observation/tracing context propagates across RSocket metadata and reactive schedulers.
8. Metric tags contain no user IDs, connection IDs, or trace IDs.
9. Monitoring endpoints deny unauthorized callers.
10. Sampling and exporter failures do not break business flows.

## 18. Common Mistakes

- Logging without metrics for latency, errors, and active resources.
- Adding user/device/connection IDs to tags, causing cardinality explosion.
- Using a Gauge for cumulative event totals instead of a Counter.
- Timing publisher creation instead of actual subscription execution.
- Using a plain Timer for long-lived streams without tracking open stream counts.
- Recording fire-and-forget send completion as if the server committed business state.
- Assuming Spring Boot automatically instruments every RSocket handler and custom requester.
- Assuming HTTP trace context automatically becomes RSocket metadata.
- Failing to distinguish normal stream cancellations from errors.
- Exposing Actuator metrics or management endpoints without access restrictions.
- Creating a new metric per dynamic ID or exception message.
- Enabling histograms on too many meters/tags without accounting for storage cost.

## 19. Design Rules

1. Use Micrometer `MeterRegistry` as the unified metrics API.
2. Use Counter for events, Timer for latency, Gauge for current state, DistributionSummary for sizes, and LongTaskTimer for long-lived streams.
3. Measure RSocket across connections, routes, interactions, outcomes, payloads, and reconnects.
4. Keep tags low-cardinality; place detailed IDs in logs/traces.
5. Enable Actuator and the appropriate registry exporter; secure management endpoints.
6. Use Observation/Tracing at application boundaries and verify context propagation through RSocket metadata.
7. Never assume every RSocket path is auto-instrumented; add intentional instrumentation.
8. Distinguish send completion, handler completion, and business commit.
9. Use Prometheus for scraping, Grafana for dashboards/alerts, and a tracing backend for per-request investigation.
10. Test meter lifecycles, cardinality, endpoint security, and instrumentation overhead.

Micrometer enables RSocket applications to record metrics through a consistent API; Actuator exposes the data; Prometheus scrapes it; Grafana visualizes and alerts on it. When metrics are paired with Observation/Tracing and structured logs, operations teams can trace service-level symptoms down to the exact route, connection, and dependency causing trouble. The key is measuring at accurate business boundaries, controlling cardinality, and securing monitoring endpoints so telemetry delivers insight without adding operational risk.
