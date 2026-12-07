# Service Identity and Exporting Data from the Agent

OpenTelemetry Java Agent can automatically instrument many popular libraries in a Java application: HTTP servers/clients, JDBC, messaging, and supported frameworks. When the agent is loaded into the JVM, the application can emit traces and metrics without modifying individual library calls. For data to be useful in operations, the agent must know exactly which service is emitting telemetry and must send data to the right Collector or backend.

Two things must be configured explicitly: **service identity** and the **export pipeline**. Service identity indicates which service, version, environment, and instance the telemetry belongs to. Export configuration specifies which signals are exported, which OTLP protocol is used, which endpoint, which authentication headers, and whether the connection is protected by TLS.

In module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, the Java Agent is the automatic telemetry collection layer for Java/Spring Boot applications. Proper configuration ensures traces, metrics, and logs can be grouped under the same Resource and routed through the OpenTelemetry Collector to diagnose cross-service request flows.

## 1. Where Does the Java Agent Sit in the Telemetry Flow?

The Java Agent is loaded into the JVM using the `-javaagent` option. The agent initializes the OpenTelemetry SDK and installs instrumentation for supported libraries. Instrumentation generates spans, metrics, or log records depending on the integration; the SDK attaches the Resource and sends data via exporters.

```mermaid
flowchart LR
    A[Spring Boot application] --> B[OpenTelemetry Java Agent]
    B --> C[Instrumentation + SDK]
    C --> D[Resource / service identity]
    C --> E[OTLP exporters]
    E --> F[OpenTelemetry Collector]
    F --> G[Trace backend]
    F --> H[Metrics backend]
    F --> I[Logs backend]
```

The agent is not a telemetry storage backend. It collects and exports data to a Collector or a compatible OTLP destination. The Collector receives, processes, routes, and exports each signal to the appropriate storage system.

## 2. Service Identity and Resource Attributes

OpenTelemetry uses Resource to describe the entity emitting telemetry. Important service Resource attributes typically include:

| Attribute | Meaning | Example |
|---|---|---|
| `service.name` | Stable name of the logical service | `checkout-api` |
| `service.namespace` | Group or domain owning the service | `commerce` |
| `service.version` | Running application version | `2.4.1` |
| `service.instance.id` | Identifier of a specific instance | Pod UID or instance UUID |
| `deployment.environment.name` | Deployment environment | `production` |

`service.name` should remain stable across replicas of the same service. Do not put the pod name or hostname into `service.name`, because each replica would then be treated as a separate service. Use `service.instance.id` to distinguish individual instances.

`service.version` helps compare telemetry across releases. `service.namespace` groups services in the same domain. `deployment.environment.name` distinguishes development, staging, and production. These values should be managed from the deployment pipeline so pods do not independently set different names.

## 3. Setting the Service Name with `OTEL_SERVICE_NAME`

The simplest approach is to set the `OTEL_SERVICE_NAME` environment variable:

```bash
OTEL_SERVICE_NAME=checkout-api
```

Additional Resource attributes can be declared using `OTEL_RESOURCE_ATTRIBUTES`:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production
```

`OTEL_SERVICE_NAME` is a dedicated setting for `service.name` and takes precedence over a `service.name` value declared inside `OTEL_RESOURCE_ATTRIBUTES`. Specify the service identity in one place to avoid conflicting configurations.

If no service name is configured, the SDK may use a default such as `unknown_service` along with runtime details. Data can still be exported, but filtering by service and building dashboards becomes harder. Treat the service name as a mandatory setting for every workload.

## 4. Loading the Java Agent at JVM Startup

Download the Java Agent JAR from the OpenTelemetry Java Instrumentation release compatible with your application, pin the version in your build/deploy pipeline, and place the JAR where the JVM can read it. Launch the application with `-javaagent`:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
```

The agent must be loaded in the JVM launch command. You cannot enable the agent by adding an environment variable after the JVM is already running. With containers, the JAR is usually baked into the image or mounted from a managed volume.

Configuration can be passed via environment variables:

```bash
OTEL_SERVICE_NAME=checkout-api \
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production \
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar application.jar
```

