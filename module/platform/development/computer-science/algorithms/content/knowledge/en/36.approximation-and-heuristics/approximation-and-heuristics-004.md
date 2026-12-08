# Greedy Set Cover and What an Approximation Guarantee Means

## 1. From Resource Selection to Set Cover

Suppose a company must satisfy all requirements `{A, B, C, D, E, F}`. Each service bundle covers a subset of requirements. We want to buy **as few bundles as possible**, or minimize total **cost**, while still meeting **all** requirements. This is **Set Cover**.

General formulation:

- **Universe** U: all n elements that must be covered.
- **Family of subsets** S₀, S₁, …, S_(m−1), with S_i ⊆ U.
- Each set has a **positive** cost c_i; the unweighted version sets c_i=1 for all i.
- Select an index set I ⊆ {0,…,m−1} such that **the union of S_i for i∈I equals U**, and total cost \(\sum_{i\in I}c_i\) is minimized.

**Decision version:** Can we choose at most k sets (or cost at most B) to cover U? **Optimization version:** What is the minimum cost and which sets should be chosen?

General Set Cover is an **NP-hard** optimization problem; its decision version is **NP-complete**. On large inputs, enumerating all combinations of sets can be infeasible. Thus we often want a fast algorithm that produces a valid solution and carries a quantitative **approximation guarantee**.

This lesson focuses on the **greedy** algorithm, both unweighted and weighted, the harmonic bound proof, comparison against exact optima on small examples, and how to interpret the approximation factor correctly.

## 2. Exact Definition of Solution and OPT

An index set I is a **feasible solution** if every u∈U lies in at least one S_i with i∈I. In the unweighted problem, solution cost is the number of chosen sets |I|. In the weighted problem, cost is the sum of c_i.

Let **OPT** be the minimum cost over all feasible solutions. If no solution exists (for instance, some element appears in no subset), the problem is **infeasible**: OPT is neither 0 nor −1 in the mathematical sense; a program may use −1 as an **error code**, but must never plug it into an approximation inequality.

If U=∅, selecting 0 sets is optimal and OPT=0. Then the ratio cost/OPT is 0/0, **undefined**, so it must be handled as a degenerate case rather than arbitrarily printing “ratio=1.0”.

If an element belongs to multiple sets, it still only needs to be covered **at least once**. Set Cover differs from **Exact Cover** (cover each element exactly once) and from **Vertex Cover** (select vertices so every edge has at least one chosen endpoint). **Maximum Coverage** with a budget of k sets asks to cover **as many elements as possible**, not cover everything with **the fewest sets**; the two objectives have different approximation theorems.

## 3. Greedy Algorithm for Unweighted Set Cover

Maintain the set of **uncovered** elements R, initially R=U. At each step, pick the set S_i that shrinks R the most, i.e., has the largest **gain**:

**gain_i = |S_i ∩ R|**.

After choosing i, update R ← R \ S_i. Repeat until R=∅. If R still has elements while every set has gain=0, the input **has no full cover**, so return status “IMPOSSIBLE”.

```text
R = U
chosen = []
while R is not empty:
    i = set with largest |S_i ∩ R|
    if all gains are 0:
        return IMPOSSIBLE
    chosen.add(i)
    R = R \ S_i
return chosen
```

**Why pick by “new elements”?** A huge set whose elements are mostly already covered might contribute only 1 new requirement. Scoring by initial size |S_i| in every round is wrong; `|S_i∩R|` must be recomputed after each selection.

**Tie-breaking:** when multiple sets share the same gain, picking the smallest index is a deterministic convention that simplifies testing. The approximation theorem holds for any tie-breaker that achieves maximum gain, though the concrete solution may differ.

### 3.1. Example Where Greedy Is Not Optimal

Let U={1,2,3,4,5,6} and three sets:

| Set | Elements | Initial Gain |
|---|---|---:|
| A | {1,2,3,4} | 4 |
| B | {1,2,5} | 3 |
| C | {3,4,6} | 3 |

Greedy picks **A** first because gain 4 is largest. Then R={5,6}; B adds only 5 and C adds only 6, forcing greedy to pick **both B and C**. Greedy's result: **3 sets**.

However, **B∪C=U**, needing only **2 sets**. Since no single set covers all of U, OPT=2. This is a counterexample:

**cost(greedy)=3, OPT=2, ratio=3/2=1.5.**

It proves greedy Set Cover is **not an exact algorithm**. Yet “not always optimal” does not mean “valueless”: the approximation guarantee tells us how bad it can get via a formula valid for all feasible instances.

### 3.2. An Example Where Greedy Succeeds

U={A,B,C,D}; S₀={A,B}, S₁={C,D}, S₂={A,C}. Greedy can pick S₀ on the tie, then S₁ to cover everything, cost 2. No single set covers four elements, so OPT=2. Note that a successful example does not prove greedy is always exact.

## 4. Weighted Set Cover: Cost per New Element

When each set S_i has cost c_i>0, picking the set with the largest gain **regardless of cost** can be far too expensive. The proper greedy rule for the weighted version picks the set with the **smallest** ratio:

**score_i = c_i / |S_i ∩ R|**, considering only gain_i>0.

Equivalently, pick the **largest gain_i/c_i**. This is the average cost paid per newly covered uncovered element, not cost divided by the original size of S_i.

```text
R = U
chosen = []
while R is not empty:
    consider all i with gain_i = |S_i ∩ R| > 0
    pick i minimizing c_i/gain_i
    if none: return IMPOSSIBLE
    add i; R = R \ S_i
return chosen
```

If all c_i=1, minimizing c_i/gain_i is identical to maximizing gain_i; hence the weighted algorithm on unit costs reduces exactly to the unweighted algorithm.

### 4.1. Example Where Weights Change the Decision

Reuse U={1,…,6} and sets A,B,C from Section 3, but set c_A=10, c_B=c_C=3.

Initially:

- A: cost/gain = 10/4 = 2.5.
- B: cost/gain = 3/3 = 1.
- C: cost/gain = 3/3 = 1.

Pick B on the index tie, then C covers the remaining three elements. Greedy cost is **6**, equal to OPT **6**. By contrast, picking purely by largest gain chooses A and ends up costing 10+3+3=16.

### 4.2. Weighted Greedy Can Also Be Suboptimal

U={1,2,3,4}; A={1,2,3}, c_A=4; B={1,2}, c_B=3; C={3,4}, c_C=3.

Greedy picks A first because 4/3 < 3/2. After A only element 4 remains, forcing C: total **7**. Yet B∪C=U costs **6**, which is optimal. Ratio **7/6 > 1**. Using the ratio is a **guaranteed heuristic**, not an exact method.

### 4.3. Comparing Scores Without Floating-Point Division

If costs are positive integers, compare c_i/g_i against c_j/g_j by cross multiplication:

**c_i·g_j < c_j·g_i**.

In Java with c_i<=1_000_000 and positive `int` g_i, the product is under about 2.15·10¹⁵, fitting comfortably in a signed `long`. The demo enforces cost bounds and uses `long` for cross multiplication; for huge or unbounded integer costs, exact integer arithmetic like `BigInteger` is needed to prevent overflow.

For floating-point costs, consider rounding error when comparing ratios and establish a clear tie-breaking policy. With negative costs, “pick to reduce cost” becomes a different problem; this lesson specifies **positive costs**.

## 5. What Is an Approximation Factor?

An algorithm for a **minimization** problem is called an **α-approximation** (α≥1) if, for **every feasible instance** within the theorem's scope, the algorithm runs in polynomial time and returns a feasible solution of cost ALG satisfying:

**OPT ≤ ALG ≤ α · OPT.**

The left inequality holds because OPT is minimum. The right inequality is the **performance guarantee**. For greedy Set Cover, α is expressed via a harmonic number depending on instance size.

**Do not confuse:**

- Factor α=2 does **not** mean “correct with 50% probability”, “off by 2 elements”, or “uses at most two extra sets”. It means **total cost is at most twice the optimal cost**.
- The guarantee α is an **upper bound across all feasible instances**, not the average of 100 trials.
- ALG/OPT on a **single instance** can be much smaller than α and even equal 1; α does not say greedy always performs that badly.
- A **multiplicative** approximation ratio differs from an **additive** guarantee like ALG≤OPT+K.
- The solution must cover all of U. A cheap selection that leaves an element uncovered does **not** count as a valid approximation for standard Set Cover.

### 5.1. Harmonic Number H_d

Let **d = max_i |S_i|**, the size of the largest set in the input, and:

**H_d = 1 + 1/2 + … + 1/d** for d≥1.

Some values:

| d | Approximate H_d |
|---:|---:|
| 1 | 1.0000 |
| 2 | 1.5000 |
| 3 | 1.8333 |
| 4 | 2.0833 |
| 5 | 2.2833 |
| 6 | 2.4500 |
| 10 | 2.92897 |

For d≥1: **H_d ≤ 1+ln d ≤ 1+ln n**, because every S_i⊆U. When U is empty, OPT=0 and we return the empty result directly; do not try to turn H_0 into a ratio.

**Theorem:** For feasible Set Cover with c_i>0, the weighted greedy algorithm picking minimum c_i/gain_i satisfies:

**ALG ≤ H_d · OPT.**

This also holds for unweighted greedy since all c_i=1. Many texts state **H_n** or **1+ln n** for brevity; the bound using d can be significantly stronger when sets are much smaller than U.

### 5.2. Reading the Bound on the Six-Element Example

In the example A={1,2,3,4}, B={1,2,5}, C={3,4,6}, we have d=4; H₄=25/12≈2.0833.

Greedy=3, OPT=2, actual ratio 1.5. The theorem allows ALG≤H₄·OPT≈4.1667, meaning the bound is valid yet **not tight** on this instance. It does **not** predict greedy will pick 4.1667 sets; set count is an integer and greedy actually picks 3.

Using H₆≈2.45 is also valid, though looser since d=4. When stating a guarantee, always state whether it uses d or n so readers do not misapply the formula.

## 6. Proof of the H_d Guarantee via the “Charging” Method

This proof is essential for understanding **why greedy has a guarantee**, rather than merely memorizing a formula.

