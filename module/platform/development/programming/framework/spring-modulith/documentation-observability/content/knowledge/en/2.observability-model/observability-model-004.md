# Module Entry Span as the Starting Point of an Interaction

In a **Spring Boot** application organized with **Spring Modulith**, each application module represents a business capability with clear APIs and dependency boundaries. The module diagram describes the intended structure, while a **module entry span** reveals which module a call actually entered, through which method, and at what time while the application is running. It is a valuable observation point for comparing architecture against runtime behavior.

This lesson belongs to the **Observability Model** chapter, focusing on how to read module entry spans, how they appear across synchronous interactions and events, and what limitations to keep in mind when analyzing traces.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain what a module entry span is and distinguish it from an HTTP server span, a root span, and spans internal to a module.
2. Identify which calls are likely to produce a module entry span and which are not.
3. Read the `module.identifier`, `module.name`, `module.invocation-type`, and `module.method` attributes.
4. Follow execution paths from one module to another, including communication via application events.
5. Configure an observability setup and use traces to verify interaction flows at module boundaries.

## 2. What Is a Module Entry Span?

In distributed tracing, a **span** represents a unit of work with a start time, end time, duration, attributes, and relationships to other spans. Multiple spans can belong to the same **trace**, linked by a trace ID and parent–child relationships when tracing context propagates properly.

A **module entry span** is a span created when Spring Modulith's observability support detects an entry into an **entry point** of an application module. It marks the start of processing at the observed boundary of that module, for example:

- A Spring bean belonging to the `orders` module's API is called by the `checkout` module.
- A Spring bean belonging to the `payment` module's API is called by the `orders` module.
- An application event listener belonging to the `inventory` module is triggered to process an event from another module.

Spring Modulith instruments Spring components recognized at module APIs/entry points; calls are intercepted to create observations and, when tracing is configured, spans. This makes it possible to track **interactions at module boundaries** without manually adding spans to every business method.

**Clarifying a common misconception:** The word "entry" refers to **entering a module**, not necessarily the very first span of the entire request. An HTTP request may have an HTTP server span before entering a module; one module may call another, nesting module entry spans; an async listener may start an independent trace if no linking tracing context is present.

### 2.1. Comparing Observation Points

| Concept | What it represents | Example |
| --- | --- | --- |
| **Root span** | The starting span of a trace in parent–child hierarchy | The first span of a request when no external trace context is received |
| **HTTP server span** | Handling an HTTP request at the web layer | `POST /orders` |
| **Module entry span** | Starting execution at an application module entry point | `orders: OrderService.placeOrder(...)` |
| **Internal module span** | An underlying technical or business operation | SQL query, HTTP call to a payment gateway |
| **Event publication metric** | Number of times the application publishes an event type | `module.events.published` |

A module entry span can be a child of an HTTP server span, a child of another module entry span, or the root of a new trace depending on how the flow is triggered and whether context is propagated.

## 3. From Static Architecture to Actual Execution Paths

Suppose an e-commerce system has these modules:

- `web` receives requests and delegates business operations.
- `orders` creates orders and publishes `OrderPlaced`.
- `payments` provides payment operations for `orders`.
- `inventory` handles the order event to reserve stock.

Design-time dependencies can be described as `web → orders → payments` and `orders → (OrderPlaced) → inventory`. Yet the static model does not tell you which methods were invoked in a real request, where time was spent, or whether the listener actually executed.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as HTTP client
    participant W as Web
    participant O as Orders
    participant P as Payments
    participant E as Event publisher
    participant I as Inventory listener
    C->>W: POST /orders
    W->>O: placeOrder()
    Note over O: Module entry span: orders
    O->>P: charge()
    Note over P: Module entry span: payments
    P-->>O: Payment result
    O->>E: publishEvent(OrderPlaced)
    O-->>W: orderId
    E-->>I: on(OrderPlaced) (possibly async)
    Note over I: Module entry span: inventory
    W-->>C: HTTP response
~~~

The diagram shows a **logical processing flow**, not a guarantee that all spans share the same trace ID. For the asynchronously executed `inventory` branch, verify actual context before concluding it is a child span of `orders`.

In a synchronous bean call on the same thread, a trace conceptually looks like:

~~~text
Trace 8f... (illustrative)
└── HTTP POST /orders                    [HTTP server span]
    └── orders: placeOrder(...)          [module entry span]
        ├── payments: charge(...)        [module entry span]
        │   └── External HTTP/DB op      [span created by another library, if instrumented]
        └── publish OrderPlaced          [event publication step]
~~~

With an asynchronous `@ApplicationModuleListener`, the `inventory` module may appear in a separate trace or in a trace branch with restored context. Span names in the example are explanatory phrasing for readability; **do not hardcode these illustrative names in tests**. When verifying, rely on the actual recorded `module.*` tags.

## 4. When Does Spring Modulith Create a Module Entry Span?

Spring Modulith detects modules from the application structure and their APIs/entry points. When observability is enabled, it uses a Spring bean–based mechanism to observe invocations entering those recognized points.

### 4.1. Typical Cases

| Scenario | Interpretation |
| --- | --- |
| Module A calls a bean exposed by module B | Entering B's API can create an entry span for B of type `bean` |
| An application event is received by a listener in module B | When the listener is recognized and executes, it can create an entry span of type `event listener` |
| A controller/handler is an entry point invoked by the framework | Can act as a module entry observation point depending on module layout and detection rules in your version |
| An internal bean of B calls another internal bean in B | Does not automatically create a new entry span just because another method was called |
| Calling an internal method via `this.method()` | Do not expect a Spring proxy/interceptor to create a new module entry span |
| Directly calling an object instantiated with `new` outside the Spring container | Not automatically observed by Spring bean instrumentation |

**Important condition:** Spans only appear in the backend when the relevant components are instrumented, the tracer/exporter is active, the trace is sampled, and the call actually runs. "No span observed" is not enough to conclude "no interaction occurred."

### 4.2. Four Attributes to Read

Spring Modulith documentation defines the tags on a **Module Entry Span**:

| Tag | Meaning | Illustrative value |
| --- | --- | --- |
| `module.identifier` | Technical identifier of the module | `orders` |
| `module.name` | Human-readable display name of the module | `Orders` |
| `module.invocation-type` | How the module was entered | `bean` or `event listener` |
| `module.method` | Method executed at the entry point | `placeOrder` or corresponding method name |

These attributes answer: "Which module did the request enter?", "Via a bean call or an event listener?", and "Which entry method is taking time?".

Do not assign high-cardinality values such as order IDs, emails, tokens, or personal data to measurement tags. When correlating a specific transaction, use trace IDs and proper log correlation; never turn sensitive information into metric labels.

## 5. Java Example: Observing a Module Boundary Crossing

The following example shows abbreviated code for a Spring Boot application with base package `com.example.shop`. Subpackages `orders`, `payments`, `inventory`, and `web` serve as conceptual modules. The snippet illustrates interaction points; actual payment gateway calls and persistence are omitted.

**Public API of the payments module:**

~~~java
// com/example/shop/payments/PaymentService.java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    public void charge(UUID orderId, BigDecimal amount) {
        // Illustrative: call payment gateway or update status.
    }
}
~~~

**Business event published by the orders module:**

~~~java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

**Orders module API calling payments and publishing the event:**

