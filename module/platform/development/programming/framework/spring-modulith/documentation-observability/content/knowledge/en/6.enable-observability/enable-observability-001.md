# Adding spring-modulith-observability-core

## 1. Goal of Enabling Observability

In a Spring Boot application structured with **Spring Modulith**, application modules have distinct business boundaries but typically run within the same process. For example, an e-commerce system may have `orders`, `inventory`, and `notifications` modules. An order placement request can trigger a call into the `orders` module, publish an `OrderPlaced` event, and then be handled by listeners in other modules.

To **verify the modular architecture at runtime**, we need to know:

- Which calls actually cross the API of an application module?
- How long does each observed interaction take, which module does it belong to, and which operation initiated it?
- How many times is a domain event published, and by which module?
- During asynchronous processing, is trace context propagated to the next task?

Spring Modulith handles the instrumentation part through the **`org.springframework.modulith:spring-modulith-observability-core`** artifact. This is the focus of this lesson in the **Enable Observability** chapter, within the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module. It adds module-boundary signals to the Spring Boot/Micrometer observability foundation.

Expected outcome after this lesson: you can declare the dependency with the right scope, recognize its role compared to Actuator and the Insight starter, add the infrastructure for exporting metrics/traces, and verify it with an actual module interaction.

## 2. What Does Observability Core Do?

According to current Spring Modulith documentation, this artifact is the **runtime implementation infrastructure** for application module observability. There are two main signal groups:

| Signal Group | Mechanism | When Is It Useful? |
| --- | --- | --- |
| **Module entry observation/span** | Spring components in the application module's API are decorated with an interceptor/aspect; when a method is invoked, Micrometer Observation can create a span if a suitable tracing handler is present. | Identifies which parts of the execution flow cross module boundaries and measures duration at instrumented entry points. |
| **Domain event publication metrics** | Registers counters for domain events published in the application. | Tracks event publication rates by module and event type; detects abnormal trends. |

Spring Modulith relies on the runtime `ApplicationModules` model to identify modules and the components belonging to their APIs. Therefore, this dependency directly supports the goal of **observing cross-boundary interactions**, rather than generating detailed telemetry for every Java statement or every internal method.

### 2.1. What Is Created vs. What Is Only Enabled?

```mermaid
flowchart LR
    A["Spring Modulith: ApplicationModules"] --> B["observability-core"]
    C["Spring component in module API"] --> B
    D["Domain event publication"] --> B
    B --> E["Micrometer Observation"]
    B --> F["Micrometer Counter"]
    E --> G["Tracing handler / tracer"]
    G --> H["Trace exporter"]
    H --> I["Zipkin / Tempo / Jaeger / Collector"]
    F --> J["MeterRegistry"]
    J --> K["Prometheus / metrics backend"]
```

`spring-modulith-observability-core` is responsible for **creating module-tagged observations and metrics**. For data to appear on a dashboard, the application also needs a registry, tracer, exporter, or collector depending on the purpose. Specifically:

- **Having core** does not automatically mean **having traces in Tempo/Zipkin**.
- **Having Spring Boot Actuator** does not automatically mean **having a tracer/exporter**.
- **An increasing event counter** does not prove that listeners finished processing.
- **Having a module graph** does not prove that every dependency is executed in a specific request.

## 3. Adding the Dependency to Your Project

### 3.1. When You Need Observability Without Module Actuator

With Spring Modulith 2.x, which separates `observability-api` and `observability-core`, declare **core at runtime**. Example in Gradle Groovy DSL:

```groovy
dependencies {
    // Spring Boot has configured the project's own dependency management.
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Enable Spring Modulith instrumentation.
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
}
```

If using Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-core</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

These examples assume the project is already a Spring Boot application and has imported a compatible **Spring Modulith BOM** (or uses an equivalent version management mechanism). Do not copy an arbitrary Spring Modulith version into a project running a different Spring Boot version. In Gradle without a BOM, you can declare `implementation platform('org.springframework.modulith:spring-modulith-bom:<compatible-version>')` using a **real, compatible** version chosen by your team, and omit versions on the individual dependencies.

