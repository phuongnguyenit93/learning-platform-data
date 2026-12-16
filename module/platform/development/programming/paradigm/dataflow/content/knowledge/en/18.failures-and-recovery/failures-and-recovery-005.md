# At-Least-Once, At-Most-Once, and Exactly-Once Delivery Semantics

In a dataflow, a record may cross multiple boundaries: a producer sends to a broker, a consumer reads data, an operator updates state, a sink writes results, and the system commits offsets. When networks flicker or workers crash abruptly, a component may not know whether the preceding operation succeeded. The system must decide whether to resend, skip, or check for an existing outcome.

Three delivery semantics are commonly used: **at-most-once**, **at-least-once**, and **exactly-once**. They describe how many times a message or effect is observed within a defined contract scope. They do not mean the program runs only once: tasks may re-execute, while committed results must obey the chosen guarantee.

This lesson belongs to the **Failures and Recovery** chapter of the **DATAFLOW_PROGRAMMING** module. We will distinguish delivery, processing, and effect semantics; examine how ACK/commit timing creates data-loss or duplication windows; and analyze retries, replay, idempotency, deduplication, transactional inbox/outbox, checkpoints, and sink commits. Examples use Java 17 to illustrate safe consumer re-execution and the boundaries of exactly-once under external side effects.

## 1. Three guarantees to distinguish

A pipeline raises at least three separate questions:

1. **Delivery:** how many times is a message delivered to the consumer?
2. **Processing:** how many times may consumer logic run?
3. **Effect:** how many times does an observable change appear in a database, state store, or external system?

These three counts do not have to match. A broker may deliver the same message twice, and the consumer may run logic twice, yet the database updates only once if the consumer uses an idempotency key and proper transaction.

| Semantics | Core guarantee | Remaining risk |
| --- | --- | --- |
| At-most-once | A message/operation is handled at most once under contract | Data can be lost if acknowledged before durable effect |
| At-least-once | Message keeps being delivered/processed until acknowledged | Duplicates can occur if effect succeeds but ACK is not recorded |
| Exactly-once | Logical effect commits once within the contract scope | Requires transactions, deduplication, or idempotent sinks; does not automatically extend to arbitrary external systems |

### 1.1. Delivery is not execution

Suppose a consumer receives event `order-42`, updates a balance, and crashes before ACKing. The broker does not know the effect occurred and redelivers the event. The consumer runs a second time.

- Delivery count: 2.
- Execution count: 2.
- Effect count: 2 if adding funds directly; 1 if the effect is deduplicated.

Therefore, whenever claiming exactly-once, state **exactly-once effect where**: inside a stream processor's state, inside a database transaction, in an output topic, or end-to-end from source to external service.

### 1.2. Contract scope

A guarantee may apply only within:
- A consumer group.
- A partition and offset range.
- A stream processor checkpoint.
- A database transaction.
- An output topic.
- A source/sink pair with transactional integration.

Never extrapolate a single-boundary guarantee to the entire system. Exactly-once inside a stream runtime does not automatically guarantee emails, payments, or HTTP calls to non-transactional services occur only once.

## 2. At-most-once: acknowledge first, risk data loss

At-most-once is typically implemented by ACKing or committing offsets before applying the effect.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant B as Broker
    participant S as Sink

    B->>C: Deliver event 42
    C->>B: ACK / commit offset
    B-->>C: ACK recorded
    Note over C: Process crashes
    Note over S: No effect was committed
~~~

If the consumer crashes after ACK and before writing the sink, the broker considers the message complete and will not redeliver it. The event is lost from pipeline effects.

Advantages:
- Avoids duplicates from broker redelivery within the ACK scope.
- Can achieve lower latency.
- Fits telemetry or ephemeral updates where partial data loss is acceptable.

Drawbacks:
- Messages can be lost on crashes, timeouts, or pre-effect failures.
- Unsuitable for ledgers, orders, inventory, or completeness-critical data.
- If an ACK is sent and its response is lost, actual state becomes ambiguous; the broker may have recorded the ACK without the consumer knowing.

### 2.1. Example

