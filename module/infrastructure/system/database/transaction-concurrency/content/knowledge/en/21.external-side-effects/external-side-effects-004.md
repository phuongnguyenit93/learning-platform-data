# Relaying Outbox Events and Handling Duplicate Delivery

A transactional outbox lets an application persist business changes and event emission intent in the same database transaction. After the transaction commits, a relay process reads the outbox records and forwards them to a message broker or receiving system. This avoids the dual-write gap between the database and the broker, though it does not automatically make delivery exactly-once.

The relay may send an event successfully and then crash before marking the outbox record as sent. Upon restarting, it will send the same event again. Consumers must therefore accept **at-least-once delivery** and handle duplicates safely.

A complete design coordinates three parts: writing the outbox inside the business transaction, relaying events with a recoverable claim/retry mechanism, and handling events on the consumer side using idempotency or inbox/deduplication. Each part has its own commit boundary, and you must explicitly define what happens when a process stops between steps.

## 1. How Does an Outbox Solve the Dual-Write Problem?

A use case often needs to modify data in a database and notify another system. For example, when confirming an order, the application must:

1. Update the order status to **CONFIRMED**.
2. Send an **OrderConfirmed** event to the broker for inventory, shipping, or notification services to process.

If writing to the database and publishing the message are two independent operations, there are two failure windows:

- The database commits successfully, but the application dies before publishing. Other systems never receive the event.
- Publishing succeeds, but the database rolls back or fails to commit. Consumers receive an event describing a change that does not exist.

The two operations are not part of the same ACID transaction. A standard database transaction cannot automatically roll back a message already accepted by a broker.

A transactional outbox writes the event into a table in the same database as the business data:

~~~sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id
  AND status = 'PENDING';

INSERT INTO outbox_events (
    event_id,
    aggregate_type,
    aggregate_id,
    event_type,
    payload,
    created_at
)
VALUES (
    :event_id,
    'Order',
    :order_id,
    'OrderConfirmed',
    :payload,
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

If the transaction commits, both the order status and the outbox record exist together. If it rolls back, neither is committed. The relay can read the outbox afterward and publish the event.

The outbox guarantees that **the intent to emit an event is stored alongside the business change**. It does not guarantee that the broker has received the event at commit time, nor does it guarantee that the message is delivered strictly once.

## 2. Outbox Data Model

An outbox table needs enough information for the relay to identify, deliver, retry, and diagnose each event. Example:

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(200) NOT NULL,
    aggregate_version BIGINT,
    event_type VARCHAR(200) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ,
    attempts INT NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    locked_by VARCHAR(200),
    locked_until TIMESTAMPTZ,
    claim_token UUID,
    last_error TEXT
);
~~~

Field meanings:

| Field | Purpose |
|---|---|
| **event_id** | Stable identifier of an event; used as the deduplication key on the consumer side |
| **aggregate_type**, **aggregate_id** | Identifies which business aggregate the event belongs to |
| **aggregate_version** | Version or sequence number of the event within the aggregate, if business logic requires ordering |
| **event_type** | Event type for consumer routing and handling |
| **payload** | Event data captured at the time of the transaction creating the outbox entry |
| **created_at** | Timestamp when the outbox record was created |
| **published_at** | Timestamp when the relay recorded that the broker acknowledged the message |
| **attempts** | Number of send attempts made by the relay |
| **available_at** | Earliest timestamp at which a retry is allowed |
| **locked_by**, **locked_until** | Claim/lease metadata so multiple relays can work concurrently |
| **last_error** | Most recent error for operational diagnostics |

You may add **schema_version**, **correlation_id**, **causation_id**, **trace_id**, **partition_key**, **tenant_id**, or **dead_lettered_at** as needed. Avoid putting secrets or unnecessary data inside event payloads.

**event_id** must be generated once and kept unchanged across retries. If the relay generates a new event ID on each resend, consumers will treat the redeliveries as distinct events and deduplication will fail.

### Events Should Be Immutable After Creation

Once the business transaction commits, event content should be treated as immutable. The relay should not rebuild the payload by reading the current aggregate state and replacing the old event's content. Current state may have changed many times since the event was created.

