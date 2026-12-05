# Listener Bean Scope in Spring Modulith

## 1. Why must we understand listener scope?

In a Spring Modulith application, the **Orders** module may publish an `OrderConfirmed` event, while **Notifications** and **Reporting** register listeners to handle downstream work. Because Spring uses beans to manage listeners, how a bean is registered, instantiated, shared, and destroyed directly affects the reliability of cross-module communication.

The phrase **"listener bean scope"** is easily interpreted as a single concept. In practice, at least three dimensions must be separated:

1. **Bean scope:** What lifecycle does Spring use to create and reuse listener instances—`singleton`, `prototype`, `request`, `session`, or a custom scope?
2. **ApplicationContext scope:** Which Spring context does the listener live in, and which contexts can publish events it receives?
3. **Module boundary:** Which business module owns the bean/listener, which public API exposes the event contract, and what dependencies may other modules declare?

These three dimensions relate to one another yet are not synonymous. A singleton listener can receive many events; one event is dispatched to multiple singleton listeners; a listener in `notifications.internal` can still subscribe to the public contract `orders.OrderConfirmed` when the beans initialize together in the application.

In **SPRING_MODULITH_APPLICATION_EVENTS**, understanding bean scope accurately reduces coupling between modules without introducing bugs under asynchronous listeners, post-commit transactions, the Event Publication Registry, and retries.

### Lesson objectives

After this lesson, you will be able to:

- Explain why singleton is the standard choice for event listeners.
- Identify the hazards of mutable state in a singleton listener across multiple events or threads.
- Evaluate the risks of using `prototype`, `request`, or `session` scope for listeners.
- Verify that a listener is discovered via component scanning and registered in the `ApplicationContext`.
- Distinguish bean scope from application module boundaries.
- Design `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener` in line with transactions and asynchronous execution.
- Test scenarios involving missing listeners, doubly registered listeners, scope errors, and duplicate handling.

## 2. Three-layer scope model

Picture an application with these modules:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java
│   └── internal
│       └── OrderApplicationService.java
├── notifications
│   └── internal
│       ├── OrderConfirmedListener.java
│       └── NotificationService.java
└── reporting
    └── internal
        └── OrderReportingListener.java
~~~

Both listeners can receive `OrderConfirmed` when registered in the same application, even though each listener belongs to a different module.

~~~mermaid
flowchart TB
    subgraph Context["Spring ApplicationContext"]
        P["Orders publisher"] --> E(("OrderConfirmed event"))
        E --> N["Notifications listener bean"]
        E --> R["Reporting listener bean"]
    end
    N --> NS["Notifications-owned state"]
    R --> RS["Reporting-owned state"]
~~~

| Scope layer | Question to answer | Primary mechanism |
| --- | --- | --- |
| **Bean** | How long does a listener instance live, and is it shared? | `@Scope`, bean definitions, and container lifecycle |
| **Context** | Events published where are delivered to which listeners? | `ApplicationContext` and `ApplicationEventMulticaster` |
| **Module** | Which types may a listener import from other modules? | Spring Modulith module model, API packages, and `@NamedInterface` |

**Key point:** `@Scope("singleton")` does not make a listener global across multiple JVMs. Likewise, placing a listener in a Spring Modulith module does not create a separate event bus for that module when everything shares the same Spring application context.

## 3. Singleton: the default and most common scope

In Spring, a bean without an explicit scope usually defaults to **singleton** scope. The container maintains one instance **per bean definition per container**; all dependents referencing that bean definition typically share that instance.

Example:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    private final NotificationService notifications;

    OrderConfirmedListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @EventListener
    void on(OrderConfirmed event) {
        notifications.scheduleConfirmation(event.orderId());
    }
}
~~~

This listener normally has a single instance in the application. It can be invoked **many times** for many orders; invocation count does not mean instance count. `@EventListener` does not spawn a new bean per event.

### 3.1. Why does singleton fit?

