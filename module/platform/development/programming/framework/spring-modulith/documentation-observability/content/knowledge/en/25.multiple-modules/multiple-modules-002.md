# Distinguishing Bean Calls from Event Listening Across Multiple Application Modules

> **Topic:** Multiple Modules in `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`. Spring Modulith helps organize application modules within a single Spring Boot application, generate documentation about module boundaries, and observe runtime interactions via the module graph, Spring Boot Actuator, event metrics, tracing, and context propagation. This article distinguishes **direct Spring bean calls** from **listening to application events**, covering contract design, transactions, reliability, and testing.

When splitting a sales system into `order`, `inventory`, `notification`, and `reporting` modules, a common architectural question arises: after an order is completed, should the `order` module call `NotificationService` directly, or publish `OrderCompleted` so that `notification` reacts on its own? Both approaches can run inside a single Spring Boot process, yet they differ in **who knows whom**, **when code runs**, **who decides the outcome**, **transaction boundaries**, **error handling**, and **what appears in the architecture diagram**.

## 1. Where Do the Two Mechanisms Fundamentally Differ?

- **Bean call:** a Spring bean holds a reference to another module's interface/bean and calls a method as a request: "perform this work and tell me the result." It typically executes immediately on the current call stack; the caller knows the service provider explicitly.
- **Event publishing and listening:** a module announces a **business domain event that has occurred**, such as `OrderCompleted`, via `ApplicationEventPublisher`. Interested modules register their own listeners. The publisher does not need to know the number or identity of the listeners.
- **Events are not asynchronous by default:** Spring `@EventListener` executes synchronously by default; Spring `@TransactionalEventListener` follows transaction phases; Spring Modulith `@ApplicationModuleListener` is a convenience annotation combining post-commit execution, asynchronous execution, and a dedicated transaction. Never equate "using events" with "running in the background."
- **Not network communication:** both bean calls and Spring application events can operate **within the same JVM**. Sending events to another application or broker requires a dedicated externalization or messaging mechanism.

| Criterion | Direct bean call | Event with synchronous listener | Post-commit, asynchronous event |
|---|---|---|---|
| Semantics | Request to perform a task | Notification, but the listener runs immediately | Notification for follow-up work |
| Coupling | Caller depends on callee's interface/bean | Publisher depends on the event type, not the listener bean | Same as synchronous event |
| Return value | Can return a value or throw an exception directly | `publishEvent` does not return listener business results | No immediate processing result for the publisher |
| Timing | Immediately upon method invocation | Usually right when the event is published | After the source transaction commits; runs on another thread when async is enabled |
| Transaction | Can share the same transaction if configured accordingly | Can run within the same source transaction | Listener gets a new transaction when using `@ApplicationModuleListener` |
| When callee/listener fails | Caller knows immediately and can roll back | A synchronous exception can break the publishing flow and trigger rollback | Source already committed; requires retries, monitoring, idempotency |
| Number of receivers | Each target is called explicitly | Multiple listeners can subscribe | Multiple listeners can subscribe and run independently |
| Execution order | Follows the caller's statement order | Depends on registration/ordering; do not rely on default order | Completion order is not guaranteed |
| When appropriate | Mandatory precondition for returning an immediate result | Internal flow needing synchronous coordination with clear error semantics | Side effects, projections, notifications, post-processing integrations |

**Decision question:** "To answer this request successfully right now, does the current module *need* the result from the other module?" If yes, calling a **public API bean** is usually clearer and safer. If the core business action has already finished and multiple modules simply need to **know about it to react**, an event is a strong candidate.

## 2. Application Module Boundaries Still Apply in Both Approaches

Spring Modulith infers application modules from package structure (by default, direct subpackages beneath the package containing `@SpringBootApplication`). For example:

```text
com.acme.shop
├── ShopApplication.java
├── order                       # public API of order
│   ├── OrderManagement.java
│   ├── OrderCompleted.java     # Published event contract
│   └── internal
│       └── JpaOrderRepository.java
├── inventory                   # public API of inventory
│   ├── InventoryReservations.java
│   └── internal
│       └── InventoryReservationService.java
├── notification
│   ├── OrderNotificationListener.java
│   └── internal
│       └── NotificationDelivery.java
└── reporting
    └── OrderProjectionListener.java
```