**Why use `runtimeOnly`?** Core is discovered and activated by Spring Boot/Spring Modulith when the application runs; regular business code does not need to import its instrumentation implementation classes. Maven uses `<scope>runtime</scope>` for the same reason. The Spring Modulith runtime module model and supporting components are pulled in via the required dependencies, though you should still inspect the dependency tree in your actual project.

### 3.2. When Do You Need `spring-modulith-observability-api`?

If you only use default behavior, you generally **do not need to add the API directly**. If your codebase needs to customize counters or conventions, declare the API on the **compile classpath**:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
```

Examples of extension types in the `org.springframework.modulith.observability` package include `ModulithEventMetricsCustomizer` and `ModulithObservationConvention`. The API is separated from core because it serves as the contract for application code, whereas core is the implementation. Avoid referencing internal classes from `observability-core` directly in domain code just to enable observability.

### 3.3. What If You Already Use `spring-modulith-starter-insight`?

**You do not need to add core a second time.** According to Spring Modulith 2.x documentation, the Insight starter already brings in:

| Dependency via Insight starter | Purpose |
| --- | --- |
| `spring-modulith-observability-core` | Runtime instrumentation |
| `spring-modulith-observability-api` | Extension and customization API |
| `spring-modulith-actuator` | Exposes the module model via `/actuator/modulith` |
| `spring-boot-starter-actuator` | Spring Boot Actuator infrastructure |

Insight is appropriate when you need both **reading the module graph** and **observing interactions**. Installing core separately is appropriate when you only need observability or want to assemble components explicitly. In Gradle, the API is pulled in transitively at runtime by the starter, so if you directly compile code against the API, ensure the API is present on the compile classpath.

```groovy
dependencies {
    // Alternative option if both Modulith Actuator and observability are needed.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

**Version note:** documentation for older Spring Modulith lines may mention the `spring-modulith-observability` artifact before it was split into API/core. Consult the documentation and BOM for the exact version you use rather than mixing old and new artifact names.

## 4. First Signal: Spans at Application Module Entry Points

### 4.1. What Does a "Module Entry" Mean?

An application module is structured under its root package with an API accessible from other modules. Core includes a mechanism to observe **Spring beans belonging to a module's API**, recording invocations to those methods.

Example:

```text
com.example.shop
├── orders
│   ├── OrderService.java       <-- Spring bean in module API
│   ├── OrderPlaced.java        <-- Public module event
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── InventoryService.java   <-- API of the inventory module
│   └── internal
│       └── StockRepository.java
└── notifications
    └── internal
        └── NotificationListener.java
```

Suppose `OrderService` calls `InventoryService.reserve(...)` through a Spring bean. When core is enabled and tracing is properly configured, you can see a span for the call **entering the `inventory` module's API**, along with module and method information. However, if `InventoryService` performs 20 internal computations, core does not create 20 separate spans by default merely because they live inside that module.

### 4.2. Key Span Attributes

| Tag on module entry span | Role |
| --- | --- |
| `module.identifier` | Identifier of the invoked module, used to filter traces by module. |
| `module.name` | Display name of the module. |
| `module.invocation-type` | Invocation type, e.g., `bean` or `event listener`. |
| `module.method` | Method at the module entry point being executed. |

An illustrative trace might look like:

```text
traceId=94ac...
HTTP POST /orders
  └─ orders: placeOrder(...)
       └─ inventory: reserve(...)
```

This is an example of an **instrumented** execution path, not a guarantee of identical span names and parent/child relationships across all versions. If a listener runs asynchronously or over a broker, spans can become detached from the original trace when propagation or sampling is missing. Always inspect actual span tags and timings in your tracing UI.

### 4.3. Distinguishing Traces from the Module Graph

A module graph can be generated by Spring Modulith Documenter during build/test, or viewed via Modulith Actuator when the appropriate dependency is present. It describes static dependency structure: "Which modules does `inventory` depend on?". Tracing describes a runtime execution: "In this request, were any calls made through the `inventory` API, and how long did they take?".

Comparing these two sources is very helpful when validating architecture. However, adding `spring-modulith-observability-core` alone **does not automatically generate PlantUML/Canvas documentation, nor does it expose** `/actuator/modulith`. Those capabilities belong to the separate documentation/Actuator artifacts.

## 5. Second Signal: Metrics on Domain Event Publication

Spring Modulith records published domain events and registers two counter groups:

| Micrometer meter name | Meaning |
| --- | --- |
| `module.events.published` | Aggregate counter of domain event publications. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter for a specific event type published by a module. |

The aggregate metric carries low-cardinality keys such as `module.event.type`, `module.identifier`, and `module.name`. The per-event-type metric can be enriched with custom tags when configured properly.

Suppose `orders` publishes an `OrderPlaced` event:

```java
// OrderPlaced.java (package com.example.shop.orders)
public record OrderPlaced(java.util.UUID orderId) {}
```

```java
// OrderService.java (package com.example.shop.orders)
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void placeOrder(UUID orderId) {
        // Simplified example: assume the order has been validated and saved.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

After calling `placeOrder(...)`, the corresponding publication metric can be created/incremented. The example using `ApplicationEventPublisher` only illustrates publishing an event; it does not cover transactions, order persistence, idempotency, or how consumers guarantee processing.

A critical distinction: **"event published" does not mean "listener completed"**. If `notifications` fails to send an email, the publication counter can still increment. To track successful handling, you need consumer logs/metrics, tracing, and potentially the event publication registry depending on your design.

### 5.1. Designing Tags with Cardinality in Mind

Do not attach per-order unique values to metrics:

| Good metric tags | Avoid in metric tags |
| --- | --- |
| `module=orders` | `orderId=...` |
| `eventType=OrderPlaced` | `customerId=...` |
| `channel=web|mobile` if there are only a few values | `requestId`, `traceId` |

Metrics are aggregated numerical time-series data. Every tag combination can create an additional time series; unbounded value sets inflate cardinality and monitoring costs. Business IDs may appear in logs/traces according to your data policy, but avoid putting tokens, personal information, or secret payloads into any telemetry source.

### 5.2. When Customization Is Needed

Declare `spring-modulith-observability-api` on the compile scope to use `ModulithEventMetricsCustomizer` for adding tags to per-event counters, or `ModulithObservationConvention` to customize module observation metadata. Use only tags with a small, stable set of values.

For example, you can derive a `channel` tag from a `WEB`/`MOBILE` enum on the event and map it to one of two constant strings. Do not use an `orderId` value or arbitrary input strings directly as tags.

## 6. Adding Infrastructure to View Metrics and Traces

Enabling core only prepares instrumentation. The following two pipelines require separate configuration.

### 6.1. Metrics Pipeline: Actuator + Micrometer Registry

Gradle example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Development configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

Verify after running the application and publishing at least one event:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/metrics/module.events.published
curl -i http://localhost:8080/actuator/prometheus
```

Important caveats to remember:

- `/actuator/metrics` queries meters that the registry has already seen; an event's meter might not appear **before the event is published**.
- `/actuator/prometheus` requires the Micrometer Prometheus registry and HTTP exposure; enabling exposure alone does not provide an exporter.
- Micrometer meter names and Prometheus time-series names can differ due to naming normalization rules and counter suffixes. Always inspect the actual exported output.
- Restrict Actuator access. In production, expose only the necessary endpoints over appropriate networks and authentication mechanisms.

### 6.2. Tracing Pipeline: Micrometer Tracing + Tracer/Exporter

An observation at a module entry point only becomes a **span visible in a tracing backend** when the Micrometer Observation → tracing handler → tracer → exporter pipeline is properly configured.

With **Spring Boot 4.x**, Spring Boot provides an OpenTelemetry starter:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'

    // Spring Boot 4.x: integrates Micrometer Tracing + OpenTelemetry.
    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
```

With **Spring Boot 3.5.x**, an example OpenTelemetry + OTLP combination per that line's documentation:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

Choose **one** combination matching the version you run. Configure a collector/backend such as OTLP Collector, Tempo, Jaeger, or Zipkin according to the Spring Boot documentation and your trace receiver. OTLP export property names changed between Boot 3.5 and 4.x, so do not mix namespaces:

| Spring Boot line | Common export property group |
| --- | --- |
| 3.5.x | `management.otlp.tracing.*` |
| 4.x | `management.opentelemetry.tracing.export.otlp.*` |

During practice, you can increase sampling to make traces easy to observe:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

This is a **demo** setting: in environments under load, choose an appropriate sampling rate to reduce cost and data volume. If spans do not appear, check sampling, exporter connectivity, a missing tracer, or whether the invoked method is actually at a module entry point instrumented by core.

### 6.3. Logging and Correlation IDs

MDC can carry `traceId` and `spanId` when Micrometer Tracing is configured in Spring Boot. With an appropriate log pattern, operators can filter logs sharing the same trace to go from "`inventory` is slow" to a specific exception or business log message.

```text
INFO  [traceId=ab12... spanId=9f3a...] orders.OrderService - order.accepted
WARN  [traceId=ab12... spanId=03bc...] inventory.StockService - stock.low
```

The values above are illustrative. `traceId` identifies the observed execution trace; `orderId` is a business identifier. Do not assume they are identical, and do not use one to completely replace the other.

## 7. Context Propagation in Asynchronous Processing

A Modulith application often has listeners running via `@Async` or a dedicated executor. The current context is typically bound to the executing thread. When switching threads without propagating context, logs and traces in the listener may lose the original `traceId` or be recorded as an independent trace.

With Spring Framework/Boot supporting Micrometer Context Propagation, one option is `ContextPropagatingTaskDecorator`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class ContextPropagationConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

**Key point:** the decorator must be attached to the **actual executor** performing the work. With Spring Boot's auto-configured `AsyncTaskExecutor`, some versions automatically pick up a decorator bean as shown above; with custom-created executors, you must configure the task decorator directly on that executor. Some Spring Boot versions also support the `spring.task.execution.propagate-context` property. Verify the behavior against your project's Boot version and check actual traces.

If using Reactor, the mechanism differs from standard thread handoffs: check `spring.reactor.context-propagation=auto` in supported versions. If crossing a message broker or another microservice, you must ensure trace headers are injected/extracted accordingly; you cannot rely solely on a single JVM's task decorator.

```mermaid
sequenceDiagram
    participant Client
    participant Orders as orders
    participant Inventory as inventory listener
    participant Backend as tracing backend
    Client->>Orders: POST /orders
    Orders->>Orders: publish OrderPlaced
    Orders-->>Backend: request/module spans
    Orders--)Inventory: dispatch event (possibly async)
    Note over Orders,Inventory: Context propagation is required when switching threads
    Inventory->>Inventory: reserve stock
    Inventory-->>Backend: listener/module span if instrumented and sampled
