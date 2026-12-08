# Setting, Clearing, Testing, and Iterating Over Set Bits

## 1. Problem: Managing a Set of States Using Bits

Suppose a service has 128 features numbered from 0 to 127. Each account can enable or disable each feature. We need quick answers to four questions:

1. **Set bit:** turn on the feature at position i.
2. **Clear bit:** turn off the feature at position i.
3. **Test bit:** is the feature at position i currently enabled?
4. **Iterate over set bits:** list exactly the positions whose value is 1.

We could use a boolean array, an index set, or a **bit sequence / bitset**. A bitset represents each state with a single bit, making it well suited when positions lie within a **known non-negative integer universe** and the number of positions can be fairly large.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; analyzing invariants, operations, time complexity, and space complexity to select suitable structures. Within the **Strings and Bit Sequences** chapter, this lesson clarifies how bit representations optimize state storage as well as the conditions under which operations are truly efficient.

**Learning objectives:** After this lesson, you will be able to represent an index set using bits; write set, clear, and test operations accurately; explain both scanning all positions and iterating only over `1` bits; use the **lowbit** technique; analyze costs on one machine word and multi-word bitsets; and avoid mistakes involving indices, widths, signed types, and trailing padding bits.

## 2. Representation Model: Position i Maps to Bit i

Suppose there are U valid positions: \(0,1,\ldots,U-1\). Setting bit i to 1 means element i **belongs to the set**; setting it to 0 means element i **does not belong to the set**.

In a non-negative integer M, bit i is the coefficient of \(2^i\) in its binary representation. For example:

~~~text
Bit index:      7  6  5  4  3  2  1  0
Bit value:      0  0  1  0  1  0  1  0
                \______M = 00101010₂____/

Active positions: {1, 3, 5}
Integer value: 2¹ + 2³ + 2⁵ = 42
~~~

**Convention in this lesson:** bits are 0-indexed, where bit 0 is the least significant bit (LSB). A bit sequence stored across multiple machine words keeps this same logical index convention, regardless of hardware byte ordering in memory.

Two common storage forms:

| Form | Idea | When suitable? |
| --- | --- | --- |
| **Bitmask in a single integer** | Use bitwise ops on one integer value | Status flags, small index sets, fast union/intersection |
| **Multi-word bitset** | Split U bits across 32/64-bit words or equivalent | Large index universe, per-bit access in compact memory |

In a multi-word bitset with **w bits per word**, index i corresponds to:

\[
\operatorname{wordIndex}(i)=\left\lfloor i/w\right\rfloor,
\qquad
\operatorname{bitOffset}(i)=i\bmod w.
\]

For instance, with w = 64, position 70 lies in **word 1**, at **offset 6**, since \(70=1\cdot64+6\). With U = 130, we need \(\lceil130/64\rceil=3\) words; the last word holds only two valid logical bits (positions 128 and 129).

## 3. Foundational Invariants Before Every Operation

A bitset of logical size U must uphold three invariants:

1. **Index domain:** only \(0\le i<U\) is accepted.
2. **Bit value:** each position represents exactly one state, 0 or 1.
3. **Out-of-range bits:** bits at position U and above must never appear in logical results; in multi-word storage, excess bits in the final word must stay 0 or be masked during operations.

For a mask in a non-negative integer, we can define:

\[
\text{validMask}=(1\ll U)-1,\qquad
0\le M\le\text{validMask}.
\]

Here \(\ll\) is left shift. For U = 8, `validMask` equals `0b11111111`. If an operation can produce bits outside the range, constrain it via:

\[
M\leftarrow M\ \&\ \text{validMask}.
\]

When using a bitset as a set, `set` and `clear` **do not alter U**; they only update membership at a valid position. Increasing the count of allowed positions is a separate **resize** operation.

## 4. Four Core Operations

Given non-negative mask M and valid index i, construct a **single-bit mask**:

\[
b=1\ll i.
\]

Mask b has 1 solely at bit i and 0 everywhere else.

