# Creating Consistent Backups While the Application Is Running

Backing up an active data store is harder than copying individual files. During a backup, a writer may append records, update indexes, replace the manifest, rotate segments, or publish a new snapshot. If a tool copies files at different moments, the backup may mix data from one generation with an index or manifest from another. Each individual file may be readable, yet the backup as a whole does not represent a valid state of the store.

A consistent backup requires a defined logical capture point. At that point, the application identifies the generation, sequence, or log position to preserve; protects the involved files from modification or reclamation during copying; copies all required components; verifies their contents; and only then declares the backup complete. Writers can continue serving requests for most of the backup duration if the architecture supports immutable snapshots or filesystem snapshots.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, backup must coordinate with `Path`, `Files`, record formats, append-only logs, indexes, manifests, atomic publication, durability, inter-process locks, and crash recovery. This lesson explains how to create consistent online backups, avoid races with writers, and prove that a backup is recoverable.

## 1. What does a consistent backup mean?

A consistent backup must contain components corresponding to the same logical state of the store. For example:

- The manifest points to a specific data generation.
- The snapshot contains state applied up to a defined sequence.
- The index points to the exact segments and offsets present in the snapshot/log.
- The WAL or append-only log contains transactions that must be replayed after the checkpoint.
- Metadata records the corresponding schema version, format version, and checksums.

Every file does not have to be copied within the same nanosecond. What matters is that the selected set of files corresponds to a state recoverable under the protocol.

## 2. Distinguishing levels of consistency

| Level | Meaning | Example |
|---|---|---|
| File-copy consistency | Each file is copied intact as of its own individual point in time | Copying changing files one by one without coordination |
| Crash consistency | Backup equals filesystem state after a plausible crash | Point-in-time filesystem snapshot |
| Application consistency | The application has flushed and finalized transaction boundaries before capture | Pinned checkpoint and manifest |
| Transaction consistency | All backed-up transactions sit at valid commit boundaries | Snapshot at sequence N plus WAL after N |

Copying files independently may achieve only the first level. A filesystem snapshot can provide a crash-consistent view according to storage semantics, but may not be application-consistent if the application has not flushed buffers or written commit metadata. Achieving transaction consistency requires coordination with the application's journal or snapshot protocol.

## 3. Why copying files individually while a writer runs can fail

Suppose a store has three files:

~~~text
manifest.json -> generation 12
data-12.seg
index-12.idx
~~~

The writer is creating generation 13:

~~~text
1. Write data-13.seg
2. Write index-13.idx
3. Force both files
4. Replace manifest to point at generation 13
5. Retire generation 12 later
~~~

If the backup copies the manifest after step 4 while copying data/index before they are finalized, the backup can point to incomplete files. If the backup copies the manifest before step 4 but afterward grabs generation 13 files, the backup again lacks a matching set of components.

The issue is not copy speed, but the absence of a consistency point and pinning of the required generation.

## 4. Online backup strategies

| Strategy | How it works | Key conditions |
|---|---|---|
| Brief quiesce | Pause writer, flush, finalize metadata, copy or pin snapshot, then resume writer | A brief pause is acceptable |
| Immutable generations | Writer creates new segments/snapshots; backup pins committed generation and copies immutable files | Store has manifest/generations and retention |
| Filesystem snapshot | Storage creates a copy-on-write volume snapshot | Filesystem/storage supports snapshots and app flushes per protocol |
| WAL plus checkpoint | Capture snapshot at sequence N, keep log after N for replay | Log has sequences, commit markers, and retention |
| Online backup API | Application exposes a consistent backup view and holds resources throughout copy | Explicit pin/lease API and lifecycle |

Strategies can be combined. For example, briefly quiesce the writer to finalize a checkpoint and manifest, then resume writes while the backup copies the pinned immutable generations.

## 5. Choosing a consistency point

A consistency point should have a stable identifier, for instance:

~~~text
backupId: backup-2026-12-09-001
storeId: orders-store
generation: 42
checkpointSequence: 918240
walStartSequence: 918241
schemaVersion: 7
manifestVersion: 3
~~~

