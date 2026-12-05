# Context Propagation Through Event Infrastructure

In a Spring Boot application structured with **Spring Modulith**, a workflow may begin in the `orders` module, publish an `OrderConfirmed` event, and be handled asynchronously in the `notifications` module. Both modules still run within **the same application**, yet the event handler can run on another thread, in another transaction, and even be replayed after an application restart. Without **context propagation**, traces easily fragment into disconnected pieces, listener logs lose `traceId`, and tracing a business flow across modules becomes difficult.

This lesson belongs to the **Asynchronous Events** chapter of **Spring Modulith Documentation & Observability**. Its goal is to explain how context propagates through Spring's event infrastructure, how to configure executors and Micrometer to link observations, how to verify event flows across transactions, retries, and restarts, and how to preserve application module boundaries in production.

> **Scope:** "Context" here primarily means **observability context** (`Observation`, trace/span, and selected logging/correlation metadata). Do not assume context propagation automatically transfers transactions, persistence contexts, user permissions, or arbitrary `ThreadLocal` values to another thread.

## 1. Why Do Asynchronous Events Break Observability?

Consider this flow:

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant API as HTTP / orders
    participant TX as Transaction orders
    participant EVT as Event infrastructure
    participant EX as Async executor
    participant N as notifications
    User->>API: POST /orders/{id}/confirm
    API->>TX: confirm order
    TX->>EVT: publish OrderConfirmed
    TX-->>API: commit succeeded
    EVT->>EX: schedule listener after commit
    EX->>N: process OrderConfirmed (new transaction)
    N-->>EX: complete / exception
    API-->>User: HTTP response
```

Message ordering in the diagram shows only the logical flow. Whether the listener finishes before or after the HTTP response depends on executor scheduling and load. The core point is that **the listener no longer runs on the same call stack or transaction** as the publisher.

In synchronous methods, a `ThreadLocal` remains accessible to downstream methods called on the same thread. However, when Spring dispatches work to a pooled thread:

```text
http-nio-8080-exec-2                        module-events-3
  current traceId = 1a2b...                 current traceId = ? 
  current Observation = HTTP request        current Observation = ?
  MDC["traceId"] = 1a2b...                  MDC["traceId"] = ?
            │                                        ▲
            └── publish / schedule ─────────────────┘
