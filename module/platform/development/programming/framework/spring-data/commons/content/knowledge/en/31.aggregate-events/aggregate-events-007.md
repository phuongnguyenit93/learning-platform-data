# Distinguishing Domain Events, Lifecycle Events, and Callbacks

## 1. One order confirmation involves several kinds of notifications

A sales application has a `confirm()` behavior to confirm an order. Then the application saves the order to the database. Within that same flow, you may encounter three names:

- `OrderConfirmed`: the order has been confirmed according to business rules.
- `AfterSaveEvent<Order>`: the persistence infrastructure just passed through an entity-saving step.
- `BeforeConvertCallback<Order>`: an extension point where the framework invokes code to prepare the entity before converting it to the storage representation.

These three names answer different questions. If you use the post-save notification to send confirmation emails, updating a note might send the email again even though the user never re-confirmed the order.

This lesson belongs to the **Aggregate Events** chapter of the **SPRING_DATA_COMMONS** module. The goal is to choose the right place for business meaning, persistence lifecycle notifications, and entity interception hooks, while understanding the limits of each mechanism with transactions or asynchronous processing.

## 2. Distinguishing by meaning and by invocation mechanism

Domain events are categorized by **business meaning**. Lifecycle events are categorized by **persistence lifecycle step**. Callbacks describe **how the framework invokes an extension point**. Thus, these are not three mutually exclusive concepts: a lifecycle callback is also a callback, and an event listener method is also invoked by the framework.

In this lesson, when saying **EntityCallback**, we refer specifically to Spring Data's extension-point API, rather than using the word callback to lump together every framework-invoked method.

| Criterion | Aggregate domain event | Store lifecycle event | Spring Data EntityCallback |
| --- | --- | --- | --- |
| Primary question | What happened in the business domain? | Which persistence step is the infrastructure at? | At which checkpoint should the entity be inspected or prepared? |
| Example | `OrderConfirmed` | MongoDB `AfterSaveEvent<Order>` | MongoDB `BeforeConvertCallback<Order>` |
| Where meaning is defined | Application's model and rules | Storage module | Module's callback contract |
| Data of interest in examples | Event ID, order ID, confirmation timestamp | Entity and save operation details | Entity being processed, collection, and related data |
| Role of return value | Payload notifying recipients | Listener does not return a replacement entity via the event contract | Can return the entity used in the next step |
| What cannot be inferred from the name alone | That the transaction committed | That a specific business change occurred | That a business event should be published |

The following sections use real APIs to clarify this table. Do not choose a mechanism merely because a class or annotation contains `Event`, `Before`, or `After`.

## 3. Domain events: describing something meaningful to the business

`OrderConfirmed` should be created because an order transitioned to confirmed status. It should not be created just because a mapper converted an object to a document or because a save operation was called.

