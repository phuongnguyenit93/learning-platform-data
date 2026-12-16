# Defining Record Ordering and How to Locate Data

When persisting data with files, an application must decide two related but distinct things: **by what rules records are ordered** and **how to quickly locate a record to read**. A file may store records in insertion order, by identifier, by timestamp, or by a business key. That ordering determines which lookups can be performed efficiently.

If there are only a few records and every read loads the entire file, sequential scanning is usually simple and fast enough. As data grows, the application may need to sort the file, partition data into regions, or maintain a secondary index to locate a record's position without reading every byte. Each choice carries its own storage, update, recovery, and consistency verification costs.

## Distinguishing Storage Order from Business Order

A filesystem stores entries in directories and bytes in files, but the order a program observes is not automatically the desired business order.

- **Insertion order:** records appear in the sequence the application wrote them. This is the natural order of an append-only log file.
- **Physical order:** the actual byte position of a record in the file. Replacement, compaction, or re-sorting can change this position.
- **Logical order:** the order defined by a key and a deterministic comparison rule, such as ascending customer ID or newest creation time first.
- **Directory traversal order:** the order in which entries are returned by filesystem APIs. Do not assume it is always sorted by name, creation time, or creation sequence.
- **Result order:** the order the application needs to return for a specific query. It may differ from storage order, such as storing by ID while displaying by update time.

For example, an application appends orders sequentially into `orders.log`. The last record in the file is usually the most recently written one, but that does not mean orders in the file are sorted by order ID. If you need to list by ID or by status, the application must sort the results or choose another storage model.

When listing a directory, sort explicitly if the output needs to be deterministic:

```java
try (var paths = Files.list(dataDirectory)) {
    paths.filter(path -> Files.isRegularFile(
             path, LinkOption.NOFOLLOW_LINKS))
         .sorted(Comparator.comparing(
             path -> path.getFileName().toString()
         ))
         .forEach(System.out::println);
}
```

This snippet retains only regular files without following symbolic links, then sorts filenames in Java's lexicographical string order. It does not automatically produce numerical or chronological order. For example, `"item-10"` can appear before `"item-2"`. If numerical, date/time, or locale-specific ordering is needed, parse the key and use an appropriate comparator.

## Designing a Stable Sort Key

To achieve deterministic ordering, the application must clearly specify the sort key. A good key reflects the domain accurately and has consistent comparison rules.

### Choosing Primary and Tie-Breaker Keys

If two records share the same primary key value, the order between them may be undefined. Add a unique secondary (tie-breaker) key, typically an identifier:

```java
Comparator<Record> order = Comparator
    .comparing(Record::createdAt)
    .thenComparing(Record::id);
```

The comparator above sorts by `createdAt` ascending; if two timestamps are equal, `id` breaks the tie. When you want newest first while still sorting IDs ascending within the same timestamp, reverse only the timestamp component:

```java
Comparator<Record> newestFirst = Comparator
    .comparing(Record::createdAt, Comparator.reverseOrder())
    .thenComparing(Record::id);
```

Do not reverse the entire comparator if business rules only require reversing one field, because doing so also reverses the tie-breaker keys.

### Normalizing Values Before Comparing

Values that look alike may have different representations. For example, codes `ab-12` and `AB-12` may be treated as identical or distinct depending on business rules. Accented Vietnamese names, composed/decomposed Unicode strings, zero-padded numbers, and timezone-aware timestamps also need explicit rules.

- For case-insensitive identifiers, normalize with a fixed rule on both write and lookup. Never rely on the machine's default locale for a key that must remain consistent across machines.
- For language-specific display strings, dictionary sorting may require `Collator`; results depend on locale and collation settings. If ordering must be reproducible across environment versions, store or version the normalization rule.
- For timestamps, store a uniform representation such as epoch or `Instant`; convert to local time zones only for display.
- For numbers, compare numerically rather than as strings. The strings `"100"` and `"20"` do not sort numerically like their corresponding integers.
- Never change a record's sort key without updating indexes or moving the record to its new position.

A unique tie-breaker key establishes a **total order**: given any two distinct records, the rule can determine which comes first. This matters for pagination, creating snapshots, comparing test results, and resuming processing after an application restart.

## Models for Organizing Records in Files

No single storage layout fits all data types. Choose the structure based on primary update and query patterns.

### Single Append-Only File

Each new record is appended to the end of the file. This model suits event logs, change history, and data where origin order must be preserved.

```text
events.log
  record 1 -> record 2 -> record 3 -> record 4 -> ...
```

Advantages are that appending is relatively simple, old records do not need to move, and events can be replayed in order. Disadvantages are that looking up an arbitrary ID usually requires scanning from the start, the file grows continuously, and updating an old record generally requires writing a corrective event or creating a new snapshot file.

