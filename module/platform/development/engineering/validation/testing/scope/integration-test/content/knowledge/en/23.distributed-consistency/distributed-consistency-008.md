# Restarting or Replaying Interrupted Work

## 1. Why Restart Is Not Simply Running Again from the Beginning

An order-processing system receives events from Kafka, updates PostgreSQL, and calls a shipping service. The consumer receives `ShipmentRequested`, records a reservation in the database, and sends an HTTP request to create the shipment. The provider creates the shipment, yet the process crashes before saving the provider reference and committing the Kafka offset. When the consumer restarts, Kafka redelivers the event. If the code sends a new request with a fresh idempotency key, the customer can end up with two shipments for the same order.

Another scenario: a batch job processed 9,000 records in a large file and stopped at the next record. Rerunning from the start may insert duplicate data, send a second email, or overwrite newer results with older data. Resuming from the wrong checkpoint may skip uncommitted records.

Therefore, **restart, resume, and replay have distinct semantics**. The system must know how far work progressed, which side effects committed, what is safe to repeat, and what must be reconciled before continuing.

The lesson **“Restarting or Replaying Interrupted Work”** belongs to the **Distributed Consistency** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The module teaches integration testing of real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, and transactions to build stable CI suites.

### After This Lesson, Learners Will Be Able To

1. Distinguish restart, resume, retry, replay, redrive, and rebuild.
2. Identify crash windows between database commits, message acknowledgments, and external side effects.
3. Design durable checkpoints, inbox/outbox tables, idempotency keys, and version guards.
4. Recover Kafka consumers from committed offsets without dropping or duplicating business effects.
5. Replay a bounded range of events safely without disrupting production consumer groups.
6. Rebuild read models from event history or snapshots with safe cutovers.
7. Test crashes and restarts using PostgreSQL and Kafka Testcontainers.
8. Establish recovery runbooks, metrics, and CI scenarios with clear deadlines.

## 2. Distinguishing Restart, Resume, Retry, Replay, Redrive, and Rebuild

These terms are often used interchangeably, yet they describe different actions:

| Term | Meaning | Example |
| --- | --- | --- |
| **Restart** | Bring a stopped process/container/service back up | Kubernetes recreates a consumer pod |
| **Resume** | Continue work from a persisted checkpoint | Batch job continues from last committed cursor |
| **Retry** | Re-attempt a failed operation | Resend an HTTP request after a 503 |
| **Replay** | Re-read and reprocess already-existing records | Read Kafka events from an older offset to rebuild a projection |
| **Redrive** | Move failed/DLT messages back into processing | Route dead-letter events back to a retry topic |
| **Rebuild** | Reconstruct derived state from source/history | Build a new projection from an event log |

Restart merely restores the process. By itself, it does not know where work should continue. Resume requires an accurate checkpoint. Retry requires knowing whether the operation is safe to repeat. Replay intentionally re-runs already-processed events, requiring side-effect suppression/protection. Rebuild typically populates a fresh projection before shifting traffic once caught up to the source.

### One Question You Must Answer Before Restarting

**If the exact operation that was interrupted runs again, what can happen the second time?**

- Does the database insert have a unique key?
- Does the Kafka event carry a stable event ID?
- Does the external provider support idempotency keys or lookup-by-reference?
- Was an email/SMS/payment already sent or captured?
- Was the checkpoint committed atomically with the side effect, or before/after it?
- Can you distinguish an operation that never ran from one that ran before the response dropped?

If you cannot answer these, restarting can duplicate or lose data. “The process is back up” is not proof that the workflow recovered safely.

## 3. Crash Windows: Failures Occurring Between Two Non-Atomic Steps

Distributed workflows span multiple systems, each with its own transaction. The gaps between commits are what recovery must handle.

### 3.1. Database Commit Before Message Offset Commit

~~~text
1. Kafka delivers event E-10.
2. Consumer updates projection in PostgreSQL.
3. PostgreSQL COMMIT succeeds.
4. Process crashes before committing Kafka offset.
5. Consumer restarts, Kafka redelivers E-10.
~~~

This is normal redelivery under at-least-once semantics. If the consumer is not idempotent, the projection gets updated twice. With an inbox marker in the same transaction as the projection, redelivery becomes a no-op.

### 3.2. Offset Commit Before Database Write

~~~text
1. Kafka delivers event E-10.
2. Consumer commits the next offset.
3. PostgreSQL write fails.
4. Process restarts at the committed offset.
5. E-10 is never redelivered automatically.
~~~

This is a **lost business effect** window. For DB-writing consumers, offsets must not be acknowledged as complete before the local transaction commits unless a separate, proven recovery protocol is in place.

### 3.3. Provider Completes Yet Response Is Lost

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Provider
    participant DB as PostgreSQL
    C->>P: POST create shipment, key=K
    P->>P: Commit shipment S-100
    P--xC: Response timeout/lost
    Note over C: Unaware provider created shipment
    C->>DB: Provider reference not yet saved
    Note over C,DB: Process restarts, event is redelivered
~~~

The consumer cannot infer from a timeout that the provider did nothing. Retrying with a new key can create a second shipment. Use a stable idempotency key, query status by reference, or reconcile before resending.

### 3.4. Publisher Sends to Kafka Successfully Yet Does Not Mark Outbox

~~~text
1. Outbox row E-10 is pending.
2. Publisher sends E-10, Kafka ACKs.
3. Process crashes before UPDATE outbox SET published_at.
4. Publisher restarts, E-10 is still pending.
5. E-10 is sent again.
~~~

Outbox prevents losing publish intent, though publishers can emit duplicates. Consumers must deduplicate by event ID; publishers must never generate a fresh event ID when retrying the same outbox row.

## 4. Recovery Principles: Durable Progress and Idempotent Effects

A reliable recovery process typically needs four elements:

1. **Durable input:** work items survive process death (Kafka log, outbox, file/object storage, job table).
2. **Durable progress:** checkpoints/offsets/versions are persisted durably with clear meaning.
3. **Idempotent side effects:** rerunning the same logical operation does not produce a second business effect.
4. **Reconciliation:** ability to detect and resolve unknown external outcomes.

~~~mermaid
flowchart TD
    IN["Durable input"] --> READ["Read next unit of work"]
    READ --> APPLY["Apply idempotent effect"]
    APPLY --> COMMIT["Commit local state + checkpoint"]
    COMMIT --> NEXT["Continue"]
    APPLY -->|"Crash/failure"| REC["Restart / recovery"]
    REC --> READ
    REC --> CHECK["Reconcile unknown external outcome"]
    CHECK --> APPLY
~~~

The safe sequence is usually: process input, commit business effects alongside the inbox/checkpoint in a local transaction, then acknowledge input per the transport's mechanism. Whenever two steps cannot be atomic, design for redelivery and make side effects idempotent.

### Not Every Task Can Be Rerun Verbatim

