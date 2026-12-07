# OTEL_* Environment Variables and otel.* System Properties

A Java/Spring Boot application can be instrumented with the OpenTelemetry Java Agent or initialize the OpenTelemetry SDK itself. In both cases, the application needs to know which service is running, where to send telemetry, which sampling policy to use, and which format to use for trace context propagation. If every environment required source code changes to alter those values, deployment and operations would be difficult to control.

OpenTelemetry Java supports configuration via environment variables prefixed with `OTEL_` and JVM system properties prefixed with `otel.`. Both forms keep application code stable while allowing endpoint, service identity, exporter, or sampling settings to vary between local, staging, and production. Configurations are read when the Agent or SDK autoconfigure initializes; therefore, they must be set before the application starts emitting telemetry.

In module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, `OTEL_*` variables and `otel.*` properties are part of deployment configuration so that traces, metrics, and logs share consistent context in Java/Spring Boot applications.

## 1. Two Ways to Pass Configuration

**Environment variables** are typically well suited for containers, Kubernetes, CI/CD systems, and deployment platforms. They are declared in the runtime environment without changing the JVM launch command.

**Java system properties** are passed to the JVM via the `-D` option. This approach is useful when running the application directly, configuring via startup scripts, or setting values at the Java process level.

Common corresponding configuration pairs:

| Environment Variable | JVM System Property | Purpose |
|---|---|---|
| `OTEL_SERVICE_NAME` | `otel.service.name` | Service name in the Resource |
| `OTEL_RESOURCE_ATTRIBUTES` | `otel.resource.attributes` | Additional Resource attributes |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `otel.exporter.otlp.endpoint` | Default OTLP endpoint across signals |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | `otel.exporter.otlp.protocol` | OTLP transport protocol |
| `OTEL_TRACES_EXPORTER` | `otel.traces.exporter` | Exporter for traces |
| `OTEL_METRICS_EXPORTER` | `otel.metrics.exporter` | Exporter for metrics |
| `OTEL_LOGS_EXPORTER` | `otel.logs.exporter` | Exporter for logs |
| `OTEL_TRACES_SAMPLER` | `otel.traces.sampler` | Trace sampling policy |
| `OTEL_TRACES_SAMPLER_ARG` | `otel.traces.sampler.arg` | Argument for the selected sampler |
| `OTEL_PROPAGATORS` | `otel.propagators` | List of propagators |
| `OTEL_METRIC_EXPORT_INTERVAL` | `otel.metric.export.interval` | Metric export interval, in milliseconds |
| `OTEL_BSP_MAX_QUEUE_SIZE` | `otel.bsp.max.queue.size` | Queue size of BatchSpanProcessor |

The common rule converts a lowercase, dot-separated property name into an uppercase environment variable with underscores replacing dots. For example, `otel.exporter.otlp.endpoint` becomes `OTEL_EXPORTER_OTLP_ENDPOINT`. Some properties have specifically defined environment variable names, such as `otel.service.name` corresponding to `OTEL_SERVICE_NAME`.

In the Java Agent and SDK Autoconfigure, system properties typically take higher precedence than environment variables when configuring the same key. Thus, if `OTEL_SERVICE_NAME=orders-api` but the JVM also has `-Dotel.service.name=orders-worker`, the system property value will be used. Avoid setting two different values for the same key because it makes the effective configuration harder to determine. Additional precedence and config sources may depend on the integration or wrapper; verify with the exact deployed version.

## 2. Conditions for Configuration to Take Effect

`OTEL_*` variables and `otel.*` properties do not automatically affect every Java application. They are read by a component that supports the OpenTelemetry configuration mechanism, such as:

- OpenTelemetry Java Agent, when loaded into the JVM with `-javaagent`.
- SDK Autoconfigure, when the application uses the autoconfigure module to build the SDK from standard configuration sources.
- An integration/framework that actively reads and forwards OpenTelemetry properties.

If the application builds `SdkTracerProvider`, `SdkMeterProvider`, and exporters manually via builders, environment variables do not automatically override values hard-coded in source. In that case, the application must read configuration through an appropriate mechanism or switch to SDK Autoconfigure. This is important to distinguish when debugging: having a variable set in a container does not mean a custom SDK builder will automatically use it.

With the Java Agent, `-javaagent` must appear in the JVM launch command before `-jar`. `-D` properties must also be placed before `-jar` so the JVM recognizes them as system properties:

```bash
java \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
```

The example above illustrates argument placement. In some environments, the agent appears before or after other JVM options, but all JVM options must precede `-jar` and the application filename.

