# Batching and Retrying When Sending Telemetry

## 1. Why Are Batching and Retrying Needed?

In a Spring Boot application using Micrometer Tracing and Spring Modulith, each request or interaction across application modules can produce multiple **spans**. These spans must be exported to an observability system such as OpenTelemetry Collector, Tempo, Jaeger, or a compatible backend so developers can inspect traces.

Sending each span in its own request forces the application to make many small transmissions, increasing network, TLS, serialization, and backend processing overhead. If the backend or network is temporarily unavailable, telemetry data also risks being lost. Two techniques are typically combined:

- **Batching** groups multiple spans into a batch before sending them together, improving transport efficiency and reducing request counts.
- **Retry** reattempts sending after transient failures, helping withstand brief network or receiver interruptions.

In the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module, trace export helps track interactions across application modules, cross-check the module graph, and understand runtime behavior. However, traces are only useful when the collection and export pipeline operates reliably. This lesson focuses on batching, queuing, retries, backpressure, and graceful shutdown in the tracing pipeline.

## 2. Trace Export Pipeline from Application to Backend

A typical pipeline has these components:

```mermaid
flowchart LR
    A[Spring Boot / Spring Modulith] --> B[Micrometer Observation]
    B --> C[Micrometer Tracing / OTel SDK]
    C --> D[BatchSpanProcessor]
    D --> E[OTLP Span Exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Batch / Queue / Retry]
    G --> H[Trace backend]
```

Each component has a distinct responsibility:

| Component | Responsibility | Operational Question |
| --- | --- | --- |
| Instrumentation | Creates spans from HTTP, database, Spring bean, or module entry | Is the operation to be measured instrumented? |
| Sampling | Decides which traces/spans are recorded | Was the trace dropped by the sampling policy? |
| `BatchSpanProcessor` | Buffers spans in the app, queues them, and passes batches to the exporter | Is the queue full or is export slow? |
| OTLP exporter | Serializes and sends span batches over OTLP | Are the endpoint, connection, and response valid? |
| Collector receiver | Receives data from applications | Is the Collector receiving enough spans? |
| Collector processors/exporters | Processes, batches, queues, and sends to the backend | Are queues, retries, and the backend stable? |
| Trace backend | Stores, indexes, and displays traces | Is data accepted, retained, and queryable? |

Not every application needs a Collector; the exporter can send directly to an OTLP-capable backend. A Collector is helpful when you need an intermediate tier to route, filter, batch, retry, or fan out to multiple systems. Whether sending directly or through a Collector, distinguish **SDK batching** from **Collector batching**: they operate at two different layers with separate queues, timeouts, and retries.

## 3. Batching in the Application: `BatchSpanProcessor`

In the OpenTelemetry SDK, `BatchSpanProcessor` is a `SpanProcessor` that places finished spans into a bounded queue. A background worker pulls spans from the queue and passes them to `SpanExporter` in batches.

Conditions that typically trigger an export:

1. Enough spans accumulate to reach the maximum batch size.
2. The periodic export schedule delay elapses.
3. The application calls `forceFlush()` or begins SDK shutdown.

```mermaid
flowchart TD
    A[Span ended] --> B[BatchSpanProcessor queue]
    B --> C{Batch large enough?}
    C -->|Yes| D[Export batch]
    C -->|No| E{Flush schedule reached?}
    E -->|No| B
    E -->|Yes| D
    D --> F[SpanExporter]
```

Key `BatchSpanProcessor` parameters:

| Parameter | Meaning | Effect of Increasing |
| --- | --- | --- |
| `maxQueueSize` | Maximum spans waiting in the queue | Absorbs longer bursts, consumes more memory |
| `maxExportBatchSize` | Maximum spans in one batch | Fewer export calls, larger payload sizes |
| `scheduleDelay` | Maximum wait before a periodic export | Fewer small requests, higher export latency |
| `exporterTimeout` | Maximum duration for one export attempt | Bounds how long the worker waits on the exporter |

The API names here follow the OpenTelemetry Java SDK. Defaults depend on the SDK version; never copy fixed numbers into production without measuring traffic, memory, and latency. `maxExportBatchSize` should not exceed `maxQueueSize`.

### 3.1. What happens when the queue fills up?

