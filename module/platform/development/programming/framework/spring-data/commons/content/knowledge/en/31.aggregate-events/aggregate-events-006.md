# Why Does deleteById Not Share the Same Event-Publishing Conditions?

## Objectives and scope

In Spring Data Commons, aggregate events are retrieved from the aggregate root itself via a method annotated with `@DomainEvents`. Repository infrastructure supporting this mechanism needs an aggregate instance to invoke that method.

`deleteById(id)` accepts only an identifier. The method's contract does not require the implementation to load an aggregate and does not supply an aggregate holding pending events from the caller. Therefore, `deleteById(id)` cannot be treated as an aggregate-event publication point equivalent to `delete(aggregate)`.

The difference lies in the input conditions and integration path, not in whether the ID is valid or whether the delete statement executes successfully.

This lesson helps you:

- Explain the relationship between an aggregate instance, the event buffer, and the repository.
- Distinguish the `deleteById` contract from store-specific implementation details.
- Design a deletion flow with business validation and domain event emission.
- Recognize limits regarding transactions, bulk deletes, JPA callbacks, and reliability when sending events externally.

Concrete examples use synchronous Spring Data JPA. Event annotations belong to Commons, while mapping, locking, and transactions in the examples belong to JPA. When applying to another store, verify that module's integration capabilities.

## 1. Conditions for aggregate events to be published

An aggregate can record events in memory after executing business behavior:

```text
aggregate checks preconditions
    -> accepts business change
    -> adds event object to buffer
    -> application calls repository via supported path
    -> infrastructure reads @DomainEvents on the aggregate
    -> Spring publishes application events
    -> infrastructure calls cleanup
```

A common structure:

```java
@DomainEvents
public Collection<Object> domainEvents() {
    return List.copyOf(pendingEvents);
}

@AfterDomainEventPublication
public void clearDomainEvents() {
    pendingEvents.clear();
}
```

Both annotations belong to the `org.springframework.data.domain` package.

There are three distinct conditions:

| Condition | Meaning |
|---|---|
| An aggregate instance exists | There is an object on which to call the event-providing method |
| The aggregate has pending events | The provider returns event objects rather than an empty collection |
| Execution passes through a supported repository point | Infrastructure gets the opportunity to read and publish the events |

Having an aggregate instance alone is not enough. Calling `delete(entity)` on an entity with no pending events does not spontaneously generate a business event like `OrderDeleted`.

Conversely, if an aggregate holds events but the application writes data using an API that does not participate in this repository mechanism, the events will not be published automatically either.

## 2. deleteById provides only an identifier

Consider two calls:

```java
repository.deleteById(orderId);
repository.delete(order);
```

In the first call, the argument is an ID, such as a `UUID`. In the second call, the argument is an aggregate that may hold metadata, business state, and an event buffer.

| Aspect | `deleteById(id)` | `delete(aggregate)` |
|---|---|---|
| Input supplied by caller | Identifier | Aggregate instance |
| Event buffer on argument | No aggregate buffer | May be present |
| Required by API contract to load aggregate | No | Caller already supplied an instance |
| Can read provider on input aggregate | Cannot rely on an ID for this | Has suitable input conditions |
| Automatically creates business events | No | No |
| Guarantees transaction committed when event is published | No | No |

A store can implement deletion by ID using a statement equivalent to:

```sql
DELETE FROM purchase_order WHERE id = ?;
```

This statement does not need to instantiate a `PurchaseOrder` object in memory. Without an object, there is no `@DomainEvents` method on that object to read.

Even though an ID uniquely identifies a row, it only tells you identity; it does not contain:

- Events the aggregate recorded during the current processing session.
- Pre-deletion facts, unless additionally fetched.
- Results of checking business rules on the aggregate.
- Deletion reason and acting user unless the application supplies them.

Commons does not reconstruct an aggregate from an ID and guess which events should be published.

## 3. Loading an entity internally does not change the contract

An implementation might load an entity before deleting it due to store or ORM needs. Conceptual example:

```text
deleteById(id)
    -> find entity by id
    -> perform deletion via store mechanism
```

This still does not give `deleteById` the same aggregate-event publishing conditions as calling `delete(aggregate)` from the application.

### 3.1. The loaded object is not the caller's event buffer

Suppose an aggregate was loaded elsewhere and recorded events in a transient list. Reading an entity from the database does not restore that event list, because the list is not stored as regular persistent state.

A freshly materialized object can have an empty buffer. Having business data in an entity does not mean there are pending events.

