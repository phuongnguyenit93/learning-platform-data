# Attaching the Java Agent and Configuring Trace Export via OTLP

The OpenTelemetry Java Agent enables adding tracing to many Java applications without modifying individual HTTP, JDBC, or framework calls in source code. The agent is loaded into the JVM using the `-javaagent` option, automatically instruments supported libraries, creates spans, and sends traces over the OpenTelemetry Protocol (OTLP). Jaeger v2 ingests OTLP data through a receiver based on the OpenTelemetry Collector, then processes and stores traces according to the configured pipeline.

For a stable integration, select a Java Agent version compatible with the JVM and frameworks, declare the service identity using Resource attributes, configure the proper OTLP endpoint and protocol, and verify the entire path from the application to the Jaeger UI. This article focuses on Java Agent configuration and exporting traces via OTLP in host, container, and Kubernetes environments.

## 1. How Does the Java Agent Work?

The OpenTelemetry Java Agent is a Java agent loaded at JVM startup. It uses Java's instrumentation mechanism to integrate with common libraries and frameworks, such as HTTP server/client, JDBC, messaging, and several application frameworks. When the application calls supported APIs, the agent creates spans, propagates trace context across components, and exports telemetry without requiring changes to business code.

Basic data flow:

```mermaid
flowchart LR
    A["Java Application"] --> B["OpenTelemetry Java Agent"]
    B --> C["Instrumentation<br/>HTTP, JDBC, framework"]
    C --> D["OpenTelemetry SDK<br/>Spans and Resource"]
    D --> E["OTLP exporter"]
    E -->|"gRPC or HTTP"| F["Jaeger v2 OTLP receiver"]
    F --> G["Collector pipeline"]
    G --> H["Storage"]
    H --> I["Jaeger Query / UI"]
```

The Java Agent bundles the SDK and built-in instrumentations. By default, the agent can create spans for incoming application requests, outgoing HTTP calls, JDBC queries, and operations from supported libraries. Trace context is typically propagated through W3C Trace Context headers so different services can link spans into the same trace.

The agent does not need a separate Jaeger-specific exporter to send traces. It uses the OTLP exporter; Jaeger v2 receives OTLP at its ingress. This integration approach keeps the application backend-agnostic: if you later change the Collector or backend, you can adjust the endpoint and pipeline without altering instrumentation in source code.

Automatic instrumentation has limits. Unsupported libraries, incompatible framework versions, or internal application operations may not produce spans as expected. When you need to observe specific business logic, you can add manual instrumentation using the OpenTelemetry API.

## 2. Preparing the Java Agent and Checking Compatibility

Download the Java Agent artifact from an official OpenTelemetry Java Instrumentation release and place the JAR file in a location readable by the JVM process. In production deployments, pin a specific version and verify the checksum or artifact source per your organization's software management policy. Avoid automatically downloading the latest version on every startup, as instrumentation behavior can change between releases.

Example path on a host:

```text
/opt/otel/opentelemetry-javaagent.jar
```

Before deploying, check:

- Java/JVM versions supported by the agent.
- Key frameworks, servers, and libraries have corresponding instrumentation.
- The agent version has been tested with the application version and dependencies in use.
- The exporter configuration and OTLP protocol are supported by the SDK bundled with the agent.
- Security policies and artifact update procedures in the production environment.

The agent is loaded into the JVM at startup. You cannot attach `-javaagent` to an already running JVM and expect instrumentation to appear automatically. To enable or modify the agent, restart the Java process with the appropriate arguments. When running multiple applications on the same host, each process can use its own agent configuration.

Do not attach multiple instrumentation agents performing the same function without checking compatibility. Another agent may also modify bytecode or interfere with class loading; ordering and interactions between agents can cause conflicts. Test in staging, monitor startup logs, and confirm spans are created properly before rolling out broadly.

## 3. Basic Configuration via Environment Variables

The Java Agent reads configuration from system properties or environment variables following OpenTelemetry conventions. Key variables for sending traces to Jaeger v2 include:

| Variable | Purpose | Example |
|---|---|---|
| `OTEL_SERVICE_NAME` | Logical name of the service | `checkout` |
| `OTEL_RESOURCE_ATTRIBUTES` | Additional Resource attributes | `service.namespace=commerce,service.version=2.4.0,deployment.environment.name=production` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Shared base OTLP endpoint | `http://jaeger-v2.observability.svc:4317` |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | Exporter protocol | `grpc` |
| `OTEL_TRACES_EXPORTER` | Enabled trace exporter | `otlp` |
| `OTEL_TRACES_SAMPLER` | Sampling policy | `parentbased_traceidratio` |
| `OTEL_TRACES_SAMPLER_ARG` | Sampler argument, e.g., ratio | `0.10` |

Example environment configuration for a Java application:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=2.4.0,deployment.environment.name=production"
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2.observability.svc.cluster.local:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
```

In this example, the endpoint uses port 4317 for OTLP gRPC. Jaeger v2 must have the gRPC receiver enabled on the corresponding port, and the Kubernetes Service must forward the correct port. If using OTLP HTTP, select the corresponding endpoint and protocol as shown later.

`OTEL_SERVICE_NAME` sets the service name in the Resource. Fields like `service.version` and `deployment.environment.name` help distinguish versions and environments when investigating traces. Use stable, consistent values across replicas; do not embed pod names or release numbers into `service.name`.

Do not place secrets in `OTEL_RESOURCE_ATTRIBUTES`. The Resource is transmitted with telemetry and can appear in the Jaeger UI or other observability systems. Avoid writing tokens, passwords, cookies, emails, user IDs, or sensitive business data into attributes.

## 4. Launching the Application with -javaagent

You can pass the agent and configuration via environment variables and start the application with the Java command:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar checkout-service.jar
```

If you want to pass configuration directly via system properties, use the `-D` prefix:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout \
  -Dotel.exporter.otlp.endpoint=http://localhost:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar checkout-service.jar
```

System properties and environment variables use different formats: environment variables typically use uppercase and underscores, whereas system properties use the `otel.` prefix and dots. Avoid declaring the same property in multiple places with different values; standardize on a single configuration source for easier management.

You can enable agent debug logging during verification using:

```bash
OTEL_JAVAAGENT_DEBUG=true
```

Debug mode shows agent initialization, instrumentation, and the exporter. Debug logs can be very verbose, so enable them only temporarily in testing environments or during controlled diagnostics. Do not leave debug enabled long-term in production without evaluating the impact on performance and log volume.

## 5. Choosing OTLP gRPC or OTLP HTTP

The Java Agent can export traces via OTLP gRPC or OTLP HTTP depending on configuration and receiver capabilities.

| Characteristic | OTLP gRPC | OTLP HTTP |
|---|---|---|
| Exporter protocol | `grpc` | `http/protobuf` |
| Common default port | `4317` | `4318` |
| Trace endpoint | Base endpoint, SDK uses OTLP RPC service | Base endpoint has `/v1/traces` appended; dedicated endpoint may contain full path |
| Transport payload | Protobuf over gRPC | Protobuf over HTTP |
| Suitable for | Internal Collector communication, gRPC-supported networks | HTTP-preferred environments, proxies, or HTTP infrastructure |

gRPC configuration:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2.observability.svc.cluster.local:4317
```

HTTP with Protobuf configuration:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2.observability.svc.cluster.local:4318
```

When using the shared `OTEL_EXPORTER_OTLP_ENDPOINT`, the SDK constructs per-signal endpoints; for OTLP HTTP, the `/v1/traces` path is appended per exporter convention. If using the signal-specific `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` variable, provide the full trace URL, including the `/v1/traces` path when using HTTP. Read the documentation for your deployed Java Agent version to confirm endpoint details and defaults.

Do not configure a gRPC exporter to point to the HTTP port or an HTTP exporter to point to the gRPC port. If the receiver enables both protocols, each protocol still requires its matching endpoint. For HTTPS or TLS/mTLS, configure certificates and trust stores appropriately; do not disable TLS verification just to bypass certificate errors.

## 6. Deploying in Docker

In containers, the agent JAR must be present in the image or mounted into the container. One approach is packaging the agent alongside the application image:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY opentelemetry-javaagent.jar /otel/opentelemetry-javaagent.jar
COPY checkout-service.jar /app/checkout-service.jar

ENV OTEL_SERVICE_NAME=checkout
ENV OTEL_EXPORTER_OTLP_PROTOCOL=grpc
ENV OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2:4317

ENTRYPOINT ["java", "-javaagent:/otel/opentelemetry-javaagent.jar", "-jar", "/app/checkout-service.jar"]
```

