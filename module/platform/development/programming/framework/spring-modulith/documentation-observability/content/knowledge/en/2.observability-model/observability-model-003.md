# Publishing Domain Events and Asynchronous Processing

In a Spring Boot application organized with **Spring Modulith**, application modules should have clear boundaries: the order module owns order business logic, the notification module owns notifications, and the payment module owns payments. **Domain events** allow one module to announce what happened in the business domain so other modules can react without the publishing module calling directly into their implementations.

This lesson belongs to the **Observability Model** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: using Spring Modulith to document application module boundaries and observe interactions inside a Spring Boot application. Therefore, beyond how events are published and consumed, the focus is on **determining when work actually runs, when it counts as completed, and which operational signals prove it**. Concepts of the module graph, Actuator, event metrics, tracing, and context propagation connect directly to asynchronous processing flows.

## 1. From Direct Calls to Domain Events

Suppose placing an order must save the order, send a confirmation email, and record data for reporting. Implementing direct service calls after saving the order creates several issues:

- The **order** module must know the APIs of **notification** and **reporting**, increasing coupling between modules.
- An error or delay while sending an email can prolong the order placement flow.
- It becomes hard to separate a failure in the core business operation from a failure in a secondary task.
- When processing moves to a background thread, a successful HTTP response no longer proves that all tasks have completed.

Instead, the **order** module publishes an **OrderPlaced** event. Interested modules can subscribe to handle the event under a public contract. An event expresses **a fact that has occurred**, not a command instructing a specific module to perform an action.

| Concept | Example | Meaning |
| --- | --- | --- |
| Domain event | **OrderPlaced** | An order has been created according to business rules. |
| Command | **SendOrderConfirmation** | A request to perform a specific action. |
| Publishing module | **order** | Owns order-creation rules and when the event is emitted. |
| Consuming modules | **notification**, **reporting** | Independently choose how to react to published events. |
| In-process event bus | **ApplicationEventPublisher** | Dispatches events to Spring listeners within the same application. |
| Out-of-process event broker | Kafka, RabbitMQ, etc. | Transports messages across processes; requires dedicated integration. |

**ApplicationEventPublisher does not by itself turn events into durable messages on a broker.** With Spring Modulith, modules can communicate via Spring application events within the same process. When cross-service communication is needed, a separate externalization/broker step with appropriate delivery guarantees must be designed.

### Designing the Event Contract

A useful event should be named in the past tense, be immutable, carry sufficient data for consumers, and have a stable identifier:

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

In this example, **OrderPlaced** is placed in the accessible API of the **order** module; consumers do not need to depend on that module's entities, repositories, or internal packages. **eventId** identifies a specific event emission during retries; **orderId** is the business key; **occurredAt** records when the event was created. Do not put full JPA entities, sensitive data, or lazy-loading object graphs into the payload.

An event should accurately represent business state and be emitted where that state changes. If fields must be added later, consider compatibility between publisher and listeners; for contracts externalized to a broker, versioning rules become even more important.

## 2. Publishing Events Within a Business Transaction

The **order** module saves the order and publishes the event via **ApplicationEventPublisher**:

~~~java
package com.example.shop.order;

import java.time.Instant;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public UUID place(CreateOrderRequest request) {
        Order order = orders.save(Order.from(request));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.getId(),
                Instant.now()
        ));

        return order.getId();
    }
}
~~~

This is an **illustrative snippet**: **Order**, **OrderRepository**, and **CreateOrderRequest** are hypothetical domain types in the project. The key elements to recognize are **@Transactional** and **events.publishEvent(...)**.

Distinguish two points in time:

1. Calling **publishEvent** happens *inside* the checkout method, while the transaction may not yet have committed.
2. Whether a listener actually executes before or after commit depends on the **listener type**, not on the **publishEvent** call alone.

If the receiving module uses a regular synchronous listener, handler code can run immediately on the caller thread. If the receiving module uses a post-commit transactional listener, work begins only at the corresponding phase after the transaction commits successfully. This distinction determines whether side tasks see committed data or can disrupt the main business flow.

## 3. Choosing the Right Listener Model