These values must come from committed metadata, not be guessed by reading `mtime` or file sizes. The backup manifest must describe the exact artifacts in the snapshot and the WAL range required for restore.

If a store has multiple partitions, the consistency point may be a vector of sequences rather than a single number. In that case, a snapshot barrier is needed so partitions reflect a compatible transactional state.

## 6. Coordinating with the writer to establish a backup point

A workflow can use a backup barrier:

1. Register the backup request and issue a backup ID.
2. Prevent the writer from retiring or deleting old generations while capturing the snapshot.
3. Wait for in-flight write transactions to reach a commit boundary.
4. Force the journal/WAL per the durability policy.
5. Finalize the checkpoint sequence and manifest version.
6. Pin the required generation, segments, index, and log range.
7. Persist backup-start metadata durably if required by the protocol.
8. Release the barrier so the writer can continue writing.
9. Copy the pinned artifacts into backup staging.
10. Verify checksums, sizes, sequences, and dependencies.
11. Publish the backup manifest/complete marker.
12. Release the pin once the backup is published or aborted.

The barrier only needs to be held until an immutable snapshot view or safe pin is established. Keeping the writer paused during large file copies increases application latency proportionally to backup duration.

## 7. Pinning a generation so the writer can keep running

Immutable generations enable online backups:

~~~text
Current manifest
      |
      v
Generation 42 (committed, immutable) <--- backup pins this
      |
      +---- writer publishes generation 43
      |
      +---- readers may still use generation 42
~~~

When the backup pins generation 42, cleanup must not delete segments or indexes belonging to that generation. The writer can publish generation 43 and continue writing while the backup copies generation 42. After the backup completes or aborts, the pin is released.

A pin can be a durable reference count, a lease with a fencing token, or a backup registry. If a pin exists only in RAM, a crash can lose track of which files a backup is using. Recovery must know which backup jobs remain valid or inspect staging artifacts before reclaiming files.

## 8. WAL and checkpoint

For stores using a write-ahead log, backups typically combine a snapshot with a log range:

~~~text
Snapshot at sequence N
        |
        v
WAL records N+1 ... M
        |
        v
Restore snapshot N, replay committed WAL through M
~~~

The snapshot must accurately represent state applied up to `N`. The backup must retain all required log records after `N` up to high-water mark `M`. Merely copying an active WAL file without establishing boundaries can miss records or capture partial in-flight records.

WAL records need framing, sequences, transaction IDs, and commit markers. On restore, replay only transactions with valid commit evidence. Do not replay an uncommitted tail simply because its bytes appear in the backup.

## 9. Determining the high-water mark

The high-water mark `M` is the last sequence included in the backup per policy. A protocol:

1. Force the WAL so all commits up to the capture point are durable.
2. Read the committed sequence from the journal or transaction coordinator.
3. Choose `M` not exceeding the contiguous committed sequence.
4. Record `M` in backup metadata.
5. Pin WAL segments containing required records after the checkpoint.
6. Copy the necessary segments up to `M`.
7. Check sequence continuity and commit markers during verification.

If the log has sequence gaps or multi-record transactions, the high-water mark must fall on a valid transaction boundary. Do not slice mid-transaction just because a byte limit was reached.

## 10. Full backup, incremental backup, and point-in-time recovery

| Type | Contents | Restore |
|---|---|---|
| Full backup | Complete store snapshot at a consistency point | Restore the snapshot directly, then replay logs if included |
| Incremental backup | Segments/blocks changed since the baseline backup | Requires the full base and ordered incremental chain |
| WAL archive | Closed and verified log segments | Replay from checkpoint to recovery target |
| Point-in-time recovery | Snapshot plus logs up to a chosen time/sequence | Replay up to the desired transaction boundary |

An incremental backup must explicitly record the base backup ID and dependency chain. If an incremental segment is missing, the restore chain is incomplete. Do not delete a base full backup while incrementals still depend on it.

## 11. Filesystem snapshots do not guarantee application consistency on their own

Filesystem or volume snapshots can capture multiple files at a point in time according to storage capabilities. However, the application might currently be:

- Holding unforced bytes in buffers.
- Writing payload without having written the commit marker.
- Updating data files before updating the manifest.
- Updating index and snapshot across multiple steps.

