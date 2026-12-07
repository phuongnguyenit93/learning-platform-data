# Connecting Data from Prometheus or filelog Receivers

The OpenTelemetry Collector can ingest metrics by scraping Prometheus endpoints or ingest logs by reading files on a host or container. These two receivers produce two different types of telemetry: the `prometheus` receiver feeds metric data into a metrics pipeline, while the `filelog` receiver feeds log records into a logs pipeline. For data to reach a backend, each receiver must be referenced in the matching signal pipeline, pass through required processors, and connect to an exporter.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications can expose metrics via Spring Boot Actuator/Micrometer or an OpenTelemetry Prometheus endpoint while writing structured logs to files. This lesson walks through configuring Prometheus scraping, reading files with `filelog`, wiring each receiver into a pipeline, handling service discovery, parsing, checkpointing, Resource metadata, and verifying the data path.

## 1. Two receivers, two data types

| Receiver | Ingestion method | Output signal | Pipeline to wire |
|---|---|---|---|
| `prometheus` | Collector actively scrapes HTTP metrics endpoints on a schedule | Metrics | `service.pipelines.metrics` |
| `filelog` | Collector tails files and parses each line/event | Logs | `service.pipelines.logs` |

The `prometheus` receiver does not turn metrics into traces or logs. The `filelog` receiver does not automatically generate metrics from log contents. If you need to derive metrics from logs or spans, use a processor/connector designed for that purpose and data semantics.

```mermaid
flowchart TD
    A[Spring Boot / Micrometer metrics endpoint] --> B[Prometheus receiver]
    B --> C[Metrics pipeline]
    C --> D[Metrics processors]
    D --> E[OTLP exporter]
    E --> F[Metrics backend]

    G[Application JSON log file] --> H[filelog receiver]
    H --> I[Logs pipeline]
    I --> J[Logs processors]
    J --> K[OTLP exporter]
    K --> L[Logs backend]
```

Both receivers can run inside the same Collector process and use the same exporter type, but each receiver requires its own signal-appropriate pipeline. A pipeline does not appear automatically simply because a receiver is declared.

## 2. Preparing a metrics endpoint for the Prometheus receiver

The Prometheus receiver operates on a pull model: the Collector calls the target's HTTP endpoint every `scrape_interval`, reads the Prometheus exposition format, and converts samples into OpenTelemetry metrics.

A Spring Boot application typically exposes a metrics endpoint in one of two ways:

- Spring Boot Actuator with Micrometer Prometheus registry, e.g., `/actuator/prometheus`.
- OpenTelemetry Java Prometheus exporter, e.g., `/metrics`.

These two endpoints can come from two different metrics pipelines. Do not assume `/actuator/prometheus` automatically contains every metric created by the OpenTelemetry SDK; verify the bridge/registry configured in the application.

Before configuring scraping, verify:

1. The endpoint returns Prometheus exposition format when called from the Collector's network.
2. Port and path are exact, such as `9464/metrics` or `8080/actuator/prometheus`.
3. The endpoint does not require authentication that the Collector is not configured to provide, or proper authentication is configured.
4. The target has a stable DNS name and is reachable from the Collector over the network.
5. The metrics endpoint is not exposed more broadly than operationally required.

## 3. Configuring the Prometheus receiver with static targets

For a small set of stable targets, you can declare `static_configs`:

```yaml
receivers:
  prometheus/app:
    config:
      global:
        scrape_interval: 15s
        scrape_timeout: 10s
      scrape_configs:
        - job_name: checkout-api
          metrics_path: /actuator/prometheus
          static_configs:
            - targets:
                - checkout-api:8080
```

In this example:

- `prometheus/app` is the receiver component ID.
- `job_name` identifies the scrape group in the Prometheus config.
- `metrics_path` is the endpoint path on the target.
- `targets` lists hostnames/ports reachable from the Collector.
- `scrape_interval` controls how frequently the Collector scrapes metrics.
- `scrape_timeout` limits the duration of a single scrape and must be less than or equal to the interval.

If using the OpenTelemetry Prometheus endpoint instead of Actuator, change the target to the actual port/path, e.g., `checkout-api:9464` and `/metrics`.

### 3.1. Wiring the receiver into the metrics pipeline

Declaring the receiver alone is not enough. Add the component ID to `receivers` of the metrics pipeline:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [prometheus/app]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

The data flow is: the Prometheus receiver scrapes the target, metrics pass through `memory_limiter` and `batch`, and the exporter sends OTLP to the backend. The exporter must support metrics, and endpoint/protocol/TLS must match the receiving system.

