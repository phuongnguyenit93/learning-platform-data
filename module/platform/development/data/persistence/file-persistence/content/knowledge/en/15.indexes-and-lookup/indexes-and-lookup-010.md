# Trade-Offs Between Index Size, Memory, and File Reads

An index helps an application locate records without sequentially reading the entire data file. In return, the application must store extra metadata, allocate memory for index lookups, and update or rebuild the index when data changes.

A dense index can store offsets for every key, enabling fast lookups and usually requiring a single record read after consulting the index. A sparse index stores only representative keys, saving memory yet forcing an extra slice of data to be scanned to locate the exact record. For datasets larger than RAM, paged indexes such as B-trees bound the number of pages read. Bloom filters can eliminate wasted reads when keys do not exist.

No single index type is best for all workloads. The choice depends on record count, key size, hit/miss ratio, read/write ratio, RAM budget, storage characteristics, and acceptable cost per lookup.

## 1. Why Are Indexes Needed?

Suppose an application stores one million records in a data file. Each record has a key, payload, and length:

~~~text
[data.log]
+----------------+----------------+----------------+----------------+
| record 001     | record 002     | record 003     | ... record N   |
| key + payload  | key + payload  | key + payload  | key + payload  |
+----------------+----------------+----------------+----------------+
~~~

Without an index, finding an arbitrary key requires reading records from the start until finding the key or reaching EOF. Average cost approaches half the records if keys are uniformly distributed; missing keys force reading the entire file.

An index stores hints to jump near the target location:

~~~text
[data.log]                       [index]
record 001                       key-A -> offset 0
record 002                       key-B -> offset 128
record 003                       key-C -> offset 256
...                              ...
record N                         key-Z -> offset 999000
~~~

With an index, the application looks up the key first, retrieves the offset, and reads the matching record using `FileChannel` or positional reads. The index does not need to hold the full payload; it can store solely key, offset, length, record ID, or metadata required to locate the data.

### Indexes Shift the Type of Cost

Without an index:

- Minimal auxiliary metadata and minimal memory for indexing.
- Simpler record writes since no lookup structure needs updating.
- Lookups must read many records, typically sequentially.

With an index:

- Lookups can drastically cut the number of records read.
- Requires RAM or additional page reads to access the index.
- Writes, deletes, compaction, and rebuilds must keep the index consistent with data.
- The index can exceed the data payload size if keys are very long or records are tiny.

An index pays off only if the cost to build, store, and maintain it is lower than the savings from avoided lookup scans.

## 2. Quantities to Weigh

Before choosing an index structure, estimate these quantities:

| Quantity | Meaning | Impact |
|---|---|---|
| N | Number of records or distinct keys | Index scale |
| K | Average key size | RAM and on-disk index size |
| V | Average payload size | Metadata-to-data ratio |
| R | Lookups per time window | Benefit from indexing |
| W | Appends/updates/deletes per window | Index update cost |
| H | Fraction of lookups finding a key (hit rate) | Record reads incurred |
| M | Memory budget allocated to indexes | Choosing dense, sparse, cache, or disk indexes |
| P | Page/block size read from disk | Page count and read amplification |
| C | Active segments or generations | Fan-out and merge overhead |

Beyond raw index bytes, factor in object headers, hash tables, allocators, alignment, cache lines, and garbage collection if the index resides on the Java heap. A serialized entry on disk is often noticeably smaller than an entry represented by multiple Java objects.

### Sequential vs. Random File Reads Have Different Costs

Sequential reads exploit read-ahead and reduce seeks. Random reads may access numerous distinct pages or blocks, especially when the working set exceeds the page cache. Still, if data already sits in the OS page cache, a positional read does not necessarily trigger physical device I/O.

Hence, "number of file reads" should distinguish:

- `read` or positional read calls made by the application.
- Pages/blocks loaded by the filesystem.
- Physical storage device accesses.
- Records parsed after being read.

These metrics relate closely yet are not identical. Benchmarks counting only `FileChannel.read` calls can misrepresent true physical I/O.

## 3. Full Scan: No Auxiliary Index

The simplest approach reads records from the start of the file until finding the key:

~~~java
for (long offset = 0; offset < fileSize; ) {
    StoredRecord record = readRecordAt(channel, offset);

    if (record.key().equals(targetKey)) {
        return record;
    }

    offset = record.nextOffset();
}

return null;
~~~

Complexity in record count is O(N). For variable-length records, the parser must read length prefixes or framing to locate the next record's offset.

Full scans fit when:

- Files are small and fit comfortably in RAM or cache.
- Lookups are infrequent and reads are mostly sequential.
- Data is written continuously and indexing would complicate the write path.
- The application typically batch-processes the whole file rather than seeking single keys.
- Latency scaling linearly with file size is acceptable.

Never assume a full scan is always slow. One sequential read of a few megabytes can be cheaper than building, loading, and maintaining a large index when lookups are rare. For scan-heavy workloads, indexes may offer zero benefit.

### Simple Cost Example

Suppose there are 1,000,000 records and every lookup scans sequentially from the start. If keys are uniformly distributed and records always exist, average records inspected is roughly 500,000. For missing keys, all 1,000,000 records must be checked.

If the application runs only a handful of lookups per day, this cost may be fine. If it runs thousands of lookups per second, an index cuts parsing CPU and I/O dramatically.

## 4. Dense Index: Storing Offsets for Every Key

A dense index stores one entry for every queryable key. A basic entry contains key and offset; for variable-length records, length can be stored too to avoid reading headers twice.

~~~text
[data.log]                     [dense-index]
record A @ 0                   A -> (offset=0, length=120)
record B @ 120                 B -> (offset=120, length=80)
record C @ 200                 C -> (offset=200, length=300)
record D @ 500                 D -> (offset=500, length=96)
...
~~~

If the index sits in a `HashMap`, average lookup is near O(1) in key count; in a sorted array, binary search takes O(log N). Once the entry is found, the application reads the record at the offset.

~~~java
import java.util.Map;

record IndexEntry(long offset, int length) {}

final class DenseIndex {
    private final Map<String, IndexEntry> entries;

    DenseIndex(Map<String, IndexEntry> source) {
        entries = Map.copyOf(source);
    }

    IndexEntry find(String key) {
        return entries.get(key);
    }
}
~~~

This example illustrates API structure; actual memory footprint of `Map` depends on implementation, key representation, and JVM. `Map.copyOf` makes collections unmodifiable to callers, yet does not make a massive map free.

### Advantages and Costs

- Fast key lookups in RAM.
- Each key can point directly to the record's offset.
- Easy to model unique keys or multiple offsets for duplicate keys.
- Requires O(N) entries.
- Long keys can make the index larger than payload data.
- Startup may be slow if rebuilding or loading the entire index.
- Every record update requires updating the corresponding index entry.

Dense indexes fit when key counts fit within the RAM budget, lookups are frequent, and low latency is critical. At hundreds of millions of keys or with long keys, dense indexes consume heavy heap, pressure GC, and lengthen startup.

### Hash Index vs. Sorted Index

Dense indexes can be organized in multiple ways:

| Structure | Lookup | Strengths | Limits |
|---|---|---|---|
| `HashMap` | O(1) average | Fast equality lookups | RAM overhead; no ordered range scans |
| Sorted array | O(log N) | More compact than object maps, supports range scans | Mid-array inserts/deletes are costly |
| `TreeMap` | O(log N) | Ordered, supports range queries | Many node objects and pointers |
| Serialized hash table | Near O(1) average | Persists index on disk | Requires handling resizing, collisions, and crash updates |

## 5. Sparse Index: Storing One Anchor Per Record Group

A sparse index stores only representative keys instead of every key. A common approach stores the first key of each block alongside that block's offset:

~~~text
[data.log]
A B C D E F G H I J K L M N O P Q R S T

[sparse index, stride = 4]
A -> offset(A)
E -> offset(E)
I -> offset(I)
M -> offset(M)
Q -> offset(Q)
~~~

To find key `N`, the application locates the largest anchor not exceeding `N`. The closest anchor is `M`; from `M`'s offset, the reader scans subsequent records sequentially until finding `N` or encountering a key greater than `N`.

