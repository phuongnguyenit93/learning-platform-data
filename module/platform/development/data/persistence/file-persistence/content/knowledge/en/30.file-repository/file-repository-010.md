# Comparing Repository Models by Correctness and Operational Cost

A file repository can be organized in several ways: storing all state in a single snapshot file, creating one file per record, grouping files per entity, appending changes to an append-only log, combining snapshots with a write-ahead log (WAL), or publishing immutable generations. Each model simplifies certain operations while shifting complexity elsewhere—such as transactions, recovery, indexing, backups, cleanup, or ongoing operations.

No single model fits every workload. A single snapshot file is straightforward to understand, yet every update may rewrite huge amounts of data. One file per record isolates updates, yet generates high metadata overhead and lacks built-in multi-record transactions. Append-only logs write sequentially with high efficiency, yet require framing, tail recovery, and compaction. Snapshots plus a WAL speed up startup, yet demand exact checkpoint boundaries. Consequently, choosing a model requires balancing **data correctness** against **implementation and operational cost**.

This lesson belongs to the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, focusing on durable file persistence with Java `Path`, `Files`, record formats, and directory structures. Learners practice atomic writes, fsync, inter-process locking, integrity checks, crash recovery, backups, and testing to safeguard data during application failures. Examples target Java 11 or later.

## Objectives

After this lesson, you can:

- Describe the structure, transaction boundaries, and failure modes of each repository model.
- Compare single-file snapshot, file-per-record, directory-per-entity, append-only log, segmented log, snapshot+WAL, and immutable generation models.
- Evaluate read/write costs, metadata operations, disk usage, indexing, and compaction.
- Identify which models satisfy atomicity, concurrency, crash recovery, and backup needs.
- Select models based on dataset size, read/write ratios, and consistency requirements.
- Recognize when a file repository becomes complex enough to warrant a database or storage service.
- Design experiments to validate assumptions prior to deployment.

## 1. Start from Workload and Invariants

Never pick a model merely because it takes fewer lines of code or wins a single microbenchmark. First, characterize the workload:

| Attribute | Questions |
|---|---|
| Dataset size | How many total bytes? Record count and average record size? |
| Reads | Full dataset, by ID, by range, or in chronological order? |
| Writes | New inserts, in-place updates, appends, or deletes? |
| Write ratio | What percentage of requests mutate data? |
| Transactions | Does one update touch one record or multiple related records? |
| Concurrency | Single writer, multiple threads, or multiple processes? |
| Durability | How many recent changes may be lost on a crash? |
| Recovery | How fast must the application restart? |
| Retention | Is history or point-in-time rollback required? |
| Deployment | Local disk, container volume, or network filesystem? |

Next, write down the invariants. For example:

- A record reported as committed must survive restarts per the durability contract.
- Readers must never observe half-written records.
- Indexes and data must belong to the same generation.
- Multi-record transactions must appear atomically (all or nothing).
- Log sequences never duplicate or decrease.
- Cleanup never deletes files referenced by manifests or active readers.
- Restoring a backup yields a parseable, verifiable state.

Invariants eliminate unsuitable models early. If multi-record transactions are mandatory while a model only replaces single files independently, either add a commit protocol or switch models.

## 2. Comparison Axes

Evaluate every model against the same criteria:

1. **Atomicity**: at what boundary is a change published?
2. **Isolation**: how do concurrent writers conflict?
3. **Durability**: which crash classes does committed data survive?
4. **Consistency**: can readers observe mixed state across files?
5. **Recovery**: what must be scanned, replayed, rebuilt, or rolled back?
6. **Read/write cost**: bytes transferred and filesystem operations per change.
7. **Metadata cost**: file counts, directory entries, open/stat/rename/delete calls.
8. **Operational burden**: compaction, backups, monitoring, migrations, and repairs.
9. **Growth behavior**: how performance and complexity scale as data grows.

One model may offer cheap writes yet complex recovery. Another offers clear transactions yet high I/O per update. Evaluate the full lifecycle rather than measuring happy-path write latency alone.

## 3. Model Overview Table

