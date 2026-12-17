# Loading Configuration with --config and Controlled Overrides with --set

Jaeger v2 uses YAML configuration in OpenTelemetry Collector format. The YAML file describes receivers, processors, exporters, connectors, extensions, and the `service` section that binds components into pipelines. At startup, Jaeger loads configuration using the `--config` flag. For a small per-environment adjustment or a quick test, component properties can be overridden using the `--set` flag.

These two approaches serve different needs. YAML is suited for describing the complete structure, storing in Git, and reviewing. `--set` is suited for a few scalar values that need to change at runtime. Combining them properly allows reusing a base configuration, adjusting endpoints per environment, and reducing nearly identical YAML files.

This lesson covers Jaeger v2 configuration file structure, loading one or more sources with `--config`, overriding properties with `--set`, environment variable interpolation, validating configuration, and handling common errors. The examples follow Jaeger v2.23; check the help output of your exact binary version before applying them in other environments.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of YAML in Jaeger v2 configuration.
- Distinguish component declaration from component activation in pipelines.
- Load a configuration file using `--config`.
- Merge shared and environment-specific configuration files.
- Override component properties using one or more `--set` flags.
- Use environment variables inside YAML following config provider syntax.
- Know when to use YAML, `--config`, or `--set`.
- Validate configuration and diagnose file loading, wrong component, endpoint, or precedence errors.

## 1. What Sections Make Up Jaeger v2 Configuration?

Jaeger v2 is built on OpenTelemetry Collector. The YAML file describes how telemetry flows through pipelines and extensions providing Jaeger-specific capabilities.

| YAML Section | Role |
|---|---|
| `receivers` | Declares trace ingestion endpoints, e.g., OTLP/gRPC and OTLP/HTTP |
| `processors` | Declares span processing such as batch, memory limiter, filter, or tail sampling |
| `exporters` | Declares where spans are sent, e.g., Jaeger storage exporter |
| `connectors` | Connects pipelines or generates telemetry streams from input data |
| `extensions` | Declares storage, query/UI, remote sampling, and health check |
| `service` | Activates extensions and wires receivers, processors, and exporters into pipelines |

Configuration follows two logical steps:

1. **Define components:** describe each component and its properties in its corresponding section.
2. **Activate components:** reference components in `service.extensions` or `service.pipelines`.

Simply declaring a receiver does not mean the receiver is automatically enabled. The receiver must appear in the traces pipeline. Likewise, declaring an extension is not enough to start it unless it is included in `service.extensions`.

```mermaid
flowchart LR
    A["OpenTelemetry Application"] -->|OTLP| B["Receiver"]
    B --> C["Processor chain"]
    C --> D["Exporter"]
    D --> E["Jaeger storage"]
    E --> F["Jaeger Query / UI"]
    G["YAML + --config"] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
    H["--set"] -.-> G
```

Storage configuration is shared between the write and read sides. The `jaeger_storage` extension registers backends; `jaeger_storage_exporter` writes spans to a registered backend; the `jaeger_query` extension reads from the same backend to serve the API and UI. Referenced backend names must be consistent.

## 2. Creating a YAML Configuration File

Create a `jaeger.yaml` file with the following contents. This is an all-in-one example using memory storage, OTLP receiver, and Query UI:

```yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: local_memory
    http:
      endpoint: 0.0.0.0:16686
    grpc:
      endpoint: 0.0.0.0:16685

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory
```

Key points:

- `service.extensions` enables the storage extension and query extension.
- `service.pipelines.traces` defines the flow: receive from `otlp`, process with `batch`, then write via `jaeger_storage_exporter`.
- `jaeger_storage.backends.local_memory` declares a memory backend limited to 100,000 traces.
- `jaeger_query.storage.traces` and `jaeger_storage_exporter.trace_storage` both reference the `local_memory` backend.
- The OTLP receiver opens port 4317 for gRPC and 4318 for HTTP.
- Query opens HTTP on 16686 and gRPC on 16685.

This configuration is for development or testing. Memory storage loses data when the process stops. For production, use an appropriate durable storage backend and add authentication, TLS, retention, monitoring, and resource limits.

