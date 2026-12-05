# Intra-Module Events in Spring Modulith

## 1. What Is an Intra-Module Event?

An **intra-module event** is a message describing something that happened within the responsibility boundary of **a single application module**, published so other components **within that same module** can react. For example, the `orders` module confirms an order and then notifies `OrderConfirmed` to a component that updates the status history or internal metrics of `orders` itself.

Key characteristics of this type of event:

- **Business scope:** the event and its listeners belong to the same module, sharing an understanding of the owning module's rules.
- **Typical execution scope:** uses Spring's `ApplicationEventPublisher` and event multicaster within the same `ApplicationContext`, without automatically crossing a broker or network.
- **Contract:** can be an **internal** implementation detail and does not have to become a public API for other modules.
- **Processing timing:** depends on the listener type; it can run synchronously when published or wait until the transaction completes.
- **Reliability:** merely publishing an object does not mean listeners have finished or that the event is durably stored; you must define transaction, retry, and publication persistence mechanisms according to requirements.

This lesson belongs to the **Internal and Integration Events** chapter in the `SPRING_MODULITH_APPLICATION_EVENTS` service. The overall goal is to organize communication using application events to reduce coupling and protect business boundaries, covering publishers, listeners, post-commit handling, the event publication registry, retries, testing, and observability. Before deciding how to exchange events **between modules** or with external systems, you need a solid understanding of using events **within a single module**.

### 1.1. Short Example

Suppose `orders` is responsible for:

1. Checking the conditions to confirm an order.
2. Transitioning the order status to `CONFIRMED`.
3. Recording status transition history for auditing.
4. Updating a summary read model for the order management screen.

The first two belong to the **core business decision flow**. The latter two can be designed with intra-module events **if** business consistency allows processing at the chosen timing.

~~~mermaid
flowchart LR
    API[Order API] --> Service[orders: OrderService]
    Service --> Aggregate[Order aggregate]
    Service --> Publisher[ApplicationEventPublisher]
    Publisher --> Event[OrderConfirmed]
    Event --> Audit[orders: history listener]
    Event --> View[orders: projection listener]
~~~

All components prefixed with `orders:` in the diagram can live inside **one application module**. The event arrow represents **notification to a listener**, and does not imply a message broker or a separate process.

## 2. Distinguishing Intra-Module, Inter-Module, and Integration Events

Do not classify an event solely by its class name or which annotation it carries. The deciding questions are **who owns the business truth, who consumes it, and which boundary the message crosses**.

| Criterion | Intra-module event | Inter-module event | Integration event |
| --- | --- | --- | --- |
| Producer and consumer | Belong to the same module | Belong to different application modules | Consumer is outside the source application/process |
| Example | `orders` publishes for `orders.internal.history` to handle | `orders` publishes for `notifications` to listen | `orders` externalizes via Kafka for a shipping service |
| Contract scope | Can be completely internal | Must expose a valid contract for other modules | External contract, requiring explicit schema and versioning |
| Common delivery mechanism | `ApplicationEventPublisher` in Spring | Same publisher, listener inside the Spring Modulith application | Event externalization, adapters, and transport |
| Broker required? | No | No | Only when the integration solution chooses a broker; other channels may be used |
| Main concerns | Transactions, ordering, errors, avoiding overly complex logic | Protecting module boundaries and ownership | Serialization, versioning, routing, redelivery, and distributed operations |

**The same event object can have multiple listeners across different scopes.** For instance, `OrderConfirmed` might initially be used only by an internal listener; later, `notifications` wants to listen to it. At that point, you need to decide **whether to expose the event contract** or keep the internal event and publish an appropriate public contract alongside it.

Spring Modulith does not force every event to cross multiple modules. In many cases, standard Spring Framework events already cover publishing and listening **within the same module**; Spring Modulith helps enforce module structure and provides additional capabilities when choosing transactional listeners.

## 3. First Decision: Use an Event or Call a Method Directly?

Not every internal behavior should be split into an event. Events fit well when **something has already happened**, and other tasks want to react without the publisher needing to coordinate the details of how they process it.

### 3.1. When to Call a Method Directly

Prefer direct calls when:

- The result of the next step is a **mandatory prerequisite** to complete the current action.
- You need a clear exception/result to decide whether to commit or roll back.
- The ordering of operations is a critical part of the business rule.
- The processing flow is short and decoupling via events brings no significant benefit.
- The logic can be expressed inside the aggregate or domain service without creating unreasonable cross-dependencies.

For example, confirming an order requires checking its status and payment conditions. Do not turn this check into a post-commit listener and reply to the customer with "confirmed" before knowing whether it is valid.

