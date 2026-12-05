# Thread Context When Processing Synchronous and Asynchronous Events in Spring Modulith

## 1. What is thread context and why does it matter?

In Spring, **thread context** is the set of information bound to the current execution thread, usually accessed via `ThreadLocal` or similar mechanisms: an active transaction, authenticated user details, trace/correlation ID, logging MDC, locale, request attributes, or current tenant.

When processing an application event **synchronously** on the same thread, a listener can usually see some of the publisher's context. When processing an event **asynchronously** on another thread, those values **do not follow automatically**. Making wrong assumptions can cause a listener to hit missing transactions, lost traces, missing principals, wrong-tenant queries, or detached JPA entities.

For example, an HTTP request confirming an order:

~~~text
HTTP thread: http-nio-8080-exec-7
  SecurityContext: user-42
  MDC: traceId=abc123
  Transaction: confirm order
      |
      +-- publishEvent(OrderConfirmed)
             |
             +-- @EventListener (synchronous, default):
             |      runs immediately on the HTTP thread
             |
             +-- @ApplicationModuleListener (asynchronous):
                    different worker thread
                    does not automatically inherit the HTTP thread's transaction/request/MDC/security
~~~

Within the scope of the `SPRING_MODULITH_APPLICATION_EVENTS` learning module, the goal is to communicate between Spring Modulith modules using application events, reduce coupling, and protect business boundaries. Understanding thread context is essential to practicing publishers, post-commit listeners, the event publication registry, retries, testing, and reliable event observability.

> **Core rule:** Thread context is a **transient execution environment**, not part of a business fact guaranteed to exist when an event is delayed, retried, or processed after an application restart.

### 1.1. Distinguishing three categories of information

| Category | Examples | Strategy during asynchronous processing |
| --- | --- | --- |
| **Event business data** | `eventId`, `orderId`, `occurredAt`, `actorId` | Store inside the event or public contract when permitted and necessary |
| **Execution observability context** | Trace/correlation ID, MDC log keys | Propagate via supported mechanisms or re-establish in the listener and clean up afterward |
| **Resource/thread-bound context** | Transaction, JPA persistence context, HTTP request | Do not copy as objects; establish new resources/transactions at the processing site |

Not all information needs to be passed along. **Minimization principle:** include in the event/context only what consumers genuinely need; avoid copying tokens, sessions, IP addresses, or entire request objects without clear justification.

## 2. Common contexts in Spring

| Context | Typical mechanism | Follows automatically to new thread? | Notes |
| --- | --- | --- | --- |
| **Transaction** | `TransactionSynchronizationManager` and transaction manager | No | Standard imperative transactions bind to a thread; a listener on another thread needs its own transaction |
| **Security** | `SecurityContextHolder` | Not by default | Can use security-aware wrappers/`TaskExecutor` when genuinely needed |
| **Logging MDC** | SLF4J `MDC` | Not guaranteed | Requires capture/restore or context propagation; always clean up on thread pools |
| **HTTP request attributes** | `RequestContextHolder` | Unreliable | The request may have ended before the async listener runs |
| **Locale** | `LocaleContextHolder` | Should not be assumed | If user language is needed for sending email, pass the appropriate locale in the event |
| **Tracing** | Micrometer Tracing / OpenTelemetry context | Depends on integration/configuration | Propagate trace context via supported mechanisms; do not fabricate trace IDs in place of spans |
| **Custom tenant context** | Application's `ThreadLocal<TenantId>` | No | Resolve tenant from a validated event and open a new scoped context with cleanup |
| **Persistence context** | JPA `EntityManager` inside transaction | No | Pass IDs/immutable snapshots; do not rely on lazy-loaded entities |

Some APIs support `InheritableThreadLocal`, yet **it should not be treated as a default solution for async executors**. Pool threads are reused; worker threads are not always created fresh when a task is submitted. Improperly inheriting or retaining context can leak data across requests.

### 2.1. Four distinct moments

When reading an event listener, ask explicitly:

1. **When publishing the event:** which thread is the publisher running on, and is a transaction active?
2. **When registering the callback:** does Spring invoke the listener immediately or wait for a transaction phase?
3. **When executing the work:** does it run on the same thread or via an executor?
4. **When completing or retrying:** which contexts still exist, and which must be reconstructed?

An event published inside an HTTP request **does not mean** the listener will execute while that HTTP request still exists.

## 3. Synchronous listeners: why does context usually remain intact?

Spring Framework's `ApplicationEventPublisher` works with `ApplicationEventMulticaster` to resolve listeners. In a typical setup, the default multicaster calls `@EventListener` **synchronously**; the listener can run on the same thread that called `publishEvent(...)`.

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderConfirmed;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderManagement(OrderRepository orders,
                    ApplicationEventPublisher events,
                    Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        var order = orders.findById(orderId).orElseThrow();
        order.requireCanConfirm();
        order.confirm();

        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), orderId, clock.instant()
        ));
    }
}
~~~

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderAuditListener {

    private final OrderAuditWriter audits;

    OrderAuditListener(OrderAuditWriter audits) {
        this.audits = audits;
    }

    @EventListener
    void on(OrderConfirmed event) {
        audits.append(event.orderId(), event.occurredAt());
    }
}
~~~

`OrderRepository`, the `Order` aggregate, and `OrderAuditWriter` are implemented by the project; the snippets illustrate the flow. If the synchronous listener genuinely executes on the publisher's transaction thread, database operations using a matching transaction manager can participate in that transaction.

### 3.1. Benefits and risks of sharing a thread

**Benefits:** the listener can see the active MDC, security context, and transaction; sequential call flows are easy to debug; exceptions can propagate back to the publisher.

