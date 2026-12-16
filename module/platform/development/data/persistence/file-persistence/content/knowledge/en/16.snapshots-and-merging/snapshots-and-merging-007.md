# Keeping Reads Available While Building Merged Data

## Lesson Goal

In file-based storage systems, data is typically written as immutable segments or generations. Over time, the same key can appear across multiple segments due to appends, updates, or deletes. Merging (merge/compaction) reads multiple input segments, resolves duplicate versions, and produces a more compact new dataset.

A merge can read and write gigabytes of data. Locking the entire store for the full duration forces readers to wait or causes requests to time out. Replacing input files while a merge is running can cause readers to hit `NoSuchFileException` on their next read, see inconsistent manifests, or follow offsets pointing into the wrong generation.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, the goal is to let readers continue reading a consistent snapshot while a merge builds the new generation in the background. The standard approach is to keep input segments immutable, let readers pin their chosen snapshot, build output independently, and publish the new manifest at a single atomic commit point. Old files are reclaimed only after no reader is using the old snapshot.

This lesson covers:

- Why merging should not block all readers for the entire run.
- Snapshots, manifests, immutable segments, and generations.
- How readers safely select a snapshot and register pins.
- Building output while readers still access inputs.
- Handling duplicate keys, tombstones, and concurrent writes.
- Publishing a new manifest without losing concurrent updates.
- Retention, leases, and reclaiming old segments.
- Recovery after crashes at each merge step.
- Testing concurrent readers/writers/mergers and measuring operational impact.

The Java examples use Java 11 or later.

## 1. Why Can Merging Disrupt Readers?

Suppose the store has three segments:

~~~text
store/
  segment-001.data
  segment-002.data
  segment-003.data
  CURRENT
~~~

A reader is reading `segment-001.data` and `segment-002.data`. A merger begins combining both into `segment-004.data`.

If the merger deletes inputs immediately after producing output, a reader holding offsets inside `segment-001.data` may fail on its next read. If the merger swaps `CURRENT` before output and indexes are complete, new readers may open a generation missing data. If a reader opens the manifest first and registers usage afterward, cleanup might delete old segments in the race window between the two operations.

Problems to solve independently:

- Snapshot consistency: a reader must see a consistent set of segments and precedence rules.
- Availability: readers must not wait for the entire merge duration.
- Publication: new readers see the new generation only after output is complete.
- Retention: old inputs persist until all old readers finish.
- Concurrent updates: data written during the merge must not be lost on publish.

## 2. Immutable Data Model

An easy-to-recover design treats every sealed segment as immutable. Writers append only to the active segment; once a segment reaches its threshold, it is sealed and the writer switches to a new segment.

Example:

~~~text
store/
  segments/
    seg-001.data
    seg-002.data
    seg-003.data
    seg-004.data
  manifests/
    manifest-0007
    manifest-0008
  CURRENT
~~~

The manifest describes the exact segments belonging to a snapshot:

~~~text
formatVersion=1
generation=8
segments=seg-003,seg-004
lastSequence=920000
manifestSha256=...
~~~

Readers do not scan directories and pick all files that look new. They read `CURRENT`, verify the pointed-to manifest, and use the exact segment list inside that manifest.

Immutability has a major benefit: the merger can read inputs for a long time without writers modifying bytes mid-file. Other readers can also read the same inputs without exclusive locks.

## 3. A Snapshot Is a Set of References, Not a Data Copy

A snapshot can simply be metadata describing:

- Generation ID.
- List of segments.
- Sequence or high-water mark.
- Corresponding indexes and Bloom filters.
- Schema/format version.
- Manifest checksum.
- Precedence metadata or tombstone horizon.

Creating a snapshot does not necessarily copy all files. It records an immutable set of references to existing files.

Example:

~~~text
CURRENT -> manifest-0008

manifest-0008:
  generation = 8
  segments = [seg-003, seg-004]
  lastSequence = 920000
~~~

