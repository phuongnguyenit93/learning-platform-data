# Using the debug exporter to Inspect Data Right at the Pipeline

When a Java/Spring Boot application sends telemetry to the OpenTelemetry Collector, data may pass through a receiver and multiple processors before reaching an exporter. If the backend does not display the expected trace, metric, or log, you need to know what the Collector actually received and how the data changed before export. The `debug` exporter prints telemetry contents to the Collector process logs at the end of the pipeline.

The `debug` exporter is especially useful in development, staging, and time-bounded incident investigations. It lets you inspect Resource attributes, instrumentation scope, spans, metric data points, and log records after configured processors. However, `debug` exporter output does not prove the backend received the data; it only proves the pipeline delivered the data to that exporter. Combine it with internal logs, exporter status, and backend queries to pinpoint the exact failure point.

## 1. Where Does the `debug` exporter Sit in the Pipeline?

A Collector pipeline has three main component types: receivers ingest data, processors process data in the declared order, and exporters send data out. `debug` is an exporter, so it is declared under top-level `exporters` and referenced in `service.pipelines.<signal>.exporters`.

```mermaid
flowchart LR
    A[Java Agent / SDK] --> B[OTLP receiver]
    B --> C[Processors]
    C --> D{Exporter fan-out}
    D --> E[debug exporter]
    D --> F[OTLP backend exporter]
    E --> G[Collector stdout / container logs]
    F --> H[Telemetry backend]
```

When a pipeline references both `debug` and a backend exporter, the same data after the processor chain is forwarded to both branches. Debug output shows the content at the export point; the backend exporter remains responsible for sending data to storage.

This placement matters: the `debug` exporter observes data after the processors preceding it. If `filter` dropped a span or the `attributes` processor deleted an attribute, the debug output will not contain that data either. `debug` is not a receiver or processor that can be inserted between two processors in the same pipeline.

## 2. Minimal Configuration

The following example receives OTLP over gRPC, batches data, and prints traces to Collector logs:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 1s
    send_batch_size: 256

exporters:
  debug/inspect:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug/inspect]
```

`debug/inspect` is the component ID of a debug exporter instance. The `debug` part specifies the exporter type, while `inspect` is the instance name to distinguish multiple configurations. `verbosity: detailed` requests detailed data output; when you only need to confirm the pipeline receives telemetry, you can choose a less verbose level.

This example uses the current `debug` exporter. Older Collector releases may show `logging` exporter configurations; follow the documentation for the binary you are running and prefer the `debug` exporter on current versions. Do not assume a component is present in every Collector distribution.

## 3. Sending Data to Both debug and the Backend

In practice, you often want to observe payloads while keeping the export path to the backend intact. Add the debug exporter to the same pipeline exporter list:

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
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  debug/inspect:
    verbosity: detailed
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, debug/inspect]
```

`insecure: true` is only for controlled test environments. Production requires proper TLS and authentication. If the backend is operating, the debug exporter adds an observation branch; it does not replace `otlp/backend`.

An exporter ID can only be referenced in signals supported by that component. The debug exporter supports traces, metrics, and logs in distributions that include it. When configuring multi-signal pipelines, verify the component exists in your binary and validate the configuration before rollout.

## 4. Enable debug Only for the Signal Under Investigation

You do not need to print all three signals. If you are investigating a trace missing spans, add the debug exporter only to the traces pipeline. If a metric histogram has wrong buckets, add it to the metrics pipeline. If a log record is missing trace context, add it to the logs pipeline.

Illustrative configuration across all three signals:

```yaml
exporters:
  debug/inspect:
    verbosity: normal

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces_backend, debug/inspect]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics_backend, debug/inspect]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs_backend, debug/inspect]
```

This illustrates only the `exporters` and `service.pipelines` sections; the corresponding receivers, processors, and backend exporters must be fully declared in the deployment config. When investigating traces only, do not add the debug exporter to metrics and logs, as that can produce unnecessarily large log volumes.

## 5. Choosing the Verbosity Level

The debug exporter supports verbosity levels to balance detail against generated log volume. Exact schema and defaults should be verified against your Collector version; commonly used levels include:

| Level | Purpose | When to Use |
|---|---|---|
| `basic` | Confirms data flow and basic summary info | Quick check that the pipeline receives data |
| `normal` | Displays useful information to read telemetry structure | Routine investigation in staging |
| `detailed` | Prints more fields and attributes | Short-term investigation when specific contents must be inspected |

