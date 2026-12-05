# Approximation guarantees versus observed heuristic effectiveness

*Chapter: Error and Approximation*

In many combinatorial optimization problems, finding an exact optimal solution can take too much time when inputs are large. We often use approximation algorithms or heuristics to find a feasible solution in practical time. These two approaches can produce results that look similar, yet the type of evidence regarding solution quality is very different.

An **approximation guarantee** is a mathematical statement proved for every instance within the scope of assumptions. For example, for a minimization problem, an algorithm has a factor-\(\rho\) guarantee if:

\[
\operatorname{cost}(A(I))
\le \rho\,\operatorname{OPT}(I)
\]

for every valid instance \(I\), where \(\operatorname{OPT}(I)\) is the optimal solution cost. A guarantee may include an additive constant or take a probabilistic form, but must state quantifiers and assumptions clearly.

**Observed performance** describes experimental results on a specific set of instances, datasets, configurations, and environments. For instance, a heuristic produces solutions on average only 1.5% above the optimum across 500 tested datasets. This is useful empirical evidence, yet by itself does not prove that every future instance will have a gap of at most 1.5%.

The two concepts are not mutually exclusive. A heuristic can still have a theoretical guarantee if proved; a guaranteed approximation algorithm also needs benchmarking to see how fast it runs and how much better quality it usually achieves than the theoretical bound. One must separate what is proved from what is merely observed.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Distinguishing approximation guarantees from observed performance helps honestly report both theoretical limits and practical quality of algorithms.

## 1. Optimization problems and optimal solutions

An optimization problem consists of:

- A set of valid instances \(I\).
- A feasible solution set \(F(I)\) for each instance.
- An objective function \(c(I,S)\) or \(v(I,S)\) to evaluate solutions.
- The goal of minimizing or maximizing that function.

For a minimization problem:

\[
\operatorname{OPT}(I)
=\min_{S\in F(I)}c(I,S).
\]

For a maximization problem:

\[
\operatorname{OPT}(I)
=\max_{S\in F(I)}v(I,S).
\]

An approximation algorithm must return a feasible solution. A result with a good objective value that violates constraints is not a valid approximate solution, unless the problem allows constraint violations and that guarantee is explicitly defined.

## 2. Approximation guarantees for minimization problems

For a minimization problem, a feasible solution \(A(I)\) has cost at least the optimum:

\[
c(I,A(I))\ge\operatorname{OPT}(I).
\]

Algorithm \(A\) is a \(\rho\)-approximation if:

\[
\boxed{
c(I,A(I))\le\rho\,\operatorname{OPT}(I)
}
\]

for every valid instance \(I\), with \(\rho\ge1\).

For example, a 2-approximation guarantee states that the algorithm never returns a solution with cost greater than twice the optimum. It does not say the algorithm always returns a solution of exactly twice the optimum; on many instances, the actual solution can be much better.

If the algorithm has an additive guarantee:

\[
c(I,A(I))
\le\rho\,\operatorname{OPT}(I)+\beta,
\]

then \(\rho\), \(\beta\), and the applicable instance domain must all be stated.

## 3. Approximation guarantees for maximization problems

For a maximization problem, a feasible solution has value not exceeding the optimum:

\[
v(I,A(I))\le\operatorname{OPT}(I).
\]

A common convention calls \(A\) a \(\rho\)-approximation if:

\[
\boxed{
v(I,A(I))\ge
\frac{\operatorname{OPT}(I)}{\rho}
}
\]

with \(\rho\ge1\).

Another notation is \(\alpha\)-approximation, \(0<\alpha\le1\):

\[
v(I,A(I))\ge\alpha\,\operatorname{OPT}(I).
\]

The two conventions are related by \(\alpha=1/\rho\). When reading literature, check whether the author uses a factor greater than 1 or a ratio less than 1.

