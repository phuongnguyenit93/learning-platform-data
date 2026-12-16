# Building Key-Based Indexes and Updating In-Memory State

A file repository needs to quickly answer questions such as: where does the record with key K live, what version is it at, and what status does it have? Scanning the entire directory and decoding every file on each read scales linearly with record count. An in-memory index speeds up key lookups and supports status filtering without reading every record.

An in-memory index has an essential characteristic: **it can be lost when the process stops and must be rebuilt from committed data**. Data files remain the source of truth; the RAM index is an acceleration structure. When writing records, the repository must coordinate file publication with index updates so readers never observe a half-old, half-new state.

This lesson belongs to the **DATA_PERSISTENCE_FILE_PERSISTENCE** module: designing durable file-based data persistence in Java via `Path`, `Files`, record formats, and directory organization. Within the **File Repositories** chapter, this lesson focuses on building key-based indexes, maintaining indexes across inserts/updates/deletes, synchronizing in-memory state with committed files, and recovering indexes after restarts.

## 1. Why Is an In-Memory Index Needed?

Suppose each record is stored in its own file:

~~~text
data/
  records/
    YWNjLTEwMA.dat
    YWNjLTEwMQ.dat
    YWNjLTEwMg.dat
~~~

Filenames may be safely encoded IDs. If the application can derive the exact path directly from the ID, single-record lookups can open the file directly. However, many use cases require more:

- Checking whether an ID already exists before inserting.
- Finding records by status.
- Finding a record's current version.
- Listing records by update time.
- Avoiding scanning and decoding every file on each request.
- Detecting duplicate keys or files unreferenced by manifests.

An index can store mappings such as:

~~~text
Primary index:
  accountId -> fileName, version, status, updatedAt

Secondary index:
  status -> set of accountId

Sorted index:
  updatedAt -> accountId
~~~

When the repository starts up, it constructs these structures from committed files. At runtime, each valid change updates the index alongside persisting the data.

## 2. Files Are the Source of Truth; RAM Indexes Are Derived Data

Distinguish two categories of state:

| State | Where Stored | Role | After Process Restart |
|---|---|---|---|
| Committed records | File/segment/journal | Authoritative data source | Must persist |
| Manifest/generation metadata | Metadata files | Identifies which data is committed | Must persist |
| Primary index | RAM | Fast key lookups | Rebuilt |
| Secondary index | RAM | Filtering by attributes | Rebuilt |
| Query cache | RAM | Reduces repeated reads | Can be discarded |
| Uncommitted pending updates | RAM/staging | In-flight transactions | Handled by recovery |

Never treat the RAM index as the sole copy of a record. If a file is missing while an index entry remains, the repository must never return a stale cached object pretending the data still exists.

Depending on the workload, an index may store:
- Only metadata and file location.
- Record offset and length inside a segment.
- A small summary of the record.
- The entire object if memory budget and semantics permit.

If an index retains entire objects, establish invalidation rules and store immutable state so callers cannot mutate objects in RAM without writing to disk.

## 3. Choosing Stable Keys and Storage Keys

An index requires keys with stable `equals`/`hashCode` semantics. Never use mutable objects as `HashMap` keys. If a field participating in `hashCode` changes after insertion into a map, lookups may miss the entry even though it still sits in the old bucket.

Use immutable value objects:

~~~java
public record AccountId(String value) {
    public AccountId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid AccountId");
        }
    }
}
~~~

In this example, `AccountId` is the business key. An adapter translates it into a storage key or filename:

~~~java
static String fileNameFor(AccountId id) {
    byte[] bytes = id.value().getBytes(StandardCharsets.UTF_8);
    return Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(bytes) + ".dat";
}
~~~

Bound ID lengths so filenames stay within filesystem limits. If using digests for shorter names, records must still store the original ID and the adapter must handle collisions. Never concatenate raw IDs from requests directly into paths.

RAM indexes use normalized `AccountId` or `String` values per contract. Filenames are adapter details; never force application services to know filename encoding rules.

## 4. Primary Index and Secondary Indexes

The **primary index** maps a unique key to record metadata:

~~~text
accountId -> IndexEntry
~~~

An `IndexEntry` may include:
- Filename or segment ID.
- Record version.
- Status.
- Update timestamp.
- Byte offset and record length when storing multiple records in a segment.
- Generation containing the record.

A **secondary index** maps a queryable attribute to a set of keys:

~~~text
ACTIVE -> {acc-100, acc-104, acc-109}
FROZEN -> {acc-102}
CLOSED -> {acc-101, acc-103}
~~~

Secondary indexes are useful for queries like "find all `ACTIVE` accounts." They must also be updated whenever indexed fields change.

Do not create secondary indexes for every field. Each index consumes RAM, rebuild time, and update overhead. Create indexes only for query patterns with clear frequency or latency requirements.

## 5. Choosing Appropriate Data Structures

| Structure | When to Use | Cost / Limitations |
|---|---|---|
| `HashMap` | Exact lookup by key | Unordered |
| `HashSet` | Membership and ID sets | Unordered |
| `TreeMap` | Range queries or key ordering | O(log n) update/lookup |
| `ConcurrentHashMap` | Per-key concurrent access | Does not make multi-map updates atomic |
| `EnumMap` | Secondary index over a small fixed enum | Enum keys only |
| Immutable snapshot | Readers need a consistent state view | Copying on update can cost RAM/CPU |

Big-O complexity is only part of the decision. With millions of records, object sizes, `HashMap` table overhead, `Set` counts, and GC pauses can matter more than comparison counts.

## 6. Never Use Multiple `ConcurrentHashMap`s and Assume Updates Are Atomic

Suppose a repository holds:

~~~java
ConcurrentHashMap<AccountId, IndexEntry> byId;
ConcurrentHashMap<AccountStatus, Set<AccountId>> byStatus;
~~~

In this example, each bucket in `byStatus` must be a concurrent set, such as one created via `ConcurrentHashMap.newKeySet()`; a standard `HashSet` is unsafe under concurrent modification.

When status changes from `ACTIVE` to `FROZEN`, you must:
1. Remove the ID from the `ACTIVE` set.
2. Add the ID to the `FROZEN` set.
3. Replace the entry in `byId`.

Even when each map and set is thread-safe individually, the three operations do not form an atomic transition. Readers may observe the ID in both sets or in neither.

This can be solved using:
- A write lock wrapping the entire update with read locks for readers.
- An immutable `IndexState` published via a single reference swap.
- A dedicated transaction/state machine if the index is huge and requires high write concurrency.

Pick one explicit synchronization strategy. Never mix multiple lock types without defining lock acquisition order.

## 7. Immutable `IndexState` for Consistent State Publication

One design groups primary and secondary indexes inside a single immutable object. Writers construct a new state and swap the reference after the file commits. Readers grab one state snapshot and observe only that snapshot.

Condensed Java 17 example:

~~~java
import java.time.Instant;
import java.util.*;

enum AccountStatus {
    ACTIVE, FROZEN, CLOSED
}

record IndexEntry(
    String fileName,
    long version,
    AccountStatus status,
    Instant updatedAt,
    long sizeBytes
) {
    IndexEntry {
        Objects.requireNonNull(fileName);
        Objects.requireNonNull(status);
        Objects.requireNonNull(updatedAt);
        if (fileName.isBlank() || version < 0 || sizeBytes < 0) {
            throw new IllegalArgumentException("Invalid IndexEntry");
        }
    }
}

record IndexState(
    Map<String, IndexEntry> byId,
    Map<AccountStatus, Set<String>> idsByStatus
) {
    IndexState {
        byId = Map.copyOf(byId);

        Map<AccountStatus, Set<String>> frozen =
            new EnumMap<>(AccountStatus.class);
        for (AccountStatus status : AccountStatus.values()) {
            frozen.put(
                status,
                Set.copyOf(idsByStatus.getOrDefault(status, Set.of()))
            );
        }
        idsByStatus = Map.copyOf(frozen);
    }

    static IndexState empty() {
        Map<AccountStatus, Set<String>> statuses =
            new EnumMap<>(AccountStatus.class);

        for (AccountStatus status : AccountStatus.values()) {
            statuses.put(status, Set.of());
        }

        return new IndexState(Map.of(), Map.copyOf(statuses));
    }

    IndexState upsert(String id, IndexEntry next) {
        Map<String, IndexEntry> nextById = new HashMap<>(byId);
        IndexEntry previous = nextById.put(id, next);

        Map<AccountStatus, Set<String>> mutableStatuses =
            new EnumMap<>(AccountStatus.class);

        for (AccountStatus status : AccountStatus.values()) {
            mutableStatuses.put(
                status,
                new HashSet<>(idsByStatus.getOrDefault(status, Set.of()))
            );
        }

        if (previous != null) {
            mutableStatuses.get(previous.status()).remove(id);
        }
        mutableStatuses.get(next.status()).add(id);

        Map<AccountStatus, Set<String>> frozenStatuses =
            new EnumMap<>(AccountStatus.class);

        for (AccountStatus status : AccountStatus.values()) {
            frozenStatuses.put(
                status,
                Set.copyOf(mutableStatuses.get(status))
            );
        }

        return new IndexState(
            Map.copyOf(nextById),
            Map.copyOf(frozenStatuses)
        );
    }

    IndexState remove(String id) {
        IndexEntry previous = byId.get(id);
        if (previous == null) {
            return this;
        }

        Map<String, IndexEntry> nextById = new HashMap<>(byId);
        nextById.remove(id);

        Map<AccountStatus, Set<String>> nextStatuses =
            new EnumMap<>(AccountStatus.class);

        for (AccountStatus status : AccountStatus.values()) {
            Set<String> ids = new HashSet<>(
                idsByStatus.getOrDefault(status, Set.of())
            );
            ids.remove(id);
            nextStatuses.put(status, Set.copyOf(ids));
        }

        return new IndexState(
            Map.copyOf(nextById),
            Map.copyOf(nextStatuses)
        );
    }
}
~~~

