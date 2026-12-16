# Updating Indexes When Records Relocate or Are Deleted

An index helps an application locate records by key without scanning the entire data file. In a file-based store, an index entry typically maps a logical key to a physical location such as segment name, offset, and length. When a record moves to another segment, shifts offset during compaction, or is deleted, the index entry must be updated under a consistent rule.

If data moves while the index still points to the old location, the application may read the wrong data, falsely report a missing record, or return stale content. If the index entry is deleted before the data change commits, the application can make the record vanish even though the deletion never completed. Because index and data usually live in separate files, Java NIO provides no atomic transaction across both. A clear commit and recovery protocol is required.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, indexing is part of durable storage design alongside `Path`, `Files`, `FileChannel`, record framing, locking, and backups. This lesson focuses on updating indexes when records relocate or are deleted while preserving crash recoverability.

## 1. Indexes Map Logical Keys to Physical Locations

Suppose a store has segments:

~~~text
data/
  segment-0001.dat
  segment-0002.dat
  segment-0003.dat
  index.dat
~~~

The index might contain:

~~~text
customer-17 -> segment-0001.dat, offset 4096, length 128
customer-22 -> segment-0002.dat, offset 8192, length 256
customer-31 -> segment-0003.dat, offset 1024, length 96
~~~

A key like `customer-17` is a logical identifier. The segment and offset describe the current physical location. When compaction moves `customer-17` from `segment-0001` to `segment-0003`, the logical key stays the same while the location changes. If the index retains the old offset, lookups may read a different record or reclaimed space.

An index entry typically needs these fields:

| Field | Role |
|---|---|
| key | Unique logical identifier of the record |
| segmentId | Segment containing the record |
| offset | Byte offset where the record starts |
| length | Frame or payload size per format |
| version | Logical version of the record |
| sequence | Sequence of the latest committed change |
| checksum | Verification value for the entry or record, if format requires |
| state | Live, deleted, or tombstone status if the model requires |

Not every index must store every field. However, there must be enough information to locate the record, verify validity, and detect stale entries.

## 2. Situations That Cause Records to Relocate

A record can change location during several maintenance operations:

- **Segment rotation:** a new record version is written into a new segment; the index must point to that segment.
- **Compaction:** live records are copied from multiple segments into a more compact segment.
- **Relocation:** a file or segment is moved to another volume or directory.
- **Repacking:** records are rewritten contiguously to eliminate gaps.
- **Data repair:** a valid record is restored from backup or another replica and published at a new location.
- **Layout change:** a new frame format or size causes records to be re-encoded.

Not every content update changes location. If a record has fixed size and is updated in place, its location may stay unchanged while version or checksum must change. With variable-length payloads appended at the end of a log, location usually changes.

## 3. Why Updating Index and Data Is a Consistency Problem

Data and index are normally two separate storage artifacts:

~~~text
records.dat  -> record contents
index.dat    -> key -> offset
~~~

No single `Files.write(...)` or `Files.move(...)` call atomically updates both files at once. If the application performs two separate steps, a crash can occur between them:

| Operation Order | Possible State |
|---|---|
| Write new data, crash before index update | New record exists, yet index still points to old location |
| Update index, crash before new data is durable | Index points to an incomplete or nonexistent record |
| Delete old data before index changes | Index points to deleted or reused space |
| Delete index entry before tombstone/commit is written | Replay may resurrect the record |

Therefore, a single source must determine which operations have committed. A common design treats the change log or journal as the source of truth, and the index as a rebuildable projection.

## 4. Choosing the Source of Truth: Log/Journal or Index?

Two main organizational patterns exist:

**Index as derived data:** the log or journal holds committed changes; the index updates from those changes and can be rebuilt by replay. This lets recovery determine post-crash state without multi-file transactions.

**Index as primary data:** every change must commit to both index and data via a multi-step protocol, typically needing a journal, generation, or commit marker. This can fit other storage layouts, though recovery is more complex.

For append-only or segment-based stores, treating the index as derived data is usually simpler to operate:

~~~text
Committed change log / journal
             |
             v
       Replay changes
             |
             v
        Current index
             |
             v
     Locate record data
~~~

