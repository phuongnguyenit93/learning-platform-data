# Referencing Environment Variables in YAML and Default Values

## Objectives and Context

Jaeger v2 is configured with a YAML file following the OpenTelemetry Collector model. When moving the same configuration across local machines, Docker Compose, Kubernetes, and production, certain values must vary by environment: receiver bind addresses, storage endpoints, certificate paths, in-memory trace limits, or authentication credentials.

Referencing environment variables directly in YAML keeps the configuration structure consistent while injecting deployment-specific values at runtime. The syntax to use is `${env:VAR_NAME}`; a fallback value can be specified with `${env:VAR_NAME:-default-value}`. Jaeger v2 uses OpenTelemetry Collector's configuration resolution mechanism, so you must distinguish environment variables referenced in YAML from how Jaeger v1 used environment variables to automatically override many options.

This lesson guides you through declaring variables, designing defaults, passing variables into the Jaeger process, and inspecting resolved configuration. The examples focus on Jaeger v2 receiving OTLP, configuring storage, and local/container deployments.

## How Does Jaeger v2 Read Environment Variables?

Jaeger v2 is configured primarily through a YAML file. Setting an arbitrary variable like `JAEGER_LISTEN_HOST` or `ES_ENDPOINT` in the environment does not automatically alter configuration. The YAML file must explicitly reference that variable.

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

If `JAEGER_LISTEN_HOST` is unset or empty, the hostname part uses `localhost`. If the variable is set to `0.0.0.0`, the receiver binds on all interfaces in the process's network namespace. This is the example Jaeger v2 documentation uses to illustrate container deployments.

Start Jaeger with the configuration file:

```powershell
jaeger --config .\jaeger.yaml
```

When Jaeger starts, the Collector config provider resolves environment variable references in YAML and builds components from the resulting configuration. Therefore, the variable must exist in the Jaeger process's own environment at startup time.

## Reference Syntax and Default Values

| Syntax | Meaning | Usage |
|---|---|---|
| `${env:VAR}` | Reads value from variable `VAR` | Used for values that must be supplied from the environment. |
| `${env:VAR:-default}` | Uses `VAR`; falls back to `default` when unset or empty | Used for endpoints or values with a safe fallback. |
| `${env:VAR:-}` | Fallback is an empty string | Use only when the component accepts empty values and behavior for that version is verified. |
| `$$` | Escapes `$` to keep a literal dollar sign | Used when the configuration value actually needs to contain `$`. |

Example using variables inside an endpoint string:

```yaml
endpoint: "${env:OTLP_HOST:-localhost}:${env:OTLP_PORT:-4317}"
```

The result is concatenated into one string, such as `localhost:4317` if both variables have no value. Multiple variables can be referenced in one string, provided the final result matches the format required by the component.

The `:-` operator follows shell/Bash convention: the fallback is used when the variable is unset or has an empty value. This differs from only checking whether the variable is defined. If a variable is set to an empty string, `${env:VAR:-default}` still uses `default`.

For required variables, reference them directly and verify startup configuration to catch missing variables. Never supply a dummy fallback value for credentials, passwords, or tokens: Jaeger might start with wrong credentials and only fail when connecting to storage or the backend.

## YAML Defaults vs. Environment Variable Fallbacks

Three value layers must be distinguished:

1. **Component defaults:** defined by the component when a property is omitted from YAML. For instance, a receiver or processor may have a default endpoint, timeout, or limit.
2. **Environment reference fallback:** declared by the YAML author with `:-`, used only when the environment variable has no value.
3. **Explicit configured value:** the final value after variables are resolved; it overrides the component's default for that property.

Example:

```yaml
processors:
  batch:
    timeout: "${env:TRACE_BATCH_TIMEOUT:-5s}"
```

Here, `5s` is a fallback set by the configuration. If `TRACE_BATCH_TIMEOUT=2s`, the final value is `2s`. If the `timeout` property is omitted completely, the component uses its own built-in default. Do not conflate these two kinds of defaults, because when investigating configuration behavior you need to know whether a value came from the component, the YAML file, or the deployment environment.