**Risks:** the listener adds API latency and can roll back the entire transaction if an error goes unhandled; non-database actions (sending email, HTTP calls) cannot roll back alongside DB changes; listeners that accidentally rely on request/session context become hard to migrate to asynchronous processing.

**Important:** the presence of the transaction on the same thread is a **runtime execution characteristic**, not an event contract. If you later switch to `@Async` or change the multicaster, those assumptions may no longer hold.

### 3.2. Visible context should not necessarily be used

For instance, a synchronous listener can read `SecurityContextHolder.getContext().getAuthentication()`. Yet `OrderConfirmed` is a business fact that could be published from an HTTP request, a scheduled job, another consumer, or a backfill script. If the logic requires an HTTP principal, the same event will behave differently depending on the call path.

If who confirmed the order is business data needed for auditing, pass a **verified actor identifier** via an appropriate contract instead of relying on implicit thread state in the listener.

## 4. `@Async` creates a new thread boundary

`@Async` lets Spring execute a supported method on a separate executor, typically a pooled thread. When applied to a listener, dispatching to the executor can happen quickly while **the actual work** runs later.

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
class NotificationListener {

    private final NotificationService notifications;

    NotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @Async("domainEventExecutor")
    @EventListener
    void on(OrderConfirmed event) {
        notifications.sendOrderConfirmed(event.orderId());
    }
}
~~~

The application must enable and configure async execution (such as `@EnableAsync` and the named executor bean); `NotificationService` is defined by `notifications`. This snippet does **not** express a post-commit requirement yet: `@Async` only specifies how execution runs, not transactional after-commit semantics.

### 4.1. An illustrative execution flow

~~~mermaid
sequenceDiagram
    participant Client as HTTP client
    participant Req as HTTP request thread
    participant Exec as Async executor
    participant Worker as Worker thread

    Client->>Req: POST /orders/{id}/confirm
    Req->>Req: Begin transaction
    Req->>Req: publishEvent(OrderConfirmed)
    Req->>Exec: Submit listener task
    Exec-->>Worker: Run listener
    par Threads may run concurrently
        Worker->>Worker: Call notification provider
    and Source transaction is still ongoing
        Req->>Req: Commit or rollback
    end
    Req-->>Client: Response per business contract
~~~

**Risk:** the worker may start running **before the source transaction commits**. If the source rolls back, an email may already have been sent erroneously. Thus, for notifications only valid after commit, you usually need to combine **transactional event semantics** with async.

### 4.2. Unsafe assumptions

Never assume inside an `@Async` listener that:

- `TransactionSynchronizationManager.isActualTransactionActive()` returns true just because the publisher had `@Transactional`.
- `SecurityContextHolder.getContext().getAuthentication()` still holds the HTTP request user.
- `MDC.get("traceId")` still equals the publisher's value.
- `RequestContextHolder.currentRequestAttributes()` is still accessible.
- A JPA entity passed from the publisher remains attached to the same persistence context.

Some applications have custom context propagation that preserves **a few** values; that still does not guarantee the source transaction travels with it and should not be treated as a business specification.

### 4.3. Exceptions in async listeners

Exceptions on another thread are not automatically thrown back to the `publishEvent(...)` call on the HTTP thread. For async methods returning `void`, error handling typically ties into `AsyncUncaughtExceptionHandler` or framework management; for `Future`/`CompletionStage`, errors can surface via the result object.

To avoid losing critical work, you need appropriate **publication tracking and recovery mechanisms**, not merely error logging in the executor. Do not assume changing `@EventListener` to `@Async` automatically creates a durable queue.

## 5. `@TransactionalEventListener`: transaction phase differs from thread

Spring's `@TransactionalEventListener` handles application events by **transaction phase**:

| Phase | When it runs | Key reminder |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before source commit | Can influence the commit decision; not "guaranteed committed" |
| `AFTER_COMMIT` (default) | After successful commit | Suitable for avoiding side effects from rolled-back transactions |
| `AFTER_ROLLBACK` | After source rollback | Used for cleanup or semantically accurate failure tracking |
| `AFTER_COMPLETION` | When transaction finishes | Covers both commit and rollback |

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class AfterCommitNotificationListener {

    private final NotificationService notifications;

    AfterCommitNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        notifications.sendOrderConfirmed(event.orderId());
    }
}
~~~

**After commit does not mean async.** Without an async mechanism, transaction callbacks can run on the source transaction's thread during transaction completion. In that case, some `ThreadLocal` values may still be available during the callback; however, the source transaction resources are in their completion phase and cannot be relied upon to perform a **new commit**.

### 5.1. `AFTER_COMMIT` still needs a new transaction if writing to the database

Spring notes that old transaction resources may still remain bound to the thread when an `AFTER_COMMIT` callback runs. Repository calls from the callback **do not automatically get a newly committed transaction**.

Move data writes to a separate bean:

~~~java
package com.example.shop.reporting.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReportingProjectionWriter {
    private final SalesProjectionRepository projections;

    ReportingProjectionWriter(SalesProjectionRepository projections) {
        this.projections = projections;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void apply(UUID orderId, UUID eventId) {
        projections.applyIdempotently(eventId, orderId);
    }
}
~~~

`applyIdempotently(...)` is an application-defined method, not a built-in Spring Data method. The listener calls **another bean** so that `@Transactional` passes through the Spring proxy as usual; calling a method on the same bean via `this.method()` can bypass the transaction interceptor.

### 5.2. Fallback when there is no transaction

By default, `@TransactionalEventListener` does not handle events published outside a matching transaction unless `fallbackExecution = true` is set. Enabling fallback allows the callback to run without a transaction, but "after commit" semantics **do not exist** in that situation.

Therefore, tests and real execution paths must verify that the publisher runs in a transaction as expected. Do not enable fallback merely to "make the listener always run" without considering the business truth.

## 6. Spring Modulith's `@ApplicationModuleListener`

Spring Modulith provides `@ApplicationModuleListener`, a convenient annotation for building listeners across application modules. By design intent, it combines **post-commit transactional processing**, **asynchronous execution**, and a **separate processing transaction** for the listener.

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderReportingListener {

    private final ReportingProjectionWriter writer;

    OrderReportingListener(ReportingProjectionWriter writer) {
        this.writer = writer;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        writer.apply(event.orderId(), event.eventId());
    }
}
~~~

In this example, `orders.events.OrderConfirmed` must be a **contract exposed by the `orders` module** (public API package or named interface) so that `reporting` is allowed to reference it. The application needs the transaction manager, async executor, and registry/backend configured appropriately for your version.

### 6.1. Context diagram with Spring Modulith

~~~mermaid
sequenceDiagram
    participant API as HTTP request
    participant Orders as orders / source transaction
    participant Registry as Publication registry
    participant Worker as Async worker
    participant Reporting as reporting / new transaction

    API->>Orders: confirm(orderId)
    Orders->>Orders: Valid state transition
    Orders->>Orders: publishEvent(OrderConfirmed)
    Orders->>Registry: Record publication (when configured)
    Orders->>Orders: Commit
    Orders-->>Worker: Post-commit processing
    Note over Worker: Different thread, without source transaction
    Worker->>Reporting: Open separate processing transaction
    Reporting->>Reporting: Write projection for event
    Reporting-->>Worker: Complete / fail
    Worker->>Registry: Complete publication if processing succeeded
~~~

This is a **logical flow**, not a rigid description of every internal framework step. Completion timing, retry commands, and registry storage details depend on your backend and version.

### 6.2. Why is request context unreliable?

Suppose `OrderReportingListener` calls `CurrentUser.getId()` from `SecurityContextHolder`:

- When running on a worker thread, the value may be empty.
- When the registry resubmits a publication after a restart, **the original HTTP request is gone**.
- If the executor reuses a thread without clearing context, the value may **belong to another request**.

The event must carry the required data, or the listener must retrieve it through an API with clear ownership. **There is no reason to "reconstruct the entire original request" just because an event needs an actor ID.**

### 6.3. Context propagation does not solve reliability

Even when MDC, trace, or security context is propagated, a listener can still fail after the source transaction commits. Genuine work recovery requires:

- A durable event publication registry when that feature is used.
- A configured retry/resubmission strategy.
- An event payload that can still be deserialized after restarts/upgrades.
- Idempotency so re-execution does not cause duplicate side effects.
- Per-listener/publication observability.

Context propagation aids **observability and contextual accuracy**; it does not turn in-memory execution into a durable queue.

## 7. Transaction context is not copied across threads

This is the most dangerous misconception. With standard imperative transactions, Spring binds transactional state to a thread via mechanisms like `TransactionSynchronizationManager`. Another thread cannot safely "inherit the exact transaction" by copying a `ThreadLocal` map.

~~~mermaid
flowchart TD
    A[HTTP thread: orders transaction] --> B[Update order state]
    B --> C[Commit source transaction]
    C --> D[Async worker]
    D --> E[New reporting transaction]
    E --> F[Commit projection independently]
~~~

### 7.1. Why can't a `TaskDecorator` transfer a transaction?

A transaction holds lifecycle- and thread-bound resources such as connections, persistence contexts, synchronization state, and commit/rollback rules. Moving them onto another thread via a custom mechanism risks concurrent connection usage, non-thread-safe sessions, or inconsistent commit states.

**`TaskDecorator` is for MDC/observability, not a valid mechanism to transfer the source transaction.** The listener must create or participate in its own transaction by design.

### 7.2. Do not pass managed JPA entities

**Avoid:**

~~~java
// Anti-pattern example: event carrying a mutable entity.
public record OrderConfirmed(OrderJpaEntity order) {}
~~~

An async listener can hit:

- `LazyInitializationException` because the publisher's persistence context is closed.
- Entity state mutated after the event was published.
- Unsafe concurrent access when multiple threads touch the same mutable object.
- Consumer coupling to the `orders` module's internal JPA model.

**Prefer:**

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

If fixed point-in-time data at event occurrence is needed, consider a **selective immutable snapshot** in the payload rather than re-querying current state. If the latest data is needed, the listener can query through a module boundary API in its own transaction; the two approaches have different semantics.

### 7.3. Reactive transactions are a different case

In Reactive applications, transaction context typically lives in the **Reactor Context**, not imperative `ThreadLocal`. Modern Spring Framework versions support transactional event handling in reactive flows through corresponding mechanisms, provided the transaction context is attached to the event source as required.

Do not blindly apply "copy `ThreadLocal` to executor" patterns to a Reactor pipeline. When working with reactive event publication, use the reactive APIs and context propagation of your Spring version and test against the actual scheduler and transaction manager.

## 8. MDC and correlation IDs: observing across thread boundaries

MDC (Mapped Diagnostic Context) typically stores `traceId`, `correlationId`, `orderId`, or other log keys so log lines belonging to one request can be correlated. SLF4J MDC usually relies on thread-bound context; switching to a worker thread can make those keys disappear.

Example logs without propagation:

~~~text
10:00:00 http-nio-8080-exec-7 traceId=abc123 Confirming order 123
10:00:00 task-3                traceId=       Processing OrderConfirmed
~~~

### 8.1. Safest approach when events can be retried

Include a **stable, non-sensitive correlation identifier** in the event when needed:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    String correlationId
) {}
~~~

