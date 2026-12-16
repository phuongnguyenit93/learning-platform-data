# Choosing Data Files and Companion Metadata Files

A file-based data store typically contains at least two kinds of information: the **primary data** that the application must preserve, and **metadata** describing how to read, identify, verify, or manage that data. Primary data may be document content, business records, images, logs, or a block of bytes. Metadata may indicate format, version, size, checksum, update timestamp, index offsets, or completion state.

In Java, you can place both kinds of information in the same file, or store metadata in a companion (sidecar) file. This choice affects update patterns, durability, crash recovery, backups, and multi-process coordination. When data and metadata are stored separately, the application must have rules to verify that they belong to the same version.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, the goal is to build durable storage using `Path`, `Files`, record formats, and directory organization. Therefore, choosing between inline and sidecar metadata must be treated as part of storage design: you must know which data is authoritative, which metadata is regenerable, how to publish a new version, and how to detect mismatched file pairs.

## 1. Distinguishing Primary Data from Metadata

**Primary data** (data file) holds the content the application needs to retain. For a document store, primary data may be document bytes. For a log, it may be a sequence of ordered records. For an application state snapshot, it may be a JSON structure or binary format.

**Metadata** describes the primary data or data management process. Examples:

- `formatVersion`: structure version used to pick the right decoder.
- `recordId`: logical identifier of the record.
- `generation`: version identifier of a specific write.
- `length`: data size in bytes.
- `checksum`: verification value to detect unintended data modification.
- `createdAt`, `updatedAt`: timestamps recorded by the application.
- `recordCount`, `indexOffset`: information to locate or scan records faster.
- `state`: state of a write, such as `PREPARED` or `COMMITTED` in a multi-step protocol.

Not all information belongs to the same category of metadata. Format version is required to interpret data; checksums support integrity verification; indexes accelerate access; commit state supports recovery. They have different lifecycles and trust levels.

For example, primary data could be `customer-42.bin`, with a sidecar `customer-42.meta`:

```text
customers/
  customer-42.bin
  customer-42.meta
```

The `.bin` file holds the payload. The `.meta` file describes that payload, such as format version, size, generation ID, and checksum. Sharing a name helps humans recognize the relationship, but filename alone is not enough to prove the two files belong to the same write.

## 2. Store Inline or Split into a Sidecar?

There are three common organizational patterns.

### Placing Metadata at the Start of the Data File

The file begins with a structured header followed by the payload:

```text
+----------------------+------------------------------+
| Header / metadata    | Payload                     |
+----------------------+------------------------------+
| magic, version, size | bytes of primary data       |
+----------------------+------------------------------+
```

The advantage is that header and payload belong to the same file object. A single open reads both; replacing the entire file with a new version replaces both metadata and payload together. This works well when metadata is small, rarely changes independently, and is always required to interpret the payload.

In return, the application must know how to locate the payload after the header. If metadata changes size, payload offsets can shift; thus the format needs length-encoding and versioning rules. Updating a header field in place can still leave an inconsistent state if a crash happens mid-write.

### Storing Metadata in a Sidecar File

A sidecar is a separate file placed alongside the primary data:

```text
customers/
  customer-42.bin
  customer-42.meta
```

Advantages:

- Metadata can be read without reading the entire payload, useful for large files.
- Metadata can use an easily inspectable text format such as Properties, JSON, or YAML.
- Indexes, status, or operational info can be updated without rewriting the entire payload.
- Separate access permissions, retention policies, or backup procedures can be applied if requirements genuinely differ.

Disadvantages:

- The two files can drift out of sync if only one file is written successfully.
- Readers must locate and verify the sidecar matching the payload.
- Backing up or moving only one of the two files can produce data that cannot be interpreted or verified.
- Renaming/replacing two files does not form a single atomic transaction on standard filesystems.

Sidecars fit well when metadata is useful independently or has a different lifecycle from the payload, but they require a clear protocol for pairing and publishing versions.

### Storing Metadata in a Manifest or Separate Index

When a store holds many data files, a manifest can describe all of them:

```text
store/
  manifest.json
  objects/
    000041.bin
    000042.bin
    000043.bin
```