In the default module model, public types in a module's **root package** are considered the API exposed to other modules. Types inside `.internal` or ordinary subpackages are internal, even if declared Java `public`. You can use `@NamedInterface` to explicitly expose API groups in subpackages; this should be documented and verified with Spring Modulith tooling rather than treating every `@Component` bean as fair game across modules.

Two relationships as seen from the **module graph**:

```mermaid
flowchart LR
    O1[order] -->|call bean API| I1[inventory]
    O2[order] -->|publish OrderCompleted| B[Spring ApplicationEventPublisher]
    B -->|dispatch| N[notification listener]
    B -->|dispatch| R[reporting listener]
```

Runtime publish and dispatch arrows show the **execution direction**. In the **source-code dependency** diagram, `notification` needs to know the type `order.OrderCompleted`, so there is an **event-listener dependency from notification to order**; conversely, `order` does not need to import `NotificationService`. Events reduce coupling between publisher and consumer, **they do not eliminate all compile-time dependencies**. To avoid importing an event type from another module, you need a dedicated shared contract or named interface design.

## 3. Bean Call Case: Needing an Immediate Result to Decide

Suppose `order` can only be confirmed if `inventory` succeeds in reserving stock. `inventory` exposes an interface in its API package:

```java
// com/acme/shop/inventory/InventoryReservations.java
package com.acme.shop.inventory;

import java.util.UUID;

public interface InventoryReservations {
    boolean reserveFor(UUID orderId);
}
```

The `inventory` module can implement this interface with a bean in an internal package; `order` only imports the public interface:

```java
// com/acme/shop/order/OrderManagement.java
package com.acme.shop.order;

import com.acme.shop.inventory.InventoryReservations;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderManagement {
    private final InventoryReservations inventory;
    private final OrderRepository orders;

    public OrderManagement(InventoryReservations inventory, OrderRepository orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    @Transactional
    public void confirm(UUID orderId) {
        if (!inventory.reserveFor(orderId)) {
            throw new IllegalStateException("Insufficient inventory");
        }
        orders.markConfirmed(orderId);
    }
}
```

In this example, `OrderRepository` is a data access port belonging to the `order` module (to be implemented in the project); `InventoryReservations` is a bean/API provided by the `inventory` module. The `confirm` method can fail immediately if stock cannot be reserved. If both operations use the same transaction manager and compatible propagation (such as `REQUIRED`), the bean call through a Spring proxy can participate in a single database transaction. **Do not infer from `@Transactional` that all side effects or independent databases can roll back atomically.** HTTP calls, sending emails, or writing to another DB require their own consistency models.

**Strengths:** explicit contract (parameters, return type, exceptions), easy to debug, well-suited for enforcing invariants and tracing within a single flow. **Trade-off:** `order` knows `InventoryReservations` and will depend on the `inventory` module when building contexts/tests; chaining many bean calls increases response latency and coupling.

## 4. Event Listening Case: Reacting to a Business Event

Suppose an order has been confirmed, and the `notification` and `reporting` modules need to send a confirmation and update statistics. This work does not decide whether the order is accepted.

Define the event in the API of the module that **owns the event**:

```java
// com/acme/shop/order/OrderCompleted.java
package com.acme.shop.order;

import java.time.Instant;
import java.util.UUID;

public record OrderCompleted(UUID orderId, Instant occurredAt) { }
```

The `order` module only depends on Spring's `ApplicationEventPublisher`:

```java
// com/acme/shop/order/OrderCompletionService.java
package com.acme.shop.order;

import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCompletionService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderCompletionService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId) {
        orders.markCompleted(orderId);
        events.publishEvent(new OrderCompleted(orderId, Instant.now()));
    }
}
```

Here `Instant.now()` is used simply for illustration; systems needing deterministic time can inject a `Clock` for testing. `OrderRepository` is an existing business dependency in the module; the code focuses on cross-module interaction.

The `notification` module registers a listener without needing to be called directly by `order`:

```java
// com/acme/shop/notification/OrderNotificationListener.java
package com.acme.shop.notification;

import com.acme.shop.order.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {
    private final NotificationDelivery notifications;

    OrderNotificationListener(NotificationDelivery notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        notifications.enqueueOnce(event.orderId());
    }
}
```

`NotificationDelivery` here is an internal service with an **idempotent** `enqueueOnce` operation (creating only one send request per `orderId`, deduplicated by a data constraint). Forwarding the request to an email system can be handled separately with retries. This is an example design; `@ApplicationModuleListener` by itself does not make an external email send outside the DB exactly-once.

