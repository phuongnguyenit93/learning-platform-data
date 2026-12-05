# Spans Created for Bean Invocations in Spring Modulith

## 1. Why Does a Spring Bean Invocation Have a Span?

When building a Spring Boot application with **Spring Modulith**, application modules such as `ordering`, `inventory`, and `payment` have their own API boundaries. The module graph documentation shows the dependencies discovered from source code, but it does not tell you which steps a specific order request actually executed, which step was slow, or which threw an error.

A **module entry span** is a tracing signal that lets you observe an entry into a component belonging to an application module's API. Within the scope of this lesson, we focus on **spans generated when a Spring bean method is intercepted**. This is the invocation type recorded with the value `bean` in the `module.invocation-type` attribute, distinguishing it from event listener invocations.

A relatable example:

1. An HTTP request invokes the order-placement feature of the `ordering` module.
2. `OrderService` calls `InventoryManagement.reserve(...)`, a Spring bean in the API of `inventory`.
3. When Spring Modulith observability and tracing are appropriately configured, the call passing through the interceptor at the `inventory` module API can create a **module entry span**.
4. The span carries module and method metadata along with start/end timestamps; the tracing backend can place the span into the same trace as the HTTP request.

> **Key point:** Spring Modulith does not turn **every method call** into a span. Default instrumentation targets **Spring components exposed via the application module API**. A span is only observable in the backend if the tracing/exporter infrastructure, sampling, and context all work properly.

## 2. Properly Understanding Observation, Bean Invocation, Span, and Trace

| Concept | Role | In the ordering example |
| --- | --- | --- |
| **Bean invocation** | An actual call to a Spring bean method; if it matches the pointcut, an interceptor captures it | `inventoryManagement.reserve("SKU-42", 2)` |
| **Observation** | Observation lifecycle in Micrometer, dispatching start/stop/error events to handlers | The observation wrapping the `reserve` call |
| **Module entry span** | A tracing record of a single instrumented execution; contains span ID, trace ID, duration, and module attributes | Span for a specific `inventory.reserve` invocation |
| **Trace** | A collection of spans linked by trace context; can depict a request's journey | HTTP → ordering → inventory → database (if all are instrumented) |
| **Meter** | An aggregated measurement across many operations, such as Counter/Timer | Latency distribution or error count of the operation if the corresponding meter handler is configured |

A bean method can be called thousands of times. If all thousand calls are instrumented and selected for trace export, they produce **separate spans**, whereas a Timer metric (if present) typically aggregates data across many calls. One span does not equate to one module, one bean instance, or one line of code.

## 3. How Does Spring Modulith Decide Which Beans to Intercept?

According to Spring Modulith's **Observing Application Modules** documentation, when observability is enabled:

- The framework uses the `ApplicationModules` model to identify application modules and their APIs.
- **Spring components belonging to a module API** are decorated with an appropriate aspect/interceptor.
- When a method is captured by the interceptor, the framework records **entering/exiting the module**, using Micrometer Observation and the tracing infrastructure to create a module entry span when configured.
- The span carries metadata identifying the module, method, and invocation type.

Conditions and implications to understand:

| Case | Should you expect a module entry span by default? | Reason |
| --- | --- | --- |
| Spring-managed bean, class in the module's exposed API, method called through proxy/interceptor | **Possible**, when observability/tracing is active | This is the instrumentation point targeted by the framework |
| Class inside an internal module package, not exposed as a module API | **Not by default** | Not every internal component is an observable module entry point |
| Object manually created via `new InventoryManagement()` | **No** for standard bean interceptors | That object does not go through Spring's management/proxy mechanism |
| Method call within the same object via `this.someMethod()` | **Not guaranteed** to create a separate span | Self-invocation typically bypasses Spring AOP proxies |
| Database query inside the bean method | **Only with dedicated instrumentation** | Spring Modulith module entry spans do not automatically create spans for every JDBC/JPA statement |
| Event listener method | **Possible**, with a different `module.invocation-type` | This is a separate instrumentation path covered in the event listener section |

Do not assume that *every cross-module bean call will definitely be visible*. Results depend on the API entry point, Spring Modulith version, proxy/AOP behavior, observability configuration, tracing, and sampling. When certainty is needed, inspect a real trace and cross-check it against the application's module model.

### 3.1. What Does "Module API" Mean?

