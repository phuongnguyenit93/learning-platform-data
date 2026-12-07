# Java Agent and OpenTelemetry Spring Boot Starter: How They Work Differently

Both the OpenTelemetry Java Agent and the OpenTelemetry Spring Boot starter help Java/Spring Boot applications collect traces, metrics, and logs without having to write entire exporters or instrumentations manually. However, they attach to the application at two different times and through two different mechanisms. The Java Agent is loaded by the JVM before the application runs and instruments the bytecode of supported libraries. The Spring Boot starter participates during `ApplicationContext` initialization, configures the OpenTelemetry SDK, and provides beans for the application to use.

This difference affects deployment, instrumentation scope, dependencies, configuration, dependency injection, and SDK ownership. For the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, the goal is to choose the right integration approach so Java/Spring Boot services have a unified trace context, export telemetry via the Collector, and avoid creating two pipelines or duplicate spans.

## 1. Two Mechanisms for Attaching to the Application

The Java Agent operates at the JVM level. When the launch command includes `-javaagent`, the JVM loads the agent and invokes `premain()` before Spring Boot's `main()`. The agent can transform bytecode or attach advice to supported libraries to automatically create spans, propagate context, and collect certain metrics/log correlation.

The Spring Boot starter operates at the application level. The starter dependency is placed on the classpath; Spring Boot auto-configuration detects the starter and registers the necessary beans during `ApplicationContext` creation. The starter configures the OpenTelemetry SDK and integrates the instrumentations provided by that starter version.

```mermaid
flowchart TD
    A[Spring Boot startup] --> B{Integration approach}
    B -->|Java Agent| C[JVM reads -javaagent]
    C --> D[premain and bytecode instrumentation]
    D --> E[Spring Boot application main]
    B -->|Spring Boot starter| F[Starter on classpath]
    F --> G[Spring Boot auto-configuration]
    G --> H[OpenTelemetry SDK and beans]
    H --> I[ApplicationContext ready]
    E --> J[Application handles requests]
    I --> J
    J --> K[Instrumentation creates telemetry]
    K --> L[OTLP exporter]
    L --> M[OpenTelemetry Collector]
```

The agent is loaded before Spring; the starter is initialized within Spring's lifecycle. Therefore, the Java Agent does not need Spring beans to start instrumenting libraries, whereas the starter can provide an `OpenTelemetry` bean for the application to inject via constructor. From this instance, application code obtains a `Tracer` or `Meter` by instrumentation scope.

## 2. Java Agent: JVM-Level Instrumentation

The Java Agent is typically deployed as a separate JAR file and attached to the JVM launch command:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -jar /app/order-service.jar
```

The agent does not require adding instrumentation dependencies to each application module just to create spans for supported libraries. It is suitable when you want to instrument existing applications, multiple frameworks or third-party libraries, and manage instrumentation from runtime configuration.

### How the agent works

1. The JVM receives `-javaagent:<path>` among the JVM options, before `-jar`.
2. The JVM loads the agent JAR and calls the `premain()` entry point.
3. The agent initializes configuration, the SDK, and the enabled instrumentation modules.
4. When the application uses a supported library, the instrumentation observes the calls and creates telemetry.
5. SDK processors/readers and exporters process the data, then send it to the Collector.

The agent can instrument servlet containers, Spring MVC/WebFlux, HTTP clients, JDBC, messaging clients, and logging frameworks at supported versions. The exact list depends on the agent release, JDK, framework, and library. You should not assume a library is guaranteed to be instrumented simply because the application uses Spring Boot.

### Accessing the API in the application

If business spans need to be created, the application can use the OpenTelemetry API and retrieve the global instance registered by the agent:

```java
OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
Tracer tracer = openTelemetry.getTracer("com.example.orders");

Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder(order);
} finally {
    span.end();
}
```

The Java Agent does not automatically expose every API as a Spring bean. If your code prefers constructor injection, the application can create an adapter bean that simply returns `GlobalOpenTelemetry.get()` after the agent has initialized. This adapter bean must not create an `SdkTracerProvider` or a second SDK.

## 3. OpenTelemetry Spring Boot Starter: SDK and Instrumentation in the Spring Lifecycle

The Spring Boot starter is declared as an application dependency. The commonly used artifact is `io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter`. Choose a version compatible with your project's Spring Boot/JDK and manage versions via the OpenTelemetry instrumentation BOM or dependency management.

Maven example with a project-managed version property:

```xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-spring-boot-starter</artifactId>
    <version>${otel.instrumentation.version}</version>
