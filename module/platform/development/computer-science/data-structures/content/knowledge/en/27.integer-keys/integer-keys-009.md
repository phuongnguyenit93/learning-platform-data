# Costs by Element Count, Key Universe Size, and Key Bit Width

When selecting a data structure for **integer keys**, the number of stored elements alone is not enough to predict time and memory. We must distinguish three quantities: **n** is the actual number of keys, **U** is the number of values that can appear in the key universe, and **w** is the number of bits needed to represent a value in that universe. With the exact same set of n keys, changing U from a few thousand to 2^64 can turn a direct array from a reasonable choice into an impossible allocation.

This lesson belongs to the **Integer Keys** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while analyzing invariants and time/space costs to select suitable structures. This lesson uses n, U, w, and machine word width W to compare direct addressing, bitsets, sparse sets, hash sets, ordered trees, counting sort, radix sort, and structures specialized for integer universes. The goal is to clearly see which costs depend on element count, which depend on the entire universe, and which depend on key bit width.

## 1. The Three Quantities n, U, and w

Let S be the set of distinct keys currently stored:

- **n = |S|**: the actual number of keys in the set.
- **U**: the number of valid key values that can appear.
- **w**: the number of bits required to encode a value in the universe.

If the universe consists of contiguous integers [L,H], then:

\[
U=H-L+1,\qquad w=\lceil\log_2 U\rceil.
\]

If using the entire w-bit unsigned range, U = 2^w. When U = 1, mathematically zero bits are needed to distinguish the single value; implementations still typically use at least one bit or a minimal storage type.

Examples:

| Key Universe | U | Minimum w |
| --- | ---: | ---: |
| 0..255 | 256 | 8 |
| 0..65,535 | 65,536 | 16 |
| 0..1,000,000,000 | 1,000,000,001 | 30 |
| 0..2^64-1 | 2^64 | 64 |

For a set without duplicates, n <= U. If the problem stores a multiset, record count n can exceed U because a single key may appear multiple times.

## 2. Why Can't We Analyze Solely by n?

A hash set typically allocates buckets proportional to the actual element count. Conversely, a direct-address table requires one slot for every key in the universe, even when most slots sit empty.

Suppose all three applications store n = 80,000 keys:

| U | Ratio n/U | Notes |
| ---: | ---: | --- |
| 100,000 | 80% | A direct array can be reasonable |
| 1,000,000,000 | 0.008% | A direct array is very wasteful |
| 2^64 | Nearly 0 | Impossible to allocate a universe-sized array |

Thus, saying "O(1) membership" is not enough to choose a structure. We also need to ask whether memory scales with U or n, what initialization costs, and whether ordered traversal is required.

## 3. Key Width and the Word-RAM Model

Algorithm analysis typically uses the **word-RAM** model: the machine processes a W-bit machine word in O(1) time. If a key has w <= W bits, comparisons, addition/subtraction, bit shifts, and indexed accesses are usually treated as O(1).

A 64-bit machine is commonly modeled with W = 64. An unsigned 32-bit or 64-bit key fits inside a single word.

If a key is wider than one word, it needs multiple words to represent. Let:

\[
t=\left\lceil\frac{w}{W}\right\rceil.
\]

Then reading or hashing the entire key can take O(t) time; comparing two large integers can take O(t) in the worst case. Adding, subtracting, and shifting large integers also processes multiple limbs/words. Thus "O(1) hash" implicitly assumes keys fit in one word or key-reading cost is treated as constant.

## 4. Word Complexity and Bit Complexity

There are two ways to count work:

- **Word complexity:** counts operations on W-bit words.
- **Bit complexity:** counts work in terms of total bits of data.

For 32-bit keys on a 64-bit machine, a comparison can be a single word operation. For 10,000-bit keys, a comparison or hash must read many words. Two algorithms both performing O(log n) comparisons can have very different real costs if one compares 32-bit keys while the other compares big integers.

When a problem involves arbitrary-length integers, clarify:

1. What is the maximum w?
2. What is W in the machine model?
3. Are hashing and comparison counted as O(1) or scaled by t = ceil(w/W)?
4. Does the algorithm inspect keys bit by bit or digit by digit?

## 5. Direct Addressing: Operations by Key, Space by U

A direct-address table uses an array of U slots. For key x in universe [L,H], the direct index is:

\[
slot(x)=x-L.
\]

