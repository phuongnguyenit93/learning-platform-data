# Consumer Crash Before or After Recording Side Effects

A consumer typically receives a message from a queue, performs a side effect, and then ACKs or commits the offset so the broker knows the message was processed. If the process crashes between these steps, the system may redeliver the message, drop work, or execute the side effect multiple times. The outcome depends on data-write ordering, ACK timing, broker delivery semantics, and the idempotency of the target system.

The challenge lies in the fact that the consumer and the system holding the side effect are usually two independent resources. The queue may have recorded the ACK while the database has not committed; the database may have committed while the ACK has not reached the broker; a payment API may have accepted a request while the response was lost. No simple local transaction automatically spans all of these systems. Therefore, testing must deliberately crash the consumer at critical boundaries and verify final state from both the queue and the target system receiving the side effects.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLIs/SLOs, soak testing, fault injection, failover, and post-incident recovery. Within the Queues and Event Processing chapter, this content dives into consumer crashes before or after recording side effects; analyzing delivery/acknowledgment semantics, redelivery, duplicates, and message loss; protecting via idempotency, inbox/outbox, and transactions; along with fault injection, reconciliation, and recovery measurement methods.

## 1. Message Processing Lifecycle

A typical consumer flow has the following steps:

1. Broker delivers the message to the consumer.
2. Consumer receives and decodes the payload.
3. Consumer validates schema, version, authorization, and required data.
4. Consumer executes the side effect, e.g., database write, order status update, or external API call.
5. Consumer verifies the result against the contract.
6. Consumer ACKs the message or commits the offset.
7. Broker marks the message as processed per system semantics.

Exact ordering varies by broker and client library. Some systems use per-message ACKs; some use per-partition offsets; some support transactions between consume and produce; some auto-commit periodically. Never infer semantics solely from function names like `ack()` or `commit()`.

### 1.1. What Is a Side Effect?

A side effect is an observable change outside the consumer's local state after a message is processed. Examples:

- Creating or updating a database record.
- Deducting inventory, writing a ledger entry, or creating a reservation.
- Calling a payment provider or sending a request to a partner system.
- Emitting a follow-up event to another topic.
- Sending an email, notification, or webhook.
- Writing a file/object or updating a search index.
- Triggering another workflow or job.

A single side effect may comprise multiple operations. For instance, processing an order might update the order, deduct inventory, record payment status, and emit `OrderConfirmed`. If the consumer crashes between operations, the system can leave partial state behind.

### 1.2. ACK Does Not Equal Durable Side Effect

ACK has meaning only under the broker's protocol. It does not automatically prove the database committed or an external API completed. Conversely, a side effect may have committed while the ACK was not recorded. This is a common window causing duplicates when the broker redelivers the message.

The processing contract must specify:

- When is the side effect considered complete?
- Is ACK sent before or after the commit point?
- At what durability level does the broker confirm ACK?
- When an ACK response is lost, does the client know whether the broker recorded it?
- Can consumer retries of the same message repeat side effects?
- Does the system have a way to look up the outcome of an already-executed operation?

## 2. Critical Crash Windows

The crash position relative to side effect and ACK determines the risk. A test suite should divide the flow into observable points and intentionally stop the consumer at each point.

| Window | State at Crash | Primary Risk on Restart |
|---|---|---|
| Before receiving message | Broker still holds undelivered message | Message will be delivered normally |
| After receive, before processing | Message is in-flight/unacked | Broker may redeliver after timeout or consumer disconnect |
| During side-effect execution | Side effect may be unwritten, partial, or committed | Uncertain outcome; retry may lose or duplicate side effect |
| After side effect, before ACK | Side effect completed, but broker unaware | Redelivery may create duplicates |
| While sending ACK | ACK may not reach broker or may be recorded with lost response | Consumer does not know for sure if message will be redelivered |
| After ACK, before durable side effect | Broker thinks message is processed, but side effect incomplete | Message may be lost from the processing flow |
| After ACK and side-effect commit | Both steps completed per contract | Usually success state, still verify durability |

Two commonly underestimated windows are crashing after side effect but before ACK, and crashing after ACK but before side effect. The first easily produces duplicates; the second easily drops work if the ACK was durable while the side effect was never written.

### 2.1. Crash Before Side Effect

The consumer receives a message and crashes before modifying data. If the message has not been ACKed/committed, the broker can redeliver it to another consumer. This is relatively easy to recover from, yet still requires checking visibility timeout, redelivery delay, consumer group rebalance, and retry budget.

Criteria to verify:

- Message is not marked complete when side effect has not occurred.
- Message is redelivered within the defined time limit.
- New consumer processes the message normally.
- No premature ACK/offset commit occurs from auto-commit or batch commit.
- Queue does not leave the message lost or skipped.