With `N` records and stride `k`:

- Index entry count is roughly `N/k`.
- Finding the anchor via binary search takes O(log(N/k)).
- Then at most about `k` records are read sequentially if data and index align by block.
- Index memory shrinks by roughly a factor of `k` relative to a dense index with the same entry layout.
- Lookup cost increases due to intra-block scanning.

### Example Sparse Index Structure

~~~java
import java.util.List;
import java.util.Objects;

record SparseEntry(String firstKey, long offset) {
    SparseEntry {
        Objects.requireNonNull(firstKey, "firstKey");
        if (offset < 0) {
            throw new IllegalArgumentException("offset cannot be negative");
        }
    }
}

final class SparseIndex {
    private final List<SparseEntry> anchors;
    private final int stride;

    SparseIndex(List<SparseEntry> anchors, int stride) {
        if (stride < 1) {
            throw new IllegalArgumentException("stride must be greater than 0");
        }
        this.anchors = List.copyOf(anchors);
        for (int i = 1; i < this.anchors.size(); i++) {
            SparseEntry previous = this.anchors.get(i - 1);
            SparseEntry current = this.anchors.get(i);
            if (previous.firstKey().compareTo(current.firstKey()) >= 0
                    || previous.offset() >= current.offset()) {
                throw new IllegalArgumentException(
                    "anchors must increase by key and offset"
                );
            }
        }
        this.stride = stride;
    }

    int stride() {
        return stride;
    }

    SparseEntry floorAnchor(String key) {
        int low = 0;
        int high = anchors.size() - 1;
        int result = -1;

        while (low <= high) {
            int middle = (low + high) >>> 1;
            int comparison =
                anchors.get(middle).firstKey().compareTo(key);

            if (comparison <= 0) {
                result = middle;
                low = middle + 1;
            } else {
                high = middle - 1;
            }
        }

        return result < 0 ? null : anchors.get(result);
    }
}
~~~

Lookup using the anchor followed by an intra-block scan:

~~~java
static StoredRecord findWithSparseIndex(
        FileChannel data,
        SparseIndex index,
        String targetKey) throws IOException {

    SparseEntry anchor = index.floorAnchor(targetKey);
    if (anchor == null) {
        return null;
    }

    long offset = anchor.offset();

    for (int scanned = 0; scanned < index.stride(); scanned++) {
        StoredRecord record = readRecordAt(data, offset);

        int comparison = record.key().compareTo(targetKey);

        if (comparison == 0) {
            return record;
        }

        if (comparison > 0) {
            return null;
        }

        offset = record.nextOffset();
    }

    return null;
}
~~~

`StoredRecord` and `readRecordAt` are types and parser methods for the specific record format. The parser must verify length, checksum, and record boundaries before returning `nextOffset`.

The first anchor must point to the first record in the indexed range. Anchors must be ordered under the exact same comparator and collation used to sort the data file; if key normalization differs, binary search can choose the wrong block.

This snippet assumes records are sorted under the same order as the index, keys are unique, and anchors are placed exactly every `stride` records. If duplicate keys exist, define rules for locating the first/last record and place anchors so duplicates spanning block boundaries are not skipped.

### Choosing a Stride

Small stride:

- More index entries.
- Fewer records scanned after locating the anchor.
- Higher RAM and index size.

Large stride:

- Smaller index.
- Lookups may read more records.
- Can raise read counts and parsing CPU.

Do not pick a stride based solely on record count. If record sizes vary widely, scanning 100 records could read hundreds of bytes or many megabytes. Anchors can be placed by byte interval or page boundary instead of record count.

## 6. Estimating Index Size and Memory Budget

Suppose each dense index entry requires:

- Key: `K` bytes.
- Offset: 8 bytes if using `long`.
- Record length: 4 bytes.
- Other metadata: `M` bytes.

Approximate serialized size:

\[
S_{dense} \approx N \times (K + 8 + 4 + M)
\]

A sparse index with stride `k` has approximate size:

\[
S_{sparse} \approx \frac{N}{k} \times (K + 8 + 4 + M)
\]

