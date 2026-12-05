# Batch Export and Backpressure

> **Chapter:** Performance  
> **Context:** Spring Modulith Documentation & Observability — optimizing the telemetry export path for module spans, traces, logs, and metrics using batching, bounded queues, retries, and appropriate backpressure policies.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the flow from a Spring Modulith module entry observation to the trace backend.
2. Explain why the exporter batches spans and sends them asynchronously.
3. Distinguish batch size, schedule delay, queue size, and export timeout.
4. Configure OpenTelemetry BatchSpanProcessor in Spring Boot.
5. Estimate the time until a queue fills when the span creation rate exceeds the export rate.
6. Recognize when telemetry is being dropped, retried, or exported slowly.
7. Design backpressure to protect application threads and bound memory usage.
8. Separate telemetry backpressure from Spring Modulith domain event delivery mechanics.
9. Verify shutdown/flush, monitor exporter health, and tune configuration based on measurements.

## 2. What Problem Does Batch Export Solve?

Spring Modulith can create spans when a Spring component belonging to an application module's API is called. An order placement request can generate multiple module entry spans:

~~~mermaid
flowchart LR
    HTTP["HTTP request"] --> Orders["orders"]
    Orders --> Inventory["inventory"]
    Orders --> Payments["payments"]
    Orders --> Event["OrderPlaced"]
    Event --> Notify["notifications listener"]
    Orders -. "module spans" .-> SDK["Tracing SDK"]
    Inventory -. "module spans" .-> SDK
    Payments -. "module spans" .-> SDK
    Notify -. "module spans" .-> SDK
    SDK --> Queue["Bounded span queue"]
    Queue --> Batch["BatchSpanProcessor"]
    Batch --> OTLP["OTLP exporter"]
    OTLP --> Collector["OpenTelemetry Collector"]
    Collector --> Backend["Trace backend"]
~~~

Sending each span immediately when it ends would force the application to perform many tiny transmissions. Each transmission incurs connection, serialization, network round-trip, and collector-side processing costs.

Batch export groups multiple spans into a single request:

- Reduces exporter calls and network round trips.
- Leverages larger payloads while staying within request limits.
- Decouples export work from business processing threads.
- Allows tuning between trace visibility delay, throughput, and memory usage.

Batch export does not eliminate the cost of creating spans, recording attributes, or ending observations. It mainly optimizes the stage of shipping telemetry out of the process.

## 3. Distinguishing the Three Telemetry Pipelines

An application can export traces, logs, and metrics through separate pipelines:

| Signal | Common Batch/Export Components | Data |
| --- | --- | --- |
| Traces | BatchSpanProcessor + SpanExporter | Spans for HTTP requests, module invocations, and client calls |
| Logs | BatchLogRecordProcessor + LogRecordExporter | Log records with trace/span correlation |
| Metrics | MeterReader/PeriodicMetricReader + MetricExporter | Counters, Timers, histograms, and gauges |

Each pipeline has its own queue, export schedule, and timeout. Do not assume a queue setting for traces automatically applies to logs or metrics.

In this lesson, examples focus on Spring Modulith traces. Logs are addressed separately in section 10. Metrics are typically scraped via Prometheus or exported periodically; they do not pass through BatchSpanProcessor.

## 4. Where Does Spring Modulith Create Telemetry?

Spring Modulith observability can instrument Spring components belonging to an application module's API and create Micrometer spans for module entries. These spans carry metadata such as:

- `module.identifier`: technical identifier of the module.
- `module.name`: display name.
- `module.invocation-type`: `bean` or `event listener`.
- `module.method`: executed method.

`spring-modulith-starter-insight` provides Actuator and observability support. To export traces to a backend, the application still needs appropriate tracer/exporter infrastructure matching your Spring Boot version.

A trace may look like:

~~~text
HTTP POST /orders
└── orders.placeOrder
    ├── inventory.reserve
    ├── payments.authorize
    └── notifications.onOrderPlaced
~~~

