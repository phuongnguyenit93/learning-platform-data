# Bitsets, Compressed Bitmaps, and Key Distribution

When keys are integers, a set can be represented by a sequence of bits: the x-th bit is set if key x is present and cleared if it is absent. This representation is called a **bitset** or **bitmap**. It stores state very compactly, supports fast single-key lookup and updates, and allows computing set union, intersection, and difference using bitwise operations.

A dense bitmap requires one bit for every value in the key universe, including values that never appear. If the universe is very wide yet contains few keys, a dense bitmap can consume more memory than a list of keys. **Compressed bitmaps** solve this problem by adapting storage to the density and shape of the key distribution: sparse regions can store integer lists, dense regions use bit arrays, and contiguous intervals can be stored as runs.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to read invariants and evaluate time and space complexity to choose suitable structures. A bitset is an array organization at the bit level; compressed bitmaps extend that idea to adapt to large key universes and uneven distributions.

## 1. How Does a Bitset Represent a Key Set?

Suppose valid keys are integers from 0 to U - 1. We allocate U bits:

- Bit x equals 1: key x is in the set.
- Bit x equals 0: key x is not in the set.

For example, the key set {1, 4, 6} in the universe 0 to 7 has the representation:

~~~text
Key:   7 6 5 4 3 2 1 0
Bit:   0 1 0 1 0 0 1 0
~~~

A bitset does not need to store the key value inside each slot because the bit position itself identifies the key. There are no collisions between distinct keys in the universe: each key has exactly one bit position.

### 1.1. Key Universes Not Starting at 0

If keys lie in the closed integer interval [L, H], the number of bits required is:

~~~text
U = H - L + 1
index(x) = x - L
~~~

For example, a key universe from -10 to 10 requires 21 bits. Key -10 maps to bit 0, key 0 to bit 10, and key 10 to bit 20. Before accessing, check L <= x <= H, and compute U and the index using a sufficiently wide numeric type to avoid overflow.

## 2. Storing a Bitset in Machine Words

Computers do not necessarily access individual bits in isolation. A common implementation packs 64 bits into a 64-bit integer. For bit index i:

~~~text
word_index = i // 64
bit_offset = i % 64
mask = 1 << bit_offset
~~~

The `words` array has `ceil(U / 64)` elements. The bitset uses machine-word operations to set, clear, and test a bit.

### 2.1. Basic Operations

~~~text
contains(x):
    require L <= x <= H
    i = x - L
    word = i // 64
    offset = i % 64
    return (words[word] AND (1 << offset)) != 0

add(x):
    require L <= x <= H
    i = x - L
    word = i // 64
    offset = i % 64
    words[word] = words[word] OR (1 << offset)

remove(x):
    require L <= x <= H
    i = x - L
    word = i // 64
    offset = i % 64
    words[word] = words[word] AND NOT (1 << offset)
~~~

OR sets the bit without affecting other bits. AND with NOT of the mask clears the selected bit. AND with the mask checks whether the bit is currently set.

### 2.2. Example on an 8-Bit Word

To make it easy to observe, suppose a word has only 8 bits and starts at:

~~~text
00000000
~~~

Add keys 1 and 4:

~~~text
00000010
OR 00010000
-----------
  00010010
~~~

Checking key 4 by ANDing with 00010000 yields a non-zero result, so the key is present. Deleting key 1 by ANDing with 11111101 yields 00010000; the bit for key 4 is preserved.

### 2.3. Final-Word Invariant

If U is not divisible by 64, the final word uses only part of its bits. Bits outside the universe must always be treated as invalid and must not be counted toward cardinality. When applying NOT or whole-word operations, mask out trailing unused bits so they are not mistaken for valid keys.

## 3. Set Operations via Bitwise Operations

Suppose two bitsets A and B share the same key universe, length, and index mapping. Set operations can be performed machine word by machine word:

| Operation | Bitwise Expression | Meaning |
|---|---|---|
| Union | A OR B | In A or B |
| Intersection | A AND B | In both A and B |
| Difference A minus B | A AND NOT B | In A but not in B |
| Symmetric difference | A XOR B | In exactly one of the two sets |

Example:

~~~text
A = 00101100
B = 00011010

