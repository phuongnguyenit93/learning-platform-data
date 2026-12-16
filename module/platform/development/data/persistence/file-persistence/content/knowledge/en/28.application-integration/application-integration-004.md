# Data Validation and Recovery Readiness at Startup

An application using a file store must not start accepting write requests the moment its process launches. Data may be left in an incomplete state because the previous run was killed, lost power, or ran out of disk space mid-operation. A pointer may have been updated before its confirmation log was written; the last record may be truncated; an index may lag behind its segment; a generation may still be in staging; or another process may still hold write ownership.

Startup recovery is the procedure that brings the store from an undetermined state back to a consistent state where the application can safely serve traffic. The procedure must acquire a recovery lock, verify metadata and data, replay committed log entries, handle incomplete tails per the commit protocol, verify indexes and invariants, and only then open readiness for traffic.

A critical distinction is separating **uncommitted data caused by a crash** from **committed data that has been corrupted**. The former can be resolved by discarding the uncommitted tail according to the protocol. The latter requires halting, quarantining, or restoring from a trusted copy; never truncate silently to mask corruption.

## Goals and Startup Completion Criteria

Before accepting requests, the application must prove:

- The store root is in the expected location and accessible under policy.
- Only one process performs startup recovery or holds exclusive write access.
- `CURRENT` points to a generation published under the commit protocol.
- The manifest is valid, format-compatible, and references existing files.
- Segments/snapshots have valid sizes, sequences, and checksums.
- The WAL/journal has been replayed up to the durable commit boundary.
- Indexes match the authoritative source data or have been rebuilt.
- No transactions remain with unresolved commit/abort decisions.
- Key store invariants are verified.
- Serving readiness is announced only after all mandatory steps succeed.

If any criterion cannot be proven, startup must keep the store unavailable or read-only according to policy. Never enable writes simply because objects finished initializing or the HTTP port bound successfully.

## Startup State Machine

A state machine makes clear which steps have completed and which can be retried:

| State | Work performed | Transition |
|---|---|---|
| `NEW` | Initialize configuration and logger | `LOCKING` |
| `LOCKING` | Acquire exclusive process/store lock | `DISCOVERING` |
| `DISCOVERING` | Read `CURRENT`, catalog, and journal | `VALIDATING` |
| `VALIDATING` | Validate manifest, segments, and checksums | `RECOVERING` |
| `RECOVERING` | Replay commit log, reconcile transactions | `REBUILDING` |
| `REBUILDING` | Verify or rebuild indexes/caches | `VERIFYING` |
| `VERIFYING` | Check invariants and sequence continuity | `READY` |
| `DEGRADED_READ_ONLY` | Permit safe read operations only | `READY` or `FAILED` |
| `FAILED` | Do not serve untrusted data | Requires intervention or controlled retry |

Example flow:

~~~mermaid
flowchart TD
    A[Process starts] --> B[Acquire store lock]
    B --> C[Read CURRENT and catalog]
    C --> D[Validate manifest and files]
    D --> E[Recover committed journal records]
    E --> F[Validate or rebuild indexes]
    F --> G[Check store invariants]
    G --> H{All checks pass?}
    H -->|Yes| I[Mark READY]
    H -->|Read-only policy| J[Mark DEGRADED_READ_ONLY]
    H -->|No| K[Keep unavailable and report]
~~~

Every state transition should emit an event log and measurable duration. If the process restarts mid-`RECOVERING`, the next run must read journals and checkpoints to resume idempotently rather than relying on in-memory state from the dead process.

## Locking the Store Before Recovery

Recovery may truncate logs, update checkpoints, rebuild indexes, or publish generations. Two processes running concurrently could replay the same records, delete the same files, or overwrite `CURRENT`. Therefore, acquire the startup lock before reading and mutating recovery metadata.

Key principles:

- Provision the lock file in a trusted managed directory with a stable identity.
- Never delete and recreate the lock file while another process might hold a handle.
- All writers, recovery tools, backup tools, and maintenance jobs must follow the same protocol.
- If the lock is busy, a second process waits up to a deadline or aborts startup; never bypass it.
- Log the instance ID, process ID, lock resource, and fencing epoch.
- `FileLock` is typically advisory; it does not block processes that ignore the protocol.

