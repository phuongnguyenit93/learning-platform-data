# Approximation Guarantees for Minimization and Maximization Problems

An **approximation algorithm with guarantee** is an algorithm that produces a feasible solution together with a **mathematical bound on solution quality** relative to the problem's optimal value. The algorithm may not find the best solution, but the proof guarantees the solution is **no worse than the committed bound** on every input satisfying the assumptions.

The easiest mistake to make is that **the inequality direction depends on the objective**:

- For **minimization**, a feasible result ALG is usually **no smaller than** OPT. A guarantee with factor ρ≥1 has the form **OPT≤ALG≤ρ·OPT**, when the objective function and ratio conditions allow.
- For **maximization**, a feasible result ALG is usually **no larger than** OPT. A guarantee by retention fraction β∈(0,1] has the form **β·OPT≤ALG≤OPT**, when objective values are nonnegative.
- To use the same factor ρ≥1 for maximization, one can write **OPT/ρ≤ALG≤OPT**, equivalent to β=1/ρ on instances with OPT>0.

An approximation guarantee **differs from a benchmark observation** that solutions are usually “pretty good”. It also **differs from floating-point numerical approximation**: an approximation algorithm can perform every arithmetic operation exactly while deliberately choosing an approximately optimal solution to save time.

This lesson belongs to **Approximation and Heuristics**, covering: formal definitions, ratio directions for min/max, OPT=0 or negative cases, additive/multiplicative guarantees, proofs via lower/upper bounds, two classic illustrative algorithms (**2-approximation Vertex Cover** and **greedy Maximum Coverage**), PTAS/FPTAS classes, heuristics, randomized approximation, testing with exact oracles, and **standalone Java 17+** code.

## 1. Defining the Optimization Problem First

An optimization problem is not just a function. A complete specification consists of:

1. **The set of valid inputs** I.
2. **The feasible solution set** F(I) for each input I.
3. **The objective function** c(I,s) evaluated on feasible solutions s∈F(I).
4. **The optimization direction:** minimization or maximization.

For minimization:

**OPT(I)=min{c(I,s):s∈F(I)}**.

For maximization:

**OPT(I)=max{c(I,s):s∈F(I)}**.

Assume the extremum is finite and attained; otherwise, the problem must separately specify infeasible, unbounded, or infimum/supremum-only cases.

Algorithm A takes I and returns a solution **s_A(I)∈F(I)**. Its value is called:

**ALG(I)=c(I,s_A(I))**.

**An approximation guarantee is meaningful only if the returned solution is feasible.** A minimization solution with an unusually low cost achieved by violating constraints is not considered a near-optimal solution.

### Vertex Cover Example

Given an undirected graph G=(V,E), find a vertex set C such that **every edge (u,v) has u∈C or v∈C**, minimizing |C|. This is **Minimum Vertex Cover**.

A tiny set that leaves an edge uncovered is **infeasible**, even if its |C| value is lower than the optimum.

### Maximum Coverage Example

Given a universe U, subsets S₀,...,Sₘ₋₁, and a budget k, select at most k sets so that the **number of distinct covered elements is maximized**. This is **Maximum Coverage with a cardinality budget**.

Selecting k+1 sets might cover more elements, but it **violates the budget** and is not a valid solution.

## 2. Guarantees for Minimization: Closer to 1 Is Better

For a minimization problem with **OPT>0**, the solution ratio is:

**r_min(I)=ALG(I)/OPT(I)**.

Because ALG is the value of a feasible solution and OPT is the smallest:

**r_min(I)≥1**.

An algorithm has a **ρ-approximation guarantee** if on every valid instance in scope:

**ALG(I)≤ρ·OPT(I)**,

with **ρ≥1**.

For example, if OPT=10:

- ALG=10 ⇒ ratio 1, optimal.
- ALG=12 ⇒ ratio 1.2.
- ALG=20 ⇒ ratio 2.
- ALG=100 ⇒ ratio 10, fails the 2-guarantee.

**A 2-approx guarantee** means **ALG does not exceed twice the optimal value**, not that the error is “2 units” or “2%”.

### Cost Minimization Cases

When the objective is delivery cost, covering vertices, total weight, or number of machines, a factor greater than 1 allows returning a solution “higher than optimal” within a bounded margin.

Do not flip the direction to ALG≥ρ·OPT and call that a guarantee: that inequality usually just says the solution is bad.

## 3. Guarantees for Maximization: Retention Closer to 1 Is Better

For a maximization problem with **OPT>0** and nonnegative solution values:

**r_max(I)=ALG(I)/OPT(I)**.

Because ALG≤OPT:

**0≤r_max(I)≤1**.

An algorithm is a **β-approximation by retention fraction** if:

**ALG(I)≥β·OPT(I)**,

with **0<β≤1**.

For example, if OPT=100:

- ALG=100 ⇒ 100% of optimal.
- ALG=90 ⇒ retains 90% of value.
- ALG=75 ⇒ retains 75% of value.
- ALG=60 ⇒ fails the β=0.75 guarantee.

Another convention uses a **factor ρ≥1** for both min and max:

**OPT(I)≤ρ·ALG(I)**.

When ALG>0, this is equivalent to:

**OPT/ALG≤ρ**.

For example, β=0.5 corresponds to ρ=2. Because literature uses both conventions, writing “2-approx for a max problem” requires **stating the formula** to prevent misunderstanding.

## 4. Quick-Reference Table for Inequality Directions

| Problem Type | Relation for All Feasible Solutions | Common Multiplicative Guarantee | Meaning |
| --- | --- | --- | --- |
| Minimization | ALG≥OPT | ALG≤ρ·OPT, ρ≥1 | Solution costs at most ρ times optimal |
| Maximization | ALG≤OPT | ALG≥β·OPT, 0<β≤1 | Achieves at least β of optimal value |
| Maximization, ρ convention | ALG≤OPT | ALG≥OPT/ρ, ρ≥1 | Off by at most a factor of ρ |
| Minimization, additive guarantee | ALG≥OPT | ALG≤OPT+ε | Exceeds by at most ε units |
| Maximization, additive guarantee | ALG≤OPT | ALG≥OPT−ε | Falls short by at most ε units |

**Multiplicative and additive guarantees are not interchangeable.** A 5-unit gap can be huge when OPT=1, yet negligible when OPT=1,000,000.

### When a Problem Uses “Approximation Ratio”

There are two widespread conventions:

1. **Ratio always ≥1:** max{ALG/OPT,OPT/ALG}, when both values are positive.
2. **Fraction achieved in max problems:** ALG/OPT∈[0,1], called the preservation/retention ratio.

Therefore always read the **definition in the textbook or problem statement**, not just the label “ratio”.

## 5. When OPT Is 0, Negative, or Solutions Are Unbounded

The ratio **ALG/OPT** is undefined when OPT=0. Some problems still have a **meaningful approximation inequality** at OPT=0, but one must never write 0/0=1.

Example: **Minimum Vertex Cover** on an edgeless graph:

- OPT=0.
- A correct vertex cover algorithm can return the empty set C=∅, ALG=0.
- The inequality ALG≤2OPT becomes 0≤0, **true**.
- However, the ratio ALG/OPT is 0/0, **undefined**.

Example: **Maximum Coverage** with k=0:

- At most 0 sets may be picked.
- OPT=ALG=0.
- The inequality ALG≥βOPT holds for every β≤1, yet 0/0 still cannot be used as an empirical metric.

