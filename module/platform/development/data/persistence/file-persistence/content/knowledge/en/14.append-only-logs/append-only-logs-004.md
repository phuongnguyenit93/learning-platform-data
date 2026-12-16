# Sequence Numbering and Identifying Already-Applied Records

An append-only log stores changes by appending records to the end of a file. When an application restarts, it reads the log to replay changes not yet included in a snapshot. However, replay can be rerun after a crash, a record can be received multiple times, or a reader can detect a missing sequence. Without a way to identify records and track applied progress, the application might credit an amount twice, resend a notification, or miss a change.

A reliable log typically tags each record with a **sequence number** that increases in commit order. During replay, the application compares the sequence against the `lastAppliedSequence` checkpoint: records older than or equal to the checkpoint have already been applied; the immediate next record can be applied; a record jumping ahead of the expected sequence indicates a gap that needs investigation or protocol-defined handling. The sequence must be stored with the record and protected by framing/checksums so readers can verify it.

A sequence number does not replace an event ID, transaction ID, or entity revision. These identifiers answer different questions. This lesson explains how to choose and assign sequences, detect duplicates/gaps, persist checkpoints alongside state, handle crashes during replay, and design idempotency so re-reading a log never applies a change multiple times.

## 1. Why Is Sequence Numbering Needed?

An append-only log might contain changes such as:

```text
PUT account-A balance=1000
PUT account-B balance=2500
DELETE account-C
```

If records lack sequences, it is difficult for a reader to determine commit order, detect missing records, or know how far a snapshot has applied changes. Assigning sequences establishes an explicit order:

```text
sequence=101  PUT account-A balance=1000
sequence=102  PUT account-B balance=2500
sequence=103  DELETE account-C
```

Sequences support:

- Detecting duplicate or skipped records.
- Replaying the portion of the log after a checkpoint.
- Determining which changes a snapshot includes.
- Comparing the progress of multiple consumers.
- Determining starting points when compacting or creating new segments.
- Diagnosing event order after recovery.

A sequence is only meaningful within its defined scope, such as a single log or a partition. It does not by itself prove a record is valid, authenticate its content, or guarantee a business operation is executed exactly once.

## 2. Distinguishing Sequence, Event ID, Transaction ID, and Revision

Do not overload a single ID field for every purpose:

| Field | Question Answered | Typical Scope |
|---|---|---|
| `sequence` | Where does this record sit in the log order? | A log or partition |
| `eventId` | Is this the same event being resent? | System-wide or business scope |
| `transactionId` | Which transaction do these records belong to? | A transaction, potentially spanning multiple records |
| `aggregateId` | Which entity does this record affect? | An account, order, or business entity |
| `revision` | Which version of a specific entity is this? | Per individual aggregate |
| `checkpoint` | How far has a consumer applied records? | One consumer on one log/partition |

For example, a `PaymentCaptured` event has a fixed `eventId`. If the caller retries after a timeout, the resent event keeps the same `eventId`, even if it gets written at a new sequence position depending on the architecture. A money-transfer transaction might contain two account update records and one commit marker; all three records can have distinct sequences while sharing the same `transactionId`.

An account's `revision` is not the same as the log-wide sequence. Two accounts might both be at revision 7 while the log is at sequences 1200 and 1201. Revision detects stale updates or conflicts on an entity; sequence establishes log order.

## 3. Placing Sequence in the Record Structure

A binary record can have a layout like this:

```text
+------------+---------+----------+------------+-------------+----------+
| magic      | version | length   | sequence   | eventId     | payload  |
+------------+---------+----------+------------+-------------+----------+
| checksum / record trailer                                         ... |
+-----------------------------------------------------------------------+
```

The specification must define:

- Whether sequence is 64-bit signed or unsigned and its byte order.
- The starting value of the sequence.
- Whether sequences are contiguous across committed records or gaps are allowed.
- Whether sequence is assigned before writing, during writing, or at the commit point.
- Whether sequence resets when creating a new log or continues across segments.
- Whether the checksum covers sequence, event ID, header, and payload.
- How newer versions handle sequences and event IDs.

