# Recursion trees: per-node, per-level, and total cost

A recursion tree is a visual way to solve a recurrence relation. Each node represents an algorithm call; child nodes represent the smaller subproblems that call creates. To compute the running time, we assign a cost to each node and sum the costs of the entire tree.

This method helps answer three different questions:

- **Per-node cost:** how much work does a call do outside its child calls?
- **Per-level cost:** how much total work do all calls at the same depth contribute?
- **Total tree cost:** summing the costs of all nodes, including base-case calls, what running time do we get?

A tree can be very deep yet have few nodes per level; it can also be shallow yet have very many nodes. Similarly, the number of nodes is not enough to determine the time if the costs at the nodes differ. Therefore, one must combine the tree shape with the cost function of each call.

This lesson belongs to the course **Computer Science Algorithm Analysis**, which studies the correctness, time, and memory of algorithms with respect to input scale. We will build the method for computing per-node, per-level, and total tree costs; analyze geometric sum patterns; apply it to binary search, merge sort, quicksort, and Fibonacci; and distinguish sequential total work from critical-path time in the parallel model.

After this lesson, you will be able to:

- Draw a recursion tree from a recurrence relation.
- Determine the non-recursive cost at a node of size \(m\).
- Compute the total cost at level \(k\) by summing the costs of all nodes at that level.
- Determine the height, number of leaves, and total number of nodes of the tree in suitable cases.
- Sum the cost of the entire tree to deduce the running time.
- Recognize when the root, middle levels, or leaves dominate the sum.
- Analyze unbalanced trees or trees with data-dependent subproblem sizes.
- Distinguish total work, stack depth, and parallel execution time.

## 1. What does a recursion tree represent?

Consider an algorithm with the recurrence relation:

\[
T(n)=2T(n/2)+\Theta(n),
\]

with constant-cost base cases.

A call of size \(n\):

1. Performs non-recursive work of cost \(\Theta(n)\).
2. Creates two child calls, each of size \(n/2\).
3. Waits for the two child calls to finish and returns the result.

We represent this structure with a tree:

~~~text
                         n
                    /         \
                  n/2         n/2
                 /   \       /   \
               n/4   n/4   n/4   n/4
               ...   ...   ...   ...
~~~

- The root is the initial call.
- Each node is a call processing a subproblem.
- An edge connects a call to a child call it creates.
- A leaf is a call reaching a base case.
- The depth of a node is the number of edges from the root to that node.

If the child calls are executed sequentially, the total time is the sum of costs at all nodes. The tree describes all calls made, including calls that have already finished before the next branch begins.

A recursion tree is therefore a way of rewriting the recurrence as a sum:

\[
T(n)=\sum_{v\in\mathcal{T}(n)}c(v),
\]

where \(\mathcal{T}(n)\) is the set of all nodes of the tree and \(c(v)\) is the cost at node \(v\), including the cost at leaves according to the chosen convention.

## 2. Cost at a node

Let \(m\) be the problem size processed at a node. The per-node cost is usually the work performed directly in that call, excluding the time inside child calls.

Notation:

\[
c(v)=g(m_v),
\]

where \(m_v\) is the problem size at node \(v\), and \(g\) is the non-recursive cost function.

Operations that may be included in \(g(m)\):

- Checking the base case.
- Computing the split position or choosing a pivot.
- Partitioning data.
- Copying or allocating subarrays.
- Merging or combining results.
- Scanning elements not belonging to child calls.
- Reading and writing data if the cost model includes I/O.
- Creating and scheduling tasks if the execution model requires accounting for this.

### Example: three types of node costs

| Work at a call of size \(m\) | Typical node cost |
|---|---:|
| Comparing a constant number of elements | \(\Theta(1)\) |
| Scanning the entire data segment | \(\Theta(m)\) |
| Comparing every pair of elements in the segment | \(\Theta(m^2)\) |

One should not assign cost \(\Theta(1)\) to every node merely because every call has roughly the same number of lines of code. A single line scanning an array still has a cost depending on the array size.

### Cost of leaves

A leaf is a call that creates no further child calls. If the base case handles at most a constant number of elements, the cost per leaf is usually \(\Theta(1)\).

