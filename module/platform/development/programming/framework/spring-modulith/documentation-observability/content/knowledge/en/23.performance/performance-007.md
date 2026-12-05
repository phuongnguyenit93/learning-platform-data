# Telemetry Queue Limits

> **Chapter:** Performance  
> **Learning Module:** SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY  
> **Focus:** Use Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application. Learn module graphs, Actuator, event metrics, tracing, and context propagation to validate modular architecture at runtime.

## 1. Why Limit Telemetry Queues?

Spring Modulith can instrument calls into application modules and event listeners to produce observations, metrics, or spans. For instance, an order completion request passes through order, inventory, payment, and notification modules. These spans enter the tracing pipeline for export to an OpenTelemetry Collector and trace backend.

When the backend slows down or loses connectivity, telemetry continues to be produced. If every component buffered data unboundedly in RAM, the application or Collector could run out of memory. If queues are too small, telemetry is dropped as soon as creation rate exceeds export rate. Therefore, queues need clear limits and overflow handling policies.

A typical pipeline:

~~~mermaid
flowchart LR
    App["Spring Boot + Spring Modulith"]
    Obs["Micrometer Observation / Tracing"]
    SDK["OTel SDK BatchSpanProcessor"]
    OTLP["OTLP exporter"]
    Receiver["Collector receiver"]
    Limit["memory_limiter"]
    Batch["batch processor"]
    Queue["Exporter sending queue"]
    Backend["Trace backend"]

    App --> Obs --> SDK --> OTLP --> Receiver
    Receiver --> Limit --> Batch --> Queue --> Backend
~~~

Queues do not make the backend faster. They only absorb rate differences over a finite window. If arrival rate remains higher than send rate, the queue will eventually fill.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish in-application queues from the OpenTelemetry Collector sending queue.
2. Explain how BatchSpanProcessor batches and exports spans.
3. Configure queue limits for Spring Boot 4.x and 3.5.
4. Configure Collector queues, retries, and persistent storage.
5. Estimate capacity from ingest rate, export rate, and backend outage duration.
6. Understand overflow, drops, retries, backpressure, and WAL.
7. Monitor queue size, queue capacity, enqueue failures, and the memory limiter.
8. Test queue saturation and pinpoint the bottlenecked layer.
9. Avoid growing queues unboundedly or pushing excessive load onto the backend.

## 2. Distinguishing Queue Types in the Telemetry Pipeline

In a system using Spring Modulith, a single trace may pass through multiple buffers. Each queue has its own unit of measurement and overflow policy.

| Component | Retained Data | Limit Unit | When Full |
|---|---|---|---|
| OpenTelemetry BatchSpanProcessor in app | Completed spans eligible for export | Span count | Drops new spans per SDK policy |
| OpenTelemetry BatchLogRecordProcessor | Recorded log records | Log record count | Drops log records when queue is full |
| Micrometer metrics registry | Meter state and periodic export data | Does not share BSP queue | Exports per registry/step; depends on registry |
| Collector exporter sending queue | Trace, metric, or log batches awaiting backend send | Requests, items, or bytes depending on sizer | Rejects/drops or blocks if overflow configured |
| Collector persistent queue | Pending batches written to storage | Queue capacity and storage capacity | Can fill by capacity or disk space |
| Message queue such as Kafka | Messages between collector tiers | Bytes, partitions, and retention | Depends on quota, retention, and producer policy |

**Telemetry queues are not Spring Modulith's Event Publication Registry.** The Event Publication Registry tracks event delivery state to transactional listeners. Telemetry queues only hold observation data awaiting export. Never use event publication counters or publication status to infer that an OTLP queue is full.

### 2.1. In-Application Queue

For tracing, the OpenTelemetry SDK typically uses BatchSpanProcessor. When a span ends and is recorded, the processor enqueues it. A background worker pulls spans in batches and sends them to the exporter.

This queue lives inside the Spring Boot process. It prevents request threads from waiting synchronously while each span is sent to the backend. If the exporter lags behind span creation for long enough, the queue steadily grows.

### 2.2. Sending Queue in the Collector

