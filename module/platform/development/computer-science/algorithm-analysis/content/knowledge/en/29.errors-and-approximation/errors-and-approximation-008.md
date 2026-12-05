# Analyzing via lower bounds on optimum and bounding excess cost

When evaluating an approximation algorithm, we often know the cost of the solution found by the algorithm without knowing the exact optimal cost. A lower bound on the optimal value helps narrow that unknown gap. Combining a feasible solution with a valid lower bound lets us construct a certified interval, bound excess cost, and sometimes prove an approximation guarantee without knowing the optimal solution.

This lesson belongs to the **Error and Approximation** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. In that context, one must distinguish lower bounds on the optimal value from runtime lower bounds: this lesson focuses on the objective value of solutions, distance to the optimum, and error of approximate solutions.

## 1. Optimization problem and optimal value

An optimization problem consists of:

- A set of representable candidate solutions.
- Constraints determining which solutions are feasible.
- An objective function measuring the cost or benefit of each feasible solution.
- The goal of finding the feasible solution with the best value.

For a minimization problem, we seek a solution with minimum cost:

\[
OPT(I)=\min_{S\in\mathcal F(I)} c_I(S),
\]

where \(I\) is the input, \(\mathcal F(I)\) is the set of feasible solutions, and \(c_I(S)\) is the cost of solution \(S\).

For a maximization problem:

\[
OPT(I)=\max_{S\in\mathcal F(I)} v_I(S),
\]

where \(v_I(S)\) is the obtained value.

Notation \(OPT\) usually refers to the objective value of an optimal solution, while an optimal solution is an object attaining that value. If multiple solutions are equally optimal, the value \(OPT\) is still a unique number.

In many combinatorial problems, finding an optimal solution is hard or takes huge time. An approximation algorithm returns a feasible solution \(S_A\), whose value can be computed directly. We need a way to evaluate solution quality without having to re-solve the optimization problem.

## 2. Lower bounds and upper bounds on the optimal value

For a minimization problem:

- A lower bound \(LB\) satisfies \(LB\le OPT\).
- A feasible solution with cost \(U\) produces an upper bound \(OPT\le U\).

Therefore:

\[
\boxed{LB\le OPT\le U.}
\]

For a maximization problem, the inequality direction reverses:

- A feasible solution with value \(L\) gives \(L\le OPT\).
- An upper bound \(UB\) gives \(OPT\le UB\).

Thus:

\[
\boxed{L\le OPT\le UB.}
\]

The two bounds form an interval containing the optimal value. If both endpoints of the interval are equal, we have proved the exact optimal value.

| Problem type | From a feasible solution | From an analytical bound |
|---|---|---|
| Minimization | Solution cost is an upper bound | Lower bound does not exceed OPT |
| Maximization | Solution value is a lower bound | Upper bound is at least OPT |

Do not flip the inequality direction merely because a value is called a "good bound". The direction of a bound always depends on whether the problem is minimization or maximization.

## 3. Optimality certification interval

Suppose a minimization problem has a feasible solution of cost \(U\) and a lower bound \(LB\). Then:

\[
LB\le OPT\le U.
\]

The width of the certification interval is:

\[
\boxed{\Delta=U-LB.}
\]

Since \(OPT\ge LB\), the actual excess cost of the solution under consideration is:

\[
E=U-OPT.
\]

We do not know \(OPT\), yet we have:

\[
0\le E=U-OPT\le U-LB=\Delta.
\]

Thus, \(\Delta\) is a computable upper bound for the absolute excess cost. It may be larger than the true error because the lower bound may not be tight.

For a maximization problem, if a feasible solution has value \(L\) and the upper bound is \(UB\), then:

\[
L\le OPT\le UB
\]

and the missing value gap is:

\[
0\le OPT-L\le UB-L.
\]

The width \(UB-L\) is an upper bound for the amount of value that the current solution has not yet achieved.

## 4. Numerical example of excess cost

An algorithm solving a minimization problem returns a solution with cost \(U=125\). A relaxation or structural proof yields a lower bound \(LB=100\).

We have:

\[
100\le OPT\le125.
\]

The true excess cost is \(125-OPT\), which is not yet known exactly. However:

\[
0\le125-OPT\le125-100=25.
\]