| Model | Typical Write Unit | Strengths | Key Costs / Risks |
|---|---|---|---|
| Single snapshot file | Entire state | Simple to read, verify, and restore | Large rewrites; writers contend on one file. |
| One file per record | One record | Isolated updates; simple ID lookup | Many files and metadata ops; multi-record transactions are hard. |
| Directory per entity | One entity or file group | Clean per-entity lifecycle organization | Directory renames/deletes and multi-file updates need protocols. |
| Append-only log | One appended event/record | Sequential writes; preserves history | Long replays, incomplete tails, compaction, and indexing. |
| Segmented log | Segment of multiple records | Bounds file sizes; segment-level cleanup | Rotation, manifests, and cross-segment recovery. |
| Snapshot + WAL | WAL per update; snapshot per checkpoint | Faster recovery than full log replay | Checkpoint boundaries, WAL retention, and replay complexity. |
| Immutable generations | One complete generation | Consistent reader snapshots; pointer publication | Copy-on-write, temp space, and garbage collection. |
| Content-addressed blobs | One immutable blob by hash | Deduplication, integrity, and reuse | Manifest/reference tracking and orphan cleanup. |

Models can be combined. For instance, an immutable generation may contain segmented logs and indexes; snapshot+WAL may store blobs via file-per-record. When combining models, define explicitly which mechanism governs commits and which merely organizes payloads.

## 4. Single Snapshot File Model

All state is serialized into a single file, such as JSON, a binary record stream, or a custom format with headers/versions/checksums:

~~~text
store/
  current.snapshot
~~~

On updates, the application typically:

1. Reads the current snapshot.
2. Applies changes in memory.
3. Serializes the new state into a temp file on the same filesystem.
4. Forces the file and verifies checksum/format.
5. Publishes the new file via atomic replacement as supported by the provider.

### Correctness

When temp-then-atomic-publish is supported, readers opening the path after publication observe either the old or new snapshot. Readers that already opened the old file continue reading the old object on filesystems supporting that handle semantic; never assume all providers treat open handles identically.

A single snapshot file does not coordinate two concurrent writers. If both read snapshot generation 10, modify it, and publish, the second writer erases the first writer's changes. Serialize read-modify-write via JVM locks and proper inter-process locks, or enforce version compare-and-swap at an authoritative coordinator.

### Operational Cost

- Every commit may re-serialize and rewrite the entire dataset.
- Requires enough free disk space for old snapshot, temp file, and new snapshot concurrently.
- Startup is straightforward: read, parse, and verify one file.
- Backups and restores are simple when snapshots are self-contained.
- Very large files resist partial updates and load partitioning.

### Best Fit When

- Data size is small to medium.
- Write rate is low.
- A single globally consistent state is needed.
- Simple startup and restore outweigh rewrite overhead.

Do not pick this model merely because current data is small if projected growth means each update will rewrite gigabytes.

## 5. File-Per-Record Model

Each record has its own file named from a safe ID:

~~~text
records/
  customer-001.rec
  customer-002.rec
  customer-003.rec
~~~

### Correctness

Individual records can be replaced independently. For safe updates, write new content to a temp file, force it, and publish via atomic replacement where supported. Crashing mid-temp-write preserves the old record, and incomplete temp files are cleaned up later.

The major weakness is multi-record transactions. For instance, transferring funds requires debiting account A and crediting account B. Replacing two separate files is not an atomic transaction: crashing between publications leaves only one account updated. A journal/transaction manifest or shared commit pointer is required for grouped changes.

### Operational Cost

- ID lookups are easy when IDs map deterministically to paths.
- Small updates avoid rewriting the whole dataset.
- File counts scale with records; directory listings, backups, antivirus scans, metadata servers, and cleanups can become bottlenecks.
- Auxiliary indexes may need rebuilding or synchronization with record files.
- Bulk renames/deletes generate heavy metadata workloads.

### Best Fit When

- Records are largely independent.
- Updates typically touch one record per transaction.
- File counts stay within measured limits on a provider with fast metadata handling.
- Indexes can be rebuilt from record files.

With millions or tens of millions of small records, benchmarks must cover open, stat, directory listing, and backup costs; raw byte throughput alone misses real overhead.

## 6. Directory-Per-Entity Model

Each entity lives in a directory containing its main record, attachments, metadata, and local indexes:

~~~text
entities/
  order-1042/
    record.bin
    attachments/
      invoice.pdf
    metadata.json
  order-1043/
    record.bin
    attachments/
      receipt.pdf
~~~

### Correctness

Directories group files sharing a lifecycle and access controls. New entities can be assembled in a staging directory, written completely, and renamed into the main namespace. However, atomic directory renames publish namespace entries per provider semantics; they neither guarantee inner data is durable nor make updating two entities a single transaction.

