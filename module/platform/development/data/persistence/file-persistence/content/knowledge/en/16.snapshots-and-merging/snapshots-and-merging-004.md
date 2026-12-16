# Writing and Publishing a Snapshot as a New Data Generation

As a file-based data store grows large, an application often needs to consolidate many small records, segments, or changes into a complete snapshot. A snapshot represents a data state at a defined generation. Instead of modifying a batch of files in place while readers are using them, the writer creates a new generation, writes and thoroughly verifies its contents, and then publishes a manifest or pointer so readers switch to the new generation.

The critical point is that **snapshot publication happens only after all data of the new generation is ready**. Readers must see a complete generation, never a half-written directory or a mix of segments from two different generations. If the process stops before publication, the new generation is merely unreferenced data that can be recovered or cleaned up later.

This lesson covers organizing immutable generations, writing segments and manifests, publishing the `CURRENT` pointer, coordinating multiple writers, keeping readers on a consistent snapshot, and recovering after crashes. The content applies to durable file-based persistence in Java, where `Path`, `Files`, `FileChannel`, checksums, locks, and atomic moves work together.

## 1. What Are Snapshots and Generations?

A snapshot is a collection of data defined as a consistent state. A generation is the version identifier of that snapshot. A generation typically contains:

- Data files or segments.
- A manifest describing the file list, sizes, checksums, and record counts.
- Generation info, schema version, and parent generation.
- A watermark or sequence indicating how far changes have been included in the snapshot.
- A completion status distinguishing a verified snapshot from a directory still under construction.

For example, an application has transaction files and wants to create a consolidated snapshot:

~~~text
storage/
├── generations/
│   ├── gen-000041/
│   │   ├── records-0001.dat
│   │   ├── records-0002.dat
│   │   └── manifest.json
│   └── gen-000042/
│       ├── records-0001.dat
│       ├── records-0002.dat
│       ├── records-0003.dat
│       └── manifest.json
└── CURRENT
~~~

`CURRENT` points to the currently published generation. Readers read `CURRENT` once, identify the generation, and read only the files listed by that generation's manifest. Writers can build `gen-000043` while readers still use `gen-000042`; until `CURRENT` is republished, `gen-000043` is not yet the active snapshot.

A published generation should be treated as immutable. If data needs to change, create a new generation instead of modifying segments of a generation currently used by readers.

## 2. Why Separate Writing Data from Publication?

Suppose the application writes a new snapshot directly into the active directory:

~~~text
Reader opens records-0001.dat
Writer overwrites records-0001.dat
Writer creates records-0002.dat
Reader opens records-0002.dat
~~~

The reader may receive part old data and part new data. If the writer is stopped mid-way, the active directory may hold an incomplete set of files.

A generation-based design separates two phases:

1. **Prepare:** create a new generation and write all contents in an unreferenced area.
2. **Publish:** update a small publication point to switch readers to the new generation.

Diagram:

~~~text
Generation 41 is active
          |
          v
Create separate generation 42
          |
          v
Write segments + manifest
          |
          v
Force and verify contents
          |
          v
Publish CURRENT -> generation 42
          |
          v
New readers use generation 42
Old readers finish with generation 41
~~~

If the process stops before the publish step, `CURRENT` still points to generation 41. Generation 42 may exist on disk, yet readers do not treat it as current. This allows recovery to distinguish committed data from partially prepared data.

## 3. Recommended Directory Structure

A layout can be organized as follows:

~~~text
storage/
├── .locks/
│   └── publish.lck
├── generations/
│   ├── gen-000041/
│   │   ├── data-0001.bin
│   │   ├── data-0002.bin
│   │   └── manifest.json
│   └── gen-000042/
│       ├── data-0001.bin
│       ├── data-0002.bin
│       └── manifest.json
├── pointers/
│   └── CURRENT.prev
└── CURRENT
~~~

Role of each area:

| Component | Role |
|---|---|
| generations/ | Holds immutable snapshots by generation |
| .locks/publish.lck | Stable lock coordinating publishers |
| CURRENT | Pointer to the active generation |
| pointers/CURRENT.prev | Previous pointer copy to aid recovery if policy uses a backup pointer |
| manifest.json | Describes the contents of a generation |

All areas must reside within the chosen and tested filesystem scope. If an atomic move is needed for `CURRENT`, the temporary file for `CURRENT` must sit in the same directory as `CURRENT`. If a generation directory needs to be renamed, the temporary and target directories must also be on the same filesystem; however, dependency on atomic directory rename can be avoided by writing the generation into a separate unreferenced directory and publishing only after completion.

The lock file must not be replaced alongside generations. It has a stable lifecycle separate from data that may be newly written.

## 4. Designing the Generation Manifest

The manifest is the authoritative description of the files belonging to the snapshot:

~~~json
{
  "manifestVersion": 1,
  "generation": 42,
  "parentGeneration": 41,
  "createdAt": "2026-12-09T04:00:00Z",
  "schemaVersion": 3,
  "normalizationVersion": 2,
  "includedThroughSequence": 981250,
  "recordCount": 125000,
  "segments": [
    {
      "path": "data-0001.bin",
      "size": 8388608,
      "recordCount": 50000,
      "sha256": "..."
    },
    {
      "path": "data-0002.bin",
      "size": 12582912,
      "recordCount": 75000,
      "sha256": "..."
    }
  ]
}
~~~

Important fields:

- `manifestVersion`: version of the manifest structure.
- `generation`: identifier of the new snapshot.
- `parentGeneration`: source snapshot or prior generation.
- `schemaVersion`: data format version.
- `includedThroughSequence`: watermark of the log or change stream included in the snapshot.
- `recordCount`: expected number of records.
- `segments`: list of files, sizes, record counts, and checksums.

The manifest should be serialized in a stable format with an explicit encoding such as UTF-8. Per-segment checksums detect missing or corrupted files. If the manifest itself also needs verification, store its checksum externally or use framing with a separate checksum; do not place a self-referential checksum inside the very content it hashes without explicitly defining exclusion rules for that field.

Do not rely solely on directory names to conclude a generation is valid. Readers must verify the manifest, listed segments, and cross-component constraints.

## 5. Choosing Generation IDs and Avoiding Collisions

A generation ID must be unique within the data store and comparable under defined rules. Options include:

- Monotonically increasing sequence issued under the publish lock.
- Sequence combined with a UUID to avoid collisions across multiple hosts or writers.
- Unique random ID paired with a `logical sequence` field in the manifest.

Do not use system wall-clock time as a unique identifier if two creations could occur within the same timestamp resolution or if the clock jumps backward.

Example generation name:

~~~text
gen-000042-op-7f3a9c
~~~

Sequence 42 gives logical ordering; the operation ID identifies the specific build attempt. The manifest must record both values. Never reuse an existing generation name, even if the directory appears empty or unreferenced by `CURRENT`.

## 6. Choosing Consistent Data Sources to Build a Snapshot

Snapshots are often built by merging a prior generation with new changes. The input set must be clearly defined:

- Base generation.
- Applied journal or append log.
- Start and end sequences.
- Rules for handling tombstones/deletes.
- Rules for handling duplicate keys or conflicting records.

For example, if the base generation is 41 and the log has reached sequence 981250, snapshot 42 must explicitly record that it includes changes through sequence 981250. Entries with higher sequences must remain in the log or go into the next snapshot.

If writers continue appending while the snapshot is being built, a clear watermark is needed. You can:

1. Acquire a short lock to capture the base generation and log watermark.
2. Build the snapshot from immutable data up to that watermark.
3. Before publishing, acquire an exclusive lock and recheck the current generation and log state.
4. If new changes occurred, replay the log portion after the watermark, or abort and rebuild per policy.
5. Publish only when all required changes are covered or guaranteed to continue replaying after the snapshot.

Without a journal sequence or mechanism for capturing immutable inputs, you cannot prove a snapshot represents a consistent point in time simply by scanning directories.

## 7. Resolving Merge Conflicts