A OR B      = 00111110
A AND B     = 00001000
A AND NOT B = 00100100
A XOR B     = 00110110
~~~

These operations are especially useful when filtering or combining groups of integer codes, such as access permissions, device states, active days, or processed ID sets.

### 3.1. Counting Elements

The number of set bits equals the number of elements in the set. Many CPUs support a population count (`popcount`) instruction to count 1-bits in a machine word:

~~~text
cardinality(bitset):
    total = 0
    for word in words:
        total = total + popcount(word)
    return total
~~~

With W machine words, counting takes O(W) time. When adding or removing, a `cardinality` counter can be maintained to return element count in O(1); increment only when a bit flips from 0 to 1 and decrement only when a bit flips from 1 to 0.

### 3.2. Iterating Over Present Keys

You can scan each word and loop through its 1-bits by finding the lowest set bit, then clearing that bit from a working copy of the word:

~~~text
for each word_index, word in words:
    while word != 0:
        offset = index_of_lowest_set_bit(word)
        key = L + word_index * 64 + offset
        emit(key)
        word = word AND (word - 1)
~~~

The expression `word AND (word - 1)` clears the lowest set bit. This traversal takes roughly O(W + n) for n set bits, depending on bit-finding cost and skipping zero words. Scanning every index across the entire universe costs O(U), even when the set is very sparse.

## 4. Memory Cost of a Dense Bitmap

A dense bitmap requires U bits, equivalent to:

~~~text
memory_bytes = ceil(U / 8)
~~~

For example, a universe of 1,000,000 keys requires:

~~~text
1,000,000 / 8 = 125,000 bytes
~~~

That is about 122.1 KiB using 1 KiB = 1,024 bytes, excluding array management overhead. This storage does not depend on how many keys are currently set.

For comparison, a list of 32-bit integer keys takes roughly 4n bytes just to store n keys excluding metadata. Ignoring overhead, a dense bitmap uses less memory than this list when:

~~~text
U / 8 < 4n
density = n / U > 1 / 32
~~~

The 1/32 threshold, about 3.125%, is merely a simple break-even point between a dense bitmap and a 32-bit integer array. Actual results vary with key size, metadata, memory alignment, compression, and the cost of alternative structures.

## 5. Key Distribution Determines Representation

Not only the number of keys, but also their positions within the universe affect compressibility. Three common distributions:

### 5.1. Sparse and Uniformly Scattered

For instance, a universe has billions of values yet only a few thousand scattered keys. A dense bitmap must reserve one bit for every value in the universe, with most bits set to 0. A sorted integer list or hash set can be much more memory-efficient.

### 5.2. Dense or Nearly Full

If most values in the universe are present, a dense bitmap is usually very effective. It does not store individual keys; one bit represents one key, and unions/intersections run via machine-word operations.

### 5.3. Contiguous Runs or Dense Clusters

A set may be globally sparse across the universe yet concentrated in long intervals. For example, IDs 100,000 to 199,999 are all present while other regions are nearly empty. Storing each ID takes many elements; storing a start-end pair per run can be much more compact.

Clustered distributions can also appear per region of the universe. A region containing many keys should use a bitmap; a region with only a few keys should use a list; a region with long runs should use run encoding. Compressed bitmaps can select different storage layouts per region to match local density.

## 6. Compressed Bitmaps

A compressed bitmap still represents a set of integers, but does not force allocating one bit for every value of the entire universe. Instead, it partitions the universe into small regions and picks a representation for each region based on its data.

A popular format is **Roaring Bitmap**. For 32-bit keys, Roaring splits each key into two parts:

~~~text
high = x >> 16
low  = x AND 0xFFFF
~~~

The `high` part identifies a 16-bit chunk; the `low` part is the value within that chunk. Each chunk can use one of these container types:

- **Array container:** stores present 16-bit values in ascending order. Suitable when the chunk is sparse.
- **Bitmap container:** stores all 65,536 bits for the chunk. Suitable when the chunk is dense.
- **Run container:** stores contiguous runs via start position and length. Suitable when there are many consecutive value sequences.

Containers allow a bitmap to adapt to varying densities across chunks. A set can be globally very sparse while containing several dense chunks; or have many contiguous runs despite a modest total key count.

### 6.1. Array Container vs. Bitmap Container

