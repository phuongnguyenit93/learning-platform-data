# Event Externalization and Trace Boundaries

## Learning Objectives

In **Spring Modulith**, application modules can communicate via domain events to reduce direct coupling. However, when events are processed **asynchronously** or **externalized** to Kafka, AMQP, or another messaging system, the execution path crosses transaction, thread, and potentially process boundaries. Following a request from the publishing module to an external system therefore requires understanding **event publication**, **trace context propagation**, and the delivery guarantees of the messaging infrastructure.

This lesson belongs to the **Asynchronous Events** chapter, within **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: generating and verifying module boundary documentation, and observing interactions via Spring Boot Actuator, event metrics, tracing, and context propagation. After completing this lesson, learners will be able to:

1. Distinguish internal domain events, event externalization, and distributed tracing.
2. Pinpoint exact boundaries between modules, transactions, threads, and message brokers.
3. Configure selective event externalization using **`@Externalized`** and messaging infrastructure.
4. Preserve or link trace context across **`@ApplicationModuleListener`**, **`@Async`**, and Kafka.
5. Use the module graph, Actuator, metrics, logs, and traces to verify communication flows.
6. Design tests for publication failures, retries, event replays, and duplicate message deliveries.

> **Assumptions:** Examples use modern Java, Spring Boot, and Spring Modulith, with Kafka as the illustrative broker. Package names, library versions, tracing exporter settings, and executor beans should be aligned with your project's actual BOM and Spring Boot/Spring Modulith versions. This lesson presents design and sample code for practice; it does not replace integration testing in a specific application.

## 1. Three Concepts to Keep Separate

| Concept | Purpose | Primary Boundary | What It Does Not Guarantee |
|---|---|---|---|
| **Internal domain event** | Communicate a business fact between application modules inside the same application | Module, possibly same transaction or after commit | Does not automatically send externally |
| **Event externalization** | Select specific domain events to publish to messaging infrastructure | Application process → broker → other consumers | Does not automatically guarantee exactly-once or cross-process tracing |
| **Distributed tracing** | Observe work chains using spans and trace context | Threads, callbacks, brokers, and processes | Does not replace an event store, retries, or business identifiers |

Example: an e-commerce system with **orders**, **billing**, and **notification** modules. When an order completes, the `orders` module publishes **`OrderCompleted`**. `billing` creates an invoice in the same application via **`@ApplicationModuleListener`**; simultaneously, a copy of the event is externalized to Kafka so a CRM system can consume it.

The **`OrderCompleted`** domain event represents *what happened*. The event publication registry records *whether listeners succeeded*. Traces describe *how, when, and across which components processing occurred*. The same event may be processed multiple times or appear across multiple traces during retries.

## 2. Flow Diagram and Boundaries to Observe

~~~mermaid
flowchart LR
    HTTP["HTTP: POST /orders/{id}/complete"] --> ORD["Module orders<br/>Transaction T1"]
    ORD --> PUB["ApplicationEventPublisher<br/>OrderCompleted"]
    PUB --> BILL["Module billing<br/>@ApplicationModuleListener<br/>Async + transaction T2"]
    PUB --> EXT["Modulith externalizer<br/>after commit T1"]
    EXT --> KAFKA[("Kafka topic<br/>orders.completed")]
    KAFKA --> CRM["CRM consumer<br/>separate process"]
    ORD --> REG[("Event Publication Registry<br/>recorded in T1")]
    REG -. "track and resubmit" .-> EXT
    classDef boundary fill:#f1f5f9,stroke:#64748b,color:#0f172a
    class KAFKA,REG boundary
~~~

*The diagram shows logical processing branches; execution order among asynchronous listeners may vary and arrow positions should not be used to infer completion order.*

Four types of boundaries must be recognized:

**Module boundary.** When `orders` publishes an event to `billing`, the inter-module contract is the event type and exposed data. The module graph shows static dependencies and event listener relationships, while traces show actual calls occurring at runtime.

**Transaction boundary.** The order state update in transaction **T1** commits. A listener using **`@ApplicationModuleListener`** runs after commit, asynchronously, and in a new transaction. A failure in `billing` does not roll back the already-committed `orders` transaction.