A reader selecting `manifest-0008` reads those exact two segments throughout its snapshot, even if `CURRENT` later transitions to `manifest-0009`.

This is the foundation enabling merges to run alongside reads: the merger creates a new set of files, then switches metadata to point to the new set.

## 4. Distinguishing Reader Snapshots and Merge Snapshots

The two snapshot types serve different purposes:

| Snapshot | Purpose | Lifetime |
|---|---|---|
| Reader snapshot | Holds the dataset a request or transaction is reading | Duration of reader usage |
| Merge input snapshot | Fixes the input segment list and high-water mark for one merge | From merge start until publish or abort |

A merge input snapshot keeps inputs stable so results are reproducible. A reader snapshot keeps old files alive so reads are not interrupted.

Both need references to a specific generation. Storing only directory names or rereading `CURRENT` midway through a read can cause a reader to mix data from two generations.

## 5. Readers Selecting a Manifest and Pinning a Snapshot

A safe reader protocol must eliminate races between reading `CURRENT` and registering a pin.

Reference sequence:

1. Acquire a shared or short metadata lock per protocol.
2. Read `CURRENT` and verify the pointer.
3. Read the corresponding manifest and verify checksum and generation.
4. Create a reader pin/lease for that generation.
5. Ensure the pin is published in a way visible to cleanup.
6. Release the metadata lock.
7. Open and read segments listed in the manifest.
8. When finished, release the pin.

Crucially, the reader must register the pin before releasing the lock guarding snapshot selection. When cleanup acquires an exclusive metadata lock, it decides to delete only after existing readers have created pins or before new readers start selecting snapshots. This leaves no window where files get deleted after a reader selects them but before it registers usage.

### Reader Diagram

~~~text
Reader
  |
  v
Shared metadata lock
  |
  +--> read CURRENT
  +--> verify manifest
  +--> create pin for generation 8
  |
  v
Release metadata lock
  |
  v
Read seg-003 and seg-004
  |
  v
Release pin
~~~

If all readers live inside a single JVM, a pin can be a reference count in a synchronized registry. Across multiple processes, pins need an inter-process mechanism such as lease files or dedicated lock files.

## 6. Pins and Leases Across Multiple Processes

Heap reference counts only protect readers within the same process. Other processes cannot observe that count. Across multiple processes, lease files can be used:

~~~text
store/
  leases/
    generation-8/
      reader-process-17-uuid
      reader-process-21-uuid
~~~

A lease may contain:

- Generation ID.
- Process ID or instance ID.
- Unique lease ID.
- Creation time.
- Expiration time or heartbeat information.
- Lease format version.

Readers renew leases while active and delete them on normal exit. If a process crashes, a lease may be left behind; cleanup needs rules to identify expired leases and account for clock skew or paused processes.

Do not delete a lease solely because its `mtime` is old. A process may have paused longer than expected. Use heartbeats with expirations, fencing tokens, or environment-specific process/session verification. If a reader cannot be proven stopped, retaining old segments is safer than premature deletion.

## 7. Building Output Off the Read Path

The merger does not overwrite inputs. It writes new output in staging or a separate generation directory:

~~~text
store/
  segments/
    seg-001.data
    seg-002.data
    seg-003.data
  staging/
    merge-8-to-9/
      output.data.tmp
      output.index.tmp
      MANIFEST.tmp
~~~

Basic steps:

1. Select a set of sealed input segments.
2. Record the generation and high-water mark.
3. Pin inputs until the merge completes or aborts.
4. Read inputs in appropriate key/sequence order.
5. Resolve duplicate keys, updates, and tombstones.
6. Write output data to temporary files.
7. Build corresponding indexes, Bloom filters, and metadata.
8. Force and verify all outputs.
9. Move outputs into immutable segment/generation storage.
10. Publish the new manifest.

Readers on the old manifest continue reading inputs. New readers switch to outputs only after `CURRENT` is published.

## 8. Why Not Lock Readers for the Entire Merge?

