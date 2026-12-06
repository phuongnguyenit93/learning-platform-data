# Total cost when level costs are equal, increasing, or decreasing

## Learning objectives

After this lesson, you will be able to:

- Build a recursion tree for a problem-splitting recurrence relation.
- Compute the number of nodes and the cost at each level of the tree.
- Distinguish the per-node cost from the total cost of the entire level.
- Recognize when total level costs are equal, increasing, or decreasing when going from the root to the leaves.
- Use geometric sums to determine which level dominates the total time.
- Compute the leaf cost separately and combine it with the cost of internal levels.
- Solve familiar recurrences by summing costs level by level.
- Recognize cases with irregular trees or costs containing extra logarithmic factors that require direct analysis.

## 1. Idea: splitting the problem into levels

Many algorithms solve a problem by dividing it into subproblems, solving each subproblem, and then combining the results. A recurrence relation describes the running time in terms of input size. A common form is:

\[
T(n)=aT(n/b)+f(n),
\]

where:

- \(n\) is the current problem size.
- \(a\) is the number of subproblems created.
- Each subproblem has size approximately \(n/b\), with \(b>1\).
- \(f(n)\) is the cost performed at the current node, outside the time to solve the subproblems.
- \(T(1)=\Theta(1)\) is an illustrative base condition for when the problem is small enough.

A recursion tree represents how the problem is broken down. The root is the initial problem. Each internal node creates \(a\) child nodes. Nodes at the same depth form a level.

To compute the total time, we do not just look at how much one node costs. We need to multiply the cost of one node by the number of nodes at that level, then sum the costs of all levels and the leaves.

Three important situations are:

1. The total cost of each level is roughly equal.
2. The total cost increases when going from the root to the leaves.
3. The total cost decreases when going from the root to the leaves.

Which level dominates the total time will differ in these three situations.

## 2. Number of nodes and cost of a level

Consider the recurrence:

\[
T(n)=aT(n/b)+f(n)
\]

with the assumption that \(n\) is a power of \(b\) to make calculations easy to follow.

At level 0, the tree has one node, which is the root problem, of size \(n\).

At level 1, there are \(a\) nodes, each of size \(n/b\).

At level 2, there are \(a^2\) nodes, each of size \(n/b^2\).

In general, at level \(i\):

- The number of nodes is \(a^i\).
- The size of each subproblem is \(n/b^i\).
- The cost at each node is \(f(n/b^i)\).
- The total cost of the level is:

\[
C_i=a^i f\left(\frac{n}{b^i}\right).
\]

This is the most important formula of the recursion-tree method. We must distinguish \(f(n/b^i)\), which is the cost of one node, from \(C_i\), which is the cost of the entire level.

### Small example

Consider:

\[
T(n)=2T(n/2)+n.
\]

At level \(i\):

- There are \(2^i\) nodes.
- Each node processes a problem of size \(n/2^i\).
- Each node does linear work \(n/2^i\).

Therefore:

\[
C_i
=2^i\cdot\frac{n}{2^i}
=n.
\]

Each level costs \(n\) in total, even though the number of nodes doubles after every level. The number of nodes increases, but the work of each node decreases correspondingly.

## 3. Height of the tree and cost at the leaves

The tree continues splitting until the subproblem size equals a constant. If the size at level \(L\) is:

\[
\frac{n}{b^L}=1,
\]

then:

\[
L=\log_b n.
\]

Thus, the tree has \(\Theta(\log n)\) levels in depth when \(b\) is a constant greater than 1.

At the leaf level, the number of nodes is:

\[
a^L
=a^{\log_b n}
=n^{\log_b a}.
\]

If each leaf solves a base problem with cost \(\Theta(1)\), the total leaf cost is:

\[
C_{\mathrm{leaf}}=\Theta(n^{\log_b a}).
\]

The total time can be written as:

\[
T(n)
=
\sum_{i=0}^{L-1}
a^i f\left(\frac{n}{b^i}\right)
+\Theta(a^L).
\]

We sum the internal levels from 0 to \(L-1\), then add the leaves separately. Some presentations count leaves as the last level; either way works as long as leaves are not counted twice.

If \(n\) is not a power of \(b\), subproblem sizes are usually rounded using floor or ceiling. The height is then still \(\Theta(\log n)\), and the asymptotic bounds usually do not change if rounding does not significantly alter the decomposition structure.

## 4. Using level costs to find total time

Suppose the costs of the levels are respectively:

\[
C_0,C_1,C_2,\ldots,C_{L-1}.
\]

