# Distinguishing Connection, Interaction Stream, Payload, and Business Metrics

RSocket supports long-lived connections, multiplexing multiple interactions, and bidirectional data exchange. When a dashboard only displays total request counts or error rates, operators find it difficult to determine whether the issue lies in the connection, a specific stream, an oversized payload, or the underlying business logic.

To properly observe an RSocket system, metrics must be separated into four layers:

1. **Connection:** the state and lifecycle of the TCP/WebSocket/RSocket session.
2. **Interaction and stream:** each request-response, fire-and-forget, request-stream, or request-channel.
3. **Payload:** size, codec, MIME type, and data conversion errors.
4. **Business:** the outcome and latency of business operations such as creating an order, updating a device, or processing an event.

The four layers are interconnected, yet they answer different questions. A successfully opened connection does not mean requests are processed successfully; a fast request response does not mean the business operation has committed; a small payload does not guarantee valid data. Observability requires combining metrics, logs, and traces to move from symptom to root cause.

## 1. Why Separate the Four Layers?

Suppose a dashboard reports a drop in the request success rate. There can be many causes:

- Connections are closing repeatedly due to proxy timeouts or unstable networks.
- SETUP succeeds, but the route handler is slow.
- A request-stream is buffering too many elements.
- Large JSON payloads make decoding CPU-intensive.
- A business service is waiting on a database or downstream API.
- The handler returns a successful response, but the business transaction is rolled back afterward.

If there is only a single aggregate metric such as requests_total, these cases are easily conflated. Each layer needs its own metrics and a bounded set of classification dimensions.

| Layer | Primary Question | Example Metrics |
|---|---|---|
| Connection | How many sessions are currently open? Are disconnects happening frequently? | Active connections, setup failures, connection duration |
| Interaction/stream | Which route is slow or failing? Which stream was cancelled? | Interaction rate, duration, active streams, cancellation |
| Payload | Is data too large or failing to decode? | Data bytes, metadata bytes, encode/decode failures |
| Business | Are users able to complete their tasks? | Orders accepted, commands rejected, processing lag |

## 2. Four-Layer Observability Architecture

~~~mermaid
flowchart TD
    A[Browser / Service Peer] --> B[Transport: TCP / WebSocket]
    B --> C[RSocket Connection / SETUP]
    C --> D[Interaction: RR / FNF / Stream / Channel]
    D --> E[Payload: Data + Metadata + Codec]
    E --> F[Business Handler / Domain Service]
    F --> G[Database / Broker / Downstream]
    B -.-> M1[Connection metrics]
    D -.-> M2[Interaction and stream metrics]
    E -.-> M3[Payload metrics]
    F -.-> M4[Business metrics]
    M1 --> O[Micrometer / OpenTelemetry]
    M2 --> O
    M3 --> O
    M4 --> O
    O --> P[Prometheus / OTLP / Dashboard]
~~~

Instrumentation points should be placed close to where the meaning of the data can be determined:

- The transport/connection layer knows about connection opens, closes, and transport errors.
- The RSocket interaction layer knows the interaction type, route, and stream lifecycle.
- The codec or payload boundary knows the actual byte count and encode/decode errors.
- The domain service knows whether an order is accepted, rejected, or committed.

Do not infer business metrics from transport state. For example, a client successfully sending a fire-and-forget does not prove the server persisted the command.

## 3. Metrics, Logs, and Traces Complement Each Other

The three observability signals serve different purposes:

| Signal | Used to Answer | Characteristics |
|---|---|---|
| Metrics | What is increasing, decreasing, or exceeding thresholds? | Aggregated, lightweight, suitable for dashboards and alerts |
| Logs | What specific event occurred? | Detailed context, requires filtering and data protection |
| Traces | Which components did an interaction traverse and where was it slow? | Follows execution path across services |

For example:

- Metrics show that the p95 of route orders.find increased from 80 ms to 900 ms.
- A trace shows that most of the time was spent in a database query.
- A log with a correlation ID shows which deployment and partition the request belonged to.

