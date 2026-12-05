# Missing Idempotency

Missing idempotency is an anti-pattern in event-driven systems where a consumer executes side effects every time it receives a message without recognizing redeliveries of the same work. When a broker delivers duplicates, a listener is retried, or a publication is recovered, the same event can create duplicate records, deduct inventory multiple times, send duplicate emails, or capture payments repeatedly.

The issue rarely surfaces on the happy path. The producer publishes an event, the consumer receives it once, and everything appears correct. The bug only shows up when a process stops at an unfortunate moment, an acknowledgement is lost, a network timeout occurs, or an operator replays messages. Therefore, testing with a single successful publish does not prove a consumer is safe.

In Spring Modulith, application events enable modules to communicate via business contracts, and the Event Publication Registry tracks publications to listeners. The registry can support recovering incomplete publications; listeners must therefore tolerate being invoked again. Idempotency protects business side effects when that happens. It is a consumer design requirement, not an inherent property of a broker or registry.

## 1. What is the missing idempotency anti-pattern?

A non-idempotent handler produces different outcomes on repeated runs, even when the inputs represent the exact same business action. For example:

~~~java
@ApplicationModuleListener
void on(OrderPaid event) {
    accountingRepository.insertRevenue(
        event.orderId(),
        event.amount()
    );
}
~~~

If the same `OrderPaid` event is delivered twice, this code can insert two revenue rows. The handler records no processing marker, has no protective unique constraint, and does not check whether the business transaction was already applied.

Idempotency is the property where applying the same logical request multiple times produces the same final business state as applying it once. In event processing, this is commonly achieved using a stable idempotency key, an inbox record, and database unique constraints.

Do not confuse idempotency with a handler being invoked only once. Distributed systems typically must tolerate repeated deliveries. The practical goal is to prevent duplicated side effects even when deliveries or executions happen multiple times.

## 2. Why can an event be delivered multiple times?

Duplicate delivery is a normal part of many recovery mechanisms. Typical situations include:

- A producer sends a message to a broker successfully but loses the connection before receiving a publisher confirm, so it resends.
- A consumer commits the database transaction and crashes before sending an acknowledgement.
- A broker delivers a message, but the consumer connection closes before the broker receives the ack.
- A listener finishes processing, yet the Event Publication Registry has not yet recorded publication completion.
- Incomplete publications are resubmitted after an application restart.
- Retry queues, dead-letter redrives, or replay tools reintroduce old messages.
- A client resends a command after a timeout because it does not know whether the previous attempt succeeded.
- Two consumer instances receive the same logical event during an overlapping window.

For example, with RabbitMQ, a consumer updates the database and then crashes before `basicAck`. The broker may redeliver the message. With Kafka, a consumer processes a record and stops before committing the offset; the record can be read again after a consumer group rebalance or restart.

Delivery details vary across brokers and configurations, but the principle stays the same: consumers must never assume each event arrives only once.

## 3. Failure windows that create duplicate side effects

A common flaw is that side effects and acknowledgements happen across two separate systems. Without an atomic transaction spanning both the database and the broker, there is always a window where a consumer cannot be certain both sides completed.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Database
    B->>C: Deliver OrderPaid
    C->>D: Insert revenue
    D-->>C: Commit success
    Note over C: Process stops before ACK
    B->>C: Redeliver OrderPaid
    C->>D: Insert revenue again
    D-->>C: Commit duplicate
    C->>B: ACK
~~~

If the consumer acks before committing to the database, another failure window opens: the broker discards the message, yet the database has not persisted the business change. In that case, the event can be lost from processing.

If the consumer commits first and acks afterward, duplicates can occur when the ack fails. This is generally the better trade-off for at-least-once processing, but it requires idempotency so redeliveries do not repeat side effects.

No simple ordering between two independent operations creates end-to-end exactly-once by itself. You need a combination of local transactions, inbox/outbox, idempotency keys, and controlled recovery.

## 4. Business consequences

Missing idempotency does more than inflate row counts. It can break invariants and cause hard-to-reverse impacts.

