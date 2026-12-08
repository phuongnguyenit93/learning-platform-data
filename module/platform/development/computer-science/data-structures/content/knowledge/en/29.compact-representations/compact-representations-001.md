# Measuring Memory in Bits and Information-Theoretic Lower Bounds

When evaluating a data structure, element count does not tell the full story about how much memory is needed. A set of one million integers can be stored as an integer array, a bitmap, a difference list, or a tree structure; each approach has a different cost. To compare fairly, we must separate **information-bearing bits**, **operational metadata**, and **actual runtime overhead**.

The minimum amount of information that must be stored depends on the number of distinct states the system must distinguish. If a structure needs to represent M possible states without losing information, it requires at least **ceil(log2(M)) bits** in the worst case. This is the information-theoretic lower bound; practical data structures may need additional bits to support fast access, updates, synchronization, and versioning.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to read invariants and evaluate time and space complexity to choose an appropriate structure. Measuring memory in bits helps reveal the true cost of each representation and recognize when data can be compressed while still preserving required operations.

## 1. Memory Units and How to Measure

Computers typically allocate memory in bytes, but information may require less or more than one byte per element. One byte has 8 bits. When calculating:

| Unit | Bits | Bytes |
|---|---:|---:|
| 1 bit | 1 | 1/8 |
| 1 byte | 8 | 1 |
| 1 KiB | 8,192 | 1,024 |
| 1 MiB | 8,388,608 | 1,048,576 |
| 1 GiB | 8,589,934,592 | 1,073,741,824 |

When B bits need to be stored contiguously, the minimum number of bytes is:

~~~text
bytes = ceil(B / 8)
~~~

For example, 10 bits require 2 bytes if allocated on a byte boundary, because the second byte uses only 2 bits and leaves 6 bits unused. If multiple bit fields are packed next to each other, the leftover bits can be used for the next field; each field does not necessarily have to start at a new byte.

### 1.1. Bits, Bytes, and Elements Are Not the Same

Informationally, a Boolean element has only two states, so it can be encoded with 1 bit. However, the Boolean type in a programming language is usually stored in at least one byte or a slot of another size depending on the implementation. A regular Boolean array is not automatically a bitmap.

To truly store many flags at the bit level, a program usually packs them into machine words and uses AND, OR, XOR, NOT, and bit shifts. This reduces memory but requires computing bit indices, masking out extra bits, and handling concurrent updates on the same word.

### 1.2. Three Cost Layers

When measuring a data structure, separate:

1. **Payload:** bits used to encode the original data, such as keys, values, or states.
2. **Metadata and indices:** size, pointers, lengths, presence bitmaps, routing tables, counters, balancing or compression information.
3. **Runtime overhead:** object headers, alignment, padding, allocator metadata, excess allocated capacity, and memory fragmentation.

A structure with a very small payload can still consume a lot of RAM if each element lives in its own object with a header and pointers. Therefore, theoretical bit-level analysis must be supplemented with actual memory measurements in the language and library in use.

## 2. Information-Theoretic Lower Bound

Suppose we need to encode a state belonging to a set of M distinct possibilities. With B bits, we can form at most:

~~~text
2^B states
~~~

To distinguish all M states, we must have:

~~~text
2^B >= M
B >= log2(M)
B_min = ceil(log2(M))
~~~

This is the counting argument. If fewer bits are used, the pigeonhole principle states that at least two distinct states must share the same code. In that case, the original state cannot be decoded accurately.

### 2.1. Example: A Status Code

If a system has 10 valid states, it needs at least:

~~~text
ceil(log2(10)) = 4 bits
~~~

4 bits represent 16 patterns, enough for 10 states; the remaining 6 patterns are unused. If there are 256 states, exactly 8 bits are needed. If there are only 3 states, 2 bits suffice even though common data types might use a whole byte or multiple bytes.

### 2.2. Example: Arbitrary Bit Strings

A bit string of length N has exactly 2^N possibilities. Therefore, to store every N-bit string and recover it exactly, at least N bits are required in the worst case.

This explains why no lossless compression algorithm can always make every file smaller. If every N-bit string were encoded into a string shorter than N bits, the number of shorter codes would be fewer than 2^N; by the counting principle, some input strings must collide onto the same code.