Start with a low detail level, then increase when needed. `detailed` can print log bodies, span attributes, exception details, and other fields containing sensitive data. Do not enable high verbosity on high-traffic production pipelines without controlling data exposure and log volume.

## 6. Reading Traces Output

For traces, debug output lets you inspect trace components and individual spans. Fields typically checked:

- Resource attributes such as `service.name`, `service.version`, `deployment.environment.name`.
- Instrumentation scope name/version.
- Trace ID and Span ID.
- Parent Span ID to verify parent/child relationships.
- Span name, kind, start/end time, and status.
- Span attributes, events, and links.

The shortened output below illustrates the structure only; actual formatting varies by version:

```text
ResourceSpans
  Resource attributes:
    service.name = "order-service"
    service.version = "1.4.2"
  ScopeSpans
    Span
      Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
      Span ID: 00f067aa0ba902b7
      Parent Span ID: 00f067aa0ba902b6
      Name: POST /orders/{orderId}
      Kind: Server
      Status: Error
      Attributes:
        http.request.method = "POST"
        http.route = "/orders/{orderId}"
```

When a trace is broken, compare Trace IDs across spans. If a downstream span has a different Trace ID, check context propagation across HTTP client/server, messaging, or async boundaries. If a span lacks an expected Parent Span ID, determine whether it is a legitimate root span or whether context was lost.

If a span does not appear in debug output, check whether the Java agent instruments that library, whether the sampler keeps the span, whether the OTLP exporter sends to the right receiver, and whether a processor filters the span before the exporter.

## 7. Reading Metrics Output

For metrics, inspect:

- Resource and instrumentation scope.
- Metric name, description, and unit.
- Metric type: Sum, Gauge, Histogram, or ExponentialHistogram.
- Temporality and monotonicity for Sum.
- Data point attributes.
- Timestamp, start timestamp, and value.
- For Histogram: count, sum, explicit bounds, and bucket counts.

Conceptual output example:

```text
ResourceMetrics
  Resource attributes:
    service.name = "order-service"
  ScopeMetrics
    Metric
      Name: http.server.request.duration
      Unit: s
      Type: Histogram
      DataPoint
        Attributes:
          http.request.method = "POST"
          http.route = "/orders/{orderId}"
          http.response.status_code = 200
        Count: 120
        Sum: 8.4
        Explicit bounds: [0.1, 0.3, 0.5, 1.0]
        Bucket counts: [35, 50, 20, 10, 5]
```

Numbers are illustrative only. When inspecting a histogram, the number of `bucket_counts` elements must equal the number of boundaries plus one; the sum of bucket counts must equal `Count`. Check unit and temporality before concluding a metric is wrong. If a metric carries attributes like request ID or user ID, fix instrumentation/cardinality rather than relying only on debug output.

## 8. Reading Logs Output

For logs, debug output confirms that log records reached the Collector and lets you inspect Resource, scope, severity, body, and trace context.

Fields to observe:

- Timestamp and observed timestamp.
- Severity number/text.
- Body and log attributes.
- Resource attributes such as `service.name`.
- Trace ID and Span ID if the log was emitted in a span's context.
- Event name if provided by instrumentation.

Conceptual example:

```text
ResourceLogs
  Resource attributes:
    service.name = "order-service"
  ScopeLogs
    LogRecord
      SeverityText: ERROR
      Body: "Payment authorization failed"
      Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
      Span ID: 00f067aa0ba902b7
      Attributes:
        error.type = "payment_declined"
```

If a log has a body but empty Trace ID/Span ID, check the logging bridge, MDC integration, and whether the log is emitted while a span is active. If logs reach the Collector but not the backend, check the logs pipeline and the dedicated logs exporter.

## 9. Debug exporter vs. Collector Internal Logs

These two outputs are often confused:

| Component | What Is Recorded | How to Use |
|---|---|---|
| `debug` exporter | Telemetry content routed by the pipeline to the exporter | Inspect spans, metric points, and log records after processors |
| Collector internal logs | Collector operational events such as startup, config, retry, exporter errors | Troubleshoot components, connectivity, and operations |
| Collector internal metrics | Metrics on receivers, processors, exporters, queues, and runtime | Monitor Collector health and throughput |