An ideal listener is an orchestration adapter **holding no business state in mutable fields**:

- Dependencies like `NotificationService` and repositories are injected at creation time.
- Per-event data lives in **local variables** inside the method invocation.
- Durable processing state is stored in the receiving module's database.
- Transactions bind to each invocation rather than the bean's whole lifetime.

A single singleton listener can receive and delegate huge volumes of events without repeatedly allocating beans.

### 3.2. Singleton does not automatically mean thread-safe

Error-prone example:

~~~java
@Component
class UnsafeOrderListener {

    private UUID currentOrderId;
    private int processedCount;

    @EventListener
    void on(OrderConfirmed event) {
        currentOrderId = event.orderId();
        processedCount++;
        // Another invocation could overwrite currentOrderId right here.
        performWork(currentOrderId);
    }
}
~~~

`currentOrderId` and `processedCount` are shared across every invocation of the same instance. When the listener runs asynchronously or publishers emit from multiple threads, race conditions, lost updates, or reading the wrong order ID can occur. Even with synchronous default listeners, **multiple publisher threads can invoke one singleton listener concurrently**.

Safer approach:

~~~java
@Component
class OrderConfirmedListener {

    private final NotificationService notifications;

    OrderConfirmedListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @EventListener
    void on(OrderConfirmed event) {
        UUID orderId = event.orderId();  // Invocation-local variable.
        notifications.scheduleConfirmation(orderId);
    }
}
~~~

Do not turn `processedCount++` into an `AtomicInteger` and treat it as idempotency. Thread-safe counting inside one JVM still offers no duplicate protection across restarts or multiple instances. Event processing state must be managed per business rules in durable storage.

## 4. Prototype: new instances are not a default solution

Spring supports `prototype` scope: each request for the bean from the container can produce a new instance. You can declare:

~~~java
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
class PrototypeOrderListener {

    @EventListener
    void on(OrderConfirmed event) {
        // Illustrates scope; not a recommended pattern.
    }
}
~~~

Understand several limitations before using it:

- `@Scope("prototype")` does not define a per-event queue or dedicated worker.
- It **does not guarantee** events are handled once, in order, or in separate transactions.
- When a prototype is injected directly into a singleton, the dependency is usually resolved once when the singleton is created, so a fresh instance is not automatically created on every use.
- How a listener method is detected and when Spring resolves the bean instance during dispatch depends on the listener adapter/proxy mechanism; never design business logic assuming "each event definitely gets a fresh listener object".
- Spring does not manage full destruction callbacks for prototypes the way it does for singletons; resources opened inside an instance may require explicit cleanup.

**Practical recommendation:** keep listeners singletons and push per-invocation state into method-local variables, transactional services, or dedicated jobs/workers. Use `prototype` only with a clear technical reason and verified lifecycle behavior for your Spring version.

### A common mistake when injecting prototypes

~~~java
@Component
class HandlerCoordinator {

    private final PrototypeHandler handler;

    HandlerCoordinator(PrototypeHandler handler) {
        this.handler = handler; // Resolved once when the coordinator is created.
    }

    void process(OrderConfirmed event) {
        handler.handle(event); // Does not automatically swap handlers per event.
    }
}
~~~

If you genuinely need a new object per execution, use a factory or `ObjectProvider<PrototypeHandler>` to request a new instance explicitly. Even then, that is an object-lifecycle strategy—**not a substitute** for Spring Modulith transactions and event delivery guarantees.

## 5. Request and session scope: why are they usually unsuitable?

In web applications, Spring provides scopes like `request` or `session`. While helpful for data tied to an HTTP request or user session, they are usually **risky** for post-commit or asynchronous event listeners.

Discouraged example:

~~~java
@Component
@RequestScope
class RequestOrderListener {

    @EventListener
    void on(OrderConfirmed event) {
        // Event handling depends on an active HTTP request.
    }
}
~~~

Problems that arise:

1. Events may be published from scheduled jobs, message consumers, or batch jobs **with no HTTP request**.
2. `@ApplicationModuleListener` usually runs on an async thread after commit; the request context bound to the original web thread does not survive onto the listener thread.
3. Once the request finishes, a request-scoped bean no longer has a valid lifecycle for events retried later.
4. A scoped proxy may allow injecting the type into a singleton, yet **does not create an active request scope** when the method executes.
5. Session scope fails if business events run independently of user login sessions or inside background workers.

A classic failure is `ScopeNotActiveException` when Spring tries to resolve a request-scoped bean without active request attributes.

### Replace with event data or request-independent services

If a listener needs to identify the acting user, expose **permitted business metadata** in the contract:

~~~java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        UUID confirmedByUserId,
        Instant occurredAt
) {}
~~~

The listener then uses `confirmedByUserId` to check authorization or query an appropriate API if needed. Never put `HttpServletRequest`, `HttpSession`, mutable `SecurityContext`, or servlet objects into the payload.

Never send unnecessary sensitive information such as session tokens, access tokens, or raw request headers. Actor fields must have a clear business reason and comply with security policies.

## 6. ApplicationContext is the event dispatch scope

Spring's `ApplicationEventPublisher` emits events through the Spring application context mechanism. In a single-context application, valid listeners registered in that context receive matching events per type and condition.

Yet a system may have **multiple contexts**:

- Parent and child contexts in certain web or test configurations.
- A separate context created specifically for part of an application.
- Multiple application instances running in different JVMs.
- Contexts spun up for isolated test runs rather than the full production application.

**Events in one context do not automatically cross the network to contexts in other JVMs.** In a Spring parent-child hierarchy, events published in a child context can propagate up to the parent context; the reverse is not similarly guaranteed. This can cause a parent listener to unexpectedly receive child events when context hierarchies are used.

~~~mermaid
flowchart LR
    C["Child ApplicationContext"] -->|"May propagate up"| P["Parent ApplicationContext"]
    P -.->|"Does not auto-propagate down"| C
    A["Instance A JVM"] -.->|"No default transport"| B["Instance B JVM"]
~~~

### 6.1. Singleton beans are only singletons per context

Two different Spring contexts can instantiate two independent instances of `OrderConfirmedListener` if each context has that bean definition. Thus saying "the listener is a singleton" **does not mean** only one listener exists across the entire deployment.

If an application runs 3 instances, each instance has its own context and listener bean. With plain Spring application events, each publisher emits events **within its own instance**; listeners in other instances do not receive them automatically.

Cross-process consumers require a broker, outbox, or event externalization suited to your integration architecture.

### 6.2. Was the listener actually registered?

Spring discovers beans via component scanning, `@Bean` definitions, auto-configuration, and activation conditions. `@EventListener` is typically processed while Spring prepares the context via listener-method registration infrastructure.

Reasons a listener is never invoked:

- Class was never scanned because it lies outside the scan package.
- Missing `@Component`, `@Bean`, or other bean registration mechanism.
- Bean excluded by `@Profile` or `@ConditionalOnProperty`.
- Event was published in a different context or before the listener was ready.
- Mismatch in event type, method signature, or `condition`.
- Transactional listener waiting for `AFTER_COMMIT`, while the event was published outside a transaction or the transaction rolled back.
- Listener waiting on async execution, while tests inspect state too early.

Never conclude "the event bus is broken" when in reality **no listener bean exists** or the event has not reached its processing phase.

## 7. Spring Modulith module boundaries are not bean scopes

Spring Modulith encourages each business module to define a clear public API. A Notifications bean may be a singleton inside `notifications.internal`; that **does not mean** Orders is allowed to call that bean directly.

Example:

~~~text
com.acme.shop
├── orders
│   ├── OrderConfirmed.java          <-- public contract
│   └── internal
│       └── OrderApplicationService.java
├── notifications
│   └── internal
│       └── OrderConfirmedListener.java
└── reporting
    └── internal
        └── OrderReportingListener.java
