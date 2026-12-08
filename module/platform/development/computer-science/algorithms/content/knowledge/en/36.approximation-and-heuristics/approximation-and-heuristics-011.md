# Comparing Solutions Against Bounds to Evaluate Quality

**Topic:** Computer Science Algorithms · Approximation and Heuristics

## 1. The Problem: How Good Is a “Good Solution”?

On hard optimization problems, we often find a feasible solution very quickly using greedy methods, local search, or time-bounded solvers. Yet **looking at the solution's value alone** is not enough to judge quality:

- Value 100 could be optimal if no solution exceeds 100.
- Value 100 could be terrible if a solution of value 1,000 exists.
- The best heuristic run out of 1,000 trials may still be far from optimal.

To evaluate quality rigorously, compare a **feasible solution** against a **valid mathematical bound** on the optimal value, denoted OPT. Both optimization directions have **opposite inequality orientations**:

- **Maximization:** a feasible solution provides a **lower bound** L; a relaxation or independent proof provides an **upper bound** U.
- **Minimization:** a feasible solution provides an **upper bound** U; a relaxation or independent proof provides a **lower bound** L.

Both share the template:

\[
\boxed{L\le OPT\le U}.
\]

Yet **where L and U come from** and **which value comes from a feasible solution** depend on whether the problem is maximization or minimization.

This lesson moves from the nature of bounds to building **quality certificates**, computing the **optimality gap**, deriving **certified approximation ratios**, handling integer objectives, evaluating anytime algorithms, and avoiding pitfalls that corrupt quality reports. Two running examples are used throughout:

1. **0/1 Knapsack** — a **maximization** problem, with upper bound from fractional knapsack.
2. **Minimum Vertex Cover** — a **minimization** problem, with lower bound from matching.

A complete **Java 17 program** demonstrates both bound directions and edge cases.

## 2. Mathematical Formulation Before Measuring Quality

Let F be the set of **feasible** solutions, f(x) the objective function, and OPT the best possible value.

For maximization:

\[
OPT=\max_{x\in F}f(x).
\]

For any feasible x:

\[
f(x)\le OPT.
\]

For minimization:

\[
OPT=\min_{x\in F}f(x).
\]

For any feasible x:

\[
OPT\le f(x).
\]

This explains why a **feasible solution** and a **mathematically derived bound** play opposite roles.

| Problem | From a Feasible Solution x | Also Needed | Certificate Interval |
|---|---|---|---|
| **Maximization** | L=f(x), lower bound | U≥OPT, upper bound | L≤OPT≤U |
| **Minimization** | U=f(x), upper bound | L≤OPT, lower bound | L≤OPT≤U |

When the bounds meet:

\[
\boxed{L=U\Rightarrow OPT=L=U},
\]

we can **prove optimality** without necessarily enumerating all possibilities.

### 2.1. Feasibility Is Mandatory

A constraint-violating plan can never certify optimality. For example, in knapsack with W=10, picking items totaling weight 11 yields **no lower bound** on OPT regardless of how high its value is.

Before reporting a solution, verify:
- Indices/IDs belong to the input set.
- Single-use items are not picked twice.
- Budget, capacity, assignments, connectivity, and problem-specific constraints hold.
- Objective value is recomputed from input data rather than trusting a self-reported number.
- Solution and bound correspond to the **exact same data version**.

Only then can f(x) serve as a bound on the appropriate side.

### 2.2. A Valid Bound Need Not Be Tight

In a maximization problem with L=60, U=1,000, the interval L≤OPT≤U can be completely valid yet **too wide** to prove near-optimality.

A good upper bound U should be as **small** as possible while keeping U≥OPT. A good lower bound L should be as **large** as possible while keeping L≤OPT. The same holds for minimization: **raise L** and **lower U**.

Never trade correctness for tightness. An invalid upper bound underestimating OPT (U<OPT) is far worse than a loose valid bound: it can emit a “false optimality certificate”.

## 3. Absolute Gap, Relative Gap, and Certified Ratios

Suppose we know **L≤OPT≤U**.

### 3.1. Additive Distance: Absolute Certificate Gap

\[
\boxed{G_{\rm abs}=U-L\ge0}.
\]

For maximization, if the current solution has value L:

\[
0\le OPT-L\le U-L.
\]

For minimization, if the current solution has value U:

\[
0\le U-OPT\le U-L.
\]

Thus `G_abs` is an **upper bound on additive error**, not necessarily the **true error**.

If a solver returns solution 160 and upper bound 240 in maximization, we only know **the true error is at most 80**. OPT might be 160, 200, 220, or 240 without extra evidence.

### 3.2. Maximization: Solution-to-Upper-Bound Ratio

With nonnegative objectives, U>0, and solution value L≥0:

\[
L\le OPT\le U
\Rightarrow
\frac{L}{OPT}\ge\frac{L}{U}.
\]

Thus **L/U** is a **certified lower bound** on the current solution's quality ratio relative to OPT.

Furthermore:

\[
\frac{OPT-L}{OPT}
=1-\frac{L}{OPT}
\le 1-\frac LU
=\frac{U-L}{U}.
\]

Hence **(U−L)/U** is an upper bound on the relative loss vs. optimum, assuming OPT>0.

Do not write “the true deviation is (U−L)/U”: this is the **maximum certified deviation**, which can be much larger than the actual error.

### 3.3. Minimization: Solution-to-Lower-Bound Ratio

With nonnegative objectives, L>0, and current solution value U:

\[
L\le OPT\le U
\Rightarrow
\frac{U}{OPT}\le\frac{U}{L}.
\]

Hence **U/L** is an **upper bound on the solution/OPT ratio**.

And:

\[
\frac{U-OPT}{OPT}
=\frac{U}{OPT}-1
\le\frac{U}{L}-1
=\frac{U-L}{L}.
\]

This is an **upper bound on percentage excess above optimum**, assuming OPT>0.

### 3.4. Why Not Use the Same Ratio Formula for Both Directions?

Suppose both intervals have L=10, U=20:
- For **maximization**, a solution of value 10 has a certified ratio of **at least 1/2** of OPT.
- For **minimization**, a solution of value 20 has a certified ratio of **at most 2** times OPT.

Plugging L/U into minimization and claiming “at least 50%” does not match the standard minimization approximation ratio.

### 3.5. Zero or Negative Objective Cases

If U=0 in nonnegative maximization, then OPT=0 and a 0-value solution is optimal, yet **0/0 is undefined**. Do not fabricate a 100% ratio.

If L=0 in minimization with U>0, ratio U/L is **undefined**; report the **additive gap** U−L or seek a stronger positive lower bound.