In the default layout, types placed directly in an application module's **base package** form the exposed API; sub-packages are typically internal unless configuration exposes more, for example via a **named interface**.

Example:

```text
com.example.shop
├── ShopApplication.java
├── ordering/
│   ├── OrderService.java           # ordering module API
│   └── internal/
│       └── OrderRepository.java    # internal
└── inventory/
    ├── InventoryManagement.java    # inventory module API
    └── internal/
        └── StockRepository.java    # internal
```

Directories in the diagram merely illustrate Java packages; Spring Modulith analyzes **packages/types and module declarations**, not just filesystem folder names.

Exposing a type in the API **does not automatically guarantee** it is a Spring bean. Conversely, a `@Service` class in an internal package is still a Spring bean, yet does not necessarily create a module entry span under Spring Modulith's default mechanism.

## 4. Practical Example: `ordering` Calls `inventory` via a Spring Bean

Assume `ShopApplication` has `@SpringBootApplication` in `com.example.shop`, so the default modules are direct sub-packages `ordering` and `inventory`. You can use the following minimal classes to observe the call direction.

### 4.1. API Bean of the `inventory` Module

```java
// File: com/example/shop/inventory/InventoryManagement.java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryManagement {

    public boolean reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        // Learning example: in a real system, this would check and update stock.
        return true;
    }
}
```

The class is placed directly in the `inventory` base package to act as a module API; `@Service` lets Spring manage the instance. This lesson does not implement real inventory persistence, so `reserve` simply simulates work and an error branch.

### 4.2. Bean of the `ordering` Module Using the `inventory` API

```java
// File: com/example/shop/ordering/OrderService.java
package com.example.shop.ordering;

import com.example.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryManagement inventory;

    public OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    public void place(String sku, int quantity) {
        boolean reserved = inventory.reserve(sku, quantity);
        if (!reserved) {
            throw new IllegalStateException("Cannot reserve stock");
        }
        // Continue order processing...
    }
}
```

The key point is that `OrderService` is created by Spring via constructor injection and calls `inventory.reserve(...)` on a **Spring bean**. If `ordering` and `inventory` are recognized as two application modules, the call represents a clear module relationship.

### 4.3. HTTP Entry Point Triggering the Flow

```java
// File: com/example/shop/ordering/OrderController.java
package com.example.shop.ordering;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<Void> place(@RequestParam String sku,
                                      @RequestParam int quantity) {
        service.place(sku, quantity);
        return ResponseEntity.accepted().build();
    }
}
```

Send a test request:

```bash
curl -i -X POST "http://localhost:8080/orders?sku=SKU-42&quantity=2"
```

If `quantity=-1`, `InventoryManagement.reserve` throws an exception. This scenario helps check how the system records errors in traces/logs, though **how error status/events are represented depends on the tracer and instrumentation**; do not assume all backends display the same format.

## 5. How Does the Span Creation Flow Work?

In a complete setup, the typical flow is:

```mermaid
sequenceDiagram
    participant Client
    participant HTTP as Spring MVC
    participant Order as OrderService (ordering)
    participant Proxy as Interceptor (inventory API)
    participant Inv as InventoryManagement
    participant Obs as Micrometer / Tracer

    Client->>HTTP: POST /orders
    HTTP->>Order: place(sku, quantity)
    Order->>Proxy: reserve(sku, quantity)
    Proxy->>Obs: Start observation/span
    Proxy->>Inv: reserve(sku, quantity)
    Inv-->>Proxy: Result or exception
    Proxy->>Obs: Record error (if any), finish
    Proxy-->>Order: Return result / rethrow error
    Order-->>HTTP: Finish processing
    HTTP-->>Client: HTTP response
```

The diagram illustrates the interceptor concept, not the exact internal method call order of every Spring Modulith version. What matters is that the observation/span wraps **the execution interval across the intercepted point**.

Assuming both HTTP tracing and module instrumentation are present, the backend might display a tree like this:

```text
Trace: 4bf92f3577b34da6a3ce929d0e0e4736          (illustrative)
└── HTTP POST /orders                               (server span)
    └── ordering: OrderController.place(...)        (module entry, if instrumented)
        └── ordering: OrderService.place(...)       (module entry, if instrumented)
            └── inventory: InventoryManagement.reserve(...)
                                                    (module entry, bean)
```