Each slot stores presence state or a value attached to the key. Because the position is computed directly from the key, `contains`, `add`, and `remove` are all O(1) in word-RAM.

| Operation | Time | Space |
| --- | --- | --- |
| contains(x) | O(1) | O(U) |
| add(x) | O(1) | O(U) |
| remove(x) | O(1) | O(U) |
| Scan entire universe | O(U) | O(U) |

If each slot holds one W-bit word, space is O(U) words, equivalent to O(UW) bits. Initializing a U-slot array also takes O(U) time. Therefore, direct addressing fits when U is small enough or most of the universe is used.

## 6. Bitset: One Bit per Key

If only membership needs to be stored, one bit per key saves much more memory than one word per key:

\[
bit[slot(x)]\in\{0,1\}.
\]

Raw data bytes required:

\[
\left\lceil\frac{U}{8}\right\rceil.
\]

For example, U = 1,000,000,000 requires 125,000,000 bytes, roughly 119.2 MiB, excluding metadata. A 64-bit array with one slot per key would require roughly 8 GB.

With W-bit words, we compute a word index and bit offset, then set/clear/test via OR, AND, and masks. Each single-word operation is O(1). Scanning the entire bitset takes O(U/W) word reads; emitting every active key adds O(n) cost.

~~~python
class IntegerBitSet:
    def __init__(self, min_key, max_key):
        if type(min_key) is not int or type(max_key) is not int:
            raise TypeError("Key bounds must be integers")
        if min_key > max_key:
            raise ValueError("Invalid key universe")

        self.min_key = min_key
        self.universe_size = max_key - min_key + 1
        self.bits = bytearray((self.universe_size + 7) // 8)

    def _position(self, key):
        if type(key) is not int:
            raise TypeError("Key must be an integer")
        slot = key - self.min_key
        if not 0 <= slot < self.universe_size:
            raise ValueError("Key outside universe")
        return divmod(slot, 8)

    def add(self, key):
        byte_index, bit_index = self._position(key)
        self.bits[byte_index] |= 1 << bit_index

    def discard(self, key):
        byte_index, bit_index = self._position(key)
        self.bits[byte_index] &= ~(1 << bit_index) & 0xFF

    def contains(self, key):
        try:
            byte_index, bit_index = self._position(key)
        except (TypeError, ValueError):
            return False
        return bool(self.bits[byte_index] & (1 << bit_index))


active = IntegerBitSet(100, 199)
active.add(107)
active.add(150)
assert active.contains(107)
assert not active.contains(108)
active.discard(107)
assert not active.contains(107)
~~~

A bitset stores only membership state. If each key needs a payload or extra metadata, an auxiliary value array or another structure is needed.

## 7. Sparse Set: Iterating N Elements While Allocating by U

A sparse set combines two arrays:

- `sparse` has U slots, mapping keys to positions in `dense`.
- `dense` stores the N active elements at the front of the array.

Membership checks whether `sparse[x]` lies in [0,N) and `dense` at that position equals x. Deletion swaps the last element of `dense` into the vacated slot and updates the reverse mapping.

| Operation | Time |
| --- | --- |
| contains | O(1) |
| add | O(1) |
| remove via swap-with-last | O(1) |
| Iterate present elements | O(n) |
| Initialize sparse | O(U) |

Memory is O(U+n) words, since `sparse` still requires one slot for every value in the universe. A sparse set fits when U is small enough to allocate, N can be significantly smaller than U, and fast iteration over active elements is needed. If U is huge, a hash set is usually more economical.

## 8. Hash Set: Space by n and Expected Time

A hash set stores only the keys actually present in a hash table, without reserving a slot for every value in the universe. Space is typically O(n), plus slack to maintain load factor and metadata.

| Operation | Average/Expected | Worst Case |
| --- | --- | --- |
| Lookup | O(1) | O(n) |
| Insert | O(1) | O(n) |
| Delete | O(1) | O(n) |
| Iterate all | O(n) | O(n) |
| Space | O(n) | O(n) by capacity |

The O(1) bounds are expected when the hash function distributes well and table load is properly managed; they are not worst-case guarantees. If keys fit in one word, hashing can be treated as O(1). For w-bit keys larger than W, reading the full key to hash can take O(ceil(w/W)).

A hash set fits when U is very large compared to n, keys may be negative or non-contiguous, and the primary operations are membership/add/remove.

## 9. Ordered Trees: Cost by n and Key Comparisons

A balanced BST such as an AVL or Red-Black Tree maintains ordering among keys. It supports:

- Search, insert, delete in O(log n) comparisons.
- Min/max in O(log n), or O(1) if maintaining extremum pointers.
- Predecessor/successor in O(log n).
- Range query in O(log n + r), where r is the number of output keys.

If comparing w-bit keys requires O(ceil(w/W)) word operations, lookup cost can be:

\[
O\left(\log n\cdot\left\lceil\frac{w}{W}\right\rceil\right).
\]

When w <= W, this reduces to O(log n) in word-RAM. Ordered trees fit when predecessor, successor, or ordered traversal is required; hash sets do not maintain key order.

## 10. Comparison Table of Membership Structures

| Structure | Membership | Space | Primary Dependency |
| --- | --- | --- | --- |
| Direct addressing | O(1) | O(U) words | Universe U |
| Bitset | O(1) | O(U) bits | Universe U |
| Sparse set | O(1) | O(U+n) words | Universe U and active set |
| Hash set | O(1) expected | O(n) | Key count n and hash quality |
| Balanced BST | O(log n) | O(n) | Key count n and comparison cost |

No single structure wins in every situation. Direct addressing and bitsets offer direct access but cost proportional to U; hash sets scale with n yet lack ordering; balanced BSTs are slower for membership yet support ordered queries.

## 11. Counting Sort: Cost by Value Range R

Counting sort fits when keys lie in a narrow range [L,H]. Let:

\[
R=H-L+1.
\]

The algorithm allocates a count array of R slots, iterates over n elements to increment counts at slot `x-L`, and emits values in sorted order.

- Time: O(n+R).
- Auxiliary space: O(R) if counting only; a stable version with a separate output array needs an extra O(n).

If R = O(n), the algorithm can run in linear time in n. If n = 100,000 yet R = 10^9, allocating the count array is already too expensive.

~~~python
def counting_sort_integers(values, min_key, max_key):
    if type(min_key) is not int or type(max_key) is not int:
        raise TypeError("Range bounds must be integers")
    if min_key > max_key:
        raise ValueError("Invalid key universe")

    universe_size = max_key - min_key + 1
    counts = [0] * universe_size

    for value in values:
        if type(value) is not int:
            raise TypeError("Values must be integers")
        slot = value - min_key
        if not 0 <= slot < universe_size:
            raise ValueError("Key outside range")
        counts[slot] += 1

    output = []
    for slot, frequency in enumerate(counts):
        output.extend([min_key + slot] * frequency)
    return output


values = [7, 3, 5, 3, 9, 4]
assert counting_sort_integers(values, 0, 9) == [3, 3, 4, 5, 7, 9]
assert counting_sort_integers([-3, 2, 0, -3], -3, 2) == [-3, -3, 0, 2]
~~~

The version above sorts bare integers without needing stable payload ordering. When sorting records with payloads, use a prefix-sum array and iterate input in reverse to produce stable output.

## 12. Radix Sort: Cost by Bit Width w

Radix sort processes keys digit by digit (bit groups) rather than comparing whole keys. Choose r bits per digit, base B = 2^r. Number of passes required:

\[
d=\left\lceil\frac{w}{r}\right\rceil.
\]

If each pass uses stable counting sort, time is:

\[
O(d(n+B))=
O\left(\left\lceil\frac{w}{r}\right\rceil(n+2^r)\right).
\]

Auxiliary space is typically O(n+B). Small digits increase passes but use fewer buckets; large digits reduce passes yet grow the count array exponentially. For instance, 64-bit keys with r = 8 require 8 passes of 256 buckets each.

For negative integers, a simple approach subtracts the minimum element from every element. The transformation `x' = x - min(A)` preserves order and yields non-negative integers; after sorting, add `min(A)` back.

## 13. Implementing LSD Radix Sort Byte by Byte

The example below handles negative and positive integers by shifting by the minimum value. Each pass applies stable counting sort on one digit. The number of bits processed depends on `max(A)-min(A)`, not necessarily the original integer type width.

~~~python
def radix_sort_integers(values, bits_per_digit=8):
    if type(bits_per_digit) is not int or bits_per_digit <= 0:
        raise ValueError("bits_per_digit must be a positive integer")
    if not values:
        return []

    if any(type(value) is not int for value in values):
        raise TypeError("All values must be integers")

    minimum = min(values)
    data = [value - minimum for value in values]
    max_bits = max(data).bit_length()

    base = 1 << bits_per_digit
    mask = base - 1
    shift = 0

    while shift < max_bits:
        counts = [0] * base

        for value in data:
            digit = (value >> shift) & mask
            counts[digit] += 1

        # Prefix sum: counts[digit] is the number of elements <= digit.
        for digit in range(1, base):
            counts[digit] += counts[digit - 1]

        output = [0] * len(data)
        for value in reversed(data):
            digit = (value >> shift) & mask
            counts[digit] -= 1
            output[counts[digit]] = value

        data = output
        shift += bits_per_digit

    return [value + minimum for value in data]


values = [9, -4, 2, -10, 0, 2, 255, -1]
assert radix_sort_integers(values) == sorted(values)
~~~

Stability of each pass is essential for LSD radix sort: when processing a higher digit, the relative order established by lower digits must be preserved for elements sharing the current digit.

Python supports arbitrary-precision integers. Shifting, subtracting, and `bit_length` on very large integers scale with limb count; the formula O(d(n+B)) counts digit-level operations in word-RAM, excluding internal big-integer overhead.

## 14. When Are Counting Sort and Radix Sort Suitable?

| Data Characteristic | Counting Sort | Radix Sort |
| --- | --- | --- |
| Small value range R | Very suitable | Can be used |
| U huge compared to n | Usually unsuitable | Often suitable if w is moderate |
| Fixed-width keys | Not the primary factor | Exploits w directly |
| Auxiliary space | O(R), or O(R+n) stable | O(n+2^r) |
| Number of passes | One count and emit pass | ceil(w/r) passes |

Comparison sort is the general choice when keys lack a favorable finite range or when stability/implementation simplicity matters more. The Omega(n log n) lower bound of comparison-based sorting does not directly apply to counting/radix sort because they exploit value ranges and bit representations.

## 15. Tries and Structures Exploiting Key Width

A binary trie reads the w bits of a key sequentially. Basic search, insertion, and deletion take O(w) time; an uncompressed trie can need O(nw) nodes in the worst case.

Specialized structures can accelerate order queries:

- **van Emde Boas tree:** with U = 2^w, supports membership, predecessor, and successor in O(log w) time, but the standard version uses O(U) space.
- **x-fast trie:** hashes prefixes at each depth and finds the longest prefix via binary search; O(log w) expected predecessor/successor, O(nw) space.
- **y-fast trie:** puts only roughly n/w representatives in an x-fast trie and keeps keys in small buckets; O(log w) expected predecessor/successor, O(n) expected space.

These structures are only worth considering when predecessor/successor queries are critical and the integer key universe fits. Balanced BSTs are usually simpler and give O(log n) for ordered queries.

## 16. Coordinate Compression: Turning a Large Universe into Small Ranks

If the keys that will appear are known in advance, apply coordinate compression:

1. Collect the distinct keys.
2. Sort in ascending order.
3. Assign the smallest key rank 0, the next rank 1, ...
4. Use ranks as indices into an array, Fenwick tree, or segment tree.

Example:

~~~text
Original keys: [-1000000, 7, 500, 9000000000]
Rank:          [0,        1, 2,   3]
~~~

Coordinate compression takes O(n log n) time and O(n) space to sort and store the mapping. It preserves comparison order, yet discards arithmetic distance: two keys differing by 1 and two keys differing by billions can both become adjacent ranks. If the problem needs true interval lengths, retain original keys or interval weights.

## 17. Examples of Choosing Structures by n, U, and w

Suppose n = 100,000:

| Key Universe | U | Approximate w | Structures to Consider |
| --- | ---: | ---: | --- |
| 0..200,000 | 200,001 | 18 bits | Bitset, sparse set, counting sort |
| 0..1,000,000,000 | 1,000,000,001 | 30 bits | Hash set, radix sort; bitset if 119 MiB is acceptable |
| 0..2^64-1 | 2^64 | 64 bits | Hash set, balanced BST, radix sort |
| 4096-bit integers | Huge | 4096 bits | Hash set/BST with width-scaled hash/compare; multi-pass radix |

With a 30-bit universe, a bitset needs roughly 125 MB of raw bit data; a 64-bit direct-address array needs roughly 8 GB; counting sort could need one billion counters. A hash set scales with n and is therefore much more practical with only 100,000 keys.

These numbers are order-of-magnitude estimates. Actual memory also depends on element types, capacity, allocator, cache, and runtime overhead.

## 18. Common Mistakes in Cost Analysis

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Looking only at n, ignoring U | Picking an overly large direct array | Compute U and ratio n/U |
| Equating U with w | Miscalculating bits or memory | U is roughly 2^w; w is bit count |
| Assuming every integer has O(1) cost | Underestimating big-integer hash/compare | Use t = ceil(w/W) |
| Ignoring initialization cost | Counting only post-allocation operations | Account for O(U) when creating direct arrays |
| Using counting sort with huge R | Wastes O(R) space and time | Consider radix sort or comparison sort |
| Choosing radix digit size too large | Count array 2^r grows rapidly | Choose r according to cache and memory |
| Using an unstable radix pass | LSD results can be wrong | Preserve relative order within each pass |
| Using negative keys directly as indices | Accesses wrong slots | Use offset `x-L` |
| Compressing coordinates and forgetting reverse map | Cannot recover original keys | Keep the sorted key array |
| Treating hash set O(1) as worst-case | Overly optimistic estimates | State expected and hash assumptions clearly |
| Ignoring overhead and cache effects | Unrealistic memory/time predictions | Benchmark on realistic workloads |

Additionally, check for overflow when computing `H-L+1`, `x-L`, or allocation sizes in languages with fixed-width integers. Validate key bounds before array access.

## 19. Workflow for Choosing a Structure by Workload

When facing an integer-key problem, analyze in order:

1. **Count n:** how many keys are stored?
2. **Identify the universe:** do keys lie in [L,H] or the full w-bit universe?
3. **Compute U:** for a contiguous universe, `U = H-L+1`.
4. **Compute w:** `w = ceil(log2 U)`; determine whether keys fit in a machine word W.
5. **Choose membership:** direct addressing/bitset if U is small; sparse set if dense iteration is needed; hash set if U is large relative to n.
6. **Choose ordered queries:** balanced BST or integer-specific structure if predecessor/successor is needed.
7. **Choose sorting algorithm:** counting sort when R is small; radix sort when w is finite and range is wide; comparison sort for general cases.
8. **Include bit costs:** if w > W, add multi-word read/hash/compare costs.
9. **Estimate memory:** distinguish words, bits, O(U), O(n), and practical overhead.
10. **Benchmark:** measure real data, n/U ratio, key distribution, and operation frequencies.

## 20. Self-Check Questions and Exercises

1. What three quantities do n, U, and w represent?
2. Why can two sets with the same n but different U require different structures?
3. Why does direct addressing have O(1) membership yet O(U) space?
4. How many bytes does a bitset need to represent U states?
5. How does a sparse set differ from a direct-address table when iterating active elements?
6. Why does a hash set have O(1) expected time yet O(n) worst case?
7. When w exceeds W, why can hashing and comparing keys cost O(ceil(w/W))?
8. For which universes is counting sort with O(n+R) time suitable?
9. How many passes does radix sort with r-bit digits require?
10. Why must every pass of LSD radix sort be stable?
11. How does predecessor differ from membership?
12. Why can a van Emde Boas tree take O(U) space despite O(log w) queries?
13. Which property does coordinate compression preserve and which information does it lose?
14. If n is small while U = 2^64, which structures should be avoided?
15. Why can an algorithm with fewer word operations still be slower in practice?

**Short Exercises**

- A set has 500 IDs in range 0..999. Determine n, U, w and compute minimum bitset bytes.
- A set has 1,000 keys in [0,10^9). Explain why a direct-address table and counting sort are unsuitable.
- With 64-bit keys and 8-bit digits, compute the number of radix sort passes.
- For universe [-20,30], write the offset formula mapping keys to array indices.
- A system needs membership, predecessor, and range queries. Compare a hash set with a balanced BST.

**Key Takeaways:** n measures actual elements, U measures possible keys, w measures key bit width, and W is machine word width. Direct addressing/bitsets give O(1) operations with space by U; hash sets give space by n and O(1) expected operations; counting sort depends on n+R; radix sort depends on passes by w. When keys exceed one word, hashing and comparison costs also depend on the number of words read. Always analyze n, U, w, W, and memory budget before choosing a structure.