| Domain | Duplicate side effect | Consequence |
|---|---|---|
| Accounting | Recording revenue twice | Corrupted reports and ledgers |
| Inventory | Deducting stock twice | Negative inventory or phantom stockouts |
| Payments | Capturing the same transaction multiple times | Charging customers multiple times |
| Shipping | Creating multiple shipments | Duplicate deliveries and extra cost |
| Notifications | Sending repeated emails/SMS | Poor customer experience |
| Loyalty | Awarding points multiple times | Erroneous rewards issued |
| Process manager | Creating the same saga step repeatedly | Inconsistent workflow state |

Some side effects can be fixed by deleting duplicate rows. Others require compensation, refunds, recalling shipments, or contacting customers. The closer to financial or external systems, the higher the remediation cost.

Do not judge severity solely by duplicate count. Evaluate whether the side effect is reversible, whether data impacts external systems, and whether reconciliation can identify the authoritative record.

## 5. Signs to watch for

This anti-pattern often shows the following symptoms:

- Listeners insert or update without an event ID, business key, or inbox marker.
- The same event appears multiple times in logs and produces multiple business outcomes.
- Retries inflate record counts or resend identical notifications.
- Replaying from a DLQ creates new transactions even though earlier ones succeeded.
- Two instances concurrently process the same event and both persist side effects.
- External API timeouts lead to retrying potentially billable operations.
- The database lacks a unique constraint for the logical operation.
- Tests only publish once and never simulate redelivery.
- The team believes the broker or Event Publication Registry guarantees exactly-once.

Another sign is code using check-then-insert:

~~~java
if (!repository.existsByEventId(event.eventId())) {
    repository.save(toRecord(event));
}
~~~

This snippet still has a race condition. Two threads can both observe that no record exists yet and both perform the insert. Application-level checks do not replace unique constraints and atomic key registration in the database.

## 6. Event IDs and idempotency keys must be stable

An event ID identifies a specific event. An idempotency key identifies a single logical execution within the scope of a consumer or operation. In many designs, the event ID is the primary component of the key.

A composite key can look like:

~~~text
(consumer_id, producer_id, event_id)
~~~

`consumer_id` distinguishes independent listeners. The same event may validly be processed by both the Accounting module and the Notification module; Accounting having processed it must not cause Notification to skip the event.

`producer_id` is needed if event IDs are only unique within a producer's scope. If event IDs are guaranteed globally unique, this component may be omitted.

Do not generate a new event ID on retry or redrive. If every resend mints a new UUID, consumers will treat each delivery as distinct work and deduplication breaks down.

A correlation ID typically links multiple events within a workflow. Do not use `correlationId` as an idempotency key when a workflow involves multiple valid events, or distinct events will collapse into one.

## 7. Inbox pattern and unique constraints

The inbox pattern records a marker for events already processed by a consumer. The database enforces the key with a unique constraint so even two concurrent deliveries cannot both claim execution rights.

Example inbox table:

~~~sql
CREATE TABLE processed_events (
    consumer_id   VARCHAR(120) NOT NULL,
    producer_id   VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_id, producer_id, event_id)
);
~~~

With PostgreSQL, you can use `INSERT ... ON CONFLICT DO NOTHING` to register the key atomically:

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

If the insert creates one row, the consumer claimed the key and can execute business logic. If no row is inserted, the key already exists; the consumer can finish this delivery as an already-processed duplicate.

The statement above is a PostgreSQL example. For other databases, use an equivalent insert-if-absent mechanism or unique constraint. Do not replace the atomic operation with a `SELECT` followed by an `INSERT`.

## 8. Writing the inbox record and side effects in the same transaction

When side effects reside in the same database, the inbox marker and business state changes must commit or roll back together.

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

`registerIfAbsent` must rely on an atomic insert and unique constraint. If `revenue.record` fails, the transaction rolls back the inbox marker as well, allowing the next delivery to attempt processing again.

The listener can delegate to the service:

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

Separating the listener and service ensures the transaction proxy activates on cross-bean calls. Do not annotate a method with `@Transactional`, call it internally within the same bean, and assume the transaction proxy is active.

This example assumes the inbox and revenue tables share the same database and transaction manager. If they live in two separate databases, a single standard `@Transactional` does not make them atomic together.

