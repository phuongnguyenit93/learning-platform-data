# Writing Events in the Same Transaction

When an order is created, the system typically needs to update order data and then notify other parts such as inventory, payments, or customer notifications. If these two operations do not share the same consistency boundary, the system can fall into two invalid states:

- The order commits, but the process stops before sending the event, leaving the receiving side unaware that the order was created.
- The event is sent before the transaction commits, the receiver processes it successfully, and then the order creation transaction rolls back.

Recording the event in the same transaction as the business data closes that gap. With Spring Modulith, the Event Publication Registry can store event delivery state for listeners within the same transaction. When events need to be forwarded to an external process or message broker, a transactional outbox is the appropriate implementation pattern to store pending messages in the business transaction.

This lesson explains how to choose and implement both mechanisms, the conditions required for atomicity to hold, how to recover when a listener or broker fails, and how to test the event delivery flow.

## 1. Why Publishing After Commit Alone Is Not Enough

Suppose an order creation service performs two steps:

1. Save the order to the database.
2. Publish an OrderPlaced event so the inventory module reserves stock.

If published right after saving but before commit, the listener could run while the transaction can still roll back. If waiting for the transaction to commit before publishing, the application still has a gap between the moment the database commits and the moment the event is sent.

For example, the process can stop right inside this gap:

~~~text
T1  INSERT order
T2  COMMIT database
T3  process stops
T4  publish OrderPlaced   <-- never happens
~~~

The order exists, but the inventory module never receives the notification. This is a lost-message failure caused by two operations belonging to two storage systems or two independent commit points.

Spring provides ApplicationEventPublisher to publish events within an application. @TransactionalEventListener allows a listener to run during a transaction phase, typically AFTER_COMMIT. This prevents a listener from processing an event from a rolled-back transaction, but simply waiting for AFTER_COMMIT does not make invoking the listener a durable operation. If the application stops after commit but before the listener is invoked, the event can be lost.

To handle process crashes as well, the intent to deliver the event must be recorded directly within the transaction that creates the business data. When the transaction commits, both the business data and the publication record exist together. When the transaction rolls back, both are rolled back together.

## 2. Two Mechanisms to Distinguish

Spring Modulith and transactional outbox address related but not identical scopes.

| Mechanism | Appropriate scope | Data stored | Communication component |
|---|---|---|---|
| Spring Modulith Event Publication Registry | Delivering events to listeners across modules in the same application | Publication per listener, with completed/incomplete status | Spring Modulith invokes listeners and tracks publications |
| Transactional outbox | Delivering integration events to a broker or another system | Pending messages, delivery status, attempt count, and error details | A relay/worker reads the outbox and sends to the broker |

For communication between modules inside a Spring Modulith application, start with application events and the Event Publication Registry when publication tracking and recovery are needed. The registry stores delivery state to registered listeners; it does not automatically turn arbitrary HTTP calls or broker calls into an atomic transaction with the database.

For inter-process communication, use an outbox to write integration events in the same business transaction. An independent relay forwards those records to Kafka, RabbitMQ, or the corresponding broker. You can also use the externalization mechanism appropriate for your Spring Modulith version, while still clearly defining durable storage, transaction boundaries, and duplicate-handling policies.

Do not use a single generic label like "event sent" for both states. An internal publication processed successfully by a listener and a message acknowledged by a broker are two different milestones.

## 3. Recording Publications in a Transaction with Spring Modulith

### 3.1. Publishing Events at the Business Boundary

An event should describe something that happened, such as OrderPlaced, rather than a command to execute such as PlaceOrder. Event data should be immutable, include necessary business identifiers, and not depend on the listener directly accessing an entity managed by a persistence context.

The example below publishes the event directly inside a transactional business method:

~~~java
public record OrderPlaced(
        UUID orderId,
        Instant occurredAt
) {}

@Service
@RequiredArgsConstructor
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        Order order = Order.place(
                command.customerId(),
                command.lines()
        );

        orders.save(order);

        events.publishEvent(new OrderPlaced(
                order.getId(),
                clock.instant()
        ));

        return order.getId();
    }
}
~~~

