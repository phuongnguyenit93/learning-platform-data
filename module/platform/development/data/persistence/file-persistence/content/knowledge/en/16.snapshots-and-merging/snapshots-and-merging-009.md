# Updating the Manifest and Switching Data Generations

In file-based storage systems, snapshots, journal segments, and indexes are often created at different times. When a new snapshot finishes writing while the index is not yet complete, or the journal switches to a new segment while the manifest still points to the old segment, readers can combine files that do not belong to the same logical state. The result is missing data, records applied twice, or indexes pointing to wrong offsets.

A manifest solves this problem by publishing a set of files as a consistent data generation. Switching generations is the operation of creating all files of the new generation, verifying them, and updating an active reference point. Readers use only the files designated by a committed manifest. If the process crashes before the publication point, the old generation remains active; if it crashes after the publication point, the new generation is used while old files are kept for active readers or recovery.

## 1. What Roles Do Manifests and Generations Play?

A generation describes a data view that can be read consistently. Depending on design, it may contain:

- A snapshot at checkpoint sequence `C`.
- Journal segments containing changes after the checkpoint.
- An index built from the snapshot and journal up to a specific watermark.
- Metadata about schema, format, checksums, and relation to the prior generation.
- Backups/references to files required for recovery.

The manifest is the authoritative description of that view. It specifies which files belong to the generation, which file is used as the snapshot, which sequence the journal starts from, how far the index covers, and which checksums must match.

Example layout:

```text
store/
  generations/
    gen-0042/
      snapshot-0042.snap
      journal-0042.log
      transaction-index-0042.idx
      manifest.json
    gen-0043/
      snapshot-0043.snap
      journal-0043.log
      transaction-index-0043.idx
      manifest.json
  current.manifest
  locks/
    store-writer.lock
```

`current.manifest` is the stable reference point for readers to locate the active generation. `manifest.json` inside each generation fully describes that generation's files. Filenames only assist identification; manifest content, checksums, and the commit protocol confirm which generation has been published.

### 1.1. Generation Differs from Sequence

A generation identifies a layout or set of physical files. A sequence identifies the order of logical changes in the journal. These two values are not interchangeable.

For example, compaction can produce `gen-0043` from `gen-0042` while keeping logical checkpoint 9000 unchanged. Offsets inside segments change even though the sequence does not change. The old index may still hold sequence 9000 yet no longer point to valid locations in the new layout.

Conversely, the journal can append sequences 9001 through 9050 without changing the snapshot generation. In that case, the physical generation stays the same while the data watermark advances. The manifest/index must clearly indicate up to which sequence the index covers.

### 1.2. A Manifest Is Not an Unconstrained Directory Listing

Do not construct a manifest by listing every file in a directory and picking the newest file. The directory may contain `.tmp` files, post-crash orphans, old backups, or uncommitted generations. A manifest must come from an ordered publish workflow and reference only verified files.

## 2. What Metadata Should a Manifest Contain?

A manifest should carry enough information for readers to resolve a source view and verify every component:

| Field | Meaning |
|---|---|
| `manifestFormatVersion` | Version of the manifest structure. |
| `generation` | Unique ID of this generation. |
| `parentGeneration` | Prior generation that the new generation inherits from or replaces. |
| `sourceLayoutId` | ID of the snapshot/segment layout that the index depends on. |
| `snapshotFile` | Name of the published snapshot. |
| `snapshotCheckpoint` | Last sequence included in the snapshot. |
| `journalSegments` | List of segments and replay order after the snapshot. |
| `committedSequence` | Committed journal watermark at manifest creation time, if frozen in the manifest. |
| `indexFile` | Name of the published index generation. |
| `indexThroughSequence` | Last sequence reflected in the index. |
| `indexSourceLayoutId` | Layout referenced by index offsets/entries. |
| `schemaVersion` | Business/record schema version. |
| `fileLength` and checksum | Verify size and integrity of each file. |
| `createdAt` | Creation timestamp, for operational use only. |

