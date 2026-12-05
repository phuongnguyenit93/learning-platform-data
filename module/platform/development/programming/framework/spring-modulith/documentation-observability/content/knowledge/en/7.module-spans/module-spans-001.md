# What is a Module Entry Span?

> **Chapter:** Module spans  
> **Context:** Spring Modulith Documentation & Observability — using the module graph, Spring Boot Actuator, event metrics, tracing, and context propagation to verify application module boundaries in a running Spring Boot application.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define a **module entry span** and state accurately when Spring Modulith creates observability data as a call enters the API of an application module.
2. Distinguish between **module entry span**, **HTTP server span**, **custom span**, **module dependency graph**, and **event publication metrics**.
3. Read the four official tags: `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`.
4. Understand the `traceId`, `spanId`, and `parentSpanId` relationships in a call flow across modules, including event listeners.
5. Configure Spring Modulith observability and Micrometer Tracing to view module spans in an observability system.
6. Diagnose cases where module entry spans do not appear, parent–child relationships are lost across thread switches, or the module graph is confused with a trace.

## 2. Module Entry Span: Definition and Practical Value

A **module entry span** is a unit of operation tracking created by Spring Modulith when the system observes a call **entering a Spring component that belongs to the API of an application module**. It shows which operation in which module was executed and helps place that call into the active trace tree.

Spring Modulith recognizes application module boundaries from package structure and metadata; the **observability** layer uses an interceptor/aspect mechanism on Spring components identified as a module's API. When a call passes through an instrumented point, Spring Modulith creates a **Micrometer Observation**. If the application has an appropriate tracing bridge and exporter, this observation is represented as a **span** in the trace backend.

An easy-to-remember summary:

> The module graph describes **which module can depend on which module**; a module entry span helps you see **which module a call actually entered at runtime**.

For example, a user sends a request to create an order. The orchestration layer of the `orders` module needs to call the `payments` module to authorize payment:

~~~mermaid
sequenceDiagram
    participant Browser as Client
    participant HTTP as HTTP Controller
    participant Orders as orders module
    participant Payments as payments module
    Browser->>HTTP: POST /orders/ORD-1
    Note over HTTP: HTTP server observation/span
    HTTP->>Orders: placeOrder(...)
    Note over Orders: Module entry span if method is instrumented
    Orders->>Payments: authorize(...)
    Note over Payments: Module entry span of payments
    Payments-->>Orders: Completed
    Orders-->>Browser: HTTP response
~~~

When both module entry points are instrumented and the trace context is preserved, you may see an illustrative trace like this:

~~~text
traceId = abc123...

HTTP POST /orders/{orderId}           spanId=01
└── orders > OrderService.placeOrder  spanId=02, parentSpanId=01
    └── payments > PaymentApi.authorize
                                    spanId=03, parentSpanId=02
~~~

Specific span names depend on the observation convention, framework version, and method name; this is **not** a guarantee that every project generates all three spans or names them exactly like the example. Internal calls within the same module or code that does not go through an instrumented Spring component do not necessarily create additional module entry spans.

## 3. First, Distinguish Observation, Span, and Trace

| Concept | Meaning | Example |
| --- | --- | --- |
| **Observation** | A Micrometer model recording an operation, with a name, context, and key-values; observation handlers can turn it into metrics/tracing | One entry into `PaymentApi.authorize()` |
| **Span** | A timing/causality unit in distributed tracing, carrying `traceId` and `spanId` | The `payments` module span existing during the observed method |
| **Trace** | A collection of related spans belonging to the same operation or execution chain | Placing an order including HTTP, order module, and payment |
| **Parent span** | The upstream span in the execution relationship propagated via tracing context | The `orders` span is the parent of the `payments` span |
| **Span attributes/tags** | Metadata about the operation; supports filtering and grouping during analysis | `module.identifier=payments` |
| **Event publication metric** | Aggregated data counting event publications, not a span | `module.events.published` |

A normal trace shares the **same `traceId`**, while each span owns its **own `spanId`**. `parentSpanId` or the parent relationship is used by the backend to assemble the trace tree. Two spans having the same `traceId` does not by itself prove that two modules called each other directly; inspect the parent/child links and execution timestamps.

