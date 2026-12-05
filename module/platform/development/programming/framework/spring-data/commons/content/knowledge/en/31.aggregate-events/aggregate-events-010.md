# Duplicate Events, Rollback, and Reliability Limits of Application Memory

An aggregate can record domain events when business state changes, and rely on a Spring Data repository to publish those events. This mechanism decouples aggregate behavior from reactions such as recording history or sending notifications. However, an event list inside a Java object is still just in-memory data: it can be published again, cleared before the transaction completes, or lost when the process stops.

Within the scope of **Spring Data Commons**, this lesson explains the relationship between aggregate events, repositories, transactions, and reliability. Contracts such as `@DomainEvents`, `@AfterDomainEventPublication`, and `AbstractAggregateRoot` provide shared integration capabilities; they do not by themselves create durable queues, distributed transactions, or exactly-once processing guarantees. How aggregates are persisted and what transaction support exists still depend on the concrete module and data store.

## 1. Distinguishing milestones often lumped together as "event sent"

Consider the order confirmation business flow. After status transitions from `DRAFT` to `CONFIRMED`, the aggregate records an `OrderConfirmed`.

There are at least six distinct milestones:

| Milestone | What just happened | What cannot yet be concluded |
|---|---|---|
| Recorded in aggregate | Event was added to the Java object's collection | Event was saved or published |
| Repository called | Persistence flow went through an event-integrating method | Transaction committed |
| Published to application event publisher | Event was handed to in-app event infrastructure | All side effects completed |
| Event-clearing callback invoked | Aggregate's pending event collection was cleared | Transaction succeeded or consumers received it |
| Transaction committed | Changes in the transaction became durable per the store | Broker or external services processed it |
| Consumer finished | One recipient performed a specific side effect | All recipients finished, or there will be no redelivery |

Using a single `published = true` flag to represent all six milestones above easily hides critical failure windows.

## 2. What does Spring Data Commons provide?

### 2.1. Event collection on the aggregate

An aggregate can expose an event collection through a method annotated with `@DomainEvents`. A method annotated with `@AfterDomainEventPublication` allows clearing the collection after the infrastructure publishes the events.

`AbstractAggregateRoot<A>` provides a built-in implementation pattern for registering and clearing events. The domain example below only illustrates behavior and events; ID mapping, persistence constructors, and module-specific requirements must be added separately.

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.domain.AbstractAggregateRoot;

record ConfirmOrder(UUID commandId, UUID eventId) {
}

record OrderConfirmed(
        UUID eventId,
        String orderId,
        UUID commandId,
        Instant occurredAt) {
}

public final class Order extends AbstractAggregateRoot<Order> {

    private final String id;
    private String status = "DRAFT";

    public Order(String id) {
        this.id = id;
    }

    public void confirm(ConfirmOrder command, Instant now) {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException("Order is not in draft state");
        }

