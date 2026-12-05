# Event Listener Failures and Span Status

## 1. Lesson Objectives

In a Spring Boot system split into multiple application modules, a business event emitted in one module can be handled asynchronously in another. When a listener encounters an error, the critical questions go beyond *"Was an exception thrown?"*:

- Did the source transaction finish? Did the listener's business data commit or roll back?
- In what state did Spring Modulith record the event publication for that listener? Can it be redelivered?
- Does the trace include a span for the failed attempt? Is that span marked `ERROR`, `UNSET`, or missing altogether?
- Did context (trace ID, MDC) propagate across the async thread, and does it still exist when retrying after an application restart?

This lesson, **Event Listener Failures and Span Status**, belongs to the **Asynchronous Events** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The module uses Spring Modulith to document application module boundaries, inspect the module graph, and observe runtime interactions in Spring Boot via Actuator, event metrics, tracing, and context propagation. The focus here is **accurately determining a listener's failure state from three independent sources: the event publication registry, transactions, and tracing**.

After this lesson, you will be able to write listeners that rethrow failures properly, explain whether a successful trace implies an event finished processing, trace attempts/retries, and build deliberate failure tests.

## 2. Scenario: An Event Crossing Two Modules

Suppose the application has two application modules:

- `orders`: confirms an order and emits an `OrderCompleted` event.
- `invoicing`: receives the event to write a data projection for billing.

Invoicing processing might fail because the database is temporarily unreachable. That error happens **after** the order was confirmed, so we do not want to roll back the order transaction merely because an asynchronous listener failed.

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant O as orders
    participant R as Event Publication Registry
    participant A as Async executor
    participant I as invoicing
    participant T as Trace exporter
    U->>O: Confirm order
    O->>R: Record publication for listener
    O-->>U: Source transaction commits / HTTP succeeds
    R->>A: Dispatch OrderCompleted after commit
    A->>I: Run @ApplicationModuleListener
    I->>I: Write projection -> throw exception
    I-->>R: Processing attempt failed
    I-->>T: Span records error (if instrumented)
    Note over R,I: Registry retains publication for recovery
    R->>A: Resubmit per policy
    A->>I: Reprocess same eventId
    I->>I: Succeeds this time
    I-->>R: Publication completed
```

Key prerequisite: the application must **enable the event publication registry with a suitable durable store**. `@Async` or `@ApplicationModuleListener` alone will not make events crash-safe if publication persistence is not configured properly.

### 2.1. Event and Publisher Example

```java
package com.example.orders;

import java.util.UUID;

// Immutable payload with eventId to identify the same event across retries.
public record OrderCompleted(UUID eventId, UUID orderId) {}
```

```java
package com.example.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders; // Provided by the application
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId) {
        var order = orders.findById(orderId).orElseThrow();
        order.markCompleted();
        orders.save(order);
        events.publishEvent(new OrderCompleted(UUID.randomUUID(), orderId));
    }
}
```

With the default transactional event listener behavior, the listener runs in the `AFTER_COMMIT` phase of the source transaction. If the source transaction rolls back, no post-commit execution occurs as shown in the diagram. Each event has its own `eventId` and that `eventId` **stays unchanged upon redelivery**, enabling duplicate detection.

## 3. Three Distinct States to Observe

Never use a single `status` field to conclude everything. Each state answers a different question:

| Source | Question Answered | Example Values |
|---|---|---|
| Publisher's transaction | Did the initial order mutation commit? | `COMMITTED`, `ROLLED_BACK` (business concept) |
| Listener's transaction | Did the listener's projection mutation commit? | `COMMITTED`, `ROLLED_BACK` |
| Event publication registry | Is the listener's publication completed or awaiting recovery? | `PUBLISHED`, `PROCESSING`, `FAILED`, `COMPLETED`… |
| Trace span | Was the *observed execution attempt* recorded as an error? | OpenTelemetry `UNSET`, `ERROR`, occasionally `OK` |

**Common pitfall:** `FAILED` in the event registry is a publication's state; `ERROR` on a span is the state of **one execution attempt**. An event can have one `ERROR` attempt followed by an `UNSET` retry attempt, after which the publication becomes `COMPLETED`. The two attempts may belong to two separate traces.

### 3.1. Publication Lifecycle Across Spring Modulith Versions

Starting with **Spring Modulith 2.0**, event publications follow an explicit lifecycle:

```mermaid
flowchart TD
    P[PUBLISHED] --> X[PROCESSING]
    X -->|Listener succeeds| C[COMPLETED]
    X -->|Listener throws| F[FAILED]
    F -->|Resubmit| R[RESUBMITTED]
    R --> X
    X -->|Hung / crash / stale| F