For example, **OrderConfirmed** must reflect data at the moment the order was confirmed. If the relay reads the order later when the order is already **SHIPPED**, it must not turn the **OrderConfirmed** payload into data from the new state.

If you need to correct content or schema, emit a new event under the new contract; do not silently mutate an already committed event.

## 3. Writing the Outbox in the Same Business Transaction

The most critical requirement is that the `INSERT` into the outbox participates in the exact same transaction as the business change.

Spring example:

~~~java
@Service
public class ConfirmOrderService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public ConfirmOrderService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void confirm(long orderId) {
        Order order = orders.confirm(orderId);

        OrderConfirmed event = new OrderConfirmed(
            UUID.randomUUID(),
            order.id(),
            order.version(),
            order.total()
        );

        outbox.insert(event);
    }
}
~~~

The outbox repository uses the same transaction manager and database connection/transaction as the order repository. If **outbox.insert** fails, the transaction must roll back the order change. If updating the order fails, no standalone outbox event may be left committed.

Do not set **REQUIRES_NEW** on the outbox write if the goal is atomicity with the business transaction. An independent transaction could commit the event while the order rolls back.

Also do not call the broker directly inside this transaction. If the broker is slow, the transaction will hold connections and potentially hold locks for a long time. If publishing succeeds but the database commit fails, a dual-write still occurs.

## 4. What Is the Outbox Relay's Responsibility?

The relay is a process that reads undelivered outbox events, sends them to the broker, awaits confirmation, and updates delivery status.

A high-level processing loop:

~~~text
Outbox table
    |
    v
Claim a batch of events
    |
    v
Commit claim/lease
    |
    v
Publish to broker
    |
    v
Await broker ACK
    |
    v
Mark published
    |
    v
Repeat with next batch
~~~

The relay may run as:

- A background worker inside the application.
- An independent service with multiple instances.
- A periodic polling job.
- A connector reading transaction logs such as CDC.
- An outbox library integrated with a message broker.

Regardless of the implementation, the relay must handle process crashes, lease expiration, broker timeouts, publishing succeeding while the database update fails, and multiple workers competing for a batch.

## 5. Polling Relay: Safely Claiming a Batch

A straightforward approach is polling the outbox table periodically. A relay looks for unpublished events that have reached their eligible send time.

If multiple relays run concurrently, they must not claim the same event at the same time in an uncontrolled way. You can use row locks and **SKIP LOCKED** in PostgreSQL so each worker picks distinct rows.

Example claiming a batch and setting a lease:

~~~sql
BEGIN;

WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE published_at IS NULL
      AND available_at <= CURRENT_TIMESTAMP
      AND (
          locked_until IS NULL
          OR locked_until < CURRENT_TIMESTAMP
      )
    ORDER BY created_at, event_id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events AS o
SET locked_by = :worker_id,
    locked_until = CURRENT_TIMESTAMP + INTERVAL '30 seconds',
    claim_token = :claim_token,
    attempts = attempts + 1
FROM picked
WHERE o.event_id = picked.event_id
RETURNING o.*;

COMMIT;
~~~

This example uses PostgreSQL syntax. **SKIP LOCKED** allows a worker to skip rows currently locked by another worker instead of waiting on them. Other DBMSs have their own locking hints or claim APIs; use the proper syntax and semantics for your DBMS.

After claiming, the relay has the list of events and a lease. It should commit the claim transaction before calling the broker. That way, the database transaction does not hold row locks during network calls.

### Why Is a Lease Needed?

If a worker dies after claiming, the row still holds **locked_by** and **locked_until**. When the lease expires, another worker can reclaim it.

The lease needs to be long enough for normal processing time, yet not so long that events remain stuck for ages after a worker crashes. If publishing can take longer, the worker needs to renew the lease via a conditional update or use smaller batches.

A lease does not strictly guarantee only one worker is currently publishing. A worker can pause for a long time, its lease can expire, another worker reclaims the row, and then the old worker resumes. Both may publish the same event. That is one reason consumers must still deduplicate.

### Using a Claim Token to Prevent Stale Workers from Overwriting Newer State