**Thread boundary.** When work moves to another executor, `ThreadLocal` values such as current observation, current span, or MDC usually do not follow automatically. Without context propagation configured, a new span may lose its link to the original request.

**Process boundary.** Moving from the externalizer through Kafka to CRM crosses systems. Trace context must be injected into message headers and extracted by the consumer to link spans. Do not expect event payloads, the publication registry, or **`@Externalized`** alone to carry full trace context automatically.

## 3. Practice: Selecting Events to Externalize

### 3.1. Designing Events with Stable Identity

Every domain event should carry **`eventId`** for deduplication, **`aggregateId`** (`orderId` here) for business correlation, and **`occurredAt`** to record when the event occurred. These values must stay unchanged on retry; never generate a new `eventId` when resending the same event.

Example event as a public type of the `orders` module:

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.completed")
public record OrderCompleted(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

**`@Externalized("orders.completed")`** marks the event as eligible for broker delivery and specifies the logical target name. With Kafka integration, this value is used as the topic name; routing keys can be configured additionally if needed. Not every domain event belongs outside: externalize only events that form part of an integration contract consumed by partners, avoiding leaking internal events tied to implementation details.

For long-lived integration contracts, publish explicit JSON schemas, field names, schema versioning, and error-handling rules. When internal data must be decoupled, use an externalization **mapping** step to produce a dedicated integration payload instead of coupling external consumers to the full Java structure of your domain event.

### 3.2. Publishing Events Inside a Business Transaction

~~~java
package com.example.shop.orders;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void complete(UUID orderId) {
        orders.markCompleted(orderId);
        events.publishEvent(
            new OrderCompleted(UUID.randomUUID(), orderId, clock.instant()));
    }
}
~~~

This example assumes the application provides **`OrderRepository`** and a **`Clock`** bean; `markCompleted` must update state within the transaction. In a real application, guard order completion against duplicate HTTP requests. If each duplicate call generated a new `eventId`, `eventId`-based idempotency would treat them as two separate events.

**Verification point:** the event must be published *inside an active business transaction* so the event publication registry can register delivery to transactional listeners in the same transaction. If transaction T1 rolls back, no integration message should be sent from the after-commit branch.

### 3.3. An Asynchronous Internal Consumer

~~~java
package com.example.shop.billing;

import com.example.shop.orders.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class BillingEventHandler {

    private final InvoiceService invoices;

    BillingEventHandler(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        invoices.createIfAbsent(event.orderId(), event.eventId());
    }
}
~~~

**`@ApplicationModuleListener`** is Spring Modulith's shorthand for an asynchronously executed transactional event listener running in its own transaction. The **`createIfAbsent`** method reflects the idempotency requirement: if the same event is reprocessed after an error, do not create a duplicate invoice.

The `billing` processing path and the externalizer are two independent targets. `billing` succeeding does not prove Kafka received the message; conversely, Kafka receiving the message does not prove `billing` created an invoice.

## 4. Configuring Externalization and Observability Infrastructure

The Gradle snippet below lists only relevant dependencies. The application still needs Spring Boot, Spring Kafka, a `DataSource`, and a suitable transaction manager; versions are managed by the **Spring Boot/Spring Modulith BOM**:

~~~groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-events-kafka'
    implementation 'org.springframework.modulith:spring-modulith-starter-jdbc'

    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
~~~

**Roles of each dependency group:**

- **`spring-modulith-events-kafka`:** connects Spring Modulith's externalization mechanism to Kafka.
- **`spring-modulith-starter-jdbc`:** provides a persistent event publication registry via JDBC and event serialization. Choose the JPA/MongoDB starter instead if that matches your application's persistence technology.
- **`spring-modulith-starter-insight`:** brings Modulith's module-interaction observability and Actuator support into the application.
- **Micrometer Tracing + OTLP:** creates and exports traces, though a running exporter/collector is also required.

Example configuration in **`application.yml`**:

~~~yaml
spring:
  application:
    name: shop-modulith
  kafka:
    bootstrap-servers: localhost:9092
    template:
      observation-enabled: true
    listener:
      observation-enabled: true
  modulith:
    events:
      externalization:
        enabled: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
  tracing:
    sampling:
      probability: 1.0
