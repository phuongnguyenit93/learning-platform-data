# SSTable, Block Index, and Key Filters

When data is larger than RAM, a random read from an SSD or disk can be far more expensive than many CPU comparisons. External-memory data structures must therefore reduce I/O counts, group many records into blocks, and avoid reading blocks when it can be concluded that a key does not exist. An **SSTable (Sorted String Table)** is an immutable data file containing sorted records; a block index helps locate the region containing a key, and a **Bloom filter** quickly eliminates files guaranteed not to contain that key.

An SSTable is typically built by sorting data in memory and writing it out as consecutive blocks. Each block contains multiple records, a sparse index maps a representative key to a block location, and a Bloom filter answers "definitely absent" or "possibly present." When multiple SSTables coexist in an LSM-tree, version ordering, tombstones, and compaction determine how the latest value is found.

This lesson belongs to the **External-Memory Data** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in data structures through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/space complexity to choose the right structure. This lesson focuses on **SSTable, block index, and key filters**, covering file layout, read/write paths, sparse indexes, Bloom filters, range scans, and compaction.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why external-memory data requires optimizing I/O counts.
2. Describe an SSTable as an immutable file containing sorted records.
3. Distinguish between data blocks, block indexes, filter blocks, and footers.
4. Locate candidate blocks using a sparse index.
5. Explain Bloom filters and distinguish false positives from false negatives.
6. Calculate the optimal number of bits and hash functions for a Bloom filter.
7. Describe the point-lookup read path across multiple SSTables.
8. Understand tombstones and rules for selecting the newest version.
9. Perform range scans across one or multiple SSTables.
10. Explain compaction and its impact on I/O, storage space, and write amplification.
11. Implement a small SSTable model with a block index and Bloom filter in Python.
12. Choose block size, filter false-positive rate, and cache policy based on workload.

## 2. Why Are External-Memory Data Structures Needed?

If all data fits in RAM, accessing an element is simply a memory operation. When data sits on an SSD or disk, the program must read a block from the storage device. A single random I/O has much higher latency than comparing keys in RAM.

The goals of external-memory structures are:

- Read many records in a single I/O by packing them into blocks.
- Keep the index small enough to fit in RAM.
- Avoid provably unnecessary I/O using filters.
- Write data in large sequential regions to utilize device bandwidth.
- Maintain ordered search and scan capabilities.

A good design optimizes the number of blocks read, not merely the number of CPU comparisons.

## 3. What Is an SSTable?

An **SSTable** is an immutable data file in which records are sorted by key. An SSTable is usually created by flushing a sorted memtable to disk. Once finalized, the file is not modified in place; subsequent updates create new data in a memtable or another SSTable.

Example:

```text
SSTable A
apple  -> 12
berry  ->  8
cherry -> 17
grape  ->  4
orange ->  9
```

Because keys are ordered, we can use binary search on the index, locate blocks covering a key range, or sequentially scan records within a range.

SSTables are typically components of an **LSM-tree (Log-Structured Merge-tree)**. An LSM-tree buffers writes in RAM, flushes them into immutable SSTable files, and periodically merges files to control version counts and read costs.

## 4. What Parts Does an SSTable Usually Contain?

A common logical layout:

```text
+--------------------------------------------------+
| Header: format version, comparator, properties  |
+--------------------------------------------------+
| Data block 0                                     |
+--------------------------------------------------+
| Data block 1                                     |
+--------------------------------------------------+
| Data block 2                                     |
+--------------------------------------------------+
| ...                                              |
+--------------------------------------------------+
| Index block: separator key -> block handle      |
+--------------------------------------------------+
| Filter block: Bloom filter(s)                   |
+--------------------------------------------------+
| Metaindex / properties                           |
+--------------------------------------------------+
| Footer: offsets, lengths, checksum, magic       |
+--------------------------------------------------+
```

Main components:

- **Data blocks:** hold sorted key-value records.
- **Block index:** points to the block that may contain a key or key range.
- **Filter block:** stores Bloom filter(s) or partitioned filters.
- **Metaindex/properties:** stores metadata such as entry count, comparator, min/max key, and statistics.
- **Footer:** holds offsets and lengths of metadata blocks along with format identification information.