- Recomputing a projection from immutable events is typically replayable.
- Deducting stock or writing ledger entries requires deduplication and versions/sequences.
- Sending email cannot be “undone”; requires idempotency/provider references or replay suppression.
- Calling a payment provider requires checking transaction status before capturing again.
- Sending commands to another service requires stable command IDs and a receiving-side inbox.

## 5. Checkpoints: Persisting Progress at Recoverable Boundaries

A checkpoint is a durable marker showing how far work progressed. It may be a Kafka committed offset, a database cursor, a batch execution context, a sequence number, or a snapshot watermark.

### 5.1. Checkpoints Must State Their Exact Scope

A good checkpoint answers:

- Which job, partition, tenant, file, or aggregate does it belong to?
- Does it point to **the next unit to process** or **the last committed unit**?
- Which business effect was committed before recording the checkpoint?
- Does the checkpoint carry a version/schema?
- If job config changes, is the old checkpoint still compatible?
- Who is authorized to reset or replay checkpoints?

Example:

~~~json
{
  "jobName": "daily-order-export",
  "runId": "run-2026-12-12-01",
  "source": "orders",
  "lastCommittedOrderId": "O-9000",
  "checkpointVersion": 2,
  "updatedAt": "2026-12-12T03:00:00Z"
}
~~~

This is illustrative metadata. When using an ID as a cursor, the next query needs stable ordering and an explicit predicate such as `WHERE id > :lastId ORDER BY id`. Never use SQL `OFFSET` over a mutating dataset as a durable checkpoint because inserts/deletes cause skipped or duplicated records.

### 5.2. Checkpoints and Business Writes Should Share a Transaction in the Same DB

When a job updates data and checkpoints in the same PostgreSQL database, commit both together:

~~~sql
BEGIN;

UPDATE imported_orders
SET status = 'APPLIED'
WHERE source_id = :sourceId;

UPDATE job_checkpoint
SET last_committed_id = :sourceId,
    updated_at = now()
WHERE job_name = :jobName;

COMMIT;
~~~

If the process crashes before `COMMIT`, both the business update and checkpoint roll back. Once committed, both persist. However, if the business effect lives in another database or external provider, a local transaction cannot cover it; inbox/outbox/idempotency or a Saga is required.

### 5.3. Chunk Processing

Batch jobs commonly split input into chunks:

~~~text
Read records 1..100
  -> validate
  -> write business rows
  -> write checkpoint=100
  -> COMMIT

Read records 101..200
  -> process fails at record 157
  -> ROLLBACK chunk
  -> restart from checkpoint=100
~~~

Chunk transactions bound replay scope. If any side effect occurs outside the DB transaction (emails, HTTP calls), rolling back the chunk does not undo those side effects; use outboxes or idempotency for them.

## 6. Kafka Consumer Restarts: Offsets Track Group Progress, Not Business Truth

Kafka stores committed offsets per consumer group and partition. On restart with the same group ID, the consumer resumes from the committed offset per policy. Key points:

- An offset is the next position to read in a partition; a committed offset typically indicates the next record.
- Consumer polls may fetch uncommitted records; restarts redeliver from the last committed offset.
- `enable.auto.commit=true` can commit on an independent timer decoupled from DB transactions, risking lost business effects under misconfiguration.
- `enable.auto.commit=false` lets the listener/container manage acknowledgments, though it does not merge DB and Kafka offsets into one transaction.
- `auto.offset.reset=earliest` applies only when a group lacks a valid committed offset (or the offset expired off the log); it does not rewind a group that already has offsets.
- Using a new group ID for replay creates an independent consumer cursor without touching the production consumer's offsets.
- Rebalances can reassign partitions and redeliver in-flight events.

### Common Spring Kafka Settings for DB Consumers

~~~properties
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.listener.ack-mode=record
spring.kafka.consumer.auto-offset-reset=earliest
spring.kafka.consumer.properties.max.poll.records=100
~~~

This is a starting point, not universally optimal for every workload. `ack-mode=record` follows Spring Kafka version and container semantics; verify commits happen after the listener finishes processing. If a listener hands work off asynchronously and returns immediately, the container may commit offsets while workers are still running—requiring explicit async ack coordination, partition pause/resume, and ordering design.

## 7. Inbox Pattern: Preventing Duplicates After Restart

DB consumers typically use an inbox/processed-events table with a unique key. Insert the marker and business update in **the same transaction**:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Processing example:

~~~java
@Transactional
public void apply(OrderEvent event) {
    int inserted = jdbc.update(
        """
        INSERT INTO processed_events(consumer_name, event_id)
        VALUES ('order-projection', ?)
        ON CONFLICT (consumer_name, event_id) DO NOTHING
        """,
        event.eventId()
    );

    if (inserted == 0) {
        return; // Event already applied in a previous transaction.
    }

    projectionRepository.apply(event);
}
~~~

If the projection write fails, the transaction rolls back the inbox marker too. If the commit succeeds and the consumer crashes before committing its offset, Kafka redelivers the event; the unique key makes the retry a no-op. This is at-least-once delivery with idempotent local effects, not end-to-end exactly-once across all systems.

### Inbox Keys Must Be Scoped Properly

If multiple consumers process an event, the key is typically `(consumer_name, event_id)` rather than a global event ID alone. When an event feeds distinct projections, each consumer tracks its own processed state. Inbox retention must exceed the promised event replay/retention window; purging markers prematurely causes historical replays to create duplicate effects.

## 8. Outbox Publisher Restarts: Resending the Same Event ID

The outbox preserves the event ID and payload in the source database. Publishers read pending rows, send to Kafka with the right key, and mark published. On a crash between broker ACK and updating the published marker, the publisher resends **the same event ID**.

~~~mermaid
sequenceDiagram
    participant DB as Outbox DB
    participant P as Publisher
    participant K as Kafka
    P->>DB: Read pending row E-10
    P->>K: Publish E-10
    K-->>P: ACK
    Note over P: Crash before mark published
    P->>DB: Restart, E-10 still pending
    P->>K: Publish E-10 again
    K-->>P: ACK
    P->>DB: Mark E-10 published
~~~

Consumer dedup handles duplicates. Publishers need:

- Stable event IDs; never mint a new ID when resending the same row.
- Claims/leases to avoid multiple workers unintentionally sending the same row.
- Retries/backoff and timeouts.
- Never marking published before receiving broker ACK.
- Metrics on pending age, retry counts, and expired claims.
- Per-aggregate ordering policies when newer versions must not precede older ones.

## 9. Consumer Restarts: Reprocessing Records Without Duplicating Business Effects

For DB consumers, a standard recovery path is:

1. Consumer receives record and opens a PostgreSQL transaction.
2. Inserts inbox marker keyed by `(consumer_name, event_id)`.
3. Applies the business effect/projection.
4. Commits PostgreSQL.
5. Listener returns normally; container commits Kafka offset per policy.
6. If the process crashes between steps 4 and 5, the record is redelivered; the inbox marker turns the second run into a no-op.

### 9.1. Distinguishing Three Crash Locations

