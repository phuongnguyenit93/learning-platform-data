# SDK Buffers and Limits Before Exporter Send

The OpenTelemetry SDK typically does not send each span individually as soon as an operation finishes. Instead, the SDK can hold telemetry in a bounded buffer, group it into batches, and hand it off to the exporter in the background. This mechanism reduces network calls and keeps most export overhead off the request-processing path of a Java/Spring Boot application.

Buffers help absorb short-term load fluctuations, but they are not infinite storage. When the telemetry creation rate exceeds the export rate for long enough, the queue fills up; when the exporter or Collector is unavailable, batches can fail after retries; when the JVM stops abruptly, data remaining in memory can be lost. Therefore, queue limits, batch size, timeout, retry, and shutdown flush must be understood as a unified reliability budget.

## 1. Where the Buffer Sits in the Telemetry Export Path

For traces, the common flow is:

1. Instrumentation creates a span in the JVM.
2. The sampler decides whether the span should be recorded.
3. When the span ends, the SpanProcessor receives the SpanData.
4. `BatchSpanProcessor` places the SpanData into a bounded queue.
5. A worker takes up to one batch and invokes the exporter.
6. The exporter sends OTLP to the Collector or backend.

~~~mermaid
flowchart LR
    A[Application instrumentation] --> B[Sampler]
    B --> C[Ended spans]
    C --> D[Bounded SDK queue]
    D --> E[Batch worker]
    E --> F[OTLP exporter]
    F --> G[Collector]
~~~

The queue resides inside the JVM process and typically uses heap memory. It decouples the time a span is created from the time a batch is sent, but it does not guarantee data survives a process crash or kill.

Metrics and logs have different collection/buffering mechanisms. Do not assume all three signals share the same queue or handle full-queue conditions in the same way.

## 2. Why Does the SDK Need a Queue and Batching?

If the exporter sent one network request per span, the request count could be huge. When an application handles thousands of requests per second, sending spans one by one increases connection, serialization, and scheduling overhead.

Batching provides these benefits:

- Reduces exporter calls and network requests.
- Improves serialization and data transmission efficiency.
- Moves most export work to a background worker.
- Absorbs short load spikes while the backend can still catch up.
- Makes the application less sensitive to instantaneous Collector latency.

In return, telemetry may appear in the backend later than when the event occurred. Larger batches also require more memory and can increase the amount of data lost if an unsent batch is dropped when the process stops.

## 3. BatchSpanProcessor and Key Limits

In the Java SDK, `BatchSpanProcessor` is the common SpanProcessor for production environments. It receives ended spans, puts them into a queue, and exports them in batches.

Key parameters:

| Parameter | Meaning | Impact when increased |
| --- | --- | --- |
| Max queue size | Maximum spans waiting for export | Increases burst absorption but uses more heap |
| Max export batch size | Maximum spans in a single export | Reduces export calls but creates larger batches |
| Schedule delay | Wait interval before the worker exports a batch | Batches may be larger, telemetry reaches backend later |
| Exporter timeout | Maximum time to wait for one export | Allows slower networks but can prolong shutdown/export |

In many OpenTelemetry Java SDK releases, common default values for `BatchSpanProcessor` are a queue of 2048 spans, max batch of 512 spans, schedule delay of 5 seconds, and exporter timeout of 30 seconds. These defaults vary by version; confirm against the documentation of the SDK/agent in use before relying on them for sizing.

## 4. What Happens When the Queue Is Full?

The queue is bounded to protect the application's heap. If spans are produced faster than the worker can export them and the queue reaches its limit, `BatchSpanProcessor` cannot hold spans indefinitely. New spans may be dropped from the export path.

This usually does not cause business requests to fail simply because the telemetry queue is full. Instrumentation is designed so telemetry does not control business outcomes. However, dropping spans reduces observability and can leave traces incomplete.

Signs to monitor:

- The queue is frequently near or at its limit.
- The exporter takes a long time or frequently times out.
- The Collector rejects data or returns errors.
- Span creation rate exceeds export throughput over a sustained period.
- The backend shows telemetry gaps while the application handles requests normally.