If the merger holds an exclusive lock while scanning and writing output, lock duration scales with input volume and I/O speed. A large merge can last minutes or hours.

Instead, use short locks only at metadata boundaries:

- Select and pin the input set.
- Check the current manifest before publish.
- Publish `CURRENT`.
- Reclaim files after reader leases expire.

Scanning, sorting, merging, and writing output execute outside the exclusive metadata lock. The prerequisites are immutable inputs and pin/retention protection for all required files.

This is copy-on-write at segment granularity: build separate new data, then switch references to the new data once ready.

## 9. Determining the Merge High-Water Mark

While the merger reads old segments, writers may keep appending to the active segment or creating new segments. The merger needs a boundary specifying which data belongs to the input snapshot.

A common approach:

1. Under the writer/metadata lock, determine the set of sealed segments.
2. Record `lastSequence` or high-water mark `H`.
3. Select only segments whose entire records fall within the range up to `H`.
4. Keep the active segment and newly created segments outside the input set.
5. Release the lock so the merger processes inputs.

Example:

~~~text
Merge input snapshot:
  seg-010: sequence 1..1000
  seg-011: sequence 1001..2000
  highWatermark = 2000

During merge:
  seg-012: sequence 2001..2500
  seg-013: sequence 2501..3000
~~~

Merge output holds data up through sequence 2000. At publish time, the new manifest must continue referencing `seg-012` and `seg-013` so records written during the merge are not lost.

Do not include a mutating active segment in a merge unless a clear snapshot boundary exists and readers/mergers can read up to a fixed offset.

## 10. Publishing a Manifest Without Losing New Segments

This is the easiest place to make mistakes when writers run concurrently.

Suppose a merge starts at `CURRENT` generation 8:

~~~text
manifest-8:
  [seg-010, seg-011]
~~~

During the merge, the writer creates `seg-012`. When the merger finishes output `seg-020`, if it simply writes a manifest based on the old snapshot:

~~~text
manifest-9:
  [seg-020]
~~~

then `seg-012` is dropped from the manifest despite holding new records. Data may exist on disk yet no longer be visible to readers.

Before publishing, the merger must acquire an exclusive metadata lock and read the latest current manifest. It verifies input IDs are still present in the manifest, then replaces exactly the merged inputs with the output while preserving every newer segment.

Example:

~~~text
Current manifest before publish:
  [seg-010, seg-011, seg-012]

Merge output replaces:
  [seg-010, seg-011] -> [seg-020]

Manifest after publish:
  [seg-020, seg-012]
~~~

If segment order determines precedence, sort the new manifest by sequence range. Never assemble the list in arbitrary directory or filename order.

## 11. Detecting Conflicts When Multiple Mergers Run

Two mergers may run concurrently on overlapping input sets:

- Merger A selects `seg-010` and `seg-011`.
- Merger B selects `seg-011` and `seg-012`.
- A publishes first and removes `seg-011` from the manifest.
- B finishes later, yet input `seg-011` is no longer an active member.

B must not publish its output as though its inputs were still valid. Before publishing, it must verify every input ID and digest still match the current manifest. If any input has been replaced, the merger must abort or recompute.

A simple strategy allows only one merge coordinator to commit at a time. Scanning and building output can still run in parallel if jobs use non-overlapping inputs and commits check membership. Either way, manifest updates require compare-and-swap logic or an exclusive metadata lock.

## 12. Manifest Generation Publish Protocol

A reference protocol:

1. Merge builds output data, indexes, and filters in staging.
2. Force each output file.
3. Verify record counts, sequence ranges, checksums, and indexes.
4. Atomically move outputs into immutable segment names.
5. Acquire the exclusive metadata lock.
6. Read the latest `CURRENT` and the referenced manifest.
7. Verify all input IDs/digests are still present.
8. Build the next manifest generation: remove merged inputs, add outputs, and keep all other segments.
9. Write temporary manifest, force, and verify.
10. Atomically replace `CURRENT` to point to the new manifest.
11. Release the metadata lock.
12. Retain old inputs for readers/backups/rollbacks until all references end.

