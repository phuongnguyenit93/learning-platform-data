# Designing Prepare Records and Commit Markers

A storage transaction may have to update multiple files: segments containing records, indexes pointing to records, a manifest describing the generation, and auxiliary metadata. Filesystems commonly provide atomic rename for a single rename operation, but there is no portable Java command to replace multiple files as an atomic transaction. If an application updates files one by one and crashes midway, the data store may contain part old state and part new state.

To recover from that scenario, the application needs to record transaction intent and commit decisions using a journal. A **PREPARE record** describes the transaction, base generation, new artifacts, and their checksums. A **COMMIT marker** confirms that the transaction passed its commit conditions and that recovery must finish publishing it. Both records must be written in order and durably synchronized.

This lesson designs a multi-file protocol based on immutable generation files and an active manifest pointer. New files are prepared, forced, and verified first; `PREPARE` is written to the journal; artifacts are installed under generation-specific names; `COMMIT` is written and forced; and finally the active pointer is atomically replaced. This lets readers observe a complete generation while recovery can distinguish uncommitted transactions from those with a commit decision.

The examples use `record` and `String.formatted()`, suitable for Java 16 and later. `CRC32C` has been available since Java 9.

## 1. Why Are PREPARE and COMMIT Needed?

Suppose an update needs to change three components:

~~~text
store/
  segments/
    segment-000120.dat
  index/
    records.idx
  metadata/
    current.manifest
~~~

If the writer writes the new segment, then the new index, then the new manifest, a crash can occur between any two steps. In that case:

- The new segment may exist while the index still points to old offsets.
- The new index may point to a segment not yet durably written.
- The manifest may describe the new generation while some artifacts still belong to the old generation.
- Readers may combine files from multiple generations.

The journal records enough evidence to decide whether a transaction must be discarded or completed. `PREPARE` and `COMMIT` serve different roles:

| Record | Meaning | Recovery Behavior |
|---|---|---|
| `PREPARE` | Transaction has prepared all artifacts and declared update intent | Not yet considered committed; can be canceled if `COMMIT` is absent |
| `COMMIT` | Commit decision has been durably recorded | Must finish publishing the transaction if the active pointer does not yet point to it |
| `ABORT` (optional) | Transaction was intentionally canceled | Clean up unreferenced artifacts per retention |

Never infer commit merely from the appearance of new files. Files may have been installed while `COMMIT` was never written; in that case, the transaction has no commit decision yet.

## 2. Choosing a Commit Point for Multiple Files

A recoverable design writes each generation under immutable names and uses a single active pointer as the publication point:

~~~text
store/
  generations/
    generation-000041/
      manifest.json
      segments/
      index/
    generation-000042/
      manifest.json
      segments/
      index/
  CURRENT
  journal/
    transactions.log
  transaction.lock
~~~

Readers read `CURRENT` once, obtain the corresponding generation and manifest, and then open only files within that generation. Writers do not modify files of the active generation. They build a new generation, verify all artifacts, and then replace `CURRENT` via a single atomic move.

The publication point is replacing `CURRENT`. Multiple data files may already be installed under new names yet remain invisible to readers because `CURRENT` still points to the old generation.

Benefits:

- Readers see only the old generation or the new generation.
- No need to sequentially replace multiple active files.
- Recovery can resume publishing a `COMMIT`-marked generation.
- The old generation remains available for readers with open files or active snapshots.
- Cleanup can run later according to leases and retention.

This design requires readers to follow the protocol: read `CURRENT` once per snapshot and never try to discover the latest file by scanning directories.

## 3. Lifecycle of a Transaction

Transaction state machine:

~~~mermaid
stateDiagram-v2
    [*] --> STAGING
    STAGING --> PREPARED: artifacts written, forced, verified
    PREPARED --> INSTALLED: immutable generation files installed
    INSTALLED --> COMMITTED: COMMIT record forced
    COMMITTED --> PUBLISHED: CURRENT pointer replaced
    PUBLISHED --> CLEANED: retention permits cleanup
    PREPARED --> ABORTED: abort before commit decision
    INSTALLED --> ABORTED: abort before commit decision
    ABORTED --> CLEANED
