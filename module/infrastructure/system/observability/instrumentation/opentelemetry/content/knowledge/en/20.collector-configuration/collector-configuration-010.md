# Components Declared but Not Activated in `service`

In the OpenTelemetry Collector, declaring a receiver, processor, exporter, connector, or extension at the top level does not mean that component will run. The Collector determines which components participate in the active configuration via the `service` section. Receivers, processors, and exporters are activated when referenced in `service.pipelines`; extensions are activated in `service.extensions`. Connectors also need to be wired into both the source pipeline and the destination pipeline.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications typically send telemetry to the Collector via OTLP. If a receiver is declared but not used by any pipeline, applications may fail to connect. If an exporter is not referenced, telemetry may be ingested without ever reaching the backend. This lesson shows how to read the component graph, spot orphaned declarations, fix missing references, and verify that configurations are truly active.

## 1. Declaring a Component and Activating a Component Are Two Different Things

Collector YAML has top-level component declaration sections and a `service` section to assemble them into a running configuration.

```yaml
receivers:
  otlp:
    protocols:
      grpc:

processors:
  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

In this example, three components are declared and all are active because their IDs appear in the `traces` pipeline:

- `otlp` is activated by `receivers: [otlp]`.
- `batch` is activated by `processors: [batch]`.
- `otlp/backend` is activated by `exporters: [otlp/backend]`.

If the `service.pipelines` section is omitted, top-level declarations do not automatically form a telemetry ingestion and export flow. The configuration may still be syntactically valid YAML, yet fail to create the intended pipelines.

```mermaid
flowchart TD
    A[Top-level component declarations] --> B{Referenced by service?}
    B -->|Yes| C[Included in active component graph]
    B -->|No| D[Declared but unused]
    C --> E[Collector starts component for pipeline/service]
    D --> F[No intended data flow from this declaration]
```

Do not equate "YAML parses cleanly" with "telemetry is flowing through the component." Always verify both declarations and references.

## 2. Component IDs Must Match Exactly

Components are referenced by ID. An ID typically has the form `type` or `type/name`:

| Top-level declaration | Referenced component ID |
|---|---|
| `receivers: otlp:` | `otlp` |
| `receivers: otlp/edge:` | `otlp/edge` |
| `processors: batch:` | `batch` |
| `processors: resource/add-env:` | `resource/add-env` |
| `exporters: otlp/backend:` | `otlp/backend` |
| `connectors: spanmetrics:` | `spanmetrics` |
| `extensions: health_check:` | `health_check` |

The name after `/` is a custom instance name of that component type. For example, `otlp/backend` is still an exporter of type `otlp`, while `backend` is the instance name. Pipelines must reference the full ID, not just the component type.

Example declaring two OTLP receivers:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

  otlp/edge:
    protocols:
      grpc:
        endpoint: 0.0.0.0:14317
```

If a pipeline needs to ingest from the second receiver, it must specify `otlp/edge`. Referencing `otlp` activates the first receiver and will not automatically pick a similarly named receiver.

## 3. Receivers Must Be Referenced in a Pipeline

A receiver only accepts data for the signal pipelines that reference it. An OTLP receiver can serve traces, metrics, and logs, yet each signal needs its corresponding pipeline.

### 3.1. Example: Declared Receiver That Is Inactive

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [jaeger]
      processors: [batch]
      exporters: [otlp/backend]
```

Here `otlp` is declared, yet the pipeline references `jaeger`. If `jaeger` is not declared elsewhere, validation or startup fails due to a nonexistent reference. If `jaeger` is another declared receiver, the Collector uses it and `otlp` remains unused.

Fix by referencing the right receiver:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

If both OTLP and Jaeger must be accepted, both receivers must be declared and listed in the pipeline with their corresponding protocol configurations.

### 3.2. One Receiver Can Serve Multiple Signal Pipelines

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

The `otlp` receiver is used in all three pipelines. Each signal has its own processing flow. If only the `traces` pipeline is declared, applications sending metrics or logs to the same endpoint will not have those signals processed by pipelines that do not exist.

## 4. Processors Must Appear in a Pipeline's `processors` List

Declaring a processor only creates its configuration definition. A processor is used only when its ID appears in a pipeline's `processors` list.

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

  batch:
    timeout: 5s

  resource/add-env:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/add-env, batch]
      exporters: [otlp/backend]
```

