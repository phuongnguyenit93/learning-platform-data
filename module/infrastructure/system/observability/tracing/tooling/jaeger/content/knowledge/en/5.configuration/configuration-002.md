# Declaring Components and Activating Them in service.pipelines or service.extensions

Jaeger v2 uses the OpenTelemetry Collector configuration model. In this model, declaring a component in the top-level section only describes how the component is configured. A component only participates in runtime operation when it is activated inside the `service` block: receivers, processors, exporters, and connectors are wired into `service.pipelines`; extensions are listed in `service.extensions`.

This is an important point when reading or writing Jaeger v2 configuration. An OTLP receiver may be declared properly, yet applications still cannot send traces if the receiver has not been added to the traces pipeline. Similarly, a storage or query extension may be fully configured but will not start unless it is activated in `service.extensions`. Three actions must be distinguished: declaring components, referencing components in `service`, and configuring connections between components.

## 1. Collector Configuration Structure

A Collector configuration typically consists of two parts:

- **Component declarations** at the top level: `receivers`, `processors`, `exporters`, `connectors`, `extensions`, and certain other sections depending on the distribution.
- **Component activation and wiring** in `service`: `pipelines` defines the telemetry paths; `extensions` enables process-wide shared features.

```mermaid
flowchart TB
    subgraph Definitions[Top-level component definitions]
      R[receivers]
      P[processors]
      E[exporters]
      C[connectors]
      X[extensions]
    end
    subgraph Service[Service block activating components]
      SP[service.pipelines]
      SX[service.extensions]
    end
    R --> SP
    P --> SP
    E --> SP
    C --> SP
    X --> SX
```

The diagram illustrates the referencing principle. A connector is declared in `connectors` and is typically wired into pipelines as an exporter in the source pipeline and as a receiver in the target pipeline. An extension is declared in `extensions` and enabled via `service.extensions`.

## 2. What Is a Component?

| Component Type | Role | Where Activated |
| --- | --- | --- |
| Receiver | Receives telemetry from applications or other systems | `service.pipelines.<signal>.receivers` |
| Processor | Processes telemetry before forwarding | `service.pipelines.<signal>.processors` |
| Exporter | Sends telemetry to storage or a target backend | `service.pipelines.<signal>.exporters` |
| Connector | Connects the output of one pipeline to the input of another | Referenced in the source pipeline's exporters and the target pipeline's receivers |
| Extension | Provides shared capabilities for the Collector process | `service.extensions` |

`signal` is the pipeline's data type, commonly `traces`, `metrics`, or `logs` in Collector. Jaeger focuses on traces; the ability to run other pipelines depends on the components and Jaeger v2 distribution in use. You cannot place a metrics-only component into a traces pipeline and expect it to process spans.

For example, the OTLP receiver ingests traces, the batch processor groups spans into batches, and the storage exporter writes traces to the backend. Together they form a data processing path. A health check extension, by contrast, does not sit between receiver and exporter; it provides an endpoint to check the process's health status and must be enabled separately.

## 3. Declaring Components at the Top Level

Each component type has its own section. Component configuration resides under an identifier. The identifier typically takes the form `type` or `type/name`, where the part after `/` is an optional instance name.

Example declaring an OTLP receiver and two processors:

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
    limit_percentage: 75
  batch:
    timeout: 1s
```

Here, `otlp` is the receiver ID; `memory_limiter` and `batch` are the IDs of the two processors. The configuration above does not automatically enable the components. They only become part of the running process when referenced in `service.pipelines`.

Similarly, a storage exporter can be declared:

```yaml
exporters:
  jaeger_storage:
    trace_storage: primary
```

This definition tells the exporter to write traces to the logical backend named `primary`. That backend must be configured by the corresponding storage extension, and the extension must be enabled. Detailed backend syntax depends on the storage plugin included in the packaged Jaeger v2 build; do not copy a backend block from another version without checking compatibility.

## 4. Activating Receivers, Processors, and Exporters in service.pipelines

`service.pipelines` describes the data processing paths. Each pipeline has a signal type and lists of components in processing order:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage]
```

The `traces` pipeline in this example has the following flow:

1. Receiver `otlp` ingests traces.
2. Processor `memory_limiter` protects the process's memory.
3. Processor `batch` groups spans into batches.
4. Exporter `jaeger_storage` writes traces to the `primary` backend.

The order of processors in the list is the execution order. When adding filtering, transformation, or sampling, place them in the right position and evaluate their impact. For instance, a filter that drops spans before tail sampling may leave the sampling policy without enough data to identify error traces.