`IndexState` contains only immutable maps and sets. Writers never mutate a state seen by readers; they build a new state and publish a new reference. Readers holding an old snapshot can continue reading it without seeing mid-update mutations.

Full-map copying illustrates correctness and fits moderate-sized stores. For millions of entries and high write rates, copying entire maps on every update can be too expensive. In those cases consider sharded indexes, persistent data structures, per-partition locks, or a dedicated index engine while preserving consistent semantics.

## 8. Publishing State with `AtomicReference`

When updates are serialized by a writer lock, an `AtomicReference` can publish the new snapshot:

~~~java
private final AtomicReference<IndexState> current =
    new AtomicReference<>(IndexState.empty());

IndexState snapshot = current.get();
IndexEntry entry = snapshot.byId().get(accountId);
~~~

After committing the new record:

~~~java
IndexState next = current.get().upsert(accountId, nextEntry);
current.set(next);
~~~

`AtomicReference` ensures readers see a complete state reference. It does not coordinate file writes with index updates, nor does it make multiple files transactional. Writers still need a protocol preventing two writers from computing new states from the same old snapshot and overwriting each other's updates.

If using a `compareAndSet` loop, the state computation must be pure and safely repeatable. Never place file writes or side effects inside the loop since CAS can fail and rerun the lambda multiple times.

## 9. Using a Read/Write Lock to Synchronize File and Index

Another issue arises when a reader looks up an index entry and then reads the file. A writer may publish a new file after the reader fetches the old entry but before the reader opens the file. The reader could pair old metadata versions with new file bytes.

A simple single-process solution holds a read lock across index lookup and file read; the writer holds the write lock from version validation through file publication and index update.

~~~java
private final ReentrantReadWriteLock gate =
    new ReentrantReadWriteLock();

private volatile IndexState index = IndexState.empty();

Optional<Account> find(String id) throws IOException {
    gate.readLock().lock();
    try {
        IndexEntry entry = index.byId().get(id);
        if (entry == null) {
            return Optional.empty();
        }

        Path file = recordsRoot.resolve(entry.fileName());
        AccountRecord record = codec.decode(Files.readAllBytes(file));

        if (record.version() != entry.version()) {
            throw new IOException("Index and file versions diverge");
        }
        return Optional.of(mapper.toDomain(record));
    } finally {
        gate.readLock().unlock();
    }
}
~~~

This illustrates synchronization within a single JVM. The writer must hold the write lock across both file publication and index replacement. While the write lock is held, readers cannot observe the gap between the two steps.

Never hold the read lock while the caller runs business logic after receiving the object. Finish decoding, return an independent object, and release the lock.

## 10. Proper Ordering When Updating a Record

For an independent record file, the general order is:

~~~text
Acquire writer coordination
          |
          v
Read current entry and version
          |
          v
Check expectedVersion and business rules
          |
          v
Encode next record
          |
          v
Write temp + force + atomic publish
          |
          v
Create next IndexState
          |
          v
Publish in-memory index
          |
          v
Release coordination
~~~

**Write the file first, publish the index second.** If the file commits and the process crashes before updating the index, the RAM index vanishes with the process. The next startup rebuilds it from the new file.

