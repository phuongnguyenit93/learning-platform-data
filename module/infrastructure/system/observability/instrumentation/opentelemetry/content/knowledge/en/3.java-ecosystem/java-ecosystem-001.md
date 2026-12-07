# OpenTelemetry Java and the Java instrumentation project

## Learning objectives

After this lesson, learners will be able to:

- Describe the API, SDK, exporter, and instrumentation layers in the OpenTelemetry Java ecosystem.
- Distinguish the roles of the `opentelemetry-java` and `opentelemetry-java-instrumentation` projects.
- Choose between the Java agent, Spring Boot starter, manual instrumentation, and available instrumentation libraries.
- Design instrumentation for traces, metrics, and logs; preserve context during asynchronous processing.
- Manage dependencies, configuration, SDK lifecycle, testing, and telemetry operations in Java applications.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. Concepts covering spans, context propagation, sampling, semantic conventions, and the Collector are applied directly within the Java ecosystem.

Java involves many frameworks and libraries participating together in handling a single request: Spring MVC or WebFlux receives HTTP traffic, clients call other services, JDBC accesses databases, messaging hands off work to workers, and logging frameworks record events. If each team creates telemetry in its own way, data becomes hard to correlate and hard to maintain. The OpenTelemetry Java ecosystem provides a shared API, SDK, reusable instrumentation, and a Java agent to collect data from many popular libraries.

## 1. Map of the OpenTelemetry Java ecosystem

OpenTelemetry is a multi-language project. In Java, it is important to distinguish two main codebases and sets of responsibilities:

| Project | Focus | Common components |
|---|---|---|
| `opentelemetry-java` | Core API and SDK for Java applications. | APIs for traces, metrics, context, and propagation; SDK; exporters; SDK testing tools. |
| `opentelemetry-java-instrumentation` | Instrumentation for Java frameworks and libraries, along with automation mechanisms. | Java agent, instrumentation modules, framework starters/integrations, instrumentation annotations, and extension API. |

The two projects work together. The API defines how Java code creates telemetry; the SDK executes collection and processing; instrumentation connects those APIs to frameworks/libraries; exporters send data outward. The Java agent can attach instrumentation to an application at startup.

An overall view:

```mermaid
flowchart LR
    APP[Java / Spring Boot Application]
    AGENT[Java agent and instrumentation modules]
    API[OpenTelemetry API]
    SDK[OpenTelemetry SDK]
    EXPORTER[OTLP exporter]
    COLLECTOR[OpenTelemetry Collector]
    BACKEND[Telemetry backend]
    APP --> AGENT
    APP --> API
    AGENT --> API
    API --> SDK
    SDK --> EXPORTER
    EXPORTER --> COLLECTOR
    COLLECTOR --> BACKEND
```

The diagram illustrates a typical flow. When using the Java agent, the agent configures the SDK and instrumentation for supported libraries. When the application configures the SDK itself, the application is responsible for initializing and managing the SDK lifecycle. Both approaches can export OTLP to the Collector.

### 1.1. API: the contract used by Java code

The OpenTelemetry API provides stable entry points for application or library code to create telemetry. The main APIs include:

- **Trace API:** creates tracers, spans, events, attributes, statuses, and links between spans.
- **Metrics API:** creates meters, counters, histograms, observable instruments, and records measurements.
- **Context API:** stores and retrieves the current context, helping propagate context across function calls and asynchronous tasks.
- **Propagation API:** injects and extracts context across communication boundaries such as HTTP or messaging.
- **Logs API:** models log records and connects logs with trace context when appropriate logging integration is configured.

The API is designed so that application and library code do not depend on a specific backend. A Java library should prefer depending on the API when it needs to create telemetry; that library should not unilaterally initialize an SDK, choose an endpoint, or impose an exporter on the host application.

### 1.2. SDK: implements collection and processing

The SDK provides the implementation for the API. For traces, the SDK manages the tracer provider, span processor, sampler, and exporter. For metrics, the SDK manages the meter provider, metric reader, aggregation, and exporter. For logs, the SDK and related integrations manage processing and exporting log records.