However, not every base case has constant cost. A base call may handle a small array whose threshold size is treated as a constant; then the cost is still constant with respect to \(n\). If the threshold depends on \(n\), or a leaf needs to process large data, it must be modeled separately.

To avoid double counting, one can choose one of two ways:

- Assign \(g(m)\) to internal nodes and assign base costs to leaves.
- Assign the total cost of each call, including leaves, into \(c(v)\).

Then add each operation exactly once.

## 3. Cost at a level

Level \(k\) consists of all nodes with depth \(k\), with the root at level \(0\).

Let \(\mathcal{L}_k\) be the set of nodes at level \(k\). The total non-recursive cost at that level is:

\[
\boxed{
W_k=\sum_{v\in\mathcal{L}_k}g(m_v)
}
\]

This formula works even when nodes have different sizes.

For a regular tree with \(a\) child calls at each node and each subproblem size equal to \(1/b\) of the parent size, we have:

- Number of nodes at level \(k\): \(a^k\).
- Size of each node at level \(k\): \(n/b^k\).
- Cost of each node at level \(k\): \(g(n/b^k)\).

Therefore:

\[
\boxed{
W_k=a^k g(n/b^k).
}
\]

This is the most important formula when analyzing balanced recursion trees.

### Example: two halving branches

With:

\[
T(n)=2T(n/2)+g(n),
\]

level \(k\) has \(2^k\) nodes, each of size \(n/2^k\). Therefore:

\[
W_k=2^k g(n/2^k).
\]

If \(g(m)=m\), we have:

\[
W_k=2^k\cdot\frac{n}{2^k}=n.
\]

The total cost at each level is linear, even though the number of nodes doubles after every level.

If \(g(m)=m^2\), we have:

\[
W_k=2^k\left(\frac{n}{2^k}\right)^2
=\frac{n^2}{2^k}.
\]

The total cost per level halves when going deeper.

## 4. Tree height and number of leaves

Height is the number of levels along the path from the root to the deepest leaf. For a uniform-division tree, the size at level \(h\) is:

\[
\frac{n}{b^h}.
\]

Suppose calls stop when the size does not exceed a constant \(n_0\). We solve:

\[
\frac{n}{b^h}\leq n_0.
\]

It follows that:

\[
h\geq\log_b\frac{n}{n_0}.
\]

Since \(n_0\) is a constant:

\[
\boxed{h=\Theta(\log n).}
\]

If each node creates \(a\) children and the tree is nearly full, the number of leaves is:

\[
L(n)=a^h.
\]

Substituting \(h=\log_b n+O(1)\):

\[
\boxed{
L(n)=\Theta(n^{\log_b a}).
}
\]

This result gives the number of base-case calls, not directly the total time. If the cost at internal nodes is large, they may dominate the sum; if the cost per node is constant, the number of nodes or number of leaves may be the main factor.

### Total number of nodes

For a full tree with \(a\) children per node and \(h\) internal levels:

\[
N_{\mathrm{internal}}
=
1+a+a^2+\cdots+a^{h-1}.
\]

If \(a>1\), this is a geometric sum:

\[
N_{\mathrm{internal}}=\Theta(a^h).
\]

Adding the leaves, the total number of nodes still has order \(\Theta(a^h)\). If \(a=1\), the tree is a single path and the total number of nodes is \(\Theta(h)\).

We must distinguish:

- Height: the deepest nesting of calls.
- Number of leaves: the number of base-case calls.
- Total number of nodes: the number of calls made.
- Total cost: the sum of costs at all nodes.

These quantities have the same order only in certain special structures.

## 5. Total tree cost

If child calls run sequentially, the total time is computed as the sum of costs of all nodes in the tree:

\[
\boxed{
T(n)=
\sum_{k=0}^{h-1}W_k
+
W_{\mathrm{leaves}}
}
\]

Where:

- \(W_k\) is the total internal-node cost at level \(k\).
- \(W_{\mathrm{leaves}}\) is the total cost of the base-case calls.

For a uniform-division tree and leaf cost \(\Theta(1)\):