</dependency>
```

Do not use an undefined placeholder in a real project; declare the property or use the corresponding BOM. Do not pick a standalone starter version that diverges from other OpenTelemetry instrumentation modules if they must work together in the same application.

### How the starter works

1. The starter dependency is packaged with the application.
2. Spring Boot detects the starter's auto-configuration.
3. The starter configures the OpenTelemetry SDK, Resource, exporter, sampler, and required components according to configuration.
4. OpenTelemetry beans and built-in instrumentations are registered in the `ApplicationContext`.
5. Services can inject the API via constructor and create business spans/metrics.

Example of injecting `OpenTelemetry`:

```java
@Service
public class OrderTracingService {
    private final Tracer tracer;

    public OrderTracingService(OpenTelemetry openTelemetry) {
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

Here Spring manages injecting the `OpenTelemetry` bean; the application does not have to call `GlobalOpenTelemetry.get()` in every service. Creating spans still requires managing scope and ending spans properly.

### Spring auto-configuration does not mean every library is instrumented

The starter can integrate instrumentations compatible with Spring Boot and included dependencies. The exact scope depends on the version and which instrumentation modules the starter brings in. A library outside that scope may require a separate instrumentation dependency, the agent, or manual instrumentation.

Do not treat the starter as a Java Agent packaged as a dependency. The starter operates within Spring's bean and auto-configuration system; the agent operates at the JVM level and can observe libraries outside Spring. Both can produce telemetry, but the way they discover and attach instrumentation differs.

## 4. Direct Comparison

| Criterion | OpenTelemetry Java Agent | OpenTelemetry Spring Boot starter |
|---|---|---|
| Installation method | Separate JAR, passed via `-javaagent` | Dependency in Maven/Gradle |
| Initialization timing | JVM startup, before `main()` | Spring Boot auto-configuration during `ApplicationContext` lifecycle |
| Primary mechanism | Runtime/bytecode instrumentation | Spring beans, auto-configuration, and bundled instrumentation |
| Source code changes | Usually none for supported library instrumentation | Requires adding dependency and possibly adjusting configuration/beans |
| Accessing OpenTelemetry in code | Usually via `GlobalOpenTelemetry` or an adapter bean | Can inject `OpenTelemetry` via constructor |
| Library coverage | Broad according to the agent's instrumentation list | Based on the starter and included instrumentation modules |
| SDK management | Agent typically owns the runtime SDK | Starter auto-configures the SDK and beans in Spring |
| Configuration | JVM properties, environment variables, and agent configuration | Environment/system properties and properties supported by the starter |
| Customizing Spring beans | Not the primary configuration mechanism | More natural since it resides in `ApplicationContext` |
| Enabling/disabling instrumentation | Has per-agent-module properties | Depends on starter/module and auto-configuration settings |
| Deployment | Requires distributing the agent JAR and attaching it to the JVM command | Dependency is packaged with the application |
| Upgrades | Agent can be updated independently; requires compatibility testing | Usually ships with dependency/application releases |

There is no single best choice for every system. The agent is convenient when you want broad library coverage without modifying the application. The starter fits when you want to integrate following the Spring model, manage the SDK and API via beans, or configure instrumentation within the application lifecycle.

## 5. OTLP and Resource Configuration

Both the Java Agent and the Spring Boot starter can use standard OpenTelemetry configuration properties for Resource and the OTLP exporter, though agent-specific properties are not necessarily supported by the starter. Common configuration often uses environment variables:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.2,deployment.environment.name=production
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Or system properties:

```bash
-Dotel.service.name=order-service
-Dotel.resource.attributes=service.namespace=commerce,service.version=1.4.2
-Dotel.exporter.otlp.protocol=http/protobuf
-Dotel.exporter.otlp.endpoint=http://otel-collector:4318
```

With HTTP Protobuf, the general endpoint is a base URL and the exporter appends the per-signal path such as `/v1/traces`, `/v1/metrics`, or `/v1/logs`. With gRPC, the endpoint typically points to the receiver on port `4317` without appending HTTP paths. The Collector must have the corresponding receiver/pipeline enabled. In containers/Kubernetes, use a Collector service hostname reachable from the application rather than defaulting to `localhost`.

Resource describes the service emitting telemetry. Keep `service.name` consistent across replicas; use `service.version`, `service.namespace`, `deployment.environment.name`, and `service.instance.id` to add necessary context. Avoid putting request IDs or personal data into Resource or metric attributes.

## 6. Configuration in Application Environment and Spring Configuration

Because the starter runs inside Spring Boot, it is commonly configured alongside the application environment, such as container environment variables or JVM system properties. Some Spring-specific properties may be provided by the starter depending on version; check the documentation for your exact release before assuming every `otel.*` property is a Spring `@ConfigurationProperties`.

For example, `application.yml` can hold the application's Spring settings while standard OpenTelemetry properties are passed via environment variables:

```yaml
spring:
  application:
    name: order-service
```

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Do not equate `spring.application.name` with `service.name` if the starter does not have an explicit mapping mechanism in the version in use. Check the actual Resource in the backend. You can set the same value in both places for easier management, but verify that the final `service.name` matches expectations.

## 7. SDK Ownership and Avoiding Initializing Two SDKs

An application should have a single primary owner of the OpenTelemetry SDK for its telemetry pipelines. If the Java Agent has already initialized the SDK and registered `GlobalOpenTelemetry`, adding the starter can cause multiple components to attempt to configure or register instrumentation. If the starter has already created SDK beans, application code should not create an additional `OpenTelemetrySdk` just to get another tracer.

Principles:

- When using the Java Agent as the primary mechanism, let the agent manage the runtime SDK; business code uses the global API or an adapter bean if DI is needed.
- When using the Spring Boot starter as the primary mechanism, use the `OpenTelemetry` bean provided by the starter and configure the SDK through the starter's mechanism.
- If a custom SDK is required, identify clearly which auto-configuration must be replaced or disabled according to the documentation of the version in use.
- Do not arbitrarily call `GlobalOpenTelemetry.set()` after the agent or starter has registered the global instance.
- Do not create a separate `SdkTracerProvider`, `SdkMeterProvider`, and exporter alongside the existing SDK just to instrument one service.
- Ensure shutdown/flush belongs to the component owning the SDK; do not let multiple components close the same provider.

Having multiple `Tracer` objects from the same `OpenTelemetry` instance is normal when they belong to different instrumentation scopes. What must be avoided is multiple independent SDKs exporting an overlapping set of telemetry that was not designed to be separated.

## 8. Should You Run the Java Agent and Spring Boot Starter Together?

Normally you should choose one mechanism to own automatic instrumentation for the application. If both the Java Agent and the starter are enabled, both may instrument the same boundaries or create two SDK pipelines. Consequences can include duplicate HTTP/JDBC spans, double-recorded metrics, differing Resources, or global registration errors.

There may be cases where combining them intentionally is needed—for example, the agent handles a non-Spring library while the starter provides a specific Spring integration. In that case, you must clearly define which modules each side manages, disable overlapping instrumentation in a supported way, and inspect actual traces/metrics. Do not assume that simply adding the starter to an application already running the agent will make the two coordinate seamlessly.

Before combining them, answer:

1. Which component owns the SDK and exporters?
2. Which instrumentation modules are enabled by the agent?
3. Does the starter create instrumentation for the same HTTP server/client, JDBC, or messaging?
4. Is there an `OpenTelemetry` bean in the Spring context, and which instance does it point to?
5. How many spans are produced for a single request or a single database query?
6. Are any metrics exported twice with the same Resource and attributes?

If you cannot clearly state ownership and boundaries for each side, deploy a single mechanism first. Only after establishing clean baseline traces should you add the remaining component with tests proving there is no overlap.

## 9. Relationship with Spring Boot Actuator, Micrometer, and Observation API

Spring Boot Actuator/Micrometer is Spring's observability ecosystem. The OpenTelemetry Java Agent and Spring Boot starter are OpenTelemetry integration approaches. They can coexist in an application, but you need to distinguish which API, bridge, and registry owns each measurement.

For example, Spring Boot Actuator can produce Micrometer metrics; a Micrometer registry can export metrics via OTLP. Meanwhile, the Java Agent or OpenTelemetry starter can also export metrics from other instrumentations. If two sources measure the same request or the same JVM metric, the backend may receive duplicate data or metrics with the same name but different semantics.

The Spring Observation API can be connected to tracing/metrics via Micrometer Tracing and an appropriate bridge. If the application already uses a bridge to create HTTP spans, check whether the Java Agent or OTel starter is also creating spans for the same request. Choose one owner per instrumentation boundary and avoid configuring two overlapping bridges.

### Distinguishing the three layers

| Component | Role |
|---|---|
| Spring Boot Actuator | Exposes health, info, and application management endpoints |
| Micrometer | Metrics and Observation API in the Spring ecosystem |
| OpenTelemetry SDK/instrumentation | OpenTelemetry-standard API and traces, metrics, logs pipelines |

They can be integrated via appropriate bridges/registries, but should not be treated as a single SDK or assumed that one exporter configuration controls every metrics export path.

## 10. Customizing Instrumentation and Creating Business Spans

Whether using the agent or the starter, application-specific business steps often require manual instrumentation. For example, an HTTP library may be instrumented automatically, while a limit-check rule or business decision may need its own span.

```java
Span span = tracer.spanBuilder("payment.check_limit")
    .setSpanKind(SpanKind.INTERNAL)
    .setAttribute("payment.channel", channel)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    limitService.check(account, amount);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Choose stable span names that do not contain account IDs or transaction IDs. Only add attributes with appropriate cardinality that are allowed to be collected. Do not manually create `SERVER` or `CLIENT` spans if the agent/starter already creates the corresponding HTTP spans.

If automatic instrumentation needs customization, the Java Agent provides per-module properties and supports extensions through the agent's extension mechanism. With the starter, use the extension points, beans, or instrumentation dependencies supported by your starter version. Do not apply agent `otel.instrumentation.*` properties to the starter unless documentation confirms they are supported.

## 11. Context Propagation and Asynchronous Execution

Both integration approaches need to preserve context across asynchronous boundaries. The agent can automatically propagate context across certain supported executors/frameworks. The starter can also integrate the frameworks it includes, though you should not assume every custom executor is wrapped automatically.

When an executor boundary is not yet supported, the application can capture context at submission time and use `Context.wrap()` or a Spring `TaskDecorator`:

```java
Context captured = Context.current();
executor.execute(captured.wrap(() -> processOrder(orderId)));
```

Before adding manual wrappers, inspect actual traces and the instrumentation version. If the agent/starter already propagates context correctly, a second wrapper is usually unnecessary. If a task runs after the HTTP request has finished and has an independent lifecycle, consider creating a separate trace with a span link instead of extending the request trace beyond its business meaning.

## 12. Choosing Java Agent or Spring Boot Starter?

### Choose Java Agent when

- You want to instrument existing applications with minimal source code changes.
- You have many libraries or frameworks needing auto-instrumentation, including dependencies outside Spring.
- You can control the JVM launch command, container image, or `JAVA_TOOL_OPTIONS`.
- You want to update instrumentation independently of application releases.
- You accept managing the agent JAR, support matrix, and runtime configuration.

### Choose Spring Boot starter when

- The application is managed around Spring Boot dependencies and auto-configuration.
- You want to inject `OpenTelemetry` via constructor and integrate with the Spring bean lifecycle.
- You want to configure the SDK/instrumentation as part of application dependencies.
- The instrumentation scope of the starter and its bundled modules covers the libraries in use.
- You want to customize the SDK through beans/extension points supported by the starter.

### When should you re-evaluate?

If the starter cannot instrument a required library, you can add a compatible instrumentation module or consider the agent. If the agent conflicts with the runtime or packaging model, the starter may be a better fit if it meets requirements. The choice should be based on the support matrix, operational requirements, SDK ownership, and test results on the actual application.

## 13. Deployment Workflow for a Spring Boot Service

A practical deployment workflow can follow these steps:

1. **Inventory the application:** record JDK, Spring Boot, servlet/reactive stack, HTTP client, JDBC, messaging, and logging framework.
2. **Choose the mechanism:** select the Java Agent or starter as the primary mechanism; clearly define the SDK owner.
3. **Pin versions:** pin the agent or starter and instrumentation dependencies to compatible releases.
4. **Configure Resource:** set consistent `service.name`, version, namespace, and environment.
5. **Configure OTLP:** choose gRPC or HTTP Protobuf, appropriate endpoint, and TLS/authentication.
6. **Run a representative request:** verify server span, client span, database span, and propagation.
7. **Add business spans:** only instrument steps not yet automatically observed.
8. **Verify metrics/logs:** confirm metric sources are not duplicated; log correlation works and log export is configured separately when needed.
9. **Measure overhead:** compare startup time, CPU, memory, throughput, and telemetry volume.
10. **Canary and rollback:** roll out gradually, monitor for errors, and keep configuration to revert to the previous version.

## 14. Verification and Troubleshooting

| Symptom | Check with Java Agent | Check with Spring Boot starter |
|---|---|---|
| No telemetry | Agent JAR path, `-javaagent`, premain logs, exporter config | Dependencies, auto-configuration report, beans, and exporter config |
| Missing `OpenTelemetry` bean | Agent does not provide a Spring bean by default; use Global API or adapter | Check starter auto-configuration and bean conditions |
| Missing HTTP span | Check agent instrumentation module and library version | Check whether starter/instrumentation module supports the current web stack |
| Duplicate spans | Check whether agent and bridge/starter both instrument a boundary | Check overlap across starter, agent, Micrometer Tracing, or custom instrumentation |
| Duplicate metrics | Check agent instrumentation, Micrometer registry, and custom meters | Check whether OTel metrics and Micrometer OTLP registry measure the same quantity |
| Wrong Resource | Check agent config precedence and detectors | Check starter properties, Resource beans, and detectors |
| Downstream trace split | Check agent HTTP/messaging instrumentation and headers | Check starter instrumentation/propagators and middleware |
| Async task loses context | Check whether the executor is supported by the agent | Check executor beans, framework integration, or `TaskDecorator` |

When diagnosing, identify at which step telemetry is lost: instrumentation not creating data, SDK not receiving measurements, exporter not sending, Collector not receiving, or backend not ingesting. Successful startup does not prove instrumentation is working; send real requests and confirm spans in the backend.

## 15. Testing to Detect Overlapping Instrumentation

Have an integration test or staging environment run a request through the primary boundaries. For the same request, verify:

- Only one server span represents the HTTP request on the receiving service.
- Only one client span exists for each instrumented HTTP client call.
- JDBC/messaging spans are not duplicated by two modules.
- Spans have the correct trace ID and parent span ID.
- Resource `service.name` and `service.version` are consistent.
- Metrics have the right count and unit, not exported from two sources with the same semantics.
- Logs are correlated with traces when logging instrumentation/bridge is configured.
- Context is properly restored after async tasks and exceptions.
- SDK/exporter shuts down under a single lifecycle owner.

If running both agent and starter in a test, compare results against enabling only one mechanism. If span or metric counts double, identify the specific instrumentation module before disabling/enabling the entire pipeline.

## 16. Selection Principles

The Java Agent is loaded by the JVM via `-javaagent`, instruments libraries at runtime, and suits needs requiring broad coverage with minimal code changes. The OpenTelemetry Spring Boot starter is auto-configured by Spring Boot, provides the SDK and beans in `ApplicationContext`, and suits applications that want to integrate OpenTelemetry following Spring's dependency injection and lifecycle model.

Choose one mechanism to own the SDK and automatic instrumentation, verify the support matrix for your actual versions, configure Resource/OTLP explicitly, and add manual instrumentation only for missing business steps. Only combine the agent, starter, Micrometer, or bridges once ownership of each boundary is defined and tests confirm there are no duplicate spans/metrics. Intentional selection keeps Java/Spring Boot telemetry consistent across services and easy to operate through the OpenTelemetry Collector.