~~~java
@Transactional
public void confirm(UUID orderId) {
    Order order = orders.findById(orderId).orElseThrow();

    order.requireCanConfirm(); // Required invariant.
    order.confirm();           // State decision.
}
~~~

In this example, `OrderRepository`, `Order`, and `requireCanConfirm()` are assumed application components. The core logic is called explicitly within the same transaction so readers can clearly see the success conditions.

### 3.2. When an Event Is a Good Choice

Consider an internal event when:

- A business milestone that has occurred triggers **multiple independent reactions**.
- Tasks such as history logging, projections, or observability can evolve independently.
- The publisher does not need to know each listener's implementation.
- The system can accept **eventual consistency** for certain downstream tasks.
- You need to add or remove a reaction without modifying the core business confirmation flow.

Example:

~~~text
OrderService.confirm(orderId)
  -> order.requireCanConfirm()
  -> order.confirm()
  -> publish OrderConfirmed
       -> OrderHistoryListener
       -> OrderSummaryProjectionListener
~~~

If recording history is a **mandatory obligation that must commit atomically** with order confirmation, keep it inside the same transaction via an appropriate direct design, or use a controlled synchronous/`BEFORE_COMMIT` listener and ensure proper rollback; do not blindly move it to an asynchronous `AFTER_COMMIT` listener.

### 3.3. Quick Decision Table

| Requirement | Approach to consider | Reason |
| --- | --- | --- |
| Check whether the order is valid before confirming | Direct method call | The rule must determine the business outcome |
| Update fields of the same aggregate | Aggregate method | Keeps invariants and state in one place |
| Write audit log within the same transaction | Synchronous operation enclosed in the transaction | Prevents missing audit records when confirmation succeeds |
| Update a read model that can lag slightly | Event + post-commit listener | Allows decoupling downstream tasks |
| Add metrics for confirmed orders | Event or instrumentation | Separates observability from logic, while avoiding miscounts on rollback |
| Send email to the customer | Post-commit event, typically in a separate notification module | Actions outside the DB cannot roll back with the order |
| Require another module to return an immediate result | Public inter-module API | Post-commit events do not return immediate results |

## 4. Where to Place Events in the Module Structure?

In Spring Modulith, business packages help define boundaries. If an event is **used only inside `orders`**, there is no need to rush to expose it under the root API or declare `@NamedInterface`.

Example:

~~~text
com.example.shop
├── ShopApplication.java
└── orders
    ├── OrderOperations.java                   (module API if needed)
    └── internal
        ├── OrderManagement.java
        ├── OrderRepository.java
        ├── domain
        │   └── Order.java
        ├── events
        │   └── OrderConfirmed.java            (internal contract)
        ├── history
        │   └── OrderHistoryListener.java
        └── projection
            └── OrderSummaryListener.java
~~~

With this organization:

1. `orders.internal.events.OrderConfirmed` lives inside the internal area of the `orders` module.
2. Listeners in `orders.internal.history` and `orders.internal.projection` can import the event because **they belong to the same module**.
3. External modules like `notifications` or `reporting` outside `orders` **should not import** `orders.internal.events.OrderConfirmed`.
4. If cross-module publication is needed later, the `orders` module can export a contract type in its root package or a published named interface while preserving business semantics.

**Note on Java visibility:** a `public` class in an `internal` package can still be imported in Java by other modules at compile time. Spring Modulith's boundary verification is designed to detect such invalid dependencies; `public` in the Java language does not mean an API is permitted for cross-module use.

### 4.1. Is a Separate `events` Package Mandatory?

No. For a small module, placing an event record in the package of its related feature can be easier to understand. An `events` package is only useful when it helps locate contracts clearly; do not create an "event layer" holding all business types detached from the owning module. Events should live close to where their **business truth** is defined.

## 5. Publishing Events from an Application Service

Standard Spring Framework infrastructure includes:

- `ApplicationEventPublisher` to publish events.
- `@EventListener` to handle standard events.
- `@TransactionalEventListener` to handle events by transaction phase.

Spring Modulith builds on this infrastructure; `@ApplicationModuleListener` is a convenient additional option for post-commit listeners with their own processing transaction.

### 5.1. Defining an Immutable Event

A simple event type can use a Java record:

~~~java
package com.example.shop.orders.internal.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

In this event:

- `eventId` identifies **a single event publication**; useful when listeners support retries.
- `orderId` identifies the source aggregate.
- `occurredAt` indicates when the business fact was recorded.