Adding a `reporting` listener that also handles `OrderCompleted` does not force modifying `OrderCompletionService`. This is a major advantage when multiple modules need to independently extend reactions to the same event.

## 5. Three Listener Types and Their Effect on Transactions

The easiest mistake when learning cross-module events is confusing **registering a listener** with **choosing a transaction boundary**.

### 5.1. `@EventListener`: Synchronous by Default, Runs at Publish Time

```java
@EventListener
public void on(OrderCompleted event) {
    auditService.record(event.orderId());
}
```

With Spring's default `ApplicationEventMulticaster`, the listener is invoked immediately on the publishing thread. If the publisher is inside a transaction, a synchronous listener usually runs inside that transaction. A `RuntimeException` can propagate back to the publisher and trigger rollback depending on transaction configuration. This is **synchronous coordination via events**, not a failure boundary like an asynchronous queue. A different multicaster can be configured, so always verify the actual setup.

### 5.2. `@TransactionalEventListener`: Executing by Transaction Phase

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderCompleted event) {
    // Runs after the source transaction has committed.
}
```

The default phase is `AFTER_COMMIT`; other options are `BEFORE_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`. If there is no active transaction, the listener normally **is not invoked**, unless `fallbackExecution = true` is set. `AFTER_COMMIT` **does not mean asynchronous**: the listener can still run on the same thread after commit if `@Async` is not enabled. An error at this point cannot roll back the already-committed transaction.

One technical note: when performing DB writes inside an `AFTER_COMMIT` listener, open a new transaction if needed; old transactional resources may still be bound to the thread, and changes made after commit are not guaranteed to commit again.

### 5.3. `@ApplicationModuleListener`: Spring Modulith's Convenience Configuration

```java
@ApplicationModuleListener
public void on(OrderCompleted event) {
    // Semantically equivalent to an async transactional event listener,
    // working in its own transaction.
}
```

This annotation combines **`@Async`**, **`@TransactionalEventListener`**, and **`@Transactional(propagation = REQUIRES_NEW)`**. The intent: the source business operation commits successfully, then another module can run asynchronously in its own transaction. Verify the async executor/`@EnableAsync` and transaction configuration to ensure it behaves as expected. Listeners can run late, repeat on retries, and finish out of publishing order; business logic must tolerate these conditions.

### 5.4. Timeline Comparison

```mermaid
sequenceDiagram
    participant C as HTTP/API caller
    participant O as order service
    participant E as Event Publisher
    participant L as listener
    C->>O: complete(orderId)
    Note over O: BEGIN transaction
    O->>E: publishEvent(OrderCompleted)
    alt synchronous @EventListener
        E->>L: on(event) immediately
        L-->>E: completed / exception
    else @TransactionalEventListener AFTER_COMMIT
        E-->>O: register callback
        Note over O: source COMMIT
        E->>L: on(event) after commit
    else @ApplicationModuleListener
        E-->>O: register callback
        Note over O: source COMMIT
        E-)L: dispatch async
        Note over L: new REQUIRES_NEW transaction
    end
    O-->>C: Main operation result
```

The diagram illustrates three **mutually exclusive alternatives**, not a single listener running all three branches simultaneously. In the `@EventListener` case, an exception can cause the original call to fail; in the two post-commit cases, the caller cannot rely on the listener to decide the outcome of the just-completed request.

| Scenario | Bean call inside transaction | Default `@EventListener` | `@TransactionalEventListener(AFTER_COMMIT)` | `@ApplicationModuleListener` |
|---|---|---|---|---|
| Source transaction rolls back before commit | Bean was called; DB effects in the same transaction roll back | Listener may have run; DB effects in the same transaction roll back | Does not receive event in AFTER_COMMIT phase | Does not run in AFTER_COMMIT phase |
| Listener fails | Caller sees the error directly | Can affect the source transaction | Source already committed | Source already committed; post-processing recovery needed |
| Immediate result needed | Yes | No return value contract to publisher | No | No |
| Thread and tracing | Usually same thread | Usually same thread | Can be same thread | Asynchronous; context propagation must be handled |

## 6. Reliability: In-Process Events Are Not a Durable Queue

For events handled **after commit**, a failure window exists: the `order` database has committed, but the process crashes or the listener fails before finishing secondary work. Simply adding `@Async` does not close this window.

Spring Modulith provides the **Event Publication Registry** to record each publication for transactional listeners in a matching store **within the original business transaction**. When processing succeeds, the corresponding publication is marked completed; on failure, the record remains for recovery. By default, the registry tracks listeners annotated with `@TransactionalEventListener` (including meta-annotations like `@ApplicationModuleListener`), rather than automatically guaranteeing persistence for every plain `@EventListener`.

```mermaid
flowchart TD
    A[order: save state] --> B[Publish OrderCompleted]
    B --> C[Registry records publication for each transactional listener]
    C --> D{Source transaction commits?}
    D -->|No| E[Rollback state and registry]
    D -->|Yes| F[Dispatch after commit]
    F --> G{Listener succeeds?}
    G -->|Yes| H[Mark completed]
    G -->|No / crash| I[Publication incomplete or failed]
    I --> J[Resubmission policy and idempotency]