A 16-bit chunk has 65,536 values. If storing 16-bit values directly, each element takes 2 bytes. If a chunk holds at most 4,096 values, the list takes at most:

~~~text
4,096 × 2 = 8,192 bytes
~~~

A bitmap for the entire chunk takes:

~~~text
65,536 bits / 8 = 8,192 bytes
~~~

Thus, 4,096 elements is the raw storage break-even point between an array container and a bitmap container in the 16-bit Roaring model. Common Roaring implementations switch to a bitmap container when the element count exceeds this threshold; metadata and library details may affect exact accounting.

### 6.2. Run Container

If a chunk contains long contiguous intervals, storing `(start, length)` pairs can be more compact than storing individual values or an entire bitmap. Example:

~~~text
{100, 101, 102, 103, 104, 900, 901, 902}
~~~

can be represented by two runs:

~~~text
(start=100, length=5)
(start=900, length=3)
~~~

Run encoding is especially effective when data is contiguous or consists of few runs. If keys are scattered, the number of runs can approach the number of keys, making run metadata disadvantageous.

### 6.3. Example of Choosing Containers per Chunk

Suppose a 32-bit universe is split into 16-bit chunks:

| High Chunk | Data in Chunk | Suitable Representation |
|---:|---|---|
| 2 | Only 7 scattered keys | Array container |
| 3 | 30,000 densely distributed keys | Bitmap container |
| 4 | Long runs like 100–50,000 and 60,000–65,000 | Run container |
| 5 | No keys | No container needed |

The choice is made according to local distribution. Thus, a compressed bitmap does not need to commit to a single storage layout for the entire set.

## 7. Operations on Compressed Bitmaps

Compressed bitmaps typically support set operations:

- **Add / remove:** insert or delete an integer.
- **Contains:** test whether an integer is in the set.
- **Union:** union of two sets.
- **Intersection:** intersection of two sets.
- **Difference:** elements present only in the first set.
- **Cardinality:** count elements.
- **Iteration:** iterate over present elements.

Efficiency depends on container types and data density:

| Container Pair | Typical Handling |
|---|---|
| Array – Array | Merge two sorted lists to compute union or intersection |
| Bitmap – Bitmap | Perform OR, AND, or AND NOT across bit words |
| Array – Bitmap | Iterate array values and check corresponding bits, or use library-optimized strategies |
| Run – Run | Merge or intersect intervals |
| Different chunks | Merge by high chunk key; chunks appearing on only one side can be handled directly |

Do not assign a single complexity to all Roaring operations without specifying container types. Unioning two dense bitmaps scales with bit words; intersecting two sparse lists can scale with list sizes; contiguous runs can make run encoding very efficient.

## 8. Complexity and Structural Comparison

Let U be the universe size, W = ceil(U / 64) be the number of 64-bit words, and n be the number of present keys:

| Structure / Operation | Typical Time | Memory |
|---|---:|---:|
| Dense bitset: contains / add / remove | O(1) | O(U) bits |
| Dense bitset: union / intersection / difference | O(W) | O(W) words for new result; can be in-place |
| Dense bitset: cardinality | O(W) | O(U) bits |
| Sorted integer list: search | O(log n) | O(n) keys |
| Hash set: contains / add / remove | O(1) expected | O(n) keys and metadata |
| Compressed bitmap | Depends on containers and distribution | Usually smaller than dense bitmap on sparse or run-heavy sets |

Compressed bitmaps incur metadata and container-conversion overhead. When data is dense, a dense bitmap is often simpler and faster because it avoids metadata or container conversions. When data is sparse, array containers reduce footprint; when data has many runs, run containers exploit contiguity. If distribution shifts over time, the library may need to convert container types to remain efficient.

### 8.1. Choosing by Data Shape

| Key Distribution | Typically Suitable Choice | Reason |
|---|---|---|
| Small universe, high density | Dense bitset | One bit per key, fast bit operations |
| Large universe, very sparse and scattered | Hash set or key list | Avoids reserving bits for the whole universe |
| Large universe, regionally sparse with dense chunks | Roaring Bitmap | Selects container per chunk |
| Many contiguous integer runs | Run-length bitmap / run container | Stores intervals instead of individual values |
| Ordering and range queries needed | Tree or sorted array | Supports ordering, lower bound, and range scans |

