# Key-Based, Range, and Ordered Lookups

When data is stored in files, the simplest way to find a record is scanning sequentially from start to end and comparing keys. While easy to implement, cost scales with record count: with millions of records, a single ID lookup may read nearly the entire file. An *index* adds information about record locations or ordering so the application finds data faster without scanning every byte.

Three common query patterns have distinct characteristics:

- **Exact-key lookup:** finds records whose key equals a specific value, such as `accountId = 42`.
- **Range lookup:** finds records whose keys fall within an interval, such as `100 <= timestamp < 200`.
- **Ordered traversal:** iterates records in ascending or descending key order, or across multiple defined fields, such as listing invoices newest first.

A hash index fits exact keys but does not support ranges or natural ordering. A sorted index or B-tree/B+ tree supports all three query types. A sparse index can save memory when data is already sorted and a block can be scanned after finding an approximate location. Choose the structure based on read/write workload, data size, and ordering requirements.

In Java, `Path`, `Files`, and `FileChannel` handle file operations; the index structure dictates how keys and offsets are located. Indexes typically store key, segment, offset, length, sequence, and generation. When reading a record, the application must still verify offset bounds, framing, checksum, and the key inside the record to catch stale or corrupted indexes.

## 1. Three Query Patterns and Their Requirements

| Query Type | Example | Suitable Structure | Things to Specify |
|---|---|---|---|
| Exact key | `id = 42` | Hash index, B-tree, sorted index | Is the key unique, or can multiple records share a key? |
| Range | `100 <= score < 200` | B-tree/B+ tree, sorted index, sparse index + scan | Inclusive/exclusive bounds and comparator |
| Ordered | `ORDER BY timestamp, id` | B+ tree, sorted index, sorted runs | Deterministic order and tie-breakers |

A query specification should clearly define:

- The field or tuple of fields used as the key.
- Data types and comparison rules.
- Whether keys are unique.
- Whether ranges include either or both endpoints.
- Ascending or descending direction.
- How null values, Unicode strings, and duplicate values are handled.
- Whether pagination or result limits are needed.
- Which point-in-time snapshot results must reflect.

If these rules are left unspecified, writers and readers may sort identical data in two different ways, causing lookups to miss records or range queries to return wrong results.

## 2. Exact-Key Lookups

An exact-key lookup returns records whose key equals the search value. For example, an application needs to load account `accountId = 42` without scanning all of `accounts.log`.

An index entry might map:

```text
accountId -> segmentId, offset, length, sequence, revision
```

Lookup procedure:

1. Normalize the input key per schema.
2. Locate the key in the index.
3. Retrieve segment, offset, and length.
4. Verify generation/segment identity and offset bounds.
5. Read the record using positional I/O.
6. Verify framing, checksum, key, and revision inside the record.
7. Return the result if the record matches the index entry.

Never return a payload merely because an offset was readable. If the `account-42` index entry points to a record with key `account-99`, that signals a wrong index or corrupted data. Readers must report an error, flag the index suspect, or fall back per policy.

### Hash Index

A hash index computes a hash from the key to locate a corresponding bucket. It fits workloads that primarily run `key = value` queries without needing key order.

Advantages:

- Average lookup near (O(1)) under well-distributed hashes.
- No need to maintain ordering among keys.
- Well suited for unique-ID lookups.

Limitations:

- Does not directly support key-ordered range queries.
- Cannot traverse keys in natural order without extra sorting.
- Must handle collisions, resizing, bucket overflows, and durable updates.
- Hash function and key encoding must stay stable across index format versions.

Do not use `Object.hashCode()` as a persistent hash across application versions without a stability specification. `hashCode()` is primarily for in-JVM data structures; storage formats require an explicitly specified algorithm and key encoding.

## 3. Sorted Indexes

A sorted index stores entries in key order. Once the index is sorted, the application can find a starting point via binary search and then read adjacent entries sequentially.