The key point is that the publishEvent call resides inside the same transaction as saving the Order. The event is emitted by the business service after forming the state change to announce. Calling publishEvent does not mean listeners have finished processing; it simply submits the event into Spring's event-handling mechanism.

The method must actually execute within a Spring-managed transaction. Calling a @Transactional method via self-invocation inside the same bean may fail to apply the transaction proxy as expected. Verify the actual call path from another bean or structure the service appropriately.

### 3.2. Registering Post-Commit Listeners

Spring Modulith provides @ApplicationModuleListener for application module listeners. This annotation combines post-commit event handling with asynchronous execution and a dedicated transaction for the listener. Thus, the listener does not run inside the transaction creating the order.

~~~java
@Component
class ReserveInventoryOnOrderPlaced {

    private final InventoryService inventory;

    ReserveInventoryOnOrderPlaced(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        inventory.reserveFor(event.orderId());
    }
}
~~~

You can use @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT) when you need to explicitly declare the transaction phase or do not want the additional semantics of @ApplicationModuleListener. For listeners with side effects requiring their own transaction, declare the listener's transaction boundary explicitly.

When there is no active transaction, transactional event listeners are not invoked by default. Do not rely on fallback behavior for business flows that require the event to be bound to a commit. Ensure the event is published from a transactional business method.

### 3.3. How Does the Event Publication Registry Work?

When Spring Modulith detects an event to be delivered to transactional listeners, the Event Publication Registry creates a corresponding publication for each listener. With proper persistence configuration, the publication record is written in the same transaction as the business data.

High-level flow:

~~~mermaid
sequenceDiagram
    participant S as PlaceOrderService
    participant DB as Database
    participant P as Event Publication Registry
    participant L as Module Listener

    S->>DB: Save Order
    S->>P: publish OrderPlaced
    P->>DB: Write publication for listener
    Note over DB,P: Same transaction
    alt Transaction rollback
        DB-->>S: Roll back Order and publication
        Note over L: Listener does not process rolled-back event
    else Transaction commit
        DB-->>S: Commit Order and publication
        P-->>L: Deliver event after commit
        L->>DB: Execute listener business logic
        L-->>P: Mark publication completed
    end
~~~

The registry tracks publications separately for each listener. If an event has three listeners, one listener reaching completion does not mean the remaining two have finished.

To recover after an application restart, configure a persistent Spring Modulith storage implementation—such as JDBC, JPA, or MongoDB—suited to the current architecture. To achieve atomicity between business data and publications, the publication store must participate in the right transaction and corresponding transaction manager. If using only in-memory storage or writing publications in an independent transaction, you cannot rely on this atomicity guarantee.

Deploy the publication storage schema according to the documentation for the persistence module and Spring Modulith version in use. Do not assume table names, column structures, or migrations across versions; those details belong to the chosen storage implementation.

### 3.4. What Happens When a Transaction Commits or Rolls Back?

| Scenario | Business data | Publication | Listener |
|---|---|---|---|
| Transaction rolls back | Not committed | Publication record in the transaction also rolls back | Does not process that transaction's event |
| Transaction commits, listener succeeds | Committed | Marked completed | Processed |
| Transaction commits, listener throws exception | Committed | Remains incomplete so it can recover | Can be retried |
| Application stops after commit, before listener finishes | Committed | Incomplete publication remains stored if using persistent storage | Can be resubmitted after application recovery |

A listener failing after commit cannot roll back an already-committed order. This is the right behavior: the transaction creating the order and the transaction processing the event are two separate transactions. The system must retain the incomplete publication for recovery while ensuring the listener can tolerate repeated invocations.

## 4. Transactional Outbox for Events Sent Outside the Application

The Event Publication Registry is suited for tracking listeners inside the application. When messages must be sent to a broker or external system, a transactional outbox makes writing business data and writing pending outbound messages a single database transaction.

