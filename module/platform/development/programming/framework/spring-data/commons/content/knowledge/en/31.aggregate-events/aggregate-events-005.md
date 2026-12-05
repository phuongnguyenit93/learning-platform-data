# Repository Methods Passing Aggregates to Publish Events

## 1. Aggregates create events, repositories are a publication trigger point

In the **Aggregate Events** chapter of the **SPRING_DATA_COMMONS** module, three actions must be distinguished:

1. An aggregate records an event when executing business behavior.
2. A suitable repository call passes that aggregate through the event publishing mechanism.
3. Listeners receive the event according to the application's configuration.

These three actions do not happen simultaneously merely because a field on an entity changed.

For example:

~~~java
order.approve(clock.instant());
orderRepository.save(order);
~~~

`approve(...)` may register an `OrderApproved` in `order`'s pending event list. The `save(order)` call through a Spring Data repository proxy is the point where the infrastructure receives the aggregate, extracts the events, and forwards them to Spring's application event mechanism.

If you only modify the entity in memory, or write data through a path that bypasses this mechanism, do not assume the event was published.

The key point of this lesson is **the aggregate passed into the repository call**, not just an ID, a query predicate, or a value returned from the database.

## 2. Why is the aggregate itself needed as the argument?

An aggregate can hold events produced while executing business logic:

~~~text
PurchaseOrder
├── id
├── status
└── pending events
    ├── OrderApproved(...)
    └── ...
~~~

The infrastructure cannot infer this entire list from `orderId` alone.

An ID helps locate data in the store, but does not itself contain:

- Events the aggregate just registered in memory.
- Business values captured inside each event.
- How many events are awaiting publication.
- Which state needs to be cleared after publication.

That is why `save(order)` and `delete(order)` differ in meaning from ID-only APIs, even if the final data outcome involves the same record.

### 2.1. Identical data does not guarantee the same event list

Suppose `orderA` executed `approve(...)` and holds an event. If code constructs an `orderB` with the same ID and status, `orderB` does not automatically inherit `orderA`'s pending events.

~~~text
orderA: id = 501, status = APPROVED, events = [OrderApproved]
orderB: id = 501, status = APPROVED, events = []
~~~

Passing `orderB` into the repository does not mean the infrastructure will hunt down the event list sitting on `orderA`.

In standard designs, the pending event list is transient aggregate state for that unit of processing. It is not an event store automatically restored whenever an entity is loaded from the database.

## 3. Contract for retrieving and clearing events

Spring Data Commons provides two related annotations:

| Component | Role |
| --- | --- |
| `@DomainEvents` | Marks a zero-argument method supplying the aggregate's events |
| `@AfterDomainEventPublication` | Marks a zero-argument method called to handle post-publication work, typically clearing the event list |
| `AbstractAggregateRoot<A>` | Support class for registering, supplying, and clearing events according to this contract |

An aggregate can implement the annotated methods itself or extend `AbstractAggregateRoot`. There is no need to write an extra publisher inside every business method just to replicate the same automatic flow.

An illustration of a manual implementation placed inside the aggregate:

~~~java
private final transient List<Object> pendingEvents =
        new ArrayList<>();

@DomainEvents
public Collection<Object> domainEvents() {
    return List.copyOf(pendingEvents);
}

@AfterDomainEventPublication
public void clearDomainEvents() {
    pendingEvents.clear();
}
~~~

This snippet uses `List`, `ArrayList`, and `Collection` from `java.util` and the two annotations from `org.springframework.data.domain`. Business logic must add events to `pendingEvents`; the annotations do not automatically detect field changes to create events.

This is an alternative to extending `AbstractAggregateRoot`, not a requirement to declare a duplicate set of methods when already using the support class.

### 3.1. No pending events means no business events to publish

Calling `save(order)` does not automatically generate `OrderApproved`, `OrderChanged`, or a generic event for every mutation.

If the aggregate provides no events, the repository can still persist data normally. Publication relies on the events supplied by the aggregate, not an automatic diff of before-and-after columns.

