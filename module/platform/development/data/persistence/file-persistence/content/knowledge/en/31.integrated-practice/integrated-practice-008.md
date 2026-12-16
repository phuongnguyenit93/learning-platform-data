# Attempting a Format Migration and Recovering When Interrupted Mid-Process

An application that persists data in files often outlives a single version of itself. Over time, an older format may no longer satisfy new requirements: fields must be added, encodings changed, timestamps normalized, or checksums introduced. Converting formats on live data is risky because the process can stop mid-way, the machine can lose power, or the new version might fail to read partially converted data.

This lab builds a workflow to migrate a store from format v1 to v2. The store has multiple record files, a manifest describing the active generation, and a `CURRENT` pointer. The migration builds a separate v2 generation, converts records in batches, persists durable checkpoints, verifies the complete output, and only then publishes the new generation. If the process stops mid-way, the next run reads the checkpoint and resumes safely.

The design combines skills from the Java file persistence module: `Path` and `Files` for directory layout, codecs to read/write formats, atomic replacement for publication, `FileChannel.force` to sync data, locks to protect against writers, checksums for integrity checking, backups for recovery points, and fault injection for crash testing. The objective is to make every intermediate state recognizable with deterministic recovery.

## 1. Scenario and Success Conditions

Suppose an application stores transaction records, one file per record. Format v1 stores timestamps as epoch milliseconds; format v2 stores normalized timestamps along with a schema version and checksum.

The migration must meet these conditions:

- The active v1 generation is never modified throughout the conversion.
- The v2 generation is constructed in a separate staging directory.
- Every record is read, validated, converted, written, and verified before the checkpoint advances.
- If a crash occurs after writing a record but before checkpointing, re-running the batch creates neither duplicate records nor divergent data.
- `CURRENT` always points to a verified generation.
- Only one migration process may run at a time.
- Business writers are paused and drained during the lab's migration/cutover window.
- Old generations and backups are retained across the rollback window.
- Write traffic is re-enabled only after cutover is confirmed.

A migration is considered complete when `CURRENT` points to a valid v2 manifest, all records pass verification, the checkpoint is in `COMMITTED` state, and the writer gate opens in the proper order.

## 2. Example Before and After Formats

A v1 record may have these fields:

~~~text
formatVersion = 1
id = TX-1042
amountMinor = 12500
createdAtEpochMillis = 1760000000123
~~~

A v2 record preserves the same business meaning with stricter structure:

~~~text
formatVersion = 2
id = TX-1042
amountMinor = 12500
createdAt = 2025-10-09T08:53:20.123Z
recordChecksum = SHA-256(...)
~~~

This is the logical model. Real serializers may use binary framing, JSON, CBOR, or a custom application format. Migration must invoke versioned codecs; never edit bytes via string find-and-replace, which can corrupt encodings, length prefixes, or checksums.

Java example using two models:

~~~java
import java.time.Instant;

record LegacyRecord(
        String id,
        long amountMinor,
        long createdAtEpochMillis) {}

record CurrentRecord(
        int schemaVersion,
        String id,
        long amountMinor,
        Instant createdAt) {}

final class RecordConverter {
    CurrentRecord convert(LegacyRecord source) {
        return new CurrentRecord(
                2,
                source.id(),
                source.amountMinor(),
                Instant.ofEpochMilli(source.createdAtEpochMillis()));
    }
}
~~~

Converting epoch milliseconds to `Instant` preserves the exact point in time. If format v1 had different time-zone rules, encode those rules into the converter and test boundary cases such as epoch, leap days, and instants before/after DST transitions.

## 3. Organizing the Store by Generation

Never convert active files in place. Use immutable generations:

~~~text
store/
  CURRENT
  CURRENT.previous-mig-2026-04
  manifests/
    manifest-g001-v1
    manifest-g002-v2-mig-2026-04
  generations/
    g001-v1/
      records/
        TX-1001.dat
        TX-1002.dat
        TX-1042.dat
    g002-v2-mig-2026-04/
      records/
        TX-1001.dat
        TX-1002.dat
        TX-1042.dat
  migration/
    mig-2026-04.checkpoint
  locks/
    migration.lock
~~~

`CURRENT` holds the active manifest ID and its checksum. The manifest describes generation, format version, record count, digest, and sequence. Generation v1 is never overwritten; generation v2 is built separately under a unique name. It remains inactive until `CURRENT` references its verified manifest.

