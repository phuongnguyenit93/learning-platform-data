# Choosing an integration approach by goals and application constraints

A Java/Spring Boot application can send telemetry into OpenTelemetry (OTel) in several ways. You can attach the Java agent at JVM startup to automatically instrument supported libraries; use integration libraries or an SDK configured within the Spring Boot lifecycle; write manual instrumentation for business logic; or keep the existing Micrometer ecosystem and connect it to the OTel pipeline. Each approach differs in intrusiveness, observability coverage, and operational requirements.

Therefore, choosing the right approach starts with the application's observability goals and constraints. A legacy service needing traces quickly without modifying code usually fits the Java agent. A service needing to accurately describe business steps may require adding the manual OTel API. A Spring Boot system already using Actuator and Micrometer should consider an integration approach that leverages existing instrumentation and metrics without exporting duplicate data.

## Defining goals before choosing tools

Before adding dependencies or changing startup commands, answer four groups of questions:

1. **What needs to be observed?** Are HTTP requests and database queries enough, or are business steps such as inventory reservation, pricing, and message publishing also required?
2. **Where can the application be modified?** Does the operations team have permission to modify JVM startup, Docker images, or Kubernetes manifests? Can the development team add dependencies and edit source code?
3. **Are the runtime and frameworks supported?** Are the Java version, Spring Boot version, HTTP clients, JDBC drivers, messaging clients, and packaging compatible with the intended agent or starter?
4. **How will telemetry be managed?** Which signals need to be exported, to which Collector, using which protocol, with what sampling, and what data must be stripped or protected?

These answers determine where instrumentation is placed, how the SDK is initialized, and how data is transported. Do not choose a library simply because it is easy to add to `pom.xml` if the application cannot run it in the actual runtime.

## Common integration approaches in the Java ecosystem

### Java agent: preferred when automatically instrumenting existing applications

The OpenTelemetry Java agent is loaded into the JVM via the `-javaagent` option. The agent configures most of the SDK automatically and adds instrumentation for many supported frameworks, libraries, and drivers. As a result, development teams can typically start collecting spans for HTTP servers, HTTP clients, JDBC, and other components without modifying every call site in business code.

Example configuration via environment variables when running the application:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp

java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -jar app.jar
```

This example illustrates exporting traces and metrics over OTLP/gRPC to the Collector. Log collection must be designed separately according to the logging framework and capabilities of the agent/SDK in use; do not assume every application log line is automatically exported as OTel logs. If using OTLP/HTTP protobuf, configure the protocol and endpoint matching the Collector's HTTP port, typically `4318`.

**Appropriate when:** rolling out rapidly across many services, avoiding source code changes, having access to adjust JVM startup or container settings, and main libraries are already supported by the agent.

**Considerations:** environments that disallow adding a Java agent, incompatible runtimes, applications running as native images, or teams needing fine-grained control over telemetry creation. The agent also does not fully understand custom business semantics; manual instrumentation via the OTel API can be added in those cases.

### Spring Boot integration or SDK autoconfiguration: preferred when managing inside the application

An application can initialize the OTel SDK through a supported Spring Boot integration library or SDK autoconfiguration mechanism. This approach places telemetry configuration and lifecycle inside application startup. Teams can manage beans, dependencies, and configuration in the familiar Spring style while explicitly selecting which instrumentation libraries to use.

An important distinction is that **Spring Boot Actuator is not synonymous with OpenTelemetry**. Actuator provides management endpoints and Micrometer integration; exporting telemetry in OTel format still requires configuring an appropriate bridge, registry, SDK, or exporter. An OTel starter must also be checked for its Spring Boot version, Java version, dependencies, and actual provided features. Do not assume every starter fully replaces the Java agent or automatically instruments every library.

**Appropriate when:** the team has permission to update dependencies and application config, wants explicit SDK initialization inside the Spring context, needs integration with Spring configuration/bean mechanisms, or cannot modify the JVM command to attach an agent.

**Considerations:** projects with many applications having inconsistent configurations, needing coverage across many libraries where the agent already excels, or taking direct ownership of updating and configuring instrumentation. Clearly verify whether a starter creates the SDK itself or only supplies APIs/bridges to avoid missing an SDK or initializing multiple unintended SDKs.

### Manual instrumentation: adding business semantics

Manual instrumentation uses the OTel API directly in Java code. This allows creating spans, metrics, or logs at business boundaries that automatic libraries cannot recognize, for example:

- `order.validate` to measure the order validation step;
- `inventory.reserve` to represent the stock reservation operation;
- `payment.authorize` to track payment authorization requests;
- a metric counting successfully created orders across a finite set of channels.

Example obtaining a tracer from the OTel API:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public void reserveInventory(String sku) {
    Tracer tracer = GlobalOpenTelemetry.getTracer("com.example.orders");
    Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();
    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("inventory.item_category", categoryOf(sku));
        inventoryClient.reserve(sku);
    } finally {
        span.end();
    }
}
```

