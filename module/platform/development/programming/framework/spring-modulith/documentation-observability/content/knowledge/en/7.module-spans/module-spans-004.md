# Module Identifier in Spans

## 1. Why Does a Span Need to Know Which Module It Belongs To?

In a Spring Boot application using **Spring Modulith**, application modules such as `orders`, `inventory`, and `payments` have distinct responsibility boundaries, even though they usually run inside the same process. When a request flows from order processing to inventory reservation, a standard trace might show the method name and duration, yet readers also need to know **which module's entry point that method belongs to**.

Spring Modulith adds the **`module.identifier`** attribute to **module entry spans**. This attribute is the logical identifier of the observed application module, enabling you to filter traces, cross-check against the module graph, and verify that runtime interactions cross module boundaries as designed.

This lesson belongs to the **Module spans** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The focus is understanding `module.identifier`: its origin, where it sits on a span, how to use it for architectural verification, instrumentation limits, and how Actuator, event metrics, tracing, and context propagation interact with it.

### Objectives

After this lesson, you will be able to:

- Explain `module.identifier` in a span and distinguish it from `module.name`, `traceId`, `spanId`, and `service.name`.
- Know how to define or read module identifiers from the Spring Modulith model, including `@ApplicationModule(id = ...)` configuration.
- Locate a module entry span by tag and relate it to business operations and inter-module dependencies.
- Verify `module.identifier` during bean calls and asynchronous event processing.
- Diagnose spans that are missing tags, show an unexpected identifier, or do not appear in the tracing backend.

## 2. What Is `module.identifier`?

**`module.identifier`** is the key of an attribute (tag) in the observability metadata provided by Spring Modulith. Its value is the **logical identifier of the application module**: for example, `inventory` or `payments`.

In the Spring Modulith documentation on **Module Entry Spans**, the published keys are:

| Attribute | Purpose | Illustrative example |
| --- | --- | --- |
| `module.identifier` | Identifier of the observed module. | `inventory` |
| `module.name` | Module name used for display. | `Inventory Management` |
| `module.invocation-type` | Invocation type at the entry point. | `bean` or `event listener` |
| `module.method` | Method executed at the module entry point. | `reserve(UUID)` |

The values in the "Illustrative example" column are sample data for explanation. Actual method representations and span names depend on the version, convention, and trace exporter in use.

### 2.1. Identifier Is Identity, Name Is Display Label

Suppose a team organizes an inventory management module. In their monitoring system, they want a stable name for querying both before and after changing the display name:

| Component | Value | Meaning |
| --- | --- | --- |
| Module identifier | `inventory` | Logical identifier key used for module mapping. |
| Module display name | `Inventory Management` | Human-friendly name in documentation and dashboards. |
| Base package | `com.example.shop.inventory` | Location in Java source organization. |
| Trace ID | `c7e...91a` | Identifier of one observed execution journey. |
| Span ID | `9f2...b03` | Identifier of one specific span within the trace. |
| Service name | `shop-backend` | Service/process name for the tracing system. |

`module.identifier` **is not a trace ID**: thousands of different traces can contain spans from the same `inventory` module. Nor is it a **span ID**: one request can call the `inventory` API multiple times, creating multiple spans with the same `module.identifier=inventory` but different span IDs.

`module.name` may be what readers see in documentation; `module.identifier` is better suited as a stable reference key across tools. Still, changing an identifier during development can break existing dashboards or search rules. Manage changes to it just like technical identifiers used outside source code.

### 2.2. Identifier Comes from the Application Module Model

Spring Modulith determines application modules according to the application's module detection rules. In the common setup, a module corresponds to a direct sub-package beneath the root package and receives a matching logical identifier. With custom module strategies or nested modules, the identifier may differ from a package segment name; you should not always infer it solely from package strings.

You can specify the identifier and display name using `@ApplicationModule`, for instance in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

Meaning:

- `id="inventory"` declares the logical identifier of the application module.
- `displayName="Inventory Management"` is the human-readable label.
- Spans associated with this module can be tagged with `module.identifier=inventory` and `module.name=Inventory Management` when instrumented at the proper entry point.

In the Spring Modulith API, `ApplicationModule.getIdentifier()` returns an `ApplicationModuleIdentifier`, whereas `ApplicationModule.getDisplayName()` returns the display name. That is a clean conceptual way to separate module model metadata from tags appearing on spans. Never fabricate arbitrary `module.identifier` values independently at trace sites: they must stay consistent with the module model.

## 3. When Does `module.identifier` Appear on a Span?

### 3.1. Instrumentation Conditions at the Module API