### 2.2. Crash During Side Effect

A single database operation may roll back if the connection drops before commit. However, a multi-resource side effect may have completed partially. For example, the database updated the order while the partner API call failed; or the external API executed the transaction while the consumer lost the response.

Never assume a crash equals a rollback. Check actual state via operation ID, idempotency key, transaction marker, or status-lookup API. If not immediately determinable, keep the operation in an `UNKNOWN/UNRESOLVED` state for reconciliation to handle.

### 2.3. Crash After Side Effect, Before ACK

This is the classic duplicate window:

1. Consumer receives message `M-42`.
2. Consumer writes side effect successfully.
3. Process crashes before ACK is recorded by the broker.
4. Broker visibility timeout expires or consumer disconnect is detected.
5. Message `M-42` is redelivered.
6. Another consumer executes the side effect again.

If the side effect is not idempotent, the system might deduct inventory twice, create two orders, send two emails, or write two ledger entries. A test verifying only that the message was eventually ACKed misses duplicate side effects.

### 2.4. Crash After ACK, Before Side Effect

If the consumer ACKs first and writes the side effect afterward, the broker may remove the message from delivery. If the process crashes immediately after ACK, the side effect never occurs and the message is not redelivered. This is a path that causes business data loss.

Some systems periodically auto-commit offsets or commit offsets before finishing a batch. When the process crashes, committed-but-unfinished messages may be skipped. Testing must reflect actual auto-commit, batch size, commit interval, and processing order settings.

### 2.5. ACK Sent with Unknown ACK Outcome

The consumer sends an ACK, but the connection resets before receiving the response. The broker may or may not have recorded the ACK. The consumer must not infer the outcome from a lost response. The system needs to tolerate both possibilities: no redelivery or redelivery.

If redelivered, idempotency/deduplication must prevent duplicate side effects. If not redelivered, the side effect must already have completed before ACK per contract. This is why processing order and idempotency must be designed together.

## 3. Delivery Semantics: At-Most-Once, At-Least-Once, and Effectively-Once

Delivery semantics describe how messages are delivered and handled under failure conditions. They do not automatically ensure business side effects occur exactly once.

| Semantics | General Behavior | Risks/Trade-offs |
|---|---|---|
| At-most-once | Message delivered at most once; may be lost on error | Avoids redelivery duplicates, but may drop work |
| At-least-once | Message redelivered until ACK/commit per policy | May be processed multiple times; requires idempotency |
| Broker-scoped exactly-once | Broker/transactions guarantee specific consume/produce steps per semantics | Does not automatically cover external databases or APIs |
| Business effectively-once | Multiple deliveries/attempts, but observable side effect occurs once per operation identity | Requires deduplication, idempotency, or appropriate transactions |

At-least-once is commonly chosen when message loss is unacceptable and redelivery is tolerated. Consumers must be designed to handle repeated processing safely. At-most-once may suit telemetry or droppable events per policy, but is unsuitable for transactions requiring preservation without additional mechanisms.

### 3.1. Exactly-Once Requires Scoped Boundaries

A broker may support transactions to atomically commit consumed offsets and produced messages within the same broker. That does not automatically make a database write or payment provider call exactly-once.

To protect external side effects, combine transaction boundaries, idempotency keys, inbox/deduplication, outbox, or target-system protocols. Whenever stating “exactly-once”, specify the exact resources, operations, and failure boundaries protected.

### 3.2. Logical Operation vs. Delivery Attempt

One logical operation may be delivered multiple times. Distinguish:

- `message_id`: message identifier in the broker.
- `delivery_attempt`: a specific delivery of the message to a consumer.
- `operation_id`: business task identifier across retries/redeliveries.
- `idempotency_key`: key preventing duplicate side-effect execution.
- `consumer_instance_id`: process handling the attempt.
- `trace_id/correlation_id`: links logs/traces across components.

Do not use delivery attempt as an idempotency key because each redelivery carries a different attempt. The key must remain stable for the same logical operation.

## 4. Idempotency: Safe Repeated Processing Without Duplicate Side Effects

An idempotent operation can be executed multiple times while the final observable state remains equivalent to a single execution, per a defined contract. Idempotency is essential for consumers to tolerate at-least-once delivery.

### 4.1. Idempotency Key

Each logical operation has a stable key. The target system stores the key alongside its execution result. When receiving the same key again:

1. If the operation already completed, return the stored result.
2. If the operation is in progress, return pending status or wait per contract.
3. If it does not exist, execute the operation and atomically record the key/result.
4. If the payload differs while reusing the key, reject or report a conflict.