```

Persistence starters are chosen **according to the storage infrastructure**, for example:

```xml
<!-- Example application using JDBC to store the Event Publication Registry -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jdbc</artifactId>
</dependency>
```

Other options include `spring-modulith-starter-jpa`, `spring-modulith-starter-mongodb`, and `spring-modulith-starter-neo4j`. Align versions via a compatible BOM and check the schema, transaction manager, serializer, and cleanup/backup policies. When using JDBC/JPA, manage the publication table through migrations rather than relying on automatic schema initialization in every environment.

**Distinguishing guarantees:**

1. The registry helps recover delivery of events to listeners after a process crash or listener failure; it does **not** guarantee that every external side effect executes exactly once.
2. Retry/resubmission mechanisms can deliver an event **multiple times**. Consumers need an idempotency key (such as `orderId` combined with the action type), unique constraints, and a duplicate-handling strategy.
3. Since Spring Modulith 2.x, publication lifecycles include additional states to help identify in-flight, succeeded, or failed publications. Features and properties vary by version, so check the docs for the exact library version in use.
4. You can configure `spring.modulith.events.republish-outstanding-events-on-restart` to republish on startup, but do not enable it blindly in a multi-instance cluster: another instance may still be processing the publication. For production, put proper resubmission/claiming and monitoring in place.
5. If a module needs to send events to Kafka/RabbitMQ or another application, use appropriate event externalization/outbox; internal application events **do not cross a broker automatically**.

Example: A listener sends an email and the process crashes after the email was actually sent but before the registry marks it completed. Upon retry, the email risks being sent twice. Avoid calling `mailSender.send` directly without safeguards; create a send request with a unique key or downstream idempotency mechanism, then hand it off to a monitored delivery worker.

## 7. Why "Events Reduce Coupling" Doesn't Solve Every Problem

Comparing real-world requirements:

| Business question | Chosen approach | Reason |
|---|---|---|
| Is there enough stock to accept the order? | Call bean API `InventoryReservations` | Need an immediate answer to accept or reject |
| Order is paid; need to issue reports and notifications | Publish `OrderPaid`; modules listen independently | Secondary work, multiple subscribers, should not prolong the source transaction |
| Calculate price using `pricing` module's price list | Call query bean API | Need the value to compute the transaction result |
| Refresh read model after an order is created | Post-commit event | Eventual consistency acceptable; tolerates delay and retries |
| Execute a multi-step workflow requiring consistency control | Analyze orchestration/state machine or saga | Plain events do not provide synchronous results or cross-module rollback |
| Record mandatory audit that must not be lost | Appropriate DB transaction or durable event registry | Do not rely on a plain async listener to guarantee recording |

An event should represent **something in the past tense**: `OrderPlaced`, `PaymentCaptured`, `InventoryReserved`. Names like `SendConfirmationEmail` or `ReduceInventory` sound **imperative** and usually fit explicit API calls better unless the domain intentionally builds a command bus. Payloads should hold only minimal data and durable identifiers; avoid sending managed JPA entities or objects with lazy proxies. When processing after commit on another thread, the listener should reload needed state inside its new transaction.

**Two design consequences:** (1) A module should not "listen to an event it expects others to publish" to covertly control critical logic. (2) One listener should not depend on another listener's completion order; if ordering is mandatory, model chained states/events or an explicit coordinator.

## 8. Verifying Dependencies with Spring Modulith and the Module Graph

Static graphs and generated documentation show bean API dependencies and dependencies caused by listeners referencing event types. They catch code changes that accidentally make `order` depend back on an internal bean of `notification`.

```java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ArchitectureDocumentationTests {
    private final ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

    @Test
    void verifiesBoundaries() {
        modules.verify();
    }

    @Test
    void writesModuleDocumentation() {
        new Documenter(modules)
            .writeModulesAsPlantUml()
            .writeIndividualModulesAsPlantUml()
            .writeModuleCanvases();
    }
}
```

`ApplicationModules.verify()` checks, among other rules, **no module dependency cycles**, accessing only exposed APIs, and adherence to `@ApplicationModule(allowedDependencies = ...)` when declared. Example restricting the `notification` module to depend only on the `order` API:

```java
// com/acme/shop/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order"
)
package com.acme.shop.notification;
```

If the `notification` module starts injecting an `order.internal.JpaOrderRepository` bean, that violates the boundary even if the bean is `public`. Conversely, `notification` **is allowed** to listen to `order.OrderCompleted` when the event type is exposed from the `order` API. If a module uses named interfaces, the allowlist configuration must account for the published interface names appropriately.

`Documenter` can generate C4/UML component diagrams and the **Application Module Canvas** displaying Spring components, published events, and event listeners, making it easy to review the impact of design changes. Static documentation shows **relationships possible in code**; it does not prove a listener ran or succeeded in production.

## 9. Distinguishing Bean Calls and Event Listeners via Actuator

With compatible Spring Modulith production support configured, Spring Boot Actuator's `modulith` endpoint can describe the application module structure. For example, Spring Modulith 2.2 documentation includes the `spring-modulith-starter-insight` artifact (combining actuator and observability). With proper exposure and security configuration, the endpoint is:

```text
GET /actuator/modulith
```

A response excerpt illustrating **two different dependency types**:

```json
{
  "order": {
    "basePackage": "com.acme.shop.order",
    "displayName": "Order",
    "dependencies": [
      { "target": "inventory", "types": ["USES_COMPONENT"] }
    ]
  },
  "notification": {
    "basePackage": "com.acme.shop.notification",
    "displayName": "Notification",
    "dependencies": [
      { "target": "order", "types": ["EVENT_LISTENER"] }
    ]
  }
}
```

This is **illustrative JSON**, not live output from the example above. Spring Modulith defines `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER` for dependency types. A relationship between two modules can include multiple types simultaneously if code references types as well as beans/listeners. Note that `target` points to **the module the current module depends on**, which is not necessarily the runtime control arrow from publisher to consumer.

The Actuator endpoint must be enabled via management exposure and protected by authorization; never expose the system's package/module map to unauthorized users. Compare the module graph before and after changes to confirm a module does not depend on another module's internals. This is **architecture observability**, distinct from measuring how many events have been processed.

## 10. Metrics, Tracing, and Context Propagation During Interaction

Spring Modulith observability can generate **Micrometer spans** for API module Spring component methods invoked across boundaries. In the 2.2 documentation, module-entry spans carry tags such as:

| Tag | Purpose |
|---|---|
| `module.identifier` | Application module identifier |
| `module.name` | Module name |
| `module.invocation-type` | Distinguishes `bean` calls from `event listener` calls |
| `module.method` | Executed method |

This reveals whether a flow actually moved from `order` → `inventory` via a bean call or reached `notification` via an event listener. Traces only show executions captured according to sampling and exporter configuration; **do not use traces as a substitute for static graph verification**.

Spring Modulith also provides event metrics, for example:

- `module.events.published`: counter of total published application events, with tags like `module.event.type`, `module.identifier`, and `module.name`.
- `module.events.published.$moduleIdentifier.$simpleEventTypeName`: per-event-type/module detailed counter, extensible with custom tags via customization APIs.

**A publish counter is not a listener success counter.** One event may have three listeners where one fails and another retries; the publish count does not reflect completed processing or queue lag. To evaluate reliability, add metrics for incomplete/failed publications, retry counts, age of outstanding publications, and listener processing duration.

```mermaid
sequenceDiagram
    participant W as HTTP worker thread
    participant O as order
    participant X as Async executor
    participant N as notification
    W->>O: complete(orderId) traceId=T1
    Note over O: commit business transaction
    O-)X: dispatch OrderCompleted
    X->>N: listener(event)
    Note over N: Context must be propagated across thread boundary
    N-->>X: completed / failed