Lossless compression is still very useful when real-world data has structure or a skewed distribution. It exploits the fact that some patterns appear much more often than others, or that multiple values are correlated.

## 3. Bounds for Common Data Types

### 3.1. An Ordered Sequence

Suppose each element is one of U values and the sequence has n positions. If both the order and the value at each position matter, the number of possible sequences is:

~~~text
M = U^n
bits_min = ceil(log2(U^n))
        = ceil(n × log2(U))
~~~

If U is a power of 2, each element requires exactly log2(U) bits in a fixed-width representation. For example, a sequence of 1,000 integers in the range 0 to 255 requires a minimum of 8,000 bits for the payload if every sequence is possible and order matters.

If elements have a larger domain but actual data only uses a small range, relative values, offsets, or distribution-based encodings can be stored. However, enough information must still be stored to decode accurately.

### 3.2. An Unordered Set

For a set of exactly n elements drawn from a universe of U elements, the number of distinct sets is the combination:

~~~text
M = C(U, n)
bits_min = ceil(log2(C(U, n)))
~~~

Order does not need to be stored because {2, 5, 9} and {9, 2, 5} are the same set. This is why the information lower bound for a set can be much lower than for an ordered sequence of the same keys.

If the number of elements is not fixed and we only know the set is an arbitrary subset of U, the number of possibilities is 2^U and U bits are required in the worst case. A bitmap with one bit per key achieves this exact bound for representing an arbitrary subset.

### 3.3. A Multiset

If order does not matter but a value can appear multiple times, the number of multisets of n elements drawn from U values is:

~~~text
M = C(U + n - 1, n)
bits_min = ceil(log2(C(U + n - 1, n)))
~~~

A multiset needs to keep the multiplicity of each value. A bitmap only stores presence or absence, so it is insufficient to represent repetition counts without additional counters.

### 3.4. A Permutation

If there are n distinct elements and their order must be stored, the number of permutations is n!, so the information bound is:

~~~text
bits_min = ceil(log2(n!))
~~~

By Stirling's approximation:

~~~text
log2(n!) ≈ n log2(n) - n log2(e)
           + 0.5 log2(2πn)
~~~

For large n, the number of bits needed is approximately n log2(n) - 1.4427n plus a smaller term. An array storing n 32-bit indices might use 32n bits; the information bound for permutations is typically lower, though encoding near that bound can make access and updates more complex.

## 4. Example Bound Calculation for an Integer Set

Suppose the key universe has U = 1,000,000 values and the set contains exactly n = 100,000 distinct keys. The number of possible sets is:

~~~text
M = C(1,000,000, 100,000)
bits_min = ceil(log2(M))
~~~

Using the binary entropy approximation with p = n/U:

~~~text
log2(C(U, n)) ≈ U × H2(p)
H2(p) = -p log2(p) - (1-p) log2(1-p)
~~~

With p = 0.1, H2(p) is approximately 0.469. The main bound is around 469,000 bits, equivalent to about 57.3 KiB, excluding small correction terms and metadata.

Comparing several representations:

| Representation | Approximate Payload | Notes |
|---|---:|---|
| Dense bitmap | 1,000,000 bits ≈ 122.1 KiB | One bit for every key in the universe |
| Array of 100,000 32-bit keys | 3,200,000 bits ≈ 390.6 KiB | Excludes header; needs uniqueness or sorting to represent a set |
| Information bound for a set of exactly 100,000 elements | About 469,000 bits ≈ 57.3 KiB | Worst-case minimum for set encoding |

A dense bitmap is simple and supports very fast membership checks, but uses more bits than the information bound of a fixed-cardinality set. A compressed representation can get closer to the bound by encoding set positions or gaps between them. In return, queries and updates may take additional time.

## 5. Entropy and Average-Case Bounds

The bound ceil(log2(M)) considers the number of states and the worst case. When data is generated according to a probability distribution, we can also consider **entropy** to describe the average amount of information.

For a random variable X with values x_i and probabilities p_i:

~~~text
H(X) = -Σ p_i log2(p_i)
~~~

Entropy has units of bits per symbol. It is low when some values appear very frequently and high when probabilities are nearly uniform.

### 5.1. Example: A Skewed Binary Source

Suppose a Boolean flag is 1 with probability 1% and 0 with probability 99%. The entropy per flag is:

~~~text
H2(0.01) =
    -0.01 log2(0.01)
    -0.99 log2(0.99)
    ≈ 0.0808 bits
~~~

If there are one million independent flags following this distribution, the average information under the model is approximately 80,800 bits, much smaller than a fixed one-million-bit bitmap. An entropy coder can use short codes for common values and long codes for rare values.

This is an average bound under the distribution, not a guarantee that every specific sequence can be encoded in 0.0808 bits per flag. Variable-length encodings must be self-delimiting enough to decode, and unusual sequences can be longer than the average.

### 5.2. Variable-Length Codes

Huffman coding assigns shorter codes to high-probability symbols and longer codes to rare symbols. For a discrete source and prefix codes, the average length of a Huffman code lies in the range:

~~~text
H(X) <= L < H(X) + 1
~~~

This bound applies to simple per-symbol prefix codes. Arithmetic coding or range coding can get closer to entropy by encoding sequences of symbols rather than assigning a separate integer-bit code to each symbol.

### 5.3. Correlation Between Elements

Per-element entropy does not reflect the full picture when data is correlated. For example, in a bitmap marking sequential IDs, if one bit is 1, neighboring bits may also have a higher probability of being 1. Run-length encoding (the length of runs of identical bits), delta encoding, or block encoding can exploit this correlation.

For a sequence X1, X2, ..., Xn, the conditional information can be described by:

~~~text
H(X1, ..., Xn)
  = H(X1) + H(X2 | X1) + ... + H(Xn | X1, ..., Xn-1)
~~~

If subsequent elements are predictable from earlier elements, conditional entropy is lower than individual entropy. A compressor that exploits that relationship can use fewer bits than encoding each element independently.

## 6. From Information Bounds to Compact Representations

The information bound tells us at least how many bits are needed to distinguish states. It does not specify how to access an element quickly or update a position without decoding the entire dataset.

A compact representation usually has to balance:

- Bits used to store the payload.
- Extra bits for locating or decoding.
- Query, update, and traversal times.
- Whether local updates are possible or a large block must be decoded.
- Construction, recompression, and transmission costs.

### 6.1. Dense Bitmaps

For a universe of U keys with one bit per key, a bitmap requires U bits, independent of the number of 1 bits. Membership, add, and remove can all be performed in O(1) word operations after computing the index. Union, intersection, and difference of two bitmaps require O(U / w) operations for w-bit machine words.

A dense bitmap does not always achieve the lowest bound for a fixed-cardinality set, but it is very easy to access and fits well when the universe is small or key density is high.

### 6.2. Lists of Set Positions

One way to store a sparse set is to keep a list of active indices. If there are n keys and each index uses w bits, the payload is n × w bits. The list can be sorted for O(log n) binary search, or delta encoding can be used to store differences between consecutive keys.

When keys are clustered close together, deltas are usually smaller than absolute keys and can use variable-length codes. However, inserting a key in the middle can change the encoding of subsequent keys; random updates are typically more complex than in a dense bitmap.

### 6.3. Run-Length Encoding

If the data contains contiguous ranges, storing each run as a start point and a length can save memory. For example, the set:

~~~text
{100, 101, 102, 103, 104, 900, 901, 902}
~~~

can be stored as two runs:

~~~text
(start=100, length=5)
(start=900, length=3)
~~~

Instead of eight keys, we store four numbers. If there are thousands of consecutive keys, the savings can be large. If keys are scattered, each key can become its own run and metadata makes the representation inefficient.

### 6.4. Elias-Fano and Increasing Integer Sets

Elias-Fano is a compact way to encode a non-decreasing sequence of integers in a bounded universe. It splits each value into a fixed-width low part and a high part represented by a monotone bitmap. For n increasing integers in a universe up to U, the typical size is near:

~~~text
n × (ceil(log2(U / n)) + 2) bits
~~~

under the basic encoding, ignoring minor rounding details. This encoding can support selecting the i-th element and certain forms of search efficiently, depending on the variant. It is especially useful for sorted, sparse IDs, offsets, or positions.

Elias-Fano should not be applied to unordered data without sorting first and deciding how to recover the original order. The cost of sorting or storing a permutation can negate the compression benefit.

## 7. Succinct, Compressed, and Compact Data Structures

These terms describe closely related but not identical goals:

- **Compressed:** uses a data model or distribution to reduce bits compared to a raw representation; may require decoding and have complex access.
- **Succinct:** uses a number of bits close to the information-theoretic lower bound, usually adding only a small redundancy to support query operations.
- **Compact:** a broad term, generally referring to a structure that uses less memory than a direct representation; closeness to the information bound is not necessarily guaranteed.

A succinct structure typically takes the form:

~~~text
space = information_lower_bound + redundancy
~~~

In many theoretical results, the redundancy can be o(n) bits or an amount smaller than the leading order of the payload. However, to support fast rank, select, search, or updates, the structure may need additional indices and auxiliary tables.

### 7.1. Rank and Select on Bitmaps

For a bitmap B:

- **rank1(i)** returns the number of 1 bits from the start up to position i (under a consistent boundary convention).
- **select1(k)** returns the position of the k-th 1 bit.

Scanning a bitmap from the start to compute rank takes O(U) in the worst case. A structure supporting fast rank queries can store the cumulative count of 1 bits per block along with some additional metadata. Select can use a similar index or block-search techniques.

The index increases memory relative to a raw bitmap, but in return queries can be much faster. A succinct design tries to keep the overhead small compared to U bits while still supporting rank/select with good time bounds.

### 7.2. Minimum Information Does Not Determine Operation Complexity

Two encodings can use nearly the same number of bits yet have very different access costs. A global entropy encoding can be small but require decoding from the beginning to read the i-th element. A representation with block indices uses more bits but jumps directly to the region to decode.

Thus, the goal of a data structure is not just to achieve the minimum bit count. It must achieve a memory footprint suited to the operations the application actually needs.

## 8. Measuring Memory of Common Data Structures

### 8.1. Integer Arrays

An array containing n fixed-width w-bit integers has payload:

~~~text
payload_bits = n × w
~~~

One million 32-bit integers require 32 million bits, or about 3.81 MiB of payload. Contiguous arrays typically have good locality and need no per-element pointers. Actual memory also includes the array header, excess capacity, and alignment.

### 8.2. Linked Lists

A singly linked list has n nodes. If each node stores a w-bit value and a p-bit pointer:

~~~text
payload_and_links = n × (w + p)
~~~

This covers only the data and link fields. Actual node size can be larger due to padding, alignment, allocation headers, and allocator metadata. If w = 32 and p = 64, the value plus pointer alone is 96 bits per node, excluding other overhead. Compared to a 32-bit array, a list has significant overhead, though it supports convenient local insertion/deletion once a node reference is held.

### 8.3. Search Trees

A binary tree node typically has a key, two child pointers, and possibly a parent pointer, color, height, or balance factor. With a w-bit key and two p-bit pointers:

~~~text
node_fields ≈ w + 2p + metadata_bits
~~~

In practice, alignment can cause node size to round up to a multiple of 8, 16, or 32 bytes depending on the ABI. Therefore, tree memory should not be estimated from key size alone.

### 8.4. Hash Tables

A hash table may allocate more slots than elements to maintain a load factor α = n / capacity. If each slot must store a key, value, and state, the approximate payload is:

~~~text
capacity ≈ n / α
memory ≈ capacity × slot_size
~~~

An open-addressing table may also need control bytes or bits to distinguish empty, occupied, and tombstone slots. A chaining table adds pointers and nodes per element. A lower load factor can improve performance but increases memory per element.

### 8.5. Bitmaps and Bitsets

A dense bitmap has U bits regardless of the number of 1 bits. It is very economical compared to storing one byte per Boolean element, but can be wasteful when the key universe is large and the set is very sparse. Compressed bitmaps adapt their representation according to density and contiguous runs.

## 9. From Theoretical Bits to Actual RAM

A payload-only calculation is not enough to accurately predict a program's RAM usage. Also consider:

### Alignment and Padding

CPUs generally access data more efficiently when fields lie on specific address boundaries. The compiler may insert padding bytes between fields or at the end of a struct. For example, a struct with 32 bits of data and a 64-bit pointer may occupy 16 bytes instead of 12 bytes depending on field order and ABI.

### Object Headers and Allocators

Runtimes that manage objects may store headers for type, length, GC state, or other metadata. Allocators may allocate in size classes, causing a 17-byte object to occupy a 24- or 32-byte block.

