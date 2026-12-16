# Restoring into an Isolated Area Before Replacing Live Data

## Lesson objectives

Restoring data from a backup should never start by overwriting the directory currently serving the application. A backup may have missing files, mismatched checksums, incompatible formats, unavailable decryption keys, or an inconsistent snapshot state. Extracting directly into the active store can cause a mid-flight failure to mix old and new data, leaving the application unable to start or reading the wrong generation.

A safe workflow creates a dedicated restore area, restores all artifacts there, verifies integrity and usability, and only then executes a controlled cutover. The active store remains untouched throughout preparation. Only after the restore is verified and cutover preconditions are met does the application switch to the recovered data.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, this process uses `Path`, `Files`, `FileChannel`, manifests, checksums, generations, snapshots, WALs, inter-process locks, and atomic replacement. The goal is to preserve a servable active copy, an independently verifiable restored copy, and a clear rollback path.

This lesson covers:

- Why restores must go into a separate staging area.
- Selecting backups, snapshots, and incremental chains properly.
- Validating backup sources before extraction.
- Preventing path traversal, symbolic links, and archive bombs.
- Restoring files in batches with resource limits.
- Verifying checksums, manifests, indexes, and business invariants.
- Checking formats, encryption keys, and compatibility.
- Test-running the application against the isolated restore area.
- Cutting over via pointer/generation while retaining the old active copy.
- Crash recovery, rollback, and handling new writes.
- Java NIO examples, checklists, and restore rehearsals.

Java examples in this lesson use Java 11 or later.

## 1. Restore is more than copying files

A backup may consist of:

- Manifest describing the generation.
- Data segments or record files.
- Indexes and Bloom filters.
- WAL or change logs needing replay.
- Checkpoints and transaction metadata.
- Key IDs or wrapped data keys.
- Backup catalog and checksums.
- Schema/format versions.
- Snapshot and sequence range metadata.

Copying the right number of files does not prove the store is properly restored. An index can point to non-existent offsets; the manifest can reference missing segments; the WAL might not cover acknowledged transactions; wrapped keys might no longer decrypt.

Restore must reconstruct a consistent set of artifacts and verify the relationships among them.

## 2. Why not overwrite the active store immediately?

Suppose the active store currently uses generation 42, and an operator needs to restore backup generation 39.

If extracting directly into the active directory:

1. Some segments from generation 39 overwrite old files.
2. Extraction encounters a disk-full error.
3. Parts of the old index remain behind.
4. The manifest may already have been replaced before all segments arrived.
5. A running application might simultaneously open new and old files.
6. Rollback no longer has an intact active copy to return to.

Staging separates the backup source, restore result, and live serving data into independent areas. If restore fails, staging can be discarded and retried without damaging the active store.

## 3. Three-area model

An illustrative layout:

~~~text
store-root/
  active/
    CURRENT
    generations/
      gen-000042/
  restore-staging/
    restore-2026-12-09-001/
      backup-catalog.json
      generations/
        gen-000039/
      restore-report.json
      RESTORE_STATE
  rollback/
    cutover-2026-12-09-001/
      previous-current
      previous-generation/
~~~

Roles:

- `active`: data currently used by the application.
- `restore-staging`: isolated area for extraction, verification, and test runs.
- `rollback`: retains old generation information or data after cutover.

You do not have to use these exact folder names. What matters is that staging never collides with active paths, is never picked up automatically by normal readers, and is not accidentally cleaned up while restore is running.

## 4. State machine of a restore job

A restore job can transition through:

~~~text
PLANNED
   |
   v
SOURCE_VERIFIED
   |
   v
RESTORING
   |
   v
RESTORED
   |
   v
VALIDATING
   |
   v
VERIFIED
   |
   v
READY
   |
   v
CUTTING_OVER
   |
   v
ACTIVE
   |
   v
FINALIZED
~~~

Error states:

~~~text
RESTORING / VALIDATING -> FAILED
READY -> ABORTED
CUTTING_OVER -> RECOVERY_REQUIRED
~~~

- `PLANNED`: backup and staging target have been determined.
- `SOURCE_VERIFIED`: backup catalog and required artifacts have been verified.
- `RESTORING`: files are being written into staging.
- `RESTORED`: all expected artifacts have been copied/decrypted into staging.
- `VALIDATING`: structural and semantic checks are running.
- `VERIFIED`: all mandatory checks passed.
- `READY`: eligible for cutover, with report and necessary approvals.
- `CUTTING_OVER`: switching the active pointer.
- `ACTIVE`: application has selected the restored generation.
- `FINALIZED`: post-checks completed and rollback reference saved per policy.