Increasing the queue only delays when it fills if downstream remains slower than the source. You need to identify whether the bottleneck is in the exporter, network, Collector, or backend.

## 5. Batch Size and Queue Size Are Not the Same Parameter

Queue size is the maximum number of spans that can wait in the SDK. Batch size is the maximum number of spans pulled for a single export call.

For example, with a queue of 4096 spans and a batch size of 512:

- Up to roughly 4096 spans can wait in the queue.
- Each time the worker exports at most 512 spans.
- If the queue contains 1200 spans, the worker can send multiple batches according to schedule and processing capacity.
- Batch size does not limit the total number of spans created over a period of time.

Do not set batch size equal to queue size by default. Oversized batches can produce large payloads, increase serialization time, and exceed proxy/Collector request limits. Undersized batches increase export frequency and overhead.

## 6. Configuring BatchSpanProcessor with the Java SDK

You can configure these limits using the builder:

~~~java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

import java.time.Duration;

OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();

BatchSpanProcessor spanProcessor =
    BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(4096)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(Duration.ofSeconds(2))
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(spanProcessor)
        .build();
~~~

This example illustrates configuring queue, batch, schedule delay, and timeout separately. Builder APIs can differ across versions; align SDK/exporter versions using the OpenTelemetry BOM and check the Javadoc for your exact version. Do not create an additional SDK if the Java Agent or Spring Boot starter already owns the provider in the process.

The exporter timeout and `BatchSpanProcessor` exporter timeout are two configuration layers that can coexist. Set them consistently so the processor does not wait longer than the limit the exporter actually allows.

## 7. Configuring BatchSpanProcessor via the Java Agent

When using the OpenTelemetry Java Agent, `BatchSpanProcessor` can be configured via system properties or environment variables. Common Java SDK autoconfigure keys include:

~~~bash
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=2000
OTEL_BSP_EXPORT_TIMEOUT=10000
~~~

Time values in these variables are typically in milliseconds. Confirm the exact key names, units, and supported scope for your deployed Java Agent/SDK version.

Application launch example:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.bsp.max.queue.size=4096 \
  -Dotel.bsp.max.export.batch.size=512 \
  -Dotel.bsp.schedule.delay=2000 \
  -Dotel.bsp.export.timeout=10000 \
  -jar application.jar
~~~

Do not push example values to production without measuring throughput and heap. A larger queue increases the heap footprint per JVM; multiplied by the number of application replicas, this becomes a significant cost.

## 8. Estimating Queue Size from Rate and Wait Time

An initial estimate for how many spans can be generated over a given interval:

`requiredQueue \approx spansPerSecond \times toleratedBufferSeconds`

For example, an application produces an average of 800 spans/second and needs to absorb bursts or an export pause of about 3 seconds:

`800 \times 3 = 2400 spans`

This is only a capacity estimate to absorb short pauses. Add headroom for bursts, spans per request, traffic distribution, and `SpanData` memory overhead. If the exporter cannot keep up over a long period, the queue will still eventually fill up.

When sizing, measure the actual span rate after sampling. The queue only receives recorded and ended spans; do not equate request rate with spans/second if each request produces multiple spans or sampling drops a portion.

## 9. Estimating Queue Memory

You cannot deduce exact heap usage from span count alone because `SpanData` size depends on attributes, events, links, stack traces, and string lengths.

You can use an estimation formula:

`queueMemory \approx queueSize \times averageSpanDataSize`

Illustrative example: if the queue holds 4096 spans and the measured average size is around 2 KiB, raw payload memory is roughly 8 MiB. Actual heap can be higher due to object overhead, arrays, strings, and auxiliary structures.

A more reliable sizing approach:

1. Run a representative workload in staging.
2. Measure heap/allocations when the queue is under load.
3. Observe attribute and event sizes.
4. Test bursts and short Collector outages.
5. Choose a queue size within the heap budget that can be allocated to telemetry.
6. Monitor GC pauses and memory pressure after rollout.

Do not grow the queue to the point where it competes with heap needed for requests, caches, or business objects.

## 10. BatchLogRecordProcessor Also Has Its Own Buffer

