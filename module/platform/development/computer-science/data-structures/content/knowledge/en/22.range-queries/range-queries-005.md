# Square-Root Decomposition and Balancing Block Size

In the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course, square-root decomposition is a technique that partitions a sequence into contiguous blocks of nearly equal size. Instead of processing individual elements in every query, we store aggregated information for each block so that portions lying completely inside a block can be skipped quickly.

The idea has two parts:

- Partition `n` elements into roughly `n/B` blocks, each of size about `B`.
- For a range query, scan the two partial boundary portions directly and use the stored aggregate values for blocks fully contained inside the range.

Because a query only scans at most two boundary portions, the typical cost is:

\[
T(B)=O\left(B+\frac{n}{B}\right)
\]

Choose `B` to balance these two components. When the per-boundary-element cost and per-block cost are comparable, `B\approx\sqrt n`, giving O(√n) per query. However, `√n` is only a starting point: when the two types of work have different costs or the workload has different operation frequencies, the optimal block size can deviate from the square root.

This lesson builds a block structure for sum queries and point updates, derives the block-size selection formula, extends to range addition using lazy tags, and compares the approach with prefix sums, Fenwick trees, and segment trees. Examples use 0-based indexing and closed ranges `[l,r]` for consistent boundary calculations.

In the broader data structure landscape, arrays and linked lists store elements; stacks and queues organize access order; hash tables look up by key; trees and heaps support hierarchical or priority data; and graphs represent relationships among vertices. Block decomposition complements these structures when a problem needs aggregations over contiguous array ranges.

## 1. Why Use Block Decomposition?

Consider an array with `n` elements. We need to answer many queries such as:

- Computing the sum of elements from position `l` to `r`.
- Finding the minimum or maximum value in a range.
- Counting elements satisfying a condition in a range.
- Updating an element and continuing to query.

If each sum query scans the whole range, a long query can take O(n). With `q` queries, total cost can reach O(qn).

Another option is precomputing prefix sums:

\[
prefix[i+1]=a_0+a_1+\cdots+a_i
\]

To handle ranges starting at index 0 uniformly, we use a prefix array with an extra leading element: `prefix[0] = 0` and `prefix[i+1] = prefix[i] + a[i]`. Closed range sums then take O(1):

\[
sum(l,r)=prefix[r+1]-prefix[l]
\]

However, if one element changes, many subsequent prefix values must be updated. Point updates can then take O(n).

Square-root decomposition strikes a balance:

- Updating one element only modifies the data and the sum of one block: O(1).
- Range queries only scan the boundaries and read the sums of full blocks: O(B+n/B).

This technique is especially easy to implement when data changes and queries span arbitrary ranges.

## 2. Partitioning the Array into Blocks

Choose a block size `B`, with `B\ge 1`. The `k`-th block contains indices:

\[
[kB,\ \min((k+1)B,n)-1]
\]

The number of blocks is:

\[
K=\left\lceil\frac{n}{B}\right\rceil
\]

For index `i`, the block containing that element is:

\[
block(i)=\left\lfloor\frac{i}{B}\right\rfloor
\]

Example with `n=17` and `B=4`:

~~~text
Indices:
 0  1  2  3 | 4  5  6  7 | 8  9 10 11 | 12 13 14 15 | 16
 └─ block 0─┘ └─ block 1─┘ └─ block 2─┘ └── block 3 ─┘ └b4┘

Block count = ceil(17 / 4) = 5
Sizes: 4, 4, 4, 4, 1
~~~

The last block may be shorter than the others. There is no need to pad the array with dummy elements; when computing block boundaries, always clamp the end at `n-1`.

### 2.1. Information Stored per Block

For the range sum problem, we store:

- The original data array `data`.
- Array `block_sum`, where `block_sum[k]` is the sum of elements in block `k`.
- Block size `B` and block count `K`.

Key invariant:

\[
block\_sum[k]=\sum_{i=kB}^{\min((k+1)B,n)-1}data[i]
\]

After every update, the corresponding block sum must continue to equal the sum of current elements in that block.

### 2.2. Initialization

