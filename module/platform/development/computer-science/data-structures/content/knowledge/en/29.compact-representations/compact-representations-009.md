# Compressing Increasing Integer Lists and the Elias–Fano Representation

A sorted list of integers can be stored far more compactly than dedicating the same number of bits to every element. When numbers lie in a large universe yet there are relatively few elements, the gaps between values often carry more information than the absolute values themselves. **Elias–Fano** exploits that monotonicity by splitting each number into a fixed-width low part and a high part encoded in a unary bit vector.

Suppose we store n distinct integers in ascending order within the universe [0, U). Instead of storing n numbers with about log₂U bits each, Elias–Fano chooses l low bits per number and packs the high parts into a bit vector containing n `1` bits and some `0` bits. With l chosen near log₂(U/n), the representation takes roughly n log₂(U/n) + O(n) bits. This is a major advantage when the sequence is sparse within the key universe.

This lesson belongs to the **Compact Representations** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds a foundation in data structures through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/space complexity to choose the right structure. This lesson focuses on **compressing increasing integer lists and the Elias–Fano representation**, from low/high splitting, unary bit vectors, and `select` to recover high parts, to rank/select queries and storage costs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why an increasing integer list can compress better than an ordinary integer array.
2. Distinguish the value universe U from the element count n.
3. Split each number into low and high parts by l bits.
4. Encode the sequence of high parts using a unary bit vector.
5. Use select₁ to recover the high part of the i-th element.
6. Compute the bit budget and choose an appropriate l.
7. Implement a reference Elias–Fano encoder/decoder.
8. Explain random access, lower_bound, rank, and range queries.
9. Extend from strictly increasing sequences to non-decreasing sequences with duplicates.
10. Compare Elias–Fano with fixed-width packing, delta coding, varint, and bitsets.
11. Identify the overhead of select support and practical layouts.
12. Choose Elias–Fano when data is large, sparse, and requires ordered access.

## 2. Why Are Increasing Sequences Easy to Compress?

Consider the list:

```text
3, 5, 8, 9, 15, 18, 21, 24
```

Knowing the numbers are increasing tells us each subsequent value is no smaller than the preceding one. The sequence can be described by its initial value and the gaps:

```text
Values:  3, 5, 8, 9, 15, 18, 21, 24
Gaps:    3, 2, 3, 1,  6,  3,  3,  3
```

The gaps are typically smaller than the universe U. We can encode them with variable bit widths according to magnitude. Elias–Fano takes another path: it splits each value into low/high parts, then encodes the high parts in monotonic order. This supports indexed element access without decoding sequentially from the start as some delta coding schemes require.

## 3. Data Model and Notation

We start with a strictly increasing sequence of distinct integers:

\[
0\le x_0 < x_1 < \cdots < x_{n-1}<U.
\]

Where:

- n is the number of elements.
- U is the exclusive upper bound of the value universe; valid values lie in [0,U).
- l is the number of bits allocated to the low part.
- L=2^l is the size of each high-part bucket.

For example, if U=32, valid values range from 0 to 31. If n=8, the sequence has 8 distinct values out of a 32-element universe.

Strict monotonicity ensures n≤U. A later section covers how to transform non-decreasing sequences with duplicates into this form.

## 4. Choosing the Low Bit Width l

Elias–Fano chooses:

\[
l=\left\lfloor\log_2\frac{U}{n}\right\rfloor
\]

for n>0. In integer arithmetic, this can be computed as:

```python
low_bits = (universe // count).bit_length() - 1
```

If U/n is less than 2, l may equal 0; in that case no low bits are stored. Handle the empty sequence n=0 separately since U cannot be divided by n.

Because l is the low bit width, every element uses exactly l bits for `low`. This choice balances the two parts:

- Too large an l makes the low array consume many bits.
- Too small an l creates many high buckets, making the unary bit vector longer.

With l=floor(log₂(U/n)), we have roughly n≤U/2^l<2n. Hence the number of high buckets is O(n), bringing the total bit count to n log₂(U/n)+O(n).

## 5. Splitting a Number into Low and High

For each value xᵢ, define:

\[
low_i=x_i\bmod 2^l
\]

