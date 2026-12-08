# Bit Vectors with Rank and Select Operations

In the `COMPUTER_SCIENCE_DATA_STRUCTURES` module, we choose data structures based on the invariants to maintain and the time and space costs of operations. When each element only represents a true/false state, storing each value as a byte or an integer often wastes memory. A **bit vector** packs multiple states into the bits of machine integers. The two operations `rank` and `select` add the ability to count bits of a target value in a prefix and locate the position of the \(k\)-th occurrence.

These techniques are useful in bitmaps, compressed indices, compact data structures for trees and graphs, and systems that need to map between logical positions and stored data. They illustrate how a small representation can support rich queries without decompressing the entire sequence.

## 1. Bit Vectors and Representation Invariants

A bit vector is a sequence:

\[
B = B[0], B[1], \ldots, B[n-1], \qquad B[i] \in \{0,1\}.
\]

Each position has only two states. For example, a bitmap might use bit 1 to mark an active record and bit 0 to mark a disabled record. Another vector might record which grid cells have been visited, which edges exist, or which elements pass a filter.

If a machine processes words of \(w\) bits, we can store \(w\) elements in one word. Under the convention in this lesson, the bit at index \(i\) resides in:

- Word index \(q = \lfloor i/w \rfloor\).
- Bit offset \(r = i \bmod w\) within that word.

We adopt the convention that \(r=0\) is the least significant bit. A system may choose a different bit ordering, but all read, write, compression, and decompression operations must follow the same convention.

**Key invariant:** only the first \(n\) bits belong to the vector. If the last word contains padding bits because the element count is not divisible by \(w\), those padding bits must not be counted in query results. For instance, a vector of 70 elements uses two 64-bit words; the remaining 58 bits of the second word are padding, not elements of the vector.

Bit packing makes the primary data use approximately \(n\) bits instead of \(n\) bytes if each state were stored in one byte. However, inserting or deleting in the middle may require shifting many bits and updating auxiliary indices. Bit vectors are especially suited for data with stable size or read-heavy workloads.

## 2. Definitions of Rank and Select

The two operations require a clear indexing convention. This lesson uses **0-based position indices**, **rank taking a prefix length**, and **select taking a 1-based occurrence order**.

### 2.1. Rank: Counting Within a Prefix

\(\operatorname{rank}_1(i)\) is the number of 1 bits in the prefix of length \(i\), i.e., positions 0 through \(i-1\):

\[
\operatorname{rank}_1(i) = \sum_{0 \le j < i} B[j], \qquad 0 \le i \le n.
\]

This is an **exclusive of position \(i\)** definition (exclusive prefix). Therefore:

- \(\operatorname{rank}_1(0)=0\): the empty prefix has no 1 bits.
- \(\operatorname{rank}_1(i+1)-\operatorname{rank}_1(i)=B[i]\).
- \(\operatorname{rank}_1(n)\) is the total number of 1 bits in the entire vector.

Similarly, the number of 0 bits in the prefix is:

\[
\operatorname{rank}_0(i) = i - \operatorname{rank}_1(i).
\]

We do not need a separate index for 0 bits if we can already compute rank for 1 bits.

### 2.2. Select: Finding the Position of the k-th Element

\(\operatorname{select}_1(k)\) returns the index of the \(k\)-th 1 bit in the vector:

\[
\operatorname{select}_1(k)=p
\]

if \(B[p]=1\) and there are exactly \(k-1\) 1 bits at positions before \(p\). The occurrence order \(k\) is 1-based, while the returned position is 0-based. \(\operatorname{select}_0(k)\) is defined analogously for 0 bits.

If \(k=0\) or \(k\) exceeds the total count of the target bit, no result exists. A practical API should explicitly specify how this case is represented, such as returning an `optional`, a sentinel value, or throwing an error.

### 2.3. Hand-Checkable Example

Consider:

\[
B = 1\ 0\ 1\ 1\ 0\ 0\ 1\ 0
\]

The indices of the vector are 0 through 7. The following table shows the rank of every prefix:

| Prefix length \(i\) | Bits counted | \(\operatorname{rank}_1(i)\) |
|---:|---|---:|
| 0 | empty | 0 |
| 1 | 1 | 1 |
| 2 | 10 | 1 |
| 3 | 101 | 2 |
| 4 | 1011 | 3 |
| 5 | 10110 | 3 |
| 6 | 101100 | 3 |
| 7 | 1011001 | 4 |
| 8 | 10110010 | 4 |

Therefore:

- \(\operatorname{select}_1(1)=0\), \(\operatorname{select}_1(2)=2\), \(\operatorname{select}_1(3)=3\), \(\operatorname{select}_1(4)=6\).
- \(\operatorname{select}_0(1)=1\), \(\operatorname{select}_0(2)=4\), \(\operatorname{select}_0(3)=5\), \(\operatorname{select}_0(4)=7\).

For example, \(\operatorname{rank}_1(4)=3\) because the four positions 0, 1, 2, 3 contain three 1 bits. Meanwhile, \(\operatorname{select}_1(3)=3\) because the third 1 bit is at index 3.

### 2.4. Consistency Relationship Between Rank and Select

If \(p=\operatorname{select}_1(k)\), the following two identities must hold:

\[
\operatorname{rank}_1(p)=k-1,\qquad
\operatorname{rank}_1(p+1)=k.
\]

The first identity states that there are \(k-1\) 1 bits before \(p\); the second includes the bit at \(p\) itself. For 0 bits, analogous relationships hold using \(\operatorname{rank}_0\) and \(\operatorname{select}_0\).

This also serves as a verification check for select results: the returned position must hold the target bit value, the rank before the position must equal \(k-1\), and the rank after the position must equal \(k\).

## 3. Computing Rank Using Word Operations

Counting sequentially from the start of the vector takes \(O(i)\) time for a \(\operatorname{rank}_1(i)\) query. We can accelerate this by storing the number of 1 bits seen before regions of data, then using a word instruction that counts 1 bits in a word (commonly called population count or `popcount`) for the remainder.

A practical design partitions the vector into two levels:

- **Superblock:** 4096 bits. Stores the total number of 1 bits before each superblock in a sufficiently wide counter, such as `size_t`.
- **Subblock:** 512 bits within a superblock. Stores the number of 1 bits from the start of the superblock to the start of the subblock using a 16-bit counter. The maximum value is less than 4096, so a 16-bit type suffices.
- **Current word:** uses `popcount` on at most 7 full words between the start of the subblock and the word containing the query position, then counts the bits lower than the query position in the current word.

For \(i<n\), let \(s=\lfloor i/4096 \rfloor\), \(t=\lfloor i/512 \rfloor\), \(q=\lfloor i/64 \rfloor\), and \(r=i\bmod64\). Then:

\[
\begin{aligned}
\operatorname{rank}_1(i) ={}&
  \text{superPrefix}[s]
  + \text{subPrefix}[t]\\
  &+ \sum_{q'=8t}^{q-1}\operatorname{popcount}(W[q'])
  + \operatorname{popcount}(W[q]\ \&\ (2^r-1)).
\end{aligned}
\]

When \(r=0\), the mask for the final part is 0. When \(i=n\), the stored total count of 1 bits can be returned directly to avoid accessing a word past the end of the vector.

The number of words examined in the sum is always bounded by 7 because each subblock has 8 64-bit words. Thus rank takes a fixed number of operations, i.e., \(O(1)\) in a word-RAM machine model with fixed word size. The two-level index in this example requires roughly 64 bits per 4096 data bits and 16 bits per 512 data bits: about 4.7% of the raw bit array size, excluding container management overhead for the vectors.

The superblock and subblock sizes are design parameters. Larger superblocks reduce global counters but require larger local counters; smaller subblocks reduce `popcount` operations during queries but increase auxiliary counters. Memory footprint, query speed, and hardware characteristics must be balanced.

## 4. Computing Select from Rank

