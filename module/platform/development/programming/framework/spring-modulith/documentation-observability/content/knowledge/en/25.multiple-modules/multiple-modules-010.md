# Monitoring a Newly Added Module

## 1. Why Monitor Immediately After Adding a Module?

In a Spring Boot application organized into **application modules**, adding a package, a few beans, and an endpoint does not prove the new module is properly integrated. That module might accidentally depend on another module's internal classes, emit events with no subscribers, run slowly after deployment, or lose trace context across asynchronous boundaries.

This lesson belongs to the **Multiple Modules** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: using **Spring Modulith** to describe application module boundaries, generate **module graph** documentation, and observe interactions in Spring Boot via **Actuator**, **event metrics**, **tracing**, and **context propagation**. The focus is establishing a workflow to monitor **a newly added module** and gather evidence that both architecture and runtime behavior remain sound.

After this lesson, you will be able to:

1. Detect a new module in Spring Modulith's model, and inspect its boundaries and dependencies via architecture checks and diagrams.
2. Enable runtime observation for the module's entry points, outbound calls, and events, distinguishing static structure from actual traffic.
3. Track succeeded, failed, and retried events along with processing durations, while correlating logs/traces across module and thread boundaries.
4. Compare pre- and post-deployment module state, troubleshoot common failures, and define verifiable acceptance criteria.

### 1.1. Three Layers of Evidence to Collect

| Layer | Question | Tools / evidence |
|---|---|---|
| Static architecture | Does Spring Modulith recognize the new module, and do dependencies obey rules? | `ApplicationModules`, `verify()`, PlantUML diagrams, module tests |
| Runtime execution | Do requests/events enter the module, which modules are called, and how long does it take? | Spring Modulith observability, Micrometer Observation, traces/spans, logs |
| Operations | Is the module processing accurately, failing, or accumulating an event backlog? | Actuator health/metrics, business metrics, Event Publication Registry, dashboards, alerts |

**Important:** the module graph depicts **relationships detected from source code**; it does not prove every relationship executes at runtime. Conversely, a trace proves a flow executed during one session, yet it does not replace verifying all dependency rules.

## 2. Scenario: Adding a `shipping` Module to an E-Commerce Application

The sample application has root package `com.example.shop` and default modules detected from **direct subpackages** of the root package:

```text
com.example.shop
├── ShopApplication
├── orders
│   ├── api
│   │   ├── OrderPaid.java
│   │   └── package-info.java
│   └── internal
│       └── OrderService.java
├── catalog
│   └── ...
└── shipping                    <-- new module
    ├── package-info.java
    ├── ShippingEventHandler.java
    ├── ShippingService.java
    └── internal
        └── ShipmentRepository.java
```

In this design:

- `orders` publishes a public `OrderPaid` event after an order is paid.
- `shipping` listens for the event, creates a shipment request once per `orderId`, and records processing time and status.
- `shipping` depends only on `orders`'s public API; it must never directly access `orders.internal.OrderService` or internal repositories.
- The new module must appear in diagrams and show up in traces for the post-deployment processing flow.

Ideal flow:

```mermaid
flowchart LR
    A[Order paid] --> B[orders]
    B -->|OrderPaid event| C[shipping listener]
    C --> D[ShippingService]
    D --> E[(Shipment storage)]
    C -.-> M[Metrics and traces]
    B -.-> M
```

The example uses **event-driven integration** to reduce direct coupling. If the system requires synchronous calls via an API interface, you still apply the same monitoring workflow, except processing duration and failures sit on the request path instead of a transactional event listener.

## 3. Declaring Module Boundaries and Checking Dependencies

### 3.1. Exposing APIs Between Modules

Spring Modulith lets you declare a named interface so other modules can intentionally depend on a specific API slice.

```java
// src/main/java/com/example/shop/orders/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.orders.api;
```

Define an event belonging to this API:

```java
package com.example.shop.orders.api;

import java.time.Instant;
import java.util.UUID;

public record OrderPaid(UUID orderId, Instant paidAt) {}
```

Restrict dependencies of the `shipping` module:

```java
// src/main/java/com/example/shop/shipping/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::api"
)
package com.example.shop.shipping;
```