State must be persisted durably. After a crash, recovery reads the state alongside the actual `CURRENT`/manifest to determine which step committed. Do not trust a single state file line that might have been written before or after a filesystem operation.

## 5. Choosing the right backup point

Before restoring, establish the recovery objective:

- Which backup generation or snapshot ID?
- Which point in time must data be restored to?
- How many changes may be lost under RPO?
- Must WAL/change logs be replayed after the snapshot?
- Is this a partial tenant/partition restore or a full store restore?
- Is the backup full or incremental?
- Are all links in the incremental chain present?
- Are compatible keys and schemas available?

Do not pick a backup solely by the newest filename. Use the backup catalog, generation ID, sequence range, timestamp, and verified completion state.

## 6. Snapshot consistency

A consistent backup must describe a defined logical point. Copying files individually while a writer modifies the store can yield a backup with a manifest from time `A` and segments from time `B`.

Ways to capture consistent snapshots:

- Pause writers, force data, and capture the manifest.
- Use filesystem snapshots with appropriate consistency semantics.
- Use immutable generations and pin all referenced artifacts.
- Record the WAL high-water mark and back up base files plus replay logs.

If a backup uses a WAL, the catalog must specify the checkpoint/base generation and starting/ending LSNs. Restore must replay the exact range without skipping committed logs or replaying past data absent from the base snapshot.

## 7. Full backups and incremental chains

Incremental backups typically depend on a full backup or earlier incrementals.

Example:

~~~text
full-0040
   |
   +--> inc-0041
           |
           +--> inc-0042
                   |
                   +--> inc-0043
~~~

Before restoring:

1. Identify the root full backup.
2. Identify every required incremental.
3. Verify chain IDs and parent backup IDs.
4. Verify contiguous sequence/time ranges per policy.
5. Check the digest of every artifact.
6. Confirm no link is missing or substituted.
7. Only then begin materializing staging.

An incremental missing its parent cannot be treated as an independent backup.

## 8. Verifying the backup source before extraction

The backup source may be corrupted or tampered with. Check:

- Does the backup catalog have the right schema/version?
- Does the manifest carry a valid signature or MAC?
- Do digests of each archive/segment match?
- Do backup ID, store ID, and generation match the target system?
- Are file count and total bytes within limits?
- Is the key ID supported?
- Are there duplicate artifact names or abnormal paths?
- Is the incremental chain complete?

If the expected digest sits right beside the archive and both can be modified together, checksums prove internal consistency only. An independent trusted catalog/signature or reference is needed to verify authenticity.

## 9. Never extract archives directly into active

An archive can contain paths such as:

~~~text
../../active/CURRENT
C:/data/store/active/records.dat
\\server\share\outside.dat
~~~

Joining an entry name onto the active root and writing the file can allow the archive to write outside the restore directory or overwrite live data.

Always extract into a fresh staging root unique to the restore job. Validate every entry before creating files. Never let the archive dictate the active path or published generation name.

## 10. Blocking path traversal during extraction

For each entry:

1. Parse the entry name into a relative `Path`.
2. Reject absolute paths.
3. Reject `..` components and invalid empty paths.
4. Resolve under the canonicalized staging root.
5. Check lexical containment with `Path.startsWith`.
6. Check that no path component is a symbolic link.
7. Create parent directories under staging per policy.
8. Open files with `CREATE_NEW` and `NOFOLLOW_LINKS` where supported by the provider.
9. Never overwrite a file already created by an earlier entry.
10. Re-verify size and digest after writing.

On Windows, also account for drive prefixes, UNC paths, forward/back slashes, reserved device names, trailing dots/spaces, and case-insensitive collisions. On every platform, never simply replace `".."` strings and assume the path is safe.

## 11. Blocking symbolic links and special files

Archive formats can represent symbolic links, hard links, device nodes, or special entries. Java `ZipEntry` does not provide a complete portable API to interpret external attributes from every ZIP producer.

For untrusted archives:

- Reject entries that are not allowlisted regular files or directories.
- Never create symbolic links from archives.
- Never create hard links.
- Never create FIFOs, sockets, or devices.
- Use an audited archive library when reading platform-specific metadata is required.
- Never enable follow-links during validation or cleanup.
- Protect parent directories from untrusted processes.

If an entry's type cannot be safely determined, reject the archive rather than guessing.

## 12. Guarding against archive bombs and resource exhaustion

An archive can claim or extract into far more data than its compressed size.

Enforce limits:

| Limit | Purpose |
|---|---|
| Max archive bytes | Cap input size |
| Max entry count | Prevent millions of unchecked entries |
| Max entry bytes | Bound single-file size |
| Max total extracted bytes | Prevent expansion bombs |
| Max path depth | Avoid overly deep directory trees |
| Max name length | Bound metadata size |
| Max compression ratio | Detect anomalous archives |
| Max restore duration | Bound job runtime |
| Max open streams | Bound file descriptor usage |

Count actual bytes during extraction. Never trust the uncompressed size declared in headers alone. Upon hitting a limit, halt the job and retain staging in `FAILED` state for investigation or policy-based cleanup.

## 13. Detecting duplicate entries and path collisions

An archive can contain two entries with identical names or two distinct names that collide on the target filesystem.

Example:

~~~text
Records/Customer.dat
records/customer.dat
records/../CURRENT
~~~

On a case-sensitive filesystem, the first two entries are distinct; on a case-insensitive filesystem, they resolve to the same path.

Maintain a registry of canonicalized paths matching target filesystem semantics. Reject duplicates, case-fold collisions, and file/directory conflicts. Never let a later entry silently overwrite an earlier one.

## 14. Choosing the staging location

Staging should:

- Reside on the target filesystem if atomic move/publication is required.
- Have sufficient free space for all restored data and metadata.
- Have permissions restricted to the restore service.
- Have a name tied to a unique restore job ID.
- Not be auto-discovered by production applications as an active generation.
- Carry a state marker so startup cleanup distinguishes running jobs from abandoned ones.
- Be protected from symlinks and path substitution.

If the backup source is on a network share while the active store is on local disk, read from the source and materialize staging on the local volume. Never assume a move across two filesystems is atomic.

## 15. Capacity planning before restore

Estimate required disk space:

~~~text
requiredSpace =
    extractedDataBytes
  + indexAndManifestBytes
  + replayedWalBytes
  + temporaryWriteBytes
  + validationScratchBytes
  + rollbackReserve
  + safetyMargin
~~~

During cutover, staging and the old active store can coexist. If backup or rollback copies must also be retained, include them too.

Check free space before starting, yet still handle mid-run disk-full errors. Other processes can consume space after the initial check. Never delete the active store to free space while staging is not yet `VERIFIED`.

## 16. Writing staging files with temp files and `CREATE_NEW`

For each artifact:

1. Create a temporary file inside the staging directory.
2. Open with restricted write permissions.
3. Stream bytes from the backup.
4. Compute digest while copying.
5. Check byte count.
6. Force the file per the durability policy.
7. Close the channel.
8. Atomically move the temp file to its final artifact name in staging.
9. Record progress after the artifact completes.

If the destination file already exists, verify it belongs to the same restore job and matches the digest before reusing it. Never truncate a file that might belong to another job.

## 17. Java: resolving entries under the staging root

Basic helper example:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveStagingEntry(Path stagingRoot, String entryName)
        throws IOException {

    Path root = stagingRoot.toRealPath();

    if (entryName == null || entryName.isEmpty()
            || entryName.indexOf('\\') >= 0
            || entryName.indexOf(':') >= 0
            || entryName.indexOf('\0') >= 0
            || entryName.startsWith("/")) {
        throw new IOException("Archive entry contains non-portable characters/path");
    }

    String portableName = entryName.endsWith("/")
        ? entryName.substring(0, entryName.length() - 1)
        : entryName;
    String[] components = portableName.split("/", -1);
    for (String component : components) {
        if (component.isEmpty() || component.equals(".")
                || component.equals("..")) {
            throw new IOException("Archive entry contains path traversal");
        }
    }

    Path relative = Path.of(portableName);
    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new IOException("Archive entry must be a relative path");
    }

    for (Path part : relative) {
        String name = part.toString();
        if (name.equals("..") || name.isEmpty()) {
            throw new IOException("Archive entry contains path traversal");
        }
    }

    Path candidate = root.resolve(relative).normalize();
    if (!candidate.startsWith(root)) {
        throw new IOException("Archive entry escapes staging root");
    }

    Path current = root;
    for (Path part : root.relativize(candidate)) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Staging path contains a symbolic link");
        }
    }

    return candidate;
}
~~~

This performs basic lexical and component checks. If an untrusted process can concurrently modify the staging directory, TOCTOU races remain between check and open. Protect parent directories with ACLs/permissions, use directory handles or `SecureDirectoryStream` when supported by the provider, and open files with `NOFOLLOW_LINKS`.

## 18. Java: streaming an entry with a byte limit

