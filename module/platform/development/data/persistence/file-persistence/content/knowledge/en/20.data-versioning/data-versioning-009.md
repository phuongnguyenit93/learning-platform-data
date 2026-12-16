# Resuming or Aborting an Interrupted Migration

When an application changes file formats, record schemas, or directory layouts, it often must migrate existing data to the new version. For large data stores, migrations can run for many minutes or hours. Processes can stop mid-way due to power loss, I/O errors, disk exhaustion, new deployments, or operator intervention. Upon restart, the application must know precisely what completed, what was only partially written, and whether to resume or abort.

A safe migration needs **durable state, checkpoints, idempotent operations, and an explicit commit point**. You cannot merely check whether the destination directory exists and continue from the next file: the current file may be truncated, checkpoints may have been written ahead of data, or the source may have changed since the previous run.

The most recoverable design keeps the source generation intact, writes outputs to a separate target generation, logs progress in a journal, verifies all outputs, and publishes the new generation via a manifest/pointer. Before commit, the application keeps using the old source and can discard staging. After commit, the new generation is the active state; reverting requires a controlled rollback migration.

## Where Can a Migration Be Interrupted?

For example, a store currently uses schema version 3 and needs to migrate to version 4:

~~~text
store/
  generations/
    gen-003/              # source schema v3
  migration/
    migrate-003-to-004/
      records-0001.tmp
      records-0002.bin
      progress.log
  CURRENT                 # still points to gen-003
~~~

The process can stop at many points:

- Source read, yet no output written.
- Partial output written, yet not forced.
- Output forced, yet checkpoint not appended.
- Checkpoint forced, yet process has not updated in-RAM counters.
- Some files finished converting while another file is incomplete.
- All outputs written, yet validation incomplete.
- Destination ready, yet manifest not published.
- Pointer replaced, yet directory metadata synchronization unconfirmed.

These cases do not share the same handling. A protocol is needed to distinguish durable data, uncommitted staging data, and committed transactions whose responses were not yet sent.

## Design Principles

A resumable/abortable migration should follow these principles:

1. **Keep the source immutable:** migration reads from a pinned source generation; never mutate source data during conversion.
2. **Use a stable migration ID:** every journal record, staging file, and checkpoint binds to the same ID.
3. **Persist progress durably:** checkpoints are published only after the corresponding output is forced.
4. **Idempotent batches:** rerunning a batch neither duplicates data nor corrupts results.
5. **Verify before commit:** check schemas, counts, checksums, and cross-file invariants.
6. **Single commit point:** readers pick source or destination through a shared manifest/pointer.
7. **Fence writers:** only one migration worker is permitted to modify staging and publish.
8. **Preserve recoverability:** never delete source or backups until destination is committed and retention permits.

Do not treat creating the destination directory as a durable migration start, nor treat the mere existence of an output file as completeness.

## Migration State Machine

An explicit state machine determines whether to resume, abort, or investigate:

| State | Meaning | Resumable? | Abortable? |
|---|---|---:|---:|
| `NEW` | Staging not yet prepared | Yes | Yes |
| `PREPARING` | Creating manifest/journal and destination directory | Yes, after verification | Yes |
| `COPYING` | Converting files/batches | Yes, from valid checkpoint | Yes |
| `VALIDATING` | Checking destination | Yes, rerun validation | Yes |
| `READY_TO_COMMIT` | Destination valid, awaiting publish | Yes | Yes |
| `COMMITTING` | Publishing manifest/pointer | Only after determining commit outcome | Only if proven uncommitted |
| `COMMITTED` | Destination published | No resume needed | Cannot abort; rollback is a new migration |
| `ABORTING` | Abort intent recorded, cleaning up staging | Can resume cleanup | In progress |
| `ABORTED` | Aborted before commit | No | Done |
| `NEEDS_REPAIR` | Journal/output/source mismatch | Not automatic | Requires investigation/repair |

Basic flow:

~~~text
NEW -> PREPARING -> COPYING -> VALIDATING -> READY_TO_COMMIT
                                                   |
                                                   v
                                              COMMITTING
                                                   |
                                                   v
                                               COMMITTED

PREPARING / COPYING / VALIDATING / READY_TO_COMMIT
          |
          v
       ABORTING -> ABORTED

Any state with conflicting metadata or unexplained checksum errors
          |
          v
      NEEDS_REPAIR