Conceptual manifest example:

```json
{
  "manifestFormatVersion": 2,
  "generation": "gen-0043",
  "parentGeneration": "gen-0042",
  "sourceLayoutId": "layout-0043",
  "schemaVersion": 5,
  "snapshot": {
    "file": "snapshot-0043.snap",
    "checkpointSequence": 9000,
    "length": 8192,
    "sha256": "..."
  },
  "journalSegments": [
    {
      "file": "journal-0043.log",
      "firstSequence": 9001,
      "lastCommittedSequence": 9050,
      "length": 65536,
      "sha256": "..."
    }
  ],
  "index": {
    "file": "transaction-index-0043.idx",
    "throughSequence": 9050,
    "sourceLayoutId": "layout-0043",
    "length": 4096,
    "sha256": "..."
  }
}
```

This is an example for a journal segment closed at sequence 9050. If the journal continues appending after the manifest is published, define the active segment and how readers determine the latest committed tail. Never leave a static `lastCommittedSequence` field in the manifest that becomes stale while readers still treat it as the current watermark.

### 2.1. Distinguishing Checkpoint, Journal Tail, and Index Watermark

These three markers have distinct meanings:

- `snapshotCheckpoint`: up to which sequence the snapshot state includes.
- `journalCommittedSequence`: up to which sequence the journal has committed.
- `indexThroughSequence`: up to which sequence the index reflects.

Typically:

\[
snapshotCheckpoint \le indexThroughSequence \le journalCommittedSequence
\]

If the index is built only from the snapshot, `indexThroughSequence` equals the checkpoint. Readers need to replay/overlay the journal from `checkpoint + 1`. If the index is built from the snapshot plus part of the journal, readers only apply the journal portion after `indexThroughSequence`.

Do not assume the index always covers the entire journal tail. If the index lags behind, lookups must overlay deltas or wait for a rebuild; never return `not found` from a stale index as if the data did not exist.

### 2.2. Manifest Checksum and File Checksums

Checksums on snapshots/indexes verify bytes of individual files. A manifest checksum verifies manifest content. However, a checksum alone does not prove a manifest committed. The manifest requires an ordered publication point, such as atomic replacement of a pointer or a separate commit record.

If the manifest carries a checksum directly inside its own content, define the exact byte region being hashed, such as a canonical payload excluding the checksum field. Avoid circular self-references.

## 3. Overall Generation Switching Workflow

Suppose the active generation is `gen-0042`, snapshot checkpoint 8000, and the journal is committed through 9000. The application wants to take a new snapshot at sequence 9000 and switch to `gen-0043`.

A simple, easily verifiable procedure:

1. Acquire an exclusive writer/recovery lock to stabilize the source state.
2. Read and verify the current manifest `gen-0042`.
3. Replay snapshot and journal up to sequence 9000 to obtain consistent state.
4. Create a new snapshot in `gen-0043` with checkpoint 9000.
5. Create a new journal segment starting at sequence 9001 or reference remaining needed segments.
6. Build indexes from the exact chosen snapshot/layout and watermark.
7. Force, close, and independently verify all new files.
8. Create manifest `gen-0043`, recording snapshot, journal, index, checksums, and parent generation.
9. Publish immutable generation files and manifest.
10. Update `current.manifest` via the commit protocol.
11. Only after the commit point is `gen-0043` treated as current.
12. Release the lock and retain `gen-0042` until no reader/backup/recovery needs it.

Holding the lock throughout steps 1 through 10 is simple, though it can block writers for a long time. For large stores, a barrier protocol can be used: lock briefly to fix sequence `C`, seal the old segment, and open a new segment starting at `C + 1`. Before releasing the lock for writers to continue, publish a **bridge manifest** still using the old snapshot while referencing both the sealed segment and the newly active segment. Thus, any record appended after `C` remains part of a recoverable source view if the process crashes while the new snapshot is built. Afterward, build the snapshot from the immutable prefix up to `C` and publish the final generation containing snapshot checkpoint `C` and the journal tail starting at `C + 1`. This optimization is more complex and must guarantee transactions are never split across two segments.

