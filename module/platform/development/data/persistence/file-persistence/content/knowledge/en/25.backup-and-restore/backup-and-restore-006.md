# Storing Backups Separately from Live Working Data

A backup is only useful if it remains accessible after the primary data store suffers an incident. If an application stores data in `D:\data\store` and places its backups in `D:\data\store\backup`, both can still be lost simultaneously when the disk fails, the server is lost, or ransomware encrypts the entire volume. Separating backups from live working data means placing copies in an independent failure domain with separate access permissions, lifecycle, and recovery procedures.

For Java file-based storage systems, backing up is not as simple as copying a directory while it is being written. If copied while a writer updates multiple files, the copy can mix data from two points in time, omit the manifest, or contain truncated files. A reliable backup process must capture a consistent state, write the copy to an independent location, verify integrity, publish a complete backup, and regularly test restores.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on persistent data storage using Java `Path`, `Files`, record formats, and directory organization. Learners practice atomic writes, `fsync`, inter-process locks, integrity controls, crash recovery, backup, and testing to protect data when the application fails. Examples use Java 11 or later.

## Objectives

After this lesson, you will be able to:

- Explain failure domains and choose a backup location independent of the data directory.
- Distinguish backup, snapshot, replication, and working copy.
- Choose full, incremental, or differential backups based on recovery needs.
- Create consistent backups while the application is still running.
- Copy files into staging on backup storage and verify checksums.
- Use manifests, generations, and commit markers to identify complete backups.
- Separate backup write permissions from permissions to modify live working data.
- Protect backups with encryption, access control, and immutable/offline retention.
- Define RPO, RTO, and the restore order of dependent components.
- Test restores periodically rather than merely checking that the backup job reported success.

## 1. Why must backups live in a different failure domain?

A failure domain is the scope of resources that can be affected together by a single incident. A differently named directory does not automatically constitute a different failure domain.

| Copy location | Incidents that can still destroy both | Isolation level |
|---|---|---|
| Subdirectory on the same volume | Volume, filesystem, host failure, ransomware | Very low. |
| Different directory on the same physical disk | Drive, controller, host failure, ransomware | Very low. |
| Different volume on the same machine | Host failure, power loss, admin privilege compromise, ransomware | Partial. |
| Separate storage device at the same site | Site outage, fire, flood, shared admin access | Better, but still shares risks. |
| Separate backup host, separate account/permissions | Source host failures have less impact; shared credentials remain a risk | Good. |
| Offsite copy, separate account, and immutable/offline | Site or source account failures are unlikely to affect both simultaneously | Higher. |

For example, two paths `/srv/app/data` and `/srv/app/backup` might reside on the same filesystem. When the volume fills up, corrupts, or gets encrypted, neither remains usable. Creating another folder does not create resilience against device failure.

A sound backup destination should separate multiple layers:

- A device or storage account independent from primary storage.
- A different host or site when recovery from local disasters is required.
- Separate credentials and write permissions, preventing the application process from deleting all backups.
- An immutable or offline copy to prevent cascading deletion/encryption.
- Verification and restore procedures runnable even when the primary system is down.

No single configuration fits every system. Isolation levels should reflect the impact of data loss, recovery time, cost, and threat model.

## 2. The backup root must not be a subdirectory of the data root

A confusing layout:

~~~text
application/
  data/
    active/
    snapshots/
    backup/
~~~

In this structure, the backup remains inside the same data area. An accidental deletion of the entire `data` directory, a volume failure, or malware with write access to the root can wipe out backups too.

Separate them into roots with distinct configurations and permissions:

~~~text
Primary storage (volume/host A)
  /data-persistence/
    active/
    staging/
    manifests/
    wal/

Backup storage (volume/host/account B)
  /backup-vault/
    repository/
    staging/
    manifests/
    retention/

Offsite or immutable copy (site/account C)
  backup generations copied from vault
~~~

Directory names in the diagram are illustrative. What must be verified is that the backup root genuinely resides on independent storage. On Linux, inspect mounts/filesystems; on Windows, inspect volumes/devices; for object storage, inspect accounts, bucket policies, regions, and credentials.