```

From **Spring Modulith 2.2** onward, `ABANDONED` was added when a policy decides to stop retrying a failed publication. In Spring Modulith **1.x**, documentation and APIs focus on distinguishing *completed* from *incomplete*; do not mechanically apply 2.x status enums to 1.x.

Watch three scenarios carefully:

1. **Listener throws an exception:** the publication can transition to `FAILED` (2.x); the failure record is retained for policy-based recovery.
2. **Process crashes mid-run:** there may be no finished span or caught exception. The publication can get stuck in `PROCESSING`; 2.x provides a staleness monitor when configured.
3. **Listener finishes successfully:** the publication becomes `COMPLETED`, or is deleted/archived depending on the completion mode. Not seeing a row in an "incomplete" table is insufficient proof of completion without knowing the storage configuration.

The Event Publication Registry tracks publications **per target listener**. One event consumed by two listeners can have one `COMPLETED` publication and one `FAILED` publication.

### 3.2. OpenTelemetry Span Status

A span represents an operation with start/end timestamps, trace ID, span ID, and attributes. In OpenTelemetry:

| Status | Meaning | Interpretation |
|---|---|---|
| `UNSET` | No explicit status set | Usually the normal outcome of a completed operation; **does not mean it did not run** |
| `ERROR` | Operation recorded an error | Requires instrumentation reporting the error to the span |
| `OK` | Success explicitly set | Not all instrumentation sets `OK`; absence of `OK` does not prove failure |

**An exception does not automatically turn every span into `ERROR`.** Behavior depends on instrumentation scope, whether the exception was observed or swallowed, and how the exporter/bridge forwards data to the backend. With Micrometer Observation, calling `observation.error(ex)` explicitly signals an error in the Observation lifecycle before calling `stop()`. In some setups, instrumentation automatically detects uncaught exceptions leaving a method; verify rather than guessing.

An `ERROR` span also does not mean the initial HTTP request failed: if HTTP already returned 200 before the async listener failed, you can have a **normal HTTP span** paired with an **`ERROR` listener span**.

## 4. Setting Up Spring Modulith and Observability

### 4.1. Required Components

For a Spring Boot application using Spring Modulith, typical dependencies include:

| Purpose | Dependency / Requirement |
|---|---|
| Module structure and events | `spring-modulith-starter-core` |
| Durable publications | Choose matching starter such as `spring-modulith-starter-jdbc` or `spring-modulith-starter-jpa` and configure a database |
| Runtime module graph + observability | `spring-modulith-starter-insight`; or `spring-modulith-actuator` and `spring-modulith-observability-core` |
| Micrometer & monitoring | Spring Boot Actuator, Micrometer Tracing bridge (OpenTelemetry or Brave), matching exporter |
| Across thread boundaries | Micrometer Context Propagation and a `TaskDecorator` on the chosen executor |
| Testing | `spring-modulith-starter-test`, Spring Test, and an appropriate tracing/test registry |

Select **Spring Boot–compatible versions** from your BOM; do not mix 1.x and 2.x artifacts arbitrarily. Configuration examples below reflect APIs available in Spring Framework 6.1+ and Spring Modulith 2.x; on older stacks, adjust for your actual version's APIs.

Without a tracing bridge, `ObservationRegistry` can still operate and emit metrics, yet spans are not guaranteed to appear in Zipkin/Tempo/Jaeger. Without a durable event registry, there is no reliable guarantee that failed events can recover across restarts.

### 4.2. Reading the Module Graph and Metrics

Spring Modulith Insight/Actuator can expose `GET /actuator/modulith` to inspect modules and dependencies. The `EVENT_LISTENER` dependency type indicates architectural interaction via events; it **does not show the success state of individual events**.

When observability is enabled, Spring Modulith can emit spans for calls crossing module APIs; module entry spans typically carry keys such as:

- `module.identifier`
- `module.name`
- `module.method`
- `module.invocation-type` (for example `event listener`)

The `module.events.published` metric and `module.events.published.<module>.<event-type>` metrics count **event publications**. They are not counters of successful listeners. To track failure rates, processing duration, or incomplete queues, add processing Observations/metrics and monitor the event registry.

Actuator exposure must be configured via Spring Boot settings and protected with appropriate access controls; never treat an administrative endpoint as public by default.

## 5. Implementing a Listener with Failure Instrumentation

### 5.1. How Does `@ApplicationModuleListener` Work?

The `org.springframework.modulith.events.ApplicationModuleListener` annotation combines:

- `@TransactionalEventListener`: processes the event in the post-commit phase by default.
- `@Async`: dispatches processing onto another executor.
- `@Transactional(propagation = REQUIRES_NEW)`: gives each attempt an independent transaction.

This decouples `invoicing`'s execution lifecycle from `orders`'s transaction. The source transaction succeeding **does not guarantee** the listener will succeed afterward.

### 5.2. Listener Pattern Recording and Rethrowing Exceptions

Example using Java 17+, Spring Boot, Micrometer Observation, and Spring Modulith. Assumes the application provides `InvoiceProjectionService` and has configured `ObservationRegistry` with a suitable tracing handler:

```java
package com.example.invoicing;