Spring Modulith provides application module interaction observability via `spring-modulith-observability-core`, or via `spring-modulith-starter-insight` (which pulls in observability). According to the official documentation, **Spring components that are part of an application module's API** are decorated to record calls passing through those entry points.

Example flow:

```mermaid
flowchart LR
  A["Client"] --> B["orders.OrderService"]
  B -->|"Call API bean"| C["inventory.InventoryService"]
  C --> D["inventory.internal.StockRepository"]
  B -.-> E["module.identifier=orders"]
  C -.-> F["module.identifier=inventory"]
  D -.-> G["No separate module entry span by default"]
```

A call through the `InventoryService` Spring bean exposed in the `inventory` module's API can produce a module entry observation/span. Internal methods it calls afterward **do not by default** create separate module spans simply because they belong to the same module.

Minimal code example separating two classes into proper packages:

```java
// com/example/shop/inventory/InventoryService.java
package com.example.shop.inventory;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {

    public void reserve(UUID orderId) {
        // Actual validation and stock reservation omitted.
    }
}
```

```java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.stereotype.Service;
import com.example.shop.inventory.InventoryService;

@Service
public class OrderService {
    private final InventoryService inventory;

    public OrderService(InventoryService inventory) {
        this.inventory = inventory;
    }

    public void placeOrder(UUID orderId) {
        // Assume order is validated before reserving stock.
        inventory.reserve(orderId);
    }
}
```

In this example, a module entry span with `module.identifier=inventory` describes **the target module whose API is being executed**; it does not mean the `inventory` module is where the HTTP request started, nor necessarily the caller module.

### 3.2. Required Components

| Component | Role | If missing |
| --- | --- | --- |
| Spring Modulith runtime model | Detects application modules, identifiers, and APIs. | No proper boundary model to instrument. |
| `spring-modulith-observability-core` or Insight starter | Creates observations at module entry points. | No Modulith-provided module entry observations. |
| Spring Boot/Micrometer Observation | Core observation infrastructure and handlers. | Observability signal pipeline is incomplete. |
| Tracer implementation + exporter | Converts observations into spans and ships them to the backend. | Metrics/observations may exist, but no traces appear. |
| Backend such as Tempo, Zipkin, or Jaeger | Stores and queries exported traces. | Nowhere to inspect flow traces. |

Gradle Groovy DSL illustration for **Spring Modulith 2.x**, assuming a compatible BOM is already managed in the project:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'

    // Tracer/OTLP exporter must be added according to your Spring Boot version line.
}
```

If the application already uses `spring-modulith-starter-insight`, there is no need to declare core a second time. Declaring a dependency only enables instrumentation capability; actually seeing traces also depends on sampling, exporter, collector, network configuration, and instrumented runtime calls.

## 4. Reading `module.identifier` Inside a Trace

Suppose a client sends `POST /orders`. `orders` calls the `payments` module to authorize payment, then calls `inventory` to reserve stock.

```text
Trace (illustrative)
traceId = 7db1...
└─ HTTP POST /orders
   └─ orders.placeOrder(...)
      ├─ payments.authorize(...)
      │  attributes: module.identifier=payments, module.name=Payments
      └─ inventory.reserve(...)
         attributes: module.identifier=inventory, module.name=Inventory Management
