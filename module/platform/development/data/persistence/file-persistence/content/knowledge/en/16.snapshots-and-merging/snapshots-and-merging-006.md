# Merging Data to Remove Old Versions and Deleted Records

In file-based storage systems, updating a record usually does not overwrite the old record immediately. The application may append a new version to a log or write to a new segment while the old version remains on disk. When deleting a key, the system also commonly writes a delete record (tombstone) to indicate that older versions are no longer visible.

Compaction is the process of reading input segments, merging them by key and version order, discarding obsolete data under safety rules, and writing out a more compact new generation. Compaction can reduce storage space, the number of segments needing lookup, and unnecessary reads. However, deleting the wrong version or tombstone can cause old data to reappear, break snapshots currently used by readers, or leave recovery without sufficient information.

Therefore, compaction must understand version ordering, snapshot boundaries, segment scopes, and retention conditions before discarding any record.

## 1. Why Is Compaction Needed?

Suppose an application updates the same key multiple times:

~~~text
segment-01:
  customer-42, seq=10, value="Gold"

segment-02:
  customer-42, seq=18, value="Platinum"

segment-03:
  customer-42, seq=25, value="Diamond"
~~~

If the read rule selects the highest sequence, the current value is `Diamond`. The two previous versions are no longer needed by new readers if the system does not support historical snapshots.

A deleted key might look like this:

~~~text
segment-01:
  order-77, seq=12, PUT, value="..."

segment-02:
  order-77, seq=20, PUT, value="..."

segment-03:
  order-77, seq=31, DELETE
~~~

The tombstone at sequence 31 shadows the older `PUT` versions. If only the tombstone is deleted while leaving `PUT` in an older segment, the next lookup may return `order-77` even though the user deleted it. This phenomenon is called resurrection (old data coming back to life).

Compaction addresses both kinds of redundancy:

- Multiple versions of a key can be collapsed according to snapshot policy.
- Tombstones and old versions can be removed once the system proves no reader or segment still needs them.
- Multiple small segments can be merged into fewer larger segments.
- Indexes, Bloom filters, and manifests can be rebuilt consistently with the output data.

### Compaction Differs from Backup and Snapshot

| Concept | Purpose | Removes Old Versions? |
|---|---|---|
| Backup | Retains copies for restoration | No; typically must keep enough data needed for restoration |
| Snapshot | Gives readers a consistent state at a point in time | No; may need to preserve historical versions |
| Compaction | Merges segments and removes data no longer needed | Yes, per retention and snapshot policy |
| Cleanup | Deletes temporary files, expired generations, or orphan data | May delete files, but requires ownership and retention verification |

Compaction does not mean deleting old files as soon as new files are created. The output generation must be validated and published first; input segments may only be deleted after no reader, snapshot, backup, or recovery process still needs them.

## 2. Versioned Record and Tombstone Model

A record can be represented by the following fields:

| Field | Meaning |
|---|---|
| key | Logical key of the record |
| sequence | Monotonically increasing sequence within log or partition scope |
| kind | Operation type: `PUT` or `DELETE` |
| value | Payload for `PUT`; `DELETE` has no payload |
| timestamp | Write time, if required by business logic |
| checksum | Verifies record integrity |

Example:

~~~text
key=account-9, sequence=41, kind=PUT, value="active"
key=account-9, sequence=56, kind=PUT, value="suspended"
key=account-9, sequence=72, kind=DELETE
~~~

Current readers select the record with the highest sequence for the key. If the winning record is `PUT`, the key exists. If the winning record is `DELETE`, the key is treated as nonexistent.

Do not use a standalone timestamp as version order if clocks can skew or two writers share a timestamp. Sequences must be issued under a consistent rule, such as a per-partition sequencer or log-increasing sequence. If multiple partitions issue independent sequences, include partition ID in comparison scope or use version vectors or other suitable metadata.

### Tombstones Are Control Data

