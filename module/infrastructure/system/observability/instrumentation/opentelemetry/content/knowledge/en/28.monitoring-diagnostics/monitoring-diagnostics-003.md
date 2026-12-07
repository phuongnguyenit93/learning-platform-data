# Java Agent Internal Logs and Diagnostic Options

## Learning Objectives

After this lesson, learners can:

- Distinguish OpenTelemetry Java Agent internal logs, application logs, telemetry Logs, and Collector logs.
- Choose the appropriate internal logging mode (`simple`, `application`, or `none`) for the environment.
- Enable `otel.javaagent.debug` for a bounded time to investigate initialization and instrumentation.
- Understand configuration precedence across JVM system properties, environment variables, and configuration files.
- Use `otel.instrumentation.*` options to isolate issues caused by a specific instrumentation.
- Diagnose failures where the agent does not load, does not create spans, does not export telemetry, or increases overhead.
- Verify OTLP protocol, endpoint, port, Collector, and backend hop by hop.
- Collect diagnostic logs safely, protect secrets, and restore production configuration after investigation.

## Context

This lesson belongs to the **Monitoring and Diagnostics** chapter in the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect correlated traces, metrics, and logs with unified context, design spans, propagation, sampling, semantic conventions, and export telemetry through the Collector to diagnose cross-service request flows.

The OpenTelemetry Java Agent hooks into the JVM at startup to instrument supported libraries and frameworks. When the agent encounters configuration errors, fails to recognize a library, cannot initialize an exporter, or cannot send data, internal logs are one of the first sources to identify the issue.

An application can produce several types of logs simultaneously. Agent internal logs describe the agent's own activity; application logs describe business events; OpenTelemetry Logs are an exported telemetry signal; Collector logs describe receivers, processors, and exporters at the Collector tier. These sources may all write to the console, yet they do not share the same purpose or pipeline.

## 1. Distinguishing Log Types During Diagnostics

| Source | Typical Content | Where Observed | Answers |
|---|---|---|---|
| Java Agent internal logs | Agent startup, config, loaded instrumentation, warnings, and init errors | JVM stderr or application logger depending on logging mode | Did the agent load and function? |
| Application logs | Requests, business events, exceptions, and business state | Console, file, log backend | What business error is the application hitting? |
| OpenTelemetry Logs signal | `LogRecord` with Resource, Severity, Body, Attributes, and optionally TraceId/SpanId | OTLP Logs exporter and log backend | Were logs exported as telemetry? |
| Collector logs | Receiver bind, processor, exporter, retry, TLS, and pipeline errors | Collector stdout/stderr or log backend | Is the Collector receiving and forwarding telemetry? |
| Backend/platform logs | Ingestion, authorization, quota, retention, and storage errors | Backend control plane or audit logs | Is the destination system receiving and storing data? |

**Do not equate Java Agent internal logs with the OpenTelemetry Logs signal.** The agent may write messages to `stderr` or forward internal messages through SLF4J, but that does not automatically export those messages as `LogRecord`s over OTLP. Likewise, an application can write logs to the console without having a Logs SDK/appender configured.

### 1.1. Investigative Path Diagram

```mermaid
flowchart LR
    A[JVM startup] --> B[Java Agent internal logs]
    B --> C[Application logging backend]
    A --> D[Auto instrumentation]
    D --> E[OpenTelemetry SDK]
    E --> F[OTLP exporter]
    F --> G[Collector]
    G --> H[Telemetry backend]
    I[Application business logs] --> C
    I -. optional log bridge .-> E
```

The branch from application logs to the OpenTelemetry SDK only exists when a logging bridge/appender is configured. Routing agent internal logs to the application logger also depends on `otel.javaagent.logging=application`; by default, the agent uses `simple` mode.

## 2. Choosing the Java Agent Internal Logging Mode

The `otel.javaagent.logging` property controls how the agent writes **its own logs**. It can be set via a JVM system property or an environment variable:

| System Property | Environment Variable | Meaning |
|---|---|---|
| `otel.javaagent.logging=simple` | `OTEL_JAVAAGENT_LOGGING=simple` | Writes agent logs to standard error (`stderr`). This is the default mode; only INFO level and above are printed in this mode. |
| `otel.javaagent.logging=application` | `OTEL_JAVAAGENT_LOGGING=application` | Attempts to route agent internal logs through the application's SLF4J logger. Application logging configuration can control log level and destination. |
| `otel.javaagent.logging=none` | `OTEL_JAVAAGENT_LOGGING=none` | Disables all agent internal logs, including the version announcement. |

