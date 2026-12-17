# Configuring Internal Telemetry for Metrics, Logs, and Traces

## Goals and Context

Jaeger v2 both ingests and stores application traces and needs to observe its own operations. When a receiver refuses spans, an exporter fails to write to storage, the Query service slows down, or the process becomes overloaded, operators need Jaeger's own telemetry to pinpoint the failing layer. Monitoring only application traces may hide internal conditions inside the collector, query service, or storage exporter.

Jaeger v2 is built on the OpenTelemetry Collector. Consequently, internal telemetry configuration lives under the `service.telemetry` section of the Collector-style configuration. The three signals serve distinct roles:

- **Metrics:** counts of accepted/sent/refused spans, queues, export errors, process resources, and request durations.
- **Logs:** startup/shutdown events, configuration errors, component errors, dropped data, and backend connection errors.
- **Traces:** spans generated when certain Jaeger components handle their own requests; Collector self-tracing remains an experimental feature.

Internal telemetry answers the question "What problem is Jaeger experiencing?". It differs from the business traces, metrics, and logs that applications send to Jaeger. You should also distinguish Jaeger's internal metrics endpoint from the Prometheus exporter endpoint created by the SpanMetrics Connector from application traces.

This lesson belongs to the **Jaeger Monitoring** chapter of module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. The goals are to configure internal metrics, logs, and traces; attach resource attributes to identify instances/environments; export metrics to Prometheus or OTLP; centralize logs; understand the limitations of self-tracing; and diagnose cases where a signal does not appear.

## Distinguishing Internal Telemetry from Application Telemetry

| Data type | Emission source | Examples | Where configured |
|---|---|---|---|
| Internal metrics | Jaeger/Collector process and components | Receiver accepted/refused spans, exporter send failures, process memory | `service.telemetry.metrics` |
| Internal logs | Jaeger/Collector process and components | Startup, shutdown, pipeline errors, storage exporter errors | `service.telemetry.logs` |
| Internal traces | Selected internal Jaeger/Collector requests | Query service handling requests; Collector internal tracing if enabled | `service.telemetry.traces` and Jaeger's self-tracing mechanism |
| Application traces | Applications instrumented with OpenTelemetry | HTTP server spans, database spans, Kafka producer/consumer spans | Receivers and `service.pipelines.traces` |
| Application metrics | Applications or SpanMetrics Connector | Request rate, error rate, duration histograms | `service.pipelines.metrics` or metrics backend |
| Application logs | Applications | Business events, exceptions, audit logs | Separate log pipeline/backend; Jaeger is not a default log storage |

Do not mistakenly place `service.telemetry` inside the traces pipeline. `service.telemetry` configures signals emitted by Jaeger/Collector itself; `service.pipelines` configures telemetry data that Jaeger receives externally and processes.

## Configuring Common Resource Attributes

Internal telemetry automatically attaches several resource attributes such as `service.name`, `service.version`, and `service.instance.id`. You can add attributes to distinguish deployments, environments, or regions:

```yaml
service:
  telemetry:
    resource:
      service.name: jaeger
      deployment.environment.name: production
      service.namespace: observability
      cloud.region: ap-southeast-1
```

These values help Prometheus labels, log attributes, and internal spans identify the exact component. If running multiple Jaeger roles, you can name them clearly by role—for example `jaeger-collector`, `jaeger-query`, or `jaeger-ingester`—as long as they remain consistent with dashboards and alerts.

Do not set Jaeger's `service.name` to the same name as an application service. If internal telemetry carries the name `checkout-service`, dashboards can confuse Jaeger activity with application activity. `service.instance.id` helps distinguish replicas; do not strip this attribute if you need to investigate a specific Pod.

## Configuring Internal Metrics

### Prometheus Pull Endpoint

By default, the OpenTelemetry Collector exposes internal metrics via a Prometheus interface on port `8888`, often bound to loopback `127.0.0.1`. In containers or Kubernetes, Prometheus in another Pod or host cannot scrape Jaeger's loopback address. Configure the reader to bind to an interface accessible by Prometheus:

```yaml
service:
  telemetry:
    resource:
      service.name: jaeger
      deployment.environment.name: production
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 0.0.0.0
                port: 8888
```

`level` controls the granularity of internal metrics:

| Level | Meaning |
|---|---|
| `none` | Do not collect internal metrics. |
| `basic` | Core metrics on Collector operation. |
| `normal` | Default level, adding common operational metrics. |
| `detailed` | Most detailed level, including additional dimensions and views. |

