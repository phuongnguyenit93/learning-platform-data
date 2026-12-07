# Core and Contrib Distributions and Which Components Actually Exist in the Binary

The OpenTelemetry Collector is assembled from multiple components such as receivers, processors, exporters, connectors, and extensions. YAML configuration only declares how to use components; it does not automatically download or install additional components into the Collector. A component only works if the running binary was compiled with that component included.

Therefore, when configuring the Collector, distinguish three concepts: **the repository containing component source code**, **the distribution packaging a set of components**, and **the actual binary deployed**. Names like `core`, `contrib`, or vendor names help identify origin/packaging scope, but what determines whether a configuration can run is the list of components compiled into the specific binary and version.

## 1. Repository, Distribution, and Binary Are Three Different Layers

| Concept | Meaning | Question to answer |
|---|---|---|
| Repository | Where Collector and component source code is developed | Where is the component developed and maintained? |
| Distribution | A Collector product assembled from a set of components | Which components did the publisher select? |
| Binary | The specific executable installed in an image or host | Does the exact running binary contain the required component? |

The `opentelemetry-collector` repository contains the core framework and core components. The `opentelemetry-collector-contrib` repository gathers many contributed components for integrating with diverse systems, data sources, and platforms. Distributions can pull components from one or more repositories, add vendor-specific components, and pick specific versions.

Do not assume that because a component exists in a repository, every distribution includes it. Nor should you assume every binary named "contrib" always has the exact same set of components: the set can change by release or by how the publisher builds it.

## 2. Core and Contrib Differ in Component Scope

Core focuses on the framework and foundational Collector components. Contrib extends integration capabilities with many different sources, formats, and platforms. Common components found in the Contrib ecosystem may include:

- `filelog` receiver to read logs from files.
- `hostmetrics` receiver to collect OS and host metrics.
- `k8sattributes` processor to enrich Kubernetes metadata.
- Receivers/exporters for specific products, protocols, or platforms.

These are common examples, not a guarantee that every Contrib or vendor build contains the same version of them. Components can be added, removed, change stability status, or change configuration across releases.

Foundational components like the OTLP receiver/exporter, batch processor, or memory limiter are usually present in popular distributions. However, in actual deployments you must still inspect the binary and release documentation; do not rely solely on a component name or a YAML example found online.

## 3. Types of Collector Components

The Collector organizes pipelines around the following component types:

| Type | Role | Examples |
|---|---|---|
| Receiver | Receive telemetry from applications or data sources | `otlp`, `filelog`, `hostmetrics` |
| Processor | Transform, filter, enrich, or regulate telemetry | `batch`, `memory_limiter`, `attributes`, `k8sattributes` |
| Exporter | Send telemetry to backends or other systems | `otlp`, `debug`, vendor exporters |
| Connector | Connect one pipeline to another, optionally transforming or generating new data streams | `forward`, specialized connectors |
| Extension | Provide auxiliary Collector capabilities outside normal pipeline data processing | `health_check`, `pprof`, `zpages` |

A Collector pipeline typically follows receiver → processors → exporter. A connector can act as an exporter in the source pipeline and a receiver in the destination pipeline. Extensions are declared under `extensions` and must be enabled in `service.extensions` to be used.

## 4. YAML Configuration Does Not Install Components