### 6.1. Charging Each Element

Suppose in a round, greedy picks a set S with **g uncovered elements** and cost c(S). We assign a “price” (charge):

**price(u) = c(S)/g** for each element u **newly covered** in that round.

Every element of U is covered for the first time exactly once, so it is charged once. The total price across U equals the total cost of the sets greedy picked:

**ALG = ∑_{u∈U} price(u).**

No repeat price is charged for elements covered in earlier rounds. That is why gain must count **new** elements.

### 6.2. Examining Any Set T in the Optimal Solution

Pick T∈OPT, with t=|T|≤d and cost c(T). Consider the moments when elements of T are first covered by greedy. When **r** elements of T remain uncovered, T itself is a candidate with gain≥r (equal to r if considering T∩R). Since greedy picks the minimum cost/gain ratio, the ratio of the set greedy picks in that round satisfies:

**c(S_greedy)/gain(S_greedy) ≤ c(T)/r.**

Thus each element of T newly covered in that round receives price ≤c(T)/r. If one round covers multiple elements of T simultaneously, assign them the same price and compare their sum against the corresponding terms of 1/t + … + 1/1. The result is:

**∑_{u∈T} price(u) ≤ c(T)·H_t ≤ c(T)·H_d.**

The optimal sets do not need to be disjoint for this argument to hold.

### 6.3. Summing Prices Without Double-Counting

Sets in the optimal solution may overlap. To avoid counting an element's price multiple times, **assign each u∈U to one optimal set T containing it**, by any arbitrary rule. The total price of elements assigned to T does not exceed the total price over all of T, because all prices are nonnegative.

Hence:

**ALG = ∑_u price(u) ≤ ∑_{T∈OPT} c(T)·H_|T| ≤ H_d∑_{T∈OPT}c(T) = H_d·OPT.**

This proves both the weighted and unweighted cases. The key point is that **any optimal set remains a candidate** at every step, so greedy can never have a worse ratio than that set over its remaining uncovered elements.

### 6.4. Why Does H_d Have Logarithmic Growth?

We have H_d ≤ 1 + ∫₁ᵈ (1/x)dx = 1+ln d. Intuitively, when an optimal set has only r uncovered elements left, the “fair price” per element can rise up to c(T)/r; summing over r=t,t−1,…,1 yields the harmonic series.

When d is a small constant, H_d is a constant. As d grows, H_d grows slowly, approximately ln d+γ. Still, “slow growth” is different from a size-independent constant factor on general Set Cover.

### 6.5. Hypotheses of the Theorem

- A full cover must exist.
- Costs must be positive (unit cost 1 for unweighted).
- Greedy must pick the **exact minimum cost/new-gain ratio** in each round, or largest gain when all costs=1.
- Sets S_i must be represented and have their gain evaluated accurately, without omitting choices.
- If using a heuristic like “pick largest initial size”, or adding conflict/budget constraints without re-proving, you **cannot** claim this H_d guarantee.

## 7. Practical Meaning of a Guarantee vs. a Heuristic

A **heuristic** is a selection rule that may work well in practice without necessarily carrying a near-optimality bound for all instances. An **approximation algorithm** may also use a greedy heuristic, yet it is placed in a well-defined problem/model with a proof of **output feasibility and cost ratio**.

For example, greedy ratio is an H_d approximation, whereas “try 10 times and take the smallest solution” is merely an empirical technique unless separately proven. Running more trials does not automatically create a guarantee valid for all inputs.

Between two algorithms, one with a theoretically weaker α guarantee may still run faster on a specific kind of data. **Approximation factor** and **running time** are distinct metrics. One must weigh n, m, memory, set generation, data access costs, and exactness requirements.

### 7.1. Upper Bounds and Lower Bounds in Quality Evaluation

A feasible greedy solution gives an **upper bound** on OPT: OPT≤ALG. A valid lower bound LB≤OPT can help evaluate quality on the running instance: if LB>0, we have ALG/OPT≤ALG/LB. On small instances, use an exact solver to find OPT and the true ratio; on large instances, relaxations or dual fitting can provide a proven LB.

**Never** treat “another algorithm's solution” as a lower bound; any feasible solution is also an upper bound. Nor can greedy's output prove greedy itself is optimal.

## 8. Feasibility Check Before Running

If there exists u∈U not contained in any S_i, no selection of sets can cover U. Checking whether the **union of the entire family** equals U is a necessary and sufficient condition for standard Set Cover feasibility when all sets are allowed: if the full union falls short, it is impossible; if it covers U, picking all sets is a valid solution.

Cases that must be handled explicitly:

| Case | Result |
|---|---|
| U=∅ | Feasible, cost 0, select 0 sets |
| U≠∅, no sets | Impossible to cover |
| Some element appears in no set | Impossible to cover |
| Empty sets | Gain 0, ignored while uncovered elements remain |
| Duplicate set contents | Valid to include, though greedy only needs choices giving new coverage |
| One set equals U | If cost is favorable, greedy may pick it right away; optimum may differ in weighted mode |
| All sets have cost 1 | Weighted greedy reduces to unweighted |
| Cost 0 or negative | Outside the c_i>0 contract of this program/theorem |
| Input contains elements outside U | Must reject or normalize explicitly, never ignore silently |