The listener sets MDC for the duration of processing:

~~~java
import org.slf4j.MDC;

@ApplicationModuleListener
void on(OrderConfirmed event) {
    try (MDC.MDCCloseable eventLog = MDC.putCloseable(
            "eventId", event.eventId().toString());
         MDC.MDCCloseable correlationLog = MDC.putCloseable(
            "correlationId", event.correlationId())) {

        writer.apply(event.orderId(), event.eventId());
    }
}
~~~

This example assumes `event.correlationId()` is non-null and valid; if correlation IDs may be absent, handle missing values before calling `MDC.putCloseable(...)`. The `try-with-resources` block restores/removes **both MDC keys** on exit; if multiple libraries share MDC, verify restore semantics for your implementation.

**Note:** a correlation ID inside an event is metadata for log correlation; **it does not replace proper trace/span context**. If an event is persisted and replayed hours later, reusing the old request's context as an active span may clash with tracing models; consider starting a new linked span instead.

### 8.2. `TaskDecorator` for passing MDC to direct tasks

If a task only runs through an internal executor and needs MDC preserved at **task submission time**, Spring supports `TaskDecorator`:

~~~java
import java.util.Map;
import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

public final class MdcCopyingTaskDecorator implements TaskDecorator {

    @Override
    public Runnable decorate(Runnable task) {
        Map<String, String> submitted = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (submitted == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(submitted);
                }
                task.run();
            } finally {
                // Restore the worker's context prior to task start.
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
~~~

Example executor configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class DomainEventAsyncConfig {

    @Bean("domainEventExecutor")
    ThreadPoolTaskExecutor domainEventExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("domain-event-");
        executor.setTaskDecorator(new MdcCopyingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

Only listeners using `@Async("domainEventExecutor")` explicitly request that named executor. For `@ApplicationModuleListener`, the async executor is chosen by Spring's rules and how the annotation is configured in your version; **do not assume every listener automatically uses that bean without configuring and testing it**.

### 8.3. Limitations of `TaskDecorator`

- It only propagates context **at the moment the task is submitted**.
- It does not preserve context across **restarts or registry resubmissions**.
- It does not turn context into a deserializable part of the event.
- It does not guarantee propagation of `SecurityContext`, transactions, requests, or Reactor context.
- It can conflict with framework-configured tracing propagation; coordinate strategies instead of overwriting existing decorators.
- Every task must **clean up context** so it does not leak into the next task on the thread pool.

For important events that may be replayed, essential business/correlation identifiers belong in the event contract rather than relying solely on the source request's MDC.

## 9. `SecurityContext`: user identity does not travel automatically with events

Spring Security typically uses `SecurityContextHolder` to access the authenticated user. In its default mode, the context is bound to the thread executing the request.

Suppose user `user-42` confirms an order. An async `loyalty` listener wants to audit "who triggered the action":

**Fragile design:**

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    var authentication =
        SecurityContextHolder.getContext().getAuthentication();
    String username = authentication.getName(); // May be null or wrong context.
    audits.record(event.orderId(), username);
}
~~~

### 9.1. If the actor is business data: pass an explicit identifier

At the HTTP/application service boundary, authenticate and authorize **before** creating the event. Then put the necessary, shareable identifier in the event:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    String actorId,
    Instant occurredAt
) {}
~~~

Listener:

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    audits.recordConfirmedBy(
        event.orderId(),
        event.actorId(),
        event.occurredAt()
    );
}
~~~

`actorId` must come from a verified source or a valid service principal; **never blindly trust** an arbitrary value sent by the client. If the actor is not needed for business auditing, do not add it to the event merely to mimic security context access. Consider payload privacy and retention policies.

### 9.2. When propagating `SecurityContext` is genuinely needed

Spring Security provides wrappers to run tasks under a specific security context, such as `DelegatingSecurityContextRunnable` or `DelegatingSecurityContextAsyncTaskExecutor`. These are useful for **short-lived in-process tasks** when business logic must execute under a matching security identity.

However:

- Do not manually copy `SecurityContextHolder` by storing a mutable reference across a thread pool.
- Do not bypass authorization checks at the receiving module/service boundary.
- Never persist raw access tokens, sessions, or credentials into the event registry for recovery.
- Background handlers or event replays usually fit better with **a service identity + actor data for auditing**.
- User-delegated authorization may expire after the request ends; design a clear authorization model for background jobs.

**Not every listener must run under the HTTP caller's permissions.** The `reporting` module processing a committed event may be a system operation rather than a direct user request.

## 10. Request, locale, and tenant context

### 10.1. `RequestContextHolder` is meaningful only during the request lifecycle

In an HTTP controller or synchronous service, request attributes can be accessed via `RequestContextHolder`. However, a post-commit/async listener can run **after the request has closed**. Calling `currentRequestAttributes()` can throw an exception because no request context exists on the worker thread.

Do not put `HttpServletRequest` in an event or try to retain the entire request object in a thread pool; requests and sessions have lifecycles and resource costs unsuited for deferred work.

If a listener needs specific details such as request origin, sales channel, or display language, **extract and validate them up front**, then put minimal data into the event or an explicit metadata contract.

### 10.2. Locale in post-commit tasks

An order confirmation email must use the customer's chosen language. If the listener merely reads `LocaleContextHolder.getLocale()`, it may get the worker's default locale instead of the customer's.

Better design:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    String notificationLocale,
    Instant occurredAt
) {}
~~~

