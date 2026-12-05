# The Role of Domain Events in the Aggregate Model

An aggregate does not just hold state. It also performs transitions with business meaning: an order is confirmed, a contract is renewed, a credit limit is adjusted. **Domain events** describe what happened after the model accepted such a transition.

In Spring Data Commons, an aggregate root can record events awaiting publication. When a supported repository call goes through Spring Data's integration mechanism, these events can be published through Spring's application event infrastructure.

That mechanism helps the domain model express business facts and allows other components to react to them. However, **publishing an event does not mean the transaction has committed, the message has been durably stored, or an external system has processed it successfully**.

This lesson belongs to the **Aggregate Events** chapter of the **SPRING_DATA_COMMONS** module. The content connects domain events with the Repository and CRUD abstractions, how repositories are extended, event metadata, and the integration limits of each data store type.

## 1. Starting from the aggregate boundary

### 1.1. The aggregate is a rule-protecting boundary

An aggregate consists of related objects manipulated through an aggregate root. The root is responsible for upholding consistency rules inside that boundary.

For example, a `PurchaseOrder` aggregate may be responsible for these rules:

- An order can only be confirmed when it is in the draft state.
- An order must have at least one line item.
- The total amount must satisfy business conditions to be confirmed.
- Upon successful confirmation, the status transitions to `CONFIRMED`.

A business call should go through the root:

```java
order.confirm(now);
```

instead of letting external code assign the status directly:

```java
order.setStatus(CONFIRMED);
```

In the first approach, the model has a clear place to check rules, change state, and record events. In the second approach, updating data can bypass business meaning.

An aggregate is a domain design boundary. Whether persisting its entire state is actually atomic still depends on the mapping, transaction manager, and capabilities of the data store. Calling a class an aggregate does not by itself create transactional guarantees.

### 1.2. Events arise after the model accepts an action

For an order confirmation command, the sequence in the domain is:

```text
Receive confirmation request
        |
        v
Check status and business conditions
        |
        +-- Invalid --> Reject, do not record OrderConfirmed
        |
        v
Change status to CONFIRMED
        |
        v
Record OrderConfirmed event awaiting publication
```

The `OrderConfirmed` event states that the aggregate accepted the confirmation transition in memory. When this transition happens inside an uncommitted transaction, whether it becomes durable state still depends on the transaction outcome.

Therefore, event consumers must understand which phase they are invoked in. Do not use an event emitted before commit to assert that the order already exists durably in the database.

## 2. Distinguishing commands, domain events, and persistence events

| Concept | Example | Meaning |
| --- | --- | --- |
| Command | `ConfirmOrder` | Request the system to attempt an action |
| Domain event | `OrderConfirmed` | Record a business transition that the model has accepted |
| Persistence event/callback | Callback before or after saving | Reflect a stage of the persistence mechanism |
| Integration event | `OrderConfirmedV1` sent to another system | Message contract for an integration boundary |

### 2.1. A command can fail

`ConfirmOrder` does not guarantee that the order will be confirmed. It may be rejected because the order is already cancelled or has no items.

Event names should use a form that describes what happened:

```text
OrderConfirmed
OrderCancelled
CreditLimitChanged
```

Avoid naming an event like an unfulfilled request:

```text
PleaseConfirmOrder
SendConfirmationEmail
```

`SendConfirmationEmail` is better suited as a command sent to a mail component. `OrderConfirmed` allows multiple components to independently decide how to react to that business fact.

### 2.2. Saving successfully does not fully describe the business action

A saved entity can be the result of many situations:

- Creating a draft order.
- Updating the shipping address.
- Confirming the order.
- Correcting data during operations.

If every `save` were interpreted as `OrderConfirmed`, the event model would be wrong. **Business methods decide which event occurred; the repository provides an integration point to publish the recorded events.**

### 2.3. A domain event is not automatically an integration event

Internal events can use type names and data shapes suited to the current model. Outbound messages usually need a more stable contract: schema version, message identifier, timestamp, compatibility rules, and a policy for excluding sensitive data.

You can transform a domain event into an integration event. There is no need to force every internal event to become a public API for other systems.

## 3. How events help an aggregate coordinate with the rest of the system

### 3.1. Keeping the aggregate focused on its own rules

After confirming an order, the application might need to:

- Record the change in a read model for reporting.
- Schedule sending a notification.
- Trigger a subsequent step in a workflow.
- Produce an integration message for another system.