These are illustrative operation names. Each finished module entry span enters the tracing pipeline if retained by the sampler.

### 4.1. Sampling and Batching Are Two Distinct Steps

Sampling decides which traces/spans are recorded or exported. Batching decides how selected spans are grouped for transmission.

- Lowering sampling reduces the number of spans entering the queue.
- Increasing batch size increases the number of spans per export call.
- Increasing queue size helps absorb short bursts.
- Increasing schedule delay can assemble larger batches, but makes traces appear later.

Batching does not replace sampling. If incoming span volume exceeds export capacity over a sustained period, merely increasing batch size or queue size only delays when the queue fills.

## 5. How Does BatchSpanProcessor Work?

`BatchSpanProcessor` receives spans as they end, inserts them into a bounded queue, and uses a dedicated worker to export batches.

~~~mermaid
flowchart TD
    End["Span ended"] --> Sample{"Is span sampled?"}
    Sample -- "No" --> Discard["Do not enqueue for export"]
    Sample -- "Yes" --> Offer["Add span to bounded queue"]
    Offer --> Full{"Queue full?"}
    Full -- "Yes" --> Drop["Drop span and increment dropped counter"]
    Full -- "No" --> Trigger{"Batch size reached or schedule delay elapsed?"}
    Trigger -- "Not yet" --> Offer
    Trigger -- "Yes" --> Export["Worker takes batch and invokes exporter"]
    Export --> Result{"Export succeeded?"}
    Result -- "Yes" --> Continue["Continue accepting spans"]
    Result -- "No" --> Retry["Exporter handles retry/timeout per policy"]
    Retry --> Continue
~~~

In the OpenTelemetry Java BatchSpanProcessor:

- The queue has a maximum capacity.
- New spans are offered to the queue via a non-blocking operation.
- If the queue is already full, the new span is dropped.
- A worker drains spans in batches and exports sequentially; export calls are not invoked concurrently by the processor.
- A batch is dispatched when the batch size is reached, the schedule delay elapses, or a force flush is requested.

This protects application threads from waiting on network I/O for individual spans. In return, when the exporter stays slower than span creation for long enough, telemetry is dropped rather than blocking business requests.

## 6. Four Parameters Controlling Batching

Spring Boot 4.2 provides the following OpenTelemetry tracing export properties:

| Property | Default | Meaning |
| --- | ---: | --- |
| `management.opentelemetry.tracing.export.max-queue-size` | 2048 | Maximum spans held in the queue before new spans are dropped |
| `management.opentelemetry.tracing.export.max-batch-size` | 512 | Maximum spans in a single export batch |
| `management.opentelemetry.tracing.export.schedule-delay` | 5s | Delay interval between scheduled exports |
| `management.opentelemetry.tracing.export.timeout` | 30s | Maximum time for a single export before cancellation |

`max-batch-size` must be less than or equal to `max-queue-size`.

Operational implications:

- **Queue size** determines how much burst can be absorbed before drops occur.
- **Batch size** determines the maximum spans sent in one request.
- **Schedule delay** affects trace export latency when batches are not yet full.
- **Export timeout** bounds how long the worker waits for a single export.

Default values are a starting point, not the optimal configuration for every service.

## 7. Configuring OTLP Batch Export in Spring Boot

With Spring Boot 4.2 and OpenTelemetry OTLP, the tracing dependencies documented by Spring Boot are:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-opentelemetry")
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
~~~

Versions should be managed by your project's compatible Spring Boot/Spring Modulith BOM. If using Spring Boot 3.x, dependencies and property namespaces may differ; do not copy a 4.2 configuration verbatim onto older versions.

Example production-like profile:

~~~yaml
management:
  opentelemetry:
    enabled: true
    tracing:
      export:
        max-queue-size: 4096
        max-batch-size: 512
        schedule-delay: 2s
        timeout: 20s
        otlp:
          endpoint: "http://otel-collector:4318/v1/traces"
          transport: http
          compression: gzip
          connect-timeout: 3s
          timeout: 10s
