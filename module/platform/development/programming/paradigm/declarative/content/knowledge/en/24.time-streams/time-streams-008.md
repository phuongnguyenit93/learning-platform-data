# Stream Specifications Do Not Automatically Guarantee Durability or Exactly-Once Delivery

A declarative pipeline describes which transformations data passes through and what results are desired. For instance, an order stream may filter paid events, group by customer, compute sums over time windows, and write results to a data store. This specification concerns **data-processing semantics**. It does not by itself state whether data is durably stored across crashes or how many times an event may be delivered and processed.

A stream can produce accurate results during normal operation yet lose data when a process terminates abruptly. It can also reprocess an event after a consumer restarts, causing the same addition to be applied twice. Even when a broker guarantees transactional reads and writes within the broker's boundary, updating a database or calling an external payment service can still repeat without proper coordination mechanisms.

Therefore, when designing stream-based systems, separate at least five questions:

1. **Durability:** does written data survive crashes or node loss?
2. **Delivery:** can a record be dropped, redelivered, or appear multiple times?
3. **Processing:** can the runtime re-execute transformations on the same record?
4. **State consistency:** are processing results and read positions (offsets/checkpoints) stored consistently?
5. **External effects:** can emails, payments, API calls, or mutations in external systems be duplicated or lost?

A declarative specification usually focuses on sources, transformations, and sinks. Guarantees regarding durability, retries, checkpoints, transactions, and idempotency come from the broker, runtime, storage, protocols, and how those components are integrated.

## 1. What Does a Stream Specification Describe?

A stream specification typically describes:

- Data sources and event schemas.
- Filtering, transformation, join, aggregation, or windowing operations.
- Event-time or processing-time rules.
- State maintained across events.
- Sinks or output formats to produce.
- Certain operational attributes such as parallelism, partitioning, or retention.

Conceptual pipeline example:

~~~text
Order events
    |
    v
Filter status = PAID
    |
    v
Extract customerId and amount
    |
    v
Aggregate by customer in a time window
    |
    v
Write customer totals
~~~

The specification can be expressed in streaming SQL, Java Streams, a pipeline DSL, or a stream processor configuration.

What this specification does not specify:

- Whether the source persists events to disk or only keeps them in memory.
- Whether the producer receives acknowledgement only after data is replicated.
- Whether the consumer commits offsets before or after writing results.
- Whether aggregate state is checkpointed alongside source positions.
- Whether retries can deliver the same event to the consumer multiple times.
- Whether the sink has transactions or idempotency keys.
- Whether sending notifications is coordinated with writing results.

If these properties are not specified at the implementation layer, they cannot be inferred merely from writing the pipeline in a declarative style.

### 1.1. Declarative transformations do not imply durable execution

Java Stream example:

~~~java
List<LedgerEntry> entries = events.stream()
    .filter(event -> event.type().equals("PAYMENT"))
    .map(this::toLedgerEntry)
    .toList();
~~~

The expression describes a pipeline over a data source the program already holds. It does not create durable logs, checkpoints, retries, or transactions.

A distributed stream runtime can execute the same transformation over a durable source and checkpoint state. That is a capability of the runtime, configuration, and sink—not an automatic consequence of `filter` or `map` syntax.

### 1.2. Distinguish plans from guarantees

An execution plan describes how the engine will perform the work. A guarantee describes what the system commits to under defined failure scenarios.

| Description | Category |
|---|---|
| Filter before aggregate | Logical transformation |
| 12 source partitions | Topology/parallelism |
| Re-read from committed offset | Recovery policy |
| Replicate log to multiple nodes | Durability mechanism |
| Commit output and offset in one transaction | Atomicity mechanism |
| Use event ID to skip already-processed records | Deduplication strategy |

A pipeline with an optimal physical plan can still lose data if commit/ack timing is wrong. Conversely, a pipeline with strong delivery guarantees can still be slow or resource-intensive.

## 2. Durability: Does Data Survive Crashes?

Durability is the property indicating that acknowledged writes survive failures covered by the threat model.

For streams, durability can involve:

- Event logs or message brokers.
- Database sinks.
- Stream processor state stores.
- Checkpoints and snapshots.
- Outbox tables.
- Replicated storage.
- Backup and retention policies.

### 2.1. In-memory streams

An in-memory collection or stream exists only for the lifetime of the associated process or object. If the process crashes before results reach durable storage, data can be lost.

Example:

~~~java
List<Event> pending = new ArrayList<>();
pending.add(event);

process(pending);
~~~

A `pending` list is not a durable queue. `process` succeeding does not prove data is preserved if the machine powers off.

### 2.2. Durable logs

