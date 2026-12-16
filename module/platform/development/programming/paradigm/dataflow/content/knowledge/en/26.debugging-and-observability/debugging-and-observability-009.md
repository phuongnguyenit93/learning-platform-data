# Reading Recovery Logs, Checkpoints, and Source Replays

## Learning Objectives

After this lesson, you will be able to:

- Distinguish application logs, recovery logs, audit logs, and durable source/event logs.
- Explain the role of checkpoints in restoring dataflow state.
- Understand why checkpoints must align operator state with source positions at a consistent cut.
- Read checkpoint manifests, source offsets, partitions, and operator state metadata.
- Describe the recovery sequence starting from the latest completed checkpoint.
- Distinguish post-checkpoint replays, full source replays, and intentional backfills.
- Identify risks of data loss, duplicates, and ordering violations during replays.
- Distinguish at-most-once, at-least-once, and exactly-once processing.
- Design idempotent or transactional sinks to handle retries and replays safely.
- Use logs, metrics, traces, and recovery timelines to investigate incidents.
- Test checkpointing, restoring, replaying, schema evolution, and partial failures.

In **Dataflow Programming**, a pipeline may run continuously for hours or days. When a worker, executor, or entire process fails, the system must know which data has been processed, which state has been updated, and where the source should resume reading. Without recording this consistently, restarting can drop records or reprocess them.

A checkpoint saves a recoverable snapshot of the pipeline at a logical point. For stateful dataflows, snapshots typically must capture both operator state and source reading positions. Upon restore, the runtime reloads state and replays data from the recorded checkpoint positions. This lets processing resume without re-reading the entire source from scratch.

Two types of logs must be distinguished:

- **Operational/recovery logs** record what happened in the runtime: checkpoint start/finish, restores, errors, retries, executor disconnects, and replay ranges.
- **Durable source/event logs** store replayable input data, such as broker partition logs or event stores.

Operational logs aid diagnosis; durable source logs supply data for replays. Ordinary application log lines cannot substitute for checkpoints or durable data sources.

## 1. Four Common Types of Logs

| Type | Purpose | Example |
| --- | --- | --- |
| Application log | Explains code behavior and errors | Started processing order, validation failed |
| Recovery log | Records checkpoint, restore, and replay progress | Checkpoint 42 completed, restored from 42 |
| Audit log | Records actions requiring business/security accountability | Who changed config, who replayed a data range |
| Durable source/event log | Stores input data for consumers to re-read | Kafka topic partitions, event store, append-only log |

### 1.1. Application Logs

Application logs describe events in code: receiving records, calling services, transitioning states, detecting errors. These logs explain which node an event traversed, yet are not necessarily persisted durably or ordered strictly enough for state reconstruction.

Do not attempt to reconstruct business state from text logs unless the system specifically treats that log as an event store with explicit schemas, ordering, retention, and replay contracts.

### 1.2. Recovery Logs

Recovery logs record checkpoint lifecycles and recovery steps:

- When a checkpoint was triggered.
- Checkpoint ID and snapshot type.
- Whether the checkpoint completed or failed.
- State sizes and captured source offsets.
- Which checkpoint was chosen on restore.
- Which operator state was restored.
- Which position the source resumed reading from.
- Where replay ended.
- How sink commits or deduplication behaved.

### 1.3. Audit Logs

Manual replays, retention changes, or restoring from older checkpoints can alter business data. Audit logs should capture the initiating actor/automation, reason, range, timestamp, approval reference if any, and outcome. Avoid logging unnecessary sensitive payloads.

### 1.4. Durable Source Logs

Durable source logs must retain data long enough to support checkpoint replays and backfill requirements. Understand retention, compaction, partitioning, ordering, schemas, and re-read permissions.

If a source expires old records before a needed checkpoint processes them, recovery cannot reconstruct data from offsets alone. Retention must exceed or match recovery windows and backfill policies.

## 2. What Does a Checkpoint Store?

A consistent checkpoint for a stateful dataflow typically includes:

- Each stateful operator's state.
- Source positions/offsets for every partition or split.
- Metadata identifying operators and topology.
- Schemas/versions needed to decode state.
- Timer, watermark, or event-time state metadata if used by the runtime.
- References to state files/objects plus checksums/verification metadata.
- Checkpoint ID, creation timestamp, and completion status.