If the application exports logs via the OpenTelemetry Logs SDK, `BatchLogRecordProcessor` can buffer `LogRecord`s in a queue before calling the log exporter. The mechanism is similar to `BatchSpanProcessor` but has its own configuration and lifecycle.

Parameters typically needing review:

- Queue size for pending LogRecords.
- Maximum batch size.
- Schedule delay.
- Exporter timeout.

Java SDK autoconfigure provides properties prefixed with `otel.blrp.*` in versions that support configuring `BatchLogRecordProcessor`. Key names and defaults can change across versions; check the corresponding documentation before setting environment variables.

Logs can be larger than spans due to the Body, exception stack traces, and attributes. Therefore, do not default to the same queue size as traces without measuring actual record size and throughput.

If logs are sent through another bridge/appender, determine which processor the bridge uses. Not every logging integration uses the same queue or the same BLRP configuration.

## 11. Metrics Use PeriodicMetricReader, Unlike the Span Queue

The Metrics SDK typically collects aggregation state from instruments periodically via `PeriodicMetricReader`, then invokes `MetricExporter`. This mechanism differs from `BatchSpanProcessor`'s per-`SpanData` queue.

Parameters to pay attention to:

- Export interval: time between collection/export cycles.
- Export timeout: maximum time for an export call.
- Metric cardinality limit: limit on the number of series/aggregations per instrument.
- Exporter behavior: how slow or failing Collector responses are handled.

Reader configuration example:

~~~java
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

OtlpGrpcMetricExporter metricExporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();

PeriodicMetricReader metricReader =
    PeriodicMetricReader.builder(metricExporter)
        .setInterval(Duration.ofSeconds(30))
        .setTimeout(Duration.ofSeconds(10))
        .build();
~~~

The snippet illustrates a reader collecting every 30 seconds with a 10-second timeout. Builder APIs depend on the SDK version. Metric aggregation maintains per-instrument state in the SDK; cardinality limits help cap the number of attribute combinations retained, preventing unbounded memory growth.

Do not apply `BatchSpanProcessor` queue sizes directly to `MetricReader`. To control metrics memory, examine aggregation, cardinality, interval, and exporter behavior.

## 12. Cardinality Limits Protect Metrics Memory

Each combination of metric attributes can create a separate aggregation/series. If an instrument accepts `user ID` or `request ID` as an attribute, the number of combinations can grow very rapidly.

Example to avoid:

~~~java
counter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("user.id"),
        userId
    )
);
~~~

Prefer dimensions with bounded value sets such as channel, result, or route template. When the cardinality limit is exceeded, the SDK applies overflow behavior per the metric SDK specification/version; some dimensional detail may no longer be tracked individually.

The cardinality limit caps aggregation state inside the SDK, not necessarily the number of metric points the Collector receives in all cases. Check your Java SDK documentation to confirm defaults and configuration.

## 13. Exporter Timeout and Retry

Timeout limits how long the exporter waits for a response on a single send attempt. Retry handles transient errors according to the exporter/protocol policy. These two mechanisms do not replace each other:

- A timeout that is too short can cause exports to fail when the network or Collector is slow.
- A timeout that is too long keeps the worker occupied, causing the queue to keep accumulating.
- Retries can improve short-term fault tolerance.
- Prolonged retries keep batches alive longer and can increase queue pressure.
- When retries expire or an error is non-retryable, the batch may be dropped.

OTLP exporters typically implement retry mechanisms for transient errors per the specification and implementation. Do not assume every error is retried or that data is stored durably. Check exporter logs and response statuses, including partial success.

A batch export failing after retries does not mean the SDK automatically puts every span back at the front of the queue. Specific behavior depends on the SpanProcessor, exporter, and version; read logs and docs to know exactly which layer drops the data.

## 14. Backpressure from Collector and Backend

If the Collector receives data slowly or the backend throttles, the exporter can slow down as well. The batch worker processes fewer spans than the rate at which the queue receives new spans, causing the queue to grow.

~~~mermaid
flowchart TD
    A[Span production rate] --> B[SDK bounded queue]
    B --> C[Batch exporter]
    C --> D[Collector]
    D --> E[Backend]
    E -->|Slow / unavailable| D
    D -->|Export errors or delay| C
    C -->|Queue grows| B
    B -->|Queue full| F[New telemetry may be dropped]