### 3.2. "After publication" differs from "after commit"

`@AfterDomainEventPublication` refers to the lifecycle of supplying and publishing application events. It does not mean:

- The transaction definitely committed.
- All asynchronous listeners completed.
- A message broker durably persisted the message.
- All external systems acknowledged processing.

Do not treat this callback as an end-to-end durable message delivery confirmation.

## 4. Distinguishing repository calls

Common APIs to recognize:

| Call | Does the argument hold an aggregate with events? | How to understand publication |
| --- | --- | --- |
| `save(order)` | Yes, one aggregate | Canonical event-publishing point of the aggregate events mechanism |
| `saveAll(orders)` | Yes, collection of aggregates | Infrastructure can retrieve events from the passed aggregates |
| `delete(order)` | Yes, one aggregate | Has the aggregate to retrieve events registered before deletion |
| `deleteAll(orders)` | Yes, collection of aggregates | Has the aggregates to process corresponding events |
| `deleteById(id)` | No, only ID | Not an aggregate event-publishing point under the same contract |
| `deleteAllById(ids)` | No, only IDs | Cannot substitute for passing aggregates holding events |
| `deleteAll()` | No aggregate arguments | Does not supply aggregates via arguments to collect events |
| `findById(id)` | Argument is ID | Returning an entity does not trigger publication of pending events |
| Derived query by status, name, or other criteria | Usually query criteria | Not an event-publishing call just because the method belongs to a repository |

Methods must be invoked through a repository integrated with the aggregate events mechanism. Simply naming a Java class `Repository` or calling an implementation directly is not enough to create that integration.

### 4.1. Choosing the right overload

These two calls differ in their inputs:

~~~java
orderRepository.deleteAll(orders);
orderRepository.deleteAll();
~~~

The first call receives a concrete collection of aggregates. The second call receives no aggregates from the caller.

Do not assume from identical method names that every overload supplies the same data to the publication mechanism.

For store-specific extended APIs—such as `saveAndFlush(...)`, `deleteAllInBatch(...)`, or `deleteInBatch(...)` in JPA versions that provide them—check the exact method, overload, and integration capability of the version you use.

In particular, a batch overload taking entities and a batch overload without entities do not share the same premise. Even if a batch API integrates aggregate events, that does not turn it into an operation invoking every JPA entity lifecycle callback.

### 4.2. Having an aggregate argument is not sufficient for every custom method

A custom method such as:

~~~java
void approveAndStore(PurchaseOrder order);
~~~

does not automatically carry a publication contract merely because it takes an aggregate.

You must know whether that call passes through an integration point recognized by Spring Data, or whether the implementation explicitly calls an appropriate repository/publisher.

A practical rule is to use an explicit save/publish point rather than choosing arbitrary method names and assuming annotations on the aggregate make every repository method publish events.

## 5. High-level processing flow

~~~mermaid
sequenceDiagram
    participant S as Application service
    participant A as Aggregate
    participant R as Repository proxy
    participant D as Store implementation
    participant P as Application event publisher
    S->>A: Execute business behavior
    A->>A: Register event
    S->>R: save(aggregate)
    R->>D: Call persistence method
    D-->>R: Return normally
    R->>A: Retrieve domain events
    R->>P: Publish each event
    R->>A: Post-publication handling
    R-->>S: Return result
~~~

This diagram illustrates the normal publication path, not the commit point for every combination of transactions and advisors.

If the persistence method throws an error before completing the call, do not expect the publication flow to succeed as shown. Conversely, a repository returning normally at a given point does not by itself prove an outer transaction will commit later.

To keep the business scope clear, the main example in this lesson uses an application service with `@Transactional` wrapping the repository call.

## 6. Aggregate example with AbstractAggregateRoot

The following example uses **Spring Data JPA**, Jakarta Persistence, and Java with `record` support. Each public type goes in a separate file. DataSource, entity/repository scanning, the `Clock` bean, and application configuration are supplied by the project using the example.

