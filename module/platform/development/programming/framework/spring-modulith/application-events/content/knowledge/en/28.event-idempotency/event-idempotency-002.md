# Deduplication keys

Idempotency is the ability to receive the same request or event multiple times while producing the same business outcome as if it had been processed once. In an event-driven system, this capability is critical because message brokers, the Event Publication Registry, and retry mechanisms can cause the same event to be redelivered.

A **deduplication key (idempotency key)** is a stable identifier that enables a consumer to recognize when a unit of work has already been processed. For application events, the key is typically based on the event ID and consumer scope. The consumer records the processing marker alongside the business change within an appropriate transaction boundary.

In Spring Modulith, the Event Publication Registry tracks publications per listener and supports recovering incomplete publications. The registry does not by itself guarantee that a business side effect occurs only once. Listeners still need idempotency because they can be invoked again after retries, resubmissions, or when a process stops with an indeterminate outcome.

## 1. Why can the same event be processed multiple times?

An event can be redelivered even when both producer and consumer are operating properly according to their recovery mechanisms. Common scenarios include:

- The producer successfully sends a message to the broker, loses connection before receiving a publisher confirm, and then resends it.
- The consumer completes its database changes, but the process stops before sending an acknowledgement.
- The listener finishes processing, but the publication has not yet been marked completed in the registry.
- The Event Publication Registry resubmits a publication that is still incomplete.
- The broker redelivers a message when the consumer connection or channel closes before acknowledgement.
- An operator replays messages from a dead-letter queue or a replay tool.
- A client resends a request after a timeout without knowing whether the previous attempt succeeded.

For example, an Orders module emits `OrderPaid` so an Accounting module can record revenue. The listener updates its database successfully, but the process stops before the publication is confirmed completed. Upon recovery, the same event can be redelivered. If the listener always inserts a new revenue row, the data will be recorded twice.

Retry is a recovery mechanism; duplicates are a possible outcome of recovery. Consumers must be designed to handle both safely.

## 2. What is an idempotency key?

An idempotency key is a stable identifier for a single logical processing unit. When the same work is redelivered, the key must remain unchanged so the consumer recognizes it as a duplicate delivery.

An event typically carries multiple identifiers with distinct roles:

| Identifier | Meaning | Example |
|---|---|---|
| eventId | Identifies a specific event | UUID of OrderPaid |
| businessId | Identifies a business entity | orderId |
| sagaId | Identifies a multi-step workflow | Ordering saga ID |
| correlationId | Links activities within the same flow | Checkout flow ID |
| idempotencyKey | Identifies a single logical processing at a consumer | accounting:producer-a:event-uuid |

In many cases, the event ID can be used as the idempotency key. However, the key must have a clear scope. If an event is delivered to two independent listeners, listener A having processed it must not cause listener B to skip the event.

A common storage key is:

~~~text
(consumer_id, producer_id, event_id)
~~~

If event IDs are guaranteed to be globally unique, `producer_id` may be omitted. If IDs are only unique per producer, `producer_id` must be retained in the key. `consumer_id` identifies the handler or processing group responsible for that side effect.

Never generate a new event ID on each retry. The event ID must be generated when the event is created and preserved throughout delivery, redelivery, and replay.

## 3. Distinguishing delivery duplicates from business duplicates

Two cases are easily confused:

**Delivery duplicate** is the same event delivered multiple times, usually carrying the same event ID. This is the case that an event-ID-based idempotency key handles well.

**Business duplicate** is two events with different event IDs that represent the same business action that has already occurred. For example, two messages with different IDs both request recording a payment with the same `paymentTransactionId`.

An inbox table keyed by event ID only eliminates redeliveries of the same event. It does not automatically reject two events with different IDs that represent the same transaction. For the latter case, additional business constraints are needed, such as a unique constraint on `paymentTransactionId`, `invoiceNumber`, or the source system's transaction key.

Examples:

| Scenario | Appropriate protection mechanism |
|---|---|
| Same OrderPaid redelivered | Unique key by consumer and eventId |
| Two events with different IDs referencing one payment transaction | Unique constraint on paymentTransactionId |
| Client resends the same create-order command | Request idempotency key and order constraint |
| Same event arrives at two independent listeners | Separate inbox scope per consumer |
| Older event arrives after a newer event | Sequence/version check in addition to deduplication |

Do not use `orderId` as a unique key across all events of an order. A single order can validly emit multiple different events such as `OrderPaid`, `OrderPacked`, and `OrderShipped`. A deduplication key must identify a specific action without blocking valid business transitions.

## 4. The inbox pattern and marker table

The inbox pattern stores markers of events already processed by a consumer. The inbox table needs a unique key so the database protects even against concurrent duplicate deliveries.

Example schema:

~~~sql
CREATE TABLE processed_events (
    consumer_id   VARCHAR(120) NOT NULL,
    producer_id   VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_id, producer_id, event_id)
);
~~~

When a consumer receives an event, it attempts to insert the key into the inbox. If the key already exists, the event has already been processed within this consumer's scope. If the insert succeeds, the consumer proceeds with the business changes in the same transaction.

With PostgreSQL, claiming processing rights can use `ON CONFLICT DO NOTHING`:

~~~sql
INSERT INTO processed_events (
    consumer_id,
    producer_id,
    event_id,
    processed_at
)
VALUES (
    :consumerId,
    :producerId,
    :eventId,
    CURRENT_TIMESTAMP
)
ON CONFLICT (consumer_id, producer_id, event_id)
DO NOTHING;
~~~

If the number of inserted rows is 1, this is the first processing attempt. If the row count is 0, the key already exists and the consumer can finish this delivery as an already-completed duplicate.

The syntax above is a PostgreSQL example. For other database engines, use an equivalent insert-if-absent mechanism or unique constraint. The core point is that the decision to claim the key must be atomic at the database level; checking with a separate `SELECT` before an `INSERT` is not safe when multiple consumers run concurrently.

## 5. Recording the inbox and business changes in the same transaction

For side effects within the same database, the inbox marker and business changes must commit or roll back together.

~~~mermaid
flowchart TD
    A["Consumer receives event"] --> B["BEGIN transaction"]
    B --> C["Insert idempotency key"]
    C --> D{"Insert succeeded?"}
    D -->|No, key already exists| E["Skip duplicate"]
    D -->|Yes| F["Update business data"]
    F --> G{"Business logic succeeded?"}
    G -->|Yes| H["COMMIT inbox + data"]
    G -->|No| I["ROLLBACK both"]
    H --> J["ACK / complete publication"]
    E --> J
    I --> K["Retry per policy"]
~~~

If the business change fails, the transaction rolls back the inbox marker as well. The next delivery attempt can still try to process it. If the marker were committed first and the process stopped before updating the business data, a retry would see the key already present and skip the incomplete work.

Handler service example:

~~~java
@Service
class AccountingEventHandler {

    private final ProcessedEventRepository inbox;
    private final RevenueRepository revenue;

    AccountingEventHandler(
            ProcessedEventRepository inbox,
            RevenueRepository revenue) {
        this.inbox = inbox;
        this.revenue = revenue;
    }

    @Transactional
    public void handle(OrderPaid event) {
        boolean firstDelivery = inbox.registerIfAbsent(
            "accounting",
            event.producerId(),
            event.eventId()
        );

        if (!firstDelivery) {
            return;
        }

        revenue.record(
            event.orderId(),
            event.paymentTransactionId(),
            event.amount(),
            event.currency()
        );
    }
}
~~~

`registerIfAbsent` is an application-defined repository method that must be implemented using an atomic insert operation and a unique constraint. The example assumes `inbox` and `revenue` share the same database transaction manager. If the two repositories belong to different databases or transaction managers, a standard `@Transactional` annotation does not make them a single atomic transaction.

A listener can delegate to this service:

~~~java
@Component
class AccountingListener {

    private final AccountingEventHandler handler;

    AccountingListener(AccountingEventHandler handler) {
        this.handler = handler;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        handler.handle(event);
    }
}
~~~

This example illustrates separating the listener from business handling. Ensure that the transaction actually encompasses both the inbox and the data changes, depending on Spring configuration and how the listener is invoked. Do not place `@Transactional` on an internal self-invocation within the same bean and assume a transaction proxy is always active.

## 6. Why SELECT followed by INSERT is not enough

A seemingly reasonable approach is checking whether the key exists, and if not, processing and then saving the key:

~~~java
if (!inbox.existsByEventId(event.eventId())) {
    revenue.record(event);
    inbox.save(event.eventId());
}
~~~

This approach has a race condition. Two threads or two instances can both read "does not exist," and then both record the revenue. An application-level check cannot lock execution across multiple instances.

Let the database perform the check-and-claim in a single atomic operation. A unique constraint is the final line of defense even when two consumers receive the message at the exact same moment.

If your database does not directly support insert-if-absent, you can insert and handle unique constraint violations in a way compatible with your transaction manager. Check the transaction state after a constraint error; some database engines mark the transaction as unusable after an error, meaning you cannot simply catch the exception and execute additional queries within the same transaction.

## 7. Idempotency with side effects in external systems

Not all side effects live in the consumer's database. A listener may call a payment gateway, send an email, create a shipping label, or invoke another service's API.

A database transaction cannot roll back a side effect that has already occurred in a remote system. For example:

1. The consumer calls the payment gateway and the transaction succeeds.
2. The gateway returns a success response.
3. The consumer stops before saving the result and the inbox marker.
4. The message is redelivered.
5. The consumer calls the gateway again.

If the gateway supports an idempotency key, pass the same key on every retry. The gateway recognizes the repeated request and returns the result of the previously created transaction instead of creating a new one.

~~~java
paymentGateway.capture(
    paymentId,
    event.amount(),
    event.eventId().toString()
);
~~~

Here the event ID is just an example key. The contract with the target service must specify the key's scope, retention duration, and behavior when the same key is sent with a different payload.

If the target service does not support idempotency, use a durable workflow to track states such as `PENDING`, `REQUESTED`, `SUCCEEDED`, `FAILED`, or `NEEDS_RECONCILIATION` / `UNKNOWN`. When a timeout leaves the outcome uncertain, query status or reconcile before resending an operation that can produce side effects. Do not automatically treat a timeout as a failure.

## 8. Idempotency keys for APIs and commands

The same principle applies to APIs receiving requests that a client may retry. The client generates an idempotency key for one business intent and keeps the key constant across retries.

For example, a client sends a create-payment command with key `checkout-2026-00421`. The server stores the key, a request hash, and the outcome. If it receives the same key with the same request again, the server returns the stored result. If it receives the same key with a different payload, the server rejects the request because the client is reusing one key for two different intents.

A request record may store:

- The idempotency key and client/tenant scope.
- Hash of the canonicalized payload.
- Processing status.
- Result or created resource ID.
- Start, completion, and expiration timestamps.
- Error code to return when the request is resent.

Do not use a global key space across all requests. Keys must be scoped by client, tenant, or operation type to avoid collisions between unrelated parties.

## 9. Idempotency does not replace ordering checks

Deduplication prevents the same event from being applied multiple times. It does not prevent an older event from arriving after a newer event.

For example, a consumer receives `OrderShipped` first and then `OrderPaid` due to retries or delivery configuration. Both events have different IDs, so the inbox treats both as new events. If the consumer applies them blindly, the order status may regress.

For ordered aggregates, include a version or sequence number in the event:

~~~json
{
  "eventId": "e9f2d2b3-44b2-4a73-aaf4-3f31f5e6e2c1",
  "orderId": "ORD-42",
  "aggregateVersion": 7,
  "eventType": "OrderShipped"
}
~~~

The consumer checks the version against the stored state. Events with stale or invalid versions are handled according to the stale-event policy; events with a version gap may be delayed, supplemented via query, or trigger resynchronization.

Idempotency and ordering solve two different problems: one prevents applying the same work repeatedly, while the other protects the valid sequence of state transitions.

## 10. Idempotency in Spring Modulith

The Spring Modulith Event Publication Registry records publications per listener. With persistent registry storage, the application can find and resubmit incomplete publications after failures. This is an application-side delivery recovery mechanism.

Idempotency protects side effects on the listener side. The two mechanisms complement each other:

| Mechanism | Question answered |
|---|---|
| Event Publication Registry | Has the publication to this listener been recorded as completed? |
| Inbox/idempotency store | Has this consumer already applied this event to business state? |
| Broker acknowledgement | Has the consumer acknowledged delivery to the broker? |
| Saga state store | What state is the multi-step workflow currently in? |

If a listener commits business data but the process stops before the registry records the publication as completed, the registry can resubmit it. The inbox recognizes the already-processed event and skips duplicate side effects; the listener can complete the redelivery so the publication is marked completed.

The registry is not a business deduplication table and does not replace unique constraints in the consumer's database. Conversely, an inbox does not replace the publication registry because an inbox does not tell the producer which publications have not yet been delivered successfully.

For asynchronous listeners or externalized events, consider the transaction phase, publication storage, and actual integration acknowledgement mechanics. Do not infer that an event has been finally processed merely because the producer publication has completed.

## 11. How long should idempotency records be retained?

If inbox records are deleted too early, a replayed old event may be processed as new. Retention duration must cover the entire window during which an event can reappear:

- Broker and dead-letter queue retention.
- Window during which the Event Publication Registry can resubmit.
- Consumer and retry-queue retry windows.
- Operations replay or backfill policies.
- Backup retention periods that could be restored.
- Business reconciliation and audit requirements.

For financial events or critical transactions, you may need to retain markers long-term or maintain a durable business constraint rather than relying solely on an inbox table with a TTL.

If the inbox table grows large, it can be partitioned or archived by time. Before deleting records, verify clearly that old events are no longer eligible for replay or that the system still has another layer of business protection. TTL is a retention policy, not an arbitrary technical value.

## 12. Handling in-progress states and long-running work

For short operations inside a single database transaction, inserting the inbox marker and committing business changes together is the simplest model.