If the index updates first and the file write fails, readers observe an in-memory state lacking corresponding durable data. That breaks the file's role as the source of truth.

Within the same JVM, the write lock keeps readers from seeing the window between file publication and index publication. Only after replacing the index does the writer release the lock.

## 11. Inserts, Updates, and Deletes Must Update Both Primary and Secondary Indexes

Status transition example:

~~~text
Before:
  byId[acc-100] = {version=4, status=ACTIVE}
  idsByStatus[ACTIVE] contains acc-100

After:
  byId[acc-100] = {version=5, status=FROZEN}
  idsByStatus[ACTIVE] does not contain acc-100
  idsByStatus[FROZEN] contains acc-100
~~~

Rules:
- Insert: ID absent; add primary entry and all secondary entries.
- Update without changing indexed fields: update metadata/version as needed.
- Update changing indexed fields: remove from old bucket, add to new bucket, and replace primary entry.
- Delete: remove from active indexes only after tombstone/delete commits.
- Failed write: never publish a new index state.
- Duplicate key: return conflict; never accidentally overwrite an existing entry.

When an update modifies multiple indexed fields, compute all secondary index changes from the same new record. Never update individual indexes concurrently across separate threads without a shared transaction/lock.

## 12. Java: Update Flow with a Write Lock

The following skeleton shows operation order. `codec`, `mapper`, `writer`, and exceptions are repository components:

~~~java
Versioned<Account> replace(
        String id,
        Account account,
        long expectedVersion) throws IOException {

    gate.writeLock().lock();
    try {
        IndexState before = index;
        IndexEntry oldEntry = before.byId().get(id);

        if (oldEntry == null) {
            throw new NoSuchFileException(id);
        }
        if (oldEntry.version() != expectedVersion) {
            throw new ConcurrentModificationException(
                "Expected version mismatch"
            );
        }
        if (!id.equals(account.id())) {
            throw new IllegalArgumentException("Account ID does not match key");
        }

        AccountRecord nextRecord =
            mapper.toRecord(account, expectedVersion + 1);

        byte[] bytes = codec.encode(nextRecord);
        Path target = recordsRoot.resolve(oldEntry.fileName());

        atomicWriter.replace(target, bytes);

        IndexEntry nextEntry = new IndexEntry(
            oldEntry.fileName(),
            nextRecord.version(),
            nextRecord.status(),
            nextRecord.updatedAt(),
            bytes.length
        );

        index = before.upsert(id, nextEntry);

        return new Versioned<>(account, nextRecord.version());
    } finally {
        gate.writeLock().unlock();
    }
}
~~~

This is a skeleton, not a complete implementation. Add:
- Domain invariant checks.
- Mapping I/O errors to the repository error model.
- Handling `expectedVersion` overflow.
- Ensuring `atomicWriter` fulfills the durability contract.
- Inter-process locking when multiple processes are present.
- Handling uncertain commit outcomes when errors occur after atomic move.
- Returning the updated object with the new version if version is part of the domain model.

Never catch `ConcurrentModificationException` and retry blindly. Callers must re-read and resolve conflicts per business rules.

## 13. If Writing Fails Mid-Way, the Index Must Retain the Old State

An update can fail when:
- Temp file creation fails.
- Disk space runs out mid-write.
- File forcing fails.
- Atomic move is unsupported.
- Permissions changed.
- The process is killed.
- Directory metadata was not synced per durability policy.

Before publishing the index, the repository preserves the old state. If the atomic writer errors before publication, the index stays unchanged.

A harder case is an error after the move occurred but before the adapter confirms durability completed. The commit outcome may be uncertain. Do not simply keep the old index and keep accepting writes. Instead:
1. Mark the repository not ready or writes degraded.
2. Re-read the target and verify record/version/checksum.
3. Reconcile against commit markers/journals if provided by the protocol.
4. Rebuild the index or finish recovery.
5. Reopen writes only once state is determined.

Never turn ambiguous I/O errors into "the update definitely failed." Callers may retry and produce duplicate side effects if the first attempt actually committed.

## 14. Deletion: Physical Delete or Tombstone?

If deletion merely removes the file:
- The file disappears before the index drops it.
- Crashing between steps leaves the RAM index irrelevant, though restart rebuilds will notice the file is gone.
- Old backups might resurrect deleted records without a deletion ledger.
- Audit history of the deletion is lost.