```mermaid
flowchart TD
    SOURCE["Source partitions and offsets"] --> SNAP["Consistent checkpoint"]
    STATE["Operator state"] --> SNAP
    TIMER["Timers / watermark state"] --> SNAP
    TOPO["Topology and schema metadata"] --> SNAP
    SNAP --> STORE["Durable checkpoint storage"]
    STORE --> RESTORE["Restore state and source positions"]
    RESTORE --> REPLAY["Replay records after checkpoint"]
```

### 2.1. Source Position

For partitioned sources, each partition has its own position. You cannot store a single global offset when partitions advance independently.

Example:

| Partition | Stored Position |
| --- | ---: |
| orders-0 | 1050 |
| orders-1 | 980 |
| orders-2 | 1124 |

Explicitly document position semantics: next offset to read vs. last processed offset. Pick one representation and apply it consistently across logs, checkpoints, and replay tools.

In this lesson's examples, `nextOffset` denotes the next record to read. If a checkpoint records `nextOffset = 1050`, replay starts at 1050. With APIs reporting `lastProcessedOffset`, convert carefully to avoid off-by-one errors.

### 2.2. Operator State

State may consist of:

- Running aggregates like counts, sums, or accumulators.
- Window state and event-time timers.
- Join state or keyed state.
- Deduplication state.
- Sequence numbers, watermarks, or progress markers.
- Internal buffers required by runtime snapshot semantics.

If you restore only source offsets without restoring operator state, the pipeline resumes from the right record yet computes on empty or stale state.

### 2.3. Topology and Operator Identity

The runtime must match state snapshots to the right operators during restore. Changing the graph, operator IDs, key schemas, or partitioning can render older state incompatible.

A checkpoint may fail to restore if:

- Operators were removed or renamed/re-identified.
- State schemas are no longer compatible.
- Parallelism/key-group mapping changed without runtime rescale support.
- Serializers or class versions changed without migration paths.

Before deploying topology changes, verify how your runtime supports state migration, savepoints, or rescaling.

### 2.4. Checkpoints Must Be Consistent Snapshots

Suppose source position saves offset 100 while operator state already reflects offset 110. On restore, the pipeline re-reads 100–110 and double-processes them. Conversely, if position saves 111 while state reflects only up to 100, records 101–110 are skipped.

Source positions and operator state must therefore represent the exact same logical cut. Many stream processors use checkpoint barriers or equivalent snapshot protocols to form a consistent cut across the graph. Barrier alignment, unaligned checkpoints, and state backend details depend on the runtime.

### 2.5. An In-Progress Checkpoint Is Not a Completed Checkpoint

A checkpoint can start and fail midway. Only checkpoints marked completed/committed under runtime contracts are valid restore points. Temporary files or uncommitted state handles may be incomplete.

## 3. Checkpoints, Snapshots, Savepoints, and Backups

These terms are related yet serve distinct purposes:

| Concept | Typical Purpose |
| --- | --- |
| Checkpoint | Automatic failure recovery during operations |
| Snapshot | Point-in-time state capture; broader meaning varies by system |
| Savepoint | Intentionally triggered/managed snapshot for upgrades, migrations, or stop/restart where supported |
| Backup | Copy protecting data/state against storage loss or corruption |

Exact names and semantics vary across Flink, Spark Structured Streaming, and other engines. Do not assume every engine offers savepoints or shares a common checkpoint format.

### 3.1. Checkpoints Do Not Replace Source Retention

Checkpoints hold restorable state; they do not necessarily hold all raw inputs. Replaying still requires the source to retain data from the saved position up to the current head.

### 3.2. Checkpoints Are Not Your Only Backup

Checkpoints are optimized for job/runtime recovery. Backups require durability, replication, retention, restore drills, and readability even if the entire original cluster or storage region is lost.

### 3.3. Checkpoint Frequency

Too infrequent:

- Recovery must replay large volumes of data.
- Restarts take longer.
- Extended downtime risks exceeding source retention.

Too frequent:

- Increases I/O and CPU load.
- Increases traffic to state backends/object storage.
- Can add barrier/alignment overhead.
- May stack up concurrent pending checkpoints.

Choose intervals based on recovery time objectives (RTO), recovery point objectives (RPO), throughput, state size, and storage capacity. Measure actual checkpoint durations instead of relying on arbitrary fixed intervals.