| Mechanism | Default timing | Thread / transaction | What to observe |
| --- | --- | --- | --- |
| **@EventListener** | When the event is published | Usually synchronous, same thread; may run inside the publisher's transaction | Listener latency and errors can directly impact the publisher. |
| **@TransactionalEventListener** | **AFTER_COMMIT** | Bound to transaction phases; the annotation itself does not create async execution | Whether events are skipped without a transaction; whether callbacks run after commit. |
| **@Async** combined with listener | Per configured executor | Runs on another thread | Async errors, executor queuing, and observability context propagation. |
| Spring Modulith **@ApplicationModuleListener** | After transaction commit | Transactional listener behavior, asynchronous execution, and a separate transaction | Completion/failure of each listener, retries, and post-commit latency. |

**@ApplicationModuleListener** is a convenient choice for asynchronous communication between application modules: it combines transactional listener behavior with asynchronous execution and a dedicated transaction boundary for the listener. This avoids confusing **"the order transaction committed"** with **"the notification module processed successfully"**.

Example of a listener in the **notification** module:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.order.OrderPlaced;
import lombok.RequiredArgsConstructor;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
class OrderPlacedListener {

    private final NotificationRequestRepository requests;

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        // Persist notification request to the notification module's DB.
        // eventId must have a unique constraint to avoid duplicates on retry.
        if (!requests.existsByEventId(event.eventId())) {
            requests.save(new NotificationRequest(
                    event.eventId(), event.orderId()
            ));
        }
    }
}
~~~

In this example, the notification repository and entity are hypothetical components. The existence check is illustrative; in real implementations, a **unique constraint on eventId** prevents duplicates when two concurrent threads process the same event. If the listener calls an external email system, add deduplication at the target system or store the send task in an appropriate outbox/queue table. Do not treat a database transaction and an external email send as a single atomic transaction.

### Three Misunderstood Scenarios

**The order transaction rolls back.** With an **AFTER_COMMIT** transactional listener, the callback is not invoked for an event from a rolled-back transaction. Conversely, a synchronous **@EventListener** may already have executed before the rollback, so placing side-effecting tasks there requires caution.

**No active transaction exists.** By default, **@TransactionalEventListener** does not execute if no suitable transaction is active, unless fallback execution is configured. A test calling the publisher outside a transaction can behave differently from the actual production flow.

**The listener fails after the order has committed.** Errors in an asynchronous listener do not automatically roll back the publisher's already-committed transaction. The system must track failed executions, decide on replay policies, and ensure listeners are safe under duplicate processing.

## 4. Event Lifecycle and Asynchronous Boundaries

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Order module
    participant D as Database
    participant R as Publication registry
    participant N as Notification module
    C->>O: place order
    O->>D: Save order in transaction
    O->>O: publish OrderPlaced
    opt Durable registry enabled
        O->>R: Record incomplete publication
    end
    O->>D: Commit transaction
    O-->>C: Return order result
    O-->>N: Dispatch after commit, async
    N->>N: Process in separate transaction
    alt Processing succeeds
        N-->>R: Mark publication complete if registry enabled
    else Processing fails
        N-->>R: Publication remains incomplete if registry enabled
    end
~~~

The diagram illustrates a logical timeline; actual ordering between returning the HTTP response and the async worker starting can vary depending on scheduling. **Do not rely on the client receiving HTTP 200/201 to conclude that the email has been sent**.

The publisher's transaction is solely responsible for the consistency of the order business operation. An async listener has its own lifecycle: it may start late, fail, be retried, or re-run after an application restart if recovery is configured. Consequently, the states **published**, **in progress**, **completed**, and **needs reprocessing** must be distinguished operationally.

### State Interpretation Table

| Observed state | What can be asserted | What cannot yet be asserted |
| --- | --- | --- |
| Publisher calls **publishEvent** | The event was handed to the in-process event mechanism | That the transaction committed; that all listeners received and finished it. |
| Publisher transaction commits | Core business state changes are confirmed | That async listeners have finished processing. |
| Listener starts | The secondary task received a chance to execute | That the task is durable, succeeded, or ran only once. |
| Listener returns normally | Listener handler execution finished per application code | That external system side effects were exactly-once. |
| Incomplete publication exists | Work exists that requires investigation or recovery | That the event definitely produced no side effects. |

## 5. Event Publication Registry: Tracking Event Delivery

