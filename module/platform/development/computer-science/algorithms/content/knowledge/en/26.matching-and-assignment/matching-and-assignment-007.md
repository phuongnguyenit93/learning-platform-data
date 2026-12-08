# Weighted Matching and the Assignment Problem

## 1. Problem and Scope

A **matching** in a graph is a set of edges in which no two edges share a vertex. In a **bipartite graph**, vertices are partitioned into left side L and right side R, and edges only connect a left vertex to a right vertex.

The **assignment problem** is a major special case of bipartite matching. Think of L as people/robots/machines and R as jobs/slots. The cost or profit score of pairing person i with job j is given by a matrix cell. Each person receives at most one job and each job is used at most once.

Real-world examples: assigning staff by skill; dispatching robots to charging stations; allocating tasks to processors; placing ads into display slots; selecting person–job pairs that maximize total revenue.

Before selecting an algorithm, distinguish **three requirements**:

1. **Min-cost full assignment:** all n people must be matched; minimize total cost.
2. **Max-weight full assignment:** all n people must be matched; maximize total profit.
3. **Max-weight optional matching:** people may remain unmatched if matching reduces profit; maximize total score of selected pairs.

This lesson uses the **Hungarian (Kuhn–Munkres)** algorithm for rectangular matrices and the **dummy jobs** technique to solve optional matching. It covers revising pairings via augmenting paths, dual potentials, reduced costs, optimality certificates, negative-cost examples, **Java 17 BigInteger** code, independent testing, and applicability boundaries.

Standard Hungarian here assumes **every pair in the matrix is valid**. Problems with forbidden pairs or job capacities greater than one require a different model or tailored algorithm variant.

## 2. How Do Unweighted Matching, Weighted Matching, and Assignment Differ?

For a matching M, the number of pairs is \(|M|\).

- **Maximum-cardinality matching:** maximize \(|M|\), ignoring weights.
- **Maximum-weight matching:** maximize \(\sum_{(i,j)\in M}w_{ij}\).
- **Min-cost full assignment:** minimize total cost while matching the entire left side.
- **Max-weight full assignment:** maximize profit while still matching the entire left side.

**Maximizing pair count** and **maximizing total weight** are not synonymous. If all profits are negative and leaving vertices unmatched is permitted, the empty matching of sum 0 beats any negative-sum matching. A problem asking to maximize pair count first and then maximize score is a **two-level lexicographic objective**, not standard max-weight optional matching.

Also distinguish **maximal matching** (no single edge can be added without breaking the matching property) from **maximum matching** (largest pair count). A maximal matching need not have the largest pair count, and still less optimize weight.

### Rows and Columns in Assignment

Given n people (rows), m jobs (columns).

- **n=m**: all people can be matched while simultaneously filling all jobs.
- **n<m**: all n people are matched, leaving m−n jobs idle.
- **n>m**: impossible to match all people to real jobs if each job has only one slot.

In the full min-cost and max-weight code, the contract is **n≤m**, requiring every row to receive a distinct column. When n>m, the full API rejects the input. Optional matching allows leaving people unmatched and works even when n>m.

**Negative weights are valid.** Negative costs can model rebates/incentives; negative profits can model risks or losses. Do not treat negative costs as "no edge". A **forbidden** pair must be represented by the absence of an edge or a dedicated constraint model.

## 3. Mathematical Model of Full Assignment

Let \(c_{ij}\) be the cost of assigning job j to person i. Introduce binary variables \(x_{ij}\in\{0,1\}\) equal to 1 when pair `(i,j)` is chosen.

Objective function:

\[
\min\sum_{i=1}^{n}\sum_{j=1}^{m}c_{ij}x_{ij}.
\]

Each person gets exactly one job:

\[
\sum_{j=1}^{m}x_{ij}=1\quad\forall i.
\]

Each job gets at most one person:

\[
\sum_{i=1}^{n}x_{ij}\le1\quad\forall j.
\]

We need **n≤m** to match all n people to m jobs when every cell is feasible.

Representing a solution as an array \(\pi(i)\), where \(\pi(i)\) is person i's job, all \(\pi(i)\) must be distinct and:

\[
C(\pi)=\sum_{i=1}^{n}c_{i,\pi(i)}.
\]

With n=m there are `n!` permutations; with n<m there are \(m!/(m-n)!\) assignments. Enumerating all cases grows factorially, so a structure-exploiting algorithm like Hungarian is needed.

In Java, person/job indices are **0-based**; the mathematical formulas above use 1-based indexing for readability.

## 4. 3×3 Minimum-Cost Example

Cost matrix:

| Person / Job | 0 | 1 | 2 |
|---|---:|---:|---:|
| 0 | 4 | 1 | 3 |
| 1 | 2 | 0 | 5 |
| 2 | 3 | 2 | 2 |

