# Persisting Indexes on Disk to Reduce Startup Time

With a file-based data store, an application often must read logs or scan record files to rebuild in-memory state at startup. As data grows, this replay step can stretch out: the application must read many bytes, decode records, verify checksums, and apply numerous changes before serving queries.

A **persistent index** reduces that work. Instead of rebuilding every mapping from scratch on every run, the application writes a verified index snapshot to a file. On startup, it reads the snapshot, checks its version and integrity, and then replays only the log entries created after the snapshot's checkpoint.

An index is derived data from the log or primary records. It speeds up lookups and startup, yet it should not become the sole source of truth if the application can still rebuild it from source data. If the index is corrupted, stale, or mismatched against the log, the application must be able to reject it and rebuild.

## Why Persist Indexes on Disk?

Suppose an application stores events in an append-only log. On every startup, it reads from the start of the log, constructs the latest state for each ID, and builds a lookup map:

```text
records.log
  event 1: CREATE customer-1
  event 2: CREATE customer-2
  event 3: UPDATE customer-1
  ...
  event 9,000,000: UPDATE customer-1

Startup:
  read entire log
  -> decode each frame
  -> verify checksum
  -> replay events
  -> build Map<entityId, latestState>
```

If the log holds millions of events, startup cost scales with the amount of data to read and apply. Saving an index snapshot changes the flow:

```text
index.snapshot:
  checkpointSequence = 8,950,000
  entity-1 -> offset/version/state
  entity-2 -> offset/version/state
  ...

Startup:
  read and verify index.snapshot
  -> load existing mappings
  -> replay records.log from sequence 8,950,001
  -> ready to serve
```

Key benefits:

- Reduces the amount of log read at startup.
- Avoids decoding and reapplying the entire history on every run.
- Preserves fast lookup indexes across restarts.
- Allows recovering the index from the log if the snapshot is corrupted.
- Provides a clear checkpoint for compaction and data management.

The trade-off is maintaining consistency across the log, index, and checkpoint. An index written improperly or published before source data is durable can cause the application to skip events or point to nonexistent offsets.

## Indexes Are Derived Data

If the log is the authoritative data source, the index is simply a rebuildable summary. For example, an index might store:

| Field | Purpose |
|---|---|
| Entity ID | Lookup key |
| Record offset | Position of the latest record in the log |
| Record length | Frame length to read the exact slice |
| Entity version | Current version of the entity |
| State flag | Active or tombstone |
| Last sequence | Sequence of the last applied event |

When reading an entity, the application looks up the ID in the index to get the offset, then reads the corresponding frame from the log or reads a separately stored payload snapshot. The index does not need to contain all business data; typically it only needs enough information to locate the right record.

Because the index can be rebuilt, the application should:

- Retain logs or source data snapshots long enough to recover the index.
- Validate the index before using it.
- Record the checkpoint the index represents.
- Never delete old logs before a new snapshot/index is published and verified.
- Handle corrupted indexes by rebuilding or restoring from backup.

If the index is the only copy of critical data, it is no longer a simple rebuildable cache. Backup, transactions, and durability must then be designed just as for primary data.

## Choosing an Index Structure

The index type depends on the query pattern. No single structure is optimal for all workloads.

| Structure | Optimized For | Characteristics |
|---|---|---|
| Hash index | Exact-key lookups | Near O(1) average once loaded in RAM; does not natively support ordered range scans |
| Sorted index | Lookups and ordered key traversal | Enables binary search or range scans; updating large arrays is costly |
| B-tree/B+ tree | Lookups and range scans on large datasets | Can be stored in disk pages, loading only needed pages |
| Sparse index | Approximate positioning in sorted logs | Smaller than a full index, but requires scanning a small slice after finding the nearest anchor |
| Snapshotted in-memory map | Fast runtime lookups and fast reload on restart | Snapshots can be large; loading still allocates RAM for the map |

### Hash Index

