# Building In-Memory Indexes on Startup

When data is stored across multiple files, each lookup should not have to traverse the entire directory and open every file to locate the needed record. An application can build an **in-memory index** on startup: read durable data, validate records, create lookup structures such as an ID map or lists by type, and then publish an index snapshot for incoming requests.

Indexes speed up lookups while the application is running. The original data on disk remains the recoverable source; the index on the heap is a derived structure that can be rebuilt after a restart. Therefore, the application must control startup ordering, scan consistency, snapshot publication, data errors, and updates arriving after the index has been built.

This lesson focuses on the Java file-based durable storage module. It covers scanning and parsing data at startup, designing keys and secondary indexes, building immutable snapshots, publishing safely to readers, handling data changes during scans, and testing to avoid publishing an incomplete or stale index.

## 1. What Problem Do In-Memory Indexes Solve?

Suppose an application stores each customer in its own file:

~~~text
data/
├── customer-001.json
├── customer-002.json
├── customer-003.json
└── ...
~~~

If every request must find a customer by ID by traversing the directory, the cost scales with file count. If lookups by email or customer type are needed, the application may have to open and parse even more files.

On startup, the application can read records once and build:

- A map from ID to the record or record metadata.
- A map from normalized email to ID.
- A map from data type to a set of IDs.
- A map from status to counts or ID lists.
- A structure sorted by creation time or update time.

Once the index is ready, key lookups are typically near O(1) with `HashMap`; ordered lookups can use `TreeMap` or another suitable structure. Startup time and memory overhead increase, in exchange for avoiding full-store scans on every request.

An index is not an arbitrary copy of every byte. Include only the fields needed for queries. Storing entire payloads of millions of files in heap can consume excessive memory and GC time.

## 2. Source Data and Indexes Have Different Roles

The design must distinguish:

| Component | Role | Lifecycle |
|---|---|---|
| Data files | Durable business data | Persists across restarts |
| Manifest/catalog | Describes generation, schema, or file set | Updated according to the storage protocol |
| In-memory index | Derived lookup structure | Built at startup and updated at runtime |
| Optional index snapshot | On-disk index cache to speed up startup | Discardable and rebuildable if invalid |

If the in-memory index is lost when the process stops, the application must still be able to reconstruct it from source data or a verifiable index snapshot. Never treat a heap `HashMap` as the sole source of truth.

An on-disk index cache file can shorten startup, but it must include version, checksum, source data generation, and schema. If any check mismatches, discard the cache and rebuild from the authoritative source.

## 3. Define Queries Before Choosing Index Structures

Do not index every field out of habit. List the actual queries first:

| Query | Suitable Structure |
|---|---|
| Find by unique ID | Map<ID, Entry> |
| Find by unique email | Map<NormalizedEmail, ID> |
| Find all records by type | Map<Type, Set<ID>> |
| Find by status | Map<Status, Set<ID>> |
| Traverse by time | NavigableMap<Instant, Set<ID>> |
| Prefix search | Trie, sorted map, or specialized structure |

Each secondary index increases memory usage and update cost. If a field is rarely queried or has very high cardinality, slower queries from the primary index or a paginated catalog may suffice.

Name primary keys and secondary keys clearly. Normalize emails, region codes, or search strings with one consistent rule on both write and lookup. Never arbitrarily lowercase file paths because filesystems may be case-sensitive.

## 4. Designing an Index Entry

An entry should contain the minimum data needed to look up or open the record:

~~~java
import java.nio.file.Path;
import java.time.Instant;

record IndexEntry(
        String id,
        String type,
        String normalizedEmail,
        Path relativePath,
        long generation,
        Instant updatedAt) {
}
~~~

This example uses a Java `record`, requiring Java 16 or later. For Java 8 or Java 11, an immutable class with a constructor and getters can be used. Fields like `String`, `Path`, and `Instant` are immutable; if an entry contains byte arrays or collections, perform defensive copies on input and output.

Store relative paths from the configured root rather than absolute paths from the current machine. When reopening data, the application resolves the relative path against root and verifies the path stays within permitted bounds.

