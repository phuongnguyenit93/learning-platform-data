# Verifying Backup Part Count, Sizes, and Checksums

A backup is only useful when you can verify that every required data part exists, has the exact size, and contains the exact bytes recorded when the backup was created. A backup directory may still exist even if a part is missing, truncated, duplicated, renamed, or corrupted. Checking that files open or that the total directory size looks plausible does not prove the backup can be restored.

For persistent file storage in Java, an inventory is needed that describes exactly how many parts the backup contains, along with the order, offset, size, and checksum of each part. After verifying each part, the system checks the total size and checksum of the entire byte stream concatenated in the exact order. The manifest must be published as `COMPLETE` only after the parts have been written, forced, and verified. Restore may only use backups that have passed these verification steps.

This lesson explains how to design a backup manifest, verify part counts, detect missing/duplicate/out-of-order parts, verify sizes and SHA-256 checksums, handle incomplete backups, protect the manifest, verify using Java NIO, and conduct restore drills.

## 1. What must a complete backup prove?

Before allowing a restore, answer:

1. Does the backup have the exact number of parts declared by the manifest?
2. Does every part have the right name, index, and order?
3. Are the parts contiguous in offset, with no overlaps and no gaps?
4. Does the actual size of each part match its expected size?
5. Does the total size match the manifest?
6. Does each part's checksum match?
7. Does the checksum of the whole byte stream after ordered concatenation match?
8. Is the manifest trustworthy and the backup marked `COMPLETE`?
9. Can restore read the required format, keys, and metadata?

No single check answers all of these. Part count catches missing files but not bit flips. Checksums catch bad bytes but do not prove the part list is complete if the manifest itself is missing or altered. A matching total size could still hide one duplicated part and one missing part.

## 2. Single-file backups vs. multi-part backups

A backup can be stored as a single large file or split into multiple parts:

~~~text
backup-2026-12-09/
  manifest.json
  part-00000.bin
  part-00001.bin
  part-00002.bin
  part-00003.bin
~~~

Splitting into parts helps when:

- Destination storage imposes file or object size limits.
- Only a failed part needs to be retransmitted.
- Parallel uploads are desired.
- Progress checkpointing is needed.
- Memory footprint must be bounded when backing up large datasets.

In return, restore must know the exact order and boundaries of each part. Never rely on directory listing order or lexicographical filename sorting.

## 3. The manifest is the authoritative inventory

A manifest describing a backup should include:

~~~json
{
  "manifestVersion": 1,
  "backupId": "backup-2026-12-09-001",
  "sourceGeneration": "gen-120",
  "state": "COMPLETE",
  "partCount": 4,
  "totalSizeBytes": 10485760,
  "totalSha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "parts": [
    {
      "index": 0,
      "fileName": "part-00000.bin",
      "offset": 0,
      "sizeBytes": 3145728,
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    },
    {
      "index": 1,
      "fileName": "part-00001.bin",
      "offset": 3145728,
      "sizeBytes": 3145728,
      "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    },
    {
      "index": 2,
      "fileName": "part-00002.bin",
      "offset": 6291456,
      "sizeBytes": 3145728,
      "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
    },
    {
      "index": 3,
      "fileName": "part-00003.bin",
      "offset": 9437184,
      "sizeBytes": 1048576,
      "sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
    }
  ]
}
~~~

The digest values in the example are structural placeholders. Real manifests must contain digests computed from actual bytes.

Important fields:

| Field | Purpose |
|---|---|
| `manifestVersion` | Manifest format version |
| `backupId` | Unique identifier of the backup run |
| `sourceGeneration` | Source snapshot/generation |
| `state` | `PREPARING`, `COMPLETE`, or error state per protocol |
| `partCount` | Expected number of parts |
| `totalSizeBytes` | Total byte count of the backup stream |
| `totalSha256` | Digest of the whole byte stream concatenated in order |
| `parts` | Inventory of individual parts |
| `index` | Logical sequence number of the part |
| `fileName` | Part filename |
| `offset` | Starting position in the logical stream |
| `sizeBytes` | Expected size |
| `sha256` | Digest of bytes within the part |