If multiple processes write concurrently, the application must also coordinate appends to avoid interleaved or partially written records. A log line ending in a newline can help detect an incomplete trailing record, though it does not by itself solve all concurrent write or power-loss cases.

### One File per Object

Each object is stored in its own file, typically named after its identifier:

```text
records/
  0001.json
  0002.json
  0003.json
```

Once the ID is known, the application can construct the path and read directly. This works well for independent data with few relationships that needs per-object replacement. However, searching by an attribute other than ID may still require scanning every file. A directory holding too many entries can also hinder listing, backup, or operational management.

Never embed raw user-supplied strings directly into path names. Validate IDs against an allowed format or map IDs to safe filenames. Otherwise, components such as `..`, separators, or special characters can cause paths to escape the intended data directory.

### Key-Sorted Files

An application can produce a snapshot file containing records ordered by ascending key. Binary search can then be used if there is a way to locate record positions within the file.

The advantage is efficient key lookup and sequential reading of contiguous key ranges. The disadvantage is that inserting or modifying keys often requires rewriting a large portion or the entire file. This model fits read-heavy data, batch updates, or periodic snapshots better.

### Partitioned Files

Instead of keeping all records in one file or one directory, the application splits them by a part of the key:

```text
records/
  00/
  01/
  02/
  ...
  ff/
```

For example, subdirectories are chosen from the first two characters of the hashed ID. When looking up by ID, the application computes the partition and searches only the corresponding file or directory. Partitioning narrows the scan scope, though it does not automatically sort records within each partition. For time-based queries, you can partition by day or month; note that time-based partitioning can make some partitions hotter than others.

When changing the partitioning algorithm or partition count, you need structure versioning and a migration plan. If the application infers locations solely from current configuration, changing configuration can render older data unfindable.

## Choosing an Appropriate Lookup Strategy

Search strategy depends on data scale, file ordering, and update frequency.

| Lookup Method | Requirement | Typical Cost | Suitable When |
|---|---|---|---|
| Sequential scan | No special ordering required | O(n) record checks | Small datasets, infrequent queries, or full reads needed |
| In-memory map | Keys fit and can remain in RAM | Near O(1) average lookup, O(n) build cost | Long-running apps with data fitting in memory |
| Binary search | Data sorted by the same lookup key | O(log n) comparisons, if element access is efficient | Static snapshots or rarely changing data |
| Offset index | Index maps keys to byte positions | Index lookup followed by region read | Large files, frequent random access |
| Partitioning | Partition computable from query key | Scans only a subset of data | Large data and partition key aligns with queries |

These complexities describe logical operation counts, not actual disk latency. Random reads can incur more device accesses than sequential reads; OS caches, record sizes, and storage media all affect performance.

### Sequential Scan

Sequential scanning is simplest to implement: read each record, check the condition, and keep matching results. For a small JSON Lines file, `Files.lines` can be used:

```java
try (Stream<String> lines = Files.lines(
        path, StandardCharsets.UTF_8)) {
    Optional<String> found = lines
        .filter(line -> hasId(line, requestedId))
        .findFirst();
}
```

This example assumes `hasId` parses and checks a properly formatted line. Do not search for an ID using arbitrary substring matching, because the value may appear in another field or escaped content. For JSON, use a parser to read structured fields.

Sequential scanning can be a good choice even for fairly large record counts if queries are rare, data is read once, or the device has high sequential throughput. Do not add indexes before measuring actual scan costs.

### In-Memory Map

If the dataset is small enough to load into RAM, the application can build a `Map<String, Record>` at startup. Lookups by ID are then typically fast, though startup time and memory grow with record count. If the application updates the file while forgetting to update the map, returned data becomes stale; if multiple processes maintain separate maps, they may see different states.

```java
Map<String, Record> byId = new HashMap<>();
for (Record record : loadAllRecords(dataFile)) {
    byId.put(record.id(), record);
}

Record result = byId.get(requestedId);
```

Define when the map is reloaded, how it is updated after every write, and how read errors are handled. The in-memory map is an acceleration structure; the file remains the durable source of truth if the application chose that model.

### Binary Search on Sorted Data

Binary search repeatedly halves the search interval. It is only correct when records are sorted by the exact same comparator used for searching. If the file is unsorted, or order is broken after an update, search results can be wrong even when the algorithm is implemented correctly.

For an in-memory list, Java provides `Collections.binarySearch`:

```java
int index = Collections.binarySearch(sortedRecords, probe, order);
if (index >= 0) {
    Record record = sortedRecords.get(index);
}
```

`sortedRecords` must be sorted using the same `order`. If multiple records share the search key, binary search may return any position within that equal group; to retrieve all matching records, find the left and right bounds or scan outward in both directions.