The generation indicates which data version an entry belongs to. If a file is replaced, an old entry may point to outdated content; generation helps detect stale indexes.

## 5. Scanning Directories and Building the Primary Index

When data is organized into files, `Files.walkFileTree` can traverse the directory tree. During traversal, the application parses each file and inserts entries into a local map:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.HashMap;
import java.util.Map;

static Map<String, IndexEntry> scanPrimaryIndex(
        Path root, long generation) throws IOException {
    Path absoluteRoot = root.toAbsolutePath().normalize();
    Map<String, IndexEntry> candidate = new HashMap<>();

    Files.walkFileTree(
            absoluteRoot,
            new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs)
                        throws IOException {
                    if (!attrs.isRegularFile()) {
                        return FileVisitResult.CONTINUE;
                    }

                    Path relative = absoluteRoot.relativize(file);
                    IndexEntry entry = readIndexEntry(
                            file, relative, generation);

                    IndexEntry previous =
                            candidate.putIfAbsent(entry.id(), entry);
                    if (previous != null) {
                        throw new IOException(
                                "Duplicate ID " + entry.id()
                                + " at " + previous.relativePath()
                                + " and " + relative);
                    }
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFileFailed(
                        Path file, IOException error) throws IOException {
                    throw new IOException(
                            "Cannot inventory " + file, error);
                }
            });

    return candidate;
}
~~~

`readIndexEntry` is the application's parser: it reads the file, verifies schema, checksum, or header, and returns a valid entry. The example above uses a strict policy: if a file cannot be read or has a duplicate ID, the entire build fails. An alternative policy can record errors and start in a restricted mode, but must never silently ignore errors and declare the index complete.

`Files.walkFileTree` does not follow symbolic links by default. This is usually appropriate for a data store with a controlled root. If the application permits links, separate containment and cycle-detection rules are required.

## 6. Detecting Duplicate Keys

A primary index normally assumes unique IDs. If two files declare the same ID, do not let `HashMap` silently overwrite the previous entry without reporting an error:

~~~java
IndexEntry previous = byId.putIfAbsent(entry.id(), entry);
if (previous != null) {
    throw new DuplicateRecordIdException(
            entry.id(),
            previous.relativePath(),
            entry.relativePath());
}
~~~

Duplicate keys can occur due to:

- A retried write creating a new file without cleaning up the old file.
- Manual file copying.
- Two writers creating the same ID due to missing locks or missing uniqueness checks.
- A restore accidentally mixing two generations.
- A parser misreading IDs due to inconsistent schemas or encodings.

If an ID is allowed to appear multiple times, the structure must reflect that, such as `Map<Key, List<Entry>>`. Never use `Map<Key, Entry>` and silently pick the last file by traversal order because filesystem order is not a stable business rule.

## 7. Building Secondary Indexes

Once the primary map exists, secondary indexes can be built in a single pass:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

static Map<String, List<String>> buildTypeIndex(
        Map<String, IndexEntry> byId) {
    Map<String, List<String>> mutable = new HashMap<>();

    for (IndexEntry entry : byId.values()) {
        mutable.computeIfAbsent(
                entry.type(), ignored -> new ArrayList<>())
                .add(entry.id());
    }

    Map<String, List<String>> result = new HashMap<>();
    mutable.forEach((type, ids) -> {
        ids.sort(String::compareTo);
        result.put(type, List.copyOf(ids));
    });
    return Map.copyOf(result);
}
~~~

The example creates a `Map` from type to a sorted list of IDs. Sorting ensures lookup results remain deterministic across startups rather than depending on directory traversal order or `HashMap` iteration order.

For unique secondary indexes such as email, use `putIfAbsent` and report an error if two IDs share the same normalized email. For multi-value indexes, use `Set` or `List` depending on ordering and duplicate requirements.

Example uniqueness check when building an email index:

~~~java
Map<String, String> idByEmail = new HashMap<>();
for (IndexEntry entry : byId.values()) {
    String email = entry.normalizedEmail();
    if (email == null || email.isBlank()) {
        continue;
    }

    String previousId = idByEmail.putIfAbsent(email, entry.id());
    if (previousId != null) {
        throw new IOException(
                "Duplicate email between ID "
                + previousId + " and " + entry.id());
    }
}
~~~

This snippet assumes empty emails are omitted from the index. If business rules require an email, reject entries missing an email instead of `continue`.

## 8. Normalizing Lookup Keys

Keys normalized at build time must match the exact normalization applied on lookup requests:

~~~java
import java.text.Normalizer;
import java.util.Locale;

static String normalizeEmail(String email) {
    String trimmed = email.trim();
    String normalized = Normalizer.normalize(
            trimmed, Normalizer.Form.NFKC);
    return normalized.toLowerCase(Locale.ROOT);
}
~~~

This is only a technical normalization example; actual email rules must align with business policy, as not all systems may treat the local-part as case-insensitive. What matters is that rules are consistent, versioned, and applied identically on both write and lookup.

When changing normalization rules, older indexes may become invalid. Record an `indexSchemaVersion` or `normalizationVersion` to force a rebuild after upgrades.

## 9. Creating a Complete Immutable Snapshot

Readers must never see a map that is still being built or partially updated. Construct all structures in local variables, then package them into a snapshot:

~~~java
import java.util.List;
import java.util.Map;

record IndexSnapshot(
        long generation,
        Map<String, IndexEntry> byId,
        Map<String, List<String>> idsByType,
        Map<String, String> idByEmail) {
}
~~~

When creating the snapshot, copy all nested maps and collections:

~~~java
static IndexSnapshot freeze(
        long generation,
        Map<String, IndexEntry> byId,
        Map<String, List<String>> idsByType,
        Map<String, String> idByEmail) {

    Map<String, List<String>> frozenTypes = new HashMap<>();
    idsByType.forEach((type, ids) ->
            frozenTypes.put(type, List.copyOf(ids)));

    return new IndexSnapshot(
            generation,
            Map.copyOf(byId),
            Map.copyOf(frozenTypes),
            Map.copyOf(idByEmail));
}
~~~

`Map.copyOf` and `List.copyOf` have existed since Java 10. They create collections unmodifiable through returned references; entries inside must also be immutable. For Java 8, copy maps and wrap them with `Collections.unmodifiableMap`, while likewise copying and wrapping nested lists.

Immutable snapshots allow multiple readers to query concurrently without read locks on each map. Writers build a new snapshot and publish a new reference.

## 10. Publishing Indexes Safely to Readers

Use `AtomicReference` to swap the active snapshot:

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class IndexRegistry {
    private final AtomicReference<IndexSnapshot> current =
            new AtomicReference<>();

    void publish(IndexSnapshot completeSnapshot) {
        current.set(completeSnapshot);
    }

    IndexSnapshot snapshot() {
        IndexSnapshot snapshot = current.get();
        if (snapshot == null) {
            throw new IllegalStateException(
                    "Index is not ready");
        }
        return snapshot;
    }

    boolean compareAndSet(
            IndexSnapshot expected, IndexSnapshot update) {
        return current.compareAndSet(expected, update);
    }
}
~~~

Readers call `snapshot()` once per logical operation and use that same reference throughout the query:

~~~java
IndexSnapshot snapshot = registry.snapshot();
IndexEntry entry = snapshot.byId().get(requestedId);
~~~

Never call `registry.snapshot()` multiple times within a single query that requires consistency, because a rebuild may publish a new snapshot in the middle. Holding the old reference until the operation finishes keeps the entire query on the same generation.

`AtomicReference.set` publishes the new reference with Java Memory Model visibility guarantees. Readers observe the completely constructed snapshot before `set`, never a partially populated map.

A `volatile IndexSnapshot` can replace `AtomicReference` if only reference replacement is needed without compare-and-set. Never share a mutable `HashMap` across threads hoping `volatile` on another field will protect updates.

## 11. Controlled Startup Sequence

A startup sequence can be split into stages:

~~~text
Process starts
     |
     v
Load configuration and storage root
     |
     v
Run storage recovery / validate manifest
     |
     v
Select a consistent data generation
     |
     v
Scan and parse source records
     |
     v
Build primary and secondary indexes
     |
     v
Validate counts, uniqueness and references
     |
     v
Freeze immutable IndexSnapshot
     |
     v
Publish snapshot
     |
     v
Mark service READY
~~~

Do not mark the service READY before required indexes are published. If requests arrive too early, return a not-ready status or let readiness probes withhold traffic from the service.

Recovery must run before index building. If the journal shows an uncertain replace state, the application must complete reconciliation or mark the conflict before the index scans the data. Otherwise, the index may read an incompletely recovered set of files.

## 12. Ensuring Data Does Not Change Mid-Scan

A directory walk does not automatically create a transactional snapshot. Another writer could create, delete, or replace files while startup is scanning. The index would then contain entries from different points in time.

Three common strategies apply:

### Strategy A: Lock During Build

The application acquires a shared lock on a stable lock file throughout the scan. All writers must acquire an exclusive lock on the same lock file. This provides a stable data window under cooperative locking.

The drawback is that startup may hold the lock for a long time, blocking writers. For large data stores, this delay can be significant.

### Strategy B: Immutable Generation Data

Writers write a new generation into a separate directory, verify completion, and publish a manifest pointing to that generation. Startup reads the manifest once and builds the index from the selected immutable generation.

Readers avoid mixing files from old and new generations. This is typically the preferred option when data can be organized as snapshots.

### Strategy C: Check Generation Before and After Scan

Startup reads the current generation before scanning, builds the index, and reads the generation again. If the two values differ, it discards the candidate and retries per policy.

This strategy works only if all writers update the generation atomically alongside data publication. If a writer replaces files without incrementing the generation, the check fails to detect the change.

## 13. Building from Manifest or Immutable Generation

A manifest can describe the current generation:

~~~json
{
  "schemaVersion": 1,
  "activeGeneration": 42,
  "directory": "generations/g-000042",
  "recordCount": 125000
}
~~~

On startup:

1. Read and verify the manifest.
2. Record generation 42.
3. Scan only the `generations/g-000042` directory.
4. Verify actual record count matches `recordCount`.
5. Verify checksums or sub-manifests if present.
6. Build and publish the heap snapshot for generation 42.

Writers can prepare generation 43 separately while startup is still reading generation 42. Once generation 43 completes, writers publish a new manifest. The generation 42 index remains consistent though older; the application can rebuild or apply incremental changes to catch up.

Do not delete old generations while startup or readers might still be using them. Retention or reference tracking is needed to reclaim unreferenced generations.

## 14. Checking Generation After Building

If source data can change during a build, use a validation loop:

~~~java
static IndexSnapshot buildStableSnapshot(
        Path root, int maxAttempts) throws IOException {
    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        long before = readActiveGeneration(root);
        IndexSnapshot candidate = buildSnapshot(root, before);
        long after = readActiveGeneration(root);

        if (before == after
                && candidate.generation() == after) {
            return candidate;
        }
    }
    throw new IOException(
            "Data changed continuously while building the index");
}
~~~

`readActiveGeneration` and `buildSnapshot` are application methods. If every attempt sees a generation change, do not loop indefinitely and hang startup. Cap retries, record metrics, and transition to a not-ready state or background retry per policy.

If the manifest can change while being read, read it under a safe protocol, such as versioned immutable manifests or atomic replace. Never read fields across multiple opens that might pull values from two different manifests.

## 15. Handling Invalid Records

A malformed file can prevent the entire index from building. Policy depends on data criticality:

| Policy | Behavior | When Suitable |
|---|---|---|
| Strict startup | Halt startup on any invalid record | Data must be complete and consistent |
| Degraded read-only | Skip or isolate bad entries, disallow writes | Partial data can be served while awaiting repair |
| Quarantine | Move/isolate bad files via dedicated procedure then rebuild | Clear audit and recovery mechanisms exist |
| Repair from backup | Restore valid records or generation | Verified backups exist |

