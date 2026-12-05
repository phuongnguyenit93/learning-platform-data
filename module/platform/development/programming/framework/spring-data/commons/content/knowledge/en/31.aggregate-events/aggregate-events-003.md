# @AfterDomainEventPublication and Clearing the Event List After Publication

## 1. Why does an aggregate need to clear its event list?

An order transitions from draft to confirmed and records an `OrderConfirmed` event. When the application saves the order through a repository, the infrastructure publishes that event to listeners. If the order instance keeps the event in its pending list, a subsequent save can publish the exact same event again even though no new confirmation occurred.

`@AfterDomainEventPublication` marks a method on the aggregate to be called after the aggregate's events have been published. One direct purpose is to clear the list of already published events. [AfterDomainEventPublication API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/AfterDomainEventPublication.html).

This lesson belongs to the **Aggregate Events** chapter of the **SPRING_DATA_COMMONS** module. The focus is the lifecycle of the pending list inside an aggregate instance: recording, supplying to the infrastructure, publishing, and clearing. After this lesson, you should be able to distinguish clearing the list from transaction commit, listener execution, and storing event history.

Desired flow:

```text
Confirm order
  -> pendingEvents = [OrderConfirmed]
First save
  -> publish OrderConfirmed
  -> clear pendingEvents
Second save, with no new business changes
  -> do not re-publish OrderConfirmed from the old list
```

## 2. How do the two annotations work together?

`@DomainEvents` is placed on a zero-argument method returning a single event or a collection of events. `@AfterDomainEventPublication` is placed on a method invoked after the publication pass to perform tasks such as clearing the list. These are two extension points on the aggregate root. [Spring Data Commons: Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html).

A clear design uses two separate methods:

```java
@DomainEvents
Collection<Object> domainEvents() {
    return List.copyOf(pendingEvents);
}

@AfterDomainEventPublication
void clearPendingEvents() {
    pendingEvents.clear();
}
```

In this design:

- `domainEvents()` only provides a snapshot of pending events.
- `clearPendingEvents()` mutates the queue after the publication pass.
- The callback does not take events or a transaction as parameters.
- The callback does not need to return a new aggregate; clearing affects the list held by the instance.

Place the callback inside the aggregate that manages the list. Do not move the annotation onto a Spring listener and expect the infrastructure to find and clear the aggregate's list from that listener.

Keep one event provider method and one explicit cleanup method per aggregate design, avoiding multiple callbacks with the same responsibility or relying on method scanning order.

## 3. Complete example: an order with an in-memory queue

The example uses Java 17 and a compatible version of synchronous Spring Data MongoDB. Each public type belongs in its own Java file under the `example.orders` package; the snippets omit the package declaration. The application needs MongoDB connection configuration, repository scanning, and listener registration when practicing.

### 3.1. Event containing data independent of the list

```java
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        String orderId,
        Instant occurredAt) {
}
```

The event contains its own ID, the order ID, and the business timestamp. It holds no reference to the entire aggregate or to `pendingEvents`. Once the queue is cleared, the values inside the event still retain their meaning for consumers.

The event ID in this example is created when the business change happens. Do not generate a new ID every time `domainEvents()` is called, because reading the queue is not a new business event.

### 3.2. Aggregate managing its own pending list

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.annotation.Version;
import org.springframework.data.domain.AfterDomainEventPublication;
import org.springframework.data.domain.DomainEvents;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("orders")
public class Order {

    @Id
    private String id;

    private boolean confirmed;

    @Version
    private Long version;