## 4. Recovery Sequence from a Checkpoint

A general recovery flow:

1. Detect job/worker failure or restart trigger.
2. Stop or fence off the old execution attempt so two instances do not write to the sink simultaneously.
3. Locate the latest valid completed checkpoint.
4. Verify checkpoint metadata, state handles, schemas, and topology compatibility.
5. Restore operator state.
6. Restore source positions per partition/split.
7. Restart the graph and reconnect sources/sinks.
8. Replay records starting from the checkpoint positions.
9. Commit state/outputs per delivery contract.
10. Confirm job stability and record recovery completion.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant CP as Checkpoint Store
    participant S as Source
    participant O as Operators
    participant K as Sink
    C->>CP: Find latest completed checkpoint
    CP-->>C: State handles and source positions
    C->>O: Restore operator state
    C->>S: Seek each partition to saved position
    S-->>O: Replay records
    O->>K: Process and commit output
    O-->>C: Recovery progress
    C->>CP: Record recovery completion
```

### 4.1. Selecting a Valid Checkpoint

The newest checkpoint is not automatically valid if metadata/state files are missing or checksums fail. Recovery must select a completed checkpoint passing integrity and compatibility checks.

If the latest checkpoint is corrupted, runtimes may fall back to an earlier checkpoint per policy. Always log which checkpoint was skipped and why.

### 4.2. Restore State Before Replaying

Source positions are meaningful only after matching operator state is restored. If the source emits records before state finishes loading, the pipeline computes against wrong state.

Runtimes coordinate restoration before resuming graph execution. In custom pipelines, implement an equivalent lifecycle barrier.

### 4.3. Replay Ranges

If a checkpoint records `nextOffset` 1050 and the source currently has end offset 1300, the replay range is `[1050, 1300)` under half-open interval conventions. Document explicitly:

- Start inclusive vs. exclusive.
- End inclusive vs. exclusive.
- Source partition.
- Compacted/expired offsets.
- New records arriving concurrently during replay.

Avoid saying "replay from offset 1050" without defining offset semantics.

### 4.4. When Is Recovery Complete?

Restoring state does not mean replay has caught up to real time. Distinguish:

- Restore completed: state loaded.
- Source resumed: consumer started reading.
- Replay in progress: backlog still draining.
- Caught up: consumer lag reached target threshold.
- Recovery completed: pipeline satisfies defined stability criteria.

## 5. Source Replays

Replaying re-reads records from an earlier position. It can occur automatically during recovery or intentionally to fix data/backfill.

### 5.1. Post-Checkpoint Replay

The runtime restores source positions from a checkpoint and re-reads all records not yet captured in that snapshot. This is the standard recovery path.

### 5.2. Full Source Replay

Replaying from the beginning rebuilds state or validates new logic. It is viable only when the source still retains full history and the pipeline can reprocess within time and resource budgets.

### 5.3. Intentional Backfills

Backfills reprocess a historical range to repair outputs or recompute a table. Backfills should use distinct job IDs, source ranges, sink destinations/versions, and commit policies. Avoid arbitrarily rewinding live production consumers.

### 5.4. Dead-Letter Replays

Rejected or dead-lettered records can be fixed and replayed. Preserve the original event ID, failure reason, schema version, and replay attempt. If modifying payloads, record lineage/audit trails separating original and corrected events.

### 5.5. Replays Require Readable Sources

Replays cannot recover data already deleted from the source unless another archive exists. Check retention, compaction, tombstones, access policies, and historical offset readability.

## 6. Delivery Semantics During Recovery

Three common guarantees:

| Semantics | Behavior | Risk |
| --- | --- | --- |
| At-most-once | Records may be skipped to avoid reprocessing | Data loss |
| At-least-once | Records are retried/replayed until processed per contract | Possible duplicate processing |
| Exactly-once | Each record affects state/output exactly once within guaranteed scope | Requires coordinating snapshots, sources, and sinks |

### 6.1. At-Most-Once

If source positions commit before state/outputs commit, crashing in between skips records upon restart. This prevents duplicates at the risk of losing data.

### 6.2. At-Least-Once

If source positions advance only after successful processing, crashing prior to committing positions causes records to be re-read. Sinks must tolerate duplicates or applications must deduplicate.

### 6.3. Scoped Exactly-Once

A runtime may guarantee exactly-once for internal state within its checkpoint protocol, yet that does not automatically cover every external HTTP call, email, payment, or outside database write.

End-to-end exactly-once typically requires coordinating:

- Consistent snapshots aligning source positions and operator state.
- Deterministic replays.
- Sink transactions or idempotency/deduplication.
- Commit protocols handling failures between prepare and commit.
- Stable event identities.

### 6.4. Retries Do Not Equal Exactly-Once

Retries raise completion likelihood while risking repeated side effects. A timed-out request may have succeeded on the server. The caller not knowing the outcome does not mean the server skipped execution.

### 6.5. Idempotent Sinks

An idempotent sink ensures reprocessing the same event identity causes no extra side effects. A common pattern records processed event IDs alongside business state updates inside the same database transaction guarded by a unique constraint.

For external APIs, use provider-supported idempotency keys or outbox/saga/reconciliation patterns. Never store deduplication keys solely in process memory, as they vanish on restart.

## 7. Checkpoint Manifests and Replay Ranges Example

Checkpoint manifests should clearly state ID, topology/schema version, operator state, and next offsets per partition.

Illustrative JSON example:

```json
{
  "checkpointId": 42,
  "createdAt": "2026-12-06T08:15:00Z",
  "topologyVersion": "orders-v3",
  "stateSchemaVersion": 5,
  "operatorState": {
    "aggregate-by-customer": "state/42/aggregate.bin",
    "deduplicate-orders": "state/42/dedup.bin"
  },
  "sourcePositions": {
    "orders-0": { "nextOffset": 1050 },
    "orders-1": { "nextOffset": 980 },
    "orders-2": { "nextOffset": 1124 }
  },
  "status": "COMPLETED"
}
```

This is an illustrative schema, not a universal checkpoint format across engines. Never hand-edit checkpoint manifests managed by a runtime.

### 7.1. Building a Validated Replay Plan

```java
import java.util.Map;
import java.util.Objects;