This example assumes the `jaeger-v2` Service is resolvable on the same network and the gRPC receiver listens on port 4317. In real systems, the endpoint is typically passed through deployment configuration so the same image can run across multiple environments.

Do not bake environment-specific credentials or certificates into the image. Mount secrets or inject them via the platform's secret management mechanism. Pin the agent version during the build so deployments remain reproducible and rollback-safe.

If the agent is mounted from a volume, check file read permissions and absolute paths. The JVM will fail to start if the JAR does not exist or cannot be read; this error differs from exporter errors where the application starts but fails to send traces.

## 7. Deploying on Kubernetes

In Kubernetes, the Java Agent can be introduced into a container by baking it into the image or mounting it from a volume. Environment variables configuring the service name and OTLP endpoint can come from the Deployment, ConfigMap, or Secret depending on data sensitivity.

Simplified Deployment example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: commerce
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:2.4.0
          env:
            - name: OTEL_SERVICE_NAME
              value: checkout
            - name: OTEL_RESOURCE_ATTRIBUTES
              value: service.namespace=commerce,service.version=2.4.0,deployment.environment.name=production
            - name: OTEL_EXPORTER_OTLP_PROTOCOL
              value: grpc
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: http://jaeger-v2.observability.svc.cluster.local:4317
          command: ["java"]
          args:
            - "-javaagent:/otel/opentelemetry-javaagent.jar"
            - "-jar"
            - "/app/checkout-service.jar"
```

This is an illustrative example; the image must actually contain the JAR at `/otel/opentelemetry-javaagent.jar` and the application at `/app/checkout-service.jar`. The `jaeger-v2` Service must expose OTLP gRPC port 4317 and the receiver must bind on an interface allowing application pods to connect.

If using OTLP HTTP, change the protocol to `http/protobuf` and the endpoint to the HTTP port address, usually 4318. Verify Service port, targetPort, and NetworkPolicy for the proper protocol. Do not use `localhost` to point to Jaeger inside an application pod unless Jaeger or the Collector actually runs in the same network namespace.

With multiple Java services, use a consistent convention for `service.namespace` and `deployment.environment.name`, while giving each application its own `service.name`. The version should reflect the actual running image or artifact. You can use the Downward API or Resource detectors to enrich pod metadata when needed, but evaluate cardinality and data policies before sending.

## 8. Sampling, Propagation, and Adding Instrumentation

The Java Agent can sample traces directly within the application. For example, the `parentbased_traceidratio` sampler preserves the parent span's sampling decision if present, while applying the configured ratio to new traces:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

A ratio of `0.10` corresponds to roughly 10% of new traces selected under this policy; actual results depend on traffic and trace IDs. Sampling in the SDK helps reduce outbound data volume, but traces dropped at the source cannot be recovered by Jaeger v2. If you want decisions based on final error status or latency, design tail sampling at the Collector by routing all spans of the same trace to the same sampler.

The Java Agent supports W3C Trace Context and baggage propagation under common defaults. This allows traces to link across HTTP calls between services with compatible instrumentation. If a system uses a different propagation format, configure uniform propagators across the relevant services. Do not mix header formats arbitrarily, as traces can split into independent traces.

When you need to describe business logic that auto-instrumentation does not know about, you can add manual spans using the OpenTelemetry API. Simplified Java example:

```java
Tracer tracer = GlobalOpenTelemetry.getTracer("checkout-business");