```

Reading steps:

1. Find the trace by `traceId` or by HTTP/operation query for the request (if supported by your tracing backend).
2. Open the span at the target module boundary; look under **attributes/tags** for the `module.identifier` key.
3. Record `module.identifier`, `module.invocation-type`, `module.method`, and the span's start/end timestamps.
4. Cross-check the identifier against the module list in the module graph or boundary documentation generated by Spring Modulith.
5. If anything looks anomalous, open logs with the same `traceId`/`spanId` to investigate the cause; use metrics to see if the anomaly repeats across many requests.

This is an explanatory example, **not a trace exported from a specific application**. Span names, parent/child hierarchy, and attribute rendering can differ across tracers/backends, especially with asynchronous processing.

### 4.1. Filtering by Module in the Tracing UI

The goal "list traces that entered the `inventory` module" differs from "find a trace for a specific order":

| Goal | Suitable key | Expected result |
| --- | --- | --- |
| Find a specific journey | `traceId` | Spans associated with a single recorded execution. |
| Find an exact span | `traceId` + `spanId` | One specific piece of work inside a trace. |
| Filter interactions entering a module | `module.identifier=inventory` | Module entry spans/traces containing this attribute, depending on backend capabilities. |
| Distinguish bean vs. listener entry points | `module.invocation-type` | Groups calls by interaction type. |
| Analyze a specific API in a module | `module.identifier` + `module.method` | Operations involving the method under investigation. |

In Tempo/Jaeger/Zipkin or other tools, open the attribute/tag span search and enter key `module.identifier` with value `inventory`. **Query syntax varies by backend and version**, so do not assume the same expression works across all tools. Furthermore, a backend might store spans without indexing this attribute; in that case, direct tag search will not work even though the tag appears in trace details.

### 4.2. Do Not Confuse "Carries the Tag" with "Module Created Every Span"

A trace contains HTTP, JDBC, HTTP client, and module entry spans. Not every span is created directly by Spring Modulith. Some observation infrastructure can **propagate module info from a parent observation to child observations**; in Spring Modulith 2.x, support includes `ModuleIdentifierPassingObservationFilter` to propagate the `MODULE_IDENTIFIER` key from parent to child. This preserves module context across related observations.

Therefore:

- A Modulith-created span at a module entry is strong evidence that the module entry point was instrumented.
- A span created by another library may also carry `module.identifier` via propagation within the same context. When inspecting a database span carrying identifier `inventory`, check the span name, parent, and operation type to distinguish a module entry span from work happening **within the module context**.
- Do not assume attributes are copied across every thread or over the network to other services. Micrometer observation propagation and transport trace-context propagation are separate layers.

## 5. Relationship Between Module Identifier, Module Name, and Architecture

### 5.1. Cross-Checking the Same Identifier Across Sources

A useful way to verify architecture is to compare:

| Source | What can be read about `inventory`? | Limitation |
| --- | --- | --- |
| Module graph generated by Documenter | Module existence, APIs/named interfaces, and dependencies found by source analysis. | A structural graph does not prove a runtime request traversed the module. |
| `/actuator/modulith`, when Modulith Actuator is enabled | Runtime modules, `basePackage`, `displayName`, dependencies. | Still structural metadata; the endpoint must be access-controlled. |
| Module entry span | An instrumented call carrying `module.identifier=inventory`, method, and duration. | May go unrecorded due to sampling, missing tracer, or bypassing instrumented entry points. |
| `module.events.published` metric | Event publications aggregated by module and event type. | Counts published events; does not confirm listener completion. |
| Logs with `traceId` | Execution progression and errors in a specific run. | Logs only contain full context if properly formatted and MDC/trace context is active. |

**Structure** shows how modules are allowed to relate according to the model. **Traces** show which interactions actually occurred in a recorded execution. The two sources compare design against runtime operations without replacing each other.

### 5.2. When Changing an Identifier or Refactoring Packages

If the `inventory` module is renamed to `stock`, or the module detection strategy changes, existing dashboards filtering on `module.identifier=inventory` may stop showing new data. This is a breaking change to the **observability contract** even when the application still executes business logic correctly.

Recommended workflow when changing an identifier:

1. Document both old and new identifiers; identify dependent dashboards, alerts, tracing queries, and documentation.
2. Verify the new identifier in the module model and in a real request's span.
3. Update filters/dashboards while retaining the ability to query historical data using the old identifier during the transition if the backend holds older records.
4. Keep display names and identifiers consistent across the application, documentation, and observability.

Never assign random names or per-request IDs to `module.identifier`. It must represent a **stable logical module**, not a user, order, tenant, or single operation.

## 6. Distinguishing Span Identifiers from Event Metric Identifiers

Spring Modulith also uses module-related keys in counters for published domain events:

| Signal | Keys | Meaning |
| --- | --- | --- |
| Module entry span | `module.identifier` | Module currently being invoked through an instrumented entry point. |
| All-events metric `module.events.published` | `module.identifier`, `module.name`, `module.event.type` | Publishing module and event type. |
| Per-event metric | `module.identifier`, `module.name` | Counts specific events tied to the publishing module. |

Consider this flow:

```mermaid
sequenceDiagram
    participant O as orders
    participant E as ApplicationEventPublisher
    participant I as inventory listener
    O->>E: publish OrderPlaced
    Note over O,E: Publication counter: module.identifier=orders
    E--)I: dispatch OrderPlaced
    Note over I: Module entry observation (if instrumented): module.identifier=inventory
