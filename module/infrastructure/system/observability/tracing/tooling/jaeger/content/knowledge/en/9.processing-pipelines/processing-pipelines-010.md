# Using the Debug Exporter to Inspect Actual Data Flowing Through the Pipeline

When traces do not show up in Jaeger or spans go missing, reading the YAML configuration alone rarely reveals how far the data actually got. The OpenTelemetry Collector `debug` exporter lets you observe the telemetry a pipeline passes to exporters by writing span details to process logs. In Jaeger v2, you can place the debug exporter alongside the Jaeger storage exporter to simultaneously persist traces to the backend and inspect forwarded data.

The debug exporter is particularly helpful for verifying `service.name`, span names, trace IDs, span IDs, parent span IDs, attributes, events, and resource attributes. It helps distinguish instrumentation bugs, receiver failures, processor drops, and storage errors. However, the debug exporter only shows data at the point where it is wired into the pipeline; it does not query the backend, replace Jaeger Query, or prove that data was durably persisted.

## 1. What Does the Debug Exporter Observe?

In the OpenTelemetry Collector model, exporters receive telemetry after the pipeline's processors. Therefore, adding `debug` to the traces pipeline's exporters list lets you inspect spans that survived the preceding processor chain.

```text
Application / OpenTelemetry SDK
             |
             | OTLP
             v
        Jaeger receiver
             |
             v
         Processors
   memory_limiter -> filter -> batch
             |
             +--------------------+
             |                    |
             v                    v
       debug exporter       Jaeger storage exporter
             |                    |
             v                    v
        Process log          Trace storage
                                  |
                                  v
                            Jaeger Query / UI
```

The debug exporter shows data forwarded to exporters at the point of observation. If an upstream filter already dropped a span, a debug exporter at the end of the main pipeline will not see it. If the SDK head-sampled and never sent the trace, the receiver cannot display the dropped trace either. Understand your observation point before concluding a span was never created.

## 2. Adding the Debug Exporter to a Traces Pipeline

Declare the `debug` exporter at the top level and reference it in the traces pipeline. Example:

```yaml
exporters:
  debug:
    verbosity: detailed
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug, jaeger_storage_exporter]
```

This example assumes the `otlp` receiver, `memory_limiter` and `batch` processors, `primary` storage backend, and required Jaeger extensions are declared in their respective config sections. `jaeger_storage_exporter` must point to the backend read by Jaeger Query. The `debug` component must also be included in the running Jaeger v2 distribution; packaged components can differ across images or custom builds.

`verbosity: detailed` instructs the exporter to log richer span details, useful when checking trace IDs, parent IDs, resources, and attributes. When you only need to confirm data reaches the exporter, choose a lower verbosity level supported by your debug exporter version. Check the documentation of the Collector bundled in Jaeger v2 for exact verbosity levels and options.

When wired alongside the Jaeger storage exporter, the debug exporter creates an observation branch at the end of the pipeline. Data still flows to the storage exporter as configured. The debug exporter is not a second storage backend and does not provide search via the Jaeger UI.

## 3. Reading Output in Process Logs

The debug exporter writes telemetry representations through the Collector's internal logging system. Read logs from the exact Jaeger process or container:

```bash
# Jaeger running in Docker
docker logs <jaeger-container>

# Jaeger running in Kubernetes
kubectl logs -n <namespace> <jaeger-pod>
```

Replace `<jaeger-container>`, `<namespace>`, and `<jaeger-pod>` with your environment's resource names. If a Pod runs multiple containers, specify the Jaeger container with `kubectl logs -c`.

Actual log formatting depends on the logger and Jaeger configuration. Locate records emitted by the debug exporter and check key fields:

| Field to Inspect | Question to Answer |
|---|---|
| Resource attributes | Are `service.name`, namespace, and environment correct? |
| Trace ID | Does the span belong to the trace the application intended to send? |
| Span ID and parent span ID | Are parent–child relationships preserved properly? |
| Span name | Is the operation name stable and descriptive of the operation? |
| Span kind | Is the span server, client, internal, producer, or consumer? |
| Start time and duration | Do timestamps match the reproduced request? |
| Status | Is the span marked with an error? |
| Attributes and events | Are required attributes present with the right names and values? |

If debug output shows spans yet the Jaeger UI finds no traces, data reached the debug exporter branch. Focus investigation on the storage exporter branch, backend, and Query configuration. If no output appears, inspect the receiver, pipeline, processors, log level, and whether the debug exporter is activated.

## 4. Distinguishing Data Before and After Processors

A debug exporter at the end of the main pipeline sees only data remaining after all processors. This matters when the pipeline uses filters, sampling, or attribute-modifying processors.

