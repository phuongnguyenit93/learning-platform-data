# Detecting Unsupported Keys, Invalid References, and Unactivated Components

When configuring Jaeger v2, a YAML file may look valid yet the pipeline still fails to operate as expected. Causes usually fall into three categories: **configuration keys unsupported by the component**, **invalid component ID or backend references**, and **components declared yet not activated in `service`**. Additionally, a configuration may start successfully while data still takes the wrong path—for instance, the receiver ingests traces while the exporter writes to a different backend than the one Query reads.

Jaeger v2 uses OpenTelemetry Collector's configuration model. Therefore, you must verify YAML syntax, components available in the running binary, per-component configuration schemas, and how components are wired in pipelines. This article presents how to classify errors, recognize common error messages, and modify configuration in a controlled manner to isolate root causes.

## 1. Three Configuration Verification Layers

Not all configuration errors are YAML syntax errors. Separate verification into three layers:

| Layer | Question | Example Errors |
|---|---|---|
| Syntax and data types | Can YAML be parsed? Do values have the right type? | Wrong indentation, missing `:`, using a string instead of a list |
| Schema and components | Does the component exist in the binary? Are keys supported by it? | Using an unbundled exporter, misspelled key name, or key placed at the wrong nesting level |
| Wiring and activation | Do IDs match? Is the component wired into a pipeline or `service.extensions`? | Pipeline references `otlp/receiver` when only `otlp` is declared; receiver is not activated |

A file that passes the syntax layer can still fail at the schema layer. Similarly, a configuration can pass the first two layers yet ingest no data because the component is not referenced. When diagnosing, identify which layer the error belongs to before editing YAML.

## 2. Recognizing Unsupported Keys

Each component has its own configuration schema. For example, the OTLP receiver has keys such as `protocols`, `grpc`, `http`, and `endpoint`; the batch processor has keys such as `timeout`, `send_batch_size`, and `send_batch_max_size`. Keys valid in one component are not necessarily valid in another.

Example of an invalid configuration due to wrong key names:

```yaml
processors:
  batch:
    batch_size: 1024       # Not the standard send_batch_size key
    timeout_seconds: 5    # Not the timeout key
```

Correct configuration using standard batch processor keys:

```yaml
processors:
  batch:
    send_batch_size: 1024
    timeout: 5s
```

When a component does not recognize a key, Collector may report errors such as `invalid keys`, `unknown field`, `cannot unmarshal`, or similar messages. Exact wording depends on the component, version, and how configuration is decoded. In some cases, an invalid key may be ignored or fail to produce the behavior intended by the author; thus, do not rely solely on the process starting cleanly.

### Distinguishing Wrong Keys from Wrong Components

- **Wrong key:** the component type exists, but a field inside does not belong to that component's schema. For example, `batch_size` instead of `send_batch_size`.
- **Non-existent component:** configuration declares a component type absent from the current binary, such as an exporter or processor only present in another distribution.
- **Key at the wrong level:** a field may be valid yet placed wrongly under `service`, `receivers`, or another component.
- **Wrong data type:** schema expects a duration such as `5s`, yet YAML supplies an unconvertible value; or expects a list yet receives a scalar string.

For example, `endpoint` belongs under the OTLP receiver's protocol:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
```

Placing `endpoint` at the same level as `protocols` changes the data structure received by the component. When encountering errors, check the full key path in component documentation for the exact version rather than merely scanning for similar keyword names.

## 3. Verifying Whether a Component Is Supported by the Binary

Jaeger v2 is packaged with a specific set of components. You cannot assume every receiver, processor, exporter, connector, or extension found in every OpenTelemetry Collector build is present in the running Jaeger binary.

For example, a YAML file may declare:

```yaml
exporters:
  some_backend_exporter:
    endpoint: backend.example:1234