```

This diagram only illustrates the conceptual flow. Listeners may execute after the request has returned; parent/child relationships between spans and whether they share a trace depend on actual propagation and instrumentation. **Not seeing a listener span is not enough to conclude the listener did not run.**

## 8. Quick Verification with a Sample Application

Follow the signal path sequentially to isolate configuration issues.

| Step | Action | Expected Result |
| --- | --- | --- |
| 1. Check dependencies | Inspect Gradle/Maven runtime dependency tree. | `spring-modulith-observability-core` and compatible base dependencies are present; if using Insight, core is pulled in transitively. |
| 2. Verify modules | Ensure packages are recognized by Spring Modulith as application modules. | Suitable module APIs exist for instrumentation to observe. |
| 3. Publish an event | Invoke the order flow to publish `OrderPlaced`. | The publication counter is registered/incremented when the event is observed. |
| 4. Query the meter | Inspect `/actuator/metrics/module.events.published` after publishing an event. | The meter is present with appropriate module/event tags if the registry and endpoint are ready. |
| 5. Call across boundaries | Make a call from another bean/module into the `inventory` API. | Sampled trace includes a module entry span and descriptive module tags. |
| 6. Test async | Run a listener on an executor and compare traces/logs before and after propagation. | Signals are correlated according to the configured instrumentation/tracing policy. |
| 7. Compare with graph | Generate module documentation or view Modulith Actuator if enabled separately. | Understand static dependencies and compare them against runtime calls. |

### 8.1. Inspecting Actual Dependencies

If the application uses Gradle with the appropriate plugin/module, reference commands:

```bash
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-modulith-observability-core
./gradlew dependencies --configuration runtimeClasspath
```

With Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.modulith
```

