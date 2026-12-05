# Context Propagation When Processing Synchronous and Asynchronous Events in Spring Modulith

## 1. Why does context propagation matter?

In the **SPRING_MODULITH_APPLICATION_EVENTS** learning module, a module such as `orders` can use `ApplicationEventPublisher` to publish `OrderPlaced`. The `notifications` and `reporting` modules handle the event without the publisher needing to know their implementation details. This reduces coupling and protects business boundaries in Spring Modulith.

When everything runs **synchronously on the same thread**, thread-bound information is usually available to the listener: request correlation IDs in logging MDC, authentication details in `SecurityContextHolder`, request locale, or an active transaction. However, with **asynchronous listeners**, work shifts to another thread; those values do not travel with the event by default.

**Context propagation** is the deliberate transfer of necessary context across execution boundaries (threads, executors, callbacks, transactions, or processes) so that a task retains sufficient information for logging, tracing, and business logic. This **differs from passing the event payload** and does not mean copying every `ThreadLocal` from the publishing thread.

Common issues:

- The listener succeeds, yet logs lack `traceId` or `correlationId`, making it impossible to trace back to the originating request.
- `SecurityContextHolder.getContext().getAuthentication()` returns `null` on the async worker thread.
- `RequestContextHolder` holds no request because the HTTP request has already finished.
- A handler assumes the publisher's transaction is still active while it is actually running post-commit or in its own transaction.
- A retry after an application restart no longer has the original request's MDC, security context, or request context.

**Lesson goal:** distinguish which contexts should be propagated from those that cannot or should not be; practice Java, `@Async`, `@TransactionalEventListener`, `@ApplicationModuleListener`, MDC, `TaskDecorator`, and safely testing context propagation.

## 2. Classify contexts before choosing how to propagate them

There is no single "context" in Spring. Each type has its own lifetime and meaning:

| Context | Typical source | Typical listener need | Can it be copied verbatim? |
| --- | --- | --- | --- |
| **Business context** | Payload: `orderId`, `eventId`, `tenantId`, `actorId` when needed | Correct business handling, deduplication, reconciliation | Pass minimal, immutable, semantically clear data |
| **Logging MDC** | `org.slf4j.MDC`, usually `ThreadLocal`-backed | Attach `correlationId`/`eventId` to logs | Allowed keys can be copied and restored/cleaned up after task |
| **Tracing/Observation** | Micrometer Observation/Tracing or tracing SDK | Link spans, record latency and errors | Use supported context-propagation mechanisms with configured accessors |
| **Security context** | Spring Security `SecurityContextHolder` | Actor/audit or permission checks | Do not blindly copy full `Authentication`; prefer business contracts |
| **Transaction context** | Spring `TransactionSynchronizationManager` | Bind work to current transaction | **Never** copy the source transaction to another thread |
| **Request context** | `RequestContextHolder`, request attributes | HTTP headers or locale for request handling | Do not retain request objects after request completion |
| **Locale/time zone** | `LocaleContextHolder`, user preferences | Format notifications for the recipient | Pass locale/time zone values if needed; avoid relying on current thread |
| **Reactive context** | Reactor `Context` | Tracing, security, and transactions in reactive pipelines | Not `ThreadLocal`; use appropriate reactive propagation mechanisms |

Key point: **business context critical for correctness belongs in the event contract or a durable source**. Logging/tracing context purely for observability can be copied across thread hops, yet does not replace data needed for retries after a restart.

## 3. At which boundaries does context change?

A typical flow:

```mermaid
sequenceDiagram
    participant R as HTTP request thread
    participant O as orders
    participant TX as Database transaction
    participant EX as Async executor
    participant N as notifications listener
    R->>O: placeOrder (MDC/security/request)
    O->>TX: Persist order
    O->>O: publishEvent(OrderPlaced)
    O->>TX: Commit
    Note over R,EX: ThreadLocals do not transfer automatically to the executor
    O-->>EX: Schedule post-commit processing
    EX-->>N: on(OrderPlaced)
    Note over N: Context is reconstructed from event and propagation mechanisms
    N->>N: Process in separate transaction if configured
```

There are at least three distinct boundaries:

1. **Thread:** from the publishing thread to an executor thread. `ThreadLocal` values are not transferred by default.
2. **Transaction:** once the publisher commits, that transaction is finished; a post-commit listener cannot continue the original transaction as an open transaction.
3. **Time/application lifecycle:** when a publication is persisted and reprocessed after a restart, any in-memory-only context has vanished.

Do not confuse an executor's ability to copy MDC with copying a transaction, and do not mistake a `traceId` in logs for proof that an event was durably persisted.

## 4. Synchronous listeners: context is available, at the cost of coupling

In the default `ApplicationEventMulticaster` configuration, `@EventListener` normally runs **synchronously** on the thread calling `publishEvent(...)`:

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import org.slf4j.MDC;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class LocalAuditListener {

    @EventListener
    void on(OrderPlaced event) {
        String correlationId = MDC.get("correlationId");
        // Usually the value present on the publisher's thread.
        auditLog.record(event.orderId(), correlationId);
    }
}
```

`auditLog` is an illustrative dependency to declare/inject in a real program. The example only demonstrates reading MDC in a synchronous listener.

If the publisher is inside `@Transactional`, a synchronous listener can run **before commit** and observe the publisher's transaction on the same thread. In that case:

- Slow listeners increase request processing time.
- Uncaught exceptions can propagate back to the publisher and fail the transaction, depending on multicaster and error-handling configuration.
- If the listener triggers external email/HTTP calls, those side effects cannot roll back merely because the database transaction rolls back later.
- Components share thread-local context, yet that sharing is **execution-time coupling**, not a durable business contract.

**Exception:** if the application configures `ApplicationEventMulticaster` with an asynchronous `TaskExecutor`, do not assume every `@EventListener` runs on the publisher thread. For transactional event listeners, transaction-bound callback registration must respect listener/multicaster async support; never blindly push all callbacks to an executor while assuming the transaction remains active.

## 5. Which `ThreadLocal` values does `@Async` lose?

`@Async` typically schedules the method on an executor. The worker thread may be a pooled thread reused across tasks rather than the original HTTP request thread.

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.slf4j.MDC;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
class AsyncOrderAuditListener {

    @Async("eventExecutor")
    @EventListener
    public void on(OrderPlaced event) {
        String correlationId = MDC.get("correlationId");
        // May be null if the executor has no propagation policy.
        auditLog.record(event.orderId(), correlationId);
    }
}
```

This is an illustrative snippet: `@EnableAsync`, the `eventExecutor` bean, and injecting `auditLog` are required. More importantly, **`@Async` does not mean post-commit processing**. The method can run before the publisher commits, so the consumer may query an order not yet visible to its transaction or trigger side effects for a transaction that later rolls back.

When post-commit execution is needed, you can combine them:

```java
@Async("eventExecutor")
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    notificationService.sendConfirmation(event.orderId());
}
```

In this example, `@TransactionalEventListener` registers handling at the right transaction phase; `@Async` offloads **execution of the qualified callback** to the executor. It does not carry the publisher's transaction across threads, nor does it guarantee message durability if the application crashes. The event must be published inside an active transaction; without a transaction, transactional listeners do not run by default unless `fallbackExecution` is enabled.

## 6. `@ApplicationModuleListener` and context loss

Spring Modulith provides `@ApplicationModuleListener` for inter-module communication. This annotation combines **asynchronous, post-commit, and separate-transaction** listener semantics; it suits tasks such as sending notifications or building projections.

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {
    private final ConfirmationSender sender;

    OrderNotificationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendOnce(event.eventId(), event.orderId());
    }
}
```

`ConfirmationSender.sendOnce(...)` is an example API that must implement proper idempotency. Keep two boundaries separate:

- **Thread context:** the method can run on a worker thread where the original MDC, security, or request thread-locals are absent unless propagated.
- **Transaction context:** the listener executes with **its own transaction**, not the publisher's committed transaction.

The Event Publication Registry can track publications for supported transactional listeners once the required storage is configured. For retries/replays, the event must contain the data the consumer needs to reprocess; **the registry does not store all HTTP request `ThreadLocal` values or an `Authentication` object on your behalf**.

## 7. Do not pass the publisher's transaction to a new thread

Transactions use resources such as connections, persistence contexts, and synchronizations bound to an execution context. Manually copying `TransactionSynchronizationManager` or passing an `EntityManager` across threads to "preserve the transaction" is an unsafe design.

Anti-pattern example:

```java
@Async
public void handle(OrderPlaced event) {
    // Do not assume the publisher's transaction is still open here.
    entityManager.find(OrderEntity.class, event.orderId());
}
```

Let the receiving module operate through public APIs, or use its own repository in a new transaction. If the listener needs to query the database, configure the **consumer's** transaction as required:

```java
@Service
class ReportingService {
    private final OrderProjectionRepository projections;