\[
high_i=\left\lfloor\frac{x_i}{2^l}\right\rfloor
\]

Equivalently, using bitwise operations:

```python
low = x & ((1 << low_bits) - 1)
high = x >> low_bits
```

The original value can be reconstructed via:

\[
x_i=high_i\cdot 2^l+low_i.
\]

Because l is the same for all elements, all low parts can be packed contiguously into a bit array of exactly n·l bits, without wasting a full machine word per number.

## 6. Low/High Splitting Example

With U=32, n=8:

\[
l=\lfloor\log_2(32/8)\rfloor=2.
\]

Hence L=4. Each number has 2 low bits; the remainder is high:

| i | xᵢ | 5-bit Binary | highᵢ | lowᵢ |
|---:|---:|---|---:|---:|
| 0 | 3 | 00011 | 0 | 3 |
| 1 | 5 | 00101 | 1 | 1 |
| 2 | 8 | 01000 | 2 | 0 |
| 3 | 9 | 01001 | 2 | 1 |
| 4 | 15 | 01111 | 3 | 3 |
| 5 | 18 | 10010 | 4 | 2 |
| 6 | 21 | 10101 | 5 | 1 |
| 7 | 24 | 11000 | 6 | 0 |

The low array is:

```text
low = [3, 1, 0, 1, 3, 2, 1, 0]
```

The high array is:

```text
high = [0, 1, 2, 2, 3, 4, 5, 6]
```

High remains non-decreasing. Elias–Fano leverages this property to encode high using a unary bit vector.

## 7. Unary Encoding for the High Part

Unary encoding represents a non-negative integer q as q `0` bits followed by one `1` bit:

```text
0 -> 1
1 -> 01
2 -> 001
3 -> 0001
4 -> 00001
```

If we simply concatenated separate unary codes for each highᵢ, we would get a bit sequence of length equal to the sum of highᵢ + n, which could be very large. Elias–Fano does not concatenate independent unary codes that way. Instead, it places the `1` bits in a shared bit vector at positions:

\[
p_i=high_i+i.
\]

The index i spaces out the `1` bits, preserving order and encoding the high values.

## 8. Constructing the High Bit Vector

Let B be the number of high buckets:

\[
B=\left\lceil\frac{U}{2^l}\right\rceil.
\]

Each highᵢ lies in [0,B). Create a bit vector H of length:

\[
|H|=n+B.
\]

Set a `1` bit at position pᵢ=highᵢ+i, using 0-based indexing. All remaining positions are `0` bits.

For the example high=[0,1,2,2,3,4,5,6], n=8, U=32, l=2:

\[
B=32/4=8,\qquad |H|=8+8=16.
\]

The `1`-bit positions are:

```text
i:       0  1  2  3  4  5  6  7
highᵢ:   0  1  2  2  3  4  5  6
pᵢ:      0  2  4  5  7  9 11 13

H index: 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15
H bit:   1 0 1 0 1 1 0 1 0 1  0  1  0  1  0  0
```

Bit vector H has exactly n `1` bits. The `0` bits represent the gaps between consecutive high values.

## 9. Recovering High with select₁

select₁(i) returns the position of the i-th `1` bit in H, with 0-based i. Since the i-th `1` bit was placed at:

\[
p_i=high_i+i,
\]

it follows that:

\[
high_i=select_1(H,i)-i.
\]

This is the key step allowing recovery of the high part without decoding from the beginning. If the bit vector supports efficient select₁, we can access highᵢ by index.

For the example:

| i | select₁(H,i) | highᵢ = select₁(H,i)-i |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 2 | 1 |
| 2 | 4 | 2 |
| 3 | 5 | 2 |
| 4 | 7 | 3 |
| 5 | 9 | 4 |
| 6 | 11 | 5 |
| 7 | 13 | 6 |

Once we have highᵢ and lowᵢ, we combine them to obtain xᵢ.

## 10. Full Decoding Formula

The element at index i is decoded as:

\[
x_i=(select_1(H,i)-i)\cdot 2^l+low_i.
\]

Procedure:

1. Check 0≤i<n.
2. Read lowᵢ from the packed bit array.
3. Compute highᵢ via select₁(H,i)-i.
4. Combine highᵢ and lowᵢ.