The manifest is the source of inventory. Do not infer part count by counting all files in the directory, as the directory may contain logs, staging files, temp files, or artifacts not belonging to the backup.

## 4. Why both per-part checksums and a whole-stream checksum are needed

Per-part checksums pinpoint exactly which part is corrupted so only that part needs retransmission. The whole-stream checksum proves the final concatenation order reproduces the exact recorded byte stream.

For example:

~~~text
Part 0: valid SHA-256
Part 1: valid SHA-256
Part 2: valid SHA-256

But when concatenated in the wrong order:
Part 0 + Part 2 + Part 1

=> Total SHA-256 mismatch
~~~

Checking only per-part checksums without checking `index` and `offset` can let the system concatenate valid parts in the wrong order. Checking only the whole-stream checksum makes it difficult to identify which part needs retransmission on mismatch.

Use both levels:

- Per-part digest: verifies the bytes of each individual part.
- Whole-stream digest: verifies the complete byte sequence in logical order.

## 5. Detecting missing, duplicate, and out-of-order parts

Suppose the manifest requires four parts with indexes `0, 1, 2, 3`:

| Actual inventory | Result |
|---|---|
| `0, 1, 2, 3` | Complete indexes |
| `0, 1, 3` | Missing part 2 |
| `0, 1, 1, 2, 3` | Duplicate index 1 |
| `0, 2, 1, 3` | Out of order if stored order is mandatory |
| `0, 1, 2, 3, 4` | Extra part outside manifest or different protocol version |

The validator must verify:

- Number of entries in the manifest equals `partCount`.
- Indexes start per convention (typically `0`) and increase contiguously.
- No duplicate indexes.
- No duplicate filenames.
- The next part's offset equals the previous offset plus the previous size.
- No gaps or overlaps.
- Total size equals `totalSizeBytes`.

Do not re-sort the list and ignore ordering errors if the protocol requires inventory entries to be stored in ascending index order. If manifest entries are permitted to appear out of physical order, sort explicitly by index while still checking index uniqueness and contiguity.

## 6. Do not rely on filename ordering

Lexicographical sorting can produce the wrong order:

~~~text
part-1.bin
part-10.bin
part-11.bin
part-2.bin
~~~

If filenames determine ordering, `part-10` can be read before `part-2`. Use numeric indexes in the manifest. Filenames may be zero-padded for readability, but the index remains the authoritative ordering source.

Never use the iteration order returned by `Files.list` or `DirectoryStream` as the restore order; filesystems do not guarantee enumeration order.

## 7. Checking offsets, gaps, and overlaps

If each part represents a contiguous segment of the backup stream, the first part starts at offset `0`. For each part:

~~~text
expectedOffset = previousOffset + previousSize

part.offset == expectedOffset
nextOffset = part.offset + part.sizeBytes
~~~

Example:

| Part | Offset | Size | End exclusive |
|---|---:|---:|---:|
| 0 | 0 | 1000 | 1000 |
| 1 | 1000 | 1000 | 2000 |
| 2 | 2000 | 500 | 2500 |

If part 2 starts at `2100`, there is a 100-byte gap. If it starts at `1900`, it overlaps 100 bytes with the previous part. Both must be rejected under a contiguous format.

Offset addition must check for overflow. Never let `offset + size` overflow `long` and wrap around to a small number, tricking the validator into accepting invalid boundaries.

## 8. Logical size vs. physical size

A backup may be compressed or encrypted:

- `totalSizeBytes` is usually the size of the backup stream stored on storage.
- `sourceLogicalBytes` may be the pre-compression data size.
- `restoredLogicalBytes` is the size after decompression/decryption.

Do not compare compressed backup file size against source data size and conclude bytes are missing. The manifest should specify units and data layers clearly:

| Field | Meaning |
|---|---|
| `storedSizeBytes` | Actual bytes stored in the backup |
| `logicalSizeBytes` | Logical bytes before compression |
| `restoredSizeBytes` | Expected bytes after decompression/decryption |
| `totalSizeBytes` | Total bytes of parts per manifest definition |

