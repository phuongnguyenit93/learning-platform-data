# Tuning Telemetry for Real-World Load

A Spring Modulith application can emit many kinds of telemetry: HTTP request metrics, domain event counters, module spans, logs, and traces from databases or HTTP clients. As traffic rises, those signals help spot issues, yet the observability pipeline itself consumes CPU, memory, network bandwidth, storage capacity, and backend budget.

Tuning telemetry means picking the right signals, detail level, and collection frequency for real-world load. The goal is to retain enough data to track SLOs, identify slow modules, detect abnormal event activity, and investigate incidents while bounding the volume created, transmitted, stored, and queried.

This lesson belongs to the **Performance** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** course. The course uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on building a telemetry budget for your load, tuning metrics/traces/logs, controlling cardinality, optimizing the Collector and storage, and verifying with load tests.

After this lesson, you will be able to:

- Distinguish the goals and costs of metrics, traces, logs, and module spans.
- Estimate telemetry volume from request rate, spans/request, and sampling.
- Choose detail levels for normal load, peak hours, and incident scenarios.
- Keep full aggregate metrics while tuning trace sampling ratios.
- Use Spring Modulith event metrics without creating unbounded cardinality.
- Tune exporter queues, batching, retries, and the Collector from measured data.
- Distinguish an overloaded Collector from an overloaded backend or network.
- Establish retention and verify observability after optimization.

> **Example scope:** Spring Boot 3.5.x, Spring Modulith 1.4.x, Micrometer, OpenTelemetry Collector, and a Prometheus-compatible metrics backend. Specific settings depend on tracer, exporter, Collector distribution, and backend. Verify versions before applying properties or Collector configurations.

## 1. Telemetry Must Serve Operational Questions

Not all data serves the same purpose. Before lowering sampling or disabling loggers, identify the questions the operations team needs answered.

| Signal | Primary Question | Data Form | Cost Characteristics |
| --- | --- | --- | --- |
| Metrics | Is the system healthy? How are error rates and latency changing? | Counter, gauge, histogram | Scales with metric count and label combinations |
| Traces | Which steps did a specific request pass through? | Traces and spans | Scales with request rate, spans/request, and sampling |
| Logs | What happened at a specific processing step? | Log events | Scales with log volume, message size, and log level |
| Module event metrics | Which modules are publishing events and at what rate? | Per-module/event counters | Scales with event types and tag combinations |

Spring Modulith observability can intercept Spring components belonging to an application module's API to create Micrometer spans. It also provides metrics for cross-module event interactions. Spring Boot/Micrometer wires Observations to metrics and tracing handlers according to the application configuration.

A sound strategy typically involves:

- Collecting aggregate metrics continuously to track SLOs and trends.
- Using sampled traces to investigate request paths.
- Writing selective, structured logs with correlation IDs.
- Monitoring event counters to spot modules or event types spiking abnormally.
- Increasing detail only within bounded time windows and scopes when investigating.

**Do not use a single sampling knob to tune every signal.** The **management.tracing.sampling.probability** property tunes tracing; it does not automatically reduce Prometheus metrics, event counters, or application logs.

## 2. Measure Real Load Before Changing Configuration

A 24-hour average can mask peak hours. Measure at least three regimes:

1. **Baseline load:** typical traffic with low concurrency.
2. **Peak load:** hours with high request, event, and background job volume.
3. **Burst load:** short spikes, retry storms, slow downstreams, or event backlogs.

For each regime, collect:

- Requests/second and concurrency.
- Module API crossings per request.
- Published event count and listener invocation count.
- Spans/request, logs/request, and average payload sizes.
- Application CPU, heap, allocation rate, GC, and network traffic.
- Export queues, retries, and dropped/refused telemetry at the Collector.
- Backend ingest rate, storage growth, and query latency.

Order placement flow example:

```mermaid
flowchart LR
    HTTP["HTTP: POST /orders"]
    ORDER["order"]
    INVENTORY["inventory"]
    PAYMENT["payment"]
    EVENT["OrderPlaced"]
    NOTIFY["notification"]
    HTTP --> ORDER
    ORDER --> INVENTORY
    ORDER --> PAYMENT
    ORDER --> EVENT
    EVENT --> NOTIFY
```

A single request might invoke inventory multiple times and emit an event to notification. If you merely count the four modules in the diagram, you will underestimate the actual span count. Measure span counts and event counts from a running workload.

### Separating Business Load from Telemetry Load

If CPU climbs alongside request rate while span export stays steady, the cause likely sits in business processing. If request rate is flat while Collector queues, exporter CPU, or backend ingestion climbs, investigate the telemetry pipeline. Both loads can rise together, so measure both the application and the observability infrastructure.

## 3. Estimating Telemetry Volume

A simple estimate helps set an initial budget.

\[
\text{module spans/s} \approx
\text{requests/s} \times
\text{module spans/request}
\]

If trace sampling is applied at the trace level with probability p, expected recorded/exported module spans are roughly:

\[
\text{sampled module spans/s} \approx
\text{requests/s} \times
\text{module spans/request} \times p
\]

Example:

- 120 requests/second.
- Average of 5 module spans/request.
- 10% sampling.

\[
120 \times 5 = 600
\]

The application executes roughly 600 module span invocations per second before sampling. At 10% sampling, expected recorded/exported module spans are about:

\[
600 \times 0.1 = 60
\]

If each encoded span averages 700 bytes, module spans account for roughly 42 KB/second, or around 3.6 GB/day before compression and protocol overhead. This is only a budgeting estimate; actual size depends on attributes, events, resource metadata, encoding, and batching.

### Estimate Each Source Separately

Do not lump all spans into one figure:

| Source | How to Estimate |
| --- | --- |
| HTTP server | Number of instrumented requests |
| Spring Modulith module spans | Invocations across instrumented component APIs |
| HTTP/database clients | Outbound calls per request |
| Messaging/event listeners | Publish, consume, and async processing counts |
| Background jobs | Execution frequency and spans per run |

For asynchronously executed event listeners, spans may not necessarily sit inside the originating request's trace. Measure listener executions separately and verify actual context propagation/correlation.

## 4. Setting Budgets Based on Observability Value

A telemetry budget should set limits for both the application and the backend:

- Maximum acceptable CPU and allocation overhead for instrumentation.
- Spans/second and bytes/second.
- Metric time series count and cardinality per metric family.
- Logs/second and average log size.
- Collector memory, queue capacity, and export concurrency.
- Backend ingest rate, retention, and storage capacity.
- Dashboard query latency and trace lookup latency.

You can use an initial decision matrix:

| Regime | Observability Goal | Typical Adjustments Considered |
| --- | --- | --- |
| Local development | Full visibility of every step for debugging | High sampling, test data, local trace backend |
| Staging/load test | Compare load levels and validate instrumentation | Sampling high enough for analysis; hold workload constant across runs |
| Normal production | Track SLOs at predictable cost | Full metrics, budgeted trace sampling, selective logs |
| Production incident | Increase detail within a controlled scope | Temporarily raise sampling or enable time-boxed targeted diagnostics |
| Backend overloaded | Protect applications and pipeline | Drop low-priority data, inspect queues/backend, keep essential SLO signals |

This is a decision framework, not a default config for every system. Every change needs an owner, a time limit, and rollback criteria so expensive debug modes do not stay enabled after an incident ends.

## 5. Tuning Metrics and Module Event Counters

Metrics usually form the baseline signal for dashboards and alerts. They should continue reflecting full business traffic even when trace sampling is low.

Spring Modulith 1.4 provides observability support for module interactions and counters for cross-module events. Use event metrics to monitor publication trends by module/event—for example, spotting an order module spiking OrderPlaced events or an event type suddenly disappearing.

### Keep Tags Bounded

Suitable tags typically include:

- Module identifier.
- Event type defined in code.
- Outcome or status from a fixed value set.
- Business channel backed by an enum or bounded category.

Avoid putting unbounded values into metric tags:

- User IDs or tenant IDs when counts are very large.
- Order IDs, event UUIDs, or request IDs.
- Emails, full URLs, or user-entered strings.
- Exact timestamps or random values.

Each tag combination creates a separate meter/time series. An event counter that normally has only dozens of combinations can explode into millions of series if per-event IDs are attached.

### Controlled Custom Event Metric Tags

Spring Modulith provides ModulithEventMetricsCustomizer to customize per-event-type counters. Add tags only when values are low-cardinality and useful on dashboards.

Illustrative example where channel is an enum with a fixed set of values:

```java
@Configuration(proxyBeanMethods = false)
class ModulithMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, counter) ->
                counter.tag("channel", event.channel().name())
        );
    }
}
```

Never replace channel with order ID or customer ID. When you need to investigate an individual event, use trace/log correlation or event publication records per business workflow; do not turn every event into a metric series.

### Histograms and Percentiles

Latency histograms are valuable for p95/p99 and SLOs, yet every bucket and tag combination multiplies series counts. Enable histograms only on metrics requiring percentile analysis; do not turn them on broadly across all observations without estimating cardinality first.

Example enabling histograms for HTTP server requests:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

Inspect actual buckets, tag keys, and series at the /actuator/prometheus endpoint. Use route templates rather than URLs containing dynamic IDs. If your backend supports native histograms or a different histogram storage format, follow your backend's conventions.

### Distinguish Event Metrics from Event Publication Registry

Telemetry counters tell you how many events were published. The Event Publication Registry persists publication state for transactional listeners to support tracking/retries. These are two distinct mechanisms.

If the registry retains publications long-term, uncompleted rows or unpurged completed rows can bloat database size and query cost. Maintain an appropriate purge/archive policy for the registry; lowering trace sampling does not reduce registry storage cost.

## 6. Tuning Trace Sampling for Load

Spring Boot defaults to sampling roughly 10% of requests to avoid overloading the trace backend. This can be configured via:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

Valid values range from 0.0 to 1.0. 0.1 corresponds to roughly 10%; 1.0 samples all traces under the ratio sampler; 0.0 drops traces under the ratio sampler.

Externalize this value per environment. Local setups can choose high sampling to reproduce bugs; production chooses a ratio based on spans/second, retention, and backend capacity. There is no single production ratio right for every system.

### Sampling Does Not Tune Metrics

Trace sampling governs which traces are recorded/exported. It does not automatically reduce:

- HTTP request counters and histograms.
- Modulith event counters.
- JVM/process metrics.
- Logs emitted by application loggers.
- Records in the Event Publication Registry.

Therefore, if the metrics backend is overloaded, fix metric cardinality, histograms, and scrape strategy. Lowering trace sampling will not fix an excessive time-series count.

### Head Sampling vs. Tail Sampling

Head sampling decides at trace start before the final request outcome is known. It is simple and nearly stateless; sampling probability can be configured in the application.

Tail sampling decides after the Collector has received a trace's spans, enabling retention of error or slow traces based on final outcomes. However, tail sampling requires per-trace buffers and state, increasing memory/CPU and requiring all spans of a trace to route to the same sampler instance. It is not something to turn on casually when the Collector is already resource-constrained.

If the application head-samples and drops a trace before sending, the tail sampler cannot recover lost spans. When using tail sampling, design SDK sampling, Collector routing, memory limits, and failure behavior together.

### Coordinate Sampling Across Services

In distributed tracing, child spans can honor the parent's sampling decision. If the first service samples 10%, downstream services cannot arbitrarily re-sample traces marked unsampled upstream. Align propagation formats and sampling policies across services to avoid fragmented traces.

## 7. Tuning Logs for Load

Logs grow quickly when applications write a line per event, per retry, or per loop iteration. When traffic increases 10x, log volume can grow proportionally or even more if errors/retries occur.

Key principles:

- Keep ERROR/WARN logs meaningful and avoid logging the same error at every layer.
- Write selective completion logs for workflows requiring audit; avoid logging every object/event payload.
- Use DEBUG/TRACE with time limits and narrow package/component scopes.
- Rate-limit or deduplicate repetitive errors while keeping counters/alerts to track frequency.
- Include trace ID/span ID to correlate logs with traces instead of dumping entire requests.
- Use structured logging and field allowlists; avoid long messages and raw payloads.
- Align retention with operational needs and data policies.

During an incident, if DEBUG must be enabled for the payment module, specify scope, duration, synthetic vs. real data, destination sink, and turn-off criteria upfront. Avoid turning on application-wide TRACE during peak hours.

## 8. Tuning the OpenTelemetry Collector for Queues and Load

The Collector is its own pipeline. Monitor queues and memory to see whether data arrives faster than it can be exported.

Key metrics include:

| Collector metric | Meaning | Action When Spiking Abnormally |
| --- | --- | --- |
| otelcol_exporter_queue_size | Items waiting for export | Identify which exporter/backend is bottlenecked |
| otelcol_exporter_queue_capacity | Queue capacity | Compare size/capacity and memory budget |
| otelcol_exporter_enqueue_failed_spans | Spans rejected from queue | Check full queues and export rate |
| otelcol_exporter_send_failed_spans | Failed span sends | Check backend, network, and retries |
| otelcol_processor_refused_spans | Spans refused by memory limiter | Check memory pressure and Collector capacity |

OpenTelemetry Collector guidance suggests considering scaling when queues consistently approach roughly 60–70% capacity, though this is only a reference threshold. Evaluate alongside memory, export latency, rejected spans, backend ingestion, and sustained duration.

### Do Not Scale the Collector Mechanically

If the backend is slow or the network is saturated, adding Collectors can add more load onto the backend/network. Identify the bottleneck:

- Queue rising and Collector CPU/memory high: consider adding Collector resources or replicas.
- Queue rising while Collector is mostly idle and backend latency is high: investigate the backend.
- send_failed_spans rising: inspect endpoint errors, authentication, quotas, or networking.
- processor_refused_spans rising: memory limiter is refusing data; inspect heap, batch/queue sizes, and load.
- Queue stays low with zero drops: scaling is likely unnecessary.

### Queues, Retries, and Persistent Storage

Sending queues buffer data when the backend is temporarily unavailable. Larger queues absorb short bursts at the cost of extra RAM; they do not fix a backend whose sustained processing speed lags behind arrival rate.

For critical Collector gateways, you can use a persistent queue/WAL if disk and operational costs are acceptable. Set retry timeouts to match acceptable outage windows while monitoring disk usage. Never grow queues infinitely to mask an under-provisioned backend.

### Recent Note on Collector Batching

At the time of writing (November 2026), the OpenTelemetry Collector has officially deprecated the `batch` processor. The recommended direction for most exporters is built-in batching inside `sending_queue`; cases genuinely needing processor-stage batching can look at `queue_batch`.

Example illustrating exporter-level batching in current Collector configs:

```yaml
exporters:
  otlp:
    endpoint: otel-gateway:4317
    sending_queue:
      enabled: true
      batch:
        enabled: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp]
```

This configuration is an illustrative skeleton; add TLS, authentication, retries, storage, and queue sizing for your environment. Do not copy verbatim if your active exporter/distribution does not yet support exporter-level batching.

OpenTelemetry announced plans to enable exporter-level batching by default across most exporters in Collector v0.171.0 (targeted February 2027) and remove the `batch` processor from core distributions in v0.177.0 (targeted May 2027). Schedules may shift with releases. If your current pipeline still uses `processors: [batch]`, plan a migration and re-check queue capacity, because moving batching from pre-queue to post-queue can change how many requests are buffered.

## 9. Managing Cardinality and Payload Size

High cardinality increases meter/time-series counts and can tax memory, CPU, and indexes in both the application and metrics backend. Common problematic values include trace ID, request ID, user ID, email, full URL, and timestamps.