~~~

- Orders publishes `OrderConfirmed` and has no direct dependency on Notifications internal services.
- Notifications imports `com.acme.shop.orders.OrderConfirmed` to listen to a valid event contract.
- The listener receives the event and updates state **owned by Notifications**.
- If the event contract resides in subpackage `orders.events`, expose that package via `@NamedInterface` per module structure.

Example annotation on a named public package:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

Java `public` visibility is not enough to prove a dependency complies with Spring Modulith architecture. Use module verification tests to enforce allowed dependencies.

### 7.1. Events do not need a listener bean in the publishing module

A publisher never injects listeners or instantiates consumer beans:

~~~java
events.publishEvent(new OrderConfirmed(eventId, orderId, occurredAt));
~~~

If a new module becomes interested in `OrderConfirmed`, it simply registers its own listener when included in the application. The publisher needs zero code changes to notify additional consumers.

Subscription is a relationship between **an event contract** and **a listener method**, not a direct call to a specific service object.

## 8. Complete example: from publisher to singleton listener

Suppose the event type is exposed in the Orders module:

~~~java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

The application service in Orders manages transactions and publishes the event:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        if (order.isConfirmed()) {
            return;
        }

        order.confirm(); // Checks domain rules, performs valid state transition.
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock)
        ));
    }
}
~~~

The example assumes `Order`, `OrderRepository`, and a `Clock` bean exist. Under JPA transactions, configure entities/state properly to avoid emitting events for rejected transitions; under concurrent requests, apply optimistic locking, locks, or database constraints per business rules.

Notifications registers its listener:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConfirmedListener {

    private final NotificationService notifications;

    public OrderConfirmedListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        notifications.scheduleConfirmationIfAbsent(
                event.orderId(),
                event.eventId()
        );
    }
}
~~~

Here:

- `@Component` creates the bean in the context when the class is scanned.
- Without `@Scope`, the bean defaults to singleton.
- `@ApplicationModuleListener` provides post-commit, asynchronous execution with a fresh processing transaction.
- `notifications` is a stable dependency; each concrete event is passed through the method parameter.
- `scheduleConfirmationIfAbsent` is an assumed business method that must implement idempotency and persistent constraints.

In this example, the class and method are `public` so proxy/AOP application for `@Async` and `@Transactional` is unambiguous without depending on proxy or visibility nuances of specific Spring versions. Keep the implementation inside `notifications.internal` to protect module boundaries.

**Singleton scope does not make events synchronous or asynchronous.** Annotations, executor configuration, and transaction phases determine when listeners execute.

## 9. Bean scope and execution timing are two separate concerns

Three important listener styles:

| Listening style | Typical timing | Effect on singleton listener |
| --- | --- | --- |
| `@EventListener` | With default multicaster, invoked synchronously on `publishEvent` | The same instance can be invoked concurrently by different publisher threads |
| `@TransactionalEventListener` | Defaults to transaction `AFTER_COMMIT` | Typically runs after commit; the annotation does not open a new write transaction or enable async |
| `@ApplicationModuleListener` | Post-commit, asynchronous, dedicated transaction per Spring Modulith | The same singleton bean can receive multiple invocations on executor threads |

~~~mermaid
sequenceDiagram
    autonumber
    actor Client
    participant O as Orders
    participant DB as Orders DB
    participant P as Publisher
    participant N as Singleton listener
    Client->>O: confirm(orderId)
    O->>DB: Set Order = CONFIRMED (TX)
    O->>P: publish OrderConfirmed
    O->>DB: COMMIT
    P-->>N: AFTER_COMMIT + asynchronous
    N->>N: Process event (new TX)
~~~

### 9.1. One instance, multiple invocations

Imagine two orders confirmed nearly simultaneously:

~~~text
Thread executor-1: listener.on(OrderConfirmed(A))
Thread executor-2: listener.on(OrderConfirmed(B))
                 \_______________________/
                     same singleton bean