This estimates serialized bytes only. When using `HashMap` on the Java heap, each entry adds object headers, nodes, references, bucket arrays, padding/alignment, and `String` objects. Real memory cost can be substantially higher. Measure with JOL, a profiler, or heap dumps on the target JDK and actual structure instead of applying one constant across all JVMs.

### Estimation Example

Assume:

- 10 million keys.
- Average UTF-8 key of 24 bytes.
- 8-byte offset.
- 4-byte length.
- Ignoring other metadata for a lower-bound estimate.

A serialized dense index requires roughly:

\[
10{,}000{,}000 \times (24 + 8 + 4)
= 360{,}000{,}000 \text{ bytes}
\]

That is roughly 343 MiB (where 1 MiB = 1,048,576 bytes), excluding hash table or heap object overhead.

With a sparse index at stride 100, entry count drops to around 100,000 and key/offset/length storage estimates around 3.6 MB, though lookups must scan up to roughly 100 records per block.

### Heap, Off-Heap, and Memory Mapping

| Index Storage | Advantages | Costs/Limits |
|---|---|---|
| Java heap (`HashMap`/`TreeMap`) | Convenient API, direct lookup, easy updates | Object overhead, GC, and heap pressure |
| Primitive arrays | Compact, good locality, few objects | Must manage binary search and updates manually |
| Off-heap buffers | Reduces heap pressure, compact layouts possible | More complex lifecycle, bounds, and encoding |
| Memory-mapped files | Page access by offset without reading full index into heap | Depends on page cache, page faults, mapping limits, and mapping lifecycle |
| On-disk paged index | Size can exceed RAM | Lookups incur multiple page reads; needs caching and page management |

Memory mapping does not make an index free in RAM. Accessed pages still consume page cache or resident memory; large mappings can trigger page faults and compete with data files for memory. Never adopt mapping merely because an index is large; measure the working set and actual access patterns.

### 32-Bit or 64-Bit Offsets?

A 32-bit offset addresses only a limited byte range. If files can exceed 2 GiB, use `long` offsets to prevent overflow. Serialized 64-bit offsets add 4 bytes over 32-bit, yet stay safe for large files.

If the system guarantees every segment stays small, 32-bit offsets relative to a segment can be paired with a separate segment ID. This trims bytes per entry while requiring lookups to resolve both segment ID and offset.

## 7. Bloom Filters: Avoiding Reads When Keys Are Definitely Absent

A Bloom filter is a probabilistic structure answering "could this key exist?". It yields two outcomes:

- **Definitely absent:** the key is guaranteed not in the inserted set; reading the data file can be skipped.
- **Possibly present:** the key may exist; the index or record must still be read to verify.

Bloom filters have zero false negatives when built and queried with the exact same hash scheme, though they have false positives. Thus they do not replace exact indexes.

Example with immutable log segments:

~~~text
lookup(key)
   |
   v
Bloom filter
   | definitely absent
   +--------------------> return not found
   |
   | possibly present
   v
Dense/sparse index
   |
   v
Read record and verify key
~~~

Bloom filters shine when lookup misses are frequent, such as probing older log segments for a key. If nearly all queried keys exist, filters add CPU and RAM while saving little I/O.

### Estimating Bloom Filter Size

For `n` elements and target false-positive probability `p`, near-optimal bit count is:

\[
m = -\frac{n \ln p}{(\ln 2)^2}
\]

Near-optimal hash function count is:

\[
k = \frac{m}{n}\ln 2
\]

For instance, 1 million keys at roughly 1% false-positive rate require about 9.6 bits per key, or roughly 1.2 MB and 7 hash probes per lookup. This is a theoretical estimate; implementations must account for hash quality, alignment, and persistence format.

Bloom filters are typically built per immutable segment. When creating a new segment, build its filter from its keys. When compaction merges segments, build a new filter matching the post-compaction dataset. Never reuse an old filter after the key set mutates in ways that could introduce false negatives.

## 8. Paged Indexes and B-Trees When Indexes Exceed RAM

When an index cannot reside completely on the heap, store it as pages on disk. A B-tree or B+ tree holds separator keys and child page pointers. Descending the tree reads a page at each level; upper-level pages usually stay cached due to frequent access.

