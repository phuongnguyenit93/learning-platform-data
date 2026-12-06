# Approximation ratios for minimization and maximization problems

## Approximation ratios for minimization and maximization problems

Many optimization problems can be very hard to solve exactly when the input size is large. In those cases, we seek a feasible solution whose quality is guaranteed to be close to the optimal solution. The approximation ratio measures the distance between the value of the algorithm's solution and the optimal value, while allowing algorithms to be compared across all instances of the problem.

For minimization problems, an algorithm's feasible solution usually has a cost no less than the optimum. We call an algorithm an \(\alpha\)-approximation if:

\[
\boxed{\operatorname{ALG}(I)\le\alpha\operatorname{OPT}(I)}
\qquad \alpha\ge1
\]

For maximization problems, the value of a feasible solution does not exceed the optimum. Under the same convention where the factor is always at least 1, an algorithm is an \(\alpha\)-approximation if:

\[
\boxed{\operatorname{ALG}(I)\ge
\frac{\operatorname{OPT}(I)}{\alpha}}
\qquad \alpha\ge1
\]

In both formulas, \(I\) is an input instance, \(\operatorname{ALG}(I)\) is the value of the solution found by the algorithm, and \(\operatorname{OPT}(I)\) is the optimal value. The same symbol \(\alpha\) is used for both objectives, but the direction of the inequality differs. For minimization, lower cost is better; for maximization, higher value is better.

An equivalent interpretation for maximization problems is that the algorithm achieves at least \(1/\alpha\) of the optimal value. For example, a 2-approximation algorithm for a maximization problem guarantees a value of at least half of OPT. Some texts call \(\operatorname{ALG}/\operatorname{OPT}\) the ratio for maximization; other texts use \(\operatorname{OPT}/\operatorname{ALG}\) so that the factor is always at least 1. When reading or writing results, one must clarify the convention before comparing numbers.

This lesson belongs to the **Error and Approximation** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. The approximation ratio connects complexity analysis with solution quality: an algorithm needs to both run in appropriate time and produce a solution with a quantitative guarantee.

After this lesson, learners can:

- Distinguish minimization and maximization optimization problems.
- Define input instance, feasible solution, ALG, and OPT.
- Write the correct approximation inequality for each objective.
- Interpret the factor \(\alpha\) and the guaranteed fraction of the optimal value.
- Compute the approximation ratio and relative error on an instance.
- Distinguish multiplicative error from additive error.
- Handle cases where OPT is 0 or the optimal value is very small.
- Use upper and lower bounds to prove guarantees.
- Prove the 2-approximation algorithm for Vertex Cover.
- Explain the double-tree 2-approximation algorithm for Metric TSP.
- Prove the \(1-1/e\) guarantee of greedy Max Coverage.
- Distinguish approximation ratios from numerical rounding errors.
- Understand PTAS and FPTAS and the relationship between accuracy and runtime.
- Present an approximation theorem with complete assumptions, quantifiers, and complexity.

## 1. Optimization problems and feasible solutions

An optimization problem requires finding a solution in the set of valid solutions such that an objective function attains its best value.

An instance \(I\) typically includes input data, constraints, and problem parameters. The set of feasible solutions is denoted \(\mathcal{F}(I)\). The objective function \(f(I,x)\) assigns a value to solution x.

For a minimization problem:

\[
\operatorname{OPT}(I)=
\min_{x\in\mathcal{F}(I)} f(I,x)
\]

For a maximization problem:

\[
\operatorname{OPT}(I)=
\max_{x\in\mathcal{F}(I)} f(I,x)
\]

An approximation algorithm returns a feasible solution \(x_{\mathrm{ALG}}\), which has value:

\[
\operatorname{ALG}(I)=f(I,x_{\mathrm{ALG}})
\]

The feasibility condition is critical. A solution with a good objective value that violates constraints is not a valid approximate solution.

### 1.1. Minimization problem example

In the Vertex Cover problem, the input is an undirected graph \(G=(V,E)\). We need to choose a vertex set \(C\subseteq V\) such that each edge has at least one endpoint in C, while minimizing \(|C|\).

- Constraint: every edge must be covered.
- Solution value: number of vertices chosen.
- OPT: size of the smallest vertex cover.
- ALG: size of the vertex cover returned by the algorithm.

If the algorithm returns a valid vertex set with 20 vertices and OPT equals 10, the cost ratio is 2. The algorithm achieves a 2-approximation guarantee on that instance.

### 1.2. Maximization problem example

In the Max Coverage problem, the input is a universe of elements U, a family of subsets \(S_1,\ldots,S_m\), and an integer k. We choose at most k sets so that the number of distinct covered elements is as large as possible.

- Constraint: choose at most k sets.
- Solution value: number of elements in the union of the chosen sets.
- OPT: maximum number of elements coverable by at most k sets.
- ALG: number of elements covered by the algorithm's selection.

If OPT equals 100 elements and the algorithm covers 80, the algorithm achieves 80% of the optimal value. Under the convention of a factor at least 1, this is a factor of \(100/80=1.25\)-approximation on that instance.

### 1.3. ALG must be a feasible solution

When evaluating an approximation algorithm, two separate parts must be checked:

1. Does the algorithm always produce a solution satisfying all constraints?
2. Is the value of the feasible solution bounded close to OPT by the required factor?

A ratio guarantee does not replace a proof of feasibility. For example, in Vertex Cover, a vertex set of very small size that misses an edge is not a vertex cover and cannot be used as a solution to prove the ratio.

### 1.4. Why can OPT be hard to compute?

For many NP-hard problems, finding OPT exactly may require time growing very rapidly with input size if P differs from NP. Approximation algorithms avoid having to find an exact optimal solution, while still providing a provable guarantee.

In practice, OPT is often unknown when running the algorithm. It is the reference quantity in definitions and proofs. We can use a lower bound or upper bound on OPT to prove the ratio without needing to compute OPT exactly for each input.

## 2. Approximation ratio for minimization problems

For minimization problems, every feasible solution has a cost at least equal to the optimum:

\[
\operatorname{ALG}(I)\ge\operatorname{OPT}(I)
\]

When \(\operatorname{OPT}(I)>0\), the approximation ratio on instance I is:

\[
\rho_{\min}(I)=
\frac{\operatorname{ALG}(I)}{\operatorname{OPT}(I)}
\]

This value is at least 1. The closer the value is to 1, the closer the solution is to the optimum.

An algorithm has an \(\alpha\)-approximation guarantee if:

\[
\forall I,\quad
\operatorname{ALG}(I)\le
\alpha\operatorname{OPT}(I)
\]

where \(\alpha\ge1\) is a constant or parameter explicitly stated in the theorem.

### 2.1. Interpreting the factor

- \(\alpha=1\): the algorithm always finds an optimal solution.
- \(\alpha=1.1\): the cost does not exceed 110% of the optimal cost.
- \(\alpha=2\): the cost does not exceed twice the optimum.
- \(\alpha=5\): the cost does not exceed five times the optimum.

A factor less than or equal to 1 cannot be a general guarantee under the definition above, except for an optimal algorithm with \(\alpha=1\). A factor less than 1 would require the algorithm to return a solution with cost lower than OPT, contradicting the definition of optimality.

### 2.2. Example of computing the ratio

An algorithm finds a path with total weight 54, while the shortest path has weight 45:

\[
\rho_{\min}=\frac{54}{45}=1.2
\]

The algorithm costs 20% more than the optimum. On this instance, it satisfies the bound 1.2; to call the entire algorithm a 1.2-approximation, one must prove that this bound holds for all valid input instances.

### 2.3. Relative error for minimization problems

The relative error of a minimization solution can be defined as:

\[
\epsilon_{\min}(I)=
\frac{\operatorname{ALG}(I)-\operatorname{OPT}(I)}
{\operatorname{OPT}(I)}
\]

for positive OPT.

Since:

\[
\rho_{\min}=1+\epsilon_{\min}
\]

an \(\alpha\)-approximation algorithm has relative error at most \(\alpha-1\).

For example, a 1.25-approximation guarantee corresponds to an excess cost of at most 25% compared to OPT.

### 2.4. Upper bound on ALG and lower bound on OPT

To prove that a minimization algorithm is an \(\alpha\)-approximation, we usually find:

- An upper bound on the cost of the algorithm's solution.
- A lower bound on the optimal value.

If we prove:

\[
\operatorname{ALG}(I)\le U(I)
\]

and:

\[
\operatorname{OPT}(I)\ge L(I)>0
\]

as well as:

\[
U(I)\le\alpha L(I)
\]

then:

\[
\operatorname{ALG}(I)
\le U(I)
\le\alpha L(I)
\le\alpha\operatorname{OPT}(I)
\]

This is a common proof template. We do not need to know OPT exactly; a sufficiently strong lower bound suffices to prove the guarantee.

## 3. Approximation ratio for maximization problems

For maximization problems, a feasible solution cannot have a value greater than the optimum:

\[
\operatorname{ALG}(I)\le\operatorname{OPT}(I)
\]

If OPT is positive, one can use the achieved fraction:

\[
q_{\max}(I)=
\frac{\operatorname{ALG}(I)}{\operatorname{OPT}(I)}
\]

This value lies between 0 and 1. The closer the value is to 1, the better.

To use an approximation factor \(\alpha\ge1\) consistently with minimization problems, define:

\[
\rho_{\max}(I)=
\frac{\operatorname{OPT}(I)}{\operatorname{ALG}(I)}
\]

when ALG is positive. The algorithm is an \(\alpha\)-approximation if:

\[
\boxed{
\forall I,\quad
\operatorname{ALG}(I)\ge
\frac{\operatorname{OPT}(I)}{\alpha}
}
\]

### 3.1. Interpreting the factor

- \(\alpha=1\): the achieved value equals the optimum.
- \(\alpha=2\): the algorithm achieves at least half of the optimal value.
- \(\alpha=4\): the algorithm achieves at least a quarter of the optimal value.

The closer the factor is to 1, the better. Do not interpret a 2-approximation for maximization as the algorithm achieving double the optimum; that cannot happen for a feasible solution.

### 3.2. Example of computing the achieved fraction

An algorithm selects projects with a total profit of 72, while the optimal profit is 90:

\[
q_{\max}=\frac{72}{90}=0.8
\]

The algorithm achieves 80% of the optimum. Under the convention of a factor at least 1:

\[
\rho_{\max}=\frac{90}{72}=1.25
\]

Therefore, the solution on this instance has a factor of 1.25.

### 3.3. Relative error for maximization problems

The relative error is defined as:

\[
\epsilon_{\max}(I)=
\frac{\operatorname{OPT}(I)-\operatorname{ALG}(I)}
{\operatorname{OPT}(I)}
\]

for positive OPT. Since \(q_{\max}=\operatorname{ALG}/\operatorname{OPT}\), we have:

\[
\epsilon_{\max}=1-q_{\max}
\]

If the algorithm guarantees \(\operatorname{ALG}\ge\operatorname{OPT}/\alpha\), then:

\[
\epsilon_{\max}\le1-\frac1\alpha
\]

For example, a 2-approximation factor guarantees a relative error of at most 50% under this definition.

### 3.4. Lower bound on ALG and upper bound on OPT

To prove a guarantee for a maximization problem, we usually need:

- A lower bound on the value of the algorithm's solution.
- An upper bound on the optimal value.

If:

\[
\operatorname{ALG}(I)\ge L(I)
\]

and:

\[
\operatorname{OPT}(I)\le U(I)
\]

as well as:

\[
L(I)\ge U(I)/\alpha
\]

then:

\[
\operatorname{ALG}(I)
\ge L(I)
\ge U(I)/\alpha
\ge \operatorname{OPT}(I)/\alpha
\]

This is the opposite inequality direction from minimization problems.

## 4. Two ratio conventions and how to avoid confusion

Texts and papers may use two different conventions, especially for maximization problems.

| Objective | Achieved ratio | Factor at least 1 |
|---|---|---|
| Minimization | \(\operatorname{ALG}/\operatorname{OPT}\) | \(\operatorname{ALG}/\operatorname{OPT}\le\alpha\) |
| Maximization | \(\operatorname{ALG}/\operatorname{OPT}\) | \(\operatorname{ALG}/\operatorname{OPT}\ge1/\alpha\) |
| Maximization, reciprocal factor convention | — | \(\operatorname{OPT}/\operatorname{ALG}\le\alpha\) |

When a text says "approximation ratio 0.8" for a maximization problem, it may mean the algorithm achieves 80% of OPT. When another text says "1.25-approximation", it may be using the reciprocal factor. The two statements are equivalent under the same model and solution:

\[
0.8=\frac1{1.25}
\]

### 4.1. How to read a theorem

Before comparing factors, check:

1. Is the problem minimization or maximization?
2. Is the quantity ALG a cost or a value?
3. In what order is the ratio defined?
4. What is the guarantee inequality?
5. Does a factor smaller or larger than 1 mean better under that convention?

The safest way is to write the inequality directly, rather than merely writing "ratio = 2".

### 4.2. Comparing two algorithms

For a minimization problem, an algorithm with factor 1.2 is better than factor 1.5 under worst-case guarantees.

For a maximization problem under the reciprocal factor convention, 1.2 is also better than 1.5 because it guarantees a larger fraction of OPT.

If using the achieved fraction, an algorithm with a 0.8 guarantee is better than 0.67. One must not compare 0.8 with 1.2 without converting to the same convention.

## 5. Multiplicative error and additive error

The approximation ratio is a multiplicative guarantee. It controls deviation proportionally relative to OPT.

An additive guarantee has the form:

- Minimization: \(\operatorname{ALG}\le\operatorname{OPT}+\Delta\).
- Maximization: \(\operatorname{ALG}\ge\operatorname{OPT}-\Delta\).

Here \(\Delta\) is the absolute deviation bound.

### 5.1. Additive error example

Suppose a minimization problem has OPT=100 and the algorithm returns ALG=108. The additive error is 8; the relative error is 8%.

If OPT=10 and ALG=18, the additive error is still 8, but the relative error is 80%. The same absolute deviation has very different meanings depending on the scale of the optimum.

### 5.2. Converting between the two types of guarantees

If OPT has a lower bound \(L>0\), an additive guarantee:

\[
\operatorname{ALG}\le\operatorname{OPT}+\Delta
\]

implies:

\[
\frac{\operatorname{ALG}}{\operatorname{OPT}}
\le1+\frac{\Delta}{L}
\]

because \(\operatorname{OPT}\ge L\).

Conversely, a multiplicative guarantee \(\operatorname{ALG}\le\alpha\operatorname{OPT}\) gives an additive deviation:

\[
\operatorname{ALG}-\operatorname{OPT}
\le(\alpha-1)\operatorname{OPT}
\]

If OPT is not bounded above, the right-hand side is not a uniform additive constant.

### 5.3. Do not confuse approximation error with numerical error

Approximation error comes from the algorithm choosing a solution other than the optimum. Numerical error comes from finite number representation, rounding, floating-point operations, or measurement.

The two types can occur together but must be analyzed separately. A combinatorially 2-approximation algorithm can still be implemented incorrectly due to overflow; an exact floating-point computation does not automatically make a combinatorial solution optimal.

## 6. Case where OPT is 0 or very small

The ratio \(\operatorname{ALG}/\operatorname{OPT}\) for minimization and \(\operatorname{OPT}/\operatorname{ALG}\) for maximization must be examined carefully when the denominator is 0.