### Negative Values Make Ratios Dangerous

If OPT<0, division can flip signs and ratios no longer reflect quality as intended. For min, multiplying negative OPT by ρ>1 yields a threshold **smaller than OPT**, contradicting feasibility. For max, saying “retains 80% of a negative profit” is likewise ambiguous.

An adjusted definition is required: e.g., **additive guarantee**, normalized gap, shifted objective with proven bounds, or a strictly nonnegative formulation. **Do not simply add a constant to the objective and keep the old factor claim.**

## 6. Multiplying and Adding Constants to the Objective Function

### Multiplying by a Positive Constant

If all costs in a min problem are multiplied by λ>0, both ALG and OPT scale by λ. When OPT>0:

**(λALG)/(λOPT)=ALG/OPT**.

Hence multiplicative ratios are invariant under scaling units by a common positive factor.

### Adding a Constant

If C is added to every solution's value:

**ALG'=ALG+C**.

**OPT'=OPT+C**.

Then:

**(ALG+C)/(OPT+C)** generally **differs from ALG/OPT**.

Min problem example:

- OPT=1, ALG=2 ⇒ ratio 2.
- Add 100 to every cost ⇒ OPT'=101, ALG'=102, ratio ≈1.0099.

The algorithm has not found a better choice, yet the new ratio looks much closer to 1.

Similarly, for a max problem with OPT=10, ALG=5 giving ALG/OPT=0.5, adding 100 to every solution turns the ratio into 105/110≈0.9545.

**Conclusion:** multiplicative guarantees are not invariant under shifting objective values. When designing an approximation metric, ensure zero has a natural meaning and data are nonnegative.

## 7. Worst-Case Guarantees vs. Average Quality

A **worst-case 2-approx** statement means:

**For every valid instance I, ALG(I)≤2OPT(I)**.

It does not say most instances have ratio 2. On many inputs, the algorithm may return the exact optimum or something much closer to optimal.

Conversely, if 10,000 random inputs yield an **average ratio of 1.03**, that is **empirical** evidence of quality on a test distribution, not a proof that the ratio is always ≤1.03.

### Best-Case vs. Worst-Case Approximation Quality

Ratios vary by instance. The **guarantee factor** bounds the worst-case scenario within the defined input class. One optimal run does not turn the worst-case guarantee into 1.

### Do Not Forget Running Time

An algorithm returning the exact optimum has factor 1, yet if it takes **2^n** time it is not normally called a **useful polynomial-time approximation algorithm** in hard combinatorial optimization.

In approximation algorithms research, one generally cares about **polynomial running time** alongside quality guarantees.

## 8. Lower and Upper Bounds as Proof Tools

Many approximation proofs **do not need to compute the true OPT**, because OPT can be very hard to find.

For a **min** problem, if we find a lower bound LB such that:

**LB≤OPT≤ALG**,

and prove:

**ALG≤ρ·LB**,

then it follows that:

**ALG≤ρ·OPT**.

For a **max** problem, if we have an upper bound UB such that:

**ALG≤OPT≤UB**,

and prove:

**ALG≥β·UB**,

then it follows that:

**ALG≥β·OPT**.

### Post-Run Certificates

For a specific instance, if a min algorithm yields ALG=20 and we know LB=15, then:

**ALG/OPT≤20/15=4/3**, provided LB>0.

If a max algorithm yields ALG=70 and we know UB=80, then:

**ALG/OPT≥70/80=0.875**, provided UB>0.

These instance-specific bounds can be tighter than the algorithm's general guarantee factor.

### What Role Does Relaxation Play?

A **relaxation** enlarges the feasible set or simplifies the problem:

- For min: the optimum of the relaxation is usually a **lower bound**.
- For max: the optimum of the relaxation is usually an **upper bound**.

Examples include LP relaxation, SDP, or simple combinatorial bounds. However, **not every relaxation is easy to solve**; and having an LB/UB still requires a rounding/recovery step to build an integer approximation algorithm.

## 9. Example 1 — Minimum Vertex Cover

Given a simple undirected graph G=(V,E), a **vertex cover** is a set C⊆V such that every edge e=(u,v) has at least one endpoint in C.

Objective:

**minimize |C|**.

Star graph example:

~~~text
        1
        |
    2 --0-- 3
~~~

Edges:

**(0,1), (0,2), (0,3)**.

Set {0} covers all three edges, so:

**OPT=1**.

Set {0,1} also covers every edge, using 2 vertices:

**ALG=2**, ratio **ALG/OPT=2**.

General Minimum Vertex Cover is NP-hard, so a polynomial solution with a guaranteed bound is a useful choice when absolute optimality is unnecessary.

### Do Not Confuse Vertex Cover with Edge Cover

Vertex cover **picks vertices to cover edges**. Edge cover **picks edges to cover vertices**. The two problems have different definitions, solutions, and algorithms.

## 10. 2-Approx Algorithm via Maximal Matching

Idea:

1. Initialize C=∅.
2. Scan each edge (u,v).
3. If **neither u nor v has been added** to C, add **both** to C.
4. After scanning all edges, return C.

The edges that trigger adding both endpoints form a **matching** M: no two chosen edges share a vertex.

Because after picking an edge both of its endpoints belong to C, every edge chosen afterward has two previously unchosen endpoints, so edges in M are pairwise vertex-disjoint.

### Pseudocode

~~~text
APPROX_VERTEX_COVER(V, E):
    chosen[0..V-1] = false
    matchingSize = 0

    for each edge (u,v):
        if not chosen[u] and not chosen[v]:
            chosen[u] = true
            chosen[v] = true
            matchingSize++

    return {v | chosen[v]}, matchingSize
~~~

In this construction M is a **maximal matching**: no further edge can be added while staying vertex-disjoint, because upon termination every edge has at least one endpoint already selected by M.

**Maximal does not mean maximum.** We do not need the largest matching to prove the factor of 2.

## 11. Proof of Feasibility for the Vertex Cover Algorithm

Consider any edge (u,v). When the loop inspects that edge, there are two cases:

- **At least one of u or v is already chosen:** the edge is already covered and never loses coverage.
- **Neither endpoint is chosen:** the algorithm adds both u and v, so the edge becomes covered.

Since all edges are scanned, upon termination:

**Every edge has at least one endpoint in C**.

Hence **C is a feasible vertex cover**.

This step is independent of approximation quality. Without feasibility, a small set |C| can still be invalid.

### Edgeless Graphs

If E=∅, the loop picks no vertices:

**C=∅**, **ALG=0**, **OPT=0**.

The inequality form of the factor guarantee still holds, without computing 0/0.

## 12. Proof of Factor 2 from the Matching Lower Bound

Let M be the matching consisting of edges that triggered adding both endpoints.

Because edges in M share no vertices, any feasible vertex cover must pick **at least one distinct endpoint** for each edge of M.

Therefore:

**OPT≥|M|**.

The algorithm picks **exactly the two endpoints** of each edge in M, with no overlap between matching edges:

**ALG=|C|=2|M|**.

Hence:

**ALG=2|M|≤2OPT**.

This proves a **2-approximation** for unweighted Minimum Vertex Cover.

### Why Is the Factor 2 Attainable?

On a star graph with center 0 and leaves 1, 2, 3, if edge (0,1) is scanned first:

- Matching M contains (0,1), |M|=1.
- The algorithm selects C={0,1}, ALG=2.
- The optimum only needs {0}, OPT=1.
- Exact ratio **2**.

Therefore one cannot claim a worst-case guarantee better than 2 across all graphs for this specific algorithm.

### The Proof Does Not Carry Over Directly to Weighted Graphs

If each vertex has a different weight and the goal is to minimize **total weight**, picking both endpoints of a maximal matching no longer guarantees a ratio of 2 under the same |M| counting argument. Weighted Vertex Cover requires different approximation techniques, such as LP rounding or primal-dual methods.

The **unweighted, undirected, loop-free** assumptions are part of the theorem being proved.

## 13. Time and Space of 2-Approx Vertex Cover

If a graph with n=|V| vertices and m=|E| edges is provided as an edge list:

- Initialize boolean array `chosen`: **O(n)**.
- Scan each edge once: **O(m)**.
- Extract chosen vertices: **O(n)**.

Total:

**O(n+m) time**, **O(n) auxiliary and output space**, excluding input edge storage.

### Lower Bound Certificate from the Output

After running, the algorithm knows |M| and |C|.

We obtain an easily checkable certificate:

**|M|≤OPT≤|C|=2|M|**.

For the star graph example: 1≤OPT≤2, while small brute force shows the true OPT is 1.

### Graphs with Parallel Edges

If the input contains an edge multiple times, the algorithm still covers all copies and the matching proof still holds by the edge-covering property. However, the illustrative problem uses simple graphs because that specification is clean and avoids ambiguity about self-loops.

## 14. Example 2 — Maximum Coverage

Given a universe of elements:

**U={0,1,...,u−1}**.

Given m subsets S₀,...,Sₘ₋₁⊆U and a set-count budget **k**, with 0≤k≤m.

Pick a family of indices C of **at most k sets** so that:

**f(C)=|∪_{i∈C} S_i|**

is maximized.

This is a **maximization** problem. Since f(C)≥0, we can use a retention guarantee:

**ALG≥βOPT**.

### Why Measure the Set Union?

An element appearing in 3 selected sets is counted **only once** in the covered count.

Example:

~~~text
S0 = {0,1,2}
S1 = {2,3}
S2 = {3,4,5}
k = 2
~~~

Picking S0 and S2 covers:

**{0,1,2,3,4,5}**, totaling **6** elements.

Summing individual set sizes also gives 3+3=6 in this example, but when overlaps exist, summing sizes can exceed the distinct element count. One must compute **marginal gain** over **uncovered** elements.

## 15. Greedy Maximum Coverage Algorithm

Idea, repeating at most k times:

1. Start with no covered elements.
2. Among unchosen sets, find the one with the **largest number of uncovered elements**.
3. Pick that set and mark its new elements.
4. If all remaining sets have marginal gain 0, stop early.

Pseudocode:

~~~text
GREEDY_MAX_COVERAGE(U, sets, k):
    covered = empty set
    chosen = empty list

    repeat at most k times:
        bestSet = none
        bestGain = 0

        for each unchosen set S:
            gain = count of elements in S not in covered
            if gain > bestGain:
                bestGain = gain
                bestSet = S

        if bestGain == 0:
            break

        add bestSet to chosen
        add all elements of bestSet to covered

    return chosen, |covered|
~~~

**Tie-breaking:** if multiple sets share the same gain, one can pick the smallest index for deterministic execution. The guarantee factor does not depend on tie-breaking as long as every step picks a set achieving **maximum marginal gain**.

### Cost of Evaluating Gain

If the total number of element occurrences across all sets is L=Σ|S_i|, one pass over the sets takes O(L). With at most k passes:

**O(kL + u + m)** under O(1) element marking and normalized input, excluding preprocessing.

Auxiliary space for `covered` and `selected/used` is typically O(u+m+k). Structures supporting lazy updates can reduce practical cost, though they require separate analysis.

## 16. Max Coverage as a Classic Example of Submodularity

The function:

**f(C)=|∪_{i∈C} S_i|**

has two key properties:

**Monotone:** if A⊆B then f(A)≤f(B).

**Submodular:** diminishing marginal returns. For A⊆B and an unselected set x:

**f(A∪{x})−f(A) ≥ f(B∪{x})−f(B)**.

Reason: when more sets are already selected, more elements are already covered, so an additional set cannot add **more new elements** than it could before.

### Distinguishing Gain from Raw Cardinality

If a new set S has 10 elements but 9 are already covered, its actual gain is only 1. Greedy selects by **gain**, not by original cardinality |S|.

Picking the largest sets by raw cardinality while ignoring overlap can give poor quality without the 1−1/e guarantee.

## 17. Proof of the 1−(1−1/k)^k Guarantee

Assume **k≥1** and OPT is the maximum number of elements coverable by **at most k sets**.

Let:

- C_t be the family chosen by greedy after t steps.
- F_t=f(C_t) be the number of covered elements.
- C* be an optimal family of at most k sets, f(C*)=OPT.

Among elements covered by C* but not yet covered by C_t, there are at most:

**OPT−F_t**

elements. An element may lie in multiple optimal sets, so the sum of marginal gains of the **k optimal sets** relative to C_t is at least the number of elements in C* not yet covered by C_t.

By an averaging argument, there exists a set in C* with marginal gain at least:

**(OPT−F_t)/k**.

Greedy picks the set with largest gain, so:

**F_{t+1}−F_t ≥ (OPT−F_t)/k**.

Rearranging:

**OPT−F_{t+1} ≤ (1−1/k)(OPT−F_t)**.

Starting from F₀=0, after k steps:

**OPT−F_k ≤ (1−1/k)^k·OPT**.

Therefore:

**F_k ≥ [1−(1−1/k)^k]·OPT**.

Since:

**(1−1/k)^k≤1/e**,

it follows that:

**F_k≥(1−1/e)·OPT≈0.63212·OPT**.

### Conditions and Early Stopping

If in some round no remaining set has positive gain, every element coverable by any input set is already covered. Stopping without adding more sets does not reduce the value; the bound still holds. For k=0, OPT=ALG=0, and 1/k is not used.

### Do Not Apply the Guarantee Out of Scope

This proof uses monotonicity, submodularity, and the budget of **at most k sets** (cardinality constraint). If sets have varying costs, knapsack constraints, side conditions, non-monotone objectives, or signed values, neither the algorithm nor this factor applies automatically.

## 18. Example Where Greedy Is Suboptimal Yet Satisfies the Guarantee

Let U={0,1,2,3,4,5,6,7} and three sets:

~~~text
S0 = {0,1,2,3,4}    size 5
S1 = {0,1,2,5}      size 4
S2 = {3,4,6,7}      size 4

k = 2
~~~

**Step 1:** greedy picks S0 because gain=5 is largest.

**Step 2:** after S0:

- Gain(S1)=1, adding only 5.
- Gain(S2)=2, adding 6,7.

Greedy picks S2, covering everything except 5:

**ALG=7**.

However, choosing **S1 and S2** covers all 8 elements:

**OPT=8**.

Achieved ratio:

**ALG/OPT=7/8=0.875**.

General guarantee for k=2:

**β₂=1−(1−1/2)²=3/4=0.75**.

We see:

**0.875≥0.75**.

### A Guarantee Is Not an Exact Prediction of Output

The algorithm can perform better than the proven bound. A guarantee of 0.75 for k=2 **does not** mean greedy always returns 75% of optimal.