### 6.1. Event payloads hold the data of the change

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderApproved(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {
}
~~~

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderDeletionRequested(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {
}
~~~

Payloads hold stable values captured when the aggregate registered the event. They do not hold a mutable entity reference that lets listeners see different state depending on when they read it.

`eventId` supports identifying an event instance; this field alone does not implement deduplication. `occurredAt` is when the behavior was recorded in the application, not a commit timestamp confirmed by the database.

### 6.2. Aggregate registers events after checking rules

~~~java
public enum OrderStatus {
    DRAFT,
    APPROVED
}
~~~

~~~java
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
    private OrderStatus status;

    protected PurchaseOrder() {
    }

    private PurchaseOrder(UUID id) {
        this.id = Objects.requireNonNull(id, "id");
        this.status = OrderStatus.DRAFT;
    }

    public static PurchaseOrder draft(UUID id) {
        return new PurchaseOrder(id);
    }

    public UUID getId() {
        return id;
    }

    public void approve(Instant occurredAt) {
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only a draft order can be approved");
        }

        status = OrderStatus.APPROVED;

        registerEvent(new OrderApproved(
                UUID.randomUUID(),
                id,
                occurredAt));
    }

    public void requestDeletion(Instant occurredAt) {
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only a draft order can be deleted");
        }

        registerEvent(new OrderDeletionRequested(
                UUID.randomUUID(),
                id,
                occurredAt));
    }
}
~~~

`registerEvent(...)` adds the event to the aggregate's list. It does not invoke a broker or listener right on that line.

In this example, the ID is supplied by the application before writing data, so the event can contain the ID as soon as it is registered. If the store generates IDs later, design payload creation timing so you do not accidentally capture a missing ID.

`@Version` serves concurrent update control. It is not a publication switch and does not replace the event list.

`requestDeletion(...)` records a valid deletion request according to the example's rules. The event name does not declare that the database has already deleted and committed at the moment that method runs.

## 7. Application service passes the right aggregate to save

Illustrative JPA repository:

~~~java
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {
}
~~~

Service wrapping operations in transactions:

~~~java
import java.time.Clock;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PurchaseOrderService {

    private final PurchaseOrderRepository orders;
    private final Clock clock;

    public PurchaseOrderService(
            PurchaseOrderRepository orders,
            Clock clock) {

        this.orders = orders;
        this.clock = clock;
    }

    @Transactional
    public void approve(UUID orderId) {
        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found"));

        order.approve(clock.instant());
        orders.save(order);
    }

    @Transactional
    public void deleteDraft(UUID orderId) {
        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found"));

        order.requestDeletion(clock.instant());
        orders.delete(order);
    }
}
~~~

In both methods, the object that registered the event is the same object passed to the repository.

An application service also needs integration with authorization checks and complete application business rules. This example focuses on the aggregate/repository boundary; it is not a full ordering API.

### 7.1. Why still call save when an entity is managed?

In JPA, an entity loaded within a transaction can have its changes saved via dirty checking without another `save` call.

However, these two requirements differ:

- Making entity changes get written to the database by the persistence context.
- Going through a repository call that integrates aggregate event publication.

The following snippet may write state upon flush, yet lacks the repository call to publish pending events under this mechanism:

~~~java
@Transactional
public void approveWithoutRepositoryPublication(UUID orderId) {
    PurchaseOrder order = orders.findById(orderId)
            .orElseThrow();

    order.approve(clock.instant());
    // No corresponding repository save/delete call.
}
~~~

Do not use "the database already has APPROVED status" as proof that `OrderApproved` was also published.

### 7.2. No need to save again just to receive the same event

After a successful publication and cleanup pass, calling `save(order)` again should not be expected to re-publish old events.

If the business performs a new change, the aggregate registers a new event. If historical data needs to be replayed to recover another system, you need a durable event source and a dedicated replay process.

## 8. deleteById does not replace delete with an aggregate

The following does not pass an aggregate holding events:

~~~java
orders.deleteById(orderId);
~~~