Binary search on a file is not as straightforward as on a `List`. If records have variable lengths, the program cannot compute the middle byte offset from the record index alone. One solution is building an offset table, or creating a sparse index storing keys and byte offsets for anchor records.

## Record Format Determines Access Capabilities

To locate a record in a file, the application must first identify record boundaries. Common formats include:

- **JSON Lines or CSV:** each record occupies a line. Human-readable and portable, but requires escaping rules for newlines, delimiters, and encoding. Do not assume a CSV record always maps to one physical line if fields can contain quoted newlines.
- **Fixed length:** each record occupies exactly N bytes. The k-th record's offset can be computed as `k * N`, favoring random access. Handle encoding and padding at the byte level; do not measure length using Java character counts.
- **Length-prefixed:** each record starts with a length field followed by the payload. Supports variable-sized records and sequential reading per record. Lengths must be bounded to prevent excessive memory allocation on corrupted data.
- **Header-and-directory container:** the file begins with a header describing version, slot table, or index. Enables random access, but requires consistent header-and-content update workflows.

With UTF-8, a string's byte count can differ from its character count or Java `char` count. If an index stores byte offsets, compute offsets from the actual bytes written—such as after encoding with `StandardCharsets.UTF_8`; never use `String.length()` as byte length.

Example illustrating writing a record with a 4-byte length prefix:

```java
byte[] payload = json.getBytes(StandardCharsets.UTF_8);
ByteBuffer record = ByteBuffer.allocate(Integer.BYTES + payload.length);
record.putInt(payload.length);
record.put(payload);
record.flip();

while (record.hasRemaining()) {
    channel.write(record);
}
```

The example assumes `channel` is open for writing and the application validated payload size before allocating. On read, read all 4 length bytes, verify length is non-negative and within configured bounds, then read all payload bytes. A single `FileChannel.read` call may read fewer bytes than requested; loop until complete or until unexpected EOF is detected.

## Secondary Index Mapping Keys to Byte Positions

When data files are large and ID lookups are frequent, an application can maintain a secondary index:

```text
records.dat                 records.idx
----------------------      -----------------------------
header                      key       offset      length
record A                    A-102     128         84
record B                    B-015     212         97
record C                    C-221     309         76
...
```

The index records which byte offset a record starts at and its length. When looking up an ID, the application queries the index and reads that exact byte range from the data file. An index can be stored as an in-RAM map, a key-sorted file, a hash table, or a tree structure. Each structure has trade-offs in lookup speed, range query support, and update cost.

Offsets are byte positions, not record sequence numbers or character positions. If the application compacts, re-sorts, or replaces the data file, old offsets become invalid. Therefore, an index must be tied to the version or identifier of the data snapshot it describes.

### Sparse Index

If a full index is too large, store an anchor entry every K records:

```text
key A-000 -> offset 0
key A-500 -> offset 42000
key B-000 -> offset 87000
...
```

When searching for `A-327`, the application finds the largest anchor not exceeding that key, seeks to its offset, and scans sequentially until it finds or passes the target key. This saves index space at the cost of scanning a small segment per lookup. Larger K yields a smaller index but longer average scans.

### Range Queries

If the file is sorted by timestamp or numeric key, an index can support querying records within a range. The application locates the starting offset of the lowest key and reads sequentially until passing the upper bound. This is much more efficient than independent random lookups when records sit contiguously on disk.

## Keeping Data and Indexes Consistent

Indexes speed up searches but create a second copy of information about the data. If the data file changes while the index does not, the application can read wrong offsets, return stale records, or miss new records. This is one of the primary risks of building custom file-based storage.

Ways to mitigate this risk:

1. **Rebuild indexes from the data source.** Store indexes as regenerable data. On startup, validate the index; if missing or invalid, scan the file and rebuild it.
2. **Tie indexes to data versions.** Data and index headers can include a generation ID, format version, size, or checksum. Only use an index when metadata matches the corresponding snapshot.
3. **Create a new snapshot then publish.** Write new data and index files to temporary names, verify them, and publish a small manifest pointing to the completed version pair. Replacing the manifest must be designed atomically on the target filesystem.
4. **Use a log or journal for incremental updates.** Record changes sequentially in a recoverable log, then apply them to the snapshot and index. Define commit points, handling of incomplete trailing records, and log replay procedures.
5. **Lock write operations.** If multiple processes edit data and indexes, use inter-process locks or a single writer process. `synchronized` only coordinates threads within the same JVM.

Never assume two separate `Files.move` calls for the data file and index file form a joint transaction. If the application stops between the two replacements, one file may belong to the new version while the other remains at the old version. A manifest pointing to immutable versioned names or a journal with explicit recovery rules handles interrupted states much better.

