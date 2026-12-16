# Defining the Scope of Data, Manifests, Logs, and Keys to Back Up

A backup is only useful when it contains enough components to accurately reconstruct the application's committed state. Copying only the snapshot file can lose newer transactions still residing in the journal. Copying encrypted data without retaining the decryption key can render the backup unrecoverable. Copying data files without the manifest, schema version, or format configuration can leave the program unable to determine which files to open or how to interpret bytes.

For Java applications using persistent file storage, the backup scope must be derived from the storage model: which files are the source of truth, which files are derived data, where the committed watermark resides, which generation the manifest references, which transactions the journal holds, and which system manages encryption keys. A backup must represent a consistent read view at a defined commit point, even while the application is still running.

This article explains how to build a backup inventory, distinguish the storage manifest from the backup manifest, identify snapshot/journal/index/metadata files to back up, manage encryption keys and recovery configurations, create checksummed backups, and test restorability.

## 1. Purpose of backup scope

The backup scope answers four questions:

1. **Which data must be included?** Includes payloads, transaction logs, metadata, and any dependencies required to read the data back.
2. **What point in time does the data belong to?** Identifies the generation, committed sequence, and transaction boundary.
3. **What information is needed to interpret it?** Includes format/schema versions, codec configuration, key references, and layout.
4. **How is it restored?** Defines the restore order, journal replay, index rebuild, key access, and validation.

A complete backup does not necessarily contain every file in the storage directory. It must contain every file referenced by the read view at the backup point, plus the dependencies needed to decrypt, verify, and restore that read view.

### 1.1. Distinguishing source of truth from derived data

| Component | Role | Backup policy |
|---|---|---|
| Committed snapshot | Baseline state at a sequence/checkpoint. | Required if used as the starting point for restore. |
| Committed journal/WAL | Transactions after the snapshot. | Required up to the selected committed watermark. |
| Commit metadata | Proves which transactions completed and commit order. | Required if not fully embedded in the journal. |
| Storage manifest | Points to current generation, snapshot, segments, and watermark. | Required, or an equivalent frozen copy in the backup manifest. |
| Index | Derived data for fast lookups. | Can be backed up to reduce restore time; if rebuildable, it is not source of truth. |
| Bloom filter/cache | Query acceleration. | Usually can be omitted and rebuilt. |
| Unpublished temp files | Incomplete or orphan outputs. | Usually do not belong in a valid backup. |
| Cleanup/compaction intent | Background job state. | Only needed if restore must resume the workflow; otherwise requires safe re-initialization rules. |
| Encryption key material | Enables payload decryption. | Must have a separate, tested key recovery procedure. |
| Schema/format metadata | Specifies how to parse and migrate data. | Required as version/capability metadata or deterministically reconstructible from retained artifacts. |
| Configuration/ACL | Defines paths, permissions, and read policies. | Back up what is necessary for recovery, avoiding unnecessary copies of secrets. |

Do not equate "rebuildable" with "unimportant." An index may not be required for correctness, but if omitted, restore could take hours to rebuild. Explicitly document which components are required, optional for speedup, or regenerated.

## 2. Building an inventory of the storage root

Before writing a backup job, catalog the files and their roles. Do not infer roles solely from file extensions or directory names; the manifest and format headers are the authoritative source of description.

Example storage root:

~~~text
data/
  current.manifest
  manifests/
    manifest-0042.json
  generations/
    gen-0042/
      snapshot-0042.dat
      index-0042.idx
      journal/
        segment-0098.log
        segment-0099.log
      metadata/
        commit-state.bin
  active/
    journal-active.log
  locks/
    writer.lock
  tmp/
    snapshot-0043.tmp
~~~

In this example, `current.manifest` points to generation 42. The snapshot and sealed journal segments in the generation are immutable data. `journal-active.log` may still be actively written. `writer.lock` serves inter-process synchronization. `snapshot-0043.tmp` is an unpublished output.

A backup must not arbitrarily copy the entire directory at one moment and assume all files belong to the same state. It must determine the current manifest, committed sequence, active journal boundary, and the files referenced by the manifest.

### 2.1. Grouping files by role

Classify at least:

- **Authoritative data:** snapshots, journals, event logs, transaction commit records.
- **Reference metadata:** storage manifest, generation catalog, segment map, checkpoint metadata.
- **Derived data:** indexes, bloom filters, caches, rebuildable lookup tables.
- **Runtime coordination:** lock files, PID files, heartbeats, leases, and process states.
- **Transient artifacts:** temp files, partial outputs, ongoing compactions.
- **Recovery dependencies:** schema registry, codec configuration, encryption key references, ACLs, and format documentation.

