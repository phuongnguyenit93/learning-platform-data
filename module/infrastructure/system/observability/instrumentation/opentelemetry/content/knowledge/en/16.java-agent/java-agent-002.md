# Launching an Application with the -javaagent Argument

OpenTelemetry Java Agent lets you add instrumentation to a Java application as soon as the JVM starts. With Spring Boot, you can run an existing executable JAR by adding the `-javaagent` argument to the `java` command; the agent is loaded before the application's `main()` method runs and can instrument supported libraries without modifying individual calls in business code.

For Java/Spring Boot services, deployment typically involves three steps: placing the agent JAR file in a stable location, passing `-javaagent:/path/to/opentelemetry-javaagent.jar` to the JVM, and then configuring the Resource and OTLP exporter to send telemetry to the OpenTelemetry Collector. The agent can automatically generate spans and some metrics/log correlation for supported frameworks; the actual scope depends on the agent version, libraries, and active configuration.

## 1. `-javaagent` Operates at the JVM Startup Stage

Java supports Java Agents via the `-javaagent:<jarpath>[=<options>]` command-line option. The JVM reads the JAR manifest to locate the `Premain-Class` entry point, then invokes the agent's `premain()` before calling the application's `main()`. OpenTelemetry Java Agent uses this mechanism to register instrumentation and monitor libraries in the process.

```mermaid
flowchart TD
    A[Run java command] --> B[JVM reads -javaagent]
    B --> C[Load opentelemetry-javaagent.jar]
    C --> D[Invoke agent premain]
    D --> E[Initialize configuration and instrumentation]
    E --> F[Run Spring Boot main]
    F --> G[Application handles requests]
    G --> H[Agent generates telemetry for supported libraries]
    H --> I[OpenTelemetry SDK and OTLP exporter]
    I --> J[OpenTelemetry Collector]
```

Because the agent must be loaded before the application and target libraries initialize, `-javaagent` must be placed in the JVM launch command. Adding this argument to `application.properties`, `SpringApplication.run()`, or as arguments passed to the application after `-jar` will not load the agent.

The agent JAR is a JVM deployment component, not a Spring Boot JAR file and not a dependency discovered automatically by Spring. The application can keep its executable JAR unchanged; the process is instrumented when launched by the JVM with the agent argument.

## 2. Preparing the OpenTelemetry Java Agent File

Download the appropriate OpenTelemetry Java Agent release from the project's official distribution source. The artifact is typically named `opentelemetry-javaagent.jar`. In production environments:

- Choose and pin a specific version rather than downloading `latest` on every deploy.
- Store the agent JAR in an artifact repository or a controlled image build pipeline.
- Verify checksums or signatures according to your organization's supply-chain process.
- Ensure the JVM user has read permissions on the agent file.
- Record the agent version alongside the JDK, Spring Boot, and key library versions.
- Update the agent as a separate deployment component with compatibility testing.

Example file layout on a Linux machine:

```text
/opt/otel/
  opentelemetry-javaagent.jar
/srv/order-service/
  order-service.jar
```

Do not place the agent JAR in a temporary directory that might be cleaned between restarts. For containers, copy the agent into the image at a fixed path so `-javaagent` always points to the same location.

## 3. Launching a Spring Boot Executable JAR

The `-javaagent` argument must be placed among the JVM options, before `-jar` and the application filename. For example:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -jar /srv/order-service/order-service.jar
```

Order to distinguish:

| Command Part | Meaning |
|---|---|
| `java` | Launches the JVM |
| `-javaagent:...jar` | Loads the agent before running the application |
| `-Dotel...` | System properties used to configure OpenTelemetry |
| `-jar order-service.jar` | Runs the Spring Boot executable JAR |

If `-Dotel.service.name` is placed after the JAR name, Spring Boot may treat that value as an application argument instead of a JVM system property. Place all JVM options before `-jar`.

### Using Environment Variables

You can configure using environment variables instead of system properties:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar /srv/order-service/order-service.jar
```

Environment variables separate configuration from the command line and fit well with containers/orchestrators. With OpenTelemetry Java Agent 2.x, the default protocol is typically `http/protobuf`; however, you should explicitly declare the protocol and endpoint in deployment configuration rather than relying on version defaults.

Both system properties and environment variables can configure the agent. If the same property is declared in multiple places, understand the configuration precedence order in the version you use; avoid setting conflicting values across the command line, environment, and configuration files.

## 4. Choosing the OTLP Endpoint Matching the Protocol

The Java Agent exports telemetry using the configured exporter. Two common OTLP transports are gRPC and HTTP Protobuf. The endpoint and path placement differ:

| Protocol | Common Collector Port | General Endpoint |
|---|---:|---|
| `grpc` | `4317` | `http://otel-collector:4317` |
| `http/protobuf` | `4318` | `http://otel-collector:4318` |

For HTTP Protobuf, the general endpoint is a base URL; the exporter automatically appends the per-signal path, such as `/v1/traces`, `/v1/metrics`, or `/v1/logs`. Do not append `/v1/traces` to the general endpoint if the exporter will automatically append paths per signal.

If you need separate endpoints per signal, each endpoint must be a full URL suitable for that signal:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-gateway:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs-gateway:4318/v1/logs
```

For gRPC, use the gRPC receiver endpoint, normally port `4317`; do not append HTTP `/v1/...` paths to a gRPC endpoint. The Collector must have the corresponding receiver and pipeline enabled. If the application runs in a container or Kubernetes, `localhost` usually points to the container/pod itself, so the endpoint needs to use a DNS/service name reachable from the application.

## 5. Configuring the Service Resource

Resource attributes describe the service and instance emitting telemetry. At a minimum, define a stable service name:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2
```

Commonly used attributes:

| Attribute | Example | Meaning |
|---|---|---|
| `service.name` | `order-service` | Logical name of the service |
| `service.namespace` | `commerce` | Service group or namespace |
| `service.version` | `1.4.2` | Application version |
| `deployment.environment.name` | `production` | Deployment environment |
| `service.instance.id` | Pod/instance ID | Distinguishes individual instances if configured or provided by detectors |

`OTEL_SERVICE_NAME` sets `service.name`; there is no need to repeat that key inside `OTEL_RESOURCE_ATTRIBUTES`. Resource values must be stable and follow a consistent convention across services so the backend can group telemetry accurately. Do not use the pod name for `service.name`; pod identity belongs in `service.instance.id` or infrastructure attributes.

## 6. Configuring with System Properties

If you need to set configuration directly in the JVM command, you can use the corresponding system properties:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.resource.attributes=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -jar order-service.jar
```

System property names use the `otel.` prefix; standard environment variable names use the `OTEL_` prefix and uppercase/underscore conversion rules. Use the exact property names supported by your agent version's documentation. Do not pass authentication tokens directly on the command line because process arguments may be visible to privileged users on the host.

## 7. Configuring via JAVA_TOOL_OPTIONS

Some platforms do not allow directly modifying the `java` command because the command line is generated by a script or runtime wrapper. You can use `JAVA_TOOL_OPTIONS` so the JVM picks up additional options automatically:

```bash
export JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar -Dotel.service.name=order-service -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 -Dotel.exporter.otlp.protocol=http/protobuf"

java -jar order-service.jar
```

The JVM reads `JAVA_TOOL_OPTIONS` during initialization. This is useful in certain application server environments, PaaS platforms, or containers with fixed entrypoints. However, this variable applies to every child JVM launched in the same environment, including helper tools or processes that do not need instrumentation. Set it only within the scope of the required process/container.

`JAVA_OPTS` is not a variable automatically read by the `java` command. It only takes effect when a platform's startup script explicitly expands it into JVM arguments. If configuring via `JAVA_OPTS`, check whether the actual entrypoint uses this variable.

## 8. Running in Docker

For a Spring Boot executable JAR, you can include the agent JAR in the image and add the argument to `ENTRYPOINT`:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY order-service.jar /app/order-service.jar
COPY opentelemetry-javaagent.jar /otel/opentelemetry-javaagent.jar

ENTRYPOINT [
  "java",
  "-javaagent:/otel/opentelemetry-javaagent.jar",
  "-jar",
  "/app/order-service.jar"
]
```

Set the endpoint and Resource via container or orchestrator environment variables:

```bash
docker run --rm \
  -e OTEL_SERVICE_NAME=order-service \
  -e OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production \
  -e OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
  -e OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318 \
  order-service:1.4.2
```

The container must join a network that can reach the Collector. If using Docker Compose, the Collector's service name can be used as the hostname within the same network. Do not configure `localhost:4318` if the Collector runs in a different container, unless appropriate port forwarding or network namespace sharing is in place.

## 9. Running in Kubernetes

In Kubernetes, the agent JAR is typically packaged inside the application image or provided via a managed volume/init container mechanism. Example container configuration:

```yaml
containers:
  - name: order-service
    image: registry.example.com/order-service:1.4.2
    command: ["java"]
    args:
      - "-javaagent:/otel/opentelemetry-javaagent.jar"
      - "-jar"
      - "/app/order-service.jar"
    env:
      - name: OTEL_SERVICE_NAME
        value: order-service
      - name: OTEL_RESOURCE_ATTRIBUTES
        value: service.namespace=commerce,deployment.environment.name=production
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: http/protobuf
      - name: OTEL_EXPORTER_OTLP_ENDPOINT
        value: http://otel-collector.observability.svc.cluster.local:4318
```

This is an illustrative container fragment of a Pod spec, not a complete Deployment manifest. Substitute the namespace, service DNS, and agent path for your cluster. If the agent is mounted on a volume, ensure the volume is ready before the Java container starts and the application user has read permissions on the file.

When deploying across multiple replicas, keep `service.name` identical across pods; use Resource detectors or platform configuration to distinguish instances. You can add Kubernetes metadata using appropriate detectors/Collector processors, but avoid putting arbitrary labels or annotations into Resource if they have high cardinality or contain unnecessary data.

## 10. The Agent and Automatic Instrumentation

Once loaded, the Java Agent can instrument supported libraries and frameworks, such as certain versions of Spring MVC/WebFlux, servlet containers, HTTP clients, JDBC, messaging clients, and logging frameworks. Instrumentation can create server/client spans, inject/extract context, collect some metrics, or populate trace context into MDC.

Instrumentation coverage is not uniform across all versions. Check the list of supported libraries and versions in the release documentation for the deployed agent. A custom library or a new framework version may not be instrumented automatically.

The Java Agent does not automatically create meaningful spans for every business step. If you need visibility into steps like `order.validate`, `pricing.calculate`, or `payment.policy_check`, the application can still add manual instrumentation using the OpenTelemetry API. Avoid creating spans that duplicate the HTTP, JDBC, or messaging spans already created by the agent.

## 11. Combining the Java Agent with Manual Instrumentation

The application can declare the `opentelemetry-api` dependency to create business spans or metrics in code. When running with the Java Agent, the manual API can use the OpenTelemetry instance provided by the agent via the agent's integration mechanism.

Example of a service creating a span for a business step:

```java
@Service
public class OrderValidationService {
    private final Tracer tracer;

    public OrderValidationService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
    }

    public void validate(Order order) {
        Span span = tracer.spanBuilder("order.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            validateBusinessRules(order);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

Constructor injection requires the application to have an appropriate `OpenTelemetry` bean. If using the standalone Java Agent without a registered Spring bean, you can obtain the global API after the agent initializes via the supported integration method. If using a starter/autoconfiguration, prefer injecting the bean provided by the starter. Do not create and register a second SDK solely to obtain a `Tracer`, as this can create two telemetry pipelines or two competing configuration sources.

## 12. Enabling/Disabling Instrumentation and Advanced Configuration

The Java Agent has specific configuration properties for instrumentation. You can disable a specific instrumentation when incompatibility is discovered or when the application already has another instrumentation mechanism. Property names and values depend on the module; consult the configuration documentation for the exact agent version.

Illustrative example of disabling JDBC instrumentation:

```bash
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
```

Do not disable instrumentation broadly just to fix a duplicate span without identifying the span source. Inspect the trace, identify the specific module, and change a single property at the narrowest scope.

The agent can also load extension JARs if the application needs to extend instrumentation:

```bash
OTEL_JAVAAGENT_EXTENSIONS=/opt/otel/extensions/custom-instrumentation.jar
```

Extensions must be compatible with the Java Agent version and the APIs they use. Pin extension versions, test in staging, and deploy under the same artifact control process as the main agent.

## 13. Securing Endpoints and Credentials

If the Collector requires authentication headers, you can configure OTLP headers via the corresponding environment variable or system property:

```bash
OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer ${OTLP_TOKEN}"
```

The example above assumes `OTLP_TOKEN` is supplied from a secret store or the platform's secret management mechanism. Do not write real tokens into Dockerfiles, source code, public manifests, or command lines that may be listed. Control read access to environments and secrets, rotate credentials, and use TLS when transmitting telemetry across untrusted networks.

For private CA certificates or mutual TLS, configure certificates according to the exporter and agent version capabilities. Do not disable TLS verification in production to bypass handshake errors; fix the CA, hostname, trust chain, or client certificate instead.

## 14. Verifying the Agent Is Loaded

After launching, verify both JVM startup and telemetry output:

1. Check that the agent file exists at the exact path and the JVM user has read permission.
2. Check that the actual command line has `-javaagent` before `-jar`.
3. Inspect startup logs to confirm the agent loaded with no premain or instrumentation initialization errors.
4. Verify `service.name`, `service.version`, namespace, and environment appear in the Resource.
5. Send a test HTTP request to the Spring Boot application.
6. Confirm the server span appears with a stable route name and the correct service Resource.
7. If the request calls downstream services or a database, check that client/JDBC spans are created when the library is supported.
8. Confirm the Collector receives OTLP data and the backend can query the trace.
9. Check metrics or log correlation separately if the workload requires those signals.
10. Restart the application and confirm the agent loads consistently across every replica.

You can enable agent debug logging during troubleshooting using the `otel.javaagent.debug=true` property. Enable it only temporarily because verbose logs can grow rapidly and expose configuration or metadata. Turn it back off once the issue is identified.

Seeing the agent in startup logs does not prove every instrumentation works. Send real requests through target libraries and confirm corresponding spans/metrics appear in the backend.

## 15. Common Launch Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| JVM reports agent JAR not found | Wrong path or unmounted volume | Check file path in container/host and read permissions |
| Agent is not loaded | `-javaagent` placed after `-jar` or passed as an application argument | Move the argument before `-jar` |
| Error invoking `premain` | Agent incompatible with JDK, corrupted agent JAR, or conflict with another agent | Verify checksum, JDK support, and agent version |
| App runs but no traces appear | Exporter unconfigured, sampler drops traces, or Collector unreachable | Check startup logs, endpoint, protocol, sampler, and Collector |
| Collector returns HTTP 404 | Duplicate `/v1/...` HTTP path or endpoint | Use general base endpoint or full per-signal endpoints |
| gRPC `UNAVAILABLE` | Wrong port, receiver not enabled, or proxy does not support gRPC | Check receiver, port 4317, and HTTP/2 routing |
| Service shows default name | `OTEL_SERVICE_NAME` or system property not set | Set `OTEL_SERVICE_NAME`/`otel.service.name` |
| Some libraries have no spans | Library version unsupported by agent or instrumentation disabled | Check support matrix and instrumentation properties |
| Duplicate spans | Agent and manual code instrument the same operation | Identify span owner and remove duplicate instrumentation |
| Logs not exported despite traces working | Log correlation and log export are distinct capabilities | Check appender/bridge and separate log pipeline |

## 16. Rollout and Rollback Procedure

Do not enable the agent across all of production at once without verifying compatibility. Deploy incrementally:

1. Pin the agent version and record JDK/Spring Boot/library versions.
2. Run in local or integration environments with `-javaagent` and a test Collector.
3. Measure startup time, CPU, memory, and throughput before/after adding the agent.
4. Inspect the trace tree, Resource, propagation, metrics, and exporter errors.
5. Roll out as a canary on a small subset of instances.
6. Monitor startup failures, latency, memory, dropped telemetry, and Collector errors.
7. Expand rollout once results are stable.
8. If severe issues occur, roll back by removing `-javaagent` or reverting to the previous image/agent version.

Keep the agent JAR and configuration as reproducible versioned artifacts. Rollback must restore both the agent version and related configuration, not merely delete an environment variable if the command line still includes `-javaagent`.

## 17. Pre-Production Checklist

- [ ] Agent JAR has a pinned version and verified checksum.
- [ ] `-javaagent` is in the JVM options before `-jar`.
- [ ] JVM user has read permission for the agent JAR.
- [ ] JDK and target libraries are compatible with the agent version.
- [ ] `service.name`, version, namespace, and environment are set consistently.
- [ ] Protocol, endpoint, port, and Collector receiver match.
- [ ] General/per-signal endpoints do not duplicate HTTP signal paths.
- [ ] TLS and authentication are securely configured.
- [ ] Startup logs confirm the agent is loaded.
- [ ] Test requests create spans and downstream propagation works.
- [ ] No duplicate spans with manual instrumentation or starter.
- [ ] Log correlation is distinguished from log export.
- [ ] CPU, memory, startup time, and dropped telemetry have been measured.
- [ ] Canary, monitoring, and rollback plan are in place.

## 18. Deployment Principles

To run OpenTelemetry Java Agent with Spring Boot, place the agent JAR file at a stable path and add `-javaagent:<path>` to the JVM options before `-jar`. The JVM loads the agent via `premain()` before the application starts, allowing the agent to instrument supported libraries. Then configure `OTEL_SERVICE_NAME`, Resource attributes, protocol, and OTLP endpoint to send telemetry to the Collector.

Keep the agent and configuration versioned, verify exact JDK/framework support, test real requests through target libraries, and deploy via canary. When business spans are needed, combine with the manual OpenTelemetry API while avoiding duplicate spans with the agent. With controlled launching and verification, the Java Agent can add tracing and supported signals to Java/Spring Boot applications without requiring modifications across the entire codebase.