The rank of 1 bits is a non-decreasing function of \(i\). We can find the first position \(p\) such that:

\[
\operatorname{rank}_1(p+1) \ge k.
\]

Because rank only increases by one when encountering a 1 bit, the first position satisfying the condition is precisely the \(k\)-th 1 bit. Binary search over the index range \([0,n)\) takes \(O(\log n)\) calls to rank. For 0 bits, replace the check expression with:

\[
\operatorname{rank}_0(p+1)
= p+1-\operatorname{rank}_1(p+1).
\]

This approach is simple and has clear time bounds when rank is \(O(1)\). It makes a solid foundation for an easily verifiable implementation. Advanced succinct structures can build additional sampling indices and handle sparse/dense regions to support \(O(1)\) select under suitable computation models and word-machine assumptions; index cost and implementation complexity will be higher.

## 5. Illustrative Implementation in C++20

The following code packs data into 64-bit words, builds the two-level rank index described above, and uses binary search to implement select. The code uses C++20's `std::popcount`. Input is a sequence of 0/1 bytes so the example interface is easy to use; after initialization, the main data is stored as bits.

```cpp
#include <algorithm>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <vector>

class BitVector {
public:
    explicit BitVector(const std::vector<std::uint8_t>& bits)
        : n_(bits.size()) {
        words_.assign((n_ + WORD_BITS - 1) / WORD_BITS, 0);

        for (std::size_t i = 0; i < n_; ++i) {
            if (bits[i] != 0) {
                words_[i / WORD_BITS] |=
                    (std::uint64_t{1} << (i % WORD_BITS));
            }
        }

        const std::size_t super_count =
            (n_ + SUPERBLOCK_BITS - 1) / SUPERBLOCK_BITS;
        const std::size_t sub_count =
            (n_ + SUBBLOCK_BITS - 1) / SUBBLOCK_BITS;

        super_prefix_.assign(super_count + 1, 0);
        sub_prefix_.assign(sub_count + 1, 0);

        std::size_t total = 0;
        constexpr std::size_t SUBBLOCKS_PER_SUPERBLOCK =
            SUPERBLOCK_BITS / SUBBLOCK_BITS;
        constexpr std::size_t WORDS_PER_SUBBLOCK =
            SUBBLOCK_BITS / WORD_BITS;

        for (std::size_t s = 0; s < super_count; ++s) {
            super_prefix_[s] = total;
            std::size_t local = 0;

            const std::size_t first_sub =
                s * SUBBLOCKS_PER_SUPERBLOCK;
            const std::size_t end_sub = std::min(
                first_sub + SUBBLOCKS_PER_SUPERBLOCK, sub_count);

            for (std::size_t sub = first_sub; sub < end_sub; ++sub) {
                sub_prefix_[sub] = static_cast<std::uint16_t>(local);

                const std::size_t first_word =
                    sub * WORDS_PER_SUBBLOCK;
                const std::size_t end_word = std::min(
                    first_word + WORDS_PER_SUBBLOCK, words_.size());

                for (std::size_t w = first_word; w < end_word; ++w) {
                    local += static_cast<std::size_t>(
                        std::popcount(words_[w]));
                }
            }

            total += local;
        }

        super_prefix_[super_count] = total;
        total_ones_ = total;
    }

    std::size_t size() const {
        return n_;
    }

    // Count 1 bits in positions [0, i).
    std::size_t rank1(std::size_t i) const {
        if (i > n_) {
            throw std::out_of_range("rank index out of range");
        }
        if (i == n_) {
            return total_ones_;
        }

        const std::size_t super = i / SUPERBLOCK_BITS;
        const std::size_t sub = i / SUBBLOCK_BITS;
        const std::size_t word = i / WORD_BITS;
        const unsigned offset =
            static_cast<unsigned>(i % WORD_BITS);

        std::size_t count =
            super_prefix_[super] + sub_prefix_[sub];

        const std::size_t first_word =
            sub * (SUBBLOCK_BITS / WORD_BITS);
        for (std::size_t w = first_word; w < word; ++w) {
            count += static_cast<std::size_t>(
                std::popcount(words_[w]));
        }

        if (offset != 0) {
            const std::uint64_t mask =
                (std::uint64_t{1} << offset) - 1;
            count += static_cast<std::size_t>(
                std::popcount(words_[word] & mask));
        }

        return count;
    }

    // Count 0 bits in positions [0, i).
    std::size_t rank0(std::size_t i) const {
        return i - rank1(i);
    }

    // k is 1-based; the result is a 0-based index.
    std::size_t select1(std::size_t k) const {
        return select(true, k);
    }

    std::size_t select0(std::size_t k) const {
        return select(false, k);
    }

private:
    std::size_t select(bool want_one, std::size_t k) const {
        const std::size_t available =
            want_one ? total_ones_ : n_ - total_ones_;
        if (k == 0 || k > available) {
            throw std::out_of_range("select occurrence out of range");
        }

        std::size_t low = 0;
        std::size_t high = n_;
        while (low < high) {
            const std::size_t mid = low + (high - low) / 2;
            const std::size_t ones = rank1(mid + 1);
            const std::size_t seen =
                want_one ? ones : (mid + 1 - ones);

            if (seen >= k) {
                high = mid;
            } else {
                low = mid + 1;
            }
        }
        return low;
    }

    static constexpr std::size_t WORD_BITS = 64;
    static constexpr std::size_t SUBBLOCK_BITS = 512;
    static constexpr std::size_t SUPERBLOCK_BITS = 4096;

    std::size_t n_ = 0;
    std::size_t total_ones_ = 0;
    std::vector<std::uint64_t> words_;
    std::vector<std::size_t> super_prefix_;
    std::vector<std::uint16_t> sub_prefix_;
};
```