## 4. Fixing a Consistent Checkpoint

The snapshot must represent state after applying every transaction through checkpoint `C`.

A barrier sequence may look like:

1. Acquire an exclusive lock for the partition/store.
2. Determine `C` as the last committed sequence.
3. Close the current segment or write a boundary confirming the segment ends at `C`.
4. Create a new segment starting at `C + 1`.
5. Create and force a bridge manifest referencing the old snapshot, sealed segment, and new active segment.
6. Commit the bridge manifest/pointer while still holding the lock.
7. Only after the bridge view is published, release the lock so writers resume appending into the new segment.
8. Build the snapshot from the source prefix closed at `C`.
9. Create the final generation with snapshot checkpoint `C` and post-`C` journal; verify and publish the final manifest.

Do not determine `C` by reading `Files.size()` or timestamps. `C` must come from the journal commit protocol after records/transactions are verified.

If a crash occurs before the bridge manifest commits, writers were not allowed to proceed on the new segment and recovery uses the old manifest. If a crash occurs after bridge commit but before the final manifest, recovery uses the bridge manifest with the active journal to preserve all post-`C` writes; never delete the old segment or discard the new segment merely because the new snapshot did not finish.

The bridge manifest must also preserve old index metadata and its `indexThroughSequence`. While the new generation's index is not yet ready, readers use the old index with a journal overlay from the index watermark up to the committed tail. If the application has no safe overlay, keep writers/readers blocked under maintenance protocol until the final manifest commits.

### 4.1. Never Split a Transaction

If a transaction spans multiple records, barriers may only be placed between committed transactions. Never rotate the journal after the first event yet before the transaction's commit marker. If the format permits transactions spanning segments, manifests/replay must explicitly describe transaction boundaries; a simpler approach ensures transactions never split during rotation.

### 4.2. The Snapshot Must Reflect the Same Sequence

Do not start a snapshot from an in-memory cache at a different point in time than the journal checkpoint. If the cache is updated only up to 8999 while the checkpoint declares 9000, snapshot and journal will diverge. Build the snapshot from state replayed to `C` or from a locked/versioned state snapshot captured at exact `C`.

## 5. Creating New Generation Files in a Safe Order

Files of a new generation should use immutable names rather than overwriting old generation files:

```text
gen-0043/
  snapshot-0043.tmp
  journal-0043.tmp
  transaction-index-0043.tmp
  manifest.tmp
```

After writing, forcing, and validating, files are published to their official names on the same filesystem. Example:

```text
gen-0043/
  snapshot-0043.snap
  journal-0043.log
  transaction-index-0043.idx
  manifest.json
```

File creation order can vary by implementation, but the manifest must only be created/published after every file it references is complete and verified.

### 5.1. Snapshot

- Serialize state at checkpoint `C`.
- Write format version, schema version, generation, checkpoint, payload length, and checksum.
- Write all bytes, handling partial writes.
- Call `FileChannel.force(true)` per durability policy.
- Close the file and read back to verify header, length, checksum, and invariants.

### 5.2. Journal Segment

- Write segment ID, first sequence, format version, and schema compatibility.
- If the new segment starts at `C + 1`, verify the first record and sequence continuity per rules.
- If old segments are retained, the manifest must specify exact replay order and which segments may be archived.
- Never modify contents of sealed segments; if changes are needed, create a new generation.

### 5.3. Index

- Build from the exact source view and record `sourceLayoutId`.
- Explicitly record `indexThroughSequence`.
- Verify every offset/record ID points to files within the same generation/layout.
- Force, reopen, and validate before referencing in the manifest.

### 5.4. Syncing Directory Metadata

`FileChannel.force(true)` on a file requests synchronization of file contents and metadata, but provides no portable guarantee that directory entries for new filenames are durable across power loss. If the contract requires surviving power loss, platform-specific directory synchronization mechanisms and testing on the deployment filesystem are needed. Standard Java has no single portable directory `fsync` API across all providers.