Example:

```text
accountId    segment    offset
--------------------------------
acct-001     seg-0      1200
acct-004     seg-0      1460
acct-010     seg-1       240
acct-021     seg-1       880
acct-035     seg-2       120
```

Exact lookups use binary search to locate the key. Range lookups locate the first position satisfying the lower bound, then read until surpassing the upper bound. Ordered traversals start at the beginning of the index or at a specific key and walk in stored order.

Advantages:

- Supports exact lookups via binary search.
- Naturally supports range and ordered traversals.
- Can be stored in contiguous blocks for efficient sequential reads.
- Easy to verify ordering during rebuilds.

Limitations:

- Inserting an entry into a sorted array may require shifting many entries.
- Mid-file updates can rewrite many blocks or trigger page splits in paged structures.
- Requires a deterministic comparator and tie-breaker rules.

Sorted indexes suit infrequently changing data, batch-built files, or periodically rebuilt indexes. For workloads with continuous random updates, B-trees/B+ trees are generally more appropriate.

## 4. B-Trees and B+ Trees

B-trees organize keys into high-branching nodes, reducing page reads compared to pure binary trees. B+ trees typically store separator keys and child page pointers in internal nodes; record pointers or data entries reside in leaves. Leaves are often linked for sequential ordered traversal.

```text
                    [ 20 | 50 ]
                   /     |     \
                  /      |      \
          [5, 10, 15] [25, 30, 40] [55, 70, 90]
                <------ leaf links ------>
```

This is a conceptual diagram; real nodes contain page IDs, separator keys, checksums, generation, and other metadata.

B+ trees support:

- Exact lookup: descend from root through separators to the leaf holding the key.
- Range lookup: locate the first leaf and walk subsequent linked leaves.
- Ordered traversal: iterate leaves along links or page order.
- Insert/update: modify a leaf and split pages when full.
- Delete: remove entries, possibly merging or rebalancing pages per algorithm.

Depth grows slowly with entry count because each node has many children. For on-disk files, B+ trees exploit pages/blocks to minimize random I/O. However, building a custom B+ tree requires handling page splits, crashes mid-update across multiple pages, free lists, checksums, and recovery. For learning purposes or smaller datasets, sorted indexes or sparse indexes are simpler to implement and test.

## 5. Sparse Indexes

A sparse index stores only representative keys, typically the first key of each sorted data block. On lookup, the application finds the approximate block in the sparse index and scans within that block.

Example where each block holds around 100 records:

```text
Data blocks (sorted by key)
  Block 0: key 0001 ... 0098
  Block 1: key 0100 ... 0199
  Block 2: key 0201 ... 0299
  Block 3: key 0300 ... 0399

Sparse index
  0001 -> block 0
  0100 -> block 1
  0201 -> block 2
  0300 -> block 3
```

To find `key = 0240`, locate the largest representative key not exceeding `0240`, which is `0201`, and scan block 2. If blocks have bounded byte or record limits, scanning reads only a small region instead of the entire data file.

Sparse indexes shrink index size and fit immutable data files or sorted segments. In exchange, lookups incur an intra-block scan. Oversized blocks raise latency; undersized blocks grow the sparse index. Block size must be chosen based on record sizes, caching, and workload.

## 6. Finding Lower Bounds with Binary Search

Range queries must find the first position with a key greater than or equal to the lower bound (or strictly greater if the bound is exclusive). On a sorted array, binary search can return the insertion point.

```java
static int lowerBound(long[] keys, long target) {
    int low = 0;
    int high = keys.length;

    while (low < high) {
        int mid = low + (high - low) / 2;
        if (keys[mid] < target) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return low;
}
```

The result is the first index where `keys[index] >= target`, or `keys.length` if no key is large enough. Complexity to locate the starting point is (O(\log n)). Afterward, if there are `k` consecutive results, iterating them takes (O(k)), totaling (O(\log n + k)) for an in-memory index.