Example main pipeline dropping spans conditionally:

```yaml
processors:
  filter/drop_health_checks:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  debug:
    verbosity: detailed
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [filter/drop_health_checks, batch]
      exporters: [debug, jaeger_storage_exporter]
```

In this configuration, spans with `http.route` equal to `/health` are dropped by the filter before reaching either exporter. Seeing no health-check spans in debug output matches the pipeline order—it does not mean the receiver never received them.

### Creating a debug branch to inspect input data

When you need to verify whether the receiver got spans prior to filtering, create a temporary diagnostic pipeline sharing the same receiver with minimal processors and routing solely to the debug exporter. The Collector allows referencing one receiver across multiple pipelines; received data fans into each registered branch.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  filter/drop_health_checks:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  debug:
    verbosity: detailed
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [filter/drop_health_checks, batch]
      exporters: [jaeger_storage_exporter]
    traces/inspect:
      receivers: [otlp]
      exporters: [debug]
```

The `traces/inspect` pipeline observes data from the same receiver ahead of the main pipeline's filter. Because this branch uses only the debug exporter, it does not write duplicate traces into Jaeger storage. This diagnostic setup increases CPU, memory, and log volume; enable it briefly, limit test traffic, and remove the branch once done.

This debug branch still sees only spans that applications actually sent to the receiver. Spans head-sampled out in the SDK or lost before reaching Jaeger will not appear. When the main pipeline uses tail sampling, a pre-sampling debug branch can show spans that the main pipeline ultimately drops.

## 5. Using the Debug Exporter to Diagnose Specific Errors

### Wrong service name or resource attributes

If the Jaeger UI shows `unknown_service` or an unexpected service name, debug output reveals the actual `service.name` received. Check resource attributes from the SDK/agent and any `resource` processors that might modify them. Service names should be stable and free of pod UIDs, request IDs, or per-request variable values.

### Wrong operation name or attributes

If Search fails to filter by expected tags, check span names and attributes in debug output. Instrumentation might emit attribute names differing from your team's semantic conventions, or a processor may have renamed/deleted fields. Verify actual names, data types, and values before changing Jaeger queries.

### Broken trace relationships

Inspect `trace_id`, `span_id`, and `parent_span_id` across related spans. If downstream services start new trace IDs, the issue may lie in trace context propagation or HTTP client/server instrumentation. Jaeger's debug exporter only proves what reached the receiver; finding where headers dropped requires inspecting the application or gateway side as well.

### Processors dropping or modifying spans

Compare a pre-processor debug branch with a post-processor debug branch. If spans appear on input but vanish on output, inspect filters, sampling, transforms, redaction, and processor order. If spans survive with altered attributes, check which processor modifies those fields.

### Storage exporter or Query failures

If the debug exporter logs spans while the UI shows no traces, data reached the debug exporter's position. Check exporter logs and metrics, storage backend config, tenant/index settings, permissions, retention, and which backend Query reads. The debug exporter does not prove the storage exporter wrote successfully.

## 6. Debug Output vs. Jaeger UI Serve Different Roles

| Tool | What Evidence Does It Provide? | What Does It Not Prove? |
|---|---|---|
| Debug exporter | Telemetry reached the exporter's position in the pipeline | Does not prove traces were durably stored or can be found by Query |
| Jaeger UI Search | Traces were served by the backend to Query under current search criteria | Does not prove all spans were created or none were sampled before send |
| Collector receiver/exporter metrics | Counts of accepted, refused, sent, or failed spans per exposed metrics | Does not replace inspecting concrete payloads or verifying backend persistence semantics |
| Application logs | Instrumentation, exporter, and trace context errors on the app side | Does not prove Jaeger received or stored data |

Combining these sources narrows down failures. For example, if app logs report export success and debug exporter logs spans, yet Jaeger UI finds no traces: shift focus to the storage exporter, backend, and Query. If the debug exporter prints nothing while receiver accepted climbs, check debug exporter placement and preceding processors.

## 7. Log Volume, Performance, and Data Protection

`verbosity: detailed` can print extensive details, including attributes, events, and resource metadata. Under heavy traffic, output grows rapidly, filling log storage, adding noise during investigations, and increasing CPU/IO cost. The debug exporter fits targeted checks in development or staging, and should only be enabled briefly in production under strict change control.

Before enabling the debug exporter:

- Bound the duration and test traffic volume.
- Prefer the lowest verbosity that answers the question; use `detailed` only when full attributes and events are needed.
- Check log retention policies, access permissions, and search scope of your log collector.
- Avoid putting tokens, passwords, session IDs, emails, payment info, or sensitive request payloads into spans.
- Place redaction processors ahead of the debug exporter if sensitive data must be stripped from logs.
- Never treat enabling the debug exporter as justification to capture raw headers or SQL bind parameters.

Debug output can expose sensitive data that Jaeger UI hides in summary views. Apply security protections at least as strict as trace storage—or stricter if logs ship to systems with wider read access.

## 8. Enabling and Disabling the Debug Exporter Safely

A practical workflow:

1. Define the question to answer, e.g., wrong service name, missing attribute, or filtered span.
2. Add the `debug` exporter to the target pipeline; use `detailed` only when deep inspection is needed.
3. To compare pre/post processor output, create a temporary `traces/inspect` branch pointing only to `debug`.
4. Apply the config in local/staging first; in production, use controlled changes and short activation windows.
5. Trigger a recognizable test request identifiable by service name and timestamp.
6. Read Jaeger logs, checking trace ID, span ID, service, operation, attributes, and status.
7. Compare against Jaeger UI Search results and receiver/exporter metrics.
8. Disable the debug exporter or remove the diagnostic branch, then confirm log volume returns to normal.

When updating configs in Kubernetes, verify how the deployment reloads updated ConfigMaps: some deployments require Pod rollouts for processes to read new configurations. Monitor logs during rollout and never leave debug branches active longer than necessary.

## 9. Diagnosing When Debug Exporter Output Is Missing

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Jaeger fails to start with `debug` exporter | Debug exporter missing from binary or invalid verbosity config | Check distribution, Collector version, and exporter schema |
| No debug output appears | Exporter not wired into pipeline, pipeline inactive, or logger routes output elsewhere | Check `service.pipelines.traces.exporters`, process logs, and logging config |
| Only partial spans appear | Sampling, filters, or processors dropped spans before debug position | Place debug branch at the right spot and inspect SDK sampling |
| Debug logs spans yet UI lacks traces | Storage exporter error, Query reading wrong backend, or wrong query window | Check exporter logs, storage/query config, retention, and Lookback |
| Debug output overwhelms logs | Detailed verbosity under high traffic | Lower verbosity, shorten window, reduce test load, or disable debug branch |
| Debug output exposes sensitive data | Attributes/headers/SQL unredacted | Add sanitization ahead of debug exporter, restrict log read access, and purge logs per policy |

If output is missing, do not assume the receiver gets no data. Verify receiver accepted metrics, confirm the pipeline references the exporter, and confirm where the logger writes output. Some environments emit JSON logs or write to stdout/stderr; use your container runtime or platform logging mechanism to inspect the right stream.

## 10. Practice Lab: Finding Spans Filtered Out Before Storage

Run this in a local or staging environment with Jaeger v2:

1. Configure a traces pipeline with an OTLP receiver, a filter dropping route `/health`, `batch`, and the Jaeger storage exporter.
2. Add the debug exporter at the end of the main pipeline with `verbosity: detailed`.
3. Send one health-check request and one business request, such as `GET /orders/42`.
4. Read Jaeger logs; confirm the debug exporter prints only spans surviving the filter.
5. Add a `traces/inspect` pipeline sharing the same receiver and exporting solely to `debug`.
6. Resend both requests; confirm the inspect branch sees both span types while the main pipeline still persists only business spans.
7. Search for the business trace in Jaeger UI and compare service name, operation, and trace ID against debug output.
8. Remove the inspect branch and debug exporter upon completion.

Success means explaining why a span appeared on the input branch yet vanished on the post-filter output, while clearly separating debug output from proof of durable backend storage. Record the debug exporter placement, processor order, and related logs/metrics for faster future troubleshooting.

## 11. Debug Exporter Usage Checklist

- [ ] Debug exporter is included in the running Jaeger v2 distribution.
- [ ] `debug` is declared and referenced in the intended traces pipeline.
- [ ] Verbosity matches the diagnostic question.
- [ ] Verified whether the debug exporter sits before or after the processor under inspection.
- [ ] When observing pre-filter/pre-sampling data, created a separate controlled diagnostic branch.
- [ ] Reading logs from the right Jaeger container or Pod.
- [ ] Cross-checked trace ID, span ID, service name, operation, and attributes.
- [ ] Checked storage exporter and Jaeger Query separately.
- [ ] Logs contain no sensitive data outside allowed policy.
- [ ] Removed the exporter or debug branch once investigation finished.

The debug exporter is a pipeline inspection tool showing exactly where spans appear and which attributes they carry. By placing it in the right spot, comparing pre/post processor branches, and cross-checking against storage/query, ops teams can rapidly isolate issues across instrumentation, ingest, processing, or persistence. Keep activation windows and verbosity bounded because debug output can inflate logs and surface data carried inside spans.