The commit point is atomically replacing `CURRENT`. Before that, new readers select the old manifest. After that, new readers select the new manifest. Readers that pinned the old manifest continue reading old inputs.

If the provider does not support atomic moves for `CURRENT`, a different designed and tested pointer protocol is needed, such as two slots with sequences and checksums. Do not silently swap in an ordinary move and treat it as atomic.

## 13. Readers Must Not Re-Read CURRENT Mid-Request

A common bug is a reader fetching the segment list from `CURRENT`, reading a few records, and then reading `CURRENT` again for the remainder. If the manifest changes mid-way, the reader may mix new output with old inputs or miss a sequence range.

A request should keep its pinned snapshot manifest for its entire read scope. If a request needs multiple pages or multiple lookups, the snapshot token must persist across those calls.

For paginated APIs, return a snapshot token alongside the continuation token. Next-page requests reuse the old snapshot generation if the lease remains valid. If the snapshot has expired, the API must return an explicit error/response instructing the client to start a fresh read, rather than silently switching generations.

## 14. Resolving Duplicate-Key Records During Merge

In an append/update store, a key may have multiple versions:

~~~text
seg-010: customer-42 -> name="An", sequence=100
seg-011: customer-42 -> name="Binh", sequence=240
seg-012: customer-42 -> name="Chi", sequence=310
~~~

If the rule is highest sequence wins, the merge keeps record sequence 310. This rule must be explicitly defined and applied identically for both pre-merge lookups and post-merge output.

Cases to handle:

- Multiple versions of the same key.
- Two records with the same sequence yet different payloads.
- Competing updates and deletes.
- Duplicates from retrying the same operation ID.
- Key comparator or normalization changes across format versions.
- Records located in newer segments outside the merge input set.

Do not use file order or `mtime` for precedence. Use durably stored sequences, versions, or transaction ordering.

## 15. Tombstones and When True Deletion Is Safe

Deletes in a log are typically represented as tombstones:

~~~text
key=customer-42
operation=DELETE
sequence=310
~~~

The merger can drop older versions of the key and keep the tombstone. However, tombstones cannot always be removed right away during the first merge.

If an older unmerged segment still exists, or a backup/replica could be restored, dropping the tombstone may cause old records to resurrect. A tombstone may only be purged once the system proves all older data has been eliminated from any snapshot that could be read or restored under policy.

Typical purge conditions to evaluate:

- All segments with sequences below the tombstone have been merged or expired from retention.
- No reader snapshot still needs the older version.
- No backup/replica can restore older data without an appropriate watermark.
- Checkpoints or low-water marks have advanced past the tombstone sequence.
- Restore policies ensure tombstones remain enforced after recovery.

Without a trustworthy low-water mark, keeping tombstones is safer than premature deletion.

## 16. Output Indexes and Bloom Filters

Merging does not create only data files. If each segment has its own index, the output needs an index matching the new offsets.

Procedure:

1. While writing each output record, track key, offset, and length.
2. Build sparse/dense indexes per policy.
3. Build a Bloom filter from the output key set.
4. Write generation metadata, sequence range, and schema version.
5. Force data, index, and filter.
6. Verify the index points to valid records in the output.
7. Include these files in the new manifest under the same generation.

Do not reuse old indexes after a merge because offsets have changed. Do not publish output data missing required indexes if the reader manifest assumes indexes always exist.

If indexes are purely derived data and readers can fall back to scanning/rebuilding, the manifest must explicitly describe index status. Readers must not guess.

## 17. Protecting Old Readers After Publish

Once `CURRENT` switches to the new manifest, new readers no longer need old inputs. However, readers that already pinned the old manifest are still reading them.

Example:

~~~text
Reader A pins manifest-8:
  [seg-010, seg-011]

Merger publishes manifest-9:
  [seg-020, seg-012]

