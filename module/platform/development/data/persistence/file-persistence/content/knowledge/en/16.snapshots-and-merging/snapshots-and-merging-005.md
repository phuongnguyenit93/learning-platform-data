# Validating a Snapshot Before Replacing the Active Version

A snapshot is a consistent capture of data at a defined generation. It may consist of multiple segments, indexes, a manifest, schema metadata, and auxiliary files. Before replacing the currently active snapshot, the application must prove that the new version is complete, readable, free of broken references, and compatible with the program version that will open it.

The mere existence of a snapshot directory or valid checksums on a few files is not enough to conclude a snapshot is usable. A snapshot may be missing a segment, an index may point past EOF, two files may belong to different generations, or structurally valid data may violate business constraints. Publishing such a version as active can prevent the application from starting or cause it to return inconsistent data.

This lesson covers creating a consistent snapshot, validating the manifest and individual files, verifying records/indexes, checking business rules and schema compatibility, and publishing via a generation-controlled active pointer. The core rule is to switch the active pointer only after the snapshot has been fully validated and still builds upon the exact base generation.

The examples use `record` and `HexFormat`, requiring Java 17 or later. `CRC32C` has been available since Java 9.

## 1. A Snapshot Is a Generation-Scoped Dataset

A snapshot should be treated as an immutable unit rather than a directory of loose files. Example:

~~~text
store/
  snapshots/
    snapshot-000041/
      manifest.json
      segments/
        segment-000101.dat
        segment-000102.dat
      index/
        records.idx
      metadata/
        schema.json
    snapshot-000042/
      manifest.json
      segments/
      index/
      metadata/
  current.manifest
  publish.lock
~~~

`snapshot-000041` and `snapshot-000042` are two separate generations. `current.manifest` identifies the snapshot currently used by the application. `publish.lock` is a stable lock file allowing processes to coordinate when changing the active pointer.

Each snapshot should have:

- A unique snapshot ID.
- A monotonically increasing generation within the store scope.
- The base generation from which the snapshot was built or merged.
- Schema version and record/index format versions.
- A complete list of files belonging to the snapshot.
- Size and checksum of each file.
- Record counts or statistics needed to check completeness.
- A completion status published after all files are written and verified.

A published snapshot must be immutable. If data needs modification, create a new generation. Modifying a segment inside an active snapshot defeats checksums, manifests, and reader snapshot isolation.

## 2. What the Manifest Describes for Validation

The manifest is the contract between snapshot writer, validator, reader, and recovery. Illustrative example:

~~~json
{
  "formatVersion": 1,
  "snapshotId": "snap-000042",
  "generation": 42,
  "baseGeneration": 41,
  "schemaVersion": 3,
  "createdAt": "2026-12-09T02:15:00Z",
  "files": [
    {
      "path": "segments/segment-000101.dat",
      "size": 1048576,
      "sha256": "..."
    },
    {
      "path": "index/records.idx",
      "size": 81920,
      "sha256": "..."
    },
    {
      "path": "metadata/schema.json",
      "size": 512,
      "sha256": "..."
    }
  ],
  "recordCount": 25000,
  "complete": true
}
~~~

The manifest must be serialized in a versioned format with a strictly controlled parser. If using JSON, specify handling for required fields, unknown fields, integers, Unicode, and duplicate properties. Do not use a parser that permits duplicate keys and silently keeps the last value.

The manifest should not contain its own checksum directly inside itself, as that creates a circular dependency. Store the manifest checksum in the active pointer, in a separate commit marker file, or in signed metadata. If origin authentication of the snapshot is required, use HMAC/digital signatures over a canonical representation; plain SHA-256 only detects differences against a trusted digest.

`complete: true` is merely a declaration. The validator must still verify every file and the entire structure. A completion marker can be written last so recovery distinguishes partial staging from a closed snapshot, but it does not replace content validation.

## 3. Snapshot Validation Layers

Validation should be divided into independent layers so errors are clearly localized:

| Layer | Question to Answer | Error Example |
|---|---|---|
| Identity and format | Does the snapshot have a valid format and ID? | Unsupported magic/version |
| Completeness | Are all required files present? | Missing segment or index |
| File integrity | Do sizes and checksums match? | Truncated file or flipped byte |
| Structural integrity | Are records and indexes structurally valid? | Offset past EOF, bad CRC |
| Referential integrity | Do all references point to valid targets? | Index pointing to nonexistent segment |
| Semantic integrity | Does data satisfy business rules? | Duplicate unique ID, unbalanced totals |
| Generation consistency | Do components belong to the same snapshot? | New manifest with old index generation |
| Compatibility | Can the application version read the snapshot? | Schema version newer than reader supports |
| Publish readiness | Can the snapshot be safely activated? | Base generation has changed |

Do not collapse all errors into a single boolean result. Validation reports should specify the layer, file, related record/key, generation, and root cause so operations can decide whether to retry, rebuild, or quarantine.

## 4. Creating a Snapshot from a Consistent State

The validator can only verify the snapshot it receives. If a snapshot is built by copying mutating files one by one while writers keep writing, the result may mix multiple points in time:

1. Copy segment A at generation 20.
2. Writer commits generation 21.
3. Copy new index at generation 21.
4. The snapshot contains old segment A while the new index points to records absent from that copy.

To avoid this, the snapshot must be created from a consistent point. Common options:

- Hold an exclusive lock while fixing the generation and creating a copy, if copy duration is acceptable.
- Use immutable segments and capture committed manifest/index generations; segments never mutate once sealed.
- Use filesystem snapshots or volume snapshots with verified consistent semantics.
- Checkpoint the journal/WAL and build the snapshot from the checkpoint generation, retaining logs needed for changes after the checkpoint.
- Use copy-on-write or versioned files so readers and snapshots share references to immutable objects.

`Files.copy` on individual files does not automatically create an atomic snapshot of an entire directory. If files are interrelated, a protocol must ensure they belong to the same generation.

## 5. Pre-Publish Validation Pipeline

An easily verifiable pipeline may look like:

~~~mermaid
flowchart TD
    A[Receive staging snapshot] --> B[Close writer and create manifest]
    B --> C[Check identity, schema, and completeness]
    C --> D[Check size and checksum of each file]
    D --> E[Parse records, indexes, and references]
    E --> F[Check business rules]
    F --> G[Check reader compatibility]
    G --> H{All checks PASS?}
    H -- No --> I[Keep old active, quarantine staging]
    H -- Yes --> J[Seal immutable snapshot]
    J --> K[Acquire publish lock and check base generation]
    K --> L[Atomically replace active pointer]
    L --> M[Read back active pointer and verify]
~~~

Pre-publish steps can take a long time without blocking readers using the active snapshot. Only the base generation check and active pointer replacement need protection by the publish lock.

## 6. Verifying File Lists and Paths

Manifests typically contain relative paths. The validator must reject absolute paths, `..` components, unexpected symbolic links, and disallowed file types. Never blindly join paths and open them immediately.

Principles:

- The snapshot root must be a staging directory controlled by the application.
- Each entry must be a relative, non-empty path without traversal.
- Reject symbolic links unless the snapshot format explicitly requires them.
- Accept only regular files for artifacts declared by the manifest.
- Verify all required files exist in the manifest and no unlisted files exist if policy requires a closed snapshot.
- Disallow two entries resolving to the same file after normalization.
- Limit file count, total bytes, and path lengths to prevent resource exhaustion.

Example checking relative paths and symlinks:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveSnapshotFile(Path snapshotRoot, String relativeName)
        throws IOException {
    if (relativeName == null || relativeName.isBlank()
            || relativeName.indexOf('\\') >= 0
            || relativeName.indexOf(':') >= 0) {
        throw new IOException("Snapshot path is not in canonical portable form");
    }
    Path relative = Path.of(relativeName);
    if (relative.isAbsolute()) {
        throw new IOException("Snapshot path must be relative");
    }
    for (Path part : relative) {
        if (part.toString().equals("..")) {
            throw new IOException("Parent traversal is not allowed");
        }
    }

    Path root = snapshotRoot.toRealPath();
    Path candidate = root.resolve(relative).normalize();
    if (!candidate.startsWith(root)) {
        throw new IOException("Snapshot path escaped its root");
    }

    Path current = root;
    for (Path part : root.relativize(candidate)) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Symbolic links are not allowed in snapshots");
        }
    }
    if (!Files.isRegularFile(candidate, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Snapshot artifact is not a regular file");
    }
    return candidate;
}
~~~