\[
T(n)
=
\sum_{k=0}^{h-1}
a^k g(n/b^k)
+
\Theta(a^h).
\]

Practical calculation steps:

1. Determine the number of nodes at each level.
2. Determine the size of each node.
3. Compute the cost of one node.
4. Multiply or sum to get the cost of the entire level.
5. Sum the levels and the leaf cost.
6. Simplify the sum using arithmetic or geometric formulas or comparing dominant terms.

### Three places that can dominate the sum

- **The root or upper levels:** the cost at a single node is large and drops quickly upon division.
- **The middle levels:** many levels have nearly equal total cost.
- **The bottom levels and leaves:** the number of nodes grows rapidly, making the total cost near the bottom largest.

One cannot choose the dominant place just by looking at the number of nodes. One must compute \(W_k\).

## 6. Three common total cost patterns

Consider the uniform-division recurrence:

\[
T(n)=aT(n/b)+\Theta(n^d),
\]

with constants \(a\geq1\), \(b>1\), \(d\geq0\).

At level \(k\), the number of nodes is \(a^k\), the size of each node is \(n/b^k\), and the cost of one node is \(\Theta((n/b^k)^d)\). Hence:

\[
\begin{aligned}
W_k
&=a^k\Theta((n/b^k)^d)\\
&=\Theta\left(n^d\left(\frac{a}{b^d}\right)^k\right).
\end{aligned}
\]

Set:

\[
r=\frac{a}{b^d}.
\]

The total time depends on whether \(r\) is less than, equal to, or greater than \(1\).

### 6.1. Decreasing sum: root dominates

If \(r<1\), the level cost decreases exponentially:

\[
W_k=\Theta(n^d r^k).
\]

Sum of levels:

\[
\sum_{k=0}^{h-1}W_k
=
\Theta(n^d)\sum_{k=0}^{h-1}r^k
=
\Theta(n^d),
\]

because the geometric sum with \(0<r<1\) is bounded by a constant.

In this case, the cost at the root and the first few levels dominates the sum. The leaf cost has order \(n^{\log_b a}\), smaller than \(n^d\) since \(a<b^d\).

Example:

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

At level \(k\):

\[
W_k
=
2^k\Theta((n/2^k)^2)
=
\Theta(n^2/2^k).
\]

Therefore:

\[
T(n)
=
\Theta\left(
n^2+\frac{n^2}{2}+\frac{n^2}{4}+\cdots
\right)
=
\boxed{\Theta(n^2)}.
\]

### 6.2. Constant sum across levels: all levels contribute equally

If \(r=1\), we have:

\[
W_k=\Theta(n^d)
\]

at every level. The tree has \(\Theta(\log n)\) levels, so:

\[
\boxed{T(n)=\Theta(n^d\log n).}
\]

Example:

\[
T(n)=2T(n/2)+\Theta(n).
\]

At level \(k\):

\[
W_k
=
2^k\Theta(n/2^k)
=
\Theta(n).
\]

There are \(\Theta(\log n)\) internal levels, and the total leaf cost is \(\Theta(n)\). Thus:

\[
T(n)=\Theta(n\log n).
\]

### 6.3. Increasing sum: bottom levels dominate

If \(r>1\), the level cost grows exponentially:

\[
W_k=\Theta(n^d r^k).
\]

The levels near the leaves dominate the sum. With \(h=\log_b n+O(1)\), the cost of the last level has order:

\[
n^d r^h
=
\Theta(n^{\log_b a}).
\]

Hence:

\[
\boxed{T(n)=\Theta(n^{\log_b a}).}
\]

Example:

\[
T(n)=4T(n/2)+\Theta(n).
\]

At level \(k\):

\[
W_k
=
4^k\Theta(n/2^k)
=
\Theta(n2^k).
\]

The cost doubles across each level. Since there are about \(\log_2 n\) levels, the last level has cost of order:

\[
n\cdot 2^{\log_2 n}=n^2.
\]

The sum is an increasing geometric progression, so:

\[
T(n)=\Theta(n^2).
\]

### Summary table