The Collector receives data from applications via OTLP. A Collector exporter can use a sending queue to decouple receiving rate from backend send rate. When the backend is slow or paused, the Collector retains batches and retries.

Collector queues typically measure in requests/batches rather than individual spans. Changing the sizer to items or bytes changes the capacity unit. Read your exact exporter configuration and running Collector metrics before calculating.

### 2.3. Queues Are Not Durable Storage by Default

In-memory queues lose their contents if the process crashes or restarts. A persistent queue writes batches to disk/WAL, enabling recovery after restarts within storage and retry policy limits.

Persistent queues still have finite capacity. They do not guarantee unbounded retention and do not replace dedicated message queues when high durability across multiple network boundaries is needed.

## 3. How Does BatchSpanProcessor Work?

BatchSpanProcessor accepts finished spans, holds them in a queue, and exports under any of these conditions:

- The next export interval arrives (schedule delay).
- The queue holds enough spans to form a batch (max batch size).
- The application triggers force flush or shutdown.

Key parameters:

| Parameter | Meaning | Common Default |
|---|---|---:|
| max-queue-size | Maximum spans held in the queue | 2048 |
| max-batch-size | Maximum spans in a single export | 512 |
| schedule-delay | Maximum wait between two exports | 5 seconds |
| timeout | Maximum time for one export before cancellation | 30 seconds |

Max batch size must be less than or equal to max queue size.

### 3.1. What Happens When the Queue Is Full?

When the queue reaches capacity, BatchSpanProcessor cannot store additional spans. Under standard processor behavior, new spans are dropped instead of blocking business requests indefinitely.

That means:

- Order placement requests can still succeed.
- Traces may miss some spans.
- The backend may receive incomplete traces.
- The application does not necessarily fail business requests just because a telemetry queue overflows.

This is an application-protection design choice. Observability should not block every user request simply because the trace backend temporarily loses connectivity.

### 3.2. Role of Batch Size

Large batches reduce exporter calls and can improve throughput, at the cost of a larger memory footprint per export and longer delay waiting to fill a batch.

Small batches ship data more frequently, but can increase network overhead, CPU usage, and request volume to the Collector.

Do not habitually set batch size equal to queue size. Leave headroom in the queue for incoming spans arriving while the current batch is being exported.

### 3.3. Role of Schedule Delay and Timeout

Reducing schedule delay can make traces appear sooner in the backend, while increasing export frequency under low load. Increasing timeout does not make the exporter faster; it only grants a single export more time to complete.

BatchSpanProcessor timeout and OTLP exporter timeout are two limits at two layers. Configure HTTP/gRPC exporter timeout compatibly with the processor's overall timeout so a single network call does not hold the worker longer than the processor allows.

## 4. Configuring Queues in Spring Boot 4.x

In Spring Boot 4.x, OpenTelemetry tracing is configured under the management.opentelemetry.tracing.export.* namespace.

Example:

~~~yaml
spring:
  application:
    name: shop-service

management:
  tracing:
    sampling:
      probability: 0.1

  opentelemetry:
    tracing:
      export:
        max-queue-size: 4096
        max-batch-size: 512
        schedule-delay: 5s
        timeout: 30s
        otlp:
          endpoint: "http://otel-collector:4318/v1/traces"
          transport: http
          timeout: 10s
~~~

Meaning:

- max-queue-size: 4096 allows holding up to 4,096 spans in the BatchSpanProcessor queue.
- max-batch-size: 512 caps each export at 512 spans.
- schedule-delay: 5s triggers scheduled exports if the batch is not full.
- timeout: 30s caps a single export operation at the processor layer.
- otlp.timeout: 10s caps the call to the Collector at the OTLP exporter layer.
- sampling.probability: 0.1 samples roughly 10% of traces under current policy; the queue receives sampled spans, not all generated spans.

These values are starting points for experimentation. Tune them based on throughput, span size, and Collector export capacity.

### 4.1. Property Names Differ from Raw OpenTelemetry SDK

Spring Boot 4.x maps OpenTelemetry environment variables such as OTEL_BSP_MAX_QUEUE_SIZE to the corresponding Spring Boot properties. When using Spring Boot auto-configuration, prefer Spring Boot's documented properties.

