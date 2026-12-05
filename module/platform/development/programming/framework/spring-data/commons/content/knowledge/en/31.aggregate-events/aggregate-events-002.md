# @DomainEvents and Event Provider Methods

## Objectives and scope

In Spring Data Commons, `@DomainEvents` marks a method on an aggregate root to supply business events awaiting publication. Repository infrastructure that supports aggregate events invokes this method at appropriate integration points, then passes the events to Spring's application event mechanism.

This annotation connects aggregate behavior with repository infrastructure. It does not automatically track every property change, persist event history to the database, or send messages to Kafka, RabbitMQ, or an external system.

After this lesson, you should be able to:

- Write a parameterless `@DomainEvents` method returning a single event or a collection of events.
- Distinguish recording events inside an aggregate from publishing events through a repository.
- Clear provided events using `@AfterDomainEventPublication`.
- Identify the limits of this mechanism regarding transactions, listeners, direct write operations, and specific store types.

The main examples use synchronous Spring Data JPA repositories to provide a concrete execution path. The annotation contract belongs to Commons; entity mapping, transactions, and repository integration capabilities still depend on the store module. Examples use Java with record support and the `jakarta.persistence` namespace.

## 1. Events belong to aggregate behavior

An aggregate root is the control point for business changes within an aggregate. A domain event represents something with business meaning that happened within the scope of that behavior.

For example:

- `OrderSubmitted`: the order has been submitted for processing.
- `OrderCancelled`: the order has been cancelled according to business rules.
- `ShippingAddressChanged`: the shipping address has changed.

Event names should express a fact that occurred, not a request to execute something. `SubmitOrder` is a better name for a command; `OrderSubmitted` is a better name for an event.

An event is also not synonymous with a `save()` call. A save might emit no business events at all, or it might emit multiple events previously recorded by the aggregate.

```text
Application invokes business behavior
    -> aggregate validates invariants
    -> aggregate changes state
    -> aggregate records event in memory
    -> application calls a supported repository
    -> repository retrieves events via @DomainEvents
    -> Spring publishes application events
```

The past tense in a domain event's name reflects the aggregate's business decision. It does not by itself prove that the transaction has committed or that an external system has received the event.

## 2. Contract of a @DomainEvents method

The annotation to use is:

```java
import org.springframework.data.domain.DomainEvents;
```

Place the annotation on a method of the aggregate root. That method:

1. Takes no parameters.
2. Returns a single event object or a collection of event objects.
3. Supplies events that were already recorded, rather than generating a new event every time the framework reads it.
4. Should not perform I/O, call other repositories, or mutate business state.

Common form:

```java
@DomainEvents
public Collection<Object> domainEvents() {
    return List.copyOf(pendingEvents);
}
```

`pendingEvents` is the aggregate's in-memory buffer, not something created automatically by the annotation. `List.copyOf(...)` returns an unmodifiable snapshot through the returned collection.

Event objects can be POJOs or records; they are not required to extend `ApplicationEvent`.

| Design choice | Meaning |
|---|---|
| Return a single event object | Suitable when there is exactly one event to supply |
| Return `Collection<EventType>` or `Collection<Object>` | Suitable for zero, one, or many pending events |
| Return an empty collection | No events to publish |
| Create a new event inside the provider | Risks emitting events that do not correspond to new behavior |
| Return `Stream`, `Mono`, or `Flux` | Not a contract for Commons to automatically expand into domain events |

There should be one `@DomainEvents` entry-point method per aggregate root. Do not declare multiple methods and expect the framework to merge results in a business order.

Choosing an empty collection when there are no events makes the contract clearer than returning `null`. Do not put `null` elements into the collection.

## 3. Designing event payloads

