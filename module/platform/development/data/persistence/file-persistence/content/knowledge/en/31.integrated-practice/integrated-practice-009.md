# Creating a Backup and Restoring to a New Data Directory

A backup is only useful if it can be restored successfully and opened by the storage engine. Copying individual files while the application is still writing can produce an inconsistent dataset: the manifest already points to a new segment that has not been copied yet, the journal is cut mid-record, or a checkpoint corresponds to a different point in time than the data files. Therefore, this lab builds a backup procedure with a consistency boundary, integrity verification, and restore into a new data directory.

We assume a Java application persists data across multiple files inside a storage root. The repository has manifests or metadata identifying the active generation, a journal recording recent changes, and segment/checkpoint files holding data. The objective is to create an independent backup verified with SHA-256, then restore into a new path to run recovery and validation before switching the application to the new data directory.

The lab prioritizes offline full backups because they are straightforward to understand and verify. Later sections extend to online snapshots, where the storage engine must pin a consistent generation while the application keeps writing. Both approaches obey the same rule: a backup is declared complete only after every required file has been copied and verified.

## 1. Desired Outcomes

After this lab, you can:

1. Identify which files form a consistent repository state.
2. Stop admission, drain writers, and force data before an offline backup.
3. Copy files into a new backup directory without overwriting prior backups.
4. Generate a manifest listing each file's relative path, size, and SHA-256 digest.
5. Mark the backup complete only after the manifest and all payloads are written.
6. Verify a backup prior to restoring.
7. Restore into a new storage root without modifying the backup source.
8. Run recovery/validation on the new directory and compare against expected state.
9. Cut over the application to the new directory with a rollback path.
10. Test mid-process failures, corrupted files, missing files, bad manifests, and repeated restores.

## 2. Lab Data Model

To use a concrete example, assume the repository has the following layout:

~~~text
data-root/
├── repository.meta
├── CURRENT
├── manifest/
│   └── generation-0042.meta
├── journal/
│   ├── journal-0007.log
│   └── journal-0008.log
├── segments/
│   ├── segment-0101.dat
│   └── segment-0102.dat
├── checkpoints/
│   └── checkpoint-0042.bin
├── tmp/
└── LOCK
~~~

Meaning:

| Component | Role | Back Up? |
|---|---|---|
| `repository.meta` | Store identity, format version, and metadata needed to open the repository | Yes |
| `CURRENT` | Pointer/active generation | Yes, if the protocol uses this file to select manifests |
| `manifest/` | Lists segments/checkpoints belonging to published generations | Yes |
| `journal/` | Transactions to replay after checkpoint | Yes, the journal portion within the snapshot boundary |
| `segments/` | Data flushed into immutable files | Yes, segments referenced by the snapshot manifest |
| `checkpoints/` | Baseline state so recovery need not replay from the start | Yes, checkpoint used by the snapshot |
| `tmp/` | Unpublished temp files or in-progress work | Usually skipped; recovery handles orphans per policy |
| `LOCK` | Inter-process lock file | Never copy an active lock; create/acquire a fresh lock when opening the target store |

This layout is illustrative. In a real repository, the backup file list must come from the storage engine or be derived from the manifest and journal protocol. Never scan all files and copy indiscriminately, because directories may contain temp files, unreferenced old files, or uncommitted data.

### 2.1. Choosing a Consistency Boundary

Suppose manifest generation 42 references two segments and checkpoint 42. The journal has records from sequence 9001 onward. A backup snapshot can define:

- Generation: 42.
- Checkpoint sequence: 9000.
- Journal high-watermark: 9037.
- Segment set: segments referenced by manifest generation 42.
- Journal set: records needed from checkpoint 9000 up to and including sequence 9037.

On restore, the repository loads checkpoint 42 and replays the journal up to high-watermark 9037. Never copy manifest generation 42 while omitting journal segments containing transactions ACKed after the checkpoint.

If the protocol lacks sequences/high-watermarks, use an equivalent mechanism defined by the storage engine, such as a snapshot token or transaction boundary. Never guess boundaries from file timestamps.

## 3. Two Ways to Create a Consistent Backup

### 3.1. Offline Backup: Stopping Writers Before Copying

This suits a first lab implementation:

1. Close admission so no new writes enter.
2. Wait for accepted writes to finish or be clearly classified.
3. Drain the writer queue.
4. `force` journals and metadata per the durability contract.
5. Record the current manifest/generation.
6. Close the repository or hold an exclusive lock throughout the copy.
7. Copy the identified file set into a backup staging directory.
8. Compute and record checksums for every file.
9. Write the backup manifest and finally the `COMPLETE` marker.
10. Verify the backup; only then reopen admission if the repository stays running.