### Loading the File with --config

From the directory containing the file, run in PowerShell:

```powershell
jaeger --config .\jaeger.yaml
```

On Linux or macOS:

```bash
jaeger --config ./jaeger.yaml
```

Jaeger loads the YAML and starts the components activated under `service`. If the file is valid, the process begins listening on the configured endpoints. Open `http://localhost:16686` to access the UI; send traces to `localhost:4317` or `localhost:4318` depending on the protocol.

When running in a container, the path after `--config` must be the path inside the container. PowerShell example:

```powershell
$configPath = (Resolve-Path .\jaeger.yaml).Path
docker run --rm --name jaeger -p 16686:16686 -p 16685:16685 -p 4317:4317 -p 4318:4318 --mount "type=bind,source=$configPath,target=/jaeger/jaeger.yaml,readonly" cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --config /jaeger/jaeger.yaml
```

The host file is mounted at `/jaeger/jaeger.yaml`. If the container reports file not found, check the source path, read permissions, and target path inside the container.

## 3. Loading Multiple Configuration Sources

Jaeger v2 supports repeating the `--config` flag to load multiple sources. This is useful when separating shared configuration from environment-specific configuration.

Example layout:

- `base.yaml`: shared receivers, processors, exporters, and pipelines.
- `storage.yaml`: backend and storage extension.
- `production.yaml`: endpoints, TLS, or production-specific settings.

Example command:

```bash
jaeger --config=file:base.yaml --config=file:storage.yaml --config=file:production.yaml
```

Each source may contain a full or partial configuration. The Collector resolves the sources and merges them into the final configuration. If the merged result lacks required components or a pipeline references an undeclared component, Jaeger will fail during validation or startup.

A configuration source can also reference another file via the config provider. For example, a YAML file can pull its exporters section from a separate file:

```yaml
exporters: ${file:exporters.yaml}
```

The referenced file's contents must match the structure expected at the insertion point. This composition is useful when a configuration group has a separate lifecycle or ownership boundary, though it increases the number of files to track and verify.

Split files along practical responsibility boundaries:

| File | Contents |
|---|---|
| `base.yaml` | Receivers, basic processors, and traces pipeline |
| `storage.yaml` | Storage extension and trace-writing exporter |
| `query.yaml` | Query extension, HTTP/gRPC endpoints, and UI |
| `environment.yaml` | Endpoints, TLS, and environment-dependent values |

Do not split files merely to create unnecessary configuration layers. A single readable file is often better when the configuration is small. When splitting files, keep clear naming conventions and document which source owns each component.

## 4. Overriding Properties with --set

`--set` lets you pass a component property from the command line. It provides a quick way to change a scalar value without editing YAML files.

Example using `--set` in Jaeger v2 to change the OTLP receiver's gRPC endpoint:

```bash
jaeger --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317
```

The example above can be used with the built-in all-in-one configuration embedded in the binary. Jaeger loads the default configuration and applies the endpoint override provided.

If you already have a YAML file, combine both:

```bash
jaeger --config=jaeger.yaml --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317
```

Multiple `--set` flags can be passed to change multiple properties:

```bash
jaeger --config=jaeger.yaml --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
```

Each flag represents a property path and value pair. When both a configuration file and `--set` are supplied, the override value takes precedence over the loaded configuration.

### --set Modifies Properties, Not Pipeline Structure

Distinguish changing values from adding components:

- Changing an already-declared receiver's endpoint: suitable for `--set`.
- Changing an already-declared batch processor's timeout: suitable for `--set`.
- Adding a new receiver: must declare the receiver in YAML and add it to the pipeline.
- Adding a new processor: must declare the processor and place it in `service.pipelines.traces.processors`.
- Adding an extension: must declare the extension and include it in `service.extensions`.

If a component does not yet exist in the effective configuration, `--set` cannot automatically construct the entire structure and activate it. Jaeger's CLI help describes `--set` as a way to set component configuration properties; the component must already exist in the configuration.