Example schema:

```sql
CREATE TABLE processed_operations (
    operation_id TEXT PRIMARY KEY,
    payload_hash TEXT NOT NULL,
    result_json TEXT,
    completed_at TIMESTAMP
);
```

Processing pseudocode within a database transaction:

```text
BEGIN

insert operation_id and payload_hash
    if operation_id does not exist

if inserted:
    apply business side effect
    store result
    mark operation completed
    COMMIT
    return result
else:
    load existing operation
    verify payload_hash matches
    COMMIT
    return stored result or pending state
```

This is a conceptual pattern. Use database unique constraints/transactions or equivalent atomic primitives. Do not perform check-then-insert across two separate transactions without uniqueness constraints, because two consumers can simultaneously observe the key as absent.

### 4.2. Idempotency Must Share the Transaction with the Side Effect

If you write and commit the idempotency key first and execute the side effect in a separate transaction afterward, a crash between steps can mark the operation complete when the side effect never happened. If the side effect commits first and the key is written afterward, a crash between steps lets a retry execute the side effect again.

For side effects inside the same database, the safe pattern is usually writing the dedupe record and business mutation in the same transaction. If the side effect is in an external system, use target-side API idempotency, inbox/outbox, or a reconciliation process.

### 4.3. Idempotency Record TTL

Deleting keys too early allows old redeliveries to repeat side effects. TTL must exceed the longest period a message can be redelivered, retried, replayed, or restored from backup per policy. For financial or ledger flows, dedupe keys may need long-term retention or operation identity embedded in business records.

### 4.4. Idempotency Is Not Just “Ignore Duplicate Messages”

If a duplicate message carries a different payload, different version, or same operation ID with altered content, blindly ignoring it can mask producer bugs. Store the payload hash/version and check for conflicts. If a side effect has multiple parts, know which parts completed to resume or reconcile accurately.

## 5. Inbox Pattern and Consumer-Side Deduplication

The inbox pattern persists received messages/operations in the consumer's database. The inbox table usually has a unique key for message ID or operation ID. The consumer can use a single transaction to write the inbox record and the business side effect together.

General flow:

1. Receive message from broker.
2. Begin database transaction.
3. Insert inbox record with message/operation ID.
4. If key already exists, do not repeat side effect; return known result.
5. If key is new, apply business changes within the same transaction.
6. Commit transaction.
7. ACK message.

If a crash occurs before commit, both inbox record and side effect roll back; the broker can redeliver. If a crash occurs after commit but before ACK, the broker redelivers, yet the inbox unique key detects the duplicate. The consumer can ACK the redelivery without repeating the side effect.

### 5.1. Illustrative Inbox Schema

```sql
CREATE TABLE inbox_messages (
    consumer_name TEXT NOT NULL,
    message_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
```

The primary key can be `(consumer_name, message_id)` if each consumer processes independently, or operation ID if semantics require cross-message deduplication. Choose the key based on the business contract, not merely the broker delivery ID.

### 5.2. Inbox and ACK Do Not Share a Transaction

Inbox database commit and broker ACK generally do not share a distributed transaction. That is not necessarily a problem if inbox deduplication is durable:

- Commit inbox + side effect, then crash before ACK: redelivery is deduplicated.
- ACK after database commit: message is removed from broker.
- Crash before database commit: no inbox/side effect exists; message is redelivered.

Conversely, ACKing before inbox/side-effect commit creates a message-loss window. Committing the database first and ACKing the broker second is common for at-least-once + inbox, provided database durability and broker redelivery semantics are verified.

## 6. Outbox Pattern and Emitting Follow-Up Events

A consumer may update a database and then emit an event to another broker. If the database commits while event publishing fails, business state and event stream become inconsistent. If published first and the database rolls back, downstream receives an event for an uncommitted change.

The outbox pattern resolves this by writing business changes and an outbox record in the same database transaction. A separate publisher reads the outbox and sends events; after successful send, it marks the record published. Because the publisher may crash after publishing but before marking, events may still be sent twice. Downstream consumers still require idempotency/inbox.

### 6.1. Transactional Outbox

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 'order-42';

INSERT INTO outbox_events (
    event_id,
    aggregate_id,
    event_type,
    payload,
    created_at
) VALUES (
    'event-42',
    'order-42',
    'OrderConfirmed',
    '{"order_id":"order-42"}',
    CURRENT_TIMESTAMP
);

