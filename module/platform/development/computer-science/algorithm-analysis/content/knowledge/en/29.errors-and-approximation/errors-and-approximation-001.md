# Feasible solutions, optimal values, and quality metrics

When an algorithm solves an optimization problem, three questions need to be answered separately: whether the result satisfies all constraints, how good the objective value is, and what metric we use to compare it with the optimal solution. A candidate solution with a very attractive objective value that violates capacity, deadlines, or validity conditions is not yet a solution to the original problem. Conversely, a feasible candidate solution may be completely valid yet still far from the optimal value.

Distinguishing these three concepts is the foundation of approximation analysis. It helps us evaluate algorithms accurately, prove quality guarantees, compare heuristics, and report experimental results without mistaking a valid candidate solution for a good one.

This lesson belongs to the **Error and Approximation** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

## Learning objectives

After this lesson, you can:

- Model the feasible solution set using the problem's constraints.
- Distinguish a specific solution, an objective value, and the optimal value.
- Explain why feasibility must be checked before measuring quality.
- Use upper bounds, lower bounds, and optimality gaps to evaluate solutions.
- Compute absolute error, relative error, and approximation ratio.
- Distinguish metrics for minimization and maximization problems.
- Recognize cases where a ratio is unsuitable, such as OPT equal to 0 or negative objective values.
- Prove that an algorithm producing a feasible solution has a 2-approximation guarantee for Vertex Cover.

## 1. Modeling an optimization problem

An optimization problem typically consists of a decision domain, constraints, and an objective function.

Let x be a candidate solution. The constraints can be written in the form:

~~~text
g_i(x) <= 0,  i = 1, ..., p
h_j(x)  = 0,  j = 1, ..., q
x thuộc miền D
~~~

The feasible solution set is the set of all candidate solutions that satisfy every condition:

~~~text
F = {x thuộc D | g_i(x) <= 0 và h_j(x) = 0 với mọi i,j}
~~~

The objective function f(x) assigns a value to each candidate solution. A minimization problem seeks the feasible candidate solution with the smallest value:

~~~text
OPT = min { f(x) | x thuộc F }
~~~

A maximization problem replaces min with max:

~~~text
OPT = max { f(x) | x thuộc F }
~~~

In many texts, OPT denotes the optimal value; a solution achieving that value is denoted x*. When there are multiple optimal solutions, the set of optimal solutions is argmin or argmax.

### 1.1. A solution and its value are two different objects

- **Solution x:** a specific candidate plan, such as a chosen set of vertices, a schedule, or a path.
- **Value f(x):** the number obtained when evaluating the candidate solution with the objective function.
- **Optimal value OPT:** the best value across the entire feasible solution set.
- **Optimal solution x*:** a feasible candidate solution that achieves exactly OPT.

Two different solutions can have the same objective value. Conversely, two candidate solutions with different objective values can still both be feasible.

### 1.2. Example: selecting projects within a budget limit

A team has a budget of 10 units and three projects:

| Project | Cost | Value gained |
| --- | ---: | ---: |
| A | 6 | 10 |
| B | 5 | 8 |
| C | 4 | 6 |

We choose a set of projects S such that the total cost does not exceed 10 and the total value is maximized:

~~~text
F = {S | sum(cost(i), i in S) <= 10}
f(S) = sum(value(i), i in S)
OPT = max {f(S) | S thuộc F}
~~~

Choosing A and B gives a total value of 18 but a cost of 11, so this plan does not belong to F. We must not call 18 the quality of a feasible solution to the budget problem. Choosing A and C has cost 10 and value 16; this is a feasible solution. Choosing B and C has cost 9 and value 14; also feasible.

In this example, the plan A+C is optimal with value 16. The plan B+C is feasible but inferior. The plan A+B has an objective value higher than 16 under pure addition, but it violates the constraint and is therefore rejected.

## 2. Feasibility comes first