Only components listed in a pipeline participate in that pipeline. If the configuration declares receiver `otlp` but `service.pipelines.traces.receivers` does not reference it, the receiver will not be used to ingest traces via this pipeline. If an exporter is declared but omitted from `exporters`, spans will not reach the backend through that pipeline.

A pipeline needs a receiver and exporter suited to its processing goal. Declaring only a receiver without a target exporter provides no complete path to send data out. Likewise, a processor does not ingest telemetry on its own unless placed in a pipeline.

## 5. Activating Extensions in service.extensions

Extensions are components that provide capabilities for the entire process or for another functional group. They are not wired into the receiver → processor → exporter chain as a span-processing step. Extensions are declared in the `extensions` section and activated via the `service.extensions` list.

Example illustrating Jaeger storage and query extensions:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Configure backend according to the supported storage plugin
  jaeger_query:
    storage:
      traces: primary

service:
  extensions: [jaeger_storage, jaeger_query]
```

In the example, the `jaeger_storage` extension registers the logical backend `primary`; `jaeger_query` is configured to read traces from that backend. The `service.extensions` list instructs the Collector to initialize these extensions when the service runs. If an extension is omitted from the list, merely declaring it at the top level does not mean the extension will be enabled.

For health check or profiling extensions, the same principle applies:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [health_check, pprof]
```

This example follows the Collector structure. Only use `health_check` or `pprof` if the component is present in the running Jaeger v2 build and the configuration fields match that version. Profiling endpoints should be restricted to trusted administrative scope; do not expose them broadly to untrusted networks.

One extension can provide resources needed by another component. For example, Jaeger Query must reference a storage backend to read traces. Therefore, verify both conditions: the extension is enabled and its backend references match the exporter.

## 6. Connecting Pipelines with Connectors

A connector is a component that links two pipelines. It is declared in the `connectors` section, while the connector ID is referenced in two places:

- As an exporter of the source pipeline.
- As a receiver of the target pipeline.

Conceptual example:

```yaml
connectors:
  example_connector:
    # Options depend on the specific connector

service:
  pipelines:
    traces/source:
      receivers: [otlp]
      processors: [batch]
      exporters: [example_connector]
    metrics/derived:
      receivers: [example_connector]
      processors: [batch]
      # prometheus must be declared in a separate exporters section
      exporters: [prometheus]
```

The example above only illustrates how to reference a connector across two pipelines and does not specify a particular connector available in Jaeger v2. An actual connector must support the corresponding output and input signal types and be packaged in the distribution. If a connector is declared but not referenced at both required ends, it will not produce the desired data flow.

There is no need to add a connector if the goal is simply to ingest OTLP and write traces to Jaeger storage. Start with a simple traces pipeline, and add a connector only when you need to convert or link data flows between pipelines.

## 7. Component Identifiers and Multiple Instances of the Same Type

A Collector may need multiple instances of the same component type—for example, two OTLP receivers listening on different addresses or ports. In that case, use a component ID with an instance name:

```yaml
receivers:
  otlp/public:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
  otlp/internal:
    protocols:
      grpc:
        endpoint: 127.0.0.1:14317

service:
  pipelines:
    traces:
      receivers: [otlp/public, otlp/internal]
      processors: [batch]
      exporters: [jaeger_storage]
```

In this case, `otlp/public` and `otlp/internal` are two different instances of the same `otlp` receiver type. Both are activated because both appear in the pipeline's receiver list. Instance names allow configuring multiple listeners without duplicate IDs.

Guidelines when naming IDs:

- The component type part must match a supported component builder.
- The instance name part must be consistent between declaration and reference.
- Do not declare two components with the same ID within a single section.
- Do not confuse component IDs with pipeline names; `traces` is the default pipeline by signal, while `traces/source` is a pipeline with an instance name.
- Instance names should reflect the role or data flow and should not contain secrets.

## 8. Complete Jaeger v2 Configuration Example

The following example combines receivers, processors, storage exporter, storage extension, query extension, and the `service` block. The backend configuration is left as a comment because it must be replaced with valid configuration for the chosen storage plugin.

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
    limit_percentage: 75
  batch:
    timeout: 1s

exporters:
  jaeger_storage:
    trace_storage: primary

extensions:
  jaeger_storage:
    backends:
      primary:
        # Replace with valid backend config for the distribution in use
  jaeger_query:
    storage:
      traces: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage]