`service.telemetry.logs.level: debug` adjusts the verbosity of Collector internal logs; it does not automatically print trace/metric/log payloads. To inspect payloads, add the `debug` exporter. To see whether the Collector is retrying or the exporter is failing, inspect internal logs and metrics.

Example internal log level configuration (schema may vary by version):

```yaml
service:
  telemetry:
    logs:
      level: info
```

Only raise the internal log level when needed and for a short duration. Overly verbose internal logs can also increase log volume and obscure important errors.

## 10. Observing Output in Kubernetes

If the Collector runs in Kubernetes, the debug exporter writes to `stdout`/`stderr` of the Collector process depending on logger/runtime. Use `kubectl logs` to view Pod logs:

```bash
kubectl get pods -n observability
kubectl logs -n observability <collector-pod-name> --since=5m
```

If the Pod has multiple containers, specify the container:

```bash
kubectl logs -n observability <collector-pod-name> -c collector --since=5m
```

When running the Collector as a multi-replica Deployment, identify which Pod receives the traffic before reading logs. Different Pods may print different subsets of telemetry. Do not read only one replica and conclude the whole group is not receiving data.

If you need logs from a restarted Pod:

```bash
kubectl logs -n observability <collector-pod-name> -c collector --previous
```

`--previous` only contains logs from the previous container instance if Kubernetes still retains them. Log retention depends on the node/container runtime and the cluster's log collection system.

## 11. Stage-by-Stage Investigation Workflow

When telemetry does not appear in the backend, follow the data path instead of looking at only one log:

1. **Application:** confirm the Java Agent/SDK creates telemetry and the exporter sends to the right endpoint/protocol.
2. **Receiver:** verify the OTLP receiver has the right signal and port enabled.
3. **Debug exporter:** add `debug` to the signal pipeline to confirm data reaches the end of the processor chain.
4. **Processors:** check whether filter, sampling, transform, attributes, or batch drop or modify data.
5. **Backend exporter:** inspect internal logs, retries, queue, and export failures.
6. **Backend:** query by service, trace ID, metric name, or log marker to confirm ingest/index.

If the debug exporter prints spans but the backend has no trace, the error may be in the backend exporter, network, authentication, queue, or ingest. If the debug exporter prints no data, inspect from the application through the receiver and processor chain. The debug exporter helps narrow down the fault zone, but it does not automatically diagnose every stage.

## 12. Using the debug exporter to Verify Processors

Because the exporter sits at the end of the pipeline, its output reflects the data after all declared processors. For example:

```yaml
processors:
  attributes/redact:
    actions:
      - key: user.email
        action: delete
  filter/drop_health_checks:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/actuator/health"'
  batch:
    timeout: 1s

exporters:
  debug/inspect:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/redact, filter/drop_health_checks, batch]
      exporters: [debug/inspect]
```

In the output, `user.email` has been deleted and health check spans have been dropped. This proves data reaches the exporter after the processor chain. If you want to compare before and after a processor, you can set up a separate diagnostic pipeline in a test environment, keeping in mind that the same receiver can fan out data to multiple pipelines and increase processing or produce duplicate output.

Do not move the debug exporter into the middle of the `processors` list; that configuration is invalid because an exporter is not a processor. To observe another point in the flow, use a separate pipeline or an isolated test configuration.

## 13. Checking Component Availability and Validating Configuration

The debug exporter must exist in the running Collector binary. Collector Core, Contrib, and custom distributions contain different component sets. If the config reports unknown exporter type `debug`, check the distribution/image and component list before changing the pipeline.

With binaries supporting the validate command, check the configuration file before rollout:

```bash
otelcol-contrib validate --config=collector.yaml
```

Binary names and CLI options depend on the image. Use the exact binary running in your environment, such as `otelcol` or `otelcol-contrib`, and check that version's help output. Validating configuration does not prove the backend is reachable or authentication succeeds; runtime checks after startup are still required.

When deploying with the OpenTelemetry Operator, update the `OpenTelemetryCollector` custom resource according to the active Operator/CRD schema, then verify the Collector Pod has reconciled the new configuration. Do not assume editing a ConfigMap or custom resource takes effect if the Operator manages a different configuration source.

## 14. Limiting Output and Protecting Data

The debug exporter can print all telemetry content forwarded to it. `detailed` can expose:

- User IDs, emails, tenant IDs, or order IDs.
- HTTP headers, query parameters, and request attributes.
- Exception messages, SQL, or business payloads.
- Log bodies containing tokens, cookies, or personal data.
- Baggage or client-supplied attributes.

Before enabling debug:

- Choose staging or an approved production investigation window.
- Enable only for the necessary signal and pipeline.
- Use the lowest verbosity that meets the goal.
- Redact sensitive data before the debug exporter if policy requires it.
- Limit how long it stays enabled and log retention volume.
- Restrict read access to Collector logs.
- Do not copy outputs containing secrets into public tickets or chats.
- Disable the debug exporter or reduce verbosity after investigation.

If you need to inspect data before redaction, do so only in a test environment with synthetic or authorized data. Never use the debug exporter as a way to bypass data protection policies.

## 15. Performance and Cost Impact

Printing telemetry to `stdout` adds serialization/formatting work, I/O, and log ingestion overhead. Under high traffic, the debug exporter can:

- Increase Collector CPU usage.
- Increase `stdout`/`stderr` volume and node disk usage.
- Increase container log collection costs.
- Make operational logs hard to read because telemetry payloads dominate.
- Increase latency or cause I/O pressure on the Collector.
- Expose data if logs are forwarded to systems with broader access permissions.

`verbosity: detailed` is especially expensive for traces with many spans/events/attributes, metrics with many data points, and logs with large bodies. Do not leave the debug exporter as a permanent export branch in production unless its purpose, limits, and retention are explicitly designed.

## 16. The debug exporter Does Not Replace Health Checks

The debug exporter shows that the pipeline delivered telemetry to the exporter. It does not tell you whether the Collector is ready for traffic, whether the queue still has capacity, or whether the backend is healthy.

| Question | Appropriate Tool / Indicator |
|---|---|
| Has the Collector process started? | Container/Pod status and internal logs |
| Is the Collector ready to receive traffic? | Appropriate health check extension/probe |
| Is the receiver accepting telemetry? | Receiver internal metrics/logs and debug output |
| Are processors modifying data? | Debug exporter after the processor chain |
| Is the exporter sending successfully? | Exporter internal metrics/logs, queue/retry, and backend |
| Has the backend ingested/indexed data? | Direct backend query |

Health check extensions, zPages, or internal telemetry have schemas and support levels that vary by distribution/version. Use each for its intended operational purpose; do not treat seeing debug output as proof that the entire Collector is healthy.

## 17. Example: Diagnosing a Trace Missing a Span

Suppose a request from `order-service` calls `inventory-service`, but the backend only shows the order-side span. You can temporarily add a debug exporter to the traces pipeline:

```yaml
exporters:
  debug/trace_check:
    verbosity: detailed
  otlp/traces_backend:
    endpoint: traces-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces_backend, debug/trace_check]
```

Send a test request and check:

1. Is there a server span for `order-service`?
2. Does the span have a valid trace ID and span ID?
3. Is there a client span calling inventory?
4. Is there a server span from `inventory-service` with the same trace ID?
5. If a span is missing, which edge Collector received the request, and did a tail sampler or filter drop the span?
6. If `debug` has all spans but the backend is missing some, check the downstream exporter/ingest.

If two services send to two different Collectors, debug output on one instance only reflects data that instance received. Inspect the right Pod/replica and the right Collector tier in the topology.

## 18. Example: Diagnosing a Broken Metric Histogram

Suppose a dashboard shows request duration always equal to 0 or an unreasonable p95. Use the debug exporter in the metrics pipeline to verify:

- Does the metric name match the intended instrument?
- Is the unit seconds or milliseconds?
- Is the metric type Histogram?
- Do count and sum increase with requests?
- Are explicit bounds in the right order and right unit?
- Do bucket counts sum to count?
- Do attributes have the right route template and status code?
- Does temporality match the backend/query?

If debug output shows valid data while the dashboard is wrong, move on to check exporter mapping, backend histogram representation, queries, and aggregation. If the data is already wrong in debug output, return to SDK Views, instrument name/unit, Resource, and attributes in the application.

## 19. Example: Diagnosing Logs Without Trace Context

If log records reach the Collector with empty Trace ID/Span ID:

1. Check whether the log is emitted while a span has an active context.
2. Check whether the Java Agent or logging bridge injects trace context into log records/MDC.
3. Check whether the log appender/encoder preserves trace fields.
4. Check whether the OTLP logs exporter sends trace context.
5. Check whether the Collector logs pipeline has a transform/filter removing fields.
6. Use the debug exporter to inspect `LogRecord` after the processor chain.