    ReportingService(OrderProjectionRepository projections) {
        this.projections = projections;
    }

    @Transactional
    public void updateFrom(OrderPlaced event) {
        projections.upsertFromEvent(event.orderId(), event.eventId());
    }
}
```

`OrderProjectionRepository` and `upsertFromEvent` are illustrative abstractions of the receiving module that must be implemented. With `@ApplicationModuleListener`, the listener itself already carries separate transaction semantics; the `ReportingService` example illustrates the principle of **declaring transaction boundaries where work executes**, rather than copying the original transaction.

For a synchronous listener running at `AFTER_COMMIT`, the publisher's transaction resources may still be bound to the thread during the callback phase; if performing **a new write transaction**, open an appropriate new transaction (such as `REQUIRES_NEW`) instead of assuming an already-committed transaction can commit again.

## 8. Propagating MDC through an executor via `TaskDecorator`

MDC helps attach `correlationId`, `traceId`, and `eventId` to logs. With `@Async`, if you want to retain certain MDC keys at **task submission time**, you can use Spring's `TaskDecorator`.

The following example copies MDC from the submitting thread to the task and then **restores the worker's prior MDC** in `finally` to prevent leaks between tasks sharing the thread:

```java
package com.example.shop.config;

import java.util.Map;
import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

public final class MdcTaskDecorator implements TaskDecorator {

    @Override
    public Runnable decorate(Runnable task) {
        Map<String, String> captured = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                restore(captured);
                task.run();
            } finally {
                restore(previous);
            }
        };
    }

    private static void restore(Map<String, String> context) {
        if (context == null || context.isEmpty()) {
            MDC.clear();
        } else {
            MDC.setContextMap(context);
        }
    }
}
```

Register the decorator on the handler's executor:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class EventAsyncConfiguration {

    @Bean("eventExecutor")
    ThreadPoolTaskExecutor eventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("event-");
        executor.setTaskDecorator(new MdcTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

And specify the executor on the listener:

```java
@Async("eventExecutor")
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    log.info("Handling orderId={}", event.orderId());
}
```

The snippet above is a complete example of the **principle of passing MDC across an executor**, not the default configuration of every Spring Boot or Spring Modulith version. Add the relevant imports, logger, and beans when integrating into a project.

Important limitations:

1. The decorator **only copies MDC at task submission time**; if MDC was already cleared by then, it cannot recover the original request's correlation.
2. This decorator **does not** propagate transactions, Spring Security context, locale, or full trace/observation context.
3. `MDC.getCopyOfContextMap()` requires an SLF4J backend supporting MDC; test with your actual logging configuration.
4. Do not copy secrets, access tokens, or personal data into MDC and replicate them across threads.
5. If the executor saturates or rejects tasks, context propagation does not solve **whether the task actually executes**; monitor queues, exceptions, and publication recovery policies.

## 9. Micrometer Context Propagation and tracing

In Spring Framework applications with Micrometer integration, `ContextPropagatingTaskDecorator` (available since Spring Framework 6.1) can be used to transfer **contexts with registered `ThreadLocal` accessors** across executors.

```java
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