When auditability or backup consistency matters, use tombstones:
- Write a record with `DELETED` status or a versioned tombstone.
- Commit the tombstone.
- Update the index to exclude the record from normal queries.
- Let compaction/retention perform physical deletion after the appropriate period and policy gates.

A tombstone is committed data, not a temporary file. Secondary indexes must exclude the ID from active statuses, though a separate deleted/audit index may retain it if queries need it.

## 15. Building the Index on Startup

The RAM index must be built from committed data before the instance serves requests.

Recommended startup sequence:

1. Verify storage root and store identity.
2. Acquire writer/store lock per deployment model.
3. Run crash recovery for journals and staging.
4. Identify the committed generation or manifest.
5. Walk record files/segments within that generation.
6. Decode and verify format/checksums.
7. Populate temporary primary and secondary indexes.
8. Verify duplicate keys, versions, references, and required invariants.
9. Reconcile index metadata against the manifest.
10. Publish one complete `IndexState`.
11. Transition the repository to `READY`.

Never expose a partially built index to traffic while scanning. If startup scanning fails mid-way, never publish a half-populated index.

You can use a mutable `IndexBuilder` during the scan and freeze it into an immutable `IndexState` afterward. When encountering a corrupted file, policy must decide whether to fail startup, quarantine and continue in degraded mode, or run controlled repair. Never silently ignore corruption if doing so drops business records.

## 16. Example: Building Primary and Secondary Indexes

The builder adds entries after decoding each valid record:

~~~java
final class IndexBuilder {
    private final Map<String, IndexEntry> byId = new HashMap<>();
    private final Map<AccountStatus, Set<String>> idsByStatus =
        new EnumMap<>(AccountStatus.class);

    IndexBuilder() {
        for (AccountStatus status : AccountStatus.values()) {
            idsByStatus.put(status, new HashSet<>());
        }
    }

    void add(String id, IndexEntry entry) {
        IndexEntry previous = byId.putIfAbsent(id, entry);
        if (previous != null) {
            throw new IllegalStateException("Duplicate key: " + id);
        }
        idsByStatus.get(entry.status()).add(id);
    }

    IndexState build() {
        Map<AccountStatus, Set<String>> frozen =
            new EnumMap<>(AccountStatus.class);

        for (AccountStatus status : AccountStatus.values()) {
            frozen.put(status, Set.copyOf(idsByStatus.get(status)));
        }

        return new IndexState(
            Map.copyOf(byId),
            Map.copyOf(frozen)
        );
    }
}
~~~

This builder assumes each file holds one already-verified record. With segments, the builder reads frames by offset and stores segment ID, offset, and length inside `IndexEntry`.

Never use the filename as the business ID if filenames can change after migration. Decode the record and verify the payload ID matches the storage key/manifest.

## 17. Reading Files via Index and Verifying Metadata

Indexes can drift due to:
- Bugs in update code.
- Files modified outside the repository.
- Restoring from a backup without rebuilding indexes.
- Another process writing files.
- Disk corruption.
- Migrations changing layouts without updating indexes.

Therefore, when reading files, verify metadata such as:
- Payload ID matches key.
- Version matches `IndexEntry`.
- Generation matches manifest.
- Checksum is valid.
- Record type and schema version are supported.

You need not recompute every checksum repeatedly if cost is prohibitive and storage is well protected, yet verify according to your threat model. On mismatches, flag corruption and transition the repository appropriately; never serve wrong data as valid.

## 18. Time-Based or Range Secondary Indexes

When queries filter by `updatedAt`, a `HashMap` is insufficient. Use a `NavigableMap`:

~~~java
NavigableMap<Instant, Set<String>> byUpdatedAt =
    new TreeMap<>();
~~~

Range query:

~~~java
NavigableMap<Instant, Set<String>> matches =
    byUpdatedAt.subMap(from, true, to, false);
~~~

When updating timestamps:
1. Remove ID from the old timestamp bucket.
2. Remove the bucket if empty.
3. Insert ID into the new timestamp bucket.
4. Publish the new state under the same lock/state transition.

If two records share a timestamp, buckets must hold sets of IDs or use a composite key `(timestamp, ID)` so entries are never lost. Define inclusive/exclusive range bounds in the repository contract.

## 19. Status Indexes Must Preserve Invariants

With a primary index and a status secondary index, the invariant is:

~~~text
For every (id, entry) in byId:
    id belongs to idsByStatus[entry.status]

For every status and id in idsByStatus[status]:
    byId contains id
    byId[id].status == status
~~~

