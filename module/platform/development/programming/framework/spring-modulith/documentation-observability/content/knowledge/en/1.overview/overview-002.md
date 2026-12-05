# How Observability Reveals How a Modular Application Runs

In a **modular monolith**, application modules run within a single Spring Boot process while maintaining clear boundaries of responsibility. By looking at the package structure or dependency diagram, we know how modules are *allowed* to interact with one another. Once the system serves real users, the question shifts to: **which modules did a request traverse, where was time spent, which events were processed, and why did a business flow fail?**

Spring Modulith bridges those two perspectives: **modular architecture documentation** (the module graph, APIs, and dependencies) and **runtime observability** (Actuator, metrics, tracing, correlated logs, and event processing status). This lesson focuses on how to use those signals to verify the boundaries and behavior of application modules in a Spring Boot application.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish statically described modular architecture from module interactions observed while the application is running.
2. Explain the distinct roles of the module graph, Spring Boot Actuator, Micrometer metrics, tracing, and correlated logs.
3. Set up the minimal path to surface module information and calls crossing module boundaries.
4. Monitor cross-module event processing, including latency, errors, retry mechanisms, and the limits of asynchronous tracking.
5. Recognize **context propagation** challenges when execution switches threads or passes through a message broker.
6. Read observability evidence to pinpoint where to investigate, while knowing what that evidence alone cannot confirm.

## 2. From the Module Graph to Runtime Traces

Suppose an e-commerce application has three application modules:

- `order`: accepts orders and publishes the `OrderPlaced` event.
- `inventory`: receives the event, reserves stock, or reports out-of-stock.
- `notification`: receives the event and prepares customer notifications.

A possible package layout is:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderService.java
│   └── OrderPlaced.java
├── inventory/
│   └── ReserveInventoryOnOrderPlaced.java
└── notification/
    └── NotifyCustomerOnOrderPlaced.java
```

Conceptual business diagram:

```mermaid
flowchart LR
    Client[User] --> Order[order]
    Order -- "OrderPlaced (event)" --> Inventory[inventory]
    Order -- "OrderPlaced (event)" --> Notification[notification]
    Inventory --> Warehouse[(Data store)]
    Notification --> Sender[Notification service]
```

**Note on the diagram:** the `OrderPlaced` arrow represents a business publish/subscribe relationship. It does **not implicitly** mean a synchronous Java call or a static dependency edge in the same direction. For example, a listening module may need to reference the public event type of `order`, whereas `order` does not need a direct reference to `inventory`'s handler class.

Let's distinguish the information sources:

| Tool or Signal | Question Answered | Key Limitation |
| --- | --- | --- |
| **Module graph / module docs** | Which modules exist? What are the APIs and static dependencies between them? | Does not show which actual requests ran or how long they took. |
| **Actuator** | How is the running application behaving? Which endpoints and measurements are exposed? | May only show aggregated state, without the path of a specific request. |
| **Metrics** | How are throughput, latency, error count, and backlog changing? | Aggregated data is usually insufficient to reconstruct a single transaction. |
| **Distributed tracing** | Which instrumented steps did a request pass through, and how long did each step take? | Only shows recorded steps and sampled traces. |
| **Logs with trace ID** | Where did a specific error or business decision occur? | Depends on log quality and context propagation across threads. |
| **Event publication registry** (when configured) | Which publications are pending, completed, or need reprocessing? | Does not replace measuring business processing time or observing external systems. |

No single source is the "complete truth." Observability delivers value when it connects **intended structure**, **actual behavior**, and **business outcomes**.

## 3. Documenting Module Boundaries: Knowing What *Should* Happen

Spring Modulith models application modules from the application structure and can verify dependency rules. In the project's tests, we can verify boundaries and export architecture documentation:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModularityDocumentationTests {

    @Test
    void verifyAndDocumentModules() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.verify();
        new Documenter(modules).writeDocumentation();
    }
}
```

`ApplicationModules.of(...)` discovers the modules, `verify()` checks the architectural constraints supported by Spring Modulith, and `Documenter` generates documentation describing their structure and relationships. Running this example requires dependencies for Spring Modulith Core, documentation (`spring-modulith-docs`), and JUnit in test scope, matching the project's compatible BOM/version.

The module graph helps answer:

- Does a module call into another module's internals outside its public API?
- Are direct dependencies valid according to module definitions and named interfaces?
- After a refactoring, did any unwanted dependency or cycle appear?

This is **static verification** that can run in CI without real traffic. It does not prove that calls actually occur in production, that listeners received events, or that a request meets its SLA. Answering those questions requires runtime observation.

## 4. Actuator: Looking Into a Live Spring Boot Application