Do not log entire payloads as a substitute for metrics or traces. Payloads may contain personal data, tokens, or sensitive business information.

## 4. Connection Layer: Observing Session Lifecycle

Connection metrics describe the state of the transport and RSocket session. You should track:

| Metric | Type | Meaning |
|---|---|---|
| rsocket.connections.active | Gauge | Number of currently open connections |
| rsocket.connections.opened | Counter | Total opened connections |
| rsocket.connections.closed | Counter | Total closed connections |
| rsocket.setup.accepted | Counter | Accepted SETUP frames |
| rsocket.setup.rejected | Counter | Rejected SETUP frames |
| rsocket.connection.duration | Timer | Connection lifetime |
| rsocket.connection.errors | Counter | Transport/session errors |
| rsocket.connection.reconnects | Counter | Number of client reconnects |
| rsocket.connection.keepalive.timeouts | Counter | Number of keepalive timeouts |

Useful classification dimensions may include transport (tcp/websocket), outcome (accepted/rejected), close reason (normal/timeout/error), and service role. Use fixed values; do not use socket addresses or session IDs as metric tags.

### Active Connections vs. Connections Opened

- Active connections represent the current number of sessions, so use a Gauge.
- Opened/closed are cumulative events, so use a Counter.
- Connection duration is a lifetime distribution, so use a Timer.

A server may have 5,000 connections opened in an hour but only 300 active connections at the current moment. You cannot use total opened connections to infer current active load.

### Example: Registering a Gauge and Counter

~~~java
@Component
public class RSocketConnectionMetrics {

    private final AtomicInteger active = new AtomicInteger();
    private final Counter opened;
    private final Counter closed;

    public RSocketConnectionMetrics(MeterRegistry registry) {
        Gauge.builder(
                "rsocket.connections.active",
                active,
                AtomicInteger::get)
            .description("Active RSocket connections")
            .register(registry);

        this.opened = Counter.builder("rsocket.connections.opened")
            .description("Total opened RSocket connections")
            .register(registry);

        this.closed = Counter.builder("rsocket.connections.closed")
            .description("Total closed RSocket connections")
            .register(registry);
    }

    public void onOpen() {
        active.incrementAndGet();
        opened.increment();
    }

    public void onClose() {
        active.updateAndGet(value -> Math.max(0, value - 1));
        closed.increment();
    }
}
~~~

This is an illustrative counter at the application boundary. In a real application, call onOpen/onClose from the lifecycle callback of the transport or RSocket session and ensure each connection increments/decrements exactly once, even when an error occurs during SETUP.

If a process has multiple instances, each instance has its own Gauge. Dashboards aggregate by summing across active instances; do not sum absolute Counter values across restarts—use rate/increase instead.

## 5. Interaction Layer: Measuring Each Request Type

RSocket has four primary interaction models:

- **Request-response:** one request, at most one response.
- **Fire-and-forget:** one request, no response payload.
- **Request-stream:** one initial request, multiple responses.
- **Request-channel:** both directions can transmit streams.

Measure separately by interaction type and stable route:

| Metric | Meaning |
|---|---|
| rsocket.interactions | Number of started interactions |
| rsocket.interaction.duration | Interaction processing duration |
| rsocket.interactions.errors | Number of interactions ending in error |
| rsocket.streams.active | Number of active streams |
| rsocket.streams.cancelled | Number of cancelled streams |
| rsocket.streams.completed | Number of completed streams |
| rsocket.stream.items.in | Number of inbound item payloads |
| rsocket.stream.items.out | Number of outbound item payloads |
| rsocket.flow_control.request_n.frames | Number of observed REQUEST_N frames |
| rsocket.flow_control.demand.items | Total demand units in the initial request and subsequent REQUEST_N frames |

