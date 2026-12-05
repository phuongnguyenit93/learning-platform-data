# Application Modules and Observability Boundaries

In the **Observability Model** chapter, we explore how to view a Spring Boot application through **application modules with clear business responsibilities** rather than only through controllers, services, repositories, or JVM processes. Spring Modulith helps describe and verify module structure while also providing Actuator data, metrics, and traces to observe interactions among those modules at runtime.

A system can comply with its structural diagram yet still exhibit operational issues: a call between two modules may be slow, an event may be published repeatedly, or asynchronous processing may break the trace chain. A module-based observability model helps connect those signals to business boundaries.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what an application module is, what constitutes its public API, and what belongs to its internal implementation.
2. Distinguish between **declared/detected architectural boundaries** and **boundaries actually observed at runtime**.
3. Read the module graph and module structure data from Spring Modulith Actuator.
4. Interpret module entry spans, event metrics, and trace context propagating across synchronous calls or asynchronous listeners.
5. Combine architectural verification, traces, and metrics to analyze a concrete scenario.

## 1. Application Modules as Business Observability Units

An **application module** is a logical functional unit within the same Spring Boot application, such as `order`, `payment`, or `inventory`. In the Spring Modulith model, each module has three facets:

| Component | Meaning | Example |
| --- | --- | --- |
| **Provided interface** | The API that the module exposes for other modules to use: exposed Spring beans, public data types, and published application events | `PaymentOperations`, `OrderPlaced` |
| **Internal implementation** | Implementation classes and details intended for internal use within the module only | `payment.internal.PaymentRepositoryAdapter` |
| **Required interface** | APIs of other modules that this module depends on, including bean invocations and listened events | `order` calls `PaymentOperations`; `inventory` listens to `OrderPlaced` |

**Module boundaries do not mean process boundaries.** All three modules can still run inside one JVM, one Spring `ApplicationContext`, and share a single database. What Spring Modulith manages is the relationship between *logical* parts of the program; service-to-service HTTP calls are not a prerequisite for forming modules.

Under the default simple detection strategy, each top-level package directly beneath the root package containing the `@SpringBootApplication` class is an application module. Subpackages such as `order.internal` are generally treated as internal and not part of the default API.

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderFacade.java             # API of the order module
│   ├── OrderPlaced.java             # Event published by order
│   └── internal
│       └── OrderRepositoryAdapter.java
├── payment
│   ├── PaymentOperations.java       # API of the payment module
│   └── internal
│       └── PaymentGatewayAdapter.java
└── inventory
    ├── InventoryManagement.java     # Listener receiving OrderPlaced
    └── internal
        └── StockRepositoryAdapter.java
```

In this example, `order` is allowed to call the public API of `payment`. `inventory` depends on the `OrderPlaced` event published by `order`. If `order` directly imports `payment.internal.PaymentGatewayAdapter`, that violates module boundaries, even though Java can still compile when the internal class is declared `public`.

> **Design rule:** To observe meaningful interactions, you must first have meaningful boundaries. A module should correspond to a relatively independent business capability; splitting modules merely into `controller`, `service`, and `repository` provides little insight into business flows.

### Public API and Named Interfaces

When a module package contains multiple subpackages, types inside subpackages are typically internal. If you need to expose a group of APIs under a subpackage, Spring Modulith lets you declare a **named interface**. For example, when moving `OrderPlaced` into `order.events`:

```java
// com/acme/shop/order/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

Other modules can reference this event API by the name `order::events` when configuring allowed dependencies. This exposes *only the needed portion*, rather than treating the entire subpackage as API. Interface naming and dependency restrictions are architectural decisions, not metric-generation configuration.

## 2. Three Layers of the Observability Model

It helps to separate three distinct questions:

| Layer | Question to answer | Tools / signals | Limitations |
| --- | --- | --- | --- |
| **Static structure** | Which modules exist, which depends on which, and are there boundary violations? | `ApplicationModules`, `verify()`, module graph, module documentation | Only describes relationships inferred from source code/bytecode; does not reveal load or latency |
| **Runtime model** | Which modules and APIs are actually invoked in a given business flow? | Modulith instrumentation, Micrometer Observation, trace/span | Only sees execution paths that actually ran and were recorded; depends on instrumentation and sampling |
| **Operational signals** | How many events is the system publishing, and where are errors or slowdowns occurring? | Metrics, logs, traces, event registry if configured | Each signal answers only part of the picture; an event counter does not prove the listener succeeded |

Architectural diagrams and execution traces are related, but **they cannot replace each other**. An edge `order → payment` on the graph represents a static dependency; a span calling `PaymentOperations.charge()` indicates that the API was invoked in a specific run. Conversely, not seeing a span does not prove there is no dependency.

### Business Flow Example

Suppose the order-placement API does two things: it calls `payment` to charge the payment, and then publishes `OrderPlaced` so `inventory` updates stock.

```mermaid
flowchart LR
    Client[HTTP client] --> Order[order: OrderFacade]
    Order -->|Synchronous API call| Payment[payment: PaymentOperations]
    Order -->|Publishes OrderPlaced| Event[(Application event)]
    Event -.->|Asynchronous listener| Inventory[inventory: InventoryManagement]
```

Read the diagram according to **two relationship types**:

- `order` **calls** the API of `payment`. In the module graph, this is a dependency originating from `order` to `payment`, typically classified as `USES_COMPONENT`.
- `inventory` **listens** to an event belonging to `order`'s API. In terms of static dependencies, `inventory` references the `OrderPlaced` type from `order`; the Actuator model can represent this as `EVENT_LISTENER`. The event arrow on the diagram represents *runtime data flow*, not the dependency direction in code.

This distinction in arrow direction is especially important when analyzing a module graph: **who owns the event** and **who depends on the event type** are two different roles.

## 3. Verifying Boundaries Before Runtime Observation

Spring Modulith provides `ApplicationModules` to build the module model from the application. You can verify it in an architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void dependenciesRespectModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks architectural rules supported by Spring Modulith, such as accessing internal types of another module, disallowed dependencies, or dependency cycles within the configured scope. This check catches issues **before deployment**; metrics and traces cannot replace it.

To inspect the detected module list yourself:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

When you need to publish architectural documentation, Spring Modulith also supports generating module graphs/documentation from the module model. The generated documentation reflects **the architecture inferred from code at generation time**, so it must be updated when packages, APIs, or dependencies change. Documentation can help compare the intended architecture against Actuator output at runtime.

## 4. Exposing the Module Graph with Spring Boot Actuator

**Spring Modulith Actuator** provides the `/actuator/modulith` endpoint describing modules and their dependency relationships. This endpoint is useful for operational tooling, dashboards, or quickly inspecting the model currently in use by the application.

In Spring Modulith, the `spring-modulith-starter-insight` dependency is a convenient way to enable both the modulith actuator and observability. For a **Spring Boot 4.x** project compatible with Spring Modulith **2.2.x**, the following Gradle (Groovy DSL) example uses a BOM to manage Spring Modulith versions:

```groovy
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    // Modulith Actuator + observability for inter-module calls.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // OTLP trace exporter for Spring Boot 4.x.
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'

    // Only needed if you want the /actuator/prometheus endpoint.
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

**Version note:** This is an illustrative configuration for the Spring Boot 4.x / Spring Modulith 2.2.x line. If your project uses Spring Boot 3.x, choose a compatible Modulith release line and configure Micrometer Tracing/exporters according to that exact Spring Boot version's documentation; starter names or tracer properties may differ.

To access the endpoint locally:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,prometheus"
  tracing:
    sampling:
      probability: 1.0  # For testing; production typically uses lower sampling.
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: "http://localhost:4318/v1/traces"
```

