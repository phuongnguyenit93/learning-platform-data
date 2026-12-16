# Distinguishing Source Data from Rebuildable Indexes

In a file-based storage system, **source data** is the authoritative data that determines business state. An **index** is a secondary structure built from source data for faster search or access. If an index is lost or corrupted, the application can rebuild it from the source data without changing business meaning.

For example, customer profile files in `records/` may be the source data; `indexes/customer-by-email.idx` mapping email to customer ID is an index. If the index is wrong, the application must be able to inspect the source data, rebuild the mapping, and continue operating. If only the index remains and the customer profiles are lost, the application cannot fully recover the data from the index alone.

This distinction directly affects backup, durability, concurrent updates, and crash recovery. Source data must be protected according to the business's data-loss requirements. An index can be persisted to speed up startup or reduce rebuild time, but its correctness must be verified against the source data version it represents.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable storage with Java `Path`, `Files`, record formats, and directory organization. The examples use Java 11 or later; parsers/codecs for business formats are application-provided components.

## Objectives

After this lesson, you will be able to:

- Identify what constitutes authoritative source data and what constitutes derived data.
- Explain why an index is typically rebuildable but does not replace source data.
- Design indexes with version, source generation, watermark, and checksum.
- Rebuild an index from a consistent snapshot of source data.
- Publish a new index safely using a temporary file, validation, and atomic move.
- Handle stale indexes, corrupted indexes, interrupted rebuilds, and concurrent updates.
- Decide when to back up indexes versus backing up only source data.
- Test rebuild, lookup, fallback, and recovery processes.

## 1. What Is Source Data?

Source data (source of truth, authoritative data) is the data the application uses to determine the correct state of a business entity. It contains enough information to recover that state according to the storage contract.

Example with an order store:

```text
data/
  orders/
    records/
      order-1001.json
      order-1002.json
      order-1003.json
  indexes/
    order-by-customer.idx
    order-by-date.idx
```

In this design, the files in `orders/records/` are the source data. They contain the full order state. The indexes in `indexes/` only store mappings to locate orders by customer or date faster.

If `order-by-date.idx` is deleted, the application can scan the order records, read the creation dates, and rebuild the index. If `order-1002.json` is lost, the index may still contain the order's ID and path, but it cannot recover the lost order content.

### Criteria for Identifying Source Data

- Contains the information needed to reconstruct business state.
- Has clearly protected write, commit, version, and retention rules.
- Does not depend on the existence of a specific index to retain data meaning.
- Can be verified for integrity via schema, checksum, or business invariants.
- Is backed up according to the product's RPO/RTO targets.

Not every file inside a `records/` directory is automatically source data. A cache, export, or temporary copy may look like a record without having authority. Roles must be defined in the architecture and the data store's manifest.

## 2. What Is a Rebuildable Index?

An index is an auxiliary structure that helps locate matching positions or record sets without scanning the entire source data. It typically contains a subset of information extracted or reordered from the source.

Examples:

- `customerId -> relativePath`: locates a customer profile file.
- `email -> customerId`: finds a customer by email.
- `createdDate -> recordOffset`: jumps to a data region by date.
- `tag -> list of record IDs`: finds records with a given tag.
- `normalizedName -> record IDs`: supports case-insensitive search.

An index can be recreated if the source data remains intact and the rebuild algorithm knows how to interpret the right schema versions. "Rebuildable" does not mean rebuilding is free or instantaneous. With millions of files, scanning and parsing can take hours; the index is still semantically derived data, yet it may be worth backing up to meet RTO.

### An Index Is Not a Backup of the Source

An index typically omits payloads, unindexed fields, change history, or information needed for business logic. It may contain IDs and offsets without record contents. If you only back up the index, the application may know an entity once existed without being able to restore that entity.

Conversely, if source data is intact and the index is lost, the application can rebuild the index. This is why source and index need different protection policies.

## 3. Classifying Data Types in a Store

