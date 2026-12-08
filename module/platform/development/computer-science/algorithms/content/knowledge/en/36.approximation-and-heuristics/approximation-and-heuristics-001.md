# Feasible Solutions, Optimal Value, and Approximation Ratio

An **approximation algorithm** solves an optimization problem by producing a **feasible solution** whose quality is compared against the **optimal value** under a **mathematical guarantee**. For many hard combinatorial optimization problems, such as Minimum Vertex Cover or Maximum Coverage, finding an exact optimal solution can require a very large amount of time as the number of variables grows. An approximation algorithm often trades off part of the solution quality to achieve polynomial running time **while proving a worst-case deviation bound**.

This lesson belongs to the **Approximation and Heuristics** section of Computer Science Algorithms and focuses on three core concepts: **feasible solution**, **optimal value (OPT)**, and **approximation ratio/factor**. We distinguish **MIN** and **MAX** problems, how to handle OPT=0 or negative values, lower/upper bounds on OPT, two examples with proofs—a **2-approximation for unweighted Minimum Vertex Cover** and a **greedy (1−1/e)-approximation for Maximum Coverage**—while clarifying the limits of heuristics, empirical testing, randomized algorithms, PTAS/FPTAS, along with a Java 17+ program with an exhaustive-search oracle for small instances.

## 1. What Does an Optimization Problem Consist Of?

An optimization problem must specify:

1. **Input I:** the data of a specific instance, such as a graph G=(V,E) or a family of sets.
2. **Candidate solution domain S(I):** the objects that can be selected, e.g., a set of vertices, a collection of subsets, or a job schedule.
3. **Feasibility constraints:** the conditions determining whether a candidate is a **valid solution**.
4. **Objective function c_I(s):** the numerical value of solution s; a MIN problem seeks the smallest value, while a MAX problem seeks the largest.
5. **Output criterion:** whether an exact optimal solution is required or a provable approximation is acceptable.

For a **minimization** problem, define:

`OPT(I)=min_{s∈F(I)} c_I(s)`.

For a **maximization** problem, define:

`OPT(I)=max_{s∈F(I)} c_I(s)`.

Here `F(I)⊆S(I)` is the set of **feasible solutions**. These formulas assume F(I) is nonempty and the optimal value exists. If an input is **infeasible**, the program must report an infeasible status rather than arbitrarily assigning a finite OPT value and computing a ratio.

### Three Distinct Objects

- **Feasible solution:** an object s that actually satisfies all constraints.
- **Solution value:** the number `ALG=c_I(s)` produced by the algorithm.
- **Optimal value:** the best possible number `OPT` across **all** feasible solutions.

Many problems return **both the solution and its value**. Merely printing a number smaller than OPT in a MIN problem without constructing a constraint-satisfying solution is **not** a valid approximation algorithm.

### A Small Example

Minimum Vertex Cover requires selecting vertices such that **every edge** has at least one chosen endpoint. The objective value is the **number of selected vertices**.

A star graph with center 0 and edges (0,1),(0,2),(0,3),(0,4),(0,5):

- Set `{0}`: feasible, value 1, and optimal.
- Set `{0,1}`: feasible, value 2, not optimal, but only twice OPT.
- Set `{1}`: **infeasible**, because edges (0,2),… are uncovered.
- Empty set: infeasible if the graph has at least one edge.

Therefore **feasibility** is the first requirement, and **good approximation** is the next.

## 2. Approximation Ratio Convention for MIN Problems

Consider a MIN problem with **nonnegative** costs and a feasible solution s returned by the algorithm, with:

`ALG=c_I(s)`.

By the definition of optimality:

`ALG≥OPT`.

An algorithm has an **approximation ratio ρ≥1** if for **every valid input I** within the scope of the proof:

`ALG(I)≤ρ·OPT(I)`.

Combining both inequalities:

`OPT(I)≤ALG(I)≤ρ·OPT(I)`.

If OPT>0, we can write:

`ALG/OPT≤ρ`.

### Interpretation

- ρ=1: the algorithm returns an optimal solution with respect to the objective.
- ρ=2: the solution cost is at most 2 times the optimum.
- ρ=1.5: the solution cost is at most 1.5 times the optimum.
- Larger ρ: weaker guarantee.

**ρ is an upper bound on the worst-case ratio**; it does not mean every input hits ρ.

For instance, a 2-approx algorithm may return the exact optimum on many inputs, yet it is still called a 2-approx because its general guarantee is only ALG≤2OPT.

### Be Careful When OPT=0

If OPT=0, the expression `ALG/OPT` is **undefined**. The inequality:

`ALG≤ρ·OPT`

still makes sense: it requires ALG=0 when costs are nonnegative. For example, on a graph **with no edges**, the empty vertex set is a feasible solution with optimal value 0. A correct program should print **ratio=undefined** instead of printing 0/0 or NaN and treating it as a certificate.

### Be Careful with Negative Objective Functions

Standard ratios assume **nonnegative costs** and positive OPT when dividing. With negative objectives, multiplying an inequality by ρ can yield absurd results: if OPT=−10 and ALG=−9 in a MIN problem, then ALG≤2OPT means −9≤−20, which cannot hold even though the solution is very close to optimal. When the objective can be negative, one must **redefine the metric** or use an appropriate approximation standard; do not mechanically apply the usual ρ formula.

## 3. Factor Conventions for MAX Problems

For a MAX problem with **nonnegative** solution values:

`ALG≤OPT`.

There are two equivalent ways to write the guarantee when values are positive:

**Form 1: performance ratio α with 0<α≤1**

`ALG≥α·OPT`.

For example, **α=0.8** means the achieved value is **at least 80%** of the optimum.

**Form 2: approximation factor ρ≥1**

`OPT≤ρ·ALG`,

or:

`ALG≥OPT/ρ`.

The two forms are related by `ρ=1/α`. For example, α=0.8 corresponds to ρ=1.25.

Do not directly compare “ρ=2 is better than α=0.8” because these are **two different representation scales**. Within the same convention, ρ closer to 1 is better; α closer to 1 is better.

### MIN/MAX Comparison Table

| Aspect | MIN Problem | MAX Problem |
| --- | --- | --- |
| Goal | Smaller cost is better | Larger value is better |
| Relation for feasible solutions | `ALG≥OPT` | `ALG≤OPT` |
| Common guarantee | `ALG≤ρ·OPT`, ρ≥1 | `ALG≥α·OPT`, 0<α≤1 |
| Using common ρ≥1 | `ALG≤ρ·OPT` | `ALG≥OPT/ρ` |
| Optimal result | `ALG=OPT` | `ALG=OPT` |
| OPT=0 | Do not divide ALG/OPT | Do not divide ALG/OPT |
| Infeasible solution | No guarantee meaning | No guarantee meaning |

For Maximum Coverage, this lesson primarily uses **α≈0.632**, corresponding to a factor ρ≈1.582 if written in the ρ≥1 convention.

## 4. An Approximation Factor Must Be a Guarantee, Not an Observation

Suppose that on 20 test graphs, a Vertex Cover algorithm always achieves:

`ALG/OPT≤1.3`.

That **does not prove** the algorithm is a 1.3-approx on all graphs. There may exist an untested graph with ratio 1.8 or higher. To claim a worst-case approximation factor, a **proof for all inputs in the considered class** is required.