**Tie-breaking:** if two sets have the same score, choosing the smaller index yields deterministic stdout. An algorithm need not always produce the exact same sets when input order changes; it only needs to cover U and satisfy the theorem's cost bound.

## 9. Complexity of a Simple Implementation

Let n=|U|, m be the number of sets, and w be the machine word size when using a bitset. Each greedy round recomputes gain by intersecting with the uncovered set, taking roughly O(n/w) word operations per set; scanning m sets takes O(m·n/w). Each round picks a set covering at least one new element, so there are at most min(n,m) rounds.

The time of a **full-rescan** implementation is roughly **O(m·min(n,m)·⌈n/w⌉)** word operations, plus object and bitset management overhead. Memory to store the sets is O(m·⌈n/w⌉) words, plus O(n/w) for the uncovered set.

When m or n is large, one can use an inverted index from elements to sets containing them, a priority queue with gain updates / lazy re-evaluation, or sparse data structures to avoid rescanning all sets. When updating scores, the **current** cost/gain ratio must be preserved; a heap storing stale gains without re-checking can lose the standard greedy property and invalidate the H_d proof.

### 9.1. Exact Brute Force and Exact DP on Small Inputs

Enumerating all families of sets has 2^m choices; each choice checks the union and sums costs, taking exponential time in m. For small n, there is an element-mask DP:

**dp[mask] = minimum cost to cover at least the elements in mask**.

Initialize dp[0]=0; process each set S_i in turn, allowing skipping or selecting it once, updating:

**next[mask ∪ S_i] = min(next[mask ∪ S_i], dp[mask]+c_i).**

After all m sets, dp[full] is OPT if finite. Complexity is O(m·2^n) time and O(2^n) memory using two array layers. Because n≤18 in the test code, DP is fast enough to serve as an **independent oracle** for subset-enumeration brute force.

### 9.2. Different Roles for Greedy and Exact Solvers

Greedy builds a fast solution with an α bound for every valid instance; exact solvers suit small/structured data or when optimality must be proven. Greedy's cost can serve as an **upper bound** for branch-and-bound pruning, though a valid lower bound is still needed to prune branches.

## 10. Weighted Set Cover and Real Data Realities

In applications, resource costs may not add independently, or one vendor may have mutual-exclusion constraints with another. If “picking A requires picking B”, or “A and B cannot both be picked”, the problem **differs from standard Set Cover** and the H_d theorem does not apply automatically.

Sometimes elements of U have **varying importance**; if only partial coverage of U under a budget is required, the model is closer to weighted Maximum Coverage / budgeted coverage, not min-cost Set Cover. The standard greedy guarantee for cardinality-constrained Maximum Coverage is **1−1/e** for the appropriate maximization problem, different from min-cost Set Cover's **H_d** guarantee. Do not swap the two numbers.

When elements may be covered multiple times for reliability, or must be covered **at least r times**, we are in Set Multicover variants; these require corresponding analysis and algorithms, not silent reuse of the single-cover proof.

## 11. Charging-Method Analysis Example

Return to U={1,…,6} with A,B,C of cost 1. Greedy picks A (gain 4), charging 1/4 to elements 1,2,3,4. Then B (gain 1) charges 1 to element 5, and C (gain 1) charges 1 to element 6:

| Element | First Covering Set | Price |
|---:|---|---:|
| 1 | A | 1/4 |
| 2 | A | 1/4 |
| 3 | A | 1/4 |
| 4 | A | 1/4 |
| 5 | B | 1 |
| 6 | C | 1 |

Total price = 4·(1/4)+1+1=3, matching greedy's set count. For optimal set B={1,2,5} with t=3, total price over B is 1/4+1/4+1=1.5≤H₃·1≈1.8333. For C={3,4,6}, total price is also 1.5≤H₃.

The sum of prices over B and C equals 3, matching ALG here because the two optimal sets are disjoint. When optimal sets overlap, summing per-set prices double-counts shared elements; in the general proof, we assign each u to one optimal set containing it as in Section 6.3.

## 12. Separating Frequently Conflated Questions

**“Since greedy has an H_d guarantee, is it always good in practice?”** The theorem says **at most H_d times OPT**; that is a theoretical ceiling, not a prediction of quality distribution on real data.

**“Does a ratio of 1.5 on one example prove greedy is a 1.5-approximation?”** No. One must prove ratio ≤1.5 on **all instances** of the problem class; one or more examples are only observations.

**“Do H_n and H_d contradict each other?”** No. Since d≤n, H_d≤H_n. The H_n guarantee is weaker, yet still true.

**“Can greedy pick the same set twice?”** An already-selected set has zero new gain; picking it again covers nothing new and only adds positive cost. A proper implementation skips gain=0.

**“Can we conclude a solution is optimal from the H_d guarantee?”** No. The bound only says ALG≤H_d·OPT; proving optimality requires a matching lower bound certificate, an exact solver, or a specific structural theorem.