| Operation | Formula | Explanation |
| --- | --- | --- |
| **Set i** | \(M\leftarrow M\ \vert\ b\) | OR sets bit i to 1, leaving other bits unchanged |
| **Clear i** | \(M\leftarrow M\ \&\ \sim b\) | AND with NOT(b) sets bit i to 0 |
| **Test i** | \((M\ \&\ b)\ne0\) | Non-zero result when bit i is set |
| **Toggle i** (extension) | \(M\leftarrow M\ \oplus\ b\) | XOR flips only bit i |

Symbols \(\vert\), \(\&\), \(\sim\), and \(\oplus\) denote OR, AND, NOT, and XOR, respectively.

### 4.1. Set Bit: OR with Mask

~~~text
M      = 0010 0010  (bits 1 and 5 set)
1 << 3 = 0000 1000
M | b  = 0010 1010  (bits 1, 3, 5 set)
~~~

If bit i is already 1, setting it again **does not change the result**. This property is **idempotent**: `set(set(M, i), i) = set(M, i)`. `set` is **not toggle**.

### 4.2. Clear Bit: AND with Complement of Mask

~~~text
M       = 0010 1010
1 << 3  = 0000 1000
~b      = 1111 0111  (illustrated over exactly 8 bits)
M & ~b  = 0010 0010
~~~

If bit i was already 0, clearing it likewise **does not change the result**. Clearing must leave all other bits untouched.

**Common pitfall:** In Python, integers are not fixed at 8, 32, or 64 bits. Applying NOT to a positive integer returns a negative integer under infinite-width two's complement semantics. Using **M & ~(1 << i)** still clears the right bit on a non-negative M; however, to **complement an entire U-bit sequence**, you must mask with `validMask` rather than treating `NOT(M)` directly as a finite bitset.

### 4.3. Test Bit: AND Then Compare with 0

~~~text
M      = 0010 1010
1 << 5 = 0010 0000
M & b  = 0010 0000  -> non-zero: bit 5 is on

1 << 4 = 0001 0000
M & b  = 0000 0000  -> zero: bit 4 is off
~~~

Testing **does not modify M**. If a boolean state is needed, compare against 0 or convert to `bool` so a mask value (like 32) is not confused with boolean 1.

### 4.4. Toggle Differs from Set and Clear

Toggle flips 0 to 1 and 1 to 0. Toggle is useful for switches yet **never substitutes for set** when the requirement is "ensure bit i is enabled." Calling toggle twice restores the original state; calling set twice leaves the bit enabled.

## 5. Python Example: A Fixed-Size Bitset Class

Python supports non-negative integers of arbitrary bit length limited only by memory. We can use an integer as a mask while **checking indices** so out-of-range bits are never enabled accidentally.

~~~python
class FixedBitSet:
    def __init__(self, size: int):
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise ValueError("size must be a non-negative integer")
        self._size = size
        self._bits = 0

    def _check(self, index: int) -> None:
        if (not isinstance(index, int) or isinstance(index, bool)
                or not 0 <= index < self._size):
            raise IndexError("bit index out of range")

    def set(self, index: int) -> None:
        self._check(index)
        self._bits |= 1 << index

    def clear(self, index: int) -> None:
        self._check(index)
        self._bits &= ~(1 << index)

    def test(self, index: int) -> bool:
        self._check(index)
        return bool(self._bits & (1 << index))

    def count(self) -> int:
        return self._bits.bit_count()

    def active_indices(self):
        # Yield indices of set bits in ascending order.
        remaining = self._bits
        while remaining:
            lowest = remaining & -remaining
            yield lowest.bit_length() - 1
            remaining &= remaining - 1

flags = FixedBitSet(12)
flags.set(1)
flags.set(5)
flags.set(10)
flags.set(5)                   # Setting an already-set bit: no change

assert flags.test(1) is True
assert flags.test(4) is False
assert flags.count() == 3
assert list(flags.active_indices()) == [1, 5, 10]

flags.clear(5)
assert flags.count() == 2
assert list(flags.active_indices()) == [1, 10]
~~~