When multiple sources can contain the same record key, merge rules must be defined upfront. Common strategies:

| Strategy | Handling | Condition |
|---|---|---|
| Last sequence wins | Pick record with higher sequence | Sequences are trustworthy and unique |
| Version compare | Compare record generation/version | Tie-breaking rules exist for equal versions |
| Reject conflict | Stop build if same key has different content | Requires manual handling or repair |
| Domain merge | Merge fields per business rules | Fields have deterministic merge operators |
| Tombstone wins | Delete carries explicit version/sequence | Must prevent old records from resurrecting deleted data |

Do not use file reading order or `HashMap` iteration order as the rule for picking the latest record. Filesystem order is not a stable business order.

The manifest should record the watermark and merge version policy. If a merge is non-deterministic or encounters two records with the same sequence yet different content, stop and report a conflict rather than picking arbitrarily.

## 8. Writing Segments into a New Generation

Create a new generation directory with a never-before-used name. Because this directory is not referenced by `CURRENT`, readers do not open it. Final segments can be written directly inside the new generation directory, provided all writers obey lock/generation IDs and do not publish prematurely.

Example of writing and forcing a segment:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeForced(Path file, byte[] content)
        throws IOException {
    Path parent = file.getParent();
    if (parent == null) {
        throw new IOException("Segment has no parent directory");
    }
    Files.createDirectories(parent);

    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written <= 0) {
                throw new IOException("Segment write made no progress");
            }
        }
        channel.force(true);
    }
}
~~~

`CREATE_NEW` prevents accidentally overwriting an existing segment. If the name already exists, treat it as a collision or a prior build needing recovery, rather than truncating it. The function above assumes `content` is already serialized; for large data, stream or batch writes instead of allocating the entire `byte[]` on the heap.

Force each segment before listing it in the manifest. If buffered streams are used, flush buffers before forcing the underlying channel; closing a stream does not substitute for a force policy.

## 9. Computing Checksums and Verifying Segments

After writing a segment, compute the checksum over actual file contents or incrementally during writes using an ordered digest. For critical data, reading the file back and computing an independent digest helps catch serialization or write errors.

Streaming SHA-256 example:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path file)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return digest.digest();
}
~~~

Checksums do not authenticate origin if an attacker can modify both segment and manifest. If tampering protection is needed, use a MAC or digital signature and protect the private key.

Beyond checksums, verify:

- Actual size equals manifest size.
- Decodable record count equals `recordCount`.
- Every record has a valid schema and checksum.
- No disallowed duplicate IDs exist.
- Record watermarks do not exceed snapshot bounds.
- All relative paths remain within the generation directory.

## 10. Writing the Manifest After All Segments Finish

The manifest should be written last within a generation. Sequence:

1. Write all segments.
2. Force each segment.
3. Read back or verify checksums and record counts.
4. Serialize the manifest.
5. Write the manifest to a new file using `CREATE_NEW`.
6. Force the manifest.
7. Read back the manifest and verify its structure.
8. Only then mark the generation as a candidate ready for publication.

If the process stops before step 6, the generation directory may contain segments without a complete manifest. Recovery must not treat that directory as a valid snapshot.

The manifest is the contract between writer and reader. Readers should not list every file in a generation and treat them all as data; they must read only the segment list authenticated by the manifest. Thus, temporary files or diagnostic artifacts are not misinterpreted as records.

## 11. Publishing the Snapshot via CURRENT

`CURRENT` is a small publication point. It can store generation ID, manifest path, sequence, and manifest checksum:

~~~json
{
  "pointerVersion": 1,
  "publishSequence": 42,
  "generation": "gen-000042-op-7f3a9c",
  "manifest": "generations/gen-000042-op-7f3a9c/manifest.json",
  "manifestSha256": "..."
}
~~~

The writer creates `CURRENT.tmp` in the same directory as `CURRENT`, writes full content, forces it, and requests an atomic move to replace `CURRENT`. Readers open `CURRENT` once and use the pointer read for the entire request or snapshot open.