Updating existing entities still spans multiple files. Replacing `record.bin` and crashing before `metadata.json` leaves a mixed entity state. Use per-entity generation manifests or immutable subdirectories with a pointer swap so readers know which files belong to the same version.

### Operational Cost

- Easy to delete, archive, or permission per entity.
- Deep directory trees increase traversal and backup overhead.
- Entities with many attachments create heavy metadata workloads.
- Moving entities across shards/directories may require copy rather than rename depending on the filesystem.
- Cleanup must handle symlinks, open handles, and active readers.

### Best Fit When

- Entities comprise multiple related files sharing a lifecycle.
- Reads/writes usually stay scoped to one entity.
- Entity-level commit protocols are feasible.

## 7. Append-Only Log

Instead of mutating records in place, every change is appended to the end of a log:

~~~text
events.log
  record 1: CREATE customer-1
  record 2: UPDATE customer-1
  record 3: CREATE customer-2
  record 4: DELETE customer-1
~~~

Log records require clear framing:

~~~text
MAGIC | VERSION | LENGTH | SEQUENCE | PAYLOAD | CHECKSUM
~~~

Never use newlines as framing if payloads can contain newlines or arbitrary bytes.

### Correctness

Append-only avoids overwriting existing records and preserves change history. However, an append can be cut short if the process crashes mid-write. Recovery must scan records by length/checksum, identify incomplete tails, and truncate or quarantine uncommitted tails per protocol.

Multiple concurrent writers require serialization and explicit sequence allocation. `StandardOpenOption.APPEND` does not guarantee multi-byte records are written atomically on every provider. Use a single writer thread, verified locks, or partitioned log shards.

### Operational Cost

- Sequential writes suit update-heavy workloads.
- Reading current state may require replaying the entire log or maintaining an index.
- Logs grow unboundedly without compaction.
- Logical deletes require tombstones; old records cannot simply be omitted while keeping history coherent.
- Recovery duration scales with records needing scan/replay.

### Best Fit When

- Append-heavy workloads where history or auditing is critical.
- Indexing/replay and compaction costs are acceptable.
- Events must be retained to reconstruct state.

## 8. Segmented Log

Segmented logs split the log into files bounded by size or sequence ranges:

~~~text
log/
  segment-000001.log
  segment-000002.log
  segment-000003.log
  CURRENT
~~~

Once the active segment reaches its threshold, the writer closes and forces it, creates a new segment, and updates active metadata.

### Correctness

Each segment requires a header carrying version, ID, and sequence range. Manifests or metadata must identify committed vs. active segments. On crashes during rotation, recovery must distinguish fully closed segments from partially written ones.

Never delete old segments simply because a new segment opened. Indexes, snapshots, backups, or consumers may still depend on sequences inside older segments.

### Operational Cost

- Bounds individual file sizes and enables group archiving/deletion.
- Immutable segments can be uploaded/backed up in parallel.
- Requires managing rotation, manifests, sequence continuity, and retention.
- Indexes must map keys/sequences to segments and offsets.

### Best Fit When

- High-volume append workloads.
- Retention by time or sequence is needed.
- Bounding scan and backup scopes is important.

## 9. Snapshot Combined with Write-Ahead Log

Snapshots hold state at checkpoints. The WAL holds committed changes since the checkpoint:

~~~text
snapshot at sequence 500
       |
       v
WAL: 501, 502, 503, 504, ...
~~~

On startup, the application loads the snapshot and replays the WAL starting at the next sequence.

### Correctness

The WAL must be persisted durably before reporting transactions committed per durability contract. Records require sequence, length, checksum, and commit boundaries. Checkpoints must capture state matching a specific sequence, force and publish the snapshot, and only afterward permit retention to prune covered WAL segments.

Deleting the WAL too early renders snapshots unable to recover recent state. Replaying records already folded into the snapshot applies updates twice unless operations are idempotent or bounded strictly by sequence.

### Operational Cost

- Update writes are generally much smaller than rewriting full snapshots.
- Startup replays only the post-checkpoint WAL tail.
- Requires periodic checkpointing and monitoring WAL growth.
- Recovery must handle partial tails and duplicate sequences.
- Backups require both a snapshot and the WAL range needed to reconstruct a consistent state.

### Best Fit When

- Datasets are too large for full rewrites on every update.
- Recovery must be faster than replaying full history.
- The team can thoroughly test WAL, checkpoint, and recovery logic.

## 10. Immutable Generations

Every commit produces a new immutable generation. Writers place all required files in an isolated directory, verify them, and publish a small pointer:

~~~text
store/
  generations/
    gen-000041/
      data.bin
      index.bin
      manifest.json
    gen-000042/
      data.bin
      index.bin
      manifest.json
  CURRENT
~~~

### Correctness

Readers read `CURRENT` once and use that generation for the entire request. Writers never modify published generation files. Once a new generation is complete, the pointer updates using a tested atomic publication protocol.

This establishes crisp snapshot boundaries and prevents readers from mixing data and indexes across versions. Multiple writers still need locks or compare-and-swap so they do not publish concurrently from the same base generation.

Long-running readers must pin/lease their generation. Garbage collection may delete a generation only when it is no longer `CURRENT`, holds zero reader pins, and has no backup/replication dependencies.

### Operational Cost

- Higher disk consumption because multiple generations coexist.
- High write amplification if every generation copies all data.
- Costs can be mitigated via copy-on-write, hard links, or immutable blob references, provided semantics are verified.
- Garbage collection and retention are more complex.
- Restores are straightforward when generations are self-described by manifests.

### Best Fit When

- Reader snapshot consistency is paramount.
- Data, indexes, and manifests must publish together.
- Readers can hold generations for the duration of processing.
- Disk headroom exists for staging and retention.

## 11. Content-Addressed Blobs

Blobs are stored under the hash of their content rather than business names:

~~~text
blobs/
  4a/
    4a91...bin
  8f/
    8f20...bin
manifests/
  generation-42.json
CURRENT
~~~

Manifests map record IDs to blob hashes. Identical payloads can be referenced by multiple records or generations without duplication.

### Correctness

Blobs are immutable once created; hashes are verified on read and backup. Manifests serve as publication points for mappings. Updating manifests requires atomic/versioned publication. Never delete a blob merely because one record dropped its reference: older generations, backups, or readers may still reference it.

Garbage collection requires mark-and-sweep or reference tracking. Incomplete reference metadata can cause GC to delete live blobs. Retaining blobs while losing manifests renders data uninterpretable.

### Operational Cost

- Strong deduplication and integrity when payloads repeat.
- Immutable blobs are easy to cache and transfer.
- Higher manifest/reference management overhead.
- GC must scan all root references and respect grace periods.
- Hash algorithm versions and migrations must be managed.

### Best Fit When

- Multiple generations share immutable payloads.
- Significant payload duplication exists.
- Tested manifest and GC protocols are in place.

## 12. Deep Comparison on Correctness

| Model | Natural Atomicity | Multi-Record Transactions | Crash Recovery | Concurrency |
|---|---|---|---|---|
| Single snapshot file | Can publish whole snapshot via replace | Easy if entire state fits in snapshot | Read last snapshot; handle partial temp | Coarse-grained writer lock. |
| File-per-record | Atomic per individual file | Not built in | Validate each file; journal needed for multi-record | Independent records can write in parallel. |
| Directory-per-entity | Can publish entity directory per provider | Scoped to entity protocol only | Verify manifest/files inside entity | Lock per entity; multiple entities in parallel. |
| Append-only log | Record commits need framing/protocol | Can group records into one commit group | Scan tail and replay | Usually single writer or log coordinator. |
| Segmented log | Commits inside active segment | Possible via commit groups | Scan active segment and validate manifest | Writers generally serialize along the log. |
| Snapshot + WAL | WAL commit boundaries and checkpoints | Possible with clear WAL transaction groups | Load snapshot then replay WAL | Serialize sequences; group commit boosts throughput. |
| Immutable generations | Pointer publication can be atomic | Built in if generation holds whole transaction | Pick committed generation and verify | Writers must serialize or CAS base generation. |
| Content-addressed | Immutable blob creation; manifest commits | Manifest/root defines transactions | Verify hashes and rebuild references | Parallel blob writes; manifest updates coordinated. |

"Can be atomic" does not mean the API grants transactions automatically. Correctness depends on the filesystem, commit protocol, locks, durability, and implemented recovery.

## 13. Comparing Read, Write, and Metadata Costs

Assume N records averaging S bytes each, and an update modifying K records. This is a conceptual cost model; real costs depend on serialization, caches, filesystems, and hardware.