**What to observe:** This structure does not preallocate a boolean object per index. `_bits` stores the binary value; `_size` constrains the index domain. `active_indices` iterates **only the bits equal to 1**, skipping off positions.

In Python, operations on huge integers process multiple internal "limbs", so do not label every shift/AND/OR on arbitrary-length integers as O(1). Precise analysis appears in the complexity section.

## 6. Iterating Over Set Bits: Two Strategies

Let U be the number of possible positions and k be the number of set bits, with \(0\le k\le U\).

### 6.1. Simple Approach: Check Every Position

~~~python
def active_by_scanning(mask: int, size: int):
    for index in range(size):
        if mask & (1 << index):
            yield index

assert list(active_by_scanning(0b00101010, 8)) == [1, 3, 5]
~~~

Advantage: easy to read and reason about, and suitable when you need **to inspect both 0 and 1 bits**. Disadvantage: loops over all **U positions** even if only a single bit is set. Under a constant-cost bit-check model, the loop executes O(U) checks.

### 6.2. Iterating Only Over `1` Bits: Stripping the Lowest Set Bit

Two key identities for **M > 0**:

\[
\operatorname{lowbit}(M)=M\ \&\ (-M),
\]

\[
\operatorname{removeLowbit}(M)=M\ \&\ (M-1).
\]

`lowbit` isolates **the lowest-positioned `1` bit**. The second expression clears **that exact lowest `1` bit** while keeping all higher `1` bits intact.

~~~text
M            = 1011 0000  (bits 4, 5, 7 set)
M - 1        = 1010 1111
M & (M - 1)  = 1010 0000  (bit 4 turned off)

M & (-M)     = 0001 0000  (lowbit at position 4)
~~~

Algorithm:

1. While M is non-zero, a lowest `1` bit exists.
2. Find the position of `lowbit`.
3. Emit that position.
4. Clear the processed bit via AND with `M - 1`.
5. Repeat until M equals 0.

~~~python
def iter_set_bits(mask: int):
    if mask < 0:
        raise ValueError("mask must be non-negative")

    while mask:
        lowest = mask & -mask
        index = lowest.bit_length() - 1
        yield index
        mask &= mask - 1

assert list(iter_set_bits(0b10110000)) == [4, 5, 7]
assert list(iter_set_bits(0)) == []
~~~

**Loop invariant:** Each iteration clears exactly **one set bit**, leaving unprocessed set bits untouched; thus the iteration count **equals k**. Indices are emitted in ascending order. On a fixed-width machine word where AND, subtraction, and trailing-zero lookup are constant-time, iteration takes O(k) time once the mask is in hand.

With **Python arbitrary-precision integers**, iteration count is still k, yet each integer operation's cost can depend on the number of machine words representing `mask`. Hence do not assume actual **wall-clock runtime is always O(k)** independent of U.

### 6.3. Why Skip Checking `0` Bits?

When a caller only needs the **list of enabled features**, looping from 0 to U - 1 wastes many checks, especially when U is large and k is small. `lowbit` logically skips runs of 0s directly. When building a **U-length boolean array** or inspecting every position, scanning all U positions remains appropriate.

## 7. C++20: Working with a 64-Bit Word

On a **uint64_t**, valid indices are 0 through 63. Use **unsigned types** and explicitly typed masks to avoid signed-shift bugs.

~~~cpp
#include <bit>
#include <cassert>
#include <cstdint>
#include <vector>

std::vector<unsigned> active_bits(std::uint64_t mask) {
    std::vector<unsigned> result;
    while (mask != 0) {
        // Call only after verifying mask is non-zero.
        const unsigned index = std::countr_zero(mask);
        result.push_back(index);
        mask &= mask - std::uint64_t{1};
    }
    return result;
}