If the index is lost or corrupted, the application can rebuild it from the log and segment headers, provided the log and source data remain intact.

## 5. Entries Need Version and Sequence

Storing only key and offset may be insufficient to detect stale entries. Adding a version or sequence verifies whether an entry reflects the latest change.

Example:

~~~text
key: order-900
location: segment-0004.dat @ 8192
version: 7
sequence: 1201
~~~

After the record relocates:

~~~text
key: order-900
location: segment-0008.dat @ 2048
version: 7
sequence: 1450
~~~

`version` can represent the logical content version; `sequence` represents the change order in the log. Compaction that merely moves bytes without altering content can keep the logical version unchanged while still emitting a new relocation sequence. If a design uses a single version field, define explicitly when it increments.

When updating the index, compare expected version/sequence with the current entry so an old compaction worker cannot overwrite a newer location.

## 6. Updating the Index When a Record Relocates

A safe protocol can follow this sequence:

1. Acquire the appropriate lock for the key or partition.
2. Read the current entry and verify the old record.
3. Write a copy of the record to the new location.
4. Verify the new content via length, version, and checksum.
5. Force the destination segment per durability policy.
6. Write a `RecordMoved` event to the journal/log and force it; the event carries key, old location, new location, version, and transaction/sequence.
7. Update the index projection to point to the new location.
8. Reclaim the old location only once the commit is unambiguous and no readers need it.

When the log is the source of truth, step 6 determines that the move has committed. If a crash occurs after step 6 but before step 7, recovery replays `RecordMoved` and reconstructs the index. If a crash occurs before step 6, the old location remains the committed copy; the new copy is orphaned data to clean up after verification.

Never delete the old record immediately upon starting the copy. Retain it until the new location commits and all old readers have stopped using it.

## 7. Example Entry Model in Java

Example using `record`, requiring Java 16 or later:

~~~java
import java.util.Objects;

record RecordLocation(String segmentId, long offset, int length) {
    RecordLocation {
        Objects.requireNonNull(segmentId, "segmentId");
        if (segmentId.isBlank() || offset < 0 || length <= 0) {
            throw new IllegalArgumentException("Invalid location");
        }
    }
}

record IndexEntry(
        String key,
        RecordLocation location,
        long version,
        long sequence) {
    IndexEntry {
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(location, "location");
        if (key.isBlank() || version < 0 || sequence < 0) {
            throw new IllegalArgumentException("Invalid index entry");
        }
    }
}
~~~

`segmentId` should be a validated internal identifier, not an arbitrary user-supplied path. When constructing a `Path` from a segment ID, verify it is a valid single name component and that the normalized path stays beneath the storage root.

Example updating the in-memory projection once a move event has committed:

~~~java
import java.util.Map;
import java.util.Objects;

static IndexEntry applyMove(
        Map<String, IndexEntry> index,
        String key,
        long expectedSequence,
        RecordLocation newLocation,
        long newSequence) {

    Objects.requireNonNull(index);
    Objects.requireNonNull(key);
    Objects.requireNonNull(newLocation);

    synchronized (index) {
        IndexEntry current = index.get(key);
        if (current == null) {
            throw new IllegalStateException("Key not found: " + key);
        }
        if (current.sequence() != expectedSequence) {
            throw new IllegalStateException("Index changed; must re-read");
        }
        if (newSequence <= current.sequence()) {
            throw new IllegalArgumentException("New sequence must be greater");
        }

        IndexEntry updated = new IndexEntry(
                key,
                newLocation,
                current.version(),
                newSequence);
        index.put(key, updated);
        return updated;
    }
}
~~~

This only updates the in-heap index projection. It does not write the index to disk and does not replace journals, `force`, or inter-process locking. In real applications, all projection updates must execute in sequence order and be serialized by an appropriate writer or lock.

## 8. Writing an Index Snapshot Safely

The index can be persisted as a separate snapshot. To avoid overwriting and corrupting the current index directly, build the new snapshot in a temporary file:

~~~text
index.dat          <- current generation
index.dat.tmp      <- snapshot being built
~~~

General procedure:

1. Capture a consistent index state at sequence `N`.
2. Serialize the index in a format with version, length, and checksum.
3. Write to a temporary file in the same directory.
4. Force the temporary file.
5. Move the temporary file to the new generation name or active index name per tested semantics.
6. Publish the generation in a manifest/commit record.
7. Keep the old snapshot until the new snapshot is verified and recovery no longer needs the old one.

Using immutable generation names like `index-000042.dat` avoids replacing a file that readers currently have open. A manifest or pointer determines the active generation. The manifest must also be committed safely; multiple files do not automatically become a transaction merely because each individual move is atomic.

## 9. Logical Deletion with Tombstones

When a user deletes a record, physical bytes do not necessarily have to be removed immediately. Instead, write a tombstone:

~~~text
sequence: 1502
type: RecordDeleted
key: order-900
previousVersion: 7
~~~

The tombstone states that the key was deleted at sequence 1502. On replay, the index removes the live entry or marks it deleted. Because the tombstone is an ordered change, rebuilding the index after a crash will not accidentally bring the old record back.

If you only delete the entry from the index without writing a tombstone or durable deletion marker, rebuilding from older segments may find the old record and restore it as if it were never deleted.

A tombstone needs key, sequence, and sufficient version metadata to distinguish it from a newly created record that might reuse the same key. If the system allows key reuse, generation/version rules must prevent an old tombstone from deleting a newer record.

## 10. Example: Applying a Tombstone to an Index

~~~java
import java.util.Map;
import java.util.Objects;

record Tombstone(String key, long deletedVersion, long sequence) {}

static void applyDelete(
        Map<String, IndexEntry> index,
        Tombstone tombstone) {

    Objects.requireNonNull(index);
    Objects.requireNonNull(tombstone);

    synchronized (index) {
        IndexEntry current = index.get(tombstone.key());
        if (current == null) {
            return; // Repeated deletes can be handled idempotently.
        }
        if (current.version() != tombstone.deletedVersion()) {
            throw new IllegalStateException(
                    "Tombstone does not match current version");
        }
        if (tombstone.sequence() <= current.sequence()) {
            throw new IllegalArgumentException("Invalid tombstone sequence");
        }
        index.remove(tombstone.key());
    }
}
~~~

This function updates the in-memory index after the tombstone has committed. It assumes a single writer or lock protects the map and sequence ordering. In systems allowing key reuse, store the tombstone state or deletion sequence in the projection rather than simply removing the map entry, so old records are detected during segment replay or merging.

## 11. Physical Deletion and Space Reclamation

Logical deletion and physical deletion are two separate steps:

- **Logical delete:** write a tombstone and prevent the key from being returned as a live record on lookup.
- **Physical reclamation:** remove old bytes from segments via compaction, truncation, or deleting unneeded segments.

Retaining old bytes briefly lets recovery, snapshots, and in-flight readers keep working. A logically deleted record may remain inside an older segment until compaction writes a new segment containing only live records.

Before reclaiming old data, verify:

1. The tombstone has committed and been forced per policy.
2. The new index/manifest has been published or is rebuildable from the log.
3. Required snapshots cover the deletion sequence if the old segment is about to be removed.
4. No readers hold an old generation or unexpired lease.
5. Backup and retention policies permit physical deletion.

Never delete a segment file immediately after removing a key from the heap map. Another reader may already have obtained the old location and be reading it; other processes may also be using the segment.

## 12. Compaction Changes Many Entries

Compaction moves multiple records at once. Example:

~~~text
Before:
  segment-A: key-1, key-2, key-3, key-4
  segment-B: key-5, key-6

After compaction:
  segment-C: key-1, key-3, key-5, key-6
~~~

The index must update locations for all live keys. `key-2` and `key-4` may have been logically deleted or superseded by newer versions.

Do not update the index entry by entry and delete old segments while compaction is running. If a crash occurs partway through, some keys may point to the new segment while others still point to old segments. Use generations instead:

1. Read the current index snapshot at sequence `N`.
2. Build new segments and copy live records; build the mapping `key -> new location`.
3. Verify records and checksums.
4. Force the new segments.
5. Write the commit event/manifest for the new generation.
6. Publish the new index generation as one logical unit.
7. Retain old segments until readers stop using them and recovery no longer needs them.

If the index is a projection from the journal, the commit record can carry the new generation and segment locations; after a crash, replay or rebuild the index for the committed generation.