A candidate plan is only considered a solution to the problem when it satisfies all constraints. Depending on the problem, constraints may include:

- Resource limits: total weight, RAM capacity, or budget.
- Structural constraints: every edge must be covered, a path must connect two specific vertices.
- Timing constraints: jobs must finish before their deadlines.
- Domain constraints: integer, binary, non-negative variables, or membership in a specified set.
- Logical constraints: one choice implies or excludes another choice.

If a candidate plan violates even a single mandatory constraint, it does not belong to set F. Having a very good objective value does not make that violation disappear.

### 2.1. Checking feasibility independently of quality

A feasibility checker takes a candidate plan x and determines whether x belongs to F. The checker can be built directly from the specification:

~~~text
function is_feasible(solution):
    if any required constraint is violated:
        return false
    return true
~~~

Only after confirming feasibility do we evaluate f(x). For minimization problems, smaller values are generally better; for maximization problems, larger values are generally better.

Separating these two steps makes debugging clear. If a candidate plan fails, we know whether it is a constraint violation or merely low solution quality.

### 2.2. Hard constraints and soft constraints

Hard constraints must be satisfied in every valid solution. Soft constraints can be represented by a penalty term in the objective function or allowed to be violated within specified limits.

For example, a schedule not exceeding the number of machines is a hard constraint. A preference to avoid overtime can be a soft constraint, represented by a penalty cost. If a soft requirement is converted into a penalty, a plan that violates it can still be feasible under the new model. The chosen model must be clearly stated.

One must not arbitrarily treat a hard constraint as soft just to make a candidate plan's objective value look nicer.

### 2.3. Approximate feasibility

In numerical optimization or continuous optimization, rounding errors may cause an approximate solution to slightly violate constraints. One can define an ε-feasible solution, such as:

~~~text
g_i(x) <= epsilon_i
~~~

This is a different concept from an exact feasible solution. When reporting, one must state the allowed tolerance, units, normalization method, and which constraints are relaxed. One should not call an ε-feasible solution feasible under the original constraints if ε is nonzero and actual violations are accepted.

## 3. Optimal value and special cases

The optimal value is the benchmark for measuring quality, but we need to determine whether it exists and is finite.

### 3.1. Problems with no feasible solution

If F is empty, the problem is infeasible. In that case, there is no candidate plan to evaluate with the objective function, and OPT is not an ordinary finite value. The algorithm needs to report infeasible or provide a certificate of infeasibility if the model supports it.

A program that returns an objective number whose corresponding plan violates constraints does not solve an infeasible problem.

### 3.2. Unbounded problems

A minimization problem is unbounded below if f(x) can be made arbitrarily small within F. Then the infimum may be -∞ and no finite optimal value exists. Similarly, a maximization problem can be unbounded above.

In this case, it makes no sense to say a solution has a ratio close to a finite OPT. Before evaluating approximation, one must confirm that the problem has feasible solutions and a finite optimal value.

### 3.3. Unattained infimum or supremum

With a non-closed continuous domain or an objective function without properties guaranteeing extremum attainment, a tightest lower bound may exist without any solution achieving it. Then one uses infimum for minimization or supremum for maximization.

For example, minimizing f(x)=x on the domain 0 < x < 1 has an infimum of 0, but no feasible x achieves the value 0. One can find solutions with values arbitrarily close to 0, but there is no optimal solution in the sense of attaining the min.

### 3.4. Multiple optimal solutions

If multiple plans achieve OPT, the algorithm does not need to return a specific pre-selected solution. Any x* in argmin or argmax is an optimal solution. When comparing solutions, secondary criteria such as stability, simplicity, or interpretability may be needed; secondary criteria must be explicitly stated.


## 4. Upper bounds, lower bounds, and optimality gap

In many problems, we do not know OPT exactly. Nevertheless, we may have a feasible solution and a theoretical bound to bracket the optimal value within an interval.

### 4.1. Minimization problems

Suppose the goal is to reduce cost. Every feasible solution x satisfies:

~~~text
OPT <= f(x)
~~~

Therefore, a feasible solution provides an **upper bound** for OPT. If we can also prove L <= OPT, then:

~~~text
L <= OPT <= U
~~~

where U = f(x) is the cost of the current feasible solution. The lower bound L can come from a relaxation, a mathematical proof, duality, or a combinatorial lower bound.

### 4.2. Maximization problems

With a maximization objective, every feasible solution x satisfies:

~~~text
f(x) <= OPT
~~~

A feasible solution provides a **lower bound** for OPT. If an upper bound U is available, we have:

~~~text
L <= OPT <= U
~~~

Here L = f(x) is the value of the feasible solution, while U is the proven upper bound.

### 4.3. Optimality gap

Given two bounds L and U, the absolute gap is:

~~~text
gap_abs = U - L
~~~

The smaller the gap, the narrower the interval containing OPT. A standard reporting practice is to state L, U, and gap_abs, rather than merely saying "the solution is near-optimal".

If L > 0 in a minimization problem, a solution with cost U satisfies:

~~~text
(U - OPT) / OPT <= (U - L) / L
~~~

If U > 0 in a maximization problem, a solution with value L satisfies:

~~~text
(OPT - L) / OPT <= (U - L) / U
~~~

These normalized expressions require a positive denominator. If the bound or OPT can be 0 or negative, use absolute error or a well-defined appropriate normalization.

### 4.4. Example of bracketing the optimal value

A minimization problem has a feasible solution of cost U = 120 and it is proven that OPT >= 100. Then:

~~~text
100 <= OPT <= 120
gap_abs = 20
relative_gap <= 20/100 = 20%
~~~

We do not yet know whether the solution is optimal, but we know its cost is at most 20% above the proven lower bound. If the feasible solution is improved to 108 while keeping the lower bound at 100, the absolute gap drops to 8 and the relative error bound drops to 8%.

## 5. Absolute error and relative error

A quality metric must indicate the difference between the solution's value and the optimal value. There are two common normalizations.

### 5.1. Absolute error

For a minimization problem, a feasible solution has cost C and OPT is the optimal value:

~~~text
absolute_error = C - OPT
~~~

For a maximization problem, a feasible solution has value V:

~~~text
absolute_error = OPT - V
~~~

If the feasible solution and OPT are properly defined, these errors are non-negative. Absolute error measures the difference in the original units: currency, seconds, km, number of machines, or number of elements.

### 5.2. Relative error

When OPT is positive, the error can be normalized by the magnitude of the optimal value.

For a minimization problem:

~~~text
relative_error = (C - OPT) / OPT
~~~

For a maximization problem:

~~~text
relative_error = (OPT - V) / OPT
~~~

Relative error is unitless. It helps compare problems with different value scales. A difference of 10 units is large if OPT = 20, but small if OPT = 1,000,000.

### 5.3. Example

Two candidate plans for a minimization problem have a reference optimal value OPT = 200:

| Plan | Cost C | Absolute error | Relative error |
| --- | ---: | ---: | ---: |
| A | 210 | 10 | 5% |
| B | 230 | 30 | 15% |

A is better than B under both metrics. When comparing two problems with different OPT, relative error helps put the difference into proper scale.

### 5.4. When OPT is 0 or near 0

If OPT = 0, relative error has a denominator of 0 and is therefore undefined. If OPT is very close to 0, a small difference in the original units can produce a very large and unstable ratio.

In those cases, report the absolute error, an additive bound ε, or a normalization based on a predefined independent scale. Do not arbitrarily replace the denominator with a small number after seeing the results.

### 5.5. When objective values are negative

Multiplicative ratios are usually defined for non-negative costs or values with a positive denominator. If the objective function can be negative, the expression C/OPT or V/OPT can reverse direction or lose meaning. Shifting the objective function f(x)+K can change the ratio even though the ordering of solutions does not change.