Before taking a filesystem snapshot, request the application to flush or freeze per protocol, finalize the commit sequence, and then take the snapshot. If coordination is not possible, the backup must be treated as crash-consistent and restore must run full recovery.

Do not assume a snapshot of one volume implies a consistent snapshot across multiple volumes or filesystems. If a store spans multiple volumes, a barrier or storage-supported snapshot group is required.

## 12. Java APIs do not natively provide whole-filesystem snapshots

Java NIO provides `Files.copy`, `FileChannel`, and path operations, but has no standard cross-platform API to create consistent filesystem snapshots. Storage snapshots typically require OS, volume manager, cloud provider, or filesystem-specific APIs.

If using a specific provider:

- Document its capabilities and version.
- Determine whether snapshots are crash-consistent or application-consistent.
- Determine whether snapshots are atomic across all volumes.
- Check lifecycle, quotas, and retention.
- Verify how snapshots are released when a backup fails.

When filesystem snapshots are unavailable, the application can construct a backup view using immutable generations and manifest pins.

## 13. Copying immutable files with Java NIO

The following example assumes `BackupView` has pinned an immutable generation and supplies a safe list of relative paths. It copies each file to a staging directory, forces the destination file, and computes SHA-256 to verify:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record FileDigest(Path relativePath, long size, String sha256) {}