An illustrative payload:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        String orderId,
        Instant occurredAt) {
}
```

In this design:

- `eventId` identifies the event occurrence.
- `orderId` lets recipients identify the related aggregate.
- `occurredAt` is when the confirmation behavior was recorded by the application.

The payload does not contain `MongoTemplate`, the collection name, or the entire persistence context. Recipients can understand the meaning of confirming an order without knowing which database is used.

Spring Data Commons supports retrieving events from a `@DomainEvents` method on the aggregate and clearing them after publication via `@AfterDomainEventPublication`. The event-providing method takes no arguments and can return a single event or a collection. The mechanism is triggered through supported repository calls such as `save` and `saveAll`. [Spring Data Commons: Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html).

Distinguish **recording time** from **publication time**: a domain method can add an event to the list before the repository performs the save. An event sitting in the pending list does not by itself prove data was written successfully.

## 4. Lifecycle events: notifying about a persistence step

Spring Data MongoDB has notifications such as before conversion, before save, after save, and after converting from a document back to an entity. They are processed through the application event infrastructure, for instance by a listener extending `AbstractMongoEventListener`. This information is tied to the mapping and persistence flow. [Spring Data MongoDB: Lifecycle Events](https://docs.spring.io/spring-data/mongodb/reference/mongodb/lifecycle-events.html).

For example, `AfterSaveEvent<Order>` indicates a save step happened in the corresponding MongoDB flow. From that notification, you do not know whether the business cause was:

- Creating a draft order.
- Confirming the order.
- Updating the shipping address.
- Updating a technical field on the document.

A technical event name does not provide enough information to distinguish those four actions. If a listener sees `confirmed=true` on the entity and always emits `OrderConfirmed`, it still has not proven the status transitioned from unconfirmed to confirmed during this save.

Lifecycle events are useful when you need to observe persistence activity or integrate with infrastructure at a specific step. In this lesson's example, the after-save listener only logs technical diagnostics; confirmation behavior remains inside the aggregate.

Do not assume every child object gets the same notifications as the root. MongoDB documentation describes lifecycle events primarily for roots and states separate rules for document references. When dealing with embedded structures, check the scope actually supported by the module. [Spring Data MongoDB: Lifecycle Events](https://docs.spring.io/spring-data/mongodb/reference/mongodb/lifecycle-events.html).

## 5. EntityCallback: a step in the entity processing pipeline

Entity callbacks provide ordered checkpoints in the processing pipeline and can return a modified entity. Synchronous and reactive APIs are separated; concrete callbacks are typically defined by each module. This is the mechanism recommended by Commons documentation for modifying entities, especially when replacing immutable instances. [Spring Data Commons: Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html).

For example, MongoDB's `BeforeConvertCallback<T>` receives the entity along with the collection name and returns the entity for conversion. [BeforeConvertCallback API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/BeforeConvertCallback.html).

Such a callback can be suitable for applying default technical values required by mapping. It must return the object to be used in the next step. With immutable entities, creating a new object and returning the old one discards the newly computed changes.

The checkpoint also determines what data can still be mutated. In MongoDB's `BeforeSaveCallback`, the entity has already been converted into a `Document`; modifying persistent data at this stage requires inspecting the document, rather than expecting entity field edits to be re-converted. To modify persistent properties before conversion, use an appropriate checkpoint like `BeforeConvertCallback`. [BeforeSaveCallback API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/BeforeSaveCallback.html).

This is why you should not treat every callback starting with `Before` as equivalent. Read the signature and pipeline position in the exact module's docs.

## 6. Complete example with three separate responsibilities

The examples use Java 17 and a compatible version of synchronous Spring Data MongoDB. Place each public type in its own Java file under the `example.events` package; the snippets omit the package line. The application needs MongoDB connection configuration, repository scanning, and component scanning for the illustrative beans.

### 6.1. Aggregate recording confirmation

To reduce queue-management boilerplate, the example uses `AbstractAggregateRoot`, a convenience class providing `registerEvent`, the event provider method, and the cleanup mechanism. [AbstractAggregateRoot API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/AbstractAggregateRoot.html).

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.domain.AbstractAggregateRoot;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("orders")
public class Order extends AbstractAggregateRoot<Order> {

    @Id
    private String id;

    private boolean confirmed;

    private int storageSchemaVersion;

    @Version
    private Long version;

    protected Order() {
    }

    public static Order draft(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        Order order = new Order();
        order.id = orderId;
        return order;
    }

    public void confirm(Instant occurredAt) {
        Objects.requireNonNull(occurredAt, "occurredAt is required");
        if (confirmed) {
            return;
        }

        confirmed = true;
        registerEvent(new OrderConfirmed(
                UUID.randomUUID(), id, occurredAt));
    }

    void initializeStorageSchemaVersion() {
        if (storageSchemaVersion == 0) {
            storageSchemaVersion = 1;
        }
    }

    int pendingEventCount() {
        return domainEvents().size();
    }

    public String getId() {
        return id;
    }

    public boolean isConfirmed() {
        return confirmed;
    }

    public int getStorageSchemaVersion() {
        return storageSchemaVersion;
    }
}
```