Likewise, the 1−1/e guarantee is a general bound in k, not a claim that real instances only achieve around 63.2%.

## 19. Comparing the Min and Max Proofs

| Problem | Goal | Strategy | Guarantee | Evidence |
| --- | --- | --- | --- | --- |
| Minimum Vertex Cover (unweighted) | min vertex count | Take both endpoints of each edge in a greedy maximal matching | **ALG≤2OPT** | Disjoint matching creates a lower bound |
| Maximum Coverage, ≤k sets | max covered elements | Add set with highest marginal gain | **ALG≥[1−(1−1/k)^k]OPT** | Submodularity and residual progress |

Neither proof needs to find OPT to **prove** the factor.

**Vertex Cover:** uses a **lower bound** |M| for a min problem.

**Maximum Coverage:** uses a **residual gap-shrinking argument** relative to OPT, not just sample tests.

### Quick Sign/Direction Sanity Checks

- If a formula claims for min that ALG≤0.5OPT on an instance with OPT>0, it contradicts feasibility because ALG≥OPT.
- If a formula claims for max that ALG≥2OPT on an instance with OPT>0, it also contradicts feasibility because ALG≤OPT.

These sanity checks catch many misstated factors.

## 20. Additive Guarantees and Small-Scale Objectives

An **additive approximation** can be stated as:

- Min: **ALG≤OPT+δ**, with δ≥0.
- Max: **ALG≥OPT−δ**.

For example, if optimal time is 100 ms and the algorithm returns 103 ms, an additive guarantee δ=5 ms allows this solution. Yet if optimal is 1 ms and the algorithm returns 6 ms, the same δ=5 ms is a huge relative gap.

Conversely, a factor ρ=1.1 for min allows:

- OPT=100 ⇒ ALG≤110, difference at most 10.
- OPT=1 ⇒ ALG≤1.1, difference at most 0.1.

### Additive ε Is Sometimes Normalized

For max problems with values in [0,1], one may see:

**ALG≥OPT−ε**,

where ε is absolute error on the normalized scale.

For a quantity of scale U, one may see:

**ALG≥OPT−εU**.

These two statements are not identical. Always specify the units and meaning of ε.

## 21. Multi-Objective Problems: Bicriteria Approximation

Some problems have both an objective and a resource constraint:

- Minimize total cost.
- Use at most B units of memory.
- Do not exceed maximum latency.
- Guarantee quality of service.

A **bicriteria approximation** may approximate both **the objective function and a constraint limit**, for example:

**Cost(ALG)≤ρOPT** and **Resource(ALG)≤γB**.

If γ>1, the returned solution may **violate the original limit B**. In that case it is not strictly a feasible solution of the original problem; it must be explicitly called a **bicriteria guarantee** with the relaxation clearly stated.

Never report only the cost factor while hiding the constraint violation.

### Applications

In scheduling, routing, or machine allocation, a cheap solution requiring 10% extra capacity can be useful if the user accepts relaxing the constraint. Still, that is a **different problem/commitment** from returning a 100% feasible solution under a hard limit.

## 22. Approximation Algorithms with Randomized Solutions

A randomized algorithm may offer guarantees such as:

**E[ALG]≥βOPT** for max,

or:

**E[ALG]≤ρOPT** for min,

where expectation is over the algorithm's internal randomness on a fixed input.

This must be distinguished from:

**P(ALG≥βOPT)≥1−δ**,

which is a **high-probability** guarantee.

### Expected Does Not Mean Every Run Is Good

An algorithm with good expected performance can have poor individual runs. Deriving a high-probability commitment requires concentration analysis, independent repetitions keeping the best solution, or appropriate amplification techniques.

### Feasibility Still Matters

Each run's solution may need to be feasible with probability 1 (Las Vegas style), or the problem must define an acceptable failure/violation probability. **A good expected objective does not fix an infeasible solution.**

## 23. PTAS and FPTAS

A **PTAS (Polynomial-Time Approximation Scheme)** is a family of algorithms parameterized by ε>0 such that for **each fixed ε**, the running time is polynomial in input size and solution quality approaches optimal.

Common guarantee forms for nonnegative OPT:

- Min: **ALG≤(1+ε)OPT**.
- Max: **ALG≥(1−ε)OPT**, with 0<ε<1.

The complexity of a PTAS may have the form:

**n^{O(1/ε)}**,

so when ε is small, the exponent on n can be very large.

An **FPTAS (Fully Polynomial-Time Approximation Scheme)** additionally requires time **polynomial in both input size and 1/ε**.

An example of a suitable running time:

**O(n³/ε²)**,

assuming operation units and input encoding are handled properly.

### Classic Example

**0/1 Knapsack maximizing nonnegative total value** has FPTAS techniques based on scaling/rounding profits under standard encoding assumptions. Do not assume every Knapsack variant admits an FPTAS without checking conditions.

### Do Not Confuse ε with Failure Probability

ε in PTAS/FPTAS measures **quality loss**, not failure probability. δ is commonly used for failure probability in randomized schemes, though variable names are not universally fixed.

## 24. APX, Approximation Limits, and Inapproximability

In combinatorial optimization, **APX** typically denotes the class of optimization problems admitting a polynomial-time algorithm with a **constant approximation factor**, under the appropriate formal definition.

An NP-hard problem can still have a good approximation algorithm. **NP-hard does not mean inapproximable.**

Conversely, some problems have **hardness-of-approximation limits**: if a polynomial-time algorithm existed achieving better than a certain ratio, it would imply strong complexity-theoretic consequences, usually assuming P≠NP or similar assumptions.

### State the Scope Accurately

For instance, Maximum Coverage has a greedy algorithm with guarantee **1−1/e**. Hardness results about beating that threshold must be accompanied by the **model, reduction assumptions, and specific problem definition**. Never turn an algorithmic guarantee into an impossibility claim without a hardness proof.

Likewise, a 2-approx for Vertex Cover does not mean **2 is the best possible threshold** across all computational models or complexity assumptions. It is simply the proven factor of the algorithm under consideration.

## 25. Approximation vs. Heuristics and Metaheuristics

A **heuristic** is a practical rule that may yield good solutions without necessarily having a proven **worst-case guarantee**.

Examples:

- Choosing the highest-degree vertex and removing covered edges for Vertex Cover.
- Local search modifying part of the current solution to improve cost.
- Simulated annealing, genetic algorithms, or tabu search in general-purpose setups.

These techniques can be very strong on real data distributions, yet without a proof, one must not label them **2-approx** or **0.9-approx** based solely on experiments.

### Approximation Algorithms Can Also Be Greedy

Both 2-approx Vertex Cover and greedy Maximum Coverage are **greedy**, yet they are called approximation algorithms **because they have proofs**.

Thus **greedy neither automatically means an unguaranteed heuristic**, nor automatically means guaranteed. One must examine the rule, problem, assumptions, and proof.

### Local Search and Guarantees

Some local search methods can prove factors for specific input classes. The name “local search” does not prejudge whether a guarantee exists.

## 26. Standalone Java 17+ Code: Two Problems, Two Guarantee Directions

The following program implements:

1. **2-approx Minimum Vertex Cover** on loop-free undirected graphs.
2. **Greedy Maximum Coverage** with a budget of at most k sets.
3. **Brute-force exact optimum** for small instances, used solely to verify examples.
4. Checks for **feasibility and guarantee inequalities** before printing results.
5. Edge cases: edgeless graph, 0-vertex graph, budget k=0, empty universe, identical subsets, and a case where greedy is suboptimal yet meets the guarantee.