This is a conceptual layout. Actual formats vary across RocksDB, LevelDB, and other storage engines; checksums, compression types, and block trailers may be arranged in their own ways.

## 5. Data Blocks and Block Size

A data block packs many consecutive records in key order. When a block reaches its target size threshold, the writer finishes the current block and starts a new one.

Example:

```text
Block 0: apple, apricot, avocado
Block 1: banana, berry, blueberry
Block 2: cherry, coconut, cranberry
Block 3: grape, kiwi, orange
```

Block size is a design parameter. Large blocks:

- Reduce the number of entries in the index.
- Can improve compression ratio.
- Scan ranges more efficiently because each I/O carries more data.
- However, point lookups may read many unnecessary bytes.

Small blocks:

- Reduce wasted bytes read when looking up a single key.
- Increase the number of index entries and I/O count during long scans.
- Can increase metadata and per-block overhead.

Systems typically pick blocks from a few KiB to tens of KiB depending on device, compression, and workload; there is no single size optimal for every case.

## 6. Sparse Block Index

There is no need to store an index entry for every record. A **sparse index** stores a representative key for each block—usually the first key or a separator key—along with a block handle (offset and length).

Example:

```text
Index in RAM:
apple  -> block 0, offset 0
banana -> block 1, offset 4096
cherry -> block 2, offset 8192
grape  -> block 3, offset 12288
```

When searching for key `blueberry`, we find the largest entry whose separator key does not exceed `blueberry`. That entry points to block 1. Then we read the block and search for the exact key inside it.

If each block averages b records and the SSTable has N records, the index has roughly N/b entries instead of N entries. The index is much smaller and can usually be kept in RAM.

## 7. Finding a Block via Binary Search

Suppose the index stores the first key of each block in ascending order. Given query key q:

1. Find position i = upper_bound(first_keys, q) - 1.
2. If i is negative, q is smaller than the first key; definitely absent.
3. Read block i.
4. Search for exact q inside the block via scan or binary search if the block has an internal index.

Pseudocode:

```text
FIND_BLOCK(q):
    i = upper_bound(index.first_keys, q) - 1
    if i < 0:
        return NOT_FOUND
    return index.block_handle[i]
```

If the index is already in RAM, finding the block takes O(log(N/b)) CPU comparisons and zero I/O for the index. Afterward, usually one data-block I/O is needed to inspect the key.

In real formats, a separator key may be the largest key of the preceding block or a shortened key lying between two blocks. What matters is that the separator rule guarantees no block that could contain q is skipped.

## 8. Point Lookup in a Single SSTable

Read path for a key in a single SSTable:

```text
query key
    |
    v
Bloom filter?
  /       \
NO       MAYBE
 |          |
ABSENT      v
       Sparse index
            |
            v
         Data block
            |
            v
      Exact key search
            |
       value / absent
```

The Bloom filter is checked first to avoid reading a block when the key definitely does not exist. If the filter returns MAYBE, the sparse index identifies the candidate block. Finally, the data block is read and checked for the exact key.

A Bloom filter does not replace the index: the filter does not tell you where the key is located. Nor does the index replace the filter: the index can still direct you to read a block even when the key does not exist in the file.

## 9. What Is a Bloom Filter?

A **Bloom filter** is a probabilistic data structure used for membership testing. Given a key q, it answers:

- **Definitely absent:** the key was definitely never added to the filter.
- **Possibly present:** the key may have been added; real data must be checked.

A Bloom filter can return false positives: reporting MAYBE for a nonexistent key. When built and queried properly, it never returns false negatives: a key that was added must report MAYBE.

A Bloom filter does not store original keys and cannot enumerate keys. It uses only a bit array and several hash functions.

## 10. How a Bloom Filter Works

Suppose the bit array has m bits, initially all 0. We use k hash functions:

\[
h_1(x),h_2(x),\ldots,h_k(x)
\]

Each hash returns a position in [0, m). When adding key x, set all bits at those positions to 1.

When checking q:

1. Compute the same k hash positions.
2. If at least one bit is 0, q was definitely not added.
3. If all bits are 1, q may have been added.