### 3.2. The public call path is still deleteById

The aggregate-event publishing mechanism hooks into supported repository entry points. Do not infer that every internal call inside an implementation goes back through the exact same proxy/interceptor layer as a call from the application.

If an implementation calls an internal `delete` helper, that may be self-invocation on the target. An internal method name cannot be used as proof that the aggregate-event publishing interceptor ran.

### 3.3. Implementation details can vary across stores

One store may read an entity to delete it; another may delete directly by ID. An implementation version may also change its execution strategy.

That is why Commons-level design must rely on the API contract and supported integration capabilities, rather than assuming "I saw a SELECT before DELETE so events were definitely published".

If an application customizes a delete-by-ID API to load an aggregate, invoke behavior, and publish events, that is a contract built by the application. It is not a default guarantee of `deleteById`.

## 4. Common anti-pattern: preparing an event and still calling deleteById

Consider this flow:

```java
PurchaseOrder order = repository.findById(orderId).orElseThrow();

order.approveDeletion(actorId, clock.instant());

repository.deleteById(orderId);
```

The issue is not that the aggregate wasn't loaded. The aggregate was loaded and may hold an event, yet the delete call passes only the ID.

The infrastructure is not responsible for scanning the entire persistence context, caches, or local variables to discover which object happens to hold pending events for that ID.

A flow aligned with the aggregate events mechanism:

```java
PurchaseOrder order = repository.findById(orderId).orElseThrow();

order.approveDeletion(actorId, clock.instant());

repository.delete(order);
```

The critical change is passing the exact aggregate that executed the behavior into the supported repository path.

Also avoid constructing a dummy object with only an ID and treating it as equivalent to loading the aggregate. Such an object lacks sufficient state to check business rules or capture necessary pre-deletion facts.

## 5. Example: only draft orders may be deleted

Suppose the system permits physical deletion of orders in `DRAFT` status. Orders already `CONFIRMED` must go through a different business workflow.

The `OrderDeletionApproved` event describes that the aggregate accepted deletion according to rules. This name does not assert that the database transaction has already committed at the moment the event is created.

### 5.1. Event payload

```java
import java.time.Instant;
import java.util.UUID;

public record OrderDeletionApproved(
        UUID eventId,
        UUID orderId,
        String customerId,
        String actorId,
        Instant occurredAt
) {
}
```

The payload carries values needed after deletion. Listeners do not have to reload an order that no longer exists in the database just to know `customerId`.

Do not put the entire entity into the payload for consumers to access arbitrarily later. A deleted entity or one detached from the persistence context is not a stable data source for listeners.

### 5.2. Aggregate validates rules and records the event

Each public type in these examples is intended as a separate source unit in the application.

```java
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
        DRAFT, CONFIRMED
    }

    @Id
    private UUID id;

    @Version
    private Long version;

    private String customerId;

    @Enumerated(EnumType.STRING)
    private Status status;

    @Transient
    private boolean deletionApproved;

    @Transient
    private final List<Object> pendingEvents = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Customer is required");
        }

        this.id = UUID.randomUUID();
        this.customerId = customerId;
        this.status = Status.DRAFT;
    }

    public void approveDeletion(String actorId, Instant occurredAt) {
        if (actorId == null || actorId.isBlank()) {
            throw new IllegalArgumentException("Actor is required");
        }

        Objects.requireNonNull(occurredAt, "occurredAt");

        if (status != Status.DRAFT) {
            throw new IllegalStateException(
                    "Only a draft order can be deleted"
            );
        }

        if (deletionApproved) {
            throw new IllegalStateException(
                    "Deletion has already been approved on this instance"
            );
        }

        deletionApproved = true;

        pendingEvents.add(new OrderDeletionApproved(
                UUID.randomUUID(),
                id,
                customerId,
                actorId,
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

The choices in this example have specific meanings:

- Business validation happens before adding the event.
- `pendingEvents` is not persisted by JPA due to `jakarta.persistence.Transient`.
- `deletionApproved` only prevents repeated approval on the same instance; it is not a durably persisted deduplication mechanism.
- The provider returns a snapshot and does not generate a new event on every read.
- Cleanup clears the buffer after the infrastructure's publication step.
- The UUID is assigned up front, so the payload has a stable ID.
- `@Version Long` is part of JPA mapping and version management, not a prerequisite for the event annotations.

When moving to MongoDB, JDBC, or other stores, use the appropriate mapping and field-exclusion mechanism. Do not assume JPA annotations carry the same effect in every store.

## 6. Service loads the aggregate and calls delete(aggregate)

The following JPA example chooses a write lock on load to clarify the concurrency policy in the check-then-delete flow.

```java
import java.util.Optional;
import java.util.UUID;