```

**Crucial point:** the same journey can produce a counter with `module.identifier=orders` (the module **publishing** the event) and a listener span with `module.identifier=inventory` (the module **receiving/handling** the event). That is not contradictory data; the two signals describe **different roles**.

For example, the publication counter for `orders` increments while a trace shows a slow `inventory` listener span. We can tell the event was published and see that the listener segment was slow; however, we **cannot infer** that every event succeeded or avoided retries from those two signals alone.

### 6.1. Cardinality and Data Protection

`module.identifier` is a good candidate for a **low-cardinality key** when module counts are bounded and values are stable. It works well for grouping data along architectural boundaries.

| Suitable for grouping by module | Unsuitable as a module identifier |
| --- | --- |
| `inventory`, `payments`, `orders` | `orderId=bc92...` |
| Modules recognized by Spring Modulith | `userId=12345` |
| Identifiers managed across refactors | `traceId=7db1...` |

Never place per-user or per-request data into `module.identifier`, and never replace a module identifier with values extracted from payloads. Doing so destroys the tag's meaning, causes cardinality explosions if metrics share the key, and risks leaking sensitive data. Traces must also obey access control, retention, and span-attribute protection policies.

## 7. Async and Context Propagation: How Does the Identifier Travel?

A domain event may be handled via `@Async` or an application-managed executor. Active observation/tracing info normally lives in the context of the running thread. When the listener moves to another thread:

- The listener span may be created as a standalone span, detached from the original HTTP trace.
- Logs may lose `traceId`/`spanId` if MDC/trace context is not propagated.
- `module.identifier` of the **handled module** still identifies the module entry point if instrumentation detects the listener properly, yet that does not guarantee parent/child relationships and child-span attributes are automatically preserved.

Hence, distinguish two responsibilities:

1. **Identifying the module at module entry:** Spring Modulith determines which module owns the listener/bean and creates an observation with the corresponding module metadata.
2. **Propagating trace/observation context across threads/transports:** Micrometer Context Propagation or HTTP/messaging integrations preserve links across asynchronous operations. That capability is not guaranteed merely by having `module.identifier`.

Where supported by Spring Framework, one option is attaching `ContextPropagatingTaskDecorator` to the executor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class AsyncConfiguration {

    @Bean
    ThreadPoolTaskExecutor moduleEventExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setThreadNamePrefix("module-events-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
```

This example demonstrates **attaching a decorator to a specific executor**. If the listener runs on another executor (due to `@Async`, an event multicaster, or custom config), propagation must be attached to the **actual executor** running the listener. Declaring an executor bean does not guarantee listeners automatically use it; you still need to wire it into your async/event multicaster configuration. For brokers or services outside the JVM, inject/extract trace headers according to the protocol and libraries in use.

In the tracing UI, directly verify whether spans before and after async boundaries share the same trace or expected link; never claim that a trace missing a listener span proves the listener did not run.

## 8. Hands-On Workflow: Verifying `module.identifier` End-to-End

### 8.1. Preparing the Environment

Assume a Spring Boot application with `orders` and `inventory` module packages as in the example, the `spring-modulith-observability-core` or Insight starter dependency, and Micrometer Tracing infrastructure.

