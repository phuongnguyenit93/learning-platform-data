# Migrating Data via a New Generation Instead of Unverified In-Place Edits

## Lesson Objectives

When a data format changes, an application may need to add fields, change data types, normalize keys, change encodings, or rebuild indexes. Editing the existing file in place can look fast: open the file, modify each record, and overwrite it. Yet if the process crashes mid-way, some records may be in the new format while the rest remain in the old format. If the conversion logic has a bug, the original data may also be lost.

A safer approach is creating a new data generation from the old generation. The old generation stays untouched as the source input. Migration reads a defined snapshot, converts into a new generation directory, verifies outputs, and publishes the new generation via a single pointer or manifest. New readers switch to the new generation after cutover; readers already using the old generation can continue reading until finished.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, this approach integrates with `Path`, `Files`, `FileChannel`, immutable segments, manifests, checksums, atomic replacement, inter-process locks, backups, and crash recovery. It makes transformations verifiable, repeatable, and gives a clear rollback path.

This lesson covers:

- Why you should not edit the sole active copy of data in place.
- Format versions, generations, and migration plans.
- Source snapshots and input immutability.
- Creating a staging generation and converting in batches.
- Handling writers that continue producing new data.
- Verifying output before cutover.
- Publishing `CURRENT` atomically and managing reader snapshots.
- Recovering when migration crashes or reruns.
- Rollback before and after new writes arrive.
- Java NIO patterns, backups, observability, and testing.

Java examples in this lesson use Java 11 or later.

## 1. Risks of Editing Active Files In Place

Suppose the current generation stores records like this:

~~~text
formatVersion=1
customerId=42
fullName=An Nguyen
~~~

The new format splits the name:

~~~text
formatVersion=2
customerId=42
givenName=An
familyName=Nguyen
displayName=An Nguyen
~~~

If migration modifies each record in place inside the active file:

1. The first 10,000 records are converted to version 2.
2. The process crashes at record 10,001.
3. The remaining records are still version 1.
4. Readers do not know which schema to use to parse the file.
5. Rerunning migration may misprocess already-converted records or lose data due to partial writes.

If the file has indexes, Bloom filters, or manifests, altering data without synchronizing metadata also causes offset and checksum mismatches.

The root issue is that a single file acts as both the source and the destination of the migration. There is no immutable original copy to compare against or fall back to.

## 2. The Immutable Generation Model

Instead of editing active files, organize data by generation:

~~~text
store/
  generations/
    gen-000041/
      manifest
      records.dat
      records.idx
    gen-000042/
      manifest
      records.dat
      records.idx
  CURRENT
~~~

`gen-000041` is the source. Migration builds `gen-000042` separately. Once the output is complete, `CURRENT` is replaced to point to the new generation.

Principles:

- Published generations are never modified in place by subsequent migrations.
- Migration reads the source generation from a selected snapshot.
- Output is written into a new generation.
- Each generation has its own manifest, format version, and checksums.
- Readers resolve generation via `CURRENT` once per snapshot.
- Old generations are reclaimed only after no readers, backups, or rollbacks need them.

A generation is a logical unit containing data, indexes, and metadata required for readers to interpret it accurately.

## 3. Distinguishing Format Version and Generation ID

These two concepts are not the same:

| Concept | Meaning | Example |
|---|---|---|
| Format version | Byte/schema structure of the data | format 1, format 2 |
| Generation ID | A specific published release of the data | `gen-000041`, `gen-000042` |
| Migration version | Logic version of the conversion | migration 7 |
| Application version | Program version reading/writing data | app 3.4 |

Multiple generations can share the same format version. For instance, compaction produces `gen-43` from `gen-42` without changing schemas. Conversely, a format migration produces a new generation with a different format version.

The manifest should store generation ID, format version, migration ID, and source generation for full traceability.

## 4. Manifest as the Read Contract

A manifest can contain:

~~~text
manifestVersion=1
generationId=gen-000042
formatVersion=2
migrationId=migrate-0017
sourceGeneration=gen-000041
recordCount=250000
dataFile=records.dat
indexFile=records.idx
dataSha256=...
indexSha256=...
firstSequence=1
lastSequence=250000
state=PREPARED
~~~