~~~

This example illustrates separating queue/batch settings from OTLP transport settings. Endpoints, timeouts, and queue sizes must be chosen according to your collector, network, request volume, and service latency budget.

Spring Boot 4.2 also maps standard OpenTelemetry environment variables:

| Environment variable | Spring Boot property |
| --- | --- |
| `OTEL_BSP_SCHEDULE_DELAY` | `management.opentelemetry.tracing.export.schedule-delay` |
| `OTEL_BSP_EXPORT_TIMEOUT` | `management.opentelemetry.tracing.export.timeout` |
| `OTEL_BSP_MAX_QUEUE_SIZE` | `management.opentelemetry.tracing.export.max-queue-size` |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | `management.opentelemetry.tracing.export.max-batch-size` |

When using environment variables, document the override source in deployment docs so operators know which setting takes precedence.

## 8. Sizing the Queue for Real Load

Queue size should be large enough to absorb short bursts, yet must not grow unboundedly. An initial sizing method compares span arrival rate to export rate:

- λ (lambda): new spans entering the queue per second.
- μ (mu): spans successfully exported per second.
- Q: available slots in the queue.

When λ exceeds μ over a period, the queue grows roughly at the difference:

~~~text
queue growth ≈ λ - μ
time to fill ≈ available queue slots / (λ - μ)
~~~

Example:

~~~text
Incoming spans (λ) = 1,200 spans/second
Export capacity (μ) =   900 spans/second
Queue capacity        = 2,048 spans

Time to fill ≈ 2,048 / (1,200 - 900)
             ≈ 6.8 seconds
~~~

This is an approximate model assuming relatively steady rates and an initially empty queue. In practice, span size, batch exports, retries, scheduling, and collector load cause rates to fluctuate.

If μ exceeds λ long enough, the worker can drain the backlog. If λ consistently exceeds μ, any finite queue will eventually fill.

### 8.1. Memory Estimation

The queue holds span objects prior to serialization. Memory depends on attributes, events, links, stack traces, and object structure; it cannot be deduced accurately from span count alone.

Rough estimate:

~~~text
Queue memory ≈ maxQueueSize × average in-memory span size
~~~

For example, if each span averages 2 KiB on the heap and the queue holds 4,096 spans:

~~~text
4,096 × 2 KiB ≈ 8 MiB
~~~

This figure is illustrative only, excluding in-flight export batches, object overhead, exporter buffers, serialization buffers, and other queues. Measure heap in a load test with production-like attribute/event counts.

### 8.2. How Do Batch Size and Schedule Delay Affect Latency?

A batch is exported either when reaching batch size or when schedule delay expires. Therefore:

- Larger batch sizes improve network efficiency under high traffic.
- Smaller batch sizes dispatch batches sooner under low load, at the cost of more requests.
- Shorter schedule delays reduce how long traces wait in the queue.
- Longer schedule delays can assemble larger batches under low load, but delay trace visibility.

If the collector is healthy yet traces only appear after several seconds, check schedule delay and export duration before enlarging the queue.

## 9. Retries, Timeouts, and Collector Errors

Exporters can encounter transient errors:

- Collector restarts or rolling upgrades.
- Network timeouts, DNS failures, or connection resets.
- Collector returning HTTP 429, 502, 503, or 504.
- Backend behind the collector overloaded.

The OTLP specification requires retrying transient errors using exponential backoff with jitter. Total attempt time plus retry backoff waits must fit within the export timeout; the overall timeout must not reset after each request attempt.

Key principles:

1. Retrying only helps when the failure is recoverable.
2. Backoff and jitter prevent multiple instances from retrying simultaneously and creating another load spike.
3. Export timeout must cover the request and retry budget without tying up the worker too long.
4. Invalid data or authentication errors generally do not recover through repeated retries.
5. When exports fail, inspect processor/exporter metrics and logs to see whether batches are being retried or dropped.