Initial demand is carried in the frame that opens an interaction such as REQUEST_STREAM or REQUEST_CHANNEL; REQUEST_N is the frame that grants additional demand afterward. If instrumenting at the protocol layer, separate the frame count from total demand units to see how many credit updates the consumer sent and how many items were requested.

Do not conflate interaction counts with payload counts. A single request-stream is one interaction, yet it can emit millions of payloads. A request-channel can have thousands of items in both directions.

### Measuring Duration for Request-Response

~~~java
@Component
public class OrderHandlerMetrics {

    private final MeterRegistry registry;
    private final OrderService orderService;

    public OrderHandlerMetrics(
            MeterRegistry registry,
            OrderService orderService) {
        this.registry = registry;
        this.orderService = orderService;
    }

    public Mono<OrderView> find(FindOrderRequest request) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);

            return orderService.find(request.orderId())
                .doFinally(signal -> {
                    String outcome = switch (signal) {
                        case ON_COMPLETE -> "success";
                        case ON_ERROR -> "error";
                        case CANCEL -> "cancelled";
                        default -> "other";
                    };

                    Timer timer = Timer.builder("rsocket.interaction.duration")
                        .description("RSocket request-response duration")
                        .tag("route", "orders.find")
                        .tag("interaction", "request-response")
                        .tag("outcome", outcome)
                        .register(registry);

                    sample.stop(timer);
                });
        });
    }
}
~~~

In production code, choose a consistent way to record Timers. The example above illustrates Timer.Sample so the outcome is determined only when the interaction ends; you can write this more concisely with a pre-registered Timer and call sample.stop(timer). Do not create an extra Counter just to count the same events already recorded by the Timer, because a Timer already includes a count.

For request-stream, measure at least two distinct durations:

- Time to first response: from opening the stream until the first payload.
- Stream lifetime: from opening until complete, error, or cancel.

A 30-minute stream can be completely normal; if you only look at total duration, a dashboard will confuse a healthy stream with a hung request. Track time to first payload, inter-arrival time, and emission progress. A Timer records duration when an interaction finishes; a LongTaskTimer is suitable for observing the current duration of streams/connections that are still running.

## 6. Tracking Active Streams and Cancellation

Stream metrics help answer:

- How many streams are currently active?
- Which streams have not emitted data for a long time?
- How many times have consumers cancelled streams?
- Does a route have unusually many long-lived streams?
- When a client disconnects, is the publisher cancelled and cleaned up?

Example Gauge for active streams:

~~~java
@Component
public class StreamMetrics {

    private final AtomicInteger activeStreams = new AtomicInteger();

    public StreamMetrics(MeterRegistry registry) {
        Gauge.builder(
                "rsocket.streams.active",
                activeStreams,
                AtomicInteger::get)
            .register(registry);
    }

    public <T> Flux<T> track(Flux<T> source) {
        return Flux.defer(() -> {
            activeStreams.incrementAndGet();

            return source.doFinally(signal ->
                activeStreams.decrementAndGet());
        });
    }
}
~~~

Use Flux.defer to increment the gauge per subscription rather than when creating the publisher. doFinally is invoked on complete, error, or cancel, so it decrements the gauge in all terminal branches.

Do not use a Gauge for the total number of streams opened over the entire process lifetime. That is a Counter. A Gauge must reflect the current value.

## 7. Payload Layer: Observing Size and Codecs

Payload metrics describe data size and conversion capability, not business meaning.

Metrics to consider:

| Metric | Type | Meaning |
|---|---|---|
| rsocket.payload.data.size | DistributionSummary | Distribution of data size in bytes |
| rsocket.payload.metadata.size | DistributionSummary | Distribution of metadata size |
| rsocket.payload.encode.errors | Counter | Serialization errors |
| rsocket.payload.decode.errors | Counter | Deserialization errors |
| rsocket.payload.rejected | Counter | Payloads rejected due to limits |
| rsocket.payload.codec.duration | Timer | Encode/decode duration |
| rsocket.payload.content_type | Bounded tag | Normalized MIME type |