**“Does the bound apply when some element cannot be covered?”** No. Infeasible cases must return a dedicated status; there is no finite OPT to form a ratio.

## 13. Combined Weighted/Unweighted Pseudocode Sketch

```text
greedySetCover(U, sets, cost):
    remaining = U
    choice = []
    total = 0
    while remaining not empty:
        best = NONE
        for i in 0 .. m-1:
            gain_i = size(sets[i] ∩ remaining)
            if gain_i == 0: continue
            if best is NONE or cost[i]/gain_i < cost[best]/gain_best:
                best = i
        if best is NONE:
            return IMPOSSIBLE
        choice.append(best)
        total += cost[best]
        remaining -= sets[best]
    return (choice,total)

unweighted:
    all cost[i] = 1
    => smallest score <=> largest gain
```

Depending on requirements, empty and duplicate sets can be removed for optimization. However, when duplicate sets have different costs, one must not arbitrarily drop duplicates and keep a **more expensive** copy; proper preprocessing must keep at least the cheapest copy or prove a set is dominated before discarding it.



## 14. Complete Java 17 Code: Greedy, Exact Oracles, and Guarantee Checks

The single-file program below implements **unified greedy for both unweighted and weighted Set Cover**, using `java.util.BitSet` for element sets, comparing cost/gain scores via `long` cross multiplication, and returning `IMPOSSIBLE` as `possible=false` when coverage is impossible.

It also includes **two independent exact oracles** for small instances: enumerating all subfamilies (`2^m`) and DP over covered-element bitmasks (`m·2^n`). Finally, on random inputs, the program checks that greedy returns a feasible solution whose cost lies between OPT and H_d·OPT, without applying ratios when U is empty or infeasible.

Save the source code as `GreedySetCoverDemo.java` and compile with JDK 17 or higher:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.BitSet;
import java.util.Locale;
import java.util.Random;

public final class GreedySetCoverDemo {
    private GreedySetCoverDemo() {}

    // Domain: elements 0..universeSize-1, integer costs 1..1e6.
    static final class Instance {
        final int n;
        final BitSet[] sets;
        final int[] cost;

        Instance(int universeSize, BitSet[] input, int[] weights) {
            if (universeSize < 0 || universeSize > 2000
                    || input == null || weights == null
                    || input.length != weights.length) {
                throw new IllegalArgumentException("invalid instance");
            }
            n = universeSize;
            sets = new BitSet[input.length];
            cost = weights.clone();

            for (int i = 0; i < input.length; i++) {
                if (input[i] == null || input[i].length() > n
                        || cost[i] < 1 || cost[i] > 1_000_000) {
                    throw new IllegalArgumentException(
                        "invalid set or positive cost"
                    );
                }
                sets[i] = (BitSet) input[i].clone();
            }
        }
    }

    record Solution(boolean possible, int[] selected, long totalCost) {}

    static BitSet bits(int... indices) {
        BitSet b = new BitSet();
        for (int x : indices) {
            if (x < 0) throw new IllegalArgumentException("negative item");
            b.set(x);
        }
        return b;
    }

    static boolean coverable(Instance in) {
        BitSet union = new BitSet(in.n);
        for (BitSet set : in.sets) union.or(set);
        return union.cardinality() == in.n;
    }

    // Exact weighted greedy: minimize cost[i]/newlyCoveredCount.
    // Compare positive ratios by long cross multiplication.
    static Solution greedy(Instance in) {
        BitSet uncovered = new BitSet(in.n);
        uncovered.set(0, in.n);
        ArrayList<Integer> picks = new ArrayList<>();
        long totalCost = 0;

        while (!uncovered.isEmpty()) {
            int best = -1, bestGain = 0;

            for (int i = 0; i < in.sets.length; i++) {
                BitSet newItems = (BitSet) in.sets[i].clone();
                newItems.and(uncovered);
                int gain = newItems.cardinality();
                if (gain == 0) continue;

                if (best == -1 ||
                    (long) in.cost[i] * bestGain
                      < (long) in.cost[best] * gain) {
                    best = i;
                    bestGain = gain;
                }
                // Equal ratio keeps the first index: deterministic tie.
            }

            if (best == -1) {
                return new Solution(false, new int[0], -1);
            }
            picks.add(best);
            totalCost += in.cost[best];
            uncovered.andNot(in.sets[best]);
        }

        int[] selected = new int[picks.size()];
        for (int i = 0; i < picks.size(); i++) {
            selected[i] = picks.get(i);
        }
        return new Solution(true, selected, totalCost);
    }

    // Exact oracle 1: enumerate all subfamilies (m<=18).
    static long exactBySubsets(Instance in) {
        if (in.sets.length > 18 || in.n > 18) {
            throw new IllegalArgumentException("small instances only");
        }
        long best = Long.MAX_VALUE;
        int totalMasks = 1 << in.sets.length;

        for (int mask = 0; mask < totalMasks; mask++) {
            BitSet covered = new BitSet(in.n);
            long sum = 0;

            for (int i = 0; i < in.sets.length; i++) {
                if ((mask & (1 << i)) == 0) continue;
                sum += in.cost[i];
                covered.or(in.sets[i]);
            }
            if (covered.cardinality() == in.n && sum < best) {
                best = sum;
            }
        }
        return best == Long.MAX_VALUE ? -1 : best;
    }