Spring Modulith provides the **Event Publication Registry** mechanism to track event publications to transactional event listeners. When configured with an appropriate **durable** implementation (e.g., JDBC/JPA-based), the registry can persist pending publications within the publisher's transaction and record completion when each listener finishes. This is valuable because asynchronous processing can fail after business data has already committed.

Keep three limitations in mind:

1. **The registry depends on actual dependencies and configuration.** Do not assume every application automatically gets durable persistence just by calling **publishEvent**.
2. **An incomplete publication does not imply infinite automatic retries.** Finding, replaying, or scheduling recovery requires checking the API and configuration of the Spring Modulith version in use.
3. **Duplicate processing can occur.** A listener may perform a side effect and crash before recording publication completion. On replay, the same event may be delivered again. Designing for **at-least-once + idempotency** is safer than assuming exactly-once.

For example, the listener writes a notification row with a unique key on **eventId**. If the first run inserts the row successfully but fails before marking the publication complete, the next run sees the same eventId and avoids inserting a duplicate row. For external APIs, verify whether the receiver supports an **idempotency key**. If not, you may need a send-state table, outbox, or reconciliation process.

The registry tells you **which listeners still have outstanding work**; it does not fully replace message brokers, dead-letter queues, backoff policies, retry limits, and external system observability.

## 6. Runtime Observability: Module Graph, Actuator, Metrics, and Tracing

The **module graph** answers **"which module is allowed to depend on which?"**. Generating architectural documentation from Spring Modulith shows application modules and their dependency relationships, including public contract context between them. However, a static architecture diagram cannot answer **"which event failed at 14:05?"**.

For operational questions, combine these sources:

| Information source | Questions answered | Limitations to remember |
| --- | --- | --- |
| Module verification & module graph docs | Are there boundary violations or calls into internal packages? | Reflects structure/relationships; does not prove a runtime event succeeded. |
| Actuator & Spring Modulith integration | Which modules exist in the app; how are health and metrics endpoints behaving? | Endpoints require proper dependencies, configuration, and exposure; module endpoint is not a delivered-event list. |
| Event Publication Registry | Which publications are incomplete; which listeners need attention? | Requires backing store and operational process; incomplete state may require side-effect reconciliation. |
| Micrometer metrics | Are event volumes, errors, durations, or backlogs rising or falling? | Custom business metrics must be instrumented or emitted from appropriate systems. |
| Distributed tracing | Which flow created the order and which listener/module handled it next? | Traces can break across async boundaries if observation context is not propagated. |
| Structured logs | Which eventId failed; what stack trace occurred? | Requires consistent correlation IDs and avoiding logging sensitive data. |

If Actuator integration for application modules is enabled, you can inspect the module-describing endpoint such as **/actuator/applicationmodules**, depending on version and exposure settings. **/actuator/health** and **/actuator/metrics** serve app health and metrics; **/actuator/prometheus** requires the corresponding registry/exposure. Trace data is usually exported to a tracing backend (e.g., Jaeger/Tempo/Zipkin via appropriate observability tooling), not guaranteed merely because Actuator is running.

### 6.1. Metrics to Monitor

The names below are **recommended custom business metrics**, not a guarantee that Spring Modulith auto-generates every metric with these exact names:

| Suggested metric | Type | Interpretation |
| --- | --- | --- |
| **domain_event_published_total** | Counter | Number of events published, tagged by event type and publishing module. |
| **domain_event_listener_completed_total** | Counter | Number of successful listener completions by event type, listener, and outcome. |
| **domain_event_listener_failed_total** | Counter | Number of failed executions, exposing the failure rate. |
| **domain_event_processing_duration_seconds** | Timer/Histogram | Listener execution time; track p50/p95/p99. |
| **domain_event_pending** | Gauge | Number of incomplete publications from the registry or actual queue mechanism. |
| **domain_event_oldest_pending_age_seconds** | Gauge | Age of the oldest incomplete publication. |

Choose tags with **bounded cardinality** such as event type, publisher module, listener, and outcome. Do not use **eventId**, **orderId**, email, or trace ID as metric tags: near-unique values create excessive cardinality. Those identifiers belong in structured logs and traces.

Example monitoring criteria:

- **Pending count** grows continuously while publish rate stays steady: check workers, listener errors, and retry mechanisms.
- **Oldest pending age** exceeds expected SLA: investigate stuck publications, even when pending count is small.
- **p95 listener duration** rises: check external dependencies, DB contention, or overloaded executors.
- **Failure rate** spikes after a deployment: identify the deployed module/listener and version, then inspect logs and traces.

### 6.2. Traces Crossing Asynchronous Boundaries

An order-creation HTTP request usually has an active trace. After commit, **@ApplicationModuleListener** runs on a background thread where trace context, MDC, and other thread-locals are **not preserved by default**. Check how Micrometer Tracing / Context Propagation and your executor or TaskDecorator are configured for your stack and version.

A verifiable practice:

1. On the publisher thread, log **traceId**, **module=order**, **eventId**, and **orderId**.
2. Keep **eventId** inside the event as a business correlation key independent of thread-locals.
3. In the listener, start or link the processing observation/span; log **module=notification**, **eventId**, status, and duration.
4. Compare publisher and listener traces in your observability backend. If traces are split, look up both sides by eventId and fix propagation configuration as needed.

Do not assume **@Async** automatically propagates all security context, MDC, or tracing context. Nor should you embed sensitive data into events solely to stitch traces. For audit trails or long-term investigation, durable correlation IDs inside events and persistent logs are more reliable than trace retention alone.

### 6.3. Correlatable Log Example

~~~text
2026-11-27T09:00:00Z INFO  module=order
  action=order_placed eventType=OrderPlaced
  eventId=7d1e... orderId=0c42... traceId=ab12...

2026-11-27T09:00:01Z INFO  module=notification
  action=listener_started eventType=OrderPlaced
  eventId=7d1e... traceId=ab12...

2026-11-27T09:00:03Z ERROR module=notification
  action=listener_failed eventType=OrderPlaced
  eventId=7d1e... errorType=MailGatewayTimeout
~~~

These values are illustrative data only. In real deployments, **traceId in the listener may differ or be absent** if propagation is not configured; having the same **eventId** on both lines is the reliable link provided directly by the event contract.

## 7. Runbook for Investigating a Production Failure

Scenario: a customer places an order successfully, yet the confirmation email never arrives.

**Step 1 — Verify the business transaction.** Look up **orderId** in the DB and search for the **OrderPlaced** publish log. If the transaction rolled back, do not expect an **AFTER_COMMIT** listener to run. If it committed, proceed to inspect the async flow.

**Step 2 — Locate the event and listener.** Use **eventId** to correlate publisher logs, the registry (if present), and notification logs. If no listener logs exist, check listener registration, transaction presence, dispatch/executor behavior, and application health.

**Step 3 — Classify the failure.** Listener never ran, ran and threw an exception, succeeded without calling mail, or the mail gateway accepted the request and failed downstream are distinct root causes. They require different instrumentation points.

**Step 4 — Check outstanding publications.** When a durable registry is enabled, inspect incomplete publications and decide on replay using your deployed version's mechanism. Before replaying, verify listener idempotency and reconcile side effects to prevent duplicate emails.

**Step 5 — Confirm recovery.** Watch the publication transition to complete, pending age drop, success metrics rise, and actual delivery in the notification system. Relying solely on the publisher's HTTP success or a listener-started metric leaves the investigation incomplete.

### Common Failure Matrix