Choose only the fields needed for internal tasks. `eventId` is not mandatory for every simple event; only generate this data when needed for auditing, correlation, duplicate handling, or other practical requirements.

### 5.2. Publisher Inside the Business Transaction

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.internal.events.OrderConfirmed;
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
    public void confirm(UUID orderId) {
        var order = orders.findById(orderId).orElseThrow();

        order.requireCanConfirm();
        order.confirm();

        publisher.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), orderId, clock.instant()
        ));
    }
}
~~~

This example assumes an appropriate repository, aggregate, and `Clock` bean exist. With JPA, changes to a managed entity are usually flushed during commit; if using another persistence mechanism, save via the repository API before the transaction ends.

Key distinction: **`publishEvent()` is called inside the transaction, but listeners do not necessarily execute after commit.** With a default `@EventListener`, the listener typically runs synchronously **right at this call site**. With `@TransactionalEventListener(AFTER_COMMIT)`, Spring registers the listener to execute when the transaction commits successfully.

### 5.3. Do Not Use Events to Hide the Decision Flow

Problematic example:

~~~java
@Transactional
public void confirm(UUID orderId) {
    publisher.publishEvent(new ConfirmOrderRequested(orderId));
    // Unknown whether the listener confirmed validly.
}
~~~

If confirmation is the responsibility of `orders` and the API must return a result immediately, this approach hides the logic behind a listener; if the listener runs post-commit or asynchronously, callers may receive a response before the decision completes.

An event named `ConfirmOrderRequested` also resembles a **command** rather than an event that has occurred. Nothing forbids designing commands/messages in a state-machine workflow, but you must use accurate semantics and result contracts; do not turn a synchronous business method into an event just to reduce lines of code.

## 6. Three Listener Mechanisms and Their Transaction Impact

| Annotation | Default timing | Transaction and errors | Suitable use cases |
| --- | --- | --- | --- |
| `@EventListener` | Executes when the multicaster dispatches the event; usually synchronous by default | May run in the source transaction; errors can propagate back to the publisher | Fast internal tasks needing direct results or fitting the current transaction |
| `@TransactionalEventListener` | Default phase `AFTER_COMMIT` of the associated transaction | If no transaction is active, not invoked by default; post-commit runs after the source transaction ends | Tasks that should only execute once source data has committed |
| `@ApplicationModuleListener` | Spring Modulith meta-annotation for an async post-commit listener with its own transaction | Outside the direct execution path of the source request; must manage errors/retries | Downstream module tasks processed independently of the source transaction |

Spring Framework can configure the event multicaster to run asynchronously, and `@Async` also changes how listeners execute. Therefore, this table describes **typical configurations**; do not assume every event listener always runs on the same thread or in a fixed order.

### 6.1. Synchronous Listener with `@EventListener`

~~~java
package com.example.shop.orders.internal.history;

import com.example.shop.orders.internal.events.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InTransactionHistoryListener {

    private final OrderHistoryWriter history;

    InTransactionHistoryListener(OrderHistoryWriter history) {
        this.history = history;
    }

    @EventListener
    void on(OrderConfirmed event) {
        history.append(event.orderId(), event.occurredAt());
    }
}
~~~

In this example, `OrderHistoryWriter` is a component defined by the module. When using the default synchronous multicaster and the publishing method is inside a database transaction, the history write can participate in the source transaction. Unhandled runtime errors in the listener usually **propagate back to the publisher**, and the transaction may roll back according to the configured transaction rules.

This can be **appropriate** when history must be written together with the order. However, if writing history is a core business requirement, a direct method/service call is usually clearer and easier to order. Do not treat `@EventListener` as an independent atomicity guarantee: it depends on the multicaster, transaction manager, and synchronous listener execution.

### 6.2. Post-Commit Listener with `@TransactionalEventListener`

~~~java
package com.example.shop.orders.internal.projection;

import com.example.shop.orders.internal.events.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderSummaryListener {

    private final OrderSummaryUpdater updater;

    OrderSummaryListener(OrderSummaryUpdater updater) {
        this.updater = updater;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        updater.updateAfterCommit(event.orderId());
    }
}
~~~

**Important note on database writes after commit:** an `AFTER_COMMIT` callback may execute while the original transaction resources are still bound to the thread. If the listener needs to **write new data that must commit reliably**, merely calling a repository from the callback does not automatically create a new commit. Delegate to a Spring bean/service using `@Transactional(propagation = REQUIRES_NEW)` or use an appropriate listener mechanism that creates a separate transaction.

Example separate service:

~~~java
@Service
class OrderSummaryUpdater {

    private final OrderSummaryRepository summaries;