Conversely, if an algorithm is proven to be a 2-approx, running it once and getting an exact optimal solution does not alter the known 2-approx guarantee.

### Common Guarantee Levels

- **Worst-case approximation:** the inequality holds for every input within the theorem's scope, for a deterministic algorithm.
- **Expected approximation:** for a randomized algorithm, an inequality holds only **in expectation** over internal random choices.
- **High-probability approximation:** the inequality holds with probability at least 1−δ.
- **Average-case/empirical performance:** describes performance over an input distribution or a specific benchmark suite; it does not automatically imply a worst-case bound.

**Never swap** “achieves αOPT in expectation” into “every run achieves αOPT”.

## 5. Lower and Upper Bounds Help Certify Solutions

We typically **do not know OPT** on large inputs. How can we prove solution quality without solving the exact optimization problem?

### MIN Problems: Using a Lower Bound L

If we have a lower bound:

`L≤OPT`,

and the algorithm produces a feasible solution of value ALG while proving:

`ALG≤ρ·L`,

then it follows that:

`ALG≤ρ·L≤ρ·OPT`.

This is an **approximation certificate** based on an easily computable lower bound. The lower bound L may come from a problem relaxation, a matching, a partition, or a combinatorial argument.

**Note on bound tightness:** a very small L can still be valid, yet fail to prove a strong factor.

### MAX Problems: Using an Upper Bound U

If we have:

`OPT≤U`,

and a feasible solution satisfies:

`ALG≥α·U`,

then:

`ALG≥α·U≥α·OPT`.

The upper bound U may come from a relaxation, a total resource limit, or a structural formula. An overly loose upper bound may fail to certify a good factor.

### Lower Bound vs. Feasible Upper Bound

In a MIN problem, every **feasible** solution gives an **upper bound** on OPT, not a lower bound: `OPT≤ALG`. To prove “near-optimality”, an **independent lower bound** on OPT is needed.

In a MAX problem, every feasible solution gives a **lower bound** ALG≤OPT; to prove near-optimality, a sufficiently tight **upper bound** is needed.

Do not confuse these two directions.

## 6. Example 1: Unweighted Minimum Vertex Cover

Given a simple undirected graph `G=(V,E)`. A **vertex cover** is a set `C⊆V` such that for every edge `(u,v)∈E`:

`u∈C` or `v∈C`.

The **Minimum Vertex Cover** problem asks for a cover C of minimum size:

`OPT=min |C|`.

The general unweighted version is NP-hard, so exact optimization via brute force is usually unsuitable when n is large. However, there is a simple algorithm that guarantees a **2-approximation**.

### Idea: Pick Both Endpoints of a Maximal Matching

A **matching** is a set of edges that share no vertices.

A **maximal matching (inclusion-maximal)** is a matching to which no other edge can be added while preserving the matching property.

A **maximum matching** is a matching with the **largest number of edges**. These two concepts are different. The 2-approx algorithm **only needs a maximal matching**, which is easily built in a single scan over the edges.

### Algorithm

Initialize:

`C=∅, M=∅`.

Iterate over edges `(u,v)` in input order:

1. If **neither u nor v has been chosen**, add edge (u,v) to M and add **both endpoints** u,v to C.
2. If at least one endpoint is already chosen, skip the edge.
3. At the end, return C.

Pseudocode:

~~~text
APPROX_VERTEX_COVER(G):
    selected[v] = false for every vertex v
    matching = 0
    for each edge (u,v) of G:
        if not selected[u] and not selected[v]:
            selected[u] = true
            selected[v] = true
            matching = matching + 1
    return all v with selected[v] == true
~~~

Since an edge is added only when neither endpoint is in the matching, edges in M are vertex-disjoint. Since every edge has been scanned, no edge remains with both endpoints outside M; hence M is maximal and C is a vertex cover.

### Proof of the Factor 2

Let M be the matching chosen by the algorithm.

**Every vertex cover must select at least one endpoint of each edge in M.** Because the edges of M share no vertices, at least `|M|` distinct vertices are needed:

`OPT≥|M|`.

The algorithm picks both endpoints of every edge in M, so:

`ALG=|C|=2|M|`.

Therefore:

`ALG=2|M|≤2·OPT`.

Combined with the proof that C covers all edges, the algorithm is a **2-approximation for unweighted Minimum Vertex Cover**.

**Core of the proof:** having both a **feasible solution C** and a **lower bound |M| on OPT**. Comparing the size of C against a guessed value is not enough.

### Complexity

Given a list of n vertices and m edges:

- Scanning edges and marking vertices: **O(m)**.
- Extracting the selected vertex list: **O(n)**.
- Total: **O(n+m)** time; **O(n)** auxiliary space for the `selected` array, excluding graph input storage.

Solving maximum matching is unnecessary. Taking an **arbitrary non-maximal matching** and returning its endpoints may **fail to cover the remaining edges**.

## 7. Concrete Cases of Vertex Cover

### Four-Vertex Path

Graph with edges:

`(0,1),(1,2),(2,3)`.

The algorithm scans in order:

- Picks (0,1), adds 0 and 1.
- Skips (1,2), because 1 is already chosen.
- Picks (2,3), adds 2 and 3.

Result `C={0,1,2,3}`, size ALG=4.

However, `{1,2}` already covers every edge, so `OPT=2`. Actual ratio:

`ALG/OPT=4/2=2`.

This example shows the factor 2 **can be attained tightly**, rather than being a loose meaningless bound.

### Triangle

Edges (0,1),(1,2),(0,2).

The algorithm picks (0,1) and skips the rest, returning C={0,1}, ALG=2. Optimal also needs 2 vertices, so OPT=2 and ratio is 1.

### Star

Center 0, five leaves, and edges (0,i), i=1..5.

The algorithm picks (0,1), returning {0,1}, ALG=2. Picking `{0}` alone covers all edges, so OPT=1, ratio is 2.

### Graph with No Edges

C=∅, ALG=OPT=0. The inequality **ALG≤2OPT** holds, but `ALG/OPT=0/0` is **undefined**. Software must distinguish “undefined ratio” from “guarantee violated”.

## 8. The 2-Guarantee Does Not Extend to the Weighted Version

**Weighted Vertex Cover** assigns each vertex v a nonnegative cost `w_v` and seeks to minimize:

`Σ_(v∈C) w_v`.

The “take both endpoints of a matching” method **does not automatically** achieve a factor of 2 for this problem.

Counterexample: a graph with a single edge (0,1), where:

`w_0=100, w_1=1`.

Choosing both 0 and 1 costs **101**, whereas choosing `{1}` suffices to cover the edge at cost **1**. The ratio is 101, nowhere near ≤2.

Weighted Vertex Cover also has 2-approx algorithms via other approaches (e.g., primal-dual / LP rounding), but they require different proofs. **A proof for the unweighted problem cannot be transferred to the weighted problem merely by changing the cost function.**

## 9. Example 2: Maximum Coverage

Given a finite universe `U` and a family of n subsets:

`S₀,S₁,…,S_(n−1)⊆U`.

We may pick **at most k subsets**. The objective is to cover as many elements of U as possible:

`OPT=max_{T⊆{0,…,n−1}, |T|≤k} |⋃_(i∈T) Sᵢ|`.