~~~

State in the journal is recovery evidence. In-RAM state variables are merely caches and vanish on crash. If the last state is `COMMITTING`, the application must read the pointer/manifest and match the transaction ID to determine whether commit occurred.

## Storing the Migration Manifest and Journal

The migration manifest describes the plan and source/target identities. Example:

| Field | Purpose |
|---|---|
| `migrationId` | UUID or unique ID of the migration run |
| `storeId` | Store identifier |
| `sourceGeneration` | Pinned source generation |
| `sourceSchemaVersion` | Schema being read |
| `targetGeneration` | Isolated target generation |
| `targetSchemaVersion` | Target schema to produce |
| `migrationCodeVersion` | Version of conversion logic |
| `startedAt` | Diagnostic timestamp |
| `lastCheckpoint` | Last verified checkpoint ID |
| `state` | Current state machine state |
| `sourceManifestDigest` | Digest of source manifest |

The journal records events sequentially, for example:

~~~text
MIGRATION_BEGIN id=m-104 source=gen-003 target=gen-004
FILE_BEGIN id=m-104 file=customers-00
BATCH_DONE id=m-104 file=customers-00 sourceOffset=0 targetOffset=8192
BATCH_DONE id=m-104 file=customers-00 sourceOffset=4096 targetOffset=12288
FILE_DONE id=m-104 file=customers-00 sha256=...
FILE_BEGIN id=m-104 file=orders-00
...
STATE id=m-104 value=VALIDATING
STATE id=m-104 value=READY_TO_COMMIT
~~~

The journal should have framing, sequences, and checksums/CRCs to detect a truncated trailing record. Every record must carry `migrationId`; records belonging to other migrations must be rejected. You can use an append-only journal or a safely replaced checkpoint file, provided durability ordering rules are explicit.

During `PREPARING`, create the migration directory, journal, and required staging files before writing the first checkpoint. Force initial contents and synchronize directory entries per platform capability. If a new file is forced yet its directory entry is not durable across power loss, the journal might point to an output file that no longer exists. Java NIO provides no portable way to force directories across all providers; verify the behavior of the target OS/`FileStore`.

Never store just a percentage complete. A number like 75% does not tell whether the last batch was forced, which output offset is valid, or which file needs rerunning.

## Checkpoints Must Follow Forced Data

For batch migrations, checkpoints should store at least:

- File ID or partition ID.
- Source generation and next source offset.
- Target generation and next target offset.
- Last converted sequence/record ID.
- Batch ID.
- Digest or checksum of the output batch.
- Migration code/schema version.

Safe ordering:

1. Read a batch from the immutable source generation.
2. Convert and write output to staging.
3. Force the output file; if newly created, ensure its directory entry is synchronized per durability contract.
4. Compute/record the batch checksum.
5. Append the checkpoint record to the journal.
6. Force the journal.
7. Only then update in-RAM progress or report batch completion.

If a crash happens after step 3 yet before step 6, output may hold an uncheckpointed batch. On resume, truncate output back to the last checkpoint's target offset or overwrite the batch at the exact known offset. Never advance the source offset just because bytes exist in target.

If a checkpoint was forced yet the corresponding output no longer exists or fails checksum, that is a durability contradiction. Never skip the checkpoint; transition to `NEEDS_REPAIR` and inspect source/backups.

## Designing Idempotent Batches

A batch may be rerun after a crash. To prevent duplicated results:

- Derive a deterministic batch ID from migration ID, file ID, and source range.
- Write outputs at fixed offsets or into uniquely named per-batch staging files.
- Record checkpoints once per batch ID; duplicate records must be detected.
- Converting identical source bytes with the same migration code version must produce identical outputs.
- If the output batch already exists, verify its checksum before deciding to reuse it.
- If output mismatches, rewrite from the prior checkpoint or enter repair; never append blindly.

For record-oriented migrations, source record ID/version can serve as the idempotency key. For large files, use `sourceOffset + length + digest` as the batch identity. Never use current wall-clock time as a batch ID because retries generate different IDs.

If a conversion is non-deterministic (e.g., inserting current time or random IDs), generate that value once and record it in the journal/input mapping so retries reuse the exact same value.

## Resume Workflow After Process Restart

On startup, the application should not blindly resume every existing migration directory. First acquire ownership and verify state:

1. Open a stable lock file and acquire an exclusive lock or fencing token.
2. Read `CURRENT` to identify the active generation.
3. Read the migration manifest and journal matching `migrationId`.
4. Verify the source generation still exists and manifest digest and schema version still match.
5. Parse the journal up to the last complete record; discard truncated journal tails per defined framing.
6. Verify the last checkpoint and corresponding output.
7. Verify migration code version compatibility with the journal.
8. Determine state and pick resume, abort, or `NEEDS_REPAIR`.
9. If resuming, truncate uncheckpointed output back to the last durable offset and rerun the next batch.
10. After completion, run full validation before commit.

### State-Based Decisions

| Condition observed on startup | Action |
|---|---|
| No journal, empty staging | Can initialize a new migration |
| Valid journal, intact source generation, valid checkpoint | Resume |
| Journal has truncated tail, all prior records valid | Discard incomplete tail and verify last checkpoint |
| Output longer than checkpoint | Truncate staging to checkpoint target offset after verification |
| Output shorter than checkpoint or checkpoint checksum invalid | `NEEDS_REPAIR` |
| Source generation deleted or modified | Do not resume; restore source from backup or investigate |
| Migration code version incompatible | Run compatible binary or start a successor migration with explicit version |
| `CURRENT` already points to target generation with valid manifest | Mark/recover `COMMITTED`, do not rerun migration |
| `CURRENT` points to source yet target passed validation | Can resume from `READY_TO_COMMIT` |
| Uncertain whether pointer was published | Read-only / outcome unknown until matched against transaction ID |

## Java Example: Writing Batch Before Writing Checkpoint

The following example illustrates the ordering of writing a batch to a staging file. Conversion and checkpoint encoding functions are omitted; in production, checkpoints must be framed with length, version, and checksum.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

record Checkpoint(
    long sourceOffset,
    long targetOffset,
    long lastRecordSequence,
    String batchId,
    byte[] outputSha256
) {
    Checkpoint {
        outputSha256 = outputSha256.clone();
    }

    @Override
    public byte[] outputSha256() {
        return outputSha256.clone();
    }
}

final class MigrationBatchWriter {
    static Checkpoint writeBatch(
            Path targetPath,
            FileChannel journal,
            Checkpoint previous,
            byte[] convertedBatch,
            long nextSourceOffset,
            long lastSequence,
            String batchId,
            byte[] batchSha256)
            throws IOException, NoSuchAlgorithmException {

        if (previous == null || convertedBatch == null
                || batchId == null || batchId.isBlank()
                || batchSha256 == null || batchSha256.length != 32
                || previous.sourceOffset() < 0
                || previous.targetOffset() < 0
                || nextSourceOffset <= previous.sourceOffset()
                || lastSequence < previous.lastRecordSequence()) {
            throw new IOException("Invalid checkpoint");
        }
        byte[] actualBatchSha256 =
            MessageDigest.getInstance("SHA-256").digest(convertedBatch);
        if (!MessageDigest.isEqual(actualBatchSha256, batchSha256)) {
            throw new IOException("Batch digest mismatch");
        }

        try (FileChannel target = FileChannel.open(
                targetPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

            long checkpointOffset = previous.targetOffset();
            if (target.size() < checkpointOffset) {
                throw new IOException(
                    "Output shorter than checkpoint; repair required");
            }

            // Discard any output written past the checkpoint before crash.
            target.truncate(checkpointOffset);
            long nextTargetOffset =
                Math.addExact(checkpointOffset, convertedBatch.length);
            writeFullyAt(
                target,
                ByteBuffer.wrap(convertedBatch),
                checkpointOffset);
            target.force(true);

            Checkpoint next = new Checkpoint(
                nextSourceOffset,
                nextTargetOffset,
                lastSequence,
                batchId,
                actualBatchSha256);

            // Checkpoint frame must have length/version/CRC and be appended.
            appendCheckpointFrame(journal, next);
            journal.force(true);
            return next;
        } catch (ArithmeticException overflow) {
            throw new IOException("Offset overflow", overflow);
        }
    }

    private static void writeFullyAt(
            FileChannel channel,
            ByteBuffer buffer,
            long position) throws IOException {
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer, position);
            if (written == 0) {
                Thread.yield();
                continue;
            }
            position += written;
        }
    }

    private static void appendCheckpointFrame(
            FileChannel journal,
            Checkpoint checkpoint) throws IOException {
        // Serialize a checksummed journal frame; implement per application
        // format and do not use default Java object serialization.
        ByteBuffer frame = encodeCheckpointFrame(checkpoint);
        while (frame.hasRemaining()) {
            journal.write(frame);
        }
    }
}
~~~