A hash index maps keys to offsets or record metadata:

```text
customer-42 -> offset 8,912,044; version 17; ACTIVE
customer-81 -> offset 8,915,208; version 3; ACTIVE
customer-99 -> offset 8,920,110; version 4; DELETED
```

It fits workloads dominated by exact-ID lookups. If stored as a sequential snapshot, startup can read the entire snapshot and build an in-RAM `HashMap`. This is usually faster than replaying the log because the snapshot already holds the latest state, though load time still scales with index size.

### Sorted Index

A sorted index stores entries in key order. It suits range queries or traversing an ID span. A sorted snapshot can use binary search over a loaded array or paged structures if data is too large.

### B-Tree/B+ Tree

For indexes larger than RAM or requiring frequent updates without rewriting the full snapshot, a B-tree/B+ tree can store pages on disk. The root node and hot nodes are cached; lookups read pages along the path from root to leaf. In return, you must handle page splits/merges, free pages, page checksums, write ordering, and crash recovery.

For simpler problems, hash or sorted index snapshots are easier to implement and test. Do not build a custom B+ tree merely because the index is on disk; choose it only when data size and workload prove direct paged access is required.

## Designing Checkpoints

A checkpoint identifies the log state reflected by an index snapshot. If the log has monotonically increasing sequences, the snapshot can record:

- **checkpointSequence:** the last sequence applied to the index.
- **checkpointOffset:** the byte offset immediately following the corresponding last frame in the log.
- **storeId/logGeneration:** store identifier or log generation to prevent using an index from another log.
- **entryCount:** number of entries in the snapshot.
- **formatVersion:** index format version.

Example:

```text
index snapshot:
  storeId             = 4b6c...
  logGeneration       = 12
  checkpointSequence = 950000
  checkpointOffset    = 782,441,200
  entryCount          = 145,000
```

At startup, the application verifies the snapshot belongs to the right store/log generation. It then confirms `checkpointOffset` lies within the log and aligns with a valid frame boundary for the stored sequence. The application replays frames after the checkpoint.

Do not rely on timestamps alone as checkpoints. Clocks can shift, two events can share a timestamp, and timestamps do not prove commit order. Sequences combined with offsets or segment IDs provide exact determination.

### Sequence and Offset Have Different Roles

- Sequence identifies logical event order.
- Offset identifies byte position in a file.
- Record length specifies the byte range of a frame.
- Log generation identifies which log version an offset belongs to.

If logs rotate into multiple segments, checkpoints need the segment ID plus offset within that segment, or a global sequence capable of locating the segment. Never keep a bare offset and apply it to a new segment.

## Index Snapshot File Format

The index file needs a header so readers know how to decode and verify integrity before using the payload. An illustrative big-endian layout with a fixed 72-byte header:

| Offset | Size | Field | Meaning |
|---:|---:|---|---|
| 0 | 8 bytes | Magic | ASCII `FIDX0001` |
| 8 | 4 bytes | Format version | Index encoding version |
| 12 | 4 bytes | Header length | This version requires 72 |
| 16 | 16 bytes | Store ID | UUID identifying the data store |
| 32 | 8 bytes | Log generation | Referenced log generation |
| 40 | 8 bytes | Checkpoint sequence | Last applied event |
| 48 | 8 bytes | Checkpoint offset | Offset right after the checkpoint frame |
| 56 | 8 bytes | Entry count | Number of entries in payload |
| 64 | 4 bytes | Payload CRC32 | Checksum of payload |
| 68 | 4 bytes | Header CRC32 | Checksum of the first 68 header bytes |
| 72 | variable | Entries | Encoded entries |

This 72-byte header version does not store a separate payload length field. Readers derive payload length as file size minus 72 after verifying the file is at least header-sized and within configured limits. The parser must consume the entire payload precisely, never skipping trailing bytes or accepting truncated entries.

An entry can take the form:

```text
[keyLength: 4][key UTF-8 bytes]
[recordOffset: 8]
[recordLength: 4]
[entityVersion: 8]
[state: 1]
```

In this example, state code 0 represents ACTIVE and 1 represents TOMBSTONE. Entries are sorted by natural `String` key order before writing; readers decode UTF-8 keys, verify that same ordering, and reject duplicate keys.

If entries are sorted by key, readers can verify order and catch duplicates. If using a hash table, the snapshot needs extra bucket metadata or an entry list to rebuild the table. Never write internal `HashMap` serialization into a long-lived format, as internal structures are not a stable file-format contract.

Header and payload must be validated separately:

- Magic and format version must be supported.
- Header length must match the version.
- Store ID and log generation must match.
- Entry count and payload length must be within bounds.
- Header and payload checksums must match.
- Offset, length, version, and state of each entry must be valid.
- Total bytes read must match the specified snapshot size.

CRC32 detects accidental corruption, not intentional tampering. If source authentication or anti-tampering is needed, use an HMAC or digital signature with protected keys.

## Procedure for Creating an Index Snapshot Safely

Never overwrite the active index directly. If the process stops mid-write, the primary index file may be truncated with no old copy left for recovery. The standard procedure writes to a temporary file in the same directory, syncs, verifies, and publishes:

```text
1. Fix checkpoint S and snapshot state at S
2. Write index.tmp
3. force(index.tmp)
4. Re-read or verify checksum and header
5. atomic move index.tmp -> index.current
6. Only then treat the new snapshot as the active checkpoint
```

The temporary file should reside in the same directory as the target index so the rename can execute atomically on the same `FileStore`. `ATOMIC_MOVE` may be unsupported; if unsupported, the application must use another designed publication strategy, or preserve the old index and report an error. Never copy directly over the active index filename and treat it as an atomic replace.

`FileChannel.force(true)` requests syncing both file content and metadata of the index file. Durability of the rename and directory metadata after power loss still depends on the OS and filesystem; Java NIO offers no portable way to force directories across all platforms. If the contract requires surviving power loss right after publication, verify the target deployment platform's capabilities.

### Fixing Consistent State at Sequence S

Writers may continue writing while a compactor builds the index. Therefore, you must pinpoint the exact sequence the snapshot reflects:

1. Insert a barrier into the single-writer queue or lock the writer briefly.
2. Lock in the last committed sequence `S` and its corresponding offset.
3. Create a consistent copy of the index state at `S`.
4. Let writers resume; events newer than `S` append to the log.
5. Write and publish the index snapshot representing `S`.

Once published, startup loads snapshot `S` and replays the log from `S+1`. If the snapshot accidentally includes partial events after `S` while the checkpoint records `S`, replay may double-apply events. If the snapshot misses an event not replayed because the checkpoint recorded too high, data will be lost from reconstructed state. Thus, snapshot and checkpoint must be captured at the exact same logical point.

## Java Example: Writing a Snapshot to a Temporary File and Publishing

The following example illustrates small or moderate snapshots serialized into a byte array. For large indexes, stream entries in blocks to a channel to avoid holding the entire payload on the heap.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;
import java.util.zip.CRC32;

record IndexEntry(
    String key,
    long recordOffset,
    int recordLength,
    long entityVersion,
    byte state
) {}

record IndexSnapshot(
    UUID storeId,
    long logGeneration,
    long checkpointSequence,
    long checkpointOffset,
    List<IndexEntry> entries
) {
    IndexSnapshot {
        entries = List.copyOf(entries);
    }
}

final class IndexSnapshotWriter {
    private static final byte[] MAGIC =
        { 'F', 'I', 'D', 'X', '0', '0', '0', '1' };
    private static final int HEADER_SIZE = 72;
    private static final int HEADER_CRC_OFFSET = 68;
    private static final int FORMAT_VERSION = 1;
    private static final int MAX_KEY_BYTES = 1024;

    private IndexSnapshotWriter() {}