## 3. Configuring Resource and Service Identity

The Resource identifies the entity emitting telemetry. For a Spring Boot service, at minimum define the service name and consider version and deployment environment:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging,service.namespace=commerce
```

Equivalent via JVM arguments:

```bash
java \
  -Dotel.service.name=orders-api \
  -Dotel.resource.attributes=service.version=1.4.0,deployment.environment.name=staging,service.namespace=commerce \
  -jar application.jar
```

`OTEL_SERVICE_NAME` directly configures `service.name`. `OTEL_RESOURCE_ATTRIBUTES` accepts a comma-separated list of `key=value` pairs. Do not set conflicting values for the same attribute across multiple configuration sources. Likewise, do not put order IDs, emails, user IDs, or per-request data into the Resource because the Resource applies broadly across the process's telemetry.

Resource identity should remain stable within a deployment. To distinguish multiple instances of the same service, use an appropriate instance attribute provided by the platform or configuration. Avoid giving each pod a different `service.name` if those pods run the same logical service; doing so fragments dashboards and queries.

## 4. Configuring OTLP Exporters and Endpoints

Exporters determine which signals are sent and where data is delivered. A common configuration for a Java application sending traces and metrics to a Collector via OTLP/gRPC:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Equivalent using system properties:

```bash
-Dotel.traces.exporter=otlp
-Dotel.metrics.exporter=otlp
-Dotel.logs.exporter=none
-Dotel.exporter.otlp.protocol=grpc
-Dotel.exporter.otlp.endpoint=http://otel-collector:4317
```

In this example, logs are disabled because it is not assumed the application has configured a logging bridge or the OpenTelemetry Logs API. Setting `OTEL_LOGS_EXPORTER=otlp` does not automatically turn every SLF4J call into an OpenTelemetry log record.

Common protocols:

| Value | Transport | Common Port |
|---|---|---|
| `grpc` | OTLP over gRPC | `4317` |
| `http/protobuf` | OTLP over HTTP with protobuf | `4318` |

These ports are common deployment conventions; the actual endpoint must match the Collector or backend receiver. When using OTLP/HTTP, the shared endpoint is typically the base URL and the exporter appends the signal path. If configuring a per-signal endpoint, you must provide the full URL required by the exporter, such as `/v1/traces`, `/v1/metrics`, or `/v1/logs`.

### Shared Endpoint and Per-Signal Configuration

You can use a shared endpoint for all three signals or set separate endpoints:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-gateway:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs-gateway:4318/v1/logs
```

A signal-specific endpoint overrides the shared endpoint for that signal. With OTLP/HTTP, a signal-specific endpoint must usually include the signal path itself; do not specify only host and port and expect the exporter to append the path in all cases. Check how your specific exporter and SDK/Agent version interprets endpoints.

Other common transport options:

| Variable | Property | Meaning |
|---|---|---|
| `OTEL_EXPORTER_OTLP_TIMEOUT` | `otel.exporter.otlp.timeout` | Export timeout, milliseconds |
| `OTEL_EXPORTER_OTLP_COMPRESSION` | `otel.exporter.otlp.compression` | Payload compression, e.g., `gzip` |
| `OTEL_EXPORTER_OTLP_HEADERS` | `otel.exporter.otlp.headers` | Headers sent with requests, often used for authentication |

Signal-suffixed variables such as `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT` or `OTEL_EXPORTER_OTLP_TRACES_HEADERS` can be used for per-signal settings when supported by the exporter. Do not assume every option exists in every agent or exporter release.

## 5. Configuring Trace Sampling

Sampling decides which traces are recorded and exported. For high-traffic applications, head sampling helps control costs at the source. A common configuration is parent-based sampling combined with a ratio for root traces:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

`0.10` illustrates a 10% rate for root traces decided by this sampler. The parent's sampling decision is respected under the parent-based policy, helping downstream services continue the same trace decision. The ratio argument only applies to samplers that take a ratio; not all samplers use `OTEL_TRACES_SAMPLER_ARG`.

Common samplers:

| Value | Meaning |
|---|---|
| `always_on` | Record every trace evaluated by the sampler |
| `always_off` | Do not record traces |
| `traceidratio` | Select traces at a ratio based on trace ID |
| `parentbased_always_on` | Respect parent decision; root traces are recorded |
| `parentbased_always_off` | Respect parent decision; root traces are dropped |
| `parentbased_traceidratio` | Respect parent decision; root traces are sampled by ratio |