### 2.1. When to Use simple

`simple` is a good starting point when checking agent startup. Logs go to `stderr`, so they are typically visible via:

- The terminal when running the application directly.
- `docker logs` when running in a container.
- `kubectl logs` when the application runs in Kubernetes.
- Journal or service manager log collectors when `stderr` is redirected.

This mode has minimal dependency on the application's logging framework, classloader, and Logback/Log4j configuration.

### 2.2. When to Use application

`application` instructs the agent to forward internal logs through the application's SLF4J logger. This can be useful if an organization wants to aggregate startup diagnostics in the same place as application logs and use a unified logging configuration.

However, log forwarding depends on how the application packages its logger, classloaders, and when the logging framework initializes. Java Agent documentation recommends testing this mode before deploying to production; it works best with simple single-JAR applications and supports Spring Boot, though multi-classloader environments can be more complex.

If agent logs disappear after switching to `application`, switch back to `simple` to check. Do not conclude the agent is not running merely because an application appender/filter hides internal logs.

### 2.3. Why Avoid none During Investigation?

`none` silences the agent completely, including the version banner. This can hide signs that the agent failed to initialize or is misconfigured. Only use it when another observation mechanism is in place and you intentionally want to reduce log output; never use it to handle an unexplained startup issue.

## 3. Enabling Debug Logging in a Controlled Manner

Primary diagnostic property:

| System Property | Environment Variable | Value to Enable |
|---|---|---|
| `otel.javaagent.debug` | `OTEL_JAVAAGENT_DEBUG` | `true` |

Startup example:

```bash
java \
  -Dotel.javaagent.logging=simple \
  -Dotel.javaagent.debug=true \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.traces.exporter=otlp \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -jar app.jar
```

`otel.javaagent.debug=true` produces very verbose logs. It is useful for inspecting agent initialization, configuration loading, and instrumentation issues, but it can increase CPU, I/O, and log volume and affect performance. Enable it for a short investigation window, gather sufficient evidence, then disable it and restart the application according to your deployment workflow.

### 3.1. Enabling via Environment Variables

```bash
OTEL_JAVAAGENT_LOGGING=simple \
OTEL_JAVAAGENT_DEBUG=true \
OTEL_SERVICE_NAME=orders-api \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

In Kubernetes, it can be set temporarily:

```yaml
env:
  - name: OTEL_JAVAAGENT_LOGGING
    value: simple
  - name: OTEL_JAVAAGENT_DEBUG
    value: "true"
```

The Java Agent reads these options at JVM startup. Changing a Deployment's environment variable does not reload a running JVM process; you must roll out or restart the Pod to apply it.

### 3.2. Collect Only What You Need

Before enabling debug, define the questions to answer:

- Was the agent loaded?
- Was instrumentation for Spring MVC, JDBC, or HTTP client activated?
- Did the SDK initialize the exporter?
- Can the exporter connect to the Collector?
- Are there classloader, bytecode transformation, or dependency conflict errors?

There is no need to keep debug logs running continuously once the root cause is identified. When sharing logs with others for support, review for tokens, internal endpoints, file paths, class names, and potentially sensitive request information.

## 4. Configuration Precedence

The Java Agent can receive configuration from multiple sources. Precedence from highest to lowest:

1. JVM system properties (`-D...`).
2. Environment variables.
3. Java properties configuration file.
4. Properties provided via `AutoConfigurationCustomizer.addPropertiesSupplier()` SPI.

If the same key has multiple values, the system property has higher precedence. This is a common reason why changing an environment variable has no effect: a stale `-D` flag in a startup script is overriding it.

### 4.1. Checking the Config File

A Java properties file can be specified with:

```bash
java \
  -Dotel.javaagent.configuration-file=/etc/orders/otel.properties \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar app.jar