    static byte[] encodeEntries(List<IndexEntry> entries)
            throws IOException {
        for (IndexEntry entry : entries) {
            if (entry == null || entry.key() == null) {
                throw new IOException("index entry or key is null");
            }
        }
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        List<IndexEntry> ordered = entries.stream()
            .sorted(Comparator.comparing(IndexEntry::key))
            .toList();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            String previousKey = null;
            for (IndexEntry entry : ordered) {
                if (entry.key() == null || entry.key().isEmpty()
                        || (previousKey != null
                            && previousKey.compareTo(entry.key()) >= 0)) {
                    throw new IOException("null, empty, or duplicate key");
                }
                previousKey = entry.key();
                byte[] key = entry.key().getBytes(
                    java.nio.charset.StandardCharsets.UTF_8);
                if (key.length == 0 || key.length > MAX_KEY_BYTES) {
                    throw new IOException("invalid key length");
                }
                if (entry.recordOffset() < 0
                        || entry.recordLength() <= 0
                        || entry.entityVersion() <= 0
                        || (entry.state() != 0 && entry.state() != 1)) {
                    throw new IOException("invalid index entry");
                }
                out.writeInt(key.length);
                out.write(key);
                out.writeLong(entry.recordOffset());
                out.writeInt(entry.recordLength());
                out.writeLong(entry.entityVersion());
                out.writeByte(entry.state());
            }
        }
        return bytes.toByteArray();
    }

    static void writeAtomically(Path target, IndexSnapshot snapshot)
            throws IOException {
        Path absolute = target.toAbsolutePath().normalize();
        Path parent = absolute.getParent();
        if (parent == null) {
            throw new IOException("Index must have a parent directory");
        }
        if (snapshot.storeId() == null
                || snapshot.logGeneration() < 0
                || snapshot.checkpointSequence() < 0
                || snapshot.checkpointOffset() < 0
                || snapshot.entries() == null) {
            throw new IOException("invalid snapshot metadata");
        }
        for (IndexEntry entry : snapshot.entries()) {
            if (entry == null) {
                throw new IOException("index entry is null");
            }
            long end = Math.addExact(entry.recordOffset(), entry.recordLength());
            if (end > snapshot.checkpointOffset()) {
                throw new IOException("entry exceeds checkpoint offset");
            }
        }
        Files.createDirectories(parent);

        byte[] payload = encodeEntries(snapshot.entries());
        CRC32 payloadCrc = new CRC32();
        payloadCrc.update(payload);

        ByteBuffer header = ByteBuffer.allocate(HEADER_SIZE)
            .order(ByteOrder.BIG_ENDIAN);
        header.put(MAGIC);
        header.putInt(FORMAT_VERSION);
        header.putInt(HEADER_SIZE);
        header.putLong(snapshot.storeId().getMostSignificantBits());
        header.putLong(snapshot.storeId().getLeastSignificantBits());
        header.putLong(snapshot.logGeneration());
        header.putLong(snapshot.checkpointSequence());
        header.putLong(snapshot.checkpointOffset());
        header.putLong(snapshot.entries().size());
        header.putInt((int) payloadCrc.getValue());

        CRC32 headerCrc = new CRC32();
        headerCrc.update(header.array(), 0, HEADER_CRC_OFFSET);
        header.putInt((int) headerCrc.getValue());
        header.flip();

        Path temp = Files.createTempFile(parent, ".index-", ".tmp");
        boolean published = false;
        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                writeFully(channel, header);
                writeFully(channel, ByteBuffer.wrap(payload));
                channel.force(true);
            }

            // Optional step: re-read and verify temp before publishing.
            Files.move(temp, absolute, StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
            published = true;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }

    private static void writeFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }
}
```

The example format has a 72-byte header: magic 8, version 4, header length 4, store UUID 16, log generation 8, checkpoint sequence 8, checkpoint offset 8, entry count 8, payload CRC 4, and header CRC 4. The header CRC covers the first 68 bytes, including the payload CRC.

Because it uses `ByteArrayOutputStream`, this example fits small or medium indexes. For large indexes, stream-encode entries and compute checksums incrementally; either write a placeholder header first or seek back to update the header after the payload finishes. If seeking back to update the header, still call `force` after the update completes.

`ATOMIC_MOVE` when the destination exists has provider-dependent semantics; do not assume `REPLACE_EXISTING` behaves identically across all environments. Another option is generating unique generation filenames like `index-000042.bin`, then publishing a small manifest pointing to the new generation. The manifest itself must also be written to a temp file, forced, and safely published.

## Reading and Validating Indexes on Startup

Never trust a snapshot merely because the file exists. A file could be truncated, belong to a different store, be written by an incompatible version, or contain offsets past the end of the log.

Validation order:

1. Open the index in read-only mode and verify minimum header size.
2. Read the complete fixed header.
3. Check magic, format version, and header length.
4. Check store ID and log generation.
5. Check entry count, payload length, and allocation limits.
6. Verify header CRC and payload CRC.
7. Parse each entry, verifying key length, offset, record length, version, and state.
8. Verify entry count matches parsed entries and no illegal duplicates exist.
9. Verify checkpoint offset falls within the log and on a valid frame boundary.
10. Only after every check passes should the index serve lookups.

If the index is invalid, mark the snapshot unusable and rebuild from the log or a verified backup snapshot. Never try to patch individual bytes of a corrupted index and continue, as that can mask structural errors.

### Checking Entry Offsets

Each entry points to a frame in the log. Readers must verify:

- Offset is non-negative.
- Record length is greater than 0 and within frame limits.
- Adding `offset + length` does not overflow.
- The frame lies at or before the published checkpoint offset.
- The frame has a sequence/entity ID/version matching the entry.
- The frame checksum is valid if full verification is required.

Checking every entry via random frame reads can slow down startup. You can rely on the overall index checksum, log generation, and verified checkpoint for fast validation, then verify lazily on access or run a background audit. Verification depth must match the risk and trust contract of the snapshot.

## Startup: Load Index, Then Replay Remaining Log

The startup flow can be described as:

```text
open store
   |
   v
