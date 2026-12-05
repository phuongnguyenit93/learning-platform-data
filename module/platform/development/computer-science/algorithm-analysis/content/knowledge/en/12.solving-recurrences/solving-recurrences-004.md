# Tree height, leaf count, and the role of base cases

*Chapter: Solving Recurrences*

When an algorithm makes recursive calls, we can represent the calls as a tree: the root is the initial call, each child node is a generated call, and the leaves are calls that have reached the stopping condition. This tree reveals two different quantities: **height** describes the longest chain of calls; **leaf count** describes how many subproblems are solved directly at the base cases.

The two quantities cannot substitute for each other. A tree can be very tall yet have only one leaf, such as a unit-decrement recursion with one child call. Another tree can have small height yet very many leaves, such as splitting a problem in half at each level. Total time also depends on the cost at internal nodes and the cost at the leaves.

The base case determines when the tree stops, the problem size at the leaves, and the number of recursion levels. If we ignore the base case or treat the leaf cost as always constant without checking, we may miscount both time and memory.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, problem hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Recursion trees help translate call structures into counts of nodes, leaves, depth, and total cost.

## 1. How does a recursion tree represent calls?

Consider a function processing a problem of size \(n\). Each time the function calls itself, we create a child node in the tree:

- The root node represents the call with initial size \(n\).
- A node at depth \(j\) represents a subproblem after \(j\) decompositions.
- An internal node is a call that still creates at least one child call.
- A leaf node is a call that creates no further recursive calls, usually because the size has reached the base condition.

For example, if:

\[
T(n)=2T(n/2)+\Theta(1),
\]

then each internal node creates two child nodes, with each subproblem having half the size of the parent problem. With \(n=8\) and base condition \(n=1\), the tree has the form:

~~~text
                         8
                    /         \
                   4           4
                 /   \       /   \
                2     2     2     2
               / \   / \   / \   / \
              1   1 1   1 1   1 1   1
~~~

The height counted in edges from root to leaf is 3. The tree has 8 leaves and 15 nodes when counting both internal nodes and leaf nodes.

A recursion tree does not necessarily have to be balanced or have the same number of children at every node. In that case, height is the length of the longest path from the root to a leaf; leaf count is the total number of terminating nodes across all branches.

## 2. Distinguishing height, depth, and leaf count

Three concepts are commonly used when analyzing trees:

- **Depth of a node:** the number of edges from the root to that node.
- **Height of a tree:** the maximum depth of a leaf, i.e., the number of edges on the longest path from the root to a leaf.
- **Leaf count:** the number of nodes with no children.

If we adopt the convention of counting levels instead of edges, a tree of height \(h\) edges will have \(h+1\) levels. The convention should be stated to avoid being off by one unit in formulas.

For example, a chain of calls:

~~~text
8
|
4
|
2
|
1
~~~

has height 3 edges, 4 levels, and exactly 1 leaf. The full binary tree in the previous example also has height 3 edges, yet has 8 leaves.

Therefore, knowing only the height is not enough to know the total number of calls. We also need to know the branching structure or the number of nodes at each level.

## 3. Height when size decreases by one unit

Consider the recurrence:

\[
T(n)=T(n-1)+f(n),
\]

with the base condition when \(n\le n_0\), where \(n_0\) is a constant.

Each call creates exactly one child call of size smaller by 1. The sizes along the tree are:

\[
n,\ n-1,\ n-2,\ \ldots,\ n_0.
\]

The number of edges from the root to the leaf is:

\[
h=n-n_0.
\]

Therefore:

\[
h=\Theta(n).
\]

The tree has only one branch, so the leaf count equals 1. The total number of nodes is \(h+1=\Theta(n)\).

If the cost of each node is \(\Theta(1)\), the total time is \(\Theta(n)\). If the cost at a node of size \(i\) is \(\Theta(i)\), the total time is:

\[
\sum_{i=n_0+1}^{n}\Theta(i)=\Theta(n^2).
\]

The height is still \(\Theta(n)\) in both cases; what changes is the cost at each node.

## 4. Height when size decreases by a factor

Consider a single child call of size approximately \(n/b\), with \(b>1\) being a constant:

\[
T(n)=T(\lceil n/b\rceil)+f(n).
\]

Suppose the base condition is \(n\le n_0\), and the threshold \(n_0\) is chosen so that every size larger than the threshold strictly decreases after one call.

After \(j\) levels, the size is approximately:

\[
n_j\approx\frac{n}{b^j}.
\]

We stop when \(n_j\le n_0\):

\[
\frac{n}{b^j}\le n_0.
\]

It follows that:

\[
j\ge\log_b(n/n_0).
\]

Therefore the height is:

\[
\boxed{h=\Theta(\log_b n)=\Theta(\log n)}
\]

when \(b,n_0\) are constants independent of \(n\).

Because each node has only one child, the tree still has exactly one leaf. The total number of nodes is \(h+1=\Theta(\log n)\).

This is why the recurrence \(T(n)=T(n/2)+\Theta(1)\) takes \(\Theta(\log n)\) time: not because there are many leaves, but because there is a chain of length \(\Theta(\log n)\) nodes, each taking constant cost.

## 5. Height and leaf count of a tree with a branches

Consider the standard recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

with constants \(a\ge2\) and \(b>1\). Each internal node creates \(a\) child nodes of size approximately \(n/b\).

If the size decreases uniformly and all branches stop at the same depth \(h\), the number of nodes at level \(j\) is:

\[
N_j=a^j.
\]

The height is still determined by the subproblem size:

\[
h\approx\log_b(n/n_0).
\]

At the final level, the number of leaves is:

\[
\boxed{L=a^h.}
\]

Substituting \(h\approx\log_b(n/n_0)\):

\[
L\approx a^{\log_b(n/n_0)}
=\left(\frac{n}{n_0}\right)^{\log_b a}.
\]

Since \(n_0\) is a constant:

\[
\boxed{L=\Theta(n^{\log_b a}).}
\]

This is the leaf count of a uniform-branching tree under the stated assumptions. It is not a formula to apply automatically to trees with varying branching factors or unequal leaf depths.

### 5.1. Binary tree example

With \(a=2,b=2,n_0=1\), we have:

\[
h=\log_2 n,\qquad L=2^h=n.
\]

The numbers of nodes at the levels are respectively:

\[
1,2,4,\ldots,n.
\]

Total number of nodes:

\[
N=1+2+4+\cdots+n=2n-1.
\]

Thus the tree has \(n\) leaves, \(n-1\) internal nodes, and \(2n-1\) nodes in total.

### 5.2. Three-branch tree example

If each internal node creates 3 subproblems, and each subproblem shrinks in size by half, then:

\[
h=\Theta(\log_2 n),\qquad
L=\Theta(3^{\log_2 n})=\Theta(n^{\log_2 3}).
\]

The leaf count grows faster than linearly in \(n\), because each level multiplies the number of branches by 3 while the size of each problem only halves.

## 6. Internal nodes and total number of nodes

For a full tree with \(a\) children at each internal node and all leaves at depth \(h\):

- Level 0 has \(1\) node.
- Level 1 has \(a\) nodes.
- Level 2 has \(a^2\) nodes.
- Level \(j\) has \(a^j\) nodes.
- Level \(h\) has \(a^h\) leaves.

The total number of nodes is:

\[
N=1+a+a^2+\cdots+a^h.
\]

For \(a>1\), the geometric sum gives:

\[
\boxed{N=\frac{a^{h+1}-1}{a-1}.}
\]

The number of internal nodes is the sum of levels from 0 to \(h-1\):

\[
I=1+a+\cdots+a^{h-1}
=\frac{a^h-1}{a-1}.
\]

Leaf count:

\[
L=a^h.
\]

Therefore:

\[
N=I+L.
\]

For a fixed \(a\) greater than 1, \(N=\Theta(a^h)=\Theta(L)\). The total number of nodes has the same order as the leaf count.

The case \(a=1\) is a single-branch tree and does not use the formula dividing by \(a-1\). In that case there are \(h+1\) nodes, one leaf, and \(h\) internal nodes.

## 7. Why do base cases determine the recursion tree?

The base case determines when a call becomes a leaf. A common definition is:

\[
T(n)=
\begin{cases}
g(n),&n\le n_0,\\
\text{current cost}+\text{child call costs},&n>n_0.
\end{cases}
\]

Where:

- \(n_0\) is the stopping threshold.
- \(g(n)\) is the cost of solving the problem directly at the base size.
- Calls at sizes not exceeding the threshold create no further children.

Base cases serve three roles:

1. **Ensuring termination:** every path must reach a size that satisfies the stopping condition.
2. **Determining height:** changing the stopping threshold changes the number of recursion levels.
3. **Determining leaf cost:** each leaf may take constant cost or a cost depending on the remaining size.

One must not merely write "stop when \(n\) is small". One needs to define a specific threshold or a checkable condition, and prove that shrinking sizes will reach that condition.

## 8. Constant base thresholds and n-dependent thresholds

If \(n_0\) is a constant independent of the input size, changing \(n_0\) from 1 to 8 or 32 usually only changes a constant in the height:

\[
\log_b(n/n_0)=\log_b n-\log_b n_0
=\Theta(\log n).
\]

However, if the base threshold also grows with \(n\), the height may change in order.

For example, suppose we stop when:

\[
n_j\le n^\alpha,\qquad 0<\alpha<1.
\]

With size shrinking by \(b\) per level, the approximate number of levels satisfies:

\[
\frac{n}{b^h}\le n^\alpha.
\]

It follows that:

\[
h\ge(1-\alpha)\log_b n.
\]

The height is still \(\Theta(\log n)\) if \(\alpha\) is a constant smaller than 1, but the coefficient in front of the logarithm changes. If the threshold grows close to \(n\), the number of levels can be very small; when the threshold equals \(n\), the root call is already a base case and there are no recursive branches.

For a tree with \(a\) uniform branches, the leaf count when stopping at threshold \(n^\alpha\) is approximately:

\[
L=a^h
=n^{(1-\alpha)\log_b a}.
\]

Therefore the base threshold can affect both the leaf count and the number of levels.

## 9. Leaf cost is not always constant

A common assumption is that each base subproblem has size not exceeding a constant, and is solved in \(O(1)\) time. Then the total cost at the leaves is proportional to the leaf count:

\[
T_{\mathrm{leaf}}=\Theta(L).
\]

But if the algorithm stops at size \(n_0\) where \(n_0\) is not a constant, or the base solution performs size-dependent work, we must compute it separately.

Let \(g(m)\) be the cost of directly solving a leaf of size \(m\). The total leaf cost is:

\[
T_{\mathrm{leaf}}=\sum_{u\in\mathcal L}g(m_u),
\]

where \(\mathcal L\) is the set of leaves and \(m_u\) is the problem size at leaf \(u\).

If every leaf has the same size \(m_0\), the formula simplifies to:

\[
T_{\mathrm{leaf}}=L\cdot g(m_0).
\]

For example, if there are \(n\) leaves and each leaf directly solves at most 32 elements using insertion sort, the cost per leaf is constant in \(n\), so the total leaf cost is \(\Theta(n)\). If the base threshold is \(\sqrt n\), the cost per leaf can grow with \(n\), and it cannot be treated as constant.

## 10. Total cost over the recursion tree

To compute time, sum the cost of every node, not just counting leaves or height.

For the recurrence:

\[
T(n)=aT(n/b)+f(n),
\]

assume the tree branches uniformly, stops at a constant size, and \(h\) is the number of edge levels from root to leaves. At level \(j\):

- There are \(a^j\) nodes.
- Each node handles a problem of size approximately \(n/b^j\).
- Each node costs \(f(n/b^j)\) outside its child calls.

The cost of level \(j\) is:

\[
C_j=a^j f(n/b^j).
\]

Total cost:

\[
\boxed{
T(n)=\sum_{j=0}^{h-1}a^j f(n/b^j)+L\cdot\Theta(1)
}
\]

with \(L=a^h\) if all leaves have constant cost.

The formula shows three components that must be examined separately:

1. Height \(h\): how many levels there are.
2. Nodes per level \(a^j\): how many subproblems exist at that level.
3. Per-node cost \(f(n/b^j)\): how much work each subproblem does.

