# Exact exponential algorithms and reducing the exponential base

## Learning objectives

After this lesson, you can:

- Distinguish exact algorithms from approximation algorithms.
- Read and compare time bounds of the form \(O(c^n\operatorname{poly}(n))\).
- Explain why reducing the base from \(2\) to \(1.9\), or from \(1.62\) to \(1.5\), can make a huge difference as \(n\) grows.
- Analyze branching recurrences and find the base from the characteristic equation.
- Use the meet-in-the-middle technique to reduce enumerating \(2^n\) subsets down to roughly \(2^{n/2}\).
- Understand how measure-and-conquer uses a weighted measure to improve branching bounds.
- Recognize the role of reduction rules, subset dynamic programming, and memory limits.
- Distinguish bounds in input size from bounds in a parameter.
- Understand how SETH creates conditional barriers against base reduction for certain problems.
- Properly evaluate claims of improving exponential algorithms without confusing upper bounds with lower bounds.

## 1. Exact algorithms may require exponential time

An exact algorithm must return the correct answer according to specification for every valid input. For decision problems, it must return the right Yes or No. For optimization problems, it must find the optimal value and a solution achieving that value if required.

Some problems have known polynomial-time exact algorithms. Others, especially many NP-hard problems, are typically solved by exact algorithms whose running time grows exponentially in the input size.

For example:

- Trying all subsets of \(n\) elements requires \(2^n\) cases.
- Trying all permutations of \(n\) objects requires \(n!\) cases.
- Dynamic programming over all subsets typically has \(2^n\) states.
- A branching algorithm can produce a search tree with node count growing as \(c^n\).

Exponential time does not mean an algorithm is useless. If \(n\) is small or moderate, an exponential exact algorithm can be a suitable choice when an optimal solution is required, nonexistence of a solution must be proven, or a candidate must be verified.

The key point is finding ways to reduce the number of states or branches to process, thereby reducing the exponential base.

## 2. Time form \(c^n\operatorname{poly}(n)\)

An exponential algorithm is typically described by:

\[
T(n)=O(c^n n^d)
\]

where:

- \(n\) is the input size or parameter under analysis.
- \(c>1\) is the exponential base.
- \(d\geq0\) is a constant representing the exponent of the polynomial factor.

We can also write concisely:

\[
T(n)=O(c^n\operatorname{poly}(n)).
\]

For the same parameter \(n\), a smaller base \(c\) typically produces significantly slower growth when \(n\) is large.

For example:

\[
2^n,\qquad 1.9^n,\qquad 1.5^n
\]

are all exponential. However, their growth rates differ greatly.

Keep the parameter being used clear. An \(O(2^k n^3)\) algorithm has base 2 in parameter \(k\), not in the total input size \(n\). If \(k\ll n\), the algorithm can be very efficient.

## 3. Why does reducing the base make a big difference?

Consider the ratio between two algorithms with running times \(c_1^n\) and \(c_2^n\), where \(1<c_1<c_2\):

\[
\frac{c_2^n}{c_1^n}
=
\left(\frac{c_2}{c_1}\right)^n.
\]

This ratio grows exponentially. Therefore, a small difference between two bases becomes increasingly important as \(n\) grows.

Example:

\[
\frac{2^n}{1.9^n}
=
\left(\frac{2}{1.9}\right)^n.
\]

When \(n=100\), the ratio is already greater than 160. As \(n\) continues to grow, the gap becomes much larger.

Another example:

\[
\frac{2^{100}}{1.5^{100}}
=
\left(\frac43\right)^{100},
\]

is a huge ratio, even though the two algorithms differ only in the base.

Therefore, in exact algorithm design, reducing the base from 2 to 1.9 or 1.6 can be more important than reducing a small polynomial factor.

## 4. Comparing bases must keep the model and parameter identical

When comparing two bounds, check:

1. Do they solve the same problem with the same exactness requirement?
2. Are both measured in input size or both measured in a parameter?
3. Do they share the same assumptions about data structures and operations?
4. Are preprocessing, memory, and solution-reconstruction costs included?
5. Is one bound worst-case while the other is expected?