The manifest tells readers:

- Data structure to parse.
- Files belonging to the generation.
- Sizes, checksums, and record counts.
- Sequence range or high-water mark.
- Lineage/source of the generation.
- Whether the generation is prepared or published.

Never let readers infer format from directory names or file creation times. The manifest must be versioned and checksummed metadata, verified before opening data files.

## 5. Selecting the Source Snapshot

Migration needs a stable input. If the source generation is immutable, you can select the current manifest and pin that generation.

Workflow:

1. Acquire a short metadata lock.
2. Read `CURRENT` and verify the pointer.
3. Read the source manifest.
4. Verify generation and file references.
5. Register a migration pin/lease for the source generation.
6. Record source generation and high-water mark.
7. Release the metadata lock.
8. Read the source outside the lock.

Do not re-read `CURRENT` mid-scan during migration. Even if `CURRENT` changes, migration continues processing the chosen source snapshot.

If source data is still active and mutable, you need a filesystem snapshot, writer locking while capturing metadata, or a WAL/change log to fix a boundary. Never read a file being actively appended to without fixing a snapshot offset.

## 6. Pinning the Source Generation

The source generation must remain alive throughout the migration. An in-JVM registry works if a single process manages the store. With multiple processes, use durable leases or an inter-process pinning mechanism.

Example:

~~~text
store/
  leases/
    gen-000041/
      migration-0017.lease
      reader-uuid-1.lease
~~~

Leases should include generation ID, owner ID, lease ID, creation time, expiration/heartbeat, and format version. Cleanup must not delete the source while a valid migration lease exists.

If a process crashes, stale leases may remain. Recovery must verify owner/expiry per policy. Do not rely solely on `mtime` because processes can pause for long periods or clocks can be adjusted.

## 7. Creating a Staging Generation

Do not write directly into a published generation name. Use a staging directory with a unique migration ID:

~~~text
store/
  staging/
    migrate-0017/
      records.dat.tmp
      records.idx.tmp
      manifest.tmp
      progress.log
~~~

Staging can be left incomplete on crash. It is not yet a valid generation, and readers must never reference it.

When migration finishes:

1. Force data and index.
2. Verify record counts and checksums.
3. Write `PREPARED` manifest.
4. Force manifest.
5. Move staging to the immutable generation name or move each file into the generation area.
6. Publish `CURRENT` once all required files exist and are verified.

If `staging` and `generations` reside on the same filesystem, directory rename can be useful, yet semantics depend on the provider. Designs must check atomic move support and handle cases where it is unavailable.

## 8. Migration Plans Must Be Versioned

A migration plan describes the transformation:

~~~text
migrationId=migrate-0017
fromFormat=1
toFormat=2
transformVersion=3
sourceGeneration=gen-000041
targetGeneration=gen-000042
status=BUILDING
~~~

The plan should be immutable once started, except for progress state updated according to protocol.

If transform code changes between two runs with the same migration ID, results can diverge. Therefore, migration IDs must bind to `transformVersion` or an artifact/build identity.

Do not use generic migration names like `latest`. Every migration needs a unique identifier traceable back to the exact code and schema that executed it.

## 9. Batch Conversion

For large data sets, never load the entire source onto the heap. Read and write in batches:

~~~text
Read source records
       |
       v
Decode format 1
       |
       v
Transform to format 2
       |
       v
Validate transformed record
       |
       v
Append to staging output
       |
       v
Update progress/checkpoint
~~~

Each batch can record:

- Source offset or last source key.
- Processed source sequence.
- Output offset.
- Read/written record counts.
- Checksum or rolling digest.
- Migration job ID.

Progress markers must be written after the corresponding output batch has been forced. If markers are written before output, a crash can cause the next run to skip unpersisted batches.

## 10. Migrations Must Be Idempotent

Recovery may rerun a migration after a crash. Operations need safe repeatability:

- Staging generation name bound to migration ID.
- Each output record carries source identity or sequence.
- Progress records the forced high-water mark.
- Batch retries do not append duplicate records.
- Completed files are hash-verified before reuse.
- Manifest is published only when all artifacts are valid.

Two strategies can be chosen:

1. Delete uncommitted staging and restart from the beginning, if the source remains pinned and cost is acceptable.
2. Resume from a forced, verified checkpoint, if the output format supports identifying completed batches.

Do not resume solely from a plain text progress file lacking checksums or unsynchronized with output.

## 11. Handling Error Records During Transformation

Migration should not silently drop unparseable records. Define an explicit policy:

- Fail fast and halt the generation.
- Write a dedicated quarantine record with source offset and error code.
- Convert via a controlled fallback.
- Let operators decide after reviewing the report.

Dropping records changes record counts and data semantics. That must be reflected in the migration report and approved as a business change.

Never write sensitive payloads into error logs. Use source ID, offset, key hash, and error category.

## 12. Schema Evolution and Compatibility

New format versions must specify how old and new applications interact:

| Reader/Writer | Old format | New format |
|---|---|---|
| Old app | Reads/writes per support | May not understand |
| New app | Can read if compatibility supported | Reads/writes per new schema |
| Migration tool | Reads old source | Writes new target |

Before cutover, confirm all instances can read the new format or have been upgraded. If old apps remain running and understand only format 1, publishing format 2 can break old apps immediately.

A safe rollout typically includes:

1. Deploy apps capable of reading both formats 1 and 2.
2. Keep writers on the old format or enable dual-read.
3. Run migration to format 2.
4. Cut over the generation.
5. Switch writers to format 2.
6. Remove format 1 support only after the rollback window.

Never assume old readers automatically understand new schemas.

## 13. Handling New Writes During Migration

If the system continues accepting writes while migration scans the source snapshot, ensure writes occurring after the high-water mark are not lost.

Three common strategies:

### Pause Writes

Stop writers, capture source snapshot, run migration, cut over, and reopen writes. Simple and easy to verify, yet causes write downtime.

### Replay Change Log

Record new mutations into a WAL/change log with monotonically increasing sequences. Migration builds the base generation up to high-water mark `H`. Before cutover, replay all changes after `H` into the new generation, then lock writers briefly to catch up the tail and switch `CURRENT`.

### Protocol-Backed Dual-Write

Writers write to both old and new generations. This shrinks cutover time yet adds complexity: both writes need shared transaction IDs, sequences, retry/dedup, and recovery. Never just call two independent write methods and assume both succeed.

If no change log or dual-write transaction protocol has been designed, pausing writes is the easiest way to guarantee correctness.

## 14. Replaying Deltas Before Cutover

With a change log, a workflow can be:

1. Choose source generation and high-water mark `H`.
2. Pin source.
3. Transform source into target generation up to `H`.
4. During transform, writers continue appending WAL sequences greater than `H`.
5. Read and replay deltas in sequence order into target generation.
6. Iterate until close to the current tail.
7. Acquire exclusive writer lock.
8. Replay the final remaining deltas.
9. Force target data/index and metadata.
10. Publish `CURRENT` to target.
11. Switch writers to target format/generation.
12. Release writer lock.

Crucially, writers must persist change logs durably per protocol before ACKing callers. If deltas are not durable, migration can miss writes already acknowledged to callers.

## 15. Cutover as a Single Commit Point

Do not replace source files in bulk in place. Use a pointer like `CURRENT`:

~~~text
CURRENT:
  generation=gen-000042
  manifest=generations/gen-000042/manifest
  manifestSha256=...
~~~

Cutover:

1. Verify the new generation is complete.
2. Write `CURRENT.tmp` in the same control directory.
3. Force `CURRENT.tmp`.
4. Re-read and verify the temporary pointer.
5. Atomically replace `CURRENT`.
6. From this point, new readers select the new generation.

Before step 5, old `CURRENT` remains authoritative. After step 5, new `CURRENT` is authoritative. Never let readers pick a generation by picking the highest directory name.

Atomically replacing one pointer does not magically turn multiple files into a transaction; it works because all files of the new generation were written and verified before the pointer ever referenced them.

## 16. Reader Snapshots During Cutover

Readers must read `CURRENT` once, verify the manifest, and hold that generation for the entire read operation. Readers that opened the old generation before cutover continue reading old files.

Example:

~~~text
Reader A pins gen-000041
Migration publishes gen-000042
Reader B pins gen-000042

Reader A -> continues with gen-000041
Reader B -> reads gen-000042
~~~