## 13. Preventing Stale Updates with Versions and Compare-and-Set

Suppose a compaction worker reads an entry at sequence 100. While copying, the primary writer updates the record and index to sequence 105. If the stale worker writes back the new location based on the sequence 100 snapshot, it could overwrite the newer location.

Before applying a relocation, verify the current entry still matches the expected version/sequence. If it mismatches, abort the relocation for that key or re-read the new state and reprocess.

Condition pattern:

~~~text
current.sequence == expectedSequence
AND newSequence > current.sequence
THEN apply new location
ELSE reject stale update
~~~

This check must execute inside the lock scope or an atomic compare-and-set operation on the index store. Checking outside the lock and updating afterward still leaves a race condition.

## 14. Safe Segment Paths

An index holds physical locations; if a segment ID is turned into a path without validation, faulty data can cause path traversal. Never use user-supplied keys directly as filenames.

~~~java
import java.nio.file.Path;

static Path resolveSegment(Path root, String segmentId) {
    if (root == null || !root.isAbsolute()) {
        throw new IllegalArgumentException("root must be absolute");
    }
    if (segmentId == null || !segmentId.matches("[A-Za-z0-9_-]{1,80}")) {
        throw new IllegalArgumentException("invalid segmentId");
    }

    Path normalizedRoot = root.normalize();
    Path segment = normalizedRoot.resolve(segmentId + ".dat").normalize();
    if (!segment.startsWith(normalizedRoot)) {
        throw new SecurityException("Segment is outside storage root");
    }
    return segment;
}
~~~

This snippet assumes `segmentId` is a character-restricted single name component. `normalize()` and `startsWith()` check the path lexically; if directories can be swapped with symbolic links by untrusted actors, enforce directory permissions and handle symlinks/TOCTOU per environment.

## 15. Recovery After Crash Mid-Move or Mid-Delete

If the journal is the source of truth, recovery can replay committed changes:

| Crash Point | Possible State | Recovery Action |
|---|---|---|
| Before writing destination record | Only old location is valid | Use old index |
| After writing destination record, before move commit | Uncommitted new copy exists | Keep old location; treat new copy as orphan |
| After move commit, before index update | Journal shows committed new location | Replay move to update index |
| After index update, before reclaiming old location | Index points to new, old data still exists | Verify generation, clean up old later |
| After tombstone commit, before index removal | Journal states key is deleted | Replay tombstone and remove live entry |
| After index removal, before tombstone commit | Index temporarily lacks key, yet log has no delete | Rebuild from log to restore live entry |
| After tombstone, before segment deletion | Key logically deleted, bytes remain | Keep bytes until compaction/retention |

Recovery must distinguish committed changes from changes only prepared. An existing destination file is not enough to conclude a move committed; cross-check the journal, manifest, or commit marker.

If the index is corrupted while data and journal remain intact, rebuild it. If the journal is also corrupted, fall back to snapshots/backups and repair procedures; never guess record locations.

## 16. Concurrent Reads While Updating Indexes

A reader may retrieve an old entry right before a writer publishes a new location. If the writer deletes the old segment too soon, the reader can encounter `NoSuchFileException` or truncated reads.

Several strategies:

- Use immutable segments and keep old generations until no readers remain.
- Hold a read/shared lock while readers resolve entries and read records.
- Use per-generation leases or reference counts.
- Retry the lookup if an old location is no longer valid, then verify the new version.

Avoid holding a global lock for long periods while readers process large payloads if doing so needlessly blocks writers. Fetch entries under the lock, then use generation/lease tracking to protect segment lifetime during reads.

## 17. Verifying and Rebuilding Indexes

Because the index can be derived data, the application should include verification tooling:

- Every entry points to an existing segment.
- Offset and length fall within the file size.
- The frame at offset has a matching key/version.
- The record checksum is valid.
- No two live entries share a key with conflicting sequences.
- Index sequence does not exceed the log's commit sequence.
- The latest tombstone is not overwritten by an older entry.

Rebuilding can scan segments by framing, read record headers, and apply events in sequence order. If segments have been compacted, the generation and checkpoint must be known so superseded records are not replayed incorrectly. Manifests and snapshots must specify the covered sequence range.