    OrderSummaryUpdater(OrderSummaryRepository summaries) {
        this.summaries = summaries;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void updateAfterCommit(UUID orderId) {
        summaries.rebuildFor(orderId);
    }
}
~~~

The example above assumes the corresponding Spring transaction/JPA repository imports. `OrderSummaryListener` calls **another bean** so the transaction interceptor is applied; calling a `REQUIRES_NEW` method directly via `this.method()` within the same bean may bypass the Spring proxy.

**Post-commit does not mean asynchronous.** `@TransactionalEventListener` does not automatically offload work to an executor by default. A heavy listener can still prolong the completion of the originating request. If you need to decouple response time, consider an appropriate async mechanism and take responsibility for error handling and eventual consistency.

### 6.3. `@ApplicationModuleListener` Within the Same Module

This annotation is commonly used for communication **between** modules because it reduces temporal coupling, but there is no rule requiring the listener to reside in another module. It can also fit internal post-commit tasks when the module wants a separate processing transaction.

~~~java
package com.example.shop.orders.internal.projection;

import com.example.shop.orders.internal.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class AsyncOrderSummaryListener {

    private final OrderSummaryWriter writer;

    AsyncOrderSummaryListener(OrderSummaryWriter writer) {
        this.writer = writer;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        writer.rebuildFor(event.orderId());
    }
}
~~~

When using this annotation, ensure appropriate async/transaction infrastructure is configured for your Spring Boot/Spring Modulith version. The listener may run after the source request completes. It **must not be used to enforce immediate invariants** that the source API must confirm before returning a result.

### 6.4. Other Transaction Phases

`@TransactionalEventListener` supports several processing phases:

| Transaction phase | Meaning | Notes |
| --- | --- | --- |
| `BEFORE_COMMIT` | Runs before commit | Errors can affect the commit; suitable for tasks intentionally required to finish before commit |
| `AFTER_COMMIT` | Runs after a successful commit | Does not automatically include new writes in the already completed transaction |
| `AFTER_ROLLBACK` | Runs after rollback | Used for appropriate cleanup/observability; do not assume external actions already executed can be rolled back |
| `AFTER_COMPLETION` | Runs when the transaction finishes regardless of commit or rollback | Must inspect the outcome if logic differs by commit vs. rollback |

If there is no active transaction, a transactional listener will by default **not be triggered** (unless `fallbackExecution = true` is configured). Enabling fallback allows the listener to run outside post-commit semantics; choose this deliberately when an API has non-transactional call paths.

## 7. Timeline: One Event, Three Different Outcomes

Suppose `orders` publishes `OrderConfirmed` inside a `@Transactional` `confirm()` method:

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant Service as OrderManagement
    participant TX as Transaction
    participant Sync as @EventListener
    participant After as @TransactionalEventListener
    participant Async as @ApplicationModuleListener

    Client->>Service: confirm(orderId)
    Service->>TX: Begin transaction
    Service->>Service: order.confirm()
    Service->>Service: publishEvent(OrderConfirmed)
    Service->>Sync: Synchronous dispatch
    Sync-->>Service: Return result / exception
    Service->>TX: Commit
    alt Commit succeeds
        TX-->>After: AFTER_COMMIT callback
        TX-->>Async: Hand off post-commit work
        Async->>Async: Separate processing transaction
    else Rollback
        Note over After,Async: Post-commit branch is not executed
    end
    Service-->>Client: API result per contract
~~~

The diagram illustrates the concept and **does not assert a strict linear ordering** among all callbacks, executors, and response timing across every configuration. In particular, `@ApplicationModuleListener` may execute after or concurrently as the originating request thread finishes.

### 7.1. If a Synchronous Listener Throws an Exception

With the default synchronous multicaster, an unhandled exception can propagate through `publishEvent()` to the service. Depending on transaction attributes, the transaction may roll back.

For example, if `OrderHistoryListener` shares the DB transaction and throws a `RuntimeException`, rollback behavior can be intentionally relied upon. However, if the listener already called an external system, a DB rollback **does not undo** emails or HTTP requests already sent.

### 7.2. If a Post-Commit Listener Fails

The source order has already committed; a listener failure does not automatically restore the previous state. The system must decide:

- Can the task be skipped and logged?
- Is a retry or publication resubmission required?
- Is there a way to detect duplicate listener execution?
- Does the module need to persist separate projection/history status to track progress?
- Are metrics/alerts sufficient to detect a backlog of post-commit work?

Do not return an API response claiming "all projections updated" if the API contract only guarantees "order confirmed."

## 8. Spring Data Domain Events in Aggregates

In some Domain-Driven Design architectures, an **aggregate** records domain events when its state changes. Spring Data supports `@DomainEvents` / `@AfterDomainEventPublication` and the `AbstractAggregateRoot` helper class to publish registered events when specific repository methods are called.

### 8.1. Publish Events from the Application Service or the Aggregate?

**Application service publishes the event:** suitable when the service defines the transaction/use case and constructs the payload after the aggregate has validated rules.

**Aggregate registers domain events:** suitable when the event trigger is tightly coupled to internal state transitions, letting the aggregate declare the facts it has recorded.

Illustrative example using Spring Data:

~~~java
package com.example.shop.orders.internal.domain;

import com.example.shop.orders.internal.events.OrderConfirmed;
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.domain.AbstractAggregateRoot;

class Order extends AbstractAggregateRoot<Order> {