    @Transient
    private final List<Object> pendingEvents = new ArrayList<>();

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
        pendingEvents.add(new OrderConfirmed(
                UUID.randomUUID(), id, occurredAt));
    }

    @DomainEvents
    Collection<Object> domainEvents() {
        return List.copyOf(pendingEvents);
    }

    @AfterDomainEventPublication
    void clearPendingEvents() {
        pendingEvents.clear();
    }

    public String getId() {
        return id;
    }

    public boolean isConfirmed() {
        return confirmed;
    }
}
```

Several decisions belong to this illustrative application:

| Decision | Purpose |
| --- | --- |
| `confirm()` records the event only on the first state transition | Calling the same behavior again does not generate extra confirmations |
| Order ID is available before `confirm()` | The payload carries a stable identifier as soon as the event is created |
| `pendingEvents` is a per-instance list | Avoids mixing events across different orders |
| `List.copyOf(...)` when supplying events | Recipients cannot directly mutate the internal list |
| Spring Data's `@Transient` on the queue | The transient queue is not part of the document data in this MongoDB example |
| Callback only calls `clear()` | Keeps cleanup responsibility simple and less error-prone |

Mapping annotations in this example belong to MongoDB and Spring Data. If switching to JPA, design the mapping and non-persistent fields according to JPA rules; do not assume all `Transient` annotations are interchangeable.

### 3.3. Repository and usage flow

```java
import org.springframework.data.repository.CrudRepository;

public interface OrderRepository extends CrudRepository<Order, String> {
}
```

With `repository` provided as an application bean:

```java
Order order = Order.draft("order-42");
order.confirm(Instant.parse("2026-01-15T08:00:00Z"));

Order saved = repository.save(order);
Order savedAgain = repository.save(saved);
```

The first save has one pending `OrderConfirmed`. When the publication pass and callback finish normally, the processed aggregate's queue is empty. The next save has no business reason to re-publish the old confirmation.

Use the instance returned by the repository for subsequent save operations, and inspect the exact instance holding the queue when observing the callback. Both aspects must be checked separately when custom repositories or mappings produce entity copies.

## 4. Cleanup timing and the meaning of publication

In the reference source code, the interceptor invokes the repository operation first, then publishes the events retrieved from the aggregate argument, and only then invokes the cleanup callback. The callback is not placed inside a `finally` block; this flow may also invoke the callback when the collection is empty. This is an implementation detail that should be checked against the version in use. [EventPublishingRepositoryProxyPostProcessor source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/repository/core/support/EventPublishingRepositoryProxyPostProcessor.java).

For the happy path, you can use the following mental model during investigation:

```text
Repository operation returns
  -> read list from the input aggregate
  -> pass each event to the publisher
  -> cleanup callback clears the list
  -> return result to caller
```

Do not use this diagram to conclude that the database has committed at a fixed point. Commit timing still depends on the transaction boundary surrounding the call.

The `ApplicationEventPublisher` contract describes publishing as handing off to a multicaster; that call by itself does not guarantee listeners run synchronously, asynchronously, or immediately. [ApplicationEventPublisher API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/ApplicationEventPublisher.html).

Therefore, in the order example, a completed callback only indicates that the queue for that publication pass has been cleared. It is not a receipt proving an email was sent, a broker acknowledged the message, or all listeners finished their work.

If you use an immutable design or a repository that returns a different instance, trace the queue's path between the input object and the returned object. Do not inspect the state of only one copy and assume the callback cleared all related objects.

## 5. Keep the @DomainEvents method free of side effects

A common mistake is retrieving and deleting events right inside the method that supplies them:

```java
@DomainEvents
Collection<Object> domainEvents() {
    List<Object> result = List.copyOf(pendingEvents);
    pendingEvents.clear();
    return result;
}
```

This design makes reading the queue mutate the aggregate's state. A diagnostic tool, a test, or the infrastructure reading the method again would see a different result even with no business change.

In the reference implementation, the list is even read again to detect changes made during publication. Therefore, do not design this method as a destructive one-shot read. [EventPublishingRepositoryProxyPostProcessor source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/repository/core/support/EventPublishingRepositoryProxyPostProcessor.java).

In this lesson's pattern, two calls to `domainEvents()` before the callback should reflect the same pending events. The callback is what transitions the queue to empty.

`List.copyOf` only protects the structure of the returned collection. If an element is a mutable object holding references to continuously changing data, the payload can still change after the list is read. Using a record containing appropriate values helps express clearly what happened.

## 6. What should the callback clear and what should it preserve?

Limit the callback to transient data serving the publication pass that just occurred. For `Order`, that is `pendingEvents`; the `confirmed` state must remain intact.

| Data or task | How handled in this pattern |
| --- | --- |
| Pending in-memory event list | Cleared after the publication pass |
| ID, version, and business state | Preserved |
| Separately stored business history | Managed by its own persistence lifecycle |
| Sending emails or calling a broker | Placed in an event-handling flow with a clear contract |
| Creating additional business changes | Performed via a dedicated command or domain behavior |

An operationally sound callback is idempotent: clearing an already empty list does not corrupt the aggregate. It should not require the list to have exactly one item, nor serve as a place to increment an order confirmation counter.

Avoid calling `repository.save(this)` inside the callback. In a method already triggered from a repository call flow, nested saves make it hard to determine which pass is publishing and which is clearing.

Also avoid mutating the queue currently being published from a listener holding a reference to the same aggregate. If follow-up business logic produces a new action, design it as a separate processing step with controlled boundaries and instances.

## 7. Using AbstractAggregateRoot to reduce queue management code

`AbstractAggregateRoot` provides methods for recording, supplying, and clearing domain events. It is a utility class built on `@DomainEvents` and `@AfterDomainEventPublication`, not a separate event-publishing system. [AbstractAggregateRoot API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/AbstractAggregateRoot.html).

A minimal domain variant, replacing manual list management:

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.domain.AbstractAggregateRoot;

public class OrderRoot extends AbstractAggregateRoot<OrderRoot> {

    private final String id;
    private boolean confirmed;

    public OrderRoot(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        this.id = id;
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
}
```