```text
Add(key):
  hash positions -> 2, 5, 9
  bit[2] = bit[5] = bit[9] = 1

Check(query):
  positions -> 2, 5, 9
  all bits are 1 -> MAYBE

Check(other):
  positions -> 2, 4, 9
  bit[4] is 0 -> DEFINITELY ABSENT
```

Multiple keys can share a bit. Therefore, all bits being 1 does not prove the key was added; other keys may have set those bits.

## 11. False Positives and False Negatives

| Filter result | Key actually present | Meaning |
|---|---|---|
| MAYBE | Yes | True positive |
| ABSENT | No | True negative |
| MAYBE | No | False positive |
| ABSENT | Yes | False negative, must not occur in a valid filter |

A false positive only causes one extra index/data block lookup. It does not corrupt the returned value because the SSTable still checks for the exact key.

A false negative is far more dangerous: the system could skip an SSTable holding the newest version and return stale data. Thus, the filter must be built from the right key set, serialized/deserialized consistently, checksummed, and tied to the right SSTable or partition.

## 12. False-Positive Probability

With n added keys, m bits, and k independent hash functions, the probability a specific bit remains 0 after adding n keys is approximately:

\[
\left(1-\frac{1}{m}\right)^{kn}
\approx e^{-kn/m}.
\]

The approximate false-positive probability is:

\[
p\approx\left(1-e^{-kn/m}\right)^k.
\]

When choosing optimal k:

\[
k\approx\frac{m}{n}\ln 2.
\]

The optimal number of bits for a target false-positive probability p:

\[
m\approx-\frac{n\ln p}{(\ln 2)^2}.
\]

This is an approximate model assuming well-distributed hashes. Real implementations may use double hashing to generate k positions from two base hashes instead of invoking k independent hash functions.

## 13. Bloom Filter Sizing Example

Suppose an SSTable has n=1,000,000 keys and targets a false-positive rate p=1%:

\[
m\approx-\frac{10^6\ln(0.01)}{(\ln2)^2}
\approx9{,}585{,}058\text{ bits}.
\]

That is roughly 1.20 MB in decimal units, excluding headers and metadata. Optimal hash count:

\[
k\approx\frac{m}{n}\ln2\approx6.64,
\]

so k=7 can be chosen.

Lower false-positive rates require more bits per key. In exchange, larger filters consume more RAM/cache and spend more time hashing.

## 14. Choosing False-Positive Rate by Workload

Bloom filters are especially useful when there are many failed point lookups—for example, checking whether a key exists across many SSTables.

- If the workload has many misses, a good filter avoids many random I/Os.
- If most lookups hit, filters save less I/O because the system still has to read the data.
- If RAM is constrained, overly large filters can evict block indexes or block cache entries from memory.
- If storage latency is high, reducing false positives can be worth the RAM cost.

Do not pick p solely from a default number. Measure hit/miss ratio, SSTables checked per lookup, I/O cost, and RAM allocated to filters.

## 15. Bloom Filters Do Not Support Direct Deletion

A standard Bloom filter only flips bits from 0 to 1. When deleting a key, its bits cannot be cleared because they may be shared with other keys. Clearing bits would introduce false negatives.

Options:

- For immutable SSTables, do not delete individual keys from the filter; build a new filter when creating a new SSTable.
- Use a Counting Bloom filter if dynamic deletion is needed; each slot stores a counter instead of a single bit, at higher memory cost and requiring overflow protection.
- Use a Cuckoo filter or another approximate membership structure if the workload needs insert/delete.

In an LSM-tree, deletions are usually written as tombstones in the new memtable/SSTable. An older SSTable's Bloom filter continues to reflect the physical keys present in that old file until compaction removes them.

## 16. Multiple SSTables in an LSM-Tree

A key may appear in multiple SSTables because data is written repeatedly over time. The system must find the newest version:

```text
Memtable (newest)
      |
      v
L0 SSTable A (newer)
L0 SSTable B
      |
      v
L1 SSTable C
L1 SSTable D
      |
      v
Older levels
```

The read path usually checks the active memtable first, then immutable memtables and SSTables in an order likely to hold the newest version. Bloom filters help skip SSTables guaranteed not to contain the key.

In L0, files can have overlapping key ranges, so a lookup may need to check several files. In levels organized without overlap, key ranges narrow candidates to at most one SSTable per level.