Reader B pins manifest-9:
  [seg-020, seg-012]

Reader A continues reading seg-010/seg-011.
Reader B reads seg-020/seg-012.
~~~

The two reader groups observe two different snapshots, yet each sees a consistent view. Never mutate old inputs in place or delete them right after publish.

This is why outputs must be written to new files and manifests must be immutable per generation.

## 18. When Can Old Inputs Be Reclaimed?

An input segment can be deleted when all of the following conditions are met:

- No usable `CURRENT`/manifest references it.
- No valid reader pin or lease remains for the old generation.
- No other merge job is reading the input.
- Backups/replication have completed or no longer need that file.
- Rollback window and retention policies permit it.
- The new manifest and outputs have been verified.
- Recovery from backups/checkpoints remains possible if needed.

Cleanup must run under a metadata lock or epoch-based GC protocol to avoid racing with readers creating pins.

Do not merely count open files in the current process if multiple processes exist. Nor rely solely on segment `mtime`.

## 19. Reader Pins via Shared Locks and Cleanup via Exclusive Locks

A simple local protocol:

- Readers hold a shared metadata lock while reading `CURRENT` and registering a pin.
- Readers release the metadata lock and read files; the pin remains active.
- Cleanup acquires an exclusive metadata lock.
- Cleanup inspects active pins/leases and the current manifest.
- Only segments with no remaining references and no pins are deleted.

The exclusive lock ensures cleanup never runs during the gap after a reader selects a manifest but before it registers a pin.

If using file locks, processes need a stable lock file and consistent lock acquisition order. Byte-range locks or a dedicated lock file for metadata can be used. `FileLock` is typically advisory; all processes must obey it.

## 20. Merge Job Leases and Job Cancellation

Merges can run long and be interrupted mid-flight. Maintain job metadata:

~~~text
mergeJobId=job-8f31
baseGeneration=8
inputSegments=seg-010,seg-011
highWatermark=2000
state=BUILDING
outputSegment=seg-020
startedAt=...
leaseOwner=process-17
~~~

States may include:

- `PLANNED`: inputs selected.
- `BUILDING`: reading and writing output.
- `PREPARED`: output forced and verified.
- `PUBLISHED`: `CURRENT` points to the new manifest.
- `ABORTED`: job canceled.
- `FAILED`: error needing investigation.

Job leases help recovery distinguish active staging from orphaned candidates. When a process crashes, the job lease expires; recovery verifies output and manifest before resuming or cleaning up.

Do not let cleanup delete staging solely because a directory looks old. It must check lease/job state and corresponding locks.

## 21. Crash Recovery Across Merge Phases

| Crash Point | Possible Observed State | Recovery Action |
|---|---|---|
| Before selecting inputs | Old manifest still active | Readers proceed normally |
| After pinning inputs, before output | Inputs still retained | Release pin/job once lease expires |
| While writing output | Incomplete staging files | Do not publish; keep/quarantine or clean up after verification |
| After forcing output, before manifest | Complete but uncommitted output | Candidate not used by readers |
| After atomic move of output, before `CURRENT` | Immutable output yet unreferenced | Keep as orphan candidate or clean up per job policy |
| While writing temporary manifest | Manifest temp may be partial | Ignore temp; old `CURRENT` stays active |
| After atomic replace of `CURRENT` | New manifest active | Recovery verifies output and finalizes metadata |
| After publish, before cleanup | Inputs and outputs coexist | Old readers continue; cleanup waits for pins |
| During cleanup | Partial inputs deleted | Valid only if no snapshot/lease references them |

If a new `CURRENT` is published yet output fails verification, do not automatically delete old inputs. Stop serving the new generation and switch to fallback/restore per protocol. Because old inputs are kept during the retention window, they can serve as a recovery source.

## 22. Java: Reading a Snapshot and Registering a Pin

The example below illustrates short lock ordering. `SnapshotRegistry` is a synchronization component implemented by the application; across multiple processes, it must be replaced with durable leases or an inter-process mechanism.