| Crash point | DB state | Kafka offset | Outcome on restart |
| --- | --- | --- | --- |
| Before DB commit | Transaction rolled back | Uncommitted | Event redelivered and processed normally |
| After DB commit, before offset commit | Business effect present | Uncommitted | Event redelivered; inbox deduplicates |
| After offset commit | Business effect committed | Committed | Consumer advances to next record |

If code commits the offset before DB, a crash in between loses the event. If code commits DB before the offset, duplicates are possible and handled via idempotency. For DB side effects, **at-least-once + idempotent transactions** is usually the safer choice.

### 9.2. Listener Must Wait for the Local Transaction to Finish

~~~java
@Component
class InvoiceEventListener {

    private final ObjectMapper json;
    private final InvoiceProjectionService projection;

    InvoiceEventListener(
            ObjectMapper json,
            InvoiceProjectionService projection) {
        this.json = json;
        this.projection = projection;
    }

    @KafkaListener(
        id = "invoice-projection",
        topics = "invoice.events",
        groupId = "invoice-read-model"
    )
    public void onRecord(ConsumerRecord<String, String> record)
            throws JsonProcessingException {
        InvoiceEvent event = json.readValue(
            record.value(), InvoiceEvent.class
        );

        projection.apply(event); // Transaction finishes before returning.
    }
}
~~~

Never hand work off to a thread pool and return right away if the container will treat the listener as finished. If asynchronous processing is necessary, implement explicit ack coordination, partition pause/resume, backpressure, and rebalance handling—do not simply call `CompletableFuture.runAsync` and hope ordering holds.

## 10. Controlled Kafka Replay

Replay is needed when a read model had a bug requiring rebuild, a consumer failed over a window, a new downstream service needs history, a projection schema changed, or an operational incident requires reprocessing a bounded range.

### 10.1. Do Not Reflexively Reset Production Consumer Groups

| Approach | Blast radius | When appropriate |
| --- | --- | --- |
| Create a new replay consumer group | Independent offsets; production consumers untouched | Rebuilding projections or data analysis |
| Reset existing group's offsets | Production consumers re-read records | Only with runbooks, maintenance windows, and idempotency |
| Copy range to a replay topic | Isolated replay stream with source metadata | Audited and rate-limited redrives |
| Reprocess DLT | Only selected failed records | After root cause is fixed |
| Rebuild into a new projection | Separates live data from rebuilt data | Schema changes or safe cutovers |

**Prefer a separate replay group** when re-reading history. Resetting an active production group's offsets can force peer consumers in that group to re-read records and risk duplicate side effects.

### 10.2. Offset Reset Is Not the Same as Seek

- `auto.offset.reset=earliest` applies only when a group has no valid offset.
- Resetting committed offsets is a group admin operation specifying topic, partitions, and offset ranges.
- `consumer.seek(partition, offset)` repositions the current consumer instance's read pointer; it does not persist a new committed offset for the group until a commit occurs.
- Creating a new group ID is a straightforward way to get an independent cursor, though retention and start offsets must still fit.
- Offsets are per partition. Replay ranges must specify start/end offsets **per partition**, not a single topic-wide number.

### 10.3. Minimal Replay Runbook

Before running a replay:

1. Identify topic, partitions, start/end offsets, and event types.
2. Identify target database/projection and consumer version.
3. Verify schema compatibility, event retention, and required snapshots/checkpoints.
4. Choose a dedicated group ID or replay topic; never accidentally reset the live group.
5. Enable dry-run or record-counting mode if supported by tooling.
6. Throttle throughput/concurrency to avoid overloading DBs/providers.
7. Decide which side effects are suppressed, deduplicated, or intentionally re-sent.
8. Log replay run ID, operator, code version, range, and timestamp.
9. Monitor lag, errors/DLT, duplicates, version gaps, and reconciliation.
10. Cut over projections only after catching up to the live tail and verifying data.

### 10.4. Reading a Bounded Range with a Dedicated Consumer

~~~java
TopicPartition partition =
    new TopicPartition("orders.events", 2);

consumer.assign(List.of(partition));
consumer.seek(partition, startOffset);

while (consumer.position(partition) < endOffset) {
    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(250));

    for (ConsumerRecord<String, String> record : records.records(partition)) {
        if (record.offset() >= endOffset) {
            break;
        }
        replayHandler.apply(record);
    }
}
~~~

This is pseudocode for a replay runner: configure an isolated consumer group, enforce the end offset, and handle compacted/expired records, timeouts, retries, and shutdown. `consumer.position()` can overshoot `endOffset` when a poll fetches a larger batch, so the handler must inspect each record's offset as shown. Never commit offsets to a production group when a replay runner merely reads data for a rebuild.

## 11. DLT Redrive: Returning Failed Messages to the Stream

A dead-letter topic holds messages that exhausted retry policies. Redriving is an intentional action, not copying every message back to the main topic and hoping it works.

A DLT record should preserve enough metadata for investigation:

- Original topic, partition, and offset.
- Original message key and payload.
- Event ID, aggregate ID, and version.
- Exception class/code, retry count, and failure timestamp.
- Correlation/causation IDs.
- Consumer group and handler version that failed.

### 11.1. Redrive Must Preserve Logical Identity

When resending the same logical event, preserve its original event ID so inbox dedup works. You can attach headers like `redriveRunId`, `redriveAttempt`, or `replayedFrom`, yet never swap event IDs merely to bypass a unique constraint. If a payload must be corrected, emit a new corrective event with a new identity/causation and clear audit trail.

### 11.2. Ordering and Version Gaps During Redrive

Suppose v4 landed in the DLT while the main consumer already applied v5:

- With full-state snapshots, the projection can retain v5 and treat v4 as a no-op.
- With delta events, skipping v4 loses a business mutation; resolve the gap or rebuild.
- If v4 is a Saga prerequisite, redrive can still alter workflow state; the handler must consult its state machine.
- DLT redrives can arrive after newer events despite carrying older timestamps.

Never treat a DLT as a “deal with later” dumping ground. Assign owners, alerts, retention, retry policies, replay approvals, and post-redrive verification procedures.

## 12. Version Guards and Replaying Stale Events

Replays often re-emit older events after a projection already holds newer state. Consumers must distinguish payloads that can replace state from those that must apply sequentially.

### Full-State Snapshot

~~~sql
INSERT INTO order_projection(order_id, version, state)
VALUES (:orderId, :version, :state)
ON CONFLICT (order_id)
DO UPDATE SET
    version = EXCLUDED.version,
    state = EXCLUDED.state
WHERE order_projection.version < EXCLUDED.version;
~~~

With full snapshots, v3 replaces v2; replaying v2 afterward does not regress the projection.

### Delta Event

~~~sql
UPDATE account_balance
SET balance_minor = balance_minor + :delta,
    applied_version = :incomingVersion
WHERE account_id = :accountId
  AND applied_version = :incomingVersion - 1;
~~~

Delta v4 applies only when the projection is at v3. If at v2, v4 must wait for v3 or run reconciliation. If already at v4 or higher, verify whether v4 applied or the event is duplicate/outdated; never add it twice.