| Ratio \(r=a/b^d\) | Per-level cost | Dominant part | Total time |
|---|---|---|---|
| \(r<1\) | Decreasing | Root and upper levels | \(\Theta(n^d)\) |
| \(r=1\) | Same order | All levels | \(\Theta(n^d\log n)\) |
| \(r>1\) | Increasing | Bottom levels and leaves | \(\Theta(n^{\log_b a})\) |

This table applies to uniform-division recurrences with non-recursive cost of the form \(\Theta(n^d)\) and constant base cases. For costs of the form \(n^d\log^q n\), unequal child sizes, or varying branching factors, one must compute the specific level sum instead of applying the table directly.

## 7. Example: binary search

Binary search on a sorted array continues only on the one half of the range that can still contain the target value.

~~~text
function binary_search(A, left, right, target):
    if left > right:
        return NOT_FOUND

    mid = floor((left + right) / 2)

    if A[mid] == target:
        return mid
    if target < A[mid]:
        return binary_search(A, left, mid - 1, target)
    return binary_search(A, mid + 1, right, target)
~~~

One call creates at most one child call of half the size. The cost at each node consists of computing `mid` and a few comparisons:

\[
g(m)=\Theta(1).
\]

The tree is a single path, not a full binary tree, because each execution chooses only one branch. At level \(k\), there is at most one node and the cost is \(\Theta(1)\).

The height is:

\[
h=\Theta(\log n).
\]

Total cost:

\[
T(n)=
\underbrace{\Theta(1)+\Theta(1)+\cdots+\Theta(1)}_{\Theta(\log n)\text{ levels}}
=
\boxed{\Theta(\log n)}.
\]

The case where the target is found immediately may pass through only one node, but the worst case has \(\Theta(\log n)\) levels. The recursion tree describes the execution path; it does not create both branches simultaneously.

## 8. Example: merge sort

Merge sort splits the array into two halves, sorts each half, and then merges the two results.

~~~text
function merge_sort(A):
    if size(A) <= 1:
        return A

    split A into left and right
    sorted_left = merge_sort(left)
    sorted_right = merge_sort(right)

    return merge(sorted_left, sorted_right)
~~~

Each internal node creates two child nodes of size nearly \(m/2\). The non-recursive cost consists of splitting the segment and merging. Merging must inspect all \(m\) elements:

\[
g(m)=\Theta(m).
\]

At level \(k\):

- There are \(2^k\) nodes.
- Each node has size nearly \(n/2^k\).
- The cost of each node is \(\Theta(n/2^k)\).

Total level cost:

\[
W_k
=
2^k\Theta(n/2^k)
=
\Theta(n).
\]

The tree height is \(\Theta(\log n)\). The leaf cost is \(\Theta(n)\), since there are about \(n\) leaves with constant cost.

Therefore:

\[
T(n)
=
\Theta(n)\cdot\Theta(\log n)+\Theta(n)
=
\boxed{\Theta(n\log n)}.
\]

### Illustrative tree for \(n=8\)

~~~text
                         8
                  /             \
                 4               4
               /   \           /   \
              2     2         2     2
             / \   / \       / \   / \
            1   1 1   1     1   1 1   1
~~~

If the merge cost at a node of size \(m\) is proportional to \(m\), then:

| Level | Number of nodes | Size of each node | Total level cost |
|---:|---:|---:|---:|
| 0 | 1 | 8 | \(\Theta(8)\) |
| 1 | 2 | 4 | \(\Theta(8)\) |
| 2 | 4 | 2 | \(\Theta(8)\) |
| 3 | 8 | 1 | \(\Theta(8)\) if counting constant leaves |

The small example shows that the number of nodes increases while the size of each node shrinks correspondingly. The total cost per level stays of the same order.

## 9. Example: constant per-node cost but linear total tree cost

Consider:

\[
T(n)=2T(n/2)+\Theta(1).
\]

Each internal node does a constant amount of work. At level \(k\), there are \(2^k\) nodes, so:

\[
W_k=\Theta(2^k).
\]

The tree stops after \(h=\Theta(\log n)\) levels. The number of leaves is:

\[
2^h=\Theta(n).
\]

