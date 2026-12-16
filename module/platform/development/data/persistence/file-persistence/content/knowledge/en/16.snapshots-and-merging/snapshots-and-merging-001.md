# Snapshots and the Goal of Shortening Recovery

## 1. Why Are Snapshots Needed?

An append-only log records changes in order. When an application starts up, it can rebuild its state by reading the log from the beginning and applying each record. This approach is simple and can recover accurately, but startup time grows with the number of records that must be replayed.

For example, a service has written 80 million events. If every startup must read and apply all 80 million events, recovery time may exceed the downtime tolerated by the business.

A **snapshot** is a point-in-time capture of the application state at a defined log boundary. Instead of replaying from the beginning, the application loads the latest snapshot and then only replays records newer than that snapshot.

~~~text
Log:
  1  2  3  4  5  6  7  8  9  10  11  12  13  14  15
  |--------------------|----------------------------|
                       ^
                       Snapshot already includes record 10

Recovery:
  Load snapshot at sequence 10
  Replay records 11, 12, 13, 14, 15
~~~

A snapshot reduces the amount of work during recovery. It does not replace the log, checksums, force, locks, or backups. The log still needs to be retained long enough to recover from the snapshot to the current state.

## 2. Distinguishing Snapshot, Checkpoint, and Backup

These concepts are related but serve different purposes:

| Concept | Role |
| --- | --- |
| Snapshot | Stores application state at a sequence or logical point in time |
| Checkpoint | Records the processed/synced boundary for recovery or log management |
| Backup | An independent copy used when the original data is lost, corrupted, or inaccessible |
| Log | History of changes for replay, audit, or recovering the portion after a snapshot |

A snapshot on the same disk as the log is not an independent backup. If the device fails, both the snapshot and the log can be lost at the same time.

A checkpoint also does not necessarily contain the full state. It may only record the committed sequence or the last processed offset. A snapshot typically contains enough data to rebuild the application state without replaying the entire history.

## 3. Snapshot Sequence Is the Most Important Logical Boundary

Each log record should have a monotonically increasing sequence. The snapshot must record `lastAppliedSequence`: the last sequence that has been applied to the captured state.

Suppose the log has records from 1 to 100:

- A snapshot with `lastAppliedSequence = 80` means the snapshot state includes the exact changes up to record 80.
- During recovery, the application starts replaying from record 81.
- Do not replay record 80 because it is already included in the snapshot.
- Do not skip record 81 because it is not yet included in the snapshot.

Three sequences must be distinguished:

| Sequence | Meaning |
| --- | --- |
| lastAppendedSequence | Last record written through the channel |
| lastDurableSequence | Last record successfully forced according to policy |
| lastAppliedSequence | Last record applied to the logical state |

A snapshot should only capture a consistent state at a committed boundary. For a system using a write-ahead log, the snapshotted state must correspond to a valid log prefix that has been confirmed under the commit contract.

Do not take the highest sequence in the file and attach it to the snapshot if the actual state has not yet fully applied all records before that sequence.

With write-ahead logging, the order is typically: write the record to the log, force the log according to the commit policy, and only then apply the change to the state and confirm success. As a result, if the process stops after `force` but before `apply`, recovery can replay the record. If the architecture has speculative state applied before `force`, the snapshot must exclude the speculative portion and capture only the committed state.

## 4. A Snapshot Must Represent a Consistent State

Suppose the application state consists of three structures:

- Account map.
- Customer lookup index.
- Sequence counter.

If the snapshot copies each structure at different times while the writer continues updating, the capture might contain the post-transaction account but the pre-transaction index. Each individual file may be readable, but the overall state is no longer consistent.

A valid snapshot requires a **consistent cut**: all components reflect the same logical boundary.

There are several ways to create a consistent cut:

1. Pause the writer, wait for in-flight transactions to finish, capture the state and sequence under a lock, and then let the writer continue.
2. Use a read/write lock to block updates during the copy window.
3. Use immutable state, copy-on-write, or MVCC to snapshot a stable version while the writer continues creating new versions.
4. Use a storage engine or filesystem snapshot mechanism if all data and metadata are captured consistently.

The simplest approach is usually to briefly block the writer to create an immutable copy of the state. Serializing that copy to a file can happen after the writer resumes, as long as the copy is no longer mutated.