A consumer reads offset 100, commits offset 101, and only then processes record 100. If the process dies between those two steps, the next run starts at offset 101. Record 100 is never reprocessed.

At-most-once does not mean every message is processed once. It means messages are never reprocessed per contract; some messages may produce no effect at all.

## 3. At-least-once: process first, acknowledge later

At-least-once processes the message and commits the ACK/offset only after the effect is durably confirmed.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant S as Sink

    B->>C: Deliver event 42
    C->>S: Apply effect
    S-->>C: Commit successful
    Note over C: Crash before ACK
    B->>C: Redeliver event 42
    C->>S: Apply effect again
    S-->>C: Commit successful
    C->>B: ACK / commit offset
~~~

This reduces data-loss risk: if the consumer dies before ACK, the broker redelivers. However, crashing after sink commit and before ACK can duplicate the effect.

At-least-once fits when:
- The sink supports idempotent upserts.
- Effects can be deduplicated.
- Duplicates are acceptable or reconcilable.
- Avoiding data loss outweighs avoiding duplicate execution.

### 3.1. The duplicate window

Typical steps:

1. Consumer receives message.
2. Consumer processes and writes to sink.
3. Sink commits successfully.
4. Consumer sends ACK or commits offset.
5. Broker records ACK.

If the process stops at step 3, 4, or loses the response of step 5, the consumer may receive the message again. This is the fundamental duplicate window of at-least-once.

### 3.2. ACK only after durable effect

Never ACK merely because:
- The message entered an in-memory queue.
- An async task was scheduled.
- An HTTP request was sent without awaiting results.
- A write buffer accepted data without flushing/committing.
- A `Future` was created without completing.

ACK must align with the durability point from which the system can recover the effect per contract. If the effect lives only in RAM and the process crashes, the message is lost despite the ACK.

## 4. Exactly-once: logical effect commits once

Exactly-once is typically achieved via one of two paths:

- **Atomic transaction:** input position, state update, and output commit share a single transaction/checkpoint protocol.
- **Idempotency/deduplication:** messages may be redelivered and reprocessed, yet the sink recognizes the same logical operation and applies the effect once.

~~~mermaid
flowchart TD
    I["Message with stable event ID"] --> C["Consumer receives"]
    C --> D{"Event ID already processed?"}
    D -->|Yes| A["Do not apply effect again"]
    D -->|No| T["Transaction"]
    T --> S["Write dedupe marker"]
    T --> E["Update business state"]
    S --> K["Commit together"]
    E --> K
    K --> A
    A --> ACK["ACK / commit offset"]
~~~

Crucially, the dedup marker and business effect must commit atomically. If the marker commits before the effect and a crash occurs, retries skip the message even though the effect never happened. If the effect commits before the marker and a crash occurs, retries apply a second effect.

Exactly-once does not require code to execute only once. Consumers may receive redeliveries and re-run logic, provided all runs converge to a single committed effect.

### 4.1. Exactly-once within what boundary?

A database can guarantee an event ID applies once via unique constraints and transactions. That does not guarantee a message is simultaneously published once to another broker.

Similarly, a stream processor can atomically commit operator state and source offsets inside a checkpoint, yet if an external HTTP API lacks idempotency keys, requests can still execute twice.

Describe guarantees by concrete boundary, such as:
- Exactly-once state transitions inside the state backend.
- Exactly-once output records in a transactional topic.
- Exactly-once database effects by event ID.
- At-least-once delivery to an external API with provider idempotency keys.

## 5. ACK/commit timing determines the failure window

The table below shows how merely swapping two operations changes semantics:

| Order | Crash window | Consequence |
| --- | --- | --- |
| ACK then effect | After ACK, before effect | Message lost |
| Effect then ACK | After effect, before ACK | Message redelivered; effect may duplicate |
| Atomic effect + ACK/offset | Before transaction commit | Neither took effect |
| Atomic effect + ACK/offset | After transaction commit | Both took effect |
| Effect with dedup then ACK | After effect, before ACK | Redelivery produces no second effect |

If source broker and sink do not share a joint transaction, ordering ACK and writes alone cannot eliminate both data loss and duplicates. You need idempotency, outbox/inbox, or another coordination protocol.

