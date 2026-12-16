# Crashing a Consumer at Data Write and Message Acknowledgement

## Lesson Objectives

A message consumer typically executes multiple steps: receiving a message, validating its contents, writing data to a database or target system, and then acknowledging (ACK) the message to the broker. If the consumer crashes between these steps, the broker may redeliver the message after data was already written, or the message may be acknowledged before data is durably persisted. Either scenario can corrupt business outcomes.

Testing must focus on crash windows around the boundary between writing data and acknowledgement (ACK). The goal is to prove that messages are not lost before durable processing, redelivery does not produce duplicate side effects, and the final state can be reconciled after a restart or rebalance.

After this lesson, you can:

- Explain delivery semantics: at-most-once, at-least-once, and the scope limits of exactly-once.
- Draw a timeline from message receipt to data commit and ACK.
- Analyze where a consumer can crash and the consequences of each point.
- Design an idempotent consumer, inbox/deduplication record, and transaction boundary.
- Test crashes before commit, after commit but before ACK, and during ACK.
- Verify redelivery, offset/ack behavior, retries, dead-lettering, and final data.
- Collect evidence tying together message identity, transaction commits, and processing states.

## 1. Core Problem: Writing Data and ACKing Are Two Separate Actions

Consumers typically write results to a data store and then notify the broker that the message has been processed. The database and broker are usually separate systems with distinct transactions and failure domains. Without a supported coordinated protocol, you cannot assume both actions commit simultaneously.

Two common orderings:

1. **Write data then ACK:** if a crash occurs after the database commits but before the broker receives the ACK, the broker may redeliver. The consumer may process the same message again.
2. **ACK then write data:** if the broker receives the ACK but the consumer crashes before the database commits, the message may never be redelivered even though the business result does not exist.

Consequently, operation ordering and redelivery handling determine whether messages are lost or produce duplicate side effects.

### 1.1. Typical Processing Timeline

```mermaid
sequenceDiagram
    autonumber
    participant B as Broker
    participant C as Consumer
    participant D as Database
    B->>C: Deliver message M
    C->>C: Validate and process
    C->>D: Write business data
    D-->>C: Commit success
    C->>B: ACK M
    B-->>C: ACK accepted
```

A crash can happen between any two steps. Tests must determine the state of the message and data at each boundary rather than merely checking that the consumer restarts successfully.

### 1.2. Two Invariants to Protect

- **Do not ACK before durable processing:** if a message is acknowledged, its result must be committed or persisted in a durable mechanism responsible for continuing processing.
- **Redelivery does not create duplicate side effects:** if a message is redelivered, the consumer must recognize the same logical message/operation and return a safe result.

Specific invariants depend on business requirements. Messages building regenerable caches differ from messages creating payments, provisioning permissions, or recording orders.

## 2. Delivery Semantics and the Meaning of ACK

### 2.1. At-most-once

At-most-once prioritizes never processing a message multiple times. The consumer may ACK or commit offsets before processing completes. If it crashes after ACK but before writing data, the message may be lost from the processing flow.

This semantics may be acceptable for certain telemetry or loss-tolerant data, but is unsuitable if every message represents a transaction that must be recorded.

### 2.2. At-least-once

At-least-once keeps un-ACKed messages so the broker can redeliver them. If the consumer finishes writing data and crashes before ACK, the message is redelivered. This reduces message loss risk, but requires an idempotent consumer or durable deduplication.

At-least-once is usually the practical choice for database-writing consumers, but is safe only when duplicates are handled intentionally.

### 2.3. Exactly-once and the Scope of Its Guarantee

Some brokers or frameworks provide transactions, idempotent producers, transactional offsets, or exactly-once processing within a specific boundary. That scope typically depends on the broker, connectors, storage, and configuration.

Do not assume a broker's "exactly-once" automatically covers an external database, HTTP API, email service, or payment provider. If a transaction does not span both the data write location and the ACK/offset, crash windows still exist and must be handled with idempotency, inbox/outbox, or reconciliation.

### 2.4. ACK Does Not Equal Business Success

An ACK usually means the broker can stop delivering that message under broker semantics. An ACK does not by itself prove:

- The database committed the correct data.
- All downstream side effects completed.
- The message was not processed twice in another system.
- The consumer enforced proper business invariants.