With OTLP/HTTP, statuses 429, 502, 503, and 504 are retryable per specification. If the server returns `Retry-After`, the client should honor that delay. With OTLP/gRPC, retries depend on status codes and recovery details such as `RetryInfo`.

### 9.1. Partial Success Is Not a Transient Failure

OTLP can return a `partial_success` response indicating part of the telemetry was rejected. Per specification, the client must not retry a request upon receiving a partial success response with the `partial_success` field populated.

Therefore, if the exporter/backend reports rejected spans or attributes, fix the underlying data or server limit issue. Retrying the same batch will not resolve rejected data.

## 10. Batch Export for Logs and Metrics

### 10.1. Logs

When OpenTelemetry log export is enabled in Spring Boot 4.2, the log pipeline has its own settings:

| Property | Default | Meaning |
| --- | ---: | --- |
| management.opentelemetry.logging.export.max-queue-size | 2048 | Maximum log records held in the queue |
| management.opentelemetry.logging.export.max-batch-size | 512 | Maximum records in a single batch |
| management.opentelemetry.logging.export.schedule-delay | 1s | Delay between scheduled exports |
| management.opentelemetry.logging.export.timeout | 30s | Maximum export duration |

Logs can be generated faster than traces, especially with DEBUG/TRACE enabled. If the log queue fills, log records may be dropped. Avoid raising log verbosity in production without verifying exporter and collector capacity.

### 10.2. Metrics

Metrics are typically exported periodically via a metric reader/exporter or scraped by Prometheus. Distinguish:

- Timers/counters updated in the application.
- Readers collecting snapshots periodically.
- Exporters sending metric payloads to the backend.
- The backend ingesting and storing time series.

BatchSpanProcessor's queue/batch settings do not govern metric export. With Prometheus pull, Prometheus scrapes endpoints on a scrape interval; backpressure shows up primarily as slow/failed scrapes and endpoint load. With OTLP metrics push, monitor export interval, timeouts, and exporter-specific settings for your exact version.

## 11. Separating Telemetry Backpressure from Business Event Backpressure

In Spring Modulith, two asynchronous flows are easily confused:

| Processing Path | Purpose | When Queue Is Full or Downstream Slow |
| --- | --- | --- |
| Telemetry export | Ship spans/logs/metrics for observability | Telemetry can be dropped per processor policy; business flow continues |
| Business event delivery | Deliver domain events to listeners or external consumers | Must preserve business semantics, retries, publication state, and recovery |

For example, module.events.published is a metric counting event publications. It is neither an event queue nor a trace batch export mechanism.

Never apply BatchSpanProcessor's span-dropping policy to domain events. Business events may represent payments, order fulfillment, or inventory updates; handling failures belongs to your application's delivery design, Event Publication Registry, transaction/outbox pattern, and retry policies.

Conversely, never let a slow telemetry exporter force an order placement request to block on network trace delivery. Telemetry should run through an asynchronous pipeline with bounded queues.

## 12. Context Propagation Across Executors and Listeners

Batch export only captures accurate trace context if spans are created within the right context. When work crosses thread boundaries, context propagation must be configured appropriately.

Spring Boot propagates traces over HTTP automatically when using auto-configured builders such as RestClient.Builder or WebClient.Builder. Manually constructed clients bypassing those builders may lack propagation.

