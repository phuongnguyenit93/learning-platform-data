# AbstractAggregateRoot and Registering Events

## 1. Objectives and scope

In the **Aggregate Events** chapter of the **Spring Data Commons** module, this lesson introduces how to use `AbstractAggregateRoot` to record events produced when an aggregate performs business behavior.

After this lesson, you should be able to:

- Declare the proper inheritance type and use `registerEvent` and `andEvent`.
- Distinguish registering events in memory from publishing events via a repository.
- Design payloads that reflect what happened.
- Understand the role of clearing the event list and `andEventsFrom`.
- Test domain behavior, repository integration, and transaction-bound timing separately.

The running example is order confirmation. A draft order can be confirmed; a valid state transition creates a `PurchaseOrderConfirmed` event.

The integration part uses synchronous Spring Data JPA to provide a concrete store. The event-registration APIs belong to Commons; entity mapping, repositories, and transactions still require store-specific configuration.

## 2. What does AbstractAggregateRoot provide?

`AbstractAggregateRoot<A>` is a convenience class that holds pending events and provides hooks for repository infrastructure.

~~~java
public class PurchaseOrder
        extends AbstractAggregateRoot<PurchaseOrder> {
    // Business state and behavior.
}
~~~

The type parameter is the **aggregate type**, not the ID type. In the example, the ID is `UUID`, yet the generic parameter is still `PurchaseOrder`.

| Method | Result |
| --- | --- |
| `registerEvent(T event)` | Adds the event and returns the event itself |
| `andEvent(Object event)` | Adds the event and returns the aggregate |
| `domainEvents()` | Supplies the pending events |
| `clearDomainEvents()` | Clears the pending list |
| `andEventsFrom(A aggregate)` | Adds events from the passed aggregate |

These methods are `protected`; they serve the aggregate's internal implementation. Do not expose a public API allowing controllers to append arbitrary events.

See [AbstractAggregateRoot API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/AbstractAggregateRoot.html).

## 3. Designing an event that expresses what happened

An order confirmation event should carry the data consumers need to understand the occurrence:

~~~java
package com.example.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record PurchaseOrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {

    public PurchaseOrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
~~~

The fields serve different purposes:

| Field | Meaning |
| --- | --- |
| `eventId` | Identifies a specific event occurrence |
| `orderId` | Identifies the aggregate that created the event |
| `occurredAt` | Timestamp when the business behavior was recorded |

The name `PurchaseOrderConfirmed` expresses a result that occurred. A command such as `ConfirmPurchaseOrder` asks the system to perform an action; the two message types play different roles.

The example picks `UUID` and `Instant`, both immutable value types. If you add a collection to a record, control the immutability of that collection; a record does not automatically deep-copy nested objects.

Avoid having the payload hold a mutable entity directly. If the entity continues to change, consumers may observe a different state from when the event was registered. Lazy relationships may also depend on a persistence context that has already closed.

`occurredAt` is supplied to the domain behavior, making testing easier. It should not be treated as the database commit timestamp.

## 4. Registering after business behavior is validated

Public types in the example belong in separate Java files when placed in a project. Status enum:

~~~java
package com.example.orders;

public enum PurchaseOrderStatus {
    DRAFT,
    CONFIRMED
}
~~~

Illustrative aggregate using JPA mapping:

~~~java
package com.example.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import org.springframework.data.domain.AbstractAggregateRoot;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder
        extends AbstractAggregateRoot<PurchaseOrder> {

    @Id
    private UUID id;

    @Version
    private Long version;

    @Enumerated(EnumType.STRING)
    private PurchaseOrderStatus status;

    protected PurchaseOrder() {
    }

    protected PurchaseOrder(UUID id) {
        this.id = Objects.requireNonNull(id, "id");
        this.status = PurchaseOrderStatus.DRAFT;
    }

    public static PurchaseOrder draft(UUID id) {
        return new PurchaseOrder(id);
    }

    public void confirm(Instant occurredAt) {
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (status != PurchaseOrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only draft orders can be confirmed");
        }

        status = PurchaseOrderStatus.CONFIRMED;

        registerEvent(new PurchaseOrderConfirmed(
                UUID.randomUUID(),
                id,
                occurredAt));
    }

    public UUID getId() {
        return id;
    }

    public PurchaseOrderStatus getStatus() {
        return status;
    }
}
~~~

A valid `confirm` call performs three things: checks preconditions, transitions state, and records the event. Do not register the event before knowing whether the behavior is accepted.

Calling `confirm` a second time in this example throws an error and does not add a second event. That is a domain rule in the example. `AbstractAggregateRoot` does not automatically prevent registering two events of the same type.

The order ID is assigned before confirmation, so the payload already has `orderId`. If using a database-generated ID, design when the event is created accordingly. Do not assume the ID will automatically be populated into an already constructed record.

`@Version` serves JPA concurrency control, independent of holding events in memory.

### 4.1. registerEvent returns the event

You can use the return value if the business method actually needs to return the event:

~~~java
PurchaseOrderConfirmed event = registerEvent(
        new PurchaseOrderConfirmed(
                UUID.randomUUID(),
                id,
                occurredAt));
~~~

This illustrates an alternative to the corresponding registration call, not an extra call after `confirm`. Calling both would create an extra event.

Do not write `return registerEvent(event)` inside a method declared to return `PurchaseOrder`: the return value here is the event, not the aggregate.

### 4.2. andEvent supports returning the aggregate

If you want `confirm` to return the aggregate, you can replace the method above with the following option:

~~~java
public PurchaseOrder confirm(Instant occurredAt) {
    Objects.requireNonNull(occurredAt, "occurredAt");

    if (status != PurchaseOrderStatus.DRAFT) {
        throw new IllegalStateException(
                "Only draft orders can be confirmed");
    }

    status = PurchaseOrderStatus.CONFIRMED;

    return andEvent(new PurchaseOrderConfirmed(
            UUID.randomUUID(),
            id,
            occurredAt));
}
~~~

Choose only one version of `confirm`. The difference is the return type for API ergonomics; both only register the event for later publication.

## 5. Registering is not yet publishing events

The following plain Java code has not gone through a repository:

~~~java
PurchaseOrder order =
        PurchaseOrder.draft(UUID.randomUUID());

order.confirm(Instant.parse("2026-01-15T09:00:00Z"));
~~~

At this point, the aggregate has `CONFIRMED` status and one pending event. Calling `registerEvent` does not automatically send an email, call a broker, or directly invoke listeners in the Spring context.

The repository integration path uses the two annotations already provided by the base class:

- `@DomainEvents` allows the infrastructure to retrieve events.
- `@AfterDomainEventPublication` serves post-publication processing, typically clearing the list.

Commons documentation describes this mechanism for methods such as `save`, `saveAll`, and certain delete methods accepting an aggregate. `deleteById` does not carry the same guarantee because the execution path may not have an aggregate instance. See [Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html).

When extending `AbstractAggregateRoot`, you do not need to redeclare the two hooks just to get the default behavior.

## 6. Saving through a repository in a service

Concrete repository for the JPA example:

~~~java
package com.example.orders;

import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {
}
~~~

Service orchestrating a previously saved draft order:

~~~java
package com.example.orders;

import java.time.Clock;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PurchaseOrderService {

    private final PurchaseOrderRepository repository;
    private final Clock clock;

    public PurchaseOrderService(
            PurchaseOrderRepository repository,
            Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    @Transactional
    public UUID confirm(UUID id) {
        PurchaseOrder order = repository.findById(id)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Order not found"));

        order.confirm(clock.instant());

        PurchaseOrder saved = repository.save(order);

        return saved.getId();
    }
}
~~~

The application needs to provide a `Clock` bean, such as `Clock.systemUTC()`, along with JPA and transaction configuration. `Clock` does not appear automatically simply because the constructor requests it.

The service must be called through Spring's transactional proxy mechanism to obtain the expected transaction boundary.

A notable point is the `repository.save(order)` call. In JPA, dirty checking can write managed entity state without calling `save` again. However, that state write does not automatically substitute for the repository's domain-event publishing integration point.

The service uses the instance returned from `save`, accommodating save paths that may return a different instance. Do not treat every reference with the same ID as the same object sharing the same event list.

This example also does not prove the same lifecycle for reactive repositories. With reactive APIs, check store support and execution timing upon subscription.

## 7. Publication lifecycle and clearing the list

With an outer-transactional service and the synchronous repository path above, the flow can be read in order:

~~~text
Service begins transaction
    -> load draft order
    -> confirm: change status, register event
    -> call repository.save
        -> perform persistence
        -> pass events to ApplicationEventPublisher
        -> clear published events via hook
    -> service finishes
Transaction commits or rolls back
~~~

In the referenced interceptor implementation, the repository executes the save call first and only then retrieves events from the passed aggregates for publication. This is not yet confirmation that the transaction committed. See [EventPublishingRepositoryProxyPostProcessor](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/repository/core/support/EventPublishingRepositoryProxyPostProcessor.java).

The base class's pending list resides in memory. `domainEvents()` provides an unmodifiable view; `clearDomainEvents()` empties the list. The cleanup hook runs after the publication step, and does not mean "durably stored in an event store". See [AbstractAggregateRoot implementation](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/domain/AbstractAggregateRoot.java).

Consequences when designing applications:

- After normal publication, saving the same object again with no new behavior should not re-publish the old list.
- Do not call `clearDomainEvents()` from the service before the repository reads the events.
- An empty list does not prove an external consumer processed the event successfully.

If customizing event reading or clearing, preserve the contract of both hooks. A getter with side effects, such as clearing the list upon reading, makes the lifecycle hard to control.

## 8. andEventsFrom: preserving events when replacing an instance

`andEventsFrom` is useful when a design returns a new aggregate instance in place of an old one. A transition step may need to preserve pending events from the old instance:

~~~java
// Inside an aggregate designed to produce replacement instances:
return replacement.andEventsFrom(this);
~~~

This snippet only illustrates forwarding the event list; it is not something to add to the mutable JPA entity in the earlier example.

Points to keep clear:

1. The parameter has the same aggregate type via generics; the method does not accept arbitrary aggregate types.
2. It adds events to the receiver, without copying business state or checking whether both IDs match.
3. It does not clear the source list and does not automatically deduplicate events.
4. Adding copies references to the existing event objects, rather than deep-cloning payloads.

For example, if `replacement` represents the same order in an immutable model, carrying over pending events may be necessary. Passing a different order merely because it shares the same class would mix two business streams without control rules.

If both the source instance and replacement instance are saved while both still hold events, evaluate the risk of duplicate publication. The base class provides no deduplication mechanism by `eventId`.

## 9. Regular listeners vs. transactional listeners

### 9.1. Observing publication with EventListener

A simple listener in the Spring context:

~~~java
package com.example.orders;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class PurchaseOrderObserver {

    private static final Logger log =
            LoggerFactory.getLogger(
                    PurchaseOrderObserver.class);

    @EventListener
    public void on(PurchaseOrderConfirmed event) {
        log.info(
                "Observed order confirmation: orderId={}, eventId={}",
                event.orderId(),
                event.eventId());
    }
}
~~~

With the default multicaster and synchronous listener, the listener runs on the publishing thread. Exceptions may propagate back to the publisher; executor or error handler configuration can change that behavior. See [SimpleApplicationEventMulticaster](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/event/SimpleApplicationEventMulticaster.html).

A log line here indicates the event was observed. It is not enough to assert that the order-saving transaction committed.

Do not let synchronous listeners perform slow work without evaluating the impact on response times. If switching to asynchronous execution, design error handling and execution context propagation separately.

### 9.2. Handling after the transaction commits

If a task is meaningful only after commit, you can choose a transaction-bound listener:

~~~java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
public void onCommitted(
        PurchaseOrderConfirmed event) {
    log.info(
            "Committed order confirmation: orderId={}",
            event.orderId());
}
~~~

This snippet uses the imports:

~~~java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
~~~

The method is placed in a Spring bean with a corresponding logger. `AFTER_COMMIT` is also the default phase. If there is no active transaction at publication time, the listener does not run under default configuration; `fallbackExecution` is an option that alters that rule. See [Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

In the example, the transaction wraps the service to clarify publication timing. Do not assume from having a method named `save` that every transactional listener is guaranteed to run.

A failing post-commit listener cannot revert an already committed transaction back to uncommitted. If reliable communication with external systems is needed, add mechanisms to store and resend messages.

## 10. Easily overlooked boundaries

### 10.1. Events belong to the instance that executed the behavior

The pending list belongs to the aggregate object. If `confirm` is called on object A and only object B with the same ID is saved, do not assume B carries A's events.

A DTO mapped into a new entity also does not automatically carry events registered on another entity.

Do not work around this by exposing the list publicly for controllers to copy freely. Clarify which object executes behavior and which object is passed to the persistence path.

### 10.2. Reading data is not re-executing behavior

Do not register `PurchaseOrderConfirmed` inside a getter or during entity hydration merely because the status is `CONFIRMED`. Reloading a confirmed order does not mean a new confirmation just happened.

Similarly, do not create business events inside setters invoked by mappers on every data-binding pass without distinguishing the operation's intent.

### 10.3. Direct updates bypass domain methods

A SQL or JPQL statement updating status does not execute `order.confirm(...)`. It does not produce events merely because the class extends `AbstractAggregateRoot`.

A custom repository path must also be evaluated by its actual implementation. Do not rely on package or interface names to conclude every update publishes the same events.

### 10.4. Child entity events must be coordinated through the root

If a line item generates business information that needs publishing, the aggregate root must actively record or coordinate it by design. Do not assume the repository automatically traverses the entire object graph to collect event lists from all child entities.

### 10.5. Deleting by ID vs. deleting with an aggregate are different cases

If business rules require an order-cancelled event, execute the cancellation behavior per the domain contract and then use the appropriate persistence path. A delete method accepting only an ID does not express cancellation preconditions or required payload data.

Do not equate every data deletion operation with a business event carrying the same meaning.

## 11. Failures, retries, and event durability

A publication that fails partway through can leave uneven results: earlier listeners ran, later ones did not. Do not treat the pending list as a queue with per-consumer retries and acknowledgments.

If a transaction rolls back after normal publication already cleared the list, the Java object does not automatically restore its event list on rollback. When designing retries, reload business state and re-execute the command under an explicit policy, rather than assuming the old object still holds everything to replay.

`eventId` is data supporting identification, not a deduplication mechanism. In particular, re-executing a command may generate a different `eventId`; if idempotency is required at the business-request level, define a key and result storage for that level.

For reliable out-of-process communication, an outbox design typically splits into:

~~~text
Business transaction
    -> save aggregate changes
    -> save intent to send event into outbox

Separate sender
    -> read outbox
    -> send message
    -> update status, retry per policy
~~~

Atomicity between business changes and the outbox must be implemented with an appropriate transaction. `AbstractAggregateRoot` does not create an outbox table, persist an event log, or configure a broker.

An `AFTER_COMMIT` listener also does not guarantee resending after process termination. Choose guarantees based on requirements, rather than inferring reliable messaging infrastructure from the word "event".

## 12. Verifying domain behavior with a meaningful test

State transitions and payloads can be tested without starting Spring or a database. The test uses a test-only subclass to read pending events:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;

class PurchaseOrderTest {

    static class InspectableOrder extends PurchaseOrder {

        InspectableOrder(UUID id) {
            super(id);
        }

        List<Object> pendingEvents() {
            return List.copyOf(domainEvents());
        }
    }

    @Test
    void confirmationRegistersSnapshotAndRejectsSecondConfirmation() {
        UUID orderId = UUID.randomUUID();
        Instant at = Instant.parse("2026-01-15T09:00:00Z");
        InspectableOrder order =
                new InspectableOrder(orderId);

        order.confirm(at);

        assertEquals(
                PurchaseOrderStatus.CONFIRMED,
                order.getStatus());
        assertEquals(1, order.pendingEvents().size());

        PurchaseOrderConfirmed event = assertInstanceOf(
                PurchaseOrderConfirmed.class,
                order.pendingEvents().get(0));

        assertNotNull(event.eventId());
        assertEquals(orderId, event.orderId());
        assertEquals(at, event.occurredAt());

        assertThrows(
                IllegalStateException.class,
                () -> order.confirm(at.plusSeconds(1)));

        assertEquals(1, order.pendingEvents().size());
    }
}
~~~

This test verifies a business rule, snapshot data, and that no event is added when the second command is rejected. It does not prove the repository publishes events, listeners are registered, or the transaction commits successfully.

The inspection subclass is strictly for plain Java tests; there is no need to turn it into an application JPA entity.

## 13. Testing repository integration separately

Use a real Spring-proxied repository along with an event-capturing listener in the test environment.

| Scenario | What to verify |
| --- | --- |
| Calling `confirm` only on a plain Java object | Event is pending; no repository publication yet |
| Saving an aggregate with events | Appropriate listener receives the expected payload |
| Saving the same object again after normal publication, with no new behavior | Old list is not re-published |
| Behavior is rejected | No new confirmation event is produced |
| Outer service transaction commits | `AFTER_COMMIT` listener runs according to phase |
| Outer service transaction rolls back | `AFTER_COMMIT` listener does not run |
| Updating status with a direct query | Do not assume `confirm` events are published |
| Saving different aggregates | Payloads retain each aggregate's respective ID |

A mock repository only confirms that the service called `save`; it does not replace actual publication infrastructure.

In Spring TestContext, transactional tests typically roll back by default. To test `AFTER_COMMIT`, explicitly complete the transaction with a commit—such as via `TestTransaction`—before verifying post-commit results. See [Spring Framework: Testing Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

When a test listener holds a list of recorded events, clear recorded data between tests. If asynchronous processing is involved, use conditional waiting with appropriate timeouts; returning from `save` does not mean asynchronous work has finished.

## 14. Practice exercise

Complete the order confirmation flow:

1. Create an immutable payload with event ID, order ID, and business timestamp.
2. Have the root extend `AbstractAggregateRoot` with the proper type parameter.
3. Place validation, state transition, and event registration in the same business method.
4. Orchestrate loading, executing behavior, and saving via the repository in the service.
5. Observe regular listeners and post-commit listeners separately.
6. Test one valid state transition and one rejected transition.
7. Test a second save without new behavior to understand list cleanup.
8. Explain how to handle delivering the event durably to another system.

The exercise succeeds when you can distinguish **pending events on the object**, **publication through the repository**, **transaction outcome**, and **consumer guarantees**, while identifying which component is responsible for each step.