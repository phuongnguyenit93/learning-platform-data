# Scope of Automatic Observation Creation

> **Chapter:** Enable Observability  
> **Context:** Using Spring Modulith to understand application module boundaries and observe interactions across parts of a Spring Boot application. The focus of this lesson is identifying **which execution points automatically get an observation**, the conditions to make them visible, and caveats when interpreting traces.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **observation**, **span**, **metric**, and **module graph**, avoiding confusing one concept with another.
2. Explain how Spring Modulith selects **application module entry points** to observe, including Spring beans in a module's API and supported event listeners.
3. Classify which calls normally receive a module entry observation, which require additional instrumentation, and when nothing can be concluded merely from a missing span.
4. Configure the minimal toolset to view Modulith observability data and confirm the outcome with a live run.
5. Interpret the limits of AOP/proxies, sampling, async context propagation, event metrics, and transactions when observing architecture.

## 1. What Is an Observation?

In the Spring Boot ecosystem, **Micrometer Observation** is a model for recording an operation with a start, an end, a context, and metadata. An observation can be processed by multiple observation handlers to produce data for both measurement and tracing.

For example, when `orders` calls `payments`'s API, we want to know:

- Which module was just entered?
- Which method received the call?
- Was it a regular bean call or an event listener execution?
- How long did the operation take, and did it fail?
- Does this operation correlate with an HTTP request or some asynchronous work?

Spring Modulith adds **application module semantics** to the observation mechanism. Micrometer together with a tracer/exporter can turn those observations into spans in a tracing system.

| Concept | Function | Example |
| --- | --- | --- |
| Observation | Wraps an operation and its metadata inside the application | Observation when calling `payments.PaymentService.pay()` |
| Span | A timed segment of work with trace context and trace relationships | Span with tag `module.identifier=payments` |
| Trace | A group of linked spans within a single execution | HTTP request → `orders` → `payments` |
| Metric | Time-aggregated numerical value, typically with low-variance tags | Published event counter |
| Module graph | Static structural/dependency model of application modules | `orders → payments` with `USES_COMPONENT` |

**Do not equate an observation with a span.** An observation can be validly created and closed without producing a span in a trace backend because there is no tracer bridge, exporter, or backend, or because sampling dropped that execution.

Conversely, an HTTP span from Spring MVC/WebFlux is not automatically a Spring Modulith module entry span. They originate from different instrumentation and carry different metadata, even though both can appear in the same trace.

## 2. Which Components Do the Work?

Spring Modulith is not a trace storage system. It identifies module boundaries and adds instrumentation to specific qualifying interaction points. The observability pipeline typically involves:

```mermaid
flowchart LR
    A["Spring-managed bean<br/>or event listener"] --> B["Spring Modulith<br/>observability instrumentation"]
    B --> C["Micrometer ObservationRegistry"]
    C --> D["Observation handlers"]
    D --> E["Micrometer Tracing<br/>OTel or Brave bridge"]
    E --> F["Exporter / reporter"]
    F --> G["Collector or trace backend"]
```

Roles:

1. **Spring Modulith:** identifies application modules and qualifying entry points to attach observations carrying module metadata.
2. **Micrometer ObservationRegistry:** manages observations and notifies configured handlers.
3. **Micrometer Tracing:** maps observations to spans when a tracer is installed and integrated.
4. **OpenTelemetry/Brave:** manages trace context, spans, and context propagation mechanisms.
5. **Exporter/backend:** delivers data to Zipkin, Tempo, Jaeger, or a compatible receiver.

Having `/actuator/modulith` only proves the module model endpoint is available. It **does not prove** traces were exported. Likewise, seeing an HTTP span in the backend does not mean Modulith is creating module entry observations.

## 3. Module Boundaries Determine Observation Scope

### 3.1. An Application Module Is Not Every Single Spring Bean