For text logs like JSON Lines, the `sequence` field can be stored in each JSON object. Whether binary or text is used, the sequence must be inside the data covered by the checksum; if the sequence is altered without checksum coverage, readers can observe the wrong order.

## 4. Choosing Sequence Scope

There are two common models:

### Log-Wide Sequence

A single monotonically increasing counter for all records in a log. This is easy to replay and produces a single watermark. It fits well when there is a coordinated single writer or when all writers acquire a shared lock to assign sequences.

### Per-Partition Sequence

Each partition has its own sequence. For example, `orders-0` has sequences 1, 2, 3; `orders-1` also has sequences 1, 2, 3. Consumers store separate checkpoints for each partition. This increases parallel write capacity, though it provides no global order across partitions.

Do not substitute system timestamps for sequences. Clocks can move backward, two records can share the exact same timestamp, different machines have clock skew, and time resolution does not guarantee commit order. You can store `occurredAt` or `recordedAt` for observability, but the sequence is the protocol-verified order.

## 5. Assigning Sequences Correctly During Append

For a log with a single logical writer, a simple flow is:

1. Hold the exclusive writer lock.
2. Retrieve the verified `lastCommittedSequence`.
3. Compute the next sequence.
4. Serialize the record with that sequence.
5. Append the entire record and commit marker if required by the protocol.
6. Force according to the durability policy.
7. Update the in-memory counter and acknowledge the caller only after the commit succeeds.

Never let two writers both read `lastSequence = 50` and both create a record with sequence 51. One of those records will have a duplicate sequence. The lock must enclose reading the sequence, building the record, and appending/committing.

If appending or `force` reports an error, the commit status may be indeterminate: part or all of the record may have reached the filesystem. The writer must not continue incrementing its in-memory counter as if the transaction definitely failed. Stop writing, run recovery under an exclusive lock to scan verified records/commit markers, and only then determine the next sequence. Reusing the sequence of an uncommitted trailing record is safe only if the protocol defines sequences as unique among committed records and the tail is truncated/quarantined first.

Example of computing the next sequence:

```java
static long nextSequence(long lastCommittedSequence) {
    if (lastCommittedSequence < 0) {
        throw new IllegalArgumentException("Invalid last sequence");
    }
    if (lastCommittedSequence == Long.MAX_VALUE) {
        throw new IllegalStateException("Sequence space exhausted");
    }
    return lastCommittedSequence + 1;
}
```

Never let a `long` overflow and wrap around to negative or small numbers. When approaching exhaustion, create a new epoch/log generation or switch to a format with a different sequence range. Rollover must be explicitly specified so it never produces two records with the same identity.

## 6. Contiguous Sequences or Allowed Gaps?

A protocol can choose either rule:

| Rule | Meaning | Handling When a Gap Appears |
|---|---|---|
| Contiguous across committed records | Next record must be `previous + 1` | Halt replay and report missing/corrupted record |
| Intentional gaps allowed | Some sequences are reserved or skipped | Requires tombstone/skip marker or metadata explaining the gap |

For simple logs, contiguous sequences across committed records are easier to verify. The sequence of an incomplete trailing record is not considered committed; once the tail is recovered and truncated, that sequence may be reused if the protocol defines sequences as unique only among committed records.

If a system pre-reserves a block of sequences and crashes, gaps can appear. In that case, readers cannot distinguish valid gaps from lost records without metadata or skip markers. Document the rule explicitly rather than allowing gaps implicitly.

## 7. Identifying Applied Records Using Checkpoints

A checkpoint is a watermark indicating up to which sequence a consumer has applied the log. A snapshot might store:

```json
{
  "formatVersion": 2,
  "lastAppliedSequence": 1204,
  "state": {
    "account-A": 1000,
    "account-B": 2500
  }
}
```

On startup:

1. Read the snapshot and verify its version/checksum.
2. Extract `lastAppliedSequence`.
3. Scan the log from the beginning or from an appropriate checkpoint/index.
4. Skip records with sequences less than or equal to the checkpoint.
5. Apply new records in order and update the watermark in the state being built.
6. Save the new snapshot along with the watermark using a safe commit procedure.

If the snapshot already includes sequence 1204, record 1204 read again from the log must not be applied a second time. Record 1205 is the next record to process if the protocol requires contiguous sequences.

A checkpoint must be bound to the right log/partition and generation. A bare number like `1204` is insufficient if the application has multiple independent logs or if a log has been recreated from scratch.

## 8. Classifying Duplicates, Next Records, and Gaps

With contiguous sequences and a `lastAppliedSequence` checkpoint, the basic classification is:

| Condition | Classification | Action |
|---|---|---|
| `sequence <= lastAppliedSequence` | Already applied or stale record | Skip after verifying identity per policy |
| `sequence == lastAppliedSequence + 1` | Next record | Apply |
| `sequence > lastAppliedSequence + 1` | Gap | Halt or request recovery of missing records |
| `sequence <= 0` or out of domain | Invalid | Report corruption |

Illustrative code:

```java
enum ReplayDecision {
    DUPLICATE_OR_OLD,
    APPLY_NEXT,
    GAP
}

static ReplayDecision classify(long sequence, long lastAppliedSequence) {
    if (sequence <= 0 || lastAppliedSequence < 0) {
        throw new IllegalArgumentException("Invalid sequence");
    }
    if (sequence <= lastAppliedSequence) {
        return ReplayDecision.DUPLICATE_OR_OLD;
    }
    if (lastAppliedSequence == Long.MAX_VALUE) {
        throw new IllegalStateException("Sequence space exhausted");
    }
    if (sequence == lastAppliedSequence + 1) {
        return ReplayDecision.APPLY_NEXT;
    }
    return ReplayDecision.GAP;
}
```

In a real system, records older than the checkpoint can be skipped quickly if the checkpoint and snapshot have already been verified. If logs might be modified or segments assembled incorrectly, verify checksums, sequences, and generations before trusting the watermark.

## 9. Never Update the Checkpoint Before the State

A critical bug is persisting `lastAppliedSequence` before state changes are durably saved. Suppose the checkpoint advances to 1210, but the application crashes before persisting the state for record 1210. On restart, the reader sees checkpoint 1210 and skips that record, causing the change to be permanently lost.

The safe sequence for snapshots is to persist state and watermark as a single unit:

1. Apply records to the new state in memory.
2. Create a snapshot containing both state and the new `lastAppliedSequence`.
3. Write the snapshot to a temporary file.
4. Force and verify the temporary file.
5. Publish the new snapshot using a provider-safe replacement operation.
6. Consider the new watermark saved only after publication succeeds.

If a crash occurs before the new snapshot is published, the old snapshot still has the old state and old checkpoint; the record will be replayed. If a crash occurs after the new snapshot is published, both state and checkpoint advance together. Bundling them in one snapshot prevents the checkpoint from getting ahead of the state.

## 10. Two Crash Windows When Applying a Record

Suppose a consumer receives record sequence 1211:

| Crash Timing | What Can Happen | Design Mitigation |
|---|---|---|
| After updating state but before saving checkpoint | Replays 1211 and risks applying it twice | State + checkpoint in the same snapshot or idempotent operations |
| After saving checkpoint but before updating state | Record is skipped even though state did not change | Never save checkpoint before state |
| While writing temporary snapshot | Incomplete temp file; old snapshot remains active | Write temp, force, validate, publish |
| After publishing new snapshot | Both new state and checkpoint coexist if in the same snapshot | Replay starts after the new watermark |

For purely in-memory state, a process crash loses that state; on restart, state is rebuilt from the old snapshot and log replay. For external state such as databases, emails, or APIs, already-executed effects cannot be automatically rolled back; idempotency or transactions on the target system are required.