For a maximization problem, a 0.9-approximation guarantee under the \(\alpha\) convention means the solution value achieves at least 90% of the optimum. Under the \(\rho\) convention, that is \(\rho=1/0.9\approx1.111\).

## 4. Approximation ratio on a single instance

For a minimization problem with \(\operatorname{OPT}(I)>0\), the per-instance ratio is:

\[
R_A(I)=
\frac{c(I,A(I))}{\operatorname{OPT}(I)}.
\]

For a maximization problem:

\[
R_A(I)=
\frac{\operatorname{OPT}(I)}{v(I,A(I))}
\]

if the solution value is positive.

This is an instance-specific ratio. A worst-case guarantee \(\rho\) requires:

\[
\sup_{I\in\mathcal I}R_A(I)\le\rho
\]

over the entire instance class \(\mathcal I\) under consideration.

In benchmarks, we can only compute \(R_A(I)\) on instances that were run and have an OPT value or a sufficiently reliable reference. The average of ratios on a benchmark does not automatically equal the supremum over all instances.

## 5. Theoretical guarantees and observed effectiveness

| Aspect | Approximation guarantee | Observed effectiveness |
|---|---|---|
| Scope | Every instance in the assumed class | Tested instances |
| Basis | Mathematical proof | Empirical measurement |
| Conclusion | Guaranteed quality bound | Quality on the test suite |
| Dependence on test data | None, beyond input class assumptions | Yes |
| Dependence on runtime environment | Not necessarily for theoretical ratio | Possible |
| Risk of unseen bad instances | Controlled by proof | Still exists |
| Example statement | "Cost at most \(2\operatorname{OPT}\) for all \(I\)" | "Average gap is 1.5% on benchmark X" |

The two types of evidence answer different questions. Theoretical guarantees state what cannot be worse within the model's scope. Experiments tell how an algorithm typically performs on specific data and hardware.

## 6. What is a heuristic?

A heuristic is a solution-finding strategy designed to produce useful results within practical time or resources. It often prioritizes speed, simplicity, scalability, or empirical quality.

Examples:

- Greedy: picks the step that looks best at the current moment.
- Local search: starts from a solution and improves it via neighborhoods.
- Simulated annealing: sometimes accepts moves worsening the objective to escape local optima.
- Genetic algorithm: maintains a population of solutions and creates new generations via crossover/mutation.
- Tabu search: uses short-term memory to avoid revisiting states.
- Rule-based construction: builds solutions using domain rules of thumb.

A heuristic can be very effective on real data without having a worst-case guarantee. Some heuristics also have theoretical analysis; the label "heuristic" does not automatically mean there is no proof.

What must be reported are the properties proved for the exact version of the algorithm, not the label given to the method.

## 7. An example of a heuristic with good observed performance but no known guarantee

Suppose a local search heuristic solves a scheduling problem:

1. Construct an initial schedule using a greedy rule.
2. Move a job from one machine to another if makespan decreases.
3. Swap two jobs if the new schedule is better.
4. Stop when no improving move remains in the defined neighborhood.

Across 1,000 test instances, the heuristic has an average makespan only 3% higher than the optimum on small instances where OPT is computed exactly. This result shows the heuristic has good observed quality on the test set.

However, a local optimum can differ from a global optimum. Another instance could cause the algorithm to stop at a very poor schedule. Without a proof for all instances, one must not write:

"The heuristic always achieves a solution within 3% of the optimum."

A more accurate statement:

"Across 1,000 instances in dataset X, with configuration Y, the average gap compared to exact optima was 3%; the maximum observed value was 11%. No corresponding worst-case guarantee exists yet."

## 8. Example with guarantee: 2-approximation for Vertex Cover

In an undirected graph \(G=(V,E)\), a vertex cover is a vertex set \(C\subseteq V\) such that each edge has at least one endpoint in \(C\). The goal is to find the smallest vertex cover.

A simple algorithm:

~~~text
two_approx_vertex_cover(G):
    C = empty set
    E_remaining = E

    while E_remaining is not empty:
        choose any edge (u, v) in E_remaining
        add u and v to C
        remove every edge incident to u or v

    return C
~~~

The algorithm always returns a vertex cover because upon termination, no uncovered edge remains.

To prove ratio 2, save the chosen edges:

\[
M=\{e_1,e_2,\ldots,e_k\}.
\]

Because after picking an edge we delete all edges incident to its two endpoints, the edges in \(M\) pairwise share no vertices. Thus \(M\) is a matching.

Every vertex cover must pick at least one endpoint of each edge in the matching:

\[
\operatorname{OPT}(G)\ge k.
\]

The algorithm adds two endpoints for each chosen edge, so:

\[
|C|=2k\le2\operatorname{OPT}(G).
\]

Therefore:

\[
\boxed{|C|\le2\operatorname{OPT}(G).}
\]

This is a mathematical guarantee for every input graph, not a conclusion drawn from a benchmark. The algorithm may also return optimal solutions on many specific graphs; the bound 2 only describes the proven worst case.

## 9. Empirical effectiveness of an algorithm with a guarantee

Suppose the Vertex Cover algorithm above has a guarantee of 2. On a benchmark suite, it might achieve:

- Average gap of 4%.
- Maximum observed gap of 18%.
- No instance in the test suite exceeding 2 times OPT.

Three statements must be understood separately:

1. The theoretical guarantee of 2 applies to every valid graph according to the proof.
2. The 4% average gap is a statistic on the benchmark.
3. The 18% maximum gap is only the observed maximum on the tested instances.

The benchmark does not prove the bound of 2; the matching proof did that. The benchmark shows how loose the bound of 2 typically is on the data of interest.

## 10. When exact OPT is unknown

For large instances, computing OPT may be hard or infeasible. In that case, the exact approximation ratio cannot be measured directly. There are several options:

- Use an exact solver on small or medium instances to create a reference set.
- Use a lower bound \(L(I)\le\operatorname{OPT}(I)\).
- Use an upper bound \(U(I)\ge\operatorname{OPT}(I)\) from a feasible solution.
- Use a relaxation such as LP or SDP to generate bounds, properly accounting for the relationship between the relaxation and OPT.
- Report gap relative to the best known solution, instead of calling it the gap relative to OPT.

For a minimization problem, if there is a feasible solution of cost \(C\) and a lower bound \(L>0\), then:

\[
L\le\operatorname{OPT}\le C.
\]

Therefore:

\[
\frac{C}{\operatorname{OPT}}\le\frac CL.
\]

The ratio \(C/L\) is a verifiable upper bound on the solution's ratio relative to OPT. It can be loose if \(L\) is much lower than OPT.

If only the best solution ever found is known without a valid lower bound for OPT, the true gap remains unknown.

## 11. Empirical gap and how to report

For a minimization problem, if OPT is known:

\[
\operatorname{gap}(I)
=\frac{C_A(I)-\operatorname{OPT}(I)}
{\operatorname{OPT}(I)}.
\]

Convert to percentage by multiplying by 100%.

For a maximization problem:

\[
\operatorname{gap}(I)
=\frac{\operatorname{OPT}(I)-V_A(I)}
{\operatorname{OPT}(I)}.
\]

These formulas assume OPT is positive. If OPT equals 0, another metric must be used or that case reported separately.

When OPT is unknown, use precise terminology:

- Gap relative to a proven optimum.
- Gap relative to the best known solution.
- Distance to a lower bound.
- Optimality gap reported by a solver.

Do not call the distance to the best known solution the "exact optimality gap" unless that solution has been proved optimal.

## 12. Lower bounds and upper bounds help evaluate solution quality

In a minimization problem, suppose we have:

\[
L\le\operatorname{OPT}\le U,
\]

where \(L\) is a valid lower bound and \(U\) is the cost of a feasible solution.

If a new algorithm returns cost \(C_A\), we know:

\[
\operatorname{OPT}\le C_A
\]

if \(C_A\) is a feasible solution. Its ratio is bounded:

\[
\frac{C_A}{\operatorname{OPT}}
\le\frac{C_A}{L}.
\]

If \(C_A=U\) and \(L\) is close to \(U\), we have evidence the solution is near-optimal. If the interval \([L,U]\) is wide, available data is insufficient to conclude a small gap.

A branch-and-bound solver typically maintains an upper bound from feasible solutions and a lower bound from relaxations or search states. The distance between the two bounds indicates the level of certainty about optimality.

## 13. Measuring on benchmarks

A good experimental report needs to specify:

- Dataset and instance generation source.
- Input sizes, structures, and distributions.
- Number of instances and sampling method.
- Algorithm version, parameters, and seeds.
- Hardware, operating system, and resource limits.
- Runtime, memory, and stopping criteria.
- How OPT or reference bounds were computed.
- How gaps were computed and how statistics were aggregated.

One must not pick only instances where the heuristic performs well. Explicitly state which application domain the test set represents and which instance types are not covered.

## 14. Averages do not replace distributions

Suppose 100 instances have gaps:

- 99 instances have a 1% gap.
- 1 instance has a 100% gap.

Arithmetic mean gap:

\[
\frac{99\cdot1\%+100\%}{100}
=1.99\%.
\]

An average below 2% can mask a very poor case. Therefore one should also report:

- Median.
- 90th, 95th, or 99th percentiles.
- Maximum observed gap.
- Standard deviation or confidence intervals when appropriate.
- Number of instances exceeding a quality threshold.

If instances vary greatly in size, state clearly whether averaging per instance or weighting by size/cost. The two aggregation methods can yield different conclusions.

## 15. Runtime and solution quality are two separate axes

A heuristic may be:

- Very fast yet return poor solutions.
- Slower yet return better solutions.
- Consistent in both runtime and quality.
- Fast on small instances yet grow sharply in time as size increases.

One should report all of:

| Metric group | Examples |
|---|---|
| Solution quality | Objective, ratio, gap, feasibility |
| Time | CPU time, wall-clock, time-to-best |
| Memory | Peak RAM, number of states, cache size |
| Stability | Variance across seeds or runs |
| Scalability | Variation with \(n\), density, constraint count |
| Reliability | Bound, certificate, percentage of unsolved instances |

An algorithm with a good guarantee that runs too slowly may be unsuitable operationally. A very fast heuristic with bad-solution risk may need a fallback mechanism or usage limits.

## 16. Baselines and benchmarks

Heuristic results are only meaningful with proper baselines. Baselines can include:

- Exact algorithm on small instances.
- Approximation algorithm with known guarantee.
- Simple greedy algorithm.
- Popular heuristic in the field.
- Best known solution or results from a standard solver.
- Verifiable lower bound or upper bound.

Comparisons must use the same:

- Instance set.
- Stopping criteria or time budget.
- Hardware and memory limits.
- Solution evaluation rules.
- Preprocessing level and data construction cost.

If one algorithm is run for 10 minutes while another gets only 1 second, state the budgets explicitly; comparing quality while ignoring runtime can be misleading.

## 17. Heuristics can have guarantees

"Heuristic" describes how a search is constructed or guided, while "approximation guarantee" describes a proved property. Thus, a method can simultaneously be a heuristic and have a guarantee.

For example, greedy set cover picks at each step the subset covering the most uncovered elements per unit cost. For a set cover problem with \(d\) elements in the universe, the greedy algorithm has a logarithmic guarantee, usually stated as at most \(H_d\), where:

\[
H_d=1+\frac12+\cdots+\frac1d
=O(\log d).
\]

Greedy is a heuristic-like rule in how it makes local choices, yet mathematical analysis still proves a guarantee for the specific problem and variant.