For example, `notificationLocale` can be a BCP 47 tag like `vi-VN` or `en-US`. The `notifications` module should validate/fall back against supported locales. If notification language preferences can change after ordering, decide explicitly between the **snapshot at confirmation** and the **latest preference at send time**; that is a business decision.

### 10.3. Tenant context: preventing cross-tenant access bugs

In multi-tenant applications, a custom `TenantContext` often uses `ThreadLocal` to select a schema, datasource, or filter. If an async listener lacks tenant context, it can query the wrong tenant or fall back to a default tenant.

Safe workflow:

1. Determine `tenantId` at an authenticated and authorized boundary.
2. Record `tenantId` as allowed business/event metadata.
3. In the listener, validate that the event belongs to a valid tenant per policy.
4. Open a new **tenant execution scope** on the worker thread.
5. Run the data transaction for the right tenant.
6. Clean up tenant context in `finally` or an auto-closing scope.

~~~java
// Illustrative pseudocode; TenantScope is an application-defined type.
@ApplicationModuleListener
void on(OrderConfirmed event) {
    TenantId tenant = tenants.requireValid(event.tenantId());

    try (TenantScope ignored = tenantContext.open(tenant)) {
        projectionService.apply(event);
    }
}
~~~

In this example, the event must define `tenantId()` for multi-tenant requirements. `TenantScope` and `tenantContext` are **not built-in Spring Modulith APIs**. Switching tenants or selecting a datasource must occur **before opening the appropriate transaction**. Never switch the tenant of a transaction already bound to another connection.

**Warning:** if a pooled worker thread is reused without clearing tenant context, tenant B's event can be processed under tenant A. This is a severe data-isolation bug; write tests using the same executor for events from two different tenants.

## 11. Micrometer Context Propagation and tracing

In modern Spring Boot applications, Micrometer Tracing/OpenTelemetry can create traces/spans to observe the flow across HTTP requests, event publishers, and listeners. Spring/Micrometer provide **context propagation** capabilities to transfer registered contexts across async/reactive boundaries.

### 11.1. `ContextSnapshot` does not automatically know every `ThreadLocal`

Micrometer Context Propagation provides `ContextSnapshot` and `ThreadLocalAccessor` implementations registered in `ContextRegistry` to capture/restore specific contexts.

General idea:

~~~text
publisher thread:
    create/capture snapshot of contexts with registered accessors
    submit task + snapshot

worker thread:
    open scope from snapshot
    run work
    close scope / restore previous context
~~~

This **does not mean** the framework automatically transfers every custom `ThreadLocal`, the full Spring Security context, or transactions. Verify the dependencies, accessors, and configuration used by your Spring Boot/Micrometer version.

### 11.2. Cross-event tracing differs from correlation IDs

| Field | Purpose | Note |
| --- | --- | --- |
| `traceId` | Groups spans in a single trace | Use the tracing framework to create/continue spans properly |
| `spanId` | Identifies a single span | Do not blindly copy statically to every new task |
| `correlationId` | Links logs and business workflows | Can be modeled as event metadata when appropriate |
| `eventId` | Identifies one business event | Used for idempotency, debugging, and publication investigation |
| `orderId` | Identifies the aggregate | Never use in place of `eventId` when one order has multiple events |

For events **persisted durably and retried hours later**, do not expect the old HTTP request's trace span to still be active. You can start a new processing span carrying `eventId`/`correlationId` attributes or use span links via your tracing tooling. The goal is accurate flow observability, not creating an "immortal" request.

### 11.3. Do not blindly mix propagation mechanisms

If the application already uses tracing integration or a context-propagating decorator, adding a custom `MdcCopyingTaskDecorator` might overwrite another decorator or create inconsistent context. Use one unified strategy with tests verifying:

- Request traces link to the listener as expected.
- MDC carries the right event/correlation IDs.
- No wrong user/tenant data leaks into another task.
- Context is cleaned up when a task throws an exception.
- Retries after restart still have sufficient event metadata for investigation.

## 12. How do thread pools and system load affect context?

Even when context handling is right, the executor must be configured so it does not overload the system. `@Async` is not free: it shifts work onto a queue and worker threads.

### 12.1. Parameters to configure intentionally

| Setting | Impact |
| --- | --- |
| `corePoolSize` | Baseline worker count |
| `maxPoolSize` | Maximum pool concurrency given queue configuration |
| `queueCapacity` | Queued tasks; oversized queues can mask backlogs and latency |
| `threadNamePrefix` | Aids reading logs and distinguishing threads |
| Rejection policy | Controls behavior when pool and queue cannot accept tasks |
| Shutdown policy | Affects running or queued tasks during application shutdown |

In `ThreadPoolTaskExecutor`, scaling workers up to `maxPoolSize` depends on queue status. An overly large queue can prevent the pool from scaling past `corePoolSize` while task latency grows. Measure I/O and CPU workloads and tune accordingly.

### 12.2. Thread pools reuse threads

~~~text
request A (tenant=A, trace=A) -> worker-1 -> return
request B (tenant=B, trace=B) -> worker-1 -> return
~~~

If `worker-1` retains request A's `ThreadLocal` after the task ends, task B may read stale data. Therefore **cleanup in `finally` or an auto-closing scope is mandatory** for custom contexts, especially tenant, security, and MDC.

### 12.3. Virtual threads do not solve the context problem

Java virtual threads change the execution model and thread creation cost, yet they **do not automatically carry** security, request, or transaction state from the source thread to another thread. `ThreadLocal` still has its own semantics, and storing large or dangerous data in context should still be avoided.

Never treat virtual threads as a replacement for the event publication registry, new transactions, or idempotency. Listener correctness still depends on contracts, commit timing, and error handling.

## 13. Complete example: passing required data in the event