The `BatchSpanProcessor` queue is bounded. If span creation rate exceeds export rate for long enough, the queue fills. New spans may then be **dropped** rather than blocking the main business thread indefinitely.

Example:

```text
Span creation rate:   4,000 spans/sec
Export rate:          2,500 spans/sec
Net accumulation:    +1,500 spans/sec into queue
Remaining queue cap: 30,000 spans
Approx. time to fill: 30,000 / 1,500 = 20 seconds
```

This is an illustrative model assuming constant rates. In reality, it depends on batching, exporter latency, worker count, and backend recovery time. Once the queue is full, increasing queue size only delays when drops begin; it does not solve an export throughput lower than span generation throughput.

### 3.2. Balancing batch size and latency

- Large batches reduce per-span overhead but can delay visibility and increase request sizes.
- Small batches send data sooner but generate more requests.
- Short schedule delays make traces appear faster in the backend at the cost of more small batches.
- Large queues absorb brief bursts but increase potential memory usage and shutdown drain time.

Tune parameters to operational needs: real-time dashboards demand lower latency; high-throughput systems may prioritize transport efficiency. Do not optimize request count alone while ignoring trace arrival delay or dropped span rates.

## 4. Example `BatchSpanProcessor` Configuration in the OpenTelemetry SDK

If an application **manages the OpenTelemetry SDK manually**, you can configure the batch processor via the builder API:

```java
import java.time.Duration;

import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

class OpenTelemetrySetup {

    OpenTelemetry create() {
        var exporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://localhost:4317")
            .setTimeout(Duration.ofSeconds(10))
            .build();

        var processor = BatchSpanProcessor.builder(exporter)
            .setMaxQueueSize(4096)
            .setMaxExportBatchSize(512)
            .setScheduleDelay(Duration.ofSeconds(2))
            .setExporterTimeout(Duration.ofSeconds(15))
            .build();

        var tracerProvider = SdkTracerProvider.builder()
            .addSpanProcessor(processor)
            .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();
    }
}
```

This is a standalone example illustrating the SDK API, not a configuration to copy verbatim into a Spring Boot application with auto-configuration enabled. When Spring Boot/Micrometer already creates `OpenTelemetry` and an exporter automatically, creating a second SDK can result in two tracer providers or two parallel export pipelines. In Spring Boot apps, prefer your version's auto-configuration mechanisms; only manage the SDK manually if you intentionally replace the default configuration and understand bean lifecycles.

The example uses OTLP gRPC at `localhost:4317`. With OTLP HTTP/protobuf, the endpoint typically looks like `http://localhost:4318/v1/traces`. Do not mix up HTTP endpoints and gRPC endpoints.

## 5. Retries: Resending on Transient Errors

**Retry** is the action of reattempting an export after encountering an error. In a trace pipeline, retries can exist at multiple layers:

| Layer | Where Retry Occurs | Scope |
| --- | --- | --- |
| OTLP exporter in app | Sending OTLP requests from the process | The current span batch per exporter policy |
| OpenTelemetry Collector exporter | Sending data from Collector to backend | Collector batch/queue |
| Network/proxy infrastructure | May retry connections per configuration | Depends on proxy/load balancer |

For the OTLP exporter, transient errors such as throttling or brief backend unavailability can be retried per exporter rules, typically with increasing backoff and jitter. HTTP status codes commonly treated as retryable include `429`, `502`, `503`, and `504`; for OTLP/gRPC, retries depend on status codes and protocol/implementation rules. Consult the documentation for your exact exporter version rather than assuming all errors are retried.

Configuration errors or invalid payloads are generally not solved by infinite retries:

- Wrong endpoint, DNS failure, or invalid TLS certificate.
- Missing authentication or expired token.
- Backend rejecting data due to incompatible schema/limits.
- Collector not supporting the protocol or encoding the exporter uses.

### 5.1. Exponential backoff and jitter

A common retry policy is exponential backoff:

\[
delay_n = \min(delay_{max}, delay_{initial} \times 2^n)
\]

Then **jitter** is added so clients do not retry simultaneously at the exact same instant. Illustrative example:

| Retry Attempt | Backoff Before Jitter |
| ---: | ---: |
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |

Actual values depend on the exporter and configuration. Retries must have a **time or attempt limit** so batches are not held indefinitely. Once exceeded, the exporter may report an error and that batch's data may be lost at this layer.

### 5.2. Do not retry every error

| Error Group | Example | Appropriate Action |
| --- | --- | --- |
| Transient | `503 Service Unavailable`, `UNAVAILABLE` | Retry with backoff if supported by exporter |
| Rate-limited | `429 Too Many Requests`, resource exhausted | Respect retry policy/`Retry-After` if supported, shed load if needed |
| Flaky network | Connection reset, transient timeout | Bounded retries and monitor queues |
| Static misconfiguration | Wrong endpoint, wrong TLS trust | Fix configuration; constant retries only add load and error logs |
| Unauthorized | `401`, `403` | Fix credentials/authorization; do not retry indefinitely |
| Rejected data | Invalid payload or backend limit | Investigate schema/limits; retries cannot fix invalid data |

Some OTLP responses may be **partial success**, meaning the backend accepted part of the batch and reported the count of rejected spans. This differs from a total network failure; the exporter must follow OTLP semantics and should not blindly resend the entire batch, which could duplicate accepted spans. Inspect rejected spans and error messages from the exporter/backend.

## 6. Configuring Trace Export from Spring Boot to an OTLP Collector

Maven example for Spring Boot 3.x using Micrometer Tracing with OpenTelemetry:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

The Spring Boot dependency management/BOM should manage compatible Spring Boot, Micrometer, and OpenTelemetry versions.

Example `application.yml` using OTLP HTTP:

```yaml
spring:
  application:
    name: shop-app

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
```

`probability: 1.0` is suited for controlled dev/staging testing, not as a default for high-load production. Spring Boot auto-configuration builds the tracing pipeline and exporter from dependencies/configuration; exact batching/retry behavior depends on the OpenTelemetry SDK/exporter and Spring Boot version. Do not assume every `BatchSpanProcessor` parameter has a corresponding Spring Boot property.

When using OTLP gRPC, the endpoint is typically `http://otel-collector:4317` and the transport must be configured according to your Boot version. Do not append `/v1/traces` to a gRPC endpoint.

## 7. Batching and Retries in OpenTelemetry Collector

The Collector can receive OTLP from multiple applications, batch spans, and forward them to a backend. An illustrative configuration:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  otlp/tempo:
    endpoint: tempo:4317
    tls:
      insecure: true # For internal test environments only.
    sending_queue:
      enabled: true
      num_consumers: 4
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/tempo]
```

This is an **illustrative configuration for a Collector distribution that includes these components**. Exporter names, queue/retry fields, and component capabilities can vary by Collector version or distribution. Always check the config schema and validate with the exact binary/container image you run.

Explanation:

- The receiver accepts OTLP via gRPC or HTTP.
- `memory_limiter` helps protect the Collector under high memory pressure; usually placed before the batch processor.
- `batch` groups spans by time and count. `send_batch_size` is the threshold triggering a batch send; `send_batch_max_size` sets an upper cap if configured.
- `sending_queue` absorbs brief backend interruptions.
- `retry_on_failure` lets the exporter retry retryable errors within configured limits.

A Collector exporter's `queue_size` is typically measured in **number of queued requests/batches**, not number of spans. Check documentation for your exact version when estimating memory usage. The queue in this example is in-memory; if the Collector restarts or is killed, queued data may be lost. For persistent queues surviving restarts, configure an appropriate storage extension and understand its limitations.

`tls.insecure: true` is only a simplification for test networks. Production should validate TLS, manage CAs/certificates, and supply credentials via secure secrets/configuration.

## 8. SDK Batching vs. Collector Batching

Both batching layers can be enabled at once:

| Attribute | SDK `BatchSpanProcessor` | Collector `batch` processor |
| --- | --- | --- |
| Location | Inside the application | Inside the Collector process |
| Input | Finished spans in the application | Telemetry received from receivers |
| Queue | In-process span queue | May have a separate exporter sending queue |
| Goal | Reduce export requests per application | Optimize batches before sending to backend |
| Loss on process crash | Unexported spans in queue may be lost | In-memory batches/queues may be lost if Collector dies |
| Tuning | SDK/processor/exporter | Collector pipeline/exporter |

If both layers wait for large batches or long timeouts, traces can take noticeably longer to appear in the backend. Total latency from span completion to backend arrival includes SDK wait time, transmission time, Collector batch wait time, and processing/export duration.

Do not raise all batch sizes simultaneously without measuring. Start with load-appropriate defaults, measure latency and queuing at each layer, and tune one parameter group at a time.

## 9. Backpressure and Queue Limits

Batching lowers overhead but does not create infinite processing capacity. When the backend falls behind telemetry ingestion rate, queues grow. With bounded queues, the system must define clear full-queue behavior: block, reject, or drop depending on layer and configuration.

```mermaid
flowchart TD
    A[Span generation rate] --> B[SDK queue]
    B --> C[OTLP exporter]
    C --> D[Collector queue]
    D --> E[Backend throughput]
    E --> F{Can backend keep up?}
    F -->|Yes| G[Queues stable / draining]
    F -->|No| H[Queues grow]
    H --> I{Queue full?}
    I -->|No| D
    I -->|Yes| J[Reject / drop / backpressure per layer]