**Do not treat the number of spans or span names in the diagram as fixed.** The framework may reduce nested spans, select different entry points, or tracing middleware may not create spans for controllers/services within the same module. Verify the `inventory` entry-point span and the actual attributes recorded by the backend.

A more accurate way to understand parent–child relationships:

- If there is an **active trace context**, the module entry span normally links to the current span/context when the tracing handler runs.
- If there is no parent span while the tracer is active, a new **root span** may appear.
- If only module observability is present **without a tracing bridge or exporter**, you cannot expect to see module spans in Zipkin/Jaeger/Tempo.
- If sampling drops the trace, failing to find the span in the backend **does not prove** the call did not happen.

## 6. Reading a Module Entry Span's Information

Spring Modulith publishes the following tag keys for module entry spans:

| Attribute/tag | Content | Usage |
| --- | --- | --- |
| `module.identifier` | Application module identifier, e.g., `inventory` | Filter or group spans by technical module |
| `module.name` | Module display name, e.g., `Inventory` | Helps readers identify the module |
| `module.invocation-type` | Invocation type: `bean` or `event listener` | Distinguishes standard bean calls from listener invocations |
| `module.method` | Method executed in the module | Pinpoints the invoked API operation |

With the example above, part of the metadata displayed in a trace viewer might look like:

```text
operation:         inventory > InventoryManagement.reserve(...)
traceId:           4bf92f3577b34da6a3ce929d0e0e4736
spanId:            00f067aa0ba902b7
parentSpanId:      7d3a2f29e0c9f111
duration:          18ms
attributes:
  module.identifier:      inventory
  module.name:            Inventory
  module.invocation-type: bean
  module.method:          reserve
```

All values here are **illustrative**, not a guarantee about span name formatting, `module.method` signatures, or duration. Fields such as `traceId`, `spanId`, and `parentSpanId` belong to the tracing system and may be represented differently depending on the backend.

Common points of confusion:

1. `module.invocation-type=bean` refers to the **instrumented entry-point type**, not a remote procedure call or whether a Spring bean is singleton/prototype.
2. `module.identifier` is the technical module identifier, not the bean name.
3. `module.method` identifies the intercepted method, not a promise that every method invoked inside it has its own span.
4. `duration` measures the span's time window; if an asynchronous operation continues after the method returns, the span duration **does not necessarily** reflect all downstream work. Verify the semantics of the version/instrumentation in use.
5. If extra database/HTTP child spans appear, they come from their respective instrumentation; not every child span is created directly by Spring Modulith.

## 7. Minimal Configuration to Observe Spans

### 7.1. Enabling Module Observability

For current Spring Modulith versions, a project can choose:

- `spring-modulith-observability-core` if you only want module observability integration.
- `spring-modulith-starter-insight` if you want to bundle module observability with the Module Actuator and Spring Boot Actuator.

Example **Gradle Kotlin DSL** with an appropriate Spring Modulith dependency management/BOM:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
```

Or Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
```

The snippets above assume versions are managed by the project's BOM/dependency management. **Do not declare both the starter and observability core simultaneously thinking you need to enable spans twice**; the starter already includes the corresponding integration.

If the application uses custom module detection, that configuration must reside in the **runtime source/classpath** so the observability infrastructure detects module APIs accurately. Test-only configuration does not automatically apply to the production application.

### 7.2. Having Instrumentation Does Not Mean Traces Are Exported

To see module entry spans in an external tracing system, combine:

1. Spring Modulith observability creating observation points for API beans.
2. A compatible **Micrometer Tracing bridge** (e.g., OpenTelemetry or Brave integration).
3. An **exporter/transport** sending spans to the backend (e.g., OTLP/Zipkin depending on the stack).
4. A **tracing backend** to store and view traces.
5. **Sampling and context propagation** working per operational requirements.

Depending on the Spring Boot version, exporter dependencies and property names may differ. Follow the tracing guide for your **exact Spring Boot branch**; do not rely on a single set of property names across all branches.

Example of a common sampling configuration in Spring Boot versions supporting this property:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

A value of `1.0` helps observe every request in a **learning environment**, whereas production requires weighing traffic volume, security, and cost. Setting sampling to `1.0` **does not fix** a missing tracer/exporter or missing instrumentation point.

### 7.3. What Does Actuator Provide?

