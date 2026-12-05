# Keeping the Exporter from Slowing Down Business Logic

> **Chapter:** Export traces  
> **Context:** Spring Modulith Documentation & Observability — exporting module entry spans and Spring Boot application traces to an observability system while keeping business latency stable when the collector or backend runs into trouble.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between ending a span, queuing a span, batch exporting, and collector ingestion.
2. Explain why **BatchSpanProcessor** decouples network I/O from the request path and why **SimpleSpanProcessor** can increase latency.
3. Configure queue size, batch size, schedule delay, export timeout, and OTLP timeout in Spring Boot.
4. Estimate queue size from span generation rate and tolerable outage duration.
5. Understand backpressure, full queues, retries, timeouts, and dropped data; avoid treating a large queue as a fix for chronic backend overload.
6. Use sampling, OpenTelemetry Collector, and graceful shutdown to balance latency, trace completeness, and operational cost.
7. Verify the exporter using metrics, logs, load tests, and slow or disconnected collector scenarios.

## 2. Why Can Trace Export Impact Requests?

A module entry span is typically created when a call enters a Spring component belonging to an application module's API. When the span ends, the system must send span data to a backend such as Tempo, Jaeger, Zipkin, or an OTLP-accepting service.

If network transmission happens directly on the thread handling the request, the request may have to wait for:

- Connecting to the collector or backend.
- DNS, TLS handshake, and authentication.
- Sending the payload and waiting for a response.
- Retrying when the endpoint temporarily fails.

When the backend slows down, these waits can increase response times, tie up threads longer, and create cascading pressure on thread pools.

The goal of an export architecture is to **record spans quickly in the application, then send them in batches on a separate worker**. This keeps most network I/O off the business processing path.

~~~mermaid
flowchart LR
    Request["Request thread<br/>orders / payments"] --> Span["End module span"]
    Span --> Queue["BatchSpanProcessor<br/>bounded queue"]
    Queue --> Worker["Export worker thread"]
    Worker --> Exporter["OTLP SpanExporter"]
    Exporter --> Collector["OpenTelemetry Collector"]
    Collector --> Backend["Tempo / Jaeger / backend"]
~~~

The diagram shows the typical pipeline using OpenTelemetry **BatchSpanProcessor**. The business thread still pays the cost of creating the span, recording attributes, and enqueuing the span; it does not wait for the exporter's full network round-trip in the batching model.

## 3. Distinguishing SpanProcessor and SpanExporter

These two components have distinct responsibilities:

| Component | Role | Key Question |
| --- | --- | --- |
| **SpanProcessor** | Receives a span when it ends, deciding whether to process immediately or queue/batch it | When and on which thread is the span handed off? |
| **SpanExporter** | Sends span batches out of process via OTLP, Zipkin, or another protocol | Where and how is data sent? |
| **OpenTelemetry Collector** | Receives, processes, filters, batches, retries, or forwards telemetry | How can data be aggregated and routed at the infrastructure tier? |
| **Trace backend** | Stores and queries traces | Where do operators inspect traces? |

**SpanExporter alone does not guarantee asynchronous delivery. SpanProcessor decides how the exporter is invoked.** In the OpenTelemetry Java SDK:

- **BatchSpanProcessor** collects sampled spans into a bounded queue, then exports them in batches via a worker.
- **SimpleSpanProcessor** sends each sampled span as soon as it ends. Because exporter calls can run on the thread ending the span, avoid using this for network exporters on the request path without evaluating the impact.

A BatchSpanProcessor still calls SpanExporter on its worker; batching does not eliminate the exporter, nor does it eliminate CPU/memory cost on the request thread.

## 4. How Batch Export Protects the Business Path

With BatchSpanProcessor, when a span ends:

1. The processor receives the recorded, sampled span.
2. The span is placed into a bounded internal queue.
3. The export worker groups multiple spans into a batch when the batch threshold or export schedule is reached.
4. The exporter sends the batch to the collector.
5. After handling the batch, the processor continues pulling from the queue.

~~~mermaid
sequenceDiagram
    participant App as Request / module thread
    participant BSP as BatchSpanProcessor
    participant Q as Queue
    participant W as Export worker
    participant OTLP as OTLP exporter
    participant C as Collector
    App->>BSP: onEnd(span)
    BSP->>Q: enqueue span
    Note over App,Q: Request continues after writing span to queue
    W->>Q: take batch
    Q-->>W: up to maxBatchSize spans
    W->>OTLP: export(batch)
    OTLP->>C: OTLP request
    C-->>OTLP: ACK / error
    OTLP-->>W: export result
