# Coordinating Data Writes and Index Updates

An *index* helps locate a record quickly without scanning the entire data file. For example, a data file stores account records in append order while an index maps `accountId` to the segment, offset, length, and revision of the latest record. When writing a new record, the application must update both primary data and the index. If these two updates are uncoordinated, the index may point to nonexistent data, new data may be unfindable, or an older update may overwrite the index of a newer update.

Two separate files do not automatically form a transaction. Succeeding on the data write and crashing before updating the index leaves a stale index; updating the index first and crashing while writing data can send readers to an invalid offset. Therefore, you must define the authoritative data source, commit boundaries, write ordering, and recovery workflow. For file persistence, an easily recoverable design treats the data log as the source of truth and the index as a derived structure that can be replayed or rebuilt.

This lesson explains how to coordinate both sides during writes, crash windows, write-ahead logs, index deltas, checkpoints, generations/manifests, concurrent locks, verified reads, and rebuild procedures. The goal is that after any interruption, the application can determine whether the index is in sync, lagging, or corrupted and bring it back into consistency with committed data.

## 1. Primary Data and Indexes Have Different Roles

Before choosing a write order, identify which source is authoritative:

- **Data store:** holds committed business payloads or records.
- **Index:** maps lookup keys to record locations or derived values.
- **Checkpoint:** indicates up to which sequence the index has applied data.
- **Manifest/generation:** identifies which data-and-index pair is currently published.

An index can usually be rebuilt from the data log, whereas the data log cannot be rebuilt from the index alone. Example:

```text
data.log:
  seq=41 PUT account-A offset=...
  seq=42 PUT account-B offset=...
  seq=43 PUT account-A offset=...

index:
  account-A -> offset of seq=43
  account-B -> offset of seq=42
```

The index holds the latest record location per key. If the index is lost, the application can scan `data.log` in sequence order and rebuild the mapping. If `data.log` is lost while the index remains, the index holds only locations and metadata; it cannot replace lost payloads.

Key rule: an index must never point to an uncommitted record in the data store. When the index is derived data, an index lagging behind data is acceptable during recovery, provided the application does not silently serve wrong query results.

## 2. What Fields Does an Index Entry Need?

An entry usually needs enough information to identify the right record and verify it:

| Field | Purpose |
|---|---|
| `key` | Lookup key, such as `accountId` |
| `segmentId` or generation | Identifies the file/segment containing the record |
| `offset` | Byte offset where the record starts |
| `length` | Bytes to read or record region bounds |
| `sequence` | Sequence of the indexed record |
| `revision` | Entity version, helping detect stale writes |
| `recordChecksum` or fingerprint | Verifies the read record matches the entry |
| `deleted`/tombstone | Represents a deleted key |

Do not store only `key -> offset` if the log spans multiple segments, undergoes compaction, or has in-place updates. After a segment is replaced, an old offset can point to a different record. The index must bind to a generation or segment identity so readers catch stale entries.

## 3. Writes Must Be Treated as a Logical Transaction

Updating key `account-A` may involve:

1. Serializing the new record.
2. Appending the record to the data log.
3. Confirming the record committed per durability policy.
4. Creating an index delta mapping `account-A` to the new offset.
5. Writing the index delta or updating the index snapshot.
6. Syncing the index if immediate durability is required for the index.
7. Acknowledging the operation to the caller under the chosen contract.

Looking solely at individual I/O calls, these touch two independent files. At the business level, they are one logical update requiring a commit boundary and a recovery process. Java provides no portable atomic transaction spanning multiple `Path` objects simply by calling `Files.write` or `FileChannel.force` on each file.

## 4. Why Write Ordering Matters

Consider two write orders:

<escape>```text
Index first, data second:
  1. index[key] = new offset
  2. append data at new offset

Data first, index second:
  1. append data at new offset
  2. index[key] = new offset
```</escape>

If writing the index first, a crash between steps can leave the index pointing to nonexistent bytes or an incomplete record. Readers may hit EOF, an old record at that offset, or garbage bytes.

If writing data first, crashing after data commits but before the index updates means the new record exists while index queries may still return the old record. This case is usually much easier to recover when the data log is the source of truth: startup replays data past the index checkpoint.