This code assumes the journal channel is opened in append mode at the valid end position with a single migration writer. `batchSha256` must be the SHA-256 of `convertedBatch` after target encoding; the checkpoint stores this digest so resume can verify the output batch. `appendCheckpointFrame` and `encodeCheckpointFrame` must produce framed records with CRCs; the journal must be scanned/truncated to its valid tail before resuming. Never share the same journal `FileChannel` across multiple writers without locking.

For the example to withstand power loss, the target staging file and journal should be created during `PREPARING`, forced, and have their directory entries synchronized before starting checkpoints. This snippet only illustrates writing a batch; it does not replace platform-specific initialization and directory synchronization.

When resuming, read the last valid checkpoint, verify output has at least `targetOffset` bytes, check prefix digests if the format requires, and truncate bytes past the checkpoint. If output is shorter than the checkpoint or the prefix checksum fails, never adjust the offset to match file size; transition to `NEEDS_REPAIR`.

## Validation Before Commit

Finishing conversion of each file does not guarantee the entire migration is valid. Before commit, verify:

- All expected input files were processed.
- Every output file exists with size and digest matching the manifest.
- Record or entity counts have no unexpected gaps or duplicates.
- Schema versions and format headers match the target.
- Indexes are rebuilt or updated for the exact generation.
- Sequences/checkpoints have no disallowed gaps.
- Tombstones, IDs, references, and business invariants hold.
- Migration ID / source generation / target generation are consistent across all metadata.
- Sufficient disk space and publish capability exist per durability contract.

Validation should be idempotent without mutating data. If a mismatch is detected, keep staging for investigation or rebuild from source; never publish an "almost right" destination.

## Committing Migration via Manifest/Pointer

When validation passes, migration enters `READY_TO_COMMIT`. The destination is complete yet not yet visible to readers. Commit requires a shared publish point:

1. Write target manifest with source generation, target schema, migration ID, file list, sizes, and digests.
2. Force all outputs and manifest.
3. Re-verify the manifest and all referenced files.
4. Write a temporary pointer pointing to the target generation.
5. Force the temporary pointer.
6. Atomically move the temporary pointer to `CURRENT`.
7. Synchronize directory metadata per platform capability if required by contract.
8. Write/mark migration `COMMITTED` and return receipt.

The pointer/manifest is the logical commit point. If a crash happens before publish, source remains active. If a crash happens after publish yet before the journal records `COMMITTED`, startup must inspect `CURRENT`: if the pointer references the target generation with a valid manifest and matching migration ID, mark the migration committed rather than rerunning it.

If atomic move occurred yet directory sync or response failed, the outcome may be unknown. Do not start a new migration or retry with a different ID. Read `CURRENT`, manifest, and transaction ID to determine state; if indeterminable, remain read-only.

## When Should You Abort?

Aborting is appropriate when migration has not yet committed and continuing is unsafe or no longer desired:

- Source generation no longer matches its pinned digest.
- Migration code/schema mapping is discovered to be buggy.
- Target format is incompatible with deployed application versions.
- Destination is missing files or checkpoints cannot be verified.
- Disk exhaustion or device errors prevent staging completion.
- An operator cancels the plan before commit.
- A newer migration supersedes the old plan while source remains intact and unpublished.

Do not abort merely because the process stopped normally or a batch was incomplete. If source and checkpoints are valid, resuming is usually cheaper. If uncheckpointed batches can be verified and idempotently rewritten, continue.

## Safe Abort Procedure

With the immutable source + staging target model:

1. Acquire exclusive migration lock / fencing token.
2. Verify migration has not committed via `CURRENT`/manifest.
3. Stop workers and wait for in-flight I/O to finish.
4. Append `ABORTING` state to journal and force.
5. Retain manifest, journal, and logs required for audit.
6. Mark target generation as orphan/aborted.
7. Delete staging per retention policy once sure no readers or other processes use it.
8. Append `ABORTED` and force if the journal is retained.
9. Verify `CURRENT` still points to the source generation.