If select₁ and packed-low reads have suitable support, random access can achieve O(1) in the word-RAM model with words large enough to hold indices/values. If select support is merely a linear scan, actual time will be higher; the cost of auxiliary structures cannot be ignored.

## 11. Bit Count Analysis

The low parts use exactly:

\[
S_{low}=n\cdot l\text{ bits}.
\]

The high bit vector uses:

\[
S_{high}=n+\left\lceil\frac{U}{2^l}\right\rceil\text{ bits}.
\]

Core total:

\[
S=n\cdot l+n+\left\lceil\frac{U}{2^l}\right\rceil.
\]

With l=floor(log₂(U/n)), we have U/2^l<2n, so:

\[
S\le n\log_2(U/n)+3n+O(1).
\]

Thus, Elias–Fano uses:

\[
S=n\log_2(U/n)+O(n)\text{ bits}.
\]

This is the bit count of the low array and high bit vector, excluding the select index, headers, memory alignment, or metadata of a real implementation.

## 12. Comparison with Fixed-Width Packing

If each xᵢ is stored with a full w=ceil(log₂U) bits, the total is:

\[
S_{fixed}=n\lceil\log_2 U\rceil.
\]

Elias–Fano uses nearly:

\[
n\log_2(U/n)+O(n).
\]

When U is many times larger than n, log₂(U/n) is smaller than log₂U. For example, with U=2³² and n=2²⁰:

- Fixed-width needs about 32 bits/element.
- Elias–Fano has l around 12 low bits/element, plus about 2–3 amortized high bits.

The savings depend on sequence density and select-support overhead. For dense sequences, Elias–Fano may not significantly beat fixed-width packing.

## 13. Concrete Size Calculation Example

For the sequence:

```text
[3, 5, 8, 9, 15, 18, 21, 24]
```

We have U=32, n=8, l=2:

| Component | Bits |
|---|---:|
| Low: 8 × 2 | 16 |
| High bit vector: n + B = 8 + 8 | 16 |
| Elias–Fano core total | 32 |
| Fixed-width: 8 × 5 | 40 |

In this small example, the core representation saves 8 bits, or 20%, before accounting for select indices and storage overhead. On large datasets, fixed metadata is amortized over many elements so comparisons are more meaningful.

## 14. Random Access by Index

Elias–Fano is designed to access xᵢ by index i:

- Low part comes from the packed array.
- High part comes from select₁ on H.
- Combine the two parts to recover xᵢ.

If O(1) select₁ support is available, element access is O(1). Some implementations use select sampling or two-level rank/select structures to achieve constant time with small overhead.

With only a raw bit vector, finding the i-th `1` bit by scanning from the start takes O(|H|) in the worst case. Therefore, the O(1) complexity of Elias–Fano assumes select support, not merely the low/high splitting formula.

## 15. lower_bound and Predecessor

Because the sequence is stored in ascending order, we can find the first position with value ≥q by binary searching over `access`:

```text
LOWER_BOUND(q):
    left = 0
    right = n
    while left < right:
        middle = floor((left + right) / 2)
        if ACCESS(middle) < q:
            left = middle + 1
        else:
            right = middle
    return left
```

If `access` is O(1), `lower_bound` is O(log n). The returned position is also the number of elements smaller than q, i.e., rank(q) under the convention counting xᵢ<q.

The predecessor of q is the largest element smaller than q, if it exists; obtained via ACCESS(rank(q)-1). The successor is the smallest element greater than or equal to q, if rank(q)<n.

## 16. Range Queries

The number of elements in the half-open interval [a,b) is:

\[
count([a,b))=rank(b)-rank(a).
\]

Where rank(q) is the number of elements smaller than q. If rank is computed via binary search over O(1) access, range count queries take O(log n).

To enumerate all elements in the range:

1. Compute i=rank(a).
2. Read xᵢ, xᵢ₊₁,... sequentially until xⱼ≥b or the end of the sequence is reached.

The time is O(log n+k), where k is the number of output elements, assuming each access is O(1).

## 17. Sequences with Duplicate Elements

The basic model requires strictly increasing values. If a sequence is non-decreasing and has duplicates, transform it via:

\[
y_i=x_i+i.
\]