Offline backup is simple because the file set does not mutate during copying. The downside is write downtime proportional to data size. If the service must remain writable, use online snapshots with pinning.

### 3.2. Online Backup: Snapshotting and Pinning Files

Online backups cannot simply call `Files.copy()` while writers mutate files. The storage engine needs a snapshot API with explicit semantics:

- Fix the snapshot generation/sequence.
- `force` required files per protocol.
- Return an immutable file list and snapshot metadata.
- Pin required segments/journals so compaction or cleanup cannot delete them during backup.
- Allow backup workers to copy files from the snapshot.
- Release pins once backup finishes or aborts.

A snapshot API might look like:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

interface BackupSnapshot extends AutoCloseable {
    String snapshotId();
    long generation();
    long highWatermark();
    List<SnapshotFile> files();
    @Override
    void close() throws IOException; // release pins
}

record SnapshotFile(Path relativePath, long sizeBytes, String sha256) {}
~~~

This is an illustrative interface. A real API must guarantee files in the snapshot are neither modified nor deleted before backup finishes reading them. If the journal is still appending, the snapshot may rotate the journal and pin closed segments; never copy a mutating journal file without an offset-bounding mechanism.

### 3.3. Comparison

| Criterion | Offline | Online Snapshot |
|---|---|---|
| Complexity | Lower | Higher; requires snapshot/pinning protocol |
| Write downtime | Yes | Can be very brief |
| Consistency | Straightforward once writers stop and force completes | Depends on snapshot boundaries and pinning |
| Compaction/cleanup | Can be paused during copy | Must honor snapshot pins |
| Best suited for | Small backups, maintenance windows, lab exercises | Large repositories, high-availability requirements |

Never label a direct file copy from a live directory an online backup without a snapshot contract.

## 4. Designing the Backup Layout

Each backup should live in its own directory without reusing existing names:

~~~text
backup-root/
└── backup-20261209T020000Z-7f3a.../
    ├── files/
    │   ├── repository.meta
    │   ├── CURRENT
    │   ├── manifest/
    │   ├── journal/
    │   ├── segments/
    │   └── checkpoints/
    ├── backup.manifest
    └── COMPLETE
~~~

`files/` contains payloads. `backup.manifest` describes backup ID, format version, generation, high-watermark, and every file. `COMPLETE` is created last, containing the checksum of `backup.manifest`.

A backup directory is considered valid only when all three parts are present:

- `files/` contains all payloads.
- `backup.manifest` parses and describes all payloads completely.
- `COMPLETE` matches the manifest's checksum.

If the process crashes mid-copy, the directory may exist without a `COMPLETE` marker. Consumers must treat it as an incomplete backup. Never infer backup validity merely because a folder contains many files.

### 4.1. Example Manifest Format

To avoid a JSON parser dependency in core Java examples, we use a simple line-oriented format:

~~~text
FILE-BACKUP    1
backupId       7f3a1b9e-...
sourceStoreId orders-prod-01
generation     42
highWatermark  9037
createdAt      2026-12-09T02:00:00Z
entry          <base64-relative-path>  128  <sha256-hex>
entry          <base64-relative-path>  4096 <sha256-hex>
~~~

In the actual file, columns are tab-separated. Relative paths are Base64 URL-safe encoded so filenames cannot break line structure. When parsing, validate:

- Manifest version is supported.
- Backup ID matches format rules.
- Size is non-negative and within policy bounds.
- SHA-256 has exactly 64 hex characters.
- No duplicate relative paths.
- Paths are relative, containing no `.` or `..` segments to escape `files/`.
- Every entry points to a regular file; reject symlinks.
- No entry points to `COMPLETE` or `backup.manifest` itself.

Never deserialize arbitrary Java objects from backups. The manifest is potentially modifiable input; the parser must bound entry counts, line lengths, and paths before opening files.

### 4.2. Per-File Checksums and Manifest Checksum

Per-payload SHA-256 detects missing, truncated, or altered files. `COMPLETE` stores the checksum of all bytes in `backup.manifest`, letting restore detect if the manifest was modified after backup completion.

Checksums do not prove backup authenticity against an attacker able to alter payloads and recompute checksums. If authenticity is required, sign the manifest with a private key or use an HMAC with a separately managed secret. If backups contain sensitive data, encrypt backups and manage encryption keys outside the backup directory.

## 5. Preparing the Lab Environment

