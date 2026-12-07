# Environment Variables, Configuration Sources, and Effective Loaded Values

The OpenTelemetry Collector loads configuration from one or more sources, merges configuration fragments, and substitutes values referenced from the runtime environment. As a result, a YAML file seen in a repository is not necessarily the exact configuration the running process uses. Final values also depend on the startup command, source ordering, container or pod environment variables, and when the Collector was started.

In a Java/Spring Boot system, distinguish two configuration groups: environment variables intended for the OpenTelemetry SDK/Java Agent inside the JVM, and variables read by the Collector when resolving its own configuration. Both groups can share similar names, such as `OTEL_EXPORTER_OTLP_ENDPOINT`, yet they do not control each other automatically. The Collector only uses an environment variable when its configuration references that variable or a specific component supports reading it.

This lesson explains Collector configuration sources, config providers, merging multiple files, environment variable substitution syntax, injecting values via shell/Docker/Kubernetes/systemd, secret management, distinguishing application config from Collector config, and a workflow to verify the effective loaded values.

## Configuration Layers in a Single Run

A Collector process typically receives configuration across these layers:

1. **Startup command:** specifies the binary, CLI flags, and one or more config URIs.
2. **Config sources:** local files, environment providers, or other providers supported by the binary.
3. **Config merging:** multiple configuration fragments are combined into one logical configuration.
4. **Environment variable substitution:** expressions such as `${env:OTEL_EXPORTER_OTLP_ENDPOINT}` are resolved from the process environment.
5. **Decoding and component validation:** the Collector parses the config into receivers, processors, exporters, extensions, and pipelines.
6. **Runtime initialization:** components are instantiated and started using the resolved configuration.

~~~mermaid
flowchart TD
    A["Command line / entrypoint"] --> B["Config locations"]
    C["File YAML"] --> D["Resolve and merge"]
    E["Environment variables"] --> D
    F["Other config providers"] --> D
    B --> D
    D --> G["Expand env references"]
    G --> H["Decode and validate component config"]
    H --> I["Collector runtime"]
    I --> J["Receivers / processors / exporters"]
~~~

Remember that environment variables do not automatically override arbitrary YAML fields. The Collector only substitutes declared references or uses variables via component-specific mechanisms. A variable present in a container yet unreferenced in the configuration may have zero effect on the Collector.

## Configuration Sources and Config Providers

The Collector supports loading configuration from config locations. The most common is a YAML file:

~~~bash
otelcol-contrib --config=file:/etc/otelcol/config.yaml
~~~

Depending on the binary and distribution, other config providers may be packaged—for example, providers reading from environment variables or HTTP/HTTPS. A provider resolves a config source; not every binary ships the same set of providers. Verify provider availability in the deployed Collector distribution and version before using it.

Common sources:

| Source | Example | Purpose |
|---|---|---|
| File | `file:/etc/otelcol/config.yaml` | Primary configuration managed as a deployment artifact |
| Environment provider | `env:OTEL_COLLECTOR_CONFIG` | Load configuration content from an env var if supported |
| HTTP/HTTPS provider | `https://config.example.net/otel.yaml` | Load configuration from a config service if packaged |
| Mounted files | `/etc/otelcol/conf.d/extra.yaml` | Split config fragments by environment or component group |

Do not pick a provider from an online example without checking the running Collector binary. Some providers only exist in specific distributions or require extra extensions.

## Merging Multiple Configuration Files

The Collector accepts multiple `--config` flags. This helps separate base config, environment overrides, and pipeline-specific files:

~~~bash
otelcol-contrib \
  --config=file:/etc/otelcol/base.yaml \
  --config=file:/etc/otelcol/environment.yaml \
  --config=file:/etc/otelcol/exporters.yaml
~~~

Sources are loaded and merged in the order specified. When the same scalar/key appears in multiple sources, values from later sources can override earlier ones. Nested maps are merged structurally; list handling and specialized fields should be verified with actual configurations and the target binary's `validate` command.

Base file example:

~~~yaml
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
  otlphttp/primary:
    endpoint: http://otel-collector:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/primary]
~~~

An environment file can override a scalar value in an already-declared exporter:

~~~yaml
exporters:
  otlphttp/primary:
    endpoint: https://telemetry.example.net
~~~

Avoid splitting configuration across too many files if operators cannot tell which file owns a field. Name files by responsibility, document loading order in manifests or service units, and test the final merged configuration.

## Environment Variable Substitution in Collector YAML

To read environment variables from the Collector process, use the `env` provider syntax:

~~~yaml
exporters:
  otlphttp/primary:
    endpoint: ${env:OTEL_COLLECTOR_EXPORT_ENDPOINT}
    headers:
      Authorization: ${env:OTEL_COLLECTOR_AUTH_HEADER}
~~~

