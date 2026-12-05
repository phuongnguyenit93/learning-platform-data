# Tracing a Flow Across Multiple Modules

A Spring Boot application split into multiple application modules typically still runs inside a **single JVM process**. Therefore, when a request goes from `orders` to `inventory` and then publishes an event for `notifications` to handle, there is no HTTP call between modules for distributed tracing tools to automatically recognize all boundaries. Spring Modulith helps expose **module boundaries** and creates observability spans at interaction points, working with Micrometer Tracing, Spring Boot Actuator, and a trace backend to answer: *which modules did a request pass through, how long did each point take, and is the asynchronous flow still linked to the original request?*

This lesson belongs to the **Multiple Modules** chapter of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`: using Spring Modulith to document application module boundaries, observe interactions within a Spring Boot application, and verify architecture through the module graph, Actuator, event metrics, tracing, and context propagation.

## 1. Scenario: An Order Passing Through Three Modules

Consider an e-commerce application with three application modules:

- **`orders`**: receives an HTTP POST to create an order, persists the order state, and publishes an `OrderPlaced` event.
- **`inventory`**: exposes a public API `InventoryOperations` to reserve stock; `orders` calls it synchronously via a Spring bean.
- **`notifications`**: receives the `OrderPlaced` event after the order-creation transaction commits, then sends a notification asynchronously.

```mermaid
flowchart LR
    U["Client"] -->|"HTTP POST /orders"| O["orders: OrderManagement"]
    O -->|"call bean API synchronously"| I["inventory: InventoryOperations"]
    O -->|"publish OrderPlaced"| E["ApplicationEventPublisher"]
    E -->|"@ApplicationModuleListener, async / after commit"| N["notifications: NotificationListener"]
    O -.->|"transaction commit"| DB[("Orders DB")]
```

*Assumption*: a transaction manager is configured, and reserving stock plus saving the order have a consistency mechanism aligned with business rules. The diagram illustrates module relationships; actual transactional consistency must be designed separately if `inventory` and `orders` use independent data stores or transactions.

On the trace backend, we want to observe a path similar to this:

```text
Trace <trace-id>
└─ HTTP SERVER POST /orders
   └─ orders / OrderManagement.place(...)
      └─ inventory / InventoryOperations.reserve(...)
   └─ [after commit] notifications / NotificationListener.on(...)
      [only stays in the same trace when context is propagated at the right time]
```

The spans above represent the **expected shape**, not a guarantee of exact span names or parent-child structures across all versions. Spring Modulith records calls entering a **module API** and instrumented event listeners; it does not generate a span for every Java method. Spans inside a module only appear when the library or application provides corresponding instrumentation.

### Three Questions to Distinguish

| Question | Appropriate tool | What can be concluded |
|---|---|---|
| Which module is **allowed** to depend on which module? | `ApplicationModules`, module graph, `verify()` | Static relationships and boundary rules at analysis time |
| Which modules **actually executed** in this request? | Micrometer trace, Spring Modulith module spans | The actual path of a sampled and instrumented request |
| How many events were published and did listeners succeed? | Event metrics, application logs, Event Publication Registry if configured | Publish counts and delivery/processing status; publish metrics do not equal completed processing |

A trace does not replace architectural testing: it only sees execution paths that occurred, within the limits of instrumentation and sampling. Conversely, the module graph may contain a valid dependency that a specific request never traverses.

## 2. Project Setup and Module Structure

The example uses **Spring Boot 4.x + Spring Modulith 2.x**, Java, and Gradle. Actual version management should be governed by the Spring Boot BOM together with the Spring Modulith BOM matching your project's version matrix. Core dependencies:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")

    // Actuator + Spring Modulith module endpoint + module observability.
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")

    // Micrometer Tracing + OpenTelemetry exporter via Spring Boot 4.
    implementation("org.springframework.boot:spring-boot-starter-opentelemetry")
}
```

`spring-modulith-starter-insight` provides Spring Modulith's Actuator and observability integration; `spring-boot-starter-opentelemetry` provides tracing and export support for Spring Boot 4. Libraries do not launch a collector by themselves: you need an OpenTelemetry Collector, Tempo, Jaeger, or a compatible backend running to receive telemetry.

**Version differences to check:**

| Version stack | Common configuration points |
|---|---|
| Spring Boot 4.x + Spring Modulith 2.x | `spring-modulith-starter-insight` or `spring-modulith-observability-core`; Spring Boot 4 provides `spring-boot-starter-opentelemetry` |
| Spring Boot 3.x + Spring Modulith 1.x | `spring-modulith-starter-insight` or `spring-modulith-observability`; configure Micrometer Tracing bridge/exporter per Boot 3 documentation |
| Spring Boot Actuator only | Basic HTTP/JVM/metrics observation; **no module-level spans by default** without Spring Modulith observability |