## 9. Do not rely on event IDs to block all business duplicates

An event-ID inbox handles redelivery of the exact same event well. It does not automatically detect two events with different IDs that represent the same business transaction.

For example, two messages with different `eventId` values might both carry `paymentTransactionId = PAY-9001`. A producer may have emitted the same action twice, or two adapters may have generated two events for a single transaction.

In this case, add a constraint on the business key:

~~~sql
ALTER TABLE revenue_entries
ADD CONSTRAINT uq_revenue_payment
UNIQUE (payment_transaction_id);
~~~

Other examples:

| Logical operation | Potential business key |
|---|---|
| Recording payment | paymentTransactionId |
| Creating shipment | shipmentRequestId or orderId depending on rules |
| Awarding points | loyaltyOperationId |
| Issuing invoice | invoiceRequestId |
| Reserving a line item | orderId + lineItemId + reservationType |

Do not use `orderId` as a unique key across every event for an order. A single order can validly emit `OrderPaid`, `OrderPacked`, and `OrderShipped`. The key must identify one exact logical action without blocking distinct business steps.

If two events share the same business key yet carry different payloads, do not treat it as an ordinary duplicate. Record a conflict, compare payload hashes, and quarantine for investigation.

## 10. Idempotency for external side effects

A database transaction cannot roll back an API call already executed on a remote system. For example, a listener calls a payment gateway, the gateway captures successfully, and the response is lost. The consumer does not know whether the transaction succeeded and might call again.

If the target service supports idempotency keys, pass the exact same key across every retry:

~~~java
paymentGateway.capture(
    event.paymentTransactionId(),
    event.amount(),
    event.eventId().toString()
);
~~~

The target service's contract must define key scope, key retention duration, and behavior when the same key is sent with a different payload. If the same key arrives with a different amount, the service should reject it rather than ambiguously returning a stale result.

If the target service does not support idempotency, persist workflow states such as `REQUESTED`, `SUCCEEDED`, `FAILED`, or `UNKNOWN`. When a timeout leaves the result unclear, query state or reconcile before retrying an operation that can produce irreversible effects.

Do not treat a timeout as a guaranteed failure. A timeout only means the consumer did not receive a response within the deadline; the remote side effect may already have completed.

## 11. Idempotency for API commands

The same anti-pattern appears when a client resends an API request after a timeout or connection drop—for instance, a user clicking pay twice or an HTTP client automatically retrying a POST.

The API can accept an `Idempotency-Key` header and store:

- Key scoped by client or tenant.
- Hash of the normalized request.
- Processing state and start timestamp.
- Outcome or created resource ID.
- Completion timestamp and key expiration time.

When receiving the same key with the same payload, the server returns the stored result. If the same key arrives with a different payload, the server rejects it because one key must not represent two distinct business intents.

Keys must be scoped. Do not share a single global key space across all clients. At the same time, do not generate a fresh request ID on every retry; clients must keep the same key for the same intent.

## 12. Retries and the Event Publication Registry

Spring Modulith's Event Publication Registry tracks publications per listener. With a persistent registry, the application can find and resubmit incomplete publications after errors.

An important scenario:

1. A listener updates revenue and the transaction commits.
2. The process stops before the publication is marked completed.
3. The registry still sees the publication as incomplete.
4. The publication is resubmitted.
5. The listener receives the same event again.

If the listener lacks idempotency, step 5 can record revenue a second time. The registry helps recover delivery, yet cannot infer whether business side effects committed unless the listener maintains its own marker.

When combining an inbox and transactions properly, resubmission sees the key already exists and skips repeating side effects. The listener completes normally, allowing the publication to be marked complete by the registry mechanism.

Do not treat the registry as an inbox. The registry manages publication delivery per listener; the inbox manages applying the event to business state. The two components answer different questions and complement each other.

## 13. An outbox does not replace an inbox

A transactional outbox lets a producer persist business state and outgoing messages in the same transaction. A publisher reads the outbox and sends messages to a broker. If the publisher is unsure whether the previous send succeeded, the message may be sent again.

