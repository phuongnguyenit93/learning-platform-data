# Coordinating Snapshots with the Applied Position in the Log

A snapshot enables an application to restore state quickly without replaying the entire log from the beginning. For a snapshot to serve as a reliable starting point, it must store alongside the data state a marker indicating **up to which position in the log records have been fully applied**. On startup, the application loads the snapshot and replays only the records after that marker.

This marker is commonly called the `applied position`, `applied-through sequence`, or `checkpoint`. It is not synonymous with the last position written to the log. A record may have been appended and forced to disk without yet being applied to the captured state. If a snapshot mistakenly records the appended position instead of the applied position, recovery may miss updates. If the snapshot records a marker lower than the actual state, recovery may apply an operation twice.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file-based persistence in Java using `Path`, `Files`, record formats, and directory organization. Snapshots must coordinate with append-only logs, atomic writes, checksums, writer locking, retention, backups, and crash testing. The goal is to produce a consistent, verifiable checkpoint that can be used to resume replay accurately from the remaining log.

After this lesson, learners can:

- Distinguish the written log position from the applied log position.
- Choose an inclusive or exclusive marker convention and apply it consistently.
- Capture state together with the applied position at a consistent cut.
- Store generation, log identity, sequence, and checksum in the snapshot.
- Publish a snapshot safely before updating the active pointer.
- Recover by loading the snapshot and replaying the log portion after the checkpoint.
- Delete only log segments covered by the snapshot and no longer needed by any consumer.
- Handle segmented logs, multiple partitions, duplicate records, gaps, and corrupted snapshots.
- Test crashes at every write, force, rename, and truncate boundary.

## 1. Snapshots and Logs Solve Two Different Parts

The log stores the history of operations in order. The snapshot stores a state representation computed from a prefix of that history.

For example, the log contains the following records:

    LSN 101: create account A
    LSN 102: deposit 500 into account A
    LSN 103: withdraw 120 from account A
    LSN 104: create account B

If the snapshot contains the state after applying record 102, the snapshot metadata must record an applied-through LSN of 102. During recovery:

- Restore the state from the snapshot.
- Skip LSN 101 and 102 because they are already reflected in the snapshot.
- Replay LSN 103 and 104 in exact order.

The final state must be equivalent to replaying all four records from an empty state.

A snapshot is not a copy of the log. It typically does not retain enough information to reconstruct history, audit trails, or answer every historical query. If the application requires full history, retain the log or a separate archive store per policy.

## 2. Distinguishing the Written Position from the Applied Position

A log writer may have appended multiple records to the file while the state machine has only applied up to an earlier record.

Suppose:

- The log has written and forced up to LSN 210.
- The in-memory state has completely applied up to LSN 208.
- LSN 209 and 210 are still pending processing.

A snapshot capturing the current state must record `applied-through = 208`. If it records 210, recovery will skip two operations not yet reflected in the snapshot.

Conversely, if the state has applied up to 210 while the snapshot records `applied-through = 208`, recovery may reapply 209 and 210. For non-idempotent operations such as adding to a balance, this corrupts the data.

Three concepts must be kept separate:

| Concept | Meaning |
| --- | --- |
| Appended position | The last record appended to the log |
| Durable/committed position | The last record guaranteed durable under the commit protocol |
| Applied position | The last record fully applied to the snapshotted state |

In a write-ahead log design, a record must be written durably before state based on that record is published as committed. The applied position can lag behind the durable position while the system processes a backlog. The snapshot must record the marker that actually matches its state payload.

## 3. Choosing a Clear Checkpoint Convention

A checkpoint can be expressed in two ways:

- Inclusive: the snapshot has applied every record up to and including LSN `N`. Recovery starts from records with LSN greater than `N`.
- Exclusive: the snapshot has applied every record with LSN less than `N`. Recovery starts from record `N`.

For example, a snapshot contains state up through LSN 500:

    appliedThrough = 500
    replay condition: record.lsn > appliedThrough