Create three independent paths:

~~~text
work/
├── data-original/
├── backups/
└── data-restored/
~~~

- `data-original/`: source repository.
- `backups/`: backup destination.
- `data-restored/`: new target for restore.

In this lab, use temporary directories created by the test harness or runner. Never test against production data directories. The backup destination should reside in a different failure domain from the source: another volume, another host, or object storage. If source and backup share a disk, disk failure can destroy both.

Pre-checks:

- Backup destination has sufficient space for a full copy and temp files.
- Source repository opens and passes integrity checks.
- Service identity has read access on source and create/write/rename access at the backup destination.
- `data-restored/` does not yet exist or is confirmed to be an empty staging directory dedicated to this restore.
- Permissions allow creating new locks and running recovery on the target.

Never delete or overwrite an old restore directory to start over. Use a new staging name incorporating the backup ID so each attempt can be inspected independently.

## 6. Creating an Offline Snapshot

Illustrative workflow:

~~~text
RUNNING
   |
   v
CLOSE WRITE ADMISSION
   |
   v
DRAIN IN-FLIGHT WRITES
   |
   v
FORCE JOURNAL / METADATA
   |
   v
CAPTURE GENERATION + FILE SET
   |
   v
COPY + HASH FILES
   |
   v
WRITE MANIFEST
   |
   v
WRITE COMPLETE MARKER
   |
   v
VERIFY BACKUP
   |
   v
RESUME OR CLOSE SOURCE
~~~

If the service must continue serving after backup, reopen admission once the snapshot file set is fixed and files are pinned or guaranteed immutable. In simple offline mode, keep the service stopped until copying completes.

### 6.1. Closing Admission and Draining

Pseudocode:

~~~java
repository.stopAdmission();
try {
    repository.awaitInFlightWrites(deadline);
    repository.forceForBackup();
    try (BackupSnapshot snapshot = repository.createOfflineSnapshot()) {
        createBackupFrom(snapshot); // copy and verify before releasing the snapshot
    }
} finally {
    repository.resumeAdmission();
}
~~~

`stopAdmission`, `awaitInFlightWrites`, `forceForBackup`, and `createOfflineSnapshot` are storage-service APIs, not built-in Java methods. They must share the shutdown/write coordination protocol: allow no new requests past quiesce and return no snapshot until writers reach a consistency boundary.

If `force` or snapshot creation fails, do not proceed with copying as if a valid snapshot existed. Classify the error, resume the service per policy, and record the backup failure.

### 6.2. Determining the File Set

The file set must come from the snapshot:

~~~java
import java.nio.file.Path;
import java.util.List;

record BackupPlan(
        String backupId,
        String sourceStoreId,
        long generation,
        long highWatermark,
        List<Path> relativeFiles) {}
~~~

Do not include `tmp/`, `LOCK`, PID files, sockets, rebuildable caches, or operational logs in the backup unless required by the storage contract. Never omit journals merely because a checkpoint exists; you must record both the checkpoint sequence and journal high-watermark.

Before copying, sort relative paths so manifests are deterministic. Reject absolute paths, `..`, symlinks, and non-regular files. Never follow symlinks outside the data root.

## 7. Copying Files and Computing SHA-256

Copy each file into the backup staging directory. Create each target file anew (`CREATE_NEW`), hash it while reading, `force` the target file, and only then add its entry to the manifest.

### 7.1. Manifest Entry Type

~~~java
record BackupEntry(
        String relativePath,
        long sizeBytes,
        String sha256) {}
~~~

Relative paths in the manifest use `/` separators for cross-OS consistency. Accept only filenames generated by the storage engine; never let arbitrary user input become paths.

### 7.2. Copy-and-Hash Function

Example using Java 17:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

final class BackupFiles {
    record CopyResult(long sizeBytes, String sha256) {}

    static CopyResult copyAndHash(Path source, Path target)
            throws IOException {
        if (Files.isSymbolicLink(source)
                || !Files.isRegularFile(source, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Source is not a regular file: " + source);
        }
        if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Target already exists: " + target);
        }

        Files.createDirectories(target.getParent());
        Path temp = target.resolveSibling(
                target.getFileName() + ".part-" + UUID.randomUUID());
        MessageDigest digest = sha256Digest();
        long total = 0;
        byte[] buffer = new byte[64 * 1024];

        try {
            try (InputStream in = Files.newInputStream(
                         source, LinkOption.NOFOLLOW_LINKS);
                 OutputStream out = Files.newOutputStream(
                         temp, StandardOpenOption.CREATE_NEW,
                         StandardOpenOption.WRITE)) {
                int count;
                while ((count = in.read(buffer)) != -1) {
                    digest.update(buffer, 0, count);
                    out.write(buffer, 0, count);
                    total += count;
                }
            }

            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE)) {
                channel.force(true);
            }

            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
            return new CopyResult(
                    total, HexFormat.of().formatHex(digest.digest()));
        } catch (IOException failure) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw failure;
        }
    }

    static MessageDigest sha256Digest() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is unavailable", impossible);
        }
    }
}
~~~