Generation names and migration IDs must be unique. Record keys must contain only allowlisted characters; never concatenate untrusted input directly into paths. These examples use one-file-per-record to focus on the protocol; if the store uses segments or an append-only log, checkpoints must track corresponding sequences/offsets.

## 4. Why a Staging Generation Is Needed

If records were modified in place, a crash could leave the store half v1 and half v2. Readers would not know which codec to use, and rollback might not recover the original bytes.

A staging generation solves this by:

- Keeping the v1 source intact for re-reading or rollback.
- Writing v2 exclusively into an isolated area.
- Allowing record counts and digests to be verified before activation.
- Allowing staging deletion on aborted migration without touching live serving data.
- Requiring only a small pointer swap when switching generations.

Never let readers auto-select the generation with the largest or newest name. `CURRENT` is the authoritative source of the active generation; manifests and checksums verify that pointer.

## 5. Migration Control Files

Migration uses three metadata types:

| Metadata | Purpose |
|---|---|
| `CURRENT` | Identifies the active generation |
| Manifest | Describes format, generation, count, and digest |
| Checkpoint | Records migration progress, source identity, target, and phase |

Illustrative checkpoint:

~~~yaml
migrationId: mig-2026-04
sourceGeneration: g001-v1
sourceManifestSha256: 7f...
targetGeneration: g002-v2-mig-2026-04
targetFormatVersion: 2
lastCompletedKey: TX-1042
convertedRecords: 250
rollingDigest: a1...
phase: RUNNING
~~~

The checkpoint must pin the source generation and source manifest digest. If the source identity differs from the checkpoint, migration must refuse to resume against different data. An immutable source generation keeps the `lastCompletedKey` cursor stable and meaningful.

Never store progress solely as an in-memory counter. After a crash, a new process must know which batches completed and which target records need verification.

## 6. Migration Phases

A usable state machine:

~~~text
NEW
 |
 v
RUNNING
 |
 v
VERIFIED
 |
 v
PREPARED
 |
 v
COMMITTED

Failure before CURRENT switch -> RESUME or ABORT
Failure after CURRENT switch  -> RECONCILE CURRENT before deciding
~~~

- `NEW`: migration ID created and preconditions checked.
- `RUNNING`: converting records in batches.
- `VERIFIED`: target generation passed logic and integrity checks.
- `PREPARED`: v2 manifest and copy of old pointer durably persisted.
- `COMMITTED`: directory sync per policy succeeded and migration journal confirms commit.
- `ABORTED`: migration halted cleanly; source remains active.

The checkpoint phase assists recovery. `CURRENT` is the decisive proof of the active generation. When the two disagree due to a crash between steps, recovery must inspect manifests and generations rather than trusting a single flag.

## 7. Migration Locking and Pausing Writers

Before starting:

1. Acquire an exclusive lock on a stable lock file.
2. Transition the application writer gate to `READ_ONLY` or `MAINTENANCE`.
3. Stop accepting new writes.
4. Drain in-flight operations to a committed sequence.
5. Verify no out-of-protocol writers remain.
6. Create a backup and verify it is readable.

`FileLock` coordinates processes on tested filesystems, but it is not a portable distributed lock. If multiple hosts access the store, use a fenced coordinator/lease or a single writer service. Every writer must obey the same gate; pausing just one instance in a cluster is insufficient.

Local lock example:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static FileChannel openMigrationLock(Path lockPath) throws IOException {
    return FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
}

static FileLock acquireMigrationLock(FileChannel channel)
        throws IOException {
    try {
        FileLock lock = channel.tryLock();
        if (lock == null) {
            throw new IllegalStateException("Migration already running");
        }
        return lock;
    } catch (OverlappingFileLockException overlap) {
        throw new IllegalStateException(
                "Migration lock overlaps in this JVM", overlap);
    }
}
~~~

Callers must keep `FileChannel` open for the entire lock duration and close lock/channel via `try-with-resources`. Never delete the lock file to release the lock. With multiple threads in the same JVM, also use `synchronized` or `ReentrantLock`.

Keeping channel and lock in the same scope:

~~~java
try (FileChannel channel = openMigrationLock(lockPath);
     FileLock lock = acquireMigrationLock(channel)) {
    runOrResumeMigration();
}
~~~

