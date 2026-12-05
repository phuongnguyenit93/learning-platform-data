# Shared Modules and Their Impact on Telemetry

In a Spring Boot application with multiple **application modules**, certain data types and technical capabilities must be used by several modules. Dumping everything into a `shared` package enables quick reuse, yet it easily creates an oversized dependency hub, blurs business boundaries, and makes **telemetry** (logs, metrics, traces) hard to interpret. This lesson uses **Spring Modulith** to design and verify a shared module, then observe inter-module interactions while the system runs.

This belongs to the **Multiple Modules** section of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`. You will practice reading the **module graph**, exposing the model via **Actuator**, designing **event metrics**, using **tracing** to follow synchronous/asynchronous calls, and preserving **context propagation** across execution boundaries. The goal is not merely producing a tidy diagram: the diagram must reflect real dependencies, while operational metrics reveal which communication points are slow, failing, or hard to maintain.

## 1. Desired Outcomes and Sample Scenario

Suppose an order management application has three modules:

- `orders`: accepts and confirms orders; publishes the `OrderPlaced` event.
- `inventory`: receives `OrderPlaced` to reserve stock; does not call back into `orders`'s internal APIs.
- `shared`: holds a few stable data types and common conventions such as `Money` or `CorrelationId`; does not own order or inventory lifecycles.

Implementation requirements:

1. Declare `shared` as an intentional **shared application module**; explain why a type belongs in `shared` rather than `orders` or `inventory`.
2. Use Spring Modulith to generate/verify the module diagram, block access to other modules' `internal` packages, and restrict dependencies to public APIs.
3. Enable Spring Boot Actuator and module observability; verify published metadata and endpoint security scope.
4. Observe synchronous calls and asynchronous events, distinguishing **module-level metrics** from **business metrics**.
5. Preserve trace/correlation context when switching threads or crossing queues; recognize the limits of propagation.
6. Build an architecture test suite and operational scenarios capable of detecting when a shared module becomes a "bottleneck."

### Two Kinds of Evidence to Keep Separate

| Evidence | Which question does it answer? | Examples |
|---|---|---|
| **Build-time structure** | Which module is permitted to depend on which module? | `ApplicationModules.verify()`; diagram/Canvas. |
| **Runtime telemetry** | Did the interaction actually happen, how many times, how long, and did errors occur? | Actuator, metrics, spans, event publication status. |

A valid module graph **does not** prove the system runs healthily. Conversely, clean traces **do not** ensure source-code dependencies are under control.

## 2. What Does "Shared Module" Mean?

**Application modules** in Spring Modulith are typically derived from direct packages beneath the root application package. Each module has its public API in its root package and implementations in subpackages. Subpackages do not automatically become public APIs; they should only be accessed by other modules when exposed via a **named interface** or matching architectural convention.

A **shared module** is an application module whose API many other modules are permitted to use. This concept differs from an arbitrary `util` folder and differs from letting every module call every other module.

| Consider placing in `shared` | Keep inside the owning business module |
|---|---|
| Common, low-volatility value objects like `Money` if semantics truly align. | `Order`, `OrderPolicy`, `Reservation`, and domain-specific state. |
| Small, stable, widely used technical contracts. | Repositories, orchestration services, and transactions specific to `orders`/`inventory`. |
| Identifier/correlation formats that many components must read. | Logic like "placing an order requires reserving stock" or domain discount rules. |
| APIs with clear ownership, documentation, and compatibility tests. | Classes used in only two places whose semantics are not yet aligned. |

**Signs of architectural smell:** `shared` begins importing `orders` or `inventory`; a `SharedBusinessService` bean calls multiple repositories; or every module has to depend on `shared` just to use a trivial logging helper.

### 2.1. Desired Dependency Diagram

```mermaid
flowchart LR
    O["orders"]
    I["inventory"]
    S["shared"]
    E["orders :: events"]
    O -->|"shared types"| S
    I -->|"shared types"| S
    I -->|"OrderPlaced contract"| E
    E -. "Event API published by orders" .-> O
