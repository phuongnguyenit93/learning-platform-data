# How Module Structure, Actuator, Metrics, and Traces Connect

## 1. From Source Code Architecture to Runtime Behavior

In a Spring Boot application built as a **modular monolith**, application modules run inside a single process while maintaining distinct functional boundaries. Spring Modulith helps identify, verify, and document those boundaries. When the application is deployed and running, Spring Modulith can also expose the module structure via Spring Boot Actuator and observe cross-boundary interactions with Micrometer.

This lesson connects four perspectives that are frequently confused:

1. **Module graph** answers: *In the source code, which module depends on which module?*
2. **Actuator `modulith`** answers: *What module structure and dependency types does the running application expose?*
3. **Metrics** answer: *Over a given time window, how many times did a measured event or operation occur, and what is the trend?*
4. **Traces** answer: *For a specific execution, which observation points did a request pass through, and where was time spent?*

These are complementary layers of information. Static structure describes **relationships that may exist**, whereas runtime signals describe **behavior that actually occurred and was recorded**. An edge in the graph does not prove that edge is exercised on every request; conversely, seeing no span is insufficient to conclude that two modules do not interact.

### Learning Objectives

After this lesson, you will be able to read a module graph, cross-check it against the `/actuator/modulith` endpoint, explain the meaning of event metrics and module-entry spans, and use them to investigate a processing flow spanning multiple modules. You will also learn the prerequisites for collecting sufficient signals, the limitations of each data type, and how to avoid drawing false conclusions.

## 2. An End-to-End Example: Ordering and Payment

Suppose an application has three modules in subpackages under the root package `com.example.shop`:

~~~text
com.example.shop
├── ShopApplication.java
├── order
│   ├── OrderService.java             # API of the order module
│   ├── OrderCompleted.java           # public event
│   └── internal
│       └── OrderRepositoryAdapter.java
├── payment
│   ├── PaymentService.java           # API of the payment module
│   └── internal
│       └── PaymentGatewayAdapter.java
└── notification
    ├── OrderNotificationListener.java
    └── internal
        └── EmailSender.java
~~~

`OrderService` uses `PaymentService`'s API to collect payment. Once an order is completed, `order` publishes `OrderCompleted`; `notification` has a listener that receives that event to send a notification. Actual organization depends on each module's boundary rules and APIs; the structure above merely illustrates the idea.

**The static dependency graph** is viewed in the direction *dependent module → module providing the type/API*:

~~~mermaid
flowchart LR
    Order["order"] -->|"uses PaymentService"| Payment["payment"]
    Notification["notification"] -->|"references OrderCompleted"| Order
~~~

**The runtime business flow** can point in the opposite direction because it describes data and behavior:

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant O as order
    participant P as payment
    participant E as ApplicationEventPublisher
    participant N as notification
    C->>O: POST /orders
    O->>P: charge(...)
    P-->>O: payment result
    O->>E: publishEvent(OrderCompleted)
    E-->>N: deliver event to listener
    O-->>C: order creation result
    Note over E,N: Listener may run synchronously or asynchronously depending on configuration
~~~

A common point of confusion: for event relationships, the dependency graph may show **`notification → order`** because the listener code references the `OrderCompleted` type provided by `order`, whereas the business flow diagram shows **`order → notification`** following the direction in which the event is published and handled. The two diagrams do not contradict each other; they answer two different questions.

## 3. Module Graph: An Architecture Map from Source Code

Spring Modulith identifies application modules from package organization and module configuration. Under the common default model, direct subpackages beneath the package containing the `@SpringBootApplication` class are module candidates. A module has an allowed exposed API and an internal implementation. Cross-boundary dependencies can appear as type references, Spring bean dependencies, or event listeners.

### Generating and Verifying the Map

In a test or documentation generation task, you can use `ApplicationModules` and `Documenter`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModulithDocumentationTests {

    @Test
    void verifyAndDocumentArchitecture() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.verify();
        new Documenter(modules).writeDocumentation();
    }
}
~~~

This example assumes the test class can see `ShopApplication` and the project declares the corresponding Spring Modulith test/documentation modules. `verify()` checks architectural rules, including cyclic dependencies, unauthorized access to module internals, and dependency restrictions if declared. `Documenter` can generate an overview diagram, per-module diagrams, and a Module Canvas to explain boundaries, APIs, and dependency relationships.