An optimal assignment:
- Person 0 → job 1: cost 1.
- Person 1 → job 0: cost 2.
- Person 2 → job 2: cost 2.

Total equals **5**, job-by-person array is **[1,0,2]**. No two people share a job.

With only three rows, all `3!=6` possibilities can be listed to verify; for larger n, factorial enumeration cannot serve as the main algorithm.

### The Greedy Trap

Given matrix:

| Person / Job | 0 | 1 |
|---|---:|---:|
| 0 | 1 | 2 |
| 1 | 2 | 100 |

Picking the cheapest job first for person 0 selects column 0 at cost 1, forcing person 1 into column 1 at cost 100; total **101**.

Instead, swapping:
- Person 0 → job 1: cost 2.
- Person 1 → job 0: cost 2.

Total is only **4**, which is optimal. Thus **picking the cheapest pair at each step is insufficient**, because a cheap job for an early person may be irreplaceable for a later person.

Hungarian can **revise already assigned pairs** via augmenting paths, avoiding greedy lock-in.

## 5. Alternating Paths and Augmenting Paths

An **alternating path** consists of edges alternating between inside the matching and outside the matching. If it starts at an unmatched person and ends at an unused job, flipping matched states along the path yields a matching with **one more pair**.

For instance, person A wants job X, which belongs to B; if B can move to a vacant job Y, we move B to Y and yield X to A. This shifting chain can span multiple people and jobs while still keeping columns distinct.

Hungarian builds the **matching incrementally row by row**. At iteration i, rows 1..i−1 are already matched; the algorithm finds an augmenting path to add row i, potentially rotating old pairs.

However, an arbitrary augmenting path only improves **pair count**. To optimize **total cost** as well, Hungarian uses **potentials** and **reduced costs** to guide augmenting paths and adjust prices.

## 6. Dual Potentials and Tight Edges

For full assignment with n≤m, let:
- \(u_i\): potential of row i.
- \(v_j\): potential of column j.
- \(r_{ij}=c_{ij}-u_i-v_j\): reduced cost.

The dual of the min-cost problem has the form:

\[
\max\left(\sum_i u_i+\sum_j v_j\right)
\]

subject to:

\[
u_i+v_j\le c_{ij},\qquad v_j\le0.
\]

When the constraints hold, all \(r_{ij}\ge0\). An edge with `r_ij=0` is called a **tight edge**.

### Initialization with Negative Costs

An easily verified initialization:

\[
u_i=\min_j c_{ij},\qquad v_j=0.
\]

Then `u_i+v_j≤c_ij` holds from the outset, **even with negative costs**. For instance, row `[4,−2,3,1]` has `u_i=−2`, keeping all reduced costs non-negative.

There is no need to shift the matrix by a constant just to remove negatives; nor should negative costs ever be replaced with 0.

### Why Is a Tight Solution Optimal?

For every row-saturating matching and feasible dual potentials:

\[
\sum_i c_{i,\pi(i)}
\ge\sum_i(u_i+v_{\pi(i)})
\ge\sum_i u_i+\sum_j v_j.
\]

The dual sum is a **lower bound** on the total cost of any matching.

If:
1. Every chosen edge is tight: \(u_i+v_{\pi(i)}=c_{i,\pi(i)}\).
2. Every unused column has \(v_j=0\).

Then:

\[
\boxed{\sum_i c_{i,\pi(i)}=\sum_i u_i+\sum_j v_j}.
\]

The matching attains the **dual lower bound**, so no matching can have a smaller total. This is a mathematical proof of optimality, not just empirical testing.

**Why `v_j≤0`?** Each column constraint "used at most once" is a `≤1` inequality in a minimization problem, so the corresponding dual variable is non-positive. Each row constraint "exactly once" is an equality, so `u_i` is unconstrained in sign.

## 7. Rectangular Hungarian: Data and Updates

A common implementation uses 1-based internal indexing, with **column 0** serving as a dummy column to initiate augmenting paths.

Arrays:
- **u, v**: row and column potentials.
- **p[j]**: row currently matched to column j; `p[j]=0` if column is free.
- **p[0]**: new row being assigned.
- **way[j]**: previous column for tracing the augmenting path to j.
- **used[j]**: whether column j has been added to the alternating tree in the current pass.
- **minv[j]**: best known reduced-cost/slack to reach column j from the alternating tree.