Suppose `orders` publishes an event when an order is confirmed. The `notifications` module needs:

- `orderId` to build the email body.
- `eventId` to deduplicate retries.
- `actorId` to audit who confirmed the order.
- `locale` to choose the notification language.
- `correlationId` for log lookup.

There is no need to pass the entire `SecurityContext`, `HttpServletRequest`, or a JPA entity.

### 13.1. Contract published by the owning module

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    String actorId,
    String localeTag,
    String correlationId,
    Instant occurredAt
) {}
~~~

The event sits in the `orders.events` package. If other modules need to import this subpackage, expose it via a named interface:

~~~java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

Every added field must have a business or security justification. This record illustrates concrete requirements; **it is not a mandatory template for every application**. When using a registry that persists serialized payloads, consider schema compatibility when evolving the record.

### 13.2. Publisher extracts metadata at the verified boundary

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderConfirmed;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    OrderManagement(OrderRepository orders,
                    ApplicationEventPublisher publisher,
                    Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId, ConfirmContext context) {
        var order = orders.findById(orderId).orElseThrow();
        order.requireCanConfirm(context.actorId());
        order.confirm();

        publisher.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            orderId,
            context.actorId(),
            context.localeTag(),
            context.correlationId(),
            clock.instant()
        ));
    }
}
~~~

`ConfirmContext` is an **application value object** holding metadata verified at the entry point (controller, background process, or integration adapter). Never take `actorId` from an unverified request parameter. Authorization policies must still be enforced properly; merely passing an actor ID does not grant permissions.

### 13.3. Listener uses durable context from the event

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.slf4j.MDC;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmationHandler {

    private final ConfirmationDeliveryService delivery;

    OrderConfirmationHandler(ConfirmationDeliveryService delivery) {
        this.delivery = delivery;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        try (var eventLog = MDC.putCloseable(
                "eventId", event.eventId().toString());
             var correlationLog = MDC.putCloseable(
                "correlationId", event.correlationId())) {

            delivery.sendOnce(
                event.eventId(),
                event.orderId(),
                event.actorId(),
                event.localeTag()
            );
        }
    }
}
~~~

`ConfirmationDeliveryService.sendOnce(...)` is defined by `notifications` and should enforce idempotency on module-owned data or coordinate with a provider supporting idempotency keys. This assumes IDs and correlation strings are valid; in practice, validate required inputs.

The listener **never queries the HTTP context**. Thus it still has all needed information when:

- Running on another worker thread.
- Processed seconds after the source transaction.
- Retried after the executor restarts.
- Triggered from a scheduled job instead of an HTTP request.

### 13.4. When to read current state vs. snapshot?

If a notification must show the **customer's latest display name**, query it via an appropriate query API at send time. If it must reflect the **exact data at confirmation time**, snapshot immutable values. There is no universal answer: state the business contract explicitly and choose consistently.

## 14. Errors, retries, and context after application restart

In Spring Modulith, the event publication registry helps track publications for supported transactional listeners when a storage backend is configured. A listener can be invoked again after a previous attempt fails.

### 14.1. Why is `TaskDecorator` insufficient for replay?

Suppose request `traceId=abc123` emits `OrderConfirmed` and the application server crashes. After restart, the registry resubmits the publication:

~~~text
Original HTTP thread: gone
Old SecurityContext: gone
Old MDC: gone
Old RequestContext: gone
Source transaction: committed in the past
Persisted event payload: still present if registry/backend wrote properly
~~~

`TaskDecorator` can only capture context from the thread **currently submitting new work**; it cannot magically restore HTTP context from hours earlier. Therefore, `eventId`, `tenantId`, `actorId`, `localeTag`, or `correlationId`—if genuinely needed—must live in the persisted event/metadata.

### 14.2. Processing order and completion timing

The order in which events are published **does not always match** the completion order of async listeners. A slow listener can finish after a later-dispatched listener, and an older event can be resubmitted after a newer event.

If a consumer needs per-aggregate ordering:

- Consider an `aggregateVersion` or stable sequence number.
- Choose a state machine, optimistic locking, or event buffering strategy.
- Do not rely on timestamps or thread IDs for absolute business ordering.
- When using a broker, understand ordering guarantees per partition/key and retry limits.

### 14.3. Completion is not the same as exactly-once

A listener can write to the database successfully and crash before the publication is marked completed. On retry, the event is processed again. Apply **idempotency**:

~~~sql
CREATE TABLE processed_order_events (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

~~~text
handle(event):
    BEGIN local transaction
       INSERT eventId into processed_order_events (unique)
       if duplicate: do not perform side effect again
       if new: update data owned by receiving module
    COMMIT
    listener returns success
~~~

Recording the marker and updating data must coordinate transactions and unique constraints to guard against concurrency. For external email or HTTP providers, use dedicated idempotency/reconciliation strategies; a local database cannot automatically guarantee atomicity across external side effects.

### 14.4. Do not swallow exceptions in critical listeners

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        delivery.sendOnce(
            event.eventId(), event.orderId(),
            event.actorId(), event.localeTag()
        );
    } catch (RuntimeException error) {
        log.error("Notification failed, eventId={}",
                event.eventId(), error);
        throw error; // Do not falsely report completion for retryable work.
    }
}
~~~

If you catch an exception and return normally, publication tracking can **mark the work completed even though it failed**. Only swallow errors when the listener's contract explicitly permits skipping and the decision is recorded properly.

## 15. Testing thread context and transaction boundaries

Unit-testing a listener method alone is not enough to prove whether context is lost when Spring dispatches to an executor or whether the callback waits for commit. Combine **logic tests, Spring integration tests, and fault injection**.