If using Insight with appropriate exposure enabled:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, modulith, metrics
```

Try:

```bash
curl -sS http://localhost:8080/actuator/modulith
curl -sS http://localhost:8080/actuator/metrics
```

- `/actuator/modulith` returns the **discovered module graph and dependencies**; use it to verify `ordering → inventory` and module names.
- `/actuator/metrics` lists **meters** currently in the Micrometer registry; it is not an endpoint for viewing raw traces.
- A **trace viewer** normally lives in a backend such as Jaeger, Zipkin, or Grafana Tempo; there is no default `/actuator/traces` simply from adding Insight.

The `modulith` endpoint may need to be exposed manually. In production, restrict access since it reveals the application's internal structure.

## 8. Verifying Spans in a Concrete Scenario

To confirm a bean call produces the expected span, follow this sequence:

1. **Verify the module model.** Call `/actuator/modulith` and check that `ordering` has a dependency on `inventory` with type `USES_COMPONENT` in the bean-usage scenario. A structural edge does not confirm a runtime call executed.
2. **Verify the Spring-managed bean.** `InventoryManagement` must be a bean in the application context; `OrderService` must receive the instance via Spring injection.
3. **Send a valid request.** Send `POST /orders?sku=SKU-42&quantity=2` to trigger `inventory.reserve`.
4. **Locate the specific trace.** Use a correlated trace ID from logs (if configured) or query the trace backend over the recent request window.
5. **Inspect attributes.** Look for a module entry span with `module.identifier=inventory`, `module.invocation-type=bean`, and the matching `module.method`.
6. **Trigger a controlled error.** Send `quantity=-1` locally; inspect logs/traces to understand how exceptions are recorded; never use real data or production endpoints for error experiments.
7. **Compare durations.** Check how much time the `inventory` span takes relative to the HTTP parent and instrumented child spans. If async is involved, determine when the method returns.

Example output:

```text
Trace A (success)
HTTP POST /orders         52 ms
  ordering.place          39 ms
    inventory.reserve     21 ms  [module.invocation-type=bean]

Trace B (error)
HTTP POST /orders         12 ms
  ordering.place           8 ms
    inventory.reserve      3 ms  [exception: IllegalArgumentException]
```

These numbers are **illustrative**. In practice, if you do not see `ordering.place` yet do see `inventory.reserve`, the call may still match the code; the presence and count of spans depend on instrumentation points and sampling rather than mirroring the entire call stack verbatim.

## 9. When Module Bean Spans Do Not Appear and How to Investigate

| Symptom | Possible causes | Practical check |
| --- | --- | --- |
| Dependency `ordering → inventory` exists but no `inventory` span | Module graph only shows static dependency; request never hit the code, or instrumentation point does not apply | Temporarily log inside `reserve` locally and confirm the request truly passes through the bean |
| Request runs fine but no trace appears at all | Missing tracing bridge/exporter, wrong backend endpoint, sampling dropped the trace | Check tracing config, connectivity, sampling, and a sample HTTP trace |
| HTTP span exists but no module entry span | Missing `spring-modulith-observability-core`/Insight, incorrect module detection, bean not in API, or proxy did not intercept | Check runtime dependencies, module structure, and beans in the Spring context |
| Object created with `new` or called via `this.method()` | Does not pass through Spring AOP proxy | Use a Spring-managed bean and call through the proper API bean boundary |
| `inventory` span exists but no SQL spans appear | JDBC/JPA/database instrumentation not enabled | Check database client instrumentation separately |
| Span is not linked to the HTTP parent | Context lost across `@Async`, executor, Reactor, or broker; or HTTP tracing is absent | Check context capture/restore and parent–child flow |
| Very short span during an async operation | Method may only schedule work and return; actual work continues afterward | Check boundaries, reactive/async instrumentation semantics, and downstream step spans |
| Cannot find bean span when querying by guessed operation name | Span name/convention changed across versions or configs | Filter by attributes `module.identifier` and `module.invocation-type` |
| Two spans wrap the same operation | Overlapping instrumentation between auto module observability and manual observation/span | Inspect existing instrumentation points; keep duplicate spans only with clear intent |
| Span exists but error does not show as expected | Exception was caught/swallowed, adapter did not record error, or backend interprets status differently | Inspect the exception branch and actual events/status on the span |

### 9.1. Notes on Context Propagation

Within the same request and execution thread, the tracer can maintain the current span context so a module entry span links to its parent. However, when work crosses `@Async`, `CompletableFuture`, another `Executor`, Reactor, or a message broker, **context does not naturally follow every execution path**.

To stitch traces together properly, you need **capture/restore** mechanisms across threads or **inject/extract** over message/HTTP headers (such as W3C `traceparent`) as supported by your libraries. To express asynchronous relationships without forcing direct parent–child hierarchy, some tracing stacks support **span links**. Spring Modulith does not automatically guarantee that every async listener stays inside the original trace.

### 9.2. Limits on Information Recorded in Spans

Span attributes like `module.identifier` or `module.invocation-type` have low cardinality and are generally suitable for filtering. Do not automatically write `sku`, email, tokens, customer details, or full method arguments into attributes/baggage. Sensitive business data can be retained long-term in tracing backends or propagated across multiple services.

Similarly, if using Micrometer metrics for bean operations, avoid placing `orderId` or `userId` into **metric tags**, as this creates excessive time series.

## 10. Comparing Module Spans Against Architecture

Spring Modulith provides two complementary layers of signals:

```mermaid
flowchart LR
    A["ApplicationModules / Documenter<br/>module graph"] --> C["Compare architecture"]
    B["Actuator /actuator/modulith<br/>runtime structure"] --> C
    D["Module entry spans<br/>bean invocation"] --> E["Investigate path and latency"]
    F["Metrics / event publications"] --> E
    C --> G["Evaluate system"]
    E --> G
