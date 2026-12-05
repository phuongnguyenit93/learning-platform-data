# Outbox Pattern

## Objectives

In a Spring Modulith application, a business operation may emit events for other modules to continue processing. For example, the Orders module confirms an order and publishes `OrderPlaced`; the Payments module creates a payment request, the Inventory module reserves stock, and an external system receives a notification to send an email. Modules should communicate via events so they do not have to call each other's implementation details directly.

When events need to be delivered to a message broker or an external system, writing business data and sending messages creates a consistency problem. The **Outbox pattern** solves this problem by writing the event to be sent into the same database and within the same transaction as the business change. A forwarding process (relay) reads pending records, sends them to the destination, and updates their status.

After this lesson, you will be able to:

- Explain why writing to a database and publishing messages directly can lose or duplicate events.
- Design an outbox table and record events atomically with business data.
- Build a relay capable of retrying, handling multiple workers, and preserving ordering when needed.
- Combine the outbox mindset with Spring Modulith's Application Events, Event Publication Registry, and event externalization.
- Design idempotent consumers, test commit, rollback, and messaging failure scenarios, and monitor event delivery health.

## 1. The Dual-Write Problem

Suppose a service confirms an order. It must update the order status in the database and send `OrderPlaced` to a broker. These two operations usually belong to two different resource systems, so a standard database transaction cannot automatically guarantee that both succeed or both fail together.

```java
@Transactional
public void placeOrder(UUID orderId) {
    Order order = orders.getRequired(orderId);
    order.place();
    orders.save(order);

    // Unsafe if this call sends directly to the broker.
    messageBroker.publish(new OrderPlaced(order.getId()));
}
```

There are two critical failure windows:

1. The database commits successfully, but the broker does not receive the message. The order is already in the `PLACED` state, but the Inventory module or external system does not know to continue processing.
2. The broker receives the message, but the database transaction rolls back. Consumers might process an `OrderPlaced` event for an order that was never confirmed.

Moving the publish call inside or after the transaction does not eliminate these two windows on its own. `@TransactionalEventListener(phase = AFTER_COMMIT)` guarantees that the listener is only invoked after the transaction commits, but if the process stops between the commit and sending the message, the event can still be lost. If sent before the commit, consumers could see an event from a transaction that later rolls back.

This is the *dual write* problem: the application needs to write to two places without a shared atomic commit mechanism for both.

## 2. How Does the Outbox Work?

An outbox adds a table storing events waiting to be sent into the same database that stores business data. Within a single transaction, the application updates the aggregate and inserts an outbox record. A relay runs independently, fetches unsent records, publishes them to the broker, and then marks them as sent.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Order service
    participant DB as Database
    participant R as Outbox relay
    participant B as Message broker
    participant K as Consumer

    C->>S: Place order
    S->>DB: BEGIN
    S->>DB: UPDATE orders
    S->>DB: INSERT outbox_event
    S->>DB: COMMIT
    S-->>C: Success
    R->>DB: Fetch PENDING events
    DB-->>R: Event and event_id
    R->>B: Publish event
    B-->>R: Broker acknowledges receipt
    R->>DB: Mark PUBLISHED
    B-->>K: Deliver event
    K->>K: Process idempotently
```

The decisive point is that the two statements `UPDATE orders` and `INSERT outbox_event` reside in the same database transaction:

- If the transaction commits, both the business data and the outbox record exist.
- If the transaction rolls back, neither exists.
- If the broker is temporarily unavailable, the outbox record remains in the database for the relay to retry later.

The outbox does not turn the database and the broker into a distributed transaction. It shifts the responsibility of message delivery to a durable process, allowing the application to recover from failures and typically providing **at-least-once delivery** semantics.

## 3. Designing the Outbox Record

An outbox table typically needs a message identifier, event type, source aggregate, payload, and forwarding status. Operational columns allow the relay to retry and help operators investigate root causes of failures.

The conceptual schema example below uses `JSON` and `UUID` types for illustration; syntax, timestamp types, and indexing strategy should be adapted to the actual database.

```sql
CREATE TABLE outbox_event (
    id                 UUID PRIMARY KEY,
    aggregate_type     VARCHAR(120) NOT NULL,
    aggregate_id       VARCHAR(160) NOT NULL,
    aggregate_version  BIGINT,
    event_type         VARCHAR(200) NOT NULL,
    event_version      INTEGER NOT NULL DEFAULT 1,
    payload            JSON NOT NULL,
    occurred_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    status             VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts           INTEGER NOT NULL DEFAULT 0,
    next_attempt_at    TIMESTAMP WITH TIME ZONE,
    published_at       TIMESTAMP WITH TIME ZONE,
    lease_owner        VARCHAR(120),
    lease_until        TIMESTAMP WITH TIME ZONE,
    last_error         TEXT
);