### 4.1. Outbox Table Structure

The following example uses PostgreSQL syntax. Actual structure can vary depending on database and operational policies:

~~~sql
CREATE TABLE outbox_event (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT,
    event_type VARCHAR(200) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    locked_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_error TEXT
);

CREATE INDEX idx_outbox_pending
    ON outbox_event (status, next_attempt_at);
~~~

Meaning of key fields:

- id is the unique identifier of the event, used as an idempotency key when sending and receiving.
- aggregate_id identifies the business entity that emitted the event.
- aggregate_version can be used to preserve ordering of events for the same aggregate.
- event_type and schema_version allow consumers to identify the payload type and contract version.
- payload holds a snapshot of the data to publish. Avoid storing entire JPA entities or unnecessary data.
- status represents processing states such as PENDING, IN_FLIGHT, or SENT.
- attempts, next_attempt_at, and locked_until support retries, leases, and coordinating multiple relays.
- published_at and last_error serve operations and failure investigation.

You do not necessarily need all of the fields above. Choose a structure based on your system's retry, ordering, auditing, and event volume requirements.

### 4.2. Writing Business Data and Outbox in the Same Transaction

The business service saves the aggregate and appends an outbox record within the same transaction:

~~~java
public record OrderPlacedV1(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}

@Service
@RequiredArgsConstructor
class PlaceOrderService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final Clock clock;

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        Order order = Order.place(
                command.customerId(),
                command.lines()
        );

        orders.save(order);

        OrderPlacedV1 event = new OrderPlacedV1(
                UUID.randomUUID(),
                order.getId(),
                clock.instant()
        );

        outbox.append(
                event.eventId(),
                order.getId(),
                "OrderPlaced",
                1,
                event
        );

        return order.getId();
    }
}
~~~

OutboxRepository can use JPA or JdbcTemplate. The mandatory condition is that the outbox write uses the same database connection/transaction manager as writing the Order. If writing the outbox via a different datasource or marking it REQUIRES_NEW, the two operations no longer roll back/commit together.

Result:

- If the transaction rolls back, neither the Order nor the outbox record exists afterward.
- If the transaction commits, both the Order and the outbox record exist together.
- If the application stops immediately after commit, the relay can still find the PENDING record when restarted.

An integration event should be a contract independent of internal entity structure. When changing the payload is necessary, introduce a new schema version or apply a controlled backward-compatibility strategy.

### 4.3. Relay Transferring Outbox to Broker

The relay reads due records, holds processing ownership for a time window, sends them to the broker, and updates their status. It can be implemented as a scheduled worker, message relay, or standalone process.

A safe cycle typically consists of these steps:

1. In a short transaction, select a batch of due PENDING records and claim them with a lock or lease. Transition status to IN_FLIGHT, set locked_until, and commit.
2. Send the payload to the broker outside the database transaction. Wait for broker acknowledgement according to client semantics.
3. After receiving acknowledgement, use a short transaction to mark the record SENT and record published_at.
4. If sending fails, use a short transaction to increment attempts, store last_error, compute next_attempt_at with backoff, and return the record to a retryable state.
5. If a worker stops while a record is IN_FLIGHT, the lease expires so another worker can reclaim it.

Do not keep a database transaction open across network waits unnecessarily. Long transactions increase lock hold times, strain the connection pool, and reduce concurrency.

On databases that support it, the relay can use SELECT ... FOR UPDATE SKIP LOCKED so multiple workers claim batches with low contention. If using leases, set a duration long enough for a normal send and provide renewal for long-running sends. Claim statements must be tailored to the specific database.

### 4.4. Why Can an Outbox Still Send Duplicates?

Suppose the broker received the event, but the relay stopped before updating the outbox to SENT:

~~~text
T1  Relay sends event E
T2  Broker acknowledges receiving E
T3  Relay stops before updating SENT
T4  Lease expires
T5  Another relay resends E
~~~

