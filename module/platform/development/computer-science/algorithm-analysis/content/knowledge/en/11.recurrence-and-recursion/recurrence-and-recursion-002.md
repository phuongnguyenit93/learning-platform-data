# Subproblem count, subproblem sizes, and non-recursive work

When an algorithm makes recursive calls, the running time of the current call consists of two parts: the time to solve the subproblems and the work performed directly at the current call. To set up an accurate recurrence relation, we must identify the **number of subproblems**, **the size of each subproblem**, and **the non-recursive work**.

These three factors explain why algorithms that all use recursion can have vastly different running times. A call that creates only one subproblem of half the input size and does constant work can run in \(\Theta(\log n)\). A call that creates two subproblems of half the input size and needs to merge results in linear time typically runs in \(\Theta(n\log n)\). If two child calls keep nearly the same size and non-recursive work remains linear, running time can grow to \(\Theta(n^2)\) or faster.

This lesson belongs to the **Computer Science Algorithm Analysis** course, which focuses on analyzing correctness, time, and memory of algorithms by input scale. We will build the general recurrence model, read recursion trees, analyze costs at each level, and apply them to binary search, merge sort, quicksort, Fibonacci, and divide-and-conquer examples.

After this lesson, you will be able to:

- Determine the number of child calls and the size of each subproblem.
- Separate the cost at a call into non-recursive work and child-call costs.
- Write a recurrence relation from pseudocode or an algorithm description.
- Use a recursion tree to sum costs level by level.
- Distinguish node count, tree height, and total cost of a recursion tree.
- Apply the Master theorem to suitable recurrence forms.
- Recognize when subproblem sizes are unequal or data-dependent.
- State clear assumptions about sequential execution, copying costs, and the analysis case.

## 1. Three questions before writing a recurrence relation

For a call processing an input of size \(n\), ask:

**How many subproblems are created?** A call may create one, two, many, or an \(n\)-dependent number of subproblems. The number of child calls determines the width of the recursion tree.

**What is the size of each subproblem?** Two child calls do not necessarily receive equal inputs. They can have sizes \(n/2\), \(n/3\) and \(2n/3\), or \(n-1\) and \(1\). Size determines the depth and cost of each branch.

**What does the current call do besides recursing?** It may check base cases, split data, choose a pivot, partition, copy, merge results, or update data structures. The total of this work is the non-recursive work.

The three questions must be answered separately. Knowing only the number of child calls without knowing their sizes is not enough to determine running time. Knowing only the depth without accounting for non-recursive work is also not enough.

### General example

~~~text
function solve(input):
    if base_case(input):
        return direct_answer(input)

    parts = split(input)
    answers = []

    for each part in parts:
        answers.append(solve(part))

    return combine(answers)
~~~

In this example:

- The number of subproblems is the number of elements in parts.
- The size of each subproblem depends on how split works.
- Non-recursive work includes checking the base case, splitting data, creating the list, coordinating calls, and combining results.
- The costs of child calls are added to the total time if they run sequentially.

## 2. General recurrence model

Let \(T(n)\) be the running time of the algorithm on an input of size \(n\). If the current call creates \(q(n)\) subproblems of sizes \(n_1,n_2,\ldots,n_{q(n)}\), we have the model:

\[
\boxed{
T(n)=
\sum_{j=1}^{q(n)}T(n_j)+g(n)
}
\]

with the conditions:

\[
n_j<n
\]

for smaller subproblems, and \(g(n)\) is the non-recursive cost of the current call.

The base case is typically described as:

\[
T(n)=\Theta(1),\qquad n\leq n_0,
\]

where \(n_0\) is a fixed threshold.

### Meaning of each component

| Component | Meaning |
|---|---|
| \(T(n)\) | Total time of a call on an input of size \(n\) |
| \(q(n)\) | Number of subproblems created |
| \(n_j\) | Size of the \(j\)-th subproblem |
| \(T(n_j)\) | Time to solve the \(j\)-th subproblem |
| \(g(n)\) | Cost at the current call, excluding time inside child calls |
| \(n_0\) | Size threshold for the base case |

If the number of subproblems is a constant \(a\), and each subproblem has size approximately \(n/b\), the model simplifies to:

\[
\boxed{
T(n)=aT(n/b)+g(n)
}
\]

with constants \(a\geq1\) and \(b>1\).