If you manually define OpenTelemetry beans or replace SDK auto-configuration, mapping behavior and Spring Boot observability integration may change. Do not mix multiple SDK configuration mechanisms without knowing which bean owns the TracerProvider.

## 5. Configuring Queues in Spring Boot 3.5

Spring Boot 3.5 uses a different namespace for BatchSpanProcessor:

~~~yaml
spring:
  application:
    name: shop-service

management:
  tracing:
    sampling:
      probability: 0.1
    opentelemetry:
      export:
        max-queue-size: 4096
        max-batch-size: 512
        schedule-delay: 5s
        timeout: 30s

  otlp:
    tracing:
      endpoint: "http://otel-collector:4318/v1/traces"
      transport: http
      timeout: 10s
~~~

Comparison table:

| Setting | Spring Boot 4.x | Spring Boot 3.5 |
|---|---|---|
| Span queue | management.opentelemetry.tracing.export.max-queue-size | management.tracing.opentelemetry.export.max-queue-size |
| Batch size | management.opentelemetry.tracing.export.max-batch-size | management.tracing.opentelemetry.export.max-batch-size |
| Schedule delay | management.opentelemetry.tracing.export.schedule-delay | management.tracing.opentelemetry.export.schedule-delay |
| Processor timeout | management.opentelemetry.tracing.export.timeout | management.tracing.opentelemetry.export.timeout |
| OTLP endpoint | management.opentelemetry.tracing.export.otlp.endpoint | management.otlp.tracing.endpoint |
| OTLP call timeout | management.opentelemetry.tracing.export.otlp.timeout | management.otlp.tracing.timeout |

Do not copy the Boot 3.5 namespace verbatim into Boot 4.x or vice versa.

### 5.1. Verifying Bound Values

When changing queue capacity, confirm the application actually bound your intended property. Check configuration metadata, the startup configuration report, or Actuator config properties in a secured internal environment.

Never expose `/actuator/configprops` completely to a public network because it can reveal sensitive configuration.

## 6. Logs and Metrics Have Separate Queues

BatchSpanProcessor's max-queue-size only bounds spans. It does not govern all telemetry signals.

### 6.1. OpenTelemetry Logs in Boot 4.x

If the application uses the OpenTelemetry logging pipeline in Spring Boot 4.x, BatchLogRecordProcessor has its own configuration:

~~~yaml
management:
  opentelemetry:
    logging:
      export:
        max-queue-size: 2048
        max-batch-size: 512
        schedule-delay: 1s
        timeout: 30s
~~~

BatchLogRecordProcessor commonly defaults to a 2,048 log record queue, batch size 512, and 1-second schedule delay. Verify your Spring Boot version and logging integration before applying.

### 6.2. Micrometer Metrics Do Not Use BatchSpanProcessor

Spring Boot uses Micrometer as its metrics API. When exporting Micrometer meters via OTLP, management.otlp.metrics.export.step sets the registry's export interval. It is not BatchSpanProcessor's max-queue-size.

Example:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: "http://otel-collector:4318/v1/metrics"
        step: 30s
~~~

Metric data may still pass through the Collector's sending queue afterward. Therefore, distinguish the registry's export step from Collector-side queuing.

## 7. Configuring the OpenTelemetry Collector Sending Queue

Collector exporters commonly include a sending queue and retry support. For exporters using the default exporter helper, queue capacity is commonly around 1,000 requests/batches, though individual exporters or distributions can override defaults. Always consult documentation for the exact component and version deployed.

Example Collector configuration using an OTLP receiver, memory limiter, batch processor, and persistent sending queue:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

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
    limit_percentage: 75
    spike_limit_percentage: 15

  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

exporters:
  otlp/backend:
    endpoint: otel-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage
      queue_size: 5000
      num_consumers: 10
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Key points:

- file_storage is the storage extension persisting the queue to disk/WAL.
- sending_queue.storage references the extension to enable a persistent queue.
- queue_size limits queue units according to the sizer; the default exporter helper commonly uses requests/batches.
- num_consumers controls how many workers pull batches from the queue for export.
- retry_on_failure configures exponential backoff and maximum retry elapsed time.
- max_elapsed_time: 10m allows retries for up to 10 minutes in this example.
- memory_limiter should appear first in the processor list to bound memory before downstream processors buffer more data.
- batch processor groups data before passing it to the exporter.

The `/var/lib/otelcol/storage` path must reside on a persistent volume with adequate capacity and write permissions. When running the Collector in Kubernetes, use a PersistentVolume/PersistentVolumeClaim matched to your deployment topology.

### 7.1. Queue Size Does Not Necessarily Mean Span Count

With a requests sizer, queue_size 5000 means at most roughly 5,000 requests/batches, not 5,000 spans. A single batch can hold hundreds or thousands of spans.

With an items sizer, the queue counts individual signal elements such as spans, metric points, or log records. With a bytes sizer, the queue is bounded by serialized/estimated data size per implementation.

Never compare a configured queue_size directly to span counts without converting units.

### 7.2. Be Careful When Batching at Multiple Tiers

The application already batches spans before sending. The Collector can batch again before exporting. Some exporters also support batching inside the sending queue.

Multi-tier batching can increase latency and memory without improving throughput. Pick a batching point suited to your pipeline, measure actual batch sizes, and avoid nested batch configs that merely add extra buffers.

## 8. Memory Limiter and Backpressure

Bounded queues must be paired with memory limits. Increasing queue size alone can let the Collector hold too many batches when the backend slows down.

Memory limiter uses a hard limit and a soft limit:

- limit_percentage or limit_mib sets the hard memory limit.
- spike_limit_percentage or spike_limit_mib creates a safety margin for memory spikes.
- When crossing the soft limit, the processor starts refusing data to relieve pressure.
- When crossing the hard limit, the processor can force garbage collection per configuration.

Memory limiter does not guarantee zero data loss. Receivers or upstream callers must retry on refused responses; if upstream does not retry or exhausts retries, data can still be lost.

### 8.1. Why Must memory_limiter Come First?

If processors transform or batch data before memory_limiter, that data may already consume extra memory before being checked. Placing memory_limiter first lets the Collector return backpressure earlier to receivers that support retries.

Typical order:

1. memory_limiter
2. Sampling/filtering to drop unnecessary data early.
3. Enrichment or transformation processors.
4. batch
5. Exporter sending queue.

Actual order also depends on processors that inspect request context and pipeline semantics.

### 8.2. block_on_overflow Can Increase Latency

When supported by an exporter, block_on_overflow: true makes callers wait when the queue is full until space frees up or the request times out. This is a form of backpressure, though it can increase latency and propagate timeouts back to receivers or sending services.

The default is typically non-blocking, returning an enqueue error when the queue is full. Enable blocking only after testing its effect on receivers, network timeouts, and upstream applications.

## 9. Persistent Queues and Retries Are Not Infinite Guarantees

In-memory queues lose contents on Collector crashes or restarts. Persistent queues use a WAL to store batches on disk and recover after Collector restarts.

Persistent queues fit well when:

- A Collector Gateway ingests critical telemetry from many services.
- The backend undergoes brief maintenance or restarts.
- A Collector restart should not immediately discard all buffered telemetry.
- Durable volumes and disk capacity runbooks are in place.

Persistent queues can still lose data when:

- Disk fills up, filesystem errors occur, or the volume becomes unavailable.
- The queue reaches capacity.
- Retries exceed max_elapsed_time.
- The backend does not recover within the allowed retention window.
- Storage is wiped or a volume is replaced improperly.

When very high durability across multiple network boundaries is required, you can place a dedicated message queue like Kafka between Agents and Gateways. That improves durability while adding operational cost, partitioning, retention, and consumer lag management.

### 9.1. Retries and Queue Capacity Must Be Sized Together

Raising max_elapsed_time without raising queue capacity can fill the queue before the retry window expires. Conversely, a huge queue with a short retry window still drops older batches during prolonged backend outages.

Design together:

- Ingest rate.
- Export rate when the backend is healthy.
- Acceptable outage window.
- Queue capacity and queue unit.
- Retry duration.
- Disk space if using a persistent queue.
- Recovery headroom and backlog drain rate after an outage.

## 10. Estimating Queue Capacity

A simple model estimates how many elements must be buffered:

\[
Q \geq (\lambda - \mu) \times T
\]

Where:

- \(\lambda\): telemetry arrival rate into the queue (items/second).
- \(\mu\): successful export rate from the queue (items/second).
- \(T\): outage duration to absorb (seconds).
- \(Q\): number of items to retain.

When the backend accepts zero data, \(\mu \approx 0\), so:

\[
Q \geq \lambda \times T
\]

### 10.1. Span Queue Sizing Example

Suppose a service generates 400 sampled spans/second and wants to buffer telemetry through a 120-second backend outage:

\[
Q \geq 400 \times 120 = 48\,000\ \text{spans}
\]

The default 2,048-span queue only holds roughly:

\[
2048 / 400 \approx 5.12\ \text{seconds}
\]

Surviving 2 minutes requires much higher capacity. However, do not raise the queue to 48,000 without measuring span memory footprint, as that queue could consume substantial application heap.

### 10.2. Converting to the Collector Queue

Suppose the Collector receives an average of 500 spans per request/batch. To hold 48,000 spans:

\[
Q_{requests} \approx 48\,000 / 500 = 96\ \text{requests}
\]

In practice, batch sizes vary with traffic, timeouts, and exporters. Use the observed batch size distribution rather than a single average if traffic has large bursts.

### 10.3. Estimating Memory

You can use the rough approximation:

\[
M_{queue} \approx Q \times S_{avg} \times H
\]

Where:

- \(Q\): item count.
- \(S_{avg}\): average in-memory size per item.
- \(H\): headroom factor for object overhead, batching, retries, and load variance.

Do not use compressed OTLP wire payload size as in-heap object size. Measure memory during a load test to calibrate \(S_{avg}\) and \(H\).

### 10.4. Choosing Headroom

Real capacity should exceed theoretical estimates to absorb bursts and measurement error. However, headroom cannot compensate for a backend whose sustained throughput stays below ingest.

If the queue climbs steadily after every load wave, the root issue is sustained throughput imbalance. Adding capacity only delays overflow.

## 11. How Sampling and Filtering Affect Queues

A queue only sees data that reaches its layer.

With head sampling in the application, spans are discarded before entering the BatchSpanProcessor queue, directly reducing buffering load. For example, 10% sampling can substantially reduce queue pressure when traces are relatively uniform.

With tail sampling in the Collector, applications still send spans to the Collector so the Collector can decide whether to keep or drop the full trace. Queues upstream of the tail sampler still bear incoming traffic load; do not size them based on the final post-tail-sampling retention ratio.

Ways to reduce telemetry load:

- Tune sampling probability by environment and traffic.
- Drop spans without operational value using controlled filters.
- Cap attribute/event counts per span.
- Avoid putting large payloads or sensitive data into spans.
- Avoid creating custom spans for every tiny method when existing instrumentation suffices.
- Align trace retention and sampling with investigative needs.

Do not slash sampling merely to mask an overloaded backend without evaluating the impact on production debugging capability.

## 12. Monitoring Queues and Alerting on Saturation

The Collector exposes internal metrics to monitor queues and data flow.

| Metric | Meaning |
|---|---|
| otelcol_exporter_queue_size | Units currently waiting in the sending queue |
| otelcol_exporter_queue_capacity | Capacity of the sending queue |
| otelcol_exporter_enqueue_failed_spans | Spans that failed to enqueue |
| otelcol_exporter_send_failed_spans | Spans that encountered errors sending to backend |
| otelcol_exporter_sent_spans | Spans exported successfully |
| otelcol_receiver_refused_spans | Spans refused by the receiver |
| otelcol_processor_refused_spans | Spans refused by a processor, e.g., memory limiter |

Prometheus metric suffixes or normalization can vary by Collector version and Prometheus reader setup. Inspect the actual internal metrics endpoint before writing alerts.

### 12.1. Queue Utilization Ratio