A broker or log-based system can append events to a log and retain them for a retention period. Consumers read by offset.

A durable log typically relies on one or more mechanisms:

- Writing to persistent storage.
- Replication to other nodes.
- Policy-based write acknowledgements.
- Recovery metadata.
- Checksums or corruption detection.
- Configured retention and compaction.

Actual durability depends on configuration and failure modes to tolerate. High replication factor where the producer waits only for leader ack has different semantics from waiting for multiple replicas to acknowledge. A write to page cache also differs from a write flushed to storage devices, depending on the broker and storage layer.

### 2.3. Producer acknowledgements

Producers typically send records and wait for an acknowledgement. You must know what the acknowledgement means:

- Did the broker leader receive the record?
- Was the record appended to the log?
- Was it replicated to enough replicas?
- Was it durably flushed?
- Can the record be lost on failover under a specific configuration?

Do not interpret an API call returning as "safely stored" unless the broker documentation commits to that guarantee.

For example, in a distributed broker, a policy may require acknowledgements from all in-sync replicas. If available replicas drop below a threshold, the broker may reject writes instead of acknowledging with lower durability. That is an availability-vs-durability trade-off per policy.

### 2.4. Retention is not infinite durability

Logs may be durable for a time period or until reaching a storage cap. When retention deletes old records, lagging consumers may lose the ability to replay.

Specify:

- Time-based vs. size-based retention.
- How consumers slower than retention are handled.
- Whether key-based compaction is enabled.
- Whether backups/snapshots exist for long-term retention.
- Recovery policies after accidental deletion.

A stream broker usually does not replace long-term historical storage unless retention is specifically designed for it.

## 3. Delivery Semantics: How Many Times Can an Event Be Delivered?

Delivery semantics describe how a system delivers records from producer/source to consumer under failures and retries. Three common terms are at-most-once, at-least-once, and exactly-once.

Be careful with the word "once": a system may deliver a message multiple times yet ensure the final effect is applied only once via idempotency or transactions. Hence, clarify whether you are describing delivery, processing, or effect.

### 3.1. At-most-once

At-most-once means a record is delivered/processed no more than once under the published semantics. The system avoids retries or records read positions before finishing processing.

Advantages:

- No need to handle duplicates from retries within the guaranteed scope.
- Can lower latency and coordination state.
- Suits data where loss is acceptable.

Disadvantages:

- If the consumer crashes after committing the offset but before processing, the event can be skipped.
- If the sink is temporarily unavailable, data may never be applied.

Example failure window:

~~~text
1. Consumer reads event E.
2. Commits E's offset.
3. Process crashes before writing result.
4. On restart, consumer starts after E.
5. E is never reprocessed.
~~~

At-most-once does not mean duplicates can never arise from any source. It only describes delivery behavior within a specific protocol and configuration.

### 3.2. At-least-once

At-least-once means the system keeps retrying or redelivering until an acknowledgement is received per contract. Records are not lost under failures covered by the guarantee, yet may appear multiple times.

Example:

~~~text
1. Consumer reads event E.
2. Writes result to database.
3. Process crashes before committing offset/ack.
4. Consumer restarts and re-reads E.
5. Writes result a second time.
~~~

Advantages:

- Reduces lost messages caused by crashes between processing and ack.
- Fits systems prioritizing not missing events.
- Relatively simple to implement with retries and acknowledgements.

Disadvantages:

- Consumers must tolerate duplicates.
- Sinks need idempotency or deduplication.
- Retries can alter observed ordering.
- Poison messages can retry continuously without a handling policy.

At-least-once is often the practical choice when eventual processing must be guaranteed and idempotent consumers can be designed.

### 3.3. Exactly-once

Exactly-once is easily misunderstood unless boundaries are explicitly stated.

Different guarantees can exist:

- A message is committed exactly once in a log.
- An input record contributes exactly once to a stream processor's state.
- Output records and source offsets are committed atomically within the same broker transaction.
- A database change is applied once per event ID.
- An external action like charging a card or sending an email happens once.

These are not equivalent. A broker may support transactional processing inside the broker, yet cannot inherently control external databases or APIs.

The right question is not simply "does the system have exactly-once?", but:

**Exactly-once for which operations, within which transaction boundary, and under which failure scenarios?**

### 3.4. Comparing the three semantics

| Semantics | Duplicates | Potential loss due to failure window | Consumer burden |
|---|---|---|---|
| At-most-once | No retries within protocol scope | Yes | Lower |
| At-least-once | Possible | Limited under guaranteed conditions | Must be idempotent/deduplicate |
| Exactly-once scoped | Depends on transaction scope | No loss/duplication within protected boundary | Needs transactions, checkpoints, or dedup |

