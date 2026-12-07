# Integrating Prometheus Metrics and Data Model Differences

Prometheus and OpenTelemetry both support metrics collection, yet they model and transport data differently. Prometheus typically scrapes an endpoint periodically and stores time series identified by a metric name and a label set. OpenTelemetry models measurements through instruments, metric data points, Resource, instrumentation scope, attributes, aggregation, and temporality; data is typically exported over OTLP.

When integrating Prometheus with Java/Spring Boot applications, you must decide where metrics are created, where they are scraped or received via OTLP, and how data is converted between the two models. Seeing the same number on a dashboard is not enough to conclude that two metrics share the same semantics. Counters, histograms, labels, Resource attributes, temporality, and exemplars can change meaning when crossing a bridge or exporter.

In the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module, traces, metrics, and logs are collected from Java/Spring Boot and routed through the Collector. This lesson focuses on Prometheus metrics integration, data model differences, and architectural choices to preserve metric identity, cardinality, and metric-to-trace correlation.

## 1. Overview of the Two Metrics Models

Prometheus generally treats metrics as a collection of time series. Each series is identified by a metric name and a set of labels; each sample has a timestamp and a value. The Prometheus server actively scrapes a target's endpoint on a schedule.

OpenTelemetry views a metric as data produced by an instrument within an instrumentation scope and Resource. A data point carries attributes, timestamps, a value, and aggregation-specific fields. The SDK typically aggregates measurements over an interval and exports them via OTLP.

| Aspect | Prometheus | OpenTelemetry Metrics |
|---|---|---|
| Data identity | Metric name + label set | Metric name + Resource + attributes + scope |
| Common collection | Pull/scrape | Push/export via reader or collector pipeline |
| Unit | Usually encoded in the name and metadata | Unit is separate metadata on the metric |
| Counter | Monotonically increasing sample, often `_total` suffix | Counter instrument with aggregation and temporality |
| Histogram | Bucket series, sum, and count; native histograms depending on config | Histogram data point with explicit or exponential buckets |
| Identity source | Target labels and metric labels | Resource attributes and data point attributes |
| Trace linking | Exemplars if supported | Exemplars carrying trace context when present |

Both models can represent many similar kinds of measurements, though the mapping is not always one-to-one. Define semantics before picking an exporter or receiver.

## 2. Prometheus Scrape Model

In the pull model, the Prometheus server periodically calls an HTTP endpoint on the target, usually a metrics path. The target returns metric families in a supported exposition format.

~~~mermaid
flowchart LR
    APP[Spring Boot app] --> ENDPOINT[/actuator/prometheus]
    PROM[Prometheus server] -->|HTTP scrape| ENDPOINT
    PROM --> TSDB[Prometheus TSDB]
    GRAF[Dashboard and alert rules] --> TSDB
~~~

Advantages of the scrape model:

- Prometheus controls the collection interval.
- Targets do not need to know the address of the Prometheus server.
- Prometheus can detect down targets via scrape status.
- Service discovery and scrape labels help manage many targets.

Limitations:

- Targets must expose an endpoint reachable from Prometheus.
- Firewalls, service discovery, authentication, and TLS must be configured properly.
- If the scrape interval is long, data does not reflect instantaneous changes.
- Targets must serve scrape requests; scraping too frequently or heavy endpoints can create overhead.

Target scrape status and business metrics are two different signals. A target may scrape successfully while an application metric is missing; conversely, a target may be down and produce no new samples.

## 3. OpenTelemetry OTLP Push Model

With OTLP, the application or Collector exports metrics to a telemetry receiver endpoint. The SDK can use a `PeriodicExportingMetricReader` to collect and send metric data periodically. The Collector can also receive OTLP metrics, process them, and export them to backends.

~~~mermaid
flowchart LR
    APP[Spring Boot + OTel SDK] -->|OTLP metrics| COL[OpenTelemetry Collector]
    COL --> PROC[Processors and routing]
    PROC --> PROM[Prometheus-compatible backend]
    PROC --> OTHER[Other metrics backend]
~~~

Advantages:

- Applications do not need to expose a separate scrape endpoint per backend.
- The Collector can centralize authentication, batching, routing, and transformations.
- One OTLP source can be routed to multiple backends by policy.
- Resource attributes travel alongside telemetry per the OpenTelemetry data model.