For files, the same algorithm applies across pages or a sparse index. Each step reads the page holding the middle element; B+ trees reduce page accesses and benefit from caching.

## 7. Range Queries and Inclusive/Exclusive Bounds

A range must explicitly define both endpoints:

| Notation | Meaning |
|---|---|
| `[a, b]` | `a <= key <= b` |
| `[a, b)` | `a <= key < b` |
| `(a, b]` | `a < key <= b` |
| `(a, b)` | `a < key < b` |

For timestamps, half-open intervals `[start, end)` compose seamlessly: one day runs from start-of-day up to just before the start of the next day, without computing the "last second" of a day. For integers or IDs, endpoint choice depends on the API but must stay consistent.

If the index holds multiple records per key, lower bound must find the first record in that group. Upper bound must stop after the last record inside the range. A composite key `(businessKey, sequence)` can distinguish versions sharing a key.

## 8. Java Example with `NavigableMap`

`NavigableMap` illustrates exact, range, and ordered traversal semantics in memory. It is not a persistent on-disk index, yet it helps verify semantics before building a file-backed structure.

```java
import java.util.List;
import java.util.NavigableMap;
import java.util.TreeMap;

record IndexEntry(String segment, long offset, int length,
                  long sequence, long revision) {}

NavigableMap<String, List<IndexEntry>> index = new TreeMap<>();

// Exact-key lookup
List<IndexEntry> exact = index.get("acct-010");

// Range [acct-010, acct-030)
NavigableMap<String, List<IndexEntry>> range =
        index.subMap("acct-010", true, "acct-030", false);

// Ordered traversal, descending
for (var entry : index.descendingMap().entrySet()) {
    System.out.println(entry.getKey() + " -> " + entry.getValue());
}
```

`TreeMap` maintains comparator order and supports range views. Range views reflect the backing map; if the map is updated concurrently, synchronize or use an appropriate snapshot. In a file store, the equivalent structure might be a B+ tree or sorted pages; a `TreeMap` never proves data is durable on disk.

## 9. Composite Keys for Multi-Field Queries

An index can sort across multiple fields, for example:

```sql
ORDER BY customerId ASC, createdAt DESC, invoiceId ASC
```

A composite key must specify per-component order and tie-breakers. Example tuple:

```text
(customerId, createdAtDescending, invoiceId)
```

If only `customerId` is indexed, the application must still sort each customer's invoices by `createdAt`. With a properly ordered composite index, it can scan a single customer's range already sorted by time.

An on-disk composite key needs an unambiguous encoding. Never naively join strings with `|` if a component may contain that character. Use length prefixes, specified escaping, or binary tuples with fixed/variable-length fields.

The composite key comparator must specify null handling, data types, ascending/descending directions, and tie-breakers. If a comparator fails to define a total order, records may shift order between rebuilds.

## 10. String Sorting Rules and Unicode

String sorting is not simple arbitrary byte comparison. Several distinct concepts exist:

- Comparison by Unicode code points/code units.
- Locale-sensitive collation, such as Vietnamese alphabetical order.
- Case-insensitive comparison.
- Unicode normalization prior to comparison.
- Unsigned lexicographic comparison of UTF-8 bytes.

These approaches can yield different orderings. Java's `String.compareTo()` compares strings by UTF-16 code units; it is not linguistic collation. If locale ordering is required, select a specific `Collator` and collation version/rules. Note that `Collator` can depend on JDK/locale data; existing indexes may require rebuilding when collation rules change.

If storing UTF-8 keys in a binary index, never assume byte order matches `String.compareTo()` or locale order. Choose a single comparator, implement it identically in writers and readers, and test Unicode edge cases, Vietnamese diacritics, casing, and combining characters.

## 11. Encoding Numbers to Preserve Byte Order