The sum of IDs across all status buckets must equal the primary index entry count when every record has exactly one status.

A verification helper for tests or diagnostics:

~~~java
static void verifyStatusIndex(IndexState state) {
    int indexedIds = 0;

    for (AccountStatus status : AccountStatus.values()) {
        Set<String> ids = state.idsByStatus().get(status);
        indexedIds += ids.size();

        for (String id : ids) {
            IndexEntry entry = state.byId().get(id);
            if (entry == null || entry.status() != status) {
                throw new IllegalStateException(
                    "Secondary index diverges from primary index"
                );
            }
        }
    }

    if (indexedIds != state.byId().size()) {
        throw new IllegalStateException("Index has missing or duplicate IDs");
    }
}
~~~

This function assumes every record belongs to one enum status. If `UNKNOWN` exists or records can be quarantined, explicitly define which bucket holds them.

## 20. Updating Indexes on Insert

Inserts must handle race conditions:
- Check that the ID does not yet exist.
- Write the new file with create-new semantics.
- Commit the file.
- Add the primary entry.
- Add secondary entries.
- Return the initial version.

Avoid simple check-then-write because two writers can both observe the key missing and overwrite each other. Use `CREATE_NEW`, locks, or a suitable transaction protocol.

If `CREATE_NEW` succeeds and the process crashes before updating the index, startup rebuild discovers the committed file. If the file is incomplete, framing/checksums/commit markers must let recovery distinguish valid artifacts from staging files.

## 21. Updating Indexes on Delete

With tombstones:
1. Check `expectedVersion`.
2. Create a new tombstone version.
3. Write and commit the tombstone.
4. Create a new `IndexState` excluding the ID from normal queries.
5. Optionally add to a deleted or audit index.
6. Publish the state.

With physical deletes, define ordering and recovery clearly. If the file is deleted first and the process crashes, the RAM index vanishes with the process and startup scans notice the file is absent. If deletions must stay consistent with backups, maintain a deletion ledger so restoring old backups does not resurrect deleted records.

Never physically delete a file before confirming no snapshots, manifests, or segment references require it.

## 22. RAM Indexes and Multiple Processes

`ReentrantReadWriteLock` and `AtomicReference` coordinate threads only within one JVM. If two processes open the same data root:
- Process A holds index state version 10.
- Process B updates the file to version 11.
- Process A may still consult its stale index and return version 10 or detect a mismatch.
- One writer may overwrite the other's updates without an inter-process lock/version protocol.

Deployment models:

**Single writer process:** one process holds the exclusive store lock; other processes read via protocol or do not access directly. Easiest to control for simple file repositories.

**Shared multi-process writers:** all writers acquire `FileLock`/lock services, refresh metadata after acquiring locks, verify `expectedVersion` against the latest file, and publish local indexes. Filesystem semantics must be verified.

**Multi-node shared storage:** requires coordination/fencing and explicit cache invalidation. `FileLock` is not distributed consensus, and network filesystem semantics depend on provider/mount options.

If you cannot guarantee local indexes refresh properly when other processes modify files, never use local in-memory indexes as authoritative sources for cross-process queries.

## 23. Keeping Indexes Consistent Under External Modifications

An operator or external job may modify files outside the repository. This breaks the assumption that all updates pass through one gate.

Options:
- Forbid external writes via permissions/ACLs.
- Stop the service and run maintenance tools following the protocol.
- Write a new generation/manifest and instruct the repository to reload.
- Use file watchers only as invalidation hints, followed by verification from disk.
- Run periodic reconciliation scans.

File watchers can drop events, coalesce events, or behave differently per provider. Never treat a watcher as sole proof that the index is synchronized.

A safe reload builds the new index in a temporary variable, validates everything, and publishes atomically once. Never clear the live serving index before the rebuild succeeds.

## 24. Index Generations and Versions

Bind the index to the store generation:

~~~text
Store manifest:
  generation = 105

In-memory IndexState:
  generation = 105
  recordCount = 250000
  checksum = ...
~~~

When the generation changes, the repository knows whether its current index snapshot remains valid. If the store tracks transaction sequences, the index can record the highest applied sequence.

Never use a file's `lastModified` timestamp as a logical version. Filesystem timestamps vary in granularity and semantics and can change during copies/restores. Use application-managed versions or sequences.

If an index is serialized to disk to speed up startup, it remains a rebuildable cache. Store checksum, format version, and source generation. On mismatches, discard the cache and rebuild from authoritative sources.