`detailed` is useful when investigating receivers/exporters per component, but it can create more series and higher cardinality. Start with `normal`, and enable `detailed` when deep analysis is needed or when you already know which labels dashboards require.

Some older Collector configurations use `service.telemetry.metrics.address: "0.0.0.0:8888"`. Starting from OpenTelemetry Collector v0.123.0, this `address` field is ignored; newer configs use `metrics.readers` as shown above. Jaeger v2 is packaged with a specific Collector version, so when using older releases, verify against the schema bundled with that release instead of guessing and mixing `address` and `readers`.

### Prometheus Scrape Config

Example Prometheus scrape config for Jaeger's internal metrics endpoint:

```yaml
scrape_configs:
  - job_name: jaeger-internal
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets:
          - jaeger-collector.observability.svc.cluster.local:8888
```

The DNS name must match the actual Service and namespace. Only open port `8888` within the required monitoring network; do not publish this endpoint to the Internet. If using Kubernetes ServiceMonitor/PodMonitor, configure the selector and port name according to your deployed chart/operator.

### Internal Metrics to Monitor

| Metric | Meaning | Signal to investigate |
|---|---|---|
| `otelcol_receiver_accepted_spans` | Number of spans accepted by the receiver | A sudden spike may increase processing/storage pressure. |
| `otelcol_receiver_refused_spans` | Number of spans refused by the receiver | Continuous increases may indicate invalid payloads, capacity limits, or backpressure. |
| `otelcol_exporter_sent_spans` | Number of spans successfully sent by the exporter | Should increase proportionally to processed and written spans. |
| `otelcol_exporter_send_failed_spans` | Number of spans the exporter failed to send | Increases may be caused by storage, network, timeout, or auth issues. |
| `otelcol_exporter_queue_size` | Number of items currently waiting in the exporter queue | Continuous growth indicates the exporter cannot drain fast enough. |
| `otelcol_exporter_queue_capacity` | Queue capacity | A nearly full queue increases the risk of enqueue failures/backpressure. |
| `otelcol_process_uptime` | Process uptime | Unexpected resets may indicate restarts. |
| `otelcol_process_memory_rss` | Process resident memory | Sustained growth may indicate memory pressure or increased workload. |

Metric names, labels, and suffixes depend on the Collector version and Prometheus exporter. For example, counters may have a `_total` suffix if type suffixes are enabled; metrics with units may append `_seconds`. Inspect the actual endpoint before writing PromQL instead of assuming every Jaeger release emits identical names.

Quick inspection example:

```bash
curl -sS http://jaeger-collector:8888/metrics \
  | grep -E 'otelcol_receiver_.*spans|otelcol_exporter_.*spans|otelcol_exporter_queue'
```

Compare receiver accepted/refused against exporter sent/failed over the same time window. Cumulative counters must be analyzed with `rate()` or `increase()`, rather than directly comparing absolute values across restarts.

PromQL examples:

```promql
sum by (receiver) (rate(otelcol_receiver_accepted_spans[5m]))
```

```promql
sum by (exporter) (rate(otelcol_exporter_send_failed_spans[5m]))
```

```promql
sum(otelcol_exporter_queue_size)
/
clamp_min(sum(otelcol_exporter_queue_capacity), 1)
```

The last query computes the queue utilization ratio, assuming the metrics share the same type/unit and are scraped from the corresponding Jaeger instances. With multiple replicas, consider grouping by `service_instance_id` so that one Pod with a full queue is not hidden by other healthy Pods.

### Distinguishing Internal Metrics from the SpanMetrics Connector

Both endpoints may be scraped by Prometheus, yet they serve different purposes:

| Example port | Source | Data |
|---:|---|---|
| `8888` | Jaeger/Collector internal telemetry | Process health, receiver, processor, exporter, queue, and component status. |
| `8889` | Prometheus exporter receiving output from SpanMetrics Connector | RED metrics generated from application spans, such as calls and duration histograms. |

If Jaeger's Monitor lacks RED metrics, scraping `8888` cannot replace `8889`. Conversely, if you want to know whether the Jaeger exporter is failing sends or whether its queue is filling up, you need internal metrics rather than just the SpanMetrics Connector.

## Configuring Internal Logs

### Logging to stderr/stdout

By default, the Collector emits internal logs to `stderr` in console/plain text format. In production, use `info` or `warn` level and JSON encoding so centralized logging systems can parse them:

```yaml
service:
  telemetry:
    logs:
      level: info
      encoding: json
      output_paths: [stderr]
      error_output_paths: [stderr]
      disable_caller: false
      disable_stacktrace: false
```

Commonly used options:

- `level`: `debug`, `info`, `warn`, or `error`; do not keep debug enabled in production unless actively investigating.
- `encoding`: `console` or `json`.
- `output_paths`: where standard logs are written; in containers, prefer stdout/stderr for runtime collection.
- `error_output_paths`: where logger internal errors are written.
- `disable_caller`: disable file/function caller metadata if you want to reduce metadata overhead.
- `disable_stacktrace`: disable automatic stack traces; only change when you understand the investigative impact.
- `sampling`: configure log sampling to limit repetitive log volume in high-throughput systems.

Do not write logs to files on a container's ephemeral filesystem without explicit volumes and log rotation. When Kubernetes manages container logs, stdout/stderr are typically forwarded by the runtime to the node log collector.

### Forwarding Internal Logs via OTLP

If you need to send internal logs to an OpenTelemetry backend instead of only collecting stderr, the Collector supports configuring log processors/exporters inside `service.telemetry.logs`:

```yaml
service:
  telemetry:
    logs:
      processors:
        - batch:
            exporter:
              otlp:
                protocol: http/protobuf
                endpoint: https://otel-gateway.observability:4318
                timeout: 5000
```

This configures internal telemetry logs, not a `logs` pipeline receiving application logs. The endpoint must support OTLP/HTTP protobuf with appropriate TLS/auth. If the backend requires a token or tenant header, use secret/config injection as supported by the Collector version's exporter mechanism; do not commit tokens to YAML.

If you want to simultaneously keep logs on stderr and send them via OTLP, verify the fan-out/output capabilities of the Collector schema in the running version. Do not assume `output_paths` and `processors` automatically create two independent output branches if the schema specifies a single output path. Verify by sending a test event and checking both destinations.

### Log Sampling and Log Levels

`debug` can be helpful when inspecting pipeline details, but it can also significantly increase log volume and expose metadata. Log sampling helps reduce repetition, though it can drop repeated entries needed for accurate counting. Therefore:

- Use `info`/`warn` as the production baseline.
- Enable `debug` for time-bounded investigations.
- Do not enable aggressive sampling for crash logs, misconfigurations, or data write failures.
- Ensure the log backend has appropriate retention and access permissions.
- Redact URLs, credentials, payloads, or sensitive attributes before exporting.

## Configuring Internal Traces

### Collector Internal Tracing

The Collector does not emit internal traces by default. You can enable them via `service.telemetry.traces`, though this is an experimental feature; span names and attributes may change across versions. Example of sending internal traces to an OTLP/HTTP backend:

```yaml
service:
  telemetry:
    traces:
      processors:
        - batch:
            exporter:
              otlp:
                protocol: http/protobuf
                endpoint: https://otel-gateway.observability:4318
                timeout: 5000
```

These internal traces help observe Collector internals according to the version/component's instrumentation capabilities. Do not build production dashboards or alerts that depend on experimental span/attribute names unless you accept the risk of breakage during upgrades.

### Jaeger Self-Tracing

Jaeger can generate traces for certain internal operations, notably requests to the Query service. When self-tracing is enabled and traces are exported to a queryable backend, the `jaeger` service may appear in the Jaeger UI service list. This reflects instrumentation of specific Jaeger components, not that every goroutine, receiver, or storage operation is traced.

You can disable Jaeger self-tracing with an environment variable:

```bash
OTEL_TRACES_SAMPLER=always_off
```

Use this setting only when you want to stop generating self-traces. If you need to investigate Query service latency, ensure the sampler and exporter are properly configured and verify that traces actually reach storage. Do not conclude self-tracing works just because internal metrics or logs are producing data.

### Avoiding Telemetry Loops and Self-Observation Overhead

When exporting internal traces, logs, or metrics to an OpenTelemetry backend, clearly define the destination and transport path:

- Prefer a dedicated monitoring Collector/gateway or an existing telemetry backend.
- Do not configure an exporter to send signals back into the same pipeline in a way that observes its own export requests and creates a loop.
- Use dedicated endpoints, credentials, and network policies for internal telemetry.
- Limit sampling, batching, and timeouts so self-observability does not overload Jaeger.
- Monitor internal telemetry export errors; do not let telemetry send failures mask primary business errors.