### Practical Limitations

`--set` suits a few simple values such as endpoints, timeouts, or count limits. For complex nested structures, long lists, multi-field TLS configs, multi-rule processors, or a new pipeline, use YAML.

Avoid using `--set` to pass passwords, tokens, or private keys. Command-line values can appear in shell history, process lists, or management logs. Use Secrets, permission-restricted files, or an appropriate secret provider mechanism.

## 5. Precedence Order and Effective Configuration

When Jaeger starts, the final configuration can be assembled from:

1. The built-in default configuration embedded in the binary when running in default all-in-one mode.
2. One or more sources specified via `--config`.
3. Overrides passed via `--set`.

`--set` is merged after `--config` sources have been resolved and merged, so it overrides specific properties. When using multiple configuration files, check the merge rules of the Collector version bundled with Jaeger; do not assume all lists and maps are replaced identically.

For example, a base file sets the gRPC endpoint to `localhost:4317`, an environment file sets it to `jaeger-collector:4317`, and `--set` sets it to `0.0.0.0:4317`. The final override value is the command-line value if the property path is valid and the component exists in the effective configuration.

| Source | Purpose | When to Use |
|---|---|---|
| Built-in default | Quick all-in-one run | Demos, local development |
| `--config` | Declare complete structure | Deployments requiring clear config management |
| Multiple `--config` | Separate shared and environment configs | When separate ownership or lifecycles exist |
| `--set` | Override specific properties at runtime | Testing, changing endpoints or scalar parameters |

Avoid layering multiple overrides for the same property without a clear reason. When a value can come from YAML, environment variables, and `--set`, operators need to know which source holds final authority.

## 6. Environment Variable Interpolation in YAML

Jaeger v2 does not read environment variables for backend configuration the way Jaeger v1 did. However, Jaeger v2 YAML supports referencing environment variables via the config provider.

Example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"
```

The syntax `${env:JAEGER_LISTEN_HOST:-localhost}` means: if `JAEGER_LISTEN_HOST` is set, use its value; if unset, use `localhost`.

In PowerShell:

```powershell
$env:JAEGER_LISTEN_HOST = "127.0.0.1"
jaeger --config .\jaeger.yaml
```

In a container needing external connections, endpoints typically must bind to an appropriate interface, e.g., setting `JAEGER_LISTEN_HOST=0.0.0.0`. Only bind `0.0.0.0` when networks and firewalls are configured to restrict source access; do not inadvertently expose ingestion endpoints to public networks.

Also distinguish two variable groups:

- **Variables referenced in YAML:** explicitly declared via `${env:...}`; Jaeger resolves them when loading configuration.
- **OpenTelemetry Go SDK environment variables:** variables such as `OTEL_EXPORTER_OTLP_ENDPOINT` control behavior of the SDK used internally by the Jaeger process.

Do not assume that Jaeger v1 configuration environment variables continue to work in Jaeger v2. When migrating from v1 to v2, move settings into YAML and keep only environment variables with documented support mechanisms.

## 7. Example: One Base File, Two Environments

Suppose an operations team needs the same traces pipeline for local and staging. Receiver, processor, exporter, and storage structure remain unchanged; only bind endpoints and some parameters change.

File `base.yaml`:

```yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 50000
  jaeger_query:
    storage:
      traces: local_memory
    http:
      endpoint: localhost:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: localhost:4317
      http:
        endpoint: localhost:4318

processors:
  batch:
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory
```

Locally, run the file directly:

```powershell
jaeger --config .\base.yaml
```

In staging, merge the base file with an environment file:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

extensions:
  jaeger_query:
    http:
      endpoint: 0.0.0.0:16686
```

Save this configuration as `staging.yaml`, then run:

```bash
jaeger --config=file:base.yaml --config=file:staging.yaml
```

If you only need to change endpoints for a single run without creating a separate file, use `--set`:

```bash
jaeger --config=base.yaml --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
```

This example illustrates configuration organization, not a recommendation to use memory storage for production staging. If staging must preserve traces across restarts or serve multiple testing teams, use a durable backend and appropriate access controls.

