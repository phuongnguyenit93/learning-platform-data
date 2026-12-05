# Unbalanced recursion trees and paths of varying depths

When solving a recurrence relation with a recursion tree, we usually draw child calls as branches originating from a root call. For balanced trees, branches usually have similar sizes and depths so summing costs level by level is quite intuitive. However, many algorithms produce unbalanced trees: one branch may continue very deep while another stops early; subproblems can also have different sizes. In that case, one cannot assume all leaves lie at the same level or mechanically multiply the cost of one branch by the number of branches.

This lesson belongs to the **Solving Recurrences** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module teaches how to analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The evaluation also combines lower bounds, problem hardness, parallel algorithms, I/O costs, and empirical measurement. This lesson focuses on how to read an unbalanced recursion tree, determine the shortest and longest paths, sum costs at levels of varying depths, and distinguish sequential total time from the critical path in parallel computing.

## 1. What does a recursion tree represent?

A recurrence relation describes the cost of a problem through the costs of its subproblems. A recursion tree represents that expansion process:

- The root represents the initial problem of size \(n\).
- Each node represents a call or a subproblem.
- Child nodes represent the problems generated from the parent node.
- Each node has a local cost, i.e., the work performed at that node outside the child calls.
- Leaves represent problems that stop at a base condition.

If a call of size \(n\) generates subproblems of sizes \(n_1,\ldots,n_k\) and performs local cost \(g(n)\), the sequential time recurrence has the form:

\[
T(n)=g(n)+\sum_{i=1}^{k}T(n_i).
\]

In the tree, the total time is the sum of local costs of all nodes, plus the cost at the leaves:

\[
T(n)=\sum_{v\in\mathcal{T}(n)}g(\operatorname{size}(v))
+\sum_{\ell\in\operatorname{Leaves}(\mathcal{T}(n))}T_{\mathrm{base}}(\ell).
\]

Here \(\mathcal{T}(n)\) is the call tree generated from an input of size \(n\). If the leaf cost has already been included in \(g\), do not add it a second time.

The key point is that **nodes do not necessarily have the same depth**. One branch can stop early while another keeps splitting. We need to sum the costs of all nodes that actually appear, rather than assuming every branch extends to the same level.

## 2. Balanced trees and unbalanced trees

A balanced recursion tree usually has subproblems at each level of similar size. Example:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Each non-leaf node creates two subproblems of roughly half the size. Paths from the root to the leaves have nearly equal lengths, about \(\log_2 n\).

An unbalanced tree may have:

- Subproblems with very different sizes.
- Branches terminating at different levels.
- One path much deeper than the rest.
- Local costs differing according to each node's size.

Example:

\[
T(n)=T(n-1)+T(1)+\Theta(n).
\]

One branch continues with size \(n-1\), while the other branch stops immediately at size 1. The tree has the shape of a long spine accompanied by many short leaves at different levels.

Being unbalanced does not mean always having a larger running time than a balanced tree. The result also depends on the number of branches, subproblem sizes, local cost, and the number of levels the branches continue.

## 3. Minimum and maximum depth

In a tree with leaves at many levels, one must distinguish:

- **Minimum leaf depth:** the fewest edges from the root to a leaf.
- **Maximum leaf depth:** the most edges from the root to a leaf, also the height of the tree.
- **Depth of a node:** the number of edges from the root to that node.

If counting nodes instead of edges, every depth increases by 1; this constant difference does not change the asymptotic class.

The maximum depth usually governs the maximum number of stack frames in sequential recursion, if each frame has constant size. The minimum depth indicates how early a branch can terminate. Neither replaces counting the total number of nodes.

### 3.1. Depth by size reduction ratio

If a branch transitions from size \(n\) to size nearly \(an\), with constant \(0<a<1\), after \(k\) steps the size is approximately:

\[
na^k.
\]

The branch stops when the size does not exceed a constant \(c\):

\[
na^k\leq c.
\]

It follows that:

\[
k\geq\frac{\log(n/c)}{\log(1/a)}
=\Theta(\log n).
\]

The closer the constant \(a\) is to 1, the longer the path can be, though it still belongs to \(\Theta(\log n)\) when \(a\) is a constant less than 1.

### 3.2. Depth when reducing by a fixed amount

If the branch continues with size \(n-c\), where \(c>0\) is a constant, the number of steps to the base size is:

\[
\frac{n}{c}+O(1)=\Theta(n).
\]

Therefore, in an unbalanced tree, a branch shrinking by a ratio can have logarithmic depth, while another branch shrinking by a fixed amount can have linear depth.

## 4. Example 1: comb-shaped tree with one long branch

Consider the recurrence:

\[
T(n)=T(n-1)+T(1)+\Theta(n),\qquad T(1)=\Theta(1).
\]

Each call of size \(n>1\) creates:

1. One child call of size \(n-1\).
2. One child call of size 1, stopping immediately.
3. Local cost \(\Theta(n)\).

We can visualize the tree:

~~~text
T(n)
├── T(1)          lá ở độ sâu 1
└── T(n - 1)
    ├── T(1)      lá ở độ sâu 2
    └── T(n - 2)
        ├── T(1)  lá ở độ sâu 3
        └── ...
            └── T(1)
~~~

The leaves do not lie at the same level. One leaf stops after one edge; the largest branch continues to size 1 after \(\Theta(n)\) steps.

### 4.1. Counting nodes

Each non-leaf level adds two calls: one base call and one continuing call. There are about \(n\) continuing levels, so the total number of nodes is \(\Theta(n)\).

One can set up a recurrence for the number of calls \(C(n)\):

\[
C(n)=C(n-1)+C(1)+1.
\]

Since \(C(1)=1\), we have:

\[
C(n)=C(n-1)+2=\Theta(n).
\]

### 4.2. Summing costs along the long path

The local costs at nodes on the long branch are respectively:

\[
\Theta(n),\Theta(n-1),\ldots,\Theta(2).
\]

The base leaves have total cost \(\Theta(n)\), since there are \(\Theta(n)\) leaves and each leaf costs a constant. Total time:

\[
T(n)=\Theta\left(
n+(n-1)+\cdots+2+n
\right).
\]

Because:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}=\Theta(n^2),
\]

we get:

\[
\boxed{T(n)=\Theta(n^2).}
\]

The maximum depth is \(\Theta(n)\), while the side leaves have depths from 1 to \(\Theta(n)\). This example shows one must sum the costs of nodes on both the long branch and the short branches, rather than assuming the entire tree has the same depth.

## 5. Example 2: splitting into two unequal parts

Consider the recurrence:

\[
T(n)=T(\lfloor n/3\rfloor)
+T(n-\lfloor n/3\rfloor)+\Theta(n),
\]

with problems of size smaller than a fixed threshold as base cases.

For simplicity, assume that for sufficiently large \(n\), each node splits into two parts of sizes nearly \(n/3\) and \(2n/3\). The child sizes add up to the parent size.

### 5.1. Depths of the paths

The shorter path repeatedly chooses the smaller branch, shrinking roughly by:

\[
n,\frac n3,\frac n9,\ldots
\]

The number of steps to constant size is about:

\[
\log_3 n=\Theta(\log n).
\]

The longer path repeatedly chooses the larger branch:

\[
n,\frac{2n}{3},\left(\frac23\right)^2n,\ldots
\]

The number of steps to constant size is about:

\[
\log_{3/2}n=\Theta(\log n).
\]

The two paths have depths differing by a constant factor, yet of the same order \(\Theta(\log n)\). Leaves can still appear at different levels because the smaller branch reaches the base threshold earlier than the larger branch.

### 5.2. Cost at a level

At each node of size \(x\), the two subproblems have sizes adding up to approximately \(x\). Thus, before branches terminate, the total size of problems at the same level is preserved at nearly \(n\).