~~~

Batching reduces network calls, reuses connections, and avoids forcing every request to wait on the backend. Still, if the queue fills up or a custom processor/exporter blocks synchronously, the application can still feel the impact.

### 4.1. Do not confuse export delay with request latency

**schedule-delay** is the scheduled interval between batch exports when the batch threshold has not yet been reached; it is not time the request waits. Consequently, traces may show up in the backend later than when the request finished.

If you lower the delay:

- Traces arrive at the backend sooner.
- Batches may be smaller, resulting in more transmissions.

If you raise the delay:

- Larger batches have time to accumulate.
- Data waits longer before export.

Choose the delay based on near-real-time lookup needs and collector capacity; do not set it overly low just to see traces immediately after refreshing.

## 5. Configuring Spring Boot with OpenTelemetry OTLP

The examples below use **Spring Boot 4.2** with OpenTelemetry/OTLP. Spring Boot provides starters and auto-configuration to integrate Micrometer Tracing with OpenTelemetry.

Dependency:

~~~xml
<!-- pom.xml: version managed by Spring Boot dependency management -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-opentelemetry</artifactId>
</dependency>
~~~

In a Spring Modulith application, you still need the appropriate observability dependency to emit module entry observations/spans, such as the Spring Modulith Insight starter matching your BOM:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

### 5.1. Example queue, batch, and timeout configuration

~~~yaml
# application.yml — starting example for Spring Boot 4.2
management:
  tracing:
    sampling:
      probability: 0.10

  opentelemetry:
    tracing:
      export:
        schedule-delay: 2s
        max-queue-size: 4096
        max-batch-size: 512
        timeout: 20s
        otlp:
          endpoint: "http://otel-collector:4318/v1/traces"
          transport: http
          connect-timeout: 2s
          timeout: 8s
          compression: gzip
~~~

Key properties:

| Property | Meaning | Default in Boot 4.2 |
| --- | --- | ---: |
| **management.opentelemetry.tracing.export.schedule-delay** | Interval between scheduled exports | **5s** |
| **management.opentelemetry.tracing.export.max-queue-size** | Maximum spans held in queue before new spans may be dropped | **2048** |
| **management.opentelemetry.tracing.export.max-batch-size** | Maximum spans in one export batch; must not exceed queue size | **512** |
| **management.opentelemetry.tracing.export.timeout** | Maximum duration for one processor export before cancellation | **30s** |
| **management.opentelemetry.tracing.export.otlp.connect-timeout** | Time limit to establish connection to collector | **10s** |
| **management.opentelemetry.tracing.export.otlp.timeout** | Maximum duration for an OTLP export call, including DNS/connect/send/response and retries within budget | **10s** |

The values in YAML are **starting examples for testing**, not fixed recommendations for every workload. Here, the queue is raised to 4096 to absorb brief bursts; the processor timeout is 20 seconds, while each OTLP call has an 8-second timeout.

The signal-specific endpoint is declared in full with **/v1/traces**. If you use the shared **management.opentelemetry.otlp.endpoint** property instead of the signal-specific endpoint, Spring Boot appends the appropriate signal path when applying HTTP fallback. Do not append the path a second time when configuring the full signal-specific endpoint.

### 5.2. Sampling also affects export load

By default, Spring Boot samples a small fraction of requests to limit trace volume sent to the backend. The **management.tracing.sampling.probability** property controls this rate; a value of **0.10** corresponds to roughly 10% of traces selected at the root under ratio sampling, depending on parent-based policy.

- Lowering the sampling rate reduces the number of spans queued and exported.
- Raising the sampling rate lets you investigate more requests, at higher CPU, memory, bandwidth, and storage cost.
- Do not set 100% sampling in production just to populate dashboards with more data.

Sampling happens before spans are exported. If the application head-samples and drops a trace at the source, the collector cannot recover spans that were never sent.

## 6. Sizing the Queue Based on Real Load

A bounded queue is a buffer absorbing bursts or brief collector outages. An initial estimate:

~~~text
required queue ≈ spans generated per second
                 × outage duration to absorb
                 + headroom
~~~

Example:

- The application creates an average of 250 sampled spans/second.
- You want to absorb an outage lasting roughly 8 seconds.
- Spans to hold temporarily: **250 × 8 = 2,000**.
- You might test a queue of 3,000–4,096 and re-measure under real load.