Old generations are deleted only after no reader pins/leases, backups, migrations, or rollbacks reference them.

If an API paginates across multiple requests, continuation tokens need to carry the generation ID or snapshot token. Do not read page one from generation 41 and page two from generation 42.

## 17. Java: Resolving Files Within a Generation

File paths from a manifest must be confined within the generation directory.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveGenerationFile(
        Path generationRoot,
        String fileName) throws IOException {

    Path root = generationRoot.toRealPath();

    Path relative = Path.of(fileName);
    if (relative.isAbsolute()) {
        throw new IOException("File name must be relative");
    }

    for (Path part : relative) {
        if (part.toString().equals("..")) {
            throw new IOException("Path traversal rejected");
        }
    }

    Path candidate = root.resolve(relative).normalize();
    if (!candidate.startsWith(root)) {
        throw new IOException("Path escapes generation");
    }

    Path current = root;
    for (Path part : root.relativize(candidate)) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Symbolic links not accepted: " + current);
        }
    }

    Path realCandidate = candidate.toRealPath();
    if (!realCandidate.startsWith(root)) {
        throw new IOException("Real path escapes generation");
    }
    return realCandidate;
}
~~~

This is a baseline check. If directories can be concurrently altered by untrusted actors, TOCTOU still exists between check and open. Use proper directory permissions, immutable snapshots, or `SecureDirectoryStream` where supported by the provider.

## 18. Java: Writing Generation Files with Temp and Force

The following example writes a new artifact inside staging. The target file is not yet published to readers.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeArtifact(
        Path stagingDirectory,
        String fileName,
        byte[] bytes) throws IOException {

    Files.createDirectories(stagingDirectory);

    Path root = stagingDirectory.toRealPath();
    Path relative = Path.of(fileName);
    if (relative.isAbsolute() || relative.getNameCount() != 1
            || relative.toString().equals("..")) {
        throw new IOException("Invalid artifact name");
    }

    Path target = root.resolve(relative).normalize();
    if (!target.startsWith(root)) {
        throw new IOException("Target escapes staging");
    }
    if (Files.exists(target)) {
        throw new IOException("Artifact already exists");
    }

    Path temporary = Files.createTempFile(root, fileName + "-", ".tmp");
    boolean moved = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Artifact write made no progress");
                }
            }
            channel.force(true);
        }

        verifyArtifact(temporary, bytes);

        Files.move(
            temporary,
            target,
            java.nio.file.StandardCopyOption.ATOMIC_MOVE
        );
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

In a full implementation, `fileName` must pass an allowlist; `target` must not exist with different content. Atomic move support must be verified on the provider. If the provider does not support atomic move, do not silently downgrade without an alternative protocol.

This method assumes each staging directory belongs exclusively to one migration job and only one writer owns it. Checking that `target` does not exist and moving must be protected by job ownership/locking; never let two workers write the same artifact name.

## 19. Java: Publishing `CURRENT`