If internal traces are stored inside the same Jaeger instance being observed, carefully verify the export path and ensure ingesting internal traces does not trigger an infinite self-tracing chain. In load-sensitive systems, a separate backend helps isolate failures and reduce circular dependencies.

## Reference Combined Configuration

The example below enables internal metrics via Prometheus pull, JSON logs to stderr, and Collector internal traces via OTLP. Keep Jaeger's `receivers`, `processors`, `exporters`, `extensions`, and `service.pipelines` aligned with your actual deployment configuration; this snippet illustrates only the `service.telemetry` section:

```yaml
service:
  telemetry:
    resource:
      service.name: jaeger
      deployment.environment.name: production
      service.namespace: observability
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 0.0.0.0
                port: 8888
    logs:
      level: info
      encoding: json
      output_paths: [stderr]
      error_output_paths: [stderr]
    traces:
      processors:
        - batch:
            exporter:
              otlp:
                protocol: http/protobuf
                endpoint: https://otel-gateway.observability:4318
                timeout: 5000
```

If you do not need Collector internal traces, omit the `traces` section entirely to avoid enabling an unnecessary experimental feature. If you only need internal metrics and logs, a simpler configuration reduces operational overhead.

### Pushing Internal Metrics via OTLP Instead of Prometheus Pull

An alternative is pushing metrics periodically via OTLP:

```yaml
service:
  telemetry:
    metrics:
      readers:
        - periodic:
            exporter:
              otlp:
                protocol: http/protobuf
                endpoint: https://otel-gateway.observability:4318
                timeout: 5000
```

Choose pull when Prometheus manages scrape targets and you need direct endpoint inspection. Choose periodic OTLP when the organization already has a centralized telemetry gateway or the environment is inconvenient for inbound scraping. Ensure endpoints, TLS, authentication, timeouts, and retries fit the topology.

## Kubernetes Deployment

### Controlled Exposure of the Internal Metrics Port

If Prometheus scrapes via Pod IP or Service, the container must bind to `0.0.0.0:8888`. You can declare an internal container port and Service port:

```yaml
ports:
  - name: internal-metrics
    containerPort: 8888
    protocol: TCP
```

Creating a separate Service is optional if Prometheus uses PodMonitor/ServiceMonitor differently. If you create a Service, restrict traffic to the monitoring namespace/identity using NetworkPolicy. Do not expose internal metrics via a public Ingress.

### Logs in Containers

Keep logs on stdout/stderr so the Kubernetes runtime and node log agent can collect them. Avoid mounting volumes solely for writing logs if the platform already has a log pipeline. Configure log levels, JSON encoding, and retention in the centralized logging system; do not leave debug enabled long-term unnecessarily.

### Internal Traces

If exporting internal traces via OTLP, use the internal DNS endpoint of the Collector/gateway, TLS, and a dedicated Secret. Do not embed tokens into ConfigMaps. Use NetworkPolicy to allow Jaeger to connect only to the required telemetry gateway.

## Diagnosing Missing Signals

### Internal Metrics Are Missing

1. Check that `service.telemetry.metrics.level` is not `none`.
2. Confirm a Prometheus pull reader or periodic OTLP reader is configured.
3. For pull, verify the endpoint binds `0.0.0.0:8888` if scraped from outside the Pod.
4. Query `/metrics` directly with `curl` from an authorized network.
5. Check Prometheus target health, DNS, NetworkPolicy, and port mapping.
6. Confirm metric names/suffixes match the Collector version.
7. Check cardinality/label filters if metrics appear on the endpoint but are missing from dashboards.

### Internal Logs Are Missing

1. Inspect process logs via `kubectl logs` or the runtime log collector.
2. Confirm `output_paths` and `error_output_paths` point to valid stdout/stderr targets.
3. Check log level; `error` drops `info` and `warn` messages.
4. If using JSON, confirm the log backend parses JSON properly.
5. If exporting via OTLP, check the endpoint, TLS, auth, and log processor exporter errors.
6. Check whether a sampling policy is dropping repeated logs.

### Internal Traces Are Missing

1. Clarify whether you are looking for Collector internal traces or Jaeger Query self-tracing.
2. For Collector internal traces, verify `service.telemetry.traces` is configured; remember this is experimental.
3. Check the OTLP exporter endpoint and network/TLS/auth.
4. Confirm the sampler is not disabling traces; check `OTEL_TRACES_SAMPLER` if using Jaeger self-tracing.
5. Verify the destination backend receives traces and retention is keeping the data.
6. Open the trace backend and search for the corresponding service/instance; do not rely solely on the service dropdown.