```

Without proper copy/restore mechanics, `current Observation` on the worker can be `null`; a span created in the listener can start a **new trace**, logs lose IDs, or context from a previous task lingers if the application manipulates `ThreadLocal` improperly.

**Context propagation has two distinct moments:** at the **handoff point**, capture the permitted values; at the **execution point**, restore those values within the task's scope, then revert the thread's state when the task finishes. This establishes the observability link between publisher and handler.

## 2. Classifying Context Before Propagating

Not all data attached to a request shares the same lifecycle.

| Data | Example | Propagate to Listener? | Notes |
| --- | --- | --- | --- |
| Trace/span context | trace ID, span ID, trace flags | Yes, when continuing the causal execution chain | Use configured tracing bridge and propagation |
| Micrometer Observation | current observation | Yes, to link handler observations to the source task | Never keep the source observation open indefinitely |
| Logging correlation | MDC `traceId`, `spanId`, correlation ID | Selectively; prefer tracer-integrated logging | Custom MDC keys need an accessor or explicit restoration |
| Baggage/tracing metadata | policy-approved tenant/correlation labels | Only small, safe, necessary values | Never stuff PII or secrets into baggage |
| Event identity | `eventId`, `orderId`, timestamp | **Must be durable business/record data** for retries/restarts | Lives in the event payload, independent of `ThreadLocal` |
| Transaction context | `TransactionSynchronizationManager`, JPA `EntityManager` | **No** | Listeners should open their own transaction when writing data |
| HTTP request context | Servlet request, response, session | Usually **no** | Request may already be finished when the listener runs |
| Security context | `SecurityContextHolder`, active token | Do not propagate blindly | Re-design authorization for background work; pass a verified actor ID if needed |

Spring Modulith defines **module boundaries and integration flows**; Micrometer/Spring Boot handle observability context. They work together, yet **Spring Modulith does not turn `ThreadLocal` values into durable data** that survives restarts.

### Separating Trace ID from Event ID

A `traceId` describes an execution path recorded by the tracing backend, subject to sampling and retention limits. An `eventId` describes **a single business event emission**, must remain stable across retries, and can be persisted alongside the publication record. Never use a trace ID as an event's sole idempotency key.

During immediate post-commit execution, the handler can join the same distributed trace as the original request. When an event is replayed **after a restart**, the original publisher's `Observation` is no longer in memory. The listener should then create a new observation, linked via durable `eventId` or correlation ID. If the tracing backend supports **span links**, you can link to the originating trace via intentionally persisted metadata; never fabricate a still-open parent span.

## 3. Listener Variants and Context Handoff Timing

Spring Framework and Spring Modulith offer multiple ways to consume events:

| Usage | Execution Thread | Transaction | Propagation Requirement |
| --- | --- | --- | --- |
| Default `@EventListener` | Usually immediate on publishing thread | May run inside the source transaction | Without thread switch, current context is usually already present |
| `@Async @EventListener` | Async executor | Does not join source transaction automatically | Task executor must propagate context to preserve trace |
| `@TransactionalEventListener` (default `AFTER_COMMIT`) | Post-commit callback, usually original thread unless async is added | Reacts to source transaction; does not open a new write transaction by default | Verify context is still present at callback time |
| `@Async @TransactionalEventListener` | Executor after commit | Async task independent of source transaction | Capture context where the task is actually scheduled |
| `@ApplicationModuleListener` | Async listener | After commit in a dedicated transaction (`REQUIRES_NEW`) | Suitable executor, observation/context propagation, and durable correlation |

`@ApplicationModuleListener` is Spring Modulith's convenience annotation combining `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`. On success, the listener performs its own business work in a separate transaction, independent of the order-placing transaction. It is **not** a mechanism for inheriting the publisher's transaction.

**Commit note:** `@TransactionalEventListener` depends by default on an active transaction at publish time. If published outside a transaction without intentionally enabling `fallbackExecution` per application policy, the listener will not execute as a post-commit callback. When testing, do not wrap tests in a rolling-back transaction and conclude the listener lost context; verify actual commits.

**Multicaster note:** If you customize `ApplicationEventMulticaster` to dispatch events asynchronously globally, some transaction-bound listeners expect execution on the originating thread. Do not assume all event listeners automatically route through a single configured executor; verify dispatch flows per listener type and Spring Framework version.

## 4. Cross-Module Example: Orders and Notifications

Suppose a Spring Boot project has this layout:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
└── notifications
    └── internal
        ├── NotificationListener.java
        └── NotificationSender.java
```

The event lives in the `orders` module's public API so other modules can listen without referencing `orders.internal` classes. Define an event with stable identity:

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

Module `orders` publishes after mutating business data inside a transaction:

```java
package com.acme.shop.orders;

import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final ApplicationEventPublisher events;
    private final OrderOperations operations;
    private final Clock clock;

    public OrderService(ApplicationEventPublisher events,
                        OrderOperations operations, Clock clock) {
        this.events = events;
        this.operations = operations;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        operations.markConfirmed(orderId);
        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(), orderId, Instant.now(clock)));
    }
}
```

`OrderOperations` here is an **illustrative business API of the `orders` module**; provide a real implementation, data constraints, and a `Clock` bean in your application. This event must be published **inside an actual active transaction** so `AFTER_COMMIT` listeners only receive it when the source transaction commits.

In module `notifications`, handle and observe a single execution:

```java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.slf4j.MDC;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotificationListener {
    private final NotificationSender sender;
    private final ObservationRegistry observations;

    NotificationListener(NotificationSender sender,
                         ObservationRegistry observations) {
        this.sender = sender;
        this.observations = observations;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        try (var eventId = MDC.putCloseable(
                "eventId", event.eventId().toString())) {
            Observation.createNotStarted(
                    "shop.order.notification.handle", observations)
                .lowCardinalityKeyValue("module", "notifications")
                .highCardinalityKeyValue("event.id",
                        event.eventId().toString())
                .observe(() -> sender.sendForOrder(event.orderId()));
        }
    }
}
```

This is a **handler skeleton**, requiring a real `NotificationSender` plus logger/metrics configuration. `Observation.observe(...)` scopes the handler work. If a current observation propagated from the source, the new observation can attach to the active trace depending on the tracing bridge; otherwise, it still instruments the handler and can start a new trace. `event.id` is **high-cardinality metadata** for tracing and must never become a low-cardinality metric label.

