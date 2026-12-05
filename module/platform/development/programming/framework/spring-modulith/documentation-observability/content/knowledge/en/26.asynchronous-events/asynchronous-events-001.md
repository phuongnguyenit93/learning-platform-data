# Tracing Event Publication and Event Listeners

## 1. Objectives and Context

In a Spring Boot application structured into **application modules** using Spring Modulith, a module typically notifies others of state changes via **application events**. Other modules register listeners to carry out their own tasks without directly calling internal classes of the publisher. When a listener runs asynchronously, execution no longer stays on the same thread, and completion occurs at a different time from the `publishEvent` call.

This lesson belongs to **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: using Spring Modulith to represent application module boundaries, combined with the **module graph**, Spring Boot **Actuator**, **event metrics**, **distributed tracing**, and **context propagation** to verify modular architecture at runtime. The focus of the **Asynchronous Events** chapter is tracing the path from event issuance (*event publication*) to when the *event listener* receives, processes, and confirms completion.

By the end of this lesson, you will be able to:

1. Distinguish between the `publishEvent` call, the transaction commit time, the start of listener execution, and the processing outcome.
2. Implement an example with two application modules communicating via events and `@ApplicationModuleListener`.
3. Configure Spring Modulith observability, Micrometer Observation/Tracing, Actuator, and a trace exporter.
4. Read traces/spans, logs, and metrics to trace publisher → listener, including across thread switches.
5. Use event IDs, correlation IDs, and the event publication registry to diagnose retries, listener failures, duplicates, and restarts.
6. Test both event publication and the actual side effects of an asynchronous listener.

**Technical scope:** Java 17+, Spring Boot 3.x, a Spring Modulith version compatible with the application's BOM, and Micrometer Tracing. Automatic span/metric names and exporter configurations may vary by version; verify them in your actual application. The examples use Spring application events within a single JVM process, without assuming Kafka or RabbitMQ.

## 2. Understanding the Four Milestones in the Event Lifecycle

Consider an order processing system with two modules:

- **orders:** records the order and publishes `OrderSubmitted`.
- **shipping:** listens for `OrderSubmitted` and creates a shipment request.

There are four milestones to measure and correlate:

| Milestone | Action | Observability Meaning |
| --- | --- | --- |
| T1 — Publication | `orders` calls `ApplicationEventPublisher.publishEvent(event)` | The event-publishing code has been invoked; does not prove the listener has completed |
| T2 — Commit | The order-saving transaction commits | `AFTER_COMMIT` listeners become eligible to be triggered |
| T3 — Dispatch / receive | Spring schedules the listener and a worker thread starts running | May be delayed due to executor queue, system load, or retry |
| T4 — Completion | `shipping` finishes processing and its own transaction commits | Side effects are persisted; the publication can be marked completed |

**Do not equate T1 with T4.** When logs record "published" right after `publishEvent`, the listener might still not have started, may have failed, or may be waiting in the executor. Likewise, a successful publisher span only indicates that the event-publishing code ran without error; it does not by default prove the entire business workflow succeeded.

~~~mermaid
sequenceDiagram
    autonumber
    participant HTTP as HTTP Controller
    participant O as orders / Transaction
    participant R as Event Publication Registry
    participant E as Spring Event Infrastructure
    participant X as Async Executor
    participant S as shipping / Listener

    HTTP->>O: submitOrder(...)
    O->>O: Save order
    O->>E: publishEvent(OrderSubmitted)
    E->>R: Register publication if registry is present
    Note over O,R: Event published inside transaction
    O->>O: Commit transaction
    E->>X: Trigger AFTER_COMMIT listener
    X-->>S: Start listener on another thread
    S->>S: Run business logic and commit new transaction
    S-->>R: Mark completed upon successful processing
~~~

The diagram illustrates the case of using an asynchronous listener in the `AFTER_COMMIT` phase with a configured event publication registry. Scheduling details and completion-recording mechanics depend on the implementation/version.

### How Do Synchronous, Asynchronous, and Transactional Listeners Differ?