Usage example:

```cpp
#include <iostream>

int main() {
    const std::vector<std::uint8_t> bits{1, 0, 1, 1, 0, 0, 1, 0};
    const BitVector bv(bits);

    std::cout << bv.rank1(4) << "\n";  // 3
    std::cout << bv.rank0(6) << "\n";  // 3
    std::cout << bv.select1(3) << "\n"; // 3
    std::cout << bv.select0(2) << "\n"; // 4
}
```

In a complete program, place the class definition and `main` in the same file or put the class in a header and include that header. The second snippet only adds `<iostream>`; the class includes are still required.

Complexity of the implementation:

| Operation | Time | Notes |
|---|---:|---|
| Initialization and index construction | \(O(n)\) | Reads each input bit and counts words |
| `rank1(i)`, `rank0(i)` | \(O(1)\) | Examines at most 7 full words and one masked word |
| `select1(k)`, `select0(k)` | \(O(\log n)\) | Binary search calling rank at each step |
| Reading or flipping a bit | \(O(1)\) for raw data | Count indices must be updated accordingly |

This is a static implementation illustrating how the index is organized. It does not automatically update rank counters when bits change. For data that is read-only after construction, this approach is simple and effective. For frequently changing data, a dedicated dynamic update design or periodic index rebuild after a batch of changes is needed.

## 6. Applications in Data Structures

**Bitmaps and sets over small key universes.** If keys lie in \([0,n)\), bit \(i\) can indicate whether key \(i\) belongs to the set. Rank counts how many present keys are smaller than a threshold; select retrieves the \(k\)-th present key. For example, if bit 1 marks available slots, select can find the \(k\)-th free slot.

**Mapping between logical indices and compressed arrays.** Suppose an array stores only elements whose marker bit is 1. For an original position \(i\) with \(B[i]=1\), the index of that element in the compressed array (0-based) is:

\[
\operatorname{rank}_1(i).
\]

Conversely, the original position of the \(k\)-th compressed element (0-based) is:

\[
\operatorname{select}_1(k+1).
\]

Thanks to this, a bitmap can act as an index to access compressed data without storing an integer for every original position.