For example, one cannot directly compare \(1.5^k n^3\) with \(1.8^n\) if \(k\) is a small parameter that can differ widely from \(n\).

Similarly, an expected \(O(1.5^n)\) bound is not equivalent to a worst-case \(O(1.8^n)\) bound. The type of guarantee must be stated clearly.

A base improvement is meaningful only when quantities are compared under the same model and the same input measure.

## 5. Subset brute force: baseline bound \(2^n\)

Given \(n\) elements and asked to find a subset satisfying some condition, such as having sum equal to \(T\).

Each element has two choices:

- Include the element in the subset.
- Exclude the element from the subset.

By the product rule, the number of subsets is:

\[
2\cdot2\cdots2=2^n.
\]

A brute-force algorithm can iterate through all bitmasks:

~~~text
enumerateSubsets(A):
    n = length(A)

    for mask from 0 to 2^n - 1:
        candidate = empty set

        for i from 0 to n - 1:
            if bit(mask, i) == 1:
                add A[i] to candidate

        if candidate satisfies the condition:
            return candidate

    return NO_SOLUTION
~~~

There are \(2^n\) bitmasks. If checking each bitmask takes \(O(n)\), time is:

\[
O(n2^n).
\]

This is an upper bound for brute force. It does not prove that every exact algorithm for the problem requires \(2^n\) time.

## 6. Meet-in-the-middle reduces \(2^n\) to \(2^{n/2}\)

Meet-in-the-middle splits the input into two halves of nearly equal size, solves a part on each half, and then merges the results.

Consider Subset Sum: given integers \(a_1,\ldots,a_n\) and target \(T\), determine whether any subset has sum exactly equal to \(T\).

Split the elements into two groups:

\[
A_L,\quad A_R,
\]

each group having roughly \(n/2\) elements.

Generate all subset sums of each half:

\[
S_L=\{\text{subset sums of }A_L\},
\]

\[
S_R=\{\text{subset sums of }A_R\}.
\]

Each set has at most around \(2^{n/2}\) sums.

A subset of the entire input has sum \(T\) if and only if there exist:

\[
x\in S_L,\quad y\in S_R,\quad x+y=T.
\]

We can sort \(S_R\), then for each \(x\in S_L\), search for \(T-x\) using binary search.

Pseudocode:

~~~text
meetInTheMiddleSubsetSum(A, T):
    split A into left and right halves

    L = all subset sums of left
    R = all subset sums of right

    sort R

    for x in L:
        if binarySearch(R, T - x):
            return YES

    return NO
~~~

The number of sums generated in each half does not exceed \(2^{\lceil n/2\rceil}\). Sorting and searching add polynomial factors. Therefore:

\[
T(n)=O(2^{n/2}\operatorname{poly}(n)).
\]

Memory is also typically:

\[
S(n)=O(2^{n/2}).
\]

The algorithm remains exact: it considers all possible sums of both halves and checks all corresponding pairings. It reduces the base in the number of elements from 2 to \(\sqrt2\), because:

\[
2^{n/2}=(\sqrt2)^n.
\]

This is a classic example of base reduction by changing the search structure.

## 7. Numerical example for meet-in-the-middle

Suppose \(n=40\).

Brute-forcing all subsets requires checking:

\[
2^{40}\approx1.1\times10^{12}
\]

subsets.

Meet-in-the-middle only needs to build two lists, each having at most:

\[
2^{20}=1,048,576
\]

sums.

Instead of scanning roughly a trillion subsets, we process around a million sums in each half, plus sorting and searching costs.

Comparison table:

| Number of elements \(n\) | Brute force \(2^n\) | Each half \(2^{n/2}\) |
|---:|---:|---:|
| 20 | 1,048,576 | 1,024 |
| 30 | 1,073,741,824 | 32,768 |
| 40 | 1,099,511,627,776 | 1,048,576 |
| 50 | approx. \(1.13\times10^{15}\) | 33,554,432 |

These numbers only count states or subset sums, excluding generation, sorting, searching, and memory costs. Even so, they illustrate the impact of halving the exponent.

## 8. Branching and time recurrences

Many exact algorithms work by making a decision and splitting the problem into smaller cases.