~~~text
CURRENT -> generation 41

Writer prepares generation 42
  - segments written
  - manifest forced
  - checksums verified

Writer writes CURRENT.tmp -> force
Writer atomic moves CURRENT.tmp -> CURRENT

CURRENT -> generation 42
~~~

The logical commit point is when the new pointer is published under the protocol. Before that point, readers continue using the old generation. After that point, new readers use the new generation.

## 12. Writing and Replacing CURRENT in Java

The following example writes the pointer to a temporary file and requests an atomic move:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishPointer(Path current, byte[] pointerBytes)
        throws IOException {
    Path absolute = current.toAbsolutePath().normalize();
    Path parent = absolute.getParent();
    if (parent == null) {
        throw new IOException("CURRENT has no parent directory");
    }
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(
            parent, ".CURRENT-", ".tmp");
    boolean moveAttempted = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(pointerBytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Temporary CURRENT write made no progress");
                }
            }
            channel.force(true);
        }

        moveAttempted = true;
        Files.move(
                temp,
                absolute,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Filesystem does not support atomic move for CURRENT", e);
    } finally {
        if (!moveAttempted) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

The example illustrates write and publication order. With `ATOMIC_MOVE`, other move options are ignored under the Java NIO contract, and the provider determines behavior when the target already exists. Therefore, test replacing `CURRENT` on the actual provider. If atomic move is unsupported, do not silently fall back to copy/delete while still treating publication as atomic.

If the move was attempted and threw another `IOException`, the state may require reconciliation. Do not immediately delete `temp` or mark failure without checking the actual `CURRENT` file. Compare pointer contents, `publishSequence`, and manifest digest to determine whether the new pointer was published.

## 13. Atomicity Does Not Mean Durability

An atomic move protects how the namespace switches a name to new content according to semantics supported by the provider. It does not by itself prove all metadata is durable after power loss.

Distinguish:

- Forcing segments: requests file contents and metadata to be synced under the API contract.
- Forcing the manifest: requests the manifest to be synced before publication.
- Atomic move of `CURRENT`: prevents readers from seeing a half-written pointer if supported by the provider.
- Directory entry durability: directory metadata after creation/rename must be durably persisted; Java NIO has no portable API to force directories across all platforms.

If strong guarantees across power loss are required, verify the filesystem, mount options, hardware, and platform sync mechanisms. Native APIs or a dedicated storage engine may be needed to sync directory metadata. Do not claim power-loss durability merely because `FileChannel.force(true)` and `ATOMIC_MOVE` returned normally.

## 14. Readers Opening a Consistent Snapshot

Readers should:

1. Read `CURRENT` exactly once.
2. Verify pointer version and checksum.
3. Identify the generation and manifest path.
4. Check that the manifest path lies beneath the permitted root.
5. Read and verify the manifest.
6. Open the segments listed in the manifest.
7. Keep the generation ID in the request context until completion.

Do not reread `CURRENT` midway through a multi-segment query. If a reader reads `CURRENT` the first time and gets generation 41, then reads it a second time and gets generation 42, it may combine segments from two snapshots.

A simple pattern is creating a `SnapshotHandle` object:

~~~java
record SnapshotHandle(
        long publishSequence,
        String generation,
        Path generationDirectory,
        SnapshotManifest manifest) {
}
~~~

`SnapshotHandle` represents a specific generation. All reads within a request use the same handle. If readers need to hold data for a long time, the system must have a policy retaining old generations until no readers are using them.

## 15. Coordinating Multiple Publishers

Two writers building snapshots concurrently may read the same base generation and compute the same next sequence. If both publish without coordination, the second writer may overwrite the first writer's pointer or publish a snapshot based on a stale base.

Use a dedicated, stable lock file for publishers:

~~~text
.locks/publish.lck
        |
        +--> Publisher A acquires lock
        |       reads CURRENT = generation 41
        |       builds and publishes generation 42
        |       releases lock
        |
        +--> Publisher B acquires lock
                reads CURRENT = generation 42
                builds and publishes generation 43
                releases lock
~~~

If building a snapshot takes time, a candidate can be built outside the lock after capturing the base generation and watermark. Before publishing, acquire the exclusive lock, reread `CURRENT`, and verify the base/watermark. If they changed, rebase the candidate, replay new logs, or abort and rebuild.

Do not lock only the `CURRENT` move step. If two publishers compute generation IDs, merge inputs, or watermarks outside the lock, a short publish lock may not be enough. The protocol must clearly define what can run in parallel and what must be revalidated under the lock.

## 16. Combining Local Locks and FileLock

Within one JVM, use `ReentrantLock` or `synchronized` to avoid multiple threads calling `FileChannel.lock` on overlapping regions. Across JVMs, use `FileLock` on a stable lock file:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class SnapshotPublisher {
    private final Path lockPath;
    private final ReentrantLock localLock = new ReentrantLock();

    SnapshotPublisher(Path lockPath) {
        this.lockPath = lockPath.toAbsolutePath().normalize();
    }

    void publish(IOAction action) throws IOException {
        localLock.lock();
        try {
            Files.createDirectories(lockPath.getParent());
            try (FileChannel channel = FileChannel.open(
                         lockPath,
                         StandardOpenOption.CREATE,
                         StandardOpenOption.WRITE);
                 FileLock processLock = channel.lock()) {
                action.run();
            }
        } finally {
            localLock.unlock();
        }
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
~~~

In a multi-resource system, `localLock` must be shared or managed via a registry/striping; do not create a separate `ReentrantLock` per instance accessing the same publish lock. Do not rename or delete the lock file while processes may hold the channel.

`FileLock` is a coordination mechanism backed by the provider and OS. On many platforms it is advisory; all publishers must follow the same lock protocol. Network filesystems must be tested separately.

## 17. Recovering After a Crash Before Publish

If the process stops while building a generation, `CURRENT` still points to the previous snapshot. On restart:

1. Read `CURRENT` and verify the pointer.
2. Read the manifest of the referenced generation.
3. Verify segments and checksums.
4. If valid, use that generation as the active snapshot.
5. Find generations not referenced by `CURRENT` or backup pointers.
6. Mark them as orphan candidates; do not automatically publish them simply because their sequence is higher.
7. Clean up orphans only after confirming no operation is running and retention allows it.

A generation with a higher sequence does not mean it was committed. It may be a candidate interrupted mid-write or one a publisher finished building without publishing.

## 18. Recovering When CURRENT Is Missing or Corrupted

`CURRENT` is a critical control point, so a fallback strategy should exist:

- Maintain the previous pointer under a safe protocol.
- Use two alternating pointer slots, each with sequence and checksum.
- Keep generation manifests immutable and verifiable.
- Have a manual recovery procedure if no valid pointer remains.

With two pointer slots, the reader checks both, verifies checksums and referenced generations, and selects the highest `publishSequence` among valid slots. If two slots share the same sequence yet have different contents, stop and report a conflict.

Do not scan directories and choose the generation with the largest name as active without evidence it was published. Only a valid pointer/commit record identifies the published snapshot.

If `CURRENT` is corrupted while `CURRENT.prev` is valid, you can roll back to the previous generation after verifying its full manifest and segments. Log the pointer rollback and preserve corrupted artifacts for investigation.

## 19. Post-Incident State Matrix

| CURRENT | New Generation | Interpretation | Action |
|---|---|---|---|
| Points to old generation, valid | Does not exist | Crash before creation | Use old generation |
| Points to old generation, valid | Directory missing segments/manifest | Incomplete build | Use old; quarantine or clean up candidate later |
| Points to old generation, valid | New generation complete | Unpublished candidate | Use old; resume publish only if operation record remains valid |
| Points to new generation, valid | New generation complete | Publish committed | Use new generation |
| Points to new generation, bad manifest | New generation corrupted | Pointer references unusable snapshot | Try valid backup pointer; if none, stop and recover |
| `CURRENT` missing/corrupted | Valid backup pointer exists | Primary pointer failed | Verify backup and recover per policy |
| Both `CURRENT` and backup corrupted | Multiple generations exist | Commit point undetermined | Stop; do not auto-select highest generation |

Do not clean up old data before confirming the new pointer and new manifest can be read back. Keeping the prior generation is part of rollback capability.

## 20. Retaining Old Generations for Active Readers

After `CURRENT` switches to a new generation, readers that opened the old generation may still be reading. Deleting the old directory immediately can cause readers to fail when opening the next segment.

Strategies:

- Readers hold a shared `FileLock` on a lock file throughout the lifetime of `SnapshotHandle`; publishers use an exclusive lock during cleanup.
- Reference counting within one JVM combined with an inter-process mechanism if multiple processes read.
- Grace period: retain old generations longer than a defined maximum read duration.
- Snapshot pin files with unique IDs; cleanup deletes only generations with no valid remaining pins.

Heap-only reference counting is insufficient if readers run in other processes. If using pin files, handle process crashes so stale pins do not retain data forever. If using `FileLock`, remember the lock attaches to a stable lock file, not to the data generation that may be deleted.

## 21. Safe Cleanup and Retention

Cleanup may delete a generation only when:

1. It is not the generation referenced by `CURRENT`.
2. It is not a fallback generation that must be retained.
3. No reader or process still pins the generation.
4. The retention window per policy has elapsed.
5. Required manifests and backups are stored safely elsewhere.
6. Locks or coordination prevent publishers/readers from creating new references during deletion.

Do not delete a directory merely because its name has a `.tmp` suffix without checking operation records and age. Another process may still be building the candidate. Statuses like `BUILDING`/`READY`/`ORPHAN` can be stored in metadata, though that metadata must also follow write and recovery rules.

## 22. Publishing Snapshots and Updating Indexes

If the application maintains an in-memory index, the index must be tied to a generation:

~~~text
CURRENT -> generation 42
             |
             +--> build in-memory index for 42
             |
             +--> publish IndexSnapshot(generation=42)
~~~

Do not publish index generation 42 before `CURRENT` and generation 42 data are confirmed committed. If the process stops after `CURRENT` is published but before the new index is published, the next startup can rebuild the index from generation 42.

During updates, readers need a consistent snapshot pair: data generation and index generation must match. If the index is still on generation 41 while the data pointer has moved to 42, the application should continue serving snapshot 41 if that data is still retained, or temporarily report not `READY` for queries depending on the new index.

## 23. Testing the Build and Publish Process

A test suite should inject faults at every boundary:

- Stop right after creating the generation directory.
- Stop mid-segment write.
- Stop after forcing segments but before the manifest.
- Stop mid-manifest write.
- Stop after forcing the manifest but before `CURRENT.tmp`.
- Stop after forcing `CURRENT.tmp` but before the move.
- `CURRENT` move returns an error; restart and probe pointer state.
- Stop after move but before recording operation `COMMITTED`.
- Two publishers starting concurrently from the same base generation.
- Writer appending logs while the snapshot is building.
- Reader holding old generation while publisher switches `CURRENT`.
- Cleanup running while a reader still holds a snapshot open.
- `CURRENT` corrupted, missing, or bad checksum.
- A segment missing, wrong size, or wrong digest.
- Manifest pointing outside the generation directory.
- Filesystem lacking `ATOMIC_MOVE` support.

For each test, verify readers see only complete generations, committed snapshots recover properly, and unpublished generations are never mistakenly selected.

## 24. Validating Manifests and Safe Paths

The manifest is input data, so it must be validated:

- Generation ID matches format and contains no path separators.
- Segment paths are relative paths without `..` components.
- Resolved paths stay within the generation directory.
- Symbolic links outside policy are rejected.
- Segment counts, record counts, and sizes are within limits.
- Checksums have valid algorithms and lengths.
- Schema version is supported.
- Watermarks do not regress or exceed valid sequences.

Do not concatenate strings from the manifest directly into paths without verification. Example:

~~~java
Path generationRoot = generationDir.toAbsolutePath().normalize();
Path segment = generationRoot.resolve(relativeSegment).normalize();

if (!segment.startsWith(generationRoot)) {
    throw new IOException("Segment path escaped generation");
}
~~~

This containment check must accompany symbolic link policies and directory permissions. `Path.startsWith` checks normalized path components; it does not prevent TOCTOU if targets are modified after the check.

## 25. Observing Snapshot Progress

Record metrics and logs per generation:

| Metric | Purpose |
|---|---|
| snapshot_build_duration | Snapshot build time |
| snapshot_publish_duration | Pointer publication time |
| snapshot_generation | New generation |
| snapshot_parent_generation | Source generation |
| snapshot_record_count | Record count |
| snapshot_bytes_written | Total bytes written |
| snapshot_segments | Number of segments |
| snapshot_checksum_failures | Checksum failure count |
| snapshot_retries | Rebase/retry count |
| snapshot_orphans | Unreferenced generations count |
| active_readers_by_generation | Readers/pins per generation |

Logs should include operation ID, generation, parent generation, watermark, publish status, and failure cause. Do not log sensitive record payloads.

## 26. Common Mistakes

- **Overwriting the active snapshot:** readers may observe a half-old, half-new dataset. Write a separate new generation.
- **Publishing CURRENT before segments finish:** readers may point to missing files. Force and verify the entire generation first.
- **Choosing generations solely by directory name:** an unpublished candidate may have the highest sequence. Rely on pointers/commit records.
- **Reading CURRENT multiple times per request:** a request may mix two generations. Read once and hold a `SnapshotHandle`.
- **Two publishers without locking:** may overwrite pointers or publish candidates from stale bases. Use a stable publish lock and revalidate base.
- **Deleting old generations right after publish:** old readers may still use them. Use pins, shared locks, or grace periods.
- **Treating atomic move as power-loss durability:** namespace atomicity and power-loss persistence are different properties.
- **Silently falling back to copy/delete when atomic move fails:** changes publication semantics without a matching recovery protocol.
- **Omitting watermarks:** impossible to know how far logs were included, risking missed or duplicated changes.
- **Merging by filesystem order:** produces non-deterministic results. Use sequence/version and explicit conflict rules.
- **Cleaning up orphans immediately on startup:** may delete candidates belonging to an ongoing operation. Verify status and locks first.

## 27. Recommended Operational Workflow

A snapshot generation workflow can proceed as follows:

1. Acquire the stable publish lock or capture base generation and watermark per protocol.
2. Create a unique generation ID and unreferenced directory.
3. Read the base snapshot and changes up to the chosen watermark.
4. Merge according to sequence/version and defined conflict rules.
5. Write each segment using `CREATE_NEW`.
6. Force segments, read back, and verify checksums/record counts.
7. Write the manifest last, force, and verify.
8. If built outside the lock, acquire the publish lock and confirm base generation/watermark remain valid.
9. Write `CURRENT.tmp` in the same directory as `CURRENT` and force contents.
10. Publish `CURRENT` via a tested atomic move.
11. If the move outcome is ambiguous, reconcile `CURRENT` and the manifest before retrying.
12. New readers read `CURRENT` once and open the exact generation.
13. Retain old generations for active readers and pointer fallback.
14. Clean up unreferenced generations after retention and pin checks.

If the filesystem does not support atomic moves or durability requirements exceed what portable Java NIO provides, use a publication mechanism verified for the target platform or another storage engine. Never silently downgrade while claiming the same guarantees.

## Conclusion

Writing a snapshot as a new generation decouples data preparation from publication time. Write segments into an unreferenced generation directory, force and verify each file, write a complete manifest, and then publish a small pointer such as `CURRENT` via a tested atomic move protocol. Readers read the pointer once and stay on the same generation throughout the operation; publishers coordinate using a stable lock file; recovery chooses only generations referenced by a valid pointer; and cleanup retains old snapshots until no readers use them. This structure ensures crashes before publish leave uncommitted candidates, while crashes after publish can be recovered by verifying the pointer and manifest.