Never derive the backup path by appending to the active path, such as `active.resolve("backup")`. Configure two independent roots, enforce by policy that they do not overlap or nest, and verify failure domains in the deployment environment.

## 3. How do backups, snapshots, and replication differ?

| Mechanism | Purpose | Limitations |
|---|---|---|
| Backup | Keeps copies usable for recovery after data loss or corruption | Requires managing retention, integrity, and restore. |
| Snapshot | Captures state at a point in time, usually via filesystem/storage | May share the same device or failure domain as primary data. |
| Replication | Copies changes elsewhere to increase availability or lower RPO | Logic bugs, accidental deletions, and ransomware can be replicated. |
| Working copy/cache | Copy for access or performance | Does not necessarily retain history or recoverability. |

Replication does not replace backups. If the application accidentally deletes a file and replicas sync the deletion, the replica loses the file too. If data is encrypted or written corruptly, replication can propagate the corrupted state to replicas.

A snapshot on the same storage can support quick rollback after a faulty operation, but does not protect against device loss or site outages. Snapshots can be used as sources for backups, yet the final backup must still be moved to an independent failure domain.

## 4. Choosing full, incremental, and differential strategies

### Full backup

A full backup copies the entire dataset needed for recovery at a point in time.

Advantages:

- Simple restore with few dependencies on previous backup chains.
- Serves as a clear baseline for subsequent incremental backups.

Costs:

- Consumes more storage space and copy time on large datasets.

### Incremental backup

An incremental backup stores only changes since the most recent successful backup (full or incremental).

Advantages:

- Saves daily storage space and copy time.
- Suitable for large datasets with small change rates.

Costs:

- Restore requires the base full plus every needed incremental in exact order.
- One corrupted link can render the restore chain unusable.
- Requires accurately managing deletions/tombstones and generations.

### Differential backup

A differential backup stores changes since the most recent full backup.

Advantages:

- Restore needs only the base full and the latest differential.
- Fewer links than incrementals.

Costs:

- Differential size grows steadily until the next full backup.

| Strategy | Typical space usage | Components needed to restore |
|---|---|---|
| Full | High | One full generation. |
| Incremental | Lower per run | Base full + incremental chain. |
| Differential | Grows after each full | Base full + latest differential. |

Do not choose solely by storage size. Factor in restore duration, probability of partial backup corruption, small-file counts, offsite bandwidth, and operational maturity.

## 5. Defining which data belongs to a backup generation

A backup must accurately describe the set of files forming a consistent state. Do not simply copy whatever files a directory listing happens to return.

A generation may include:

- The manifest/root identifying the current generation.
- Snapshot data files.
- Indexes matching the snapshot.
- WAL or checkpoints needed for replay.
- Format version metadata and checksums.
- Tombstone/deletion metadata if needed so restore does not resurrect deleted data.
- Key IDs or encryption metadata—never raw secret keys.

The backup manifest must specify:

- Backup ID and generation.
- Capture timestamp.
- Which source snapshot/generation it came from.
- Relative file list, sizes, and checksums.
- Backup type (full/incremental/differential).
- Base backup and dependency chain if applicable.
- Format version and checksum/encryption algorithms.
- Verification and commit status.

A backup with all payload bytes intact but missing its manifest or a required segment can still be unrestorable.

## 6. Creating consistent backups while the application is running

Copying files directly while a writer mutates data can produce an inconsistent copy. For example:

1. Backup worker copies the data file in an old state.
2. Writer updates the manifest to a new generation.
3. Backup worker copies the index of the new generation.
4. The backup contains old data paired with a new index.

Each file may be individually readable, yet the files do not belong to the same logical state.

Strategies for achieving consistency:

### Using immutable generations

The writer writes a new generation into a separate directory, verifies it, and publishes a pointer. The backup pins a published generation and copies the exact files belonging to that generation. Since generation contents never change, the backup can read safely while the system continues writing subsequent generations.

### Quiesce writer and checkpoint

Temporarily pause writes, flush buffers, force required files, write a checkpoint/manifest, and then make the copy. Once the consistent point is captured, the writer can resume.

### Using filesystem/storage snapshots