## 17. Internal Keys and Version Ordering

Storage engines typically do not store user keys alone. They store an **internal key** comprising the user key, sequence number, and record type:

```text
internal_key = (user_key, sequence_number, value_type)

Example:
("account:7", 105, VALUE)
("account:7",  98, VALUE)
("account:7",  91, DELETION)
```

For the same user key, a higher sequence number is a newer version. Comparators usually sort user keys ascending and sequence numbers descending so newer versions appear first within a key group.

Bloom filters may be constructed over user keys or internal keys depending on design. If a filter uses user keys, it fits the question "does this file hold any version of this key?" If it uses internal keys, filter construction and query rules must match the comparator exactly.

## 18. Tombstones and Key Deletion

In an LSM-tree, deletion is usually represented by a tombstone instead of modifying/removing records in older files:

```text
Newer SSTable:
("user:42", seq=120, DELETION)

Older SSTable:
("user:42", seq=105, VALUE, "Lan")
```

When reading `user:42`, the tombstone with the newer sequence wins over the old value. The system must stop looking for older values and return "not found."

A tombstone cannot be dropped immediately when compacting two files if an even older SSTable in another level still contains the value. A tombstone can only be purged once the system proves no older record could resurrect the key, and any snapshots/transactions needing that history are already safe.

## 19. Compaction

**Compaction** merges multiple sorted SSTables into one or more new SSTables. The process usually uses k-way merge:

1. Open an iterator for each input file.
2. Use a min-heap to select the next smallest internal key.
3. Combine records according to the comparator.
4. Process old versions and tombstones according to sequence/policy.
5. Write output data into new blocks.
6. Rebuild the block index, Bloom filter, and metadata.
7. Once outputs are complete and published, drop input files safely.

Compaction reduces the number of files checked during reads and purges obsolete data. In exchange, it reads and rewrites data, causing **write amplification** and consuming background I/O.

## 20. Block Indexes and Filter Blocks in LSMs

Block indexes and Bloom filters answer two different questions:

| Component | Question | Result |
|---|---|---|
| Bloom filter | Could this file/partition contain the key? | Absent or Maybe |
| Sparse block index | If possibly present, which block should be read? | Block handle |
| Data block | Does the exact record exist? | Value, tombstone, or absent |

In large files, filters may be partitioned so only the filter for the relevant key range is loaded. A top-level index locates the partition; the local filter and block index inside that partition narrow the scope further.

If the entire filter block or index is too large, it too requires hierarchical organization and caching. One cannot assume all metadata always fits in RAM.

## 21. Prefix Compression and Restart Points

Adjacent keys in a block often share a common prefix. Instead of storing every key in full, a format can store:

- Shared prefix length with the previous key.
- The differing suffix.
- Entry value and metadata.

Example:

```text
account:1001
account:1002
account:1003

Prefix length + suffix:
0  "account:1001"
11 "2"
11 "3"
```

Prefix compression saves space, yet decoding an entry mid-block requires knowing the preceding key. Therefore, blocks usually insert periodic **restart points**: at a restart point, the full key is stored. When searching, the system binary-searches restart keys and then decodes a short run up to the target entry.

A smaller restart interval speeds up searches but increases space usage. A larger interval compresses better but must decode more entries.

## 22. Compression, Checksums, and Block Cache

Data blocks can be compressed with codecs such as Snappy, LZ4, or Zstandard depending on the system. Compression reduces I/O and storage space while increasing CPU decoding cost. Block trailers typically hold the compression type and a checksum to detect corruption.

A block cache retains recently read blocks in RAM:

- Bloom filters reduce block reads that definitely lack the key.
- The block cache reduces repeated I/O for blocks already read.
- The sparse index helps locate blocks quickly.

Filters and caches complement each other. Filters do not replace caches; caches cannot eliminate the first read of an uncached block.

Checksums must be verified according to format rules before trusting data. If a block or filter is corrupted, the system must report corruption or recover via storage mechanisms; a corrupted filter must never be silently treated as "absent," as that would drop data.

## 23. Range Scan Across a Single SSTable

Because an SSTable is sorted, a range scan [a, b) can:

1. Use the sparse index to locate the block containing a.
2. Read that block and subsequent blocks.
3. Skip keys smaller than a in the first block.
4. Stop upon encountering a key greater than or equal to b.

If there are k results and blocks contain contiguous data, cost includes one in-RAM index lookup, I/O proportional to result blocks, and decoding cost for read entries.

Bloom filters are usually less helpful for large range scans because the system already has to read blocks across the interval. They are more useful for point lookups or probing scattered keys.

## 24. Range Scan Across Multiple SSTables

When multiple SSTables cover overlapping key ranges, each file exposes a sorted iterator. The system uses a min-heap to pick the next smallest key across iterators:

```text
Iterator A: a, d, g, k
Iterator B: b, d, h, m
Iterator C: c, f, i, n

Min-heap merge:
a, b, c, d, d, f, g, h, i, k, m, n
```

In versioned LSMs, when multiple iterators yield the same user key, the system must pick the newest sequence and apply tombstones. Older records must not be emitted as independent results.

With f input iterators and k output records, the merge heap typically takes O(k log f) comparisons, in addition to block I/O and decoding costs.

## 25. I/O Cost Analysis

Let:

- N be the number of records in the SSTable.
- b be the average number of records per block.
- M≈N/b be the number of blocks.
- P be the block size on the device.

If the sparse index sits in RAM:

- Locating a block: O(log M) CPU comparisons.
- Point lookup after a filter positive: typically one data-block I/O.
- Bloom negative: can conclude absent without reading any data block.
- Range scan of k records: read consecutive blocks covering results, roughly O(1+k/b) block I/Os when data is contiguous.

If the index does not fit in RAM, additional I/Os are needed to read index blocks or index levels. This is why systems use multi-level indexes, caching, and partitioning.

In the external-memory model with blocks of B elements, searching a B-tree typically takes O(log_B N) I/Os. An SSTable with an in-RAM sparse index finds the candidate block with little I/O, though one must account for the number of SSTables checked and compaction costs.

## 26. How Do Bloom Filters Reduce Point Reads?

Suppose a point lookup must check T SSTables with matching key ranges. Without filters, the system may have to read up to T data blocks to confirm a miss. With a Bloom filter false-positive rate p, each file lacking the key causes a spurious read with probability roughly p.

If all T files lack the key and filters are roughly independent, the expected number of false reads is:

\[
E[\text{false reads}]\approx T\cdot p.
\]

For example, with T=20 and p=1%, expected false reads are 0.2 blocks instead of 20 blocks without filters. This is a simplified model; caching, partition filters, key-range pruning, and hash correlations affect real costs.

If the lookup is a hit, at least one SSTable truly contains the key and its filter must return MAYBE. Older files can be skipped once the newest version is found and version rules allow stopping.

## 27. Per-SSTable vs. Partitioned Bloom Filters

| Design | Pros | Trade-offs |
|---|---|---|
| One filter per SSTable | Simple, easy to manage | May need to load a large filter |
| Partitioned filters | Reads only the filter for the target key region | Requires top-level index and more metadata |
| Per-block filters | Finer-grained miss filtering | Higher metadata/filter overhead |

Partitioned filters suit very large SSTables when queries focus on localized key ranges. Per-block filters can help with very large blocks or skewed data, though total overhead must be budgeted so filters do not consume excessive space.

## 28. Simple Block Format Design

An illustrative format per record:

```text
key_length   : uint32 big-endian
value_length : uint32 big-endian
key_bytes    : key_length bytes
value_bytes  : value_length bytes
```

Records are concatenated inside a block. A block handle consists of an offset and length in the data section. The sparse index stores the block's `first_key` and corresponding handle.

This is an easy-to-read educational format. Production formats usually add prefix compression, restart arrays, varint lengths, compression, checksums, versions, and comparator metadata.

## 29. Reference Python Implementation: Bloom Filter

The snippet below uses BLAKE2b to generate two base hashes, then double hashing to produce k positions. The bit count is rounded up to the next prime so a non-zero second hash step cycles across all filter positions. This is a reference implementation for understanding false positives and filter usage; production systems need stable formats, explicit hash seeds/versions, and checksum verification when storing filters to disk.