## 6. Updating the Manifest as a Commit Point

Do not update the active manifest before the new snapshot, journal, and index are ready. The manifest is what readers rely on to choose a generation; therefore, publishing the new manifest is the commit point of switching generations.

A two-tier model:

```text
current.manifest
    -> generation = gen-0043
    -> manifestHash = ...

generations/gen-0043/manifest.json
    -> snapshot-0043.snap
    -> journal-0043.log
    -> transaction-index-0043.idx
```

Readers read `current.manifest`, verify the hash, and open the immutable manifest of the designated generation. The immutable manifest lists the exact files and checksums.

### 6.1. Writing a Temporary Pointer and Publishing

Minimal Java example for writing a small pointer and publishing via atomic move:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int count = channel.write(buffer);
        if (count <= 0) {
            throw new IOException("Pointer write made no progress");
        }
    }
}

static void publishCurrentPointer(Path pointer, String content)
        throws IOException {
    Path target = pointer.toAbsolutePath().normalize();
    Path parent = target.getParent();
    if (parent == null) {
        throw new IOException("Pointer has no parent directory");
    }

    Path temp = Files.createTempFile(parent,
            target.getFileName() + ".", ".tmp");
    boolean moved = false;
    IOException failure = null;

    try {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            writeFully(channel, ByteBuffer.wrap(bytes));
            channel.force(true);
        }

        // Do not fall back to regular move if atomic move is unsupported.
        Files.move(temp, target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        moved = true;
    } catch (AtomicMoveNotSupportedException unsupported) {
        IOException error = new IOException(
                "Atomic manifest pointer publication is unavailable",
                unsupported);
        failure = error;
        throw error;
    } catch (IOException error) {
        failure = error;
        throw error;
    } finally {
        if (!moved) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                if (failure != null) {
                    failure.addSuppressed(cleanupFailure);
                } else {
                    throw cleanupFailure;
                }
            }
        }
    }
}
```

The example demonstrates never downgrading atomicity. Providers may have specific semantics for `ATOMIC_MOVE` when the target already exists; test pointer replacement directly on the deployment filesystem. If the provider cannot satisfy required semantics, fail closed or use another designed commit log/pointer protocol. Never drop `ATOMIC_MOVE` and treat a regular move as equivalent.

`force(true)` on the pointer file does not guarantee directory entries are durable across power loss. If the move succeeds yet directory metadata sync fails, the new pointer may already be visible while durability remains unconfirmed; treat the commit outcome as ambiguous and resolve via recovery.

### 6.2. The Pointer Needs Generation and Hash

The pointer should not contain only `gen-0043`. It should also include the manifest hash or checksum so readers verify exact manifest content:

```text
generation=gen-0043
manifestSha256=...
pointerFormatVersion=1
```

Readers verify pointer format, open the exact generation manifest, and compare hashes. If the hash mismatches or the manifest is missing, do not auto-select another generation by filename; transition the store to recovery-required.

### 6.3. Immutable Generation Manifests

Once `manifest.json` for `gen-0043` is published, never edit that file in place. If metadata needs updating, create a new generation/manifest revision and update the pointer. This lets readers that pinned an older manifest continue reading a stable view.

## 7. Readers Must Pin One Generation Throughout an Operation

Readers must not read the pointer once to resolve the index and read the pointer again to open the snapshot. A writer may switch the pointer between the two reads, causing the reader to pair an index from generation 42 with a snapshot from generation 43.

Reader procedure:

1. Acquire a shared lock or read immutable generation pointers per protocol.
2. Read the pointer exactly once and verify its checksum.
3. Open the generation manifest designated by the pointer.
4. Verify manifest hash, format version, and required metadata.
5. Open snapshot, journal, and index according to that exact manifest.
6. Verify checksums/lengths and source generation of each file.
7. Hold handles/references for the entire lookup or transaction.
8. Release locks/references once finished.

With immutable generations, readers may not need to hold shared locks across the whole lookup, provided cleanup guarantees files are not deleted while readers remain. With lock-based protocols, writers must acquire an exclusive lock on the same stable lock file prior to publishing and cleanup.

### 7.1. Never Mix Old Manifests with New Files

A reader that read manifest 42 must continue opening files of generation 42, even if the pointer switches to 43 mid-request. Do not resolve a fixed name such as `snapshot.current` after reading an old manifest if that name can be overwritten; use immutable generation names.

### 7.2. Multi-Process Readers

One process does not automatically receive notifications when another process changes the pointer. If a process caches manifests/indexes in RAM, it needs a generation refresh mechanism, polling, notification, or lease. Upon detecting a new generation, the process opens and verifies the new view and publishes the new cache atomically; never mutate a cache currently used by other requests.

## 8. Writers and Multiple Processes Switching Generations Concurrently

Only one writer should be allowed to commit the pointer for the same storage view at a time. Options include:

- `ReentrantLock` within the JVM to coordinate threads.
- `FileLock` on a stable lock file to coordinate processes.
- Compare-and-publish checking that `parentGeneration` is still the current generation before committing.

Before publishing, the builder must verify that the current manifest is still the parent it used as input. If another process already published a new generation, the older builder must never overwrite the pointer with a generation built from stale data.

Example:

```text
Builder A reads current = gen-0042
Builder B reads current = gen-0042
Builder A builds gen-0043 and publishes
Builder B builds gen-0044 based on gen-0042
```

If B publishes blindly, it can drop A's changes. Compare-and-publish must detect `current != parentGeneration` and force B to rebase/rebuild or stop.

Lock files used for coordination must stay stable. Never delete/recreate lock files while another process may hold the lock. Within the same JVM, acquire a mutex before requesting `FileLock` to prevent `OverlappingFileLockException`.

## 9. Merging Journals into Snapshots

Switching generations often accompanies compaction/merging: applying old journals into a new snapshot to reduce startup replay counts.

Example old generation:

```text
snapshot-0042.snap  checkpoint 8000
journal-0042-a.log  8001..8500
journal-0042-b.log  8501..9000
```

After merging through sequence 9000:

```text
snapshot-0043.snap  checkpoint 9000
journal-0043.log    starts at 9001
```

Snapshot 0043 must contain the state after replaying all transactions through 9000. Manifest 0043 references only journals starting after that checkpoint. When readers use snapshot 0043, never replay journals `8001..9000`, as changes would be applied twice.

### 9.1. Preserving Necessary History

Not every old journal can be deleted right after merging. Retention may be required for backups, audits, replication, debugging, or restoring to older checkpoints. The new manifest only dictates what data is needed to reconstruct current state; retention policy dictates when old segments may be archived/deleted.

If the journal serves as an audit trail or business history, snapshot compaction does not replace that retention obligation. Old segments can be archived to a separate retention area after backup and verification.

### 9.2. Indexes Must Be Rebuilt or Verified Against the New Layout

Compaction often changes offsets, segment IDs, or record groupings. Old indexes may become unusable even if logical sequences stay identical. The new generation must contain an index built from the new snapshot/segments or mapping metadata proving the old index remains valid.

Never merely rename an old index file to attach it to a new generation. Compare `sourceLayoutId`, checkpoint, key schema version, and checksums.

## 10. Crash Recovery During Generation Switching

The manifest commit point enables recovery to identify which generation was published:

| Crash Point | Possible Remaining State | Recovery Rule |
|---|---|---|
| Writing snapshot/index temp | Incomplete temp files. | Keep old pointer; ignore temps. |
| New generation files forced but unvalidated | Complete files or undetected errors. | Proceed only after validation; otherwise keep as orphans. |
| New files published, manifest unpublished | Unreferenced new generation files. | Readers continue using old generation. |
| New manifest published, pointer unchanged | New manifest exists but is not current. | Readers still use old pointer. |
| Pointer move occurred, durability unknown | Restart may see old or new pointer depending on filesystem. | Read pointer/manifest, verify hash, and pick valid committed generation per protocol. |
| New pointer verified after restart | New generation published. | Use new generation; keep old generation per retention. |
| Old generation cleanup interrupted | Partial old files may remain. | Retry idempotent cleanup after checking reader lifetimes. |

Recovery never selects the highest-numbered generation file. It reads the committed pointer, verifies the manifest, and verifies referenced files. Uncommitted new files are orphans; old files may still be needed by readers or backups.

### 10.1. Ambiguous Commit States

If `Files.move` throws an error after the provider already replaced the pointer, or directory sync fails after the move, the caller cannot always conclude the pointer is still old. Do not retry immediately by generating yet another generation. Reread the pointer under lock, verify manifest/hash, and determine which generation committed. Use stable generation IDs/transaction IDs for idempotent retries.

### 10.2. Recovery Must Not Patch Manifests by Guesswork

If the pointer is corrupted, two manifests appear valid, or the parent chain is broken, do not pick the manifest with the newest timestamp. Halt writes, preserve artifacts for investigation, and rely on authoritative backup/recovery metadata. Choosing the wrong generation can lose committed transactions.

## 11. Cleanup and Retention After Switching Generations

Clean up old files only after verifying:

- The active pointer references the new generation.
- The new manifest and all referenced files are valid.
- No reader, writer, backup job, or recovery process still needs the old generation.
- Backup/retention policies allow removing old segments/snapshots.
- No historical manifest or restore point still references those files.

Cleanup should be idempotent. If deletion fails partway and crashes, the next run can resume without deleting active files. Use an allowlist derived from manifests/retention metadata; never blindly delete every file with prefix `gen-` or every file older than a cutoff timestamp.

Some systems retain at least the two most recent generations for fast rollback. This is an operational policy, not a replacement for independent backups. If the storage device fails, both generations on the same device can be lost together.

## 12. Backups Must Match the Manifest Generation

A consistent backup must include the manifest and every file referenced by that manifest. Copying a snapshot from generation 43 alongside an index from generation 42 can restore an incompatible set of files.

A backup manifest can record:

- Storage generation and manifest hash.
- Snapshot generation/checkpoint.
- List of journal segments and sequence ranges.
- Index generation and watermark.
- File lengths/checksums.
- Creation timestamp and backup ID.

Backup workflows should pin the immutable generation or acquire appropriate locks so every file belongs to the same view. After backing up, run a verify/restore test on the copy; checking file existence alone does not prove a backup can restore.

## 13. Java Example: Verifying Parent Before Committing a Generation

A builder must compare the parent generation it read against the current generation right before publishing. Pseudocode:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void commitGeneration(GenerationCandidate candidate,
                      String expectedParent) throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
                writerLockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {

        CurrentPointer current = readAndVerifyCurrentPointer();
        if (!current.generation().equals(expectedParent)) {
            throw new IOException(
                    "Parent generation changed; candidate must be rebased");
        }

        validateCandidateFiles(candidate);
        publishImmutableManifest(candidate);
        publishCurrentPointer(candidate.pointerContent());
    }
}
```