For a demo, you need a tracer/exporter and backend matching your Spring Boot line (such as OpenTelemetry + OTLP Collector). To ensure all traces are captured while learning, you can raise sampling in your dev environment:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0  # Use only for low-traffic lab exercises.
```

In production, pick appropriate sampling and endpoint security; never record 100% of real traffic traces by default. If adding `/actuator/modulith` to inspect the graph, configure Modulith Actuator/Insight and expose the endpoint only to authorized users.

### 8.2. Observation Steps

1. **Check the module model:** verify `inventory` is an application module with identifier `inventory`, and that `InventoryService` is part of the API visible to Spring Modulith.
2. **Execute a real call:** invoke the order-creation API so `OrderService` actually runs `inventory.reserve(orderId)` through a Spring-managed bean.
3. **Locate the trace:** in the tracing backend, filter by request/trace ID and open the span associated with the `reserve` method.
4. **Inspect attributes:** check `module.identifier=inventory`, `module.name`, `module.invocation-type`, and `module.method` on the module entry span.
5. **Cross-check:** open the module graph (documentation or `/actuator/modulith` when enabled) and compare the identifier in the trace against the target module in the diagram.
6. **Vary the flow:** call a different method in the same module and observe: the identifier generally stays the same while method and span ID change. Distinguish module-level constants from per-execution fields.
7. **Test async if applicable:** publish an event and inspect the listener span and trace relationship before and after configuring context propagation.
8. **Record evidence:** save the module name, method, timestamp, trace ID (internally), deployed version, and screenshots/attributes needed for team reproducibility.

### 8.3. Result Recording Template

| Check | Expected result | Sample record |
| --- | --- | --- |
| Module model | Module identifier present. | `inventory` |
| Execution path | Calls the module's API bean. | `orders → inventory` |
| Module entry span | Carries `module.identifier`. | `inventory` |
| Module name | Matches display name in graph. | `Inventory Management` |
| Invocation type | Matches actual flow. | `bean` |
| Trace correlation | Span can be found inside the expected journey. | Shared trace ID in synchronous flow |

Do not try to "prove" an entire module behaves correctly from a single span. A trace is an **observational sample** of one specific flow. Assessing overall behavior requires metrics, logs, and business tests as well.

## 9. When `module.identifier` Is Missing or Incorrect

| Symptom | Possible causes | How to investigate |
| --- | --- | --- |
| No traces appear after a request | Missing tracer/exporter, backend unreachable, sampling dropped the trace. | Check dependencies, collector endpoint, exporter logs, sampling, and network. |
| Trace has HTTP span but no module entry span | Core not enabled, or method is not on a module API Spring component; call bypassed interceptor. | Check runtime dependencies, module model, beans, API packages, and actual call path. |
| Module entry span has an unexpected `module.identifier` | `@ApplicationModule(id=...)` configured, nested module, or different detection strategy. | Cross-check identifier in model/graph; do not guess from package names. |
| A JDBC span carries `module.identifier=inventory` | Attribute propagated through observation context from module entry. | Check span name, parent, and operation type to distinguish child span from module entry. |
| Listener span is not in the same trace as the publisher | Thread/transport changed without context propagation; missing sampling or instrumentation. | Check executor, decorator, trace headers, and backend sampling. |
| Span lacks `module.identifier` in part of the flow | That segment is outside module entry instrumentation or context propagation does not apply. | Check observation scope, Spring bean interception, and where context was lost. |
| Dashboard filtering on old identifier shows no new data | Identifier changed after refactoring. | Check deployed version, module config, and update queries/dashboards. |
| `module.identifier` tag is present yet event processing still failed | Tag only identifies module scope, not business success. | Read exceptions/logs, listener outcome metrics, retries, or event publication registry if enabled. |

Note for applications using AOP/proxies: self-invocation or calls bypassing the proxy can prevent an interceptor from recording a method. Meanwhile, entry points inside `internal` packages or non-API classes may fall outside Modulith's instrumentation scope. Whenever a span is missing, inspect **module structure + invocation path + tracing pipeline** carefully before jumping to conclusions about business flow.

## 10. Limitations to Keep in Mind

- **`module.identifier` is a module attribute**, not a request, user, or order identifier; it groups spans by architectural boundary.
- **Not every span is a module entry span.** A child span tagged via an observation filter can still be an ordinary JDBC/HTTP span.
- **Not every method automatically produces a span.** Spring Modulith instruments appropriate entry points; it does not promise traces for all internal code.
- **Traces are not the complete execution history.** Sampling, exporters, context propagation, and retention decide what data actually surfaces.
- **Identifiers can change when module structure/metadata changes.** Manage them alongside dashboards, queries, and reference docs.
- **Observability does not replace architectural and business verification.** Combine `ApplicationModules.verify()`, module documentation, tests, event metrics, and logging with tracing.
- **Observability data requires proper access control.** Module names, packages, methods, and business relationships are internal metadata requiring controlled access and sharing.

## 11. Summary

In Spring Modulith, `module.identifier` on a **module entry span** identifies the **logical identifier of the observed application module**. It serves as a practical bridge between the **module model/module graph** and **traces reflecting runtime interactions**. Combined with `module.name`, `module.method`, `module.invocation-type`, `traceId`, and metrics/logs, development teams can answer both "which modules exist in the design?" and "which modules were invoked during a specific operational flow?".

Using this information accurately requires boundary instrumentation, an appropriate tracer/exporter, clear understanding of propagation scope, and never mistaking span attributes for proof of business completion. Together, these form the basis for verifying modular architecture in a running Spring Boot system.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans, tag list (`module.identifier`, `module.invocation-type`, `module.method`, `module.name`), and event metrics.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module model, API boundaries, named interfaces, and module configuration.
- [Spring Modulith — `ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html): `id` and `displayName` annotation attributes.
- [Spring Modulith — `ModulithObservations.LowKeys` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html): low-cardinality metadata of module observations.
- [Spring Modulith — Observability support API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/package-summary.html): `ModuleIdentifierPassingObservationFilter` and bean post-processor for module entries.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, sampling, exporters, trace context.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, key-values, and context propagation.

> **Version note:** Classes, starters, and properties vary across Spring Modulith/Spring Boot release lines; the tags covered here follow Spring Modulith 2.x documentation. Code examples and diagrams are for learning purposes and do not represent a specific production deployment. Always verify against your project's dependency management and real traces when implementing.