When queue size and capacity share the same unit:

~~~promql
otelcol_exporter_queue_size
/
clamp_min(otelcol_exporter_queue_capacity, 1)
~~~

The OpenTelemetry Collector scaling guide suggests considering scaling when queues consistently reach roughly 60–70% capacity. This is an operational signal to investigate, not a strict mandate for every system.

### 12.2. Alerting on Near-Full Queues

~~~promql
(
  otelcol_exporter_queue_size
  /
  clamp_min(otelcol_exporter_queue_capacity, 1)
) > 0.7
~~~

Require the condition to hold for several minutes to avoid alerting on short bursts:

~~~yaml
- alert: OTelExporterQueueNearCapacity
  expr: |
    (
      otelcol_exporter_queue_size
      /
      clamp_min(otelcol_exporter_queue_capacity, 1)
    ) > 0.7
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "OpenTelemetry exporter queue is nearing capacity"
    description: "Queue utilization has exceeded 70% for 5 minutes."
~~~

This example needs extra labels distinguishing exporter/service if Prometheus scrapes multiple Collectors or exporters. Keep helpful labels to locate the exact pipeline.

### 12.3. Alerting on Enqueue Failures

~~~promql
increase(otelcol_exporter_enqueue_failed_spans[5m]) > 0
~~~

Enqueue failures indicate data could not enter the sending queue. Investigate queue capacity, memory/disk, ingest rate, and export capacity.

### 12.4. Alerting on Send Failures

~~~promql
rate(otelcol_exporter_send_failed_spans[5m]) > 0
~~~

Send failures may be retried; they do not by themselves prove data loss. Correlate with queue size, enqueue failures, retry duration, and Collector logs to assess impact.

### 12.5. Monitoring the Application SDK Queue

The OpenTelemetry SDK defines semantic conventions for metrics such as:

- otel.sdk.processor.span.queue.size
- otel.sdk.processor.span.queue.capacity
- otel.sdk.processor.span.processed

These SDK metrics have evolving stability levels and support depends on SDK/version/exporter. Use them only if your application actually exports those internal metrics. Do not assume they appear automatically in every Spring Boot setup.

## 13. Distinguishing Full Queues from a Slow Backend

Queue growth is a symptom; find the underlying cause:

| Symptom | Likely Cause | What to Check |
|---|---|---|
| Queue grows, send failures rise | Backend or network failure | DNS, TLS, auth, endpoint, and backend health |
| Queue grows, send failures low, sent rate low | Slow backend processing or too few consumers | Export latency, consumer count, backend throughput |
| Queue full, enqueue failures rise | Insufficient capacity or prolonged outage | Queue size, retry window, and storage |
| Memory limiter refusals rise | Collector short on memory | Memory limit, batch size, queue footprint, and replicas |
| Receiver refusals rise | Collector cannot accept more data | Pipeline pressure, memory limiter, receiver, and upstream retries |
| Queue drops yet backend misses traces | Data may have been dropped or filtered | Enqueue failures, retry timeout, sampling, and backend queries |
| Queue stays near full after raising capacity | Chronic throughput imbalance | Backend capacity, network, and ingest rate |

Do not auto-scale the Collector when the backend is already the bottleneck. Adding Collectors or exporter consumers can push even more load onto the backend and worsen the incident.

## 14. Testing Queue Saturation

A useful test simulates ingest rate, export rate, and outage duration.

### Part A — Baseline

1. Run the Spring Boot application with Spring Modulith observability.
2. Send requests exercising interactions across multiple application modules.
3. Confirm spans appear in the Collector and backend.
4. Record spans/second, queue size, queue capacity, memory, and export latency.
5. Measure the baseline over a stable window.

### Part B — Ramping Load

1. Increase request rate in controlled steps.
2. Track post-sampling span creation rate.
3. Observe SDK and Collector queues if metrics are available.
4. Note when queues cross 60%, 70%, 90%, and when enqueue failures begin.
5. Compare successful export throughput against incoming throughput.

### Part C — Simulating Backend Outage