Under Spring Modulith's common package convention, direct packages beneath the application's root package form application modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java             # orders module API
│   ├── OrderPlaced.java              # Public event
│   └── internal
│       └── OrderValidator.java       # Internal component
├── payments
│   ├── PaymentService.java           # payments module API
│   └── internal
│       └── RiskEvaluator.java        # Internal component
└── inventory
    └── internal
        └── OnOrderPlaced.java        # Event listener
```

Normally, types in a module's root package such as `com.example.shop.payments` are treated as public API; subpackages such as `payments.internal` are private implementation. Applications can also use `@NamedInterface` or custom module configuration, so inspect the **actual module model** rather than guessing solely from one package path.

Spring Modulith's automatic observation scope focuses on **module entry points recognized by instrumentation**, typically:

- Calls to Spring beans belonging to an **application module's exposed API**.
- Execution of **application module event listeners** supported by the observability mechanism.

This is an architectural observation scope, **not an automatic profiler attaching spans to every Java method across the entire project**.

### 3.2. Practical Rules for Predicting Observations

| Scenario | Expectation for module entry observation | Reason |
| --- | --- | --- |
| Module `orders` calls a method on an exposed API Spring bean in `payments` | **Usually present**, when the call goes through the instrumented path | The module's API entry point is observed by Modulith. |
| An HTTP controller calls an API Spring bean in another module | **Usually present** for the API bean; the HTTP request span is a separate signal | Modulith measures module entry; the web framework measures the HTTP request. |
| A bean inside a module calls an internal bean of the same module | **No automatic per-call module span by default** | The system targets module interaction points, not every internal call. |
| A method calls `this.otherMethod()` on the same object | **Do not expect a separate AOP observation** | Self-invocation normally bypasses the Spring proxy. |
| Calling a method on an object created via `new`, not managed by Spring | **Not guaranteed** | Proxy/bean post-processing mechanisms do not apply as they do for Spring beans. |
| A Spring-managed listener handles an event from another module | **Can have a module listener observation**, depending on listener type and version | Modulith can observe module event-handling entry points. |
| `private` methods, Java utility/static methods | **Not automatically measured just for living inside a module** | Not an instrumented Spring bean entry point. |
| SQL queries inside `payments.internal` | **No automatic SQL spans from Modulith** | Requires corresponding datasource/JDBC instrumentation to see SQL. |
| An HTTP client calls an external service | **No automatic HTTP client spans from Modulith** | That is the job of HTTP/Micrometer instrumentation or an agent. |
| Work moves to another thread | An observation may be created, yet **trace linkage can break** | Trace context must be propagated across executors/schedulers. |

Words like "usually" and "can" in the table above are intentional: exact results depend on the Spring Modulith version, module structure, proxy/bean type, invocation style, and observability setup. Checking actual traces and library versions is the final authority.

### 3.3. API Exposure Scope Shapes Observability

Compare two designs:

```text
Design A
orders.OrderService
    -> payments.PaymentService (API bean)
        -> payments.internal.RiskEvaluator

Design B
orders.OrderService
    -> payments.internal.RiskEvaluator (internal bean)
```

Design A keeps boundaries and module APIs clear: `orders` depends on the public surface of `payments`. Modulith has a meaningful entry point to observe.

Design B makes `orders` access `payments`'s internal implementation directly; this may also be an **architectural boundary violation** if the internal package is not exposed. Do not use "missing span" as a reason to tolerate this access pattern. Use `ApplicationModules.verify()` to verify dependency rules.

## 4. Example: Bean Call Across a Module API

Suppose `payments` exposes a bean for processing payments:

```java
// com.example.shop.payments.PaymentService
package com.example.shop.payments;

import com.example.shop.payments.internal.RiskEvaluator;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    private final RiskEvaluator riskEvaluator;

    public PaymentService(RiskEvaluator riskEvaluator) {
        this.riskEvaluator = riskEvaluator;
    }

    public boolean pay(UUID orderId) {
        return riskEvaluator.isAllowed(orderId);
    }
}
```

```java
// com.example.shop.payments.internal.RiskEvaluator
package com.example.shop.payments.internal;

import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
public class RiskEvaluator {