import com.example.orders.OrderCompleted;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceEventListener {

    private static final Logger log =
        LoggerFactory.getLogger(InvoiceEventListener.class);

    private final InvoiceProjectionService projections;
    private final ObservationRegistry observationRegistry;

    public InvoiceEventListener(
            InvoiceProjectionService projections,
            ObservationRegistry observationRegistry) {
        this.projections = projections;
        this.observationRegistry = observationRegistry;
    }

    @ApplicationModuleListener
    public void on(OrderCompleted event) {

        Observation observation = Observation
            .createNotStarted("invoicing.order-completed.process",
                              observationRegistry)
            .lowCardinalityKeyValue("listener", "invoice-projection")
            .lowCardinalityKeyValue("event.type", "OrderCompleted")
            // eventId is unique per event: logs/tracing only,
            // do not add as a low-cardinality metric tag.
            .start();

        try (Observation.Scope ignored = observation.openScope()) {
            projections.applyOnce(event.eventId(), event.orderId());
            log.info("Invoice projection applied, eventId={}", event.eventId());

        } catch (RuntimeException ex) {
            // Signal error to Micrometer; tracing handler may set span ERROR.
            observation.error(ex);
            log.error("Invoice projection failed, eventId={}",
                      event.eventId(), ex);

            // REQUIRED so the registry observes the processing attempt failed.
            throw ex;

        } finally {
            observation.stop();
        }
    }
}
```

**Scope of the example:** The manual `Observation` measures **the body of `on(…)`**. `@ApplicationModuleListener`'s transaction interceptor may commit after the method body returns; if commit fails in the outer transaction layer, the custom span here may already have stopped without seeing the commit failure. Likewise, failures before the method is entered (deserialization/dispatch/executor) fall outside this span. When defining "listener success" to include commit, monitor transactions/registry and instrument at a boundary wrapping the transaction according to AOP advisor ordering.

With `spring-modulith-observability-core`, a module entry span may already exist; add a custom span only when you truly need timing and attributes for a specific sub-step. The module entry span can serve as the custom span's parent when current tracing context flows properly into the thread.

### 5.3. Avoid Swallowing Exceptions

The following is a design bug:

```java
@ApplicationModuleListener
public void on(OrderCompleted event) {
    try {
        projections.applyOnce(event.eventId(), event.orderId());
    } catch (Exception ex) {
        log.error("Cannot process {}", event.eventId(), ex);
        // Not rethrown: framework may treat listener as succeeded.
    }
}
```

Dangerous outcome: logs contain an error yet the method returns normally; the registry may mark `COMPLETED`, and the publication will not be eligible for retry. If application code sets span `ERROR` yet swallows the exception, you are even more likely to end up with an **`ERROR` span + completed registry**. Relationships among signals must be interpreted within each signal's own scope, never inferring one state from another.

If an error is truly resolved inside the method by a real fallback and the business outcome **is legitimately considered complete**, not rethrowing may be valid; explicitly define completion criteria and distinguish transient errors from intentional business rejections.

### 5.4. Ensuring Safe Reprocessing

Retries can invoke the same event multiple times. Enforce **idempotency** inside the same transaction as the business mutation:

```java
@Service
public class InvoiceProjectionService {