### Replays Must Not Skip Business Transitions

A projection can sometimes rebuild from a latest snapshot, yet ledgers, audit trails, inventory movements, and financial transactions often need all facts in sequence. Never apply last-write-wins to cumulative data just to make a replay run faster.

## 13. Rebuilding Read Models: Build Fresh, Then Cut Over

When a read model schema changes or data is corrupted, a safe strategy is rebuilding into a **new projection** rather than truncating tables serving live traffic.

~~~mermaid
flowchart TD
    SRC["Event history + snapshot"] --> BUILD["Rebuild consumer / new group"]
    BUILD --> V2[("Projection v2")]
    LIVE["Live events"] --> TAIL["Capture live tail / watermark"]
    TAIL --> V2
    V2 --> VERIFY["Validate counts, versions, invariants"]
    VERIFY --> CUT{"Caught up and verified?"}
    CUT -->|"Yes"| SWITCH["Switch read traffic to v2"]
    CUT -->|"No"| BUILD
    SWITCH --> OLD["Retain old projection for rollback window"]
~~~

### 13.1. Rebuild Procedure

1. Create the new projection table/schema and a dedicated consumer group.
2. Select a snapshot with an explicit watermark (e.g., source version/offset at point T).
3. Load the snapshot into the new projection.
4. Replay events after the watermark per partition/aggregate.
5. Concurrently capture the live tail so events emitted during the rebuild are not lost.
6. Validate counts, totals, versions, sample records, and domain invariants.
7. Wait for the new projection to catch up to the live source within SLA.
8. Switch read traffic via an alias/view/feature flag.
9. Retain the old projection during the rollback window.
10. Clean up old data per retention policy only after stability is confirmed.

### 13.2. Snapshots and Event History Must Align on the Same Watermark

If a snapshot is taken at T while replay starts before T, events can apply twice. If replay starts after T, events in the gap are missed. Snapshots must record per-partition/aggregate watermarks, and consumers must know precisely how to resume from them.

Never take `MAX(id)` of an outbox table as a commit watermark if IDs are assigned before transaction commits and transactions commit out of ID order. Choose watermarks matching actual source log/CDC semantics or a consistent snapshot protocol.

### 13.3. Cutover Is an Operational Business Milestone

Do not flip read traffic merely because the replay consumer momentarily cleared its backlog. Verify:

- New projection reached current watermark/source version.
- Zero unresolved version gaps or DLT items.
- Record counts, monetary totals, and aggregate sums match the source within scope.
- Critical queries execute cleanly against the new schema.
- Live consumers continue updating the new projection post-cutover.
- Rollback routing back to the old projection remains viable during the safety window.

## 14. Replays and External Side Effects: Avoid Resending Emails, Payments, or Shipments

A replay consumer can re-run code paths that originally called HTTP providers. Without separating side effects, rebuilding a projection can accidentally:

- Resend emails/SMS messages.
- Issue new payments/charges.
- Create new shipments/labels.
- Fire partner webhooks.
- Emit new commands to other services.

### 14.1. Separate Projection Replay from Command Side Effects

Good designs separate read-model projection consumers from handlers issuing external commands/side effects. During replay:

- Enable only the projection handlers being rebuilt.
- Suppress external side effects under an explicit replay mode.
- Never suppress business events required to reconstruct state.
- If a replay genuinely must recreate a side effect, use a stable, approved idempotency key.
- Record the run ID and actor for auditing.

### 14.2. Idempotency Keys for Unknown Outcomes

For a shipment-creation provider, the key can be a stable logical action ID scoped by order and action type. All retries/replays of that action reuse the same key. If a provider lacks idempotency support, use lookup/reconciliation or a state machine storing unknown outcomes; never mint a fresh key after a timeout.

### 14.3. Replay Mode Is Not a Security Bypass

Never disable authorization, signature checks, or tenant validation simply because you are running a replay. Historical streams can still contain malformed payloads, legacy schemas, or sensitive data. Replay runners need least-privilege service identities, topic/offset allowlists, and audit logs.

## 15. Batch Job Restarts: Checkpoints, Leases, and Stable Cursors

Batch jobs can be interrupted by deployments, node failures, or timeouts. Safe restarts require durable checkpoints and protection against two workers executing the same job simultaneously.

### 15.1. Job Execution State

~~~sql
CREATE TABLE job_execution (
    job_name VARCHAR(120) NOT NULL,
    run_id VARCHAR(120) NOT NULL,
    status VARCHAR(30) NOT NULL,
    last_committed_id BIGINT,
    lease_owner VARCHAR(120),
    lease_until TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (job_name, run_id)
);
~~~

Leases identify which worker owns the run. Once a lease expires, another worker can take over after inspecting the checkpoint. Stale workers must use a fencing token/version so they cannot keep writing after losing ownership.

### 15.2. Keyset Pagination Instead of OFFSET

~~~sql
SELECT id, payload
FROM source_records
WHERE id > :lastCommittedId
ORDER BY id
LIMIT :chunkSize;
~~~

After a chunk's business writes commit, the new checkpoint commits in the same transaction. IDs must be stable and monotonic per contract. If the source mutates older rows, use snapshot isolation, watermarks, or version filters so the job never reads a shifting dataset inconsistently.

### 15.3. Restarts Must Distinguish Job Runs from Job Definitions

- Job name/version defines the processing logic.
- Run ID identifies one specific execution.
- Checkpoints belong to a run and compatible schema version.
- When code logic changes, decide whether to resume the old checkpoint or start a fresh run/rebuild.
- Never reuse a checkpoint from an incompatible job version without explicit migration.

## 16. Saga Recovery: Resume the State Machine Instead of Restarting the Whole Workflow

A Saga persists per-step state so restarts resume from the unfinished step:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_INVENTORY
    PENDING_INVENTORY --> PENDING_PAYMENT: inventory reserved
    PENDING_INVENTORY --> CANCELLED: inventory rejected
    PENDING_PAYMENT --> CONFIRMED: payment captured
    PENDING_PAYMENT --> PAYMENT_UNKNOWN: timeout
    PAYMENT_UNKNOWN --> CONFIRMED: reconciliation says captured
    PAYMENT_UNKNOWN --> PENDING_PAYMENT: provider says not found
    PENDING_PAYMENT --> COMPENSATING: payment failed
    COMPENSATING --> CANCELLED: inventory released
    COMPENSATING --> COMPENSATION_RETRY: release failed
    COMPENSATION_RETRY --> CANCELLED: retry succeeds
~~~

### 16.1. Saga State Must Persist Enough Recovery Metadata

- Saga ID and business aggregate ID.
- Current step, state, and attempt count.
- Emitted command/event IDs.
- External provider references and idempotency keys.
- Deadlines/timeouts and next retry time.
- Compensation status and last error.
- Correlation/causation metadata.
- Version to block two workers from advancing the same step simultaneously.

### 16.2. Unknown Outcomes Must Reconcile Before Retrying