This helper writes a `.part` file in the same directory, forces it, and then moves it to the final name. Because the target must not exist and the backup lacks `COMPLETE`, consumers must not read payloads while backup is running. If the provider does not support `ATOMIC_MOVE`, the backup job can fail or use a verified fallback; never silently mark a backup complete when move/copy is unsafe.

Before calling the helper on backup sources, resolve snapshot relative paths under the source root and verify every component lies inside the root with no symlinks. Both source root and backup staging must be protected from untrusted processes swapping directories mid-copy. `NOFOLLOW_LINKS` on file open blocks symlinks at the final component; it does not replace checking ancestor directories.

If `force` or `move` fails, the caller must treat that file copy as incomplete. In production, cleanup errors are attached as suppressed exceptions so they never mask the primary error. The backup directory is published only once all entries succeed.

### 7.3. Never Copy Mutating Files

The helper above assumes the source is immutable under the snapshot or repository writers are stopped. If the source changes while reading, the digest may represent contents belonging to no consistent generation. Checking size before/after copying can catch some mutations, but never replaces a snapshot protocol.

For online backups, pin files or copy from immutable segments. If the journal appends continuously, snapshots must bound offset/high-watermark and copy only the valid prefix, or rotate the journal so snapshotted files stop mutating.

## 8. Writing Backup Manifest and COMPLETE Marker

Generate the manifest only after all files in the file set have been copied and hashed successfully. Sort entries by relative path so the same snapshot produces a deterministic manifest.

### 8.1. Writing Files via Temp + Force + Move

Sample helper:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class ManifestPublisher {
    static void writeNewForcedFile(Path target, byte[] bytes)
            throws IOException {
        Path parent = target.getParent();
        Files.createDirectories(parent);
        if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Publish target already exists: " + target);
        }
        Path temp = Files.createTempFile(parent, ".publish-", ".tmp");
        try {
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                java.nio.ByteBuffer buffer = java.nio.ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    int count = channel.write(buffer);
                    if (count <= 0) {
                        throw new IOException("Manifest write made no progress");
                    }
                }
                channel.force(true);
            }
            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        } catch (IOException failure) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw failure;
        }
    }
}
~~~

Target must be a fresh, nonexistent name. If the provider does not support atomic moves on the backup filesystem, another publication strategy can be used since the backup directory lacks `COMPLETE`; however, consumers must strictly refuse to read a backup before the completion marker. If backup artifacts must appear atomically to external systems, test rename behavior on that exact provider.

`FileChannel.force(true)` forces file contents and metadata per provider capability; directory entry durability may require forcing directories on platforms that support it. Java NIO provides no portable directory-fsync across all filesystems. Document the durability guarantees of the backup destination.

Before publishing `COMPLETE`, the storage implementation should force payload-containing directories bottom-up toward the backup root using a platform-supported mechanism, or rely on explicit durability guarantees of the backup service/provider. If only individual file bytes are forced without durable directory entries, `COMPLETE` could survive a crash while a payload filename disappears.

### 8.2. Writing the Manifest

Steps:

1. Build header and metadata: format version, backup ID, source store ID, generation, high-watermark, timestamp.
2. Add one entry per copied file.
3. Encode relative paths with URL-safe Base64.
4. Write UTF-8 bytes to `backup.manifest.tmp`.
5. `force` the file.
6. Move to `backup.manifest`.
7. Compute the SHA-256 of the manifest itself.

Never write a manifest piecemeal directly to its final name. If the process crashes while creating the manifest, the backup lacks `COMPLETE` and is invalid.

### 8.3. Writing the Final Marker

The marker can simply contain:

~~~text
BACKUP-COMPLETE 1
manifest-sha256 <64-hex-characters>
~~~

Write the marker using temp + `force` + move after:

- All file entries are copied.
- Every size/hash is recorded.
- The manifest is written and forced.
- Backup verification reads back files and checks checksums.

`COMPLETE` is the commit marker of the backup artifact. Never create the marker first and copy payloads afterward.