## 8. Pre-Migration Backup

Backup is part of preflight:

- Snapshot the source generation along with the active manifest.
- Record store ID, environment, format version, and committed sequence in backup metadata.
- Compute checksums for every file or segment.
- Verify record counts and logical digests after backup.
- Test-read the backup using the appropriate reader.
- Ensure the backup resides in a separate failure domain.

Never start migration if the backup has only finished copying without verification. An unverified backup is not a trustworthy recovery point.

## 9. Preflight and Capability Checks

Before creating the staging generation, verify:

- `CURRENT` is readable and checksum-valid.
- Manifest points to an existing v1 generation.
- All source records are readable with the v1 codec.
- Source format version matches the migration plan.
- No other migration is `RUNNING`.
- Sufficient disk space exists for the target generation, checkpoints, manifests, and headroom.
- Temp and target reside on a filesystem supporting atomic moves.
- File sync and directory sync capabilities satisfy the durability policy.
- Backup passed restore/read verification.
- Writer gate is paused and drained.

If policy requires directory sync yet the provider does not support it, halt before creating the target or accepting writes. Never silently downgrade `REQUIRED` to `BEST_EFFORT` at runtime.

## 10. Defining Plan and Checkpoint in Java

Model example using JDK 17:

~~~java
enum MigrationPhase {
    NEW,
    RUNNING,
    VERIFIED,
    PREPARED,
    COMMITTED,
    ABORTED
}

record MigrationPlan(
        String migrationId,
        String sourceGeneration,
        String sourceManifestDigest,
        String targetGeneration,
        int targetFormatVersion,
        int batchSize) {}

record MigrationCheckpoint(
        String migrationId,
        String sourceGeneration,
        String sourceManifestDigest,
        String targetGeneration,
        int targetFormatVersion,
        String lastCompletedKey,
        long convertedRecords,
        String rollingDigest,
        MigrationPhase phase) {}
~~~

Checkpoints are metadata with their own version and checksum. When reading, validate migration ID, source/target identities, valid phase, non-negative count, and digest format. `lastCompletedKey` is `null` before any record is processed. Never deserialize arbitrary checkpoints and trust paths inside them; derive paths from the store root and validated keys.

## 11. Defining Component Interfaces

Decouple the coordinator from filesystem details:

~~~java
import java.io.IOException;
import java.util.List;

interface MigrationStorage {
    String currentGeneration() throws IOException;
    String currentManifestDigest() throws IOException;
    List<String> listKeys(
            String generation, String afterExclusive, int limit)
            throws IOException;
    LegacyRecord readV1(String generation, String key) throws IOException;
    void writeV2Idempotently(
            String targetGeneration,
            String key,
            CurrentRecord record,
            String operationId) throws IOException;
    VerificationReport verifyV2(String generation) throws IOException;
}

record VerificationReport(
        long recordCount,
        long invalidChecksums,
        long logicalMismatches,
        String logicalDigest) {
    boolean passed() {
        return invalidChecksums == 0 && logicalMismatches == 0;
    }
}

interface CheckpointStore {
    MigrationCheckpoint load(String migrationId) throws IOException;
    void saveAtomically(MigrationCheckpoint checkpoint) throws IOException;
}

interface GenerationPublisher {
    void savePreviousPointer(String migrationId) throws IOException;
    void publishCurrent(String migrationId, String targetGeneration)
            throws IOException;
    String readCurrentGeneration() throws IOException;
    String readPreviousGeneration(String migrationId) throws IOException;
    void restorePreviousPointer(String migrationId) throws IOException;
}

interface WriterGate {
    void pauseAndDrain() throws IOException;
    void enableWritesAfterCommit() throws IOException;
}
~~~

These interfaces express the contract; real implementations use `Path`/`Files`/`FileChannel`, codecs, checksums, and durability synchronizers. `listKeys` must return keys in deterministic order, returning only keys strictly greater than `afterExclusive`; `null` starts from the beginning. `batchSize` must be positive. When checking `VerificationReport`, the coordinator must also compare `recordCount` against the source manifest's record count. `GenerationPublisher` writes immutable manifests and swaps `CURRENT`. `CheckpointStore` uses the same atomic temp-write/`force`/move/sync protocol as the repository.