Runtime coordination files do not inherently belong in a backup. An existing lock file does not mean restore must recreate a "locked" state; typically a new process starts and acquires a new lock. If a lease file carries data-level semantics or a fencing epoch, back up the necessary epoch/metadata per the protocol rather than copying OS lock ownership.

### 2.2. What should a backup inventory contain?

Each inventory entry should record:

| Field | Purpose |
|---|---|
| Relative path | Relative location within the backup. |
| Role | Snapshot, journal, manifest, index, key metadata, etc. |
| Required | Mandatory for recovery or only for speedup. |
| Generation | Generation containing the file. |
| Format/schema version | How to parse the content. |
| Size | Cross-check during copy/restore. |
| Checksum | Integrity verification. |
| Sequence range | Data range contained in the journal/segment. |
| Encryption key reference | Key required for decryption, never the plaintext key. |
| Source identity | File/generation identity to avoid confusing files with the same name. |

The inventory must be built from a verified manifest, not from a directory scan that fails to distinguish temp files from active files.

## 3. Snapshot, journal, and committed watermark

A snapshot represents checkpointed state at a sequence `C`. The journal contains transactions after the checkpoint. A backup must clearly record which snapshot was selected and which journal ranges must be replayed to achieve a consistent state.

~~~text
Snapshot at sequence 500
       |
       +-- segment 501..650
       +-- segment 651..800
       +-- active journal through committed sequence 827
                                      |
                                      v
                           Backup consistency point = 827
~~~

If a backup takes only the snapshot at sequence 500 without the journal `501..827`, committed updates after the snapshot will be lost upon restore. If it copies the entire active journal up to physical EOF, the backup may include incomplete transactions or uncommitted bytes.

### 3.1. Committed sequence differs from file size

Do not use `Files.size()` as the committed watermark. A file may contain:

- Appended records that lack a commit marker.
- Multi-record transactions that are only partially written.
- Bytes written to buffers or page cache that have not been forced under the durability policy.
- Truncated tails caused by a crash.

The committed watermark must be determined by the journal/transaction protocol: valid commit markers, contiguous sequences per the rules, and satisfied durability contracts.

### 3.2. What must be captured from the journal

The backup must retain enough to cover:

- Segments containing committed transactions after the snapshot.
- Record framing and checksums for recovery scanning.
- Commit markers or transaction status metadata.
- Sequence/transaction IDs and ordering information.
- Schema/event versions of individual records if versions can vary.
- Encryption/compression metadata required for decryption.
- Journal segment headers and footers if they store sequence ranges or seal status.

If the journal spans multiple segments, the backup manifest must specify exactly which segments are contiguous and at which sequence the final segment closes. Do not arbitrarily take an old segment and a new segment if a middle segment is missing.

### 3.3. Does an uncommitted WAL tail need to be backed up?

Normally, a logical backup only needs committed data up to the consistency point. The uncommitted tail is not applied during restore. The raw tail may be retained for forensics/debugging if policy requires, but it must be clearly classified as uncommitted/incomplete and not replayed as valid data.

If the storage protocol requires part of open-transaction metadata for recovery, document that dependency explicitly. Do not treat the entire active file as committed data simply because it lives in the journal directory.

## 4. Storage manifest vs. backup manifest

The two manifests serve different roles.

The **storage manifest** describes the application's current read view: generation, snapshot, journal segments, index, and committed watermark.

The **backup manifest** describes a specific backup artifact: consistency point, list of backed-up files, checksums, sizes, key references, format versions, and dependency chain.

The backup manifest should be a standalone document, immutable once the backup is published. Do not use a mutating current storage manifest as the sole catalog for historical backups.

### 4.1. Storage manifest example

~~~json
{
  "manifestVersion": 3,
  "generation": "gen-0042",
  "containerFormatVersion": 2,
  "snapshot": {
    "path": "generations/gen-0042/snapshot-0042.dat",
    "schemaVersion": 5,
    "sequence": 500,
    "sha256": "..."
  },
  "journalSegments": [
    {
      "path": "generations/gen-0042/journal/segment-0098.log",
      "firstSequence": 501,
      "lastCommittedSequence": 650,
      "sealed": true,
      "sha256": "..."
    },
    {
      "path": "generations/gen-0042/journal/segment-0099.log",
      "firstSequence": 651,
      "lastCommittedSequence": 800,
      "sealed": true,
      "sha256": "..."
    }
  ],
  "committedSequence": 800,
  "index": {
    "path": "generations/gen-0042/index-0042.idx",
    "formatVersion": 4,
    "sourceSequence": 800,
    "rebuildable": true
  }
}
~~~