### 6.1. Minimization with OPT equal to 0

If OPT=0 and all feasible costs are non-negative, an algorithm with a multiplicative guarantee:

\[
\operatorname{ALG}\le\alpha\operatorname{OPT}
\]

must return ALG=0. If the algorithm returns a positive cost, no finite factor satisfies the inequality on that instance.

This can be handled in one of the following ways:

- Prove that the algorithm recognizes and returns the optimal answer on all instances with OPT=0.
- Restrict the class of instances considered so that OPT is positive.
- Use an additive guarantee if the problem allows and state the absolute deviation clearly.
- Define the degenerate case separately.

Do not divide by 0 and report a finite ratio.

### 6.2. Maximization with OPT equal to 0

If OPT=0 and feasible values are non-negative, every feasible solution has value 0. The inequality:

\[
\operatorname{ALG}\ge\operatorname{OPT}/\alpha
\]

becomes ALG≥0 and encounters no division issue in inequality form. However, the reciprocal ratio OPT/ALG can still be 0/0 if ALG=0.

Therefore, defining a guarantee via inequalities is generally safer than defining it purely via quotients.

### 6.3. Very small OPT

Even when OPT is positive, a very small value can make the ratio sensitive to measurement errors or fixed costs. One needs to specify the units and value domain of the objective, and avoid conclusions based on an unstable quotient when the denominator is near 0.

### 6.4. Objective function can be negative

Standard definitions of approximation factor typically assume non-negative objective values or properly normalized ones. If the objective can be negative, multiplying by \(\alpha\) can reverse the meaning of comparisons and the ratio factor loses its usual interpretation.

For objectives with negative values, one should transform them to non-negative form via a valid transformation or use another explicitly stated error definition. One should not mechanically apply \(\operatorname{ALG}\le\alpha\operatorname{OPT}\).

## 7. Proving approximation guarantees via bounds

An approximation theorem needs to prove both feasibility and quality.

### 7.1. Template for minimization problems

We want to prove:

\[
\operatorname{ALG}(I)\le\alpha\operatorname{OPT}(I)
\]

One strategy is:

1. Construct a feasible solution.
2. Upper-bound the cost of the algorithm's solution.
3. Find a lower bound for OPT.
4. Compare the two bounds to deduce the factor.

For example, if:

\[
\operatorname{ALG}(I)\le2L(I)
\]

and:

\[
L(I)\le\operatorname{OPT}(I)
\]

then:

\[
\operatorname{ALG}(I)\le2\operatorname{OPT}(I)
\]

### 7.2. Template for maximization problems

We want to prove:

\[
\operatorname{ALG}(I)\ge
\operatorname{OPT}(I)/\alpha
\]

One strategy is:

1. Construct a feasible solution.
2. Prove that the value of the algorithm's solution is at least L.
3. Upper-bound OPT by U.
4. Prove \(L\ge U/\alpha\).

Then:

\[
\operatorname{ALG}\ge L\ge U/\alpha
\ge\operatorname{OPT}/\alpha
\]

### 7.3. Using dual bounds

Some problems allow constructing lower and upper bounds simultaneously. If the two bounds are close enough, we can prove algorithm quality without finding OPT exactly.

For example, a feasible solution to a minimization problem gives an upper bound on OPT, while a feasible dual in linear programming can give a lower bound. If the algorithm's solution does not exceed a fixed factor times the lower bound, we obtain an approximation guarantee.

### 7.4. Feasibility and quality are two theorems

A complete proof usually has two propositions:

- **Feasibility:** the algorithm always returns a solution in \(\mathcal{F}(I)\).
- **Quality:** the objective value of that solution satisfies the approximation inequality.

If either is missing, the algorithm cannot yet be called an approximation algorithm for the problem under consideration.

## 8. Minimization example: Vertex Cover 2-approximation

Vertex Cover is the problem of choosing the fewest vertices such that every edge has at least one selected endpoint. This problem is NP-hard on general graphs, but has a simple 2-approximation algorithm.

### 8.1. Algorithm based on maximal matching

A matching is a set of edges that pairwise share no vertices. A maximal matching is a matching to which no other edge can be added while preserving the property of pairwise disjoint vertices. A maximal matching is not necessarily a matching with the largest number of edges.

Algorithm:

1. Initialize an empty matching M.
2. Scan the uneliminated edges.
3. When encountering an edge with both endpoints unused, add that edge to M.
4. Eliminate from further choices all edges sharing an endpoint with the chosen edge.
5. After finishing, put both endpoints of each edge in M into set C.
6. Return C.

Pseudocode:

    APPROX-VERTEX-COVER(G):
        M = empty set

        for each edge (u, v) in E:
            if u and v are not endpoints of an edge in M:
                add (u, v) to M

        C = empty set
        for each edge (u, v) in M:
            add u and v to C

        return C

### 8.2. Feasibility

Because M is a maximal matching, there is no remaining edge with both endpoints outside the endpoints of M. If such an edge remained, we could add it to M, contradicting maximality.

Set C contains both endpoints of every edge in M. Consider any edge e:

- If e belongs to M, both endpoints of e are in C.
- If e does not belong to M, since M is maximal, e must share at least one endpoint with an edge in M. That shared endpoint was added to C.