A feasible solution is a list of **distinct** set indices of length at most k. The value is the **number of distinct elements** in the union of the selected sets.

### Why Is This a MAX Problem?

Unlike Vertex Cover, we are **not required** to cover all of U. Given budget k, there may not even be enough sets to cover everything. A good solution is one whose **covered count is as large as possible**, never exceeding OPT.

### Greedy Algorithm

Start with the covered set `A₀=∅`.

In each round i:

1. Consider every unchosen set `S_j`.
2. Compute the **number of newly covered elements**:

`gain(j)=|S_j \ A_i|`.

3. Pick the set with the largest gain; on ties, use the smallest-index rule for reproducibility.
4. Add that set and update the covered union.
5. Stop once k sets are chosen or no remaining set adds any new elements.

Pseudocode:

~~~text
GREEDY_MAX_COVERAGE(sets, k):
    chosen = empty list
    covered = empty set
    repeat at most k times:
        best = unchosen set with largest
               |set \ covered|
        if no positive marginal gain:
            stop
        chosen.add(best)
        covered = covered union best
    return chosen, |covered|
~~~

**Marginal gain must be used**—the count of new elements after excluding already covered ones. Picking “the set with the largest initial size” in every round without accounting for overlap is a different algorithm and can pick nearly identical sets.

## 10. Proof of the 1−1/e Guarantee for Maximum Coverage

Let:

- `O=OPT` be the maximum number of elements coverable by ≤k sets;
- `g_i` be the number of elements covered by greedy after i rounds, `g₀=0`;
- k≥1.

Let `T*` be an optimal solution containing at most k sets. By properties of set union: the total number of **new elements** if we add the sets of T* one by one to the current coverage is at least `O−g_i`, and the sum of marginal gains computed **with respect to the same initial covered set** is greater than or equal to the number of uncovered elements in the optimal solution. Hence among the sets of T* there exists at least one set with:

`gain≥(O−g_i)/k`.

Greedy picks the unchosen set with the largest gain, so the increase in the next round satisfies:

`g_(i+1)−g_i≥(O−g_i)/k`.

Rearranging:

`O−g_(i+1)≤(1−1/k)(O−g_i)`.

Iterating:

`O−g_k≤(1−1/k)^k O`,

which means:

`g_k≥[1−(1−1/k)^k]·OPT`.

Since:

`(1−1/k)^k≤1/e`,

we obtain:

`ALG≥(1−1/e)·OPT≈0.63212·OPT`.

Thus the greedy algorithm has a **guarantee of at least roughly 63.2%** of the optimal element count, for every valid input in the **unweighted** maximum coverage model considered.

If greedy stops early because every remaining set has gain=0, then no set can add any new element, including the sets in the optimal solution. In that case the current value already equals OPT and the inequality still holds.

### Stronger Guarantee for Small k

The exact bound:

`α_k=1−(1−1/k)^k`

is often stronger than 1−1/e. For example:

- k=1: `α₁=1`; greedy picks the largest set, which is optimal.
- k=2: `α₂=1−(1/2)²=3/4=0.75`.
- k=3: `α₃=1−(2/3)³=19/27≈0.7037`.
- As k grows large, α_k decreases toward `1−1/e≈0.6321`.

Do not mislabel 0.632 as a MIN factor ρ≥1. Here it is the **MAX guarantee ratio α**.

## 11. Maximum Coverage: A Counterexample Where Greedy Is Suboptimal

Let the universe be:

`U={0,1,2,3,4,5}`.

Three sets:

- `S₀={0,1,2,3}`.
- `S₁={0,1,4}`.
- `S₂={2,3,5}`.

Budget `k=2`.

In round 1, greedy picks S₀ because it has **4 elements**, the largest. Then:

- Adding S₁ yields **1** new element: 4.
- Adding S₂ yields **1** new element: 5.

By the smallest-index tie-breaker, greedy takes S₁. Result:

`S₀∪S₁={0,1,2,3,4}`,

`ALG=5`.

However, picking S₁ and S₂ gives:

`S₁∪S₂={0,1,2,3,4,5}`,

`OPT=6`.

Thus:

`ALG/OPT=5/6≈0.8333`.

In this MAX problem the actual ratio α is about 0.8333, still **greater than the guarantee α₂=0.75**. Greedy is not optimal here, yet it fully satisfies the theorem.

### When the Objective Is Already 0

If k=0 or all sets are empty, both ALG and OPT can be 0. **Do not print “100% of OPT” from 0/0.** Report the ratio as undefined and verify the guarantee inequality using integers.

## 12. Problem Structure and Limits of the Maximum Coverage Theorem

The theorem above relies on:

- **Monotonicity:** adding a set never decreases the number of covered elements.
- **Submodularity / diminishing returns:** when more is already covered, the same new set cannot contribute more new elements than before.
- **Constraint of choosing at most k sets**, all with unit cost.
- **Value equal to the number of distinct elements**, not the sum of element occurrences.

The theorem can be extended to many nonnegative monotone submodular functions under a cardinality constraint, yet not **every MAX problem** has a 1−1/e guarantee. If sets have varying costs, elements have weights, there are group constraints, or the objective is non-submodular, an appropriate algorithm must be designed and proven.

### Comparison with Set Cover

**Maximum Coverage:** pick ≤k sets to cover **as many** elements as possible; greedy achieves the 1−1/e guarantee under standard assumptions.

**Set Cover:** must cover **all** of U while minimizing **the number of sets** or total cost; greedy has a harmonic/logarithmic bound under appropriate assumptions, **not** the same theorem.

Just because both problems take set unions does not mean they share the same approximation factors.

## 13. How to Check Feasibility in Code

### Vertex Cover

Given result C, scan **every edge** (u,v). If neither u∈C nor v∈C, the solution is **infeasible**; in that case do not proceed to compute an approximation ratio.

Check that vertices lie in [0,n), and if the result is represented as an index array, ensure no vertex is listed twice. An algorithm returning a tiny vertex list that misses an edge is not a “good approximation”.

### Maximum Coverage

Given the list of selected set indices:

- Every index is in [0,n).
- No duplicate indices.
- Number of selected sets ≤k.
- Compute the count of **distinct** elements in the union of the sets, rather than summing individual set sizes since sets may overlap.

In Java, when |U|≤20, each subset can be represented as an **`int` bitmask**: bit j is set if element j belongs to the set.

- Union: `covered |= mask`.
- Uncovered portion: `mask & ~covered`.
- Element count: `Integer.bitCount(mask)`.

This representation is only for small universes so the code can be tested against brute force. For large data, use `BitSet`, appropriate set structures, or element lists. Do not use a 32-bit `int` bitmask for a universe of 100,000 elements.

## 14. Complexity of the Approximation Algorithms and Oracles

### 2-Approx Vertex Cover

- Building a maximal matching in one scan: **O(n+m)**.
- Auxiliary memory: O(n).
- No exponential search is needed for the approximation algorithm.

### Exact Minimum Vertex Cover via Brute Force

With n vertices, examine all subsets of V:

`2^n` possibilities.

For each possibility, check whether all edges are covered and count the vertices. Simple bound:

`O(2^n(n+m))` or slightly better with pruning.