```

**Context propagation:** `@ApplicationModuleListener` can execute on another thread, so `ThreadLocal`-based values (trace context, MDC, locale, security context) do not appear intact automatically. Integrate Micrometer Tracing / Context Propagation, an executor with an appropriate `TaskDecorator`, or the propagation mechanism supported by your current Spring Boot version; then **test and measure** whether the listener span connects back to the source trace or splits into a separate trace and whether correlation IDs appear properly. Never use a `ThreadLocal` holding business data as a contract between modules; pass genuinely needed data in the event payload or look it up by ID.

Manage metric **cardinality**: do not attach `orderId`, `userId`, or email as counter tags; put transaction identifiers in controlled traces/logs while limiting sensitive data.

## 11. Testing Both Interaction Modes with Spring Modulith

### 11.1. Testing a Module with Bean Calls

With cross-module bean dependencies, `@ApplicationModuleTest` in `STANDALONE` mode starts only the module under test; if `order` needs `InventoryReservations`, mock that public interface or explicitly choose `BootstrapMode.DIRECT_DEPENDENCIES`. Keep only meaningful dependency beans in tests rather than booting the entire application context to hide coupling.

```java
// Illustrates testing order when inventory is an external module collaborator
@ApplicationModuleTest
class OrderManagementTests {
    @MockitoBean
    InventoryReservations inventory;