The syntax `orders::api` denotes a dependency on the `api` named interface of module `orders`. Module names are inferred by Spring Modulith from the application layout in this example; if you change the module detection strategy or module names, update this configuration accordingly.

Principles:

- An inter-module API must be a **stable contract**. Never dump internal repository or entity classes into `orders.api` just to pass checks.
- A dependency on `orders.internal` is a boundary violation, even if the code compiles and the application runs.
- For applications with complex layouts, different detection strategies or boundary configurations may be used. Verify which modules are actually detected rather than guessing solely from folders.
- Named interfaces and `allowedDependencies` express architectural policy; they are not runtime authorization checks or memory-isolation sandboxes.

### 3.2. Automated Verification and Module Graph Documentation

Add `spring-modulith-starter-test` to test dependencies, then verify structure:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void architectureRemainsValid() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

`modules.verify()` checks architectural constraints recognized by Spring Modulith, including forbidden dependencies and dependency cycles. If adding `shipping` introduces a cycle `orders → shipping → orders`, move the contract to an appropriate API or replace direct calls with events where suitable; never disable checks just to turn the build green.

Generate documentation diagrams with `Documenter` (requires the matching docs/diagram module on the test classpath):

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateArchitectureDocumentation() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
            .writeModulesAsPlantUml()
            .writeIndividualModulesAsPlantUml();
    }
}
```

The APIs above illustrate Spring Modulith versions providing `Documenter`. Align dependencies with your actual Spring Modulith version (commonly `spring-modulith-docs` in test scope) and check where the build outputs artifacts. You can use PlantUML to render PNG/SVG diagrams for architecture docs or use component docs supported by `Documenter` in your project's version.

**Passing criteria:** the graph includes the `shipping` node; valid edges point to `orders::api` or contracts explicitly defined; no dependency on `orders.internal` appears. Archive generated diagrams as CI artifacts to compare against the pre-module baseline.

### 3.3. Running Module-Scoped Tests

`@ApplicationModuleTest` loads a Spring test context focused on the module under test. Inside the `shipping` module package:

```java
package com.example.shop.shipping;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class ShippingModuleTests {

    @Test
    void moduleContextStarts() {
        // Context created for shipping and direct dependencies.
        // Add assertions on ShippingService / event handlers per system.
    }
}
```

Context startup tests only prove the configuration can boot. Add tests for event outcomes, transactions, access rules, and business logic. Use `STANDALONE` when a module is self-contained; `DIRECT_DEPENDENCIES` when direct dependencies are required; and `ALL_DEPENDENCIES` when an integration flow needs the full dependency graph.

## 4. Equipping the New Module with Observability

### 4.1. Choosing Stack-Compatible Dependencies

Gradle Kotlin DSL example (replace `<compatible-version>` with the Spring Modulith version compatible with your project's Spring Boot/JDK; do not mix incompatible major versions):

```kotlin
dependencies {
    implementation(platform(
        "org.springframework.modulith:spring-modulith-bom:<compatible-version>"
    ))

    implementation("org.springframework.modulith:spring-modulith-starter-core")
    implementation("org.springframework.modulith:spring-modulith-starter-insight")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Choose a tracing bridge/exporter compatible with Spring Boot.
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-docs")
}
```

`spring-modulith-starter-insight` provides module observability integration in versions shipping this starter. It works with Spring Boot Actuator/Micrometer to observe cross-module boundary interactions. **Do not assume every internal method creates a span**: span creation depends on instrumented beans, invocation style, observation configuration, and sampling.

Component groups to distinguish:

| Component | Responsibility | What it does not guarantee alone |
|---|---|---|
| Spring Modulith module model | Partitions code and module relationships | Runtime health or performance |
| Spring Modulith observability | Observes module interactions across supported beans/frameworks | Coverage of every method, thread, and out-of-JVM call |
| Spring Boot Actuator | Endpoints for health, metrics, and management info | Dashboards or automated alerting |
| Micrometer Observation/Tracing | Records observations, spans, and trace context | Trace export without a tracing bridge/exporter |
| Micrometer MeterRegistry | Counters, timers, gauges | Business state awareness without your instrumentation |
| Event Publication Registry | Tracks and recovers supported event publications | Exactly-once delivery for every event and side effect |

Depending on version, starters pull in transitive dependencies; inspect the dependency graph to avoid duplicate bridges/exporters or conflicting metric backends.

### 4.2. Actuator and Environment-Specific Configuration

Example safe configuration for development/observation in a properly protected environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  tracing:
    sampling:
      probability: 0.1
```