Hence in Java, the oracle is **restricted to n≤16** for testing on small graphs; never use this oracle in place of the approximation algorithm on large inputs.

### Greedy Maximum Coverage

Suppose there are s sets, universe of u elements, and at most k sets may be chosen.

Using an `int` bitmask with u≤20, scanning all s sets for marginal gain takes O(s) per round, so the total is roughly:

`O(k·s)` bit operations.

In the general model, each union/count can take O(u/w) word operations or time proportional to the chosen data structure; do not ignore the cost of reading subsets when analyzing large inputs.

### Exact Maximum Coverage via Brute Force

Enumerate all subsets of the s sets, keeping only groups of size ≤k, and compute their covered union. Simple bound:

`O(2^s·s)` bit operations when u is small.

The Java oracle restricts **s≤16**. Randomized tests use s≤9 so the exact solver is fast enough as a reference baseline.

## 15. How Can OPT Be Known?

In coursework, many small examples have an OPT easily computed by hand. In real data:

- **Brute force / backtracking / branch-and-bound:** can compute OPT for small or medium inputs.
- **Integer Linear Programming (ILP):** models constraints and objective; a solver can find an optimal solution or prove bounds.
- **LP relaxation:** drops integrality constraints; yields a lower bound for MIN and an upper bound for MAX, provided the relaxation preserves compatibility with the objective.
- **Dual / combinatorial bound:** in Vertex Cover, the number of edges in any matching is a lower bound on the optimal vertex count.
- **Benchmarks with certified optima:** useful for measuring empirical quality, provided the answers are verified as optimal.

If OPT is unknown, reporting “ALG=10” alone is **not enough to compute a ratio**. One can report two quantities:

- The feasible solution value ALG.
- A certified bound L or U.

Then a **provable gap/bound** can be computed, e.g. `ALG/L` for MIN if L>0; however, if only a weak bound is known, this may be a coarse upper bound rather than the true ratio.

### Integrality Gap

When using an LP relaxation, the LP optimum can be better than the integer optimum. The **integrality gap** measures the discrepancy between the integer OPT and the LP relaxation OPT (under the appropriate MIN/MAX convention and cost domain). This is an inherent barrier for proofs relying solely on a particular LP.

For example, unweighted Minimum Vertex Cover has the well-known LP relaxation:

`min Σ_v x_v`

subject to:

`x_u+x_v≥1` for each edge (u,v),

`0≤x_v≤1`.

One rounding scheme selects every v with `x_v≥1/2`, forming a vertex cover with cost at most 2 times the LP optimum. This is **a different 2-approx proof** from the maximal matching proof in our Java code.

Note: **do not** treat a fractional LP solution as a valid integer vertex cover just because its objective is low; a valid rounding step is required.

## 16. Multiplicative vs. Additive Approximation

There are two ways to measure distance to OPT:

### Multiplicative Approximation

MIN problem:

`ALG≤ρ·OPT`.

MAX problem:

`ALG≥α·OPT`.

This form is sensitive to the scale of OPT and requires special handling for OPT=0 or negative values.

### Additive Approximation

MIN problem:

`ALG≤OPT+Δ`.

MAX problem:

`ALG≥OPT−Δ`.

The additive error Δ has the same units as the objective function. Sometimes this is a more suitable metric, especially when OPT can be 0 or the objective can take negative values.

**The two types are not equivalent without extra assumptions.** For example, ALG=OPT+5 is an additive error of 5; when OPT=1000, the ratio is near 1.005, whereas when OPT=1, the ratio is 6.

### Adding a Constant Can Make a Ratio Look Better Without Improving the Solution

In a MAX problem with OPT=10 and ALG=8, the ratio is 0.8. If we shift the objective scale to:

`c'(s)=c(s)+100`,

the ordering of solutions is unchanged, yet the ratio becomes:

`108/110≈0.9818`.

Solution quality **has not improved**. Therefore multiplicative approximation theorems are tied to a **specific objective function and normalization**, not to arbitrary scale shifts.

## 17. How Do PTAS, FPTAS, and Heuristics Differ?

**Constant-factor approximation algorithm:** e.g., 2-approx for unweighted Minimum Vertex Cover, or 1−1/e for Maximum Coverage. The guarantee holds for all input sizes within the domain.

**PTAS (Polynomial-Time Approximation Scheme):** for each fixed ε>0, produces a near-optimal solution within factor (e.g., MIN 1+ε) in time polynomial in input size n, though **the degree of the polynomial may depend on 1/ε**.

**FPTAS (Fully Polynomial-Time Approximation Scheme):** running time is polynomial **simultaneously in n and 1/ε**, under standard input encoding models and assumptions. This is a stronger requirement than PTAS.

**Heuristic:** a practical method that often produces good results on data of interest, but **has no proven worst-case approximation bound** (or none has been proven yet). A heuristic may outperform a 2-approx algorithm on many benchmarks; however, without a guarantee, it must not be called a “1.2-approx”.

**Metaheuristics** such as simulated annealing, genetic algorithms, or local search also require distinguishing **empirical quality** from **theoretical bounds**. A local search loop can stop at a local minimum that is not a global optimum.

### Not Every NP-Hard Problem Has a PTAS

The existence of a PTAS/FPTAS depends on the specific problem and complexity assumptions. Do not infer from “there is a 2-approx algorithm” to “it can be tuned to get a (1+ε)-approx for any ε”. These are different classes of guarantees.

## 18. Randomized Approximation Algorithms

An algorithm using `Random` may carry guarantees such as:

- **In expectation:** e.g., in a MIN problem, `E[ALG]≤ρOPT`, where expectation is over internal random choices for a fixed input.
- **With high probability:** `P(ALG≤ρOPT)≥1−δ`.
- **On every run:** some algorithms use randomness for speedup while every returned solution still satisfies a deterministic worst-case bound.

Do not say “expected ρ-approx” means every seed achieves ρ. If the algorithm can produce an **infeasible** solution, it must specify and prove how that is handled: repair, reject, retry, or guarantee feasibility with the corresponding probability.

Running a few hundred seeds and observing good ratios **does not prove an expectation or probability bound**. Experiments help catch bugs and estimate performance within tested ranges, while theorems require probabilistic proofs.

## 19. Java 17+: Two Provable Algorithms and Independent Oracles

The program **`ApproximationGuaranteesDemo.java`** illustrates both MIN and MAX problems:

- `Graph` is a simple undirected graph **without self-loops**; its edge list may be empty.
- `approxVertexCover` scans edges and picks both endpoints of a maximal matching.
- `isVertexCover` verifies **every edge** is covered while rejecting duplicate or invalid indices.
- `exactVertexCover` enumerates all 2^n vertex subsets for n≤16 as an oracle.
- `CoverageInstance` represents subsets of U via an `int` bitmask, restricted to 1≤|U|≤20.
- `greedyMaxCoverage` picks the set with the largest **marginal gain**, breaking ties by smallest index.
- `exactMaxCoverage` enumerates all groups of ≤k sets for set count s≤16 as an oracle.
- `verifyCoverage` confirms selected sets are in range, non-repeating, and the covered count matches.
- `coverageFactor(k)` computes `1−(1−1/k)^k` for k≥1.
- `randomChecks` tests 500 graphs and 500 maximum coverage instances against the brute-force oracles.