```

A module dependency `ordering → inventory [USES_COMPONENT]` detected in the graph indicates that the source-to-target relationship **exists structurally**. A trace containing an `inventory` module entry span indicates that **an instrumented execution occurred** in the inventory module. If the graph has an edge but the trace lacks a span, check sampling and context before concluding the dependency is unused.

Conversely, seeing a bean span from `inventory` **does not prove** the system obeys every architectural rule. To verify dependency cycles, API boundaries, and `allowedDependencies`, run `ApplicationModules.verify()` or the corresponding module tests. Use traces to investigate what happened in specific execution flows; use the graph and verification to evaluate structure across the entire model.

## 11. Self-Check Exercises

**Exercise 1.** `OrderService` calls `InventoryManagement.reserve(...)` via Spring injection. The trace viewer shows:

```text
module.identifier=inventory
module.invocation-type=bean
module.method=reserve
```

Question: What does this information confirm, and what does it not yet confirm?

**Hint:** There was an invocation at an instrumented point in the `inventory` module, and instrumentation classified it as a bean invocation. It does not confirm that every method inside `inventory` produces a span, that every request is sampled, or that all dependencies are valid.

**Exercise 2.** You modify `InventoryManagement.reserve` to call an internal helper `StockCalculator`; the code is Spring-managed, but the helper resides in `inventory.internal`. The trace still shows only one module entry span `inventory.reserve`. Is this necessarily a bug?

**Hint:** No. Module observability targets module API entry points, so internal helpers do not get separate spans by default. If you need to measure the helper, consider intentional additional Observation/instrumentation.

**Exercise 3.** After adding `@Async`, the request trace only contains HTTP and `ordering` spans, while the `inventory` span appears in a different trace. What should you inspect?

**Hint:** First verify context propagation across the executor and span creation/scope timing, then check sampling and the backend. Having two traces is not enough to conclude the business operation failed.

## 12. Takeaways

A span created for a **bean invocation** in Spring Modulith is a **module entry span** around an invocation to a **Spring component belonging to an application module's API** when observability and tracing are working properly. Remember:

1. **Instrumentation point:** Spring-managed API beans captured by the interceptor, not every Java method.
2. **Metadata:** `module.identifier`, `module.name`, `module.invocation-type=bean`, and `module.method` help read spans along module boundaries.
3. **Visibility prerequisites:** requires a compatible tracing bridge/exporter/backend, sampling, and context propagation.
4. **Scope of conclusions:** spans prove an observed execution occurred; the module graph and `ApplicationModules.verify()` verify structure and boundaries.

### References

- [Spring Modulith — Production-ready Features, Observing Application Modules](https://docs.spring.io/spring-modulith/reference/production-ready.html): runtime observability, module entry spans, and official tag keys.
- [Spring Modulith — ModuleObservabilityBeanPostProcessor API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/ModuleObservabilityBeanPostProcessor.html): interceptor decorating exposed Spring beans to record module entry/exit.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, exposed APIs, named interfaces, and module detection.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, tracing infrastructure, and backend integration.