    public boolean isAllowed(UUID orderId) {
        // Illustrative logic; real applications require their own rules and data sources.
        return orderId != null;
    }
}
```

Module `orders` uses the `PaymentService` API:

```java
// com.example.shop.orders.OrderService
package com.example.shop.orders;

import com.example.shop.payments.PaymentService;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final PaymentService payments;

    public OrderService(PaymentService payments) {
        this.payments = payments;
    }

    public boolean checkout(UUID orderId) {
        return payments.pay(orderId);
    }
}
```

During a run of `OrderService.checkout()`:

1. `orders` calls `payments.PaymentService.pay()` through the Spring-managed bean.
2. Modulith can create an observation for the **public entry point** of `payments`, with metadata about the module/method/invocation type.
3. `PaymentService` calls `payments.internal.RiskEvaluator.isAllowed()`. This is internal processing within the same module, so it does not generate an independent **module entry observation** per call by default.

An illustrative trace:

```text
HTTP POST /orders/{id}/checkout         # Web instrumentation
└── orders.OrderService.checkout         # Module span if the entry point is instrumented
    └── payments.PaymentService.pay      # Modulith module entry span
        module.identifier = payments
        module.invocation-type = bean
        module.method = PaymentService.pay(..)
        # No extra span required for RiskEvaluator.isAllowed()
```

This is a conceptual view, **not fixed span names and hierarchy**. For instance, if `OrderService.checkout()` were only invoked along an internal non-proxied path, its own span might differ from expectations. Always inspect live traces from your running library version.

### What Can Be Concluded When Seeing a Span in `payments`?

If `module.identifier=payments` appears with method `PaymentService.pay()`, you know that module's entry point was instrumented and executed in the captured trace. To conclude **who called it** and **why**, inspect the parent span/context, business logs, and corresponding code paths. The module tag alone does not necessarily prove the caller came from another module, since an API entry point can be reached through other paths as well.

## 5. How Are Event Listeners Observed?

Event-based communication is commonly used in Spring Modulith to reduce direct coupling from publishers to reacting modules.

In `orders`, define a public event:

```java
// com.example.shop.orders.OrderPlaced
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

In `inventory`, add a listener:

```java
// com.example.shop.inventory.internal.OnOrderPlaced
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderPlaced {

    @ApplicationModuleListener
    void reserve(OrderPlaced event) {
        // Simplified example: update inventory for orderId.
        // Idempotent handling is required if the event is replayed.
    }
}
```

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for transactional-phase, asynchronous event listeners running in a new transaction. Such a listener can serve as an observed module entry point even though the class sits in `inventory.internal`, because **event-driven interactions** are recognized by instrumentation separately from API bean calls.

Distinctions to keep clear:

| Artifact | Meaning |
| --- | --- |
| Listener observation/span | The listener entered an instrumented execution path. |
| Tag `module.invocation-type=event listener` | Indicates a listener interaction type, distinct from a direct bean call. |
| Counter `module.events.published` | An event was published according to the meter; does not say the listener finished. |
| Completed publication in Event Publication Registry | Provides additional delivery/processing progress via the registry mechanism, if enabled. |
| Updated inventory data | Business evidence needed to conclude the final outcome. |

Events **do not automatically mean asynchronous**. A plain `@EventListener` can execute synchronously on the publishing thread; `@TransactionalEventListener` follows transaction-phase semantics. Annotations plus executor/transaction configuration govern timing, execution mode, and error handling.

If an event is published inside a transaction that rolls back before commit, an `AFTER_COMMIT` listener may not run. In that case, seeing no listener span aligns with business behavior rather than indicating an instrumentation failure.

## 6. Module Entry Metadata: What Is Attached to Observations/Spans

When tracing is enabled, Spring Modulith can attach key metadata describing the module entry point:

| Tag | Question Answered | Illustrative Example |
| --- | --- | --- |
| `module.identifier` | Which application module is being entered? | `payments` |
| `module.name` | What is the display name of the module? | `Payments` |
| `module.method` | Which method is being observed? | `PaymentService.pay(..)` |
| `module.invocation-type` | What kind of entry point is it? | `bean` or `event listener` |