Neither approximation algorithm **needs brute force** to run. The exact functions appear in the demo only to openly compare ALG with OPT on small inputs. Do not include the exponential cost of the exact oracle in the time complexity label of the two approximation algorithms when used alone.

**Save file as: ApproximationGuaranteesDemo.java**

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class ApproximationGuaranteesDemo {

    record Edge(int u, int v) {}
    record CoverResult(int[] vertices, int matchingSize) {}
    record CoverageResult(int[] selectedSets, int coveredCount) {}

    static void validateGraph(int n, Edge[] edges) {
        if (n < 0) {
            throw new IllegalArgumentException("negative n");
        }
        Objects.requireNonNull(edges, "edges");

        for (Edge e : edges) {
            Objects.requireNonNull(e, "edge");
            if (e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n
                    || e.u() == e.v()) {
                throw new IllegalArgumentException(
                        "invalid undirected edge");
            }
        }
    }

    // O(V+E) time and O(V) memory.
    // Choose both endpoints of each new matching edge.
    static CoverResult approxVertexCover(
            int n, Edge[] edges) {

        validateGraph(n, edges);

        boolean[] chosen = new boolean[n];
        int matchingSize = 0;

        for (Edge e : edges) {
            int u = e.u();
            int v = e.v();

            if (!chosen[u] && !chosen[v]) {
                chosen[u] = true;
                chosen[v] = true;
                matchingSize++;
            }
        }

        int count = 0;
        for (boolean b : chosen) {
            if (b) count++;
        }

        int[] vertices = new int[count];
        int p = 0;

        for (int v = 0; v < n; v++) {
            if (chosen[v]) vertices[p++] = v;
        }

        return new CoverResult(vertices, matchingSize);
    }

    static boolean isVertexCover(
            int n, Edge[] edges, int[] vertices) {

        boolean[] present = new boolean[n];

        for (int v : vertices) {
            if (v < 0 || v >= n) return false;
            present[v] = true;
        }

        for (Edge e : edges) {
            if (!present[e.u()] && !present[e.v()]) {
                return false;
            }
        }

        return true;
    }

    // Exact oracle for small graphs only: exponential.
    static int exactVertexCoverSmall(
            int n, Edge[] edges) {

        validateGraph(n, edges);

        if (n > 20) {
            throw new IllegalArgumentException(
                    "exact oracle supports n <= 20");
        }

        int best = n + 1;
        int limit = 1 << n;

        for (int mask = 0; mask < limit; mask++) {
            int size = Integer.bitCount(mask);
            if (size >= best) continue;

            boolean coversAll = true;

            for (Edge e : edges) {
                boolean uChosen = (mask & (1 << e.u())) != 0;
                boolean vChosen = (mask & (1 << e.v())) != 0;

                if (!uChosen && !vChosen) {
                    coversAll = false;
                    break;
                }
            }

            if (coversAll) best = size;
        }

        return best;
    }

    static void validateCoverage(
            int universeSize, int[][] sets, int budget) {

        if (universeSize < 0) {
            throw new IllegalArgumentException(
                    "negative universe size");
        }

        Objects.requireNonNull(sets, "sets");

        if (budget < 0 || budget > sets.length) {
            throw new IllegalArgumentException(
                    "budget must be in [0,m]");
        }

        for (int[] set : sets) {
            Objects.requireNonNull(set, "set");

            Set<Integer> unique = new HashSet<>();

            for (int element : set) {
                if (element < 0 || element >= universeSize) {
                    throw new IllegalArgumentException(
                            "element outside universe");
                }

                if (!unique.add(element)) {
                    throw new IllegalArgumentException(
                            "duplicate element within a set");
                }
            }
        }
    }

    // Greedy cardinality-constrained Maximum Coverage.
    // O(k*L) selection work, L = sum of set sizes.
    static CoverageResult greedyMaxCoverage(
            int universeSize, int[][] sets, int budget) {

        validateCoverage(universeSize, sets, budget);

        boolean[] covered = new boolean[universeSize];
        boolean[] used = new boolean[sets.length];
        int[] selected = new int[budget];
        int chosenCount = 0;
        int coveredCount = 0;

        for (int step = 0; step < budget; step++) {
            int bestIndex = -1;
            int bestGain = 0;

            for (int i = 0; i < sets.length; i++) {
                if (used[i]) continue;

                int gain = 0;

                for (int element : sets[i]) {
                    if (!covered[element]) gain++;
                }

                // First index wins in a tie.
                if (gain > bestGain) {
                    bestGain = gain;
                    bestIndex = i;
                }
            }

            // Nothing else increases covered elements.
            if (bestIndex < 0) break;

            used[bestIndex] = true;
            selected[chosenCount++] = bestIndex;

            for (int element : sets[bestIndex]) {
                if (!covered[element]) {
                    covered[element] = true;
                    coveredCount++;
                }
            }
        }

        return new CoverageResult(
                Arrays.copyOf(selected, chosenCount),
                coveredCount);
    }

    // Exact oracle for small set families only: exponential.
    static int exactMaxCoverageSmall(
            int universeSize, int[][] sets, int budget) {

        validateCoverage(universeSize, sets, budget);

        if (sets.length > 20) {
            throw new IllegalArgumentException(
                    "exact oracle supports m <= 20");
        }

        int best = 0;
        int limit = 1 << sets.length;

        for (int mask = 0; mask < limit; mask++) {
            if (Integer.bitCount(mask) > budget) continue;

            boolean[] covered = new boolean[universeSize];
            int total = 0;

            for (int i = 0; i < sets.length; i++) {
                if ((mask & (1 << i)) == 0) continue;

                for (int element : sets[i]) {
                    if (!covered[element]) {
                        covered[element] = true;
                        total++;
                    }
                }
            }

            if (total > best) best = total;
        }

        return best;
    }

    static void showCover(
            String label, int n, Edge[] edges) {

        CoverResult result = approxVertexCover(n, edges);
        int approx = result.vertices().length;
        int optimum = exactVertexCoverSmall(n, edges);

        if (!isVertexCover(n, edges, result.vertices())) {
            throw new AssertionError("cover infeasible");
        }

        if (approx != 2 * result.matchingSize()
                || result.matchingSize() > optimum
                || approx > 2 * optimum) {
            throw new AssertionError(
                    "2-approx guarantee violated");
        }

        System.out.println(label
                + ": approx=" + approx
                + ", opt=" + optimum
                + ", matching=" + result.matchingSize()
                + ", vertices="
                + Arrays.toString(result.vertices()));
    }

    static void showCoverage(
            String label, int universeSize,
            int[][] sets, int budget) {

        CoverageResult result =
                greedyMaxCoverage(universeSize, sets, budget);

        int optimum =
                exactMaxCoverageSmall(universeSize, sets, budget);

        if (result.selectedSets().length > budget
                || result.coveredCount() > optimum) {
            throw new AssertionError("coverage infeasible");
        }

        // Algebraic guarantee for k>0:
        // ALG >= [1-(1-1/k)^k]*OPT.
        if (budget > 0) {
            double factor =
                    1.0 - Math.pow(
                            1.0 - 1.0 / budget, budget);

            if (result.coveredCount() + 1e-9
                    < factor * optimum) {
                throw new AssertionError(
                        "greedy guarantee violated");
            }
        } else if (result.coveredCount() != 0
                || optimum != 0) {
            throw new AssertionError("k=0 must cover 0");
        }

        System.out.println(label
                + ": greedy=" + result.coveredCount()
                + ", opt=" + optimum
                + ", k=" + budget
                + ", sets="
                + Arrays.toString(result.selectedSets()));
    }

    public static void main(String[] args) {

        showCover("Star", 4, new Edge[] {
                new Edge(0, 1),
                new Edge(0, 2),
                new Edge(0, 3)
        });

        showCover("Triangle", 3, new Edge[] {
                new Edge(0, 1),
                new Edge(1, 2),
                new Edge(0, 2)
        });

        showCover("Disjoint", 4, new Edge[] {
                new Edge(0, 1),
                new Edge(2, 3)
        });

        showCover("Edgeless", 5, new Edge[] {});

        showCover("Path", 5, new Edge[] {
                new Edge(0, 1),
                new Edge(1, 2),
                new Edge(2, 3),
                new Edge(3, 4)
        });

        showCover("Single edge", 2, new Edge[] {
                new Edge(0, 1)
        });

        showCover("Zero vertices", 0, new Edge[] {});

        showCoverage("Suboptimal", 8, new int[][] {
                {0, 1, 2, 3, 4},
                {0, 1, 2, 5},
                {3, 4, 6, 7}
        }, 2);

        showCoverage("All covered", 6, new int[][] {
                {0, 1, 2},
                {2, 3},
                {3, 4, 5}
        }, 2);

        showCoverage("Budget zero", 5, new int[][] {
                {0, 1},
                {1, 2},
                {2, 3}
        }, 0);

        showCoverage("Empty", 0, new int[][] {}, 0);

        showCoverage("Repeated sets", 4, new int[][] {
                {0, 1},
                {0, 1},
                {2, 3}
        }, 3);

        showCoverage("One selection", 3, new int[][] {
                {0, 1},
                {1, 2}
        }, 1);

        showCoverage("Zero extra gain", 4, new int[][] {
                {0, 1},
                {0, 1}
        }, 2);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ApproximationGuaranteesDemo.java
java ApproximationGuaranteesDemo
~~~

**Exact output for the examples above:**

~~~text
Star: approx=2, opt=1, matching=1, vertices=[0, 1]
Triangle: approx=2, opt=2, matching=1, vertices=[0, 1]
Disjoint: approx=4, opt=2, matching=2, vertices=[0, 1, 2, 3]
Edgeless: approx=0, opt=0, matching=0, vertices=[]
Path: approx=4, opt=2, matching=2, vertices=[0, 1, 2, 3]
Single edge: approx=2, opt=1, matching=1, vertices=[0, 1]
Zero vertices: approx=0, opt=0, matching=0, vertices=[]
Suboptimal: greedy=7, opt=8, k=2, sets=[0, 2]
All covered: greedy=6, opt=6, k=2, sets=[0, 2]
Budget zero: greedy=0, opt=0, k=0, sets=[]
Empty: greedy=0, opt=0, k=0, sets=[]
Repeated sets: greedy=4, opt=4, k=3, sets=[0, 2]
One selection: greedy=2, opt=2, k=1, sets=[0]
Zero extra gain: greedy=2, opt=2, k=2, sets=[0]
~~~

### Important Design Decisions

**Loop-free undirected graph:** `Edge` validates that both endpoints u,v are valid and distinct. The program does not attach vertex weights, so the factor-of-2 guarantee applies to **vertex count**, not total weight.

**Selecting both endpoints along a matching:** if neither endpoint is selected, select both. Each new matching edge shares no vertex with already selected matching edges, so |C|=2|M| is a verifiable equality.

**Oracle size limits:** `exactVertexCoverSmall` allows only n≤20 and `exactMaxCoverageSmall` allows only m≤20 because they enumerate 2^n or 2^m choices. They are not advertised as polynomial algorithms for large instances.

**A set is a set:** each input set must contain **distinct** elements within that set; the program rejects duplicates and elements outside U. **Different** sets may be identical; the `Repeated sets` example shows greedy does not double-count already covered elements.

**Greedy stops when gain is 0:** if no remaining set contributes new elements, continuing adds no value. The constraint is **at most k**, not requiring exactly k sets.

**Tie-breaking:** the program updates `bestIndex` only when gain is strictly greater, preserving the smaller index on ties.

**Avoiding 0/0 ratios:** when budget=0 or OPT=0, the program checks the guarantee inequality rather than printing “ratio=NaN”.

**Validation and complexity:** `validateCoverage` uses a `HashSet` to reject duplicate elements within a set, taking expected O(L) time for validation under standard hashing. Greedy selection takes at most k scans over all set members, O(kL) in the incidence-list representation.

## 27. Clarifying the True Cost of the Demo Program

This is a very easy point to confuse:

- **approxVertexCover** takes O(V+E) time and O(V) auxiliary space.
- **greedyMaxCoverage** takes O(kL+u+m) time under standard marking/hashing models, and O(u+m+k) auxiliary space excluding input.
- **exactVertexCoverSmall** takes **exponential time in V**; limited to V≤20.
- **exactMaxCoverageSmall** takes **exponential time in m**; limited to m≤20.

Because `showCover`/`showCoverage` calls the exact oracle to print OPT, **the overall demo** incurs exponential cost on small inputs. That is an educational and testing choice; **it does not mean an approximation algorithm needs an exact oracle to produce a solution**.

In production, separate the approximate solver from small-instance exact tests. If n=100 is passed to `exactVertexCoverSmall`, the program proactively rejects it instead of pretending it can run instantaneously.

### Large-Data Complexity

On a graph with millions of edges, a single edge scan can be efficient if memory holds `boolean[n]`.

For Maximum Coverage, if both the number of sets m and budget k are large, scanning all sets in every round costs kL; one should consider maintaining an inverted element→sets index, lazy greedy, incremental gains, or specialized techniques. Yet any implementation optimization must preserve the maximum-gain rule if the same proof is to apply.

## 28. Independent Verification via Brute Force

For small-n Vertex Cover, enumerate **all vertex bitmasks**:

1. Each bitmask represents a set C.
2. Check that every edge (u,v) has at least one endpoint in C.
3. Among valid masks, take the minimum popcount.
4. Compare that minimum against the approximate result and the matching bound.

**Oracle** checks:

**C is feasible; |M|≤OPT; ALG=2|M|≤2OPT**.

For small-m Maximum Coverage:

1. Enumerate every set-selection bitmask with **popcount ≤k**.
2. Take the union of elements in the selected sets.
3. Record the maximum element count as OPT.
4. Compare with greedy's covered count and the β_k formula.

**Oracle** checks:

**0≤ALG≤OPT; selected set count ≤k; ALG≥β_k OPT**.

### Why Brute Force Is a Good Oracle on Small Tests

Optimization problems may be hard on general inputs, yet **all candidate solutions for n≤10 or m≤10 can be enumerated** in few iterations. Building an oracle independent of the approximation algorithm catches bugs such as:

- Failing to cover all edges.
- Double-counting overlapping elements in Maximum Coverage.
- Picking more than k sets.
- Flipping the inequality direction.
- Failing on budget 0 or edgeless graphs.
- Bugs in tie-breaking or repeatedly picking the same set.

### Random Tests Do Not Replace Proofs

1,000 or 100,000 tests are merely empirical evidence. The factors 2 and 1−1/e here are guaranteed by **mathematical proofs for all instances satisfying the assumptions**, not because random runs failed to hit a counterexample.

## 29. Metamorphic Testing and Counterexample Testing

Beyond exact oracles, one can apply property-preserving transformations:

**Vertex Cover:**

- **Permuting edge order:** output C may differ, but must remain a vertex cover and still satisfy 2-approx.
- **Relabeling vertices** via permutation: OPT is unchanged; the solution must remain feasible.
- **Adding an isolated vertex:** OPT is unchanged, as that vertex adds no edges to cover.
- **Duplicating an edge** if the representation allows: optimal vertex cover size is unchanged.

**Maximum Coverage:**

- **Permuting set order:** greedy may pick different indices due to tie-breaking, but the ratio guarantee still holds.
- **Adding an empty set:** contributes no positive gain; OPT does not increase.
- **Duplicating a set:** does not increase OPT for fixed budget, since picking two identical sets does not enlarge the union.
- **Permuting universe element names U:** optimal value and covered element count are unchanged.
- **Increasing budget k** (within 0..m): OPT never decreases. Greedy's value also never decreases when the same tie-break order and earlier choices are preserved.

### Distinguish Solution Invariance from Value Invariance

Changing edge order can change the matching and vertex set C produced by the algorithm. Do not require the **exact same selected vertex list** across all permutations; check the proper invariants: feasibility and the bound.

Similarly, adding a duplicate set can change tie choices, but cannot increase the number of distinct coverable elements for the same budget.

## 30. How to Report Quality When OPT Is Unknown

On large instances, OPT is often hard to compute exactly. Do not fill an “OPT” column with another heuristic's value and treat the ratio as the true ratio.

Honest reporting options:

**Min:** given ALG and a lower bound LB>0 ⇒ certificate:

**ALG/OPT≤ALG/LB**.

**Max:** given ALG and an upper bound UB>0 ⇒ certificate:

**ALG/OPT≥ALG/UB**.

### Specific Certificate for Vertex Cover

Matching M is a **lower bound**:

**OPT≥|M|**.

For the algorithm taking both endpoints, **ALG=2|M|**, so:

**ALG/OPT≤2**.

If another lower bound larger than |M| is known, one can set LB=max(valid lower bounds) for a tighter certificate on that specific instance.

### Specific Certificate for Maximum Coverage

A coarse upper bound can be taken as:

**UB=min(u, sum of the k largest set sizes)**.

Since the union of k sets cannot exceed the sum of their individual sizes or the universe size, UB≥OPT. If UB>0:

**ALG/OPT≥ALG/UB**.

In the `Suboptimal` example:

- u=8.
- The two largest sets have sizes 5 and 4 ⇒ sum 9.
- UB=min(8,9)=8.
- ALG=7, giving a certificate of at least **7/8=0.875**.

Because OPT=8 is already known in this example, that certificate is also the true ratio.

## 31. Weighted Minimization Problems and Scaling Issues

In practical optimization problems, the objective function may have weights:

**min Σ w_v·x_v**,

or:

**max Σ p_e·y_e**.

If weights are nonnegative, multiplicative guarantees still make sense. However, both the algorithm and the proof must use the **weight values**, not merely object counts.

For example, unweighted Vertex Cover uses:

**|C|=2|M|**.

If one endpoint has weight 1 and the other has weight 10^9, picking both endpoints costs 10^9+1 while picking the light endpoint suffices for the edge. The ratio can grow arbitrarily large if the unweighted rule is applied directly.

### Two-Vertex Counterexample

A single-edge graph (0,1), with:

**w₀=1**, **w₁=M**.

Optimal picks {0}, cost **1**.

The algorithm picks both endpoints {0,1}, cost **1+M**.

As M→∞, no fixed factor of 2 guarantees cost ≤2OPT.

**Changing the objective function can invalidate the guarantee of the same greedy rule.**

## 32. Common Mistakes in Approximation Problems

1. **Reversing min/max directions**, writing ALG≤βOPT with β<1 for a min problem with OPT>0.
2. **Using ρ≥1 for max without updating the formula**, misstating the factor.
3. **Computing ALG/OPT when OPT=0**, getting 0/0 and pretending it is 1.
4. **Applying ratios to negative objectives** without an appropriate definition.
5. **Confusing additive and multiplicative guarantees**, treating 2-approx as adding 2 units.
6. **Adding a constant to the objective while keeping the old ratio**, even though the ratio changes.
7. **Including infeasible solutions in quality comparisons**, violating the definition.
8. **Confusing an arbitrary greedy algorithm with a proven approximation**, inferring from the name alone.
9. **Observing a good average ratio in benchmarks and claiming a worst-case guarantee** without proof.
10. **Claiming a 2-approx for Vertex Cover with vertex weights** when the proof only counts vertices.
11. **Confusing maximal matching with maximum matching**, unnecessarily solving maximum matching.
12. **Picking one endpoint instead of both matching endpoints and repeating the 2|M| proof**, which fails for that algorithm.
13. **Failing to verify all edges are covered**, returning a small set missing an edge.
14. **Treating matching size as OPT itself**, when it is only a lower bound.
15. **Using greedy Maximum Coverage by largest set size instead of marginal gain**, violating the proven algorithm.
16. **Double-counting elements across sets**, overestimating coverage.
17. **Selecting more than k sets** and reporting a good ratio for an invalid solution.
18. **Applying 1−1/e to non-cardinality constraints** without a proof.
19. **Assuming 1−1/e is the exact ratio on every run**, when it is only a lower bound.
20. **Evaluating β_k at k=0**, dividing by 0.
21. **Not stopping early when gain=0** even though ≤k is allowed.
22. **Re-selecting an already chosen set and counting old gain**, yielding wrong results.
23. **Confusing deterministic guaranteed approximation with randomized expected approximation**, ignoring probability.
24. **Treating an expected guarantee as a high-probability guarantee** without concentration bounds.
25. **Confusing PTAS with FPTAS**, omitting polynomiality in 1/ε.
26. **Treating ε as failure probability in a PTAS**, confusing it with δ in randomized algorithms.
27. **Calling an unproven heuristic a 1.1-approx** based on tests.
28. **Claiming NP-hard implies inapproximable**, which is false since many NP-hard problems admit approximations.
29. **Claiming a 2-approx algorithm cannot be improved** without a matching hardness result.
30. **Using an exponential exact oracle when analyzing greedy's complexity**, mixing QA demo code with production solvers.
31. **Reporting a true ratio when OPT is uncomputed**, substituting a lower/upper bound without noting it.
32. **Using LB for max and UB for min to certify a ratio**, reversing their roles.
33. **Forgetting empty test cases**, where OPT=ALG=0 produces NaN.
34. **Claiming a min algorithm achieves ALG≤ρOPT when costs can be negative**, where the inequality can be meaningless.
35. **Confusing a guarantee for the whole problem with one on a restricted subset**, e.g., unweighted vs. weighted graphs.
36. **Dropping units and scale in additive ε**, distorting tolerance meaning.
37. **Ignoring memory**, as greedy stores `covered`/U and selected sets.
38. **Omitting tie-breaking rules**, producing different outputs on identical data and complicating QA.
39. **Failing to check duplicate elements within a single set**, counting gain twice.
40. **Using an average-case proof to assert a worst-case bound**, mismatching quantifiers.
41. **Believing random tests prove a guarantee**, which can only come from invariants/theorems.
42. **Ignoring input representation cost**, as set incidence can be large.
43. **Confusing “near the optimal solution” with “near the optimal objective value”**, when distinct solutions share the same cost.
44. **Failing to test extreme weights**, where unweighted factors can break completely.
45. **Dropping the ≤ sign on “at most k” budget**, forcing exactly k sets by adding unnecessary zero-gain sets.
46. **Confusing an algorithm's general approx factor with an instance-specific certified lower/upper bound**, losing information about proven quality.

## 33. Practice Exercises

**Exercise 1 — Sign Direction.** If OPT_min=20 and an algorithm returns ALG=31, is it a 1.5-approx?  
**Answer:** No, because 31>1.5·20=30.

**Exercise 2 — Maximization.** If OPT_max=80 and ALG=64, what is the retention ratio?  
**Answer:** 64/80=0.8.

**Exercise 3 — ρ Convention.** A max algorithm retains at least 0.4OPT; write this using ρ≥1.  
**Answer:** ρ=1/0.4=2.5, i.e., ALG≥OPT/2.5.

**Exercise 4 — OPT=0.** On an edgeless graph, `approxCover` returns the empty set. What is ALG/OPT?  
**Answer:** 0/0 is undefined; the inequality ALG≤2OPT still holds.

**Exercise 5 — Matching.** A matching has 7 vertex-disjoint edges. What is the lower bound for Minimum Vertex Cover?  
**Answer:** OPT≥7.

**Exercise 6 — 2-Approx Algorithm.** If a greedy matching has 7 edges, how many vertices are in the selected cover?  
**Answer:** 14 vertices, so ALG=14≤2OPT.

**Exercise 7 — Star.** A star graph with center 0 and three leaves picks edge (0,1) first. What is the ratio?  
**Answer:** ALG=2, OPT=1, ratio 2.

**Exercise 8 — Weights.** One edge has vertex weights 1 and 1000; is choosing both still a 2-approx?  
**Answer:** No; cost 1001 vs. OPT=1.

**Exercise 9 — Maximum Coverage.** With U of 8 elements and the `Suboptimal` example sets, which sets does greedy pick?  
**Answer:** S0 then S2, covering 7 elements; OPT=8.

**Exercise 10 — Bound k=2.** Compute 1−(1−1/k)^k.  
**Answer:** For k=2, it equals 3/4.

**Exercise 11 — Bound k=1.** Compute β₁.  
**Answer:** 1; picking the set with largest gain is optimal when budget is 1.

**Exercise 12 — Budget 0.** If k=0, how many sets can be picked and can ALG/OPT be printed?  
**Answer:** Pick 0 sets, ALG=OPT=0; ratio 0/0 is undefined.

**Exercise 13 — Marginal Gain.** A set has 9 elements, of which 7 are already covered. What is its gain?  
**Answer:** 2.

**Exercise 14 — Submodularity.** After selecting more sets, can the marginal gain of a fixed set increase?  
**Answer:** No, for the monotone submodular union cardinality function.

**Exercise 15 — Lower Bound.** A min problem has ALG=18 and LB=12>0; what is the certified ratio?  
**Answer:** ALG/OPT≤18/12=1.5.

**Exercise 16 — Upper Bound.** A max problem has ALG=40 and UB=50>0; what is the certified fraction?  
**Answer:** ALG/OPT≥40/50=0.8.

**Exercise 17 — Additive.** How does min ALG≤OPT+5 differ from multiplicative approximation?  
**Answer:** It depends on units/scale; there is no fixed multiplicative factor across all OPT>0.

**Exercise 18 — PTAS/FPTAS.** An algorithm takes n^{1/ε} time for each fixed ε; is it necessarily an FPTAS?  
**Answer:** No; the exponent on n depends on 1/ε, failing polynomiality simultaneously in n and 1/ε.

**Exercise 19 — Randomized.** Does E[ALG]≥0.8OPT mean every run achieves ≥0.8OPT?  
**Answer:** No, expectation does not guarantee individual runs.

**Exercise 20 — Heuristic.** Running 1000 datasets shows an average of 98% OPT; can you claim 0.98-approx for all inputs?  
**Answer:** No, a worst-case proof is required.

**Exercise 21 — Proof.** Why must the Vertex Cover proof establish that the output covers all edges before bounding |C|?  
**Answer:** Because ratios compare only feasible solutions.

**Exercise 22 — Budget.** If Maximum Coverage picks k+1 sets and covers all of U, does it satisfy the guarantee?  
**Answer:** No, the solution violates the ≤k constraint.

**Exercise 23 — Lower/Upper.** What kind of bound does min need to certify a ratio, and what does max need?  
**Answer:** Min needs a lower bound; max needs an upper bound.

**Exercise 24 — Programming.** Write a small-instance brute-force oracle for both problems to compare against random tests.  
**Hint:** Enumerate vertex bitmasks for Vertex Cover and set bitmasks for Maximum Coverage; run only on small n/m.

## 34. Application Checklist and Conclusion

Before using or stating an approximation guarantee:

1. **Clearly identify min vs. max**.
2. **Define F(I) and the objective function**, handling infeasible/unbounded inputs as needed.
3. **Verify returned solutions are feasible**, not just their cost.
4. **Write OPT and ALG with distinct symbols**, avoiding mixing them up.
5. **Choose the right direction:** min ALG≤ρOPT; max ALG≥βOPT.
6. **Specify ρ≥1, β∈(0,1], and the ratio convention**.
7. **Handle OPT=0**, never dividing 0/0.
8. **Handle negative or shifted objectives**, never applying multiplicative ratios unconditionally.
9. **Distinguish multiplicative, additive, bicriteria, and probabilistic guarantees**.
10. **Prove the algorithm produces valid solutions** on all inputs in scope.
11. **Find a lower bound for min or an upper bound for max**, or prove step-by-step progress directly.
12. **State input assumptions**, e.g., unweighted graph, duplicate-free sets, cardinality budget k.
13. **Distinguish maximal and maximum matchings** in the Vertex Cover proof.
14. **Compute marginal gain properly** in Maximum Coverage.
15. **Do not apply the 1−1/e guarantee to variants with different constraints** without a proof.
16. **Distinguish worst-case guarantees from observed quality**.
17. **If randomized, state expectation vs. high probability**.
18. **If PTAS/FPTAS, state complexity in terms of ε**.
19. **Do not mix brute-force oracle cost into the approximation algorithm's complexity**.
20. **Test empty inputs, k=0, OPT=0, duplicates, star graphs, overlapping sets, and greedy-suboptimal cases**.
21. **Cross-check randomly against an exact oracle on small instances**, without treating random tests as proof.
22. **When OPT is unknown, report a certified bound instead of faking a true ratio**.
23. **Evaluate memory/time alongside quality** to fit practical requirements.
24. **State the limits of the proof**, avoiding extensions to weighted or non-monotone inputs.

**Conclusion:** an approximation guarantee is a **mathematical commitment on the quality of a feasible solution**. For **minimization**, the result must not exceed a multiple of OPT; for **maximization**, it must achieve at least a fraction of OPT. Constructing a matching lower bound for Vertex Cover and using marginal gain/submodularity for Maximum Coverage show that approximation techniques are not merely “fast greedy rules”, but **greedy strategies backed by proofs quantifying near-optimality**.