## 8. Validating and Inspecting Loaded Configuration

Before running in shared environments, verify the files and effective configuration.

### Checking Syntax and Components

Jaeger v2 provides a `validate` subcommand to check configuration without starting the collector:

```powershell
jaeger validate --config .\jaeger.yaml
```

If the configuration is invalid, read the error to identify the faulty component or property. Common errors include:

- Component type is missing from the Jaeger build.
- Pipeline references an undeclared receiver, processor, or exporter.
- Extension is declared but not activated in `service.extensions`.
- Receiver or exporter configuration does not match schema.
- Query and exporter reference different storage backend names.
- Configuration file is mounted at the wrong path or lacks read permissions.

To inspect components included in the binary, run:

```powershell
jaeger components
```

This command is helpful when copying configurations from examples using a different distribution. A Collector component present in full OpenTelemetry Collector builds is not necessarily packaged in the Jaeger binary.

### Inspecting Effective Configuration

Jaeger provides a `print-config` command to print the resolved configuration. Depending on version and feature gates, `otelcol.printInitialConfig` may need to be enabled. This is an inspection utility; OpenTelemetry docs mark printing final configuration as an experimental feature, so confirm the syntax of your current binary.

Reference example:

```bash
jaeger print-config --feature-gates=otelcol.printInitialConfig --config=file:jaeger.yaml
```

By default, sensitive fields are redacted. Never share unredacted configurations containing secrets in tickets, logs, or public docs. If the binary reports an unknown feature gate, check `jaeger print-config --help` and version-specific documentation.

### Pre-Startup Verification Procedure

1. Verify paths and read permissions for all `--config` files.
2. Confirm components exist in the Jaeger binary via `jaeger components`.
3. Confirm each receiver, processor, and exporter is declared and activated in the right pipeline.
4. Confirm extensions are activated in `service.extensions`.
5. Run `jaeger validate` using the exact same configuration sources as the real run.
6. Cross-check endpoints, TLS, storage backends, and environment variables.
7. Start Jaeger, read logs, and send a test trace.
8. Search for the trace in Query/UI to confirm the path from receiver to storage works.

When using `--set`, validate using that exact set of flags. A YAML file can be valid while an override sets a malformed value or unbindable endpoint.

## 9. Diagnosing Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Jaeger reports file not found | Host path or container mount path is wrong | Check path after `--config` in the process's filesystem |
| YAML parse error | Invalid indentation, quotes, or data type | Inspect reported line and rerun `jaeger validate` |
| Unknown component | Component not packaged in Jaeger binary or misspelled name | Run `jaeger components`, verify name and version |
| Receiver does not open port | Receiver not activated in pipeline or wrong endpoint | Check `service.pipelines.traces.receivers` and receiver endpoint |
| Query UI does not work | Query extension not activated or wrong HTTP endpoint | Check `service.extensions`, `jaeger_query.http.endpoint`, and port mapping |
| Traces missing after ingest | Exporter and Query use different backends | Compare `trace_storage` with `jaeger_query.storage.traces` |
| Override has no effect | Wrong property path, component missing, or overridden by another source | Check `--help`, base config, and `--config`/`--set` order |
| Override creates invalid config | Wrong value type or complex structure unsuitable for `--set` | Move change to YAML and run validate |
| Env var value stays at default | Variable not set in process environment or wrong provider syntax | Check `$env:NAME`, `${env:NAME:-default}` syntax, and launch method |
| File changed but behavior unchanged | Process still uses previously loaded config | Check process command line and restart per deployment procedure |

### Example Error from an Unactivated Component