    @Autowired
    OrderManagement orders;

    // Arrange inventory.reserveFor(id) to return true/false;
    // call orders.confirm(id), assert immediate result or exception.
}
```

This example is a **test skeleton**; running it requires repository fixtures and imports for JUnit, Mockito, and Spring Test compatible with your version. `@MockitoBean` is the standard way to mock in newer Spring Framework/Spring Boot releases, whereas older Boot projects may use `@MockBean` depending on version. Bean call tests should assert the caller's immediate return value and the DB state after the transaction.

### 11.2. Testing That a Publisher Actually Emitted an Event

Spring Modulith provides `PublishedEvents` so you do not have to write manual listeners in tests. Illustrative example with an already-created order fixture:

```java
@ApplicationModuleTest
class OrderEventsTests {
    @Autowired
    OrderCompletionService service;

    @Test
    void completesAndPublishes(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        // Before the next call, create an order fixture with orderId in the test DB.

        service.complete(orderId);

        var published = events.ofType(OrderCompleted.class)
            .matching(OrderCompleted::orderId, orderId);
        assertThat(published).hasSize(1);
    }
}
```

This test snippet is a **template with a fixture placeholder**; add JUnit imports, `org.springframework.modulith.test.PublishedEvents`, AssertJ, and valid order data. It proves that the `order` module published exactly one event during the test run; it does not yet prove that `notification` processed the event successfully.

### 11.3. Testing Asynchronous Listeners with `Scenario`

`Scenario` in `spring-modulith-starter-test` lets you trigger a stimulus inside a transaction and wait for events or state changes, avoiding fixed-duration `Thread.sleep` calls.

```java
@ApplicationModuleTest
class NotificationModuleTests {

    @Autowired
    NotificationDelivery notifications;