The aggregate does not need to hold dependencies on an email client, message broker, or reporting system just to perform these reactions. It can record an event, while components outside the aggregate handle their respective parts.

This clarifies the division of responsibilities:

```text
Aggregate: check rules, change state, record facts
Application service: orchestrate the use case and transaction boundary
Repository: save the aggregate and participate in the supported publication mechanism
Listener/handler: react to the event according to the application contract
```

### 3.2. Do not move critical invariants out of the root

Suppose the rule is that an order must not be confirmed if the total amount is invalid. That check must live on the confirmation execution path, before recording `OrderConfirmed`.

You should not change the state first and hope a listener detects the invalid total and fixes it. A listener may be configured to run after commit, run asynchronously, or fail independently.

For rules spanning multiple aggregates, you must explicitly decide:

- Is immediate consistency required?
- Can a pending state be represented?
- Is a multi-step process with compensating actions needed?

For example, if inventory needs to be verified before accepting an order, a state like `PENDING_STOCK` may be more appropriate than publishing `OrderConfirmed` and only later discovering there is no stock. Event names must accurately reflect the business commitment at the time they are raised.

### 3.3. Not every operation needs an event

Events are useful when a meaningful change occurs that other components need to know about. There is no need to emit a domain event for every setter, every repository read, or every display-formatting adjustment.

If a collaborator must return a result immediately for the use case to proceed, an explicit Java method call can be easier to understand. Using events should clarify business relationships, not create a hard-to-trace control flow.

## 4. Recording events with Spring Data Commons

### 4.1. Two core annotations

Spring Data Commons provides:

| API | Role |
| --- | --- |
| `@DomainEvents` | Marks a method on the aggregate root that provides events to publish |
| `@AfterDomainEventPublication` | Marks a cleanup method invoked after the publication mechanism runs |
| `AbstractAggregateRoot` | Support class that holds the list of pending events and implements the corresponding hooks |

A manual implementation might contain methods like this:

```java
private final List<Object> pendingEvents = new ArrayList<>();

@DomainEvents
Collection<Object> domainEvents() {
    return List.copyOf(pendingEvents);
}

@AfterDomainEventPublication
void clearDomainEvents() {
    pendingEvents.clear();
}
```

These annotations belong to the `org.springframework.data.domain` package. This example only shows collecting and clearing events; when used in a real entity, the transient event list must be excluded from persistence mapping according to the store's mechanism.

The `@DomainEvents` method takes no arguments and returns a single event or a collection of events. The annotation is placed on the aggregate's event-providing method, not on the event class.

The `@AfterDomainEventPublication` method also takes no arguments. It typically clears the published events to prevent re-emitting them on a subsequent save of the same object.

### 4.2. Clearing events is not a commit confirmation

The name `@AfterDomainEventPublication` refers to **publication**, not transaction commit.

After the cleanup callback has run, the transaction can still fail at a later stage. An empty in-memory event list does not prove that:

- The data has committed.
- Post-commit listeners have finished running.
- The message has reached the message broker.
- All consumers have processed it successfully.

Do not treat this list as a durable delivery queue.

### 4.3. `AbstractAggregateRoot` reduces boilerplate

Instead of managing the list and annotations manually, an aggregate can extend:

```java
AbstractAggregateRoot<PurchaseOrder>
```

Inside a business method, call:

```java
registerEvent(event);
```

to record an event awaiting publication. `registerEvent` does not call the repository itself and does not send messages externally.

This is a convenience base class, not a mandatory requirement of aggregate design. If you need to extend another class or want full control over event collection, you can use the two annotations directly.

## 5. Example: confirming an order

The code snippets below use modern Java `record` syntax and focus on the domain model and the repository integration point. In practice, you must add entity mapping for your store, repository configuration, and the appropriate transaction manager.