| Data | Appropriate Place | Should Not Be Used As |
| --- | --- | --- |
| Module name | Metric tag, span attribute | Dynamic metric name |
| Bounded event type | Event counter tag | Label containing event UUID |
| Outcome/status | Metric tag | Arbitrary exception string |
| Trace ID | Trace store, log field, exemplar | Prometheus label |
| Request/user ID | Controlled trace/log if truly needed | Metric label |
| URL template | Metric tag | Full URL with dynamic ID |
| Business payload | Domain event store | Log/span/metric tag |

Beyond tag combination count, span size also matters. A span carrying numerous attributes, events, stack traces, or exception messages increases export bytes and index costs. Keep only metadata needed for operational questions.

Micrometer Observation distinguishes low-cardinality and high-cardinality key values. Low-cardinality values can go into metrics; high-cardinality values belong in tracing/logging backends built to handle them. Never turn unbounded data into metric tags.

## 10. Retention, Scrape Interval, and Storage Cost

Telemetry does not end at successful export. The longer data is retained, the costlier storage, indexing, and queries become.

### Metrics

- Retain aggregate metrics long enough for trend and SLO analysis.
- Reduce cardinality before reducing resolution.
- Tune scrape interval to rate of change and alerting requirements.
- Avoid overly dense scraping if dashboards do not need that resolution.
- Keep histograms for latencies requiring percentile analysis.

### Traces

- Pick retention based on incident investigation windows.
- Detailed traces can often have shorter retention than aggregate metrics.
- Limit unnecessary attributes and span events.
- If error traces must be kept longer, consider well-designed tail sampling with adequate resources.

### Logs

- Separate operational logs from audit records when retention requirements differ.
- Do not retain DEBUG/TRACE logs as long as critical business logs.
- Enforce access controls and data deletion policies.
- Audit log collectors, archives, and backups alike.

A retention table should be confirmed by system owners:

| Signal | Expected Retention | Rationale |
| --- | --- | --- |
| SLO metrics | Per reporting cycle | Weekly/monthly comparisons |
| Sampled traces | Per investigation window | Finding anomalous requests |
| INFO/WARN/ERROR logs | Per runbook and audit needs | Operational investigation |
| Temporary DEBUG/TRACE | Short, time-boxed | Controlled debugging |

No single retention day count fits every organization. Factor in legal requirements, contracts, budget, and data sensitivity.

## 11. Environment-Specific Configuration and Controlled Changes

A baseline configuration might set sampling at 10%, keep metrics and event counters active, and set log level to INFO:

```yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  tracing:
    sampling:
      probability: 0.1

logging:
  level:
    root: INFO
    com.example.shop: INFO
```

Locally, you can override sampling to 1.0 to inspect full traces for test data. In production, change sampling via externalized configuration/config server or deployment environment following organizational process.

Every change should record:

1. Before and after values.
2. Rationale and triggering metric.
3. Affected service/module/environment scope.
4. Expiration window if an incident setting.
5. Success criteria and rollback conditions.
6. Accountable owner verifying the outcome.

Avoid updating sampling, histograms, log levels, queues, and retention simultaneously. Change one group at a time so you know which change caused the impact.

## 12. Signal-Driven Tuning Workflow

Use this table to pick actions by symptom:

| Symptom | Check First | Potentially Appropriate Adjustment |
| --- | --- | --- |
| Trace backend ingest spikes | Spans/request, sampling, span size | Lower sampling deliberately; drop unneeded attributes |
| App CPU rises when tracing enabled | JFR/profiler, invocation count, allocations | Trim unneeded spans, inspect instrumentation and handlers |
| Metrics backend has too many series | Tag cardinality, histogram buckets | Normalize tags, drop dynamic tags, limit histograms |
| Event counters spike abnormally | Event rate by module/type | Investigate publisher/listener; do not lower sampling to hide an event storm |
| Log ingest climbs sharply | Logs per request, retry/error loops, message size | Cut repetitive logs, rate-limit, tune levels and fields |
| Collector queue climbs | Queue size/capacity, exporter latency, memory | Determine whether Collector or backend is the bottleneck before scaling |
| Collector refuses spans | Memory limiter, heap, and queues | Tune memory/capacity, drop low-priority load |
| Backend send failures rise | Endpoint, quota, network, retries | Fix backend/network; do not merely add Collector replicas |
| Storage grows rapidly | Bytes/span, retention, cardinality | Trim payloads, align retention, and reduce tag counts |
| Incident requires keeping error traces | Sampling strategy and Collector capacity | Consider well-designed, time-boxed tail sampling |