In the pass adding row i:
1. Set `p[0]=i`, `j0=0`, `minv` unknown, `used=false`.
2. At column `j0`, mark `used[j0]=true` and take `i0=p[j0]`.
3. For each unused column j, compute `cur=c[i0][j]−u[i0]−v[j]`.
4. If `cur` improves on `minv[j]`, update `minv[j]` and `way[j]=j0`.
5. Pick `Δ` as the smallest `minv` among unused columns.
6. For used columns, add `Δ` to `u[p[j]]` and subtract `Δ` from `v[j]`. For unused columns with known slack, subtract `Δ` from `minv[j]`.
7. Pick column `j1` achieving the minimum slack. If `p[j1]!=0`, continue expanding the tree; if `p[j1]==0`, a free column is reached.
8. Trace `way[]` backward and **rotate the matching** along the augmenting path to insert row i.

**Safety of `Δ`:** since `Δ` is the smallest slack, subtracting `Δ` never turns any slack negative. Potentials adjust to keep needed tight edges tight and create at least one new tight edge. With `m≥n`, when matching row i and only `i−1` rows hold jobs, a free column always exists to complete the augmenting path.

When multiple columns tie on reduced cost, tie-breaking by column ID ensures reproducible output. However, **picking one deterministically does not prove the optimal solution is unique**.

## 8. Rectangular Matrices and Negative Costs

Consider 3 people, 4 jobs:

| Person / Job | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| 0 | 4 | −2 | 3 | 1 |
| 1 | 2 | 0 | 5 | 2 |
| 2 | 3 | −1 | 2 | −4 |

An optimal solution is:
- Person 0 → job 1, cost −2.
- Person 1 → job 0, cost 2.
- Person 2 → job 3, cost −4.
- Job 2 left unused.

Total **−4**, output `columns=[1,0,3]`.

A negative total causes no error: if negative costs represent rebates, minimization remains valid. Hungarian handles negatives through feasible potentials, not by shifting them positive.

**n<m:** leaving jobs unused is normal, because column constraints are `≤1`, not `=1`.

**n>m:** no full assignment saturating all rows exists. To allow dropping people, use optional matching; to allow a job to take multiple people, use a capacitated model.

## 9. Maximizing Profit While Requiring Everyone Matched

If the table holds **profit scores** instead of costs:

| Person / Job | 0 | 1 | 2 |
|---|---:|---:|---:|
| 0 | 8 | 4 | 7 |
| 1 | 7 | 6 | 6 |
| 2 | 5 | 9 | 8 |

An optimal full matching:
- Person 0 → job 0: profit 8.
- Person 1 → job 2: profit 6.
- Person 2 → job 1: profit 9.
- Total **23**.

To solve with min-cost Hungarian, set:

\[
c_{ij}=-w_{ij}.
\]

Because the **number of pairs is forced to be exactly n**, minimizing the sum of `−w` is equivalent to maximizing the sum of `w`. Run Hungarian on negated costs, then negate the returned total.

Do not take absolute values of weights; that can destroy optimal ordering.

**Java overflow warning:** `Long.MIN_VALUE` cannot be negated in plain `long`. The code converts each entry to **`BigInteger`** before calling `.negate()`, safely handling both `Long.MIN_VALUE` and sums exceeding `long`.

Multiple matchings may share total 23. When testing, check the total, distinct columns, and contract compliance instead of demanding one fixed ID tuple unless tie-breaking is specified.

## 10. Weighted Matching Allowing Unmatched People

Given profit scores:

| Person / Job | 0 | 1 |
|---|---:|---:|
| 0 | −8 | −2 |
| 1 | −4 | −6 |

**Required full matching:** maximum-sum matching is `−2 + (−4) =` **−6**.

**Allowed unmatched:** the empty matching has sum **0**, better than −6.

These are two correct answers to **two different problems**; do not pick by gut feeling or alter negative scores.

### 10.1. Adding n Dummy Jobs

With n people and m real jobs, add **n dummy jobs** of score 0 for everyone. The expanded matrix has n rows and `m+n` columns, and every row must be matched.

- If person i is assigned real job `j<m`, output `columns[i]=j`.
- If person i is assigned dummy column `j≥m`, output `columns[i]=` **−1**, meaning no real job.

Because there are n dummy columns, **all n people can remain unmatched**. Adding only one dummy column is wrong, since each column accepts at most one person under assignment constraints.

Proof of equivalence:
- Any optional matching on real jobs extends to a full assignment by assigning unmatched people to distinct dummy columns; total score is unchanged since dummy scores are 0.
- Conversely, dropping dummy columns from a full assignment yields a valid matching on real jobs with the same total score.

Thus maximizing the sum on the expanded matrix returns the exact **maximum-weight optional matching** on real data.

### 10.2. Three People, Two Jobs

| Person / Job | 0 | 1 |
|---|---:|---:|
| 0 | 5 | −1 |
| 1 | 4 | −3 |
| 2 | 2 | 1 |

There are 3 people but only 2 real jobs. The best optional matching selects:
- Person 0 → job 0, score 5.
- Person 1 unmatched.
- Person 2 → job 1, score 1.