~~~text
                  [root page]
                 /           \
          [internal A]      [internal B]
           /      \           /      \
       [leaf]   [leaf]     [leaf]   [leaf]
          |        |          |        |
       data      data       data      data
~~~

If each page has fan-out `B` and the tree holds `N` keys, depth is roughly `O(log_B N)`. With large fan-out, a tree locates keys in far fewer page reads than a pure binary tree.

B+ trees normally keep all keys and record pointers in leaves, while internal pages hold separators and child pointers. Leaves can be linked to support ordered range scans.

### Trade-Offs

- Must read pages from disk on cache misses.
- Requires a page cache and eviction policy.
- Inserts can trigger page splits; deletes can trigger merges or rebalancing.
- In-place page updates require crash handling and write ordering.
- Page size, fill factor, and key size affect fan-out.
- Long keys fit fewer entries per page, making the tree deeper.

To update a B-tree safely, use a write-ahead log (WAL), copy-on-write pages, or a journal mechanism. Never overwrite index pages assuming a single write is atomic. The index must remain recoverable if a crash happens mid-update across nodes, separators, and pointers.

### Caching Upper Levels

Root and internal pages are read on every lookup. Keeping these pages in RAM cuts disk accesses per lookup. Caches are solely speedups; they must know how to verify versions and reload pages when indexes are replaced or compaction creates a new generation.

With B+ trees, range scans are usually more efficient than hash indexes because leaves hold keys in order and iterate contiguously. For pure equality-lookup workloads, hash indexes can take fewer steps, though hashes do not natively support range queries.

## 9. Multiple Segments and Fan-Out Costs

In append-only systems, data may span multiple immutable segments, each with its own index:

~~~text
store/
├── segment-0001.data
├── segment-0001.index
├── segment-0002.data
├── segment-0002.index
├── segment-0003.data
└── segment-0003.index
~~~

On key lookup, the application may have to check multiple segments because a key might reside in an older segment. With `S` segments, lookup cost depends on how many segments must be inspected and each segment's index type.

Ways to reduce fan-out:

- Keep `minKey`/`maxKey` metadata to prune segments that cannot hold the key.
- Use per-segment Bloom filters to eliminate misses.
- Maintain sparse or dense indexes for remaining segments.
- Use a manifest tracking segment order, generation, and status.
- Compact periodically to merge many small segments into fewer larger ones.

Compaction reduces segment checks yet must read large volumes of data, write new segments, and rebuild indexes. This causes write amplification: a single record may be rewritten multiple times across merges.

### Multi-Segment Lookup

For each candidate segment, inspect in order:

1. Check `min`/`max` key bounds.
2. If within range, check the Bloom filter if present.
3. If the filter returns definitely absent, skip the segment.
4. If possibly present, consult the sparse/dense/page index.
5. Read the record and verify key and version.
6. Apply precedence or tombstone rules if the key appears in multiple segments.

With logs supporting updates/deletes, the latest record for a key may sit in a newer segment. When multiple versions exist, lookups must select the winner by defined sequence or timestamp rather than taking the first match arbitrarily.

## 10. Keeping Indexes Consistent with Data Files

An index is useful only when offsets point to the exact record in the exact generation. When data files change, indexes can become stale or dangling.

### Write Ordering

An append workflow might do:

1. Write the record to the data log.
2. Force the record per durability policy.
3. Update the index or write an index delta.
4. Force the index delta or corresponding WAL.
5. Publish the new index version to readers.

If a crash occurs after step 2 but before step 3, data holds the record while the index lacks the entry. Recovery can rebuild or replay deltas to catch up. If the index publishes before the record is durable, readers can follow offsets to records that vanish after a crash.

### Versions and Generations

Bind indexes to a generation or segment ID:

~~~text
manifest:
  generation = 42
  dataFile = segment-0042.data
  indexFile = segment-0042.index
  recordCount = 120000
  checksum = ...
~~~

When readers open an index, they must verify index and data share the same generation. Never pair a generation 41 index with generation 42 data merely because filenames or record counts look similar.