~~~

Meanings:

- **STAGING:** temporary artifacts are being created; no transaction has been written to the journal yet.
- **PREPARED:** all new artifacts are written, forced, and verified; `PREPARE` is durable.
- **INSTALLED:** artifacts have been moved to immutable generation names.
- **COMMITTED:** `COMMIT` marker has been forced to the journal.
- **PUBLISHED:** `CURRENT` points to the new generation and directory metadata has been synced per platform requirements.
- **CLEANED:** temporary artifacts and old generations have been cleaned up once no readers or backups reference them.
- **ABORTED:** uncommitted transaction was canceled.

Never transition from `PREPARED` or `INSTALLED` to a committed state simply because the writer wants to finish quickly. Commit must have an explicit record in the journal.

## 4. Safe Write Ordering

Recommended protocol:

1. Read the active pointer and identify the base generation.
2. Create new artifacts in transaction-private staging.
3. Write each artifact completely, call `force`, and verify size/checksum.
4. Sync staging directory entries if power-loss recovery must locate artifact names.
5. Acquire the transaction lock, re-read `CURRENT`, and confirm the base generation still matches; if it changed, stop and rebase the candidate.
6. Write `PREPARE` to the journal, then force the journal.
7. Move artifacts to immutable generation names; force/sync directories per platform requirements.
8. Re-verify the manifest and all artifacts under their final names.
9. Write the `COMMIT` marker referencing transaction ID, `PREPARE` sequence, and manifest digest; force the journal.
10. Write temporary `CURRENT`, force it, and atomic move to `CURRENT`.
11. Sync the directory containing `CURRENT` using the platform mechanism if power-loss durability is required.
12. Re-read and verify `CURRENT`; only then report success to the caller.
13. Clean up staging and old generations per retention/reader leases.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant S as Staging
    participant J as Journal
    participant G as Generation store
    participant C as CURRENT
    participant L as Transaction lock
    participant R as Reader
    W->>S: Write new artifacts
    W->>S: force + checksum + validate
    W->>L: Acquire lock and recheck base generation
    W->>J: Append PREPARE
    W->>J: force journal
    W->>G: Install immutable generation
    W->>G: Verify installed files
    W->>J: Append COMMIT
    W->>J: force journal
    R->>C: Read current pointer (old generation)
    W->>C: Atomic replace CURRENT
    W->>C: Sync directory metadata
    W->>L: Release transaction lock
    R->>C: Subsequent read receives new generation
~~~

`PREPARE` is forced after staging artifacts are forced and required staging filenames are made durable. `COMMIT` is forced only after all final generation files are installed and verified. `CURRENT` is replaced only after `COMMIT`.

If installation renames files across two directories, the rename modifies entries in both the source and destination directories. For power-loss durability, the adapter must sync all modified parent directories, not only the root generation directory.

If the system only needs to survive process crashes rather than power loss, some directory sync steps may be outside scope. Document the actual durability level clearly; do not equate process crashes with power loss.

## 5. Contents of the PREPARE Record

`PREPARE` must contain enough information for recovery to know what the transaction intended without guessing:

- Unique transaction ID.
- Journal sequence.
- Base generation.
- New generation.
- Manifest path/ID and SHA-256.
- Artifact list: staging path, final generation path, size, and checksum.
- Operation type or transaction type.
- Schema/format version.
- Record counts or statistics for reconciliation.
- Idempotency/source sequence info if the transaction comes from an external batch.

Example logical payload:

~~~json
{
  "transactionId": "tx-9f2a...",
  "baseGeneration": 41,
  "newGeneration": 42,
  "manifest": {
    "finalPath": "generations/generation-000042/manifest.json",
    "sha256": "..."
  },
  "artifacts": [
    {
      "stagingPath": "staging/tx-9f2a/segment-000120.dat",
      "finalPath": "generations/generation-000042/segments/segment-000120.dat",
      "size": 1048576,
      "sha256": "..."
    },
    {
      "stagingPath": "staging/tx-9f2a/records.idx",
      "finalPath": "generations/generation-000042/index/records.idx",
      "size": 81920,
      "sha256": "..."
    }
  ]
}
~~~

