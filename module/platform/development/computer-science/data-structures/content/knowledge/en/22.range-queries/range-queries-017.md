# Comparing Prefix Arrays, Sparse Tables, Fenwick Trees, and Segment Trees

There is no single best range query structure for every problem. **Prefix arrays** answer static range sums in O(1), **sparse tables** answer static range min/max in O(1), **Fenwick Trees** balance point updates and sum queries in O(log n), and **segment trees** support diverse combine operations and flexible updates in O(log n). To choose properly, first determine whether the data changes, what properties the query operation has, and which operations occur most frequently.

This lesson belongs to the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will construct all four structures from the same problem, compare build/query/update/memory costs, explain why sparse tables can use two overlapping blocks for idempotent operations, why Fenwick trees suit prefix sums, and why segment trees are more general. Python examples use half-open ranges [left, right) and 0-based array indexing to avoid confusion.

## 1. The Range Query Problem

Given an array:

~~~text
A = [4, 2, 7, 1, 3, 6, 5]
index 0  1  2  3  4  5  6
~~~

A range query asks for the combined result of elements from left up to before right. For example:

- Sum of range [1, 5): 2 + 7 + 1 + 3 = 13.
- Minimum value in range [1, 5): 1.
- Maximum value in range [0, 3): 7.
- GCD of range [2, 6): gcd(7, 1, 3, 6) = 1.

Besides queries, the application may update an element:

~~~text
set(3, 9)

A before: [4, 2, 7, 1, 3, 6, 5]
A after:  [4, 2, 7, 9, 3, 6, 5]
~~~

Or update an entire range, such as adding 5 to every element in [2, 6). This update pattern significantly alters which structure fits best.

## 2. Four Questions Before Choosing a Structure

Determine four things:

1. **Does the data change?** If the array is immutable after preprocessing, static structures generally provide faster queries.
2. **What is the combine operation?** Sum, min, max, GCD, string concatenation, matrix multiplication, or another associative operation?
3. **What kind of updates are needed?** None, single-point updates, or whole-range updates?
4. **What is the operation frequency?** One build followed by millions of queries differs from millions of updates interleaved with queries.

Two problems both called range queries may need different structures. For example, min on a static array suits a sparse table; sum on an array with frequent point updates suits a Fenwick tree.

## 3. High-Level Comparison Table

Assume an array with n elements:

| Structure | Build | Range query | Point update | Memory |
| --- | --- | --- | --- | --- |
| Prefix array (sum) | O(n) | O(1) | O(n) if updating and rebuilding prefixes | O(n) |
| Sparse table (min/max/GCD) | O(n log n) | O(1) | O(n log n) if rebuilding everything | O(n log n) |
| Fenwick (sum) | O(n) | O(log n) | O(log n) | O(n) |
| Segment tree | O(n) | O(log n) | O(log n) | O(n) |

These are costs for the basic versions. A segment tree with lazy propagation can support certain range updates in O(log n); sparse table variants like a disjoint sparse table can extend O(1) queries to non-idempotent associative operations.

## 4. Prefix Arrays: Static Sum Queries in O(1)

For addition, build a prefix array of n + 1 elements:

\[
prefix[0]=0,\qquad prefix[i+1]=prefix[i]+A[i].
\]

Then:

\[
sum(left,right)=prefix[right]-prefix[left].
\]

Example:

~~~text
A      = [4, 2, 7, 1, 3, 6, 5]
prefix = [0, 4, 6, 13, 14, 17, 23, 28]

sum(1, 5) = prefix[5] - prefix[1]
          = 17 - 4
          = 13
~~~

The shared prefix A[0:left] cancels when taking the difference of two prefixes, leaving only the requested range sum.

## 5. Prefix Array Implementation

~~~python
class PrefixSums:
    def __init__(self, values):
        self.values = list(values)
        self._rebuild()

    def _rebuild(self):
        self.prefix = [0]
        for value in self.values:
            self.prefix.append(self.prefix[-1] + value)

    def range_sum(self, left, right):
        if not 0 <= left <= right <= len(self.values):
            raise IndexError("Require 0 <= left <= right <= n")
        return self.prefix[right] - self.prefix[left]

    def set(self, index, value):
        if not 0 <= index < len(self.values):
            raise IndexError("Index out of array bounds")
        self.values[index] = value
        self._rebuild()