## 12. Batch Conversion

Never load the entire store into RAM. Enumerate keys in deterministic order and process batch by batch:

1. Read up to `batchSize` keys after the cursor.
2. Read each source record using the v1 codec.
3. Verify the key inside the record matches the filename/metadata.
4. Convert to the v2 model.
5. Encode v2 and compute the checksum.
6. Write the target record via the atomic-write protocol.
7. Read back the target and verify checksum/schema.
8. Once every record in the batch is durable, save the checkpoint with the batch's final cursor.

If 250 records are complete and the next batch processes keys `TX-1043` through `TX-1100`, the checkpoint advances to `TX-1100` only after every output of that batch is published and synced per policy.

## 13. Per-Record Idempotency

A crash can occur after outputs are written but before the checkpoint is updated. The next run will re-read the same batch. Therefore, target writes must be idempotent.

A suitable rule:

- Target path is deterministically derived from `targetGeneration` and `key`.
- Operation ID is derived from `migrationId` and `key`.
- If the target does not exist, write temp and publish.
- If the target exists and its checksum matches the expected digest, treat the record as complete.
- If the target exists with a different checksum, halt migration and report an integrity conflict.

Never append v2 records to a log file on every retry without a deduplication key. Never generate random target filenames per run, which creates duplicates.

## 14. Batch Processing Pseudocode

~~~java
void migrateBatch(
        MigrationPlan plan,
        MigrationCheckpoint checkpoint,
        MigrationStorage storage,
        CheckpointStore checkpoints,
        RecordConverter converter) throws IOException {

    List<String> keys = storage.listKeys(
            plan.sourceGeneration(),
            checkpoint.lastCompletedKey(),
            plan.batchSize());

    if (keys.isEmpty()) {
        return;
    }

    String lastKey = checkpoint.lastCompletedKey();
    long converted = checkpoint.convertedRecords();
    String rollingDigest = checkpoint.rollingDigest();

    for (String key : keys) {
        LegacyRecord oldRecord =
                storage.readV1(plan.sourceGeneration(), key);
        if (!oldRecord.id().equals(key)) {
            throw new IOException("Source key mismatch: " + key);
        }

        CurrentRecord newRecord = converter.convert(oldRecord);
        storage.writeV2Idempotently(
                plan.targetGeneration(),
                key,
                newRecord,
                plan.migrationId() + ":" + key);

        lastKey = key;
        converted++;
        rollingDigest = updateDigest(rollingDigest, key, newRecord);
    }

    MigrationCheckpoint next = new MigrationCheckpoint(
            plan.migrationId(),
            plan.sourceGeneration(),
            plan.sourceManifestDigest(),
            plan.targetGeneration(),
            plan.targetFormatVersion(),
            lastKey,
            converted,
            rollingDigest,
            MigrationPhase.RUNNING);

    checkpoints.saveAtomically(next);
}
~~~

This is pseudocode; `updateDigest` must use canonical encoding, deterministic key ordering, and a hash such as SHA-256. Never use `Object.hashCode()` because it is not a durable digest across JVMs/versions. If saving the checkpoint fails, the batch can rerun; `writeV2Idempotently` verifies existing outputs instead of writing duplicates.

## 15. Writing v2 Records Safely

Each target record should use a temp file in the same directory as the destination file:

1. Create a unique temp file in the target directory.
2. Encode the v2 record and checksum.
3. Write the full `ByteBuffer`, handling short writes.
4. `force` the file per policy.
5. Close the channel.
6. Read/validate temp if required.
7. Atomically move temp to the target record name.
8. Sync parent directory per policy/capability.
9. Report the record durable only after the protocol succeeds.

For immutable targets, prefer create-if-absent and verify if the file already exists. If the provider does not support atomic moves or target-exists semantics fail the contract, halt and use a tested implementation. Never fall back silently to copy/delete.

When creating the generation directory and `records` directory, also sync their parent directories per durability policy before checkpoints rely on those entries. If the provider lacks mandatory directory sync, preflight must reject the migration.

## 16. Saving Checkpoints Must Also Be Durable

Checkpoints must never be written via `Files.write` directly onto the live file. Crashing between truncation and write loses both old and new cursors.

`CheckpointStore` should:

- Serialize checkpoints with version and checksum.
- Write a unique temp file.
- `force` the temp file.
- Atomically replace the current checkpoint.
- Sync the directory per durability policy.
- Report save success only after the full protocol completes.

If a crash occurs after batch outputs are durable but before checkpoint publication, the next run reprocesses that batch idempotently. If it crashes after checkpoint publication, the next run starts from the saved cursor.

## 17. Cursors Must Bind to Source Identity

Never store `lastCompletedKey` alone. A cursor is valid only when:

- Source generation matches the checkpoint.
- Source manifest digest matches the checkpoint.
- Key listing order is deterministic.
- Source generation is immutable.
- Batch size or pagination does not alter traversal order in unsupported ways.

If the source generation or manifest digest changes, refuse to resume and start a new migration. Never apply a cursor from store A to store B merely because both share key names.

## 18. Verifying the Target Before Cutover

Once all keys are processed:

- Target record count equals source record count per manifest.
- No missing keys or unexpected extra keys.
- Every v2 record decodes with the v2 codec.
- Every record's checksum is valid.
- Logical fields match the source per conversion rules.
- Aggregate amount/count/reference invariants are unchanged.
- Whole-generation digest matches an independently computed value.
- Target manifest declares the right format version and generation.

Never compare raw byte digests of v1 and v2 because the format changed. Compare logical projections: ID, amount, instant, and business invariants.

Example report:

~~~text
sourceGeneration: g001-v1
targetGeneration: g002-v2-mig-2026-04
sourceRecords: 120000
targetRecords: 120000
missingRecords: 0
extraRecords: 0
invalidChecksums: 0
logicalMismatches: 0
verification: PASS
~~~

The verification report is stored with migration metadata for post-cutover auditing.

## 19. Creating an Immutable v2 Manifest

The manifest describes the verified generation:

~~~yaml
manifestVersion: 1
storeId: ledger-store-01
generation: g002-v2-mig-2026-04
formatVersion: 2
recordCount: 120000
logicalDigest: 91...
createdByMigration: mig-2026-04
state: VERIFIED
~~~

The manifest must be written under an immutable name, file-forced, and directory-synced per policy before `CURRENT` references it. Never edit old manifests in place. `CURRENT` stores the manifest ID and checksum for reader verification.

## 20. Preparing Cutover

Before replacing `CURRENT`:

1. Write checkpoint phase `VERIFIED`.
2. Write immutable v2 manifest and `force`.
3. Save a copy of the old pointer to a unique name like `CURRENT.previous-mig-2026-04`.
4. `force` the pointer copy and sync the root directory.
5. Write checkpoint phase `PREPARED`.
6. Create `CURRENT.next-mig-2026-04` pointing to the v2 manifest, with checksum.
7. `force` this temporary pointer file.

The copy of the old pointer must be durable before swapping `CURRENT`. It provides a fallback if the new pointer is lost or damaged during the cutover window before new writes are accepted.
The temp pointer filename includes the migration ID so recovery identifies the right operation. If the file already exists after a crash, read and verify its checksum/contents; reuse only if it matches the plan, otherwise halt for investigation.

## 21. Publishing CURRENT as the Commit Point

Swapping `CURRENT` publishes the generation:

1. Atomically move `CURRENT.next-mig-2026-04` to `CURRENT` per provider contract.
2. Sync the root directory per policy.
3. Save checkpoint phase `COMMITTED`.
4. Enable the writer gate.

`CURRENT` must point to a verified manifest and generation. Never open the write gate right after the move before directory sync and checkpoint commit complete.

If atomic move is unsupported, halt migration. If the move returns an error, never assume the old `CURRENT` is intact; re-read `CURRENT` and reconcile under the migration lock.

## 22. Error Handling After CURRENT Has Changed

If directory sync or checkpoint `COMMITTED` fails after `CURRENT` already points to v2, v2 may already be visible to readers. Return an explicit status such as `PUBLISHED_COMMIT_UNCONFIRMED` with the migration ID; do not report simply "not migrated."

The writer gate remains closed. Recovery reads `CURRENT`:

- If `CURRENT` points to v2 and the manifest/generation are valid, re-run directory sync per `REQUIRED` policy, write checkpoint `COMMITTED`, and only then enable writers.
- If `CURRENT` still points to v1, verify target v2 and retry cutover.
- If `CURRENT` is missing/corrupt, use the previous pointer only per recovery rules and when certain no writes were accepted post-cutover.