For critical data, combine temporary file writes, content validation, `FileChannel.force(true)` when durability requires it, safe replacement, and crash recovery testing. Ultimate durability still depends on the OS, filesystem, and storage hardware.

## Example: Reading a Record by Offset

Suppose the index provides the byte offset and payload length of a record. `FileChannel` can read that exact byte range:

```java
static byte[] readRecord(
        FileChannel channel,
        long offset,
        int length) throws IOException {

    if (offset < 0 || length < 0 || length > 1_000_000) {
        throw new IllegalArgumentException("Invalid offset or length");
    }

    long fileSize = channel.size();
    if (offset > fileSize || length > fileSize - offset) {
        throw new EOFException("Record region exceeds file size");
    }

    ByteBuffer buffer = ByteBuffer.allocate(length);
    long position = offset;
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, position);
        if (count < 0) {
            throw new EOFException("Record was truncated");
        }
        if (count == 0) {
            continue;
        }
        position += count;
    }
    return buffer.array();
}
```

This example reads a payload of known length; it does not read a length header, verify a checksum, or lock the snapshot during reading. In real applications, the index must be verified to match the same file version; if another process can replace the file between opening and index lookup, a snapshot retention or locking mechanism is needed. For large records, read using chunked buffers instead of allocating the entire payload in RAM.

## Updating Sorted Data

Sorted files enable fast lookups, but updates can be expensive. Suppose a file holds 1 million records sorted by ID. Inserting a record in the middle may require shifting subsequent data or building a new snapshot. Three common strategies:

- **Read-heavy, batch writes:** collect changes, sort them, and regenerate the snapshot periodically. Suits reports or rarely changing reference data.
- **Base file plus change log:** keep a sorted snapshot and append new updates to a sequential log. On read, merge the snapshot with uncompacted changes. Periodically compact the log into a new snapshot.
- **Choose an update-friendly structure:** use multiple sorted segments, tree indexes, or an embedded database if the cost of maintaining custom indexes and recovery exceeds the benefits of raw file storage.

When compacting or creating snapshots, retain a copy of the old version until the new snapshot and new index are verified and published. Only then clean up old data under a safe policy. The workflow must tolerate process interruption at any step.

## Testing Ordering and Searchability

A storage model may return correct results in normal cases yet fail on duplicate keys, corrupted data, or stale indexes. Test these cases:

- Multiple records sharing a primary key but differing in tie-breaker keys.
- Keys with uppercase, lowercase, accented Vietnamese characters, composed Unicode characters, and empty values.
- Numbers with varying string lengths, dates/times across time zones, and identical timestamps.
- Empty files, truncated trailing records, invalid delimiters or length prefixes.
- Offsets exceeding file size, oversized lengths, and checksum mismatches.
- Missing indexes, stale indexes, or indexes belonging to another snapshot.
- Process interruption while writing data, updating indexes, or publishing manifests.
- Two processes concurrently inserting, editing, or compacting data.
- Sequential scan results, index lookup results, and binary search results must match identically on the same snapshot.

A useful testing technique is generating random test data and running the same query through two paths: a full sequential scan as the reference baseline, and an index lookup to compare against. When discrepancies appear, save the seed and input files to reproduce the bug.

## Process for Choosing a Model

Before designing data files, answer in order:

1. **Which keys are queried primarily?** ID, timestamp, status, name, or combined conditions?
2. **What ordering do results require?** Insertion order, ascending key, newest first, or multi-field order? Define tie-breaker keys for deterministic output.
3. **How frequently does data change?** Mostly immutable data suits sorted files and static indexes; continuously updated data needs logs, segments, or update-friendly structures.
4. **What are the scale and access patterns?** Sequential scan, in-RAM map, binary search, or offset index fits depending on record count and query ratio.
5. **How are record boundaries located?** Fixed length, length prefix, escaped delimiter, or offset table?
6. **How are indexes rebuilt or recovered?** Define the authoritative data source, versioning, checksums, write locks, and commit points.
7. **Do multiple processes access concurrently?** If so, locking and snapshot design must account for concurrent updates and file replacement.

For small datasets with few queries, start with a readable format and sequential scanning. When frequent ID lookups are needed, consider an in-RAM map or a rebuildable secondary index. When range queries are needed, consider key-sorted storage and offset indexes. If data changes continuously, has many query keys, or requires complex transactions, re-evaluate whether a database reduces overall complexity better.

## Conclusion

Record ordering must come from clear business rules, include tie-breaker keys for stable output, and remain consistent across updates. Data lookup can start with sequential scanning, then scale to in-memory maps, binary search, partitioning, or offset indexes when measurements justify it. For every secondary index, treat consistency and rebuildability as core parts of storage design: offsets only have meaning for a specific file version, and updating both data and indexes must have a recovery workflow for mid-operation crashes.