```

If the binary has no factory for that exporter type, the process may fail reporting an unrecognized component or inability to build configuration. The name `some_backend_exporter` in the example is purely a placeholder; use the exact supported component from your environment's Jaeger distribution.

When verifying a component:

1. Record the Jaeger version and exact binary/container image running.
2. Read the Jaeger v2 configuration documentation for that exact version.
3. Confirm the component belongs to the packaged distribution rather than inferring from Collector Contrib docs or another Collector build.
4. Read startup logs to locate the rejected component ID and component type.
5. If switching components, verify the replacement configuration is compatible with the current pipeline and backend.

Do not swap the Jaeger binary for a different Collector distribution solely to get an unfamiliar component recognized without evaluating Jaeger-specific extensions such as storage and query. Jaeger-specific components must exist in the final binary.

## 4. Detecting Invalid Component ID References

In Collector, component IDs have the form `type` or `type/name`. The name after `/` is part of the ID. Declaration and reference names must match exactly.

Example declaration:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

The following pipeline references an invalid receiver ID:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp/receiver]  # Wrong: this ID has not been declared
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Fix it to match the declared ID:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Common reference mistakes:

| Reference | Cause | Fix |
|---|---|---|
| `otlp/receiver` when only `otlp` is declared | Instance name mismatch | Use `otlp` or declare the exact instance `otlp/receiver` |
| `batch` in pipeline without `processors.batch` | Component undeclared | Declare the `batch` processor or remove from pipeline if unneeded |
| `jaeger_storage_exporter` when exporter is named `jaeger_storage_exporter/primary` | Missing instance name part | Reference the full `jaeger_storage_exporter/primary` |
| `spanmetrics` in metrics pipeline without connector declared | Connector ID does not exist | Declare `connectors.spanmetrics` and wire both pipelines |

Do not confuse component type names with full IDs. Two exporters of the same `otlp` type with different instance names can send to separate endpoints; the pipeline must reference the exact instance it needs.

## 5. Distinguishing Declaration from Component Activation

A component appearing at the top level does not mean it is running. Collector only builds pipelines from references in the `service` section.

Example with a declared receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
```

However, if the traces pipeline references only another receiver:

```yaml
service:
  pipelines:
    traces:
      receivers: [zipkin]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

then the `otlp` receiver does not participate in the traces pipeline. Applications sending OTLP to port 4317 may fail to deliver data as expected. Add `otlp` to the pipeline's receiver list and ensure `zipkin` is present only if actually needed.

Extensions must also be activated separately. For example, declaring:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
```

without adding `health_check` to `service.extensions` means the health check endpoint will not start. Likewise, Jaeger storage and query extensions must be declared and activated according to the corresponding Jaeger v2 configuration.

A connector plays two roles across two pipelines: it exports data from the source pipeline and receives data in the target pipeline. If wired on only one side, the conversion path is incomplete. Example:

```yaml
connectors:
  spanmetrics: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [otlp/metrics]
```

The snippet above only illustrates how to wire a connector; remaining components such as `otlp`, `batch`, `jaeger_storage_exporter`, and `otlp/metrics` must be fully declared. `spanmetrics` must exist in the distribution, and its specific settings must match the component version.

## 6. Detecting Inconsistent Storage and Query Configuration

One failure mode does not stop Jaeger at startup: the exporter writes traces successfully to one backend while Query reads another backend. In that scenario, receiver and exporter may function normally, yet Search finds no traces.

Example inconsistent configuration:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory: {}
      secondary:
        memory: {}
  jaeger_query:
    storage:
      traces: secondary

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

The exporter writes to `primary`, while Query reads `secondary`. If the goal is to view newly written traces, both references must align:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
```

In real configurations, backends may be Elasticsearch, OpenSearch, or other Jaeger-supported storage. Compare backend names and connection parameters on both sides. Even if both use the same name, pointing to different clusters or namespaces still separates data. Verify endpoints, tenant/index, credentials, and TLS settings.

## 7. Validating Configuration Before Running

Verification should start from the actual Jaeger v2 binary, since components and schemas are version-dependent:

1. Record the running image tag or binary version; avoid using `latest` as proof of a tested version.
2. Check CLI help of the exact binary to confirm how configuration files are passed and which subcommands are supported.
3. Read the YAML file to verify indentation, punctuation, data types, and reference IDs.
4. Cross-check every component against Jaeger v2 docs for the exact version and distribution in use.
5. Launch in a local or staging environment, watching logs from startup until the pipeline is ready.
6. Send a test trace and verify it appears in Jaeger Query.

Example pre-run CLI check:

```bash
jaeger --help
```

If your binary version supports `--config`, launch with a specific configuration file like this:

```bash
jaeger --config ./jaeger.yaml
```

Command names, flags, and validation mechanisms must be confirmed from the help output of the deployed Jaeger binary. Do not assume a `validate` command from another OpenTelemetry Collector distribution can fully verify Jaeger v2: a generic validator may lack Jaeger-specific components, giving results that do not match the actual binary.

Starting cleanly is one check, not proof that the end-to-end pipeline works. After startup, send an OTLP trace and inspect Search, trace view, exporter logs, and receiver/exporter metrics.

## 8. Reading Error Messages and Pinpointing the Right Key or ID

Error messages usually include the component name or configuration path. When reading logs, focus on:

- Component type and instance ID, e.g., `otlp`, `batch`, or `jaeger_storage_exporter`.
- Faulty key path, e.g., `protocols.grpc.endpoint` or `send_batch_size`.
- Error category: unrecognized component, invalid key, value decode failure, missing reference ID, or backend initialization failure.
- Lifecycle phase: configuration parsing, component creation, pipeline wiring, extension startup, or runtime data processing.

Avoid editing by guessing from a truncated log line. Read the accompanying root-cause message, check key paths and component version, and modify only the relevant section. If logs state the component does not exist, changing a key inside the component will not fix the missing factory error.

## 9. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| Jaeger exits immediately at startup | Invalid YAML syntax, invalid key, or unsupported component | Read startup logs, determine parse vs. component creation phase, and verify version schema |
| Reports component not found | Wrong component type or binary lacks component | Verify component ID, image tag, and distribution component list |
| Reports receiver/processor/exporter not found | ID in pipeline differs from declared ID | Compare exact `type/name` in both places |
| Receives no traces despite open port | Receiver not activated in pipeline or client uses wrong protocol | Check `service.pipelines.traces.receivers`, endpoint, and protocol |
| Receiver accepted rises yet exporter sent does not | Processor drops data, exporter errors, or pipeline miswired | Check processor order, exporter logs, and sent/failed metrics |
| Exporter sent rises yet Search shows no traces | Query reads wrong backend, wrong tenant/index, or unsuitable time range | Compare storage exporter with Query, expand Lookback, and check retention |
| Health check does not respond | Extension not enabled or wrong bind endpoint/port | Check `service.extensions`, endpoint, and Kubernetes Service/probe |
| Metrics not generated from traces | Connector not wired in both pipelines or metrics exporter fails | Check connector in traces exporters and metrics receivers |

### Procedure for Tracing the Data Path

```text
Application
   |
   v