| Model | Typical Write Cost | Typical Read Cost | Metadata |
|---|---|---|---|
| Single snapshot file | O(N × S) for full rewrite | O(N × S) to load all; fast RAM lookups | Very few files. |
| File-per-record | O(K × S) payload | O(1) path lookup by ID plus open/read | O(N) files and directory entries. |
| Directory-per-entity | O(changed entity files) or entity generation | Good for per-entity reads | Many directories and files. |
| Append-only log | O(appended bytes) | Replay O(L), where L is total bytes/records scanned without index | Few files, yet log grows continuously. |
| Segmented log | O(appended bytes) plus rotation | Scan by segment/index | One file per segment. |
| Snapshot + WAL | O(WAL bytes) per update; checkpoint O(N × S) | Snapshot load + WAL tail replay | Snapshot, WAL, and checkpoint metadata. |
| Immutable generations | Up to O(N × S) on full copy; lower if sharing blobs | Reader opens chosen generation | Many files/generations and pointers. |
| Content-addressed | O(new blob bytes) + manifest | Manifest lookup then blob read | Many blobs; manifests/references need management. |

Big-O never substitutes for benchmarks. Opening one million tiny files can be far slower than writing one large file of equal byte volume. Conversely, sequentially rewriting a huge snapshot can outpace millions of metadata ops.

## 14. Lifecycle Operational Costs

Evaluate tasks required once the repository enters production:

| Task | Models Typically Carrying High Cost |
|---|---|
| Startup/recovery | Long append logs; snapshot+WAL with stale checkpoints. |
| Compaction | Append-only logs, segmented logs, and content-addressed GC. |
| Backups | File-per-record with tiny files; huge generations copying many bytes. |
| Restores | Long WAL chains or complex incremental dependencies. |
| Cleanup | Directory-per-entity and immutable generations with reader pins. |
| Index rebuilds | File-per-record and logs when indexes are not snapshotted. |
| Monitoring | WAL/segment lag, generation backlogs, orphan blobs, and temp files. |
| Migrations | Schema/version updates across many files or generations. |

A model cheap on writes can be expensive on restores. For example, fast log appends fail RTO if replay takes hours. High write amplification can remain practical if snapshots are small and restores are simple.

## 15. Space Overhead and Write Amplification

Write amplification is the ratio of bytes written by the storage system to logical business bytes changed.

For example, when a single 2 KB record changes:

- A 500 MB snapshot may re-serialize and rewrite nearly 500 MB.
- File-per-record may rewrite only a 2 KB file plus metadata.
- A WAL may append a few KB, checkpointing snapshots later.
- A full-copy immutable generation may write hundreds of MB; copy-on-write blobs write only new blobs and a manifest.

Write amplification goes beyond raw payload bytes:

- Temp files and directory metadata.
- Checksum/hash computation.
- Index updates/rebuilds.
- WAL forces or group commits.
- Replication and backup copies.

Measure bytes written, open/write/force/rename operation counts, and lock hold times.

## 16. Transaction Boundaries Dictate Complexity

Identify the atomic commit unit:

- A single record.
- An entity spanning multiple files.
- A batch of multiple records.
- The entire snapshot.
- An event group in a log.

If transactions modify only single records, file-per-record may suffice. If transactions modify multiple records, you may need:

- A write-ahead journal recording intent and commit markers.
- Immutable generations containing all changes published via one pointer.
- A manifest commit group mapping new file versions.
- A database transaction engine.

Never chain multiple `Files.move` calls and call the sequence a transaction. Processes can crash after any individual move. Recovery must determine which steps committed and which must finish or roll back.

## 17. Concurrency and Lock Scope

The data model dictates lock scope:

| Model | Typical Lock Scope |
|---|---|
| Single snapshot | Whole repository or whole snapshot. |
| File-per-record | Per record ID; multi-record transactions need global lock ordering. |
| Directory-per-entity | Per entity ID. |
| Append-only log | Single writer lock or single log coordinator. |
| Segmented log | Single writer for active segment; rotation lock. |
| Snapshot + WAL | WAL writer/sequence coordinator and checkpoint lock. |
| Immutable generations | Commit pointer/base generation; separate reader pins. |
| Content-addressed | Blob creation needs no overwrite; root manifest needs lock/CAS. |

Within one JVM, coordinate threads with `ReentrantLock` or equivalent before acquiring `FileLock`. Across processes, all writers must share the same lock file/path and protocol. On network filesystems, test locking from multiple hosts; never extrapolate from local disks.

When locks can expire during network partitions, stale writers can resume. Fencing tokens or dedicated single-writer services are required; simple lock files cannot eliminate split-brain.

## 18. Recovery: What Must Each Model Do?