A manifest can store filenames, logical IDs, sizes, checksums, format versions, and record ordering. This is convenient for listing, searching, or restoring the entire store. However, the manifest becomes a critical component: if the manifest is corrupted or mismatched with the objects, the application may not know which data is published.

Indexes that can be regenerated from primary data should be treated as derived data. The application needs a way to rebuild an index when it is missing or corrupted, and avoid letting the index become the sole source of truth while the payload still exists.

## 3. Decision Criteria

| Criterion | Inline Metadata | Separate Sidecar or Manifest |
|---|---|---|
| Small metadata, always needed when reading payload | Usually suitable | Can add an extra open and verification step |
| Large metadata or includes indexes | Header can become complex | Usually more suitable |
| Metadata changes often, payload rarely changes | May force rewriting payload or in-place updates | Can update separately, though requires version management |
| Need to replace payload and descriptor together | Single file is easy to manage as one unit | Requires a multi-file commit protocol |
| Need to read metadata before loading large payload | Can read header separately | Sidecar enables independent reads |
| Backup and migration | Single object is easy to package | Must ensure backing up the same snapshot |
| Regenerable indexes | Can be stored in the same format | Better separated as derived data if it eases rebuilding and updates |

Answer these questions before choosing:

1. Which metadata is mandatory to decode the payload? Which only accelerates access or aids operations?
2. Are payload and metadata usually updated at the same time?
3. Do you need to read metadata without loading the full payload?
4. Can the metadata be regenerated from the payload or another source?
5. If only one file is written successfully, how must the application detect and recover?
6. During backup, restore, or data migration, how is the relationship between files preserved?

If metadata is small and tightly coupled to content, an inline header is usually simpler. If metadata is large, regenerable, or has an independent lifecycle, a sidecar/manifest may fit better. The final decision must account for update and recovery workflows, not just happy-path reading.

## 4. Designing the Relationship Between Payload and Sidecar

When using a sidecar, record enough information to verify that the sidecar describes the exact payload. A simple metadata structure might look like this:

```properties
formatVersion=1
recordId=customer-42
generation=000043
dataFile=customer-42.bin
length=8192
checksumAlgorithm=SHA-256
checksum=5f70bf18a086007016e948b04aed3b82103a36bea41755b6cddfaf10ace3c6ef
```

Where:

- `formatVersion` specifies the metadata structure and how to interpret the payload.
- `recordId` identifies the record at the business layer; it is not a filesystem inode or `fileKey()`.
- `generation` links payload and metadata belonging to the same update.
- `dataFile` identifies the payload described by the sidecar. If this path is read from metadata, the application must constrain path resolution to prevent escaping the data directory.
- `length` enables detecting truncated or mis-sized files.
- `checksumAlgorithm` and `checksum` allow verifying payload contents.

The checksum must be computed over the exact specified byte sequence. Both sides must agree on whether the checksum covers headers or only the payload, whether padding is excluded, and which algorithm is used. If data is truncated, altered, or mismatched with metadata from another version, checking length, generation, and checksum can catch the problem.

Standard checksums such as SHA-256 detect unintended changes when the checksum value itself is trusted. They do not prove data authenticity if an attacker can modify both the payload and the sidecar. When tamper-resistance is required, use a MAC or digital signature with proper key management.

Never use file modification time as the sole proof that two files belong to the same version. System clocks can skew, timestamp resolution varies, and copy operations preserve or alter timestamps differently.

## 5. The Two-File Update Problem

Suppose an application writes a new payload to `customer-42.bin`, then updates `customer-42.meta`. If the process stops between the two operations, you can end up in these states:

| Payload | Sidecar | Consequence |
|---|---|---|
| Old | Old | Previous version may still be usable |
| New | Old | Sidecar describes the wrong payload; checksum or generation mismatch |
| Old | New | Metadata references an unpublished payload; verification mismatch |
| New | New | Can be a valid new version if both were fully written and properly published |

Two separate `Files.move(...)` calls do not form a joint atomic transaction. `ATOMIC_MOVE` applies only to a single move operation depending on provider support; it does not make replacing both payload and sidecar an indivisible operation.

