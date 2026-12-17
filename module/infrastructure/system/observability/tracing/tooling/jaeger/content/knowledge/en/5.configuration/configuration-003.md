# type/name Identifiers and Using Multiple Configurations for the Same Component Type

Jaeger v2 uses an architecture based on OpenTelemetry Collector. Collector configuration is organized around components such as receivers, processors, exporters, connectors, and extensions. Each component has an identifier so the system knows which component type to instantiate and which pipeline will use that instance.

In a real system, you may need multiple OTLP receivers of the same type listening on different ports, multiple exporters of the same type sending to different destinations, or multiple batch processors with different batch sizes and timeouts. The `type/name` syntax allows declaring separate configurations for the same component type. Understanding types, names, and how pipelines reference components keeps Jaeger v2 configuration clear, extensible, and safe from accidentally sharing a single instance across flows that need separate handling.

## 1. Component IDs Consisting of type and name

In OpenTelemetry Collector configuration, a component ID typically has the form:

```text
type[/name]
```

- `type` identifies the component type and the factory used to create it, such as `otlp`, `batch`, `memory_limiter`, `kafka`, or `jaeger_storage_exporter`.
- `name` is an optional identifier segment used to distinguish multiple instances of the same type, such as `otlp/public`, `otlp/private`, `batch/short`, or `otlp/archive`.
- If there is no name, the ID consists only of the type, such as `otlp` or `batch`. In that case, the configuration declares the default instance of that component type.

The name after `/` is an identifier label chosen by the configurator. It does not automatically change component behavior, nor does it automatically choose a port, endpoint, storage, or sampling policy. Actual behavior is determined by the configuration block beneath the ID.

Example of two receivers with the same OTLP type:

```yaml
receivers:
  otlp/public:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

  otlp/internal:
    protocols:
      grpc:
        endpoint: 0.0.0.0:5317
```

Here, `otlp/public` and `otlp/internal` both have the `otlp` type, but they are two separate component IDs. The first receiver enables both gRPC and HTTP on common ports; the second enables only gRPC on another internal port. The `public` and `internal` suffixes help readers recognize intent, while `endpoint` determines the actual listening address.

## 2. Distinguishing Component Type, Component ID, and Pipeline ID

These three concepts are related but not synonymous:

| Concept | Example | Meaning |
|---|---|---|
| Component type | `otlp`, `batch`, `jaeger_storage_exporter` | Component type that the Collector build must support |
| Component ID | `otlp/public`, `batch/fast`, `jaeger_storage_exporter/primary` | A specific configuration/instance of a component type |
| Pipeline ID | `traces/public`, `traces/archive` | A processing flow for the traces signal with an optional name |

In `receivers`, `processors`, `exporters`, `connectors`, and `extensions`, the YAML key is the component ID. In `service.pipelines`, the key is the pipeline ID. A pipeline ID starts with a signal type such as `traces`, `metrics`, or `logs`; the optional name part distinguishes multiple pipelines for the same signal.

For example, `otlp/public` is a receiver ID. `traces/public` is a pipeline ID. Both may use the word `public` for readability, but there is no automatic relationship based on that name. The pipeline must reference the receiver using its exact component ID in the `receivers` list.

## 3. Declaring Multiple Components of the Same Type

### Multiple Receivers of the Same Type

Multiple receivers of the same type are useful when accepting traffic from different client groups or protocols. For example, a public endpoint can receive OTLP gRPC and HTTP, while an internal endpoint only receives gRPC from a private network.

```yaml
receivers:
  otlp/public:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

  otlp/internal:
    protocols:
      grpc:
        endpoint: 0.0.0.0:5317
```

The two receivers can be placed into two separate pipelines to apply different processors, sampling, or exporters. If both endpoints are published on the same host or Pod, ensure the ports do not conflict and network policies allow the proper connection sources.

### Multiple Processors of the Same Type

A processor type can have multiple configurations. For example, two batch processors using different timeouts and batch sizes:

```yaml
processors:
  batch/interactive:
    timeout: 1s
    send_batch_size: 512

  batch/bulk:
    timeout: 5s
    send_batch_size: 2048
```

The names `interactive` and `bulk` only describe intent. The `timeout` and `send_batch_size` parameters govern the actual batching behavior. Processors are attached to a pipeline by their exact ID in the declared processing order.

### Multiple Exporters of the Same Type

Multiple exporters of the same type allow sending data to different destinations or with different authentication settings:

```yaml
exporters:
  otlp/primary:
    endpoint: collector-primary:4317
    tls:
      insecure: false

  otlp/secondary:
    endpoint: collector-secondary:4317
    tls:
      insecure: false
```