```python
import hashlib
import math
import struct


def next_prime(number):
    if number <= 2:
        return 2
    candidate = number if number % 2 else number + 1
    while True:
        divisor = 3
        is_prime = True
        while divisor * divisor <= candidate:
            if candidate % divisor == 0:
                is_prime = False
                break
            divisor += 2
        if is_prime:
            return candidate
        candidate += 2


class BloomFilter:
    def __init__(self, expected_items, false_positive_rate=0.01):
        if (not isinstance(expected_items, int)
                or isinstance(expected_items, bool)
                or expected_items < 0):
            raise ValueError("expected_items must be non-negative")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate must be between 0 and 1")

        self.expected_items = expected_items
        self.false_positive_rate = false_positive_rate

        if expected_items == 0:
            self.bit_count = 8
            self.hash_count = 1
        else:
            bits = (
                -expected_items * math.log(false_positive_rate)
                / (math.log(2) ** 2)
            )
            self.bit_count = next_prime(max(8, math.ceil(bits)))
            self.hash_count = max(
                1,
                round((self.bit_count / expected_items) * math.log(2)),
            )

        self.bits = bytearray((self.bit_count + 7) // 8)

    def _positions(self, key):
        if not isinstance(key, bytes):
            raise TypeError("BloomFilter keys must be bytes")

        digest = hashlib.blake2b(key, digest_size=16).digest()
        first, second = struct.unpack(">QQ", digest)
        second %= self.bit_count
        if second == 0:
            second = 1

        for i in range(self.hash_count):
            yield (first + i * second) % self.bit_count

    def add(self, key):
        for position in self._positions(key):
            self.bits[position >> 3] |= 1 << (position & 7)

    def might_contain(self, key):
        for position in self._positions(key):
            mask = 1 << (position & 7)
            if not (self.bits[position >> 3] & mask):
                return False
        return True


filter_ = BloomFilter(expected_items=1_000_000, false_positive_rate=0.01)
filter_.add(b"user:42")

print(filter_.might_contain(b"user:42"))
# True
```

A `True` result means "possibly present"; the SSTable must be checked. A `False` result means "definitely absent," provided the filter was built and read properly.

## 30. Reference Python Implementation: SSTable with Block Index

The following example builds a byte-backed data section, splits records into blocks by a byte threshold, and constructs a sparse index and Bloom filter. The index is kept in RAM to focus on the algorithm; this lesson does not implement footer serialization or actual OS file I/O.