The example below declares an OTLP receiver, a batch processor, and an OTLP exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
```

This YAML only runs if the binary has the corresponding `otlp` receiver, `batch` processor, and `otlp` exporter components. If the binary lacks a component, the Collector typically reports an unrecognized component type error when reading the config or starting up.

Give different instances distinct names using the `type/name` syntax, for example `otlp/internal` or `otlp/edge`. The part before `/` is the component type that must exist in the binary; the part after is the instance name to configure multiple instances of the same type. Renaming an instance does not install a new component.

## 5. Contrib Component Example and Missing Component Errors

Suppose a configuration uses the `filelog` receiver:

```yaml
receivers:
  filelog/app:
    include:
      - /var/log/app/*.log

processors:
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    logs:
      receivers: [filelog/app]
      processors: [batch]
      exporters: [otlp]
```

If the running binary was not built with the `filelog` receiver, adding the `receivers.filelog/app` block to YAML does not make the component appear. The Collector will report that the component type is unsupported or that the corresponding factory cannot be found. The fix is to use a distribution that includes `filelog`, or build a custom distribution containing it.

Similarly, configuring the `k8sattributes` processor requires a binary with that processor; configuring the `hostmetrics` receiver requires a binary with that receiver. Applying Kubernetes manifests, mounting config files, or adding component names to YAML does not replace the binary build step.

## 6. Inspect the Exact Binary Being Deployed

Do not inspect only the config file. Inspect the actual executable in the container or on the host, because the image may use a different binary than your development machine.

Common inspection steps:

```bash
otelcol --version
otelcol components
```

If using a Contrib or vendor binary, replace `otelcol` with the exact executable name, such as `otelcol-contrib`. The `components` subcommand on supported versions lists the receivers, processors, exporters, connectors, and extensions compiled into that binary.

Information to verify:

1. The actual executable path in the entrypoint/container command.
2. The distribution name and version printed by the binary.
3. Whether the required component type appears in the list.
4. Whether the component is of the right kind: receiver, processor, exporter, connector, or extension.
5. Whether that component version supports the configuration fields being used.

If an image contains multiple executables, checking one binary does not prove the other has the same components. Run the command using the exact executable that the service launches.

## 7. Validate Configuration Using the Target Binary

After confirming the component exists in the binary, use that exact binary to validate the configuration. Collector versions that support the `validate` subcommand can run:

```bash
otelcol validate --config=/etc/otelcol/config.yaml
```

For another distribution, use the exact executable name:

```bash
otelcol-contrib validate --config=/etc/otelcol-contrib/config.yaml
```

Subcommands and CLI flags may vary by version or distribution. Check `--help` of the deployed binary if the command is unsupported. `validate` helps catch structural errors, nonexistent component types, or invalid config fields; it does not prove the backend endpoint is reachable or that pipelines process production data correctly.

After validating, run the Collector in a test environment using the exact target image and configuration. Check startup logs, health checks, receiver ingestion, and exporter output before rollout.

## 8. Components in the Binary Are Not Necessarily Enabled

A component may be compiled into the binary but remain inactive if not declared and referenced properly in the configuration.

For example:

- A receiver must be declared under `receivers` and referenced in a pipeline.
- A processor must be declared under `processors` and referenced in the right order in a pipeline.
- An exporter must be declared under `exporters` and referenced in a pipeline.
- An extension must be declared under `extensions` and enabled in `service.extensions`.
- A connector must be configured on both ends of the pipelines according to its type and function.

Therefore, distinguish "binary contains the component" from "component is configured and active." The `components` list only answers the first question.

## 9. Component Stability Levels and Lifecycle

Components can have different maturity statuses, such as alpha, beta, or stable. Stability can differ across traces, metrics, and logs even within the same component. A component may be stable for one signal while experimental for another.

Before using a component, check:

- The stability status of the exact signal and component in that release.
- Configuration changes or breaking changes between versions.
- Deprecation policies and replacement components if any.
- Release cadence and maintainability of the module.
- Security issues, dependencies, and source provenance.

Do not treat the Contrib label as a sign of low quality; nor assume a component in a popular distribution is automatically stable. Evaluate based on the specific component's status and documentation.

## 10. Choosing Core, Contrib, or a Custom Distribution

| Need | Suitable option to evaluate |
|---|---|
| Only receive OTLP and forward to a backend | Lean distribution with required OTLP and pipeline components |
| Read log files, collect host metrics, or enrich Kubernetes metadata | Distribution with corresponding receivers/processors, often found in Contrib |
| Integrate with a specific vendor backend or platform | Vendor-provided distribution or custom distribution with needed exporters |
| Reduce image size and dependency surface | Custom distribution containing only required components |
| Need a component missing from the current binary | Build a custom distribution or pick another binary containing that component |

Do not choose Contrib solely because it has many components. A larger binary brings more dependencies, update surface, and unnecessary components. Conversely, Core is unsuitable if the pipeline genuinely needs a receiver/processor only available in Contrib.

## 11. Building a Custom Distribution with OpenTelemetry Collector Builder

When prebuilt distributions do not match your needs, you can use the OpenTelemetry Collector Builder (OCB) to create a custom binary. The builder manifest lists the modules and component versions to bundle. Illustrative example:

```yaml
dist:
  name: otelcol-acme
  description: Collector for Acme platform telemetry
  output_path: ./_build
  otelcol_version: 0.x.y

receivers:
  - gomod: go.opentelemetry.io/collector/receiver/otlpreceiver v0.x.y
  - gomod: github.com/open-telemetry/opentelemetry-collector-contrib/receiver/filelogreceiver v0.x.y

processors:
  - gomod: go.opentelemetry.io/collector/processor/batchprocessor v0.x.y
  - gomod: go.opentelemetry.io/collector/processor/memorylimiterprocessor v0.x.y

exporters:
  - gomod: go.opentelemetry.io/collector/exporter/otlpexporter v0.x.y

extensions:
  - gomod: go.opentelemetry.io/collector/extension/healthcheckextension v0.x.y
```

`0.x.y` is a placeholder: replace it with actual compatible Collector and module versions. Modules within a distribution should be aligned to the same release line; do not arbitrarily mix components from different versions. The manifest structure and supported fields depend on the OCB version; use the schema matching your builder version.

After building:

1. Store the manifest in source control.
2. Build the binary in a reproducible pipeline.
3. Record the OCB version, Go toolchain, and module versions.
4. Run `--version` and `components` on the newly built binary.
5. Validate configs using that exact binary.
6. Scan dependencies and the image, and sign/attach provenance per release processes.
7. Test the pipeline before rollout.

A custom distribution reduces footprint and packages only necessary components, but the organization must own updating, building, testing, and releasing that binary.

## 12. Dependency and Security Governance

Each component compiled into the Collector can pull in its own dependencies. Hence, the component list is part of the software surface that must be managed.

- Only include components actually used in pipelines.
- Track release notes and security advisories for the Collector and component modules.
- Upgrade along tested release lines; avoid mixing incompatible modules.
- Pin versions and checksums/artifacts according to organizational build practices.
- Scan binaries/container images and maintain SBOMs if required.
- Restrict receiver exposure, authentication, and TLS at appropriate network boundaries.
- Do not leave the debug exporter or verbose logging enabled long-term in production without clear need and data controls.
- Verify which files, sockets, metadata, or credentials components can read at runtime.

Receivers or processors may need permissions to read log files, host metadata, or the Kubernetes API. Grant least-privilege permissions; do not run the Collector with elevated privileges just so one component can access data.

## 13. Troubleshooting Component Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `unknown type` or component factory not found | Component not compiled into the binary | Check `components`; pick another distribution or build a custom one |
| Config works on dev machine but fails in container | Environments use different binaries/distributions | Check executable, image tag, version, and component list inside container |
| Component appears in list but no data flows | Not referenced in a pipeline or receiver receives no input | Check `service.pipelines`, endpoint, and receiver logs |
| `unknown field` or config decode error | Component schema differs across versions or component type was mistaken | Consult docs for the exact release and validate with target binary |
| Extension fails to start | Declared but not enabled in `service.extensions`, or invalid config | Check both the extension block and the service section |
| Custom build dependency error | Incompatible module versions or invalid manifest schema | Align release, OCB version, and Go modules |
| Image size grows abnormally | Packaging too many components or dependencies | Audit manifest and remove unused components |
| Contrib component changes behavior after upgrade | Change in maturity, config, or dependencies | Read release notes, run config validation, and run integration tests |

## Pre-Deployment Checklist

- [ ] Identify the exact binary and distribution running in the target environment.
- [ ] Check version and component list using that exact executable.
- [ ] Confirm every needed receiver, processor, exporter, connector, and extension is in the binary.
- [ ] Distinguish components present in the binary from components configured/enabled.
- [ ] Check stability levels and release notes for each component.
- [ ] Do not infer binary capabilities solely from Core or Contrib naming.
- [ ] Validate YAML with the target binary/version.
- [ ] Test receivers, processors, exporters, and pipelines in the actual container image.
- [ ] If custom-built, store the manifest and pin compatible module versions.
- [ ] Manage dependencies, SBOMs, access permissions, and security updates.

Core and Contrib describe component origin/scope; a distribution is a packaged set of components; the binary itself determines what configuration can run. Inspect the component list and version of the exact executable, validate the configuration with that binary, and test the pipeline in the deployment image. When needed, a custom distribution via OCB lets you package precisely the receivers, processors, exporters, connectors, and extensions your system actually uses.