- `/actuator/health`: checks application health; in Kubernetes, supports configured health probes.
- `/actuator/metrics`: discovers meters **actually** registered; `/actuator/metrics/{meterName}` inspects one meter.
- `/actuator/prometheus`: available only when a compatible Micrometer Prometheus registry is added.
- Traces require an active tracing bridge and exporter/collector; 10% sampling is only an example and must be tuned to traffic and troubleshooting needs.

Some Spring Modulith versions/integrations also provide an Actuator endpoint exposing module structure, commonly named `modulith` when the matching Actuator dependency is present. Check registered endpoints and your version's docs before exposing anything publicly. **Never assume a runtime endpoint is automatically exposed merely because the core starter was added.**

Never expose all actuator endpoints to the public Internet. Place them on a management network/port or protect them with Spring Security, TLS, and proper authorization. Avoid `show-details: always` in public environments when internal details should stay private.

### 4.3. Establishing a Pre-Deployment Baseline

Before `shipping` exists in the system, record:

- The module graph, dependency list, and `modules.verify()` result.
- Baseline request rate, error rate, and latency of active `orders` flows.
- Existing pending/failed event publications, if the application uses the Event Publication Registry.
- Trace volume and sampling rate; log levels; application version and collector configuration.

After adding the module, measure over an equivalent time window and comparable load conditions. If traffic varies by hour, compare the same time of day or matching cohort; a brief window right after deployment may not provide enough data to conclude.

## 5. Observing Event Flows Through the `shipping` Module

### 5.1. Publishing Events from the `orders` Module

The event is published after order-update logic runs inside the business transaction:

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.api.OrderPaid;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderPaymentService {

    private final ApplicationEventPublisher publisher;
    private final OrderRepository orders;

    OrderPaymentService(
            ApplicationEventPublisher publisher,
            OrderRepository orders) {
        this.publisher = publisher;
        this.orders = orders;
    }

    @Transactional
    public void markPaid(UUID orderId) {
        orders.markPaid(orderId);
        publisher.publishEvent(new OrderPaid(orderId, Instant.now()));
    }
}
```

`OrderRepository` and state transitions here are illustrative business code. In real deployments, guard against duplicate event emission caused by caller retries or repeated payment callbacks. If the business transaction rolls back, understand event publish/receive phases and how the Event Publication Registry records publications.

### 5.2. Receiving Events and Adding Business Metrics

`@ApplicationModuleListener` is a convenient way to define an asynchronous transactional event listener between Spring Modulith modules. The example below combines `ObservationRegistry` and `MeterRegistry` to measure processing explicitly:

```java
package com.example.shop.shipping;

import com.example.shop.orders.api.OrderPaid;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Service;

@Service
class ShippingEventHandler {

    private final ShippingService shipping;
    private final ObservationRegistry observations;
    private final MeterRegistry metrics;