When compaction produces a new data file, old offsets become invalid. Build a new index from the new file's offsets and publish a new manifest. Readers holding an old generation can continue reading it within the allowed retention/lease window.

### Rebuilding Indexes

If an index is derived from a log, rebuilding scans the data file and writes key-offset entries. Rebuilding takes O(N) time and reads the entire file sequentially, yet simplifies correctness.

Metadata helping detect when an index needs rebuilding:

- Data generation or segment ID.
- Record count or last sequence.
- Data file size when the index completed.
- Index header or manifest checksum.
- Schema version and comparator used to sort keys.

Never rely solely on file modification timestamps to determine index freshness; timestamps can have coarse resolution or shift during copy/restore.

## 11. Cost Model for Choosing an Index

Lookup latency can be approximated as:

\[
T_{lookup} = T_{index} + T_{data} + T_{decode}
\]

Where:

- `T_index` is the time to locate the entry in the index, covering CPU, RAM access, and page reads.
- `T_data` is the time to read the record from the data file.
- `T_decode` is the time to parse and verify the record.

Approximate comparison by structure:

| Structure | Index RAM | Lookup Steps | Data Reads After Lookup |
|---|---:|---|---|
| Full scan | Near 0 | O(N) record scan | Record already read during scan |
| Dense `HashMap` | O(N) | Near O(1) average | Usually 1 record read |
| Dense sorted array | O(N) | O(log N) | Usually 1 record read |
| Sparse index stride `k` | O(N/k) | O(log(N/k)) + block scan | Up to roughly `k` records |
| On-disk B-tree/B+ tree | Page cache + O(N) on disk | O(log_B N) page lookups | Usually 1 data record/page read |
| Bloom + sparse/dense | O(N) filter bits + index | Filter first, then index if possibly present | Misses may do zero data reads |

This is a directional model, not a substitute for benchmarking. Actual reads also depend on page cache, page size, record layout, locality, filesystem, batching, and segment counts.

### Balancing Memory and Read Amplification

Read amplification is the amount of data read relative to the payload the caller actually needs. An overly large sparse stride saves RAM while forcing each lookup to scan many unrelated records. A dense index minimizes read amplification while consuming more memory and lengthening rebuilds.

Write amplification is the amount of data written relative to the application's logical change. B-tree page splits, index rewrites, compaction, and rebuilds all raise write amplification.

When optimizing, evaluate both sides:

- Reducing read amplification can increase RAM or write amplification.
- Reducing RAM can increase scans and random reads.
- Reducing write amplification can keep old indexes around longer and force lookups across more segments.
- Larger caches reduce physical I/O yet take RAM away from application heap or OS page cache.

## 12. Selecting a Structure by Workload

| Workload | Starting Choice | Reason |
|---|---|---|
| Small files, rare lookups | Full scan | Avoids index overhead |
| Frequent equality lookups, keys fit in RAM | Dense `HashMap` | Fast lookups |
| Ordered keys needing range scans | Sorted index or B+ tree | Supports interval queries |
| Dataset larger than RAM, sorted records | Sparse index | Cuts RAM, scans small blocks |
| Large dataset needing steady random lookups | B-tree/B+ tree | Paged index |
| Many lookup misses across many segments | Bloom filter + per-segment index | Skips segments guaranteed absent |
| Heavy appends, rare key reads | Sparse or batched index deltas | Lowers per-record update cost |
| Immutable segments, periodic compaction | Per-segment indexes | Easy to build and swap generations |

### Decision Process

1. Measure record counts, key sizes, and payload sizes.
2. Determine hit/miss ratios, lookups/second, and range query needs.
3. Establish the actual RAM budget for indexing.
4. Measure full scan cost as a baseline.
5. Test dense indexes or sparse indexes across multiple strides.
6. If the index exceeds RAM, evaluate paged indexes or memory-mapped layouts.
7. With multiple segments and high miss rates, test Bloom filters.
8. Re-measure after compaction, restarts, and cold caches.
9. Choose the structure meeting latency and throughput targets within memory and update budgets.

## 13. Benchmarking and Metrics to Monitor

Index benchmarks must mirror real access patterns. A test repeating the same key measures cache hits rather than production workloads.