Therefore, one can state with certainty that the algorithm's solution has an excess cost of at most 25 units.

If a better lower bound is later found, such as \(LB=118\), then:

\[
118\le OPT\le125
\]

and excess cost is at most 7. The feasible solution did not change, yet the evidence of solution quality improved substantially.

This shows that evaluation quality depends on both the found solution and the tightness of the lower bound.

## 5. Lower bounds must be proved

An estimate smaller than the current solution is not necessarily a valid lower bound. To use \(LB\) for certification, one must prove that every feasible solution has a value at least \(LB\) in a minimization problem.

Common sources of lower bounds:

1. Structural constraints: every solution must select at least a certain number of objects.
2. Resource counting: each selected object can satisfy only a limited amount of demand.
3. Problem relaxation: dropping some constraints or allowing more flexible solutions to create an easier problem.
4. Linear programming duality: a feasible dual solution provides a lower bound for the corresponding minimization problem.
5. Mathematical inequalities: using sums, averages, theorems, or combinatorial relations to bound the objective value.
6. Subproblem bounds: splitting the problem into parts where each part has a known bound, then combining via a valid sum or maximum.

Empirical results on a few inputs can suggest a bound, but do not replace a proof across all inputs in the required guarantee scope.

## 6. Lower bounds from problem relaxation

Relaxation is the method of replacing the original problem with one having a broader feasible solution set or weaker constraints, such that the optimal value of the new problem yields a bound for the original problem.

For a minimization problem, if:

- Every feasible solution to the original problem remains valid in the relaxed problem.
- The objective function is preserved on original solutions.
- The relaxed problem permits additional solutions.

then:

\[
\mathcal F_{\text{original}}\subseteq\mathcal F_{\text{relaxed}}
\]

and therefore:

\[
\min_{x\in\mathcal F_{\text{relaxed}}}c(x)
\le
\min_{x\in\mathcal F_{\text{original}}}c(x).
\]

The optimal value of the relaxation is a lower bound for the optimal value of the original problem.

Intuition: when allowing more choices, a minimization problem can achieve a smaller or equal cost. Thus the solution of the easier problem cannot have a higher cost than the optimum of the original problem.

For maximization problems, relaxing by expanding the solution set typically yields an upper bound, since adding choices cannot decrease the maximum value.

## 7. Example: relaxing integer variables to linear

Consider an item-selection problem with binary variables:

\[
x_i\in\{0,1\},
\]

where \(x_i=1\) means selecting item \(i\). A minimization model may have the form:

\[
\min \sum_i c_i x_i
\]

with covering constraints and \(x_i\in\{0,1\}\).

We relax the integrality condition to:

\[
0\le x_i\le1.
\]

Fractional values like \(x_i=0.4\) are permitted in the relaxed problem, even though they do not correspond to a valid integer choice of the original problem.

Since the relaxed set contains all integer solutions, the linear optimal value does not exceed the integer optimal value:

\[
OPT_{LP}\le OPT_{IP}.
\]

Therefore \(OPT_{LP}\) is a lower bound for the integer minimization problem. A feasible integer solution produced by a rounding algorithm provides an upper bound. The two values form a certification interval.

Relaxation does not guarantee that the LP solution itself is a valid solution to the original problem. A rounding or solution-construction step is needed to obtain an upper bound.

## 8. Lower bounds from linear programming duality

A linear programming model can have a dual problem. The weak duality theorem states that for a pair of feasible primal and dual solutions, the dual objective value does not exceed the primal objective value in the corresponding standard minimization case.

Example of the relaxed set cover problem:

\[
\begin{aligned}
\min\quad & \sum_j c_jx_j\\
\text{s.t.}\quad & \sum_{j:i\in S_j}x_j\ge1
&&\text{for every element }i,\\
&x_j\ge0.
\end{aligned}
\]

A corresponding dual form is:

\[
\begin{aligned}
\max\quad & \sum_i y_i\\
\text{s.t.}\quad & \sum_{i\in S_j}y_i\le c_j
&&\text{for every set }S_j,\\
&y_i\ge0.
\end{aligned}
\]

Every feasible dual solution \(y\) provides:

\[
\sum_i y_i\le OPT_{LP}\le OPT_{IP}.
\]

