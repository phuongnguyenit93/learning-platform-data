# Synchronous Traces Across Multiple Modules

## 1. The Problem: A Request Traversing Multiple Application Modules

In a Spring Boot application organized with **Spring Modulith**, an order-processing request might start in the `api` module, enter `order`, call the `payment` module, and continue into `risk` to evaluate the transaction. If those calls execute **synchronously** on the current execution thread, we want to see the entire journey in one trace:

```text
HTTP POST /checkout/{orderId}
  └─ api: CheckoutController.checkout(...)
      └─ order: OrderService.place(...)
          └─ payment: PaymentService.authorize(...)
              └─ risk: RiskService.check(...)
```

In the tracing UI, spans tell us **which module was called, which call was the parent, where wait time accumulated, and at which step an error occurred**. This is a key part of the **Module spans** chapter in **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: using Spring Modulith to document module boundaries and observe interactions across Spring Boot components, then comparing the module graph, Actuator, event metrics, tracing, and context propagation to verify architecture at runtime.

**Objectives after this lesson:**

1. Understand traces, spans, `traceId`, `spanId`, parent–child relationships, and durations during synchronous calls across multiple modules.
2. Know where Spring Modulith can instrument and what is required for module spans to be exported to a backend.
3. Write a synchronous flow across Spring beans in module APIs and read illustrative output in Zipkin.
4. Cross-check a real trace against the static module graph without confusing total duration, child duration, and metrics data.
5. Diagnose missing spans, split traces, or inaccurate results caused by proxies, sampling, tracing config, and thread switches.

## 2. Traces and Spans in Synchronous Calls

A **trace** records the processing of an operation, usually starting from an HTTP request. A trace consists of multiple **spans**; each span represents one segment of work and typically carries:

| Attribute | Meaning | Example |
| --- | --- | --- |
| `traceId` | Shared identifier of spans belonging to the same trace | Same value for HTTP, `order`, `payment`, `risk` |
| `spanId` | Identifier of the current span | Each instrumented call receives its own ID |
| `parentSpanId` | ID of the parent span (if any) | The `payment` span can have the `order` span as parent |
| Start time | Moment the span opened | Upon entering a public method of a module bean |
| Duration | Total lifetime of the span | 250 ms, including synchronous child wait time |
| Attributes/tags | Metadata describing the call | `module.identifier=payment` |
| Status/error | Error data when recorded by instrumentation | Exception thrown during `authorize` |

In the call chain `order.place() → payment.authorize() → risk.check()`, parent–child relationships are normally established via the **current observation/tracing context** on the running thread. When the `payment` span is created inside `order`'s scope, it becomes a child span of `order`; similarly `risk` nests beneath `payment`.

```mermaid
sequenceDiagram
    participant Client as HTTP client
    participant Api as api
    participant Order as order
    participant Payment as payment
    participant Risk as risk
    Client->>Api: POST /checkout/{id}
    activate Api
    Api->>Order: place(id)
    activate Order
    Order->>Payment: authorize(id)
    activate Payment
    Payment->>Risk: check(id)
    activate Risk
    Risk-->>Payment: Result
    deactivate Risk
    Payment-->>Order: Authorized
    deactivate Payment
    Order-->>Api: Order placed
    deactivate Order
    Api-->>Client: 200 OK
    deactivate Api
```

Note: **the sequence above is a synchronous example**. It involves no `@Async`, message broker, reactive pipeline, `CompletableFuture`, or asynchronous `@ApplicationModuleListener`. A synchronous network call can also preserve the parent–child chain if client and server are instrumented and propagate trace context properly, though in this example all modules live in **one application, one JVM**.

## 3. Where Does Spring Modulith Create Module Spans?

Spring Modulith can instrument **Spring components belonging to an application module's public API** by intercepting calls into beans. When appropriate observability infrastructure is present, calls turn into Micrometer observations and can generate **module entry spans** in traces.

Key points to understand:

- Spring Modulith recognizes **application modules** from code/package structure and module rules; the module list does not originate from traces.
- Instrumentation focuses on **calls through Spring beans belonging to a module's API**. It does not automatically attach a span to every Java method, every private method, or every statement inside a module.
- Spring beans managed via AOP/proxies are key interception points. An object instantiated manually with `new` or an internal call via `this.otherMethod()` may bypass the interceptor as expected.
- If a method lives in an internal package and is not exposed as a module API, do not assume it gets its own module span automatically; add manual observations when fine-grained breakdown is needed.

Tags documented by Spring Modulith for **module entry spans**:

| Tag | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the module, e.g., `order` |
| `module.name` | Module name in the model |
| `module.method` | Method executed at the module entry point |
| `module.invocation-type` | Invocation type, such as `bean` or `event listener` |

For a chain of direct bean calls, the invocation type normally falls into the `bean` category. Module tags are metadata for filtering traces and **do not by themselves validate a dependency**. Checking cycles, public APIs, or forbidden dependencies requires the module graph and `ApplicationModules.verify()`.

## 4. Source Code Example: `api → order → payment → risk`

To see multiple modules inside one trace, place each public Spring component in the **root package of its application module**:

```text
com.example.shop
├── ShopApplication.java
├── api/
│   └── CheckoutController.java
├── order/
│   └── OrderService.java
├── payment/
│   └── PaymentService.java
└── risk/
    └── RiskService.java
```

Under default detection rules, the four direct sub-packages under `com.example.shop` form application modules. This is a learning example; business methods are stripped down to focus on the synchronous flow.

### 4.1. `risk` Module: Public Class for Risk Evaluation

```java
// src/main/java/com/example/shop/risk/RiskService.java
package com.example.shop.risk;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class RiskService {

    public void check(UUID orderId) {
        // In practice: verify risk rules or call an engine.
        // Business logic omitted in this example.
    }
}
```

### 4.2. `payment` Module: Calling `risk` Synchronously

```java
// src/main/java/com/example/shop/payment/PaymentService.java
package com.example.shop.payment;

import java.util.UUID;
import com.example.shop.risk.RiskService;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    private final RiskService risk;

    public PaymentService(RiskService risk) {
        this.risk = risk;
    }

    public void authorize(UUID orderId) {
        risk.check(orderId);  // Synchronous: returns only after check() finishes.
        // In practice: call payment gateway and save payment status.
    }
}
```

### 4.3. `order` Module: Calling `payment` Synchronously

```java
// src/main/java/com/example/shop/order/OrderService.java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.payment.PaymentService;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final PaymentService payment;

    public OrderService(PaymentService payment) {
        this.payment = payment;
    }

    public void place(UUID orderId) {
        payment.authorize(orderId);
        // In practice: validate and save the order per designed transaction rules.
    }
}
```

### 4.4. `api` Module: HTTP Endpoint Triggering the Chain

```java
// src/main/java/com/example/shop/api/CheckoutController.java
package com.example.shop.api;

import java.util.UUID;
import com.example.shop.order.OrderService;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/checkout")
public class CheckoutController {

    private final OrderService orders;

    public CheckoutController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/{orderId}")
    public String checkout(@PathVariable UUID orderId) {
        orders.place(orderId);
        return "ok";
    }
}
```

The startup class lives in `com.example.shop.ShopApplication` with `@SpringBootApplication` so Spring Boot scans beans in sub-packages:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

In this example, there are no calls to `new PaymentService(...)` or `new RiskService(...)`: Spring registers and injects the beans, enabling instrumentation to intercept module APIs. Every public method consumed by another module sits in the module's API package; internal methods will not automatically increase module span counts.

**Note on the example:** `check()` is currently a no-op, so real execution time will be tiny. The duration numbers in the following section are strictly **illustrative** to teach reading techniques, not actual measurements of this no-op code.

## 5. Configuring Observability and Tracing to View Spans

Two independent layers must work together:

1. **Spring Modulith instrumentation** creates observations/spans for calls crossing module APIs.
2. **Micrometer Tracing and an exporter** bridge observations to traces and ship them to a backend such as Zipkin or an OTLP receiver.

### 5.1. Sample Dependencies for Spring Boot 4.x

With Gradle Groovy DSL and a **Spring Boot 4.x + Spring Modulith 2.2.x** project, use a compatible BOM version. Example:

```groovy
dependencies {
    implementation platform(
        "org.springframework.modulith:spring-modulith-bom:2.2.0"
    )

    implementation "org.springframework.modulith:spring-modulith-starter-core"

    // Actuator + runtime module observability.
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"

    // Micrometer Tracing via Brave, exporting traces to Zipkin (Boot 4.x).
    implementation "org.springframework.boot:spring-boot-starter-zipkin"
}
```

This example assumes the project **already has** a Spring Boot web starter and Spring Boot dependency management. If no REST starter is present yet, add the web starter matching your Spring Boot branch.

With Spring Boot **3.x**, tracer and exporter wiring differs, typically comprising Actuator, `micrometer-tracing-bridge-otel`, and a suitable exporter (such as OTLP). Never copy the Boot 4.x Zipkin starter dependency verbatim into a Boot 3.x project without checking the matching docs. Similarly, Spring Modulith 1.x used different observability artifact names from some 2.x lines; the matching BOM and version docs are always authoritative.