The local cost of a node of size \(x\) is \(\Theta(x)\). The total cost of nodes at a full level is:

\[
\sum_{\text{node }v\text{ at level }d}\Theta(\operatorname{size}(v))
=\Theta(n).
\]

We have \(\Theta(\log n)\) levels where all branches are still larger than the base threshold. Thus, these levels alone contribute:

\[
\Omega(n\log n).
\]

On the other hand, the total size of active nodes at any level does not exceed \(n\), because the subproblems partition the parent's data. The cost of each level is \(O(n)\), and the tree height is \(O(\log n)\). Hence the total cost does not exceed \(O(n\log n)\).

Combining both sides:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

This analysis relies on the assumption that local work at each node is linear in size and the two subproblems partition the parent's size. If the algorithm copies data, creates overlapping portions, or has a different local cost, the total size must be adjusted according to the exact model.

## 6. Example 3: tree of linear depth with leaves at many levels

A general form of a comb tree can be described by:

\[
T(n)=T(n-1)+T(1)+g(n).
\]

Expanding:

\[
T(n)=T(1)+\sum_{i=2}^{n}\bigl(T(1)+g(i)\bigr).
\]

If \(T(1)=\Theta(1)\), we have:

\[
T(n)=\Theta\left(n+\sum_{i=2}^{n}g(i)\right).
\]

The result depends on the local cost \(g(i)\):

| Per-node cost \(g(i)\) | Total time |
|---|---:|
| \(\Theta(1)\) | \(\Theta(n)\) |
| \(\Theta(i)\) | \(\Theta(n^2)\) |
| \(\Theta(i\log i)\) | \(\Theta(n^2\log n)\) |
| \(\Theta(i^2)\) | \(\Theta(n^3)\) |

The branching factor and tree height are not enough to determine time. One must sum the local costs at all nodes.

## 7. Do not take average depth in place of total cost

A tree can have many shallow leaves and a few very deep leaves. The average depth of leaves can be much smaller than the maximum depth. However:

- Sequential time includes the work of every node, not just the average path.
- Sequential stack memory usually depends on the maximum depth, not the average depth.
- If the input or branching choice is randomized, expected depth must be computed under the specific probability distribution.

For instance, the comb tree in the earlier section has many leaves appearing along one long branch. Some leaves are very shallow, yet the algorithm still must process the long branch to complete all the work. Taking the average leaf depth and multiplying by a representative cost may not give the correct total time.

## 8. Summing per-level costs when branches terminate at different times

Let \(W_d\) be the total local cost of nodes at depth \(d\):

\[
W_d=\sum_{v:\operatorname{depth}(v)=d}g(\operatorname{size}(v)).
\]

The total cost of the tree is:

\[
T(n)=\sum_{d=0}^{H}W_d+T_{\mathrm{leaves}},
\]

where \(H\) is the maximum depth and \(T_{\mathrm{leaves}}\) is the cost of base-case calls if not yet included in \(W_d\).

In a balanced tree, many levels have nearly identical structure so \(W_d\) usually has an easily recognizable form. In an unbalanced tree:

- Some branches have already become leaves, so they no longer contribute recursive cost at subsequent levels.
- Unfinished branches continue creating nodes.
- The number of nodes at a level may shrink or grow unevenly.
- Problem sizes at the same level may vary greatly.

One should not assume \(W_d\) is the same at every level. Write an expression for the total size or total cost at that level and then bound it from above and below.

### 8.1. Upper bound by maximum cost per level

If there are at most \(N_d\) nodes at level \(d\), and the local cost per node does not exceed \(G_d\), then:

\[
W_d\leq N_dG_d.
\]

This is an upper bound that can be useful, though often coarse. If the total size of subproblems at that level is known, one can bound the total cost directly and more tightly.

### 8.2. Lower bound by still-full levels

If all paths remain active up to level \(d_0\), and the total cost at each level from 0 to \(d_0\) is at least \(L(n)\), then:

\[
T(n)\geq(d_0+1)L(n).
\]

This is a common way to prove a lower bound for an unbalanced tree: find a range of levels where no branch has stopped yet and each level must perform a significant amount of work.

## 9. Maximum depth from the largest branch

Suppose every node of size \(x\) creates subproblems of size at most \(\rho x\), with constant \(0<\rho<1\). After \(d\) levels, the size on any path does not exceed:

\[
n\rho^d.
\]

When \(n\rho^d\leq c\), every path has reached the base threshold. It follows that:

\[
d\geq\frac{\log(n/c)}{\log(1/\rho)}.
\]

Therefore the height is \(O(\log n)\).

Conversely, if there is a path where each step retains at least \(\sigma x\), with \(0<\sigma<1\), then that path can extend to at least \(\Omega(\log n)\) levels before the size drops to a constant. Combining both arguments can prove height \(\Theta(\log n)\).

If the largest branch only decreases by a constant amount, such as \(x-1\), the height can be \(\Theta(n)\). Thus, to find the height, track the branch that retains the largest problem across each step.

## 10. Leaf count and node count alone do not determine depth

For a full binary tree, where each internal node has exactly two children, the number of internal nodes \(I\) and leaf count \(L\) satisfy:

\[
L=I+1.
\]

Hence the total number of nodes is:

\[
N=I+L=2L-1.
\]

This relation gives the node count when the leaf count is known, but does not determine the height. The same number of leaves can be arranged into a nearly balanced tree or a heavily skewed tree.

For example, a binary tree with \(L\) leaves:

- If nearly balanced, the height can be \(\Theta(\log L)\).
- If comb-shaped, the height can be \(\Theta(L)\).

Therefore, when analyzing time by total node count and stack memory by height, one must not deduce one quantity from the other without conditions on the tree shape.

## 11. Distinguishing sequential total time and parallel critical path

In sequential execution, if every child call is executed, the time is the total work of all branches:

\[
T_{\mathrm{seq}}(n)=g(n)+\sum_iT_{\mathrm{seq}}(n_i).
\]

In parallel computing, if child calls are independent and executed simultaneously, the critical path has a recurrence of the form:

\[
S(n)=s(n)+\max_iS(n_i),
\]

where \(s(n)\) is the mandatory sequential portion of work at the current node. The span \(S(n)\) measures the minimum dependency-constrained time in the ideal parallel model.

With \(p\) processors, the running time has the lower bound:

\[
T_p(n)\geq
\max\left(\frac{W(n)}{p},S(n)\right),
\]

where \(W(n)\) is the total work.

For an unbalanced tree, the deepest branch can become the critical path and limit the speedup. Even if shallow branches finish early, processors still must wait for the long branch if the final result requires all branches.

Multi-branch recursion does not automatically mean parallel execution. If the code calls the first child and waits for it to return before calling the second child, sequential time still adds the two child costs. Only when the system actually spawns concurrent tasks should one use the span model with the maximum.

## 12. Stack memory in unbalanced trees

When child calls are executed sequentially, the parent call's frame stays alive while one child branch runs. After that branch returns, the child frame is freed before the next branch descends.

Therefore, the maximum number of stack frames follows the path from the root to the deepest leaf:

\[
S_{\mathrm{stack}}(n)=\Theta(H(n))
\]

if each frame has constant size and \(H(n)\) is the tree height.

Examples:

- Tree splitting \(n/3\) and \(2n/3\): height \(\Theta(\log n)\).
- Comb tree with branch \(n-1\): height \(\Theta(n)\).
- Tree traversing tree-structured data: height depends on the shape of the input tree.

If branches run in parallel, multiple branches may simultaneously hold active state. Then memory also depends on the number of concurrent tasks and intermediate data, not just height.

## 13. When local cost is not proportional to size

Not every recurrence has \(g(n)=\Theta(n)\). One may encounter:

\[
T(n)=T(n_1)+T(n_2)+\Theta(1),
\]

or:

\[
T(n)=T(n_1)+T(n_2)+\Theta(n\log n).
\]

In the first case, the cost at each node is constant; total time is close to the number of nodes in the tree. In the latter case, the root node can cost much more than child nodes, and total cost must be computed according to each node's size.

A tree of height \(H\) and maximum branching factor \(b\) has at most:

\[
1+b+\cdots+b^H=O(b^H)
\]

nodes. This is only an upper bound on node count. If many branches stop early or do not create all \(b\) children, the actual number of nodes may be significantly smaller.

To solve the recurrence, clearly identify:

1. Local cost at each node.
2. Number and sizes of child nodes.
3. Number of nodes at each level or total node count.
4. Maximum depth and positions of leaves.
5. Base cost at the leaves.

## 14. Rounding subproblem sizes

In actual algorithms, subproblem sizes are usually integers. Formulas may contain:

\[
\lfloor n/3\rfloor,\qquad
\lceil2n/3\rceil.
\]

Rounding changes the size by a small amount. When \(n\) is sufficiently large, if the ratios remain bounded by constants less than 1, the growth order of the height usually does not change.

However, the base case must be chosen so that every subproblem is strictly smaller than the parent problem. For instance, if inappropriate rounding is used at small sizes, a branch may keep the same size and fail to terminate. Boundary values must be checked separately before applying asymptotic arguments.

## 15. Recursion trees with shared subproblems

A call tree assumes each occurrence of a subproblem creates a separate node. If the algorithm uses memoization, multiple calls with the same state can share a single computed result. Then the actual computation structure is closer to a directed acyclic graph (DAG) than to a full tree.

For example, naive Fibonacci creates many nodes corresponding to the same value `fib(k)`. When caching results, each state only needs to be newly computed once. The number of state accesses can still be large, but the number of new computations drops.

When analyzing an algorithm with memoization:

- Count the number of distinct states that need to be computed.
- Count edges or lookups between states if they have significant cost.
- Compute the memory for storing the result table.
- Analyze the depth of remaining call paths if recursion is still used.

Do not repeatedly add the cost of a state that has already been computed and reused as if it were solved from scratch again.

## 16. I/O costs and empirical measurements

The cost at each node of a recursion tree may include reading data, writing results, allocating memory, or exchanging data. If a node processes \(x\) elements but must read in blocks of size \(B\), the number of I/O operations may depend on:

\[
\left\lceil\frac{x}{B}\right\rceil.
\]

In the RAM model, reading a single element is usually treated as constant. In the I/O model, the number of block reads/writes is what matters. An unbalanced recursion tree can create many small subproblems causing scattered data accesses; total CPU operation count does not fully reflect I/O cost.

When measuring empirically, one can record:

- Number of calls at each size.
- Number of nodes and leaves of the call tree.
- Minimum and maximum leaf depth.
- Total local cost per level.
- Peak stack, heap, and amount of live data.
- Number of block reads/writes if the system provides appropriate counters.

Measurement helps check assumptions about partitioning and node costs. However, empirical data on a few inputs does not replace proving bounds for all valid inputs.

## 17. Procedure for solving a recurrence with an unbalanced tree

When a tree has paths of varying depths, follow this sequence:

1. **Write the exact recurrence:** state the size of each subproblem and the local cost.
2. **Determine the base cases:** ensure every branch approaches the stopping condition.
3. **Draw the first few levels:** keep track of the large branch, small branch, and early-stopping branches separately.
4. **Find the shortest and longest paths:** trace the size-reduction rule along each path.
5. **Count nodes or leaves:** if needed, use a call-count recurrence or tree relations.
6. **Compute cost per level:** set \(W_d\) as the total cost of nodes at depth \(d\).
7. **Prove an upper bound:** bound the cost of each level and the height, or bound the total cost directly.
8. **Prove a lower bound:** find many levels where all branches are still active, or a mandatory set of nodes with large total cost.
9. **Add leaf costs:** do not omit base-case calls if they are not already included in level costs.
10. **Separate time and memory:** sequential time sums all nodes; stack follows the deepest path; parallel execution also requires work and span.
11. **Check assumptions:** verify that child sizes are strictly smaller, whether parts partition or overlap, and that local costs match the model.