If an index compares raw bytes directly, numeric encoding must preserve arithmetic order. For fixed-width big-endian unsigned integers, lexicographic byte order matches numeric order. However, for signed integers, two's complement representation does not naturally preserve arithmetic order under unsigned byte comparison.

For signed `long`, one transformation for big-endian byte sorting flips the sign bit before writing:

```java
static long sortableLong(long value) {
    return value ^ Long.MIN_VALUE;
}
```

Then write the transformed value as 8 big-endian bytes and compare bytes using unsigned lexicographic order. Readers invert the transformation by XORing with `Long.MIN_VALUE`. Writers and readers must apply the exact same rule.

For floating-point numbers, IEEE 754 representation has edge cases such as negative numbers, `-0.0`, `+0.0`, NaN, and multiple NaN encodings. Never use raw bits as sortable keys without specifying transformations and special-value rules. When exact ordering is needed, consider integers in smallest units or a tested sortable encoding.

## 12. Duplicate Keys and Non-Unique Indexes

Not every index maps one key to exactly one record. For instance, many orders share the same `customerId`. Several representations exist:

- `key -> list of record pointers`.
- Composite key `(customerId, orderId)`.
- A posting list containing sorted offsets.
- A B+ tree permitting duplicate keys with an internal tie-breaker.

If using `key -> list`, the list needs a stable order, such as ascending sequence. If lists grow large, avoid embedding the entire list in one entry; use posting pages or continuation blocks.

Exact lookups then return either all records matching the key or one record per an explicit rule such as latest revision. Range queries must define ordering within duplicate groups. Never let results depend on arbitrary map insertion order.

## 13. Reading Records Safely by Offset

Indexes commonly store `offset` and `length`. Before reading, verify:

- `offset >= 0` and `length` fits within schema bounds.
- `offset <= fileSize`.
- `length <= fileSize - offset` to avoid overflow.
- Segment ID/generation matches the index entry.
- Record framing and checksum are valid.
- Key and sequence inside the record match the entry.

Full positional read example:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFullyAt(FileChannel channel, ByteBuffer buffer, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("Negative offset");
    }

    long position = offset;
    int zeroReads = 0;
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, position);
        if (count < 0) {
            throw new EOFException("Record is truncated");
        }
        if (count == 0) {
            if (++zeroReads > 16) {
                throw new IOException("Read made no progress");
            }
            Thread.yield();
            continue;
        }
        zeroReads = 0;
        position += count;
    }
}
```

`FileChannel.read(buffer, position)` does not alter the channel's shared position. This helps when multiple readers read different offsets, yet does not provide a consistent snapshot if a writer is mutating the file. Locks, immutable segments, or generations/manifests are still required so readers see a stable version.

## 14. Range Queries on Sparse Indexes

Suppose a sparse index stores the first key and offset of each block. To find lower bound `target`:

1. Binary search the sparse keys.
2. Select the entry with the largest key not exceeding `target`.
3. If `target` is smaller than the first key, start from the first block.
4. Read the block and scan records until reaching a key satisfying the lower bound.
5. Continue into subsequent blocks until exceeding the upper bound.

Example searching `[K120, K175)`:

```text
Sparse keys: K000 -> block 0
             K050 -> block 1
             K100 -> block 2
             K150 -> block 3
             K200 -> block 4