This is only a **span count estimate**, excluding memory footprint per span, attribute/event counts, export speed once the collector recovers, and instance count. Spans carrying heavy metadata can consume significantly more memory.

### 6.1. Queues do not solve sustained overload

Let:

- **Rin:** rate at which spans are created and enqueued.
- **Rout:** rate at which the worker exports successfully.

If Rout exceeds Rin long enough, the queue drains. If Rout stays continuously below Rin, the queue grows until full, regardless of initial capacity.

~~~mermaid
flowchart TD
    A["Span rate Rin"] --> Q["Bounded queue"]
    Q --> W["Export throughput Rout"]
    W --> B["Collector / backend"]
    Q --> C{"Queue full?"}
    C -->|"No"| D["Keep accepting spans"]
    C -->|"Yes"| E["New spans dropped<br/>per processor policy"]
    E --> F["Watch queue/drop metrics<br/>reduce load or add capacity"]
~~~

When the queue fills, OpenTelemetry BatchSpanProcessor should not turn requests into indefinite waits just to save telemetry. Queues are bounded and spans may be dropped. This is a deliberate trade-off: protect the application from unbounded memory growth, while monitoring to detect lost traces.

## 7. Tuning Batch Size and Schedule Delay

| Adjustment | Positive Effect | Risk / Trade-off |
| --- | --- | --- |
| Increase **max-batch-size** | Fewer network requests, better throughput utilization | Larger payloads, higher memory and per-batch processing time |
| Decrease **max-batch-size** | Smaller batches, faster export feedback in some scenarios | More requests, higher network overhead |
| Increase **schedule-delay** | More time to accumulate spans | Traces arrive later at the backend |
| Decrease **schedule-delay** | Traces appear sooner | More small batches, higher overhead |
| Increase **max-queue-size** | Absorbs bursts or brief outages longer | Higher heap usage; cannot fix sustained throughput deficits |

Guidelines:

1. Start with a moderate batch size (e.g., 512) and a schedule delay of a few seconds.
2. Measure queue occupancy, dropped spans, actual batch size, and export duration.
3. Increase batch size if workers send many small batches and the collector can accept larger batches.
4. Increase queue size only with evidence of brief bursts and sufficient heap headroom.
5. Re-evaluate under production-like load; never pick parameters from a single local run.

## 8. Timeouts: Separating Connection, Export Request, and Processor

Three timeouts serve different roles:

| Timeout | Bounds | When Exceeded |
| --- | --- | --- |
| Connect timeout | Time to establish a connection to the collector | Connection cannot be established within limit |
| OTLP exporter timeout | Whole batch export call, including connect, payload send, response wait, and retries within budget | Exporter returns failure/timeout |
| Batch processor export timeout | Time the processor allows one export to run before canceling | Processor terminates the export per its timeout |

In the section 5 config example:

- Connect at most 2 seconds.
- OTLP call at most 8 seconds.
- Processor allows export at most 20 seconds.

The processor timeout should be seen as an outer bound on one batch-processing turn; the exporter timeout bounds the OTLP call. Poorly chosen timeouts can tie up workers, grow queues, and drop spans when queues fill.

**Timeout too long:** workers can get stuck when the collector stops responding.  
**Timeout too short:** normal network jitter can fail batches.  
**No timeout:** workers can hang indefinitely and back up the queue.

## 9. Retries and Backoff on Transient Collector Failures

OTLP specifies that exporters should handle transient errors with **exponential backoff and jitter**. Each attempt and retry wait is bounded by the remaining export timeout; the exporter must not stretch indefinitely due to network errors.

Conceptual flow:

~~~mermaid
flowchart TD
    A["Export batch"] --> B["Send OTLP request"]
    B --> C{"Outcome"}
    C -->|"Success"| D["Mark batch exported"]
    C -->|"Transient error"| E["Increasing backoff + jitter"]
    E --> F{"Timeout budget left?"}
    F -->|"Yes"| B
    F -->|"No"| G["Finish with failure<br/>record error"]
    C -->|"Non-retryable error"| G
~~~

Retries help during brief collector restarts or transient network blips. However:

- Retries keep the worker busy and grow the application-side queue.
- Retries cannot guarantee delivery if the backend stays down for a long time.
- When the timeout budget expires, the batch may fail and spans may be lost from the in-memory pipeline.
- Do not wrap an infinite retry loop outside the exporter; layered retries multiply wait times and trigger retry storms.