In addition to **locked_by**, you can generate a unique claim token for each claim. When the worker finishes, only allow it to update if the token still matches:

~~~sql
UPDATE outbox_events
SET published_at = CURRENT_TIMESTAMP,
    locked_by = NULL,
    locked_until = NULL,
    last_error = NULL
WHERE event_id = :event_id
  AND claim_token = :claim_token
  AND published_at IS NULL;
~~~

The claim token acts as a fencing check for updating outbox state. It stops a stale worker from marking completion after ownership has transferred to another worker. It cannot retract messages the stale worker already sent to the broker, so duplicate delivery can still happen.

## 6. Ordering Between Publishing and Marking Published

The relay must choose the order between publishing the message and updating **published_at**. There are two possibilities:

**Mark first, then publish**

~~~text
UPDATE outbox: published = true
        |
        v
Process dies before sending to broker
        |
        v
Event is lost from the queue
~~~

This approach can lose events because the database recorded completion while the broker never received the message.

**Publish first, receive ACK, then mark**

~~~text
Publish to broker
        |
        v
Broker acknowledges message receipt
        |
        v
UPDATE outbox: published_at = now()
~~~

This avoids marking an event as sent before the broker confirms it. However, there is a duplicate window:

~~~text
Broker received message
        |
        v
Process dies before UPDATE published_at
        |
        v
Lease expires, another relay reclaims
        |
        v
Message is published again
~~~

This is at-least-once behavior. The relay prioritizes not losing events; in exchange, it can deliver duplicates. Consumers must implement idempotency.

### What Must an ACK Mean?

An ACK from the broker is only useful if it reflects the durability level required by the application. Depending on the broker, durability configuration, replication, producer confirmation, and message retention policies may vary.

Do not mark the outbox as published merely because the client library accepted data into a local buffer. The relay must await confirmation from the broker according to the chosen configuration.

If the broker returns a timeout, the outcome may be undetermined: the broker may have received the message while the ACK was lost on the return path. The relay should treat this as a potential duplicate situation and retry with the same **event_id**.

## 7. Why Does an Outbox Usually Provide At-Least-Once Delivery?

An outbox relay cannot atomically commit a database change and a broker ACK without a distributed transaction coordinating both resource managers.

In the standard model, two steps:

1. The broker receives the message and acknowledges it.
2. The database marks the outbox event as published.

are not inside the same atomic transaction. The process can stop between these two steps.

Therefore, the relay typically provides at-least-once delivery: a committed event keeps being retried until confirmed or moved to an error-handling state per policy. An event can appear multiple times at the broker.

| Failure | Outbox state | Broker state | Consequence |
|---|---|---|---|
| Process dies before publish | Not published | Not received | Lease expires, another worker sends it |
| Publish fails explicitly | Not published | Not received per ACK | Retry after backoff |
| Broker receives, but ACK is lost | Not published | May have received | Retry may create a duplicate |
| Broker ACKs, process dies before update | Not published | Received | Another worker may send a duplicate |
| ACK and published update succeed | Published | Received per ACK | No further relay resend normally needed |

Do not describe an outbox relay as exactly-once merely because each row has a unique **event_id** or because the broker supports producer idempotence. Event IDs support deduplication; they do not make two systems commit a single operation together.

## 8. Consumers Must Handle Duplicates Idempotently

A consumer receiving the same event multiple times must ensure business effects are applied only once within the scope it controls.

For example, a consumer receives **PaymentRequested** and creates a payment request in its database. It can create an inbox table:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(200) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

A composite primary key on **consumer_name** and **event_id** allows multiple independent consumers to process the same event. Each consumer records the event only once.

### Writing the Inbox and Business Changes in the Same Transaction

PostgreSQL example:

~~~sql
BEGIN;

INSERT INTO processed_messages (consumer_name, event_id)
VALUES ('billing-projection', :event_id)
ON CONFLICT DO NOTHING
RETURNING event_id;
~~~

If the `INSERT` returns a row, this is the first time the consumer is processing the event. Within the same transaction, apply the business changes:

~~~sql
UPDATE billing_projection
SET payment_requested_count = payment_requested_count + 1
WHERE order_id = :order_id;

COMMIT;
~~~