import jakarta.persistence.LockModeType;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select o from PurchaseOrder o where o.id = :id")
    Optional<PurchaseOrder> findForDeletion(@Param("id") UUID id);
}
```

The JPA lock in this example is a data-access consistency choice, not a requirement for `@DomainEvents` to work. Locking capabilities and behavior must match the database in use.

Application service:

```java
import java.time.Clock;
import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderDeletionService {

    private final OrderRepository repository;
    private final Clock clock;

    public OrderDeletionService(
            OrderRepository repository,
            Clock clock
    ) {
        this.repository = repository;
        this.clock = clock;
    }

    @Transactional
    public boolean deleteDraftOrder(UUID orderId, String actorId) {
        Optional<PurchaseOrder> candidate =
                repository.findForDeletion(orderId);

        if (candidate.isEmpty()) {
            return false;
        }

        PurchaseOrder order = candidate.get();

        order.approveDeletion(actorId, clock.instant());

        repository.delete(order);

        return true;
    }
}
```

The application must provide a `Clock` bean, such as `Clock.systemUTC()`, along with corresponding JPA configuration and schema. `actorId` must come from an authoritative identity source in the application; never blindly trust a client-supplied value.

The execution flow has clear steps:

1. Find the order within the transaction.
2. If absent, return `false` and create no deletion-approved event.
3. The aggregate validates state and records the event.
4. Pass that same aggregate to `repository.delete(order)`.
5. Supported repository infrastructure reads the pending events.
6. The transaction completes according to execution outcome.

Do not call `save(order)` merely to "prime" event publication before calling delete. Doing so can publish the event at the save point before the delete statement is executed, confusing timing semantics.

When JPA marks an entity as removed, the Java object can remain in memory so the provider returns the prepared payload. This does not require re-reading the entity from the database after deletion.

## 7. delete(aggregate) still does not guarantee a row was deleted

The aggregate-event publishing hook is not a mechanism for tracking how many rows were deleted in the database.

Having an aggregate instance and a repository call returning normally is not enough to conclude that:

- A row existed immediately before the operation.
- Exactly one row was just deleted.
- All database constraints had already been verified at the time of event publication.
- The outer transaction is guaranteed to commit.

An implementation may defer SQL until flush. An operation may also produce no data change depending on store semantics.

Therefore, avoid doing this:

```text
Construct an object with only an ID
    -> attach an event asserting deletion occurred
    -> call delete(object)
    -> treat the event as proof the row was deleted and committed
```

The example design loads the real aggregate to check rules before deleting. Even so, the event must still be interpreted together with the transaction; it does not replace error handling during flush or commit.

If business logic requires the affected row count as part of the outcome, choose a store-appropriate API or build an operation with an explicit result contract. Never infer affected row count from a listener being called.

## 8. Distinguishing aggregate events from JPA callbacks and database triggers

The mechanisms below can coexist in an application, but have different trigger points:

| Mechanism | Integration point | Primary content |
|---|---|---|
| `@DomainEvents` | Supported repository infrastructure | Events already recorded by the aggregate |
| `@PreRemove`, `@PostRemove` | JPA provider entity lifecycle | Callbacks related to entity removal operations |
| Database trigger | Executes changes in the database per configuration | Logic bound to data operations |
| Custom application listener | Call point designed by the application | Contract defined by the application |

A `deleteById` implementation might load an entity and trigger JPA callbacks. That does not automatically connect JPA callbacks to the `@DomainEvents` provider.

Similarly:

- `@PostRemove` is not a commitment that the transaction has committed.
- Deleting via bulk JPQL can bypass per-entity lifecycle callbacks.
- Cascade remove does not automatically turn every child object into an aggregate root whose domain events are read by a repository.
- Database triggers do not automatically create Spring application events unless an explicit bridge is implemented.

When investigating "the callback ran but the event listener did not", first identify which mechanism is actually involved.

## 9. Batch deletion and specialized delete queries

Having a method name starting with "delete" does not establish a universal aggregate-events contract across every API.

| Delete path | Input | What to understand |
|---|---|---|
| `delete(aggregate)` | One aggregate | Has an instance to read events when integration is supported |
| `deleteAll(aggregates)` | Aggregates | Has the instances; understand module support and semantics |
| `deleteById(id)` | One ID | Do not rely on it to retrieve aggregate events |
| `deleteAllById(ids)` | IDs | A list of IDs is not a list of aggregates with buffers |
| `deleteAll()` with no arguments | Supplies no instances | Do not assume infrastructure will load every aggregate to publish events |
| Bulk query or direct SQL | Query predicate | Does not automatically read each aggregate's provider |

Spring Data JPA also has dedicated batch APIs. Distinguish overloads accepting entities from APIs accepting only IDs, and check which methods integrate aggregate events in your actual version stack.

A batch operation accepting aggregates may give repository infrastructure objects from which to read events, while the underlying bulk SQL still skips per-entity JPA callbacks. These are two independent processing layers.

If you need per-object business rule validation and events, consider:

- Loading the target aggregates in controlled batch sizes.
- Executing valid behavior on each aggregate.
- Using a supported repository path and appropriate transactions.
- Designing memory usage, locking, and failure handling when one object in a batch fails.

If the goal is technical data cleanup by a broad predicate without needing per-row domain events, a bulk delete with its own explicit contract may fit better. Never attach a synthetic summary event claiming "all aggregates accepted deletion" without actually checking each aggregate.

## 10. Event publication timing vs. commit timing

With a transaction wrapping the service, events can be published while the transaction is still open:

```text
Begin transaction
    -> load aggregate
    -> approve deletion and record event
    -> repository.delete(aggregate)
    -> publish application event
    -> continue processing
    -> flush/commit or rollback