```

Or using the `OTEL_JAVAAGENT_CONFIGURATION_FILE` environment variable. Example file contents:

```properties
otel.service.name=orders-api
otel.traces.exporter=otlp
otel.exporter.otlp.endpoint=http://otel-collector:4318
otel.exporter.otlp.protocol=http/protobuf
otel.instrumentation.jdbc.enabled=true
```

The path must be readable by the user running the JVM. Avoid committing credentials or secrets to configuration files. If multiple configuration sources exist, record the final effective source of each key to avoid misdiagnosis.

### 4.2. Converting System Properties to Environment Variables

For options supporting both forms, the general rule is:

- Convert the system property name to uppercase.
- Replace dots and hyphens with underscores.

Examples:

| System Property | Environment Variable |
|---|---|
| `otel.service.name` | `OTEL_SERVICE_NAME` |
| `otel.javaagent.debug` | `OTEL_JAVAAGENT_DEBUG` |
| `otel.instrumentation.common.default-enabled` | `OTEL_INSTRUMENTATION_COMMON_DEFAULT_ENABLED` |
| `otel.instrumentation.jdbc.enabled` | `OTEL_INSTRUMENTATION_JDBC_ENABLED` |

Do not guess an environment variable name for a custom property if its documentation does not confirm environment variable support. In particular, agent-specific options and SDK options can have different configuration scopes.

### 4.3. Agent Options Must Be Set at Startup

Properties such as `otel.javaagent.debug` and `otel.javaagent.logging` are agent-specific options. With declarative configuration on supported agent versions, they still must be set via system properties or environment variables because they are processed before the declarative file is read. Do not put them into declarative YAML expecting the agent to apply them automatically.

## 5. Isolating Instrumentation

The Java Agent instruments many libraries to create spans automatically. When one library causes errors, generates too many spans, or increases overhead, you can disable the corresponding instrumentation to test your hypothesis.

### 5.1. Disabling a Specific Instrumentation

Example disabling JDBC instrumentation:

```bash
java \
  -Dotel.instrumentation.jdbc.enabled=false \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar app.jar
```

Or use `OTEL_INSTRUMENTATION_JDBC_ENABLED=false`.

Disable only the suspected instrumentation, then compare:

- Startup time.
- CPU and memory.
- Span count.
- Application behavior and runtime errors.
- Trace completeness across related services.

If the error disappears after disabling an instrumentation, that is localization evidence rather than a final conclusion. There may be a conflict with a framework version, agent version, or a dependent instrumentation.

### 5.2. Disabling All Default Auto-Instrumentation

The property:

```text
otel.instrumentation.common.default-enabled=false
```

Allows disabling default instrumentations and selectively re-enabling individual ones with:

```text
otel.instrumentation.[name].enabled=true
```

Illustrative example:

```bash
java \
  -Dotel.instrumentation.common.default-enabled=false \
  -Dotel.instrumentation.opentelemetry-api.enabled=true \
  -Dotel.instrumentation.opentelemetry-instrumentation-annotations.enabled=true \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar app.jar
```

This is an advanced configuration, not the default choice for every application. Some instrumentations depend on others; when enabling selectively, all related dependencies must also be enabled. If you only want to turn off one library, using `otel.instrumentation.[name].enabled=false` is usually easier to manage.

### 5.3. Disabling the Agent Completely vs. Disabling Auto-Instrumentation

| Property | Scope |
|---|---|
| `otel.javaagent.enabled=false` | Disables the Java Agent |
| `otel.instrumentation.common.default-enabled=false` | Disables default auto-instrumentation; can still retain API/manual instrumentation support if configured properly |
| `otel.instrumentation.jdbc.enabled=false` | Disables JDBC instrumentation specifically |

Do not use `otel.javaagent.enabled=false` if your goal is only to test one instrumentation. When the agent is disabled, features initialized by the agent also stop operating as before.

## 6. Stage-by-Stage Diagnostics

### 6.1. Stage 1: Did the JVM Load the Agent?

Check:

- The JAR exists, is readable, and is the right version.
- The `-javaagent:/path/opentelemetry-javaagent.jar` flag is in the JVM startup command.
- The flag is passed to the actual application JVM, not a sidecar process or a different wrapper script.
- The Java runtime is compatible with the agent version.
- Two agent versions or multiple injection configurations are not simultaneously added at startup.

Minimal startup example:

```bash
java \
  -Dotel.javaagent.logging=simple \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar app.jar