Never rebuild by listing a directory and picking the file with the newest timestamp. Filesystem listing order is not guaranteed and timestamps can change during copy/restore. Rely on sequence, generation, and checksum stored inside the format.

## 18. Testing Index Updates

Scenarios to verify:

1. Move a record to another segment; lookup returns the exact new payload.
2. Move a record to a different offset within the same segment.
3. Compaction relocates multiple records and updates the index generation.
4. A stale compaction worker does not overwrite an entry with a higher sequence.
5. Logical deletion with a tombstone; lookup no longer returns a live record.
6. Rebuilding the index does not resurrect tombstoned records.
7. Crash after writing destination but before move commit.
8. Crash after move commit but before the new index snapshot.
9. Crash after tombstone commit but before projection update.
10. Crash before tombstone commit but after temporary index modification.
11. Readers hold an old location while compaction publishes a new generation.
12. Old segments are reclaimed only after no readers or recovery need them.
13. Index entry points to an out-of-bounds offset or bad checksum.
14. Manifest points to a nonexistent generation.
15. Multiple processes update the same key and index.
16. Retrying a move/delete after timeout does not duplicate entries or delete a newer record.

Crash tests should place hooks at every commit boundary and restart the store to run recovery. Killing a thread does not simulate a process crash or power loss; if physical durability is required, test on the target filesystem and hardware.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Moving a record without updating the index | Lookups point to old location | Commit move event and update/rebuild projection |
| Updating index before destination data is valid | Index points to incomplete data | Write, verify, and force destination prior to commit |
| Deleting from index without writing a tombstone | Rebuilds can resurrect deleted records | Write a durable tombstone |
| Deleting old segments immediately after copying | Readers or recovery may still need old data | Retain old generation until safe |
| Stale compaction overwrites newer entry | Index points to an old copy | Check expected version/sequence inside lock |
| Assuming two atomic moves create a transaction | Data and index can still diverge after crash | Use journal, manifest, or generation commit |
| Using timestamps to pick latest location | Wrong when clocks or metadata change | Use sequence and generation |
| Using arbitrary keys as paths | Path traversal or non-portable names | Use safe IDs and resolve under root |
| Physical deletion prior to snapshot/backup | No source left for recovery | Commit snapshots and retention policies first |

## 20. Design Checklist

- [ ] Determine whether the index is derived data or source of truth.
- [ ] Store key, location, and version/sequence sufficient to detect stale entries.
- [ ] On move, write and verify destination records before committing the new location.
- [ ] Use journal/commit events or generations to coordinate data and index.
- [ ] Update projections only along committed sequences.
- [ ] Check expected version/sequence to block stale compaction workers.
- [ ] Write a durable tombstone before treating a record as deleted.
- [ ] Do not reclaim physical bytes while readers or recovery still need them.
- [ ] Publish index snapshots via temp files and a safe protocol.
- [ ] Rebuild the index from the source of truth when corrupted or stale.
- [ ] Use safe segment IDs; never turn user keys into arbitrary paths.
- [ ] Test crashes at every boundary between data, journal, index, and manifest.
- [ ] Back up and verify generations/checksums prior to compaction or retention cleanup.

## 21. Self-Check

1. Why must an index store location instead of only keys?
2. Which operations can change a record's offset or segment?
3. Why do updating data and index via two separate writes not form a transaction?
4. When should an index be treated as a rebuildable projection?
5. Why must the destination record be written and forced before committing `RecordMoved`?
6. How do tombstones stop deleted records from reappearing on replay?
7. Why should old segments not be deleted immediately after the index points to a new segment?
8. How do expected version/sequence checks prevent stale compaction?
9. If a crash occurs after a move commits but before the index updates, what must recovery do?
10. Why are filesystem timestamps unreliable for selecting the newest location?

When a record relocates, the index must reflect the new location only after the destination data is written, verified, and the change is committed. When a record is deleted, tombstones preserve the logical state across replays; physical byte reclamation runs only after snapshots, readers, and recovery no longer depend on old data. Because Java NIO cannot update data and index as a single multi-file transaction, journals, generations, or manifest commits form the foundation for consistent crash recovery.