~~~

If the listener only uses stateless dependencies and local variables, executions run concurrently without overwriting state. If it stores `currentOrderId` in a field, two calls corrupt each other's data. Even adding `synchronized` to avoid races serializes all events, causing bottlenecks and still failing to prevent duplicates across instances.

### 9.2. Request context does not follow the listener thread

An async listener must not call `RequestContextHolder.currentRequestAttributes()` directly or assume the request thread's `SecurityContextHolder` carried over to the worker thread. If context propagation is needed, configure and test an explicit propagation mechanism, while separating durable business facts from ephemeral HTTP-request data.

### 9.3. Post-commit phase and writing data

`@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` triggers after commit, yet publisher transaction resources may still linger during part of the callback lifecycle. When the listener must write independent data, use an appropriate new transaction. `@ApplicationModuleListener` supports this pattern.

Do not use synchronous `@EventListener` to send emails or call non-rollbackable APIs before publisher commit when those actions are only valid after confirmed database changes.

## 10. Registering a listener: @Component, @Bean, and conditional activation

Two common bean registration mechanisms are stereotype annotations and factory methods. Choose **only one** per logical listener.

### 10.1. Registering with @Component

~~~java
@Component
class OrderConfirmedListener {

    @EventListener
    void on(OrderConfirmed event) {
        // ...
    }
}
~~~

### 10.2. Registering with @Bean

~~~java
@Configuration
class NotificationListenerConfiguration {

    @Bean
    OrderConfirmedListener orderConfirmedListener(
            NotificationService notifications
    ) {
        return new OrderConfirmedListener(notifications);
    }
}
~~~

In the `@Bean` approach, `OrderConfirmedListener` does not need `@Component`. Accidentally declaring both can create multiple independent bean definitions/listeners and process every event multiple times, depending on bean naming and application configuration.

Having a single registered bean also does not guarantee logic executes once: multiple beans of the same type or multiple `@EventListener` methods can still match the same event.

### 10.3. Conditional bean activation

Suppose you want to enable the listener only in environments with notifications enabled:

~~~java
@Component
@ConditionalOnProperty(
        prefix = "notifications",
        name = "order-events.enabled",
        havingValue = "true",
        matchIfMissing = true
)
class OrderConfirmedListener {
    // ...
}
~~~

When the property does not match, Spring **never creates the bean**, so no corresponding subscriber exists. Never treat this as "the listener exists but is paused" in a publication registry model: publication tracking binds to listeners actually registered when an event is published.

If you later re-enable the listener, plain Spring application events **do not automatically replay all old events**. Implement an explicit backfill/replay process when that is a business requirement.

`@Profile` and other configuration conditions have the same effect: deploying a module does not guarantee its listener bean is active across all profiles.

## 11. Lazy initialization and ApplicationContext lifecycle

`@EventListener` discovery runs through the Spring container while the context builds and bean definitions are processed. This differs from manually calling a Java method on an object.

Key points to keep in mind:

- **A bean definition existing** does not mean the bean instance has already been instantiated. For lazy beans, Spring can defer instantiation.
- **Listener method registration** and **instance resolution at invocation time** are two separate stages; proxies, scopes, and AOP can make the runtime lifecycle subtle.
- Never manually construct `new OrderConfirmedListener(...)` expecting `@EventListener` to auto-register it. It must be Spring-managed and discovered by the event infrastructure.
- Dynamically registering beans after context refresh does not automatically re-scan every annotated listener method. For dynamic runtime plugins, design explicit registration or separate bootstrapping and test the behavior.
- Never treat events as an automatic historical log. A listener activated after an event was emitted does not automatically receive missed historical events.

### Application startup and shutdown

If an event is published very early during bootstrap or during shutdown, some listeners may not be registered yet or dependencies may already be closing. Durable business events should be emitted inside transactions once the application is ready, backed by an appropriate registry/outbox; for "run at startup" needs, use lifecycle hooks such as `ApplicationReadyEvent`, `ApplicationRunner`, or dedicated startup logic.

