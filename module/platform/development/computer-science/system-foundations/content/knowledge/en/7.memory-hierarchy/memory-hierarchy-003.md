# Cache Lines, Cache Mapping, and Address Tag Lookup

CPUs generally perform computations much faster than they can fetch data from RAM. To reduce waiting time, systems use caches: small, fast memory holding copies of data or instruction regions likely to be accessed again. Caches do not store individual bytes arbitrarily; they transfer data in fixed-size blocks called **cache lines**. When the CPU needs an address, hardware uses bits of the address to select a location or set in the cache, compares the **tag**, and determines a hit or miss.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects the memory hierarchy with the CPU, buses, addressing, locality, and program performance. Understanding cache lines, mapping schemes, and tag lookup lets learners explain why sequential access is usually efficient, why two different addresses can contend for the same set, and why data size, stride, or variable layout affect cache miss counts.

## 1. Caches Store Data by Line

A cache is high-speed memory located close to the CPU execution units. Caches are commonly organized into multiple levels, such as L1, L2, and L3. L1 is small with low latency; L2 is typically larger; L3 is typically larger still and may be shared across multiple cores. The exact structure depends on the processor.

A cache line is the unit of data transferred between cache levels and typically between cache and main memory. A common size on modern CPUs is 64 bytes, though you should not assume every architecture uses the same size. A line contains multiple contiguous bytes in the address space, starting at a boundary aligned to the line size.

For example, if a line is 64 bytes, lines can contain the following addresses:

```text
Line 0: 0x0000 ... 0x003F  (64 bytes)
Line 1: 0x0040 ... 0x007F  (64 bytes)
Line 2: 0x0080 ... 0x00BF  (64 bytes)
```

When the CPU reads the byte at `0x0048`, the cache typically loads the entire line `0x0040` through `0x007F`, rather than fetching `0x0048` alone. If the program soon accesses `0x0049`, that byte may already be in the loaded line and served from cache.

```mermaid
flowchart LR
    A["CPU requests address"] --> B["Select cache line"]
    B --> C["Tag matches and valid"]
    C -->|"Hit"| D["Read/write byte in line"]
    C -->|"Miss"| E["Fetch line from lower cache or RAM"]
    E --> F["Update cache then serve request"]
```

Cache lines exploit two forms of locality:

- **Temporal locality:** recently used data is likely to be used again soon. The cache retains the line so subsequent accesses do not need to fetch it again from a slower level.
- **Spatial locality:** when an address is accessed, nearby addresses are likely to be accessed as well. Loading the whole line helps serve nearby accesses.

Each cache entry is associated with a data line and corresponding metadata: a tag identifying the memory block, a valid bit indicating whether the entry is valid, and design-dependent state bits. Write caches may also have a dirty bit; multicore caches may track coherence states such as Modified, Exclusive, Shared, or Invalid according to a specific protocol.

## 2. From Byte Address to Block Number

To understand cache mapping, first split an address into parts. Suppose the system is byte-addressable and the cache line size is \(B\) bytes. For byte address \(A\):

\[
\text{byte offset} = A \bmod B
\]

\[
\text{block number} = \left\lfloor \frac{A}{B} \right\rfloor
\]

The byte offset identifies the byte position within the line. The block number identifies the memory line containing that address.

If \(B=64=2^6\) bytes, the lowest 6 bits of the address are needed to represent the byte offset. The remaining bits form the block number. For a 32-bit address, this can be visualized as:

```text
31                                  6 5          0
+------------------------------------+------------+
|            Block number            | Byte offset|
+------------------------------------+------------+
```

Because the line size is usually a power of 2, hardware can extract the offset using the low bits of the address instead of performing general division. For instance, a 64-byte line uses 6 offset bits; a 128-byte line uses 7 offset bits.

## 3. Cache Capacity, Line Count, and Set Count

Three quantities must be distinguished:

- **Cache capacity \(C\):** total data capacity the cache can hold; advertised capacity typically excludes metadata bits such as tag, valid, and dirty.
- **Line size \(B\):** number of data bytes in each cache line.
- **Associativity \(W\):** number of lines in a set, also called the number of ways.

Total number of lines in the cache:

\[
L = \frac{C}{B}
\]

For a \(W\)-way set-associative cache, the number of sets is:

\[
S = \frac{C}{B\times W}
\]

For example, a 32 KiB data cache with 64-byte lines and 4-way associativity:

\[
L=\frac{32\times1024}{64}=512\text{ lines}
\]

\[
S=\frac{512}{4}=128\text{ sets}
\]

Each set has 4 ways, meaning it can hold 4 different memory lines. In total, 128 sets × 4 ways = 512 lines.

## 4. Tag, Index, and Offset

In the common set-associative cache model, an address is divided into three fields:

1. **Offset:** selects the byte within the line.
2. **Index (set index):** selects the set to look up.
3. **Tag:** distinguishes which memory line currently resides in that set.

For an \(m\)-bit physical address, line size \(B=2^b\) bytes, and \(S=2^s\) sets, the bit partitioning is:

\[
\text{offset bits}=b=\log_2 B
\]

\[
\text{index bits}=s=\log_2 S
\]

\[
\text{tag bits}=m-b-s
\]

```text
m-bit address
+----------------------+-------------+--------------+
|         Tag          |    Index    |    Offset    |
+----------------------+-------------+--------------+
  m - s - b bits          s bits         b bits
```

The index selects the set; the tags of each way in that set are compared against the requested address's tag. If a valid way has a matching tag, it is a cache hit. If no way matches, it is a cache miss.

In the 32 KiB, 64-byte line, 4-way cache example with 32-bit addresses:

- \(b=6\) offset bits because \(64=2^6\).
- \(S=128=2^7\), so there are 7 index bits.
- The tag has \(32-6-7=19\) bits remaining.

The address is partitioned as follows:

```text
31                         13 12       6 5       0
+----------------------------+-----------+---------+
|          Tag (19)          | Index (7) |Offset(6)|
+----------------------------+-----------+---------+
```

## 5. Working Through a Concrete Address Example

Suppose we have a 32 KiB, 4-way cache with 64-byte lines and a 32-bit byte address `0x12345678`. We already know offset is 6 bits, index is 7 bits, and tag is 19 bits.

**Step 1: Find the byte offset.**

\[
0x12345678 \bmod 64 = 0x38 = 56
\]

The requested byte is at position 56 (zero-indexed) within the line.

**Step 2: Find the block number.**

\[
\text{block}=0x12345678 >> 6=0x48D159
\]

**Step 3: Find the set index.**

There are 128 sets, so take the lowest 7 bits of the block number:

\[
\text{index}=0x48D159\ \&\ 0x7F=0x59=89
\]

This address is looked up in set 89.

**Step 4: Find the tag.**

Remove the 7 index bits from the block number:

\[
\text{tag}=0x48D159 >> 7=0x91A2
\]

Thus, the address fields for this example are:

| Field | Value | Meaning |
|---|---:|---|
| Tag | `0x91A2` | Identifies the memory block |
| Index | `0x59` (89) | Selects set number 89 |
| Offset | `0x38` (56) | Selects byte 56 within the line |

Hardware uses the index to select set 89, compares the requested tag `0x91A2` against the tags in the set's four ways, and uses offset `0x38` to select the needed byte or data slice. This field splitting is an illustrative model for physically addressed caches with simple indexing; real processors may use more complex techniques to support address translation and access optimizations.

## 6. Three Cache Mapping Schemes

Cache mapping defines which locations a memory block can occupy. The three basic schemes are direct mapped, fully associative, and set associative.

### Direct mapped

Each memory block has exactly one cache line that can hold it. If the cache has \(L\) lines, block number \(q\) maps to line:

\[
\text{line index}=q\bmod L
\]

The advantage is simple hardware that checks only one tag at the selected line. The disadvantage is that different blocks sharing the same line index continually evict each other, even when many other cache lines are empty.

For example, in an 8-line cache, blocks 0, 8, 16, and 24 all map to line 0. If a program alternates between accessing block 0 and block 8, each access can evict the previous block and cause a miss.

### Fully associative

A block can reside in any line in the cache. On lookup, hardware must compare the tag against all valid lines or use an equivalent search structure. This eliminates conflict misses from fixed mapping, but requires more complex hardware for comparison and line selection.

When the cache is full and a new block must be loaded, the system selects a line to replace according to a replacement policy.

### Set associative

The cache is divided into sets, each with \(W\) ways. A block maps to only one specific set, but can reside in any way within that set.

With block number \(q\) and \(S\) sets:

\[
\text{set index}=q\bmod S
\]

The tag identifies the block within the selected set. For example, in a 4-way cache with 128 sets, each block maps to one of those 128 sets and can be placed in any one of the four ways.

| Mapping Type | Where a Block Can Go | Characteristics |
|---|---|---|
| Direct mapped | Only one line | Simple, minimal tag comparison, prone to conflict misses |
| Fully associative | Any line | Flexible, eliminates fixed-slot conflicts, complex lookup and replacement |
| Set associative | Any way within one set | Balances hardware cost and conflict miss reduction |

In names like 4-way, 8-way, or 16-way, the number indicates how many lines can reside in each set. Direct mapped is equivalent to 1-way set associative; fully associative has a single set containing all lines.

## 7. How Hardware Looks Up Tags and Decides Hit/Miss

A cache read can be described in the following steps:

1. The CPU generates an address for an instruction or data access.
2. The cache splits the address into tag, index, and offset according to its organization.
3. The index selects a set. The tags and valid bits of the ways in that set are read.
4. Comparators check each way: `valid` must equal 1 and the stored tag must match the requested tag.
5. If a way matches, the cache signals a hit; the offset selects the byte or data slice to return.
6. If no way matches, the cache signals a miss and requests the data from a lower cache level or main memory.

In a 4-way cache, hardware can typically compare the tags of all four ways in parallel to reduce lookup latency. If multiple ways report a match in a standard cache, that indicates an invalid condition or a special implementation detail; in principle, a block address should have at most one valid copy in a set at any time under that cache's policy.

```mermaid
flowchart TD
    A["CPU address"] --> B["Split Tag / Index / Offset"]
    B --> C["Index selects set"]
    C --> D["Read tag and valid bit of each way"]
    D --> E{"Any valid way with matching tag?"}
    E -->|"Yes"| F["Cache hit"]
    F --> G["Offset selects data in line"]
    E -->|"No"| H["Cache miss"]
    H --> I["Request line from lower level"]
    I --> J["Select replacement way if needed"]
    J --> K["Fill line, update tag/valid"]
    K --> G
```

Caches can check multiple levels. A request may miss in L1 yet hit in L2; if L2 also misses, the request proceeds down to L3 or RAM. Therefore, "cache miss" should specify which cache level is meant. An L1 miss does not automatically mean accessing RAM.

## 8. Replacement Policy: Which Line Gets Replaced?

When a set is full and a new block must be loaded, the cache must pick a way to replace. For direct-mapped caches, the choice is fixed. For set-associative and fully associative caches, hardware uses a replacement policy.

Common policies or approaches include:

- **LRU (Least Recently Used):** replace the line that has gone longest without being accessed. Exact LRU has state overhead that grows with the number of ways; many caches use near-LRU or approximations.
- **Pseudo-LRU:** stores less state to approximate the least recently used way, often suitable for higher-associativity caches.
- **Random:** picks a way randomly or pseudo-randomly; simple and can avoid certain pathological access patterns that defeat deterministic policies.
- **FIFO:** replaces the earliest-loaded line; easy to understand, though it does not directly exploit recent access history.