```

In code, `inventory` knows the **public event contract** `orders :: events` but knows nothing about `orders.internal`. `orders` does not need to know which modules consume the event. Changing reservation mechanics inside `inventory` never forces changes to `orders`.

## 3. Creating Boundaries and Verifying the Module Graph

Example package layout:

```text
com.acme.shop
├── ShopApplication.java
├── shared
│   └── Money.java
├── orders
│   ├── package-info.java
│   ├── OrderService.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal
│       └── OrderRepository.java
└── inventory
    ├── package-info.java
    ├── InventoryEventHandler.java
    └── internal
        └── ReservationRepository.java
```

### 3.1. Declaring the Shared Module on the Application

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulith;

@Modulith(sharedModules = "shared")
@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

In this layout, `shared` is the **module name**, corresponding to the package `com.acme.shop.shared`. When module structure is customized or module naming rules change, check the actual names via the `ApplicationModules` model before assigning them to `sharedModules`.

Example minimal value object in the shared API:

```java
package com.acme.shop.shared;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
    }
}
```

This type carries only monetary structure and invariants; it does not automatically include rounding policies, exchange-rate conversion, or a specific domain's pricing rules. If different domains follow different monetary rules, split types by context rather than bloating `Money` into a "super API."

### 3.2. Restricting Dependencies with `package-info.java`

`orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "shared" }
)
package com.acme.shop.orders;
```

`orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

`inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "shared", "orders :: events" }
)
package com.acme.shop.inventory;
```

This expresses clearly: `inventory` can only use APIs in `orders`'s `orders :: events` named interface and the `shared` module. It **cannot** import `orders.internal.OrderRepository`. Declaring allowed dependencies acts as an architectural guardrail; Java language visibility still follows `public`/package-private rules.

Example public event:

```java
package com.acme.shop.orders.events;

public record OrderPlaced(
        String orderId,
        String correlationId) {
}
```

Include only the data consumers need in the event; never pass managed JPA entities across module boundaries. `correlationId` serves operational investigation and does not replace `orderId` or an idempotency key.

### 3.3. Verifying Architecture and Generating Documentation

A JUnit 5 test using `ApplicationModules`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void dependenciesFollowModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

To generate module documentation, add the Spring Modulith documentation library in test scope and use `Documenter`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTest {

    @Test
    void generateModuleDocumentation() {
        var modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();
        new Documenter(modules).writeDocumentation();
    }
}
```

Inspect the diagram/Canvas to confirm module names, exposed elements, and dependency arrows. Output paths, formats, and `Documenter` options vary by version; store reports in the build artifact directory and archive reviewed snapshots in architecture docs.

**Boundary-breaking exercise:** temporarily add an import of `orders.internal.OrderRepository` in `inventory`. `verify()` must report a violation. Then remove the import and communicate via `OrderPlaced` or a proper public API. If verification catches nothing, review `@ApplicationModule` annotations, package locations, and module scanning rules.

## 4. From the Module Graph to Operational Signals

When an HTTP request enters `orders`, execution can pass through the controller, application service, `shared`, and the database. After `orders`'s transaction commits, an event is dispatched to `inventory`. These two interaction forms must be observed differently.

```mermaid
sequenceDiagram
    autonumber
    participant U as API client
    participant O as orders
    participant S as shared
    participant E as Event publication
    participant I as inventory
    U->>O: POST /orders (trace T, correlation C)
    O->>S: Money / shared API
    S-->>O: Normalized value
    O->>O: Save order, commit
    O->>E: Publish OrderPlaced(orderId, C)
    E-->>I: Asynchronous delivery
    I->>I: Reserve stock
    I-->>E: Processing completed
```

**Interpreting the data:**

- The module graph states that `orders → shared` and `inventory → orders :: events` are permitted source-code relationships.
- Traces show which components a request traversed, processing intervals, and parent/child linkage **while context remains continuous**.
- Metrics show processing counts, error rates, and latency distributions along stable dimensions (module, event type, outcome).
- The Event Publication Registry (when configured with durable persistence) shows incomplete publications/listeners and supports policy-driven recovery.

Do not equate an arrow on the graph with a span. Not every method call needs a span, and not every span corresponds to a module edge; instrumenting every tiny helper method in `shared` creates massive noise.

## 5. Enabling Actuator and Spring Modulith Observability

Typical dependencies for an application using Spring Boot, Spring Modulith, and Micrometer:

```xml
<!-- Place inside <dependencies>; manage versions via Spring Boot and
     Spring Modulith BOMs matching the project version. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-observability</artifactId>