No semantics automatically covers the entire system end-to-end if boundaries are uncoordinated.

## 4. Failure Windows: Where Do Duplicates and Losses Occur?

To understand delivery semantics, examine the moments when a process can crash.

### 4.1. Committing offset before writing sink

~~~text
Read E
  |
Commit offset
  |
Crash
  |
Write sink never happens
~~~

If the offset was durably committed, the consumer will not re-read `E` from that position. The result can be lost.

### 4.2. Writing sink before committing offset

~~~text
Read E
  |
Write sink
  |
Crash
  |
Offset not committed
  |
Read E again
  |
Write sink again
~~~

The result can be written twice. This is the classic at-least-once failure window.

### 4.3. Independent offset and sink commits do not create atomicity

If offsets live in the broker while results live in another database, two separate commits may not both succeed.

Possible outcomes:

- Offset commit succeeds, DB commit fails.
- DB commit succeeds, offset commit fails.
- Client times out and does not know whether the server committed the transaction.
- Network partition makes observed state differ from actual state.

Avoiding this gap requires a shared transaction, coordination protocol, or sink idempotency.

### 4.4. Timeouts do not prove operations failed

When calling an external API, the client may time out after the server executed the action but before the response returns. Retrying with a new request can repeat the action.

This is why idempotency keys matter. The client must send the same logical operation ID on retry so the server can recognize duplicate requests if the API supports that contract.

## 5. Consumer Offsets and Acknowledgements

An offset is the position in a log or stream that a consumer has read/processed. Exact offset semantics depend on the system.

Some systems acknowledge individual messages; some use committed offsets representing the next position to read; some runtimes checkpoint multiple partitions and operator states together.

### 5.1. Auto-commit

Auto-commit may commit read positions periodically or via client heuristics. If commits occur before the sink finishes, crashes can cause data loss. If committed after processing, crashes in between can cause duplicates.

Do not enable auto-commit and assume it equates to exactly-once. Understand the client/broker's commit cadence and semantics.

### 5.2. Manual acknowledgement

Manual ack lets the consumer decide when to acknowledge a message. An at-least-once strategy typically acks after the sink confirms success.

However, if a consumer processes multiple messages concurrently, acking in completion order may be incompatible with sequential offsets or cumulative acknowledgements. You must track contiguous completed offsets or use runtime-provided ack mechanisms.

### 5.3. Offsets are part of processing state

In stateful streams, storing offsets without corresponding aggregate state can corrupt recovery. Conversely, storing new state with old offsets can cause events to be reapplied.

State and source positions must represent the same consistent cut.

## 6. Checkpoints: Recovering Both Read Positions and Computation State

A stream processor has stateful operators like window aggregates, joins, or keyed state. On restart, it must restore both state and source positions to resume accurately.

Checkpoints typically record:

- Offsets/positions of each source partition.
- Operator state.
- Timers or window metadata.
- Certain topology metadata.
- Versions/schemas needed for restore.

### 6.1. Consistent checkpoints

A valid checkpoint must represent a consistent snapshot between input positions and operator state.

For example, if aggregate state already includes event `E` while the checkpointed source offset precedes `E`, recovery can replay `E` and add it again. If the offset passed `E` while state lacks `E`, the event can be missed.

Checkpoint barriers or equivalent snapshot mechanisms let the runtime determine a consistent cut across operators and channels.

### 6.2. Checkpoints and savepoints

Terminology varies by framework. Typically checkpoints serve automatic recovery and may be runtime-managed per retention; savepoints or snapshots can be triggered manually for upgrades, migrations, or rollbacks.

Do not assume every framework shares the same semantics, format, or compatibility rules.

### 6.3. Checkpoints must be durably stored

If checkpoints live only on a failed worker's local disk, recovery capability may be lost with it. Configure durable checkpoint storage, retention, and access permissions.

Additionally, state backends may combine local state with changelogs or remote object storage. Understand the actual backend's recovery policy.

### 6.4. Checkpoints do not make external side effects exactly-once

The runtime can recover internal state and source positions consistently, yet if an operator calls an external API during processing, that API may have already received the request prior to the crash. On replay, the request can be sent again.

External effects require idempotency or a separate transaction protocol.

## 7. Exactly-Once Within Broker Transaction Scopes

Some brokers support producer transactions and mechanisms tying offset reads/commits with output writes inside a single transaction.

Conceptual model:

~~~text
Begin broker transaction
    |
Read input records
    |
Transform records
    |
Write output records
    |
Include consumed offsets
    |
Commit transaction
~~~