## Jaeger v2 Configuration Example Using Environment Variables

The following example uses an OTLP receiver, batch processor, Jaeger storage exporter, and in-memory backend. Environment variables allow changing the receiver hostname and in-memory trace limit across environments.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"

processors:
  batch:
    timeout: "${env:TRACE_BATCH_TIMEOUT:-5s}"

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: ${env:JAEGER_MAX_TRACES:-100000}
  jaeger_query:
    storage:
      traces: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Key notes:

- `JAEGER_LISTEN_HOST` is interpolated into both endpoints; fallback is `localhost`.
- `TRACE_BATCH_TIMEOUT` controls batching timeout; fallback is `5s`.
- `JAEGER_MAX_TRACES` controls the memory backend's trace limit; fallback is `100000`.
- `jaeger_query` and the exporter both reference the `local_memory` backend so write and read paths share storage.
- `service.extensions` and `service.pipelines` enable the declared components. Merely declaring a component does not make it run.

In-memory storage is suitable for learning and local testing. Traces are lost when the process stops, and the `max_traces` limit is not a production retention policy. When moving to persistent storage, reference environment variables in endpoint, TLS, or credential fields per the schema of the backend in use.

## Setting Variables in Windows PowerShell

Environment variables must exist in the process launching Jaeger. In PowerShell, `$env:NAME` sets a variable for the current shell session and child processes launched from that session.

```powershell
$env:JAEGER_LISTEN_HOST = "127.0.0.1"
$env:TRACE_BATCH_TIMEOUT = "3s"
$env:JAEGER_MAX_TRACES = "50000"

jaeger --config .\jaeger.yaml
```

For local setups, binding `127.0.0.1` restricts the receiver to the machine's loopback. If Jaeger runs in a container and must receive connections from other containers or Docker port forwarding, set `JAEGER_LISTEN_HOST` to `0.0.0.0` inside the container while limiting host port publishing as needed.

Setting a variable in one PowerShell window does not automatically update a Jaeger process already running in another window. After changing variables, restart the process so the configuration is resolved again.

## Setting Variables on Linux/macOS and Docker Compose

In POSIX shells, use `export` before launching:

```bash
export JAEGER_LISTEN_HOST=0.0.0.0
export TRACE_BATCH_TIMEOUT=5s
export JAEGER_MAX_TRACES=100000

jaeger --config ./jaeger.yaml
```

With Docker Compose, declare variables under `environment` so the container receives the values. Example:

```yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    command: ["--config", "/etc/jaeger/config.yaml"]
    environment:
      JAEGER_LISTEN_HOST: "0.0.0.0"
      TRACE_BATCH_TIMEOUT: "5s"
      JAEGER_MAX_TRACES: "100000"
    volumes:
      - ./jaeger.yaml:/etc/jaeger/config.yaml:ro
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
```

`environment` passes variables into the container. Variables are only resolved if `jaeger.yaml` references those exact names. `command` tells Jaeger to read the mounted file; if omitting the config file and using the built-in all-in-one config, use `--set` for supported overrides rather than assuming arbitrary variables will alter the built-in configuration.

## Kubernetes: ConfigMap and Secret

On Kubernetes, separate non-sensitive configuration from secret data. A ConfigMap is suitable for values like bind hostnames, timeouts, or limits; a Secret is suitable for passwords, tokens, private keys, and authentication credentials.

Example ConfigMap declaration:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-runtime
data:
  JAEGER_LISTEN_HOST: "0.0.0.0"
  TRACE_BATCH_TIMEOUT: "5s"
  JAEGER_MAX_TRACES: "100000"
```

Example referencing variables from the ConfigMap inside a Pod:

```yaml
envFrom:
  - configMapRef:
      name: jaeger-runtime
```

If a value is a credential, create a Secret and reference it separately:

```yaml
env:
  - name: STORAGE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: jaeger-storage-credentials
        key: password