Example of an order event:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderSubmitted(
        UUID eventId,
        UUID orderId,
        String customerId,
        BigDecimal total,
        Instant occurredAt
) {
}
```

The fields serve different responsibilities:

| Field | Purpose |
|---|---|
| `eventId` | Identifies a specific event instance; useful when designing duplicate handling |
| `orderId` | Correlates the event with the originating aggregate |
| `customerId` | Business data needed by consumers |
| `total` | Snapshot of the value at the time the behavior occurred |
| `occurredAt` | Business timestamp when the event was recorded |

Do not pass the entire JPA entity into the event just so listeners can read everything later. A listener may run after commit, when state has already changed or when lazy properties are no longer accessible.

All payload components in the example are immutable value types. If the payload contains a `List`, `Map`, or mutable object, create an appropriate copy or immutable representation. A record does not automatically make nested objects immutable.

`eventId` does not automatically create an exactly-once processing guarantee. Consumers or a durable storage mechanism must still implement an idempotency policy if the business requires it.

## 4. Example of an aggregate managing its own events

The example below uses a JPA entity to illustrate both business state and the event buffer together. Each code block declaring its own public type is meant as a separate source unit in the application.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import jakarta.persistence.Version;

import org.springframework.data.domain.AfterDomainEventPublication;
import org.springframework.data.domain.DomainEvents;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    public enum Status {
        DRAFT, SUBMITTED
    }

    @Id
    private UUID id;

    @Version
    private Long version;

    private String customerId;

    private BigDecimal total;

    @Enumerated(EnumType.STRING)
    private Status status;

    @Transient
    private final List<Object> pendingEvents = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String customerId, BigDecimal total) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Customer is required");
        }
        if (total == null || total.signum() <= 0) {
            throw new IllegalArgumentException("Total must be positive");
        }

        this.id = UUID.randomUUID();
        this.customerId = customerId;
        this.total = total;
        this.status = Status.DRAFT;
    }

    public void submit(Instant occurredAt) {
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (status != Status.DRAFT) {
            throw new IllegalStateException("Only a draft can be submitted");
        }

        status = Status.SUBMITTED;

        pendingEvents.add(new OrderSubmitted(
                UUID.randomUUID(),
                id,
                customerId,
                total,
                occurredAt
        ));
    }

    @DomainEvents
    public Collection<Object> domainEvents() {
        return List.copyOf(pendingEvents);
    }

    @AfterDomainEventPublication
    public void clearDomainEvents() {
        pendingEvents.clear();
    }

    public UUID getId() {
        return id;
    }
}
```

### 4.1. Why is the event created inside submit()?

`submit()` knows that business conditions have been validated and the status has transitioned from `DRAFT` to `SUBMITTED`. It has the full context needed to record `OrderSubmitted`.

The `domainEvents()` provider only reads what was already recorded. If the framework or a test calls the provider twice before cleanup, both calls must reflect the same pending events rather than generating another `eventId` or changing `occurredAt`.

If business conditions are invalid, the method throws an exception before adding the event. Never record a success event before checking conditions that might fail.

### 4.2. Why is pendingEvents transient?

This buffer serves event publication in the current process. In the JPA example, `jakarta.persistence.Transient` excludes it from the entity's persistence mapping.

For MongoDB, JDBC, or other stores, use that module's corresponding mapping exclusion mechanism. Do not copy JPA annotations onto a document and assume they are handled the same way.

Excluding it from mapping also means: reloading the entity from the database does not restore events that were once in the buffer. This is not an event store.

### 4.3. Why is the ID assigned up front?

The event needs a stable `orderId` at the exact moment `submit()` builds the payload. The example assigns a UUID in the constructor, so it does not have to wait for the database to generate an ID.

`@Version Long version` also helps Spring Data JPA detect newness via version metadata when the version has not yet been assigned. This is part of the example's mapping choices, not a requirement of `@DomainEvents`.

If a project uses database-generated IDs, you must explicitly design when events are created. An immutable event that captured `orderId = null` will not automatically update to the newly assigned ID after saving.

## 5. @AfterDomainEventPublication clears the buffer, not confirms commit

The cleanup annotation belongs to the same package as `@DomainEvents`:

```java
import org.springframework.data.domain.AfterDomainEventPublication;
```

The cleanup method typically takes no parameters, returns `void`, and only clears the events that were supplied:

```java
@AfterDomainEventPublication
public void clearDomainEvents() {
    pendingEvents.clear();
}
```

The roles of the two annotations must be kept distinct:

| Annotation | Responsibility |
|---|---|
| `@DomainEvents` | Supplies the pending event objects |
| `@AfterDomainEventPublication` | Clears the buffer after the repository infrastructure's event publication step |

Do not clear the buffer directly inside the provider:

```java
// Design to avoid.
@DomainEvents
public Collection<Object> domainEvents() {
    var snapshot = List.copyOf(pendingEvents);
    pendingEvents.clear();
    return snapshot;
}
```

The design above mixes reading with consuming. A single call to inspect the contents already wipes the events from the aggregate before the designated cleanup step.

Conversely, without an appropriate cleanup method, events remaining in the buffer can be supplied again on the next repository call on the same object.

The name `AfterDomainEventPublication` does not mean:

- The transaction has definitely committed.
- All asynchronous listeners have finished processing.
- An external broker has acknowledged the message.
- All side effects succeeded and executed exactly once.

With synchronous application event publishing, the publisher call may trigger listeners immediately on the current thread. With transactional or asynchronous listeners, actual execution may happen at a different time. Cleanup is not a durable delivery confirmation protocol.

