# The Role of `spring-modulith-starter-insight`

## 1. What Problem Does Insight Starter Solve?

A Spring Boot application following a **modular monolith** architecture can be divided into multiple *application modules* such as `ordering`, `inventory`, and `payment`. Separating modules in the source code helps define the public API, internal implementation, and dependency directions across features. However, when the application runs, the development team still needs to know:

- Which application modules does the running version actually recognize, and how do they depend on each other?
- When a user places an order, which module boundaries did the call cross and where was time spent?
- Which domain events are published, and at what frequency?
- Can this data be provided to existing metrics/tracing systems without writing a custom instrumentation layer for each module?

**`org.springframework.modulith:spring-modulith-starter-insight`** is the *starter that integrates Spring Modulith runtime observability*. It brings in two main feature groups: a **Spring Boot Actuator endpoint describing module structure** and **Micrometer-based instrumentation for module/domain event interactions**. The starter also pulls in the foundational Spring Boot Actuator support.

This is the bridge between the **intended architecture in source code** and **operational evidence**. Insight Starter does not fix module design on its own, nor does it replace boundary verification via tests; it makes the structure and part of the runtime interactions observable.

### Lesson Objectives

After this lesson, you will be able to explain the components that Insight Starter activates, add the starter to an application with a matching version, enable and read the `/actuator/modulith` endpoint, distinguish event metrics from tracing spans, configure a basic data export pipeline, troubleshoot common observability issues, and determine when to use the starter versus only its corresponding sub-modules.

## 2. Where Does Insight Starter Fit in the Spring Modulith Ecosystem?

Spring Modulith has multiple functional groups. Insight Starter focuses on **production-ready features**, i.e., capabilities useful when an application is running, rather than covering the entire ecosystem.

~~~mermaid
flowchart TB
    Application["Spring Boot application with application modules"]
    Starter["spring-modulith-starter-insight"]
    Actuator["spring-modulith-actuator"]
    Observe["spring-modulith-observability-core"]
    BootActuator["spring-boot-starter-actuator"]
    AppModules["Module structure / dependencies"]
    Meters["Micrometer event metrics"]
    Spans["Micrometer module-entry observations / spans"]
    Infra["Registry, tracing bridge, exporter, backend"]

    Application --> Starter
    Starter --> Actuator
    Starter --> Observe
    Starter --> BootActuator
    Actuator --> AppModules
    Observe --> Meters
    Observe --> Spans
    Meters -. "add registry if needed" .-> Infra
    Spans -. "add tracer/exporter if needed" .-> Infra
~~~

The diagram illustrates the **functional integration role**, not a complete list of every transitive Maven/Gradle dependency. In the Spring Modulith 2.2 documentation, the starter bundles Actuator support and `spring-modulith-observability-core` with Spring Boot Actuator capabilities.

| Component | Role | When is it needed? |
| --- | --- | --- |
| `spring-modulith-starter-insight` | Brings both module-structure Actuator and module observability into the application. | You want to enable both observation angles with minimal declarations. |
| `spring-modulith-actuator` | Registers the `modulith` endpoint to inspect modules and dependencies. | You only need runtime module structure. |
| `spring-modulith-observability-core` | Instruments module API entry points and registers metrics for domain events. | You only need module/event interaction signals. |
| `spring-boot-starter-actuator` | Provides the Actuator infrastructure and Spring Boot management endpoints. | You need Actuator when picking individual parts separately. |
| `spring-modulith-observability-api` | Enables using observability customization APIs, e.g., `ModulithEventMetricsCustomizer` in source code. | Only needed at compile scope when writing custom configuration. |
| Micrometer registry/tracing bridge/exporter | Sends metrics and traces to Prometheus, Zipkin, Grafana Tempo, etc. | When you need to store, query, and visualize data outside the process. |

**Do not equate Insight Starter with other features:**

- **Architecture verification**: `ApplicationModules.verify()` checks for cyclic dependencies, access to module internals, and dependency rules. This is a source code analysis/testing activity.
- **Design documentation generation**: `Documenter` generates module diagrams and documents such as the Module Canvas during build/test.
- **Event Publication Registry**: tracks event publication and processing state to improve reliability for event-driven interactions. Having an event publication counter from Insight Starter does not mean you already have a mechanism guaranteeing event reprocessing.
- **Distributed tracing backend**: the collection store and trace viewer UI are configured separately; Insight Starter creates observation points, not a Zipkin/Tempo deployment.