static FileDigest copyAndVerify(
        Path source,
        Path stagingRoot,
        Path relativePath,
        long expectedSize,
        String expectedSha256) throws IOException {

    if (expectedSize < 0
            || expectedSha256 == null
            || !expectedSha256.matches("[0-9a-fA-F]{64}")) {
        throw new IOException("Invalid source size/SHA-256 metadata");
    }

    Path root = stagingRoot.toAbsolutePath().normalize();
    Path safeRelative = relativePath.normalize();
    if (relativePath.isAbsolute()
            || safeRelative.toString().isEmpty()
            || safeRelative.startsWith("..")) {
        throw new IOException("Invalid relative backup path");
    }

    Path target = root.resolve(safeRelative).normalize();
    if (target.equals(root) || !target.startsWith(root)) {
        throw new IOException("Backup path escapes staging root");
    }
    Files.createDirectories(target.getParent());

    long total = 0;
    boolean created = false;
    try {
        OutputStream out = Files.newOutputStream(
                target,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);
        created = true;
        try (out;
             InputStream in = Files.newInputStream(
                     source, LinkOption.NOFOLLOW_LINKS)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = in.read(buffer)) != -1) {
                out.write(buffer, 0, count);
                total = Math.addExact(total, count);
            }
        }

        try (FileChannel channel = FileChannel.open(
                target, StandardOpenOption.WRITE)) {
            channel.force(true);
        }

        if (total != expectedSize || Files.size(target) != expectedSize) {
            throw new IOException("Backup file size mismatches manifest");
        }
        String actualSha256 = sha256(target);
        if (!actualSha256.equalsIgnoreCase(expectedSha256)) {
            throw new IOException("Backup file SHA-256 mismatches manifest");
        }

        return new FileDigest(
                safeRelative,
                total,
                actualSha256);
    } catch (IOException | RuntimeException | Error failure) {
        if (created) {
            try {
                Files.deleteIfExists(target);
            } catch (IOException | RuntimeException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;
    }
}

static String sha256(Path file) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException exception) {
        throw new IllegalStateException("JDK missing SHA-256", exception);
    }

    try (InputStream in = Files.newInputStream(
            file, LinkOption.NOFOLLOW_LINKS)) {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = in.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
~~~

This example requires Java 17 or later because it uses `record` and `HexFormat`. The caller passes `expectedSize` and `expectedSha256` from a verified source manifest. The function copies the file from the pinned generation, forces the destination file, re-reads the destination file to verify size and SHA-256, and only then returns the result. The staging root must be controlled by the backup process, preventing untrusted principals from creating symlinks in subdirectories. The function only creates new targets and never overwrites existing files; if copying, forcing, or verification fails, it deletes the target created by this invocation and attaches any cleanup failure as a suppressed exception.

## 14. Why copying a mutating file does not create a snapshot

Suppose `Files.copy` starts when a file has content `A`, and the writer changes the file to `B` during the copy. The result can depend on the timing of reading each region; the copy API does not guarantee an atomic snapshot of a changing file.

Safe alternatives:

- Pin the file as immutable so the source does not change during copying.
- Hold an appropriate read/write lock throughout copying.
- Use a filesystem snapshot.
- Use an application-provided snapshot API.

Do not rely on copying being faster than the writer to conclude the result is consistent.

## 15. Creating backup staging and publishing upon completion

A backup should not be marked complete as soon as copying begins. Create a dedicated staging directory:

~~~text
backups/
  .backup-001.staging/
      data/
      index/
      wal/
      backup-manifest.json
      checksums.txt
  backup-001/
      COMPLETE
~~~

Procedure:

1. Create a staging directory with appropriate access permissions.
2. Copy all required artifacts.
3. Force file data and metadata.
4. Write the backup manifest and checksum list.
5. Force the manifest.
6. Verify every file, size, digest, and dependency.
7. Write the `COMPLETE` marker or publish the directory via a provider-supported atomic move.
8. Only then report backup success.

If a crash happens before `COMPLETE`, the backup is unpublished and must be inspected by recovery. If publishing the directory via atomic move, staging and destination must reside on the same filesystem and the provider must support atomic move. Directory durability after rename must be evaluated per platform.

## 16. Backup manifest

The manifest must provide enough information for independent restore:

~~~json
{
  "backupFormatVersion": 1,
  "backupId": "backup-2026-12-09-001",
  "storeId": "orders-store",
  "createdAt": "2026-12-09T04:00:00Z",
  "consistency": {
    "generation": 42,
    "checkpointSequence": 918240,
    "walHighWaterMark": 920100
  },
  "schemaVersion": 7,
  "files": [
    {
      "path": "data/snapshot-42.dat",
      "size": 8192,
      "sha256": "..."
    },
    {
      "path": "index/index-42.idx",
      "size": 2048,
      "sha256": "..."
    }
  ],
  "complete": true
}
~~~

This is a structural example. An actual manifest must record format version, backup type, base backup ID if incremental, encryption metadata, WAL segment ranges, tool/application compatibility, and checksum algorithm. The `complete` field must be published only after all verification succeeds.

## 17. Force and backup durability

A copy returning without error does not prove the backup is durable across power loss. For backup files:

- Write all bytes.
- Force file data.
- Write and force the manifest/checksums.
- Publish the backup per the protocol.
- Consider durability of directory entries.
- For remote/object storage, use the provider's commit/versioning semantics.

`FileChannel.force(true)` applies to that file channel; it does not automatically force every file in a directory and does not guarantee directory metadata on every platform. Sync each artifact per policy and use appropriate storage APIs for directory/object publication.

## 18. Verifying checksums and integrity

Checksums should be computed per file or segment and stored in the manifest. When verifying:

1. Compare file sizes.
2. Recompute the digest from read bytes.
3. Compare the digest against protected backup metadata.
4. Check format headers and schema versions.
5. Check WAL sequence continuity.
6. Ensure the manifest does not reference missing files.

SHA-256 detects content modification; it does not authenticate backup origin if an attacker can modify both files and the manifest. If authenticity is required, sign the manifest or use a MAC with a protected key.

## 19. Backup encryption and access control

Backups often concentrate sensitive data into a single large artifact. Protect backups:

- Encrypt before writing to untrusted storage or per policy.
- Protect keys separately from backup data.
- Restrict read/write/delete permissions on backups.
- Use immutability or object locks if deletion/tampering protection is needed.
- Never place secrets in filenames or logs.
- Manage key rotation and version metadata.
- Protect staging directories and temporary backups just like source data.

If encryption is used, the manifest must specify the algorithm, key ID, nonce/IV metadata, and version needed for restore. Never store plaintext keys inside the same backup.

## 20. Backups on a separate filesystem or host

A backup on the same disk as the source does not protect against disk or volume failure. At minimum, keep a copy in a different failure domain according to RPO/RTO requirements.

When copying over a network:

- Use authenticated and encrypted transport.
- Retry per chunk or object with checksums.
- Do not mark complete before remote storage confirms commit.
- Use upload IDs/versions to avoid confusing incomplete artifacts.
- Verify remote objects using provider-supported checksums or by reading back.
- Keep the source snapshot pinned until the remote copy is verified.

Do not assume closing an upload stream means the remote object is durable. Use commit/multipart completion APIs and the provider's durability contract.

## 21. Retaining logs and generations during backup

Backup jobs can run for a long time. Meanwhile, compaction or retention might try to delete old segments. Pin dependencies:

- Snapshot generation.
- Corresponding index generation.
- WAL from checkpoint to high-water mark.
- Schema/format metadata and encryption metadata.
- Base backup if this is an incremental chain.

Release pins only after the backup is verified and published or safely aborted. If a process crashes, pins must be recoverable; for example, a durable backup registry with leases/epochs where cleanup checks job state.

## 22. Interrupted backups and resume

A backup job should have a state machine:

~~~text
REQUESTED
   |
   v
SNAPSHOT_PINNED
   |
   v
COPYING
   |
   v
VERIFYING
   |
   +---- failure ----> FAILED / QUARANTINED
   |
   v
PUBLISHED
   |
   v
PIN_RELEASED
~~~

Job metadata records backup ID, source generation, checkpoint, file list, completed chunks, and checksums. When resuming, re-verify already-copied chunks; do not blindly trust an in-memory completed flag.

If the snapshot pin has expired or the source generation was reclaimed, do not continue copying from a different source and splice it into the same backup. Create a new consistency point and a new backup ID.

## 23. Restore is the ultimate test of a backup

A backup is only useful if it can be restored. A verification procedure:

1. Select the backup ID and verify the manifest.
2. Verify all files and checksums are present.
3. Decrypt if the backup is encrypted.
4. Restore into an isolated directory without overwriting production.
5. Read the snapshot according to format/schema version.
6. Replay WAL from checkpoint to high-water mark.
7. Run an integrity scan over records, index, and manifest.
8. Verify record counts, sequences, and business invariants.
9. Run read/write smoke tests on the restored copy.
10. Measure restore duration and record the results.

Checking that backup files exist or that checksums match is insufficient. Restore tests uncover missing dependencies, incompatible schemas, missing keys, log gaps, and procedural errors.

## 24. RPO and RTO

Two operational objectives must be defined:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, usually expressed in time or sequence.
- **RTO (Recovery Time Objective):** target duration to restore the service.

Daily full backups may fail to meet a few-minutes RPO without frequent WAL archiving. Incremental/WAL archiving can reduce RPO while increasing restore complexity. Large snapshots can shorten replay time at the expense of storage and creation time.

Measure actual RPO from the latest verified backup, not from a newly started backup job. Measure RTO via restore drills using data and infrastructure close to production.

## 25. Retention and deleting old backups

Retention must preserve dependency chains:

- An incremental backup must not be kept if its base backup has been deleted.
- WAL archives must not be deleted while backups still need to replay through that range.
- Encryption keys must not be retired before all backups needing those keys expire.
- Source snapshot pins must not be released before the backup copy is verified.
- Backups currently being restored or audited must not be cleaned up.

Before deleting a backup, identify which backup is a base, which backups depend on it, which WAL ranges are needed, and which legal policies apply. Backup cleanup also requires journaling/auditing and idempotency.

## 26. Observing online backups

Monitor:

- Backup duration and throughput.
- Pinned snapshots/generations.
- Writer pause duration.
- File counts and total bytes copied.
- Checksum/verification failures.
- WAL high-water mark and archive lag.
- Queue/storage pressure caused by backups.
- Counts of incomplete/failed backups.
- Staging capacity and retention usage.
- Restore drill outcomes and actual RPO/RTO.

Backups can compete for I/O with the primary workload. Copy throttling, concurrency limits, or storage snapshots can reduce impact. Do not allow a hung backup job to hold a pin indefinitely; leases must have safe recovery and fencing.

## 27. Common errors

| Error | Consequence | Mitigation |
|---|---|---|
| Copying files one by one without coordination | Data/index/manifest belong to different points in time | Consistency point and generation pin |
| Taking filesystem snapshot without application flush | Snapshot may contain partial transactions | Application flush/freeze or recovery-aware restore |
| Copying files actively modified by writer | Copied contents do not represent a snapshot | Immutable source, lock, or filesystem snapshot |
| Not pinning WAL/segments | Retention deletes data needed for restore | Backup registry and dependency pins |
| Copying only snapshot, omitting post-checkpoint logs | Loses committed transactions after snapshot | Archive WAL through high-water mark |
| Publishing backup before verification | Consumers use incomplete/corrupt backups | Staging, digest verification, complete marker |
| Forcing one file and assuming directory durability | Manifest/directory entry may not be durable | Force each file and publish per provider |
| Unprotected checksums | Attacker modifies both data and checksums | MAC or signed manifest |
| Never testing restore | Backup may be unusable | Periodic restore drills |
| Deleting base backup or WAL too early | Incremental/PITR chain breaks | Dependency-aware retention |

## 28. Testing consistent backups while the application is running

Tests should cover:

1. Writer continuously appends while backup pins a generation.
2. Manifest switches generation during copy; backup still references pinned generation.
3. Index and data always share the same generation/checkpoint.
4. WAL high-water mark aligns on a transaction boundary.
5. Compaction attempting to delete a backup-pinned segment must defer.
6. Crash after snapshot pin before copy.
7. Crash mid-copy and resuming the job by backup ID.
8. Crash after verification before publish; backup must not be considered complete.
9. Wrong checksum or missing file fails the backup.
10. Missing WAL segment fails verification.
11. Filesystem snapshot created while the application flushes/freezes per protocol.
12. Filesystem snapshot lacking multi-volume group support is detected.
13. Remote upload interrupted before commit; never marked complete.
14. Restoring full backup plus WAL up to high-water mark.
15. Incremental chain missing base is rejected.
16. Missing or wrong encryption key is detected prior to restore.
17. Restoring into an isolated environment does not modify source backup.
18. RPO/RTO measured in a restore drill.
19. Backup cleanup does not delete artifacts currently being restored.
20. Hung backup job is handled by recovery without reclaiming in-use sources.

Tests should run under active writer load with fault injection at pin, copy, verify, publish, and release points.

## 29. Implementation checklist

- [ ] Define consistency level and backup consistency point.
- [ ] Finalize generation/checkpoint/high-water mark from committed metadata.
- [ ] Coordinate with writers via barriers, locks, or immutable snapshots.
- [ ] Pin required data, index, manifest, and WAL.
- [ ] Never copy changing files without a snapshot/lock.
- [ ] Backup manifest fully describes files, versions, sequences, and dependencies.
- [ ] Copy into staging; never publish prematurely.
- [ ] Force file data and manifest per durability policy.
- [ ] Verify sizes, checksums, sequences, and schemas.
- [ ] Publish complete marker or atomic directory move.
- [ ] Release pins after publish/abort is verified.
- [ ] Encrypt backups and restrict access permissions.
- [ ] Retention preserves full/incremental/WAL dependency chains.
- [ ] Conduct restore drills and measure RPO/RTO.
- [ ] Provide recovery for crashed or hung backup jobs.

## 30. Self-check

1. Why can copying individual files while a writer runs produce an inconsistent backup?
2. How does crash-consistent differ from application-consistent?
3. Which generations and sequences must a consistency point record?
4. How does pinning a generation allow the writer to keep running during a backup?
5. Which WAL segments must be retained to restore a snapshot at sequence `N`?
6. Why must the high-water mark fall on a transaction boundary?
7. Does `Files.copy` create an atomic snapshot of a changing file?
8. Why does a backup need staging and a complete marker?
9. How does a checksum differ from a MAC or manifest signature?
10. Which failures does a restore drill catch that checksums miss?

Consistent online backups require a consistency point defined by generation, checkpoint, and log sequence; all related data/index/manifest/WAL artifacts must be pinned or snapshotted under the same protocol. Copy into staging, verify checksums and dependencies, and only then publish the completed backup. Writers can keep operating when immutable source generations are retained long enough. Ultimately, only a restore drill proves a backup is truly usable and meets RPO/RTO.