| Listener Type | Timing / Thread | Key Points |
| --- | --- | --- |
| Standard `@EventListener` | Usually invoked immediately on `publishEvent` and on the same thread when the default multicaster is synchronous | Exceptions can propagate back to the publisher |
| `@Async` combined with `@EventListener` | Runs on an executor | Does not automatically wait for the publisher's transaction to commit |
| `@TransactionalEventListener(phase = AFTER_COMMIT)` | Triggered after the source transaction commits | By default skips the event if no matching transaction is active, unless `fallbackExecution` is enabled |
| `@ApplicationModuleListener` | Spring Modulith convenience annotation for event-driven application listeners, typically combining async execution, after-commit timing, and a dedicated transaction | Check semantics for the version and async configuration in use |

**`@ApplicationModuleListener`** in modern Spring Modulith releases is composed around the idea of `@Async` + `@TransactionalEventListener` + `@Transactional` with `REQUIRES_NEW` propagation: the publisher's transaction commits first, and the listener runs in its own transaction. This is a useful property for decoupling, but it also introduces a new observability boundary.

If business requirements mandate that the listener perform updates in the same transaction as the publisher, `@ApplicationModuleListener` cannot be treated as an equivalent substitute for a synchronous call. Choose a design consistent with data consistency and response-time requirements.

## 3. Designing Module Boundaries for Meaningful Traces

Illustrative layout:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderSubmitted.java            // Public event API of the module
│   ├── OrderApplicationService.java
│   └── internal
│       └── ...                        // Internal implementation
└── shipping
    ├── OrderSubmittedListener.java
    └── internal
        └── ...                        // Shipping business logic
~~~

With Spring Modulith's default package-based module detection, `orders` and `shipping` are two application modules. Placing the `OrderSubmitted` type in **the published API package of `orders`** allows `shipping` to consume the event without accessing internal implementation classes. If the event is placed in a non-exposed subpackage, you need to configure an appropriate named interface so other modules can depend on it legitimately.

You can verify the architecture and generate the module graph from the application model:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleArchitectureTests {

    @Test
    void verifyModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }

    @Test
    void writeModuleDocumentation() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeDocumentation();
    }
}
~~~

The module graph describes the **dependency structure and module relationships** detected by Spring Modulith. It helps verify whether `shipping` properly depends on the public API of `orders`. The module graph is **not** a trace record showing which event was processed at 10:05; runtime data must come from tracing, logs, metrics, and the publication registry.

## 4. Writing the Publisher and Listener for the Order Example

### 4.1. A Stable Event Type

Create `OrderSubmitted` as an immutable value object:

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderSubmitted(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {
}
~~~

Each publication has its own `eventId`, `orderId` identifies the business entity, and `occurredAt` records when the event was created. Use serializable types suited to the chosen publication storage mechanism; avoid embedding lazy-loading JPA entities or objects containing secrets in the payload.

An event should express a **fact that has occurred**: the order has been accepted within a transaction. It should not carry the entire database state or internal structures of `orders`.

### 4.2. Publisher Inside a Transaction

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID submit(OrderDraft draft) {
        Order saved = orders.save(Order.from(draft));

        var event = new OrderSubmitted(
            UUID.randomUUID(), saved.id(), Instant.now());

        events.publishEvent(event);
        return saved.id();
    }
}
~~~

`OrderRepository`, `OrderDraft`, and `Order` in the snippet above are order domain types that a real application must implement. The key thing to observe is that **`save` and `publishEvent` occur while the `submit` transaction is still active**.

The event is published before the transaction completes; Spring dispatches `AFTER_COMMIT` listeners after commit. If the transaction rolls back, listeners in the `AFTER_COMMIT` phase will not be invoked along the normal path.

### 4.3. Listener in Another Module

~~~java
package com.example.shop.shipping;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderSubmitted;

@Component
public class OrderSubmittedListener {

    private final ShippingService shippingService;

    public OrderSubmittedListener(ShippingService shippingService) {
        this.shippingService = shippingService;
    }

    @ApplicationModuleListener
    public void on(OrderSubmitted event) {
        shippingService.requestShipment(
            event.orderId(), event.eventId());
    }
}
~~~

