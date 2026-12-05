# Spans Created for Event Listeners

## 1. Purpose and Context

In a Spring Boot application organized with **Spring Modulith**, one module can publish a domain event so another module can react without calling its implementation directly. For example, the **order** module publishes **OrderPlaced**, and the **notification** module receives it and sends a notification. When the system actually runs, the critical question is not only **"was the event published?"**, but also **"which listener ran, how long did it take, did any error occur, and how does that execution relate to the original request?"**

This lesson belongs to the **Module spans** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The broader module covers using Spring Modulith to generate application module boundary documentation and observe interactions in Spring Boot, including the module graph, Actuator, event metrics, tracing, and context propagation. Specifically, this lesson focuses on **spans created when an event listener handles an event**: how they arise, module attributes, transaction/async boundaries, reading traces, handling lost context, and verifying with metrics/logs.

After this lesson, you will be able to:

1. Distinguish between **event publication**, **listener invocation**, **Observation**, **span**, and **trace**.
2. Identify a **module entry span** whose invocation type is **event listener** along with the attributes published by Spring Modulith.
3. Explain why an after-commit or asynchronous listener may not reside in the same trace as the HTTP request.
4. Perform minimal configuration for instrumentation and a trace exporter, then locate the listener's span in an observability backend.
5. Distinguish **missing listener span** from **listener never ran**, as well as **successful listener span** from **external side effect succeeded**.

## 2. What Does an Event Listener Span Actually Represent?

A **span** describes the execution window of an instrumented operation; it carries information such as **traceId**, **spanId**, name, start/end timestamps, attributes, and error details if any. Multiple related spans form a **trace**.

In Spring Modulith, observability support can intercept calls passing through Spring components belonging to an application module's API and create a **module entry observation/span**. Spring Modulith documentation also describes a **module invocation** type of **event listener**. Therefore, when a listener is recognized and passes through an instrumentation point, the trace can include a span representing **the receiving module starting to process an event**.

Important distinction: Spring Framework **does not automatically create an Observation for every method annotated with @EventListener**. Module-tagged spans appear thanks to **Spring Modulith observability and Micrometer Tracing configuration**—simply adding an event-handling annotation does not guarantee a span. Exact coverage also depends on module detection, Spring bean structure, version, and which entry points are instrumented.

| Concept | What it records | What cannot be inferred |
| --- | --- | --- |
| **ApplicationEventPublisher.publishEvent(...)** | Publisher emitted an application event inside the Spring process. | That the listener finished, a trace was exported, or the event reached a message broker. |
| **Metric module.events.published** | Number of events published according to Spring Modulith instrumentation. | That each individual listener succeeded. |
| **Module entry span of type event listener** | One listener call captured and recorded by observability. | That the event was processed strictly once or all external side effects succeeded. |
| **Trace** | A set of related spans successfully sampled/exported. | That every emitted event was retained; or that async spans always share one trace. |
| **Event Publication Registry** | Tracks publication processing status to transactional listeners when configured. | That it replaces tracing on its own or guarantees exactly-once delivery to external APIs. |

An event may be received by multiple listeners. **There is no rule that "one event equals one listener span"**: if two listeners are instrumented and both handle the event, separate spans may appear; if sampling is off or a listener bypasses the instrumentation point, the backend may not receive a corresponding span.

## 3. Attributes Identifying a Module Listener Span

Spring Modulith documentation lists four key attributes of a **Module Entry Span**:

| Attribute | Value/Meaning |
| --- | --- |
| **module.identifier** | Technical identifier of the application module. |
| **module.name** | Module name. |
| **module.method** | Method executed at the module entry point. |
| **module.invocation-type** | Invocation type: **event listener** or **bean**. |

When investigating event-driven flows, **module.invocation-type** tells you this call arrived via a listener rather than a regular bean invocation. **module.identifier** lets you filter by architectural boundary, while **module.method** pinpoints the handler location. The span name string shown by an exporter/backend may depend on the ObservationConvention and version, so **prioritize checking attributes** rather than matching exact span names.