The snippet assumes the OTel API is wired to an active SDK, such as the SDK provided by the Java agent or Spring Boot integration. If the API runs in no-op mode because no SDK is present, the code still compiles and runs without producing exported data. There is no need to initialize an SDK inside every business class.

**Appropriate when:** tracing business steps, measuring internal logic, adding details unknown to automatic instrumentation, or instrumenting internal libraries.

**Considerations:** wanting to instrument many services quickly, lacking shared conventions across teams, or manual code risking duplicate spans with the agent. Encapsulate shared instrumentation in an internal library instead of copying the same snippet across multiple services.

### Micrometer: keeping existing measurement practices in Spring Boot

Spring Boot commonly uses Micrometer as a metrics facade integrated with Actuator. If a system already uses `MeterRegistry`, `Observation`, or Micrometer Tracing, it is not necessary to replace all instrumentation code immediately. Existing APIs can remain in use while choosing compatible registries or bridges to feed metrics/traces into the unified observability pipeline.

Micrometer and OTel have overlapping scope, but are not the same API. An OTLP registry can export metrics from Micrometer; a tracing bridge can forward observations/tracing to OpenTelemetry. Exact capabilities and configuration depend on Spring Boot, Micrometer, and chosen bridge versions. Exporting metrics through Micrometer does not automatically ensure traces and logs are also integrated.

**Appropriate when:** an application already has extensive Micrometer metrics, dashboards and alerts rely on existing metric names, or the team wants a gradual move to OTel transport standards without rewriting all instrumentation.

**Considerations:** multiple registries exporting the same metric, both Micrometer and OTel instrumenting the same operation, or inconsistent naming/labeling conventions. Pick one primary export path per signal and verify data is not duplicated.

## Comparison for selection

| Integration approach | Strengths | Key constraints | Appropriate use cases |
| --- | --- | --- | --- |
| Java agent | Automatically instruments many libraries; minimal source changes; centralized JVM/env configuration. | Must attach agent at startup; depends on support scope and runtime compatibility. | Existing services needing technical traces and metrics quickly. |
| Spring Boot integration / SDK autoconfiguration | Manages SDK in application lifecycle; Spring-style dependency and config integration. | Must manage dependencies, config, and selected instrumentations; must verify starter capabilities. | Applications with full control over code/config that cannot or prefer not to attach an agent. |
| Manual OTel API | Fine control over business semantics and exact measurement points. | Requires designing, maintaining, and testing instrumentation code. | Adding spans/metrics for custom business logic or internal libraries. |
| Micrometer + registry/bridge | Leverages existing metrics and observations in Spring Boot. | Must manage mappings, versions, and avoid duplicate exports; does not cover every signal automatically. | Applications heavily invested in Actuator/Micrometer needing a controlled transition. |

These approaches can be combined, but clearly define who owns the SDK, who creates each type of span/metric, and which export path is used. A common setup uses the Java agent for technical spans, manual code for business spans, and the Collector to receive OTLP and route data. Another setup uses Spring Boot integration to initialize the SDK, Micrometer for metrics, and the OTel API for specialized spans.

## Choosing based on real-world constraints

### Legacy applications, many services, limited ability to edit code

If you have access to adjust images or JVM commands, try the Java agent first. Standardize `service.name`, resource attributes, and the OTLP endpoint via environment configuration. Check whether the agent supports the frameworks, HTTP clients, and drivers in use. Then add manual instrumentation only for business steps that automatic traces do not explain.

### New Spring Boot applications with control over dependencies and configuration

If the team controls source code and the application lifecycle, choose a maintained Spring Boot integration or SDK autoconfiguration compatible with the running version. List required instrumentations for HTTP server/client, JDBC, messaging, and logging. Ensure there is only one intentional SDK configuration, then add the OTel API at business points requiring visibility.

### Systems already using Actuator and Micrometer extensively

Keep existing metrics initially and identify a registry/bridge to export data uniformly. Verify metric names, units, temporality, and labels before changing dashboards or alerts. Traces can be brought in via the Java agent or OTel SDK, while ensuring metrics are not exported twice through parallel pipelines.

### Restricted runtimes or native images

Do not assume the Java agent behaves identically to a standard JVM. Check agent, framework, and native-image build support; if incompatible, consider directly integrated SDKs and instrumentations alongside libraries supporting that runtime. Also test exporters, TLS, context propagation, and collection behavior in the real runtime environment.

### Environments with strict security or network requirements

