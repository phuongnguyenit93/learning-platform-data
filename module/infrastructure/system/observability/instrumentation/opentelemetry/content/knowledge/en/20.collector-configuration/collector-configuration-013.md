# Validating Configuration, Unsupported Components, and Startup Errors

The OpenTelemetry Collector is configured using components such as receivers, processors, exporters, connectors, and extensions. A YAML file can be syntactically valid yet still fail to start if the running distribution does not include a declared component, a component ID is misreferenced, configuration options mismatch the version, or an endpoint fails to bind. Therefore, configuration validation must cover multiple layers: syntax, schema/components, pipeline wiring, environment configuration, and actual runtime startup.

In Java/Spring Boot applications, Collector failures often prevent telemetry from being ingested or exported even while the application keeps running. Distinguish static configuration errors from runtime errors such as port already in use, DNS resolution failure, unreadable certificates, backend connection refusal, or full queues. The `validate` command catches many configuration mistakes before deployment, but it does not replace connectivity checks and log inspection when the Collector actually runs.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, chapter Collector Configuration. It guides you through checking config files, identifying components available in a distribution, handling unsupported components, understanding component IDs and pipeline references, managing version differences, diagnosing startup errors, and verifying telemetry end-to-end.

## 1. Layers of Collector Configuration Validation

A Collector configuration can fail at several stages. Pinpointing the exact error layer helps choose the right check.

| Layer | What to verify | Error examples |
|---|---|---|
| YAML syntax | Indentation, colons, data types, quoting | YAML parse error |
| Configuration structure | Top-level sections and allowed fields | Unknown field or section |
| Component availability | Whether the distribution compiles that component | Unknown type / component not found |
| Component schema | Fields and values match the component version | Invalid enum, missing required field |
| Component identity | Declared ID matches referenced ID | Pipeline references undefined component |
| Signal pipeline | Receiver/processor/exporter support the declared signal | Component does not support signal |
| Environment/config provider | Environment variables and files resolve properly | Empty endpoint, missing file |
| Runtime startup | Ports, files, certificates, permissions, DNS | Address already in use, permission denied |
| Runtime delivery | Downstream and backend connectivity | Timeout, TLS handshake, export failure |

An effective workflow checks from top to bottom. If YAML fails to parse, do not investigate TLS yet. If a component does not exist in the binary, changing endpoints will not fix the error.

## 2. Configuration File Structure and Component IDs

Collector configuration typically contains top-level sections such as:

- `receivers`
- `processors`
- `exporters`
- `connectors`
- `extensions`
- `service`

Component sections define instances. The `service` section enables extensions and declares which components pipelines use.

Example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  debug:
    verbosity: basic

extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

In this example, `otlp`, `batch`, `debug`, and `health_check` are component IDs. An ID consists of the component type and optionally an instance name in the form `type/name`.

Example with two instances of the same receiver type:

~~~yaml
receivers:
  otlp/edge:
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
      receivers: [otlp/edge, otlp/internal]
      processors: [batch]
      exporters: [debug]
~~~

Pipelines must reference the exact declared IDs. If `otlp/edge` is declared while the pipeline uses `otlp`, the Collector does not automatically assume the two IDs are equivalent.

### 2.1 Declaring a Component Does Not Mean It Is Active

Receivers, processors, exporters, and connectors are only used when referenced in a pipeline. Extensions must be declared under `extensions` and enabled in `service.extensions`.

An extension present in the file yet omitted from `service.extensions` may not be started. Conversely, a pipeline referencing an undeclared component renders the configuration invalid.

### 2.2 Each Pipeline Is Tied to One Signal

The Collector has pipelines for `traces`, `metrics`, and `logs`. Each pipeline needs receivers, processors, and exporters compatible with that signal.

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp, prometheus]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
~~~

The exporter IDs in the example must be declared in the `exporters` section. You cannot reference a nonexistent exporter or a component that does not support the pipeline's signal. Some components support multiple signals; verify component capabilities in the exact distribution and version.

## 3. Distribution Determines Component Support

Not every OpenTelemetry Collector build contains the same set of components. Common distributions can differ in the receivers, processors, exporters, connectors, and extensions compiled into the binary.

For example:

- The Core distribution includes a foundational set of components.
- The Contrib distribution adds many community-maintained components.
- Vendor or custom distributions may package only a curated subset of components.
- An organization-built Collector contains only the components declared in its manifest/build configuration.

