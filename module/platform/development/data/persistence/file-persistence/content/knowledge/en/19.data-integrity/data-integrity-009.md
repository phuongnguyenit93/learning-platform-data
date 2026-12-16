# Periodic Verification of Rarely Read Data

A file can sit untouched for months without a single error appearing in application logs. That does not prove its bytes remain intact. Rarely accessed data can silently accumulate faults such as bit rot, bad sectors, memory or device errors during writes, metadata corruption, or backups that were already corrupted beforehand. Because reads arrive infrequently, these faults may only surface when a user actually needs the data.

**Periodic verification (scrubbing)** is the proactive process of re-reading stored data, checking checksums/hashes and structure, and comparing against a trustworthy integrity source. The goal is to detect corruption before data becomes unrecoverable, while identifying good copies for repair whenever possible.

Scrubbing is more than running a hash command across an entire directory. A sound process must know which data to verify, at which boundary to verify it, how to avoid contention with writers, how to store results, how to handle mismatches, and how to throttle I/O so normal operations are unaffected.

## Why Does Rarely Read Data Still Need Verification?

When an application writes a file successfully, the data may pass through OS caches, storage controllers, and multiple intermediate layers. Faults can appear later when bytes are read back. Common causes:

- **Bit rot or media degradation:** bits flip or become unreadable over long periods.
- **Bad sectors or blocks:** the storage device fails to read a region.
- **Bus or transfer errors:** data changes between host, controller, and device.
- **Firmware or driver bugs:** the device reports completion while actual stored contents are wrong.
- **Software bugs:** writing at wrong offsets, truncating files, mis-serializing, or writing the wrong generation.
- **Metadata drift:** size, offsets, manifest, or index no longer match actual contents.
- **Corrupted backups:** copies created from already-faulty data or corrupted during retention.

Frequent reads help uncover faults sooner, yet do not guarantee every byte is read. Cold archives, old images, closed log segments, or backups may remain unaccessed for long spans.

Scrubbing establishes a controlled reading schedule so every critical data region is verified within a target interval.

## What Does Scrubbing Check?

A verification pass can involve multiple layers. Checksums should not be treated as the sole check.

| Verification Layer | Scope | Example Faults Detected |
|---|---|---|
| File metadata | File existence, size, file type, generation | Missing or truncated file |
| Whole-file digest | Hash of all bytes in the file | Content differs from stored digest |
| Record/frame checksum | CRC or checksum per record | A single frame was altered |
| Structural validation | Magic, version, length, offset, record boundaries | Invalid length, truncated frame |
| Semantic validation | IDs, sequences, versions, state transitions | Duplicate ID, decreasing sequence |
| Cross-file invariants | Relationships across log, index, manifest, snapshot | Index points to wrong record, checkpoint ahead of log |
| Replica comparison | Comparing independent copies | One replica has diverging content |

For example, a whole-file digest detects that a file differs from its recorded copy, yet cannot explain which byte failed. Per-record CRCs pinpoint the corrupted frame. Structural validation checks whether the file can still be parsed. Cross-file validation catches cases where individual files are valid on their own yet do not belong to the same generation.

## Checksums, Hashes, and MACs

Choose algorithms by goal:

| Mechanism | Purpose | Characteristics |
|---|---|---|
| CRC32C | Detect accidental byte errors | Fast, suits records/blocks; does not resist intentional tampering |
| SHA-256 | Verify content by digest | Resistant to intentional collisions; suits manifests and file digests |
| HMAC-SHA-256 | Authenticate data with a secret key | Detects edits when attackers lack the key |
| Digital signature | Verify origin and integrity via public key | Suits manifests distributed or backed up across trust boundaries |

CRC32C is typically suited for checking log frames because it is fast and catches random errors. SHA-256 suits whole-file or manifest digests. If protection against attackers modifying both data and checksums is needed, unkeyed checksums/hashes are insufficient; use HMACs or digital signatures.

Checksums only detect discrepancies against expected values. They neither repair data nor prove the expected value itself is genuine. If both the data file and its checksum file are modified together, comparison may still succeed. Integrity metadata therefore needs protection via access controls, independent copies, signatures, or an appropriate trust root.

### Where Should Digests Be Stored?

Digests may live in:

- Record or block headers.
- Generation manifests.
- A dedicated integrity catalog.
- Signed backup metadata or inventory.
- A Merkle tree root stored in a trusted location.

Never keep the only checksum right next to the payload inside the same file if bugs or mis-writes could alter both undetected. Even when a format has per-record checksums, maintain an independent manifest/checkpoint to verify identity and generation.