```

This diagram shows the general relationship. Exact flush ordering depends on the store and implementation.

A regular listener may already observe the event before commit. If the transaction later rolls back due to a data constraint, side effects such as HTTP calls or sent emails will not automatically disappear.

If you want processing only after the transaction commits, use a transactional listener:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderDeletionObserver {

    private static final System.Logger LOG =
            System.getLogger(OrderDeletionObserver.class.getName());

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT
    )
    public void on(OrderDeletionApproved event) {
        LOG.log(
                System.Logger.Level.INFO,
                "Deletion transaction committed for order "
                        + event.orderId()
        );
    }
}
```

Conditions to remember:

- The event must be published in an appropriate transaction context to register phase-bound listeners.
- By default, a transactional listener does not handle events when there is no transaction.
- `AFTER_COMMIT` does not make sending an external message atomic with the delete operation.
- Errors occurring after commit cannot undo an already completed transaction.

`@AfterDomainEventPublication` only clears the buffer after the repository infrastructure's publication step. It is not an after-commit callback and not a broker acknowledgment.

If cleanup ran and then the transaction rolled back, the object's buffer may already be empty. Do not assume you can keep that same instance and retry as if nothing happened.

## 11. Missing data and repeated delete requests

You must define the business meaning when no aggregate corresponds to the ID.

The service example in this lesson chooses:

```text
Order not found
    -> return false
    -> no aggregate to check rules against
    -> do not publish OrderDeletionApproved
```

This is an application service policy, not a universal rule that every system must fail when deleting an already absent resource again.

If an API chooses idempotent behavior, a subsequent delete request may still be considered complete per the API contract. However, "delete request was accepted" differs from "an existing aggregate was just deleted".

Distinguish the types of information:

| Information to record | Appropriate source |
|---|---|
| User submitted a delete request for an ID | Application service or request logging mechanism |
| Existing aggregate accepted deletion | Behavior on the loaded aggregate |
| Transaction containing the delete committed | Transaction-bound handler or suitable durable storage |
| External consumer finished processing message | Integration flow protocol and state |

Do not emit an extra "aggregate was just deleted" event merely so every repeated delete request yields an event of the same name.

If deduplication is needed, `eventId` can serve as supporting data, but you also need state persistence and execution-tracking policies. Generating a new UUID on every retry does not by itself identify that two attempts belong to the same business request.

## 12. When events need to leave the process

One risk in deletion flows is that the original record disappears, while external notifications still need to be sent or retried.

If you only hold the payload in memory and send after commit, the process can crash between commit and sending. Application events do not automatically recover missing work.

A design can use a transactional outbox:

```text
Same database transaction
    -> validate aggregate
    -> delete aggregate
    -> save outbox payload
    -> commit

Separate relay
    -> read outbox
    -> send message
    -> manage retries and processing status
```

The key point is that the outbox record is saved in the same transaction as the deletion. If you wait until `AFTER_COMMIT` to save the outbox record, the two operations are no longer atomic because the transaction has ended.