`ShippingService` is a business service in the `shipping` module; its operation must have **idempotency** keyed by `eventId` or a corresponding business key. An event may be reprocessed after a failure, so checking "whether a shipment request already exists" must be backed by a unique constraint at the storage layer when multiple workers compete.

What to understand about the listener:

- The transaction handling the `shipping` side is separate from the transaction that saved the order.
- The listener may run on a worker thread rather than the HTTP request thread.
- An exception thrown from the listener can cause the publication to be considered incomplete and require recovery; the HTTP client that already received a response earlier will not necessarily see this error.
- Do not rely on the publisher's `ThreadLocal`, `SecurityContext`, `MDC`, or transaction context naturally existing in the listener.

## 5. Adding Observability Libraries and Trace Viewing Tools

Example Gradle dependencies (versions managed by compatible Spring Boot BOM and Spring Modulith BOM):

~~~groovy
dependencies {
    implementation("org.springframework.modulith:spring-modulith-starter-core")
    implementation("org.springframework.modulith:spring-modulith-starter-observability")

    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    // If you want durable publication storage using JDBC:
    implementation("org.springframework.modulith:spring-modulith-starter-jdbc")
}
~~~

The application needs Spring Boot web/data/transaction and a JDBC driver according to its own setup. The Spring Modulith JDBC publication registry also requires **the event publication storage schema** and a transaction manager; do not add the starter and assume data is persisted without checking migrations. Some starters or artifacts may change across versions; use a BOM consistent with Spring Boot.

Example `application.yml` for a lab environment with an OTLP collector on port 4318:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
~~~

**100% sampling is only for labs or small environments.** In production, collecting every span is expensive; choose sampling suited to your traffic and troubleshooting needs.

A collection pipeline typically consists of:

~~~mermaid
flowchart LR
    P[Spring Boot + Spring Modulith] --> M[Micrometer Observation]
    M --> T[Micrometer Tracing + OTel bridge]
    T --> O[OTLP Collector]
    O --> B[Trace backend: Jaeger / Tempo]
    M --> A[Actuator metrics]
    P --> L[Structured logs]
    P --> R[Event Publication Registry]
~~~

The trace backend helps locate execution segments and causal relationships, Actuator/metrics show rates and trends, logs record `eventId` and business details, and the registry tracks the completion status of monitored publications. These are complementary sources of truth.

### What Does Spring Modulith Observe?

Spring Modulith's observability starter helps observe **interactions across application module boundaries** within the Micrometer/Actuator ecosystem. When tracing an HTTP request flowing from one module to another, traces may show module entry spans instrumented according to configuration and version.

However, do not assume every `publishEvent` call or every listener automatically produces two spans with fixed names and relationships. Open a trace in your backend, inspect the actual spans, and add a **custom `Observation`** if the event flow is not clearly represented. Avoid creating two `Observation` instances for the same segment if automatic instrumentation already covers it.

## 6. Creating Explicit Observations for Publication and Listener

Micrometer **`Observation`** is an abstraction that can produce spans, metrics, and other observability signals depending on the configured `ObservationHandler`s. We attach low-cardinality tags for event type and module, and log `eventId` to track down a specific event.

### 6.1. Measuring the `publishEvent` Call

~~~java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

@Component
public class ObservedOrderEventPublisher {

    private final ApplicationEventPublisher delegate;
    private final ObservationRegistry registry;

    public ObservedOrderEventPublisher(
            ApplicationEventPublisher delegate,
            ObservationRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    public void publish(OrderSubmitted event) {
        Observation.createNotStarted("shop.event.publish", registry)
            .lowCardinalityKeyValue("event.type", "OrderSubmitted")
            .lowCardinalityKeyValue("module", "orders")
            .observe(() -> delegate.publishEvent(event));
    }
}
~~~

In `OrderApplicationService`, you can replace `events.publishEvent(event)` with `observedPublisher.publish(event)` and update the constructor to inject this wrapper. **The `Observation` ends when `delegate.publishEvent` returns.** Do not label that interval "end-to-end processing duration": with `AFTER_COMMIT`/async listeners, the actual processing time happens later.

You can log with consistent identifiers:

~~~java
private static final org.slf4j.Logger log =
    org.slf4j.LoggerFactory.getLogger(ObservedOrderEventPublisher.class);

// Inside the publish method:
log.info("event=OrderSubmitted stage=published eventId={} orderId={}",
    event.eventId(), event.orderId());
~~~

Be careful with wording: "published" means **`publish` was called**, not necessarily that "the listener has processed it."

### 6.2. Measuring Listener Processing Time

~~~java
package com.example.shop.shipping;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderSubmitted;

@Component
public class OrderSubmittedListener {