## Verification Boundaries: Whole File, Record, or Block

### Whole-File Digest

Sequentially read the entire file and compute SHA-256. This is simple and works well for moderately sized files and immutable archives. It catches any single-byte change, though on mismatch it tells you only that the whole file failed; additional tools are needed to localize the fault.

### Per-Record Checksum

Each record carries its own length, metadata, and checksum. The scrubber parses sequentially, checks each record, and logs any faulty offset. This suits append-only logs or files holding many independent records.

### Block/Chunk Checksums

Split files into fixed-size blocks or a chunk index. Each block has its own digest, allowing targeted re-verification, fetching individual blocks from replicas, and bounded memory usage. Block size is a trade-off: small blocks increase metadata and I/O overhead; large blocks reduce metadata yet enlarge the region requiring re-reading or repair.

### Merkle Trees

For large or distributed datasets, a Merkle tree combines block digests into hierarchical hash layers. The root digest represents the entire dataset. When a branch mismatches, traversal narrows down to the faulty block without re-comparing every block across replicas.

~~~text
                    Root H
                   /      \
               H(0..3)   H(4..7)
               /   \      /   \
             H01   H23  H45   H67
             / \   / \  / \   / \
            B0 B1 B2 B3 B4 B5 B6 B7
~~~

Merkle trees identify faulty branches and verify blocks fetched from other sources, yet the root hash must still be stored or authenticated via a trusted source.

## Building an Integrity Catalog

The scrubber needs to know which files belong to the store, which files need checking, and what expected digests apply. A catalog may store:

| Field | Meaning |
|---|---|
| `storeId` | Store identifier |
| `generationId` | Generation owning the file |
| `relativePath` | Relative path beneath storage root |
| `fileSize` | Expected size |
| `digestAlgorithm` | Digest algorithm |
| `digest` | Expected digest |
| `recordCount` | Record count if applicable |
| `lastSequence` | Final sequence if the file is a log |
| `createdAt` | Creation time for diagnostics |
| `lastVerifiedAt` | Most recent successful scrub |
| `lastVerifiedDigest` | Actual digest from most recent run |
| `verificationStatus` | `VERIFIED`, `MISMATCH`, `UNREADABLE`, or `PENDING` |

The catalog must bind to generation and store identity. Never reuse an old file's digest for a new file merely because they share a filename. A file replaced by a new generation needs a new catalog entry.

If the catalog itself is file-backed, it requires checksums, versioning, backups, and safe update protocols. Never let an untrusted catalog decide which files count as valid. Store the catalog's root digest inside a signed manifest or independently protected metadata.

## Deciding What to Scrub First

Not every file carries the same risk or verification cost. Prioritization can consider:

- Time elapsed since the last successful verification.
- Time elapsed since the last read.
- Data criticality.
- Size and read throughput.
- Number of remaining independent copies.
- Fault history of the device, directory, or generation.
- Media age and storage duration.
- Retention, backup, and recovery SLAs.

A practical policy prioritizes critical data not read for a long time, backups nearing verification deadlines, or generations with few surviving replicas. Files recently read and fully verified may be deferred to the next cycle depending on policy.

### Data Age and Last Read Time

Rarely read data carries higher risk of undetected silent faults. A catalog may track `lastReadAt` and `lastVerifiedAt`, though the two differ fundamentally:

- `lastReadAt` shows only that the application read from the file; it does not prove every byte was read or checksums were verified.
- `lastVerifiedAt` updates only after the entire verification scope completes with matching digests.

If a query reads only headers or a few records, do not update `lastVerifiedAt` for the whole file.

### Full Sweeps vs. Sampling

- **Full sweep:** reads every byte or every record in scope. This provides complete verification.
- **Sampling:** reads selected blocks/records. This lowers I/O and catches widespread corruption, yet cannot prove unread portions remain intact.
- **Read-on-access:** verifies when files/records are accessed. This leverages real traffic, yet cold data may never get checked.

Sampling should supplement or prioritize ahead of full sweeps rather than marking an entire file `VERIFIED` after checking a sample. Statuses must distinguish `SAMPLED_OK` from `FULLY_VERIFIED`.

## Resource-Bounded Scrub Scheduling

Scrubbing generates substantial read I/O. Running alongside primary workloads can increase latency, cause I/O contention, overheat devices, or slow request processing.

A good scheduler should:

1. Divide data into manageable files, segments, or blocks.
2. Select due scopes based on age, risk, and last verification time.
3. Enforce limits on bytes/sec, worker count, and open files.
4. Run at low priority or during off-peak load windows.
5. Throttle or pause when primary latency or I/O crosses thresholds.
6. Prevent two scrub jobs from scanning the same generation simultaneously.
7. Persist progress checkpoints so restarts do not start over from scratch.
8. Add jitter so multiple nodes do not scrub all backups in lockstep.

For instance, a worker might cap throughput at 20 MiB/s and at most two concurrent files. Exact numbers are illustrative; measure on real hardware and workloads.

### Preventing Starvation

If the scrubber always prioritizes newly written or small files, large archives can starve indefinitely. Use time since last verification, hard deadlines, or weighted fair queuing to ensure every region is scrubbed within the target cycle.

A schedule can combine:

- Risk-based priority to check critical data early.
- Aging to boost priority as files wait longer.
- Byte quotas so large files keep making progress.
- Deadlines to alert whenever a generation misses its scrub SLA.

## Scrubbing Immutable Files vs. Actively Updated Files

Checking a file while a writer modifies it can produce false failures. The scrubber may read the first half before an update and the second half after, matching neither old nor new digests.

Strategies:

### Scrub Immutable Generations

If data is written into a new generation and published via manifest, published generations stay immutable. The scrubber pins a generation and reads it while writers build the next generation. This is the cleanest way to obtain a stable view.

### Use Read Locks per Protocol

For mutable files, the scrubber can acquire a shared lock if both writer and scrubber obey the same lock protocol. Shared `FileLock` is advisory; it does not block processes ignoring locks. Some `FileStore` implementations may not support shared locks.

### Check Version/Checkpoint Before and After

The scrubber reads generation/version before scanning and re-reads it afterward. If the version changed, discard the result and retry against a stable version. Comparing `mtime`/`size` alone is insufficient because files can be modified at identical size or suffer coarse timestamp resolution.

Never mark a catalog entry `VERIFIED` if the file might have changed during the scan. Without a stable snapshot, lock, or version, record `INCONCLUSIVE` and reschedule.

## Java Example: Verifying SHA-256 of an Immutable File

The following example streams a file using a fixed buffer without loading the whole file into RAM. It compares actual size and digest against expected values from a verified manifest/catalog.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

record FileVerification(
    boolean sizeMatches,
    boolean digestMatches,
    long bytesRead,
    byte[] actualDigest
) {
    boolean verified() {
        return sizeMatches && digestMatches;
    }
}

final class FileScrubber {
    private static final int BUFFER_SIZE = 64 * 1024;

    private FileScrubber() {}

    static FileVerification verifySha256(
            Path immutableFile,
            long expectedSize,
            byte[] expectedDigest)
            throws IOException, NoSuchAlgorithmException {

        if (expectedSize < 0 || expectedDigest == null
                || expectedDigest.length != 32) {
            throw new IllegalArgumentException(
                "Invalid expected size/digest");
        }

        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        long bytesRead = 0;
        byte[] buffer = new byte[BUFFER_SIZE];

        try (InputStream raw = Files.newInputStream(immutableFile);
             DigestInputStream in = new DigestInputStream(raw, digest)) {
            for (int count; (count = in.read(buffer)) != -1;) {
                bytesRead = Math.addExact(bytesRead, count);
            }
        } catch (ArithmeticException overflow) {
            throw new IOException("File size exceeds long limit", overflow);
        }

        byte[] actualDigest = digest.digest();
        boolean sizeMatches = bytesRead == expectedSize;
        boolean digestMatches =
            MessageDigest.isEqual(actualDigest, expectedDigest);

        return new FileVerification(
            sizeMatches, digestMatches, bytesRead, actualDigest);
    }
}
~~~

This example requires the file to stay immutable throughout reading. If writers can modify the file concurrently, pin a generation or apply a lock/version protocol before calling it. The expected digest must originate from an authenticated manifest/catalog; never compute a fresh digest from the suspect file and overwrite the expected digest.

`MessageDigest.isEqual` compares digest byte arrays. Returning `verified()` confirms only that size and SHA-256 match expected values; it does not verify schema, framing, record counts, or business invariants.

## Java Example: Checking Records with CRC32C

In framed log files, each frame can hold a payload and CRC32C. Readers must validate length before allocating, read exact byte counts, compute CRC over the specified scope, and compare against the stored frame CRC.

Pseudocode:

~~~text
offset = 0
while offset < fileSize:
    read fixed header
    validate magic, version and bounded payloadLength
    read exactly payloadLength bytes
    read stored CRC32C

    crc = CRC32C(header fields + payload)
    if crc != stored CRC32C:
        report CORRUPT_RECORD(offset)
        stop this segment

    validate record sequence and schema
    offset += completeFrameLength