A config file can work on a development machine using Contrib yet fail when deployed to a production image using Core. This is a common cause of unsupported-component errors.

### 3.1 Checking the Binary and Component List

Before editing configs, identify the exact running binary:

~~~bash
otelcol --version
otelcol --help
otelcol components
~~~

With the Contrib binary:

~~~bash
otelcol-contrib --version
otelcol-contrib --help
otelcol-contrib components
~~~

Binary names depend on the distribution. Some images use different executables or paths. Inspect using the actual binary inside the production image/container, not just the binary on your laptop.

The `components` command lists components compiled into the distribution. If the command or subcommand differs in a specific version, check `--help` of that binary.

### 3.2 Handling Nonexistent Components

Suppose a configuration declares:

~~~yaml
receivers:
  jaeger:
    protocols:
      grpc:
        endpoint: 0.0.0.0:14250
~~~

If the binary does not include the Jaeger receiver, the Collector may report an unrecognized component type or missing factory. There are three options:

1. Choose a distribution that includes the required component.
2. Build a custom distribution containing that component.
3. Switch to another protocol/component supported by the data source, such as OTLP if the application can emit OTLP.

Do not rename the component to a different ID to "try it out." Component IDs do not install missing components into the binary.

### 3.3 Distinguishing Type and Instance Name

In `otlp/edge`, the type is `otlp` and `edge` is the instance name. Instance names help configure multiple instances of the same type; they are not arbitrary package or plugin names.

If the type is missing from the distribution, adding a suffix after a slash does not make the component appear. For example, `jaeger/custom` still requires the Jaeger receiver to be compiled into the binary.

## 4. Collector Versions and Component Schemas

A configuration valid in one version may no longer be valid in another. Components can:

- Add new fields.
- Change defaults.
- Be marked deprecated.
- Be renamed or replaced.
- Be removed from a distribution.
- Change stability level or require a feature gate.

Therefore, pin image/binary versions and test configurations against the exact version to be deployed.

### 4.1 Do Not Use the `latest` Tag as a Validation Baseline

If production runs a specific image version while testing uses `latest`, a passing validation does not guarantee the production config is valid. Pin versions, for example:

~~~yaml
image: otel/opentelemetry-collector-contrib:0.x.y
~~~

Replace `0.x.y` with the chosen version and manage it in deployment manifests. When upgrading versions, re-validate configs and review release notes/component stability for that distribution.

### 4.2 Deprecated and Removed Components

A deprecated component may continue working in some versions with warnings and a removal schedule. A component that has been removed or dropped from the distribution will cause configuration loading to fail.

When you see a deprecation warning:

1. Identify the replacement component.
2. Compare semantics and configuration fields.
3. Migrate the config in a test environment.
4. Confirm telemetry output remains equivalent.
5. Upgrade versions only after the pipeline is verified.

Do not swap components purely by similar names; two processors can behave differently.

### 4.3 Feature Gates

Some features or components may depend on feature gates in specific versions. If logs ask to enable/disable a feature gate, check the exact gate name, default state, and impact scope in documentation for the running version.

Do not toggle feature gates en masse in production just to silence errors. Feature gates can alter semantics, stability, or runtime behavior. Record enabled gates in deployment configs and test after changes.

## 5. Validating Configuration Before Startup

The Collector provides a `validate` command to check configuration files with the corresponding binary.

~~~bash
otelcol validate --config=/etc/otelcol/config.yaml
~~~

With Contrib:

~~~bash
otelcol-contrib validate --config=/etc/otelcol-contrib/config.yaml
~~~

In containers, validate using the exact image and mount paths matching the runtime environment:

~~~bash
docker run --rm \
  -v "$PWD/config.yaml:/etc/otelcol-contrib/config.yaml:ro" \
  otel/opentelemetry-collector-contrib:<version> \
  validate --config=/etc/otelcol-contrib/config.yaml
~~~

Replace `<version>` with a pinned tag. Binary names and image entrypoints may vary by distribution; check instructions for the image in use.

### 5.1 What Does `validate` Confirm?

`validate` helps catch errors such as:

- Unparseable files.
- Component types missing from the binary.
- Invalid component config per the version's schema/factory.
- Referenced component IDs that are undeclared.
- Misconfigured pipelines or extensions.

However, `validate` does not prove that:

- Ports can bind on the host when the service starts.
- Certificates/keys exist inside the container runtime and are readable.
- DNS or backend endpoints are reachable.
- Authentication tokens are valid.
- Backends accept data.
- Queues and memory are sufficient under real load.

After `validate`, still run the Collector in a production-like environment and verify readiness, logs, metrics, and exports.

### 5.2 Validating in PowerShell

On Windows, run the corresponding binary as follows:

~~~powershell
& .\otelcol-contrib.exe validate --config .\config.yaml
if ($LASTEXITCODE -ne 0) {
    throw "Collector configuration validation failed"
}
~~~

Executable and config paths must match the working directory. If validating via a container, use matching volume mounts and container-side paths.

## 6. Checking Configuration and Environment Variables

The Collector supports substituting environment variables in configs using environment provider syntax. Example:

~~~yaml
exporters:
  otlp:
    endpoint: ${env:OTEL_BACKEND_ENDPOINT}
    headers:
      Authorization: ${env:OTEL_BACKEND_AUTH}
~~~

Variables must be present in the Collector process environment. A missing or empty variable can make an endpoint/header invalid or prevent the exporter from initializing.

### 6.1 Checking Variables Before Startup

PowerShell example:

~~~powershell
if ([string]::IsNullOrWhiteSpace($env:OTEL_BACKEND_ENDPOINT)) {
    throw "OTEL_BACKEND_ENDPOINT is required"
}
if ([string]::IsNullOrWhiteSpace($env:OTEL_BACKEND_AUTH)) {
    throw "OTEL_BACKEND_AUTH is required"
}
~~~

Linux shell example:

~~~bash
: "${OTEL_BACKEND_ENDPOINT:?OTEL_BACKEND_ENDPOINT is required}"
: "${OTEL_BACKEND_AUTH:?OTEL_BACKEND_AUTH is required}"
~~~

Do not print secret values to consoles or logs for verification. Only verify that variables exist and have the required format.

### 6.2 Watch Out for Quoting and YAML Types

Values such as ports, booleans, durations, and endpoints must match the data types required by components. YAML may interpret certain unquoted strings as booleans or numbers. When a value is a string, quote it explicitly if there is any risk of the parser interpreting it differently.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"

processors:
  batch:
    timeout: 5s
    send_batch_size: 512
~~~

Do not use arbitrary duration strings; check types and formats supported by the component.

## 7. Common YAML and Structural Errors

### 7.1 Incorrect Indentation

YAML uses spaces to denote structure. Keys at the same level must align:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
~~~

If `grpc` is indented at the same level as `protocols`, the structure fails to match the receiver schema. Use spaces instead of tabs and keep indentation consistent.

### 7.2 Wrong Data Types

Invalid example:

~~~yaml
processors:
  batch:
    send_batch_size: "five hundred"
~~~

If a field requires an integer, a text string is invalid. Use the type required by the schema:

~~~yaml
processors:
  batch:
    send_batch_size: 500
~~~

### 7.3 Component Declared but Unreferenced by Pipeline

A receiver may exist under `receivers` yet not be used in any pipeline. In that case, the Collector does not ingest signals through that receiver.

Conversely, a pipeline referencing a nonexistent ID breaks the configuration. Cross-check both sides:

~~~yaml
receivers:
  otlp/edge:
    protocols:
      grpc:

service:
  pipelines:
    traces:
      receivers: [otlp/edge]
      processors: [batch]
      exporters: [debug]
~~~

### 7.4 Extension Not Enabled

Extensions must be declared and listed under `service`:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
~~~

If `service.extensions` is forgotten, the extension does not start even though its configuration section exists.

## 8. Unsupported Component Errors and Reading Error Messages

Error messages typically identify an unrecognized type or field. Read both the component ID and configuration location.

| Message pattern | Possible meaning | Next check |
|---|---|---|
| `unknown type` | Type missing from binary or misspelled | Check `components` and distribution |
| `failed to create component` | Factory exists, but config fails to instantiate | Read detailed error and schema/version |
| `unknown field` | Field unsupported in this version/component | Check version-specific config reference |
| `component not found` | Pipeline/extension references undeclared ID | Match IDs across sections and `service` |
| `unsupported signal` | Component does not support traces/metrics/logs used | Check component capabilities |
| `deprecated component` | Component still works, but replacement is advised | Plan migration |
| `feature gate disabled` | Feature requires a disabled gate | Check gate name and version |

