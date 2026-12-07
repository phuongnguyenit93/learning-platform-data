# Enabling or Disabling Traces, Metrics, and Logs Exports Separately

OpenTelemetry has three main signals: traces, metrics, and logs. A Java/Spring Boot application may need to send all three signals, or only one or two depending on operational goals. The OpenTelemetry SDK allows configuring exporters per signal so an application can export traces without exporting metrics, keep sending logs while pausing traces, or disable a pipeline completely.

Distinguish between **disabling export**, **disabling instrumentation**, and **disabling the entire SDK**. These are three actions with different scopes. Choosing the right scope reduces traffic and cost while retaining the signals needed to diagnose the system.

## 1. Three Independent Pipelines

The OpenTelemetry SDK manages separate pipelines for traces, metrics, and logs. Each pipeline has processing and export mechanisms suited to that signal's model.

| Signal | API / Data Source | Processing Components | Common Export Destination |
| --- | --- | --- | --- |
| Traces | Tracer, Span, and auto/manual instrumentation | Sampler, SpanProcessor | OTLP Collector or trace backend |
| Metrics | Meter and instruments such as Counter, Histogram | Aggregation, View, MetricReader | OTLP Collector or metrics backend |
| Logs | Log record API or logging bridge | LogRecordProcessor | OTLP Collector or log backend |

Each pipeline can be configured independently. For example, a service can:

- Send traces and metrics via OTLP, without sending logs through OpenTelemetry.
- Send logs and traces while pausing metrics during a testing phase.
- Send only metrics to monitor a worker's load level.
- Send all three signals in production while using separate endpoints or credentials per infrastructure requirements.

Disabling one pipeline does not automatically disable the other two. However, pipelines can still share a Resource and common settings such as endpoint, protocol, or headers when both use OTLP.

## 2. Configuring Exporters Per Signal

Standard environment variables commonly used to select exporters:

| Environment Variable | Controls |
| --- | --- |
| `OTEL_TRACES_EXPORTER` | Exporter for traces |
| `OTEL_METRICS_EXPORTER` | Exporter for metrics |
| `OTEL_LOGS_EXPORTER` | Exporter for logs |

The value `none` means no exporter is configured for that signal. The value `otlp` selects the OTLP exporter when the SDK or agent has a compatible exporter on the classpath. Other exporter values depend on the implementation, version, and packaged modules.

Example exporting only traces and metrics:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
```

Example exporting only logs:

```bash
OTEL_TRACES_EXPORTER=none
OTEL_METRICS_EXPORTER=none
OTEL_LOGS_EXPORTER=otlp
```

Example exporting only metrics:

```bash
OTEL_TRACES_EXPORTER=none
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
```

To send all three signals over OTLP:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
```

These examples assume the running Java agent or SDK version supports the selected values and includes the required exporters. Check the documentation for your exact version, especially for the Logs API and Logs SDK since support levels can differ across releases.

Do not rely on default values when the goal is to explicitly enable or disable a signal. Declare each signal's exporter explicitly in environment configuration so behavior stays consistent across local, staging, and production.

## 3. Distinguishing Disabling an Exporter, Disabling Instrumentation, and Disabling the SDK

This is the most important distinction when tuning configuration.

| Action | Scope | Example |
| --- | --- | --- |
| Disable a signal's exporter | No export path configured for that signal | `OTEL_TRACES_EXPORTER=none` |
| Disable an instrumentation module | Prevent an automatic integration from creating telemetry | `otel.instrumentation.jdbc.enabled=false` |
| Disable the entire SDK | Disable the SDK across signals | `OTEL_SDK_DISABLED=true` |

### 3.1 Disabling an Exporter

Example:

```bash
OTEL_TRACES_EXPORTER=none
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
```

This configuration stops exporting traces through the configured exporter, while metrics and logs can still be sent. It does not mean all trace instrumentation in the application is removed or Trace API calls vanish. Application code and libraries may still invoke the API; the actual effect on data creation and processing depends on the SDK, agent, and pipeline in use.

If the goal is to reduce network traffic to the Collector, disabling the exporter at the source prevents that signal's data from leaving the application. Filtering only at the Collector still sends data across the network from the application to the Collector before dropping it.

### 3.2 Disabling Specific Instrumentation

The Java agent supports enabling/disabling individual instrumentation modules. For example, disabling JDBC instrumentation:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
```

In this case, traces from other instrumentations can still be exported while the specific JDBC integration is disabled. Exact property names and controllability depend on the module and agent version. The equivalent system property can be used:

```bash
-Dotel.instrumentation.jdbc.enabled=false
```

This adjusts telemetry generation for a specific library type. It differs from keeping instrumentation active while not exporting traces.

### 3.3 Disabling the Entire SDK

```bash
OTEL_SDK_DISABLED=true
```

This configuration has a global scope and is inappropriate if the application still needs to send one of the signals. Use it only when you want to disable the SDK according to the behavior supported by the running implementation. Check your Java agent or SDK version docs to confirm exact behavior.

If the goal is simply to stop logs or metrics, use the signal-specific exporter variable instead of disabling the entire SDK.

## 4. Configuring Endpoint and Protocol

When one or more signals use OTLP, a shared endpoint can be used:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Or configure OTLP/HTTP:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Common default Collector ports are 4317 for OTLP/gRPC and 4318 for OTLP/HTTP. The actual endpoint must match the running receiver and the application's network.

If each signal needs its own endpoint, use the per-signal configuration variables:

| Variable | Scope |
| --- | --- |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Traces endpoint |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | Metrics endpoint |
| `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | Logs endpoint |