When a payment request times out, the Saga must not default to payment failed. State can enter `PAYMENT_UNKNOWN`. A recovery worker queries the provider by reference/idempotency key:

- Provider reports captured: move Saga to `CONFIRMED` or the next step.
- Provider reports no transaction found: retry with the same key if contractually allowed.
- Provider cannot determine: stay in pending reconciliation, retry lookups, and alert per deadline.
- Provider lacks lookup/idempotency support: require manual resolution or risk-mitigating design before sending commands.

### 16.3. Compensation Can Also Be Interrupted

If inventory release committed yet the Saga crashed before persisting compensation completion, restarting can resend release. Releasing a reservation needs the `reservationId` and must be idempotent: a single reservation transitions `RESERVED → RELEASED` once, and retries return already-released without incrementing stock a second time.

## 17. JUnit + Kafka/PostgreSQL Testcontainers: Simulating Consumer Restart After DB Commit

The most critical test for DB consumers reproduces this window:

- Consumer A receives the event.
- PostgreSQL commits the inbox marker and business effect.
- Consumer A stops/crashes before committing the Kafka offset.
- Consumer B in the same group receives the event again.
- Inbox dedup ensures the business effect is not written a second time.
- Consumer B commits the offset after finishing successfully.

Diagram:

~~~mermaid
sequenceDiagram
    participant K as Kafka
    participant A as Consumer A
    participant DB as PostgreSQL
    participant B as Consumer B
    K->>A: Event E-10
    A->>DB: BEGIN, insert inbox + apply effect
    DB-->>A: COMMIT
    Note over A: Stop before offset commit
    A-xK: Consumer closes/crashes
    K->>B: Redeliver E-10
    B->>DB: Insert inbox conflicts, no-op
    B->>K: Commit offset
~~~

### 17.1. Integration Test