Trade-offs:

- Senders must know the receiver's endpoint and credentials.
- Retries, queues, timeouts, and network outages must be managed.
- Reader/export intervals affect latency and export volume.
- If a backend only supports Prometheus scraping, an exporter endpoint or compatible bridge is required.

Prometheus scrape and OTLP push are not interchangeable simply by swapping URLs. They have distinct lifecycles, failure handling, and data models.

## 4. Spring Boot Metrics via Micrometer

Spring Boot Actuator commonly integrates Micrometer to collect metrics for the HTTP server, JVM, process, datasources, and application code. When a Prometheus registry is present, the application can expose an endpoint such as `/actuator/prometheus`.

Endpoint configuration example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    prometheus:
      access: read-only
~~~

This example only illustrates exposing the endpoint. Access permissions, authentication, network policy, and access control syntax depend on the Spring Boot/Actuator version. Do not expose metrics endpoints publicly if they can leak internal information.

Add a Prometheus registry compatible with the Micrometer/Spring Boot version in use. Do not pick an independent registry version without checking the Spring Boot BOM and dependency graph.

With Gradle, the common dependency is:

~~~kotlin
runtimeOnly("io.micrometer:micrometer-registry-prometheus")
~~~

Spring Boot dependency management normally manages the Micrometer registry version. If the project does not use the Spring Boot BOM, pin a registry version compatible with Micrometer core. The endpoint only appears when the registry is on the runtime classpath and the Actuator endpoint is exposed.

If the application already uses Micrometer, decide whether Micrometer is the primary metrics source, the OpenTelemetry SDK is the primary source, or both are bridged intentionally. Do not enable two instrumentations measuring the same request and exporting the same metric family without a deduplication plan.

## 5. Integrating Micrometer and OpenTelemetry

Micrometer and OpenTelemetry both provide metrics APIs, but they have separate abstractions and lifecycles. They can be combined in several ways:

1. Micrometer creates metrics and the Prometheus registry exposes a scrape endpoint.
2. Micrometer metrics are exported via Micrometer's OTLP registry if supported by the project's version and architecture.
3. OpenTelemetry API/SDK creates metrics directly, while Micrometer continues serving unmigrated libraries or modules.
4. The Collector scrapes Prometheus endpoints and receives OTLP from other applications in the same system.

Micrometer's OTLP registry is a Micrometer export path; do not assume meters are automatically registered with the OpenTelemetry SDK `MeterProvider` in the same JVM. If using another bridge or integration to connect the two APIs, verify the exact component and version deployed. Check instrument types, aggregation, naming, units, and Resource mapping after conversion.

If running both APIs concurrently during migration, assign ownership rules by metric family or subsystem. For example, HTTP server metrics are produced by only one instrumentation; business metrics are produced by one API owner; do not let both the Agent and Micrometer produce two equivalent sets of HTTP duration metrics.

## 6. Prometheus Receiver in the OpenTelemetry Collector

The Collector can scrape Prometheus targets via the Prometheus receiver. The receiver uses Prometheus-like scrape configuration to pull metrics from endpoints and feed them into a Collector pipeline.

Illustrative configuration example:

~~~yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: spring-boot
          scrape_interval: 15s
          metrics_path: /actuator/prometheus
          static_configs:
            - targets: ["checkout-api:8080"]

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [debug]
~~~

This is an example for Collector Contrib or a distribution containing the Prometheus receiver. Confirm the component exists in the deployed binary and validate with the exact version. Target endpoints must be resolvable from the Collector's network namespace; the service name in the example is illustrative only.

The Prometheus receiver centralizes scrape configuration in the Collector. When the Collector scrapes a target, the Collector is the pull initiator. This differs from an application actively pushing OTLP to the Collector.

## 7. Exposing OpenTelemetry Metrics for Prometheus Scraping

Another option is having the application use the OpenTelemetry SDK to generate metrics and expose them via a Prometheus exporter endpoint. Prometheus scrapes this endpoint like a standard target.

~~~mermaid
flowchart LR
    APP[Spring Boot + OTel SDK] --> EXP[Prometheus metrics exporter]
    PROM[Prometheus server] -->|scrape| EXP
    PROM --> DB[Prometheus TSDB]
~~~