Never auto-rollback once migration is `COMMITTED` and new writers have opened. By then new v2 writes may exist; rolling the pointer back to v1 would lose those writes. Stop the service and run a controlled restore/forward-repair procedure.

## 23. Recovery When the Process Restarts

Recovery must run before opening write traffic:

1. Acquire the migration lock.
2. Put the writer gate into `READ_ONLY`/`MAINTENANCE`.
3. Read `CURRENT` and verify checksum.
4. Read the checkpoint and validate source/target identities.
5. Read the manifest referenced by `CURRENT`.
6. Reconcile phase, pointer, and generation.
7. Resume batches, finish cutover, or halt for operator intervention.
8. Open writers only after the active store is verified.

Never pick a generation by choosing the directory with the latest timestamp. Timestamps are not commit records and can be skewed by clocks or backup copies.

## 24. Recovery Matrix

| Checkpoint | `CURRENT` | Action |
|---|---|---|
| `RUNNING` | v1 | Resume batches from cursor; prior batch outputs verified idempotently |
| `VERIFIED`/`PREPARED` | v1 | Re-verify target/manifest and resume cutover |
| `PREPARED` | v2 | Validate v2; if valid, write `COMMITTED` and open writers |
| `COMMITTED` | v2 | Verify active generation and open writers |
| `COMMITTED` | v1 | Inconsistent state; fail closed and investigate durability contract |
| `COMMITTED` | missing/corrupt | Fail closed; never pick a generation by timestamp |
| Not yet `COMMITTED` | missing/corrupt | Use previous pointer only if zero post-cutover writes occurred; if uncertain, fail closed |
| Any | v2 with corrupt generation | Preserve artifacts, keep writes closed; controlled restore/repair |

If `CURRENT` v2 is valid while checkpoint still says `PREPARED` due to crashing before writing `COMMITTED`, recovery can finalize the commit after verification. If `CURRENT` v2 is invalid, never mark `COMMITTED` merely because the checkpoint claimed target was `VERIFIED` earlier.

## 25. Recovery Across Specific Crash Points

~~~text
Crash while writing record temp
    -> target record unpublished
    -> discard corrupt temp or rewrite record

Crash after record publish, before checkpoint
    -> next run reads target, compares checksum
    -> checksum matches: skip; checksum mismatches: halt

Crash after batch checkpoint
    -> resume from lastCompletedKey

Crash after v2 manifest, before CURRENT
    -> CURRENT still v1
    -> verify manifest/staging and resume cutover

Crash after CURRENT move, before directory sync
    -> after restart CURRENT may be v1 or v2
    -> read pointer, verify generation, reconcile; if v2, re-sync root before commit

Crash after directory sync, before checkpoint COMMITTED
    -> CURRENT is v2
    -> verify v2, re-sync root per policy, write COMMITTED

Crash after COMMITTED, before enabling writer
    -> startup sees CURRENT v2 + COMMITTED
    -> enable writer after verification
~~~

These scenarios assume the filesystem/provider honors verified guarantees. If the provider violates them or hardware reports `force` success while losing data, recovery must rely on backups and integrity checks rather than the state machine alone.

## 26. When Is Rollback Permitted?

Rollback is safest before `CURRENT` changes: delete staging after confirming source v1 is intact, or preserve staging for investigation.

After `CURRENT` changes but before `COMMITTED`, the writer gate is still closed. If target v2 is invalid and previous pointer v1 is valid, you can restore the pointer to v1 via the same atomic/durable protocol, record phase `ABORTED`, and preserve artifacts for analysis.

After `COMMITTED` and after the writer gate opens, never auto-rollback the pointer. Create a reverse migration v2 → v1 if the converter can losslessly represent the data, or restore from backup per maintenance procedure. Rollback is never merely renaming a directory.

## 27. Version Compatibility and Binary Rollout

During migration:

- The old binary reads only format v1.
- The migration binary reads v1 and writes v2 to staging.
- The new binary opens writes only after `CURRENT` v2 and format v2 are confirmed.
- Never let the old binary write to v2 if it does not understand the format.
- Keep the v1 reader in recovery tools until the rollback window expires.