    private static final Logger log =
        LoggerFactory.getLogger(OrderSubmittedListener.class);

    private final ShippingService shippingService;
    private final ObservationRegistry observations;

    public OrderSubmittedListener(
            ShippingService shippingService,
            ObservationRegistry observations) {
        this.shippingService = shippingService;
        this.observations = observations;
    }

    @ApplicationModuleListener
    public void on(OrderSubmitted event) {
        log.info("event=OrderSubmitted stage=listener-start eventId={} orderId={}",
            event.eventId(), event.orderId());

        try {
            Observation.createNotStarted("shop.event.consume", observations)
                .lowCardinalityKeyValue("event.type", "OrderSubmitted")
                .lowCardinalityKeyValue("module", "shipping")
                .observe(() ->
                    shippingService.requestShipment(
                        event.orderId(), event.eventId()));

            log.info("event=OrderSubmitted stage=listener-finish eventId={}",
                event.eventId());
        } catch (RuntimeException ex) {
            log.error("event=OrderSubmitted stage=listener-failed eventId={}",
                event.eventId(), ex);
            throw ex;
        }
    }
}
~~~

Note that the code here shows the **listener version with `Observation`**, replacing the earlier listener version during implementation—do not declare two listener beans both receiving `OrderSubmitted` if you only want one consumer.

**Why must you rethrow?** If you catch the exception and only log it, the event publication registry may consider the listener completed while the business operation actually failed. Let the exception propagate, then rely on your chosen recovery/retry mechanism.

**Note on transactions and logs:** the `listener-finish` line appears when the method's body finishes executing; it is not absolute proof that every durable state, the transaction commit outside the method, and completion in the registry have all succeeded. When completion proof is required, check the transaction, postcondition data, and publication status.

### 6.3. Spans and Metrics Do Not Replace Correlation IDs

A system can provide:

| Information | Where Should It Go? | Rationale |
| --- | --- | --- |
| `event.type = OrderSubmitted` | Low-cardinality metric/span attribute | Finite number of event types, suitable for grouping data |
| `module = orders/shipping` | Low-cardinality metric/span attribute | Enables cross-module comparison |
| `outcome = success/failure` | Low-cardinality metric tag | Error-rate analysis |
| `eventId`, `orderId` | Structured logs; optionally a span attribute per policy | Values change per event, causing cardinality explosion if used as metric labels |
| `traceId`, `spanId` | Tracing system and MDC | Links logs to traces when context exists |
| Error exception type | Safe logs/traces with controlled content | Root-cause diagnosis without exposing sensitive data |

You can trace via `eventId` across multiple different traces, including retries after a restart. Never use a transaction ID or thread name as a long-lived correlation key.

## 7. Context Propagation Across `@Async`

### 7.1. Why Do Traces "Break" When Switching Threads?

Micrometer Tracing typically stores the active span in a thread-bound context. An HTTP request may open span A, while `@ApplicationModuleListener` runs on an executor thread. Without proper context transfer, the listener does not see the parent span and may start a separate trace B or fail to produce a useful span.

Distinguish between:

- **Propagating tracing context:** carries trace/span info for correlation.
- **Propagating MDC/log context:** carries logging fields such as `traceId`.
- **Propagating security context:** only done per security policy, not allowed by default.
- **Propagating transaction context:** you should not propagate the current transaction to a worker thread; the listener uses its own transaction.
- **Propagating domain correlation:** `eventId`/`correlationId` is part of the event data and survives even when thread context is lost.

### 7.2. Configuring an Executor with `ContextPropagatingTaskDecorator`

In Spring Framework versions supporting `ContextPropagatingTaskDecorator` (since 6.1), you can configure the executor used by `@Async`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncEventsConfiguration {

    @Bean(name = "taskExecutor")
    public ThreadPoolTaskExecutor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("events-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

The name `taskExecutor` is the name commonly used by `@Async` when selecting the default executor. If the application has **multiple executors** or customizes `AsyncConfigurer`, verify that `@ApplicationModuleListener` actually uses the configured bean; a decorator placed on a different executor will have no effect.

The decorator **captures the active context at task submission time** and restores it when the task runs. In an `AFTER_COMMIT` flow, the task may be submitted after a publisher `Observation` has already ended. Therefore, the decorator cannot recreate an already-closed span or guarantee the listener always has the publisher span as its parent. To establish reliable links across executions, also design `eventId`/`correlationId`; if using an external broker, propagate via message headers such as `traceparent`.

When there is no context to transfer, having the listener start a new trace is still valid behavior. The goal is to have enough data to know **which event** triggered the execution, rather than forcing every retry to share the exact same trace ID.

### 7.3. Verifying Propagation in Practice

In a lab environment:

1. Send an HTTP request to create an order and grab `traceId` from the `orders` logs.
2. Find the `stage=published` log by `eventId`.
3. Find the `stage=listener-start` log with the same `eventId`; inspect `traceId` in the listener.
4. Open the trace backend and inspect the `shop.event.publish` and `shop.event.consume` spans. Check the parent span and actual start times.
5. Temporarily disable the decorator in a test environment and repeat, observing how the relationship between the two spans changes.
6. Simulate a retry after a restart; confirm `eventId` remains consistent for correlation, while `traceId` may be a new trace.

In real environments, logs missing `traceId` are often caused by a missing bridge, missing context propagation, sampling, or log correlation not being enabled. This does not prove the listener failed to run; check side effects and the event publication registry.

## 8. Event Publication Registry: Durable Processing State

**A trace span is not a work queue or state store.** Even after a span is exported to a backend, that does not guarantee the event was processed successfully or persisted long enough for recovery. Spring Modulith provides an **event publication registry** mechanism to track publications targeting transactional event listeners.

When configured with an appropriate store (such as JDBC) and an event is published within a transaction, the registry records the publication destined for the listener; once the listener finishes successfully, the publication is marked completed. Incomplete publications can be queried and resubmitted using the recovery mechanism supported by the version in use.

A logical lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Registered: Event published and recorded
    Registered --> Committed: Source transaction commits
    Registered --> Discarded: Source transaction rolls back
    Committed --> Running: Listener starts
    Running --> Completed: Processing succeeds
    Running --> Outstanding: Exception / interrupted
    Outstanding --> Running: Resubmit / retry
    Completed --> [*]
    Discarded --> [*]
~~~

This is a **conceptual model**, not a literal list of internal Spring Modulith enum values or status tables. Column names, commit/mark-complete operations, and resubmission policies must be verified against the actual implementation.

### 8.1. Conditions for Meaningful Recording

- An appropriate registry implementation has been added and the publication storage schema has been initialized.
- A transaction manager is present and publication happens inside an active, suitable transaction.
- The event object can be serialized/deserialized by the chosen mechanism; types and versions must remain compatible with existing stored data.
- The listener is properly recognized by the framework for completion tracking.
- A policy exists for handling outstanding publications on failure or restart; if automatic resubmission is enabled, duplicate processing must be acceptable.

**Do not claim "exactly once" just because the registry is enabled.** In a scenario where the listener commits its side effects but the process crashes before the registry records the completed status, a later recovery pass can invoke the listener again. Therefore, idempotency in `shipping` remains mandatory if creating two shipment requests is not allowed.

### 8.2. How `eventId` Protects Completion Verification

If a publication fails, we need to connect:

- Publisher log: `eventId=E`, `orderId=O`.
- Publication record: event `OrderSubmitted` targeting the `shipping` listener, not yet completed.
- Listener log: `eventId=E`, which attempt, which exception.
- `shipping` data: whether `orderId=O` already has a shipment request or not.
- Trace backend: one or more traces with `consume` spans corresponding to `eventId=E`.

If you need to store `eventId` on traces, you can attach it as a **high-cardinality span attribute** in accordance with your tracing system's policies and without capturing sensitive data. Do not use `eventId` as a metric tag.

## 9. Designing Metrics for Event Flows

Tracing answers: "Which steps did a specific event pass through?" Metrics answer: "How many events is the system processing, how long do they take, and where are errors happening?"

At a minimum, track four metric groups:

| Metric Group | Interpretation | Notes |
| --- | --- | --- |
| Publications | Number of `publishEvent` calls by event type | May include events not yet received by a listener |
| Listener attempts | Counts of listener starts, successes, and failures | Retries make attempt counts higher than unique event counts |
| Listener processing duration | Time spent executing inside the listener | Does not include full queue wait time before the worker starts |
| Outstanding publications | Number of incomplete publications in the registry | Must be read from the store with cleanup policy in mind; cannot be inferred from processing duration metrics |

If you want explicit counters for listener success/failure, you can use `MeterRegistry`:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class ListenerMetrics {

    private final Counter completed;
    private final Counter failed;

    public ListenerMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("shop.event.listener.attempts")
            .tag("event.type", "OrderSubmitted")
            .tag("module", "shipping")
            .tag("outcome", "success")
            .register(registry);

        this.failed = Counter.builder("shop.event.listener.attempts")
            .tag("event.type", "OrderSubmitted")
            .tag("module", "shipping")
            .tag("outcome", "failure")
            .register(registry);
    }

    public void success() { completed.increment(); }
    public void failure() { failed.increment(); }
}
~~~

The metric example above records **processing attempt counts** along the instrumented branches and does not replace post-commit completion data. When wired into the listener, call `success()` on the successful path and `failure()` in the `catch` block before rethrowing. If the system already emits automatic metrics from `Observation`, check to avoid double counting.

You can inspect registered metrics from Actuator:

~~~bash
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/metrics/shop.event.listener.attempts
~~~

These endpoints only work when Actuator is enabled, the `metrics` endpoint is exposed, and the application has actually registered the metrics. Exposing Actuator requires proper security policies and network scoping; do not leave sensitive monitoring data openly accessible on the Internet.

## 10. Reading a Trace Across Module Boundaries

Suppose a user calls `POST /orders`, the system creates `OrderSubmitted`, and `shipping` processes it after commit.

In a run with working context propagation and a trace exporter, you might see a shape like:

~~~text
traceId = A17...

HTTP POST /orders                  80 ms
  orders.submit                    35 ms
    shop.event.publish              2 ms
  [transaction commit]

shipping listener (after commit, worker thread)
  shop.event.consume               45 ms
    shipping.requestShipment       39 ms
~~~

This is an **illustrative example**, not a guarantee that automatic spans will have those exact names, parent structure, or durations. The listener span may belong to the same trace, a different trace, or be a linked/correlated span depending on instrumentation and when context was propagated.

Ask these questions when reading a trace:

1. When was the publication observed relative to the commit?
2. Is there a significant delay between publication/commit and listener start? If so, check the executor queue or system load.
3. Which step inside the listener took the longest: database calls, HTTP integrations, locks, or CPU work?
4. Does a single `eventId` have multiple listener attempts? If so, check retries and idempotency.
5. Does the trace look successful while outstanding registry entries keep growing? If so, check for errors during listener commit/completion or missing instrumentation.
6. Are cross-module boundary calls missing from the graph/tracing because code used internal APIs or because instrumentation was not applied?

Key takeaway: **the module diagram verifies structural dependency form**, while **runtime traces show actual execution paths**. If `shipping` directly calls an internal repository of `orders`, span inspection may reveal anomalies, but module boundary tests are still needed to prevent violating dependencies.

## 11. Diagnosing Issues with Four Evidence Sources

| Symptom | Common Causes | How to Verify |
| --- | --- | --- |
| Publication log exists, no listener log | Transaction did not commit, listener not registered, missing transaction, executor did not run | Check commit, `@ApplicationModuleListener` config, thread pool, and registry |
| Listener runs but has a different `traceId` | No active context at task submission or missing propagation | Check decorator, tracing config, `AFTER_COMMIT` timing; correlate via `eventId` |
| Listener runs multiple times for the same `eventId` | Retry, resubmission, duplicate delivery | Check publication/outstanding state and `shipping` idempotency constraints |
| Successful `consume` span exists, no `shipping` data | Transaction rolled back after code ran, commit error, or querying wrong datastore | Check transaction logs, exceptions, and committed data state |
| Incomplete events keep increasing | Listener error, deserialization failure, missing recovery, or datasource outage | Query registry and logs by event type/exception |
| Metric missing in `/actuator/metrics` | Meter not created, endpoint not exposed, or no traffic yet | Check `MeterRegistry`, endpoint exposure, and send test traffic |
| Spans lost during OTLP export | Missing exporter/collector, sampling too low, or network issue | Check OTLP config, collector logs, and sampling |
| Processing latency grows under load | Executor queue full, blocked threads, slow downstream | Monitor queue depth, active threads, latency, and timeouts |

### A Practical Debugging Workflow

When you discover "an order was created without a shipment request," trace it as follows:

1. Find `orderId` in `orders` logs to obtain `eventId`.
2. Confirm the `orders` transaction committed; do not infer commit solely from a `published` log.
3. Check the publication for `eventId` and the target listener in the registry if configured.
4. Search for `listener-start`, `listener-failed`, and `listener-finish` by `eventId` across all instances.
5. Open the trace for the corresponding execution; if the trace is broken, continue following `eventId`.
6. Inspect committed side effects in `shipping` and the idempotency key.
7. Only trigger a policy-approved retry/resubmit after confirming whether the side effect has already occurred.

Do not repeatedly trigger manual retries without verifying idempotency: this can create duplicate side effects.

## 12. Testing Publication, Async Listeners, and Observability

### 12.1. Verifying the Right Event Was Published

Spring Modulith provides module-scoped testing utilities, including `PublishedEvents`. Illustrative example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired OrderApplicationService orders;

    @Test
    void publishesOrderSubmitted(PublishedEvents events) {
        // Replace draftFixture() with your application's test data factory.
        var orderId = orders.submit(draftFixture());

        assertThat(events.ofType(OrderSubmitted.class))
            .anyMatch(event -> event.orderId().equals(orderId));
    }

    private OrderDraft draftFixture() {
        // Create a valid OrderDraft according to your domain model.
        throw new UnsupportedOperationException("Supply test fixture");
    }
}
~~~

The test snippet above demonstrates **how to assert on events**; `draftFixture` is a placeholder to implement per your domain, not a ready-to-run test as-is. Module tests can use different bootstrap modes; configure the minimal dependencies/beans required by `OrderApplicationService`.

This test proves the publisher emitted `OrderSubmitted` with the right `orderId`. **It does not prove `shipping` finished processing**, because the asynchronous listener runs on its own schedule.

### 12.2. Testing Post-Commit Side Effects

An integration test should run with a real test database and executor, and **must not put `@Transactional` on the test method itself** if doing so prevents the source transaction from committing while waiting.

Workflow:

1. Call `orders.submit(draft)` and allow the method's transaction to commit.
2. Use Awaitility (or bounded polling) to wait for `shipping` data to appear.
3. Assert there is only **one** valid shipment request for `orderId`.
4. Simulate the listener throwing an error on the first attempt, then trigger retry/resubmit according to the configured mechanism.
5. Verify the publication completes after retry and no duplicate side effects are created.

Conceptual assertion example using Awaitility:

~~~java
var orderId = orders.submit(validDraft());

await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(shippingRequests.countByOrderId(orderId))
            .isEqualTo(1));