Both exporters have type `otlp`, but have separate endpoints. One pipeline can reference both exporters if fan-out to multiple destinations is needed. When doing so, account for the fact that the same trace will be sent to both destinations, increasing network and storage costs, as well as the security policy of each destination.

## 4. Pipelines Reference Components by Full ID

Declaring a component in a top-level section does not mean the component will run automatically. The component must be referenced in the appropriate `service.pipelines` or `service.extensions`. The reference name must match the declared component ID exactly.

Example:

```yaml
receivers:
  otlp/public:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
  otlp/internal:
    protocols:
      grpc:
        endpoint: 0.0.0.0:5317

processors:
  memory_limiter/common:
    check_interval: 1s
    limit_mib: 1024
  batch/interactive:
    timeout: 1s
    send_batch_size: 512
  batch/bulk:
    timeout: 5s
    send_batch_size: 2048

exporters:
  jaeger_storage_exporter/primary:
    trace_storage: primary

service:
  pipelines:
    traces/public:
      receivers: [otlp/public]
      processors: [memory_limiter/common, batch/interactive]
      exporters: [jaeger_storage_exporter/primary]

    traces/internal:
      receivers: [otlp/internal]
      processors: [memory_limiter/common, batch/bulk]
      exporters: [jaeger_storage_exporter/primary]
```

This is an example illustrating how to name IDs and wire pipelines. The `primary` storage backend must be declared using the storage extension/configuration compatible with the Jaeger v2 build in use; this example is not a complete production configuration file. Verify that `jaeger_storage_exporter` and the other components are present in the specific binary/image.

In the example, two pipelines receive traces from two different receivers and use two different batch processors. Both reference `memory_limiter/common` and `jaeger_storage_exporter/primary`. Sharing an ID reflects the intent to share the same component instance/configuration across those pipelines. If separate behavior or state is needed, declare separate IDs, such as `memory_limiter/public` and `memory_limiter/internal`.

## 5. When to Share an ID vs. Use Separate IDs?

There are two common organizational approaches:

| Need | How to Configure | Example |
|---|---|---|
| Multiple pipelines need the same configuration/instance | Declare one ID and reference it in multiple pipelines | `memory_limiter/common` |
| Each flow needs independent settings | Declare multiple IDs of the same type, each with its own parameters | `batch/interactive`, `batch/bulk` |
| Need to send data to multiple destinations | Declare multiple exporters of the same type and reference the required IDs | `otlp/primary`, `otlp/secondary` |
| Need to ingest on multiple endpoints | Declare multiple receivers of the same type, each with its own endpoint | `otlp/public`, `otlp/internal` |

Sharing an ID reduces configuration duplication and lets pipelines share one definition. However, do not share an instance merely because two components have the same type. A stateful processor or a component holding internal resources can exhibit shared behavior when the same instance is used across multiple pipelines. If isolation is needed for policies, buffers, or lifecycles, create separate IDs and check how the component manages state.

Conversely, declaring multiple IDs does not add extra capability if the configurations are identical and there is no need to isolate flows. Each instance may consume additional memory, sockets, connection pools, or other resources. Split only when there is a clear operational goal.

## 6. Applying This to Jaeger v2 Storage

Jaeger v2 uses OpenTelemetry Collector components to receive, process, and export traces. Storage is configured via the Jaeger storage extension; the exporter references the storage backend by backend name. These are two distinct identifier layers:

- `jaeger_storage` is the extension component declared in `extensions` and enabled in `service.extensions`.
- A backend name such as `primary` is a key inside the storage extension's configuration.
- `jaeger_storage_exporter/primary` is the exporter ID; the `trace_storage: primary` field points the exporter to the backend named `primary`.

Conceptual example:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Supported backend configuration, e.g., chosen storage backend.
      archive:
        # Archive backend configuration if supported by the build and backend.

exporters:
  jaeger_storage_exporter/primary:
    trace_storage: primary

  jaeger_storage_exporter/archive:
    trace_storage: archive

service:
  extensions: [jaeger_storage]
  pipelines:
    traces/live:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter/primary, jaeger_storage_exporter/archive]
