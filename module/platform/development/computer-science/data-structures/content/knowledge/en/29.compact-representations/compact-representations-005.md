# Using Auxiliary Indices to Accelerate Rank and Select

## Why Are Rank and Select Needed?

In compact representations, we often store a set or structure as a bit sequence to reduce memory. For example, a bit can indicate whether a position belongs to a set, whether a node in a tree is an internal node, or whether an element belongs to a group. A bit sequence saves space, but if every query had to scan from the beginning of the sequence, running time could grow with the data size.

Two operations commonly used to solve this problem are **rank** and **select**:

- `rank₁(i)` returns the number of `1` bits in the range `B[0..i)`, that is, from position `0` up to before position `i`.
- `select₁(k)` returns the position (0-based) of the `k`-th `1` bit, where `k` starts from `1`.

The half-open interval convention `[0, i)` handles both boundaries uniformly: `rank₁(0) = 0`, and `rank₁(n)` is the total number of `1` bits in a sequence of length `n`. Similarly, `select₁(1)` is the position of the first `1` bit. If operations on `0` bits are needed, we have:

\[
rank_0(i) = i - rank_1(i)
\]

and `select₀(k)` is defined analogously to `select₁(k)`, but finds the `k`-th `0` bit.

## Examples of Rank and Select

Consider the bit sequence:

~~~
Position: 0 1 2 3 4 5 6 7 8 9
B:        1 0 1 1 0 0 1 0 1 1
~~~

The table below shows the number of `1` bits preceding each position `i`:

| `i` | Counted Range `B[0..i)` | `rank₁(i)` |
|---:|---|---:|
| 0 | empty | 0 |
| 1 | `1` | 1 |
| 2 | `10` | 1 |
| 3 | `101` | 2 |
| 4 | `1011` | 3 |
| 5 | `10110` | 3 |
| 6 | `101100` | 3 |
| 7 | `1011001` | 4 |
| 8 | `10110010` | 4 |
| 9 | `101100101` | 5 |
| 10 | `1011001011` | 6 |

The positions containing `1` bits are `0, 2, 3, 6, 8, 9`. Therefore:

~~~
select₁(1) = 0
select₁(2) = 2
select₁(3) = 3
select₁(4) = 6
select₁(5) = 8
select₁(6) = 9
~~~

The two operations satisfy mutual verification relationships. For every valid `k`:

\[
rank_1(select_1(k)) = k - 1
\]

\[
rank_1(select_1(k) + 1) = k
\]

The second relationship states that after counting through the position containing the `k`-th `1` bit, we have encountered exactly `k` `1` bits.

## From Sequential Scan to Auxiliary Indices

Without an index, `rank₁(i)` must read the bits from the start up to `i - 1`, taking `O(i)` time and up to `O(n)` in the worst case. `select₁(k)` may also have to scan nearly the entire sequence. We can store additional information to avoid repeating counts already performed.

There are three common design levels:

1. **Store counts at every position:** create a `prefix` array where `prefix[i] = rank₁(i)`. Each rank query only reads one entry, achieving `O(1)` time. In return, each element of the array needs about `log₂(n + 1)` bits, so the index alone can consume `O(n log n)` bits.
2. **Store counts by block:** divide the sequence into blocks and store only the total number of `1` bits before each block. On a query, read the stored count and count the remainder within the block. The index is much smaller, while the local scan is bounded.
3. **Use multiple index levels:** group small blocks into large blocks. The coarse level stores the number of `1` bits before each large region; the fine level stores the number of `1` bits from the start of the large region to the start of the small block. A query only needs to add two stored numbers to the number of `1` bits in the short tail.

A multi-level design is the standard way to balance speed and memory in static bit vectors.

## Accelerating Rank with a Two-Level Index

Suppose the sequence has `n` bits. Partition the sequence into **superblocks** of `S` bits; each superblock is further partitioned into **small blocks** of `b` bits. Choose `S` to be a multiple of `b` so block determination is simple.

We store two arrays:

- `superRank[s]`: total number of `1` bits before superblock `s`.
- `blockRank[q]`: number of `1` bits from the start of the superblock containing small block `q` to the start of small block `q`.