Use brute-force oracles **only for testing**; approximation algorithms do not need an oracle to compute solutions on real inputs.

### Complete Program

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Random;

public class ApproximationGuaranteesDemo {
    record Edge(int u, int v) {}

    record Graph(int vertexCount, List<Edge> edges) {
        Graph {
            if (vertexCount < 0 || edges == null) {
                throw new IllegalArgumentException("Invalid graph");
            }
            edges = List.copyOf(edges);
            for (Edge edge : edges) {
                if (edge.u() < 0 || edge.v() < 0
                        || edge.u() >= vertexCount
                        || edge.v() >= vertexCount
                        || edge.u() == edge.v()) {
                    throw new IllegalArgumentException(
                            "Expected loop-free valid edges");
                }
            }
        }
    }

    record CoverResult(int[] vertices, int matchingSize) {
        CoverResult { vertices = vertices.clone(); }

        @Override
        public int[] vertices() { return vertices.clone(); }
    }

    static CoverResult approxVertexCover(Graph graph) {
        boolean[] chosen = new boolean[graph.vertexCount()];
        int matchingSize = 0;

        // Maximal matching: use an edge only when BOTH
        // endpoints are not incident to an earlier match.
        for (Edge edge : graph.edges()) {
            int u = edge.u(), v = edge.v();
            if (!chosen[u] && !chosen[v]) {
                chosen[u] = true;
                chosen[v] = true;
                matchingSize++;
            }
        }

        int[] selected = new int[2 * matchingSize];
        int index = 0;
        for (int v = 0; v < chosen.length; v++) {
            if (chosen[v]) selected[index++] = v;
        }
        return new CoverResult(selected, matchingSize);
    }

    static boolean isVertexCover(Graph graph, int[] vertices) {
        boolean[] chosen = new boolean[graph.vertexCount()];
        for (int v : vertices) {
            if (v < 0 || v >= chosen.length || chosen[v])
                return false;
            chosen[v] = true;
        }
        for (Edge edge : graph.edges()) {
            if (!chosen[edge.u()] && !chosen[edge.v()])
                return false;
        }
        return true;
    }

    static int exactVertexCover(Graph graph) {
        int n = graph.vertexCount();
        if (n > 16) {
            throw new IllegalArgumentException(
                    "Exponential oracle supports n <= 16");
        }
        int optimum = n;
        for (int mask = 0; mask < (1 << n); mask++) {
            int count = Integer.bitCount(mask);
            if (count >= optimum) continue;

            boolean feasible = true;
            for (Edge edge : graph.edges()) {
                if ((mask & (1 << edge.u())) == 0
                        && (mask & (1 << edge.v())) == 0) {
                    feasible = false;
                    break;
                }
            }
            if (feasible) optimum = count;
        }
        return optimum;
    }

    static void showCover(String label, Graph graph) {
        CoverResult solution = approxVertexCover(graph);
        if (!isVertexCover(graph, solution.vertices())) {
            throw new AssertionError("Vertex cover infeasible");
        }

        int optimum = exactVertexCover(graph);
        int size = solution.vertices().length;
        boolean bound = size <= 2 * optimum
                && size == 2 * solution.matchingSize();

        if (!bound) {
            throw new AssertionError("2-approximation violated");
        }

        String ratio = optimum == 0
                ? "undefined"
                : String.format(Locale.ROOT,
                        "%.3f", (double) size / optimum);

        System.out.printf(Locale.ROOT,
                "%s cover=%s matching=%d optimum=%d"
                + " ratio=%s bound2=%s%n",
                label, Arrays.toString(solution.vertices()),
                solution.matchingSize(), optimum, ratio, bound);
    }

    record CoverageInstance(int universeSize, int[] masks,
            int budget) {
        CoverageInstance {
            if (masks == null
                    || universeSize < 1 || universeSize > 20
                    || budget < 0 || budget > masks.length) {
                throw new IllegalArgumentException(
                        "Invalid coverage instance");
            }
            masks = masks.clone();
            int limit = 1 << universeSize;
            for (int mask : masks) {
                if (mask < 0 || mask >= limit)
                    throw new IllegalArgumentException(
                            "Mask exceeds the universe");
            }
        }

        @Override
        public int[] masks() { return masks.clone(); }
    }

    record CoverageResult(int[] selected, int coveredCount) {
        CoverageResult { selected = selected.clone(); }

        @Override
        public int[] selected() { return selected.clone(); }
    }

    static CoverageResult greedyMaxCoverage(
            CoverageInstance instance) {
        int[] masks = instance.masks();
        boolean[] used = new boolean[masks.length];
        int[] chosen = new int[instance.budget()];
        int count = 0;
        int union = 0;

        for (int step = 0; step < instance.budget(); step++) {
            int best = -1;
            int gain = 0;

            for (int j = 0; j < masks.length; j++) {
                if (used[j]) continue;
                int newElements =
                        Integer.bitCount(masks[j] & ~union);
                if (newElements > gain) {
                    gain = newElements;
                    best = j;
                }
            }

            // Nothing else increases the covered union.
            if (best == -1) break;

            used[best] = true;
            chosen[count++] = best;
            union |= masks[best];
        }

        return new CoverageResult(
                Arrays.copyOf(chosen, count),
                Integer.bitCount(union));
    }

    static int exactMaxCoverage(CoverageInstance instance) {
        int[] masks = instance.masks();
        if (masks.length > 16) {
            throw new IllegalArgumentException(
                    "Exponential oracle supports <=16 sets");
        }
        int optimum = 0;
        for (int subset = 0; subset < (1 << masks.length);
                subset++) {
            if (Integer.bitCount(subset) > instance.budget())
                continue;
            int union = 0;
            for (int i = 0; i < masks.length; i++) {
                if ((subset & (1 << i)) != 0)
                    union |= masks[i];
            }
            optimum = Math.max(
                    optimum, Integer.bitCount(union));
        }
        return optimum;
    }

    static boolean verifyCoverage(
            CoverageInstance instance, CoverageResult result) {
        int[] masks = instance.masks();
        int[] indices = result.selected();
        if (indices.length > instance.budget()) return false;

        boolean[] used = new boolean[masks.length];
        int union = 0;
        for (int index : indices) {
            if (index < 0 || index >= masks.length || used[index])
                return false;
            used[index] = true;
            union |= masks[index];
        }
        return Integer.bitCount(union) == result.coveredCount();
    }

    static double coverageFactor(int k) {
        if (k <= 0) return 0.0;
        return 1.0 - Math.pow(1.0 - 1.0 / k, k);
    }

    static boolean coverageGuarantee(
            CoverageInstance instance,
            CoverageResult result, int optimum) {
        if (instance.budget() == 0)
            return optimum == 0 && result.coveredCount() == 0;
        return result.coveredCount() + 1e-9
                >= coverageFactor(instance.budget()) * optimum;
    }