| Model | Crash Recovery |
|---|---|
| Single snapshot file | Pick published snapshot; verify checksum; isolate partial temp files. |
| File-per-record | Validate records; handle temp files; rebuild indexes; replay journals for multi-record transactions. |
| Directory-per-entity | Verify entity manifests/generations; handle unpublished staging directories. |
| Append-only log | Scan framing/checksums; find complete tail; truncate/quarantine partial tails per policy. |
| Segmented log | Validate segment headers, sequence continuity, and manifests; handle unclosed final segment. |
| Snapshot + WAL | Load snapshot then replay WAL past checkpoint; discard uncommitted records. |
| Immutable generations | Pick generation with valid commit marker/manifest; ignore incomplete staging. |
| Content-addressed | Verify blob hashes; rebuild reference maps; GC only after verifying root references. |

Recovery must be idempotent. Rerunning recovery after a crash during recovery must never lose additional data or apply a transaction twice.

## 19. Backups and Restores by Model

- Single snapshot file: back up the committed file and accompanying manifest/checksum.
- File-per-record: requires a consistent snapshot of the directory tree or inventory/version boundary; copying files piecemeal while writers run mixes points in time.
- Directory-per-entity: pin entity generations or snapshot storage before copying.
- Append/segmented logs: capture checkpoint/base alongside contiguous log ranges and manifest sequences.
- Snapshot + WAL: back up snapshot plus all WAL segments required to replay to the target point.
- Immutable generations: pin the generation and copy exact files referenced by its manifest.
- Content-addressed: back up root manifests plus all reachable blobs; verify hashes before declaring backups valid.

Backups are more than copying files. You must know which exact files form a consistent restore point. Test restoring into a fresh directory, verifying checksums, schemas, indexes, and business invariants.

## 20. Indexes Are Part of the Model, Not Harmless Accessories

Indexes speed up queries yet introduce state requiring synchronization:

- Indexes may be rebuildable from data or act as separate authoritative data.
- If indexes and data publish independently, readers can observe mismatches.
- Index generations/versions must match data generations.
- Index rebuilds consume time, temp space, and writer coordination.
- Backups must include indexes or document rebuild procedures.

If an index is rebuildable, manifests should record its format/version and source generation. If rebuilding is impossible because original data is absent, treat the index as a mandatory part of transactions and backups.

## 21. Schema Versions and Migrations

Long-lived repositories evolve record formats:

- Adding fields.
- Changing data types.
- Changing encodings or checksums.
- Splitting a record into multiple files.
- Packing multiple files into segments.
- Changing index formats.

Every file/manifest needs a format version so parsers know how to read it. Migrations should write new candidates, verify, and publish generations; avoid mutating millions of files in place without checkpoints and resumable protocols.

Keep readers backward-compatible during migration windows when rolling deployments are needed. If two application versions run concurrently, define clearly which version may write the new format and how the older version behaves.

## 22. Evaluating Models Through Workload Examples

### Workload A: Small Application Configuration

- Hundreds of KB to a few MB.
- Rare updates, primarily loaded at startup.
- Single writer process.
- Needs simple backup and restore.

A single snapshot file is usually appropriate. Full rewrites are affordable, and schemas/checksums stay easy to control. Adding a WAL or compaction increases code and operational weight for negligible benefit.

### Workload B: Hundreds of Thousands of Independent Profiles

- Requests read or update one profile at a time.
- Rare multi-profile transactions.
- Requires archiving/deleting per profile.

File-per-record or directory-per-entity can fit. Benchmark metadata ops, per-directory file limits, path encoding, index rebuilds, and backup consistency.

### Workload C: Continuous Event Ingestion

- Append-heavy writes.
- Audit/history required.
- Current state queried via indexes.

Append-only or segmented logs fit well. Requires single-writer/lock protocols, framed records, checksums, sequences, tail recovery, checkpoints, and compaction.

### Workload D: Large Dataset, Read-Heavy Snapshots

- Readers need consistent views.
- Writers update in batches.
- Multiple generations can remain on disk while readers work.

Immutable generations paired with manifests and copy-on-write blobs can fit. Budget disk space for old generations, pins/leases, and garbage collection.

### Workload E: Multiple Hosts Updating Multiple Records Concurrently

- Multiple independent writers.
- Multi-record transactions.
- Requires strong isolation, conditional updates, and robust recovery.

This signals evaluating a database or a single-writer service. Use network filesystems only if every consistency, locking, fencing, and durability guarantee is proven; file shares do not magically become transaction engines.