## 9. Application Examples

### 9.1. Permission Sets

A system has integer permission codes in a small universe. Each user has a permission bitset. Permission checks only read one bit; two permission groups can be combined or intersected via OR and AND. When a role is revoked, AND NOT can strip the corresponding permissions.

### 9.2. Event Analytics by ID

A system records device IDs active during a day. If IDs lie in a small universe, a dense bitmap enables fast lookup and device counting. If IDs are 32-bit integers with sparse counts, a Roaring Bitmap reduces memory while still supporting intersecting two daily sets to find devices active on both days.

### 9.3. Set Intersection Across Machines

Two machines process two sets of IDs. Sending compressed bitmaps to an aggregator node lets the system take the union to find all processed IDs or the intersection to find IDs recorded by both machines. Merging only makes sense when both bitmaps share the same ID interpretation and normalization rules.

### 9.4. Deduplicating Records

In a pipeline, a bitmap can store processed IDs. If an ID is already set, the pipeline detects a potential duplicate; if unset, the pipeline processes it and adds the ID. Note that a bitmap only fits if the ID universe and capacity are known beforehand. If IDs have a huge universe or exact record verification is required, a hash set or compressed bitmap paired with a primary store can be used.

## 10. Invariants and Common Implementation Pitfalls

### Same Universe and Same Mapping

Two bitmaps can only undergo direct union, intersection, or difference when they represent the same universe and share the same mapping rule. If one bitmap indexes by x while another indexes by x - L, an AND operation can yield wrong results even though the bitwise instruction itself is valid.

### Keeping Out-of-Universe Bits Out of Results

If U is not divisible by the machine word size, trailing unused bits do not represent valid keys. They must be masked after NOT or operations that could turn trailing bits on. When computing cardinality, those bits must not be counted.

### Handling Out-of-Universe Keys and Negative Integers

Validate bounds before computing indices. With negative keys or large bounds, compute `x - L` and `H - L + 1` in a sufficiently wide numeric type. Never let subtraction overflow before checking bounds.

### Synchronization During Concurrent Updates

Two threads concurrently setting or clearing bits in the same word can lose updates if read-modify-write is not atomic. Use atomic operations, locks, or proper data partitioning. On deletion, ensure clearing one key's bit does not affect other bits in the same word.

### Never Assume Compressed Bitmaps Are Always Smaller

For dense sets, a dense bitmap can take less memory and run faster than a compressed bitmap because it needs no metadata or container conversions. For sparse sets, an array container or key list can be more economical. Measure on actual distributions rather than choosing a format solely for the word "compressed."

### Managing Container Conversions

When a chunk transitions from sparse to dense or vice versa, a compressed bitmap may convert containers. Conversions must preserve the exact key set, cardinality, and iteration order. This is an invariant the library must uphold; library users should verify update, deletion, and merge behaviors for their specific version.

## 11. Selection Workflow

Before choosing a dense bitset or a compressed bitmap, determine:

1. How wide is the key universe U, and is it fixed?
2. How many distinct keys are active—what is the density n/U?
3. Are keys uniformly scattered, clustered, or grouped into contiguous runs?
4. Does the application primarily check single keys, count elements, iterate, or union/intersect multiple sets?
5. Does the dataset update frequently, and is container-conversion cost significant?

If U is small and density is high, a dense bitset is usually the simplest choice. If the universe is large, examine local density and key contiguity: Roaring Bitmaps or sparse structures can save memory. If ordering, range queries, or data not easily mapped to a reasonable integer universe are needed, consider trees or hash tables.

## 12. Key Takeaways

A bitset uses one bit per key in the universe, making membership checks, insertion, deletion, and set operations very fast. A dense bitmap takes O(U) bits of memory and fits small universes or high density. On large universes and sparse distributions, it can waste memory; compressed bitmaps like Roaring partition the universe into chunks and use array, bitmap, or run containers according to local density and data shape.

Choosing a structure must be based on both universe size and key distribution. Keep mappings consistent, handle trailing bits properly, control concurrent updates, and measure costs on representative data. That way, bitsets and compressed bitmaps can deliver fast set operations while keeping memory tailored to the problem.