A safer write workflow separates **preparing a new version** from **publishing a new version**. You can use immutable generation directories:

```text
store/
  generations/
    gen-000042/
      data.bin
      metadata.properties
      COMMITTED
    gen-000043/
      data.bin
      metadata.properties
      COMMITTED
  CURRENT
```

General workflow:

1. Create a new generation directory with a unique name; never overwrite a generation actively used by readers.
2. Write the payload to a temporary file inside the new generation, finish writing, and request content sync when durability requires it.
3. Compute size and checksum from the written payload bytes; create metadata containing the same generation ID.
4. Write metadata to a temporary file, finish writing, and request appropriate sync.
5. Rename temporary files to their final names within the new generation. Verify both payload and metadata.
6. When durability across system crashes is required, sync the generation directory metadata after renames if the platform allows.
7. Only after the new generation is complete, publish it using a uniquely named commit marker (created fresh as a separate operation) or a version pointer updated via an atomic mechanism suited to the filesystem.
8. When protecting rename changes against power loss as well, sync the directory containing the commit marker or pointer per platform capabilities.
9. Readers only read published generations and verify `generation`, `length`, and `checksum` before using the payload.

The key point is **never publish a partially written generation**. An empty commit marker with a unique name can be created after all generation files are complete; the existence of the marker serves as the protocol's publication point, and readers ignore directories lacking a valid marker. If the marker carries content, write the content to a temporary file and publish the marker as a separate operation. If a `CURRENT` file acts as a pointer, replacing the pointer must have atomic guarantees verified on the deployment platform. If unsupported, the application needs a different publication strategy or must fail explicitly rather than silently treating an ordinary write as atomic.

The workflow above must still account for directory metadata syncing and hardware/OS limits. `FileChannel.force(true)` can request syncing file contents and metadata, but Java has no portable directory-sync API across all platforms. Therefore, post-power-loss guarantees must be defined and tested against the deployment environment.

## 6. Java Example: Writing a Temporary Payload and Creating a Sidecar

The following example demonstrates preparing a payload/metadata pair. It uses SHA-256 for checksums and `FileChannel.force(true)` to request file content synchronization. This covers the preparation phase; publishing the pair as a completed generation must follow the protocol in the previous section.

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Properties;

record PayloadMetadata(
        String recordId,
        String generation,
        long length,
        String checksum) {}