    private UUID id;
    private OrderStatus status;

    void confirm(Instant now) {
        requireCanConfirm();
        status = OrderStatus.CONFIRMED;
        registerEvent(new OrderConfirmed(
            UUID.randomUUID(), id, now
        ));
    }

    private void requireCanConfirm() {
        // Check business rules of the order.
    }
}
~~~

Application service:

~~~java
@Transactional
public void confirm(UUID orderId) {
    var order = orders.findById(orderId).orElseThrow();
    order.confirm(clock.instant());
    orders.save(order); // Spring Data repository can publish domain events.
}
~~~

**Important notes:**

- The `Order` snippet is an illustrative model and omits complete JPA mappings, constructors, and business states.
- With `AbstractAggregateRoot`, registered events are published via Spring Data's repository mechanism when supported methods are called; simply **mutating a managed entity's fields** and waiting for JPA flush may not trigger the repository publication mechanism.
- Repository publication of domain events **does not automatically mean events are published after commit**. Listeners still need to choose the appropriate transaction phase.
- Do not simultaneously publish the same `OrderConfirmed` from both the service and `AbstractAggregateRoot` unless you intentionally handle duplicates.
- Do not rely on bulk delete/`deleteById` methods to publish domain events if the aggregate is not loaded and the repository mechanism cannot collect events along that path.

### 8.2. When `@DomainEvents` Is Unnecessary

If a single event is published from a straightforward use case, creating a record and calling `publisher.publishEvent(...)` is usually clearer and easier to test. Adding an aggregate event mechanism is only worthwhile when it helps organize domain logic or prevents events from being published at the wrong time across multiple business flows.

## 9. Designing Payloads Appropriately While Everything Remains in the Same Module

Intra-module events do not need to be designed as public integration schemas from day one. However, you should use **immutable, meaningful payloads** to avoid accidental coupling and prepare for retries.

### 9.1. Choosing an ID, a Snapshot, or the Full Entity?

| Payload | Pros | Risks |
| --- | --- | --- |
| `orderId` | Compact, stable, easy to log | Listener may need to re-query data after state has changed |
| `orderId + occurredAt + eventId` | Supports identification, duplicate handling, and observability | Not every task needs all three fields |
| Immutable snapshot of required info | Listener has exact data at publication time, fewer queries | Larger payload; must control semantics and sensitive data |
| Reference to a JPA entity | Shorter code within the same transaction | Easily exposes mutable state, lazy loading issues, and wrong semantics post-commit |

For post-commit or asynchronous listeners, **do not pass a mutable entity and assume it remains managed by the persistence context**. Use identifiers or immutable value snapshots.

For example, if status history must record the exact values at the time of transition:

~~~java
public record OrderStatusChanged(
    UUID orderId,
    String fromStatus,
    String toStatus,
    Instant changedAt
) {}
~~~

The listener does not need to re-query the old status after another transaction updates the order. However, if a snapshot contains sensitive data, you must still restrict where it is stored and logged, even if the event is only processed in the same process.

### 9.2. Event Naming and Granularity

Names should express **a fact**:

- `OrderConfirmed` describes the confirmation milestone.
- `OrderCancelled` describes the cancellation milestone.
- `OrderStatusChanged` describes a general status transition.

Do not overuse a generic `GenericEvent(String name, Object payload)` for every business case, as it loses static type contracts, makes dependency discovery hard, and complicates required-data validation. Nor is there a need to emit a separate event for every minor field assignment if there is no actual consumer.

### 9.3. Internal Events May Become Public APIs Later

At some point, another module may want to listen to `OrderConfirmed`. Before allowing the import:

1. Verify that the event's meaning is truly a fact other modules are allowed to know.
2. Identify the necessary fields and avoid exposing internal entities/repositories.
3. Expose the event via the module's API package or `@NamedInterface`.
4. Verify inter-module dependencies using Spring Modulith's tooling.
5. If moving to an external system, add appropriate schema/versioning/serializer/routing and reliability guarantees.

Publishing an event within the same `ApplicationContext` **does not automatically grant permission** for all other modules to use that event type.

## 10. Reliability When Listeners Are Also in the Same Module

Many teams assume intra-module events are inherently reliable because everything runs in one process. In reality, the process can stop **after the source transaction commits but before post-commit tasks finish**; listeners can throw exceptions, and work outside the database does not automatically roll back.

### 10.1. Is the Event Publication Registry Needed for Internal Events?

Spring Modulith's registry tracks **publications of transactional event listeners** when an appropriate backend is configured. The focus is on events that need to be delivered to **target listeners**; listeners can live in other modules or in the same module, depending on the usage model.

When an internal listener fails to process `OrderConfirmed`:

~~~text
OrderConfirmed published in transaction
        |
        v
Order database commits
        |
        v
Projection listener needs to process
        |
        +--> SUCCESS: publication can be marked completed
        |
        +--> FAILED: publication remains incomplete if registry is configured
                   |
                   v
               recovery/resubmit per policy
~~~

**The registry does not automatically turn every `@EventListener` into a durable queue.** Publication persistence applies according to listener/transaction type and persistence configuration. Using `ApplicationEventPublisher` or `@EventListener` alone is not a promise that events can be replayed after a process restart.

### 10.2. One Event with Multiple Listeners Has Multiple Processing States

Suppose `OrderConfirmed` has two post-commit listeners:

| Publication | Outcome | Consequence |
| --- | --- | --- |
| Event E → `OrderHistoryListener` | Succeeded | History recorded |
| Event E → `OrderSummaryListener` | Failed | Projection still pending update |

When the registry is configured, publications must be tracked **per listener**, not collapsed into a single flag for the entire event. Listener A completing does not prove listener B has processed it.

### 10.3. Retries Can Cause a Task to Execute Twice

For example, a projection listener updates a "confirmed order count" counter. The listener adds `+1` and crashes before the publication is marked completed; upon retry, the counter may be incremented a second time.

Two safer approaches:

- **Idempotent update:** rebuild metrics from source data or use an update operation guaranteed not to have duplicate effect.
- **Deduplication:** record the applied `eventId` key with a unique constraint in the same transaction as the projection update whenever possible.

Pseudocode:

~~~text
on OrderConfirmed(event):
    begin transaction
        insert processed_event(event.eventId) with unique constraint
        if eventId already existed:
            skip duplicate update
        else:
            update local projection once
    commit
~~~

Checking existence and then updating in two separate steps without a lock/transaction can cause race conditions under concurrency. For external services with side effects, such as sending emails, consider provider idempotency keys or reconciliation strategies.

### 10.4. What Level of Guarantee Is Enough?

| Internal task | Common reliability requirement | Illustrative option |
| --- | --- | --- |
| Monitoring-only metrics | Losing a few signals is acceptable | Instrumentation or lightweight listener, avoiding breaking the transaction |
| Audit mandatory synchronously with business logic | Missing audit when order commits is unacceptable | Update audit within the same transaction |
| Rebuildable projection | Eventual consistency is acceptable | Post-commit listener, rebuild, and idempotency |
| Reward points with monetary value | Double-crediting or unobservable loss is unacceptable | Durable publication, processing state, idempotency, and reconciliation |

Reliability is a requirement **of the task**, not merely a function of whether the event is in the same module.

## 11. Design Risks of Overusing Internal Events

### 11.1. Call Flows Hidden Behind Many Listeners

When `confirm()` contains only one `publishEvent()` call while a dozen intra-module listeners modify data, readers struggle to see what confirming an order actually changes. Keep **core invariants** in the service/aggregate and extract only sensible reactive tasks.

### 11.2. Accidental Event Loops

~~~text
OrderConfirmed
   -> listener updates Order
   -> publishes OrderConfirmed again
   -> listener repeats ...
~~~

Prevent loops by clearly defining **business milestones**, distinguishing new events from the same prior fact, adding state transition guards, and avoiding re-publishing the same event whenever only projections/audits are updated.

### 11.3. Assuming Strict Listener Ordering

Spring may support listener ordering in certain execution modes via `@Order`, but relying on listener order becomes fragile once you add `@Async`, post-commit listeners, or retries. If step B must happen after step A succeeds to uphold business rules, express it **directly in an orchestrator/workflow** or a state machine with an explicit contract.

### 11.4. Publishing Events Before State Is Valid

If code publishes `OrderConfirmed` before checking confirmation conditions, a synchronous listener may run on invalid data. With post-commit listeners, transaction rollback can prevent post-commit execution, but that cannot substitute for accurately determining **when the business fact actually occurred**.

### 11.5. Triggering External Side Effects from Pre-Commit Synchronous Listeners

Emails or HTTP requests cannot roll back alongside a database. If they must be sent after the order commits, choose an appropriate transactional listener and prepare retry/recovery; if notifications are a critical part of the system, track delivery status and guard against duplicates.

### 11.6. Confusing `@Async` with Post-Commit Guarantees

`@Async` changes the execution thread; it **does not wait for the source transaction to commit by default** and does not propagate the publishing thread's transaction context to the worker thread. If a listener needs to read committed data, use proper transactional event semantics and establish a separate transaction when needed.

## 12. Testing Intra-Module Events

For internal events, distinguish verifying that **the publisher emits the event**, **listeners handle it correctly**, and **transactions/retries behave properly**.

### 12.1. Testing Event Publication

In Spring Test, you can use application event recording support. Example with Spring Boot test context and Spring Test `@RecordApplicationEvents`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

@SpringBootTest
@RecordApplicationEvents
class OrderEventPublishingTest {