On Windows PowerShell, declare environment variables using `$env:OTEL_SERVICE_NAME = "checkout-api"` before running the JVM. In Docker or Kubernetes, place them in the container environment configuration.

## 5. Configuring with JVM System Properties

Environment variable configurations generally have corresponding JVM system property forms. For example:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout-api \
  -Dotel.resource.attributes=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar application.jar
```

System properties are passed directly to the JVM and can override corresponding environment values. Environment variables are convenient for containers and deployment platforms; system properties are useful when setting configuration in startup commands. Avoid declaring the same key with two different values in multiple places because it complicates troubleshooting the effective configuration.

Do not pass tokens or passwords on the command line if the operating system allows other processes to read command arguments. Use secret injection or credential mechanisms supported by the platform.

## 6. Configuring OTLP Protocol and Endpoint

OTLP is the standard protocol for sending telemetry from the SDK/Agent to a Collector or OTLP-capable backend. Two commonly used transport protocols:

| Protocol | Common Default Port | Characteristics |
|---|---:|---|
| `grpc` | `4317` | Uses gRPC; endpoint is typically the receiver's host and port |
| `http/protobuf` | `4318` | Uses HTTP with Protobuf; endpoint uses per-signal paths |

Select the protocol using:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Or:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

The protocol on the Agent side must match the receiver enabled on the Collector. If the Collector only enables OTLP gRPC while the Agent sends HTTP/protobuf, export will fail even if hostname and port resolve.

## 7. General Endpoint and Per-Signal Endpoints

You can use a general endpoint for traces, metrics, and logs:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

With OTLP/HTTP, the exporter uses the general endpoint as a base URL and automatically appends signal-specific paths, such as `/v1/traces`, `/v1/metrics`, and `/v1/logs`.

If each signal needs a separate endpoint, use per-signal variables:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-gateway:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs-gateway:4318/v1/logs
```

Per-signal endpoints are used verbatim as configured; with HTTP/protobuf, provide the full corresponding path. Do not append the path twice. For gRPC, configure the endpoint to the gRPC receiver address and verify how the exporter handles endpoints in your active version.

Example configuring a general OTLP gRPC endpoint:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

This is a common setup when the Collector receives all three signals on the same OTLP receiver. If using separate gateways or backends per signal, configure per-signal endpoints for explicit routing.

## 8. Enabling or Disabling Exporters per Signal

The Java Agent can configure exporters separately for traces, metrics, and logs:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
```

Do not assume that enabling one exporter automatically enables all signals. Confirm which signals your agent version and integrations support. In particular, configuring a logs exporter does not mean every log statement from SLF4J/Logback is wired into the OpenTelemetry Logs SDK; an appropriate logging bridge/appender or integration is required.

If an environment only needs traces, you can disable metrics/logs exporters according to the configuration supported by your agent version. Disabling an exporter prevents sending unnecessary data, though it does not replace disabling unnecessary instrumentation if that instrumentation still causes overhead inside the application.

## 9. Configuring Headers, Authentication, and TLS

When the Collector requires tokens or routing headers, you can configure OTLP headers:

```bash
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20${OTEL_TOKEN}
```

Some environments use secret injection to construct the full header value instead of direct interpolation as shown. Encoding syntax and header parsing depend on the exporter; verify the exact format for the Java Agent version in use.

For HTTPS endpoints, use TLS and trusted certificates. Do not use settings that skip certificate verification in production. If using a private CA, provide the trust store or configure TLS in the manner supported by the Java runtime/exporter.

Do not print tokens in startup logs, public manifests, Docker image layers, or repositories. Use Kubernetes Secrets, a secret manager, or the platform's credential mechanism. Maintain a process for token rotation and credential revocation.

## 10. Example Collector Receiving OTLP and Forwarding to Backends

A Collector can receive all three signals through the same OTLP receiver and route them to respective backends:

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
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    tls:
      insecure: true
  otlp/metrics:
    endpoint: metrics-backend:4317
    tls:
      insecure: true
  otlp/logs:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
```