```python
from bisect import bisect_right
import struct


RECORD_HEADER = struct.Struct(">II")


def encode_record(key, value):
    if not isinstance(key, bytes) or not isinstance(value, bytes):
        raise TypeError("keys and values must be bytes")
    return RECORD_HEADER.pack(len(key), len(value)) + key + value


def iter_block(block):
    position = 0
    while position < len(block):
        if position + RECORD_HEADER.size > len(block):
            raise ValueError("truncated record header")

        key_length, value_length = RECORD_HEADER.unpack_from(
            block, position
        )
        position += RECORD_HEADER.size

        end_key = position + key_length
        end_value = end_key + value_length
        if end_value > len(block):
            raise ValueError("truncated record payload")

        key = block[position:end_key]
        value = block[end_key:end_value]
        position = end_value
        yield key, value


class SSTable:
    def __init__(self, data, index, bloom):
        self.data = data
        self.index = tuple(index)
        self.first_keys = tuple(entry[0] for entry in self.index)
        self.bloom = bloom

    @classmethod
    def build(
        cls,
        records,
        target_block_bytes=4096,
        false_positive_rate=0.01,
    ):
        if target_block_bytes <= 0:
            raise ValueError("target_block_bytes must be positive")

        items = list(records)
        previous_key = None
        for key, value in items:
            if not isinstance(key, bytes) or not isinstance(value, bytes):
                raise TypeError("keys and values must be bytes")
            if previous_key is not None and key <= previous_key:
                raise ValueError("keys must be strictly increasing")
            previous_key = key

        bloom = BloomFilter(len(items), false_positive_rate)
        data = bytearray()
        index = []
        current_block = bytearray()
        first_key = None

        def flush_block():
            nonlocal current_block, first_key
            if not current_block:
                return
            offset = len(data)
            block_length = len(current_block)
            index.append((first_key, offset, block_length))
            data.extend(current_block)
            current_block = bytearray()
            first_key = None

        for key, value in items:
            encoded = encode_record(key, value)
            if current_block and (
                len(current_block) + len(encoded) > target_block_bytes
            ):
                flush_block()

            if first_key is None:
                first_key = key
            current_block.extend(encoded)
            bloom.add(key)

        flush_block()
        return cls(bytes(data), index, bloom)

    def _block_bytes(self, block_number):
        _, offset, length = self.index[block_number]
        return self.data[offset:offset + length]

    def get(self, key):
        if not self.bloom.might_contain(key):
            return None

        block_number = bisect_right(self.first_keys, key) - 1
        if block_number < 0:
            return None

        for stored_key, value in iter_block(
            self._block_bytes(block_number)
        ):
            if stored_key == key:
                return value
            if stored_key > key:
                break
        return None

    def range_scan(self, start_key, end_key):
        if start_key >= end_key or not self.index:
            return

        block_number = bisect_right(
            self.first_keys, start_key
        ) - 1
        block_number = max(0, block_number)

        while block_number < len(self.index):
            for key, value in iter_block(
                self._block_bytes(block_number)
            ):
                if key >= end_key:
                    return
                if key >= start_key:
                    yield key, value
            block_number += 1


records = [
    (b"apple", b"12"),
    (b"berry", b"8"),
    (b"cherry", b"17"),
    (b"grape", b"4"),
    (b"orange", b"9"),
]

table = SSTable.build(records, target_block_bytes=32)
print(table.get(b"cherry"))
# b"17"
print(table.get(b"kiwi"))
# None
print(list(table.range_scan(b"berry", b"orange")))
# [(b"berry", b"8"), (b"cherry", b"17"), (b"grape", b"4")]
```

This is a reference model, not an SSTable format compatible with any specific storage engine. The builder holds all inputs in a list to simplify validation; production writers typically stream sorted data, write blocks directly to files, and serialize indexes/filters/footers.

## 31. Extending Lookups Across Multiple SSTables

If files are passed newest-first, a point lookup can check each file:

```text
GET(key):
    check newest memtable
    if result found:
        return result

    for each SSTable in order newest -> oldest:
        if key range cannot contain key:
            continue
        if Bloom filter reports ABSENT:
            continue
        read candidate block and search for exact key
        if VALUE found:
            return value
        if TOMBSTONE found:
            return NOT_FOUND and stop

    return NOT_FOUND
```

This is simplified pseudocode. Real systems must consider sequence numbers, internal-key comparators, snapshot sequences, level overlap, and the possibility that a file holds a newer version. Do not rely solely on filename order if version metadata does not guarantee that ordering.

## 32. Common Mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Treating SSTables as mutable in place | Breaks snapshots, indexes, and filters | Write a new file and publish it |
| Indexing every single entry | Index consumes excessive RAM | Use a sparse block index |
| Using Bloom filters to locate positions | Does not tell which block contains the key | Use the index after a filter MAYBE |
| Treating MAYBE as definitely present | Returns wrong results | Read the block and compare exact keys |
| Allowing false negatives | Skips an SSTable holding a newer version | Build/serialize filters consistently and verify checksums |
| Clearing Bloom filter bits on delete | Can cause false negatives for other keys | Use tombstones and build fresh filters on flush |
| Choosing blocks that are too large | Point lookups read many excess bytes | Measure workload and tune block size |
| Choosing blocks that are too small | Large index, many I/Os during range scans | Balance point reads and sequential scans |
| Forgetting tombstone handling | Old values resurrect | Stop on encountering the newest deletion |
| Purging tombstones too early | Old records at other levels reappear | Purge only when proven safe |
| Ignoring compaction write amplification | Device wears or writes excessively | Pick compaction policy and track write bytes |
| Claiming O(1) when indexes aren't in RAM | Underestimates I/O | Account for metadata I/O and caching |
| Not validating input sort order | Binary search returns wrong results | Enforce comparator and ordering |
| Skipping block/filter checksums | Corrupted data is misinterpreted | Verify checksums before use |