The OTLP endpoint above only works when a collector or trace backend is listening at that address. The Modulith starter creates observations, while the tracer/exporter and backend determine whether traces are sent and displayed. To view `/actuator/prometheus`, you also need a Prometheus meter registry.

Check the structure endpoint:

```bash
curl -s http://localhost:8080/actuator/modulith
```

**Abbreviated, illustrative** JSON example:

```json
{
  "order": {
    "displayName": "Order",
    "basePackage": "com.acme.shop.order",
    "dependencies": [
      { "target": "payment", "types": ["USES_COMPONENT"] }
    ]
  },
  "payment": {
    "displayName": "Payment",
    "basePackage": "com.acme.shop.payment",
    "dependencies": []
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.acme.shop.inventory",
    "dependencies": [
      { "target": "order", "types": ["EVENT_LISTENER"] }
    ]
  }
}
```

Key fields:

| Field | How to interpret |
| --- | --- |
| Top-level key, e.g., `order` | Technical identifier of the module |
| `displayName` | Human-readable display name |
| `basePackage` | Base package used to detect the module |
| `dependencies[].target` | Module that the current module depends on |
| `dependencies[].types[]` | Dependency types, such as `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER` |
| `parent`, `nested` (if present) | Nested module relationships, depending on the model |

If `/actuator/modulith` is missing, check the `starter-insight`/`spring-modulith-actuator` dependency, endpoint exposure in `management.endpoints.web.exposure.include`, the management port, and authentication rules. In production environments, restrict access because the endpoint can expose internal application structure.

## 5. From Module API to Trace Spans

With Modulith observability and Micrometer Tracing enabled, Spring Modulith can instrument calls to **Spring components that belong to an application module's API**. Module entry observations are converted into spans when an appropriate tracer is present. Information typically included on a module entry span includes:

| Span attribute | Purpose |
| --- | --- |
| `module.identifier` | Module identifier in the architecture model |
| `module.name` | Display name of the module |
| `module.invocation-type` | How the module was entered, such as via a Spring bean or event listener |
| `module.method` | Method at the module entry point |

Note: **not every Java method automatically gets a module span**. Internal calls, calls bypassing Spring proxies, uninstrumented execution paths, or sampled-out traces may not appear. Tracing records observed operations, not an exhaustive catalog of all dependencies.

### Example Code for Calls and Events

The minimal example below shows only the essential components; payment gateway integration and database persistence are omitted.

```java
// com.acme.shop.order.OrderPlaced
package com.acme.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

```java
// com.acme.shop.order.OrderFacade
package com.acme.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.acme.shop.payment.PaymentOperations;

@Service
public class OrderFacade {

    private final PaymentOperations payment;
    private final ApplicationEventPublisher events;

    public OrderFacade(PaymentOperations payment, ApplicationEventPublisher events) {
        this.payment = payment;
        this.events = events;
    }