## 11. Example: two branches, constant cost per node

Consider:

\[
T(n)=2T(n/2)+\Theta(1),\qquad T(1)=\Theta(1).
\]

Height:

\[
h=\log_2 n.
\]

Leaf count:

\[
L=2^h=n.
\]

Number of internal nodes:

\[
I=1+2+\cdots+2^{h-1}=n-1.
\]

Each node costs a constant, so the total cost is proportional to the total number of nodes:

\[
T(n)=\Theta(I+L)=\Theta(n).
\]

If one only looks at height, one might mistakenly guess \(O(\log n)\). But at each level, the number of calls doubles; the total number of calls is linear.

## 12. Example: two branches, linear cost per node

Consider:

\[
T(n)=2T(n/2)+\Theta(n).
\]

At level \(j\), there are \(2^j\) nodes, each of size \(n/2^j\). The total cost of that level is:

\[
C_j=2^j\cdot\Theta(n/2^j)=\Theta(n).
\]

There are \(\Theta(\log n)\) internal levels, each costing \(\Theta(n)\). The leaf cost is also \(\Theta(n)\) if each leaf costs a constant:

\[
T(n)=\Theta(n\log n).
\]

The height is logarithmic and the leaf count is linear, but the total cost also has \(n\) work at each level. This is the familiar recurrence form of merge sort.

## 13. Example: one branch, logarithmic height but only one leaf

Consider:

\[
T(n)=T(n/2)+\Theta(1).
\]

The height is \(\Theta(\log n)\). Each node creates only one child node, so the leaf count is exactly 1. The total number of nodes is \(\Theta(\log n)\).

Total time:

\[
T(n)=\Theta(\log n).
\]

Compare with the two-branch recurrence \(2T(n/2)+\Theta(1)\): the two trees have the same height, but different leaf counts and total node counts:

| Recurrence | Height | Leaf count | Total time |
|---|---:|---:|---:|
| \(T(n)=T(n/2)+1\) | \(\Theta(\log n)\) | 1 | \(\Theta(\log n)\) |
| \(T(n)=2T(n/2)+1\) | \(\Theta(\log n)\) | \(\Theta(n)\) | \(\Theta(n)\) |

## 14. Case where per-node cost is n^k

For the recurrence:

\[
T(n)=aT(n/b)+\Theta(n^k),\qquad k>0,
\]

the cost of level \(j\) is:

\[
C_j=\Theta\left(a^j(n/b^j)^k\right)
=\Theta\left(n^k(a/b^k)^j\right).
\]

Set \(q=a/b^k\). The total cost of the levels depends on q:

- If \(q<1\), costs decrease exponentially; the root level dominates and \(T(n)=\Theta(n^k)\).
- If \(q=1\), each level costs \(\Theta(n^k)\); there are \(\Theta(\log n)\) levels so \(T(n)=\Theta(n^k\log n)\).
- If \(q>1\), costs increase toward the leaf levels; the sum has the same order as the leaf count, \(T(n)=\Theta(n^{\log_b a})\), when leaf cost is constant.

This is the recursion-tree view of one case of the Master theorem. Conditions on \(f(n)\), branching factor, subproblem sizes, and base cost must match; do not apply this table mechanically to every recurrence.

## 15. Unbalanced trees and unequal leaf counts

Not every subproblem has size \(n/b\). A node can create subproblems of different sizes, for example:

\[
T(n)=T(n/3)+T(2n/3)+f(n).
\]

Here each node has two children, but one child is larger than the other. Height is determined by the longest branch. If the largest branch has size at most \(\rho n\), with \(0<\rho<1\), then after \(h\) levels the size on that branch does not exceed \(\rho^h n\). To reach a constant threshold, we need:

\[
h=O(\log n).
\]

The leaf count does not necessarily equal \(2^h\), because branches can stop at different depths. If each internal node has at most \(a\) children and the height is \(h\), the leaf count does not exceed \(a^h\). This bound is the maximum achievable in a tree branching fully down to depth \(h\), not an exact formula for every tree.

### 15.1. Example of splitting a segment into one-third and two-thirds