The exporter converts OpenTelemetry metric data into the Prometheus exposition format. Conversion may alter metric names, unit suffixes, temporality, histogram representations, and Resource attributes according to the exporter's mapping.

Choose an exporter version compatible with the OpenTelemetry SDK and check component support status in the Java ecosystem. Do not assume the exporter has the exact same feature set as the OTLP exporter or supports every Prometheus data type.

If a Collector is already in the middle, consider letting the application export OTLP to the Collector instead of opening another direct scrape endpoint; the decision depends on topology, access control, and operations.

## 8. Prometheus Receiving OTLP Directly

Some Prometheus versions support receiving OTLP metrics via an OTLP receiver when the corresponding feature is enabled. This lets applications or the Collector push OTLP directly to Prometheus without exposing scrape endpoints on targets. In versions requiring a feature flag, enable the receiver per server documentation, such as the `web.enable-otlp-receiver` option.

~~~mermaid
flowchart LR
    APP[Spring Boot + OTel SDK] -->|OTLP HTTP| PROM[Prometheus OTLP receiver]
    PROM --> TSDB[Prometheus TSDB]
~~~

This capability depends on the Prometheus version, server configuration, and feature maturity of the deployed build. Consult the documentation for the exact version, OTLP endpoint, and supported protocols; do not assume OTLP/gRPC is accepted if the server only exposes OTLP/HTTP. Also check how Resource attributes are converted into labels.

Do not assume the OTLP receiver is enabled by default in all Prometheus builds. In production, verify feature flags, authentication/TLS, ingest limits, and server restart behavior before adopting this path.

## 9. Exporting OTLP Metrics from the Collector to a Prometheus-Compatible Backend

If applications send OTLP to the Collector, the Collector can forward metrics to a Prometheus-compatible backend using an exporter supported by the distribution. Depending on architecture, the exporter may expose a Prometheus scrape endpoint or send via Prometheus Remote Write.

| Path | Active Sender | Receiving Backend |
|---|---|---|
| Collector Prometheus exporter | Prometheus scrapes the Collector | Exposition endpoint |
| Collector Prometheus Remote Write exporter | Collector sends HTTP write requests | Remote Write receiver |
| Collector OTLP exporter | Collector sends OTLP | OTLP receiver |

Component names and support status vary by Collector distribution/version. Verify the exporter is in the binary, configure endpoints/authentication, and check data model limits before deploying. Do not reuse a Prometheus exporter config for a Remote Write exporter; they are two distinct transport flows.

## 10. Choosing an Integration Architecture

| Architecture | Best Fit When | Points to Watch |
|---|---|---|
| Prometheus scrapes Spring Actuator | Application already uses Micrometer and Prometheus | Manage scrape config, endpoint security, and label mapping |
| Collector Prometheus receiver | Want to centralize scraping and routing in the Collector | Collector must reach targets and include the receiver component |
| OTel SDK → Collector OTLP | Want to standardize telemetry on OpenTelemetry | Manage OTLP endpoints, queues, retries, and Resource |
| OTel Prometheus exporter → Prometheus scrape | Need to expose OTel metrics via a pull model | Verify exporter mapping and endpoint lifecycle |
| Collector → Remote Write | Want the Collector to push OTLP metrics to Prometheus-compatible storage | Check Remote Write support, mapping, and backend limits |
| OTLP receiver in Prometheus | Prometheus version supports it and policy permits | Verify feature availability, protocol, and Resource mapping |

Choose one primary path per metric family. Multiple paths may coexist during a transition period, but there must be a clear justification, distinct metric names, or deduplication to prevent double ingestion.

## 11. Comparing Metric Types and Instruments

The Prometheus exposition format defines metric types such as counter, gauge, histogram, and summary. The OpenTelemetry API defines instruments such as Counter, UpDownCounter, Histogram, Gauge, and asynchronous instruments. These concepts are close but do not always map one-to-one.

| OpenTelemetry Instrument | Meaning | Common Prometheus Mapping |
|---|---|---|
| Counter | Monotonically increasing value | Counter time series |
| UpDownCounter | Value that can increase and decrease | Gauge or aggregated representation depending on exporter |
| Histogram | Distribution of measurements | Histogram |
| Gauge | Current recorded value | Gauge |
| ObservableCounter | Reads monotonic sum via callback | Counter |
| ObservableUpDownCounter | Reads increasing/decreasing value | Gauge or corresponding mapping |
| ObservableGauge | Reads value at collection time | Gauge |