## 10. Placing OpenTelemetry Collector Between Applications and Backends

A common architecture:

~~~mermaid
flowchart LR
    subgraph App["Application pods"]
        A["orders / payments<br/>BatchSpanProcessor"]
    end
    A -->|"OTLP HTTP/gRPC"| Agent["Collector agent<br/>close to application"]
    Agent -->|"batch / retry / routing"| Gateway["Collector gateway"]
    Gateway --> Tempo["Tempo / Jaeger"]
    Gateway --> Other["Other backend"]
~~~

The Collector decouples backend configuration from individual services, standardizes resource attributes, filters data, batches, and routes to multiple destinations. A collector agent close to applications reduces network latency and prevents every application from managing multiple backend connections.

### 10.1. Illustrative collector pipeline

A condensed configuration illustrating receiver, processor, and exporter:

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
  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  otlp:
    endpoint: tempo-gateway:4317
    # Configure TLS/auth according to the deployment environment.

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

This is a **structural example**; exporter names, TLS, and queue/retry options must be checked against your active OpenTelemetry Collector version. In production, security, memory limiter, sending queue, retries, and resource limits must each be evaluated.

The Collector does not turn an application's in-memory queue into durable storage. If the Collector also holds queues in RAM and is killed abruptly, unsent data can be lost. If telemetry must survive restarts or extended network outages, use a dedicated durable buffering tier (such as a message broker or appropriate persistent queue) with capacity limits and full-queue policies.

## 11. Sampling and Tail Sampling

Sampling reduces how many traces must be recorded and exported:

- **Head sampling:** decided early at the start of a trace; unsampled spans never enter the normal export pipeline.
- **Tail sampling:** the collector decides after observing enough trace data, such as keeping traces with errors or high latency.

For tail sampling, the collector must receive all relevant spans of a trace before deciding. If the application already head-sampled away part of the traces, the collector cannot tail-sample data it never received. In multi-collector setups, ensure spans belonging to the same trace route to the same tail-sampling decision point or an architecture supporting distributed decisions.

Sampling eases queue and backend pressure, though it can reduce visibility into ordinary requests. Pick a policy around operational questions: keep errors, high latency, critical routes/modules, or a baseline percentage of remaining traces.

## 12. Graceful Shutdown and Risk of Losing Spans

Batch queues usually reside in process memory. When the application stops:

1. Stop accepting new requests per application shutdown lifecycle.
2. Finished spans still in the queue must be flushed by the processor/exporter.
3. The SDK closes exporters and related resources.
4. The process exits after shutdown completes or the grace period expires.

If a container is killed immediately, a host loses power, or the process crashes, data in the RAM queue can be lost. Therefore:

- Allow the Spring `ApplicationContext` to close cleanly so the SDK shuts down via lifecycle hooks.
- Set the platform's termination grace period long enough for shutdown to finish, while still clearly bounded.
- With manually managed SDKs, call **forceFlush()** and **shutdown()** per API and wait within a finite timeout.
- Never create a second **SdkTracerProvider** when Spring Boot auto-configures one; two pipelines easily duplicate spans and complicate shutdown.
- If zero trace loss is mandatory, use a durable buffering tier; an in-memory `BatchSpanProcessor` is not a durable queue.

## 13. Monitoring the Exporter and Queue Directly

Do not check only whether traces appear in the UI. Monitor the entire export pipeline:

| Metric | Meaning | Warning Sign |
| --- | --- | --- |
| Queue size / capacity | Pending spans relative to limit | Queue stays near full |
| Spans processed/dropped | Spans processed, exported, or dropped | Rising **queue_full** errors |
| Export duration | Time to handle each batch | Rising alongside queue size |
| Export failures | Failed export count | OTLP errors, timeouts, HTTP/gRPC statuses |
| Batch size | Spans per transmission | Batches too small or constantly hitting max |
| Collector accepted/refused | Spans accepted or rejected by collector | Receiver overloaded or memory limiter triggered |

The OpenTelemetry Java SDK can expose self-observability metrics for `BatchSpanProcessor` and exporters, such as:

- **otel.sdk.processor.span.queue.capacity**
- **otel.sdk.processor.span.queue.size**
- **otel.sdk.processor.span.processed**
- **otel.sdk.exporter.span.inflight**
- **otel.sdk.exporter.span.exported**