An outbox protects the publishing side; an inbox protects the receiving and side-effect application side:

~~~mermaid
flowchart LR
    A["Business transaction"] --> B["Outbox record"]
    B --> C["Publisher retry"]
    C --> D["Broker delivery"]
    D --> E["Consumer inbox"]
    E --> F["Business side effect"]
~~~

A producer with an outbox can still send the same message multiple times. A consumer with an inbox still cannot guarantee on its own that the producer recorded outgoing messages reliably. The system must choose mechanisms for both boundaries.

If the application uses Spring Modulith's Event Publication Registry or an externalization adapter, clarify exactly which mechanism records publications, which dispatches to the broker, and which marks consumer processing. Do not lump everything under a vague "exactly-once" label.

## 14. Concurrency: two consumers receiving the same event simultaneously

Deduplication must remain safe when two instances process the same key concurrently. A `SELECT` then `INSERT` pattern fails here because both can observe that the key does not yet exist.

A unique constraint is the final synchronization point in the database. Two transactions race to insert the same key; only one can create the record. The winning transaction executes the side effect alongside the inbox marker; the losing transaction detects the conflict and skips the side effect.

For databases without `INSERT ... ON CONFLICT`, use an insert and handle unique violations according to the database's transaction semantics. Some databases abort the active transaction after a constraint violation, so roll back or use an appropriate mechanism rather than catching the exception and continuing to query inside the same transaction.

If side effects span multiple systems, a local unique constraint does not protect the entire chain. You need idempotency at each target, durable workflows, or sagas with recoverable steps.

## 15. Ordering is a separate concern from idempotency

Idempotency prevents applying the same work multiple times; it does not guarantee events are applied in order.

For example, a consumer receives `OrderShipped` before `OrderPaid`. The two events have different IDs, so the inbox treats both as new. If the handler applies them blindly, state can regress or invariants can break.

Events can carry `aggregateVersion` or a sequence number. The consumer checks the version against persisted state:

- Next valid version: apply.
- Older or already-applied version: ignore per stale-event policy.
- Gap in version numbers: wait for missing events, query additional state, or resynchronize.

Do not use event IDs to solve ordering. You need sequences/versions, partitioning, or per-aggregate serialization.

## 16. Replay and dead-letter queues expose missing idempotency

Replay is reintroducing old events into processing. It can happen when recovering from a DLQ, fixing a consumer bug, rebuilding a projection, or running a backfill.

If a consumer is not idempotent, replay can:

- Create a new transaction for an already-captured payment.
- Resend emails or SMS messages.
- Award loyalty points a second time.
- Create duplicate shipments.
- Re-emit commands that trigger side effects in other participants.

Before replaying, identify which kinds of processing can safely rerun. Projections can be rebuilt into a fresh data store; irreversible side effects require an inbox, unique business keys, or target-system idempotency keys.

Keep event IDs stable across redrives. Do not mint new IDs to bypass deduplication. If an intentional rerun is needed as a new business operation, issue a new command with a new operation ID and audit the reason.

## 17. Retention period for idempotency records

If inbox records are purged too early, old replayed events can be mistaken for new ones. Retention must span the entire window during which a message may reappear:

- Message retention in brokers and dead-letter queues.
- Retry and resubmission windows of the Event Publication Registry.
- Recoverable backup retention periods.
- Operations-permitted redrive/replay windows.
- Auditing and business reconciliation requirements.

For payments or ledgers, business unique keys may need long-term retention instead of relying solely on a TTL-based inbox. For less critical events, retention can be shorter, provided the decision is explicit and tested against replay policies.

If the inbox table grows large, partition or archive by time. Before deleting records, prove old events can no longer be replayed or that another business constraint still protects side effects.

## 18. Testing for missing idempotency

Tests that publish once rarely catch this anti-pattern. Test suites must simulate sequential duplicates, concurrent duplicates, and failure windows.