```

If you see no startup signs at all, check `stderr`, JAR path, and startup scripts. Never switch to `none` during investigation.

### 6.2. Stage 2: Did the Agent Recognize Instrumentation?

Send a test request through a known endpoint and inspect the trace:

- Is there a server span?
- Are expected HTTP client/JDBC/message client spans present?
- Are span names and attributes reasonable?
- Is the framework/library version in the supported list for the current agent version?

If only spans from one library are missing, check its instrumentation name and toggle. If all spans are missing, review agent startup, SDK initialization, sampler, and exporter.

### 6.3. Stage 3: Is the SDK Exporting?

Check configuration:

- `OTEL_TRACES_EXPORTER`, `OTEL_METRICS_EXPORTER`, `OTEL_LOGS_EXPORTER`.
- `OTEL_EXPORTER_OTLP_ENDPOINT` or per-signal endpoints.
- `OTEL_EXPORTER_OTLP_PROTOCOL`.
- TLS certificates, authentication headers, and timeouts.
- Whether the sampler keeps the trace.

To isolate issues, you can temporarily disable a signal exporter in a test environment using `none`, but record the prior configuration and restore it after testing. Do not use disabling an exporter as a permanent workaround for connectivity errors.

### 6.4. Stage 4: Is the Collector Receiving and Forwarding?

Cross-check three places:

1. Java Agent internal logs.
2. Collector logs and internal metrics.
3. Backend ingestion/error logs.

If the agent reports export success while the backend has no data, check the Collector receiver, pipeline signal, processor filters, exporter endpoint, and backend rejections. If the Collector receives no requests, check DNS, network, port, protocol, TLS, and endpoint path.

## 7. Protocol and Endpoint Notes When Investigating Exporters

Java Agent version 2.0 and later use `http/protobuf` as the default protocol for OTLP; older configurations may assume gRPC. When configuring the endpoint, ensure the Collector has the matching receiver enabled:

| Protocol | Common Default Port | Corresponding Receiver |
|---|---:|---|
| OTLP/gRPC | 4317 | `otlp.protocols.grpc` |
| OTLP/HTTP | 4318 | `otlp.protocols.http` |

Example Java Agent v2+ configuration sending over OTLP/HTTP:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318 \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
OTEL_SERVICE_NAME=orders-api \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

If you must use gRPC, set `OTEL_EXPORTER_OTLP_PROTOCOL=grpc` and verify the gRPC receiver is listening on the corresponding endpoint/port. Do not change only the port without changing the protocol.

For OTLP/HTTP, the general endpoint and per-signal endpoints follow different path rules. When using `OTEL_EXPORTER_OTLP_ENDPOINT`, the exporter appends the standard signal path automatically; when using a signal-specific endpoint such as `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, provide the exact URL for that signal. Check the exporter/version documentation and any reverse proxy configuration.

## 8. Reading Diagnostic Logs Without Leaking Information

Debug logs may contain:

- JAR paths, classloaders, and class names.
- Package/framework names and library versions.
- Endpoints, hostnames, ports, or TLS details.
- Error details and stack traces.
- Some configuration values or environment metadata.

Before sharing logs:

- Remove access tokens, API keys, `Authorization` headers, and passwords.
- Mask internal hostnames/IPs if not needed by the recipient.
- Review URLs with query strings containing personal data.
- Do not send a full process environment dump.
- Extract only the segments relevant to the failure timestamp.
- Use a sharing channel with appropriate access controls and retention.

Do not place secrets on the command line where they can be exposed via process listings or diagnostic bundles. Prefer a secret manager or secured environment injection.

## 9. Performance Impact and Ending a Diagnostic Session

Debug logging increases log volume, I/O, and can affect latency/CPU. Unnecessary auto-instrumentation can also increase startup time, span count, memory allocation, and export volume.

Closing procedure:

1. Record the agent, JVM, framework versions, and relevant configuration.
2. Document symptoms, timestamps, and changes tested.
3. Disable `otel.javaagent.debug`.
4. Return `otel.javaagent.logging` to `simple` or the approved operational mode.
5. Restore modified instrumentation toggles and exporters.
6. Restart/roll out via standard procedure so the new configuration takes effect.
7. Verify traces/metrics/logs work normally and debug logs are no longer growing abnormally.

Do not let debug mode or selective instrumentation tests accidentally become production configuration.

## 10. Troubleshooting Matrix