Spring Boot Actuator provides management endpoints and access to health and metrics. When the corresponding Spring Modulith Actuator integration is present, the `modulith` endpoint can provide information about discovered application modules. Endpoint availability depends on your application's **version and dependencies**; verify the actual endpoint list via `/actuator`.

Example configuration for a **development environment**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
```

Check them one by one:

```bash
curl http://localhost:8080/actuator
curl http://localhost:8080/actuator/health
curl http://localhost:8080/actuator/modulith
curl http://localhost:8080/actuator/metrics
```

Here `health` returns health status, `metrics` lists registered meters, and `modulith` (if provided and exposed) describes the module structure. **The JSON payload and available meters may vary across versions**. A `404` response from an endpoint may mean the dependency is missing, the endpoint does not exist in the version in use, or it is not exposed; it is not enough to conclude that no modules exist.

In production, expose only the endpoints needed by your monitoring system and enforce authentication, authorization, or network restrictions. A module graph can reveal internal structure, and other management endpoints may contain sensitive data. Exposing endpoints is an operational decision, not a prerequisite for having a modular architecture.

## 5. Observing Calls Across Module Boundaries with Tracing

With Spring Modulith, adding the observability integration (typically via `spring-modulith-starter-insight` in supported versions) enables recording telemetry when calls cross application module APIs/beans. The foundation of this approach is **Micrometer Observation**; when a tracing bridge and exporter are configured, observations can become spans in a tracing system.

An illustrative set of dependencies for a Spring Boot application using Maven with compatible version management:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

The coordinates above **omit explicit versions**: use the appropriate Spring Boot / Spring Modulith BOM. Depending on the version, a starter may already pull in some dependencies transitively, so inspect the dependency tree to avoid duplicates. To view traces in a backend like Jaeger or Tempo, you must also configure an OTLP endpoint and run an active collector. Having Actuator or Micrometer on the classpath **does not automatically mean** traces are exported externally.

When a request enters from a REST controller into an `order` service and calls another module's public API, tracing helps identify:

- **Trace**: the logical path of a request; typically carries a `traceId` to link steps together.
- **Span**: an instrumented segment with a start time, end time, status, and parent/child relationships when context is properly propagated.
- **Span attributes**: general metadata such as module name, operation, and outcome, depending on instrumentation.

Illustrative trace example (not fixed Spring Modulith span names or output):

```text
traceId = 7f3a... (example)

HTTP POST /orders                 120 ms
└── order.submit                   80 ms
    └── inventory.checkAvailability 25 ms
```

A trace tells us **there was an observed call** from `order` to `inventory`. It does not show every call for every user: sampling may drop traces; internal calls, same-bean self-invocation, uninstrumented code, or out-of-process operations may not emit corresponding spans. Always compare trace results against the module graph and instrumentation configuration.

### Distinguishing Observation, Metric, and Span

An *observation* is a contextual measurement point. Depending on the configured registries/handlers, an observation can produce a **timer/counter** for aggregation and a **span** for tracing. Not every metric creates a span, and having a span does not automatically mean a queryable metric was exported. Metrics require proper names, attributes, and a collection backend.

If an important business step is not automatically instrumented, we can define a custom observation:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

class ReservationService {

    private final ObservationRegistry registry;

    ReservationService(ObservationRegistry registry) {
        this.registry = registry;
    }

    void reserve(java.util.UUID orderId) {
        Observation.createNotStarted("inventory.reserve", registry)
                .lowCardinalityKeyValue("module", "inventory")
                .observe(() -> doReserve(orderId));
    }

    private void doReserve(java.util.UUID orderId) {
        // Execute stock reservation logic and record errors on failure.
    }
}
```

`module=inventory` has a finite set of values, making it suitable as a metric tag. **Do not** use `orderId`, email, or `traceId` as metric tags: every new value creates a new time series, causing cardinality explosion and higher storage costs. When you need to trace a specific order, use controlled logging or span attributes that comply with your data policy.

## 6. Monitoring Asynchronous Interactions via Application Events

In modularization, events are commonly used so the publishing module does not have to call every consuming module directly. A simple example:

```java
// com.example.shop.order.OrderPlaced
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId) { }
```

```java
// com.example.shop.order.OrderService
@Service
class OrderService {

    private final ApplicationEventPublisher publisher;

    OrderService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID orderId) {
        // Persist the order within the order module's transaction.
        publisher.publishEvent(new OrderPlaced(orderId));
    }
}
```

```java
// com.example.shop.inventory.ReserveInventoryOnOrderPlaced
@Component
class ReserveInventoryOnOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Reserve stock; on error, throw an exception so the publication/retry
        // mechanism (if configured) can detect it.
    }
}
```