Consequently, with rebuildable indexes, the standard choice is **commit data first, update index second**. However, if the API only reports success once index queries immediately reflect the new value, callers must receive acknowledgment only after the index reaches the required watermark or the system supports catch-up reads from the data log.

## 5. Defining the Consistency Contract for Readers

Several commitment levels exist:

| Level | Permitted Behavior | Requirements |
|---|---|---|
| Eventual index consistency | Index may lag; readers can briefly see stale values | Watermark, replay, and bounded lag |
| Read-your-writes | Callers see what they just wrote once acknowledged | Ack only after index updates or read catch-up by sequence |
| Strong lookup consistency | All lookups after commit see the latest committed version | Writers and readers share lock/manifest protocol or consistent snapshots |
| Rebuild-before-serve | No lookups served while index mismatches data | Startup/recovery completes before opening queries |

Do not make readers guess whether the index is fresh. Publish `indexAppliedSequence` and `dataCommittedSequence`, or use generations/manifests to identify which data-index pair is consistent. If the index lags, the application can block queries, return not-ready, or fall back to scanning per policy.

## 6. Using Sequences to Track Index Progress

Each data record carries a sequence increasing in commit order. The index retains `appliedSequence`, showing how far it has processed.

Example:

```text
dataCommittedSequence = 500
indexAppliedSequence  = 497
index lag              = 3 records
```

The index must apply records 498, 499, and 500 in exact order. Do not store only a last-updated timestamp because clocks can skew or step backward. Sequence paired with generation/partition is a far more reliable watermark.

The index checkpoint must be persisted alongside the index snapshot or index journal via a safe procedure. If a checkpoint is written before its corresponding entry, the application may believe a record is indexed even though the entry is missing. If entries are written before the checkpoint, replay may reapply them; hence index operations must be idempotent by sequence/revision.

## 7. Simple Pattern: Data Log as Source of Truth, Index as Derived Data

A write workflow might look like:

1. Acquire the writer lock for the logical store.
2. Read `lastCommittedSequence` and compute the next sequence.
3. Write the record with key, sequence, payload, and checksum to the data log.
4. Call `force` per commit policy.
5. Once the data record commits, write the index delta carrying the same sequence, key, offset, length, and revision.
6. Sync the index delta or update the index snapshot per policy.
7. Advance the index watermark once the delta is durably applied.
8. Release the lock and return per consistency contract.

If a crash occurs at step 5 or 6, the data record remains the authoritative source. On startup, the index sees its checkpoint is behind the data sequence and replays the missing deltas. If a crash occurs after the index delta is durable but before the caller receives a response, retries must recognize the event/transaction ID to avoid duplicating business side effects.

## 8. Writing Data and Index Deltas via Append-Only Journals

Instead of mutating an on-disk hash table directly, index deltas can be written to a separate journal file:

```text
data.log:
  seq=501 PUT account-A offset=12000 length=96 checksum=...

index.log:
  seq=501 SET account-A -> segment-3, offset=12000, length=96
```

The index journal records `SET`, `DELETE`, or `MOVE` commands by sequence. On startup, the application loads the index snapshot and replays the index journal past the checkpoint. If the index snapshot is corrupted, it can be rebuilt from `data.log`.

Advantages:

- Avoids rewriting the entire index on every change.
- Index deltas have their own framing and checksums.
- Exact last applied delta can be identified cleanly.
- Easy to detect index lag and replay idempotently.

Limitations:

- Requires periodic index journal compaction.
- Data log and index journal are still two files; ordering and recovery protocols remain necessary.
- Must identify which index deltas correspond to committed transactions in the data log.

## 9. Crash Windows When Writing Two Files

Assuming `data.log` is the source of truth and the index is rebuildable:

| Crash Point | Possible State | Recovery |
|---|---|---|
| Before data append | No new change | Retry via request ID |
| Mid data append | Incomplete tail possible | Scan framing/checksum, discard incomplete tail per policy |
| After data write, before force | Bytes may not be durable | Recovery identifies valid/committed records |
| After data force, before index delta | Data committed, index stale | Replay data after `indexAppliedSequence` |
| Mid index delta write | Index journal has partial tail | Truncate index journal to valid prefix, then replay from data |
| After index delta force, before checkpoint | Delta may be replayed again | Apply idempotently by sequence/revision |
| After checkpoint, before caller ack | Both data and index updated | Retries must recognize request/event ID |

