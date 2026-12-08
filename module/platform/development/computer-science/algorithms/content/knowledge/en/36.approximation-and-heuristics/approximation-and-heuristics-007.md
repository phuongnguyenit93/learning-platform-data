# Continuous Relaxation and Rounding Solutions

> **Topic:** Computer Science Algorithms → **Approximation and Heuristics**.  
> **Focus:** Turning a combinatorial problem with discrete variables into a **continuous relaxation** (especially LP relaxation), using fractional solutions as **upper/lower bounds**, and **rounding** them into **feasible** integer solutions evaluated by **approximation ratio**. Covers theorems/proofs, integrality gap, naive-rounding counterexamples, vertex cover 2-approx, knapsack 1/2-approx via fractional greedy, frequency-f set cover, randomized rounding, integrality of bipartite matching, floating-point solver notes, **4 standalone Java 17 programs**, oracle testing, exercises with answers, and a checklist.

## 1. Why Relax and Then Round?

A combinatorial problem often asks **whether to select an object or not**. Decision variable:

`x_i ∈ {0,1}`

carries a concrete meaning: pick or skip a vertex, edge, item, covering set, shift...

Integrality constraints make the solution space discrete. Many integer optimization problems are NP-hard in general. Dropping the integrality requirement:

`0 ≤ x_i ≤ 1`

yields a **fractional solution**: x_i=0.4 can be interpreted as a fractional weight or selection probability depending on the technique. In linear programming (LP), the feasible region becomes a **convex polytope** described by linear inequalities.

For example, to pick the fewest vertices covering all edges of a graph:

- `x_v=1` if vertex v is picked;
- for each edge (u,v), require `x_u+x_v≥1`;
- objective `min Σ_v x_v`.

In the integer program, x_v is 0 or 1. In the **LP relaxation**, x_v lies in [0,1]; the fractional solution can be cheaper than or equal to the integer one.

**Two indispensable steps:**

1. Solve (or obtain a solution of) the relaxed problem to gain **bound information** and a fractional point.
2. Design a rounding rule that **preserves constraints** and has a **proven objective loss bound**.

Simply calling `Math.round(x)` on each variable is usually **not enough**.

### 1.1. Relaxation Is Not Dropping All Constraints

A **valid** relaxation has a feasible region **containing all integer solutions** of the original problem once embedded in continuous space. Constraints may be preserved while integrality on x is dropped.

If a “relaxation” accidentally excludes valid integer solutions, conclusions about optimal bounds no longer hold.

### 1.2. A Fractional Solution Is Not Automatically Usable

A 0/1 item cannot be bought at 40% if whole units are required. A vertex in a vertex cover cannot just be “taken 0.5” in the final graph. LP is a **tool for computing bounds and guiding rounding**, not always the final answer itself.

### 1.3. Why Rounding Is Hard

A fractional solution may satisfy every inequality, yet after rounding:

- An edge goes uncovered.
- Total weight exceeds capacity.
- Two adjacent vertices are both picked in an independent set.
- Total count fails to equal a required exact quantity.
- A universe element lies in no selected set.

**Feasibility** must be re-proved, not merely checking that variables are integers.

## 2. Integer Program and LP Relaxation in Formulas

Consider a 0/1 minimization problem:

`minimize cᵀx`

subject to:

`Ax ≥ b`, `x ∈ {0,1}^n`, `c_i ≥ 0`.

LP relaxation:

`minimize cᵀx`

subject to:

`Ax ≥ b`, `0 ≤ x_i ≤ 1`.

Every feasible integer x also satisfies the LP. Therefore:

`OPT_LP ≤ OPT_IP` — **the optimal LP value is a lower bound** for integer minimization.

For maximization:

`maximize cᵀx`,

every integer solution is also an LP solution, so:

`OPT_IP ≤ OPT_LP` — **the optimal LP value is an upper bound**.

The inequality direction is critical. Never apply a minimization lower-bound rule to maximization.

### 2.1. Feasible LP Solutions vs. Optimal LP Solutions

Suppose a fractional point x^F is merely **feasible** and not known to be optimal. In minimization:

`OPT_LP ≤ cᵀx^F`.

This does **not** imply `cᵀx^F ≤ OPT_IP`.

If a rule yields:

`cost(round(x^F)) ≤ 2·cᵀx^F`,

we only have a **bound relative to that fractional point's value**. To deduce:

`cost(round(x*)) ≤ 2·OPT_IP`

x* must be an **optimal LP solution** (or x^F must carry a proven α-approx guarantee relative to the LP optimum).

This distinction is the biggest trap when proving approximation algorithms from relaxations.

### 2.2. Bounds for Maximization from a Fractional Optimum

In maximization, if we have an **upper bound U≥OPT_IP** and the algorithm produces an integer value V≥U/α with α≥1, then:

`V ≥ OPT_IP/α`.

An arbitrary feasible LP point scoring below the true U cannot be plugged into that formula to claim a guarantee.

### 2.3. Examples of Upper and Lower Bounds

If a knapsack instance has `OPT_IP=20` and LP relaxation `OPT_LP=20`, the LP gives an exact upper bound of 20. Yet a simple rounding algorithm might return only 12; the solution is still valid and ≥1/2 OPT_IP.

In vertex cover on a four-vertex cycle, `OPT_IP=2` and `OPT_LP=2`; rounding **an optimal fractional solution** can still pick all four vertices, cost 4. The LP lower bound is tight, yet the **rounding rule** returns a solution farther from optimal.

## 3. Integrality Gap Measures Relaxation Weakness

The **integrality gap** measures the gap between the integer optimum and the continuous optimum.

For minimization, when `OPT_LP>0`:

`gap = OPT_IP / OPT_LP ≥ 1`.

For maximization, when `OPT_IP>0`:

`gap = OPT_LP / OPT_IP ≥ 1`.

In literature, “the integrality gap of a relaxation” usually refers to the **supremum over all valid instances**, not the ratio of one example.

### 3.1. Vertex Cover on a Triangle

A triangle has three vertices and three edges. Assign fractional values:

`x_0=x_1=x_2=1/2`.

Every edge sums to 1 so the LP is feasible. LP objective = 3/2.

Any integer vertex cover of a triangle must pick at least 2 vertices, and 2 suffices:

`OPT_IP=2`, `OPT_LP=1.5`, `gap=4/3`.

Threshold rounding `≥1/2` selects **all three**, cost 3. The rounded solution's ratio to integer optimum is 3/2, distinct from the integrality gap 4/3.

### 3.2. Vertex Cover on a Four-Vertex Cycle

Set `x_v=1/2` at all four vertices. LP cost is 2, which is also the LP optimum. An integer cover picks two opposite vertices, cost 2. Yet selecting all `x_v≥1/2` gives cost 4.

So on this instance:

- Integrality gap = 1.
- Rounded solution / optimum ratio = 2.

**A small integrality gap does not guarantee every rounding rule is good.**

### 3.3. Single-Constraint Knapsack Has Gap Near 2

Capacity 100, two items each with `weight=51`, `value=51`. 0/1 picks at most one item ⇒ `OPT_IP=51`.

Fractional knapsack takes one whole item (51) plus 49/51 of the second (49), giving `OPT_LP=100`.

Gap `100/51≈1.96`, approaching 2 across a family of similar instances. The 1/2-approx rounding rule directly exploits the “at most one fractional item” structure of the fractional optimum.

### 3.4. Weak Relaxations Can Have Huge Gaps

Maximum independent set with edge constraints:

`max Σ_v x_v`, `x_u+x_v≤1` per edge, `0≤x_v≤1`.

On the complete graph K_n, `x_v=1/2` for all n vertices is fractionally feasible with value n/2, whereas the largest integer independent set has size 1. The gap is at least n/2.

One cannot hope for a **constant-ratio rounding rule** from this weak relaxation on all graphs without additional ideas or constraints.

### 3.5. Optimal Value Equal to 0

If `OPT_LP=0` or `OPT_IP=0`, ratios are generally undefined or require special conventions. When reporting approximation results, prefer **value inequalities** instead of dividing by 0.

## 4. Workflow for Designing Relaxation + Rounding Algorithms

A disciplined workflow:

1. **Model** the original problem with clear integer variables and constraints.
2. **Relax validly**: every integer solution embeds into a feasible continuous solution.
3. **Solve the LP to optimality** or state the near-optimality bound of the fractional point obtained.
4. **Inspect the fractional structure**: threshold, ratio order, support, dual prices, half-integral vertices, probabilities.
5. **Define the rounding rule** yielding integer variables/objects.
6. **Prove feasibility** of the integer solution, including boundary cases.
7. **Prove objective loss** relative to the input LP value.
8. **Connect to OPT_IP with the right bound direction**: min uses LP lower bound, max uses LP upper bound.
9. **Verify the implementation** with exact oracles on small inputs and proof invariants.
10. **Report limitations**: clearly disclose if the LP input is only near-optimal, affected by numerical tolerance, or relies on special assumptions.