Paths in the journal must be relative paths with a constrained grammar. Recovery must verify they stay within the configured root before opening or deleting them. Never trust arbitrary paths from a corrupted journal.

`PREPARE` does not necessarily need to embed the full data payload if staging artifacts are forced and preserved for recovery. If artifacts might be deleted before recovery, `PREPARE` must include full redo data or point to another durable source.

## 6. Contents of the COMMIT Marker

`COMMIT` should be small and explicitly reference the accepted `PREPARE`:

~~~json
{
  "transactionId": "tx-9f2a...",
  "prepareSequence": 8812,
  "newGeneration": 42,
  "manifestSha256": "...",
  "decision": "COMMIT"
}
~~~

Recovery accepts `COMMIT` only if:

- Transaction ID matches a valid `PREPARE`.
- Prepare sequence matches the parsed record.
- New generation and manifest digest match.
- The `COMMIT` record has valid framing and checksum.
- The transaction has no prior valid `ABORT` per protocol.

Do not accept an orphan `COMMIT` record or one referencing a different `PREPARE`. That indicates journal corruption, duplicate sequence, or a writer bug.

The `COMMIT` marker must be forced before the writer reports commit success. Once `COMMIT` is durable, recovery is responsible for completing publication even if the writer dies before updating `CURRENT`.

Distinguish the two points in time: `COMMIT` is the durable decision that the transaction must complete; replacing `CURRENT` is when the new generation is published to readers. Between these two steps, readers can still read the old generation. The writer returns success only after the pointer is published and required durability steps complete; if the process dies during this interval, recovery redoes the publication.

## 7. Framing Journal Records

The journal is an append-only file. Every record needs framing so recovery can scan sequentially and stop cleanly at an incomplete tail:

| Field | Example Size | Purpose |
|---|---:|---|
| Magic | 4 bytes | Identify the journal |
| Format version | 2 bytes | Framing version |
| Record type | 1 byte | `PREPARE`, `COMMIT`, or `ABORT` |
| Flags | 1 byte | Reserved for extensions |
| Sequence | 8 bytes | Monotonically increasing record order |
| Transaction ID | 16 bytes | Transaction identifier |
| Payload length | 4 bytes | Number of payload bytes |
| Payload | Variable | `PREPARE`/`COMMIT` contents |
| CRC32C | 4 bytes | Detect record corruption |

The example fixed header is 36 bytes. Record length equals 36 + payload length + 4-byte checksum. The format must specify byte order, payload bounds, and how unknown record types are handled.

`CRC32C` detects accidental errors. If the journal can be modified by untrusted actors, protect access permissions and consider a MAC or signature; checksums do not protect against tampering.

## 8. Appending to the Journal and Forcing

Writers must serialize sequence assignment and journal appends. The example below assumes the caller already holds the exclusive transaction lock and the record has already been encoded and checksummed:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long appendDurableRecord(Path journal, byte[] encodedRecord)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            journal,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        long start = channel.size();
        ByteBuffer buffer = ByteBuffer.wrap(encodedRecord);
        long position = start;

        while (buffer.hasRemaining()) {
            int count = channel.write(buffer, position);
            if (count == 0) {
                throw new IOException("Journal write made no progress");
            }
            position = Math.addExact(position, count);
        }
        channel.force(true);
        return start;
    } catch (ArithmeticException overflow) {
        throw new IOException("Journal offset overflow", overflow);
    }
}
~~~

This method does not assign sequences, encode records, or acquire locks. Those belong to the same transaction coordinator. Never open multiple channels and append concurrently without locking; two writers can read the same size or assign duplicate sequences.

After `force` returns, Java has requested synchronization of the journal file's content and metadata. Final guarantees still depend on the filesystem, controller, and storage device. If the journal file was newly created, its directory entry may also need platform-specific synchronization.

## 9. Why Force Artifacts Before PREPARE?

`PREPARE` tells recovery that the listed artifacts are ready to be completed or cleaned up. If `PREPARE` is durable while staging files are not yet durable, recovery may find a prepared transaction whose artifacts were lost or truncated after power loss.