```

This is a structural example for learning how to activate components, not a complete production configuration file. To run it, replace the backend section with valid configuration, verify that the exporter and extensions exist in the Jaeger binary/image, and check the configuration schema for the exact version. If the distribution uses a different storage backend or component IDs, adjust both declarations and references accordingly.

Points to cross-check in the example:

| Declaration | Activation Reference | Result |
| --- | --- | --- |
| `receivers.otlp` | `service.pipelines.traces.receivers` | Receives OTLP traces |
| `processors.memory_limiter` | `service.pipelines.traces.processors` | Protects pipeline memory |
| `processors.batch` | `service.pipelines.traces.processors` | Groups spans into batches |
| `exporters.jaeger_storage` | `service.pipelines.traces.exporters` | Writes traces to logical backend `primary` |
| `extensions.jaeger_storage` | `service.extensions` | Initializes storage backend |
| `extensions.jaeger_query` | `service.extensions` | Initializes query capability using backend `primary` |

## 9. Common Configuration Mistakes

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| App sends OTLP but receiver does not receive | Receiver declared but not in traces pipeline; wrong port or protocol | Check `service.pipelines.traces.receivers`, endpoint, and startup logs |
| Processor does not run | Processor ID not listed or misspelled | Compare `processors` section with `service.pipelines.traces.processors` list |
| Traces are not written | Exporter not activated or pipeline does not reference exporter | Check `service.pipelines.traces.exporters` and exporter errors |
| Storage extension fails to start | Extension missing from `service.extensions` or invalid backend config | Check extension ID, backend, and initialization logs |
| Query finds no data | Query extension not enabled or reads different backend than exporter | Compare `service.extensions` and logical backend names |
| Connector does not transfer data | Only wired at one end or incompatible signals | Verify connector is used as source pipeline exporter and target pipeline receiver |
| Collector reports non-existent component | Component not in binary/image or wrong ID type | Check distribution and supported component names |
| Valid configuration but component behaves unexpectedly | Pipeline has right signal type but component does not support it or order is wrong | Check capabilities and receiver/processor/exporter order |

A common source of confusion is declaring a component and forgetting to activate it. Check both parts of the configuration rather than just finding the component name in YAML. Another mistake is enabling an extension while forgetting to configure a dependent extension, such as the query extension pointing to a non-existent logical backend.

## 10. Configuration Verification Procedure

Before deploying a new configuration, check in order:

1. **Verify component availability.** Check that the Jaeger v2 binary/image in use contains the required receivers, processors, exporters, connectors, and extensions.
2. **Check declaration sections.** Ensure each component is in the right top-level section with version-valid configuration.
3. **Check component IDs.** Match the name at declaration with the name referenced in `service`.
4. **Check the traces pipeline.** Ensure receivers, processors, and exporters are wired in the right order and for the right signal type.
5. **Check extensions.** Ensure required extensions are listed in `service.extensions` and internal references are valid.
6. **Check connectors if present.** Ensure they connect the source pipeline's exporter to the target pipeline's receiver.
7. **Check backends.** Confirm that the storage exporter and query extension reference the intended logical backend.
8. **Start in a test environment.** Read startup logs to detect non-existent components, schema errors, wrong endpoints, or unavailable backends.
9. **Send a test trace.** Verify that the OTLP receiver receives data, the pipeline processes it, and the trace can be queried.
10. **Check errors and metrics.** Monitor spans in/out, export failures, queues, memory, and storage errors after configuration changes.

If the Jaeger v2 version provides a configuration check or validation command, use the exact command documented for that version. Do not assume that commands from a full OpenTelemetry Collector distribution are present in the Jaeger distribution. Static configuration checks also do not replace a test startup and sample trace submission, because some errors only appear when components connect to actual endpoints or backends.

## 11. Key Principles to Remember

- Top-level component declarations only define configuration; `service` determines which components actually run.
- Receivers, processors, and exporters must be wired into `service.pipelines` for the appropriate signal.
- Extensions must be activated in `service.extensions`.
- Connectors must be wired at the output of the source pipeline and the input of the target pipeline.
- Component IDs must match exactly between declaration and reference; multiple instances of the same type use IDs with a name after `/`.
- The storage exporter and query extension must point to the same logical backend so written traces can be found.
- Only use components actually included in the deployed Jaeger v2 distribution and verify schemas by version.

Once the distinction between declaration and activation is clear, operators can read a Jaeger v2 configuration along the telemetry path and quickly diagnose why a receiver is not ingesting data, a processor is not running, an exporter is not writing, or an extension is not starting. This forms the foundation for configuring OTLP pipelines, storage, and query in a verifiable way.