Path checking does not completely eliminate race conditions if another actor has permission to modify the staging directory concurrently. Snapshot staging should be owned by the service, disallowing writes by other writers after sealing; in environments with equally privileged adversaries, platform-safe file opening mechanisms and filesystem-level permissions are required.

To keep manifests portable across operating systems, mandate `/` as the path entry separator. The validator should reject backslashes and paths with drive/UNC prefixes even when running on POSIX before converting relative paths into `Path`. This prevents a manifest accepted on Linux from carrying a different meaning when validated on Windows.

## 7. Streaming Size and Checksum Verification

Do not load entire large files into RAM just to compute checksums. Stream using a fixed buffer and compare both size and digest against the manifest:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record FileDigest(long size, String sha256) {}

static FileDigest digestFile(Path file) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is unavailable", impossible);
    }

    long total = 0;
    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
            total = Math.addExact(total, count);
        }
    } catch (ArithmeticException overflow) {
        throw new IOException("File size overflow", overflow);
    }
    return new FileDigest(total, HexFormat.of().formatHex(digest.digest()));
}

static void verifyFile(
        Path file,
        long expectedSize,
        String expectedSha256) throws IOException {
    FileDigest actual = digestFile(file);
    if (actual.size() != expectedSize) {
        throw new IOException("Snapshot file size mismatch: " + file);
    }
    if (!actual.sha256().equalsIgnoreCase(expectedSha256)) {
        throw new IOException("Snapshot checksum mismatch: " + file);
    }
}
~~~

SHA-256 detects whether a file differs from the digest recorded in the manifest. If both file and manifest can be modified by the same actor, digests do not prove provenance or authenticity. For tamper resistance, sign the manifest or protect HMAC keys inside a separate trust domain.

## 8. Validating Records and Segments

Whole-file checksums only verify that bytes match the manifest. The validator still needs to parse each segment according to the record format:

- Magic and format version are valid.
- Header is complete, length is valid and within bounds.
- Key and payload decode under the specified charset/codec.
- Per-record checksum is valid.
- Records do not overlap or leave gaps violating the format.
- Sequence/transaction markers are valid and do not regress illegally.
- EOF lands on a record boundary or partial tails are handled per protocol.
- Record IDs and business keys satisfy uniqueness.

If segments may contain uncommitted tails, a finalized snapshot should not carry ambiguous tails. The writer needs to truncate uncommitted portions or write explicit commit metadata before the snapshot is sealed.

For large datasets, the validator can scan each segment sequentially and hold compact aggregate state instead of loading all records into RAM. Work can be split into batches, provided every batch belongs to the same snapshot generation.

## 9. Validating Indexes and Cross-References

An index typically points to segment ID, offset, and record length. Each entry must be verified:

1. Segment ID exists in the manifest.
2. Offset and length are non-negative, and length is greater than 0.
3. Adding `offset + length` does not overflow.
4. End offset does not exceed the segment file size.
5. Record header at the offset is valid.
6. Key in the record matches the index key.
7. Record generation/version corresponds to the entry.
8. No disallowed duplicate keys or duplicate locations exist.

Beyond checking individual entries, check relationships across files: does the index generation match the manifest, is every live record referenced by the index, do tombstones prevent old records from resurrecting, and do all references to sealed segments exist?

A snapshot can have valid checksums on all files while an index still points to wrong offsets due to a writer bug. Therefore, file integrity and referential integrity are distinct layers.

## 10. Validating Business Rules

A structurally valid snapshot is not necessarily valid semantically. The validator must enforce invariants the application depends on:

| Data Group | Invariant Example |
|---|---|
| Identity | Every business key is unique within a namespace |
| Relationships | Every foreign reference points to an existing entity or accepted tombstone |
| Totals | Total debits equal total credits; detail sums match headers |
| State | No forbidden state transitions exist |
| Ordering | Sequences do not regress; versions advance over base per rules |
| Partitioning | Each record sits in the shard matching its canonical key |
| Ownership | Every record belongs to a valid tenant or namespace |
| Tombstones | Deleted records are not restored from older segments |

Checks must apply the exact same canonicalization, rounding, timezone, and null semantics as the application. If the validator interprets data differently from the reader, it may approve a snapshot that the production program cannot actually use.