Order to maintain:

1. Write staging artifacts.
2. Force each artifact.
3. Check size/checksum.
4. Make directory entries of staging names durable if targeting power-loss durability.
5. Write `PREPARE` and force the journal.

If a crash occurs before `PREPARE`, staging files are orphans and can be cleaned up after confirming no journal record references them. If a crash occurs after `PREPARE`, recovery can rely on the declared artifact list.

## 10. Why Must COMMIT Come After Installing Artifacts?

`COMMIT` is an irreversible decision under a redo protocol. When recovery sees `COMMIT`, it must have all artifacts needed to complete the new generation.

Therefore:

- All artifacts must be installed under immutable generation names.
- Every final artifact must be re-verified by size/checksum.
- The manifest must accurately describe the final artifacts.
- Required directory entries must be made durable per deployment requirements.
- Only then append `COMMIT` and force the journal.

If `COMMIT` is written before final artifacts are ready, recovery might be forced to publish a generation missing files. That is a commit-ordering bug.

## 11. Active Pointer as the Single Publication Point

`CURRENT` should contain snapshot ID, generation, and manifest digest. Example:

~~~text
snapshot=generation-000042
generation=42
manifestSha256=...
~~~

Reader:

1. Open `CURRENT` and read its full contents.
2. Parse the generation and manifest digest.
3. Open the manifest of that generation.
4. Verify the digest and file references.
5. Open segments/indexes within the same generation.

Readers must not re-read `CURRENT` between opening artifacts of the same snapshot; otherwise they could read the generation 42 manifest and then open a generation 43 segment. Store the parsed pointer in a snapshot handle and use it throughout the request.

`CURRENT` must be written to a temporary file in the same directory, forced, and atomically moved. Directory sync after the move depends on the OS and filesystem adapter. Do not treat multiple separate rename operations as a transaction.

## 12. Example Writing the Active Pointer

The code below illustrates writing the pointer after `COMMIT` is durable. The caller must hold the process lock and JVM lock from rechecking the base generation until after directory sync:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

@FunctionalInterface
interface DirectorySync {
    void sync(Path directory) throws IOException;
}

static void publishCurrent(
        Path storeRoot,
        Path pointerTemp,
        Path currentPointer,
        byte[] pointerBytes,
        DirectorySync directorySync) throws IOException {
    Path normalizedRoot = storeRoot.toAbsolutePath().normalize();
    Path pointerParent = currentPointer.toAbsolutePath().normalize().getParent();
    if (!normalizedRoot.equals(pointerParent)) {
        throw new IOException("CURRENT must be directly inside storeRoot");
    }
    if (!pointerTemp.toAbsolutePath().normalize().getParent()
            .equals(currentPointer.toAbsolutePath().normalize().getParent())) {
        throw new IOException("Pointer temp must be in the same directory");
    }

    try (FileChannel channel = FileChannel.open(
            pointerTemp,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(pointerBytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Pointer write made no progress");
            }
        }
        channel.force(true);
    }

    Files.move(
        pointerTemp,
        currentPointer,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);

    directorySync.sync(storeRoot);
}
~~~

This example covers writing the pointer; serializing and validating pointer contents belong to a separate codec. Never use unvalidated paths passed from external requests. If the provider does not support atomic move, abort the transaction and report a clear error; do not fall back to copy/delete and claim atomicity.

Per the NIO contract, when `ATOMIC_MOVE` is requested, other options may be ignored; if the target already exists, the provider decides whether to replace it or fail. Because `CURRENT` normally already exists, verify atomic replacement behavior on the target provider/filesystem using integration tests. If the provider does not support atomic replacement of an existing target, use a tested platform adapter or another pointer design; do not assume `REPLACE_EXISTING` always applies alongside `ATOMIC_MOVE`.

If directory sync fails after the move, the new pointer may be visible within the running process, while durability across power loss is unconfirmed. The caller should not report full success; recovery must re-read the pointer and journal to determine the generation.

## 13. Recovery Based on PREPARE and COMMIT

At startup, recovery scans the journal in sequence order:

1. Read the record header and validate magic/version/type/length.
2. Read the full payload and checksum.
3. Stop at an incomplete tail; do not parse partial trailing bytes as a record.
4. Correlate `PREPARE`, `COMMIT`, and `ABORT` by transaction ID.
5. Verify sequences, checksums, digests, and valid state transitions.
6. Reconcile each transaction against `CURRENT`.
7. Redo transactions that have `COMMIT` but are not yet published.
8. Discard artifacts of transactions without `COMMIT` per policy.
9. Open normal readers/writers only after recovery completes.

Recovery must run under an exclusive transaction lock so no other process reads or publishes while state is being repaired.

## 14. Recovery Decision Table

| Journal | Generation Artifacts | `CURRENT` | Action |
|---|---|---|---|
| No `PREPARE` | Only staging files | Old | Treat staging as orphan after confirming no other transaction references it |
| `PREPARE`, no `COMMIT` | Staging or partial new generation files | Old | Cancel transaction; clean up unreferenced artifacts |
| `PREPARE`, no `COMMIT` | Complete new generation files installed | Old | Still uncommitted; do not publish, clean up per policy |
| Valid `PREPARE` and `COMMIT` | Complete generation files | Old | Redo publishing `CURRENT` to the new generation |
| Valid `PREPARE` and `COMMIT` | Complete generation files | New | Transaction already published; verify pointer and proceed with cleanup |
| `COMMIT` missing `PREPARE` | Any | Any | Journal corruption; halt and require investigation |
| New `CURRENT` without `COMMIT` | Any | New | Protocol violation or corruption; do not accept automatically |
| Duplicate `PREPARE` transaction ID with different payload | Any | Any | Corruption or ID collision; halt recovery |

A `PREPARE` without `COMMIT` must never be automatically promoted to committed simply because the new artifacts exist. To proceed with an uncommitted transaction, an audited new decision or another coordinator protocol recording a commit decision is required.

## 15. Redo Must Be Idempotent

Recovery may run multiple times if the machine crashes again. Therefore, redo must be idempotent:

- Generation names are deterministic and bound to a unique transaction/generation.
- If a target artifact already exists, verify its size/checksum instead of blindly overwriting.
- If `CURRENT` already points to the right generation and digest, do not republish unnecessarily.
- If `CURRENT` points to the expected old base generation, perform the publish.
- If `CURRENT` points to a different generation, do not overwrite; reconcile or report a conflict.
- Duplicate commit markers with the same transaction and digest can be recognized as valid duplicates; differing contents are an error.

Never use timestamps to decide which artifact is newer. Use durably recorded generations and sequences.

## 16. ABORT and Cleaning Up Uncommitted Transactions

An `ABORT` record helps audits confirm a transaction was intentionally canceled:

- Transaction ID.
- `PREPARE` sequence.
- Cancellation reason or error code.
- Sequence of the `ABORT` record.

`ABORT` is optional if the protocol specifies that a `PREPARE` without `COMMIT` after recovery is treated as uncommitted. If `ABORT` is used, it must also be appended and forced before deleting artifacts referenced by `PREPARE`.

Cleanup must not delete:

- Artifacts of transactions with an unpublished `COMMIT`.
- Artifacts belonging to `CURRENT`.
- Snapshots with active reader leases.
- Snapshots within backup retention.
- Artifacts referenced by another transaction.

Before deleting, cross-check the journal, manifest, active pointer, and retention state. Never rely solely on file age or filename prefixes.

## 17. Direct In-Place Replacement of Multiple Active Files

Some systems must keep fixed filenames and cannot move readers to manifest generations. In that case, an undo/redo log and reader/writer locks can be used:

1. Write a before-image or backup for each target file.
2. Force the backups and directory entries.
3. Write `PREPARE` listing targets, before-images, after-images, and checksums; force the journal.
4. Hold an exclusive lock while replacing targets one by one.
5. Force each target and associated directories.
6. Write `COMMIT` and force the journal.
7. Release the lock.