If a call of size \(n\) creates two subcalls of size \(n-1\), we have:

\[
T(n)\leq2T(n-1)+\operatorname{poly}(n).
\]

Ignoring the polynomial factor to examine the exponential base, this recurrence has solution of the form \(O(2^n)\).

If instead the branches reduce size differently:

\[
T(n)\leq T(n-a)+T(n-b)+\operatorname{poly}(n),
\]

with \(a,b>0\), we can find a smaller base using the branching number method.

Assume the solution has the form \(T(n)\approx c^n\). Substituting into the recursive part:

\[
c^n=c^{n-a}+c^{n-b}.
\]

Dividing both sides by \(c^n\):

\[
1=c^{-a}+c^{-b}.
\]

The solution \(c>1\) of this equation is the characteristic base of the recurrence.

## 9. Fibonacci recurrence example

Consider:

\[
T(n)\leq T(n-1)+T(n-2)+\operatorname{poly}(n).
\]

Ignoring the polynomial factor when determining the base, set \(T(n)=c^n\):

\[
1=c^{-1}+c^{-2}.
\]

Multiplying by \(c^2\):

\[
c^2=c+1.
\]

The positive root greater than 1 is:

\[
\varphi=\frac{1+\sqrt5}{2}\approx1.618.
\]

Therefore, the recurrence solution is bounded by:

\[
T(n)=O(\varphi^n\operatorname{poly}(n)).
\]

Compared to a two-branch recurrence where both reduce by \(n-1\), which has bound \(O(2^n\operatorname{poly}(n))\), having one branch drop by two units reduces the base from 2 down to roughly 1.618.

This is why precisely analyzing the reduction of each branch is more important than merely counting the number of branches.

## 10. General branching number

Consider the recurrence:

\[
T(k)\leq
\sum_{i=1}^{r}T(k-d_i)+\operatorname{poly}(k),
\]

where \(d_i>0\) is the parameter reduction in the \(i\)-th branch.

We seek a base \(\alpha>1\) satisfying:

\[
\boxed{
\sum_{i=1}^{r}\alpha^{-d_i}=1.
}
\]

The value \(\alpha\) is called the branching number of the branching rule in this model.

Examples:

| Reductions | Equation | Approximate base |
|---|---|---:|
| \(1,1\) | \(2/\alpha=1\) | 2 |
| \(1,2\) | \(\alpha^{-1}+\alpha^{-2}=1\) | 1.618 |
| \(2,2\) | \(2\alpha^{-2}=1\) | 1.414 |
| \(1,3\) | \(\alpha^{-1}+\alpha^{-3}=1\) | 1.466 |

Larger reductions make each branch smaller and generally decrease the branching number.

If each node also has polynomial cost to choose a branch, update state, or check conditions, the polynomial factor is retained in the total bound:

\[
T(k)=O(\alpha^k\operatorname{poly}(k)).
\]

One must ensure all listed branches cover the necessary possibilities for the algorithm to be exact.

## 11. Example: Vertex Cover with Fibonacci recurrence

Vertex Cover problem: given graph \(G=(V,E)\), find a vertex set \(C\) such that every edge has at least one endpoint in \(C\). The decision problem asks whether a vertex cover of size at most \(k\) exists.

A branching algorithm picks a vertex \(v\) of degree at least 2:

- Branch 1: pick \(v\) into the cover. Then delete \(v\) and reduce budget \(k\) by 1.
- Branch 2: do not pick \(v\). Then all neighbors of \(v\) must be picked; since degree of \(v\geq2\), budget decreases by at least 2.

Preprocessing rules handle isolated vertices and degree-1 vertices before branching.

The recurrence in remaining budget is:

\[
T(k)\leq T(k-1)+T(k-2)+\operatorname{poly}(n).
\]

Therefore:

\[
T(k)=O(\varphi^k\operatorname{poly}(n)).
\]

This is an exact algorithm in parameter \(k\). If \(k\) is small, it can be fast even when the number of vertices \(n\) is large.

If only \(k\leq n\) is known, we also get the coarse bound \(O(\varphi^n\operatorname{poly}(n))\), though the bound in \(k\) usually expresses the parameterization benefit more clearly.