The SDK also manages the resource, which is information describing the entity emitting telemetry. For example, `service.name`, `service.namespace`, `service.version`, `deployment.environment.name`, and runtime information help distinguish data from different services, versions, and environments.

When the API is not bound to a concrete SDK implementation, the application may receive a no-op implementation. This allows libraries to be pre-instrumented without forcing every application to enable telemetry. When an application needs to export data, it must have an SDK or an integration mechanism responsible for configuring the SDK.

### 1.3. Exporter and Collector

An exporter converts data from the SDK to a specific protocol or destination. OTLP is a common choice for sending traces, metrics, and logs to the OpenTelemetry Collector. The Collector receives data via receivers, processes it with processors, and forwards it via exporters to backends.

Backend configuration should be kept at the deployment layer. As a result, the same application can send telemetry to a Collector in development, staging, or production without modifying business logic. An exporter does not replace the Collector; an application can also export directly to a backend if the architecture allows, though a Collector usually helps centralize policies and manage data flows.

## 2. The `opentelemetry-java` project

### 2.1. Core artifacts

In a Java application, artifacts are commonly used according to their roles:

| Artifact or artifact group | Role |
|---|---|
| `opentelemetry-api` | API for applications and libraries to create and retrieve telemetry. |
| `opentelemetry-context` | Context and context propagation mechanisms at the Java level. |
| `opentelemetry-sdk` | Core SDK implementation for traces, metrics, and logs. |
| `opentelemetry-exporter-otlp` | Exports telemetry over OTLP; transport can be configured depending on the version. |
| `opentelemetry-sdk-testing` | Tools supporting SDK testing and capturing data in tests. |
| `opentelemetry-bom` | Manages aligned versions for OpenTelemetry Java artifacts belonging to the same release train. |

Specific artifact names and exporter options can change across versions. Use a BOM of the same compatible version when a project uses multiple artifacts, and check release documentation for modules outside the BOM.

### 2.2. Dependency rules for applications and libraries

The end application usually has the authority to decide the SDK, exporter, sampler, and resource. A library used within an application should only require the API as needed. This separation avoids situations where a library pulls in its own SDK or exporter and competes with the telemetry configuration managed by the application.