The total number of nodes is:

\[
1+2+4+\cdots+\Theta(n)=\Theta(n).
\]

Since each node has constant cost:

\[
\boxed{T(n)=\Theta(n)}.
\]

This is an example showing that a call with a small cost can still create a large amount of total work because the number of calls grows across levels.

## 10. Example: level cost increases and leaves dominate

Consider:

\[
T(n)=3T(n/2)+\Theta(n).
\]

At level \(k\):

- Number of nodes: \(3^k\).
- Size of each node: \(n/2^k\).
- Cost of each node: \(\Theta(n/2^k)\).

Hence:

\[
W_k
=
3^k\Theta(n/2^k)
=
\Theta(n(3/2)^k).
\]

The total level cost increases at a ratio of \(3/2\). The final levels dominate the sum.

Height:

\[
h=\Theta(\log_2 n).
\]

At the final level, the total cost has order:

\[
n(3/2)^{\log_2 n}
=
n\cdot n^{\log_2(3/2)}
=
n^{\log_2 3}.
\]

It follows that:

\[
\boxed{T(n)=\Theta(n^{\log_2 3}).}
\]

We can also see that the number of leaves is \(3^h=\Theta(n^{\log_2 3})\), the same order as the total cost because the leaf cost is constant and the internal levels form an increasing geometric sum.

## 11. Example: node cost of the form \(m\log m\)

The non-recursive cost is not always a simple power.

Consider:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

At level \(k\), there are \(2^k\) nodes of size \(n/2^k\). The cost of one node is:

\[
\Theta\left(
\frac{n}{2^k}\log\frac{n}{2^k}
\right).
\]

Total level cost:

\[
\begin{aligned}
W_k
&=
2^k\Theta\left(
\frac{n}{2^k}\log\frac{n}{2^k}
\right)\\
&=
\Theta\left(n(\log n-k)\right)
\end{aligned}
\]

for \(k\) from \(0\) to roughly \(\log_2 n\).

Summing the levels:

\[
\begin{aligned}
\sum_{k=0}^{h-1}W_k
&=
\Theta\left(
n\sum_{k=0}^{h-1}(\log n-k)
\right)\\
&=
\Theta(n(\log n)^2).
\end{aligned}
\]

The leaf cost is only \(\Theta(n)\), smaller than the sum of internal level costs. Therefore:

\[
\boxed{T(n)=\Theta(n(\log n)^2).}
\]

This example shows that one must substitute the node's exact size into the function \(g\). One cannot take \(g(n)\) at the root and multiply by the number of levels.

## 12. Unbalanced trees and different subproblem sizes

When child nodes do not have the same size, the formula \(a^k g(n/b^k)\) no longer applies directly.

We still use the general definition:

\[
\boxed{
W_k=\sum_{v\in\mathcal{L}_k}g(m_v)
}
\]

where \(m_v\) is the individual size of each node at level \(k\).

### Example: splitting into \(n/3\) and \(2n/3\)

Consider the recurrence:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n).
\]

At a level, the subsegments form a partition of the original data. The total size of the active segments is approximately \(n\), so if the cost at each node is proportional to the segment size, the total level cost is \(\Theta(n)\).

Since both ratios \(1/3\) and \(2/3\) are constants less than \(1\), both the deepest path and the shortest path have order \(\Theta(\log n)\). Hence there are \(\Theta(\log n)\) levels with linear total cost per level:

\[
T(n)=\Theta(n\log n).
\]

The important point is that nodes at the same level do not have the same size. We sum their actual sizes, instead of assuming each node has size \(n/2^k\).

### Example: skewed partitioning

In quicksort, a partition step can create two segments of sizes \(k\) and \(n-k-1\), with cost \(\Theta(n)\).

- If \(k\) is close to \(n/2\), the tree is relatively balanced.
- If \(k=0\) or \(k=n-1\), one branch keeps nearly the same size.

A skewed tree can have height \(\Theta(n)\), while a balanced tree has height \(\Theta(\log n)\). The total cost needs to be calculated according to the size of each node at every level.

## 13. Example: quicksort viewed from per-level cost