Compute block sums in a single pass over the array:

~~~text
BUILD(data, B):
    K = ceil(n / B)
    block_sum = array of K zeros

    for i from 0 to n-1:
        block_sum[i // B] += data[i]
~~~

Initialization time is O(n), and auxiliary memory for block sums is O(n/B).

## 3. Range Sum Queries Using Blocks

Consider a sum query on closed range `[l,r]`, with `0\le l\le r<n`.

A query range can consist of three parts:

1. **Left boundary:** elements from `l` to the end of the block containing `l`, if `l` is not at the start of a block.
2. **Full blocks:** blocks lying completely inside the query range.
3. **Right boundary:** remaining elements at the end of the range.

Example with `B=4`, query `[2,14]`:

~~~text
Blocks:
[0  1  2  3] [4  5  6  7] [8  9 10 11] [12 13 14 15] [16]

Query:
       [2  3] [4  5  6  7] [8  9 10 11] [12 13 14]

Processing:
       scan    block_sum[1]  block_sum[2]  scan
       2 elems                             3 elems
~~~

We scan 2 elements on the left boundary, add the sums of two full blocks, and scan 3 elements on the right boundary.

### 3.1. Pseudocode

~~~text
RANGE_SUM(l, r):
    total = 0

    while l <= r:
        b = l // B
        block_start = b * B
        block_end = min(n, block_start + B) - 1

        if l == block_start and block_end <= r:
            total += block_sum[b]
            l = block_end + 1
        else:
            total += data[l]
            l += 1

    return total
~~~

Condition `l == block_start` ensures the remaining portion starts exactly at the beginning of a block. Condition `block_end <= r` ensures the entire block falls inside the query range. If either condition is false, we add the current element and advance by one.

This loop structure also handles a final block smaller than `B` correctly.

### 3.2. Work Analysis

- The two boundaries have at most roughly `2B` elements combined.
- The number of full blocks read does not exceed `K=\lceil n/B\rceil`.

Thus:

\[
T_{query}(B)=O\left(B+\frac{n}{B}\right)
\]

This bound still holds when the query starts and ends in the same block: it simply scans the elements inside that block, at most `B` elements.

## 4. Point Updates

When changing the value at index `i` from `old` to `new`, only one block's sum changes.

Let `b=i//B`. The difference is:

\[
\Delta=new-old
\]

Update:

\[
data[i]\leftarrow new
\]

\[
block\_sum[b]\leftarrow block\_sum[b]+\Delta
\]

Only two assignments/additions are needed, so:

\[
T_{update}=O(1)
\]

If the operation is adding `delta` to an element, we can also update directly:

\[
data[i]\leftarrow data[i]+delta
\]

\[
block\_sum[b]\leftarrow block\_sum[b]+delta
\]

There is no need to rebuild the whole block because the block sum changes by the exact delta of a single element.

## 5. Python Implementation: Point Updates and Sum Queries

The class below uses closed ranges `[left,right]` and 0-based indexing. `block_size` can be passed to experiment with different block partitions; if omitted, the class chooses near `√n`.

~~~python
from math import isqrt


class SqrtRangeSum:
    def __init__(self, values, block_size=None):
        self.data = list(values)
        self.n = len(self.data)

        if block_size is None:
            block_size = max(1, isqrt(self.n))

        if (
            not isinstance(block_size, int)
            or isinstance(block_size, bool)
            or block_size <= 0
        ):
            raise ValueError("block_size must be a positive integer")

        self.block_size = block_size
        self.block_count = (
            (self.n + block_size - 1) // block_size
        )
        self.block_sum = [0] * self.block_count

        for index, value in enumerate(self.data):
            block = index // self.block_size
            self.block_sum[block] += value

    def _check_index(self, index):
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("Index must be an integer")
        if index < 0 or index >= self.n:
            raise IndexError("Index out of array bounds")

    def _check_range(self, left, right):
        if (
            not isinstance(left, int)
            or isinstance(left, bool)
            or not isinstance(right, int)
            or isinstance(right, bool)
        ):
            raise TypeError("Range boundaries must be integers")

        if left < 0 or right >= self.n or left > right:
            raise IndexError("Invalid query range")

    def set(self, index, value):
        """Set data[index] = value in O(1)."""
        self._check_index(index)

        block = index // self.block_size
        delta = value - self.data[index]

        self.data[index] = value
        self.block_sum[block] += delta

    def add(self, index, delta):
        """Add delta to one element in O(1)."""
        self._check_index(index)

        block = index // self.block_size
        self.data[index] += delta
        self.block_sum[block] += delta

    def range_sum(self, left, right):
        """Compute sum of closed range [left, right]."""
        self._check_range(left, right)

        total = 0
        index = left

        while index <= right:
            block = index // self.block_size
            block_start = block * self.block_size
            block_end = min(
                self.n,
                block_start + self.block_size,
            ) - 1

            if index == block_start and block_end <= right:
                total += self.block_sum[block]
                index = block_end + 1
            else:
                total += self.data[index]
                index += 1

        return total

    def validate(self):
        """Verify stored block sums against underlying data."""
        expected = [0] * self.block_count

        for index, value in enumerate(self.data):
            expected[index // self.block_size] += value

        return expected == self.block_sum

    def __len__(self):
        return self.n
~~~

### 5.1. Usage Example

~~~python
values = [2, 1, 3, 4, 5, 2, 6, 1, 7, 3, 2]
ranges = SqrtRangeSum(values, block_size=3)

assert ranges.range_sum(0, 2) == 6
assert ranges.range_sum(2, 7) == 21
assert ranges.range_sum(4, 10) == 26
assert ranges.validate()

# Set one element: updates only one block sum.
ranges.set(4, 10)
assert ranges.range_sum(2, 7) == 26
assert ranges.validate()

# Add to one element.
ranges.add(0, 5)
assert ranges.range_sum(0, 2) == 11
assert ranges.validate()
~~~

### 5.2. Last Block Shorter Than B Elements

With 11 elements and `B=3`, there are 4 blocks of sizes:

~~~text
Block 0: [0, 1, 2]
Block 1: [3, 4, 5]
Block 2: [6, 7, 8]
Block 3: [9, 10]
~~~

The last block has only two elements. `block_end` is computed as `min(n, start+B)-1`, so it never accesses out of bounds and can still use the block sum when a query covers it completely.

### 5.3. Empty Arrays and Invalid Ranges

An empty array has `block_count = 0`; no valid range query can exist. `range_sum` rejects every range because boundary conditions fail. Point updates are also rejected.

The API here intentionally requires non-empty ranges and valid boundaries. If an application wants to treat `left > right` as an empty range with sum 0, change the contract and check that case before `_check_range` rather than leaving behavior ambiguous.

## 6. Choosing Block Size via Cost Balancing

A range query involves two types of work:

- Scanning individual boundary elements: count proportional to `B`.
- Reading the sum of each full block: count proportional to `n/B`.

Simple cost model:

\[
T(B)=aB+b\frac{n}{B}
\]

Where:

- `a` is the average cost per boundary element.
- `b` is the average cost to process a full block.
- `n` is the number of elements.
- `B` is the block size.

We want to choose `B` to minimize total cost.

### 6.1. Equal Component Costs

If `a=b=1`:

\[
T(B)=B+\frac{n}{B}
\]

Using the AM-GM inequality:

\[
B+\frac{n}{B}\ge 2\sqrt{B\frac{n}{B}}=2\sqrt n
\]

Equality holds when:

\[
B=\frac{n}{B}
\]

Which gives:

\[
B^2=n
\]

\[
\boxed{B=\sqrt n}
\]

This is why the technique is named square-root decomposition.

### 6.2. Unequal Component Costs

For `a,b>0`, treat `B` as a continuous variable:

\[
T(B)=aB+b\frac{n}{B}
\]

Derivative:

\[
T'(B)=a-\frac{bn}{B^2}
\]

Setting `T'(B)=0`:

\[
a=\frac{bn}{B^2}
\]

Yielding:

\[
\boxed{B^*=\sqrt{\frac{bn}{a}}}
\]

Then round to a valid integer in `[1,n]`.

Interpretation:

- If scanning boundary elements is more expensive (`a` is large), decrease `B` to scan fewer elements; in trade-off, there are more blocks.
- If processing a full block is more expensive (`b` is large), increase `B` to reduce the number of blocks read.
- If both costs are similar, `√n` is a sensible choice.

In practice, `a` and `b` also depend on cache, data types, memory access cost, and how aggregates are stored. The formula provides a starting hypothesis; benchmarking real workloads can yield a better choice.

### 6.3. Constraints on Block Size

Theoretically, `B` must be an integer from 1 to `n` when `n>0`. A common choice:

\[
B=\max(1,\lfloor\sqrt n\rfloor)
\]

You can test both `\lfloor\sqrt n\rfloor` and `\lceil\sqrt n\rceil` and benchmark on a representative workload.

Do not choose `B=0`, because block division and modulo become invalid. For an empty array, `B=1` can be set as a default configuration value while the block count remains 0.

## 7. Balancing by Query and Update Frequencies

The formula `B+\frac{n}{B}` models the cost of a single range query. If a system has multiple operation types, account for the entire workload.

Suppose:

- There are `Q` range queries.
- There are `U` point updates.
- One query costs `aB+b n/B`.
- One point update costs roughly `c`, independent of `B` in the implementation storing block sums.

Total cost:

\[
T_{total}(B)=Q\left(aB+b\frac{n}{B}\right)+Uc
\]

The `Uc` term does not depend on `B`, so the optimal choice remains:

\[
B^*=\sqrt{\frac{bn}{a}}
\]

However, this holds only for this kind of point update, where O(1) point updates do not vary in cost with block size.

If an update operation had to rescan an entire block, its cost could include a term `dB`. Then:

\[
T_{total}(B)=Q\left(aB+b\frac{n}{B}\right)+UdB
\]

Grouping the coefficients of `B`:

\[
T_{total}(B)=(Qa+Ud)B+Qb\frac{n}{B}
\]

Continuous optimum:

\[
B^*=\sqrt{\frac{Qbn}{Qa+Ud}}
\]

When block updates are frequent and cost O(B), the optimum shifts toward smaller blocks to reduce update cost. This shows how block size depends on both the data structure and operation frequencies.

## 8. Extension: Range Addition and Range Sum Queries

The structure in Section 5 supports O(1) point updates. If we want to add `delta` to every element in `[l,r]`, updating element by element would cost O(r-l+1).

We can extend it using a **lazy tag per block**:

- `data[i]` stores the base value of the element.
- `lazy[b]` stores the uniform addition currently applied to all elements in block `b` but not yet pushed down to individual cells.
- `raw_sum[b]` stores the sum of base values in the block, excluding lazy.
- The true sum of a block is:

\[
block\_sum[b]=raw\_sum[b]+lazy[b]\cdot length[b]
\]

### 8.1. Updating a Full Block

If the update range covers a block completely:

- Simply increment `lazy[b]` by `delta`.
- Do not modify individual elements.
- The true sum of the block implicitly increases by `delta \cdot length[b]`.

Cost is O(1) per full block.

### 8.2. Updating a Partial Block

If updating only part of a block, push lazy down first:

1. Add `lazy[b]` to each `data[i]` in the block.
2. Add `lazy[b]\cdot length[b]` to `raw_sum[b]`.
3. Set `lazy[b] = 0`.
4. Update the elements in the requested range and adjust `raw_sum[b]`.

Pushing lazy takes O(B), but each operation has at most two boundary blocks needing a push. Blocks fully inside the range are still updated with a single lazy tag.

### 8.3. Sum Query

- For full blocks: add `raw_sum[b] + lazy[b] * length[b]`.
- For boundary elements: add `data[i] + lazy[b]`.

Thus both range add and range sum take O(B+n/B).

### 8.4. Python Implementation with Lazy Tags

~~~python
from math import isqrt


class SqrtRangeAddSum:
    def __init__(self, values, block_size=None):
        self.data = list(values)
        self.n = len(self.data)

        if block_size is None:
            block_size = max(1, isqrt(self.n))

        if (
            not isinstance(block_size, int)
            or isinstance(block_size, bool)
            or block_size <= 0
        ):
            raise ValueError("block_size must be a positive integer")

        self.block_size = block_size
        self.block_count = (
            (self.n + block_size - 1) // block_size
        )
        self.raw_sum = [0] * self.block_count
        self.lazy = [0] * self.block_count

        for index, value in enumerate(self.data):
            self.raw_sum[index // block_size] += value

    def _check_range(self, left, right):
        if (
            not isinstance(left, int)
            or isinstance(left, bool)
            or not isinstance(right, int)
            or isinstance(right, bool)
        ):
            raise TypeError("Range boundaries must be integers")

        if left < 0 or right >= self.n or left > right:
            raise IndexError("Invalid query range")

    def _block_bounds(self, block):
        start = block * self.block_size
        end = min(self.n, start + self.block_size) - 1
        return start, end

    def _push(self, block):
        """Push lazy tag down to the elements of one block."""
        delta = self.lazy[block]
        if delta == 0:
            return

        start, end = self._block_bounds(block)

        for index in range(start, end + 1):
            self.data[index] += delta

        self.raw_sum[block] += delta * (end - start + 1)
        self.lazy[block] = 0

    def range_add(self, left, right, delta):
        """Add delta to all elements in closed range [left, right]."""
        self._check_range(left, right)
        index = left

        while index <= right:
            block = index // self.block_size
            start, end = self._block_bounds(block)

            if index == start and end <= right:
                # Range covers entire block: only update lazy tag.
                self.lazy[block] += delta
                index = end + 1
            else:
                # Block boundary: materialize lazy then update each cell.
                self._push(block)
                stop = min(end, right)

                for position in range(index, stop + 1):
                    self.data[position] += delta
                    self.raw_sum[block] += delta

                index = stop + 1

    def range_sum(self, left, right):
        """Compute true sum of closed range [left, right]."""
        self._check_range(left, right)
        total = 0
        index = left

        while index <= right:
            block = index // self.block_size
            start, end = self._block_bounds(block)

            if index == start and end <= right:
                length = end - start + 1
                total += (
                    self.raw_sum[block]
                    + self.lazy[block] * length
                )
                index = end + 1
            else:
                total += self.data[index] + self.lazy[block]
                index += 1

        return total

    def validate(self):
        for block in range(self.block_count):
            start, end = self._block_bounds(block)
            actual = sum(
                self.data[index] + self.lazy[block]
                for index in range(start, end + 1)
            )
            expected = (
                self.raw_sum[block]
                + self.lazy[block] * (end - start + 1)
            )
            if actual != expected:
                return False

        return True
~~~

### 8.5. Range Add and Range Sum Example

~~~python
values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
ranges = SqrtRangeAddSum(values, block_size=3)

assert ranges.range_sum(0, 9) == 55
assert ranges.range_sum(2, 5) == 18

# Add 10 to range covering full block [3, 5].
ranges.range_add(3, 5, 10)
assert ranges.range_sum(0, 9) == 85
assert ranges.range_sum(3, 5) == 45
assert ranges.validate()

# Add 2 to range with both boundaries inside blocks.
ranges.range_add(1, 7, 2)
assert ranges.range_sum(1, 7) == 79
assert ranges.validate()

# Update range lying within part of a single block.
ranges.range_add(4, 4, -5)
assert ranges.range_sum(4, 4) == 12
assert ranges.validate()
~~~

`_push` transfers the pending tag into the base data and base sum without changing the true value of any element. After pushing, `lazy[b]` is 0; hence the block sum invariant is preserved.

## 9. Choosing an Appropriate Aggregate

Block decomposition is not limited to sums. Each block can store an aggregate value, provided we know how to combine it with boundary elements.

| Query | Information to store | Point update notes |
|---|---|---|
| Range sum | Block sum | O(1) delta update |
| Count elements matching fixed condition | Count matching condition | Update by comparing old/new value |
| Range min/max | Block min or max | Often requires rescanning block O(B) when extremum changes |
| Range GCD | Block GCD | May need to recompute block on update |
| Sum and count | Both aggregates | Update via delta and element state |

With an associative combine operation, we can merge aggregates of full blocks in order. If the combine operation is non-commutative, left-to-right order must be preserved.

Not every aggregate has a simple delta update like sum. For instance, when an element that is currently the block minimum increases, we do not know the new minimum without inspecting the remaining elements.

## 10. Complexity Analysis

Let `n` be the number of elements, `B` be the block size, and `K=\lceil n/B\rceil` be the number of blocks.

### 10.1. Sum Structure with Point Updates

| Operation | Time |
|---|---:|
| Initialize block sums | O(n) |
| Range sum query | O(B+n/B) |
| Set one element | O(1) |
| Add to one element | O(1) |
| Validate all block sums | O(n) |
| Memory | O(n+n/B) = O(n) |

With `B\approx\sqrt n`, range queries take O(√n) and point updates take O(1).

### 10.2. Range Add / Range Sum Structure with Lazy Tags

| Operation | Time |
|---|---:|
| Initialization | O(n) |
| Range addition | O(B+n/B) |
| Range sum query | O(B+n/B) |
| Push lazy for one block | O(B) |
| Memory | O(n+n/B) = O(n) |

Each range operation has at most two boundary portions to handle element by element; full blocks are handled via a single tag.

### 10.3. When B Is Near the Square Root

Setting `B=\sqrt n`:

\[
B+\frac{n}{B}=\sqrt n+\sqrt n=2\sqrt n
\]

Ignoring constant factors, queries have complexity O(√n). This is the balanced bound for a two-component model with equal weights.

If `B` is too small:

- Fewer boundary elements are scanned.
- Many blocks must be read.
- The aggregate array is larger.

If `B` is too large:

- There are fewer blocks.
- Each query must scan many boundary elements.
- Updates that materialize a block can be costlier.

A good block size balances the actual work appearing in the workload.

## 11. Comparison with Prefix Sums, Fenwick Trees, and Segment Trees

| Structure | Range sum query | Point update | Range add update | Notes |
|---|---:|---:|---:|---|
| Static prefix sum | O(1) | O(n) to update prefix | O(n) if modified directly | Excellent when data does not change |
| Sqrt decomposition, block sum | O(B+n/B) | O(1) | O(B+n/B) with lazy tag | Easy to implement, easy to customize aggregates |
| Fenwick tree | O(log n) | O(log n) | O(log n) with suitable variant | Compact for sums and certain operations |
| Segment tree | O(log n) | O(log n) | O(log n) with lazy propagation | Flexible for many query types |

### 11.1. When to Choose Square-Root Decomposition?

Choose square-root decomposition when:

- You want a structure that is easy to understand and implement from scratch.
- Data has interleaved updates and range queries.
- O(√n) is fast enough for the input size.
- Per-block aggregates are easy to compute and update.
- You want to customize per workload without building balanced trees.

If many queries are needed with large `n`, a Fenwick tree or segment tree usually offers better O(log n) bounds. If the array is static, prefix sums provide O(1) sum queries.

### 11.2. B Does Not Always Equal the Square Root

The technique's name describes the classic balancing point, not a requirement that every application use the exact square root.

For example:

- Large data with very few queries: choose a larger block size to reduce the number of aggregates read.
- High cost per boundary scan: choose a smaller block size.
- Full blocks have complex metadata: choose a larger block size to reduce metadata reads.
- Caching and vectorization may make a fixed size like 256 or 512 outperform the theoretical square root.

The balancing formula gives an initial hypothesis; benchmarking with representative data determines the practical parameter.

## 12. Common Mistakes

1. **Choosing `B=0`.** Block division becomes invalid; ensure `B >= 1`.
2. **Forgetting the last block can be shorter.** Compute `block_end` as `min(n, start+B)-1`.
3. **Confusing element index with block index.** The block containing `i` is `i // B`.
4. **Treating queries as half-open while code uses closed ranges.** Keep boundary conventions consistent.
5. **Using stale `block_sum` after a point update.** Every update must adjust the corresponding block sum.
6. **Adding the full block aggregate when a query only partially covers the block.** Only use block sum when the entire block lies inside the query range.
7. **Missing the right boundary element.** The loop must continue until the index exceeds `right`.
8. **Assuming every aggregate updates in O(1).** Min/max or GCD may require rescanning the block.
9. **Pushing lazy while forgetting to update base sum.** When materializing a tag, update both element values and aggregate.
10. **Adding lazy twice.** After pushing down to elements, reset the block's tag to 0.
11. **Using `B=√n` without considering unequal costs.** For `aB + bn/B`, the optimum is `sqrt(bn/a)`.
12. **Assuming O(√n) beats O(log n) in every situation.** Fenwick/segment trees are usually better when operation counts are large.
13. **Ignoring initialization cost.** Block structures need O(n) to build initial aggregates.
14. **Not rebuilding when array size changes.** Adding or removing elements shifts block boundaries and block counts.
15. **Forgetting to check empty ranges or out-of-bounds indices.** APIs should define and validate bounds before array access.

## 13. Self-Check

**Question 1.** Given `n` elements and block size `B`, how many blocks are there?

**Answer:** `K=\lceil n/B\rceil`.

**Question 2.** Which block contains element index `i`?

**Answer:** Block `i//B` with 0-based indexing.

**Question 3.** Why does a range sum query only need to scan roughly two boundary blocks?

**Answer:** Every block lying completely inside the range can be replaced by one aggregate read; only the two blocks containing the boundaries can be partially covered.

**Question 4.** What is the range query complexity in terms of block size?

**Answer:** O(B+n/B).

**Question 5.** When both types of work have equal cost, why choose `B≈√n`?

**Answer:** It balances boundary elements scanned with full blocks read; `B+n/B` is minimized at `B=√n`.

**Question 6.** If the cost model is `aB+bn/B`, what is the continuous optimal value?

**Answer:** `B*=√(bn/a)`, then rounded and clamped to the valid range.

**Question 7.** Why is a point update in the block-sum structure O(1)?

**Answer:** Only one element and the sum of exactly one block need to change.

**Question 8.** When can `block_sum[b]` be added directly during a query?

**Answer:** When the query range contains that entire block, from block start to block end.

**Question 9.** Why does the last block need careful handling?

**Answer:** It may have fewer than `B` elements; the end boundary must be clamped at `n-1`.

**Question 10.** What does a block's lazy tag represent?

**Answer:** A common addition applied to all elements in the block that has not yet been written to individual base cells.

**Question 11.** When updating part of a block that has a lazy tag, why must we push?

**Answer:** To bring the shared value down to the elements before modifying specific cells, keeping the sum accurate and avoiding applying the tag twice.

**Question 12.** How is the sum query computed on a full block with a lazy tag?

**Answer:** `raw_sum[b] + lazy[b] * block_length`.

**Question 13.** Is square-root decomposition always better than a Fenwick tree?

**Answer:** No. A Fenwick tree has O(log n) sum queries and updates, usually better when there are many operations; sqrt decomposition offers simplicity and customization.

**Question 14.** If the array changes length, does the block structure need to be rebuilt?

**Answer:** Usually yes, because block counts and block boundaries depend on `n` and `B`.

## Key Takeaways

- Square-root decomposition splits an array into contiguous blocks of size near `B`.
- Number of blocks is `K=\lceil n/B\rceil`; element `i` belongs to block `i//B`.
- Range queries scan boundaries and read aggregates of full blocks, costing O(B+n/B).
- With equal component costs, choose `B≈√n` for O(√n) queries.
- With weighted model `aB+bn/B`, choose `B≈√(bn/a)` and round to a valid integer.
- Block sums enable O(1) point updates; lazy tags extend to O(B+n/B) range-add updates and range-sum queries.
- The last block can be shorter; all boundary calculations must clamp to the actual length.
- Choose B based on operation costs and workload; compare with prefix sums, Fenwick trees, and segment trees before deciding.