| Component | Common Role | Rebuildable From? | Protection Approach |
|---|---|---|---|
| Original record | Source data | Should not depend on indexes; may depend on journal/snapshot by design | Strict backup, checksum, durability, and retention. |
| Append-only journal | Authoritative source or history | Can build snapshot from journal if all events are retained | Commit synchronization, record framing, recovery, and backup. |
| Snapshot | Source state at a generation | Can be rebuilt from full journal | Atomic publish, version, checksum, and retain previous generation. |
| ID index | Derived data | Scan records/snapshot | Rebuildable; store source generation and index version. |
| Attribute index | Derived data | Parse fields from source records | Check freshness and rebuild when wrong. |
| Cache | Temporary data for speed | From source or another service | Deletable; set size limits and time-to-live. |
| Manifest | Metadata describing generation, schema, checksum, or file set | Partially recreatable, but typically participates in the commit protocol | Publish and back up with the generation; do not treat as an arbitrary cache. |
| Temporary/staging file | Unpublished output | Can be discarded or resumed per operation marker | Keep away from regular readers; controlled cleanup/recovery. |

Some components such as journals, snapshots, and manifests may participate together in the authoritative data model. Never assume every auxiliary file is safe to delete. Clearly define the authoritative source and reconstruction rules for each type.

## 4. Why Separate Source and Index?

Separation gives the system a clear boundary between correctness and performance:

- **Correctness**: source records determine business content.
- **Performance**: indexes locate records faster.
- **Recovery**: a faulty index can be rebuilt without restoring the entire business state from backup.
- **Migration**: index structures or lookup algorithms can change without altering the source format.
- **Operations**: freshness, rebuild duration, and index size can be measured separately.

If the application writes directly to both source and index without a commit protocol, a crash can leave one side new and the other old. Separating roles does not solve consistency by itself; it clarifies which side has authority and which side must be repaired when they diverge.

## 5. Example: Profiles as Source, Email Index as Derived Data

Suppose each customer has a separate JSON file:

```text
customers/records/<customer-id>.json
```

A record's contents might be:

```json
{
  "id": "C-1001",
  "email": "an@example.test",
  "displayName": "Nguyen An",
  "status": "ACTIVE",
  "schemaVersion": 2
}
```

A secondary index might map:

```text
an@example.test -> C-1001
binh@example.test -> C-1002
chi@example.test -> C-1003
```

When `C-1001`'s email changes, the JSON record stores the new state. The index must be updated or marked stale. If the index is lost, the application reads each record, extracts the email, and rebuilds the mapping.

If the index encounters two IDs for the same email when business rules require email uniqueness, the rebuild must detect the conflict and report a data error. It must not silently pick the last record and declare the index valid.

## 6. Conditions for an Index to Be Truly Rebuildable

An index is truly rebuildable only if the source data retains sufficient information and the rebuild algorithm can reproduce the same result under defined rules.

Check these conditions:

1. **Complete source**: every record requiring indexing still exists or can be reconstructed from journal/snapshot.
2. **Readable schema**: the application has parsers for all retained source versions.
3. **Stable identity key**: record IDs do not depend on temporary locations or directory traversal order.
4. **Clear extraction rules**: normalization of emails, dates, names, or tags must be deterministic and versioned.
5. **Deletions represented**: tombstones or deleted states must remain in the source if needed to prevent old records from reappearing during rebuild.
6. **External references protected**: if records reference attachments or blobs, that content must also remain or have a recovery policy.
7. **No index-only information**: if an attribute exists only in the index, it cannot be rebuilt from the source.
8. **Consistent snapshot procedure**: rebuilds must read a stable generation or coordinate with writers.

For example, if an index stores `normalizedEmail` while the source only stores the raw email, rebuilding remains valid if the normalization rule is versioned. If an index stores a manual ranking order while the source stores neither scores nor decision history, that data cannot be rebuilt from the source alone.

## 7. An Index Must Be Tied to a Source Data Version

An index can be structurally valid yet still wrong because it was built from an older source version. Therefore, the index needs metadata describing the source it represents.

Example index header/manifest:

```text
indexFormatVersion=3
sourceGeneration=000042
sourceWatermark=91827
sourceManifestHash=sha256:...
recordCount=120000
buildAlgorithmVersion=2
createdAt=2026-12-09T03:15:00Z
```

Meaning:

- `indexFormatVersion`: layout version of the index itself.
- `sourceGeneration`: generation of the source data used to build it.
- `sourceWatermark`: last sequence/event ID processed by the index.
- `sourceManifestHash`: digest of the source manifest to detect an index attached to the wrong snapshot.
- `recordCount`: number of records processed by the index, for cross-checking.
- `buildAlgorithmVersion`: version of the extraction/normalization rules.
- `createdAt`: diagnostic information, not the sole proof of freshness.

Readers should verify that the index format is supported and that the generation/watermark matches the current source. Do not rely solely on timestamps because clocks can skew and an index may be copied from another environment.

### Generation vs. Index Format Version

These two concepts must be kept distinct:

- `indexFormatVersion` changes when the byte layout or interpretation of the index changes.
- `sourceGeneration` changes when a new version of the source dataset is published.

Index format version 3 can be rebuilt multiple times from source generations 42, 43, and 44. Conversely, source generation 42 can be indexed using format version 2 or 3 during a migration.

## 8. Watermarks and Index Freshness

For append-only data or event logs, a watermark indicates which event the index has processed up to. For example, if the source has sequences 1 through 1000 and the index watermark is 950, the index does not yet reflect the last 50 events.

| Status | Meaning | Lookup Behavior |
|---|---|---|
| Watermark matches source | Index has processed up to the current commit point | Index can be used after validation. |
| Watermark lower than source | Index is stale but can catch up | Rebuild or replay the missing events. |
| Watermark higher than source | Index may belong to another generation or source was rolled back | Do not trust the index; investigate generation/restore. |
| Watermark unknown | Index metadata is missing or corrupted | Scan the source or rebuild the index. |

If the index is updated asynchronously, the application must publish its consistency model: maximum lookup lag, which operations require consistent read-after-write, and when to bypass the index to read the source directly.

Do not use a single integer watermark if the source can branch or has multiple independent partitions without a defined aggregation rule. With multiple partitions, per-partition watermarks or a checkpoint manifest may be required.

## 9. Index Rebuild Procedure from Source

Do not delete the active index and build directly into the same filename. If the rebuild fails halfway, the application loses both the old and new indexes. Build the new index in staging, verify it, and then publish it.

General procedure:

1. Select a consistent source generation/snapshot.
2. Scan source records and extract lookup keys.
3. Detect duplicate IDs, invalid schemas, missing references, or uniqueness violations.
4. Build the new index in a temporary file or separate generation directory.
5. Write metadata: index format version, source generation, watermark, count, and checksum.
6. Flush/force per the durability contract and close resources.
7. Re-read/validate the index structure and cross-check counts/checksums.
8. Publish the new index via atomic move or generation pointer update.
9. Consider the new index active only after publication succeeds.
10. Retain the old index while rollback windows or old readers still need it, then clean up.

### Rebuild Diagram

```text
Source generation G
       |
       v
Scan and validate records
       |
       v
Build temporary index G
       |
       v
Verify count / checksum / version
       |
       v
Force and close index
       |
       v
Atomic publish / update CURRENT
       |
       v
Readers use index G
```

If any step before publication fails, the old active index is preserved. Temporary files can be cleaned up after confirming no active rebuild process owns them.

## 10. Java Example: Building a Mapping from Source Records

The following example assumes each customer is a separate JSON file under `sourceRoot`. `RecordCodec` extracts the ID from a record; `IndexCodec` writes a versioned index format. Both codecs are application-provided components, since Java SE has no general-purpose business JSON parser/index format.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Stream;

interface RecordCodec {
    String readCustomerId(Path recordFile) throws IOException;
}

interface IndexCodec {
    void write(Path target, long sourceGeneration,
               Map<String, Path> entries) throws IOException;
}