Storage providers can create volume-level snapshots. Determine whether those snapshots are crash-consistent or application-consistent. If the application coordinates multiple related files, flush/checkpoint or invoke an application hook before snapshotting.

### Using WAL-aware backups

Capture a checkpoint alongside the WAL segments required for replay. The backup must record starting and ending sequences/LSNs and must not delete WAL segments before the backup generation is verified and retention permits.

Do not treat copying multiple files sequentially as a transaction. There must be a pre-defined consistency boundary.

## 7. Backup protocol for immutable generations

A sample workflow:

1. Read the manifest/current pointer once and pin a specific generation.
2. Verify the generation is published and metadata checksums are valid.
3. Create a backup staging directory on backup storage.
4. Copy the exact list of files referenced by the manifest.
5. Compute checksums while copying and verify the copy by reading back.
6. Write the backup manifest, dependencies, and encryption metadata.
7. Force files/manifest per the durability contract.
8. Write a commit marker after every file is verified.
9. Publish the staging generation into the backup repository.
10. Send copies to offsite/immutable storage.
11. Record an audit entry and release the reader/generation pin.

If the source generation could be deleted by a garbage collector while the backup is copying, hold a lease/pin until the backup completes. Do not just read a generation name and assume it will stay around.

## 8. Organizing the backup repository

A repository can be organized by unique backup ID:

~~~text
backup-vault/
  repository/
    full-2026-12-01T020000Z-a81f/
      manifest.json
      data/
      indexes/
      wal/
      COMMITTED
    incremental-2026-12-02T020000Z-b20d/
      manifest.json
      data/
      COMMITTED
  staging/
    backup-a81f.tmp/
  quarantine/
  audit/
~~~

Generation names are not the sole source of truth. The manifest must describe the ID, backup type, base generation, file inventory, checksums, and state. Use non-colliding IDs to avoid overwriting older backups.

Never place the backup repository inside the active data root. If a local backup cache is strictly required for speed, treat it as a secondary copy and always maintain an independent copy elsewhere.

## 9. Manifests and commit markers

The backup manifest should be written once the full inventory is determined. Example:

~~~json
{
  "formatVersion": 1,
  "backupId": "full-a81f",
  "backupType": "FULL",
  "sourceGeneration": 105,
  "createdAt": "2026-12-09T02:00:00Z",
  "files": [
    {
      "path": "data/segment-0001.bin",
      "size": 8388608,
      "sha256": "..."
    },
    {
      "path": "indexes/orders.idx",
      "size": 131072,
      "sha256": "..."
    }
  ],
  "committed": true
}
~~~

This is an example format, not a mandatory schema. If the manifest has a `committed` field, set it to `true` only after all files have been copied and verified. A separate commit marker created last can also distinguish incomplete staging from published backups.

Restore must inspect the manifest and marker before reading payloads. If the marker is missing, the manifest is invalid, or a file fails checksum verification, the backup generation must not be treated as valid.

The manifest also needs protection against unauthorized edits. Sign the manifest or use an HMAC with a separately stored key. Checksums detect accidental errors; signatures/HMACs detect modifications by an actor lacking the key.

## 10. Copying files with `FileChannel` and computing SHA-256

The Java 11 example below copies an immutable file to a backup destination while computing SHA-256 over the copied source bytes. It assumes `sourcePath` belongs to a pinned immutable generation and `destinationPath` resides on backup storage:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