Do not mix both conventions in the same system. Field names should make the meaning explicit, such as `appliedThroughLsn` instead of a generic `position`.

### 3.1. If the Position Is a Byte Offset

For a binary log file, the checkpoint can store the byte offset right after the last applied record. The offset must lie on an exact record boundary, usually the first byte of the next record.

Do not store an offset without a segment identifier. When the log is rotated, offsets in each segment start back at zero. A complete position could be:

    logGeneration = 7
    segmentId = 42
    nextByteOffset = 8192

When possible, use a monotonically increasing LSN as the logical marker and additionally store segment/offset for physical location. An LSN makes recovery and retention less coupled to file rotation or movement.

### 3.2. If the Log Has Multiple Partitions

A snapshot spanning multiple log partitions requires a vector checkpoint:

    partition-0: appliedThrough = 1200
    partition-1: appliedThrough = 845
    partition-2: appliedThrough = 991

Do not replace the vector with a single maximum number. Each partition has its own ordering. If operations across partitions depend on each other, the snapshot also needs a consistent cut ensuring it never includes a downstream effect while omitting an upstream cause.

## 4. Snapshot and Log Invariants

A reliable design must uphold the following invariants:

1. The snapshot payload and the applied position describe the exact same state at the same logical point in time.
2. The applied position advances only after the corresponding operation has been fully applied.
3. Recovery replays only records after the checkpoint according to the chosen convention.
4. All records needing replay remain in an accessible log or archive.
5. A new snapshot must be written and verified before the active pointer points to it.
6. Only truncate the log after the snapshot and checkpoint-publishing metadata are durable.
7. A corrupted or incompatible snapshot must never be used as the basis for recovery.
8. Two writers must never concurrently update the snapshot pointer or truncate the log without a locking protocol.

The first two invariants are especially critical. If the payload reflects up to LSN 700 while metadata records 699, recovery may apply LSN 700 twice. If the payload only reflects up to 699 while metadata records 700, recovery skips an update.

## 5. Capturing a Consistent Cut Between State and Applied Position

The snapshot must read state and applied position as a consistent pair. Do not read state first, wait briefly, and then read position afterward while a writer continues updating.

Example bug:

1. The snapshot thread copies state when state has applied through LSN 40.
2. The writer applies LSN 41.
3. The snapshot thread reads `applied position = 41`.
4. The snapshot saves payload up to 40 while metadata records 41.

Recovery will skip LSN 41 and lose the update.

### 5.1. Capturing Under the Same Lock

If the writer updates state and applied position under the same JVM lock, the snapshot thread can acquire that lock to copy both:

    SnapshotInput captureSnapshot() {
        stateLock.lock();
        try {
            State immutableCopy = state.deepCopy();
            long applied = lastAppliedLsn;
            return new SnapshotInput(immutableCopy, applied);
        } finally {
            stateLock.unlock();
        }
    }

Updating state and `lastAppliedLsn` must also occur within the same critical section:

    stateLock.lock();
    try {
        applyRecord(record);
        lastAppliedLsn = record.lsn();
    } finally {
        stateLock.unlock();
    }

In the example, `deepCopy` must create an independent copy. If it only copies references to mutable maps/lists, serializing after releasing the lock can still read a mixed state.

### 5.2. Serializing Outside the Lock Using an Immutable Copy

Holding the lock throughout serialization of a large state can block the writer for too long. A common pattern is:

1. Acquire the lock.
2. Copy state into an immutable or copy-on-write structure.
3. Read `lastAppliedLsn` inside the same lock scope.
4. Release the lock.
5. Serialize and write the immutable copy to disk.

The snapshot remains consistent because payload and position are captured at the same point. New log records can continue being applied to the live state while the old snapshot is serialized.

### 5.3. Multi-Component Snapshots