`confirm()` is where this example decides to raise `OrderConfirmed`. `initializeStorageSchemaVersion()` only prepares a technical value for the document; it does not confirm the order and adds no domain event.

`pendingEventCount()` is a helper method to observe state in the practice exercise. An application should not use queue size as business state or proof of transaction success.

### 6.2. Callback preparing data before conversion

```java
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public class OrderStorageDefaults implements BeforeConvertCallback<Order> {

    @Override
    public Order onBeforeConvert(Order entity, String collection) {
        entity.initializeStorageSchemaVersion();
        return entity;
    }
}
```

This is a synchronous callback for synchronous MongoDB APIs. The bean is registered by the application so infrastructure discovers it; writing a class implementing the interface without including it in proper configuration does not prove the callback will run.

If switching to reactive repositories, choose the corresponding reactive callback and keep mutations inside the executed publisher. Never use `block()` to force a synchronous callback into a reactive chain.

### 6.3. Listener observing lifecycle events

```java
import org.springframework.data.mongodb.core.mapping.event.AbstractMongoEventListener;
import org.springframework.data.mongodb.core.mapping.event.AfterSaveEvent;
import org.springframework.stereotype.Component;

@Component
public class OrderPersistenceObserver extends AbstractMongoEventListener<Order> {

    private static final System.Logger LOGGER =
            System.getLogger(OrderPersistenceObserver.class.getName());

    @Override
    public void onAfterSave(AfterSaveEvent<Order> event) {
        LOGGER.log(System.Logger.Level.INFO,
                "Persistence after-save: orderId={0}",
                event.getSource().getId());
    }
}
```

This listener notifies about persistence. It does not send confirmation emails and does not infer business behavior merely from the entity being saved.

### 6.4. Listener receiving domain events

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConfirmationObserver {

    private static final System.Logger LOGGER =
            System.getLogger(OrderConfirmationObserver.class.getName());

    @EventListener
    public void on(OrderConfirmed event) {
        LOGGER.log(System.Logger.Level.INFO,
                "Domain confirmation: eventId={0}, orderId={1}",
                event.eventId(), event.orderId());
    }
}
```

The payload is a plain record; it does not need to extend `ApplicationEvent`. Spring supports publishing arbitrary objects and wraps payloads when necessary. However, the publisher contract only describes handing off to the multicaster; it does not automatically commit to listener type or execution timing. [ApplicationEventPublisher API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/ApplicationEventPublisher.html).

### 6.5. Saving multiple times to see the difference

```java
import org.springframework.data.repository.CrudRepository;

public interface OrderRepository extends CrudRepository<Order, String> {
}
```

With `repository` as a configured bean:

```java
Order draft = repository.save(Order.draft("order-42"));

draft.confirm(Instant.parse("2026-02-10T09:30:00Z"));
Order confirmed = repository.save(draft);

Order savedAgain = repository.save(confirmed);
```

In the illustrative configuration with lifecycle notifications enabled and a successful run, the expectations are:

| Operation | New domain meaning | Persistence work |
| --- | --- | --- |
| Save draft | No `OrderConfirmed` yet | Callback prepares schema version; observer sees the save |
| Call `confirm()` then save | One `OrderConfirmed` | Infrastructure still performs corresponding save steps |
| Save the already processed instance again | No new confirmation | Another save does not become another confirmation |

The sample's behavior does not mean every system must silently ignore a second confirmation call. That is a rule chosen by the illustrative app; a real model might reject or handle repeated commands per its own contract.

## 7. Viewing a processing flow without mixing milestones

With the synchronous repository sample, the happy path can be pictured via this simplified diagram:

```text
Domain behavior
  -> change state and record OrderConfirmed

repository.save(...)
  -> pre-conversion and pre-write checkpoints
     -> corresponding lifecycle notifications and entity callbacks
  -> write data
  -> post-write checkpoints
  -> repository mechanism publishes pending domain events
  -> aggregate mechanism clears event list