Because xᵢ≤xᵢ₊₁:

\[
y_{i+1}=x_{i+1}+i+1>x_i+i=y_i.
\]

Hence y is strictly increasing. If xᵢ lies in [0,U), then yᵢ lies in [0,U+n), so y can be encoded with Elias–Fano using universe U'=U+n. When reading back, recover xᵢ=yᵢ-i.

Example:

```text
x = [4, 4, 7, 7, 7]
i = [0, 1, 2, 3, 4]
y = [4, 5, 9, 10, 11]

Decoding:
xᵢ = yᵢ - i
```

This transformation preserves both order and multiplicities. However, the universe is larger, so compression cost may increase slightly.

## 18. Reference Python Implementation

The following code stores low parts in a packed `bytearray` and the high bit vector in a Python integer. It accurately demonstrates encoding/decoding and input validation. The `select1` method uses repeated clearing of the lowest set bit, taking O(i) steps for the i-th access; this is an educational implementation without the O(1) select index of a specialized succinct library.

```python
class EliasFano:
    """Reference Elias-Fano encoder for strictly increasing integers.

    Universe is exclusive: every value must satisfy 0 <= x < universe.
    The high bitvector is represented by bit positions in a Python int.
    """

    def __init__(self, values, universe):
        if (not isinstance(universe, int)
                or isinstance(universe, bool)
                or universe < 0):
            raise ValueError("universe must be a non-negative integer")

        data = list(values)
        for value in data:
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError("all values must be integers")
            if not 0 <= value < universe:
                raise ValueError("value is outside the universe")

        if any(data[i - 1] >= data[i] for i in range(1, len(data))):
            raise ValueError("values must be strictly increasing")

        self.n = len(data)
        self.universe = universe

        if self.n == 0:
            self.low_bits = 0
            self.low_mask = 0
            self.low = bytearray()
            self.bucket_count = 0
            self.high_length = 0
            self.high_bits = 0
            return

        if universe < self.n:
            raise ValueError("strict sequence requires universe >= count")

        self.low_bits = (universe // self.n).bit_length() - 1
        self.low_mask = (1 << self.low_bits) - 1
        self.low = bytearray(
            (self.n * self.low_bits + 7) // 8
        )

        bucket_width = 1 << self.low_bits
        self.bucket_count = (
            universe + bucket_width - 1
        ) // bucket_width
        self.high_length = self.n + self.bucket_count
        self.high_bits = 0

        for index, value in enumerate(data):
            low_value = value & self.low_mask
            high_value = value >> self.low_bits
            self._write_low(index, low_value)
            unary_position = high_value + index
            self.high_bits |= 1 << unary_position

    def _write_low(self, index, value):
        width = self.low_bits
        if width == 0:
            return

        bit_position = index * width
        byte_index = bit_position // 8
        shift = bit_position % 8
        byte_count = (shift + width + 7) // 8

        chunk = int.from_bytes(
            self.low[byte_index:byte_index + byte_count],
            "little",
        )
        chunk |= value << shift
        self.low[byte_index:byte_index + byte_count] = chunk.to_bytes(
            byte_count, "little"
        )

    def _read_low(self, index):
        width = self.low_bits
        if width == 0:
            return 0

        bit_position = index * width
        byte_index = bit_position // 8
        shift = bit_position % 8
        byte_count = (shift + width + 7) // 8
        chunk = int.from_bytes(
            self.low[byte_index:byte_index + byte_count],
            "little",
        )
        return (chunk >> shift) & self.low_mask

    def select1(self, index):
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("select index must be an integer")
        if not 0 <= index < self.n:
            raise IndexError("select index out of range")

        remaining = self.high_bits
        for _ in range(index):
            remaining &= remaining - 1

        if remaining == 0:
            raise ValueError("corrupt high bitvector")
        return (remaining & -remaining).bit_length() - 1

    def access(self, index):
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("index must be an integer")
        if not 0 <= index < self.n:
            raise IndexError("index out of range")

        high_value = self.select1(index) - index
        low_value = self._read_low(index)
        return (high_value << self.low_bits) | low_value

    def to_list(self):
        return [self.access(i) for i in range(self.n)]

    @property
    def core_bits(self):
        return self.n * self.low_bits + self.high_length


values = [3, 5, 8, 9, 15, 18, 21, 24]
encoded = EliasFano(values, universe=32)

print(encoded.low_bits)
# 2
print(encoded.to_list())
# [3, 5, 8, 9, 15, 18, 21, 24]
print(encoded.core_bits)
# 32
```