If a backup is split into parts after compression, part sizes and the total digest should apply to the compressed bytes. If split before compressing each part independently, the manifest must record the codec and checksums for the proper data layer; do not concatenate decompressed payloads in an undefined way.

## 9. Choosing a checksum algorithm

| Algorithm | Characteristics | Usage |
|---|---|---|
| CRC32C | Fast, detects random errors | Verifying records/segments within the same system |
| SHA-256 | Cryptographic digest, standard and built into Java | Verifying backup content and transfers |
| SHA-512 | Longer digest, useful per policy | When required by format or standard |
| HMAC-SHA-256 | Uses a secret key | Authenticating manifests/content against unauthorized edits |
| Digital signature | Verified with a public key | Authenticating backup origin and manifest |

SHA-256 detects byte changes when the expected digest is protected. If someone who can alter the backup can also alter the manifest, they can recompute SHA-256 and replace both. When tamper protection is required, sign the manifest or use an HMAC with a key managed outside the backup directory.

Checksums are not encryption. Never place secret keys in the manifest or in plaintext inside the same backup directory.

## 10. Verifying per-part checksums

Procedure for each part:

1. Verify the part name resolves inside the backup directory.
2. Verify the file exists and is a regular file per policy.
3. Read its actual size.
4. Compare against `sizeBytes` in the manifest.
5. Stream the file through `MessageDigest`.
6. Count actual bytes read.
7. Compare byte count and SHA-256 against the manifest.
8. Mark the part `VERIFIED` only when all steps pass.

Read via streaming so large parts are never loaded entirely onto the heap. Use fixed-size buffers and bound the number of parallel verification workers to avoid memory and I/O pressure.

## 11. Verifying the whole-stream checksum

When iterating parts by index:

1. Initialize one `MessageDigest` for the whole stream.
2. For each part, read bytes in exact order.
3. Update the whole-stream digest with those exact bytes read.
4. After the final part, compare the digest with `totalSha256`.

Do not take the SHA-256 of each part's digest concatenated together and call it the whole-stream checksum unless the format explicitly defines a Merkle tree or digest-of-digests. A standard whole-stream checksum is the SHA-256 of the raw byte sequence obtained by concatenating parts in order.

For very large backups, this streaming approach needs only a small buffer and avoids concatenating all parts into a temporary file during verification.

## 12. Java example: manifest structure

This example uses `record` and `HexFormat`, requiring Java 17 or later:

~~~java
import java.util.List;
import java.util.Objects;

record BackupPart(
        int index,
        String fileName,
        long offset,
        long sizeBytes,
        String sha256) {

    BackupPart {
        Objects.requireNonNull(fileName);
        Objects.requireNonNull(sha256);
    }
}

record BackupManifest(
        int manifestVersion,
        String backupId,
        String state,
        int partCount,
        long totalSizeBytes,
        String totalSha256,
        List<BackupPart> parts) {

    BackupManifest {
        Objects.requireNonNull(backupId);
        Objects.requireNonNull(state);
        Objects.requireNonNull(totalSha256);
        parts = List.copyOf(parts);
    }
}
~~~

A parsed manifest still requires validation. The record constructor only copies the list and performs basic null checks; it does not prove indexes, offsets, sizes, or digests are valid.

## 13. Java: verifying each part and the whole stream

The following code verifies part count, indexes, duplicate filenames, contiguous offsets, file type, sizes, per-part checksums, total size, and the whole-stream checksum:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Set;