Therefore every edge is covered, and C is a valid vertex cover.

### 8.3. Lower bound for OPT

The edges in M pairwise share no vertices. A vertex cover must choose at least one endpoint of each edge in M.

Since the edges of M are disjoint, a chosen vertex cannot simultaneously cover two different edges in M. Therefore:

\[
\operatorname{OPT}(G)\ge|M|
\]

### 8.4. Upper bound for ALG

The algorithm selects two endpoints of each edge in M. Because M is a matching, the endpoints do not overlap, so:

\[
|C|=2|M|
\]

Combining with the lower bound:

\[
|C|=2|M|
\le2\operatorname{OPT}(G)
\]

Hence:

\[
\boxed{
\operatorname{ALG}(G)\le2\operatorname{OPT}(G)
}
\]

The algorithm is a 2-approximation.

### 8.5. Complexity

If edges are scanned once and matched vertices are marked, the algorithm can be implemented in:

\[
O(|V|+|E|)
\]

time and \(O(|V|)\) auxiliary memory, excluding the graph representation. This is polynomial time, suitable for large graphs.

### 8.6. Meaning of the proof

The key point is not that a maximal matching has optimal size. We only need any maximal matching:

- It produces a vertex cover solution of size 2|M|.
- Every optimal vertex cover needs at least |M| vertices.

These two bounds are enough to deduce the ratio 2. This is a classic example of using an easily computed quantity as a lower bound for OPT.

## 9. Minimization example: Metric TSP 2-approximation

The Traveling Salesperson Problem (TSP) asks for a tour of minimum total weight that visits each vertex exactly once and returns to the starting point.

In Metric TSP, distances satisfy:

- Non-negativity.
- Symmetry.
- Distance from a vertex to itself is 0.
- Triangle inequality: \(d(u,w)\le d(u,v)+d(v,w)\).

We have a 2-approximation algorithm based on a minimum spanning tree (MST).

### 9.1. The double-tree algorithm

1. Compute a minimum spanning tree T of the complete graph under the metric distances.
2. Double every edge of T to form an Eulerian multigraph.
3. Find an Euler tour in the multigraph.
4. Follow the Euler tour, but when encountering an already visited vertex, skip the repeated visit and shortcut directly to the next unvisited vertex.
5. Return to the starting vertex.

Shortcutting is valid thanks to the triangle inequality.

### 9.2. MST is no more expensive than OPT

Removing any single edge from an optimal TSP tour yields a spanning tree. Since the MST is a spanning tree of minimum total weight:

\[
w(T)\le\operatorname{OPT}_{TSP}
\]

### 9.3. Doubling the tree

Doubling every edge of T creates a connected multigraph in which every vertex has even degree. Therefore, an Euler tour exists.

The total weight of the Euler tour is:

\[
2w(T)
\]

### 9.4. Shortcutting does not increase cost

When skipping already visited vertices, the segment passing through intermediate vertices is replaced by a direct edge between the two remaining vertices. The triangle inequality ensures the direct edge is no longer than the replaced path.

After shortcutting, we have a tour visiting each vertex exactly once with total weight at most \(2w(T)\).

It follows that:

\[
\operatorname{ALG}_{TSP}
\le2w(T)
\le2\operatorname{OPT}_{TSP}
\]

Thus, double-tree is a 2-approximation algorithm for Metric TSP.

### 9.5. The metric condition is essential

If distances do not satisfy the triangle inequality, shortcutting can increase the cost enormously. The 2-approximation proof relies directly on the metric property; it cannot be applied verbatim to general TSP.

## 10. Maximization example: Greedy for Max Coverage

Max Coverage asks to choose at most k sets from a family of subsets to maximize the number of distinct covered elements.

The greedy algorithm at each step chooses the set that increases the number of newly covered elements the most.

### 10.1. Algorithm

Let C be the union of chosen sets, initially empty. For at most k iterations:

1. For each unchosen set, compute the number of new elements it adds to C.
2. Choose the set with the largest increase.
3. Update C.
4. Stop when k sets have been chosen or no positive increase remains.

Pseudocode:

    GREEDY-MAX-COVERAGE(U, S, k):
        C = empty set
        A = empty collection

        repeat at most k times:
            choose S_j maximizing |S_j - C|
            if |S_j - C| == 0:
                break
            add S_j to A
            C = C union S_j

        return A

### 10.2. The coverage function is monotone and submodular

Define:

\[
f(A)=\left|\bigcup_{S_j\in A}S_j\right|
\]

Function f is monotone: adding a set does not decrease the number of covered elements.

Function f also has the diminishing marginal returns property (submodular): if \(A\subseteq B\), then for a set S:

\[
f(A\cup\{S\})-f(A)
\ge
f(B\cup\{S\})-f(B)
\]

The reason is that when more sets have already been selected, the number of new elements S can add can only decrease.

### 10.3. Marginal gain analysis

Let \(A_i\) be the set of choices after i greedy iterations, and \(f(A_i)\) be the number of elements currently covered.

Let \(O\) be an optimal choice consisting of at most k sets. At step i, the number of optimal elements not yet covered is:

\[
f(O\cup A_i)-f(A_i)
\]

By monotonicity of f:

\[
f(O\cup A_i)\ge f(O)=\operatorname{OPT}
\]