Example using Testcontainers 1.x `KafkaContainer`, PostgreSQL, Spring Boot TestContext, Kafka Java client, and Awaitility. The test app requires `DataSource`/`KafkaTemplate` configured from dynamic properties, with schemas created via migrations or dedicated fixtures.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class ConsumerRestartRecoveryIT {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(DockerImageName.parse(
            "confluentinc/cp-kafka:7.6.1"
        ));

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TransactionTemplate transaction;
    @Autowired KafkaTemplate<String, String> producer;

    @BeforeEach
    void createTestTables() {
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS processed_events (
                consumer_name VARCHAR(100) NOT NULL,
                event_id VARCHAR(100) NOT NULL,
                PRIMARY KEY (consumer_name, event_id)
            )
            """);

        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS applied_effects (
                event_id VARCHAR(100) PRIMARY KEY,
                order_id VARCHAR(100) NOT NULL,
                state VARCHAR(40) NOT NULL
            )
            """);
    }

    private ConsumerRecord<String, String> pollOne(
            KafkaConsumer<String, String> consumer)
            throws Exception {

        Instant deadline = Instant.now().plusSeconds(10);

        while (Instant.now().isBefore(deadline)) {
            var records = consumer.poll(Duration.ofMillis(200));
            if (!records.isEmpty()) {
                return records.iterator().next();
            }
        }

        throw new AssertionError("Timed out waiting for Kafka record");
    }

    private void applyOnce(ConsumerRecord<String, String> record) {
        transaction.executeWithoutResult(status -> {
            int inserted = jdbc.update(
                """
                INSERT INTO processed_events(consumer_name, event_id)
                VALUES ('order-consumer', ?)
                ON CONFLICT (consumer_name, event_id) DO NOTHING
                """,
                record.key()
            );

            if (inserted == 1) {
                jdbc.update(
                    """
                    INSERT INTO applied_effects(event_id, order_id, state)
                    VALUES (?, ?, ?)
                    """,
                    record.key(), record.key().substring(0, 8),
                    record.value()
                );
            }
        });
    }

    private Properties consumerProperties(String groupId) {
        Properties properties = new Properties();
        properties.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        );
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, groupId);
        properties.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        properties.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
        properties.put(
            ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest"
        );
        return properties;
    }

    @Test
    void redeliveryAfterDatabaseCommitDoesNotDuplicateEffect()
            throws Exception {

        String topic = "it-restart-" + UUID.randomUUID();
        String group = "it-group-" + UUID.randomUUID();
        String eventId = UUID.randomUUID().toString();

        try (AdminClient admin = AdminClient.create(Map.of(
                AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers()))) {
            admin.createTopics(
                List.of(new NewTopic(topic, 1, (short) 1))
            ).all().get(10, TimeUnit.SECONDS);
        }

        producer.send(new ProducerRecord<>(
            topic, eventId, "PAID"
        )).get(10, TimeUnit.SECONDS);

        TopicPartition partition = new TopicPartition(topic, 0);
        long firstOffset;

        // Consumer A processes DB transaction but intentionally omits offset commit.
        try (KafkaConsumer<String, String> consumerA =
                 new KafkaConsumer<>(consumerProperties(group))) {
            consumerA.assign(List.of(partition));
            consumerA.seekToBeginning(List.of(partition));

            ConsumerRecord<String, String> first = pollOne(consumerA);
            firstOffset = first.offset();

            applyOnce(first);

            Long dbCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM applied_effects WHERE event_id = ?",
                Long.class, eventId
            );
            assertThat(dbCount).isEqualTo(1L);

            // Close consumer before commitSync: simulates crash window.
        }

        // Consumer B in same group has no committed offset, so reads from start.
        try (KafkaConsumer<String, String> consumerB =
                 new KafkaConsumer<>(consumerProperties(group))) {
            consumerB.assign(List.of(partition));

            ConsumerRecord<String, String> redelivered =
                pollOne(consumerB);

            assertThat(redelivered.offset()).isEqualTo(firstOffset);
            assertThat(redelivered.key()).isEqualTo(eventId);

            applyOnce(redelivered);

            consumerB.commitSync(Map.of(
                partition,
                new org.apache.kafka.clients.consumer.OffsetAndMetadata(
                    redelivered.offset() + 1
                )
            ));
        }

        Long processed = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM processed_events
            WHERE consumer_name = 'order-consumer' AND event_id = ?
            """,
            Long.class, eventId
        );
        Long effects = jdbc.queryForObject(
            "SELECT COUNT(*) FROM applied_effects WHERE event_id = ?",
            Long.class, eventId
        );

        assertThat(processed).isEqualTo(1L);
        assertThat(effects).isEqualTo(1L);
    }
}
~~~

### 17.2. Why Does This Test Accurately Reproduce the Crash Window?

- Real Kafka broker stores the record and tracks group offsets.
- Consumer A commits PostgreSQL via a real transaction.
- Consumer A closes without committing offsets.
- Consumer B uses **the same group ID** and receives the uncommitted offset again.
- The inbox unique key ensures redelivery writes no second business effect.
- Consumer B commits the offset only after the processing transaction finishes.

The snippet uses manual assignment to control partition/offset rather than testing the group rebalance coordinator. A real rebalance test needs two members subscribing to the same group and awaiting assignment/revocation events. Also, `applyOnce` here uses the Kafka key as event ID for brevity; production contracts should carry event ID in payload/headers and use aggregate ID as the Kafka key.

### 17.3. Limitations of the Example

The test proves DB side effects are idempotent across one redelivery. It does not prove HTTP/email side effects are protected, nor does it test outbox publishers, retry topics, or DLTs. For non-DB side effects, add HTTP stubs and idempotency/reconciliation tests. Test schemas should run via real migrations if migration verification is part of the goal.

## 18. Testing Outbox Publisher Restarts After Broker ACK

Another failure test stops the publisher **after Kafka ACKs but before the outbox row is marked published**. Upon restart, the row remains pending and gets resent. What must be proven is that the same event ID appears twice on the broker while the consumer inbox creates only one business effect.

### 18.1. Deterministic Interception Point

You can introduce a test-only hook enabled strictly in tests:

~~~java
public interface PublishCheckpoint {
    void afterBrokerAcknowledged(String eventId);
}
~~~

In the test, the hook implementation uses a latch to pause the publisher right after the send future completes. The test executes:

1. Seed an outbox row with a fixed event ID.
2. Run publisher worker A.
3. Wait for the hook to confirm broker ACK.
4. Stop the worker/process before the published-marker `UPDATE`.
5. Verify the outbox row remains pending.
6. Run publisher worker B.
7. Verify Kafka contains two records with the same event ID (duplicate delivery).
8. Run the real consumer with inbox dedup.
9. Assert the projection/business effect has only one logical result.

The hook must sit **after broker ACK and before mark-published**, never blocking before send and calling that the crash window. Always release latches inside `finally` so tests never hang.

### 18.2. What to Verify Beyond Message Counts

Do not check only that Kafka holds two records. Verify:

- Both records carry the same event ID, aggregate ID, and aggregate version.
- The outbox row is eventually marked published.
- The consumer holds one processed marker for that event ID.
- Business effects are not duplicated.
- If the consumer receives the duplicate after already applying a higher version, the projection does not regress.
- Retries/metrics record the duplicate without failing runs where duplicates are expected behavior.

If a publisher mints a fresh event ID upon retry, `eventId`-based inbox dedup fails to recognize the duplicate logical action. That is a contract bug in the outbox publisher.

## 19. Testing Isolated Replay Groups Without Mutating Production Offsets

When rebuilding a projection, a replay consumer group must keep offsets independent from the group serving live traffic.

~~~mermaid
flowchart LR
    TOPIC[("orders.events")]
    TOPIC --> LIVE["live group: order-read-model"]
    TOPIC --> REPLAY["replay group: order-read-model-rebuild"]
    LIVE --> LIVE_DB[("Projection live")]
    REPLAY --> NEW_DB[("Projection rebuild")]
    NEW_DB --> CHECK["Validate + catch up"]
    CHECK --> SWITCH["Cutover"]
~~~

### 19.1. Test Scenario

1. Create a dedicated topic containing records v1, v2, v3.
2. Live group reads v1/v2 and commits its offsets.
3. Create a new replay group with its own group ID and `auto.offset.reset=earliest`.
4. Replay group reads v1/v2/v3 into the new projection.
5. Verify the live group's committed offsets remain unchanged by the replay.
6. Verify the new projection converges to the expected version/state.
7. Publish live event v4 and verify the new projection catches up to the live tail before cutover.

Tests can inspect group offsets via `AdminClient` or consumer group tools to confirm the two groups hold independent committed positions. Never reset the live group's offsets just to simplify a replay test.

### 19.2. Replay Ranges Must Be Bounded

The replay runner must know start/end offsets per partition. When polling returns records beyond the end offset, the handler must skip out-of-range records and avoid committing an erroneous cursor. On compacted topics, offset ranges may have gaps; never assume every numeric offset exists. On retention-trimmed topics, older offsets may be gone; the runner must fail clearly or fall back to an appropriate snapshot.

### 19.3. Rebuilds Must Not Re-Send Commands

Projection rebuilds should write to a separate database/schema. Never reuse a handler that emits payments, emails, or shipment commands. If code is shared, isolate side effects behind a port or explicit replay-mode policy; tests must verify replay makes zero unintended calls to out-of-scope provider stubs.

## 20. Testing Batch Checkpoints and Resume After Chunk Rollback

A batch job processes records in ascending ID order. Each chunk updates the business table and checkpoint in the same transaction. If the second chunk fails, the checkpoint must remain at the first chunk; restarting resumes at the record right after the committed chunk.

~~~mermaid
flowchart TD
    START["Read checkpoint=100"] --> CH1["Process 101..200"]
    CH1 --> C1["Commit business rows + checkpoint=200"]
    C1 --> CH2["Process 201..300"]
    CH2 --> FAIL["Failure at 257"]
    FAIL --> ROLLBACK["Rollback chunk 201..300"]
    ROLLBACK --> RESTART["Restart from checkpoint=200"]
    RESTART --> CH2
~~~

### 20.1. Checkpoint Matrix

| Stop point | Business rows | Checkpoint | Resume behavior |
| --- | --- | --- | --- |
| Before chunk transaction | Unchanged | Unchanged | Re-reads chunk |
| Mid-chunk before commit | Transaction rolled back | Unchanged | Re-reads entire chunk |
| After business + checkpoint commit | Entire chunk applied | Advanced | Continues to next chunk |
| Checkpoint committed separately before business | Business may be missing | Advanced wrongly | Can skip records; design must forbid this |
| Business committed separately before checkpoint | Business applied | Not advanced | May rerun chunk; requires idempotency |

### 20.2. JUnit Tests Should Inject Faults at Exact Points

- Seed records with contiguous IDs and an initial checkpoint.
- Run the job with small chunks, injecting an exception before the second chunk commits.
- Assert the first chunk and checkpoint committed.
- Assert the second chunk rolled back both business rows and checkpoint.
- Restart the job with the same run ID.
- Assert records after the checkpoint are processed with no gaps and no duplicates.
- Assert finally every record in the input snapshot produced exactly one business result.

Never use `OFFSET` pagination over a mutating source while a job runs. Use a stable keyset cursor or snapshot/watermark. If source rows undergo concurrent updates/deletes, define snapshot semantics and version filters explicitly.

### 20.3. Leases and Fencing Against Two Workers Resuming the Same Job

If worker A stalls past its lease expiry, worker B can take over. If A wakes up and resumes writing, two workers mutate the same run. Use a lease owner plus a monotonically increasing fencing token; every write/checkpoint must verify the current token. Tests should deliberately have A attempt a write after B acquires the lease and verify A is rejected.

## 21. Fault Injection and Recovery Matrix

Recovery tests must induce failures **at the exact boundary between two operations**. A test killing a process randomly hits different points on each run and fails to prove a specific crash window.

| Scenario | Fault injection point | Expected state after restart/replay |
| --- | --- | --- |
| Consumer dies before DB commit | Inside local transaction | Event redelivered; business effect applied once |
| Consumer dies after DB commit | Before Kafka offset commit | Redelivery occurs; inbox turns it into a no-op |
| Offset commit before DB write | Anti-pattern fault test | Proves event can be lost; forbidden in production config |
| Publisher dies before Kafka send | Outbox row pending | Restart emits the event |
| Publisher dies after broker ACK | Before `markPublished` | Duplicate event with same ID; consumer deduplicates |
| External provider timeout | After provider may have executed | Reconcile by idempotency key/reference |
| Projection DB unavailable | Consumer handler | Offset not acked as success; bounded retries |
| DLT redrive | Before/between event versions | Version guard/gap policy preserves business state |
| Replay worker stops mid-range | After some offsets processed | Resumes from checkpoint without dropping records |
| Lease expired while stale worker runs | Before write/checkpoint | Fencing token rejects stale worker |
| Rebuild consumer crashes | Between snapshot and event tail | Resumes from verified watermark |
| Saga crashes mid-compensation | After external action, before Saga update | Reconciles and continues without repeating compensation |

### 21.1. Use Latches / Test Hooks Instead of Sleep

Test hooks can sit:

- After PostgreSQL commit, before acknowledgment.
- After Kafka broker ACK, before mark-published.
- After provider response, before persisting external reference.
- After acquiring lease, before writing checkpoint.

Hooks exist strictly under test profiles or controlled test seams. Always enforce timeouts and release in `finally`. Never allow test hooks to be enabled accidentally in production.

### 21.2. Anchor Faults to Invariants

Crash tests must end with data assertions:

- Business effect count equals logical action count.
- Zero events lost across the input range.
- Checkpoints never advance past uncommitted work.
- Projection versions never regress.
- Sagas remain resumable or clearly flagged for manual review.
- External side effects have persisted or reconciled references/idempotency outcomes.

Asserting only that a process restarted or a container reports healthy is insufficient.

## 22. Recovery Runbook: Bounded Operational Procedures

Replays can mutate live data and re-emit side effects. Runbooks must constrain scope and preserve an audit trail.

### 22.1. Before Replay

- Confirm the incident root cause is fixed; otherwise replay re-creates the error.
- Specify exact topic/group/partition/offset range or job run/checkpoint.
- Verify consumer version, schema compatibility, and event retention.
- Choose target database/projection; prefer a fresh target for major rebuilds.
- Specify whether external side effects are suppressed or re-emitted.
- Confirm idempotency/inbox retention still covers the replay range.
- Estimate throughput, DB load, quotas, and runtime.
- Record requester, approver, replay run ID, and rollback plan.

### 22.2. During Replay

- Run dry-run/record counting first if available.
- Start at low throughput and ramp according to metrics.
- Cap concurrency to match partitions and downstream capacity.
- Monitor consumer lag, errors/DLT, duplicates, version gaps, DB locks, and outbox backlog.
- Halt if any invariant breaks or downstream overloads.
- Never alter production group offsets outside an approved plan.
- Persist replay progress checkpoints so the replay run itself can resume.

### 22.3. After Replay

- Compare source and projection counts/totals/versions.
- Check for missing ranges and remaining DLT records.
- Verify zero duplicate external actions occurred.
- Wait for live tail catch-up before cutover.
- Record timestamps, offset ranges, code version, and outcome.
- Keep the old projection/backup through the rollback window.
- Clean up temporary topics, replay groups, and staging data per retention.

### 22.4. Do Not Use Replay as an Arbitrary Data-Fix Hack

If the source event held bad data or business logic was wrong, replaying the same event through the same logic reproduces the wrong result. Use reviewed, audited corrective events, migrations, or backfills with clear post-fix invariants. Never rewrite immutable history to conceal an earlier bug when an audit trail is required.

## 23. Observability and Recovery Success Criteria

A system can restart cleanly yet still fail to recover its business workflows. Track progress and correctness with durable metadata:

| Metric/log field | Question answered |
| --- | --- |
| Consumer group/partition/committed offset | How far has consumption been confirmed? |
| Last processed event ID/version | Which event last produced a business effect? |
| Inbox duplicate count | How many records were redelivered? |
| Outbox pending age/retry count | Which publish intents have not reached the broker? |
| DLT count/oldest age | Which failed work items await redrive? |
| Replay run ID/start/end offsets | Which replay is running and over what range? |
| Checkpoint/run version/lease owner | Which job owns progress? |
| Projection watermark/source version | How far has the read model caught up? |
| Saga state age/compensation attempts | Which workflows are stuck in recovery? |
| External provider reference/reconciliation status | Did the external side effect occur? |

### 23.1. Recovery SLOs

Examples of measurable commitments:

- Consumer restarts resume processing within 30 seconds once broker/database are healthy.
- Oldest pending outbox stays under 60 seconds during normal operations.
- Replaying 100,000 records finishes within a published window without breaching downstream quotas.
- Zero duplicate payment/shipment/email logical actions across crashes/retries.
- New projections catch up to live sources before cutover.
- Every Saga pending past its deadline triggers retry, reconciliation, or alert.

These are illustrative examples, not defaults. SLOs must reflect real RTO/RPO, business impact, throughput, provider limits, and operations.

### 23.2. Log Enough to Investigate Without Exposing Sensitive Data

Log event ID, aggregate ID, topic/partition/offset, checkpoint, replay run ID, attempt, and error category where allowed. Never log bearer tokens, passwords, API keys, payment credentials, or raw PII payloads. Avoid using every event ID as a metric label due to high cardinality; keep them in structured logs/traces with proper retention and access controls.

## 24. Tiering Integration Tests and Running in CI

Not every PR needs to replay millions of records or kill/restart a whole cluster. Tier suites by cost and risk:

| Suite | When it runs | Dependencies | What it proves |
| --- | --- | --- | --- |
| Unit | Every PR | No containers | Checkpoint math, state machines, idempotency decisions |
| DB integration | Every PR | PostgreSQL Testcontainers | Inbox/outbox/checkpoint shared transactions |
| Kafka restart | Every PR | Kafka + PostgreSQL Testcontainers | Redelivery after DB commit does not duplicate |
| Publisher recovery | Every PR or selective | Kafka + source DB | Broker ACK then crash still recovers |
| Replay group | Every PR or nightly | Kafka + projection DB | Replay leaves live offsets untouched; projection converges |
| Batch resume | Every PR | PostgreSQL | Chunk rollback/checkpoint/resume |
| Saga recovery | Nightly/pre-release | DB, Kafka, HTTP stubs | Unknown outcomes and compensation retries |
| Rebuild/cutover | Pre-release | Broker + source/target DBs | Snapshots, watermarks, live tail, cutover |
| Chaos/partition | Reliability pipeline | Isolated cluster/fault proxy | Recovery when dependencies disconnect |

### 24.1. Conditions for Stable CI

- Pin Testcontainers images/versions; never use floating tags on reproducible suites.
- Create isolated topics, consumer groups, job runs, and fixtures.
- Wait for listener assignment/readiness before sending events.
- Use Awaitility or bounded polling instead of fixed sleeps.
- Never use JUnit transaction rollback in place of server/consumer-thread transactions.
- Separate source and projection databases when proving independent boundaries.
- Fault injections need latches, timeouts, and clean teardown.
- Never reset another test's offsets/topics/tables during parallel execution.
- Replay tests never hit production external sandboxes; use HTTP stubs.
- On failure, log replay ranges/checkpoints/offsets/versions without logging secrets.

### 24.2. Failure Triage

| Observation | Likely cause to investigate |
| --- | --- |
| Offset advanced yet inbox/business row missing | Wrong offset commit timing or lost effect |
| Inbox row exists yet business row missing | Marker and effect in separate transactions |
| Outbox stuck pending | Publisher/lease/broker or serialization failure |
| Broker has duplicate with same event ID | Publisher crash window; acceptable if consumer deduplicates |
| Duplicate business effect | Broken inbox/idempotency boundary |
| Replay group changed live group offsets | Wrong group ID used or accidental group reset |
| Checkpoint advanced past rolled-back chunk | Checkpoint not atomic with business writes |
| Stale worker still writes after lease expiry | Missing fencing token |
| Rebuilt projection diverges from source | Wrong snapshot watermark/replay range/gap handling |
| Saga stuck in `PAYMENT_UNKNOWN` | Broken reconciliation/alerts/retries |

Never extend deadlines indefinitely or relax dedup assertions just to make a suite green. Separate dependency outages, code regressions, and test-harness bugs while preserving failure evidence.

## 25. Exercise: Recovering a Shipment Creation Flow After a Timeout

A system works as follows:

- Orders service writes the order and outbox to PostgreSQL.
- Kafka topic `shipment.commands` carries shipment-creation requests.
- Fulfillment consumer reads events and calls the provider over HTTP.
- The provider supports idempotency keys and shipment lookup by client reference.
- Consumer stores the provider's shipment ID in PostgreSQL and then commits the Kafka offset.
- A deployment stopped the consumer after the provider created the shipment but before DB commit.

### Requirements

1. Diagram the crash window from Kafka delivery through provider side effect, DB commit, and offset commit.
2. Specify which event ID, order ID, idempotency key, and provider reference must be persisted durably.
3. Design the inbox table and transaction updating shipment state.
4. On restart and redelivery, should the consumer query the provider or re-POST? State the conditions per provider contract.
5. If the provider lacked lookup/idempotency, design reconciliation/manual review.
6. Write a JUnit test with Kafka + PostgreSQL Testcontainers simulating DB commit before offset commit and redelivery.
7. Write an HTTP stub test for “provider created shipment then response timed out.”
8. Write a replay-group test rebuilding the fulfillment projection without creating new shipments.
9. Design DLT redrive for an older event payload after fixing a parser bug.
10. Propose metrics and a runbook to operate recovery safely.

### Solution Hints

| Issue | Resolution approach |
| --- | --- |
| Kafka redelivery | Same group ID and older committed offset redelivers |
| Unknown provider outcome | Lookup by client reference/idempotency key before retrying |
| Duplicate events | Inbox unique key per consumer/event ID |
| External duplicates | Stable provider idempotency key tied to logical shipment action |
| DB/checkpoint | Commit shipment reference and inbox in the same transaction |
| Offset | Ack only after local transaction succeeds |
| Replay | Dedicated group; side effects suppressed or idempotent |
| DLT | Preserve event ID/original metadata; audited redrive |
| Testing | Real Kafka/PostgreSQL, deterministic HTTP stub, latch at crash point |
| Recovery | Reconciliation, metrics, deadlines, manual review if provider cannot resolve |

**Reasoning question A:** The consumer hit an HTTP timeout; should it generate a new idempotency key for the retry?

**No.** For the same logical shipment action, the key must remain stable. A new key can cause the provider to create a second shipment.

**Reasoning question B:** The consumer committed PostgreSQL yet did not commit the Kafka offset; should we delete the inbox marker so the event can reprocess?

**No.** Deleting the marker risks duplicating the business effect. Keep the marker, let redelivery become a no-op, and commit the offset once the handler returns.

**Reasoning question C:** Should replaying a projection re-invoke the provider to create shipments?

**No.** Rebuilding a projection only reconstructs state from persisted facts. Creating shipments is a separate business command; projection replays must suppress command paths.

## 26. Pre-CI Restart/Replay Review Checklist

- [ ] Clearly distinguish restart, resume, retry, replay, redrive, and rebuild.
- [ ] Identify durable inputs and durable checkpoints for every job/consumer.
- [ ] Checkpoints advance only after business effects in scope commit.
- [ ] Kafka offsets never commit before DB side effects when at-least-once is required.
- [ ] Inbox markers and local business updates share the same transaction.
- [ ] Outbox event IDs remain stable across publisher retries.
- [ ] Crash windows after DB commit, broker ACK, and external provider responses have dedicated tests.
- [ ] External side effects use idempotency keys or reconciliation for unknown outcomes.
- [ ] Replays use isolated group IDs/topics/ranges and never reset production groups outside runbooks.
- [ ] Offset ranges are specified per partition with explicit end boundaries.
- [ ] DLT redrives preserve event IDs/original metadata and have clear owners.
- [ ] Full snapshots and delta events have distinct version/gap policies.
- [ ] Rebuilds align on snapshot watermarks and catch up to live tails before cutover.
- [ ] Projection replays never accidentally emit email/payment/shipment commands.
- [ ] Batch jobs use stable keyset cursors or snapshots rather than `OFFSET` on mutating sources.
- [ ] Leases use fencing tokens so stale workers cannot write after losing ownership.
- [ ] Saga state, retries, unknown outcomes, and compensation progress are durably stored.
- [ ] Tests use Kafka/PostgreSQL Testcontainers at boundaries needing real proof.
- [ ] Consumer restart tests prove redelivery after DB commit never duplicates.
- [ ] Publisher restart tests prove same-event-ID duplicates are deduplicated.
- [ ] Replay-group tests never mutate live-group offsets.
- [ ] Batch tests prove chunk rollbacks do not advance checkpoints.
- [ ] Async tests enforce readiness, polling deadlines, and explicit teardown.
- [ ] Fixtures, topics, groups, run IDs, and event IDs are isolated for parallel CI.
- [ ] Recovery logs/metrics capture offsets, event IDs, checkpoints, and replay run IDs without leaking secrets.
- [ ] Runbooks define dry-run, scope, rate limits, audits, stop criteria, and rollback plans.
- [ ] Every test claims only the exact guarantees it actually verified.

**Core principle:** restart only brings a process back up; resume needs an accurate checkpoint; replay needs bounded scope, identity, and side-effect policies; rebuild needs aligned snapshots/watermarks and verified cutover. When work is interrupted, the system must know what committed, what can be redelivered, and which external outcomes remain unknown. Reliable integration tests **deliberately reproduce crash windows using real PostgreSQL, Kafka, and HTTP stubs**, verifying that recovery drops no events, duplicates no business effects, and never advances past committed checkpoints.