**Succinct data structures.** Compact representations of trees, graphs, or strings can encode relationships as bit sequences. Rank and select help find boundaries, count branches, or map positions within the representation. Some structures like wavelet trees use bitmaps at multiple levels to answer queries over strings without storing the entire data in standard form at each level.

**Filtering and partitioning data.** A processing pass can build a bitmap indicating which records are retained. Rank determines the write position of a retained record in the compacted output buffer; select can trace back from an output position to the original record.

A bit vector is not a good choice for every set. If the key universe is very large while only a few keys are present, a bitmap can waste memory; a hash table or sparse structure may be more suitable. If each element carries an arbitrary value, a single bit only represents membership status and does not replace that data.

## 7. Costs, Limitations, and Common Mistakes

When choosing a bit vector with rank/select indices, consider both data size and query patterns:

- **Memory:** raw data takes \(n\) bits; auxiliary indices add to the footprint. For very small datasets, object, alignment, and allocation overhead can exceed the savings.
- **Query frequency:** rank/select is useful when prefix counts or \(k\)-th element lookups happen many times. If only checking a single bit, direct access may already suffice.
- **Updates:** inserting or deleting in the middle usually shifts bits. Flipping a bit also invalidates counters in subsequent regions. Static structures suit infrequently changing data; dynamic structures incur higher cost and complexity.
- **Sparsity:** if 1 bits are very rare, a list of 1-bit positions can be more economical than a bitmap. If fast queries for both 0 and 1 bits are needed, a balanced bitmap is often more attractive.
- **Index bounds:** total bit counts and counters must use sufficiently wide integer types. Avoid integer overflow in size calculations or element totals.

The most common mistakes are:

1. **Confusing whether rank includes the query position.** Under the definition here, \(\operatorname{rank}_1(i)\) counts only positions strictly less than \(i\). If another API uses inclusive rank at position \(i\), adjust formulas consistently.
2. **Confusing select's numbering.** Argument \(k\) is 1-based, whereas the returned index is 0-based. Thus the first occurrence is \(\operatorname{select}_1(1)\).
3. **Counting padding bits.** Bits outside \([0,n)\) are not elements. When inverting bits to handle 0 bits, mask out padding bits in the final word.
4. **Shifting by the word width.** In C++, shifting a 64-bit integer by 64 positions is undefined behavior. The code above handles offset 0 separately, so shifts are only between 1 and 63 positions.
5. **Not checking out-of-range queries.** Rank only accepts \(0 \le i \le n\); select only accepts occurrence orders within the available count of that bit. Input validation prevents out-of-bounds memory reads or returning nonexistent positions.
6. **Forgetting to update the index after modifying data.** If bits change while counters retain old values, rank and select results will be wrong even if the raw bits are right.

## 8. How to Self-Check an Implementation

For a short vector, compare the optimized structure against a slow but straightforward reference implementation:

- Compute rank by looping from position 0 to \(i-1\), then compare against the index's result.
- Compute select by scanning sequentially and counting occurrences of the target bit.
- Test every \(i\) from 0 to \(n\), including the empty prefix and the full vector.
- Test every valid \(k\) for both 0 and 1 bits; also test \(k=0\) and \(k\) greater than the available bit count.
- Test sizes around word and block boundaries, such as 0, 1, 63, 64, 65, 511, 512, 513, 4095, 4096, and 4097 bits.
- Test all-0, all-1, alternating 0/1, single 1-bit vectors, and a 1 bit at the very start or end of the vector.

Boundary cases are especially important because they test word, subblock, superblock, and padding index calculations. The relationships between rank and select in Section 2.4 are also useful test invariants.

## 9. Key Takeaways

A bit vector stores each state in a single bit. Rank counts bits of a target value in a prefix; select returns the position of the \(k\)-th occurrence. Once the indexing convention is clearly defined, the two operations are closely related and support mapping between original data and compressed data.

A rank index based on block counters and `popcount` can bring queries down to \(O(1)\). Select can be implemented simply via binary search over rank at \(O(\log n)\) cost, or accelerated using a dedicated index. The final choice depends on data invariants, bit density, query frequency, update needs, and memory budget.