If the transaction aborts, outputs and offsets inside the transaction scope are not considered committed. On retry, inputs may be re-read, yet outputs from the aborted transaction do not appear as committed results.

This can achieve exactly-once processing between input and output topics in brokers supporting those semantics.

### 7.1. Guarantee scope must be explicitly stated

Broker transactions do not inherently cover:

- Writing to an independent database.
- Sending emails.
- Calling a payment gateway.
- Writing files on another filesystem.
- Calling HTTP services.
- Updating non-transactional caches.

If a transaction commits an output topic while also calling an external API, the API call still has its own failure window.

### 7.2. Transactional producers do not equal system-wide exactly-once

Producer idempotence can prevent duplicates caused by retries on certain paths to the broker. Transactions can atomically commit multiple output records and offsets inside the broker.

However, downstream consumers reading outputs still need appropriate isolation settings, and external sinks still need dedicated strategies. Read the specific broker's guarantees rather than generalizing from feature names.

## 8. Atomic State Updates and Offsets in the Same Database

If a consumer writes results and stores processed offsets in the same transactional database, an atomic boundary can be formed.

Example:

~~~sql
BEGIN;

INSERT INTO processed_events(event_id)
VALUES (:event_id);

UPDATE account_balance
SET balance = balance + :amount
WHERE account_id = :account_id;

UPDATE consumer_offsets
SET next_offset = :next_offset
WHERE consumer_name = :consumer_name
  AND partition_id = :partition_id;

COMMIT;
~~~

This is an illustrative skeleton. Ensure `event_id` has a unique constraint and duplicates are handled in the appropriate branch—for instance, skipping the business state mutation on an insert conflict.

### 8.1. Why does sharing a transaction matter?

If the transaction commits, both the business update and offset commit. If it rolls back, neither commits. When the consumer re-reads the event, the database can tell whether the event was already processed.

### 8.2. Concurrency control is required

Multiple consumers must not arbitrarily update the same partition offset. Ownership/leases or optimistic concurrency via versions are needed. If an old consumer keeps running after its partition was reassigned to a new consumer, fencing tokens or equivalent mechanisms can block stale writers.

### 8.3. Broker offsets are not always stored in the sink database

If offsets are committed in a separate broker, the DB transaction above is not automatically atomic with the broker offset. Use an inbox/dedup table to tolerate redelivery, or a framework with an appropriate transaction coordinator.

## 9. Idempotency: Reprocessing Without Duplicating Effects

An idempotent operation is one where repeating the same logical request does not change the final result beyond the first execution.

For example, assigning a status:

~~~sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = :order_id;
~~~

This can be state-idempotent if repeating it still yields `PAID`. However, triggers, audit rows, or notifications might still fire multiple times. Consider all observable effects.

Conversely, addition:

~~~sql
UPDATE account_balance
SET balance = balance + :amount
WHERE account_id = :account_id;
~~~

is not idempotent if the same event is applied twice.

### 9.1. Idempotency keys

Every logical event or command should have a stable ID:

~~~text
event_id = "payment-evt-8f21"
~~~

The consumer can store this ID in a processed-events table:

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

Inside a transaction:

1. Attempt to insert `event_id`.
2. If it already exists, treat it as a duplicate and skip the business mutation.
3. If newly inserted, apply the business mutation.
4. Commit both together.

Unique constraints protect against two consumers concurrently processing the same event.

### 9.2. Deduplication window and retention

If processed event IDs are deleted after 24 hours while the broker can replay 7 days of data, old events can be reapplied after dedup records vanish.

Dedup store retention must align with:

- Broker retention.
- Replay/backfill policies.
- Maximum retry duration.
- Disaster recovery windows.
- Idempotency guarantees of business operations.

No single deduplication duration fits all systems.

### 9.3. Idempotency keys must represent logical operations

If a retry generates a new UUID per attempt, the server cannot recognize it as the same request. Keys must be generated before the first attempt and kept identical across all retries of that logical action.

Do not rely solely on a payload hash if two valid transactions can share identical payloads. A business operation ID or event ID with clear uniqueness is required.

### 9.4. Idempotency does not mean payload-based deduplication

Two events with identical content can still be two distinct valid transactions. Deduplication must rely on contract identity, not merely payload equality.

## 10. The Inbox Pattern for Consumers

The inbox pattern stores received/processed events alongside business updates in the consumer database.

Model:

~~~text
Broker message
      |
      v
Consumer transaction
      |
      +--> Insert inbox(event_id)
      |
      +--> Apply business state change
      |
      +--> Commit database transaction
      |
      v
Acknowledge / commit broker offset
~~~