Helper example copying an entry from an `InputStream` to a new file while computing SHA-256:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static long copyEntry(
        InputStream input,
        Path target,
        long maxBytes,
        MessageDigest digest) throws IOException {

    if (maxBytes < 0 || digest == null) {
        throw new IllegalArgumentException("Invalid limit or digest");
    }

    long total = 0L;
    byte[] bytes = new byte[64 * 1024];

    try (FileChannel output = FileChannel.open(
            target,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE,
            LinkOption.NOFOLLOW_LINKS)) {

        int count;
        while ((count = input.read(bytes)) != -1) {
            if (count == 0) {
                continue;
            }

            if (total > maxBytes - count) {
                throw new IOException("Entry exceeds size limit");
            }

            digest.update(bytes, 0, count);

            ByteBuffer buffer = ByteBuffer.wrap(bytes, 0, count);
            while (buffer.hasRemaining()) {
                int written = output.write(buffer);
                if (written <= 0) {
                    throw new IOException("Staging write made no progress");
                }
            }

            total += count;
        }

        output.force(true);
    }

    return total;
}
~~~

The caller must create validated parent directories, instantiate a fresh `MessageDigest` per file, and compare the digest against the trusted catalog. If copying fails, partial files must remain identifiable under the job state for cleanup/restart per policy; never publish that entry into the manifest.

## 19. Bounding total extracted bytes

Beyond per-file `maxBytes`, a restore job needs a global counter. Across multiple entries, check for overflow before adding:

~~~java
static long addWithinLimit(long current, long delta, long limit)
        throws IOException {
    if (delta < 0 || current > limit - delta) {
        throw new IOException("Total restored data exceeds limit");
    }
    return current + delta;
}
~~~

Update total extracted bytes after every chunk read. If multiple workers extract in parallel, use an atomic counter that reserves budget upfront; never add only after writing, as concurrent workers could simultaneously exceed the budget.

## 20. Batch restore and durable progress

For large backups, never hold the entire entry list or payloads in the heap.

Each batch can persist:

- Restore job ID.
- Backup ID and chain ID.
- Entry ID or relative path.
- Expected size/digest.
- Bytes written.
- Entry completed flag.
- Transform/decryption version.
- Progress sequence.
- Checksum of the progress record.

Safe order:

1. Write artifact to temp.
2. Force and verify the artifact.
3. Publish the artifact inside staging.
4. Write a durable progress marker.
5. Proceed to the next entry.

If a crash occurs before recording progress, the retry checks whether the artifact already exists and matches its digest. If it matches, it can be marked complete; otherwise, delete the partial file in isolated staging and re-copy per policy.

## 21. Incremental restore and WAL replay

If the backup consists of a base snapshot plus a WAL:

1. Restore base files into staging.
2. Verify the base manifest and checkpoint.
3. Determine the durable log end from the catalog.
4. Verify all WAL segments requiring replay.
5. Replay in LSN/sequence order.
6. Skip already-applied records using `pageLSN`/version guards.
7. Handle uncommitted transactions per the recovery protocol.
8. Force recovered data/index/metadata.
9. Write a recovery completion marker.
10. Run post-replay validation.

Never replay WAL based solely on file timestamps. Use LSNs/sequences and the storage format's transaction semantics.

## 22. Partial restore and dependency closure

Restoring a single tenant or partition can reduce recovery time, but data may carry cross-references:

- Records referencing blob files.
- Indexes referencing segments.
- Manifests referencing generations.
- Transaction logs spanning multiple keys.
- Foreign references connecting multiple partitions.

Before a partial restore, determine the dependency closure: every artifact required to read and verify the target object. If closure cannot be determined, restore the full snapshot or use an application-level export/import tool with well-defined semantics.

Never copy a handful of files by name and assume a partition is standalone.

## 23. Post-restore checksum verification

Include at least two layers of checks:

- Artifact checksums: do file bytes match the backup catalog?
- Logical validation: are data contents and relationships valid?

A file copied with the exact byte count but a wrong checksum must be rejected. A file with a valid checksum referenced wrongly by the manifest still leaves the store invalid.

With encryption, verify the ciphertext digest first, then attempt authenticated decryption using the appropriate key. AEAD tags authenticate ciphertext/AAD, but do not replace manifest and cross-file invariant checks.

## 24. Verifying manifests and file references

Verify:

- Store ID and generation ID match the restore job.
- Format version is supported.
- Every file referenced by the manifest exists.
- No duplicate file IDs.
- Sizes and digests match.
- Sequence ranges are valid.
- Index generation matches data generation.
- `CURRENT` target stays within the staging root.
- No path traversal or out-of-policy symlinks.
- No required files are missing.
- Orphan files are classified, never automatically added to the manifest.