public class ReplayPlanner {
    record Partition(String topic, int partition) {}

    record ReplayRange(
        Partition partition,
        long startInclusive,
        long endExclusive
    ) {
        ReplayRange {
            Objects.requireNonNull(partition);
            if (startInclusive < 0 || endExclusive < startInclusive) {
                throw new IllegalArgumentException("Invalid replay range");
            }
        }
    }

    static ReplayRange plan(
        Partition partition,
        long checkpointNextOffset,
        long sourceEndOffset
    ) {
        return new ReplayRange(
            partition,
            checkpointNextOffset,
            sourceEndOffset
        );
    }

    public static void main(String[] args) {
        Partition partition = new Partition("orders", 0);
        ReplayRange range = plan(partition, 1050, 1300);

        System.out.println(
            range.partition() + ": ["
                + range.startInclusive() + ", "
                + range.endExclusive() + ")"
        );
    }
}
```

Output:

```text
Partition[topic=orders, partition=0]: [1050, 1300)
```

`ReplayPlanner` only illustrates range representation. Production must verify the checkpoint completed, partitions still exist, offsets lie within retention, topologies are compatible, and replay permissions are authorized.

### 7.2. Manifest Checks Before Restoring

Verify:

- Unique checkpoint ID and completed status.
- All referenced state handles exist.
- Checksums/metadata integrity pass.
- Every source partition has a position.
- Positions are non-negative and do not exceed source ends per contract.
- Topology/operator identities are compatible.
- State schema versions have migrations if needed.
- Checkpoint storage is reachable from restoring workers.

## 8. Structured Recovery Logs

Recovery logs need stable fields for querying by job/checkpoint/partition. Example:

```json
{
  "event": "checkpoint_restore_started",
  "job": "orders-enrichment",
  "attempt": 7,
  "checkpointId": 42,
  "checkpointCreatedAt": "2026-12-06T08:15:00Z",
  "topologyVersion": "orders-v3",
  "stateBytes": 73400320,
  "sourcePartitions": 3,
  "replayRecordsEstimated": 18420,
  "reason": "executor_lost",
  "correlationId": "recovery-7-42"
}
```

Upon replay completion:

```json
{
  "event": "source_replay_completed",
  "job": "orders-enrichment",
  "attempt": 7,
  "checkpointId": 42,
  "partition": "orders-0",
  "startInclusive": 1050,
  "endExclusive": 1300,
  "recordsRead": 250,
  "recordsCommitted": 250,
  "durationMs": 1820,
  "correlationId": "recovery-7-42"
}
```

### 8.1. Recommended Fields

- Job/pipeline name and deployment version.
- Execution attempt or run ID.
- Checkpoint ID and checkpoint timestamp.
- Operator ID/state handles.
- Source name, partition, and offset ranges.
- Replay record counts and duration.
- Sink transaction/commit ID.
- Failure category and root cause.
- Correlation/trace ID.

### 8.2. Fields to Exclude from Logs

- Secrets, access tokens, or credentials.
- Unnecessary sensitive raw payloads.
- PII without clear traceability justification.
- Entire record streams stuffed into one log event.
- High-cardinality metric labels.

Logs must suffice for diagnosis without leaking data or imposing excessive I/O overhead.

## 9. Recovery Metrics and Dashboards

| Metric | Meaning |
| --- | --- |
| `checkpoint_trigger_total` | Triggered checkpoints |
| `checkpoint_completed_total` | Completed checkpoints |
| `checkpoint_failed_total` | Failed checkpoints |
| `checkpoint_duration_seconds` | Checkpoint creation duration |
| `checkpoint_state_bytes` | State snapshot size |
| `checkpoint_age_seconds` | Age of latest completed checkpoint |
| `restore_duration_seconds` | State restore duration |
| `replay_records_total` | Replayed record count |
| `replay_duration_seconds` | Replay duration |
| `source_lag_records` | Records consumer lags behind head |
| `source_offset_gap` | Distance between checkpoint position and source end |
| `sink_commit_total` | Sink commit count |
| `deduplicated_records_total` | Deduplicated record count |
| `recovery_attempt_total` | Recovery attempt count |
| `recovery_success_total` | Successful recovery count |
| `recovery_failure_total` | Failed recovery count |

### 9.1. Interpreting Checkpoint Age

Rising checkpoint age may mean checkpoints are not running, running slowly, or failing repeatedly. While the job continues processing, the replay span needed after a crash grows.

### 9.2. Interpreting Source Lag

Rising source lag during replay may be normal while consumers catch up on backlog. If lag stops shrinking, replay throughput may trail new arrivals or the sink may be congested.

### 9.3. Interpreting Checkpoint Duration

Rising checkpoint duration can stem from large state, slow storage, barrier alignment, backpressure, or a slow operator/partition. Inspect runtime and operator breakdowns instead of looking only at total duration.

### 9.4. Impact-Based Alerts

Tie alerts to RTO/RPO, source retention, and recoverability:

- No completed checkpoint within the allowed window.
- Repeated checkpoint failures.
- Checkpoint age approaching source retention limits.
- Restore duration exceeding RTO.
- Replay lag failing to drain.
- State backend or storage errors.
- Sink commit/dedup failures.

## 10. Failure Scenarios and Investigation

| Scenario | Symptoms | Investigation Areas |
| --- | --- | --- |
| Worker/executor lost | Task failure, restart attempt | Selected checkpoint, state restore, and replay range |
| Checkpoint failed | Triggered but not completed | State backend, timeouts, storage, alignment/backpressure |
| Corrupted checkpoint | Restore checksum/handle error | Try prior completed checkpoint, check storage integrity |
| Source offset past retention | Offset out of range | Retention, archives, backups, or source backfill |
| Duplicates after recovery | Sink receives same events repeatedly | At-least-once paths, commit timing, idempotency keys |
| Missing records | Output counts lower than expected | Offset semantics, snapshot consistency, premature commits |
| Incompatible restored state | Serializer/schema/operator error | Topology version, operator identities, state migration |
| Replay failing to catch up | Source lag stays flat | Source throughput, sink capacity, partition skew |
| Two attempts writing sink | Duplicate/conflicting outputs | Fencing, leases, transactions, and attempt ownership |
| External API timeout | Unknown outcome | Provider idempotency keys, query/reconciliation |

### 10.1. Abnormally Rising Checkpoint Age

Inspect checkpoint triggers, completions, state size, storage latency, and job backpressure. If checkpoints fail repeatedly, examine the first failure rather than only the final restart.

### 10.2. Restore Succeeded Yet Data Is Wrong

Reconcile:

1. Checkpoint ID and completion timestamp.
2. Operator state version.
3. Source position semantics.
4. Replay start/end per partition.
5. Sink commit/dedup records.
6. Record counts before and after recovery.

### 10.3. Replay Produces Duplicates

Check whether checkpoint snapshots precede sink commits, whether sink transactions commit alongside checkpoints, and whether record identities remain stable. Never manually delete duplicates before establishing the source of truth.

### 10.4. Replay Misses Records

Check for premature offset commits, start-range inclusivity, retention/compaction deletions, and whether checkpoints snapshot state and source positions consistently.

## 11. Java: Idempotent Sink with Transactions

The example below illustrates deduplicating events inside the same transaction as business state updates. The repository must enforce a unique constraint on processed event IDs and execute both operations within a single database transaction.

```java
import java.math.BigDecimal;