Thus the dual objective sum is a verifiable lower bound. When a feasible integer solution of cost \(U\) is available, we have:

\[
\sum_i y_i\le OPT_{IP}\le U.
\]

The strong duality theorem states that when a linear program is feasible and has a finite optimal value, the optimal values of the primal and dual problems are equal. However, for integer problems, the LP value can still be lower than the integer optimum.

## 9. Concrete example: lower bound for Vertex Cover

In the Vertex Cover problem, the input is an undirected graph \(G=(V,E)\). We must select a vertex set \(C\subseteq V\) such that each edge has at least one endpoint in \(C\), while minimizing \(|C|\).

A matching is a set of edges pairwise sharing no endpoints. If a matching has \(k\) edges, every vertex cover must select at least one endpoint for each edge. Since matching edges share no endpoints, these selections must be distinct vertices.

It follows that:

\[
|C|\ge k
\quad\Longrightarrow\quad
OPT\ge k.
\]

Therefore, the size of any matching is a lower bound for the optimal vertex cover size. A maximal matching or maximum-cardinality matching can yield a better bound, yet even a suboptimal matching remains a valid lower bound.

If using a maximal matching in the sense that no edge can be added while preserving disjointness, taking both endpoints of every matching edge creates a vertex cover of size \(2k\). Indeed, if an edge remained with both endpoints unchosen, that edge could be added to the matching, contradicting maximality.

We have:

\[
LB=k,\qquad U=2k.
\]

Hence:

\[
LB\le OPT\le U,\qquad
\frac{U}{LB}\le2
\]

when \(k>0\). This is a proof of a factor-2 approximation guarantee for this algorithm.

## 10. Computing absolute excess cost

For a minimization problem, denote:

- \(U\): cost of the feasible solution found by the algorithm.
- \(LB\): proven lower bound.
- \(OPT\): unknown optimal cost.

True absolute excess cost:

\[
E_{\text{abs}}=U-OPT.
\]

We cannot compute this directly without knowing \(OPT\), yet we have:

\[
0\le E_{\text{abs}}\le U-LB.
\]

The quantity:

\[
\boxed{E_{\text{cert}}=U-LB}
\]

is called the certification gap or upper bound on absolute error.

Example:

- Feasible solution cost \(U=84\).
- Lower bound \(LB=72\).
- Optimal cost lies in interval \([72,84]\).
- True excess cost lies in interval \([0,12]\).

We can state that the solution has excess cost at most 12, but cannot state with certainty that excess cost equals exactly 12.

If \(U=LB\), absolute error is 0 and the feasible solution is optimal.

## 11. Relative error and choice of denominator

Relative error typically expresses the difference relative to a reference scale. However, there are multiple denominator conventions. One must clearly state the convention before comparing.

For a minimization problem with \(0<LB\le OPT\le U\), a conservative bound for relative error compared to the optimum is:

\[
\frac{U-OPT}{OPT}
\le
\frac{U-LB}{LB}.
\]

The right-hand side uses only known or proven values. Therefore:

\[
\boxed{
\varepsilon_{\text{rel}}
=\frac{U-LB}{LB}
}
\]

is an upper bound for the relative excess cost compared to \(OPT\), provided \(LB>0\).

Some solvers use a relative gap normalized by the upper bound:

\[
g_U=\frac{U-LB}{\max(1,|U|)}
\]

or use denominator \(|U|\) when \(U\ne0\). This is a convention measuring interval width relative to the current solution value; one should not automatically equate it with the upper bound \((U-OPT)/OPT\). When reporting, state the exact denominator and purpose of the metric.

If \(LB=0\), division by \(LB\) is undefined. Then one can report absolute error \(U-LB\), or use another meaningful positive scale and state the convention clearly. Do not add a small constant to the denominator without explanation.

## 12. Approximation ratio for minimization problems

An approximation algorithm has factor \(\rho\ge1\) for a minimization problem if for every valid input:

\[
c(S_A)\le\rho\cdot OPT.
\]

Since \(LB\le OPT\), we have:

\[
\frac{c(S_A)}{OPT}
\le
\frac{c(S_A)}{LB}.
\]

Therefore, if it is proved that:

\[
\boxed{\frac{U}{LB}\le\rho,}
\]

then the algorithm has a factor-\(\rho\) approximation guarantee.