The class above holds the high bit vector in a Python integer to illustrate bit positions. Python integers carry their own header and limbs; therefore one cannot simply divide `core_bits` by 8 and treat it as the exact RSS byte count of the object. A production implementation typically uses a word/byte array for H and a dedicated select structure.

The loop in `select1` clears the lowest set bit i times. Viewing each bit-vector operation as one step, the cost is O(i) steps; with arbitrary-precision Python integers, each AND/subtraction also depends on the integer's limb count. Thus this is reference code for understanding the encoding and round-trip behavior, not an implementation achieving O(1) access bounds.

## 19. Implementing lower_bound on Top of Access

Given indexed access, binary search can be written independently of the storage layout:

```python
def lower_bound(encoded, query):
    left = 0
    right = encoded.n

    while left < right:
        middle = (left + right) // 2
        if encoded.access(middle) < query:
            left = middle + 1
        else:
            right = middle
    return left


def rank(encoded, query):
    return lower_bound(encoded, query)


def contains(encoded, query):
    index = lower_bound(encoded, query)
    return (
        index < encoded.n
        and encoded.access(index) == query
    )
```

With the reference implementation above, each access incurs O(i) for `select1`, so binary search does not achieve true O(log n). When `select1` is replaced by a structure supporting O(1), `lower_bound`/`rank`/`contains` run in O(log n) time.

## 20. Accelerating with Select Support

The high bit vector has n `1` bits and O(n) total bits under the proper choice of l. A select structure can be added by:

- Partitioning `1`-bit occurrences into blocks.
- Storing the position of the first `1` bit in each block.
- Scanning within the block to locate the target `1` bit.
- For overly sparse or overly dense blocks, using a secondary index level.

A succinct select structure can support O(1) select₁ with asymptotically small overhead relative to the bit vector. Specific layouts depend on word size, block size, and computation model; a Python list storing every `1`-bit position should not be called succinct because it uses O(n log |H|) bits or more.

## 21. Elias–Fano vs. Delta Coding

Delta coding stores gaps between consecutive values:

\[
d_0=x_0,\qquad d_i=x_i-x_{i-1}.
\]

| Criterion | Elias–Fano | Delta Coding |
|---|---|---|
| Primary data | Low/high of absolute values | Consecutive gaps |
| Random access | Can be O(1) with select support | Typically must decode from a checkpoint |
| Sequential decode | Simple | Usually very fast |
| Distribution dependence | Universe U and density n/U | Magnitude of gaps |
| Order queries | Supports access/rank via binary search | Needs checkpoints or index |

If gaps are very small and sequential reading dominates, delta or variable-byte coding can be smaller and simpler. If random access, successor, or rank on large sequences is needed, Elias–Fano is often more attractive.

## 22. Elias–Fano vs. Varint and Fixed-Width

| Representation | Size | Access | Strengths |
|---|---|---|---|
| Fixed-width | n·ceil(log₂U) bits | O(1) | Simple, easy to vectorize |
| Varint | Varies per number | May need byte scanning | Easy to serialize, suits small numbers |
| Delta + varint | Depends on gaps | Usually sequential | Compresses well when gaps are small |
| Elias–Fano | n log₂(U/n)+O(n) bits | O(1) with select support | Compresses increasing sequences while keeping random access |
| Dense bitset | U bits | O(1) membership | Good when universe is small / data is dense |

No single encoding is best for all distributions. Measure density, gaps, query frequency, and decoding cost on real workloads.

## 23. When Does Elias–Fano Fit?

Elias–Fano fits well when:

- The integer sequence is sorted in ascending order.
- The universe U is substantially larger than the element count n.
- Storing posting lists of an inverted index.
- Querying elements by order, successor, or rank.
- Reducing RAM while retaining direct access by index.

Example applications:

**Search engines:** lists of document IDs for a term are usually increasing. Elias–Fano can compress posting lists and support skipping to target ID regions.

**Sparse graphs:** neighbor IDs of each vertex can be stored as an increasing sequence. Elias–Fano can reduce adjacency-list memory when IDs lie in a large universe.

**Event indices:** normalized increasing timestamps or sequence numbers can be stored compactly, especially when events are sparse over a wide interval.

## 24. When Should It Not Be Used?

Do not default to Elias–Fano when:

- Data is unordered and needs frequent arbitrary inserts/deletes.
- The universe U is small and dense; a bitset may be simpler.
- Only a single sequential pass is needed; delta/varint may be cheaper.
- Low-latency in-place updates are required; Elias–Fano is usually built as a static representation or immutable block.
- Select support and metadata account for a large fraction of the data size.
- Values cannot be mapped into a shared universe or the sequence is not normalized.

A practical option is to group data into increasing blocks, compress each block with Elias–Fano, and build a high-level index over the blocks. This allows appending new blocks without rebuilding the entire old sequence.

## 25. Updates and Dynamic Structures

Basic Elias–Fano is a static representation: changing one element can alter low packing, the high bit vector, and subsequent `1`-bit positions. Inserting or deleting in the middle usually requires rebuilding a significant portion of the encoding.

Strategies for update workloads:

1. Keep an immutable Elias–Fano block for older data.
2. Write new updates into a small mutable buffer.
3. When the buffer reaches a threshold, merge the two sorted sequences and encode into a new block.
4. Swap the block root/index after building completes.
5. Retain old blocks if snapshots still reference them.

This combines good compression for base data with flexible updates for recent items. Merge cost depends on block size and flush frequency.

## 26. Offsets and General Integer Domains

Elias–Fano in this lesson uses non-negative numbers. If keys can be negative yet lie within an interval [A,B], apply an offset:

\[
y_i=x_i-A.
\]

Then yᵢ lies in [0,U), with U=B-A+1 if B is an inclusive upper bound. After decoding:

\[
x_i=y_i+A.
\]

If values are large timestamps, subtract a base timestamp or recent epoch to shrink the universe. Offsetting does not change order, though A must be stored and subtraction/addition must not overflow numeric types.

## 27. Edge Cases

| Case | Handling |
|---|---|
| Empty sequence | Store n=0, do not compute log(U/n) |
| Single element | l may be near log₂U; high vector remains very short |
| U=n | l=0, high bit vector takes about 2n bits |
| Value equal to U | Invalid because U is an exclusive upper bound |
| Negative values | Use offset or a separate encoding |
| Decreasing or unsorted sequence | Sort first or choose another structure |
| Duplicate elements | Use transformation yᵢ=xᵢ+i or store multiplicities |
| Very large universe | Check integer types, word width, and select cost |

## 28. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Confusing U with element count | Wrong l and bit calculations | U is the domain bound; n is the count of values |
| Using log₂(U/n) without handling n=0 | Division by zero | Handle empty sequence separately |
| Using non-integer l | Undefined packing | Choose a non-negative integer bit width |
| Forgetting highᵢ+i | `1` bits do not encode proper order | Place `1` bit at highᵢ+i |
| Forgetting to subtract i when decoding high | Recovers overly large values | highᵢ=select₁(i)-i |
| Using select scan while claiming O(1) | Wrong performance analysis | Account for select-support cost |
| Not packing low bits | Wastes a word per low value | Pack exactly n·l bits |
| Omitting trailing bits in high vector | Out-of-bounds bit access | Use length n+ceil(U/2^l) |
| Not checking monotonicity | Formulas and select become invalid | Validate or normalize input |
| Treating duplicates as a strict sequence | Loses occurrence counts | Transform xᵢ+i or store multiplicities |
| Treating core bits as RSS | Underestimates RAM | Include headers, select index, and allocator |
| Using Elias–Fano on dense data | Inefficient compression | Compare against bitset/fixed-width |

## 29. Practice Exercises

**Exercise 1 — Universe.** Given a sequence of 10 distinct elements in [0,1000), what are U and n?

**Hint:** U=1000, n=10; l=floor(log₂100).

**Exercise 2 — Choosing l.** For U=64, n=8, what is l?