```

Mitigations:

1. Verify the backend has adequate CPU, memory, ingestion capacity, and storage throughput.
2. Increase Collector consumers/parallelism when the backend can accept concurrent writes.
3. Tune batch size and timeouts to balance throughput and latency.
4. Reduce trace volume with an appropriate sampling policy if traffic exceeds budget.
5. Increase bounded queues to absorb short bursts, accounting for memory and drain time.
6. Alert before queues hit capacity.

Never use retries to solve chronic backend under-provisioning. Retries multiply send attempts and can prevent an overloaded backend from recovering. Backoff, bounded queues, and volume control must work together.

## 10. Graceful Shutdown and Flushing Queued Data

When an application stops, spans may still sit in the `BatchSpanProcessor` queue. If the process is killed immediately, unexported spans can be lost. Give the SDK and application time to **flush** data before exiting.

The OpenTelemetry SDK supports `forceFlush()` and `shutdown()` on relevant components. In applications managing the SDK manually, the lifecycle should ensure:

1. Stop accepting new work or enter the shutdown phase.
2. Allow in-flight requests/tasks to finish within a bounded window.
3. Call flush/shutdown via the SDK or `TracerProvider` per the active API.
4. Wait for export completion within a finite timeout.
5. Close the exporter and related resources.

With Spring Boot auto-configuration, let Spring manage the tracing bean lifecycle instead of manually closing a separate application-created SDK. Configure **graceful shutdown**, container termination grace periods, and exporter timeouts so flushing finishes within the shutdown budget.

Kubernetes example:

```yaml
spec:
  terminationGracePeriodSeconds: 45