The critical rule is never letting the index checkpoint advance ahead of verified index content. If the checkpoint and index entries reside in one snapshot, publish them together. With an append-only index journal, the checkpoint can be derived from the last valid sequence or stored in a generation snapshot.

## 10. Never Update Indexes Before Data Commits

A valid index entry must point to an existing, confirmed record. If the index is written before data, a crash can create dangling pointers.

If performance requires preparing an index entry in memory before data commits, that entry must stay in an internal pending state, invisible to external readers. Publish it only after the data record commits. Pending entries can be held in a transaction context and flipped to visible once the commit marker is written and forced.

If an index is updated in place, consider per-page or per-bucket checksums or generations to catch torn writes. If the index is non-rebuildable and must be protected like primary data, use a WAL or copy-on-write protocol for the index itself.

## 11. Write-Ahead Logs for Index Updates

Write-ahead logging (WAL) records the information needed for recovery before overwriting primary structures. A WAL record might contain:

- Transaction ID and sequence.
- Key to update.
- Old or new index value, depending on redo/undo protocol.
- Offset/length of the data record.
- Checksum and commit marker.

The fundamental WAL rule is that the log describing a change must be durably written before the structure it protects is considered updated. During recovery, the application identifies committed transactions and runs redo or undo per protocol.

When an append-only data log is the authoritative source, the data log itself can serve as the write-ahead source for the index: the index is merely a projection rebuilt from committed records. A third WAL is unnecessary if the log already holds everything needed to reconstruct the index. If the index holds state not derivable from the data log, write an index delta or corresponding WAL.

## 12. Copy-on-Write Generation Index Writes

When an index snapshot is large and needs full replacement, create a new generation:

```text
store/
├── data-0008.log
├── index-0008.dat
├── data-0009.log
├── index-0009.dat
└── CURRENT
```

Procedure:

1. Hold the writer/maintenance lock.
2. Build the new data/index generation or a new index snapshot from committed data.
3. Write and force the generation files.
4. Re-read and verify checksums, sequences, and index entries.
5. Write `CURRENT.tmp` pointing to the new generation.
6. Force the temporary manifest and publish via atomic move if supported by the provider.
7. New readers open the generation named by the manifest.
8. Delete old generations only when no readers or backups need them.

The manifest is the single point of publication. Readers never pick the file with the newest timestamp because an incomplete generation may exist. If a crash occurs before publishing the new manifest, the old generation stays current. If a crash occurs after publication, readers validate the new generation.

Atomic move and `force` still have provider limitations; calling `force` on a file does not automatically sync directory entries. Test manifest behavior on the target filesystem and document the promised durability level.

## 13. Per-Key Index Updates and Avoiding Lost Updates

Two writers may update the same key nearly concurrently:

1. Writer A reads entry revision 8.
2. Writer B also reads revision 8.
3. A writes data revision 9 and updates the index to revision 9.
4. B writes another data revision 9 and overwrites A's index entry.

This can lose an update or leave the index pointing to a record other than the last one in commit order.

Coordination options:

- A single writer thread processes all appends and index deltas in order.
- Lock the whole store during read-modify-write operations.
- Lock per key/partition so distinct keys run concurrently.
- Use revision compare-and-set to detect writers acting on stale state.

If multiple keys share one transaction, acquire locks in a global order to avoid deadlocks and publish index updates only after the transaction commits.

## 14. Locks Must Span the Consistency Boundary

If a lock is held only when appending data and released before writing the index delta, Writer B can append the next sequence and update the index ahead of Writer A. That can push the index checkpoint past record A even though entry A has not been applied.

Align lock scope with the contract:

- If a writer queue serializes the data log, the index applier can be a separate consumer maintaining its own checkpoint.
- If the API requires read-your-writes, the writer must wait until the index applier reaches the committed sequence or update the index inside the same coordination scope.
- When using multiple lock files, enforce consistent acquisition order and reverse release order.
- Use one stable lock file for the logical store; never lock a data file that will be atomically replaced.