This is an illustrative structural example. An actual storage manifest must include the active journal or segment tail if there are committed updates after sequence 800. `committedSequence` must never be inferred from file size.

### 4.2. Backup manifest example

~~~json
{
  "backupFormatVersion": 1,
  "backupId": "backup-2026-12-09T040000Z",
  "createdAt": "2026-12-09T04:00:00Z",
  "consistencyPoint": {
    "storageGeneration": "gen-0042",
    "snapshotSequence": 500,
    "committedSequence": 827
  },
  "sourceManifest": {
    "path": "source-manifest-at-827.json",
    "sha256": "..."
  },
  "files": [
    {
      "path": "source-manifest-at-827.json",
      "role": "storage-manifest",
      "size": 4096,
      "sha256": "...",
      "manifestVersion": 3
    },
    {
      "path": "snapshot-0042.dat",
      "role": "snapshot",
      "size": 123456789,
      "sha256": "...",
      "schemaVersion": 5
    },
    {
      "path": "segment-0098.log",
      "role": "journal",
      "firstSequence": 501,
      "lastCommittedSequence": 650,
      "size": 345678,
      "sha256": "..."
    },
    {
      "path": "segment-0099-sealed.log",
      "role": "journal",
      "firstSequence": 651,
      "lastCommittedSequence": 800,
      "size": 456789,
      "sha256": "..."
    },
    {
      "path": "segment-0100-sealed.log",
      "role": "journal",
      "firstSequence": 801,
      "lastCommittedSequence": 827,
      "size": 12345,
      "sha256": "..."
    }
  ],
  "crypto": {
    "algorithm": "AES-256-GCM",
    "keyProvider": "company-kms",
    "keyId": "storage-prod-key",
    "keyVersion": "17"
  }
}
~~~

This backup manifest example assumes the writer has committed and sealed an additional segment 0100 after the storage manifest illustrated in the previous section. Therefore, the backup source manifest is frozen at sequence 827 and stored as `source-manifest-at-827.json`. The backup manifest must match the actual files in the artifact. If the manifest states the journal ends at 827 while the inventory only contains data up to 800, the backup is invalid. If a checksum or size does not match, do not publish the backup as a complete restore point.

In this example, commit markers and transaction statuses are embedded in the journal segments, so there is no separate `commit-state.bin` in the inventory. If an implementation stores commit metadata in a separate file, that file must be added to the required list along with its corresponding checksum and generation.

### 4.3. Publish the backup manifest last

The typical procedure is:

1. Create a temporary backup directory with a unique backup ID.
2. Copy all pinned files from the source generation.
3. Verify the size and checksum of each file.
4. Write the backup manifest to a temporary file.
5. Force the file and required metadata according to the platform.
6. Rename the temporary manifest to its final name.
7. Publish the backup catalog/pointer after all artifacts are valid.

If a crash occurs before the final step, the temporary directory is an incomplete backup and must not be listed as a valid restore point. If a crash occurs after publication, recovery can verify the manifest and idempotently continue updating the catalog.

Checksums in the manifest detect bytes altered during copying or storage, but do not authenticate origin if an attacker can modify both the files and the manifest. If the threat model includes intentional backup tampering or deletion, sign the backup manifest over a canonical representation or use a catalog/HMAC protected by a separate key. The signing key needs a separate recovery path and should not be shared with the data encryption key.

## 5. Establishing a consistency point while the application is running

Online backups require a consistent cut across the snapshot, journal, manifest, and index. Copying individual files while a writer keeps mutating them can produce a combination of files that never existed together.

### 5.1. Approach 1: briefly quiesce the writer

1. Stop accepting new transactions or wait for in-flight transactions to complete.
2. Force the journal according to the durability contract.
3. Finalize the committed sequence `C`.
4. Seal/rotate the active journal.
5. Write the storage manifest pointing to the snapshot and segments up to `C`.
6. Force and publish the manifest.
7. Resume the writer into a new segment after `C`.
8. Back up the pinned immutable files.

This approach is easy to understand, though pausing the writer can impact latency. The quiesce window should cover only establishing the boundary and rotating; copying large files should occur after an immutable source has been secured.