```

45 seconds is only an example. Coordinate it with `spring.lifecycle.timeout-per-shutdown-phase`, request completion time, exporter timeout, and actual flush duration. If the termination grace period is shorter than required flush time, the orchestrator can still kill the process before the queue drains.

The Collector also needs controlled shutdown/draining. If using a persistent queue, storage must have proper write permissions, capacity, and lifecycle management; even persistent queues do not turn telemetry into transactional data with exactly-once guarantees.

## 11. Sampling vs. Batching and Retrying

These three mechanisms solve three different problems:

| Mechanism | What Does It Decide? | When Does It Act? | Does It Recover Dropped Spans? |
| --- | --- | --- | --- |
| **Sampling** | Whether to record a trace/span | Before or during span recording | No |
| **Batching** | How to group recorded spans into batches | After spans finish | Does not create extra spans |
| **Retry** | Reattempting batch export on transient failure | During export | Does not recover spans previously sampled out/dropped |

For example, if sampling keeps only 10% of traces, batching only groups spans from that selected 10%. Retries cannot recover the 90% of traces that were never recorded. If queue overflow drops spans, downstream retries cannot retrieve spans lost before reaching the exporter.

In Spring Boot, `management.tracing.sampling.probability` can configure the sampling ratio on supported versions. Choose sampling based on traffic, budget, and investigation goals; consider Collector tail sampling when full-trace decisions are needed, ensuring spans of the same trace route consistently to the same tail-sampling decision point.

## 12. Observing Batching and Retry Health

To know whether the pipeline is losing data, monitor at least these metric groups:

| Group | Metrics to Watch | Signals to Investigate |
| --- | --- | --- |
| SDK processor | Queue utilization, dropped spans, export duration | Queue near full or rising dropped spans |
| SDK exporter | Export request count, failures, timeouts, retries | Sustained export errors or climbing retries |
| Collector receiver | Accepted/refused spans | Receiver refusing or receiving too little data |
| Collector exporter | Queue size/capacity, enqueue failed, send failed, sent spans | Queue growing steadily or exports failing |
| Collector processor | Batch size, processor latency, memory | Batches delayed or memory limiter triggered |
| Backend | Ingestion rate, rejected spans, storage/query health | Backend throttling, rejecting, or failing to index |
| Application | Span generation rate, request latency, heap/GC | Instrumentation adding pressure on app |

Collector and SDK metric names can vary by version, exporter, and distribution. Inspect your actual metrics endpoint and matching documentation before writing PromQL. Names like `otelcol_exporter_queue_size`, `otelcol_exporter_send_failed_spans`, and `otelcol_receiver_accepted_spans` appear in several Collector versions, but should not be hardcoded without verification.

### 12.1. Illustrative PromQL queries

If the Collector exposes `otelcol_exporter_queue_size` and `otelcol_exporter_queue_capacity`:

```promql
100 *
otelcol_exporter_queue_size
/
otelcol_exporter_queue_capacity
```

This estimates queue utilization percentage. Filter by exporter/instance when multiple pipelines exist.

If counter `otelcol_exporter_send_failed_spans` exists:

```promql
sum by (exporter) (
  rate(otelcol_exporter_send_failed_spans[5m])
)
```

Tracks failed span export rate. Actual label names may not be `exporter`; check live series first.

If receiver accepted and refused span counters exist:

```promql
sum(rate(otelcol_receiver_refused_spans[5m]))
```

A continuously rising rate signals the need to inspect the receiver, memory limiter, or downstream pipeline. These queries are examples only; not every Collector release exposes these exact metric names/labels.

### 12.2. Focus alerts on trends

- Sustained high queue utilization, not just a brief spike.
- Queue size steadily growing and failing to drain after backend recovery.
- Increasing send failures/retries across consecutive windows.
- Persistent non-zero receiver refused spans or dropped spans.
- Rising export latency coinciding with rising backend ingestion latency.
- Unexpected drop in traces/spans reaching the backend relative to request traffic and expected sampling.

Do not alert on a single retry: retries are normal recovery behavior. Alert when retries persist, queues accumulate, or data is dropped.

## 13. Testing Retries and Resilience

A test plan should verify both **retry capability** and **data-loss boundaries**:

1. Send requests generating traces with the Collector/backend healthy; verify traces appear.
2. Temporarily make the backend unavailable for a brief window.
3. Observe queuing and retries at the right layer: SDK exporter or Collector exporter.
4. Restore the backend before the retry timeout expires; verify queues drain and delayed traces appear.
5. Introduce an authentication failure or wrong endpoint; verify clear error reporting without infinite retries.
6. Increase span traffic in a controlled test to push queues near capacity; observe drops/rejections and memory impact.
7. Gracefully shut down the application; confirm flushing finishes within the allowed shutdown window.
8. Test an abrupt kill in a test environment to understand what data in in-memory queues is lost.

Never overload or shut down a production Collector just to test retries. Use staging, synthetic traffic, and a controllable backend.

### 13.1. Test matrix

| Scenario | Expected Outcome | What to Record |
| --- | --- | --- |
| Healthy backend | Batches sent and traces appear | Export latency, stable queues |
| Backend returns transient `503` | Exporter/Collector retries per policy | Retry count, backoff, recovery time |
| Backend returns `401` | Authentication error logged; fix credentials | No infinite retries |
| Collector queue full | Signs of enqueue failure/drop/refusal | Queue threshold and lost span count |
| Batch partially rejected | Partial success/rejected spans logged | No blind resend of whole batch |
| Normal application shutdown | Queues flush within timeout | Shutdown duration and remaining spans |
| Process killed abruptly | In-memory queues may be lost | Recovery limits and need for persistent queue |

## 14. Common Issues and Fixes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Traces appear late | Long batch schedule delay or Collector waiting for batch/timeout | Lower timeout/batch thresholds based on measurements |
| SDK queue grows steadily | Exporter/backend slower than span creation rate | Check exporter latency, backend, and sampling |
| Queue full, spans dropped | Sustained burst or downstream not draining | Optimize throughput, bound queues, reduce traffic, or adjust sampling |
| Continuous retries | Backend unavailable, throttling, or wrong endpoint config | Classify transient vs. permanent errors; check health and credentials |
| CPU/network rises after larger batches | Batch too large or span volume increased | Measure request sizes, serialization, and throughput |
| Trace missing some spans | Sampling, queue overflow, partial rejection, or export failure | Cross-check dropped/rejected spans and each pipeline layer |
| Data lost during deploys | Process stopped before flush or in-memory queue only | Graceful shutdown, termination grace period, persistent queue if needed |
| Collector receives spans but backend has none | Downstream exporter error or backend rejection | Check exporter queue/retries, receiver/exporter accepted/rejected |
| App and Collector both retrying cause load spikes | Independent retry tiers compounding load | Define retry ownership, time bounds, and backoff |
| Wrong OTLP endpoint used | Mixing HTTP 4318 with gRPC 4317 | Match transport and endpoint to the protocol |

When a trace is missing spans, do not immediately blame Spring Modulith instrumentation. Check in order: were spans created, did sampling keep them, did the SDK queue drop them, did the exporter send them, did the Collector receive them, and did the backend accept/index them.

## 15. Connecting with Spring Modulith: Does Trace Export Preserve Module Identity?

Spring Modulith Observability can create module entry spans with attributes such as `module.identifier`, `module.name`, `module.method`, and `module.invocation-type` at instrumented module entry points. Batching and retries **must not alter the contents of these spans**; they affect only when and how reliably spans reach the backend.

Example trace across modules:

```text
service.name = shop-app
traceId = T1