In the pipeline above, all three processors are active and run in the listed order. If `resource/add-env` is removed from the list, the `deployment.environment.name` Resource attribute will not be added by that processor even though its declaration remains in the file.

A processor can be referenced in multiple pipelines where appropriate. Review each pipeline's semantics and ordering separately; do not assume adding a processor to one pipeline automatically adds it to the others.

## 5. Exporters Must Be Referenced So Data Has an Exit Path

An exporter declared at the top level but omitted from a pipeline's `exporters` list will not receive data from that pipeline.

Example of a forgotten exporter:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

The pipeline only sends traces to `debug`. The `otlp/backend` exporter is declared but unreferenced, so no data is sent to the backend via that exporter.

To send to both the backend and `debug` in a test environment:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend, debug]
```

When a pipeline has multiple exporters, telemetry is fanned out to all referenced exporters. Only include `debug` in appropriate test environments; debug output can contain sensitive attributes, bodies, or metadata.

## 6. Connectors Must Be Wired on Both Ends

Connectors differ from standard receivers/processors/exporters because they link pipelines together. A connector is typically referenced:

- In `exporters` of the source pipeline, where the connector ingests data.
- In `receivers` of the destination pipeline, where the connector emits data.

If the connector is only declared or referenced on one side, the pipeline bridge will be incomplete.

### 6.1. Example: `spanmetrics` Connector Missing Output Wiring

```yaml
connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets: [10ms, 50ms, 100ms, 500ms, 1s]

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend, spanmetrics]

    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

Here the `traces` pipeline sends spans to the `spanmetrics` connector, but the `metrics` pipeline does not reference the connector as a receiver. Generated metrics have no entry path into the `metrics` pipeline as intended.

Fix the `metrics` pipeline:

```yaml
service:
  pipelines:
    metrics:
      receivers: [otlp, spanmetrics]
      processors: [batch]
      exporters: [otlp/backend]
```

Now the connector bridges traces to metrics. In actual configurations, verify the connector type and schema exist in the running Collector distribution.

### 6.2. Checking Both Sides of a Connector

| Side | What to check |
|---|---|
| Source pipeline | Is the connector in the `exporters` list? |
| Destination pipeline | Is the connector in the `receivers` list? |
| Signal | Do input/output signals match the connector's function? |
| Component ID | Is the exact same connector ID referenced on both sides? |
| Backend | Does the destination pipeline have an exporter for the derived data? |

## 7. Extensions Must Be Enabled in `service.extensions`

Extensions do not go into a signal pipeline's receiver/processor/exporter lists. They are enabled via `service.extensions`.

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [health_check]
```

In this example, `health_check` is enabled; `pprof` is only declared and not activated. Consequently, the `pprof` profiling endpoint is not opened by that extension.

To enable both:

```yaml
service:
  extensions: [health_check, pprof]
```

If `service.extensions` is omitted or empty, none of the declared extensions are activated this way. Restrict diagnostic endpoints like `pprof` and `zpages` to loopback or a protected management network.

## 8. Extensions Can Be Both Enabled and Referenced by Other Components

Some extensions provide shared services for other components. For example, `file_storage` can be enabled in `service.extensions` and referenced by an exporter to persist its sending queue:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

In this case, both conditions are needed: the extension is enabled in `service.extensions` and the exporter references the exact storage ID. Declaring `file_storage` without enabling it or without referencing it in the exporter config will not produce the desired persistent queue.

Storage extension support depends on the component and Collector version. Verify whether the specific exporter supports sending-queue storage and configure volume write permissions properly.

## 9. Component Graph: How to Read the Full Flow

When reviewing configurations, trace a graph from component declarations to pipelines:

```mermaid
flowchart TD
    A[receivers.otlp] --> B[traces pipeline]
    A --> C[metrics pipeline]
    A --> D[logs pipeline]
    B --> E[processors: memory_limiter, batch]
    E --> F[exporters: otlp/backend]
    E --> G[connector: spanmetrics]
    G --> C2[metrics pipeline receiver spanmetrics]
    C2 --> H[metrics processors]
    H --> I[metrics exporter]
    J[extensions.health_check] --> K[service.extensions]