String copyAndSha256(Path sourcePath, Path destinationPath)
        throws IOException {
    MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is required by the JRE",
                impossible);
    }

    boolean destinationCreated = false;
    try (FileChannel source = FileChannel.open(
                 sourcePath, StandardOpenOption.READ);
         FileChannel destination = FileChannel.open(
                 destinationPath, StandardOpenOption.CREATE_NEW,
                 StandardOpenOption.WRITE)) {
        destinationCreated = true;

        long expectedSize = source.size();
        long position = 0;
        ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);

        while (position < expectedSize) {
            int chunkSize = (int) Math.min(
                    buffer.capacity(), expectedSize - position);
            buffer.clear();
            buffer.limit(chunkSize);

            while (buffer.hasRemaining()) {
                int count = source.read(buffer, position);
                if (count < 0) {
                    throw new IOException("Source was truncated during backup");
                }
                if (count == 0) {
                    throw new IOException("Source read made no progress");
                }
                position += count;
            }

            buffer.flip();
            digest.update(buffer.asReadOnlyBuffer());
            while (buffer.hasRemaining()) {
                int count = destination.write(buffer);
                if (count == 0) {
                    throw new IOException("Backup write made no progress");
                }
            }
        }

        if (source.size() != expectedSize) {
            throw new IOException("Source size changed during backup");
        }
        destination.force(true);
        return toHex(digest.digest());
    } catch (IOException | RuntimeException failure) {
        if (destinationCreated) {
            try {
                java.nio.file.Files.deleteIfExists(destinationPath);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;
    }
}

String toHex(byte[] bytes) {
    StringBuilder result = new StringBuilder(bytes.length * 2);
    for (byte value : bytes) {
        result.append(String.format("%02x", value & 0xff));
    }
    return result.toString();
}
~~~

The function uses `CREATE_NEW` to avoid overwriting an existing backup file. If copying fails after creating the destination, it attempts to delete the partial file; if cleanup also fails, the cleanup error is attached as a suppressed exception.

This method does not create a consistent snapshot for a mutable source. Before/after size checks cannot detect in-place overwrites that preserve size. Therefore, use it only with immutable generations or sources quiesced/locked per protocol. For multi-file backups, consistency must be guaranteed at the generation/manifest level, not just file by file.

## 11. Verifying checksums after copying

The checksum computed on the source during copying should be compared against a checksum re-read from the destination. This catches write errors, transfer faults, or corruption during backup.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

String sha256(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException(impossible);
    }

    try (InputStream input = Files.newInputStream(path)) {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return toHex(digest.digest());
}

void verifyCopy(Path backup, String expectedHash)
        throws IOException {
    String actualHash = sha256(backup);
    if (!MessageDigest.isEqual(
            expectedHash.getBytes(java.nio.charset.StandardCharsets.US_ASCII),
            actualHash.getBytes(java.nio.charset.StandardCharsets.US_ASCII))) {
        throw new IOException("Backup checksum mismatch: " + backup);
    }
}
~~~

If the manifest already records the source checksum, restore/verification can check the backup file directly against that checksum. Scheduled re-verification catches bit rot or storage errors that occur after the backup date.

SHA-256 is appropriate for detecting accidental content changes. To defend against deliberate tampering, checksums alone are insufficient because an actor can change both the file and the checksum in the manifest. Use digital signatures or HMACs with separately protected keys.

## 12. Writing the manifest and publishing a complete backup

Never write the final manifest at the beginning where restore might mistake the backup for ready. Use a staging directory on the backup destination:

1. Create a unique backup ID inside `backup-vault/staging`.
2. Copy all files into staging.
3. Verify the size and checksum of every file.
4. Write a temporary manifest and force the file.
5. Write the final commit marker and force the file.
6. Close all channels.
7. Atomically move the staging directory into the repository if supported by the provider.

Directory publication example:

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

void publishBackup(Path stagingDirectory, Path finalDirectory)
        throws IOException {
    if (Files.exists(finalDirectory)) {
        throw new IOException("Backup ID already exists: " + finalDirectory);
    }

    try {
        Files.move(stagingDirectory, finalDirectory,
                StandardCopyOption.ATOMIC_MOVE);
    } catch (AtomicMoveNotSupportedException unsupported) {
        throw new IOException(
                "Backup publication requires atomic move on this filesystem",
                unsupported);
    }
}
~~~

Staging and the final directory must reside on the same filesystem for an atomic move. If the provider does not support atomic directory moves, do not fall back to copy-then-delete and pretend it is atomic publish; use an explicit protocol with commit markers and well-defined recovery.

Checking `Files.exists(finalDirectory)` in the example only provides early detection; it does not eliminate races with another publisher. Use unique backup IDs, repository locks/ownership, and handle collisions from the move operation. Never allow two workers to publish the same backup ID.

Atomic move guarantees atomic renaming per provider semantics, but does not automatically make directory entries durable across power loss on every filesystem. If rename durability is required, use synchronization mechanisms appropriate to the deployment filesystem/OS and test in the target environment. Java NIO has no portable way to force directories across all providers.

With object storage, there is no filesystem directory rename. Upload under a unique prefix, verify each object, and then write the final manifest/commit object. Readers accept only prefixes containing a valid commit object.

## 13. Never give the backup process permission to delete all backups

If the main application has read/write/delete permissions across the entire backup repository, a bug in the application or ransomware can delete both primary data and backups.

Separate identities and permissions:

- The application has permission to read active data and write backup staging only within its required scope.
- The backup service has permission to finalize/apply retention without needing permission to modify active data.
- Restore operators have permission to read backups and write to recovery environments.
- Deleting old backups requires a separate policy/identity, auditing, and generation count limits.
- Offsite/immutable vaults use credentials absent from the application host.

Never store secret keys, cloud credentials, or backup passwords inside the backup directory itself. Use a secret manager or independent key management system. Never log tokens/credentials in error messages.

## 14. Protecting backups against ransomware and accidental deletion

A backup can be destroyed if an attacker holds the same write/delete permissions as the application. Countermeasures:

- Immutable retention/WORM where supported by storage.
- Object locks or retention locks governed by a separate administrative policy.
- Offline/removable copies disconnected after writing and verification.
- Separate credentials, least privilege, and MFA for administrative operations.
- Never mount the backup vault with broad write permissions on the application host.
- Audit every delete, overwrite, retention change, and restore operation.
- Alert on unexpected drops in backup count or changes to retention settings.

Immutable does not mean deletable by nobody ever. It means data cannot be modified or deleted before the policy-protected deadline, even if application credentials are compromised. Test actual permissions and retention expiration procedures.

## 15. Encryption and key management

Backups typically hold all of an application's sensitive data. Protecting backups requires:

- Encryption in transit from primary storage to backup storage.
- Encryption at rest on the backup destination.
- Managing encryption keys separately from backup payloads.
- Recording key ID/version in the manifest so restore knows which key is needed.
- A key rotation process that keeps older backups decryptable throughout their retention window.
- Restricting who can decrypt and logging audits.

With envelope encryption, a data key encrypts the payload and is wrapped by a key managed in a KMS/secret system. Never store plaintext data keys beside payloads. If a key is lost, encrypted backups may become unrecoverable; therefore, maintain key backups/escrow under an independent security policy.

Checksums and encryption solve different problems. Checksums detect byte alterations; encryption protects confidentiality; authentication tags or signatures/HMACs detect deliberate tampering.

## 16. Separating local, offsite, and offline backups

A multi-layered strategy may include:

1. Local backups on a separate device for fast restores.
2. Offsite backups in another site or region to recover if the primary site is lost.
3. Offline or immutable backups to protect against ransomware and credential compromise.

Not every copy must be created at the same cadence or share the same retention. Local copies might keep many recent generations; offsite copies keep longer history; offline copies keep periodic milestones.

A common mnemonic is the 3-2-1 rule: keep at least three copies of data, on two different media/storage types, with one copy offsite. It can be strengthened to 3-2-1-1-0: add one offline/immutable copy and tolerate zero unchecked errors in backup verification/restore tests. This is a design guideline, not a substitute for risk analysis and specific requirements.

## 17. Full and incremental backups require dependency manifests

For incremental backups, the manifest must record the base ID and order:

~~~text
FULL-100
  |
  +--> INC-101
         |
         +--> INC-102
                |
                +--> INC-103
~~~

To restore the state of `INC-103`, you must have `FULL-100` and all valid incrementals `101`, `102`, `103` in order. Never delete `FULL-100` just because it is old while incrementals still depend on it.

An incremental manifest should record:

- Base full backup ID.
- Parent incremental ID (if required by the chain format).
- Sequence/generation range.
- List of new/modified files.
- Tombstone/deletion list.
- Checksums for each object and the manifest.
- Commit marker.

The retention engine must evaluate the dependency graph. Before deleting a base, create a new full or prove all children have been consolidated into an independent generation.

## 18. Handling deleted or renamed files in incremental backups

Copying only new/modified files is insufficient. Incremental backups must record deleted, renamed, or replaced files.

Tombstones can be used:

~~~json
{
  "backupId": "inc-103",
  "baseBackupId": "full-100",
  "deletedPaths": [
    "data/segment-0004.bin"
  ],
  "renamed": [
    {
      "from": "indexes/orders-old.idx",
      "to": "indexes/orders.idx"
    }
  ]
}
~~~

Restore applies the base full, then incrementals in order, and applies the corresponding tombstones/renames. Without deletion records, restore can cause previously deleted data to reappear.

Paths in the manifest must be normalized relative paths verified not to escape the restore root. Never trust arbitrary paths in a backup archive.

## 19. Restoring into an isolated environment first

Never restore directly over the active directory before verifying the backup. Safe workflow:

1. Select the backup generation and dependency chain.
2. Verify the manifest, commit marker, signature/HMAC, and checksums.
3. Retrieve required encryption keys from a trusted source.
4. Restore into a new, isolated directory.
5. Decrypt and inspect all files.
6. Run parser/schema validation and consistency checks.
7. Replay WAL if required by the backup protocol.
8. Verify generation, record counts, and application invariants.
9. Run smoke tests on the restored copy.
10. Only after passing, publish/switch the pointer to the restored generation.

Keep the old active data until the restored generation is verified and a rollback plan exists. If restore fails mid-way, delete or quarantine restore staging; never let it become `CURRENT`.

## 20. Order of restoring components

The order depends on format, but typically requires:

1. Read the backup manifest and determine generation/base.
2. Restore data files and segments.
3. Restore snapshots/checkpoints.
4. Restore or rebuild the corresponding indexes.
5. Replay WAL up to the sequence recorded in the manifest.
6. Apply tombstones/deletion logs newer than the backup if policy requires.
7. Verify manifest/root and publish the restored generation.

Never restore an index from a different generation than the data. If the index is rebuildable, rebuild it from verified data and record the new generation. If WAL was already checkpointed into the snapshot, do not replay the older WAL past the boundary as doing so may apply records twice.

## 21. RPO, RTO, and backup schedules

Two metrics guide backup design:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, usually expressed in time.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore the service.

Examples:

| Objective | Operational meaning |
|---|---|
| 24-hour RPO | Daily backups may be adequate without additional replication/WAL shipping. |
| 15-minute RPO | Requires more frequent backups/incrementals/WAL shipping. |
| 4-hour RTO | Must measure download, decryption, verification, replay, and publication time. |
| 10-minute RTO | May need local replicas/snapshots for speed, while still keeping independent backups. |

These are only examples. RPO/RTO must be agreed upon with system owners and validated through drills. A nightly backup job does not automatically guarantee a 24-hour RPO if the job frequently fails or copies have not yet been transferred offsite.

## 22. Retention and safe backup deletion

Retention policies must preserve enough backups to meet RPO, rollback needs, and retention obligations. Example:

- Retain 7 daily restore points.
- Retain 4 weekly restore points.
- Retain 12 monthly restore points.
- Retain immutable copies on a separate schedule.

These numbers are examples only. When deleting a backup generation:

1. Verify the generation is past its retention period.
2. Verify no incremental/differential backups depend on it.
3. Check legal holds or audit requirements.
4. Verify at least one valid restore chain remains.
5. Claim the backup ID via a repository lock/lease.
6. Move to quarantine or mark pending deletion.
7. Delete payloads and update the manifest/catalog after verification.

Never delete a base backup while child incrementals still depend on it. Never delete an offsite copy solely because a newer local copy exists; the two locations may serve different failure domains.

## 23. Periodic backup verification

A backup job reporting success only proves that the code path finished as defined. It does not prove that:

- The file set is complete.
- The manifest points to the right generation.
- Checksums match upon re-reading.
- Encryption keys remain usable.
- The incremental chain has no missing links.
- Restore can open the data.
- The application can serve requests after restore.

Verification levels:

| Level | Scope |
|---|---|
| Inventory check | All files present, sizes, manifest, and commit marker. |
| Integrity check | Re-read files and verify checksums. |
| Chain check | Verify base full and all incremental dependencies. |
| Restore test | Restore into an isolated directory/machine and validate. |
| Application test | Start the application, run queries/record reads, and check invariants. |
| Disaster exercise | Simulate loss of primary storage or credentials and measure actual RTO. |

Schedule restore tests according to criticality. Sample restores can run daily, full generation restores weekly, and disaster exercises periodically. An untested backup is an unverified assumption.

## 24. Status monitoring and alerting

Track metrics:

- Timestamp of the latest committed and verified backup.
- Age of the newest restore point.
- Current RPO compared to target.
- Copy and verification duration.
- Bytes read/written and offsite transfer rate.
- File/byte counts in the manifest vs. source inventory.
- Checksum mismatches and encryption/signature errors.
- Number of complete incremental chains.
- Uncommitted backup staging usage.
- Repository capacity and remaining retention window.
- Latest restore test outcome and measured RTO.

Alert when uncommitted backups fall behind schedule, offsite lag exceeds RPO, staging grows without shrinking, checksums mismatch, or restore tests fail. Do not rely solely on a final log line saying `SUCCESS`.

## 25. Error handling and retries

| Error | Handling |
|---|---|
| Source generation deleted mid-copy | Check pin/lease; abort backup and do not publish manifest. |
| Backup destination out of space | Preserve source, mark backup failed, alert, and clean up partial staging per policy. |
| Offsite connection lost | Keep verified local backup; retry with backoff and verify checksums after transfer. |
| Checksum mismatch | Quarantine generation, do not mark committed; retry copying from trusted source. |
| Encryption key inaccessible | Do not publish backup; report key management error, never fall back to plaintext. |
| Atomic move unsupported | Use an alternative publish protocol with clear commit markers/recovery or defer. |
| Manifest missing files | Disallow restore; investigate source inventory and re-copy. |
| Incremental base deleted | Chain invalid; halt further dependency deletion and take a new full backup. |

Retries must be idempotent. Use unique backup IDs and separate staging per attempt. Never overwrite a committed generation during retry; if re-running, create a new attempt ID or clean old staging only after confirming it was never published.

## 26. Access permissions and auditing

A backup repository is often higher-value than a single dataset because it contains many historical points in time. Enforce:

- Separate read permissions for restore operators/services.
- Separate staging write permissions for backup workers.
- Separate delete permissions for retention workers.
- MFA or approval for destructive operations or reducing retention.
- Append-only audit logs for create, verify, publish, restore, and delete.
- Separate backup keys/credentials from the source host.
- Periodic access reviews and revocation of unused credentials.

Never run a process with admin privileges just to copy files. Grant least privilege for source reads and destination writes. Never allow the main application to modify retention locks or delete immutable copies.

## 27. Backing up files and symbolic links

When traversing a source tree, define clearly whether symbolic links are backed up:

- Do not follow symlinks by default if the goal is to back up only files inside the root.
- If links must be preserved, store link targets as metadata and validate them on restore.
- Never allow symlinks pointing outside the storage root to trick the backup worker into reading out-of-scope data.
- Validate relative paths, normalization, and file identities in concurrently changing environments.

Hard links must also be understood properly. Two paths can point to the same inode/file object. Backing up each path separately can duplicate data; relying on hard-link deduplication requires matching destination and restore semantics. Do not assume `Files.copy` preserves hard-link relationships.

## 28. Backing up large data and many small files

For large files:

- Copy using bounded buffers/windows.
- Compute checksums via streaming rather than reading the entire file onto the heap.
- Optionally chunk files and record chunk hashes in the manifest for partial retries.
- Limit parallel copies according to bandwidth and file descriptor budgets.
- Pin the source generation until copying finishes.

For millions of small files:

- Close channels/streams promptly after each batch.
- Use bounded worker pools and queues.
- Batch inventory metadata updates.
- Avoid allocating a separate future per individual file.
- Consider archive/container formats to reduce metadata overhead while preserving per-entry verification and restore.

Do not raise concurrency without bounds to speed up backups. Doing so can starve the main application, exhaust file descriptors, or saturate storage queues.

## 29. Example: checking that the backup root is separate from the active root

The check below detects identical paths or one path nested inside the other after resolving real paths. This is a structural path check; operations must still verify that the two roots sit in independent failure domains:

~~~java
import java.io.IOException;
import java.nio.file.Path;

void requireSeparateRoots(Path activeRoot, Path backupRoot)
        throws IOException {
    Path active = activeRoot.toRealPath();
    Path backup = backupRoot.toRealPath();

    if (active.equals(backup)
            || active.startsWith(backup)
            || backup.startsWith(active)) {
        throw new IOException(
                "Backup root must not be the active root or a child of it");
    }
}
~~~

This check does not prove the two roots reside on separate physical disks. For instance, two mount points could map to the same device or storage account. Supplement this with operational checks on mounts/devices/volumes, hosts, regions, and accounts.

If the backup destination is unmounted or unreachable, the backup job should fail before starting to copy; never silently create a backup directory on the active volume as a fallback.

## 30. Recovery drills

A restore drill should follow a concrete scenario:

1. Select a committed backup generation.
2. Simulate primary storage unavailability.
3. Use independent restore credentials to read the backup.
4. Verify the manifest, chain, checksums, and encryption keys.
5. Restore to a clean host/volume.
6. Replay WAL and apply tombstones if needed.
7. Start the application in verification mode.
8. Verify record counts, checksums, indexes, and business invariants.
9. Measure completion time against RTO.
10. Document errors, durations, manual steps, and automation candidates.

Drills should include host loss, application credential compromise, a damaged incremental, and insufficient space on the backup destination. The goal is to test recoverability under failure conditions, not only when every dependency is healthy.

## 31. Common mistakes

### Placing backups in a subdirectory of active data

Sharing the same volume or access permissions can lose both. Use an independent failure domain.

### Treating snapshots as backups

Snapshots may reside on the same device and be deleted alongside primary data. Copy snapshots to independent storage and manage retention.

### Copying a directory actively being written

Files can span multiple generations. Use immutable generations, quiesce/checkpoint, or application-consistent snapshots.

### Checking only job exit codes

A job exiting successfully does not prove restorability. Verify inventory, checksums, dependency chains, and actual restores.

### Omitting deletion tombstones in incrementals

Restores can resurrect previously deleted files. Record deletion/rename metadata and apply it in order.

### Granting the application permission to delete backups

Ransomware or logic bugs can wipe both primary and backups. Separate identities, permissions, and immutable retention.

### Failing to retain base backups

An incremental chain missing its base cannot be restored. Retention must evaluate the dependency graph.

### Failing to test encryption keys

Payloads intact with lost keys make backups unusable. Manage and drill key recovery.

### Never testing restores

An untested backup is an assumption. Schedule restore tests and measure RTO.

## 32. Implementation workflow

1. Define RPO, RTO, data classes, and retention requirements.
2. Select a backup root in an independent failure domain from active storage.
3. Separate credentials and write, restore, and delete permissions.
4. Choose full/incremental/differential and the dependency model.
5. Define snapshot/lock/checkpoint mechanisms to capture a consistent state.
6. Pin the generation or quiesce writers during capture.
7. Copy into staging on the backup destination; stream checksums.
8. Re-verify files, manifest, encryption, and dependency chain.
9. Write the commit marker and publish the backup generation.
10. Replicate copies to offsite/immutable/offline storage.
11. Monitor backup lag, integrity, capacity, and retention.
12. Conduct periodic restore drills and update runbooks from findings.

## Hands-on exercise

Design a backup repository for a file store that has a `CURRENT` manifest, snapshot generations, indexes, and a WAL. Choose a primary root and an independent backup root. Draw a failure-domain diagram and list scenarios that could still wipe out both copies if backups are kept on the same host or same account.

Write a Java 11 program that copies an immutable generation into a backup staging directory. Compute SHA-256 while copying, read back the destination to verify, write a manifest containing backup ID, source generation, file inventory, sizes, and checksums, and create a commit marker. Publish the generation only when all files are valid. Inject faults between copying, verification, and publication; restart the worker and demonstrate that incomplete staging is never mistaken for a complete backup.

Finally, create an incremental backup with a base ID and tombstones for deleted files. Restore the base full along with the incremental into a new directory, verify checksums, replay the WAL up to the exact boundary, and verify deleted data does not reappear. Record restore duration, storage usage, actual RPO/RTO, and application verification results.