This example writes a temporary pointer and atomically replaces `CURRENT`. The caller must hold the metadata lock throughout publish and call it only after the generation is forced and verified.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishCurrent(
        Path controlDirectory,
        Path currentPath,
        byte[] pointerBytes) throws IOException {

    Files.createDirectories(controlDirectory);

    Path temporary = Files.createTempFile(
        controlDirectory,
        "CURRENT-",
        ".tmp"
    );

    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(pointerBytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Pointer write made no progress");
                }
            }
            channel.force(true);
        }

        verifyPointer(temporary);

        try {
            Files.move(
                temporary,
                currentPath,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Atomic replace of CURRENT not supported", e);
        }

        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Creating temp files in the same directory keeps atomic moves within the same filesystem. `force(true)` on a file does not portably guarantee that the directory entry after rename is durable across all operating systems/filesystems. The durability contract must be tested on the real deployment environment.

## 20. Migration Progress and Checkpoints

A progress file can record:

~~~text
migrationId=migrate-0017
sourceGeneration=gen-000041
targetGeneration=gen-000042
sourceHighWaterMark=250000
lastProcessedSequence=120000
outputBytes=73400320
batchNumber=24
transformVersion=3
checksum=...
~~~

Progress is only meaningful if synchronized with output:

1. Write the full batch output.
2. Force output.
3. Verify batch boundaries/checksum.
4. Write progress temp file.
5. Force progress temp file.
6. Atomically replace progress pointer/file.
7. Continue to next batch.

If a crash occurs before progress commit, recovery may re-read the last batch. If output was written yet progress was not updated, recognize already-existing records by sequence/source ID or truncate output back to the committed offset before rerunning the batch.

Never just write `lastProcessed=120000` after writing without forcing the data.

## 21. Resume vs. Restart from Scratch?

Choose the strategy based on cost and complexity:

| Strategy | Advantages | Risks/costs |
|---|---|---|
| Delete staging and restart | Simple, minimal progress state | Costs I/O and time |
| Resume from checkpoint | Fast for large data | Needs synchronized output boundaries and progress |
| Rebuild per partition | Isolates retries | Needs partition identity and per-partition manifests |

If the source is immutable and migration can rerun within acceptable time, restarting is usually safer. If resuming, checkpoints must include source position, output position, sequence, transform version, and checksum.

Never resume staging if the source generation has been reclaimed or the transform version changed.

## 22. Migration State Machine

A migration job can have states:

~~~text
PLANNED
   |
   v
BUILDING
   |
   v
PREPARED
   |
   v
PUBLISHING
   |
   v
PUBLISHED
   |
   v
RETIRED

BUILDING/PREPARED --error--> FAILED or ABORTED
~~~

Meanings:

- `PLANNED`: source and target identified.
- `BUILDING`: transforming data.
- `PREPARED`: output forced and verified.
- `PUBLISHING`: performing cutover.
- `PUBLISHED`: `CURRENT` points to target.
- `RETIRED`: old generation has no remaining reader/backup/rollback references.
- `FAILED`/`ABORTED`: job cannot continue under the current plan.

State transitions must have durable records and checksums. If a crash occurs during `PUBLISHING`, recovery reads `CURRENT` to determine whether cutover committed; never trust the state file alone.

## 23. Recovery on Crash Before Cutover

If `CURRENT` still points to the source generation:

- Target staging has not committed; readers continue using source.
- If output batches were forced and progress is valid, resume may be possible.
- If staging is corrupted or transform version differs, quarantine or delete per job policy after verification.
- Never publish target simply because the new generation directory already exists.

Source remains intact, so migration can restart from scratch if needed.

## 24. Recovery on Crash After Cutover

If `CURRENT` already points to the target generation:

- Cutover committed per protocol.
- New readers select target.
- Old readers may still pin source.
- Recovery verifies target manifest and artifacts.
- Complete the `PUBLISHED` state if the marker was not written yet.
- Do not automatically revert `CURRENT` back to source just because the job state still says `PUBLISHING`.

If target is invalid after cutover, halt normal traffic and perform a controlled rollback/recovery. Never delete source before target passes its verification period and rollback window.

## 25. Rollback Before and After New Writes Arrive

Before target receives new writes, rollback can simply publish `CURRENT` back to the source generation, provided source is intact and compatible with the application.

After target has received new writes, simply pointing `CURRENT` back to source loses those writes. One of the following is needed:

- Replay change log forward or backward into the rollback generation.
- Transform the new target back to the old format if the conversion is reversible.
- Keep writers in compatibility mode and write deltas applicable to both schemas.
- Restore a backup and accept data loss per approved RPO.

Do not claim rollback is safe solely because the old generation still exists. Post-cutover data must be accounted for.

## 26. Format Changes and Information Loss

A migration may be irreversible. For instance, format 1 stores a free-form string, while format 2 splits it into two fields and normalizes whitespace. After normalization, the exact original bytes cannot always be reconstructed.

The migration plan must classify:

- Reversible: has an exact inverse transformation.
- Reconstructable: can be rebuilt from logs/source metadata.
- Lossy: some information is dropped or normalized.
- One-way: no direct rollback exists.

If migration is lossy, retain source generations and backups longer; require explicit approval before deletion.

## 27. Verifying Output Before Publish

Do not publish target simply because transform finished. Verify:

- Every input record in the snapshot was processed or has an approved finding.
- Record counts match transformation rules.
- Key uniqueness and ordering are accurate.
- Format version matches target.
- Data checksums match.
- Indexes point to the right offsets and records.
- Bloom filters were built from the exact key set.
- Sequences/high-water marks are contiguous per policy.
- Manifest references point only to files existing inside the generation.
- No symbolic links/path traversal exist.
- Target does not depend on staging paths.
- Transform report explicitly records dropped/quarantined records.

Re-reading output using the new format's reader implementation tests actual compatibility.

## 28. Cross-Generation Verification

Compare source and target semantically, not only by byte equality.

Examples:

- Total customer IDs before/after.
- Total balances or business amounts.
- Unique key count.
- Quarantined record count.
- Min/max timestamps.
- Sequence ranges.
- Null/default conversion counts.
- Hashes over canonical representations.
- Referential relationships between records.

For schema-changing migrations, byte hashes of source and target will naturally differ. Build comparable canonical views or business invariants.

If an invariant intentionally changes due to the transform, record the expected delta in the migration plan.

## 29. Pre-Migration Backups

Before starting a major migration:

1. Identify source generation and manifest.
2. Pin source generation.
3. Create a consistent backup containing the manifest and all referenced files.
4. Compute/verify digests after copying.
5. Record backup catalog with generation, format version, and sequence range.
6. Test restoring into an isolated root.
7. Only after backup verification start risky migrations.

Do not copy `CURRENT` at one moment and arbitrary segments later if writers/rotations can alter the file set. Backups must pin snapshots or use filesystem snapshots.

## 30. Managing Disk Space

During migration, source and target coexist. Calculate required space:

~~~text
requiredSpace =
    sourceRetainedBytes
  + estimatedTargetBytes
  + indexAndFilterBytes
  + stagingAndTempBytes
  + backupReserve
  + safetyMargin
~~~

If disk space runs out, migration can stall mid-way leaving large staging artifacts. Check free space before starting, yet still handle disk-full errors during writes since other processes may consume space concurrently.

Never delete source to free space before target is published and backups are verified. Use quotas/reservations if the system supports them.

## 31. Concurrent Migrations and Writers

Do not let two migrations modify `CURRENT` without a coordinator. Parallel builds on non-overlapping inputs can be allowed, yet publishing must verify the source generation is still the expected one.

Before cutover:

- Reload the latest `CURRENT`.
- Verify source generation.
- Verify the migration job has not been superseded.
- Verify target still matches current application/schema.
- Acquire exclusive metadata lock.
- Publish via compare-and-swap or pointer generation check.

If `CURRENT` was changed by another migration, the stale job must abort or rebase. Never publish a target built from a stale source.

## 32. Reader and Application Compatibility During Rollouts

A file migration is not purely an offline operation. Running applications may span multiple versions.

Expand/contract strategy:

1. Expand: deploy new readers capable of reading both old and new formats.
2. Migrate: build the new generation.
3. Cutover: publish the new generation.
4. Observe: monitor parse errors, lookups, latency, and invariants.
5. Contract: drop old format support after the rollback window.

If old writers do not understand the new format, prevent them from writing to target after cutover. Upgrade writers first, pause writes, or provide a compatibility layer.

## 33. Observing Migrations

Metrics to monitor:

- Source/target generation.
- Migration ID and transform version.
- Read, written, and quarantined record counts.
- Bytes read/written and throughput.
- Batch duration.
- Progress age and ETA.
- Checksum/validation failures.
- Delta backlog and replay lag.
- Writer lock hold duration at cutover.
- Readers still pinning source.
- Free disk space and staging size.
- Retry/resume/abort counts.
- Remaining rollback window.

Operational logs need migration ID, generation, sequence range, source offset, and error code. Never log sensitive payloads.

## 34. Testing Migration and Crash Recovery

| Scenario | Expected outcome |
|---|---|
| Crash before creating staging | `CURRENT` stays at source |
| Crash mid-batch | Resume/restart neither drops nor duplicates records |
| Crash after output force, before progress | Batch recognized or rewritten idempotently |
| Crash after progress force | Corresponding output is durable |
| Transform error on one record | Fail/quarantine per policy, never drop silently |
| Disk full | Source remains readable, target not published |
| Crash while writing manifest | Old `CURRENT` stays active |
| Crash before atomic replace | New readers still choose source |
| Crash after atomic replace | New readers choose target |
| Reader pinning source | Source is not deleted |
| Writer generates deltas | Deltas after `H` replayed before cutover |
| `CURRENT` changed by another migration | Stale job must not publish |
| Target checksum mismatch | Do not cut over |
| Rollback before new writes | Can publish source if policy permits |
| Rollback after new writes | No lost writes; replay/reverse transform required |
| Restore backup | Generation and manifest match digests |

Tests must run separate processes with fault injection around writes, forces, renames, and `CURRENT` replacement. Unit tests on transform logic alone are insufficient to verify durability.

## 35. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Editing source files in place | Crashes leave mixed-version data | Build a new generation |
| Using folder names as format versions | Cannot trace actual schemas | Store format versions in manifests |
| Reading `CURRENT` multiple times in one request | Mixes generations | Pin one snapshot |
| Building target from a changing source | Missing or duplicate writes | Snapshot/high-water mark and delta log |
| Dual-writing two files without transactions | Generations diverge | Shared transaction log or pause writes |
| Progress advancing ahead of output force | Skips undurable batches | Force output before progress |
| Publishing before verification | Readers open corrupted generations | Validate completely before cutover |
| Picking target by highest name | Picks staging/orphan directories | `CURRENT` is the active source |
| Deleting source right after cutover | Loses rollback and breaks old readers | Pins, retention, and rollback windows |
| Rolling back pointer after new writes | Loses subsequent data | Replay deltas or reverse transform |
| Using new transform version to resume old job | Inconsistent outputs | Bind transform version to job |
| Checking only record counts | Values may be wrong even when counts match | Cross-generation invariants |

## 36. Deployment Workflow

When migrating data to a new format/generation:

1. Define source format, target format, and compatibility matrix.
2. Create a migration ID with an immutable transform version.
3. Choose source snapshot and high-water mark.
4. Pin source generation and take pre-migration backups.
5. Create an isolated staging generation.
6. Transform in memory-bounded batches.
7. Force output before progress/checkpoints.
8. Rebuild indexes, Bloom filters, and metadata.
9. Verify record counts, checksums, and cross-generation invariants.
10. If writers stay active, replay deltas after high-water mark.
11. Acquire writer/metadata lock for a brief cutover.
12. Verify `CURRENT`/source generation has not changed.
13. Atomically publish `CURRENT` to target.
14. Switch writers/readers per compatibility policy.
15. Monitor target and retain source during the rollback window.
16. Reclaim source only after all reader, backup, migration, and rollback references expire.

## Design Checklist

Before starting a migration, confirm:

- Is the source generation immutable and pinned?
- Are format version, generation ID, and transform version separated?
- Does the migration plan have a unique, traceable ID?
- Is target written in an isolated staging area?
- Does batch progress commit only after output force?
- Do retries avoid duplicate appends or dropped records?
- Are writes arriving during migration paused or captured as deltas?
- Are deltas replayed before cutover?
- Do readers pin one generation for the entire read operation?
- Are output data/indexes/filters thoroughly verified?
- Does `CURRENT` serve as the single cutover point?
- Is source retained for readers, backups, and rollbacks?
- Does rollback account for writes occurring after cutover?
- Is there enough disk headroom for source and target to coexist?
- Are crash tests in place before/after force and atomic replace?
- Is source deleted only after all references expire?

## Conclusion

Migrating data via a new generation establishes a clean boundary between a known source and the output under construction. The source remains untouched; migration writes an isolated output, verifies data/indexes/manifests, and publishes via `CURRENT`. Old readers continue using the old generation while new readers switch to the new generation after cutover.

When writers remain active, an explicit strategy is needed: pause writes, replay a change log after the high-water mark, or use protocol-backed dual-writes. Never let incoming updates disappear between the source snapshot and publication time.

Migrations require IDs, transform versions, durable progress, checksums, backups, and a recovery state machine. Rollback is simple only before target accepts new writes; afterward, deltas must be preserved. Reclaim old generations only when readers, backups, and rollbacks no longer reference them. This approach keeps format changes verifiable and recoverable without putting the sole copy of data into a half-old, half-new state.