## 6. Retries, timeouts, and ambiguous outcomes

A timeout does not prove an operation failed. A consumer may send a request, the sink commits, and the network drops the response. Retrying can run the operation again.

Example:
- Consumer sends `charge(order-42, 500)`.
- Payment service charges the card.
- Response is lost.
- Consumer times out and resends.
- Without an idempotency key, the customer is charged twice.

Retries require classification:
- **Transient failure:** timeout, throttling, connection reset; retryable.
- **Permanent failure:** invalid schema, bad data; infinite retries do not help.
- **Ambiguous outcome:** unknown whether sink committed; query status or retry with the same idempotency key.
- **Stale ownership:** task lost its lease; stop committing and await reassignment.

### 6.1. Backoff and jitter

Typical policy:
- Exponential backoff to widen delays after each failure.
- Jitter so multiple workers do not retry simultaneously.
- Bounds on attempt count or total retry duration.
- Bounds on in-flight requests.
- Reset retry counters after durable progress.

Never hammer an overloaded database or broker with tight retries; that prolongs the outage.

### 6.2. Poison messages and dead-letter queues

A message that consistently fails a consumer can stall its partition. Apply bounded retries and route the message to a DLQ for investigation.

DLQ routing is a semantic decision:
- Once a message is durably written to the DLQ, the consumer may ACK the source per contract.
- If the DLQ write succeeds while the source ACK fails, the message may be sent to the DLQ again.
- Use a stable event ID to deduplicate DLQ records.
- Monitor depth, age, and rate of DLQ messages.
- Define replay procedures after fixing the fault.

Moving a message to a DLQ does not mean the business effect occurred. It means the pipeline quarantined the message by policy. If business rules forbid dropping any event, the DLQ requires a clear remediation and completion workflow.

## 7. Idempotency: permitting re-execution without repeating effects

An operation is idempotent if executing it once or multiple times with the same input produces the same final state:

\[
f(f(s, x), x) = f(s, x)
\]

For example, setting an order status to `PAID` can be idempotent when updated by order ID and version. Adding 500 to a balance is not idempotent if every call adds again.

### 7.1. Idempotency key

A stable key identifies a logical operation:

~~~text
idempotencyKey = (consumerName, eventId, operationVersion)
~~~

Requirements:
- Event ID must remain stable across producer retries and consumer replays.
- Never generate a new ID per attempt.
- Key must be scoped clearly: consumer, tenant, operation, or sink.
- Different payloads sharing the same key must be detected as conflicts rather than silently treated as valid duplicates.
- Deduplication retention must exceed the maximum replay window.

If relying solely on offsets, keys normally require topic, partition, and offset. Offsets only have meaning within one partition; never treat offset 100 from two partitions as the same event.

### 7.2. Deduplication store

An inbox or `processed_events` table with a unique key detects already-applied events:

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within the same transaction:
1. Insert event ID.
2. If insert succeeds, apply business update.
3. On unique conflict, the event was already processed; skip business update.
4. Commit transaction.
5. ACK source only after commit.

Exact insert-if-absent syntax varies across databases. What matters is keeping the unique constraint and business update in the same transaction.

### 7.3. Idempotent upsert

A sink can maintain latest state by logical key and revision:

~~~sql
-- SQL pseudocode: conditional upsert syntax varies by database
UPDATE account_projection
SET balance = :new_balance,
    last_event_sequence = :sequence
WHERE account_id = :account_id
  AND last_event_sequence < :sequence;
~~~

If the same event arrives again, the sequence predicate prevents a second update. Ensure sequences are ordered and updates are atomic; if gaps appear, apply an appropriate wait/reorder policy.

### 7.4. Retention of dedup markers

If markers expire after 24 hours while the broker retains data for 7 days, an old event can reapply its effect on day 3. Deduplication retention must align with:
- Source retention.
- Checkpoint restore horizon.
- Maximum retry/replay window.
- Backup restore policy.
- DLQ handling and backfill timelines.

If retaining markers across the full replay horizon is infeasible, rely on another durable version/sequence or epoch-isolated backfill workflows.

