# Essential Spring Boot Actuator, Micrometer, and Application Module Knowledge

## 1. Context and Learning Objectives

In a Spring Boot application built with a **modular monolith** architecture, all business domains may run inside a single JVM process while source code is partitioned into **application modules** with clear boundaries of responsibility. As the system grows, two questions commonly arise:

1. **Architecture:** Which module depends on which? Is a change in `order` directly accessing internal implementation details of `inventory`?
2. **Operations:** During a live order request, how do modules interact? Which part is running slowly, throwing errors, or emitting unusual event volumes?

Spring Modulith supports both **describing/verifying module structure** and **observing cross-module interactions**. To use these features effectively, start by distinguishing three layers of tooling:

| Component | Primary Question | Subject Observed | Example Output |
| --- | --- | --- | --- |
| **Spring Modulith – application module model** | Which modules is the system decomposed into, and what are their dependencies? | Package layout, public APIs, code dependencies | Module graph, Application Module Canvas, `verify()` result |
| **Spring Boot Actuator** | What management data can the running application expose? | Runtime application status and operational endpoints | `/actuator/health`, `/actuator/metrics`, `/actuator/modulith` |
| **Micrometer (Metrics, Observation, Tracing)** | How many executions occurred, how long did they take, and where did execution go? | Runtime measurements and live activities | Counters, timers, observations, traces/spans |

**Expected outcome:** After this lesson, you will understand how Spring Boot exposes operational telemetry via Actuator; how Micrometer structures metrics, observations, and traces; how Spring Modulith recognizes module boundaries; and why **static architecture documentation** must be paired with **dynamic runtime traces** to verify a modular system.

> Scope: This is a foundational lesson for the **Spring Modulith Documentation & Observability** topic. The examples illustrate mechanisms and how to interpret data; they do not replace full production monitoring, security, and testing configurations.

## 2. What Is an Application Module?

### 2.1. From Java Packages to Business Modules

An `application module` is a unit packaging a business capability within the application. Under Spring Modulith's default module detection, direct subpackages under the root package containing the `@SpringBootApplication` class typically represent modules.

Example:

```text
com.example.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   ├── OrderPlaced.java
│   └── internal
│       └── JpaOrderRepository.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── StockRepository.java
└── payment
    ├── PaymentManagement.java
    └── internal
        └── PaymentGatewayAdapter.java
```

In the example above, `order`, `inventory`, and `payment` are application module candidates. They remain Java packages inside the same Spring Boot application—they are **not** three microservices, nor do they automatically become separate processes.

Ordinarily, accessible types in each module's root package form the module's **exposed API**. Types placed in an `internal` package are treated as implementation details and should not be referenced directly by other modules. Spring Modulith also supports `@NamedInterface` to explicitly expose additional API groups in subpackages.

Distinguish:

- **Logical boundary:** Each module owns its business logic, data, and integration points.
- **Source-code boundary:** Packages and public APIs dictate what other modules are allowed to depend on.
- **Process boundary:** In a modular monolith, multiple modules can share a JVM, Spring `ApplicationContext`, and infrastructure.

### 2.2. Module Dependency Graph (Module Graph)

If `order` calls a Spring bean belonging to `inventory`'s API, an `order → inventory` dependency appears. If `payment` listens to an event published by `order`, the model can also represent relationships created by event listeners.

```mermaid
flowchart LR
    O["order"] -->|"Calls API"| I["inventory"]
    O -->|"Publishes OrderPlaced"| E(("Event"))
    E -->|"Listens"| P["payment"]
```

The diagram is a conceptual model: edge directions depict interaction types; the concrete shape of a module graph must be **derived from actual source code**, not guessed from package names or hand-drawn charts.

In tests, you can use Spring Modulith's model to verify structure:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void modulesFollowBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Default rules in `verify()` include detecting dependency cycles, unauthorized access to module internals, and violations of explicitly declared dependency allowlists (if configured). For instance, `order.internal` should not be used by `payment` as a public API.

**Core point:** `verify()` checks **code structure**. It does not tell you how many milliseconds a live order transaction takes. That problem belongs to **observability**.

### 2.3. Documentation as an Architectural Snapshot

Spring Modulith provides `Documenter` to generate module artifacts from `ApplicationModules`, including:

- **C4** or **UML** component diagrams for all modules combined and for individual modules.
- **Application Module Canvas** documenting base packages, Spring components, aggregate roots, published/listened events, and configuration properties recognized by the tool.
- Aggregating documentation linking diagrams and canvases together.

Conceptual example inside a test/documentation generation class (requires `spring-modulith-docs` on the corresponding classpath):

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class DocumentationTests {

    @Test
    void generateModuleDocumentation() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases()
                .writeAggregatingDocument();
    }
}
```

Generated files are typically written to the `spring-modulith-docs` directory under the build directory. This is a **snapshot at documentation generation time**; re-run it whenever code structure changes. Structural diagrams do not by themselves show call speed, frequency, or runtime errors.

## 3. Spring Boot Actuator: Gateway to Operational Information

### 3.1. What Are Management Endpoints?

Spring Boot Actuator adds management and monitoring endpoints to an application. When `spring-boot-starter-actuator` and matching configuration are present, HTTP endpoints typically use the `/actuator` prefix.

| Endpoint | Purpose | Notes |
| --- | --- | --- |
| `/actuator/health` | Check application health and health indicators | Detail level depends on configuration and access rights |
| `/actuator/info` | Expose configured application metadata | Does not include all metadata by default |
| `/actuator/metrics` | List, inspect measurements, and filter by tags | Requires corresponding meters to be registered |
| `/actuator/prometheus` | Export metrics in Prometheus format | Requires a Prometheus registry and permitted access |
| `/actuator/modulith` | Present Spring Modulith application module metadata | Requires Modulith Actuator support; not a default Boot endpoint |

Example manual check when the application runs on port 8080:

```bash
curl http://localhost:8080/actuator/health
curl http://localhost:8080/actuator
curl http://localhost:8080/actuator/metrics
```

The actual accessible endpoint list depends on Spring Boot version, classpath dependencies, **access/exposure** settings, and security rules. Endpoints not permitted for exposure may not appear in HTTP discovery or may return errors when invoked.

### 3.2. Selectively Enabling Endpoints

Example configuration for a development environment focused on learning modularity and metrics:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,modulith,prometheus"
```

This is an **HTTP exposure allowlist**, not a command that creates missing endpoints. Without Modulith Actuator on the classpath, `modulith` will not appear; without a Prometheus registry, `prometheus` has no data to serve.

In production environments, expose only strictly necessary endpoints over a controlled management network; enforce authentication, authorization, and sensitive-data filtering. Avoid exposing `*` on public management endpoints just for debugging convenience.

### 3.3. How Does Actuator See the Module Graph?

When Modulith Actuator integration is present, `/actuator/modulith` can return a JSON representation of the modules, for example:

```json
{
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
  },
  "order": {
    "displayName": "Order",
    "basePackage": "com.example.shop.order",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      }
    ]
  }
}
```

*This is illustrative data*, not a response from a live running application. In the JSON structure, `dependencies[].target` points to the target module; `dependencies[].types` indicates dependency types such as `DEFAULT`, `USES_COMPONENT`, or `EVENT_LISTENER`.

This endpoint is useful for asking: *Which modules and relationships does the running build actually recognize?* However, the JSON module graph **does not count invocations** and **does not measure latency** per edge. Knowing runtime interaction intensity requires metrics and traces.

## 4. Micrometer: Foundation for Measurement and Observability

### 4.1. Metrics, Logs, and Traces Complement One Another

**Observability** is the ability to infer a system's internal state from the signals it emits. Three common signal groups are:

| Signal | Answers | Typical Shape |
| --- | --- | --- |
| **Logs** | What event or error did the application record at this moment? | Timestamped record with severity, error code, trace ID |
| **Metrics** | How often does a phenomenon happen, how fast/slow, and what is the trend? | Total event count, p95 processing duration, errors per minute |
| **Traces** | Which steps did a workflow traverse, and how long did each take? | Trace of spans HTTP → order → inventory → payment |

Metrics are well suited for dashboards and trend-based alerts. Traces are suited for investigating **one specific execution**. Logs provide technical or business context at each point. Having only one of the three signals is rarely enough to determine root cause.

### 4.2. Measurement Types in Micrometer

`Micrometer Metrics` provides a vendor-neutral API across monitoring backends. Foundational concepts:

- **MeterRegistry:** Where meters are registered, managed, and exported to the chosen backend.
- **Counter:** Tracks monotonically increasing counts, such as orders received or events published.
- **Timer:** Measures execution count and total duration; can optionally record histograms/percentiles.
- **Gauge:** Tracks a current value that can go up or down, such as items currently queued.
- **Tag:** Dimensional label slicing a metric, such as `module=order` or `result=success`.

Example counting confirmed orders:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
class OrderMetrics {

    private final MeterRegistry meterRegistry;

    OrderMetrics(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    void recordConfirmation(String outcome) {
        // outcome only takes bounded values such as "success", "failure".
        meterRegistry.counter(
                "orders.confirmed",
                "module", "order",
                "outcome", outcome
        ).increment();
    }
}
```

The metric name `orders.confirmed` is application-defined. It is **not a default Spring Modulith metric name**. The example uses bounded tag values; never attach `orderId`, email, or unique transaction IDs as metric tags because that inflates **cardinality** (number of distinct metric time series), driving up storage and query costs.

A duration measurement can be built with `Timer`:

```java
Timer.Sample sample = Timer.start(meterRegistry);
try {
    confirmOrder();
} finally {
    sample.stop(meterRegistry.timer("orders.confirm.duration", "module", "order"));
}
```

This is a technical instrumentation pattern wrapping an operation; `confirmOrder()` represents an existing business method. In real code, consider placement, error handling, and avoiding registering duplicate meters for the same measurement.

### 4.3. Observation Connects Metrics with Tracing

In the Spring ecosystem, **Micrometer Observation** provides a unified instrumentation point. An `Observation` carries a name, context, and key-values; registered `ObservationHandler`s can translate it into metrics and/or tracing data depending on actual dependencies, handlers, and exporters.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class OrderConfirmationService {

    private final ObservationRegistry observationRegistry;

    OrderConfirmationService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    void confirm() {
        Observation.createNotStarted("orders.confirm", observationRegistry)
                .lowCardinalityKeyValue("module", "order")
                .observe(() -> {
                    // Perform the order confirmation task.
                    performConfirmation();
                });
    }

    private void performConfirmation() {
        // Illustrative business logic.
    }
}
```

In particular, understand the two types of key-values:

- **Low cardinality:** Small, relatively stable value sets (`module=order`, `operation=confirm`). Suitable for both **metrics** and **traces**.
- **High cardinality:** Many distinct values (`orderId=...`, `userId=...`). In the Micrometer Observation model, these belong on **traces**, not metric tags; still evaluate security and personal data rules.

`ObservationRegistry` is the observation coordinator. Creating an `Observation` alone does not guarantee seeing a span in Zipkin/Tempo or a metric in Prometheus: you must configure and connect the proper recording/exporting components.

### 4.4. Traces, Spans, and Propagation

A **trace** represents an entire processing chain; **spans** represent segments of work with parent–child relationships, start/end times, and attributes.

Example order confirmation flow:

```text
Trace: HTTP POST /orders/42/confirm
└── Span: HTTP request
    └── Span: order.confirm
        ├── Span: inventory.reserve
        └── Span: payment.charge
```

In a modular monolith, these spans may execute within the **same process**, as they represent distinct logical operations rather than necessarily network calls.

**Context propagation** transfers observation context, including the current trace/span, when code switches to another thread or pipeline. For instance, an `@Async` listener running on a separate executor can lose its parent–child relationship if context is not propagated properly.

One approach for custom executors is attaching Spring Framework's `ContextPropagatingTaskDecorator`; Spring Boot/Reactor also offer corresponding propagation options depending on version and runtime environment. Therefore, when a trace breaks at an asynchronous event, inspect **how the listener executes, which executor is used, and propagation configuration** before concluding modules failed to interact.

**Keep the distinction clear:** Metrics can count every invocation; tracing usually uses **sampling**, meaning some requests are not exported as traces. Never derive total event counts from sampled trace counts without accounting for sampling.

## 5. How Spring Modulith Connects Actuator and Micrometer

### 5.1. The Building Blocks

Spring Modulith leverages application module metadata to identify which components belong to module APIs and integrates observability for module interactions.

| Capability | Typical Spring Modulith Artifact | Role |
| --- | --- | --- |
| Structural model / verification | `spring-modulith-core` | Module discovery, dependencies, `verify()` |
| Architecture doc generation | `spring-modulith-docs` | `Documenter`, diagrams, canvases |
| Exposing modules via Actuator | `spring-modulith-actuator` | `/actuator/modulith` endpoint |
| Runtime observability | `spring-modulith-observability-core` | Instrumentation for supported interactions |
| Convenient starter bundle | `spring-modulith-starter-insight` | Combines Actuator and observability support |

For Spring Modulith versions that provide `spring-modulith-starter-insight`, the following Gradle snippet shows basic runtime dependencies:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Only needed when exporting in Prometheus format:
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

This example assumes the project configures compatible dependency management/BOMs for **Spring Boot and Spring Modulith**; exact library versions must come from the project's version alignment. The insight starter adds Modulith Actuator and module observability; to **export traces to an external system**, you still need a tracer/bridge/exporter compatible with your Spring Boot version. If you do not use the insight starter, you can declare the Actuator and observability artifacts separately.

### 5.2. When Are Module Spans Created?

Spring Modulith can instrument Spring components on a **module's API** and emit Micrometer spans for calls traversing supported points. Span metadata may include:

- `module.identifier`: technical identifier of the module.
- `module.name`: human-readable module name.
- `module.invocation-type`: invocation kind, such as bean call or event listener.
- `module.method`: invoked method.

For example, when handling `OrderPlaced`, a trace can show traversal from `order` to a listener in `payment` and each step's duration. However, do not assume **every internal Java call** automatically gets a span: instrumentation depends on supported join points, Spring beans/proxies, module APIs, and runtime configuration.

Diagram combining the layers:

```mermaid
flowchart TD
    CODE["Source code and packages"] --> MODEL["Spring Modulith ApplicationModules"]
    MODEL --> DOCS["Documenter: module graph, canvas"]
    MODEL --> ACT["Modulith Actuator: /actuator/modulith"]
    RUN["Bean calls / events at runtime"] --> OBS["Instrumentation + Micrometer Observation"]
    OBS --> M["Metrics / Prometheus"]
    OBS --> T["Traces / Zipkin, Tempo..."]
    ACT --> REVIEW["Compare architecture and behavior"]
    DOCS --> REVIEW
    M --> REVIEW
    T --> REVIEW
```

How to read it: the path from source code to docs/endpoints represents **structure**; the path from runtime execution to metrics/traces represents **behavior**. Combining both branches helps spot discrepancies between intended architecture and actual runtime behavior that warrant investigation.

### 5.3. Event Metrics in Spring Modulith

Alongside module-interaction spans, Spring Modulith documentation describes two counter groups for **published domain events**:

- `module.events.published`: count of event publications, breakable down by `module.identifier`, `module.name`, and `module.event.type`.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: a dedicated metric for a specific event type of a specific module, further customizable when needed.

An illustrative metric name is `module.events.published.order.OrderPlaced`; the actual metric exists only once an event is published and the corresponding instrumentation is active. Distinguish **event published** from **event successfully processed**: a counter incrementing on publish does not prove listeners finished, data was persisted, or the business transaction succeeded.

With Actuator metrics enabled, try:

```bash
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/metrics/module.events.published
curl "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:order"
```

The final URL is meaningful only if the meter exists and actually carries the tag/value `module.identifier=order`. Trigger test data with a business flow that publishes an event before checking.

**Note when using Prometheus:** Micrometer-style meter names (`module.events.published`) may be transformed when exported under Prometheus naming conventions; do not pass the transformed name when querying `/actuator/metrics/<meter-name>`.

## 6. Guided Lab: Observing the Order Flow

Suppose the system has three application modules: `order` (order intake), `inventory` (stock reservation), and `payment` (payment processing). The goal is to verify both dependency relationships and the runtime interactions produced when confirming an order.

### Step 1 — Confirm Designed Boundaries

Use `ApplicationModules.of(ShopApplication.class)` to inspect the model, call `verify()` in an architecture test, and generate diagrams with `Documenter`.

You should be able to read: which `inventory` APIs `order` uses, which event types are published and listened to, and whether any module accesses an `internal` package or introduces a dependency cycle.

### Step 2 — Check What the Running Application Exposes

Start the application with Modulith Actuator integrated and suitable exposure settings, then call:

```bash
curl http://localhost:8080/actuator/modulith
```

Look up the `order` module key and its `dependencies` array. Compare with the module graph generated from source code of the same build revision. If the two sources diverge, check which build is running, how module detection works, and whether configuration sits in runtime sources.

### Step 3 — Generate Live Activity

Send an order confirmation request to the test API; business logic may call `InventoryManagement` or publish `OrderPlaced`. Observe:

- Does the `module.events.published` counter increment after the application publishes the event?
- Does the trace contain spans representing module entry or matching listeners?
- If the listener runs asynchronously, does the trace preserve contextual links across threads?
- When intentionally triggering a payment failure, what different perspectives do logs, metrics, and traces provide?

Do not conclude an event was lost merely because a span is missing. Check instrumentation, sampling, exporter, and context propagation.

### Step 4 — Cross-Check Results

| Observation | Conclusion You Can Draw | What Remains Unproven |
| --- | --- | --- |
| `verify()` passes | Checked structural constraints found no violations | That all business logic works properly |
| `/actuator/modulith` shows `order → inventory` | Runtime model recognizes that dependency | How many actual calls occurred |
| `module.events.published` counter increments | Event publication was recorded | That listeners finished successfully |
| Trace shows a slow `inventory` span | Instrumented step had high duration in that trace | That every request is equally slow |
| Async event trace is missing | Need to check sampling, exporter, instrumentation, and propagation | That no event existed or modules failed to interact |

### Step 5 — Decide on Improvements

If the module graph has an unwanted edge, fix how modules depend on each other (use only exposed APIs or appropriate event communication) and re-run `verify()`. If traces reveal `inventory` is slow, inspect queries, transaction locks, resources, or I/O for that specific operation. These are two distinct classes of fixes: **fixing architecture** versus **optimizing runtime behavior**.

## 7. Common Misconceptions

1. **"Having Actuator means having tracing."** Actuator provides management endpoints and observability integration, yet tracing still requires matching components to create and export spans to a backend.
2. **"`/actuator/modulith` is a live call graph."** This endpoint exposes structural module metadata. Viewing live call flows requires instrumentation and traces.
3. **"Metrics can carry any ID for filtering."** Tags holding unique values per order/user inflate cardinality sharply; keep tag value sets bounded and keep identifying data out of metric tags.
4. **"Published event equals processed event."** Publication counters only measure emission. Confirming listener outcomes requires checking execution states, logs, traces, or the corresponding event publication tracker.
5. **"Enabling `@Async` automatically preserves the same trace."** Thread switches require propagation configured for the executor/pipeline. Missing propagation can sever span relationships.
6. **"Generated docs always match the running build."** Diagrams generated from another commit may drift from deployed code. Track build versions and regenerate docs when architecture changes.
7. **"No metric/trace means no interaction happened."** There may be no test traffic yet, unexposed endpoints, uninstrumented call sites, dropped traces via sampling, or a broken exporter.

## 8. Self-Check Knowledge Criteria

After this lesson, you should be able to answer these questions without looking up configuration:

- When should you use `ApplicationModules.verify()`, when `Documenter`, and when `/actuator/modulith`?
- Why should `order.internal.JpaOrderRepository` not be accessed directly by `payment`?
- What are the differences among `Counter`, `Timer`, `Observation`, `trace`, and `span`?
- Why is `module=order` suitable as a metric tag while `orderId=42` generally is not?
- If an `@Async` listener does not appear in the same trace, what should you inspect?
- How do you distinguish "event published" from "listener processed successfully"?
- Why must you cross-check the **module graph** with **metrics/traces** before concluding a modular design is operating properly?

## 9. Official References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module detection, APIs, and named interfaces.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): module verification rules.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): module diagrams and Application Module Canvas.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Modulith Actuator, module spans, and event metrics.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure and security.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MeterRegistry, metrics endpoint, and tags.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): ObservationRegistry and context propagation.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracers, exporters, and trace propagation.

> **Key takeaway:** Spring Modulith gives us a model of **which module is permitted to interact with which**; Actuator lets us inspect metadata and measurements exposed by the application; Micrometer lets us observe **interactions that actually happened**. Together, all three help explain and verify modular architecture while a Spring Boot application is running.