In this example, the Collector reads the values of both variables when resolving the config. If a required variable is unset, the Collector cannot resolve a valid config value and typically fails during config resolution or component initialization. If a variable exists but is empty or malformed, validation or component connection may fail.

Only fields written with substitution expressions are replaced. For example:

~~~yaml
service:
  telemetry:
    logs:
      level: info
~~~

The `level` field above has a static value. A variable named `OTEL_COLLECTOR_LOG_LEVEL` will not replace this value unless an explicit reference is written:

~~~yaml
service:
  telemetry:
    logs:
      level: ${env:OTEL_COLLECTOR_LOG_LEVEL}
~~~

### Variables with Default Values

Some versions/config providers support default-value expressions when a variable is unset. Common syntax in supporting environments is:

~~~yaml
endpoint: ${env:OTEL_COLLECTOR_ENDPOINT:-http://otel-collector:4317}
~~~

Verify default-value syntax against your config provider and Collector version. When unsure, set variables explicitly in the deployment environment and let the Collector fail if required variables are missing. Do not rely on hidden defaults for production endpoints.

## Environment Variables Are Strings and Configuration Data Types

Environment variables are supplied as strings. When substituted into YAML, the result must still match the data type expected by the component:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: ${env:OTEL_GRPC_ENDPOINT}

processors:
  batch:
    timeout: ${env:OTEL_BATCH_TIMEOUT}
    send_batch_size: ${env:OTEL_BATCH_SIZE}
~~~

This example assumes environment variables hold valid values such as `0.0.0.0:4317`, `5s`, and `1024`. Duration values must follow syntax accepted by the component; numeric values must parse as appropriate numeric types. Adding quotes may force YAML to keep values as strings, so check field schemas and validate after substitution.

Do not reuse one variable across multiple fields with different types or meanings just to reduce variable count. Variable names should indicate component and purpose, such as `OTEL_BATCH_TIMEOUT` or `OTEL_OTLP_GRPC_ENDPOINT`.

## Distinguishing Collector Variables from JVM `OTEL_*` Variables

In a Java/Spring Boot and Collector setup, there are typically two independent processes:

- The JVM running the application, potentially loading the OpenTelemetry Java Agent or SDK autoconfigure.
- The Collector running as a sidecar, daemon, or separate deployment.

`OTEL_*` variables can be read directly by the Java Agent/SDK to configure Resource, samplers, propagators, and exporters. The Collector does not automatically inherit all configuration semantics of the Java Agent.

| Variable | When read by JVM Java Agent/SDK | When read by Collector |
|---|---|---|
| `OTEL_SERVICE_NAME` | Sets `service.name` for app-emitted telemetry | Takes effect only if Collector config references it or a component explicitly supports it |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Configures SDK exporter endpoint | Does not automatically change Collector exporter endpoint |
| `OTEL_TRACES_EXPORTER` | Selects SDK/autoconfigure traces exporter | Does not automatically enable/disable Collector traces pipeline |
| `OTEL_METRICS_EXPORTER` | Selects SDK/autoconfigure metrics exporter | Does not automatically enable/disable Collector metrics pipeline |
| `OTEL_LOGS_EXPORTER` | Selects SDK logs exporter if LogRecord source exists | Does not automatically create log receivers or appenders in Collector |

If the JVM and Collector run in the same container, both processes may see some of the same environment variables, yet each process only interprets them according to its own configuration. Using a distinct prefix for Collector-specific variables, such as `OTEL_COLLECTOR_*`, avoids confusion with standard OpenTelemetry SDK variables.

## Configuring from Shell and Service Managers

When running manually on Linux, export variables before starting:

~~~bash
export OTEL_COLLECTOR_EXPORT_ENDPOINT=https://telemetry.example.net
export OTEL_COLLECTOR_AUTH_HEADER='Bearer token-from-secret-store'

otelcol-contrib --config=file:/etc/otelcol/config.yaml
~~~

Variables exist only in the environment of the process launched from that shell and its child processes. Opening another terminal or editing profile files does not alter the environment of an already-running Collector.

With `systemd`, variables can be declared in `Environment` or `EnvironmentFile` inside the service unit:

~~~ini
[Service]
EnvironmentFile=/etc/otelcol/collector.env
ExecStart=/usr/bin/otelcol-contrib --config=file:/etc/otelcol/config.yaml
Restart=on-failure
~~~

An `EnvironmentFile` requires restricted read permissions if it contains credentials. After editing a unit or environment file, `systemd` must reload unit configurations and restart the process to pick up the new environment.

## Docker and Docker Compose

Docker can pass variables into a container via `environment` or `env_file`:

~~~yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:<pinned-version>
    command:
      - --config=file:/etc/otelcol/config.yaml
    environment:
      OTEL_COLLECTOR_EXPORT_ENDPOINT: https://telemetry.example.net
    env_file:
      - collector.env
    volumes:
      - ./collector.yaml:/etc/otelcol/config.yaml:ro
~~~

In Compose, `${VAR}` expressions in the compose file are usually expanded by Compose from the invoking shell environment or `.env` file. By contrast, `${env:VAR}` inside Collector YAML is resolved by the Collector from the container's environment when the process starts. These are two different times and two different mechanisms.

Values used to render Compose do not automatically become container environment variables. To make a variable visible to the Collector, pass it via `environment` or `env_file`. If the same name appears in both, service `environment` takes precedence over `env_file`; the `-e` flag in `docker compose run` overrides for one-off containers. You can run `docker compose config` to inspect the rendered configuration, but redact sensitive values before saving or sharing output.

Example `collector.yaml`:

~~~yaml
exporters:
  otlphttp/primary:
    endpoint: ${env:OTEL_COLLECTOR_EXPORT_ENDPOINT}
~~~

Placing a variable only in Compose's `.env` file without passing it into the container via `environment` or `env_file` leaves it invisible to the Collector. Inspect the rendered Compose config and the container's environment without printing secret values to the screen.

## Kubernetes: ConfigMap, Secret, and Pod Environment

In Kubernetes, ConfigMaps fit non-secret configs such as internal endpoints, ports, or batch timeouts. Secrets fit tokens, certificates, and private keys. They can be injected as environment variables or mounted as files:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: otel-collector-config
data:
  collector.yaml: |
    exporters:
      otlphttp/primary:
        endpoint: ${env:OTEL_COLLECTOR_EXPORT_ENDPOINT}
        headers:
          Authorization: ${env:OTEL_COLLECTOR_AUTH_HEADER}
    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [batch]
          exporters: [otlphttp/primary]
~~~

A Deployment can inject variables:

~~~yaml
env:
  - name: OTEL_COLLECTOR_EXPORT_ENDPOINT
    value: https://telemetry.example.net
  - name: OTEL_COLLECTOR_AUTH_HEADER
    valueFrom:
      secretKeyRef:
        name: otel-exporter-auth
        key: authorization
~~~

When using Helm, check `values`, rendered templates, created ConfigMaps/Secrets, and the final Pod spec. Values in `values.yaml` are not necessarily final if the chart applies defaults, helper templates, or overrides from `helm upgrade`.

If the same variable name is set via `envFrom` and an explicit container `env` entry, the explicit `env` value takes precedence. Inspect the Pod spec after admission/controllers have applied configs; input manifests may differ from the running Pod if the deployment rolled out a new revision.

Container environment variables are frozen when the container is created. Updating a ConfigMap/Secret injected as environment variables does not automatically update the running process's environment; a Pod rollout/recreation is required. If mounted as files, volume contents may update per Kubernetes mechanics, yet the Collector does not necessarily auto-reload configurations. Only rely on reload if your Collector version and deployment explicitly support it.

Do not run `kubectl get secret -o yaml` or `printenv` to dump raw secrets into logs or tickets. When verifying, only check that variables exist and are non-empty; never print tokens or private keys.

## Managing Secrets and Sensitive Values

Environment variables are convenient, yet they are not a secret vault. Values can leak via process inspection, crash dumps, diagnostic bundles, shell history, or startup logs if printed. For credentials:

- Use a secret manager or properly secured Kubernetes Secrets.
- Restrict file read permissions and Secret access.
- Prefer file mounts if the component supports credential/certificate file paths.
- If environment variables are unavoidable, inject them at runtime and never store values in repositories or images.
- Do not echo variables, enable shell tracing, or log resolved configs containing secrets.
- Design rotation and rollouts so the Collector picks up new credentials.

Collector configs can reference environment variables for headers, yet successful substitution does not prove secrets are protected. Security also depends on how secrets are stored, transmitted, mounted, and process permissions.

## Which Values Are Actually Loaded?

To find final values, trace from the actual running command:

1. Identify the exact Collector binary, version, and running process/container/pod.
2. Read `command/args` to see every `--config` argument and its order.
3. Identify the config provider for each URI.
4. Read the exact files mounted or supplied to the process.
5. List environment variable names referenced in the config; confirm variables exist without printing secrets.
6. Resolve `env` provider expressions and check data types after substitution.
7. Look for keys declared across multiple sources and determine which value wins per merge order.
8. Run `validate` using the exact binary and config arguments.
9. Start the Collector in an equivalent environment and inspect startup logs, component status, receivers/exporters, and test telemetry.

Do not infer effective configuration from a single YAML file in a repository. An old Pod might still run a previous image or ConfigMap revision; a service unit might use a different `EnvironmentFile`; a variable exported on the host might not be passed into the container.

## Validating Configuration Before Deployment

With Collector distributions providing the `validate` command, validate using the exact binary:

~~~bash
otelcol-contrib validate \
  --config=file:/etc/otelcol/base.yaml \
  --config=file:/etc/otelcol/production.yaml
~~~

The `validate` command catches structural errors, nonexistent components, and certain invalid values. Run it in the same environment containing the required variables and files; if a referenced variable is missing, validation can fail. Validation does not prove backend endpoints are reachable or credentials have write permissions.

After validation:

- Start a canary Collector with the exact command/args.
- Inspect startup logs and component warnings.
- Send a test trace/metric/log.
- Confirm the receiver ingests and the exporter delivers successfully.
- Monitor export errors, queue size, refused spans/metrics/log records, and memory.
- Confirm the backend receives data with expected Resource and signals.

Do not enable overly verbose debug logging in production just to inspect the entire resolved configuration; that can leak secrets and generate massive logs. If you must check a variable, only print set/unset status or a verified non-sensitive value.

## End-to-End Configuration Trace Example

Collector YAML:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: ${env:OTEL_COLLECTOR_GRPC_LISTEN}

processors:
  batch:
    timeout: ${env:OTEL_COLLECTOR_BATCH_TIMEOUT}

exporters:
  otlphttp/primary:
    endpoint: ${env:OTEL_COLLECTOR_EXPORT_ENDPOINT}
    headers:
      Authorization: ${env:OTEL_COLLECTOR_AUTH_HEADER}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/primary]