## 11. Idempotency Makes Replay Safe

An idempotent operation can be executed multiple times while leaving the final outcome identical to executing it once. For example:

- Setting `status = PAID` can be idempotent if repeated assignment creates no new side effects.
- Incrementing `balance` by 100 is not idempotent: replaying twice adds 200.
- Sending an email or generating an invoice usually creates new side effects each time.

For non-idempotent operations, processed events must be identified by `eventId` or transaction ID, and deduplication markers must be stored alongside the updated state. An inbox/deduplication table can retain applied event IDs; updating the state and recording the event ID must occur within the same transaction on the target storage.

Sequences skip old prefixes of the same log. Event IDs identify the same event being resent, even if it arrives via a retry or a different delivery path. The two mechanisms complement each other.

## 12. Exactly-Once Does Not Come from Sequences Alone

Suppose a consumer calls a payment API and then saves its checkpoint:

1. The payment API call succeeds.
2. The consumer crashes before the checkpoint is saved.
3. On restart, the consumer replays the record and calls the API again.

If the checkpoint is saved before calling the API, the opposite can happen: the checkpoint advances, but the consumer crashes before calling the API, causing the effect to be missed.

Therefore, sequences and checkpoints alone generally provide a foundation for at-least-once replay, not automatic exactly-once side effects. To avoid duplicate effects, the target system must support idempotency keys, transactional deduplication, or a transactional inbox/outbox protocol. For example, passing `eventId` as an idempotency key ensures the target API executes the effect once.

## 13. Multi-Record Transactions

A transaction may write multiple records:

```text
sequence=2101  BEGIN tx-88
sequence=2102  UPDATE account-A
sequence=2103  UPDATE account-B
sequence=2104  COMMIT tx-88
```

Each record has its own sequence, yet the application only applies the whole transaction when a valid commit marker is present. Distinguish:

- `lastValidSequence`: sequence of the last record with valid framing and checksum.
- `lastCommittedSequence`: last sequence belonging to a committed transaction.
- `lastAppliedSequence`: last sequence durably applied by a consumer.

These three watermarks can differ. If the log ends after `UPDATE account-A` and before `COMMIT`, the record may be byte-valid, yet the transaction is uncommitted. Replay must not apply that update on its own. Checkpoints should align with committed transaction boundaries, not merely byte-valid record boundaries.

## 14. Sequences and Event IDs on Write Retries

A request may be resent because the caller received no response even though the record was committed. There are two strategies:

1. **Keep event ID fixed:** each retry uses the same `eventId`; the writer checks a dedupe index so it does not append the same event again.
2. **Append again but detect duplicates during replay:** retries create a new record with a new sequence but the same `eventId`; consumers use the event ID to recognize the event has already been applied.

The first strategy reduces duplicate records in the log, but requires a dedupe index consistent with the log. The second preserves complete retry history, but requires consumers to maintain durable deduplication. Do not generate a new `eventId` on each retry if the goal is to recognize the same logical request.

## 15. Verifying Sequences When Scanning the Log

Readers should verify sequences alongside framing and checksums:

1. Read the full header.
2. Check magic, version, and length bounds.
3. Read the complete payload and checksum.
4. Verify the checksum covers the sequence field.
5. Check the sequence against log rules.
6. Only then pass the record to replay.

If sequences go backward, repeat, or jump illegally, halt replay and report an error. Do not reorder records by sequence on the fly because physical log order may be the actual commit order; reordering can mask corruption or protocol violations.

With multiple segments, each segment should have a header containing generation, partition ID, and `firstSequence`; the manifest records each segment's sequence range. The reader verifies segments are contiguous according to retention/compaction rules. Do not rely solely on filenames or timestamps to piece together order.

## 16. Checkpoints for Multiple Consumers

A single log may be read by multiple consumers at different speeds. Each consumer needs its own checkpoint:

| Consumer | Checkpoint |
|---|---:|
| Search indexer | 1204 |
| Analytics | 1180 |
| Notification worker | 1198 |