If the state consists of multiple structures or multiple files, the capture must lock them as a single unit. Do not capture the primary state at sequence `S` while capturing the index at sequence `S+1`. You can store the same generation ID and sequence in each component's metadata so the loader detects generation mismatches.

## 5. Choosing What Data to Store in a Snapshot

A snapshot typically needs to contain:

- Schema or format version.
- Snapshot generation ID.
- Last applied sequence.
- Payload containing the business state.
- Payload size.
- Checksum or digest.
- Metadata needed to restore indexes and data structures.
- Compatibility information for the application version.

Example envelope:

~~~text
+----------------------------------+
| Magic                            |
| Snapshot format version          |
| Generation ID                    |
| Last applied sequence            |
| Payload length                   |
+----------------------------------+
| Serialized application state     |
+----------------------------------+
| Checksum / digest                |
| End marker                       |
+----------------------------------+
~~~

A snapshot needs to be self-describing enough for the reader to know how to verify and decode it. You should not simply store a default Java-serialized object without a versioning strategy, class compatibility control, and input data protection.

CRC32C is suitable for detecting many accidental errors; SHA-256 can be used as a digest to check content during copy/restore. If intentional tampering must be detected, an unkeyed checksum or hash is not enough; use a MAC or digital signature and manage the corresponding keys.

If an index can be rebuilt from the primary data, you may omit storing the index in the snapshot. If the index is required for fast recovery, store it with the same generation and verify that it matches the snapshot's sequence.

## 6. Snapshot Versioning and Compatibility

The snapshot format outlives a single application deployment. Across multiple releases, object structures or schemas can change.

Store the version so the loader knows how to read it:

- The current version is supported directly.
- Older versions have explicit migrations.
- Newer versions that the application does not understand must be safely rejected.
- Do not ignore a required field simply because the loader does not recognize it.

An in-memory migration step can be used:

~~~text
Snapshot v1
    |
    v
Read and verify
    |
    v
Migrate v1 -> v2
    |
    v
Check invariants
    |
    v
Restore v2 state
~~~

Do not overwrite the original snapshot during migration. Create a new generation in the new format, force and publish it successfully, and only then evaluate retention for the old generation.

## 7. Creating Snapshots Without Blocking Writers for Too Long

If the state is small, an exclusive lock can be held while serializing the entire snapshot. This approach is easy to understand, but it blocks the writer for a long time when data is large.

For large state, split the work into phases:

1. **Capture:** under a lock or MVCC mechanism, create an immutable version of the state and record sequence `S`.
2. **Serialize:** write the immutable copy to a temporary file outside the lock.
3. **Publish:** force the snapshot file and publish the new generation.
4. **Release resources:** release the copy after writing completes.

~~~text
Writer
  |
  v
Commit records up to sequence S
  |
  v
Briefly block updates / take consistent view
  |
  +----> Capture state + S
  |          |
  v          v
Continue writing log   Serialize temp snapshot
                           |
                           v
                         force
                           |
                           v
                       publish generation
                           |
                           v
                       update manifest
~~~

Mandatory condition: the snapshot capture must correspond exactly to sequence `S`. If the writer has already applied record `S+1` to part of the state before capture, while metadata still records `S`, replay will apply `S+1` again and may create duplicate data.

## 8. Writing a Snapshot to a Temporary File

Do not write directly over a snapshot currently used for recovery. If the process crashes mid-write, the old snapshot may be lost or replaced by an incomplete file.

Write the new generation to a temporary file in the same directory, force its contents, and then publish via an atomic move. Generation names should be unique and never reused.

Example of writing serialized snapshot bytes:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishSnapshotFile(Path target, byte[] encoded)
        throws IOException {

    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();

    if (parent == null) {
        throw new IOException("Cannot determine snapshot directory");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, ".snapshot-", ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(encoded);
            int zeroWrites = 0;

            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);

                if (written == 0) {
                    if (++zeroWrites > 16) {
                        throw new IOException("No progress when writing snapshot");
                    }
                    Thread.yield();
                    continue;
                }

                zeroWrites = 0;
            }

            channel.force(true);
        }

        // target must be a new, unused generation name.
        // Generation allocation and name checking must be coordinated by the store lock.
        Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE);
        moved = true;

        syncDirectoryIfSupported(parent);
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException("Filesystem does not support atomic snapshot publish", e);
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}