An observation can be created inside the application yet **not be visible as a span** in the tracing UI because there is no tracer, no exporter, it was dropped by sampling, or the test configuration did not enable reporting. Conversely, seeing only an HTTP span does not prove that Spring Modulith observability has instrumented module boundaries.

### 3.1. What Time Does a Span Record?

For synchronous Java calls through an interceptor, the span usually wraps **the execution duration of the observed method call**, from when the interceptor starts until the call finishes or throws an exception. That does not mean the span only measures CPU time used by this module itself: the method may wait on a database, make an HTTP call, or wait on another module, so the parent span may **include** the duration of child spans.

For example:

~~~text
orders.placeOrder()                   |-----------------------------| 180 ms
  payments.authorize()                      |--------------|             90 ms
    JDBC insert                                  |-----|                25 ms
~~~

**Do not blindly add** 180 + 90 + 25 into a total latency of 295 ms: the intervals are nested. To locate a bottleneck, look at the waterfall, wait times, self-time of each span, and specific operations. For asynchronous APIs returning `Mono`, `CompletionStage`, or offloading work to the background, the moment the method returns may be **earlier** than when the work finishes; check the actual instrumentation before interpreting duration.

## 4. What Triggers a Module Entry Span?

According to the Spring Modulith documentation, observability support **decorates Spring components belonging to an application module's API** with an interceptor to monitor calls. In the implementation, `ModuleObservabilityBeanPostProcessor` attaches advice to eligible beans and `ModuleEntryInterceptor` creates a Micrometer Observation.

Conceptual flow:

~~~mermaid
flowchart LR
    Caller["Caller / other module"] --> Proxy["Spring bean proxy<br/>Module API"]
    Proxy --> Interceptor["Module entry interceptor"]
    Interceptor --> Registry["Micrometer<br/>ObservationRegistry"]
    Interceptor --> Target["Business method"]
    Registry --> Handler["Tracing observation handler"]
    Handler --> Tracer["Micrometer Tracing"]
    Tracer --> Exporter["Exporter / collector"]
    Exporter --> UI["Trace backend UI"]
~~~

Distinguish **two conditions**:

1. **Instrumented:** the call must pass through a Spring component/proxy that Spring Modulith selects for observation.
2. **Exported as a span:** the application must have Micrometer Tracing, a handler, a sampler, and an appropriate export pipeline.

Not every method in source code creates a module entry span. Cases requiring caution:

- **Internal module methods:** if it is plain Java processing without passing an instrumented point, do not expect a separate Modulith span for every method.
- **Self-invocation within the same object (`this.someMethod()`):** typically bypasses the Spring proxy, so self-calls do not trigger the interceptor on their own.
- **Objects created with `new` outside Spring:** not decorated by the Spring bean post-processor like a Spring bean.
- **Beans in the module API versus internal to the module:** how modules are detected, the public API, and the Spring component type determine whether it is instrumented; avoid assuming that simply adding `@Service` guarantees a module entry span.
- **Special invocation mechanisms:** Spring Data REST, event listeners, or proxies may be handled specifically depending on the version and corresponding module observability extension.

At the application level, **accurate runtime detection of application modules** is critical, because module detection configuration that only exists in tests may not be used by observability in the deployed build.

## 5. The Four Tags of a Module Entry Span

The Spring Modulith documentation describes four tags for this span type:

| Tag | What it contains | Illustrative example | Used for |
| --- | --- | --- | --- |
| `module.identifier` | Technical identifier of the module | `payments` | Grouping/filtering by application module |
| `module.name` | Human-readable module name | `Payments` | Visual display in traces |
| `module.method` | Method executed at the module entry point | `authorize` | Identifying the operation the module is serving |
| `module.invocation-type` | Observed invocation type | `bean` or `event listener` | Distinguishing how the module was entered |

A **hypothetical** representation of a span:

~~~yaml
traceId: "b6d13cc80f364e849b48d708610b6d2a"
spanId: "bca82de2ea813be4"
parentSpanId: "06b2cb818a0c3d40"
name: "Payments > PaymentApi.authorize"
attributes:
  module.identifier: "payments"
  module.name: "Payments"
  module.method: "authorize"
  module.invocation-type: "bean"
~~~

This is an **illustration for reading tags**, not a JSON/YAML schema that Zipkin, Jaeger, or Tempo is guaranteed to return. Span names and attribute display formats vary by exporter and UI.

### 5.1. Understanding `module.invocation-type`

- **`bean`:** the call goes through an observed Spring bean, such as a service exposed in the module's API.
- **`event listener`:** the call enters the module via an instrumented application event listener.

This tag **does not mean** a `bean` method is running synchronously, nor that an event listener is necessarily asynchronous. How a listener is invoked (synchronous, `@Async`, `@ApplicationModuleListener`, after commit, retry) must be determined from the specific configuration and event lifecycle.

### 5.2. Tag Limitations

Tags are designed to describe the operation, not to store payloads. Never put `orderId`, email, access tokens, addresses, payment details, or sensitive data into tags. Values with too many distinct variants can also cause cardinality explosions if used in metrics.

Seeing `module.identifier=payments` indicates **the operation was attributed to the payments module**, but does not prove the dependency graph architecturally allows that call. To verify allowed dependencies or access to internals, you need Spring Modulith verification.

## 6. Java Example: A Call Crossing a Module API

Suppose an application has the following module packages:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderController.java
│   └── OrderService.java
└── payments
    └── PaymentApi.java
~~~

This is an **illustrative** structure for Spring Modulith; by default, direct sub-packages under the application package are application module candidates.

**The `payments` module provides an API:**

~~~java
// com/example/shop/payments/PaymentApi.java
package com.example.shop.payments;

import org.springframework.stereotype.Service;

@Service
public class PaymentApi {

    public void authorize(String orderId) {
        // Simulated payment authorization request.
        // Contains no real payment gateway integration in this example.
    }
}
~~~

**The `orders` module uses that API:**

~~~java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.payments.PaymentApi;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final PaymentApi paymentApi;

    public OrderService(PaymentApi paymentApi) {
        this.paymentApi = paymentApi;
    }

    public void placeOrder(String orderId) {
        validateOrder(orderId);
        paymentApi.authorize(orderId);
    }

    private void validateOrder(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
    }
}
~~~

**The HTTP layer triggers the business logic:**

~~~java
// com/example/shop/orders/OrderController.java
package com.example.shop.orders;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping("/orders/{orderId}")
    public ResponseEntity<Void> place(@PathVariable String orderId) {
        orderService.placeOrder(orderId);
        return ResponseEntity.accepted().build();
    }
}
~~~

When a user calls `POST /orders/ORD-1` and Spring Modulith observability recognizes `PaymentApi` as a module entry point:

1. Spring Boot web instrumentation may open an HTTP server observation/span.
2. When the proxied call to the `orders` module is instrumented, a module entry observation may be created.
3. When `OrderService` calls `paymentApi.authorize(...)` via the Spring bean, the `payments` entry point is instrumented and creates the corresponding observation.
4. If the tracing context remains intact and a handler/exporter is configured, the observations can appear in a single trace with parent–child relationships.

**Scope limitation of this example:** the exact number of spans and span names should be verified on your actual Spring Modulith version. Calling `validateOrder()`, a private method in the same class, **does not** automatically produce a separate module entry span. The example also omits real order persistence and payment logic.

## 7. Event Listeners Can Also Be Module Entry Points

An event flow reduces direct call dependencies, yet the listener in the target module can still be an observable **module entry**.

For example, `orders` publishes an event:

~~~java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(String orderId) {}
~~~

And inside the application, `orders` calls `ApplicationEventPublisher.publishEvent(new OrderPlaced(orderId))` after completing the appropriate business step. The `notifications` module has a listener:

~~~java
// com/example/shop/notifications/NotificationListener.java
package com.example.shop.notifications;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotificationListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Simulate sending notification.
    }
}
~~~