## 8. Transactional inbox and outbox

Inbox and outbox address two common boundaries between databases and message brokers.

### 8.1. Transactional inbox

A consumer receives a message and must update its database:
- Insert event ID into inbox.
- Update business table if event ID did not exist.
- Commit both inside a single database transaction.
- ACK the broker after commit.

If a crash occurs after database commit and before ACK, the broker redelivers. The inbox detects the existing event and skips reapplying the business update.

### 8.2. Transactional outbox

A producer updates its database and needs to publish a corresponding event. If it writes the database first and crashes before publishing, the event is lost. If it publishes first and the database rolls back, the event describes a change that never occurred.

Outbox writes the business update and output intent in the same transaction:

~~~mermaid
sequenceDiagram
    participant A as Application
    participant D as Database
    participant P as Outbox publisher
    participant B as Broker

    A->>D: Transaction: update business row
    A->>D: Insert outbox event
    D-->>A: Commit
    P->>D: Read unpublished outbox rows
    P->>B: Publish event with stable ID
    B-->>P: Broker confirms
    P->>D: Mark outbox row published
~~~

The publisher can crash after broker publish and before marking the outbox row sent. On restart, it republishes. Thus outbox intentionally delivers at-least-once; consumers need an inbox/idempotency or broker transactions to avoid duplicate effects.

### 8.3. Combining inbox and outbox

A common chain:
1. Service A updates business state and outbox in one DB transaction.
2. Publisher delivers outbox events at-least-once.
3. Service B receives the event.
4. Service B commits inbox and business update in one DB transaction.
5. Service B ACKs the broker after commit.

This avoids a distributed transaction spanning two databases and a broker, while requiring stable event IDs, retention, and replay procedures.

## 9. Exactly-once in stream processors

A stateful stream processor typically synchronizes:
- Read source offsets.
- Operator state.
- Timers and watermarks.
- Pending output.
- Sink transactions or commit markers.

Checkpoints must represent a **consistent cut**: operator state and input positions correspond to the same logical boundary.

~~~mermaid
flowchart LR
    S["Source offsets"] --> C["Checkpoint barrier"]
    C --> O1["Operator state A"]
    C --> O2["Operator state B"]
    O1 --> K["Checkpoint commit"]
    O2 --> K
    K --> T["Sink transaction commit"]
~~~

Runtimes use checkpoint barriers, snapshot/restore, and transactional sinks. On restore:
1. Load state snapshot.
2. Restore matching source offsets.
3. Restore timers/watermarks/operator state.
4. Replay inputs not yet included in the committed checkpoint.
5. Commit output via transactions or idempotent sinks.

If state is snapshotted at a different point than source offsets, records can be skipped or double-applied.

### 9.1. Two-phase commit

Some sinks use a prepare/commit protocol:
- **Prepare:** write outputs into an uncommitted/invisible transaction.
- **Checkpoint complete:** runtime confirms the checkpoint succeeded.
- **Commit:** sink transaction commits so outputs become visible.
- **Abort/recovery:** uncommitted transactions are aborted or recovered using coordinator metadata.

On restart, the coordinator must know which transactions were prepared, which checkpoints completed, and which transactions to commit or abort. Transaction timeouts and orphan transactions also require explicit policies.

### 9.2. Connector-level limits of exactly-once

A runtime may provide exactly-once for its state backend and selected sink connectors, while other connectors only support at-least-once. Inspect every source/sink contract:
- Does the source support replay and offset commits?
- Does the state backend have durable snapshots?
- Does the sink support transactions or idempotent upserts?
- Can recovery reconcile transactions with ambiguous outcomes?

Never infer an entire pipeline's guarantee from the source's guarantee alone.

## 10. Ordering and offset commits under parallel processing

Many brokers preserve order per partition. A consumer may process records concurrently, yet committed offsets must represent a contiguous completed prefix.

Example:
- Offset 10 completed.
- Offset 11 still processing.
- Offset 12 completed.

The consumer must not commit next offset 13, because on restart offset 11 would be skipped. It may only commit next offset 11, indicating all records prior to 11 are finished.