For long-running work or calls across multiple systems, you cannot keep a single database transaction open throughout the entire process. In those cases, you can use an inbox/work-item table with statuses:

~~~text
RECEIVED
PROCESSING
SUCCEEDED
RETRY_WAIT
FAILED
NEEDS_RECONCILIATION
~~~

Upon receiving an event, the consumer inserts a work item using a unique idempotency key. A worker acquires the item using a lease or time-bounded claim mechanism. If the worker dies, the lease expires and the work can be claimed again. Individual steps must have their own checkpoints and idempotency so retries resume safely.

Do not leave the `PROCESSING` status indefinitely without a lease, heartbeat, or recovery mechanism. Do not mark `SUCCEEDED` before critical side effects complete. If an external outcome is uncertain due to a timeout, transition to `NEEDS_RECONCILIATION` to check status before retrying.

## 13. Ensuring idempotency when emitting follow-up commands

A handler may both update the database and emit an event or send a follow-up command. If updating state and sending the message are two independent operations, the process can stop between the two steps.

For example, a handler records `InventoryReserved` and sends `AuthorizePayment`. If the database commits but sending the command fails, the saga may get stuck. If sending the command succeeds but the process stops before recording that it was sent, the command may be sent again.

A transactional outbox records outgoing messages in the same transaction as the business changes. A separate publisher reads the outbox and sends messages with retries and a stable event ID. The command consumer continues to use an inbox/idempotency mechanism to handle duplicates.

Outbox and inbox complement each other:

- Outbox protects emitting messages after data changes commit.
- Inbox protects applying messages on the receiving side.
- Idempotency keys keep side effects safe whenever any leg is retried.

No single deduplication key can replace coordinating transaction boundaries across the entire system.

## 14. Testing idempotency

Tests must prove that delivering the same event twice produces only one business outcome, even under failures or concurrent execution.

Scenarios to test:

- Delivering the same event twice sequentially produces only one side effect.
- Two threads or two instances processing the same event concurrently result in only one claiming the inbox key.
- A business error rolls back both the inbox marker and the data changes.
- Database commits, but the consumer loses its acknowledgement; redelivery does not create duplicate side effects.
- Two different event IDs with the same `paymentTransactionId` are blocked by a business constraint.
- Two independent consumers can both process the same event because the inbox key is consumer-scoped.
- An older event arriving after a newer event is handled according to the version/sequence policy.
- The same API idempotency key with a different payload is rejected.
- Calling an external service with the same idempotency key does not create a second transaction.
- Replaying an event after a long period remains protected under the retention policy.
- A worker stopping in `PROCESSING` state can recover via lease expiration or reconciliation.

For concurrency tests, do not merely mock the repository. Use a real database or compatible environment to verify unique constraints and actual transaction isolation. For external side effects, use a stub capable of tracking execution counts per idempotency key and simulating timeouts after execution has occurred.

## 15. Common design mistakes

**Generating a new event ID on each retry.** The consumer treats every delivery as a distinct event. Generate the ID once when the event is formed and preserve it across retries.

**Using SELECT then INSERT as a deduplication check.** Two instances can both pass the check simultaneously. Use a unique constraint and an atomic insert.

**Saving the inbox marker in a separate transaction before business logic.** If the process stops after saving the marker, a retry may skip incomplete work. Commit the marker together with business changes when they share the same database.

**Using eventId alone as the key across all consumers.** One listener may inadvertently block another listener. Include consumer identity in the key scope.

**Preventing only delivery duplicates while ignoring business duplicates.** Two different event IDs can still represent the same transaction. Add unique constraints on business keys.

**Acknowledging the message before durable processing.** The broker may discard the message before business state is committed. Acknowledge only after the transaction or durable work item completes according to design.

**Treating idempotency as exactly-once delivery.** The broker can still deliver duplicates. The goal is making side effects take effect once within the defined business scope.

**Deleting inbox records too soon.** Replays or delayed redeliveries may execute again. Tie retention to retry windows, replay policies, and audit requirements.

**Ignoring side effects in external systems.** A database transaction cannot roll back a remote API call. Use idempotency keys on the target service or reconciliation workflows.

## Conclusion

Deduplication keys allow consumers to recognize when an event or request has already been applied. For application events, keys typically combine consumer identity, producer identity, and event ID. The inbox pattern paired with a unique constraint claims the key atomically; business changes and inbox markers must commit in the same transaction when they reside in the same database.

In Spring Modulith, the Event Publication Registry assists with tracking and recovering publications, while idempotency protects side effects when listeners are invoked again. By combining inbox/outbox, external service idempotency keys, version checks, retention policies, and concurrency testing, a system can retry and replay events while preserving consistent business outcomes.