    static void showCoverage(
            String label, CoverageInstance instance) {
        CoverageResult greedy = greedyMaxCoverage(instance);
        if (!verifyCoverage(instance, greedy)) {
            throw new AssertionError("Infeasible coverage result");
        }

        int optimum = exactMaxCoverage(instance);
        if (greedy.coveredCount() > optimum
                || !coverageGuarantee(instance, greedy, optimum)) {
            throw new AssertionError(
                    "Coverage approximation bound failed");
        }

        String ratio = optimum == 0 ? "undefined"
                : String.format(Locale.ROOT,
                        "%.3f",
                        (double) greedy.coveredCount() / optimum);

        System.out.printf(Locale.ROOT,
                "%s chosen=%s covered=%d optimum=%d"
                + " fraction=%s guarantee=%s%n",
                label, Arrays.toString(greedy.selected()),
                greedy.coveredCount(), optimum, ratio, true);
    }

    static void randomChecks() {
        Random random = new Random(4702026L);

        for (int test = 0; test < 500; test++) {
            int n = 1 + random.nextInt(10);
            List<Edge> edges = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = u + 1; v < n; v++) {
                    if (random.nextDouble() < 0.30)
                        edges.add(new Edge(u, v));
                }
            }

            Graph graph = new Graph(n, edges);
            CoverResult approx = approxVertexCover(graph);
            int opt = exactVertexCover(graph);
            if (!isVertexCover(graph, approx.vertices())
                    || approx.vertices().length > 2 * opt
                    || approx.vertices().length
                            != 2 * approx.matchingSize()) {
                throw new AssertionError(
                        "Failed randomized Vertex Cover test");
            }
        }
        System.out.println("graphRandom=PASS (500 cases)");

        for (int test = 0; test < 500; test++) {
            int universe = 1 + random.nextInt(12);
            int count = 1 + random.nextInt(9);
            int[] masks = new int[count];
            for (int i = 0; i < count; i++)
                masks[i] = random.nextInt(1 << universe);

            int budget = random.nextInt(
                    Math.min(count, 4) + 1);
            CoverageInstance instance =
                    new CoverageInstance(universe, masks, budget);
            CoverageResult approx = greedyMaxCoverage(instance);
            int opt = exactMaxCoverage(instance);

            if (!verifyCoverage(instance, approx)
                    || approx.coveredCount() > opt
                    || !coverageGuarantee(instance, approx, opt)) {
                throw new AssertionError(
                        "Failed randomized Coverage test");
            }
        }
        System.out.println("coverageRandom=PASS (500 cases)");
    }

    public static void main(String[] args) {
        Graph path = new Graph(4, List.of(
                new Edge(0, 1),
                new Edge(1, 2),
                new Edge(2, 3)));
        Graph triangle = new Graph(3, List.of(
                new Edge(0, 1),
                new Edge(1, 2),
                new Edge(0, 2)));
        Graph star = new Graph(6, List.of(
                new Edge(0, 1), new Edge(0, 2),
                new Edge(0, 3), new Edge(0, 4),
                new Edge(0, 5)));
        Graph empty = new Graph(5, List.of());

        showCover("path", path);
        showCover("triangle", triangle);
        showCover("star", star);
        showCover("empty", empty);

        // Intentional weighted counterexample:
        // the unweighted 2-approximation does NOT apply.
        int selectedBothWeight = 100 + 1;
        int optimalWeight = 1;
        System.out.println(
                "weightedCounterexample greedyCost="
                + selectedBothWeight + " optimum=" + optimalWeight
                + " bound2=" + (selectedBothWeight <= 2*optimalWeight));

        // 3 sets on 6 elements; k=2.
        // S0={0,1,2,3}, S1={0,1,4}, S2={2,3,5}.
        CoverageInstance gap =
                new CoverageInstance(6,
                        new int[]{15, 19, 44}, 2);
        showCoverage("coverageGap", gap);

        CoverageInstance full =
                new CoverageInstance(6,
                        new int[]{7, 24, 32}, 3);
        showCoverage("coverageFull", full);

        CoverageInstance zero =
                new CoverageInstance(6,
                        new int[]{15, 19, 44}, 0);
        showCoverage("zeroBudget", zero);

        try {
            new Graph(2, List.of(new Edge(0, 0)));
            throw new AssertionError("Expected self-loop rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("selfLoop=rejected");
        }

        try {
            new CoverageInstance(3, new int[]{8}, 1);
            throw new AssertionError("Expected invalid mask rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidMask=rejected");
        }

        randomChecks();
    }
}
~~~

### Compiling and Running

~~~bash
javac -encoding UTF-8 ApproximationGuaranteesDemo.java
java ApproximationGuaranteesDemo
~~~

**Exact expected output:**

~~~text
path cover=[0, 1, 2, 3] matching=2 optimum=2 ratio=2.000 bound2=true
triangle cover=[0, 1] matching=1 optimum=2 ratio=1.000 bound2=true
star cover=[0, 1] matching=1 optimum=1 ratio=2.000 bound2=true
empty cover=[] matching=0 optimum=0 ratio=undefined bound2=true
weightedCounterexample greedyCost=101 optimum=1 bound2=false
coverageGap chosen=[0, 1] covered=5 optimum=6 fraction=0.833 guarantee=true
coverageFull chosen=[0, 1, 2] covered=6 optimum=6 fraction=1.000 guarantee=true
zeroBudget chosen=[] covered=0 optimum=0 fraction=undefined guarantee=true
selfLoop=rejected
invalidMask=rejected
graphRandom=PASS (500 cases)
coverageRandom=PASS (500 cases)
~~~

### Explaining the Results

**path:** the matching has two disjoint edges; taking all four endpoints yields ALG=4, while the brute-force oracle finds OPT=2. Actual ratio 2.000, hitting the 2-approx bound.

**triangle:** the algorithm picks both endpoints of the first edge; this is also an optimal vertex cover of size 2, ratio 1.000.

**star:** one matching edge leads to selecting the center and one leaf; the optimal solution needs only the center. The algorithm hits ratio 2.

**empty:** a graph with no edges has the empty solution with cost 0. The inequality ALG≤2OPT holds, while 0/0 is undefined.

**weightedCounterexample:** a single edge whose two vertices have weights 100 and 1. Picking both costs 101, whereas the optimum costs 1. This is why **the unweighted proof must not be transferred** to the weighted setting.

**coverageGap:** greedy picks S₀ then S₁, covering 5 of 6 elements, while the oracle picks S₁ and S₂ to cover all 6. Ratio 5/6≈0.833, exceeding the α₂=0.75 guarantee.

**coverageFull:** with k=3, three disjoint sets cover the entire 6-element universe. ALG=OPT=6.

**zeroBudget:** no sets may be picked, so ALG=OPT=0; the empirical ratio is undefined, yet the constraint and guarantee are both satisfied.

**selfLoop:** graphs are modeled as simple loop-free graphs; the constructor rejects inputs with edge (0,0), preventing applying the matching proof outside its model.

**invalidMask:** a universe of size 3 allows only bits 0, 1, 2; mask 8 uses bit 3 and is rejected.

**graphRandom:** 500 graphs of at most 10 vertices, small enough to compute **exact OPT** across all 2^n vertex subsets. Every run verifies vertex cover feasibility and `|C|≤2OPT`.

**coverageRandom:** 500 instances with universe ≤12 elements, ≤9 sets, and k≤4. The oracle enumerates all combinations of selected sets (including the empty set); every run checks feasibility, ALG≤OPT, and `ALG≥α_k OPT`.