**Hint:** floor(log₂8)=3.

**Exercise 3 — Low/high split.** With l=2 and x=19, what are low and high?

**Hint:** low=3, high=4.

**Exercise 4 — Unary position.** If highᵢ=5 and i=7, at which position is the `1` bit placed?

**Hint:** pᵢ=5+7=12.

**Exercise 5 — Decoding high.** If select₁(H,i)=15 and i=6, what is highᵢ?

**Hint:** 15-6=9.

**Exercise 6 — Reconstructing x.** With l=3, high=4, and low=5, what is x?

**Hint:** 4·8+5=37.

**Exercise 7 — Bit budget.** How many bits does the low array require if n=100 and l=6?

**Hint:** 600 bits.

**Exercise 8 — High length.** With n=100, U=10,000, l=6, how many bits long is the high vector?

**Hint:** B=ceil(10,000/64)=157; H is 257 bits long.

**Exercise 9 — Duplicate transform.** Convert [2,2,5,5] into a strictly increasing sequence yᵢ=xᵢ+i.

**Hint:** [2,3,7,8].

**Exercise 10 — Rank.** If lower_bound(q) returns 12, what does rank(q) mean?

**Hint:** There are exactly 12 elements smaller than q.

**Exercise 11 — Choosing an encoding.** An increasing posting list needs random access and successor queries. Why might Elias–Fano fit better than delta-only?

**Hint:** Select support allows accessing elements by index without decoding sequentially from the beginning.

**Exercise 12 — Select support.** Why is a raw high bit vector insufficient to guarantee O(1) access?

**Hint:** An efficient select₁ structure is needed; scanning the bit vector can take linear time.

## 30. Elias–Fano Implementation Checklist

Before storing a sequence with Elias–Fano, verify:

1. **Ordering:** is the sequence strictly increasing or non-decreasing?
2. **Universe:** is U an exclusive upper bound and does every xᵢ lie in [0,U)?
3. **Count:** is n determined accurately?
4. **Empty input:** is n=0 handled separately?
5. **Low width:** does l use floor(log₂(U/n)) and clamp to non-negative?
6. **Low packing:** do low parts occupy exactly n·l bits?
7. **High buckets:** is B=ceil(U/2^l) exact?
8. **Unary positions:** is the i-th `1` bit at highᵢ+i?
9. **High length:** does H have n+B bits?
10. **Select:** does select₁ return the 0-based position of the i-th `1` bit?
11. **Decode:** highᵢ=select₁(i)-i?
12. **Access:** xᵢ=(highᵢ<<l)|lowᵢ?
13. **Duplicates:** is xᵢ+i transformation or multiplicity storage applied?
14. **Select support:** is there an index to meet target access latency?
15. **Space accounting:** are metadata, alignment, and allocator overhead counted?
16. **Workload:** are frequent inserts/deletes needed, or mostly reads?
17. **Alternatives:** have fixed-width, varint, delta, and bitset been compared?
18. **Testing:** does encoding then decoding recover the exact full sequence?

## 31. Summary

**Elias–Fano compresses an increasing integer sequence by splitting each value into low bits and a high part, then encoding the high parts in a shared unary bit vector.** The low array uses n·l bits; the high vector has n+ceil(U/2^l) bits. Placing the i-th `1` bit at highᵢ+i enables recovering highᵢ via select₁(H,i)-i, which is then combined with lowᵢ to restore xᵢ.

Choosing l=floor(log₂(U/n)) yields a total bit count of n log₂(U/n)+O(n), well suited for sparse lists over large universes. With efficient select support, Elias–Fano supports O(1) random access, O(log n) binary-search lower_bound, and O(log n+k) range queries. For duplicate elements, the transformation yᵢ=xᵢ+i converts a non-decreasing sequence into a strictly increasing one.

The core representation does not include full implementation overhead. Select indices, metadata, headers, alignment, and allocator behavior all affect real-world memory. Choose Elias–Fano when data is increasing, relatively sparse, and requires ordered access; if workloads are dominated by arbitrary updates or sequential reads, delta coding, varint, bitsets, or other structures may fit better. **The value of Elias–Fano lies in compressing proportionally to sequence density while preserving random access.**