Expensive invariants can be split into mandatory pre-publish checks and periodic deep checks. However, never defer core invariants whose violation would cause readers to return wrong data.

## 11. Validating Schema and Reader Compatibility

The manifest should specify schema version and format version separately. Schema describes logical structure; format version describes byte encoding. These two versions do not necessarily advance together.

Before publishing, check:

- Does the current reader support the schema version?
- Are there required record types or fields the reader does not understand?
- Have migrations already run on the staging copy?
- Can the data be read by the application version being deployed?
- Is there a downgrade path if deployment rolls back?
- Do new fields have safe defaults that preserve old semantics?

If migration is required, run it on a staging snapshot or create a new snapshot generation. Never run migrations directly on the active snapshot before validation finishes.

Do not automatically accept a higher schema version just because the parser ignores unknown fields. A new field may alter critical semantics even when an older reader can still parse the rest.

## 12. Merged Snapshots: Validating Base Generation and Conflicts

When a snapshot is created by merging changes from multiple sources, record the base generation and the source of each change. For example, snapshot 42 is built from active generation 40 and a change batch:

~~~text
active generation: 40
incoming changes: source-A / batch-918
candidate snapshot: 42
baseGeneration: 40
~~~

The validator must verify:

- The candidate was actually built from the declared base generation.
- Every change carries a source ID, sequence, or transaction ID to prevent duplicate application.
- Concurrent changes modifying the same entity follow an explicit conflict policy.
- No duplicate sequence appears with a different payload.
- Delete/update conflicts obey tombstone rules.
- Merging is deterministic: identical inputs and policy produce identical logical output.
- Counts of added, updated, and deleted records match merge statistics.

If active switched from generation 40 to 41 while the candidate was being built, the candidate based on 40 may no longer be valid to publish. You can re-merge on base 41 or perform a conflict-checked rebase. Never merely edit `baseGeneration` in the manifest to make a candidate appear newer.

## 13. Classifying Merge Conflicts

Do not apply a single last-writer-wins rule blindly to every data type. Common conflicts:

| Conflict | Required Handling |
|---|---|
| Two sources update the same field | Version check, merge function, or require manual resolution |
| One source deletes, another updates | Tombstone precedence or explicit resurrection policy |
| Two sources create the same business key | Compare identity and payload; reject unless identical idempotent operation |
| Same transaction submitted twice | Use transaction ID to skip duplicate |
| Sequence missing or out of order | Buffer/replay per rules or reject batch |
| Reference created before target entity | Order merge or validate references at the end |
| Different schemas across sources | Transform to canonical schema before merging |

Validation must run after merge completion, because individually valid change sets can combine into an invalid aggregate state. For instance, each source adds a valid record, yet both create the same unique key.

## 14. Do Not Switch Active Just Because a Candidate Was Created

Candidate snapshots and active snapshots have distinct lifecycles:

- **Staging:** currently being written; may lack files or hold incomplete records.
- **Sealed:** writer closed; manifest and file inventory are fixed.
- **Validated:** all mandatory validations PASS for a specific base generation.
- **Published:** active pointer has switched to the snapshot.
- **Retired:** no longer active, though readers/backups may still reference it.
- **Reclaimable:** leases/retention expired and safe to delete.

State should be stored in the manifest/metadata or a recoverable state machine. Do not infer state solely from directory names.

## 15. Rechecking Base Generation Right Before Publish

Validation may take several minutes. During that time, another writer may have published a new generation. Therefore, after acquiring the publish lock, reread the active pointer and compare the current generation against the candidate's `baseGeneration`.

Procedure:

1. Validate the candidate completely outside the publish lock.
2. Seal the candidate and block any writer from modifying it.
3. Acquire the JVM lock and process-level lock on the stable lock file.
4. Reread the active pointer.
5. Check that the active generation still equals the candidate's base generation.
6. If different, abort publication and require rebase/revalidation.
7. If matching, write temporary active pointer, force contents, and atomic move.
8. Sync directory metadata per platform mechanism if power-loss durability requirements include pointer names.
9. Read back the pointer and verify snapshot ID/generation.
10. Release the lock.

Do not hold the publish lock throughout full checksum scanning and snapshot parsing unless necessary. That blocks other readers/writers for a long time. Immutable candidates allow upfront validation; the lock only protects the active-switching decision.