The total cost of the interior of the tree is:

\[
C_{\mathrm{internal}}
=\sum_{i=0}^{L-1}C_i.
\]

Then add the leaf cost.

If the levels have nearly equal costs, we multiply the cost of one level by the number of levels. If costs increase or decrease by a steady ratio, we use a geometric sum.

The key point is **summing the total costs of the levels**, not taking the cost of a single node as representative of the entire level and not merely counting the number of levels.

## 5. Case where levels have equal costs

If all internal levels have costs of the same order:

\[
C_i=\Theta(g(n)),
\]

and there are \(\Theta(\log n)\) levels, then:

\[
C_{\mathrm{internal}}
=
\Theta(g(n)\log n).
\]

We also need to compare with the leaf cost. In the typical equal-level case of the recurrence \(aT(n/b)+f(n)\), the leaf cost is usually no larger than the internal total cost already computed.

### Example 1: recurrence of Merge Sort

Merge Sort divides an array into two halves, recursively sorts each half, and merges the two halves in linear time:

\[
T(n)=2T(n/2)+\Theta(n).
\]

At level \(i\):

- There are \(2^i\) subproblems.
- Each subproblem has size \(n/2^i\).
- The merge cost at each node is \(\Theta(n/2^i)\).

Total level cost:

\[
C_i
=
2^i\cdot\Theta(n/2^i)
=
\Theta(n).
\]

The tree has \(\log_2 n\) internal levels. Since each level costs \(\Theta(n)\):

\[
C_{\mathrm{internal}}=\Theta(n\log n).
\]

The number of leaves is \(n\), each leaf costs \(\Theta(1)\), so the leaf cost is \(\Theta(n)\). In total:

\[
T(n)=\Theta(n\log n+n)
=\boxed{\Theta(n\log n)}.
\]

### Level cost diagram

| Level | Number of subproblems | Size of each subproblem | Total level cost |
|---:|---:|---:|---:|
| 0 | \(1\) | \(n\) | \(n\) |
| 1 | \(2\) | \(n/2\) | \(n\) |
| 2 | \(4\) | \(n/4\) | \(n\) |
| 3 | \(8\) | \(n/8\) | \(n\) |
| \(i\) | \(2^i\) | \(n/2^i\) | \(n\) |
| \(\log_2 n\) | \(n\) leaves | \(1\) | \(n\) |

Each level has the same total cost. Therefore, the number of levels produces the factor \(\log n\).

### Example 2: four subproblems, each half the size

Consider:

\[
T(n)=4T(n/2)+\Theta(n^2).
\]

At level \(i\):

\[
C_i
=
4^i\cdot\Theta\left((n/2^i)^2\right)
=
4^i\cdot\Theta(n^2/4^i)
=
\Theta(n^2).
\]

There are \(\log_2 n\) internal levels, so the total internal cost is \(\Theta(n^2\log n)\). The number of leaves is \(4^{\log_2 n}=n^2\), each leaf costs a constant, so the leaf cost is \(\Theta(n^2)\).

Therefore:

\[
T(n)=\Theta(n^2\log n).
\]

## 6. Case where level costs increase

If the total cost of the next level is larger than the previous level by a ratio greater than 1, the levels near the leaves take more time.

Suppose:

\[
C_i=\Theta(g(n)r^i),\qquad r>1.
\]

The sum of the internal levels is:

\[
C_{\mathrm{internal}}
=
\Theta\left(g(n)\sum_{i=0}^{L-1}r^i\right).
\]

For a geometric progression with common ratio \(r>1\):

\[
\sum_{i=0}^{L-1}r^i
=
\frac{r^L-1}{r-1}
=
\Theta(r^L).
\]

Hence:

\[
C_{\mathrm{internal}}=\Theta(g(n)r^L).
\]

The sum is dominated by the final levels. One must add the leaf cost and check that it is of the same order or smaller than the last level; for uniform-division recurrences with constant base cost in standard examples, the leaf cost usually has the same order as the innermost level.

### Example: three subproblems, each half the size

Consider:

\[
T(n)=3T(n/2)+\Theta(n).
\]

At level \(i\):

- There are \(3^i\) nodes.
- Each node has size \(n/2^i\).
- Each node does \(\Theta(n/2^i)\) work.

Thus:

\[
C_i
=
3^i\cdot\Theta(n/2^i)
=
\Theta\left(n(3/2)^i\right).
\]

The common ratio is \(3/2>1\), so costs increase going down the tree. Levels near the leaves dominate the sum.