Size should be measured in actual encoded bytes if evaluating network and allocator impact. Do not use String.length() or object.toString().length() as wire payload size, as they do not reflect UTF-8 bytes, binary encoding, or framing overhead.

### DistributionSummary Example

~~~java
@Component
public class PayloadMetrics {

    private final DistributionSummary dataSize;
    private final DistributionSummary metadataSize;

    public PayloadMetrics(MeterRegistry registry) {
        this.dataSize = DistributionSummary
            .builder("rsocket.payload.data.size")
            .baseUnit("bytes")
            .description("Encoded RSocket data payload size")
            .register(registry);

        this.metadataSize = DistributionSummary
            .builder("rsocket.payload.metadata.size")
            .baseUnit("bytes")
            .description("Encoded RSocket metadata size")
            .register(registry);
    }

    public void recordDataBytes(int bytes) {
        dataSize.record(bytes);
    }

    public void recordMetadataBytes(int bytes) {
        metadataSize.record(bytes);
    }
}
~~~

DistributionSummary is appropriate for numeric values such as payload size. Timer is appropriate for durations. Both provide a count, so you do not need a duplicate counter for the same measurement.

### Do Not Log Payload Contents by Default

To investigate decode errors, log the MIME type, codec, normalized route, byte size, and error type. Avoid logging tokens, passwords, personal information, or full payloads. If content debugging is necessary, use controlled sampling, redaction, and short retention.

## 8. Business Layer: Measuring Outcomes Users Actually Care About

Business metrics answer whether the system completed the work. They are recorded at the domain/service boundary once the business outcome has been determined.

Examples:

| Metric | Meaning |
|---|---|
| orders.accepted | Number of accepted orders |
| orders.rejected | Number of rejected orders |
| orders.processed.duration | Order processing time |
| commands.executed | Number of executed commands |
| commands.failed | Number of failed commands |
| events.duplicates | Number of duplicate events dropped |
| events.gaps | Number of sequence gaps detected |
| events.consumer.lag | Processing lag relative to the producer |
| devices.online | Number of devices online by business state |

Example recording an order outcome:

~~~java
// This method resides in a bean with MeterRegistry injected.
public Mono<OrderResult> createOrder(CreateOrderCommand command) {
    return orderService.create(command)
        .doOnNext(result -> {
            Counter.builder("orders.completed")
                .tag("outcome", result.accepted()
                    ? "accepted" : "rejected")
                .register(meterRegistry)
                .increment();
        });
}
~~~

The orders.completed metric only increments when the service emits a result. If confirmation of a database commit is required, record the metric after the commit boundary or from a committed event/outbox. Do not increment an accepted metric merely because a handler received the request.

Business metrics require consistent definitions. For example, a “successful order” might mean accepted, paid, fulfilled, or delivered; these states should not be collapsed into a single ambiguous metric.

## 9. Do Not Confuse Transport Success with Business Success

A request can pass through the following states:

~~~text
WebSocket connected
    -> RSocket SETUP accepted
        -> route authorized
            -> payload decoded
                -> handler invoked
                    -> domain validation passed
                        -> database committed
                            -> business result emitted
~~~

Each step can succeed or fail independently.

| Observation | What It Proves | What It Does Not Prove |
|---|---|---|
| WebSocket open | Transport handshake succeeded | RSocket SETUP or authentication succeeded |
| SETUP accepted | RSocket session established | User is authorized to call every route |
| Request frame received | Server received the interaction | Payload decoding or business handler succeeded |
| Response emitted | Responder emitted a response | External side effects committed if response was emitted prematurely |
| FNF send completed | Client completed the protocol send API | Server processed it durably |
| Business committed event | Domain transaction committed per contract | Client definitely received the response |

When designing dashboards, display these layers side by side to pinpoint failure boundaries.

## 10. Core Metrics with Micrometer

Spring Boot Actuator provides Micrometer infrastructure and auto-configuration for registries added to the classpath. Commonly used meter types:

| Meter | When to Use |
|---|---|
| Counter | Counting cumulative events such as setup failures or decode errors |
| Gauge | Current values such as active connections, active streams, or queue depth |
| Timer | Duration and occurrence count of interactions |
| DistributionSummary | Distribution of non-time values such as payload bytes |
| LongTaskTimer | Tracking current duration and count of long-running tasks/streams |

Do not increment a Counter by a negative value or use a Gauge for cumulative event totals. For latency, use a Timer instead of computing durations manually and recording them in a DistributionSummary.

### Example: Recording Errors by Fixed Category

~~~java
Counter.builder("rsocket.interactions.errors")
    .tag("route", "orders.find")
    .tag("interaction", "request-response")
    .tag("error.type", "decode")
    .register(meterRegistry)
    .increment();
~~~

The error.type tag value should belong to a finite set such as transport, protocol, authentication, decode, timeout, or business. Do not use error messages or stack traces as tags.

## 11. Observation and Tracing for an Interaction

Micrometer Observation can produce both metrics and spans from a single observation. Spring Boot provides ObservationRegistry and Micrometer Tracing auto-configuration when an appropriate tracer dependency is present.

At the application boundary, create an observation with a stable name and low-cardinality keys such as route template, interaction type, and outcome. In reactive code, the observation must remain active from subscription until the publisher completes, errors, or cancels. Do not synchronously wrap a Mono with Observation.observe(() -> mono) and treat the observation as finished: the supplier only returns the publisher, while the asynchronous work has not yet run or completed. Use instrumentation that supports Reactor/context propagation, or attach lifecycle start/stop hooks to subscription and terminal signals.

The route name should be a stable route template. Do not put orderId into a low-cardinality key, because each order could create a new time series.

Micrometer Observation distinguishes low-cardinality key values used for metrics from high-cardinality key values suitable for traces/spans. Even though traces may include specific IDs for investigation, consider PII, access permissions, and retention before recording them.

If a message ID or connection ID is needed to investigate a specific occurrence, it can be placed in a trace/span or structured log at an appropriate level, while evaluating privacy and storage cost. Do not make them metric tags.

### Trace Propagation over RSocket

To trace across peers, trace context must be propagated and the receiving side configured to extract it. Use instrumentation compatible with your Spring/RSocket version or an explicit metadata convention for W3C trace context.

Do not assume RSocket automatically carries trace context just because the application already has HTTP tracing. Test trace propagation across WebSocket/TCP, request-response, stream, and channel. For long-lived streams, consider one span for the stream lifecycle and separate spans for individual batches/operations instead of creating one giant trace containing every payload.

## 12. Structured Logs and Correlation

Logs should record structured events, for example:

~~~json
{
  "event": "rsocket.interaction.completed",
  "service": "orders",
  "route": "orders.find",
  "interaction": "request-response",
  "outcome": "success",
  "duration_ms": 42,
  "trace_id": "0af7651916cd43dd8448eb211c80319c",
  "stream_id": 7
}
~~~

The example only illustrates a log schema. Stream ID can be helpful for inspecting frames within a connection, but it is not a metric key and has no global meaning. If logging connection ID or principal, protect log access and avoid unnecessary identifying data.

With Micrometer Tracing, Spring Boot can add traceId/spanId to MDC so logs related to the same trace can be searched. Do not log access tokens, cookies, credential metadata, or sensitive payloads.

## 13. Cardinality: Choosing Bounded Tags

A metric can generate many time series across combinations of meter names and tags. If a tag has too many values, Prometheus and the backend will consume excessive memory, CPU, and storage costs.

**Suitable tags:**

- Normalized route template, e.g., orders.find.
- Interaction type: request-response, fire-and-forget, request-stream, request-channel.
- Transport: tcp or websocket.
- Outcome: success, error, cancelled.
- Error type: timeout, decode, auth, protocol.
- Codec/MIME type from an allowlist.
- Deployment/service role if the value set is controlled.