### 5.1. Designing an immutable event

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        BigDecimal total,
        String currency,
        Instant occurredAt
) {
}
```

Field meanings:

| Field | Purpose |
| --- | --- |
| `eventId` | Distinguishes this event occurrence, supporting duplicate detection |
| `orderId` | Identifies the aggregate that changed |
| `customerId` | Provides a related identifier needed by handlers |
| `total`, `currency` | Snapshot of business data at confirmation time |
| `occurredAt` | Timestamp when the business action was recorded |

`occurredAt` is not the commit timestamp. A random UUID also does not establish business ordering across multiple events.

The example uses immutable value types such as `UUID`, `BigDecimal`, `String`, and `Instant`. If an event contains a list or mutable object, create an appropriate snapshot; a `record` with a `List` field does not automatically guarantee deep immutability.

### 5.2. The root changes state and records the event

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.domain.AbstractAggregateRoot;

public class PurchaseOrder extends AbstractAggregateRoot<PurchaseOrder> {

    public enum Status {
        DRAFT,
        CONFIRMED
    }

    private final UUID id;
    private final UUID customerId;
    private final BigDecimal total;
    private final String currency;
    private final int itemCount;
    private Status status;

    public PurchaseOrder(
            UUID id,
            UUID customerId,
            BigDecimal total,
            String currency,
            int itemCount
    ) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.total = Objects.requireNonNull(total);
        this.currency = Objects.requireNonNull(currency);
        this.itemCount = itemCount;
        this.status = Status.DRAFT;
    }

    public void confirm(Instant now) {
        Objects.requireNonNull(now);

        if (status != Status.DRAFT) {
            throw new IllegalStateException("Order is not a draft");
        }
        if (itemCount <= 0) {
            throw new IllegalStateException("Order has no items");
        }
        if (total.signum() <= 0) {
            throw new IllegalStateException("Order total must be positive");
        }
        if (currency.isBlank()) {
            throw new IllegalStateException("Currency is required");
        }

        status = Status.CONFIRMED;

        registerEvent(new OrderConfirmed(
                UUID.randomUUID(),
                id,
                customerId,
                total,
                currency,
                now
        ));
    }

    public UUID getId() {
        return id;
    }

    public Status getStatus() {
        return status;
    }
}
```

The positive total rule is an assumption of this example; a system that allows free orders might need a different rule.

Points to observe:

1. `confirm` enforces invariants and performs the state transition.
2. The event is registered only after all example preconditions are accepted.
3. The aggregate does not call an email service, broker, or repository.
4. Time is passed in as an argument, making the domain code easy to test with a fixed instant.
5. The order ID already exists before the event is created.

If the store assigns IDs on save, do not assume the ID already exists when calling `registerEvent`. You must design the timing of event creation or the ID assignment strategy accordingly. Similarly, a version updated by persistence may not yet be available when the model creates the event.

The model above stores `itemCount` and `total` to keep the example concise. In a real aggregate with line items, the root needs to manage them and maintain the aggregated values according to domain rules.

### 5.3. Application service orchestrating the use case

Illustrative repository:

```java
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface PurchaseOrderRepository
        extends CrudRepository<PurchaseOrder, UUID> {
}
```

Application service:

```java
import java.time.Clock;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConfirmOrderService {

    private final PurchaseOrderRepository orders;
    private final Clock clock;

    public ConfirmOrderService(PurchaseOrderRepository orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found: " + orderId
                ));

        order.confirm(clock.instant());
        orders.save(order);
    }
}
```

This example assumes `Clock` is declared as a bean, the domain object is properly mapped for the store, and the service method is invoked through Spring's transactional proxy. `@Transactional` only takes effect according to the actual infrastructure configuration; this annotation does not automatically provide transactions for every kind of data store.

With a repository proxy and a module that supports domain events, `save(order)` is the point where Spring Data collects events from the passed aggregate and publishes them.

For JPA, modifying a managed entity can be persisted via dirty checking. However, **dirty checking and triggering the repository's domain event mechanism are two different things**. Do not assume that every flush or every change detected by JPA causes Spring Data to invoke `@DomainEvents` methods.

## 6. Lifecycle: record, save, publish, commit

A common flow with a transactional service can be read as follows:

```text
Begin transaction
        |
        v
Load aggregate
        |
        v
order.confirm(...) -> change state + hold pending event
        |
        v
repository.save(order)
        |
        v
Repository mechanism publishes events via Spring
        |
        +--> Regular listener may run immediately
        |
        +--> Transactional listener registers for the selected phase
        |
        v
Clear event list after publication
        |
        v
Transaction continues and attempts commit
        |
        +-- Rollback --> no AFTER_COMMIT execution
        |
        +-- Commit succeeds --> AFTER_COMMIT execution
```

This diagram describes the typical synchronous case to distinguish the milestones. Do not use it to infer that every store has already issued the write command to the database or finished flushing before regular listeners run.

### 6.1. Without a transaction, there is no commit guarantee per the diagram

A repository call might have its own transaction, join an outer transaction, or run under another store-specific capability. Transaction timing and scope must be determined in the concrete application.

If a use case requires multiple operations within the same transaction, place the orchestration boundary on the service and configure an appropriate transaction manager. Do not assume a shared transaction merely because all operations use Repository interfaces.