```

Jaeger YAML can then reference `${env:STORAGE_PASSWORD}` in the credential field according to the storage exporter/backend schema. Never place Secret values in ConfigMaps, committed configuration files, or command lines that may be captured in shell history.

When using `envFrom` or `valueFrom`, verify the variable is present inside the running container. A variable set on the workstation running `kubectl` does not automatically appear inside the Pod. Updating a ConfigMap/Secret used as environment variables usually requires a Pod rollout for the process to pick up the new values; updating the object in the API server does not alter the environment of an already running process.

## Jaeger v2 Environment Variables vs. OpenTelemetry SDK Variables

There are two easily confused purposes:

| Group | Example | Effect |
|---|---|---|
| Variables referenced by YAML | `JAEGER_LISTEN_HOST`, `JAEGER_MAX_TRACES`, `STORAGE_PASSWORD` | Affects only the configuration fields containing matching `${env:...}`. |
| Standard OpenTelemetry Go SDK variables | `OTEL_EXPORTER_OTLP_ENDPOINT` | Controls behavior of the internal telemetry SDK used by Jaeger v2, following OpenTelemetry SDK rules. |

For example, `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318` is picked up automatically by Jaeger v2 for OpenTelemetry Go SDK behavior. It is not a way to arbitrarily override `receivers.otlp.protocols.http.endpoint` in YAML. To change Jaeger's receiver endpoint, use `${env:...}` in that exact YAML field or the supported `--set` override mechanism.

Similarly, do not carry Jaeger v1 configuration habits straight into Jaeger v2. v1 variables such as `SPAN_STORAGE_TYPE` or `COLLECTOR_OTLP_ENABLED` do not automatically turn into overrides for Jaeger v2 YAML. Migrate settings into the corresponding components and pipelines, and reference variables explicitly where per-environment values are needed.

## Overriding with `--set` When Using Built-in Configuration

Jaeger v2 also supports `--set` to override certain configuration values by key path. For example:

```bash
jaeger --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317
```

This is useful when running the all-in-one role with the built-in configuration and needing to change only a few properties. `--set` is a startup override mechanism, whereas `${env:VAR}` is variable referencing inside YAML. Both serve different scenarios; verify exact syntax and limits for the Jaeger version in use.

When using a custom YAML file, prefer setting environment-dependent values with variable references directly in the file so the configuration stays readable and auditable. When using the built-in config, `--set` can be simpler for a single override.

## Escaping the Dollar Character

The Collector uses `$` to recognize references. If an actual value needs to contain a literal dollar sign, use `$$` to escape it according to Collector configuration rules.

Example:

```yaml
exporters:
  prometheus:
    endpoint: "prometheus:8889"
    namespace: "$$billing"
```

After processing, the namespace value contains literal `$billing`, not an environment variable reference. This rule matters when configurations contain expressions or strings for other components that also use the dollar character.

## Data Types and Safe YAML Writing

Environment variables are usually supplied as strings, whereas target configuration fields may require a string, integer, boolean, or duration. Ensure the resolved value matches the field type and the Collector framework version bundled in Jaeger.

Best practices:

- For endpoints, hostnames, paths, and credentials, place references inside quoted YAML strings.
- For numeric fields like `max_traces`, use a valid numeric fallback such as `100000`; do not add units or non-numeric characters.
- For durations, use the format required by the component, such as `5s` or `250ms`.
- Avoid numbers with leading zeros such as `0123`, as YAML parsers in some versions may interpret them unexpectedly.
- Avoid unquoted boolean-like or null-like strings such as `true`, `false`, or `null` for string fields.
- Do not inject variables arbitrarily into complex YAML blocks; reference them only where allowed by the component schema.

Explicitly typed example:

```yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: ${env:JAEGER_MAX_TRACES:-100000}