If the `INSERT` returns no rows, the event was already recorded earlier. The consumer skips applying the business changes and finishes duplicate handling.

In production code, checking the `INSERT` result and executing the `UPDATE` must sit inside the same transaction and the same consumer handler. Never commit the inbox first and then update business data in a separate transaction. If the process dies after committing the inbox but before updating the projection, the next delivery will be treated as a duplicate and skipped; the business change will be lost.

Conversely, if you update the projection first and write the inbox in another transaction, the process could die between the two steps and the redelivery would apply the effect a second time.

**The inbox/dedup record and the database effect must commit or roll back together.**

## 9. Handling Two Duplicates Arriving Concurrently

Two workers may receive the same `event_id` simultaneously. The `PRIMARY KEY`/`UNIQUE` constraint on **(consumer_name, event_id)** serves as the final arbiter.

One transaction succeeds in inserting. The other waits on the unique-key conflict resolution, and once the first transaction commits, it cannot create a second inbox record. The second consumer observes that no new row was inserted and skips the business effect.

Do not rely on a pre-check `SELECT` followed by an `INSERT`; two workers could both `SELECT` and see no record yet. Use a `UNIQUE` constraint and an atomic `INSERT` to resolve the race.

## 10. ACK Messages Only After Consumer Effects Have Committed

For brokers supporting manual ACK, the consumer processing order should be:

~~~text
Receive message
     |
     v
BEGIN database transaction
     |
     v
INSERT inbox / dedup record
     |
     v
Apply business changes if new event
     |
     v
COMMIT
     |
     v
ACK message with broker
~~~

If the process dies before commit, the database transaction rolls back and the unacknowledged message is redelivered. The consumer can try again.

If the database commits successfully but the process dies before ACK, the broker can redeliver the message. The inbox recognizes that **event_id** was already processed, so the consumer skips the business effect and then ACKs the duplicate delivery.

If you ACK before the database commits, the broker may delete the message from the queue and then the process dies before commit. In that case the message is never redelivered and the business change is lost.

Therefore, for consumers storing effects in a local database, commit the transaction first and then ACK the broker. Accept the possibility of duplicates and handle them via the inbox.

ACK mechanisms, offset commits, and visibility timeouts vary across brokers. In Kafka, consumers typically commit offsets after the database transaction completes; in queue brokers, an ACK confirms a specific message. Understand the exact semantics of the broker you use.

## 11. Inbox/Deduplication Does Not Cover External Side Effects

Suppose a consumer receives **PaymentRequested**, writes the inbox to its database, and then calls a payment gateway over HTTP. If the provider captures funds successfully but the consumer times out before saving the result, redelivery could invoke payment a second time.

The consumer's database transaction cannot roll back a transaction already executed by the provider. An inbox only protects changes inside the consumer's database transaction.

You can combine:

- An idempotency key sent to the payment provider, often derived from **event_id** or a stable operation ID.
- Persisting request state and provider results in the database.
- Using a consumer-side outbox to record the intent to call the external service in the same transaction as the inbox and internal changes.
- Using reconciliation to verify state if the provider returns an undetermined outcome.

Example consumer flow:

~~~text
Receive PaymentRequested
        |
        v
Consumer transaction:
  write inbox
  create PENDING payment_attempt
  write PaymentCommand to outbox
  COMMIT
        |
        v
Payment relay calls provider with idempotency key
        |
        v
Receive provider result
        |
        v
Consumer transaction:
  update payment status
  write PaymentCompleted/PaymentFailed to outbox
  COMMIT
~~~

The consumer can receive duplicate events without creating multiple `payment_attempt` rows. The payment relay can re-call the provider with the same idempotency key. If the provider properly supports idempotency at that scope, repeated calls can return the same result rather than creating a new transaction.

If the provider does not support idempotency, you need a status query protocol or reconciliation before deciding to resend an operation that could charge funds.

## 12. Ordering: Duplicate Delivery and Out-of-Order Delivery Are Two Different Problems

The outbox can contain multiple events for the same aggregate. For example:

~~~text
OrderCreated   version 1
OrderPaid      version 2
OrderShipped   version 3
~~~