## 12. Measure-and-conquer: using a weighted measure

In a branching algorithm, input size \(n\) does not always reflect progress accurately.

One branch may remove many vertices yet leave hard components behind; another branch removes fewer vertices yet substantially simplifies the remaining structure.

Measure-and-conquer addresses this by defining a measure \(\mu(I)\) for state \(I\), instead of using only element count.

For example:

\[
\mu(I)=
w_1n_1+w_2n_2+\cdots+w_rn_r,
\]

where \(n_j\) counts objects of type \(j\), and \(w_j\) is a chosen weight.

If the \(i\)-th branch reduces the measure by at least \(\Delta_i\), we have:

\[
T(\mu)\leq
\sum_iT(\mu-\Delta_i)+\operatorname{poly}(n).
\]

The base \(\alpha\) is determined by:

\[
\sum_i\alpha^{-\Delta_i}=1.
\]

By choosing weights judiciously, one can prove each branch reduces the measure more than in an analysis that merely counts vertices, thereby obtaining a better base bound.

The measure must be nonnegative, decrease in every branch, and be bounded above by a function of input size. Otherwise, a bound in \(\mu\) does not translate into a bound in \(n\).

## 13. Reduction rules before branching

Before creating branches, exact algorithms typically apply reduction rules to eliminate unnecessary work.

Examples in Vertex Cover:

- Isolated vertices need not be in the cover.
- For a degree-1 vertex with neighbor \(u\), there exists an optimal cover containing \(u\): if a cover contains \(v\) but not \(u\), \(v\) can be replaced by \(u\) without increasing size. Thus we can pick \(u\), delete edges incident to \(u\) that are now covered, and continue on the remaining graph.
- If a vertex has degree exceeding budget \(k\), every cover of size at most \(k\) must contain that vertex.
- Independent connected components can be solved separately and their solutions combined.

A valid reduction rule must preserve solution existence under the budget or preserve the exact optimal value per specification.

If size and parameter drop substantially after reduction, the search tree becomes smaller. However, one must not merely observe empirically and assume every input reduces heavily; worst-case bounds must prove the minimum guaranteed reduction.

## 14. Dynamic programming over subsets: from \(n!\) to \(2^n\)

Some optimization problems can be solved by storing states indexed by subsets.

Example: Traveling Salesperson Problem (TSP): find a minimum-weight cycle visiting each city exactly once and returning to the starting point.

Brute-forcing every visit order of cities requires roughly \(n!\) permutations.

The Held–Karp algorithm uses state:

\[
DP[S][j]
\]

as the minimum cost of a path starting at the origin city, visiting the exact set of cities \(S\), and ending at \(j\).

Assume the origin city is \(0\), and \(S\) is a subset of the remaining cities, not containing \(0\). For each \(j\ne0\), the base state is:

\[
DP[\{j\}][j]=w_{0j}.
\]

State transition:

\[
DP[S][j]
=
\min_{i\in S\setminus\{j\}}
\left(DP[S\setminus\{j\}][i]+w_{ij}\right).
\]

There are \(2^n\) subsets and at most \(n\) endpoint choices. Each transition examines at most \(n\) preceding cities. Therefore:

\[
T(n)=O(n^2 2^n),
\]

\[
S(n)=O(n2^n).
\]

After computing states for the set of all non-origin cities, the cycle cost is:

\[
\min_{j\ne0}\left(DP[V\setminus\{0\}][j]+w_{j0}\right).
\]

This expression adds \(O(n)\) work, without changing the time or memory order.

Compared to \(n!\) brute force, dynamic programming reduces the number of states to \(2^n\) times a polynomial factor.

This is not always a base reduction from \(c^n\) to \(d^n\) with the same representation form, yet it is a major improvement in the exponential number of states.

## 15. Choosing the right state representation

Improvements to exponential algorithms often come from finding a state representation that avoids repeating work.

In dynamic programming:

- Many different search branches can reach the same substate.
- If a state's result depends only on information stored in the state key, we only need to solve it once.
- Memoization caches results for reuse.
- Bottom-up DP computes states in dependency order.