~~~mermaid
flowchart LR
    A["Offset 10<br/>Done"] --> C["Commit next offset 11"]
    B["Offset 11<br/>Pending"] --> D["Cannot commit past 11 yet"]
    E["Offset 12<br/>Done"] --> D
~~~

Once offset 11 completes, the consumer can commit next offset 13. With multiple partitions, each partition tracks its own progress and commit position.

### 10.1. Per-key ordering

If business logic requires ordering per account ID or order ID:
- Partition by a stable key.
- Process sequentially within the partition or serialize updates per key.
- Use sequences/versions to detect gaps and duplicates.
- Never assume ordering across partitions.

Exactly-once does not guarantee business ordering. A system can avoid duplicates while still applying events out of order.

## 11. Java 17: at-least-once consumer with transactional inbox

This example shows a consumer that may receive events multiple times while the database applies the business effect once. `InboxStore.applyOnce` must perform the dedup marker insert and business update inside the same durable transaction.

~~~java
import java.util.Objects;

public final class AtLeastOnceConsumer {
    public record Event(
        String eventId,
        String accountId,
        long amountMinor
    ) {}

    public record Message(
        String messageId,
        Event event
    ) {}

    public interface Broker {
        void acknowledge(String messageId);
    }

    public interface InboxStore {
        // true if newly applied; false if already processed.
        // Dedupe marker and business update must commit in the same transaction.
        boolean applyOnce(Event event) throws Exception;
    }

    private final Broker broker;
    private final InboxStore store;

    public AtLeastOnceConsumer(Broker broker, InboxStore store) {
        this.broker = Objects.requireNonNull(broker);
        this.store = Objects.requireNonNull(store);
    }

    public void onMessage(Message message) throws Exception {
        Event event = message.event();

        if (event.eventId() == null || event.eventId().isBlank()) {
            throw new IllegalArgumentException("Missing stable event ID");
        }

        // May be invoked again if ACK fails or response is lost.
        store.applyOnce(event);

        // ACK only after the store transaction has committed.
        broker.acknowledge(message.messageId());
    }
}
~~~

### 11.1. Analyzing crash points

| Crash point | What happens on retry |
| --- | --- |
| Before `applyOnce` | Event is redelivered and applied |
| Mid-transaction before commit | Transaction rolls back; retry applies event |
| After DB commit, before ACK | Event is redelivered; inbox detects duplicate and skips effect |
| After ACK | Broker need not redeliver per contract |

The example allows multiple deliveries and multiple `onMessage` executions. The database business effect commits once provided `applyOnce` is truly atomic and `eventId` is stable.

### 11.2. Why not ACK in `finally`?

If ACK runs inside `finally`, the consumer could acknowledge a message even when `applyOnce` throws an exception or rolls back. The event would then drop out of the retry path.

ACK must follow a successful commit. If the ACK call times out with an uncertain outcome, let the broker redeliver; the inbox handles duplicates safely.

### 11.3. Scope of this example

- `InboxStore` requires real database transactions and unique constraints; a Java interface does not create durability by itself.
- Broker ACK and database commit do not share a single transaction.
- The inbox pattern turns duplicate delivery into a single business effect in the database.
- If the method also calls HTTP APIs or sends emails, those side effects still need their own idempotency or outbox handling.

## 12. External side effects and limits of exactly-once

Actions like sending emails, SMS, calling HTTP endpoints, creating tickets, or charging cards typically sit outside a stream processor's transactions.

If a consumer calls an API and crashes before recording its ACK:
- The API may already have executed the side effect.
- The consumer retries.
- The API may execute it a second time.

Strategies:
- Pass a stable idempotency key supported by the provider.
- Query operation status before retrying when the API supports it.
- Write intent to an outbox and use a retrying publisher.
- Use sagas/compensation if business semantics allow reversal.
- Reconcile periodically between local state and provider records.
- Place operations into pending/unknown state when timeouts leave outcomes ambiguous.

Compensation is not a true rollback. An email cannot be un-sent once delivered; a refund does not erase the original charge event. Design APIs and contracts to expose operation status rather than assuming external side effects are naturally exactly-once.

## 13. Producer retries and duplicate messages