A file has a receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
```

but no `service.pipelines.traces` referencing `otlp`. The receiver is defined yet does not participate in a pipeline, so applications cannot send traces through that pipeline.

The minimal configuration must include:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Similarly, if `jaeger_query` is declared yet omitted from `service.extensions`, Query/UI will not start. Always inspect both declaration and activation sections.

## 10. Managing Configuration in Git and Deployment Environments

Jaeger configuration directly governs ingesting, filtering, storing, and querying traces. Treat YAML as operational source code:

- Store configuration files in version control.
- Use reviews to inspect changes to endpoints, sampling, filters, storage, and TLS.
- Do not commit passwords, tokens, or private keys.
- Separate shared configuration from environment-specific parts when splitting files genuinely improves maintainability.
- Run validate in CI before releasing configuration.
- Record the Jaeger image tag and version corresponding to the YAML file.
- Verify the effective configuration after merging sources and overrides.
- Deploy environment by environment, monitoring ingest errors and queryability after changes.
- Keep a rollback plan for both configuration files and images if a change causes disruption.

In Kubernetes, store non-secret YAML in a ConfigMap and mount it into the container. Credentials and certificates belong in Secrets or a secret provider. The container must be launched with `--config` pointing to the exact mount path. When endpoints vary by environment, use environment variables referenced in YAML or scalar `--set` overrides; standardize on one convention so operators can easily trace where values come from.

Pipeline configuration changes can drop data in subtle ways. For example, adding a filter can drop spans; changing sampling can reduce trace volume; changing a backend name can make Query read an empty store. Before and after rollout, send an identifiable test request to confirm receiver, exporter, storage, and query all work together.

## 11. Hands-on Exercise

Follow these steps to verify the difference between YAML and `--set`:

**Step 1 — Create the base configuration.** Save the configuration from section 2 into `jaeger.yaml`. Keep the gRPC endpoint as `0.0.0.0:4317`.

**Step 2 — Validate.**

```powershell
jaeger validate --config .\jaeger.yaml
```

Fix any errors until the configuration is valid.

**Step 3 — Run with the file.**

```powershell
jaeger --config .\jaeger.yaml
```

Open the UI at `http://localhost:16686`.

**Step 4 — Test overriding the endpoint.** Stop the process and rerun with a different endpoint, e.g., port 14317:

```powershell
jaeger --config .\jaeger.yaml --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:14317
```

For clients to connect, map or open port 14317 if running in a container. When running the binary on the host, confirm that port is not occupied by another process.

**Step 5 — Verify behavior.** Use an OTLP/gRPC application to send to the new endpoint. If the application still sends to 4317, it will not reach the receiver changed to 14317. This confirms the override changed the value in the running configuration.

**Step 6 — Compare with YAML.** Remove the `--set` flag, change the endpoint in YAML, and rerun. Both approaches yield the same result when using the exact same property and value.

**Step 7 — Restore.** Stop the process, remove the test override, and rerun the base configuration. Send a test trace and confirm it appears in the UI.

Expected outcome: you know which file defines the structure, which flag changes runtime values, and how to verify the value actually used.

## 12. Operational Checklist

- [ ] YAML configuration matches Jaeger v2/OpenTelemetry Collector format.
- [ ] Components are declared and activated in the right `service` sections.
- [ ] `--config` points to an existing, readable file.
- [ ] Multiple config sources merge intentionally without leaving incomplete configs.
- [ ] `--set` is used only for specific, simple, verified properties.
- [ ] Overrides are not expected to add receivers, processors, exporters, or pipelines automatically.
- [ ] Environment variables are referenced using provider syntax in YAML.
- [ ] Jaeger v1 configuration environment variables are not mistakenly used for Jaeger v2.
- [ ] Secrets are never written to Git, command lines, or logs.
- [ ] `jaeger validate` passes on the effective configuration.
- [ ] Storage exporter and Query extension reference the same backend.
- [ ] OTLP and Query endpoints are verified from the proper network namespace.
- [ ] A test request is sent after configuration changes.
- [ ] Matching binary/image version and rollback plan are in place.

## Conclusion

Jaeger v2 uses YAML to describe pipeline structure and extensions; `--config` loads one or more configuration sources, while `--set` overrides a component property after configuration resolution. Keeping structure in YAML and using overrides for small values keeps configuration easy to review, reuse, and verify. To prevent elusive bugs, always verify components are activated in `service`, validate the effective configuration with the exact binary version, and send a test trace after every change.

## References

- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2.23 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