// When creating the executor:
ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
executor.setCorePoolSize(2);
executor.setMaxPoolSize(8);
executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
executor.initialize();
```

This works well for Micrometer Observation/Tracing provided **the required dependencies, `ContextRegistry`, and relevant accessors** are present at runtime. It does not automatically copy arbitrary custom `ThreadLocal` values or guarantee MDC propagation without a matching accessor mechanism.

Choosing an approach:

| Goal | Option |
| --- | --- |
| Copy only a few simple MDC keys | `MdcTaskDecorator` as shown, restoring in `finally` |
| Propagate registered tracing/observation contexts | Micrometer Context Propagation + `ContextPropagatingTaskDecorator` |
| Pass Spring Security actor info for short-lived work | Spring Security's `SecurityContext` delegation utilities when genuinely needed |
| Recover events after restart or across a broker | Durable contract data: `eventId`, `correlationId`, business IDs, and minimal metadata |

Avoid accidentally configuring multiple decorators that mutate the same context with conflicting cleanup rules. Pick one consistent strategy, verify it with tests, and recognize that an observation span on replay may need to be a **new span linked to the original event**, rather than "keeping alive" the finished request's span.

## 10. Security context: propagate when needed, do not treat it as source of truth

Spring Security normally stores `SecurityContextHolder` per thread. Hence in an async listener:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();
// May be null or fail to reflect the original request on a worker thread.
```

Spring Security provides executor wrappers such as `DelegatingSecurityContextAsyncTaskExecutor` to run tasks with a captured or configured `SecurityContext`. This is useful for **short-lived in-process tasks** that need the caller's identity.

However, for events that may be persisted for retry:

- When reprocessed hours later, the operator's login session may have expired or permissions may have changed.
- Copying raw `Authentication` objects or credentials into payloads creates security risks and couples contracts to Spring Security internals.
- Passing the original thread's `SecurityContextHolder` does not grant database transactionality or transfer the request's transaction to the listener.
- The consumer needs **its own authorization policy**: permissions at publish time, current permissions, or service-level permissions to complete the side effect?

When business rules need to know **who performed an action**, consider an `actorId` or permitted audit metadata in the event, coupled with authorization checks when the initial request is accepted. The consumer should not blindly treat `actorId` as a credential for privileged actions.

In multi-tenant systems, if `tenantId` is needed to read/write the right partition, include that value in the contract or a trusted data source, verify tenant scope in the consumer, and do not rely solely on a tenant `ThreadLocal` that can vanish across thread hops.

## 11. Request context, locale, and input data should not be retained long

An HTTP request can carry `HttpServletRequest`, `RequestAttributes`, locale, timezone, headers, or a session. These belong to the request lifecycle; a post-commit or post-restart listener **must not depend** on the request object still being alive.

**Anti-pattern:**

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    var attributes = RequestContextHolder.currentRequestAttributes();
    // May throw IllegalStateException on another thread,
    // or the original request may have already ended.
}
```

Instead, capture the necessary business values **before publishing**:

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String correlationId,
        String notificationLocale
) {}
```

`notificationLocale` can be a BCP 47 tag like `vi-VN` if notification requirements dictate preserving the language at placement time. If the system wants the **customer's current preferred language**, pass only the customer ID and read it via an appropriate public API. Explicitly choose between snapshot and current state, and avoid putting request objects or full headers into events.

Headers such as `Authorization`, cookies, or session tokens **must never be copied into events**. For data written to logs, restrict sensitive fields and define retention policies.

## 12. Durable correlation IDs beat waiting for MDC to follow automatically

A useful pattern is placing `eventId`, `orderId`, and `correlationId` directly into the event contract. The listener can rebuild MDC **on every execution**, even when retried by the publication registry or run on a different thread.

### 12.1. Defining the event

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String correlationId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

This contract stores business identity; it does not store `MDC`, `SecurityContext`, or `EntityManager` as Java objects. `correlationId` can be generated at the HTTP boundary if the request lacks a trusted identifier; normalize and bound length/content of external inputs to prevent correlation spoofing or log injection.

### 12.2. Publisher extracts correlation at the boundary and puts it in the event

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderPlacementService {
    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    OrderPlacementService(
            OrderRepository repository,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.repository = repository;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command, String correlationId) {
        var created = repository.create(command);

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                created.id(),
                correlationId,
                Instant.now(clock)
        ));
        return created.id();
    }
}
```

`OrderRepository` and `PlaceOrderCommand` are illustrative abstractions, and `Clock` requires an appropriate bean. Crucially, `correlationId` is resolved before publishing; the event itself carries the ID across thread hops or registry replays. Retrying **the same event** must preserve `eventId` and `correlationId`, never generating a new event ID on each delivery attempt.

### 12.3. Listener rebuilds MDC and always cleans up

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import java.util.Map;
import org.slf4j.MDC;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ConfirmationListener {
    private final ConfirmationSender sender;

    ConfirmationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        Map<String, String> originalMdc = MDC.getCopyOfContextMap();
        try {
            MDC.put("correlationId", event.correlationId());
            MDC.put("eventId", event.eventId().toString());
            MDC.put("orderId", event.orderId().toString());
            sender.sendOnce(event.eventId(), event.orderId());
        } finally {
            if (originalMdc == null || originalMdc.isEmpty()) {
                MDC.clear();
            } else {
                MDC.setContextMap(originalMdc);
            }
        }
    }
}
```