If Trace ID is present in debug output but not displayed in the backend, check backend mapping/indexing. If the ID is already missing before the debug exporter, investigate in the application or processors.

## 20. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No output from debug exporter | Exporter not declared/referenced or pipeline receives no data | Check component ID, signal pipeline, and receiver |
| Config reports unknown exporter `debug` | Binary lacks component or wrong distribution | Use a distribution containing the debug exporter and revalidate |
| Only traces produce output | `debug` was only added to the traces pipeline | Add to metrics/logs pipelines if needed |
| Debug shows data but backend is empty | Backend exporter error, auth/network/queue, or backend ingest | Check exporter internal logs/metrics and query backend |
| Spans lose attributes | A processor before `debug` deleted/changed attributes | Check processor order and transform/redaction config |
| Spans are missing | Filter/sampling/upstream SDK or receiver path | Compare output across tiers and check sampler/filter |
| Too many Collector logs | `detailed` verbosity or enabled across multiple signals | Reduce verbosity, limit signals, and disable after investigation |
| No debug output via `kubectl logs` | Reading wrong Pod/container or log driver/retention | Identify exact replica, container, and time range |
| Output contains sensitive data | Debug exporter prints all attributes/body | Redact before export, restrict access, and disable debug |
| Collector slows down after enabling debug | Increased CPU/stdout I/O/log ingestion | Reduce detail level, active duration, and pipeline scope |
| Cannot tell whether error occurs before or after processor | `debug` is only at pipeline end | Use a separate diagnostic pipeline in staging and watch fan-out |

## 21. Controlled Procedure to Enable and Disable Debug

1. Identify the signal and the question to answer.
2. Select the exact Collector instance/replica receiving telemetry.
3. Verify the binary includes the debug exporter and the configuration is valid.
4. Add the debug exporter to the right pipeline, keeping the backend exporter if needed.
5. Choose the lowest verbosity that meets your needs.
6. Redact sensitive data before the debug point.
7. Apply config and confirm the Collector reconciled/restarted successfully.
8. Send a test request or marker.
9. Read the right Pod/container logs and match Trace ID/metric name/log marker.
10. Check the backend exporter and backend separately.
11. Record necessary findings without storing secrets or sensitive payloads.
12. Remove the debug exporter or reduce verbosity, redeploy, and verify log volume returns to normal.

If configuration is managed via GitOps or an Operator, update the authoritative configuration source; direct edits inside a Pod may be overwritten by reconciliation. After investigation, remove the change from managed configuration so debug is not accidentally re-enabled on the next rollout.

## 22. Production Checklist

- [ ] Debug exporter is enabled only with a clear investigation goal.
- [ ] Confirmed the binary includes the `debug` component.
- [ ] Exporter ID is declared and referenced in the right signal pipeline.
- [ ] Understood that output reflects data after the processor chain.
- [ ] Backend exporter remains configured if real export must continue.
- [ ] Lowest verbosity meeting the need is selected.
- [ ] Sensitive data is redacted or excluded from output.
- [ ] Read access to Collector/container logs is restricted.
- [ ] Signal scope, replicas, and duration of debug are bounded.
- [ ] Log volume, CPU, memory, and stdout I/O are monitored.
- [ ] Distinguished debug output from internal logs/metrics and backend ingest.
- [ ] Procedure exists to disable debug and verify config after investigation.

## 23. Design Principles

The `debug` exporter is a tool for observing telemetry at the end of a Collector pipeline. Declare the component under top-level `exporters`, then add the component ID to `service.pipelines.<signal>.exporters`. When used alongside a backend exporter, the pipeline fans out post-processor data to both the backend and debug output. The debug exporter lets you inspect Resource structure, scope, spans, metric data points, and log records to verify what data the Collector actually forwards to exporters.

Remember that output reflects data after the processor chain and does not prove successful backend ingestion. Distinguish the debug exporter from internal Collector logs/metrics, select the right Pod/replica, use just enough verbosity, and protect sensitive data. Enable debug in a small, time-bounded scope, measure log volume impact, and turn it off after the investigation. Combining debug output with receiver/exporter health and backend queries pinpoints whether a failure lies in the Java/Spring Boot application, the Collector pipeline, or storage.