static void syncDirectoryIfSupported(Path directory) throws IOException {
    // Must be implemented according to the target OS and filesystem.
}
~~~

The example assumes `encoded` already contains the header, payload, and checksum. For large snapshots, stream serialization directly into `FileChannel` and compute the digest incrementally instead of holding the entire snapshot in heap memory.

`force(true)` requests synchronization of the file's contents and metadata according to platform capabilities. An atomic move publishes the generation name in one step if the provider supports it. Renaming also involves directory metadata; Java SE does not provide portable directory `fsync` guarantees across all providers.

If `syncDirectoryIfSupported()` fails after the move, the new generation may already appear in the directory without confirmed metadata durability. The caller must report a commit failure, and recovery must inspect the manifest together with existing generations.

Creating parent directories with `createDirectories()` can also create additional directory entries. If the snapshot directory was just created and durability requirements include the newly created directory structure, the relevant directories must be synced using platform mechanisms; forcing the snapshot file does not automatically sync all parent directories.

## 9. Publishing Snapshots with a Manifest

Do not let the reader pick the snapshot file with the newest timestamp on its own. Timestamps can change during copy/restore, and a new generation may not yet be completely published.

Use a manifest or pointer file to identify the active snapshot:

~~~text
snapshots/
  snapshot-000041.dat
  snapshot-000042.dat
  snapshot-000043.tmp
  current.manifest
~~~

Example manifest:

~~~text
formatVersion=1
generation=42
snapshotFile=snapshot-000042.dat
lastAppliedSequence=850000
payloadChecksum=...
~~~

Publish workflow:

1. Create a new snapshot generation with a unique name.
2. Write the full payload, header, checksum, and footer.
3. Call `force(true)` on the snapshot.
4. Close the channel and atomically move to the official generation name.
5. Sync the directory if the platform supports it and the durability contract requires it.
6. Write the new manifest to a temporary file.
7. Force the temporary manifest file.
8. Atomically move to replace the current manifest.
9. Sync the directory.
10. Only after the manifest is published, confirm the snapshot generation as current.

The manifest must point to a snapshot that already exists and has been verified. Do not update the manifest before the snapshot generation has been written and forced successfully.

If a crash occurs after step 4 but before step 8, the new snapshot may be an orphan. Recovery still uses the old manifest; orphans can be inspected and cleaned up later. If a crash occurs after step 8, recovery reads the new manifest and verifies the pointed-to snapshot.

When replacing `current.manifest`, test `ATOMIC_MOVE` behavior on the actual provider. Some providers have specific rules when the destination already exists and how replacement options are handled. You can use immutable manifest generations and a small pointer updated under a platform-appropriate protocol.

## 10. Recovering from a Snapshot and Replaying the Remaining Log

At startup, the application needs to load the published snapshot and replay the portion of the log after the snapshot sequence.

Procedure:

1. Acquire an exclusive store lock during recovery.
2. Read the current manifest.
3. Open the snapshot pointed to by the manifest.
4. Check magic, version, generation, length, and checksum.
5. Restore the logical state and obtain `lastAppliedSequence = S`.
6. Find the first log record with sequence greater than `S`.
7. Replay records in order, verifying framing and checksums.
8. Verify sequence continuity according to policy.
9. Mark the application ready after replaying up to the committed tail.
10. Release the lock and allow writers/readers to operate.

Java pseudocode:

~~~java
Snapshot snapshot = snapshotStore.loadAndVerifyCurrent();
state.restore(snapshot.getState());

long lastApplied = snapshot.getLastAppliedSequence();

for (LogRecord record : log.readCommittedAfter(lastApplied)) {
    long expected = Math.addExact(lastApplied, 1);

    if (record.getSequence() != expected) {
        throw new IOException("Log sequence is not contiguous");
    }

    state.apply(record);
    lastApplied = record.getSequence();
}
~~~

`readCommittedAfter()` must return only records that are valid according to log framing and commit policy. If the log has batch commit markers, do not replay an uncommitted batch.

If the current snapshot is invalid, the application may try the previous generation if manifest/retention still keeps it and that generation has been verified. If there is no valid snapshot, it may replay from the beginning if the log is still complete. Do not skip a bad checksum and continue from the next record as if the data were still consistent.