final class BackupVerifier {

private static final int MAX_PARTS = 1_000_000;
private static final long MAX_PART_SIZE_BYTES =
        16L * 1024 * 1024 * 1024;

record VerificationResult(
        int verifiedParts,
        long verifiedBytes,
        String totalSha256) {
}

static MessageDigest sha256() {
    try {
        return MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new AssertionError("JVM missing SHA-256", impossible);
    }
}

static String hex(byte[] digest) {
    return HexFormat.of().formatHex(digest);
}

static VerificationResult verifyBackup(
        Path backupDirectory,
        BackupManifest manifest) throws IOException {

    if (!"COMPLETE".equals(manifest.state())) {
        throw new IOException("Backup is not in COMPLETE state");
    }
    if (manifest.manifestVersion() != 1) {
        throw new IOException("Unsupported manifest version");
    }
    if (manifest.partCount() < 0
            || manifest.partCount() > MAX_PARTS
            || manifest.totalSizeBytes() < 0
            || manifest.partCount() != manifest.parts().size()) {
        throw new IOException("Invalid part count or total size");
    }
    if (!manifest.totalSha256().matches("[0-9a-f]{64}")) {
        throw new IOException("Invalid total SHA-256 in manifest");
    }

    Path root = backupDirectory.toAbsolutePath().normalize();
    if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Backup root is not a valid directory");
    }

    Set<String> names = new HashSet<>();
    MessageDigest wholeDigest = sha256();
    long expectedOffset = 0;
    int verifiedParts = 0;

    for (int expectedIndex = 0;
         expectedIndex < manifest.parts().size();
         expectedIndex++) {

        BackupPart part = manifest.parts().get(expectedIndex);
        if (part.index() != expectedIndex) {
            throw new IOException("Part index missing, duplicated, or out of order");
        }
        if (part.offset() != expectedOffset
                || part.sizeBytes() < 0
                || part.sizeBytes() > MAX_PART_SIZE_BYTES) {
            throw new IOException("Non-contiguous part offset or invalid size");
        }
        if (!names.add(part.fileName())) {
            throw new IOException("Duplicate part filename");
        }
        if (!part.sha256().matches("[0-9a-f]{64}")) {
            throw new IOException("Invalid part SHA-256 in manifest");
        }

        if (!part.fileName().matches(
                "[A-Za-z0-9][A-Za-z0-9._-]{0,199}")) {
            throw new IOException("Invalid part filename");
        }

        Path relative = Path.of(part.fileName());
        Path file = root.resolve(relative).normalize();
        if (!file.startsWith(root) || file.equals(root)
                || !Files.isRegularFile(
                        file, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Part missing or not a regular file");
        }

        long actualSize = Files.size(file);
        if (actualSize != part.sizeBytes()) {
            throw new IOException("Part size mismatch: "
                    + part.fileName());
        }

        MessageDigest partDigest = sha256();
        long bytesRead = 0;
        byte[] buffer = new byte[1024 * 1024];

        try (InputStream input = Files.newInputStream(
                file, LinkOption.NOFOLLOW_LINKS)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                partDigest.update(buffer, 0, count);
                wholeDigest.update(buffer, 0, count);
                try {
                    bytesRead = Math.addExact(bytesRead, count);
                } catch (ArithmeticException overflow) {
                    throw new IOException("Part size overflow", overflow);
                }
            }
        }

        if (bytesRead != part.sizeBytes()) {
            throw new IOException("Bytes read mismatch: "
                    + part.fileName());
        }
        if (!hex(partDigest.digest()).equals(part.sha256())) {
            throw new IOException("Part checksum mismatch: "
                    + part.fileName());
        }

        try {
            expectedOffset = Math.addExact(
                    expectedOffset, part.sizeBytes());
        } catch (ArithmeticException overflow) {
            throw new IOException("Total offset overflow", overflow);
        }
        verifiedParts++;
    }

    if (expectedOffset != manifest.totalSizeBytes()) {
        throw new IOException("Total size mismatches manifest");
    }

    String actualWholeDigest = hex(wholeDigest.digest());
    if (!actualWholeDigest.equals(manifest.totalSha256())) {
        throw new IOException("Whole backup checksum mismatch");
    }

    return new VerificationResult(
            verifiedParts, expectedOffset, actualWholeDigest);
}
}
~~~