With **negative** objective values or no natural zero baseline, multiplicative ratios lose meaning: adding a constant to all objective values preserves solution ordering while altering ratios. Define a problem-appropriate metric, preferring **additive error**, suitable bounds, or justified objective shifts.

## 4. A Priori Guarantees vs. A Posteriori Certificates

Two kinds of certification are frequently confused.

**A priori guarantee:** an algorithmic theorem applying to **all inputs in a stated domain**. For instance, taking both endpoints of a maximal matching gives a vertex cover of size at most 2 times OPT.

**A posteriori certificate:** based on **the current instance's solution and bound**. For instance, a specific knapsack plan scores 15 while an integer upper bound proves OPT≤16, certifying ratio ≥15/16 even if the plan came from an unguaranteed heuristic.

| Source of Assurance | Question Answered | Limitation |
|---|---|---|
| Global approximation theorem | How bad can this algorithm get across all valid instances? | May be pessimistic on a given instance |
| Instance L/U bounds | How far can this current solution be from OPT on this input? | Strong only if U/L bounds are tight |
| Small exact oracle | Is the code truly optimal on small test cases? | Does not prove large inputs |
| Empirical benchmark | What are average and tail quality/latency on test distributions? | Does not replace worst-case bounds |
| Exact solver OPTIMAL | Has the optimality gap closed completely? | Resource-heavy and relies on valid certificates |

A heuristic with no global approximation theorem **can still report trustworthy quality** on an instance when paired with a valid mathematical bound for that instance.

## 5. Maximization Problem: 0/1 Knapsack

Given n items, item i has:
- Positive integer weight `w[i]`.
- Nonnegative integer value `v[i]`.

Integer capacity W≥0. Each item is taken 0 or 1 time:

\[
\max\sum_i v_i x_i,\quad
\sum_i w_i x_i\le W,\quad
x_i\in\{0,1\}.
\]

A plan consists of a list of selected indices. Its total weight and value must be computed accurately; the empty plan is always valid with value 0.

### 5.1. Example Producing a Non-Integer Fractional Upper Bound

Pick W=10 and three items:

| Index | Weight w | Value v | Density v/w |
|---:|---:|---:|---:|
| 0 | 4 | 7 | 7/4 = 1.75 |
| 1 | 5 | 8 | 8/5 = 1.60 |
| 2 | 6 | 9 | 9/6 = 1.50 |

A greedy heuristic sorted by v/w descending takes:
- Item 0: weight 4, value 7.
- Item 1: weight 5, value 8.
- Total weight 9 and value **15**.
- Item 2 (weight 6) does not fit in the remaining capacity 1.

Thus plan **[0,1]** is feasible, providing:

\[
\boxed{L=15}.
\]

Yet choosing items 0 and 2 gives weight 4+6=10 and value 7+9=**16**. Plan `[0,2]` beats the heuristic.

### 5.2. Upper Bound from Fractional Knapsack

Relax `x_i∈{0,1}` to `x_i∈[0,1]`, allowing **fractional items**. The fractional feasible set contains all feasible integer solutions, so:

\[
OPT_{\rm integer}\le OPT_{\rm fractional}.
\]

For fractional knapsack, sorting by density v/w descending is optimal:
- Take whole items 0 and 1: value 7+8=15, weight 9.
- 1 unit of capacity remains.
- Take 1/6 of item 2: adding 9×(1/6)=3/2.

Upper bound:

\[
\boxed{U_{\rm fractional}=15+\frac32=\frac{33}{2}=16.5}.
\]

Hence:

\[
15\le OPT_{\rm integer}\le16.5.
\]

### 5.3. Tightening Bounds When the Optimum Must Be Integral

Since all item values are integers, any solution's total value is **integral**. If OPT≤33/2 then:

\[
OPT\le\left\lfloor\frac{33}{2}\right\rfloor=16.
\]

This yields a tighter certificate:

\[
\boxed{15\le OPT\le16}.
\]

Maximum additive gap:

\[
G_{\rm abs}=16-15=1.
\]

Certified quality ratio for the current solution:

\[
\boxed{\frac{15}{OPT}\ge\frac{15}{16}=93.75\%}.
\]

Without exploiting integrality of the objective, the fractional bound only certifies:

\[
\frac{15}{33/2}=\frac{10}{11}\approx90.91\%.
\]

**Provable integer tightening** raises the certified assurance to 93.75% without re-running the heuristic.

### 5.4. When a Value-16 Solution Is Found

Plan `[0,2]` has value **16** and weight 10≤W. We now have:
- Feasible solution of value 16 ⇒ OPT≥16.
- Integer upper bound U=16 ⇒ OPT≤16.

Hence:

\[
\boxed{OPT=16}.
\]

Any solution—whether produced by DP, branch-and-bound, or an arbitrary heuristic—becomes **provably optimal** once its value closes a valid upper bound. It does not matter whether the generating algorithm is labeled “exact”; what matters is the **L=U certificate**.

### 5.5. True Error vs. Certified Error Can Differ

Suppose so far we only know:
- Current solution L=15.
- Upper bound U=16.

We can report error is at most 1, yet cannot claim true error equals 1 before seeing solution 16 or another OPT certificate.

Once solution 16 is found, L rises to 16 and the gap closes. That is how **raising the lower bound** works in anytime solvers for maximization.

## 6. Building Upper Bounds via Relaxation: Why Direction Matters

A **relaxation** loosens constraints, yielding a feasible set containing the original feasible set.

For **maximization**, the maximum over a larger set cannot be smaller than the maximum over a smaller set:

\[
\max_{x\in F}f(x)
\le\max_{x\in R}f(x)
\quad (F\subseteq R).
\]

So the relaxation optimum is an **upper bound** on the original optimum.

For **minimization**, the minimum over a larger set cannot be larger than the minimum over a smaller set:

\[
\min_{x\in R}f(x)
\le\min_{x\in F}f(x).
\]

So the relaxation optimum is a **lower bound** for minimization.

Rule of thumb:

| Relaxation | Maximization | Minimization |
|---|---|---|
| Feasible set enlarged | Optimum can increase | Optimum can decrease |
| Value provided by relaxation | **Upper bound U** | **Lower bound L** |

Using a value from a relaxation without proving the relaxation was solved to optimality—or picking an arbitrary feasible solution of the relaxation—may fail to yield a valid bound. For instance, **an arbitrary feasible solution to fractional maximization** is only a lower bound on the fractional optimum, **not automatically an upper bound on the integer optimum**; one must compute or upper-bound the true *fractional optimum*.

### 6.1. Computing the Knapsack Upper Bound Exactly

Computing 16.5 via `double` and flooring because “it looks close to 16” risks losing correctness under floating-point error. Safe approach on integer weights/values:
- Compare densities using **`BigInteger` cross multiplication**, not `double` division.
- Compute the fractional remainder as an exact **`BigInteger` numerator/denominator fraction**.
- Reduce by gcd for clean display.
- Floor the rational bound **only after proving OPT is integral**, never arbitrarily rounding floats.