### Metrics Exist, but Do Not Reflect Trace Write Failures

Check `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans`, and `otelcol_exporter_send_failed_spans`. If accepted increases while sent does not increase accordingly, check the exporter queue, storage connectivity, backend 429/5xx responses, and retries. If accepted does not increase, check the OTLP receiver, endpoint, authentication, and sending applications.

## Recommended Alerts and Dashboards

| Group | Signals | Operational question |
|---|---|---|
| Process | Uptime, CPU, memory, goroutines if available | Is Jaeger restarting abnormally or running out of resources? |
| Receiver | Accepted/refused spans | Is it receiving data and refusing any spans? |
| Processor | Incoming/outgoing/dropped items | Is there processor dropping or saturation? |
| Exporter | Sent/failed spans, queue size/capacity | Is storage receiving data and is the exporter backlogged? |
| Query | Request count, latency, errors | Are UI/API queries succeeding? |
| Logs | Error rate, panics/crashes, config failures | Are there startup, pipeline, or backend errors? |
| Internal traces | Query request duration and error paths if instrumented | Where is the Query service slow? |

Alerts should use time windows and thresholds grounded in a baseline. For example, alert when exporter send failures rise continuously, queue utilization stays near full for several minutes, receiver refused spans remain non-zero over time, or query error rate exceeds the SLO. Do not alert simply because a cumulative counter is non-zero from days ago.

## Security and Cardinality

Internal telemetry can expose hostnames, storage endpoints, service topology, backend errors, and deployment metadata. Therefore:

- Restrict port `8888` to the monitoring network.
- Do not expose health/metrics endpoints publicly.
- Use TLS and authentication when pushing telemetry over untrusted networks.
- Do not attach trace IDs, request IDs, user IDs, or dynamic URLs as metric labels.
- Do not log tokens, passwords, or sensitive payloads.
- Use low-cardinality resource attributes such as environment, region, namespace, and service instance.
- Enforce RBAC/retention on the metrics/logs/traces systems receiving internal telemetry.

## Implementation Checklist

- [ ] `service.telemetry.resource` accurately identifies `service.name`, version, instance, and environment.
- [ ] Internal metrics have an appropriate reader; the Prometheus endpoint binds to the right interface/port.
- [ ] Prometheus scrapes port `8888`, without confusing it with the SpanMetrics exporter port `8889`.
- [ ] Metric level is selected based on diagnostic needs and cardinality.
- [ ] Logs use an appropriate level, JSON if centralized parsing is required, and valid output paths.
- [ ] Container runtime collects stdout/stderr and applies retention.
- [ ] Collector internal traces are enabled only when needed, since this feature is experimental.
- [ ] Jaeger Query self-tracing is distinguished from Collector internal tracing.
- [ ] The OTLP exporter endpoint uses TLS/auth and does not create a telemetry loop.
- [ ] Queue, receiver, exporter, and query errors have dashboards/alerts.
- [ ] No high-cardinality identifiers or sensitive data appear in labels/logs.
- [ ] Each signal has been verified end-to-end from Jaeger to its telemetry backend.

## Key Takeaways

Jaeger v2 uses `service.telemetry` to configure telemetry for Jaeger/Collector itself. Internal metrics are exposed via Prometheus on port `8888` by default, and logs go to `stderr` by default; log level and JSON encoding can be configured. Collector internal traces are not enabled by default and remain an experimental feature. Jaeger also has self-tracing for certain operations such as Query service requests; it can be disabled with `OTEL_TRACES_SAMPLER=always_off`.

Distinguish internal metrics on `8888` from the SpanMetrics Connector exporter on `8889`, internal logs from business logs, and internal traces from application traces. Attach clear resource attributes, restrict endpoints to the monitoring network, avoid high cardinality, and never export telemetry in a way that creates a loop. When data is missing, check configuration, endpoints, scraping/exporting, samplers, TLS/auth, and the destination backend independently for each signal.

## References

- [Jaeger v2.23 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): metrics, logs, and traces emitted by Jaeger about itself, plus Prometheus scrape examples.
- [Jaeger v2.23 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/): distinguishing the internal metrics endpoint from the SpanMetrics Connector endpoint.
- [OpenTelemetry Collector – Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): configuring internal metrics, logs, traces, resource attributes, and metric levels.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): structure of `service`, `service.telemetry`, and pipelines.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queues, retries, and monitoring exporter health.