## 16. Active Pointer Publication Example

The example below illustrates publication after the candidate is validated and sealed. `DirectorySync` is a platform adapter; Java NIO does not provide portable directory synchronization across all providers.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.charset.StandardCharsets;

@FunctionalInterface
interface DirectorySync {
    void sync(Path directory) throws IOException;
}

record ActivePointer(
        String snapshotDirectory,
        long generation,
        String manifestSha256) {}

static void publishPointer(
        Path storeRoot,
        Path pointerTemp,
        Path activePointer,
        ActivePointer next,
        long expectedBaseGeneration,
        long actualActiveGeneration,
        DirectorySync directorySync) throws IOException {
    if (actualActiveGeneration != expectedBaseGeneration) {
        throw new IOException("Active generation changed; candidate must be rebased");
    }
    if (next.generation() <= expectedBaseGeneration) {
        throw new IOException("New generation must be greater than its base");
    }

    // PointerCodec must serialize deterministically and escape/validate fields.
    byte[] bytes = PointerCodec.encode(next).getBytes(StandardCharsets.UTF_8);
    try (FileChannel channel = FileChannel.open(
            pointerTemp,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Pointer write made no progress");
            }
        }
        channel.force(true);
    }

    Files.move(
        pointerTemp,
        activePointer,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);

    // The adapter must be implemented and tested for the actual OS/filesystem.
    directorySync.sync(storeRoot);
}
~~~

The code assumes the caller holds the publish lock continuously from reading `actualActiveGeneration` until directory sync completes. `pointerTemp` and `activePointer` must reside in the same directory to support atomic move. `PointerCodec` must validate that the snapshot name is a valid ID and reject arbitrary paths.

Java NIO note: when `ATOMIC_MOVE` is specified, other move options such as `REPLACE_EXISTING` are ignored per the API contract. If `activePointer` already exists, whether the provider replaces the target or throws an error is implementation-specific. The adapter must test this exact behavior on the deployment filesystem; if the provider does not support atomic replacement, a different tested pointer protocol is needed instead of assuming `REPLACE_EXISTING` always applies.

If the provider does not support `ATOMIC_MOVE`, do not silently fall back to copy-then-delete while still claiming atomic publish. If the move succeeds yet directory sync fails, the new pointer may already be visible to processes while power-loss durability remains unconfirmed. Record this as an uncertain durability outcome and use generations to reconcile during recovery.

## 17. Re-Verifying After Publish

After the pointer is replaced, read back from the active path and verify:

- Snapshot ID matches the just-published candidate.
- Generation matches the validated generation.
- Manifest checksum matches the pointer.
- Manifest still points only to files inside the snapshot root.
- Snapshot directory still exists and is sealed.
- Readers can open the snapshot through the actual production code path.

If readback fails, do not blindly delete the new snapshot or restore the old pointer automatically. First determine the current pointer, generation, and durability state. Rollback itself is a new controlled publication requiring locking and version checks.

## 18. Handling Invalid Snapshots

When validation fails:

1. Keep the current active pointer unchanged.
2. Write an error report containing snapshot ID, generation, validation layer, and affected artifacts.
3. Mark the candidate as rejected or quarantined.
4. Preserve source files for investigation if retention policy allows.
5. Clean up only after confirming the candidate is no longer referenced by any job or backup.
6. If fixable via rebuild, create a new candidate generation and rerun full validation.

Never edit a sealed candidate in place and retain previous validation results. Any byte change after validation invalidates prior results.

## 19. Rollback and Recovery After Crash

The active pointer selects the snapshot. Recovery must handle crashes at different points:

| Crash Point | Possible Observed State | Recovery Action |
|---|---|---|
| While creating staging | Directory missing files | Discard incomplete staging or resume via transaction metadata |
| After writing files, before manifest | Unlisted artifacts exist | Do not treat as a complete snapshot |
| After manifest, before seal | Unclosed candidate | Run validation/reseal or quarantine |
| After validation, before publish | Valid candidate, old active | Can republish if base generation still matches |
| After writing pointer temp | Old active, pointer temp remains | Delete or inspect temp; do not treat as active |
| After atomic move, before directory sync | New pointer may be visible; durability uncertain | Read pointer, check manifest, and reconcile generation |
| After publish completes | Active points to candidate | Start readers on new generation |