The fallback policy must retain enough log from the fallback snapshot's sequence plus one up to the current committed tail. Keeping an old snapshot whose follow-on log has already been deleted does not produce a valid recovery path.

## 11. Crash State Matrix During the Snapshot Process

| Crash Point | Possible State | Recovery Action |
| --- | --- | --- |
| During capture | No complete snapshot file yet | Discard unpublished capture; use old snapshot |
| While writing temporary file | `.tmp` file missing bytes | Do not read as current snapshot; clean up after verification |
| After write, before force | Contents may still be only in cache | Do not publish generation |
| After force, before atomic move | Temporary file requested to sync | Use old manifest; inspect or clean up temp |
| After move, before manifest update | New generation exists, old manifest | Use old generation; new generation is an orphan |
| While writing temporary manifest | Temporary manifest may be incomplete | Keep old active manifest |
| After manifest force, before move | Temporary manifest may be durable but not yet current | Continue using old manifest |
| After manifest move, before directory sync | New manifest visible at runtime; name durability depends on filesystem | Verify generation after reboot |
| After successful directory sync | Snapshot and pointer requested to sync | Load new snapshot and replay log after `S` |

The table describes the design model; actual behavior depends on the filesystem, device, and provider. Test on the deployment environment.

## 12. Choosing When to Create a Snapshot

Snapshots can be triggered by:

- Time interval, e.g., every 15 minutes.
- Number of new records since the previous snapshot.
- Log bytes added.
- Estimated replay time exceeding the budget.
- Operational events such as backup or schema upgrade.
- Before deleting old log segments.

Do not rely solely on a timer. Under very high load, 15 minutes can produce millions of records to replay. Under low load, taking a snapshot every minute wastes I/O without significantly reducing recovery time.

A combined policy can be:

~~~text
Create snapshot when the first condition is true:
  recordsSinceSnapshot >= MAX_RECORDS
  OR bytesSinceSnapshot >= MAX_BYTES
  OR estimatedReplayTime >= RECOVERY_BUDGET
  OR elapsedTime >= MAX_INTERVAL
~~~

After creating a snapshot, record sequence `S` and relevant metrics. Use actual measurements to tune thresholds rather than picking fixed values by guesswork.

## 13. How Snapshots Shorten Recovery Time

Recovery time can be approximated as:

\[
T_{recovery} \approx T_{loadSnapshot} + N_{tail} \times T_{applyRecord} + T_{validation}
\]

Where:

- `T_loadSnapshot`: time to read, verify, and restore the snapshot.
- `N_tail`: number of log records after the snapshot sequence.
- `T_applyRecord`: average time to apply one record.
- `T_validation`: time to verify sequences, checksums, and invariants.

Example:

- Replaying all 50 million records takes 20 minutes.
- Loading and restoring the snapshot takes 30 seconds.
- The log tail after the snapshot has 500 thousand records, taking 12 seconds to replay.
- Total recovery is roughly 42 seconds, excluding other startup steps.

This is only an estimate. Large snapshots can spend time decoding, allocating memory, or building indexes. Measure on real data and target hardware.

## 14. Distinguishing RTO and RPO When Choosing Snapshot Cadence

Snapshots primarily help reduce recovery time (RTO). They do not by themselves determine how much data may be lost (RPO).

- **RTO:** maximum time for the service to return to operation.
- **RPO:** maximum data window that can be lost after an incident.

If the log is forced under policy and still exists, the application can recover every committed record after the snapshot by replaying. Therefore, an older snapshot does not mean data loss; it only increases the amount of log that must be replayed.

RPO depends on durability policy, replication, backups, and failure type. Snapshot cadence primarily affects the length of the log tail and therefore affects RTO.

When designing:

1. Set an RTO budget.
2. Measure snapshot load time.
3. Measure replay speed on a representative workload.
4. Calculate the maximum number of records that can be replayed within the budget.
5. Choose snapshot thresholds so the tail does not exceed that level.
6. Ensure required logs are retained and forced according to RPO requirements.

## 15. Full Snapshots vs. Incremental Snapshots

A **full snapshot** stores the entire state at sequence `S`. It is easy to load and does not depend on previous snapshots, but it generates more I/O and storage usage.

An **incremental snapshot** stores only changes since a base snapshot. It saves storage space but creates a dependency chain:

~~~text
Full snapshot G10
       |
       v
Incremental G11
       |
       v
Incremental G12
       |
       v
Incremental G13
~~~

Recovery must load the full snapshot and then apply each incremental in the exact order. If one incremental is missing or corrupted, subsequent generations may become unusable.

A common policy is to periodically create a full snapshot, with incrementals in between. Incremental metadata needs to contain:

- Base generation.
- Previous generation.
- Start and end sequences.
- Checksum.
- Schema version.
- Delta application rules.

Do not delete the base full snapshot while incrementals still depend on it. If you want simpler retention and predictable recovery times, periodic full snapshots are usually easier to operate.

## 16. Multi-File Snapshots and Indexes

Application state may span multiple files:

~~~text
snapshot/
  state.dat
  customer-index.dat
  account-index.dat
  metadata.dat
~~~

If each file is published separately, a reader might see `state.dat` from the new generation alongside an index from the old generation. The entire group must be published as a unified generation.

One approach is to place each generation in its own directory:

~~~text
snapshots/
  generation-000041/
    state.dat
    index.dat
    metadata.dat
  generation-000042/
    state.dat
    index.dat
    metadata.dat
  current.manifest
~~~

Write the entire generation into a temporary directory, force each file, verify checksums, and then publish the generation and update the manifest. Atomic directory moves are not uniformly supported across all providers; a manifest pointer to an immutable generation is usually easier to control.

If an index can be rebuilt from `state.dat`, you can store only the primary state and rebuild the index after restore. In return, recovery time will increase. Decide based on RTO and storage cost.

## 17. When Can Old Logs Be Deleted After a Snapshot?

Do not delete logs simply because a new snapshot has just been written. You must verify that the snapshot has been published and is recoverable.

A safe procedure:

1. Capture state at sequence `S`.
2. Write the new snapshot generation.
3. Force the snapshot and publish the generation name.
4. Update the manifest pointing to snapshot `S`.
5. Force the manifest and sync the directory if supported by the platform.
6. Read back the snapshot and verify its checksum.
7. Ensure a fallback snapshot or backup exists according to policy.
8. Only then consider deleting log segments whose last sequence does not exceed `S`.
9. Update retention metadata and sync directory changes as required.

If falling back to a previous snapshot generation is required, do not delete the segments that generation needs for replay. If you cannot retain enough logs for fallback, verify an independent backup or another recovery path before removing old generations/segments.

If a crash occurs after snapshot publication but before log deletion, leftover logs do not cause data loss; they only consume extra space. If logs are deleted before the snapshot is durably published, the system can lose both the snapshot and the logs needed to rebuild the state.

A local snapshot also does not replace an independent backup. For critical data, copy the snapshot and required logs to another device or failure domain.

## 18. Multiple Processes and Concurrent Snapshots

If multiple processes can update the same store, snapshot capture and manifest publication must be coordinated using the same locking protocol as the writer.

Options include:

- A single writer process and a snapshot coordinator.
- `ReentrantLock` inside the JVM combined with `FileLock` on a stable lock file.
- A sequence/epoch allocated under an exclusive lock.
- Immutable generations so readers do not read files being written.

The minimum critical section must guarantee:

- State capture and `lastAppliedSequence` belong to the same consistent cut.
- No two snapshot generations are published with the same ID.
- The manifest is not overwritten concurrently by two processes.
- Retention does not delete a generation still used by a reader or backup job.

Do not lock directly on a snapshot generation file that will be renamed. Use a separate, stable lock file. Do not delete the lock file after releasing the lock.

## 19. Observing and Measuring Snapshots

Metrics to track:

| Metric | Meaning |
| --- | --- |
| snapshot_generation | Current generation |
| snapshot_last_sequence | Sequence included in the snapshot |
| snapshot_duration_ms | Time to capture and serialize |
| snapshot_bytes | Snapshot size |
| snapshot_write_errors_total | Errors when creating or publishing snapshots |
| snapshot_validation_errors_total | Checksum/schema errors when reading |
| records_since_snapshot | Number of records since the snapshot |
| bytes_since_snapshot | Log volume since the snapshot |
| estimated_replay_seconds | Expected replay duration |
| recovery_duration_ms | Total recovery time |
| recovery_replayed_records | Number of replayed records |
| snapshot_orphans_total | Generations not referenced by the manifest |
| snapshot_fallback_total | Number of times an older generation had to be used |