In quicksort, the partitioning cost at a node of size \(m\) is \(\Theta(m)\). At each level, the segments being processed are disjoint segments of the array; their total size does not exceed \(n\).

If partitioning is balanced, the number of levels is \(\Theta(\log n)\). The total size of segments at each level is still approximately \(n\), so:

\[
W_k=\Theta(n).
\]

Summing across levels:

\[
T(n)=\Theta(n\log n).
\]

If partitioning is always maximally skewed, at level \(k\) only one large segment of size nearly \(n-k\) remains. The level cost is:

\[
W_k=\Theta(n-k).
\]

Sum:

\[
T(n)=
\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)
=
\Theta(n^2).
\]

Thus, with the same per-node cost, the shape of the tree determines the total cost of the entire tree.

## 14. Example: Fibonacci and node count growing by level

The naive recursive Fibonacci algorithm:

~~~text
function fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Each internal node has non-recursive cost \(\Theta(1)\) and creates two child calls of sizes \(n-1\) and \(n-2\).

The tree is not completely balanced: the two branches have different depths. The number of nodes at the levels grows according to a pattern related to Fibonacci numbers. The total number of nodes in the tree is exponential:

\[
N(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Since the cost of each node is constant:

\[
T(n)=\Theta(N(n))
=\boxed{\Theta(\varphi^n)}.
\]

This example shows that with constant node cost, total time can be determined mainly by the total number of nodes. However, if the node cost depends on size, one must sum the costs rather than just counting nodes.

When using memoization, multiple nodes representing the same state are merged into a single computation. Then, the computation structure is a memoized state graph, no longer the full call tree of the naive version. The number of distinct states is only \(n+1\), so the time drops to \(\Theta(n)\).

## 15. Distinguishing total work and parallel time

In the sequential model, child calls are executed one after another, so the total time is the sum of costs of the entire tree.

In the ideal parallel model, child calls can run simultaneously. Then, one must distinguish:

- **Work:** the total amount of work that must be performed across the entire tree.
- **Span:** the cost along the longest dependency path, also called the critical path.

For a node whose subproblems run in parallel:

\[
W(n)=g_W(n)+\sum_jW(n_j),
\]

whereas:

\[
S(n)=g_S(n)+\max_jS(n_j).
\]

For example, merge sort has work:

\[
W(n)=2W(n/2)+\Theta(n)
=\Theta(n\log n).
\]

If the two halves are sorted in parallel but the merge step remains sequential, the span has the form:

\[
S(n)=S(n/2)+\Theta(n)
=\Theta(n).
\]

Actual time on \(p\) processors also depends on the number of processors, task-creation overhead, synchronization, data communication, and load balancing. One must not take the node count or span alone to represent the entire running time on a parallel system.

## 16. Recursion trees and memory

The total cost of the entire tree describes work, not the amount of memory that must be held simultaneously.

In sequential recursive execution, when a child call returns, its frame is usually freed before the next child call starts. Therefore, stack memory usually depends on the deepest call path:

\[
S_{\mathrm{stack}}
=
\sum_{v\in P_{\max}}s(v),
\]

where \(P_{\max}\) is the deepest call path and \(s(v)\) is the frame size of node \(v\).

For example, merge sort has \(\Theta(n)\) total nodes in the tree but depth \(\Theta(\log n)\). If each frame has constant size, the stack is \(\Theta(\log n)\), not \(\Theta(n)\). The auxiliary array for merging is a separate memory item, usually \(\Theta(n)\).

If branches run in parallel, multiple calls can be active together and need to store state simultaneously. Then task memory can be close to a large fraction of the tree, depending on the execution schedule and how the runtime manages tasks.

## 17. I/O cost and computation models

In the basic RAM model, we usually treat an operation on a machine word as having constant cost. But for large data, reading and writing external memory can dominate time.

When building a recursion tree, the node cost can be split into:

\[
g(m)=g_{\mathrm{CPU}}(m)+g_{\mathrm{I/O}}(m).
\]

For example, a node partitioning data may perform \(\Theta(m)\) comparisons while needing to read each block only once; if the data does not fit in main memory, the number of block transfers may be a more important quantity than the number of operations.

In the I/O model, we can assign each node a cost equal to the number of block reads/writes. The total I/O of the entire algorithm is still computed by summing the I/O cost of all nodes:

\[
Q(n)=\sum_{v\in\mathcal{T}(n)}q(v).
\]

One should not mix CPU operation counts and I/O counts into a single number without stating a model or cost weights. They must be reported separately when the two resource types have different significance.

## 18. Procedure for solving a recurrence using a recursion tree

When using a recursion tree to solve a recurrence relation, perform the following steps:

1. **Write the recurrence and base cases.** Determine the number of child calls, sizes, and non-recursive cost.
2. **Draw the first few levels.** Check the number of nodes and the size of each node.
3. **Find the level-\(k\) pattern.** For a uniform tree, there are typically \(a^k\) nodes of size \(n/b^k\).
4. **Compute the cost of one node.** Substitute the node size into the function \(g\).
5. **Compute the level cost.** Sum the costs of all nodes at the same level.
6. **Find the height.** Solve the condition for when subproblem size hits the base case.
7. **Compute the leaf cost.** Count the number of leaves and multiply by the cost per leaf.
8. **Sum all levels.** Recognize a geometric sum, arithmetic sum, or other sum.
9. **Determine the dominant part.** Compare the costs of the root, middle levels, and leaves.
10. **Check assumptions.** Verify whether the tree is uniform, whether branches run sequentially, and whether costs depend on data.

### Presentation template

~~~text
T(n) = a T(n/b) + g(n)

Ở mức k:
- Số nút: a^k
- Kích thước mỗi nút: n/b^k
- Chi phí một nút: g(n/b^k)
- Tổng chi phí mức: W_k = a^k g(n/b^k)

Chiều cao:
    n/b^h <= n0
    h = Theta(log n)

Chi phí lá:
    Theta(a^h)

Toàn cây:
    T(n) = sum(W_k) + chi phí lá

Rút gọn tổng và nêu rõ mức chi phối.
~~~

## 19. Common mistakes

**Counting nodes while forgetting node costs.** Two trees with the same number of nodes can have different total times if one tree has a node cost that grows with problem size.

**Multiplying the root cost by the number of levels.** Only valid when the total cost of every level has the same order as the root cost. With node cost \(m^2\), the cost drops rapidly across levels in a halving tree.

**Confusing the number of nodes with the number of leaves.** Leaves are only base-case calls; the tree also has internal nodes contributing work.

**Ignoring leaf costs.** If the number of leaves is very large, the total base-case cost can dominate the time.

**Assuming every level has the same number of nodes and size.** This is only true for trees balanced by a fixed ratio. With unequal child sizes, one must sum the actual costs of individual nodes.

**Summing costs of mutually exclusive branches.** If a single run only takes one branch, the execution tree of that run contains only the chosen branch. When doing worst-case analysis, one must examine the branch with the largest possible cost.

**Using maximum in a sequential recurrence.** For calls running sequentially, their times are added. Maximum describes the critical path in a parallel model.

**Equating the recursion tree with stack memory.** The tree represents all calls over time; a sequential stack only holds the active call path. Auxiliary memory such as merge arrays must be counted separately.

**Ignoring copying and I/O.** Splitting an array by reference can be cheap, but copying data or reading/writing blocks can significantly increase node cost.

**Applying the geometric sum in the wrong direction.** When the ratio is greater than \(1\), the last terms dominate; when it is less than \(1\), the first terms dominate. Determine the ratio before concluding.

## 20. Self-check exercises

### Exercise 1 — Computing per-level cost

Given:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Determine the number of nodes, size of each node, and total cost at level \(k\).

**Answer:** There are \(2^k\) nodes, each of size \(n/2^k\). The cost of each node is \(\Theta(n/2^k)\), so the total level cost is \(\Theta(n)\).

### Exercise 2 — Root dominates

Solve using a recursion tree:

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

**Answer:** The cost of level \(k\) is \(\Theta(n^2/2^k)\). The geometric sum decreases, so \(T(n)=\Theta(n^2)\).

### Exercise 3 — Leaves dominate

Solve:

\[
T(n)=4T(n/2)+\Theta(n).
\]

**Answer:** The cost of level \(k\) is \(\Theta(n2^k)\), growing exponentially. The last level and leaves have total cost \(\Theta(n^2)\), so \(T(n)=\Theta(n^2)\).

### Exercise 4 — Node count and time

Given:

\[
T(n)=2T(n/2)+\Theta(1).
\]

How many leaves does the tree have, and what is the total time?

**Answer:** There are \(\Theta(n)\) leaves and \(\Theta(n)\) total nodes. Each node has constant cost, so the time is \(\Theta(n)\).

### Exercise 5 — Node cost \(n\log n\)

Solve:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

**Hint:** The cost of level \(k\) is \(\Theta(n(\log n-k))\). Sum the levels.

**Answer:** \(T(n)=\Theta(n(\log n)^2)\).

### Exercise 6 — Unequal split

Given:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n).
\]