The broker may receive E twice. Because the database and broker do not share an atomic transaction, an outbox typically provides at-least-once semantics: events will be retried until succeeded per the retry policy, but consumers must tolerate potential duplicates.

Do not claim exactly-once just because an outbox exists. Make consumers idempotent by storing processed event IDs in the same transaction as business changes:

~~~java
@Transactional
public void handle(OrderPlacedV1 event) {
    if (processedEvents.existsById(event.eventId())) {
        return;
    }

    inventory.reserveFor(event.orderId());
    processedEvents.save(new ProcessedEvent(event.eventId()));
}
~~~

In this example, updating inventory and recording the event ID must be in the same transaction. If the transaction rolls back, both roll back; redelivery can reprocess. If the transaction commits, subsequent duplicate deliveries will be skipped.

With multiple consumers, each consumer needs its own idempotency store or a unique key combining consumer identity and event ID. If a consumer calls a further external system, idempotency must be designed at that boundary as well.

### 4.5. Preserving Event Ordering

If business logic requires events of the same aggregate to be processed in order, sorting solely by occurred_at may be insufficient because multiple events can share a timestamp or relays may run in parallel.

You can use aggregate_version or a monotonically increasing sequence per aggregate. The relay should avoid sending a later version while an earlier version of the same aggregate has not yet been sent. The broker should use aggregate_id as the partition key if the broker has partitions and in-partition ordering is required.

Only enforce ordering where the business truly needs it. Enforcing global ordering usually degrades throughput and introduces unnecessary bottlenecks.

## 5. Retries and Publication Recovery

With the Event Publication Registry, an incomplete publication signals that the listener has not yet been confirmed complete. Spring Modulith provides the IncompleteEventPublications API to query and resubmit unfinished publications. Resubmission can be integrated into a controlled operational workflow, filtering by event or listener if your version's API supports corresponding predicates.

Check the API overloads and automatic resubmission configuration for your project's exact Spring Modulith version. Do not blindly resubmit all publications on every startup without understanding the impact on listeners, system load, and old data.

For an outbox, retries should use increasing backoff and an appropriate cap. A simple formula is:

~~~text
delay = min(initialDelay * 2^attempts, maxDelay) + jitter
~~~

Jitter prevents many failed records from retrying simultaneously at the exact same moment. After a defined attempt count or wait duration, records can transition to a state requiring intervention, while keeping enough data for investigation and controlled replay.

When handling errors, distinguish:

- Transient errors: timeouts, temporary broker outages, network errors. Safe to retry.
- Configuration errors: wrong topic, expired credentials, missing publish permissions. Alert and fix configuration.
- Contract errors: invalid payload or consumer unable to understand schema. Requires versioning or data fixes; repeated retries usually will not resolve it.
- Business errors in listeners: current data fails processing preconditions. Decide clearly whether to retry later or route to manual handling.

A redelivered event can re-execute side effects. Therefore, idempotency is a prerequisite of recovery, not an optional optimization.

## 6. Testing Atomicity and Recoverability

Mocking ApplicationEventPublisher only verifies that the service called publishEvent; it does not prove that the publication was stored in the same transaction. Integration tests with the real database and persistence implementation used by the application are necessary.

Scenarios to verify:

| Scenario | What to verify |
|---|---|
| Order creation succeeds | Order and publication/outbox record are committed together |
| Order creation transaction rolls back | Neither the Order nor the publication/outbox record from that transaction remains |
| Listener succeeds | Corresponding publication is marked completed |
| Listener throws exception | Publication remains incomplete and can be resubmitted |
| Application stops after commit | Publication/outbox record remains in durable storage after restart |
| Relay sends successfully then stops before marking SENT | Event can be re-sent and consumer produces no duplicate side effects |
| Two relays run concurrently | A single record is not claimed simultaneously by two workers within the same lease |
| Payload changes version | Consumer handles the published version or rejects in a controlled manner |

