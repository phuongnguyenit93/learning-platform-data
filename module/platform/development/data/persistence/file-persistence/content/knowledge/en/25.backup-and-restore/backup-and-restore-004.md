# Choosing Between Full and Incremental Backups

Backing up means creating a copy that can be used to recover data when files are deleted, corrupted, encrypted by ransomware, a device is lost, or a deployment corrupts the format. As a data store grows, copying everything each time can consume significant storage space and time. An incremental backup stores only changes since an earlier backup milestone, reducing the amount of data read and written. In return, recovery typically requires multiple components in the exact order.

A full backup creates an independent copy of the entire data scope at a consistent point in time. An incremental backup stores changes since the full or a previous incremental in the chain. A differential backup stores changes since the latest full backup; each differential tends to grow until the next full backup, but restore only requires the full and the latest differential.

No single strategy is best for every system. Selection must be based on data change rate, storage capacity, backup window, bandwidth, RPO, RTO, dependency chain complexity, and restore testing capability. Whichever approach is chosen, backups must represent a consistent state of the file store; copying files while they are being updated can produce an unrecoverable dataset.

## How do full, incremental, and differential differ?

Suppose we have data milestone `F0`, and data changes on days `D1`, `D2`, and `D3`:

~~~text
Full backup:
F0: [A B C D]

Incremental:
F0: [A B C D]
I1: [B changed, E new]
I2: [C changed]
I3: [D deleted, F new]

Differential:
F0: [A B C D]
D1: [B changed, E new]
D2: [B changed, C changed, E new]
D3: [B changed, C changed, D deleted, E new, F new]
~~~

| Backup type | Scope per run | Space per run | Components required to restore |
|---|---|---|---|
| Full | Entire state in scope | Largest | One full backup and its metadata |
| Incremental | Changes since the immediately preceding successful backup | Usually smallest | Base full and all necessary incrementals in order |
| Differential | Changes since the latest full | Grows until the next full | Base full and the selected differential |

### Full backup

Advantages:

- Can be restored independently if the backup is complete and consistent.
- Simple restore procedure with minimal reliance on prior copies.
- Easy to verify, copy elsewhere, and retain as a milestone.
- Limits the risk of losing a link in an incremental chain.

Costs:

- Reads and writes all data, including unchanged portions.
- Requires longer backup windows as the store grows.
- Consumes target storage space and bandwidth.
- Can generate heavy read load on devices serving the application.

Full backups are suitable as baselines, for smaller datasets, or when simple, fast restores outweigh storage costs.

### Incremental backup

An incremental backup records only changes since the most recent backup in the chain, whether that was a full or an earlier incremental.

Advantages:

- Time and storage per run are usually low.
- Reduces data read from the source and network transfer bandwidth.
- Can run frequently to reduce data loss between backup milestones.

Costs:

- Restore must apply the full backup followed sequentially by relevant incrementals.
- A missing or corrupted incremental can make subsequent milestones unrecoverable.
- The catalog must accurately manage parent/child links, sequences, and dependencies.
- Long chains increase restore duration and operational complexity.

Incrementals fit well when data changes little relative to total size, frequent backups are needed, and the system has reliable catalogs, chain verification, and restore drills.

### Differential backup

A differential backup stores all changes since the latest full backup. As more data changes over time, each differential can grow larger.

Advantages:

- Restore needs only the base full and the latest chosen differential.
- No need to apply every intermediate incremental.
- Often balances backup storage footprint against recovery simplicity.

Costs:

- Size increases over time after the full backup.
- Backups near the end of a cycle can approach full size.
- Requires scheduled new full backups to cap differential size.

Differentials are suitable when you want faster restores than long incremental chains and can accept growing daily backups.

## Example backup chain and restore

Suppose full `F100` was created at sequence 1000. Afterward:

| Backup | Source milestone | Contents |
|---|---:|---|
| F100 | 1000 | Full snapshot at sequence 1000 |
| I101 | 1050 | Changes from 1000 to 1050 |
| I102 | 1100 | Changes from 1050 to 1100 |
| I103 | 1180 | Changes from 1100 to 1180 |

To restore to sequence 1180, you must:

1. Verify and restore `F100`.
2. Verify `I101` has parent `F100` and apply it.
3. Verify `I102` has parent `I101` and apply it.
4. Verify `I103` has parent `I102` and apply it.
5. Check the manifest, checksums, sequence, and final invariants.