A tombstone is not merely an empty record. It carries the meaning that all older versions of the key must be shadowed. During merging, tombstones must participate in version ordering just like `PUT`.

~~~text
PUT(seq=12) < PUT(seq=20) < DELETE(seq=31)
                              |
                              +-- key is deleted for new readers
~~~

A tombstone must exist long enough that every segment holding older `PUT`s has been processed or proven unreachable during lookup. If the system supports historical snapshots, tombstones must also survive so readers at sequences earlier than the deletion point can still see prior versions.

### Determining Version Ordering

A common rule sorts by:

1. Key ascending using the published comparator.
2. Sequence descending within the same key.
3. If sequences collide, apply a deterministic tie-break rule or treat it as a data conflict.

Do not rely on filename order to pick the latest version. Segment names only identify data sources; the sequence inside the record defines business order.

If two records share the same key and sequence yet differ in payload or kind, do not arbitrarily pick one by read order. That may indicate a sequence allocation bug or corruption; compaction should stop and report an error for investigation.

## 3. Snapshot Readers Determine Which Versions Are Retained

If the application only supports current state, compaction can keep only the latest version of each key. However, if readers can open snapshots at older sequences, compaction must retain enough versions to serve those snapshots.

Suppose a key has versions:

~~~text
seq=10 PUT "A"
seq=20 PUT "B"
seq=30 DELETE
seq=40 PUT "C"
~~~

A reader with snapshot sequence 25 must see `B`. A reader with snapshot sequence 35 must see the key as deleted. A reader with snapshot sequence 45 must see `C`.

If compaction keeps only `seq=40`, the reader at sequence 25 loses the data matching its snapshot.

### Low Watermark

A common approach defines a low watermark (the oldest snapshot boundary still permitted for reading). Let the watermark be `W`:

- Keep every version with `sequence > W`, because newer snapshots may need them.
- For each key, also keep the newest version with `sequence <= W`, as it is the version a snapshot at `W` must observe.
- Older versions beyond that can be dropped if not needed by backups, replication, or other historical policies.

Example `W = 25`:

~~~text
seq=10 PUT "A"      -> can be dropped
seq=20 PUT "B"      -> keep: version at watermark
seq=30 DELETE       -> keep: snapshots newer than 30 need to see deletion
seq=40 PUT "C"      -> keep: snapshots newer than 40 need to see new value
~~~

The watermark must be computed from active snapshots/readers and other retention constraints. If a reader may continue using snapshot sequence 12, `W` cannot be 25. The system needs snapshot registration, leases, or a verifiable snapshot age limit.

### Snapshots Must Not Live Forever If Compaction Needs to Reclaim Space

A reader holding an old snapshot can force many versions to persist for a long time. This is a practical trade-off:

- Allowing older snapshots increases retained storage space.
- Bounding snapshot age lets compaction reclaim data sooner.
- Expired-lease readers must be handled explicitly: reject continuation, open a new snapshot, or return an error.
- Never silently delete versions referenced by a valid snapshot.

Snapshot retention is a contract between the storage engine and readers. It cannot be solved simply by checking file modification times.

## 4. When Can a Tombstone Be Purged?

A tombstone may be purged only when the system proves no valid read path can observe an older version shadowed by that tombstone.

Conditions that generally must hold simultaneously:

1. The tombstone's sequence does not exceed the low watermark (`sequence <= W`), so no active snapshot needs to see the version prior to deletion.
2. All segments that could contain older `PUT` versions have been included in the same compaction or proven no longer to contain that key.
3. No uncompacted segments at other levels could cause the old key to reappear.
4. Backups, replicas, exports, or consumers needing tombstones have progressed past the corresponding sequence.
5. Retention and recovery policies allow removing that deletion record.

If compaction processes only a subset of segments, tombstones usually must be retained. Another unselected segment may still hold an old `PUT`. Removing the tombstone too early allows lookups hitting the remaining segment to return deleted data.