If sizes involve rounding, such as \(\lfloor n/2\rfloor\) and \(\lceil n/2\rceil\), we can often use \(n/2\) in asymptotic analysis when rounding differences do not affect the order of growth. However, when giving exact proofs or handling very small sizes, keep the floor and ceiling functions.

### Why use a summation?

If the child calls run one after another, their times are summed:

\[
T(n_1)+T(n_2)+\cdots+T(n_q).
\]

Do not take only the time of the largest child call in a sequential model. Taking the maximum corresponds to ideal completion time when branches run concurrently without fully accounting for coordination overhead; that is a different, parallel model.

## 3. Identifying non-recursive work

Non-recursive work \(g(n)\) includes all work of the current call except execution time inside the child calls.

Common components include:

- Checking the base condition and handling small cases directly.
- Computing indices, choosing a split point, or choosing a pivot element.
- Scanning data to partition into parts.
- Copying input or creating subarrays.
- Merging, unifying, or combining subproblem results.
- Updating data structures and managing state.
- Function call and dispatch overhead can be treated as constant in standard models.

### Example: splitting and merging cost

In merge sort, a call splits the array into two halves and sorts each half. Finding the midpoint takes only \(\Theta(1)\). Once both halves are sorted, the algorithm merges them by scanning the elements, so the merge cost is \(\Theta(n)\).

Therefore, the non-recursive part of merge sort is:

\[
g(n)=\Theta(n),
\]

not \(\Theta(1)\).

### Example: partitioning cost

In quicksort, a call picks a pivot and partitions the remaining elements into regions smaller than and larger than the pivot. If partitioning scans the entire current segment, the cost is:

\[
g(n)=\Theta(n).
\]

The sizes of the two subproblems depend on the pivot's position after partitioning.

### Example: copying data

Suppose a function creates two subarrays by copying data from the original array. If the total number of elements copied is \(n\), the copying cost is \(\Theta(n)\). Then this cost must be included in \(g(n)\), even though the algorithm also recurses on the two subarrays.

If the algorithm only passes references and uses indices to specify subsegments, the split cost may be lower. Read the specific implementation before setting up the recurrence.

### Avoiding double counting

If \(g(n)\) already includes copying \(n\) elements before recursing, do not add that same copying cost again into each \(T(n_j)\) unless the child calls actually copy their own data. Each operation must be counted only once in the recursion tree.

## 4. Subproblem count and subproblem sizes are two independent quantities

Two algorithms can create the same number of subproblems yet have very different sizes.

| Split method | Number of subproblems | Sizes |
|---|---:|---|
| Split evenly into two parts | 2 | \(n/2,n/2\) |
| Uneven split | 2 | \(n/3,2n/3\) |
| Separate one element and the rest | 2 | \(1,n-1\) |
| Split into \(a\) equal parts | \(a\) | Each part about \(n/a\) |
| Recurse on all shorter prefixes | Can be \(n\) | \(1,2,\ldots,n-1\) |

The number of subproblems determines the branching factor at a node. Subproblem sizes determine which branches remain deep and how much work each node costs.

### Example: two calls with different depths

Consider two forms:

\[
T_1(n)=2T_1(n/2)+\Theta(1)
\]

and:

\[
T_2(n)=T_2(n-1)+T_2(1)+\Theta(1).
\]

The first form creates two subproblems of half the size, so the tree height is \(\Theta(\log n)\).

The second form has only one large branch of size \(n-1\), while the subproblem of size \(1\) is a base case. The deepest call chain has length \(\Theta(n)\).

One cannot conclude depth solely from the fact that “each call creates two child calls”.

## 5. Recursion tree: counting nodes and summing costs by level

A recursion tree is a visual representation of a recurrence relation:

- The root is the initial call.
- Each node is a recursive call.
- A node's children are its subproblems.
- The cost at a node is the non-recursive work \(g(n_v)\).
- Leaves are calls that reach a base case.

Total time is computed by summing costs at all nodes, including base-case handling costs:

\[
T(n)=
\sum_{v\text{ is an internal node}}g(n_v)
+
\sum_{v\text{ is a leaf}}T(n_v).
\]

If leaf cost is constant and the number of leaves is \(L(n)\), the leaf cost contribution is \(\Theta(L(n))\).

### Equal-split form with \(a\) subproblems

Consider:

\[
T(n)=aT(n/b)+g(n).
\]

At level \(0\):

- There is \(1\) node.
- Problem size is \(n\).
- Non-recursive cost is \(g(n)\).