This example assumes the manifest has already been parsed and its integrity/authenticity verified from a trusted source. `MAX_PARTS` and `MAX_PART_SIZE_BYTES` are illustrative limits and should be configured based on the actual format and capacity. In environments where untrusted users could concurrently modify the backup directory, prevent file replacement between path validation and opening the stream via proper directory permissions or safe platform file-handle APIs. Never allow writers to mutate the backup during verification.

The code above defines the whole checksum as the SHA-256 of the bytes of part 0 followed by part 1, part 2, and so on by index. If the system's backup format uses a Merkle root or a checksum over decompressed data, swap the computation to match the format; do not change the calculation while keeping the same field name.

## 14. Empty backups

A backup can be valid when the data source is empty. The protocol must define clearly:

- `partCount` equals `0`.
- `totalSizeBytes` equals `0`.
- `parts` is an empty list.
- `totalSha256` is the SHA-256 of the empty byte stream.

Alternatively, the protocol can require one empty part. Either approach works, provided writer and reader agree. Never let the validator guess how an empty backup is represented simply because a directory has no files.

## 15. Detecting truncated or overgrown parts

If the manifest declares a part is 4 MiB:

- File is only 3 MiB: missing bytes or truncated.
- File is 5 MiB: extra bytes, possibly an out-of-protocol append.
- File is still 4 MiB but content changed: checksum mismatches.
- File is 4 MiB and checksum matches, yet index is wrong: inventory/order validation catches it.

Size matching is a necessary condition, not a sufficient one. Two files of identical size can still hold different contents.

## 16. Detecting missing or extra part files

The manifest is the expected list. For each entry, the validator must check that the file exists and is the right type. If an entry is missing, the backup is not `COMPLETE`.

Extra files in the directory can be:

- Backup run logs.
- Temp files left from a crash.
- Files from an old backup.
- Parts not referenced by the manifest.
- Accidentally copied files.

Do not automatically add extra files into the backup just because their names match a pattern. Record them as unexpected artifacts; quarantine or clean them up per policy after verifying ownership.

If the protocol specifies that the backup directory may contain only the manifest and listed parts, the validator can reject any extra files. If auxiliary metadata is allowed, the manifest must declare allowed namespaces/file types.

## 17. Distinguishing in-progress backups from completed backups

Do not write a `COMPLETE` manifest as soon as the directory is created:

~~~text
PREPARING
  |
  +--> write part 0
  +--> force part 0
  +--> verify part 0
  +--> write part 1
  +--> force part 1
  +--> verify part 1
  |
  v
VERIFY_ALL_PARTS
  |
  v
WRITE_COMPLETE_MANIFEST
  |
  v
PUBLISH_BACKUP
  |
  v
COMPLETE
~~~

A backup is considered `COMPLETE` only after:

1. All parts per the inventory are present.
2. Each part has been forced under the durability policy.
3. Every part's size and checksum are valid.
4. Total size and whole checksum are valid.
5. The final manifest has been written and forced.
6. The backup catalog or pointer publishes the backup as complete.

If the process crashes before the last step, the backup remains in staging/`PREPARING` and must not be included in normal restore listings.

## 18. Publishing the final manifest

A common procedure:

1. Write parts into a dedicated staging directory.
2. Force and verify each part.
3. Serialize the `COMPLETE` manifest into a temporary manifest file.
4. Force the temporary manifest file.
5. Publish the final manifest inside staging using an atomic move with tested semantics.
6. Force directory metadata if the platform provides the required mechanism.
7. Publish the directory or backup pointer in the catalog per a tested atomic protocol.
8. Update the backup catalog so the `COMPLETE` state becomes the commit point.

If moving the entire directory atomically, verify the filesystem/provider supports the needed semantics. Otherwise, use the backup catalog pointer as the commit point and keep state `PREPARING` until the pointer is published.

Do not rely on the backup directory name to conclude completion. The manifest and catalog must prove the state.

## 19. Manifests also need checksums

If part checksums are valid yet the manifest is altered, the validator may check the wrong set of files or the wrong order. Therefore, the manifest itself needs integrity protection:

- Canonical serialization for stable digest calculation.
- SHA-256 of the manifest stored in a protected backup catalog or pointer.
- HMAC if writer and reader share a secret.
- Digital signature if independent verification of backup origin is needed.
- Manifest versioning and size limits.

Do not store the expected manifest digest in the same file without an external anchor and treat it as proof of authenticity. Anyone who can alter both can forge a consistent-looking checksum pair.

## 20. SHA-256 in Java

Java provides `MessageDigest`:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static MessageDigest newSha256() {
    try {
        return MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new IllegalStateException(
                "Java runtime does not support SHA-256", e);
    }
}
~~~

`MessageDigest` is updated chunk by chunk. There is no need to load the entire file into a byte array. Each part must use its own digest instance; the whole-stream digest uses a separate instance updated in part order.

Do not share a mutable `MessageDigest` across multiple threads. When verifying in parallel, each worker uses its own digest; the whole-stream result must still be computed in logical order or via a Merkle structure explicitly defined by the format.

## 21. Parallel verification while preserving order

Independent parts can be hashed in parallel:

1. Read the manifest and verify unique indexes/offsets/filenames.
2. Dispatch each part to a separate worker to check size and per-part digest.
3. Collect results by index, not by worker completion order.
4. Only after all parts pass, compute or verify the whole-stream digest in order.
5. Bound the worker count and total concurrent I/O bytes.

Never update a single whole-stream `MessageDigest` from multiple threads in completion order; that order is non-deterministic. If parallel whole-file verification is needed, use a Merkle tree or digest tree whose format and algorithm are defined from the start.

## 22. Merkle trees for very large backups

For backups with thousands of parts, a Merkle tree can be used:

~~~text
          root hash
          /      \
       H01        H23
      /  \       /  \
    H0   H1     H2   H3
    |    |      |    |
   P0   P1     P2   P3
~~~

Each leaf hash represents a part; each parent node is the hash of its two child nodes under a defined encoding. The root hash represents the ordered inventory.

A Merkle tree allows verifying a single part with a proof without reading the entire backup. However:

- Leaf/node encoding must be unambiguously defined.
- Index and size should be bound into leaf hashes if protecting position and size.
- The root hash must be protected by a manifest signature/HMAC or trusted catalog.
- Never confuse a Merkle root with the SHA-256 of the concatenated part stream; they are two different computations.

If independent remote verification of individual parts is unnecessary, per-part SHA-256 plus whole-stream SHA-256 is usually simpler.

## 23. Comparing the backup with the source

Backup checksums only prove that bytes match the recorded digests. To prove the backup accurately reflects the source at snapshot time, compare against metadata generated from that same snapshot:

- Source generation ID.
- Source manifest digest.
- Source file/segment sizes.
- Source checksums.
- Snapshot watermark or sequence range.
- Backup ID and start/end timestamps.

Do not read a source that mutates during backup without pinning a snapshot. If the source changes between checksum calculation and copying, the backup can contain a mix of bytes belonging to no consistent generation.

## 24. Reading the backup during upload or copy

A part-copy workflow:

1. Pin the source generation.
2. Read the source part from the fixed snapshot.
3. Write the destination staging part.
4. Compute the digest from the actual bytes read/written.
5. Force the destination part.
6. Re-read the destination and verify the digest if policy requires read-after-write verification.
7. Write part metadata into the staging manifest.
8. Publish the backup only after all parts complete.

If uploading with multiple workers, each worker must handle a fixed part index and results must be aggregated by index. Never mark `COMPLETE` solely because the worker count reported success; verify inventory and digests.

## 25. Recovering when a part fails

If a part mismatches:

- Do not restore from that backup as if it were valid.
- Record the backup ID, part index, expected size/hash, and actual size/hash.
- Check whether the part can be retransmitted from the source snapshot or a trusted replica.
- If repairing, create a new backup or new generation with an audit trail; never silently mutate an already published backup.
- After replacing a part, recompute the whole-stream digest and manifest integrity.