If a crash occurs before `COMMIT`, recovery uses before-images to restore all old files. If a crash occurs after `COMMIT`, recovery uses after-images to redo incomplete files. Readers must acquire a shared lock so they do not observe intermediate state between replacements.

Readers must acquire the shared lock before opening any target file and hold the lock until finished reading the required snapshot. If a reader opened a handle before acquiring the lock, or an external tool bypasses locks, it can still observe inconsistent state.

This design is more complex because it requires storing complete before/after images, managing file handles, and ensuring every reader obeys locking. Readers or external tools ignoring locks can still see partial states. When data can be organized into immutable generations, an active pointer is usually easier to verify and recover.

## 18. Avoiding Deadlocks and Handling Multiple Transactions

If a transaction updates multiple shards or multiple lock files, a global lock acquisition order must be defined. For example, all transactions acquire locks in ascending shard ID order. If process A acquires shard 2 and waits for shard 5, while process B acquires shard 5 and waits for shard 2, both can deadlock.

Guidelines:

- Canonicalize lock key ordering.
- Never invoke arbitrary callbacks while holding a transaction lock.
- Prepare and validate staging before acquiring the lock if possible.
- Recheck base generation under the lock before writing `PREPARE`.
- Hold the lock until after `COMMIT` and active pointer publication.
- Use timeouts or interruptible acquisition per SLA.
- Never allow multiple writers to append to the journal without serializing sequences.

A coordinator can combine an in-JVM lock with a `FileLock` on a stable lock file:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

@FunctionalInterface
interface TransactionAction {
    void run() throws IOException;
}

final class TransactionGate {
    private final Path lockPath;
    private final ReentrantLock jvmGate = new ReentrantLock();

    TransactionGate(Path lockPath) {
        this.lockPath = lockPath;
    }

    void execute(TransactionAction action) throws IOException {
        jvmGate.lock();
        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock processLock = channel.lock()) {
            if (!processLock.isValid() || processLock.isShared()) {
                throw new IOException("Exclusive transaction lock unavailable");
            }
            action.run();
        } finally {
            jvmGate.unlock();
        }
    }
}
~~~

All threads in the JVM must share the same coordinator for the same lock key; creating multiple independent instances can trigger `OverlappingFileLockException`. Every process must also open the exact same stable lock file and hold the lock from rechecking base generation until `COMMIT` and publication complete. Never delete or replace the lock file while the store is active.

If large transactions hold the lock too long, split them into smaller generations or batches with separate commit points instead of trying to shrink locking by skipping base-generation checks.

## 19. Idempotency on Caller Retries

A caller may time out after `COMMIT` is forced but before receiving the response. Retrying the same request can create duplicates if storage does not recognize the previous transaction.

Use a stable transaction ID from the caller or an idempotency key:

- Same transaction ID and same request digest: return the previously committed result.
- Same transaction ID with different request digest: reject as a conflict.
- Transaction without `PREPARE`: can start fresh.
- Transaction with `PREPARE` but no `COMMIT`: recover or abort per policy before retrying.
- Transaction with `COMMIT`: do not reapply business logic; simply complete publication if needed.

Idempotency keys must be retained in the journal or metadata longer than the maximum retry window. Do not erase traces immediately when `CURRENT` switches.

## 20. Crash Testing at Every Boundary

Tests must inject failures after each meaningful step:

| Stop Point | What to Verify |
|---|---|
| Mid-write of artifact | No valid `PREPARE`; staging can be cleaned up |
| After forcing artifact, before `PREPARE` | Orphan artifacts are not published |
| After forcing `PREPARE` | Recovery identifies uncommitted transaction |
| Mid-install of generation files | `CURRENT` remains old; recovery does not publish without `COMMIT` |
| After installing all files, before `COMMIT` | `CURRENT` remains old; candidate is uncommitted |
| After forcing `COMMIT`, before moving `CURRENT` | Recovery redoes publishing the new generation |
| After moving `CURRENT`, before directory sync | Recovery verifies pointer and reconciles durability |
| After directory sync, before response | Retry with same transaction ID creates no duplicate |
| During cleanup | Active generation and referenced artifacts are not deleted |
| Truncated journal tail | Scanner stops at last valid record and handles tail per protocol |