`ConfirmationSender.sendOnce(...)` is an illustrative API and must perform real idempotency/reconciliation for emails. Setting MDC serves **logging**; it does not configure a trace span or business transaction. For tracing, start a span/observation using your instrumentation tool and link it with `correlationId` or `eventId` per system policy.

**Advantage of this approach:** even if `ThreadLocal` values could not be propagated at enqueue time, the listener still has the essential correlation keys. It is also much more reliable for retries because business metadata outlives an HTTP request.

## 13. Retries, replays, and restarts: the original context is gone

When using the Event Publication Registry with suitable persistence, an incomplete publication can be inspected and resubmitted according to the configured mechanism. When the listener runs again:

```text
Request at 09:00
  MDC: correlationId=c-123, user session, trace span, locale
  publish OrderPlaced(eventId=e-456, correlationId=c-123)
  commit
  → Listener fails / app restarts

Recovery at 10:00
  New thread, original request/session/transaction are gone
  read OrderPlaced(eventId=e-456, correlationId=c-123)
  → reconstruct log context from payload
  → open new consumer transaction
  → process idempotently
```

Do not try to store the entire `SecurityContext`, MDC, request attributes, or transaction synchronizations in the publication to "keep" context. Those objects are short-lived and may contain secrets; serializing them may not even be possible.

Instead:

- **Business context:** persist business IDs, `eventId`, actor/tenant when truly needed, appropriate snapshots, and versions for correctness.
- **Correlation:** persist stable identifiers to connect separate processing attempts.
- **Tracing:** a retry is a new operation; create a new observation/span linked to the original event.
- **Security:** consumers authenticate/authorize via service identity and contracts, not expired sessions.
- **Transaction:** each retry is a fresh execution with its own transaction.
- **Idempotency:** verify clearly whether the event was already applied before mutating databases or external services.

The registry serves only supported publication and listener types under the actual configuration. Never assume every `@EventListener` is persisted, self-recovering, or delivered exactly once.

## 14. Common mistakes when propagating context

### Mistake 1: Using `InheritableThreadLocal` to fix lost context in a thread pool

`InheritableThreadLocal` only inherits context when creating **new child threads** per Java's mechanism; in thread pools, threads may be created before the current request and reused across many requests. This can retain **stale or wrong-user context**, endangering security and tenant isolation.

### Mistake 2: Copying everything to the worker

Copying transaction resources, request objects, principals with credentials, the entire MDC, or servlet headers increases leak risks and coupling. Propagate only necessary context via supported mechanisms, preferring immutable data in the event.

### Mistake 3: Forgetting to clean up MDC

Executors reuse threads; if a handler calls `MDC.put(...)` without clearing or restoring it, subsequent event logs can carry the previous `orderId` or `tenantId`. Use `try/finally` and test consecutive tasks on **the same worker thread**.

### Mistake 4: Confusing `@Async` with `AFTER_COMMIT`

Moving a task to an executor does not ensure the original transaction has committed. Consumers may see missing data or cause non-rollbackable side effects. Choose `@TransactionalEventListener` or `@ApplicationModuleListener` matching your requirements.

### Mistake 5: Believing MDC propagation makes events recoverable

MDC exists only in memory; if the process crashes, a task decorator cannot preserve publications. Critical work requires an appropriate Event Publication Registry/outbox along with retry and idempotency strategies.

### Mistake 6: Carrying raw user permissions into delayed processing

Authentication can expire or permissions can change before an event is retried. Consumers need explicit authorization rules and actor auditing via permitted data, never blindly relying on old sessions.

### Mistake 7: Confusing correlation with ordering guarantees

`correlationId` groups operations in a flow, yet does not guarantee event order. If projections can receive events out of order, rely on trustworthy versions/sequences or re-read current state.

## 15. Testing context propagation and reliability