## 9. Verifying Backup Before Restore

Never assume a successful copy means a valid backup. Verification must read the manifest, check the marker, open every payload, and recompute digests.

### 9.1. Verification Steps

1. `COMPLETE` exists and parses.
2. `backup.manifest`'s SHA-256 matches the value in `COMPLETE`.
3. Manifest version is supported.
4. No duplicate relative paths.
5. All paths lie beneath `files/`.
6. Every file exists, is not a symlink, and is a regular file.
7. Actual size matches manifest size.
8. Actual SHA-256 matches manifest digest.
9. All mandatory files of the storage format are present.
10. Generation/high-watermark are consistent per repository protocol.
11. No `.part` files or symlinks remain in the completed backup.
12. Inventory under `files/` matches the exact set of entries in the manifest; no extra payloads or omitted entries.

### 9.2. Streaming Verification

Never load large files onto the heap. Stream with `MessageDigest` and a buffer like `copyAndHash`, without creating an output file. After hashing, compare size and digest against the manifest.

If verification detects a mismatch:

- Mark the backup invalid.
- Never restore into a data root actively used by the service.
- Retain logs and backup ID for investigation.
- If multiple backup generations exist, select another verified backup.

Checksums only detect changes relative to the manifest. If both payloads and manifest are altered together by an attacker, use signatures/HMAC to authenticate origin.

## 10. Restoring to a New Data Directory

Never restore directly over a live data root. Create a new staging directory, restore all files, verify them, run storage recovery, and only then switch application configuration.

~~~text
backup-root/backup-.../
          |
          v
VERIFY BACKUP
          |
          v
data-restored.staging-<id>/
          |
          v
COPY + HASH VERIFY
          |
          v
STORAGE FORMAT VALIDATION
          |
          v
RECOVERY + INTEGRITY CHECK
          |
          v
READY FOR CUTOVER
          |
          v
CONFIG POINTS TO NEW ROOT
~~~

### 10.1. Choosing the New Target

The target must:

- Differ from the source data root.
- Reside on a provisioned filesystem/volume.
- Have sufficient space for data and recovery workspace.
- Not be used by any other service.
- Have appropriate permissions for the service identity.
- Be created under a distinct staging name, e.g., `data-restored.staging-<backupId>`.

Do not run `Files.createDirectories(target)` on an arbitrary path and assume it is the right volume. Before restoring, verify mount/volume identity and storage preflight just as in multi-environment qualification.

### 10.2. Decoding and Validating Relative Paths

The backup manifest is external input; path traversal must be blocked. When decoding paths:

- Reject absolute paths.
- Reject empty, `.`, or `..` segments.
- Reject non-standard separators or drive prefixes.
- Normalize the path and verify the result remains under the staging root.
- Never create symlinks from the manifest.
- Create parent directories in staging owned by the restore process.

Never concatenate a string from the manifest directly into `target.resolve()` without validation.

Example helper validating relative paths before resolving:

~~~java
import java.io.IOException;
import java.nio.file.Path;

final class ManifestPaths {
    static Path safeRelativePath(String value) throws IOException {
        if (value.isBlank() || value.startsWith("/")
                || value.startsWith("\\") || value.contains("\\")) {
            throw new IOException("Invalid backup path");
        }
        String[] parts = value.split("/", -1);
        for (String part : parts) {
            if (part.isEmpty() || part.equals(".") || part.equals("..")
                    || part.contains(":")) {
                throw new IOException("Invalid backup path segment");
            }
        }
        final Path relative;
        try {
            relative = Path.of(value.replace("/", java.io.File.separator));
        } catch (java.nio.file.InvalidPathException invalid) {
            throw new IOException("Invalid backup path", invalid);
        }
        if (relative.isAbsolute() || relative.normalize().startsWith("..")) {
            throw new IOException("Backup path escapes target root");
        }
        return relative.normalize();
    }
}
~~~

This is a portable path policy for application-generated manifests. If the storage format enforces specific filename rules, also validate an allowlist for each directory/file role. After resolving, still check that the normalized target starts with the staging root; do not rely solely on string splitting.

### 10.3. Copying and Hashing During Restore

Restore copies payloads into staging with `CREATE_NEW`, computes SHA-256 during copy, forces the destination file, and compares size/hash against the manifest. On mismatch, delete the created staging file if possible and fail the entire restore. Never mark staging ready when partially restored.

Pseudocode:

~~~java
for (BackupEntry entry : manifest.entries()) {
    Path relative = safeRelativePath(entry.relativePath());
    Path source = backupFiles.resolve(relative).normalize();
    Path destination = stagingRoot.resolve(relative).normalize();

    source = requireInsideAndRejectSymlinks(source, backupFiles);
    destination = requireInsideAndRejectSymlinks(destination, stagingRoot);

    Files.createDirectories(destination.getParent());
    destination = requireInsideAndRejectSymlinks(destination, stagingRoot);
    CopyResult copied = copyAndHash(source, destination);
    if (copied.sizeBytes() != entry.sizeBytes()
            || !copied.sha256().equals(entry.sha256())) {
        throw new IOException("Restore verification failed: " + entry.relativePath());
    }
}
~~~

This is orchestration pseudocode. `requireInsideAndRejectSymlinks` is a helper you must implement: resolve the root's real path, normalize the candidate, require the candidate to lie under the root, and inspect every existing component to reject symlinks. This is not a built-in Java API. The staging root must be writable only by the restore process to prevent races between path checking and opening. When restore fails, mark the staging root incomplete or keep it isolated for investigation—never put it into service.

### 10.4. Do Not Restore Operational Locks and Temp Files

Do not copy active lock files, PID files, sockets, unpublished temp files, or rebuildable caches unless mandated by the format/protocol. After restoring:

- Create a fresh lock file per repository mechanics.
- Acquire an exclusive lock before recovery.
- Ensure no other writer is using the staging root.
- Run recovery before permitting writes.

Deleting an old lock file is not how OS locks are released. Locks are bound to channels/processes; restoring creates a new data root and therefore requires fresh lock state.

## 11. Recovery and Validation on the New Data Root

Once payloads are copied and checksums match, the storage engine must still open the repository in recovery/validation mode.

Checks:

- `repository.meta` has a supported format version.
- `CURRENT` points to an existing manifest.
- Manifest checksum and generation are valid.
- All referenced segments/checkpoints exist.
- Journal scan identifies the tail and high-watermark properly.
- Recovery replays post-checkpoint transactions accurately.
- Final sequence after recovery is no lower than the backup snapshot's last committed sequence.
- No uncommitted transactions were applied.
- No `CURRENT` or manifest file points outside the staging root.
- Integrity scan over records/segments succeeds.

If restore requires a format migration, run the migration on the staging root while keeping the original backup immutable. Never modify backup artifacts during restore.

When restoring to continue the same logical store, generally preserve store ID and generation metadata from the backup so transaction identities and manifest references remain consistent. If creating an independent clone to run concurrently, change the store ID solely through a storage-engine-supported migration/clone procedure; never edit bytes inside `repository.meta` by hand. Never allow the source and a restored clone to accept writes concurrently as two writers of the same store unless the protocol supports replication/fencing.

### 11.1. Comparing Data Before and After Restore

To prove a restore is accurate, save a validation summary when creating the snapshot:

- Store ID and generation.
- Last committed sequence/high-watermark.
- Segment count and total bytes.
- Record or logical item count if the storage engine can count them.
- Checksums of the manifest and file entries.
- Health/invariant check results.

After recovery, compare values that must remain invariant. If recovery replays the journal, record counts reflect state through the high-watermark; criteria must follow the protocol rather than merely comparing raw file counts.

Never use file count alone as proof of a valid restore. A missing file and an extra file can cancel out to the same total count.

## 12. Cutover to the New Data Directory

Cut over only after both restore verification and repository recovery PASS.

Suggested procedure:

1. Keep the service stopped or in maintenance mode.
2. Confirm both the old data root and original backup remain intact.
3. Run storage preflight on the staging root under the exact service identity.
4. Acquire an exclusive lock on the staging root and run final validation.
5. Update `storageRoot` configuration to the new path.
6. Start the service and check readiness/health.
7. Run a controlled read/write smoke test transaction.
8. Verify the new transaction is durable and readable back.
9. Apply retention cleanup to the old data root only after a stabilization period.

If the application uses a symlink/current pointer for cutover, test atomic switching and semantics on the target OS/filesystem. The simpler portable approach is changing the configured path and restarting the service within a maintenance window.

### 12.1. Preserving a Rollback Path

Do not delete the source root right after the new service starts. Keep the source immutable or prevent the old service from opening a writer. If smoke testing fails:

- Stop the new service.
- Release the lock on the new target.
- Revert configuration to the old root.
- Restart and verify health.
- Retain backup/restore logs for investigation.