Never select a generation by largest folder name. Only verified manifests/pointers determine which data is an active candidate.

## 25. Structural validation and semantic validation

Structural validation checks format integrity:

- Magic numbers, versions, and headers.
- Record lengths and framing.
- CRCs/checksums/tags.
- Offsets, sequences, and LSNs.
- Manifest schema.
- Index references.
- WAL boundaries.

Semantic validation checks data meaning:

- Key uniqueness.
- Referential integrity.
- Record counts.
- Sequence continuity per policy.
- Balance totals or business aggregates if invariants exist.
- Tenant/partition ownership.
- Timestamp ranges.
- Transaction states.
- Required fields and schema rules.

A backup can pass structural validation while remaining logically flawed due to a bug that existed before the backup. Define validation scope clearly and report what was not verified.

## 26. Verifying the application can read the restored copy

After file validation passes:

- Launch the exact application version or migration reader in an isolated environment.
- Point the data root configuration to staging.
- Prevent the restore test process from accessing the active store.
- Run startup recovery if needed.
- Execute read-only smoke tests.
- Check lookups, scans, indexes, and representative queries.
- Confirm there are no parse or checksum error logs.
- Record the application version, config version, and format version.

If startup can write metadata, checkpoints, or WAL entries, run only on the isolated staging copy. Never point a test process at the backup source or the active store.

## 27. Preventing staging from being mistakenly selected as active

Restore directory names must not live inside a namespace scanned automatically by readers to pick generations. If the system uses `CURRENT`, the active pointer must keep pointing to the old generation until cutover.

Place staging in a separate root or under a dedicated namespace unrecognized by normal readers. The restore job must carry markers and ownership so cleanup does not delete it accidentally.

If an application picks generations by directory enumeration or newest name, replace that mechanism with an explicit manifest/`CURRENT` before using staged restores.

## 28. Verifying encryption keys and decryption access

Backup ciphertext may be valid yet unrestorable if the key is gone.

Before cutover:

- Verify KMS/HSM or keystore availability.
- Verify key ID/version still exists.
- Verify the service identity has unwrap permissions.
- Test decrypting sample objects and all required formats.
- Verify AAD shares the same identity/generation semantics.
- Check key rotation and key recovery.
- Never export plaintext keys into staging or reports.

Do not treat "the backup file is readable" as proof the data can be decrypted.

## 29. Application and format compatibility

A restore may bring data from an older format onto a newer application or vice versa.

Verify:

- Does the application version have a reader for the format version?
- Is migration mandatory before cutover?
- Is the index version compatible?
- Are the encryption algorithm/key versions supported?
- Do configs/schemas match?
- Are any specific plugins/codecs required?
- Does a downgrade lose new fields or data?

If migration is needed, execute it inside staging into a new generation, re-validate, and cut over only the final verified generation.

## 30. Restore report

A structured report may contain:

~~~json
{
  "restoreJobId": "restore-2026-12-09-001",
  "backupId": "backup-0043",
  "sourceGeneration": "gen-000039",
  "targetGeneration": "gen-000039-restored",
  "formatVersion": 2,
  "state": "VERIFIED",
  "snapshot": {
    "highWaterMark": 820000,
    "walReplayedThrough": 835500
  },
  "summary": {
    "entriesExpected": 18,
    "entriesRestored": 18,
    "bytesRestored": 104857600,
    "checksumFailures": 0,
    "structuralErrors": 0,
    "semanticErrors": 0
  },
  "applicationSmokeTest": "PASS",
  "cutoverReady": true
}
~~~

The report should note errors, warnings, skipped entries, unsupported formats, and validation limitations. Never write plaintext data or key material into the report.

## 31. `VERIFIED` and `READY` criteria

Mark `VERIFIED` only when:

- Backup chain is verified.
- All mandatory artifacts are restored.
- Digest and authentication checks pass.
- Manifest and references are valid.
- WAL replay completed up to the target point.
- Structural validation passes.
- Semantic validation passes per policy.
- Application smoke tests pass if required.
- No files were skipped without policy approval.

`READY` additionally requires:

- Enough disk space for cutover and rollback.
- A writer/reader coordination plan.
- Expected active generation to compare against.
- A rollback procedure.
- Required operational approvals.
- A maintenance window or delta replay plan.

Never cut over automatically simply because a restore command returned exit code 0.

## 32. Cutover via the `CURRENT` pointer

For stores supporting immutable generations, the safest approach keeps both the old generation and the restored generation, then swaps `CURRENT`.

~~~text
Before:
  CURRENT -> gen-000042