Signal-specific endpoint variables take higher precedence than the shared endpoint under OTLP configuration rules. With OTLP/HTTP, a signal-specific endpoint may need to be the full URL including the signal path; follow the endpoint rules of the exporter in use to avoid appending paths twice.

Example sending traces to Collector A, metrics to Collector B, and disabling logs:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none

OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-collector:4317
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-collector:4317
```

When using per-signal endpoints, verify that each target Collector has a receiver for that protocol and signal. Do not configure an endpoint for a signal whose exporter is set to `none`, as that endpoint will not create an export pipeline.

## 5. Configuring a Shared Resource Across Signals

Even when enabling or disabling pipelines individually, active signals still need accurate Resource attributes so the backend can identify the data emitter.

Example:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=production,service.namespace=commerce
```

The Resource describes the service or instance producing telemetry. When traces and metrics are both sent, they should share a consistent Resource so the backend can group by `service.name`, `service.version`, and environment.

Do not use the Resource to represent per-request or per-log state. Those values belong to span attributes, log attributes, or metric attributes respectively.

## 6. Configuration Examples by Operational Need

### 6.1 Traces and Metrics Only

An API service needs traces to investigate requests and metrics to monitor load, while logs continue going through an existing logging system:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Logs do not pass through the application's OpenTelemetry exporter. If the existing logging system still ships logs directly to a log backend, that pipeline continues running under its own configuration.

### 6.2 Metrics Only for a Background Worker

A queue worker may only need metrics on pending tasks, throughput, and errors. Traces and logs via OpenTelemetry are disabled:

```bash
OTEL_SERVICE_NAME=queue-worker
OTEL_TRACES_EXPORTER=none
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

This configuration fits when metrics suffice to monitor overall worker health. If you need to investigate a specific message, you can enable sampled traces or use another pipeline per operational policy.

### 6.3 Logs Only via OpenTelemetry

A service piloting log correlation might send logs over OTLP while traces and metrics continue being handled by another tool:

```bash
OTEL_TRACES_EXPORTER=none
OTEL_METRICS_EXPORTER=none
OTEL_LOGS_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Ensure a suitable logging bridge or instrumentation actually forwards log records to the OpenTelemetry Logs SDK. Enabling `OTEL_LOGS_EXPORTER=otlp` alone does not automatically guarantee all Logback, Log4j, or JUL logs are collected.

### 6.4 Enabling All Three Signals in Production

```bash
OTEL_SERVICE_NAME=payment-service
OTEL_RESOURCE_ATTRIBUTES=service.version=3.1.0,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.internal:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.05
```

Production endpoints require TLS and appropriate authentication. If the Collector requires headers or tokens, pass them via a secret manager or platform secret. Never write credentials directly in source code or images.

## 7. Configuration in Docker Compose

Exporter variables can be declared in the service's `environment` section:

```yaml
services:
  order-service:
    image: order-service:1.4.0
    environment:
      OTEL_SERVICE_NAME: order-service
      OTEL_RESOURCE_ATTRIBUTES: service.version=1.4.0,deployment.environment.name=staging
      OTEL_TRACES_EXPORTER: otlp
      OTEL_METRICS_EXPORTER: otlp
      OTEL_LOGS_EXPORTER: none
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
      OTEL_EXPORTER_OTLP_PROTOCOL: grpc
    depends_on:
      - otel-collector

  otel-collector:
    image: otel/opentelemetry-collector:latest
```

This snippet illustrates environment configuration; the Collector service requires an appropriate receiver and pipeline configuration in real deployments. Pin the Collector image to a tested version rather than using a mutable tag.

Docker Compose passes environment variables into the container, but the application must actually use the Java agent, SDK autoconfigure, or a starter that supports these variables. If the application only includes the OpenTelemetry API without an active SDK, exporter variables will not create pipelines automatically.

## 8. Configuration in Kubernetes

In Kubernetes, environment variables can be placed in the Pod template. The example below enables traces and metrics and disables logs:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: app
          image: order-service:1.4.0
          env:
            - name: OTEL_SERVICE_NAME
              value: order-service
            - name: OTEL_TRACES_EXPORTER
              value: otlp
            - name: OTEL_METRICS_EXPORTER
              value: otlp
            - name: OTEL_LOGS_EXPORTER
              value: none
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: http://otel-collector.observability.svc:4317
            - name: OTEL_EXPORTER_OTLP_PROTOCOL
              value: grpc