~~~

The snippet assumes Awaitility/AssertJ/`Duration` imports and application fixtures/repositories are present. It only illustrates synchronizing tests on **postconditions**; do not use a fixed `Thread.sleep` to guess when a listener finishes.

### 12.3. Testing Instrumentation

Use a test `ObservationRegistry` or a test tracing backend to verify:

- A publication `Observation` exists with the declared name and low-cardinality tags.
- A consume `Observation` exists when `shipping` actually processes the event.
- Listener errors are recorded and rethrown so the registry does not falsely mark completion.
- With propagation enabled, trace context is present when the executor receives an appropriate context; for retries after restart, correlation via `eventId` still works.
- Sensitive information is never attached to metric labels, logs, or span attributes.

Instrumentation tests should verify **observable behavior**, without hardcoding exact span IDs or exact timings.

## 13. Tuning for Production Environments

### Load Control and Durability

Executors should configure appropriate core/max pool sizes, queue capacity, thread names, and rejection policies. If the queue fills up or the thread pool is exhausted, listeners can be delayed or fail to schedule as expected. Monitor executor saturation and handle exceptions/rejections according to transaction semantics.

If failure recovery time matters, use a suitable **persistent event publication registry** and a controlled outstanding/resubmit workflow. Also test serialization compatibility when upgrading application versions and processing stored events with new code.