Do not share a single checkpoint if consumers apply records independently. The search indexer reaching 1204 does not mean analytics has processed up to that point.

If a log is partitioned, the checkpoint is typically a map from partition ID to sequence:

```json
{
  "consumer": "analytics-v2",
  "offsets": {
    "partition-0": 1204,
    "partition-1": 982,
    "partition-2": 1107
  }
}
```

Checkpoints must be persisted along with metadata identifying the log generation. If a partition is recreated or sequences reset while an old checkpoint remains, the consumer could skip new records. Thus, checkpoints must be tied to a partition identity/epoch rather than being just a bare integer.

## 17. Watermark-Based Compaction and Retention

When a log grows large, the application can create a snapshot and delete or archive old segments. Segments should not be deleted solely because a new snapshot was written. You must determine whether all required consumers have advanced past those sequences.

A retention watermark can be the minimum sequence across all guaranteed consumers:

```text
consumer A checkpoint = 1204
consumer B checkpoint = 1180
consumer C checkpoint = 1198

minimum required watermark = 1180
```

If consumer B needs to replay from the log, data after 1180 cannot be deleted without a snapshot or an alternative bootstrap mechanism. Abandoned consumers require expiration policies, dedicated snapshots, or re-registration from scratch.

Compaction should produce a new generation, verify the snapshot and manifest, and only then delete old segments per the retention policy. Backups must retain enough data to restore snapshots and required logs.

## 18. When Sequences Have Gaps or Non-Global Ordering

In multi-partition systems, sequence 105 in partition A does not necessarily occur before sequence 106 in partition B. Do not compare two sequences from independent spaces as if they were a global clock.

If business logic requires cross-partition ordering, an additional coordination mechanism is needed, such as a shared sequencer, transaction coordinator, or explicitly recorded causal metadata. Timestamps are observability metadata, not a replacement for an ordering protocol.

If a protocol allows skipped sequences, it needs a `SKIP` record or metadata confirming the sequence was skipped. Readers advance the watermark across a gap only with protocol-compliant proof; never jump arbitrarily to the highest seen sequence.

## 19. Example of Checkpoint-Based Replay

The following example illustrates replay logic for a single log with contiguous sequences and a checkpoint stored inside the snapshot:

```java
long lastApplied = snapshot.lastAppliedSequence();
State working = snapshot.state().copy();

for (LogRecord record : verifiedRecords) {
    ReplayDecision decision = classify(record.sequence(), lastApplied);

    switch (decision) {
        case DUPLICATE_OR_OLD -> {
            // Record is already in the snapshot; do not apply again.
        }
        case APPLY_NEXT -> {
            working.apply(record);
            lastApplied = record.sequence();
        }
        case GAP -> throw new IOException(
                "Missing sequence before " + record.sequence());
    }
}

Snapshot next = new Snapshot(working, lastApplied);
writeSnapshotAtomically(next);
```

`verifiedRecords` must consist of records that passed framing, checksum, sequence, and transaction commit validation. `working` is a temporary state copy; the application only publishes the new snapshot after the entire replay batch is valid. `writeSnapshotAtomically` must write state and watermark in the same snapshot, force, verify, and publish per the storage policy.

If a transaction spans multiple records, group records by transaction and call `working.applyTransaction(...)` only when the commit marker is valid. In that case, `lastApplied` advances only to the transaction's commit sequence.

## 20. Handling Checkpoint-Log Mismatches

At startup, detect the following situations:

| Situation | Interpretation | Resolution |
|---|---|---|
| Checkpoint lower than last log sequence | More records need replay | Replay portion after checkpoint |
| Checkpoint equals last log sequence | Snapshot is caught up with log | No further replay needed |
| Checkpoint higher than last log sequence | Snapshot may belong to another generation or log is missing data | Halt and verify generation/backup; do not accept blindly |
| Checkpoint falls mid-transaction | Snapshot is not on a commit boundary | Reject or recover per transaction protocol |
| Partition ID/epoch mismatch | Checkpoint does not belong to current log | Bootstrap/recover per policy |
| Same sequence but different event ID/payload | Duplicate sequence or altered data | Report corruption/conflict |