Suppose a segment of \(n\) elements is split into two disjoint subsegments of sizes approximately \(n/3\) and \(2n/3\). The process continues until each segment has size at most a constant.

Each leaf corresponds to a disjoint subsegment; the total size of the segments at the leaves equals \(n\). If each leaf has size from 1 to a constant \(n_0\), the number of leaves lies between \(n/n_0\) and \(n\), so:

\[
L=\Theta(n).
\]

The height is \(\Theta(\log n)\), while the leaf count is \(\Theta(n)\). One must use the property that the subsegments are disjoint and cover the entire input to deduce the leaf count; one cannot just take \(2^h\) when leaf depths differ.

## 16. Base cases and correctness of recursion

The base case is not just a detail to make the formula stop. It is part of the correctness proof.

A correct recursive definition usually needs:

1. **Correct base case:** for small inputs, the returned result must match the specification.
2. **Decreasing recursive step:** each child call has a smaller measure under a well-founded relation, such as strictly decreasing non-negative integers.
3. **Correct combine step:** if the child results are correct, the operation at the current call must produce the correct result for the larger problem.
4. **Reaching the base case:** no infinite path exists where the size does not approach the stopping domain.

For example, the factorial function:

~~~python
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)
~~~

The base case \(n\le1\) determines the result for 0 and 1. For \(n\ge2\), the parameter decreases by one unit so it eventually reaches the base case. If the base case is omitted, the calls keep decreasing forever and never return.

An incorrect base case can also make the algorithm terminate yet return the wrong result. For instance, returning 0 for \(n=1\) in the factorial function would break every positive input.

## 17. Base cases affect stack memory

If each node creates exactly one child call, the number of simultaneous call frames on the deepest path is approximately the height plus one:

\[
S_{\mathrm{stack}}(n)=\Theta(h)
\]

if each frame occupies constant memory.

- Subtracting one unit until a constant threshold: \(h=\Theta(n)\), stack \(O(n)\).
- Dividing by a factor until a constant threshold: \(h=\Theta(\log n)\), stack \(O(\log n)\).

With multiple branches called sequentially, stack depth is still determined by the deepest path, not the total number of leaves. For instance, merge sort calls sorting on the left half to completion before calling the right half, so the stack can be \(O(\log n)\), even though the tree has \(\Theta(n)\) leaves.

If branches are executed in parallel, multiple calls at the same level may be alive simultaneously. Then peak memory can depend on the number of running branches and intermediate data, not just height.

## 18. Choosing base thresholds in implementation

In theory, the base threshold is usually treated as a constant. In practical implementations, the threshold may be chosen to reduce function-call overhead and memory management cost.

For example, a divide-and-conquer algorithm may keep splitting when size is greater than 32, and then use insertion sort directly for segments of at most 32 elements.

If 32 is a fixed constant, the number of elements at each leaf is bounded by 32; the cost of solving each leaf is constant with respect to \(n\). Changing the threshold from 16 to 32 can change the practical running constant but does not change the asymptotic order.

However, the threshold must be chosen appropriately for the algorithm:

- If the stopping condition is too small, recursive call and allocation overhead may be large.
- If the stopping condition is too large, the base algorithm may do more work at each leaf.
- If the threshold depends on \(n\), that dependence must be included in computing height, leaf count, and leaf cost.

One must not conclude that the leaf count is \(n^{\log_b a}\) without first checking the stopping depth and the uniform branching assumption.

## 19. Procedure for analyzing a recursion tree

When encountering a recurrence, follow this order:

1. **Write the base condition.** Determine the stopping threshold and the direct-solution cost.
2. **Determine the number of branches.** Does each node create one, two, or more child calls?
3. **Determine child sizes.** Does each branch have size \(n/b\), \(n-1\), or different sizes?
4. **Compute the height.** Examine the longest path until size reaches the threshold.
5. **Count nodes per level.** For a uniform tree with \(a\) children, level \(j\) has \(a^j\) nodes.
6. **Count leaves.** Use the branching factor and depth if the tree is uniform; otherwise, inspect the structure and depth of each branch.
7. **Compute cost at internal nodes.** Sum \(f(\text{node size})\) over all nodes.
8. **Compute leaf cost.** Multiply leaf count by per-leaf cost only when leaves have costs of the same order; if different, sum separately.
9. **Compute stack memory.** Base it on path depth; if running in parallel, consider simultaneously live branches.
10. **Check assumptions.** Verify whether the threshold is constant or variable, rounding rules, branching factor, and operation costs.