### Cross-Process Correlation

Within a single JVM, a task decorator carries active context across `@Async`. Across message brokers or separate microservices, use messaging instrumentation and propagate trace context via appropriate headers (such as W3C `traceparent`). However, trace context **does not replace** `eventId`/`correlationId` in payloads or durable metadata, especially when replaying hours later.

### Security and Privacy

Do not attach customer names, emails, shipping addresses, tokens, document contents, or full payloads to default spans/metrics. Control access to Actuator, logs, the registry, and the trace backend. Only store identifiers permitted by data policies, segregate by environment, and set appropriate retention periods.

### Reconciliation Capability

A useful dashboard tracks publications by event type, listener success/failure attempts, processing latency, outstanding publications, queue backlog, and retry rate. Base alerts on **outstanding counts growing over time** or latency exceeding SLOs, rather than on a single transient error.

## 14. Comprehensive Hands-On Exercises

**Exercise 1 — Trace a successful flow.** Create two modules `orders` and `shipping`, and implement `OrderSubmitted`, `@ApplicationModuleListener`, and `Observation` on both publisher and listener. Send a `POST` to create an order, find `eventId` in the logs, and inspect the two spans in the backend. Record the exact timestamps when the publisher finishes, the commit occurs, and the listener starts.

**Exercise 2 — Test propagation.** Run the listener before and after configuring `ContextPropagatingTaskDecorator` on the right executor. Compare `traceId`, parent relationships, thread names, and side effects. Explain the case where the publisher context ends before the listener is scheduled.