orders.place-order
  module.identifier = orders
  spanId = S1

inventory.reserve-stock
  module.identifier = inventory
  spanId = S2
  parentSpanId = S1

notifications.on-order-placed
  module.identifier = notifications
  spanId = S3
  parentSpanId = S1 (if trace correlation is established that way)
```

This is an illustrative example; an async listener may get its own trace or a span link if the event is processed later and the original context is out of scope. When exporting traces, ensure exporters and Collector transform/filter rules do not strip important resource/span attributes. If the backend receives traces without `module.identifier`, check Collector processors/filters and attribute limits.

The module graph and `ApplicationModules.verify()` remain the source for verifying static dependencies. Tracing only reflects operations that were instrumented and successfully exported. If a batch is dropped, traces may miss spans even though the code ran and the module graph did not change.

## 16. Key Takeaways

**Batching** groups spans to reduce overhead and improve transport efficiency; **retry** recovers from transient export failures; **queues** absorb bursts but always need bounds. Inside the application, `BatchSpanProcessor` manages queues and batches before calling the exporter. Inside the Collector, the batch processor, sending queue, and retry policy form a separate layer.

Do not confuse sampling with batching or retrying: sampling decides which spans are recorded, batching merely groups existing spans, and retrying reattempts delivery of unacknowledged data per exporter policy. Full queues, timeouts, permanent errors, partial success, and abrupt shutdowns can all cause missing trace data. Measure queues, export failures, refused/dropped spans, backend ingestion, and flush duration; configure graceful shutdown and bounded retries.

With Spring Modulith, batching and retries help module entry spans reach the backend more reliably so teams can cross-check `module.identifier` and runtime spans against the module graph. They do not replace instrumentation, context propagation, or architectural verification.

### References

- [OpenTelemetry — Batch Span Processor](https://opentelemetry.io/docs/specs/otel/trace/sdk/#batching-processor): queue, batch, schedule delay, and export.
- [OpenTelemetry Protocol — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/): export requests, retries, status, and partial success.
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/): sending queues, retries, and downstream error handling.
- [OpenTelemetry Collector — Batch Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/batchprocessor): batching in the Collector.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, OTLP export, and sampling.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability and module entry spans.