read index snapshot
   |
   +-- invalid / incompatible --> rebuild from retained log
   |
   v
validate storeId, generation, checkpoint
   |
   v
load entries into lookup structure
   |
   v
replay log after checkpoint
   |
   v
publish in-memory index
   |
   v
accept reads and writes
```

Pseudo-code:

```text
snapshot = tryLoadAndVerifyIndex()

if snapshot is valid
   and snapshot.storeId == currentStoreId
   and snapshot.logGeneration == currentLogGeneration
   and checkpointIsValid(snapshot):
       state = loadEntries(snapshot)
       startSequence = snapshot.checkpointSequence + 1
       startOffset = snapshot.checkpointOffset
else:
       state = emptyIndex()
       startSequence = firstSequence
       startOffset = logStart

for frame in log from startOffset:
    verify frame
    if frame.sequence >= startSequence:
        apply(frame, state)

publish state as active in-memory index
```

Begin accepting requests only after the index and required log suffix have been verified. If the system allows serving reads during replay, the API must distinguish ready data from data still being reconstructed; otherwise, callers may receive incomplete results.

## Stale Indexes, New Indexes, and Consistency

A snapshot can have a valid checksum yet fail to accurately represent the current log state. Distinguish:

| Scenario | Handling |
|---|---|
| Valid index, checkpoint lower than log tail | Load index, then replay suffix |
| Valid index, checkpoint equals log tail | Load directly, no extra replay needed |
| Index belongs to a different log generation | Reject index and rebuild/restore the right generation |
| Index checkpoint exceeds durable log tail | Reject; do not ignore the missing log portion |
| Index checkpoint offset lands mid-frame | Reject snapshot |
| Invalid index checksum or corrupted entry | Reject and rebuild |
| Unsupported index format version | Use compatible reader or rebuild from supported source |
| Index older than active backup snapshot | Select the right generation/manifest per recovery rules |

Never accept a checkpoint higher than committed source data. If an index is published before the corresponding log is durable, the snapshot can point to events that disappear after a crash. The order must be: commit log first, build index from committed prefix, force index, then publish index.

If the log undergoes compaction, the checkpoint must link to segment generation and manifest. Do not delete segments on which the current snapshot still depends. When index snapshots and data snapshots are stored separately, the manifest must publish a consistent generation pair.

## Updating Indexes While the Application Runs

After startup, writers continue appending to the log and updating the in-RAM index. Two common strategies exist:

### Update Index in RAM, Checkpoint Periodically

Writers append and commit events, updating the in-memory index. A checkpoint task captures a consistent snapshot at sequence `S` and writes it to disk. This is straightforward and fits when index snapshots can be generated periodically.

### Update Index on Disk by Page

With a B-tree/B+ tree or paged structure, writers can update pages and a journal/WAL. This avoids rewriting the entire index, but adds complexity: write ordering, page checksums, recovery logs, and safe split/merge rules are all required.

Do not rewrite an index snapshot after every single event if it must serialize the entire map; the cost could approach rewriting the whole index per change. Batching checkpoints or triggering by event/byte thresholds is usually much more practical.

## Choosing Checkpoint Timing

Checkpointing too often increases I/O and CPU overhead; checkpointing too rarely lengthens startup replay. Checkpoints can trigger on one or more thresholds:

- Number of events since the last checkpoint.
- Bytes of new log written.
- Time elapsed since the last checkpoint.
- Index size or log volume.
- Maintenance windows or low-load periods.

A policy might require a checkpoint when the log suffix exceeds 100,000 events or 256 MiB, while also ensuring no more than a set operational interval passes without a snapshot. These are only examples; thresholds must be measured against real workloads.

Monitor snapshot creation duration, index size, replayed event counts after checkpoints, and startup time. The goal is reducing startup latency without letting checkpoints consume excessive resources during peak traffic.

## Manifests and Multiple Generations

Instead of always overwriting `index.current`, you can keep immutable snapshots per generation:

```text
store/
  index-000041.bin
  index-000042.bin
  index-000043.tmp
  index.manifest