Prefer sending telemetry to an internal Collector via OTLP, configuring TLS and authentication per organizational policy. Identify sensitive data that might appear in span attributes, baggage, or logs; filter or strip it before data leaves the trust boundary. If applications are disallowed from reaching the Internet, the Collector can act as an internal receiver and router, though queue capacity, retries, and data loss behavior during backend outages must be managed.

## Designing the export path and operations

After choosing how to instrument, choose how to transport telemetry. For Java/Spring Boot, OTLP is usually the right choice for sending data to the OpenTelemetry Collector. The Collector decouples applications from backends while providing a central place to configure receivers, processors, and exporters.

```mermaid
flowchart LR
    A[Spring Boot service] --> B[Java agent or SDK]
    A --> C[Manual OTel API]
    A --> D[Micrometer bridge / registry]
    B --> E[OTLP]
    C --> E
    D --> E
    E --> F[OpenTelemetry Collector]
    F --> G[Trace backend]
    F --> H[Metrics backend]
    F --> I[Logs pipeline]
```

The diagram shows instrumentation sources that can coexist; it does not mean every application needs all three. If a signal is emitted by multiple paths, verify whether they describe the same operation and whether exports are duplicated.

When configuring, align at least the following details:

- **Resource:** `service.name`, service version, namespace, and deployment environment. Service names must be stable and distinguish individual services.
- **Protocol and endpoint:** OTLP/gRPC or OTLP/HTTP; select the matching port and configure TLS/authentication.
- **Signals:** clearly define where traces, metrics, and logs are created, which exporter sends them, and which backend receives them.
- **Sampling:** choose head sampling in the SDK or tail sampling at the Collector as needed; note that tail sampling requires routing all spans of a trace to the same processor.
- **Data protection:** avoid secrets and personal data in attributes, baggage, metric labels, and logs; apply filtering at appropriate points.
- **Cost:** control metric cardinality, sampling rates, batching, queues, retries, and resource usage of the agent/SDK/Collector.

Do not assume identical exporter settings fit every environment. Development may use a local Collector; staging must verify connectivity and payloads; production requires TLS, authentication, network restrictions, sampling, and appropriate retention policies.

## Decision and implementation workflow

1. **List observability goals:** select requests, dependencies, and business operations to measure; identify needed signals.
2. **Check constraints:** Java/Spring Boot versions, libraries, runtime, packaging, and permissions to edit JVM startup and dependencies.
3. **Select baseline integration:** Java agent if prioritizing automation and able to attach the agent; Spring Boot integration/SDK if managing inside the application; Micrometer bridge if leveraging existing metrics.
4. **Fill instrumentation gaps:** use the OTel API for important business steps, avoiding spans already created by the agent or libraries.
5. **Standardize metadata and propagation:** set Resources, apply Semantic Conventions, and verify context across HTTP, messaging, and asynchronous tasks.
6. **Configure export and safeguards:** send OTLP to the Collector, configure TLS/authentication, sampling, data filtering, and resource limits.
7. **Verify on live flows:** send an end-to-end request and inspect traces, metrics, logs, Resources, span relationships, dropped data, and exporter status.

An end-to-end check should answer: does the trace flow across related services; which spans represent business operations; do metrics increment exactly once with controlled cardinality; do logs correlate with traces; does the Collector receive and forward data; and is any sensitive data emitted unintentionally? If any answer is unclear, adjust instrumentation points or configuration before scaling out to other services.

## Choices prone to errors

- **Installing the agent, starter, and manual SDK initialization simultaneously without defining ownership:** can produce multiple providers, multiple exporters, or duplicate data. Choose one primary SDK initialization mechanism; combine only when you clearly understand how components share the API and SDK.
- **Assuming Actuator automatically includes full OTel support:** Actuator/Micrometer requires matching registries or bridges; traces, metrics, and logs may take different integration paths.
- **Relying solely on automatic instrumentation for business logic:** traces may show a JDBC call is slow without explaining which business step was running. Add meaningful spans at business boundaries.
- **Instrumenting every function:** generates too many spans, increases overhead, and makes traces hard to read. Pick units of work that help diagnosis.
- **Putting dynamic IDs into metric labels or span names:** inflates cardinality and makes data hard to aggregate.
- **Failing to verify propagation in async flows:** context can be lost when switching threads or crossing message brokers, breaking traces.
- **Only checking that the application started:** the application may run normally while the SDK exports nothing, the Collector endpoint is wrong, or the backend receives no signals. Verify data end-to-end.

No single integration approach fits every Java application. Choose the baseline according to runtime control, library coverage, and operational capability; then add instrumentation tailored to business goals. When Resources, propagation, Semantic Conventions, and OTLP through the Collector are standardized, Java/Spring Boot services can provide unified contextual traces, metrics, and logs while preserving development practices suited to each application.