If using the Java Agent, configure the sampler via the corresponding property or environment variable. If building the SDK manually with builders, configure the sampler in `SdkTracerProvider` in code or switch to SDK Autoconfigure; setting an environment variable without a component reading it will not alter a manually built sampler.

Head sampling does not replace aggregate metrics. When only a fraction of traces is kept, remaining traces do not represent total requests. Continue collecting request count, error, and duration metrics to monitor the whole system. If you need to retain error traces based on final outcome, consider tail sampling at the Collector and design routing so spans of the same trace reach the same Collector instance.

## 6. Configuring Propagators

Propagators define how trace context and baggage are injected into outgoing requests and extracted from incoming requests. Common configuration:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Equivalent:

```bash
-Dotel.propagators=tracecontext,baggage
```

`tracecontext` uses W3C Trace Context to carry trace ID, parent span ID, and trace flags. `baggage` carries additional contextual metadata. Only put small, non-sensitive data into baggage because it can traverse multiple services. If the system communicates with a platform using another format, add the corresponding propagator only after confirming compatibility requirements and security risks.

Propagators must be configured consistently across services. If a gateway strips the `traceparent` header or a service uses an incompatible propagator, traces can split. When testing, send a request across at least two services and verify the trace ID stays intact across server and client spans.

## 7. Configuring Metric Reader and Batch Processor

Metrics and traces have separate export intervals, queues, and limits. Common properties:

| Environment Variable | JVM Property | Meaning |
|---|---|---|
| `OTEL_METRIC_EXPORT_INTERVAL` | `otel.metric.export.interval` | Metric export interval, milliseconds |
| `OTEL_BSP_SCHEDULE_DELAY` | `otel.bsp.schedule.delay` | Delay between scheduled span batch exports, milliseconds |
| `OTEL_BSP_MAX_QUEUE_SIZE` | `otel.bsp.max.queue.size` | Maximum number of spans in the queue |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | `otel.bsp.max.export.batch.size` | Maximum number of spans per export batch |
| `OTEL_BSP_EXPORT_TIMEOUT` | `otel.bsp.export.timeout` | Batch export timeout, milliseconds |

Example:

```bash
OTEL_METRIC_EXPORT_INTERVAL=30000
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_EXPORT_TIMEOUT=30000
```

A 30-second metric interval and 5-second span batch delay are illustrative values. Shortening intervals delivers updates faster but increases send frequency and backend load. Increasing the queue absorbs short bursts at the cost of higher memory; if the exporter remains slow, the queue will still fill and drop spans. Tune based on throughput, span size, memory limits, and Collector capacity.

Do not change all parameters at once. Measure a baseline, adjust one group of parameters, observe queue usage, export errors, memory, and data latency, and then decide.

## 8. Configuration Examples for Spring Boot

### Option 1: Configure via Environment Variables

This fits container packaging or Kubernetes deployments:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_METRIC_EXPORT_INTERVAL=30000
```

Set these values in the container or workload environment configuration. In Kubernetes, configuration can come from `env`, `ConfigMap`, or `Secret` depending on sensitivity. Do not store auth tokens in a ConfigMap or public repository; use a Secret or appropriate secret manager.

### Option 2: Configure via JVM System Properties

When running directly:

```bash
java \
  -Dotel.service.name=orders-api \
  -Dotel.resource.attributes=service.version=1.4.0,deployment.environment.name=production \
  -Dotel.traces.exporter=otlp \
  -Dotel.metrics.exporter=otlp \
  -Dotel.logs.exporter=none \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.traces.sampler=parentbased_traceidratio \
  -Dotel.traces.sampler.arg=0.10 \
  -Dotel.propagators=tracecontext,baggage \
  -Dotel.metric.export.interval=30000 \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