    @Transactional
    public void place(UUID orderId) {
        payment.charge(orderId);              // Goes through payment module API.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

```java
// com.acme.shop.payment.PaymentOperations
package com.acme.shop.payment;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class PaymentOperations {
    public void charge(UUID orderId) {
        // Calls payment gateway via internal adapter.
    }
}
```

```java
// com.acme.shop.inventory.InventoryManagement
package com.acme.shop.inventory;

import com.acme.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryManagement {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Updates stock in a separate transaction.
        // In practice, guard against duplicate processing by event/order ID.
    }
}
```

`@ApplicationModuleListener` is a convenience annotation combining a transactional listener, asynchronous execution, and a separate transaction. For asynchronous execution, make sure the appropriate async mechanism is enabled/configured (e.g., `@EnableAsync`) and consider the **Event Publication Registry** to persist event delivery state and support recovery when the application or listener fails. An event being published **does not mean** the listener completed successfully.

When sending an order request, the trace *might* show a progression like this:

```text
HTTP POST /orders
└── order / OrderFacade.place            [module entry]
    └── payment / PaymentOperations.charge [module entry]

Async event processing (may share the trace, start another trace, or correlate via ID only)
└── inventory / InventoryManagement.on    [event listener entry]
```

If a request takes 800 ms, the trace shows how much belongs to HTTP, how much to `order`, and how much to the `payment` call. If the listener runs after the original transaction completes, inventory processing time should not automatically be added to the user-facing response latency. Distinguish between **request latency** and **business flow completion latency**.

## 6. Event Metrics: What Is Observed and What Is Not?

Spring Modulith publishes metrics for domain events emitted within the application. In the Spring Modulith 2.x model, two key counter groups are:

| Metric | Meaning | How to use |
| --- | --- | --- |
| `module.events.published` | Aggregated count of published domain events | Compare event load by module/event type |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Per-event-type counter within each module | Track `OrderPlaced` or another business event individually |

Low-cardinality tags on the aggregated counter include `module.event.type`, `module.identifier`, and `module.name`. Per-event-type counters carry module tags and can be customized to add suitable business tags.

**How to read them properly:**

- If `OrderPlaced` increases unusually fast, the `order` module may be publishing more events than expected; compare against request volume and business rules.
- If the `OrderPlaced` metric increases while `inventory` is not updating, you **cannot conclude** from the publish counter alone that the event never reached the listener. You must inspect listener errors, Event Publication Registry state (if used), logs, and traces.
- Do not put `orderId`, `userId`, request IDs, or near-unique values into **metric tags**, as they cause very high cardinality. Such data should be handled carefully in logs/traces or business correlation metadata in accordance with security policies.
- Do not interpret the counter as the number of *pending* or *successfully processed* events. To measure backlogs, retry counts, or processing durations, add signals from the processing mechanism/registry or appropriate instrumentation.

Metric backends may transform metric display names, such as Prometheus normalizing dots into underscores. When querying, match the name published in Micrometer against the exported name in your backend.

## 7. Context Propagation Across Asynchronous Boundaries

In synchronous calls on the same thread, trace context usually flows along the execution stack. However, when switching to `@Async`, an executor, or a reactive pipeline, work may run on a different thread; the `ThreadLocal` holding the current observation does not automatically transfer in all scenarios.

```mermaid
sequenceDiagram
    participant O as order (thread A)
    participant P as payment (thread A)
    participant I as inventory (thread B)
    O->>P: charge(orderId)
    P-->>O: success
    O-->>I: publish OrderPlaced
    Note over O,I: Original transaction commits, listener runs async
    I->>I: on(event)
    Note over I: Linking traces requires propagating/restoring context
```

In Spring Boot 4.x, if you use the Boot auto-configured `AsyncTaskExecutor`, you can enable:

```yaml
spring:
  task:
    execution:
      propagate-context: true
```

If the application **configures its own executor**, attach `ContextPropagatingTaskDecorator` to the executor that actually runs the tasks:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class AsyncObservationConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

This decorator bean only takes effect if the executor uses it; do not assume every custom executor picks up the bean automatically. For Reactor, the corresponding configuration is `spring.reactor.context-propagation=auto` if the project uses reactive programming and the Spring Boot version supports it.

Distinguish between two cases:

1. **Immediate thread handoff during processing:** Context propagation can preserve the parent–child relationship between spans or carry the linking metadata needed when the task executes.
2. **Persistent events reprocessed after restart/retry:** The original thread context no longer exists; you may need a correlation ID in the event or persisted metadata to link separate traces. Do not expect every retry to carry the same trace ID.

Business identifiers such as `orderId` help reconcile across transactions and retries, but consider data sensitivity and avoid putting personal IDs into metric tags or public trace backends indiscriminately.

## 8. Reading and Verifying Observability Boundaries in Practice

A step-by-step workflow for the order application:

| Step | Action | Expected result |
| --- | --- | --- |
| 1 | Run `ApplicationModules.of(ShopApplication.class).verify()` | Early detection of internal package access or disallowed dependencies |
| 2 | Open `GET /actuator/modulith` | Shows `order`, `payment`, `inventory`, and dependencies matching the code |
| 3 | Send a test order request | Request passes through `OrderFacade` then `PaymentOperations` |
| 4 | Search traces by time/request and inspect `module.*` tags | Shows module entry spans if the call path is instrumented and the trace is sampled |
| 5 | Inspect `module.events.published` alongside listener logs/registry | Separates event publication activity from event processing status |
| 6 | Introduce slowness or failure in the listener in a test environment | Observe the difference between HTTP latency, async progress, and event processing state |

### Common Diagnostic Scenarios

**Scenario A – Graph shows a dependency, trace has no span.** Check whether that code branch actually executed; whether the component truly belongs to the module's API; whether the call went through a Spring proxy; and whether instrumentation, tracing exporter, and sampling are active. You cannot conclude the graph is wrong simply because a span is missing.

**Scenario B – Trace splits into two parts after an event.** If the listener runs on another executor, check context propagation. If the listener retries after the source transaction or JVM has ended, track a correlation ID across processing runs rather than forcing all work into a single trace.

**Scenario C – Event counter increases, business state does not change.** Check listener errors/transactions, idempotency, the Event Publication Registry, and retry policies. A publish counter is not a success counter.

**Scenario D – `/actuator/modulith` does not match design documentation.** Check recent package and API changes, whether module detection configuration lives in production sources or only in tests, and which application version is deployed. Static module graphs become stale if not regenerated.

### Module-Level Observability Quality Checklist

- Each module has clear API boundaries, and internal components are not accessed arbitrarily.
- Dependency rules are verified by architecture tests.
- Actuator exposes only necessary endpoints and protects them appropriately.
- Spans identify the module, method, and invocation type.
- Metrics use low-cardinality tags; event metrics are not misinterpreted as listener status.
- Async processing has context propagation or correlation IDs suited to the job's lifecycle.
- Logs, metrics, traces, and event states are used together rather than drawing conclusions from a single signal.

## 9. Self-Check Exercise

Suppose `inventory` wants to call `order.internal.OrderRepositoryAdapter` directly to read order data, and each new order increments the `OrderPlaced` metric by one. Answer the following:

1. Does calling the internal repository respect module boundaries? Propose an appropriate public API or event instead.
2. Which dependency direction does the module graph show if `inventory` listens to `order`'s `OrderPlaced` event?
3. If an HTTP request trace includes `order` and `payment` but not `inventory`, which three hypotheses should you check first?
4. Does an `OrderPlaced` metric increase of 100 prove that `inventory` successfully processed 100 times? What additional signals are needed?

**Reference answers:** (1) Internal implementations must not be accessed; use a public API or an event model; (2) a static dependency from `inventory` to `order` of type event listener; (3) the async flow has not run or lacks context propagation, trace sampling/exporter settings, or instrumentation; (4) no—you need listener/registry status, logs, and optionally dedicated processing metrics.

## Summary

An application module is a **business organization unit and API boundary** inside a Spring Boot application. Spring Modulith builds, verifies, and documents the module graph; Actuator exposes that structure at runtime; Micrometer Observability adds traces and event metrics to reveal actual interactions. Together, they answer both **"how is the system allowed to depend on itself?"** and **"how does a business flow traverse the modules?"**. To draw reliable conclusions, distinguish static dependencies, event publication, listener processing outcomes, and trace correlation across asynchronous work.

## References

- [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, API/internal packages, named interfaces, and dependencies.
- [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `/actuator/modulith`, span metadata, and event metrics.
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and the Event Publication Registry.
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and context propagation.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracers, exporters, sampling, and trace propagation.