In this example, the relevant Spring imports are `ApplicationEventPublisher`, `@Service`, `@Component`, `@Transactional`, and `org.springframework.modulith.events.ApplicationModuleListener`; `OrderPlaced` is the public event type API of the `order` module.

`@ApplicationModuleListener` supports transactional event listeners, typically executing asynchronously after the publishing transaction commits. Consequently, **the HTTP request may finish before `inventory` completes stock reservation**. A `200` or `201` response for creating an order does not prove that downstream event-driven actions succeeded. This asynchrony and transaction boundary is precisely why publications and consumers need separate monitoring.

```mermaid
sequenceDiagram
    participant User as Client
    participant Order as order
    participant DB as Database
    participant Inventory as inventory
    participant Notification as notification

    User->>Order: POST /orders
    Order->>DB: Save order
    Order->>Order: publish OrderPlaced
    Order->>DB: Commit transaction
    Order-->>User: Order creation response
    Note over Order,Inventory: After commit, listeners may run asynchronously
    Order-->>Inventory: OrderPlaced
    Order-->>Notification: OrderPlaced
    Inventory->>DB: Reserve stock
    Notification->>Notification: Send notification
```

For reliable operations, examine **two layers of signals**:

1. **Publication lifecycle:** number of events published, pending publications, completed, failed, and retried. Spring Modulith provides the *Event Publication Registry* and suitable persistence implementations when added/configured. Simply having an event class or listener annotation **does not automatically guarantee every publication is durably persisted**.
2. **Consumer processing:** actual processing duration, success/failure counts, timeouts, and impact on downstream systems. Measure each consumer/module separately so a slow consumer is not masked by aggregate metrics.

For example, if a publication was dispatched but `inventory` throws an exception, we need to know whether the publication is stuck or incomplete, its retry count, and whether recovery action is required. Depending on the publication persistence backend and operational policy, statuses and replay tools will differ; never silently assume *exactly-once* semantics or unbounded automatic recovery.

### Measuring Consumer Duration and Errors with Micrometer

We can use `Timer` to build an application-defined metric **independent of built-in metric names in a specific Spring Modulith version**:

```java
@Component
class ReserveInventoryOnOrderPlaced {

    private final MeterRegistry meters;

    ReserveInventoryOnOrderPlaced(MeterRegistry meters) {
        this.meters = meters;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";

        try {
            reserve(event.orderId());
        } catch (RuntimeException exception) {
            outcome = "failure";
            throw exception;
        } finally {
            sample.stop(Timer.builder("shop.module.event.processing")
                    .description("Event processing duration by module")
                    .tag("consumer_module", "inventory")
                    .tag("event_type", "OrderPlaced")
                    .tag("outcome", outcome)
                    .register(meters));
        }
    }

    private void reserve(java.util.UUID orderId) {
        // Execute actual business logic here.
    }
}
```

The snippet above uses `io.micrometer.core.instrument.MeterRegistry` and `Timer` alongside the Spring Modulith annotation. It measures **each listener invocation**, including retries; therefore `count` reflects execution attempts, **not necessarily unique events**. Counting unique successful orders requires idempotency rules and a corresponding business data source.

Questions this metric can answer: "How many invocations did the `inventory` consumer process?", "When did the failure rate start climbing?", "Is p95 latency unusually high?" Only compute p95 if the metrics system is configured with appropriate histograms/percentiles; a plain timer alone does not guarantee the backend can compute fleet-wide p95.

## 7. Context Propagation: Why Traces Can Break

In a synchronous call on a single thread, tracing context is usually easy to maintain. When switching to `@Async`, an `Executor`, a reactive pipeline, or a message broker, the executing thread may change while trace/log context is tied to the execution context. Without proper context propagation, you will see:

- The HTTP request has `traceId=A`, while the async listener has `traceId=B` or no trace ID at all.
- `inventory` logs cannot be filtered under the same trace as `order` logs.
- The trace backend displays disconnected segments, making end-to-end latency comparisons harder.

In Spring Framework versions that support `ContextPropagatingTaskDecorator`, an executor running asynchronous tasks can be configured to carry context upon task submission:

```java
@Configuration
@EnableAsync
class AsyncExecutionConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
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

The types above come from Spring configuration (`@Configuration`, `@Bean`, `@EnableAsync`), `ThreadPoolTaskExecutor`, and `org.springframework.core.task.support.ContextPropagatingTaskDecorator`. You need the compatible Micrometer Context Propagation dependency; configure the executor actually used by the listener and verify the trace after execution. In projects that already define their own executor, configure the decorator on **that exact executor**, rather than creating a new bean and assuming all tasks will use it.

**Important:** propagating tracing context does not merge two transactions into one, does not guarantee the event was processed, and does not automatically preserve continuous traces across a message broker. For Kafka/RabbitMQ or outbound HTTP calls to other services, you need the trace header injection/extraction mechanism of the respective instrumentation library. Trace IDs should be used to **correlate operational signals**; transaction IDs, idempotency keys, and event IDs address separate business requirements.

## 8. Combining Signals to Find Root Cause

Scenario: a customer creates an order successfully, yet stock is not reserved, while operations sees low HTTP order-creation latency.

| Investigation Step | Data to Inspect | What to Determine |
| --- | --- | --- |
| 1. Check module diagram | Module graph, APIs, and event types | Is `inventory` actually the intended consumer of `OrderPlaced`? |
| 2. Check order flow | HTTP metrics, `order` trace, logs by trace ID | Did the order-creation transaction and event publication execute? |
| 3. Check publications | Registry and publication data if configured | Is the event pending, completed, or in a failed state? |
| 4. Check listener | `shop.module.event.processing`, error logs, listener trace/span | Did the consumer run, time out, or throw an exception? |
| 5. Check context boundary | Trace ID before/after async task | Are two traces disconnected due to missing propagation, or did it never run? |
| 6. Check business outcome | Order and stock reservation state in primary data store | Was stock reserved once, and is compensation or retry needed? |

For example: the HTTP trace completes in 90 ms, while the `inventory` timer records multiple failures after 2 seconds. This indicates the issue lies in the **post-commit consumer**, not necessarily the order-creation endpoint. If the registry has incomplete publications, prioritize inspecting exceptions and retry configuration; if no publication records exist, inspect event publishing, listener registration, and persistence configuration. Do not infer root cause solely from a CPU graph or a single sampled trace.

### Recommended Operational Metrics Set

An effective dashboard can be organized into: request latency/error rate; latency at module boundaries; invocation and error counts per consumer; pending/overdue publications (if using a persistent registry); and log–trace linking to drill down from aggregate anomalies to concrete examples. Thresholds should be derived from actual SLAs/SLOs and load characteristics—there is no single default threshold suitable for every system.

## 9. Limitations to Keep in Mind

1. **A valid module graph does not mean the system runs correctly.** Dependency checks cannot catch all business bugs, slow SQL, network failures, or un-triggered tasks.
2. **Clean traces do not prove every request is healthy.** Sampling and uninstrumented points can hide critical parts of the execution path.
3. **Having metrics does not mean knowing the root cause.** Metrics reveal trends; traces/logs and business data explain individual cases.
4. **Published does not mean successfully consumed.** Track the publication lifecycle, listener execution counts, retries, and final business state.
5. **Propagating trace context does not replace idempotency.** A consumer may be invoked again; business logic must tolerate duplicate delivery when retry/at-least-once mechanisms apply.
6. **Meter names, spans, endpoints, and settings depend on version.** Inspect your dependency tree, Actuator endpoint list, and actual metrics before writing fixed alerts or dashboards.
7. **Observability has cost and security implications.** Bound cardinality, sampling, and personal data in logs/attributes; restrict access to management endpoints.

## 10. Self-Verification Practice

Apply these steps to an application with at least two modules, one synchronous call across a module API, and one event listener:

1. Run the `ApplicationModules.verify()` test and generate documentation with `Documenter`; note the expected modules, APIs, and dependency edges.
2. Start the application with Actuator; list endpoints at `/actuator`, and cross-check module information if the `modulith` endpoint is available.
3. Enable observability/tracing appropriate for your version; send a request that crosses a module boundary; locate the trace and compare the observed path with the module graph.
4. Publish an application event and measure the listener with a `Timer`; intentionally trigger an error in the consumer in a test environment to verify failure metrics, logs, and publication status if a registry is configured.
5. Run the listener asynchronously; compare trace IDs before and after enabling context propagation. Verify that the listener actually uses the configured executor.
6. Write down an assessment listing **what is observable**, **what is not yet instrumented**, and **which business evidence needs further verification**.

Ask yourself: If the HTTP request returns success while the listener fails, which signal catches it? If the trace shows `order` without `inventory`, could the cause be no call made, missing instrumentation, missing propagation, or sampling? If the module graph shows `order` does not reference `inventory`, how can `inventory` still handle events from `order`?

## 11. Summary

Spring Modulith helps express and verify **application module boundaries** through module graphs and architecture documentation. Spring Boot Actuator, Micrometer, tracing, and application event processing signals help observe **execution paths and outcomes at runtime**. Putting both views side by side lets you uncover unexpected interactions, bottlenecks, and post-commit failures while distinguishing architectural bugs from operational faults. The greatest value comes from connecting **module → call/event → metric/trace/log → business state**, and validating every conclusion with appropriate evidence.