Let exceptions from `sender.sendForOrder(...)` escape so the event infrastructure knows the listener failed. Logging and swallowing exceptions misleads the system into assuming the handler completed; depending on Spring Modulith configuration, this affects Event Publication Registry state and retry eligibility.

## 5. Configuring Tracing and Executors for Context Propagation

### 5.1. Required Components

In a Spring Boot application using Micrometer and Spring Modulith, components typically include:

| Component | Purpose |
| --- | --- |
| `spring-modulith-starter-observability` | Observes interactions across application module boundaries and domain events when supported |
| `spring-boot-starter-actuator` | Health, metrics, and observability foundation |
| Micrometer Tracing bridge (OpenTelemetry or Brave) | Translates Observations into tracing spans/contexts |
| Matching exporter and backend | Collects traces for lookup by trace ID, error, and module |
| Micrometer Context Propagation | Captures/restores registered values via `ThreadLocalAccessor`s |
| `ContextPropagatingTaskDecorator` | Wraps `TaskExecutor` tasks to restore context on worker threads |

Use a BOM compatible with your Spring Boot/Spring Modulith versions; pick **one** tracing bridge and a working exporter setup. Adding dependencies without configuring a tracer or opening proper `Observation` scopes will not automatically yield complete traces.

Example executor configuration on Spring Framework **6.1+**:

```java
package com.acme.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class EventExecutorConfiguration {

    @Bean("taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("module-event-");
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

A bean named `taskExecutor` is the familiar default choice for `@Async` when no explicit executor or `AsyncConfigurer` overrides it. **Verify that `@ApplicationModuleListener` actually runs on this executor**, especially if the application already has multiple `TaskExecutor`s, a custom `AsyncConfigurer`, or auto-configurations. If `@Async("customExecutor")` is used elsewhere, attach the decorator to **that `customExecutor`** too.

`ContextPropagatingTaskDecorator` takes a snapshot when the task is decorated/scheduled and restores it when the `Runnable` executes. When the task finishes, the scope closes and restores the worker thread's previous context. It is especially useful for Observation and logging contexts, but only transfers values with **registered accessors**; it does not copy arbitrary `ThreadLocal`s.

Some Spring Boot versions support enabling executor propagation automatically via a dedicated property. Check documentation for **the version you run**, and avoid stacking multiple decorators on top of each other, which adds overhead and complicates context debugging.

### 5.2. Capture-and-Restore Model

```mermaid
flowchart TD
    A["orders: current Observation/span"] --> B["AFTER_COMMIT: schedule @Async listener"]
    B --> C["TaskDecorator: capture context snapshot"]
    C --> D["Executor queue"]
    D --> E["Worker: restore ThreadLocal context"]
    E --> F["notifications: child/new Observation"]
    F --> G["finally: close scope, restore old context"]
    G --> H["Worker ready for next task"]
```

If right at the post-commit callback **no active observation/span remains**, the decorator cannot resurrect a vanished context; it can only capture whatever is still active when scheduled. When causal links must endure over long periods, design separate durable correlation metadata rather than expecting `ThreadLocal` to survive.

### 5.3. Propagating Context Manually on Non-Spring Executors

Tasks submitted to a custom `ExecutorService`, third-party callbacks, or custom schedulers may bypass `ThreadPoolTaskExecutor`. In those cases, use Micrometer Context Propagation's `ContextSnapshotFactory` API:

```java
import io.micrometer.context.ContextSnapshotFactory;
import java.util.concurrent.Executor;

public final class ContextAwareDispatch {
    private final Executor executor;
    private final ContextSnapshotFactory snapshots =
            ContextSnapshotFactory.builder().build();

    public ContextAwareDispatch(Executor executor) {
        this.executor = executor;
    }