In-JVM locks (`ReentrantLock`) and cross-process `FileLock` have different scopes. Coordinate local locks first before acquiring a file lock to prevent `OverlappingFileLockException` within the same JVM.

## 15. Handling Deletes with Tombstones

Deleting a key does not necessarily mean erasing old records from the data log immediately. With append-only stores, write a tombstone:

```text
seq=520 PUT account-A offset=...
seq=538 DELETE account-A
```

The index marks `account-A` deleted or removes it from the lookup map, yet the tombstone/sequence must persist long enough so replay and replication do not resurrect the old record.

If you remove the index entry immediately without writing a tombstone to the authoritative source, rebuilding from older data logs can restore the deleted key. Tombstones are dropped only once compaction confirms all required snapshots and consumers have passed the deletion sequence.

## 16. Readers Must Verify Index Entries

A lookup should never trust an offset blindly. Readers can:

1. Read the index entry and check generation/segment ID.
2. Verify offset and length fit inside segment size.
3. Read the record via positional I/O.
4. Verify framing, checksum, and key inside the record.
5. Compare the record's sequence/revision against the entry.
6. On mismatch, flag the index suspect and fall back to scan/rebuild per policy.

Verifying the key inside the record is critical when an index is corrupted or offsets drift. If `account-A`'s entry points to `account-B`'s record, the reader must report corruption rather than returning B's payload under key A.

To lower overhead, checksums can be verified on segment open or per page/block, checking only entry metadata on each lookup. Verification rigor must fit the threat model and the cost of returning wrong data.

## 17. Detecting Stale or Ahead Indexes

Compare watermarks:

| Condition | Interpretation | Action |
|---|---|---|
| `indexAppliedSequence < dataCommittedSequence` | Stale index | Replay data log past checkpoint |
| `indexAppliedSequence == dataCommittedSequence` | Watermarks match | Still check generation/checksum as needed |
| `indexAppliedSequence > dataCommittedSequence` | Index may belong to another generation or was written wrongly | Do not use index; verify manifest/backup |
| Watermarks equal but generations differ | May be an index from another log | Reject or rebuild |
| Entry sequence exceeds watermark | Entry uncommitted in index snapshot | Do not expose entry |

Never compare numeric sequences alone when multiple partitions or generations exist. Watermarks must be bound to log ID, partition ID, epoch, and generation.

## 18. Rebuilding the Index from the Data Log

If the data log is the source of truth, rebuilds can scan from the generation's starting sequence:

1. Acquire a recovery/maintenance lock to stop writers from mutating the source during scan, or read a closed snapshot/segment.
2. Create a new temporary index generation.
3. Read data records in sequence order.
4. Skip uncommitted records or transactions lacking commit markers.
5. For each `PUT`, update the key to the latest offset/length/revision.
6. For each `DELETE`, apply the tombstone.
7. Write `indexAppliedSequence` at the processed commit boundary.
8. Force and validate the new index.
9. Publish the generation via the manifest.
10. Only then serve lookups from the new index.

Rebuilds must be deterministic: the same data log and schema must produce the exact same mapping. If record ordering or latest-version tie-breaking is ambiguous, a rebuild may diverge from a prior run.

## 19. Index Delta Replay Must Be Idempotent

If an index delta at sequence 601 is applied and the application crashes before saving the index checkpoint, startup may replay delta 601 again. A `SET key -> entry` operation can be idempotent given the same sequence and payload; an `increment count` or appending a duplicate node to a list is not.

Each delta should include sequence and revision. When applying:

- If delta sequence is below the watermark, skip per policy.
- If equal to the watermark, verify delta identity; same sequence with a different payload indicates corruption.
- If equal to the next expected sequence, apply it.
- If past the expected sequence, report a gap or recover missing deltas.

If the index snapshot and checkpoint are published in one generation together, a crash before publication keeps the old generation; a crash after publication keeps both the new mappings and watermark.

## 20. Multiple Records in One Transaction

A transaction updating multiple keys may modify multiple index entries:

```text
BEGIN tx-91
  PUT account-A
  PUT account-B
  DELETE account-C
COMMIT tx-91
```

If readers see the new A, old B, and undeleted C in the index, state can violate business invariants. Apply transaction index deltas only after the data commit marker is valid. For generation-published indexes, build a generation holding all deltas and swap the manifest once.