        status = "CONFIRMED";
        registerEvent(new OrderConfirmed(
                command.eventId(),
                id,
                command.commandId(),
                now));
    }
}
```

After `confirm(...)`, the new event resides only in the `Order` instance's memory. Calling `registerEvent(...)` does not write the event to the database, call a broker, or commit the order.

The identifiers serve distinct roles:

- `orderId` identifies the aggregate.
- `commandId` identifies the business request to help prevent re-executing the same request.
- `eventId` identifies a specific event to help prevent reprocessing the same event.
- `occurredAt` records the business timestamp chosen by the application; it does not replace deduplication identifiers.

The example accepts `eventId` from the command to clarify identifier boundaries. In a real system, the application may generate and store the command–event relationship elsewhere. A command producing multiple events needs distinct, deterministically designed `eventId` values; never share one ID across all events of that command.

### 2.2. Publication tied to repository call paths

Repository methods integrated by Spring Data can extract events from the aggregate and publish them after executing the repository operation. Use the exact methods, modules, and aggregate instances supported by that mechanism.

Do not assume every state change automatically publishes events:

- Calling a domain method in memory is insufficient to trigger publication via the repository.
- Dirty checking, direct update queries, or driver operations may bypass this publication path.
- An ID-only operation like `deleteById(...)` does not supply an aggregate instance from which to read the event collection; never assume it behaves like an operation accepting an aggregate.

When a service transaction wraps the repository, the repository operation may already have returned while the transaction has not yet committed. Publication and transaction ordering must be understood from the actual call path, not from the name `save()`.

### 2.3. Clearing the collection is not delivery confirmation

With the `AbstractAggregateRoot` pattern, the post-publication callback clears registered events. Its main purpose is to avoid keeping the same list on the instance for subsequent saves.

This callback is not:

- Confirmation that a broker persisted the message.
- Confirmation that asynchronous listeners finished running.
- Confirmation that the transaction committed.
- A durable checkpoint for recovery after a restart.

If a post-commit listener exists, the initial publication call may simply register handling for the corresponding transaction phase. The collection on the aggregate may already be cleared before that listener actually runs.

## 3. Why can duplicate events appear?

### 3.1. One listener caused side effects before a later error occurred

Suppose an event is published to synchronous listeners. An execution path might look like:

```text
1. Listener sends confirmation email successfully.
2. Another listener throws an exception.
3. Publication call ends with an error.
4. Outer transaction rolls back if the error triggers rollback.
5. Application retries the command.
6. Confirmation email is sent a second time.
```

The email in step 1 is not part of the database transaction, so rollback cannot take it back. If the error stops the publication flow before the collection-clearing callback, pending events may also remain on the instance and be published again if the instance is reused.

You do not need to assume a specific listener order to see the risk: it only takes one side effect happening before a later error. If business logic depends on listener ordering, design and configure ordering explicitly; ordering still does not turn independent side effects into one shared transaction.

### 3.2. Retries recreate events

When a transaction fails, a retry typically reloads the aggregate and re-executes the business behavior. That behavior may produce the same business event again.

Two forms of duplication must be distinguished:

| Duplication form | Example | Control mechanism |
|---|---|---|
| Same event identifier redelivered | `eventId = E1` arrives twice | Consumer deduplication/inbox keyed by `eventId` |
| Same business intent creates events with different IDs | Retrying command C1 creates E1 then E2 | Command idempotency and stable event-generation rules |

A consumer deduplicating solely by `eventId` will not know E1 and E2 actually came from the same request if the producer generates a new ID on every retry. Conversely, assigning the same ID to two genuinely distinct events can cause the consumer to drop valid work.

Identifiers must bind to business meaning and be persisted durably at the retry boundary, not merely held in a local variable for the current call. If the same `eventId` is resent, its contents must also remain consistent; never reuse an old ID for a payload with a new meaning.

### 3.3. Unintentionally resent commands

Browser timeouts, gateway retries, or user double-clicks can trigger a new execution even when the first attempt committed. Checking `CONFIRMED` status in the domain protects state rules, yet does not provide a policy for returning the prior result of an already handled command.

An idempotent design usually needs to store `commandId`, the corresponding result, or enough information to recognize the prior request within the same consistency boundary as the business change. Upon receiving the same command again, the application returns the stored result or handles it per convention instead of executing a new business action.

### 3.4. Sending to a broker carries an uncertainty window

A publisher may send successfully yet fail to receive the acknowledgment due to a dropped connection. On retry, the broker or consumer may see the message a second time. "Did not receive a response" does not prove the first send failed.

Even when a broker supports certain deduplication features, define that guarantee's exact scope clearly. It does not automatically cover producer commands, consumer database updates, and calls to external services.

## 4. Rollback does not revert Java memory

This is the central point when combining transactions with aggregate events. A transaction manager can roll back changes in transactional resources, but it does not automatically roll back every field or collection in Java objects.

With a transaction wrapping the service, a timeline like this can occur:

```mermaid
sequenceDiagram
    participant S as Transactional service
    participant A as Aggregate
    participant R as Repository
    participant L as Listener
    participant DB as Data store

    S->>A: confirm(command)
    A->>A: change state, add event
    S->>R: save(aggregate)
    R->>DB: write in transaction
    R->>L: publish event via app infrastructure
    R->>A: clear-event callback
    R-->>S: return
    S->>S: subsequent business error
    S->>DB: rollback
    Note over A,DB: Data rollback does not automatically restore event collection