Alert when:

- `estimated_replay_seconds` exceeds the RTO budget.
- New snapshots fail repeatedly.
- `snapshot_last_sequence` does not advance while the log grows.
- The manifest points to a missing snapshot or one with a bad checksum.
- Snapshot size grows abnormally.
- Recovery frequently falls back to an older generation.

## 20. Testing Snapshots and Recovery

| Scenario | What to Verify |
| --- | --- |
| Empty state snapshot | Loader restores initial state properly |
| Capture while writer is active | State and sequence belong to the same consistent cut |
| Crash while writing temp | Old snapshot remains usable |
| Crash after force, before move | Manifest still points to old generation |
| Crash after move, before manifest | New generation is an orphan; old generation is still used |
| Crash while writing temp manifest | Current manifest is not corrupted |
| Crash after manifest publish | Recovery verifies new snapshot |
| Bad snapshot checksum | Reject and fall back according to policy |
| Old snapshot version | Migrate or reject in a controlled way |
| Log after snapshot sequence | Replay starts cleanly at `S+1` |
| Log has missing/duplicate sequence | Recovery detects the error |
| Multi-file snapshot | Components share the same generation |
| Post-snapshot retention | Do not delete logs before snapshot is verified |
| Incremental missing base | Recovery does not apply delta erroneously |
| Restore from backup | Can restore on a different directory/machine |

Fault injection tests should be performed at write, force, move, and manifest update points. Killing a process only simulates a process crash; verifying power-loss durability requires a test environment capable of resetting the VM or target device and filesystem.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Snapshot does not record sequence | Unclear where to start replay | Store `lastAppliedSequence` |
| Capturing state and sequence at different times | Replay misses or duplicates records | Create a consistent cut |
| Overwriting active snapshot directly | Crash may destroy the old snapshot as well | Immutable generation + temp + publish |
| Selecting snapshot by timestamp | May pick an uncommitted generation | Use verified manifest/pointer |
| Updating manifest before snapshot | Manifest points to unready file | Force and publish snapshot first |
| Deleting logs right after serialization | Snapshot may not be durable yet | Publish and verify snapshot before retention |
| Not versioning snapshots | Unreadable after upgrade | Include schema version and migration |
| Snapshot only contains primary state, missing required index | Inconsistent recovery | Store index with same generation or rebuild |
| Using local snapshot as backup | Both log and snapshot lost on device failure | Maintain independent backups |
| Snapshotting too frequently | Increases I/O and write amplification | Set thresholds based on replay budget |
| Snapshotting too infrequently | Recovery must replay too much | Monitor tail and RTO |
| Incremental without retaining base | Cannot reconstruct delta chain | Manage dependencies during retention |

## 22. Pre-Deployment Checklist

| Question | Required Outcome |
| --- | --- |
| Which sequence does the snapshot represent? | Explicit `lastAppliedSequence` |
| Are state and sequence from the same consistent cut? | No partial updates |
| Does the snapshot have a format version? | Migration or safe rejection exists |
| Does the payload have length and checksum? | Detects truncated or corrupted files |
| Is it written to a temporary file? | Old snapshot remains safe on crash |
| Is the snapshot forced before publish? | Contents requested to sync |
| Is there a manifest/pointer? | Reader knows the committed generation |
| How is the manifest forced and published? | Clear commit ordering exists |
| Does recovery start from `S+1`? | No duplicate or missed replay |
| Are necessary logs retained? | Can replay up to present |
| Is a multi-file snapshot consistent? | All files belong to the same generation |
| Does retention wait for snapshot verification? | No premature data deletion |
| Is there a fallback snapshot? | Recovery path exists if new generation is corrupted |
| Is there an off-domain backup? | Local snapshot is not treated as a backup |
| Has recovery duration been measured? | Meets RTO budget |
| Have crashes been tested at each publish step? | Actual recovery evidence exists |

A snapshot is a fresh starting point for the recovery process. When it holds a consistent state along with the last applied sequence, and is written and published in a durable order, the application can load the snapshot and replay the remaining log instead of processing the entire history. Choosing the snapshot cadence should be based on the RTO budget, replay speed, and snapshot creation cost; RPO still must be protected through commit policies, logs, and separate backups.