Unit tests check codecs, CRCs, and state machines. Integration tests must run multiple processes when inter-process locks are involved. Only power-loss tests in a representative environment provide evidence of power-loss behavior; killing the JVM only tests process crashes.

## 21. Checking the Journal at Startup

The journal scanner needs resource limits:

- Cap maximum payload length before allocating memory.
- Use checked arithmetic for record end offsets.
- Verify strictly valid sequence progression.
- Verify `CRC32C` and record type.
- Reject empty or invalid-length transaction IDs.
- Stop at an incomplete tail and record the last valid byte offset.
- Never silently skip mid-journal corruption and keep applying subsequent records.

If a mid-journal record fails its checksum, commit information may have been lost. Halt startup or switch to a backup-assisted recovery workflow; never arbitrarily truncate journal sections past an error.

## 22. Checkpointing and Compacting the Journal

An append-only journal grows over time. You can checkpoint once a new generation is published and all transactions before a given sequence are reflected in a durable snapshot:

1. Create a snapshot/checkpoint generation.
2. Force and validate all artifacts.
3. Publish the checkpoint manifest.
4. Write a checkpoint marker to the journal and force it.
5. Only then archive or truncate older journal portions per protocol.

Do not truncate the journal merely because `CURRENT` changed. Ensure recovery no longer needs older `PREPARE`/`COMMIT` records to resolve transactions, idempotency, or redos.

If journal segments are rotated, a journal manifest must record start/end sequences and which segments are still required. Deleting old journal segments is also a directory metadata change that must be accounted for in durability/backup policies.

## 23. Operational Observability

Track:

- Count of transactions in `STAGING`, `PREPARED`, `INSTALLED`, `COMMITTED`, and `PUBLISHED`.
- Latency from `PREPARE` to `COMMIT` and from `COMMIT` to publish.
- Count of `PREPARE` records without `COMMIT`.
- Count of `COMMIT` records needing redo at startup.
- Journal size, tail truncations, and checksum errors.
- Count of orphaned staging artifacts.
- Count of base-generation conflicts.
- Count of caller retries with the same idempotency key.
- Count of aborted transactions and reasons.
- Recovery and checkpoint durations.

Logs need transaction ID, sequence, base/new generation, artifact count, manifest digest, and state transitions. Avoid writing sensitive payloads or secrets into diagnostic journals.

## 24. Checklist Before Using PREPARE/COMMIT

- Is the transaction ID unique and does it support idempotent retries?
- Does `PREPARE` fully describe base/new generations and all artifacts?
- Are artifacts written, forced, verified, and required directory entries durable before `PREPARE`?
- Is `PREPARE` forced before installing final artifacts?
- Do final artifacts use immutable generation names?
- Are all final artifacts verified before `COMMIT`?
- Does `COMMIT` reference the exact `PREPARE` sequence and manifest digest?
- Is `COMMIT` forced before publishing the active pointer?
- Is `CURRENT` the sole publication point and replaced atomically?
- Do readers read the pointer once and use the same generation across the snapshot?
- Does the publish lock guard rechecking the base generation and commit sequence?
- Does recovery redo unpublished `COMMIT` transactions and avoid publishing `PREPARE` without `COMMIT`?
- Are redo/cleanup idempotent if recovery crashes again?
- Are old snapshots retained for readers, backups, and rollbacks?
- Are crash tests executed at every boundary and on the actual deployment filesystem?

## Conclusion

`PREPARE` records the transaction intent alongside the list of prepared artifacts; `COMMIT` records the decision that the transaction must complete. Force staging data before `PREPARE`, install and verify generation files before `COMMIT`, and only then publish the active pointer via a single atomic move. Readers follow only the active pointer so they always read a consistent generation. On crash, a `PREPARE` without `COMMIT` is treated as uncommitted; a durable `COMMIT` must be redone by recovery until the pointer references the right generation. Use transaction IDs, sequences, checksums, and idempotent operations so recovery can rerun safely. If multiple live filenames must be replaced in place, before/after images plus reader/writer locking are needed; that protocol is more complex and safe only when every actor obeys it.