CREATE INDEX ix_outbox_pending
    ON outbox_event (status, next_attempt_at, occurred_at);
```

Meaning of the main fields:

| Field | Purpose |
| --- | --- |
| `id` | Unique key and idempotency key of the event. |
| `aggregate_type`, `aggregate_id` | Identifies the aggregate that emitted the event. |
| `aggregate_version` | Supports detecting ordering or change version of the aggregate. |
| `event_type`, `event_version` | Tells consumers the type and schema version of the payload. |
| `payload` | Event data serialized at the time the business event occurred. |
| `occurred_at` | Timestamp when the business operation emitted the event. |
| `status`, `attempts`, `next_attempt_at` | Tracks forwarding status and retry schedule. |
| `published_at` | Timestamp when the relay recorded broker acknowledgement of the message. |
| `lease_owner`, `lease_until` | Indicates which worker currently holds a temporary lease on the record for processing. |
| `last_error` | Stores the most recent error details for investigation. |

Not every system needs all of the columns above. You can start with `id`, `event_type`, `payload`, `occurred_at`, `status`, and `attempts`, then add leases, versioning, or retry schedules as operational requirements arise. Avoid storing Java objects serialized in formats tied to internal classes; the payload should be an event contract that can evolve independently of the implementation.

## 4. Writing to the Outbox in the Business Transaction

The service should construct the payload from the confirmed business state and write the outbox record using the same transaction that manages the aggregate. The example below omits querying, mapping, and serialization error handling to focus on transaction boundaries.

```java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final ObjectMapper objectMapper;

    OrderApplicationService(
            OrderRepository orders,
            OutboxRepository outbox,
            ObjectMapper objectMapper) {
        this.orders = orders;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public void placeOrder(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.place();
        orders.save(order);

        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                order.getId(),
                order.getVersion(),
                Instant.now());

        outbox.save(OutboxMessage.pending(
                event.eventId(),
                "Order",
                order.getId().toString(),
                event.aggregateVersion(),
                "OrderPlaced",
                1,
                objectMapper.valueToTree(event),
                event.occurredAt()));
    }
}
```

This example assumes that `OrderRepository` and `OutboxRepository` participate in the same transaction manager and the same database transaction. If the outbox repository opens an independent transaction or writes to a different database, atomicity is lost. Verify the transaction manager, propagation, and datasource configuration during implementation.

Some design principles:

- Generate a stable `event_id` when creating the event; the relay must not generate a new ID on each retry.
- Store an immutable payload at commit time. Do not reconstruct the payload from the current aggregate when the relay runs, because the aggregate may have already changed.
- Include only the data consumers need in the payload; consider sensitive data, retention periods, and access permissions.
- Clearly define the event name, schema version, timestamp, and aggregate version if ordering matters.
- Do not make the business service wait for the broker's response. The service only needs to commit the business data and outbox record.

## 5. Relay Reading and Forwarding Events

The relay is a background process responsible for transferring outbox records to the broker. A processing cycle typically includes these steps:

1. Find a batch of records due for sending, usually with `status = 'PENDING'` and `next_attempt_at` due.
2. Claim the records for a limited duration so multiple workers do not process the same record concurrently.
3. Publish the payload with `event_id` as the message key or identifying header.
4. Wait for broker acknowledgement according to the configured client and broker semantics.
5. After acknowledgement, update `status = 'PUBLISHED'`, `published_at`, and release the lease.
6. If sending fails, increment `attempts`, save `last_error`, set `next_attempt_at` according to the retry policy, and release the lease.

Pseudocode:

```text
while service is running:
    events = claimDueEvents(batchSize, leaseDuration)

    for event in events:
        try:
            broker.publish(
                destination = destinationFor(event.eventType),
                key = event.aggregateId,
                messageId = event.id,
                payload = event.payload
            ).awaitAcknowledgement()

            markPublished(event.id, now())
        catch error:
            scheduleRetry(
                event.id,
                attempts = event.attempts + 1,
                nextAttemptAt = retryTime(event.attempts + 1),
                lastError = error
            )