Explain why the total cost at each level is \(\Theta(n)\) when the subproblems are two parts of the same data, and why the height is \(\Theta(\log n)\).

**Answer:** The total size of the segments at a level is approximately \(n\), so the total cost is linear. Each branch shrinks by a fixed ratio less than \(1\), so the number of levels is \(\Theta(\log n)\). The total time is \(\Theta(n\log n)\).

### Exercise 7 — Merge sort and memory

Merge sort has a recursion tree with \(\Theta(n)\) nodes, height \(\Theta(\log n)\), and merge cost linear in the node size. Determine the time and stack memory if each frame has constant size.

**Answer:** Time \(\Theta(n\log n)\), stack memory \(\Theta(\log n)\). The auxiliary merge array typically requires an additional \(\Theta(n)\).

### Exercise 8 — Fibonacci

Why can the total time of naive recursive Fibonacci be calculated by the number of tree nodes times the constant cost at each node, whereas that approach is no longer valid as-is with memoization?

**Answer:** The naive version recomputes overlapping states, so the tree contains an exponential number of nodes. Memoization computes each state only once, turning the structure into a memoized state graph with \(\Theta(n)\) states.

### Exercise 9 — Sequential and parallel

For two child calls with times \(T_1,T_2\), how do sequential time and ideal parallel critical path differ?