By submodularity, the marginal gain of the optimal union can be bounded by the sum of marginal gains of each set in O. Because O has at most k sets, there exists at least one set in O whose marginal gain is at least:

\[
\frac{\operatorname{OPT}-f(A_i)}{k}
\]

Greedy chooses the set with the largest marginal gain among all sets, so greedy's increase in iteration i+1 is at least this value.

Therefore:

\[
f(A_{i+1})-f(A_i)
\ge
\frac{\operatorname{OPT}-f(A_i)}{k}
\]

### 10.4. Solving the recurrence

Rearranging terms:

\[
\operatorname{OPT}-f(A_{i+1})
\le
\left(1-\frac1k\right)
(\operatorname{OPT}-f(A_i))
\]

Repeating k times:

\[
\operatorname{OPT}-f(A_k)
\le
\left(1-\frac1k\right)^k
\operatorname{OPT}
\]

It follows that:

\[
f(A_k)\ge
\left(1-\left(1-\frac1k\right)^k\right)
\operatorname{OPT}
\]

Because:

\[
\left(1-\frac1k\right)^k\le e^{-1}
\]

we obtain:

\[
\boxed{
f(A_k)\ge(1-1/e)\operatorname{OPT}
}
\]

Greedy achieves at least about 63.2% of the optimal value. Under the reciprocal factor convention for maximization, the factor is:

\[
\alpha=\frac{1}{1-1/e}
\]

approximately 1.582.

### 10.5. Complexity

If marginal gains of each set are recomputed directly in each iteration, it may take O(kmN) inspection operations in a simple implementation, with m sets and N elements. Using a data structure to mark covered elements and update remaining counts can reduce practical cost.

The approximation guarantee comes from monotonicity and submodularity, not merely from greedy picking a set that looks best at each step.

## 11. PTAS and FPTAS

A fixed approximation factor is not the only option. Some problems have algorithms that allow the user to choose the desired accuracy.

### 11.1. PTAS

A Polynomial-Time Approximation Scheme (PTAS) takes a parameter \(\epsilon>0\). For each fixed \(\epsilon\), it returns a solution:

- Minimization: \(\operatorname{ALG}\le(1+\epsilon)\operatorname{OPT}\).
- Maximization: \(\operatorname{ALG}\ge(1-\epsilon)\operatorname{OPT}\), under a commonly used convention for schemes.

The runtime is polynomial in the input size n when \(\epsilon\) is fixed, but the exponent or constant factor can depend strongly on \(1/\epsilon\).

A PTAS allows arbitrarily close accuracy when accepting runtime that grows with \(\epsilon\).

### 11.2. FPTAS

A Fully Polynomial-Time Approximation Scheme (FPTAS) has runtime polynomial in both:

- Input size n.
- \(1/\epsilon\).

This is a stronger guarantee than PTAS. Every FPTAS is a PTAS, but not every PTAS is an FPTAS.

### 11.3. Comparison table

| Feature | PTAS | FPTAS |
|---|---|---|
| Accuracy parameter | \(\epsilon>0\) | \(\epsilon>0\) |
| Quality guarantee | Approaches optimum as \(\epsilon\) decreases | Similar |
| Runtime in n | Polynomial for each fixed epsilon | Polynomial |
| Runtime in \(1/\epsilon\) | Can grow super-polynomially | Polynomial |
| Relationship | Approximation scheme | PTAS that is stronger in runtime |

### 11.4. Practical implications

If a solution is needed within a time limit, we can choose a larger epsilon so the algorithm runs faster. If high accuracy is needed, a smaller epsilon usually increases runtime.

One must read the exact theorem of each scheme: some results use \(1+\epsilon\) for minimization, while others use \(1-\epsilon\) for maximization. One should not change the convention without updating the formula.

## 12. Approximation ratios and computational complexity

A useful approximation algorithm needs both properties:

1. Produce a feasible solution.
2. Run in appropriate time relative to input size and accuracy parameter.

A brute-force algorithm finding the optimal solution has ratio 1 but may not be able to run on large inputs. A very fast algorithm that only guarantees a huge factor may not be useful for the application.

### 12.1. Polynomial time

For a fixed factor \(\alpha\), we usually care whether the algorithm runs in polynomial time in the input encoding size.

For example:

\[
O(n^2),\quad O(n^3),\quad O(n^4)
\]

are all polynomial in n. An algorithm running in \(O(2^n)\) time is not polynomial time.

### 12.2. Approximation factor and hardness

For some problems, simple constant-factor approximation algorithms exist. For other problems, achieving a better factor can be significantly harder.

An approximation result usually includes:

- The algorithm and how the solution is constructed.
- Feasibility guarantee.
- Approximation factor.
- Time and memory analysis.
- Input conditions.
- Possibly lower bounds showing the factor cannot be improved under a certain complexity assumption.

### 12.3. Do not equate quality with speed

Two algorithms may both run in polynomial time yet have different approximation factors. Conversely, an algorithm with a factor close to 1 may run significantly slower.

When choosing an algorithm, consider solution quality, input size, runtime, memory, and implementation cost.

## 13. Empirical evaluation of approximation algorithms

Theoretical guarantees apply to every instance in the stated model. Benchmarks show how an algorithm behaves on a specific dataset.