At level \(1\):

- There are \(a\) nodes.
- Each node has size \(n/b\).
- Total cost is \(a\,g(n/b)\).

At level \(2\):

- There are \(a^2\) nodes.
- Each node has size \(n/b^2\).
- Total cost is \(a^2g(n/b^2)\).

At level \(k\):

- Node count is \(a^k\).
- Each problem size is \(n/b^k\).
- Total non-recursive cost at that level is:

\[
W_k=a^k g(n/b^k).
\]

This is the core formula for analyzing a recursion tree.

### Height and leaf count

The tree stops when:

\[
\frac{n}{b^h}\leq n_0.
\]

Solving the inequality:

\[
h\geq\log_b\frac{n}{n_0}.
\]

Since \(n_0\) is constant, the height is:

\[
h=\Theta(\log n).
\]

The number of leaves is approximately:

\[
a^h
=
a^{\log_b n+O(1)}
=
\Theta(n^{\log_b a}).
\]

This leaf count only describes the number of base-case calls. Total running time also depends on the costs at internal nodes.

## 6. Analyzing total cost by level

With:

\[
T(n)=aT(n/b)+g(n),
\]

the total cost has the form:

\[
T(n)
=
\sum_{k=0}^{h-1}
a^k g(n/b^k)
+
\Theta(a^h).
\]

The last term represents the cost at the leaves when each leaf has constant cost.

To solve the recurrence, we compare:

- Cost at the root.
- Total cost of intermediate levels.
- Total cost at the leaves.

Any one of the three parts can dominate the sum.

### Case where cost per level is constant

If \(g(n)=\Theta(n)\) and \(a=b\), then:

\[
W_k
=
a^k\Theta(n/b^k)
=
\Theta(n).
\]

Each level has linear total cost. There are \(\Theta(\log n)\) levels, so:

\[
T(n)=\Theta(n\log n).
\]

This is the structure of merge sort.

### Case where level cost decreases (toward the root)

If \(g(n)=\Theta(1)\), then:

\[
W_k=\Theta(a^k).
\]

Level cost grows with node count. When \(a>1\), levels near the leaves can dominate the sum.

Example:

\[
T(n)=2T(n/2)+\Theta(1).
\]

Each level has \(2^k\) nodes, each costing a constant. The total number of nodes in a full tree is \(\Theta(n)\), so:

\[
T(n)=\Theta(n).
\]

Although the non-recursive cost of each call is constant, the number of calls still produces linear total time.

### Case where level cost decreases down the tree

If the non-recursive cost is \(\Theta(n^2)\) and the sum of squared sizes at each level decreases by an appropriate ratio, the root level can dominate. Example:

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

Cost at level \(k\):

\[
W_k
=
2^k\Theta((n/2^k)^2)
=
\Theta(n^2/2^k).
\]

Sum:

\[
n^2+\frac{n^2}{2}+\frac{n^2}{4}+\cdots
=\Theta(n^2).
\]

Therefore:

\[
T(n)=\Theta(n^2).
\]

## 7. Master theorem for equal-split recurrences

The Master theorem provides a quick result for the form:

\[
T(n)=aT(n/b)+\Theta(n^d),
\]

with constants \(a\geq1\), \(b>1\), \(d\geq0\) and constant base-case cost \(\Theta(1)\).

Set:

\[
p=\log_b a.
\]

Compare the exponent \(p\) with \(d\):

| Condition | Dominant component | Result |
|---|---|---|
| \(p>d\) | Child calls and leaves | \(T(n)=\Theta(n^p)\) |
| \(p=d\) | Total cost balanced across levels | \(T(n)=\Theta(n^d\log n)\) |
| \(p<d\) | Non-recursive work at top levels | \(T(n)=\Theta(n^d)\) |

This table applies to the cost form \(\Theta(n^d)\) under the stated assumptions. Do not apply it mechanically to recurrences with unequal subproblem sizes, \(n\)-dependent branch counts, or non-recursive costs not covered by the theorem's cases.

### Example 1: Binary search

\[
T(n)=T(n/2)+\Theta(1).
\]

We have \(a=1,b=2,d=0\), so:

\[
p=\log_2 1=0=d.
\]

By the second case:

\[
T(n)=\Theta(\log n).
\]

### Example 2: Merge sort

\[
T(n)=2T(n/2)+\Theta(n).
\]

We have \(a=2,b=2,d=1\), so:

\[
p=\log_2 2=1=d.
\]

Therefore:

\[
T(n)=\Theta(n\log n).
\]

### Example 3: Eight subproblems, each half the size

\[
T(n)=8T(n/2)+\Theta(n^2).
\]

Here \(a=8,b=2,d=2\), so:

\[
p=\log_2 8=3>d.
\]

Child call and leaf costs dominate:

\[
T(n)=\Theta(n^3).
\]

### Example 4: Quadratic non-recursive cost

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

We have \(p=1<2=d\), so:

\[
T(n)=\Theta(n^2).
\]

## 8. Complete example: binary search

Binary search operates on a sorted array. Each step compares the middle element with the target value and continues in at most half of the array.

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

### Subproblem count

Each call creates at most one subsequent recursive call. Two branches are never called together in a single execution, because the algorithm selects only one half based on the comparison result.

Therefore:

\[
a=1.
\]

### Subproblem size

The search range has length at most half of the previous range:

\[
n_1\leq\lceil n/2\rceil.
\]

### Non-recursive work

Each call only computes the middle index and performs a few comparisons, so:

\[
g(n)=\Theta(1).
\]

Recurrence relation:

\[
T(n)=T(\lceil n/2\rceil)+\Theta(1),
\qquad T(1)=\Theta(1).
\]

After \(k\) rounds, the size is at most \(n/2^k\). To reach the base case, \(k=\Theta(\log n)\) is needed. Each level takes constant work, so:

\[
\boxed{T(n)=\Theta(\log n).}
\]

This example shows that the number of subproblems is only one, yet the number of levels still grows logarithmically because the size decreases by a factor.

## 9. Complete example: merge sort

Merge sort splits the array into two halves, sorts each half, and merges the two results.

~~~text
function merge_sort(A):
    if size(A) <= 1:
        return A

    split A into left and right
    sorted_left = merge_sort(left)
    sorted_right = merge_sort(right)

    return merge(sorted_left, sorted_right)
~~~

### Subproblem count

Each non-base call creates two calls:

\[
a=2.
\]

### Subproblem sizes

The two halves have nearly equal sizes:

\[
n_1=\lfloor n/2\rfloor,\qquad
n_2=\lceil n/2\rceil.
\]

### Non-recursive work

Splitting the segment can be done in constant time if only indices are passed. The merge step must examine \(n\) elements in total and takes \(\Theta(n)\). Therefore:

\[
g(n)=\Theta(n).
\]

Recurrence relation:

\[
T(n)=
T(\lfloor n/2\rfloor)
+
T(\lceil n/2\rceil)
+
\Theta(n).
\]

Ignoring rounding differences in asymptotic order analysis:

\[
T(n)=2T(n/2)+\Theta(n).
\]

At each level of the tree, the total size of the segments is \(n\), so the total merge cost at that level is \(\Theta(n)\). The tree has \(\Theta(\log n)\) levels. Thus:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

### Memory is not inferred from the time recurrence alone

Merge sort also needs memory to store merged results. If an auxiliary array of \(n\) elements in total is used, auxiliary memory is \(\Theta(n)\). Call depth is \(\Theta(\log n)\), so the recursion stack adds \(\Theta(\log n)\) if each frame has constant size.

Total auxiliary memory is typically \(\Theta(n)\), dominated by the merge array. A time recurrence does not automatically tell us the memory recurrence.

## 10. Complete example: quicksort and partition sizes

Quicksort chooses a pivot, partitions elements into regions smaller than and larger than the pivot, and recurses on the regions.

The partitioning cost is typically:

\[
g(n)=\Theta(n).
\]

The decisive factor is the sizes of the two subproblems.

### Balanced partition

If the pivot splits the array into two parts of size near \(n/2\), we have:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Hence:

\[
T(n)=\Theta(n\log n).
\]

### Maximally skewed partition

If the pivot is always the smallest or largest element, one part has size \(0\) and the other has size \(n-1\):

\[
T(n)=T(n-1)+T(0)+\Theta(n).
\]

Since \(T(0)=\Theta(1)\), this can be written as:

\[
T(n)=T(n-1)+\Theta(n).
\]

Unrolling:

\[
\begin{aligned}
T(n)
&=\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)\\
&=\Theta(n^2).
\end{aligned}
\]

The number of subproblems per call is still at most two, but the unbalanced sizes give the recursion tree linear height. This is why quicksort has a quadratic worst case.