```

For each top-level component, answer:

1. What is the component ID?
2. Where is it referenced under `service`?
3. If it is a receiver, which signal pipelines receive data from it?
4. If it is a processor, which pipelines apply it and in what position?
5. If it is an exporter, which pipelines send data to it?
6. If it is a connector, what are the source and destination pipelines?
7. If it is an extension, is it in `service.extensions` and do any dependent components reference it?

A component without a valid reference is a declaration that needs review. Either delete it if no longer needed, or add the missing reference if it was accidentally left inactive. Do not leave orphaned components thinking the Collector will use them automatically.

## 10. Example Configuration with Multiple Inactive Components

Consider this configuration:

```yaml
receivers:
  otlp:
    protocols:
      grpc:

  prometheus:
    config:
      scrape_configs: []

processors:
  batch:
  memory_limiter:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

  debug:
    verbosity: basic

extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Component analysis:

| Component | Status | Reason |
|---|---|---|
| `otlp` receiver | Active | Referenced in `traces` pipeline |
| `prometheus` receiver | Inactive | Not referenced in any pipeline |
| `batch` processor | Active | Referenced in `traces` pipeline |
| `memory_limiter` processor | Inactive | Not referenced in any pipeline |
| `otlp/backend` exporter | Inactive | Not referenced in `traces` pipeline |
| `debug` exporter | Active | Referenced in `traces` pipeline |
| `health_check` extension | Inactive | Missing from `service.extensions` |

If the goal is to ingest OTLP traces, apply `memory_limiter` and `batch`, export to the backend, and enable health check, fix the `service` section:

```yaml
service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

The Prometheus receiver and `debug` exporter remain unused; their declarations can be removed if unneeded. There is no requirement to activate every component simply because it exists in the file.

## 11. Signal Pipelines Do Not Appear Automatically Just Because a Receiver Supports That Signal

The OTLP receiver can support traces, metrics, and logs. However, each signal needs its own pipeline in `service.pipelines` to be processed and exported.

For example, if only this exists:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp/backend]
```