    ShippingEventHandler(
            ShippingService shipping,
            ObservationRegistry observations,
            MeterRegistry metrics) {
        this.shipping = shipping;
        this.observations = observations;
        this.metrics = metrics;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        Timer.Sample sample = Timer.start(metrics);
        String outcome = "success";

        Observation observation = Observation.start(
            "app.shipping.handle-order-paid", observations);
        observation.lowCardinalityKeyValue("module", "shipping");

        try (Observation.Scope scope = observation.openScope()) {
            // Repository needs a unique(orderId) constraint or equivalent
            // idempotency mechanism, since events may be redelivered.
            shipping.createShipmentIfAbsent(event.orderId());
        } catch (RuntimeException ex) {
            outcome = "error";
            observation.error(ex);
            throw ex; // Do not swallow errors: registry/retry must see failures.
        } finally {
            observation.stop();
            sample.stop(Timer.builder("app.module.shipping.processing")
                .tag("operation", "handle-order-paid")
                .tag("outcome", outcome)
                .register(metrics));
        }
    }
}
```

Because it is invoked from another module, observers configured by Spring Modulith can enrich module-boundary context. The explicit observation in this example ensures consistent business naming and semantics even when automatic instrumentation depth varies across versions.

**Points to watch:**

- Never attach `orderId`, `traceId`, emails, phone numbers, timestamps, or exception messages as **metric tags**: cardinality will grow with order volume and trigger series explosions. Use bounded tags like `operation` and `outcome`.
- Put `orderId` in controlled logs or span attributes if data policies permit. When sensitive-data restrictions apply, use masked/anonymized identifiers.
- `success` in the example means the method completed without throwing a `RuntimeException`; it **does not automatically mean** the shipment was physically delivered. To track business state, add counters like `shipment.created`, `shipment.failed`, or query the repository.
- `Timer` records a measurement even when code throws an exception. You can then inspect latency by outcome and spot abnormally fast failures or stalled tasks.
- If business reporting needs to distinguish `duplicate_skipped` from `created`, have `ShippingService` return a result enum and emit a bounded tag. Avoid treating duplicate skips as errors.

### 5.3. Event Publication Registry and Reliability

Spring Modulith provides the **Event Publication Registry** to track event delivery to supported transactional event listeners. When matching persistence (such as JDBC/JPA depending on stack) and transaction management are configured properly, the registry records publications, marks completions, and supports resubmitting incomplete publications.

Distinguish these concepts:

| Concept | What to verify |
|---|---|
| Event published | `ApplicationEventPublisher.publishEvent(...)` was called inside an active transaction |
| Event registered | The registry persisted a publication for a supported listener with valid storage/transaction |
| Listener triggered | Spring dispatched the event to the right listener; logs/traces show evidence |
| Listener completed | The registry recorded completion; no matching pending publication remains |
| Correct business effect | Exactly one shipment created; no duplicate emails or waybills on retry |

The registry does not make side effects **exactly once** by itself. Replaying publications or retrying after network glitches can deliver the event to a listener again; you need an **idempotent consumer** and unique constraints in persistence.

When integrating the registry, pick the storage module matching your Spring Modulith version (e.g., JDBC or JPA starter), configure schema/transactions, and test crash/restart recovery. Read pending/incomplete publications from **your version's actual repository API** or custom metrics built over registry data, rather than assuming one universal Actuator endpoint or metric name exists across all versions.

### 5.4. Defining a Minimal Metric Set

| Metric | Type | Purpose | Collection |
|---|---|---|---|
| `app.module.shipping.processing` | Timer | Latency of handling `OrderPaid` by `outcome` | Code in section 5.2 |
| `app.module.shipping.created` | Counter | Number of newly created shipments | Increment in service upon successful insert |
| `app.module.shipping.duplicate` | Counter | Valid events skipped because shipment exists | Increment in idempotency branch |
| `app.module.shipping.pending` | Gauge | Incomplete publications or queued work count | Read from authoritative repository/queue |
| `app.module.shipping.failures` | Counter | Bounded categorized failures | Instrument exceptions/handlers |

These are **application-defined suggested metric names**, not a claim that Spring Modulith emits these names automatically. With Prometheus, names are converted per registry conventions (e.g., timers expose `_count` and `_sum` series); verify actual exported output.

Never rely solely on an error counter to detect backlogs. Events that fail and keep retrying also need **pending age** and **completion rate**; an event stuck for hours matters more than a brief error spike.

## 6. Tracing and Context Propagation Across Module Boundaries

### 6.1. Distinguishing Synchronous and Asynchronous Interactions

On the same thread, most Micrometer instrumentation automatically reads the active context, so child spans naturally link to parent spans. When `@ApplicationModuleListener` hands work to another executor/thread, `ThreadLocal`-backed values (MDC, trace context, security context) are **not reliably inherited by default**.

```mermaid
sequenceDiagram
    participant H as HTTP Request
    participant O as orders
    participant E as Event Publisher
    participant X as Async executor
    participant S as shipping
    participant T as Trace backend

    H->>O: Trace T1 / HTTP span
    O->>E: Publish OrderPaid
    E-->>X: Schedule listener
    Note over X,S: Must have a context propagation mechanism
    X->>S: Handle OrderPaid
    S->>T: Span / outcome / duration
    O->>T: Request trace