`GenerationCandidate`, `CurrentPointer`, `readAndVerifyCurrentPointer`, `validateCandidateFiles`, `publishImmutableManifest`, and `publishCurrentPointer` are application abstractions. Publish operations must follow the same lock protocol and commit semantics described above; no alternate code path may bypass the writer lock.

Holding the exclusive lock across the final commit section prevents another writer from changing the parent after the check. Heavy scanning/merging can occur before acquiring the lock if source generations are immutable; at commit time, the builder verifies parent and source fingerprints still match. If they do not, the candidate is rejected.

## 14. Common Design Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| Publishing manifest before files are ready | Readers open missing or unforced files. | Write, force, and validate files first; commit manifest last. |
| Updating snapshot, journal, and index via separate pointers | Readers mix different generations. | One manifest publishes the entire source view. |
| Using sequence as generation ID | Compaction can change layout while preserving sequence. | Separate physical generation from logical sequence. |
| Reader reads pointer multiple times in one lookup | May mix old manifest with new files. | Pin one manifest/generation for the entire operation. |
| Picking newest file by timestamp | May pick uncommitted files. | Use current pointer/commit records. |
| Parallel rebuilds publishing without parent check | Older builder can overwrite newer generation. | Compare-and-publish under writer lock. |
| Deleting old generation right after pointer switch | Readers using old files fail. | References/leases/epochs and retention. |
| Treating file force as sufficient for power-loss durability | Directory entries may not be durable. | Define platform directory sync. |
| Falling back to regular move when atomic move fails | Loses atomic publication. | Fail closed or use another commit protocol. |
| Deleting old journals right after snapshot | Loses required history/backups. | Decouple checkpoint eligibility from retention policy. |