Measure:

- Lookup hits and misses separately.
- Uniform key distributions and skewed distributions (hot keys).
- Random lookups and range scans.
- Warm caches and cold caches.
- p50, p95, and p99 latencies.
- Records/pages read per lookup.
- Bytes read from data and index files.
- CPU time spent hashing, binary searching, and decoding.
- Heap used, off-heap memory, GC pauses, and page cache pressure.
- Startup and index rebuild durations.
- Write throughput, compaction duration, and write amplification.
- Index size after sustained updates.

Use datasets larger than cache when measuring out-of-memory behavior. Run multiple iterations, warm up the JVM, separate index build time from lookup time, and avoid running benchmarks alongside unrelated I/O tasks.

To accurately compare Java implementations, use JMH for CPU/heap costs and a dedicated integration benchmark for filesystem behavior. Never extrapolate disk latencies from pure in-heap JMH results.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Building dense indexes for every file despite rare lookups | Wastes RAM and startup time | Measure full scan baseline first |
| Using an oversized sparse stride | Lookups scan too many records | Test multiple strides and measure read amplification |
| Storing offsets as `int` for large files | Offset overflow, wrong record reads | Use `long` or segment-relative offsets with size caps |
| Using `HashMap` when range queries are needed | No key ordering | Use sorted indexes or B+ trees |
| Measuring only hits, ignoring misses | Overlooks cost of missing-key searches | Benchmark both hits and misses |
| Treating Bloom filter as an exact index | False positives return wrong lookups if unverified | Use filters to skip misses, then consult exact index |
| Retaining old indexes after compaction | Stale offsets point to wrong data | Rebuild index for the new generation |
| Publishing index before data is durable | Entries point to nonexistent records | Define write ordering and recovery |
| Counting `read` calls without bytes/pages | Misunderstands physical I/O | Measure page faults, bytes, and cache behavior |
| Not bounding payload/record lengths during scans | Corrupt headers trigger huge allocations | Validate lengths prior to allocating |
| Using `String`/objects per entry at massive scale | High heap overhead and GC | Consider primitive arrays or serialized pages |

## 15. Key Takeaways

- An index is auxiliary metadata that reduces records or pages read.
- Full scans fit small files or infrequent lookups.
- Dense indexes are fast yet require O(N) entries and can consume heavy RAM.
- Sparse indexes shrink size roughly by stride yet incur intra-block scans.
- Hash indexes fit equality lookups; sorted indexes and B+ trees fit range queries.
- Bloom filters only prove absence for some keys; "possibly present" always requires verification.
- Indexes exceeding RAM need paged layouts, caches, or measured memory mapping.
- Use `long` offsets for files that can exceed 32-bit bounds.
- Offsets must bind to segment/generation; compaction invalidates old offsets.
- Data and indexes require consistent write ordering, versioning, and recovery.
- Evaluate read amplification, write amplification, heap overhead, and startup rebuild cost together.
- Benchmark hits/misses, warm/cold caches, p95/p99, bytes/pages read, and update overhead.

## Self-Check Exercises

1. Why can a full scan be a sensible choice for small files with infrequent lookups?
2. What does a dense index store, and why does it need O(N) entries?
3. How does a sparse index with stride `k` shrink index size while raising lookup cost?
4. Why is `HashMap` unsuitable when key-ordered range queries are needed?
5. When does a B+ tree fit better than an in-heap dense index?
6. How do false positives and false negatives differ in a Bloom filter?
7. Why are Bloom filters useful when lookup misses span many segments?
8. Why can 32-bit offsets cause failures on large files?
9. How does compaction affect offsets and indexes?
10. Why do indexes need generation IDs or manifests?
11. What do read amplification and write amplification measure?
12. Which metrics should be measured to pick a sparse index stride?
13. Why is the number of `read` calls not equivalent to physical device accesses?
14. When does memory mapping help, and when does it create page cache pressure?
15. Why must benchmarks test hits, misses, warm caches, and cold caches?

When choosing an index, start from query patterns and memory constraints. From there, choose how much metadata to store, how many records lookups can tolerate scanning, and how to keep the index synchronized with data generations on disk.