Start at block 2 (K100), scan from K120,
continue through block 3, stop before K175.
```

Approximate cost is (O(\log m + b + k)), where `m` is sparse entry count, `b` is records scanned to reach the lower bound, and `k` is result count. Sparse indexes work well when blocks are relatively uniform in size and data is sorted under the exact comparator.

## 15. Ordered Pagination

For ordered queries, two pagination approaches are common:

### Offset Pagination

Skip the first `offset` records and take the next `limit` records. This is simple to understand, but deep pages can traverse many entries. If data changes between requests, records can be duplicated or skipped because ordinal positions shifted.

### Keyset Pagination

Save the last key of the previous page as a cursor. The next page looks up records greater than the cursor per comparator and takes `limit` records.

Example querying `(createdAt, invoiceId)`:

```text
WHERE (createdAt, invoiceId) > (lastCreatedAt, lastInvoiceId)
ORDER BY createdAt ASC, invoiceId ASC
LIMIT 50
```

Keyset pagination performs better on ordered indexes and is less affected by insertions prior to the cursor. The cursor must contain the entire composite key to handle ties on `createdAt`. If consistent pagination across multiple requests is needed while data mutates, the cursor must also be bound to a snapshot/generation or sequence watermark.

## 16. Ascending and Descending Traversal

Ordered traversal can proceed ascending or descending:

- B+ tree: locate the first/last leaf and follow leaf links in the desired direction.
- Sorted index: read entries front-to-back or back-to-front if layout permits.
- Sparse index: find the starting block and scan blocks ascending; descending requires block entries and offsets to locate the appropriate starting point.

If frequent descending traversals are needed, design bidirectional leaf links or an efficient predecessor lookup. With forward-only links, reverse traversal may require re-reading from the start or maintaining a tree path stack.

Result order should be deterministic. If two records share the same sort key, add a tie-breaker such as primary key or sequence. Otherwise, equal-key records may change relative order across rebuilds and pagination.

## 17. Choosing an Index Structure by Workload

| Workload | Typical Fit | Reason |
|---|---|---|
| Exact lookup, few ranges | Hash index | Fast key lookup without maintaining order |
| Exact + range + ordered traversal | B+ tree or sorted index | One structure serves all three |
| Immutable data segments, batch-built | Sorted index + binary search | Simple to build and read, no random inserts |
| Large segments wanting small index | Sparse index | Stores only representative keys per block |
| Heavy random updates | B+ tree or LSM-style structure | Supports updates and page/block management |
| Many duplicates per key | Posting list or composite key | Explicitly models record groups |
| Multi-field traversal | Composite ordered index | Avoids runtime re-sorting |

No single index fits every workload. Multiple indexes can be maintained if each serves an important query, though every added index increases write cost, storage footprint, compaction work, and recovery complexity.

## 18. Indexes and Data Must Share the Same Generation

Offsets are meaningful only within the segment/generation that produced them. When compaction moves records to new segments, offsets change. An old index may point to a different record or beyond EOF.

An index entry should carry `segmentId` or `generation`. A manifest can publish matching data/index pairs:

```text
CURRENT:
  generation = 12
  data = data-12.seg
  index = index-12.idx
  lastSequence = 9800