### Example of a Tombstone Not Yet Safe to Purge

~~~text
L0/segment-A: key=x, seq=10, PUT
L0/segment-B: key=x, seq=20, DELETE
L1/segment-C: key=x, seq=5,  PUT

Compaction merges only A and B:
  result: tombstone seq=20

Segment C still holds PUT seq=5.
If tombstone seq=20 is dropped now:
  lookup may return PUT seq=5 from C.
~~~

The tombstone must be retained until compaction covers segment `C` or another proof confirms all older data has been eliminated.

### Tombstones at the Bottommost Level

Some storage engines only purge tombstones when compaction covers the bottommost level for the corresponding key range. At that point, no deeper level contains older versions that could resurrect.

If compaction does not cover the full key range, check range overlap. A tombstone for key `m` can be purged when every segment that could possibly contain key `m` has been inspected; compacting the entire database is unnecessary if range metadata is trustworthy.

### DELETE and Expiry Are Not Completely Identical

TTL/expiry can create a time-based expired state. If snapshot readers need to reconstruct state at a historical point in time, specify which point in time expiry is evaluated against. Do not automatically convert expired records into tombstones and purge them if older snapshots still need to observe the pre-expiry value.

Two common interpretations of TTL exist:

- **Read-time expiry:** a record expires when read time is greater than or equal to `expiresAt`; valid interval is `[createdAt, expiresAt)`. Historical snapshots must know their logical read time to decide whether the record is still valid.
- **Expiry as a data mutation:** a background task emits a tombstone at a defined sequence. From there, expiry follows the exact same versioning and watermark rules as `DELETE`.

Do not mix both interpretations in the same store without explicit schema/versioning and conversion rules. If compaction generates tombstones using the current clock, record a reproducible sequence or logical marker; never use wall-clock timestamps for version ordering instead of sequences.

## 5. Selecting the Input Data Scope

Compaction must never scan an arbitrary group of files and assume the rest contain no older versions. Before running, determine the input set from the manifest/catalog:

- List of published segments and generations.
- Level or partition of each segment.
- Key range from `minKey` to `maxKey`.
- Sequence range from `minSequence` to `maxSequence`.
- Minimum still-valid snapshot/reader watermark.
- Replica, backup, export, or consumer watermarks if they need tombstones.
- Other segments that may contain old keys within the same key range.

Each job should have a compaction ID, input generation, list of input segment IDs, key range, sequence range, and watermark captured at start time. Input segments must stay immutable throughout the job; pins or leases prevent GC from deleting them before the job completes.

### Selecting Inputs by Level and Key Range

In an LSM-style store, segments at lower levels often have overlapping key ranges, while higher levels can be organized so files have little or no overlap. When selecting inputs:

1. Select one or more segments to reduce read amplification.
2. Expand the input set to include same-level/same-range segments that may contain old versions of the relevant keys.
3. Check overlaps with deeper levels before deciding to purge tombstones.
4. Estimate output size and required free space.
5. Record the input manifest version to detect concurrent changes.

Partial compaction can merge data but generally must retain tombstones. Only compaction covering all sources that could hold older versions in the key range qualifies to drop tombstones.

## 6. Merge Algorithm and Version Retention

Inputs already sorted by key and sequence can be merged using a k-way merge. Each input keeps a cursor; a priority queue picks the next record under a unified comparator. Memory usage scales only with the number of input streams and versions of the key currently being processed, rather than loading the entire dataset into RAM.

Comparator rules must remain stable across all program versions:

1. Compare keys using the comparator defined in the format.
2. Within the same key, sort sequence descending.
3. If sequences are equal, check whether records are identical by identity/checksum; if payloads or kinds differ, report a conflict/corruption.

Condensed pseudocode:

~~~text
watermark = minimum_active_snapshot_sequence()
inputs = pin_and_open_selected_segments()