    @Autowired OrderManagement management;
    @Autowired ApplicationEvents events;

    @Test
    void publishesOrderConfirmed() {
        UUID id = fixtureConfirmedReadyOrder();

        management.confirm(id);

        assertThat(events.stream(OrderConfirmed.class))
            .anySatisfy(event ->
                assertThat(event.orderId()).isEqualTo(id)
            );
    }

    private UUID fixtureConfirmedReadyOrder() {
        // Test fixture creating a valid order in the test DB.
        throw new UnsupportedOperationException("Implement fixture");
    }
}
~~~

This is an illustrative skeleton; you need to import `OrderConfirmed`, configure the test database, fixtures, and inject the service according to your project's visibility/package structure. `@RecordApplicationEvents` is a Spring Test feature, while `@ApplicationModuleTest` is Spring Modulith's module-scoped testing support. There is no claim that this snippet can run standalone without setup.

### 12.2. Avoiding the `@Transactional` Test Rollback Trap

If a test runs inside a transaction by default and rolls back upon completion, `AFTER_COMMIT` listeners may **never be triggered**. Do not conclude a listener is broken just because a `@Transactional` test does not observe post-commit side effects.

The proper way to test is to ensure the source transaction actually **commits** in the test environment, or control transaction completion via the corresponding test transaction utilities. Then wait/assert listener state (if async) using timeout-based conditions rather than fixed sleeps.

### 12.3. Testing Listeners in Isolation

For `OrderSummaryListener`:

1. Provide a valid event.
2. Verify the projection only updates data owned by the `orders` module.
3. Provide the same event twice.
4. Verify results are not duplicated if the listener guarantees idempotency.
5. Test events missing required data or referencing a non-existent aggregate.

Unit testing a listener only verifies **internal listener logic**; it does not verify transaction phases, bean registration, or registry behavior. When you need guarantees around commit/rollback, use integration tests with a Spring context and an appropriate backend.

### 12.4. Matrix of Transaction Scenarios to Cover

| Scenario | What to verify |
| --- | --- |
| `confirm()` succeeds | Event has the right payload; post-commit listener handles it as designed |
| Confirmation rule unsatisfied | No event indicating successful confirmation is published |
| Source transaction rolls back | `AFTER_COMMIT` tasks are not triggered for the uncommitted order |
| Synchronous listener throws exception | Verify impact on source method/rollback according to configuration |
| `AFTER_COMMIT` listener writes to DB | New write transaction commits explicitly without relying on the completed source transaction |
| Async listener fails | Error is logged/monitored and not swallowed; recovery policy works properly |
| Incomplete publication | Observable, replayable, or handled according to configured policy |
| Resubmit same event | Projection or side-effecting actions are not duplicated |

### 12.5. Verifying Boundaries in Spring Modulith

Even with internal events, you should still verify that other modules do not start referencing internal classes of `orders`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesApplicationModuleBoundaries() {
        ApplicationModules
            .of(ShopApplication.class)
            .verify();
    }
}
~~~