Tests should cover **two distinct aspects**: context is provided accurately across thread hops, and business events still process correctly when the original context no longer exists.

| Scenario | What to prove |
| --- | --- |
| Default synchronous `@EventListener` | Under standard sync multicaster, publisher-thread MDC is present; transaction coupling understood |
| `@Async` without decorator | Do not assume MDC, request, or security context appears automatically |
| `@Async` with MDC decorator | Expected keys captured at submission and restored after task completion |
| Two consecutive tasks on same worker | Second task does not inherit `eventId`/tenant from first task |
| `@TransactionalEventListener(AFTER_COMMIT)` | Publisher rollback does not trigger side effects |
| `@ApplicationModuleListener` | Listener runs in its own configured transaction; does not use publisher transaction |
| Event published outside transaction | Transactional listener behaves per chosen contract rather than disappearing silently |
| Request finishes before processing | Listener still retrieves business/correlation IDs from event |
| Retry after restart | Works without old HTTP request or `SecurityContextHolder`; event has enough data |
| Duplicate delivery | Same `eventId` causes no duplicate side effects |
| Tracing context | Span/observation works via accessor mechanism without assuming MDC alone suffices |
| Tenant/actor context | No tenant/user mix-up across thread hops or replays |

Example unit test for an MDC decorator, with an MDC-supporting logging backend:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import com.example.shop.config.MdcTaskDecorator;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;

class MdcTaskDecoratorTest {

    @Test
    void transfersAndCleansCorrelationId() throws Exception {
        MdcTaskDecorator decorator = new MdcTaskDecorator();
        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            MDC.put("correlationId", "request-123");

            Runnable decorated = decorator.decorate(() ->
                    assertEquals("request-123", MDC.get("correlationId")));
            Future<?> first = pool.submit(decorated);
            first.get();

            // Verify the next task on the same worker suffers no MDC leakage.
            Future<String> second = pool.submit(() ->
                    MDC.get("correlationId"));
            assertNull(second.get());
        } finally {
            MDC.clear();
            pool.shutdownNow();
        }
    }
}
```

This test assumes a freshly created executor whose worker has no prior MDC before the first task. In real projects, also test workers with pre-existing MDC, exceptions inside tasks, and your application's actual tracing/security configuration.

**Integration tests** with Spring must verify that `@Async` genuinely executes via the decorated executor; tests invoking the listener method directly bypass the proxy/dispatcher and miss propagation bugs. Restart/registry tests need a real or production-like publication storage backend—do not treat an MDC unit test as proof of recoverability.

## 16. Workflow for choosing a context propagation strategy

A practical checklist when adding an asynchronous handler:

1. **List the contexts** the handler reads (`MDC`, trace, security, tenant, locale, request, transaction).
2. **Classify purpose**: which data determines business outcomes, and which is solely for logging/observability?
3. **Put essential business context in the contract** or a durable data source, using minimal IDs and snapshots.
4. **Pick the right listener**: synchronous when genuinely needing the same call/transaction, post-commit when side effects must not precede commit, and asynchronous when deferred completion is acceptable.
5. **Configure the executor** and appropriate decorator/propagator for MDC, tracing, or security; verify accessors and cleanup.
6. **Do not drag transactions or requests across threads**. Define transactions and access control on the consumer side.
7. **Design for reprocessing**: stable event IDs, idempotency, Event Publication Registry/outbox as needed, and rebuilding log context after restarts.
8. **Test failure paths**: rollbacks, executor rejections, cross-task context leaks, replays, wrong tenants, and consumers running without the original request.
9. **Observe**: link logs via `eventId`/`correlationId`, and measure latency and incomplete publications without logging sensitive data.

**Key takeaway:** Context propagation does not mean "copy the publisher's entire environment to the listener." In Spring Modulith, synchronous listeners can share thread-local context; asynchronous listeners introduce a **thread boundary**, while post-commit listeners introduce a **transaction boundary** (not necessarily a new thread if running synchronously). Use `TaskDecorator` or Micrometer for short-lived contexts like MDC/tracing when appropriate; keep **immutable, durable business context in the event contract** for retries, recovery, and reconciliation. Business correctness still requires clear module boundaries, proper transactions, the Event Publication Registry, idempotency, and thorough testing.