COMMIT;
```

The publisher reads outbox rows by status/lease lock, sends the event, and updates delivery state. Sending and marking published cannot automatically be assumed atomic when broker and database are independent. Therefore, event IDs must remain stable and consumers must deduplicate.

### 6.2. Outbox Publisher Crash Windows

| Crash Timing | State | Required Behavior |
|---|---|---|
| Before reading outbox | Event still pending | Publisher reads on subsequent run |
| After claiming, before publish | Event may be leased | Lease expires or claim is recovered |
| After publish, before mark delivered | Broker has event, DB unmarked | Publisher may resend; consumer deduplicates |
| After mark delivered | Event published per contract | Do not resend outside replay policy |

Outbox requires safe claim/leasing, bounded retries, and claim release when workers die. If an event gets stuck in processing indefinitely, timeout/lease expiry and reconciliation are needed.

## 7. Side Effects Outside the Database

Calling a payment API, sending an email, or firing a webhook cannot be enclosed in a local database transaction. The consumer may send a request, the partner succeeds, and the response is lost. Retrying without idempotency can duplicate side effects.

### 7.1. Target API Idempotency

If the external API supports idempotency keys, use a stable key per logical operation. Send the exact same key and payload on retries so the target returns the same result or known status. Check semantics: key retention duration, account/resource scoping, and handling of mismatched payloads.

### 7.2. Status Lookup Before Retry

If a request times out and the target API lacks idempotency, a lookup endpoint by merchant reference/operation ID may be needed. Before retrying, check whether the side effect already occurred. However, query-then-act still has races under concurrent retries; use locks, unique references, or target-side synchronization.

### 7.3. Sagas and Compensation

A multi-step workflow across multiple services may use a saga. Each step has an action and a corresponding compensation when a later step fails. Compensation is not an instantaneous rollback and may itself fail or require retries. Tests must cover crashes between steps, duplicate commands, repeated compensations, and final state.

Order example:

1. Reserve inventory.
2. Authorize payment.
3. Confirm order.
4. Publish order event.

If payment succeeds but order confirmation fails, the saga may void/refund payment and release inventory. Each step requires an operation ID and idempotency. Test crashes at every boundary and verify reservations/payments are not left indefinitely in unknown states.

## 8. Transaction Boundaries and ACK Ordering

To design safely, decide which transaction covers which changes and which steps can be safely repeated.

### 8.1. Database Side Effects in the Same Database

If both the side effect and inbox/dedupe record reside in the same database, use a single ACID transaction:

```text
BEGIN DATABASE TRANSACTION
    insert inbox/message key if absent
    if new:
        apply business update
        write result/marker
COMMIT DATABASE TRANSACTION
ACK BROKER MESSAGE
```

Crash before commit: transaction rolls back, broker redelivers. Crash after commit before ACK: broker redelivers, inbox key prevents duplicates. This is the standard pattern for achieving effectively-once semantics for same-database side effects, given proper unique constraints, transaction isolation, and durability.

### 8.2. ACK Before Database Commit

```text
RECEIVE
ACK BROKER
BEGIN DATABASE TRANSACTION
    apply business update