In a trace backend, exact display names or labels can vary across versions or semantic-convention mappings. Prioritize checking **actual emitted tags** before building permanent dashboards and filters.

The metadata above describes the **point of entry into a module**. It does not inherently include the full call graph, SQL statements, business IDs, per-method stack traces, or event contracts. To obtain those details, add appropriate instrumentation/logging while safeguarding sensitive data.

### 6.1. Static Dependencies and Runtime Invocations Are Two Axes

```mermaid
flowchart LR
    O["orders"] -->|"USES_COMPONENT: calls bean"| P["payments"]
    I["inventory"] -->|"EVENT_LISTENER: consumes OrderPlaced"| O
    O -.->|"OrderPlaced event runtime"| I
```

- `USES_COMPONENT` and `EVENT_LISTENER` are **architectural dependency types** in the module graph.
- `bean` and `event listener` are **invocation types** in module entry metadata.
- The dependency direction `inventory → orders` can be opposite to the runtime event flow `orders → inventory`.

Read `/actuator/modulith` to see the **model**, and read traces to see **a sampled execution path**. Both sources must be combined to validate design correctness while the system operates.

## 7. Conditions for Observations to Actually Appear in Traces

### 7.1. Enabling Modulith Observability

If the project already manages Spring Modulith versions via a compatible BOM, you can use:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

The Insight starter brings in Actuator and observability integration. Module observability can also be declared independently via `spring-modulith-observability-core` when separate configuration is needed. Exact artifacts and versions must match your Spring Boot/Spring Modulith line.

To export traces to a backend, add a matching tracer bridge and exporter/reporter. Example for **Spring Boot 3.5** with OpenTelemetry and OTLP HTTP:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

```yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0    # Intended for learning/testing only.
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
```

This assumes an OTLP HTTP collector/backend is listening at that address. Inside Docker or Kubernetes, `localhost` refers to the current container/pod; replace it with the real service address if the collector runs separately.

**Version note:** Spring Boot 4.x uses different tracing starters and export property paths than Boot 3.x; the Boot 3.5 example above should not be copied verbatim to Boot 4. For Boot 4, follow Boot 4's tracing documentation alongside a compatible Spring Modulith release.

### 7.2. Chain of Conditions to Verify

```mermaid
flowchart TD
    S["A method or listener executes"] --> M{"Is it a module entry point<br/>instrumented by Modulith?"}
    M -->|No| N["No module entry observation by default"]
    M -->|Yes| O["Observation is created"]
    O --> H{"Handler / tracer bridge present?"}
    H -->|No| Q["May not create a span to export"]
    H -->|Yes| P{"Is the span sampled?"}
    P -->|No| X["Not visible in backend"]
    P -->|Yes| E{"Are exporter and backend working?"}
    E -->|No| U["Span does not appear in UI"]
    E -->|Yes| Y["Look up span and module tags in trace UI"]
```

This is a logical diagnostic model; it does not imply every handler always creates a span or metric with identical names. Depending on the integration, one observation can emit multiple signals; verify with real instrumentation and registries.

### 7.3. Sampling Does Not Alter Module Boundaries

`management.tracing.sampling.probability` controls trace sampling probability. For example:

- `1.0`: convenient in learning environments because it aims to retain all eligible traces.
- `0.1`: only a fraction of traces are sampled.

When a run is missing from the backend, check sampling before claiming a module is uninstrumented. At the same time, trace sampling does not mean module structure or method execution changed.

## 8. Limits of Proxies and Calls in a Spring Application

Module observability typically relies on instrumentation attached to Spring-managed components. Watch out for the following cases:

### 8.1. Self-Invocation

```java
@Service
public class PaymentService {

    public void process() {
        validate();   // this.validate(): bypasses the outer Spring proxy
    }

    public void validate() {
        // ...
    }
}
```