If the state spans multiple files or aggregates, a mechanism is needed to create a consistent snapshot across all components. You can use a store-wide lock, barriers across writers, or a consistent-cut protocol. Do not arbitrarily pair file A captured at LSN 100 with file B captured at LSN 110 if they share interdependent invariants.

## 6. What Should the Snapshot Format Contain?

The snapshot needs enough metadata to verify which log it belongs to, which schema it uses, and how far into history it covers.

An envelope may contain:

    magic
    formatVersion
    snapshotGeneration
    storeId
    logId
    appliedThroughLsn
    createdAt
    payloadLength
    payloadChecksum
    payload

Meaning:

| Field | Purpose |
| --- | --- |
| magic | Identifies the snapshot file |
| formatVersion | Version of the envelope structure |
| snapshotGeneration | Distinguishes snapshot creations |
| storeId | Prevents loading a snapshot from another data store |
| logId | Confirms the snapshot belongs to the right log |
| appliedThroughLsn | Last inclusive applied marker |
| createdAt | Aids observability and diagnostics |
| payloadLength | Detects truncated files or wrong length |
| payloadChecksum | Verifies payload integrity |
| payload | Serialized state |

If multiple partitions are used, replace `appliedThroughLsn` with a vector checkpoint or equivalent structure. If the log has a generation/epoch, the snapshot must store that identity so it does not mistakenly replay a recreated log.

The checksum should cover both critical metadata and the payload, or use an envelope checksum covering every field that affects how the snapshot is interpreted. If only the payload is checksummed and the applied position is altered, the file may still pass checksum verification while recovery behaves incorrectly.

## 7. Writing Snapshots Safely

Do not overwrite the active snapshot directly. If the process dies mid-write, the only snapshot may become truncated. Write a new generation to a temporary file and publish it after verification.

General procedure:

1. Capture state and applied position consistently.
2. Serialize the new snapshot generation.
3. Write to a temporary file on the same filesystem as the snapshot directory.
4. Call `force` to flush file content and metadata per provider capability.
5. Read back or verify checksum, length, and metadata.
6. Rename the temporary file to an immutable generation name.
7. Force the directory if the platform/provider has a mechanism for it and durability requirements demand it.
8. Update the `CURRENT` pointer via temporary write and atomic replace.
9. Only after the checkpoint is durably published, evaluate retention for old logs.

Example file layout:

    snapshots/
      snapshot-000041.bin
      snapshot-000042.bin
      CURRENT

Do not reuse an existing generation name. Immutable generations allow recovery to fall back to an older snapshot if the new snapshot is corrupted or the pointer update is incomplete.

### 7.1. Forcing Snapshot Data

With `FileChannel`, `force(true)` can be used after writing:

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writeSnapshot(channel, snapshot);
        channel.force(true);
    }

`CREATE_NEW` avoids overwriting a temporary file from another run. Temporary names should be unique per generation or UUID. `force(true)` requests synchronization of file content and metadata under the provider contract; it does not automatically ensure parent directory metadata is durable on every OS. If durability requirements include ensuring the new filename survives power loss, verify how directory entries are synced on the deployment platform; Java has no single portable API guaranteeing directory `fsync` across all providers.

### 7.2. Verification Before Publication

Before the pointer points to the new generation, verify:

- Magic and format version are valid.
- Store ID and log ID match the current store.
- Payload length matches actual size.
- Checksum matches.
- Applied position does not exceed the valid durable/committed position.
- Payload can be deserialized and passes business invariant checks.

If verification fails, disqualify the new generation from use and retain the old snapshot.

## 8. Publishing Snapshots via the CURRENT Pointer

A safe approach is to keep snapshot generations immutable and use a small `CURRENT` file to point to the active generation:

    CURRENT.tmp -> write "snapshot-000042.bin"
    force(CURRENT.tmp)
    atomic replace CURRENT.tmp to CURRENT

On crash:

- If the new generation has not yet been published, `CURRENT` still points to the old snapshot.
- If the new generation is complete but `CURRENT` has not changed, the new snapshot is simply an orphan file; it can be inspected and used in subsequent recovery according to policy.
- If `CURRENT` has changed, the pointed-to generation must exist and pass verification.

Atomic rename requires the same filesystem and depends on the provider. Java may support `ATOMIC_MOVE`; if the provider does not support it, do not assume replacement remains atomic. You can use a journal for pointer updates or maintain two pointer/generation slots for recovery classification.

If it is unclear whether updating `CURRENT` succeeded, do not delete old generations or old logs. Read `CURRENT` back, verify the target, and decide based on the actual state.

## 9. Recovery: Loading the Snapshot and Replaying the Trailing Log

A typical recovery algorithm:

1. Read `CURRENT` and find the designated generation.
2. Verify the snapshot: magic, version, store/log identity, length, checksum, and schema.
3. If the snapshot is invalid, try the previous generation or initialize from another valid checkpoint.
4. Deserialize the payload into state.
5. Set `lastAppliedLsn` equal to `appliedThroughLsn` from the snapshot.
6. Locate the first log record with LSN greater than `appliedThroughLsn`.
7. Check ordering, continuity, and checksum of each record.
8. Apply records in exact order.
9. Update `lastAppliedLsn` only after apply completes.
10. Once replayed up to the durable log tail, verify invariants before allowing the application to accept new requests.

An older snapshot generation is only a fallback option if log segments from the old checkpoint up to the durable tail still exist and share the right log identity. If those segments have already been truncated, the old snapshot cannot by itself recover operations after it. Therefore, snapshot retention and log retention must be planned together.

Example:

    Snapshot:
      appliedThroughLsn = 500

    Log:
      498, 499, 500, 501, 502, 503

    Recovery:
      skip 498..500
      apply 501, 502, 503

Do not start replaying from the record whose LSN equals the checkpoint if the checkpoint is inclusive. An off-by-one bug can cause duplicates or lost data.

## 10. Handling Corrupted, Missing, or Gapped Logs

During replay, you may encounter:

- The last record partially written due to a crash.
- Record checksum mismatch.
- Duplicate LSNs.
- Skipped LSNs (gaps).
- Required segment deleted prematurely.
- Log generation mismatch with the snapshot.

The application must have explicit rules:

| Situation | Handling |
| --- | --- |
| Incomplete tail record with no valid records after it | May truncate uncommitted tail according to log format |
| Bad checksum in the middle of the log | Stop recovery and report corruption; do not skip and continue |
| Duplicate LSN | Verify duplicate/retry via idempotency; do not apply blindly |
| Missing LSN | Stop if log requires continuity; locate missing segment/archive |
| Log ID/generation mismatch | Refuse to replay that log |
| Snapshot checksum mismatch | Try older snapshot generation or verified backup |

Only truncate an incomplete tail when the format and commit protocol prove the trailing bytes do not form a committed record. Do not delete a corrupted record in the middle and continue, as that can mask data loss.

## 11. Why Retain Logs Until the Snapshot Is Durably Published?

Suppose a new snapshot has been written, yet `CURRENT` still points to the old snapshot. If the application deletes the log records covered by the new snapshot before durably updating `CURRENT`, a crash leaves:

- The old snapshot as the only checkpoint published by `CURRENT`.
- The logs needed to replay after the old snapshot already deleted.
- The new snapshot existing, yet unpublished or untrusted by recovery.

At that point, no complete recovery path remains.

Safe order:

    1. Capture consistent state + applied position.
    2. Write snapshot generation.
    3. Force and validate snapshot.
    4. Publish snapshot generation.
    5. Force/publish CURRENT pointer.
    6. Verify CURRENT points to valid snapshot.
    7. Only then consider deleting covered log segments.

Retention may keep one or more older snapshots as fallbacks. Logs may also need to be kept for replicas, backups, consumers, audits, or independent replay processes.

## 12. Determining Which Log Segments Can Be Truncated