If `I102` is missing, do not skip it and apply `I103` as if the chain were contiguous. `I103` may contain only changes from 1100 to 1180 and depend on the state at 1100. Either locate another backup or restore to the latest milestone with a complete chain.

With differentials, if you have `F100`, `D101` at 1050, `D102` at 1100, and `D103` at 1180, restoring to 1180 requires only `F100` and `D103`, because `D103` already contains all differences relative to `F100`.

## Choosing a strategy based on RPO and RTO

Two recovery objectives must be defined first:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, usually measured in time or sequence.
- **RTO (Recovery Time Objective):** maximum time to return the service to serving state.

Backups do not replace durable logs or replication if RPO must be near zero. For instance, a nightly full backup may only achieve a 24-hour RPO unless incremental/log backups run between fulls.

| Requirement | Usually suitable strategy |
|---|---|
| Small store, restore must be simple | Frequent fulls |
| Large store, low change rate, short backup window | Periodic full + frequent incrementals |
| Restore needs few steps, moderate storage | Periodic full + differentials |
| Very low RPO | Base full + frequent incremental/log backups or replication |
| Very low RTO | Recent full/synthetic full, ready snapshots, parallel restore, and frequent testing |
| Many historical milestones to keep | Incrementals with chain-aware catalog/retention or independent snapshots |

Do not choose incrementals solely because backup files are small. Measure actual restore duration, including downloading backups, decrypting, decompressing, verifying checksums, applying logs, and starting the application.

## Estimating storage space and duration

Let:

- `S` be the total size of data in backup scope.
- `r` be the average fraction of bytes changing per cycle.
- `N` be the number of cycles between two fulls.
- `C` be metadata/catalog size.

Simple estimates:

~~~text
Full each run                ≈ S + metadata
Incremental per cycle        ≈ r × S + metadata
Total incrementals per cycle ≈ N × r × S + metadata
Differential on day k        ≈ cumulative change ratio up to day k × S
~~~

These are only estimates. File-level incrementals may have to copy an entire file if just a small part changes; block-level incrementals save space but need block maps, digests, and file reconstruction. Compression and deduplication make actual stored size differ from logical bytes.

Approximate backup duration:

~~~text
backup time ≈ bytes read / source read throughput
           + bytes transferred / network throughput
           + bytes written / destination throughput
           + hashing, compression and encryption time
~~~

Phases can overlap if the pipeline is designed accordingly. When benchmarking, measure each phase individually as well as end-to-end duration.

## Choosing incremental granularity: file, block, or record

Incremental backups can detect changes at multiple levels:

| Level | How changes are detected | Characteristics |
|---|---|---|
| File-level | Size, `mtime`, file ID, or whole-file digest | Simple, but a one-byte change can force copying the entire file |
| Block-level | Comparing checksums/hashes per block | Saves space when large files change partially; requires block maps |
| Record/event-level | Based on sequence or journal | Closest to logical changes; depends on complete logs and format |
| Filesystem snapshot | Using volume or filesystem snapshots/clones | Can be fast, but depends on provider and semantics |

`mtime` and size are only change-detection hints, not proof of identical contents. Timestamps can have low resolution, be preserved on copy, or be altered. When correctness matters, verify via digests or generations/sequences.

For append-only logs, incremental backups by closed segments are natural: each backup records new segment IDs and sequence ranges since the checkpoint. For large mutable files, block-level incrementals reduce footprint but require block-mapping manifests and accurate reconstruction.

## Creating consistent backups from an active file store

Copying mutating files individually does not create a consistent snapshot. For example:

- Copy the index at time `T1`.
- Writer commits a new record and updates the manifest at `T2`.
- Copy the log at `T3`.

The backup may contain an old index with a new log, or a manifest pointing to an uncopied file. Each file may be readable, yet the store as a whole is mismatched.

Ways to obtain a consistent read view:

### Immutable generation backups

If the store uses immutable generations and `CURRENT` points to a committed generation, pin that generation. The backup reads the manifest and all dependencies of that generation. The writer can create a new generation while the backup reads the pinned generation.

### Locked or barrier snapshots

Pause the writer, finalize sequence/manifest, flush and force required data, then create a snapshot. Once the snapshot is pinned, the writer can resume. The pause window must be measured and bounded.

### Filesystem/volume snapshots

Use consistent filesystem or volume snapshots if supported by the platform. You must verify whether the snapshot provides application consistency or only crash consistency. A crash-consistent snapshot can be equivalent to an abrupt power loss and still require WAL recovery on restore.