### 5.2. Approach 2: immutable generations and journal rotation

With generation-based storage, the writer can continue operating:

1. Pin the current storage manifest.
2. Finalize the committed watermark `C` using the commit protocol.
3. Rotate the active journal so the writer appends to a new segment.
4. Seal the old segment up to `C`.
5. Keep the snapshot and sealed segments immutable.
6. Copy the pinned files to the backup.
7. Write the backup manifest with `C`.
8. After the backup completes, release the pin.

If updates `C+1` and onward arrive, they belong to the new segment and are excluded from this backup consistency point. The next backup will include them.

### 5.3. Approach 3: filesystem/volume snapshots

Filesystem or volume snapshots can provide a consistent view at the storage level, but platform semantics must be understood:

- Does the snapshot provide crash consistency or application consistency?
- Are multiple volumes guaranteed to be snapshotted at the exact same point in time?
- How are cache/page cache and write ordering handled?
- Does the snapshot capture every file belonging to the same transaction?
- Can the snapshot be exported to independent backup storage?

A crash-consistent snapshot is only equivalent to the state after an unexpected crash. Journal recovery must be able to handle incomplete transaction tails. If an application-consistent backup is needed, coordinate with the storage commit protocol before requesting the snapshot.

### 5.4. Do not rely on filename copy order for consistency

Copying the snapshot first and the journal afterward does not guarantee consistency. The writer may rotate the journal or publish a new manifest between the two copies. Backups must pin a manifest/generation and committed watermark before copying, then verify that every file still belongs to the pinned source identity.

## 6. Which files must be in the backup?

### 6.1. Snapshot

Back up the snapshot chosen as the base:

- Snapshot file and header/footer.
- Snapshot schema/container format version.
- Checksums or block checksums.
- Snapshot sequence/checkpoint.
- Compression/encryption metadata.
- External dictionaries or codec parameters if needed for decoding.

If the snapshot is split across multiple shards/partitions, the backup manifest must record all shards and the partition-to-file mapping. Missing one shard can make the entire state impossible to reconstruct.

### 6.2. Journal/WAL

A journal backup needs all contiguous segments from the snapshot sequence to the consistency point:

- Segment headers and sequence ranges.
- Committed records and commit markers.
- Transaction IDs.
- Schema/event versions.
- Checksums.
- Segment seals/footers.
- Encryption key references.

If journal segments are encrypted with different keys across rotation cycles, the backup must retain references to every key version needed to decrypt those segments.

### 6.3. Commit metadata and checkpoints

If commit sequences, transaction statuses, or checkpoints reside in separate files, back them up together with the manifest. Do not take a checkpoint newer than the copied snapshot/journal. Checkpoint metadata that mismatches the data files can cause recovery to skip necessary transactions.

If commit markers are embedded in the journal, document that clearly in the backup format so restore does not expect a separate commit log file.

### 6.4. Index

There are two options for indexes:

| Option | When appropriate |
|---|---|
| Back up the index | Index is large, takes long to rebuild, restore time is critical; index has clear checksum/source generation. |
| Omit the index and rebuild | Index is derived data that can be completely regenerated from snapshot+journal within RTO limits. |

If backing up the index, store the index format version, key schema, source generation, and watermark. An index that parses cleanly but was built from a different generation can still return wrong offsets. If omitting the index, the restore plan must describe how to rebuild it and verify the new index matches the source.

### 6.5. Manifests and catalog

The backup must retain:

- The storage manifest frozen at the consistency point.
- Its own backup manifest.
- The backup catalog or metadata to locate artifacts.
- The format version of each manifest.
- The generation identity and committed watermark.
- Manifest checksums.

Do not back up only the `current` pointer. A pointer can reference a relative file path; if the referenced file is missing, restore cannot open the data.

## 7. Keys to back up: distinguishing encryption keys from lock files

In file persistence, the word "key" or "lock" (in Vietnamese, *khóa*) can refer to two completely different things:

1. **Cryptographic key (encryption key):** needed to decrypt backups or storage data.
2. **Synchronization lock (file/process lock):** used to prevent multiple processes from writing/deleting the same resource.

Both have different backup policies.

### 7.1. Encryption keys and key references

If the snapshot/journal is encrypted, the backup must have a way to recover key material:

- Key provider/KMS identity.
- Key ID and key version.
- Algorithm and parameters required for decryption.
- Wrapped data encryption key if the architecture uses envelope encryption.
- Procedure for granting access to the disaster recovery environment.
- Sufficient key rotation history to decrypt old backups.
- Controlled escrow/recovery procedure.

Do not store plaintext master keys alongside backup data. If keys live in a KMS, the backup manifest stores references and versions; the KMS/escrow must have backups, redundancy, and independent recovery access.

### 7.2. Envelope encryption

A common model:

~~~text
Plaintext data
     |
     v
Data Encryption Key (DEK)
     |
     +---- encrypt data ----> Ciphertext in snapshot/journal
     |
     v
Key Encryption Key (KEK) in KMS
     |
     v
Wrapped DEK stored with data metadata
~~~

The backup contains the ciphertext and the wrapped DEK. During restore, the service needs permission to use the corresponding KEK to unwrap the DEK. If the KEK has been deleted or the key version disabled, the backup may exist yet be undecryptable.

### 7.3. Key rotation

When keys are rotated, older data may still be encrypted with previous key versions. Backups must retain all key versions still needed for the retention/restore horizon. Only delete an old key after:

- No online file needs that key anymore.
- No valid backup restore point needs that key anymore.
- No replica/archive/legal hold needs decryption with it.
- Migration/re-encryption has been verified complete.

Do not rotate keys merely by updating the key ID in the manifest. If payloads have not been re-encrypted, metadata must continue pointing to the exact key version that encrypted each payload.

### 7.4. Do file locks need to be backed up?

A file lock from `FileChannel.lock()` is runtime synchronization state managed by the operating system/provider; it is not business data to restore. A file path used as a lock sentinel may exist on disk, but backups should not restore a "locked" state or treat a sentinel file as proof that an old process is still alive.

During restore:

- Stop processes accessing the target storage.
- Check and handle stale PID/lease metadata according to the protocol.
- Create/preserve a stable lock file if the application expects a fixed lock file name.
- Acquire a new lock before allowing writers to operate.
- Establish a new fencing epoch if storage uses leases/fencing.

If a lock metadata file carries a generation/epoch meaningful for correctness, back up that logical metadata in its own format; do not back up kernel lock ownership.

## 8. Configuration and metadata needed to read the backup back

Raw bytes are not enough. Restore may require:

- Java/runtime compatibility or minimum JDK list.
- Container format and record schema versions.
- Parser/upcaster versions or release artifacts supporting those schemas.
- Compression codecs and dictionary versions.
- Encryption algorithms, nonce/tag layouts, and key references.
- Byte order, record framing, and maximum record size.
- Character encoding/charset.
- Partition/shard layout.
- Path layout and naming rules.
- Required permissions/owner/ACLs.
- Feature flags that affect how data is interpreted.
- Time zone/locale only if historical formats truly depend on them.

Do not back up plaintext secrets in config files just for restore convenience. Back up secret references, access permissions, and the provisioning procedure for secrets in the recovery environment.

### 8.1. Schema and parser compatibility

Old backups may contain record schemas no longer supported by newer binaries. Store:

- Container format version.
- Schema/event versions in records or the manifest.
- Minimum reader version/capabilities.
- Release artifacts or migration tools capable of reading older versions.
- Hash/version of required parsers and codecs.

Do not store only the current application version. A backup created years ago may require an older parser or intermediate migration.

### 8.2. Filesystem metadata

Depending on deployment requirements, a backup may need:

- POSIX permissions/owner/group.
- Windows ACLs.
- Necessary file attributes.
- Directory hierarchy.
- Symlink targets if the layout permits symlinks.
- Sparse file or extended attributes if the format relies on them.

Do not arbitrarily restore symlinks from an untrusted backup. Validate paths so files in the backup cannot write outside the restore root.

## 9. Full, incremental, and differential backups

### 9.1. Full backup

A full backup contains all files needed to construct an independent consistency point:

- Base snapshot.
- Journal segments up to the watermark.
- Manifests and metadata.
- Key references and recovery configuration.
- Index, if chosen to be backed up.

Pros: simple restore with minimal dependency on prior backups. Cons: large storage footprint and copy time.

### 9.2. Incremental backup

An incremental backup contains changes since the most recent backup:

- New journal segments.
- New snapshots/deltas if applicable.
- A new manifest.
- New metadata/key references.

Restore requires the baseline full backup plus all incrementals in order. The backup manifest must record the parent backup ID and sequence range to detect missing links.

### 9.3. Differential backup