```

Readers read the manifest once, open the matching file pair, and stay on the same generation throughout the query. Never read the manifest twice and mix data generation 12 with index generation 13.

Compaction builds new data and index generations, verifies all entries, forces, and publishes the manifest. Delete old generations only when no readers, backups, or recovery need them.

## 19. Synchronizing Indexes and Data on Writes

If the data log is the authoritative source, the typical order is:

1. Append record to the data log.
2. Write complete framing/payload/checksum.
3. Commit and force per durability policy.
4. Update the index delta with the same sequence and offset.
5. Force the index delta or publish an index snapshot.
6. Advance `indexAppliedSequence` after entries are verified.

If a crash occurs after step 3, data is committed while the index may be stale. Startup replays data after the index watermark. If a crash occurs between index delta and checkpoint, the delta can be reapplied; apply operations must be idempotent by sequence/revision.

Never persist an index before data commits if that could make the index point to nonexistent records. If the index is updated early in memory, entries remain pending and invisible to readers until data commits.

## 20. Consistent Reads Under Concurrent Writers

Readers may fetch an index entry while writers append new records or compaction switches generations. Several policies apply:

- **Immutable segments:** writers append only to the active segment; sealed segments do not change.
- **Snapshot/generation pinning:** readers pick a generation at query start and stick to it until finished.
- **Read locks:** readers hold a shared coordination lock while fetching entries and reading records.
- **Optimistic validation:** read generation/version before and after lookup; retry if changed.

With snapshots/manifests, pinning the generation is easiest to reason about: readers read the manifest once and never mix files from another generation. If files may be deleted while open, reference counting/leases or sufficient retention windows are required to protect active readers.

`FileChannel` positional reads let multiple readers read distinct ranges without contending on a shared file position, yet do not replace locks or generation protocols.

## 21. Testing Exact, Range, and Ordered Lookups

Tests should verify both results and boundary conditions:

| Case | Expected Outcome |
|---|---|
| Exact key exists | Returns right record; payload key matches index |
| Exact key missing | Returns not found; does not read an arbitrary offset |
| Duplicate key | Returns full group or record per defined policy |
| Inclusive lower bound | Includes record matching lower bound |
| Exclusive lower bound | Excludes record equal to lower bound |
| Inclusive/exclusive upper bound | Stops accurately at bound |
| Empty range | Returns empty list |
| Unbounded lower/upper range | Handles unbounded queries per API |
| Ascending/descending order | Deterministic order with tie-breaker |
| Unicode and casing | Comparator matches stored index |
| Signed numeric keys | Byte order matches numeric order per encoding |
| Offset past EOF or length overflow | Rejected before reading |
| Index points to wrong key | Reports corruption or falls back per policy |
| Generation mismatch | Never mixes data and index from different generations |
| Pagination during inserts | Cursor/snapshot returns contract-compliant results |
| Compaction | New index points to right records in new generation |

Include differential tests: build a reference dataset in memory, sort with the reference comparator, execute exact/range/ordered queries against the file-backed index, and compare results. For ranges, generate random lower/upper bounds and verify both inclusive and exclusive endpoints.

## 22. Benchmarking Properly

Benchmark each query type separately:

- Exact lookups: hits/misses, uniform random keys, and hot keys.
- Range lookups: narrow/wide spans, small/large result sets.
- Ordered traversal: partial or full index reads.
- Pagination: first page and deep pages.
- Cold cache and warm cache.
- Index update cost during appends/compaction.

Record p50/p95/p99 latencies, pages/blocks read, random I/O counts, bytes read, parsing CPU, cache hit rate, and index maintenance overhead. A hash index may excel at exact lookups yet fail range queries. A B+ tree may trail a hash on a single lookup while performing better overall when ranges and ordered traversals are frequent.

Do not benchmark solely with an index already warm in RAM. For file persistence, the objective is understanding storage accesses and cache behavior when datasets exceed memory.

## 23. Design Checklist

Before implementing an index, confirm:

- Does the workload need exact, range, ordered, or combined queries?
- Are keys unique or are duplicates permitted?
- Are comparator, collation, nulls, and tie-breakers specified?
- Does byte encoding preserve data-type ordering?
- Which inclusive/exclusive bounds do ranges use?
- Do index entries include segment, offset, length, sequence, and generation?
- Do readers check offset/length prior to allocating or reading?
- Are record keys and checksums verified on payload read after lookup?
- Do data and index share the same generation?
- How are stale or ahead indexes detected and recovered?
- Does pagination provide stable cursors and snapshot watermarks when needed?
- Does compaction recompute offsets and publish index and manifest together?
- Are Unicode, duplicates, range boundaries, and crashes tested?
- Are benchmarks run under realistic I/O and production workloads?

Exact-key lookups need a structure mapping keys to record pointers; hash indexes fit well when order is unnecessary. Range queries and ordered traversals require ordered structures such as sorted indexes or B+ trees; sparse indexes save space by locating a block and scanning. Regardless of structure, comparators and encodings must be stable, offsets must bind to generations, and readers must verify the underlying records. When designed alongside write, checkpoint, and compaction protocols, indexes accelerate queries while remaining recoverable if data or index updates are interrupted.