However, the state must contain enough information to guarantee optimal substructure. If two situations have different feasible futures yet are merged into one state, the algorithm can be wrong.

For example, in TSP, storing only the set of visited cities without storing the last city is insufficient, because continuation cost depends on the endpoint.

Good state design reduces duplicate calls while preserving exactness.

## 16. Branch-and-bound: reducing search using bounds

Branch-and-bound is a method for finding optimal solutions by branching over the solution space and using bounds to prune branches that cannot improve the best known solution.

For a minimization problem:

- A known feasible solution provides an upper bound on the optimal value.
- A lower bound for the current branch can prove the branch cannot beat the best solution.
- If the branch's lower bound is not smaller than the current upper bound, the branch can be pruned.

For maximization problems, the roles of upper and lower bounds swap accordingly.

Branch-and-bound remains an exact algorithm if every pruned branch is proven not to contain a better solution. It can dramatically reduce node count in practice.

However, without a proof of worst-case pruning, one cannot conclude the worst-case base has decreased. A good heuristic frequently pruning many branches does not mean it always prunes a fixed fraction on every input.

## 17. Improving the base and polynomial factors

Suppose two algorithms have bounds:

\[
T_1(n)=O(1.8^n n^5),
\]

\[
T_2(n)=O(1.9^n n^2).
\]

The first algorithm has a smaller base yet a larger polynomial factor. For sufficiently large \(n\), the smaller base will dominate.

The ratio of exponential and polynomial parts is:

\[
\frac{1.9^n n^2}{1.8^n n^5}
=
\left(\frac{1.9}{1.8}\right)^n\frac1{n^3}.
\]

An exponential factor eventually beats any fixed polynomial factor. Yet at small sizes, the algorithm with a lower base is not necessarily faster due to hidden constants and implementation overhead.

A useful property is that if \(1<c_1<c_2\), then for every fixed \(d\):

\[
n^d c_1^n=O(c_2^n).
\]

This explains why the base is typically used to compare asymptotic growth orders, while polynomial factors remain important empirically.

## 18. Time and memory can be traded off

An algorithm that reduces time by storing many states may require exponential memory.

Example: meet-in-the-middle:

- Generates roughly \(2^{n/2}\) sums in each half.
- Stores and sorts an exponential-sized list.
- In exchange, avoids inspecting all \(2^n\) subsets.

A dynamic programming algorithm can avoid recomputation yet needs a table of \(2^n\) states.

When choosing an algorithm, consider both:

\[
T(n)\quad\text{and}\quad S(n).
\]

An \(O(1.5^n)\) time bound may be unusable if \(O(1.5^n)\) memory exceeds machine capacity. In that case, an algorithm with smaller memory yet larger time may be more suitable.

Memory-reduction techniques include:

- Keeping two DP layers instead of the entire table if only the final value is needed.
- Traversing states in order to free old states.
- Using depth-first search and undoing state changes.
- Splitting the problem and producing results in batches.
- Using compressed data structures if states are sparse.

Every memory optimization must preserve enough information to reconstruct a solution if the problem requires outputting the solution, not just the optimal value.

## 19. Base in parameter vs. base in input size

A parameterized algorithm can have running time:

\[
T(n,k)=O(c^k n^d),
\]

where \(k\) is a parameter measuring a hard aspect of the input, and \(n\) is overall size.

For example, Vertex Cover has an algorithm:

\[
O(\varphi^k\operatorname{poly}(n)).
\]

If \(k\) is small, the algorithm can run well even when \(n\) is large.

One should not call this \(O(\varphi^n)\) if the analysis actually uses \(k\). Nor should one conclude the algorithm is polynomial in the entire input when \(k\) can grow linearly with \(n\).

State clearly:

- What the parameter is.
- Whether the bound has the form \(f(k)n^d\).
- How large \(k\) can be.
- Whether the algorithm has a worst-case or expected bound.

## 20. SETH and conditional limits on base reduction

The Strong Exponential Time Hypothesis (SETH) is the conjecture that for every \(\varepsilon>0\), there exists a sufficiently large \(k\) such that \(k\)-SAT has no deterministic algorithm running in time:

\[
O((2-\varepsilon)^n),
\]