## 3. Adding the Dependency Correctly

### 3.1. Maven: minimal declaration

For a Spring Boot project with a compatible version, add the starter in **runtime scope**. The illustrative example uses Spring Modulith 2.2.0, a stable release at the time of writing:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <version>2.2.0</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

If the project already imports a compatible `spring-modulith-bom`, omit the dependency's `<version>` and let the BOM manage versions. An example of Maven dependency management:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>2.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

### 3.2. Gradle: minimal declaration

With Gradle Kotlin DSL, if no BOM or other dependency management mechanism is set up yet:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight:2.2.0")
}
~~~

In a project using a BOM, you can let the BOM manage the version instead of pinning it per dependency. **Do not arbitrarily mix versions of Spring Modulith artifacts.** Always check the Spring Boot compatibility matrix: the Spring Modulith 1.x line is widely used with Spring Boot 3.x, whereas the 2.x line targets Spring Boot 4.x. Examples in this lesson use declarations from the **2.2** line; if you are on Boot 3.x, pick a compatible Spring Modulith 1.x version and verify the corresponding sub-artifact names for that branch.

### 3.3. When is the combined starter unnecessary?

If you only want to view the dependency graph of the running version, you can declare `spring-modulith-actuator` and `spring-boot-starter-actuator`. If you only want instrumentation without the `modulith` endpoint, you can use `spring-modulith-observability-core` on its own along with appropriate Micrometer infrastructure (for Spring Modulith 2.x).

For real-world applications needing both the module map and interaction observability, **Insight Starter is usually the first choice** because it reduces manual dependency assembly. However, the starter is a **runtime utility bundle**, not an automatic switch that provides every dashboard, exporter, architecture check, or design document.

## 4. Running Example: An Order Processing System

Suppose a Spring Boot application has the following structure:

~~~text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderService.java
│   └── OrderPlaced.java
├── inventory
│   └── InventoryService.java
└── notification
    └── OrderPlacedListener.java
~~~

- `ordering` calls the public API of `inventory` to reserve items.
- `ordering` publishes the `OrderPlaced` domain event after business processing.
- `notification` has a listener that consumes `OrderPlaced` to send a notification.

~~~mermaid
sequenceDiagram
    actor Client
    participant O as ordering
    participant I as inventory
    participant E as ApplicationEventPublisher
    participant N as notification
    Client->>O: POST /orders
    O->>I: reserveItems(...)
    I-->>O: items reserved
    O->>E: publishEvent(OrderPlaced)
    E-->>N: dispatched to listener
    O-->>Client: order result
    Note over E,N: Listener execution timing depends on synchronous/asynchronous configuration
~~~

For the same order placement, Insight Starter opens up **two complementary perspectives**:

1. Actuator exposes that `ordering` has a dependency relationship on `inventory`, and the event-consuming module may depend on `ordering`'s event type.
2. Metrics and traces help identify the publication rate of `OrderPlaced` and the module API entry points instrumented during request processing.

Note the relationship direction: in the module graph, a listener referencing the `OrderPlaced` class can create an **`notification → ordering`** edge; in the business flow diagram, the event flows from `ordering` to `notification`. The source-code dependency graph and the runtime data flow can have opposite directions.

## 5. First Feature: Module Graph via Spring Boot Actuator

Insight Starter activates the component that enables querying application module information from the running Spring Boot process. The endpoint has **ID `modulith`**; when accessible over HTTP, the path is typically:

~~~http
GET /actuator/modulith
~~~

**Illustrative** JSON response for the order processing system:

~~~json
{
  "ordering": {
    "displayName": "Ordering",
    "basePackage": "com.example.shop.ordering",
    "dependencies": [
      { "target": "inventory", "types": ["USES_COMPONENT"] }
    ]
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
  },
  "notification": {
    "displayName": "Notification",
    "basePackage": "com.example.shop.notification",
    "dependencies": [
      { "target": "ordering", "types": ["EVENT_LISTENER"] }
    ]
  }
}
~~~