Map<String, Path> scanCustomerRecords(Path sourceRoot, RecordCodec codec)
        throws IOException {
    Path root = sourceRoot.toRealPath();
    Map<String, Path> entries = new TreeMap<>();

    try (Stream<Path> paths = Files.walk(root)) {
        var iterator = paths.iterator();
        while (iterator.hasNext()) {
            Path file = iterator.next();
            if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)
                    || !file.getFileName().toString().endsWith(".json")) {
                continue;
            }

            String id = codec.readCustomerId(file);
            if (id == null || id.isBlank()) {
                throw new IOException("Record has no customer ID: " + file);
            }

            Path relativePath = root.relativize(file);
            Path previous = entries.putIfAbsent(id, relativePath);
            if (previous != null) {
                throw new IOException("Duplicate customer ID: " + id);
            }
        }
    }

    return entries;
}
```

`TreeMap` keeps entry order deterministic across rebuilds when keys are identical. The snippet skips symbolic links via `NOFOLLOW_LINKS`; if the storage model intentionally uses links, separate handling rules are needed. Because this example holds all entries in heap, it is suitable only for moderate datasets. For large stores, use partitioned builds, sorted runs, or external merge instead of keeping the entire map in memory.

Important: `Files.walk` does not create an immutable snapshot. During the scan, writers may add, modify, or delete records. Callers must ensure `sourceRoot` represents a stable generation, hold an appropriate read lock, or use a snapshot/watermark protocol. Otherwise, the index may combine data from multiple points in time.

## 11. Publishing a New Index Safely

After building and validating the temporary index, you can force it and atomically move it to the active location. The following example illustrates publishing a single index file:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void publishIndex(Path temporary, Path activeIndex) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temporary, StandardOpenOption.WRITE)) {
        channel.force(true);
    }

    validateIndex(temporary);

    Files.move(temporary, activeIndex,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
}
```

`validateIndex` must check index format version, source generation, entry count, checksum, offsets/paths, and uniqueness constraints. With `ATOMIC_MOVE`, behavior when the target already exists depends on the provider; do not assume `REPLACE_EXISTING` has identical semantics across all filesystems. If atomic move is unsupported and atomicity is required, keep the old index and report an error, or use a tested generation/pointer design.

Do not update an index and manifest with two independent moves and assume they publish as a single transaction. Either embed the source generation and checksum in the index header, or write the index into an immutable generation directory and publish a single pointer/manifest.

## 12. Consistent Rebuilds While the Source Is Changing

This is the hardest part of rebuildable indexes. If writers continue updating the source during a rebuild, the new index may miss new records or contain paths to deleted records.

There are three common strategies:

### Strategy A: Pause Writers During Rebuild

1. Acquire a dataset-level write lock.
2. Take a snapshot or scan the source while writers are blocked.
3. Build and publish the index.
4. Release the lock.

The advantage is simplicity and ease of verification. The downside is that rebuild duration can block writes for a long time.

### Strategy B: Rebuild from an Immutable Generation

Writers create a new generation instead of mutating the generation currently used by readers. The rebuilder reads an immutable generation, builds an index tied to that generation, and publishes the corresponding index. Readers select the matching source/index pair for the same generation.

The advantage is minimal blocking between readers and writers. The downside is needing generation, pointer, and retention management.

### Strategy C: Snapshot Plus Journal Catch-Up

1. Record the source watermark `W`.
2. Build the index from a snapshot up to `W`.
3. While building, writers continue appending to the journal.
4. After the build, replay events from `W+1` to the new watermark `N` into the temporary index.
5. Sync and publish the index at watermark `N`.

This strategy reduces writer blocking time but requires a complete journal, unambiguous sequences, and idempotent replay. Missing or duplicating events will corrupt the index.

### No Protocol-Free Dual Writes

Writing to the source and then to the index in two separate operations can crash in between. Writing the index before the source can also leave mappings pointing to nonexistent records. Without a transaction, journal, or outbox/replay protocol, dual writes do not guarantee consistency between the two sides.

## 13. Lookup: Check the Index, Then Verify the Source

An index should be treated as a generation-verified location hint. On lookup:

1. Read index metadata and verify format version.
2. Verify that the source generation/watermark matches the current state.
3. Look up the ID in the index.
4. Resolve the relative path under the configured root.
5. Verify the source record exists and the ID inside its content matches the key.
6. If the entry is invalid, mark the index stale/corrupt and switch to fallback or rebuild.

Never blindly trust a path or offset from an index. An index can be stale, corrupted, or tampered with. Verify that it does not escape the data root, does not point to an out-of-policy symbolic link, and that the read record actually has the expected ID.

### Fallback When the Index Is Unusable