**Limitation:** seeded tests and finite test counts only prove the code behaves properly on the tested inputs. **The worst-case guarantee proof** comes from the matching and marginal-gain arguments above, not from 500 tests passing.

## 20. Correctness Analysis of the Algorithms and Oracles

### 20.1. Vertex Cover Feasibility

Each edge is scanned:

- If neither endpoint is chosen, both are immediately added to C.
- If at least one endpoint is already chosen, the edge is already covered.

Hence after scanning all edges, every edge is covered. This invariant ensures the result is **feasible for every simple undirected graph**.

### 20.2. Vertex Cover Approximation Proof

Whenever a new matching edge is chosen, its endpoints do not belong to any earlier matching edge, so the new edge shares no endpoints with M. OPT must contain at least one vertex from each edge in M, implying `OPT≥|M|`. The algorithm picks exactly 2|M| vertices, so `ALG≤2OPT`.

### 20.3. Maximum Coverage Feasibility

Each greedy round selects an unused index, up to at most k rounds. Inputs use valid bitmasks within the universe so the union has no out-of-range bits. `verifyCoverage` recomputes the union of selected sets and verifies the reported covered count.

### 20.4. Maximum Coverage Approximation Proof

Since an optimal solution uses at most k sets, at greedy step i there must exist a set in the optimal solution with marginal gain at least `(OPT−g_i)/k`, unless OPT is already reached. Greedy chooses the largest gain, so the remaining gap to optimum shrinks by a factor of at most `1−1/k` each round. After k rounds, `ALG≥[1−(1−1/k)^k]OPT`.

### 20.5. Independent Brute-Force Oracles

Neither oracle uses the selection logic of the approximation algorithm:

- `exactVertexCover` tests every vertex mask and accepts if **all edges** are covered.
- `exactMaxCoverage` tests every set mask of size ≤k and directly counts elements in the union.

Thus they can catch edge-selection bugs, marginal-gain bugs, objective calculation bugs, and feasibility failures instead of circularly validating the algorithm against itself.

## 21. Comparing Theoretical Factors with Practical Quality

A 2-approx algorithm is not necessarily worse than an unguaranteed heuristic on a given benchmark suite. On benchmarks, one might observe:

| Input | OPT | 2-Approx Algorithm | Actual Ratio |
| --- | ---: | ---: | ---: |
| 4-vertex path | 2 | 4 | 2.0 |
| Triangle | 2 | 2 | 1.0 |
| 6-vertex star | 1 | 2 | 2.0 |

Inspecting the actual ratio column is useful for **measuring quality on a dataset**, but the 2-approx guarantee is independent of this table.

If another heuristic returns 2 on the four-vertex path, i.e., hits OPT, it is better on that instance. However, without a proof for all graphs, that heuristic cannot be called a general 1-approx algorithm.

### Metrics Worth Recording

- Feasibility rate: proportion of outputs satisfying all constraints (ideally 100% for a standard approximation algorithm).
- ALG value and the concrete solution.
- OPT if computable, or a certified bound L/U.
- Actual ratio when OPT>0.
- Running time and memory usage.
- Input size and structure (n, m, k, sparsity, set overlap).
- Seed if the algorithm uses randomness.
- Instances hitting near the worst-case bound.

Never **drop hard inputs from a results table** after seeing their ratios. Doing so introduces evaluation bias.

## 22. Common Reasoning Errors

1. Computing an approximation ratio for an **infeasible** solution.
2. Reporting only a numerical value without being able to reconstruct the solution.
3. Confusing “found a solution” with “found the optimum”.
4. Mixing up MIN and MAX when setting the inequality direction.
5. Applying MIN's `ALG≤ρOPT` to MAX without changing the measurement convention.
6. Taking MAX's α<1 and calling it a factor ρ≥1.
7. Assuming ρ smaller than 1 is always good for a MIN problem.
8. Assuming α larger than 1 is always good for a MAX problem.
9. Dividing ALG/OPT when OPT=0.
10. Applying standard ratio definitions to negative-valued functions without a proper convention.
11. Adding a constant to the objective to make the ratio look prettier.
12. Using a feasible solution of a MIN problem as a **lower bound** on OPT.
13. Using a feasible solution of a MAX problem as an **upper bound** on OPT.
14. Claiming a 2-approx certificate without exhibiting a proving lower/upper bound.
15. Confusing a maximal matching with a maximum-cardinality matching.
16. Taking endpoints of a non-maximal matching and leaving edges uncovered.
17. Transferring unweighted Vertex Cover's 2-approx to the weighted version without a proof.
18. Forgetting to check for self-loops when the proof applies only to simple graphs.
19. Thinking taking both endpoints of every edge is a 2-approx (can select vastly more vertices than OPT).
20. Counting covered elements by summing set sizes, forgetting to deduplicate overlaps.
21. Selecting Maximum Coverage sets by **initial size** without updating marginal gain.
22. Picking more than k sets and still reporting the solution as feasible.
23. Picking a set index repeatedly when each set may only be chosen once.
24. Assuming greedy Maximum Coverage always finds OPT.
25. Confusing Maximum Coverage with Minimum Set Cover.
26. Applying α=1−1/e to non-monotone or non-submodular objectives.
27. Applying the theorem to heterogeneous cost constraints without adapting the algorithm.
28. Running the brute-force oracle on large n and concluding the approximation algorithm is exponential.
29. Using 500 random tests as proof of a worst-case factor.
30. Testing only easy inputs and claiming the empirical ratio is a general bound.
31. Confusing expected approximation with a guarantee holding on **every run**.
32. Mixing up additive and multiplicative bounds.
33. Assuming having a 2-approx algorithm guarantees a PTAS exists.
34. Treating a heuristic that performs well on benchmarks as a proven approximation algorithm.
35. Failing to prove feasibility before proving the approximation factor.
36. Forgetting to check whether OPT exists or the input is infeasible.
37. Forgetting that the LP optimum of a relaxation need not be a feasible integer solution.
38. Failing to state clearly whether graphs are unweighted or elements have weights.
39. Omitting the tie-breaking rule when deterministic output across runs is desired.
40. Treating `bound2=true` on a single example as proof of a theorem instead of giving a combinatorial proof.

## 23. Exercises with Solutions

**Exercise 1.** What is a feasible solution? **Answer:** a solution satisfying **all constraints** of the input.

**Exercise 2.** In a MIN problem, how does a feasible solution's value relate to OPT? **Answer:** `ALG≥OPT`.

**Exercise 3.** In a MAX problem, what is the corresponding relation? **Answer:** `ALG≤OPT`.

**Exercise 4.** What inequality expresses a 2-approx guarantee for MIN? **Answer:** `ALG≤2OPT`.

**Exercise 5.** For MAX with α=0.8, what does it mean? **Answer:** `ALG≥0.8OPT`, at least 80% of the optimal value.

**Exercise 6.** What ρ≥1 corresponds to α=0.8 in MAX? **Answer:** `ρ=1/0.8=1.25`.

**Exercise 7.** If ALG=12 and OPT=8 in a MIN problem, what is the actual ratio? **Answer:** 1.5.

**Exercise 8.** If ALG=8 and OPT=10 in a MAX problem, what is the actual fraction? **Answer:** 0.8.

**Exercise 9.** When OPT=0 and ALG=0, what is ALG/OPT? **Answer:** undefined; check the guarantee inequality instead of dividing 0/0.