Staging verified:
  restore-staging/restore-001/gen-000039

After generation install:
  generations/gen-000039-restored/

After cutover:
  CURRENT -> gen-000039-restored
~~~

Sequence:

1. Move/install the verified target generation into the `generations` namespace per the rename/copy protocol.
2. Force and verify final artifacts in the new location.
3. Acquire the exclusive metadata/writer lock.
4. Re-read `CURRENT` and compare against the expected active generation.
5. Stop writers or block writes during cutover.
6. Replay any final deltas if needed.
7. Write `CURRENT.tmp` pointing to the restored generation.
8. Force the pointer file.
9. Atomically replace `CURRENT`.
10. New readers pick the restored generation.
11. Write a cutover marker and release the lock.
12. Retain the old generation for active readers and rollback.

Never publish the pointer before the target is in its stable location and all referenced files exist.

## 33. Java: writing and publishing `CURRENT` atomically

Pointer file example. The caller must hold the metadata lock and have already verified the target generation.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishCurrent(Path controlDir, Path current, byte[] pointer)
        throws IOException {

    Path directory = controlDir.toRealPath();
    Path target = current.toAbsolutePath().normalize();

    if (!target.getParent().equals(directory)) {
        throw new IOException("CURRENT must reside inside the control directory");
    }

    Path temporary = Files.createTempFile(directory, "CURRENT-", ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(pointer);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("CURRENT write made no progress");
                }
            }
            channel.force(true);
        }

        verifyPointerFile(temporary);

        try {
            Files.move(
                temporary,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Atomic CURRENT replacement is not supported", e);
        }

        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

In a complete implementation, the pointer should include the generation ID, relative manifest path, manifest digest, and expected sequence. Readers must read the pointer once, verify the manifest, and pin that generation for the entire request.

Atomic move does not guarantee directory entries are durable across power loss on every filesystem. Directory forcing and rename durability depend on provider/OS; test in the deployment environment and do not claim portable guarantees beyond actual capabilities.

## 34. Reader snapshots and writer coordination

Readers using the old generation must continue reading safely after cutover. New readers must select the new generation.

- Readers read `CURRENT` once.
- Verify the manifest and pin the generation.
- Do not re-read `CURRENT` mid-request or across a pagination session.
- Writers must be paused, switched to the new generation, or replay deltas per protocol.
- Cleanup must not delete old generations while reader pins remain.
- Continuation tokens should carry the generation/snapshot ID if spanning multiple requests.

If readers keep fixed paths and open files by names that can be replaced, a generation snapshot or open-handle mechanism matching filesystem semantics is required.

## 35. Handling writes occurring after the backup point

Restoring an older backup can lose writes acknowledged after the backup timestamp. Three options exist:

1. **Accept RPO:** stop writers and restore to the selected backup point; document the window of lost data.
2. **Replay WAL/change log:** restore the base snapshot and replay records after the high-water mark up to the target sequence.
3. **Business reconciliation:** idempotently re-ingest transactions from another source.

Never automatically merge the active directory with the backup. Arbitrary file merging can leave inconsistent state across data, indexes, and WAL.

Before cutover, record the recovered-through sequence and the data range lying outside the restore point.

## 36. Rollback after cutover

Keep the old active generation within a rollback window. If post-cutover smoke tests fail and no new writes have occurred, `CURRENT` can be published back to the old generation per protocol.

If the restored generation has already accepted new writes, flipping `CURRENT` back to the old generation loses those writes. You need to:

- Replay the change log onto the rollback generation.
- Export/reconcile new writes.
- Run a reverse migration if possible.
- Or accept controlled data loss within an approved RPO decision.

Rollback is a data procedure, not merely renaming a folder.

## 37. Cutover when the application does not support `CURRENT`

Some applications use a single fixed active directory. This requires a maintenance procedure:

1. Stop all writers and readers that may open files.
2. Verify processes have exited and locks are released.
3. Take a backup/snapshot of the current active store.
4. Move the old active store to a rollback location.
5. Move restored staging into the active location using a tested protocol.
6. Verify files/manifest at the active path.
7. Start the application.
8. Run smoke tests.
9. If tests fail, stop the application and restore the old active copy.

Renaming two directories sequentially does not form an atomic transaction on every filesystem. A window can exist where the active path is absent or half-swapped. Stop readers/writers, maintain recovery markers, and test crashes at each step. If high availability is required, design a `CURRENT`/generation pointer.

## 38. Crash matrix for restore and cutover

| Crash point | Expected state after restart |
|---|---|
| Before downloading backup | Old active intact |
| Mid-extraction | Old active intact; staging partial |
| After file write, before progress | Verify file then resume or re-copy |
| After progress force | Corresponding artifact is already forced |
| During WAL replay | Safely replay via LSN/version guards |
| After `VERIFIED`, before `READY` | Re-validate staging |
| After `READY`, before cutover | Active still points to old generation |
| During generation install | Recovery inspects target/orphans and never publishes missing files |
| Before atomic `CURRENT` replace | New readers still pick old generation |
| After atomic `CURRENT` replace | New readers pick restored generation |
| After cutover, before marker | Reconcile `CURRENT` and finalize marker |
| After cutover, while old readers pin | Retain old generation |
| During rollback | Reconcile pointer and write log before proceeding |

Tests must run in separate processes, terminate at write/force/move points, and verify after restart. Unit tests that only copy files do not test crash consistency.

## 39. Keeping staging and active access permissions separate

Staging can contain sensitive data identical to active. Protect it:

- Only the restore service account may write to staging.
- Operators get read access only to necessary reports.
- Do not let production processes scan staging automatically.
- Encrypt staging if backup/data-at-rest policies require it.
- Never write plaintext keys into staging.
- Never log payloads when validation fails.
- Set retention for failed staging.
- Audit access and cleanup.
- Keep the backup source immutable.

Even if staging sits on the same filesystem, permissions must remain separated; sharing a volume does not mean sharing a trust boundary.

## 40. Cleaning up staging after restore

After cutover succeeds, staging may still contain temp files and reports. Before cleanup:

- Verify the target generation is installed.
- Verify `CURRENT` points to the target.
- Verify the restore report has been saved.
- Retain artifacts needed for audit per retention policy.
- Ensure no process is still using staging.
- Delete temporary files via identity-bound tasks.
- Never accidentally delete the backup source or rollback generation.

Failed staging needs retention and ownership. Never automatically delete a job in `RESTORING` or `VALIDATING` merely because its `mtime` looks old.

## 41. Restore rehearsals and measuring RTO/RPO

A backup workflow is trustworthy only once restores have been tested.

A restore rehearsal should:

- Pick a representative backup and incremental chain.
- Restore into an isolated environment.
- Verify checksums, manifests, and WAL.
- Run application/reader smoke tests.
- Measure download, extraction, replay, and validation durations.
- Measure simulated cutover duration.
- Verify rollback.
- Document issues and update runbooks.

RTO is the target time to recover the service. RPO is the maximum acceptable data loss in time/sequence. Staging restores taking longer than expected can cause RTO misses even when backups are completely valid.

## 42. Metrics for restore jobs

Monitor:

- Backup ID and source generation.
- Restore job ID and target generation.
- Bytes downloaded/read.
- Bytes extracted/written.
- Entries expected/restored/skipped.
- Checksum/tag failures.
- WAL replay start/end LSN.
- Restore throughput.
- Validation duration.
- Application smoke test result.
- Staging disk usage.
- Active generation before/after cutover.
- Reader pin count.
- Cutover duration.
- Rollback window.
- Retry/error counts.

Log only IDs, sequences, error codes, and sanitized logical paths. Never log plaintext data, tokens, or key material.

## 43. Java: verifying the digest of a staging file

Streaming SHA-256 example:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 unavailable in runtime", e);
    }

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {

        ByteBuffer buffer = ByteBuffer.allocate(1024 * 1024);
        long position = 0L;

        while (true) {
            buffer.clear();
            int read = channel.read(buffer, position);

            if (read < 0) {
                break;
            }
            if (read == 0) {
                throw new IOException("Staging read made no progress");
            }

            position += read;
            buffer.flip();
            digest.update(buffer);
        }
    }

    return digest.digest();
}
~~~