```

This is a condensed example. A production Deployment needs real container settings, image, Collector service, and network policies. If endpoints or headers contain sensitive information, use a Kubernetes Secret instead of hard-coding in the manifest.

Changing environment variables typically requires a Pod rollout for the JVM process to pick up the new settings. Monitor the rollout and verify data at the Collector after updating.

## 9. Disable Export at the Application or Filter at the Collector?

There are two common places to drop a signal:

| Location | Behavior | Impact |
| --- | --- | --- |
| Application/SDK | Do not configure an exporter for the signal | Data does not leave the process via that pipeline |
| Collector | Receive data, then filter or omit the pipeline | Data still consumes network and ingestion resources before being dropped |

Disabling at the application suits cases where a service does not need to emit that signal or you want to cut traffic at the source. Filtering at the Collector fits centralized policies across many applications or routing changes without editing each deployment.

The Collector can have independent pipelines for traces, metrics, and logs. To stop a signal from all sources, you can adjust the corresponding Collector pipeline. However, check whether other applications still send that signal before removing a shared receiver or exporter.

Do not rely on Collector filter processors as the sole security control for sensitive data. If data must never leave the application, prevent generating it or strip it at the source before sending.

## 10. Verifying Results After Changes

After enabling or disabling an exporter, verify both the configuration and the received data:

1. Check the actual environment variables of the JVM process.
2. Confirm the application starts and SDK/autoconfigure reports no errors.
3. Send a test request to generate a trace, metric, or log.
4. Check that the Collector receives only the expected signals from the service.
5. Verify the Resource on enabled signals still has the right `service.name` and environment.
6. Check exporter and Collector logs for endpoint, protocol, or authentication errors.
7. Check the backend to confirm enabled signals appear and disabled signals are no longer sent from the application pipeline.
8. Evaluate CPU, memory, and network usage after the change.

Do not conclude a signal is disabled just because a dashboard shows no data. The dashboard could be querying the wrong Resource, the Collector might not be forwarding, or the backend might be failing ingestion. Trace from the application through the Collector to the backend to pinpoint where data stops.

## 11. Common Configuration Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| All three signals disappear | `OTEL_SDK_DISABLED=true` or global SDK setting used | Check disable scope; use per-signal exporter variables only |
| Logs disabled yet logs still appear | Another logging pipeline still ships logs directly | Inspect appenders, agent logging integration, and separate log collectors |
| Traces disabled yet spans appear in backend | Data comes from another service or another pipeline | Filter by Resource/service instance and identify the source |
| Metrics do not appear | Metrics exporter set to none, reader unconfigured, or Collector lacks pipeline | Check MeterProvider, exporter, and Collector |
| Exporter reports implementation not found | `otlp` selected but exporter dependency missing | Add compatible exporter or use a packaged agent/starter |
| Cannot send to Collector | Endpoint, port, protocol, TLS, or DNS mismatch | Compare receiver and exporter configuration |
| Logs lack trace ID | Missing logging bridge or log emitted outside context | Check instrumentation and context propagation |
| Config change has no effect | Pod/JVM not restarted or setting overridden | Check actual runtime environment and rollout |

Some SDKs or agents log warnings when an exporter is unconfigured or a signal is unsupported. Inspect startup logs for your exact version rather than assuming all implementations behave identically.

## 12. Safe Configuration Change Procedure

When changing exported signals in production, follow a verifiable workflow:

1. Identify which signal needs disabling or enabling and the operational reason.
2. Check which dashboards, alerts, and investigation workflows depend on that signal.
3. Update the relevant `OTEL_*_EXPORTER` variable on the application or the Collector pipeline.
4. Roll out to a smaller environment or subset of instances first.
5. Verify data at the Collector and backend.
6. Monitor errors, cost, and diagnostic capability after the change.
7. Document the new configuration and rollback plan.

If the change applies to a single service, prefer configuring it in that service's deployment. If it is a system-wide policy, evaluate Collector pipelines and all emitters before updating.

## 13. Per-Signal Enable/Disable Checklist

- [ ] Clearly identify which of traces, metrics, or logs need to be sent.
- [ ] Declare exporters separately for each signal.
- [ ] Use `none` when you do not want an exporter configured for that signal.
- [ ] Do not confuse disabling an exporter with disabling instrumentation or disabling the whole SDK.
- [ ] Verify exporter dependencies and agent/SDK version support.
- [ ] Configure endpoint and protocol compatible with the Collector receiver.
- [ ] Keep Resource attributes consistent across enabled signals.
- [ ] Check for other logging pipelines to avoid duplicate shipping.
- [ ] Verify data at the Collector and backend after rollout.
- [ ] Prepare a rollback plan and monitor related dashboards/alerts.

Configuring exporters independently for traces, metrics, and logs gives Java/Spring Boot applications precise control over data leaving the process. By clearly distinguishing exporters, instrumentation, and the SDK, teams can tailor each signal to observability needs, cut unnecessary traffic, and maintain the essential data for cross-service request diagnostics.