Exact names and availability depend on SDK version and enabling SDK internal telemetry. Verify actual meters rather than assuming every Spring Boot version exposes those exact names out of the box.

Looking only at the backend UI and seeing few traces does not tell you whether the cause is sampling, queue drops, export timeouts, collector rejections, or a bad query. Self-metrics and exporter logs separate these causes.

## 14. How to Verify the Exporter Does Not Slow Down Business Logic

Run a controlled comparison test:

1. Run the Spring Modulith application with module entry spans and the OTLP exporter functioning normally.
2. Send a steady workload and measure p50/p95/p99 latency and throughput of business endpoints.
3. Record queue size, export duration, errors, and dropped spans.
4. Make the collector respond slowly or disconnect temporarily during a controlled window.
5. Keep sending the workload and re-measure business latency; confirm requests do not wait on OTLP network round-trips under batching.
6. Watch the queue grow; once capacity is reached, inspect dropped span counts and error logs/metrics.
7. Restore the collector; confirm the queue drains if export throughput exceeds span arrival rate and returns to normal.
8. Restart the application via graceful shutdown and verify queued finished spans flush within the allowed time.
9. Compare results under lower vs. higher sampling to quantify the trade-off between trace coverage and overhead.

### 14.1. Evaluation criteria

| Outcome | Meets Goal? | Interpretation |
| --- | --- | --- |
| Backend slow yet business p95/p99 stays near baseline | Yes | Batch export keeps network I/O off the request path |
| Queue grows during outage then drains after collector recovers | Yes | Queue absorbs short outages |
| Queue fills and span drops trigger alerts | Yes for app protection; assess trace loss | Bounded queue prevents unbounded memory growth |
| Queue fills with no alerting metrics/logs | No | Trace loss goes undetected |
| Request latency spikes when collector slows | No | Likely using synchronous processor/exporter or custom blocking code |
| Queue does not drain after collector recovers | No | Export throughput cannot keep up, retries/timeouts or collector still overloaded |

Never aim for "zero trace loss ever" by letting queues grow unbounded. Define SLOs for the telemetry pipeline and decide explicitly whether the application prioritizes business availability or preserving full telemetry under overload.

## 15. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using **SimpleSpanProcessor** with a network exporter | Export can run on the thread ending the span | Use batch processor via auto-configuration or equivalent |
| Queue too small for brief bursts | Spans drop prematurely | Estimate from span rate × outage window, measure heap |
| Queue huge to mask chronic overload | High memory use, traces still lag export | Scale collector/backend throughput, lower sampling, bound queue |
| **max-batch-size** larger than queue size | Invalid or rejected configuration | Ensure batch size ≤ queue size |
| Schedule delay too low | Many tiny batches, excessive network requests | Tune to needed visibility delay |
| OTLP timeout too long | Workers hold batches too long, queues pile up | Set finite connect/export timeouts and monitor retries |
| Unbounded retries at multiple layers | Retry storms, extra load right as backend recovers | Keep retries bounded with backoff/jitter and clear deadlines |
| 100% sampling in production | Volume, cost, and queue pressure surge | Use an appropriate sampling policy |
| App queue monitored, collector ignored | Blind to downstream rejections | Watch Collector receiver, processor, and exporter metrics |
| Creating custom OTel SDK alongside Boot | Two tracer providers, duplicate spans, tricky shutdown | Use one clearly managed pipeline |
| Process killed before flush | RAM-queued spans lost | Graceful shutdown or durable buffering if required |
| Custom exporter blocks span-ending thread | Business latency rises | Place custom exporter behind batch processor, avoid synchronous I/O in callbacks |

## 16. Configuration Differences Between Spring Boot 3.5 and 4.2

OpenTelemetry configuration namespaces changed across Spring Boot lines. Do not copy Boot 4.2 YAML verbatim into a Boot 3.5 project.

| Setting | Spring Boot 3.5 | Spring Boot 4.2 |
| --- | --- | --- |
| Batch queue | **management.tracing.opentelemetry.export.max-queue-size** | **management.opentelemetry.tracing.export.max-queue-size** |
| Batch size | **management.tracing.opentelemetry.export.max-batch-size** | **management.opentelemetry.tracing.export.max-batch-size** |
| Schedule delay | **management.tracing.opentelemetry.export.schedule-delay** | **management.opentelemetry.tracing.export.schedule-delay** |
| Processor timeout | **management.tracing.opentelemetry.export.timeout** | **management.opentelemetry.tracing.export.timeout** |
| OTLP endpoint/timeout | **management.otlp.tracing.*** group | **management.opentelemetry.tracing.export.otlp.*** group |