Compare digests using constant-time comparison when used in secret authentication contexts; for public checksums, standard byte comparison is usually sufficient. What matters is that the expected digest comes from a trusted backup catalog/reference. If the file changes concurrently while hashing, the result may not represent a consistent snapshot; staging requires a single writer and must never be published before validation.

## 44. Restore reports and independent evidence

Keep a reproducible report containing:

- Restore job ID.
- Backup/catalog ID.
- Source snapshot/generation.
- Target staging/generation.
- Tool and application versions.
- Format/schema versions.
- File count and byte count.
- Digest verification result.
- WAL replay range.
- Structural/semantic validation results.
- Warnings/errors/inconclusive checks.
- Cutover decision and expected `CURRENT`.
- Timestamp and approving actor.

Reports should be stored outside staging if staging will be cleaned up. If reports serve as audit evidence, protect their integrity and write permissions. Do not treat a report generated by the same process as independent evidence if that process could be compromised.

## 45. Common design errors

| Error | Consequence | Mitigation |
|---|---|---|
| Extracting directly into active | Mixes old/new files on crash | Restore into isolated staging |
| Selecting backup by latest filename | May select an incomplete backup | Use catalog/generation/sequence |
| Copying files without a snapshot | Inconsistent backup | Freeze, snapshot, or immutable generations |
| Skipping an incremental in the chain | Missing data | Validate parent/chain before restore |
| Trusting archive paths | Path traversal/writing outside root | Resolve under staging and validate |
| Following symlinks from archives | Writing/deleting outside staging | Reject links/special files |
| Unbounded extracted bytes | Archive bomb/disk full | Bound entries and total bytes |
| Checking file checksums alone | Manifest/index may still be wrong | Cross-file and semantic validation |
| Skipping key testing | Backup cannot be decrypted | Test KMS/keys before cutover |
| Publishing before verification | Readers open flawed generation | Require `VERIFIED` before `READY`/`CUTOVER` |
| Readers reading `CURRENT` multiple times | Single request mixes generations | Pin snapshot once |
| Deleting old active immediately | Loses rollback | Maintain a rollback window |
| Rolling back pointer after new writes | Loses recent writes | Replay/reconcile deltas |
| Renaming two directories assuming atomicity | Gap/crash states | Locks, markers, and recovery protocols |
| Cleaning up staging by `mtime` | Deletes active job | State/leases/ownership |
| Never testing restores | Actual RTO/RPO unknown | Periodic restore rehearsals |