Tests must reconcile ACKs/offsets against transactions and business outcomes.

## 3. Critical Crash Windows

Suppose a consumer processes message M and writes a business record to the database. Major failure windows:

| Crash Point | Possible State | Risk | Expected Recovery Behavior |
|---|---|---|---|
| Before receiving message | Not yet processed | None | Broker continues delivering message |
| After receive, before processing | No side effect yet | Message in-flight | Broker redelivers after timeout/rebalance |
| During validation/computation | Data not committed | Consumer stops mid-processing | Redelivery restarts safely |
| After sending write, before knowing commit | Commit outcome unknown | May have committed or rolled back | Query by message/operation ID before rewriting |
| After DB commit, before ACK | Data exists, message un-ACKed | Redelivery and duplicate write | Deduplication returns committed result |
| While sending ACK | Broker may or may not have received it | Consumer unaware of ACK state | Broker/consumer reconcile via redelivery/offset semantics |
| After ACK, before DB commit | Message acknowledged, data missing | Lost message or lost result | Design must prevent this ordering or wrap in covering transaction |
| After ACK and commit | Result completed | Ensure data durability | Do not reprocess outside policy |

Crash tests must place faults at specific boundaries with a mechanism to verify the point was reached before killing the process. Sending random `SIGKILL` signals alone is insufficient to prove the exact crash window was reproduced.

## 4. Why Crashing After Commit Before ACK Causes Duplicates

Suppose a consumer executes:

1. Receives message with ID `M-42`.
2. Writes an order to the database.
3. Database commits successfully.
4. Consumer crashes before sending ACK.

Because the broker never received an ACK, after the visibility timeout, session recovery, or consumer restart, the broker redelivers `M-42`. If the consumer simply performs a new `INSERT`, a second order may be created.

### 4.1. What Must Be Persisted Durably?

The consumer needs a stable identifier for the logical message or operation. Broker message ID, event ID, or business operation ID can be used. Do not use a delivery attempt ID as the deduplication key, because each redelivery may receive a new attempt ID.

### 4.2. Idempotent Processing

An idempotent consumer can receive the same message multiple times while keeping the final business outcome identical to single processing. Common implementations:

- Unique constraint on message/event ID.
- Inbox table persisting processed messages in the same transaction as the business write.
- Upsert or conditional update based on operation ID/version.
- Idempotency key stored in a durable store.
- Transactional consumer API if broker and storage share a transaction.

Checking "message already seen" in memory alone is insufficient across process restarts. Deduplication state must survive crashes and have retention matching the redelivery window.

## 5. Inbox Pattern and Transaction Boundaries

The inbox pattern records received/processed messages in the same transaction as business data. On redelivery, the consumer checks the inbox and skips repeating committed side effects.

### 5.1. Illustrative Table Model

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    result_ref VARCHAR(200),
    PRIMARY KEY (consumer_name, message_id)
);