When `process()` is invoked through the proxy, the entry into `process()` can be observed. However, calling `validate()` from within the same object is a self-invocation, so it does not automatically create **a** new AOP observation for `validate()`.

This does not mean `validate()` skipped execution. If you want to measure it separately, use supported instrumentation or manual observations.

### 8.2. Objects Not Managed by Spring

```java
RiskEvaluator evaluator = new RiskEvaluator();
evaluator.isAllowed(orderId);
```

This object is instantiated directly; merely belonging to a module package is not enough for every call on it to appear automatically in traces. To observe module entry via the bean mechanism, the object must participate in Spring's corresponding management and instrumentation path.

### 8.3. Public Interfaces and Internal Implementation Classes

A module can expose an interface in its API package while placing the implementation in an `internal` package. This is valid design, yet which methods get instrumented still depends on API detection and bean type/proxy behavior in the running release. Do not infer purely from the implementation file's location that a module entry span is guaranteed to exist or guaranteed to be absent. Confirm via traces and module metadata.

### 8.4. Final Methods, Private Methods, and AOP

AOP proxies generally cannot intercept calls such as `private` methods, `final` methods (under corresponding proxy mechanisms), or calls through `this`. This is especially relevant when learners try to turn every method into an observation point. Spring Modulith makes no such promise.

## 9. Creating Manual Observations for Work Inside a Module

When you want to observe an internal step of business value, you can use the Micrometer Observation API. The example below illustrates **adding deliberate measurement**, not an automatic Spring Modulith feature.

```java
package com.example.shop.payments.internal;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
public class RiskCheck {

    private final ObservationRegistry registry;
    private final RiskEvaluator evaluator;

    public RiskCheck(ObservationRegistry registry, RiskEvaluator evaluator) {
        this.registry = registry;
        this.evaluator = evaluator;
    }

    public boolean check(UUID orderId) {
        return Observation.createNotStarted("payments.risk.check", registry)
                .lowCardinalityKeyValue("operation", "risk-check")
                .observe(() -> evaluator.isAllowed(orderId));
    }
}
```

In this example, Micrometer Observation opens a scope when the supplier runs and closes it upon completion; handlers decide which signals to emit. `RiskCheck.check()` does not need to be part of a module API to use manual observations.

Points to note:

- **Consistent observation naming:** use stable operation names, e.g., `payments.risk.check`.
- **Low-cardinality tags:** `operation=risk-check` fits metric tags; avoid putting `orderId`, email, or access tokens into low-cardinality tags.
- **Avoid duplicate measurement:** if a method is already instrumented, adding `@Observed` or manual observations can produce nested duplicate spans. Only do so when the extra granularity genuinely helps.
- **Separation of responsibilities:** manual observations do not alter the module graph and do not turn an internal class into a public API.

`@Observed` is an alternative for intentional instrumentation, but requires an appropriate Aspect/configuration to process the annotation. Putting the annotation on a method without verifying integration is not proof the method is being measured.

## 10. Async and Context Propagation: Two Separate Questions

Suppose `orders` publishes `OrderPlaced` and `inventory` handles it via `@ApplicationModuleListener`:

```mermaid
sequenceDiagram
    participant H as HTTP request
    participant O as orders
    participant E as Event dispatcher
    participant I as inventory listener
    H->>O: checkout()
    O->>E: publishEvent(OrderPlaced)
    Note over O,E: Order transaction commits
    E-->>I: async dispatch after commit
    I->>I: reserve()
```

There are two independent questions here:

1. **Is the listener instrumented?** If so, Modulith can create an observation when listener execution begins.
2. **Does the listener's observation link back to the same trace?** That depends on **trace context propagation** across the dispatch/executor mechanism.

The listener's observation can still show up in a new trace if context is not carried across threads; this differs from the listener never being called at all. Furthermore, trace context is not transaction context: a listener running in a new transaction does not mean it shares the pre-commit transaction.

For applications using custom executors, check Micrometer Context Propagation support and configure task decorators/executors according to your Spring Boot version. Example on Spring Boot 3.x:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class ObservationAsyncConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