~~~

Here **`sampling = 1.0`** is suitable only for labs or test environments. Production environments typically choose a rate balanced for storage cost and request volume. Configure the OTLP endpoint per your Spring Boot version and secure Actuator; never expose operational endpoints publicly without access control.

For Kafka, enabling observation on **`KafkaTemplate`** and the **listener container** lets the system emit producer/consumer observations and propagate trace context in message headers when the tracing stack is properly integrated. If a custom producer constructs records manually and drops headers, or a consumer in another technology stack fails to extract context, trace linkage can break. Always verify with real messages, not just configuration files.

> **Version note:** Spring Modulith supports default externalization via transactional listeners; starting from the 2.1 branch, actual outbox options are also available via integrations such as Namastack/JobRunr. Delivery guarantees and configuration modes differ between options. Check documentation for your exact version before changing durability strategies.

## 5. Trace Context Across Thread Boundaries

### 5.1. Why Do Traces Break After `@Async`?

Suppose an HTTP request has traceId **`T-100`**. The `orders` span is active on the HTTP serving thread. When the event is handed to an asynchronous listener, execution on another thread may not inherit the active context. Consequences:

- Listener logs lack `traceId` or show a different `traceId`.
- The `billing` span shows up as a separate trace.
- Opening the HTTP trace fails to show the `billing` processing interval.
- Operations teams may mistakenly conclude `billing` never ran even though the event was processed.

A span can only attach to the right trace if its context is captured when the task is created and restored when the task runs. This does not mean the async thread shares a transaction with the HTTP thread.

### 5.2. Configuring an Executor with Context Propagation