### Base snapshot plus change log

Capture state at sequence `S`, then back up logs from `S` onward. The manifest must record `S` precisely, along with log start/end sequences and dependencies. Restore the snapshot and replay the log to the desired point.

Do not call a copy of an active file a consistent backup without a snapshot, lock, or generation-pinning protocol.

## Manifest per backup

Each backup should have its own manifest to specify what it contains and which components are needed to restore:

| Field | Purpose |
|---|---|
| `backupId` | Unique ID |
| `backupType` | `FULL`, `INCREMENTAL`, `DIFFERENTIAL`, or `SYNTHETIC_FULL` |
| `storeId` | Source identifier |
| `sourceGeneration` | Pinned source generation |
| `sourceSchemaVersion` | Data format/schema |
| `baseBackupId` | Base full or root backup |
| `parentBackupId` | Immediately preceding backup if incremental |
| `startSequence` / `endSequence` | Log or event range |
| `createdAt` | Creation timestamp |
| `files` / `blocks` | Payload list and digests |
| `compression` / `encryption` | How to decode contents |
| `manifestDigest` | Manifest digest |
| `status` | `BUILDING`, `VERIFIED`, `PUBLISHED`, or `FAILED` |

An incremental manifest must identify its parent accurately. Do not rely on filenames or dates to infer ordering. A backup with the same store ID but a different source generation may not apply to the current chain.

The manifest must be written and verified before marking the backup `VERIFIED`. If using signatures or HMACs, key IDs and versions must be in metadata so recovery can locate the right key.

## Full backup creation workflow

1. Select a consistent source generation/snapshot.
2. Pin the generation or establish a barrier/sequence.
3. Create a backup ID and a manifest in `BUILDING` state.
4. Read files/blocks per the source manifest.
5. Compute digests, compress, and encrypt per policy.
6. Write payloads to a staging directory at the destination.
7. Force payloads and required metadata.
8. Read back or verify digests after writing.
9. Finalize the manifest with file list, sizes, digests, and checkpoint.
10. Force the manifest and publish the backup directory via atomic rename/marker if supported by the provider.
11. Mark the backup `VERIFIED`/`PUBLISHED` and record a receipt.
12. Release the source pin once the backup completes and is recorded in the catalog.

If a crash occurs before publication, the backup stays in staging and must not be restored as complete. On restart, it can resume if the manifest, source snapshot, and already-written payloads verify; otherwise, mark `FAILED` and recreate per policy.

## Incremental backup creation workflow

For log/segment-based incrementals:

1. Read the catalog and find the latest `VERIFIED` backup.
2. Verify the parent backup and final checkpoint.
3. Pin the current source generation.
4. Set the start sequence immediately after the parent's end sequence.
5. Select all contiguous segments/events up to the new end sequence.
6. Verify there are no gaps, duplicates, or uncommitted segments.
7. Copy/hash/compress/encrypt the new segments.
8. Write the manifest referencing the parent and sequence range.
9. Force, verify payloads, and publish the backup.
10. Update the catalog checkpoint only after the backup is `VERIFIED`.

If a new segment exists but is uncommitted, omit it from the incremental. If a parent backup is corrupted or deleted, child incrementals are no longer independently restorable; create a new full or recover a valid parent.

## Java example: copying an immutable file and verifying SHA-256

The following example illustrates copying a file belonging to an immutable generation into a backup staging directory, computing the source digest during copying, and reading back the destination to verify. This function does not create a snapshot itself; the caller must pin the generation and validate the manifest before calling.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record CopyResult(long bytes, String sha256) {}