Lifecycle hooks do not replace business event contracts, and an `ApplicationReadyEvent` listener is not a consumer of `OrderConfirmed`.

## 12. Distinguishing bean scope from transaction scope

A singleton listener lives across many transactions; a transaction is not a property "permanently attached" to that bean.

Example:

~~~text
singleton listener
   |
   +-- on(event A) -> transaction A -> commit
   |
   +-- on(event B) -> transaction B -> rollback
   |
   +-- on(event C) -> transaction C -> commit
~~~

With `@ApplicationModuleListener`, each execution follows the listener's transaction policy. If events A and B run concurrently, they must manage independent state and synchronize via the database when required.

Important cases:

| Case | What happens? |
| --- | --- |
| Publisher transaction rolls back | `AFTER_COMMIT` listener does not treat it as a successful commit |
| Publisher commits, listener fails | Publisher's commit is not undone |
| Listener is retried | The same singleton bean may be invoked again; it has no durable memory of prior runs |
| Publisher has no transaction | `@TransactionalEventListener` skips the event by default unless `fallbackExecution` is enabled |
| Listener needs to save state | Use an appropriate write transaction in the receiving module; never store state in singleton fields |

Do not conflate "bean scope" with "transaction scope". A singleton bean can participate in thousands of independent transactions and receive retried events.

## 13. Event Publication Registry tracks publications, not bean instances

Spring Modulith's **Event Publication Registry** tracks event delivery to transactional listeners when an appropriate publication backend is configured. Incomplete publications can be inspected and reprocessed according to configured mechanisms.

The registry improves reliability in cases such as:

- Orders commits `OrderConfirmed` while Notifications fails.
- The process stops while a listener is executing.
- A listener needs to be retried after an outage.
- Modules need operational visibility into backlogged publications.

What is tracked is **a publication to be processed by a target listener** per registration rules, not "whether a singleton instance has seen the event". After an application restart, the old bean instance is gone, yet incomplete publications remain recoverable from storage.

### 13.1. Why is idempotency still required?

Typical scenario:

~~~mermaid
sequenceDiagram
    autonumber
    participant R as Registry
    participant N as Singleton listener
    participant DB as Notifications DB
    R->>N: OrderConfirmed(E1)
    N->>DB: Create email job and COMMIT
    Note over N,R: Application fails before publication is marked completed
    R-->>N: Retry OrderConfirmed(E1)
    N->>DB: Check E1 / business key, do not create duplicate job
~~~

If the listener kept a `Set<UUID> processedEvents` in a singleton field to remember processed IDs, that set would be **lost on restart**, unshared across instances, and non-transactional with business data. It is not a reliable deduplication mechanism.

Place unique constraints on the event ID or an appropriate business key; record processing status in the same transaction as consumer state changes. For external email or API calls, use idempotency keys or durable jobs/outboxes to minimize duplicate side effects.

### 13.2. What if the listener bean is missing?

When a listener is not registered due to missing component scanning or disabled properties, the registry does not guess "a subscriber might appear in the future" and create a publication for it. Therefore, feature flags and toggling listeners are **data distribution decisions**, not just bean-startup optimizations.

When renaming beans/listener methods or removing a listener that still has pending publications, evaluate recovery and compatibility based on how your Spring Modulith version identifies listeners. Never rename arbitrarily while assuming old publications will automatically match.

## 14. Bean scope in multi-instance deployments

Suppose a Spring Modulith application scales to three pods:

~~~text
Pod A: ApplicationContext A -> singleton OrderConfirmedListener A
Pod B: ApplicationContext B -> singleton OrderConfirmedListener B
Pod C: ApplicationContext C -> singleton OrderConfirmedListener C
~~~

There are **three singleton instances**, each belonging to its own pod's container. Spring application events in Pod A do not automatically broadcast to Pods B/C. If each pod has multiple executor threads, each singleton also faces concurrent calls within its own pod.