Never delete the source generation during abort. Never delete the journal before saving evidence proving the migration did not commit. Cleanup should be repeatable; if a crash occurs during cleanup, the next run continues deleting remaining staging files.

With in-place migration, aborting is harder: it requires a complete undo log or a restorable backup. You cannot just delete temporary files to go back if part of the source was overwritten.

## Resume vs. Abort: Decision Matrix

| Situation | Decision | Reason |
|---|---|---|
| Output and checkpoint match, source immutable | Resume | Can continue with the next batch |
| Output extends past checkpoint, checkpoint prefix valid | Resume after truncating staging | Bytes past checkpoint were uncommitted |
| Output shorter than checkpoint | `NEEDS_REPAIR` | Journal claims durable data yet output is missing bytes |
| Source digest changed | Abort/restore source | Input is no longer the pinned snapshot |
| Migration code semantics changed | Abort or run compatible binary | Never mix two algorithms within one migration |
| Validation finds error fixable from source | Rebuild file/batch or abort | Never publish bad output |
| Validation finds unexplained error | `NEEDS_REPAIR` | Requires root-cause investigation |
| Target valid, `CURRENT` still source | Resume commit | Destination is ready |
| `CURRENT` already target, journal lacks `COMMITTED` | Reconcile to `COMMITTED` | Commit point already occurred |
| `CURRENT` unreadable or points to missing generation | Read-only/`NEEDS_REPAIR` | Active state cannot be determined |
| Already `COMMITTED` and new writes happened on target schema | Do not abort by pointing back to source | Would lose post-commit mutations |

## Post-Commit Rollback Is a New Migration

Before commit, aborting only discards staging while source stays active. After commit, destination has become primary data. Deleting destination and pointing back to source can lose updates committed after cutover.

To roll back after commit, use one of these strategies:

- **Keep old generation read-only:** if no new writes occurred and cutover did not permit mutations yet, pointer can revert to old generation after verification.
- **Reverse migration:** convert new-schema data back to old schema via a dedicated migration with its own ID/journal/checkpoint.
- **Change log / dual-write:** record all post-cutover mutations in a form replayable or reverse-applicable to the old generation.
- **Restore backup:** restore a backup and accept corresponding RPO; clearly communicate transactions that may be lost.

Never call post-commit rollback an abort. It is a new transaction with its own validation and commit point. If the new schema contains data inexpressible in the old schema, reverse migration may lose data; define explicit conversion policies before cutover.

## Multiple Workers or Multiple Processes Migrating Together

Only one worker may own migration state at a time unless partitions are explicitly designed. If multiple processes run resume concurrently:

- Both read checkpoint `C`.
- Both process the next batch.
- Both write to the same output offset.
- Both append checkpoints or publish manifests.

The outcome can be duplicate records, out-of-order checkpoints, or overwritten outputs.

Use a stable lock file, a single coordinator, or leases with fencing tokens. Locks must be acquired before reading checkpoints and held across mutation/publish regions. With leases, every checkpoint write and commit must validate the current fencing token so stale processes cannot continue after lease expiration.

If partitioning migration, each partition needs its own checkpoint, and the aggregate manifest publishes only when every partition completes and passes verification. Never use a single global progress counter if you cannot tell which partitions committed.

## Migrating While Writers Are Active

If the application keeps accepting writes during migration, the source snapshot taken at the start quickly becomes stale. Options include:

1. **Pause writes:** block writes, pin source generation, migrate, validate, and cut over. Simple, yet incurs write downtime.
2. **Snapshot + change log:** capture source at sequence `S`, migrate snapshot, then replay change logs after `S` into destination.
3. **Dual-write:** write to both old and new schemas during transition. Needs a transaction/repair protocol to prevent divergence.
4. **Read compatibility layer:** keep old data and read both formats for a period, then cut over.

With snapshot + change log, the workflow is typically:

- Pin `S` and source generation.
- Migrate snapshot up to `S` in the background.
- Replay events `S+1` onward into target.
- Briefly close write admission, capture final sequence `T`.
- Replay remaining deltas up to `T` and verify.
- Publish target generation at `T`.
- Reopen writes using the new schema.

Do not cut over when target has only caught up close to the tail. Use a final barrier to guarantee no events slip between the last replay and pointer publish.

## Example Directory Layout