## 23. Quick Selection Table by Primary Need

| Primary Need | Model to Evaluate First | What Must Be Proven |
|---|---|---|
| Small dataset, low writes, simple restores | Single snapshot file | Atomic replacement and writer serialization. |
| Independent updates by ID | File-per-record | Path safety, per-record atomicity, and index consistency. |
| Multiple files per entity | Directory-per-entity | Entity commit manifests and cleanup safety. |
| Heavy appends, history needed | Append-only / segmented log | Framing, sequences, tail recovery, and compaction. |
| Large dataset, fast recovery | Snapshot + WAL | WAL durability, checkpoint boundaries, and retention. |
| Readers need point-in-time views | Immutable generations | Pointer publication, pins, and GC. |
| High payload duplication | Content-addressed blobs | Hash verification, manifests, and reference GC. |
| Strong multi-host transactions | Database or single-writer service | Isolation, fencing, recovery, and availability. |

This table is a shortlist for benchmarking, not an automatic choice. Eliminate a model immediately if it cannot meet mandatory invariants.

## 24. When Does a File Repository Become Too Complex?

Count how many protocols the team must build itself:

- Multi-record transactions.
- Isolation and conflict detection.
- WAL/checkpointing.
- Secondary index consistency.
- Crash recovery and idempotency.
- Multi-process or multi-host coordination.
- Fencing and leader ownership.
- Backup dependencies / point-in-time restore.
- Schema migrations and rolling compatibility.
- Queries, range scans, and compaction.

If most of this list is needed, building a custom storage engine likely costs more than operating an appropriate database. Databases do not solve everything automatically, yet they deliver battle-tested transactions, recovery, and concurrency control.

Even file-backed databases are not automatically safe on network shares. Follow the database vendor's storage support matrix; many engines require strict locking and durability semantics.

## 25. Benchmarks Must Measure Correctness Alongside Performance

Structure benchmarks in phases:

1. Generate datasets matching production size distributions.
2. Run sequential read/write workloads.
3. Scale concurrency and measure lock waits.
4. Run mixed read/write workloads.
5. Restart and measure recovery times.
6. Execute backups and restores.
7. Run cleanup/compaction under load.
8. Verify invariants and checksums after every phase.

Metrics to capture:

- Throughput in records/s and bytes/s.
- P50/P95/P99 latencies for read, write, commit, and force.
- Bytes written per business byte modified.
- Open/stat/list/rename/delete counts.
- File and directory entry counts.
- Index sizes and rebuild durations.
- WAL/segment backlogs.
- Startup/recovery times.
- Backup/restore times and staging space usage.
- Lock contention, timeouts, and transaction retries.

Never select a model solely for high average throughput. If P99 violates SLOs or recovery exceeds RTO, the model fails requirements.

## 26. Java Example: Publishing a Snapshot via Temp File