final class SidecarWriter {
    static PayloadMetadata prepare(
            Path generationDirectory,
            String recordId,
            String generation,
            byte[] payload) throws IOException {

        Files.createDirectories(generationDirectory);

        Path dataTemp = generationDirectory.resolve("data.bin.tmp");
        Path metadataTemp = generationDirectory.resolve("metadata.properties.tmp");

        Files.write(dataTemp, payload,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);
        forceFile(dataTemp);

        String checksum = sha256(dataTemp);
        PayloadMetadata metadata = new PayloadMetadata(
                recordId, generation, Files.size(dataTemp), checksum);

        Properties properties = new Properties();
        properties.setProperty("formatVersion", "1");
        properties.setProperty("recordId", metadata.recordId());
        properties.setProperty("generation", metadata.generation());
        properties.setProperty("dataFile", "data.bin");
        properties.setProperty("length", Long.toString(metadata.length()));
        properties.setProperty("checksumAlgorithm", "SHA-256");
        properties.setProperty("checksum", metadata.checksum());

        try (OutputStream output = Files.newOutputStream(
                metadataTemp,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            properties.store(output, "Payload metadata");
        }
        forceFile(metadataTemp);

        return metadata;
    }

    private static void forceFile(Path path) throws IOException {
        try (FileChannel channel = FileChannel.open(path, StandardOpenOption.WRITE)) {
            channel.force(true);
        }
    }

    private static String sha256(Path path) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (var input = Files.newInputStream(path)) {
                byte[] buffer = new byte[8192];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    digest.update(buffer, 0, count);
                }
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable in runtime", exception);
        }
    }
}
```

This example requires Java 17 because it uses `record`, `var`, and `HexFormat`. `CREATE_NEW` helps avoid accidentally overwriting an existing temporary file; the generation directory must be new or inspected and cleaned up by a separate procedure. `prepare` leaves two `.tmp` files and returns metadata to the next step; it has not yet renamed them, created the commit marker, or published the generation. On error, the application must keep the generation unpublished so recovery processes can recognize and handle it.

In production applications, compute the checksum while writing the payload if the write stream can update `MessageDigest` directly, avoiding re-reading large files. The example above re-reads to keep the code easy to follow and show that the checksum is computed from persisted bytes.

## 7. Reading and Verifying a File Pair

Readers should not trust a sidecar merely because the file exists. A read workflow should:

1. Identify the published generation per store rules.
2. Read metadata and verify `formatVersion`, `recordId`, `generation`, and payload filename.
3. Verify the payload exists and actual size from `Files.size(...)` matches `length`.
4. Recompute the checksum and compare it with the metadata value.
5. Only decode and load the payload into application state after mandatory checks pass.

If any step fails, mark the generation invalid and fall back to your recovery policy—such as using the previously committed generation or restoring from a verified backup. Never auto-generate a default sidecar for a payload of unknown origin; doing so can mask mis-pairing or data corruption.

Verification principles:

- Validate length before allocating memory using metadata-supplied sizes; enforce a maximum bound to prevent corrupted files from causing excessive allocations.
- Normalize and constrain payload paths within the expected generation directory. Never let untrusted metadata specify arbitrary paths.
- Compare checksums as bytes or normalized hex strings, and specify the exact algorithm.
- Distinguish unreadable metadata, missing payload, size mismatch, and checksum mismatch to aid diagnostics.
- Log sufficient generation and logical path details for investigation, while avoiding logging sensitive payload contents.

## 8. Which Metadata Is the Source of Truth?

A system may hold multiple metadata copies: headers inside payloads, sidecars, global manifests, indexes, and transaction logs. Without an explicit precedence order, these copies can conflict and leave the application unsure which to trust.

Classify them:

| Metadata Type | Role | Handling When Lost or Corrupted |
|---|---|---|
| Format header inside payload | Required to decode content | If unreadable, the payload may be unusable |
| Generation-describing sidecar | Pairs payload with version and checks | May recover from backup/manifest if sufficient basis exists; otherwise mark generation unverified |
| Checksum | Detects content errors | Can be recomputed if payload is trusted and checksum rules are known; cannot independently prove payload was originally valid |
| Index or cache | Accelerates lookups | Usually regenerable from primary data |
| Commit marker or publication manifest | Identifies the version considered complete | Must recover via journal or prior generation; do not infer from latest filename |
| Backup catalog | Helps locate backup snapshots | Can be rebuilt from backup inventory if formats and relationships are verified |

The source of truth should be the data designated authoritative by design. For example, payload is the source of truth for content; metadata is the source of truth for format version and pairing rules; indexes are merely derived data. A commit marker identifies which generation was published, not that contents are uncorrupted; readers must still verify checksums.

## 9. Locking and Concurrent Updates

If two processes update payload and sidecar concurrently, they can create mismatched generations or metadata without coordination. In-JVM locks such as `synchronized` do not coordinate independent processes.

For shared file stores, define:

- Lock scope: locking a single record, a generation, or the entire manifest.
- Lock acquisition timing: before reading the base version or only before publishing.
- Write rules: new generations have unique names; writers never overwrite published generations.
- Conflict checks: writers must verify the base version is still the version they read.
- Readers: can read immutable generations without holding long locks, provided generations are not garbage-collected while readers use them.

`FileLock` via `FileChannel` can assist inter-process locking, though behavior depends on OS and filesystem; locks are typically advisory. All participating processes must follow the same protocol. If a garbage collector cleans up old generations, it must ensure it does not delete generations currently in use by readers; locks, leases, retention windows, or explicit reference tracking may be needed.

## 10. Backups and Restores Must Preserve a Single Snapshot

When sidecar and payload belong to the same generation, backups must copy them as one logical unit. If a backup copies the payload at time T1 and the sidecar at T2 after a writer published a new version, the backup can pair two different versions.

Ways to reduce risk:

1. Back up committed immutable generations instead of copying files actively being written.
2. Record the generation ID and snapshot manifest in the backup catalog.
3. If an active directory must be backed up, use locks or storage-supported consistent snapshots.
4. After backing up, verify sizes and checksums; periodically test-restore into a separate directory.
5. Retain previous generations long enough for readers and recovery processes to complete.

A backup is only useful if it can be restored and verified. A copy containing all filenames yet missing a sidecar, missing a commit marker, or failing checksum verification is not a valid snapshot.

## 11. Directory Organization and Naming

Filenames should express relationships without relying on filenames as the sole proof of version. You can organize by logical ID and generation:

```text
store/
  objects/
    customer-42/
      generations/
        gen-000042/
          data.bin
          metadata.properties
          COMMITTED
        gen-000043/
          data.bin
          metadata.properties
          COMMITTED
  manifests/
    catalog.json
  temporary/
  backups/