The outbox payload must contain enough facts to process once the aggregate no longer exists. Also design the lifecycle and data relationships so the outbox is not cascade-deleted alongside the aggregate.

This is an additional mechanism that must be implemented explicitly. `@DomainEvents` does not create an outbox, store events, or guarantee exactly-once delivery.

With soft delete, the aggregate still exists and transitions to a deleted-marked state. In that case, you can design a distinct behavior and event, then save via a supported repository path. Changing the deletion model does not magically give `deleteById` aggregate-event publishing capability.

## 13. Verifying proper behavior in the application

### 13.1. Aggregate-level testing

Pure object logic tests can include:

1. A draft order approves deletion and supplies exactly one event.
2. The payload contains the expected order ID, customer, actor, and timestamp.
3. An order in a non-deletable status throws before recording an event.
4. The provider does not generate extra events when read multiple times.
5. Cleanup returns the event collection to empty.

These tests do not prove that Spring repositories automatically publish events.

### 13.2. Repository integration testing

Use a real Spring-created repository with an appropriate store. A mock repository does not carry the aggregate-event publishing interceptor.

Useful scenarios:

| Scenario | What to observe |
|---|---|
| Load aggregate, record event, call `delete(aggregate)` | Event is published via supported integration |
| Call `deleteById(id)` only | Do not rely on it to pick up pending aggregate events |
| Prepare event on object, then still call `deleteById(id)` | The object existing in memory does not replace the integration path |
| Aggregate not found in sample service | No deletion-approved event |
| Delete via bulk query | Does not automatically read each aggregate's provider |
| Transaction rolls back | After-commit listener does not run as a successful commit |
| Real commit | Data and phase-bound listeners reflect committed outcome |

With JPA, complete flush or commit when the scenario requires it so you do not confuse marking an entity removed in memory with the database accepting the operation.

An integration test that automatically rolls back at the end is insufficient to verify an `AFTER_COMMIT` listener. To test that phase, you need an actual commit scenario.

### 13.3. Concurrency and failure testing

Transactions do not automatically solve every concurrency issue. Choose and test an appropriate consistency mechanism, such as locking as in the JPA example or store-specific version checks.

Also know what the application does when:

- The order changes status while another request tries to delete it.
- The database rejects deletion due to referential constraints.
- A synchronous listener throws an exception.
- The transaction fails after the event buffer was cleared.
- The process crashes after commit but before sending the notification.

Those scenarios verify business policy and flow reliability; they do not change the root reason why `deleteById` lacks an aggregate instance.

## 14. Quick diagnostics

| Symptom | What to check |
|---|---|
| Deletion succeeds but no event received | Did you call `deleteById`, a bulk query, or a repository path taking the aggregate? |
| SELECT runs before DELETE yet still no event | Are you confusing an implementation detail with the aggregate events contract? |
| `@PreRemove` runs but event listener does not | Are JPA callbacks and Commons providers being treated as the same mechanism? |
| Calling `delete(aggregate)` produces no event | Did the aggregate actually record the event and does the provider return the right collection? |
| Prepared event then deleted by ID | Did you pass the exact aggregate holding the event into a supported path? |
| Event received yet transaction rolled back | Did the listener run before commit? |
| Post-commit listener missing data | Did the payload depend on reloading an already deleted aggregate? |
| Behavior differs after changing stores or switching to reactive | Does the target module integrate the same repository hook and execution model? |

Do not apply the synchronous JPA repository example unchanged to every store or reactive publisher. Verify the actual module, method, and execution timing; a shared Commons abstraction does not guarantee every implementation shares the same lifecycle.

## 15. Practice exercise

Build an aggregate deletion flow with an explicit business rule:

1. Choose a store and state clearly the condition permitting deletion.
2. Design an event carrying sufficient facts before data is deleted.
3. Have the aggregate validate rules and record the event.
4. Load the aggregate in the service and call `delete(aggregate)` through a supported repository.
5. Choose an explicit policy when the record is not found.
6. Compare against calling `deleteById(id)` and explain the input difference.
7. Observe the timing of regular listeners vs. post-commit listeners.
8. If out-of-process delivery is needed, describe how to durably store outbound data and handle retries.

The key takeaway is: **the ID identifies the object to delete, whereas the aggregate instance supplies business state and pending events**. `deleteById` does not share the same aggregate-event publishing conditions because its contract does not carry that aggregate across the integration point; whether an implementation loads the entity internally does not create an equivalent guarantee.