Therefore, for negative objectives or objectives with both negative and positive values, prefer additive gaps, upper/lower bounds, or a metric proven suitable for the value domain. Only use a ratio after clearly stating the conditions and why the normalization does not distort the meaning.

## 6. Approximation ratio for optimization problems

The approximation ratio measures the quality of a feasible solution relative to the optimal solution by a multiplicative factor. How it is written depends on whether the problem is minimization or maximization.

### 6.1. Minimization

With non-negative costs and OPT > 0, an algorithm is a ρ-approximation if every valid input produces a feasible solution x and:

~~~text
f(x) <= rho * OPT
rho >= 1
~~~

The closer ρ is to 1, the better the guarantee. If ρ = 1, the algorithm always achieves the optimum. If ρ = 2, the cost does not exceed twice OPT.

By the definition of relative error:

~~~text
(f(x) - OPT) / OPT <= rho - 1
~~~

### 6.2. Maximization

With non-negative values and OPT > 0, a common convention is that an algorithm achieves ratio ρ if:

~~~text
f(x) >= OPT / rho
rho >= 1
~~~

An equivalent convention lets α = 1/ρ, with 0 < α <= 1, and writes:

~~~text
f(x) >= alpha * OPT
~~~

Under the α convention, the closer α is to 1, the better. Under the ρ convention, the closer ρ is to 1, the better. One must explicitly state which convention is used to avoid confusing "2-approximation" between min and max.

### 6.3. Example comparing min and max

| Problem type | OPT | Algorithm solution | 2-approximation guarantee |
| --- | ---: | ---: | --- |
| Cost minimization | 50 | 90 | 90 <= 2×50, satisfied |
| Value maximization | 50 | 30 | 30 >= 50/2, satisfied |

In the minimization row, a solution with cost 90 must not exceed 100. In the maximization row, a solution must achieve at least 25. Same factor 2, but opposite inequality directions.

### 6.4. Guarantee across all inputs

An algorithm is called a ρ-approximation in the worst case if the guarantee holds for every input in the stated class. A good result on a dataset or on average over a distribution is not sufficient to prove a worst-case guarantee.

If only proved in expectation, one must write "ρ-approximation in expectation". If guaranteed with probability at least 1-δ, one must state the probability and how randomness is taken. Do not omit "in expectation" or "with high probability" when summarizing a theorem.

## 7. Additive guarantees and mixed guarantees

Not every problem suits a multiplicative ratio. An additive guarantee can be clearer in meaning when OPT is 0, near 0, or when objective values can be negative.

### 7.1. Additive guarantee for minimization

An algorithm has an additive guarantee ε if it returns a feasible solution x and:

~~~text
f(x) <= OPT + epsilon
epsilon >= 0
~~~

The solution is within ε cost units of OPT. If the unit is seconds, ε is measured in seconds; if the unit is number of edges, ε is measured in number of edges.

### 7.2. Additive guarantee for maximization

For a maximization problem, if x is feasible, an additive guarantee ε has the form:

~~~text
f(x) >= OPT - epsilon
~~~

The obtained solution loses no more than ε value units compared to the optimum.

### 7.3. Mixed guarantees

Some algorithms have guarantees containing both a multiplicative part and an additive part. For example, for minimization:

~~~text
f(x) <= (1 + epsilon) * OPT + delta
~~~

Here ε controls the relative error when OPT is large, while δ controls the absolute error part when OPT is small. One must state the value domain, the units of δ, and the conditions under which the theorem holds.

### 7.4. Choosing an appropriate metric

| Situation | Metric to consider |
| --- | --- |
| OPT is positive and has a stable scale | Relative error or approximation ratio |
| OPT can be 0 | Absolute error or additive guarantee |
| Objective value can be negative | Additive gap or a proven normalized bound |
| Problem has bounds L and U | Optimality gap and interval [L,U] |
| Randomized algorithm | Expected or high-probability guarantee, stating the model |