As a result, the graph acts as an **architecture contract verifiable by code**. When refactoring `order`, instead of merely checking whether a diagram looks clean, you can let the test catch if `order` directly accesses `payment.internal.PaymentGatewayAdapter`.

However, the graph does not tell you how often a call happens, how long it takes to execute, or whether a listener successfully processed a specific event. That belongs to observability.

## 4. Actuator: Exposing the Module Map from the Running Process

Spring Modulith provides an Actuator endpoint with the ID **`modulith`**. When support is enabled and HTTP exposure is permitted, `GET /actuator/modulith` returns a description of the modules discovered by the application along with the dependencies between them.

An *illustrative* JSON example with two modules:

~~~json
{
  "order": {
    "displayName": "Order",
    "basePackage": "com.example.shop.order",
    "dependencies": [
      {
        "target": "payment",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "payment": {
    "displayName": "Payment",
    "basePackage": "com.example.shop.payment",
    "dependencies": []
  }
}
~~~

Fields to recognize:

| Field | How to Read It |
| --- | --- |
| Top-level keys like `order`, `payment` | Technical identifier of the application module. |
| `displayName` | Human-readable display name. |
| `basePackage` | Root package where the module was detected. |
| `dependencies[].target` | Target module that the current module depends on. |
| `dependencies[].types[]` | Dependency types: `DEFAULT` (ordinary type reference), `USES_COMPONENT` (Spring component dependency), `EVENT_LISTENER` (event listener relationship). |
| `parent`, `nested` if present | Parent/child module relationships in a nested module model. |

**Actuator is not a call log.** When the endpoint shows `order` depends on `payment`, it confirms the architectural relationship recognized at runtime; it does not prove that the latest request called `PaymentService`. Nor does this endpoint report `payment`'s error rate or latency on its own.

Additionally, Actuator uses the module structure discovered according to the running application's configuration. If you customize module detection only in test sources, runtime will not see those customizations; place the relevant configuration in production sources if you want Actuator and observability to use the same boundaries.

## 5. Metrics: The Aggregate Picture of Events

Spring Modulith integrates with Micrometer to record domain events published in the application. The Spring Modulith documentation describes two families of counters:

- **`module.events.published`**: an aggregate counter for domain event publications, tagged with module and event type information.
- **`module.events.published.$moduleIdentifier.$simpleEventTypeName`**: a dedicated counter for a specific module's event type; can be enriched with business-meaningful tags through customization APIs.

Common tags on the aggregate counter include `module.identifier`, `module.name`, and `module.event.type`. In dashboards, they help distinguish, for instance, events from `order` versus events from another module.

Suppose in 5 minutes the `order` module publishes 300 `OrderCompleted` events; metrics can help answer *is the event publication rate spiking unusually?*. However, **300 publications do not mean 300 notification emails were sent successfully**. The event publication counter does not automatically measure completed listeners, committed records, processing duration, or business-level uniqueness. Tracking those requires separate signals or using an appropriate event recording and tracking mechanism.

### How Do Metrics Differ from Traces?

Metrics aggregate many executions into time series to spot trends; traces preserve the structure of **one specific execution**. If payment failure rates rise, metrics are where you detect the trend; traces are useful for investigating which step slowed down a specific request. A standalone event counter also does not replace spans measuring module API latency.

When querying `/actuator/metrics`, query the meter name in Micrometer, for example:

~~~http
GET /actuator/metrics/module.events.published
GET /actuator/metrics/module.events.published?tag=module.identifier:order
~~~

The metrics endpoint must be exposed, and a meter only appears once registered or once relevant activity has occurred. With Prometheus, meter names may be transformed according to registry naming conventions, so do not infer Prometheus time-series names solely from Micrometer names.

## 6. Traces: A Request's Journey Across Module Boundaries

When Spring Modulith observability is enabled, Spring components belonging to module APIs can be intercepted to create Micrometer Observations/spans at **module entry points**. This signal reveals the stages of a single execution rather than just total event publication counts.

A module-entry span can carry the following attributes:

| Attribute | Explanation |
| --- | --- |
| `module.identifier` | Identifier of the module receiving the call. |
| `module.name` | Module name. |
| `module.method` | Method invoked at the observation point. |
| `module.invocation-type` | Type of module entry, e.g., `bean` or `event listener`. |

For `POST /orders`, a trace **might** have stages similar to:

~~~text
Trace: POST /orders
└── HTTP server span
    └── module-entry: order / createOrder(...)
        └── module-entry: payment / charge(...)
    ... module-entry: notification / on(OrderCompleted)
        (if the listener is instrumented and trace context is propagated)
~~~

Actual span names, parent/child relationships, and stages depend on the version, which APIs are instrumented, execution style, and the tracing backend. The diagram above is meant to convey **logical relationships**, not to assert that every application produces that exact span tree.

When inspecting a trace, cross-check:

1. Which **modules** appear: was there actually a call through an observable API point?
2. **Duration** of each span: in which module is time concentrated?
3. **Parent/child relationships and order**: are synchronous calls in the same trace, or is asynchronous processing in a separate trace?
4. **Errors**: does any span or log report an error, and which operation did it belong to?

A span only reflects instrumented execution regions. It does not prove source code obeys all boundary rules; structural verification still belongs to `ApplicationModules.verify()` and graph inspection.

### Asynchronous Events and Context Propagation

For synchronous calls across instrumented Spring beans, the active observation context can usually continue seamlessly so spans share the same trace. However, when a listener switches to another thread, another executor, or passes through a messaging system, **trace context must be propagated appropriately for the execution mechanism**. Without context propagation, the listener's span may appear as an independent trace or fail to be recorded as expected.

Therefore, *not seeing the listener under the same trace* is not enough to conclude the listener did not run. Check the event publication counter, listener/executor configuration, context propagation, and logs with correlation IDs together. Do not assume that merely adding Spring Modulith observability automatically stitches traces across all asynchronous boundaries in every configuration.

## 7. Enabling Observability in a Spring Boot Application

### 7.1. Choosing the Right Dependencies

The cleanest option when you want **both the module endpoint and interaction observability** is `spring-modulith-starter-insight`. This starter brings in Spring Modulith's Actuator and observability support alongside Spring Boot Actuator fundamentals.

Gradle Kotlin DSL example, assuming the project manages compatible Spring Boot and Spring Modulith versions via a BOM/plugin:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")

    // Only needed when exporting metrics to Prometheus.
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // For Spring Boot 4.x: example starter for OpenTelemetry/OTLP.
    implementation("org.springframework.boot:spring-boot-starter-opentelemetry")
}
~~~

**Version note:** how you add tracers/exporters depends on the Spring Boot generation in use. For Spring Boot 3.x, use the corresponding Micrometer Tracing bridge and exporter libraries per that version's documentation; do not copy a Boot 4.x configuration verbatim into a Boot 3.x project. If you only need the module map at runtime, you can use `spring-modulith-actuator` with `spring-boot-starter-actuator`. If you only need interaction instrumentation, you can use `spring-modulith-observability-core` with the required tracing/metrics infrastructure.

Spring Modulith produces observations and metadata inside the application, while backends such as Zipkin, Tempo, or Jaeger require an appropriate **tracer and exporter** to receive spans. Having the insight starter without configuring a tracer/backend does not mean you can view distributed traces in a dashboard yet.

### 7.2. Exposing Required Endpoints

An illustrative `application.yml` configuration for a **development environment**:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,metrics,prometheus"
  tracing:
    sampling:
      probability: 1.0 # local debugging: sample all traces
~~~

A value of `1.0` works well when testing a small volume of requests; in high-traffic environments, choose a sampling rate aligned with cost and observability needs. `prometheus` is only useful when the corresponding registry is present. The `modulith` endpoint exposes internal structural information, so restrict access—for instance, on a dedicated management network and behind authentication/authorization.

Example queries after starting the application and triggering a few business operations:

~~~bash
curl -s http://localhost:8080/actuator/modulith
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/module.events.published
curl -s http://localhost:8080/actuator/prometheus
~~~

Port, base path, authentication status, and actual URLs depend on application configuration. Traces are normally viewed in a tracing backend, **not** via `/actuator/modulith`. If an endpoint returns 404, check dependencies, endpoint access settings, and web exposure before concluding the module or metrics do not exist.

## 8. Cross-Checking the Four Information Sources During Troubleshooting

| Practical Question | Primary Source | Interpretation Limit |
| --- | --- | --- |
| Is `order` allowed to call the `payment` API? | Module graph and `ApplicationModules.verify()` | Verifies source-code relationships only according to declared rules. |
| How many modules does the running build recognize? | `/actuator/modulith` | Runtime structural snapshot, not a transaction log. |
| Was `OrderCompleted` published more often than yesterday? | `module.events.published` and metrics dashboards | Measures publication count, not necessarily successful handling. |
| Is a request slow in `payment` or `notification`? | Traces with module-entry spans | Only shows steps that were instrumented, sampled, and had context propagated. |
| Did a code change break module boundaries? | Architecture verification in test/CI | Metrics or traces cannot replace dependency checks. |

### Scenario A: Graph Has an Edge, but Trace Has No Span

Suppose `/actuator/modulith` shows `order → payment`, yet the trace for `POST /orders` has no `payment` span. Several plausible explanations exist:

- The current request path did not take the payment branch.
- The dependency was inferred from a type or bean reference, but the specific call did not go through an instrumented API.
- Tracing is not fully configured, the trace was dropped by sampling, or only partial spans were exported.
- The call crossed an asynchronous boundary where context was not propagated as expected.

Order of checks: confirm the business execution path, verify whether the bean/API is within observation scope, check tracer and sampling, and then inspect async/context configuration. **Do not remove an architectural edge simply because a span is missing.**

### Scenario B: Event Counter Increases, but Notifications Are Missing

Suppose `module.events.published` for `OrderCompleted` increments, yet users do not receive emails. The only thing the counter confirms is that the application recorded **publishing** the event; it does not confirm the listener finished running. Inspect subscription/listener configuration, email-sending errors, asynchronous execution setup, retry/event-publication persistence mechanisms, and corresponding traces or logs. Add dedicated business metrics such as `notifications.sent` and `notifications.failed` if you need to track delivery outcomes.

### Scenario C: Dashboard Reports High Latency Without Pinpointing the Module

Start with high-level metrics to isolate the time window and anomalous request type, then filter matching traces, inspect module-entry spans, and cross-check against the graph. If a `payment` span is very long, inspect internal calls (database, HTTP client, or gateway) with suitable instrumentation. The duration of a module-boundary span reflects **the elapsed time of the measured execution region**; it does not automatically attribute every cause to that module's own code.

## 9. A Repeatable Architecture Verification Workflow

To reconcile design with operations without confusing structure and execution, you can follow this workflow:

1. **Design:** define public APIs, internals, and expected dependency directions among `order`, `payment`, and `notification`.
2. **Static verification:** use `ApplicationModules.verify()` and documentation generated by `Documenter` to detect dependency cycles or unintended internal access.
3. **Runtime build check:** verify whether `/actuator/modulith` recognizes the expected modules and dependency types.
4. **Create a reproducible business scenario:** execute a successful order request, knowing beforehand which events should be published and which listeners should run.
5. **Read metrics:** verify the corresponding event counter exists and evaluate its rate, without treating the counter as final listener completion.
6. **Read traces:** locate module-entry spans and measure per-stage latency; for async processing, inspect trace context and related logs/metrics if spans are split.
7. **Fix and re-verify:** if issues are found, adjust boundaries or observability configuration appropriately, then repeat both static and runtime checks.

### Self-Check

**Question 1.** `/actuator/modulith` shows a `notification → order` relationship; why might the business flow diagram still draw `order → notification`?

**Answer:** Actuator represents source-code dependency direction (the listener references the event provided by `order`), whereas the business diagram represents the direction of event propagation.

**Question 2.** `module.events.published` for `OrderCompleted` incremented 100 times. Can we conclude 100 emails were sent?

**Answer:** No. That is the recorded event publication count; dedicated metrics, logs, or traces are needed to know whether the listener and email delivery succeeded.

**Question 3.** A single request has an `order` span but no `payment` span. Does that prove there is no dependency between the two modules?

**Answer:** No. Static dependencies and dynamic execution differ; instrumentation, sampling, conditional branches, and context propagation all affect span visibility.

**Question 4.** To catch a module newly calling an `internal` class of another module, which tool should take priority?

**Answer:** `ApplicationModules.verify()` in tests/CI combined with the module graph; metrics and traces do not replace structural verification.

## 10. References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, public APIs, and dependency boundaries.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): checking dependency cycles and internal access.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): insight starter, `modulith` endpoint, module-entry spans, and event metrics.
- [Spring Modulith — Documenter API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html): generating module diagrams and Module Canvas.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): configuring endpoint exposure and security.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html), [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer, registries, sampling, and exporters.

**Key takeaway:** The module graph and Actuator show **recognized boundaries**; metrics show **trends of measured activity**; traces help investigate **the path of a single execution**. Only by reading them together and understanding each source's limits do we have sufficient evidence to evaluate a modular architecture while the system is running.