for each key in merged_key_order(inputs):
    versions = read_all_versions_for_key_descending_sequence()
    verify_no_conflicting_duplicate_sequences(versions)

    keep all versions where sequence > watermark
    keep newest version where sequence <= watermark

    if newest_at_or_below_watermark is DELETE:
        if all_older_sources_for_key_are_covered
           and no_snapshot_replica_backup_needs_tombstone:
            drop tombstone and older versions
        else:
            keep tombstone

    write retained versions to output segment

finish output, build index/filter, verify checksums
publish new manifest generation
~~~

This is conceptual logic. A production implementation must stream per key, bound the number of versions per key, check overflow/record lengths, and handle I/O errors. Never skip a corrupted record and continue merging as though the data were valid.

### Example of Version Retention by Watermark

Suppose watermark `W = 25` and the input set covers all relevant segments:

| Sequence | Record | Decision |
|---:|---|---|
| 10 | PUT A | Drop unless other retention applies |
| 20 | PUT B | Keep as the version at `W` |
| 30 | DELETE | Keep because snapshots newer than 30 must see the deletion |
| 40 | PUT C | Keep because snapshots newer than 40 must see the new value |

A reader at sequence 25 sees `B`; a reader at 35 sees the key as deleted; a reader at 45 sees `C`. If a reader exists at sequence 12, the effective watermark must be less than or equal to 12 and retention decisions change accordingly.

### Duplicates and Sequence Gaps

Two records with identical key/sequence and identical content may be duplicates from retries, but may only be collapsed if the format defines identity and idempotent semantics. If identical sequences differ in kind or payload, stop compaction and raise an error. Sequence gaps are not necessarily corruption if sequences are allocated globally across multiple partitions; compare within the defined sequence scope.

## 7. Writing Output and Publishing a New Generation

Compaction does not modify input segments in place. Output is written to new files in staging so crashes never lose source data:

1. Create a staging directory tied to the compaction ID and target generation.
2. Write output segments in key/sequence order; each block has length and checksum.
3. Force output segments.
4. Build indexes, sparse indexes, Bloom filters, or range metadata from the output; force these files.
5. Build a new manifest referencing the output while preserving segments outside the input set.
6. Verify the manifest, record counts, key ranges, sequence ranges, and digests.
7. Force the manifest and publish the pointer/generation under the commit protocol.
8. Only after durable publication, mark input segments as retired.

The new manifest must be built from the reconciled current manifest, not solely from a snapshot captured when compaction began. If writers appended new segments while compaction was running, the published manifest must preserve those new segments.

~~~mermaid
flowchart TD
    A[Pin input generation and segments] --> B[Merge into staging]
    B --> C[Force output segments and indexes]
    C --> D[Build and validate new manifest]
    D --> E{Base manifest still compatible?}
    E -->|Yes| F[Publish new generation]
    E -->|No| G[Rebase metadata or retry]
    F --> H[Retire input segments]
    H --> I[Wait for reader and backup pins]
    I --> J[Garbage collect old files]
~~~

If publication fails or its outcome is unknown, do not delete inputs. Startup recovery must reconcile `CURRENT`, manifests, and compaction IDs to determine whether output was published or remains staging-only.

## 8. Concurrent Writers and Preventing Lost Updates

Compaction commonly runs in the background while writers continue appending. Distinguish:

- **Input data:** immutable segments pinned when the job starts.
- **Concurrent writes:** new segments or journals created after the input generation.
- **Manifest publication:** metadata updates must retain both compaction output and concurrent writes.

A safe workflow can:

1. Capture the base manifest version and pin input segments.
2. Merge inputs without holding writer locks for the entire long duration.
3. When preparing to publish, acquire a short lock for metadata/manifest.
4. Reread `CURRENT` and the latest manifest.
5. Verify input segments are still referenced and no other compaction has replaced them.
6. Build the new manifest by removing exact input segments, adding outputs, and keeping every segment appended after the base version.
7. If conditions no longer hold, perform a controlled rebase or discard output and rerun.
8. Atomically publish the pointer under the protocol.