If multiple relays claim rows concurrently, event version 3 might be published before version 2. A broker might also guarantee order only within a single partition, not across an entire topic or system.

If consumers require per-aggregate ordering, design explicitly:

- Use **aggregate_id** as the partition key so events for the same aggregate go to the same partition.
- Include **aggregate_version** or a sequence to detect missing, duplicate, or out-of-order events.
- Restrict relays to publishing the next event for an aggregate only after the prior event has been ACKed.
- Or let consumers buffer/retry early-arriving events when an earlier version is still missing.

### Publishing Only the Earliest Unfinished Event per Aggregate

A polling strategy can claim an event only if no older unpublished event exists for the same aggregate. Illustrative SQL pseudocode:

~~~sql
SELECT e.event_id
FROM outbox_events e
WHERE e.published_at IS NULL
  AND e.available_at <= CURRENT_TIMESTAMP
  AND NOT EXISTS (
      SELECT 1
      FROM outbox_events older
      WHERE older.aggregate_type = e.aggregate_type
        AND older.aggregate_id = e.aggregate_id
        AND older.aggregate_version < e.aggregate_version
        AND older.published_at IS NULL
  )
ORDER BY e.created_at, e.event_id
FOR UPDATE SKIP LOCKED;
~~~

This is a conceptual sketch, not a complete SQL statement for every DBMS. You must handle unversioned events, claims/leases, indexing, and dead-lettered states. If a prior event gets stuck or moves to a DLQ, the system must decide whether to block subsequent events or allow skipping per business policy.

Publish order also does not automatically guarantee completion order on the consumer if consumers run concurrently. If business ordering matters, consumers must check versions before applying changes.

### Consumers Checking Versions

Suppose a projection is currently at version 7 and receives event version 9. Event version 8 may not have been processed yet. The consumer should hold the event or retry according to policy instead of blindly applying version 9.

If it receives version 7 again, that may be a duplicate or stale event; deduplicating by **event_id** and checking **aggregate_version** allows safely skipping it.

Do not use timestamps in place of versions when strict ordering is required. Timestamps can collide or skew across nodes.

## 13. Relay Retries and Handling Failed Events

The relay needs to classify errors to decide whether to retry or move an event to an intervention-required state.

| Error type | Example | Handling approach |
|---|---|---|
| Transient error | Broker unavailable, connection reset, timeout | Retry with exponential backoff and jitter |
| Throttling | Broker or gateway rate limit | Respect wait times if provided, reduce send rate |
| Auth/configuration error | Expired credential, missing topic | Alert and fix configuration; avoid rapid infinite retries |
| Payload/schema error | Invalid payload, incompatible schema | Quarantine event, investigate, and fix per process |
| Permanent contract error | Deleted topic or unsupported event type | Move to error/parking state and alert |

A retry policy might use:

\[
delay_n = \min(delay_{max}, delay_0 \times 2^{n-1})
\]

plus jitter so multiple relays do not retry at the same instant. Limit the number of attempts or total duration, but never silently delete events upon hitting the limit.

### Dead-Letter or Parked Events

When an event cannot be sent after multiple attempts, you can transition it to a **DEAD** state or a separate dead-letter/parking table. Record:

- `event_id` and aggregate ID.
- Original payload.
- Attempt count.
- Last error and timestamp.
- Reason for state transition.
- Manual handler or remediation workflow.
- Replay status.

Dead-lettering does not mean the event is unimportant. If the event represents a committed business change, ignoring it can cause downstream systems to drift out of sync. You need alerts, a remediation workflow, and replay or reconciliation.

### Poison Events

A poison event is a message that consistently fails in the relay or consumer—for example, due to a corrupted payload, unsupported schema, or processing bug. Repeated retries will not fix it and can block an entire partition if ordering is strict.

Bound retries, isolate failing events, and explicitly decide whether subsequent events may proceed. If aggregate ordering matters, skipping an event requires a business decision or a corrective event; never arbitrarily skip it just to boost throughput.

## 14. How Does a CDC Relay Differ from a Polling Relay?

Instead of continuously querying the outbox table, you can use Change Data Capture (CDC) to read the database transaction log. A connector tracks committed `INSERT`s into the outbox and turns them into messages.