The decorator must be applied to the **actual executor being used**. When configuring a custom `ThreadPoolTaskExecutor` or another executor, merely registering a decorator bean does not guarantee every custom thread pool receives context.

Beyond trace IDs, systems can use a **business correlation ID** such as `orderId` to link multiple retries of the same business flow. Include that ID in necessary events/logs while managing sensitive data; do not use high-cardinality IDs as metric tags.

## 11. How to Verify the Scope of Automatic Observation

An experiment you can run on the sample application:

### Step 1: Confirm Module Boundaries

If Modulith Actuator is enabled:

```http
GET /actuator/modulith
```

Find `orders`, `payments`, and `inventory`; compare `basePackage` and `dependencies`. In the example, `orders` depends on `payments` via component, while `inventory` depends on an event type from `orders`.

### Step 2: Trigger a Call Crossing a Module API

Invoke a business endpoint leading to `OrderService.checkout()` and then `PaymentService.pay()`. Use a test `orderId` to cross-check business logs.

### Step 3: Inspect Spans and Tags

In the tracing backend, locate the `shop-modulith` service per your configured name, then search for `module.identifier=payments` and `module.invocation-type=bean`. Review duration, outcome, and span relationships. If missing, check:

1. Did the call actually pass through a Spring-managed API bean?
2. Is Modulith observability configured and initialized?
3. Are the tracer bridge, exporter, and backend ready?
4. Did sampling exclude the request from traces?

### Step 4: Observe an Internal Call

Compare against `payments.internal.RiskEvaluator.isAllowed()`. Do not expect a dedicated module entry span for every helper invocation. If you need separate timing, add a manual observation as in section 9 and compare traces before and after.

### Step 5: Publish an Event and Follow the Listener

Test a committed transaction and the `inventory` listener. Look for the listener's `module.invocation-type`. If the listener has a span with a different `traceId` from the request, check propagation. If there is no span, verify **whether the listener ran** using logs/business state before debugging instrumentation.

### Step 6: Cross-Check Metrics and Business Outcomes

Check the `module.events.published` counter (if a metric registry is configured). An incremented counter indicates the event was published according to the meter; you still need logs, stored state, and the Event Publication Registry (if present) to conclude the listener finished.

**Expected lab outcome:** You can clearly state **which module entry points are measured**, **which internal methods do not automatically get separate module spans**, and **the risks of misreading missing traces**.

## 12. Diagnostic Table When Expected Observations Are Missing

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| `/actuator/modulith` works, no module spans | Architecture endpoint works, but tracer bridge/exporter is missing or no instrumented call occurred | Check dependencies, tracing config, and actual call path. |
| HTTP span exists, no `module.identifier` tag | HTTP is instrumented, module entry observability is not enabled or no qualifying entry point was hit | Check Spring Modulith Insight starter, bean/module API, and version. |
| Internal bean has no span | Instrumentation targets module entry points, not every helper | Add deliberate observation if fine-grained measurement is needed. |
| Method `this.validate()` has no separate span | Self-invocation bypasses the proxy | Inspect call graph, verify AOP boundary; do not treat this as a skipped call. |
| Listener does not appear after rollback | Transaction did not commit, so `AFTER_COMMIT` listener did not run | Check transaction phase and event publish/receive logs. |
| Listener appears with a new `traceId` | Context not propagated across executor or async processor | Check task decorator, executor, and tracing context propagation. |
| Only some requests have traces | Sampling, exporter batching, or backend infrastructure | Use 100% sampling in the lab; check export and flush timing. |
| Event counter increments, yet no listener success | Publishing differs from delivery/commit | Cross-check Event Publication Registry, transactions, retries, and live data. |
| Duplicate spans appear for the same method | Multiple instrumentation layers, `@Observed`, or an agent measuring the same point | Audit Spring instrumentation, agents, and manual observations to avoid overlap. |
| Module structure changed, yet traces look the same | Source changes did not necessarily alter the tested request | Run `ApplicationModules.verify()`, compare module graph, and test multiple scenarios. |