public class IdempotentOrderHandler {
    record OrderPaid(String eventId, String orderId, BigDecimal amount) {}

    interface ProcessedEventRepository {
        // Returns true only when this event ID was inserted for the first time.
        boolean insertIfAbsent(String eventId);
    }

    interface AccountRepository {
        void applyPayment(String orderId, BigDecimal amount);
    }

    private final ProcessedEventRepository processedEvents;
    private final AccountRepository accounts;

    public IdempotentOrderHandler(
        ProcessedEventRepository processedEvents,
        AccountRepository accounts
    ) {
        this.processedEvents = processedEvents;
        this.accounts = accounts;
    }

    // In production, run this method inside one database transaction.
    public void handle(OrderPaid event) {
        if (!processedEvents.insertIfAbsent(event.eventId())) {
            return; // A replay of an already committed event.
        }
        accounts.applyPayment(event.orderId(), event.amount());
    }
}
```

If the process crashes after inserting the event ID but before updating the account, the transaction must roll back both changes. If both operations are not atomic, the dedup marker could persist while the business effect never happens, losing the effect on replay.

For external payment providers, local database transactions do not cover remote APIs. Use provider-supported idempotency keys, outbox/sagas, and reconciliation to handle unknown outcomes.

## 12. Java: Emitting Structured Recovery Events

A simple example modeling recovery events with records to avoid hard-to-query text logs:

```java
import java.time.Instant;