prefix = PrefixSums([4, 2, 7, 1, 3, 6, 5])
assert prefix.range_sum(1, 5) == 13
assert prefix.range_sum(0, 7) == 28
assert prefix.range_sum(3, 3) == 0

prefix.set(3, 9)
assert prefix.range_sum(1, 5) == 21
~~~

Each query reads only two prefix cells, taking O(1). However, set in the example rebuilds the entire prefix array, costing O(n). If adding delta to A[i] without rebuilding, every prefix at indices greater than i must be incremented by delta.

**When suitable:** static data, very many sum queries, almost no updates.

## 6. Sparse Tables: Static Min/Max Queries

A sparse table preprocesses results for ranges whose lengths are powers of 2:

\[
st[k][i]=\min(A[i],A[i+1],\ldots,A[i+2^k-1]).
\]

For min, row k stores the min of segments of length 2^k. Row 0 holds individual elements:

~~~text
A = [4, 2, 7, 1, 3, 6, 5]

st[0]: [4, 2, 7, 1, 3, 6, 5]
st[1]: [2, 2, 1, 1, 3, 5]
st[2]: [1, 1, 1, 1]
~~~

For example, st[1][2] is the min of the segment starting at 2 of length 2: min(7,1) = 1.

With O(log n) levels and O(n log n) total cells, a sparse table requires O(n log n) build time and O(n log n) memory.

## 7. Why Does a Sparse Table Query Min in O(1)?

For a non-empty range [left,right), set:

\[
length=right-left,\qquad k=\lfloor\log_2(length)\rfloor.
\]

Take two ranges of length 2^k:

- First segment starting at left.
- Last segment ending at right.

The min result is:

\[
min(st[k][left],\ st[k][right-2^k]).
\]

The two segments may overlap. This remains correct for min because:

\[
\min(x,x)=x.
\]

An element in the overlap is evaluated twice by min, yet repeating the same value leaves the result unchanged. This property is called **idempotent**.

~~~text
Query [2, 7), length = 5
k = floor(log2(5)) = 2
2^k = 4

First segment: [2, 6)
Last segment:  [3, 7)

       [2-----------6)
          [3-----------7)
          ^ overlap

min of the two segments = min of all of [2,7)
~~~

For max and GCD, a similar overlapping argument holds. For sum, overlapping double-counts elements in the intersection, so this two-block formula cannot be used directly.

## 8. Sparse Table Implementation for Min Queries