1. In a test environment, pause or block connectivity from the Collector to the backend.
2. Continue sending requests at a fixed rate.
3. Observe queue growth and retry activity.
4. Confirm queue saturation triggers the configured overflow behavior.
5. Verify Collector memory stays within resource limits.
6. Restore the backend and observe queue drain rate.
7. Verify traces become queryable in the backend once export finishes.

### Part D — Testing Collector Restart

1. Enable a persistent queue on a test volume.
2. Build up a backlog while the backend is unavailable.
3. Restart the Collector in the test environment.
4. Confirm the queue recovers from storage.
5. Restore the backend and verify queued batches resume exporting.
6. Test near-full disk to verify alerts and failure behavior.

### Expected Results Table

| Scenario | SDK Queue | Collector Queue | Result to Verify |
|---|---|---|---|
| Backend healthy | Low/stable | Low/stable | Export rate keeps up with ingest |
| Slow backend | May rise | Rising | Queue not yet full, latency climbs |
| Brief backend outage | Rises toward limit | Rises toward limit | Retries and buffers absorb disruption |
| SDK queue full | Drops new spans | May receive incomplete data | App still processes requests, telemetry incomplete |
| Collector queue full | App may see export errors or retries | Enqueue failures rise | Risk of batch loss |
| Collector restart with RAM queue | Unrelated | RAM queue lost | Pending data may be lost |
| Collector restart with WAL | Unrelated | Queue recovered if storage intact | Batches resume exporting |
| Backend recovers | Queue drops | Queue drains steadily | New traces appear, backlog normalizes |

These are expected lab outcomes, not test results from a cluster or backend already run inside this repository.

## 15. Runbook When Telemetry Queues Grow High

When queues cross thresholds, proceed in order:

### Step 1 — Identify Which Queue Is Filling

- BatchSpanProcessor queue in the application?
- Collector exporter sending queue?
- Persistent queue filling disk?
- Log or metrics pipeline queue?

Do not enlarge every queue at once.

### Step 2 — Determine Ingest and Drain Rates

Measure incoming data vs. successfully exported data. If ingest exceeds drain over a sustained window, the queue will keep climbing.

### Step 3 — Inspect Downstream

Check backend latency, error rates, network, TLS, authentication, quotas, and ingest capacity. If the backend is already overloaded, adding consumers can make matters worse.

### Step 4 — Trim Unnecessary Telemetry

Review sampling, filters, span attributes, event counts, and log volume. Cutting unneeded data is generally more effective than endlessly growing queues.

### Step 5 — Tune Queue and Retries

If outages are brief and resources permit, raise capacity deliberately. To survive Collector restarts, use a persistent queue on durable storage. Tune max_elapsed_time alongside queue capacity to match your acceptable outage window.

### Step 6 — Check Backpressure

If block_on_overflow is enabled, measure latency at receivers and upstream callers. Ensure request timeouts and retry policies do not trigger cascading retry storms.

### Step 7 — Verify Recovery

Queues should drain steadily, enqueue failures should stop increasing, send failures should return to baseline, and new telemetry should be queryable in the backend. Document how long backlog drain took and how much data may have been dropped.

## 16. Common Configuration Mistakes

### 16.1. Raising Queues Without Measuring Memory

Larger queues hold more objects in RAM. In the SDK, that raises application heap; in the Collector, it increases process memory footprint. Calculate capacity alongside item size and headroom.

### 16.2. Confusing Queue Capacity with Batch Size

Queue capacity is total buffered data; batch size is data sent per export call. They operate at different layers with different semantics and cannot substitute for one another.

### 16.3. Confusing Schedule Delay with Retry Interval

Schedule delay governs when BSP initiates a batch export. Retry interval governs the wait between retry attempts after a failed export. They control two separate stages.

### 16.4. Infinite Retries Without Persistent Storage

Unbounded retries with an in-memory queue can pin data in RAM until the process OOMs or the queue fills. Bound the queue and define explicit retry limits.

### 16.5. Using Persistent Queues Without Persistent Volumes

If storage sits on an ephemeral container filesystem, restarts or rescheduling can wipe the WAL. Persistent queues only protect across restarts when backed by truly durable storage.