Illustrative example of **sample data** for a span:

~~~text
Trace:    7e1ba34d11f54a57989bfa9471242b21
Span:     c9f218647e32d95a
Name:     module entry / notification listener  (illustrative)
Duration: 83 ms
Attributes:
  module.identifier = notification
  module.name = Notification
  module.method = on(OrderPlaced)
  module.invocation-type = event listener
~~~

**Do not treat the hypothetical strings in this example as guaranteed output from a specific version.** Exact `module.method` values, span name formatting, and casing must be observed from real traces. Only the attribute keys in the table are reference points from the Spring Modulith documentation.

### Span, Tag, and Cardinality

Module counts and method types are typically bounded, making module attributes relatively useful for searching or grouping. However, **eventId**, **orderId**, email addresses, request payloads, and secrets are unsuitable as high-cardinality **metric labels**. When correlating individual business operations, use **structured logs** containing `eventId`, and consider custom span attributes subject to your system's security and cost policies.

## 4. Three Ways Listeners Run and Their Corresponding Trace Shapes

Spring supports several event listening mechanisms. They differ significantly in **execution timing, thread, and transaction**, which affects the spans generated.

| Listener | When does it run? | Thread / transaction boundary | What to understand when reading traces |
| --- | --- | --- | --- |
| **@EventListener** | Usually immediately when `publishEvent` is called. | Synchronous on the same thread by default; may still be inside the publisher's transaction. | If instrumented, the listener span may nest inside the publisher's execution duration. |
| **@TransactionalEventListener** | Defaults to the **AFTER_COMMIT** phase. | The annotation itself **does not make execution asynchronous**. | Listener only runs when the matching transaction commits; do not assume the callback has the same span structure as synchronous handling. |
| **@Async** on a listener | Runs on the configured `TaskExecutor`. | Switches to another thread; thread-bound context must be propagated. | Traces may split; check propagation and when the span starts. |
| **@ApplicationModuleListener** | Runs after commit via Spring Modulith's listener mechanism. | Combines asynchronous execution with a dedicated transaction for the listener. | HTTP/publisher may finish before the listener; the listener span must be interpreted independently. |

For **@TransactionalEventListener**, if there is no active transaction, the listener does not run by default unless an appropriate fallback execution mode is configured. If the transaction rolls back, **AFTER_COMMIT** callbacks are not invoked. When no listener invocation occurs, there is no listener invocation span, even though the publisher may have logged prior to rollback.

**@ApplicationModuleListener** is Spring Modulith's shorthand annotation for an asynchronous, after-commit listener with its own transaction. This suits secondary tasks such as notifications, while also introducing a gap between **when the business transaction succeeded** and **when the listener finished**.

## 5. Cross-Module Example: OrderPlaced to Notification

Assume the structure:

~~~text
com.example.shop
  ShopApplication
  order
    OrderPlaced.java
    OrderService.java
  notification
    internal
      OrderPlacedListener.java
~~~

**OrderPlaced** is the public event contract of the **order** module, avoiding passing JPA entities to the receiving module:

~~~java
package com.example.shop.order;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

The `order` module publishes the event during order creation:

~~~java
package com.example.shop.order;

import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {

    private final ApplicationEventPublisher publisher;
    private final OrderRepository orders;

    OrderService(ApplicationEventPublisher publisher, OrderRepository orders) {
        this.publisher = publisher;
        this.orders = orders;
    }

    @Transactional
    public UUID placeOrder(CreateOrderRequest request) {
        var order = orders.save(Order.from(request));

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(), order.getId(), Instant.now()));

        return order.getId();
    }
}
~~~

**OrderRepository**, **Order**, and **CreateOrderRequest** are illustrative domain types to be provided in a real project. The example emphasizes that the publisher **does not call NotificationService directly**. It only publishes an event carrying a stable **eventId**.