This snippet only illustrates the domain variant; persisting `OrderRoot` requires adding appropriate mapping and repository configuration. Do not register both it and the `Order` example as the same persistent aggregate.

The base class already includes an annotated cleanup method and stores the transient queue per instance. [AbstractAggregateRoot source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/domain/AbstractAggregateRoot.java).

If deep customization is required, pick one consistent way to manage the queue. Avoid extending the base class while writing events to a separate list that the inherited cleanup method does not know about.

## 8. Listener errors, callback errors, and partial publication

`SimpleApplicationEventMulticaster` invokes listeners on the publishing thread by default. Without a custom error handler, a listener error can stop the multicast pass and propagate back to the publisher; an executor or error handler can alter this behavior. [SimpleApplicationEventMulticaster API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/event/SimpleApplicationEventMulticaster.html).

Combining that characteristic with the callback flow in section 4, analyze at least these scenarios:

| Failure point | What to check before retrying |
| --- | --- |
| Repository operation has not returned normally | Whether data was written or rolled back, and whether event publishing started |
| Publisher fails on the first event | Which listeners already received the event before the error |
| Some events were published, then an error occurred | The set of processed events may be only partial |
| Cleanup callback throws an error | Events may already have been published before the callback failed |
| Asynchronous listener fails later | The queue may already have been cleared before the task failed |

For example, if an aggregate has `[e1, e2]`: a listener for `e1` sends a notification, and then processing `e2` fails before the callback. If the application replays the entire list, `e1` may trigger a notification again. Successful queue cleanup in the normal flow does not solve this partial publication scenario.

Preserve event IDs when retrying the same event and design consumers to handle duplicates safely if business rules require it. Also distinguish retrying publication of an existing event from re-running a command to create a new event.

Do not add a `finally` block in the service to unconditionally wipe the queue after every error just to make tests pass with no leftover events. Deciding whether to discard or retain pending data must match your retry policy and actual transaction state.

## 9. Clearing the list differs from transaction commit