### 4.1. Proof Form for Minimization

To get α-approx with α≥1:

`cost(rounded) ≤ α·OPT_LP ≤ α·OPT_IP`.

The first inequality is **rounding's job**. The second is the **relaxation bound**.

### 4.2. Proof Form for Maximization

To get α-approx:

`value(rounded) ≥ OPT_LP/α ≥ OPT_IP/α`.

Note the greater-than sign: the rounded integer solution must capture at least a 1/α fraction of the **LP upper bound**. Harder problems may require tightening/strengthening the LP for a strong enough bound.

### 4.3. When the LP Is Solved Approximately

In minimization, if the fractional point satisfies `cᵀx^F ≤ β·OPT_LP`, and rounding guarantees:

`cost(rounded) ≤ α·cᵀx^F`

then:

`cost(rounded) ≤ αβ·OPT_IP`.

This requires β≥1 and ensuring x^F is genuinely **feasible**, not merely having small solver residuals.

In maximization, a suboptimal fractional point may fail to give an **upper bound** on the integer optimum. One must use a certified dual/LP-optimum bound or another valid upper bound.

## 5. Why Variable-by-Variable Rounding at 0.5 Can Fail

**Naive rule:**

`y_i = 1 if x_i≥0.5; else y_i=0`.

It is blind to constraints.

### 5.1. Sum / Cardinality Constraints

LP:

`x_1+x_2 ≤ 1`, `x_i∈[0,1]`.

The point `(0.5,0.5)` is feasible, yet rounding up gives `(1,1)` summing to 2>1 ⇒ **infeasible**.

Using strict `x_i>0.5` gives `(0,0)`: feasible, yet can lose the entire maximization objective in other examples.

### 5.2. Independent Set

On a triangle, `x_0=x_1=x_2=0.5` satisfies the edge LP constraints `x_u+x_v≤1`. Rounding up picks all three vertices ⇒ **not an independent set**.

Keeping one vertex via a greedy repair step restores feasibility, yet **does not automatically provide an approximation ratio** on general graphs.

### 5.3. Knapsack

If fractional total weight sits right at capacity, rounding multiple items up can exceed capacity. Conversely, rounding all items with x<0.5 down can lose most of the profit.

### 5.4. Exact Equality Constraints

The constraint `Σ_i x_i = k` is broken by rounding each variable independently. Assignment, matching, or scheduling problems often require **dependent rounding** or exploiting integrality of the polytope.

**Conclusion:** No universal 0.5 rounding rule works for all IPs. Rounding must follow **inequality directions and constraint structure**.

## 6. Vertex Cover: LP and Threshold-1/2 Rounding

Given an undirected graph G=(V,E), find vertex set C such that **every edge has at least one endpoint in C**, minimizing |C|.

### 6.1. 0/1 Formulation

`minimize Σ_(v∈V) x_v`

subject to:

`x_u+x_v≥1` for all edges (u,v)∈E,

`x_v∈{0,1}`.

The LP relaxation replaces integrality with `0≤x_v≤1`.

### 6.2. Threshold Rule

Given a **feasible** fractional LP solution x. Pick:

`C={v | x_v≥1/2}`.

**Feasibility proof:**

For every edge (u,v), suppose neither endpoint is picked; then x_u<1/2 and x_v<1/2 ⇒ `x_u+x_v<1`, contradicting the LP constraint. Thus at least one endpoint is selected.

**Cost bound:**

For every v:

`1[v∈C] ≤ 2x_v`.

Summing:

`|C|≤2Σ_v x_v`.

If x is an **optimal LP solution**:

`|C| ≤ 2 OPT_LP ≤ 2 OPT_IP`.

Hence this is a **2-approximation** algorithm for unweighted vertex cover.

### 6.3. Weighted Vertex Cover

If each vertex v has cost `w_v≥0`, objective:

`min Σ_v w_v x_v`.

With the same threshold:

`cost(C)=Σ_{v∈C}w_v ≤ 2 Σ_v w_v x_v`.

When x is LP-optimal, this yields a 2-approx for weighted vertex cover. **Nonnegative** w_v is essential when multiplying the inequality.

### 6.4. Half-Integral LP Solutions

The standard vertex cover LP polytope has **half-integral extreme points**: there always exists an optimal extreme-point solution with:

`x_v∈{0,1/2,1}`.

Hence the demo uses **integer numerators z_v=2x_v∈{0,1,2}**, checking:

`z_u+z_v≥2`.

Rounding by `z_v≥1` avoids any floating-point ambiguity at the 0.5 threshold. In general LP implementations, x can be any real values, yet the threshold proof still holds whenever the LP point is genuinely feasible.

### 6.5. Two Examples

**Triangle:** z=(1,1,1); LP=1.5; threshold picks 3; integer optimum=2; both feasibility and `cost≤2 LP` hold.

**Four-vertex cycle:** z=(1,1,1,1); LP=2; threshold picks 4; integer optimum=2; output/optimum ratio hits 2 even though the LP gap is 1.

Do not misinterpret “factor 2” as “always picks twice as many”. It is a **worst-case bound**.

## 7. Java 17 — Vertex Cover LP Rounding and Bound Verification

Save as **VertexCoverLpRoundingDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class VertexCoverLpRoundingDemo {
    // "twiceX[v]" is 2*x[v], hence one of 0, 1, 2.
    record Answer(int[] selected, double lpCost, int roundedCost) {}

    static Answer round(int n, int[][] edges, int[] twiceX) {
        if (n < 0 || edges == null || twiceX == null
                || twiceX.length != n) {
            throw new IllegalArgumentException("Invalid input shape");
        }
        for (int z : twiceX) {
            if (z < 0 || z > 2) {
                throw new IllegalArgumentException("Not half-integral");
            }
        }

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2
                    || edge[0] < 0 || edge[1] < 0
                    || edge[0] >= n || edge[1] >= n
                    || edge[0] == edge[1]) {
                throw new IllegalArgumentException("Invalid simple edge");
            }
            if (twiceX[edge[0]] + twiceX[edge[1]] < 2) {
                throw new IllegalArgumentException("Infeasible LP point");
            }
        }

        List<Integer> selected = new ArrayList<>();
        int twiceObjective = 0;
        for (int v = 0; v < n; v++) {
            twiceObjective += twiceX[v];
            if (twiceX[v] >= 1) selected.add(v);
        }
        int[] ids = selected.stream().mapToInt(Integer::intValue).toArray();
        return new Answer(ids, twiceObjective / 2.0, ids.length);
    }

    static boolean isCover(int n, int[][] edges, int[] ids) {
        boolean[] picked = new boolean[n];
        for (int v : ids) {
            if (v < 0 || v >= n || picked[v]) return false;
            picked[v] = true;
        }
        for (int[] edge : edges) {
            if (!picked[edge[0]] && !picked[edge[1]]) return false;
        }
        return true;
    }

    // Exponential oracle for tiny graphs only; not the approximation.
    static int exactOptimum(int n, int[][] edges) {
        if (n > 20) throw new IllegalArgumentException("Oracle too large");
        int optimum = n + 1;
        for (int mask = 0; mask < (1 << n); mask++) {
            int cost = Integer.bitCount(mask);
            if (cost >= optimum) continue;
            boolean ok = true;
            for (int[] edge : edges) {
                if ((mask & (1 << edge[0])) == 0
                        && (mask & (1 << edge[1])) == 0) {
                    ok = false;
                    break;
                }
            }
            if (ok) optimum = cost;
        }
        return optimum;
    }

    public static void main(String[] args) {
        int[][] triangle = {{0, 1}, {1, 2}, {0, 2}};
        Answer t = round(3, triangle, new int[] {1, 1, 1});
        System.out.printf(Locale.ROOT,
                "triangle LP cost=%.1f%n", t.lpCost());
        System.out.println("triangle rounded cost=" + t.roundedCost());
        System.out.println("triangle cover valid="
                + isCover(3, triangle, t.selected()));
        System.out.println("triangle optimum="
                + exactOptimum(3, triangle));

        int[][] cycle = {{0, 1}, {1, 2}, {2, 3}, {3, 0}};
        Answer c = round(4, cycle, new int[] {1, 1, 1, 1});
        System.out.printf(Locale.ROOT,
                "cycle LP cost=%.1f%n", c.lpCost());
        System.out.println("cycle rounded cost=" + c.roundedCost());
        System.out.println("cycle optimum=" + exactOptimum(4, cycle));
        System.out.println("cycle cost <= 2 * LP: "
                + (c.roundedCost() <= 2.0 * c.lpCost()));

        boolean invalidRejected = false;
        try {
            round(3, triangle, new int[] {0, 0, 0});
        } catch (IllegalArgumentException ex) {
            invalidRejected = true;
        }
        System.out.println("infeasible fractional rejected="
                + invalidRejected);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 VertexCoverLpRoundingDemo.java
java VertexCoverLpRoundingDemo
```

Expected stdout:

```text
triangle LP cost=1.5
triangle rounded cost=3
triangle cover valid=true
triangle optimum=2
cycle LP cost=2.0
cycle rounded cost=4
cycle optimum=2
cycle cost <= 2 * LP: true
infeasible fractional rejected=true
```

### 7.1. Demo Limitations

The demo input is a **given** half-integral LP point; the program **does not solve the LP itself**. In both examples, LP optimality can be verified by hand: on the triangle, summing the three edge inequalities gives `2Σx≥3`; on the four-vertex cycle, summing two opposite edges gives `Σx≥2`.

Because these points are LP-optimal, the factor-2 guarantee holds against the **integer optimum**. If a user passes a feasible but very expensive LP point, the same code only guarantees `cost≤2*(given LP value)`, **not automatically a 2-approx relative to OPT_IP**.

### 7.2. Why Is `exactOptimum` Not Part of the Approximation Algorithm?

The n≤20 brute-force function is solely for **testing**. The main approximation routine only scans edges to validate and then rounds; it never checks 2^n subsets. Mixing the oracle into the algorithm would invalidate polynomial time analysis.

## 8. 0/1 Knapsack: Fractional Relaxation for an Upper Bound

0/1 knapsack problem:

- n items with weights `w_i>0`, profits `v_i≥0`.
- Capacity C≥0.
- Decisions x_i∈{0,1}.
- Maximize `Σ v_i x_i` subject to `Σ w_i x_i≤C`.

The LP relaxation replaces integrality with:

`0≤x_i≤1`.

### 8.1. Solving the Fractional LP by v/w Ratio

With positive weights, sort items by profit density:

`d_i=v_i/w_i`

descending. In a fractional optimal solution, we take:

1. A prefix of **whole items x_i=1**.
2. Possibly one next **fractional item 0<x_j<1**.
3. Zero for all subsequent items.

This is the exact greedy algorithm for **fractional knapsack** (single-constraint case), unlike general 0/1 knapsack.

**Intuitive exchange proof:** if a lower-density item is partially taken while a higher-density item is not yet fully taken, shifting a small amount of weight to the higher-density item cannot decrease total profit. Repeating this exchange yields a prefix structure with at most one fractional item.

### 8.2. Removing Overweight Items Before Relaxation

If `w_i>C`, that item **cannot** be picked in 0/1 knapsack. Fix x_i=0 and drop it before solving the fractional relaxation. This is a valid constraint for **every integer solution**.

Allowing an overweight item into the LP and taking a fraction of it could make the original LP's fractional bound **too loose**, breaking the prefix-vs-best-single proof.

All remaining items satisfy `w_i≤C`, so **each item individually** is a feasible integer solution.

### 8.3. Naming the Quantities

In density-sorted order, let:

- P = total profit of items taken **whole in the prefix**;
- j = first item that cannot fit whole when scanning the prefix;
- α∈(0,1) = fraction of item j taken;
- B = value of the **best single item** among items with `w_i≤C`.

When a fractional item exists:

`OPT_LP = P + α v_j ≤ P + v_j ≤ P + B`.

Consider two feasible integer candidates:

1. **Prefix** of profit P.
2. **Best-single** of profit B.

Pick:

`ALG=max(P,B)`.

Then:

`ALG ≥ (P+B)/2 ≥ OPT_LP/2 ≥ OPT_IP/2`.

If all items fit, P=OPT_LP=OPT_IP and the algorithm returns the optimum. If no item fits, the empty solution has profit 0 and the 1/2 inequality is trivial without dividing by OPT=0.

### 8.4. Complexity

Sorting by density: O(n log n) comparisons. One scan: O(n). Space O(n) for item list and ordering if witness IDs are kept.

For bounded `int` `weight`/`value>0` in Java, compare densities by `long` cross multiplication:

`v_a/w_a > v_b/w_b <=> v_a*w_b > v_b*w_a`.

Avoid `Double.compare(v_a/(double)w_a,...)` to prevent false ties from rounding. For arbitrary large integers, cross multiplication must use `BigInteger`.

### 8.5. When Pure 0/1 Greedy Goes Wrong

Example C=10:

- Item 0: w=6, v=12.
- Item 1: w=6, v=12.
- Item 2: w=4, v=8.

All three have density 2. By ID order, prefix takes item 0 and hits item 1 which doesn't fit. Prefix P=12, best single B=12, algorithm returns 12.

Yet the integer optimum picks item 0 and item 2, total weight 10, value 20. The algorithm achieves 12/20=0.6, still meeting the ≥1/2 guarantee. A heuristic that **keeps scanning subsequent items** can improve this instance, yet requires its own proof if claiming a guarantee for that variant.

### 8.6. Example Where Best-Single Is Essential

C=10, item A has w=2, v=2 (density 1), item B has w=10, v=9 (density 0.9). Fractional prefix greedy takes item A and then 8/10 of item B:

`OPT_LP=2+0.8·9=9.2`.

Integer prefix is P=2, while best-single is B=9 ⇒ output 9, the exact integer optimum. Returning prefix alone on a similar example can perform arbitrarily poorly.

## 9. Java 17 — Fractional Knapsack + 1/2 Rounding

Save as **KnapsackFractionalRoundingDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class KnapsackFractionalRoundingDemo {
    record Item(int id, int weight, int value) {}
    record Answer(double fractionalUpper, long prefix, long bestSingle,
                  long rounded, int[] selected) {}

    static Answer solve(int capacity, int[] weights, int[] values) {
        if (capacity < 0 || weights == null || values == null
                || weights.length != values.length) {
            throw new IllegalArgumentException("Invalid knapsack");
        }

        List<Item> eligible = new ArrayList<>();
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                        "Require positive weight, nonnegative value");
            }
            if (weights[i] <= capacity) {
                eligible.add(new Item(i, weights[i], values[i]));
            }
        }

        int bestIndex = -1;
        long bestValue = 0;
        for (Item item : eligible) {
            if (item.value() > bestValue) {
                bestValue = item.value();
                bestIndex = item.id();
            }
        }

        // Compare densities by exact cross multiplication of int inputs.
        eligible.sort((a, b) -> {
            long left = (long) b.value() * a.weight();
            long right = (long) a.value() * b.weight();
            int cmp = Long.compare(left, right);
            return cmp != 0 ? cmp : Integer.compare(a.id(), b.id());
        });

        long remaining = capacity;
        long prefixValue = 0;
        double fractionalUpper = 0;
        List<Integer> prefixIds = new ArrayList<>();

        for (Item item : eligible) {
            if (item.weight() <= remaining) {
                remaining -= item.weight();
                prefixValue += item.value();
                fractionalUpper += item.value();
                prefixIds.add(item.id());
            } else {
                // Fractional LP takes this fraction of the next item.
                fractionalUpper += (double) remaining
                        * item.value() / item.weight();
                break;
            }
        }

        if (prefixValue >= bestValue) {
            return new Answer(fractionalUpper, prefixValue,
                    bestValue, prefixValue,
                    prefixIds.stream().mapToInt(Integer::intValue).toArray());
        }
        return new Answer(fractionalUpper, prefixValue, bestValue,
                bestValue, new int[] {bestIndex});
    }

    static boolean feasible(int capacity, int[] weights, int[] selected) {
        long total = 0;
        boolean[] seen = new boolean[weights.length];
        for (int id : selected) {
            if (id < 0 || id >= weights.length || seen[id]) return false;
            seen[id] = true;
            total += weights[id];
        }
        return total <= capacity;
    }

    // Independent exponential oracle, for small test arrays only.
    static long exactOptimum(int capacity, int[] weights, int[] values) {
        int n = weights.length;
        if (n > 22) throw new IllegalArgumentException("Oracle too large");
        long best = 0;
        for (int mask = 0; mask < (1 << n); mask++) {
            long weight = 0, profit = 0;
            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    weight += weights[i];
                    profit += values[i];
                }
            }
            if (weight <= capacity && profit > best) best = profit;
        }
        return best;
    }

    public static void main(String[] args) {
        int[] weightA = {6, 6, 4};
        int[] valueA = {12, 12, 8};
        Answer a = solve(10, weightA, valueA);
        long optA = exactOptimum(10, weightA, valueA);
        System.out.printf(Locale.ROOT,
                "A fractional LP=%.2f%n", a.fractionalUpper());
        System.out.println("A prefix=" + a.prefix());
        System.out.println("A best single=" + a.bestSingle());
        System.out.println("A rounded=" + a.rounded());
        System.out.println("A exact optimum=" + optA);
        System.out.println("A feasible="
                + feasible(10, weightA, a.selected()));
        System.out.println("A at least half optimum="
                + (2 * a.rounded() >= optA));

        int[] weightB = {2, 10};
        int[] valueB = {2, 9};
        Answer b = solve(10, weightB, valueB);
        System.out.printf(Locale.ROOT,
                "B fractional LP=%.2f%n", b.fractionalUpper());
        System.out.println("B selected=" + Arrays.toString(b.selected()));
        System.out.println("B rounded=" + b.rounded());

        Answer overweight = solve(10, new int[] {11, 4},
                                   new int[] {100, 5});
        System.out.println("overweight ignored="
                + (overweight.rounded() == 5));
        Answer empty = solve(0, new int[] {1}, new int[] {10});
        System.out.println("zero capacity=" + empty.rounded());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 KnapsackFractionalRoundingDemo.java
java KnapsackFractionalRoundingDemo
```

Expected stdout:

```text
A fractional LP=20.00
A prefix=12
A best single=12
A rounded=12
A exact optimum=20
A feasible=true
A at least half optimum=true
B fractional LP=9.20
B selected=[1]
B rounded=9
overweight ignored=true
zero capacity=0
```

### 9.1. Demo Assumptions

- Weights are **positive** `int`s, values are **nonnegative** `int`s, capacity is a nonnegative `int`.
- Each item is picked 0 or 1 time.
- Items exceeding capacity are removed from both 0/1 and the LP of the **strengthened instance** since they cannot appear in any integer solution.
- Accumulated prefix values use `long`. With Java `int`-length arrays and nonnegative `int` values, the maximum sum is at most about 4.61×10^18, under `Long.MAX_VALUE`; density comparisons also safely use `int×int` products in `long`.
- The brute-force oracle runs only for n≤22; do not include it in the approximation algorithm's complexity.

If `weight=0` items are allowed, positive-value zero-weight items must be handled as a separate class always selected; never divide by zero in density. If values can be negative, optimal solutions might skip them, requiring explicit exclusion rules or re-modeling.

### 9.2. What Is Guaranteed vs. Not Guaranteed?

Guaranteed: a **feasible** integer solution with value ≥1/2 of the integer optimum under the stated assumptions.

Not guaranteed: exact optimality; that an arbitrary `Math.round` on a fractional vector carries any guarantee; or that this prefix rule works for multi-constraint problems. In multidimensional knapsack, the single-fractional-item structure may disappear, requiring different algorithms.

## 10. Set Cover: Frequency-f LP Rounding

Given a universe U of m elements and sets S_0,...,S_(s−1) covering U. Pick the fewest sets so that **every element belongs to at least one selected set**.

### 10.1. 0/1 Program and LP

Variable x_j=1 if set S_j is selected.

`minimize Σ_j x_j`

subject to:

`Σ_(j: e∈S_j) x_j ≥ 1` for every e∈U,

`x_j∈{0,1}`.

LP relaxation: `0≤x_j≤1`.

Nonnegative weights w_j and objective `Σ w_j x_j` can also be added; the same proof below still holds.

### 10.2. Frequency f

Let:

`f=max_(e∈U) |{j : e∈S_j}|`.

That is, **each element appears in at most f sets**. For a feasible instance with a nonempty universe, f≥1.

### 10.3. Threshold Rule 1/f

Pick all sets:

`C={j : x_j≥1/f}`.

**Covering proof:** Fix any e. At most f sets contain e. Because the sum of x_j over those sets is ≥1, if all x_j<1/f then the sum would be < f·(1/f)=1, a contradiction. Hence at least one selected set contains e.

**Cost bound:** For each j:

`1[j∈C] ≤ f x_j`.

If w_j≥0:

`Σ_(j∈C) w_j ≤ f Σ_j w_j x_j`.

If x is **LP-optimal**:

`cost(C) ≤ f OPT_LP ≤ f OPT_IP`.

This is an **f-approximation** (when f≥1) for set cover with frequency bound f. If f is nearly as large as s, the guarantee is weak; that reflects the input structure.

### 10.4. Three-Set Example

U={A,B,C}:

- S0={A,B}
- S1={B,C}
- S2={A,C}

Each element appears in **two** sets so f=2. LP point:

`x0=x1=x2=1/2`

covers every element with sum 1. LP cost = 1.5. Summing the three covering constraints gives `2Σ_j x_j≥3`, so this solution is also **LP-optimal**.

Threshold `≥1/2` selects all three sets, cost 3; integer optimum picks two sets, cost 2. The algorithm satisfies `cost≤2 OPT_IP`.

### 10.5. Frequency-0 Edge Case

If U contains an element lying in **no set**, set cover is **infeasible**; the LP is infeasible too. Never “round” and pretend everything is covered.

If U is **empty**, the empty selection of cost 0 is optimal; adopt convention f=0 and return an empty list of selected sets instead of dividing by 0 in the threshold.

## 11. Java 17 — Exact Finite-Rational Set Cover LP Rounding

To avoid floating-point threshold comparisons in the example, represent each x_j as:

`x_j = numerator[j] / denominator`

with positive integer denominator. The verifier checks feasibility by integer addition:

`Σ numerator[j]≥denominator` for each element.

Threshold `x_j≥1/f` is equivalent to:

`f·numerator[j]≥denominator`.

Save as **FrequencySetCoverRoundingDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class FrequencySetCoverRoundingDemo {
    record Answer(int frequency, double lpCost, int[] selected,
                  int roundedCost, boolean covered) {}

    static Answer round(boolean[][] sets, int universeSize,
                        int[] numerator, int denominator) {
        if (sets == null || numerator == null || universeSize < 0
                || denominator <= 0 || numerator.length != sets.length) {
            throw new IllegalArgumentException("Invalid input");
        }
        int[] frequency = new int[universeSize];
        long[] coverage = new long[universeSize];
        long totalNumerator = 0;

        for (int s = 0; s < sets.length; s++) {
            if (sets[s] == null || sets[s].length != universeSize
                    || numerator[s] < 0 || numerator[s] > denominator) {
                throw new IllegalArgumentException("Invalid set or x");
            }
            totalNumerator += numerator[s];
            for (int e = 0; e < universeSize; e++) {
                if (sets[s][e]) {
                    frequency[e]++;
                    coverage[e] += numerator[s];
                }
            }
        }
        for (int e = 0; e < universeSize; e++) {
            if (coverage[e] < denominator) {
                throw new IllegalArgumentException("Infeasible LP point");
            }
        }

        int f = Arrays.stream(frequency).max().orElse(0);
        List<Integer> chosen = new ArrayList<>();
        for (int s = 0; s < sets.length; s++) {
            if ((long) f * numerator[s] >= denominator) {
                chosen.add(s);
            }
        }

        int[] ids = chosen.stream().mapToInt(Integer::intValue).toArray();
        boolean[] covered = new boolean[universeSize];
        for (int id : ids) {
            for (int e = 0; e < universeSize; e++) {
                if (sets[id][e]) covered[e] = true;
            }
        }
        boolean allCovered = true;
        for (boolean value : covered) {
            if (!value) allCovered = false;
        }

        return new Answer(f, (double) totalNumerator / denominator,
                          ids, ids.length, allCovered);
    }

    // Tiny-instance exhaustive test oracle only.
    static int exactOptimum(boolean[][] sets, int universeSize) {
        int n = sets.length;
        if (n > 20) throw new IllegalArgumentException("Oracle too large");
        int best = Integer.MAX_VALUE;
        for (int mask = 0; mask < (1 << n); mask++) {
            int cost = Integer.bitCount(mask);
            if (cost >= best) continue;
            boolean valid = true;
            for (int e = 0; e < universeSize && valid; e++) {
                boolean found = false;
                for (int s = 0; s < n; s++) {
                    if ((mask & (1 << s)) != 0 && sets[s][e]) {
                        found = true;
                        break;
                    }
                }
                valid = found;
            }
            if (valid) best = cost;
        }
        return best;
    }

    public static void main(String[] args) {
        boolean[][] sets = {
                {true,  true,  false},
                {false, true,  true},
                {true,  false, true}
        };

        Answer r = round(sets, 3, new int[] {1, 1, 1}, 2);
        System.out.println("frequency f=" + r.frequency());
        System.out.printf(Locale.ROOT,
                "LP objective=%.2f%n", r.lpCost());
        System.out.println("selected="
                + Arrays.toString(r.selected()));
        System.out.println("rounded cost=" + r.roundedCost());
        System.out.println("all covered=" + r.covered());
        System.out.println("cost <= f * LP="
                + (r.roundedCost() <= r.frequency() * r.lpCost()));
        System.out.println("integral optimum="
                + exactOptimum(sets, 3));

        boolean invalidRejected = false;
        try {
            round(sets, 3, new int[] {0, 0, 0}, 2);
        } catch (IllegalArgumentException ex) {
            invalidRejected = true;
        }
        System.out.println("infeasible LP rejected="
                + invalidRejected);

        Answer empty = round(new boolean[0][0], 0,
                              new int[0], 1);
        System.out.println("empty universe cost="
                + empty.roundedCost());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 FrequencySetCoverRoundingDemo.java
java FrequencySetCoverRoundingDemo
```

Expected stdout:

```text
frequency f=2
LP objective=1.50
selected=[0, 1, 2]
rounded cost=3
all covered=true
cost <= f * LP=true
integral optimum=2
infeasible LP rejected=true
empty universe cost=0
```

### 11.1. Meaning of the Certificate in This Example

Because fractional values are encoded with integer numerators, feasibility and threshold checks are **exact** within the demo's representation. With an LP solver returning `double`, checking `sum≥1−EPS` can accept a point that is **not genuinely feasible**. Rounding might then leave elements uncovered, so after rounding one must still check **every element is covered** while assessing the impact of numerical tolerance on the cost proof.

### 11.2. Cost and Limitations

The `boolean[s][m]` representation makes validation/rounding take O(sm) word operations, and selecting/verifying coverage also O(sm) worst-case. The O(2^s sm) oracle is only for small s. The program does not solve the LP itself—it takes an **already given fractional point**, and the guarantee relative to OPT applies only if that point is LP-optimal (or has a proven near-optimality bound).

For arbitrarily large integers, replace `int`/`long` with `BigInteger` to avoid overflow in coverage sums and `f·numerator` products; in the demo, Java array bounds and `int` inputs ensure products/sums stay within `long` whenever the runtime can allocate the arrays.

## 12. Java 17 — Naive Rounding Counterexamples

To see **why `Math.round` cannot replace a proof**, we take two fractionally feasible points where threshold 0.5 breaks **packing** constraints.

Save as **RoundingPitfallsDemo.java**:

```java
public class RoundingPitfallsDemo {
    static boolean independent(int[][] edges, boolean[] picked) {
        for (int[] edge : edges) {
            if (picked[edge[0]] && picked[edge[1]]) {
                return false;
            }
        }
        return true;
    }

    static int count(boolean[] picked) {
        int result = 0;
        for (boolean value : picked) {
            if (value) result++;
        }
        return result;
    }

    public static void main(String[] args) {
        // Triangle stable-set LP has x=(1/2,1/2,1/2):
        // For every edge (u,v), x_u + x_v <= 1.
        int[][] edges = {{0, 1}, {1, 2}, {0, 2}};
        int[] twiceX = {1, 1, 1};
        boolean fractionalFeasible = true;
        for (int[] edge : edges) {
            if (twiceX[edge[0]] + twiceX[edge[1]] > 2) {
                fractionalFeasible = false;
            }
        }

        boolean[] naive = new boolean[3];
        for (int v = 0; v < 3; v++) {
            naive[v] = twiceX[v] >= 1;
        }

        // A simple greedy repair yields feasibility, not a general ratio.
        boolean[] repaired = new boolean[3];
        for (int v = 0; v < 3; v++) {
            if (!naive[v]) continue;
            repaired[v] = true;
            if (!independent(edges, repaired)) {
                repaired[v] = false;
            }
        }

        System.out.println("triangle fractional feasible="
                + fractionalFeasible);
        System.out.println("naive independent feasible="
                + independent(edges, naive));
        System.out.println("naive selected vertices=" + count(naive));
        System.out.println("greedy repair feasible="
                + independent(edges, repaired));
        System.out.println("greedy repair size=" + count(repaired));

        // x1 + x2 <= 1, x1=x2=1/2.
        int[] half = {1, 1};
        int denominator = 2;
        int fractionalSum = half[0] + half[1];
        int roundedSum = (half[0] >= 1 ? 1 : 0)
                       + (half[1] >= 1 ? 1 : 0);

        System.out.println("cardinality fractional feasible="
                + (fractionalSum <= denominator));
        System.out.println("cardinality rounded sum=" + roundedSum);
        System.out.println("cardinality rounded feasible="
                + (roundedSum <= 1));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 RoundingPitfallsDemo.java
java RoundingPitfallsDemo
```

Expected stdout:

```text
triangle fractional feasible=true
naive independent feasible=false
naive selected vertices=3
greedy repair feasible=true
greedy repair size=1
cardinality fractional feasible=true
cardinality rounded sum=2
cardinality rounded feasible=false
```

**Meaning:** For vertex cover, threshold `≥1/2` works because constraints have direction **≥1**. For independent set and packing/cardinality with direction **≤1**, the same threshold can produce **infeasible** solutions. Greedy repair restores feasibility, yet does not automatically yield an approximation ratio across all graphs.

## 13. Randomized Rounding: Using Probability Instead of a Fixed Threshold

Many problems have LP solutions x_i∈[0,1] without a simple deterministic threshold rule. One technique is **randomized rounding**: choose integer variables X_i∈{0,1} with:

`Pr[X_i=1]=x_i`

or an adjusted probability, typically independently in the basic version.

### 13.1. Preserving Expectation

If X_i ~ Bernoulli(x_i), then:

`E[X_i]=x_i`.

For a linear objective `Σ c_i X_i`:

`E[Σ c_i X_i]=Σ c_i x_i`.

However, **matching the LP objective in expectation does not guarantee that a single rounded sample is feasible**. For example, packing `X_1+X_2≤1` with x=(0.5,0.5) rounded independently picks both with probability 1/4, violating the constraint.

### 13.2. Set Cover and Probability Amplification

Suppose the set cover LP is feasible on a universe of m≥1 elements. Select each set j independently with:

`p_j=min(1, c x_j)`,

where `c>0` is an amplification factor.

For element e, if any set containing e has p_j=1, then e is certainly covered. If all p_j<1 among sets containing e:

`Pr[e is uncovered] = ∏_(j:e∈S_j) (1−p_j)`.

Using `1−t≤exp(−t)`:

`Pr[e is uncovered] ≤ exp(−Σ p_j)`.

When no p_j was capped at 1, `Σp_j=cΣx_j≥c` by the LP constraint. Hence:

`Pr[e is uncovered]≤e^(−c)`.

### 13.3. Union Bound Across the Universe

By the union bound:

`Pr[some e is uncovered] ≤ Σ_e Pr[e is uncovered] ≤ m e^(−c)`.

Choosing:

`c=ln(m/δ)` with 0<δ<1,

gives:

`Pr[not all covered]≤δ`.

Simultaneously, for nonnegative set costs w_j:

`E[cost]=Σ w_j p_j ≤ c Σ w_j x_j = c·LP_cost`.

**Careful:** “covers all with probability ≥1−δ” and “expected cost ≤c LP” **do not mean every run satisfies both**.

### 13.4. Obtaining a Single-Run Guarantee via Markov's Inequality

For t>1, by Markov's inequality:

`Pr[cost > t c LP_cost] ≤ 1/t`.

Combining with the union bound:

`Pr[all covered and cost ≤ t c LP_cost] ≥ 1−δ−1/t`.

For instance, δ=0.1, t=2 ⇒ probability **at least 0.4** that a single rounding both covers all elements and has cost ≤`2 ln(10m) LP_cost`, under the assumptions.

If x is LP-optimal, cost in that successful run is ≤`2 ln(10m) OPT_IP`. One can retry and **verify the output**, without treating a failed random trial as valid; bounds on expected number of retries follow from the proven success probability.

### 13.5. Repairing Missed Elements

A set cover variant rounds randomly and then **repairs** uncovered elements. The repair cost must be included in the expected cost / quality analysis; never omit repair costs and still claim the initial bound.

### 13.6. Packing Constraints

For constraints `≤capacity`, independent random selection can exceed the limit. One can scale down p_i, apply Chernoff/Hoeffding tail bounds followed by repair/alteration, or use **dependent rounding** to preserve total count almost surely. Each guarantee must be proved for the specific problem.

## 14. Dependent Rounding and Polytope Structure

### 14.1. Why Dependence Is Needed

If a constraint requires exactly k objects:

`Σ_i X_i=k`,

picking X_i independently can give a sum different from k. **Dependent rounding** correlates variables to preserve sums or resource limits while maintaining marginal expectations `E[X_i]` and concentration properties.

A common idea moves two fractional variables along:

`(x_i,x_j) → (x_i+ε,x_j−ε)`

preserving their sum and pushing at least one variable to 0 or 1. Choosing direction randomly with balanced probabilities preserves expectation. Other constraints must still be checked; this cannot be applied arbitrarily to any polytope.

### 14.2. Pipage / Swap Rounding

Techniques like **pipage rounding** or **swap rounding** appear in problems with matroid or submodular structure. They are not drop-in library replacements for `Math.round` on arbitrary problems.

Quality depends on objective properties, such as linearity or submodularity, and valid moves inside the continuous feasible set.

### 14.3. Flows and Path Decomposition

In network flows with integer capacities, integral optimal flows can be found via appropriate algorithms. If an LP yields a fractional flow, rounding each edge independently can **break flow conservation at vertices**. Decomposition or structure-preserving rounding procedures are required.

## 15. When Does an LP Relaxation Already Have Integer Solutions?

Not every problem has an integrality gap >1.

### 15.1. Total Unimodularity

A matrix whose every square submatrix has determinant in `{-1,0,1}` is called **totally unimodular** (TU). With an appropriate inequality system, integer right-hand side vector, and integer bounds, TU guarantees **all extreme points of the polytope are integral**.

When a finite linear optimum is attained at an extreme point, an **integral** optimal LP solution can be found with zero rounding loss.

### 15.2. Bipartite Matching

Standard matching LP on a bipartite graph:

`maximize Σ_(e∈E) w_e x_e`,

subject to:

`Σ_(e incident to v) x_e ≤ 1` for each vertex v,

`x_e ≥ 0`.

On **bipartite graphs**, this matching polytope has integral vertices; an integral LP optimum can be selected. Polynomial-time combinatorial matching algorithms also exist.

On **non-bipartite graphs**, degree constraints alone do not describe the matching convex hull. For example, a triangle with `x_e=1/2` on all three edges satisfies all degree constraints with objective 1.5, yet the largest integer matching has only 1 edge. *Odd-set inequalities* are needed to describe the general matching polytope.

### 15.3. An LP Solver Can Return a Fractional Optimum Even When an Integral Optimum Exists

When multiple optimal solutions exist, a convex combination of two integral optimal solutions is also **a fractional optimal solution**. An integral polytope guarantees **an integral optimal extreme point exists**—not that every optimal point returned by a solver is integral.

Thus one must obtain an extreme-point (basic) solution, use a combinatorial algorithm, or run a decomposition procedure, rather than asserting “any LP vector is integral”.

## 16. Practical LP Solving and Numerical Considerations

### 16.1. LP Is Polynomial-Time, Yet Not Every LP Algorithm Is Polynomial-Time

With binary-encoded rational coefficients, LP has algorithms polynomial in bit-length (e.g., ellipsoid/interior-point methods under technical conditions). Simplex is highly effective in practice, yet **standard pivot rules lack a polynomial worst-case guarantee**.

LP *solving time* is part of the overall algorithm complexity, alongside rounding time.

### 16.2. Solver Tolerances Are Not Mathematical Certificates

LP solvers typically use `double` and permit small constraint violations:

`Ax ≥ b−EPS`.

If a vertex cover edge actually has:

`x_u=0.499999999`, `x_v=0.499999999`,

both may round down under threshold `≥0.5`, leaving the edge **uncovered**. A nearly-feasible point does not satisfy the proof hypotheses.

Therefore:

- Check LP point feasibility with an appropriate tolerance.
- Round in a way that guarantees feasibility numerically (possibly with analyzed repair).
- Post-verify the **actual integer solution** using discrete checks.
- State explicitly when the ratio bound must be adjusted for solver tolerance.

### 16.3. Computing Objectives Safely

Large weights/values can overflow `int`/`long` when summed. If parameters can be arbitrarily large integers, use `BigInteger` or multi-precision arithmetic. When comparing knapsack densities v/w, use **cross multiplication** to avoid floating-point ordering mistakes whenever types allow.

### 16.4. Solver Output Alone Does Not Prove x Is LP-Optimal

A fractional vector satisfying constraints is merely **feasible**. To apply `cost(round)≤α OPT_LP`, one needs:

- An LP solver providing an optimality certificate (e.g., matching dual bound).
- Or a hand proof of optimality as in the triangle/cycle examples.
- Or a proven near-optimality factor β for the fractional point actually used.

Never treat status `FEASIBLE` as `OPTIMAL` just because the primal residual is small.

## 17. Covering and Packing Demand Opposite Rounding Directions

### 17.1. Covering: Constraints Must Be Large Enough

Form:

`Ax ≥ b`, `A≥0`, `x≥0`.

Rounding **up** helps preserve `≥` inequalities, while increasing minimization cost. Threshold, frequency, and primal-dual methods seek to bound that cost increase **in a controlled way**.

Vertex cover and set cover are examples. Rounding every `x_i>0` up to 1 always preserves feasibility in many covering models, yet the cost ratio can be **unbounded** when x_i is tiny.

### 17.2. Packing: Constraints Must Not Be Exceeded

Form:

`Ax ≤ b`, `A≥0`, `x≥0`.

Rounding **down** preserves capacity, yet can lose maximization profit. Knapsack prefix-vs-best-single exploits fractional structure to bound lost value.

### 17.3. Equalities and Balance

For `Ax=b`, rounding either up or down can break equality. Methods preserving sums, flow conservation, matching structure, or dependent rounding are needed.

### 17.4. Negative Coefficients

If A or the objective contains negative entries, monotonic arguments like “rounding up preserves covering” or “reducing x preserves packing” can fail. Proofs must inspect **coefficient signs**, not just the problem name.

## 18. Improving Solutions After Rounding

A guaranteed rounded solution can be **improved heuristically** without losing the guarantee as long as only valid moves that do not worsen the objective are accepted.

### 18.1. Vertex Cover

After thresholding, test removing each selected vertex; drop v if **every edge still has at least one selected endpoint**. Each removal reduces cost, preserving:

`cost(improved)≤cost(rounded)≤2 OPT_IP`.

On a four-vertex cycle, four vertices can be pruned down to two. However, local pruning does not guarantee finding the optimum in general.

### 18.2. Knapsack

After obtaining the prefix/best-single candidate, try adding remaining fitting items or swapping items to raise profit. Accepting only **feasible** solutions with non-decreasing profit preserves the ≥1/2 optimum guarantee.

### 18.3. Set Cover

Try dropping redundant sets when all elements remain covered by other chosen sets. Cost does not increase, preserving the factor-f bound when the fractional input met the assumptions. With heterogeneous weights, recompute cost carefully.

### 18.4. Repair Is Not Free

If initial rounding is **infeasible**, a repair step (e.g., adding sets for all missed elements) can push cost beyond the proven bound. **Analyze the repair step too** before claiming an approximation ratio.

### 18.5. Do Not Equate Guarantees with Empirical Results

A 2-approx algorithm can perform very well on natural inputs, frequently landing close to optimum. Yet never claim “1.05-approx” from a small benchmark average without a new worst-case proof. Clearly distinguish `empirical ratio` from `proven ratio`.

## 19. Choosing the Technique by Structure

| Problem / Structure | Relaxation | Typical Rounding | Illustrative Guarantee |
|---|---|---|---|
| Vertex cover | LP x_u+x_v≥1 | Pick x_v≥1/2 | 2-approx if LP optimal |
| Set cover, max frequency f | LP element cover≥1 | Pick x_j≥1/f | f-approx if LP optimal |
| 0/1 knapsack, 1 capacity | Fractional greedy LP | Max(prefix,best-single) | ≥1/2 OPT_IP |
| General set cover | LP cover≥1 | Random p=min(1,cx) + check/repair | O(log m) under appropriate analysis |
| General independent set | Edge LP x_u+x_v≤1 | Naive 0.5 threshold | **Does not preserve feasibility** |
| Bipartite matching | Matching LP | Exploit integral extreme point | Zero relaxation loss |
| Flow balance | Flow LP | Decomposition / integrality | Depends on network structure |
| Exact cardinality k | Sum x_i=k | Dependent rounding | Preserves sum if method matches |
| Multidimensional knapsack | Multi-capacity LP | Specialized algorithm needed | Cannot infer 1/2 from one fractional item |

**Principle:** Choose based on **constraint structure** and objective, not the generic label “LP rounding”.

## 20. Standard Approximation Quality Analysis

### 20.1. Min and Max

- **Minimization:** α≥1; aim for `ALG≤α OPT_IP`.
- **Maximization:** α≥1; aim for `ALG≥OPT_IP/α`.

Do not say “ratio ≥2” for minimization or “≤2” for maximization without stating whether comparing `ALG/OPT` or `OPT/ALG`.

### 20.2. Feasibility Comes First

A low-cost vertex set that leaves edges uncovered is **not** a vertex cover and does not qualify for an approximation ratio. Likewise, an overweight knapsack selection with high profit is invalid.

### 20.3. Worst-Case vs. Expected Ratio

Randomized rounding may achieve bounds only **in expectation** or **with high probability**. If outputs can occasionally be infeasible, account for failure probability/repair and never call every output automatically valid.

### 20.4. LP Optimality Requirement

In the vertex cover and set cover theorems, the **source of the OPT_LP bound** is an LP optimum, not an arbitrary point. If the LP was solved inaccurately or stopped early, use the dual bound / optimality gap to compute the actual guarantee.

### 20.5. Integrality Gap Limits This Analysis Style

If the LP gap of an instance family grows unboundedly, a constant-ratio proof **relying solely on comparing output to the LP optimum** is impossible. One must strengthen the relaxation, exploit extra structure, or change approaches altogether.

## 21. Independent Testing with Oracles

### 21.1. Vertex Cover

For small n (e.g., n≤12), enumerate all 2^n vertex subsets to find the integer optimum. Given a feasible half-integral LP vector, check:

- Every edge satisfies `z_u+z_v≥2`.
- After thresholding, every edge is covered.
- `roundedCost≤Σ z_v` (since `2·LP=Σ z_v`).
- If the LP vector is truly optimal, `roundedCost≤2·OPT_IP`.

Checking only `cost≤2·LP of the vector` **does not prove LP optimality**.

### 21.2. Knapsack

For n≤20, brute-force all item subsets and compare the best profit against the rounding algorithm. Check:

- Each ID is used at most once.
- Total weight ≤ capacity.
- Profit equals the sum of values of selected IDs.
- `roundedProfit≥OPT_IP/2`.
- Fractional upper bound is computed by density greedy and `OPT_LP≥OPT_IP`.

### 21.3. Set Cover

For small set counts, brute-force all subsets of sets S_j. Check:

- Every element of U is covered.
- With x_j=num_j/denom, every element satisfies `Σ num_j≥denom`.
- `roundCost·denom≤f Σ num_j` (using **integer** comparison, no EPS).
- If fractional optimality is established, compare against `f·OPT_IP`.

### 21.4. Counterexamples

For triangle independent-set fractional 0.5 on each vertex, test that the LP input is **feasible** while the thresholded output is infeasible. For cardinality x=(0.5,0.5), fractional sum is 1 while threshold picks 2. These tests prevent mistakenly transferring covering formulas to packing.

### 21.5. Metamorphic Checks

- Relabeling graph vertices must preserve OPT and the guarantee when certificates are transformed accordingly.
- Scaling all nonnegative costs by c>0 leaves optimal solution sets unchanged and scales objective values by c.
- Adding an overweight knapsack item leaves integer OPT unchanged; the algorithm should drop it from the strengthened relaxation.
- Dropping LP constraints can lower a min bound or raise a max bound, never automatically improving the ratio.

### 21.6. Boundary Datasets

Test empty graphs, empty universes, self-loops if domain forbids them, weight=0 or negative values if domain forbids them, capacity=0, many tied-density items, infeasible LPs, a set-cover element belonging to no set, numerator=0/denominator, and large integers near overflow bounds.

## 22. Common Mistakes

### Mistake 1 — Calling any fractional solution an LP optimal solution
A merely feasible solution does not yield an OPT_LP-quality bound.

### Mistake 2 — Reversing bound directions
Min uses LP lower bound; max uses LP upper bound.

### Mistake 3 — Relaxation losing integer solutions
A valid relaxation must contain all feasible integer solutions.

### Mistake 4 — Treating x∈[0,1] directly as an integer solution
Applications still need x∈{0,1} unless fractional quantities are allowed.

### Mistake 5 — Rounding variables individually without checking constraints
Packing, matching, assignment, and flow constraints often break.

### Mistake 6 — Applying vertex cover's 0.5 threshold to independent set
One has `x_u+x_v≥1`, the other has `≤1`.

### Mistake 7 — Proving cost while forgetting feasibility
Approximation ratios do not apply to infeasible solutions.

### Mistake 8 — Proving feasibility while forgetting cost
Picking all vertices always covers edges, yet does not make a good algorithm.

### Mistake 9 — Using an arbitrary LP point to claim a ratio against OPT_IP
That only proves `cost(round)≤α cost(xF)`, not `≤α OPT_IP`.

### Mistake 10 — Confusing integrality gap with rounded output ratio
They are two distinct ratios.

### Mistake 11 — Thinking gap 1 means every rounding rule is optimal
An integral-optimum LP can still have other fractional optima and bad rounding rules.

### Mistake 12 — Thinking looser relaxations are better
Weak relaxations have huge gaps and fail to prove ratios.

### Mistake 13 — Failing to verify nonnegative weights in cost proofs
With negative objective coefficients, multiplying inequalities can flip directions or fail.

### Mistake 14 — Vertex cover threshold larger than 1/2
An edge can have x_u=x_v=0.5; threshold 0.6 picks **neither endpoint**.

### Mistake 15 — Vertex cover threshold x≥0.5 with solver numerical error
If `x_u+x_v<1` due to solver epsilon, the edge-covering proof can fail.

### Mistake 16 — Ignoring half-integrality of the vertex cover LP
The demo encodes z=2x exactly to avoid threshold errors, yet not every LP solver returns exact half-integral `double`s.

### Mistake 17 — Confusing fractional knapsack greedy with optimal 0/1 greedy
Density greedy is exact for fractional knapsack, not general 0/1.

### Mistake 18 — Omitting best-single in knapsack
Prefix alone can be far worse than a single high-value item.

### Mistake 19 — Not dropping overweight items before proving 1/2
An unselectable integer item could be taken fractionally by the raw LP and loosen the bound.

### Mistake 20 — Allowing weight 0 and dividing to sort by density
Positive-value weight-0 items must be handled separately.

### Mistake 21 — Using `double` division for density without error checks
Integer/`BigInteger` cross multiplication avoids false ties on exact data.

### Mistake 22 — Summing profits into `int`, causing overflow
Use `long` or `BigInteger` according to input bounds.

### Mistake 23 — Assuming multi-constraint knapsack still has at most one fractional item
The single-constraint property does not carry over to multidimensional knapsack.

### Mistake 24 — Using set cover 1/f threshold with wrong f
f is the **maximum number of sets containing the same element**, not the number of elements in a set.

### Mistake 25 — Not checking for uncovered elements in set cover
If an element lies in no set, the LP is infeasible.

### Mistake 26 — Dividing threshold by f=0 on an empty universe
Return the empty solution of cost 0 instead.

### Mistake 27 — Calling randomized rounding always feasible
Independent Bernoulli picks can violate constraints.

### Mistake 28 — Treating expected cost as a per-run guarantee
`E[cost]≤c LP` does not mean every sample costs ≤c LP.

### Mistake 29 — Using union bound without multiplying by m
Each element has uncovered probability ≤e^-c; the whole universe needs factor m.

### Mistake 30 — Omitting the repair step's cost
Repair can push total cost past the initial proof's bound.

### Mistake 31 — Assuming an LP solver satisfies all inequalities exactly
Floating tolerance and ill-conditioned inputs require post-verification.

### Mistake 32 — Assuming simplex is always worst-case polynomial
LP has polynomial algorithms, yet common simplex pivot rules lack a polynomial worst-case guarantee.

### Mistake 33 — Saying TU makes every optimal point integral
TU guarantees integral extreme points under its hypotheses; a convex combination of two integral optima can still be fractional.

### Mistake 34 — Assuming triangle matching has an integral degree-constrained relaxation
Degree constraints on non-bipartite graphs allow fractional 0.5 on each triangle edge.

### Mistake 35 — Calling local search improvements a new approximation without proof
Empirical improvements differ from worst-case guarantees.

### Mistake 36 — Reporting `ALG/OPT` when OPT=0
Division by 0 is meaningless; use objective inequalities.

### Mistake 37 — Including a brute-force oracle in production and still claiming O(n log n)
Oracles are separate test tools, not part of the approximation algorithm.

### Mistake 38 — Checking one example suite and claiming a global proof
Tests build implementation confidence; they do not replace approximation theorems.

## 23. Exercises with Answers

### Exercise 1 — Identifying Min/Max

Does the LP relaxation of a minimization problem give an upper or lower bound on the integer optimum?

**Answer:** A **lower** bound, `OPT_LP≤OPT_IP`.

### Exercise 2 — Maximization

Which bound does the LP relaxation of a maximization problem give?

**Answer:** An **upper** bound, `OPT_IP≤OPT_LP`.

### Exercise 3 — Merely Feasible LP Solution

From `cost(round(x))≤2 cost(x)` for an arbitrary LP-feasible x, can we deduce `cost(round)≤2 OPT_IP`?

**Answer:** No; x must be LP-optimal or carry a proven near-optimality bound.

### Exercise 4 — Relaxation Feasibility

Which solution set must a valid relaxation contain?

**Answer:** All feasible integer solutions (embedded in continuous space).

### Exercise 5 — Min Ratio

What does a 2-approx minimization mean?

**Answer:** A valid solution with `ALG≤2 OPT_IP`.

### Exercise 6 — Max Ratio

What does a 2-approx maximization mean?

**Answer:** A valid solution with `ALG≥OPT_IP/2`.

### Exercise 7 — Triangle Vertex Cover

For x=(0.5,0.5,0.5), what is the LP objective?

**Answer:** 1.5.

### Exercise 8 — Triangle Vertex Cover Rounding

How many vertices does threshold `≥0.5` select?

**Answer:** 3; integer optimum is 2.

### Exercise 9 — VC Feasibility Proof

Why does every edge have at least one endpoint with x≥0.5?

**Answer:** If both were <0.5, their sum would be <1, violating the LP constraint.

### Exercise 10 — VC Cost Proof

Why is cost(round)≤2Σx?

**Answer:** Each vertex-selection indicator is ≤2x_v; sum over all v.

### Exercise 11 — Four-Vertex Cycle

LP optimum=2, IP optimum=2, rounding x=0.5 on all four selects 4. What is the LP gap?

**Answer:** 1; the rounded ratio vs. IP is 2.

### Exercise 12 — Weighted VC

With nonnegative weights, does threshold `≥0.5` still yield factor 2?

**Answer:** Yes, when x is LP-optimal; because Σ w_v indicator ≤ 2Σ w_v x_v.

### Exercise 13 — Fractional Knapsack

How does fractional greedy sort items?

**Answer:** By `value/weight` descending when weight>0.

### Exercise 14 — Knapsack Single Fractional Item

A fractional optimum of single-constraint knapsack has at most how many fractional items after density sorting?

**Answer:** A structure with **at most one** fractional item can always be chosen.

### Exercise 15 — 1/2 Approximation

With P=12, best-single=12, LP upper=20, what is the output?

**Answer:** 12; achieves 60% of integer optimum 20.

### Exercise 16 — Best-Single Matters

C=10, items (w2,v2) and (w10,v9), what is the rounded value?

**Answer:** 9 (picks the second item).

### Exercise 17 — Overweight Items

Why filter items with w>C before the fractional LP of the 1/2 algorithm?

**Answer:** They cannot belong to any integer solution; letting the LP take them fractionally can break the P+B bound proof.

### Exercise 18 — Knapsack Zero Capacity

With all weights>0 and C=0, what is the integer optimum?

**Answer:** 0, empty selection.

### Exercise 19 — Set Cover Frequency

What is f?

**Answer:** The **maximum** number of sets containing the same universe element.

### Exercise 20 — Set Cover Threshold

If f=3, which sets does the threshold select?

**Answer:** Sets with x_j at least 1/3.

### Exercise 21 — Covering Proof

Why does ∑ x_j≥1 over ≤f sets guarantee some x_j≥1/f?

**Answer:** By contradiction: if all were <1/f, the sum would be <1.

### Exercise 22 — Three-Set Cover Example

Three sets covering pairs of A/B/C with x=0.5 per set: what are LP cost and rounded cost?

**Answer:** LP 1.5, rounding picks 3 sets for cost 3; integer optimum is 2.

### Exercise 23 — Empty Universe

What is the optimal cost for empty U and nonnegative set costs?

**Answer:** 0 by selecting no sets.

### Exercise 24 — Independent Set

On a triangle, x_v=0.5 for every vertex satisfies LP `x_u+x_v≤1`. Is threshold `≥0.5` valid?

**Answer:** No; it picks all three, violating independence.

### Exercise 25 — Sum Constraint

x=(0.5,0.5), Σx≤1. What sum does threshold `≥0.5` produce?

**Answer:** 2, infeasible.

### Exercise 26 — Random Expectation

If X_i ~ Bernoulli(x_i), what is E[X_i]?

**Answer:** x_i.

### Exercise 27 — Union Bound

Each of m elements has Pr[uncovered]≤e^-c; by what is the probability that any element in the universe is uncovered bounded?

**Answer:** `m e^-c`.

### Exercise 28 — Choosing c

To ensure missed-coverage probability ≤δ, what c can be used?

**Answer:** `ln(m/δ)` for m≥1, 0<δ<1.

### Exercise 29 — Cost of Randomized Rounding

Does E[cost]≤c LP guarantee every single run has cost≤c LP?

**Answer:** No; that is an expectation bound.

### Exercise 30 — Markov

With t=2 and δ=0.1, what is the minimum probability of a sample both covering all elements and having cost≤2cLP?

**Answer:** `1−0.1−1/2=0.4`.

### Exercise 31 — TU

Why does bipartite matching have an integral LP optimum?

**Answer:** The bipartite matching polytope has integral extreme points due to TU/integrality structure.

### Exercise 32 — Triangle Matching

Degree-constrained LP assigns x_e=0.5 on the three edges of a triangle for value 1.5; what is the largest integer matching?

**Answer:** 1.

### Exercise 33 — LP Precision

A solver reports `x_u+x_v=0.999999999` in VC LP; can threshold `≥0.5` fail to cover the edge?

**Answer:** Yes, if both x<0.5; checked/analyzed repair is needed.

### Exercise 34 — Local Improvement

If we have a 2-approx cover, does dropping redundant vertices while keeping coverage break the guarantee?

**Answer:** No, cost only decreases and feasibility is preserved.

### Exercise 35 — Multiple Constraints

Does a two-constraint fractional knapsack necessarily have at most one fractional item?

**Answer:** No; the single-constraint proof does not transfer directly.

### Exercise 36 — Ratio When OPT=0

Should ALG/OPT be computed as an ordinary real number?

**Answer:** No; use appropriate inequalities and zero-case conventions.

## 24. Checklist for Applying Relaxation and Rounding

1. Have you clearly stated the **0/1 integer program** and min/max objective?
2. Are constraints expressed as inequalities in the right direction?
3. Does the relaxation contain **all valid integer solutions**?
4. Have you distinguished LP feasibility from LP **optimality**?
5. Do you know which direction OPT_LP bounds OPT_IP?
6. Have you clarified what variables x∈[0,1] represent?
7. Is the rounding rule explicitly defined?
8. Is every output after rounding integer 0/1 in the proper domain?
9. Have you proved **feasibility** for all constraints?
10. Have you proved the cost/value bound relative to the fractional point?
11. Have you properly connected to OPT_IP via LP optimality or a dual bound?
12. When the relaxation is not solved to optimality, have you quantified the β factor?
13. Have you examined the relaxation's integrality gap?
14. Have you distinguished the gap from the rounded solution's ratio?
15. Have you guarded against `double` threshold errors near 0.5?
16. For vertex cover, have you verified `x_u+x_v≥1` on every edge?
17. For vertex cover, is threshold `≥1/2` and are weights nonnegative?
18. Have you checked the triangle and four-vertex cycle cases?
19. For knapsack, are weights positive and values nonnegative?
20. Have you filtered overweight items before applying the fractional relaxation?
21. Are densities sorted using overflow-safe arithmetic comparison?
22. Have you computed both the fractional upper bound and best-single?
23. Have you verified the integer solution's weight does not exceed capacity?
24. Have you proved `max(P,B)≥OPT_IP/2`?
25. For set cover, is f computed as max sets per element?
26. Have you verified the universe is coverable?
27. Did you apply threshold 1/f for f≥1 and handle empty universes separately?
28. Have you checked every element is covered by at least one selected set?
29. Have you compared cost≤f·LP before claiming f-approx?
30. If randomized, have you distinguished expectation from success probability?
31. Have you applied union bound and Markov under their valid hypotheses?
32. If repairing, did you include full repair cost in the analysis?
33. Have you considered dependent rounding when equality/cardinality is required?
34. Have you exploited integral polytopes / TU when present?
35. With an LP solver, have you checked primal feasibility and the objective bound?
36. Have you accounted for solver numerical tolerance?
37. Have you handled integer/weight overflow?
38. Are brute-force optimal oracles restricted solely to small instances?
39. Have you tested empty data, zero-value optima, and infeasible inputs?
40. Have you reported `PROVEN_RATIO`, `EMPIRICAL_RATIO`, and `NO_GUARANTEE` accurately?

**Conclusion:** Continuous relaxation turns a hard discrete problem into a continuous problem with more tractable structure. Yet **the relaxed solution is not an integer solution**; the art lies in **rounding**. Three links must hold together: **(1) a valid relaxation and bound direction**, **(2) a feasible rounded integer solution**, and **(3) bounded cost/value loss relative to the LP optimum or another valid bound**. Vertex cover achieves factor 2 via threshold 1/2; frequency-f set cover achieves factor f; single-capacity knapsack achieves 1/2 by comparing prefix with best-single. Independent 0.5 rounding can break packing and cardinality constraints. An approximation guarantee is a **theorem with explicit assumptions**, never a label attached to an arbitrary fractional vector.