| JSON field | Meaning |
| --- | --- |
| `ordering`, `inventory`... | Technical name of the module, used as the key in JSON. |
| `displayName` | Human-readable name of the module. |
| `basePackage` | Root package used to identify the module. |
| `dependencies[].target` | Module that the current module depends on. |
| `dependencies[].types[]` | Dependency types: `DEFAULT` (type reference), `USES_COMPONENT` (uses a Spring component), `EVENT_LISTENER` (event listener). |
| `parent` and `nested` if present | Nested module information. |

The endpoint reports the **architecture recognized in the running application**. It does not return which requests are active, how many times an API was called, or response times. Therefore:

- Seeing an `ordering → inventory` edge **does not mean** every order calls the inventory reservation API.
- Not seeing an expected edge is a signal to check module detection or runtime configuration.
- If the project customizes module detection only in test sources, runtime does not automatically apply those customizations. Any customizations needed at runtime must exist in production sources.

To detect boundary violations before deployment, you still need verification via `ApplicationModules.verify()` and appropriate architectural tests.

## 6. Second Feature: Metrics from Domain Events

Spring Modulith observes domain events published in the application through Micrometer. Two important counter families are:

| Metric | Interpretation |
| --- | --- |
| `module.events.published` | Aggregate counter of domain event publications. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter for a specific event type of a module, which can carry additional business tags. |

The aggregate counter includes tags such as `module.identifier`, `module.name`, and `module.event.type` to break down by module and event type. The per-event counter can be customized using `ModulithEventMetricsCustomizer` when adding `spring-modulith-observability-api` at compile scope.

In the example, the publication count of `OrderPlaced` can answer the question: *In the last 10 minutes, how many order-placed events did the ordering module publish, and has the rate spiked abnormally?* This counter **does not equate** to the number of successfully committed orders or the number of emails finished sending.

A metric named `module.events.published` is a **Micrometer meter name**. When exported via Prometheus, the registry may normalize the name according to Prometheus conventions; do not guess the exported string name without inspecting actual output.

### Example Metrics Check

Once the application is running and the `metrics` endpoint is exposed:

~~~bash
curl -s http://localhost:8080/actuator/metrics/module.events.published
~~~

To filter for a specific module, you can use query parameters matching registered tags:

~~~bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:ordering"
~~~

If you want Prometheus to scrape the data, the application needs the corresponding registry, for example with Gradle:

~~~kotlin
dependencies {
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

When Actuator configuration allows, `/actuator/prometheus` becomes accessible. **Insight Starter does not provide a Prometheus server or dashboard itself**; the registry only exposes data in a format suitable for external systems to collect.

## 7. Third Feature: Observations and Tracing Across Module Boundaries

With `spring-modulith-observability-core` brought in by Insight Starter, Spring components belonging to an **application module's public API** can have an aspect attached to intercept calls and create a Micrometer Observation. When integrated with a suitable tracer, those observations can become **spans** in a trace.

Module-entry span tags according to the documentation:

| Tag | Illustrative example | Meaning |
| --- | --- | --- |
| `module.identifier` | `inventory` | Identifier of the called module. |
| `module.name` | `Inventory` | Display name of the module. |
| `module.method` | `reserveItems` | Observed entry-point method. |
| `module.invocation-type` | `bean` or `event listener` | Invocation type entering the module. |

The trace for an order placement **can** have a logical structure like this:

~~~text
Trace: POST /orders
└── HTTP request span
    └── ordering module entry
        └── inventory module entry: reserveItems(...)
    ... notification listener: on(OrderPlaced)
        (if the listener is instrumented and the trace context is propagated)
~~~

Actual span names, parent/child relationships, and which spans appear depend on the version, execution path, instrumentation scope, and tracer. Not every internal method or every self-invocation within the same bean is recorded as a separate module-entry span.

### How Do Traces Differ from Metrics?

Metrics aggregate many executions to detect trends and anomalies. A trace describes the journey of **a single execution** through instrumented regions, helping analyze which stage is slow. The two data types answer different questions:

- Metrics: "When did the publication rate of `OrderPlaced` jump from 10 to 200 times/minute?"
- Trace: "Did order request `A-123` spend most of its time in `inventory` or in another stage?"

If a span has high latency, inspect inner operations such as JDBC, HTTP clients, or gateways. The duration of a module-entry span covers execution time within the measured scope and does not by itself prove the entire cause comes from that module's internal logic.

### Context Propagation for Asynchronous Listeners

A trace only connects stages when the trace context is propagated across the corresponding call. For listeners running on another thread or via a message broker, context can be lost or split if the executor/messaging is not properly instrumented. In that case, the event was published and the listener may still run, but the listener span does not belong to the HTTP request's trace.

Things to check include: whether the listener is synchronous or asynchronous, how `TaskExecutor` is configured, whether Micrometer context/trace context propagation is in place, and whether the tracer exports the relevant spans. **Having Insight Starter does not guarantee automatic trace linking across all asynchronous boundaries.**

## 8. Configuration to See Real Data

### 8.1. Expose the Necessary Management Endpoints

In a development environment, you can use `application.yml`:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,metrics,prometheus"
  tracing:
    sampling:
      probability: 1.0
~~~

Explanation:

- `modulith`: endpoint describing application modules.
- `metrics`: endpoint listing and reading registered Micrometer meters.
- `prometheus`: endpoint exporting data for Prometheus **when a Prometheus registry is present**.
- `sampling.probability: 1.0`: samples 100% of requests during testing. Under high traffic, consider sampling to avoid high storage costs.

Depending on the Spring Boot version, endpoints must also be permitted by Actuator access/security configuration. In production, restrict access to internal endpoints such as `modulith` and `metrics` using network policies and proper authentication. Do not expose your application's architecture diagram publicly to the Internet.

### 8.2. Add a Tracer and Exporter When Viewing Traces

Insight Starter creates module-level instrumentation, which is **not enough** to export spans to Zipkin, Grafana Tempo, or another backend. You must add a tracer/exporter compatible with Spring Boot and the target system.

Example for a **Spring Boot 4.x** application sending traces via OpenTelemetry/OTLP:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight:2.2.0")
    implementation("org.springframework.boot:spring-boot-starter-opentelemetry")
}
~~~