### 6.2. Rollback does not restore in-memory objects

When a transaction rolls back, database state may be reverted according to transaction capabilities. However, the `PurchaseOrder` object held in memory may still have `CONFIRMED` status and an already cleared event list.

Do not treat rollback as an automatic mechanism that restores every Java field. When retrying a transaction, reload durable state and re-execute the use case according to the designed retry, concurrency, and idempotency policies.

## 7. When do listeners run?

### 7.1. `@EventListener`: reacting to publication

A regular listener can receive events using:

```java
@EventListener
public void on(OrderConfirmed event) {
    // Internal processing per the application contract.
}
```

In Spring's default application event configuration, regular listeners are invoked synchronously on the publishing thread. If the application configures an executor or asynchronous mechanism, execution characteristics may change.

On a synchronous flow, the listener may run before the service transaction commits. An unhandled error thrown by the listener can propagate back out of the repository call and affect the transaction outcome, depending on the exception type and rollback rules.

Do not use this hook to send an irreversible email while assuming the subsequent transaction is guaranteed to succeed.

### 7.2. `@TransactionalEventListener`: binding to a transaction phase

When an appropriate transaction exists, a listener can register to run after commit:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderConfirmationObserver {

    private static final Logger log =
            LoggerFactory.getLogger(OrderConfirmationObserver.class);

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(OrderConfirmed event) {
        log.info("Order committed: orderId={}, eventId={}",
                event.orderId(), event.eventId());
    }
}
```

This example only illustrates observation timing; logging is not a durable event delivery mechanism.

Common phases:

| Phase | Purpose |
| --- | --- |
| `BEFORE_COMMIT` | Process before the transaction commits |
| `AFTER_COMMIT` | Process after commit succeeds |
| `AFTER_ROLLBACK` | React on rollback |
| `AFTER_COMPLETION` | React when the transaction finishes, covering both commit and rollback |

With `@TransactionalEventListener`'s default configuration, if no suitable transaction is active, the listener is not invoked like a regular listener. Enabling `fallbackExecution` changes this behavior and should be done deliberately.

### 7.3. Failures can still happen after commit

`AFTER_COMMIT` solves the **timing** question, not the entire **reliability** question.

If the process stops after commit but before sending a notification, the notification can be lost. If it sends successfully and the process crashes before recording the result, a retry may send a duplicate.

If a post-commit listener needs to write additional data, do not assume it still has a writable transaction that can commit alongside the one that just ended. You need to design a new transaction or a suitable separate processing mechanism. When using `REQUIRES_NEW`, you must also ensure the call goes through the transactional proxy properly.

`@Async` can decouple execution time from the calling thread, but it does not automatically add durable persistence, retries, or a shared transaction.

## 8. When durable delivery is needed: the outbox pattern

If a notification must reliably be delivered to another system, relying solely on the aggregate's in-memory event list and an in-memory listener is usually insufficient.

One design approach is the transactional outbox:

```text
Within the same effective transaction:
    Save aggregate state
    Save outbox record for the message to be sent
                  |
                  v
                Commit
                  |
                  v
Relay reads outbox and sends to broker
                  |
                  v