Even if a specific implementation might load the entity during deletion, callers should not rely on that detail to assume the aggregate event mechanism will collect and publish desired events.

Another implementation can delete via a direct query without constructing a corresponding aggregate instance for the caller. The ID-based contract does not promise to supply the event list of an aggregate that executed prior business behavior.

If business rules require checking deletion preconditions and publishing an aggregate event, the explicit flow is:

~~~text
Load aggregate
    → execute deletion-request behavior on the aggregate
    → aggregate registers event
    → delete(aggregate) via repository
~~~

Loading the entity only helps if paired with the behavior and the matching call. Loading and then calling `deleteById(id)` still fails to pass the event-holding object into this publication point.

### 8.1. Deleting does not automatically generate a business event

If `delete(order)` is called on an aggregate with an empty event list, Spring Data does not know on its own that the application wants an `OrderDeleted` or what its contents should be.

The aggregate or an explicitly designed component must create the appropriate event. Do not confuse the aggregate events mechanism with a system that automatically logs every data change or every persistence callback.

## 9. saveAll and deleteAll with collections of aggregates

For multi-aggregate operations, each object must hold its own events:

~~~java
Instant occurredAt = clock.instant();

for (PurchaseOrder order : ordersToApprove) {
    order.approve(occurredAt);
}

orderRepository.saveAll(ordersToApprove);
~~~

Here `ordersToApprove` is a stable collection containing aggregates loaded and selected for the operation. `Instant` comes from `java.time`.

Points to control:

- Pass the aggregates that registered events, not replacement objects merely sharing the same ID.
- Use an iterable collection that can be traversed reliably; avoid designs depending on a single-use iterable.
- Do not accidentally include the same aggregate instance multiple times and expect the framework to guess the intended number of business events.
- Do not infer global business ordering solely from collection order and timestamps.
- Do not assume `saveAll` means a single SQL statement or all callbacks are collapsed into one.

For deleting multiple aggregates with events, the same principles apply to `deleteAll(entities)` within the repository's supported scope.

### 9.1. Multiple aggregates do not become one larger aggregate

Each aggregate remains its own business boundary. Passing an entire list to a repository does not establish business consistency across all objects in that list.

Data-write atomicity depends on transactions, the store, and configuration. Publication also does not create a durable transaction spanning the database and every external listener.

## 10. Input argument vs. return value

Consider:

~~~java
PurchaseOrder saved = orders.save(order);
~~~

`order` is the passed aggregate holding the registered events. `saved` is the result of the save contract, which may be needed for persistence state or store-populated fields.

Do not design under the assumption that every store or save path returns the exact same object reference. For example, a JPA path involving merge may return a managed instance different from the input instance.

The rule to maintain is that events must be registered on the aggregate entering the publication point. Do not wait until after `save` returns to add an event and assume the already finished call will retroactively publish that new event.

Example with wrong timing:

~~~java
PurchaseOrder saved = orders.save(order);
saved.approve(clock.instant());
// The earlier save call does not publish the event registered afterward.
~~~

Besides missing publication for the new event, the persistence state of `saved` must be understood per the specific transaction and store. Do not use a past call as a scheduler for future changes.

## 11. Regular listeners vs. transaction-bound listeners

### 11.1. EventListener

A simple listener can receive events by data type:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ApprovalTraceListener {

    @EventListener
    public void on(OrderApproved event) {
        System.out.println(
                "Approval observed for order " + event.orderId());
    }
}
~~~

In a typical synchronous event multicaster configuration, the listener runs on the publishing thread. However, executor configuration, asynchronous listeners, and error handling can change execution behavior.

With the service's outer transaction in the example, a synchronous listener can observe the event before that transaction commits. If the transaction later rolls back, side effects performed outside the database are not automatically rolled back.

### 11.2. TransactionalEventListener with AFTER_COMMIT

When processing should occur only after the current transaction commits successfully, use a phase-bound listener:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class CommittedApprovalTraceListener {

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderApproved event) {
        System.out.println(
                "Committed approval for order " + event.orderId());
    }
}
~~~