For segmented logs, segment metadata should store the covered LSN range:

    segment-0001: firstLsn=1,   lastLsn=100
    segment-0002: firstLsn=101, lastLsn=200
    segment-0003: firstLsn=201, lastLsn=300

If the snapshot has applied up to LSN 250, segments 0001 and 0002 are completely covered by the snapshot. Segment 0003 still contains LSN 251..300 needed for recovery.

Consider deleting a segment only if:

- The snapshot checkpoint is published and verified.
- The segment's `lastLsn` is less than or equal to `appliedThroughLsn`.
- No reader, replica, or consumer still needs the segment.
- Required backups/archives have completed per policy.
- Log retention policy permits deletion.

Do not delete a segment merely because its name or timestamp is older than the snapshot. Rely on LSNs and verified metadata.

### 12.1. Retaining Older Segments for Rollback

If disk space permits, keeping a window of older logs or snapshot generations can support rollback if a logical bug is discovered in a new snapshot after publication. However, snapshot rollback is non-trivial if the system has already accepted new writes; you must know which logs remain for replay and avoid publishing a regressed state.

## 13. Coordinating Snapshots Across Multiple Logs or Partitions

When a state is updated from multiple independent logs, a single checkpoint cannot adequately describe progress.

Example:

    snapshot generation: 18
    log-A appliedThrough: 900
    log-B appliedThrough: 740
    log-C appliedThrough: 1120

The snapshot must store the position vector, and recovery must replay the remainder of each respective log.

### 13.1. Consistent Cuts for Dependent Operations

If a transaction creates a record in log A and then references it in log B, you cannot take a snapshot in a state that has applied the reference in B without applying the record in A. A barrier or protocol capturing causal relationships across logs is needed.

Options:

- A single global sequence for all operations.
- A coordinator broadcasting checkpoint barriers to all partitions.
- Recording dependencies or transaction commit markers sufficient for recovery to determine order.
- Pausing apply at a chosen boundary, capturing the position vector, and resuming.

Do not arbitrarily pick the maximum value in the vector as a single shared checkpoint.

### 13.2. Merging Snapshots from Multiple Sources

If merging snapshots from multiple shards, each snapshot must carry its own shard identity, generation, and checkpoint. Merging requires deterministic conflict rules: version, trusted timestamp, global sequence, or business rule. Do not use local machine timestamps as an absolute ordering when clocks across machines can skew.

After merging, create a new snapshot with metadata accurately describing the combined source checkpoints. If the merge produces a new state, do not pretend it belongs to a single LSN unless a corresponding global ordering exists.

## 14. Avoiding Duplicate Application and Lost Records

Checkpoints prevent replaying the log prefix already reflected in the snapshot, but recovery still needs to handle duplicates from retries, crashes, or log replication.

Measures:

- Each record has a unique LSN or event ID within the log scope.
- Apply and update the applied position under the same protocol.
- If an operation can be invoked again, design it to be idempotent or attach a deduplication key.
- Verify sequence continuity if required by the format.
- Do not advance the applied position before apply succeeds.

With an in-memory state machine, a crash loses both state and applied position in RAM; recovery starts from the durable snapshot and replays. If the applied position is stored separately on disk, updating it and the state must have a corresponding atomic/transactional protocol. Writing state first and position second can cause duplicates; writing position before state can cause lost updates.

### 14.1. Apply Must Have Clear Failure Boundaries

Not every `apply` function is automatically atomic. If `apply(record)` mutates part of a map and then throws an exception before finishing, `lastAppliedLsn` has not yet incremented, yet the in-memory state is partially modified. If the application catches the error and continues, retrying that record may apply part of the operation twice.

When apply fails, choose a clear policy:

- Perform changes on a copy or separate transaction before swapping the active state.
- Maintain reliable undo/rollback to restore state prior to apply.
- Mark the store unavailable, discard in-memory state, and rebuild from snapshot plus log.