Not every cache uses the same policy. Policies can differ across L1, L2, and L3, and depend on microarchitecture. The replacement policy affects the hit rate but does not change the basic tag/index/offset breakdown.

## 9. Write Policy: Handling CPU Data Writes

Caches must maintain consistency between data written by the CPU and lower memory levels. Two key decisions are when to update the lower level and whether to allocate a line in the cache on a write miss.

### Write-through and write-back

- **Write-through:** on a write hit, the cache updates the line and simultaneously forwards the update to the lower level according to the system's mechanism. This keeps lower-level data up to date sooner, but can generate significant write traffic.
- **Write-back:** on a write hit, the cache updates the line and marks it dirty. Data is written down to the lower level when the line is evicted or via an appropriate flush/eviction mechanism. This reduces repeated write traffic, though it requires tracking dirty state.

### Write-allocate and no-write-allocate

- **Write-allocate:** on a write miss, the cache loads the line containing the address into the cache and then performs the write. This is useful if the program will subsequently read or write other bytes in the same line.
- **No-write-allocate (write-around):** on a write miss, the write is sent to the lower level without necessarily bringing the line into the cache. This can avoid filling the cache with write-once data.

Write-back is commonly paired with write-allocate, and write-through is often paired with no-write-allocate, though these are design choices rather than mandatory pairings. Actual policies depend on cache type, architecture, and access type.

## 10. Types of Cache Misses

Three miss categories commonly used for analysis form the "3C" model:

1. **Compulsory miss (cold miss):** the first time a block is accessed, so the cache does not yet have a copy.
2. **Capacity miss:** the active working set exceeds the capacity the cache can hold; blocks are evicted and later must be reloaded.
3. **Conflict miss:** multiple distinct blocks map to the same set or line, repeatedly evicting each other even though total cache capacity may not be full.

In multi-core systems there are also **coherence misses** (or invalidation-related misses): a line is invalidated or must transition state because another core wrote to shared data. This category supplements the traditional 3C model.

Conflict miss example: in an 8-line direct-mapped cache, block 0 and block 8 both map to line 0. A loop alternating reads between these two blocks can miss repeatedly. Switching to a 2-way cache allows both blocks to reside in set 0 simultaneously, provided no other blocks cause eviction.

## 11. Why Line Size and Access Patterns Matter

Larger lines exploit spatial locality better when programs access memory sequentially. However, larger lines also reduce the number of distinct lines that fit in the same cache capacity and can pull in unused data, causing cache pollution or increased data transfer traffic.

Consider row-wise versus column-wise matrix traversal in C. A two-dimensional array `int a[rows][cols]` is stored in row-major order, meaning consecutive elements in a row are adjacent in memory.

```c
// Row-wise access: usually utilizes cache lines well
for (size_t i = 0; i < rows; ++i) {
    for (size_t j = 0; j < cols; ++j) {
        sum += a[i][j];
    }
}

// Column-wise access: larger stride, can cause many cache misses
for (size_t j = 0; j < cols; ++j) {
    for (size_t i = 0; i < rows; ++i) {
        sum += a[i][j];
    }
}
```

In the row-wise loop, once a line is loaded, many subsequent elements of the row may already be in that line. In the column-wise loop, the stride between consecutive accesses is roughly `cols * sizeof(int)` bytes; if the stride exceeds the line size, each access may touch a new line and reduce cache efficiency. Compilers may transform loops or vectorize them, so evaluating performance requires measuring on the specific build.

### False sharing

In multithreaded programs, two threads can update two different variables that reside on the same cache line. Because coherence operates at line granularity, one core writing its variable can cause another core's copy of the line to be invalidated, even though the two threads do not share a logical variable. This phenomenon is called **false sharing**.