    // Exact oracle 2: DP indexed by covered-element masks.
    // Costs are positive, each set may be selected 0 or 1 time.
    static long exactByCoveredMaskDp(Instance in) {
        if (in.n > 18 || in.sets.length > 18) {
            throw new IllegalArgumentException("small instances only");
        }
        int states = 1 << in.n;
        int[] masks = new int[in.sets.length];

        for (int i = 0; i < in.sets.length; i++) {
            for (int x = in.sets[i].nextSetBit(0);
                    x >= 0; x = in.sets[i].nextSetBit(x + 1)) {
                masks[i] |= 1 << x;
            }
        }

        final long inf = Long.MAX_VALUE / 4;
        long[] dp = new long[states];
        Arrays.fill(dp, inf);
        dp[0] = 0;

        for (int i = 0; i < in.sets.length; i++) {
            long[] next = dp.clone();
            for (int covered = 0; covered < states; covered++) {
                if (dp[covered] == inf) continue;
                int newMask = covered | masks[i];
                next[newMask] = Math.min(
                    next[newMask], dp[covered] + in.cost[i]
                );
            }
            dp = next;
        }
        return dp[states - 1] == inf ? -1 : dp[states - 1];
    }

    static double harmonic(int d) {
        double sum = 0;
        for (int k = 1; k <= d; k++) sum += 1.0 / k;
        return sum;
    }

    static int maxSize(Instance in) {
        int max = 0;
        for (BitSet set : in.sets) {
            max = Math.max(max, set.cardinality());
        }
        return max;
    }

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    static void verifyCertificate(Instance in, Solution answer) {
        if (!answer.possible()) {
            check(!coverable(in), "claimed impossible but cover exists");
            check(answer.totalCost() == -1,
                "impossible code is not -1");
            return;
        }

        boolean[] seen = new boolean[in.sets.length];
        BitSet union = new BitSet(in.n);
        long sum = 0;

        for (int index : answer.selected()) {
            check(index >= 0 && index < in.sets.length,
                "selected index out of range");
            check(!seen[index], "set selected twice");
            seen[index] = true;
            union.or(in.sets[index]);
            sum += in.cost[index];
        }
        check(union.cardinality() == in.n,
            "not all universe elements covered");
        check(sum == answer.totalCost(), "wrong reported cost");
    }

    static void verifyApproximation(Instance in) {
        long exact = exactBySubsets(in);
        long dp = exactByCoveredMaskDp(in);
        check(exact == dp, "two exact oracles disagree");

        Solution answer = greedy(in);
        verifyCertificate(in, answer);

        if (exact == -1) {
            check(!answer.possible(), "impossible case misclassified");
            return;
        }

        check(answer.possible(), "feasible case rejected");
        if (exact == 0) {
            check(in.n == 0 && answer.totalCost() == 0,
                "empty universe mishandled");
            return; // Do not divide 0/0 to make a ratio.
        }

        int d = maxSize(in);
        check(answer.totalCost() >= exact,
            "a feasible result beats the true optimum");
        check(answer.totalCost()
                <= harmonic(d) * exact + 1e-9,
            "harmonic approximation bound violated");
    }