```

If context is lost, common symptoms are `shipping` starting a disconnected trace, logs missing `traceId`, or event handler spans having no link to the request that emitted the event. However, some asynchronously designed message flows intentionally use **span links** rather than direct parent-child relationships; evaluate against your chosen tracing convention.

### 6.2. Using `ContextPropagatingTaskDecorator`

With Spring Framework supporting `ContextPropagatingTaskDecorator` (Spring Framework 6.1+), attach the decorator to the executor used for asynchronous event handling:

```java
package com.example.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncObservationConfig {

    @Bean(name = "applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("modulith-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

This is **one configuration option**, not a rule that you must always define a bean named `applicationTaskExecutor`. Which executor is used by event listeners or `@Async` depends on your Spring Boot / `AsyncConfigurer` / qualifier setup; verify that listeners actually execute on the decorated executor. If the framework already configures executor propagation, avoid defining an extra bean that alters thread dispatch.

When using Micrometer Context Propagation, ensure matching `ThreadLocalAccessor` implementations exist for every context needing propagation and test capture/restore behavior. Never blindly propagate full security contexts or sensitive attributes into background tasks without clear business need and policy.

### 6.3. Testing Trace Linkage and MDC

A meaningful tracing test should:

1. Send a request carrying trace context or start a parent observation.
2. Inside `orders`, publish `OrderPaid` and let `shipping` run on the real executor.
3. Capture observations/spans received by a test tracer/collector; verify parent linkage or span links per configuration.
4. Cross-check `orders` and `shipping` logs by `traceId`/`correlationId` to ensure context isn't dropped between tasks.
5. Run two events concurrently with distinct IDs and verify metadata never leaks between executions on the thread pool.

Never treat MDC alone as proof of correct tracing: logs might share a manually set `traceId` while the trace backend still lacks spans, or vice versa.

### 6.4. What to Look For in the Tracing System

For a specific payment order, locate:

- The HTTP request or message consumer initiating the payment action.
- The `orders` operation span and the `shipping` handling span, if produced by active instrumentation.
- Timing and status of each segment; exception events on failure.
- A controlled business identifier to search for a specific event, if permitted in span attributes.
- Module names in operation/attribute names per your instrumentation version, rather than guessing a hardcoded attribute key.

If a trace shows only the parent request without `shipping`, check in order: did the listener actually run, are bridge/exporter configured, did sampling drop it, is propagation wired to the right executor—before blaming module instrumentation.

## 7. Rollout Monitoring Workflow for a New Module

### 7.1. Pre-Merge: Architecture and Behavior Checks

**Step 1 — Inspect the module graph.** Confirm the `shipping` node, permitted relationships, zero cycles, and no internal API calls. Save the diagram as a CI artifact to review architectural diffs in pull requests.

**Step 2 — Run module verification.** `ApplicationModules.verify()` must PASS. If it FAILS, inspect the detailed violation report and fix the offending dependency; never override it with a subjective claim that the module runs fine.

**Step 3 — Run module tests.** Test that the handler creates a shipment from `OrderPaid`, skips duplicates, and handles repository errors properly. In integration tests, verify transactions and registry publications; pure mock tests cannot replace commit/rollback verification.

**Step 4 — Define telemetry specs.** Document actual meter names and tags, dashboard panels, and alert triggers; clearly distinguish handler `success` from final physical delivery status.

### 7.2. Post-Deploy: Verifying in the Observability Environment

**Step 5 — Verify runtime startup.** Spring Boot boots, handler beans register, and actuator health/readiness pass. When verifying runtime structure, inspect management/module report endpoints **if available**; never open sensitive endpoints just for ad-hoc checks.

**Step 6 — Send controlled traffic.** Emit one valid `OrderPaid`, one duplicate event, and one simulated failure event; trace each flow's ID. Verify both database state and traces/metrics—not merely HTTP responses.

**Step 7 — Verify dashboards.** Confirm `app.module.shipping.processing` appears in `/actuator/metrics`; latency and outcomes match; shipment-created counters rise with actual created records; backlog/failed publications reflect reality.

**Step 8 — Verify propagation.** Confirm the trace path from `orders` to `shipping` (or accepted span links); verify logs carry enough data across threads. Fire concurrent events to catch context leaks.

**Step 9 — Watch the rollout window.** Monitor baseline and thresholds over a window proportional to event frequency. On anomalies, walk metric → trace → logs → registry state to pinpoint bugs before altering architecture.

### 7.3. A Minimal Dashboard

An operational dashboard for a new module needs 4 sections:

| Section | Charts / data | Answers |
|---|---|---|
| Traffic | Incoming events, shipments created, duplicates skipped per minute | Is the module actually receiving traffic? |
| Quality | Error rate and pending/incomplete publications | Are there errors, stuck items, or continuous retries? |
| Latency | p50/p95/p99 processing duration, pending age | Is processing slow or waiting in queue? |
| Interactions | Trace samples, current version module dependency graph | Who is the module calling and where do errors occur? |

Illustrative **sample thresholds**—calibrate against your system's baseline and SLOs:

- `OrderPaid` processing error rate above 1% over 10 minutes with at least 100 events: alert for investigation.
- p95 processing latency over 2x baseline at the same load: check DB, locks, or downstream dependencies.
- Events pending longer than 15 minutes: alert even if overall error rate looks low.
- New module introduces a forbidden dependency: fail immediately in CI.

Use a **minimum request count floor** to avoid noisy alerts from 1 error in 1 request. In low-volume systems, tracking absolute counts and pending age can be more useful than percentages.

## 8. Failure Scenarios and How to Analyze Them

### 8.1. New Module Missing from the Module Graph

**Symptom:** architecture tests run, yet `shipping` is absent from the report.

Check whether `ShopApplication` sits in the right root package; whether `shipping` sits under the root matching the module detection strategy; whether custom detection or nested modules are used; and whether `ApplicationModules.of(...)` receives the right Spring Boot application class.

Do not conclude a module is missing merely because an actuator endpoint does not display it—that endpoint might not be installed or exposed.

### 8.2. Module Appears, Yet `verify()` Fails

**Symptom:** dependency cycle or access to `orders`'s internal APIs.

Fix by moving shared contracts into a proper API/named interface, restricting dependencies, and decoupling via events where appropriate. Audit permitted dependencies rather than blindly widening `allowedDependencies`.

### 8.3. Listener Never Receives `OrderPaid`

**Symptom:** event appears published, yet `shipping` creates no shipment and meters stay flat.

Check that the bean is Spring-managed, `@ApplicationModuleListener` is present, event types match, the transaction committed, executor threads aren't exhausted, the listener bean is loaded in the context, and event publication storage works. Distinguish an event published in a rolled-back transaction from a delivered event where the listener threw an exception.

### 8.4. Event Completes Multiple Times or Duplicate Shipments Created

**Symptom:** event retries or duplicate publications multiply shipment records.

Enforce a unique constraint on `orderId` or business event ID, use transactional upsert/insert-if-absent, and avoid external side effects before confirming idempotency. Separate `received`, `created`, and `duplicate` counters; received event counts can exceed created shipments.

### 8.5. Metrics Have Data, Yet Traces Do Not Connect

Check the tracing bridge/exporter, sampling, exporter endpoint, executor context propagation, and message transport adapters. Micrometer metrics and tracing are two separate telemetry pipelines: a timer can record observations even while a trace is sampled out.

### 8.6. Actuator Health Is Green While Business Logic Fails

Health reports system state per configured `HealthIndicator` beans; it does not prove every event is being processed. Add dedicated metrics or health checks for truly critical components when needed, avoiding expensive operations or full-table backlog queries on every probe.

### 8.7. Quick Troubleshooting Matrix

| Symptom | Where to check first | Hypotheses to rule out |
|---|---|---|
| `shipping` missing from PlantUML | `ApplicationModules.of(...)`, detection strategy | Wrong package or module model |
| `verify()` fails | Violation report | Dependency cycles, internal package access |
| No new meters appear | `/actuator/metrics`, instrumentation code | Handler never ran, registry not wired |
| No module traces appear | Tracing bridge, exporter, sampling | Spans not exported or dropped |
| Trace breaks after `@ApplicationModuleListener` | Executor and context decorator | Lost context across thread switch |
| Backlog grows with few errors | Event Publication Registry, pending age | Listener idle, executor saturated, incomplete transactions |
| Multiple shipments for one order | Unique constraint, idempotency | Event redelivery/retry causing duplicate side effects |
| Grafana shows exploding series | Metric tags | Dynamic IDs put into low-cardinality labels |

## 9. Gradable Comprehensive Verification Suite

Execute a complete end-to-end scenario from `orders` to `shipping`. Prepare a test database, a tracing backend or in-memory test tracer, a Micrometer registry, and a real event listener. Verify using concrete inputs and required output evidence.

| Test | Action | Required evidence |
|---|---|---|
| T1 — module discovery | Run `ApplicationModules.of(...).verify()` | PASS, `shipping` module present |
| T2 — boundaries | Have `shipping` import a class in `orders.internal` | Architecture check catches violation (negative test) |
| T3 — happy path | Publish `OrderPaid(id=A)` in a committed transaction | 1 shipment A, success measurement recorded |
| T4 — idempotency | Re-publish the same event A | Still 1 shipment A, duplicate metric incremented |
| T5 — repository error | Simulate failure creating shipment B | No false success reported; incomplete event observable/recoverable per config |
| T6 — rollback | Roll back transaction publishing event C | After-commit transactional listener does not create shipment C |
| T7 — context propagation | Publish A and B concurrently via real executor | Traces link accurately; logs do not mix trace IDs |
| T8 — regression | Run existing `orders` and `catalog` flows | No unexpected errors, latency spikes, or unintended dependencies |

For negative test T2, introduce the violation in a temporary test/fixture change, confirm `verify()` catches it, then revert the fixture. Never commit violating dependencies into the application.

### 9.1. What Is **Not** Enough to Declare Success

- A green build without running module verification.
- Diagrams showing `shipping` without any request/event actually traversing the module.
- HTTP 200 on the payment command while the async transactional listener has not finished.
- Logs containing `orderId` without cross-module trace correlation.
- A rising `processed` counter while the database holds two shipments for the same order.
- Looking only at `/actuator/health` without tracking event failures or pending age.

### 9.2. Final Acceptance Criteria

**Architecture:** Spring Modulith detects `shipping`; the module graph is generated, reviewed, and archived; `verify()` PASSES; only permitted inter-module interfaces are used.

**Behavior:** `OrderPaid` creates a shipment once; under missing preconditions, retries or rollbacks produce accurate outcomes; the registry (if enabled) shows explainable publication states.

**Observability:** metrics exist for traffic, processing duration, errors, duplicates, and pending items; traces/logs follow at least one `orders → shipping` flow including across executors; no dynamic IDs are used as metric tags.

**Operations:** Actuator and exporters match environment configuration; dashboards/alerts have baselines, thresholds, and runbooks; observability never exposes secrets or management endpoints publicly.

## 10. Self-Check Questions and Extension

1. Why might a module visible in the PlantUML diagram still be **receiving zero events** at runtime?
2. If `@ApplicationModuleListener` is re-invoked after a failure, what guarantees exactly one shipment is created?
3. Why should `traceId` not be a `Timer` tag, even though it is essential when querying traces/logs?
4. A `shipping` span has a different trace ID from the root request; what verification steps must you run before blaming a Spring Modulith bug?
5. How would you alert when traffic is very low yet one event stays pending for several hours?
6. What architectural issues can widening `allowedDependencies` indiscriminately conceal?

**Extension exercise:** add a `notifications` module listening for `ShipmentCreated` from `shipping`, generate an updated graph, measure the time from `OrderPaid` to `ShipmentCreated` and from `ShipmentCreated` to notification delivery, observe asynchronous spans, and handle retries without sending duplicate notifications. Compare architectural relationships and runtime flows across both deployments.

### Further Reading

- Spring Modulith Reference: https://docs.spring.io/spring-modulith/reference/
- Spring Modulith — Fundamentals, Application Modules, and Verifying Application Module Structure: https://docs.spring.io/spring-modulith/reference/fundamentals.html
- Spring Modulith — Production-ready Features / Observability: https://docs.spring.io/spring-modulith/reference/production-ready.html
- Spring Boot Actuator and Micrometer Observability: https://docs.spring.io/spring-boot/reference/actuator/observability.html
- Spring Framework — `ContextPropagatingTaskDecorator`: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html