An operational workflow can be illustrated as follows:

```mermaid
flowchart TD
    A["Measure business and telemetry load"] --> B["Identify rising signal"]
    B --> C{"Where is the bottleneck?"}
    C -->|Application| D["CPU, allocation, spans/request"]
    C -->|Collector| E["Queue, memory limiter, export"]
    C -->|Backend/network| F["Ingest latency, quota, network"]
    D --> G["Trim unnecessary instrumentation/tags"]
    E --> H["Tune queue/consumers or scale appropriately"]
    F --> I["Fix backend or network"]
    G --> J["Load test and verify coverage"]
    H --> J
    I --> J
```

## 13. Lab: Building a Telemetry Budget for an Order Flow

**Scenario:** A Spring Modulith application contains order, inventory, payment, and notification modules. Peak hour reaches 120 requests/second; an average request crosses 5 module API calls and emits one OrderPlaced event.

Steps:

1. Record Spring Boot, Spring Modulith, Micrometer, tracer, Collector, and backend versions.
2. Measure request rate, concurrency, module API invocations/request, and event rate under both baseline and peak load.
3. Compute module spans/second pre-sampling and estimate bytes/day using measured span sizes.
4. Confirm HTTP metrics and Modulith event counters still reflect full load with trace sampling at 10%.
5. Test 10%, 25%, and 100% sampling on the same workload; measure p95/p99, CPU, allocation, spans/s, and backend ingestion.
6. Audit metric tags; eliminate trace IDs, request IDs, and unbounded values from metric labels.
7. Audit log volume per request and event; remove full payload logging or redundant log lines.
8. Monitor Collector queue size/capacity, enqueue failures, send failures, refused spans, and memory.
9. If queues grow, determine whether the Collector, network, or backend is bottlenecked before resizing queues or adding replicas.
10. Check if the Collector configuration uses the `batch` processor; if so, plan migration to exporter-level batching or `queue_batch` per version.
11. Define separate retention policies for metrics, traces, and logs; calculate storage from actual ingest rates.
12. Re-run the workload after each change and verify traces still capture key module spans, event metrics remain intact, and dashboards/alerts function properly.

**Completion criteria:** You have a measurement-backed telemetry budget table, sampling aligned with load, metrics unaffected by trace sampling, bounded cardinality, a Collector without unexpected drops, and an operations team ready to scale observability up or down as load shifts.

## References

- [Spring Modulith 1.4 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/1.4/production-ready.html): module spans, metrics, and observability support.
- [Spring Modulith 1.4 — ModulithEventMetricsCustomizer API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): customizing counters for cross-module events.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/1.4/events.html): Event Publication Registry, completion, and housekeeping.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): sampling probability and tracer configuration.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): the management.tracing.sampling.probability property.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): Observation lifecycle, handlers, and cardinality.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): detecting meters with high tag cardinality.
- [OpenTelemetry Collector — Scaling](https://opentelemetry.io/docs/collector/scaling/): queues, memory limiter, scaling, and backend bottlenecks.
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/): sending queues, retries, persistent storage, and data loss.
- [OpenTelemetry — Deprecating the Collector Batch Processor](https://opentelemetry.io/blog/2026/collector-batching-migration/): exporter-level batching, queue_batch, and batch processor deprecation roadmap.

**Key takeaway:** Tuning telemetry for real-world load starts with measurement. Keep aggregate metrics for SLOs, pick trace sampling within budget, log selectively, control cardinality, and scale the Collector only when it is genuinely the bottleneck. After every change, re-run the workload and confirm investigation data remains complete.