A differential backup contains changes since the most recent full backup. Restore requires the full backup and the latest differential. Differential size generally grows over time until the next full backup.

### 9.4. Journal archiving / continuous backup

Sealed journal segments can be archived continuously while full snapshots are taken periodically. This lowers RPO, but the backup catalog needs:

- Contiguous sequences.
- Unique segment IDs.
- Checksums.
- Encryption key references.
- Retention/expiry.
- Dependencies to the base snapshot.

Do not delete source segments immediately upon upload success if the remote artifact has not been verified and committed to the catalog. Maintain enough local retention to retry when remote uploads fail.

## 10. RPO, RTO, and backup retention determine scope

Backup scope must meet operational targets:

- **RPO (Recovery Point Objective):** maximum amount of data loss acceptable by time/sequence.
- **RTO (Recovery Time Objective):** maximum time to restore the service.

Examples:

| Objective | Consequence for backup design |
|---|---|
| 24-hour RPO | Daily full backups may suffice if all dependencies are consistent. |
| 5-minute RPO | Requires frequent journal archiving or replication/continuous backup. |
| 4-hour RTO | Index can be rebuilt if measured time stays within limits. |
| 15-minute RTO | May require backing up indexes, recent snapshots, and parallel restores. |
| 90-day retention | Must retain key versions, parsers, and compatible schemas over the same horizon. |

Do not choose a backup schedule solely for operational convenience. Measure data growth rate, copy duration, restore speed, index rebuild time, and journal replay time.

### 10.1. Retention and dependency chains

If incremental backups depend on an old full backup, do not delete the full backup while valid incrementals still require it. The backup catalog needs an explicit dependency graph or parent ID. When expiring a node, identify which child artifacts may be affected.

### 10.2. Immutable/offline backups

To protect against accidental deletion or ransomware:

- Keep at least one backup copy outside the primary storage's failure domain.
- Use immutable/object lock or restricted write permissions if the platform supports them.
- Separate backup credentials from application credentials.
- Encrypt backups at rest and in transit.
- Monitor backup jobs and verification jobs using separate identities.
- Test restoring from the independent backup, not just from a local copy.

## 11. Java: copying an immutable file and verifying its checksum

The following example copies a pinned file that does not change during the operation. It writes to a temporary name, forces the destination file contents, compares SHA-256 hashes, and then renames to the final artifact. Publish the backup manifest only after all files have been copied and verified.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

static String sha256(Path path)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}