Duplicates can appear before a consumer ever sees a message:
- Producer sends successfully, misses the ACK.
- Producer retries the same logical event.
- Application re-emits events after restart.
- Outbox publisher resends rows not yet marked published.

Use:
- Stable event IDs generated before the first send attempt.
- Producer idempotence or sequences when supported by the broker.
- Outbox row IDs as event IDs.
- Consumer inboxes to deduplicate where effects commit.
- Payload hashes/versions to catch identical IDs with differing content.

An idempotent producer prevents duplicates caused by broker protocol retries, yet it does not stop an application from creating two distinct events for one business action.

## 14. Retries, DLQs, and data completeness

Retry policies affect liveness and ordering:
- Infinite retries can block a partition on one poison message.
- Skipping messages can corrupt aggregates or leave sequence gaps.
- A DLQ preserves payloads for later remediation while the main stream moves past that event.
- Reorder buffers can hold later messages on sequence gaps, provided quotas and timeouts exist.

A contract must specify:
- Max retry count or duration?
- Which errors retry vs. are permanent?
- When to route to DLQ?
- Who owns DLQ replay?
- Does replay keep the original event ID?
- Are corrections allowed after downstream has processed subsequent events?
- How is per-partition/per-key ordering restored?

If DLQ replay generates a new event ID, the inbox will not recognize the old event and may reapply the effect. Normally, preserve the original event ID and add replay attempt/source metadata.

## 15. Observing delivery semantics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `messages_delivered_total` | Total message deliveries |
| `messages_acked_total` | Total ACKs/commits |
| `messages_redelivered_total` | Count of redeliveries |
| `processing_attempts_total` | Logic execution attempts |
| `deduplicated_events_total` | Events skipped as already processed |
| `idempotency_conflicts_total` | Same key with conflicting payload/version |
| `source_commit_lag` | Gap between read position and committed offset |
| `sink_commit_failures_total` | Sink commit failures |
| `outbox_pending_count` | Unpublished outbox rows |
| `inbox_rows_count` | Stored processed markers |
| `dlq_messages_total` | Quarantined messages |
| `unknown_external_outcomes_total` | Side effects with ambiguous outcomes |

Also monitor:
- Duplicate rate by source/partition.
- Oldest un-ACKed message age.
- Completed offsets blocked from committing by a gap.
- Retry delays and retry counts.
- Deduplication retention vs. source retention.
- Gap between DB commits and broker ACKs.
- Expired prepared transactions.

Never put raw event IDs into high-cardinality metric labels. Use structured logs/traces with `eventId`, `partition`, `offset`, `attempt`, and `idempotencyKey` for tracing.

## 16. Testing failure windows

Tests must deliberately halt processes at commit boundaries rather than testing only the happy path.

| Crash point | At-most-once | At-least-once without dedup | At-least-once + inbox |
| --- | --- | --- | --- |
| Before effect | May lose if ACK committed | Redelivered and processed | Redelivered and processed |
| After effect, before ACK | Message ACKed, no retry | Effect may duplicate | Duplicate skipped by inbox |
| ACK response lost | Unclear if broker ACKed | Possible redelivery | Possible redelivery, single effect |
| DB transaction rollback | If already ACKed: possible loss | Retry effect | Retry effect |
| After DB commit, before ACK | Depends on order; possible loss | Duplicate effect | Duplicate delivery, single effect |

Tests should include:
1. Crash before sink begins.
2. Crash mid-transaction.
3. Crash after DB commit before ACK.
4. ACK request timeout and broker redelivery.
5. Two consumers processing the same event concurrently.
6. Same event ID with differing payload.
7. Replay after dedup marker retention expires.
8. Non-contiguous completed offsets under parallel processing.
9. Outbox publish succeeds while mark-published fails.
10. External API succeeds while response is lost.
11. DLQ replay after business state has advanced further.
12. Checkpoint restore and changelog replay.