Total **6**, result `columns=[0,−1,1]`.

### 10.3. If Pair Count Must Be Maximized First, Then Profit

A problem may specify priority order:
1. Match the **largest number of people**.
2. Among matchings achieving that cardinality, maximize **total profit**.

This differs from optional max-weight. With all negative scores, optional picks the empty matching, whereas cardinality-first tries to match as many pairs as possible.

You can use maximum-cardinality matching to determine cardinality k, then min-cost flow to find a solution of exact size k minimizing negated cost. If using a large-bonus trick on weights, prove value bounds showing priority order is preserved; never pick arbitrary constants.

## 11. Applicability Boundaries of Hungarian

**Dense full-matrix Hungarian** fits when costs/profits are available for every person–job pair and each job takes at most one person.

Variants requiring care:

- **Forbidden pairs:** this code has no "non-existent edge" sentinel. Using a large penalty M only penalizes rather than forbids; if every full matching needs it, the algorithm may still pick it. Use **min-cost max-flow** over valid pairs or a Hungarian implementation handling missing edges explicitly.
- **Jobs with capacity ≥2:** needs capacities instead of `≤1` per column; use min-cost flow or explicit slot replication per spec.
- **One person taking multiple jobs:** requires a more general model, typically min-cost flow or integer programming.
- **Non-bipartite graphs:** general weighted matching may require **weighted blossom**, not Hungarian directly.
- **Combined time/shift/skill constraints:** sometimes cannot be expressed as sums of independent pair costs.
- **Multiple lexicographic criteria:** cardinality, profit, fairness, and quotas must be specified explicitly; do not assume Hungarian optimizes everything.

Do not confuse negative-cost pairs with forbidden pairs. Never blindly use `Long.MAX_VALUE` as "infinity" in reduced-cost arithmetic, as subtracting potentials can overflow `long`.

## 12. Java 17 Program: Rectangular Hungarian with `BigInteger`

API:
- **`minCost(costs)`**: minimize cost, match all rows; requires `n≤m`.
- **`maxWeightAll(scores)`**: maximize profit, match all rows; negates scores into costs.
- **`maxWeightOptional(scores)`**: maximize profit, allow dropping rows; adds n zero-score dummy jobs.

Input is a rectangular `long[][]`; every cell is a valid pair. Output `Assignment(total,columns)`; `total` uses `BigInteger`, `columns[i]` is person i's 0-based real job ID, or `−1` in optional mode if unmatched.

The program verifies:
- Non-empty, non-ragged, non-null matrix.
- Full assignment has `m≥n`.
- Reduced costs and potentials use `BigInteger`, no overflow.
- Dual feasibility; every matched edge tight; unused columns have `v=0`; primal sum equals dual sum.