public class RecoveryEvents {
    record RecoveryStarted(
        String jobId,
        long attempt,
        long checkpointId,
        Instant checkpointTime,
        String reason
    ) {}

    record ReplayCompleted(
        String jobId,
        long checkpointId,
        String sourcePartition,
        long startInclusive,
        long endExclusive,
        long recordsRead,
        long durationMillis
    ) {
        ReplayCompleted {
            if (startInclusive < 0 || endExclusive < startInclusive) {
                throw new IllegalArgumentException("Invalid replay range");
            }
            if (recordsRead < 0 || durationMillis < 0) {
                throw new IllegalArgumentException("Invalid recovery metrics");
            }
        }
    }

    public static void main(String[] args) {
        RecoveryStarted started = new RecoveryStarted(
            "orders-enrichment",
            7,
            42,
            Instant.parse("2026-12-06T08:15:00Z"),
            "executor_lost"
        );

        ReplayCompleted completed = new ReplayCompleted(
            started.jobId(),
            started.checkpointId(),
            "orders-0",
            1050,
            1300,
            250,
            1820
        );

        System.out.println(started);
        System.out.println(completed);
    }
}
```

In production, serialize records to a structured logging/telemetry backend. Do not treat `toString()` as a stable log schema; serializers and field naming should be versioned.

## 13. Testing Checkpoints and Replays

Recovery tests must cover both the happy path and failures at commit boundaries.

### 13.1. Checkpoint Creation

- Trigger checkpoints while the source emits data.
- Verify operator state and source positions match the same logical point.
- Verify checkpoints are marked completed only after state handles persist durably.
- Inject storage faults mid-write.
- Verify failed checkpoints are never selected for restore.

### 13.2. Restore

- Restore the latest completed checkpoint.
- Fall back to an earlier checkpoint when the latest is corrupted.
- Test incompatible state schemas/operator identities.
- Test added/removed source partitions or offsets past retention.
- Test parallelism/rescaling per runtime capabilities.

### 13.3. Replay Correctness

- Replay starts at the exact offset.
- No records dropped at start/end boundaries.
- No records emitted outside range.
- New records arriving during replay are not lost.
- Per-partition/per-key ordering matches contract.
- Post-replay state equals continuous error-free execution state.

### 13.4. Sink Behavior

- Crash before sink commit.
- Crash after sink commit but before checkpoint completion.
- Retry identical event IDs.
- External API timeout after provider may have processed.
- Two competing execution attempts writing the same output.

Verify duplicates, missing items, transaction rollbacks, idempotency, and reconciliation.

### 13.5. Recovery Time

Measure separately:

- Failure detection time.
- Restart/scheduling time.
- State restore duration.
- Replay duration.
- Catch-up time.
- Total time until service stabilizes.

RTO usually needs end-to-end measurement until the pipeline meets SLOs, not just checkpoint load time.

## 14. Schema Evolution and Topology Changes

Checkpoints can outlive an application release. When deploying new code, handle:

- Added/removed fields in operator state.
- Serializer changes.
- Key type or partition key changes.
- Operator identity changes.
- Parallelism changes.
- Transformation semantic changes.

### 14.1. Version State Explicitly

Attach schema versions to state or checkpoint metadata. Restore logic must know which serializer or migration to apply.

### 14.2. Tested Migrations

Before production:

1. Generate a checkpoint from the old version.
2. Restore with the new version in staging.
3. Verify state and outputs.
4. Replay across boundaries containing both old and new data.
5. Verify rollback paths.

### 14.3. Never Hand-Edit Checkpoints

Checkpoint formats involve internal metadata, state handles, and runtime-managed files. Direct edits can break consistency or fail restores. Use runtime-supported migration/savepoint tooling.

## 15. Workflow for Reading Recovery Logs During Incidents

1. **Identify job/run:** capture job ID, attempt ID, deployment version, and failure timestamp.
2. **Find the first error:** separate root cause from cascading restart errors.
3. **Locate latest completed checkpoint:** record ID, age, state size, and completion status.
4. **Inspect restore:** state handles, schema versions, operator identities, and topology compatibility.
5. **Check source positions:** per partition and inclusive/exclusive semantics.
6. **Compute replay range:** start/end, retention, and expected record counts.
7. **Monitor replay:** throughput, lag, errors, duplicates, and partition skew.
8. **Check sink commits:** transaction IDs, idempotency keys, and unknown outcomes.
9. **Confirm catch-up:** source lag, output counts, and SLOs.
10. **Record audit trail:** checkpoint/replay used, scope, and outcome.
11. **Reconcile correctness:** missing records, duplicates, ordering, and state invariants.
12. **Document post-incident findings:** root cause, impact, and preventive measures.

## 16. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Confusing application logs with durable event logs | Cannot replay reliably | Maintain durable source logs and separate checkpoints |
| Checkpointing offsets only | Operator state mismatches | Snapshot state and source positions consistently |
| Checkpointing operator state only | Unknown where to resume reading | Persist per-partition source positions |
| Restoring an in-progress checkpoint | Incomplete state loaded | Pick only valid completed checkpoints |
| Ambiguous inclusive/exclusive offsets | Off-by-one loss or duplication | Standardize `nextOffset`/`lastProcessed` semantics |
| Committing source positions too early | Data loss | Align commits with state checkpoints |
| Retrying non-idempotent sinks | Duplicate side effects | Transactions, unique event IDs, or provider idempotency |
| Assuming exactly-once covers HTTP/email | External side effects repeat | Outbox/sagas/idempotency/reconciliation |
| Replaying from expired sources | Cannot reconstruct state | Proper retention, archives, and backups |
| Restoring after incompatible schema changes | State decode/mapping failures | Version and migrate state |
| Two attempts writing to the sink | Duplicates or conflicts | Fencing, leases, transaction ownership |
| Measuring only restore duration | Underestimates RTO | Measure replay and catch-up too |
| Logging full payloads | Data leakage and high cost | Log metadata, IDs, and correlations |
| Replaying production without auditing | Hard to trace impact | Record actor, reason, range, and outcome |

## 17. Practice Exercises

### Exercise 1: Source Position

A checkpoint records `nextOffset = 500` and the source end offset is `620`.

1. What is the replay range under half-open interval conventions?
2. How many offsets are in that range?
3. If logs record `lastProcessedOffset = 499`, is that equivalent?

### Exercise 2: Consistency

Operator state has processed up to offset 1000 while the checkpoint source position stored 990.

1. Upon restore, what can happen?
2. What about the reverse: source position is 1010 while state reflects only up to 1000?
3. What mechanism prevents both scenarios?

### Exercise 3: Checkpoint Failure

Checkpoint 21 is triggered, but state upload fails. Checkpoint 20 completed.

1. Which checkpoint should be restored?
2. Why not use checkpoint 21?
3. What should be logged?

### Exercise 4: At-Least-Once

Sink commit succeeds, and the process crashes before source position/checkpoint commits.

1. Can the record be re-read?
2. Which delivery semantics lead to this situation?
3. How should the sink protect itself?

### Exercise 5: Exactly-Once

A pipeline uses exactly-once checkpoints while calling an external payment API.

1. Does checkpointing automatically ensure payments happen only once?
2. What mechanisms are needed at the provider/application?
3. If a request times out after the provider charged, how should it be handled?

### Exercise 6: Retention

A checkpoint needs replay from offset 1000, yet the broker retains only from offset 1200 onward.

1. Can normal replay proceed?
2. Which alternative data sources should be checked?
3. How should retention policy relate to recovery windows?

### Exercise 7: Recovery Metrics

Restore takes 30 seconds, replay takes 8 minutes, and catch-up takes another 4 minutes.

1. What is total time to catch up, excluding detection/restart?
2. Why is reporting only the 30-second restore duration misleading?
3. Which metrics confirm replay is progressing?

### Exercise 8: Schema Evolution

A new version changes key type and operator state schema.

1. Why might old checkpoints fail to restore?
2. What preparation is needed prior to deployment?
3. Should checkpoint files be edited directly?

### Reference Answers

- **Exercise 1:** Range is `[500, 620)`, covering 120 offsets. `lastProcessedOffset = 499` is equivalent under `nextOffset = lastProcessedOffset + 1`.
- **Exercise 2:** State at 1000 replaying from 990 can reprocess 990–999. If position is 1010 while state is at 1000, records 1001–1009 can be skipped. A consistent snapshot aligning operator state and source positions at the same logical cut is required.
- **Exercise 3:** Restore from completed checkpoint 20. Checkpoint 21 lacks complete state and is invalid. Log trigger, failure stage/cause, rejected checkpoint, and chosen checkpoint.
- **Exercise 4:** Yes, records can be re-read because source position was not committed. This is classic at-least-once behavior. The sink uses transactions, unique event IDs, or idempotency keys to avoid repeated effects.
- **Exercise 5:** No. Exactly-once checkpoints typically protect internal state per protocol, not external APIs. Use stable idempotency keys, outbox/sagas, and provider lookup/reconciliation. On timeout, query outcome by key before retrying.
- **Exercise 6:** Offsets purged by retention cannot be replayed normally. Check archives, backups, mirrors, or secondary event stores; if missing, recovery needs a missing-range procedure. Retention must cover downtime/recovery windows plus a safety margin.
- **Exercise 7:** 12 minutes 30 seconds excluding detection/restart. Reporting only 30 seconds omits most of the un-caught-up window. Track `replay_records_total`, `source_lag_records`, replay throughput, and catch-up duration.
- **Exercise 8:** Serializers/key mappings/operator identities may be incompatible. Create a checkpoint from the old version, test restore/migration in staging, verify state, and test rollbacks. Never hand-edit internal checkpoints; use runtime migration tooling.

## Summary

Reliable recovery combines consistent checkpoints, re-readable sources, and retry-tolerant sinks. Checkpoints must align operator state with per-partition source positions at the same logical cut; checkpointing only offsets or only state risks missing or duplicate data. Recovery logs show how the runtime triggered, completed, restored, and replayed; durable source logs supply the records for replay. During investigations, verify completed checkpoints, topology/schema compatibility, offset semantics, retention, replay ranges, and sink commits. Exactly-once requires scoping guarantees and coordinating transactions or idempotency at the sink; it never automatically covers all outside side effects. Finally, measure restore, replay, and catch-up durations to assess true RTO while maintaining audit trails for manual replays and state changes.
