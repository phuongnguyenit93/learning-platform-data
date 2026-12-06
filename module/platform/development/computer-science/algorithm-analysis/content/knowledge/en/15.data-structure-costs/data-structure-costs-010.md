# Segment trees and Fenwick trees by structural depth

Both segment trees and Fenwick trees (also called Binary Indexed Trees) support aggregate queries over a sequence without re-traversing all elements. What they share is exploiting hierarchical structure or binary decomposition to limit the number of data regions that must be examined. When a sequence has \(n\) elements, structural depth is usually proportional to \(\log_2 n\), because each descent or index jump narrows the scope according to a binary rule.

Even so, the two structures do not share the same organization. A segment tree partitions the index domain into subsegments and stores aggregate information at each node. A Fenwick tree uses the bits of an index to determine which prefix segments are grouped into each slot of an array. Structural depth explains why common operations cost \(O(\log n)\), yet node count, combination count, update method, and supported aggregation types differ.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, data structure cost analysis must clearly specify element count, number of levels, node or iteration count, per-node cost, and storage memory. This lesson builds from the hierarchical structure of segment trees and the binary decomposition of Fenwick trees, then derives construction, query, update, memory costs, and variants. Formulas assume combining values has \(O(1)\) cost; if each value is a large object or combining takes size-dependent time, that cost must be added to the analysis.

## 1. Why does structural depth matter?

An algorithm scanning an entire sequence can need \(O(n)\) steps. If each step splits the domain into two roughly equal parts and only continues processing a small number of parts, the number of required levels is:

\[
H=\lceil\log_2 n\rceil.
\]

Indeed, after \(h\) halvings, the size of a segment does not exceed:

\[
\left\lceil\frac{n}{2^h}\right\rceil.
\]

For a segment to have at most one element, we need \(2^h\ge n\), equivalent to \(h\ge\log_2 n\).

If each level processes only a constant number of nodes or performs a constant number of operations, total cost is \(O(\log n)\). If one level processes \(\Theta(n)\) elements, total cost can still be \(O(n\log n)\) or another order. Therefore, one cannot merely say “there are logarithmic levels” and conclude every operation is \(O(\log n)\); work at each level must be counted.

Both structures in this lesson exploit structural depth:

- A segment tree has height \(O(\log n)\); a point update follows one path from root to leaf.
- A Fenwick tree iterates through indices formed by adding or subtracting the lowest set bit value; each iteration changes at least one significant bit and iteration count is bounded by \(O(\log n)\).

## 2. The range sum problem

Consider the sequence:

\[
A[1],A[2],\ldots,A[n].
\]

We need to support two operations:

1. Update the value at a position \(i\).
2. Compute the sum over index range \([l,r]\):

\[
\operatorname{sum}(l,r)=\sum_{i=l}^{r}A[i].
\]

If each query scans directly from \(l\) to \(r\), time is \(O(r-l+1)\), worst-case \(O(n)\). If there are many queries, total time can be very large.

A prefix-sum array answers range sum queries in \(O(1)\), yet when one element changes, many subsequent prefix sums must be updated, costing \(O(n)\). Segment trees and Fenwick trees balance both operations: they usually support point updates and sum queries in \(O(\log n)\).

We use sum as the example because addition is easy to understand. Many ideas generalize to other associative operations, though Fenwick trees have algebraic limitations to keep in mind.

## 3. Segment trees represent nested segments

A segment tree is a binary tree where each node represents a contiguous segment of the sequence. The root represents the entire segment \([1,n]\). If a node represents \([L,R]\) with \(L<R\), we split at:

\[
M=\left\lfloor\frac{L+R}{2}\right\rfloor
\]

into two child segments:

\[
[L,M]\quad\text{and}\quad[M+1,R].
\]

The process continues until each leaf represents exactly one element. Each node stores the aggregate value of the segment it represents. For the sum problem:

\[
tree[v]=\sum_{i=L}^{R}A[i].
\]

The two child nodes have disjoint segments whose union equals the parent node's segment. Hence the sum at the parent is the sum of the two children.

~~~mermaid
flowchart TD
    A["[1,8]"] --> B["[1,4]"]
    A --> C["[5,8]"]
    B --> D["[1,2]"]
    B --> E["[3,4]"]
    C --> F["[5,6]"]
    C --> G["[7,8]"]
    D --> H["[1,1]"]
    D --> I["[2,2]"]
    E --> J["[3,3]"]
    E --> K["[4,4]"]
    F --> L["[5,5]"]
    F --> M["[6,6]"]
    G --> N["[7,7]"]
    G --> O["[8,8]"]