If the process crashes after database commit yet before broker ack, the event is redelivered. The consumer sees `event_id` already present in the inbox and skips reapplying the business change; afterward, it can ack.

### 10.1. Inbox requires a unique key

`event_id` should have a unique constraint. Otherwise, two concurrent consumers could insert two rows and both apply the effect.

### 10.2. Inbox record and business update must be atomic

If inbox insertion commits separately and the business update fails, subsequent retries see the event already exists and skip it, losing the business effect.

If the business update commits first and inbox insertion fails, retries can reapply the business effect.

Therefore, inbox insertion and business state mutation must reside in the same database transaction.

### 10.3. Acknowledge the broker after DB commit

Acking before the DB transaction risks losing events on crash. Acking after DB commit permits duplicates, yet the inbox protects the business effect.

This is a practical way to achieve effectively-once effects at a database boundary, provided transactions and unique constraints operate properly.

## 11. The Outbox Pattern for Producers

A service often needs to update a database and publish an event. Doing both as two independent actions:

~~~text
Commit database
Publish message
~~~

can fail in several ways:

- DB commit succeeds, publish fails: state changed yet no event was emitted.
- Publish succeeds, DB rolls back: event describes a change that never occurred.
- Publish succeeds yet client times out: retries can emit duplicates.

This is the dual-write problem.

### 11.1. Outbox stores events alongside business state

Within the same database transaction:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = :order_id;

INSERT INTO outbox_events(
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :event_id, :order_id, 'OrderPaid', :payload, CURRENT_TIMESTAMP
);

COMMIT;
~~~

If the transaction commits, business state and the outbox event both exist. If it rolls back, neither exists.

The application must verify that the `UPDATE` transitioned the target order into the expected state before inserting the outbox row; if no row was updated or versions mismatched, the transaction should follow the appropriate business branch rather than emitting an event without an underlying state change.

### 11.2. Relay publishing from the outbox

A relay or CDC process reads the outbox and publishes to the broker. After publishing, it marks or records the published position.

If the relay publishes successfully yet crashes before marking the row sent, the event can be published again. Thus, outbox solves the dual-write problem between DB state and event creation, yet the relay itself can still produce duplicate deliveries.

Consumers should still use `event_id` and inbox/idempotency.

### 11.3. Outbox must manage ordering

If multiple events for the same aggregate require strict ordering, the outbox can store aggregate versions or sequence numbers. Relays must preserve appropriate ordering when publishing, and brokers must route the same key to the corresponding partition.

If multiple relays run in parallel, partitioning/leases or ordering mechanisms are needed to prevent later versions from being published before earlier ones.

### 11.4. Cleaning up the outbox safely

Do not delete rows immediately upon sending a publish request without confirmation per contract. Maintain retention, retry, dead-letter, or archive policies. With CDC, the captured log position is also part of recovery.

## 12. End-to-End Exactly-Once Is a Multi-Boundary Problem

A real flow can pass through:

~~~text
Producer application
      |
      v
Database transaction
      |
      v
Outbox relay
      |
      v
Message broker
      |
      v
Stream processor
      |
      v
Consumer database
      |
      v
External payment / email API
~~~

Each arrow has its own failure mode. A transaction only protects operations inside the same transaction boundary.

To claim end-to-end exactly-once, you must prove every boundary:

- Business state and outbox event are written atomically.
- Relay retries do not drop events; duplicates can be identified.
- Broker persists and delivers events under its durability/retention contract.
- Stream processor checkpoints state and input positions consistently.
- Consumer DB mutation and inbox/dedup records are atomic.
- External APIs have idempotency keys or protocols to handle unknown outcomes.
- Event ID retention covers all supported replays.

In many systems, a more accurate phrasing is **at-least-once delivery combined with idempotent effects**, producing effectively-once behavior at a defined business boundary.

## 13. Exactly-Once and External APIs

Calling external APIs is where internal guarantees often fall short.

For example, a consumer processing `PaymentRequested`:

1. Calls the payment gateway.
2. Gateway charges the card successfully.
3. Network times out before the response returns.
4. Consumer does not know whether the charge succeeded.
5. Consumer retries.

If the gateway lacks idempotency keys or operation status lookup, double-charging or uncertain state can occur.

### 13.1. Idempotency keys at API providers

Use a stable key for a logical payment:

~~~http
POST /charges
Idempotency-Key: payment-command-1024
~~~

If the provider guarantees the same key returns the same logical result without charging a second time, retries can be safe while the provider retains the key.

Carefully check:

- Key scope.
- Retention period.
- Payload mismatch behavior.
- Concurrent request behavior.
- Behavior when the initial request times out.
- How to query status.