If you only want Spring Modulith observability without the Insight starter, the 2.2.x line provides `spring-modulith-observability-core` at runtime; however, the Insight starter is convenient when you also want the Actuator module model.

### 5.2. Local Configuration

```yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,metrics"
```

`management.tracing.sampling.probability: 1.0` retains every trace in a test environment, making individual requests easy to find. In high-traffic environments, lower sampling to control cost and volume; Spring Boot's default samples only a fraction of requests. Run the Zipkin backend, ensure the exporter points to the right endpoint, and verify network connectivity.

**There is no standard `/actuator/traces` HTTP endpoint simply from adding the Insight starter.** `/actuator/modulith` exposes the **module model**; traces must be queried in the configured backend, such as the Zipkin UI at `http://localhost:9411`. If not using Zipkin, view traces in your chosen OpenTelemetry/OTLP backend.

## 6. Sending a Request and Reading the Synchronous Trace

Once the application, Zipkin, and exporter are running, send a request:

```powershell
curl.exe -X POST http://localhost:8080/checkout/11111111-1111-1111-1111-111111111111
```

The sample code returns `ok`. In Zipkin, select the service matching `spring.application.name`, find the recent trace, and open the span tree. An **illustrative** view might look like:

```text
TraceId: 9d4f...a8be          Total request time: 320 ms

HTTP POST /checkout/{orderId}             320 ms
└── [api] CheckoutController.checkout     310 ms
    └── [order] OrderService.place         290 ms
        └── [payment] PaymentService.authorize  240 ms
            └── [risk] RiskService.check   185 ms
```

Actual span names and whether the controller gets its own span depend on instrumentation, which components Spring Modulith considers module APIs, and tracing config. What to look for are **module entry spans corresponding to supported bean calls**, sharing one `traceId` with sensible parent–child links.

### 6.1. Parent Includes Child Duration

Suppose `order.place` lasts 290 ms, `payment.authorize` lasts 240 ms, and `risk.check` lasts 185 ms. If the spans nest exactly as drawn, **do not add 290 + 240 + 185** to compute request duration. Parent span durations already include synchronous child wait times.

For a strictly nested chain with no parallel branches:

- Total `order` span time: 290 ms.
- Portion inside `payment` span: 240 ms.
- Remaining time in `order` outside `payment`: roughly **50 ms**.
- Time in `payment` outside `risk`: roughly **55 ms**.

This is an **approximate self-time calculation** when a parent has only one child span under consideration and no significant overlap or uninstrumented gap. If multiple child spans overlap or uninstrumented work occurs, inspect the detailed timeline; simple subtraction can mislead.

```mermaid
gantt
    title Illustrative timeline (milliseconds)
    dateFormat X
    axisFormat %L
    section Request
    HTTP request :0, 320
    section Module spans
    api          :5, 315
    order        :10, 300
    payment      :20, 260
    risk         :35, 220
```

The Gantt chart only illustrates containment and chronological order; tracing tools use actual timestamps and typically render spans as horizontal bars on a shared timeline.

### 6.2. Spans Sharing `traceId` with Distinct `spanId`s

Simulated ID structure example:

| Span | `traceId` | `spanId` | `parentSpanId` |
| --- | --- | --- | --- |
| HTTP request | `T` | `S1` | None / from client |
| `api` | `T` | `S2` | `S1` |
| `order` | `T` | `S3` | `S2` |
| `payment` | `T` | `S4` | `S3` |
| `risk` | `T` | `S5` | `S4` |

`T` and `S1` … `S5` are placeholders, not valid hex IDs from a real tracing system. Parent/child links let us reconstruct the execution path; inspecting logs sharing `traceId` without `spanId`/`parentSpanId` makes nesting order hard to rebuild.

## 7. Verifying the Path Against the Module Graph

A trace tells you **what happened** during an observed request. The **module graph** tells you the dependency structure discovered from code and helps assess whether that call matches the design.

For this example, expected static dependencies:

```mermaid
flowchart LR
    A["api"] --> B["order"]
    B --> C["payment"]
    C --> D["risk"]
```