```

Procedure:

1. Write `index-000043.tmp`.
2. Force and verify the snapshot.
3. Rename to `index-000043.bin`.
4. Write a temporary manifest pointing to generation 43, checkpoint, and log generation.
5. Force the manifest and publish it via atomic move.
6. Clean up older generations only after the new manifest is verified and backup/retention rules allow.

If a crash occurs before publishing the manifest, the old manifest still points to the old snapshot; the new generation file is merely an orphan to clean up once confirmed unreferenced. If a crash occurs after manifest publication, startup reads the manifest and loads the new generation. This prevents a half-written snapshot from destroying the active index.

The manifest must include checksum, version, and path constraints. Generation names should be application-generated values, never arbitrary externally supplied paths.

## Index Snapshots vs. Data Snapshots

If the index only points into the log, the log must retain the frames referenced by the index. When the log compacts or old segments are deleted, offsets in an old index may become invalid.

Two models exist:

- **Index points into retained log:** the snapshot stores offsets only; keep required segments until a new index is published.
- **Snapshot holds data state:** the snapshot stores payloads or latest state; the index points into regions inside the snapshot generation. Logs older than the checkpoint can then be dropped once the new manifest is safe.

Never mix log offsets and snapshot offsets in the same field without a source type or generation. Entries must know which file/segment an offset belongs to.

## Security and Limits When Reading Indexes

An index on disk must be treated as potentially corrupted or modified data. Never allocate memory based on entry count or payload length before checking limits.

Readers should:

- Cap total snapshot size, entry count, and key length.
- Use overflow-checked arithmetic for offsets and record lengths.
- Verify magic, version, store ID, log generation, and checksums.
- Validate key encoding, duplicates, and state flags.
- Never open arbitrary paths stored in the index without an allowlist or fixed root.
- Verify the target log frame before relying on an offset in high-risk contexts.
- Restrict index write permissions to trusted processes.

CRC32 detects accidental errors, not cryptographic tampering. If indexes cross untrusted channels or can be modified by other actors, use HMAC/digital signatures and manage keys per policy.

## Testing Persistent Indexes

Tests must prove the index speeds up startup without altering data state. Key cases:

1. Build log, checkpoint index, restart, and verify state matches full log replay.
2. Add events after checkpoint; startup loads the index and replays only the suffix.
3. Empty, missing, truncated, or bad-checksum index; the application rebuilds cleanly.
4. Unsupported index version; the application rejects it or uses a compatible reader.
5. Store ID or log generation mismatch; never use an index from the wrong store.
6. Negative checkpoint offset, offset exceeding log size, or landing mid-frame; reject.
7. Entry with oversized key/payload length, overflowing offset, or invalid record length; reject prior to allocation.
8. Crash while writing temp file; old active index remains usable.
9. Crash after forcing snapshot but before manifest publish; old manifest remains valid.
10. Crash after manifest publish; startup loads the new generation.
11. Writers continue appending during checkpoint; no lost or duplicate events around sequence `S`.
12. Compaction deletes segments only after the new snapshot/manifest is verified.
13. Index contains tombstones; replay does not resurrect deleted entities.
14. Measure startup with full replay vs. snapshot; compare bytes read, events replayed, and latency.

Do not merely check that the snapshot file exists. Start a new process, load the index from disk, replay the suffix, and compare results against state reconstructed from the full log.

## Measuring Effectiveness

Metrics to monitor:

- Time to read and verify the index.
- Time to build the in-RAM lookup structure.
- Index bytes read.
- Log suffix bytes requiring replay.
- Events replayed after checkpoint.
- Total time from process start to ready state.
- Snapshot size and growth rate.
- Snapshot rejection/rebuild rate.
- Checkpoint duration and I/O volume.

If the index snapshot approaches the size of the log and must be read in full to build a map, the benefit may be small. If the index is significantly smaller or uses paged indexes for partial reads, startup and lookups can improve more noticeably. Measure on representative data instead of guessing from file sizes alone.

## Design and Operational Procedure

1. **Identify the source of truth:** which log, segment, or data snapshot can recreate the index?
2. **Choose the structure:** hash for point lookups, sorted for range scans, B+ tree for large paged indexes.
3. **Define the format:** magic, version, store ID, generation, checkpoint, entry layout, and checksum.
4. **Capture consistent checkpoints:** the snapshot reflects exact state up to sequence `S` and its corresponding offset.
5. **Write safely:** temp file in the same directory, force, verify, and atomic publish/manifest.
6. **Start up safely:** validate index, load entries, replay suffix, then accept requests.
7. **Recover:** rebuild when the index is corrupted or mismatched; never skip errors by guessing.
8. **Compact:** remove logs/segments only after the new snapshot and manifest are published and verified.
9. **Observe:** measure startup, suffix replay, snapshot size, checkpoint latency, and rebuild rate.
10. **Test crashes:** kill the process at every write and publish point to ensure a valid generation always exists.

## Conclusion

Persisting indexes on disk keeps applications from replaying full history on every startup. Snapshots must store lookup structures alongside store ID, log generation, and checkpoint sequence/offset to pinpoint the remaining log to replay. Treat the index as derived data, validate headers, entries, and checksums before use, write snapshots to temporary files before safe publication, and retain needed logs until a new checkpoint is verified. If an index is corrupted or mismatched, rebuild from the authoritative source. A well-designed persistent index shortens startup times while preserving recoverability and data store consistency.