Never automatically delete bad files during index building. Quarantine or repair modifies data and requires locks, journals, auditing, and backup policies.

If choosing degraded mode, the index must track the count of faulty entries, affected paths or IDs, and restrict queries. Never report READY as if the index were complete.

## 16. Unique Indexes and Multi-Value Indexes

Secondary indexes must define cardinality:

~~~java
Map<String, String> idByEmail;
Map<String, List<String>> idsByType;
~~~

`idByEmail` assumes normalized emails are unique. When building, if two IDs share an email, report a conflict rather than picking one record. `idsByType` allows multiple records of the same type.

If result order matters, store a sorted `List` or use an ordered structure. If order does not matter and fast membership checks are needed, `Set` may fit better. When freezing, copy nested collections too so readers cannot mutate the snapshot.

For time-based indexes, `NavigableMap<Instant, Set<String>>` can be used. Specify how two records with identical timestamps and the data source's timestamp resolution are handled.

## 17. Calculating Memory Requirements

Indexes increase heap usage. The cost is not just the byte length of IDs and values; `HashMap`, nodes, object headers, references, `String`, and nested collections also consume memory.

Initial estimation:

1. Measure heap delta when building a dataset of known size.
2. Compute average overhead per entry.
3. Multiply by expected production entry count.
4. Add costs for secondary indexes and old snapshots still held by readers.
5. Reserve headroom for GC, in-flight requests, and concurrent rebuilds.

Do not build a new snapshot while many requests still hold an old snapshot if heap cannot fit two copies. Limit query durations, avoid holding references long, and measure peak heap during rebuilds.

If the index grows too large:

- Store only queried fields.
- Use primitive collections or compact structures if libraries and project policy permit.
- Partition and load on demand.
- Keep secondary indexes persistent or serve paginated queries.
- Consider a database or search engine rather than forcing everything into heap.

## 18. Reducing Startup Time

With large stores, building indexes can increase time-to-readiness. Measures:

- Use a manifest to avoid scanning directories outside the current generation.
- Read metadata first and parse only fields needed for indexing.
- Write a compact catalog containing required index fields.
- Parse in batches to bound temporary memory.
- Cap I/O and CPU thread counts according to filesystem characteristics.
- Use a versioned, checksummed index cache as a rebuildable accelerator.
- Measure each phase: scan, parse, validate, secondary indexing, and publish.

Do not increase thread counts indefinitely. Too many concurrent metadata operations can overload the filesystem or network storage, slowing startup further. Measure on the target volume type and expected data size.

## 19. Using a Persisted Index Cache Safely

If startup rebuild takes too long, an index snapshot can be persisted to disk. The cache must contain:

- Index schema version.
- Normalization version.
- Data generation the cache was built from.
- Entry count and checksum.
- Index type or partition information.

On startup:

1. Read the cache manifest.
2. Verify schema and normalization versions.
3. Compare the cache's data generation against the current generation.
4. Verify checksum and size.
5. Load the cache only if all checks pass.
6. If the cache is missing or invalid, rebuild from source data.

The cache must never overwrite source data or become the sole source of truth. Whenever the cache cannot be verified, treat it as invalid.

## 20. Updating the Index After Startup

Once the snapshot is published, every data change must update the index under the same protocol. One approach is building a new snapshot from the current one:

~~~java
IndexSnapshot old = registry.snapshot();
Map<String, IndexEntry> nextById =
        new HashMap<>(old.byId());

nextById.put(updated.id(), updated);
IndexSnapshot next = rebuildSecondaryIndexes(
        old.generation() + 1, nextById);

registry.publish(next);
~~~

This illustrates copy-on-write. For large indexes, copying the entire map on every update can be expensive in memory and CPU. Partitioning, persistent data structures, or a single writer thread batching multiple changes can be used instead.

What matters is the order of data commit and index publication. If data is durably written while the index is not yet updated, requests may fail to find the new record. If the index is published before data commits, readers may find an entry that does not yet exist on disk.