The purpose of checking the dependency tree is to confirm **the artifact is actually present at runtime**, avoiding the mistake of placing it in a test-only dependency configuration or having it excluded by another rule.

### 8.2. Common Symptoms

| Symptom | What to Check First |
| --- | --- |
| Application fails to start after adding core | Check the stack trace, BOM, and Spring Modulith/Spring Boot compatibility; inspect the dependency tree for version mismatches. |
| `/actuator/metrics` returns 404 | Is Boot Actuator present? Is the endpoint exposed? Is the management port/base path different? |
| `module.events.published` is missing | Has a domain event been published yet? Is core active and a registry available? Does event publishing go through an instrumented path? |
| Metrics exist, but no module traces | Are tracer/handler/exporter configured? Sampling? Is the call going through a Spring bean in the module API? |
| Listener trace is detached | Is `@Async` or a custom executor used? Is context propagated to the target thread/transport? |
| Traces appear, but module info is wrong | Does the module model recognize packages and nested modules/APIs correctly? Is module detection config applied at runtime? |
| Time-series count grows abnormally | Are dynamic IDs, raw URLs, or user data attached to metric tags? |
| `modulith` endpoint exists, but no event metrics | Actuator graph and observability are separate capabilities; check core, registry, and actual events. |

## 9. Limitations to Understand Before Deploying