    private final ProcessedEventRepository processedEvents;
    private final InvoiceProjectionRepository invoices;

    public InvoiceProjectionService(
            ProcessedEventRepository processedEvents,
            InvoiceProjectionRepository invoices) {
        this.processedEvents = processedEvents;
        this.invoices = invoices;
    }

    // Invoked inside @ApplicationModuleListener's REQUIRES_NEW transaction.
    public void applyOnce(UUID eventId, UUID orderId) {
        if (processedEvents.existsByEventId(eventId)) {
            return; // Duplicate retry: do not apply business logic again.
        }

        invoices.upsertFromOrder(orderId);
        processedEvents.save(new ProcessedEvent(eventId));
    }
}
```

The `ProcessedEvent` entity and repositories here are application-defined components; the database needs a **unique constraint** on `eventId` to prevent two concurrent executions from both passing the `exists` check. Recording "processed" and updating the projection must live in the same transaction. For external non-database side effects (sending emails, calling payment systems), use target-side deduplication, inbox/outbox patterns, or an appropriate idempotency key.

## 6. Propagating Trace Context Across `@Async`

### 6.1. Why Do Listeners Lose the Parent Trace?

The HTTP request thread typically holds the current trace/span in `ThreadLocal`. When `@Async` moves the listener onto another pool, context does not automatically appear on the worker thread unless the executor is configured. Consequences:

- The listener creates a new **root span** or lacks trace context, making it hard to attach to the original request.
- Listener logs lack `traceId`/`spanId` because MDC was not transferred across threads.
- The listener's error span may still exist, yet sit outside the publishing operation's trace.

Spring Framework 6.1+ provides `ContextPropagatingTaskDecorator` to carry Observation/ThreadLocal logging context into tasks. Example configuring an executor used by Spring `@Async`:

```java
package com.example.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncEventConfiguration {

    @Bean(name = "taskExecutor")
    public Executor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("modulith-events-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

Verify the **actual executor** used by `@ApplicationModuleListener`; if the project declares multiple executors or an `AsyncConfigurer`, a bean named `taskExecutor` might not be the one chosen. Context propagation also requires matching context accessors registered and Micrometer Context Propagation on the classpath.

**Limitation:** the decorator snapshots context when the task is submitted; if an event is redelivered hours later or after an application restart, the original in-memory trace context is gone. At that point, start a new trace for the retry and use `eventId` in logs/span attributes to link executions. Never promise a single continuous trace across a crash/restart.

### 6.2. Illustrating a Failed Trace Followed by Retry

Example of two attempts for the same `eventId=ev-42`:

```text
traceId = T-100
  orders.complete                       status=UNSET
    invoicing.order-completed.process  status=ERROR
      exception.type=DataAccessResourceFailureException
      eventId=ev-42

[event publication: FAILED; attempt 1]

traceId = T-900   // retry attempt after recovery, with a new trace
  invoicing.order-completed.process  status=UNSET
    eventId=ev-42

[event publication: COMPLETED; attempt 2]
```

This is **simulated data**, not a default export format of any tracing backend. In UI backends, a successful span may appear as "success," "unset," or carry no status label. Do not require every span to display `OK` as an acceptance criterion.

When you need to clarify relationships across traces, put `eventId`/`publicationId` in structured logs and span attributes (high cardinality) under security and storage limits; **never** use individual `eventId`s as counter/timer tags.

## 7. Publication Retries and What They Mean for Spans

### 7.1. Two Mechanisms with Different Roles

The **Event Publication Registry** stores state so events can be redelivered to listeners. The **trace exporter** collects evidence for each execution attempt. Storing an `ERROR` span does not trigger a retry; conversely, the registry can retry successfully even when trace sampling drops spans.

In Spring Modulith 2.x, example of manually resubmitting `FAILED` publications:

```java
import java.time.Duration;
import org.springframework.modulith.events.FailedEventPublications;
import org.springframework.modulith.events.ResubmissionOptions;
import org.springframework.stereotype.Component;

@Component
public class FailedEventRecovery {

    private final FailedEventPublications failed;

    public FailedEventRecovery(FailedEventPublications failed) {
        this.failed = failed;
    }

    // Invoked from a controlled, authorized ops tool or scheduled job.
    public void resubmitEligible() {
        failed.resubmit(
            ResubmissionOptions.defaults()
                .withBatchSize(25)
                .withMaxInFlight(4)
                .withMinAge(Duration.ofSeconds(30))
        );
    }
}
```

The `FailedEventPublications` and `ResubmissionOptions` APIs were introduced in Spring Modulith 2.0. On Spring Modulith 1.x, use `IncompleteEventPublications` and its version-appropriate overloads. Do not treat this call as "retry at most once": each resubmission creates another execution and can still fail.

You can enable:

```properties
spring.modulith.events.republish-outstanding-events-on-restart=true
```

However, **the default is `false`**. Automatic republishing on restart is often unsafe in multi-instance deployments: one instance may still be processing a publication that another restarting instance tries to resend. Build a policy selecting sufficiently aged publications, capping concurrency, and enforcing idempotency.

In Spring Modulith 2.x, the staleness monitor can mark overdue `PUBLISHED`/`PROCESSING`/`RESUBMITTED` records as `FAILED` if configured with a non-zero duration. In 2.2+, publications can become `ABANDONED` per policy. Never set the staleness threshold shorter than a valid listener's normal processing duration.

### 7.2. Failures Can Occur at Many Points

| Failure Point | Registry | Typical Observed Span | Action Needed |
|---|---|---|---|
| Publisher rolls back before commit | No post-commit attempt exists | HTTP/publisher span may show error | Inspect source transaction |
| Listener throws exception in body | Publication failed/incomplete | Listener span `ERROR` if recorded properly | Rethrow exception, prepare retry |
| Listener swallows exception | May mark `COMPLETED` despite unfinished work | May show `ERROR` or `UNSET` | Fix success/failure semantics |
| Listener transaction commit fails | Publication may stay incomplete | Custom span around *method body* may have finished normally | Observe transaction + registry |
| Process crashes before span finishes | Publication left dangling/stale | Span may be missing | Check staleness/post-crash recovery |
| Retry succeeds | `COMPLETED` or handled per completion mode | New span, typically `UNSET` | Verify idempotency and retry history |
| Span dropped by sampling/exporter | Registry still records state | No span visible | Check sampling/exporter config |

Especially when a listener is just a method wrapped by transaction advice, *method body success* does not guarantee *commit success*. Never measure only until method return and conclude the whole event completed.

## 8. Observing Failures with Logs, Metrics, and Spans

### 8.1. Identifiers and Data Classification

Structured logs should include:

```json
{
  "module": "invoicing",
  "listener": "InvoiceEventListener",
  "eventType": "OrderCompleted",
  "eventId": "ev-42",
  "attempt": 1,
  "outcome": "failed",
  "exceptionType": "DataAccessResourceFailureException",
  "traceId": "T-100",
  "spanId": "S-3"
}
```

These values are illustrative. `attempt` should come from the registry or retry manager; do not infer it from local log counts across multiple instances.

| Value | Suitable as Metric Tag? | Appropriate Location |
|---|---|---|
| `module`, `listener`, `eventType` | Yes, if value set is bounded | Low-cardinality metric tags/span attributes |
| `outcome=success|error` | Yes | Metric tag / structured log |
| `exceptionType` | Conditionally (bounded exception types) | Metric tag, span/log |
| `eventId`, `orderId` | No | Structured log / controlled trace attribute |
| `traceId`, `spanId` | No | Log correlation / tracing |
| Full payload contents | No | Only when scrubbed of sensitive data for a clear purpose |

### 8.2. Useful Operational Indicators

- **Event publication rate:** `module.events.published` from Spring Modulith; on its own, this does not tell you listeners succeeded.
- **Listener processing time:** timer from the `invoicing.order-completed.process` Observation when a suitable meter `ObservationHandler` is registered.
- **Processing failure ratio:** ratio of `outcome=error` attempts over total attempts, or `error`-tagged metrics emitted by Micrometer Observation.
- **Registry backlog:** count of `FAILED` or incomplete publications, age of oldest publication, and repeat processing counts.
- **Business latency:** time from event publication to `COMPLETED` publication, computed from persisted timestamps if available.
- **Missing trace rate:** verify sampling and exporter errors before using trace counts to estimate event totals.

In Micrometer, `DefaultMeterObservationHandler` can produce timers tagged with `error` based on `observation.error(ex)`. When alerting, pair error metrics with registry backlog to distinguish a quickly recovered glitch from a sustained outage.

### 8.3. Reading Traces to Verify Module Boundaries

When opening a trace, look for a module entry span with `module.invocation-type=event listener`, identifying the publishing and receiving modules. Cross-check against Spring Modulith's module graph: the graph states **architectural dependencies**, while traces show **actual runtime execution paths**.

If a listener span carries the wrong module name or lacks a module identifier, check the package scope Spring Modulith recognizes as an application module, whether the method call goes through a Spring proxy, and observability configuration. If the span exists but does not connect to the HTTP span, check the executor/task decorator and when context was submitted.

## 9. Deliberately Testing Failure States

Tests that merely assert "event was published" do not prove failed listeners were retained or spans were marked `ERROR`. Test each layer:

### 9.1. Unit Test: Listener Does Not Swallow Exceptions

This is a simple logic test, without AOP/async/registry running:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

import io.micrometer.observation.ObservationRegistry;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class InvoiceEventListenerTest {

    @Test
    void failureMustEscapeListenerBody() {
        InvoiceProjectionService projection =
            mock(InvoiceProjectionService.class);
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        doThrow(new IllegalStateException("Database unavailable"))
            .when(projection).applyOnce(eventId, orderId);

        var listener = new InvoiceEventListener(
            projection,
            ObservationRegistry.create());

        assertThrows(IllegalStateException.class,
            () -> listener.on(new OrderCompleted(eventId, orderId)));

        verify(projection).applyOnce(eventId, orderId);
    }
}
```

If this test still passes when the listener catches and ignores the error, the test is broken; its purpose is proving the exception escapes the method. `ObservationRegistry.create()` has no tracing handler attached, so **it cannot verify span status**.

### 9.2. Integration Test: Publication Fails Then Recovers

Use `@ApplicationModuleTest` or `@SpringBootTest` with a real/embedded registry repository and a service stub configured to fail on the first attempt and succeed on the second.

1. Invoke the publisher through a `@Transactional`-proxied Spring bean. The transaction must **genuinely commit**; default test rollback can prevent `@TransactionalEventListener` from ever running. Use `TransactionTemplate` or configure the test without automatic rollback.
2. Force `InvoiceProjectionService.applyOnce` to throw an exception on the first attempt; use bounded waiting (`Awaitility` or Spring Modulith `Scenario`) since the listener runs asynchronously.
3. Observe that the source transaction committed, the listener failed, the publication remains in the registry (in 2.x, `FAILED` after error handling completes), and no projection row was written.
4. Clear the fault, invoke the appropriate resubmit API, and wait for the publication to turn `COMPLETED` and the projection to appear **exactly once**.
5. Inspect spans recorded by an in-memory tracer/exporter: the first attempt recorded an error; the second finished normally; note that trace IDs may differ.
6. Replay the same `eventId` once more and verify unique constraints/idempotency block duplicate writes.

**Do not use `Thread.sleep` with guessed delays to assume async processing finished.** Wait on concrete conditions with a timeout and inspect registry state after the listener transaction ends.

### 9.3. Testing Span Status

In an OpenTelemetry-based setup, you can use an in-memory span exporter (from OpenTelemetry SDK test dependencies), configure sampling high enough to capture test spans, and assert:

- The span for the failed listener attempt has `ERROR` **when instrumentation is configured to set error status**.
- The exception is recorded as an event/attribute appropriately; logs include `eventId` and trace ID.
- The retry attempt gets its own span and finishes normally (typically `UNSET`; `OK` is not required).
- When using a custom `Observation` like Section 5.2, `invoicing.order-completed.process` exists once per attempt and has `stop()` called on both success and failure.

If no tracer is wired into `ObservationRegistry` or traces are dropped by sampling, tests must not conclude the method never ran. Verify instrumentation setup separately and verify business state via the registry.

### 9.4. Comprehensive Test Matrix

| Case | Publisher | Listener | Expected Registry State | Expected Span |
|---|---|---|---|---|
| Normal | Commit | Succeeds | `COMPLETED` | Listener ends, typically `UNSET` |
| Listener fails | Commit | Throws exception | `FAILED` or incomplete per version | `ERROR` if error recorded |
| Error caught & swallowed | Commit | Method returns normally | May mark `COMPLETED` | Do not infer from registry |
| Publisher rolls back | Rollback | Does not run after commit | No committed publication for this attempt | No corresponding listener span |
| Retry succeeds | Already committed | Succeeds on attempt 2 | `COMPLETED` | New span; possibly new trace |
| App crashes mid-processing | Commit | Killed mid-flight | Incomplete/stale per policy | Span may be missing |
| Context not propagated | Commit | Can still execute | Unaffected by trace | Orphaned/new root span |
| Span not exported | Commit | Can succeed or fail | Registry reflects actual state | No trace record visible |
| Listener commit fails | Commit | Method returned | Cannot be treated as complete | Body span may not show `ERROR` |
| Marked `ABANDONED` (2.2+) | Commit | Failed and exhausted policy retries | `ABANDONED` | Historical error spans may exist |

Experiments must confirm the **Spring Modulith version**, completion mode, and registry store type before asserting specific status enum names.

## 10. Common Diagnostic Pitfalls

### "Listener Logged an Exception, Yet Registry Shows `COMPLETED`"

Check whether a `catch` block swallowed the exception, whether a fallback legitimately completed the business criteria, whether the listener truly runs through the `@ApplicationModuleListener` proxy, and whether the registry tracks that exact listener. An exception that is logged without rethrowing is generally treated by the framework as method success.

### "Trace Shows `ERROR`, Yet Order Endpoint Returned 200"

This can be by design: the publisher's transaction committed and returned HTTP 200 before the asynchronous listener failed. Track projection and registry state to determine business impact rather than retroactively turning the earlier transaction's HTTP 200 into a 500.

### "Listener Failed, Yet No `ERROR` Span Appears"

Observability may be disabled, tracing bridge/exporter missing, sampling dropping spans, exception occurring outside instrumentation scope, or the exception caught without calling `observation.error(ex)`. Verify `error()`, `stop()`, and trace exporter configuration.

### "Span Shows `SUCCESS`/`UNSET`, Yet Registry Shows `FAILED`"

The method body may have finished before transaction commit failed, or the span only wrapped a successful inner step while an outer layer failed. Check when the span stopped, transaction advice ordering, wrapped listener beans, and Event Publication Registry logs.

### "After Restart, Listener Has a Different `traceId`"

A registry-driven retry after restart is a fresh execution and cannot automatically restore an old `ThreadLocal` trace context. Use `eventId` or a persistently stored correlation key to join multi-trace histories.

### "Event Ran Twice or Two Instances Processed It Simultaneously"

Check resubmission policies, whether republish-on-restart is enabled in a multi-replica setup, and database idempotency. Ensure business effects are idempotent even when the registry tracks in-flight status.

## 11. Hands-On Lab and Acceptance Criteria

**Exercise:** Create two modules `orders` and `invoicing`. On order confirmation, publish `OrderCompleted(eventId, orderId)`; the listener writes a projection to the database. On the first attempt, intentionally inject a transient error from `invoicing`'s repository.

Artifacts to collect:

1. A module map or `/actuator/modulith` output showing the `EVENT_LISTENER` dependency.
2. Evidence that `orders`'s transaction committed while the listener failed.
3. Logs showing `eventId`, trace ID, and listener stack trace; the failed attempt's span observed with `ERROR` when instrumentation is active.
4. Evidence the publication remains recoverable in the registry; verify `FAILED` status when running an appropriate Spring Modulith 2.x release.
5. After resubmission, the projection is created **once**, the publication completes, and a new attempt span exists.
6. Toggle executor context propagation off and back on to compare trace structures; confirm trace linkage across `@Async` depends on configuration.
7. Simulate a commit failure or mid-flight crash to see why method/span success alone cannot prove publication completion.

**Acceptance criteria:** explain the difference between registry `FAILED` and span `ERROR`; never swallow exceptions unintentionally; implement retry/idempotency policies; read logs, metrics, and traces within their true scope; and reproduce at least one post-retry recovery scenario.

## 12. Official Documentation

- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, Event Publication Registry, lifecycle states, and resubmission.
- [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module actuator, module entry spans, and event publication metrics.
- [Spring Modulith – Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html): completion mode, restart republish, and staleness settings.
- [Micrometer – Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): Observation lifecycle and `observation.error(ex)`.
- [Spring Framework – Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): event listeners and context propagation.
- [Spring Framework – ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): decorator for tasks running on other threads.
- [OpenTelemetry – Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/): meaning of `UNSET`, `ERROR`, and `OK`.