**Exercise 3 — Test errors and retries.** Make `shipping` fail once and succeed on retry. Enable a durable registry, observe the outstanding publication, attempt logs, and result after resubmission. Add a unique constraint to ensure two shipment requests are never created.

**Exercise 4 — Verify architecture.** Generate the module graph and run `ApplicationModules.verify()`. Intentionally introduce a direct call from `shipping` to an `internal` class in `orders` and observe the architecture test failure. Fix it by using the officially published API/event.

### Completion Criteria

A solution meets requirements when:

1. The `orders` module publishes the event inside a transaction and `shipping` processes it after commit via an asynchronous listener.
2. Architecture tests confirm `shipping` only depends on the published API of `orders`.
3. Tracing shows the publish and consume segments, or provides sufficient `eventId` data for reconciliation when traces are split.
4. Logs contain consistent `eventId`s; metrics use low-cardinality tags and clearly reflect attempts/success/failure.
5. Listener failure scenarios are observed and not falsely marked completed; retries do not produce duplicate side effects.
6. Tests verify both the published event and the listener's committed postconditions.
7. Actuator, the trace backend, and the publication registry answer distinct questions and are cross-checked during debugging.

**Expected outcome:** You can state accurately which module published an `OrderSubmitted` event, whether it committed, when the listener started, where it completed, and whether errors or retries occurred—demonstrating both module boundaries and runtime behavior in a Spring Modulith system.