When defining a custom executor for async processing, you can use **`ContextPropagatingTaskDecorator`** from Spring Framework:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncTracingConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("modulith-events-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

This example targets applications relying on Spring Async's default executor lookup. If your application already defines an **`AsyncConfigurer`** or uses Spring Boot's auto-configured executor, integrate the decorator into the exact executor used by listeners rather than registering a second unused bean.

In certain Spring Boot versions, context propagation for Boot's auto-configured **`AsyncTaskExecutor`** can be enabled via **`spring.task.execution.propagate-context`**. Verify supported settings in your running version and validate with actual traces.

**`ContextPropagatingTaskDecorator`** transfers observation context from submission time to the worker thread; it does not merge two transactions into one, does not guarantee custom `ThreadLocal`s are transferred, and does not by itself solve propagation over Kafka or across a replay after a process restart.

### 5.3. Inspecting the Current Span in a Listener

For diagnostics, you can read the active span's `traceId` inside a listener:

~~~java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ObservedBillingHandler {

    private static final Logger log =
        LoggerFactory.getLogger(ObservedBillingHandler.class);

    private final Tracer tracer;

    ObservedBillingHandler(Tracer tracer) {
        this.tracer = tracer;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        Span span = tracer.currentSpan();
        String traceId = span == null
            ? "missing"
            : span.context().traceId();

        log.info("billing eventId={} orderId={} traceId={}",
            event.eventId(), event.orderId(), traceId);

        // Execute idempotent business logic here.
    }
}
~~~

The two `billing` listeners in Section 3 and Section 5 are **alternative examples**—do not declare both to handle the same event if you only want one invoicing behavior. In a real application, add observation logic directly to your business handler and configure safe logging/MDC per project conventions.

If `traceId` logs as **`missing`**, first check whether the application has an active observation/tracer setup, then confirm the listener uses the executor configured with propagation. If a new `traceId` appears, inspect the span tree to determine whether it is a valid new trace or broken propagation.

## 6. Trace Context Across Broker and Process Boundaries

Over Kafka, trace context is typically placed in **headers** using an agreed propagation format (such as W3C Trace Context). The producer creates a send span; the consumer receives the message, extracts context, and creates a processing span. Instrumentation may represent this via parent-child links or **span links** depending on the messaging model and libraries used; do not assume every observability backend draws a single continuous trace tree.

| Data | Where to Place It | Purpose |
|---|---|---|
| **`eventId`** | Integration contract payload | Deduplication, retries, per-event auditing |
| **`orderId`** | Payload | Business tracing by aggregate |
| **`occurredAt`** | Payload | Actual timestamp when the event occurred |
| **`traceparent / tracestate`** | Headers managed by tracing instrumentation | Links producer and consumer spans |
| **`correlationId`** (if present) | Payload or header per contract | Groups steps of a long-running business workflow |
| **`publication status`** | Publishing app's event publication store | Determines whether listener/externalization completed or still needs retry |

**Do not use `traceId` as `eventId`.** One request can emit multiple events, and one event can be redelivered multiple times across new traces. `traceId` identifies a single execution; `eventId` is the identity of a business fact.

Likewise, never stuff sensitive data like access tokens, PII, or full request baggage into Kafka headers merely for tracing convenience. For inbound trace context from external parties, enforce appropriate trust boundary policies; partner-supplied headers are not automatically trustworthy.

### 6.1. Two Different Scenarios

**Scenario A — normal message delivery.** The HTTP request completes an order, the externalizer sends to Kafka, and CRM consumes immediately. When executor and Kafka propagation are configured properly, spans can be linked via trace context. Verify producer spans, Kafka headers, and consumer spans to confirm.

**Scenario B — post-incident redelivery.** The original request ended hours ago. The publication store holds a record requiring resubmission; a recovery job runs after a restart and resends the event. The new thread **no longer has the old HTTP request's active context**. The replay trace may start fresh; use **`eventId`**, **`orderId`**, and correlated log attributes to connect the history. Never assume the publication registry automatically saves and restores the original `traceparent`.

For workflows spanning hours or days, use a trace-independent **`correlationId`**, and if your observability stack supports it, connect traces via span links or purposefully designed safe metadata.

## 7. Event Publication Registry, Send Failures, and Retries

Spring Modulith provides the **Event Publication Registry** to record event deliveries to transactional listeners. With proper persistence configuration, publication records are written inside the business transaction while listeners run after commit. Successful handling marks the publication completed; failures can be replayed via supported APIs and operational policies.

This reduces the risk of losing events due to listener failures, but does not provide **exactly-once** guarantees for the broker or consumer. A classic scenario:

1. Transaction T1 updates the order and saves the publication; T1 commits.
2. The externalizer sends the message to Kafka, and the broker acknowledges receipt.
3. The process crashes before marking the publication completed.
4. After recovery, the publication is sent again.
5. CRM receives **the same `eventId`** a second time.

Consumers must therefore be idempotent: record processed **`eventId`** values in a store consistent with business effects, or enforce a unique constraint on `eventId`. Checking for duplicates beforehand without transactional protection still risks race conditions when multiple consumers run concurrently.

In Spring Modulith **2.0+**, publications have a richer lifecycle including states such as **`PUBLISHED`**, **`PROCESSING`**, **`COMPLETED`**, **`FAILED`**, and **`RESUBMITTED`**; query/resubmission APIs vary by version. Do not build dashboards assuming every system only has binary success/failure states. Operationally distinguish *unprocessed*, *in-progress*, *failed*, and *completed*.

If you use the default listener-based externalization strategy, understand its limits relative to a full outbox (such as scheduling, concurrency, retry/backoff, and backlog visibility). For strict delivery requirements, evaluate supported outbox integrations in your target version.

Key operational concerns to design explicitly:

- **Retry/backoff:** do not resubmit relentlessly in tight loops when the broker is down.
- **Ordering:** asynchronous publications may reach the broker out of order; configuring serialized externalization only reduces contention within its scope and does not guarantee global multi-instance ordering.
- **Retention:** purge completed publications or archive them per retention policies.
- **Poison events:** separate unserializable events or events consumers cannot process from transient network glitches.
- **Schema evolution:** external consumers may deploy on a different schedule from producers, so maintain data compatibility.

## 8. Observing Module Graph, Actuator, Metrics, and Traces Together

In Spring Modulith, the **module graph** and **runtime traces** answer two different questions.

The **module graph** shows application module boundaries and dependencies detected from code. For example, `orders` publishes **`OrderCompleted`** and `billing` registers a listener. Spring Modulith supports generating architecture docs via **`Documenter`** and inspecting module metadata via the Actuator endpoint **`/actuator/modulith`** when enabled. The graph helps catch unintended dependencies and verify modular design prior to deployment.

**Runtime traces** show which spans a specific request or event actually traversed. Spring Modulith observability can create module entry spans with attributes such as **`module.identifier`**, **`module.name`**, **`module.method`**, and **`module.invocation-type`**. When event publications are instrumented, metrics tracking events emitted by application modules can also be observed.

Combine these evidence sources:

| Source | Question It Answers | Cannot Be Inferred Alone |
|---|---|---|
| Module graph documentation | Which modules have static dependencies; which listeners bind to which events? | Whether events actually ran in production |
| **`/actuator/modulith`** | Module structure recognized on the running instance | Whether the broker received individual messages |
| **`module.events.published`** | How many times application events were published per metric | Whether messages were successfully published to Kafka |
| Per-event publication metrics | Which event types and modules publish heavily | Whether consumers processed them successfully |
| Event Publication Registry | Which publications are outstanding/failed/completed | Whether the original request's trace context still exists |
| Kafka producer/consumer observations | Send and receive activity on the broker | Final business outcome inside the consumer |
| Distributed traces and logs by `eventId` | Execution path, latency, errors, and correlation | Guarantee against duplicate events or data loss |

Default Spring Modulith metric names related to application events include **`module.events.published`** and per-module/event-type metrics. These describe **in-application publications**, not messages acknowledged by Kafka. To monitor delivery, combine producer error counts, Kafka lag, publication backlog, retries, and idempotency failures.

When tagging metrics, only use low-cardinality values such as module, event type, and outcome; **never attach `eventId`, `orderId`, or `traceId` as metric labels**, as time-series cardinality grows rapidly. Fine-grained identifiers belong in structured logs and controlled span attributes.

## 9. Cross-Boundary Testing Scenarios

To verify behavior, use an integration environment with a transactional database, a Kafka broker, and a trace collector (or test exporter). Tests must assert on **outcomes**, not merely count method invocations.

| ID | Action | Expected Result |
|---|---|---|
| E1 | Call `complete(orderId)` in a valid transaction | Exact domain event published, publication saved per config; after commit, message appears on `orders.completed` |
| E2 | Force transaction rollback after publishing event | No externalized message appears for the rolled-back transaction |
| E3 | Simulate broker failure during send | Publication is recorded for recovery; system surfaces failure state and cause |
| E4 | Recover broker and resubmit | Event is resent with the **same `eventId`**; consumer creates no duplicate business effect |
| E5 | Deliver the same `eventId` twice to consumer | Business effect is applied once per idempotency policy |
| E6 | Run listener on async executor | Active trace context propagates when configured, or context loss is clearly observable when intentionally disabled |
| E7 | Enable observation on Kafka producer & consumer | Message carries expected trace headers; producer/consumer observations link per instrumentation |
| E8 | Restart and replay outstanding publications | Recovery runs; new trace still correlates via `eventId`/`correlationId`; do not assume old `traceId` persists |
| E9 | Inspect module graph and Actuator | `orders`/`billing` modules and valid dependencies appear; no unexpected cross-boundary access |
| E10 | Inspect metrics and logs when a send fails | Distinguishes internally published events from failed externalization |

### 9.1. Module-Level Event Testing

Spring Modulith provides **`@ApplicationModuleTest`** and **`PublishedEvents`** to verify published events. A minimal test might look like:

~~~java
@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired
    OrderService orders;

    @Test
    void emitsCompletionEvent(PublishedEvents publishedEvents) {
        // Seed this order in the test database beforehand.
        UUID orderId = UUID.fromString(
            "00000000-0000-0000-0000-000000000001");

        orders.complete(orderId);

        assertThat(publishedEvents.ofType(OrderCompleted.class))
            .anySatisfy(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
    }
}
~~~

This snippet requires fixtures, imports, and persistence configuration before running. The test verifies **the domain event was published**; proving externalization requires an integration test with a real broker or Testcontainers, waiting on asynchronous delivery with a sensible timeout and verifying topic, payload, and headers. This unit/module test also does not prove rollback or retry behavior works end-to-end.

### 9.2. Analyzing a Passing Trace

For an order-completion request with propagation enabled, learners should observe a chain of evidence:

1. An HTTP span captures the request and `orders` module processing.
2. Event publication metrics increment, and the registry records the publication on transaction commit.
3. `billing` runs in its own transaction; logs carry the same **`eventId`** and, with proper propagation, link to the HTTP trace.
4. The Kafka producer records a send observation and message headers contain the expected context.
5. The CRM consumer records a receive/process observation linked to the message.
6. The consumer finishes business work, and the publisher-side registry marks the publication completed.

If producer and consumer display two separate traces, do not immediately assume the system is broken. Inspect instrumentation conventions, span links, sampling, and actual trace propagation before concluding; **`eventId`/`correlationId`** evidence must still suffice for business tracing.

## 10. Common Issues and Investigation Guide

| Symptom | Likely Cause | How to Check |
|---|---|---|
| Internal event fires, no message on Kafka | Event not selected, missing broker integration, wrong topic, transaction rollback | Check `@Externalized`, dependencies, config, registry, and broker |
| Message on Kafka lacks trace headers | Producer observation disabled, not sent via `KafkaTemplate`, headers overwritten | Inspect template config and capture an actual record |
| Async listener has a different `traceId` from HTTP request | Executor missing decorator or context ended before submission | Check actual executor, current span, and submit timing |
| Consumer starts a new trace despite headers present | Incompatible tracer/provider, propagation format, or extraction | Check consumer instrumentation and W3C headers |
| Registry retains incomplete publications | Broker error, serialization error, or crash before marking complete | Query publication status and send errors; resubmit cautiously |
| CRM creates duplicate records | At-least-once delivery without idempotency | Add unique constraint on `eventId` and check consumer transaction |
| Event metric rises while externalization fails | Metric counts internal events rather than broker acks | Compare metric against producer failures and registry backlog |
| No trace appears even though request succeeds | Sampling, missing bridge/exporter, collector dropping data | Check sampler, exporter endpoint, network, and trace backend |
| Graph misses expected dependency | Incorrect module detection or API/listener recognition | Check package structure and how Spring Modulith detects modules |
| Cannot link old trace after restart | Trace context is not persisted/restored with publication | Use `eventId`/`correlationId`; design trace links if truly needed |

The trickiest bugs usually do not come from a missing annotation. They arise when a system overloads **a single ID for multiple purposes** or uses one metric across multiple pipeline stages. Treat event identity, publication state, broker delivery state, and trace linkage as four distinct data sources.

## 11. Applied Exercise

Build an application with three modules—**orders**, **billing**, **shipping**—and a simulated external Kafka consumer.

- `orders` publishes **`OrderCompleted`** with a stable `eventId` while persisting state changes inside a transaction.
- `billing` uses **`@ApplicationModuleListener`** to create an invoice keyed by an idempotency key.
- `shipping` listens for the event to prepare shipment; the externalizer publishes exactly one event type to the **`orders.completed`** topic.
- Enable Modulith Actuator, event metrics, Kafka observation, and Micrometer Tracing; inspect the module graph and capture traces across boundaries.
- Intentionally disable executor context propagation and compare traces; re-enable it and confirm the difference.
- Intentionally break the broker, observe outstanding publications, recover, and resubmit. Verify the consumer creates no duplicate data and that **`eventId`** remains traceable when a new trace appears.

**Completion criteria:** learners present the module map, a publication status table, a normal trace, a retry trace, and broker/payload evidence. The evidence must answer *where the event was emitted, which boundaries it crossed, which step it is waiting at, and whether duplicate processing occurred*.

## Official References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): application module listeners, event publication registry, externalization, retries, and broker integration.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator, module spans, event metrics, and the insight starter.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): tracing, context propagation, and exporters.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): context propagation for asynchronous event flows.
- [Spring Kafka — Micrometer Observation](https://docs.spring.io/spring-kafka/reference/kafka/micrometer.html): `KafkaTemplate`, listener containers, and trace propagation over messaging.