If the source is lost, try another backup/replica sharing the same verified source generation and checksums. Never splice parts from different backups merely because filenames and indexes match; verify source generation, backup lineage, and manifest.

## 26. Restore only after verification passes

Restore workflow:

1. Read the manifest and verify its signature/digest.
2. Verify `COMPLETE` state and supported format version.
3. Verify part count, indexes, filenames, offsets, and sizes.
4. Compute per-part checksums.
5. Compute the whole-stream checksum or Merkle root per format.
6. Check required encryption keys and codecs.
7. Restore into a separate staging root.
8. Verify data after decompression/decryption along with business invariants.
9. Run recovery/index rebuild if required by the protocol.
10. Publish the restored root per the commit protocol.

Never extract directly over live storage before verifying the backup. If restore fails on the final part, the staging root must be retained/isolated for investigation while `CURRENT` remains intact.

## 27. Verifying data after decryption or decompression

Checksums can be computed at multiple layers:

~~~text
source logical data
       |
       v
serialize / archive
       |
       v
compress
       |
       v
encrypt
       |
       v
split into parts
       |
       v
stored backup bytes
~~~

If per-part SHA-256 is computed over stored backup bytes, the validator must check it before decryption. Next, decrypt/decompress and verify the logical data checksum or source manifest if available.

Different layers of protection:

- Stored checksum: detects corruption during storage/transfer.
- Authentication tag: verifies ciphertext and authenticity when using AEAD.
- Logical checksum: verifies data after decryption/decompression.
- Semantic validation: verifies schemas, sequences, counts, and business relationships.

Never use a ciphertext checksum to conclude plaintext is valid if the key or codec is wrong.

## 28. Handling extra files and orphan staging

After a crash, remnants may remain:

- Parts written without a `COMPLETE` manifest.
- A `PREPARING` manifest.
- Temporary copy files.
- Parts outside the inventory.
- A final manifest not yet published by the catalog.

Do not delete solely based on file age. Use backup ID, transaction state, owner lease, and catalog to determine whether a job is still running or aborted. Orphan staging should be cleaned up only after the job is confirmed terminal and no restore/replication references it.

Extra files in a `COMPLETE` backup can indicate tampering or operational error. Record and quarantine them per policy; never silently add them to the inventory.

## 29. Size limits and guarding against malformed input

The manifest is untrusted input and must be bounded:

- Maximum manifest bytes.
- Maximum `partCount`.
- Maximum part size.
- Maximum total size.
- Maximum filename length.
- Allow only relative filenames within the backup directory.
- Index within valid range.
- Non-negative offsets/sizes with no overflow.
- Valid digest length and encoding.

Never allocate arrays sized by manifest `sizeBytes`. Use streaming with fixed buffers. If a manifest declares billions of parts or sizes near `Long.MAX_VALUE`, reject it before scanning.

## 30. Observing and reporting verification results

A verification report should record:

| Field | Example |
|---|---|
| `backupId` | `backup-2026-12-09-001` |
| `sourceGeneration` | `gen-120` |
| `expectedPartCount` | `4` |
| `verifiedPartCount` | `4` |
| `expectedTotalBytes` | `10485760` |
| `actualTotalBytes` | `10485760` |
| `perPartFailures` | `0` |
| `missingParts` | `0` |
| `duplicateIndexes` | `0` |
| `offsetGaps` | `0` |
| `offsetOverlaps` | `0` |
| `wholeChecksum` | `PASS` |
| `manifestIntegrity` | `PASS` |
| `result` | `VERIFIED` |

Useful metrics:

- `backup_verify_duration`.
- `backup_parts_expected`.
- `backup_parts_verified`.
- `backup_part_size_mismatch`.
- `backup_part_checksum_failure`.
- `backup_missing_parts`.
- `backup_duplicate_parts`.
- `backup_order_failure`.
- `backup_total_size_mismatch`.
- `backup_whole_checksum_failure`.
- `backup_manifest_auth_failure`.

Do not log the entire backup content. Digests and backup IDs are normally sufficient for investigation.

## 31. Testing backup verification

Tests should include:

- Single-part backup with a valid checksum.
- Multi-part backup in exact order.
- Missing part at the beginning, middle, and end.
- Duplicate part index.
- Skipped part index.
- Reordered manifest list.
- Duplicate filename.
- Filename containing path traversal or an absolute path.
- Truncated part.
- Part with trailing extra bytes.
- Matching size but altered content.
- Wrong per-part checksum.
- Wrong whole-stream checksum despite valid per-part checksums due to wrong order.
- Offset gaps and overlaps.
- Total size overflow.
- Manifest `partCount` mismatching the parts list.
- Altered manifest while parts remain unchanged.
- Backup state not yet `COMPLETE`.
- Empty backup per protocol.
- Backup with extra files outside the inventory.
- Crash between writing parts and writing the manifest.
- Crash after manifest write but before catalog publication.
- Restoring a verified backup into a staging root.
- Failed restore leaving `CURRENT` unchanged.

Tests must verify both classification results and system behavior: flawed backups must never be marked `VERIFIED`/`COMPLETE`, restores must never publish partial data, and valid backups must still restore after a process restart.

## 32. Common mistakes

- **Only counting files in the directory:** may include temp files and miss renamed parts. Use the manifest inventory.
- **Only checking total size:** one missing part and one oversized part can cancel out. Check every part.
- **Only checking per-part checksums:** does not prove concatenation order is right. Verify the whole-stream digest.
- **Using directory listing order:** filesystems do not guarantee ordering. Use numeric indexes.
- **Relying on filenames alone:** a part's name does not prove its contents. Verify size and digest.
- **Computing a checksum of checksums:** not equivalent to the byte stream's checksum. Explicitly define a Merkle tree if a digest tree is desired.
- **Marking `COMPLETE` too early:** a crash can leave a backup missing parts. Publish the final manifest only after verification.
- **Trusting an unprotected manifest:** an attacker can modify both inventory and digests. Protect the manifest with HMAC/signature or a trusted catalog.
- **Loading entire backups into the heap:** can trigger `OutOfMemoryError`. Hash via streaming.
- **Restoring directly into the active root:** mid-flight failures can corrupt live serving data. Restore into staging first, then publish.
- **Arbitrarily mixing parts from multiple backups:** can produce a stream belonging to no snapshot. Verify source generation and lineage.

## 33. Recommended operational workflow

Before publishing a backup:

1. Pin the source generation and record the source manifest digest.
2. Split data into parts according to the target part size.
3. Assign a unique index, offset, and filename to each part.
4. Write parts into staging and force per the durability policy.
5. Compute actual size and SHA-256 of each part from actual bytes.
6. Verify contiguous indexes, unique filenames, and gap-free/overlap-free offsets.
7. Compute total size using overflow-checked addition.
8. Compute the whole-stream digest in index order.
9. Create a `PREPARING` manifest, then finalize to `COMPLETE` per the protocol.
10. Protect the manifest's digest/signature.
11. Publish the backup via catalog/pointer.
12. Release the source pin only after commit.
13. Run independent verification before allowing restores.
14. Periodically rehearse restores into an isolated staging root.

When restoring:

1. Verify the manifest and backup state.
2. Verify part count, indexes, offsets, and filenames.
3. Verify per-part size and checksum.
4. Verify total size and whole-stream digest.
5. Decrypt/decompress and verify logical data.
6. Restore into a separate root, run recovery, and check integrity.
7. Publish the new root only after all verifications pass.

## Conclusion

Backup verification must combine inventory, sizes, and checksums. The manifest defines expected part count, indexes, offsets, names, and sizes; the validator catches missing, duplicate, out-of-order, gapped, overlapping, or truncated parts. Per-part SHA-256 locates damaged parts, while the whole-stream digest verifies bytes concatenated in the exact order. The manifest itself must be protected and marked `COMPLETE` only after all parts have been written, forced, and verified. Restores must verify the backup first, decrypt/decompress and validate data in a staging root, and only then publish. If any part cannot be verified, never mark the backup valid and never restore over live data.