Rollback should produce an audited publish decision: a new active generation pointing back to the old snapshot or a newly created recovery snapshot. Do not overwrite old snapshot contents to revert.

## 20. Retention and Reclaiming Old Snapshots

Old snapshots may still be used by readers, backups, or compaction processes. Do not delete immediately after the active pointer switches generations.

Before reclaiming, check:

- Snapshot is no longer active.
- No reader lease or managed handle still references it.
- Backup retention does not require that snapshot.
- No merge job or validation job is using it.
- Recovery policy still retains enough generations for rollback.
- New snapshot and new manifest have been verified.

Grace periods, reader leases, reference counts, or immutable object retention can be used. Without cross-process reader tracking, retain old snapshots long enough under clear operational rules; do not rely on a single directory listing check.

## 21. Testing Validation and Publication

Tests must cover both bad data and race conditions:

| Scenario | Expected Outcome |
|---|---|
| Missing a required manifest file | Validation fails, active unchanged |
| Wrong file size or SHA-256 | Validation fails |
| Manifest contains absolute path or `..` | Path rejected |
| Snapshot contains disallowed symlink | Validation fails |
| Bad record CRC or mid-record EOF | Validation fails |
| Index points outside segment | Validation fails |
| Duplicate key or orphan reference | Semantic validation fails |
| Schema version unsupported by reader | Do not publish |
| Candidate base generation stale | Publish conflict, requires rebase |
| Two publishers share candidate base | Only one wins; the other rereads active and stops |
| Crash before active pointer move | Old active continues to be used |
| Crash after move | Recovery identifies generation via pointer and manifest |
| Directory sync fails | Reports unconfirmed durability state |
| Reader using old snapshot | Reader finishes under lease/grace policy |
| Candidate altered after validation | Hash/readback detects it or filesystem permissions block changes |

Run integration tests on the actual supported filesystem. Unit tests for validators do not prove atomic moves, directory syncs, or power-loss durability.

## 22. Validation Reports and Operational Observability

A validation report should contain:

- Snapshot ID, generation, and base generation.
- Manifest format/schema version.
- Total files, bytes, and records inspected.
- Missing/extra file counts, checksum mismatches, and parse errors.
- Valid index entries, dangling pointers, and key mismatches.
- Semantic invariant and compatibility check outcomes.
- Duration of each validation layer.
- Publish lock, base generation recheck, and pointer readback results.
- Stable error codes for alerting and automation.

Do not log sensitive payloads in reports. For record errors, log masked keys or hashes along with segment ID and offset for investigation.

Track validation duration, snapshot rejection rate, rebase count, checksum errors, broken index pointers, staging disk usage, and snapshots pinned by readers/backups.

## 23. Checklist Before Replacing the Active Snapshot

- Was the snapshot created from a consistent generation?
- Were all writers stopped or was the snapshot source immutable/checkpointed?
- Does the manifest contain snapshot ID, generation, base generation, and schema version?
- Are all required files present with matching sizes and checksums?
- Have relative paths been checked for traversal, symlinks, and file types?
- Are record framing, checksums, EOF, and sequences valid?
- Do index pointers reference valid segment/offset/length?
- Do keys, references, uniqueness, and tombstones satisfy invariants?
- Are schema/format compatible with the running reader?
- Were merge conflicts resolved under deterministic policy?
- Is the candidate sealed and protected from modification after validation?
- Was base generation rechecked under the publish lock?
- Was the active pointer written to temp, forced, and atomically moved?
- Is directory metadata synced per platform requirements?
- Was the pointer read back and verified after publish?
- Are old snapshots still retained for readers, backups, and rollback?

## Conclusion

Replace the active snapshot only after the candidate has been built from a consistent state, sealed, and verified across identity, completeness, checksum, record/index, referential, business, and compatibility layers. The manifest must bind artifacts to the same generation; indexes must be checked by reading actual records. Because validation can take time, execute it before acquiring the publish lock, then acquire the lock, recheck the base generation, and atomically move the active pointer. If the base has changed, the candidate must rebase and revalidate. Retain old snapshots for readers, backups, and rollback; never clean up solely because the pointer moved. This approach turns snapshot publication into an auditable and recoverable decision rather than a simple directory rename.