~~~

The diagram uses \(n=8\) to illustrate a completely balanced tree. For arbitrary \(n\), some leaves may sit one level apart in depth, yet height remains \(O(\log n)\).

## 4. Number of levels and nodes in a segment tree

If \(n=2^h\), the perfectly balanced partition tree has:

- \(h+1\) levels counting the root at level 0 and leaves at level \(h\).
- \(2^d\) nodes at level \(d\).
- \(2^h=n\) leaves.
- Total number of nodes:

\[
1+2+4+\cdots+2^h=2^{h+1}-1=2n-1.
\]

Since \(h=\log_2 n\), height is \(\Theta(\log n)\), while total node count is \(\Theta(n)\).

When \(n\) is not a power of 2, the midpoint-splitting tree has height \(O(\log n)\). The number of nodes in a full binary tree with \(n\) leaves where every internal node has two children is \(2n-1\). Some array implementations allocate \(4n\) slots to simplify indexing; that is a safe capacity bound, not meaning the tree actually has \(4n\) useful nodes.

In iterative implementations, one often picks \(S=2^h\) as the smallest power of 2 not less than \(n\), places leaves at the bottom layer, and uses about \(2S\) slots. Because \(S<2n\) for \(n>1\), memory remains \(O(n)\).

## 5. Building a segment tree

For a sum tree, each leaf stores one element and each internal node stores the sum of its two children.

~~~text
build(v, L, R):
    if L == R:
        tree[v] = A[L]
        return

    M = floor((L + R) / 2)
    build(2 * v, L, M)
    build(2 * v + 1, M + 1, R)
    tree[v] = tree[2 * v] + tree[2 * v + 1]
~~~

Each node is created and computed exactly once. The tree has \(O(n)\) nodes, each node performs \(O(1)\) work, so:

\[
T_{\mathrm{build}}(n)=O(n).
\]

We can write the recurrence:

\[
B(n)=B(\lfloor n/2\rfloor)+B(\lceil n/2\rceil)+O(1),
\]

with \(B(1)=O(1)\). The tree has \(n\) leaves and \(O(n)\) internal nodes, so total work is \(O(n)\).

Another way to build is starting from leaves and combining bottom-up. If the tree is stored in an array of size \(2S\), we iterate through internal nodes in descending order to compute each parent after both children are ready.

## 6. Point update in a segment tree

When replacing \(A[i]\) with a new value, only nodes representing segments containing \(i\) are affected. From the root, we descend the branch containing \(i\) down to the leaf, update the leaf, and then recompute parent nodes on the way back up.

~~~text
update(v, L, R, i, x):
    if L == R:
        tree[v] = x
        return

    M = floor((L + R) / 2)
    if i <= M:
        update(2 * v, L, M, i, x)
    else:
        update(2 * v + 1, M + 1, R, i, x)

    tree[v] = tree[2 * v] + tree[2 * v + 1]
~~~

Each level enters only one of the two branches. The path length from root to leaf is \(O(\log n)\); each level performs \(O(1)\) comparisons and combinations. Therefore:

\[
T_{\mathrm{update}}(n)=O(\log n).
\]

The key point is that updating does not traverse all leaves. It updates only one path through the tree, with at most one node at each level.

If the update adds \(\Delta\) rather than assigning a new value, we can add \(\Delta\) to the leaf and to every node along the path. Cost remains \(O(\log n)\).

## 7. Range query in a segment tree

To compute the sum of \([l,r]\), the query function receives a node currently representing \([L,R]\). There are three cases:

1. **Disjoint:** if \([L,R]\) does not intersect \([l,r]\), return the identity element of the combining operation, which is 0 for addition.
2. **Completely contained:** if \([L,R]\subseteq[l,r]\), return the value stored at the node.
3. **Partial overlap:** query both children and sum the results.

~~~text
query(v, L, R, l, r):
    if R < l or r < L:
        return 0

    if l <= L and R <= r:
        return tree[v]

    M = floor((L + R) / 2)
    leftSum = query(2 * v, L, M, l, r)
    rightSum = query(2 * v + 1, M + 1, R, l, r)
    return leftSum + rightSum