Conversely, a local search or genetic algorithm called a heuristic does not automatically have a guarantee. To claim a bound, one must prove it for the exact solution space, state-transition rules, stopping criteria, and objective function.

## 18. Probabilistic guarantees and experimental results

A randomized algorithm may have an expected guarantee:

\[
\mathbb E[C_A(I)]
\le\rho\,\operatorname{OPT}(I).
\]

Or a high-probability guarantee:

\[
\Pr\left[
C_A(I)\le\rho\,\operatorname{OPT}(I)
\right]\ge1-\delta.
\]

These are theoretical guarantees if proved for every instance \(I\) and clearly stating that probability is over the algorithm's internal randomness.

In benchmarks, running the same instance with multiple seeds yields an empirical result distribution. Averaging across 30 seeds is an observed statistic, and does not automatically prove an expected inequality over all instances.

One must distinguish:

- Expectation proved mathematically.
- Confidence interval estimated from sample runs.
- Quantiles observed in a benchmark.
- Probabilistic guarantee with a specific \(\delta\).

## 19. Impact of stopping criteria

Heuristics often have stopping criteria based on:

- Time limit.
- Iteration count.
- Number of non-improving iterations.
- Budget on objective function evaluations.
- Objective change threshold.

Stopping criteria affect observed solution quality. When comparing two heuristics, normalize budgets or explicitly report differing budgets.

An algorithm may hold a guarantee only when run to the completion of a certain phase; cutting it off early can break the guarantee. If an anytime guarantee exists, one must prove the bound remains valid at every permitted stopping point.

## 20. Reproducing experimental results

So that others can repeat the benchmark:

1. Publish source code or exact version description.
2. Save configuration and parameters.
3. Record random seeds if the algorithm uses randomness.
4. Save instance lists and data checksums where appropriate.
5. Record hardware/software environment.
6. Record stopping criteria and timeouts.
7. Save solutions, objective values, and runtime logs.
8. Save how OPT, bounds, and gaps were computed.

If data cannot be shared, describe the data generation process and statistical characteristics sufficiently to evaluate the limits of the conclusions.

## 21. Distinguishing types of statements

| Statement | Type of evidence required |
|---|---|
| "Always returns a solution costing at most \(2\operatorname{OPT}\)" | Worst-case proof |
| "Average gap is 1.5% on suite X" | Benchmark and statistical calculation |
| "Maximum observed gap is 8%" | Complete results on the stated test suite |
| "Achieves ratio 1.2 with probability at least 0.99" | Probabilistic proof or appropriately designed experiment; distinguish the two types |
| "Current solution is within 3% of optimum" | Valid bound for OPT or certificate |
| "Heuristic usually performs well on real data" | Sufficiently representative real data, baselines, and statistics |

An accurate descriptive statement should specify instance scope, guarantee type, assumptions, and source of evidence.

## 22. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Calling a benchmark gap an approximation guarantee | Benchmarks do not cover all instances | Call it observed performance and state the test suite |
| Assuming heuristics cannot have guarantees | Heuristics can have theoretical analysis | Inspect the proof of the specific version |
| Calling the best known solution OPT | Better solutions may exist | Write "best-known" if unproven |
| Using the mean to hide bad instances | Mean does not describe tail or worst case | Report median, percentiles, and max |
| Comparing two algorithms with different budgets without noting it | Quality depends on search time | Normalize or declare budgets |
| Skipping feasibility checks | Good objective while violating constraints is not a valid solution | Verify feasibility before computing gap |
| Confusing \(\rho\) with \(\alpha\) | Min/max conventions can flip direction | Write the full inequality |
| Using ratios when OPT is 0 | Division is undefined | Use additive bounds or handle separately |
| Calling distance to a lower bound the exact gap | Lower bounds can be loose | State bound-based certificate |
| Transferring a guarantee from one variant to another | Changing selection steps or stopping criteria can break proofs | Prove the exact implemented algorithm |
| Reporting randomized results from a single seed | Does not reflect variance | Run multiple seeds and report statistics |
| Omitting data and environment details | Results cannot be evaluated or reproduced | Publish benchmark protocol |