int main() {
    std::uint64_t flags = 0;
    const unsigned i = 5; // Index must be less than 64.
    const std::uint64_t bit = std::uint64_t{1} << i;

    flags |= bit;                          // Set
    assert((flags & bit) != 0);            // Test
    flags &= ~bit;                         // Clear
    assert((flags & bit) == 0);

    flags |= std::uint64_t{1} << 1;
    flags |= std::uint64_t{1} << 3;
    flags |= std::uint64_t{1} << 60;
    assert((active_bits(flags) ==
            std::vector<unsigned>{1, 3, 60}));
    assert(std::popcount(flags) == 3);
}
~~~

**std::countr_zero** counts consecutive trailing zero bits from the least significant end; on a non-zero number, this equals the **index of the lowest `1` bit**. In C++20 it resides in `<bit>`. **std::popcount** counts `1` bits.

**Critical trap:** Shifting a 64-bit integer by 64 or more positions is undefined behavior in C++, so always check **i < 64** before building a mask. Avoid `1 << i` where `1` is a signed `int` shifted into high bits; prefer **std::uint64_t{1} << i**. In the example, `i` is fixed to 5 for illustration, whereas APIs accepting external `i` must validate thoroughly.

## 8. Multi-Word 64-Bit Bitsets: Handling Larger Domains

When U exceeds 64, one option is an array of **uint64_t** words, each holding 64 positions. Position i has:

- Word index: **i / 64**.
- In-word position: **i % 64**.
- In-word mask: **uint64_t{1} << (i % 64)**.

The C++20 code below illustrates `set`, `clear`, `test`, and iterating over set bits. All mutations check indices so bits outside logical domain U are never turned on.

~~~cpp
#include <bit>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <vector>

class BitSet {
    std::size_t size_;
    std::vector<std::uint64_t> words_;

    void check(std::size_t i) const {
        if (i >= size_) {
            throw std::out_of_range("bit index");
        }
    }

public:
    explicit BitSet(std::size_t size)
        : size_(size),
          words_(size / 64 + (size % 64 != 0), 0) {}

    void set(std::size_t i) {
        check(i);
        words_[i / 64] |= std::uint64_t{1} << (i % 64);
    }

    void clear(std::size_t i) {
        check(i);
        words_[i / 64] &= ~(std::uint64_t{1} << (i % 64));
    }

    bool test(std::size_t i) const {
        check(i);
        return (words_[i / 64] &
                (std::uint64_t{1} << (i % 64))) != 0;
    }

    std::vector<std::size_t> active_indices() const {
        std::vector<std::size_t> result;
        for (std::size_t w = 0; w < words_.size(); ++w) {
            std::uint64_t value = words_[w];
            while (value != 0) {
                const auto offset = std::countr_zero(value);
                result.push_back(w * 64 + offset);
                value &= value - std::uint64_t{1};
            }
        }
        return result;
    }
};

int main() {
    BitSet flags(130);
    flags.set(0);
    flags.set(64);
    flags.set(129);
    assert(flags.test(64));
    assert((flags.active_indices() ==
            std::vector<std::size_t>{0, 64, 129}));

    flags.clear(64);
    assert(!flags.test(64));
    assert((flags.active_indices() ==
            std::vector<std::size_t>{0, 129}));
}
~~~

**Key traits:**

- U = 130 uses three 64-bit words, avoiding a separate boolean object per position.
- Each valid `set`/`clear`/`test` accesses **one word** and performs one bitwise update/read.
- Iteration scans words sequentially and loops only for set bits inside each word; zero-valued words are skipped immediately.
- No bits beyond U are introduced by public mutations. If raw bytes are loaded from disk or produced by a whole-word NOT, **mask off trailing excess bits in the final word** before iterating.

This is a structural illustration; standard libraries offer optimized implementations such as **std::bitset<N>** when N is a compile-time constant, or Java's **BitSet** when dynamic growth is needed.

## 9. Time and Space Complexity

Let:

- U: number of logical bit positions.
- w: bits per machine word (e.g., 64).
- W = \(\lceil U/w\rceil\): number of stored words.
- k: number of set bits.

Assuming operations on a **single w-bit machine word** cost O(1):