~~~java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.payments.PaymentService;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final PaymentService payments;
    private final ApplicationEventPublisher events;

    public OrderService(PaymentService payments,
                        ApplicationEventPublisher events) {
        this.payments = payments;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(BigDecimal amount) {
        UUID orderId = UUID.randomUUID();
        payments.charge(orderId, amount);
        events.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
~~~

**Inventory module consuming the event:**

~~~java
// com/example/shop/inventory/OrderPlacedHandler.java
package com.example.shop.inventory;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedHandler {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Illustrative: reserve stock, update inventory.
    }
}
~~~

A controller in `web` calls `OrderService.placeOrder(...)`. If tracing is configured and both services are recognized as module APIs, the synchronous call chain can generate entry spans corresponding to `orders` and `payments`. `@ApplicationModuleListener` is shorthand for a transactional listener running asynchronously in its own transaction. The event is handled after the source transaction commits; at that point, inspect the `inventory` span separately according to actual tracing context.

> **Example scope:** In a production system, do not treat an external payment operation as rollback-safe simply because the calling method is annotated with `@Transactional`. Transaction design and business error handling must be solved independently of instrumentation.

## 6. Enabling Observability to Export Module Entry Spans

Observability requires **two layers**:

1. **Spring Modulith observability** recognizes and instruments interactions at module boundaries.
2. **Micrometer Tracing + tracer/exporter + backend** ships span data to a tool such as Grafana Tempo, Jaeger, or Zipkin via appropriate configuration.

Example **Gradle configuration for a Spring Boot 4.2 / Spring Modulith 2.2 application**, with versions managed through a compatible BOM or dependency management:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

`spring-modulith-starter-insight` bundles Modulith **Actuator** and **observability** support; `spring-boot-starter-opentelemetry` provides the tracing/OTLP pipeline in the Spring Boot version line above. If your project uses a different version, verify the exact artifacts and configuration for that version: for example, the observability artifact was split into `spring-modulith-observability-core` in newer branches, whereas older lines used `spring-modulith-observability`.

Example `application.yml` for a lab environment with a local OTLP/HTTP collector:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
~~~

A sampling probability of `1.0` is only suitable for easy verification in learning/lab environments; in production, choose a rate suited to traffic, cost, and observability needs. The endpoint configuration above assumes an OTLP collector is listening over HTTP on port 4318; if no backend/collector is running or the exporter is misconfigured, spans may be created without ever appearing in the tracing UI.

### 6.1. Verification Steps

1. Start the application and trace backend, confirming span export is working.
2. Call the business endpoint that actually traverses `web → orders → payments`.
3. Open a trace for the request and look for spans tagged `module.identifier=orders` and `module.identifier=payments`.
4. Check `module.invocation-type` for the bean calls; compare their timestamps, durations, and parent–child relationships.
5. Follow the `OrderPlaced` event and locate the `inventory` listener. If it does not share the same trace ID, inspect async dispatch and context propagation before concluding the listener did not run.
6. To compare against static structure, access `GET /actuator/modulith` (when Actuator is enabled and the endpoint is exposed) to view the dependency graph detected by Modulith.

**Expected result:** Runtime evidence exists for module entries along the executed path. You neither need nor should expect every internal call to produce a module entry span.

## 7. Synchronous, Asynchronous, and Context Propagation

Parent–child relationships between spans depend on **trace context**, not on whether two modules sit next to each other in the module graph.

| Execution flow | Typical observation | What to check |
| --- | --- | --- |
| Synchronous bean call across modules A → B | B's span usually sits under A's active context | Is the bean instrumented? Is sampling enabled? |
| Synchronous `@EventListener` | The listener can continue using the publisher thread's context | Did the listener execute and get recognized? |
| Asynchronous `@ApplicationModuleListener` | The listener runs on a different thread/transaction; trace linkage depends on propagated context | Are the task executor and context propagation configured? |
| Calling external services via HTTP/messaging | Must propagate trace context over protocol/headers to link traces | Do both client and consumer have compatible tracing instrumentation? |

In Spring Boot 4.2, when using `@Async` with the auto-configured `AsyncTaskExecutor`, you can enable context propagation via:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

If you define a custom `AsyncTaskExecutor`, configure `ContextPropagatingTaskDecorator` on that executor per the Spring Boot documentation. These mechanisms propagate observation context across threads, yet you must check publish/commit timing, how the listener is invoked, and your tracing backend before assuming all event-handling spans will always share one trace. Do not infer causality solely from timeline ordering in the UI.

**Important:** `module.identifier` is an attribute describing the span's module; `traceId` identifies the observation chain. These two values answer two different questions: "which module am I in?" and "which steps belong to the same trace?".

## 8. Cross-Referencing with Metrics and the Module Graph

A module entry span answers **how a specific interaction played out**. Other signals add complementary perspectives:

| Data source | Appropriate questions | Limitations |
| --- | --- | --- |
| Module entry spans | Which module was called, via which entry point, and for how long? | Only shows instrumented calls that were sampled and exported successfully |
| `module.events.published` | How many domain events were published? | Publish count does not mean successful listener completion count |
| `module.events.published.<moduleIdentifier>.<SimpleEventTypeName>` | How many times was a specific event type published? | Does not replace per-execution traces |
| `/actuator/modulith` | Which modules and dependencies does the app recognize? | Detected structure, not the runtime execution path of a single request |
| Application logs with trace ID | When an error occurs, which log lines belong to that trace? | Missing correlation or log filtering can fragment evidence |

From this, you can verify an architectural hypothesis such as: "Creating an order must go through `orders`, then `payments`, and then publish `OrderPlaced`." Use the module graph for declared relationships, traces for synchronous execution, event metrics to confirm publication, and listener observation to verify the final processing step.

Still, a single trace **does not prove the whole system obeys module boundaries**. To catch forbidden dependencies or invalid API references, you still need architecture tests using Spring Modulith's verification API. Tracing provides complementary operational evidence, not a substitute for structural verification.

## 9. Practical Trace Analysis Scenarios

**Scenario A — Slow payment:** A request takes 900 ms; the `orders` module entry span lasts around 850 ms, containing a `payments` span of 720 ms. This indicates most of `orders`'s time is spent in the payment step. Inspect HTTP client/database spans inside `payments` to find the root cause; do not blame all 850 ms on `orders`'s internal code.

**Scenario B — Event published, no inventory span visible:** The `module.events.published` metric increases, yet no `inventory` listener span appears in the request's trace. Possible reasons include the listener running asynchronously in another trace, missing propagation, trace sampling, exporter issues, or the listener not having executed yet. Inspect the Event Publication Registry/logs and query traces by time, service, and module before concluding the event was lost.

**Scenario C — No span for a helper method:** `PaymentService.charge()` calls an internal helper in the same module, yet the UI shows only the `payments` entry span. This may be expected behavior because the helper is not a module entry point. If you need to measure that helper separately, add an intentional business observation rather than turning every method into a module entry span.

**Scenario D — Two entry spans for the same module:** An endpoint calls two separate `orders` APIs or invokes instrumented entry points multiple times. Multiple spans can carry `module.identifier=orders`. Read the method, parent span, and timestamps to distinguish them rather than assuming one span per module per request.

## 10. Common Interpretation Mistakes

| Misconception | Accurate understanding |
| --- | --- |
| "A module entry span is always the root of the entire system." | It is the entry point of a **module** boundary; the trace root may be an HTTP server or elsewhere. |
| "No entry span means the module was never called." | Check instrumentation, exposure, sampling, exporter, and invocation mechanism first. |
| "Every method of every service gets an entry span." | Instrumentation targets recognized module entry points and does not automatically wrap all internal methods. |
| "Once an event is published, the listener surely succeeded." | Publication and completion are two separate phases. |
| "Spans with the same module tag belong to the same request." | Rely on trace ID, span ID, and parent–child relationships. |
| "A long span means high CPU inside that module." | Span duration can include I/O waits or calls to other modules. |

## 11. Self-Check Practice Exercises

**Exercise 1 — Find the real starting point.** Sketch a trace containing `HTTP POST /orders`, `orders.placeOrder`, and `payments.charge`. Point out the root span of the trace and the two module entry spans. Explain why they are not the same concept.

**Exercise 2 — Classify attributes.** Given a span with `module.identifier=inventory`, `module.invocation-type=event listener`, and `module.method=on`, state whether this indicates a bean call or an event listener interaction. Does this span alone prove the event was processed successfully?

**Exercise 3 — Test async propagation.** Disable and then enable `spring.task.execution.propagate-context` in a lab application using an auto-configured executor, trigger the same business flow again, and compare the listener's trace ID / parent ID. Record the observed results; do not assume your environment produces the exact same structure as an example without checking.

**Exercise 4 — Compare architecture with runtime.** Inspect `/actuator/modulith` and at least one exported trace. List one dependency visible in both the module model and runtime, plus one dependency absent from the trace you inspected. Explain why a single trace cannot cover the entire module graph.

### Review Questions

1. What **boundary entry** does a module entry span mark?
2. Why can the `payments` span be a child of the `orders` span in a synchronous call?
3. Why might an `@ApplicationModuleListener` appear in a separate trace?
4. When a module entry span is missing, which technical prerequisites should you check first?
5. Why should spans, event metrics, Actuator, and architecture verification tests be used together?

## 12. Key Takeaways

**A module entry span is an observation landmark at an application module boundary.** It reveals which entry point brought an interaction into the module, by which invocation mechanism, and how long it took. In a modular monolith, these landmarks bridge the **module graph** (intended architecture) with **traces and metrics** (runtime behavior). Read them alongside trace context, especially when asynchronous events are involved, so you never mistake "the start of a module interaction" for "the start of the entire trace."

### References

- [Spring Modulith — Production-ready Features: Observing Application Modules, Module Entry Span, and Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html).
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html).
- [Spring Boot — Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [Spring Boot — Tracing, exporters, and sampling](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