    @Test
    void createsNotificationAfterOrderCompleted(Scenario scenario) {
        UUID id = UUID.randomUUID();

        scenario.publish(new OrderCompleted(id, Instant.now()))
            .andWaitForStateChange(() -> notifications.findByOrderId(id))
            .andVerify(saved -> assertThat(saved).isNotNull());
    }
}
```

Conditions: `findByOrderId` returns `null` or `Optional.empty()` before data exists and returns the saved object once the listener completes; the test environment has async/transaction support and `NotificationDelivery` infrastructure working. `Scenario.publish(...)` executes the stimulus inside a transaction for transactional listeners. **Important note:** stimulus side effects are truly committed to the test DB and do not necessarily roll back with the test transaction; use fixture cleanup/unique IDs, or the `andCleanup` API when needed.

Failure tests should simulate a listener failing once and succeeding on the next attempt, then verify the publication is marked completed without creating duplicate records. Architecture tests should keep `ApplicationModules.verify()` in CI and inspect module graph changes whenever bean dependencies are added.

## 12. Common Design Mistakes and Warning Signs

| Symptom | Underlying issue | Remedy |
|---|---|---|
| `OrderService` injects many services from `billing`, `notification`, `analytics` | Caller knows too many post-processing parties | Publish events for side effects that do not decide the outcome |
| Calling `publishEvent()` and expecting "listener returns true" | Events have no response contract | Call a bean interface when an immediate decision is needed; or design an async state machine |
| `@EventListener` assumed to be async | Spring runs it synchronously by default | Explicitly choose listener type/async executor and test transactions |
| `@TransactionalEventListener` never runs in unit tests | No active transaction | Use `Scenario` or actually start a transaction; check `fallbackExecution` |
| Replacing a bean call with an event while still expecting shared rollback | The transaction boundary changed | Keep synchronous coordination or design eventual consistency/saga |
| Listener sends an email twice on restart | Retries can re-execute side effects | Idempotency keys and durable delivery progress tracking |
| Graph still shows dependency `notification` → `order` | Consumer must import the event type | This is a valid dependency on the API event; verify no internal imports exist |
| No traces visible across modules | Missing instrumentation/exporter or async context propagation | Check observability dependencies, sampling, and executors |
| `module.events.published` increases while tasks are unfinished | Measures published events, not successful processing | Combine publication states, failed counts, latency, and backlog |
| Listener execution order occasionally changes | No concurrent processing order guarantee | Design order-independent logic or use stateful orchestration |

## 13. Applied Exercise: Choosing Based on Required Guarantees

A Spring Boot application has three modules: `checkout`, `inventory`, and `loyalty`. During checkout:

1. `checkout` must confirm stock availability within at most 200 ms and return an HTTP error immediately if insufficient.
2. Confirmed orders must grant `loyalty` points, tolerating a few seconds of delay.
3. If updating points fails, it must not reverse the paid order; retries are allowed, but points must never be granted twice.
4. The architecture team wants to verify whether `checkout` accidentally calls an internal `loyalty` bean and distinguish `USES_COMPONENT` from `EVENT_LISTENER` in operations.

**A suitable design:**

- `checkout` calls a public bean API on `inventory` to obtain a reservation result before confirming (or uses an appropriate transactional reservation model if inventory lives in a separate DB).
- Inside the order confirmation transaction, `checkout` publishes `CheckoutCompleted(orderId, ...)`.
- `loyalty` listens with `@ApplicationModuleListener`; chooses the Event Publication Registry with matching persistence and guarantees idempotent point crediting keyed by `orderId`.
- Write tests for `inventory` return results, `PublishedEvents` on `checkout`, `Scenario` for `loyalty`, and retry/idempotency tests.
- Run `ApplicationModules.verify()`; generate documentation with `Documenter`; observe the graph at `/actuator/modulith`, traces with `module.invocation-type`, and incomplete publication counts.

**Completion criteria:** checkout requests still return the right result when `loyalty` temporarily fails; retries do not double-credit points; `checkout` has no bean dependency on `loyalty`; the module diagram and traces explain both the synchronous call path and the event path; alerts exist for stuck publications.

## 14. Principles to Remember

1. **Bean calls** are direct requests suited to immediate results and mandatory invariants. Only access APIs exposed by the module.
2. **Event listening** is a reaction to something that has already happened. Publishers do not need to know consumers, though consumers may still have a compile-time dependency on public event types.
3. **Events are not automatically async, durable, or exactly-once.** Clearly distinguish `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`.
4. **Transactions determine when failures become visible.** Post-commit coordination requires retries, idempotency, and publication observability.
5. **Module graphs and runtime traces answer different questions:** the graph states where a module **is allowed/configured to depend**; traces show where **a specific execution** actually went; metrics reveal trends rather than proving business success by themselves.

## 15. References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module APIs, module boundaries, dependencies, and named interfaces.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event listeners, `@ApplicationModuleListener`, registry, resubmission, and testing publications.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): `Documenter`, module graphs, and module canvases.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator `modulith`, event metrics, and observability spans.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and bootstrap modes.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): semantics of `@TransactionalEventListener` and transaction phases.

Dependency names, properties, and observability support vary by **Spring Modulith/Spring Boot version**. Actuator and event metric examples in this article are based on Spring Modulith **2.2.x** documentation; when working with 1.x or other 2.x releases, check the reference matching your project version before copying configurations.