If zero-downtime rolling deployment is required without pausing writes, use an expand-and-contract protocol or dual-write with a journal/catch-up sequence. That is a more complex problem; never present this lab's pause-and-drain procedure as supporting live online migration.

## 28. Fault Injection at Boundaries

Create a test-only `FaultHook`:

~~~java
enum MigrationFaultPoint {
    AFTER_TEMP_WRITE,
    AFTER_RECORD_PUBLISH,
    BEFORE_BATCH_CHECKPOINT,
    AFTER_BATCH_CHECKPOINT,
    AFTER_TARGET_VERIFIED,
    AFTER_MANIFEST_PUBLISH,
    AFTER_CURRENT_MOVE,
    AFTER_DIRECTORY_SYNC,
    AFTER_COMMITTED_CHECKPOINT
}

@FunctionalInterface
interface MigrationFaultHook {
    void hit(MigrationFaultPoint point) throws IOException;
}
~~~

Production injects a no-op hook. Tests inject a hook that throws an exception or halts the process at the chosen point. Never expose a public endpoint allowing clients to trigger fault points in production.

## 29. Minimum Test Suite

| Test | Fault Injected | Required Outcome |
|---|---|---|
| Mid-record crash | Halt after temp write | Record unpublished; rewritten next run |
| Crash after record publish | Halt before checkpoint | Batch reruns, output verified, no duplicates |
| Crash after checkpoint | Halt after save | Resumes from next cursor |
| Source manifest altered | Mutate identity fixture | Migration refuses to resume |
| Bad target checksum | Corrupt a v2 file | Verification fails, `CURRENT` stays v1 |
| Crash after manifest | Halt before `CURRENT` | `CURRENT` stays v1; cutover can resume |
| Crash after `CURRENT` move | Halt before directory sync | Recovery reads actual pointer and reconciles |
| Crash after directory sync | Halt before `COMMITTED` | Verify v2, write `COMMITTED` |
| Two migration processes | Launch concurrently | Only one acquires lock |
| Unpaused writer | Attempt write during migration | Write rejected or queued per maintenance policy |
| Disk full | Fail temp/checkpoint write | Cursor does not advance, partial data unpublished |
| Backup restore | Corrupt staging then restore backup | Source generation restores and verifies |

Every test must assert the final logical state, not merely an exception. A migration that throws an exception yet leaves `CURRENT` pointing to a corrupt generation is a failed test.

## 30. Testing Post-Crash Idempotency

The most important batch test:

1. Create a v1 source with multiple records.
2. Convert the first batch and publish all target records.
3. Inject a crash before the batch checkpoint is saved.
4. Start a new coordinator with the same migration ID.
5. Re-run that batch.
6. Verify existing targets are checksum-verified and skipped.
7. Verify record count does not double and rolling digest is unchanged.

Repeat with crashes after each individual record in the batch. This proves resumption is idempotent at both record and batch levels.

## 31. Testing Cutover and CURRENT

Cutover tests must verify the sequence:

~~~text
target records durable
        |
        v
target manifest durable
        |
        v
previous pointer durable
        |
        v
CURRENT.next-mig-2026-04 durable
        |
        v
atomic move -> CURRENT
        |
        v
root directory sync
        |
        v
checkpoint COMMITTED
        |
        v
writer gate enabled
~~~

Use a fake publisher/synchronizer to record events and assert ordering. Use integration tests against a real filesystem to test atomic move, replace semantics, and directory sync capabilities. Never use unit tests alone to claim power-loss resilience.

## 32. Verifying Logical Equivalence

Because v1 and v2 bytes differ, comparisons must rely on decoded data:

- Record IDs and counts.
- Amounts in minor currency units.
- Normalized timestamps.
- Reference relationships between records.
- Daily/monthly aggregations.
- Tombstoned records or deletion states.
- Checksums of the v2 encoding.

You can build a canonical projection for both formats and hash over sorted keys. Canonical encoding must specify UTF-8 charset, byte order, null representation, numbers, and timestamps; never rely on default `toString()`.

## 33. Backup and Restore When Migration Fails

Retain at minimum:

- Verified v1 generation backup.
- v1 manifest.
- Migration checkpoint.
- v2 manifest if created.
- Target staging generation.
- `CURRENT.previous` pointer.
- Logs and verification report.

Never delete source v1 immediately once v2 is active. Clean up only after the rollback window, once a v2 backup is created and verified, and when no readers hold the old generation.