**Exercise 10.** Why is an infeasible result with a great objective value meaningless? **Answer:** OPT is defined solely over the **feasible solution set**.

**Exercise 11.** For MIN, which bound L≤OPT helps prove ρ-approx? **Answer:** if ALG≤ρL, then ALG≤ρOPT.

**Exercise 12.** For MAX, which bound U≥OPT helps prove α-approx? **Answer:** if ALG≥αU, then ALG≥αOPT.

**Exercise 13.** In Vertex Cover, what property must set C have? **Answer:** every edge has at least one endpoint in C.

**Exercise 14.** What is a matching? **Answer:** a set of edges sharing no vertices.

**Exercise 15.** Is a maximal matching always a maximum matching? **Answer:** no; maximal merely means no further edge can be added.

**Exercise 16.** Why is the size of a matching a lower bound for Vertex Cover OPT? **Answer:** each matching edge requires its own covering vertex because matching edges share no endpoints.

**Exercise 17.** Why does the maximal matching algorithm select 2|M| vertices? **Answer:** it selects both endpoints of each edge, and the edges in M are vertex-disjoint.

**Exercise 18.** What follows from `OPT≥|M|` and `ALG=2|M|`? **Answer:** `ALG≤2OPT`.

**Exercise 19.** On a 4-vertex path with three consecutive edges, what does greedy produce under the lesson's edge order? **Answer:** {0,1,2,3}; OPT=2; ratio 2.

**Exercise 20.** On a triangle, is greedy picking 0,1 optimal? **Answer:** yes, OPT=2 and ALG=2.

**Exercise 21.** On a star with five leaves, what value does greedy get by picking the center and one leaf? **Answer:** 2, whereas OPT=1.

**Exercise 22.** For Vertex Cover with weights 100 and 1 on one edge, what ratio does picking both give? **Answer:** 101/1=101; not a 2-approx.

**Exercise 23.** Does Maximum Coverage select at most k sets or exactly k sets? **Answer:** **at most k** sets in this model, stopping early if additional sets add no coverage.

**Exercise 24.** What is the marginal gain of S relative to covered set A? **Answer:** `|S \ A|`.

**Exercise 25.** Why not use original size |S| instead of marginal gain? **Answer:** already-covered elements contribute no new value.

**Exercise 26.** With U={0,…,5}, sets S₀,S₁,S₂ from the example, and k=2, how many elements does greedy cover? **Answer:** 5.

**Exercise 27.** In that example, what is OPT? **Answer:** 6 using S₁ and S₂.

**Exercise 28.** What is greedy's fraction in Exercise 27? **Answer:** 5/6≈0.8333.

**Exercise 29.** What is the α_k guarantee of greedy Maximum Coverage? **Answer:** `1−(1−1/k)^k` for k≥1.

**Exercise 30.** For k=2, what is α_k? **Answer:** 3/4.

**Exercise 31.** As k grows large, what limit does α_k approach? **Answer:** `1−1/e≈0.63212`.

**Exercise 32.** For MAX, α=1−1/e corresponds to roughly what ρ? **Answer:** `1/(1−1/e)≈1.582`.

**Exercise 33.** Why can an `int` bitmask represent a 6-element universe? **Answer:** each element corresponds to one bit; bitwise OR computes union and `bitCount` gives the number of distinct elements.

**Exercise 34.** When k=0, how many sets can a feasible Maximum Coverage solution pick? **Answer:** 0 sets, with coverage value 0.

**Exercise 35.** How many vertex subsets does brute-force Vertex Cover examine for n vertices? **Answer:** 2^n.

**Exercise 36.** How many subsets of s sets does brute-force Maximum Coverage inspect at most? **Answer:** 2^s, filtering out subsets of size >k.

**Exercise 37.** How do PTAS and FPTAS differ? **Answer:** PTAS is polynomial in n for fixed ε; FPTAS is polynomial simultaneously in n and 1/ε.

**Exercise 38.** Does seeing a ratio of 1.1 across 100 inputs prove a 1.1-approx? **Answer:** no; worst-case bounds require a proof for all inputs in the domain.

**Exercise 39.** If an algorithm has expected guarantee `E[ALG]≤2OPT` for MIN, is every run guaranteed to be ≤2OPT? **Answer:** no, expectation and per-run guarantees are distinct properties.

**Exercise 40.** What should be recorded in a benchmark report evaluating an approximation? **Answer:** solution and feasibility, ALG, OPT or certified bound, ratio when valid, input scale, time, memory, and seed if randomized.

## 24. Practical Application Checklist

1. Have the input, candidate solution domain, and **all constraints** been specified?
2. Is the objective a MIN or MAX problem?
3. Does the algorithm produce a **feasible solution**, not just a number?
4. Is ALG computed from the actual constructed solution?
5. Is OPT defined as the best value over **all feasible solutions**?
6. Can OPT be 0 or negative; has an appropriate metric convention been set?
7. For MIN, is the factor of the form `ALG≤ρOPT` with ρ≥1?
8. For MAX, is the factor of the form `ALG≥αOPT` with α≤1, or properly using ρ=1/α?
9. Do you distinguish a factor **proven for all inputs** from a ratio merely observed on benchmarks?
10. Do you have a **lower bound** on OPT for MIN or an **upper bound** on OPT for MAX strong enough for the proof?
11. If using a matching for Vertex Cover, is the constructed matching **maximal**?
12. Does the returned vertex set cover every edge?
13. Do you avoid applying the unweighted 2-bound to weighted Vertex Cover?
14. If solving Maximum Coverage, is gain computed as the **number of new elements**?
15. Is the list of chosen sets free of duplicates and of size ≤k?
16. Have you checked the **monotone/submodular/cardinality constraint** assumptions of the 1−1/e guarantee?
17. Do you distinguish Maximum Coverage from Minimum Set Cover?
18. For large data, do you avoid brute force and bitmasks beyond their representation capacity?
19. When verifying the algorithm, do you have an exact oracle on small inputs **independent of the greedy selection logic**?
20. Have you tested OPT=0, empty graphs, edge-order permutations, and worst-case tight examples?
21. Have you recorded time, memory, solution values, and seeds when measuring practical quality?
22. Do you distinguish worst-case guarantees from expectation/high-probability guarantees for randomized algorithms?
23. When using LP relaxation, do you know which side of OPT the LP bound lies on and how fractional solutions are rounded?
24. When using PTAS/FPTAS, are parameter ε and complexity in n and 1/ε clearly stated?
25. If only a heuristic is used, do you honestly state **no approximation factor guarantee is proven**?
26. When the objective changes or weights are added, do you re-prove the factor instead of copying old conclusions?

**Remember:** a trustworthy approximation algorithm requires **(1) a feasible solution**, **(2) an accurate objective value ALG**, and **(3) a proof comparing against OPT**. For MIN, find a **lower bound** to prove `ALG≤ρOPT`; for MAX, find an **upper bound** or analyze marginal gain to prove `ALG≥αOPT`. Unweighted Vertex Cover uses maximal matching for **ρ=2**, and Maximum Coverage uses greedy marginal gain for **α≥1−1/e**. An observed ratio on a few inputs is an **empirical result**, never a substitute for a worst-case guarantee proof.