## 4. Service discovery instead of static target lists

When instance counts change frequently, `static_configs` lists quickly go stale. The Prometheus receiver supports Prometheus service discovery configurations depending on the component and Collector version.

In Kubernetes, `kubernetes_sd_configs` can discover pods/services by namespace and labels. Skeleton example:

```yaml
receivers:
  prometheus/kubernetes:
    config:
      scrape_configs:
        - job_name: spring-boot-pods
          kubernetes_sd_configs:
            - role: pod
              namespaces:
                names: [commerce]
          relabel_configs:
            - source_labels: [__meta_kubernetes_pod_label_app]
              action: keep
              regex: checkout-api
            - source_labels: [__meta_kubernetes_pod_ip]
              target_label: __address__
              replacement: $1:8080
            - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
              target_label: __metrics_path__
              action: replace
```

This is an illustrative example; complete relabeling according to your workload's actual labels and annotations. If a pod annotation is missing, `__metrics_path__` may need an explicit default. Verify the Collector has permission to read the Kubernetes API and RBAC for the corresponding pods/endpoints/services. Do not copy discovery configurations from another cluster without checking metadata labels, ports, and policies.

Service discovery finds new targets and removes disappeared ones. It does not guarantee an endpoint scrapes successfully; you must still verify target health, DNS/network, ports, and authentication.

## 5. Mind Resource and labels when scraping metrics

Prometheus samples carry labels such as `job`, `instance`, and application labels. When the receiver converts them to OpenTelemetry metrics, target information may be represented in Resource or datapoint attributes depending on the receiver/version and configuration. Inspect actual data at the Collector/backend before writing queries tied to a specific mapping.

Do not inject a static `service.name` into a scrape pipeline covering multiple distinct services. If a pipeline scrapes only one service, a Resource processor can add shared environment/namespace metadata. If scraping multiple services, preserve identity per target/job or use conditional metadata mapping rather than stamping every metric with the same service.

Cardinality depends on series counts and label combinations. Avoid labels with nearly unique values like user ID, request ID, session ID, or raw URLs. For HTTP servers, prefer route templates like `/orders/{id}` over paths with actual IDs.

## 6. Configuring the filelog receiver

The `filelog` receiver reads files matching include patterns, tails new content, and creates log records. This component is typically included in Collector Contrib or custom distributions; confirm your running binary supports `filelog`.

Example reading a JSON file with one event per line:

```yaml
receivers:
  filelog/app:
    include:
      - /var/log/checkout/checkout.json
    start_at: end
    include_file_path: true
    operators:
      - type: json_parser
        parse_from: body
        timestamp:
          parse_from: attributes.timestamp
          layout: '%Y-%m-%dT%H:%M:%S.%L%z'
        severity:
          parse_from: attributes.level
      - type: move
        from: attributes.message
        to: body
```

Assume each JSON line contains `timestamp`, `level`, and `message`, for example:

```json
{"timestamp":"2026-12-05T10:15:30.123+0700","level":"INFO","message":"Order accepted","order.status":"accepted"}
```

`json_parser` parses the JSON content into attributes. `timestamp` and `severity` map the corresponding fields onto the LogRecord; `move` moves message into body. Adjust the timestamp layout to match your actual file format. If the application writes plain text instead of JSON, use an appropriate parser like `regex_parser` or keep body as-is if field extraction is unnecessary.

### 6.1. start_at: read from beginning or tail new lines

`start_at` determines where the receiver starts when no saved offset exists:

- `beginning`: reads from the start of the file, suitable when historical content must be ingested.
- `end`: starts at the end of the file, suitable when only new logs after the receiver starts tailing should be collected.

Once a checkpoint exists, the receiver can resume from the saved offset rather than reapplying the initial start position. If storage is deleted or non-persistent, the receiver may re-read old data or skip data depending on `start_at` and file state. Choose based on historical ingestion needs and test across restarts.

### 6.2. Include patterns and file access permissions

`include` specifies file paths/globs to read. `exclude` can omit out-of-scope files. The Collector process needs read permission on files and traverse permission on parent directories.

With containers, application files must be mounted into a filesystem visible to the Collector. If the app and Collector run in separate containers, the app's file paths do not automatically exist inside the Collector container; you need a shared volume, an appropriate sidecar/agent, or stdout collection via another receiver.

Do not mount the entire application filesystem if only a single log directory is needed. Restrict volumes and include patterns to minimize the risk of accidentally ingesting secrets, out-of-scope audit files, or logs from other workloads.

## 7. Checkpointing and file rotation