This example illustrates a Collector with both OTLP gRPC and HTTP receivers. `insecure: true` is only appropriate for test environments on protected networks; production requires TLS and authentication. Backends must support the protocol used by the exporter. Exporter names and TLS settings must be checked against the exact Collector distribution.

The agent sends data to the Collector; the Collector is responsible for routing to trace, metrics, and logs backends. Organizing it this way means the application only needs to know the Collector address, while backend topology can evolve independently.

## 11. Deploying in Docker

A Docker image can bundle the application and the Java Agent JAR. Environment configuration is passed when running the container:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY application.jar /app/application.jar
COPY opentelemetry-javaagent.jar /opt/otel/opentelemetry-javaagent.jar

ENTRYPOINT ["java", "-javaagent:/opt/otel/opentelemetry-javaagent.jar", "-jar", "/app/application.jar"]
```

Example container run:

```bash
docker run --rm \
  -e OTEL_SERVICE_NAME=checkout-api \
  -e OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=staging \
  -e OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317 \
  -e OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
  checkout-api:2.4.1
```

In Docker Compose, the hostname `otel-collector` must be a service name resolvable on the same network. Do not use `localhost` from the application container if the Collector runs in another container; `localhost` points to the application container itself.

## 12. Deploying in Kubernetes

In Kubernetes, `service.name` should remain stable per workload, while `service.instance.id` should distinguish pods or processes. You can inject the Pod UID into the environment via the Downward API:

```yaml
env:
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: OTEL_SERVICE_NAME
    value: checkout-api
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production,service.instance.id=$(POD_UID)
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://otel-collector.observability.svc:4317
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
```

Kubernetes expands `$(POD_UID)` in the value of the variable declared after `POD_UID`, so the Pod UID becomes `service.instance.id`. Do not use the Pod name as `service.name`; Pod UID only distinguishes instances.

If using Kubernetes resource detection, verify whether the Collector or agent detects namespace, pod, node, and container properly. Avoid adding the same Resource attribute by multiple detectors with different values. Service name should still be explicitly set rather than inferred from the pod name.

## 13. Using Resource Detection Without Corrupting Service Identity

Resource detectors can enrich telemetry with information from the process, host, container, Kubernetes, or cloud platform. These attributes help analyze where an instance runs. However, they do not replace `service.name`.

For example, a Resource might contain:

```text
service.name = checkout-api
service.namespace = commerce
service.version = 2.4.1
deployment.environment.name = production
service.instance.id = 7b3a...pod-uid
k8s.namespace.name = commerce-prod
k8s.pod.name = checkout-api-6d9f7c8d7b-abcde
```

Two pods of the same `checkout-api` share the same `service.name` but differ in `service.instance.id` and `k8s.pod.name`. The backend can aggregate at the service level or drill down to individual instances.

If multiple detectors write the same key, understand the SDK/Agent's Resource merge order and mechanism. Do not rely on accidental ordering to pick the right value; configure an authoritative source for key attributes.

## 14. Adding Custom Spans and Metrics with the Agent's Resource

Once the Java Agent initializes the OpenTelemetry SDK, application code can use the OpenTelemetry API to create additional spans or metrics. Obtain the global instance provided by the agent instead of creating an independent SDK:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class CheckoutService {
    private final Tracer tracer = GlobalOpenTelemetry.getTracer(
            "com.example.checkout", "2.4.1");

    public void submit(CheckoutCommand command) {
        Span span = tracer.spanBuilder("checkout.submit").startSpan();
        try (Scope scope = span.makeCurrent()) {
            validate(command);
            reserveInventory(command);
        } finally {
            span.end();
        }
    }
}
```

Custom spans created via the global API use the same SDK, Resource, and exporter configured by the agent. The scope name describes the library or component creating the instrumentation; `service.name` still comes from the process Resource.

Do not create a second `OpenTelemetrySdk` and register it globally if the agent already owns the global instance. Two independent SDKs can produce differing Resources, samplers, exporters, and pipelines, splitting telemetry sources or sending duplicate data.

## 15. Avoiding Duplicate Configuration and Duplicate Export

A process can accidentally run multiple agents or multiple SDKs/exporters. Cases to check:

- Java Agent added in both image entrypoint and `JAVA_TOOL_OPTIONS`.
- An agent loaded twice across two startup scripts.
- Application initializes its own SDK while the agent already initialized the global SDK.
- Agent exports OTLP to the Collector while another SDK exports the same spans/metrics to the same backend.
- Micrometer/Actuator and OpenTelemetry both record a metric with the same meaning.
- Logging appender and Logs API both export the same log event.

Choose one owner mechanism for the SDK/export pipeline per process. When using the Java Agent, let the agent manage the SDK and use the OpenTelemetry API for custom instrumentation. Add an independent SDK only when the architecture has an explicit reason and separate Resource, scope, sampling, and export paths are defined.

## 16. Debugging Agent Configuration and Export

When telemetry does not appear, check in order:

1. Did the JVM actually load the JAR via `-javaagent`?
2. Is the agent version compatible with the Java runtime and framework?
3. Was `OTEL_SERVICE_NAME` picked up; does the Resource have the correct `service.name`?
4. Is the exporter for the target signal enabled?
5. Does the protocol match the Collector's receiver?
6. Do hostname, port, DNS, network policy, and firewall allow the connection?
7. With HTTP/protobuf, do general or per-signal endpoints have the right paths?
8. Are TLS certificates, trust store, and authorization headers valid?
9. Is the Collector receiving data and does that signal's pipeline have an active exporter?
10. Is the backend filtering by service name, environment, or other Resource attributes?

You can enable Java Agent debug logs in a test environment to observe agent startup and loaded configuration. For example:

```bash
OTEL_JAVAAGENT_DEBUG=true
```

Or use the corresponding system property if supported by the agent version. Debug output may contain internal configuration details; do not leave it enabled long-term in production and do not share logs containing tokens or secrets.

## 17. Common Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Backend shows `unknown_service` | Missing `OTEL_SERVICE_NAME` or Resource service name | Set a stable service name |
| Every pod appears as a separate service | Using pod name as `service.name` | Keep logical service name; move pod identity to `service.instance.id` |
| Agent does not work | Missing `-javaagent`, wrong path, or incompatible agent | Check startup command and JAR |
| Cannot connect to Collector | Wrong DNS/port or protocol | Verify endpoint and gRPC/HTTP receiver |
| HTTP exporter returns 404 | Wrong path or incorrect general/per-signal endpoint semantics | Check `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Only traces appear | Metrics/logs exporter or integration not enabled | Check each signal and logging bridge |
| Data is duplicated | Two agents, SDKs, or export paths active simultaneously | Select one owning pipeline and remove redundant config |
| TLS handshake fails | Untrusted CA or certificate hostname mismatch | Configure valid trust chain and endpoint |
| Collector receives data but backend has none | Pipeline lacks exporter, exporter fails, or query filters mismatch | Check Collector telemetry and backend labels |

## 18. Pre-Production Java Agent Checklist

- Pin the Java Agent version and manage the JAR in the build/deploy pipeline.
- JVM loads exactly one agent via `-javaagent`.
- `service.name` is stable per logical service.
- `service.namespace`, `service.version`, `deployment.environment.name` are managed consistently.
- `service.instance.id` distinguishes individual instances rather than replacing `service.name`.
- OTLP protocol matches the Collector receiver.
- General and per-signal endpoints are configured with proper semantics.
- Traces, metrics, and logs exporters are enabled according to actual needs.
- Headers, TLS, and credentials are managed via a secret mechanism.
- Resource detection does not override critical identity attributes.
- Custom instrumentation uses the global OpenTelemetry provided by the agent.
- No second SDK, agent, or exporter is sending duplicate data.
- Collector has pipelines for each signal and appropriate destination backends.
- Debug mode is enabled only in a controlled manner in environments needing diagnosis.
- Verify Resource and service identity in the backend after deployment.

With `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, the Java Agent provides automatic instrumentation and a process-level configured SDK. `service.name` together with Resource attributes identifies which service emits telemetry; OTLP protocol, endpoint, exporter, and Collector pipelines determine where data goes. When identity is stable and each signal has one clear export path, traces, metrics, and logs can be correlated, grouped, and investigated consistently across Java/Spring Boot services.