~~~

This is indirect backpressure: a slow exporter causes the queue to accumulate. It does not necessarily block request threads until the backend is ready. A bounded queue protects the application by capping memory, at the cost of potentially dropping telemetry under sustained load.

Measures:

- Monitor exporter failures and queue pressure.
- Scale Collector/backend capacity when downstream is the bottleneck.
- Tune batch size, timeout, and retries sensibly.
- Reduce sampling or attribute count if telemetry volume is too high.
- Do not increase the queue without accounting for heap and outage budget.

## 15. SimpleSpanProcessor and Why to Consider BatchSpanProcessor

`SimpleSpanProcessor` typically exports a span immediately when it ends. This is useful for tests or simple debugging, but it can put serialization/network work directly onto the thread ending the span.

In an application under load, this can:

- Increase latency on request-processing threads.
- Generate many small export requests.
- Make the application sensitive to Collector/network slowness.
- Increase overhead and reduce throughput.

`BatchSpanProcessor` offloads export to a background worker and groups spans into batches. Choose `SimpleSpanProcessor` when you have a clear goal and low load; in production, a batch processor is generally preferred.

## 16. Shutdown and Force Flush

When the JVM stops, the SDK needs a chance to send telemetry still in the queue. If the process is killed immediately, pending data or incomplete batches can be lost.

An application owning the SDK should:

1. Stop accepting new work if possible.
2. Call force flush to request exporting pending data.
3. Wait within a finite time limit.
4. Call shutdown on providers/exporters.
5. Exit the JVM before the platform's termination grace period expires.

Conceptual example with a provider:

~~~java
tracerProvider.forceFlush().join(5, TimeUnit.SECONDS);
tracerProvider.shutdown().join(5, TimeUnit.SECONDS);
~~~

This illustrative snippet must be adapted to your SDK version's API and lifecycle. In applications with separate meter/logger providers, flush and shutdown each provider in the proper order. Do not let individual libraries shut down a shared provider; the application or runtime integration owns this lifecycle.

With Spring Boot, integrate shutdown into the bean lifecycle or let the Java Agent/starter manage it through its own mechanism. Avoid configuring two places to shut down the same provider.

## 17. Kubernetes Termination Grace Period

In Kubernetes, a Pod normally receives `SIGTERM` before being killed. The application needs enough time to stop accepting traffic, flush telemetry, and shut down.

Example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 30
~~~

30 seconds is only an example. The required duration depends on queue size, batch size, timeout, retries, number of exporters, and how fast the Collector receives data. If the grace period is shorter than the flush time, the pod may receive `SIGKILL` before finishing.

Do not set an infinite grace period. Measure actual shutdown time and set a limit appropriate for your deployment platform.

## 18. Separating SDK Limits from Collector Limits

The SDK queue and the Collector queue live in two separate processes, with different capacities and failure modes.

| Layer | Buffer/limit | Scope |
| --- | --- | --- |
| BatchSpanProcessor | Span queue and batch size | Inside the JVM |
| BatchLogRecordProcessor | LogRecord queue and batch size | Inside the JVM |
| PeriodicMetricReader | Interval, timeout, and aggregation state | Inside the JVM |
| OTLP exporter | Timeout, retry, and protocol behavior | Inside the JVM |
| Collector receiver/processor | Receiver capacity, memory limiter, batch | Collector process |
| Collector exporter queue | Queue/retry/persistent storage if supported | Collector process |
| Backend | Ingestion rate, quotas, and storage limits | Final receiving system |

Increasing the Collector queue will not rescue an SDK queue that already filled up before requests left the JVM. Likewise, increasing the SDK queue does not help if the Collector lacks capacity to process sustained traffic.

## 19. Scenario-Based Tuning