```

The reference source code for the domain events mechanism invokes the repository operation first and then publishes events from the aggregate argument. This detail should be checked against your project's version, especially when custom repositories or callbacks return a different instance. [EventPublishingRepositoryProxyPostProcessor source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/repository/core/support/EventPublishingRepositoryProxyPostProcessor.java).

This diagram does not specify transaction commit placement and does not describe completion order for asynchronous listeners. When an instance is replaced between steps, inspect separately which object is used for persistence, which object is returned, and which object holds the domain event queue.

EntityCallback documentation also distinguishes publishing store events from executing callbacks in the chain. If an event listener is configured to run on another thread, event publication timing does not mean the listener finished before the next step. [Spring Data Commons: Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html).

## 8. Choosing the location by the responsibility to fulfill

Start from the business or technical question that needs solving:

| Need | Suitable place to start designing |
| --- | --- |
| Check whether an order may be confirmed | Domain behavior and application rules |
| Record that an order was just confirmed | Domain event raised from a valid transition |
| Prepare technical values before mapping | Entity callback at the appropriate checkpoint |
| Observe save or load counts | Lifecycle observer or suitable persistence observability tool |
| Clear domain event queue after publication | `@AfterDomainEventPublication` mechanism or support class in use |
| React only after successful commit | Transaction-bound listener and corresponding transaction setup |

Do not place order-confirmation authorization checks inside an after-save observer simply because the observer receives the entity. By then, the domain may already have been mutated before the observer saw it.

Nor should you call `confirm()` from a generic pre-save callback. The callback can be triggered by other save flows, such as data imports or metadata fixes; preparing persistence is not evidence that the user requested confirmation.

A useful self-check: if MongoDB were replaced with another store, would the order confirmation rule still hold? If yes, that rule belongs in the domain model or application layer rather than depending on a MongoDB callback name.

## 9. After-save events do not automatically mean after-commit

MongoDB's `AfterSaveCallback` is a checkpoint after saving a document; that name describes a persistence step, not the outcome of an outer transaction wrapping the call. [AfterSaveCallback API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/AfterSaveCallback.html).

`@TransactionalEventListener` binds a listener to a transaction phase, defaulting to `AFTER_COMMIT`. When no matching transaction is active, the listener does not run by default; `fallbackExecution` can change that policy. [Spring Framework: Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

Suppose the application has a properly configured outer transaction:

```text
Begin outer transaction
  -> confirm()
  -> save and persistence hooks
  -> publish OrderConfirmed
  -> service continues processing