Consumer handles potential redelivery of the same message
```

The point of this design is that business state and the intent to send a message are persisted durably together. That guarantee only holds if both write operations genuinely participate in the same transaction supported by the data store.

An implementation may use a synchronous in-transaction listener to convert a domain event into an outbox record. When doing so, verify that the listener and outbox repository join the current transaction; the annotation name alone does not prove atomicity.

Do not write to the outbox inside `AFTER_COMMIT` and claim it is atomic with the aggregate update: the aggregate's transaction has already ended before that step.

An outbox also requires:

- A policy for polling and processing unsent records.
- Retries when the broker or network fails.
- Message identification via a stable ID on redelivery.
- Monitoring for failures and backlog.
- Idempotent consumers according to the processing contract.

An outbox does not automatically turn the entire system into exactly-once processing. In many designs, consumers must still tolerate duplicate deliveries.

This is an architectural extension when requirements demand it; it is not a capability provided automatically by `AbstractAggregateRoot` alone.

## 9. Designing event payloads and metadata

### 9.1. Use deliberate snapshots

Avoid creating events that merely hold a reference to a mutable entity:

```java
record OrderConfirmed(PurchaseOrder order) {
}
```

Problems that can arise:

- Listeners read newer state than at the moment the event occurred.
- Lazy associations are no longer accessible outside the persistence context.
- Serialization drags along a large object graph.
- The payload inadvertently exposes unnecessary data.
- Consumers become coupled to internal entity structure.

Instead, select the immutable identifiers and values that handlers actually need.

Not every event must carry a full snapshot. It can carry only an ID and re-read state if the consumer accepts seeing the latest state. What matters is knowing whether you need **state at the time of the event** or **latest state**.

### 9.2. Choose metadata based on actual needs

| Metadata | When useful |
| --- | --- |
| `eventId` | Detecting duplicates, tracking a specific emission |
| `aggregateId` | Correlating with the source aggregate |
| `occurredAt` | Expressing the business timestamp |
| `aggregateVersion` or sequence | Checking order when an explicit versioning strategy exists |
| `correlationId` | Tracing steps within the same processing flow |
| `causationId` | Linking an event to the command or event that caused it |
| `tenantId` | Isolation and routing in multi-tenant systems |
| `schemaVersion` | Managing integration message contracts |

Do not add metadata just to check off a list. Every field should have a clear source, meaning, and consumer.

In particular, do not rely on timestamps as proof of absolute ordering across machines. If consumers need per-aggregate ordering, design sequences, optimistic locking, and corresponding transport mechanisms; `occurredAt` is not enough.

### 9.3. Avoid assuming thread-bound data is always available

Metadata such as the acting user or tenant often comes from an authenticated application context. The aggregate does not necessarily need to access the security context or `ThreadLocal` itself to fetch them.

If metadata needs to be included in an event, pass the values or domain context deliberately from the orchestration layer. In asynchronous or reactive processing, do not assume data bound to the synchronous thread still exists.

## 10. Repositories, CRUD, and store-specific limits

### 10.1. Calls must go through supported mechanisms

Calls like `save` and `saveAll` are typical integration points for aggregate domain events on supported Spring Data repositories.

Do not assume this mechanism runs with:

- A repository object instantiated manually via `new`, bypassing the proxy infrastructure.
- Directly executed SQL statements.
- A bulk update that does not load the aggregate.
- An operation using a separate template/client to write data.
- A repository fragment whose execution path bypasses the required hook.

If you extend a repository or use custom write methods, explicitly verify whether it still collects and publishes aggregate events.

### 10.2. `deleteById` does not supply an aggregate to this mechanism

The event mechanism attached to an aggregate needs the object instance to read its recorded events. A call that only passes an ID, such as `deleteById`, should not be treated as an automatic publication point for aggregate events.

If the business action is cancelling an order, the model typically needs a method like:

```java
order.cancel(reason, now);
```

to check rules, transition state, and record `OrderCancelled`. Then persist the change according to the use case.

Business cancellation is not automatically equivalent to physically deleting a record. If physical deletion and event publication are truly required, check which delete methods the module supports, which objects are passed in, and what transaction surrounds them.

### 10.3. Same abstraction does not mean same storage capabilities

| Aspect | Question to determine |
| --- | --- |
| Aggregate mapping | How many records/documents are the root and its components written to? |
| Transaction | What atomic scope is supported by the store and current configuration? |
| Repository method | Which methods actually trigger the domain event mechanism? |
| Optimistic locking | How are conflicts between two concurrent commands detected? |
| Reactive | Under which model are transactional context and events propagated? |
| Bulk operation | Does it load aggregates and execute domain behavior? |

Spring Data Commons provides the shared abstraction, while store modules decide how to integrate with concrete persistence mechanisms. Do not assume identical behavior across JPA, JDBC, MongoDB, and other modules solely because they share the method name `save`.

## 11. Idempotency, concurrency, and replayability

### 11.1. Preventing duplicate events from repeated `save` calls

If an aggregate retains an event after publication, a subsequent `save` of the same object can re-publish it. This is why events must be cleared via the callback or support class.

However, clearing the list only addresses one in-memory source of duplicates. It does not handle duplicates from network issues, broker send retries, or consumers redelivering messages.

### 11.2. Duplicate commands differ from duplicate deliveries

Two situations require separate handling:

| Situation | Required policy |
| --- | --- |
| Client resends `ConfirmOrder` | Decide whether to return the prior result, reject, or use a command ID for deduplication |
| Consumer receives the same `OrderConfirmed` again | Identify the event/message ID and avoid repeating business side effects |

In the example, calling `confirm` a second time is rejected because the status is no longer `DRAFT`. That is a policy for rejecting repeated operations; it is not yet a complete idempotency protocol allowing a client to receive the same success result back.

If a consumer needs deduplication, it can persist a processed key consisting of the consumer identifier and event ID. Recording that key and updating the consumer's state must share an appropriate atomic boundary, otherwise a failure window remains.

### 11.3. Concurrent commands require conflict control

Two transactions can read the same draft order concurrently and both attempt to confirm it. Checking `status == DRAFT` in each transaction's memory is insufficient to stop both from proceeding.

You may need optimistic locking or another store-level concurrency mechanism. If one transaction loses due to a version conflict, irreversible side effects performed earlier remain a problem. This is another reason to distinguish pre-commit publication from messages sent after state is durably persisted.

Do not use the presence of a domain event as a substitute for locks, versions, or consistency constraints in the data store.

## 12. What aggregate events do not provide out of the box

- They do not automatically turn a CRUD model into event sourcing. Event sourcing requires storing an event stream as the source of truth and rebuilding state according to a dedicated design.
- They do not mandate CQRS. An application can still share a single read and write model.
- They do not automatically send events to Kafka, RabbitMQ, or another broker.
- They do not automatically provide retries, dead-letter queues, or event storage.
- They do not automatically create distributed transactions across multiple data stores.
- They do not replace auditing. Fields like `createdBy` and `lastModifiedDate` versus an event like `OrderConfirmed` answer different questions.
- They do not guarantee projections or read models are updated immediately if handlers run post-commit or asynchronously.

These capabilities can be added, but they require specific components and contracts beyond the basic aggregate events mechanism.

## 13. Practice scenario and verification criteria

### 13.1. Hands-on exercise

Build the order confirmation use case following the example and execute in order:

1. Complete the `PurchaseOrder` mapping for a specific store.
2. Configure the appropriate repository and transaction manager.
3. Record `OrderConfirmed` from the `confirm` method.
4. Add a regular observer to observe publication.
5. Add an `AFTER_COMMIT` observer to observe successful transactions.
6. Create a scenario that causes the transaction to roll back after the repository publishes the event.
7. Compare persisted state, in-memory object state, and which observers ran.

The goal is to see the distinct milestones, not merely count listener invocations.

### 13.2. Verification matrix in the practice project

| Scenario | What to verify |
| --- | --- |
| Valid draft order is confirmed | Status changes and one event is recorded |
| Order with no items | Does not transition to confirmed and does not record a success event |
| Saving an order with no new business change | Does not spontaneously create another `OrderConfirmed` |
| Saving the same object again after publication | Published list was cleared according to the active mechanism |
| Transaction rollback | No committed updates and the `AFTER_COMMIT` observer does not process that success |
| Synchronous listener throws an error | Observe the exception and actual rollback behavior |
| Two concurrent confirmation transactions | Conflict is handled according to the chosen concurrency mechanism |
| Consumer receives an event again | Side effects are not repeated outside allowed policy |
| Writing via bulk update or direct client | Do not assume the aggregate events mechanism ran |

In tests where the transaction automatically rolls back at the end, `AFTER_COMMIT` listeners typically do not run as they would in a successful commit flow. Control the test's transaction boundaries to match the behavior you want to observe.

### 13.3. Self-assessment questions

1. Why should `OrderConfirmed` be created inside domain behavior rather than on every repository `save`?
2. Why does the event-clearing callback not prove data has committed?
3. When must a listener run inside the current transaction, and when should it run after commit?
4. Why is `AFTER_COMMIT` still not enough to guarantee an email or message is always sent?
5. Why can keeping the raw entity in the payload change the event's meaning over time?
6. If a use case writes directly using SQL, who is responsible for upholding the event contract?
7. When a consumer receives a redelivered message, what does the event ID help with and what does it still not solve?

## 14. Key takeaways

- Aggregates protect invariants; domain events describe a meaningful transition the model has accepted.
- The root records events, the application service orchestrates, and the repository participates in publication per its integration capabilities.
- `@DomainEvents`, `@AfterDomainEventPublication`, and `AbstractAggregateRoot` support collecting, publishing, and clearing transient events.
- Publication, transaction commit, and durable delivery are distinct milestones.
- Listeners must be chosen according to timing, transactional requirements, and the use case's failure policy.
- Payloads should express the business fact using stable data; metadata should carry clear meaning.
- When reliable integration is needed, add durable storage, retries, and idempotency using an appropriate design such as an outbox.
- Always evaluate store capabilities, repository methods, and actual transaction boundaries before relying on event behavior.