### 15.1. Test matrix

| Test case | Expected behavior to verify |
| --- | --- |
| Synchronous `@EventListener` | Same thread as publisher under standard synchronous multicaster |
| `@Async` listener | Actual work can run on a different thread; does not rely on source transaction |
| `AFTER_COMMIT` listener | Runs only after successful commit; does not run on rollback |
| `@ApplicationModuleListener` | Post-commit work has its own appropriate transaction |
| MDC with decorator | Correct correlation keys on worker, cleared after task completes |
| Two requests sharing a worker | Task B sees neither MDC nor tenant data from Task A |
| Unpropagated security context | Handler does not crash with null principal; uses event actor if needed |
| Tenants A and B | Each event selects the right tenant without cross-tenant access |
| Request finishes before listener | Does not access old request's `RequestContextHolder` |
| Publication replayed after restart | Necessary metadata still comes from event/registry |
| Listener retries same `eventId` | Does not double-send, double-deduct, or double-credit points |
| Worker exception | Context cleaned up in `finally`; error is recorded |

### 15.2. Qualitative thread-hop test

In a Spring integration test, use a test listener that records `Thread.currentThread().getName()` and a completion signal into a thread-safe test collaborator. Call the publisher service and await the result using `CountDownLatch` or a conditional waiter with a timeout. Compare thread names/IDs **under the exact executor configuration being tested**.

Do not hardcode assumptions about exact thread names. What matters is verifying that:

1. The listener actually passes through the async executor.
2. It does not depend on the publisher's transaction or request.
3. Context is propagated or reconstructed according to the contract.

A unit test invoking `listener.on(event)` directly **performs no thread hop**, so it cannot prove `@Async`, `@TransactionalEventListener`, or the registry works.

### 15.3. Testing context leakage in a thread pool

Configure a test executor with a single worker to force thread reuse:

~~~text
Task A:
    MDC tenant=A, trace=A
    finishes processing

Task B:
    MDC tenant=B, trace=B
    must NOT see tenant=A or trace=A

Task C:
    no context
    must NOT inherit context from A or B
~~~

Include a case where A throws an exception to verify `finally` still clears MDC/custom `ThreadLocal`. Also test a task with empty source context, because leakage bugs often surface when a thread runs an **empty-context** task next.

### 15.4. Transaction tests must genuinely commit

Many Spring tests annotated with `@Transactional` roll back by default at the end of the test, preventing `AFTER_COMMIT` listeners from running. To test post-commit behavior, **let the source transaction genuinely commit** or manage test transactions via the appropriate API.

When a listener is async, wait for final state with a bounded timeout instead of a fixed `Thread.sleep(...)`. Query the receiving module's database in an independent transaction to confirm data actually committed, rather than merely checking that the event was published.

### 15.5. Testing realistic failure modes

Simulate:

- The HTTP request has already finished before the handler reads locale.
- `SecurityContext` is empty or the service principal differs from the HTTP caller.
- The thread pool is busy and tasks sit in the queue after the request is released.
- The registry replays an old event after restart.
- An external provider times out and then succeeds before retry.
- A listener catches and swallows an exception, causing a false publication completion.
- A worker is interrupted or the executor shuts down mid-run.

Verify behavior by **business facts, work durability, and recovery**, not merely by checking whether a `traceId` appeared in logs.

## 16. Common misconceptions

### "`@Async` means it will run after commit"

False. `@Async` controls the **executor/thread**, not the transaction phase. An `@EventListener` marked `@Async` can start before the publisher transaction commits. For post-commit execution, use the proper transactional event mechanism.

### "`@Transactional` on the publisher carries over to the worker"

False for standard imperative transactions. Workers do not share the HTTP thread's transaction. If a listener needs to write to the database, give it its own transaction by design.

### "`@TransactionalEventListener(AFTER_COMMIT)` runs in the background automatically"

False. After-commit is a **timing condition**, not a new thread. For async execution, add the appropriate async mechanism or use `@ApplicationModuleListener` with properly configured infrastructure.

### "Just copy `SecurityContext` and `HttpServletRequest` and you're done"

False. Requests have their own lifecycle; security contexts contain sensitive details and can expire. For durable work, pass minimal business data and perform proper authorization at the processing site.

### "`TaskDecorator` transfers every `ThreadLocal` and transaction"

False. A decorator only handles the contexts it was written to capture/restore, and cannot validly copy a source transaction. Context across restarts/replays must be designed differently.

### "MDC doesn't need cleanup because the thread will exit"

False for thread pools. Workers are reused, leaking traces, tenants, or user data across tasks if not cleaned up.

### "Virtual threads preserve request context automatically"

False. Although virtual threads manage scheduling differently, one thread's context does not automatically become another thread's context. Transactions, requests, and security identities still need explicit design.

### "Seeing `traceId` in the log means the event was handled properly"

False. Tracing helps observability, yet a listener may have failed, a publication may remain incomplete, or side effects may have been duplicated. You need registry/retries, idempotency, and tests as well.

## 17. Hands-on exercise: fixing context bugs in a notification listener

**Scenario:** A Spring Modulith application has `orders` and `notifications`. Users confirm orders via HTTP. Current code:

~~~java
@Async
@EventListener
void on(OrderConfirmed event) {
    String user = SecurityContextHolder.getContext()
        .getAuthentication().getName();
    Locale locale = LocaleContextHolder.getLocale();
    String traceId = MDC.get("traceId");

    emailSender.send(event.orderId(), user, locale, traceId);
}
~~~

Observed bugs: occasional `NullPointerException` because authentication is empty; some emails use the default locale; trace IDs vanish; emails are sometimes sent even when the order confirmation transaction rolls back.