## 46. Implementation workflow

When restoring file data before replacing the active store:

1. Identify RPO, backup ID, snapshot, and source generation.
2. Verify the full/incremental chain, catalog, digests, and authenticity.
3. Check keys, format versions, and application compatibility.
4. Compute required capacity for staging, replay, and rollback.
5. Create a dedicated staging root with proper permissions and a unique job ID.
6. Extract per allowlist, blocking traversal, symlinks, and special files.
7. Bound entry counts, file sizes, total bytes, and duration.
8. Write files via temp/`CREATE_NEW`, force, and verify digests.
9. Replay WAL by LSN/sequence if required.
10. Verify manifest, data, index, checksums, and cross-file references.
11. Run semantic validation and application smoke tests on staging.
12. Record `VERIFIED`/`READY` report and confirm expected active generation.
13. Acquire writer/metadata lock, pause writers or replay final deltas.
14. Install the verified generation and atomically publish `CURRENT`.
15. Retain the old active copy for readers, backup, and rollback.
16. Monitor post-cutover health, check RTO/RPO, and clean staging only when safe.

## Design checklist

Before replacing live data with a restored copy, confirm:

- Are the backup point and RPO clearly defined?
- Is the snapshot consistent and the incremental chain complete?
- Have the backup catalog/digests/signatures been verified?
- Is staging isolated from the active path?
- Are archive entries blocked from path traversal, symlinks, and special files?
- Are entry counts, total bytes, file sizes, and compression ratios bounded?
- Are duplicate/case-fold path collisions rejected?
- Are temp files written, forced, and verified before publication?
- Does WAL replay have clear LSNs/high-water marks?
- Are manifest, segments, index, and keys cross-verified?
- Do structural and semantic validations pass?
- Do application smoke tests run on isolated staging?
- Is expected `CURRENT` re-checked under the lock?
- Are writers and readers coordinated during cutover?
- Is crash recovery handled at every install/publish step?
- Is the old active generation retained for rollback and reader pins?
- Does rollback account for writes occurring after cutover?
- Does the restore report record evidence and validation limits?
- Do restore rehearsals measure actual RTO/RPO?

## Conclusion

Restoring into an isolated area keeps the active store intact throughout downloading, extracting, replaying, and verifying a backup. Staging becomes an active candidate only after the backup chain, checksums, manifest, index, decryption keys, structural invariants, and semantic invariants are all verified per policy.

Cutover requires an explicit commit point. For generation-aware stores, publish `CURRENT` after the target is complete and readers pin snapshots once. For applications using a fixed directory, stop readers/writers and use a swap protocol with recovery markers; never assume two renames constitute an atomic transaction.

Retain the old generation for active readers and rollback. If the target has already accepted new writes, rollback must preserve deltas rather than merely repointing to old data. Periodic restore rehearsals validate backups, keys, runbooks, and RTO/RPO under realistic conditions. When staging, validation, cutover, and rollback have explicit states, recovery never leaves live data half-old and half-new.