    public void submit(Runnable work) {
        // Capture on the SUBMITTING thread while context is still active.
        var snapshot = snapshots.captureAll();
        executor.execute(() -> {
            try (var scope = snapshot.setThreadLocals()) {
                work.run();
            }
        });
    }
}
```

This example applies to tasks **within the same process and runtime lifecycle**. Appropriate accessors must be registered in `ContextRegistry` (in Spring Boot apps, verify whether auto-configuration already registers them). Scoping with `try-with-resources` is essential so worker threads never bleed previous request context into subsequent tasks. Do not double-wrap manually if the executor already uses an equivalent decorator.

**Never serialize `ContextSnapshot` into events, databases, or message brokers.** Snapshots are runtime structures for in-memory context handoff, not durable storage contracts or trace transport protocols across restarts.

## 6. Propagation Across Multiple Boundaries: Thread, Transaction, Process

Events can cross different boundaries, each requiring a distinct technique:

| Boundary | Observability Solution | What Must Not Be Assumed |
| --- | --- | --- |
| Synchronous method on same thread | Active Observation/tracer scope | Do not create new spans for every method |
| `@Async` in same JVM | Decorated executor or manual `ContextSnapshot` | Not all contexts propagate automatically |
| Listener running after commit | Capture context at schedule time; keep durable event identity | Does not share the source transaction |
| Immediate retry in same JVM | Stable event ID; per-attempt scope/span | Retry does not mean continuing the old span unchanged |
| Publication replay after restart | Durable event metadata/correlation ID; new trace or designed span link | Old `ThreadLocal`, HTTP request, and snapshot are gone |
| Broker / separate process | Inject/extract standard trace context via message headers alongside event ID | In-JVM `TaskDecorator` does not replace message propagation |

For instance, publishing events via Kafka/RabbitMQ requires **carrier headers** and inject/extract instrumentation to carry distributed traces. Meanwhile, internal Spring Modulith events replayed from the Event Publication Registry must be reconciled via persisted metadata. Never conflate these two mechanisms.

### New Transaction vs. Continued Trace

Suppose `OrderService.confirm()` writes an order in transaction A and publishes an event. The `@ApplicationModuleListener` starts transaction B after A commits. When trace context propagates successfully, both executions can **belong to the same trace**, yet:

- Transaction A has already completed; the listener must not read or write through A's persistence context.
- Transaction B commits or rolls back independently without rolling back A.
- Exceptions in B feed into event outcomes and retry mechanisms rather than reversing the already-sent HTTP response.
- A shared trace only expresses **execution causality**; it does not prove data across the two transactions achieved exactly-once semantics or immediate consistency.

To operate reliably, understand both **transaction boundaries** and **context boundaries**. They are independent concerns.

## 7. When the Event Publication Registry Stores and Replays Events

Spring Modulith supports the **Event Publication Registry** to track publications targeting supported transactional event listeners. With proper persistence configuration, the registry stores per-listener records inside the business transaction; when a listener succeeds, the publication is marked completed. Exact details depend on the registry storage module, configuration, and version in use.

Key distinctions regarding context propagation:

1. The registry can store the **serialized event**, target listener, and publication status. It **does not automatically persist the HTTP thread's active `Observation` or MDC** in a form restorable after process death.
2. On restart, pending records may be reprocessed depending on resubmission settings. In some Spring Modulith versions, automatic republishing on restart is **optional**; never assume it is enabled by default.
3. A reprocessed event may create a **new attempt/trace**. Link runs using durable `eventId` and, if needed, `correlationId` or controlled tracing links.
4. Listeners must be **idempotent** or use verified deduplication, because event delivery/retry does not guarantee exactly-once external side effects (emails, payment APIs, brokers, etc.).
5. Maintain metrics/logs tracking pending, failed, retried, and completed publications. Status names, management APIs, and staleness policies vary by version.

Newer Spring Modulith releases (the **2.x** line) feature a more detailed publication state model such as `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED`; on older versions consult the corresponding APIs/docs rather than assuming newer state names exist.

### Example of Post-Restart Correlation

```text
Run 1:
  trace A -> orders.confirm -> publish OrderConfirmed(eventId=E-42)
                                  |
                                  +-- registry records publication
  [process stops before listener finishes]

Run 2:
  [ThreadLocal/trace A no longer in memory]
  registry republishes E-42 -> trace B -> notifications.handle

Lookup correlation:
  eventId E-42 -> publication record -> attempt(s) -> trace A / trace B