### 17.1. Fix requirements

1. Keep the order-confirmation decision authority inside `orders`.
2. Publish `OrderConfirmed` only when the business state is validly established.
3. Send the email only after the source transaction commits successfully.
4. Do not require the listener to see the HTTP `SecurityContext` or a live request.
5. Preserve `actorId`, `localeTag`, and `correlationId` across retries/restarts when genuinely needed.
6. Scope observability context to a single processing run and clean up upon completion.
7. Guard against duplicates when the listener is reprocessed.
8. Add tests for rollback, missing principal on worker, MDC leakage, and registry replay.

### 17.2. Proposed approach

~~~mermaid
flowchart TD
    HTTP[HTTP request / auth] --> Validate[Validate actor, locale, correlation]
    Validate --> Orders[orders: confirm in transaction]
    Orders --> Ev[OrderConfirmed with required metadata]
    Ev --> Commit{Source commit?}
    Commit -->|Rollback| NoEmail[Do not run post-commit task]
    Commit -->|Commit| Async[Async module listener]
    Async --> NewTx[notifications: separate transaction / scope]
    NewTx --> Send[sendOnce with idempotency key]
    Send --> Done[Completion / registry per config]
~~~

There is no need to put the full authentication object into the event. `notifications` only receives selected fields and is authorized to process them. When calling an email provider outside the database, apply provider-appropriate retries and idempotency/reconciliation.

### 17.3. Implementation steps

- **Step 1:** Add the required business metadata to the `OrderConfirmed` contract.
- **Step 2:** Extract and verify metadata at the controller/application boundary; never use untrusted request parameters to spoof the actor.
- **Step 3:** Use `@TransactionalEventListener(AFTER_COMMIT)` combined with appropriate async execution, or `@ApplicationModuleListener` if it meets your infrastructure and reliability needs.
- **Step 4:** Persist events/publications durably if notification delivery must recover after a process restart.
- **Step 5:** Inside the listener, read actor/locale/correlation from the event, apply MDC in a short-lived scope, and process notifications idempotently.
- **Step 6:** Clean up custom `ThreadLocal` state in `finally` or an auto-closing scope, even when exceptions are thrown.
- **Step 7:** Test the same executor handling events from two different tenants/users without leaking context.
- **Step 8:** Simulate transaction rollback, worker errors, service restarts, and redelivery of the same event ID.

### 17.4. Acceptance criteria

| Criterion | Required evidence |
| --- | --- |
| No email sent after rollback | Integration test for source transaction rollback |
| No dependency on HTTP context | Listener handles the event after the request has closed |
| Correct actor and locale | Verified event data is used in the listener |
| No MDC/tenant leakage | Two consecutive tasks on the same worker do not mix contexts |
| Recoverable on failure | Incomplete publications remain observable and can be resubmitted per policy |
| No unintended duplicate sends | Same `eventId` is reprocessed safely |
| Clear log traceability | Appropriate event ID/correlation ID present without exposing tokens or sensitive data |

## 18. Checklist and self-check questions

### Checklist

- [ ] Clearly identified whether each listener runs synchronously or asynchronously, and in which transaction phase.
- [ ] Did not equate `@Async` with `AFTER_COMMIT`.
- [ ] Did not copy transactions or JPA persistence contexts from publisher to worker.
- [ ] Post-commit listeners writing to the DB have their own transaction with explicit commits.
- [ ] Business data needed across retries/restarts is stored in the event or durable contract.
- [ ] No old `HttpServletRequest`/session used in background listeners.
- [ ] Security identity at the processing site is designed properly: audit actor differs from service authorization.
- [ ] Locale, tenant, and correlation are explicitly passed or reconstructed with validation.
- [ ] MDC and custom `ThreadLocal` values are cleaned up even when tasks fail.
- [ ] Do not rely on `InheritableThreadLocal` to handle thread pools.
- [ ] Do not treat context propagation as a reliable event delivery mechanism.
- [ ] Async executor has appropriate pool/queue sizes and rejection policy.
- [ ] Registry, resubmission, idempotency, and error handling are tested as needed.
- [ ] Tests actually commit source transactions and verify async listeners with bounded timeouts.
- [ ] Tested for context leakage on a reused worker thread.

### Questions

1. Why can `SecurityContextHolder` be readable in a synchronous listener yet empty in an `@Async` listener?
2. Does `@TransactionalEventListener(AFTER_COMMIT)` automatically create a new worker thread?
3. Why can `@Async` on `@EventListener` cause work to execute before the source transaction commits?
4. When an `AFTER_COMMIT` callback needs to write to the database, why must a new transaction be considered?
5. Why can `TaskDecorator` propagate MDC yet cannot transfer the source transaction?
6. When the registry replays an event after a restart, where must `actorId`, `tenantId`, or `correlationId` come from?
7. What bug occurs if custom `TenantContext` is not cleaned up on a thread pool?
8. When should you use `DelegatingSecurityContextAsyncTaskExecutor`, and when should you pass an actor ID in the event?
9. What different purposes do `traceId` and `eventId` serve?
10. Why does a unit test calling a listener method directly fail to prove `@Async` actually runs on another thread?
11. When the source transaction rolls back, which type of listener must not execute post-commit work?
12. Why can a listener that already ran still cause duplicate side effects after resubmission?

**Key takeaway:** Thread context is a convenience bound to an **execution thread**, whereas an application event represents a **business fact that can be processed at a different time and on a different thread**. For reliable module communication in Spring Modulith, protect transaction boundaries, pass necessary business metadata explicitly, scope propagation for observability properly, clean up context in executors, and test async execution, rollbacks, retries, and restarts.