```

### Safe Claiming with Multiple Workers

If multiple relay instances read `PENDING` records simultaneously, they could publish duplicates concurrently. An atomic claiming mechanism is required. Depending on the database, you can use `SELECT ... FOR UPDATE SKIP LOCKED`, update the status to `PROCESSING`, or use a lease with `lease_owner` and `lease_until`. `SKIP LOCKED` is a database-specific feature, not portable SQL.

Leases must have an expiration time. If a worker dies after claiming records, another worker can pick them up again after the lease expires. The lease duration should exceed normal processing time, with a renewal mechanism if publishing takes a long time. Claiming and transitioning status should happen in a short transaction; do not hold row locks while waiting on broker network I/O.

One implementation approach is to claim a batch and commit, publish each event, and then update the result per event. Another approach is to use a separate lease table or a conditional update statement. Whichever approach you choose, updating the result must verify that the worker still owns the lease so a stale worker does not overwrite state processed by a new worker.

### Polling or CDC?

| Forwarding approach | When suitable | Considerations |
| --- | --- | --- |
| Polling | Moderate traffic, simple implementation, and easy retry control. | Latency tied to polling interval; requires managing claims, batching, indexes, and query load. |
| Change Data Capture (CDC) | High traffic or need for a continuous change stream from the database log. | Requires CDC infrastructure, log retention configuration, schema routing, and connector operations. |

With CDC, a connector reads changes from the transaction log and forwards outbox records to the broker. The application still has to write the outbox record in the same business transaction. CDC replaces the polling relay, not the requirement for atomic writes.

## 6. Combining Outbox with Spring Modulith

Spring Modulith organizes an application into modules with clear boundaries. Application events allow a module to broadcast what happened; other modules can listen without the publishing module calling the consumer's implementation directly.

### Internal Events and Module Listeners

For internal communication, the service publishes an application event inside the business transaction:

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {}
```

```java
@Service
class OrderManagement {

    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    OrderManagement(
            ApplicationEventPublisher events,
            OrderRepository orders) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    public void place(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.place();
        orders.save(order);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, Instant.now()));
    }
}
```

Receiving modules can use `@ApplicationModuleListener`:

```java
@Component
class InventoryOnOrderPlaced {

    @ApplicationModuleListener
    void reserveItems(OrderPlaced event) {
        // Perform item reservation logic in the Inventory module.
    }
}
```

`@ApplicationModuleListener` provides a post-commit asynchronous processing model suited for module listeners. The Spring Modulith Event Publication Registry tracks publications to managed listeners: a publication is recorded and marked completed when the listener succeeds. When a listener fails, incomplete publications can be detected and reprocessed according to configured retry/resubmission mechanisms.

The registry is especially useful for delivering events **between modules within the same application**. Configure a persistent storage implementation suited to the application's database and enable the necessary observability and retry capabilities. If in-memory storage is used, publication state will not survive process restarts.

### Events Going to External Systems

When an application event needs to be externalized, Spring Modulith provides `@Externalized` to mark events that should be forwarded to an external destination. For example:

```java
@Externalized("orders")
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {}
```

The destination `orders` is mapped via configuration and the integration module corresponding to the messaging infrastructure in use. The Event Publication Registry can track externalization publications like any other publication, supporting observability and reprocessing of incomplete publications based on application configuration.

When designing, distinguish three layers of responsibility:

- **Application event** describes what happened in the business domain and enables modules to communicate over a stable contract.
- **Event Publication Registry** records publications and processing status for listeners/externalizations managed by Spring Modulith.
- **Outbox relay or broker integration** is responsible for delivering messages to external infrastructure, handling acknowledgements, retries, and transport-specific characteristics.

The registry provides reliable publication tracking for event listeners managed by Spring Modulith. If the system requires a dedicated integration contract, CDC, complex routing, partition keys, retention policies, or operational independence from internal listeners, a dedicated outbox table and relay may be necessary. Do not assume that merely calling `ApplicationEventPublisher` means a message has been acknowledged by the broker.

### Which Mechanism to Choose?

| Requirement | Implementation approach |
| --- | --- |
| One module emits an event for other modules in the same application | Application events and `@ApplicationModuleListener`; use a persistent Event Publication Registry to track publications. |
| Send application events to a broker via Spring Modulith integration | `@Externalized` with an integration module, configuring the registry and appropriate retry/observability. |
| Need a custom outbox schema, CDC, routing, or retry workflow | Write outbox records in the business transaction and implement a relay/CDC as required. |
| Only need a synchronous internal call within the same module | Call the appropriate service; do not create events just to add layers of indirection. |