The `notification` module defines the listener:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final NotificationRequestRepository notifications;

    OrderPlacedListener(NotificationRequestRepository notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        // Use eventId as an idempotency/deduplication key.
        notifications.createIfAbsent(event.eventId(), event.orderId());
    }
}
~~~

**NotificationRequestRepository** and **createIfAbsent** are hypothetical contracts. In a real application, you need a database unique constraint or another idempotency mechanism; checking existence in Java before inserting is unsafe under concurrent execution.

If the listener is instrumented by Spring Modulith and tracing is enabled, you can look for a **module entry span** with **module.identifier=notification** and **module.invocation-type=event listener** when **on(...)** is invoked. Calling **publishEvent** does not itself mean this span was created at the exact moment the publisher fired.

### Timeline of an After-Commit Listener

~~~mermaid
sequenceDiagram
    autonumber
    participant C as HTTP Client
    participant O as Order module
    participant DB as Database
    participant E as Event dispatcher
    participant N as Notification listener
    participant B as Trace backend
    C->>O: POST /orders
    activate O
    O->>DB: Save order in transaction
    O->>E: publish OrderPlaced
    Note over O,E: Publisher is still in the main transaction
    O->>DB: Commit succeeds
    O-->>C: HTTP 201
    deactivate O
    E-->>N: Invoke listener after commit, async
    activate N
    Note right of N: Module entry span starts when listener is instrumented and invoked
    N->>DB: Write notification request (separate transaction)
    N-->>E: Complete or throw error
    deactivate N
    N-->>B: Span exported via tracing pipeline
~~~

The diagram shows **logical order**, not a fixed physical ordering between sending the HTTP response and the worker starting execution: executor scheduling may start the listener before or after the client receives the response. A span typically measures only **the duration of the instrumented call**; it **does not automatically measure the entire delay from publishing until the worker picks up the task**.

## 6. Distinguishing Trace Relationships and Transaction Boundaries

With synchronous processing, the active parent observation from the HTTP request is usually still present when the listener method runs. Thus, if instrumentation collects both, **the listener span can be a child span in the same trace**.

Across an **after-commit and asynchronous** boundary, the thread running the listener differs from the request thread. Thread-bound state such as the current observation, trace context, and MDC **is not guaranteed by default to propagate across every executor**. Without propagation, the listener may:

- Create a **new trace** with its own root span.
- Produce logs missing **traceId** or carrying a different `traceId` from the publisher.
- Lose its parent–child relationship in the backend, even though the listener's business logic succeeded.

With proper propagation, the listener span can remain linked to the upstream context. However, **you should not assume every after-commit listener sits beneath the old HTTP span**, especially when execution is delayed, retried after a restart, or routed via an external broker in another process.

~~~mermaid
flowchart TD
    H["HTTP span / order"] --> P["publish OrderPlaced"]
    P --> S{"Synchronous or async listener?"}
    S -->|"Synchronous + context present"| Child["Can create listener child span in same trace"]
    S -->|"Async + propagated context"| Prop["Span links to upstream if instrumentation supports it"]
    S -->|"Async missing context / late retry"| Root["Span may belong to a new trace"]
    Child --> Corr["eventId remains the business correlation key"]
    Prop --> Corr
    Root --> Corr
~~~

Crucially, **trace context is not transaction context**. Copying context to connect traces does not carry the publisher's JDBC transaction or EntityManager onto the listener thread. With **@ApplicationModuleListener**, the listener's dedicated transaction must be managed according to listener semantics, independently of trace linking.

### EventId: A Correlation More Durable Than Thread-Local

Include **eventId** in the event contract and log it alongside business details in both publisher and consumer logs:

~~~text
2026-11-27T09:00:00Z INFO module=order
  action=event_published eventType=OrderPlaced
  eventId=e-102 orderId=o-300 traceId=4bf92f...