The two listener classes above illustrate two execution timings. If both are registered, they are two independent listeners that each receive the event according to their own conditions.

By default, `@TransactionalEventListener` does not handle an event published without a suitable transaction, unless configured to allow fallback. Therefore, where transactions are opened is part of the design, not an ignorable detail.

A post-commit listener cannot roll back an already committed transaction just because its processing fails. If the listener needs to write additional data, design an appropriate transaction for that write; do not treat the old transaction as a fresh commit context still available.

### 11.3. Asynchronous execution does not inherit the publisher's transaction

Moving a listener to asynchronous execution does not transfer the current transaction to another thread. Nor should you assume listener completion order matches event publication order.

Payloads should contain enough stable data for the chosen processing style. Avoid depending on a still-managed entity or a request context that will no longer exist when the listener runs.

## 12. Clearing events and error handling

Clearing events prevents an aggregate instance from re-publishing the same list on every subsequent save.

However, do not infer an "exactly-once processing" guarantee from that:

- One listener may already have caused side effects before another listener failed.
- An outer transaction may roll back after the event was already published in-process.
- An asynchronous listener may fail after the aggregate's event list was cleared.
- A retry may recreate an event for the same business request.

When publication fails partway through, do not assume no listeners ran, all events were cleared, or retrying can simply reuse the exact same stale object without inspecting state.

### 12.1. Do not create a loop re-saving the same aggregate inside a listener

If a synchronous listener calls `save` on the very aggregate whose pending events are still being cleared, duplicate publication or recursive processing loops may occur.

Keep listener responsibilities clear, limit dependencies calling back into the publisher, and use identifiers/idempotency for multi-step processing chains.

Do not arbitrarily mutate the event list currently being published and rely on internal ordering to orchestrate business flow.

### 12.2. Retries require an explicit contract

If a request is re-executed, decide:

- Whether it is a new action or the same previously accepted request.
- Whether the event ID stays stable across retries or a new event is created.
- How consumers detect and handle duplicates.
- Which state is reloaded after a transaction failure.

The transient event list in an aggregate does not replace an idempotency mechanism or a durable retry queue.

## 13. Write paths that bypass this publication point

| Operation path | Why inspect separately? |
| --- | --- |
| JPA dirty checking without a matching repository call | Persistence may write fields but lacks the interception point to collect events |
| Direct `EntityManager.persist`, `merge`, or `remove` | Not a call through the Spring Data repository proxy under consideration |
| JPQL bulk update or native SQL | Typically no aggregate holding events passes through the call |
| Derived conditional delete query | Should not be assumed to share the `delete(aggregate)` contract |
| Custom repository fragment | Integration depends on the actual call path and implementation |
| Calling an internal method within the implementation | Does not automatically pass back through proxies and required interceptors |
| Mutating an isolated child entity | Must check which aggregate root supplies events and which root is passed to the repository |
| Database script or external application | Does not execute event registration logic in this application's aggregates |

If an implementation method calls another internal method on `this`, do not treat naming similarity to `save` as proof that the proxy re-ran the publication mechanism.

With custom repositories, verify the actual runtime flow rather than just reading method signatures.

## 14. Child entities, query data, and projections

A child object having its fields modified does not automatically make events appear on the aggregate root. The domain model must specify which behavior registers events and where the event list lives.

If the aggregate design requires all line-item changes to go through the order, the root can execute the behavior and register the event. Then pass the root to the corresponding repository.

Conversely, returning a projection or DTO from a query does not produce an aggregate capable of publication:

~~~text
findById(...) → aggregate for executing behavior
query projection → data for reading
~~~

Derived queries, pagination, sorting, or Query by Example help fetch data as needed. They do not automatically register business events, and read results do not replace an appropriate save/delete call for an aggregate holding events.

## 15. Limits by module and execution model

Spring Data Commons provides the abstraction, but integration capability depends on the concrete repository and module.