When a system uses a persistent publication registry accessed by multiple instances, policies for selecting, claiming, and recovering pending publications must be designed for the specific library version and storage to avoid two instances unintentionally processing the same publication. Even with coordination, listeners should remain idempotent.

To reach consumers outside the application, use **integration events** via appropriate externalization, outbox, and/or message brokers. Bean scope cannot create cross-server delivery guarantees.

## 15. Common mistakes related to listener bean scope

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Event published yet listener does not run | Bean not scanned, disabled property/profile, different context | Check bean definitions, component scan, context, and condition |
| Listener runs twice per publish | Duplicate bean definitions, two registered methods, or retry processing | Inspect bean and method counts; add idempotency |
| `ScopeNotActiveException` error | Request-scoped dependency used in async listener without HTTP request | Use a singleton listener and pass needed metadata via event |
| Wrong `orderId` under high load | Singleton listener holds mutable fields | Use local variables and durable persisted state |
| Listener does not run in integration tests | Test transaction auto-rolls back; `AFTER_COMMIT` phase | Use a real committing transaction and conditional waiting |
| Fails only in multi-instance deployment | Relying on in-memory fields/caches in a JVM singleton | Use database constraints, idempotency, and coordination |
| Newly added listener misses old events | Events were not retained as history for new listeners | Perform controlled backfill/replay |
| Listener runs before Orders data commits | Synchronous `@EventListener` inside publisher transaction | Use a transactional listener for post-commit reactions |
| Listener fails yet Orders still succeeds | Post-commit listener runs in a separate transaction | Design eventual consistency, retries, and publication monitoring |
| Using `@Scope("prototype")` still duplicates side effects | Object scope does not solve duplicate events | Deduplicate by event ID/business key in persistence |

### Diagnostic checklist

1. Confirm the exact event type and listener method signature.
2. Confirm the listener bean actually exists in the context used for publishing.
3. Confirm only the intended bean definition exists; check component scans, `@Bean`s, and auto-configuration.
4. Confirm transaction phase, rollback behavior, and executor if asynchronous.
5. Confirm scopes/proxies of dependencies injected into the listener.
6. Confirm the publication registry if recovery is needed; inspect pending/failed states.
7. Confirm processing logic is idempotent and keeps no business state in fields.

## 16. Testing bean scope and listener registration

Test **both wiring** and **transactional behavior**, because verifying a bean exists does not prove the listener receives events properly.

### 16.1. Checking module boundaries

Spring Modulith provides module analysis:

~~~java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test verifies dependency rules supported by Spring Modulith; it does not verify bean scope or correct business event processing.

### 16.2. Checking bean presence

Example in a full-context integration test:

~~~java
@SpringBootTest
class ListenerWiringTest {

    @Autowired
    ApplicationContext context;

    @Test
    void exactlyOneListenerBeanIsRegistered() {
        String[] names = context.getBeanNamesForType(
                OrderConfirmedListener.class
        );

        assertThat(names).hasSize(1);
    }
}
~~~

This snippet assumes JUnit, Spring Boot Test, and AssertJ imports; the listener class can have appropriate package visibility for the test. A bean existing **does not prove** `@EventListener` was wired; follow-up tests should publish events and observe side effects.

### 16.3. Testing post-commit execution

A suitable scenario:

1. In an Orders transaction, confirm the order and publish `OrderConfirmed`.
2. **Commit the transaction** instead of letting the test roll back by default.
3. Wait for one notification job in the DB using a bounded-timeout check.
4. Republish the same `eventId` or simulate retry and verify only one job still exists.
5. Force the listener to throw once; verify the incomplete publication in the configured registry backend.
6. Retry/republish; verify the final job and publication status are consistent.

`@ApplicationModuleTest` and `Scenario` support can be helpful when testing modules and asynchronous listeners. Choose bootstrap mode and dependencies carefully so both publisher and required listeners are present in the test application context.