`filelog` needs to track offsets to know how far it has read. A storage extension can persist this state across restarts when the receiver supports that storage configuration.

Example:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/filelog-state

receivers:
  filelog/app:
    include:
      - /var/log/checkout/*.json
    start_at: end
    storage: file_storage

service:
  extensions: [file_storage]
```

In a complete configuration, `filelog/app` must also be referenced in a logs pipeline. The directory must be writable and reside on a persistent volume if offsets must survive Collector container/pod replacements.

When the application rotates files, the receiver must recognize renamed old files and newly created files. Verify:

- Whether globs match both current and rotated files.
- Whether rotation uses rename/create or copy-truncate.
- Whether two receivers or two Collectors are reading the same file.
- Whether checkpoints are stored persistently.
- Whether `include` and `exclude` overlap.

Improperly configured file rotation can cause duplicate reads, missed lines, or duplicate log records. Test restarts and rotation in staging before rolling out to production.

## 8. Multiline logs and stack traces

Java exception stack traces typically span multiple lines. If each line is read as an independent log record, the backend may receive one record for the exception line and separate records for each stack frame line.

For applications whose logging format can be changed, prefer single-line structured JSON events containing the stack trace inside one field. If plain-text multiline logs must be read, configure a `recombine` operator or appropriate multiline parser to merge subsequent lines into events starting with a new timestamp/severity.

Do not apply a single global multiline rule across all files if applications use different formats. A faulty event-start regex can merge multiple independent logs into one giant record or split stack traces into fragments.

## 9. Wiring filelog into the logs pipeline

Create a dedicated logs pipeline and reference the exact component ID:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp/logs-backend:
    endpoint: logs-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    logs:
      receivers: [filelog/app]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs-backend]
```

`filelog/app` must match the ID declared at the top level. If the receiver is declared as `filelog/checkout`, the pipeline must reference `filelog/checkout`, not `filelog/app`.

To enrich logs with Resource metadata, place a resource processor before batch:

```yaml
processors:
  resource/log-source:
    attributes:
      - key: service.name
        value: checkout-api
        action: upsert
      - key: deployment.environment.name
        value: production
        action: upsert
```

Only use a static `service.name` when the receiver/file genuinely contains logs for a single service. If a file contains multiple services, parse identity from each event or split files/receivers by source rather than stamping everything with the same service name.

## 10. Combining Prometheus and filelog in the same Collector

A single Collector process can run both metrics and logs pipelines. Combined example:

```yaml
receivers:
  prometheus/app:
    config:
      scrape_configs:
        - job_name: checkout-api
          scrape_interval: 15s
          metrics_path: /actuator/prometheus
          static_configs:
            - targets: ["checkout-api:8080"]

  filelog/app:
    include:
      - /var/log/checkout/checkout.json
    start_at: end
    include_file_path: true
    operators:
      - type: json_parser
        parse_from: body
        timestamp:
          parse_from: attributes.timestamp
          layout: '%Y-%m-%dT%H:%M:%S.%L%z'
        severity:
          parse_from: attributes.level
      - type: move
        from: attributes.message
        to: body

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [prometheus/app]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]

    logs:
      receivers: [filelog/app]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

In this configuration:

1. The Prometheus receiver scrapes `/actuator/prometheus` and sends samples into the metrics pipeline.
2. The filelog receiver reads the JSON log file, parses timestamp/severity/body, and sends LogRecords into the logs pipeline.
3. Each signal passes through its own processors.
4. Both pipelines share the OTLP exporter, while the backend still receives two separate signal types.

This is an illustrative configuration. Add `file_storage` for persistent checkpoints, configure real TLS/authentication for the backend, and verify shared volumes, RBAC if using Kubernetes service discovery, and component availability in your Collector distribution.

## 11. Distinguishing Prometheus scraping from receiving OTLP metrics

There are two common ways to bring metrics into the Collector:

| Method | Receiver | Data direction | Use case |
|---|---|---|---|
| App pushes OTLP | `otlp` | App actively sends to Collector | Java SDK/agent OTLP export |
| Collector scrapes endpoint | `prometheus` | Collector actively polls endpoint | Micrometer/Actuator or Prometheus exposition |

Do not configure the same metric source for both OTLP push and Prometheus scrape unless you intend for the backend to receive duplicate series. If both pipelines coexist, define which metrics belong to each source and check metric names/labels/Resource at the backend.

Similarly, logs can arrive via an OTLP appender or the `filelog` receiver. If the same event is sent via both paths, the backend may receive two records. Choose one owning source per log stream or cleanly separate non-overlapping event sets.

## 12. Security when scraping and reading files

Both the Prometheus receiver and the filelog receiver need access to data sources:

- Restrict network access to metrics endpoints; never expose Actuator/Prometheus endpoints to the public Internet.
- If targets require TLS or authentication, configure client credentials matching the scrape target.
- With Kubernetes discovery, grant least-privilege RBAC to the Collector's ServiceAccount.
- Mount only required log directories with minimal read permissions.
- Do not ingest files containing secrets, tokens, credentials, or sensitive payloads without filtering/redaction policies.
- Control labels, log attributes, and cardinality to avoid exposing identifying data or inflating costs.

A Collector with file-read permissions can generally read any file accessible to its container user. Therefore, volume permissions and filesystem permissions must be designed alongside include patterns.

## 13. Troubleshooting the Prometheus receiver

| Symptom | Possible cause | Resolution |
|---|---|---|
| Target DOWN | Wrong DNS, port, path, or network policy | Test from the Collector's network and check target status |
| HTTP 404 | Wrong `metrics_path` | Check `/metrics` or `/actuator/prometheus` |
| HTTP 401/403 | Endpoint requires auth | Configure matching credentials/TLS |
| Scrape timeout | Slow target or timeout too short | Check target latency and scrape timeout |
| Metrics do not reach backend | Receiver not wired into metrics pipeline or exporter error | Check `service.pipelines.metrics` and exporter logs |
| Duplicate metrics | Same source both scraped and pushed via OTLP | Assign one primary pipeline per metric source |
| Unexpected labels/Resource | Prometheus-to-OTel mapping differs from assumption | Inspect metric data after receiver and adjust relabeling |

## 14. Troubleshooting the filelog receiver

| Symptom | Possible cause | Resolution |
|---|---|---|
| No log records | Wrong include path, unmounted file, or missing read permissions | Check paths from inside Collector container and permissions |
| Only receives new logs | `start_at: end` with no prior checkpoint | Use `beginning` if historical ingestion is needed |
| Old logs re-read after restart | Non-persistent checkpoint or deleted storage | Configure `file_storage` and persistent volume |
| Incorrect timestamp | Layout does not match timestamp string | Fix parser timestamp layout to match actual format |
| Severity not recognized | Level field unmapped or different field name | Check JSON schema and severity parser |
| Empty body | Missing move on message field or wrong parse mapping | Check operator order and source field |
| Stack traces split across records | Missing multiline/recombine parsing | Use single-line JSON or configure recombine |
| Duplicate logs after rotation | Overlapping globs, multiple receivers, or copy-truncate | Review rotation, include patterns, and checkpoints |
| Backend receives no logs | `filelog` not wired into logs pipeline | Check `service.pipelines.logs` and exporter |

## 15. End-to-end verification workflow

1. Confirm the Collector distribution includes `prometheus` and `filelog` receivers.
2. Verify reachability of the target metrics endpoint from the Collector's network.
3. Verify the log file exists in the Collector's filesystem and the process has read permission.
4. Validate configuration using the exact Collector binary/version.
5. Confirm `prometheus/app` is listed in `service.pipelines.metrics.receivers`.
6. Confirm `filelog/app` is listed in `service.pipelines.logs.receivers`.
7. Confirm processors and exporter IDs are declared and referenced accurately.
8. Emit a test metric and write a non-sensitive log marker.
9. Verify the backend receives the metric in the metrics signal and the log in the logs signal.
10. Restart the Collector and rotate files in staging to verify checkpointing/rotation causes neither data loss nor duplicates.
11. Monitor scrape failures, receiver errors, log parse errors, exporter failures, and queues.

## 16. Key takeaways

- The Prometheus receiver scrapes endpoints and feeds metrics into the metrics pipeline; the filelog receiver reads files and feeds log records into the logs pipeline.
- Receivers must be referenced in the matching signal pipeline via `service.pipelines`.
- Prometheus scrape intervals, target discovery, metrics paths, and network reachability determine scraping success.
- Filelog requires proper include paths, permissions, parser operators, `start_at`, and checkpoints.
- Application files do not appear automatically inside the Collector container; use a shared volume or an appropriate collection topology.
- Checkpointing and file rotation must be tested to avoid re-reading or dropping logs.
- Prometheus scraping and OTLP push can produce duplicate metrics if collecting from the same source.
- An OTLP appender and filelog can produce duplicate logs if reading the same events.
- One Collector can run separate metrics and logs pipelines sharing an exporter while preserving signal types.
- Verify actual data at the backend after validating configuration; a running Collector process does not mean receivers/pipelines are functioning properly.