### 13.2. Reconciliation when outcomes are unknown

If the provider does not give exactly-once idempotency, use reconciliation:

- Store an internal operation ID.
- Query the provider by reference.
- Reconcile state.
- Retry only when confirmed unexecuted.
- Route ambiguous cases to manual review if needed.

Do not treat timeouts as guaranteed failures.

### 13.3. Email and notifications

Email usually cannot share a transaction with a database. Sending an email and crashing before marking it sent can resend it. Marking it sent before sending can lose the email.

Use a notification outbox and provider idempotency if supported. When providers lack support, tolerate or minimize duplicates and design content/UX to handle resends.

## 14. Ordering Is a Separate Guarantee

Exactly-once does not automatically guarantee ordering. A system may avoid duplicating events yet still process event version 2 before version 1.

### 14.1. Ordering within a partition

Many log-based brokers guarantee ordering within a partition, not total order across all partitions.

If per-account or per-order ordering is required, partition by aggregate key so events for the same aggregate land in the same partition, and ensure consumers process them according to that partition's semantics.

Append/read order in a partition can still be broken at the application layer if the consumer dispatches multiple records asynchronously and lets them finish out of order. When business order matters, serialize processing per partition/key or enforce version checks at the sink; partitioning alone is not enough.

### 14.2. Parallelism and ordering

Increasing partitions or parallel processing boosts throughput at the expense of global order. Decide at what scope ordering must hold:

- Entire stream.
- Single partition.
- Single customer/account/order.
- Single event type.
- Single aggregate version.

### 14.3. Retries and dead-letters can invert order

If event `E1` fails and moves to a retry queue while `E2` proceeds, `E2` may be processed before `E1`.

If ordering is a business invariant, keep the partition blocked, use sequence numbers/version checks, or design state transitions to reject out-of-order events.

### 14.4. Versions and stale events

Each aggregate can carry a monotonically increasing version:

~~~text
Order O-1:
  version 7 -> OrderPaid
  version 8 -> OrderShipped
~~~

Consumers apply events only if the version matches current state. Late events can be detected as stale or gaps. Define a gap policy: retry, buffer, fetch snapshot, or route to reconciliation.

## 15. Replay, Backfill, and Retention

One benefit of a durable event log is replaying it to recover state or build new materialized views. However, replay exposes duplicate and side-effect hazards.

### 15.1. Replaying to rebuild state

If a consumer builds a read model from an event log, you can reset offsets and re-run transformations to rebuild the view. This is safer when the sink is rebuilt from scratch or uses a dedicated namespace/version.

### 15.2. Replay should not repeat external effects

If the same pipeline updates a read model and sends emails, replaying could resend all historical emails.

Separate:

- Pure transformations and materialized state.
- External actions with side effects.
- Backfill mode or replay mode with clear policies.
- Sink idempotency/dedup.

### 15.3. Retention must match recovery objectives

Choose retention based on:

- Expected maximum outage duration.
- Time needed for consumers to catch up.
- Replay/backfill requirements.
- Time to detect and fix bugs.
- Compliance or audit requirements.
- Storage capacity and cost.

If retention is shorter than an outage or backlog catch-up time, consumers can lose access to expired data.

### 15.4. Compaction differs from ordinary retention

Log compaction can retain the latest record per key rather than full history. This helps for key-based state snapshots, yet does not replace event history if all transitions must be replayed.

Do not use a compacted topic as a full audit log unless the contract guarantees retaining every event.

## 16. Event Time, Processing Time, and Recovery

Time streams generally distinguish:

- **Event time:** when the event occurred per source data.
- **Processing time:** when the runtime processes the event.
- **Ingestion time:** when the system received the event.

After restarts or replays, processing time changes while event time remains fixed. If logic uses processing time for windows or deadlines, replay results can differ from the initial run.

### 16.1. Watermarks and late events

A watermark is an estimate of event-time progress used by the runtime to decide when a window is sufficiently complete per policy.

Late events can arrive after the watermark. The runtime must specify whether to:

- Drop.
- Route to side output.
- Update emitted results.
- Permit allowed lateness.
- Trigger corrections/retractions.

Exactly-once processing in the runtime does not determine whether late events are accepted. That belongs to window and event-time semantics.

### 16.2. Replay with stable event time

Using event timestamps and pure logic makes replay outputs more reproducible. Still, you must fix:

- Time zones.
- Schemas/versions.
- Reference data snapshots.
- Function implementations.
- Window definitions.
- Watermark/late-event policies.

Looking up live exchange rate tables during replay can yield different results than at the original event time. To guarantee reproducibility, store versions or snapshots of reference data.