final class BackupFileCopier {
    static CopyResult copyAndVerify(
            Path immutableSource,
            Path stagingDestination,
            long expectedSourceBytes,
            byte[] expectedSourceSha256)
            throws IOException, NoSuchAlgorithmException {

        if (expectedSourceBytes < 0 || expectedSourceSha256 == null
                || expectedSourceSha256.length != 32) {
            throw new IllegalArgumentException(
                "Invalid expected size/digest");
        }

        MessageDigest sourceDigest = MessageDigest.getInstance("SHA-256");
        MessageDigest targetDigest = MessageDigest.getInstance("SHA-256");
        long total = 0;
        byte[] buffer = new byte[128 * 1024];

        try (InputStream in = Files.newInputStream(immutableSource);
             FileChannel out = FileChannel.open(
                 stagingDestination,
                 StandardOpenOption.CREATE_NEW,
                 StandardOpenOption.WRITE)) {
            for (int count; (count = in.read(buffer)) != -1;) {
                sourceDigest.update(buffer, 0, count);
                ByteBuffer bytes = ByteBuffer.wrap(buffer, 0, count);
                while (bytes.hasRemaining()) {
                    out.write(bytes);
                }
                total = Math.addExact(total, count);
            }
            out.force(true);
        } catch (ArithmeticException overflow) {
            throw new IOException("File too large", overflow);
        }

        // Re-read destination to verify content after writing.
        try (InputStream in = Files.newInputStream(stagingDestination)) {
            for (int count; (count = in.read(buffer)) != -1;) {
                targetDigest.update(buffer, 0, count);
            }
        }

        byte[] expected = sourceDigest.digest();
        byte[] actual = targetDigest.digest();
        if (total != expectedSourceBytes
                || !MessageDigest.isEqual(expectedSourceSha256, expected)) {
            throw new IOException("Source does not match trusted manifest digest");
        }
        if (!MessageDigest.isEqual(expected, actual)) {
            throw new IOException("Backup digest does not match source");
        }

        return new CopyResult(total, HexFormat.of().formatHex(actual));
    }
}
~~~

This example covers content copying and verification, not a complete backup transaction. `expectedSourceSha256` and `expectedSourceBytes` must come from an independently authenticated source manifest. The example calls `force(true)` on the `FileChannel` to sync file content and metadata; this operation does not automatically sync the directory entry containing the filename. Before publishing the backup, sync directory metadata per the platform's durability contract. The destination must reside in a service-managed staging area and must not already exist. Only after all files succeed should the manifest be created and the backup published.

Do not use this method for a mutable source actively modified by a writer. If the source can change during copying, the source digest describes only the byte sequence observed by the reader, not proof of a consistent generation.

## Restore: ordering matters more than copy speed

Restore should occur in a dedicated staging directory without directly overwriting the live serving store:

1. Select the backup ID and target sequence to restore.
2. Read the manifest and authenticate its signature/checksum.
3. Verify store ID, schema version, and parent chain.
4. Verify all payloads are present and digests match.
5. Decrypt/decompress into staging.
6. Restore the full baseline.
7. Apply differentials or incrementals in exact dependency order.
8. Replay WAL/logs if the target requires a sequence newer than the backup.
9. Rebuild indexes if required by the format.
10. Check record counts, checksums, sequences, and cross-file invariants.
11. Run test recovery in staging or open read-only to verify.
12. Publish the restored generation via manifest/`CURRENT` using an atomic, durable protocol.
13. Enable read-write access only after consistency and writer ownership are verified.

If restore fails at any step, retain staging and diagnostic logs; the live store remains protected. Do not delete or overwrite `CURRENT` until the restored generation is complete and verified.

## RPO, RTO, and chain selection

A long incremental chain reduces daily backup space, but increases restore steps and the probability of a missing link. Chains can be bounded with periodic fulls or synthetic fulls:

- Weekly full + daily incrementals.
- Monthly full + daily differentials.
- Periodic full + continuous segment/sequence incrementals.
- Synthetic fulls built from a base full and incrementals without re-reading the entire production source, if supported by the backup repository.

A synthetic full still requires a new manifest, digests, dependency checks, and restore testing. It does not automatically become independent merely by being labeled `FULL`.

Choose the cycle by measuring:

- Total backup storage across the retention window.
- Creation duration for full/incremental/differential backups.
- Restore duration of each chain to the latest and historical points.
- Failure/loss probability of any link in the chain.
- Network and I/O contention with production workloads.
- Post-restore verification duration.

If RTO is tight, create new fulls more frequently or materialize synthetic fulls to shorten chains. If RPO is tight, increase incremental/log backup frequency and verify publication before advancing checkpoints.

## Retention and deleting old backups

Do not delete a full backup simply because it expired if incrementals still depend on it. When removing a node in the backup graph:

1. List all child backups and dependencies.
2. Determine which chains still require that node.
3. Create a replacement full/synthetic full if needed.
4. Verify the new backup and test restore.
5. Only then delete the old parent per retention.

Retention must consider historical backups, legal holds, audit requirements, and recoverability. The catalog must prevent deleting a parent still referenced by a valid chain.

## Protecting backups from corruption and ransomware

Backups should be isolated from the primary application's write permissions:

- Use a separate account or credentials for the backup repository.
- Restrict delete/overwrite permissions; enable object lock/immutability if supported by the platform.
- Keep at least one copy offline or in a different administrative domain.
- Encrypt in transit and at rest; manage keys separately from backup data.
- Authenticate manifests with HMAC/signatures if protection against deliberate tampering is needed.
- Run periodic digest checks and restore tests.
- Monitor backup failures, sequence gaps, and time since the last successful backup.

The 3-2-1-1-0 model is commonly used as guidance: multiple copies, across multiple media types, one offsite, one offline/immutable, and zero unchecked errors via verification/restore tests. What matters is that copies are sufficiently independent; three directories on the same volume are not three copies against volume loss.

## Backup encryption and key management

If backups are encrypted, the manifest should record the algorithm, key ID, version, and required nonce/format information; never store secret keys directly in the manifest. Keys must have separate backup/escrow procedures, access controls, and recovery drills.

A backup with valid checksums but a missing decryption key is unusable. Restore tests must include fetching keys via the actual operational procedure, decrypting, decompressing, and validating data.

Never reuse nonces in ways that violate encryption algorithm requirements. If encrypting per block, each block needs a nonce/tag and associated data bound to store ID, backup ID, file ID, block index, and generation to prevent block swapping across backups.

## Testing backup and restore

Minimum test cases:

1. A full backup is created, verified, and independently restored.
2. A complete incremental chain restores accurately up to the end sequence.
3. A middle incremental is missing; restore must halt and report an incomplete chain.
4. A differential restore uses the correct base full and latest differential.
5. Manifest parent ID is wrong; payload is not applied.
6. A payload has a single byte altered; digest mismatches and backup is not `VERIFIED`.
7. A backup is truncated or missing a file; restore refuses publication.
8. Crash mid-copy; staging is not treated as a complete backup.
9. Crash after payload force but before manifest publish; restart can verify/resume or discard staging.
10. Source changes during backup; pinning/version protocol detects and rejects the inconsistent snapshot.
11. Decryption key is missing or wrong; restore errors before publication.
12. Restore to a different `FileStore`; verify atomic publication and durability policy.
13. After restore, launch a new process and verify indexes, logs, record counts, and invariants.
14. Retention tries to delete a parent; catalog blocks deletion while children depend on it.
15. Restore drill measures end-to-end duration against RTO.

A backup is marked `VERIFIED` only once both contents and metadata pass policy checks. Better yet, periodically restore into an isolated environment, start the application, and run representative queries/consistency checks.

## Metrics and alerts

Monitor:

- Timestamp of the last successful full/incremental/differential backup.
- Backup age and sequence gaps.
- Bytes read, transferred, written, and compression ratio.
- Backup, verification, and restore durations.
- Current incremental chain length.
- Counts of backups in `BUILDING`, `FAILED`, `VERIFIED`, and `PUBLISHED` states.
- Manifest/payload mismatches.
- Repository capacity and retention backlog.
- Whether encryption keys remain available.
- Restore drill outcomes and actual RPO/RTO.

Alert when backups are overdue, chains break, parents approach retention deletion, repositories near capacity, digests mismatch, or restore drills exceed RTO. A dashboard showing only green job statuses is insufficient proof that backups are usable.

## Selection and operational workflow

1. **Define RPO/RTO:** determine maximum data loss and recovery time per data class.
2. **Measure change rate:** track bytes/records/segments changing per hour/day.
3. **Choose granularity:** file, block, record, or log segment.
4. **Choose baseline:** periodic fulls; decide between differentials or incrementals.
5. **Design chains:** parent manifests, sequence ranges, digests, and retention dependencies.
6. **Take consistent snapshots:** pin generations or use verified barriers/snapshots.
7. **Publish safely:** staging, force, verify, and manifest commit.
8. **Verify chains:** detect gaps, parent mismatches, and unverified backups.
9. **Restore drills:** test restoring a full, the latest chain, and a historical point.
10. **Adjust schedule:** tune based on capacity, backup/restore time, and SLOs.

## Conclusion

Full backups are simple to restore but expensive in space and I/O; incrementals save resources per run but require unbroken parent chains; differentials sit in between, needing only the base full and latest differential to restore. Choose according to RPO, RTO, change rate, backup window, storage capacity, and restore drill results. Most importantly, create backups from consistent generations/snapshots, record dependencies and sequences explicitly in manifests, and force and verify payloads before publication. Only treat a backup as trustworthy after verifying the chain, decryption keys, and end-to-end restorability.