Save as **`WeightedAssignmentDemo.java`**:

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class WeightedAssignmentDemo {
    private WeightedAssignmentDemo() {
    }

    public record Assignment(
            BigInteger total, List<Integer> columns) {
        public Assignment {
            columns = List.copyOf(columns);
        }
    }

    private static BigInteger[][] readMatrix(long[][] input) {
        if (input == null || input.length == 0
                || input[0] == null || input[0].length == 0) {
            throw new IllegalArgumentException(
                    "Need a nonempty rectangular matrix");
        }

        int n = input.length;
        int m = input[0].length;
        BigInteger[][] result = new BigInteger[n][m];

        for (int i = 0; i < n; i++) {
            if (input[i] == null || input[i].length != m) {
                throw new IllegalArgumentException(
                        "Ragged/null matrix row");
            }

            for (int j = 0; j < m; j++) {
                result[i][j] = BigInteger.valueOf(input[i][j]);
            }
        }
        return result;
    }

    // Hungarian min-cost: n rows, m columns, n <= m.
    private static Assignment hungarian(BigInteger[][] cost) {
        int n = cost.length;
        int m = cost[0].length;

        if (n > m) {
            throw new IllegalArgumentException(
                    "Full assignment requires jobs >= workers");
        }

        // Hungarian 1-based; column 0 is a dummy start column.
        BigInteger[] u = new BigInteger[n + 1];
        BigInteger[] v = new BigInteger[m + 1];
        Arrays.fill(u, BigInteger.ZERO);
        Arrays.fill(v, BigInteger.ZERO);

        // Feasible dual initialization, including negative costs.
        for (int i = 1; i <= n; i++) {
            BigInteger minimum = cost[i - 1][0];
            for (int j = 1; j < m; j++) {
                if (cost[i - 1][j].compareTo(minimum) < 0) {
                    minimum = cost[i - 1][j];
                }
            }
            u[i] = minimum;
        }

        int[] p = new int[m + 1];
        int[] way = new int[m + 1];

        for (int i = 1; i <= n; i++) {
            p[0] = i;
            int j0 = 0;

            // Null means no known slack yet.
            BigInteger[] minv = new BigInteger[m + 1];
            boolean[] used = new boolean[m + 1];

            do {
                used[j0] = true;
                int i0 = p[j0];
                BigInteger delta = null;
                int j1 = -1;

                for (int j = 1; j <= m; j++) {
                    if (used[j]) {
                        continue;
                    }

                    BigInteger current = cost[i0 - 1][j - 1]
                            .subtract(u[i0]).subtract(v[j]);

                    if (minv[j] == null
                            || current.compareTo(minv[j]) < 0) {
                        minv[j] = current;
                        way[j] = j0;
                    }

                    if (delta == null
                            || minv[j].compareTo(delta) < 0) {
                        delta = minv[j];
                        j1 = j;
                    }
                }

                if (j1 == -1 || delta == null) {
                    throw new IllegalStateException(
                            "No augmenting column");
                }

                for (int j = 0; j <= m; j++) {
                    if (used[j]) {
                        u[p[j]] = u[p[j]].add(delta);
                        v[j] = v[j].subtract(delta);
                    } else if (minv[j] != null) {
                        minv[j] = minv[j].subtract(delta);
                    }
                }
                j0 = j1;
            } while (p[j0] != 0);

            // Reassign along the alternating augmenting path.
            do {
                int j1 = way[j0];
                p[j0] = p[j1];
                j0 = j1;
            } while (j0 != 0);
        }

        int[] assigned = new int[n];
        Arrays.fill(assigned, -1);

        for (int j = 1; j <= m; j++) {
            if (p[j] != 0) {
                assigned[p[j] - 1] = j - 1;
            }
        }

        List<Integer> columns = new ArrayList<>();
        BigInteger total = BigInteger.ZERO;
        for (int i = 0; i < n; i++) {
            int job = assigned[i];
            if (job < 0) {
                throw new IllegalStateException("Unmatched row");
            }

            columns.add(job);
            total = total.add(cost[i][job]);
        }

        // A mathematical certificate: feasible dual and equality.
        BigInteger dual = BigInteger.ZERO;

        for (int i = 1; i <= n; i++) {
            dual = dual.add(u[i]);
            for (int j = 1; j <= m; j++) {
                if (u[i].add(v[j])
                        .compareTo(cost[i - 1][j - 1]) > 0) {
                    throw new IllegalStateException(
                            "Dual feasibility violated");
                }
            }

            int chosen = assigned[i - 1] + 1;
            if (!u[i].add(v[chosen])
                    .equals(cost[i - 1][chosen - 1])) {
                throw new IllegalStateException(
                        "Matched edge is not tight");
            }
        }

        for (int j = 1; j <= m; j++) {
            if (v[j].signum() > 0
                    || (p[j] == 0 && v[j].signum() != 0)) {
                throw new IllegalStateException(
                        "Column potential invalid");
            }
            dual = dual.add(v[j]);
        }

        if (!dual.equals(total)) {
            throw new IllegalStateException(
                    "Primal and dual objectives differ");
        }
        return new Assignment(total, columns);
    }

    public static Assignment minCost(long[][] costs) {
        return hungarian(readMatrix(costs));
    }

    public static Assignment maxWeightAll(long[][] scores) {
        BigInteger[][] cost = readMatrix(scores);
        for (int i = 0; i < cost.length; i++) {
            for (int j = 0; j < cost[i].length; j++) {
                cost[i][j] = cost[i][j].negate();
            }
        }

        Assignment minimum = hungarian(cost);
        return new Assignment(
                minimum.total().negate(), minimum.columns());
    }

    public static Assignment maxWeightOptional(long[][] scores) {
        BigInteger[][] values = readMatrix(scores);
        int n = values.length;
        int m = values[0].length;

        if ((long) n + m > Integer.MAX_VALUE - 8L) {
            throw new IllegalArgumentException(
                    "Too many extended columns");
        }

        // m real jobs, n zero-score dummy jobs.
        BigInteger[][] cost = new BigInteger[n][m + n];
        for (int i = 0; i < n; i++) {
            for (int j = 0; j < m; j++) {
                cost[i][j] = values[i][j].negate();
            }
            for (int j = m; j < m + n; j++) {
                cost[i][j] = BigInteger.ZERO;
            }
        }

        Assignment extended = hungarian(cost);
        List<Integer> realJobs = new ArrayList<>();

        for (int job : extended.columns()) {
            realJobs.add(job < m ? job : -1);
        }
        return new Assignment(
                extended.total().negate(), realJobs);
    }

    private static String format(Assignment assignment) {
        return "total=" + assignment.total()
                + ", columns=" + assignment.columns();
    }

    public static void main(String[] args) {
        long[][] classic = {
                {4, 1, 3},
                {2, 0, 5},
                {3, 2, 2}
        };
        System.out.println("Classic min: "
                + format(minCost(classic)));

        long[][] greedyTrap = {
                {1, 2},
                {2, 100}
        };
        System.out.println("Greedy trap min: "
                + format(minCost(greedyTrap)));

        long[][] rectangular = {
                {4, -2, 3, 1},
                {2, 0, 5, 2},
                {3, -1, 2, -4}
        };
        System.out.println("Rectangular min: "
                + format(minCost(rectangular)));

        long[][] profit = {
                {8, 4, 7},
                {7, 6, 6},
                {5, 9, 8}
        };
        System.out.println("Profit max required: "
                + format(maxWeightAll(profit)));

        long[][] equalCost = {
                {1, 1},
                {1, 1}
        };
        System.out.println("Equal-cost min: "
                + format(minCost(equalCost)));

        long[][] negativeScores = {
                {-8, -2},
                {-4, -6}
        };
        System.out.println("Negative scores required: "
                + format(maxWeightAll(negativeScores)));
        System.out.println("Negative scores optional: "
                + format(maxWeightOptional(negativeScores)));

        long[][] extraWorkers = {
                {5, -1},
                {4, -3},
                {2, 1}
        };
        System.out.println("More workers optional: "
                + format(maxWeightOptional(extraWorkers)));

        System.out.println("One worker min: "
                + format(minCost(new long[][] {{7, -2, 8}})));

        long large = Long.MAX_VALUE;
        long[][] hugeScores = {
                {large, 0},
                {0, large}
        };
        System.out.println("BigInteger full max: "
                + format(maxWeightAll(hugeScores)));

        long[][] extreme = {
                {Long.MIN_VALUE, Long.MAX_VALUE}
        };
        System.out.println("Long.MIN safe minimum: "
                + format(minCost(extreme)));

        try {
            minCost(extraWorkers);
            System.out.println("More workers full rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("More workers full rejected: true");
        }

        try {
            minCost(new long[][] {{1, 2}, {3}});
            System.out.println("Ragged rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Ragged rejected: true");
        }

        try {
            minCost(new long[][] {});
            System.out.println("Empty rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Empty rejected: true");
        }
    }
}
~~~

### 12.1. Compile and Run

Requires JDK 17 or later; save the file matching the public class name:

~~~bash
javac -encoding UTF-8 WeightedAssignmentDemo.java
java WeightedAssignmentDemo
~~~

**Exact stdout following the program's traversal order:**

~~~text
Classic min: total=5, columns=[1, 0, 2]
Greedy trap min: total=4, columns=[1, 0]
Rectangular min: total=-4, columns=[1, 0, 3]
Profit max required: total=23, columns=[0, 2, 1]
Equal-cost min: total=2, columns=[0, 1]
Negative scores required: total=-6, columns=[1, 0]
Negative scores optional: total=0, columns=[-1, -1]
More workers optional: total=6, columns=[0, -1, 1]
One worker min: total=-2, columns=[1]
BigInteger full max: total=18446744073709551614, columns=[0, 1]
Long.MIN safe minimum: total=-9223372036854775808, columns=[0]
More workers full rejected: true
Ragged rejected: true
Empty rejected: true
~~~

### 12.2. Key Java Implementation Details

**Rectangular matrix:** `readMatrix` rejects null, empty, and rows of differing lengths. If `n>m`, `hungarian` rejects infeasible full assignment. Optional mode adds n dummy columns so enough columns always exist after expansion.

**Exact arithmetic:** input `long` values are converted to `BigInteger` before negation, addition, or potential subtraction. The sum of two `Long.MAX_VALUE` entries is `18446744073709551614`, outside `long` range yet completely valid in `BigInteger`.

**Initializing `u_i` by row minimum:** ensures feasible dual potentials when costs are negative. Defaulting `u=v=0` and claiming initial dual feasibility on negative matrices would be wrong.

**Unknown `minv[j]` uses null:** avoids a fake large integer `INF`; in `BigInteger` there is no fixed finite integer larger than all possible inputs.

**`p[0]` and `way[]`:** support augmenting-path traceback and matching rotation. When a column already holds a person, that person can be moved to another column before assigning the new person.

**Dual certificate:** the code verifies all reduced costs are non-negative, matched edges are tight, unused columns have potential 0, and primal sum equals dual sum. If any invariant fails, do not treat the answer as proved optimal.

**Tie-breaking:** columns are scanned in ascending ID order, updating `minv` only on strict inequality. When multiple matchings tie as optimal, output can depend on this rule; mathematically the matching need not be unique.

**`−1` in optional mode:** indicates the person received no real job; internally Hungarian assigned that person a **specific dummy column**. Never confuse `−1` with a real job ID.

## 13. Complexity

With n people, m jobs, `n≤m`:
- There are n passes adding one row to the matching.
- In each pass, the alternating tree has at most O(n) matched columns to expand.
- Each expansion can scan O(m) columns.

Hence Hungarian has a bound of **O(n²m)** arithmetic operations, becoming **O(n³)** when `n=m`.

The `BigInteger` matrix requires **O(nm)** space. Arrays `u,v,p,way,minv,used` require **O(n+m)**; the output column list takes O(n). The O(nm) dual verification afterward does not change the overall bound.

`BigInteger` has variable-length integers: an addition/subtraction/comparison is not always O(1) in **bit length**. The bounds above count high-level arithmetic operations; actual runtime also depends on value magnitudes.

When optional mode adds n dummy columns, the matrix becomes `n×(m+n)`. Time is **O(n²(m+n))**, space **O(n(m+n))**. For **sparse** bipartite graphs with very few valid pairs, dense matrix storage may be unsuitable; min-cost flow or edge-list matching algorithms can be better.

## 14. Independent Testing via Brute Force

On small matrices, an independent oracle is **enumerating column assignments without repeats**:

~~~text
bruteFull(row, usedColumns, currentTotal):
    if row == n:
        update best min/max with currentTotal
        return

    for job from 0 to m-1:
        if job not in usedColumns:
            mark job
            bruteFull(row+1, usedColumns,
                      currentTotal + value[row][job])
            unmark job
~~~

For optional matching, add a branch at each row **leaving this person unmatched**, adding 0 without using a real column. The empty matching is always valid, so the optimal optional sum is **non-negative** when no minimum pairing constraint exists.

Verify all of the following:
- No two rows use the same real column.
- Full assignment uses exactly n real columns.
- Optional allows multiple `−1` entries without repeating real columns.
- Recomputed weight sum from the matrix equals `total`.
- Result matches the brute-force oracle.
- Hungarian duals are feasible and `primal == dual`.
- Rectangular matrices, negative costs, many tied cells, and extreme `long` values.
- Renaming/permuting columns does not alter the optimal sum.
- For full assignment, adding a constant K to all costs shifts the optimal sum by `nK`.
- If all scores are negative, optional mode can pick the empty matching.
- Input `n>m` must be rejected in full mode, while optional mode can still produce a matching.

### Guiding Test Matrix

| Data | Result |
|---|---|
| Classic 3×3 | min 5; columns `[1,0,2]` |
| Greedy trap 2×2 | min 4, not 101 |
| Rectangular 3×4 with negatives | min −4; columns `[1,0,3]` |
| Profit 3×3 | max full 23 |
| 2×2 matrix all cost 1 | min 2; multiple tied optima |
| All-negative 2×2 scores | max full −6, optional 0 |
| Score 3×2 | max optional 6; one person unmatched |
| One person, three jobs | Picks right min/max job |
| Two scores `Long.MAX_VALUE` | `BigInteger` max 18446744073709551614 |
| One cost `Long.MIN_VALUE` | No overflow |
| Full `n>m` | Reports infeasible input |
| Ragged rows or empty matrix | Reports invalid input |
| Forbidden person–job pairs | Do not use full-matrix code without modeling them |

If the problem asks only for the optimal sum or any optimal matching, when multiple optima tie **do not force an exact ID list match**. Check total and validity first; only assert exact IDs when a specific algorithm and tie-breaking rule are mandated.

## 15. Common Pitfalls

1. **Confusing maximum pair count with maximum total weight.**
2. **Confusing maximal matching with maximum matching.**
3. **Allowing people to be dropped when full matching is required** and returning an infeasible matching.
4. **Forcing full matching when dropping is allowed**, picking negative edges that lower total profit.
5. **Greedily choosing each row's minimum cost**, falling into the 101 vs. 4 trap.
6. **Failing to check used jobs**, assigning the same job to two people.
7. **Failing to distinguish `n<m` and `n>m`** in full assignment.
8. **Adding only one dummy column**, preventing multiple people from being left unmatched simultaneously.
9. **Treating `−1` as a real job**, when it denotes unmatched.
10. **Negating `Long.MIN_VALUE` directly**, causing overflow.
11. **Summing with unchecked `int`/`long`**, overflowing on large values.
12. **Treating negative costs as forbidden edges**, corrupting weight semantics.
13. **Replacing forbidden edges with `Long.MAX_VALUE`** and trusting the algorithm will definitely avoid them.
14. **Applying Hungarian to non-bipartite graphs**, missing the blossom algorithm.
15. **Using Hungarian for jobs with capacity >1** without adapting the model.
16. **Failing to check for ragged matrices**, misreading column counts.
17. **Initializing `minv` to 0** when slack is unknown, preventing proper updates.
18. **Updating `minv[j]` without updating `way[j]`**, corrupting augmenting-path trace.
19. **Not rotating the matching along the augmenting path**, leaving a row jobless.
20. **Confusing `p[j]` as the column of row j**, when `p[j]` is the row at column j.
21. **Omitting potential updates by `Δ`**, breaking tightness/duality conditions.
22. **Flipping signs wrong when converting min to max**, optimizing the wrong direction.
23. **Assuming equal weights guarantee multiple optimal matchings**, ignoring remaining constraints.
24. **Thinking deterministic tie-breaking proves solution uniqueness**, when it merely selects one solution.
25. **Thinking max-weight optional also maximizes pair count**, confusing it with the lexicographic objective.
26. **Ignoring O(nm) memory** when only a few valid pairs exist.
27. **Failing to cross-check actual sum from `columns` against `total`**, missing traceback bugs.
28. **Skipping dual potential verification**, losing a strong optimality certificate.
29. **Testing only square positive-cost matrices**, missing negatives, rectangular shapes, and dummy jobs.
30. **Asserting column IDs match one unique solution** when ties exist.

## 16. Self-Check Questions

**Question 1.** How does weighted matching differ from maximum-cardinality matching?

**Answer:** One optimizes total score, while the other maximizes edge count. With negative scores and optional matching allowed, their optima can differ.

**Question 2.** When does a full left assignment exist on a complete n×m matrix?

**Answer:** When `n≤m`. Each person gets a distinct column; `m−n` columns remain unused.

**Question 3.** Why does greedy fail on `[[1,2],[2,100]]`?

**Answer:** Greedy can return `1+100=101`, whereas swapping columns for both rows achieves `2+2=4`.

**Question 4.** What is the role of augmenting paths in Hungarian?

**Answer:** Moving matched rows to different columns along an alternating path to make room for a new row without column collisions.

**Question 5.** What is reduced cost?

**Answer:** \(r_{ij}=c_{ij}-u_i-v_j\). It is non-negative for feasible dual potentials; tight edges have reduced cost 0.

**Question 6.** Why can `u_i` be initialized to the row minimum?

**Answer:** Because with `v_j=0`, `u_i+v_j≤c_ij` holds for all j, even when `c_ij` is negative.

**Question 7.** Why does primal sum equal to dual sum prove optimality?

**Answer:** Feasible dual sum is a lower bound on every full assignment. The matching achieves that exact lower bound, so no cheaper assignment exists.

**Question 8.** How do you maximize total score while still matching everyone?

**Answer:** Negate scores into costs, solve min-cost Hungarian, then negate the total. Use `BigInteger` to avoid overflow when a score equals `Long.MIN_VALUE`.

**Question 9.** Why does max-weight optional need n dummy columns?

**Answer:** Because all n people might go unmatched, whereas each column can be used at most once.

**Question 10.** When can all-negative scores give an optimal total of 0?

**Answer:** When leaving people unmatched is allowed; the empty matching has sum 0. Full matching may force a negative sum.

**Question 11.** With three people and two jobs, can full `minCost` be called?

**Answer:** No; at least three real jobs are needed. Optional matching with dummy columns can handle it.

**Question 12.** Does Hungarian here automatically understand forbidden pairs?

**Answer:** No, every cell is treated as a valid pair. Missing edges must be modeled explicitly using an algorithm capable of handling them.

**Question 13.** Can weighted matching on non-bipartite graphs be solved directly by Hungarian?

**Answer:** Not directly. Weighted blossom or a general matching method may be needed.

**Question 14.** What is the complexity of rectangular n×m Hungarian?

**Answer:** `O(n²m)` arithmetic operations for `n≤m`; `O(n³)` for square matrices. Optional has `m+n` columns, so `O(n²(m+n))`.

**Question 15.** What issue does `BigInteger` solve?

**Answer:** Negating `Long.MIN_VALUE` and adding/subtracting potentials/total weights without `long` overflow.

**Question 16.** If multiple matchings share the optimal total, how should tests validate results?

**Answer:** Verify the optimal total and validity of the matching; enforce a single ID list only when a specific tie-breaking rule is required.

**Key takeaway:** The assignment problem is **weighted bipartite matching** constrained to cover all people. Hungarian uses **augmenting paths, potentials, and reduced costs** to solve full assignment in `O(n²m)`. For maximization, negate scores; if leaving people unmatched is permitted, add **n zero-score dummy columns**. Always distinguish cardinality from weight, negative costs from forbidden edges, full from optional, and bipartite assignment from general-graph matching.