A note when writing tests: if a test method opens its own transaction and rolls back at the end, AFTER_COMMIT listeners may not fire. Explicitly commit transactions in tests or use an appropriate testing strategy to verify post-commit behavior. For asynchronous listeners, wait for completion conditions using proper synchronization mechanisms in tests rather than fixed sleeps.

Have at least one integration test proving that rolling back the business transaction also rolls back the publication/outbox record. This directly tests the "write event in the same transaction" requirement.

## 7. Observability and Operations

A system with durable events still needs visibility into backlogs and errors. Useful metrics include:

- Number of incomplete publications, grouped by listener.
- Age of the oldest incomplete publication.
- Count of outbox records by status: PENDING, IN_FLIGHT, SENT, and states requiring intervention.
- Age of the oldest PENDING outbox record.
- Retry counts, send success rate, and duration from occurred_at to published_at.
- Count of events rejected or deduplicated by consumers.
- Latest error by event type, listener, or broker destination.

Logs should include event ID, aggregate ID, event type, schema version, correlation/trace ID, and listener or destination name. Do not log full payloads if they contain sensitive data or are oversized; prefer logging identifiers for tracing.

Set alerts based on backlog age and error growth rate, not just total record count. A small backlog that does not shrink over a long period can be more serious than a large batch being processed normally.

Operational procedures should specify who is authorized to resubmit, replay conditions, how to handle poison events, and how to prevent repeating side effects. Never delete failed publications or outbox records just to make dashboards look clean; before cleaning up data, verify whether the event was processed and preserve necessary audit trails.

## 8. Common Design Mistakes

**Publishing events outside the business transaction.** The publication is no longer tied to the data commit. Publish from the service managing the transaction.

**Using @EventListener for work that must run after commit.** A plain listener may execute as soon as the event is published. Use transactional listeners or @ApplicationModuleListener for the right phase.

**Assuming AFTER_COMMIT alone guarantees durable delivery.** AFTER_COMMIT controls when the listener is called, whereas the Event Publication Registry or outbox provides the durable record for crash recovery.

**Writing outbox with REQUIRES_NEW.** The outbox can commit even if the business transaction rolls back. Write the outbox in the same transaction and same transaction manager.

**Sending to the broker inside the order creation transaction.** Network calls lengthen the transaction and still do not create an atomic commit between database and broker. Write to the outbox first, then have the relay send after commit.

**Marking SENT before broker acknowledgement.** If sending fails after marking, the event can be lost. Mark only after successful acknowledgement; accept duplicates in the remaining window and handle them with idempotency.

**Listeners with non-idempotent side effects.** Retries can deduct stock or send notifications multiple times. Use event IDs and transactional deduplication to protect side effects.

**Using entities as event payloads.** Entities may hold lazy associations, mutable state over time, and internal persistence details. Create immutable event DTOs containing only required data.

**Not managing payload versions.** Older consumers may fail to read newer events. Add a schema version and consumer compatibility strategy.

## 9. Choosing the Mechanism by Need

| Need | Implementation approach |
|---|---|
| Module A notifies Module B in the same application, no recovery trail needed | Application event with an appropriate listener |
| Module A notifies Module B after commit and incomplete listeners must be tracked | Spring Modulith Event Publication Registry with durable persistence |
| Send events to a broker or another application without losing events on process crash | Transactional outbox and relay |
| Need both reliable internal listeners and integration events | Use the publication registry for internal listeners and outbox for external messages; clearly define event contracts and transaction boundaries |

When designing, answer four questions before choosing a solution:

1. Is the event used only across modules in the same application, or must it cross a process boundary?
2. If the database commits and the application crashes right afterward, how does the system recover the event?
3. Who is responsible for retries and tracking incomplete publications?
4. Can listeners/consumers process the same event multiple times without producing duplicate side effects?

A solid design places the event record inside the same commit boundary as business changes, delivers events after commit, stores enough state for recovery, and makes repeated processing safe. With Spring Modulith, the Event Publication Registry supports inter-module event delivery; for inter-process integration, a transactional outbox extends that principle to the broker using a retrying relay and idempotent consumers.