Span span = tracer.spanBuilder("validate-order").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("app.order.item_count", 3);
    validateOrder();
} catch (RuntimeException e) {
    span.recordException(e);
    span.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    span.end();
}
```

This example assumes the application has the appropriate OpenTelemetry API dependency and required imports. When using the Java Agent, the API can be accessed through the OpenTelemetry API bridged by the agent, but follow the integration pattern and dependency version recommended by the agent documentation. Do not create a separate SDK provider if the agent already manages the global provider, unless you have an explicit design for multiple telemetry pipelines.

## 9. Verifying Traces on Jaeger v2

After the application starts, verify step by step:

1. **JVM loads the agent:** check startup logs to confirm the `-javaagent` flag points to a valid JAR and the agent initialized successfully.
2. **Instrumentation creates spans:** make an HTTP request or JDBC operation with supported instrumentation; verify the agent has not disabled the corresponding instrumentation.
3. **Resource is accurate:** inspect `service.name`, `service.version`, namespace, and environment.
4. **Exporter connects:** check endpoint, port, protocol, TLS, and export error logs.
5. **Jaeger ingests data:** check OTLP receiver metrics/logs and the Collector pipeline.
6. **Storage writes data:** verify the storage exporter works with no backend errors.
7. **UI can query:** select the proper service and time range, then open a trace to inspect spans and parent-child relationships.

A practical test is generating an identifiable request and then searching for the corresponding service in the Jaeger UI. If the service does not appear, check the exporter and receiver first. If the service appears but no traces show up in the expected time window, check sampling, filters, and the search time range. If a trace has a server span but lacks HTTP client or JDBC spans, verify the corresponding instrumentation, library version, and instrumentation disable properties.

Jaeger v2 may receive traces via the OTLP receiver, but traces still pass through processors and exporters to storage. Therefore, agent logs reporting successful export only prove the request was sent to the endpoint; verify the Jaeger-side pipeline to confirm data is stored and queryable.

## 10. Diagnosing Java Integration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| JVM fails to start | Wrong agent JAR path, unreadable file, or JVM incompatibility | Check file, read permissions, Java version, and startup logs |
| Agent runs but no spans | Unsupported framework, instrumentation disabled, or requests bypass instrumented libraries | Check framework version, instrumentation disable settings, and agent logs |
| Exporter reports connection refused | Wrong host/port or receiver not listening | Check Service, endpoint, protocol, and Jaeger v2 receiver |
| HTTP 404 or parse error | Wrong path, Content-Type, or wrong protocol | Confirm OTLP HTTP uses path `/v1/traces` and the HTTP receiver |
| gRPC unavailable | Pointing to HTTP port, wrong TLS, or blocked by network policy | Check port 4317, TLS, DNS, and network |
| Trace split into multiple parts | Propagation context not passed or headers stripped by proxy | Check W3C Trace Context and proxy configuration |
| Only a small fraction of traces seen | SDK sampler, Collector filter, or tail sampling | Check sampler and pipeline policies |
| Service present but missing child spans | Downstream library instrumentation inactive or disabled | Check instrumentation modules, class loading, and dependencies |

When debugging is needed, briefly enable `OTEL_JAVAAGENT_DEBUG=true` and read the agent initialization logs. Correlate application logs with Collector metrics such as spans received, spans exported, export errors, and spans dropped. If the agent reports send failures, fix the endpoint and connectivity. If the Collector receives data but Jaeger does not display it, inspect processors, storage exporter, and Query.

Do not enable payload logging or full telemetry debugging in production without assessing sensitive data exposure. Traces may contain URLs, business attributes, and error details. When sharing logs for investigation, strip tokens, personal identifiers, and credentials.

## 11. Pre-Production Checklist

- Pin the Java Agent version and confirm compatibility with the JVM, frameworks, and key libraries.
- Load the agent with `-javaagent` in the startup command of every replica needing tracing.
- Set a stable `OTEL_SERVICE_NAME` and add `service.version`, `service.namespace`, and `deployment.environment.name`.
- Choose OTLP gRPC or HTTP matching the Jaeger v2 receiver; verify port, endpoint, and path.
- Ensure Jaeger v2 enables the OTLP receiver, trace pipeline, and storage exporter.
- Verify DNS, Service, NetworkPolicy, TLS, and authentication in Kubernetes.
- Evaluate sampling so essential traces for investigation are not dropped.
- Confirm propagation across HTTP and spans from critical dependencies.
- Control cardinality and remove sensitive data from Resource, spans, and events.
- Monitor agent logs, Collector metrics, export errors, queues, and Jaeger UI queryability.

When the Java Agent is properly loaded, the Resource accurately reflects the service, and the exporter sends OTLP to the Jaeger v2 receiver, the application can produce traces without modifying most source code. Combining auto-instrumentation with manual spans for business logic, consistent propagation, and end-to-end pipeline verification ensures Java traces provide sufficient context to analyze latency, errors, and inter-service relationships.