`@TransactionalEventListener` binds listener execution to a transaction phase, defaulting to `AFTER_COMMIT`. When no matching transaction is active, the listener does not run by default; this behavior can be changed via `fallbackExecution`. [Spring Framework: Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

Suppose the repository call occurs inside a service with an outer transaction, and the event is published inside that transaction. A timeline might look like:

```text
Begin outer transaction
  -> mutate aggregate
  -> repository.save(...)
  -> publish events; transactional listener registers for phase
  -> callback clears pendingEvents
  -> service continues work
Commit outer transaction
  -> AFTER_COMMIT listener runs
```

If the service fails and the transaction rolls back before commit, the `AFTER_COMMIT` listener does not run as in a successful commit flow, whereas the list on the Java object may already have been cleared. This is why queue size must never be used as proof that a transaction succeeded.

A data rollback also does not automatically reverse `clear()` calls across Java collections. After a failure, control aggregate reuse carefully and choose a suitable retry approach; never assume the held object reverted to its pre-command state.

If events must be sent to another system with crash recovery, design durable storage and a trackable delivery process. A transient queue with a cleanup callback provides no durable record to recover interrupted deliveries.

## 10. Trigger scope must be verified through the repository

Commons documentation lists `save`, `saveAll`, and delete variants taking an aggregate among the trigger points. `deleteById` does not belong to this mechanism because an implementation can delete directly without having an aggregate instance. [Spring Data Commons: Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html).

For the order application, explicitly check which calls pass through the configured repository proxy. Several situations to distinguish:

- Calling `order.confirm(...)` only records the event in this pattern's queue.
- Calling a domain method without saving does not prove a publication pass occurred.
- Calling templates, raw drivers, or direct update queries must be evaluated by their own execution paths.
- Manually calling `ApplicationEventPublisher.publishEvent(...)` does not prove callbacks on the aggregate were invoked.
- With JPA, do not assume relying solely on dirty checking and commit includes the same domain event publication step as a supported repository call.

When using `saveAll`, inspect each aggregate's queue individually. Never design a shared static list and clear it after one aggregate, as events belonging to other aggregates could be lost.

## 11. Testing cleanup and testing infrastructure are two steps

### 11.1. Testing queue rules in the domain

The tests below use JUnit Jupiter, placed in the same package as `Order` to invoke the example's package-private methods:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import org.junit.jupiter.api.Test;

public class OrderEventQueueTest {

    @Test
    void readingEventsDoesNotConsumeThem() {
        Order order = Order.draft("order-42");
        order.confirm(Instant.parse("2026-01-15T08:00:00Z"));

        var firstRead = order.domainEvents();
        var secondRead = order.domainEvents();

        assertEquals(1, firstRead.size());
        assertEquals(firstRead, secondRead);
    }

    @Test
    void cleanupIsRepeatableAndKeepsBusinessState() {
        Order order = Order.draft("order-42");
        order.confirm(Instant.parse("2026-01-15T08:00:00Z"));
        var exposedEvents = order.domainEvents();

        order.clearPendingEvents();
        order.clearPendingEvents();

        assertTrue(order.domainEvents().isEmpty());
        assertTrue(order.isConfirmed());
        assertEquals(1, exposedEvents.size());
    }
}
```

These tests verify rules implemented by the domain. Because the callback is invoked directly, they do not prove Spring Data detects the annotations or invokes the callback through a repository.

### 11.2. Integration testing with the actual module

In a test application with a real repository and listener, observe:

| Scenario | Result to verify |
| --- | --- |
| Confirm then save | Listener receives the right event ID and order ID |
| Save again after successful pass | Received event count does not grow from the old queue |
| Read `domainEvents()` before save | Reading does not lose events |
| Aggregate with no pending events | Callback remains safe with an empty list |
| Synchronous listener throws an error | Observe queue, thrown error, and transaction outcome |
| Cleanup callback throws an error in a test variant | Detect that events were already sent before the error |
| Outer transaction rolls back | Distinguish regular listeners from post-commit listeners |
| Listener runs asynchronously | Do not infer processing completion from when the callback ran |
| Save multiple aggregates | Each instance's list is processed independently |

The test snippets in this lesson are practice examples, not reports executed against a project. When reproducing a bug, record the multicaster configuration, listener type, transaction boundaries, repository API, and Spring Data version.

## 12. Practice exercise

Create a test application with `OrderRepository` and a listener collecting received `OrderConfirmed` events. Confirm an order and save it twice, recording the event ID and queue size after each save.

Then explain these questions:

1. Why should the second save not re-publish the old confirmation?
2. Why should the list not be cleared directly inside `domainEvents()`?
3. Does the cleanup callback prove that emails or asynchronous tasks have completed?
4. If publishing the second event fails, what can happen when retrying the entire list?
5. If an outer transaction rolls back after the list has been cleared, what should the application verify before reusing the aggregate?

When reading a design that uses `@AfterDomainEventPublication`, identify the instance holding the queue, where events are recorded, the triggering repository path, and the error-handling policy. Those four points give list cleanup a clear meaning in the aggregate lifecycle.