**Should not be used as metric tags:**

- userId, tenantId, orderId, deviceId.
- connectionId, sessionId, Stream ID.
- messageId, traceId, correlationId.
- Raw routes containing dynamic IDs.
- Payloads, exception messages, or URL query strings.

If you need to look up a specific orderId, use controlled traces or logs. Metrics are for aggregate trends, not per-user lookup tools.

## 14. Configuring Spring Boot Actuator and Prometheus

Add Actuator and the Prometheus registry compatible with your project's Spring Boot version. Example endpoint configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        rsocket.interaction.duration: true
~~~

The Prometheus endpoint is typically exposed at /actuator/prometheus when the corresponding registry is present. Expose only necessary endpoints and protect them with network policies or Spring Security; do not leave metrics endpoints public if they reveal operational details.

Spring Boot auto-configures MeterRegistry when a registry implementation is on the classpath. Custom business RSocket metrics still need to be recorded in application code. Do not assume HTTP server metrics fully reflect RSocket interactions.

### Reference PromQL Queries

Interaction error rate over 5 minutes:

~~~promql
sum(rate(rsocket_interactions_errors_total[5m]))
/
sum(rate(rsocket_interactions_total[5m]))
~~~

Total active connections across instances:

~~~promql
sum(rsocket_connections_active)
~~~

p95 latency of request-response by route:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(rsocket_interaction_duration_seconds_bucket{
      interaction="request-response"
    }[5m])
  )
)
~~~

Prometheus exported metric names depend on naming conventions and the registry. Check the actual names at the endpoint before using queries in alerts.

## 15. Four-Layer Dashboard

An operational dashboard should contain four panel groups.

| Group | Recommended Panels |
|---|---|
| Connection | Active connections, setup accepted/rejected, connection duration, disconnect/reconnect rate, keepalive timeouts |
| Interaction | Rate by route/type, p50/p95/p99 duration, error rate, active streams, cancellation, time to first item |
| Payload | Data/metadata bytes p50/p95/max, codec errors, decode duration, rejected oversized payloads |
| Business | Orders accepted/rejected, command success, event processing lag, duplicate/gap count, SLA latency |

Add JVM and dependency panels to explain root causes: heap/direct memory, GC pauses, CPU, thread/event-loop saturation, database pools, downstream latency, and queue depth.

Do not place too many panels at the same level of detail. Start with an overview, then drill down by route, interaction type, and instance.

## 16. SLOs and Alerting

Alerts should be tied to user or business impact rather than a single isolated technical number.

Examples:

| Signal | Reference Alert Condition | Impact to Check |
|---|---|---|
| Setup rejection | Unusual increase compared to baseline | Auth/config/certificate or client rollout |
| Connection churn | Sharp increase in open/close rate | Proxy timeout, network, or reconnect loop |
| Interaction p95 | Continuously exceeding SLO | Slow handler or dependency |
| Stream cancellation | Sudden spike | Client leaving, timeout, or server error |
| Payload decode error | Increasing by codec/version | Incompatible schema or MIME type |
| Active stream/queue | Approaching limits | Slow consumer, leak, or overly fast producer |
| Business rejection | Increasing by business category | Validation, policy, or dependency |
| Event lag/gap | Exceeding SLA threshold | Consumer falling behind or data loss |

Use multi-window alerts or burn-rate alerts for critical SLOs to avoid alerting on short spikes. Separate alerts by impact severity: system-wide connection failures require faster response than an experimental route with few users.

## 17. Incident Analysis from the Outside In

| Symptom | Layer to Inspect First | Investigation Direction |
|---|---|---|
| Many clients cannot connect | Connection | WebSocket upgrade, TCP, TLS, SETUP, proxy |
| Connections are stable but route is slow | Interaction | Handler duration, scheduler, downstream spans |
| Only large payloads fail | Payload | Frame/payload limits, codec, direct memory |
| Response succeeds but order does not complete | Business | Transaction, outbox, async worker, and commit |
| Active streams increase with no new items | Interaction/stream | Source stalled, demand, cancellation, timeout |
| One instance fails more than others | All layers by instance | Deployment, resources, network path, config drift |
| Business lag rises while network is normal | Business | Consumer throughput, database, broker, queue |