~~~

At each level, at most two boundary segments are partially split: the segment containing \(l\) and the segment containing \(r\). Segments lying completely inside the query are accepted at the current node without going deeper. Therefore, the number of visited nodes is \(O(\log n)\), and:

\[
T_{\mathrm{query}}(n)=O(\log n).
\]

For querying the whole \([1,n]\), the root answers immediately in \(O(1)\). For an arbitrary segment query, the worst-case bound is \(O(\log n)\).

## 8. Why does a range query need only a logarithmic number of nodes?

A contiguous segment \([l,r]\) can be expressed as the union of several disjoint node segments in the tree. These segments are called canonical segments.

At each level, only branches adjacent to the two boundaries \(l\) and \(r\) can continue being split. Branches completely inside the query segment are taken whole; branches outside are skipped. Because there are at most two boundaries and height is \(O(\log n)\), the number of canonical segments is \(O(\log n)\).

For example, in an 8-element tree, querying \([2,7]\) can be decomposed into:

\[
[2,2]\cup[3,4]\cup[5,6]\cup[7,7].
\]

We sum the four corresponding node values. For another segment, the number of canonical nodes changes yet remains bounded by a constant times height.

This argument explains the \(O(\log n)\) bound without assuming queries always have small length.

## 9. Segment trees with general combining operations

A segment tree does not only store sums. Each node can store an aggregate value formed from its two child segments via a combining operation \(\oplus\):

\[
value(parent)=value(left)\oplus value(right).
\]

To query a range by combining nodes in proper order, the operation usually needs associativity:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

If there is an identity element \(e\) satisfying:

\[
e\oplus x=x\oplus e=x,
\]

we can use \(e\) as the result for disjoint segments.

Examples:

| Information stored at node | Combining operation | Identity element |
|---|---|---|
| Sum | Addition | 0 |
| Product | Multiplication | 1 |
| Minimum value | min | \(+\infty\) |
| Maximum value | max | \(-\infty\) |
| Greatest common divisor | gcd | 0 |
| Sum and element count | Componentwise addition | \((0,0)\) |

If the combining operation is non-commutative, the order of combining query nodes must strictly follow left-to-right order. A segment tree can still handle many associative operations, yet result merging must not arbitrarily reorder operands.

## 10. Range updates with lazy propagation

If we need to add a value to every element in range \([l,r]\), updating element by element would cost \(O(n)\) in the worst case. A segment tree can be extended with **lazy propagation**: storing a pending update to apply to the entire child segment, pushing information downward only when descending is needed.

For range sum queries and range addition, each node stores:

- The sum value of the segment.
- The pending addition not yet pushed to its two children.

If node segment \([L,R]\) has \(\Delta\) added, the sum increases:

\[
tree[v]\leftarrow tree[v]+\Delta(R-L+1).
\]

At the same time, record \(\Delta\) as a pending update. When children need to be processed, push the pending addition down to both child nodes, update their sums according to segment lengths, and clear the pending tag at the parent.

A range update or range query visits only \(O(\log n)\) boundary nodes and a constant number of canonical nodes per level. With a lazy update suited to the stored quantity, time is usually \(O(\log n)\).

Not every update can be made lazy simply. One must check whether the update can be represented and combined at a node using a constant amount of information. If the update transforms value structure in a way that cannot be aggregated from node data, lazy propagation may need more complex state or be unsuitable.

## 11. Fenwick trees store prefix segments of lengths by lowest set bit

A Fenwick tree is usually implemented using a 1-indexed array from 1 to \(n\). Each slot at index \(i\) stores the sum of a segment ending at \(i\):

\[
bit[i]=\sum_{j=i-\operatorname{lowbit}(i)+1}^{i}A[j].
\]

Here:

\[
\operatorname{lowbit}(i)=i\ \&\ (-i)
\]

is the value of the lowest set 1-bit in the binary representation of the positive integer \(i\).

Examples:

| \(i\) | Binary | lowbit(i) | Stored segment |
|---:|---:|---:|---|
| 1 | 0001 | 1 | [1,1] |
| 2 | 0010 | 2 | [1,2] |
| 3 | 0011 | 1 | [3,3] |
| 4 | 0100 | 4 | [1,4] |
| 5 | 0101 | 1 | [5,5] |
| 6 | 0110 | 2 | [5,6] |
| 7 | 0111 | 1 | [7,7] |
| 8 | 1000 | 8 | [1,8] |