Test-restore into a separate root. Verify store ID, generation, record count, checksums, and logical invariants before serving traffic.

## 34. Measuring Progress and Resource Bounds

Track:

- Total, converted, verified, and failed records.
- Last completed key.
- Bytes read/written.
- Batch duration.
- File `force` latency.
- Directory sync latency.
- Checkpoint save latency.
- Remaining disk space.
- Retry count.
- Current migration phase.

Batch size balances throughput against post-crash replay cost. Too large a batch makes checkpoints sparse and retries costly; too small a batch increases `force` calls and checkpoint updates. Measure on the target filesystem to select a value.

## 35. Runbook for Interrupted Migrations

When the process stops:

1. Do not delete staging or checkpoints.
2. Confirm no migration process still holds the lock.
3. Keep the writer gate in `READ_ONLY`.
4. Read `CURRENT`, manifests, and checkpoints using a version-compatible tool.
5. Verify the source manifest digest.
6. Verify target records up to the latest cursor.
7. Determine whether to resume, abort, or restore from backup.
8. Execute recovery under the exclusive migration lock.
9. Verify the active generation before enabling writes.
10. Archive a report containing migration ID, final phase, and failed files.

Never manually edit `lastCompletedKey` or `CURRENT` with a text editor in production. If manual intervention is unavoidable, use a validating recovery tool with audit logging and a prior backup.

## 36. Hands-On Exercise

Run in an isolated test store:

1. Create 1,000 v1 records with deterministically sorted keys.
2. Create a v1 manifest and a verified backup.
3. Write the v1 → v2 converter and test codec round-trips.
4. Create a staging generation and migrate batches of 100 records.
5. Inject a crash after publishing the 60th record but before checkpointing.
6. Restart the migration with the same migration ID and verify the rerun batch produces no duplicates.
7. Inject a crash after the third batch checkpoint; verify resumption from the cursor.
8. Corrupt the checksum of one v2 record; verify migration does not switch `CURRENT`.
9. Run full verification, then publish the manifest and `CURRENT`.
10. Inject a crash after `CURRENT` move but before `COMMITTED`; run recovery.
11. Verify `CURRENT`, manifest, and the entire v2 logical projection.
12. Keep source v1, create a v2 backup, and test-restore into a new directory.

Deliverables in the learning environment are the migration report, final checkpoint, active manifest, source/target record counts, verification report, and logs of tested fault points. Never use production data.

## 37. Evaluation Criteria

| Criterion | Passed When |
|---|---|
| Source safety | v1 generation remains unmodified |
| Resume | Mid-batch crash resumes cleanly |
| Idempotency | Retries create no duplicates or divergent outputs |
| Checkpoint | Cursor advances only after batch outputs are durable |
| Integrity | Checksums and logical invariants are verified |
| Cutover | `CURRENT` points only to verified generations |
| Recovery | Every crash point has deterministic handling or fails closed |
| Concurrency | Migration lock and writer gate prevent conflicting writers |
| Backup | Backups pass read/restore tests |
| Observability | Migration ID, phase, cursor, and errors are traceable |

## 38. Pre-Completion Migration Checklist

- Source backup has been verified.
- Source generation and manifest digest match checkpoint.
- Writer gate is paused and drained.
- Exclusive migration lock is held.
- Target records are written idempotently.
- Each batch checkpoints only after outputs are durable.
- Target generation passed checksum and logical verification.
- Immutable v2 manifest is forced and published.
- Previous pointer is durable before changing `CURRENT`.
- `CURRENT` is atomically published per tested provider semantics.
- Directory sync meets policy requirements.
- `COMMITTED` checkpoint is durably saved.
- Writer gate opens only after commit.
- Source generation and backup are retained through the rollback window.
- Recovery and restore tests have passed.

Safe format conversion is a checkpointed migration with a commit protocol, not a loop that reads and overwrites files. Keep the source generation immutable, write targets idempotently in batches, save checkpoints only after outputs are durable, verify the full logical state, and switch `CURRENT` only at cutover. On crash, recovery must reconcile checkpoints against the actual pointer and manifest; if safety cannot be proven, fail closed and preserve artifacts. Combine backups, locks, writer gates, checksums, and fault injection to resume or recover without losing data.