Investigation procedure:

1. Identify the start time and affected route.
2. Check whether connections/setup are stable.
3. Check interaction latency and outcomes.
4. Check payload sizes, codecs, and decode errors.
5. Open traces to identify slow dependencies.
6. Check business commits, queue lag, and final outcomes.
7. Correlate logs by trace/correlation ID.

## 18. Common Observability Design Mistakes

- Counting requests without measuring stream lifetime and payload counts.
- Using a Gauge for cumulative event counts instead of a Counter.
- Creating a separate Counter that duplicates the count already provided by a Timer.
- Using userId, orderId, Stream ID, or traceId as metric tags.
- Measuring payload by character count instead of encoded bytes.
- Treating FNF send completion as business acknowledgement.
- Treating SETUP success as authorization for all routes.
- Measuring long stream duration without measuring time to first response.
- Logging only the exception message without route/interaction/outcome.
- Creating overly long traces for multi-hour streams.
- Exposing Actuator/Prometheus endpoints without access control.
- Logging tokens or sensitive payloads.

## 19. Testing Instrumentation

Instrumentation should also be tested to avoid inaccurate metrics or cardinality leaks.

Cases to cover:

1. Opening and closing a connection returns the active gauge to its initial value.
2. Rejected SETUP increments the correct counter.
3. Request-response success/error/cancel records the right outcome.
4. Request-stream complete/error/cancel all decrement the active stream gauge.
5. A stream with multiple payloads increments the payload count while incrementing the interaction count only once.
6. Payload size records actual post-encode bytes.
7. Codec errors are not miscounted as business rejections.
8. Business success is recorded only after commit per contract.
9. Route templates are normalized and contain no dynamic IDs.
10. Trace context propagates across client/server and downstream services.
11. Logs contain no tokens, cookies, or sensitive payloads.
12. Prometheus endpoints are exposed and accessible only per policy.

You can use SimpleMeterRegistry in unit tests to verify increments, gauges, and Timers. Integration tests with real RSocket TCP/WebSocket help verify lifecycle callbacks, stream cancellation, and context propagation.

## 20. Implementation Checklist

- Separated connection, interaction, payload, and business metrics.
- Gauge for active connections and active streams.
- Counter for setup/error/reconnect/duplicate/gap events.
- Timer for interaction latency and business processing time.
- DistributionSummary for payload bytes.
- Separated first-response latency and stream lifetime.
- Bounded tags for route template and interaction type.
- No dynamic IDs or PII used as metric tags.
- Trace propagation and structured log correlation in place.
- Transport success distinguished from business commit.
- Four-layer dashboard and SLO alerts configured.
- Actuator/Prometheus endpoints secured.
- Tests covering success, error, cancel, and cardinality.

## 21. Conclusion

Connection metrics tell you whether RSocket sessions are stable. Interaction metrics tell you how routes and streams are behaving. Payload metrics tell you about data sizes and encode/decode health. Business metrics tell you whether the operations users depend on actually complete.

Combining the four layers with logs and traces pinpoints failures at the exact boundary. Micrometer provides Counter, Gauge, Timer, and DistributionSummary; Spring Boot Actuator provides the metrics export infrastructure, while instrumentation at handlers and domain services must be designed around your application's semantics.

Use low-cardinality tags, keep specific IDs in controlled traces/logs, and clearly define what each metric measures. A strong observability system does not just tell you that an error occurred—it helps answer whether the fault began at the connection, interaction, payload, or business layer and how it affects users.

References:
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot – Metrics and Actuator](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Spring Framework – RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Micrometer – Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer – Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html)