With \(L=\log_2 n\):

\[
C_{\mathrm{internal}}
=
\Theta\left(n(3/2)^L\right).
\]

Substituting \(L=\log_2 n\):

\[
n(3/2)^{\log_2 n}
=
n\cdot n^{\log_2(3/2)}
=
n^{1+\log_2(3/2)}
=
n^{\log_2 3}.
\]

The number of leaves is also:

\[
3^L=3^{\log_2 n}=n^{\log_2 3}.
\]

Each leaf has constant cost, therefore:

\[
T(n)=\boxed{\Theta(n^{\log_2 3})}.
\]

### Intuitive understanding

At the root level, there is one node doing linear work \(n\). Going down one level, the number of nodes triples while the size of each problem only halves. Total work therefore increases by a factor of \(3/2\).

Near the leaves there are very many small problems. Even though each small problem takes little work, the large quantity makes the total cost of the last levels the dominant part.

## 7. Case where level costs decrease

If the total cost of each level decreases by a ratio less than 1, most of the work lies at the root and upper levels.

Suppose:

\[
C_i=\Theta(g(n)r^i),\qquad 0<r<1.
\]

The sum of internal levels is:

\[
C_{\mathrm{internal}}
=
\Theta\left(g(n)\sum_{i=0}^{L-1}r^i\right).
\]

The geometric sum is bounded by:

\[
\sum_{i=0}^{L-1}r^i
\leq \frac{1}{1-r}
=O(1).
\]

On the other hand, the sum contains the root level with cost \(\Theta(g(n))\). Therefore:

\[
C_{\mathrm{internal}}=\Theta(g(n)).
\]

If the leaf cost is no greater than this order, the entire recurrence is dominated by the root and the first few levels.

### Example: quadratic cost at each node

Consider:

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

At level \(i\):

\[
C_i
=
2^i\cdot\Theta\left((n/2^i)^2\right)
=
\Theta(n^2/2^i).
\]

The common ratio is \(1/2<1\). Total internal cost:

\[
C_{\mathrm{internal}}
=
\Theta\left(
n^2\sum_{i=0}^{L-1}(1/2)^i
\right)
=
\Theta(n^2).
\]

The number of leaves is \(n\), so the leaf cost is \(\Theta(n)\), smaller than \(\Theta(n^2)\). Result:

\[
T(n)=\boxed{\Theta(n^2)}.
\]

The root level already does \(\Theta(n^2)\) work. The subsequent levels add up to at most a constant multiple of that cost.

### Intuitive understanding

At each level, the number of nodes doubles, but the cost at a single node shrinks with the square of the problem size. Since the size halves, the cost per node shrinks by four times. The level total therefore shrinks to half of the previous level.

## 8. General rule when node cost is a power

Consider the case:

\[
T(n)=aT(n/b)+\Theta(n^d),
\]

with \(a\geq1\), \(b>1\), \(d\geq0\).

At level \(i\):

\[
C_i
=
a^i\Theta\left((n/b^i)^d\right)
=
\Theta\left(n^d(a/b^d)^i\right).
\]

Set:

\[
r=\frac{a}{b^d}.
\]

The value \(r\) tells how the total cost per level changes as we go down the tree.

| Condition | Level cost | Dominant part | Total time |
|---|---|---|---|
| \(a=b^d\), \(r=1\) | Equal | All levels | \(\Theta(n^d\log n)\) |
| \(a>b^d\), \(r>1\) | Increasing | Final levels and leaves | \(\Theta(n^{\log_b a})\) |
| \(a<b^d\), \(0<r<1\) | Decreasing | Root and upper levels | \(\Theta(n^d)\) |

This table assumes the base cost at leaves is \(\Theta(1)\), the number of subproblems and subproblem sizes are uniform as stated in the recurrence, and \(f(n)=\Theta(n^d)\).

### Connection to the critical exponent

The exponent:

\[
d_*=\log_b a
\]

is the exponent determining the number of leaves:

\[
a^{\log_b n}=n^{d_*}.
\]

Compare \(d\) with \(d_*\):

- If \(d=d_*\), level costs are equal.
- If \(d<d_*\), the number of nodes grows faster than the per-node cost shrinks; level costs increase.
- If \(d>d_*\), the per-node cost shrinks fast enough that total level costs decrease.

This is the intuitive view of the three basic cases in the Master theorem.

## 9. Summing using the geometric series formula

When the level cost has the form:

\[
C_i=K r^i,
\]