For instance, a CDC connector can read:

- PostgreSQL logical decoding/WAL.
- MySQL binlog.
- SQL Server transaction log via an appropriate CDC/change-capture mechanism.
- Oracle redo log via a corresponding CDC tool.

High-level flow:

~~~text
Business transaction
       |
       v
INSERT outbox + commit
       |
       v
Database transaction log
       |
       v
CDC connector reads committed changes
       |
       v
Broker topic
       |
       v
Consumer
~~~

Advantages:

- No continuous polling of the outbox table.
- Can reduce table scan queries and per-row published status updates.
- Can leverage log ordering within the scope provided by the DBMS/connector.
- Fits high-volume event streams and teams already operating CDC.

Limitations:

- Must operate connectors, checkpoints/offsets, and schema history.
- Transaction log retention must be long enough if a connector goes down.
- A connector can publish a message and die before checkpointing its offset; on restart it may publish duplicates.
- Outbox deletion/cleanup must coordinate with checkpoints and retention.
- CDC does not eliminate the need for consumer idempotency.
- Global or per-aggregate ordering must be understood in terms of connector, partitioning, and broker behavior.

### Checkpoints and the Duplicate Window

CDC also has two independent operations: publishing the message and saving the checkpoint of how far it has read. If it checkpoints before the broker receives the message, events can be lost. If the broker receives it before the checkpoint is saved, the connector can re-read and publish duplicates.

Therefore, a CDC outbox still generally provides at-least-once delivery unless there is a transactional mechanism spanning both the broker and the log source. Consumers need deduplication just as with a polling relay.

## 15. Polling or CDC?

| Criterion | Polling relay | CDC relay |
|---|---|---|
| Initial complexity | Usually simpler | Requires connector and log configuration |
| Event detection method | Query outbox table | Read transaction log |
| Load on database | Polling queries and status updates | Log reading; depends on connector |
| Latency | Depends on polling interval and batching | Can be near real-time |
| Concurrent claiming | Requires locks/leases or claim partitioning | Coordinated by connector/partitions/offsets |
| Duplicates | Present in publish-ack-mark window | Present in publish-checkpoint window |
| Cleanup | Can delete rows after retention | Must coordinate with log checkpoints and retention |
| Operations | Monitor queries, leases, backlog | Monitor connectors, offset lag, log retention |
| Best fit | Moderate traffic, fewer moving parts | High traffic or existing CDC platform |

There is no single right choice for every system. Polling is usually easier to start with and reason about. CDC pays off when you need a continuous change stream and already have the capability to operate transaction-log connectors. Both still require stable event IDs, consumer idempotency, and backlog monitoring.

## 16. Does Broker Producer Idempotence Replace Consumer Deduplication?

Some brokers offer producer idempotence or transactions to reduce duplicates caused by producer-side retries. For example, Kafka producer idempotence can eliminate certain duplicate records resulting from retries within the scope of a producer session/identity and matching configuration.

However, distinguish carefully:

- Producer idempotence does not automatically deduplicate two independent relay runs reading the same outbox event.
- Producer restarts or identity changes can affect the guarantee boundary.
- Broker transactions can atomically write multiple messages or coordinate offsets in certain Kafka flows, but they do not automatically encompass an external database transaction.
- A consumer can still receive a message again after processing completes if the offset was not committed.
- Effects written to external databases or HTTP calls still require idempotency.

Therefore, producer idempotence is a useful protective layer, not a replacement for consumer-side inbox/deduplication. Describe the broker's guarantee scope accurately instead of calling the entire system exactly-once.

## 17. Event Schemas, Versioning, and Compatibility

The outbox is where payloads wait to be delivered after commit. A relay might run much later than the transaction that created the event, so payloads need a stable contract.

Consider including:

- **event_type** clearly identifying the event kind.
- **schema_version** indicating payload structure.
- **event_id** stable across all redeliveries.
- **aggregate_id** and **aggregate_version** for ordering.
- Business occurrence timestamp separate from relay publish timestamp.
- Correlation/causation fields to trace execution chains.
- Compatibility policies when adding, removing, or renaming fields.