~~~

The CRC must cover the exact same byte set on write and read. Exclude the CRC field itself from the CRC input. Classify a truncated final record as `TRUNCATED_TAIL` and mid-file failures as `CORRUPT_MIDDLE`. Both situations have different recovery policies.

## Validating the Catalog and Manifest

The scrubber must validate metadata before trusting digests:

- Does the manifest match the expected `storeId` and `generationId`?
- Is the format version supported?
- Does the file list contain duplicates or paths escaping the storage root?
- Are file sizes and digest algorithms valid?
- Does the manifest checksum/HMAC/signature verify?
- Does the checkpoint lie within the designated log generation?
- Does each file entry belong to the generation rather than being a symlink outside the root?

If the manifest is corrupted, never recompute new digests from surviving files and mark the store `VERIFIED`. Doing so merely records current bytes rather than proving committed state.

For catalog-supplied paths, normalize paths and confirm containment within the storage root. When policy forbids symlinks, read attributes with `NOFOLLOW_LINKS` and reject symbolic links. Protect against time-of-check/time-of-use races if an actor could swap paths between checking and opening.

## Cross-File Integrity

Individual files can pass their own checksums yet fail to represent the same consistent state. Examples:

- A generation-12 index points into a generation-11 log.
- The manifest records checkpoint sequence 900 while the snapshot reaches only 890.
- Two account files pass checksums, yet half of a transfer transaction is missing.
- The catalog lists a file missing from the generation or omits a segment.

Therefore, scrubbers should verify:

1. `storeId` and generation match across manifest, snapshot, index, and log.
2. Checkpoint sequence/offset is valid and falls on a record boundary.
3. Index offsets point to records with matching entity ID, version, and sequence.
4. Record sequences increase according to log rules.
5. Tombstones and entity states are not resurrected by stale events.
6. Key business invariants hold.

Not all invariants can be checked quickly. Split checks into frequent structural checks and scheduled deep semantic checks. Reports must specify the exact checked scope.

## Classifying Scrub Outcomes

Do not return only a boolean `ok`. Clear status values help the system decide whether to re-read, quarantine, or recover:

| Status | Meaning | Action |
|---|---|---|
| `VERIFIED` | Entire checked scope matched | Update `lastVerifiedAt` |
| `SAMPLED_OK` | Checked sample matched; not a full scan | Keep full-scrub schedule |
| `MISMATCH` | Digest/checksum failed to match | Quarantine scope; do not overwrite expected digest |
| `UNREADABLE` | I/O error or unreadable media | Bounded retry; check replicas |
| `STRUCTURE_INVALID` | Invalid frame/schema/offset | Stop parsing at safe boundary |
| `INCONCLUSIVE` | File changed mid-scan or unstable view | Pin generation/lock and retry |
| `REPAIRED` | Replaced with good copy and re-verified | Record repair provenance |
| `UNRECOVERABLE` | No trustworthy source left to recover | Hold read-only/unavailable per scope |

Each outcome should log file ID, generation, byte range, timestamp, algorithm, expected digest ID, actual digest, worker/version, I/O errors, and next action. Never overwrite a `MISMATCH` status with `VERIFIED` solely because a retry read happened to succeed; retain incident history.

## Handling Mismatches: Detection Differs from Repair

The scrubber must not patch bytes immediately when a checksum fails. First preserve evidence and locate a good source:

1. Stop using the suspect copy for mutating operations.
2. Record generation, offset, expected/actual digests, and read errors.
3. Preserve the suspect copy for investigation; never overwrite expected digests.
4. Locate an independent replica or backup sharing the same generation/checkpoint.
5. Verify the replacement copy via manifest, digests, and invariants.
6. Stage the repaired copy in a temp file or new generation.
7. Force and verify the staged copy.
8. Publish via safe protocol.
9. Re-read the published copy and perform final verification.
10. Store repair provenance and recovery source metadata.

When multiple replicas exist, do not blindly pick a majority if replicas are not independent or may have ingested the same corrupted write. Compare generations, transaction IDs, sequences, and copy lineage. An older valid backup may be missing newer updates; replay verified log segments past its checkpoint.

If no trustworthy copy exists, you cannot guess right bytes from a checksum. Transition the affected scope to read-only/unavailable per policy and require recovery from another backup.

## Recovering a Single Block or Record

If a file uses chunk checksums or a Merkle tree, a single block can be repaired:

- Identify block ID and offset.
- Locate a copy sharing the same generation and logical content.
- Verify the source block's digest.
- Write the replacement block into a temp file/generation.
- Update metadata/checksum tree within the same transaction.
- Publish the new generation.