| Symptom | Adjustment direction | Risks to check |
| --- | --- | --- |
| Queue frequently fills during short bursts | Moderately increase queue or reduce schedule delay | Higher heap or smaller batches |
| Exporter sends too many small batches | Increase batch size or schedule delay | Larger payloads and delayed telemetry |
| Frequent export timeouts | Check Collector/network/backend first; adjust timeout if reasonable | Worker held longer |
| Heap grows with telemetry volume | Reduce attributes/events, sampling, or queue | Loss of diagnostic detail |
| Metrics memory grows rapidly | Reduce cardinality and dynamic dimensions | Loss of per-dimension breakdown |
| Logs increase heap | Cap body/stack trace size and use a separate queue | Loss of error context if filtered too aggressively |
| Data lost on restart | Add flush/shutdown and grace period | Longer shutdown |
| Sustained backend overload | Scale Collector/backend and throttle at source | Higher infrastructure cost |

Do not tune multiple parameters at once. Change one group with a clear hypothesis, run a representative workload, measure queue/heap/export latency, and compare telemetry loss rates.

## 20. Testing Export Reliability

A test suite should cover both normal load and failure modes:

1. Generate steady traffic and measure span rate.
2. Create short bursts above baseline.
3. Pause or slow down the Collector.
4. Recover the Collector and observe whether the queue catches up.
5. Shut down the backend for a controlled duration.
6. Observe retries, timeouts, and dropped telemetry.
7. Restart the JVM while the queue has pending data.
8. Confirm force flush/shutdown completes within the grace period.
9. Measure heap, GC, and request latency.
10. Compare spans created, spans successfully exported, and spans received by the backend.

Do not just check that the application still returns HTTP 200. Measure telemetry completeness separately because the application can keep running while the exporter is dropping data.

## 21. Troubleshooting

| Symptom | Possible causes | How to check |
| --- | --- | --- |
| Trace missing spans under high load | SDK queue full or exporter drop | Check BSP config, exporter errors, and volume |
| Telemetry arrives late at backend | Schedule delay, batching, or slow downstream | Measure time from span end to backend |
| Abnormal heap growth | Large queue, SpanData with many attributes/events | Heap profile and reduce payload |
| Export timeout | Slow Collector/backend or network error | Check latency at each layer |
| Data lost during deploy | JVM killed before flush | Check SIGTERM hook and grace period |
| Metrics missing series | Cardinality limit or changing attribute set | Check SDK aggregation and overflow |
| Logs missing records | BLRP queue full or bridge not forwarding records | Check logging integration and processor |
| Increased queue yet still losing data | Downstream throughput chronically lower than source | Scale downstream or reduce telemetry volume |
| Simple processor slows requests | Synchronous export on processing path | Use an appropriate batch processor |
| Only one signal is delayed | Each signal has its own reader/processor/exporter | Check configuration and queue for that signal |

## 22. SDK Buffer Configuration Checklist

- [ ] Use `BatchSpanProcessor` for traces in appropriate production environments.
- [ ] Set max queue size based on span rate, outage/burst budget, and heap.
- [ ] Set max export batch size compatible with Collector/proxy payload limits.
- [ ] Choose schedule delay balancing latency and batching efficiency.
- [ ] Set exporter timeout and retry appropriate for downstream.
- [ ] Check `BatchLogRecordProcessor` separately if exporting logs via the OTel Logs SDK.
- [ ] Distinguish `PeriodicMetricReader` from span/log processor queues.
- [ ] Set metric cardinality limits and avoid dynamic attributes.
- [ ] Monitor export failures, timeouts, queue pressure, and dropped data.
- [ ] Measure heap, allocation, GC, and request latency under representative load.
- [ ] Include force flush/shutdown in the application lifecycle.
- [ ] Set a bounded termination grace period sufficient for shutdown.
- [ ] Separate SDK limits from Collector queue and memory limits.
- [ ] Test bursts, Collector outages, backend outages, and JVM restarts.
- [ ] Confirm the SDK/Java Agent version supports the configuration keys used.

SDK buffers decouple telemetry creation from sending data, but queues are always bounded and sit within the JVM memory budget. `BatchSpanProcessor` and `BatchLogRecordProcessor` hold records awaiting export; `PeriodicMetricReader` collects aggregations periodically; exporters apply timeouts and retries per implementation. By sizing queues around emission rate, batching, outage budget, and heap while verifying backpressure and shutdown flush, Java/Spring Boot applications can reduce telemetry loss while protecting business latency and resources.