2026-11-27T09:00:01Z INFO module=notification
  action=listener_started eventType=OrderPlaced
  eventId=e-102 traceId=7c82...

2026-11-27T09:00:02Z INFO module=notification
  action=listener_completed eventId=e-102 durationMs=103
~~~

The IDs above are illustrative data; **two different traceIds can still belong to the same business flow**. To correlate across a retry after an application restart, an `eventId` in payload/registry/logs is generally far more reliable than hoping a thread-local context survived.

## 7. Enabling Module Span Instrumentation and Exporter

### 7.1. Spring Modulith Observability

Current Spring Modulith releases provide **spring-modulith-starter-insight** to bundle both Actuator and observability. If you only need observability, you can use **spring-modulith-observability-core** along with appropriate Actuator/tracing dependencies:

~~~groovy
dependencies {
    // Convenient option for apps wanting both Actuator and observability:
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

A **compatible BOM/release train** between Spring Boot and Spring Modulith is required. Standalone observability artifact names changed between older and newer lines, so verify your exact version's documentation before copying dependencies. **The Insight starter does not automatically select, configure, or deploy a tracing backend**.

### 7.2. Spring Boot 4.x Example: OpenTelemetry/OTLP

In the Spring Boot 4.x line, configure using the current starter and property namespace:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
~~~

This example uses **OTLP/HTTP** to an OpenTelemetry Collector or compatible receiver backend. Port **4318** typically receives OTLP/HTTP with the **/v1/traces** path; port **4317** typically serves OTLP/gRPC without an analogous HTTP path. **localhost** is evaluated from inside the application's runtime; when running in Docker/Kubernetes, an internal hostname is usually needed instead of localhost.

### 7.3. Spring Boot 3.x Example: Micrometer Tracing Bridge

For projects using Spring Boot 3.x and a compatible Spring Modulith release, tracer/exporter declarations can look like:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
~~~

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
~~~

Important difference: **Spring Boot 3.x** typically uses **management.otlp.tracing.endpoint**, whereas the **Boot 4.x** example uses **management.opentelemetry.tracing.export.otlp.endpoint**. Do not mix properties between the two branches; use the BOM and documentation for your deployed version.

**Sampling probability 1.0** should only be used in labs to locate traces easily. In production, tune it according to traffic, retention, and cost. **Not seeing a span in the backend does not mean the listener did not run**: the trace may not have been sampled or export may have failed.

## 8. Context Propagation for Asynchronous Listeners

If a listener uses **@Async**, the executor determines the handling thread. Spring Framework describes using **Micrometer Context Propagation** and **ContextPropagatingTaskDecorator** to carry observation context into tasks.

Example configuring an executor **explicitly chosen by the application**:

~~~java
package com.example.shop.infrastructure;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncObservabilityConfiguration {

    @Bean("observedEventExecutor")
    ThreadPoolTaskExecutor observedEventExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("event-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
~~~

To illustrate **selecting the specific executor**, with an explicitly declared transactional Spring Framework listener:

~~~java
@Component
class AlternativeNotificationListener {

    @Async("observedEventExecutor")
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    @TransactionalEventListener
    public void on(OrderPlaced event) {
        // Handle event in a new transaction, outside the publisher thread.
    }
}
~~~

Imports required in this example: **Async**, **Transactional**, **Propagation**, **TransactionalEventListener**, **Component**. A compatible **io.micrometer:context-propagation** library is needed on the classpath; some starters provide it transitively, so verify the runtime dependency tree.

**Do not automatically assume @ApplicationModuleListener will use observedEventExecutor merely because the bean exists.** That convenience annotation relies on the application's async executor selection and configuration. To confirm context propagation for a real listener, you must know **exactly which TaskExecutor executes the listener** and test `traceId`/MDC on that thread. Changing a global **ApplicationEventMulticaster** can also affect other listeners; avoid doing so just to fix one trace without evaluating transaction behavior first.

### Scope and Limits of Context Propagation

- **Trace context** connects observability signals; it does not replace **reliable event delivery**.
- **Security context** and **transaction context** have their own mechanisms; do not treat tracing context propagation as propagating all ThreadLocals.
- If an event is retried from the registry after a restart or sent via a broker, explicit trace context propagation is needed across that boundary; correlating via **eventId** is a practical choice when the old parent span no longer exists.
- Events and baggage/headers must not contain emails, tokens, personal data, or sensitive payloads merely for trace lookup convenience.

## 9. How to Read a Listener Span Inside a Trace

Once you have an exporter and a backend like Zipkin, Grafana Tempo, or Jaeger, proceed as follows:

1. Send an order-creation request and record **orderId/eventId**.
2. In the backend, filter services by **spring.application.name** (for instance, **shop-modulith**) and the test time window.
3. Open the trace containing the request or module entry span and search for spans with **module.identifier=notification**.
4. Inspect **module.invocation-type=event listener**, **module.method**, start/end timestamps, and error details.
5. If the listener span is not in the same trace, search logs by **eventId** to obtain the other `traceId` and open that trace.
6. Cross-check results with **event publication status** and actual business state; never draw conclusions solely from green/red span colors.

### Interpreting Duration

Suppose in a lab environment:

| Milestone | Relative time |
| --- | ---: |
| Publisher calls `publishEvent` | 0 ms |
| Order transaction commits | 25 ms |
| Executor starts invoking listener | 120 ms |
| Listener finishes processing | 205 ms |

Then:

- **Queue/wait delay from publish to listener start** is roughly 120 ms (measured via appropriate logs/metrics/timestamps).
- **Listener execution duration** is roughly 85 ms (the candidate for span duration when the span wraps the invocation directly).
- **Total time from publish to listener completion** is roughly 205 ms.

These are hypothetical numbers for learning how to read timelines; **the module listener span does not automatically measure the entire 205 ms**. If the listener performs an external email operation and merely enqueues a task, a successful span at 205 ms does not prove the email reached the recipient.

### When There Are Multiple Listeners

~~~mermaid
flowchart TD
    P["OrderPlaced published"] --> L1["Notification listener span"]
    P --> L2["Reporting listener span"]
    L1 --> O1["Create email send request"]
    L2 --> O2["Update report"]
    O1 --> R["Independent outcome per listener"]
    O2 --> R
~~~

Each listener can start, finish, or fail at different times. When a durable registry is enabled, publication status is generally tracked **per target listener** and should not be collapsed into a single success state merely because the event was published.

## 10. Listener Failures, Retries, and What Spans Mean

**"Listener started" differs from "listener succeeded"**. Spring Modulith provides an Event Publication Registry to track event delivery to transactional listeners when configured with a suitable backend. The registry aids investigation when a listener fails; version and configuration determine lifecycle states, retry policies, and republication behavior.

### Cases to Distinguish

| Scenario | Possible observability clues | Next things to check |
| --- | --- | --- |
| Publisher calls `publishEvent`, transaction rolls back | Publisher log or related span may exist; `AFTER_COMMIT` listener does not run. | Transaction outcome; do not look for an after-commit listener span if the event was never eligible to fire. |
| Transaction commits, worker has not started yet | Event/registry entry exists, no listener invocation span yet. | Executor, backlog, publication status, startup/restart state. |
| Listener starts and throws an exception | Module span may carry error metadata if recorded by instrumentation; stack trace in logs. | Publication status, retry policy, idempotency. |
| Listener succeeds but exporter fails | Listener finishes, backend shows no span. | Exporter/collector/trace sampling/logs. |
| Listener runs again for the same `eventId` | Multiple listener spans may appear at different times/traces. | Retries and unique constraints; do not assume a new event was published. |
| Listener writes to DB successfully, then external email API fails later | Listener span may look "successful" within the listener code's scope. | Notification request state, target API, outbox/queue, reconciliation. |

**Error spans do not trigger retries on their own.** Tracing assists investigation; correctness depends on transactions, the registry, recovery policies, and **idempotency**. When a listener has called an external API before marking the publication complete, a retry can cause duplicate side effects. Use `eventId` as a deduplication key in the DB/consumer; for external APIs, consider idempotency keys or an outbox.

### Do Not Confuse Spring Modulith States with Span Status

In Spring Modulith 2.x, the Event Publication Registry has its own publication lifecycle states such as **PUBLISHED**, **PROCESSING**, **COMPLETED**, **FAILED**, and republication states depending on version. These are **event-processing states** in the publication layer. Conversely, **span status** reflects how instrumentation recorded a single execution segment. The two signals are related but do not replace each other; a publication can be `FAILED` without any exported trace.

## 11. Combining Spans with Metrics, Logs, and the Module Graph

| Source | Answers the question | Limitation |
| --- | --- | --- |
| **Module graph** | Which modules, APIs, and dependencies exist? | Structural view; does not confirm a runtime execution. |
| **/actuator/modulith** | Which modules and dependencies does the running build recognize? | Not a list of completed listener invocations. |
| **module.events.published** | How many times were domain events published? | Not a "listener succeeded" counter. |
| **Listener module span** | How long did an instrumented listener call take, and which trace does it belong to? | Excludes arbitrary queue waits; no guarantee every call is sampled/exported. |
| **Structured logs** | Which `eventId` ran/failed where, and with what business details? | Requires consistent formatting and correlation design. |
| **Event Publication Registry** | Which publications are incomplete or processed depending on backend/version? | Does not replace tracing latency/correlation analytics. |
| **Executor/queue metrics** | Queue depth, worker count, and wait time for async tasks. | Typically requires dedicated instrumentation for the active executor. |

Spring Modulith provides the domain event publication metric **module.events.published**, along with counters per event type/module. If the metric increments while listener spans do not appear, do not jump to concluding the listener was skipped: check **transaction phase**, **sampling**, **observability module**, **executor**, **trace exporter**, and **backend**.

### Custom Listener Metrics Worth Considering

The following names are **suggested business metrics**, not a promise that Spring Modulith creates them automatically:

| Suggested metric | Type | Goal |
| --- | --- | --- |
| **domain_event_listener_completed_total** | Counter | Number of completed listener runs by `eventType`, `listener`, `outcome`. |
| **domain_event_listener_failed_total** | Counter | Failure counts for alerting and error-rate comparisons. |
| **domain_event_listener_duration_seconds** | Timer/Histogram | Listener processing time across p95/p99. |
| **domain_event_pending_publications** | Gauge | Count of pending publications from an appropriate registry. |
| **domain_event_oldest_pending_age_seconds** | Gauge | Age of the oldest pending publication. |
| **domain_event_executor_queued** | Gauge | Queue depth of the instrumented executor. |

Use bounded-cardinality labels (**module**, **eventType**, **listener**, **outcome**). Never use **eventId/orderId** as metric labels. Those identifiers belong in logs or detailed span lookups when permitted by data policies.

## 12. Hands-On Verification of Listener Spans End-to-End

A lab exercise can implement two modules, **order** and **notification**, in the same Spring Boot application. When placing an order, the publisher emits **OrderPlaced**; the listener receives it after commit and writes a notification request to the DB.

### Preparation

1. Choose compatible Spring Boot and Spring Modulith versions; add the Insight starter and tracer/exporter per section 7.
2. Start Zipkin or a Collector with a real trace backend. If using OTLP/HTTP, confirm the receiver listens on port **4318**; a Collector with only a debug exporter only prints traces to Collector logs.
3. Temporarily set sampling to **1.0** in the lab and configure **spring.application.name=shop-modulith**.
4. Enable logs containing **traceId/spanId** and include **eventId** in both publisher and consumer.
5. Verify the `order` and `notification` modules are recognized using the module graph or **/actuator/modulith** when exposed.

### Experiment A — Successful Execution

**Action:** Call the order creation API once and inspect the DB/notification request result.

**Expected evidence:** Logs show **OrderPlaced published** and listener start/finish, with one or more traces found in the backend. If instrumentation detects the listener, verify a span with **module.identifier=notification** and **module.invocation-type=event listener**. If only an HTTP span appears, check instrumentation and sampling conditions before concluding the listener did not run.

### Experiment B — Rollback Before Commit

**Action:** In an integration test, start a transaction and throw an exception to roll back after publishing the event.

**Expected evidence:** With an **AFTER_COMMIT** listener, no notification side effect occurs. Having no listener span in this scenario is **by design**; event publication logs should reflect status per the configured transaction/registry rules.

### Experiment C — Failure Inside the Listener

**Action:** In a test environment, make a listener dependency throw an exception.

**Expected evidence:** The publisher committed while the listener failed; error logs contain `eventId`. If traces are collected, inspect the module listener span and error. If a persistent registry is enabled, check incomplete/FAILED publication state per version, then handle safe retries.

### Experiment D — Lost Context on Async Execution

**Action:** Compare `traceId` in publisher and listener logs using the current executor. If propagation is missing, configure TaskDecorator/Context Propagation on the **right executor** and retry.

**Expected evidence:** Trace correlation improves once configured properly. Even so, keep **eventId** to link business flows during retries or whenever a single continuous trace is absent.

### Experiment E — Diagnosing the Telemetry Pipeline

**Action:** Confirm the listener processes events, then temporarily misconfigure the OTLP endpoint in the lab.

**Expected evidence:** Logs/DB state show the listener ran, yet traces do not reach the backend; the fault lies in the exporter/collector rather than the listener. Restore the endpoint and re-test to distinguish **lost telemetry** from **lost business processing**.

### Result Checklist

| Check | Passing condition |
| --- | --- |
| Proper publisher/consumer | `OrderPlaced` published from `order`, listener resides in `notification`. |
| Module instrumentation present | Dependencies and module detection are accurate; traces include module entry spans when sampled. |
| Span metadata | `module.identifier`, `module.name`, `module.method`, `module.invocation-type` present when recorded by instrumentation. |
| Proper timing | `AFTER_COMMIT` listener produces no side effects if the transaction rolls back. |
| Proper transaction isolation | Async listener runs independently and does not roll back the committed order. |
| Correlation | `eventId` present in both publisher and listener; `traceId` behaves as expected per propagation. |
| Fault distinction | When the listener fails, registry/logs/tracing each reflect status in their respective roles. |
| Deduplication | Retrying the same `eventId` does not create duplicate business records. |

## 13. Diagnosing Missing or "Unexpected" Spans

| Symptom | Causes to distinguish | How to verify |
| --- | --- | --- |
| No span visible for listener | Listener did not run or was not instrumented; sampling/exporter may also drop the span. | Check `eventId` logs, side effects, registry, module detection, tracer, and exporter. |
| Event-published counter exists but listener span is missing | Metric counts publisher, distinct from listener invocation; or async has not run yet. | Check transaction phase, queue, listener logs, and trace sampling. |
| HTTP span exists, no module span | Missing Spring Modulith observability or interaction did not pass an instrumented API point. | Check Insight/observability core, Spring beans, module API, version. |
| Listener span is a root span in a different trace from HTTP | Context did not cross the executor, retry occurred after restart, or no parent existed at execution time. | Check `TaskExecutor`, Context Propagation, `eventId` logs. |
| Two listener spans for the same `eventId` | May be multiple retries or multiple listeners. | Check listener identity, publication status, and invocation timestamps. |
| Short listener span duration while email arrives late | Listener may only enqueue a request or measure part of the workflow. | Track email gateway status, outbox, downstream latency. |
| Listener span succeeds while registry remains incomplete | Registry completion/transaction may have failed after side effects executed. | Check transactions, registry logs, retries, and idempotency. |
| Missing spans at low request rates | Sampling < 100%, collector/backend drops, wrong service/time-range filter. | Test 100% sampling in lab, verify exporter and service name. |
| `module.method` tag differs from expectation | Naming convention/version or different method interception. | Compare `module.identifier`, `invocation-type`, and actual library versions. |
| Trace contains personal data | Custom span attributes/logging recorded sensitive payloads. | Review semantic conventions, data limits, and retention policy. |

Follow this investigation order: **did business logic run → was the listener invoked → did instrumentation create an Observation → did the tracer sample it → did exporter/collector receive it → is the backend displaying the right time range/service**. Never edit listener code before distinguishing a business bug from a telemetry failure.

## 14. Design Principles for Valuable Spans

**Prefer stable boundaries.** Module entry spans should represent interactions between application modules or event reception by a listener, rather than every private method. For finer detail, instrument key business steps explicitly with Micrometer Observation instead of generating thousands of spans for trivial operations.

**Do not let tracing replace correctness.** Sampling and exporters can drop trace data; transactions, idempotency, and registries are what verify and recover event processing. Never make business logic depend on whether a trace exists.

**Respect asynchrony.** After-commit listeners run at a different time and in a different transaction from the publisher. When comparing durations, separate **queue wait**, **execution time**, and **external side effect completion**. A span starting when the listener is invoked cannot automatically measure time spent prior to scheduling.

**Maintain a durable investigation trail.** Include **eventId** in event payloads, correlation IDs in logs, metrics by module/eventType on dashboards, and module attributes in tracing. Do not require every event to share the HTTP request's `traceId` before concluding a flow is correct.

**Separate stable metadata from personal data.** `module.identifier`/`module.method` are helpful for filtering; never put tokens, emails, or sensitive payloads into metric labels, and govern span attributes alongside trace retention.

## 15. References

Official documentation to verify APIs and behavior for your project's versions:

- **Spring Modulith — Production-ready Features:** https://docs.spring.io/spring-modulith/reference/production-ready.html — Module Entry Span, module attribute set, Insight starter, event publication metrics.
- **Spring Modulith — Working with Application Events:** https://docs.spring.io/spring-modulith/reference/events.html — ApplicationEventPublisher, @TransactionalEventListener, @ApplicationModuleListener, and Event Publication Registry.
- **Spring Framework — Observability Support:** https://docs.spring.io/spring-framework/reference/integration/observability.html — Micrometer Observation, instrumentation scope, @EventListener, and context propagation.
- **Spring Boot — Tracing:** https://docs.spring.io/spring-boot/reference/actuator/tracing.html — Micrometer Tracing, samplers, OTLP/Zipkin exporters, and trace propagation across components.
- **Spring Boot 3.5 — Tracing:** https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html — dependencies and properties when an application uses Spring Boot 3.x.

## 16. Summary

An **event listener span** in Spring Modulith is observable evidence of **an instrumented listener invocation**, typically identified via **module.invocation-type=event listener** alongside **module.identifier**, **module.name**, and **module.method**. A span can reveal timing and errors for the execution segment covered by instrumentation, yet it does not by itself represent the full elapsed time from event publication until external side effects finish.

When a listener executes after commit and asynchronously, the publisher's transaction is already independent of the listener, and trace context can be lost across executor or retry boundaries. To verify runtime behavior, combine **module spans**, **module graph/Actuator**, **event metrics**, **structured logs with eventId**, **context propagation**, and the **Event Publication Registry when configured**. Doing so enables you to accurately distinguish an unprocessed event, a failed listener, or simply a trace that failed to export to the backend.