Commit or rollback outer transaction
```

In this flow, seeing an after-save log or a regular listener receiving `OrderConfirmed` is not enough to conclude the outer transaction committed. If a task must run only after commit, use the appropriate contract and verify that the event is published inside a transaction the listener can participate in.

The MongoDB examples in section 6 do not automatically create an outer transaction. Simply changing a listener annotation to `@TransactionalEventListener` without suitable transaction infrastructure may leave learners wondering why the listener never runs.

For tasks sending data to another system, explicitly define durability, retry, and deduplication requirements. An in-memory callback or application event does not provide proof that the external side received it successfully.

## 10. Each module's capabilities must be checked separately

### 10.1. Commons defines the abstraction, modules define checkpoints

There is no single universal `BeforeSaveCallback` signature used unchanged across all stores. Packages, parameters, and data can vary per module. When importing an interface, check whether it belongs to MongoDB, Relational, or another API.

For Spring Data JDBC, documentation describes lifecycle events for aggregate roots and callbacks following the sequence of turning an aggregate into a SQL plan and executing it. Before-conversion and before-save checkpoints have distinct meanings; do not turn one store's ID-assignment point into a universal rule for another store. [Spring Data JDBC: Lifecycle Events](https://docs.spring.io/spring-data/relational/reference/jdbc/events.html).

### 10.2. JPA callbacks are a different contract system

Jakarta Persistence defines lifecycle callbacks such as `@PrePersist`, `@PostPersist`, `@PreUpdate`, and `@PostLoad`, invoked by the persistence provider under JPA rules. Methods can live on the entity or an entity listener with the corresponding signature. [Jakarta Persistence: Lifecycle Callback Methods](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2#lifecycle-callback-methods).

Do not equate `@PrePersist` with a bean implementing MongoDB's `BeforeConvertCallback`. Both are lifecycle hooks, but they belong to two different mapping systems and two different invocation contracts. A JPA annotation also does not automatically create a Spring application event with a business payload.

### 10.3. Repository proxies differ from direct write paths

Commons' domain events documentation lists repository operations accepting aggregates; `deleteById` does not share the same mechanism because implementations can delete without loading the aggregate. [Spring Data Commons: Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html).

If using templates, raw drivers, update queries, or bulk operations, inspect each execution path. A path having persistence callbacks does not prove it also publishes the `@DomainEvents` list via repository proxies. Conversely, manually publishing a domain event does not trigger the full entity-saving lifecycle.

## 11. Testing to distinguish meaning and trigger points

### 11.1. Testing domain logic without a database

The JUnit Jupiter test below belongs in the same package as the illustrative classes:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import org.junit.jupiter.api.Test;

public class OrderEventMeaningTest {

    @Test
    void confirmationCreatesOneBusinessEvent() {
        Order order = Order.draft("order-42");
        Instant time = Instant.parse("2026-02-10T09:30:00Z");

        order.confirm(time);
        order.confirm(time);

        assertTrue(order.isConfirmed());
        assertEquals(1, order.pendingEventCount());
    }

    @Test
    void storagePreparationDoesNotConfirmTheOrder() {
        Order order = Order.draft("order-42");
        var callback = new OrderStorageDefaults();

        Order result = callback.onBeforeConvert(order, "orders");

        assertFalse(result.isConfirmed());
        assertEquals(1, result.getStorageSchemaVersion());
        assertEquals(0, result.pendingEventCount());
    }
}
```

The second test calls the callback directly to verify the code's responsibility. It does not prove Spring registered the callback or that the repository actually invokes it at the expected checkpoint.

### 11.2. Integration testing through the real API

In a test application with a real store and components, also verify:

| Scenario | What to observe |
| --- | --- |
| Save draft order | Persistence preparation runs, no domain confirmation yet |
| Confirm then save | Domain listener receives the expected event ID and order ID |
| Save again after successful pass | Persistence may proceed, old domain event is not re-published from queue |
| Re-read document | Schema version was persisted, not just mutated in memory |
| Using a callback returning a new instance | Instance used in subsequent steps contains desired changes |
| Callback or listener throws an error | Check thrown error and actual transaction outcome |
| Outer transaction rolls back | Distinguish regular listeners from post-commit listeners |
| Listener runs asynchronously | Do not infer completion order solely from event publication logs |
| Write via template or direct API | Identify which mechanism is actually invoked |

The test examples in this lesson are practice guides, not reports executed against a project. When investigating discrepancies, record the module, version, write API, listener type, and transaction configuration rather than only the entity name.

## 12. Classification and application exercise

For each requirement below, choose where to implement it and explain the required input data:

1. Reject confirming an order that does not meet business conditions.
2. Record a valid confirmation using an event with its own ID.
3. Populate a document schema version before conversion.
4. Log after a save pass to aid persistence diagnostics.
5. Execute a reaction only when the transaction containing the change has committed.

Then run the draft-save, confirm, and re-save flow from section 6. Compare business logs with persistence logs: one confirmation behavior may coincide with multiple technical checkpoints, while a save operation may produce no new confirmation event.

A clear solution identifies the business meaning, trigger point, data instance used, and transaction boundary. Once those four things are clear, domain events, lifecycle events, and callbacks can work together without being arbitrarily substituted for one another.