where \(n\) is the number of variables.

SETH is unproven. Accepting this hypothesis creates conditional barriers against reducing the base of certain exact algorithms.

For example, if a reduction from \(k\)-SAT to a target problem keeps the number of variables or parameter growing only by a controlled factor, we can deduce that an algorithm with too small a base for the target problem would yield an algorithm violating SETH for \(k\)-SAT.

However, one must check parameter growth across the reduction. A polynomial reduction can increase size from \(n\) to \(n^3\), which is insufficient to directly transfer a base bound in \(n\).

SETH does not say every NP-hard problem requires base 2. It only creates conditional barriers for problems and parameters with appropriate reductions.

## 21. A better upper bound does not prove lower-bound optimality

If an \(O(1.7^n)\) algorithm is found, we have proven a better upper bound than an \(O(2^n)\) algorithm, provided both use the same parameter and model.

Yet one cannot conclude \(1.7^n\) is optimal merely because no better algorithm is known.

To claim a base is optimal, an appropriate lower bound is needed. A lower bound can be:

- Unconditional in a specific computational model.
- Conditional under ETH or SETH.
- A lower bound in a restricted model such as circuits, queries, or operations.
- A parameterized lower bound with explicit assumptions.

An algorithmic result usually takes the form:

\[
\text{Upper bound: }O(c^n\operatorname{poly}(n)).
\]

A hardness result takes the form:

\[
\text{Lower bound: no }O(d^n\operatorname{poly}(n))
\]

under some hypothesis or model. The two statements must be proven separately.

## 22. Empirical measurement of exponential algorithms

For exponential algorithms, increasing input size by a small amount can make running time increase dramatically. Therefore, experiments must be designed carefully.

Measure:

- Total time and time per phase.
- Number of generated states.
- Number of branching nodes.
- Number of branches pruned by bounds.
- Number of duplicate states eliminated by memoization.
- Peak memory.
- Largest input size solved within the time limit.
- Effect of input distribution and structure.

To estimate the empirical base, one can compare time when incrementing \(n\) by one unit. If the model is close to \(T(n)\approx Cc^n n^d\), the ratio:

\[
\frac{T(n+1)}{T(n)}
\]

approaches \(c\) when \(n\) is sufficiently large and the polynomial factor varies slowly. However, finite data, caches, memory, and uneven branches can cause the ratio to fluctuate.

One should not infer a worst-case bound from just a few empirical datasets.

## 23. Example comparing three exact strategies

Consider a problem solvable in three ways:

| Strategy | Illustrative time bound | Memory | Characteristics |
|---|---:|---:|---|
| Brute-force all subsets | \(O(2^n\operatorname{poly}(n))\) | Possibly \(O(n)\) if traversed sequentially | Simple, no need to store all states |
| Meet-in-the-middle | \(O(2^{n/2}\operatorname{poly}(n))\) | \(O(2^{n/2})\) | Smaller base in \(n\), needs large lists |
| DP by target sum \(T\) | \(O(nT)\) | \(O(T)\) | Pseudo-polynomial, good when \(T\) is small |

No strategy is always best:

- If \(n\) is small and memory is limited, brute force may fit.
- If \(n\) is moderate and memory is sufficient, meet-in-the-middle may excel.
- If \(T\) is small compared to \(2^{n/2}\), pseudo-polynomial DP may be faster.
- If the input has special structure, reduction rules or branching may beat all three.

The choice should be based on the parameters that truly govern cost and available resources.

## 24. Workflow for analyzing and improving the base

When optimizing an exponential exact algorithm, perform:

1. Identify the problem, exactness requirements, and parameter being measured.
2. Write the baseline bound of the current algorithm.
3. Separate state count, branch count, per-node cost, and memory.
4. Find duplicate states that can be merged via memoization or DP.
5. Consider halving the input via meet-in-the-middle.
6. Design solution-preserving reduction rules.
7. Choose branching rules that reduce the parameter as much as possible.
8. Write recurrences for all branches and solve the branching-number equation.
9. If size does not reflect progress, build a weighted measure.
10. Include polynomial costs at each state.
11. Check whether memory can accommodate the state count.
12. Distinguish bounds in \(n\) from bounds in a parameter \(k\).
13. Compare bases within the same model and same guarantee type.
14. Check lower bounds or hypotheses like SETH before claiming optimality.
15. Measure across multiple input structures and record node counts, states, time, and memory.