```

The snippet above illustrates separating the exporter ID from the backend name; the backend blocks are intentionally left blank because their detailed structure depends on the storage engine. If defining multiple exporters to write the same data to multiple backends, evaluate retention policies, cost, access permissions, and query capabilities of each backend. Do not assume the name `archive` automatically establishes a long-term retention policy.

## 7. Component Types Must Exist in the Build

A syntactically valid identifier does not guarantee that the component type exists in the binary. OpenTelemetry Collector can be packaged in various distributions. Jaeger v2 also includes its own components for storage and query integration. A configuration containing `kafka`, `someprocessor`, or an optional exporter will fail to start if the image in use does not include the corresponding factory.

When needing to use a new component:

1. Identify the exact type name from the component documentation for that version.
2. Check whether the Jaeger v2 distribution in use bundles that component.
3. Check the configuration schema for that exact version; valid field names and values may vary.
4. Create a component ID with a purpose-clear name if multiple instances are needed.
5. Reference the exact ID in the pipeline or extension list.
6. Start in a test environment and inspect configuration errors before broad deployment.

You cannot add a component simply by inventing a type name in YAML. If the component is absent from the binary, select an appropriate distribution or build an image containing the required component following the project's process.

## 8. Naming for Maintainable Configurations

Component names should describe role, flow, or target destination. A consistent convention lets operators read the configuration without having to infer purpose from endpoints:

| Component Type | Example ID | Meaning |
|---|---|---|
| Receiver | `otlp/public` | Endpoint receiving from public clients |
| Receiver | `otlp/internal` | Endpoint receiving from internal network |
| Processor | `batch/interactive` | Batching for interactive flow |
| Processor | `batch/bulk` | Batching for high-volume flow |
| Exporter | `otlp/primary` | Sends to primary collector |
| Exporter | `otlp/secondary` | Sends to secondary collector |
| Storage exporter | `jaeger_storage_exporter/primary` | Writes to primary storage backend |

Guidelines:

- Use short, meaningful names that are consistent across environments.
- Avoid generic names like `one`, `two`, or `test2` when they do not explain the role.
- Do not embed ports or secrets in the name; configuration values belong in dedicated fields.
- Do not reuse one name for two different purposes just to keep the file short.
- Keep IDs identical between declaration and reference; check for typos and underscores.
- When renaming an ID, update all pipeline and extension references using that ID.

## 9. Common Configuration Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Pipeline reports receiver/exporter not found | Pipeline references wrong or missing name | Compare component ID at declaration with pipeline list |
| Two configurations of the same type overwrite or conflict | Duplicate YAML key/component ID used | Give each configuration a distinct name, e.g., `otlp/public` and `otlp/internal` |
| Unsupported component type | Binary lacks the corresponding factory | Check Jaeger v2/Collector distribution and version |
| Pipeline receives on wrong endpoint | Intended receiver ID differs from used ID or endpoint setting is wrong | Check receiver ID and that specific instance's endpoint |
| Two pipelines unexpectedly share behavior | Both reference the same shared component ID | Create separate IDs when independent parameters or state are required |
| Data is sent to multiple destinations | Pipeline lists multiple exporters | Verify fan-out is intentional and account for cost/retention |
| Exporter does not write to right backend | Confused exporter ID with backend name | Verify `trace_storage` points to the backend key inside the extension |
| Pipeline does not run even though component is declared | Component not referenced in `service` | Add the ID to the appropriate `service.pipelines` or `service.extensions` |

When encountering startup errors, read the Collector/Jaeger configuration message first. Errors such as missing components, invalid IDs, missing references, or schema field mismatches usually appear as soon as configuration is loaded. Avoid changing multiple names at once, as it makes it hard to identify which reference caused the failure.

## 10. Workflow for Building Multi-Instance Configurations

A safe workflow for adding multiple configurations of the same type:

1. Identify the isolation requirement: endpoint, protocol, batch policy, export destination, or storage policy.
2. Select a component type included in the Jaeger v2 distribution.
3. Assign a component ID using `type/name`; ensure the name describes the role.
4. Declare each ID exactly once with its complete configuration.
5. Reference the exact ID in the corresponding pipeline.
6. Check processor order and exporter list; verify fan-out if multiple destinations exist.
7. Check extension/backend references, especially when the Jaeger storage exporter uses a backend name.
8. Load the configuration in a test environment, inspect startup logs, and send test traces to each receiver.
9. Query traces in Jaeger to verify data reaches the intended storage and is not duplicated unintentionally.
10. Monitor CPU, memory, connections, queues, and dropped spans after putting the configuration into service.

## 11. Summary

OpenTelemetry Collector component IDs follow the format `type[/name]`. The type selects the component kind; the name distinguishes multiple configurations/instances of the same type. A pipeline ID is a separate identifier for a traces, metrics, or logs flow. Declaring a component does not automatically run it: pipelines and service extensions must reference the exact ID.

In Jaeger v2, this naming pattern helps organize multiple OTLP receivers, batch processors, exporters, and storage exporters. Share an ID when you want to share a component instance; create separate IDs when you need independent endpoints, parameters, or state. Always verify that components exist in the build, distinguish exporter IDs from storage backend names, and validate all references before deployment.