To compute `rank₁(i)`, determine the superblock and small block containing position `i`. Then sum three parts:

\[
rank_1(i) = superRank[s] + blockRank[q] + popcount(B[a..i))
\]

Here `a` is the starting position of small block `q`, and `popcount` counts the `1` bits in the remaining slice of the block. If the small block fits in a machine word, the final count can use the CPU's population-count instruction or a small lookup table.

For example, with the sequence `1011001011`, choose small blocks of length `4`:

| Block | Bits | `1` Bits in Block | `1` Bits Before Block |
|---:|---|---:|---:|
| 0 | `1011` | 3 | 0 |
| 1 | `0010` | 1 | 3 |
| 2 | `11` | 2 | 4 |

To compute `rank₁(7)`, start from block `1`. The index indicates there are `3` `1` bits before that block. The slice from position `4` up to before position `7` is `001`, which has `1` additional `1` bit. Hence:

\[
rank_1(7) = 3 + 1 = 4
\]

We only count the small slice within the current block instead of rescanning the entire prefix.

### Space and Time Cost

For `n` bits, the number of superblocks is approximately `n/S` and the number of small blocks is approximately `n/b`. Each superblock-level counter needs about `log₂(n + 1)` bits; each relative counter at the small-block level needs about `log₂(S + 1)` bits. Therefore, the auxiliary space is approximately:

\[
\frac{n}{S}\log_2(n+1) + \frac{n}{b}\log_2(S+1)\text{ bits}
\]

With block sizes matched to the machine word width, the local counting step can execute in `O(1)` word operations. Then `rank` takes `O(1)` time in a word-RAM model supporting `popcount` or an equivalent lookup table.

In practical implementations, one can choose a small block that fits one machine word, such as `64` bits on a 64-bit word machine, and a superblock composed of multiple small blocks. This is easy to implement. In compact data structure analysis, block sizes are often chosen as functions of `n` so that the auxiliary space is `o(n)` bits, meaning it grows sublinearly compared to the raw bit sequence. A common theoretical choice is `b = Θ(log n)` and `S = Θ(log² n)`; the query tail still stays within a block no larger than a machine word.

Pseudocode for a rank query, assuming `b` divides `S` and the index arrays have been built:

~~~
rank1(i):
    require 0 <= i <= n
    if i == n:
        return totalOnes

    s = floor(i / S)
    q = floor(i / b)
    a = q * b

    return superRank[s]
         + blockRank[q]
         + popcount(B[a..i))
~~~

The case `i == n` is handled separately to avoid indexing into a block past the end of the sequence. When implementing with bitwise operations, agree on a consistent low/high bit convention within each machine word so that masking `B[a..i)` counts the right positions.

## Accelerating Select

`select₁(k)` is the problem of finding the position with rank `k` among the `1` bits. Since `rank₁(i)` is non-decreasing as `i` increases, we can binary search for the first position whose prefix contains at least `k` `1` bits:

\[
select_1(k) = \min\{i \mid rank_1(i+1) \ge k\}
\]

Pseudocode:

~~~
select1(k):
    require 1 <= k <= totalOnes
    left = 0
    right = n - 1

    while left < right:
        mid = floor((left + right) / 2)
        if rank1(mid + 1) >= k:
            right = mid
        else:
            left = mid + 1

    return left
~~~

If `rank` runs in `O(1)`, this finds `select` in `O(log n)` time and needs only `O(1)` extra memory beyond the rank index. This is a simple, easily verifiable choice and works well when `select` is not overly frequent.

When `select` occurs densely, a dedicated index can be built. One idea is to store the position of every `t`-th `1` bit and search within the corresponding region. However, sampling alone **does not guarantee** constant time: if there are very many `0` bits between two `1` bits, scanning to the next sample can traverse a very long span. Compact `select` structures achieving `O(1)` typically add multiple levels of sampling, handle sparse/long spans separately, and use lookup tables or word operations to resolve the remainder.