A Fenwick tree is not necessarily a pointer-based tree with left and right nodes like a segment tree. It is an array where parent-child relations are encoded by bitwise operations on indices. The name “tree” describes the hierarchical relation among slots.

## 12. Prefix sum query in a Fenwick tree

Define:

\[
prefix(i)=\sum_{j=1}^{i}A[j].
\]

To compute the prefix sum, we add segments stored at each slot, then move to index:

\[
i\leftarrow i-\operatorname{lowbit}(i).
\]

Pseudocode:

~~~text
prefixSum(i):
    result = 0
    while i > 0:
        result += bit[i]
        i -= i & -i
    return result
~~~

The collected segments are disjoint and their union equals \([1,i]\). Each step removes the lowest set 1-bit from the index, so the number of steps does not exceed the number of 1-bits in \(i\), at most \(\lfloor\log_2 n\rfloor+1\).

Therefore:

\[
T_{\mathrm{prefix}}(n)=O(\log n).
\]

The case \(i=0\) returns 0 immediately.

## 13. Range sum query via two prefix sums

For sums, we have:

\[
\operatorname{sum}(l,r)=prefix(r)-prefix(l-1).
\]

Pseudocode:

~~~text
rangeSum(l, r):
    return prefixSum(r) - prefixSum(l - 1)
~~~

Two prefix queries, each \(O(\log n)\), so:

\[
T_{\mathrm{rangeSum}}(n)=O(\log n).
\]

This is an advantage of addition: having subtraction to remove the prefix \([1,l-1]\). This formula generalizes to operations with an appropriate inverse, yet does not apply directly to all associative operations such as min or max.

## 14. Point update in a Fenwick tree

When adding \(\Delta\) to \(A[i]\), we must update every Fenwick slot whose stored segment contains position \(i\). The next index is computed by:

\[
i\leftarrow i+\operatorname{lowbit}(i).
\]

Pseudocode:

~~~text
add(i, delta):
    while i <= n:
        bit[i] += delta
        i += i & -i
~~~

Each step turns on or shifts to a higher-weight bit in the next index. The number of steps is bounded by \(O(\log n)\), so:

\[
T_{\mathrm{update}}(n)=O(\log n).
\]

If assigning \(A[i]=x\) instead of adding, the old value must be known to compute:

\[
\Delta=x-A[i].
\]

Then call the update operation with \(\Delta\) and update the copy of \(A[i]\) if the program maintains it.

## 15. Why do Fenwick loops take at most a logarithmic number of steps?

In a prefix query, the operation:

\[
i\leftarrow i-\operatorname{lowbit}(i)
\]

removes the lowest 1-bit of \(i\). A positive integer not exceeding \(n\) has at most \(\lfloor\log_2 n\rfloor+1\) bits, so the loop executes at most \(O(\log n)\) times.

In an update, the operation:

\[
i\leftarrow i+\operatorname{lowbit}(i)
\]

moves the index to a slot with a larger segment and ends when \(i>n\). This can be analyzed via binary blocks: each transition modifies trailing bits and climbs one hierarchical level. Step count is also bounded by \(O(\log n)\).

For example, with \(n=8\), updating at \(i=3\) traverses:

\[
3\rightarrow4\rightarrow8
\]

and stops when the next step exceeds 8. A prefix query at \(i=7\) traverses:

\[
7\rightarrow6\rightarrow4\rightarrow0.
\]

Iteration count is less than or equal to the relevant bit count in the index, not directly dependent on the queried range length.

## 16. Building a Fenwick tree: per-update versus linear construction

The simplest way to build a Fenwick tree is starting from an array of zeros and calling the update operation for each element. Each update is \(O(\log n)\), so total time is:

\[
O(n\log n).
\]

One can build faster in \(O(n)\) by initializing each slot with the element value and then propagating each node's sum to its Fenwick parent:

~~~text
for i = 1 to n:
    bit[i] += A[i]
    parent = i + (i & -i)
    if parent <= n:
        bit[parent] += bit[i]
~~~

After processing \(i\), the value at that slot already holds the corresponding segment sum. We add it to the parent index, whose larger segment covers the current segment. Ascending iteration ensures contributions from child segments are transferred before the parent is processed.

Each index performs a constant number of operations, so linear construction takes:

\[
T_{\mathrm{build}}(n)=O(n).
\]