This is a very common use of lower bounds: the feasible solution provides upper bound \(U\), while the lower bound provides a safe denominator to prove the ratio.

For example, if \(U=90\) and \(LB=60\), we have \(U/LB=1.5\). Thus:

\[
\frac{U}{OPT}\le1.5.
\]

We can conclude the solution is no more expensive than 1.5 times the optimal solution. There is no need to know \(OPT\) exactly.

## 13. Approximation ratio for maximization problems

For a maximization problem, let \(L\) be the feasible solution value and \(UB\) be an upper bound:

\[
L\le OPT\le UB.
\]

A common convention for approximation factor \(\rho\ge1\) is:

\[
L\ge\frac{OPT}{\rho},
\]

equivalent to:

\[
\frac{OPT}{L}\le\rho
\]

when \(L>0\).

Since \(OPT\le UB\), it suffices to prove:

\[
\boxed{\frac{UB}{L}\le\rho.}
\]

For example, an algorithm finds value \(L=40\), while the upper bound is \(UB=52\). Then \(OPT/L\le52/40=1.3\), so the solution achieves at least \(1/1.3\) of the optimal value.

Some texts use ratio \(L/OPT\) instead of \(OPT/L\). The two representations are equivalent, yet the convention must be stated clearly to avoid reversing the direction.

## 14. Converting certification gap into percentages

For a minimization problem with \(LB>0\), if \(U=125\), \(LB=100\), then:

\[
\varepsilon_{\text{rel}}
=\frac{125-100}{100}=0.25=25\%.
\]

This proves the relative excess cost of the solution does not exceed 25% compared to the optimum.

If using denominator \(U\), we get:

\[
g_U=\frac{125-100}{125}=20\%.
\]

The two numbers do not contradict each other; they measure against two different denominators. The 20% figure expresses interval width relative to the current solution, while 25% is a conservative bound for excess cost relative to the optimum.

When tabulating algorithm comparisons, do not mix the two conventions in the same column without notes.

## 15. Loose lower bounds and tight lower bounds

A lower bound \(LB_1\) is said to be better than \(LB_2\) for a minimization problem on the same input if:

\[
LB_1\ge LB_2
\]

and both do not exceed \(OPT\).

Example:

- Bound A: \(LB_A=50\).
- Bound B: \(LB_B=63\).
- Feasible solution: \(U=70\).

Bound B is tighter, yielding interval \([63,70]\) instead of \([50,70]\). Certified absolute error drops from 20 to 7.

A tight bound is not necessarily easy to compute. It may require solving an expensive relaxation, finding a large matching, solving a dual problem, or combining multiple inequalities. In practical evaluation, consider both the cost of computing the bound and the benefit gained.

## 16. Combining multiple lower bounds

If there are multiple valid lower bounds \(LB_1,LB_2,\ldots,LB_k\) for the same minimization problem, we can take:

\[
LB=\max_i LB_i.
\]

The maximum among the bounds still does not exceed \(OPT\), and is usually tighter than each individual bound.

Example:

\[
LB_1=42,\quad LB_2=47,\quad LB_3=45.
\]

We choose \(LB=47\).

For a maximization problem, if there are multiple valid upper bounds, take:

\[
UB=\min_i UB_i.
\]

This is a safe combination because every \(UB_i\) is at least \(OPT\).

Do not take the average of bounds without proving that the average preserves the required inequality direction. Taking the max of lower bounds and min of upper bounds has a direct guarantee.

## 17. Bounds from subproblems

Sometimes a problem can be divided into parts. Adding bounds requires attention to independence or overlap among the parts.

If an optimal solution must pay a distinct cost of at least \(a_i\) for each part \(i\), and those costs are not double-counted, we can deduce:

\[
OPT\ge\sum_i a_i.
\]

If each part can share resources, adding directly can count a cost multiple times and yield an invalid bound. Then one can take the maximum bound:

\[
OPT\ge\max_i a_i,
\]

or a resource-allocation argument is needed to avoid double-counting.

For example, if a schedule must complete two groups of jobs in parallel, the total duration of the longest group is a lower bound on completion time. Yet adding the durations of the two groups can be wrong if they can run concurrently on different resources.

Principle: each unit of cost used in a bound proof must be accounted for in a way that cannot be bypassed or double-counted by a feasible solution.