static String copyVerified(Path source, Path destination)
        throws IOException, NoSuchAlgorithmException {
    Path parent = destination.toAbsolutePath().getParent();
    Files.createDirectories(parent);

    Path temporary = parent.resolve(
            destination.getFileName() + ".tmp-" + UUID.randomUUID());

    try {
        Files.copy(source, temporary);
        try (FileChannel output = FileChannel.open(
                temporary, StandardOpenOption.WRITE)) {
            output.force(true);
        }

        long sourceSize = Files.size(source);
        long copiedSize = Files.size(temporary);
        if (sourceSize != copiedSize) {
            throw new IOException("Backup copy size mismatch");
        }

        String sourceHash = sha256(source);
        String copiedHash = sha256(temporary);
        if (!MessageDigest.isEqual(
                sourceHash.getBytes(java.nio.charset.StandardCharsets.US_ASCII),
                copiedHash.getBytes(java.nio.charset.StandardCharsets.US_ASCII))) {
            throw new IOException("Backup copy checksum mismatch");
        }

        Files.move(temporary, destination, StandardCopyOption.ATOMIC_MOVE);
        return copiedHash;
    } catch (IOException | NoSuchAlgorithmException failure) {
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

This example uses `HexFormat`, available since Java 17. `destination` should be a unique name inside the temporary backup directory. If the filesystem does not support `ATOMIC_MOVE`, do not automatically assume fallback moves carry the same semantics; use a publication protocol suited to the provider and publish the backup only after verifying the final artifact. Forcing a file does not necessarily force directory entries after a rename on every provider; if durability across power loss is required, inspect and handle directory metadata according to the deployment platform.

Important: `source` must be immutable or pinned throughout hashing and copying. If `source` changes between reads, the source checksum and copy checksum may not represent the same version. In practice, you can compute the hash inline during copying and compare it against the checksum recorded in the immutable file's storage manifest.

### 11.1. Verifying checksums on restore

During restore, verify:

- The file exists and has the right size.
- SHA-256 matches the backup manifest.
- The path lies under the restore root.
- The file role and format version are supported.
- Encryption key references are accessible.
- Sequence ranges are contiguous and match the consistency point.

Do not parse or publish a read view before required files pass integrity verification.

## 12. Workflow for creating a backup with a consistency point

A general workflow:

1. Fetch the current storage manifest and verify its checksum.
2. Pin the generation and select committed sequence `C`.
3. Rotate/seal the active journal to freeze the tail up to `C`.
4. Identify the base snapshot and all segments needing replay up to `C`.
5. Identify key references, schema/codec versions, and config dependencies.
6. Copy immutable files into backup staging.
7. Verify the size/checksum/sequence of every file.
8. Generate the backup manifest with backup ID, `C`, file inventory, and key references.
9. Force and publish the backup manifest/catalog.
10. Release the source generation pin.
11. Run independent verification and record the result.

If any required file fails to copy or verify, the backup must not be marked complete. Staging may be kept for retries or cleaned up per policy, but no catalog entry may point to a backup missing files.

### 12.1. Multi-file backups must share a common cut point

Snapshot, journal, index, and manifest cannot be selected independently. For example, if an index was built at sequence 900 while the backup only takes the journal up to 850, the index may contain offsets to records absent from the backup. Or if the snapshot is at sequence 1000 while the journal starts at 950, replay might apply events twice.

The backup manifest must describe the relationship:

- Snapshot sequence `C0`.
- Journal starting at `C0+1` (or per defined overlap/replay rules).
- Journal ending at `C1`.
- Index source watermark not exceeding `C1` and matching the generation.
- Backup consistency point is `C1`.

If the index is rebuildable, it can be omitted to avoid this dependency and rebuilt after restore.

## 13. Restore: using the manifest to reconstruct the read view

Restore should execute in a new target directory or staging directory. Do not overwrite live storage before data has been verified.

Sequence:

1. Read the backup manifest and verify its format version.
2. Verify the backup ID and parent chain if incremental.
3. Validate the file inventory, paths, sizes, and checksums.
4. Verify the key provider/key version can decrypt.
5. Restore the snapshot and journal segments in the exact sequence order.
6. Read the snapshot with a compatible parser and validate it.
7. Replay the journal up to the backup consistency point.
8. Rebuild or restore an index with a matching source watermark.
9. Run structural, content, and business validations.
10. Write a new storage manifest for the restored generation.
11. Force and publish the current pointer per the commit protocol.
12. Open writers only after the restored generation has been verified.

If restoring into the same storage root, keep the backup source immutable and create a new generation. If restoring to another machine, map paths, permissions, key access, and filesystem capabilities appropriately.

### 13.1. Do not restore runtime lock state

Before opening a writer:

- Stop or fence any old processes that could still write to storage.
- Acquire a new lock per the protocol.
- Establish a new lease/epoch.
- Verify no other writer is using the same storage root.
- Verify the current manifest after acquiring writer ownership.

Do not restore PID files or kernel lock ownership from a backup. A PID may already be reused by another process after a reboot; old lock state does not represent a live process.

### 13.2. Restoring an incremental chain

With incremental backups, restore in parent order:

~~~text
Full backup F
      |
      v
Incremental I1
      |
      v
Incremental I2
      |
      v
Incremental I3
      |
      v
Target committed sequence
~~~

Each incremental must have a parent ID, source generation, and sequence range. If `I2` is missing, do not connect `I1` directly to `I3` unless the format explicitly confirms `I3` is cumulative or has gap detection.

## 14. Testing backup and restore

A successful backup job does not prove restore succeeds. Only periodic restores uncover missing keys, outdated parsers, wrong manifests, journal gaps, or incorrect permissions.

| Test | Outcome to verify |
|---|---|
| Verify file inventory | Every required file exists with correct size and checksum. |
| Verify manifest | Generation, snapshot, and sequence ranges match. |
| Journal gap test | Restore rejects when a segment/sequence is missing. |
| Missing key test | Restore clearly reports unavailable key ID/version. |
| Old schema test | Reader/migration tool understands old backups. |
| Index omitted test | Index rebuild succeeds within RTO. |
| Crash during backup | Staging is not mistaken for a complete backup. |
| Crash after manifest publish | Backup catalog can recover idempotently. |
| Restore to empty root | Reconstructs a read view from an independent backup. |
| Restore to another host | Paths, permissions, codecs, and key access work. |
| Point-in-time restore | Stops at the exact requested committed sequence. |
| Application validation | Counts, invariants, and business checks pass. |

### 14.1. Measuring actual RTO

Record the duration of each step:

- Downloading/copying the backup.
- Verifying checksums.
- Restoring key access.
- Parsing the snapshot.
- Replaying the journal.
- Rebuilding the index.
- Validating and publishing.

If index rebuilding consumes 80% of RTO, backing up the index may be worthwhile. If copying the index makes the backup much larger while rebuilding takes only a few minutes, omitting the index may be more reasonable.

### 14.2. Restore drills

Run scheduled restore drills in an isolated environment. Use an independent backup, a key provider with realistic recovery permissions, and a compatible application/parser version. Do not test restore only on the same machine that still holds caches or source files.

## 15. Common mistakes

| Mistake | Consequence | Correct practice |
|---|---|---|
| Backing up only the snapshot | Loses transactions after the checkpoint. | Back up the journal up to the committed watermark. |
| Copying the journal up to EOF | May include incomplete transactions in the restore. | Use commit markers and committed sequences. |
| Copying individual files while the writer mutates them | Backup contains an inconsistent mix of generations. | Pin an immutable generation or quiesce/rotate. |
| Backing up the current pointer without manifest/file references | Read view cannot be reconstructed. | Back up the storage manifest and complete inventory. |
| Deleting old key versions after rotation | Older backups cannot be decrypted. | Retain key recovery across the retention horizon. |
| Storing plaintext master keys beside backups | Increases data exposure risk. | Use KMS/escrow and wrapped DEKs. |
| Backing up lock files as active locked state | Restore can get stuck or misread process state. | Acquire a new lock/lease on restore. |
| Omitting the index without measuring rebuild time | RTO exceeds targets. | Benchmark restore and decide whether to back up or rebuild. |
| Deleting a full backup while incrementals depend on it | Backup chain cannot be restored. | Manage parent/dependency chains. |
| Marking a backup complete before the final manifest | Restore sees artifacts missing files. | Publish the manifest/catalog last. |
| Verifying checksums only without test restores | Fails to catch missing parsers/keys/configs. | Run periodic restore drills. |

## 16. Backup scope checklist

- [ ] Inventoried files by role and source-of-truth vs. derived status.
- [ ] Identified the storage manifest and pinned generation.
- [ ] Have an explicit snapshot sequence/checkpoint.
- [ ] Have a committed watermark; never inferred from file size.
- [ ] Journal segments are contiguous from snapshot to consistency point.
- [ ] Commit markers/transaction metadata are backed up or embedded in the journal.
- [ ] Backup manifest lists paths, roles, sizes, checksums, and sequence ranges.
- [ ] Index is backed up or has a rebuild plan meeting RTO.
- [ ] Schema/container/codec versions and parser compatibility are preserved.
- [ ] Encryption key ID/version and KMS recovery path are verified.
- [ ] Key rotation history covers the backup retention period.
- [ ] Plaintext master keys are not backed up beside data.
- [ ] Runtime lock files are distinguished from encryption keys.
- [ ] Kernel lock/PID states are not restored; new locks/epochs are created.
- [ ] Required config, permissions/ACLs, and directory layout are identified.
- [ ] Temp/orphan/cache files are explicitly classified, not copied blindly.
- [ ] Online backups use immutable generations, journal rotation, or snapshot protocols.
- [ ] Backup manifest is published after all required files are verified.
- [ ] Incremental chains record parent IDs and sequence ranges.
- [ ] Copies exist outside the primary failure domain with appropriate retention.
- [ ] Restore drills test checksums, keys, schemas, journal replay, and business invariants.
- [ ] RPO/RTO are measured using realistic data.

## Conclusion

The backup scope of file persistence must be defined from a committed read view, not from an accidental list of files in a directory. The snapshot provides the base state; the journal/commit metadata advances state to the committed watermark; the storage manifest describes the generation and file references; and the backup manifest freezes the inventory, checksums, format versions, and consistency point. Indexes may be backed up to reduce RTO or rebuilt if the cost is proven acceptable.

If data is encrypted, the backup needs key IDs/versions and a recoverable KMS/escrow process, including older keys after rotation. Runtime file locks are not encryption keys and should not be restored as actively held lock states. Pin the generation, rotate/seal the journal, copy immutable files, verify, and publish the backup manifest last. Finally, measure RPO/RTO and rehearse restores from an independent backup; only when recovery succeeds with complete data, manifests, journals, schemas, configurations, and keys does a backup hold real operational value.