### Excess Capacity

Dynamic arrays typically allocate capacity larger than size so appending does not reallocate every time. The excess is an intentional cost to reduce copies and allocations.

### Fragmentation

Small blocks scattered across the heap can leave gaps unusable for other allocation requests. The memory retained by the allocator from the OS can also exceed the total size of live objects.

### Temporary Copies and Version History

Compression, sorting, or persistent update algorithms may hold old data, new data, and temporary buffers simultaneously. Peak memory during transformation can be significantly larger than the final state size.

### Cache and Memory Are Not Synonymous

A compressed representation can reduce RAM while increasing decoding steps and random accesses. Smaller data may fit better in cache; conversely, complex decoding can slow down queries. Measure memory footprint, cache misses, throughput, and latency together.

## 10. Process for Calculating and Measuring Memory

When evaluating a structure, follow this sequence:

1. **Identify the state to represent:** ordered sequence, set, multiset, mapping, or graph?
2. **Count possibilities:** determine M to compute the worst-case bound ceil(log2(M)) bits.
3. **Describe the data distribution:** is there a small domain, repeated values, contiguous ranges, correlation, or a skewed distribution?
4. **Compute payload:** element count times bits per element, bitmap, delta, or an appropriate encoding.
5. **Compute metadata:** pointers, lengths, indices, slot states, logical headers, and version info.
6. **Compute runtime overhead:** padding, alignment, allocator, capacity, and temporary copies.
7. **Evaluate operations:** how expensive are random access, search, update, traversal, union/intersection, and decoding?
8. **Measure on a real implementation:** use a profiler or heap/RSS measurement tool appropriate for the runtime; measure both steady-state and peak memory.
9. **Compare on the same data:** use the same input set, same element count, same operations, and same measurement point.

When reporting, state the units and scope clearly: payload bits, allocated bytes, live heap, process RSS, or peak memory. These metrics answer different questions and cannot substitute for one another.

## 11. Examples of Choosing a Representation by Requirements

### Case A: A Set of Status Codes from 0 to 255

The universe has only 256 values. If we only need to know which codes appear, a 256-bit (32-byte) bitmap is very compact and supports fast membership checks. A hash set may require more metadata without clear benefit.

### Case B: A Very Sparse Set of 32-Bit IDs

If there are only a few thousand IDs in a 2^32 universe, a dense bitmap requires 512 MiB. A hash set, sorted ID list, Elias-Fano, or Roaring Bitmap may be more suitable depending on distribution and operations. If many set unions/intersections are needed, compressed bitmaps are often worth considering.

### Case C: An Ordered Sequence with Many Repeated Values

If order must be preserved, we cannot store just a set of values. Run-length encoding can be used for repeated runs, or delta encoding if consecutive values are close. Enough length and position information must be stored to reconstruct the sequence accurately.

### Case D: Multiple Versions of a Structure

If history must be kept, do not measure just a single version. Account for the number of new nodes per update, the amount of shared structure, and the number of live version roots. A persistent structure can save space compared to full snapshots, yet a long history can still retain many nodes in memory.

## 12. Limits to Keep in Mind

- An information-theoretic bound does not imply a structure can support every operation within that same minimum number of bits.
- Entropy is an average bound under a distribution; it is not a bit guarantee for every input.
- Encodings near the bound often require extra computation, indices, or decoding cost.
- It is impossible to losslessly compress every input string to a shorter length in the worst case.
- Mutable data referenced from multiple versions can break snapshot semantics even if the outer structure is immutable.
- Actual memory depends on the runtime, ABI, allocator, alignment, and allocation behavior.
- Comparing two structures must account for auxiliary memory and time cost, not just payload.

## 13. Key Takeaways

To store M distinct states without losing information, at least ceil(log2(M)) bits are required in the worst case. Ordered sequences, sets, multisets, and permutations have different numbers of states and therefore different information bounds. Entropy describes average information under a distribution; entropy, delta, and run-length encodings can exploit skewed or correlated data.

When evaluating a data structure, separate payload, metadata, and runtime overhead. A dense bitmap uses one bit per key in the universe; a linked list pays pointer overhead; trees and hash tables need metadata for locating elements; succinct structures aim close to the information bound while still supporting queries. A good choice is a representation that meets both the memory budget and operation time required by the application.