```

`E-42`, `trace A`, and `trace B` are illustrative identifiers. To reconstruct this relationship, you must **intentionally capture and persist the event ID in logs, traces, and the registry** rather than expecting the tracing backend to infer links across two separate processes.

If operational policy requires storing `traceparent` in event metadata, verify source trustworthiness, trace context format, and linking policy. Reusing an old trace context hours later can distort apparent latency of the original request; using **span links** or correlation metadata often expresses replay semantics more accurately.

## 8. Observing with Actuator, Event Metrics, and Tracing

To verify propagation is working, do not stop at "logs have a `traceId`." Combine three sources:

| Source | Question It Answers | Common Trap |
| --- | --- | --- |
| Module graph/documentation | Which modules are allowed to depend on which? | A static graph does not show whether a specific event actually ran |
| Actuator/Micrometer metrics | How many events were published, what are error rates and handler latencies? | Event counts alone do not prove handlers completed |
| Correlated tracing/logs | Which listener did an event reach, on which thread, and where did it fail? | Sampling or missing propagation makes traces look broken |
| Event Publication Registry | Is a publication completed, pending, failed, or needing replay? | Status does not fully reflect external non-DB side effects if idempotency is missing |

Depending on version and observability starters, Spring Modulith provides metrics for published domain events, such as the `module.events.published` family and per-event/per-module counters. Verify **actual meter names at runtime** via `/actuator/metrics` or your metrics backend before building dashboards; do not assume every version generates `handler.completed` or `handler.failed`.

Suggested custom business metrics when needed:

- `event.handler.duration`: timer from handler start to completion/failure.
- `event.handler.attempts`: execution attempt counts per event type/consumer.
- `event.handler.failures`: failure counter grouped by low-cardinality error categories.
- `event.publication.age` or queue lag if the backend exposes publish/ready/processing timestamps.
- `executor.active`, queue size, rejected tasks, and thread utilization to catch infrastructure bottlenecks.

These names are **recommended metric designs**, not auto-generated metrics. Tags should include `module=notifications`, `event.type=OrderConfirmed`, and `outcome=success|failure`. Never put `eventId`, `orderId`, or `traceId` into low-cardinality metric labels; place them in log/trace metadata with appropriate access controls.

### Expected Trace vs. Broken Trace

When the executor is configured and the callback retains active context:

```text
trace 7f21...
  HTTP POST /orders/{id}/confirm
    orders.confirm
      publish OrderConfirmed
        notifications.handle   [async; valid trace relationship]
```

When context is lost at the thread boundary, you might see:

```text
trace 7f21...
  HTTP POST /orders/{id}/confirm
    orders.confirm

trace 3c90...   [different root]
  notifications.handle [same eventId, parent trace unlinked]
```

Span names and tree shapes here are illustrative. Post-commit parent-child structure can vary by span timing, instrumented `Observation` types, and tracing backend. The goal is verifying **causal/correlation linkage matches design**, not forcing every listener into the same trace tree regardless of lifespan.

## 9. Testing Propagation and Failure Behavior

Test both the happy path and conditions that break context propagation.

| Scenario | Test Setup | Observable Outcome |
| --- | --- | --- |
| Synchronous event | Publish with standard `@EventListener` | Listener runs within active context on same thread |
| Async with decorator | Publish in transaction, commit, then run listener on selected executor | Handler receives observation or expected trace correlation; context cleans up afterward |
| Async without decorator (lab) | Intentionally disable propagation under equivalent workload | Trace/log linkage breaks unless another runtime propagation mechanism exists |
| Transaction rollback | Publish inside transaction then roll back | `AFTER_COMMIT` listener does not process the event as on commit |
| Listener failure | Have sender throw a controlled exception | Observation/logs record error; publication state and retry reflect failure |
| Overloaded executor | Fill the executor queue in a test environment | Rejected/queue metrics react; do not misdiagnose as propagation failure |
| Thread pool reuse | Run two events with different correlations sequentially on one worker | No leaked context/event ID from the prior task |
| Post-restart replay | Persist incomplete publication, restart, and trigger resubmission per config | Event ID stays intact; new trace correlates cleanly |
| Tracing sampling | Lower sampling rate and rerun | Metrics still capture aggregate counts; missing traces may reflect sampling |

### Avoiding Misleading Tests

**1. Verify the listener is truly asynchronous.** Log thread names at publish and at handler entry in the lab; if both always share one thread, check executor and `@Async` configuration. Tests can silently run synchronously if proxies are bypassed or test config differs from production.

**2. Verify the listener truly runs after commit.** Do not just invoke `listener.on(event)` directly in a unit test, which bypasses Spring Event and transaction infrastructure completely. Use an integration test with a real database/transaction, or Spring Modulith Testing's `Scenario` in supported versions, and await the handler with a bounded timeout.

**3. Verify context in the right scope.** Inside publisher and handler, inspect `ObservationRegistry.getCurrentObservation()` or the tracer's current span. Compare trace ID relationships when a tracing bridge is present; do not compare object identity of two different `Observation`s. Before/after handling, check log correlation and verify no leaked MDC/context on worker threads.

**4. Intentionally test failures and retries.** Handlers can run repeatedly; reuse the same `eventId` across attempts, record attempt/outcome, and confirm side effects do not duplicate. Never accept a test that only asserts "no exception thrown" without verifying postconditions.

**5. Record test conditions.** Document JDK/Spring Boot/Spring Modulith/Micrometer versions, executor name, thread counts, sampling rate, Event Publication Registry implementation, and replay mechanism. These parameters determine expected behavior.

### Example Manual Probe Inside a Listener

For lab diagnostics, you can log observable context state:

```java
import io.micrometer.observation.ObservationRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