```

System properties must be passed before `-jar`. If using `JAVA_TOOL_OPTIONS` to supply `-D` flags in a container, keep in mind it affects every JVM launched in that environment; only set options appropriate for all affected processes.

### Choosing One Intentional Configuration Source

In a deployment, decide which values are managed in manifests/container environment and which are managed in JVM options. For example, a shared image can keep defaults while staging and production supply endpoint, service version, and sampling via environment variables. If a system property shares the same name, check whether it overrides the environment variable.

Avoid baking environment-specific configuration into the JAR file when it can be managed at runtime. This allows the same artifact to be deployed across environments without rebuilding.

## 9. Logs Configuration and Key Limitations

`OTEL_LOGS_EXPORTER=otlp` requires the SDK/Agent to have an OpenTelemetry Logs export path and the application to actually emit log records through the Logs API or a corresponding logging bridge. Using SLF4J, Logback, or Log4j 2 does not automatically ensure logs are exported over OTLP solely from this variable.

Before enabling the logs exporter, identify the logging integration in use, how log records are forwarded, how trace context is attached, and which backend receives logs. If the agent instruments the logging framework only to inject trace ID into MDC, that does not necessarily mean log records are forwarded to the OpenTelemetry Logs SDK. Verify the data at the Collector to confirm.

Logs may contain sensitive information. Exporter configuration does not replace filtering data at the source and Collector. Avoid putting tokens, passwords, session cookies, payment info, or personal data into log bodies, attributes, or baggage.

## 10. Which Settings Belong to the Java Agent vs. the SDK?

Many `otel.*` keys are shared by the Java Agent and SDK Autoconfigure, though not every option is supported by every integration. Some agent-specific options have their own prefixes or scope; some SDK settings require the autoconfigure module. When deploying:

1. Identify whether the application uses the Java Agent, SDK Autoconfigure, or manual SDK builders.
2. Check configuration docs for the exact agent or SDK version.
3. Verify the key name, value type, unit of measurement, and default value.
4. Apply configuration before SDK initialization.
5. Confirm effective configuration via startup diagnostics and actual telemetry data.

Do not copy a variable list from a newer agent version into an application running an older SDK without checking support. Variable names may look identical while a particular exporter, sampler, or integration is missing in that version.

## 11. Configuration Security

Endpoints and headers can contain sensitive info or point to internal systems. Follow these principles:

- Never write tokens or passwords directly in a Dockerfile, image, source code, or startup logs.
- Use a Secret, secret manager, or secure injection mechanism to supply authentication headers.
- Use TLS or mTLS when telemetry crosses untrusted networks.
- Restrict access to Collector receivers and backend exporters.
- Never print the entire environment or JVM system properties to logs, as this can expose secrets.
- Remove or replace credentials during rotation; avoid keeping stale copies in config.

For example, auth headers can be configured via `OTEL_EXPORTER_OTLP_HEADERS` or `otel.exporter.otlp.headers`, with the actual value injected from a secret store. Check how the parser handles commas, equals signs, and special characters before using credentials containing special characters.

## 12. Diagnosing Ineffective Configuration

| Symptom | Common Cause | How to Check |
|---|---|---|
| No telemetry seen | Exporter disabled or SDK not reading env | Check Agent/Autoconfigure, exporter, and effective configuration |
| Data sent to wrong Collector | System property overriding env endpoint | Inspect JVM args and process environment variables |
| Trace splits at next service | Inconsistent propagators or stripped headers | Check `OTEL_PROPAGATORS`, `traceparent`, and middleware |
| No logs in backend | Missing log bridge or Logs API setup | Check logging integration and Collector logs pipeline |
| Too few or too many traces | Sampler or sampler arg differs from expectation | Check `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG` |
| Metrics update slowly | Metric export interval too long or slow exporter | Check reader interval, exporter, and Collector |
| Spans dropped under high load | Batch queue full or exporter timeout | Monitor queue, timeouts, memory, and export errors |
| Env changes have no effect | SDK initialized before env set, or manual builder config | Set config before startup and check autoconfigure mechanism |

An effective check is to inspect the JVM launch command, verify environment variables of the exact process, check whether higher-precedence system properties exist, and send a test request through the service. Traces should carry the right service resource, the exporter should send to the intended Collector, and propagators should preserve the trace ID downstream. For metrics and logs, check each pipeline individually because each signal has its own exporter and integration path.

## 13. Pre-Deployment Configuration Checklist

- Clearly identify whether Java Agent, SDK Autoconfigure, or manual SDK builder is used.
- Set `OTEL_SERVICE_NAME` or `otel.service.name` consistently for the service.
- Set Resource attributes for version and environment; exclude per-request data.
- Select exporters per signal and configure OTLP protocol/endpoint matching the receiver.
- Verify per-signal endpoints if using OTLP/HTTP.
- Choose sampler and sampler argument based on traffic and observability goals.
- Configure propagators consistently across services.
- Tune metric interval and BatchSpanProcessor after measuring real load.
- Enable the logs exporter only when the logging integration emits appropriate log records.
- Check whether system properties unexpectedly override environment variables.
- Manage endpoints, headers, tokens, and certificates via secure secret mechanisms.
- Verify actual telemetry passing through the Collector to the backend.

When configuration is managed at runtime, the same Spring Boot application can run across environments with appropriate service identity, endpoints, sampling, and propagators. What matters is knowing which component reads the configuration, which source has higher precedence, and whether each signal is actually exported through the selected pipeline.