Exact mappings depend on the exporter/bridge. Do not convert an UpDownCounter into a Prometheus counter because that violates monotonic-increase semantics. If an exporter represents it as a gauge, dashboards and alerts must treat it as a value that can rise or fall.

Prometheus Summary has no direct equivalent instrument in the OpenTelemetry Metrics API. If you need percentiles that can be aggregated across instances, histograms are usually a better choice than summary quantiles; pre-computed summary quantiles cannot be summed accurately across replicas like histogram buckets.

## 12. Counters and Temporality

A Prometheus counter typically represents a monotonically increasing cumulative total since process start. When a process restarts, the counter resets; Prometheus query functions such as `rate` and `increase` are designed to handle counter resets under Prometheus rules.

An OpenTelemetry Counter can be exported with cumulative or delta temporality depending on the SDK reader, exporter, and backend. A cumulative data point contains the cumulative sum since a start time; a delta data point contains the increment over an interval.

| Temporality | Contents | What to Verify When Converting to Prometheus |
|---|---|---|
| Cumulative | Total from start time to current time | Reset/start time and how the backend ingests counters |
| Delta | Increment over the preceding interval | Whether a component converts delta to cumulative or the backend supports delta |

Prometheus counter time series expect cumulative behavior. If delta points are written as standalone counter samples without proper accumulation, `rate`/`increase` can produce wrong results or show unexpected counter drops.

When configuring the OpenTelemetry SDK/Collector exporter, confirm the temporality selector and backend expectations. Do not just compare metric names; inspect series values across multiple collection intervals, across restarts, and during exporter retries.

## 13. Histograms: Buckets, Sum, and Count

A classic Prometheus histogram is typically represented as several series:

- metric bucket with label `le` for each bucket boundary.
- metric sum for the sum of observations.
- metric count for the number of observations.

An OpenTelemetry explicit histogram data point stores count, sum, and bucket counts alongside boundaries inside a single data point. An exporter can convert them into Prometheus bucket series, sum, and count.

Prometheus exposition example:

~~~text
http_server_request_duration_seconds_bucket{le="0.1"} 42
http_server_request_duration_seconds_bucket{le="0.5"} 91
http_server_request_duration_seconds_bucket{le="+Inf"} 100
http_server_request_duration_seconds_sum 18.4
http_server_request_duration_seconds_count 100
~~~

Buckets in a classic histogram are cumulative: a bucket at a larger boundary includes observations from smaller buckets. When checking mappings, ensure bucket counts are not mistaken for per-interval counts.

OpenTelemetry also supports exponential histogram data points. Not every Prometheus exporter or backend preserves the exponential histogram structure natively; it may require conversion, precision reduction, or falling back to a classic histogram representation. Check whether the backend and exporter support native histograms before relying on that feature.

## 14. Summaries and Percentiles

A Prometheus Summary can export client-computed quantiles, such as p50 or p99, alongside sum/count. These quantiles cannot be aggregated accurately across multiple replicas because each target computes percentiles on its own local observation set.

An OpenTelemetry Histogram preserves distributions via buckets and lets the backend compute approximate percentiles after aggregation. If the goal is aggregating latency across instances, histograms are generally more appropriate than summary quantiles.

When migrating from Summary to Histogram:

1. Define bucket boundaries aligned with SLOs and the latency distribution.
2. Check whether dashboard/alert queries use quantiles or bucket data.
3. Update metric names or schema mappings if semantics change.
4. Run controlled parallel collection to compare during migration.
5. Verify storage/cardinality impact before scaling up.

Do not treat p99 from a summary and p99 from a histogram as the same calculation when their aggregation scope and method differ.

## 15. Metric Naming and Unit Conventions

Prometheus commonly uses metric name suffixes to indicate units or types, such as `_seconds`, `_bytes`, and `_total`. OpenTelemetry stores units as separate metadata, typically using UCUM-style unit strings, and exporters may normalize names to follow Prometheus naming conventions.

Examples:

| Meaning | OpenTelemetry Name/Unit | Possible Prometheus-Style Name |
|---|---|---|
| Request duration | `http.server.request.duration`, `s` | `http_server_request_duration_seconds` |
| Process memory | `process.memory.usage`, `By` | `process_memory_usage_bytes` |
| Application request count | `app.requests`, `{request}` | `app_requests_total` |

Actual names depend on instrumentation semantic conventions and exporter mappings. The examples in the table illustrate typical conversions, not a guarantee of the exact name every exporter produces.

Do not append suffixes twice. If an exporter already normalizes a metric to `_seconds`, do not rename it to `_seconds_seconds`. Inspect metric metadata, units, and queries before and after mapping.

Keep names stable across versions. Renaming metrics can break dashboards, alerts, recording rules, and SLO queries even while new data continues ingesting.

## 16. Resource Attributes and Prometheus Labels

OpenTelemetry Resource describes the telemetry producer, such as `service.name`, `service.version`, `deployment.environment.name`, and `service.instance.id`. Data point attributes describe the specific measurement, such as method, route template, status class, or operation.

Prometheus attaches labels to each time series. When converting from OpenTelemetry, the exporter/receiver must decide which Resource attributes become labels, which remain metadata, and which are dropped.

| OpenTelemetry | Role | Common Prometheus Mapping |
|---|---|---|
| `service.name` | Service identity | `service_name` label |
| `service.instance.id` | Instance identity | `instance` label or target metadata |
| `deployment.environment.name` | Environment | `environment` label |
| `http.request.method` | Request dimension | `method` label |
| `http.route` | Route template | `route` label |
| `http.response.status_code` | Status code | `status_code` label |

Do not turn every Resource attribute into a label by default. Labels define time series identity; high-valued labels can drive rapid cardinality growth. Some backends provide separate Resource metadata mechanisms, so mapping into labels is not always necessary.

## 17. Target Labels and Metric Labels Can Collide

In the Prometheus scrape model, Prometheus may add target labels such as `job` and `instance`. Metric exposition may also contain labels with the same names. If a label collision occurs, handling depends on scrape configuration and `honor_labels` policy.

When the Collector scrapes a Spring Boot endpoint, distinguish:

- Target identity attached by scrape configuration/service discovery.
- Resource identity converted into metric labels.
- Labels inherent to the metric exposition.

Pick one authoritative source for service, instance, and environment. For instance, target labels can be the authoritative source for scrape instances; Resource attributes can be the source for service identity; avoid letting two sources write different values into the same label key.

If both values must be preserved, use distinct names such as `discovered_instance` and `service_instance_id` per an agreed schema while capping label counts.

## 18. Cardinality and Label Costs

Every combination of metric name and label set creates a time series. Adding a label with millions of values such as `user_id`, `order_id`, `session_id`, or `request_id` multiplies the number of time series across dimensions.

For example, a metric with:

- 5 service instances.
- 4 HTTP methods.
- 20 route templates.
- 5 status classes.

The maximum series count across these dimensions is 5 × 4 × 20 × 5 = 2,000 series for a single metric family. Adding 100,000 user IDs could theoretically expand cardinality up to 200 million combinations before practical constraints kick in.

Do not use unique identifiers as Prometheus labels or OTel metric attributes. Values needed for per-request lookup belong in controlled traces/logs, not metric dimensions.

Set a cardinality budget per metric family. Monitor active series, churn, label counts, and ingestion rates after changing mappings or instrumentation.

## 19. Exemplars Linking Metrics to Traces

An exemplar is a sample measurement attached with trace context, typically containing a Trace ID and Span ID. Prometheus exposition/OpenMetrics and some backends can retain exemplars so operators can jump from an anomalous metric data point to a representative trace.

Exposition example with an exemplar:

~~~text
http_server_request_duration_seconds_bucket{le="0.5"} 91 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736"} 0.42
~~~

This is an illustrative example; exact syntax and exemplar storage support depend on the exposition format, scrape configuration, and backend. When converting an OTLP histogram to Prometheus, the exporter may keep, convert, or drop exemplars depending on support.

Verify:

1. The SDK creates an exemplar with trace context when the measurement occurs within an active span.
2. The exporter/bridge preserves the exemplar across the conversion step.
3. Prometheus scrape or OTLP ingest stores the exemplar.
4. The backend can query the exemplar and open the trace via Trace ID.
5. The trace backend still retains the trace and the user has permission to access it.