This verification detects dependency violations against the module model. It **does not prove** that a listener ran after commit, a retry succeeded, or no duplicates occurred; those properties require dedicated behavioral and transactional tests.

## 13. Hands-On Exercise: Refactoring Events in the `orders` Module

**Context:** `OrderManagement.confirm()` currently performs four tasks:

~~~java
@Transactional
public void confirm(UUID orderId) {
    var order = orders.findById(orderId).orElseThrow();
    order.requireCanConfirm();
    order.confirm();
    histories.append(orderId);
    summaries.rebuildFor(orderId);
    auditMetrics.increment();
}
~~~

**Task:** clarify which parts need to run in the same transaction and which can react via internal events. Assume:

- Status history is mandatory evidence and must commit with the order.
- The projection is derived data, can lag by a few seconds, and is rebuildable.
- Metrics are only for observability and must not fail the business operation.
- Modules outside `orders` must not access `OrderRepository`.

### 13.1. A Design Option

Keep confirmation and mandatory history writing inside the transaction; publish `OrderConfirmed` after valid state is established. `OrderSummaryListener` executes post-commit with a separate transaction; metrics only record outcomes that actually committed, and metric errors must not lose the business outcome.

~~~mermaid
flowchart TD
    Start[confirm order] --> Check[Check rules]
    Check --> Tx[Change state + write history in transaction]
    Tx --> Publish[Publish OrderConfirmed]
    Publish --> Commit{Commit succeeded?}
    Commit -->|No| Rollback[Rollback; no post-commit tasks]
    Commit -->|Yes| Projection[Projection listener with separate transaction]
    Commit -->|Yes| Metric[Metrics listener / instrumentation]
    Projection --> Result[Eventually consistent projection]