The table covers the main namespaces in the respective Spring Boot docs; starters, exporters, and other properties may also differ. Always check the Application Properties Appendix for the **exact minor/major version** you use.

## 17. Hands-On Exercise: Simulating a Slow Exporter

**Context:** a Spring Boot application has two application modules **orders** and **payments**. An order-creation request creates an HTTP span and module entry spans. The OTLP collector runs outside the application process.

Steps:

1. Add the appropriate OpenTelemetry starter and Spring Modulith Insight/observability per your project BOM.
2. Configure the OTLP endpoint, `BatchSpanProcessor` queue 4096, batch 512, and finite timeouts.
3. Set 10% sampling for a test profile; verify normal traces appear in the backend.
4. Record baseline p50/p95/p99 latency and throughput with a healthy collector.
5. Simulate a slow or unreachable collector for 10 seconds; keep sending requests.
6. Check business latency, queue size, export duration, and dropped spans.
7. Restore the collector; verify the queue drains if export throughput exceeds span arrival rate.
8. Try shrinking the queue to observe full-queue behavior; record alerts and lost span counts.
9. Try enlarging the queue and compare heap usage; do not treat a larger queue as a fix if export rate remains below span generation rate.
10. Stop the application via graceful shutdown and check whether finished spans flush before the process exits.

Result template:

| Metric | Healthy Collector | Slow Collector | After Recovery |
| --- | --- | --- | --- |
| Business p95 latency | Record baseline | Compare with baseline | Returns near baseline |
| Queue occupancy | Low/stable | Rises | Drops |
| Export failures | Low | May rise | Drops |
| Dropped spans | Negligible | May rise if queue fills | Stops rising once stable |
| Export throughput | Sufficient for load | Drops | Must exceed span arrival rate to drain queue |

**Passing criteria:** explain why batch export does not wait on network I/O on the request path; configure queue/batch/timeouts; identify when queues fill; demonstrate impact using latency and export metrics; state the limits of RAM-buffered data on shutdown/crash.

## 18. Key Takeaways

To keep the exporter from slowing down business logic, design the pipeline as a chain:

~~~text
Module span ends
       ↓
BatchSpanProcessor receives span
       ↓
Bounded queue in application
       ↓
Worker sends batch over OTLP
       ↓
Collector processes and forwards
       ↓
Trace backend
~~~

Batch export decouples network I/O from request threads, yet **does not guarantee zero telemetry loss**. Queues must be bounded; timeouts and retries must have limits; sampling must fit the load; collectors must be monitored; shutdown must allow time to flush. When queues fill, prioritize keeping the application healthy and detecting dropped spans rather than letting telemetry exhaust memory or stall requests indefinitely.

With Spring Modulith, module entry spans provide evidence of operations crossing module boundaries. To validate architecture in production, pair them with the module graph, Actuator module metadata, event publication metrics, and context propagation. The exporter is part of the observability pipeline; its reliability must be measured and operated like any infrastructure component.

### References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — Micrometer Tracing, OTLP starter, sampling, and trace export.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — OpenTelemetry integration and context/observability configuration.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/) — queue, batch, schedule delay, timeouts, and OTLP exporter properties.
- [OpenTelemetry Java — Manage Telemetry with SDK](https://opentelemetry.io/docs/languages/java/sdk/) — BatchSpanProcessor, SimpleSpanProcessor, SpanExporter, queues, and self-observability.
- [OpenTelemetry — OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — timeouts, transient errors, and retry backoff/jitter.
- [OpenTelemetry — Configuration Types Reference](https://opentelemetry.io/docs/specs/otel/configuration/types/) — queue size, batch size, schedule delay, and export timeout.
- [OpenTelemetry — Collector Documentation](https://opentelemetry.io/docs/collector/) — collector receivers, processors, exporters, and pipelines.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — module entry spans and observability for application modules.

> **Version note:** main configuration examples in this lesson use Spring Boot 4.2 and OpenTelemetry OTLP. Spring Boot 3.5 uses a different exporter namespace; verify documentation for your project's exact version and BOM. Queue/batch/timeout numbers in examples are starting points for load testing, not universal optimal settings. This lesson completes STEP 4 in content; technical Content QA belongs to a separate step.