## 23. Procedure for evaluating an approximation algorithm or heuristic

1. **Define the problem.** State min/max objective, constraints, and instance domain.
2. **Identify the algorithm.** Describe the exact version, parameters, and stopping criteria.
3. **Check feasibility.** Ensure returned solutions satisfy all constraints.
4. **Find theoretical guarantees.** Record ratio, additive term, probability, and assumptions.
5. **Check proof scope.** Ensure the implemented version falls within that scope.
6. **Determine OPT or bounds.** Use exact solvers, lower bounds, upper bounds, or best known solutions; label them accurately.
7. **Design benchmarks.** Select representative and hard instances, stating data sources.
8. **Choose baselines.** Include appropriate exact/approximation/heuristic algorithms.
9. **Measure quality.** Objective, gap, feasibility, and result distribution.
10. **Measure resources.** Time, memory, evaluation counts, and scalability.
11. **Evaluate variance.** Multiple seeds, quantiles, and confidence intervals if randomized.
12. **Write conclusions within scope.** Separate proven guarantees from observed performance.

## 24. Self-check exercises

### Exercise 1

A minimization algorithm always returns a solution with cost at most \(3\operatorname{OPT}(I)\) for every valid instance. What type of result is this?

**Answer:** A worst-case 3-approximation guarantee.

### Exercise 2

A heuristic has an average gap of 2% across 200 instances. Can we conclude it is a 1.02-approximation?

**Answer:** No. That is only observed performance on 200 instances; there is no proof for all instances.

### Exercise 3

Why is the Vertex Cover algorithm that selects both endpoints of each edge in a matching a 2-approximation?

**Answer:** The chosen edges pairwise share no vertices, so OPT must pick at least one endpoint for each edge. The algorithm picks two endpoints per edge, hence the solution size is at most \(2\operatorname{OPT}\).

### Exercise 4

If OPT is unknown but we have lower bound \(L>0\) and a feasible solution of cost \(C\), what can we conclude?

**Answer:** Since \(L\le\operatorname{OPT}\), we have \(C/\operatorname{OPT}\le C/L\). This is an upper bound on the ratio, which may be loose.

### Exercise 5

A heuristic has a guarantee of 2, yet benchmarks show a maximum gap of 10%. Do the two results contradict?

**Answer:** No. Guarantee 2 is a worst-case bound; the benchmark shows that on the test suite, practical solutions are much better than the bound.

### Exercise 6

Can an algorithm called a heuristic simultaneously be an approximation algorithm?

**Answer:** Yes. Heuristic describes the search approach; approximation guarantee is a proved property. A heuristic can have both.

### Exercise 7

When a randomized algorithm achieves ratio 1.2 with probability at least 0.99 according to a proof, what additional information should be stated?

**Answer:** Explicitly state over which internal randomness the probability is taken, whether the quantifier is over all instances or an instance distribution, runtime conditions, and adversary/input models.

## 25. Conclusion

Approximation guarantees and observed performance are two different types of evidence. An approximation guarantee is a statement proved for every instance in the assumed class, such as a minimization solution costing at most \(\rho\) times the optimum. Observed performance is a statistic over tested instances, seeds, budgets, and environments; it does not automatically generalize into a worst-case guarantee.

A heuristic is a pragmatic solution-finding approach and may or may not have a guarantee. The 2-approx Vertex Cover algorithm illustrates a matching-based proof; benchmarks then show how loose the theoretical bound is in practice. When OPT is unknown, use lower bounds, upper bounds, or best known solutions and name the gap type accurately. A trustworthy report must separate proofs, benchmarks, time, memory, feasibility, and result variance, while clearly stating instance scope and assumptions. Thus, readers can distinguish what an algorithm guarantees from what it demonstrated on observed data.