</dependency>
```

To ship traces to an observability backend, the application also needs a Micrometer Tracing bridge (e.g., OTel or Brave) and an exporter matching your stack; adding the observability starter alone **does not** mean spans are already being exported to a central system. Exact starters and properties vary across Spring Boot/Modulith release lines: inspect the dependency tree, startup logs, and docs matching your BOM.

Example development environment configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,applicationmodules
  endpoint:
    health:
      show-details: when_authorized
  tracing:
    sampling:
      probability: 1.0
```

`prometheus` is only available if the application includes the corresponding Prometheus registry. `management.tracing.sampling.probability: 1.0` works well for observing a lab exercise, yet is usually too expensive/noisy in production. Keep a lower rate aligned with traffic and real operational needs.

Check after startup:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/applicationmodules
curl -i http://localhost:8080/actuator/metrics
```

The `applicationmodules` endpoint (when supported by your version/configuration) provides Spring Modulith module metadata. Cross-check the module list and dependencies against `Documenter`. If it returns 404, check the Modulith Actuator starter, dependency versions, endpoint name, and exposure config before concluding the app has no modules.

**Operational safety:** expose management endpoints only on authenticated internal ports/networks; module metadata also discloses application structure. Never expose `/actuator/**` to the public Internet merely because a lab uses `curl`. In production, separate the management port, enforce authentication/authorization, and expose only required endpoints.

## 6. How Does a Shared Module Affect Metrics and Traces?

Suppose after placing `CurrencyNormalizer` into `shared`, both `orders` and `inventory` invoke it 20,000 times per minute. Two instrumentation designs produce very different signals:

| Instrumentation style | What you see | Limitations |
|---|---|---|
| Create a span for every `shared` helper call | Per-method timing detail | Bloated traces, high overhead, obscures the business path. |
| Record timers on meaningful module operations | How slow `orders.placeOrder` or `inventory.reserve` is | Harder to pinpoint which helper is slow without profiling or targeted measurement. |
| Create spans at boundaries/event handling steps | Business relationships across modules | Must distinguish framework-created spans from custom spans. |
| Metrics for event success/failure counts | Integration health overview | Must define "success" clearly: handler returned, transaction committed, or publication completed. |

### 6.1. Naming Rules and Cardinality

Metric tags should have bounded, relatively stable value sets: `source.module`, `target.module`, `event.type`, `result`. Never put `orderId`, `customerId`, `correlationId`, URLs with path parameters, or stack traces into metric tags. If 100,000 orders generate 100,000 distinct tag values, time-series systems can explode in series count and consume huge resources.

**Choose where to attach labels:** record `source.module=orders` when publishing an event and `consumer.module=inventory` when consuming it. Avoid trying to instrument every call into `shared`, which mixes helper latency with business latency. Logs and traces can carry high-cardinality correlation IDs as attributes per logging policy, while still controlling PII and cost.

### 6.2. A Business Measurement with Micrometer Observation

`ObservationRegistry` is the common API for creating observations that can feed both metrics and tracing depending on configuration:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class InventoryReservationService {

    private final ObservationRegistry observations;

    public InventoryReservationService(ObservationRegistry observations) {
        this.observations = observations;
    }

    public void reserve(OrderPlaced event) {
        Observation.createNotStarted("inventory.reserve", observations)
            .lowCardinalityKeyValue("source.module", "orders")
            .lowCardinalityKeyValue("target.module", "inventory")
            .observe(() -> reserveAtomically(event.orderId()));
    }

    private void reserveAtomically(String orderId) {
        // TODO: transaction + repository + idempotency by orderId
    }
}
```

This snippet only illustrates an observation point; `reserveAtomically` must be implemented with real business logic and transactions. The name `inventory.reserve` is application-chosen, not a metric name guaranteed to be auto-created by Spring Modulith. If Spring Modulith already instruments this boundary, consider enriching the existing observation with key-values to avoid double instrumentation. Exact tagging and collection should be verified with a live trace and metric exporter.

### 6.3. Counting Events with Discipline

Example counter for event **processing attempts**:

```java
package com.acme.shop.inventory;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class InventoryEventMetrics {
    private final MeterRegistry registry;

    public InventoryEventMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void processedAttempt(String result) {
        Counter.builder("shop.module.event.attempts")
            .tag("consumer.module", "inventory")
            .tag("event.type", "OrderPlaced")
            .tag("result", result) // Pass only "success" or "failure"
            .register(registry)
            .increment();
    }
}
```

Separate two kinds of measurements:

- **Attempt metrics:** include retries; used to measure load pressure and processing incidents.
- **Business completion metrics:** count unique committed outcomes per `orderId`, derived from durable state or emitted upon commit confirmation rather than once per attempt.

A listener can re-run after an error or restart, so `attempts{result="success"}` does not automatically equal the number of orders with successfully reserved stock. Meter names and tags should be documented in the application's telemetry spec and kept stable across dashboards.

## 7. Observing Events Between Modules

Spring Modulith builds on Spring events; `@ApplicationModuleListener` defines a module event listener using Spring Modulith's transactional and asynchronous semantics.

Example listener in `inventory`:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryEventHandler {

    private final InventoryReservationService reservations;

    public InventoryEventHandler(InventoryReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        reservations.reserve(event);
    }
}
```

On the `orders` side, business code can publish the event after persisting the order:

```java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void placeOrder(String orderId, String correlationId) {
        // TODO: validate and persist the order before publishing event
        events.publishEvent(new OrderPlaced(orderId, correlationId));
    }
}
```

**Points to distinguish:**

1. `@ApplicationModuleListener` makes the listener handle events under the module model, typically after the publishing transaction commits and via asynchronous execution. An event is not a new HTTP request; the trace lifecycle may split.
2. When the **Event Publication Registry** is enabled with a matching durable backend, Spring Modulith records publications per listener and marks completions. Using `ApplicationEventPublisher` without configured persistence provides no crash-safe durability comparable to a message broker.
3. Listener failures require an appropriate retry/resubmission policy. Handlers must be idempotent on `orderId` or publication ID, especially when publications are replayed.
4. If `placeOrder` does not actually execute inside a transaction, transaction-bound listener behavior may differ from expectations. Always write integration tests using your project's transaction manager.

In multi-instance environments, the publication registry provides durability and recovery for Modulith's event mechanism; it does not turn `ApplicationEventPublisher` into a full cross-process message broker. For external fan-out beyond the application, evaluate suitable event externalization/broker mechanisms and design identifiers and correlation into the event contract.

## 8. Tracing and Context Propagation

**Trace context** typically comprises `traceId`, `spanId`, and propagation metadata per the active standard (e.g., W3C Trace Context). A **Correlation ID** can be application-defined for searching logs/business state and outlives any single trace.

### 8.1. Synchronous Calls on the Same Thread

With appropriate instrumentation, calls from a controller into `orders` and then into other synchronous components share the active trace context. High-cardinality attributes can be attached to **span/tracing metadata** when locating a specific operation, without turning them into metric tags.

When logs inject `traceId/spanId` into MDC, searching logs by trace becomes straightforward. Still, log levels and masking must be enforced; never put tokens, addresses, or customer details into default span attributes.

### 8.2. Asynchronous Thread Switching

`ThreadLocal` and MDC do not automatically transfer to a new thread pool. With Spring Framework 6.1+ and compatible Micrometer Context Propagation, you can attach `ContextPropagatingTaskDecorator` to the executor handling `@Async`:

```java
package com.acme.shop;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncObservabilityConfig {

    @Bean(name = "taskExecutor")
    Executor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setThreadNamePrefix("module-events-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

This decorator only applies to tasks running through the configured executor and contexts with registered accessors. If listeners use another executor, Reactor, virtual threads, schedulers, or a message broker, check propagation separately for that path. Avoid manually copying all of MDC into a global map, which easily leaks context across tasks reusing threads.

### 8.3. Durable Events and Cross-Process Queues

When an event is stored in the database and **replayed after a restart**, the original trace may already be finished. Never assume the original thread's `spanId` is still valid. Instead:

- Carry a controlled `correlationId` in the event payload/metadata to link logs belonging to the same business workflow.
- If using a broker/HTTP, propagate trace context via headers supported by your tracing library; the consumer extracts context and starts spans per policy.
- For replays or processing long after the producer finished, consider starting a new trace with a link (span link) or correlation ID rather than trying to keep the root span open indefinitely.
- When publishing externally to partners, never expose baggage keys containing sensitive data. Keep header sizes small and baggage filtering rules explicit.

### 8.4. Signs of Broken Context Propagation

| Symptom | What to check |
|---|---|
| `orders` logs have a traceId, `inventory` logs do not | Does the listener run on the decorated executor? Are the tracing bridge and needed accessors present? |
| Two modules show two different traceIds yet the same correlationId | Async/restart/broker boundary crossed, or propagation headers were not carried. |
| A later worker thread carries the previous order's correlationId | ThreadLocal/MDC leak during thread reuse? |
| `shared` spans dominate the trace and hide business flow | Overly granular helper instrumentation or duplicate observations? |
| Event publications stay pending even though metrics report "success" | Counter measures attempts, not committed/completed status. |

## 9. Optimizing Telemetry So the Shared Module Never Becomes a Bottleneck

### 9.1. Assign Ownership for Telemetry

Even if `shared` supplies `CorrelationId` or measurement utilities, **each business module must own the semantics of its own events, measurements, and outcomes**. Never let a `shared` service measure every operation by inspecting `orders` and `inventory` entities; that introduces reverse dependencies, breaks boundaries, and causes changes in one module to ripple across the system.

A helpful convention:

| Component | Rights and responsibilities |
|---|---|
| `shared` | Stable shared types and minimal correlation/context contracts; unaware of domain repositories. |
| `orders` | Metrics for order confirmation; publishes `OrderPlaced` with the agreed payload. |
| `inventory` | Metrics for stock reservation, retries, failures; manages event consumer idempotency. |
| Platform/observability configuration | Exporters, sampling, Actuator security, metric naming standards, dashboards, and cardinality limits. |

### 9.2. Common Mistakes to Avoid

- **Putting every contract into `shared`:** `orders`-specific events belong in `orders.events`; consumers depend on the exposed named interface.
- **Instrumenting every tiny call:** sampling and spans at meaningful boundaries yield far cleaner signals than thousands of helper spans.
- **Inferring successful business transactions from event delivery counts:** idempotency and distinguishing attempt, commit, and completion are essential.
- **Running only `verify()` tests:** this check catches bad dependencies but does not prove context propagation works or Actuator endpoints are secured.
- **Using dynamic IDs as metric tags:** put correlation IDs in logs/spans per policy to avoid time-series cardinality explosions.
- **Confusing "shared module" with "global state":** mutable singleton state shared across modules still causes data races and tight coupling.

## 10. Comprehensive Hands-On Exercise

Perform the steps below on the `com.acme.shop` application; each step produces observable output.

### Step 1 — Declare Modules and Verify the Graph

Create the three modules `orders`, `inventory`, and `shared`, using `@Modulith(sharedModules = "shared")` and `@NamedInterface("events")`. Run `ApplicationModules.verify()`. Write a temporary test intentionally violating boundaries during learning, observe the failure, then remove the violating code.

**Outcome:** the module graph contains only designed dependencies; `inventory` does not access `orders.internal`.

### Step 2 — Generate Architecture Documentation

Run `Documenter(modules).writeDocumentation()` and compare the generated diagrams against source code. Document why `Money` belongs in `shared` while `OrderPlaced` lives in `orders.events`; state clearly who owns maintaining each public API.

**Outcome:** a diagram suitable for reviewing dependencies in pull requests.

### Step 3 — Enable Actuator and Observability

Add Actuator, Spring Modulith Actuator/Observability, and the required Micrometer tracing/exporter dependencies. Query `/actuator/applicationmodules` from an authorized environment and compare with `Documenter`. Send an order placement request and verify matching traces/logs can be located.

**Outcome:** runtime module metadata is available (when supported by your chosen stack) and traces arrive at the observability backend.

### Step 4 — Publish and Consume Events

`orders` publishes `OrderPlaced(orderId, correlationId)` inside a transaction. `inventory` handles it via `@ApplicationModuleListener`, updating reservation state idempotently. Try delivering the same event twice and trigger a deliberate error inside the listener.

**Outcome:** business state remains consistent with no duplicate reservations; attempts, outcomes, and incomplete publications are recorded if the registry is configured.

### Step 5 — Measure and Track Propagation

Enable `ContextPropagatingTaskDecorator` on the active executor and compare `traceId` and `correlationId` across both modules. Temporarily disable the decorator in the lab to observe the difference, then restore it. If using a broker or post-restart replay, observe how one correlation ID links multiple traces.

**Outcome:** able to explain why one operation can span multiple spans/traces and follow the full processing chain through logs and event IDs.

### Step 6 — Control Telemetry Scale

Generate many unique orderIds while keeping the tag set fixed to `event.type`, `source.module`, `consumer.module`, and `result`. Verify metric series count does not grow with order count. Compare traces with and without `shared` helper spans.

**Outcome:** dashboards reflect business boundaries with controlled instrumentation cost.

## 11. Verification Matrix and Self-Assessment Questions

| Test | Condition / action | Expected |
|---|---|---|
| MOD-01 | `ApplicationModules.verify()` on valid structure | Pass. |
| MOD-02 | `inventory` imports `orders.internal` | Fail with dependency violation. |
| MOD-03 | Inspect generated diagrams and Actuator | Shows `orders`, `inventory`, `shared`, and valid relationships. |
| TEL-01 | Place order successfully | Request trace and event handling appear (per instrumentation/config). |
| TEL-02 | Disable context propagation on executor | Trace context may drop on async path; correlation ID remains in event payload. |
| TEL-03 | Re-enable propagation on the active executor | Context stays continuous on supported paths; verify live trace. |
| EVT-01 | Receive `OrderPlaced` twice with the same `orderId` | No duplicate reservation; attempts may reach 2. |
| EVT-02 | Listener fails then publication is replayed | Recoverable state exists if durable registry persistence is enabled. |
| MET-01 | Generate 1,000 distinct `orderId`s | Metric cardinality does not scale with orderId. |
| SEC-01 | User outside management network accesses Actuator | Rejected per security policy. |

Review questions:

1. Why does declaring `sharedModules` not permit arbitrarily importing `orders.internal`?
2. When should `OrderPlaced` live in `orders.events` rather than moving into `shared`?
3. Must every dependency arrow on the module graph produce a tracing span?
4. Why can the event-processing counter exceed the number of committed business operations?
5. What problem does `ContextPropagatingTaskDecorator` solve; when do you still need broker propagation or a dedicated correlation ID?
6. When a trace breaks between `orders` and `inventory`, in what order do you inspect executors, thread context, tracing bridges, headers, and replays?
7. If time-series counts grow linearly with orders, how must metric tags be fixed?
8. Why does an Actuator endpoint exposing module information still need authentication and restricted access?

### Acceptance Criteria

This hands-on exercise is complete when the learner can **prove module boundaries via tests and documentation**, **inspect metadata via Actuator**, **explain metrics/traces for calls and events**, and **demonstrate idempotency and correlation/context propagation** across synchronous, asynchronous, and replay scenarios. The `shared` module holds only stable shared contracts; business modules continue owning their state and telemetry semantics.

**Version note:** illustrative annotations and APIs reflect common Spring Modulith, Spring Boot, Micrometer, and Spring Framework concepts; starter names, Actuator support, documentation output paths, `ContextPropagatingTaskDecorator` versions, and event publication features can vary across release lines. When implementing a concrete project, lock compatible BOMs, check dependency resolution, run tests/module graphs, and verify live runtime signals rather than inferring from sample configurations.