There is no single metric suitable for all objective functions. The metric must reflect the meaning of the quantity being optimized.

## 8. Example proof of a 2-approximation algorithm: Vertex Cover

Vertex Cover is a minimization problem on a simple undirected graph G=(V,E). We must choose a vertex set C such that every edge has at least one endpoint in C. The goal is to minimize |C|.

A set C is feasible if:

~~~text
for every edge (u,v) in E:
    u in C or v in C
~~~

Let OPT be the size of the smallest Vertex Cover.

### 8.1. Algorithm based on maximal matching

A matching is a set of edges that pairwise share no endpoints. A matching is maximal if no other edge can be added while preserving the matching property. We construct a maximal matching M by scanning edges and adding an edge if both of its endpoints are currently unmatched. Using an array to mark matched vertices, this scan takes O(V+E) time with an edge list.

Then return all endpoints of the edges in M:

~~~text
C = empty set
M = empty matching
for each edge (u,v) in E:
    if u not in C and v not in C:
        add (u,v) to M
        add u and v to C
return C
~~~

This algorithm produces C consisting of exactly two endpoints for each edge chosen into M. Since M is a matching, edges in M share no endpoints, so |C| = 2|M|.

### 8.2. Proof of feasibility

Suppose there exists an edge (u,v) not covered by C. Then neither u nor v belongs to C. Since every endpoint of edges in M was added to C, u and v are not matched in M.

We could add edge (u,v) to M without causing two edges in the matching to share an endpoint. This contradicts the maximality of M. Therefore, no uncovered edge exists; C is a feasible Vertex Cover.

### 8.3. Proof of the approximation ratio

The edges in the matching M are pairwise disjoint. Every Vertex Cover, including an optimal solution, must choose at least one endpoint of each edge in M. Therefore:

~~~text
OPT >= |M|
~~~

On the other hand, the algorithm selects both endpoints of each edge in M:

~~~text
|C| = 2 * |M| <= 2 * OPT
~~~

Thus, the algorithm returns a feasible solution of size at most twice the optimum. This is a 2-approximation algorithm for Vertex Cover.

### 8.4. Why are both proofs needed?

If we only prove |C| <= 2*OPT without proving that C covers every edge, the result could be small yet not a solution to the problem. If we only prove C is a Vertex Cover without comparing |C| with OPT, we have only proved feasibility correctness, with no quality guarantee.

A complete approximation analysis requires both parts:

1. **Feasibility:** the output belongs to the valid solution set F.
2. **Quality:** the objective value of the output satisfies an inequality relative to OPT.

## 9. Using a relaxation to create bounds

One way to construct optimality bounds is to drop some constraints or relax the solution domain to make the problem easier to solve. The new problem has a solution set containing the original solution set.

Let F be the original solution set and F_relax be the relaxed solution set, with F contained in F_relax.

- For minimization, expanding the feasible set cannot increase the optimal value: OPT_relax <= OPT_original. Thus, the relaxed solution provides a lower bound for the original problem.
- For maximization, expanding the feasible set cannot decrease the optimal value: OPT_relax >= OPT_original. Thus, the relaxed solution provides an upper bound for the original problem.

### 9.1. Example of integer variable relaxation

A problem has binary variables x_i in {0,1}. If we replace this domain with 0 <= x_i <= 1, we allow variables to take fractional values. The relaxed solution set is larger than or equal to the original integer solution set.

For a minimization problem, the relaxed solution has a value no greater than the integer OPT; that is a lower bound. A fractional solution may not be feasible for the integer problem, so it must not be directly treated as the output solution. We can use it as a bound, then round or construct an integer solution and check feasibility.

### 9.2. Gap between a solution and a bound

Suppose a minimization problem has a feasible solution of cost 42 and a relaxation gives a lower bound of 36. Then OPT lies in [36,42], and the absolute gap is at most 6. The ratio U/L = 42/36 = 7/6 indicates that the current solution costs at most 1.167 times OPT.