## 20. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Equating height with leaf count | A tall tree may have only one leaf or very many leaves | Count depth and branching separately |
| Counting only levels to deduce total time | Ignores node counts per level and cost at each node | Sum costs across all levels |
| Assuming a binary tree of height \(h\) always has \(2^h\) leaves | Only true when the tree branches fully to the same depth | Inspect tree structure and leaf depths |
| Ignoring the base case | Cannot determine where the tree stops | State threshold and base cost |
| Assuming every leaf costs \(O(1)\) | Size or work at a leaf may grow | Write \(g(m)\) and sum leaf costs |
| Treating an \(n\)-dependent threshold as constant | Can change height and leaf count | Substitute threshold into stopping equation |
| Using leaf count to deduce stack memory | Branches may be executed sequentially | Use depth for stack; analyze live memory separately |
| Ignoring the largest branch in an unbalanced tree | Height is determined by the longest path | Compute size along each branch |
| Confusing one branch with multiple branches | Node count and total cost differ | Keep the child-call count coefficient in the recurrence |

## 21. Self-check exercises

### Exercise 1

An algorithm calls exactly one subproblem of size \(n-1\) until \(n=1\). What are the height, leaf count, and node count?

**Answer:** Height \(n-1=\Theta(n)\) edges, one leaf, and \(n\) nodes when counting both root and leaf.

### Exercise 2

A full tree has 2 children at every internal node and all leaves at depth 4. Compute the leaf count and total number of nodes.

**Answer:** Leaf count \(2^4=16\). Total number of nodes \(1+2+4+8+16=31\).

### Exercise 3

For \(T(n)=2T(n/2)+1\) with base condition \(T(1)=1\), state the height, leaf count, and time order.

**Answer:** Height \(\log_2 n\), leaf count \(n\), total nodes \(2n-1\). Each node takes constant cost so time is \(\Theta(n)\).

### Exercise 4

For \(T(n)=T(n/2)+1\), why is the leaf count equal to 1 even though the height is \(\Theta(\log n)\)?

**Answer:** Each node creates exactly one child node. The tree is a chain of calls, not branching; only one call reaches the base condition.

### Exercise 5

A tree has at most 3 children at each node and height \(h\). What is a simple upper bound for the leaf count?

**Answer:** At most \(3^h\), if depth is counted in edges and every leaf has depth at most \(h\). The bound is achieved when the tree has 3 children at every node down to depth \(h\).

### Exercise 6

An algorithm uniformly splits the input into subsegments until each segment has size at most 16. If each node creates two children and \(n\) is a power of 2, what order is the height?

**Answer:** \(h=\log_2(n/16)=\Theta(\log n)\). The threshold 16 is a constant so it does not change the order of height.

### Exercise 7

Why is the leaf count not enough to determine the stack memory of merge sort?

**Answer:** Branches are usually called sequentially. The total leaf count is \(\Theta(n)\), but at any one time there is only one recursive path of depth roughly \(\Theta(\log n)\) along with live parent frames. Thus the stack is \(O(\log n)\), not \(O(n)\).

## 22. Conclusion

The height of a recursion tree counts the number of steps along the longest path from the root call to a base case. The leaf count counts the number of problems solved directly at stopping points. With one branch subtracting one unit, the tree has linear height and one leaf; with one branch shrinking by a factor, the tree has logarithmic height and still only one leaf; with \(a\) uniform branches shrinking by a factor, the height is \(\Theta(\log n)\) while the leaf count can be \(\Theta(n^{\log_b a})\).

Base cases determine when the tree stops, the size at the leaves, and the direct-solution cost. To compute time, one must sum costs at all nodes and all leaves; to compute stack memory, one must examine depth and simultaneously live calls. Always distinguish height, leaf count, total node count, and per-node cost, especially when the tree is unbalanced or the stopping threshold depends on input size.