A safe sequence typically is:

1. Acquire resource lock.
2. Write and commit the data file per protocol.
3. Verify the commit.
4. Build a new index snapshot with the corresponding generation.
5. Publish the new snapshot.
6. Release the lock.

If the process crashes after step 3 but before step 5, the next startup rebuilds the index from committed data. This is why indexes must be rebuildable.

## 21. Avoiding Partial Index Publication

Do not mutate multiple maps directly while readers are using them:

~~~java
byId.put(id, entry);
idsByType.computeIfAbsent(type, key -> new ArrayList<>()).add(id);
idByEmail.put(email, id);
~~~

If a reader runs between these three operations, it may see the entry in the primary index while the secondary index lacks it, or vice versa. Use a separate candidate snapshot, update all structures completely, and publish a single reference.

With multiple writers, serialize snapshot creation or use `compareAndSet` so one writer does not overwrite a newer snapshot with a candidate built from an older one. Example:

~~~java
IndexSnapshot base = registry.snapshot();
IndexSnapshot candidate = applyChange(base, change);
if (!registry.compareAndSet(base, candidate)) {
    // Read the new snapshot and recompute the change.
}
~~~

`compareAndSet` resolves contention only on references inside the JVM. Persisting data and coordinating across multiple processes still requires file locks or an inter-process protocol.

## 22. Readiness, Liveness, and Recovery When Index Build Fails

Do not overload a single READY state with every meaning:

- **Liveness:** the process is alive and can continue running.
- **Readiness:** required indexes are built and requests can be served.
- **Degraded readiness:** the service serves only a restricted set of queries or known data.

If index building fails because the filesystem is temporarily unreachable, the process may still be alive though not ready. Readiness probes should reflect that so load balancers do not send traffic to a service without an index.

If an older snapshot can be retained during a background rebuild, the service continues serving the old snapshot while clearly reporting its generation. Publish the new snapshot only once the build completes and passes validation. If the old data is no longer trustworthy, mark the service not-ready instead of keeping a known-bad index.

## 23. Incremental Updates and Reconciliation

After startup, the application may receive events from `WatchService` or from an in-process writer to update the index. Events are merely signals to inspect; they do not replace durable source data.

An update flow:

1. Receive changed resource ID or relative path.
2. Enqueue the event into a bounded queue.
3. Coalesce multiple events for the same resource.
4. Re-read the entry from the committed source.
5. Verify generation/checksum.
6. Build a new index snapshot.
7. Publish the snapshot.

If the queue overflows or emits `OVERFLOW`, mark the index as needing reconciliation. Re-scan the generation or root per policy to recover missed events.

Periodically compare entry counts, generation, and checksums between the catalog and the index. You do not need to re-read every payload on every request; reconciliation can run in background batches.

## 24. Verifying Index Consistency

Before publishing, verify these invariants:

- Every ID in the primary index is unique.
- Every relative path belongs to a valid root.
- Every secondary index references only IDs existing in the primary map.
- Unique indexes do not map two IDs to the same key.
- Generations of all entries align with the snapshot generation.
- Entry count matches the manifest or catalog if present.
- No invalid files remain unhandled per policy.
- Key values are normalized under the same version.

Example reference validation:

~~~java
static void validateTypeIndex(
        Map<String, IndexEntry> byId,
        Map<String, List<String>> idsByType) throws IOException {
    for (Map.Entry<String, List<String>> group
            : idsByType.entrySet()) {
        for (String id : group.getValue()) {
            IndexEntry entry = byId.get(id);
            if (entry == null) {
                throw new IOException(
                        "Secondary index references missing ID: " + id);
            }
            if (!entry.type().equals(group.getKey())) {
                throw new IOException(
                        "Type index mismatch for ID: " + id);
            }
        }
    }
}
~~~

Run validation before publishing so structural bugs do not leak onto the request path. For very large stores, validate in batches or combine invariants checked during build to avoid redundant scans.

## 25. Testing Startup Indexes

A test suite should cover:

- Empty root and root with one record.
- Multiple subdirectories and large file counts.
- Zero-byte files, corrupted files, missing fields, or invalid schemas.
- Two files with the same ID.
- Two files with the same email in a unique index.
- Unicode filenames and deep relative paths.
- Symbolic links and paths escaping root.
- Generation changing mid-scan.
- Manifest pointing to a missing or incomplete generation.
- Process crash before snapshot publication.
- Readers querying the index while a new snapshot is rebuilding.
- Index cache with an old schema or bad checksum.
- An update committed to disk before the process stops prior to index publication.
- Event queue overflow and reconciliation restoring the index.

Concurrency tests must confirm readers observe either the complete old snapshot or the complete new snapshot, never a map mid-build. After restart, the index must match committed data.

## 26. Measuring and Observing the Build Process

Record these metrics:

| Metric | Purpose |
|---|---|
| index_build_duration | Total build time |
| files_scanned | Number of files traversed |
| records_indexed | Number of valid records |
| records_rejected | Number of rejected records |
| duplicate_keys | Number of key conflicts |
| bytes_read | Amount of data read |
| index_heap_estimate | Estimated index memory |
| active_generation | Currently published generation |
| rebuild_attempts | Retries caused by data changes |
| readiness_state | Request-serving state |

Never log full record contents. Use masked IDs or correlation IDs if data contains personal information.

Metrics help detect gradual startup slowdowns as file counts grow, memory pressure, data errors, or continuous generation churn. Alert thresholds can be set from deployment environment baselines.

## 27. Common Mistakes

- **Scanning the directory on every request:** cost scales with file count and causes repeated I/O. Build the index on startup and update per protocol.
- **Treating the index as source data:** heap is lost on restart. Rebuild from durable data or a verifiable cache.
- **Publishing maps while building:** readers may observe partial structures. Use a candidate snapshot and publish one reference.
- **Ignoring bad files:** the index looks valid while missing records. Use a strict or degraded policy with reporting.
- **Letting HashMap overwrite duplicate IDs:** results depend on traversal order. Check uniqueness explicitly.
- **Inconsistent key normalization:** build and lookup may produce different keys. Version normalization rules.
- **Scanning mutable data without snapshot/lock/generation:** the index mixes points in time. Pick one consistency strategy.
- **Creating unnecessary secondary indexes:** increases heap and update overhead. Start from actual queries.
- **Rebuilding infinitely when generation changes:** startup may never become READY. Cap retries and monitor state.
- **Publishing the index before data commits:** readers may find non-durable records. Commit data first, then publish.
- **Deleting old generations too early:** active readers or startup may fail while using them. Use safe retention.

## 28. Recommended Operational Procedure

A startup procedure can execute in order:

1. Load root, schema, and index policy configurations.
2. Run recovery for journals and unresolved replacements.
3. Read the manifest and select a consistent source generation.
4. Check the index cache if present; use it only when schema, generation, and checksum are valid.
5. If the cache is invalid, traverse the source generation and parse each record.
6. Build primary and secondary indexes in isolated memory.
7. Verify uniqueness, references, path containment, entry count, and generation.
8. Freeze the snapshot into immutable collections.
9. Publish the snapshot via `AtomicReference` or equivalent mechanism.
10. Mark readiness READY and start accepting requests.
11. Apply committed updates to new snapshots via copy-on-write or batching.
12. Run periodic reconciliation and rebuild if divergence is detected.

If the build fails, retain the old snapshot if it is still verified valid; otherwise, the service must stay not-ready or clearly bounded degraded. Never publish an unvalidated candidate merely to make startup finish faster.

## Conclusion

In-memory indexes speed up lookups over file-backed data by building primary and secondary indexes once at startup. Build candidates from recovered data belonging to a consistent generation, check duplicate keys and references, package into an immutable snapshot, and publish a single reference to readers. Source data remains the recoverable truth; index caches are solely verifiable and rebuildable optimizations. Combining readiness, generation checks, copy-on-write updates, reconciliation, and concurrency testing ensures the application never serves a missing, version-mixed, or partially updated index.