### 13.1. Quantities to record

For each instance I, one can record:

- Input size and parameters.
- Feasibility of the solution.
- Value of ALG.
- Value of OPT if known exactly.
- Lower bound or upper bound of OPT if not known exactly.
- Approximation ratio or ratio interval inferred from bounds.
- Runtime and memory.
- Number of runs and how results are aggregated.

### 13.2. When OPT is unknown

For NP-hard problems, it is often impossible to compute OPT exactly for large inputs. One can use:

- Lower bounds from relaxation or duality.
- Upper bounds from another feasible solution for minimization problems.
- Lower bounds from another feasible solution for maximization problems.
- Exact solutions on small instances for calibration.
- An optimization solver within a time limit, accompanied by optimality status or gap.

One must clearly state whether the ratio uses exact OPT or a bound. If only a bound is available, do not report it as an exact ratio.

### 13.3. Checking feasibility

A solution with a good objective value that violates constraints must be counted as a failure. A benchmark should have an independent checker to verify the constraints of each solution.

### 13.4. Fair comparison

When comparing multiple algorithms:

- Use the same input instances.
- Use the same objective function convention.
- Use the same stopping conditions.
- Record parameters and random seeds.
- Separate preprocessing time if needed.
- Report both worst cases and result distributions.
- Do not select only instances favorable to one algorithm.

## 14. Common mistakes

1. **Using the same inequality direction for minimization and maximization.** Minimization needs ALG at most alpha OPT; maximization needs ALG at least OPT/alpha.
2. **Confusing a factor of 2 for maximization with double OPT.** It means achieving at least half of OPT under the reciprocal factor convention.
3. **Comparing factors under two different conventions.** Convert them to the same inequality form.
4. **Forgetting to prove feasibility.** A solution violating constraints is not an approximate solution.
5. **Using ALG/OPT when OPT is 0.** Use inequalities or handle the degenerate case separately.
6. **Ignoring the non-negativity assumption.** Standard multiplicative factors require an appropriate value domain.
7. **Confusing additive error with multiplicative error.** A fixed absolute deviation does not imply a fixed ratio.
8. **Using a greedy solution without proof.** Choosing locally best does not automatically guarantee near-global optimality.
9. **Using bounds in the wrong direction.** Minimization needs an upper bound on ALG and lower bound on OPT; maximization needs a lower bound on ALG and upper bound on OPT.
10. **Claiming a factor from a single instance.** An algorithm guarantee must hold for all instances in the considered class.
11. **Confusing maximal with maximum.** A maximal matching does not necessarily have the maximum size; the 2-approximation proof for Vertex Cover only needs a maximal matching.
12. **Ignoring the metric condition of TSP.** The double-tree proof relies on the triangle inequality.
13. **Omitting the constraint k in Max Coverage.** The greedy guarantee is proved for the limit of choosing at most k sets.
14. **Confusing PTAS with FPTAS.** FPTAS must be polynomial in both n and \(1/\epsilon\).
15. **Reporting estimated OPT as an exact value.** Distinguish optimal solutions, bounds, and intervals.
16. **Equating algorithmic error with floating-point error.** The two sources of error must be checked separately.

## 15. Procedure for presenting an approximation guarantee

When writing or checking an approximation theorem, follow these steps:

1. **Identify the objective.** Minimization or maximization problem?
2. **Define instance I.** State the data and constraints.
3. **Define the feasible set.** Specify which solutions are accepted.
4. **Define the objective function.** State the quantity being optimized.
5. **Define ALG and OPT.** Both must be on the same instance and in the same units.
6. **Choose the ratio convention.** Write the explicit formula for minimization or maximization.
7. **Check the OPT = 0 case.** State how it is handled.
8. **Prove feasibility.** Prove that the algorithm always returns a valid solution.
9. **Find the necessary bounds.** Lower bound for OPT in minimization; upper bound for OPT in maximization.
10. **Compare the bounds.** Deduce the factor alpha or achieved fraction.
11. **Analyze time and memory.** Use input encoding size and parameters.
12. **State assumptions.** Such as metric graph, non-negative weights, or limit k.
13. **Evaluate empirically.** Record ALG, OPT or bounds, and the corresponding ratio.
14. **Distinguish error types.** Multiplicative error, additive error, and numerical error.
15. **State the complete theorem.** Include quantifiers over all instances in the considered domain.

### 15.1. Template for minimization problems

> For every instance I in the stated input class, algorithm A returns a feasible solution with cost satisfying
>
> \[
> \operatorname{ALG}_A(I)\le
> \alpha\operatorname{OPT}(I),
> \]
>
> where \(\alpha\ge1\) is a constant. The algorithm runs in polynomial time in the input size.

### 15.2. Template for maximization problems

> For every instance I in the stated input class, algorithm A returns a feasible solution with value satisfying
>
> \[
> \operatorname{ALG}_A(I)\ge
> \frac{\operatorname{OPT}(I)}{\alpha},
> \]
>
> where \(\alpha\ge1\) is a constant. The algorithm runs in polynomial time in the input size.

If the guarantee holds only in expectation, replace ALG with the appropriate expectation and explicitly state the probabilistic model. If there is an additive error, include the constant and state the condition of independence from the input.