Spring Boot also offers a Brave/Zipkin option, such as `spring-boot-starter-zipkin` for Boot 4.x. Configuring the OTLP/Zipkin exporter address must follow the documentation of Spring Boot and the backend your project uses; there is no single URL that fits every system.

With **Spring Boot 3.x**, the tracing dependency combination differs from Boot 4.x starters. Use the bridge (OpenTelemetry or Brave), exporter, and configuration documented for your exact Boot 3.x version.

### 8.3. Manual Verification on a Development Machine

After starting the sample application:

~~~bash
# Module map: requires exposing "modulith"
curl -s http://localhost:8080/actuator/modulith

# List of registered meters
curl -s http://localhost:8080/actuator/metrics

# Domain event counter, after publishing a sample event
curl -s http://localhost:8080/actuator/metrics/module.events.published

# Available when a Prometheus registry is present and the endpoint is exposed
curl -s http://localhost:8080/actuator/prometheus
~~~

Next, place an order that goes through `inventory` and publishes `OrderPlaced`. With an active tracer/exporter, find the corresponding trace in the backend UI. Port `8080` and base path `/actuator` are only example values; application configuration may change them.

## 9. "Having the Starter" and "Being Observable" Are Not the Same

Successful dependency resolution only confirms library integration. To actually see data, the entire pipeline must be connected end-to-end:

~~~mermaid
flowchart LR
    A["Application starts and detects modules"]
    B["Actuator/Observability instrumentation"]
    C["Meter / Observation"]
    D["Registry / Tracer"]
    E["Exporter / Backend"]
    F["Query / Dashboard"]
    A --> B --> C --> D --> E --> F
~~~

From this model, symptoms can be categorized as follows:

| Symptom | Potential issue to check | Recommended check |
| --- | --- | --- |
| `/actuator/modulith` returns 404 | Endpoint not registered, not exposed, or access restricted. | Runtime dependency, endpoint exposure/access, port and management base path. |
| `modulith` JSON is missing modules | Module detection or production configuration differs from expected. | Package layout, custom detection strategy, and whether configuration is in production sources. |
| `/actuator/metrics` works, but no event counter appears | No matching event published yet, meter not registered, or observability feature not active. | Trigger a test event, check configuration and dependencies. |
| Counter is visible, but Prometheus cannot scrape | Missing Prometheus registry, endpoint not exposed, or wrong scrape config. | Registry dependency, `/actuator/prometheus`, URL/port, authentication. |
| No spans appear in backend | Missing tracer/exporter, wrong endpoint, or sampling dropped the trace. | Tracing dependency, export config, backend, sampling. |
| Listener is missing from the same trace | Async listener or a boundary not propagating context/instrumented. | Executor/messaging instrumentation, context propagation, log correlation. |
| Traces show modules, yet architecture violations exist | Tracing is not a static dependency verification tool. | Run `ApplicationModules.verify()` in tests/CI. |