### 16.6. Placing memory_limiter After batch

The batch processor can buffer data before the memory limiter inspects it. Place memory_limiter first in the pipeline to apply backpressure early.

### 16.7. Adding Exporter Consumers Without Checking the Backend

More consumers can speed up export if the Collector lacks workers. However, if the backend is already saturated, more consumers just add pressure. Inspect latency and send failures before tuning.

### 16.8. Failing to Monitor Enqueue Failures

Queue size can fluctuate or drop after discarding data. Watching queue size alone can miss incidents. Monitor enqueue failures and refused metrics in parallel.

### 16.9. Substituting Telemetry Queues for Event Durability

Trace and metric exporters can sample, drop, or exhaust retries. When business events require guaranteed delivery, use Spring Modulith's Event Publication Registry, a transactional outbox, or an appropriate message broker. Never treat telemetry queues as business queues.

## 17. Production Deployment Checklist

- [ ] Distinguished SDK, Collector, and metrics registry queues.
- [ ] Queue size and batch size units clearly defined.
- [ ] Max batch size is not larger than max queue size.
- [ ] Correct namespace configured for the Spring Boot version.
- [ ] Export timeout and OTLP request timeout aligned properly.
- [ ] Measured sampled spans/second and real export throughput.
- [ ] Queue capacity sized for chosen outage window with headroom.
- [ ] Memory budget accounts for queues, batches, and retries.
- [ ] Collector exporter configured with appropriate sending queue and retry policy.
- [ ] Persistent queue uses durable volume with disk alerts.
- [ ] memory_limiter placed first in the pipeline.
- [ ] Decided on block_on_overflow only after backpressure testing.
- [ ] Dashboards cover queue size/capacity, enqueue failures, send failures, and memory.
- [ ] Alerts configured for queue utilization and enqueue failures.
- [ ] Tested backend outages, Collector restarts, and queue saturation.
- [ ] Runbook exists for identifying which queue is full and draining backlogs.
- [ ] Telemetry queues are not used in place of event delivery or audit durability.

## 18. Key Takeaways

- Queues only absorb rate mismatches over a finite window; they do not make the backend faster.
- BatchSpanProcessor buffers spans in the application process; a full queue drops spans without blocking business requests.
- Spring Boot 4.x and 3.5 use different tracing queue property namespaces.
- Collector exporter sending queues can buffer batches in RAM or persistent storage; capacity depends on the sizer and exporter component.
- Retry duration, queue capacity, memory limits, and backend throughput must be designed together.
- memory_limiter should come first in Collector pipelines; queue saturation must be monitored via queue size, capacity, and enqueue failures.
- Persistent queues help survive Collector restarts, yet remain bounded by disk space, capacity, and retry policies.
- When queues grow continuously, fix the ingest/drain imbalance or backend bottleneck rather than endlessly enlarging buffers.

## References

1. [Spring Boot 4.x — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — Mapping OpenTelemetry SDK batch processor settings to Spring Boot properties.
2. [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html) — Queue, batch size, schedule delay, and timeout properties for Micrometer Tracing OpenTelemetry.
3. [Spring Boot 4.x — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — OpenTelemetry/OTLP tracing auto-configuration.
4. [OpenTelemetry — BatchSpanProcessor Specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/) — Queue size, batch size, schedule delay, and export timeout.
5. [OpenTelemetry Java — Configure the SDK](https://opentelemetry.io/docs/languages/java/configuration/) — BatchSpanProcessor settings and defaults.
6. [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/) — Sending queues, retries, persistent storage/WAL, and data-loss scenarios.
7. [OpenTelemetry Collector — Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/) — Queue size/capacity, enqueue failures, send failures, and receive metrics.
8. [OpenTelemetry Collector — Scaling](https://opentelemetry.io/docs/collector/scaling/) — Queue utilization, memory limiter, and Collector scaling guidance.
9. [OpenTelemetry Collector — Memory Limiter Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/memorylimiterprocessor) — Soft/hard memory limits and processor ordering.
10. [OpenTelemetry — SDK Metrics Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/) — Metrics for monitoring SDK span processor queues.