Consumers should ignore extra fields that do not affect the contract or handle schema versions explicitly. Do not reuse the same event type for a payload with an entirely different meaning.

If you need to correct an already published event, emit a corrective event or a new command linked to the earlier event. Do not edit an already sent record and expect older consumers to automatically notice the changed content.

## 18. Outbox Retention and Cleanup

The outbox can grow unboundedly if the relay only marks events published without a retention policy.

You can retain sent events for a period to support auditing, investigation, and replay. Afterward, a cleanup job deletes or archives old records.

Before cleaning up, verify:

- Has the broker confirmed the event at the required durability level?
- Do consumers need replay capability from the outbox?
- Has the CDC connector checkpointed past the record?
- Are there audit or reconciliation requirements?
- Are there slow consumers that still need older events?
- How long are deduplication records retained on the consumer side?
- Can you restore from backups without re-emitting already processed events?

Inbox retention also matters. If deduplication records are deleted while the broker can still replay old events, those events could be reapplied. Inbox retention should be at least as long as the window during which the system permits replay or redelivery, plus a business safety margin.

If indefinite replay is required, store more durable idempotency markers or design consumer operations to be safely re-applicable.

## 19. Observability: Tracking from Outbox to Consumer

An event may pass through multiple components. Measuring only the count of rows with **published_at IS NULL** is not enough to know where it is stuck.

### Relay Metrics

Track:

- Count of unpublished events.
- Age of the oldest unpublished event.
- Outbox backlog by tenant or event type.
- Events claimed per batch.
- Successful/failed publish counts.
- Expired leases and reclaims.
- Events moved to dead-letter.
- Time from **created_at** to broker ACK.
- Estimated duplicate rate if appropriate telemetry is available.

### Broker/Consumer Metrics

Track:

- Producer send latency and ACK failures.
- Consumer lag or queue depth.
- Message redelivery counts.
- Deduplicated event counts.
- Consumer retry counts.
- Event processing duration.
- Poison event counts and DLQ depth.
- Error rates by event type/schema version.

### Correlation

Attach **event_id**, **aggregate_id**, **correlation_id**, and **causation_id** to logs/traces. When investigating an order, you can trace:

~~~text
Order transaction
   -> outbox event_id
   -> relay attempt
   -> broker message
   -> consumer inbox record
   -> downstream transaction
~~~

Do not log full sensitive payloads just for debugging. Use IDs and metadata sufficient for tracing, and access sensitive data in a controlled manner when needed.

## 20. Testing Critical Failure Windows

An outbox test suite must simulate process stops at various points, not just check the happy path.

| Simulated stop point | Expected verified outcome |
|---|---|
| Before business transaction commit | No business change and no committed outbox event |
| After commit, before relay claim | Event remains in outbox and a subsequent worker can claim it |
| After claim, before publish | Lease expires and another worker reclaims it |
| Broker receives message, ACK lost | Relay can resend with same `event_id`; consumer dedups |
| Broker ACKs, process dies before **published_at** | Event may be sent twice; no lost business effect |
| **published_at** committed | Relay normally does not resend the event |
| Consumer dies before transaction commit | Inbox and business effect roll back; broker redelivers |
| Consumer commits, dies before ACK | Broker redelivers; inbox detects duplicate and skips effect |
| Two consumer workers receive same event | `UNIQUE` inbox allows only one transaction to apply the effect |
| Poison event | Retried up to limit, quarantined, and alerted |
| Out-of-order event arrives | Version/order policy detects gap or stale event |
| CDC connector stops for a long time | Offset/log retention suffices to resume; duplicates possible, no lost events |

Use fault injection or a test harness capable of pausing/stopping processes after publish/commit/ack steps. Do not rely on fixed **sleep** calls to induce races; use barriers or test hooks to control timing.

### Testing Concurrent Duplicates

Create two consumer connections receiving the same `event_id` and both attempting to `INSERT` into the inbox. Verify:

- Only one transaction succeeds in creating the inbox record.
- Only the winning transaction executes the business effect.
- The other transaction detects that this is a duplicate.
- If the winning transaction rolls back, the other transaction can proceed according to the `UNIQUE` conflict outcome.
- There is no case where the inbox commits without the business effect committing alongside it.