With positive values, `Fraction(99,6)` reduces to **33/2**. `Floor(33/2)=16`.

### 6.2. Filtering Unselectable Items

If `w[i]>W`, that item cannot appear in any valid 0/1 solution. We can drop it from the integer problem before forming the relaxation. Fractional knapsack on the **remaining items** remains a valid relaxation of the filtered 0/1 problem.

Leaving `w>W` items in the fractional relaxation leaves the bound valid yet often looser; accidentally filtering out a selectable item can make the bound **invalid**.

### 6.3. Numerical Comparison to Distinguish Bounds

Under `15≤OPT≤33/2`:
- Fractional upper bound **16.5** is not an achievable 0/1 plan.
- Solution value 15 is a **lower bound**.
- **Never** divide 15/16.5 and call it “the heuristic's true accuracy”.
- We can certify 15/16.5=10/11 as a **minimum guaranteed ratio**.
- Since OPT is integral, tightening to U=16 certifies a minimum ratio of **15/16**.

These distinctions should be stated transparently in reports.

## 7. Minimization Problem: Minimum Vertex Cover

Given an undirected graph G=(V,E). A **vertex cover** is a vertex set C such that every edge (u,v) has at least one endpoint in C. Objective:

\[
\min |C|.
\]

Here a valid cover of size k is an **upper bound U=k** on the optimum, not a lower bound.

### 7.1. How Does a Matching Create a Lower Bound?

A **matching** M is a set of pairwise vertex-disjoint edges. With m=|M| disjoint edges, any vertex cover must select **at least one vertex on each matching edge**.

Because matching edges share no vertices, no single vertex can cover two edges of M. Hence:

\[
\boxed{|M|\le OPT_{\rm VC}}.
\]

Matching provides a **lower bound L=|M|** for this minimization problem.

The matching need not be a maximum matching for the lower bound to be valid; any matching works. Larger matchings yield stronger lower bounds.

### 7.2. Using Maximal Matching for a 2-Approximation

A **maximal matching** is a matching to which no edge can be added while staying vertex-disjoint.

Built greedily:
1. Initially all vertices are unmatched.
2. Scan each edge (u,v).
3. If both u and v are unmatched, add the edge to the matching and mark u, v matched.
4. Return **both endpoints** of all matching edges as vertex cover C.

**Why is C a vertex cover?** If any edge (a,b) had neither endpoint in C, both a and b would be unmatched, allowing (a,b) to enter the matching—contradicting maximality. Thus no edge goes uncovered.

Because the matching has m disjoint edges, C has exactly 2m vertices:

\[
|C|=2m.
\]

With lower bound `m≤OPT`:

\[
\boxed{|C|\le2OPT}.
\]

This is a **2-approximation** for Minimum Vertex Cover, as well as a verifiable solution/bound pair:

\[
m\le OPT\le2m.
\]

Note **maximal** does not mean **maximum** matching. The 2-approximation proof needs only maximal matching, not solving maximum matching.

## 8. Minimization Example: Star Graph

Consider 5 vertices V={0,1,2,3,4} and four edges:

~~~text
(0,1), (0,2), (0,3), (0,4)
~~~

Vertex 0 is the center; vertices 1, 2, 3, 4 are leaves.

Greedy maximal matching in edge order picks (0,1). All remaining edges touch matched vertex 0, so none can be added. We have:

\[
m=1.
\]

**Lower bound from matching:**

\[
\boxed{L=1}.
\]

Taking both matching endpoints yields cover:

~~~text
C = {0,1}
size(C) = 2
~~~

Every edge touches vertex 0, so C is feasible. It gives:

\[
\boxed{U=2}.
\]

Bound pair:

\[
1\le OPT\le2.
\]

Certified ratio for the current solution:

\[
\boxed{\frac{U}{OPT}\le\frac{U}{L}=2}.
\]

### 8.1. Improving the Solution Without Changing the Lower Bound

A simple heuristic notices vertex 0 covers all edges and returns:

~~~text
C' = {0}
size(C') = 1
~~~

This is a valid cover, giving new upper bound U=1. Matching lower bound remains L=1. Thus:

\[
\boxed{1\le OPT\le1\Rightarrow OPT=1}.
\]

Solution `{0}` is **provably optimal** by closing the bounds, without running brute force over all \(2^5\) vertex subsets.

### 8.2. Why the Algorithm's Factor 2 Is Not the Actual Ratio of Every Run

On the star graph, matching-cover has size 2 while optimum is 1, hitting the worst-case ratio 2.

On other graphs, matching-cover can equal OPT or have a ratio below 2. The theorem \(|C|\le2OPT\) is only a **worst-case bound**, never claiming every output equals 2×OPT.

If a stronger lower bound comes from specific graph structure or a tighter relaxation, the instance-specific ratio can also be tightened.

## 9. What Should a Quality Certificate Contain?

A good report does not just say “98% optimal”. For each optimization solve include:
- **Input version:** ID, hash, or data version; never mix stale bounds with a new solution.
- **Problem type:** minimize or maximize.
- **Objective formula** and units.
- **Concrete solution:** list of items/vertices/edges/schedule and a feasibility check.
- **L and U:** exact values, provenance, and applicability conditions.
- **Bound type:** relaxation, matching, dual feasibility, exact subtree bound, or an approximation theorem.
- **Absolute gap** and certified ratio when division is valid.
- **Status:** OPTIMAL, GUARANTEED, PARTIAL, UNKNOWN, or HEURISTIC_ONLY; defined consistently across the system.
- **Budget:** time limit, RAM, node count, epsilon, or trial count.
- **Timestamp / algorithm version:** especially when results support audits.

Without valid bounds, report **feasible solution and benchmarks**, never a claimed optimality gap from intuition.

### 9.1. Closed Bounds and Optimality Proof

If L=U for the same problem and dataset, a feasible solution achieving the matching bound is optimal.

Examples:
- Maximization: solution 16 and proof OPT≤16.
- Minimization: cover 1 and matching proof OPT≥1.

This does not mean any floating-point `L≈U` proves optimality: account for **arithmetic error, rounding, and tolerances**.

### 9.2. When Bounds Do Not Close

If maximization has L=15, U=16, we know the solution is within 1 of OPT; if minimization has L=1, U=2, we know the solution is within 1 of OPT.

Both gaps look equal in absolute size, yet:
- Maximization: quality ratio ≥15/16.
- Minimization: cost ratio ≤2/1=2.

Reporting a single “gap percentage” without **formula and optimization direction** invites misinterpretation.

## 10. Bounds for Integer Problems: Floor and Ceil

When f(x) is always integral:

- For **maximization**, if U is a rational upper bound then:
  
  \[
  OPT\le\lfloor U\rfloor.
  \]

- For **minimization**, if L is a rational lower bound then:
  
  \[
  OPT\ge\lceil L\rceil.
  \]

This is **valid tightening** based on integrality of OPT.

Examples:
- Knapsack has upper bound 33/2 ⇒ OPT≤16.
- A min problem has lower bound 7/2 ⇒ OPT≥4, **provided** every feasible solution has integer objective.

If the objective can be non-integer, applying floor/ceil breaks correctness.

### 10.1. Never Round in the Wrong Direction

- Maximization: `ceil(U)` remains a valid upper bound (just looser); `floor(U)` is valid only when OPT is integral.
- Minimization: `floor(L)` remains a valid lower bound (just looser); `ceil(L)` is valid only when OPT is integral.
- Maximization taking `ceil(L)` on a non-integer solution's lower bound can create a false lower bound.
- Minimization taking `floor(U)` on a non-integer solution's upper bound can create a false upper bound.

With floating point, rounding direction must be controlled so no false inequality is certified. Rational `BigInteger` arithmetic avoids this on integer data.

## 11. Choosing Bounds When OPT Cannot Be Solved

### 11.1. Relaxation

Relax constraints to obtain an easier problem:
- Maximization: relaxation optimum yields an upper bound.
- Minimization: relaxation optimum yields a lower bound.

Examples: fractional knapsack, LP relaxation, dropping hard constraints. Bound quality depends on how closely the relaxation approximates the integer problem.

### 11.2. Combinatorial Inequalities

Without solving a relaxation:
- Vertex Cover: matching size is a lower bound.
- Many scheduling problems: total duration divided by machine count can be a lower bound after checking machine/constraint models.
- Path problems: a concrete path is an upper bound for shortest path; an admissible heuristic or relaxed problem can provide a lower bound.

Never reuse a familiar bound formula when real constraints differ, e.g., negative edges, precedence constraints, or heterogeneous machine speeds.

### 11.3. Dual Bounds

For linear problems with a dual, **feasible dual solutions** provide bounds by **weak duality**:
- In standard minimization LP, a feasible dual maximization point gives a lower bound.
- In standard maximization LP, a feasible dual minimization point gives an upper bound.

To use a dual bound as a certificate, verify **dual feasibility**; an arbitrary dual vector need not bound OPT.

### 11.4. Search-Tree Bounds

In branch-and-bound:
- Maintain the global feasible incumbent.
- Each open node has an upper bound (max) or lower bound (min).
- Aggregate bounds over all remaining open branches for a valid global bound.
- Prune a branch only if its bound proves it cannot improve the incumbent.

A bound computed for the current branch **is not** a global bound while other open branches remain.

## 12. Anytime Evaluation, Timeouts, and Stopping Rules

An anytime algorithm provides a current solution before finishing and improves it with more time.

### 12.1. Safe Bound Updates

For **maximization**:
- Incumbent L only **increases** when a better feasible solution is found.
- Global upper bound U can **decrease** as proofs rule out higher values.
- Always maintain L≤U; if L=U, certify optimum.

For **minimization**:
- Incumbent U only **decreases** when a better feasible solution is found.
- Global lower bound L can **increase** as proofs tighten.
- Always maintain L≤U.

If software ever reports **inverted bounds** (L>U), at least one part of the certificate, arithmetic, or data version is broken. Never silently swap the two numbers to hide the bug.

### 12.2. Stopping by Quality, Not Necessarily Optimum

A system may stop when:
- `G_abs ≤ additive tolerance`.
- Maximization: `L/U ≥ alpha`, with U>0.
- Minimization: `U/L ≤ rho`, with L>0.
- Certificate `L=U` is reached.
- Deadline expires, returning PARTIAL along with current bounds.

Distinguish **meeting a quality target** from **proving optimality**. For instance, `L/U≥0.99` does not imply `L=OPT`; it only certifies at least 99% of OPT under ratio assumptions.

### 12.3. When Bounds Are Loose

A solution may actually be optimal while bounds are not yet tight. For instance, a solver finds optimum 16 yet proves only U=17; it lacks an **optimality certificate** from `(L,U)` even if an external oracle knows 16 is optimal.

Never call an algorithm “low quality” merely because the **certified gap is large**: the gap may reflect a loose bound rather than a weak solution.

There are two distinct improvement avenues:
1. **Improve the solution (incumbent):** raise L in max, lower U in min.
2. **Improve the proof (bound):** lower U in max, raise L in min.

Good heuristics mainly advance the first; relaxations, cutting planes, and branching advance the second.

## 13. Independent Verification on Small Data

To trust an evaluation system, test **both solutions and bounds** against a simple oracle on small instances.

### 13.1. Knapsack Testing

Generate n≤10 items, positive weights, nonnegative values, small capacity:
1. Enumerate all 2ⁿ subsets to find true OPT.
2. Build the density-greedy plan and verify feasibility.
3. Compute rational fractional upper U.
4. Verify \(f(\text{greedy})\le OPT\le U\).
5. Since OPT is integral, verify \(OPT\le\lfloor U\rfloor\).
6. Run exact DP and compare its value with the oracle.
7. Verify DP's item list is feasible and weight/value match.
8. When a solution equals `floor(U)`, confirm the optimality certificate.

Specifically test W=0, overweight items, zero-value items, tied densities, single item, many items, and totals near `long` limits.

### 13.2. Vertex Cover Testing

Generate simple undirected graphs n≤9:
1. Enumerate all 2ⁿ vertex subsets to find minimum cover OPT.
2. Scan edges to build maximal matching M.
3. Take both endpoints of edges in M as cover C.
4. Verify **every edge is covered**.
5. Verify \(|M|\le OPT\le|C|=2|M|\).
6. If an improved cover has size `|M|`, certify optimum immediately.

Test empty graphs, single edge, stars, cycles, small cliques, multi-component graphs, and isolated vertices. On empty graphs, `L=U=0` is optimal while **ratio U/L=0/0 is undefined**.

### 13.3. Counterexample Tests

A strong verification suite intentionally supplies:
- A candidate **violating capacity**.
- A cover missing an edge.
- An **upper bound smaller than candidate lower** in max.
- A **lower bound larger than candidate upper** in min.
- A fractional bound **rounded the wrong way**.
- A certificate from stale data.

The checker must reject them rather than silently “fixing them up”.

## 14. Complete Java 17 Code: Solutions, Bounds, and Certificates

Save as **BoundQualityDemo.java**. Includes:
- Maximization Knapsack: density greedy, exact `BigInteger` `Fraction` fractional upper bound, exact DP with backtracking, plan verification.
- Minimization Vertex Cover: matching lower bound, cover from maximal matching, cover verification, and small-n brute-force oracle.
- Absolute gap, ratio, and optimality certificate checks.
- Corrupted input/output rejection to prevent false bound reports.
- Example with **fractional bound 33/2**, tightened to **integer bound 16**, then closed by value-16 solution.

Program contracts:
- Knapsack: positive `int` weights, nonnegative `long` values, W≥0; total item value must fit in `long` for `long` DP.
- Graph: undirected loop-free graph with vertices 0..V−1; duplicate edges if present do not break maximal matching correctness.
- Demo limits on exact DP/brute force merely prevent excessive allocation/search and do not alter mathematical definitions.
- `BigInteger` for all density cross-multiplications and fractional bounds.
- No `double` used to **certify** bounds.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class BoundQualityDemo {
    private BoundQualityDemo() {
    }

    private static final int MAX_KNAPSACK_W = 10_000;
    private static final long MAX_DP_CELLS = 500_000;
    private static final int MAX_COVER_BRUTE_VERTICES = 18;

    public record Item(int weight, long value) {
    }

    public record Plan(long value, int weight, List<Integer> indices) {
        public Plan {
            indices = List.copyOf(indices);
        }
    }

    // Exact numerator/denominator; all upper bounds in demo are nonnegative.
    public record Fraction(
            BigInteger numerator, BigInteger denominator) {
        public Fraction {
            Objects.requireNonNull(numerator, "numerator");
            Objects.requireNonNull(denominator, "denominator");
            if (denominator.signum() == 0) {
                throw new IllegalArgumentException(
                        "Denominator cannot be zero");
            }
            if (denominator.signum() < 0) {
                numerator = numerator.negate();
                denominator = denominator.negate();
            }
            BigInteger gcd = numerator.gcd(denominator);
            numerator = numerator.divide(gcd);
            denominator = denominator.divide(gcd);
        }

        public static Fraction whole(long x) {
            return new Fraction(
                    BigInteger.valueOf(x), BigInteger.ONE);
        }

        // Valid only for an upper bound of an integer objective.
        public BigInteger floorNonnegative() {
            if (numerator.signum() < 0) {
                throw new IllegalArgumentException(
                        "Negative bound outside demo contract");
            }
            return numerator.divide(denominator);
        }

        @Override
        public String toString() {
            return denominator.equals(BigInteger.ONE)
                    ? numerator.toString()
                    : numerator + "/" + denominator;
        }
    }

    private static void validateItems(Item[] items, int capacity) {
        Objects.requireNonNull(items, "items");
        if (capacity < 0) {
            throw new IllegalArgumentException(
                    "Capacity must be nonnegative");
        }
        long totalValue = 0;
        for (Item item : items) {
            Objects.requireNonNull(item, "item");
            if (item.weight() <= 0 || item.value() < 0) {
                throw new IllegalArgumentException(
                        "Weight positive and value nonnegative required");
            }
            totalValue = Math.addExact(totalValue, item.value());
        }
    }

    private static List<Integer> densityOrder(
            Item[] items, int capacity) {
        List<Integer> order = new ArrayList<>();
        for (int i = 0; i < items.length; i++) {
            // Skip items that cannot fit even alone.
            if (items[i].weight() <= capacity) {
                order.add(i);
            }
        }

        order.sort((i, j) -> {
            Item a = items[i], b = items[j];
            BigInteger left = BigInteger.valueOf(a.value())
                    .multiply(BigInteger.valueOf(b.weight()));
            BigInteger right = BigInteger.valueOf(b.value())
                    .multiply(BigInteger.valueOf(a.weight()));
            int cmp = right.compareTo(left);
            return cmp != 0 ? cmp : Integer.compare(i, j);
        });
        return order;
    }

    // A feasible heuristic; by itself it has no
    // worst-case ratio guarantee for 0/1 Knapsack.
    public static Plan densityGreedy(Item[] items, int capacity) {
        validateItems(items, capacity);
        List<Integer> indices = new ArrayList<>();
        int used = 0;
        long value = 0;

        for (int index : densityOrder(items, capacity)) {
            Item item = items[index];
            if (item.weight() <= capacity - used) {
                used += item.weight();
                value = Math.addExact(value, item.value());
                indices.add(index);
            }
        }
        Collections.sort(indices);
        return new Plan(value, used, indices);
    }

    // Relaxation 0<=x_i<=1: upper bound for 0/1 Knapsack.
    public static Fraction fractionalUpper(
            Item[] items, int capacity) {
        validateItems(items, capacity);
        int remaining = capacity;
        BigInteger whole = BigInteger.ZERO;

        for (int index : densityOrder(items, capacity)) {
            Item item = items[index];
            if (item.weight() <= remaining) {
                whole = whole.add(
                        BigInteger.valueOf(item.value()));
                remaining -= item.weight();
            } else {
                BigInteger w = BigInteger.valueOf(item.weight());
                BigInteger numerator = whole.multiply(w)
                        .add(BigInteger.valueOf(item.value())
                                .multiply(BigInteger.valueOf(
                                        remaining)));
                return new Fraction(numerator, w);
            }
        }
        return new Fraction(whole, BigInteger.ONE);
    }

    public static boolean feasibleKnapsack(
            Item[] items, int capacity, Plan plan) {
        validateItems(items, capacity);
        Objects.requireNonNull(plan, "plan");

        long totalWeight = 0;
        long totalValue = 0;
        Set<Integer> seen = new HashSet<>();

        for (Integer index : plan.indices()) {
            if (index == null || index < 0
                    || index >= items.length || !seen.add(index)) {
                return false;
            }
            Item item = items[index];
            totalWeight += item.weight();
            totalValue = Math.addExact(totalValue, item.value());
        }
        return totalWeight <= capacity
                && totalWeight == plan.weight()
                && totalValue == plan.value();
    }

    // Exact DP keeping table for backtracking. Only run when RAM permits.
    public static Plan exactKnapsack(
            Item[] items, int capacity) {
        validateItems(items, capacity);
        int n = items.length;
        long cells = ((long) n + 1) * ((long) capacity + 1);
        if (capacity > MAX_KNAPSACK_W || cells > MAX_DP_CELLS) {
            throw new IllegalArgumentException(
                    "Exact DP demo budget exceeded");
        }

        long[][] dp = new long[n + 1][capacity + 1];
        boolean[][] take = new boolean[n + 1][capacity + 1];

        for (int i = 1; i <= n; i++) {
            Item item = items[i - 1];
            for (int c = 0; c <= capacity; c++) {
                long best = dp[i - 1][c];
                if (item.weight() <= c) {
                    long candidate = Math.addExact(
                            dp[i - 1][c - item.weight()],
                            item.value());
                    if (candidate > best) {
                        best = candidate;
                        take[i][c] = true;
                    }
                }
                dp[i][c] = best;
            }
        }

        List<Integer> indices = new ArrayList<>();
        int remaining = capacity;
        for (int i = n; i >= 1; i--) {
            if (take[i][remaining]) {
                indices.add(i - 1);
                remaining -= items[i - 1].weight();
            }
        }
        Collections.reverse(indices);
        return new Plan(
                dp[n][capacity],
                capacity - remaining,
                indices);
    }

    // Caller must supply a proven valid upper bound.
    // Rejects at least contradictory certificates L>U.
    public static BigInteger certifiedMaxGap(
            long feasibleValue, Fraction upper) {
        Objects.requireNonNull(upper, "upper");
        if (feasibleValue < 0) {
            throw new IllegalArgumentException(
                    "Negative objective outside demo contract");
        }

        BigInteger roundedUpper = upper.floorNonnegative();
        BigInteger lower = BigInteger.valueOf(feasibleValue);
        if (roundedUpper.compareTo(lower) < 0) {
            throw new IllegalArgumentException(
                    "Inconsistent lower and upper bounds");
        }
        return roundedUpper.subtract(lower);
    }

    public record Edge(int u, int v) {
    }

    public record CoverResult(
            List<Integer> vertices, int matchingSize) {
        public CoverResult {
            vertices = List.copyOf(vertices);
        }
    }

    private static void validateGraph(
            int vertexCount, List<Edge> edges) {
        Objects.requireNonNull(edges, "edges");
        if (vertexCount < 0) {
            throw new IllegalArgumentException(
                    "Vertex count must be nonnegative");
        }
        for (Edge e : edges) {
            Objects.requireNonNull(e, "edge");
            if (e.u() < 0 || e.u() >= vertexCount
                    || e.v() < 0 || e.v() >= vertexCount
                    || e.u() == e.v()) {
                throw new IllegalArgumentException(
                        "Invalid edge or self-loop");
            }
        }
    }

    // Matching built greedily, maximal in edge order.
    // Endpoints of matching form a valid vertex cover.
    public static CoverResult matchingCover(
            int vertexCount, List<Edge> edges) {
        validateGraph(vertexCount, edges);
        boolean[] matched = new boolean[vertexCount];
        int matchingSize = 0;

        for (Edge e : edges) {
            if (!matched[e.u()] && !matched[e.v()]) {
                matched[e.u()] = true;
                matched[e.v()] = true;
                matchingSize++;
            }
        }

        List<Integer> cover = new ArrayList<>();
        for (int v = 0; v < vertexCount; v++) {
            if (matched[v]) {
                cover.add(v);
            }
        }
        return new CoverResult(cover, matchingSize);
    }

    public static boolean feasibleCover(
            int vertexCount, List<Edge> edges,
            List<Integer> selected) {
        validateGraph(vertexCount, edges);
        Objects.requireNonNull(selected, "selected");
        boolean[] inCover = new boolean[vertexCount];

        for (Integer vertex : selected) {
            if (vertex == null || vertex < 0
                    || vertex >= vertexCount
                    || inCover[vertex]) {
                return false;
            }
            inCover[vertex] = true;
        }

        for (Edge e : edges) {
            if (!inCover[e.u()] && !inCover[e.v()]) {
                return false;
            }
        }
        return true;
    }

    // Brute oracle for tiny graphs; not used to build the matching.
    public static int bruteMinCover(
            int vertexCount, List<Edge> edges) {
        validateGraph(vertexCount, edges);
        if (vertexCount > MAX_COVER_BRUTE_VERTICES) {
            throw new IllegalArgumentException(
                    "Graph too large for brute demo");
        }

        int best = vertexCount + 1;
        long limit = 1L << vertexCount;
        for (long mask = 0; mask < limit; mask++) {
            int count = Long.bitCount(mask);
            if (count >= best) {
                continue;
            }

            boolean valid = true;
            for (Edge e : edges) {
                boolean a = (mask & (1L << e.u())) != 0;
                boolean b = (mask & (1L << e.v())) != 0;
                if (!a && !b) {
                    valid = false;
                    break;
                }
            }

            if (valid) {
                best = count;
            }
        }
        return best;
    }

    private static void require(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Item[] items = {
            new Item(4, 7),
            new Item(5, 8),
            new Item(6, 9)
        };
        int capacity = 10;

        Plan greedy = densityGreedy(items, capacity);
        Fraction upper = fractionalUpper(items, capacity);
        BigInteger integerUpper = upper.floorNonnegative();
        BigInteger gap = certifiedMaxGap(
                greedy.value(), upper);
        Plan exact = exactKnapsack(items, capacity);

        require(feasibleKnapsack(items, capacity, greedy),
                "Greedy solution infeasible");
        require(feasibleKnapsack(items, capacity, exact),
                "Exact solution infeasible");

        System.out.println("Knapsack greedy items: "
                + greedy.indices());
        System.out.println("Knapsack greedy value: "
                + greedy.value());
        System.out.println("Knapsack candidate feasible: "
                + feasibleKnapsack(items, capacity, greedy));
        System.out.println("Knapsack fractional upper: "
                + upper);
        System.out.println("Knapsack integer upper: "
                + integerUpper);
        System.out.println("Knapsack certificate gap: "
                + gap);
        System.out.println("Knapsack certified ratio: "
                + new Fraction(
                    BigInteger.valueOf(greedy.value()),
                    integerUpper));
        System.out.println("Knapsack greedy certified optimal: "
                + (gap.signum() == 0));
        System.out.println("Knapsack exact DP items: "
                + exact.indices());
        System.out.println("Knapsack exact DP value: "
                + exact.value());
        System.out.println("Knapsack exact certified optimal: "
                + (certifiedMaxGap(
                    exact.value(), upper).signum() == 0));

        List<Edge> star = List.of(
                new Edge(0, 1),
                new Edge(0, 2),
                new Edge(0, 3),
                new Edge(0, 4));

        CoverResult approximation = matchingCover(5, star);
        int lower = approximation.matchingSize();
        int candidateUpper = approximation.vertices().size();
        List<Integer> improved = List.of(0);

        require(feasibleCover(
                5, star, approximation.vertices()),
                "Matching cover infeasible");
        require(feasibleCover(5, star, improved),
                "Improved cover infeasible");

        System.out.println("Vertex matching edges: " + lower);
        System.out.println("Vertex matching cover: "
                + approximation.vertices());
        System.out.println("Vertex candidate feasible: "
                + feasibleCover(
                    5, star, approximation.vertices()));
        System.out.println("Vertex candidate upper: "
                + candidateUpper);
        System.out.println("Vertex certificate ratio: "
                + candidateUpper + "/" + lower);
        System.out.println("Vertex improved cover: "
                + improved);
        System.out.println("Vertex improved feasible: "
                + feasibleCover(5, star, improved));
        System.out.println("Vertex improved certified optimal: "
                + (improved.size() == lower));
        System.out.println("Vertex brute optimum: "
                + bruteMinCover(5, star));

        CoverResult empty = matchingCover(0, List.of());
        System.out.println("Empty vertex graph lower: "
                + empty.matchingSize());
        System.out.println("Empty vertex graph cover size: "
                + empty.vertices().size());

        System.out.println("Zero capacity knapsack upper: "
                + fractionalUpper(items, 0));

        try {
            certifiedMaxGap(15, Fraction.whole(14));
            System.out.println("Reject bad bound: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject bad bound: true");
        }

        try {
            matchingCover(3, List.of(new Edge(1, 1)));
            System.out.println("Reject self loop: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject self loop: true");
        }

        System.out.println("Reject invalid candidate: "
                + !feasibleCover(
                    5, star, List.of(0, 0)));
    }
}
~~~

### 14.1. Compiling and Running

Use JDK 17 or newer. Save as **BoundQualityDemo.java**, then:

~~~bash
javac -encoding UTF-8 BoundQualityDemo.java
java BoundQualityDemo
~~~

**Expected stdout:**

~~~text
Knapsack greedy items: [0, 1]
Knapsack greedy value: 15
Knapsack candidate feasible: true
Knapsack fractional upper: 33/2
Knapsack integer upper: 16
Knapsack certificate gap: 1
Knapsack certified ratio: 15/16
Knapsack greedy certified optimal: false
Knapsack exact DP items: [0, 2]
Knapsack exact DP value: 16
Knapsack exact certified optimal: true
Vertex matching edges: 1
Vertex matching cover: [0, 1]
Vertex candidate feasible: true
Vertex candidate upper: 2
Vertex certificate ratio: 2/1
Vertex improved cover: [0]
Vertex improved feasible: true
Vertex improved certified optimal: true
Vertex brute optimum: 1
Empty vertex graph lower: 0
Empty vertex graph cover size: 0
Zero capacity knapsack upper: 0
Reject bad bound: true
Reject self loop: true
Reject invalid candidate: true
~~~

### 14.2. Why Does the Program Report Those Results?

**Knapsack greedy [0,1], value=15:** items are sorted by densities 7/4, 8/5, 9/6. The first two take weight 9 and value 15, leaving 1 unit of capacity.

**Fractional upper 33/2:** 1/6 of the last item fits in the relaxation, adding 3/2 to 15. `Fraction` reduces 99/6 to 33/2.

**Integer upper 16:** since 0/1 optimum is integral, `floor(33/2)=16`.

**Certificate gap 1:** upper bound 16 minus current value 15.

**Certified ratio 15/16:** even though the heuristic lacks a strong standalone worst-case guarantee, against **this instance's** upper bound it is certified to achieve at least 93.75% of OPT.

**Exact DP [0,2], value=16:** picks items of weight 4 and 6, filling capacity 10 for value 7+9=16. Together with integer upper bound 16, this proves OPT=16.

**Vertex matching edges=1:** the star graph admits only one matching edge; that is a lower bound of 1 on optimal cover size.

**Matching cover [0,1], candidate upper=2:** taking both endpoints of edge (0,1) yields a 2-vertex cover; every edge touches vertex 0. Certified ratio is **2/1=2**.

**Improved cover [0]:** single-vertex set `{0}` covers all edges. Since lower bound remains 1, we have **L=U=1**, proving optimality.

**Empty graph:** no edges, so matching=0 and empty cover is valid, optimum=0. Do not divide 0/0 for a ratio.

**Zero capacity Knapsack upper 0:** all weights are positive and W=0, so no item is feasible; fractional upper after filtering is also 0.

**Reject bad bound:** passing upper=14 alongside feasible solution 15 produces contradictory `L>U`, so `certifiedMaxGap` throws `IllegalArgumentException`. Note the checker **cannot prove an arbitrary provided upper bound is valid**: it catches self-contradictions. The bound's source must be proved separately.

**Reject self loop:** the demo accepts only edges between distinct vertices. Self-loops require special handling in vertex cover and matching; rejecting them keeps our proof exact.

**Reject invalid candidate:** list `[0,0]` picks the same vertex twice, rejected as an invalid vertex set.

### 14.3. Complexity

| Component | Time | Auxiliary Space | Role |
|---|---|---|---|
| densityOrder | O(n log n) comparisons | O(n) | Density ordering |
| densityGreedy | O(n log n) comparisons | O(n) | Feasible solution, no general ratio bound |
| fractionalUpper | O(n log n) comparisons | O(n) | Exact upper bound |
| exactKnapsack | O(nW) | O(nW) | Exact solver with backtracking |
| feasibleKnapsack | O(n) + index count | O(n) | Solution verification |
| matchingCover | O(V+E) | O(V) | 2-approx solution, matching lower bound |
| feasibleCover | O(V+E) | O(V) | Cover verification |
| bruteMinCover | O(2^V(V+E)) by test loop | O(1) beyond input | Small oracle |

These bounds count arithmetic operations in the unit-cost model. `BigInteger` comparisons, cross multiplications, and gcd depend on bit widths. Weights and capacity are `int`; item values are `long`, and the code checks total value fits in `long` before DP.

## 15. Certificate-Driven Decision Workflow

A robust workflow:

1. **Identify objective direction** and data domain; never reuse max ratio formulas for min.
2. **Build a fast feasible solution** and re-verify all constraints.
3. **Construct a valid mathematical bound**: from relaxation, matching, duality, or an appropriate technique.
4. **Verify bound direction:** max needs U≥OPT; min needs L≤OPT.
5. **Normalize arithmetic:** fractions, `BigInteger`, valid floor/ceil for integer objectives.
6. **Compute certificate:** L, U, additive gap, and ratio when denominator>0.
7. **Compare against quality SLA:** does the ratio meet the threshold? Is the gap small enough?
8. **If not yet met**, spend more compute improving the solution or tightening the bound.
9. **If deadline expires**, return `PARTIAL` with the current certificate; never fake `OPTIMAL`.
10. **If L=U**, return `OPTIMAL` and preserve verification data for users/systems.

This workflow decouples **finding solutions** from **evaluating/certifying solutions**. Thus one can swap heuristics while keeping the same feasibility and bound verifiers, or keep the heuristic and sharpen reporting via stronger bounds.

## 16. Common Mistakes

1. **Confusing upper and lower bounds between maximization and minimization.**
2. **Using an infeasible plan in a certificate**, corrupting L/U from the root.
3. **Trusting a solver's self-reported objective** without recomputing from the concrete solution.
4. **Confusing absolute gap with true error**, when gap is usually only an upper bound on error.
5. **Reporting actual optimality percentage** from L/U or U/L when OPT is unknown.
6. **Using the same ratio formula for both optimization directions.**
7. **Dividing by 0** when OPT or a bound is 0.
8. **Using multiplicative ratios on potentially negative objectives** without redefining the metric.
9. **Taking an arbitrary feasible solution of a max relaxation as an upper bound** without proving it is optimal or valid.
10. **Using different data versions** for solution and bound.
11. **Arbitrarily flooring fractional upper bounds in non-integer max problems**.
12. **Rounding min lower bounds in the wrong direction**, potentially creating an invalid bound.
13. **Comparing densities via `double`**, causing ordering bugs on close fractions.
14. **Cross-multiplying with `long` without overflow checks**, corrupting density order.
15. **Using unnormalized `Fraction` with negative or zero denominator**.
16. **Failing to filter overweight items**, or wrongly filtering selectable items.
17. **Treating a fractional optimum as a valid 0/1 solution**, even though an item is split.
18. **Calling a greedy heuristic exact** because it is fast and looks good.
19. **Labeling `OPTIMAL` on timeout** while a gap remains.
20. **Treating a loose bound as proof of a bad solution**, when the solution may already be optimal.
21. **Thinking matching must be maximum**, when maximal suffices for the endpoint cover.
22. **Setting cover lower bound to cover size**, flipping minimization direction.
23. **Calling matching endpoints a valid cover without checking maximality**, omitting the covering requirement.
24. **Forgetting to check all edges are covered**, checking only vertex set size.
25. **Treating matching cover's factor 2 as the actual ratio on every instance**, confusing worst-case with typical behavior.
26. **Using one DFS branch's bound as a global bound** while other branches remain open.
27. **Pruning branches using invalid upper/lower bounds** in branch-and-bound, discarding OPT.
28. **Ignoring exact arithmetic** when certifying L=U.
29. **Using a few benchmarks to claim a global guarantee**.
30. **Skipping small-instance brute-force oracle checks**.
31. **Not returning the concrete solution (indices/vertices)**, preventing independent feasibility re-verification.
32. **Ignoring memory and bit complexity** when adding certification.
33. **Failing to define clear stopping criteria** by gap/ratio/budget.
34. **Failing to handle infeasible problems**, where formulas assuming nonempty F do not apply.
35. **Failing to distinguish probabilistic results from deterministic bounds** when bounds come from randomized algorithms.

## 17. Self-Check Questions

**Question 1.** In maximization, what bound does a feasible solution of value 15 provide?

**Answer:** Lower bound L=15, since OPT≥15.

**Question 2.** In minimization, what bound does a feasible solution of value 2 provide?

**Answer:** Upper bound U=2, since OPT≤2.

**Question 3.** What is the formula for absolute certificate gap?

**Answer:** U−L, nonnegative when bounds are valid.

**Question 4.** Why is the gap not necessarily the true error?

**Answer:** Because OPT can lie anywhere in `[L,U]`; true error may be smaller than U−L.

**Question 5.** In maximization, what ratio is guaranteed on the instance when U>0?

**Answer:** L/OPT≥L/U.

**Question 6.** In minimization, what ratio is guaranteed when L>0?

**Answer:** U/OPT≤U/L.

**Question 7.** Why does fractional knapsack yield an upper bound for 0/1 Knapsack?

**Answer:** Allowing fractional items enlarges the feasible set, so fractional optimum cannot be lower than 0/1 optimum.

**Question 8.** With W=10 and three items (4,7), (5,8), (6,9), what does greedy pick?

**Answer:** Items 0 and 1, weight 9 and value 15.

**Question 9.** What is the fractional upper bound in that example?

**Answer:** 33/2=16.5.

**Question 10.** Why can upper bound 16.5 be tightened to 16?

**Answer:** Because 0/1 OPT is an integer, so OPT≤floor(16.5)=16.

**Question 11.** Given a solution of value 16 and a proven upper bound of 16, what do we conclude?

**Answer:** OPT=16; the solution is provably optimal.

**Question 12.** What bound does a matching of size m give for Minimum Vertex Cover?

**Answer:** Lower bound m≤OPT, since each matching edge must be covered by its own vertex.

**Question 13.** Why do both endpoints of a maximal matching form a cover?

**Answer:** If an edge had both endpoints unchosen, it could enter the matching, contradicting maximality.

**Question 14.** In the star graph, what are the initial lower and upper bounds?

**Answer:** Lower=1 from matching; upper=2 from both endpoints of the matching edge.

**Question 15.** When improving the cover to `{0}`, how is optimality certified?

**Answer:** Upper=1, lower remains 1, hence OPT=1.

**Question 16.** If minimization has L=0 and U>0, is U/L valid?

**Answer:** No; denominator is 0, so use additive gap or seek a positive lower bound.

**Question 17.** When can a relaxation bound become invalid?

**Answer:** When the relaxation is solved wrong, uses a suboptimal solution on the wrong bound side, drops constraints/items improperly, or rounds illegally.

**Question 18.** Why can a heuristic without a global theorem still be certified good on a specific instance?

**Answer:** Because its feasible solution can be compared against an independent valid mathematical bound for that specific instance.

**Question 19.** Is one open branch's bound enough for a global maximization upper bound?

**Answer:** No; all remaining branches capable of containing OPT must be accounted for and aggregated properly.

**Question 20.** Does stopping at ratio 99% mean OPTIMAL?

**Answer:** No; that is only a quality assurance unless the bounds close or another optimality proof exists.

**Question 21.** Why use `BigInteger` in density comparison and fractional bounds?

**Answer:** To avoid overflow and precision loss when certifying upper bounds, especially when `v_i w_j` products exceed `long`.

**Question 22.** What test suite best verifies both solutions and bounds?

**Answer:** On small instances, use a brute-force oracle for OPT, verify solution feasibility, and assert L≤OPT≤U; add deliberate counterexamples for invalid bounds.

**Summary:** To evaluate an optimization solution when OPT is unknown, build a **certificate `L≤OPT≤U`** from a feasible solution and a valid mathematical bound. In **max**, the solution gives L, a relaxation typically gives U, and certified ratio is **L/U**. In **min**, the solution gives U, a relaxation/matching lower bound gives L, and certified ratio is **U/L**. **Gap U−L bounds error, not necessarily equaling true error**. For integer objectives, flooring max uppers and ceiling min lowers tightens certificates. **L=U proves optimality**; before bounds close, honestly report quality level, bound assumptions, and remaining budget.