then only the `traces` pipeline is declared. Even if the Java SDK sends metrics and logs to the same OTLP endpoint, the Collector will not infer that it should create metrics/logs pipelines. Declare them when the application actually emits those signals:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      exporters: [otlp/backend]
```

Pipelines can use distinct processor lists per signal. Do not duplicate an identical configuration for a signal that the application never emits.

## 12. Component Declaration Does Not Guarantee Distribution Availability

Even when IDs are referenced properly, the Collector still needs a binary containing the corresponding component type. Different distributions package different sets of receivers, processors, exporters, connectors, and extensions.

For example, a config using `filelog`, `spanmetrics`, or an extension only found in Contrib/custom distributions may not run with a Core binary lacking that component. That is a component availability error, distinct from a declared-but-inactive component error.

When checking:

- Confirm the running Collector image/binary.
- Confirm the component type is compiled into that distribution.
- Confirm the config schema matches the version.
- Then verify component IDs and references under `service`.

## 13. Catching Orphaned Components During Review

You can manually review by cross-checking each declaration section against `service`:

| Declaration section | Reference location to check |
|---|---|
| `receivers` | `service.pipelines.*.receivers` |
| `processors` | `service.pipelines.*.processors` |
| `exporters` | `service.pipelines.*.exporters` |
| `connectors` | `service.pipelines.*.exporters` and `service.pipelines.*.receivers` |
| `extensions` | `service.extensions` |

For connectors, verify both ends. For extensions like `file_storage`, check both `service.extensions` and whether another component references the extension by ID.

A helpful review workflow:

1. List top-level component IDs.
2. List all component IDs in each pipeline.
3. List extension IDs in `service.extensions`.
4. Match IDs verbatim, including the name after `/`.
5. Flag unreferenced components.
6. For connectors, verify both source and destination pipelines.
7. Decide whether to delete unused components or activate forgotten ones.
8. Re-validate the configuration after editing.

Do not just text-search for `otlp` in the file to conclude a receiver or exporter is active. The same string can appear in an endpoint, a comment, or another component; read the YAML structure and reference locations carefully.

## 14. Verifying with `validate` and Runtime Evidence

The Collector `validate` command checks syntax and configuration validity against the deployed binary/version, for example:

```bash
otelcol validate --config=collector.yaml
```

For the Contrib distribution, the binary may be `otelcol-contrib`; some custom images use other names. Use the exact executable for your deployment environment. Validation catches invalid YAML, missing component types, or invalid references, yet it does not replace testing the live telemetry flow.

After startup:

1. Check Collector startup logs to see which receivers/exporters/extensions were initialized.
2. Check the health endpoint if `health_check` is enabled.
3. Send OTLP test data to the receiver referenced by the pipeline.
4. Confirm processors take effect—for example, Resource attributes are added.
5. Confirm exporters receive and deliver telemetry to the backend.
6. If using connectors, confirm derived signals appear in the destination pipeline.
7. If using extensions, call the endpoint or verify the corresponding extension functionality.

Do not conclude a component is working solely because the Collector process is running. A Collector can start cleanly while its configuration still lacks a pipeline or export path needed by the application.

## 15. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| App cannot connect to OTLP receiver | Receiver declared only, not wired into a pipeline | Add receiver ID to `service.pipelines.*.receivers` |
| Collector receives traces but backend is empty | Exporter unreferenced or wrong endpoint | Check pipeline exporters and exporter logs |
| Resource attribute missing | Resource processor declared but not wired into pipeline | Add processor ID to the right pipeline |
| Debug exporter prints no data | Debug exporter not in pipeline | Add debug ID to `exporters` when testing |
| Health endpoint not open | Extension missing from `service.extensions` | Enable extension in `service` |
| `spanmetrics` emits no metrics | Connector missing from metrics receiver side or traces exporter side | Check both connector references |
| Metrics or logs missing from Collector pipeline | Corresponding signal pipeline undeclared | Create metrics/logs pipelines if needed |
| Component reference not found | Wrong component ID or component type absent from distribution | Check ID and Collector build/version |
| Collector reports component unused | Declaration not used under `service` | Delete declaration or add intentional reference |
| Component active but misbehaving | Wrong processor order or pipeline signal | Check graph and component order |

## 16. Deployment Workflow

When configuring the Collector for a Java/Spring Boot application:

1. Identify signals the application will send: traces, metrics, logs, or a combination.
2. Declare receivers matching protocol and network topology.
3. Create separate pipelines for each signal to be ingested.
4. Add receiver IDs to the corresponding pipelines.
5. Add processor IDs in the required execution order.
6. Add exporter IDs to establish backend exit paths.
7. If using a connector, wire it in `exporters` of the source pipeline and `receivers` of the destination pipeline.
8. If using extensions, add IDs to `service.extensions` and configure referencing components.
9. Remove or document any unreferenced top-level components.
10. Validate with the exact Collector distribution/version.
11. Start the Collector and inspect startup/runtime evidence.
12. Send test telemetry from the application and confirm data arrives at the backend.

## 17. Key Takeaways

- Top-level declarations only define components; `service` assembles and activates them.
- Receivers, processors, and exporters must be referenced in the corresponding lists of `service.pipelines`.
- Extensions must be added to `service.extensions`.
- Connectors usually need references in both `exporters` of the source pipeline and `receivers` of the destination pipeline.
- Component IDs must match completely, including custom instance names after `/`.
- A receiver supporting multiple signals does not automatically create pipelines for all signals; traces, metrics, and logs require their own pipelines.
- Declared but unused components may be orphaned config; delete or enable them intentionally.
- Referenced components must still exist in the running Collector distribution and version.
- Validate configurations and verify runtime data flow; a running Collector process does not prove all pipelines are active.