The JPA example in this lesson does not justify assuming every reactive repository, custom repository, or store shares the same publication timing.

In particular, do not take conclusions from a synchronous method and apply them directly to methods returning `Mono`, `Flux`, or deferred execution types. "Method returned a publisher" and "pipeline successfully persisted data" are two different milestones.

When using another module, confirm:

1. Whether the repository integrates aggregate events under this mechanism.
2. Which methods and overloads are supported.
3. Where the publication point sits relative to actual persistence execution.
4. Whether transactions and phase-bound listeners are compatible with the execution model.
5. Whether any write paths bypass that integration point.

Do not simply slap an annotation onto an aggregate and assume these differences are resolved.

## 16. Aggregate events are not durable messages by themselves

`AbstractAggregateRoot` and the publication annotations support publishing application events inside the application. They do not store events into an event store or message broker.

If the application must guarantee that a committed change eventually reaches another system, design additional durability mechanisms.

A common approach is the transactional outbox:

~~~text
Local transaction:
    update aggregate + write outbox

Message relay worker:
    read outbox → send → record progress / retry
~~~

The outbox record must be created in the same suitable transaction as the primary update to preserve atomicity in that database.

Using only an `AFTER_COMMIT` listener to send over the network does not eliminate the gap when the process crashes after commit but before sending succeeds.

An outbox also requires handling duplicates, retries, and ordering per the contract. It is an addition for durability and delivery, distinct from whether a repository accepts an aggregate to collect events.

## 17. Verifying behavior with concrete scenarios

The scenarios below serve as testing guidance, not a test report run against a specific Spring Data version:

| Scenario | What to observe |
| --- | --- |
| Aggregate registers an event, then `save(aggregate)` is called | Matching listener receives the event per configuration |
| `save` an aggregate with no events | No synthetic business event is spontaneously generated |
| Calling `save` again after successful publication and cleanup | Old event does not reappear merely because the same object was saved |
| Multiple aggregates with events passed to `saveAll` | All events received per contract, payloads linked to the right aggregates |
| Register event, then call `delete(aggregate)` | Confirm publication and data outcome per transaction |
| Call `deleteById` | Do not rely on this call to receive aggregate events |
| Mutate only a managed entity and let dirty checking write | Distinguish written data from published events |
| Repository or flush throws an error | Observe transaction and avoid claiming side effects that never happened |
| Outer transaction rolls back | Post-commit listener does not process it as a successful commit |
| Event published outside a transaction | Check execution conditions for transactional listeners and fallback |
| Extended API or custom method | Verify the exact method, overload, and version |

A unit test that only calls `order.approve(...)` can prove the aggregate registers the right payload. It does not prove the repository proxy actually extracts events, listeners are registered, or transactions run in the expected phase.

For publication integration, call the real repository bean in a suitable test environment. For `AFTER_COMMIT`, the test must actually reach a commit; a test transaction that always rolls back does not prove the post-commit path.

## 18. Self-check questions

**Why is `deleteById` not equivalent to `delete(aggregate)` for aggregate events?**

Because an ID-based call does not supply the aggregate holding the event list. You should not depend on whether an implementation internally loads the entity.

**Is `@DomainEvents` alone enough for every field change to publish an event?**

No. The aggregate must supply registered events and go through an appropriate publication point.

**Why can a managed entity be saved without listeners receiving events?**

Dirty checking can persist state without a repository call used to collect the pending event list.

**Is a custom method taking an aggregate automatically supported?**

Do not assume so automatically. You must check the actual integration point and execution path of that method.

**Does clearing events after publication mean the transaction committed?**

No. Cleanup, publication, and commit are distinct milestones.

**Does `AFTER_COMMIT` automatically guarantee durable delivery to an external system?**

No. A durable storage and delivery mechanism is needed if the application requires that.

**What should be checked when extending a repository or switching stores?**

Identify which aggregate holds events, which method actually receives that aggregate, and which integration point performs publication; then verify transactions, listeners, and the capabilities supported by the module in use.