~~~

This option may change if history is stored via event sourcing or if metrics are telemetry that need not synchronize with the transaction. What matters is **explicitly stating the guarantee level of each task**.

### 13.2. Practice Steps

1. Determine the class and package where `OrderConfirmed` will live inside the `orders` module.
2. Write an immutable event record containing `orderId`, `occurredAt`, and an event identifier if needed.
3. Update `OrderManagement.confirm()` to publish the event after the aggregate has validly confirmed.
4. Choose which work stays in the transaction and which moves to `@TransactionalEventListener` or `@ApplicationModuleListener`.
5. If the post-commit listener writes to the database, design a new transaction with an explicit commit.
6. Write tests for both successful confirmation and rollback scenarios.
7. When a registry is present, simulate a projection failure and inspect publication status and the recovery mechanism.
8. Process the same event twice and verify the projection is not duplicated.
9. Run Spring Modulith boundary verification to ensure no other module references `orders.internal`.

### 13.3. Self-Assessment Questions

1. Why can a synchronous `@EventListener` run before the source data is committed?
2. If an intra-module listener only writes data after commit, why is a new transaction needed for that write?
3. When does `ApplicationEventPublisher` make internal structure clearer than direct method calls?
4. Why doesn't an internal event have to be exposed as `@NamedInterface`?
5. If a post-commit listener fails after the order status has committed, does the source automatically roll back?
6. Does `@Async` guarantee by default that a listener only runs after commit?
7. When migrating from service-published events to `AbstractAggregateRoot`, where does the risk of duplicate event publication lie?
8. Why can a listener receiving an event twice corrupt a counter even when the event only travels in-process?
9. When another module wants to listen to an internal event, what contract and boundary decisions need to be evaluated?
10. What misunderstanding can a test with `@Transactional` and automatic rollback cause when testing `AFTER_COMMIT`?

## 14. Checklist for Designing Intra-Module Events

- [ ] The event expresses a business fact that has occurred, owned by the right module.
- [ ] Core rules requiring immediate results remain in the appropriate synchronous/transactional flow.
- [ ] Events are used when decoupling reactions brings genuine value, avoiding turning every method into an event.
- [ ] Internal contracts stay inside module packages; other modules do not import internal classes across boundaries.
- [ ] Payloads are clear and immutable, not relying on mutable JPA entities outside a transaction.
- [ ] The right choice has been made among `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`.
- [ ] It is clear which listeners run pre-commit, post-commit, synchronously, or asynchronously.
- [ ] Post-commit listeners writing to the database have an appropriate separate transaction.
- [ ] Critical tasks have error-handling, retry, and idempotency policies.
- [ ] If using the registry, a backend is configured and incomplete publications are monitored.
- [ ] Tests cover event emission, commit, rollback, duplicates, and recovery as needed.
- [ ] Listener errors are observable without leaking sensitive data.

**Core principle:** an intra-module event is a tool for expressing **the consequences of a business fact** and decoupling appropriate reactions right inside that module. Use it when it makes code clearer, while keeping critical invariants inside the right transaction boundary, defining listener execution timing explicitly, and building recovery commensurate with each task's responsibility.