## 13. Misconceptions to Avoid

**"Enabling the Insight starter guarantees traces will appear."** The Insight starter enables module observability capabilities, while UI trace visibility still depends on the tracer, exporter, backend configuration, and sampling.

**"If a module has 20 beans, every request will show spans for all 20."** Module observation focuses on instrumented interaction points. Some beans are never called; some internal calls fall outside automatic scope.

**"Every cross-module call is proven solely by a module tag."** Tags identify the module entry point; proving the caller and business path also requires span hierarchy, logs, and source code. Observations can be triggered by multiple caller types.

**"Seeing `EVENT_LISTENER` in the graph means the event was received."** The graph only describes dependencies at the architectural level; whether an event runs still depends on publishing, transactions, dispatch, errors, and listener configuration.

**"Not seeing the listener in the same trace means the listener failed."** Async tasks can start a new trace when context is lost. You must check the listener's execution status separately.

**"If a span exists, the business logic succeeded."** A span does not replace verifying side effects such as transferring funds, updating stock, or sending notifications. Check exceptions, status, and actual data.

**"Automatic observation equals full distributed tracing."** Module spans are only one piece. Following HTTP, JDBC, messaging, and external services requires specialized instrumentation for each infrastructure layer.

## 14. Self-Check Exercises

**Exercise 1 — Classifying Scope**

Given three calls: (A) `orders.OrderService` calls `payments.PaymentService.pay()` via a bean; (B) `PaymentService.pay()` calls `payments.internal.RiskEvaluator.isAllowed()`; (C) `PaymentService.process()` calls `this.validate()`. Which call is the clearest candidate for automatic module entry observation?

**Exercise 2 — Distinguishing Signals**

You open `/actuator/modulith` and see `inventory → orders` with type `EVENT_LISTENER`. The publish counter increments 10 times, yet the trace backend shows no listener spans. Name at least three possibilities that cannot be ruled out.

**Exercise 3 — Detached Trace**

`OrderService` and `PaymentService` share one trace, whereas `OnOrderPlaced.reserve()` has a different `traceId`. Can you conclude the listener is not instrumented by Modulith? List the next verification steps.

**Exercise 4 — Adding Measurement**

The development team wants to measure internal risk-evaluation duration separately while preserving `payments`'s API boundary. Which approach makes more sense: promoting `RiskEvaluator` to the public API just to get a span, or adding a deliberate observation?

### Answer Hints

1. **A** is the clear candidate: it enters an API Spring bean of another module. **B** is an internal helper and **C** is a self-invocation; they do not automatically get separate per-call module spans.
2. The listener may not have run (rollback, dispatch condition), may have run uninstrumented, its span may have been dropped by sampling, the exporter may be failing, or async context created a separate trace. Cross-check business state, logs, registry, sampling, and configuration.
3. **No.** A different `traceId` can result from missing context propagation across an executor. Inspect the listener's span/tags, logs, task decorator, and actual trace propagation.
4. **Add a deliberate observation** for the internal operation using low-cardinality tags; do not open up an API merely to satisfy an observability need.

## 15. Summary

- Spring Modulith's automatic observation scope is designed around **application module entry points** and **qualifying listeners**, rather than every Java method.
- An observation is a measured unit of work; spans/traces are one way to consume observation data when Micrometer Tracing and an exporter are configured.
- Missing spans can stem from calls outside instrumentation scope, self-invocation, bypassing Spring proxies, sampling, lost context, or exporter issues.
- The module graph describes static dependencies; spans describe measured runtime interactions; event metrics and business data verify what actually completed.
- To measure internal details, add deliberate observations, keep module design clean, and avoid placing high-cardinality IDs or sensitive data in metric tags.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): application module observability, Actuator, module entry spans, and event metrics.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, APIs, and package model.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, transactions, and the Event Publication Registry.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, tracing, and context propagation.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): OpenTelemetry/Brave bridges, OTLP exporter, sampling.
- [Micrometer — Observation Documentation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation API, ObservationRegistry, and handlers.