Example declaring the API in Maven:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>${otel.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
</dependencies>
```

This is an example for a module that needs the API. An application configuring the SDK itself will also declare the appropriate SDK and exporter. A library using the API should not add `opentelemetry-sdk` just to be able to create spans.

When upgrading, inspect the dependency tree to detect multiple coexisting versions of API/context/SDK. Do not arbitrarily upgrade a single artifact to a different version; components may have compatibility requirements and API changes tied to a release train.

## 3. The `opentelemetry-java-instrumentation` project

The Java instrumentation project adds integrations for OpenTelemetry into the libraries and frameworks commonly used by Java applications. The goal is to reduce repetitive instrumentation code and ensure telemetry accurately reflects framework technical boundaries.

The main parts include:

- **Java agent:** attaches to the JVM at startup and automatically instruments supported libraries.
- **Instrumentation modules:** individual modules integrating with a specific framework or library, such as HTTP server/client, JDBC, or messaging.
- **Spring Boot starter and framework integrations:** support configuration and integration in a way that fits the framework ecosystem; scope depends on the version and modules.
- **Instrumentation annotations:** annotations such as `@WithSpan` and `@SpanAttribute` to mark specific methods or parameters for instrumentation when supported at runtime.
- **Java agent extension API:** allows adding or customizing certain agent behaviors through supported extension mechanisms.

Not all instrumentation modules share the same stability status, library coverage, or configuration options. Before using them, consult the instrumentation list and documentation for the exact version of the Java agent or starter being deployed.

### 3.1. Java agent and automatic instrumentation

The Java agent is loaded into the JVM via the `-javaagent` option. The agent can intercept bytecode at class-loading time to create spans or metrics around operations of supported libraries. This lets teams collect telemetry for HTTP server/client, databases, messaging, and popular frameworks without modifying every call site in application code.

Example launching a Spring Boot application:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

The variables above illustrate how to configure the service name, resource attributes, endpoint, and exporters. Check environment variables, protocols, and default values for your agent version. The unencrypted internal HTTP endpoint in the example is only suitable for controlled test environments; production requires TLS, authentication, secret management, and appropriate network restrictions.

The agent is suitable when you want fast, uniform technical coverage across many services. However, the agent only instruments libraries and versions within its supported scope. It does not automatically understand full business semantics such as "approve loan" or "confirm order". Those business boundaries require manual spans or additional instrumentation mechanisms.

### 3.2. Instrumentation modules

An instrumentation module integrates with a specific library. The module typically identifies observation points, extracts information from library calls, and turns that information into spans or metrics following OpenTelemetry conventions.

For example, HTTP server instrumentation can create a server span when a request arrives and end the span when the response finishes. HTTP client instrumentation creates a client span around outbound calls. JDBC instrumentation can create spans for database operations and add attributes describing the database system or query operation within appropriate limits.

Modules are developed to avoid forcing every application to write the same instrumentation code. Still, operating teams must verify library versions, enable/disable configuration, span naming, semantic conventions, and compatibility with the actual framework.

### 3.3. Annotations and method-level instrumentation

Instrumentation annotations help mark methods that should produce spans without manually writing the entire span lifecycle. Illustrative example:

```java
import io.opentelemetry.instrumentation.annotations.SpanAttribute;
import io.opentelemetry.instrumentation.annotations.WithSpan;

public class OrderService {
    @WithSpan("order.create")
    public Order create(
            @SpanAttribute("app.order.channel") String channel,
            OrderRequest request) {
        return repository.save(map(request, channel));
    }
}
```

Annotations only take effect when the runtime has instrumentation supporting them, such as the agent or a corresponding integration mechanism. Simply adding the annotation dependency to the classpath does not mean spans will automatically be created. Verify the annotation artifact version and how annotation instrumentation is enabled.

Choose meaningful methods to instrument. Avoid annotating every getter, helper, or tiny method, because traces will end up with many spans containing little information. Do not automatically put request objects or sensitive data into attributes; only record fields with diagnostic value that are permitted for collection.

### 3.4. Java agent extensions

When default instrumentation does not meet requirements, extensions can be considered using the API provided by the Java agent. Extensions can add instrumentation or customize certain automatic configurations, such as resource, sampler, propagator, or exporter within the scope supported by the extension API.

Extensions must be packaged and loaded according to the agent's mechanism and must be compatible with the agent version they extend. Do not use an extension to create a second SDK or initialize a parallel exporter alongside the main configuration. Check the extension API documentation, official examples, and upgrade process before putting an extension into production.

## 4. Choosing how to instrument a Java/Spring Boot application

No single approach fits every application. Approaches are commonly combined according to responsibility:

| Approach | When appropriate | Points to manage |
|---|---|---|
| Java agent | Need to automatically instrument many libraries/frameworks with minimal source code changes. | Agent version, supported scope, runtime configuration, duplicate instrumentation, and overhead. |
| Spring Boot starter or autoconfiguration | Want to configure the SDK and integrate using Spring Boot conventions. | Spring Boot compatibility, dependencies, lifecycle, and conflicts with the agent or Micrometer. |
| Manual OpenTelemetry API | Need to describe business operations, custom metrics, or precisely control span boundaries. | Attribute conventions, context, span completion, and maintaining instrumentation code. |
| Available instrumentation library | Application uses a supported library and wants standardized integration. | Library version, module status, and semantic conventions. |
| Java agent extension | Need to add or adjust agent behavior for platform requirements. | Extension API compatibility, upgrade testing, and extension code ownership. |

A Spring Boot application can use the agent to instrument HTTP, JDBC, and messaging; use the manual API for business operations; and use the Collector to receive OTLP. If the application already uses Micrometer/Actuator, clearly determine the metrics export path and avoid producing duplicate measurements through multiple bridges.

### 4.1. Manual API for traces

Example creating a span for a business operation:

```java
Span span = tracer.spanBuilder("order.create").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("app.order.channel", channel);
    Order saved = repository.save(order);
    span.addEvent("order.persisted");
    return saved;
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

The example assumes `tracer` has been provided from the OpenTelemetry API and the types `Span`, `Scope`, and `StatusCode` have been imported. `Scope` is closed when exiting the `try` block; the span is ended in `finally`, even if the operation throws an error.

Span names should describe a stable operation such as `order.create`. Do not concatenate an order ID or user ID into the span name. Use meaningful attributes with reasonable cardinality; avoid recording tokens, request bodies, or personal data without an explicit policy allowing it.

### 4.2. Manual API for metrics

Metrics complement traces with aggregated measurements that traces cannot replace. Example of a counter counting successfully created orders by channel:

```java
LongCounter ordersCreated = meter.counterBuilder("app.orders.created")
    .setDescription("Number of successfully created orders")
    .setUnit("{order}")
    .build();

ordersCreated.add(1, Attributes.of(
    AttributeKey.stringKey("app.order.channel"), channel));
```

This is an API example; `meter` is obtained from the OpenTelemetry Meter API. The `channel` attribute is only appropriate if it has a finite, controlled set of values. Do not use order ID as a dimension because each value can create a separate time series.

For latency, a histogram is suitable for recording the distribution of durations instead of recording only a single average value. Units, metric names, bucket boundaries, and dimensions should align with semantic conventions and backend query needs.

### 4.3. Logs and correlation with traces

Java applications commonly use SLF4J with Logback or Log4j. OpenTelemetry provides a Logs API and integration mechanisms to route log records into the telemetry pipeline. In many systems, logs are still written to stdout or files and then collected by the platform/Collector. Both approaches can work if there is a clear schema, resource identity, and handling policy.

When a log is emitted inside an active span, the trace ID and span ID help operators pivot from a trace to related logs. The mechanism for attaching context to MDC or an appender depends on the logging framework, agent, and integration version. Verify actual data in the backend; do not assume enabling the agent automatically turns every log line into an OTel Log Record.

If the same log is sent via an OTel appender and simultaneously collected from stdout, duplicate records can appear. Choose one primary path or configure intentional filtering. Always apply appropriate redaction, access control, and retention.

## 5. Context propagation in a Java environment

A trace can only link services when context is propagated across communication boundaries. In Java, context is typically bound to the current execution thread. When switching to an executor, callback, or asynchronous task, context can be lost if not propagated explicitly.

### 5.1. Context in synchronous calls

When a span is set as the current span via `makeCurrent()`, instrumented calls inside can retrieve the current context to create child spans. When the scope closes, the previous context is restored. Always close scopes using try-with-resources to avoid context leaks between requests or threads.

### 5.2. Context across executors and asynchronous tasks

When submitting a task, capture the context at submission time and restore it when the task runs. The Context API supports wrapping a Runnable or Callable; some instrumentations also automatically handle common executors and asynchronous frameworks.

Illustrative example:

```java
Context parentContext = Context.current();
executor.execute(parentContext.wrap(() -> {
    Span span = tracer.spanBuilder("order.calculate").startSpan();
    try (Scope scope = span.makeCurrent()) {
        calculateOrder();
    } finally {
        span.end();
    }
}));
```

The example demonstrates capturing context before submission. With frameworks that have automatic instrumentation, check whether the agent already propagates context for that executor to avoid double-wrapping or creating incorrect span relationships.

### 5.3. Propagation over HTTP and messaging

When sending HTTP requests or messages, the propagator injects trace context into the carrier; the receiving side extracts the context to create a continuing span. W3C Trace Context is commonly used to carry trace ID, parent span ID, and trace flags. Baggage can carry certain contextual attributes across services, but size, sensitive data, and trust boundaries must be constrained.

For messaging, determine an appropriate span relationship model. A message processed after a queue wait may create a consumer span linked to the injected context. For a batch containing multiple messages, links are sometimes more appropriate than a simple parent-child relationship. Messaging framework instrumentation may provide default handling; check its semantics before adding custom spans.

## 6. Semantic conventions and resources in Java

Semantic conventions provide consistent names and meanings for attributes, spans, metrics, and resources. Using conventions keeps queries and dashboards consistent across services. For HTTP, databases, messaging, and runtime, prefer the corresponding semantic conventions instead of inventing arbitrary names.

A resource describes the entity emitting telemetry; for example:

| Attribute | Example | Meaning |
|---|---|---|
| `service.name` | `orders-api` | Stable service name. |
| `service.namespace` | `commerce` | Group or domain containing the service. |
| `service.version` | `2.4.1` | Running application version. |
| `deployment.environment.name` | `production` | Deployment environment. |
| `service.instance.id` | Platform-managed instance ID | Distinguishes instances during investigation. |

Resource values should be configured centrally through the agent, starter, or SDK. Do not put per-request data into the resource because the resource is shared across data emitted from an entity within that SDK/resource scope.

Semantic conventions can evolve across versions and stability statuses of each convention group. When upgrading instrumentation versions, review changes to attribute, metric, or span names and update dashboards, alerts, and queries accordingly.

## 7. SDK configuration and lifecycle in the application

When managing the SDK yourself, the application is responsible for initializing providers, samplers, processors, readers, and exporters. A trace configuration typically includes:

1. Resource describing the service and environment.
2. Sampler deciding which traces are recorded.
3. Span processor receiving finished spans and forwarding them to the exporter.
4. Exporter sending data, usually over OTLP to the Collector.
5. Shutdown/flush when the application stops to reduce the risk of losing buffered telemetry in batches.

Do not initialize a new SDK on every request. The SDK is normally configured once during the application lifecycle and shared via dependency injection or an appropriate management mechanism. If using `GlobalOpenTelemetry`, establish a single owner for configuration and avoid multiple components calling `setGlobal`.

When the application stops, flush pending data and shut down providers/exporters according to the lifecycle. In Spring Boot, a lifecycle bean or application shutdown hook can be used for this. Avoid closing providers too early while requests or background tasks are still running.

If using the Java agent, the agent typically handles SDK configuration and lifecycle automatically. Do not create a separate SDK inside the application just to have a different exporter without a clear design; having two SDKs can produce fragmented traces, duplicate metrics, or two hard-to-operate configuration flows.

## 8. Testing Java instrumentation

Instrumentation is part of application behavior, so both data generation and data content should be tested.

### 8.1. Unit tests for manual instrumentation

Tools in `opentelemetry-sdk-testing`, such as the in-memory exporter, can be used to capture spans in tests and verify:

- Spans are created with the expected name and kind.
- Attributes, events, and status reflect the operation outcome.
- Spans end on both success and exception paths.
- Parent/child relationships and context are preserved properly.
- Sensitive data or high-cardinality fields are not emitted unintentionally.

### 8.2. Integration tests for the agent and framework

With the Java agent, test the real application inside a JVM with the agent attached. Verify that instrumentation for the HTTP server/client, database, or messaging used by the application produces appropriate spans. Ensure library versions in tests match the versions running in production.

Do not merely check that the backend receives a span. Verify that the span has the right service/resource, parent, status, attributes, and timing; traces connect across service boundaries; metrics are not duplicated; and logs include trace context when required by the design.

### 8.3. Upgrade testing

When upgrading the Java agent, SDK, or instrumentation libraries, rerun integration tests and compare telemetry output. Changes can affect span names, semantic conventions, attributes, sampling, or library compatibility. Dependency trees and version matrices help detect conflicts before broad rollout.

## 9. Common troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| No spans from Java agent | Agent not loaded, instrumentation disabled, or library unsupported. | Check `-javaagent` flag, agent startup logs, framework version, and instrumentation config. |
| Spans exist but trace is fragmented | Context not propagated across HTTP, messaging, or executors. | Check W3C headers, extract/inject, context in callbacks, and parent relationships. |
| Duplicate spans | Agent and manual instrumentation/starter instrument the same operation. | Inspect span name, kind, and parent; intentionally disable one instrumentation. |
| Metrics exported twice | Micrometer bridge, agent, and SDK emit or export similar measurements. | Check collection paths, metric names, resource, and exporter configuration. |
| Logs not correlated with trace | Logging integration not attaching trace context or logs emitted outside context. | Check MDC/appender, logging timing, and trace ID/span ID in backend. |
| Data lost on shutdown | Batch not flushed or provider closed out of lifecycle order. | Check shutdown hook, force flush, timeouts, and exporter error logs. |
| Increased load or cost | Sampling rate, cardinality, or log volume too high. | Check span rate, metric dimensions, log volume, queues, and retention policies. |

## 10. Workflow for adopting OpenTelemetry in a Spring Boot service

A practical rollout roadmap can follow these steps:

1. **Assess the application.** List Java version, Spring Boot version, web stack, database driver, HTTP client, messaging, and logging framework.
2. **Choose instrumentation approach.** Decide which parts use the Java agent, which use starter/SDK, and which business operations need manual APIs.
3. **Standardize dependencies.** Use an appropriate BOM, inspect the dependency tree, and avoid pulling multiple API/SDK versions.
4. **Configure resource and exporter.** Set `service.name`, version, environment; send OTLP to the Collector over a secure connection.
5. **Verify all three signals.** Verify traces, metrics, and logs have proper resource/context; establish clear paths for logs and metrics.
6. **Verify propagation.** Test requests flowing through HTTP, executors, and messaging; confirm traces remain unbroken.
7. **Set operational limits.** Configure sampling, cardinality, batching, timeouts, retries, redaction, and retention.
8. **Test and roll out in a controlled manner.** Run integration tests, observe overhead, export errors, and real data before expanding to other services.

Example architecture for a service:

```mermaid
flowchart TD
    CLIENT[HTTP client]
    APP[Spring Boot service]
    DB[(Database)]
    MQ[(Message broker)]
    AGENT[OpenTelemetry Java agent]
    MANUAL[Business spans and metrics]
    COLLECTOR[OTel Collector]
    STORE[Traces / Metrics / Logs backend]
    CLIENT --> APP
    APP --> DB
    APP --> MQ
    AGENT -. instruments .-> APP
    MANUAL -. adds context .-> APP
    APP --> COLLECTOR
    COLLECTOR --> STORE
```

The agent observes supported libraries; manual instrumentation adds business semantics. The application exports telemetry to the Collector, where policies are applied and data is forwarded to backends.

## 11. Pitfalls to avoid

- **API and SDK are the same thing.** The API is the contract for creating telemetry; the SDK is the implementation responsible for processing and exporting data.
- **Just adding the Java agent observes all business logic.** The agent supports instrumented libraries; custom business operations still require additional instrumentation.
- **Java libraries should create their own SDK and exporter.** Libraries should use the API; the host application manages the SDK and export configuration.
- **Adding `@WithSpan` guarantees a span is created.** Annotations require corresponding runtime instrumentation.
- **All asynchronous tasks automatically preserve context.** Context can be lost when switching threads or executors without proper instrumentation or propagation.
- **Spring Boot Actuator and OpenTelemetry metrics can always run in parallel with no impact.** Bridges and export sources must be clearly defined to avoid duplicate or semantically divergent numbers.
- **The Collector can fix missing instrumentation.** The Collector processes received data; it cannot infer uncreated business spans or missing context.

## 12. Self-assessment checklist

- [ ] I can distinguish between API, SDK, exporter, instrumentation library, and Collector.
- [ ] I know the roles of `opentelemetry-java` and `opentelemetry-java-instrumentation`.
- [ ] I can choose between the Java agent, starter, or manual API based on service requirements.
- [ ] OpenTelemetry dependencies are versioned consistently; libraries depend only on the API where appropriate.
- [ ] Resources and semantic conventions are configured consistently.
- [ ] Manual spans have proper names, attributes, status, and lifecycle handling.
- [ ] Context is propagated across HTTP, critical executors, and messaging.
- [ ] Metrics have bounded dimensions; logs include trace context where appropriate.
- [ ] SDK/providers are flushed and shut down properly in the application lifecycle.
- [ ] Integration tests verify real telemetry data and guard against duplicate instrumentation.

## Conclusion

The OpenTelemetry Java ecosystem combines the core API/SDK with the Java instrumentation project to support multiple ways of collecting telemetry. The Java agent brings automatic instrumentation for supported libraries; starters and autoconfiguration integrate with frameworks; manual APIs add business semantics; and the Collector processes and routes data. Implementation quality depends on choosing the right components, managing versions and lifecycle, propagating context across execution boundaries, applying semantic conventions, and testing real telemetry output. When these responsibilities are clearly defined, Java/Spring Boot applications can provide consistent traces, metrics, and logs for diagnosing cross-service request flows.