## 18. Common mistakes

- **Assuming all leaves are at the same depth:** unbalanced trees can terminate at many levels.
- **Multiplying maximum depth by the root cost:** costs at child nodes may shrink with size; one must sum the exact costs of individual nodes.
- **Analyzing only the longest branch to deduce total time:** the short branch and remaining branches still contribute work.
- **Counting only leaves:** leaf count does not determine height without knowing the tree shape.
- **Using average depth to compute stack:** stack memory depends on maximum depth in sequential execution.
- **Adding the depths of sequential branches:** child branches do not necessarily coexist on the stack; the stack follows a single deepest path.
- **Using maximum for sequential time:** if all branches must be executed, time must sum the costs of all branches.
- **Using addition for the span of parallel branches:** if independent branches run simultaneously, span usually follows the longest branch plus the sequential portion at the node.
- **Ignoring local cost:** the same tree can have different times when \(g(n)\) changes.
- **Forgetting rounding and base cases:** a subproblem may fail to shrink at small sizes if the formula is not checked.
- **Ignoring overlapping subproblems:** memoization can turn the computation tree into a DAG and reduce the number of new solves.

## 19. Self-check

**Question 1.** What characterizes an unbalanced recursion tree?

**Answer:** Subproblems can have different sizes, branches can stop at different levels, and the depths of paths from the root to leaves are not necessarily equal.

**Question 2.** In the recurrence \(T(n)=T(n-1)+T(1)+\Theta(n)\), what is the maximum depth?

**Answer:** \(\Theta(n)\), because the branch of size \(n-1\) keeps decrementing by one unit until reaching the base case.

**Question 3.** For a recurrence of the form \(T(n)=T(n/3)+T(2n/3)+\Theta(n)\), what order are the depths of the path following the small branch and the path following the large branch?

**Answer:** Both have depth \(\Theta(\log n)\), though with different constant factors because the reduction ratios of the two branches differ.

**Question 4.** Why can we not just take the deepest branch to calculate sequential total time?

**Answer:** Because every branch that is executed contributes work. The deepest branch helps determine depth or stack, whereas sequential time must sum the costs of all nodes.

**Question 5.** If the local cost at a node of size \(i\) is \(\Theta(i)\) and the sizes along a comb branch are \(n,n-1,\ldots,1\), what is the total cost along the branch?

**Answer:** \(\Theta(n+(n-1)+\cdots+1)=\Theta(n^2)\).

**Question 6.** In sequential execution, what quantity does the stack memory of a call tree depend on?

**Answer:** The maximum depth of a call path, if each frame has constant size. If frame sizes vary, one must sum the sizes of frames along the active path.

**Question 7.** When two recursive branches run in parallel, what quantities are typically used in the lower bound for running time on \(p\) processors?

**Answer:** Total work \(W(n)\) and span \(S(n)\): \(T_p(n)\geq\max(W(n)/p,S(n))\).

**Question 8.** How can memoization change a recursion tree?

**Answer:** Overlapping states can share stored results, so the computation structure is close to a DAG and each state only needs to be newly computed once; one must additionally account for lookup cost and table memory.

## Conclusion

An unbalanced recursion tree can contain paths of different depths, because subproblem sizes and reduction rates along each branch are not the same. To solve the recurrence, one must find the minimum and maximum depths, count nodes, and sum the local costs of all nodes level by level. The deepest branch usually determines the stack of sequential recursion, but does not by itself determine total time; total time must include every executed branch. When moving to parallel execution, one must distinguish total work from span and account for scheduling, communication, and memory of live tasks. Analyzing by node, level, and path handles skewed recurrences, early-stopping branches, and algorithms with uneven partitions accurately.