```

This diagram illustrates a case where publication is integrated before the outer transaction ends; it does not describe every repository or transaction configuration.

After rollback, a held instance may end up in this state:

```text
In data store:     order is still DRAFT.
In memory:         order is already CONFIRMED.
Event collection:  already empty due to prior cleanup callback.
```

If the application retries using this same instance:

- The domain may reject it because the in-memory status is already `CONFIRMED`.
- Or the application may save the state without recreating the necessary event.
- Or an in-memory replay guard flag may mask the fact that the previous attempt never committed.

When an error occurs before clearing the collection, the opposite risk appears: events remain and get published again. You cannot inspect the current collection alone to infer prior transaction state.

A safer organization for retries is starting a fresh unit of work with an appropriate transaction/persistence context, reloading durable state, and re-executing the command under idempotency rules. Especially with JPA, never continue using a failed persistence context as if rollback restored entities cleanly. Refreshing the object also does not replace deduplication for external side effects that already happened.

## 5. What do synchronous listeners and post-commit listeners guarantee?

### 5.1. Regular synchronous listeners

In standard Spring configuration, application event listeners run synchronously unless the application configures a different execution mechanism. The example below shows a side effect that can run before the outer transaction commits:

```java
import org.springframework.context.event.EventListener;

public class ConfirmationListener {

    private final NotificationGateway gateway;

    public ConfirmationListener(NotificationGateway gateway) {
        this.gateway = gateway;
    }

    @EventListener
    public void on(OrderConfirmed event) {
        gateway.sendConfirmation(event.orderId(), event.eventId());
    }
}
```

`NotificationGateway` here is an application abstraction. A successful network call does not join the order-saving transaction. If the transaction later rolls back, the notification may already have gone out.

If the listener only writes to a data resource participating in the exact current transaction, that change can roll back together with the aggregate. The requirement is sharing the appropriate transaction boundary and real resource configuration—not merely having an annotated listener or running on the same thread.

### 5.2. Post-commit TransactionalEventListener

You can defer the reaction until the transaction commits successfully:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

public class AfterCommitConfirmationListener {

    private final NotificationGateway gateway;

    public AfterCommitConfirmationListener(NotificationGateway gateway) {
        this.gateway = gateway;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        gateway.sendConfirmation(event.orderId(), event.eventId());
    }
}
```

This example is an alternative to the previous listener. Do not register both to send the same notification and assume the system automatically deduplicates them.

Post-commit processing solves one specific issue: avoiding running this side effect for a rolled-back transaction. It still leaves a failure gap:

```text
1. Transaction commits successfully.
2. Process stops before the listener sends the notification.
3. Aggregate is saved, yet there is no durable job to resend automatically.
```

Points to remember:

- With default configuration (`fallbackExecution` disabled), events published outside an active transaction are not handled as normal transactional events.
- `AFTER_COMMIT` does not make the listener asynchronous; it selects the execution phase.
- Adding `@Async` introduces an extra execution boundary and requires error/context management, without creating durable storage.
- Errors after commit do not revert already committed data back to uncommitted. How errors are logged or propagated depends on the execution mechanism.
- If a post-commit listener needs to write data, design an appropriate separate write transaction. Resources still visible after commit do not mean a new write commits in the old transaction. When using `REQUIRES_NEW`, go through a valid transactional proxy.

The examples above describe imperative flows. With reactive transactions or other context-propagation mechanisms, apply the model actually supported by the module and transaction infrastructure, rather than assuming the current thread always holds full context.

## 6. Failure matrix: where do duplicates or losses happen?

Suppose a service has an outer transaction and events are held only in memory until publication:

| Failure timing | Aggregate data | Potential state of event/side effect | Primary risk |
|---|---|---|---|
| Before calling repository | Not saved by this call path yet | Lives only in the instance | Lost if the instance or process is discarded |
| During publication, after one listener ran | May still be inside transaction | Some side effects happened; events may not be cleared yet | Duplicates on retry; side effects for rolled-back data |
| After clearing events, before commit | Not yet durable | Collection empty; post-commit callback may be registered | Rollback does not restore events |
| After commit, before post-commit listener | Durable | Work remains only in memory | Lost work if the process stops |
| Sent externally, send result not recorded yet | May already be durable | Recipient may have received it | Resending creates duplicates |
| Consumer performed side effect, failed before marking processed | Does not change producer conclusion | One execution happened | Reprocessed if message is redelivered |

This table shows why an in-memory event mechanism does not provide durable at-least-once delivery guarantees, let alone end-to-end exactly-once processing. There are loss branches and duplicate branches; calling something an "event" does not eliminate either possibility.

## 7. Limits of in-memory-only deduplication

An easy implementation to write stores seen events in a `Set<UUID>`:

```java
if (seenEventIds.add(event.eventId())) {
    handle(event);
}
```

This snippet illustrates only a local idea, not a reliable solution for critical work.

### 7.1. Restarts wipe history