In a JUnit 5 architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {
    @Test
    void verifiesApplicationModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If the Insight starter and Modulith Actuator are enabled, `GET /actuator/modulith` exposes the module model with static dependencies. You can compare the module list (`api`, `order`, `payment`, `risk`) and dependency directions against traces. Never force JSON into an assumed fixed schema; inspect the actual response of your version.

**Seeing `order → payment` in a trace does not prove all architectural rules hold.** Conversely, seeing an edge in the module graph that does not appear in a specific request's trace may simply mean that branch did not execute or spans were not captured. Combine both sources for design and operational evidence.

## 8. Scenarios Requiring Attention

### 8.1. Two Sequential Child Calls Are Siblings, Not Nested

Suppose `order.place()` calls `payment.authorize()` and then `inventory.reserve()`, both synchronously:

```java
public void place(UUID orderId) {
    payment.authorize(orderId);
    inventory.reserve(orderId);
}
```

Both `payment` and `inventory` spans share `order` as their parent—**`payment` is not the parent of `inventory`**:

```text
order.place()
├── payment.authorize()
└── inventory.reserve()
```

On the timeline, the two child spans appear one after the other. This distinguishes **sequential calls** from **nested calls**; sharing the same `traceId` does not mean every span lines up in one straight parent–child chain.

### 8.2. Internal Calls Do Not Necessarily Create New Module Spans

```java
public void place(UUID orderId) {
    validateOrder(orderId); // Internal method in the same bean.
    payment.authorize(orderId);
}

private void validateOrder(UUID orderId) {
    // ...
}
```

`validateOrder()` does not necessarily create a span. Spring Modulith observes **module API entry points**, without promising a complete Java stack trace. To measure validation time, add a manual Micrometer `Observation` or an appropriate timer; avoid duplicating instrumentation on module boundaries that already produce spans.

Similarly, `this.somePublicMethod()` is **self-invocation** within the same bean and usually bypasses Spring AOP proxies; instantiating `new PaymentService(...)` outside the container also bypasses bean instrumentation. When a module span is missing, check whether the call goes through a Spring-managed proxy first.

### 8.3. When an Error Occurs Mid-Synchronous Chain

If `risk.check()` throws an exception, synchronous calls can cause `payment.authorize()`, `order.place()`, and the HTTP endpoint to fail as well. Traces may record error status or exception attributes depending on instrumentation and application error handling.

Never assume **every ancestor span** is automatically marked as an error just because a child span failed; an upstream layer may catch the exception and recover via a fallback. Inspect timestamps, error tags, span events, and HTTP status before drawing conclusions.

### 8.4. Synchronous Within One JVM Differs from Synchronous Over HTTP

Bean calls between application modules inside the same JVM normally rely on the active thread's **current tracing context**; no network headers are involved. If a module actually calls a **remote service** over HTTP, that introduces a process boundary. For traces to continue across processes, HTTP client/server instrumentation and header propagation (such as W3C `traceparent`) are required.

In Spring Boot, use an auto-configured `RestClient.Builder` or `WebClient.Builder` for automatic propagation; manually constructed HTTP clients may lack instrumentation. That is a different problem from simply injecting a Spring bean from a module in the same application.

## 9. Why Are Spans Missing or Splitting Across Multiple Traces?

| Symptom | Possibilities to check | How to verify |
| --- | --- | --- |
| No trace for HTTP request | Tracer/exporter/backend unconfigured, sampling dropped trace, wrong service/time range | Check tracing dependencies, exporter URL, Zipkin, logs, and sampling |
| HTTP span exists, no module spans | Missing Modulith observability runtime, bean not in module API, call bypassed proxy | Check Insight starter, packages, Spring beans, and call path |
| `order` present but `payment` missing | Payment method skipped on this branch; manual instantiation; self-invocation; uninstrumented method | Add temporary log/test in `payment`, verify Spring injection and API boundary |
| All module spans are separate root spans | Tracing context not maintained; observation scopes detached | Check context, threads, custom instrumentation, and propagator |
| Trace misses `risk` while business ran | Missing `risk` entry instrumentation or trace data dropped/lost | Verify bean/module, sampling, exporter, and backend |
| Spans share `traceId` but timeline looks inverted or stretched | Async execution, clock skew across hosts, or broken nested scope | Compare timestamps, threads, topology, and span parents |
| Nearly duplicate spans appear | Manual observation placed right on top of an already-instrumented module entry | Check custom instrumentation, `@Observed`, and default spans |
| Trace disappears after adding `@Async` | Context not propagated across executor or switched to another task | Check `ContextPropagatingTaskDecorator` / Micrometer Context Propagation |

A short diagnostic flow:

```mermaid
flowchart TD
    A["Missing module span"] --> B{"HTTP trace present?"}
    B -- "No" --> C["Tracer / exporter / backend / sampling"]
    B -- "Yes" --> D{"Module present in /actuator/modulith?"}
    D -- "No" --> E["Package root / module detection"]
    D -- "Yes" --> F{"API bean exists and is called?"}
    F -- "No" --> G["Component scan / runtime branch"]
    F -- "Yes" --> H{"Passes Spring proxy and keeps context?"}
    H -- "No" --> I["Fix self-invocation / manual new / thread switch"]
    H -- "Yes" --> J["Check observability dependency, sampling, and exporter"]
```

### Context Propagation: Limits of "Synchronous"

Within one synchronous call path, the active span naturally follows the **scope**. Yet if code shifts to `@Async`, `CompletableFuture.supplyAsync()`, a separate executor, Kafka, or an after-commit listener, span links can break unless context is propagated. Use Spring/Micrometer Context Propagation mechanisms suitable for your executor/transport and verify with real traces.

**Never manually force the same `traceId` and assume all spans have valid parent–child links.** Correctness requires proper context, parent spans, and execution timing. A genuinely decoupled background task may belong in its own trace or use a span link instead of faking a parent relationship.

## 10. Combining with Metrics and Logs for Performance Diagnosis

| Data | What is it for? | Limitation |
| --- | --- | --- |
| Module spans/traces | Inspect execution path of **one specific transaction** and each module call's duration | Sampling may omit traces; one trace does not represent the whole system |
| HTTP metrics / business timers | Measure throughput, error rates, and latency distributions across many transactions | Does not show the exact internal path of a single request |
| Spring Modulith event metrics | Count **published** domain events | Does not prove listeners processed them successfully |
| Logs with `traceId` / `spanId` | Link error/audit logs to requests and spans | Requires log correlation and proper context propagation |
| Module graph / Modulith Actuator | View **static** dependencies and module boundaries | Does not tell which calls actually executed in a request |

Example: the HTTP dashboard shows p95 `POST /checkout` jumped from 300 ms to 900 ms after a deployment (**hypothetical numbers**). Pick a slow trace and notice `payment.authorize` accounts for almost all of `order.place`. That justifies investigating `payment` and its dependencies. Still, to confirm an optimization worked, inspect **metrics over a sufficiently large sample of requests**, not one odd or fast trace.

When using Micrometer Tracing, Spring Boot normally configures log correlation with trace ID/span ID. You can filter logs by the request's `traceId` and match them with spans in Zipkin. Avoid putting transaction IDs, payment data, or personal info into metric tags or unnecessary trace attributes; metric cardinality explodes if a per-request UUID is attached.

## 11. Verified Hands-On Exercise

Follow these steps in order to avoid jumping to wrong conclusions from a single data source:

1. **Architecture:** maintain `api → order → payment → risk`; run `ApplicationModules.of(ShopApplication.class).verify()` and inspect `/actuator/modulith`.
2. **Beans:** verify `OrderService`, `PaymentService`, and `RiskService` are Spring-managed via component scan (you can check `/actuator/beans` if exposed and authorized).
3. **Instrument:** add the Insight starter and a tracing exporter matching your Spring Boot version; start Zipkin or your chosen backend.
4. **Trace:** set sampling to `1.0` only in the learning environment, call `POST /checkout/{orderId}`, find the trace, and verify shared `traceId`, distinct `spanId`s, and sensible parents.
5. **Timing math:** select three nested spans, record parent/child durations, and avoid double-counting nested durations.
6. **Try another branch:** edit `order.place()` to call `payment` then `inventory` sequentially; verify both child spans appear as **siblings** in the trace.
7. **Simulate failure:** make `risk.check()` throw an intentional exception in the test environment; inspect HTTP status, span errors, and logs by `traceId`.
8. **Try a non-proxied point:** add `private validate()` or self-invocation; compare the method call stack against module spans. Only add custom observations when real detail is needed.

Self-assessment checklist:

- [ ] Understand the relationship between `traceId`, `spanId`, and `parentSpanId` in synchronous calls.
- [ ] Know that Spring Modulith instruments entry points of Spring components in **module APIs**, not automatically every method.
- [ ] Captured a trace containing the chain of module spans matching the executed flow.
- [ ] Can read `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`.
- [ ] Avoided double-counting parent and child durations.
- [ ] Distinguished a **nested** call from two sequential **sibling** calls.
- [ ] Cross-checked traces against the static graph and ran architectural boundary checks separately.
- [ ] Know how to diagnose missing spans caused by component scan, Spring proxies, sampling, exporters, and context propagation.
- [ ] Avoided judging overall system performance from a single trace.

## 12. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, module entry point instrumentation, and the four module entry span tags.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, public APIs, and dependency rules.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, sampling, Zipkin/OTLP exporters, log correlation, and propagation.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): Observation, instrumentation, and tracing.
- [Spring Framework — AOP Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html): Spring proxy limitations, including self-invocation.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing endpoints.