### Randomized partition

If the pivot is chosen randomly, partition sizes are random variables. Expected-time analysis must take the expectation over the pivot position and the sizes of the two subproblems:

\[
\mathbb{E}[T(n)]
=
\frac1n\sum_{k=0}^{n-1}
\left(
\mathbb{E}[T(k)]
+
\mathbb{E}[T(n-1-k)]
\right)
+\Theta(n).
\]

The expected result is \(\Theta(n\log n)\) with uniform random pivot selection and distinct keys. This is an expectation recurrence, distinct from the worst-case recurrence.

## 11. Example: Fibonacci and subproblem count

Consider the naive recursive algorithm:

~~~text
function fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Each non-base call creates two subproblems of sizes \(n-1\) and \(n-2\). Non-recursive work is \(\Theta(1)\), consisting mainly of condition checks and adding two results.

The number of calls \(C(n)\) satisfies:

\[
C(n)=C(n-1)+C(n-2)+\Theta(1).
\]

The number of calls grows exponentially, specifically at the same order as the Fibonacci numbers:

\[
C(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

This example shows that the number of subproblems and their sizes together determine the total number of nodes in the tree. Two child calls whose sizes decrease by only one or two units still cause the tree to grow very large.

If memoization is used, each value fib(k) is computed only once. Then the number of distinct states is \(n+1\), with each state having at most two dependencies. Time drops to \(\Theta(n)\), table memory is \(\Theta(n)\), in addition to the \(\Theta(n)\) stack depth of the recursive implementation.

## 12. Unequal subproblems

Not every algorithm divides the input into equal parts. A more general recurrence is:

\[
T(n)=T(\alpha n)+T((1-\alpha)n)+g(n)
\]

with a fixed \(0<\alpha<1\), or with appropriate integer rounding.

If \(g(n)=\Theta(n)\), the two subproblems form a complete partition and sizes decrease by a fixed ratio, so total time usually has order \(\Theta(n\log n)\). However, the specific conditions and structure must be checked before applying this conclusion.

A more visibly skewed example is:

\[
T(n)=T(n-1)+T(1)+\Theta(n).
\]

The large branch decreases by only one unit, leading to:

\[
T(n)=\Theta(n^2).
\]

### Sizes can depend on data

In quicksort, the sizes of the two regions after partitioning depend on the pivot's position. On one input, sizes may be balanced; on another input, they may be highly skewed.

When sizes depend on data, we often need to analyze:

- Best case.
- Worst case.
- Average case under an input distribution.
- Expected case under the algorithm's random choices.

Do not replace child sizes with \(n/2\) if the algorithm does not guarantee halving.

### Recurrences with multiple parameters

If an algorithm processes a graph, subproblem sizes can depend on vertex count \(V\) and edge count \(E\). Then the recurrence may need the form:

\[
T(V,E)
=
\sum_j T(V_j,E_j)+g(V,E).
\]

Keep both parameters until a specific relationship between \(V\) and \(E\) is established. Do not assume a sparse or dense graph if the problem statement does not specify one.

## 13. When multiple child calls appear in code but only one branch executes

Some algorithms write multiple conditional branches, yet each run follows only one branch.

Example:

~~~text
function search(A, target):
    if base_case(A):
        return answer

    if target < pivot(A):
        return search(left_part(A), target)
    else:
        return search(right_part(A), target)
~~~

Although the code has two potential recursive branches, each execution calls only one of the two. The time relation for a single run is:

\[
T(n)=T(n_j)+g(n)
\]

where \(n_j\) is the size of the branch chosen according to the data.

Do not write \(2T(n/2)+g(n)\) just because the code contains two recursive call statements in mutually exclusive branches. The number of calls actually executed during a run determines the total time.

Conversely, if the code calls both child functions and then combines the results, both costs must be added in the sequential model.

## 14. Recursion trees and memoization

A regular recursion tree can contain multiple nodes representing the same subproblem. This occurs when child calls overlap.

Fibonacci is an example: fib(n-2) can be recomputed across multiple branches. The tree represents all calls, including repeated computations.

With memoization, the result of a state is saved. When that state appears again, the algorithm uses the saved result instead of solving it again. The computation structure is now closer to a directed acyclic graph (DAG) than a full tree.

When analyzing with memoization, count:

1. The number of distinct states that can appear.
2. The cost of processing a state the first time.
3. The number of lookups of saved results.
4. The memory used to store states and results.

In the Fibonacci example, there are \(n+1\) states from \(0\) to \(n\). Each state is computed once and has at most two dependencies, so time is \(\Theta(n)\) and table memory is \(\Theta(n)\).

One cannot use the node count of the naive recursion tree to analyze the memoized version, because the two versions handle repeated states differently.

## 15. Distinguishing sequential time from parallel time

Recurrences of the form:

\[
T(n)=\sum_jT(n_j)+g(n)
\]

assume by default that child calls run sequentially or measure total work. If subproblems run concurrently in parallel, completion time is not necessarily the sum of their times.

In an ideal parallel model, if all child calls can run simultaneously with zero communication overhead, the critical-path time has the form:

\[
T_{\mathrm{parallel}}(n)
=
\max_j T_{\mathrm{parallel}}(n_j)
+
g_{\mathrm{parallel}}(n).
\]

Total work remains close to the sum of times of all child calls:

\[
W(n)=\sum_jW(n_j)+g_W(n).
\]

In practice, there are also task creation, synchronization, data transfer, and processor-count limits. Therefore, do not use the maximum operator in place of a sequential recurrence if the algorithm does not actually run in parallel.

### Example: parallel merge sort

The two halves can be sorted simultaneously. Total work still satisfies:

\[
W(n)=2W(n/2)+\Theta(n)=\Theta(n\log n).
\]

If merging is performed sequentially at cost \(\Theta(n)\), the critical path has the form:

\[
S(n)=S(n/2)+\Theta(n)=\Theta(n).
\]

Actual running time on \(p\) processors is bounded by both total work and critical path, while also incurring coordination overhead. This is a different model from the sequential running time of merge sort.

## 16. Common mistakes when setting up recurrences

**Counting only the number of child calls.** Two subproblems of sizes \(n/2,n/2\) are very different from \(n-1,1\). Record both count and sizes.

**Ignoring non-recursive work.** Merge sort does not just make two child calls; it also has to merge the results in \(\Theta(n)\).

**Double counting child call costs.** If \(T(n_j)\) already includes all work inside the child call, do not add those operations again into the parent's \(g(n)\).

**Adding mutually exclusive branches.** If only one branch is executed, the recurrence for a single run contains only that call. Add all child calls only when all of them are executed sequentially.

**Using maximum for sequential algorithms.** Sequential time must sum the times of the child calls. Taking the maximum fits a parallel model where branches run concurrently.

**Assuming an even split without a guarantee.** Quicksort can partition evenly or maximally skewed. Analyze according to actual partitioning conditions.

**Confusing tree height with node count.** Height shows the deepest nested call chain; total node count shows the number of calls executed. The two quantities can have different orders of growth.

**Ignoring repeated calls.** A recursion tree may compute the same state multiple times. If memoization is used, count distinct states rather than keeping the node count of the old tree.

**Applying the Master theorem out of scope.** The standard Master theorem assumes a fixed number of branches, a fixed size-reduction factor, and a suitable non-recursive cost form. Uneven or data-dependent recurrences require other methods.

## 17. Procedure for setting up and solving a recurrence relation

When analyzing a recursive algorithm, proceed in order:

1. **Identify input size:** \(n\), or multiple parameters such as \(V,E\).
2. **Find base cases:** determine the threshold and cost when recursion stops.
3. **Count child calls actually executed:** distinguish concurrent branches in code from mutually exclusive branches.
4. **Measure each child call's size:** record \(n_1,\ldots,n_q\); do not assume equality without justification.
5. **Separate non-recursive work:** include splitting, partitioning, copying, merging, and management operations.
6. **Write the recurrence:** sum child calls for sequential execution.
7. **Choose a solving method:** unrolling, recursion tree, Master theorem, or another suitable technique.
8. **Check the result:** compare against level count, node count, and cost at each level.
9. **State the analysis case:** best, worst, average, or expected.
10. **Separate time and memory:** build a separate model if frame sizes or temporary data are significant.

### Presentation template

~~~text
Gọi T(n) là thời gian chạy trên đầu vào kích thước n.

Một lời gọi:
- Tạo q bài toán con.
- Kích thước các bài toán con là n1, n2, ..., nq.
- Chi phí ngoài đệ quy là g(n).

Do các lời gọi con chạy tuần tự:
    T(n) = T(n1) + ... + T(nq) + g(n)

Trường hợp cơ sở:
    T(n) = Theta(1), khi n <= n0.

Giải truy hồi và nêu rõ giả thiết để suy ra bậc tiệm cận.
~~~

## 18. Self-check exercises

### Exercise 1 — Identifying the three components

An algorithm divides the input into four equal parts, solves each part recursively, and scans the entire input once to combine results. Identify the number of subproblems, the size of each subproblem, and the non-recursive work.

**Answer:** There are \(4\) subproblems, each of size approximately \(n/4\), and the non-recursive work is \(\Theta(n)\). Recurrence: \(T(n)=4T(n/4)+\Theta(n)\).

### Exercise 2 — Binary search

A call continues on only half of the input and performs a constant number of comparisons. Set up and solve the recurrence.

**Answer:** \(T(n)=T(n/2)+\Theta(1)\), so \(T(n)=\Theta(\log n)\).

### Exercise 3 — Merge sort

A call creates two subproblems of size \(n/2\), then merges in linear time. Set up and solve the recurrence.

**Answer:** \(T(n)=2T(n/2)+\Theta(n)\), so \(T(n)=\Theta(n\log n)\).

### Exercise 4 — Skewed quicksort

Suppose each partition creates one subproblem of size \(n-1\), one empty subproblem, and has partitioning cost \(\Theta(n)\). Solve the recurrence.

**Answer:**

\[
T(n)=T(n-1)+\Theta(n)=\Theta(n^2).
\]

### Exercise 5 — Dominant non-recursive cost

Solve:

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

**Hint:** Each level has cost \(\Theta(n^2/2^k)\). The sum across levels is a decreasing geometric series, so the top level dominates.

**Answer:** \(T(n)=\Theta(n^2)\).

### Exercise 6 — Call count and depth

Recursive Fibonacci calls fib(n-1) and fib(n-2) in order. Why is the number of calls exponential while the depth is only linear?

**Answer:** The total number of nodes in the tree grows with the Fibonacci numbers; the deepest path decreases by only one unit per level, so there are \(\Theta(n)\) levels.

### Exercise 7 — Memoization

Fibonacci uses a memo table so each state fib(k) is computed only once. Determine the number of states, running time, and table memory.

**Answer:** There are \(n+1\) states; each state performs constant work and has at most two dependencies, so time is \(\Theta(n)\) and table memory is \(\Theta(n)\).

### Exercise 8 — Master theorem

Solve the following three recurrences:

\[
\begin{aligned}
T_1(n)&=3T_1(n/2)+\Theta(n),\\
T_2(n)&=4T_2(n/2)+\Theta(n^2),\\
T_3(n)&=2T_3(n/2)+\Theta(n^2).
\end{aligned}
\]

**Answer:**

- \(T_1(n)=\Theta(n^{\log_2 3})\), because \(\log_2 3>1\).
- \(T_2(n)=\Theta(n^2\log n)\), because \(\log_2 4=2\).
- \(T_3(n)=\Theta(n^2)\), because \(\log_2 2=1<2\).

### Exercise 9 — Mutually exclusive branches

A function has two recursive return statements in two if/else branches, but each run executes only one branch. Should both child call times be added in the recurrence of a single run?

**Answer:** No. Use the size of the branch actually chosen. If worst-case analysis is desired, take the largest cost among the branches that can occur given the input.

## 19. Lesson completion criteria

You have mastered setting up recurrences from subproblem count, subproblem sizes, and non-recursive work when you can:

- Accurately determine the number of child calls executed in a single run.
- Record the size of each subproblem, even when they are unequal.
- Distinguish work at the current call from the time of child calls.
- Include partitioning, copying, merging, and combining costs in \(g(n)\).
- Write the general recurrence \(T(n)=\sum_jT(n_j)+g(n)\).
- Use a recursion tree to count nodes, levels, and total cost per level.
- Apply the Master theorem to equal-split forms under appropriate assumptions.
- Analyze skewed recurrences such as \(T(n)=T(n-1)+\Theta(n)\).
- Distinguish call count, depth, and distinct state count under memoization.
- Separate the sequential model from the parallel model.
- State clearly whether the best, worst, average, or expected case is being analyzed.

A good recurrence relation must accurately reflect the execution structure of the algorithm. Subproblem count shows how each call branches; subproblem sizes determine tree depth and shape; non-recursive work shows how much work each node contributes. Combining all three factors lets us build a well-grounded time model and choose the right recurrence-solving method instead of merely counting call sites in the source code.