For task executors, Spring Framework provides ContextPropagatingTaskDecorator to capture and restore context when tasks are submitted and executed on worker threads.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class TaskExecutionConfiguration {

    @Bean
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("application-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

This is an example executor configuration. Thread counts and queue capacity must match your workload; the executor queue handles business tasks, not BatchSpanProcessor's telemetry queue.

### 12.1. Business Task Queues Also Need Backpressure

With a bounded-queue executor:

- While workers keep up, tasks are queued and executed subsequently.
- When the queue is full, the rejection policy determines how the next task is handled.
- CallerRunsPolicy makes the submitting thread run the task, applying backpressure onto the caller while increasing request latency.
- AbortPolicy rejects the task with an exception; the application must handle the rejection according to its semantics.
- An unbounded queue can hide slow downstreams by accumulating tasks and steadily growing heap.

Choose the policy based on business requirements and retry/durable delivery capabilities. Do not apply one blanket policy to every event listener.

## 13. The Collector Also Needs Resource Limits

If applications send more telemetry than the collector can process, collector-side queues can also fill up. A collector pipeline typically needs:

- A memory limiter to cap RAM consumption.
- A batch processor to aggregate telemetry before forwarding.
- A bounded exporter queue if supported by the exporter.
- A retry policy with backoff and time bounds.
- Monitoring for refused/dropped telemetry, queue size, send failures, and exporter latency.

Illustrative traces pipeline structure:

~~~yaml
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
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

This is a learning configuration using the debug exporter. In production, replace the exporter with a real backend, configure TLS/auth, configure queues/retries as supported by the exporter, and size resource limits to your load. Verify component names and fields against your deployed OpenTelemetry Collector distribution/version.

send_batch_size is the threshold triggering a batch send; send_batch_max_size is the upper bound of a batch. It is not identical to the Java application's max-batch-size.

## 14. Monitoring BatchSpanProcessor Itself

You cannot tune queues by looking only at request latency. You must observe the tracing SDK and exporter themselves.

The OpenTelemetry Java SDK provides self-observability metrics for processors and exporters. Names vary depending on schema/version:

| Schema | Metric | Meaning |
| --- | --- | --- |
| Legacy | queueSize | Spans currently waiting in the queue |
| Legacy | processedSpans | Spans processed by the processor; may include attributes distinguishing dropped spans |
| Latest | otel.sdk.processor.span.queue.size | Spans in the queue |
| Latest | otel.sdk.processor.span.queue.capacity | Queue capacity |
| Latest | otel.sdk.processor.span.processed | Processed spans, with error.type on failure |
| Latest | otel.sdk.exporter.span.inflight | Spans currently being exported |
| Latest | otel.sdk.exporter.span.exported | Spans handled by the exporter |
| Latest | otel.sdk.exporter.operation.duration | Export operation duration |

In the latest schema, error.type can take values such as queue_full when a span is dropped due to a full queue or already_shutdown when the processor has closed. These self-metrics and schemas may require enabling/configuration; do not assume every Spring Boot application exposes them by default. Verify via your SDK's metrics endpoint or telemetry backend.

Useful panels:

- Queue size and queue capacity on the same chart to show utilization percentage.
- Span creation rate versus span export rate.
- Spans processed with error.type=queue_full.
- Export duration p95/p99 and failed export counts.
- Collector refused/dropped spans and exporter queue utilization.

If self-metrics are unavailable, inspect processor warning logs, exporter diagnostics, and collector telemetry to assess health. Do not build dashboards referencing metric names that do not exist at runtime.

## 15. Shutdown and Force Flush

When an application shuts down, the queue may still hold unexported spans. The OpenTelemetry SDK supports ForceFlush to instruct processors to export pending data; BatchSpanProcessor shutdown performs a flush before closing the exporter.

In container/Kubernetes environments:

1. Upon receiving SIGTERM, the application needs time for graceful shutdown.
2. In-flight requests must finish within the shutdown budget.
3. The tracing provider/processor must flush remaining queued spans.
4. The exporter needs time to complete requests or hit timeout.
5. Only then should the process exit.

If a container receives SIGKILL, a node loses power, or termination grace period is too short, in-memory queues can be lost without flushing.

Example Kubernetes configuration:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: shop-service
      lifecycle:
        preStop:
          exec:
            command: ["sh", "-c", "sleep 5"]
~~~

This only illustrates a shutdown window; preStop sleep does not itself invoke ForceFlush. Choose the grace period based on request drain time, export timeout, and actual Spring Boot/SDK shutdown behavior. Avoid adding a fixed sleep if the application does not need it.

### 15.1. Testing Flush on Shutdown

In a test environment:

1. Send requests generating several module spans.
2. Stop the application using SIGTERM or a normal shutdown command.
3. Verify the trace backend receives all spans that finished before shutdown.
4. Repeat with a slow or unreachable collector.
5. Confirm shutdown completes within the grace period and logs export failures if any occur.

## 16. Step-by-Step Tuning Process

Tune batch export in the following order:

1. **Measure input:** determine spans/second under normal and peak load; check sampling and average spans per request.
2. **Measure export capacity:** measure batch throughput, export duration, errors, retries, and collector ingest rate.
3. **Define goals:** how quickly traces must appear, maximum acceptable telemetry loss, and heap budget for queues.
4. **Choose schedule delay:** align with desired observability delay; low traffic often needs a shorter delay so traces do not sit waiting long.
5. **Choose batch size:** ensure batches are efficient without exceeding request limits or collector capacity.
6. **Choose queue size:** base on bursts to absorb and creation/export rate delta; keep queues bounded.
7. **Choose timeout:** base on network/collector latency and retry budget; avoid overly long timeouts tying up workers.
8. **Trim input when needed:** tune sampling, span limits, or drop low-value instrumentation.
9. **Scale downstream capacity:** scale collectors, tune exporter queues, and scale backend ingestion if that is the bottleneck.
10. **Load test and fault test:** simulate bursts, collector restarts, network latency, and backend throttling before deploying to production.

Do not enlarge queue size as your first move when queues fill persistently. First measure how many spans per second the exporter can process and why that rate is lower than incoming volume.

### 16.1. Burst Buffer Estimation Formula

If peak incoming span rate is expected to be λpeak, export capacity is μ, and you need to absorb a burst lasting T seconds, minimum additional queue headroom in a simple model is:

~~~text
required queue headroom ≈ max(0, λpeak - μ) × T
~~~

For example, with λpeak = 1,500 spans/s, μ = 1,200 spans/s, and a desired 5-second burst buffer:

~~~text
headroom ≈ (1,500 - 1,200) × 5
         ≈ 1,500 spans
~~~

Add steady-state queue occupancy and margin for variance, then verify heap impact. This is an initial sizing model, not a substitute for load testing.

## 17. Diagnosing Common Issues

| Symptom | Possible Cause | Inspection and Remediation |
| --- | --- | --- |
| Traces appear late without errors | Long schedule delay or batch waiting to fill | Check schedule delay, batch occupancy, and export duration |
| Traces missing as load rises | Queue full, sampling changed, or exporter failing | Check queue size/capacity, dropped counter, sampler, and exporter logs |
| App latency rises alongside slow collector | Blocking exporter/processor or synchronous custom processor | Inspect SDK, custom SpanProcessors, and thread dumps; avoid synchronous export on request threads |
| Heap grows steadily | Oversized queue, spans with heavy attributes/events, or prolonged collector slowdown | Measure heap, queue utilization, span size; trim payload or increase export capacity |
| Export requests rejected for large payload | Oversized batches or collector request size limit | Reduce batch size; check OTLP max request size and collector limits |
| Exporter retries continuously | Unstable collector/network or backend throttling | Check status codes, Retry-After, timeouts, and retry duration |
| Queue stays low yet traces are missing | Sampling drops, export errors, or trace backend ingest issues | Check sampling decisions, exporter responses, and collector rejected spans |
| Logs contain traceId but backend has no trace | Trace was unsampled or export failed | Reconcile sampling, dropped metrics, and trace exporter logs |
| Module listener trace disconnected from parent trace | Context not propagated across executor/event boundaries | Inspect TaskDecorator, message headers, and tracing instrumentation |
| Shutdown loses final traces | Process killed before flush finished | Check SIGTERM, grace period, force flush, and exporter timeout |

## 18. Lab: Simulating a Slow Collector and Queue Saturation

**Scenario:** A Spring Modulith application has orders, payments, and notifications modules. Module entry observations generate spans, and the application exports via OTLP to an OpenTelemetry Collector.

Steps:

1. Install compatible versions of Spring Modulith Insight and the Spring Boot OpenTelemetry starter.
2. Configure the collector endpoint, batch processor queue size 2,048, batch size 512, and 5-second schedule delay in a test profile.
3. Send order placement requests to generate traces with module entry spans.
4. Measure span rate, export rate, export duration, and queue size under normal load.
5. Increase request rate or inject a burst so the queue grows rapidly.
6. Slow down or pause the collector in the test environment.
7. Observe queue utilization, dropped spans, exporter retries, and application latency.
8. Restore the collector; measure queue drain time and confirm new traces export cleanly.
9. Test increasing queue size and compare heap usage and time until queue saturation.
10. Test lowering sampling or trimming attribute/event payloads; evaluate impact on export throughput.
11. Stop the application with SIGTERM while spans remain in the queue; verify flush and shutdown behavior.
12. Configure an executor with ContextPropagatingTaskDecorator and confirm worker spans retain proper trace context.
13. Verify domain event publication continues honoring its own delivery semantics without being dropped by telemetry policies.

Results table template:

| Metric | Normal | Slow Collector | After Recovery |
| --- | --- | --- | --- |
| Incoming spans/sec | Record baseline | Record peak | Record current load |
| Exported spans/sec | Record baseline | Record drop | Record drain rate |
| Queue size/capacity | Low/stable | Increasing | Decreasing |
| Dropped spans | 0 or baseline | Rises if queue fills | Stops rising once stable |
| Export duration | Baseline | Increases/timeouts | Returns to baseline |
| Application latency | Baseline | Verify whether impacted | Returns to normal |
| Shutdown flush | Succeeded | May timeout | Verified separately |

**Completion criteria:** You can explain why queues grow, estimate time to queue saturation, identify dropped spans, tune batch/queue/timeout settings, and verify trace export recovery after the collector recovers.

## 19. Key Takeaways

~~~text
MODULE ENTRY OBSERVATIONS
        ↓
SAMPLING
        ↓
BOUNDED BATCH QUEUE
        ↓
BATCH EXPORT + RETRY/TIMEOUT
        ↓
OTLP COLLECTOR
        ↓
TRACE BACKEND
~~~

Batch export reduces per-span transmission cost, while bounded queues absorb short bursts. When span creation sustains faster than export capacity, queues fill and telemetry can be dropped. Enlarging queues only buys time; resolve exporter/collector bottlenecks or cut input via sampling and span payload limits.

In Spring Modulith, module entry spans and event publication metrics are distinct signals. Protect application threads with an asynchronous telemetry pipeline, while preserving domain event delivery semantics via business-level retry and durable delivery mechanisms.

### References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — OpenTelemetry OTLP starter, export properties, sampling, and context propagation.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html) — tracing/logging queue, batch size, schedule delay, and timeout properties.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — module entry spans, event publication metrics, and Insight starter.
- [OpenTelemetry — Tracing SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/) — BatchSpanProcessor, queues, export schedules, force flush, and shutdown.
- [OpenTelemetry — OTLP Exporter](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — exporter timeouts, retries, and exponential backoff.
- [OpenTelemetry — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/) — retryable errors, throttling, Retry-After, and partial success.
- [OpenTelemetry — Java SDK](https://opentelemetry.io/docs/languages/java/sdk/) — SDK self-observability metrics and batch processor metrics.
- [Spring Framework — Context Propagation](https://docs.spring.io/spring-framework/reference/integration/observability.html) — context propagation across execution boundaries.

> **Version note:** property names, starters, and self-observability metrics depend on the Spring Boot/OpenTelemetry SDK version. The defaults in this lesson reference current Spring Boot 4.2/OpenTelemetry Java; verify the configuration metadata and runtime metrics of your production version before applying. This lesson was drafted in STEP 4; technical Content QA belongs to a separate step.
