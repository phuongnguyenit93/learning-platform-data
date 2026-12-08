# Point Updates and Prefix Queries with Fenwick Trees

A **Fenwick Tree**, also called a **Binary Indexed Tree (BIT)**, is a data structure used to maintain prefix sums when array elements change. It supports single-element updates and prefix or range sum queries in O(log n), using O(n) memory. Rather than storing every prefix sum separately like a static prefix sum array, a Fenwick tree partitions the array into blocks sized according to the lowest set bit of each index. A single update touches only a few cells, and a single query combines a few disjoint blocks.

This lesson belongs to the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will build intuition from prefix sums, understand the lowbit function, standardize a 0-based external API with 1-based internal indexing, implement add, set, prefix_sum, and range_sum, trace updated/queried cells, prove invariants, analyze complexity, and examine the limitations of Fenwick trees compared to static prefix sums and segment trees.

## 1. Problem: The Array Changes While Prefix Sum Queries Are Needed

Given a numeric array:

~~~text
A = [3, 2, -1, 6, 5, 4]
index  0  1   2  3  4  5
~~~

We frequently need to perform two types of operations:

- **Point update:** change the value at an index, e.g., add 5 to A[2].
- **Prefix query:** compute the sum of the first several elements, e.g., A[0] + A[1] + A[2] + A[3].

If every query scans the array from the start, the cost is O(n). If we store a prefix sum array, queries can be O(1), but when one element changes, every subsequent prefix must be updated, costing O(n).

A Fenwick Tree balances both operations:

| Structure | Single-element update | Prefix query | Memory |
| --- | --- | --- | --- |
| Direct array scan | O(1) | O(n) | O(n) |
| Static prefix sum | O(n) to fix prefixes | O(1) | O(n) |
| Fenwick Tree | O(log n) | O(log n) | O(n) |

Fenwick trees fit well when there are many point updates interleaved with many prefix/range sum queries.

## 2. Prefix Sums and Range Conventions

To avoid index confusion, this lesson uses the **half-open interval [left, right)**:

- left is included.
- right is excluded.
- Range length is right − left.

Definition:

\[
prefix(k)=\sum_{i=0}^{k-1}A[i].
\]

That is, prefix(k) is the sum of the first k elements, or the sum over [0, k).

Examples with A above:

| Query | Calculation | Result |
| --- | --- | ---: |
| prefix(0) | Empty range | 0 |
| prefix(1) | 3 | 3 |
| prefix(3) | 3 + 2 − 1 | 4 |
| prefix(4) | 3 + 2 − 1 + 6 | 10 |
| prefix(6) | 3 + 2 − 1 + 6 + 5 + 4 | 19 |

Any range sum is derived from two prefix sums:

\[
sum(left,right)=prefix(right)-prefix(left).
\]

For example, the sum of A[1:4] = 2 − 1 + 6 = 7:

\[
sum(1,4)=prefix(4)-prefix(1)=10-3=7.
\]

The half-open convention handles empty ranges [k,k) naturally and lets the full array be queried as [0,n).

## 3. Idea of Partitioning the Array into Blocks

A Fenwick tree does not store every prefix sum individually. Each cell in the BIT array stores the sum of a contiguous block ending at that cell's index.

To see which block is stored, we need the **lowbit** function:

\[
lowbit(i)=i\ \&\ (-i).
\]

Here & is bitwise AND. For positive i, lowbit(i) extracts the lowest set 1-bit of i.

Examples:

~~~text
i       = 12 = 1100₂
-i      =    ...0100₂ (two's complement representation)
i & -i  =  4 = 0100₂

i       = 10 = 1010₂
i & -i  =  2 = 0010₂

i       =  8 = 1000₂
i & -i  =  8 = 1000₂
~~~

Common values:

| i | Binary | lowbit(i) |
| ---: | --- | ---: |
| 1 | 0001 | 1 |
| 2 | 0010 | 2 |
| 3 | 0011 | 1 |
| 4 | 0100 | 4 |
| 5 | 0101 | 1 |
| 6 | 0110 | 2 |
| 7 | 0111 | 1 |
| 8 | 1000 | 8 |

We will use 1-based internal indexing. Cell bit[i] stores the sum of lowbit(i) elements ending at i:

\[
bit[i]=\sum_{j=i-lowbit(i)+1}^{i}A[j]
\]

In this formula, A is understood with 1-based indexing. Viewed on the 0-based original array, cell bit[i] stores the sum over [i − lowbit(i), i).

## 4. Why Does a Fenwick Tree Use 1-Based Internal Indexing?

With 1-based indexing, lowbit(i) is always positive when i > 0, giving two simple step operations:

- Prefix query: i -= lowbit(i) to drop the block just added.
- Point update: i += lowbit(i) to move to the next larger cell containing the modified element.

The external API can still use 0-based indexing like Python. Only when accessing the BIT do we convert:

\[
internal\_index=array\_index+1.
\]

Example:

~~~text
Original array (0-based):  A[0] A[1] A[2] A[3] A[4] A[5]
BIT index (1-based):       bit[1] bit[2] bit[3] bit[4] bit[5] bit[6]
~~~

Cell bit[0] is unused; we reserve it as a sentinel so query loops terminate when the index reaches 0.

## 5. Which Ranges Does a Fenwick Tree Store?

For a 6-element array, the BIT cells store:

| BIT cell i | lowbit(i) | 0-based original array range | Sum |
| ---: | ---: | --- | ---: |
| 1 | 1 | [0, 1) | 3 |
| 2 | 2 | [0, 2) | 5 |
| 3 | 1 | [2, 3) | −1 |
| 4 | 4 | [0, 4) | 10 |
| 5 | 1 | [4, 5) | 5 |
| 6 | 2 | [4, 6) | 9 |

Hence:

~~~text
bit = [0, 3, 5, -1, 10, 5, 9]
       ^
       cell 0 unused
~~~

Not every BIT cell stores a prefix from the start of the array. For instance, bit[6] stores only A[4] + A[5], because lowbit(6) = 2.

These blocks are arranged so that any prefix can be assembled from several disjoint, non-overlapping blocks.

## 6. Prefix Queries by Stepping Down Blocks

To compute prefix_sum(k) for a 0-based array, initialize the internal index i = k. While i > 0:

1. Add bit[i] to the result.
2. Step i back to i − lowbit(i).
3. Repeat until i = 0.

~~~python
def prefix_sum(bit, end):
    total = 0
    i = end

    while i > 0:
        total += bit[i]
        i -= i & -i

    return total
~~~

Example computing the sum of the first 5 elements, prefix_sum(5):

~~~text
Initially i = 5

i = 5: add bit[5] = 5
       i = 5 - lowbit(5) = 4

i = 4: add bit[4] = 10
       i = 4 - lowbit(4) = 0

Stop.
Result = 5 + 10 = 15.
~~~

The two corresponding blocks:

- bit[5]: A[4] = 5.
- bit[4]: A[0] + A[1] + A[2] + A[3] = 10.

They do not overlap and cover [0,5) exactly.

## 7. Point Updates by Stepping Up Blocks

Suppose we add delta to A[index]. Convert to the internal index:

\[
i=index+1.
\]

Then:

1. Add delta to bit[i].
2. Move to i + lowbit(i).
3. Continue until i exceeds n.

~~~python
def add(bit, n, index, delta):
    i = index + 1

    while i <= n:
        bit[i] += delta
        i += i & -i
~~~

Example adding 5 to A[2]:

~~~text
original index = 2
internal i     = 3

i = 3: bit[3] += 5
       i = 3 + lowbit(3) = 4

i = 4: bit[4] += 5
       i = 4 + lowbit(4) = 8

8 > n = 6, stop.
~~~

Only bit[3] and bit[4] need to change:

~~~text
Before: bit = [0, 3, 5, -1, 10, 5, 9]
After:  bit = [0, 3, 5,  4, 15, 5, 9]
~~~

Because A[2] belongs to both bit[3]'s block and bit[4]'s block, but not to bit[5]'s or bit[6]'s blocks.

## 8. From Delta-Add Updates to Value-Assignment Updates

Two operations have different meanings:

- add(index, delta): add delta to the current value.
- set(index, value): assign the element to a new value.

If currently A[index] = old_value, to assign new_value we compute:

\[
delta=new\_value-old\_value.
\]

Then call add(index, delta).

For example, A[2] = −1 and we want to change it to 4:

\[
delta=4-(-1)=5.
\]

We call add(2, 5).

A standard Fenwick tree naturally supports delta addition. To support assignment, the implementation class must store an auxiliary array of current values or the caller must track old_value externally.

## 9. Complete Fenwick Tree Implementation

The class below uses 0-based indexing in the API and 1-based indexing internally. The constructor builds the BIT in O(n); add and set perform point updates; prefix_sum(end) computes the sum of the first `end` elements; range_sum(left,right) computes the sum of [left,right).

~~~python
class FenwickTree:
    def __init__(self, values):
        self.values = list(values)
        self.n = len(self.values)
        self.bit = [0] + self.values.copy()

        # Linear build: propagate each node's sum to its Fenwick parent.
        for i in range(1, self.n + 1):
            parent = i + (i & -i)
            if parent <= self.n:
                self.bit[parent] += self.bit[i]

    def __len__(self):
        return self.n

    def _check_index(self, index):
        if not 0 <= index < self.n:
            raise IndexError("Element index out of Fenwick Tree bounds")

    def add(self, index, delta):
        self._check_index(index)
        self.values[index] += delta

        i = index + 1
        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def set(self, index, value):
        self._check_index(index)
        delta = value - self.values[index]
        self.add(index, delta)

    def get(self, index):
        self._check_index(index)
        return self.values[index]

    def prefix_sum(self, end):
        if not 0 <= end <= self.n:
            raise IndexError("end must be in [0, n]")

        total = 0
        i = end
        while i > 0:
            total += self.bit[i]
            i -= i & -i
        return total

    def range_sum(self, left, right):
        if not 0 <= left <= right <= self.n:
            raise IndexError("Require 0 <= left <= right <= n")
        return self.prefix_sum(right) - self.prefix_sum(left)


values = [3, 2, -1, 6, 5, 4]
fenwick = FenwickTree(values)

assert fenwick.prefix_sum(4) == 10
assert fenwick.prefix_sum(6) == 19
assert fenwick.range_sum(1, 4) == 7

fenwick.add(2, 5)       # A[2]: -1 -> 4
assert fenwick.get(2) == 4
assert fenwick.prefix_sum(3) == 9
assert fenwick.range_sum(2, 5) == 15

fenwick.set(0, 1)       # A[0]: 3 -> 1
assert fenwick.get(0) == 1
assert fenwick.prefix_sum(3) == 7
~~~

The values array is retained so set can compute delta and get can read point values in O(1). If only add and prefix sum are needed, this array can be omitted to save one O(n) copy.

## 10. Building a Fenwick Tree in O(n)

The simplest way to build a BIT is initializing an all-zero array and calling add(i, A[i]) for every i. That takes O(n log n).

We can build in O(n) using the parent relationship:

\[
parent(i)=i+lowbit(i).
\]

For each i from 1 to n:

1. bit[i] already holds the block sum of i itself and child nodes processed earlier.
2. Add bit[i] into bit[parent(i)] if the parent does not exceed n.
3. Continue in ascending order so every node passes its total to its parent after receiving contributions from its direct children.

~~~python
def build_fenwick(values):
    n = len(values)
    bit = [0] + list(values)

    for i in range(1, n + 1):
        parent = i + (i & -i)
        if parent <= n:
            bit[parent] += bit[i]

    return bit


assert build_fenwick([3, 2, -1, 6, 5, 4]) == [
    0, 3, 5, -1, 10, 5, 9
]
~~~

This is the same build method used in the FenwickTree constructor. Each i performs O(1) work, so total time is O(n).

## 11. Tracing a Query and an Update

Initial state:

~~~text
A   = [3, 2, -1, 6, 5, 4]
bit = [0, 3, 5, -1, 10, 5, 9]
~~~

**Query** prefix_sum(5):

| Step | i | lowbit(i) | Value added | Next i |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 5 | 1 | bit[5] = 5 | 4 |
| 2 | 4 | 4 | bit[4] = 10 | 0 |

Result is 15.

**Update** add(2, 5):

| Step | Internal i | Cell modified | Next i |
| ---: | ---: | --- | ---: |
| 1 | 3 | bit[3] += 5 | 4 |
| 2 | 4 | bit[4] += 5 | 8 |
| Stop | 8 | Exceeds n = 6 | — |

After the update:

~~~text
A   = [3, 2, 4, 6, 5, 4]
bit = [0, 3, 5, 4, 15, 5, 9]
~~~

Querying prefix_sum(5) now gives 20; range_sum(2,5) gives 15.

## 12. Invariant of Each BIT Cell

With 1-based internal index i, the invariant is:

\[
bit[i]=\sum_{j=i-lowbit(i)+1}^{i}A[j].
\]

In other words, bit[i] stores the sum of the exact block of length lowbit(i) ending at i.

### Why Are Prefix Queries Correct?

Start at i = k. The block of bit[i] ends at i. After adding that block, we move i to i − lowbit(i), which is the point immediately before the block just added. Thus the next block does not overlap the previous one.

Repeating this partitions the range from 1 to k into disjoint blocks. The sum of the added bit[i] cells is the exact prefix sum required.

### Why Are Point Updates Correct?

When A[p] changes, every BIT cell whose block contains p must change by the same delta. Starting from i = p (converted to 1-based), we move to i + lowbit(i). This is the next parent cell whose block encloses the current block, and hence also contains position p. Following subsequent parents visits precisely the BIT blocks containing p; skipped cells do not contain p and do not need modification.

This is why add does not update every cell from p to n, only a single chain of indices.

## 13. Why Is the Step Count O(log n)?

For prefix queries, each step performs:

\[
i\leftarrow i-lowbit(i).
\]

We clear the lowest active 1-bit in the binary representation of i. An integer not exceeding n has at most O(log n) bits, so the number of steps is at most O(log n).

For point updates, each step performs:

\[
i\leftarrow i+lowbit(i).
\]

We move to a larger parent block. The index increases along the bit structure and cannot stay within n for more than O(log n) steps before exceeding the boundary.

Therefore:

| Operation | Time |
| --- | --- |
| get(index) if maintaining values array | O(1) |
| add(index, delta) | O(log n) |
| set(index, value) | O(log n) |
| prefix_sum(end) | O(log n) |
| range_sum(left, right) | O(log n) |
| Build via repeated add | O(n log n) |
| Linear build | O(n) |

Fenwick stores n + 1 BIT cells and, in the example class, n original values; total space remains **O(n)**.

## 14. Range Queries from Two Prefixes

Since:

\[
prefix(r)=A[0]+\cdots+A[r-1]
\]

and:

\[
prefix(l)=A[0]+\cdots+A[l-1],
\]

taking the difference cancels the shared prefix:

\[
sum(l,r)=prefix(r)-prefix(l).
\]

Example:

~~~text
A = [3, 2, -1, 6, 5, 4]

sum(2, 5)
= A[2] + A[3] + A[4]
= -1 + 6 + 5
= 10

prefix(5) - prefix(2)
= 15 - 5
= 10
~~~

After adding 5 to A[2], the sum of range [2,5) becomes 15:

~~~python
assert fenwick.range_sum(2, 5) == 15
assert fenwick.range_sum(0, len(fenwick)) == 22
assert fenwick.range_sum(3, 3) == 0
~~~

range_sum calls two prefix queries, so it remains O(log n), not O(log² n), because the two calls run sequentially and the sum of two costs of the same order stays the same order.

## 15. Negative Values, Zeros, and Empty Intervals

A Fenwick Tree for delta-addition sums works with negative numbers, zero, and positive numbers. There is no requirement that elements be non-negative to compute prefix sums or range sums.

For instance, A can contain:

~~~text
[-4, 0, 7, -2, 5]
~~~

Prefix sums are still computed accurately from BIT blocks. Querying an empty range [k,k) always yields:

\[
prefix(k)-prefix(k)=0.
\]

Some extended Fenwick algorithms, such as finding the position where prefix frequency reaches k via binary lifting, **require non-negative frequencies** so prefix sums are non-decreasing. That condition belongs to order-statistic search, not to basic Fenwick summation.

## 16. Applications: Cumulative Sums and Dynamic Frequencies

### Daily Revenue Totals

Each position stores one day's revenue. When an adjustment transaction occurs on day i, call add(i, delta). To query cumulative revenue from the start of the period through day r, call prefix_sum(r + 1) if r is a 0-based day index and day r should be included.

### Occurrence Frequencies

Each position stores how many times an event type has occurred. When event x arrives, increment x's counter by 1. A Fenwick tree answers how many events belong to indices below a threshold.

### Counting Inversions

Given a sequence of numbers, after coordinate-compressing values into ranks 1..m, a Fenwick tree can store how many times each rank has been seen. When reading an element with rank r, query how many prior elements had rank greater than r to count newly formed inversions; then increment the frequency of r.

Example sequence [3, 1, 2]:

1. Read 3: no prior elements; increment rank 3 frequency.
2. Read 1: one prior element greater than 1 (which is 3), creating one inversion.
3. Read 2: one prior element greater than 2 (which is 3), creating one more inversion.

Total inversions: 2, namely (3,1) and (3,2). Each step uses a prefix query and point update in O(log m).

## 17. Coordinate Compression When the Index Domain Is Large

A Fenwick tree requires a contiguous array of indices from 1 to n. If data coordinates are very large or sparse, such as [100, 1000000, 9000000000], do not allocate a BIT sized to the maximum value.

Use **coordinate compression**:

1. Collect distinct values.
2. Sort them in ascending order.
3. Assign each value a contiguous rank 0..m−1.
4. Use the rank as the Fenwick index.

~~~python
coordinates = [100, 1_000_000, 9_000_000_000]
ordered = sorted(set(coordinates))
rank = {value: i for i, value in enumerate(ordered)}

bit = FenwickTree([0] * len(ordered))
bit.add(rank[1_000_000], 1)

assert bit.prefix_sum(rank[9_000_000_000] + 1) == 1
~~~

Coordinate compression preserves relative order but does not preserve arithmetic distances. If a problem needs total lengths or actual distances, store the original coordinate values separately for calculation.

## 18. Fenwick vs. Prefix Array and Segment Tree

| Criterion | Static prefix sum | Fenwick Tree | Segment tree |
| --- | --- | --- | --- |
| Build | O(n) | O(n) | O(n) |
| Point update | O(n) | O(log n) | O(log n) |
| Prefix sum | O(1) | O(log n) | O(log n) |
| Range sum | O(1) | O(log n) | O(log n) |
| Range min/max | Not directly supported | Not generally supported with point updates | Naturally supported |
| Memory | O(n) | O(n) | Usually O(n), larger constant |
| Implementation complexity | Low | Moderate | Higher |

Choose a prefix array when data does not change and very fast sum queries are needed. Choose a Fenwick tree when the primary operations are point updates and prefix/range sums. Choose a segment tree when diverse combine operations, min/max, or complex range updates are needed.

## 19. Limitations and Extensions of Fenwick Trees

A basic Fenwick tree is very efficient for addition:

- Point update via delta.
- Prefix sum queries.
- Deriving range sums via the difference of two prefixes.

However, it is not the natural choice for every operation:

- **Range min/max:** you cannot subtract two prefixes to obtain range min/max as with sum.
- **Whole-range updates:** updating many elements at once in a basic BIT would touch many indices; a variant using a difference array and two BITs supports range add/range sum.
- **Order-statistic selection:** binary lifting can be used on a frequency BIT, but frequencies must be non-negative and prefixes non-decreasing.
- **Unknown future indices:** requires coordinate compression or a different dynamic structure.

### Two-BIT Extension for Range Add / Range Sum

With a difference array D, adding x to range [l,r) corresponds to:

- D[l] += x
- D[r] -= x (if r < n)

To query the prefix sum of the original array after range updates, two Fenwick trees can be maintained. Let D[i] be the 1-based difference array: the first BIT stores D[i], and the second BIT stores (i − 1)·D[i]. If query(B, x) is the sum of the first x elements in BIT B, the prefix sum of the first x elements of the original array is:

\[
prefix(x)=x\cdot sum(B_1,x)-sum(B_2,x).
\]

This is a dedicated extension; do not confuse it with the single-tree BIT in this lesson, which only supports point updates and prefix sum queries.

## 20. Usage Checklist and Self-Check Questions

When using a Fenwick Tree:

1. **Identify the combine operation:** does the problem need delta-addition sums with subtraction to take prefix differences?
2. **Lock down index conventions:** 0-based API; 1-based internal BIT; prefix_sum(end) computes [0,end).
3. **Initialization:** use the O(n) build if the full array is already available.
4. **Point updates:** use add(index, delta); when assigning a value, compute delta from the old value.
5. **Prefix queries:** start at i = end, add bit[i], then step back via i -= lowbit(i).
6. **Range queries:** compute prefix_sum(right) − prefix_sum(left).
7. **Boundary testing:** end = 0, end = n, empty ranges, negative indices, and indices beyond n.
8. **Choose the right structure:** use a segment tree if min/max or general range updates are needed.

### Self-Check Questions

1. Why does a static prefix array have O(1) queries but O(n) point updates?
2. Which bitwise expression computes lowbit(i)?
3. Over which range does cell bit[i] store the sum?
4. Why can the external API be 0-based while a Fenwick tree is usually 1-based internally?
5. Which index i does prefix_sum(end) start from?
6. Why does a query move to i − lowbit(i) after adding bit[i]?
7. Which indices does a point update visit and why do only those cells need changing?
8. Why must set use delta = new_value − old_value?
9. From which two prefixes is range_sum(left,right) derived?
10. How does each BIT cell's invariant prove prefix queries are correct?
11. Why do both updates and queries take only O(log n) steps?
12. Does a Fenwick tree compute sums correctly when an array contains negative numbers?
13. Why does finding the k-th element by frequency via binary lifting require non-negative frequencies?
14. When should you apply coordinate compression before using a Fenwick tree?
15. When is a segment tree more suitable than a Fenwick tree?

**Takeaway:** A Fenwick Tree uses a 1-based BIT array in which **bit[i] stores the sum of a block of length lowbit(i) ending at i**. Prefix queries sum blocks by stepping i -= lowbit(i); point updates modify blocks containing the element by stepping i += lowbit(i). With a half-open API, prefix_sum(end) computes [0,end) and range_sum(l,r) = prefix_sum(r) − prefix_sum(l). Linear build is O(n), point updates and prefix/range queries are O(log n), and memory is O(n).