If the index updates entries in place, a WAL/transaction protocol is required so recovery redoes or undoes the entire transaction. Never assume calling `force()` per entry makes multi-key changes atomic.

## 21. Compacting Data and Indexes

Compaction moves records to new segments, changing offsets. The old index becomes invalid even when keys and payloads are unchanged.

A safe procedure:

1. Pick snapshot sequence `S` and acquire the compaction lock.
2. Build new data segments containing records live as of `S`.
3. Build a new index pointing to the new segment offsets.
4. Verify every entry points to a record with the right key/revision.
5. Force the data and index generation.
6. Publish a manifest containing the new generation and sequence `S`.
7. Retain the old generation until active readers finish and backup policy allows deletion.

Never update the index to point to new offsets before the new data segments are validly published. Readers must use manifest snapshots so a new index generation never mixes with an old data generation.

## 22. Testing Crash Points and Consistency

| Failure Point | Possible State | Test Criterion |
|---|---|---|
| Crash before data append | No new record | Retry introduces no unintended changes |
| Crash mid data record | Incomplete tail | Recovery identifies and discards tail per protocol |
| After data force, before index delta | New data, stale index | Index rebuild/replay finds new record |
| Mid index delta | Index journal has partial tail | Truncate index journal and replay |
| After index delta, before checkpoint | Delta may replay again | Idempotent apply, no duplicate entries |
| Checkpoint ahead of entries (fault fixture) | Index watermark ahead | Recovery rejects index or rebuilds |
| Index points to wrong key/offset | Lookup might return wrong record | Reader checks key, sequence, and checksum |
| Two writers on same key | Risk of lost update | Lock/revision prevents old update overwriting |
| Crash across multi-key transaction | Partial index | Recovery applies all or discards transaction |
| Compaction mid-publish | Data/index generation mismatch | Manifest holds consistent old or new generation |

Tests should inject faults at every write, force, checkpoint, and publish boundary. Killing a process does not fully simulate OS crashes or power loss; if durability at those levels is required, test separately on the target VM, filesystem, and storage hardware.

## 23. Observation and Operations

Useful metrics:

- `dataCommittedSequence`.
- `indexAppliedSequence`.
- `indexLagRecords` per log/partition.
- Lookups falling back to scans.
- Entry checksum/key/revision mismatches.
- Index replay and rebuild durations.
- Current generation and generations currently held by readers.
- Retained tombstone count and retention watermark.
- Post-startup index rebuild count.

If index lag grows, inspect data writer and index applier throughput. If lookup mismatches increase, check compaction, offset arithmetic, generations, and concurrent updates. If rebuilds occur frequently, locate the root cause such as non-durable checkpoints, truncated index journals, or faulty publish protocols.

Never log sensitive payloads. Keys may require hashing or redaction; sequence, generation, offset, and error category are usually sufficient for diagnostics.

## 24. Implementation Checklist

Before releasing a data-and-index write mechanism, confirm:

- Is the data store or index defined as the source of truth?
- Can the index be rebuilt from the data log?
- Are data records committed before the index points to them?
- Do index deltas include sequence, revision, offset, length, and generation?
- Is `indexAppliedSequence` persisted safely alongside index state?
- Do readers verify key/checksum/revision of the record at the offset?
- Is there an explicit replay/fallback process for stale indexes?
- Are ahead indexes or generation mismatches rejected?
- Do writers and index appliers share consistent locks and update ordering?
- Do multi-key transactions have commit markers and a recovery protocol?
- Are tombstones retained until retention/compaction is safe?
- Does compaction publish data and index under the same generation/manifest?
- Are crashes tested at each write and checkpoint point?
- Are backups and rebuild/restore procedures tested?

Coordinating data and indexes requires a single authoritative data source, a strict write ordering, and clear commit boundaries. For rebuildable indexes, commit the data log first and apply index deltas in sequence order; advance the checkpoint only after the corresponding mappings are verified. When replacing the entire index, use new generations and a manifest as the point of publication. Combining locking, idempotency, lookup validation, and data-log rebuilds enables the system to recover from crashes without letting the index point to uncommitted data or losing recent updates.