## 33. Practice Exercises

**Exercise 1 — SSTable.** Why are SSTables usually immutable once created?

**Hint:** Immutability keeps block indexes, filters, and offsets valid without in-place shifts; updates are written to new files.

**Exercise 2 — Sparse index.** With N=1,000,000 records and an average of 100 records per block, roughly how many entries does the index have?

**Hint:** About 10,000 entries.

**Exercise 3 — Block lookup.** If first keys are `[apple, banana, cherry, grape]`, which block does key `blueberry` belong to?

**Hint:** The block starting with `banana`, i.e., the largest entry not exceeding `blueberry`.

**Exercise 4 — Bloom.** What does a Bloom filter returning ABSENT mean?

**Hint:** The key was definitely never added, assuming a valid filter.

**Exercise 5 — False positive.** What is the consequence when a Bloom filter returns MAYBE for a nonexistent key?

**Hint:** It only causes one extra index/data block check; the final result remains accurate.

**Exercise 6 — False negative.** Why can a false negative cause a system to return stale data?

**Hint:** An SSTable holding the newest version could be skipped.

**Exercise 7 — Bloom sizing.** With n=100,000 and p=1%, roughly how many bits m does the formula give?

**Hint:** About 958,506 bits.

**Exercise 8 — Tombstone.** Why must a newer tombstone shadow an older value in another SSTable?

**Hint:** Otherwise, the deletion is undone by the older version.

**Exercise 9 — Compaction.** Why does compaction reduce read amplification while creating write amplification?

**Hint:** It lowers the number of files to search, yet must read and rewrite a lot of data.

**Exercise 10 — Range scan.** Do Bloom filters help much for long range scans?

**Hint:** Usually less than for point lookups because blocks across the range must be read anyway.

**Exercise 11 — Prefix compression.** Why do blocks need restart points?

**Hint:** They allow decoding to start near the target without decoding from the start of the block.

**Exercise 12 — Design.** A workload has many point misses across dozens of SSTables. Which components help reduce random I/O?

**Hint:** Bloom filters with a suitable false-positive rate, combined with key-range pruning and block caching.

## 34. SSTable Design Checklist

Before implementation, verify:

1. **Ordering:** are the comparator and key sort rules unambiguous?
2. **Immutability:** are files published only after writes complete?
3. **Block size:** have both point-read and range-scan workloads been measured?
4. **Record encoding:** are length, byte order, and size limits defined?
5. **Block index:** do separator keys accurately route to blocks?
6. **Index residency:** does the index fit in RAM, or is a hierarchical index needed?
7. **Bloom sizing:** are n and target false-positive rate estimated accurately?
8. **Hashing:** are seed, hash algorithm, and format version stable?
9. **No false negatives:** does the filter cover every physical key queried?
10. **Checksums:** are data, index, and filter checksummed?
11. **Compression:** are codecs and block trailers specified?
12. **Prefix compression:** is the restart interval appropriate?
13. **Versioning:** are internal keys and sequence ordering correct?
14. **Tombstones:** are shadowing and safe purge rules airtight?
15. **Compaction:** are read/write amplification tracked?
16. **Range scan:** does the merge iterator handle duplicate versions?
17. **Cache:** are block cache and filter cache budgeted?
18. **Observability:** are Bloom false positives, block reads, cache hits, and compaction bytes measured?

## 35. Summary

**An SSTable is an immutable file containing sorted records, partitioned into data blocks for I/O-unit reads.** A sparse block index maps separator keys to block handles, locating candidate blocks via binary search. Bloom filters quickly answer "definitely absent" or "possibly present"; false positives only add an extra read, whereas false negatives must be prevented because they can skip newer versions.

In an LSM-tree, point lookups check the memtable and SSTables that could contain the key. Internal keys, sequence numbers, and tombstones decide which version wins. Compaction merges files, purges obsolete versions when safe, and rebuilds block indexes/filters in exchange for write amplification. Prefix compression, restart points, checksums, and block caches further reduce storage footprint or I/O.

Choose block sizes and false-positive rates based on point hit/miss ratios, range scans, RAM, and device latency. **The index tells you where to read; the Bloom filter tells you whether it is worth reading; the data block confirms the actual value.**