This is an evidence-based evaluation even when the exact optimal solution is unknown. The tighter the bound, the stronger the conclusion about quality.


## 10. Approximate solutions and relaxed constraints

An approximation algorithm can be designed in two different ways:

- Always return a feasible solution to the original problem, though the objective value may not yet be optimal.
- Return a candidate plan that violates some constraints within a declared limit, while having a guarantee on the objective value.

The second type is often described using bicriteria guarantees or ε-feasible solutions. A clear distinction is needed because a plan that is good in objective value yet violates a hard constraint is not a feasible solution to the original problem.

### 10.1. Quantitative constraint relaxation

Suppose the capacity limit is W. An algorithm might return a plan using at most (1+ε)W capacity and having a better objective value. This is a controlled constraint-violation guarantee, but it is only valid if the application permits that overshoot or the model defines a relaxed capacity.

If the physical system strictly cannot exceed W, this plan cannot be deployed directly. A repair step is needed to restore feasibility, and the impact of the repair step on the objective value must be accounted for.

### 10.2. Repairing a candidate plan into a feasible solution

A heuristic procedure may generate an infeasible plan x and then repair it into x'. When evaluating, one must check:

1. Does x' satisfy all original constraints?
2. Is the repair cost included in the algorithm's runtime?
3. How much does the value f(x') change compared to f(x)?
4. Is there any mathematical guarantee for the quality of x'?

One cannot transfer the quality guarantee of an infeasible plan to x' without proving that the repair step preserves the required inequality.

### 10.3. Numerical tolerances

In floating-point computation, a theoretical constraint such as g(x) <= 0 may be checked using a tolerance τ:

~~~text
g(x) <= tau
~~~

τ must be chosen according to the units and scale of the constraint. If constraints have vastly different magnitudes, using a single shared absolute tolerance may be unreasonable; a relative or normalized tolerance may be needed.

Report the maximum violation value, the tolerance used, and how it is computed. Numerical tolerance only handles computational error; it does not automatically permit violating a business constraint.

## 11. Multiple quality criteria

A real-world problem may care about multiple quantities simultaneously: cost, time, latency, energy, fairness, or reliability. In that case, one solution may be better on one criterion but worse on another.

### 11.1. Composite objective function

One approach is to combine criteria into a weighted objective function:

~~~text
score(x) = w1*f1(x) + w2*f2(x) + ... + wk*fk(x)
~~~

This approach requires normalizing units and choosing weights w_i. If one criterion is measured in milliseconds and another in currency, adding them directly without normalization makes the result dependent on measurement units.

### 11.2. Pareto dominance

A solution x Pareto-dominates y if x is no worse than y on every criterion and strictly better on at least one criterion. Solutions not dominated by any other solution form the Pareto frontier.

If neither of two solutions dominates the other, one cannot say one solution is strictly "better" without stating priorities or weights. Report the criterion vector or Pareto frontier rather than collapsing them into an arbitrary single number.

### 11.3. Quality must go together with feasibility

In multi-objective optimization, the feasible solution region must still be determined first. A candidate plan that violates a budget limit does not become a valid Pareto solution just because it has low latency. Pareto dominance should only be applied over candidate plans within the same declared constraint domain.

## 12. Theoretical guarantees and empirical results

An algorithm can be evaluated via worst-case proofs, expected guarantees, results over an input distribution, or practical benchmarks. These types of evidence answer different questions.

### 12.1. Worst-case guarantees

A worst-case guarantee asserts that the quality inequality holds for every input in the defined domain. For example, the Vertex Cover algorithm above always returns a feasible solution of size at most 2OPT.

### 12.2. Expected or probabilistic guarantees

For a randomized algorithm, one might prove:

~~~text
E[f(x)] <= rho * OPT
~~~

for a minimization problem, or prove that with probability at least 1-δ the output satisfies a quality inequality. One must separate the two statements: good expectation does not necessarily mean every run is good; a high-probability guarantee requires clearly stating δ and the guaranteed event.

Feasibility also needs to be examined separately. An algorithm may always be feasible while the objective value is only guaranteed in expectation; or it may only produce a feasible solution with probability 1-δ. Do not conflate these two probabilities.

### 12.3. Benchmarks do not prove an approximation ratio

If a heuristic produces a solution of cost 105 on a benchmark and the best known solution has cost 100, we can report a 5% difference from the best known solution. However, if 100 has not been proven to be OPT, we cannot conclude that the heuristic has a ratio of 1.05.

One should explicitly state which reference the benchmark uses:

- A proven optimal solution.
- A proven lower or upper bound.
- The best known solution from a solver or other algorithms.
- A reference solution provided by the user or system.

Only a proven OPT or a proven pair of bounds (usually consisting of a feasible solution and an opposite bound) allows constructing a mathematically certified interval containing OPT. A single bound only brackets OPT when a valid bound on the other side already exists. "Best known" may be better than our solution, but is not necessarily optimal.

### 12.4. Reporting experimental results

An evaluation table should separate the columns:

| Input | Feasible? | Objective value | OPT or bound | Gap/ratio | Time | Memory |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| I1 | Yes | 105 | OPT = 100 | 1.05 | 0.8 s | 32 MB |
| I2 | Yes | 84 | 80 <= OPT <= 84 | gap <= 4 | 1.2 s | 40 MB |
| I3 | No | 70 | N/A | N/A | 0.4 s | 28 MB |

The numbers in the table only illustrate how to report. For I3, even though the objective value 70 looks good, the candidate plan is infeasible and thus is not ranked as a valid solution.


## 13. Procedure for evaluating a solution

When an algorithm returns a candidate plan x, evaluate in order:

1. **Check domain:** is x of the right type and in domain D? For example, are integer variables actually integers?
2. **Check constraints:** are all hard conditions satisfied? If satisfied only within a tolerance, state ε clearly.
3. **Compute value:** evaluate f(x) using the same definition and units used in the specification.
4. **Determine optimization direction:** is the problem min or max? Is a larger or smaller value better?
5. **Find the comparison benchmark:** is OPT known exactly, or are only bounds L/U or a best-known solution available?
6. **Choose metric:** absolute error, relative error, approximation ratio, additive guarantee, or optimality gap.
7. **Check metric conditions:** is OPT positive? Can it be 0 or negative? Does the inequality point in the right direction?
8. **Report resources:** time, memory, I/O, and number of runs if the algorithm is randomized.

### Report template

~~~text
Problem: minimize / maximize f(x)
Feasibility: PASS / FAIL / epsilon-feasible
Constraint violation: ...
Candidate objective: ...
Reference: OPT / lower bound / upper bound / best-known
Absolute gap: ...
Relative error or approximation ratio: ...
Guarantee type: worst-case / expected / with probability 1-delta / empirical
Runtime: ...
Memory and I/O: ...
~~~

The report template forces the evaluator to separate feasibility from quality and indicate the certainty level of the reference benchmark.

## 14. Common mistakes

- **Choosing a plan with a good objective that violates constraints:** that plan does not belong to the feasible set of the original problem.
- **Confusing a solution with its value:** x is the candidate plan; f(x) is the number evaluating the plan; OPT is the best value.
- **Not distinguishing min and max:** the inequality direction of the approximation ratio differs.
- **Calling a feasible solution an optimal solution:** feasibility only proves validity, not achieving OPT.
- **Using a ratio when OPT is 0:** relative error or ratio may be undefined.
- **Using a ratio for negative objectives without proof:** division can destroy the meaning of order and distance.
- **Treating the best known solution as OPT:** a reference solution is not necessarily optimal.
- **Proving only quality while forgetting feasibility:** an objective inequality cannot rescue an output that violates constraints.
- **Proving only feasibility without a quality bound:** this is insufficient to call it an approximation algorithm with a specific ratio.
- **Not stating the guarantee type:** worst-case, expected, high-probability, and empirical are not equivalent.
- **Ignoring tolerances:** a solution with minor violations from rounding must be reported under a clear ε standard.
- **Combining multiple objectives arbitrarily:** weights and unit normalization directly affect the result.

## 15. Self-check exercises

### Exercise 1: Distinguishing feasibility and quality

A maximization problem has a constraint that cost must not exceed 10. Plan A has value 30 but cost 12; plan B has value 24 and cost 10. Which plan is a feasible solution?

**Answer hint:** only B is feasible. A has a higher objective value but violates the budget constraint, so it is not a solution to the original problem.

### Exercise 2: Computing error

A minimization problem has OPT = 80. An algorithm returns a feasible solution with cost 92. Compute the absolute error, relative error, and approximation ratio.

**Answer hint:** absolute error = 92-80 = 12; relative error = 12/80 = 15%; ratio = 92/80 = 1.15.

### Exercise 3: Maximization

A maximization problem has OPT = 120. An algorithm returns a feasible value of 90 on this input. What is the approximation ratio of the solution on that input under the ρ convention?

**Answer hint:** we need 90 >= 120/ρ, so ρ = 120/90 = 4/3 for this input. A single result does not prove the algorithm has a ρ-approximation guarantee across all inputs.

### Exercise 4: Optimality bounds

A minimization problem has lower bound L = 45 and feasible solution U = 54. State the interval containing OPT, the absolute gap, and the ratio bound.

**Answer hint:** 45 <= OPT <= 54; absolute gap = 9; U/L = 54/45 = 1.2, so the solution costs at most 1.2 times OPT.

### Exercise 5: Vertex Cover proof

Why is the set of endpoints of a maximal matching a Vertex Cover? Why is its size at most 2OPT?

**Answer hint:** if there were an uncovered edge, both endpoints would be unmatched and that edge could be added to the matching, contradicting maximality. Every vertex cover must select at least one endpoint of each disjoint matching edge, so OPT >= |M|; the algorithm selects 2|M| vertices, hence |C| <= 2OPT.

### Exercise 6: Choosing a metric

A minimization problem can have OPT = 0. Why should one not only report relative error? State an alternative metric.

**Answer hint:** a denominator OPT of 0 makes relative error undefined. One can use absolute error or an additive guarantee f(x) <= OPT+ε.

### Exercise 7: Best known solution

A heuristic returns cost 101; another solver found a solution of cost 100 without proving optimality. Can we assert that the heuristic has an approximation ratio of 1.01?

**Answer hint:** not yet. 100 is only the best known solution, so OPT could be lower. One can report that the heuristic is about 1% worse than the reference solution, but cannot call that a ratio relative to OPT without a proof or appropriate bound.

## Conclusion

A feasible solution is a candidate plan that satisfies all constraints of the problem. The objective value f(x) measures the quality of the plan, while OPT is the best value across the entire feasible set. A plan with an attractive objective value that violates constraints is not a valid solution; a feasible solution is also not automatically an optimal solution.

To evaluate quality, one can use upper/lower bounds, optimality gaps, absolute error, relative error, approximation ratio, or additive guarantees. For minimization problems, a feasible solution gives an upper bound; for maximization, a feasible solution gives a lower bound. Multiplicative ratios require appropriate conditions, typically a positive optimal value; when OPT is 0 or the objective can be negative, additive metrics are usually safer and clearer.

A complete approximation algorithm must prove both: the output is feasible and the objective value lies within the declared bound relative to OPT. The Vertex Cover example using maximal matching produces a feasible solution of size at most 2OPT. When reporting experiments, distinguish proven OPT from best known solutions, state the guarantee type clearly, and also measure runtime, memory, and I/O. Thus, algorithm quality is evaluated with appropriate evidence rather than just a single objective number.