This snippet illustrates writing a snapshot to a temp file, forcing contents, and requesting provider atomic move:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class SnapshotPublisher {
    void publishSnapshot(Path target, byte[] payload) throws IOException {
        Path absoluteTarget = target.toAbsolutePath();
        Path parent = absoluteTarget.getParent();
        Files.createDirectories(parent);

        Path temp = Files.createTempFile(
                parent, "tmp-" + absoluteTarget.getFileName().toString() + ".", ".tmp");
        boolean published = false;

        try {
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(payload);
                while (buffer.hasRemaining()) {
                    int written = channel.write(buffer);
                    if (written == 0) {
                        throw new IOException("Snapshot write made no progress");
                    }
                }
                channel.force(true);
            }

            try {
                Files.move(temp, absoluteTarget,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
                published = true;
            } catch (AtomicMoveNotSupportedException unsupported) {
                throw new IOException(
                        "Filesystem does not support required atomic publication",
                        unsupported);
            }
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

This example targets a single-file snapshot. **`ATOMIC_MOVE`** is provider-dependent. When requesting `ATOMIC_MOVE`, other options may be ignored and existing-target behavior depends on the implementation; test replacement on the real filesystem. Never fall back to copy/delete while still claiming atomicity.

**`force(true)`** requests forcing file content and metadata per provider semantics, yet Java NIO provides no portable mechanism to force directory entries across all filesystems. If power-loss durability is required, verify the specific OS/filesystem/storage stack and add native/platform-specific support where needed.

This example also lacks locking. With multiple writers, protect the entire read-modify-write-and-publish flow with a suitable coordinator. Do not lock only around **`Files.move`**.

## 27. Layout Example for Snapshot + WAL

A minimal layout:

~~~text
repository/
  snapshots/
    snapshot-000500.bin
    snapshot-000500.manifest
  wal/
    wal-000501.log
    wal-000502.log
  CURRENT
  LOCK
~~~

Snapshot manifests must record covered sequences. WAL records need sequences and checksums. On checkpoint:

1. Select a commit boundary.
2. Build the snapshot for that boundary.
3. Force and verify the snapshot.
4. Publish the manifest/current snapshot.
5. Prune WALs older than the boundary only after the snapshot commits and backup/retention policies permit.

Never treat filenames or modification times as proof of committed sequences. Sequences and commit markers must reside inside verified formats.

## 28. Layout Example for Immutable Generations

~~~text
repository/
  generations/
    gen-000120/
      records/
      index/
      manifest.json
      COMMITTED
    gen-000121/
      records/
      index/
      manifest.json
      COMMITTED
  CURRENT
  LOCK
  staging/
~~~

The writer builds a new generation in `staging`, verifies every file, writes the manifest and commit marker per protocol, and publishes under `generations`. Finally, it updates `CURRENT`. Readers read `CURRENT` once and pin the generation. Cleanup deletes generations only when no `CURRENT`, reader pin, backup, or dependency references them.

When generations contain multiple files, atomically moving a directory may be unsupported or behave differently than on local filesystems. You can publish by completing an immutable directory and atomically replacing a small pointer file; the pointer replacement must still be tested.

## 29. Common Pitfalls When Comparing Models

### Comparing Write Speed Alone

Ignoring startup, recovery, backup, restore, and compaction skews decisions. Measure the entire lifecycle.

### Counting Files Without Measuring Metadata

Two million small files can bottleneck listing/open/backups despite low total bytes. Benchmark metadata operations too.

### Assuming One File Per Record Creates Transactions

Per-file atomicity is not multi-file atomicity. Use a journal or commit generation.

### Assuming Appends Cannot Tear

Crashes can happen mid-record. Use framing, checksums, and tail recovery.

### Deleting the WAL Immediately When Checkpointing Starts

Unpublished checkpoints cannot guarantee recovery. Prune only along durable checkpoint boundaries.

### Garbage Collecting Generations Too Early

Readers or backups may still reference older generations. Use pins/leases and retention grace periods.

### Using Content-Addressed Blobs While Forgetting Manifests

Intact blobs cannot reconstruct records if mappings are lost. Back up root manifests along with all reachable blobs.

### Treating a Network Filesystem Like a Database

Mounts do not supply transactions, fencing, or consistency contracts automatically. Qualify every property on the target provider.

## 30. Model Selection Workflow

1. Gather workload parameters: N, record sizes, read/write ratios, concurrency, and growth.
2. Write down invariants and transaction boundaries.
3. Eliminate models unable to satisfy mandatory atomicity/durability.
4. Estimate byte rewrites, metadata operations, indexes, and storage amplification.
5. Estimate startup, recovery, backup, restore, and compaction costs.
6. Select two or three viable candidates to prototype.
7. Run correctness tests, fault injection, and benchmarks on the target storage.
8. Evaluate operational costs, monitoring, repair, and schema migrations.
9. Assess growth headroom and migration paths to alternative models.
10. Document decisions, assumptions, limitations, and triggers for re-evaluation.

## Hands-On Exercise

Design a repository storing 500,000 records averaging 4 KB each. The workload is 90% reads by ID, 9% single-record updates, and 1% transactions updating three records together. The system starts on a single JVM over local disk, with plans to run multiple processes over shared storage later. Requirements: once the API reports commit, records must survive process restarts; recovery must finish under 2 minutes; daily backups and point-in-generation restores are required.

Compare at least four models: single-file snapshot, file-per-record, append-only log, and snapshot+WAL or immutable generations. For each model, specify transaction boundaries, locking strategy, failure modes, recovery, indexing, backups, metadata overhead, and write amplification. Estimate file counts and required temporary space.

Pick the two strongest candidates, prototype them in Java 11, and run the same workload against both. Measure P50/P95/P99 read/write latencies, throughput, bytes written, metadata operation counts, startup/recovery times, and backup/restore times. Inject crashes before and after commit markers and verify three-record transaction invariants. Finally, write an architecture decision record detailing your selection, limitations, operational costs, and the thresholds that would prompt migrating to a database or single-writer service.