## 25. Stable Pagination and Index Queries

Fetching all IDs from a secondary index bucket can exhaust memory if buckets are large. Support:
- Maximum page size limits.
- Stable cursors.
- Well-defined sort ordering.
- Snapshot generations or index versions across multi-page scans.
- Bounded snapshot retention if immutable states are held long.

`HashSet` has unstable iteration order. When APIs require stable pagination, sort IDs or use `TreeSet`/ordered indexes. Never let callers rely on unspecified iteration orders.

When the index changes between page requests, cursors must carry the generation/version or last key to avoid duplicates or skipped records. If long-lived snapshots are impractical, document eventual or best-effort semantics.

## 26. Memory Bounds and Scaling Strategies

Indexes can consume far more memory than expected due to object overhead. Estimate:
- Record count.
- Metadata bytes per entry.
- `HashMap` table overhead.
- String/key objects.
- Secondary index buckets and set nodes.
- JVM object headers and alignment.
- Temporary copies during rebuild/publication.
- GC headroom.

When copying the entire index immutably, peak memory can nearly double during updates or rebuilds. For millions of records, measure with profilers and load tests.

Scaling approaches:
- Shard indexes by hash prefix.
- Use primitive maps or packed keys where appropriate.
- Persist indexes by segment and load needed partitions.
- Use memory-mapped or custom-formatted index files.
- Keep only compact metadata in RAM.
- Use bounded caches instead of full in-memory indexes.
- Adopt a B-tree or embedded database when query needs exceed maps.

Do not optimize prematurely before profiling real workloads. Conversely, do not pick full-map copy-on-write for large stores without measuring the cost.

## 27. Crash Recovery

RAM indexes do not require independent replay if they can be rebuilt from authoritative data. Key sequence:
1. Open the store and acquire the writer lock.
2. Detect staging/temp files and incomplete transactions.
3. Replay journals or verify commit markers.
4. Exclude uncommitted artifacts from the active scope.
5. Identify the current generation.
6. Scan and validate committed records.
7. Build primary/secondary indexes in a temporary builder.
8. Verify index invariants.
9. Publish the complete state.
10. Transition the repository to `READY`.

If an on-disk index cache has a matching generation and valid checksum, it can be loaded to speed startup and verified per policy. If corrupted or mismatched, rebuild. Never skip recovery of authoritative files merely because an index cache appears readable.

## 28. Reconciling Indexes with the File Repository

A reconciliation job can verify:
- Every primary index entry points to an existing file/segment.
- Payload IDs match keys.
- File versions match `IndexEntry`.
- File statuses match secondary indexes.
- No committed file is missing from the primary index.
- No duplicate IDs exist.
- All references and generations are valid.

When mismatches appear:
- Halt writes or switch to degraded mode per policy.
- Emit structured diagnostics with store generation and appropriately masked/hashed keys.
- Rebuild the index into temporary state.
- Publish only if validation passes.
- If file corruption is the root cause, quarantine/repair per runbook.

Never alter business data files based on a wrong index. The index is derived data; fixing it is generally safer than touching authoritative records, and only after verifying the source.

## 29. Testing Indexes

Tests should verify both lookups and cross-index consistency:

- Insert adds exactly one primary entry.
- Duplicate inserts do not overwrite.
- Updates keeping status unchanged modify only version/metadata.
- Updates changing status move the ID between the exact two buckets.
- Deletes remove the ID from normal queries.
- File write failures leave the index unchanged.
- Crashes after file commit but before index publish rebuild accurately.
- Corrupted files are excluded from the index.
- Duplicate IDs during startup scans fail or quarantine per policy.
- Range queries handle inclusive/exclusive boundaries accurately.
- Concurrent readers never see half-updated state.
- Stale `expectedVersion` triggers conflict.
- External modifications are detected/reconciled.
- Index cache generation mismatches trigger rebuilds.
- Multi-process writers obey the lock protocol.

Property-based tests can generate sequences of inserts/updates/deletes, maintain a simple reference model in the test, and compare after every step:
- Repository query results.
- Primary index.
- Secondary indexes.
- Rescans of authoritative files.

## 30. Testing Crashes Between File Commit and Index Publication

A critical test injects a fault right after the atomic writer commits the file but before publishing `IndexState`.

Scenario:
1. Initialize store with record version 4.
2. Open repository and build index.
3. Begin updating to version 5.
4. Let the atomic writer publish the new file.
5. Inject a crash before the index publish statement.
6. Create a new repository/process instance.
7. Run recovery and rebuild the index.
8. Verify both file and index reflect version 5.