~~~text
store/
  CURRENT
  generations/
    gen-003/
      manifest.bin
      records.dat
      index.bin
    gen-004/
      manifest.bin
      records.dat
      index.bin
  migrations/
    m-104/
      migration.json
      progress.log
      staging/
        records.part
        index.part
~~~

`gen-003` is the immutable source; `m-104/staging` is the working area; `gen-004` is created/published only after validation. `CURRENT` points to only one active generation. Temp files and journals must never be treated by business readers as active data.

## Protecting Source and Disk Space

Migration normally requires extra space because source and target coexist. Before starting:

- Estimate output size and temporary overhead.
- Reserve space for journals, manifests, and validation.
- Keep headroom for recovery or cleanup.
- Check quotas, write permissions, and `FileStore`.
- Verify backups/source generation are readable.

Never delete source to free space before target commits. If space is insufficient for two generations, use another designed strategy such as chunked replacement with WAL/undo; never switch mid-way to overwriting source.

## Security and Compatibility

Migrations read all records and write new files, so:

- Confine paths within the storage root; never accept arbitrary paths from unverified manifests.
- Validate symlinks and file types per policy.
- Bound record lengths, file sizes, and entry counts before allocating.
- Never deserialize arbitrary classes from old data.
- Record explicit source/target schemas and migration code version.
- Never downgrade automatically if the new format contains data unrepresentable in the old format.
- Restrict permissions on staging/journals since they may hold sensitive data.

If a new binary resumes an old migration, it must understand the exact journal format and checkpoint semantics. If incompatible, run a compatible binary or start a new migration workflow after verifying state; never edit versions in the manifest to force a resume.

## Testing Crashes and Resume/Abort

Key cases:

1. Crash before writing an output batch.
2. Crash mid-batch before force.
3. Crash after forcing output yet before checkpoint.
4. Crash after forcing checkpoint.
5. Crash after one file finishes while the next file is incomplete.
6. Truncated journal tail; parser discards only the incomplete trailing record per framing.
7. Output longer than checkpoint; resume truncates uncheckpointed bytes and rewrites the batch.
8. Output shorter than checkpoint or bad checksum; transitions to `NEEDS_REPAIR`.
9. Source generation changed or missing; refuses to continue with altered input.
10. Incompatible migration code version; refuses resume.
11. Crash during validation; validation reruns safely.
12. Crash before pointer publish; `CURRENT` remains source.
13. Crash after pointer publish yet before journal `COMMITTED`; startup reconciles via `CURRENT`/manifest.
14. Crash during abort cleanup; subsequent cleanup continues idempotently.
15. Two processes resuming concurrently; locks/fencing prevent duplicate writes.
16. Writers active during migration; final barrier drops zero events.
17. Post-commit rollback after new writes arrived; reverse migration/change log preserves data.
18. Out of disk space mid-migration; source stays intact and partial target is not published.

After each test, launch a fresh process and verify on-disk state: `CURRENT`, manifest, journal, checkpoints, output digests, record counts, and business invariants. Never verify only in-RAM progress variables.

## Operational Workflow

1. **Pin source:** verify source generation, schema version, and manifest digest.
2. **Assign migration ID:** record plan and target generation in manifest/journal.
3. **Acquire ownership:** lock or fencing token so one worker controls migration.
4. **Convert in batches:** deterministic batch IDs, idempotent outputs.
5. **Force then checkpoint:** output must be durable before checkpoint.
6. **Verified resume:** check journal, source, and output before continuing.
7. **Pre-commit abort:** write `ABORTING`, retain evidence, and run repeatable staging cleanup.
8. **Full validation:** checksums, schemas, record counts, indexes, and invariants.
9. **Single commit:** publish shared manifest/pointer and confirm `COMMITTED`.
10. **Retain source:** clean up only after retention, backup, and rollback windows.
11. **Rollback if needed:** perform reverse migration or restore with explicit RPO.
12. **Observe:** track state, batches, bytes, checkpoints, retries, errors, and disk space.

## Conclusion

An interrupted migration can resume safely only when the application verifies the source generation, journal, checkpoints, and corresponding outputs. Write output first, force data, and only then force the checkpoint; design idempotent batches so retries never duplicate data. Before commit, you can abort by discarding staging and keeping source. After commit, rollback is a new migration because destination has become active data and may have received new changes. A shared manifest/pointer defines the commit point, while a state machine and crash tests enable startup to choose resume, abort, or `NEEDS_REPAIR` without guessing.