with \(K\) independent of \(i\), we use:

\[
\sum_{i=0}^{L-1}Kr^i
=
K\frac{1-r^L}{1-r},
\qquad r\neq1.
\]

There are three cases:

- If \(r=1\), the sum equals \(KL\).
- If \(r>1\), the sum has the order of the last term \(Kr^{L-1}\).
- If \(0<r<1\), the sum has the order of the first term \(K\).

Since \(L=\Theta(\log n)\), the case \(r=1\) produces a logarithmic factor. The remaining two cases do not multiply by an extra \(\log n\) when the sum is dominated by one endpoint of the geometric progression.

### Numerical illustration

Suppose the level costs are respectively:

- Equal: \(100,100,100,100,100\). Sum is \(500\), equal to the cost of one level times the number of levels.
- Increasing: \(1,2,4,8,16\). Sum is \(31\), close to the last term \(16\) up to a constant.
- Decreasing: \(16,8,4,2,1\). Sum is also \(31\), close to the first term \(16\).

As the number of levels grows, the ratio between the sum and the endpoint of the geometric progression remains bounded by a constant if the common ratio differs from 1. Only in the equal case does the sum grow linearly with the number of levels.

## 10. Do not confuse per-node cost with level cost

A common mistake is seeing the number of nodes increase and concluding that the level cost increases. That is not enough. One must multiply the number of nodes by the cost at a single node.

For example, with:

\[
T(n)=2T(n/2)+n,
\]

the number of nodes doubles after each level. However, the size of each node halves and the node cost is linear in size. The total level cost stays equal to \(n\).

Conversely, with:

\[
T(n)=2T(n/2)+n^2,
\]

the number of nodes still doubles, but the cost of one node shrinks to a quarter. The total level cost shrinks to half.

Therefore, the number of nodes is one part of the calculation, not the final conclusion.

## 11. When the cost has an extra logarithmic factor

Not every function \(f(n)\) is a pure power \(n^d\). If there is a logarithmic factor, level costs may no longer be a geometric progression with a fixed common ratio.

Example:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

At level \(i\), there are \(2^i\) nodes, each of size \(n/2^i\). The cost of one node is:

\[
\Theta\left(\frac{n}{2^i}\log\frac{n}{2^i}\right).
\]

Total level cost:

\[
C_i
=
\Theta\left(
n\left(\log n-i\right)
\right)
\]

if using base-2 logarithm and \(n\) is a power of 2.

The level cost decreases linearly with the remaining number of levels, rather than decreasing by a fixed common ratio. Summing the levels:

\[
C_{\mathrm{internal}}
=
\Theta\left(
n\sum_{i=0}^{L-1}(L-i)
\right)
=
\Theta(nL^2)
=
\Theta(n\log^2 n).
\]

The leaf cost is \(\Theta(n)\), so:

\[
T(n)=\Theta(n\log^2 n).
\]

This example reminds us to compute \(C_i=a^i f(n/b^i)\) directly. One cannot just look at \(a/b^d=1\) and conclude all levels are equal when \(f(n)\) also has a logarithmic factor.

## 12. Irregular trees and subproblems of different sizes

Some algorithms do not produce \(a\) subproblems of the same size. Example:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n).
\]

At each node, the two subproblems have different sizes. Then, the formula \(a^i f(n/b^i)\) does not apply directly because nodes at the same level do not necessarily have the same size.

We can still use a recursion tree, but we need to sum the cost of each node:

\[
C_i=\sum_{v\in\text{level }i} f(n_v),
\]

where \(n_v\) is the problem size at node \(v\).

In the example above, the two subproblems have total size:

\[
n/3+2n/3=n.
\]

If the cost at a node is proportional to size, the total cost of a full level can be \(\Theta(n)\). The tree height is still \(\Theta(\log n)\), because each branch shrinks the size by a constant ratio. Then the total time is \(\Theta(n\log n)\), provided the tree structure and leaves match this argument.

We can see this bound in the concrete example: at every integer level \(i<\log_3 n\), even the fastest-shrinking branch still has size greater than 1, so every node at those levels is still an internal node. The total size of nodes at a level equals \(n\), because at each split the sizes of the two children add up to the size of the parent node. Thus there are \(\Theta(\log n)\) initial levels, each contributing \(\Theta(n)\). On the other hand, at any level, the total size of active nodes does not exceed \(n\), and the tree height is \(O(\log n)\). Both sides give total time \(\Theta(n\log n)\), ignoring rounding errors that do not affect the order.