## 6. Repositories connect aggregates to Spring application events

Repository for the example:

```java
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {
}
```

Application service example:

```java
import java.time.Clock;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final Clock clock;

    public OrderApplicationService(
            OrderRepository orders,
            Clock clock
    ) {
        this.orders = orders;
        this.clock = clock;
    }

    @Transactional
    public UUID submit(UUID orderId) {
        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Order not found"));

        order.submit(clock.instant());

        PurchaseOrder saved = orders.save(order);
        return saved.getId();
    }
}
```

The application needs to provide a `Clock` bean, such as `Clock.systemUTC()`, along with appropriate JPA configuration and schema. Injecting the clock into the service makes behavioral timestamps easier to control in tests.

In this example, the sequence matters:

1. Load the aggregate.
2. Execute behavior and record the event.
3. Call the repository through its Spring proxy.
4. Repository infrastructure retrieves and publishes the event.
5. The outer transaction completes according to execution outcome.

You do not need to register the aggregate as a Spring bean. Annotations on the aggregate are metadata inspected by the repository infrastructure; the aggregate itself is not an application service.

If `save()` returns a different object instance, the application should use the returned instance for subsequent operations as appropriate for the store. Also, do not assume the infrastructure will search for events on every copy of an entity: events must reside on the aggregate passed through the supported repository integration path.

## 7. Which operations trigger the provider?

In repository integrations that support aggregate events, `save(...)` and `saveAll(...)` are the typical hook points. Delete operations that accept the aggregate instance itself may also participate depending on what the module and version support.

The key point is that the infrastructure must have the aggregate instance in order to invoke its event-providing method.

| Operation | How to evaluate |
|---|---|
| Calling `order.submit(...)` | Records the event in memory; does not publish through the repository yet |
| Calling `save(order)` on a supported repository | Integration point to retrieve events from the aggregate |
| Calling `saveAll(orders)` | Events belong to each individual aggregate, not merged into one batch event |
| Deleting via an API that accepts the aggregate | Check specific API and store support; do not assume all overloads behave identically |
| Calling `deleteById(id)` | Do not rely on it to retrieve events from a previously loaded aggregate |
| Executing SQL or bulk queries | Does not automatically invoke each aggregate's provider |
| Writing via direct driver APIs | Does not go through this repository interceptor |

`deleteById(...)` is not a reliable hook for this mechanism because an implementation can delete by ID without having the aggregate instance in memory.

Even with a delete operation that accepts an aggregate, the business event must still be recorded by the aggregate. The repository does not invent `OrderCancelled` simply because it sees a delete call.

### Common pitfall with JPA dirty checking

In JPA, a managed entity can be updated when the transaction flushes even if the application does not call `save()` again. That does not mean the repository's aggregate-event publishing interceptor ran.

If a service only does:

```java
PurchaseOrder order = orders.findById(orderId).orElseThrow();
order.submit(clock.instant());
// The transaction may flush the entity's state.
// There is no save(order) call to go through this event-publishing hook.
```

the database may be updated while the event remains sitting in the object's buffer.

Therefore, if your design relies on aggregate events via repositories, standardize the command execution path and the repository call site. Do not infer "the database changed" means "`@DomainEvents` definitely ran".

## 8. Publishing events vs. post-commit handling are separate choices

A regular listener can be registered with `@EventListener`:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventObserver {

    private static final System.Logger LOG =
            System.getLogger(OrderEventObserver.class.getName());

    @EventListener
    public void on(OrderSubmitted event) {
        LOG.log(
                System.Logger.Level.INFO,
                "Observed OrderSubmitted: " + event.eventId()
        );
    }
}
```

With the standard multicaster configuration and no asynchronous processing, this listener runs in-process and typically on the publishing thread. The listener being invoked does not confirm that the outer transaction has committed.

If you only want to react after a successful commit, use a transactional listener:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class CommittedOrderObserver {

    private static final System.Logger LOG =
            System.getLogger(CommittedOrderObserver.class.getName());

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT
    )
    public void on(OrderSubmitted event) {
        LOG.log(
                System.Logger.Level.INFO,
                "Order committed: " + event.orderId()
        );
    }
}
```

The two listeners above illustrate two observation timings. If both are registered in the application, both may receive the event according to their conditions; they do not automatically replace each other.

Several important conditions:

- A transactional listener requires the event to be published within a suitable transaction context to register phase-based handling.
- Without a transaction, `@TransactionalEventListener` does not handle the event by default; `fallbackExecution` is an intentional option, not a way to enable after-commit semantics when there is no commit.
- Wrapping the application service in a transaction makes the example's transactional boundary explicit.
- An `AFTER_COMMIT` listener cannot undo an already committed transaction just because sending an email or making an HTTP call later fails.
- If a post-commit listener needs to write additional data, design the transaction for that operation explicitly; do not assume it still belongs to the transaction that just finished.

Adding `@Async` also does not turn application events into a durable queue. It also changes the execution thread, context propagation, and error observability.

## 9. Understanding failure and replay scenarios

The event buffer is in-memory object state. It does not carry full database transactional semantics.

| Scenario | Consequence to understand |
|---|---|
| Repository fails before the event publication step | Do not consider the event successfully published |
| Synchronous listener throws an exception | The repository call may fail; cleanup may not have run yet |
| Some listeners finish and another listener fails | Already executed side effects are not automatically rolled back together |
| Cleanup has run, then outer transaction rolls back | The object may have lost its event buffer even though data never committed |
| Transaction commits, then process stops before external processing | In-memory application events do not automatically recover missing work |
| Re-executing a command or replaying an event | Duplicate processing can occur; an idempotency policy is needed if required by business rules |

With an outer transaction and an exception propagated according to rollback rules, a synchronous listener failure can trigger a rollback. Do not rely on assuming every listener error in every phase can roll back written data.

Nor should you keep an aggregate instance that went through a failed transaction to arbitrarily retry it. Entity state, event buffer, and committed data may no longer be consistent. A retry strategy must explicitly specify reloading data and re-executing the command.

If a listener mutates the event buffer of the very aggregate being published, interpreting the event set becomes uncontrollable. Never use a listener callback to add events to the same list currently being read by the infrastructure. Follow-up business behavior should have clear command and transaction boundaries.

## 10. When events need to leave the process

`@DomainEvents` is suited for feeding aggregate events into Spring's application event infrastructure in supported applications.

If the requirement is "the order and the outbound notification data must be saved together reliably, and later retried to the broker", using only an aggregate buffer and a listener that sends messages directly is insufficient.

One design approach is the transactional outbox:

```text
Command handling transaction
    -> save aggregate state
    -> save outbox record in the same transaction
    -> commit

Separate relay
    -> read unprocessed outbox records
    -> send message
    -> manage status, retries, and deduplication
```

Outbox persistence and the shared transaction must be implemented explicitly. `@DomainEvents` does not create an outbox table, persist payloads, or coordinate a database transaction with a broker.

Similarly, event sourcing requires storing an event stream as the source of truth and rebuilding state according to a dedicated model. Annotating a method with `@DomainEvents` does not turn a regular entity into an event-sourced aggregate.

## 11. Provider designs to avoid

### 11.1. Regenerating events on every read

```java
// Does not tie the event to a new state transition.
@DomainEvents
public Object domainEvents() {
    return new OrderSubmitted(
            UUID.randomUUID(),
            id,
            customerId,
            total,
            Instant.now()
    );
}
```

Every time the provider is called, it creates a new event even without a new submit action. The fix is to record the event where the behavior happens and have the provider only return the buffer.

### 11.2. Letting clients mutate the internal collection

```java
// Callers can add, remove, or modify pending events.
@DomainEvents
public Collection<Object> domainEvents() {
    return pendingEvents;
}
```

An immutable snapshot protects the buffer from modification via the return value. However, a snapshot does not make the aggregate thread-safe. Aggregates and transactions must still be managed according to the application's execution model.

### 11.3. Running side effects inside the provider

A provider should not send emails, call payment APIs, or run queries just to "prepare the event". Doing so makes reading events slow, error-prone, or causes repeated side effects.

Payloads should be prepared from already available business data. Reacting to the event belongs to listeners or downstream handlers with clear responsibilities.

### 11.4. Treating save() as a commit guarantee

The provider may be invoked before the outer transaction finishes. If a regular listener sends a notification immediately, external systems may already receive it even if the transaction later rolls back.

Choose a transactional listener or a durable persistence design suited to the requirements. Do not change the meaning of `@DomainEvents` into a post-commit callback merely by renaming the method.

### 11.5. Relying on implicit processing order

A `List` reflects recording order within a single aggregate's buffer, but it does not establish a global business ordering across aggregates, listeners, or processes.

If ordering is part of the integration contract, model it explicitly—for example, using an appropriate sequence/version and a transport mechanism with matching guarantees.

## 12. Managing the buffer manually vs. using AbstractAggregateRoot

Commons provides `AbstractAggregateRoot<A>` as a convenience class for recording, supplying, and clearing events.

If you extend this class, business behavior can use `registerEvent(event)` instead of managing a list manually. The provider and cleanup hooks are already organized in the base class.