**Answer:** Sequential execution adds \(T_1+T_2\); if run ideally in parallel, the child portion's time is \(\max(T_1,T_2)\), excluding scheduling and synchronization overhead.

### Exercise 10 — Build a level table yourself

Given:

\[
T(n)=3T(n/2)+\Theta(n^2).
\]

Write the formula for \(W_k\), determine the ratio between two consecutive levels, and conclude the total time.

**Answer:**

\[
W_k
=
3^k\Theta((n/2^k)^2)
=
\Theta(n^2(3/4)^k).
\]

The ratio is \(3/4<1\), so the cost decreases exponentially and the root dominates. Therefore \(T(n)=\Theta(n^2)\).

## 21. Lesson completion criteria

You have mastered the recursion-tree method when you can:

- Assign non-recursive costs to individual nodes.
- Compute the total cost of nodes at the same level.
- Determine the height, number of leaves, and total number of nodes.
- Write \(W_k=a^k g(n/b^k)\) for uniform-division trees.
- Sum level costs and leaf costs to obtain the total time.
- Recognize decreasing, constant, or increasing sums.
- Explain when the root, middle levels, or leaves dominate.
- Analyze unbalanced trees using the actual sum of node costs.
- Apply the method to binary search, merge sort, quicksort, and Fibonacci.
- Distinguish total work from critical-path span in the parallel model.
- Distinguish total tree time from stack memory and auxiliary memory.
- Incorporate copying and I/O costs into the model when they have an impact.

The recursion-tree method turns a recurrence relation into a sum of observable and verifiable work terms. Per-node cost describes a single call; per-level cost sums calls at the same depth; total tree cost sums all levels and the leaves. By correctly determining the problem size at each node and not omitting non-recursive costs, one can clearly explain which part dominates the running time and why the asymptotic result takes that form.