Do not assume exemplars are broken simply because a dashboard fails to show a link. Query the raw metric/exemplar first and check backend capabilities.

## 20. Timestamps, Scrape Intervals, and Export Intervals

The Prometheus scrape model typically assigns a timestamp to samples at scrape time unless the target provides timestamps and configuration permits using them. OpenTelemetry data points include a start timestamp and time timestamp per the data model; periodic readers collect on the export interval.

This difference can cause two systems to display slightly shifted timestamps:

- Prometheus scrape interval is how often the server pulls samples from the target.
- OTel metric export interval is how often the SDK collects/exports data points.
- Collector batch timeout is how long data is buffered before forwarding, not the metric collection interval.
- Network delay and backend ingest delay add to the time before data appears on dashboards.

Do not set scrape intervals and export intervals overly short without measuring the cost. For Prometheus scraping, endpoints are hit more frequently; for OTLP push, export calls and payload frequency increase. Choose intervals aligned with SLOs, alert response times, and backend capacity.

## 21. Staleness, Resets, and Restarts

Prometheus marks series as stale when a target or series is no longer scraped as expected. When an application restarts, process counters can reset; Prometheus query functions need to detect resets to calculate rates accurately.

OpenTelemetry cumulative data points include a start time and temporality. Backends can detect resets based on the data point's start timestamp or metadata. When a bridge converts to Prometheus, reset handling depends on the exporter/receiver and how series are generated.

Test these scenarios:

- Restarting a Spring Boot instance.
- Scaling a deployment from one replica to multiple replicas.
- Replacing a pod while keeping the same service identity.
- Restarting the Collector with pending queues/batches.
- Restarting the SDK process and starting a new cumulative stream.

Do not aggregate counters across multiple instances without preserving proper instance identity. If the `instance` label is dropped, counters from replicas may merge into a single series with invalid semantics.

## 22. Resource Identity and Service Discovery

Prometheus service discovery identifies targets and can attach labels such as `job`, `instance`, `namespace`, or `cluster`. OpenTelemetry Resource detection can provide `service.name`, `service.instance.id`, `deployment.environment.name`, and Kubernetes attributes.

Both identity sources should be reconciled:

| Identity | Possible Sources | Verification |
|---|---|---|
| Service | `service.name` or `job` mapping | Replicas of the same service share the same service identity |
| Instance | `service.instance.id` or discovered `instance` | Each replica has a stable identifier for the instance lifetime |
| Environment | `deployment.environment.name` or target label | Never mix dev/staging/production |
| Cluster/namespace | Kubernetes Resource or discovery labels | Values match the actual workload |

Do not let client-declared environment or tenant labels act as a trusted identity source. For multi-tenant data, attach the tenant from authenticated workload identity or gateway policies.

## 23. Queries and Dashboards During Conversion

PromQL commonly relies on metric names and labels. When metrics pass through an OTel exporter/receiver, names and label keys may change due to normalization or Resource mapping.

PromQL request rate query example:

~~~promql
sum by (service_name, route) (
  rate(http_server_requests_total[5m])
)
~~~

Histogram latency query example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name, route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

These queries only work if the exporter/backend in use emits the exact metric names and label keys shown in the examples. Inspect raw exposition or API metadata before updating dashboards. Do not assume `route`, `service_name`, or `_total` are generated identically across Micrometer, OpenTelemetry exporters, and the Collector.

When changing metric schemas, update:

- Dashboard panels.
- Alert rules and recording rules.
- SLO calculations.
- Runbooks and query templates.
- Cardinality/retention budgets.

## 24. Avoiding Duplicate Metric Families During Migration

When enabling both the Micrometer Prometheus registry and the OpenTelemetry metrics exporter simultaneously, the same measurement may appear twice under different names or under the same name with different semantics.

Examples:

- Micrometer produces an HTTP request counter and the Agent also produces an HTTP server request counter.
- A JDBC call is instrumented by both a Micrometer binder and OTel instrumentation.
- The same JVM metric is scraped directly while simultaneously exported via an OTLP bridge.

To avoid duplicates:

1. Inventory existing metric families and the owner of each family.
2. Label which metrics originate from Micrometer, OTel SDK, Java Agent, or Collector receivers.
3. Choose one primary source for each metric's semantics.
4. If parallel execution is needed, use distinct namespaces/names and temporary comparison dashboards.
5. Audit scrape targets and OTLP pipelines so the same endpoint is not ingested twice.
6. After migration completes, decommission the old path per the rollout plan.

Do not deduplicate solely by metric name. Two series with the same name but different label sets may be two valid instances; two series with different names may still represent the same measurement collected twice.

## 25. Securing Endpoints and Metrics Data

The `/actuator/prometheus` endpoint can expose:

- Internal service names, dependencies, and endpoints.
- JVM memory, thread counts, and runtime details.
- Database pool usage and component health.
- Queue, topic, or business route names.
- Labels accidentally containing identifiers or sensitive data.

Restrict endpoints using network policies, authentication, or by exposing them only on an appropriate management interface. For Collector scraping, grant least-privilege read access and enforce TLS when traffic traverses untrusted networks.

Do not put tokens, emails, user IDs, request bodies, or secrets into labels/attributes. High-cardinality labels both raise costs and increase data exposure risk.

## 26. End-to-End Compatibility Testing

Before promoting a mapping to production, use a staging workload with known metric values:

1. Increment a counter a known number of times.
2. Record a histogram with observations spanning multiple bucket boundaries.
3. Update a gauge up and down.
4. Send a request with an active span to verify exemplars if supported.
5. Collect via the chosen Prometheus scrape or OTLP path.
6. Read raw metric names, labels, units, sample values, and timestamps.
7. Restart an application instance to test counter resets and instance identity.
8. Compare numbers at the source and backend after conversion.
9. Verify PromQL dashboards, alerts, and cardinality.
10. Repeat whenever Collector or exporter versions change.

Test results should record the source, exporter/receiver versions, metric mappings, scrape/export intervals, Resource mapping, and queries. Comparing only the final dashboard can hide conversion bugs in the middle of the pipeline.

## 27. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No target in Prometheus | Wrong service discovery or scrape path | Check target status, DNS, port, and metrics path |
| Target up but metric missing | Endpoint does not expose the metric family or filter dropped it | Check raw exposition and registry |
| Metric name changed after migration | Exporter normalization or unit suffix mapping | Check mapping and update queries |
| Counter drops unexpectedly | Delta/cumulative mismatch or unhandled reset | Check temporality, start time, and instance labels |
| Histogram percentiles differ | Bucket boundaries or aggregation scope changed | Compare bucket counts and queries |
| Time series spike | Label cardinality or duplicate instrumentation | Inspect label sets and metric ownership |
| Resource labels missing | Resource-to-label conversion disabled or mapped differently | Check exporter/receiver configuration |
| Two sets of HTTP metrics | Both Micrometer and Agent/SDK instrumenting | Choose a single instrumentation owner |
| Exemplar does not open trace | Exporter/backend drops exemplars or trace expired retention | Check raw exemplars and trace lookup |
| Scrape timeout | Heavy endpoint, overly frequent scrape, or slow network | Measure handler latency and adjust interval |

## 28. Selection and Operations Workflow

1. Identify whether metrics are currently produced by Micrometer, the OpenTelemetry SDK, or the Java Agent.
2. Choose Prometheus scrape, Collector Prometheus receiver, OTLP push, or Prometheus OTLP receiver based on actual capabilities.
3. Define metric type/instrument, temporality, units, and histogram representation.
4. Standardize Resource identity and mapping to Prometheus labels.
5. Set a cardinality budget and strip unique identifiers.
6. Confirm counter resets, histogram buckets, summaries, and exemplars.
7. Test scrape/export intervals, endpoint security, and networking.
8. Update PromQL dashboards, alerts, and SLO queries to the new schema.
9. Run end-to-end tests through the Collector and backend before rollout.
10. Monitor duplicate series, active series, ingest rates, and query behavior after migration.

For **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, Prometheus integration succeeds when metrics preserve accurate semantics along the entire path: instruments create measurements, Micrometer or the OpenTelemetry SDK applies aggregation, scrape/OTLP transports the data, the Collector converts it, and the backend stores valid time series. Understanding the differences between labels and Resource attributes, cumulative and delta temporality, histogram buckets, and exemplars prevents skewed queries, duplicate metrics, and unexpected cardinality spikes.