These mechanisms can complement each other. For example, the Orders module emits an application event for internal modules to process while also producing an integration event for external partners. Clearly define which events are internal contracts and which are integration contracts; avoid letting internal payloads accidentally become public APIs.

## 7. Retries, Duplicates, and Event Ordering

### At-Least-Once Is the Safe Assumption

Suppose the relay publishes successfully and the broker acknowledges receipt of the message. Immediately afterward, the relay stops before updating `PUBLISHED` in the database. Upon restart, the relay sees the record is still pending and sends it again. This is a valid duplicate in an at-least-once design.

Marking `PUBLISHED` before broker acknowledgement creates a risk of message loss. Therefore, the safe order is to **wait for broker acknowledgement before marking as sent**, while accepting that duplicates may be sent in the window between the two operations.

Do not claim a system has exactly-once delivery merely because the broker or database has its own transactional features. End-to-end exactly-once requires every step and every side effect to participate in a consistent protocol. In most applications, at-least-once combined with idempotent consumers is the more practical choice.

### Idempotent Consumers

Consumers should store processed `event_id` values and ensure recording the marker happens in the same transaction as the business side effect. An inbox table can enforce a unique key on `event_id`:

```sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Processing flow:

```text
BEGIN
    INSERT processed_message(consumer_name, event_id, processed_at)
    if key already exists:
        finish as an already-processed duplicate
    if insert succeeds:
        perform the consumer's business changes