The choice depends on design trade-offs:

| Declaring provider and cleanup manually | Using `AbstractAggregateRoot` |
|---|---|
| Explicit control over buffer structure and methods | Reduces repetitive event-management code |
| Does not occupy the superclass slot | Requires accepting inheritance |
| Makes the two-annotation contract easy to learn directly | Uses the base class's helper methods |
| Must ensure the buffer is cleared properly | Still requires understanding repository and transaction limits |

Do not combine two independent buffers and register the same event in both. Do not add a second provider just to repeat events already supplied by the base class.

Regardless of the choice, events still need to be recorded by business behavior, and still do not automatically become durably stored data.

## 13. Verifying what actually needs testing

### 13.1. Testing aggregate behavior

At the pure object testing level:

1. Create a valid order.
2. Call `submit(T1)`.
3. Read the provider and verify there is exactly one `OrderSubmitted`.
4. Verify the payload contains the expected ID, total, and timestamp.
5. Read the provider again before cleanup; no new event or new timestamp appears.
6. Call cleanup; the provider returns an empty collection.
7. Invoke invalid behavior; no additional success event is recorded.

These tests verify buffer and business logic, not that Spring automatically published the event.

### 13.2. Testing repository integration

To verify that annotations and proxies work, use a real Spring-created repository inside an application context with an appropriate store.

A useful scenario:

- Create or load an aggregate.
- Invoke behavior to record an event.
- Save via the repository.
- Observe the event with a test listener.
- Verify cleanup on the aggregate that went through the publication path.
- Save again without new behavior and verify no new corresponding business event is emitted.

A mock repository that just returns an object does not reproduce the aggregate-event publishing interceptor. A test that only verifies `save()` was called is insufficient for this feature.

### 13.3. Testing transactions separately

For `AFTER_COMMIT` listeners, create an actual commit scenario. An integration test whose transaction automatically rolls back at the end does not prove that a post-commit listener works.

Distinguish between two scenarios:

| Scenario | Expectation |
|---|---|
| Event is published in a transaction and the transaction commits | After-commit listener processes according to registration |
| Event is published in a transaction and the transaction rolls back | Not processed as a successful commit |

If the system has out-of-process operations, test retry and duplicate-handling scenarios according to the designed mechanism. This is a requirement of the integration flow, not a built-in guarantee of the annotation.

## 14. Diagnosing missing events

| Symptom | Causes to examine | How to check |
|---|---|---|
| Behavior runs but listener is never called | Did not go through a repository point supporting event publication | Check the command path and `save` call |
| `@DomainEvents` is present but provider never runs | Wrong object, wrong signature, or write path lacks integration | Check annotation import, zero-arg method, and store module |
| Entity is updated but event is not published | Relied only on dirty checking, direct SQL, or bulk queries | Identify the actual write API used |
| Provider returns events but no consumer receives them | Listener not registered or payload type mismatch | Check listener bean and parameter type |
| After-commit listener does not run | No suitable transaction or transaction rolled back | Check transaction context and phase |
| Saving a second time emits the same event again | Buffer was not cleaned up or previous flow failed | Check `@AfterDomainEventPublication` and object state |
| Event contains a null ID | Payload was created before ID assignment | Design ID generation and payload capture timing |
| Only fails when switching stores or to reactive | Overgeneralized one module's integration capabilities | Check target store's support and execution model |
| Listener reads stale/wrong state or hits lazy loading error | Event carries live entity instead of needed facts | Use value payloads and appropriate snapshots |

For reactive repositories, do not assume the annotation automatically expands publishers or preserves all traits of the synchronous JPA example. Check the specific integration of your module and version, as well as subscription timing and transaction context. Commons provides the shared abstraction; each store only has the capabilities its implementation actually integrates.

## 15. Practice exercise

Build an order submission command with a clearly chosen store:

1. Declare an immutable event containing event ID, order ID, and business timestamp.
2. Have the aggregate record the event only after validation passes.
3. Write a zero-argument `@DomainEvents` provider returning a snapshot collection.
4. Write cleanup using `@AfterDomainEventPublication`.
5. Call the repository along a command path with an explicit transaction.
6. Observe the difference between a regular listener and a post-commit listener.
7. Trigger a rollback after saving and explain why an in-memory buffer is not a durable transactional queue.
8. Try updating through a direct write path and explain why you cannot assume the provider is called.

The core flow to explain is: **aggregate records events → provider method returns pending events → supported repository publishes them → cleanup clears the buffer**. Data persistence, commit timing, and reliability when sending events externally must be designed alongside that mechanism.