### Java Example: Acquiring an Exclusive Startup Lock

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class StoreStartupLock implements AutoCloseable {
    private final FileChannel channel;
    private final FileLock lock;

    private StoreStartupLock(FileChannel channel, FileLock lock) {
        this.channel = channel;
        this.lock = lock;
    }

    static StoreStartupLock acquire(Path precreatedLockFile)
            throws IOException {
        FileChannel channel = FileChannel.open(
            precreatedLockFile,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
        try {
            FileLock lock = channel.tryLock();
            if (lock == null) {
                throw new IOException("Store is in use by another process");
            }
            return new StoreStartupLock(channel, lock);
        } catch (OverlappingFileLockException busyInThisJvm) {
            try {
                channel.close();
            } catch (IOException closeFailure) {
                busyInThisJvm.addSuppressed(closeFailure);
            }
            throw new IOException(
                "Store already has an owner in the same JVM", busyInThisJvm);
        } catch (IOException | RuntimeException | Error failure) {
            try {
                channel.close();
            } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    @Override
    public void close() throws IOException {
        try {
            if (lock.isValid()) {
                lock.release();
            }
        } finally {
            channel.close();
        }
    }
}
~~~

This example fails fast if the lock is busy. If the system needs to wait, add a deadline and bounded polling while logging wait duration. Do not use `CREATE` to silently create a missing lock file; a missing lock file is a provisioning or integrity error that must be addressed. Across multiple hosts or network filesystems, verify `FileLock` semantics or use a coordinator with fencing tokens.

## Verification Order When Opening the Store

After acquiring the lock, run checks in order:

1. Verify storage root, `FileStore`, ownership, and access permissions.
2. Read `CURRENT` with a size-bounded parser.
3. Verify the pointer has a valid format, version, and checksum.
4. Read the manifest referenced by `CURRENT`.
5. Verify store ID, generation ID, schema version, and manifest digest.
6. Verify every path in the manifest stays inside the storage root per policy.
7. Verify referenced files exist, have the right file type, and have reasonable sizes.
8. Verify checksums or digests of snapshots/segments as required.
9. Read the journal/WAL and determine the durable checkpoint and commit sequence.
10. Replay any missing committed entries.
11. Reconcile any unresolved transaction or publish outcomes.
12. Check indexes; rebuild if indexes are purely derived data.
13. Verify final invariants and open readiness.

Never pick a generation by latest timestamp instead of `CURRENT`. If `CURRENT` is invalid, fall back only when the catalog/manifest provides proof that the target generation committed and policy permits rollback. Without proof, halt and report the error rather than guessing.

## Validating CURRENT and the Manifest

`CURRENT` is the entry point for a generation. The pointer should contain at least:

- Magic bytes and version.
- Store ID.
- Generation ID.
- Manifest digest or ID.
- Publish epoch/sequence.
- Pointer checksum.

The manifest describes the files belonging to the generation:

| Field | Meaning |
|---|---|
| `storeId` | Data store to which the manifest belongs |
| `generationId` | Unique generation |
| `parentGeneration` | Base generation if applicable |
| `schemaVersion` | Record/schema version |
| `checkpointSequence` | Finalized checkpoint sequence |
| `segments` | ID, logical name, size, and digest of each segment |
| `snapshot`/`index` | Associated snapshot and index files |
| `transactionId` | Transaction that published the generation |
| `manifestDigest` | Digest of manifest contents |

Before opening any file named in the manifest, validate its path and size bounds. The manifest is on-disk data, not trusted configuration. Reject absolute paths, path traversal, or symlinks escaping the storage root.

If the manifest fails checksum validation, has missing files, or carries an unsupported schema version, classify the failure explicitly. Never fabricate an empty manifest or point to a higher-numbered generation automatically.

## Validating Physical Data

Each file referenced by the manifest should be checked according to its role:

- **Header:** magic, version, flags, and length.
- **File size:** no smaller than declared header/records; does not exceed policy limits.
- **Digest/checksum:** verified against the manifest or per block/record.
- **Sequence range:** min/max sequence consistent with checkpoints and adjacent segments.
- **Generation ownership:** segment belongs to the referenced store and generation.
- **Dependencies:** snapshot/index files do not point to reclaimed segments.

Quick checks can run at startup while a full background scrub runs after `READY`. However, files needed for recovery or recent commits must be verified before enabling writes. If skipping checksums on unread segments, document this explicitly as lazy verification and retain the ability to transition the store to read-only upon detecting corruption.

## Distinguishing an Incomplete Tail from Committed Corruption

This is the most critical decision in log recovery. A crash can occur while the writer has written only part of a header, payload, or checksum. If the protocol writes a commit marker after forcing the data, bytes beyond the durable commit boundary may be uncommitted.

Rules:

- EOF right on a record boundary with no remaining data to replay: end scan normally.
- EOF mid-record at the tail, located after the durable commit boundary and lacking a durable commit marker: the uncommitted suffix may be discarded per protocol.
- Bad checksum inside a record within the committed region: corruption; halt recovery or use repair/backup.
- Bad checksum in the last record when commit status is unknown: do not auto-truncate; move to reconciliation or repair.
- Corruption in the middle of the log: never skip the bad record to replay subsequent records.

Truncate only to an offset proven to be a durable commit boundary. Never treat the last offset the parser happened to read as a safe boundary. If the format lacks clear commit markers or checkpoints distinguishing committed from uncommitted records, the format/recovery design cannot safely auto-truncate.

### Timeline Example

~~~text
offset 0       record 100 committed
offset 128     record 101 committed
offset 256     record 102 header + partial payload
offset 310     process crashes

Durable checkpoint = sequence 101, offset 256
Recovery:
  - verify record 100 and 101
  - detect incomplete suffix after offset 256
  - truncate only to offset 256 if commit protocol proves record 102 is uncommitted
  - continue from sequence 102
~~~

If the checkpoint recorded sequence 102 as committed yet record 102 fails checksum verification, never truncate back to 256. That is data declared committed that can no longer be verified; halt and recover from a trusted source.

## Replaying the WAL or Journal

The WAL/journal holds changes to apply on top of the snapshot/checkpoint. A log record typically contains:

- Monotonically increasing sequence or LSN.
- Transaction ID.
- Record kind: `BEGIN`, `DATA`, `COMMIT`, `ABORT`, or checkpoint.
- Hard-bounded payload length.
- Checksum.
- Commit marker or durably written commit status.

Recovery must:

1. Determine the durable checkpoint from manifest/journal metadata.
2. Start scanning from the verified offset.
3. Validate framing, length, sequence, and checksum of every record.
4. Group records by transaction ID.
5. Apply only transactions with a valid, durable commit record.
6. Discard uncommitted transactions per protocol.
7. Write a new checkpoint after replay finishes and force required metadata.
8. Ensure replay is idempotent in case the process crashes mid-recovery.

Never replay a record merely because it appears in the file. A `DATA` record may have been written while its transaction never reached `COMMIT`. Never skip sequence gaps or incomplete transaction commits.

## Idempotency and Recovery Checkpoints

Recovery itself can crash. Applying a transaction therefore needs a way to determine whether it was already applied:

- Use monotonic sequences/LSNs and checkpoints.
- Use unique transaction IDs.
- Write the applied-through sequence only after data and index updates are durable per protocol.
- If apply can run again, design it to be idempotent.
- Never advance the checkpoint before the necessary data and indexes are forced.

Safe ordering example:

~~~text
read committed transaction T at sequence 501
apply T to recovered state
force recovered data/index
write checkpoint = 501
force checkpoint metadata
~~~

If a crash occurs before the checkpoint write, recovery may reapply `T`; hence apply must be idempotent or deduplicated by transaction ID. If the checkpoint is forced before the data, a crash can leave the checkpoint claiming `T` was applied when the data is not yet durable.

## Reconciling Unclear Transaction and Publish Outcomes

An atomic move or rename may succeed on the filesystem while the process encounters an error or crashes before recording completion. Startup must inspect durable state to decide:

| `CURRENT` | Target manifest | Journal | Action |
|---|---|---|---|
| Points to source | Valid target in staging | Uncommitted | Discard staging or proceed per transaction policy |
| Points to target | Valid target and matching transaction | Commit recorded | Record publish completion |
| Points to target | Manifest missing/corrupt | Conflict | Halt, enter read-only/repair |
| Points to source | Target committed but not yet published | Valid transaction intent | Complete publish if protocol permits |
| Unreadable | Any | Any | Do not guess; recover pointer from trusted journal/catalog |

Never re-run a migration or publish under a new transaction ID before reconciling the previous transaction. When the outcome is unclear, non-idempotent retries can create duplicate generations or lose committed generations.

## Verifying and Rebuilding Indexes

Indexes are usually derived data built from snapshots/logs. When the format permits rebuilding:

1. Check index header, version, and digest.
2. Compare checkpoint/index generation with data generation.
3. If the index is valid, open it.
4. If the index is missing or stale, build a new index in staging from durable source data.
5. Force the new index and metadata.
6. Publish the index via manifest/generation update per protocol.
7. Retain the old index until the new generation is verified.

Never rebuild an index directly over the active file. A crash mid-rebuild can leave both the old and new indexes unusable. Use temporary files or generation staging, and publish only upon completion.

If an index is primary source data rather than derived data, do not rebuild it from other records automatically. In that case, index corruption is an integrity error requiring repair or restore.

## Java Example: Orchestrating Startup Recovery

The following code illustrates the invocation order of steps. The interfaces represent storage engine components; each step must have an implementation checking checksums, durability, and idempotency according to the actual format.

~~~java
import java.io.IOException;
import java.nio.file.Path;

enum StoreState {
    NEW,
    LOCKING,
    LOCKED,
    DISCOVERING,
    VALIDATING,
    VALIDATED,
    RECOVERING,
    RECOVERED,
    REBUILDING,
    INDEX_READY,
    VERIFYING,
    READY,
    DEGRADED_READ_ONLY,
    FAILED,
    CLOSED
}

record CurrentPointer(
    String storeId,
    String generationId,
    String manifestDigest,
    long epoch
) {}

record RecoveryReport(
    long checkpointBefore,
    long checkpointAfter,
    long committedRecordsApplied,
    long uncommittedTailBytesDiscarded
) {}

record RecoveryResult(
    CurrentPointer effectiveCurrent,
    RecoveryReport report
) {}

record IndexResult(
    CurrentPointer effectiveCurrent,
    boolean rebuilt
) {}

interface StoreComponents {
    CurrentPointer readAndValidateCurrent() throws IOException;
    void validateManifestAndFiles(CurrentPointer current) throws IOException;
    RecoveryResult replayCommittedJournal(CurrentPointer current)
        throws IOException;
    IndexResult validateOrRebuildIndex(
        CurrentPointer current, RecoveryReport report)
        throws IOException;
    void verifyStoreInvariants(CurrentPointer current) throws IOException;
}

final class StoreStartup implements AutoCloseable {
    private final Path lockFile;
    private final StoreComponents components;
    private volatile StoreState state = StoreState.NEW;
    private StoreStartupLock heldLock;

    StoreStartup(Path lockFile, StoreComponents components) {
        this.lockFile = lockFile;
        this.components = components;
    }

    StoreState state() {
        return state;
    }

    synchronized void start() throws IOException {
        if (state != StoreState.NEW) {
            throw new IllegalStateException("Startup has already been called");
        }

        try {
            state = StoreState.LOCKING;
            // Hold the lock for the entire store lifecycle, not just recovery.
            heldLock = StoreStartupLock.acquire(lockFile);
            state = StoreState.LOCKED;
            state = StoreState.DISCOVERING;

            CurrentPointer current =
                components.readAndValidateCurrent();
            state = StoreState.VALIDATING;
            components.validateManifestAndFiles(current);
            state = StoreState.VALIDATED;

            state = StoreState.RECOVERING;
            RecoveryResult recovered =
                components.replayCommittedJournal(current);
            current = recovered.effectiveCurrent();
            RecoveryReport report = recovered.report();
            // Recovery may reconcile and switch to another generation.
            components.validateManifestAndFiles(current);
            state = StoreState.RECOVERED;

            state = StoreState.REBUILDING;
            IndexResult indexResult =
                components.validateOrRebuildIndex(current, report);
            current = indexResult.effectiveCurrent();
            // Index rebuild may publish new metadata/generation.
            components.validateManifestAndFiles(current);
            state = StoreState.INDEX_READY;

            state = StoreState.VERIFYING;
            components.verifyStoreInvariants(current);
            state = StoreState.READY;
        } catch (IOException | RuntimeException | Error failure) {
            state = StoreState.FAILED;
            if (heldLock != null) {
                try {
                    heldLock.close();
                } catch (IOException releaseFailure) {
                    failure.addSuppressed(releaseFailure);
                } finally {
                    heldLock = null;
                }
            }
            throw failure;
        }
    }

    // Called when the application closes the store; the lock is held throughout READY.
    @Override
    public synchronized void close() throws IOException {
        try {
            if (heldLock != null) {
                heldLock.close();
            }
        } finally {
            heldLock = null;
            state = StoreState.CLOSED;
        }
    }
}
~~~

This is an orchestration skeleton. `StoreStartup` keeps holding the process lock after reaching `READY` and releases it only when the application closes the store; if released as soon as `start()` returns, another process could start recovery while the first is still serving traffic. Readiness should be derived from the coordinator's `READY` state, never enabled just because the HTTP server started. If a read-only policy exists, represent it as an explicit outcome and expose only safe read routes. Each phase should log an operation ID and duration; recovery returns `effectiveCurrent` so index and invariant steps use the right generation after reconciliation or publish.

The lock in the example is an exclusive process lock for a single write-capable store owner. If the architecture allows multiple read-only processes, they need reader leases or a separate shared-lock protocol; writers and GC must respect those reader pins. On shutdown, drop readiness first, stop accepting requests, close channels and indexes, and only then release the process lock.

## Application Readiness and Liveness

Liveness answers whether the process is still running. Readiness answers whether the instance is ready to accept traffic. The two signals must never be conflated:

- During `LOCKING`, `VALIDATING`, or `RECOVERING`: liveness may be healthy, but readiness must be `false`.
- When `READY`: readiness is `true` if the store can serve per contract.
- When `DEGRADED_READ_ONLY`: only read routes are supported; write readiness must be `false`.
- When `FAILED`: do not accept reads or writes that could corrupt or misrepresent data.

If the web framework starts before the store, health endpoints must not report ready merely because the HTTP server bound its port. Tie readiness to the storage engine's state and expose the unavailability reason without leaking paths or sensitive data.

In Spring applications, startup recovery can run in a lifecycle component before traffic opens, or keep readiness `false` until the coordinator finishes. Avoid running recovery in parallel across multiple callbacks.

## Recovering Temporary Files and Staging Generations

After a crash, leftovers may remain:

- Temporary files from atomic replacement.
- Unpublished staging generations.
- `BUILDING` manifests.
- Un-`VERIFIED` backup staging.
- Temporary index rebuild files.
- In-progress GC plans.

Do not blindly delete every file ending in `.tmp`. Cross-referencing journal/transaction IDs with age/owner is only a secondary signal; determine whether the file belongs to a transaction being resumed. Unreferenced files can be quarantined or cleaned up once the store is `READY` and the GC protocol confirms no references remain.

If `CURRENT` points to the new generation yet the staging marker was not deleted, this may indicate a crash after publish. Startup must reconcile the transaction before cleanup. If a staging generation has valid commit intent but was not published, it may proceed according to policy; if manifest or checksums are missing, preserve it for investigation.

## Startup Time and Recovery Budget

Startup recovery also requires operational targets:

- RTO from process start to `READY`.
- Lock acquisition time.
- Time to read/verify `CURRENT` and the manifest.
- Bytes/records to scan and replay.
- Index rebuild duration.
- Invariant verification time.
- Uncommitted tail bytes discarded.

If a full checksum scan pushes startup beyond the RTO, split checks into mandatory startup checks and a background scrub, but never skip verifying files required for consistency or commit boundaries. Manifest digests, per-segment checksums, and verified checkpoints can bound the scan; document the scope of deferred verification explicitly.

Never optimize startup by skipping WAL replay or marking `READY` before recovery finishes. Reduce work via better checkpoints/snapshots, batch-rebuildable indexes, or parallel startup scans across immutable files where dependencies permit.

## Startup Logging and Metrics

Every phase should capture:

- `startupId`/`operationId` and `instanceId`.
- `storeId`, `generationId`, and `transactionId`.
- Before/after states.
- `startedAt`, duration, and outcome.
- Before/after checkpoints.
- Records/bytes scanned, replayed, or discarded.
- Whether indexes were rebuilt or reused.
- `errorCode` and failure phase.

Useful metrics:

| Metric | Purpose |
|---|---|
| `storage_startup_duration_seconds` | Time from process start to `READY` |
| `storage_startup_phase_duration_seconds` | Duration of each phase |
| `storage_recovery_records_total` | Number of replayed records |
| `storage_recovery_bytes_scanned_total` | Volume of data scanned |
| `storage_recovery_tail_bytes_discarded_total` | Uncommitted tail suffix bytes discarded |
| `storage_index_rebuild_duration_seconds` | Index rebuild duration |
| `storage_startup_failures_total` | Startup failures by phase/error code |
| `storage_startup_lock_wait_seconds` | Time spent waiting for startup lock |

Do not use generation IDs or operation IDs as metric labels if cardinality is unbounded. Put detailed IDs into structured logs.

## Testing Startup Recovery

Create a store fixture containing a manifest, segments, a journal, and an index. Then simulate crashes at each write, force, and publish point:

1. Brand new store; startup initializes per policy.
2. Valid `CURRENT` and manifest; startup reaches `READY`.
3. Missing `CURRENT` or bad checksum; startup does not open for writes.
4. Manifest missing a segment; startup reports a clear error.
5. Segment with bad checksum; never returns bad records to callers.
6. WAL contains valid committed records; startup replays them exactly once.
7. WAL contains `BEGIN`/`DATA` without `COMMIT`; startup discards uncommitted transaction.
8. Tail record truncated mid-header/payload/CRC after durable checkpoint; truncates suffix only if protocol proves it uncommitted.
9. Committed record has bad checksum; startup enters `FAILED` or repair, never truncates.
10. Corruption in the middle of the log; startup halts at corruption, never skips records.
11. Missing index; rebuilds in staging and publishes safely.
12. Index older than data generation; rebuilds or rejects per policy.
13. Crash after applying transaction but before checkpoint; replay creates no duplicates.
14. Crash after moving `CURRENT` but before completion event; reconciles from `CURRENT`/journal.
15. Two processes start concurrently; only one acquires lock and runs recovery.
16. Missing lock file or wrong permissions; startup fails clearly.
17. Staging generation without commit intent; not auto-selected as current.
18. Temp files left after crash; cleanup does not delete files referenced by a valid transaction.
19. Restore from backup followed by startup; schema, index, and WAL are checked in order.
20. Disk full or I/O error mid-recovery; store never reports `READY`.

After each fault injection, run startup a second time to prove recovery is idempotent. Verify record counts, sequences, checksums, `CURRENT`, manifest dependencies, and index queries. Tests must not merely assert that the process did not crash; they must prove post-recovery data correctness.

## Diagnosing Startup Failures

| Symptom | Possible cause | Action |
|---|---|---|
| Lock busy | Another instance running or old process still alive | Check owner; never arbitrarily delete lock file |
| `CURRENT` invalid | Pointer half-written or corrupted | Reconcile journal/catalog or restore |
| Manifest mismatch | Publish incomplete or file modified | Verify transaction and digest |
| Missing segment | Bad GC/cleanup or incomplete backup | Stop, identify dependency, restore/repair |
| Truncated tail | Crash mid-append | Discard only uncommitted suffix per checkpoint |
| CRC mismatch in committed record | Data corruption | Read-only, replica/backup, or repair |
| Stale index | Index lagging behind generation | Rebuild if index is derived data |
| Recovery loops endlessly | Checkpoint not advancing or replay not idempotent | Inspect commit protocol and progress |
| Startup too slow | Huge WAL, many files, or slow rebuild | Improve checkpointing/snapshots and measure phases |

Never automatically roll back to an older generation simply because the current generation is hard to open. Any fallback must be verified and governed by an explicit policy for acceptable data loss; record the target sequence and expected RPO before proceeding.

## Pre-Traffic Checklist

- [ ] Store lock acquired and owner recorded.
- [ ] `CURRENT` parsed and points to a committed generation.
- [ ] Manifest digest and schema version are valid.
- [ ] All required referenced files exist and stay within root.
- [ ] Headers, lengths, checksums, and sequences verified per policy.
- [ ] WAL/journal replayed up to durable commit boundary.
- [ ] Uncommitted transactions handled per protocol.
- [ ] Committed corruption neither truncated nor skipped.
- [ ] Indexes verified or safely rebuilt/published.
- [ ] Key invariants and record counts pass.
- [ ] Orphan/temp cleanup leaves referenced files untouched.
- [ ] Readiness enabled only after the store reaches `READY`.
- [ ] Startup outcome, phase durations, and recovery report logged/metered.

## Conclusion

Data validation and startup recovery must be an ordered, locked, crash-restartable protocol. Acquire the store lock before modifying metadata; verify `CURRENT`, the manifest, and file dependencies; replay only committed transactions; discard incomplete tails only when a durable checkpoint proves them uncommitted; rebuild indexes in staging; and verify invariants before opening readiness. Upon encountering committed corruption, conflicting pointers/manifests, or an indeterminate commit boundary, keep the store unavailable or read-only and escalate to reconciliation or repair. Startup may report `READY` only when data can be served in full compliance with the durability contract.