Do not continue accepting writes or taking snapshots from a state known to be potentially half-applied. The applied position is only incremented after all changes of the record have completed.

## 15. Java Example: Writing the Snapshot Envelope

The following example illustrates data structures and checksums. This is condensed code; applications must define concrete serializers, payload limits, and byte order rules.

    record SnapshotMetadata(
            int formatVersion,
            long generation,
            String storeId,
            String logId,
            long appliedThroughLsn,
            long payloadLength,
            byte[] checksum) {}

    record SnapshotEnvelope(
            SnapshotMetadata metadata,
            byte[] payload) {}

The two `record` declarations use Java 16+ syntax. For Java 8 or Java 11, replace them with immutable classes having constructors, `final` fields, and corresponding accessors.

When serializing, compute the checksum over canonicalized metadata and payload. Do not serialize the `byte[] checksum` inside the very region being checksummed in a circular way. An easy-to-verify layout is:

    [magic]
    [format version]
    [generation]
    [store id length + bytes]
    [log id length + bytes]
    [applied-through LSN]
    [payload length]
    [payload checksum]
    [payload bytes]

When reading, bound lengths before allocating memory. Do not trust `payloadLength` from the file without checking that it falls within configured limits and does not exceed actual file size.

## 16. Java Example: Capturing and Writing a Snapshot Generation

The example below illustrates the capture sequence followed by writing a temporary file:

    SnapshotInput input = captureSnapshot();
    long generation = nextGeneration();
    Path temp = snapshotDir.resolve(
        "snapshot-" + generation + ".tmp"
    );
    Path published = snapshotDir.resolve(
        "snapshot-" + generation + ".bin"
    );

    byte[] payload = serializer.serialize(input.state());
    byte[] encoded = encodeEnvelope(
        generation,
        storeId,
        logId,
        input.appliedThroughLsn(),
        payload
    );

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(encoded);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }

    validateSnapshot(temp);
    Files.move(
        temp,
        published,
        StandardCopyOption.ATOMIC_MOVE
    );

After this step, the snapshot generation has an immutable name. `CURRENT` still needs to be updated via temporary write/force/atomic replace before treating the generation as the active checkpoint.

If `ATOMIC_MOVE` is unsupported, do not automatically fall back to a regular move and still claim atomic publication. You can use a pointer journal, two metadata slots, or another recovery protocol tested on the deployment provider.

## 17. Java Example: Replaying Correctly After a Checkpoint

A replay loop can be expressed as:

    long lastApplied = snapshot.appliedThroughLsn();

    for (LogRecord record : log.readFrom(lastApplied)) {
        if (record.lsn() <= lastApplied) {
            continue;
        }

        if (record.lsn() != lastApplied + 1) {
            throw new LogGapException(
                "Missing LSN after " + lastApplied
            );
        }

        apply(record);
        lastApplied = record.lsn();
    }

The example assumes contiguous LSNs and that `log.readFrom` may also return the record at the starting position. If the log allows sequence gaps or uses partitions, replace the check with the actual sequence rules. Update `lastApplied` only after `apply` succeeds.

If `apply` throws an error, stop recovery and preserve the snapshot/log for diagnosis. Do not proceed to the next record, as state machine ordering may already be broken.

## 18. Crash Testing and Fault Injection

Snapshot tests should simulate process termination at every boundary rather than just checking that the snapshot file exists.

| Crash Point | Possible Remaining State | Expected Recovery Outcome |
| --- | --- | --- |
| Before capture | Old snapshot and log | Use old snapshot |
| While writing temp | Incomplete temp | Discard temp, use old snapshot |
| After forcing temp, before validate | Temp may be complete | Use only if validation passes |
| After validate, before publishing generation | Valid temp | Use old snapshot; temp is an orphan |
| After publishing generation, before `CURRENT` | New generation and old pointer | Use old snapshot or adopt generation per policy |
| While writing `CURRENT.tmp` | Old pointer and partial temp | Use old pointer |
| After forcing `CURRENT.tmp`, before replace | Old pointer and new temp | Use old pointer |
| After replacing `CURRENT`, before truncate | New snapshot published, old log remains | Load new snapshot, replay trailing records |
| While truncating old segments | Portion of log may be missing | Safe only if checkpoint is durable and segments were accurately identified |
| During replay | Snapshot and log remain | Restart from snapshot and replay again |