## 15. Testing Generation Switching and Manifests

Key tests:

| Scenario | What to Verify |
|---|---|
| New generation created successfully | Pointer references new manifest; all checksums match. |
| Crash while writing snapshot/index | Old generation remains current. |
| Crash after publishing files, before manifest | New files ignored as orphans. |
| Crash after manifest, before pointer | Readers continue using old pointer. |
| Pointer move succeeded with ambiguous outcome | Restart verifies pointer/hash and resolves current generation. |
| Manifest references missing file | Does not enter `READY`; never selects another file by name. |
| Index watermark lags behind journal tail | Readers overlay/replay deltas or wait for index update. |
| Index has wrong source layout | Reject index even if sequences match. |
| Two builders share parent | Only one commits; the other rebases/stops. |
| Reader holds old generation during switch | Old files are not cleaned up early. |
| Backup runs during switch | Backup still contains a consistent generation. |
| Cleanup crashes partway | Safe to rerun without deleting referenced files. |

Use fault injection after each write/force/publish step and run restart tests on the deployment filesystem. Killing a process does not fully simulate power loss; if the durability contract includes power loss, test storage/platform behavior as environment capabilities allow.

## 16. Manifest Update and Generation Switching Checklist

- [ ] Generation ID is separated from journal sequence/checkpoint.
- [ ] Manifest records parent, source layout, schema version, and file references.
- [ ] Snapshot checkpoint, journal committed watermark, and index watermark are distinct.
- [ ] Source view is pinned via immutable generation or lock/barrier protocol.
- [ ] Checkpoint is fixed at a committed transaction boundary.
- [ ] New snapshot, journal, and index are written to separate files/generations.
- [ ] Files are forced, closed, and validated before being referenced by the manifest.
- [ ] New manifest is immutable and carries checksum/format version.
- [ ] Current pointer is the sole commit point and published via atomic/commit protocol.
- [ ] Readers read the pointer once and stay on the same generation throughout lookup.
- [ ] Writers use locks and compare-and-publish to avoid overwriting a newer parent.
- [ ] Crash recovery ignores generations not referenced by a committed pointer.
- [ ] Directory metadata durability is evaluated per platform.
- [ ] Cleanup waits for readers/backups/recovery to finish.
- [ ] Backups include the manifest and all files belonging to the same generation.
- [ ] Fault injection covers every generation switching point.

## Conclusion

The manifest is the publication point for a consistent data generation comprising snapshot, journal, and index. Switching generations requires fixing a checkpoint at a transaction boundary, creating and verifying new files, writing an immutable manifest, and updating the current pointer through an explicit commit protocol. Readers must pin a single generation throughout lookups; writers must verify parent generations before publishing so changes from other processes are never overwritten.

Physical generations, snapshot checkpoints, journal watermarks, and index watermarks must be managed separately. After a crash, readers use only the generation referenced by a committed pointer; unpublished new files are orphans, while old files are cleaned up only once no reader or backup needs them. When these steps are executed consistently, Java applications can merge journals into snapshots, change layouts, and update indexes without exposing mixed file sets to readers or losing committed state.