Key invariants:
- Never ACK prior to the defined durability point.
- The same logical event never creates duplicate business effects within the idempotency contract.
- Never commit offsets past incomplete records.
- Deduplication markers and business updates never commit separately.
- Retries preserve the logical event ID.
- External side effects carry idempotency or reconciliation tracking.
- Guarantees are stated explicitly per source, state, and sink boundary.

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling at-least-once "exactly-once" | Missed duplicate effects | Separate delivery and effect semantics |
| ACKing before durable effect | Message loss on crash | ACK after commit or use transactions |
| Effect then ACK without dedup | Duplicates on crash between steps | Inbox, idempotency key, or upsert sink |
| Minting a new event ID per retry | Dedup fails to match the operation | Keep stable ID from the start |
| Writing dedup marker and business state separately | Marker and effect diverge | Commit in the same transaction |
| Expiring markers too early | Old replays re-apply effects | Match retention to replay horizon |
| Committing offsets past pending records | Unfinished records skipped | Commit contiguous completed prefix |
| Inferring sink exactly-once from source | External output still duplicates or drops | Verify each connector's contract |
| Retrying every failure infinitely | Poison message stalls partition | Classify errors, backoff, DLQ |
| Moving to DLQ and forgetting replay | Missing business data | Ownership, auditing, and backfill workflows |
| Calling payment APIs without idempotency keys | Double charges possible | Provider keys and reconciliation |
| Treating timeouts as definite failures | Retries duplicate side effects | Handle ambiguous outcomes explicitly |

## 18. Self-practice exercises

**Exercise 1 — Choosing ACK order.**

A consumer wants at-least-once semantics. Should it ACK before or after committing the database transaction?

*Hint:* After commit. If it crashes after commit and before ACK, the event is redelivered; inbox/idempotency must prevent duplicate effects.

**Exercise 2 — Duplicate window.**

The database updated a balance, then the consumer crashed before ACKing. What happens without deduplication?

*Hint:* The broker redelivers and the balance can be credited a second time.

**Exercise 3 — Exactly-once scope.**

A stream processor commits operator state and source offsets via a checkpoint transaction. It also calls an external HTTP API lacking idempotency keys. Can you claim exactly-once for the HTTP effect?

*Hint:* No. The HTTP side effect sits outside the transaction and can repeat if a response/ACK is lost.

**Exercise 4 — Idempotency key.**

A producer retries the same order but generates a new event ID each time. Why can't the consumer's inbox deduplicate it?

*Hint:* The inbox sees distinct logical operations. IDs must stay stable across retries.

**Exercise 5 — Contiguous offsets.**

Offsets 10 and 12 are complete; offset 11 is pending. What is the highest next offset that may be committed?

*Hint:* 11, because only offset 10 and earlier records are complete; you cannot commit past offset 11 yet.

**Exercise 6 — Transactional outbox.**

A publisher sends an event successfully but crashes before marking the outbox row published. What must happen on restart?

*Hint:* The publisher may resend; consumers require stable event IDs and inbox/idempotency handling.

**Exercise 7 — Dedupe retention.**

The source retains data for 7 days while inbox markers expire after 1 day. What risk arises when replaying after 3 days?

*Hint:* Markers are gone, so old events can trigger business effects again.

**Exercise 8 — Poison message.**

A schema-invalid event fails continuously and blocks a partition. Outline how to handle it while preserving investigation and replay capability.

*Hint:* Apply bounded retries, persist payload/metadata to a durable DLQ, ACK source after DLQ commit, keep the original event ID, and provide a repair-and-replay process.

## Conclusion

**At-most-once** avoids duplicate processing at the cost of potential message loss if acknowledged before the effect. **At-least-once** prioritizes avoiding message loss by processing before ACKing, at the cost of redeliveries and re-execution. **Exactly-once** ensures logical effects commit once within a defined boundary, usually via transactions/checkpoints or idempotency and deduplication.

Choosing the right semantics requires mapping source, operator state, database, and external sink boundaries; placing ACKs after durability points; keeping event IDs stable; committing dedup markers alongside business updates; committing offsets along contiguous prefixes; and testing crash windows between effects and ACKs. Transactional inbox/outbox bridge databases and brokers, while external APIs need provider idempotency keys or explicit reconciliation. Exactly-once is a property of the full protected path, never a label inherited automatically from a single component.