### Three Misconceptions to Avoid

**"Adding Insight Starter automatically gives you a Grafana dashboard."** False. The starter helps produce observability data; you still need to configure a registry or tracer, exporter, collector system, and dashboard.

**"An increase in the `OrderPlaced` counter means the listener succeeded."** False. The counter reflects instrumented domain event publication. You need logs, event processing status, or dedicated business metrics for listener outcomes.

**"Seeing a dependency in `/actuator/modulith` means the last request called that dependency."** False. Actuator presents structural relationships. To investigate a specific request's behavior, you need appropriate traces/logs.

## 10. Recommended Rollout Process for Real Projects

1. **Verify boundaries:** design module packages and APIs, and run `ApplicationModules.verify()` in tests to catch invalid dependencies.
2. **Choose versions:** use a Spring Modulith version compatible with Spring Boot and manage versions consistently via the BOM.
3. **Add Insight Starter:** declare `spring-modulith-starter-insight` at runtime; only add individual sub-modules for specialized needs.
4. **Enable endpoints carefully:** expose `modulith` and `metrics` in appropriate environments and secure access.
5. **Connect the observability stack:** add a metrics registry or tracer/exporter matching your backend.
6. **Generate a verification transaction:** execute an order flow whose module APIs and domain events are known beforehand.
7. **Cross-check evidence:** confirm the runtime graph, event counters, and traces match; for async listeners, verify context propagation.
8. **Monitor continuously:** set up dashboards/alerts on genuinely useful indicators, run architectural tests in CI, and review when module design changes.

## 11. Self-Check Questions

**Question 1.** Why does a project that already has `spring-boot-starter-actuator` still need `spring-modulith-starter-insight` to view the module graph and event metrics?

**Answer:** Boot Actuator provides general management infrastructure; Insight Starter adds Spring Modulith's specific support for the `modulith` endpoint and observability at application module/domain event boundaries.

**Question 2.** Does adding Insight Starter and opening `/actuator/modulith` automatically generate module design diagrams?

**Answer:** No. The endpoint is a runtime structural information source. Generating architectural documentation from source code is the responsibility of `Documenter`.

**Question 3.** Why might traces in Tempo/Zipkin still be empty even with the starter present?

**Answer:** Check the tracer, exporter, backend address, sampling, and whether interactions pass through instrumented points. Insight Starter alone does not implement a trace export pipeline.

**Question 4.** In an application sending events asynchronously, why might the event counter increase while no listener span appears in the same trace?

**Answer:** The counter reflects that the event was published; the listener may run on another thread, lack context propagation, or lack proper instrumentation/tracing. You must inspect async configuration and event-processing tracking data.

**Question 5.** When should you use `spring-modulith-actuator` on its own?

**Answer:** When you only need to expose application module structure at runtime and do not yet need interaction instrumentation, alongside the required Spring Boot Actuator infrastructure.

## 12. References

- [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `spring-modulith-starter-insight`, Actuator, module-entry spans, and event metrics.
- [Spring Modulith – Reference](https://docs.spring.io/spring-modulith/reference/): declaring the Spring Modulith BOM and versioned documentation links.
- [Spring Modulith – Spring Boot Compatibility](https://docs.spring.io/spring-modulith/reference/appendix.html): matching Spring Boot and Spring Modulith versions.
- [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure, access, and securing management endpoints.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer meters and registries.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracers, sampling, and trace context propagation.

**Conclusion:** `spring-modulith-starter-insight` is a straightforward gateway to bring an **application module map** and **runtime interaction signals** into the observability of a Spring Boot modular monolith. Treat it as an instrumentation and metadata layer: structure must continue to be verified via tests, and metrics/traces must be connected to collection infrastructure and interpreted in the context of real business flows.