~~~java
import java.io.IOException;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class SnapshotManager {
    private final ReentrantReadWriteLock metadataLock =
        new ReentrantReadWriteLock();

    private final Lock readLock = metadataLock.readLock();
    private final SnapshotRegistry registry;
    private final CurrentStore currentStore;

    SnapshotManager(
            SnapshotRegistry registry,
            CurrentStore currentStore) {
        this.registry = registry;
        this.currentStore = currentStore;
    }

    PinnedSnapshot openSnapshot() throws IOException {
        readLock.lock();
        try {
            SnapshotManifest manifest = currentStore.readAndVerify();
            SnapshotPin pin = registry.pin(manifest.generation());
            return new PinnedSnapshot(manifest, pin);
        } finally {
            readLock.unlock();
        }
    }
}
~~~

`PinnedSnapshot` should implement `AutoCloseable`; `close()` releases the pin exactly once. Callers use try-with-resources so pins are released whether reading succeeds or throws an exception.

In the cleanup protocol, cleanup must acquire the corresponding write lock before checking the registry and deleting files. Thus readers cannot pick a snapshot and have cleanup run before the pin is registered.

## 23. Java: Holding the Pin Throughout the Read

~~~java
try (PinnedSnapshot snapshot = snapshotManager.openSnapshot()) {
    SnapshotManifest manifest = snapshot.manifest();

    for (SegmentRef segment : manifest.segments()) {
        readSegment(segment);
    }
}
~~~

Do not return `SegmentRef` outward and close the pin before the caller finishes reading. If the API supports streaming or pagination, the stream/cursor object must own the pin and close it upon completion.

If callers forget to close, pins can linger. Timeouts/leases and alerts can be used, but never silently revoke a valid pin solely because a read runs long.

## 24. Java: Publishing a New Manifest