```

Helpful rules:

- Use unique generation names; never reuse the name of a previously published generation.
- Place temporary files on the same filesystem as the intended destination so moves have a chance of being atomic.
- Never derive sidecar names from unvalidated strings that could escape the data directory.
- Separate temporary and backup directories so cleanup jobs do not accidentally delete published data.
- Clearly define how to identify uncommitted directories, old generations, and expired backups.
- If a global manifest exists, record referenced generations and how to detect manifest corruption.

## 12. Testing Failure Scenarios

Testing only the case where both payload and sidecar write successfully is insufficient. Test all potential interruption points:

1. Kill the process after the temporary payload finishes writing but before metadata is written.
2. Kill the process after metadata is written but before the generation is committed.
3. Create a sidecar with a different generation from the payload.
4. Flip one byte in the payload to verify checksum detection.
5. Truncate the payload or alter the `length` field to verify readers reject mismatched data.
6. Delete the sidecar, commit marker, or manifest and test recovery policy.
7. Run two concurrent writers to test generation and publication conflicts.
8. Back up during active updates, then restore and verify the snapshot.
9. Simulate disk full, permission errors, and file move failures.
10. Verify `ATOMIC_MOVE` and file sync behavior on the actual deployment OS and filesystem.

Process-kill tests are not equivalent to power-loss tests. If durability requirements cover OS crashes or power outages, verify sync ordering and storage device limitations as well.

## 13. Model Selection Checklist

- [ ] Identify which payload is primary data and which metadata is mandatory for decoding.
- [ ] Classify metadata into headers, sidecars, manifests, indexes, checksums, or commit state.
- [ ] Choose inline storage when metadata is small, tightly coupled, and always needed with the payload.
- [ ] Choose a sidecar when metadata is independently useful or has a different lifecycle from the payload.
- [ ] Attach `recordId` and `generation` to prevent version mismatching.
- [ ] Verify `length` and checksum before using critical payloads.
- [ ] Design an explicit publish/commit point; do not treat multiple separate renames as a joint transaction.
- [ ] Define the source of truth and how derived metadata is rebuilt.
- [ ] Use locks or coordination mechanisms when multiple processes write.
- [ ] Back up payload, sidecar, and manifest from the same snapshot.
- [ ] Periodically test-restore and verify data after recovery.
- [ ] Test interruption points and filesystem behavior on the deployment platform.

## 14. Self-Check

1. When should metadata be placed in the data file's header instead of creating a sidecar?
2. Why can two files `data.bin` and `data.meta` sharing the same filename prefix still belong to two different generations?
3. What kinds of errors can a checksum detect, and why does it not by itself prove data origin?
4. If the process stops after a new payload is written while the sidecar remains old, what should the reader do?
5. Why do two separate `ATOMIC_MOVE` operations not form an atomic transaction for a file pair?
6. How does a commit marker or manifest help readers identify a completed version?
7. Why can backing up payload and sidecar at two different times create an invalid snapshot?

Choosing data files and companion metadata files is a decision about storage models and recovery workflows. Inline storage lets a single file carry the information needed to read itself; sidecars and manifests aid managing large data or independent metadata. When splitting them, the application must link files via ID and generation, verify length and checksums, and publish a version only after all components are ready. A sound design detects partial-write states, preserves the previous valid version, and recovers data according to testable rules.