## 18. Lower bounds in branch-and-bound

Branch-and-bound finds optimal solutions by maintaining:

- The best feasible solution currently available, called the incumbent.
- Nodes representing unexplored solution regions.
- A lower bound for each node in a minimization problem.

Suppose the incumbent has cost \(U\). A node has lower bound \(LB_{\text{node}}\). Every complete solution extending from that node has cost at least \(LB_{\text{node}}\).

If:

\[
LB_{\text{node}}\ge U,
\]

then no solution in that branch is better than the incumbent. We can prune the branch without losing a better optimal solution.

For maximization problems, use an upper bound for nodes and an incumbent of value \(L\). If a node's upper bound does not exceed \(L\), the branch can be pruned.

An invalid bound can cause the algorithm to discard a branch containing an optimal solution. Therefore, correctness of the bound proof is part of the correctness of the entire algorithm.

## 19. Lower bounds and optimality certification

For a minimization problem:

- A feasible solution of cost \(U\) proves \(OPT\le U\).
- A valid lower bound \(LB\) proves \(LB\le OPT\).

If:

\[
U=LB,
\]

then:

\[
LB\le OPT\le U=LB
\quad\Longrightarrow\quad
OPT=U.
\]

The found feasible solution is optimal.

This is an independently verifiable certificate if we can verify:

1. The presented solution satisfies all constraints.
2. The objective value of the solution is computed accurately.
3. The lower bound is generated from a valid argument or certificate.

In linear programming, a feasible primal solution and a feasible dual solution with the same objective value serve as an optimality certificate. For integer problems, additional conditions or proofs are needed because relaxed solutions can be fractional.

## 20. The certification gap is not always the true error

Suppose the certification interval is:

\[
LB=80,\qquad U=100.
\]

We only know:

\[
80\le OPT\le100.
\]

It could be that \(OPT=99\), in which case the true error is only 1. It could also be that \(OPT=81\), in which case the true error is 19. Available data does not distinguish the two cases.

Therefore:

- \(U-LB=20\) is an upper bound on the absolute error.
- \(U-OPT\) is the actual, yet unknown, absolute error.
- Do not call the certification gap the actual error unless \(LB=OPT\) or additional information is available.

When writing reports, phrase it as "certified excess cost is at most 20" rather than "the algorithm has an excess of exactly 20".

## 21. Certification gap and solution quality

Two algorithms may return solutions with the same cost yet come with different lower bounds.

| Algorithm | Solution cost \(U\) | Lower bound \(LB\) | Absolute error bound |
|---|---:|---:|---:|
| A | 100 | 70 | 30 |
| B | 100 | 92 | 8 |

Both found solutions of the same cost. However, algorithm B provides stronger evidence that the solution is near-optimal.

Conversely, an algorithm may find a better solution yet have a weaker lower bound. In that case, both ends of the interval must be examined simultaneously.

A good report should present:

- Feasible solution value.
- Corresponding lower or upper bound.
- Certification interval.
- Error metric and chosen denominator.
- Time to compute the solution and time to compute the bound.

## 22. Lower bounds and integrality gap

In integer programming, linear relaxation typically produces value \(OPT_{LP}\) as a lower bound for integer minimization \(OPT_{IP}\):

\[
OPT_{LP}\le OPT_{IP}.
\]

The ratio:

\[
\frac{OPT_{IP}}{OPT_{LP}}
\]

when the denominator is positive, measures the discrepancy caused by the relaxation allowing fractional solutions. Over a class of inputs, the supremum of this ratio is commonly called the integrality gap of the relaxation.

One must distinguish:

- **Certification gap of a single run:** the difference between the current feasible solution and the bound.
- **Integrality gap of a relaxation:** the difference between the integer optimum and the relaxed optimum, considered on an input or the worst case of an input class.

A relaxation with a small integrality gap is often useful for designing approximation algorithms. Yet if the gap is large, knowing the LP solution alone is insufficient to guarantee that the integer solution is near-optimal.

## 23. From lower bounds to approximation algorithms

An approximation proof usually has the structure:

1. Construct a feasible solution \(S_A\).
2. Evaluate cost \(U=c(S_A)\).
3. Prove lower bound \(LB\le OPT\).
4. Prove the relationship \(U\le\rho LB\).
5. Deduce:

\[
U\le\rho LB\le\rho OPT.
\]

Therefore:

\[
\boxed{c(S_A)\le\rho OPT.}
\]

The crucial requirement is that the lower bound must be valid for every input in the theorem's scope, and solution \(S_A\) must be feasible. If either condition is missing, the approximation ratio conclusion is not guaranteed.

## 24. Example: minimum spanning tree as a lower bound for traveling salesperson tour

Consider the symmetric traveling salesperson problem on a complete graph with non-negative weights satisfying the triangle inequality. We need to find a tour visiting each city exactly once and returning to the starting point with minimum total cost.

A Hamiltonian cycle with one edge removed forms a spanning tree. Since a minimum spanning tree (MST) has cost no greater than any spanning tree:

\[
MST\le OPT_{TSP}.
\]

Therefore the MST cost is a lower bound for the optimal tour.

Double-tree algorithm:

1. Find an MST.
2. Double every edge of the MST to obtain a connected Eulerian graph.
3. Find an Euler tour.
4. Skip previously visited cities, using the triangle inequality to shortcut.

The cost of the Euler tour before shortcutting is \(2MST\). Shortcutting does not increase cost due to the triangle inequality. Hence:

\[
U\le2MST\le2OPT_{TSP}.
\]

The algorithm is a factor-2 approximation.

If the MST has cost 100 and the tour found by the algorithm has cost 170, we have:

\[
100\le OPT_{TSP}\le170.
\]

Absolute excess cost is at most 70, and the ratio of solution cost to the optimum is at most \(170/100=1.7\). The general theoretical guarantee remains factor 2; the concrete upper bound on this input shows a stronger certification.

## 25. Lower bounds from counting and structure

Solving a relaxation is not always necessary. Many lower bounds arise from the fact that every solution must meet a minimum requirement.

Examples:

- A vertex cover must touch every edge in a matching.
- A schedule must process all jobs on a single machine; total job duration is a lower bound for makespan.
- A path must traverse regions separated by at least a specific total distance.
- A solution must pick enough items to satisfy total demand.

For single-machine scheduling, if jobs have durations \(p_1,\ldots,p_n\) and cannot run concurrently on the same machine, the minimum completion time satisfies:

\[
C_{\max}\ge\sum_{i=1}^{n}p_i.
\]

If there are \(m\) identical machines, another bound is:

\[
C_{\max}\ge\frac{\sum_i p_i}{m}.
\]

Additionally, completion time cannot be less than the duration of the longest job:

\[
C_{\max}\ge\max_i p_i.
\]

Combining:

\[
LB=\max\left(
\frac{\sum_i p_i}{m},
\max_i p_i
\right).
\]

This is a valid lower bound for makespan. If a feasible schedule has time \(U\), we can certify excess time is at most \(U-LB\).

## 26. Lower bounds from inequalities and resource allocation

A common technique is to assume a solution has cost less than some value and prove that it cannot satisfy all constraints.

For example, if a system must transmit a total of \(D\) data units over a link with maximum rate \(R\), completion time is at least:

\[
T\ge\frac{D}{R}.
\]

If a fixed latency \(d\) must also be paid at least once, we have:

\[
T\ge d+\frac{D}{R}
\]

in a model where latency and data transmission occur sequentially as assumed.

With multiple links or parallel transfers, one must identify bottlenecks, data flows, and overlap possibilities. One cannot add independent latencies if the system can execute concurrently.

A good lower bound often comes from identifying mandatory resources: total work, capacity, number of selections, forced paths, or smallest bottlenecks.

## 27. Randomized lower bounds and confidence

In some problems, inputs or algorithms contain randomness. Lower bounds can apply:

- For all inputs.
- In expectation over a distribution.
- With probability at least \(1-\delta\).

Do not convert an expected bound into a per-run guarantee. If one only proves:

\[
\mathbb E[LB]\le OPT
\]

then one must check the exact model and meaning of the expectation before using it to construct a certification interval for a specific run.

A per-input certificate usually requires a bound value computed and verified on that exact input. If a bound only has a probability of being valid, the report must state the failure probability and theorem conditions.

## 28. Additive error and multiplicative error

Two common guarantee forms:

**Additive error:**