Another option is to store the list of `1`-bit positions directly. Then `select₁(k)` is simply reading the `k`-th element of the list in `O(1)` time, at the cost of roughly `m log₂(n)` bits for `m` `1` bits. This can make sense when `1` bits are very sparse and fast select queries are needed; it ceases to be compact when the sequence has many `1` bits.

For `0` bits, the same principles apply by using `rank₀` and a dedicated select index for `0` bits, or by swapping the roles of `0` and `1` in the index structure.

## Comparison of Options

| Organization | `rank` Time | `select` Time | Auxiliary Space and Trade-offs |
|---|---:|---:|---|
| Direct scan | `O(n)` worst case | `O(n)` worst case | Almost no index needed; suits small data or rare queries |
| Prefix stored at every position | `O(1)` | `O(log n)` via binary search on rank | About `O(n log n)` bits; fast but memory-heavy |
| Block and superblock rank | `O(1)` with word-level local count | `O(log n)` via binary search on rank | Less memory than full prefix; must build and keep index in sync |
| List of `1`-bit positions | Does not directly replace rank | `O(1)` | About `O(m log n)` bits; useful when `1` bits are sparse |
| Dedicated compact select index | `O(1)` if rank index also present | `O(1)` in word-RAM with multi-level design | Can achieve `o(n)`-bit redundancy, but structure and implementation are more complex |

The constant-time bounds above assume a static bit sequence, prebuilt indices, and constant-cost operations on a machine word. Index construction time and auxiliary memory must be included when comparing options.

## When Data Changes

Prefix or block indices are constructed from the current contents of the sequence. If a bit flips from `0` to `1` or vice versa, the affected counts must be updated; if bits are inserted or deleted, subsequent positions may also shift. Using a static index without updating it yields incorrect rank/select results.

For a sequence with point updates and fixed block partitioning, the number of `1` bits in each block can be stored in a Fenwick tree. When flipping a bit, update the block's count and update the Fenwick tree in `O(log M)`, where `M` is the number of blocks. To compute rank, sum the preceding blocks using the Fenwick tree and count the start of the current block. To find select, search over prefix sums in the Fenwick tree to locate the block containing the `k`-th `1` bit, then find the position inside the block. This typically gives `O(log M + b)` time if scanning up to `b` bits in the block; using `popcount` and local search can reduce in-block work.

If frequent insertions/deletions that change the sequence length are required, a more suitable dynamic structure is needed, such as a balanced tree storing total `1`-bit counts at each node. In return, dynamic structures are more complex and have higher memory overhead than static bit vectors.

## Verifying Correctness

When implementing an index, cross-check results against a direct-scan version on small sequences. The following cases easily expose off-by-one errors:

- Empty sequence; all-`0` sequence; all-`1` sequence.
- `rank₁(0)` and `rank₁(n)`.
- Positions immediately before, right at, and immediately after block or superblock boundaries.
- A final block with fewer than `b` bits.
- `select₁(1)`, `select₁(totalOnes)`, and the case with zero `1` bits.
- Values of `i` outside `[0, n]` or `k` outside `[1, totalOnes]`.

For every valid `i`, rank results can be verified by directly counting `B[0..i)`. For every valid `k`, select results must satisfy all three conditions: `B[select₁(k)] = 1`, `rank₁(select₁(k)) = k - 1`, and `rank₁(select₁(k) + 1) = k`.

## Choosing a Structure for the Problem

In systems using compact representations, rank and select often serve as primitive operations for larger structures. For example, wavelet trees use rank to count elements routed into a branch; compressed text indices use rank on bit vectors during search; compact tree representations use rank/select to map between positions in the bit sequence and corresponding nodes.

When choosing an index, weigh query frequency, sequence length, `1`-bit density, memory requirements, and whether the data changes. If only fast rank on static data is needed, a two-level index is usually a good starting point. If select is also a primary operation, consider a dedicated select index or accept `O(log n)` via binary search over rank. If the data is small or queries are rare, a direct scan may be simpler and cheaper overall.

The key point is that auxiliary indices cache reusable intermediate counts. A good design bounds the amount of local work while keeping metadata small enough that the memory savings of the compact representation remain intact.