## 25. Common pitfalls

- **Saying reducing the base from 2 to 1.9 makes it polynomial.** Both are still exponential time.
- **Comparing two bases on two different parameters.** State \(n\), \(k\), or the corresponding measure clearly.
- **Counting branches while omitting per-branch reduction.** The recurrence depends on both branch count and subproblem sizes.
- **Using branching numbers without proving the reduction.** Each \(\Delta_i\) must be guaranteed in every state belonging to the analyzed case.
- **Treating meet-in-the-middle as memory-free.** A list of \(2^{n/2}\) sums is still exponential memory.
- **Confusing upper bounds with lower bounds.** Finding an \(O(1.7^n)\) algorithm does not prove every algorithm needs at least \(1.7^n\).
- **Assuming branch-and-bound always improves the worst case.** Pruning effectiveness on test data is not an asymptotic proof.
- **Ignoring polynomial factors.** The base matters long-term, yet constants and polynomial exponents still affect practical sizes.
- **Confusing parameterized algorithms with full-input-size algorithms.** An \(c^k n^d\) bound depends on \(k\).
- **Treating SETH as a theorem.** It is a conjecture, so any derived bound must be noted as conditional.
- **Ignoring solution-reconstruction requirements.** Storing optimal values with less memory may not suffice to output the solution.
- **Inferring the base from a few measurements.** Experiments are useful for evaluation but do not replace worst-case proofs.

## 26. Self-check

### Question 1

Two algorithms have running times \(O(2^n)\) and \(O(1.8^n)\). What type of running time do both belong to?

**Answer:** Both are exponential time. The second algorithm has a smaller base and thus grows slower asymptotically for the same parameter \(n\).

### Question 2

Why can meet-in-the-middle reduce \(2^n\) to \(2^{n/2}\) for Subset Sum?

**Answer:** Split the input into two halves, enumerate subset sums of each half, and then find two sums adding up to the target. Each list has only around \(2^{n/2}\) elements.

### Question 3

For the recurrence \(T(n)\leq T(n-1)+T(n-2)+\operatorname{poly}(n)\), what is the characteristic base?

**Answer:** Base \(\varphi=(1+\sqrt5)/2\approx1.618\), because it satisfies \(1=\varphi^{-1}+\varphi^{-2}\).

### Question 4

In Vertex Cover, why can the branch not selecting vertex \(v\) reduce the budget by at least 2 when degree of \(v\geq2\)?

**Answer:** If \(v\) is not selected, all neighbors of \(v\) must be selected to cover the edges incident to \(v\). There are at least two neighbors, so budget drops by at least 2.

### Question 5

Is an \(O(\varphi^k n^3)\) algorithm always a polynomial algorithm in input size \(n\)?

**Answer:** No. This is a bound in parameter \(k\). If \(k\) can grow linearly in \(n\), the factor \(\varphi^k\) remains exponential in \(n\).

### Question 6

Does SETH unconditionally prove that no algorithm can reduce the base for all NP-hard problems?

**Answer:** No. SETH is a conjecture and only creates conditional lower bounds for problems with appropriate reductions and parameters. It does not apply uniformly to all NP-hard problems.

## Conclusion

Exponential exact algorithms can still be useful when input sizes are moderate, and reducing the base is often an important goal of algorithm design. Meet-in-the-middle halves the search space to reduce \(2^n\) to roughly \(2^{n/2}\); branching with recurrence \(T(k)\leq T(k-1)+T(k-2)\) yields the Fibonacci base \(\varphi\); measure-and-conquer improves analysis via a weighted measure; and subset dynamic programming merges duplicate states to replace permutation brute force with \(2^n\) times a polynomial. Every improvement must preserve exactness, account for memory and per-state cost, and compare on the same parameter. An upper bound with a smaller base does not prove optimality; base barriers generally require separate lower bounds or conditional hypotheses such as SETH.