Never let two service instances write concurrently to two roots and arbitrarily pick one afterward; once post-cutover writes occur, the two roots diverge. Rolling back after accepting new writes on the new root requires a dedicated reconciliation procedure or an approved policy decision accepting loss of those new writes.

## 13. Step-by-Step Hands-On Exercise

### Step 1: Create Source Data

Initialize the repository in `data-original/`, write a recognizable set of records, and `force` via the storage engine API. Record the generation, final sequence, and expected record count.

Example data:

| Key | Value |
|---|---|
| `customer-001` | `active` |
| `customer-002` | `pending` |
| `invoice-1001` | `paid` |

After writing, run the repository integrity check and confirm zero pending writes remain.

### Step 2: Quiesce the Repository

Close admission, drain the writer queue, `force` journals/metadata, and acquire an offline snapshot. Record the file set, generation, and high-watermark. Keep the snapshot valid until copying completes.

### Step 3: Create the Backup Staging Directory

Generate a unique backup ID and create `backups/backup-<id>.staging/` non-destructively. Create `files/`. If the directory already exists, halt and generate a new name; never delete old backups.

### Step 4: Copy Each File

For each file in the snapshot:

1. Validate the relative path.
2. Confirm the source is a regular file and not a symlink.
3. Create parent directories in backup staging.
4. Copy using `CREATE_NEW`.
5. Compute SHA-256 and size.
6. `force` the destination file.
7. Append a `BackupEntry` to the list.

If any file fails, the backup staging remains incomplete. Do not write the `COMPLETE` marker.

### Step 5: Write Manifest and COMPLETE

Sort entries, render a deterministic manifest, and write the manifest using temp + `force` + move. Compute the manifest hash. Re-verify payloads from backup staging. Finally, write the `COMPLETE` marker.

You may rename the entire backup staging directory to the final backup name once the marker is written and verification passes. If directory rename is non-atomic or unsupported, the marker remains the condition consumers must check.

### Step 6: Independently Verify the Backup

Run the verifier reading back the marker, manifest, and all payloads. Never use an in-memory checksum list kept by the backup writer as verification output; read back from disk.

If verification fails, do not restore from this backup. Retain logs and mark it invalid.

### Step 7: Restore to a New Root

Create a new `data-restored.staging-<id>/`. Validate each path in the manifest, copy each file with `CREATE_NEW`, recompute SHA-256, and `force`. If any file mismatches, abort the restore.

Do not copy `LOCK`, `tmp/`, or operational files absent from the backup manifest.

### Step 8: Run Recovery and Integrity Check

Open the repository in recovery mode on the staging root. Run format, manifest, journal, segment, and high-watermark validation. Compare against the snapshot's validation summary.

### Step 9: Smoke Test on the New Root

In a test environment, write a new transaction, `force`, close/reopen the repository, and confirm the transaction remains readable. Ensure tests never write to the backup source or the old root.

### Step 10: Cutover

Stop the service, point configuration to the new directory, start, and verify readiness. Keep the old root and backup until the retention stabilization window elapses.

## 14. Illustrative Orchestration Commands

Command names depend on the application; the lines below illustrate the workflow rather than a built-in CLI:

~~~text
app storage check --root data-original
app storage quiesce --root data-original
app backup create --source data-original --destination backups --mode offline
app backup verify --backup backups/backup-<id>
app backup restore --backup backups/backup-<id> --target data-restored.staging-<id>
app storage recover --root data-restored.staging-<id>
app storage check --root data-restored.staging-<id>
app service start --storage-root data-restored.staging-<id>
~~~

In real applications, quiesce and backup creation should be coordinated by a service/storage API to prevent gaps between drain and snapshot. A shell script invoking separate commands without holding a lock/snapshot token can produce an inconsistent backup.

## 15. Error Handling and Backup Recovery

| Error | Handling |
|---|---|
| Source file disappears mid-copy | Abort backup; check snapshot pinning or source consistency |
| Disk full during copy | Do not write `COMPLETE`; free/expand space and create a new backup |
| Process crashes before manifest | Backup staging incomplete; do not restore |
| Process crashes after manifest, before `COMPLETE` | Re-verify and finalize only under a validated resume procedure; treat as incomplete by default |
| `COMPLETE` missing or bad hash | Backup invalid |
| Payload hash mismatch | Do not restore; pick another backup or create a new backup |
| Manifest contains path traversal | Reject entire backup; never open paths outside staging |
| Restore target already exists | Halt; create a new staging target |
| Restore missing a segment | Do not start service; restore anew into clean staging |
| Recovery detects journal corruption | Halt cutover; investigate format, backup boundary, and integrity |
| Cannot acquire target lock | Another process uses target or lock protocol failed; do not start writer |
| Smoke test fails | Stop new service and roll back configuration if no new writes require reconciliation |