When child sizes are unequal, sum according to the actual sizes of the nodes or find an invariant for the total level cost. Do not force an irregular tree into a formula meant for uniform trees.

## 13. Steps to solve a recurrence using total level cost

The following procedure can be used for a divide-and-conquer recurrence:

1. **Write the recurrence form:** identify the number of subproblems, size of each subproblem, combine cost, and base condition.
2. **Determine level \(i\):** compute the number of nodes at that level.
3. **Determine node size:** compute the size of each subproblem after \(i\) splits.
4. **Compute the cost of one node:** substitute the level-\(i\) size into the non-recursive cost function.
5. **Compute the cost of the entire level:** multiply the number of nodes by the per-node cost, or sum directly if the tree is irregular.
6. **Compute the height:** solve the condition for when subproblem size reaches the base threshold.
7. **Compute the leaf cost:** number of leaves times base cost.
8. **Sum the levels:** recognize a constant sum, increasing geometric progression, or decreasing geometric progression; if there is no simple form, sum directly.
9. **Compare components:** identify the dominant part between internal levels and leaves.
10. **Simplify asymptotically:** drop constants and lower-order terms after obtaining the correct sum.

## 14. Common mistakes

- **Counting only the number of nodes at a level.** You must multiply by the cost at each node.
- **Counting only the root node's cost.** Subproblems can generate more total work than the root.
- **Forgetting the number of levels.** Equal levels produce a \(\log n\) factor when height is \(\Theta(\log n)\).
- **Forgetting leaf cost.** The leaf count can be \(n^{\log_b a}\), not always small.
- **Confusing increasing and decreasing directions.** When going from root to leaves, one must observe the total cost of the entire level.
- **Using the wrong geometric sum case.** Common ratios equal to 1, greater than 1, and less than 1 give different results.
- **Assuming \(f(n)\) is always \(n^d\).** Logarithmic factors or other functional forms can cause level costs to vary without a fixed common ratio.
- **Applying the uniform-tree formula to irregular trees.** When subproblem sizes differ, one must sum individual node costs or find a suitable invariant.
- **Double counting leaves.** Be consistent about where internal levels end and where the leaf part is counted.
- **Simplifying too early.** Keep the sum expression until the dominant level is determined.

## 15. Self-check

### Question 1

For the recurrence \(T(n)=2T(n/2)+n\), what is the total cost of each internal level?

**Answer:** \(\Theta(n)\). Level \(i\) has \(2^i\) nodes, each costing \(\Theta(n/2^i)\), so the product equals \(\Theta(n)\).

### Question 2

If there are \(\Theta(\log n)\) levels and each level costs \(\Theta(n^2)\), what is the total cost of the levels?

**Answer:** \(\Theta(n^2\log n)\), because the levels have the same order of cost and the number of levels is \(\Theta(\log n)\). One also needs to check leaf cost to complete the recurrence.

### Question 3

For the recurrence \(T(n)=3T(n/2)+n\), does the level cost increase or decrease going down the tree?

**Answer:** Increases with common ratio \(3/2\), because level \(i\) costs \(\Theta(n(3/2)^i)\). The final levels and leaves dominate the sum.

### Question 4

For the recurrence \(T(n)=2T(n/2)+n^2\), why is the total time \(\Theta(n^2)\)?

**Answer:** The cost of level \(i\) is \(\Theta(n^2/2^i)\), decreasing with common ratio \(1/2\). The sum of levels is bounded by a constant times the root level cost; the leaf cost \(\Theta(n)\) is smaller.

### Question 5

Why can we not conclude that levels are equal solely from the condition \(a=b^d\) if \(f(n)=n^d\log n\)?

**Answer:** The factor \(\log(n/b^i)\) changes with the level. The total level cost has the form \(\Theta(n^d(\log n-i))\), so the levels are not equal. Direct summation is required to obtain the proper sum.

## Conclusion

Recursion trees turn a recurrence relation into a sum of level costs. For a uniform recurrence \(T(n)=aT(n/b)+f(n)\), level \(i\) has \(a^i\) nodes and total cost \(a^i f(n/b^i)\). If level costs are equal, the sum usually gains a \(\log n\) factor; if they increase exponentially, the final levels and leaves dominate; if they decrease exponentially, the root and upper levels dominate. Always compute the leaf cost separately, check the true form of \(f(n)\), and only then simplify the sum. When the tree is irregular or has logarithmic factors, sum costs according to the actual sizes at each level rather than mechanically applying a simple formula.