    public static void main(String[] args) {
        BitSet[] sets = {
            bits(0, 1, 2, 3), // A = {1,2,3,4}
            bits(0, 1, 4),    // B = {1,2,5}
            bits(2, 3, 5)     // C = {3,4,6}
        };

        Instance unweighted = new Instance(
            6, sets, new int[] {1, 1, 1});
        Instance weighted = new Instance(
            6, sets, new int[] {10, 3, 3});

        Solution u = greedy(unweighted);
        Solution w = greedy(weighted);
        long optU = exactBySubsets(unweighted);
        long optW = exactBySubsets(weighted);

        System.out.println(
            "Unweighted greedy: " + Arrays.toString(u.selected())
                + ", cost=" + u.totalCost()
        );
        System.out.println("Unweighted optimum: " + optU);
        System.out.printf(Locale.ROOT,
            "Ratio greedy/OPT: %.3f%n",
            (double) u.totalCost() / optU);
        System.out.printf(Locale.ROOT,
            "H_4: %.3f%n", harmonic(4));

        System.out.println(
            "Weighted greedy: " + Arrays.toString(w.selected())
                + ", cost=" + w.totalCost()
        );
        System.out.println("Weighted optimum: " + optW);

        Instance impossible = new Instance(
            3, new BitSet[] {bits(0), bits(1)},
            new int[] {1, 1});
        System.out.println(
            "Impossible: " + !greedy(impossible).possible()
        );

        Instance empty = new Instance(
            0, new BitSet[0], new int[0]);
        System.out.println(
            "Empty universe cost: " + greedy(empty).totalCost()
        );

        verifyApproximation(unweighted);
        verifyApproximation(weighted);
        verifyApproximation(impossible);
        verifyApproximation(empty);

        Random random = new Random(473L);

        for (int trial = 0; trial < 900; trial++) {
            int n = random.nextInt(9);
            int m = random.nextInt(11);
            BitSet[] randomSets = new BitSet[m];
            int[] unweightedCosts = new int[m];
            int[] weightedCosts = new int[m];

            for (int i = 0; i < m; i++) {
                BitSet subset = new BitSet(n);
                for (int x = 0; x < n; x++) {
                    if (random.nextBoolean()) subset.set(x);
                }
                randomSets[i] = subset;
                unweightedCosts[i] = 1;
                weightedCosts[i] = 1 + random.nextInt(20);
            }

            verifyApproximation(new Instance(
                n, randomSets, unweightedCosts));
            verifyApproximation(new Instance(
                n, randomSets, weightedCosts));
        }

        System.out.println("Random unweighted: 900 PASS");
        System.out.println("Random weighted: 900 PASS");
    }
}
```

### 14.1. Run Commands

```bash
javac -encoding UTF-8 GreedySetCoverDemo.java
java GreedySetCoverDemo
```

**Deterministic output:**

```text
Unweighted greedy: [0, 1, 2], cost=3
Unweighted optimum: 2
Ratio greedy/OPT: 1.500
H_4: 2.083
Weighted greedy: [1, 2], cost=6
Weighted optimum: 6
Impossible: true
Empty universe cost: 0
Random unweighted: 900 PASS
Random weighted: 900 PASS
```

### 14.2. Interpreting Results and Code Correctness

- Indices 0, 1, 2 on the unweighted line correspond to A, B, C; greedy picks A first for gain 4, then B and C with gain 1 to finish. OPT picks B and C: 2 sets.
- With costs A=10, B=3, C=3, weighted greedy selects B and C for total cost 6. Picking purely by gain in this weighted instance would choose A first; that violates the proven rule.
- The line `H_4: 2.083` simply displays the harmonic bound rounded to three decimal places. It is **not** the achieved ratio; the unweighted instance's ratio is 1.5.
- `Impossible: true` is for U={0,1,2} with sets {0} and {1}, where element 2 cannot be covered; no finite OPT exists.
- `Empty universe cost: 0` is the empty solution; the program does not print a 0/0 ratio.
- `verifyCertificate` recomputes the union of selected sets, checks indices, no duplicate selections, and total cost. Thus “greedy” is not merely checking a number, but must produce a **feasible cover**.
- `verifyApproximation` compares the two exact oracles. For OPT>0 cases, it checks `OPT<=ALG<=H_d·OPT`. The bound is compared via `double` with a tiny tolerance because tests have small n, m, and costs; the actual theorem is proved in Section 6, independent of test epsilon.

### 14.3. Random Testing and Oracles

The test suite uses `Random(473L)` to generate **900** configurations with universes of 0..8 elements and 0..10 sets. On each subset configuration, it runs once with all costs equal to 1 and once with random integer costs in 1..20.

This yields **900 unweighted cases** and **900 weighted cases**, covering empty sets, empty universes, overlapping subsets, potentially infeasible inputs, and cases with multiple optima. Each case cross-checks:

1. Exact subset-enumeration brute force.
2. Exact DP over covered elements.
3. Feasibility of greedy's solution, recomputed cost, and the H_d bound if OPT>0.

**Random checks do not replace mathematical proof**; they catch implementation bugs. Nor should the number of test cases be interpreted as a failure probability of the approximation guarantee.

### 14.4. Data Limits and Immutability

In the Java code, the universe may have 0..2000 elements to demonstrate `BitSet` usage; each set cost is an integer in 1..1,000,000. Every bit set in a `BitSet` must lie in [0,n). The constructor **clones** the cost array and the `BitSet`s so callers cannot mutate an `Instance` between computations.

Only the two exact solvers require n≤18, m≤18, since they use 2^n/2^m and `int` bitmasks. Greedy can run on larger instances within allowed limits. Do not infer that the oracle's limit of 18 is a theoretical limit of Set Cover.

When comparing ratios, the code avoids `double` division: it uses cross multiplication after validating cost bounds, preventing rounding from altering set selection. For very large m and large `BitSet` size n, full rescans can become costly; this pedagogical implementation prioritizes clarity over peak throughput.

## 15. Practice Exercises with Solutions

**Exercise 1.** State the objective of unweighted Set Cover. *Answer:* choose the fewest sets whose union equals U.

**Exercise 2.** In weighted Set Cover, what is the objective function? *Answer:* minimize total cost of selected sets such that all elements of U are covered.

**Exercise 3.** What is the gain of S_i at a step? *Answer:* |S_i∩R|, the number of uncovered elements in S_i.

**Exercise 4.** Why not select by initial |S_i|? *Answer:* many elements may already be covered and bring no new benefit.

**Exercise 5.** By what criterion does unweighted greedy choose? *Answer:* largest gain, ignoring gain=0.

**Exercise 6.** By what criterion does weighted greedy choose? *Answer:* smallest c_i/gain_i.

**Exercise 7.** When all costs equal 1, how do the two greedy rules relate? *Answer:* they are equivalent.

**Exercise 8.** With U={1..6}, A={1,2,3,4}, B={1,2,5}, C={3,4,6}, which set does greedy pick first? *Answer:* A.

**Exercise 9.** How many sets does greedy pick in that example? *Answer:* 3 sets.

**Exercise 10.** Which sets form the optimal solution in that example? *Answer:* B and C, cost 2.

**Exercise 11.** What is the actual ratio in the unweighted example? *Answer:* 3/2=1.5.

**Exercise 12.** For d=4, what fraction equals H_d? *Answer:* 1+1/2+1/3+1/4=25/12.

**Exercise 13.** What does α-approximation mean for minimization? *Answer:* OPT≤ALG≤α·OPT on all feasible instances within the scope of the guarantee.

**Exercise 14.** Does α=2 mean the error probability is 50%? *Answer:* no, it is a cost ratio bound.

**Exercise 15.** Why is H_d≤H_n? *Answer:* d=max |S_i|≤|U|=n and harmonic numbers increase with d.

**Exercise 16.** How does H_d grow as a function of d when d is large? *Answer:* O(log d), specifically ≤1+ln d.

**Exercise 17.** In the charging proof, what is the price charged to each newly covered element in a round? *Answer:* cost of the chosen set divided by that round's gain.

**Exercise 18.** What does the sum of prices over all of U equal? *Answer:* greedy's total cost.

**Exercise 19.** Why is the greedy score at a step ≤c(T)/r when optimal set T has r uncovered elements remaining? *Answer:* T is a current candidate with gain at least r and greedy picks the minimum score.

**Exercise 20.** When optimal sets overlap, how do we avoid charging an element twice? *Answer:* assign each element to one optimal set containing it.

**Exercise 21.** What is OPT when U is empty? *Answer:* 0, selecting no sets.

**Exercise 22.** If an element belongs to no set, what should be returned? *Answer:* infeasible, without computing an approximation ratio.

**Exercise 23.** Can an already-chosen set be picked again to increase coverage? *Answer:* no, its new gain is 0.

**Exercise 24.** In the weighted example A=10, B=C=3, what does greedy choose? *Answer:* B and C for total cost 6.

**Exercise 25.** In the weighted example A={1,2,3} cost 4, B={1,2} cost 3, C={3,4} cost 3, what is greedy/OPT? *Answer:* 7/6.

**Exercise 26.** Does the greedy ratio guarantee finding the optimum if α is close to 1? *Answer:* no; confirming optimality requires a lower bound or exact solver.

**Exercise 27.** For small-n Set Cover, roughly how many states does mask DP need? *Answer:* 2^n.

**Exercise 28.** For small m, how many options does brute force over set families check? *Answer:* 2^m.

**Exercise 29.** Do greedy Set Cover and Maximum Coverage share the same approximation factor? *Answer:* no; the latter has its own objective, constraint, and theorem.

**Exercise 30.** If a results table reports greedy=12 and another feasible solution has cost=10, is OPT necessarily 10? *Answer:* no, 10 is an upper bound on OPT; a better solution might exist.

## 16. Implementation and Evaluation Checklist

1. Identify U, each S_i, weights c_i, and check feasibility of covering all of U.
2. Distinguish Set Cover from Exact Cover, Vertex Cover, Maximum Coverage, and Set Multicover.
3. Confirm whether the goal is unweighted (fewest sets) or weighted (minimum total cost).
4. In each round, compute gain from **uncovered** elements, not initial set size.
5. Weighted greedy picks minimum **cost/gain**, skipping gain=0.
6. Specify a clear tie-breaking rule for reproducibility and testing.
7. Never pick the same set twice or leave any element of U uncovered.
8. With integer costs, compare ratios via cross multiplication wide enough to avoid overflow.
9. If U=∅, return the empty solution of cost 0 and do not compute 0/0.
10. If infeasible, return a dedicated status and do not compute an approximation ratio.
11. Record d=max |S_i| and compute H_d, avoiding confusion with H_n or ln n.
12. Evaluate **ALG/OPT** when exact OPT is known, distinguishing it from the theoretical bound H_d.
13. Never call greedy “optimal” when only a logarithmic guarantee holds.
14. When adding new costs or constraints, re-verify the approximation proof hypotheses.
15. Test with independent brute force or DP on small inputs, including empty, infeasible, and duplicate cases.
16. Analyze both the time of rescanning m sets and `BitSet` memory; optimize data structures if n,m are large.

## Conclusion

**Greedy Set Cover** solves the problem of covering all elements by repeatedly picking the set covering the most new elements (unweighted), or having the lowest **cost per new element** (weighted). It is a fast algorithm that yields a feasible solution whenever one exists, though not always the optimum.

**The H_d approximation guarantee** means greedy's total cost **never exceeds H_d times the optimum** on any valid instance, where d is the largest set size. The “charging” proof for newly covered elements explains why greedy's total cost is bounded by the sum of harmonic bounds over optimal sets.

Never equate an approximation guarantee with an empirical ratio, a probability of success, or absolute optimality. When exact solutions are required, use an appropriate exact solver/DP; when speed on large data is prioritized, use greedy together with its mathematical bound while thoroughly checking empty states, infeasibility, costs, and covered element counts.