### 16.4. Testing concurrency

Run two confirmation calls for two different orders, or publish multiple events concurrently, then assert final outcomes:

- Every job carries the right `orderId`.
- No data from event A leaks into event B's job.
- No duplicate side effects occur for the same event ID.
- A failure in one listener invocation does not corrupt state for other events.

Never use fixed `Thread.sleep(...)` to wait for async work. Wait on output conditions with a timeout, use isolated fixtures, and assert persisted results.

## 17. Practice exercises

### Exercise 1 — Analyzing a listener with mutable fields

Given the code:

~~~java
@Component
class AuditListener {

    private UUID lastId;

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        lastId = event.orderId();
        auditService.record(lastId);
    }
}
~~~

Explain why `lastId` is unsafe when two events are processed concurrently, and rewrite the method so it holds no per-event state in fields. If durable auditing is needed, design the transaction and unique constraint by event ID.

### Exercise 2 — Choosing bean scope

A team proposes three options for an email-sending listener:

- `@Scope("singleton")` with an injected `NotificationService`.
- `@Scope("prototype")` with a mutable field holding the in-flight request.
- `@RequestScope` to read user info from `HttpServletRequest`.

Select the best fit for a post-commit listener, explain the failures possible with the other two options, and describe how to pass user info safely via the event contract.

### Exercise 3 — Diagnosing a listener that never runs

In a test, `events.publishEvent(new OrderConfirmed(...))` returns normally yet creates no notification job. Inspect bean registration, context, transaction phase, whether the transaction commits, executor, profiles, and publication status in order.

### Exercise 4 — Two pods, one publication

The application runs two pods. After Orders commits an event, the first pod crashes after writing the notification job yet before marking the publication complete. The other pod recovers the event. Design idempotency so only one job is created without relying on a `Set<UUID>` in a singleton bean.

### Exercise 5 — Moving an event contract

Originally `OrderConfirmed` lived in `orders.internal` and Notifications imported it directly. Move the event to Orders's public API or an appropriate `@NamedInterface`, keep the listener in Notifications, and write an `ApplicationModules.verify()` test.

## 18. Pre-production checklist for listeners

- [ ] Listener class is Spring-managed and registered in the right `ApplicationContext`.
- [ ] Bean scope is chosen intentionally; singleton listeners keep no mutable per-event state.
- [ ] All request/session-scoped dependencies are evaluated against async listeners lacking an HTTP request.
- [ ] Event contract lives in the appropriate module API without leaking internal entities or repositories.
- [ ] Clear distinction between `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`.
- [ ] Listener updates state in an appropriate transaction with defined behavior when the publisher rolls back.
- [ ] Durable idempotency exists by `eventId` or business key; never rely on JVM in-memory fields.
- [ ] Verified the listener is neither doubly registered nor unintentionally excluded by profiles/properties.
- [ ] If using a registry, procedures exist to monitor and recover incomplete publications.
- [ ] Integration tests commit transactions, wait on async outcomes, and check duplicates/concurrency.
- [ ] Logs/metrics identify which listener received the event, where errors occurred, and publication status.

## 19. Key takeaways

**Listener bean scope** governs object lifecycle; **ApplicationContext** governs event dispatch reach; **module boundaries** govern contracts and valid dependencies. These three aspects must be designed together so Spring Modulith cross-module event communication stays both decoupled and reliable.

Singleton is the right default scope for most listeners as long as beans hold no mutable per-event state. Events arrive via method parameters, while stateful work is delegated to the receiving module's services and repositories. `@ApplicationModuleListener` supports asynchronous post-commit execution in a dedicated transaction; the Event Publication Registry supports tracking and recovering publications, while idempotency, retries, and operational observability ensure business outcomes are never duplicated when listeners are re-invoked.

A successfully instantiated listener is not enough to prove an event flow is correct. Verify wiring, transaction phases, module boundaries, concurrency, rollbacks, and final state through tests.