Depending on latency requirements, the application can:

- Scan the source directly for a single lookup.
- Mark the index stale and schedule a rebuild.
- Reject the lookup if correctness cannot be confirmed.
- Use a verified backup index and catch up from the journal.

Never silently return "not found" when the index fails. Not found and unable to look up are two distinct states. The API should distinguish `NOT_FOUND` from `INDEX_UNAVAILABLE` or storage errors.

## 14. Record Deletion and Tombstones

Data deletion is also an event that must be reflected in the index. If the application only deletes the source file while the index retains the entry, lookups will point to a record that no longer exists.

With a journal or asynchronously rebuilt system, a tombstone represents deletion as an authoritative event:

```text
sequence=105, operation=UPSERT, id=C-1001
sequence=118, operation=DELETE, id=C-1001
```

When rebuilding from snapshot/journal, the latest tombstone prevents old records from reappearing. If you physically delete immediately without keeping a tombstone or equivalent history, an old snapshot or backup index may resurrect the deleted entry.

Tombstone retention must be at least as long as the policy's rebuild/replication/backup window. Once all old generations and recoverable backups have expired, tombstones can be compacted under a safe protocol.

## 15. Rebuildable Indexes May Still Need Backups

"Rebuildable" is a property of source completeness, not a conclusion that the index needs no backup.

Consider:

- Does rebuilding from scratch meet the RTO?
- Does rebuilding increase I/O load enough to impact readers/writers?
- Does the index take hours or days to build?
- Does the rebuild algorithm depend on code versions or external reference data?
- Is there enough staging space to hold the old and new indexes simultaneously?
- Can a backup index be restored and caught up from the journal?

If an index takes a long time to build, backing up the index can shorten recovery time. Even then, on restore, you must still verify source generation/watermark. A backed-up index from an old generation cannot be treated as current merely because its file checksum is valid.

Backing up source data is a business data-protection requirement. Backing up indexes is a decision to optimize RTO and rebuild load.

## 16. Crash and Recovery During Rebuild

| Crash Point | Source | Active Index | Temporary Index File | Recovery Action |
|---|---|---|---|---|
| Before build | Unchanged | Old | None | Continue using old index if generation still matches. |
| During source scan | Unchanged or has writers per strategy | Old | Incomplete | Discard temporary file; do not publish. |
| After temp write, before force | Unchanged | Old | Possibly not durable | Verify or delete temp; rebuild if needed. |
| After force, before validation | Unchanged | Old | Written as requested | Re-run validation or delete and rebuild. |
| After validation, before move | Unchanged | Old | Valid but not active | Can proceed to publish if operation metadata confirms source generation still fits. |
| After move | Unchanged | New | Temp name gone | Verify generation/checksum; readers use new index if valid. |

Startup recovery should not pick the index with the newest timestamp. Pick the index with a supported format version, matching source generation, and passing checksum/validation. If no valid index exists, rebuild from source or switch to fallback.

## 17. Multiple Indexes on the Same Source

A dataset may have multiple indexes serving different queries:

```text
indexes/customers/
  by-id.idx
  by-email.idx
  by-status.idx
  by-normalized-name.idx
```

Indexes can be rebuilt independently if tied to the same source generation. However, if readers need multiple indexes in a single operation, publish a manifest pointing to the exact version of each index:

```text
sourceGeneration=42
byId=indexes/g42/by-id.idx
byEmail=indexes/g42/by-email.idx
byStatus=indexes/g42/by-status.idx
```

A manifest prevents readers from mixing `by-id` generation 42 with `by-email` generation 41. Publish the manifest after all component indexes have been built and verified. Readers read the manifest once and hold that generation for the duration of the operation.

If an index can be rebuilt independently and does not require cross-index consistency within a query, its generation can be managed separately. Document consistency requirements clearly to avoid unnecessary complexity.

## 18. Common Mistakes

### Treating the Index as Source Data

Indexes typically omit payloads and history. A lost index can be rebuilt; a lost source cannot be fully recovered from the index alone.

### Not Storing Source Generation in the Index

An old index can look structurally valid while returning wrong results. Tie the index to a generation/watermark and check it before use.

### Rebuilding Directly into the Active Index

