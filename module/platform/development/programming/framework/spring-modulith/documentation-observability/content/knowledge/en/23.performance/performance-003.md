# Metrics and Traces Export Overhead

In a Spring Boot application using Spring Modulith, metrics and traces help observe application module boundaries, processing durations, event publications, and errors across components. However, every generated signal consumes resources: CPU to measure and serialize, memory to retain meters/spans and queues, bandwidth to transmit data, storage capacity on the backend, and query cost.

Costs can escalate quickly when adding module instrumentation, histogram buckets, tags with many distinct values, large span attributes, or overly high sampling. A simple dashboard can still create millions of time series; a single request crossing many modules can generate more span records than expected.

This lesson belongs to the **Performance** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. Its content focuses on how to estimate, measure, and optimize metrics/traces export overhead in Spring Boot, Micrometer, Spring Modulith, and OpenTelemetry while retaining the signals needed for operations.

> **Principle:** measure a realistic workload before changing sampling, scrape interval, histograms, or batch size. The formulas below are estimation models; payload size, compression, backend pricing, and overhead vary by exporter, protocol, instrumentation, and environment.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the costs of telemetry creation, export, transport, ingestion, storage, and querying.
2. Estimate metric samples/day from active series and scrape interval.
3. Estimate spans/day from request rate, spans/request, and sampling ratio.
4. Explain why cardinality, histogram buckets, and span payload size affect cost.
5. Contrast Prometheus pull metrics with OTLP push metrics.
6. Understand batching, queues, timeouts, retries, and data loss at the SDK/Collector.
7. Configure export settings suited for Spring Boot/Micrometer/OpenTelemetry.
8. Use dashboards and benchmarks to find the right balance between cost and diagnostic capability.

## 2. Telemetry Cost Layers

A typical pipeline:

~~~mermaid
flowchart LR
    App["Spring Boot + Modulith
    Observations / meters / spans"] --> SDK["Micrometer registry
    Tracing SDK / exporter queues"]
    SDK --> Net["Network
    OTLP or scrape"]
    Net --> Collector["OpenTelemetry Collector
    processors / queues / exporters"]
    Collector --> Metrics["Metrics backend"]
    Collector --> Traces["Tracing backend"]
    Metrics --> Dash["Dashboards / alerts / SLO"]
    Traces --> Search["Trace search / investigations"]
~~~

| Layer | Consumed Resources | Signals to Measure |
| --- | --- | --- |
| In-application instrumentation | CPU, allocation, lock contention, meter/span objects | CPU profile, allocation rate, request latency |
| Registry and SDK | Memory for meters, active series, span buffers | Meter count, queue size, heap, GC |
| Serialization and compression | CPU, temporary buffers | Export duration, CPU, payload bytes |
| Network | Bandwidth, connections, TLS handshakes | Bytes/s, request count, retries |
| Collector | CPU, memory, queues, disk if persistent queue | Queue utilization, refused data, exporter failures |
| Backend ingest | Ingest quota, write throughput, index/compaction | Samples/s, spans/s, ingest bytes/s |
| Storage | Retention, replication, indexes, object/block storage | GiB/day, retention days |
| Query | Backend CPU/RAM, query samples scanned | Query latency, dashboard load, query cost |

Do not look only at the backend bill. High cardinality can inflate application heap before the backend even receives the data. Conversely, increasing batch size can reduce network request count while increasing memory usage and export wait time.

### Metrics and Traces Incur Cost Differently

- **Metrics:** cost is typically driven by the number of active time series, collection/export frequency, number of histogram buckets, number of targets, and retention.
- **Traces:** cost is typically driven by request rate, spans per trace, sampling ratio, span size, events/links/attributes, and trace retention.

Metrics are well suited for measuring all traffic with controlled-cardinality labels. Traces are typically sampled to bound cost while still capturing representative or anomalous requests.

## 3. Metrics Cost: Active Series and Scrape Interval

A time series is defined by a metric name and a combination of labels/tags. The same meter can produce many series when its tags take many distinct values.

Example:

~~~text
http.server.requests{
  method="GET",
  status="200",
  uri="/orders"
}
~~~

If a metric has 4 HTTP methods, 6 status groups, 12 URI templates, and 3 application instances, it can have up to:

\[
4 \times 6 \times 12 \times 3 = 864
\]

series. This is the theoretical maximum across the assumed dimensions, not the exact count guaranteed to appear.

### Sample Estimation Formula

For Prometheus scraping:

\[
\text{samples/day} \approx
\text{active series} \times
\frac{86\,400}{\text{scrape interval (seconds)}}
\]

For example, a service with 8,000 active series:

| Scrape interval | Samples/series/day | Total samples/day |
| --- | ---: | ---: |
| 15 seconds | 5,760 | 46,080,000 |
| 30 seconds | 2,880 | 23,040,000 |
| 60 seconds | 1,440 | 11,520,000 |

Increasing the scrape interval from 15 to 60 seconds cuts sample count by roughly 75% if active series stay constant. In exchange, dashboards have lower resolution and short spikes can be harder to observe.

For Prometheus local storage, you can roughly estimate:

\[
\text{disk bytes} \approx
\text{retention seconds} \times
\text{ingested samples/second} \times
\text{bytes/sample}
\]

Prometheus documentation cites an average of roughly 1–2 bytes/sample for stored time-series data. This is only a TSDB planning estimate, not network payload size or a guarantee for remote backends; WAL, head chunks, labels, compaction, replication, and versions can make actual disk usage differ.

For a push registry such as Micrometer OTLP, replace scrape interval with the export step. The number of data points sent depends on meter type, temporality, aggregation, and registry implementation. Do not assume one push data point equals one Prometheus scrape sample.

### Histograms Multiply Series Counts

Histograms typically emit multiple bucket series along with count/sum. With 20 bucket boundaries and 500 tag combinations, a histogram metric can generate around 11,000 series (20 buckets + count + sum, multiplied by 500) in a Prometheus classic histogram exposition. Exact counts depend on the registry, bucket boundaries, cumulative buckets, and how the backend represents histograms.

Before enabling a histogram for a meter:

1. Determine whether the dashboard truly needs percentiles/latency distribution or if average/max is sufficient.
2. Choose bucket boundaries aligned with your SLAs and actual latency.
3. Limit tag combinations.
4. Measure series count before and after.
5. Check whether your backend supports native histograms or alternative aggregations that reduce series count.

Do not enable percentile histograms on every meter simply because the configuration option exists. Histograms are valuable for latency SLOs, but can generate huge series counts when combined with many tags.

## 4. Cardinality Is an Easily Overlooked Cost Source

Micrometer creates a separate meter for each distinct combination of tag values. If a tag holds unbounded values such as user ID, request ID, trace ID, session ID, email, or full URL, the number of meters/time series can grow with traffic and user data.

Bad example:

~~~java
Counter.builder("order.completed")
        .tag("order_id", order.getId().toString())
        .register(registry)
        .increment();
~~~

Each order ID can create a separate meter. Millions of orders can create millions of meters and series.

More appropriate example:

~~~java
Counter.builder("order.completed")
        .tag("channel", order.getChannel())
        .tag("outcome", "success")
        .register(registry)
        .increment();
~~~

Tags such as channel/outcome are appropriate only if their value sets are bounded and validated.

### Metadata Classification

Spring Boot/Micrometer Observation distinguishes between low-cardinality and high-cardinality key-values:

| Type | Examples | Where to Use |
| --- | --- | --- |
| Low cardinality | module, event type, HTTP method, status group, outcome | Metrics and traces |
| High cardinality | order ID, user ID, request ID, trace ID, session ID | Traces/logs; do not use as metric tags |

An ID can be very useful when investigating an individual request, yet completely unsuitable as a metric tag. Put identifying metadata in traces/logs, and keep metrics to bounded value groups.

### Estimating Total Cardinality

For a metric with n tag keys:

\[
\text{possible series} \leq
\prod_{i=1}^{n} |\text{distinct values of tag}_i|
\]

Example:

| Tag | Value Count |
| --- | ---: |
| module | 6 |
| event_type | 10 |
| outcome | 4 |
| instance | 3 |
| Total maximum combinations | 720 |

If you add an order ID with 500,000 values, the theoretical combination count jumps to 360 billion. In practice it may not reach that full product, yet even a small fraction is enough to overload the registry and backend.

### Limiting Cardinality with MeterFilter

When third-party instrumentation creates tags that are hard to control, MeterFilter can act as a guardrail:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricsConfiguration {

    @Bean
    MeterFilter limitUriCardinality() {
        return MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()
        );
    }
}
~~~

Spring Boot automatically registers MeterFilter beans on Spring-managed registries. Capping is a last-resort safeguard; prefer fixing instrumentation to use URI templates like /orders/{id} instead of URLs containing real IDs. Verify the exact meter name and tag key in your project version's actual exposition.

Micrometer also offers a High Cardinality Tags Detector in supported versions. The detector helps spot many meters sharing the same name that may result from high-cardinality tags; it is a heuristic warning, not a substitute for bounded tag design.

## 5. Metrics Export: Prometheus Pull and OTLP Push

Spring Boot auto-configures Micrometer and adds each corresponding registry when its dependency is present on the runtime classpath. Therefore, know how many destinations your application exports metrics to.

| Model | How It Works | Costs to Observe |
| --- | --- | --- |
| Prometheus pull | Prometheus scrapes the application endpoint on an interval | Target count, scrape interval, series/target, scrape duration |
| Micrometer OTLP push | OtlpMeterRegistry exports on a step | Data points/step, export duration, retries, payload bytes |
| Vendor registry push | Registry sends data on backend's schedule | Export interval, request quota, payload size, retries |
| Multiple registries simultaneously | Composite registry fans out to multiple backends | Serialization/network may repeat, ingest billed multiple times |

### Avoid Unintended Duplicate Exports

If dependencies include multiple registries, Spring Boot may add all of them to a composite MeterRegistry. A meter is recorded once, then exported to multiple registries. This is useful when dual-publishing intentionally, but increases network traffic and backend ingestion.

In current Spring Boot configurations, Micrometer is the primary metrics choice in the Spring portfolio. An OpenTelemetry SDK MeterProvider does not automatically replace the Micrometer registry; if a separate dependency uses an OTel MeterProvider, export/wiring must be configured separately. Disabling the OpenTelemetry SDK also does not necessarily disable Micrometer metrics. Therefore, inventory both MeterRegistry and any OTel SDK before estimating costs to avoid missing signals or duplicate exports.

Check:

- Are both a Prometheus registry and an OTLP registry active at the same time?
- Is a second exporter or agent sending the same metrics?
- Are both Spring Boot Micrometer metrics and a separate OpenTelemetry MeterProvider recording the same signals?
- Is a registry meant only for staging/debugging enabled in production?

Disable unused registries using their corresponding properties; do not delete important instrumentation to cut costs before understanding which registries are exporting.

## 6. Spring Modulith Metrics and Per-Module Cost

Spring Modulith Insight provides observability for application modules and event interactions. Meters such as module.events.published help track published event counts, while module spans help trace calls across module boundaries.

For event metrics:

- Use event types and module identifiers with bounded value sets.
- Do not attach publication UUIDs, aggregate IDs, or event payloads to metric tags.
- Keep publication metrics separate from listener completion metrics.
- Only add dedicated meters for event types that truly need dashboards/alerts.

If an application has 40 event types and 8 modules, calculate meter/tag combinations ahead of time. Do not construct dynamic meter names from arbitrary class names or uncontrolled payloads.

Module spans also incur cost. A request traversing 6 modules can generate many more spans than a request touching a single module. Instrument boundaries that answer operational questions, and avoid creating spans for every small internal method if it adds no diagnostic value.

**Note:** module.events.published measures publication, not listener completion. If you need to measure consumer cost, add success/failure counters or monitor the Event Publication Registry and backlog metrics.

## 7. Traces Cost: Request Rate, Spans/Request, and Sampling

A trace typically consists of a root span and child spans. With Spring Modulith, a request may generate an HTTP server span, module invocation spans, database/client spans, event publication/listener spans, and external HTTP/RPC spans.

Estimate:

\[
\text{spans/day} \approx
\text{requests/second} \times
\text{spans/request} \times
\text{sampling ratio} \times 86\,400
\]

Raw payload:

\[
\text{raw trace bytes/day} \approx
\text{spans/day} \times
\text{average bytes/span}
\]

Actual transmitted payload depends on protobuf encoding, compression, batching, attributes, events, links, and protocol. Measure actual bytes rather than treating the raw estimate as a billing invoice.

### Estimation Example

Suppose an application handles 150 requests/second, averaging 5 spans/request with an average span payload of 1.2 KB before compression:

| Sampling ratio | Spans/second | Spans/day | Raw payload/day |
| --- | ---: | ---: | ---: |
| 100% | 750 | 64,800,000 | about 77.8 GB |
| 10% | 75 | 6,480,000 | about 7.8 GB |
| 5% | 37.5 | 3,240,000 | about 3.9 GB |

These figures are budgeting examples. Actual payload may be smaller after compression or larger when spans carry many attributes/events.

### Sampling Does Not Mean Metrics Sampling

Lowering trace sampling reduces the traces sent to the tracing backend. It does not automatically reduce Prometheus metrics or Micrometer metrics. If a dashboard needs total request count/error rate/SLOs across all traffic, use proper metrics instead of counting sampled traces.

Spring Boot currently sets the default sampling probability to 10% in standard tracing configuration. You can change it with management.tracing.sampling.probability. Verify the sampler implementation and parent-based behavior in your active version.

## 8. Span Size and Attribute Budget

Every span carries metadata such as trace ID, span ID, name, timestamps, status, resource attributes, span attributes, events, and links. The count and length of these fields affect CPU to create/serialize spans, heap while spans sit in exporter queues, network payload bytes, and backend indexing/storage.

Avoid:

- Recording full request/response bodies inside spans.
- Recording SQL statements with literal values or sensitive query parameters.
- Putting JWTs, cookies, authorization headers, or personal data in attributes.
- Adding unbounded item lists to span events.
- Repeating huge stack traces across multiple spans when logs already store full exceptions.

Prefer module.name, operation name and outcome, stable error type/status, downstream system name, low-cardinality business category, and investigation IDs in traces/logs when security policy allows.

Set limits on attribute count, value length, event count, and link count according to your SDK/version. Limits protect memory/payload, though overly aggressive truncation can drop crucial evidence.

## 9. Batching: Reduces Overhead, Not Free

Batching groups multiple records into a single export:

- Reduces HTTP/gRPC request count.
- Improves compression efficiency.
- Cuts per-request overhead and TLS/network round trips.
- Can improve throughput.

However, larger batches hold more spans/metric points in memory, increase wait time before a full batch is sent, enlarge payload size with risk of exceeding receiver limits, and make retries costlier if a batch fails.

### BatchSpanProcessor in the SDK

OpenTelemetry BatchSpanProcessor has common parameters:

| Parameter | Common Default | Impact |
| --- | ---: | --- |
| max queue size | 2,048 spans | Maximum spans held in queue |
| max export batch size | 512 spans | Maximum spans in one batch |
| schedule delay | 5 seconds | Maximum wait between exports |
| export timeout | 30 seconds | Maximum time for one export |

These are SDK specification/configuration defaults, not optimal sizing for every workload. A full queue can drop new spans; batch size must be less than or equal to queue size.

### Configuring Spring Boot Tracing Exporter

The example below illustrates current Spring Boot configuration with OpenTelemetry/OTLP. Check the property metadata for your BOM's minor version before applying:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
  opentelemetry:
    tracing:
      export:
        schedule-delay: 5s
        timeout: 10s
        max-queue-size: 4096
        max-batch-size: 512
        otlp:
          endpoint: http://otel-collector:4318/v1/traces
          compression: gzip
          timeout: 10s
~~~

The example increases queue size to 4,096 to absorb bursts; this is not advice to raise the queue by default. Measure heap, queue occupancy, export latency, and dropped spans before choosing values. If the backend is persistently slow, a larger queue merely delays filling up while consuming more memory.

## 10. Queues, Retries, and Backpressure

Multiple queues exist in the pipeline:

1. SDK/BatchSpanProcessor queue in the application.
2. Collector exporter sending queue.
3. Backend ingestion buffers/queues.

Each queue has its own limits and retry policies. When the backend slows down, queues grow; when queues fill up, telemetry can be dropped or export requests blocked/rejected depending on configuration.

### Estimating Outage Tolerance Window

If a queue holds Q records and the pipeline receives R records/second:

\[
\text{buffer time (seconds)} \approx \frac{Q}{R}
\]

For example, a queue holding 60,000 spans while the application sends 1,000 spans/second absorbs roughly 60 seconds when unable to export. For batch queues, clarify whether Q is measured in requests, items, or bytes.

### Collector Queue and Retries

Collector exporters typically have a sending queue and retry-on-failure. A full queue or exhausted retry window can lose telemetry. Persistent queues/WAL can preserve data across restarts but introduce disk I/O, disk capacity, and storage operational overhead.

Monitor these signals:

- otelcol_exporter_queue_size
- otelcol_exporter_queue_capacity
- otelcol_exporter_enqueue_failed_spans
- otelcol_exporter_send_failed_spans
- otelcol_processor_refused_spans
- otelcol_receiver_refused_spans
- Equivalent metrics for metric points and log records

Do not blindly increase queue size or workers when seeing a backlog. If the backend is already overloaded, adding workers can put even more pressure on the backend. First determine whether the bottleneck is network, Collector CPU/memory, exporter, or backend ingest.

## 11. Collector Batching and Version Changes

The Collector can batch telemetry in a processor or an exporter. Configuration depends on the distribution and version.

**Update note:** OpenTelemetry officially deprecated the traditional Batch Processor in November 2026, moving toward exporter-level batching and the newer `queue_batch` processor. Under the announced plan, exporter batching is expected to be enabled by default in Collector 0.171.0 (February 2027), and the Batch Processor is scheduled for removal from core distributions in 0.177.0 (May 2027). Therefore, do not copy `processors: batch` snippets from older articles without checking the release notes and component availability of your deployed Collector.

When choosing a batch configuration, document whether batching triggers by record count or timeout, maximum batch size and receiver limits, whether the queue sizer measures requests/items/bytes, retry duration and backoff, in-memory vs. persistent queue, ordering of memory limiter/sampling/batching, and behavior when the queue is full.

Batching should be placed after processors that drop data such as sampling, if your pipeline ordering/version dictates it. Read the documentation for your exact component because ordering and semantics can change between releases.

## 12. Metrics Export with Spring Boot

Spring Boot uses Micrometer as its metrics facade. When a corresponding registry is on the classpath, Boot can auto-configure it and add it to the composite registry.

### Prometheus Scrape

Example endpoint configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    tags:
      application: shop-application
      environment: production
~~~

The Prometheus scrape interval is configured on the Prometheus/agent side, not via Micrometer's export step property.

### OTLP Push via Micrometer

Example Micrometer OTLP registry configuration:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
        step: 30s
        connect-timeout: 5s
        read-timeout: 10s
        compression-mode: gzip
~~~

Property names and exporter behavior depend on the Spring Boot version. In current Boot releases, metric-specific URLs can be configured separately; common OTLP properties for traces/logs/metrics have their own precedence and path fallbacks. Check the matching reference guide before switching from one registry to another.

Do not enable both Prometheus scrape and OTLP push to the same backend without an intentional dual-ingest requirement. When intentionally dual-exporting, measure sample counts received at each backend and account for duplication cost.

## 13. Optimizing Sampling for Operational Goals

| Strategy | Approach | Pros | Trade-offs |
| --- | --- | --- | --- |
| Head sampling | Decided at trace start | Drops data early, reduces SDK/network/Collector load | May miss errors occurring in unsampled traces |
| Parent-based ratio | Root trace chosen by ratio; children follow parent | Preserves distributed trace consistency | Can still miss errors in traces dropped at root |
| Tail sampling | Collector/backend decides after seeing trace | Can prioritize errors/high latency | Must send candidate traces to Collector; adds state, memory, and routing complexity |

If you want tail sampling to keep error traces, SDK head sampling must not drop those traces before they reach the Collector. Tail sampling reduces final backend ingestion, but does not eliminate span creation or transmitting candidate traces to the Collector.

### Choosing Ratios per Environment

- Development: can use high sampling for debugging.
- Staging: high enough to verify flows and errors, while staying close to realistic workload.
- Production: start from a controlled baseline, then tune based on spans/s, bytes/s, errors, and backend cost.

Do not pick a sampling probability by guesswork. Estimate expected trace volume, load test, and confirm that a low ratio still captures enough traces to investigate critical flows.

### Keep Metrics for SLOs, Use Traces for Diagnostics

Do not cut back metrics collection merely because trace ingest is high. Low-cardinality metrics can provide request rate, error rate, and latency across 100% of traffic. Traces provide call-path detail for a sampled fraction of traffic.

## 14. Reducing Span Payload Cost

1. Do not create spans for every internal method if doing so adds no investigative value.
2. Keep attributes stable, short, and bounded.
3. Do not record request/response bodies or full event payloads.
4. Avoid duplicating the same information across resource, span, and events.
5. Record exceptions where they provide the most value; avoid duplicating stack traces on every span.
6. Enforce SDK limits on attribute/event/link counts.
7. Use appropriate sampling instead of blindly dropping errors.
8. Use compression/batching when supported by the pipeline and measure the CPU/network trade-off.

With Spring Modulith, module spans should identify module boundaries and latency contributions. If a module calls dozens of internal methods, you do not necessarily need a span for each method. Keep enough granularity to tell which module was slow and which operation failed.

## 15. Measuring Real-World Cost

Before and after each change, record:

| Metric | Unit | Meaning |
| --- | --- | --- |
| Active metric series | series | Scale of metrics being ingested |
| Samples ingested | samples/s or samples/day | Metrics load |
| Metric export duration | ms | Export duration per batch/step |
| Span creation rate | spans/s | Instrumentation load |
| Sampled trace rate | traces/s | Rate of retained traces |
| Span payload size | bytes/span | Average size |
| Export queue utilization | % | Queue usage |
| Dropped/refused telemetry | records/s | Lost or rejected telemetry |
| Collector CPU/memory | % / MiB | Collector load |
| Backend ingest bytes | MiB/s or GiB/day | Ingest volume/cost |
| Storage growth | GiB/day | Storage growth rate |
| Query latency | ms | Query cost and performance |

### Minimal Cost Dashboard

Build a dashboard containing active series by service/module/metric family; samples/s and ingest bytes/s; spans/s, traces/s, and sampled ratio; export latency and batch size; SDK queue size/drop counters if exposed; Collector queue size/capacity; Collector refused/enqueue failed/send failed; backend ingestion quota and storage growth; CPU/heap/GC for both the application and Collector.

Do not use high-cardinality labels to build a cost dashboard. Group by service, environment, signal, exporter, and components with bounded value sets.

## 16. Benchmarking: Finding a Cost-Effective Configuration

A good benchmark holds the workload steady and changes one parameter at a time:

1. Select representative scenarios: a simple HTTP request, a cross-module request, an async event listener, and a downstream error.
2. Run a baseline without changing telemetry.
3. Enable metrics and traces with the current configuration.
4. Record CPU, heap, GC, request latency, throughput, active series, spans/s, and bytes/s.
5. Change one parameter: scrape interval, export step, sampling, batch size, or attribute set.
6. Run the exact same workload and duration.
7. Compare p50/p95/p99 latency, CPU, heap, export failures, queue utilization, and backend ingest.
8. Verify diagnostic quality: can you still find error traces, slow modules, and event listeners?
9. Repeat at normal, peak, and burst load levels.
10. Pick a configuration meeting SLOs and budget, then validate on staging/canary.

### Sample Benchmark Table

| Scenario | Sampling | Active series | Spans/s | App CPU | Heap delta | Backend ingest | Dropped |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 0% | … | 0 | … | … | … | … |
| Metrics only | 0% | … | 0 | … | … | … | … |
| Traces 10% | 10% | … | … | … | … | … | … |
| Traces 25% | 25% | … | … | … | … | … | … |
| Traces 100% | 100% | … | … | … | … | … | … |

Do not use a 0% tracing baseline to conclude that tracing always has a fixed overhead; overhead depends on spans/request, attributes, exporter, and batching behavior.

## 17. Prioritized Optimization Order

When costs exceed budget, address them in order:

1. **Cardinality:** remove unbounded tags, normalize URIs, bound event/module labels.
2. **Meter scope:** remove duplicate meters or instrumentation without consumers.
3. **Histograms:** reduce buckets or enable only for critical latency metrics.
4. **Scrape/export interval:** lengthen intervals if current resolution exceeds operational need.
5. **Trace sampling:** reduce head sampling or use targeted tail sampling.
6. **Span payload:** drop redundant attributes/events and cap sizes.
7. **Batch/compression:** measure batch size, flush timeout, and compression.
8. **Collector topology:** isolate workloads, scale the right tier, or use persistent queues when needed.
9. **Backend retention/query:** adjust retention and dashboard queries to match requirements.

Do not scale up Collector replicas before determining whether the backend is the bottleneck. If queues are growing because backend ingestion is slow, adding Collectors may just push more data into an already overloaded backend.

## 18. Monitoring the Collector and Backpressure

The Collector scaling guide recommends monitoring queue size/capacity, refused telemetry, and scrape duration. A queue is commonly considered worth attention when it approaches 60–70% capacity under steady load; this is a reference guideline, not a universal SLA for every pipeline.

PromQL examples:

~~~promql
100 *
otelcol_exporter_queue_size
/
otelcol_exporter_queue_capacity
~~~

Monitor refused spans:

~~~promql
rate(otelcol_processor_refused_spans[5m])
~~~

Monitor failed span exports:

~~~promql
rate(otelcol_exporter_send_failed_spans[5m])
~~~

Metric names and stability levels can vary across Collector versions/distributions. Confirm your Collector's exposition before deploying alerting rules. If a metric is not exposed at the current telemetry level, enable the appropriate internal telemetry level.

## 19. Trade-offs Not to Overlook

| Optimization | Benefit | Risk |
| --- | --- | --- |
| Increase scrape interval | Reduces samples and scrape load | Loses resolution, misses short spikes |
| Reduce histogram buckets | Reduces series count | Less accurate percentiles/latency distribution |
| Reduce trace sampling | Reduces spans and ingest | May miss error traces |
| Reduce span attributes | Reduces payload and indexing | Missing context during investigations |
| Increase batch size | Reduces request overhead, improves compression | Increases memory usage and export delay |
| Increase queue size | Survives longer bursts/outages | Uses more memory/disk, only delays drops |
| Shorten retention | Reduces storage | Loses long-term investigation history |
| Drop telemetry at Collector | Reduces backend ingest | Loses data before reaching backend |

When dropping data, document which signal is dropped, in which processor, under what condition, and who approved it. Never accidentally drop error spans or event failure metrics just to cut cost.

## 20. Common Pitfalls

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Application heap grows with traffic | High-cardinality tags creating many Meters | Normalize tags, use MeterFilter and detector |
| Backend metrics ingest spikes | Series count or scrape frequency increased | Count active series, inspect tag combinations and interval |
| A single histogram creates many series | Too many buckets × tag combinations | Enable histograms only on required meters |
| High traces ingest | High sampling, many spans/request, or large span payloads | Measure spans/request and reduce payload/sampling deliberately |
| Exporter queue stays full | Slow backend/network or queue smaller than burst | Find bottleneck, measure send failures, size queue within memory budget |
| Scaling Collector replicas does not clear backlog | Backend ingest is the bottleneck | Scale backend or reduce ingest intentionally |
| Traces lost on Collector restart | Using in-memory queue only | Evaluate persistent queue/WAL and disk budget |
| Latency dashboard missing data | Sampled traces used as metric source | Use full-traffic metrics for SLOs |
| Metrics sent twice | Multiple registries/exporters active simultaneously | Inventory registries and disable unneeded exporters |
| Large batches increase export latency | Flush timeout/size set too high | Measure batch size and wait time |
| Large queue still drops during long outages | Retry duration or outage exceeds buffer window | Calculate buffer time, retry policy, and persistence |
| Collector CPU increases after sampling | Sampling misplaced in pipeline or processing happens before drop | Order processors per pipeline/version and re-measure |

## 21. Lab Exercise

Prepare a Spring Modulith application with order, inventory, and billing modules, Actuator, Micrometer, and an OpenTelemetry exporter.

1. Export the meter list and Prometheus baseline scrape.
2. Count active series by metric family and tag combinations.
3. Pick one histogram, and record bucket count and series count before/after.
4. Send a fixed workload and measure samples/day at a 15-second scrape interval.
5. Change the interval to 30 or 60 seconds, and measure the reduction and dashboard impact.
6. Measure requests/s, spans/request, and average span payload.
7. Calculate spans/day at 100%, 25%, 10%, and 5% sampling.
8. Enable module spans and compare cost against traces with only HTTP/database spans.
9. Increase batch size or schedule delay in staging; record CPU, heap, export latency, and queue usage.
10. Simulate a slow Collector/backend in a test environment; observe queues, retries, and dropped/refused telemetry.
11. Test adding a high-value-count tag in testing; verify detector/MeterFilter detects or caps it.
12. Select a configuration meeting SLOs and document the rationale for keeping/dropping each signal.

Results template:

| Configuration | Samples/day | Spans/day | Export bytes/day | App CPU | Collector memory | Dropped telemetry | Meets SLO? |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline | … | … | … | … | … | … | … |
| Interval 30s | … | … | … | … | … | … | … |
| Sampling 10% | … | … | … | … | … | … | … |
| Reduced attributes | … | … | … | … | … | … | … |
| Tuned batch/queue | … | … | … | … | … | … | … |

### Self-Check Questions

1. Why does meter count not equal the number of time series stored by the backend?
2. How does scrape interval affect samples/day?
3. How do histogram buckets multiplied by tag combinations increase cardinality?
4. Why are order IDs and trace IDs unsuitable as metric tags?
5. What is the difference between Prometheus pull and Micrometer OTLP push?
6. Why does lowering trace sampling not automatically reduce metrics?
7. Large batch sizes can reduce network overhead, yet which costs do they increase?
8. How does a full queue in the SDK differ from a full queue in the Collector?
9. When does adding Collector replicas fail to clear a backlog?
10. Why does tail sampling need to receive candidate traces before deciding to keep or drop them?

## 22. Summary

Metrics and traces export cost depends on the entire path from in-application instrumentation to the backend. Metrics are heavily driven by active series, cardinality, histogram buckets, and scrape/export intervals. Traces are driven by request rate, spans/request, sampling ratio, and span size. Both also consume CPU, memory, network, Collector capacity, backend ingestion, and storage.

Measure active series, samples/s, spans/s, payload bytes, queue utilization, and dropped telemetry before optimizing. Reduce cardinality and unnecessary meters first; then tune histograms, intervals, sampling, span payloads, batching, and queues. Ensure metrics still reflect full traffic for SLOs, traces remain sufficient for debugging errors, and every change is backed by benchmarks proving cost decreased while operational quality remains acceptable.

## References

- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html).
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html).
- [OpenTelemetry — SDK Configuration Types](https://opentelemetry.io/docs/specs/otel/configuration/types/).
- [OpenTelemetry — Collector Resiliency](https://opentelemetry.io/docs/collector/resiliency/).
- [OpenTelemetry — Scaling the Collector](https://opentelemetry.io/docs/collector/scaling/).
- [OpenTelemetry — Deprecating the Collector Batch Processor (November 2026)](https://opentelemetry.io/blog/2026/collector-batching-migration/).
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/).