`@ApplicationModuleListener` integrates Spring Modulith's transactional and asynchronous listener mechanism. For this example to work, it requires Spring Modulith event infrastructure, an appropriate transaction, and necessary executor configuration; it should not be treated as standalone code that runs without an event subsystem.

How to read this properly:

~~~mermaid
flowchart TB
    subgraph Dependency["Module graph — static relationship"]
        N1["notifications"] -->|"requires OrderPlaced type"| O1["orders"]
    end
    subgraph Runtime["Trace / event flow — runtime interaction"]
        O2["orders"] -->|"publishes OrderPlaced"| N2["notifications"]
        N2 --> ES["Module entry span<br/>module.invocation-type=event listener"]
    end
~~~

The static dependency direction may be `notifications → orders` because the listener knows a type from `orders`. Meanwhile, the event is published by `orders` and received by the `notifications` listener. The module entry span describes **the listener being invoked at runtime**, which is quite distinct from the module graph.

### 7.1. What Happens When a Listener Is Asynchronous?

A listener may execute on a thread pool after the transaction has committed. Therefore:

- **Having a span for the listener** does not by default prove it resides in the **same trace** as the HTTP request that published the event.
- **Context propagation** must be examined at executor/thread boundaries; for events persisted for retry after a restart, the original trace is no longer an open scope.
- A new trace, correlation ID, or **span link** may better reflect causality for jobs running long after the request.
- Module event metrics tell you **an event was published**; to know whether the listener completed or needs republishing, you must combine them with the event publication registry and execution outcome.

When analyzing event traces, check `traceId`, parent/span links, and timestamps rather than inferring a relationship just because two spans carry module names.

## 8. Configuration to View Module Entry Spans

**Two layers** must be addressed: Spring Modulith instrumentation and Spring Boot's tracing pipeline.

### 8.1. Adding Spring Modulith Observability

A convenient approach is using the Insight starter (Actuator module + observability + Actuator support):

~~~xml
<!-- pom.xml; compatible BOM manages versions -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

If you only need observability in Spring Modulith 2.x, current documentation also supports the artifact:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-observability-core</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

With Gradle, for example:

~~~groovy
dependencies {
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
~~~

Do not duplicate artifacts already included in the Insight starter without a specific reason. The Spring Modulith 1.x line previously used the `spring-modulith-observability` artifact; dependency names and support levels depend on the version line. Ensure dependency management uses a **Spring Modulith BOM compatible with your running Spring Boot version**.

### 8.2. Adding a Tracing Bridge and Exporter

Having Modulith observability is **not enough** to see spans in Zipkin/Tempo. For example, with **Spring Boot 4.x** and OpenTelemetry/OTLP, Boot documentation supports a tracing/export starter such as:

~~~xml
<!-- Use when your project's Spring Boot version provides this starter -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-opentelemetry</artifactId>
</dependency>
~~~

The corresponding backend/collector must accept OTLP. For **Spring Boot 3.x** projects, the dependencies are typically `micrometer-tracing-bridge-otel` combined with `opentelemetry-exporter-otlp` and corresponding exporter configuration. Do not copy Spring Boot 4.x artifacts into a Boot 3.x project without checking the reference docs for your active version line.

In a **test** environment, you can enable recording every trace:

~~~yaml
spring:
  application:
    name: shop-modulith-demo

management:
  tracing:
    sampling:
      probability: 1.0
~~~

`1.0` makes it easy to see instrumented requests when the backend and exporter are working. In production, sampling must balance observability needs, data volume, performance, and cost. Setting sampling to 100% **does not create an exporter on its own**.

If the application uses Zipkin, Tempo, Jaeger, or another backend, configure the endpoint/transport/exporter according to the tool and version. Spring Boot Actuator `/actuator/modulith` provides **module metadata**, not a URL for viewing traces.

### 8.3. Observability Checklist

| Required | What if missing? | How to verify |
| --- | --- | --- |
| Accurate runtime module detection | Wrong or missing modules identified for instrumentation | Cross-check packages, metadata, and deployed build |
| Spring Modulith observability runtime | No module entry observations | Verify the dependency is actually loaded |
| Calls through instrumented Spring components | No interceptor at the target point | Call from another bean, check API/module boundaries |
| Micrometer Tracing bridge/handler | Observations may not convert into tracing spans | Check tracer and Boot dependencies |
| Working exporter + collector | No spans visible in the tracing backend | Check collector, endpoint, exporter logs |
| Sampling allows recording | Traces may be dropped before export | Set appropriate sampling in test profile |
| Context propagation across thread switches | Spans may split into separate traces or lose parent | Check executors and reactive schedulers |

## 9. Reading Module Entry Spans in the Trace UI

Suppose request `POST /orders/ORD-1` returns successfully. In the tracing system:

1. Find the trace by time range, service name `shop-modulith-demo`, and HTTP endpoint if the backend supports it.
2. Inspect the parent HTTP server span, then look for spans carrying `module.*` tags (`module.identifier`).
3. Select the `payments` span and read `module.method` to confirm the right instrumented operation.
4. Check `module.invocation-type`: whether it is a bean invocation or a listener.
5. Cross-check timing, exception/status, parent–child links, and downstream spans such as JDBC/HTTP client if relevant instrumentation is present.

An illustrative waterfall:

~~~text
0ms                       50ms                      100ms
|-------------------------|--------------------------|
HTTP POST /orders  [=============================] 96ms
  module orders      [========================]     81ms
    module payments        [===============]        52ms
      JDBC write              [=====]               19ms
~~~

Do not conclude that `payments` is slow solely from the span name; inspect its duration, child spans, call count, latency distribution across multiple requests, and load data. A long span may mostly be waiting on I/O.

### 9.1. Combining with the Module Graph and Actuator

Suppose the module graph has the edge `orders → payments`:

~~~mermaid
flowchart LR
    Orders["orders"] -->|"USES_COMPONENT"| Payments["payments"]
~~~

- **Graph:** `orders` code depends on `payments` via a component; this is a static architectural relationship.
- **Module entry span:** an entry into the `payments` API was observed in the execution flow.
- **HTTP span:** which HTTP request triggered that chain, provided context was propagated and instrumentation is in place.
- **Actuator modulith endpoint:** returns JSON metadata of recognized modules/dependencies, helping verify the deployed build.
- **Event counter:** counts published events; does not indicate which specific module entry method was successfully called.

Thus, the Spring Modulith Documentation & Observability model uses **multiple complementary sources of evidence**. No single source answers every question about architecture and behavior on its own.

## 10. Context Propagation Determines Relationships Between Spans

A module entry span on the request thread can become a child of the current span. However, Java `ThreadLocal` does not automatically transfer across executor threads, and Reactor pipelines have their own `Context`.

~~~text
HTTP thread             Executor thread          Reactor scheduler
    |                         |                         |
    |-- submit task --------->|                         |
    |   (capture context)     |                         |
    |                         |-- restore context       |
    |                         |-- module span           |
    |                         |-- close scope           |
    |                         |                         |
    |-- subscribe pipeline ---------------------------->|
                              Reactor Context ---> module span
~~~

**Some principles:**

- With Spring `ThreadPoolTaskExecutor`, you can attach `ContextPropagatingTaskDecorator` to propagate contexts supported by Micrometer accessors.
- With plain Java executors, `ContextSnapshot` is one way to capture before submitting and restore inside the task; always close the scope to avoid leaking context when worker threads are reused.
- With Reactor, `contextWrite`, `contextCapture`, and proper context propagation configuration help bridge context across scheduler switches. Do not assume every `ThreadLocal` is automatically carried into Reactor.
- With persisted event publications or executions retried after a restart, you need correlation/tracing via event metadata if you want to track relationships across executions.

If two spans of the same operation appear as **two separate traces**, check thread/async boundaries before editing graph-drawing code. Conversely, a trace with the same ID that is missing a module span may be an **instrumentation** issue rather than propagation.

## 11. Module Entry Spans and Custom Observations

Spring Modulith provides automatic module entry observations for **module entry points**. When you need to measure a specific operation inside a module, the application can create a custom observation:

~~~java
package com.example.shop.payments;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class PaymentGatewayClient {

    private final ObservationRegistry registry;

    public PaymentGatewayClient(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void callGateway() {
        Observation.createNotStarted("payment.gateway.call", registry)
            .lowCardinalityKeyValue("gateway", "demo")
            .observe(this::sendRequest);
    }

    private void sendRequest() {
        // Simulate calling the gateway.
    }
}
~~~

When a tracing bridge is installed and the current scope is preserved, the `payment.gateway.call` observation can be exported as a **child span** under the `payments` module entry span. It is **not** a module entry span: its name, timing, and metadata are defined by the application, whereas module entry spans follow the Spring Modulith convention.

The custom observation example uses the tag `gateway=demo` with few distinct values. Do not put order IDs or customer data into low-cardinality tags.

### 11.1. Can Module Span Names or Tags Be Customized?

Spring Modulith provides the `ModulithObservationConvention` extension point to customize conventions for module observations. When standardized span names or tags are needed, you can register a bean implementing that interface:

~~~java
// Extension point illustration only; implementation class depends on
// the project's Spring Modulith interface and version.
@Configuration
class ModuleObservationConfiguration {

    @Bean
    ModulithObservationConvention convention() {
        return new MyModulithObservationConvention();
    }
}
~~~

Note: `MyModulithObservationConvention` in the example is a **placeholder for an application class you implement yourself**, not a built-in class. Before implementing, check the `ModulithObservationConvention` and `ModulithContext` APIs for your exact version. Do not modify interceptor internals directly just to rename spans.

## 12. Common Pitfalls When Module Spans Are Missing

| Symptom | Likely cause to check | How to verify |
| --- | --- | --- |
| HTTP trace present but no `module.*` tags | Modulith observability not added; bean does not belong to an instrumented module API | Check runtime dependencies, module detection, and beans |
| Only `orders` module span visible, `payments` missing | Call does not pass through an instrumented bean proxy, or `payments` is not recognized | Inspect actual bean, module API, and call site |
| No spans appear even though code runs | Missing bridge/exporter, collector down, dropped by sampling | Check Micrometer Tracing config, collector, and sampling |
| Self-calling a method creates no new span | `this.method()` bypasses Spring proxy | Call across proper bean boundaries; do not create spans just to show every private method |
| Listener has a span but in a different trace from the request | Asynchronous execution, after-commit, retry, or lost context on thread switch | Check executor, listener execution timing, and propagation/correlation mechanism |
| `module.invocation-type` is event listener but no event counter seen | Metrics path not configured/published as expected; different signal type | Check event publisher and metrics registry independently |
| Span duration unexpectedly short compared to actual job | Method returns an async object before main work runs | Check execution lifecycle and instrumentation of the reactive/async operation |
| Module names mismatch documentation generated in tests | Runtime and tests use different module detection or different binary/version | Compare startup class, runtime config, and deployed build |
| Logs lack `traceId` while backend has trace | MDC/logging correlation unconfigured or context missing on logging thread | Check tracer, log pattern, scope, and thread |
| Unexpected duplicate spans | Overlapping instrumentation/custom observation layers or caller hits multiple entry points | Open each span by parent/child, method, and instrumentation type |

Do not fix every issue by permanently raising sampling to `1.0`; sampling only captures more traces and does not fix missing interceptors, missing propagation, or version mismatches.

## 13. Lab: Verifying a Module Entry Span

**Prompt:** build a Spring Boot application containing `orders` and `payments`, with a controller calling `OrderService.placeOrder()` and the `payments` module exposing `PaymentApi.authorize()`. Using the illustrative structure from section 6, add Spring Modulith observability along with a tracer/exporter and run a test tracing backend.

Follow these steps in order:

1. **Confirm the graph:** use the Spring Modulith module diagram or `GET /actuator/modulith` (if Actuator is exposed) to confirm module boundaries and the `orders → payments` dependency.
2. **Enable instrumentation:** add `spring-modulith-starter-insight` or a compatible observability dependency; configure an exporter matching your project's Spring Boot version line.
3. **Enable test sampling:** set `management.tracing.sampling.probability=1.0` in the test profile; verify the collector receives spans.
4. **Send a request:** send `POST /orders/ORD-1`; record the request timestamp and HTTP outcome.
5. **Open the trace:** locate the corresponding trace and identify spans with `module.identifier=orders` or `module.identifier=payments` if those entry points are instrumented.
6. **Read metadata:** for each module entry span found, record `module.name`, `module.method`, `module.invocation-type`, `traceId`, `spanId`, parent relationship, and duration.
7. **Control comparison:** temporarily call a plain Java helper in the same class instead of an external module call; explain why it does not necessarily generate a new module entry span. Do not use "no span visible" as proof that the helper did not run.
8. **Extension:** move a call onto an executor without context propagation in a test environment and observe the trace relationship; add appropriate context propagation and compare the results.

Result recording template:

| Observation | Expected example | Conclusion to draw |
| --- | --- | --- |
| Module graph | `orders → payments` | Architectural dependency goes from consumer to provider |
| HTTP span | `POST /orders/{orderId}` | HTTP request is instrumented |
| Module entry span | `module.identifier=payments` | The `payments` module entry point is instrumented and executed |
| Parent/child | `payments` nested under `orders` | Trace context and module entry points are properly linked in this scenario |
| Added executor | Parent relationship lost/kept depending on config | Propagation affects trace relationships across thread switches |

**Completion criteria:** present a real span with all four module tags; explain why the span appears at the module API; distinguish trace results from static dependency edges; identify the boundary where trace context is lost.

## 14. Self-Check Questions

1. If a module appears in `/actuator/modulith`, is it guaranteed to already have a module entry span?
2. Why can a module entry observation exist while the tracing UI shows no span?
3. Does `module.invocation-type=event listener` prove the event was processed successfully?
4. Are two spans with the same `traceId` but different `spanId` values corrupted data?
5. Will `OrderService.placeOrder()` calling `this.validateOrder()` definitely create a new span?
6. Why should you not add the durations of a parent span and child span when analyzing total request time?
7. What should you check if a listener runs asynchronously and its span belongs to a different trace?

**Answer hints:** (1) No, the endpoint shows structure while spans require execution and instrumentation; (2) it may be due to sampling, bridge, exporter, or collector; (3) no, it only indicates invocation type, so check outcome/registry; (4) no, spans in the same trace have their own IDs; (5) no, private/self-invocations usually bypass the interceptor; (6) nested time is double-counted; (7) check the executor, context propagation, time gap, durable events, and correlation/link mechanisms.

## 15. Takeaways

Module entry spans let you observe **where an operation enters a module**, linking module and method names with the tracing context. Spring Modulith achieves this using an interceptor mechanism around Spring components belonging to a module's API; Micrometer Observation and the tracing bridge determine how that information becomes spans on the backend.

In real systems, read **module graph** (recognized architecture), **module entry spans** (executed module entry points), **metrics/event publications** (aggregated signals and event status), and **context propagation** (relationships between operations across thread or process boundaries) together. Only by properly distinguishing these layers of information can you use observability to verify module architecture in Spring Boot.

### References

- [Spring Modulith – Production-ready Features: Observing Application Modules, Module Entry Span](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith – ModuleEntryInterceptor API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/ModuleEntryInterceptor.html).
- [Spring Modulith – ModuleObservabilityBeanPostProcessor API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/ModuleObservabilityBeanPostProcessor.html).
- [Spring Modulith – Observability API package](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/package-summary.html).
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html).
- [Spring Modulith – Appendix: starters/dependencies](https://docs.spring.io/spring-modulith/reference/appendix.html).

> **Version note:** code examples illustrate mechanisms; artifact names, APIs, and exporter configurations may differ between Spring Modulith 1.x/2.x and Spring Boot 3.x/4.x. Always use compatible version sets and consult the reference guide for your running version. This content is STEP 4 learning material; in-depth academic review will be conducted in a separate QA step.