Never attempt to patch a backup by skipping missing files or ignoring checksum mismatches. An incomplete backup cannot be made valid by suppressing verification errors.

## 16. Fault Injection Testing for Backup/Restore

Place failpoints at boundaries:

| Failpoint | Condition | Expectation |
|---|---|---|
| After quiesce, before `force` | Writers stopped admission | No snapshot while writes are pending |
| After `force`, before file list | Data forced | Can build a new snapshot or abort cleanly |
| After copying N files | Backup has partial payloads | No `COMPLETE` marker |
| Mid-file copy | Destination file truncated | Entry incomplete; backup incomplete |
| After manifest, before `COMPLETE` | Manifest exists | Consumers still reject backup |
| After `COMPLETE` | Backup published | Verification passes or detects corruption cleanly |
| After verify, before restore | Backup valid | Restore can restart independently |
| Mid-restore | Staging has partial files | No cutover; staging incomplete |
| After copy, before recovery | Payloads complete | Not yet marked ready |
| After recovery, before cutover | Target validated | Can cut over or discard staging; backup remains intact |
| After cutover, before smoke test | New service unconfirmed | Roll back per policy without deleting source |

Mandatory assertions:

- Backups lacking `COMPLETE` must never be restored.
- A backup with any altered payload must fail verification.
- Restore must never overwrite existing files.
- Restore paths must never escape the target root.
- Any symlink inside a backup is rejected.
- Restored repository has the exact expected generation/high-watermark.
- Transactions ACKed within the snapshot survive after restore.
- Uncommitted transactions do not appear.
- A new lock is acquired before writers run.
- Original backup remains unmodified throughout restore.

## 17. Backup Security and Operations

Backups usually hold the entire repository's data, so they require protection equal to or stricter than the data root:

- Restrict read/write permissions on the backup directory.
- Encrypt at rest and in transit if data requires it.
- Manage keys separately from backup payloads.
- Isolate backups from the source's failure domain.
- Retain multiple generations with an explicit retention policy.
- Maintain immutable/offline copies when guarding against ransomware or accidental deletion.
- Log audit events recording backup ID, source store ID, generation, and verification results.
- Never write sensitive data into logs or filenames.
- Periodically test-restore into an isolated environment.

A passing backup job does not substitute for a restore drill. Only once you restore, open the repository, and pass integrity checks do you have proof the backup is usable.

## 18. Lab Completion Checklist

- [ ] Defined consistency boundary and high-watermark.
- [ ] Stopped admission and drained writers before offline backup.
- [ ] Forced journals/metadata per durability contract.
- [ ] Derived file set from snapshot/manifest rather than copying files indiscriminately.
- [ ] Excluded active locks, PIDs, sockets, and unpublished temp files.
- [ ] Used a fresh backup directory without overwriting older backups.
- [ ] Recorded size and SHA-256 for every file in the manifest.
- [ ] Wrote manifest via temp + `force` + publish.
- [ ] Created `COMPLETE` marker last.
- [ ] Verified backup by reading back from disk.
- [ ] Restored into a fresh, preflighted target directory.
- [ ] Validated manifest paths against traversal and symlinks.
- [ ] Restored with `CREATE_NEW`, re-hashed, and forced files.
- [ ] Kept backup source unmodified during restore.
- [ ] Passed storage recovery and integrity checks on the target.
- [ ] Reconciled generation/high-watermark and logical data.
- [ ] Acquired a new lock before starting writers.
- [ ] Passed smoke tests on the new target.
- [ ] Established a cutover rollback path keeping the old root intact.
- [ ] Tested crashes mid-backup, mid-restore, and before `COMPLETE`.
- [ ] Established restore drill schedule and retention policy.

## Conclusion

Proper backup means capturing a consistent repository state, copying every required file, writing a checksummed manifest, and publishing the backup only via a `COMPLETE` marker. Restore must validate the marker and manifest, verify every payload, copy into a fresh staging directory, execute recovery and integrity checks, and only then point the application to the new root.

In file persistence, consistency comes from the write protocol and snapshot boundary, not from quickly copying all files in a folder. Offline backups achieve this by quiescing, draining, and forcing before copying. Online backups require a snapshot API with pinning so files neither vanish nor mutate mid-backup. Always keep both source and backup immutable during restore, verify data on the new root, and preserve a rollback path until cutover is confirmed.