The example below shows atomic replacement of `CURRENT` after a temporary manifest is written and forced. Writing/parsing manifests requires format versioning, checksums, and path checking.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishCurrent(
        Path controlDirectory,
        Path currentPath,
        byte[] encodedPointer) throws IOException {

    Files.createDirectories(controlDirectory);
    Path temporary = Files.createTempFile(
        controlDirectory,
        "CURRENT-",
        ".tmp"
    );

    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(encodedPointer);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Writing CURRENT made no progress");
                }
            }
            channel.force(true);
        }

        verifyPointerFile(temporary);

        try {
            Files.move(
                temporary,
                currentPath,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException(
                "Atomic replacement of CURRENT is not supported", e
            );
        }

        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

This example performs only publication. Callers must hold the exclusive metadata lock while reading the current manifest, checking input membership, writing the new manifest generation, and calling `publishCurrent`. Never call this method before output data/indexes are forced and verified.

`force(true)` syncs file content and metadata per provider capability; durability of directory entries after atomic move may require platform-specific mechanisms. Do not treat this example as a portable guarantee against all power-loss scenarios.

## 25. Merging Outside the Lock and Publishing Inside the Lock

An overall architecture:

~~~text
Coordinator
   |
   +--> select immutable inputs + highWatermark
   +--> pin merge inputs
   |
   v
Merger worker (without holding exclusive metadata lock)
   |
   +--> scan input segments
   +--> resolve versions/tombstones
   +--> write output + index + filter
   +--> force + verify
   |
   v
Publish phase (exclusive metadata lock)
   |
   +--> reload latest manifest
   +--> verify input IDs/digests still present
   +--> preserve newly written segments
   +--> write new manifest
   +--> atomic replace CURRENT
   |
   v
New readers use output
Old readers continue using inputs
   |
   v
GC after reader/merge/backup pins expire
~~~

The exclusive metadata lock is held only while checking and publishing metadata. Scanning, sorting, and writing outputs do not hold that lock.

## 26. Backpressure and Merge Limits

If writers create new segments faster than merges run, the number of segments needing lookup can grow unboundedly. Track:

- Number of unmerged segments.
- Total bytes pending compaction.
- New data creation rate.
- Merge throughput.
- Number of active merge jobs.
- Staging and temporary output disk usage.
- Number of old snapshots retaining files.

When backlog exceeds thresholds, throttle writers, add merge workers, prioritize leveled merges, or reject certain maintenance tasks. Avoid running too many overlapping merges that read and rewrite the same inputs repeatedly, causing I/O amplification.

## 27. Selecting Merge Inputs and Avoiding Starvation

Always choosing the newest segments can starve old segments from ever merging. Always choosing the oldest segments can leave large lookup fan-out on newer segments for a long time.

A policy can weigh:

- Segment count within a level.
- Total input size.
- Key range overlap ratio.
- Segment age.
- Lookup frequency into segments.
- Tombstone density.
- Retention priority.
- Free space needed for output.

Merging requires enough disk space for old inputs and new output to coexist. Without headroom, compaction can fail mid-way. Estimate worst-case output size and reserve capacity before starting.

## 28. Verifying Output Before Publication

Before output enters a new manifest, verify:

- Header and format version are valid.
- Record count matches.
- Sequence range matches the high-water mark.
- Key order matches the comparator.
- No mis-merged duplicates exist.
- Tombstones are retained per retention horizon.
- Data checksums match.
- Index offsets/lengths point to valid records.
- Bloom filter was built from the output key set.
- Manifest metadata references valid files and digests.
- No path escapes the store root.

If any check fails, do not publish the output. Keep old inputs intact so readers continue and the merger can retry after fixing the issue.

## 29. Backups, Restores, and Snapshot Retention

Backups can reference a manifest generation together with immutable segments. For a consistent backup:

1. Select a snapshot manifest.
2. Pin the generation and all referenced segments.
3. Copy the manifest along with data/indexes/filters.
4. Verify checksums after copying.
5. Write backup completion metadata.
6. Release pins once the backup no longer needs inputs.

Restore must recover the exact manifest and files it references. Never pair a new manifest with an older same-named segment if digests or generations differ.

If compaction runs during a backup, pins protect old inputs until the backup finishes. Backups can continue from an older snapshot even after `CURRENT` switches to a new generation.

## 30. Observing Readers and Merges

Useful metrics:

- Reader count by generation.
- Oldest active reader snapshot age.
- Expired leases or delayed heartbeats.
- Pinned segment volume.
- Merge input bytes and output bytes.
- Merge duration and throughput.
- Records dropped due to old versions or tombstones.
- Publish conflicts/aborts.
- Segment backlog and lookup fan-out.
- Orphan candidates.
- Metadata lock hold duration.
- Cleanups deferred due to reader pins.
- Staging usage and disk headroom.

Logs should include generation ID, merge job ID, input segment IDs, output ID, high-water mark, and abort reason. Avoid logging sensitive payloads.

## 31. Test Matrix for Readers During Merge

| Scenario | Expected Outcome |
|---|---|
| Reader opens snapshot before merge | Reads full old inputs until closing pin |
| Reader opens snapshot after publish | Reads only output and new segments |
| Reader pins while `CURRENT` changes | Selects one complete manifest without mixing generations |
| Cleanup runs concurrently with reader open | Does not delete inputs between snapshot selection and pin |
| Writer creates segment during merge | New segment remains in manifest after publish |
| Two mergers have overlapping inputs | Only the job with still-valid input membership publishes |
| Merge output checksum bad | Do not publish; old readers continue |
| Crash before `CURRENT` replace | Old manifest stays active |
| Crash after `CURRENT` replace | New manifest active; old inputs kept for old readers |
| Reader process crashes | Lease reclaimed per expiry/fencing policy |
| Long-running reader | Old segments not deleted while pin remains valid |
| Tombstone purge | Does not resurrect old records from remaining segments/backups |
| Restore old snapshot | Manifest and all referenced files match digests |

Use fault injection to halt the merger before and after each publish step while running readers continuously. Tests must verify payloads and sequences, not merely file existence.

## 32. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Merge overwrites inputs | Old readers may read mutated data | Write output to new immutable files |
| Holding exclusive lock for entire merge | Readers blocked for long durations | Merge outside lock; publish under short lock |
| Reader rereads `CURRENT` in one request | Mixes two generations | Pin one snapshot throughout the read |
| Cleanup runs before reader registers pin | File-deletion race | Select manifest and pin under the same metadata lock |
| Publishing manifest based on stale snapshot | Drops segments newly created by writers | Reload latest manifest and preserve deltas |
| Two mergers publish without checking inputs | Output contains replaced data | Validate input IDs/digests before commit |
| Purging tombstones too early | Old records reappear | Use low-water mark and retention horizon |
| Deleting inputs right after publish | Old readers/backups fail | Use leases/pins and grace periods |
| Selecting segments by name or `mtime` | Picks uncommitted candidates | Use checksummed `CURRENT`/manifest |
| Reusing old indexes after merge | Offsets point to wrong records | Rebuild indexes for output |
| Using JVM reference counts across processes | Cleanup misses other readers | Use inter-process leases |
| Not reserving disk headroom | Merge runs out of space mid-way | Estimate and reserve capacity upfront |

## 33. Implementation Procedure

When building reader-non-blocking merges:

1. Make sealed segments immutable.
2. Define manifest generations and the `CURRENT` pointer as the snapshot source.
3. Build the reader protocol to select a manifest and pin before releasing the metadata lock.
4. Have merge jobs record input IDs, digests, and high-water marks.
5. Retain inputs via a merge pin while building output.
6. Merge data, indexes, Bloom filters, and tombstones outside the exclusive metadata lock.
7. Force and thoroughly verify output.
8. Acquire the exclusive metadata lock and reload the latest manifest.
9. Verify input membership, preserve newly generated segments, and create a new manifest generation.
10. Atomically replace `CURRENT` to commit.
11. New readers use the new generation; old readers continue using the old generation.
12. Clean up inputs only when no reader, merge, backup, or rollback still references them.
13. Test crashes, publish conflicts, lease expiration, tombstones, and restores.
14. Measure merge backlog, reader pin age, disk headroom, and lock duration.

## Design Checklist

Before putting merges into production, confirm:

- Are input segments immutable throughout the merge?
- Does a reader keep one manifest snapshot for the entire read?
- Does a reader pin the snapshot before releasing the metadata lock?
- Do merge jobs record input IDs, digests, and high-water marks?
- Is output written separately and forced before publish?
- Are indexes and Bloom filters rebuilt for new offsets?
- Do `CURRENT`/manifests have a single explicit commit point?
- Does publish reload the latest manifest to preserve new writes?
- Are two merge jobs with overlapping inputs detected?
- Do tombstones have a low-water mark before purging?
- Does cleanup account for reader leases, merge jobs, backups, and rollbacks?
- Are there rules for orphan leases and paused processes?
- Is there enough disk headroom for inputs and outputs to coexist?
- Does recovery distinguish candidate outputs from published generations?
- Are there multi-process reader/writer/merger integration tests?

## Conclusion

Keeping reads available during a merge rests on three principles: immutable inputs, readers holding pinned snapshots, and publishing outputs only after completion. The merger can scan, sort, and write outputs off the read path; the exclusive metadata lock is needed only to verify the latest manifest and publish `CURRENT`.

When writers continue creating segments during a merge, the publish step must reload the current manifest, replace only the merged inputs, and preserve newer segments. Old readers keep reading old inputs until releasing their pins; new readers read outputs after the commit point. Clean up only once no reader, merge, backup, or rollback reference remains. Combining manifest versions, high-water marks, leases, tombstone horizons, checksums, recovery, and fault-injection tests enables merges to reduce segment counts while preserving consistent snapshots and continuous reader availability.