COMMIT
```

If a crash occurs after ACK before commit, the broker may not redeliver the message. Work is lost. Use this order only if another mechanism guarantees work is not lost or semantics allow dropping.

### 8.3. Side Effects Outside the Transaction

If the side effect is an external API, email, or file/object, never assume a database transaction rolls it back. Use target-side idempotency keys, outbox/inbox, sagas, or reconciliation. Document the actual guarantee level and remaining risk windows.

### 8.4. Batch Processing and Offset Commits

For partition-offset brokers, committing offset N may confirm all messages up to N as processed. When processing out-of-order in parallel, committing a higher offset while an earlier message is incomplete can skip the incomplete message after a crash.

For example, a partition has offsets 100, 101, 102. A worker processes 100 slowly while 101 and 102 finish first. Committing 102 while 100 is unfinished may cause restarts to resume from 103 depending on semantics, losing 100. Commit offsets only along contiguous completed ranges or use client/broker mechanisms that preserve ordering.

## 9. Designing Fault Injection for Consumer Crashes

Do not merely kill processes randomly. To exercise each window, place test hooks or fault controllers at stably named boundaries.

Suggested points:

- `after_receive_before_process`
- `during_side_effect_before_commit`
- `after_database_commit_before_ack`
- `before_ack_send`
- `after_ack_send_before_ack_result`
- `after_ack_before_followup_effect` (only when design uses this ordering)
- `after_external_effect_before_local_record`
- `during_outbox_publish_before_mark`
- `after_offset_commit_before_batch_complete`

Each hook should be active only in test environments or when an explicit run ID is present. Use kill switches, auto-release timeouts, and cleanup so consumers are never left paused unexpectedly.

### 9.1. Pre-Fault Baseline

Record:

- Broker/topic/queue/partition and delivery semantics.
- Consumer group, instance ID, concurrency, and ACK/commit config.
- Visibility timeout/session timeout/heartbeat where applicable.
- Retry policy, DLQ policy, and max delivery count.
- Target database/API, transaction boundaries, and idempotency support.
- Queue depth, oldest message age, consumer lag, and processing rate.
- Message/operation ID manifest and initial data state.
- Baseline request success/error, side-effect counts, and latency.

Do not run if unresolved messages or unreconciled backlog remain from a previous test. Without a clean baseline, new test duplicates cannot be separated from leftover data.

### 9.2. Injecting Crashes Per Window

For each run:

1. Generate messages with distinct run ID, message ID, and operation ID.
2. Wait for the consumer to confirm reaching the synchronization point.
3. Controller triggers crash/kill/pause at the exact point.
4. Wait for the broker to detect consumer loss or visibility timeout expiration.
5. Observe redelivery and the new consumer receiving the message.
6. Reconcile side effects by operation ID.
7. Verify the message is eventually ACKed/committed or routed to DLQ per policy.
8. Collect recovery, duplicate, missing, and unresolved metrics.

Do not combine multiple crash windows in initial runs. If a test fails, you must know whether the process stopped before or after commit/ACK. Once individual windows are verified, crashes can be combined with network partitions, database restarts, or broker rebalances.

### 9.3. Crash During Database Side Effect

Place hooks before commit and after commit. If the transaction rolls back, the message must be redelivered and the side effect executed once on retry. If the transaction committed while ACK was unrecorded, redelivery must be deduplicated via inbox/idempotency.

### 9.4. Crash Calling External API

Simulate dropped responses after the target API recorded the request. The consumer cannot know for certain whether the side effect occurred. Tests verify that idempotency keys or status lookups prevent duplicate transactions, and unresolved operations are reconciled.

### 9.5. Crash After ACK

If an implementation ACKs before completing side effects, inject a crash right after ACK to verify the failure mode. If this ordering is intentional by design, another durable handoff mechanism must exist and be tested. Otherwise, the test must catch that the message disappeared while the side effect never occurred.

## 10. Oracle and Result Reconciliation

Tests must use a source of truth independent of consumer logs. A consumer may log “processed” before committing or ACKing; that log does not prove side effects are durable.

### 10.1. Message Manifest

Build a manifest before publishing messages:

| Field | Meaning |
|---|---|
| `run_id` | Test execution run |
| `message_id` | Message identifier in the queue |
| `operation_id` | Logical operation across redeliveries |
| `idempotency_key` | Key preventing duplicate side effects |
| `payload_hash` | Verifies payload integrity |
| `expected_effect` | Expected side effect |
| `expected_count` | Valid side-effect count, typically one |
| `published_at` | Publish timestamp |
| `ack_state` | ACK/offset state if observable |

The manifest must be persisted outside the queue and crashable consumer instances. After the test, reconcile the full manifest against broker state and target systems.

### 10.2. Outcome Classification

| State | Interpretation | Action |
|---|---|---|
| Exact-once effect, message ACKed | Success per contract | PASS |
| No effect, message still queued or redelivered | Incomplete, recoverable | Monitor retries until deadline |
| Duplicate effect, message redelivered | Idempotency/dedupe failed to protect | REGRESSION |
| Message ACKed, no effect | Work lost or premature ACK | REGRESSION |
| Effect exists, ACK uncertain | May redeliver | Reconcile idempotency and broker state |
| Effect unknown due to API timeout | Unknown outcome | UNRESOLVED, query/reconcile |
| Message in DLQ | Exceeded retry policy | Inspect reason, payload, and recovery path |
| Wrong payload/version effect | Broken message/schema/processing contract | REGRESSION |

Do not automatically treat DLQ as successful handling. DLQ is an isolation mechanism for failed messages; it requires alerts, owners, retention, and controlled replay procedures.

### 10.3. Reconciliation

Reconciliation compares the message manifest against actual side effects:

- Published messages with no effect and absent from queue/DLQ.
- Messages delivered multiple times where effects must appear exactly once.
- Effects committed while the broker has not recorded ACK.
- Messages in DLQ whose operations already executed previously.
- Multiple events sharing an operation ID with differing payload hashes.
- Operations remaining pending past deadline.

Reconciliation results must classify missing, duplicate, mismatched, and unresolved items—not merely count database rows.

## 11. Retry, Backoff, Visibility Timeout, and DLQ

Retries are part of recovery, but poorly configured policies can amplify load or get messages stuck.

### 11.1. Visibility Timeout and Message Delivery Leases

For visibility-timeout queues, delivered messages become hidden from other consumers for a set period. If the consumer fails to ACK before timeout, the message may be redelivered. If the timeout is shorter than legitimate side-effect execution time, two consumers may process the same message concurrently.

For session/heartbeat/partition-ownership brokers, redelivery can happen on missed heartbeats, session timeout, or rebalance. Semantics differ; tests must record the exact trigger causing redelivery.

### 11.2. Do Not Arbitrarily Set Timeout Below Valid Workload Duration

Visibility/session timeouts must account for tail processing times, retries, GC pauses, and network delays. Too short causes concurrent duplicates; too long slows recovery after a consumer crash. For long-running tasks, use broker-supported heartbeat/lease extensions, while keeping idempotency since consumers can still lose ownership abruptly.

### 11.3. Backoff and Retry Budget

Use exponential backoff and jitter to prevent multiple consumers from retrying simultaneously. Set max attempts, overall deadlines, and concurrency limits. Configuration errors or invalid payloads should generally not retry repeatedly; route them to DLQ or quarantine per policy.

### 11.4. Dead-Letter Queue

DLQs hold messages exceeding retry policies. Retain original message ID, operation ID, last error, attempt count, timestamps, and consumer version. DLQ replay must check idempotency and prior side-effect state; if the side effect already occurred while ACK was lost, blind replay can cause duplicates.

## 12. Queue Ordering, Partitions, and Concurrent Consumers

Multiple consumers may process messages concurrently. This raises throughput but can make completion order differ from receive order.

For example, aggregate `order-42` has event versions 5 and 6. Consumer A receives version 5 slowly; consumer B processes version 6 first. Without version checks, version 5 can overwrite the newer state.

Safeguards:

- Partition by aggregate key when ordering is required within an aggregate.
- Check version/sequence in the database before updating.
- Use optimistic concurrency or conditional updates.
- Commit contiguous offsets only when earlier messages complete.
- Deduplicate by event/operation ID.
- Treat redelivery and out-of-order arrivals as normal conditions.

Crash testing must include rebalances or worker replacements while messages are in-flight, not only killing a single isolated consumer.

## 13. SLIs/SLOs and Reliability Metrics for Consumers

Consumers may be running and receiving messages without clearing the backlog. Readiness alone does not reflect processing quality.

Useful SLIs:

| Category | Metric | Meaning |
|---|---|---|
| Delivery | Published, delivered, redelivered, ACKed, DLQ count | How are messages moving through the pipeline? |
| Processing | Processing success/error, duration p95/p99 | Do consumers complete work accurately and quickly? |
| Duplicate | Delivery attempts per message, duplicate side-effect count | Does redelivery cause duplicate side effects? |
| Loss | Published/eligible messages with no effect or terminal state | Are messages being lost? |
| Backlog | Queue depth, oldest message age, consumer lag | How long has pending work waited? |
| Retry | Retry count, backoff duration, max attempts | Are retries storming or stuck? |
| Recovery | Time to redelivery, first successful processing, backlog drain | When does the service recover after a crash? |
| Correctness | Missing/duplicate/mismatch/unresolved operations | Are side effects accurate? |

### 13.1. Processing Success Rate

One calculation:

\[
Processing\ Success\ Rate = \frac{Successful\ Logical\ Operations}{Eligible\ Logical\ Operations} \times 100\%
\]

Do not use delivery attempts as the denominator when measuring business outcomes, because one logical operation can be delivered multiple times. Delivery attempt success/failure can be reported separately for transport diagnostics.

### 13.2. Duplicate Rate

\[
Duplicate\ Rate = \frac{Operations\ with\ duplicate\ side\ effects}{Completed\ Logical\ Operations} \times 100\%
\]

For flows with hard invariants such as payments/ledgers, duplicates may need to be 0 within tested scope; never rely solely on average rates.

### 13.3. Message Age and Recovery

Queue depth may decrease while the oldest message remains stuck. Track oldest message age and age percentiles. After a consumer crash, measure time from first impact until the new consumer successfully processes a message, and time until backlog drains to steady bounds.

### 13.4. RTO and RPO in Event Processing

RTO can be measured from consumer failure until processing capability recovers and backlog returns within bounds. RPO relates to messages/events or side effects that may be lost after recovery. Clearly distinguish published, broker-acked, consumer-acked, and effect-committed milestones.

## 14. Crash Window Testing Matrix

| Scenario | Fault Point | Primary Assertion |
|---|---|---|
| Crash after receive | Before side effect | Message redelivers; final effect occurs once |
| Crash inside DB transaction | Before commit | Transaction rolls back; retry succeeds |
| Crash after DB commit | Before broker ACK | Redelivery deduplicated by inbox/idempotency |
| Crash before ACK send | Side effect committed | No duplicates on redelivery |
| ACK response dropped | After sending ACK | System tolerates whether broker recorded ACK or not |
| ACK before effect | After ACK, before side effect | Test detects message loss if no durable handoff exists |
| External API response dropped | Target executed effect | Retry with same idempotency key prevents duplicates |
| Outbox publish then crash | Before marking delivered | Event may resend, yet downstream deduplicates |
| Consumer crash during batch | Non-contiguous offset commit | Incomplete messages are not skipped |
| Rebalance with in-flight message | Consumer loses partition ownership | Old worker does not ACK/commit wrongly; message handled safely |
| Retries exhausted | Repeated processing failures | DLQ carries metadata and alerts properly |
| Concurrent duplicate delivery | Two consumers receive same operation | Unique key/lock/transaction protects invariant |

## 15. Practical Example: Consumer Writing Orders to Database

A topic contains `OrderPaid` events. The consumer must update the order to `PAID` and write a ledger entry. Both mutations reside in the same database.

### 15.1. Contract

- One `operation_id` creates only one ledger entry.
- Order transitions to `PAID` only under a valid version.
- Inbox record and business side effect commit in the same transaction.
- Broker ACK is sent only after database commit.
- If a crash occurs after commit before ACK, redelivery does not create a new ledger entry.

### 15.2. Test Schedule

1. Publish `OrderPaid` with distinct message ID and operation ID.
2. Consumer receives message and opens transaction.
3. Consumer inserts inbox record.
4. Consumer updates order and inserts ledger entry.
5. Test hook halts consumer right before commit; verify transaction left no durable side effects.
6. Restart consumer; broker redelivers; consumer succeeds.
7. Run another iteration, halting consumer right after commit but before ACK.
8. Restart; broker redelivers; inbox unique key identifies duplicate.
9. Verify exactly one ledger entry and valid order version.

### 15.3. Oracle

- One inbox record for the operation under the chosen key.
- One ledger entry with correct amount/currency/reference.
- Order state is `PAID` and version did not regress.
- Broker message eventually ACKed/offset committed.
- Zero unresolved operations after reconciliation.
- Queue age and processing latency return to baseline.

## 16. Practical Example: Consumer Calling Payment API

A consumer receives `CapturePayment` and calls a payment provider. The provider may succeed while the response is lost due to consumer crash or network interruption.

### 16.1. Scenario

1. Create payment operation with a stable idempotency key.
2. Consumer sends request to provider.
3. Test proxy records provider returning success, yet drops response back to consumer.
4. Consumer does not ACK message and process restarts.
5. Broker redelivers message to new consumer.
6. Consumer resends with the same idempotency key.
7. Provider returns existing result or status lookup confirms the prior transaction.
8. Consumer persists result and ACKs message.

### 16.2. Assertions

- Only one payment capture recorded at provider.
- Same idempotency key used on retry.
- Payload hash unchanged across attempts.
- Local payment state converges to provider outcome.
- No message ACKed while payment state remains unresolved.
- If provider lacks idempotency/status lookup, workflow stays unresolved and uses reconciliation/manual review rather than blind retries.

## 17. Common Mistakes

- **ACK before side effect:** can lose work after crash.
- **Side effect then ACK without idempotency:** crash between steps creates duplicates.
- **Treating timeout as rollback:** target system may have committed while response was lost.
- **Using message delivery ID instead of operation ID:** redelivery can generate a new key and break deduplication.
- **Writing dedupe key in a separate transaction from side effect:** crash between steps causes missing effects or duplicates.
- **Relying on broker exactly-once for external APIs:** broker transactions do not span independent systems.
- **Auto-committing offsets before batch completion:** crashes can skip in-progress messages.
- **Overly short visibility timeout:** message redelivered while original consumer is still working.
- **Overly long visibility timeout:** slow recovery after consumer crash.
- **Not checking duplicate side effects:** counting only ACKed messages misses business bugs.
- **Treating DLQ as success:** message isolated, yet business work remains incomplete.
- **Replaying DLQ without reconciliation:** can repeat already-executed side effects.
- **Not testing dropped responses:** misses unknown outcomes on external APIs.
- **Not testing crash after commit:** checks only rollback paths while missing redelivery duplicates.
- **Not persisting an independent manifest:** unable to tell which messages are missing or which side effects duplicated.
- **Not cleaning up test hooks/consumers:** subsequent runs may get stalled or consume stale messages.

## 18. Consumer Crash Testing Procedure

1. **Identify delivery semantics:** broker, ACK/offset, auto-commit, visibility/session timeout, and redelivery policy.
2. **Describe side effects:** target resources, transaction boundaries, operation identity, and idempotency support.
3. **Define crash windows:** before receive, before/during/after effect, before/after ACK, and unknown response.
4. **Create manifest:** run ID, message ID, operation ID, payload hash, and expected effect.
5. **Measure baseline:** queue depth/age, consumer lag, processing latency, side-effect counts, and SLIs.
6. **Place fault hooks:** named synchronization points, timeouts, and kill switches.
7. **Inject crash per window:** stop/pause process at exact point; avoid combining faults initially.
8. **Observe redelivery:** new consumer receives message, attempt count, and partition/visibility state.
9. **Reconcile side effects:** check missing, duplicate, mismatched, and unresolved via independent oracle.
10. **Verify recovery:** final ACK/commit, DLQ, backlog drain, RTO/RPO, and stability window.
11. **Cleanup:** remove hooks, stop workers, delete fixtures, release locks, and verify clean queue.
12. **Report:** timeline, delivery semantics, assertions, evidence, and scope limitations.

Overall flow:

```mermaid
flowchart TD
    A[Publish message and save manifest] --> B[Consumer receives message]
    B --> C[Reach selected crash window]
    C --> D[Inject crash/pause/dropped response]
    D --> E[Broker redelivers or holds ACK state]
    E --> F[New consumer processes/reconciles]
    F --> G[Reconcile side effects by operation ID]
    G --> H{Missing, duplicate, or mismatch?}
    H -->|Yes| I[Regression and investigation]
    H -->|No| J[Check ACK, DLQ, and backlog]
    J --> K[Measure recovery and cleanup]