One way to reduce false sharing is laying out data so variables frequently written by different threads lie on separate cache lines, or aggregating worker-local data before combining later. Padding and alignment can help, but should be guided by measurements and the target platform's line size to avoid wasting memory unnecessarily.

## 12. Virtual Addresses, Physical Addresses, and Tags

In the tag/index/offset calculations above, we assumed the bits are extracted from the address used to look up the cache. On real CPUs, addresses generated by programs are usually virtual addresses. The MMU and TLB translate virtual addresses to physical addresses; whether a cache uses virtual or physical addresses depends on the architecture and cache level.

Some L1 caches use a **virtually indexed, physically tagged (VIPT)** design: index bits can be taken from the page offset portion of the virtual address, while the tag is checked using the physical address after or concurrently with address translation. This design allows cache lookup and TLB lookup to start in parallel. Constraints on cache size, associativity, and page size prevent aliasing in properly designed VIPT caches.

Other caches may be physically indexed and physically tagged, or use more complex structures. Thus, the 32-bit address split into tag/index/offset is a foundational model for learning principles, not a complete description of every L1/L2/L3 cache in modern CPUs.

## 13. Hands-On: Inspecting Cache Lines and Performance

On Linux, you can view the cache information exposed by the kernel for the CPU:

```bash
lscpu
```

Cache details usually appear in the cache summary section. You can inspect finer details in sysfs:

```bash
ls /sys/devices/system/cpu/cpu0/cache/
cat /sys/devices/system/cpu/cpu0/cache/index0/level
cat /sys/devices/system/cpu/cpu0/cache/index0/type
cat /sys/devices/system/cpu/cpu0/cache/index0/size
cat /sys/devices/system/cpu/cpu0/cache/index0/coherency_line_size
cat /sys/devices/system/cpu/cpu0/cache/index0/ways_of_associativity
cat /sys/devices/system/cpu/cpu0/cache/index0/number_of_sets
```

Do not assume `index0` is always the L1 data cache; read `level` and `type` for each index. `coherency_line_size` provides the line size reported by the kernel for that cache.

You can use `perf stat` to observe certain cache counters if supported by the CPU, kernel, and permissions:

```bash
perf stat -e cache-references,cache-misses ./program
```

Generic events can map differently across processors. For detailed L1/L2/L3 analysis, consult the PMU event list for the specific CPU. Avoid comparing counts across two different architectures as though their definitions were identical.

## 14. Mapping Calculation Exercise

Suppose a cache has 16 KiB capacity, 64-byte lines, and 2-way set associativity. Determine:

1. Total number of lines in the cache.
2. Number of sets.
3. Number of offset and index bits for a 32-bit physical address.
4. Number of remaining tag bits.
5. Set index and offset of address `0x00001234`.

Hints:

\[
L=\frac{16\times1024}{64}=256\text{ lines}
\]

\[
S=\frac{256}{2}=128\text{ sets}
\]

Because the line is 64 bytes, the offset is 6 bits; 128 sets require 7 index bits; the tag has \(32-6-7=19\) bits remaining. For address `0x00001234`, the offset is `0x34` (52), the block number is `0x48`, the index is `0x48` (72), and the tag is 0 in this example. Verify this yourself by reconstructing the address from its three fields.

## 15. Connection to the CPU and Memory Hierarchy

The cache line is the core unit of data exchange across cache levels. Tag, index, and offset let hardware determine whether an address resides in the cache. Associativity governs how many slots in a set can hold a block; the replacement policy chooses which line is evicted when a set is full; the write policy controls how updates propagate to lower tiers.

These mechanisms directly affect CPU performance. Accesses with good locality increase the hit rate and reduce time spent waiting on RAM. Large-stride accesses, overly wide working sets, mapping conflicts, or false sharing can drive up misses and coherence traffic. When analyzing a program, combine data structures, access order, line size, and hardware counters to explain behavior rather than looking only at core count or CPU frequency.