\[
c(S_A)\le OPT+\alpha
\]

for minimization problems, with \(\alpha\ge0\).

**Multiplicative error:**

\[
c(S_A)\le(1+\varepsilon)OPT
\]

with \(\varepsilon\ge0\).

Additive error is suitable when cost units have direct meaning and do not vary too widely across inputs. Multiplicative error is suitable when the scale of the optimal value varies by input.

From lower bound \(LB\), we have:

\[
c(S_A)-OPT\le U-LB.
\]

If \(LB>0\), we also have:

\[
\frac{c(S_A)}{OPT}
\le\frac{U}{LB}.
\]

Thus the same certification interval can produce both additive and multiplicative guarantees.

## 29. When the optimal value is 0 or can be negative

Approximation ratios require caution when \(OPT=0\), \(LB=0\), or the objective can be negative.

If \(OPT=0\), the ratio \(U/OPT\) is undefined. Then additive error may be a more suitable quantity:

\[
U-OPT=U.
\]

If objective values can be negative, ratio inequalities may not retain their usual meaning. For example, dividing two negative numbers can invert intuition about "near-optimal". One must convert the objective using a valid transformation, or use additive gaps and normalize by a predefined positive scale.

A report should not state a ratio when the denominator is 0 or when the sign of the objective renders the ratio meaningless.

## 30. The cost of obtaining bounds is also part of the algorithm

A very tight bound that takes a long time to compute may not be useful in a budget-constrained environment.

When comparing methods, record:

- Time to produce a feasible solution.
- Time to compute each bound.
- Memory required for the relaxation or dual problem.
- Cost of updating bounds in branch-and-bound.
- Number of nodes pruned thanks to bounds.
- Width of the certification interval over time.

One algorithm may find solutions quickly yet have weak bounds; another may find solutions more slowly yet have very tight bounds. Depending on the goal, we can stop when the certification interval is small enough instead of continuing to search for the exact optimum.

## 31. Early stopping by error threshold

Suppose a minimization problem has bound \(LB\) and feasible solution \(U\). If additive error is required to be at most \(\alpha\), we can stop when:

\[
U-LB\le\alpha.
\]

If relative error is required to be at most \(\varepsilon\) and \(LB>0\), stop when:

\[
\frac{U-LB}{LB}\le\varepsilon.
\]

This is a certified stopping condition. When satisfied, every optimal value still possible in the interval guarantees error within the set threshold.

Example:

- \(LB=950\).
- \(U=970\).
- Additive error threshold is 25.

Since \(970-950=20\le25\), we can stop and report that excess cost is at most 20.

If stopping merely after 10 minutes without a valid bound, we only have a solution found in 10 minutes, with no error certificate.

## 32. Practical procedure for building a certification interval

For a minimization problem, execute in order:

1. Explicitly write the feasible solution set and objective function.
2. Run the algorithm to find a feasible solution.
3. Check all constraints of the solution.
4. Compute exact cost \(U\).
5. Choose a method to generate a lower bound.
6. Prove the bound \(LB\le OPT\).
7. Check \(LB\le U\); if not, there is an error in the solution, bound, or calculation.
8. Compute interval \([LB,U]\).
9. Compute additive error \(U-LB\).
10. If \(LB>0\), compute relative error bound \((U-LB)/LB\).
11. If needed, compute approximation factor \(U/LB\).
12. Record time and memory to produce both the solution and the bound.

For maximization problems, swap roles to feasible solution \(L\), upper bound \(UB\), interval \([L,UB]\), additive error \(UB-L\), and factor \(UB/L\) when \(L>0\).

## 33. Checking data consistency

For minimization problems, we must have:

\[
LB\le OPT\le U.
\]

If reporting \(LB>U\), at least one component is invalid:

- The solution is infeasible.
- The objective function was computed wrongly.
- The lower bound is incorrect.
- The two values use two different versions of the problem.
- Units or conversion factors are inconsistent.

For maximization problems, we must have:

\[
L\le OPT\le UB.
\]

If \(L>UB\), re-check all evidence as well.

Do not manually reorder the two numbers to make the interval look valid. The direction of the inequality is part of the proof.

## 34. Result report template

A concise yet verifiable report should have the form:

~~~text
Loại bài toán: Tối thiểu hóa
Nghiệm khả thi: S_A
Chi phí nghiệm U: 125
Cận dưới LB: 100
Nguồn cận: giá trị đối ngẫu khả thi
Khoảng chứa OPT: [100, 125]
Cận sai số tuyệt đối: 25
Cận sai số tương đối so với OPT: 25%
Cận tỷ lệ nghiệm / OPT: 1.25
Thời gian tìm nghiệm: ...
Thời gian tính cận: ...
~~~

In the template above, the 25% relative error bound is computed by \((U-LB)/LB\), and is only valid when \(LB>0\). If using a different normalization convention, state the corresponding formula.

## 35. Common mistakes

- **Confusing a lower bound with the best known solution:** a lower bound must be proved not to exceed the optimum, whereas a feasible solution gives an upper bound in minimization problems.
- **Reversing the inequality direction:** maximization and minimization problems use opposite bound directions.
- **Calling the certification gap the true error:** \(U-LB\) only upper-bounds the error, unless the lower bound equals the optimum.
- **Using an empirical bound as a mathematical bound:** observed data does not prove an inequality for all solutions.
- **Using the wrong denominator when computing relative error:** state clearly whether normalizing by \(LB\), \(U\), or another quantity.
- **Dividing by a lower bound of 0:** the ratio is undefined; use additive error or another explained scale.
- **Summing bounds of subproblems with overlapping cost parts:** this can double-count resources and make the bound invalid.
- **Rounding before comparing bounds:** numerical error can invalidate branch pruning or optimality conclusions; use controlled precision and tolerances.
- **Forgetting the cost of computing bounds:** a better bound that is too expensive can worsen total runtime.
- **Confusing integrality gap with single-run gap:** one refers to the relaxation, the other to the interval between current solution and bound.
- **Using probabilistic guarantees as deterministic guarantees:** state probability, distribution, and conditions of applicability.
- **Ignoring solution feasibility:** a low objective value is not an upper bound if the solution violates constraints.

## 36. Self-check

**Question 1.** For a minimization problem, what bound on \(OPT\) does a feasible solution of cost \(U\) create?

**Answer:** \(OPT\le U\), because the optimum cannot be worse than a feasible solution.

**Question 2.** If a lower bound \(LB\le OPT\) is available, how is the excess cost of a solution of cost \(U\) bounded?

**Answer:** \(0\le U-OPT\le U-LB\). The gap \(U-LB\) is an upper bound on the absolute error.

**Question 3.** Why does LP relaxation give a lower bound in an integer minimization problem?

**Answer:** Relaxation expands the solution set by allowing fractional solutions. Minimizing over a larger set has a value no greater than the integer optimum.

**Question 4.** For vertex cover, why is the size of a matching a lower bound?

**Answer:** Each edge in the matching needs at least one selected endpoint, and edges share no endpoints so distinct vertices are needed.

**Question 5.** If \(U=90\), \(LB=60\), what minimization approximation factor is certified?

**Answer:** \(U/LB=1.5\), therefore \(U/OPT\le1.5\).

**Question 6.** When does a certification interval prove a solution is optimal?

**Answer:** When the lower bound and the feasible solution cost are equal, \(LB=U\).

**Question 7.** Can bounds of multiple subproblems be summed in all cases?

**Answer:** No. One must prove the cost parts are independent or not double-counted; if resources are shared, addition may be invalid.

**Question 8.** If \(LB=0\), should \((U-LB)/LB\) be used as relative error?

**Answer:** No, because the denominator is 0. Report absolute error or use another positive scale with a clearly stated convention.

## Conclusion

Lower bounds on the optimal value enable evaluating approximate solutions even when the optimal solution is unknown. For minimization problems, a feasible solution yields an upper bound \(U\), a valid lower bound creates interval \([LB,U]\), and \(U-LB\) upper-bounds absolute excess cost. When \(LB>0\), the ratio \(U/LB\) certifies an approximation factor; for maximization problems, use a feasible solution as a lower bound and an upper bound to construct the corresponding interval. Relaxation, duality, matching, resource counting, and structural inequalities are common ways to construct bounds. A bound is only valuable when proved, verifiable, and applied to the right model. Good reports state the solution, bound, error formula, bound computation cost, and scope of guarantee.