receivers:
  otlp:
    protocols:
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"
```

If configuration becomes invalid after resolution, errors may arise during YAML parsing, type conversion, or component validation. Inspect both the actual environment value and the field type, not just the reference syntax.

## Managing Secrets and Avoiding Configuration Leaks

Environment variables separate credentials from YAML, yet they do not automatically make credentials secure. Anyone with permission to read process environments, inspect containers, or view Pod specs may still access those values. Restrict permissions and pick an appropriate secret mechanism.

- Never put dummy tokens/passwords as fallbacks in `${env:SECRET:-...}`.
- Do not log the entire environment or resolved configuration when credentials are present.
- Use Kubernetes Secrets, Docker secrets, or a platform-supported secret manager.
- Restrict read permissions on Secrets and access to containers/processes.
- Rotate credentials on a schedule; after updating variables, restart workloads so processes load new values if reload is not supported.
- Keep YAML files in source control free of real secrets; supply values through the deployment environment.

A safe fallback might be `localhost` for a local endpoint or `5s` for a timeout. A fallback for a password is usually unsafe because it masks a missing secret and can cause connections using unintended credentials.

## Diagnosing When Environment Variables Are Not Applied

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Value always falls back to default | Variable not passed to process, misspelled name, or empty value | Inspect environment of the exact process/container and compare variable names in YAML. |
| Jaeger fails reading config | Invalid `${env:...}` syntax, wrong value type, or invalid component config | Check braces, `:-`, field type, and startup logs. |
| Works locally but Docker misses variable | Variable only exists on host, missing `environment`/`env_file` in container | Inspect `docker inspect`/Compose config and container environment. |
| Kubernetes uses old value | Pod started before ConfigMap/Secret was updated | Trigger a new rollout so the process gets the updated environment. |
| Malformed concatenated endpoint | Variable contains scheme/port while YAML appends scheme/port again | Standardize whether variables hold hostname, host:port, or full URL. |
| Numeric value fails parsing | Variable contains leading zero, letters, or invalid units | Check final value against field type; use standard numeric representation. |
| Credential fails to connect | Secret missing, wrong key, expired, or unsuitable fallback | Verify secret reference, permissions, and backend authentication errors. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` does not change receiver | Confused SDK variable with YAML reference | Use `${env:VAR}` in the receiver field or `--set` for the corresponding override. |

Verification procedure:

1. Confirm which YAML file and exact image version Jaeger is running.
2. Locate `${env:...}` references in the file and note which variables are required vs. have fallbacks.
3. Check that variables are passed into the exact process: PowerShell child process, Docker container, or Kubernetes Pod.
4. Check whether values are empty and compare against fallbacks after `:-`.
5. Read startup logs for parsing, data type, component validation, or storage connection errors.
6. Test a low-risk variable like hostname or timeout to verify resolution before testing credentials.
7. Restart Jaeger after changing the environment and send a test trace to confirm the endpoint actually works.

## Pre-Deployment Checklist

- [ ] Every variable used in YAML is listed and consistently named.
- [ ] Required variables have no dummy fallbacks for credentials or production endpoints.
- [ ] Optional variables have sensible fallbacks using `:-` syntax.
- [ ] Variable fallback values are distinguished from component internal defaults.
- [ ] Resolved values match YAML field data types.
- [ ] Variables are passed into the exact process/container/Pod.
- [ ] Environment-varying values contain no secrets in source control.
- [ ] Startup logs inspected and configuration confirmed valid.
- [ ] Test trace sent and verified stored and queryable in Jaeger.

## Takeaways

In Jaeger v2, the YAML file is the primary source of configuration. Use `${env:VAR}` to pull values from the environment and `${env:VAR:-default}` to specify a fallback when a variable is unset or empty. Variables affect only YAML fields that explicitly reference them; Jaeger v2 does not automatically apply Jaeger v1-style environment variable overrides. `OTEL_*` variables controlling the OpenTelemetry Go SDK form a separate group, while `--set` is a startup configuration override mechanism.

Pass variables into the right process, distinguish fallbacks from component defaults, validate data types, and keep secrets out of source control. After changing the environment, restart Jaeger and verify via logs and a test trace.

## References

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): how Jaeger v2 references environment variables in YAML, `--set` support, and configuration components.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): `${env:VAR}` syntax, `:-` default values, and `$$` escaping.
- [OpenTelemetry Collector – Configuration providers](https://opentelemetry.io/docs/collector/configuration/): configuration loading and merging mechanism via providers.