## 17. Schema Evolution and Event Identity

Event logs can be stored long-term and replayed across many application versions. Therefore, schema evolution directly affects recoverability.

Specify:

- Whether event IDs are stable and unique.
- Event types and schema versions.
- Backward/forward compatibility.
- Defaults for new fields.
- Semantics of removed or retyped fields.
- How older consumers read newer events.
- How migrations/backfills are executed.

Do not use payload hashes as event identities if two valid events can have identical payloads.

### 17.1. Event IDs and aggregate versions solve two different problems

- Event ID identifies a logical event for deduplication.
- Aggregate version/sequence checks order and detects gaps or stale events.

An event can have a unique ID yet still arrive out of order. A sequence number can indicate position yet is not necessarily a global idempotency key.

## 18. Designing a Safe Stream Consumer

A practical consumer should have a clear flow:

~~~text
Receive record
    |
Validate schema and identity
    |
Begin sink transaction
    |
Check inbox / idempotency key
    |
Apply business state change if new
    |
Store processed marker
    |
Commit sink transaction
    |
Acknowledge / commit source position
~~~

If the source position and sink transaction are in different systems, duplicates after sink commit can still occur. An inbox turns duplicates into no-ops.

### 18.1. Handling poison messages

A message that consistently fails can be retried indefinitely. Classify errors:

- Transient errors: retry with backoff.
- Permanent data errors: reject or dead-letter.
- Dependency errors: retry/circuit breaker.
- Code bugs: alert and halt/roll back deployment as appropriate.
- Version/schema errors: route to compatibility handling.

Dead-letter queues should store event ID, source position, error class, attempt count, and replay metadata. Do not expose secrets or sensitive data in diagnostics.

### 18.2. Retries need bounds and jitter

Retrying too fast can overload dependencies. Use exponential backoff, jitter, maximum attempts, or retry windows. However, moving events to a retry topic requires considering ordering and duplicates.

### 18.3. Ack after durable effect

For at-least-once consumers, ack only after the sink confirms commit. If ack fails or times out, accept that the event may be redelivered and rely on idempotency for protection.

## 19. Testing Durability and Delivery Semantics

You cannot prove guarantees solely with unit tests for `map`/`filter`. Test failure windows at boundaries.

### 19.1. Testing crashes at critical moments

Simulate crashes:

1. After producer sends, before ack.
2. After broker receives, before response reaches producer.
3. After consumer reads, before sink write.
4. After sink write, before offset commit.
5. After offset commit, before sink confirmation (if ordered incorrectly).
6. After DB commit, before broker ack.
7. After external API succeeds, before storing result.
8. While a checkpoint is being created.

For each case, verify whether events are lost, duplicated, or properly recovered per contract.

### 19.2. Duplicate tests

Send the same `event_id` multiple times and concurrently. Verify:

- Only one business mutation commits.
- Inbox has one record per unique key.
- Retries receive consistent results.
- No duplicate notifications are emitted beyond contract.

### 19.3. Replay and backfill tests

Reset consumer positions or spin up a new consumer, and replay history. Verify final state is accurate and external side effects do not repeat unexpectedly.

### 19.4. Ordering tests

Send event versions 1, 2, 3 while intentionally delaying or retrying version 1. Verify the consumer detects gaps or preserves ordering as required.

### 19.5. Durability and failover tests

Stop broker nodes, storage nodes, or consumers in a test environment. Verify producer acknowledgements, replication, leader failover, committed offsets, and recovery.

Do not use a single process kill to claim resilience against all power losses, disk failures, or network partitions. Threat models and test matrices must match the published guarantees.

### 19.6. Time semantics tests

Replay old events, late events, duplicate timestamps, and out-of-order events. Verify watermarks, allowed lateness, window state, and correction outputs per contract.

## 20. End-to-End Example: Updating Balances from Payment Events

Suppose a service receives events:

~~~json
{
  "eventId": "evt-1001",
  "accountId": "acct-9",
  "type": "PaymentCaptured",
  "amount": "250.00",
  "currency": "VND",
  "aggregateVersion": 12
}
~~~

The consumer must add `amount` to a ledger or balance view.

### 20.1. If simply adding and acking

~~~sql
UPDATE account_balance
SET balance = balance + 250.00
WHERE account_id = 'acct-9';
~~~

If the database commits yet the consumer crashes before acking, the event is redelivered and the balance increments a second time.

### 20.2. Using an inbox and transaction

The following example uses PostgreSQL syntax. The CTE updates the balance only when the inbox insert creates a new row:

~~~sql
BEGIN;