OTLP receiver ---- Not receiving? Check endpoint, protocol, pipeline
   |
   v
Processors -------- Spans dropped? Check filters, sampling, ordering
   |
   v
Storage exporter -- Write failed? Check logs, TLS, backend, retries
   |
   v
Trace storage ----- Right backend/tenant/index?
   |
   v
Jaeger Query ------ Reading right backend and time range?
   |
   v
Jaeger UI
```

Collector internal metrics help distinguish whether the receiver accepted spans and whether the exporter sent them. Common metric names include `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans`, and `otelcol_exporter_send_failed_spans`; exact names may vary by version and telemetry configuration. Combining metrics with logs pinpoints the first boundary where data stops.

## 10. Practice Fixing Three Common Configuration Errors

Suppose a local configuration file has three issues: the batch processor uses invalid keys, the pipeline references the wrong receiver ID, and the OTLP receiver is not activated. Resolution steps:

1. Read startup logs to identify rejected or ineffective batch keys.
2. Check batch configuration for that component version and fix them to `send_batch_size` and `timeout` with valid duration types.
3. Compare the receiver ID in `receivers` with `service.pipelines.traces.receivers`; fix them to match.
4. Confirm the traces pipeline explicitly lists `otlp` and the desired storage exporter.
5. Restart using the exact Jaeger v2 binary and verify logs are clean of configuration errors.
6. Send a test trace and search by service in Jaeger UI.
7. If traces still do not appear, continue checking exporter, backend, and Query; do not revert already-verified keys.

After fixing, save the tested configuration alongside the Jaeger version, endpoints, backend, and test trace result. This helps distinguish YAML changes from image or storage changes if issues recur.

## 11. Configuration Review Checklist

- [ ] YAML parses cleanly and indentation is valid.
- [ ] Keys are at the right nesting level and match the component's schema.
- [ ] Components exist in the running Jaeger v2 binary/distribution.
- [ ] Every `type/name` ID in pipelines matches its declared ID.
- [ ] Receivers and exporters are wired into the proper traces pipeline.
- [ ] Required extensions are listed in `service.extensions`.
- [ ] Connectors are referenced in both source and target pipelines.
- [ ] Jaeger storage exporter and Query use the exact same logical backend, tenant, and index.
- [ ] Sampling/filters do not drop data needed for verification.
- [ ] Endpoints, protocols, TLS, ports, and access permissions fit the data sender.
- [ ] Startup logs are clear of config errors and test traces appear in Search.
- [ ] Jaeger version and tested configuration file are recorded together.

When configuring Jaeger v2, verify syntax, schema, component IDs, and activation status separately. Then test the data path from receiver to Query with a sample trace. Layered verification separates static configuration errors from runtime data-processing failures and shortens diagnostic time when Jaeger fails to ingest or display traces.