Do not skip the beginning of logs. The Collector may log the exact component error before printing a generic message saying the service failed to start.

## 9. Runtime Startup Errors

Once configuration is parsed and components are created, the Collector must start receivers, extensions, exporters, and pipelines. Certain errors only appear at this stage.

### 9.1 Port Already in Use

For example, a receiver tries to bind port 4317 while another process is already listening:

~~~text
listen tcp 0.0.0.0:4317: bind: address already in use
~~~

Inspect which process holds the port, avoid running two Collectors binding the same endpoint, or choose another port and update the application's exporter endpoint.

PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 4317 -State Listen
~~~

Linux:

~~~bash
ss -ltnp | grep 4317
~~~

### 9.2 Inappropriate Bind Address

If the Collector binds `127.0.0.1` inside a container, applications in other containers cannot connect. If binding `0.0.0.0`, the endpoint opens on all interfaces in that network namespace; enforce network policies and firewalls.

Do not fix connectivity errors by opening all ports to the Internet. Bind and publish endpoints only within the scope needed by sources.

### 9.3 Files and Permissions

Exporters or extensions may need to read CAs, certificates, private keys, config files, tokens, or log files. A file existing on the host does not mean it is mounted inside the container.

Check:

- Path inside the container.
- Volume mounts.
- User/group under which the Collector process runs.
- File read permissions.
- Whether file format is valid.
- Whether the certificate matches the private key.

Permission errors should be fixed via proper ownership/modes or mount policies; do not unconditionally run the Collector as `root` just to bypass errors.

### 9.4 DNS and Downstream Connectivity

An exporter can initialize cleanly yet fail to connect to the backend when sending data. Check DNS, routing, ports, TLS, authentication, and proxies. Some exporters connect lazily, so errors surface only when the first batch arrives.

Distinguish:

- Startup failure: Collector cannot start a component/service.
- Export failure: Collector runs, but fails to send data downstream.
- Receiver failure: Collector runs, but receives no data from sources.
- Pipeline drop: data is ingested, but dropped by a processor or policy.

## 10. Checking Readiness and Health

The `health_check` extension can provide an endpoint for orchestrators or load balancers to probe the Collector. Example:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
~~~

A readiness/health endpoint only confirms the status implemented by that extension. It does not necessarily prove every exporter is connected or the backend is receiving telemetry.

Combine:

- Process/extension health checks.
- Collector internal metrics.
- Receiver/exporter logs.
- A test telemetry flow through the pipeline.
- Data verification at the backend.

Do not treat an HTTP 200 from the health endpoint as sole proof that telemetry is being fully exported.

## 11. Step-by-Step Diagnosis When the Collector Fails to Start

Use the following workflow to isolate the issue:

1. Record image tag, binary name, and version.
2. Read logs from the top down to the first error line.
3. Run `--version`, `--help`, and `components` on the exact binary.
4. Run `validate` with the exact config and exact environment.
5. Check component types, instance IDs, and pipeline references.
6. Verify fields are compatible with the component version.
7. Check environment variables, config providers, and file mounts.
8. Start in a test environment and observe bind/listener errors.
9. Check TLS, certificates, permissions, and DNS.
10. Send test telemetry and check receivers, processors, and exporters.
11. Confirm the backend receives the right signals.
12. Document the root cause and fixed config for reproducibility.

~~~mermaid
flowchart TD
    A["Collector fails to start"] --> B["Check version and binary"]
    B --> C["Validate config"]
    C --> D{"Validate PASS?"}
    D -->|No| E["Fix YAML / component / pipeline"]
    E --> C
    D -->|Yes| F["Start in test environment"]
    F --> G{"Runtime startup PASS?"}
    G -->|No| H["Check port / file / TLS / permissions"]
    H --> F
    G -->|Yes| I["Send test telemetry"]
    I --> J{"Backend receives data?"}
    J -->|No| K["Check receiver / processor / exporter"]
    K --> I
    J -->|Yes| L["Record verified configuration"]
~~~

## 12. Minimal Configuration Example for Testing

The configuration below uses an OTLP receiver, `batch` processor, `debug` exporter, and `health_check` extension. This is a local test configuration; before production use, review bind addresses, TLS, authentication, and backend exporters.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch:

exporters:
  debug:
    verbosity: basic

extensions:
  health_check:
    endpoint: 127.0.0.1:13133

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Run `validate` with the exact binary:

~~~bash
otelcol validate --config=./collector.yaml
~~~

After validation succeeds, run the Collector with the same configuration file. Check the health endpoint, send a test trace/metric/log, and observe debug output. When using containers, ensure applications can reach the receiver endpoint; loopback binding only works when clients run inside the same network namespace.

## 13. Distinguishing Configuration Errors from Data Errors

Not every missing telemetry case in the backend means the config file is broken.

| Observation | Likelihood | What to check |
|---|---|---|
| Collector exits immediately | Parse, component, or startup error | Startup logs and `validate` |
| Collector runs, receiver receives nothing | Source wrong endpoint/protocol or network | Receiver logs/metrics and client exporter |
| Receiver ingests, processor drops | Filter, sampling, or memory limiter | Processor config and internal metrics |
| Processor processes, exporter fails | DNS/TLS/auth/backend/timeout | Exporter logs and queue metrics |
| Only one signal missing | Signal pipeline undeclared or receiver lacks signal support | Check `traces`/`metrics`/`logs` pipelines |
| Fails only after version upgrade | Schema, component, or default changed | Pin version, diff config, and release notes |
| Fails only in container | Mounts, bind, DNS, or permissions differ from local | Inspect inside the container |
| Validate PASS yet startup fails | Runtime resource or listener conflict | Startup logs, ports, and file permissions |

A pipeline may receive traces normally yet have no logs because the `logs` pipeline was never declared. Do not assume the OTLP exporter is broken if only one signal is missing data.

## 14. Managing Configuration Across Environments

Development, staging, and production usually have different endpoints, credentials, TLS, and sampling policies. Keep pipeline structure consistent while supplying environment-specific values via environment variables or config providers.

Example:

~~~yaml
exporters:
  otlp:
    endpoint: ${env:OTEL_BACKEND_ENDPOINT}
    headers:
      Authorization: ${env:OTEL_BACKEND_AUTH}
    tls:
      ca_file: /etc/otel/certs/ca.crt
~~~

Do not commit credentials. Use a secret manager, Kubernetes Secrets, or platform secret tooling. Verify file read permissions and environment variables inside the exact container runtime.

### 14.1 Pin Versions and Roll Out Safely

When upgrading the Collector:

- Keep the current image tag for rollback.
- Validate configs with the new version's binary.
- Check deprecated/removed components.
- Run smoke tests in staging.
- Compare internal metrics and telemetry output.
- Roll out in instance groups if the architecture permits.
- Monitor startup errors, export failures, and dropped data.

Do not upgrade Collector versions, exporter protocols, and schemas across all pipelines simultaneously without a dedicated test plan; changing many variables at once makes root-causing incidents difficult.

## 15. Pre-Deployment Checklist

### Binary and Components
- [ ] Exact distribution and version.
- [ ] Component types exist in the binary.
- [ ] Component IDs are neither misspelled nor duplicated.
- [ ] No removed components used.
- [ ] Replacement plans exist for deprecated components.
- [ ] Feature gates verified per version.

### Configuration
- [ ] YAML parses and validates cleanly.
- [ ] Receivers, processors, and exporters are declared.
- [ ] Pipelines reference exact IDs.
- [ ] Each signal has an appropriate pipeline.
- [ ] Extensions are enabled in `service.extensions`.
- [ ] Environment variables and config files resolve cleanly.
- [ ] Secrets are excluded from source control.

### Runtime
- [ ] Ports are free (not already in use).
- [ ] Bind addresses match network topology.
- [ ] Certificates/keys and mounted files are readable.
- [ ] DNS and downstream endpoints are reachable.
- [ ] Health/readiness endpoints work.
- [ ] Internal metrics and logs are observable.

### End-to-End
- [ ] Java/Spring Boot exporter sends the right OTLP protocol.
- [ ] Collector ingests required traces, metrics, and logs.
- [ ] Processors do not drop data unintentionally.
- [ ] Exporter delivers to the backend.
- [ ] Backend displays Resource and signals accurately.
- [ ] Rollback version/config prepared.

Validating Collector configurations requires verifying the YAML file, component availability in the distribution, version-specific schemas, component IDs, pipeline references, and runtime conditions together. The `validate` command catches config mistakes before startup, while startup checks and smoke tests confirm ports, files, TLS, networking, and backends actually work. Keeping versions and environment configs explicit enables operations teams to quickly distinguish unsupported-component errors from connectivity or pipeline data issues.