~~~

Collector environment:

~~~bash
OTEL_COLLECTOR_GRPC_LISTEN=0.0.0.0:4317
OTEL_COLLECTOR_BATCH_TIMEOUT=5s
OTEL_COLLECTOR_EXPORT_ENDPOINT=https://telemetry.example.net
OTEL_COLLECTOR_AUTH_HEADER=Bearer-token-from-secret
~~~

At startup, the Collector substitutes references with environment values and decodes receiver, processor, and exporter configs. If the endpoint variable is missing, the config cannot resolve. If `timeout` does not match a duration format accepted by the batch processor, validation or component initialization errors out. If the token is wrong, the config may validate fine yet the exporter gets authentication errors when sending data.

This example illustrates three distinct error classes: missing variables are config resolution errors; wrong types/formats are validation or initialization errors; invalid credentials are runtime errors when connecting to backends. Diagnosing the right layer avoids editing the wrong file or variable.

## Troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Collector reports variable not found | Variable not passed into process/container or misspelled name | Check variable name and existence inside the exact process |
| Endpoint empty even though host exported variable | Variable only exists in another shell or wasn't passed into container | Check Compose `environment`, Pod `env`, or systemd `EnvironmentFile` |
| YAML edited but runtime unchanged | Collector reads a different file or process wasn't restarted | Check `--config` arguments and process start time |
| Values overridden by another file | Multiple `--config` flags merged in order | Check all config locations and duplicate keys |
| Duration/number value rejected | String variable malformed or improperly quoted | Check field type and post-substitution value |
| `OTEL_EXPORTER_OTLP_ENDPOINT` does not change Collector exporter | Collector YAML does not reference that variable | Add appropriate `env` provider reference or update exporter config |
| JVM sends data but Collector fails to export onward | Two processes have separate configs and endpoints | Check JVM SDK exporter and Collector exporter separately |
| Old secret still used after rotation | Pod/process not recreated or mounted file not reloaded | Check rollout and supported reload behavior |
| Validation passes yet backend rejects | Auth/TLS/network or backend permissions invalid | Check runtime exporter errors and credentials |
| Config provider unrecognized | Provider missing from Collector distribution | Check components/providers in the running binary |