After a restart or redeploy, `seenEventIds` is empty. An old event redelivered will be processed as if never seen.

### 7.2. Instances do not share the same Set

With two replicas, an event may reach replica A and then replica B. Each replica keeps a different local history. Even using a thread-safe collection only handles concurrency within a single process.

### 7.3. Marking before or after both leave failure windows

Marking before `handle(...)` can cause a failed execution to be treated as completed. Marking after `handle(...)` can cause a second side effect if the process stops right after the side effect and before recording the marker.

Merely reordering two lines does not create atomicity between two operations that do not share a transaction.

### 7.4. Size limits alter deduplication scope

An unbounded Set can grow forever. A cache with a TTL or size cap forgets old events. If choosing a cache, accept and document its deduplication window; do not call it a complete processing history.

Local memory remains suitable for performance optimization, non-critical reactions whose loss causes no business harm, or avoiding duplicate work within a narrow window. It should never be the sole proof that mandatory work completed.

## 8. Transactional outbox: saving send intent alongside business data

If the requirement is "once an order commits, a recoverable event-publishing job must eventually run", persist that intent durably. The transactional outbox pattern records the business change and the event record in **the same transaction of a supporting resource**.

A minimal schema:

```text
orders
    id
    status
    version

outbox
    event_id          unique key
    aggregate_id
    event_type
    payload
    occurred_at
    delivery_status
```

The processing flow can look like:

```mermaid
flowchart LR
    C[Command] --> T[Business transaction]
    T --> A[Update aggregate]
    T --> O[Write outbox]
    O --> P[Relay process reads committed outbox]
    P --> B[Broker or recipient]
    B --> I[Idempotent consumer handling]
```

Here, updating the aggregate and writing the outbox must succeed together or roll back together. Pseudocode:

```text
BEGIN TRANSACTION

    Check commandId and business status.
    Update order.
    Write outbox with stable eventId.
    Record command result if design requires command deduplication.

COMMIT
```

You can write the outbox directly in the application service or via a synchronous listener joining the exact outer transaction. If choosing a listener, prove that publication path runs in the required transaction and that outbox write errors fail the transaction per desired policy.

Do not write the outbox for the first time inside an `AFTER_COMMIT` listener and assume it remains atomic with the aggregate. Once the aggregate commits, the process can crash before the subsequent outbox write; the loss gap remains.

With other data stores, the outbox might be a collection, embedded data item, or another suitable structure. Do not assume every module supports multi-table/multi-document transactions like relational databases. Choose an atomic boundary that the store truly provides and place both the aggregate and the send intent inside that boundary.

### An outbox does not eliminate duplicate events entirely

A relay process typically follows these steps:

```text
1. Claim permission to process an outbox record.
2. Send event.
3. Mark as sent per acknowledgment policy.
```

If the process crashes after step 2 but before step 3, a later run may resend. Marking sent before step 2 can lose the event if sending fails. Therefore, designs usually accept redelivery and require idempotent consumers.

An outbox still needs retry mechanisms, alerts for prolonged failures, coordination across multiple publishers, and retention management. Locks or leases help partition work, but do not automatically eliminate every redelivery—especially when a lease expires while a worker is still sending.

## 9. Inbox and idempotent handling on the receiving side

For side effects inside the consumer's database, you can use an inbox or processed-events table:

```text
processed_events
    consumer_name
    event_id
    processed_at

UNIQUE (consumer_name, event_id)
```

`consumer_name` separates independent processors. Two different consumers might both need to handle the same event; never use a single global processed marker that inadvertently blocks the other consumer.

Pseudocode for one unit of work:

```text
BEGIN TRANSACTION

    Attempt to insert (consumer_name, event_id) with a unique constraint.
    If already exists:
        finish as a known redelivery.

    Apply business changes within the same transaction.

COMMIT
```

The core idea is that the processed marker and business changes commit together:

- If the transaction rolls back, the marker also rolls back and the event can be retried.
- If the transaction commits, redeliveries are caught by the unique key.
- Two concurrent threads must be arbitrated by the data store's constraint or atomic operation, not merely by separate `SELECT` then `INSERT` calls.

The snippet above is pseudocode; insert-if-absent syntax and unique-violation handling depend on the database engine. Do not catch every SQL error and treat it as "already processed". Nor should you continue writing on a transaction already marked rollback-only due to mishandled exceptions.