If the log was compacted and old segments were deleted, a checkpoint higher than the first remaining sequence may be valid. In that case, the manifest/snapshot must prove the generation and retained sequence range. Do not apply a naive "checkpoint higher than log end is always wrong" rule while ignoring compaction metadata.

## 21. Testing Duplicates, Gaps, and Crashes

Create fixtures and test at least these cases:

| Case | Expected Outcome |
|---|---|
| Sequences 1, 2, 3 in order | All three records replayed |
| Replaying a sequence already in checkpoint | Skipped; state does not change again |
| Exact next sequence | Applied and watermark advances |
| Sequence jumps from 10 to 12 when contiguous required | Gap reported; checkpoint does not advance past 11 |
| Duplicate sequence with different payload | Conflict/corruption reported |
| Event ID resent with new sequence | Deduplicated by event ID if protocol requires |
| Crash before snapshot is published | Old snapshot used and records replayed |
| Crash after state+checkpoint snapshot is published | Replay starts after new checkpoint |
| Checkpoint written before state (faulty fixture) | Unsafe design detected; no skipped records |
| Transaction missing commit marker | Transaction not applied |
| Two writers assigning the same sequence | Writer lock must prevent duplicate sequences |
| Sequence overflow | Reports sequence space exhaustion or epoch rollover |
| Consumer on new partition with old checkpoint | Detects epoch/partition mismatch |

Crash tests should terminate the process between apply, snapshot write, force, and publish points. Process killing does not fully simulate OS crashes or power loss; if durability must be proven at those levels, test on appropriate VMs/filesystems/hardware.

## 22. Observability and Operations

Useful metrics:

- `lastCommittedSequence`: last committed sequence in the log.
- `lastAppliedSequence`: each consumer's watermark.
- `consumerLag`: difference between last log sequence and consumer checkpoint within the same partition/epoch.
- Count of skipped duplicates.
- Count of gaps or sequence conflicts.
- Count of deduplicated event IDs.
- Replay duration and checkpoint write duration.
- Log and snapshot generation/partition IDs.

Do not compute lag by subtracting sequences from two different partitions. Do not log sensitive payloads; sequence, event ID, and transaction ID are generally sufficient for tracing.

If duplicates spike, check retry policies, timeouts, and checkpoint save boundaries. If gaps appear, check writer concurrency, segment rotation, retention, and corruption. If consumer lag grows, check replay speed, external side effects, and snapshot write cost.

## 23. Design Checklist

Before taking sequences and checkpoints to production, confirm:

- Sequence scope is clearly defined: log-wide or per-partition.
- Sequence is stored inside the record and covered by the checksum.
- Writers are coordinated when assigning sequences and appending.
- Contiguity/gap rules are specified.
- Sequences cannot overflow or reset without an epoch.
- Event ID, transaction ID, and aggregate revision each serve a distinct purpose.
- Readers classify duplicates, next records, and gaps.
- Checkpoints are bound to log generation/partition identity.
- State and `lastAppliedSequence` are published as a single unit.
- Multi-record transactions advance the checkpoint only after the commit marker.
- External side effects use idempotency keys or target-side deduplication.
- Each consumer has its own checkpoint.
- Compaction retains data required by consumers and backups.
- Tests cover duplicates, gaps, retries, crashes, and checkpoint mismatches.

Sequence numbers establish a verifiable order for records in a log; event IDs identify the same event; transaction IDs group changes that must commit together; checkpoints track how far a consumer has applied changes. By persisting state and checkpoint in the same snapshot, replaying from valid logs, and using idempotency for side effects, an application can handle post-crash replays without erroneously applying a change multiple times. These rules turn sequences from a bare number attached to a record into a verifiable part of the storage and recovery protocol.