1. **Instrumentation does not replace module design.** Enabling core does not prevent invalid cross-boundary dependencies. Use structural verification mechanisms like `ApplicationModules.verify()`/module tests and module documentation alongside telemetry.
2. **Metrics do not confirm event handling outcomes.** The publication counter measures when an event is published; add consumer metrics, retries, or the event publication registry when you need to track processing reliability.
3. **Traces may have gaps.** Sampling, interceptor/proxy boundaries, and context propagation determine which spans are present and linked.
4. **Core does not export the module graph by itself.** For the `/actuator/modulith` endpoint, add Modulith Actuator or the Insight starter; to generate PlantUML/Canvas documentation from source code, use the appropriate `spring-modulith-docs` tool in tests/builds.
5. **Observability data has cost and security requirements.** Never put passwords, tokens, or payment details into logs/traces; avoid high-cardinality metric tags; restrict HTTP exposure and access permissions for Actuator endpoints.
6. **APIs/configurations depend on version.** Tracer/exporter combinations and property names changed between Boot 3.x and 4.x; Modulith artifact names also differ across certain releases. Always consult documentation matching the BOM-managed version.

## 10. Takeaways

`spring-modulith-observability-core` is Spring Modulith's **runtime** component for observing **calls entering application module APIs** and **published domain events**. Adding this dependency activates instrumentation, but does not complete the observability pipeline on its own: metrics require a registry/exporter; spans require a tracing handler, tracer, and exporter; asynchronous processing requires proper context propagation.

If the application already uses `spring-modulith-starter-insight`, core is already included. If you need to customize metrics/conventions from Java code, declare `spring-modulith-observability-api` on the compile scope. Combining the collected runtime data with the module graph and architectural documentation helps verify that module boundaries in your design are properly respected in the live system.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): adding `spring-modulith-observability-core`, module entry spans, domain event publication metrics, conventions, and customizers.
- [Spring Modulith — Appendix C: Spring Modulith modules](https://docs.spring.io/spring-modulith/reference/appendix.html): scope of `observability-api`/`observability-core`, and artifacts pulled in by the Insight starter.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation foundation, cardinality, and context propagation.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracers, sampling, exporters, network propagation, and backends.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing bridge and OTLP exporter combinations for the Boot 3.5 line.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer meter registry, endpoints, and exporting metrics.

> **Example scope:** The Java/Gradle/Maven snippets and traces in this lesson illustrate the mechanisms. They are not a complete application, lack integration tests, and do not represent a production configuration. When applying them, use the proper dependency management, exporters, and data-protection rules for your running system.