| Operation | Single word, U ≤ w | W-word bitset | Notes |
| --- | --- | --- | --- |
| Set one bit | O(1) | O(1) | Locate word and OR with mask |
| Clear one bit | O(1) | O(1) | AND with mask complement |
| Test one bit | O(1) | O(1) | Read one word and AND |
| Scan every position | O(U) checks | O(U) checks | Must read 0s too if visiting all |
| Iterate only `1` bits | O(k) with lowbit | O(W + k) | Multi-word bitset still visits empty words unless indexed |
| Count `1` bits | O(1) with hardware word popcount | O(W) | Scan W words summing popcounts |
| Clear all bits | O(1) for one word | O(W) | Zero out all words |
| Bit storage memory | O(1) word | O(W) words, i.e., O(U) bits | Excludes metadata/allocator overhead |

**Python note:** Arbitrary-width integers are not fixed machine words. Shifts, ORs, ANDs, subtractions, and bit counts on huge integers scale with internal limb count; therefore, the O(1) column **does not carry over verbatim** to Python masks spanning millions of bits. The Python snippets above illustrate the algorithm and iteration count accurately, while time complexity must be judged under a multi-word integer model.

### 9.1. Calculating Memory Cost

A dense bitset stores at least ~U data bits, or **U/8 bytes** before word-alignment rounding and metadata. For example, 1,000,000 positions take about 125,000 raw data bytes (excluding overhead).

Meanwhile, a boolean array or hash set of indices can consume several bytes per entry depending on language and runtime. However, **if U is gigantic and only a handful of positions are active**, allocating a full bitset wastes space; a hash set of the k indices or a sparse bitset is better.

### 9.2. Sparse Versus Dense Traversal

- **Dense data:** k is close to U; word-level scanning and popcount fit well, and bitsets save space.
- **Sparse data on a small domain:** `lowbit` skips 0 bits directly, executing only k inner iterations.
- **Ultra-sparse data on a massive domain:** scanning W empty words still costs O(W); a hash set or compressed/sparse bitset makes more sense.

## 10. Set Operations on Bitsets

When a bitset represents a set of indices, bitwise ops represent set operations:

| Set operation | Mask formula | Example use |
| --- | --- | --- |
| **Union A ∪ B** | A OR B | Combined permissions granted across two groups |
| **Intersection A ∩ B** | A AND B | Permissions present in both groups |
| **Difference A \ B** | A AND NOT B | Permissions in A missing from B |
| **Symmetric difference A △ B** | A XOR B | Permissions in exactly one of the two groups |
| **Complement in domain U** | NOT A AND validMask | Positions currently off |

~~~python
size = 8
valid_mask = (1 << size) - 1
a = 0b00101010  # {1, 3, 5}
b = 0b00110010  # {1, 4, 5}

assert list(iter_set_bits(a | b)) == [1, 3, 4, 5]
assert list(iter_set_bits(a & b)) == [1, 5]
assert list(iter_set_bits(a & ~b)) == [3]
assert list(iter_set_bits(a ^ b)) == [3, 4]
assert list(iter_set_bits((~a) & valid_mask)) == [0, 2, 4, 6, 7]
~~~

**Precondition:** Both bitsets must use the **exact same index → meaning mapping** and identical logical sizes (or explicit alignment rules). If bit 3 means "admin" in A yet "view reports" in B, bitwise AND/OR is syntactically valid yet semantically meaningless.

## 11. Common Mistakes

### 11.1. Confusing Index with Mask

When i = 5, the mask is \(1\ll5=32\), **not 5**. Writing `M OR 5` sets positions 0 and 2, not position 5.

### 11.2. Out-of-Bounds Access and Shifting Beyond Width

A U-position bitset accepts i only in `0` to `U - 1`. In C++ `uint64_t`, shifting left by 64 or more is undefined behavior. In Python, `1 << 64` is valid syntax yet **still out of domain** if the bitset has U = 64.

### 11.3. Using Negative Integers as Unbounded Bitsets

Python defines NOT in infinite-width two's complement: `NOT(0) = -1`, effectively infinite `1` bits under AND. To negate within a U-bit domain, always constrain with **validMask**:

~~~python
size = 8
bits = 0b00001010
complement = (~bits) & ((1 << size) - 1)
assert complement == 0b11110101
~~~

### 11.4. Confusing Set-Bit Iteration with Full-Domain Iteration

`lowbit` iteration returns only **enabled positions**. It emits nothing for `0` bits, does not guarantee a U-element output, and does not fit callers expecting states at every index.

### 11.5. Forgetting to Mask Excess Bits in the Final Word

A bitset with U = 70 stored in two 64-bit words leaves 58 **out-of-domain** bits in the second word. After NOT, loading binary buffers, or merging bitsets, ensure those bits are zeroed before counting or iterating; otherwise, indices past 69 can appear.

### 11.6. Confusing Bit Order with Byte Order

"Bit i" in algorithms is the position with weight \(2^i\). How a machine word is laid out as bytes in RAM or over a network involves **endianness** and serialization protocols. When exchanging bitsets across systems, agree on logical bit count, bit indexing, and byte order—never transmit raw memory blindly assuming both sides interpret it identically.

### 11.7. Mutating the Same Bitset from Multiple Threads

Two threads calling set/clear on **the same word** can lose updates if read-modify-write is unsynchronized. When sharing bitsets concurrently, use locks or appropriate atomic operations by design; syntactic bitwise operators are not implicitly atomic updates.

## 12. Choosing a Data Structure for a Specific Problem

| Requirement | Typically suitable structure | Why |
| --- | --- | --- |
| A few dozen status flags with 0-based IDs | Single 32/64-bit mask | Set/clear/test and union/intersection are very compact |
| Millions of contiguous positions, many possibly set | Multi-word bitset | Roughly one bit per position |
| Huge ID space with very few active IDs | Hash set or sparse bitset | Avoids allocating U bits |
| Need to look up objects by ID with metadata | Hash map | Stores key–value pairs, not just boolean flags |
| Need to iterate IDs in ascending order | Bitset with `active_indices`, or ordered tree | Depends on domain size, density, and update mix |
| IDs are long strings with no pre-assigned integers | Hash set/map; or add ID → index mapping layer | Bitset requires a dense integer domain |
| Graph vertices are small integers | Bitset can represent `visited` | Reduces memory vs. a set in dense vertex ranges |

A bitset does not completely replace **arrays**, **hash tables**, or **graphs**. It efficiently stores a **boolean membership/flag set over indices**. When values are complex, relational, or insertion-ordered, other structures remain necessary.

## 13. Integrated Example: Visited Set in Graph Traversal

For a graph with vertices 0 through U - 1, BFS/DFS needs a **visited** set. When U is known and manageable, a bitset marks visited vertices while a queue maintains BFS traversal order.

~~~python
from collections import deque

def bfs_with_bitset(graph, start, vertex_count):
    if not 0 <= start < vertex_count:
        raise ValueError("invalid start vertex")
    visited = FixedBitSet(vertex_count)
    pending = deque([start])
    visited.set(start)
    order = []

    while pending:
        u = pending.popleft()
        order.append(u)
        for v in graph[u]:
            if not 0 <= v < vertex_count:
                raise ValueError("adjacent vertex out of range")
            if not visited.test(v):
                visited.set(v)
                pending.append(v)
    return order, list(visited.active_indices())

graph = [[1, 2], [3], [3], []]
order, seen = bfs_with_bitset(graph, 0, 4)
assert order == [0, 1, 2, 3]
assert seen == [0, 1, 2, 3]
~~~

**Complexity note:** Adjacency-list BFS still inspects vertices and edges in O(V + E) time under an O(1) visited-check model. Swapping a hash set for a multi-word bitset mainly changes the **visited representation** and memory footprint; it does not eliminate edge traversal. With Python huge integer masks, bit test cost scales with mask size, so never apply O(1) mechanically for arbitrary V.

## 14. Practice Exercises and Hints

### Exercise 1 — Set, Clear, and Test