WITH inserted AS (
    INSERT INTO inbox(event_id, received_at)
    VALUES ('evt-1001', CURRENT_TIMESTAMP)
    ON CONFLICT (event_id) DO NOTHING
    RETURNING event_id
)
UPDATE account_balance
SET balance = balance + 250.00
WHERE account_id = 'acct-9'
  AND EXISTS (SELECT 1 FROM inserted);

COMMIT;
~~~

If the event is already in the inbox, the CTE returns empty so `UPDATE` does not execute. In real applications, check the affected row count; if the account does not exist or another invariant fails, roll back the transaction rather than committing an inbox marker without a business effect. Only ack the broker after the DB commit succeeds.

### 20.3. Handling versions

The consumer also checks `aggregateVersion`. If version 12 arrives while state is at version 10, version 11 may be missing. Depending on the contract, the consumer can buffer, retry, fetch a snapshot, or route the event to reconciliation.

Idempotency by `eventId` prevents applying the same event twice; versioning controls ordering and continuity. The two mechanisms complement each other.

### 20.4. Where is the result guaranteed?

The design above can protect the database business mutation from duplicate delivery provided:

- Inbox has a unique constraint.
- Inbox insert and balance update are atomic.
- Consumer acks after DB commit.
- Event IDs remain stable across retries.
- Dedup records persist throughout the entire supported replay window.

It does not automatically guarantee that emails or external APIs are called once. Those actions require their own outbox/idempotency.

## 21. Mechanism Selection Table by Requirement

| Requirement | Mechanism to consider | Limits to publish |
|---|---|---|
| No lost events after producer ack | Durable broker log, replication, and ack policy | Only under supported failure models/configurations |
| Never reprocess an event | At-most-once commit strategy | Can lose effects on crash |
| Never miss an event | At-least-once retries and post-processing ack | Consumers must tolerate duplicates |
| Consistent processor state recovery | Checkpointed state and source positions | Depends on storage/runtime/sink |
| Read-process-write inside broker | Broker transactions and offset coordination | Only inside broker transaction boundary |
| No duplicated DB effects | Inbox/dedup in same DB transaction | Dedup retention and event identity must be right |
| DB state and published events never diverge | Transactional outbox | Relays can publish duplicates |
| Safe external API retries | Provider-side idempotency keys | Depends on provider contract/retention |
| Preserve per-entity ordering | Partition keys, sequences/versions, consumer ordering | Does not create global stream order |
| Historical replay | Durable retention, schema compatibility, replay mode | Side effects must be isolated/deduplicated |

## 22. Process for Designing Guarantees for a Stream

1. **List data and effects.** Identify events, state mutations, notifications, and API calls.
2. **Draw transaction boundaries.** Identify which operations share a database transaction, broker transaction, or have no shared transaction.
3. **Choose durability objectives.** Specify survival across process crashes, node losses, zone outages, or storage failures.
4. **Choose delivery semantics.** At-most-once, at-least-once, or scoped exactly-once.
5. **Define event identity.** Create stable event IDs and aggregate versions if ordering is needed.
6. **Design offsets/checkpoints.** Ensure state and source positions represent one consistent cut.
7. **Protect sinks.** Use transactions, inboxes, unique keys, or idempotency keys.
8. **Solve dual writes.** Use an outbox or supported transaction protocol.
9. **Isolate external effects.** Do not assume checkpoints protect emails, payments, or HTTP requests.
10. **Define ordering.** By partition, key, or aggregate; handle retries and gaps.
11. **Define replay/retention.** Retain logs, dedup records, and schemas long enough.
12. **Classify errors and retries.** Backoff, dead-letter, poison messages, and manual reconciliation.
13. **Test failure windows.** Crashes, timeouts, duplicates, reordering, replays, and failovers.
14. **Document guarantees as contracts.** State scope, assumptions, retention periods, and behavior on inconclusive outcomes.

## 23. Key Principles to Remember

A stream specification tells what data is filtered, transformed, grouped, and sent where. It does not create durable storage, decide when offsets are committed, coordinate transactions between brokers and databases, or make external APIs idempotent.

At-most-once can drop effects; at-least-once can create duplicates; exactly-once is meaningful only within a defined transaction boundary. Checkpoints recover state and source positions consistently, inbox/outbox bridge database-broker boundaries, and idempotency keys protect logical operations on retries.

**Describe guarantees boundary by boundary: where data is durably persisted, when offsets are committed, when state is checkpointed alongside them, and how external effects are protected.** When an end-to-end transaction is impossible, design retries, deduplication, reconciliation, and replay so the system achieves the business effect specified by its contract.