Both build methods are correct; repeated update calls are easier to write and verify, while parent propagation reduces build time when \(n\) is large.

## 17. Comparing segment trees and Fenwick trees by structural depth

| Criterion | Segment tree | Fenwick tree |
|---|---|---|
| Structure | Binary tree partitioning segments | Array with bitwise hierarchical relations |
| Height/step count | \(O(\log n)\) | \(O(\log n)\) loop iterations |
| General build | \(O(n)\) | \(O(n)\) linear or \(O(n\log n)\) via repeated updates |
| Point update | \(O(\log n)\) | \(O(\log n)\) |
| Range sum | \(O(\log n)\) | \(O(\log n)\) via two prefixes |
| Memory | \(O(n)\), often allocates around \(4n\) or \(2S\) | \(O(n)\), one array of size \(n+1\) |
| Aggregation | Many associative operations | Most natural for prefix sums and compatible updates |
| Lazy range update | Can support many forms if lazy info can be designed | Needs specialized variants, not basic Fenwick |
| Arbitrary range query | Supported directly via segment decomposition | Usually relies on difference of two prefixes for invertible ops |

Both have logarithmic time for point updates and sum queries, yet a Fenwick tree is usually leaner in memory and constant factors for prefix sums. A segment tree is more flexible when the combining operation is min, max, gcd, or a complex aggregate structure.

## 18. Same logarithmic level count, yet different actual operation counts

Big-O notation \(O(\log n)\) ignores constant factors. In a segment tree, a query may visit nodes on both boundary branches, checking segment overlap, checking containment, and combining results. Point updates traverse a path from root to leaf and recompute parent nodes.

In a Fenwick tree, a prefix query typically performs one addition and one lowest-bit subtraction per loop iteration. An update performs one slot addition and one lowest-bit addition to the index. Contiguous array layout also keeps memory access quite compact.

Therefore, for simple sum problems, Fenwick trees usually have smaller constant factors. Yet this is not a guarantee for every language or workload; memory layout, data types, combination count, and specific implementation can alter results.

One should not conclude two structures have equal performance merely because both are \(O(\log n)\). Nor should one conclude a Fenwick tree is always faster than a segment tree without considering the operation and update requirements.

## 19. Which operations suit a Fenwick tree?

A basic Fenwick tree is naturally designed for prefix sums with additive point updates. Addition has convenient properties:

- Associativity: grouping elements into segments does not alter the sum.
- Has an identity element 0.
- Has an inverse (subtraction) to obtain range sums from two prefix sums.

For other operations:

- **Sum:** well supports additive point updates and range sum queries.
- **XOR:** is its own inverse, so a Fenwick tree can handle point XOR updates and range XOR queries similarly.
- **Min/max:** prefix queries can be supported under certain monotonic update models, yet arbitrary range min cannot be obtained by subtracting two prefix values. Arbitrary increases or decreases are also not handled as simply as sums in a basic Fenwick tree.
- **GCD:** can support certain prefix queries or special structures, yet lacks a corresponding inverse to get range gcd from two prefix gcds.

If arbitrary range min/max queries with arbitrary point updates are needed, a segment tree is usually the more direct choice.

## 20. Segment trees support more flexible combining operations

With a segment tree, each node stores an aggregate value of its segment. As long as an appropriate combining operation exists and combining cost is controlled, addition can be replaced with:

- min or max.
- GCD or LCM if value ranges and overflow are handled.
- \((sum,count)\) pairs.
- Matrices or transformation functions with associative multiplication.
- Prefix, suffix, and maximum subarray sum information for subsequence problems.

For example, to query the minimum value on a range:

\[
tree[v]=\min(tree[left],tree[right]).
\]

The identity element for a disjoint segment is \(+\infty\). Range queries use the same recursive structure as the sum problem, only replacing addition with min.

If each node stores a matrix of size \(d\times d\), combining can cost \(O(d^3)\) with standard matrix multiplication. Then a query is no longer \(O(\log n)\) constant-time operations; time cost is \(O(d^3\log n)\). Depth remains logarithmic, yet per-level cost is no longer constant in \(d\).

## 21. Fenwick variant for range updates and point queries

A Fenwick tree can handle additive range updates on \([l,r]\) and single-point value queries using a difference array:

\[
D[1]=A[1],\qquad D[i]=A[i]-A[i-1].
\]