| Scenario | Trigger | Expected with idempotency |
|---|---|---|
| Sequential redelivery | Send the same event twice | Single side effect |
| Concurrent delivery | Two threads process the same key simultaneously | Only one transaction executes side effects |
| Crash after commit before ack | Redeliver event after commit | No second write |
| Listener resubmit | Incomplete publication recovered | No repeated business action |
| DLQ redrive | Reintroduce an already-processed event | No repeated side effect |
| Business duplicate | Different event IDs, same payment ID | Unique constraint blocks duplicate transaction |
| External timeout | Gateway succeeds, response lost | Same idempotency key yields same result |
| Key conflict | Same key, different payload | Conflict recorded, not silently ignored |
| Retention boundary | Replay old event | Behavior matches retention policy |

For concurrency tests, use a real database or compatible environment to verify unique constraints and transaction isolation. Mocked repositories cannot prove two racing transactions stay safe.

To simulate a crash after commit before ack, separate transaction processing from acknowledgement in the test harness, or stop the consumer after transaction completion and replay the same message. Do not merely invoke the handler method twice and assume you simulated full broker delivery.

## 19. Observing and reconciling duplicates

Idempotency needs operational signals. Monitor:

- Duplicate keys received by consumers.
- Side effects blocked by the inbox.
- Conflicts with the same key but different payloads.
- Unique constraint violations per consumer.
- Replayed/redriven event counts.
- Duplicate business transactions caught via business keys.
- External API requests served with idempotent responses.
- Inbox record age and retention policy compliance.

Structured logs should include consumer ID, event ID, logical operation ID, producer, source, correlation ID, and deduplication outcome. Do not put event IDs or order IDs into high-cardinality metric tags; use logs/traces to investigate individual cases.

Periodic reconciliation can compare logical event counts against business operation counts, inspect unique keys, and detect distinct event IDs sharing the same business key. If duplicates did produce side effects, establish an audited compensation or correction procedure.

## 20. How to fix the anti-pattern

When you uncover a non-idempotent consumer, remediate in sequence:

1. List all side effects the listener produces, including databases and external systems.
2. Identify a stable logical operation ID for each side effect.
3. Choose the idempotency key scope by consumer and producer.
4. Add an inbox table or unique business constraints.
5. Place the inbox marker and side effects inside the same transaction when sharing a database.
6. For external APIs, use target-side idempotency keys or a reconciliation workflow.
7. Ensure retries and replays preserve the original event ID.
8. Test sequential duplicates, concurrent duplicates, and failure windows.
9. Monitor blocked duplicates and conflicts in production.
10. Define retention and remediation procedures for previously duplicated data.

Do not add an in-memory boolean processed flag per instance to solve duplicates. Process restarts wipe the flag and multiple instances do not share state. Markers must be durable and synchronized where side effects commit.

## 21. Common misconceptions

**The broker guarantees exactly-once so consumers do not need idempotency.** Delivery semantics do not automatically protect all database or external API side effects. Consumers still must handle duplicates.

**The Event Publication Registry calls each listener only once.** The registry tracks publications and recovers incomplete ones; recovery can result in repeat invocations.

**Checking with SELECT before INSERT is enough.** Two instances can both pass the check. Use unique constraints and atomic inserts.

**Different event IDs mean different business operations.** Two events can represent the exact same payment or operation. Separate business keys are needed.

**Ack first to avoid duplicate messages.** Doing so can drop messages if the database has not committed. Commit business changes before acking and rely on idempotency to tolerate redelivery.

**Only database idempotency is needed.** Payment APIs or email providers create side effects outside the database. Protect every boundary.

**Delete inbox records on replay so handlers rerun.** That can trigger irreversible side effects. Replays require explicit policies and auditing.

**Use correlation ID as the idempotency key.** One workflow spans multiple distinct events. Keys must identify a single specific logical operation.

## Conclusion

Missing idempotency allows every redelivery, retry, or replay to trigger additional side effects. This anti-pattern often hides on the happy path and only surfaces when a consumer stops between commit and acknowledgement, two instances process concurrently, or old messages are replayed.

With Spring Modulith, the Event Publication Registry helps track and recover publications; listeners must protect their own side effects with idempotency. Combining stable event IDs, the inbox pattern, unique business constraints, transactional atomicity, idempotency keys for external services, ordering/version checks, and failure-window testing makes consumers resilient to duplicates while preserving business invariants.