```

## 19. Evidence and Result Reporting

A reviewable report should retain:

- Broker/queue/topic/partition and delivery semantics.
- Consumer/client version, consumer group, concurrency, and ACK/commit configuration.
- Message ID, operation ID, idempotency key, payload hash, and run ID.
- Crash point, fault ID, timestamps for message receipt, side effect, commit, ACK, and restart.
- Redelivery count, visibility/session timeout, and consumer assignment/rebalance.
- Database transaction/inbox/outbox state or external API idempotency/status results.
- Expected/observed side-effect counts, missing, duplicate, mismatched, and unresolved counts.
- Queue depth, oldest message age, lag, retries, DLQ, and processing latency.
- RTO/recovery time, backlog drain, and pre/post-fault SLIs/SLOs.
- Logs, traces, metrics, manifest, reconciliation output, and cleanup report.
- Clock source, timestamp uncertainty, test hook version, and telemetry limitations.

Distinguish `observed`, `derived`, and `estimated`. For instance, consumer process exit timestamp is observed; time to redelivery is derived from two timestamps; when an external API executed a side effect may only be estimated if the provider lacks reliable event/operation timestamps.

Do not store secrets, payment credentials, or sensitive payloads in artifacts. Use test data, redact logs, and retain correlation IDs sufficient to link messages with side effects.

## 20. Completion Criteria

A consumer crash test passes when:

- Critical crash windows are identified and tested individually.
- Incomplete messages are not lost beyond contract.
- Side effects committed prior to crash are not duplicated upon redelivery.
- ACK/offset is recorded only after durable side effects or equivalent durable handoff.
- Unknown outcomes are preserved and reconciled rather than blindly retried.
- Idempotency/inbox/outbox are verified at exact transaction boundaries.
- External API retries use idempotency or status lookup per contract.
- Batch/partition commits do not skip incomplete messages.
- Retries, visibility timeouts, DLQ, and backoff satisfy recovery policy.
- Queue age, processing success, duplicate rate, and user-facing SLIs return to targets.
- RTO/backlog drain meets thresholds; missing/duplicate operations are reconciled.
- Fault hooks, consumers, and fixtures are cleaned up; no orphaned messages/test states remain.
- Evidence is sufficient to reproduce crash windows and prove outcomes.

Do not conclude a consumer is safe just because the message was eventually ACKed. Verify the side effects are accurate and occurred the right number of times. Do not conclude a message was lost just because the client timed out; the side effect may have committed. Do not conclude exactly-once solely from broker semantics when side effects live outside the broker. When status is uncertain, keep operations unresolved and reconcile via operation ID instead of drawing unsupported conclusions.

Consumer crash before or after recording side effects is a core failure mode of event-processing systems. By clearly splitting crash windows, understanding delivery/ACK semantics, placing idempotency at transaction boundaries, and testing with controlled fault injection, the team can prove messages recover without dropping work or duplicating side effects. Combining queue metrics, data reconciliation, and user-facing SLIs/SLOs assesses real recovery rather than relying merely on process status or ACKed message counts.