COMMIT
```

If the inbox insert and side effect are in the same transaction, a rollback removes both, allowing a retry to reprocess. If the side effect calls an external system, a database transaction cannot automatically cover that call. The consumer needs a downstream outbox, an idempotency key supported by the target system, or an appropriate compensation workflow.

### Retries and Persistently Failing Events

Do not retry continuously at fixed intervals when the broker is failing. Exponential backoff with jitter helps prevent thundering herd load:

\[
  delay_n = \min(delay_{max}, delay_{base} \times 2^{n-1}) + jitter
\]

Set a maximum attempt limit or retry window according to business requirements. When exceeded, transition the event to a state requiring intervention (such as `FAILED` or dead-letter), preserving the payload and error information for investigation. Delete or skip an event only when there is an explicit business decision; never silently discard failed records.

### Preserving Ordering per Aggregate

Multiple workers and multiple partitions can cause events for the same aggregate to arrive at a consumer out of order. If ordering matters:

- Use `aggregate_id` as the message key so the broker routes events for an aggregate to the same partition when the transport supports those semantics.
- Record `aggregate_version` or a monotonically increasing sequence; consumers detect missing or out-of-order events.
- Claim and publish in order per aggregate, or allow only one in-flight event per aggregate.
- Define how to handle stale events, late-arriving events, and version gaps.

Global ordering is usually expensive and unnecessary. Only guarantee ordering within the scope the business actually requires, typically per aggregate or per partition key.

## 8. Testing the Outbox and Event Delivery

Tests should prove key invariants and simulate failure windows. You can use a real database via Testcontainers when verifying locking, data types, or database-specific SQL; use a mocked broker in unit relay tests and a broker container in transport integration tests.

| Scenario | What to verify |
| --- | --- |
| Business operation succeeds | Aggregate is updated and exactly one outbox event is written in the same transaction. |
| Business operation rolls back | No aggregate changes and no corresponding outbox event exist. |
| Temporary broker failure | Event is not yet marked `PUBLISHED`; attempts, error, and retry schedule are updated. |
| Broker confirms success | Event is marked `PUBLISHED` after acknowledgement. |
| Relay stops after publish, before DB update | Event can be re-sent; consumer produces only one side effect. |
| Two relays run concurrently | Claim mechanism prevents concurrent processing of the same record during a valid lease. |
| Consumer receives the same event again | Inbox key prevents duplicate side effects. |
| Unprocessable event | Event is retained for investigation or moved to dead-letter per policy. |

Example integration-level service test:

```java
@Test
void writesOutboxTogetherWithOrderChange() {
    orderApplicationService.placeOrder(orderId);

    assertThat(orderRepository.findById(orderId))
            .get()
            .extracting(Order::getStatus)
            .isEqualTo(OrderStatus.PLACED);

    assertThat(outboxRepository.findByAggregateId(orderId.toString()))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.eventType()).isEqualTo("OrderPlaced");
                assertThat(event.status()).isEqualTo(OutboxStatus.PENDING);
            });
}
```

For rollback tests, trigger an error after saving the aggregate and outbox record but before commit; after the transaction, verify neither exists. The test must genuinely cross the application's transaction boundary. A test annotated with `@Transactional` that rolls back by default at the end of the test may not trigger `AFTER_COMMIT` listeners; when testing post-commit Spring Modulith listeners, finish an explicitly committed transaction, such as using `TestTransaction` in Spring Test, or invoke the service from an independent transaction.

For the Event Publication Registry, verify that publications are created for matching listeners, marked completed when the listener succeeds, and remain incomplete when the listener throws an exception. Also test the resubmission/retry flow according to the mechanism enabled by the application. Spring Modulith module tests can additionally verify that modules depend via application events along their declared boundaries.

## 9. Observability and Operations

The outbox is a durable queue living inside the database. Without observability, it can silently accumulate while business requests continue returning success. At a minimum, monitor:

- Count of events in `PENDING`, `PROCESSING`, `FAILED`, and `PUBLISHED` states.
- Age of the oldest unsent event and latency from `occurred_at` to `published_at`.
- Rate of events created, published, and retried; batch size and publish duration.
- Error rate by destination/event type, retry counts, and number of events moved to dead-letter.
- Expired lease count, active workers, and claim duration.
- Outbox table size, growth rate, and cleanup duration for sent data.

Set alerts against thresholds tied to business SLOs, such as `PENDING` event age exceeding allowed limits or a continuously rising `FAILED` event count. Logs should include `event_id`, `aggregate_id`, `event_type`, relay/consumer name, and attempt number to correlate traces across services, relays, and consumers. Avoid logging full payloads if they contain sensitive data.

Establish clear retention and archiving policies. Clean up sent events only after a period sufficient for investigation and replay as required; never delete pending or failed events. For large tables, consider time-based partitioning, batched deletes, and appropriate indexes to avoid impacting business transactions.

When deploying a new payload version, older consumers may still be running or older events may still be sitting in the outbox. Therefore, event schemas should remain backward-compatible during transition periods, include `event_version`, and follow a strategy to upgrade consumers before or alongside producers. Changes to field names, data types, or business meaning should be treated as integration contract changes.

## 10. Common Design Mistakes

| Mistake | Consequence | How to address |
| --- | --- | --- |
| Writing outbox in a different transaction than the business transaction | Orders may exist without events, or events may exist for rolled-back changes. | Share the same transaction manager and database transaction. |
| Marking `PUBLISHED` before broker acknowledgement | Messages can be lost if publishing fails. | Mark only after acknowledgement; consumers handle duplicates. |
| Assuming publish happens only once | A crash between publishing and updating status creates duplicates. | Use a stable `event_id` and idempotent consumers. |
| Holding database locks while calling the broker | Increases contention and prolongs transactions when the network is slow. | Perform short lease claims, then publish outside the claim transaction. |
| No bounded retries or dead-letter handling | Failed events can be forgotten or retried indefinitely. | Use backoff, thresholds, alerts, and manual remediation workflows. |
| Not versioning payloads | Consumers may fail when producers change schemas. | Define contracts and compatibility rules. |
| Looking only at the count of sent events | Fails to detect stale backlogs or rising latency. | Track the oldest event age and end-to-end lag. |

## 11. Adoption Workflow

When introducing the Outbox pattern into a Spring Modulith module, you can follow this sequence:

1. Identify business events and consumers; distinguish internal listeners from external systems.
2. Define the event contract: ID, aggregate ID, event type, timestamp, version, and minimal payload.
3. Choose the Event Publication Registry for Spring Modulith-managed publications, event externalization, or a dedicated outbox if custom relay/CDC and operational policies are needed.
4. Ensure aggregates and publication/outbox records are written within the same transaction that needs protection.
5. Build the relay or configure integration, including claiming, broker acknowledgement, retries, leases, and dead-letter handling.
6. Make consumers idempotent using the event ID; clearly define which transaction contains side effects.
7. Test commits, rollbacks, broker failures, crash windows, duplicates, retries, and concurrency.
8. Set up metrics, logs, alerts, retention, replay, and failed-event handling workflows before going to production.

The Outbox pattern turns event delivery into a stateful, recoverable, and observable workflow. Combined with Spring Modulith's application events and module boundaries, it allows modules to express what happened through clear contracts while forwarding and error handling are managed with durable mechanisms.