class EventContextProbe {
    private static final Logger log =
            LoggerFactory.getLogger(EventContextProbe.class);

    private final ObservationRegistry observations;

    EventContextProbe(ObservationRegistry observations) {
        this.observations = observations;
    }

    void inspect(String phase) {
        var current = observations.getCurrentObservation();
        log.info("phase={} thread={} observationPresent={}",
                phase,
                Thread.currentThread().getName(),
                current != null);
    }
}
```

`observationPresent=true` only confirms **an active observation exists**, not that it has the expected parent or trace ID. To validate propagation properly, collect exported traces from the backend and verify correlation against event IDs. Avoid logging secrets or sensitive business payloads in test logs.

## 10. Common Configuration Mistakes

### 10.1. HTTP Trace Exists, Yet Handler Starts a New Root Trace

Check in order:

1. Are a Micrometer tracing bridge/exporter and collector actually receiving traces?
2. Which executor did the task actually run on? Does that executor have `ContextPropagatingTaskDecorator`?
3. Are the right accessors registered in `ContextRegistry`? Was context still active when the task was scheduled?
4. Did any event infrastructure hop threads before reaching the instrumented executor?
5. Did the handler run right after commit, or via a **post-restart publication replay**? For replays, rely on event IDs rather than expecting an original parent span.

If only handler logs exist without a trace root, also check sampling, log patterns, and service/namespace names when querying.

### 10.2. Logs Display Stale Trace ID from a Previous Request

Common causes include manual `MDC.put()` without cleanup, `InheritableThreadLocal` inside thread pools, or misaligned wrapper scopes. Use `MDC.putCloseable()` or `try/finally`, let the decorator handle restoration, and write a test running two sequential events on the same single-thread worker.

Never use `InheritableThreadLocal` as a general solution for thread pools: pooled threads are reused, leaving values stale or leaking across unrelated tasks.

### 10.3. Listener Does Not Run Even Though `publish` Was Called

Check that the transaction committed, the event type and signature match, the listener is Spring-managed, `@EnableAsync`/proxies are active, and exceptions are not swallowed. With `@TransactionalEventListener`, publishing outside a transaction may skip execution by default. Inspect the registry and logs to distinguish **publication not registered**, **not yet dispatched**, and **dispatched but failed**.

### 10.4. Traces Are Continuous, Yet Notifications Still Duplicate

Context propagation only solves observability linkage. It **does not create idempotency**. Use `eventId` or a business key inside a proper transaction to deduplicate side effects; account for publication state, crashes between external calls and completion updates, and retry policies. An event can finish sending an email and crash before marking the publication complete.

### 10.5. Metric Counts Spike After Adding Context

Check whether `traceId`/`orderId` leaked into metric tags, whether spans were added around every tiny method, or whether full context copying happens for millions of micro-tasks. `ContextPropagatingTaskDecorator` carries overhead; instrument meaningful boundaries, use sensible sampling, and audit cardinality.

## 11. Security When Propagating Context

Never treat copying current thread state as an authorization mechanism for background work.

- **`SecurityContext`:** if a listener must act "on behalf of a user," use an explicit identity and delegation policy validated at execution time. Never blindly push raw access tokens or high-privilege principals onto queues or replays.
- **Baggage:** carry only necessary metadata under strict size limits and security policies. Baggage can traverse HTTP/message headers; exclude PII, secrets, tokens, and sensitive internal IDs.
- **MDC/logs:** always clean up in thread pools; standardize fields for investigation without logging excessive data.
- **Actuator/trace backends:** enforce access control, retention, and data scrubbing; avoid exporting raw sensitive event payloads or stack traces.
- **External tracing headers:** never implicitly trust trace context from untrusted clients; ingestion, recording, and linking policies must follow organizational observability standards.

In particular, transactions, DB connections, and JPA sessions must be managed per listener lifecycle. Passing those objects across threads causes concurrency errors and data corruption.

## 12. Hands-On Lab: Linking Traces Across Two Modules

### Assignment

A Spring Boot app has two modules: `orders` and `notifications`. `orders` publishes `OrderConfirmed` inside a transaction, while `notifications` uses `@ApplicationModuleListener` to trigger an external call. Learners must trace from HTTP request to handler, covering both rollback and retry cases.

### Steps

1. **Create modules and event:** place `OrderConfirmed(eventId, orderId, occurredAt)` in the `orders` module API. Write the listener in `notifications.internal`, importing only the public event API.
2. **Verify architecture:** run `ApplicationModules.of(ShopApplication.class).verify()` and generate the module graph to confirm boundaries; the graph reflects static dependencies, not runtime traces.
3. **Enable observability:** add Modulith, Actuator, and compatible tracing bridge/exporter starters. Confirm the collector receives HTTP traces before testing async events.
4. **Configure executor:** attach `ContextPropagatingTaskDecorator` to the actual executor used by `@ApplicationModuleListener`. Log thread names and active observation presence at publish, schedule (if instrumented), and handler points.
5. **Run happy path:** confirm `orders` commits, the listener runs in a new transaction, the same `eventId` appears in logs/traces, and trace linkage behaves as expected while context is active.
6. **Run rollback:** force an error before commit; verify the `AFTER_COMMIT` listener does not process the event as in the happy path.
7. **Run listener failure:** simulate sender failure, observe states/counters and registry-driven retries; do not swallow exceptions.
8. **Run replay:** persist an incomplete publication, then restart in an environment supporting registry resubmission. Confirm every attempt is still findable via `eventId` even though the old trace is gone from `ThreadLocal`.
9. **Verify cleanup:** send two events with different IDs onto the same worker; verify traces/logs do not mix and no context leaks after completion.

### Results Table to Complete

| Test Case | Publisher → Listener Thread | Event ID Stable? | Trace Relationship | Publication / Handler Outcome |
| --- | --- | --- | --- | --- |
| Success after commit | Not measured | Not measured | Not measured | Not measured |
| Async without propagation (lab) | Not measured | Not measured | Not measured | Not measured |
| Source transaction rollback | Not measured | Not measured | Not measured | Not measured |
| Listener error then retry | Not measured | Not measured | Not measured | Not measured |
| Replay after restart | Not measured | Not measured | Not measured | Not measured |
| Two tasks on same worker | Not measured | Not measured | Not measured | Not measured |

Do not fill in fabricated numbers; attach sanitized correlated traces/logs, commit IDs, library versions, executor/sampling configs, and Event Publication Registry records.

### Completion Criteria

Learners must be able to explain and demonstrate:

- Why `@ApplicationModuleListener` runs after commit, asynchronously, and in its own transaction.
- Which contexts Micrometer Context Propagation captures/restores across executors, when capture occurs, and how cleanup works.
- When a listener preserves trace linkage with the publisher, and when event IDs/trace links are needed because runtime context is gone.
- How to observe publications, handler successes/failures, and retries using tracing, Actuator/metrics, log correlation, and the registry.
- Why sharing a trace does **not** guarantee a shared business transaction, exactly-once processing, or duplicate-free side effects.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, transactional listeners, and Event Publication Registry.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability and event metrics.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer, tracing, and context propagation.
- [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): context transfer mechanics across thread switches.
- [Micrometer Context Propagation — Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html): `ContextRegistry`, `ThreadLocalAccessor`, and `ContextSnapshot`.

For Spring Modulith, the **module graph** reveals structure and dependencies, while **tracing, event metrics, and durable correlation** reveal which modules events actually traverse at runtime. Proper context propagation preserves links across asynchronous execution while keeping clear boundaries between an active trace's lifespan and a business event's long-term lifecycle.