If the side effect is sending an email or calling a payment gateway, it usually does not share a transaction with the database inbox. In that case, you also need idempotency support from the recipient, a durable follow-up delivery job, or a reconciliation workflow. An inbox row alone does not make a network call atomic.

For payments, for instance, attach an idempotency key actually supported by the payment gateway and keep the same key across retries per that contract. Never assume every API handles an arbitrary header or key identically.

## 10. Choosing guarantees based on actual requirements

Not every reaction needs an outbox and inbox. The goal is matching the mechanism to the consequences of loss or duplication.

| Need | Potentially suitable mechanism | Limits to accept or handle |
|---|---|---|
| Update auxiliary metrics that can be recomputed | In-process listener | Can be lost on process crash |
| Avoid reacting to rolled-back transactions, accepting loss after commit | Post-commit listener | No built-in durable queue |
| Update additional data in the same transaction | Synchronous listener or service logic in the right transaction | Must verify resources truly join the transaction |
| Post-commit work that must be recoverable | Outbox or equivalent durable job mechanism | Publisher may redeliver; needs retries and monitoring |
| Consumer updates data once per event within its database scope | Inbox combined with transaction and unique key | Covers only side effects inside that boundary |
| Side effects to external systems | Idempotency keys, job state, and appropriate reconciliation | Depends on external system's contract |

Adding a broker does not automatically solve writing the aggregate and message atomically. Adding a deduplication table does not automatically solve external API calls. Every guarantee must bind to a specific boundary: which resource, which transaction, which identifier, and which failure windows are covered.

## 11. Scenarios to walk through when evaluating a design

The scenarios below are design exercises to determine guarantee levels, not assumptions that Commons already handles them out of the box.

### Scenario 1: Rollback after repository returns

A transactional service executes `save(order)` and then throws an error. Before the error, the event collection was already cleared.

**What to predict:** data in the transaction rolls back; the Java collection is not automatically restored. Retrying with the old instance may lack events or have stale state. Retrying as a fresh unit of work must reconstruct business decisions from durable state.

### Scenario 2: One listener succeeds, then another fails

One listener sends a notification successfully. A subsequent listener fails, failing the publication pass and rolling back the outer transaction per policy.

**What to predict:** the first notification does not recall itself; retries may send it again. Whether the collection-clearing callback ran depends on where the failure happened. Consumers or gateways need deduplication policies if side effects cannot repeat.

### Scenario 3: Process stops right after commit

The transaction saving the aggregate committed. The post-commit listener did not finish before the process terminated.

**What to predict:** events residing only in memory do not reappear after restart. If an outbox was written in the prior transaction, unsent work has a durable basis to resume.

### Scenario 4: Publisher crashes after sending but before marking

The broker received E1, yet the outbox record was not marked as sent.

**What to predict:** the next run may resend E1. Consumers must recognize E1 or have idempotent side effects. Never generate E2 merely because you are retrying delivery of E1.

### Scenario 5: Two replicas receive the same event

Two consumer replicas both receive the same `eventId`. Each replica maintains its own in-memory Set.

**What to predict:** both Sets can accept the event. Protecting shared durable state requires an appropriate constraint/transaction in the data store, or an equivalent mechanism meeting the same requirement.

### Scenario 6: Same command resent after timeout

The first attempt committed, yet the client never received the response. The client resends the same request.

**What to predict:** this is a command idempotency problem, not merely duplicate event delivery. Determine which result the same `commandId` should return and whether emitting another event is permitted.

## 12. Questions to answer before relying on aggregate events

1. Through which repository path is the event published, and is the transaction still active there?
2. Does the collection-clearing callback run before or after the durability milestone the business requires?
3. If the transaction rolls back, could a retry reuse an already mutated instance?
4. Which side effects can roll back with the data, and which have already escaped externally?
5. If the process stops after commit, where is the remaining work stored for recovery?
6. By which identifier are redelivered commands or events recognized?
7. Which atomic mechanism arbitrates two competing replicas?
8. Are the processed marker and side effect within the same transaction?
9. Do direct writes, bulk operations, or the active storage module bypass the publication mechanism?
10. How does the system observe and handle jobs with prolonged retry failures?

Spring Data Commons aggregate events are a tool connecting domain behavior with in-app reactions. Reliability emerges when identifiers, transactions, job persistence, and retry policies are designed consistently. The collection on an aggregate and the event-clearing callback cover only one part of that lifecycle; they do not replace recovery and deduplication at boundaries where failures can occur.