Start with mask `0b00101010` in an 8-bit domain. Perform sequentially: `set(4)`, `clear(1)`, `test(5)`, `test(1)`. Write the binary mask and set of enabled positions after each step.

**Hint:** Initially `{1, 3, 5}`; after `set(4)`, `{1, 3, 4, 5}`; after `clear(1)`, `{3, 4, 5}`. `test(5)` is true and `test(1)` is false.

### Exercise 2 — Iterating with Lowbit

Given `M = 0b10110000`, trace `lowbit` and `M` after clearing the lowest set bit at each step. How many loop iterations run?

**Hint:** Positions are 4, 5, 7; iteration count equals the number of `1` bits, which is 3.

### Exercise 3 — Multi-Word Bit Sequences

A bitset has U = 130 with 64-bit words. Find `wordIndex` and `bitOffset` for positions 0, 63, 64, 65, and 129. How many words are needed, and how many excess bits exist in the final word?

**Hint:** Three words; offsets are 0, 63, 0, 1, and 1 respectively. The final word has two valid bits, leaving 62 excess bits.

### Exercise 4 — Complement in a Finite Domain

Given U = 6 and `M = 0b001011`, compute the set of **off** positions. Why is `NOT(M)` alone insufficient in Python?

**Hint:** On bits are 0, 1, 3; off bits are 2, 4, 5. You must AND with `validMask = 0b111111` to strip out-of-domain bits.

### Exercise 5 — Comparing Bitset and Hash Set

Two systems have IDs from 0 to 10 million. System A has most IDs active; System B has only ~100 IDs active. For set/test/iterate-active-IDs workloads, suggest a structure for each system and name what to measure.

**Hint:** A suits a dense bitset; B suits a hash set or sparse bitset. Measure memory limits, query rate, ID mapping cost, and iteration overhead.

### Exercise 6 — Preserving Invariants

Implement `toggle(i)` and `clear_all()` for `FixedBitSet`. Include index validation and ensure no bits beyond U can be turned on.

**Hint:** `toggle` uses XOR with a single-bit mask; `clear_all` can reset `_bits` to 0.

### Exercise 7 — Graph Vertex Traversal

Replace BFS's visited set with a bitset for contiguous integer vertices. Test a graph containing unreachable vertices and a cycle, verifying no vertex is enqueued twice.

**Hint:** Mark `visited` immediately when **enqueuing**, not when dequeuing, to prevent duplicate enqueues along converging edges.

## 15. Pre-Flight Checklist for Bit Operations

1. **Index domain:** What is U, is it 0-based, and is every `i` validated?
2. **Types and widths:** Using `uint64_t`, word array, or arbitrary-length integer? Any risk of shifting past type width?
3. **Mask meaning:** Passing index `i` or value \(1\ll i\)?
4. **Invariants:** Do `set`/`clear`/`test` affect only bit `i` while out-of-domain bits remain 0?
5. **Iteration:** Need all positions, or only `1` bits? Does cost scale with U, W, or k?
6. **Complexity:** Assuming O(1) machine-word ops or using multi-word integers?
7. **Sparse vs. dense:** Is allocating U bits justified relative to a hash set of k indices?
8. **NOT operation:** Is complement masked to U bits in Python or final words?
9. **Storage/wire:** Have byte order, bit indexing, and logical length been agreed upon?
10. **Concurrent updates:** Is synchronization present if multiple threads modify the same word?

## 16. Self-Review and Summary

Answer for yourself: Why does OR set while AND-NOT clears? Why does `lowbit` iteration take k bit steps yet multi-word bitset traversal still costs O(W + k)? Why does a Python integer mask not automatically give O(1) operations when U is huge? When does a hash set outperform a dense bitset?

**Conclusion:** Setting, clearing, and testing bits are **localized single-position updates**; iterating over set bits can scan the domain or repeatedly strip the **lowest `1` bit**. When invariants over **indices, widths, and excess bits** hold, bitsets represent state sets compactly and power fast bulk set operations. Choosing among a single-word mask, multi-word bitset, and hash set must weigh **U, k, operation mix, time model, and memory limits**.