~~~python
class SparseTableMin:
    def __init__(self, values):
        self.n = len(values)
        self.logs = [0] * (self.n + 1)

        for i in range(2, self.n + 1):
            self.logs[i] = self.logs[i // 2] + 1

        self.table = []
        if self.n == 0:
            return

        self.table.append(list(values))
        k = 1
        while (1 << k) <= self.n:
            previous = self.table[k - 1]
            half = 1 << (k - 1)
            width = self.n - (1 << k) + 1
            current = [
                min(previous[i], previous[i + half])
                for i in range(width)
            ]
            self.table.append(current)
            k += 1

    def range_min(self, left, right):
        if not 0 <= left < right <= self.n:
            raise IndexError("Min requires a non-empty range [left, right)")

        length = right - left
        k = self.logs[length]
        width = 1 << k
        return min(
            self.table[k][left],
            self.table[k][right - width],
        )


st = SparseTableMin([4, 2, 7, 1, 3, 6, 5])
assert st.range_min(1, 5) == 1
assert st.range_min(0, 3) == 2
assert st.range_min(4, 7) == 3
~~~

The logs array finds k in O(1) after preprocessing. A query reads only two sparse table cells and calls min, taking O(1). This version provides no point update; if an array value changes, affected sparse table cells may need recomputing across multiple levels.

## 9. Idempotent vs. Associative: Two Distinct Properties

To understand sparse table limits, distinguish:

- **Associative:** op(op(a,b),c) = op(a,op(b,c)).
- **Idempotent:** op(a,a) = a.

Examples:

| Operation | Associative? | Idempotent? |
| --- | --- | --- |
| min | Yes | Yes |
| max | Yes | Yes |
| gcd | Yes | Yes |
| Bitwise AND | Yes | Yes |
| Bitwise OR | Yes | Yes |
| sum | Yes | No |
| product | Yes | No (in general) |
| string concatenation | Yes | No (in general) |

An overlapping two-block sparse table achieving O(1) queries relies on idempotence. The operation does not need commutativity; associativity and idempotence suffice for the two-block formula in proper order.

For addition, a regular sparse table can still answer by decomposing a range into disjoint blocks, though that can require O(log n) blocks. If O(1) is wanted for general associative operations on static arrays, a **disjoint sparse table** can be used, which is a different structure from a standard overlapping sparse table.

## 10. Fenwick Trees: Point Updates and Range Sums

A Fenwick Tree (Binary Indexed Tree) partitions the array into blocks by lowest set bit:

\[
lowbit(i)=i\ \&\ (-i).
\]

With 1-based internal indexing, bit[i] stores the sum of lowbit(i) elements ending at i. Prefix queries step down via i -= lowbit(i); point updates step up via i += lowbit(i).

| Operation | Cost |
| --- | --- |
| Linear build | O(n) |
| Point update via delta | O(log n) |
| Point assignment if tracking old values | O(log n) |
| Prefix sum | O(log n) |
| Range sum | O(log n) |
| Memory | O(n) |

Fenwick fits very well when the combine operation is sum (or an operation with matching structure), point updates are frequent, and prefix/range sum queries must be fast.

## 11. Concise Fenwick Implementation

~~~python
class FenwickTree:
    def __init__(self, values):
        self.values = list(values)
        self.n = len(self.values)
        self.bit = [0] + self.values.copy()

        # Build BIT in O(n).
        for i in range(1, self.n + 1):
            parent = i + (i & -i)
            if parent <= self.n:
                self.bit[parent] += self.bit[i]

    def add(self, index, delta):
        if not 0 <= index < self.n:
            raise IndexError("Index out of Fenwick Tree bounds")
        self.values[index] += delta
        i = index + 1
        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def set(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("Index out of Fenwick Tree bounds")
        self.add(index, value - self.values[index])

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


fenwick = FenwickTree([4, 2, 7, 1, 3, 6, 5])
assert fenwick.range_sum(1, 5) == 13
fenwick.add(3, 8)  # A[3]: 1 -> 9
assert fenwick.range_sum(1, 5) == 21
fenwick.set(0, 10)
assert fenwick.prefix_sum(2) == 12
~~~

Fenwick supports range sums via the difference of two prefixes. It cannot use the same formula for min/max because there is no corresponding subtraction to cancel the shared prefix.

## 12. Segment Trees: General Queries and Updates

A **segment tree** stores combined results of ranges in a binary tree. Each node represents a range; its two children represent the two halves of that range. Leaves store array elements, and parent nodes store the combined result of their two children.

~~~text
                 sum[0,8)
                /        \
          sum[0,4)       sum[4,8)
           /   \          /   \
       [0,2)  [2,4)    [4,6) [6,8)
         ...    ...      ...   ...
~~~

A range query visits O(log n) boundary nodes and takes whole results from nodes lying completely inside the range. A point update walks from leaf to root, updating O(log n) ancestors.

A segment tree supports any **associative** combine operation with an appropriate identity element (a monoid), such as sum, min, max, gcd, AND/OR, or ordered matrix/string concatenation. Idempotence is not required.

## 13. Iterative Segment Tree Implementation for Sums

The version below uses an iterative array padded up to the nearest power of two for leaves. The query method uses two accumulators to preserve combine order; for addition, order has no effect, yet this pattern also handles non-commutative associative operations.

~~~python
class SegmentTreeSum:
    def __init__(self, values):
        self.n = len(values)
        self.size = 1
        while self.size < self.n:
            self.size *= 2

        self.tree = [0] * (2 * self.size)
        for i, value in enumerate(values):
            self.tree[self.size + i] = value

        for i in range(self.size - 1, 0, -1):
            self.tree[i] = self.tree[2 * i] + self.tree[2 * i + 1]

    def set(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("Index out of segment tree bounds")

        pos = self.size + index
        self.tree[pos] = value
        pos //= 2

        while pos:
            self.tree[pos] = (
                self.tree[2 * pos] + self.tree[2 * pos + 1]
            )
            pos //= 2

    def range_sum(self, left, right):
        if not 0 <= left <= right <= self.n:
            raise IndexError("Require 0 <= left <= right <= n")

        left += self.size
        right += self.size
        sum_left = 0
        sum_right = 0

        while left < right:
            if left & 1:
                sum_left += self.tree[left]
                left += 1

            if right & 1:
                right -= 1
                sum_right += self.tree[right]

            left //= 2
            right //= 2

        return sum_left + sum_right


segment = SegmentTreeSum([4, 2, 7, 1, 3, 6, 5])
assert segment.range_sum(1, 5) == 13
segment.set(3, 9)
assert segment.range_sum(1, 5) == 21
assert segment.range_sum(3, 3) == 0
~~~

For n elements, size is the smallest power of two not less than n; thus size < 2n when n > 0. The tree array has 2·size cells, so space is O(n). Build is O(n), and range queries and point updates are O(log n).

## 14. Why Is a Segment Tree More General Than a Fenwick Tree?

A Fenwick tree exploits prefix structure and delta addition to update specific blocks. A segment tree stores combined results for hierarchical segments, so it does not require an inverse like subtracting two prefixes.

Examples:

- Range sum: both Fenwick and segment tree support O(log n).
- Range min with point updates: segment tree supports it directly; standard Fenwick does not support arbitrary range min via prefix differences.
- Range GCD: segment tree supports it via gcd combine; sparse tables also support O(1) if data is static.
- Ordered matrix multiplication: segment tree supports associative matrix multiplication, whereas Fenwick is not a natural choice.

Fenwick is usually shorter and uses smaller constant memory for sums; segment trees are more flexible when combine operations or update types are complex.

## 15. Range Updates: When Is Lazy Propagation Needed?

The basic structures above focus mainly on point updates. If you need to add a value to every element in [l,r) and query sum/min/max, updating element by element takes O(r − l).

**Lazy propagation** lets a segment tree defer updates to child nodes:

1. If a node's range lies completely inside the update range, update the node's aggregate and record a lazy tag.
2. When a query or update descends further, push the tag down to both children.
3. After handling children, merge results back up to the parent.

For range add + range sum, a segment tree with lazy propagation supports both range updates and range queries in O(log n). For other combine/update pairs, design how updates transform node values and how lazy tags compose accordingly; not every operation shares the same tag rules.

Fenwick also has a two-BIT variant supporting range add/range sum, though that is a specialized formula for addition. When multiple range update types or min/max are needed, a lazy segment tree is usually easier to extend.

## 16. Comparison by Algebraic Properties

The operation's properties determine which optimizations a structure can exploit:

| Combine operation | Prefix array | O(1) overlapping sparse table | Standard Fenwick | Segment tree |
| --- | --- | --- | --- | --- |
| Sum | Yes, via subtraction | Cannot use two overlapping blocks; O(log n) or disjoint sparse table possible | Very suitable | Very suitable |
| Min/Max | Cannot derive range via difference | Very suitable (idempotent) | Only limited variants | Very suitable |
| GCD | Cannot derive range via difference | Very suitable (idempotent) | Not natural for arbitrary ranges | Very suitable |
| Bitwise AND/OR | Cannot derive range via difference | Very suitable (idempotent) | Limited by query/update type | Very suitable |
| Arbitrary associative operation | Not necessarily | Disjoint sparse table can support static O(1) | Depends on operation structure | Very suitable |

A general segment tree typically needs an associative combine operation and an identity element to handle empty ranges. For instance, sum uses 0, min on integers can use +∞, and max can use −∞.

## 17. Choosing by Workload

| Workload | Typically good choice |
| --- | --- |
| Immutable array, very many sum queries | Prefix array |
| Immutable array, very many min/max/GCD queries | Sparse table |
| Point updates and prefix/range sum queries | Fenwick |
| Point updates and min/max/GCD/sum queries | Segment tree |
| Range updates and range sum queries | Lazy segment tree or specialized two-BIT Fenwick |
| Custom associative combine operation | Segment tree |
| Need O(1) static queries for non-idempotent associative operation | Disjoint sparse table |

Examples:

- Finalized historical revenue sum reports: prefix array.
- Querying minimum temperature in intervals of an unchanging log: sparse table.
- Frequency table changing continuously with counting before a rank: Fenwick.
- Scoreboard with updates and min/max over arbitrary ranges: segment tree.

## 18. Commonly Overlooked Costs

Big-O complexity is not the whole decision:

- **Preprocessing:** sparse tables cost O(n log n); with only a few queries, build cost may not pay off.
- **Memory:** sparse tables have O(n log n) cells; segment trees/Fenwick are usually O(n).
- **Constant factors:** Fenwick trees typically have leaner code and memory; segment trees have more nodes and branches.
- **Cache locality:** flat arrays of Fenwick/segment trees usually have good locality; object-based trees can incur pointer overhead.
- **Update frequency:** sparse tables suit static data; updates erase their advantage due to rebuilding.
- **Implementation complexity:** prefix arrays are simplest; sparse tables require understanding idempotence; segment trees are flexible yet prone to boundary and combine bugs.

If n is small, a direct O(n) loop can sometimes be faster and easier to maintain than a complex structure. Choose based on data limits and actual workloads.

## 19. Common Mistakes and Verification

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Using prefix array after data changes without updating prefixes | Returns stale sums | Rebuild or use a dynamic structure |
| Confusing [l,r) with [l,r] | Extra or missing boundary elements | Consistently use half-open intervals |
| Using two overlapping sparse table blocks for sum | Double-counts the intersection | Only use overlapping trick for idempotent operations |
| Using sparse table for continuously updated data | Many cells need fixing | Choose Fenwick or segment tree |
| Assuming Fenwick supports range min like sum | No corresponding prefix subtraction exists | Use static sparse table or segment tree |
| Assigning a point in Fenwick without computing delta | Adds new value instead of difference | delta = new − old |
| Combining segment tree children in wrong order | Fails on non-commutative operations | Keep left/right accumulators in order |
| Forgetting combine operation's identity | Fails on empty ranges or missing side | Choose the right identity |
| Using lazy tag incompatible with combine | Corrupts node updates | Prove how tag transforms node results |
| Looking only at O(log n) while ignoring preprocessing/memory | Picks overly heavy structure | Compare total workload |

Cases to test:

- Empty array and single-element array.
- Full-array query [0,n).
- Empty-range query [i,i) (for min, specify behavior or reject).
- Updating first and last elements.
- Negative values, zeros, and duplicate values.
- Multiple consecutive updates before querying.
- Queries hitting exact 2^k block boundaries of sparse tables/Fenwick.

## 20. Selection Workflow and Self-Check Questions

When approaching a range query problem:

1. **List the operations:** sum, min, max, GCD, or custom combine?
2. **Identify properties:** is the operation associative, idempotent, with an identity?
3. **Identify updates:** none, point updates, or range updates?
4. **Estimate workload:** number of builds, queries, updates, and size n.
5. **Choose static structures:** prefix sums for sums; sparse tables for static min/max/GCD.
6. **Choose dynamic structures:** Fenwick for sums with point updates; segment trees for general combines and flexible updates.
7. **Lock down boundary conventions:** API uses [left,right), validating empty ranges and out-of-bounds indices.
8. **Compare practical costs:** preprocessing time, O(n) vs. O(n log n) space, cache, and code complexity.
9. **Test after updates:** compare against direct array scans over random intervals in the project's test suite.

### Self-Check Questions

1. Why do prefix sums return range sums in O(1)?
2. Why does a single-point update force a static prefix array to fix O(n) values?
3. Which segment lengths does a sparse table store results for?
4. Why can a sparse table use two overlapping blocks to return min in O(1)?
5. How does idempotence differ from associativity?
6. Why cannot the overlapping two-block sparse table formula be used directly for sum?
7. How does Fenwick use lowbit to select query blocks and update blocks?
8. Why does Fenwick fit sum well but not arbitrary range min?
9. Which properties of the combine operation does a segment tree require?
10. Why are both queries and point updates O(log n) in a segment tree?
11. What kind of updates does lazy propagation solve?
12. When is a disjoint sparse table useful?
13. If data is static and only many min queries are asked, which structure should you choose?
14. If data undergoes point updates and range sums are needed, which structure should you choose?
15. If range updates and range min queries are needed, why is a lazy segment tree usually suitable?

**Takeaway:** choose the structure by **operation + update pattern + workload**. Prefix arrays give O(1) static sums; sparse tables give O(1) static idempotent queries like min/max/GCD; Fenwick gives O(log n) point updates and prefix/range sums; segment trees support general associative combines, O(log n) point updates, and extend to range updates via lazy propagation. Do not look only at query speed: account for build time, update cost, memory, and algebraic properties of the combine operation.