## 21. Replaying and Fixing Failed Events

When an event lands in a DLQ or parked state, you need a clear operational runbook:

1. Identify `event_id`, aggregate, event type, and schema version.
2. Find the initial error and retry count.
3. Determine whether the error lies in the payload, configuration, broker, or consumer.
4. Fix the root cause before replaying.
5. Replay with the same `event_id` if it still represents the same original event.
6. Ensure consumer deduplication records and current state allow safe replay.
7. Monitor downstream results and reconcile data.

If the consumer already applied the event but the ACK was lost, the inbox will recognize the old `event_id` and skip it. If an operator generates a new `event_id` for the same payload to "retry," the consumer might apply the effect a second time.

If you need to fix already processed data, issue a new command or compensating event with a new identifier and clear causation linkage. Never delete an inbox record to force the same event to run again unless proven safe under a controlled procedure.

## 22. Common Design Mistakes

### Marking Published Before Broker ACK

The process can die before sending. The outbox loses track of the pending event, and downstream never receives it.

### Publishing Without Deduplication

The relay can send duplicates after a successful ACK when the database has not yet been updated. Consumers might credit balances, create orders, or send notifications twice.

### Generating a New `event_id` on Every Retry

Consumers cannot recognize deliveries as belonging to the same event. The ID must be generated when writing to the outbox and preserved unchanged.

### Committing the Inbox Separately Before the Business Effect

The process can die after the inbox commits but before the business change. Redeliveries get skipped even though the effect was never applied. Both operations must be in the same transaction.

### ACKing the Broker Before Database Commit

The broker may remove the message before the consumer persists the effect. If the process dies, downstream data is lost.

### Keeping a Transaction Open While Publishing

Long network calls cause transactions to hold connections/locks and increase contention. Claim batches in a short transaction, commit, and publish outside the transaction.

### Lease Expires While the Old Worker Is Still Running

Two workers may publish the same event. Leases and fencing tokens protect claim state; consumer idempotency is still needed to protect business effects.

### Deleting Outbox or Inbox Too Early

Events may lose their replay source, or old duplicates may get reapplied after dedup records are purged. Retention must align with redelivery, replay, and audit capabilities.

### Calling External Systems Without Idempotency

An inbox cannot roll back a payment or email already processed by a provider. Use provider idempotency keys, a follow-up outbox, and reconciliation.

## 23. Checklist for Designing an Outbox Relay and Consumer

1. **Write events with business changes**: `INSERT` outbox in the same database transaction.
2. **Generate stable `event_id`**: keep the same ID and payload across all retries.
3. **Choose a relay**: polling with claim/lease or CDC based on operational capability.
4. **Short claims**: fetch batch, set lease/fencing token, and commit before network calls.
5. **Publish and await ACK**: mark published only after appropriate broker confirmation.
6. **Accept at-least-once**: design for events potentially arriving multiple times.
7. **Deduplicate at consumer**: `UNIQUE` inbox key and business effect in the same transaction.
8. **ACK after commit**: if the process dies before ACK, redelivery must be safe.
9. **Protect external side effects**: idempotency keys, consumer outbox, or sagas.
10. **Manage ordering**: partition keys, aggregate versions, and gap-handling policies.
11. **Bounded retries**: backoff/jitter, DLQ or parking, poison event alerts.
12. **Retention and replay**: keep outbox/inbox long enough, with a replay process that avoids duplicate effects.
13. **End-to-end observability**: event age, backlog, publish ACKs, duplicates, consumer lag, and DLQ.
14. **Test fault windows**: stop processes at commit/publish/ACK points to prove zero lost events and no repeated effects from duplicates.

An outbox ensures business changes and event emission intent commit together in the database. The relay transfers that intent to the broker via a recoverable mechanism, though the window between broker ACK and outbox status update makes duplicate delivery normal. Consumers must record `event_id` and apply database effects in the same transaction before ACKing the broker. Combined with idempotency for external side effects, per-aggregate ordering, bounded retries, and end-to-end observability, the system can handle duplicates safely without losing committed events.