Never publish a stale manifest just because compaction finished. Doing so can drop from the catalog segments created by writers during the merge, causing logical data loss even while physical files remain.

Tombstone purging requires extra care beyond ordinary merging. If a newly added segment or an excluded input could hold older `PUT` versions, do not purge tombstones for that key/range. Whenever coverage cannot be proven, retain the tombstone and let a broader compaction handle it later.

## 9. Crash Recovery During Compaction

Compaction requires durable state or state derivable from manifests:

| Crash Point | Possible Remaining State | Recovery |
|---|---|---|
| Before writing output | Only input segments | Discard job or rerun |
| Mid-segment write | Incomplete temp/staging | Unreferenced; quarantine/delete after verification |
| After forcing output, before manifest | Complete but orphan output | Discard or resume if job metadata is trustworthy |
| After staging manifest, before publish | Output and manifest inactive | Keep inputs; reconcile transaction |
| After publish, before retiring inputs | New generation active, inputs intact | Verify manifest and mark inputs retired |
| After retire, before GC | Inputs not yet deleted | GC continues after checking reader/backup pins |
| Mid-GC | Some old files deleted | Read current manifest; continue deleting only unreferenced files |

Recovery does not guess state from filenames or timestamps. Use generation IDs, compaction IDs, manifest digests, and commit records. File deletion must be the final step and must be safe to re-run.

If output was published before operational event logs were written, `manifest`/`CURRENT` is the source determining commit state. Logs aid investigation; they do not replace commit metadata.

## 10. Retention, Backups, and Replication

Snapshot watermarks are only one data-retention constraint. Before purging versions or tombstones, also account for:

- Active snapshots/readers.
- Backup snapshots and retention windows.
- Replicas or followers that have not yet received up to the corresponding sequence.
- Consumer/export jobs needing to read historical logs.
- Audit or recovery policies requiring retention of delete records.
- Migration jobs reading older generations.

Consistent backups must pin a generation or snapshot along with its manifest and journal boundary. If a backup copies only some segments during compaction publication, it may produce an incomplete copy. Tombstones may need to survive longer than the reader low watermark if backups/replicas still need them.

If replication lags, a replication watermark is needed. Tombstones can only be purged after all required replicas have advanced past the deletion sequence and no bootstrap mechanism still needs old segments. For replicas offline too long, policy must specify snapshot rebuild vs. rejecting catch-up; do not retain tombstones indefinitely without operational bounds.

## 11. Scheduling, Disk Space, and Backpressure

Compaction consumes CPU, memory, disk bandwidth, and temporary disk space. Until output is published, inputs and outputs coexist; peak disk usage can approach input plus output plus overhead.

Scheduling signals:

- Number of small segments in lower levels.
- Read amplification or number of files opened per lookup.
- Ratio of obsolete bytes/versions.
- Tombstone density and deleted key count.
- Compaction debt or segment age.
- Free space and data growth rate.
- Snapshot/replica watermarks retaining large amounts of data.

Load controls:

- Limit concurrent compactions per disk/partition.
- Throttle read/write bytes per second.
- Prioritize jobs that reduce read amplification or prevent running out of space.
- Stop starting new jobs when disk reserve is low.
- Avoid multiple jobs picking overlapping input ranges.
- Abort or retry jobs when the input manifest changes incompatibly.
- Set staging quotas and clean up orphans after reconciliation.

Do not run compaction solely on a fixed timer while ignoring workload. Nor defer it indefinitely: growing compaction debt can increase read latency and disk usage until the store lacks room to write output.

## 12. Operational Metrics and Logs

Every job should log compaction ID, input generation, output generation, input segment list, key range, watermark, start/end times, and outcome.

Useful metrics:

| Metric | Meaning |
|---|---|
| compaction_duration_seconds | Duration of a job |
| compaction_input_bytes_total | Bytes read from inputs |
| compaction_output_bytes_total | Bytes written to output |
| compaction_records_dropped_total | Old versions dropped |
| compaction_tombstones_kept_total | Tombstones retained |
| compaction_tombstones_purged_total | Tombstones eligible for purge |
| compaction_pending_segments | Segments awaiting compaction |
| compaction_debt_bytes | Estimated data needing compaction |
| compaction_staging_bytes | Unpublished output space |
| compaction_failures_total | Failed jobs by error code |
| snapshot_oldest_sequence | Oldest snapshot watermark |
| replication_low_watermark | Progress of the slowest replica |

Do not use keys or segment IDs as metric labels if cardinality is unbounded; detailed IDs belong in structured logs. Alert when compaction debt grows continuously, staging consumes excessive space, watermarks are held too long, or tombstone purging stalls abnormally.

## 13. Testing Merge Correctness

Build a simple in-memory reference model to compute expected results at each snapshot sequence. Generate random sequences of `PUT`/`DELETE` operations, split them across multiple segments, and compare results before and after compaction.

Required test categories:

1. Multiple `PUT`s on the same key: retain only versions needed for the watermark.
2. Latest `DELETE`: key does not appear for new readers.
3. Old snapshots: readers still observe the exact version at their sequence.
4. Tombstone and old `PUT` in separate segments: no resurrection.
5. Partial compaction: tombstones must be kept when older segments remain outside inputs.
6. Bottommost compaction: purge tombstones only when the key range is completely covered.
7. Identical duplicate key/sequence: handled per identity policy.
8. Duplicate key/sequence with differing payloads: compaction must fail.
9. Sequence gaps: evaluated within the proper partition scope.
10. Concurrent appends: manifest publication does not drop new segments.
11. Two compactions selecting overlapping inputs: only one job publishes under a valid base version.
12. Reader holding snapshot: GC does not delete pinned segments.
13. Backup/replica lag: tombstones not yet purged.
14. Crashes at every step of staging, force, manifest, publish, retire, and GC.
15. Corrupted checksum in input: stop compaction, never produce output treated as valid.
16. Disk full or I/O error: inputs remain intact and the job can retry.

Property tests should verify that for every valid snapshot, lookup results before and after compaction match. If the store only supports current state, the property can be scoped to the latest committed sequence while still testing that tombstones do not resurrect old keys.

## 14. Pre-Publish Compaction Checklist

- [ ] Input segments taken from a valid manifest and pinned.
- [ ] Key comparator and sequence ordering are stable.
- [ ] Duplicate key/sequence conflicts are detected.
- [ ] Watermark includes active readers/snapshots.
- [ ] Backup, replica, and consumer watermarks are accounted for.
- [ ] Tombstones purged only when all sources holding older versions are covered.
- [ ] Output segments have length/checksum and are forced.
- [ ] Indexes/filters built from the exact output generation.
- [ ] New manifest preserves segments added concurrently by writers.
- [ ] Base manifest rechecked before publish.
- [ ] `CURRENT` published under verified atomic/durability protocol.
- [ ] Inputs retired only after the output generation is active.
- [ ] GC waits for reader, backup, and replica pins to release.
- [ ] Crash recovery and job retries are idempotent.
- [ ] Metrics/logs record compaction ID, watermark, bytes, and outcome.

## 15. Conclusion

Compaction must preserve read results for every valid snapshot while removing versions that are no longer needed. For each key, retain versions newer than the low watermark and the newest version at or below the watermark. Tombstones may only be purged when every segment that could contain older `PUT`s has been covered, no snapshot/replica/backup still needs them, and retention policies allow it. Write output as a new generation, verify and publish the manifest before retiring inputs, and have GC delete files only once no references or pins remain. Whenever input scope, watermarks, or post-crash commit state cannot be proven, keep tombstones/inputs and perform a safer compaction next time.