When adding \(\Delta\) to every \(A[i]\) with \(l\le i\le r\), it suffices to do:

\[
D[l]\mathrel{+}=\Delta,\qquad D[r+1]\mathrel{-}=\Delta
\]

if \(r+1\le n\).

The value at point \(i\) is the prefix sum:

\[
A[i]=\sum_{j=1}^{i}D[j].
\]

Thus one Fenwick tree over the difference array can be used:

- Range update: two point updates, \(O(\log n)\).
- Point query: one prefix query, \(O(\log n)\).

To support both range updates and range sum queries, two Fenwick trees can be used with a weighted prefix-sum formula. This is an advanced variant; it must be derived from the difference array and not confused with a basic single-array Fenwick tree.

## 22. Segment tree variants: iterative and recursive trees

A segment tree can be implemented recursively with node and segment parameters, or via an iterative array:

- Recursive form directly represents segments and easily extends to lazy propagation.
- Iterative form places leaves at the bottom layer and each parent at half its child's index, usually using an array of size \(2S\).

With an iterative tree, update the leaf and walk upward:

~~~text
update(i, x):
    p = size + i
    tree[p] = x
    while p > 1:
        p = floor(p / 2)
        tree[p] = tree[2 * p] + tree[2 * p + 1]
~~~

Range queries can use two pointers, left and right, advancing them to parents each iteration and collecting nodes outside the overlapping boundary. Iteration count is \(O(\log n)\).

Both implementations have the same time and memory order. Iterative form avoids the recursive call stack; recursive form is usually easier to read when segments are uneven or lazy propagation is present.

## 23. Index handling and boundary bugs

Traditional Fenwick trees use 1-based indexing. If 0 is used, taking the lowest set bit at 0 yields 0, causing the update loop not to advance. Therefore:

- Convert 0-based array position \(p\) to Fenwick index \(p+1\).
- When querying the prefix of the first \(p\) elements in a 0-based array, map to the corresponding index.
- Check \(l\le r\), \(1\le l\le n\), and handle empty segments by convention.

With segment trees, be consistent between closed intervals \([L,R]\) and half-open intervals \([L,R)\). Both conventions work, yet midpoint formulas and overlap conditions differ.

Common bugs include:

- Mixing up 0-based and 1-based indices.
- Calling Fenwick update at index 0.
- Forgetting to subtract the prefix sum at \(l-1\) when querying a range sum.
- Miscomputing the lowest set bit value of an index.
- Using the wrong identity element for disjoint segments in a segment tree.
- Failing to recompute parent nodes after modifying a leaf.
- Splitting segments incorrectly, causing an element to be missed or double-counted.
- Using a nonexistent inverse operation to derive a range result from two prefixes.

## 24. Structural memory analysis

A segment tree stores one aggregate value per node. With \(n\) leaves and a full binary tree, the useful node count is \(2n-1\); array implementations usually allocate up to about \(4n\) or \(2S\). Thus memory is \(O(n)\).

A Fenwick tree stores \(n+1\) slots when using 1-based indexing and leaving slot 0 unused. Memory is also \(O(n)\), usually with a smaller constant factor than a segment tree for simple sum problems.

If each node stores multiple fields, such as sum, min, max, and a lazy tag, actual memory grows with record size. If stored values are large integers, strings, or matrices, the size of each value must be counted rather than only counting nodes.

Besides data arrays and tree structures, a recursive segment tree uses a call stack of depth \(O(\log n)\). Fenwick trees usually use loops and thus need no recursive call stack.

## 25. Choosing a segment tree or a Fenwick tree?

One can use the following questions:

| Need | Usually suitable structure |
|---|---|
| Additive point update and prefix sum query | Fenwick |
| Point update and range sum query | Fenwick or segment tree |
| Arbitrary range min/max query and arbitrary point update | Segment tree |
| Combining operation is a general monoid | Segment tree |
| Range updates with lazy propagation | Segment tree |
| Want compact array storage and simple sum operations | Fenwick |
| Need to store multiple aggregate statistics per segment | Segment tree |
| Need range queries for an operation without an inverse | Usually segment tree |

This is an initial selection guide. Certain Fenwick variants can handle additional update or query forms; certain specialized segment trees can reduce cost or memory. Always start from the exact operations that must be supported.

## 26. Procedure for deriving complexity from structural depth

When encountering a hierarchical structure or an index-jumping loop, follow this procedure:

1. **Identify input size** \(n\) and index domain.
2. **Identify structural levels.** Does each level represent smaller segments, larger blocks, or part of a binary representation?
3. **Find the shrinking or growing rule.** For instance, segment halves, or index changes by lowest set bit value.
4. **Compute maximum level count.** Prove it is \(O(\log n)\) or another function.
5. **Count nodes/iterations per level.** A path has one node per level; a range query has a constant number of boundary nodes per level.
6. **Compute local cost.** How much do comparisons, additions, mins, allocations, or data combinations cost?
7. **Sum across levels.** If each level is \(O(1)\) work then total is \(O(\log n)\); if each level is \(O(n)\), the result differs.
8. **Count total stored nodes.** Logarithmic height does not imply a logarithmic total number of nodes.
9. **Analyze each operation separately.** Build, point update, range update, and query can have different bounds.
10. **State assumptions and worst cases.** Distinguish worst-case, expected, and amortized when structures involve expansion or randomization.

## 27. Common mistakes

- **Confusing height with total node count.** A segment tree has \(O(\log n)\) height yet stores \(O(n)\) nodes.
- **Assuming every segment tree operation is \(O(\log n)\).** Building the entire tree is \(O(n)\); some extended operations can have other costs.
- **Not counting visited nodes per level.** Range queries require an argument about the two boundaries and canonical segments.
- **Treating a Fenwick tree as an explicit two-child binary tree.** Its relations are encoded via indices and lowest set bits.
- **Thinking every operation works with a basic Fenwick tree.** Arbitrary range min/max cannot be taken as the difference of two prefixes like sums.
- **Confusing Fenwick iteration count with segment size.** Iteration count depends on the bit count of the index, not the number of elements in the range.
- **Building a Fenwick tree with \(n\) updates yet writing \(O(n)\) complexity.** That approach costs \(O(n\log n)\); parent propagation must be used to achieve \(O(n)\).
- **Ignoring combining operation cost.** If each node stores a matrix or large structure, per-level cost is no longer \(O(1)\).
- **Using Fenwick index 0.** Lowest set bit at 0 equals 0, so the update loop may fail to advance.
- **Forgetting memory accounting.** Both structures use \(O(n)\), yet constant factors and per-node fields differ.
- **Concluding Fenwick is always faster.** Actual constants depend on operation, aggregation, implementation, and data characteristics.

## 28. Self-check

**Question 1.** Why does a point update in a segment tree take \(O(\log n)\) time?

**Answer:** Only nodes on the path from the root to the leaf containing that point need to change. This path has length equal to tree height, \(O(\log n)\), and each node requires constant work.

**Question 2.** Why does a range sum query in a segment tree visit only \(O(\log n)\) nodes?

**Answer:** At each level at most two boundary segments are split further; segments completely inside the query are taken immediately, while outside segments are skipped. Canonical and boundary node counts are therefore proportional to height.

**Question 3.** What is the lowest set bit value of index 12 and why?

**Answer:** \(12\) in binary is \(1100_2\); the lowest 1-bit has weight 4, so the lowest set bit value is 4.

**Question 4.** How is a range sum query \([l,r]\) computed with a Fenwick tree?

**Answer:** Subtract the prefix sum at \(l-1\) from the prefix sum at \(r\), because the first prefix sum contains both the target segment and the prefix before \(l\).

**Question 5.** Why cannot a basic Fenwick tree obtain arbitrary range min as the difference of two prefix mins?

**Answer:** The min operation has no inverse operation to remove the shared prefix part. A segment tree can combine min over canonical segments and is thus more suitable.

**Question 6.** How much time does building a Fenwick tree by calling update for every element cost?

**Answer:** Each update is \(O(\log n)\), so calling it \(n\) times costs \(O(n\log n)\). It can be built linearly in \(O(n)\) by propagating each slot's sum to its Fenwick parent index.

---

Segment trees and Fenwick trees both exploit level structure to avoid scanning the entire sequence on each operation. A segment tree partitions the domain into nested segments, whereas a Fenwick tree groups prefix segments by the lowest set bit of indices. Both typically achieve \(O(\log n)\) point updates and sum queries, yet differ in node count, query mechanics, supported operations, and range-update capability. When analyzing, prove the number of levels, count per-level work, add combining operation cost, and account for memory separately; from there choose the structure matching the exact set of operations required.