| Symptom | Possibilities to check | Remediation direction |
| --- | --- | --- |
| No listener logs after publisher call | Publisher lacked a transaction; transaction rolled back; listener not registered; executor not running | Inspect transaction boundaries, annotations and bean scanning, and logs/traces at dispatch time. |
| HTTP succeeds but email fails | Listener runs async after commit; external dependency failed | Use registry/logs/metrics to locate failed publications and safely retry. |
| One event produces two emails | Retry after side effect, duplicate processing, or worker race | Enforce eventId, unique constraints, and sender-side idempotency. |
| Trace stops at publisher | Context not propagated across executor | Inspect Micrometer Context Propagation and executor config; correlate via eventId. |
| Pending count rises while CPU stays low | Listener I/O-bound, starved executor workers, slow downstream | Measure duration, queue/wait time, timeouts, and downstream capacity. |
| Listener sees uncommitted data | Synchronous listener ran inside publisher transaction | Review **@TransactionalEventListener**/**@ApplicationModuleListener** and transaction boundaries. |
| Adding retries duplicates data | Listener is not idempotent | Enforce business-key constraints and safely handle duplicate deliveries. |

## 8. Verifying Architecture and Behavior

The module graph documentation shows intended structure; tests and observability show whether the application actually behaves as designed. Verify layer by layer.

### Verifying Module Boundaries

In architecture tests, Spring Modulith provides the **ApplicationModules** API to verify module dependency rules:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**ShopApplication** is the main Spring Boot class in this example. This check catches invalid module dependencies, but **does not replace event tests**; it does not prove that listeners run after commit or behave idempotently. Spring Modulith can also generate documentation/module diagrams, useful for comparing publish/subscribe contracts against source structure.

### Verifying Timing and Resilience

An integration test suite should cover:

1. **Commit:** create an order successfully; verify **OrderPlaced** carries the right **orderId** and the listener runs after commit.
2. **Rollback:** publish an event inside a transaction then force a rollback; verify the **AFTER_COMMIT** listener creates no notification task.
3. **Async:** wait conditionally until completion; do not assert the listener finished immediately when **place(...)** returns.
4. **Failure:** simulate a downstream exception; confirm the publication remains incomplete when a durable registry is configured.
5. **Recovery:** replay the same event; verify exactly one notification request is created thanks to **eventId** and DB constraints.
6. **Observability:** confirm logs contain eventId, metrics reflect outcome/duration, and trace/correlation works across thread switches.

In practice, you can use Spring Modulith's integration testing / Scenario support to wait for events and verify outcomes. When testing async behavior, prefer bounded-timeout conditional waits over fixed **Thread.sleep(...)**; if tests rely on a registry backend, start that real backend rather than inferring durability from a mocked event bus.

### Measurable Acceptance Criteria

| Goal | Evidence |
| --- | --- |
| **order** module does not depend on **notification** implementation | Module boundary verification and public event contract review. |
| Rolled-back orders emit no notifications | Integration test with transaction rollback. |
| Failed async work does not roll back committed orders | Integration test with listener failure verifying order data stays intact. |
| Duplicate events do not create duplicate notification records | Replay/concurrency test and unique constraint on eventId. |
| Stuck events are detectable | Registry query/pending metric and oldest-pending-age alerts. |
| Flow is traceable from HTTP request to listener | Trace with configured propagation and eventId in both modules' logs. |

## 9. Design Decisions to Document in Module Docs

**Consistency level.** If business rules require payment and order creation to succeed or fail together, do not automatically convert every step into async events. Asynchronous events suit post-processing tasks that tolerate delay, or distributed workflows with explicit compensation policies.

**Event ordering.** Multiple events for the same **orderId** can be processed out of order across executor threads or retries. When ordering matters, include an aggregate version/sequence and consumer-side or transport-level ordering controls.

**Operability.** Define retry/backoff policies, attempt limits, dead-letter handling procedures, retention periods, and access permissions for event data. Publication-tracking tools do not decide business policies by themselves.

**Boundary-level observability.** Document at least the publisher module, event type, listener module, transaction phase, side effects, idempotency key, and associated metrics/logs/traces. That bridges architecture documentation and operational reality.

**Never rely on traces for correctness.** Tracing supports investigation and performance tuning; business correctness must be protected by transactions, registries, business state, and idempotency, even when sampling omits a trace.

## 10. Summary

In Spring Modulith, **ApplicationEventPublisher** provides an event-driven communication point between modules. **@ApplicationModuleListener** executes listeners post-commit and asynchronously in a separate transaction, making publisher success and listener success **two independent milestones**. When a durable **Event Publication Registry** is enabled, the system gains visibility into incomplete publications for investigation and recovery; listeners still require idempotency during replay.

To verify modular architecture in production, use the **module graph** to confirm dependency boundaries, **Actuator** to inspect application state, **metrics** to catch latency/errors/backlogs, **tracing** to follow execution paths, and **eventId in structured logs** to correlate reliably across async boundaries. That shifts the operational question from **"was the event published?"** to an evidence-backed question: **"which module handled it, when, with what outcome, and can it recover safely?"**