Avoid copying artifacts or properties verbatim from Boot 4 to Boot 3; dependency coordinates and context propagation properties in particular change across generations.

The package layout places each module as a root package directly under the application package:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderController.java
│   ├── OrderManagement.java
│   └── OrderPlaced.java
├── inventory
│   ├── InventoryOperations.java
│   └── internal
│       └── InventoryManagement.java
└── notifications
    └── NotificationListener.java
```

Under Spring Modulith's default module model, `orders`, `inventory`, and `notifications` are three application modules. Each module's root package is its **default API**; classes in `inventory.internal` are internal. Hence, `orders` depends on `inventory.InventoryOperations` rather than directly injecting `inventory.internal.InventoryManagement`.

Bootstrap Spring Boot and enable asynchronous processing:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

## 3. Building the Flow Across Module Boundaries

First, `inventory` exposes an interface in its API package:

```java
package com.example.shop.inventory;

public interface InventoryOperations {
    void reserve(String sku, int quantity);
}
```

An implementation of the interface can live in `inventory.internal` and be annotated with `@Service`. In a real system, `reserve()` checks stock, records a reservation, and throws a business exception if inventory is insufficient.

`orders` holds a public event type that other modules can subscribe to:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

Order placement business service:

```java
package com.example.shop.orders;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.inventory.InventoryOperations;

@Service
public class OrderManagement {

    private final InventoryOperations inventory;
    private final ApplicationEventPublisher events;