This test proves the RAM index can be reconstructed from files. The inverse test is equally vital: errors prior to file commit must preserve record version 4 and index version 4.

Do not merely throw a `RuntimeException` and keep using the same repository instance when simulating a process crash. Instantiate a fresh object or fork a subprocess to eliminate stale RAM state.

## 31. Index Observability

Monitor:
- `index_entries`.
- `index_secondary_memberships`.
- `index_build_duration_seconds`.
- `index_build_errors_total`.
- `index_generation`.
- `index_last_success_timestamp`.
- `index_reconciliation_mismatches_total`.
- `index_lookup_duration_seconds`.
- `index_update_duration_seconds`.
- `index_memory_estimated_bytes`.
- `index_stale_reads_detected_total`.
- `index_rebuild_total`.

Never add metric labels per record ID or filename. When tracing a specific record is needed, write sampled structured logs or correlation IDs subject to data protection policies.

Readiness must fail if the index has not been built or mismatches the required generation. Never report `READY` merely because the process is running.

## 32. Common Mistakes

- Treating the in-memory index as authoritative data.
- Updating the index before the file commits.
- Writing the file without updating secondary indexes.
- Using multiple `ConcurrentHashMap`s and assuming compound updates are atomic.
- Readers looking up the index and reading files without a consistency protocol.
- Serving traffic on a partially built index.
- Silently skipping corrupted files on startup.
- Using mutable keys in `HashMap`.
- Using `mtime` as the record version.
- Allowing multiple processes to write to a shared store with only JVM locks.
- Relying on `FileWatcher` as the sole invalidation mechanism.
- Copying the entire index on every update for huge stores.
- Failing to check for duplicate keys during rebuilds.
- Physically deleting files before updating tombstones/backup ledgers.
- Skipping crash tests between file publication and index publication.
- Relying on unspecified `HashSet` iteration order for pagination.

## 33. Index Design Checklist

**Data and Keys**
- Committed files/segments are the source of truth.
- Keys are immutable with stable `equals`/`hashCode`.
- Storage keys forbid path traversal.
- `IndexEntry` tracks appropriate version/generation.
- Primary index maps unique keys.
- Secondary indexes serve only necessary query patterns.

**Synchronization**
- Atomic state publication mechanism exists.
- Writers commit files first, then publish indexes.
- Readers and writers share an in-JVM consistency protocol.
- Inserts/updates/deletes update all relevant indexes.
- Failed writes never publish new state.
- Multi-process setups have explicit lock/version/refresh protocols.

**Startup and Recovery**
- Recovery runs before index building.
- Indexes are built in temporary state.
- Duplicate keys, checksums, versions, and references are validated.
- Index is published once after building completes.
- Index caches carry generation/checksums and can be rebuilt.
- Readiness passes only when the index is ready.

**Operations and Testing**
- Reconciliation exists between indexes and files.
- Crash tests cover before/after file commit.
- Concurrent reader/writer tests exist.
- Multi-process tests exist if supported by deployment.
- Build duration, mismatches, memory, and generation are monitored.
- Explicit policies exist for corruption and quarantine.

## 34. Principles to Keep in Source Code

- Treat RAM indexes as rebuildable derived data.
- Use immutable keys and safe storage keys.
- Separate primary indexes from secondary indexes.
- Add secondary indexes only for concrete query requirements.
- Bundle related structures into one consistent `IndexState`.
- Never treat `ConcurrentHashMap` as a transaction across multiple maps.
- Commit files before publishing new index states.
- Maintain read/write coordination strong enough that readers never mix file bytes and metadata across versions.
- Rebuild indexes after recovery, before serving traffic.
- Never publish partial indexes or silently skip corruption.
- Use application-managed versions/generations rather than `mtime`.
- Handle external writers and multi-process access via explicit protocols.
- Define ordering/cursors for query pagination.
- Measure memory and startup costs before selecting scaling structures.
- Test crashes between file commit and index publication.
- Reconcile indexes against files periodically or per policy.

A key-based index gives a file repository fast lookups and status queries, yet an index is trustworthy only when maintained as a consistent projection of committed data. Writers must publish files first and only then swap `IndexState`; readers must coordinate so they never pair metadata and bytes from different versions. After crashes or restarts, the repository recovers authoritative files and rebuilds a complete index before transitioning to `READY`.