### 18.1. Mandatory Tests

- Snapshot payload and applied position captured under the same lock/barrier.
- Writer continues applying while the snapshot copy is serialized.
- Crash after log append/force but before apply.
- Crash after apply but before updating applied position.
- Snapshot position lower or higher than payload to confirm the validator detects it.
- Bad checksums in metadata and payload.
- Snapshot belonging to a different `storeId` or `logId`.
- `CURRENT` pointing to a nonexistent file.
- Corrupted new snapshot while old snapshot remains valid.
- Log missing a segment after checkpoint publication.
- Duplicate LSNs and LSN gaps during replay.
- Multiple writers concurrently requesting snapshot or truncate.

### 18.2. State Equivalence Verification

An important test compares two ways of building state:

1. Replay the entire log from the initial state.
2. Load the snapshot at LSN `N` and replay the log portion after `N`.

Both results must be equivalent in business state, canonical checksums, or invariants. Run tests across multiple positions `N`, including right before and after critical update operations.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing last appended instead of last applied | Skips unapplied records | Capture applied position together with state |
| Snapshotting state and position at different times | Metadata does not describe payload | Capture under the same lock/barrier |
| Replaying from LSN equal to an inclusive checkpoint | Applies operation twice | Replay strictly greater than checkpoint |
| Replaying from LSN after an exclusive checkpoint | Skips one record | Define inclusive/exclusive convention clearly |
| Overwriting active snapshot directly | Crash destroys good snapshot | Write immutable generation then publish |
| Changing `CURRENT` before snapshot is durable | Pointer references incomplete file | Force and validate snapshot first |
| Truncating log before `CURRENT` is durable | Loses recovery path | Publish checkpoint first, truncate afterward |
| Checksumming payload only | Position metadata can be altered | Checksum critical metadata as well |
| Using offset without segment ID | Wrong replay after rotation | Store log generation/segment/offset |
| Using max LSN across multiple partitions | Misses per-partition progress | Store vector checkpoint |
| Skipping mid-log gaps or corruption | Produces incomplete state | Stop recovery and report error |
| Keeping only a single snapshot | No fallback if file corrupts | Retain old generations per retention |

## 20. Pre-Production Checklist

- [ ] Define applied position as inclusive or exclusive.
- [ ] Distinguish appended, durable/committed, and applied position.
- [ ] Capture payload and checkpoint at the same consistent cut.
- [ ] Snapshot contains store ID, log ID/generation, format version, and checksum.
- [ ] Write new snapshot generation to temp using `CREATE_NEW`.
- [ ] Force and verify snapshot before publish.
- [ ] `CURRENT` points only to complete generations.
- [ ] Recovery verifies snapshot before deserialization and replay.
- [ ] Replay the exact log portion after checkpoint and check sequences/gaps.
- [ ] Retain logs until the new checkpoint is durably published.
- [ ] Truncate by verified LSN/segment and consumer retention.
- [ ] Keep old snapshot or backup for fallback.
- [ ] Test crashes at all publish and truncate boundaries.
- [ ] Compare recovery from snapshot against replaying the full log.
- [ ] Expose metrics for snapshot generation, applied LSN, log tail, replay lag, and recovery duration.

Coordinating snapshots with the applied position turns a snapshot into a checkpoint with unambiguous meaning in the log history. When payload and applied marker are captured consistently, the snapshot is durably published before logs are truncated, and recovery validates and replays the exact remainder, the application can shorten startup time while preserving data integrity.