    public OrderManagement(InventoryOperations inventory,
                           ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    @Transactional
    public UUID place(String sku, int quantity) {
        inventory.reserve(sku, quantity); // orders -> inventory (sync)

        UUID orderId = UUID.randomUUID();
        // Assumption: persist Order here in the current transaction.

        events.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
```

An HTTP controller invokes `OrderManagement`, creating an entry span for the inbound HTTP request when tracing is configured. `orders` calls `inventory` via its public API; this is where Spring Modulith can create a module span describing the boundary crossing.

The `notifications` module handles the event:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderPlaced;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationListener {

    private static final Logger log =
            LoggerFactory.getLogger(NotificationListener.class);

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        log.info("Handling OrderPlaced for orderId={}", event.orderId());
        // Call the email/notification adapter with appropriate retry/idempotency.
    }
}
```

`@ApplicationModuleListener` is Spring Modulith's shortcut for an asynchronous transactional listener running in a new transaction (equivalent to combining `@Async`, `@TransactionalEventListener`, and `@Transactional(REQUIRES_NEW)`). The listener typically starts after the event-publishing transaction commits. If the order-creation transaction rolls back, an after-commit listener will not process that event.

**Testing note:** the example intentionally omits entity/repository classes, the `InventoryOperations` implementation, and the transaction manager. To run end-to-end, add those components; to inspect traces, operations must actually execute through Spring beans and be triggered by HTTP requests sent to the application.

## 4. Enabling Tracing, Actuator, and Exporting Telemetry

A sample `application.yml` for **Spring Boot 4.x** in a development environment:

```yaml
spring:
  application:
    name: shop-modulith
  task:
    execution:
      propagate-context: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    otlp:
      endpoint: http://localhost:4318
```

What these lines mean:

1. `spring.application.name` identifies the application in the tracing backend and logs.
2. `spring.task.execution.propagate-context: true` lets Spring Boot 4 propagate observation/tracing context through the auto-configured `AsyncTaskExecutor`, which is especially important for `@Async`.
3. `management.tracing.sampling.probability: 1.0` samples 100% for easy verification **in development**. Production must tune sampling rates based on load, storage cost, and security requirements.
4. `management.opentelemetry.otlp.endpoint` defines the **base URL** of the OTLP HTTP collector in Spring Boot 4; the export mechanism can append signal paths like `/v1/traces`. If configuring `management.opentelemetry.tracing.export.otlp.endpoint` separately, verify the full endpoint path for your transport type.
5. `management.endpoints.web.exposure.include` exposes only the needed endpoints in dev. Production must restrict network exposure, authentication, and authorization for Actuator; in particular, `/actuator/modulith` discloses internal application structure.

Do not confuse these three components:

```mermaid
flowchart LR
    A["Spring Boot + Spring Modulith Application"] -->|"Micrometer observations / spans"| B["OpenTelemetry exporter"]
    B -->|"OTLP HTTP / gRPC"| C["OTel Collector"]
    C --> D["Tempo / Jaeger / backend"]
    A -->|"Actuator HTTP"| E["/actuator/modulith and /actuator/metrics"]
```

Actuator exposes structural information and metrics directly over management HTTP. The trace backend displays span trees and latency over time. Seeing `/actuator/modulith` respond **does not prove** that the exporter has successfully shipped spans.

### Checking Actuator and Metrics

After starting the application:

```bash
curl -s http://localhost:8080/actuator/modulith
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

The `/actuator/modulith` endpoint describes modules, `displayName`, `basePackage`, dependencies, and dependency types. Dependency types commonly include `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER`.

For event observation, Spring Modulith can record:

- `module.events.published`: counter of published domain events, with tags such as `module.identifier`, `module.name`, and `module.event.type`.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: per-event-type metric (named dynamically by module and event).
- Module entry spans carry attributes such as `module.identifier`, `module.name`, `module.method`, and `module.invocation-type` (e.g., `bean` or `event listener`).

Metrics may not appear yet if no event has been published or if the appropriate instrumentation/registry is missing. In Prometheus, metric names are usually normalized; do not assume the displayed name matches the Micrometer name character-for-character.

**Do not interpret the count of published events as the count of emails successfully sent.** Tracking listener outcomes requires business metrics, tracing the notification delivery steps, and the Event Publication Registry (if durable persistence is enabled).

## 5. How to Read a Specific Request Trace

Trigger an order creation request, for example:

```bash
curl -X POST http://localhost:8080/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"BOOK-123","quantity":1}'
```

This command assumes the application has an `OrderController` exposing `POST /orders` and mapping the payload to `OrderManagement.place(...)`. During testing, use a known order ID or correlation ID to locate records easily in logs instead of relying solely on timestamps.

In the trace UI:

1. Find the `shop-modulith` service and the `POST /orders` request.
2. Open the trace and identify the **root/server span**; inspect `traceId`, start time, duration, and error status.
3. Locate the span entering the `orders` public API and then the span crossing into `inventory`. Inspect the `module.identifier` or `module.name` tag.
4. Check whether a span for the `notifications` listener exists. Because the listener executes after commit, it may start after the HTTP response has already returned.
5. If the listener appears in a separate trace, cross-check logs, `orderId`, parent span, and context propagation before concluding data loss.
6. Compare processing duration and invocation count; a retried event may show up across multiple executions, even in different traces.

Expectation table:

| Boundary | Sign on trace | Investigate when |
|---|---|---|
| HTTP → `orders` | HTTP server span and module entry span if the API is instrumented | Only HTTP span appears, missing `orders` even though insight is enabled |
| `orders` → `inventory` | Module span with `inventory`'s `module.identifier` | Reserve logs appear without a module span, or an internal class was called directly |
| Publish `OrderPlaced` | Event metric increments; spans may appear in related handling code | Metric fails to increment even though the publisher ran |
| Event → `notifications` | Listener span/log linked to the order/trace | Trace breaks at executor, listener never runs, or retry runs in a later session |
| Notification → external HTTP | HTTP client span and context propagation to external service | Traces split when using an uninstrumented standalone HTTP client |

### Parent-Child Spans Are Not a Strict Business Sequence

Two spans belonging to the same trace do not mean all work ran in the same database transaction or thread. A post-commit listener can have a span starting later; a retry after a restart cannot be guaranteed to share the in-memory trace context of the original HTTP request.

When comparing latencies, note:

- **Span duration** reflects the elapsed span interval, not necessarily CPU time.
- **Total trace duration** can include gaps between asynchronous steps.
- **A missing span** may be caused by sampling, instrumentation, propagation, the exporter, or a call site not on a module API; it is not enough evidence to claim the method never ran.
- **A successful span** does not prove a business side effect succeeded if code catches an exception and returns a "success" result.

## 6. Context Propagation: Preserving Traces Across Threads

Micrometer typically stores the active context bound to a thread (via `ThreadLocal` and matching context mechanisms). When `@Async` dispatches work to a thread pool, the new thread does not automatically inherit the full observation context. Common outcome:

```text
HTTP thread                   Async worker
traceId = aaa                 traceId = bbb  (or empty)
orders.place() -- publish --> NotificationListener.on()
       |                         |
       +---- lost parent/context --+
```

To solve this properly in Spring Boot 4 when using Boot's auto-configured `AsyncTaskExecutor`, enable:

```yaml
spring:
  task:
    execution:
      propagate-context: true
```

If **configuring an executor manually**, attach `ContextPropagatingTaskDecorator` to the exact executor used by `@Async`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncTracingConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("module-events-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

This example defines `taskExecutor` as the default executor for `@Async` in typical setups; if the application uses `@Async("anotherExecutor")` or a custom `AsyncConfigurer`, **you must configure the exact executor actually used**, including any executor created by a library.

`ContextPropagatingTaskDecorator` captures and restores observation context around tasks; do not manually copy `MDC` while ignoring trace scopes. Doing so easily yields logs with a `traceId` whose spans lack the proper parent, or leaks MDC into subsequent tasks without cleanup.

### Reactor, HTTP Client, and Broker Cases

- **Reactor:** when using reactive pipelines, check `spring.reactor.context-propagation: auto` and scheduler hops. Reactor's `Context` is not the same as `ThreadLocal`.
- **Outbound HTTP:** use Spring Boot auto-configured `RestClient.Builder` or `WebClient.Builder` so instrumentation injects trace context into headers automatically. Standalone clients may lack instrumentation.
- **Message brokers:** to trace across Kafka/RabbitMQ/queues, propagate and restore context via message headers using matching instrumentation; passing an event object in-JVM differs from sending a message through a broker.
- **Scheduled jobs/replays:** when a task is re-executed from the database or on application restart, the old HTTP request context has already ended; use a durable **business correlation ID** to connect events and outcomes rather than assuming every attempt shares one trace ID.

When validating propagation, verify by comparing the `traceId` in logs at `OrderManagement.place` and `NotificationListener.on` for at least one 100%-sampled request. Then fire multiple concurrent requests to catch context bleed across threads.

## 7. Tracing and Event Publication Registry Have Different Jobs

`@ApplicationModuleListener` runs asynchronously after commit, introducing a risk: the application crashes or the listener fails after the source transaction is done. Tracing only shows what occurred within collected telemetry; **it does not guarantee delivery**.

Spring Modulith provides the **Event Publication Registry** to record event publications for transactional listeners and support recovering incomplete publications when configured with appropriate persistence (such as the JDBC/JPA starter). Registry data helps answer:

- Which events were recorded for a specific listener?
- Did the listener finish, or is it still pending/failed?
- Does the publication need resubmission, and how many times has it been attempted?
- Are old publications stuck after a crash or deployment?

In Spring Modulith 2.x, the registry models a publication lifecycle; states can include `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED` (alongside version-specific states). Never assume durable persistence is active just because `@ApplicationModuleListener` is present.

Classification table:

| Signal | What it detects | What it does not guarantee |
|---|---|---|
| Module span | API/listener method execution and observed duration | That the transaction committed or the notification reached the recipient |
| `module.events.published` | Number of times the app published events (per active instrumentation/metrics) | That each listener processed the event once |
| Event Publication Registry | Per-listener publications, processing status, and recoverability | Exactly-once side effects on external services |
| Business correlation ID / idempotency key | Tracing the same order across retries, separate traces, or restarts | Automatic retry control or deduplication without an idempotency mechanism |

For sending emails, payments, or warehouse dispatches, a listener can be invoked more than once. Design idempotent handlers keyed on business identifiers and record side-effect execution state. Never use `traceId` as an idempotency key: the same business operation may execute across multiple distinct traces.

## 8. Cross-Checking the Module Graph Against Running Flows

To avoid relying solely on traces, combine them with module graph verification. In a test source set with matching Spring Modulith test support, you can construct the module model:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks Spring Modulith's modular rules (such as illegal dependencies and cycles depending on configuration). This test requires the proper Spring Modulith core/test API dependencies and the `ShopApplication` class present in the project.

To generate graph documentation for review:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void writeModuleGraph() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

`Documenter` belongs to the Spring Modulith docs dependency used during test/build; its default outputs are build-time documentation snippets/diagrams, not runtime traces. Use the module graph, `/actuator/modulith`, and traces together for cross-checking:

1. The graph/Actuator shows `orders` has a `USES_COMPONENT` dependency on `inventory`, and `notifications` has an `EVENT_LISTENER` dependency on `orders`'s event (depending on code organization).
2. The `POST /orders` trace shows whether `orders → inventory` ran and how long it took.
3. Metrics and listener traces/logs show whether the event was published and handled.
4. If a trace reveals a call into another module's internal class, re-check dependency rules; traces are an investigative signal, not a replacement for `verify()`.

## 9. Test Scenarios to Verify Cross-Module Tracing

| Scenario | How to trigger | Outcome to observe |
|---|---|---|
| Synchronous via API | POST a valid order; `orders` calls `InventoryOperations` | `inventory` module span appears with no boundary violation |
| Asynchronous after commit | Create order successfully; wait for listener processing | Event metric increments; `notifications` has log/span; link to root trace depends on propagation |
| Lost context in `@Async` | Temporarily use an executor without the decorator in tests | Listener may lack parent trace or get a different trace ID; recovers once decorator is configured |
| Transaction rollback | Trigger an error before commit | After-commit `@ApplicationModuleListener` does not process the rolled-back event |
| Listener failure | Simulate email delivery failure | Error appears in span/log; if registry is enabled, incomplete/failed publication can be retried |
| Replay after restart | Resubmit persisted publication | May produce a new trace, while `orderId`/correlation ID still links history |
| Low sampling | Lower sampling probability in staging | Some requests disappear from trace UI while metrics/logs still record them |
| Concurrent requests | 50 orders with distinct orderIds | Trace/logs of order A never bleed into listener execution for order B |
| Actuator enabled | GET `/actuator/modulith` | JSON accurately lists modules and static relationships; endpoint is secured |

### Diagnosing Broken Traces

**Only HTTP span visible, module spans missing.** Check `spring-modulith-starter-insight` or the version-matched observability artifact, verify instrumentation is enabled, and confirm the method goes through a Spring-managed bean proxy across a module API. Self-invocation within the same bean is not a new proxied boundary call.

**No traces appear in the backend.** Check sampling, OTLP endpoint, credentials, collector, exporter queue, and mismatches between port 4317 (commonly OTLP gRPC) and port 4318 (commonly OTLP HTTP). An active Actuator endpoint does not prove network export succeeded.

**Listener logs exist, but trace ID is empty/different.** Check `@EnableAsync`, the actual executor, task decorator or `spring.task.execution.propagate-context`, broker/job handling, and when the listener fired. Correlate by `orderId` before concluding an event was lost.

**Duplicate span names or double-counted latency.** Check Spring Modulith's automatic instrumentation against custom `@Observed`/`@NewSpan` annotations placed on the same method. You do not need `@Observed` on every module API if Spring Modulith already creates the required spans.

**Event metric increments, but no notification appears.** Separate publishing, dispatch, listener execution, and external side effects. Inspect the Event Publication Registry, listener exceptions, retry/idempotency logic, and external API status.

**One request generates multiple traces.** Check propagation across task/broker boundaries, sampling, post-restart replays, and code or jobs explicitly starting a new trace. Use a business correlation ID to stitch together a single business journey when one continuous trace cannot be maintained.

## 10. Adoption Workflow in Enterprise Systems

1. **Lock down architecture:** define the module graph, public APIs, event contracts, synchronous flows, and async boundaries; add `ApplicationModules.verify()` tests.
2. **Enable baseline signals:** Actuator, module insights, Micrometer Tracing, exporter, and a trace backend compatible with your Boot/Modulith versions.
3. **Pick a meaningful flow:** e.g., order POST → reserve stock → publish event → send notification. Attach `orderId`/correlation ID to correlate logs.
4. **Enable sampling in test environments:** pick a rate high enough to follow complete paths; verify module spans and tags.
5. **Verify propagation:** across `@Async`, Reactor, HTTP clients, brokers, and scheduled/replay jobs; use `TaskDecorator` or the official corresponding mechanism.
6. **Verify reliability:** cross-check event publish metrics against listener outcomes, Event Publication Registry, retries, and idempotency.
7. **Measure bottlenecks:** identify slow module spans, separate I/O time from internal processing; compare p95/p99 and error rates before/after changes.
8. **Enforce data governance:** avoid attaching personal data, emails, tokens, or unbounded IDs as metric labels; secure Actuator and the trace backend; tune sampling and retention to load.

### Self-Assessment Checklist

- [ ] Have a module diagram and clearly understand the difference between static module dependencies and runtime traces.
- [ ] Have at least one HTTP request producing a trace containing spans crossing a module API.
- [ ] Verified `/actuator/modulith` and event metrics; understand that publish metrics do not prove listener completion.
- [ ] Tested `@ApplicationModuleListener` after commit and on rollback.
- [ ] Configured proper context propagation on the actual executor with no trace bleed across concurrent requests.
- [ ] Have a business correlation ID / idempotency mechanism for listeners that may retry or replay.
- [ ] Have a diagnostic plan for missing spans caused by sampling, exporters, or instrumentation.
- [ ] Verified module boundaries with `ApplicationModules.verify()` and secured management endpoints.

### Official References

- [Spring Modulith — Production-ready Features (Actuator, module spans, event metrics)](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Spring Boot — Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