Never overwrite blocks in place while readers or other scrubbers may be accessing the file. If a format supports in-place repair, it requires journaling/locking and crash-recovery guarantees equivalent to primary updates.

For append-only logs, if the final frame is truncated while all earlier frames pass, the tail can be truncated on a maintenance copy/generation after preserving evidence. If a checksum fails mid-log, do not skip that frame and replay later frames since subsequent events may depend on the missing record.

## Scheduling Verification for Archives and Backups

Backups also require scrubbing. A successful file copy does not prove its contents remain readable or restorable.

Backup policies should include:

- Digest at backup creation and digest after storage.
- Periodic full or block-level verification.
- Restore tests in an isolated environment.
- Reconciling manifests, file counts, sizes, and generations.
- Retaining multiple independent copies.
- Verifying both catalog metadata and required decryption keys.

A backup with a valid hash can still be unrestorable without decryption keys or compatible schema readers. Thus restore testing is a distinct verification layer from byte scrubbing.

For very large archives, scrubbing can span blocks across multiple days while tracking coverage and deadlines. Dashboards should show percent of bytes/records checked, age of the oldest unchecked region, and unresolved mismatches.

## Security and Access Control

Scrubbers typically hold broad read access across the store. Apply least privilege:

- Read only generations/files listed by a valid catalog.
- Deny scrub workers write access to data paths; write results to a separate catalog/report via controlled APIs.
- Reject symlinks escaping the storage root unless explicitly permitted.
- Never execute or blindly deserialize untrusted payloads.
- Bound file sizes, record lengths, block counts, and processing time.
- Authenticate manifests/HMACs/signatures before trusting digests.
- Emit audit logs for mismatches, repairs, and state transitions.

If an attacker can edit both data and the digest catalog, plain hashes cannot authenticate data. Protect the trust root, use HMACs/digital signatures, or store manifest digests in an independent system.

## Testing Scrubbing

Test cases should cover:

1. File matching size and SHA-256; result `VERIFIED`.
2. Single byte altered; digest mismatch.
3. Truncated file; size mismatch and parser catches incomplete tail.
4. Bad record checksum at start, middle, and end of file; exact offset reported.
5. File unreadable or missing mid-scrub; status `UNREADABLE`.
6. File generation swapped mid-scan; result `INCONCLUSIVE` without updating `lastVerifiedAt`.
7. Bad catalog digest or unauthenticated manifest; digests untrusted and expected values not regenerated.
8. Path traversal or symlink escaping storage root; rejected.
9. Index pointing to wrong record despite valid per-file checksums; cross-file check detects it.
10. Scrub worker interrupted mid-file; progress checkpoint allows resuming without reporting `VERIFIED`.
11. Rate limiting engages when primary workload rises.
12. Two scrub workers avoid redundant scanning of the same generation/range against policy.
13. Good replica used for repair; repaired copy forced, published, and re-verified.
14. No valid replica/backup available; data quarantined without auto-patching.
15. Backup restored into a fresh environment verifying both contents and schema readability.

Induce controlled corruption only in test fixtures or copies. Never corrupt production data to test a scrubber.

## Periodic Operational Workflow

1. **Enumerate scope:** fetch files/segments/generations from a verified catalog.
2. **Prioritize:** rank by age, last verification time, criticality, size, and replica count.
3. **Pin version:** select an immutable generation or acquire lock/version snapshot.
4. **Read with limits:** enforce worker, bytes/sec, buffer, and time caps.
5. **Verify:** digests, record checksums, structure, and scoped invariants.
6. **Record results:** persist status, offset, expected/actual digests, and checkpoint.
7. **Quarantine mismatches:** preserve evidence and block writers/readers from untrusted regions.
8. **Recover:** fetch independent copy, verify, stage, and publish safely.
9. **Verify post-repair:** re-read published data and compare against trusted digests.
10. **Report coverage:** percent scrubbed, age of oldest unscrubbed region, errors, and pending repairs.

## Conclusion

Periodic verification of rarely read data detects silent degradation before users request the data. A scrubber needs a trustworthy integrity catalog, appropriate checking boundaries (whole-file, record, block, or Merkle tree), an I/O-bounded schedule, and a stable read view. Distinguish full verification from sampling, mismatches from unreadable I/O, and fault detection from repair. When data fails checks, preserve evidence, locate a replica/backup of the same generation, repair in staging, then publish and re-verify. When no trustworthy source exists, quarantining data is safer than regenerating checksums for suspect bytes.