## Effective Configuration Control Checklist

- Record the Collector binary, version, and command line.
- List all `--config` flags in exact order.
- Confirm providers exist in the Collector distribution.
- Separate base configuration and environment configuration with clear ownership.
- Use `${env:VAR}` for fields that genuinely need values from the environment.
- Verify required variables exist and are non-empty.
- Verify data types and formats for durations, numbers, booleans, and endpoints.
- Do not confuse JVM Java Agent/SDK `OTEL_*` variables with Collector pipeline configurations.
- Confirm variables are injected into the right process/container/pod.
- Use ConfigMaps for non-secret configs and Secrets/secret managers for credentials.
- Never print tokens, private keys, or resolved configurations containing secrets.
- Validate with the exact binary and full set of `--config` arguments.
- Restart/rollout after changing environment variables or configs if runtime lacks auto-reload.
- Inspect startup logs, exporter errors, and live telemetry at the backend.

The values the Collector actually uses are determined by the configuration sources loaded by the process, the merge order across sources, and the environment variables referenced in the config. Clearly separating JVM `OTEL_*` variables from Collector variables, inspecting the exact container/pod, and validating configs after substitution prevent situations where YAML looks right yet runtime uses different values. Managing secrets and rollouts alongside process lifecycles completes the path from repository configuration to live runtime configuration.