A crash mid-rebuild destroys the old index and leaves an incomplete one. Build into a temp file or new generation, then publish after validation.

### Rebuilding While Source Changes Without a Snapshot

The index may mix records from different points in time, miss updates, or retain deleted entries. Use a read lock, immutable generation, or snapshot + catch-up.

### Not Retaining Tombstones

Rebuilding from an old snapshot can resurrect deleted records. Store deletion events or equivalent state in the authoritative source.

### Trusting Paths/Offsets in the Index

An index can be corrupted or tampered with. Validate that the path stays within root and verify the record's ID/version after reading.

### Deleting All Index Backups Because "It Is Rebuildable"

Rebuilding may fail RTO or cause heavy load. Base backup decisions on recovery cost, and always verify generation on restore.

### Updating Source and Index via Dual Write Without Recovery

A crash can leave the two sides out of sync. Use a journal, outbox, generation, or idempotent replay for recovery.

## 19. Operational Metrics to Monitor

To know whether an index is trustworthy and recoverable, monitor these metrics separately:

- Current source generation.
- Index format version and build algorithm version.
- Index source generation/watermark.
- Index lag behind the source.
- Source record count and index entry count.
- Duplicate IDs, invalid schema records, or missing references during rebuild.
- Rebuild duration, scan rate, and required staging space.
- Lookups falling back to source scans.
- Detections of corrupt/stale indexes.
- Last index/source restore time and completion duration.

Do not use `createdAt` alone as a freshness metric. Compare generations/watermarks and inspect actual data.

## 20. Testing Source and Index

Test cases should include:

1. Delete the index and rebuild; lookup results must match pre-deletion results.
2. Partially corrupt the index; validation must reject it and keep the source intact.
3. Index has an old generation; readers must detect staleness.
4. Source receives new records during rebuild; verify lock/snapshot/catch-up strategy.
5. Delete a record and rebuild; tombstone must prevent the record from returning.
6. Two records share the same unique key; rebuild must report a conflict per business rules.
7. Crash before and after force/move; the active index must be either the valid old or valid new version.
8. Index points outside root or to a record with a mismatched ID; lookup must reject it.
9. Restore a backup index from an old generation; the system must catch up or rebuild.
10. Multiple indexes on one source; manifest must prevent mixing generations.
11. Rebuild with a large dataset; measure heap, I/O, throughput, and completion time.
12. Source is missing a referenced attachment/blob; rebuild must report incomplete source data.

Tests should use temporary directories and reproducible data. Never destroy production indexes or sources to test recovery.

## 21. Design Procedure

1. List every file and classify it: source, journal, snapshot, index, cache, manifest, or staging.
2. Designate which component is the authoritative source for each business attribute.
3. Confirm that source data retains enough information to rebuild indexes, including tombstones and referenced data.
4. Define index format version, build algorithm version, source generation, and watermark.
5. Choose a consistent snapshot strategy: writer lock, immutable generation, or snapshot + catch-up.
6. Build the index into a temporary file/new generation; verify uniqueness, count, and checksum.
7. Publish the index via atomic move or a single manifest/pointer.
8. On lookup, verify generation and target record; fall back explicitly if the index is unusable.
9. Decide on index backups based on RTO and rebuild cost; back up source data per business protection requirements.
10. Test staleness, corruption, crashes, concurrent updates, deletions, and restores.

## Hands-On Exercise

Design a customer store in which each JSON profile is source data and `by-email.idx` is a derived index. Write a `RecordCodec` to extract ID/email and an `IndexCodec` to store the mapping. Build the index from the records directory, detect duplicate IDs or emails, write a temporary index, force it, verify the checksum, and publish via atomic move.

Next, add `sourceGeneration`, `indexFormatVersion`, and watermark to the header. Intentionally update the source during a rebuild to reproduce a stale index; implement one of the three strategies: writer lock, immutable generation, or snapshot plus journal catch-up. Verify that readers do not use an index tied to a different generation.

Finally, delete the index, corrupt the index, restore an old backup index, and delete a record with a tombstone. Run recovery and compare lookup results with a direct scan of source data. Write separate backup policies for source and index, explaining whether rebuild time meets RTO.