## 16. Self-check exercises

### Exercise 1: Minimization ratio

A minimization problem has OPT=40 and an algorithm returns ALG=50. What is the ratio on this instance?

**Answer:**

\[
50/40=1.25
\]

The algorithm's cost equals 125% of the optimum, i.e., a 25% excess.

### Exercise 2: Minimization guarantee

An algorithm satisfies \(\operatorname{ALG}\le3\operatorname{OPT}\). What approximation algorithm is it?

**Answer:**

A 3-approximation algorithm for a minimization problem, provided it always returns a feasible solution.

### Exercise 3: Maximization fraction

OPT=120 and an algorithm achieves ALG=90. What is the fraction of optimal value achieved?

**Answer:**

\[
90/120=0.75
\]

The algorithm achieves 75% of the optimal value.

### Exercise 4: Maximization factor

With OPT=120 and ALG=90, what is the reciprocal factor under the at-least-1 convention?

**Answer:**

\[
120/90=4/3\approx1.333
\]

### Exercise 5: Interpreting a 2-approximation for maximization

What does a 2-approximation algorithm for a maximization problem guarantee?

**Answer:**

It returns a feasible solution with value at least \(\operatorname{OPT}/2\), i.e., at least 50% of the optimal value.

### Exercise 6: Minimization relative error

An algorithm has a factor of 1.1 for a minimization problem. What is the maximum guaranteed relative error?

**Answer:**

\[
1.1-1=0.1=10\%
\]

### Exercise 7: Maximization relative error

A maximization algorithm guarantees achieving at least 80% of OPT. What is the maximum relative error?

**Answer:**

\[
1-0.8=0.2=20\%
\]

### Exercise 8: OPT equal to 0

For a non-negative minimization problem, if OPT=0, what does the guarantee ALG≤2OPT require ALG to be?

**Answer:**

ALG≤0. Since ALG is non-negative, we must have ALG=0.

### Exercise 9: Bounds for minimization

We know ALG≤30 and OPT≥15. Can we deduce that the algorithm is a 2-approximation on this instance?

**Answer:**

Yes:

\[
ALG\le30=2\cdot15\le2OPT
\]

### Exercise 10: Bounds for maximization

We know ALG≥40 and OPT≤80. Can we deduce that the algorithm achieves at least half of OPT?

**Answer:**

Yes:

\[
ALG\ge40\ge OPT/2
\]

### Exercise 11: Vertex Cover

A maximal matching has 12 edges. The algorithm selects both endpoints of each edge. What is the size of the returned vertex cover and what is the lower bound on OPT?

**Answer:**

The returned set has 24 vertices; every vertex cover must contain at least one endpoint of each matching edge, so OPT≥12. Therefore ALG≤2OPT.

### Exercise 12: Metric TSP condition

Why does the double-tree algorithm need the triangle inequality?

**Answer:**

When skipping visited vertices and directly connecting the two remaining vertices, the triangle inequality ensures the shortcut edge is no longer than the path through intermediate vertices.

### Exercise 13: Greedy Max Coverage

What property does Greedy Max Coverage look for when choosing a set in each iteration?

**Answer:**

It chooses the set that increases the number of newly covered elements the most compared to the union of already selected sets.

### Exercise 14: Max Coverage guarantee

What guarantee does Greedy Max Coverage with a limit of choosing k sets achieve?

**Answer:**

\[
ALG\ge(1-1/e)OPT
\]

i.e., at least about 63.2% of the optimal value.

### Exercise 15: PTAS and FPTAS

What is the runtime difference between PTAS and FPTAS?

**Answer:**

PTAS is polynomial in the input size for each fixed epsilon; FPTAS is polynomial in both the input size and \(1/\epsilon\).

### Exercise 16: Additive and multiplicative error

A minimization algorithm always satisfies ALG≤OPT+5. Can we conclude it is a 1.05-approximation?

**Answer:**

No without a positive lower bound for OPT. The deduced ratio is \(ALG/OPT\le1+5/OPT\), which can be large when OPT is small.

## 17. Conclusion on approximation ratios for minimization and maximization problems

The approximation ratio compares the value of a feasible solution with the optimal value on the same instance. For minimization problems, an \(\alpha\)-approximation algorithm must satisfy:

\[
\operatorname{ALG}(I)\le
\alpha\operatorname{OPT}(I)
\]

For maximization problems under the reciprocal factor convention, the algorithm must satisfy:

\[
\operatorname{ALG}(I)\ge
\operatorname{OPT}(I)/\alpha
\]

where \(\alpha\ge1\). Minimization uses an upper bound for ALG and a lower bound for OPT; maximization uses a lower bound for ALG and an upper bound for OPT. Always check feasibility before evaluating quality.

Multiplicative error differs from additive error and from numerical rounding error. The case where OPT is 0 must be handled using inequalities or a separate definition instead of dividing by 0. The Vertex Cover, Metric TSP, and Max Coverage examples show how to construct solutions, find bounds, and prove approximation factors.

PTAS and FPTAS allow tuning accuracy via the parameter epsilon, but their guarantees and time complexities must be read carefully. When reporting results, state the ratio convention, problem assumptions, ALG, OPT or substitute bounds, feasibility, factor, and runtime.