CREATE TABLE orders (
    order_id VARCHAR(100) PRIMARY KEY,
    source_message_id VARCHAR(200) NOT NULL UNIQUE,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

Table names and data types are illustrative only. The deduplication key often needs to include the consumer or handler identity if the same message is validly processed by multiple distinct consumers.

### 5.2. Processing Within a Single Transaction

```text
BEGIN TRANSACTION

  try INSERT processed_messages(consumer_name, message_id, ...)

  if unique conflict:
      read existing result_ref
      COMMIT or end transaction without new side effect
      return ALREADY_PROCESSED

  apply business data change
  store result reference

COMMIT

ACK message to broker
```

Crucially, the inbox record and business write must commit atomically within the same database transaction. If the inbox commits first and the business write fails, redelivery may be skipped even though the business operation never completed. If the business write commits first and the inbox fails, redelivery may repeat the side effect.

### 5.3. Handling Unique Conflicts

When a message is redelivered, inserting into the inbox may encounter a unique conflict. The consumer must distinguish conflicts due to an already-processed message from other database errors. If already processed, send ACK per contract without re-executing the side effect.

Do not catch every SQL error and treat it as a duplicate. Handle only the exact constraint/key designed for deduplication.

### 5.4. Side Effects Outside the Transaction

If the consumer writes to the database and then calls an HTTP API, sends an email, or emits another message, the database transaction does not cover the external side effect. Crashing after the external call succeeds but before saving the result can still produce duplicates on retry.

Solutions may include:

- External APIs supporting idempotency keys.
- Transactional outbox to emit events after commit.
- Sagas/compensation for multi-step workflows.
- Reconciliation with the target system.

Do not claim an inbox alone delivers exactly-once guarantees for all distributed side effects.

## 6. ACK, Offsets, and Visibility Timeouts by Broker Type

Brokers implement different acknowledgement models. Tests must use the exact semantics of the deployed product.

### 6.1. Queues with Per-Message ACK

In queues supporting ACK/NACK, messages remain in-flight until ACKed or until the visibility/lease timeout expires. If the consumer crashes, the broker can return the message to the queue.

Verify:

- ACK is sent only after the business transaction commits.
- Un-ACKed messages are redelivered after a crash.
- Visibility timeout is long enough or extended during long processing.
- NACK/requeue does not trigger infinite loops.
- Dead-letter policies trigger when messages fail permanently.

### 6.2. Log-Based Brokers with Offsets

In partition/offset-based brokers, consumers may commit offsets in batches or per record. If an offset is committed past a message not yet durably written, that message may be skipped after a restart.

Verify:

- Offsets only advance to positions with durably processed results.
- Parallel processing does not commit offsets past incomplete records.
- Rebalances do not lose in-flight state.
- Consumer restart resumes from the appropriate offset.
- Duplicates after DB commit but before offset commit are deduplicated.

### 6.3. Manual ACK vs. Auto-Commit

Auto-commit simplifies operations but does not automatically ensure offsets reflect DB transactions. If an offset commits on a timer while processing is incomplete, a crash can lose unwritten messages.

For critical data writes, use manual acknowledgement/offset control or an integration pattern with explicit transactions. Read broker and client library documentation to understand exact commit timing.

### 6.4. Batch Processing

If a consumer receives a batch of messages, crashing mid-batch can leave part committed and the rest unprocessed. Determine:

- Whether ACKs/offsets commit per message or for the whole batch.
- Whether the entire batch replays or only unprocessed parts.
- Whether deduplication works per message.
- How ordering and inter-message dependencies are preserved.

Tests must verify partial batch commits and redelivery, not just fully successful batches.

## 7. Designing Reproducible Crash Injection

A reliable crash scenario requires deterministic stopping points, observable markers, and a way to capture state after the process stops.

### 7.1. Useful Failpoints

Place test hooks or failpoints at boundaries:

1. After message receipt and ID extraction.
2. After validation but before transaction.
3. After sending the write command but before knowing commit outcome.
4. Immediately after database commit.
5. After commit but before calling ACK.
6. After sending ACK but before receiving ACK confirmation (if the API responds).
7. After ACK completion.

Failpoints must be enabled only in test environments and guarded so they cannot trigger accidentally in production.

### 7.2. Distinguishing Crashes from Exceptions

Exceptions typically allow `finally`, `close()`, and shutdown hooks to run. Process kills or node losses terminate immediately without running cleanup. Test both:

- Inject exceptions to verify error handling and cleanup.
- Kill the process at failpoints to verify durability, broker redelivery, and recovery after real crashes.

Do not use graceful shutdown as a proxy for an abrupt crash.

### 7.3. Confirming the Failpoint Was Reached

Before killing, emit a marker to the test controller or event log: `message_received`, `db_commit_confirmed`, `before_ack`. The controller sends the kill signal only after receiving the marker matching `run_id` and `message_id`.

If the marker cannot be confirmed, mark the run invalid/inconclusive rather than claiming the crash window was tested.

## 8. Crash and Redelivery Testing Matrix

| Scenario | Stopping Point | Expected Broker Behavior | Data Check |
|---|---|---|---|
| Crash before receive | Prior to delivery | Message still delivered | No side effects |
| Crash after receive | After received marker | Redelivery after timeout/rebalance | No partial writes |
| Crash before DB commit | After processing, before commit | Redelivery | Only one result after reprocessing |
| DB transaction rollback | Mid-transaction | Redelivery or retry per policy | No partial writes |
| Crash right after DB commit | After commit confirmed | Redelivery if un-ACKed | Inbox/unique key prevents duplicate |
| Crash before ACK | After commit, before ACK call | Redelivery | One business result, one logical effect |
| ACK outcome unknown | After sending ACK, before knowing result | May ACK or redeliver per broker | Duplicates handled safely |
| Crash after ACK | After ACK confirmed | No redelivery in normal flow | Data committed and durable |
| Rebalance during processing | While message is in-flight | Message may be reassigned to another consumer | Deduplication and ownership safe |
| Batch crash | Mid-batch | Uncommitted portion replayed per semantics | Every message has one valid outcome |
| Poison message | Non-retryable error | Retry limit then DLQ/quarantine | Does not block partition/queue indefinitely |
| DB unavailable | Before or during write | No ACK until committed | Message retried after recovery |

## 9. Procedure for Running a Crash Test

### 9.1. Preparation

1. Select an isolated test consumer, topic/queue, and database.
2. Generate unique message IDs and reconcilable payloads.
3. Record baseline consumer lag, delivery count, DB state, and goodput.
4. Identify broker and client ACK/offset semantics and configuration.
5. Enable the specific failpoint and verify it applies only to the test run.
6. Prepare mechanisms to restart the consumer, monitor redelivery, and stop the run.

### 9.2. Executing Crash After Commit Before ACK

1. Publish message M with a unique `message_id`.
2. Wait for the consumer to confirm receipt of M.
3. Wait for the marker confirming the business transaction committed.
4. Pause the consumer at the failpoint before ACK.
5. Kill the process abruptly.
6. Verify the broker has not received an ACK/offset commit per semantics.
7. Start a new consumer instance.
8. Verify M is redelivered or recovered per broker mechanism.
9. Verify the inbox/unique constraint recognizes M as already processed.
10. Verify the consumer creates no second business record/side effect.
11. Wait for the consumer to ACK the redelivery per policy.
12. Reconcile data, broker state, and consumer lag.

### 9.3. Executing Crash Before Commit

1. Publish message M and wait for the `message_received` marker.
2. Stop the consumer after processing starts but before commit.
3. Verify the transaction rolled back or no durable record exists.
4. Restart the consumer and confirm the message is redelivered.
5. Verify reprocessing produces exactly one outcome.

### 9.4. Executing Unknown ACK Outcome

1. Allow the consumer to commit data.
2. Allow ACK transmission, but interrupt the response path/connection at the designated point.
3. Verify the consumer does not assume ACK failed or succeeded when status is unknown.
4. Observe whether the broker redelivers or keeps the message ACKed.
5. If redelivered, deduplication must prevent duplicates.
6. If not redelivered, committed data must exist and be traceable.

## 10. Verifying Data and Side Effects

Do not merely count how many times the consumer logged "processed". Reconcile against authoritative data sources.

### 10.1. Basic Assertions

- Exactly one business result exists per message ID/operation ID.
- An inbox/dedup record exists whenever the business write committed.
- No partial transactions remain after a pre-commit crash.
- ACKs/offsets advance only after durable results per contract.
- Redelivery counts match the crash window.
- The consumer drains backlog after recovery.
- No message disappears from the broker without a valid outcome.

### 10.2. Multi-Step Side Effects

If the consumer updates the database and then emits a downstream event, verify the event is logically emitted once. A transactional outbox can write business data and an outbox row in the same transaction; the publisher emits events and downstream consumers also need idempotency.

If the consumer calls an external API, pass an idempotency key to the external API if supported. Otherwise, reconciliation is required to resolve unknown states after a crash.

### 10.3. Business Invariants

For an order-creating consumer, for example:

- Total orders for `source_message_id` equals one.
- Total amount and line items match the validated payload.
- Inventory reservations are not created twice.
- The `OrderCreated` event has one logical identity.
- Order state does not regress after redelivery.

For payment consumers, reconcile transaction ID, idempotency key, and ledger; do not check only a single order row.

## 11. Retries, Backoff, DLQs, and Poison Messages

Crashes can cause repeated message redelivery. Distinguish retries for transient faults from unprocessable data errors.

### 11.1. Transient Retries

Database unavailability or network resets can be retried with limits and backoff. Consumers should not hold messages in-flight indefinitely if the broker enforces visibility timeouts; extend leases if supported and handle lease expiration properly.

### 11.2. Poison Messages

Messages with invalid schemas or invariant violations may fail continuously. Implement retry limits, quarantine, or a dead-letter queue (DLQ) with failure reasons and metadata for investigation. Do not let one poison message block an entire partition/queue if it can be safely isolated.

### 11.3. A DLQ Is Not a Place to Forget Data

Monitor DLQ depth, age, reason, and owner. Redrive procedures must preserve message identity or create a linked new operation, avoiding clearing deduplication markers in ways that re-trigger side effects uncontrollably.

### 11.4. Retry Amplification

When the database is slow, rapid consumer retries can overload the backend further. Use backoff, jitter, concurrency limits, pause/resume, or circuit breakers as supported by the broker. Track retry rate alongside DB latency and consumer lag.

## 12. Rebalances, Leases, and Shutdowns

In consumer groups, rebalances can occur on instance death, heartbeat timeout, deployments, or partition assignment changes. In-flight messages may be reassigned to another consumer.

Verify:

- The consumer stops fetching new messages when shutdown starts.
- In-flight processing drains within the allowed window or redelivers safely.
- Offsets/ACKs do not commit past incomplete work.
- The new consumer can process reassigned messages.
- Two consumers do not create duplicate side effects during ownership handoff.
- Session timeout, heartbeat, and processing duration are compatible.

Graceful shutdown tests and abrupt crash tests are distinct cases. Graceful shutdown attempts to complete or yield in-flight work; crash tests verify broker and storage recovery when cleanup never runs.

## 13. Measuring Consumer SLIs/SLOs and Goodput

A consumer may exhibit high throughput while processing duplicates, or low consumer lag due to premature ACKs even though data is lost. Therefore, never rely on a single metric to judge reliability.

Track:

- **Goodput:** number of logical messages processed accurately with valid outcomes.
- **Delivery/attempt count:** how many times the broker delivered messages, separate from logical message count.
- **Duplicate suppression rate:** how often deduplication caught already-processed redeliveries.
- **Consumer lag/backlog:** unprocessed messages and age of the oldest message.
- **Processing latency:** time from receipt to data commit.
- **ACK/offset latency:** time from commit to acknowledgement.
- **Retry/DLQ rate:** messages retried or moved to quarantine.
- **Data integrity:** duplicates, missing results, partial writes, and invariant violations.
- **Recovery time:** time until the consumer stabilizes after restart and backlog reaches target levels.

Business SLIs should be computed per logical message or operation, not counting every delivery attempt as distinct work.

### 13.1. Reference Passing Criteria

- Zero lost messages when the consumer crashes before commit.
- Zero duplicate business side effects when crashing after commit before ACK.
- ACKs/offsets never advance past uncommitted data.
- Messages are redelivered per broker semantics.
- Consumer recovers and drains backlog within target.
- Retries/DLQ remain within defined thresholds.
- Goodput and latency return to baseline after recovery.

Specific thresholds must come from real SLOs and workloads.

## 14. Evidence to Collect

Each run must correlate broker, consumer, and database milestones using shared identifiers.

### 14.1. Identifiers

- `run_id`: test run identifier.
- `message_id` or `event_id`: message identifier stable across redeliveries.
- `operation_id`: logical business operation identifier.
- `delivery_attempt`: broker delivery attempt count if available.
- `consumer_instance_id`: instance handling each attempt.
- `transaction_id` or commit marker: data transaction reference.
- `partition` and `offset` or queue/delivery tag per broker.

Do not use delivery tags/attempt IDs as message identity because they can change between deliveries.

### 14.2. Timestamps

Record milestones:

- Message published.
- Message delivered/received.
- Processing started.
- Database transaction started.
- Database commit confirmed.
- ACK/offset commit requested.
- ACK/offset commit confirmed if provided by broker/client.
- Consumer crash/restart.
- Redelivery received.
- Final processing completed.

Record timezone and clock source. Use a monotonic clock to measure durations within a single process; use synchronized timestamps to correlate across broker, consumer, and database.

### 14.3. Artifacts

Preserve:

- Test configuration and failpoint location.
- Broker configuration/version and ACK/offset mode.
- Consumer build/version and database schema version.
- Consumer logs, broker metrics, and DB query/transaction evidence.
- Inbox/dedup records and business results.
- Consumer lag, retry, DLQ, and goodput charts.
- Crash/restart timeline and reconciliation results.

Do not log unnecessary secrets, tokens, or sensitive payloads in artifacts.

## 15. Example YAML Test Plan

```yaml
experiment:
  id: CONSUMER-CRASH-004
  run_id: RUN-20261210-004
  environment: isolated-reliability-test
  consumer: order-event-consumer
  broker: test-broker
  database: orders_test
message:
  message_id: evt-order-00042
  operation_id: op-order-00042
  expected_business_effects: 1
crash_window:
  failpoint: after_db_commit_before_ack
  require_commit_marker: true
  kill_mode: abrupt_process_termination
expected:
  redelivery: true
  duplicate_business_effects: 0
  inbox_record_count: 1
  final_message_state: acknowledged
  data_integrity: PASS
evidence:
  - broker_delivery_timeline
  - consumer_crash_and_restart_logs
  - database_commit_reference
  - inbox_record
  - business_result_query
  - consumer_lag_and_goodput
```

This is an illustrative configuration. Some brokers may not provide separate ACK confirmations or may have different transaction semantics. Adjust expected redelivery to match the verified broker/client contract.

## 16. Example Reconciliation Results

| Assertion | Expected Result After Crash Post-Commit Pre-ACK |
|---|---|
| Broker delivery | Message redelivered or status determined per ACK semantics |
| Database business row | One row per logical operation |
| Inbox/dedup row | One record per consumer + message ID |
| Duplicate side effects | 0 |
| Final ACK/offset | Advances only after durable result |
| Consumer lag | Rises during crash window then drops after restart |
| Goodput | Returns to baseline after backlog drains |
| Data invariant | PASS |

If the broker does not redeliver because the ACK was already received before the client crashed, the test can still pass provided the database commit is durable and the message was processed accurately. Base conclusions on broker evidence rather than assuming every crash causes redelivery.

## 17. Common Pitfalls

- **ACKing before committing data:** crashes lose messages even though business work never finished.
- **Writing data then ACKing without deduplication:** crashing between steps produces duplicates on redelivery.
- **Using an in-memory set for deduplication:** restarts wipe the record of processed messages.
- **Using attempt ID as idempotency key:** every redelivery may be treated as a new operation.
- **Committing offsets on a timer uncoupled from processing:** offsets can advance past unwritten records.
- **Assuming broker exactly-once covers external databases:** actual transaction boundaries may exclude the database.
- **Testing only graceful shutdown:** misses abrupt crashes where cleanup never runs.
- **Killing processes without failpoint markers:** fails to prove the crash happened at the intended moment.
- **Catching every unique violation as a duplicate:** can mask other data errors.
- **Not checking external side effects:** emails, payments, or API calls may repeat even when DB rows do not duplicate.
- **Not testing partial batches:** misses cases where part of a batch committed.
- **Not measuring backlog after restart:** the consumer may come back up yet fail to keep pace with load.
- **Not checking DLQ/redrive:** failed messages get forgotten or replayed uncontrollably.

## 18. Completion Checklist

- [ ] Broker/client delivery semantics and ACK/offset behavior identified.
- [ ] Crash windows mapped from receive through commit and ACK.
- [ ] No ACK/offset commit occurs before durable results per contract.
- [ ] Message ID/operation ID remains stable across redeliveries.
- [ ] Inbox/dedup state is persisted durably and atomically with business writes where appropriate.
- [ ] Duplicate side effects prevented at both database and external API boundaries.
- [ ] Tested crashes before commit, after commit before ACK, and with unknown ACK outcomes.
- [ ] Tested exceptions, abrupt kills, restarts, and consumer rebalances separately.
- [ ] Verified partial batches, retries, visibility timeouts, and DLQs.
- [ ] Reconciled broker state, offsets, inbox records, and business data.
- [ ] Goodput, consumer lag, retries, and recovery time met targets.
- [ ] Evidence correlates run ID, message ID, transaction, and consumer instance.
- [ ] Zero lost messages or duplicate side effects outside policy.

Crashing a consumer at data write and message acknowledgement presents two opposing risks: ACKing too early can lose uncommitted work; ACKing too late can cause broker redelivery after data has committed. Testing reproducible crash windows alongside transaction boundaries, inbox/idempotency, and broker-to-database reconciliation proves that messages are processed durably and safely across restarts, retries, and rebalances.