| Symptom | Possible Cause | Check Step |
|---|---|---|
| No agent logs at JVM start | JAR not loaded, `logging=none`, `stderr` redirected, or logger mode failing | Check startup command, JAR path, `stderr`, and set `logging=simple` |
| Agent prints version only then no spans | No test requests, unsupported instrumentation, SDK/exporter error, or sampler dropping traces | Send test request, enable debug temporarily, check instrumentation and sampler |
| Debug property has no effect | Wrong property name, placed after `-jar`, wrong env var, or overridden by another source | Place JVM option before `-jar`, check `OTEL_JAVAAGENT_DEBUG` and precedence |
| Changing env var does not change value | `-D` system property has higher precedence | Check startup script and JVM args |
| Agent logs vanish in `application` mode | SLF4J binding, Logback/Log4j config, or incompatible classloader | Switch back to `simple`, check application logging |
| Missing JDBC spans | JDBC instrumentation disabled or unsupported driver/DataSource | Check `otel.instrumentation.jdbc.enabled` and supported libraries |
| Spans exist but backend does not see them | Sampler, exporter, Collector receiver, or backend ingestion | Check hop by hop with logs and metrics |
| Export error `connection refused` | Wrong DNS/port, Collector not bound, or wrong protocol | Check endpoint, OTLP receiver, and network |
| HTTP 404 when exporting OTLP | Wrong endpoint path / reverse proxy | Check general endpoint vs. signal-specific endpoint |
| TLS handshake error | Wrong CA, certificate, hostname, or mTLS credentials | Check trust chain and certificate rotation |
| Duplicate spans | Agent loaded twice, overlapping SDK/manual instrumentation, or two agents | Check JVM args and tracer ownership config |
| Slow startup or high CPU | Too much instrumentation, debug mode, or high telemetry volume | Disable debug, isolate instrumentation, and re-measure |
| Agent logs do not appear in OTLP Logs | Agent internal logs are not the Logs signal by default | Configure a separate Logs SDK/appender if export is needed |
| Trace breaks after disabling an instrumentation | Another instrumentation depends on the one disabled | Restore and check dependencies before enabling selectively |

## 11. Sample Investigation Workflow for Spring Boot

Suppose `orders-api` starts normally, yet traces do not appear in the backend:

1. Confirm the JVM runs the exact `opentelemetry-javaagent.jar` without duplicate agents.
2. Set `OTEL_JAVAAGENT_LOGGING=simple` to observe startup output.
3. Enable `OTEL_JAVAAGENT_DEBUG=true` in a test rollout.
4. Send an identifiable HTTP test request.
5. Check whether the agent creates a server span and expected child spans.
6. If no spans appear, check supported instrumentations and `otel.instrumentation.*` toggles.
7. If spans exist but are not exported, check sampler, endpoint/protocol, TLS, and exporter logs.
8. Verify the Collector receives the right signal, the pipeline does not filter data, and the exporter reaches the backend successfully.
9. Save evidence with secrets masked, disable debug, and roll back to normal configuration.

Crucially, do not change multiple configuration groups simultaneously. Changing one factor at a time ensures test results remain explainable and reversible.

## 12. Operational Checklist

- [ ] Pin Java Agent version and confirm JVM/framework compatibility.
- [ ] Confirm `-javaagent` is loaded only once in the target JVM.
- [ ] Understand agent internal logs differ from application logs and OTLP Logs.
- [ ] Use `simple` when needing startup diagnostics independent of the logging framework.
- [ ] Enable `otel.javaagent.debug=true` only during investigation.
- [ ] Check precedence of system properties, environment variables, and config file.
- [ ] Confirm properties are placed before `-jar` and spelled accurately.
- [ ] Disable instrumentation intentionally, understanding dependencies when enabling selectively.
- [ ] Verify OTLP protocol, port, endpoint path, and TLS.
- [ ] Cross-check agent logs, Collector logs/metrics, and backend ingestion.
- [ ] Mask secrets and sensitive data before sharing diagnostics.
- [ ] Disable debug and restore configuration after finishing investigation.

## Conclusion

OpenTelemetry Java Agent internal logs are a primary diagnostic source for agent loading, configuration, and instrumentation. Use `otel.javaagent.logging=simple` to inspect via `stderr`, `application` when integrating with the application's SLF4J logger, and `none` only when intentionally silencing agent logs. For deep investigation, enable `otel.javaagent.debug=true` briefly, verify configuration precedence, and isolate instrumentation per library. Then check the SDK exporter, OTLP protocol/endpoint, Collector, and backend in sequence. Always protect diagnostic logs, restore production configuration, and verify telemetry after concluding the investigation.

## References

- [OpenTelemetry Java Agent — Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java Agent — Getting started and troubleshooting](https://opentelemetry.io/docs/zero-code/java/agent/getting-started/)
- [OpenTelemetry Java Agent — Suppressing specific instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/disable/)
- [OpenTelemetry Java Agent — Performance](https://opentelemetry.io/docs/zero-code/java/agent/performance/)
- [OpenTelemetry Java Agent — Declarative configuration](https://opentelemetry.io/docs/zero-code/java/agent/declarative-configuration/)
