# Hungarian Algorithm

The **Hungarian algorithm (Kuhn–Munkres)** solves the **weighted assignment problem**: each person, machine, or task on one side must be paired with **exactly one** entity on the opposite side, with no entity used more than once, such that **total cost is minimized** or **total benefit is maximized**.

Within **Matching and Assignment**, this is the central technique when optimizing **total weight of a bipartite matching**, unlike merely asking **how many pairs** as in unweighted matching.

A standard formulation:

- There are n workers and m jobs.
- The cost of assigning worker i to job j is **cost[i][j]**.
- Each worker must receive **exactly one job**.
- Each job is assigned to **at most one worker**.
- We must **minimize total cost**.
- In the rectangular-matrix version used here, **n ≤ m**, meaning enough jobs exist by count; some worker–job pairs may still be **forbidden**, making the problem infeasible.

If n=m and all pairs are valid, this is the **square assignment problem**. If n<m, some jobs are allowed to go **unused**.

The Hungarian algorithm optimizes globally rather than picking the cheapest cell row by row. The version presented here uses **potentials** and **augmenting paths**, running in **O(n²m)** for `n≤m` with a pre-stored cost matrix, and **O(n³)** when `n=m`. The Java 17+ program uses **`BigInteger`** arithmetic to handle negative costs, `Long.MIN_VALUE`, and totals exceeding `long`, while supporting **forbidden** pairs.

## 1. Weighted Bipartite Matching Model

Given two disjoint sets:

- **L**: n left vertices, e.g., workers.
- **R**: m right vertices, e.g., jobs.

A valid edge `(i,j)` indicates i can be assigned to j at cost cᵢⱼ. A **matching** is a set of edges in which no two edges share a left vertex or share a right vertex.

A **left-full matching** is a matching with exactly n edges: **every left vertex is matched**, and each right vertex is used at most once.

We want to choose n pairs so as to:

**min Σ cᵢⱼ over chosen pairs (i,j).**

Using binary variables xᵢⱼ:

~~~text
Minimize   sum_i sum_j  c[i][j] * x[i][j]

subject to:
    sum_j x[i][j] = 1        for each row i
    sum_i x[i][j] <= 1       for each column j
    x[i][j] in {0,1}
    x[i][j] = 0 if pair (i,j) is forbidden
~~~

If n=m and every row is matched, the edge count equals m so every column is also used exactly once.

### Easily Confused Terms

- **Maximum cardinality matching:** largest number of pairs, ignoring cost.
- **Minimum-cost full assignment:** every row must be paired, minimum total cost.
- **Maximum-weight assignment:** every row paired, maximum total benefit.
- **Minimum-cost maximum matching:** if all rows cannot be paired, prioritize maximum pair count first and minimize cost among those; this is **not automatically** the return contract of the Hungarian code in this lesson.

The program here returns **IMPOSSIBLE** when no way exists to match **all rows**, instead of silently returning a smaller matching.

## 2. Classic 3×3 Matrix Example

Consider the cost matrix:

| Worker | Job 1 | Job 2 | Job 3 |
| --- | ---: | ---: | ---: |
| A | 4 | 1 | 3 |
| B | 2 | 0 | 5 |
| C | 3 | 2 | 2 |

We choose one column per row with no repeated columns. One plan:

- A → Job 2: cost **1**.
- B → Job 1: cost **2**.
- C → Job 3: cost **2**.

Total **1+2+2=5**.

Another plan is A→1, B→2, C→3, totaling **4+0+2=6**, which is worse.

The Hungarian output for this example is:

~~~text
Square min: cost=5, jobs=[2, 1, 3]
~~~

Here **`jobs[i]`** is the **1-based** job number assigned to worker `i+1`. Array **[2,1,3]** is not a chronological schedule; it is a **per-row assignment mapping**.

### Why Not Simply Pick the Minimum of Each Row?

Worker A is cheapest on Job 2; B is also cheapest on Job 2. Both cannot be assigned to the same job. The algorithm must resolve column contention, potentially **revising earlier choices** to lower total cost.

## 3. Row-by-Row Greedy Can Fail Badly

Matrix:

~~~text
          Job 1   Job 2
Worker 1     1       2
Worker 2     1     100
~~~

Processing row by row and taking the cheapest remaining free job:

1. Worker 1 picks Job 1 at cost 1.
2. Worker 2 only has Job 2 left at cost 100.

Total **101**.

Optimal plan:

1. Worker 1 takes Job 2 at cost 2.
2. Worker 2 takes Job 1 at cost 1.

Total **3**.

This is the fundamental nature of global assignment: a good choice for the current row may steal a **crucial** choice from a later row.

**No general greedy proof exists** for "each row takes the cheapest unused cell". Hungarian overcomes this by extending and rearranging the matching along augmenting paths.

## 4. Mathematical View: Optimal Matching and Duality

For minimization, introduce two sets of **potentials**:

- uᵢ associated with row i.
- vⱼ associated with column j.

A dual feasible solution for `n≤m` satisfies:

**uᵢ + vⱼ ≤ cᵢⱼ** on every **allowed** pair,

and we may enforce **vⱼ≤0** for columns constrained by "used at most once". uᵢ is unconstrained in sign.

When dual constraints hold, the expression:

**Σuᵢ + Σvⱼ**

is a **lower bound** on the cost of any full assignment.

### Proof of the Lower Bound

For any valid assignment, `cᵢ,assigned(i) ≥ uᵢ+v_assigned(i)`. Summing over i:

**total ≥ Σuᵢ + Σ(vⱼ of used columns).**

Unused columns have `vⱼ≤0`, so the sum of v over used columns is **at least** the sum of v over all columns. Hence:

**total ≥ Σuᵢ + Σvⱼ**.

If an assignment and dual potentials achieve a value equal to this lower bound, that assignment **is optimal**.

### Reduced Cost and Tight Edges

Define **`reducedCost(i,j)=cᵢⱼ−uᵢ−vⱼ`**.

A pair with `reducedCost = 0` is called a **tight edge**. Hungarian adjusts potentials to create more tight edges, then increases the number of matched rows via augmenting paths.

When costs can be negative, initializing all potentials to 0 **is not necessarily globally dual-feasible**. The shortest-augmenting-path Hungarian version presented here adjusts potentials while inserting rows one by one into the matching; do not claim all dual constraints already hold at initialization.

## 5. How Do Augmenting Paths Modify the Matching?

Suppose some rows are already matched to columns. For a new row i:

- If a free column is reachable directly via an allowed edge, match i to that column.
- If the desired column is held by another row, we can **move that row** to another column, yielding the old column to i.
- An alternating chain of **non-matching edges** and **matching edges** is called an **augmenting path**.

In the 2×2 example above:

~~~text
Before:
Worker 1 -> Job 1 (cost 1)
Worker 2 has no job

Augmenting path:
Worker 2 -> Job 1 -> Worker 1 -> Job 2

After flipping edges on augmenting path:
Worker 2 -> Job 1 (cost 1)
Worker 1 -> Job 2 (cost 2)
Total = 3
~~~

Pairs increase from 1 to 2, even though Worker 1's prior match had to change.

In weighted Hungarian, we do not pick arbitrary augmenting paths: **potentials and slack values** guide the search toward an augmenting path with optimal adjusted cost.

## 6. Two Common Ways to Describe Hungarian

Two common exposition styles exist:

1. **Row/column reduction and zero covering:** on square matrices, subtract row/column minima, pick zeros in distinct columns; if fewer than n, adjust the matrix via covering lines.
2. **Potentials + augmenting paths:** grow the matching step by step, using reduced costs and slacks to find a free column, then rotate the matching.

Both reflect the same principle of dual optimality and matching on tight edges.

This lesson uses the **potentials approach**, which is cleaner to write clearly for:

- `n×m` matrices with **n≤m**.
- Negative costs.
- Forbidden pairs.
- Minimization or maximization via sign negation.
- Large integers without overflow.

### When Is Row/Column Reduction Easier to Picture?

When illustrating **small square matrices without forbidden pairs**, taking row/column minima and circling zeros gives great visual intuition. However, when implementing missing edges or huge arithmetic, one must carefully manage INF sentinels and additions/subtractions. The potentials approach skips **forbidden pairs** directly.

## 7. Arrays `p`, `way`, `minv`, and `used`

This Hungarian version uses **1-based** internal indices and adds a **dummy column 0** to unify augmenting-path search.

Notation:

| Data | Meaning |
| --- | --- |
| **u[i]** | Potential of row i |
| **v[j]** | Potential of column j |
| **p[j]** | Row currently matched to column j, or 0 if column j is free |
| **p[0]** | New row currently being inserted into the matching |
| **way[j]** | Previous column in the augmenting path for traceback |
| **minv[j]** | Best known slack to reach column j from the active row set |
| **used[j]** | Whether column j has entered the augmenting-path tree |
| **j0** | Current column during expansion |
| **j1** | New column with minimum slack to pick next |

Each time a row i is added:

1. Set **`p[0]=i`**.
2. Reinitialize `minv` and `used` for this row's pass.
3. Start at **`j0=0`**.
4. At each step, row **`i0=p[j0]`** is the row expanding column choices.
5. For each unused column j with valid pair `i0–j`, compute:

   **`cur = c[i0][j]−u[i0]−v[j]`**.

6. If `cur` beats the current slack, update **`minv[j]`** and **`way[j]=j0`**.
7. Pick column `j1` with smallest `minv`, set **`delta=minv[j1]`**, and update potentials to reduce slacks.
8. If `p[j1]≠0`, that column is occupied; keep expanding from its matched row.
9. If `p[j1]=0`, a **free column** is reached; trace `way` to **flip the augmenting path**, inserting row i into the matching.

After n passes, if each pass finds a free column, we obtain a full assignment of n pairs.

### Why Is `p[0]` Important?

Column 0 is a **dummy starting point** for augmenting paths; it is not a real job and **never appears in the final result**. `p[0]` holds the new row to match, while `v[0]` participates in the algorithm's potential-update formula.

## 8. Updating Slacks and Potentials Accurately

During an augmenting-path search, choose:

**`delta = min(minv[j])`** over unused columns with known slack.

Then:

- For all used columns j: **`u[p[j]] += delta`**, **`v[j] -= delta`**.
- For all unused columns j with known `minv`: **`minv[j] -= delta`**.

This turns at least one minimum slack to 0, bringing another column into the expandable tight region without losing optimality of the partial matching.

**`delta` can be negative in early steps** when original inputs have negative costs. That is not a bug: reduced costs and potentials are adjusted with exact arithmetic.

If using `long`, potential additions/subtractions must not overflow. The Java code uses **`BigInteger`**, and forbidden cells use **`null`**, rather than substituting a huge integer.

### Flipping the Augmenting Path via `way[]`

Once `j0` reaches a free column, execute:

~~~text
repeat:
    j1 = way[j0]
    p[j0] = p[j1]
    j0 = j1
until j0 == 0
~~~

This walks backward along predecessor columns, shifting the row matched at `j1` to `j0`, and finally placing the new row `p[0]` into the appropriate column.

The matching then grows by **1** pair. Every row matches one column and every column holds at most one row.

## 9. Complete Procedure: Hungarian for `n≤m`

Pseudocode, skipping forbidden pairs:

~~~text
HungarianMin(cost[n][m]):
    require n <= m
    u[0..n] = 0
    v[0..m] = 0
    p[0..m] = 0
    way[0..m] = 0

    for i = 1 .. n:
        p[0] = i
        minv[1..m] = UNSET
        used[0..m] = false
        j0 = 0

        do:
            used[j0] = true
            i0 = p[j0]
            delta = UNSET
            j1 = NONE

            for j = 1 .. m:
                if used[j]:
                    continue
                if cost[i0][j] is allowed:
                    cur = cost[i0][j] - u[i0] - v[j]
                    if minv[j] UNSET or cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0

                if minv[j] SET and
                   (delta UNSET or minv[j] < delta):
                    delta = minv[j]
                    j1 = j

            if j1 == NONE:
                return IMPOSSIBLE

            for j = 0 .. m:
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else if minv[j] SET:
                    minv[j] -= delta

            j0 = j1
        while p[j0] != 0

        repeat:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
        until j0 == 0

    return assignment described by p[1..m]
~~~

The pseudocode uses 1-based row/column indices. In Java, the input matrix is 0-based, so reading via `p[j]` subtracts 1 when indexing rows.

## 10. O(n²m) Cost: Avoiding `n!` Enumeration

With n rows and m columns, `n≤m`:

- There are **n matching increments**, adding one row each time.
- On the i-th row addition, at most **`i−1` columns are occupied**, so reaching a free column inspects at most **O(i)** expansion steps.
- Each step scans up to **m columns** to update slacks and find `delta`.
- Summing over rows: **O(m Σᵢ₌₁ⁿ i) = O(n²m)**.

If `n=m=k`, this gives **O(k³)**.

Auxiliary memory of the algorithm:

- `u`: O(n).
- `v, p, way, minv, used`: O(m).
- Assignment output: O(n).

That is **O(n+m) auxiliary space**, **excluding the O(nm) cost matrix**.

Because the code uses `BigInteger`, distinguish:

- **O(n²m)** is the count of add/subtract/compare operations in the basic arithmetic model.
- Actual `BigInteger` runtime depends on bit length.
- Storing an extra `BigInteger` matrix converted from `Long[][]` also uses O(nm) references and objects; very large datasets may need a primitive `long` version with proved overflow bounds.

### Compared to Brute Force

If all pairs are valid, the number of assignments when `n≤m` is:

**`m·(m−1)·...·(m−n+1) = m!/(m−n)!`**.

Enumerating all assignments is exponential/factorial, suited only as an **oracle on tiny data**. Hungarian reduces runtime to polynomial.

## 11. Rectangular Matrices: Fewer Workers Than Jobs

Example `n=3, m=4`:

| Worker | Job 1 | Job 2 | Job 3 | Job 4 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 7 | 3 | 6 | 9 |
| 2 | 9 | 8 | 4 | 5 |
| 3 | 6 | 5 | 3 | 7 |

An optimal assignment:

- Worker 1 → Job 2, cost 3.
- Worker 2 → Job 4, cost 5.
- Worker 3 → Job 3, cost 3.

Total **11**; Job 1 goes unused.

~~~text
Rectangular min: cost=11, jobs=[2, 4, 3]
~~~

Not every column has to be used. The "at most one row per column" constraint allows surplus jobs.

### What If `n>m`?

You cannot match **every row to a distinct column** if rows exceed columns. The code in this lesson **rejects `n>m`** instead of returning a misleading answer.

Ways to adapt the problem:

- If **every job** must be assigned with surplus workers, **transpose the matrix**: treat jobs as the smaller side to saturate, then map results back.
- If workers may go unassigned, add **dummy jobs** with well-defined costs/penalties. Each dummy column still takes at most one row. Enough columns must exist to cover all rows.
- If **maximum-cardinality matching** on a sparse graph is needed, run an appropriate algorithm such as **Hopcroft–Karp** before optimizing weights.
- If both maximum pairs and minimum cost are required, formulate the exact **lexicographic** objective; min-cost max-flow is another option.

**Do not arbitrarily add cost-0 dummies** if leaving a worker idle incurs a penalty or is forbidden.

## 12. Forbidden Cells: Why Avoid Arbitrary `INF`?

In real assignment problems, some worker–job pairs are **invalid** — for instance lacking certifications, incompatible machines, or scheduling conflicts.

Distinguish:

- A cell with a valid, albeit very large, cost.
- A **missing edge** in the bipartite graph.

The code uses **`Long[][]`**, where:

- A valid `Long` value: an assignable pair.
- **`null`**: a forbidden pair.

During Hungarian, we **skip `null` pairs** rather than assigning them `10⁹` or `Long.MAX_VALUE`.

### Why Not Use a Finite `INF`?

If valid costs are very large, an arbitrary `INF` might be **cheaper than a valid edge**, causing the algorithm to pick a forbidden pair. Moreover, computing reduced costs by subtracting potentials from `INF=Long.MAX_VALUE` can **overflow**.

With `null`, there is no edge to relax, eliminating both risks.

### Full Matching May Not Exist Even When `m≥n`

Example:

~~~text
Worker 1: Job 1 allowed, Job 2 forbidden
Worker 2: Job 1 allowed, Job 2 forbidden
~~~

Both workers share **only one** valid job. Column count `m=2` looks large enough by count, yet both rows cannot be matched. The result must be **IMPOSSIBLE**.

**Hall's condition:** in a bipartite graph, a matching covering all n left vertices exists iff **for every subset S of the left side, its neighbor set `N(S)` has at least `|S|` right vertices**.

Above, `S={Worker 1, Worker 2}` has only `N(S)={Job 1}`, so `|N(S)|=1<2`. No full assignment exists.

### Infeasibility Signal in Hungarian Code

If during an augmenting-path search **no unused column has finite slack**, `j1` remains `−1`. The alternating tree cannot expand to reach a free column; the code returns **IMPOSSIBLE**.

That is a conclusion about **ability to match all rows**, not an "infinite optimal cost" to do arithmetic with.

## 13. Maximizing Total Benefit via Negation

If `benefit[i][j]` is profit and we must **maximize total benefit**, convert to min-cost:

**`transformedCost[i][j] = −benefit[i][j]`**.

Among all matchings with the same count n of pairs:

**`min Σ(−benefit) ⇔ max Σ benefit`**.

Forbidden cells stay forbidden, never turned into numbers.

### Why Not Complement Against Some Constant `M`?

Another method is **`M−benefit`**, which requires picking `M` and checking overflow. Direct negation is simpler when using **`BigInteger`**.

If a benefit equals `Long.MIN_VALUE`, computing `−Long.MIN_VALUE` in `long` overflows because its positive magnitude exceeds `Long.MAX_VALUE`. The code converts to `BigInteger` first before calling **`negate()`**, avoiding the bug.

Once Hungarian selects the best matching on negated costs, the program **sums the original values** to print the true total benefit, not a negated total.

### Maximization Example

Classic 3×3 matrix:

~~~text
Benefit:
4 1 3
2 0 5
3 2 2
~~~

Maximizing gives an assignment:

- Row 1 → col 1: 4.
- Row 2 → col 3: 5.
- Row 3 → col 2: 2.

Total **11**.

~~~text
Square max: cost=11, jobs=[1, 3, 2]
~~~

In the output, the word **`cost`** is the generic label for the input quantity in both MIN and MAX modes; in MAX mode it represents the **maximized total benefit**.

## 14. Complete Java 17+ Program

The program below:

- Accepts **`Long[][] cost`** with n rows, m columns, **`n≤m`**.
- `null` cells mean forbidden pairs.
- Supports **`Objective.MIN`** and **`Objective.MAX`**.
- Uses **`BigInteger`** to add/subtract and store potentials and slacks without overflow.
- Returns **`Result(feasible, total, jobByWorker)`**.
- For feasible assignments, **`jobByWorker[i]`** is the **1-based** job column for worker `i+1`.
- When no full matching exists, returns **IMPOSSIBLE**, never returning a partial assignment.
- With **0 rows**, returns empty assignment and total 0; if rows exist, column count must be **`≥ row count`**.
- Keeps tie-breaking deterministic via ascending column scan and strict-less updates.

**Exact filename:** `HungarianAssignmentDemo.java`

~~~java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;

public class HungarianAssignmentDemo {

    enum Objective {
        MIN, MAX
    }

    record Result(boolean feasible, BigInteger total,
                  int[] jobByWorker) {

        String describe() {
            if (!feasible) {
                return "IMPOSSIBLE";
            }
            return "cost=" + total
                    + ", jobs=" + Arrays.toString(jobByWorker);
        }
    }

    static Result solve(Long[][] input, Objective objective) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(objective, "objective");

        int n = input.length;

        // No workers: the empty assignment is feasible.
        if (n == 0) {
            return new Result(true, BigInteger.ZERO, new int[0]);
        }

        Objects.requireNonNull(input[0], "row 1");
        int m = input[0].length;

        if (m < n) {
            throw new IllegalArgumentException(
                    "Need at least n distinct jobs (n <= m)");
        }

        // Convert to exact integer costs; null means forbidden.
        BigInteger[][] cost = new BigInteger[n][m];
        for (int i = 0; i < n; i++) {
            Objects.requireNonNull(input[i], "row " + (i + 1));

            if (input[i].length != m) {
                throw new IllegalArgumentException(
                        "Cost matrix must be rectangular");
            }

            for (int j = 0; j < m; j++) {
                Long value = input[i][j];
                if (value != null) {
                    BigInteger x = BigInteger.valueOf(value);
                    cost[i][j] = objective == Objective.MAX
                            ? x.negate() : x;
                }
            }
        }

        // Hungarian algorithm: 1-based rows/columns plus column 0.
        BigInteger[] u = new BigInteger[n + 1];
        BigInteger[] v = new BigInteger[m + 1];
        Arrays.fill(u, BigInteger.ZERO);
        Arrays.fill(v, BigInteger.ZERO);

        int[] p = new int[m + 1];
        int[] way = new int[m + 1];

        for (int i = 1; i <= n; i++) {
            p[0] = i;

            // null slack means no allowed route to this column yet.
            BigInteger[] minv = new BigInteger[m + 1];
            boolean[] used = new boolean[m + 1];
            int j0 = 0;

            do {
                used[j0] = true;
                int i0 = p[j0];

                BigInteger delta = null;
                int j1 = -1;

                for (int j = 1; j <= m; j++) {
                    if (used[j]) {
                        continue;
                    }

                    BigInteger cij = cost[i0 - 1][j - 1];

                    if (cij != null) {
                        BigInteger reduced = cij
                                .subtract(u[i0])
                                .subtract(v[j]);

                        if (minv[j] == null
                                || reduced.compareTo(minv[j]) < 0) {
                            minv[j] = reduced;
                            way[j] = j0;
                        }
                    }

                    if (minv[j] != null
                            && (delta == null
                            || minv[j].compareTo(delta) < 0)) {
                        delta = minv[j];
                        j1 = j;
                    }
                }

                // Hall condition fails: no full row assignment.
                if (j1 == -1) {
                    return new Result(false, null, new int[0]);
                }

                for (int j = 0; j <= m; j++) {
                    if (used[j]) {
                        u[p[j]] = u[p[j]].add(delta);
                        v[j] = v[j].subtract(delta);
                    } else if (j > 0 && minv[j] != null) {
                        minv[j] = minv[j].subtract(delta);
                    }
                }

                j0 = j1;
            } while (p[j0] != 0);

            // Augment along the recorded alternating path.
            do {
                int j1 = way[j0];
                p[j0] = p[j1];
                j0 = j1;
            } while (j0 != 0);
        }

        int[] jobByWorker = new int[n];
        BigInteger originalTotal = BigInteger.ZERO;

        for (int j = 1; j <= m; j++) {
            if (p[j] != 0) {
                int row = p[j] - 1;
                jobByWorker[row] = j;  // 1-based job number
                originalTotal = originalTotal.add(
                        BigInteger.valueOf(input[row][j - 1]));
            }
        }

        return new Result(true, originalTotal, jobByWorker);
    }

    static void show(String label, Objective objective,
                     Long[][] cost) {
        Result result = solve(cost, objective);
        System.out.println(label + ": " + result.describe());
    }

    public static void main(String[] args) {

        Long[][] square = {
            {4L, 1L, 3L},
            {2L, 0L, 5L},
            {3L, 2L, 2L}
        };
        Long[][] rectangular = {
            {7L, 3L, 6L, 9L},
            {9L, 8L, 4L, 5L},
            {6L, 5L, 3L, 7L}
        };

        show("Square min", Objective.MIN, square);
        show("Rectangular min", Objective.MIN, rectangular);

        show("Negative min", Objective.MIN, new Long[][] {
            {-5L, 0L, 4L},
            {3L, -1L, 2L},
            {2L, 1L, -3L}
        });

        show("Forbidden feasible", Objective.MIN,
                new Long[][] {
                    {1L, null, 5L},
                    {null, 2L, 3L}
                });

        show("Forbidden impossible", Objective.MIN,
                new Long[][] {
                    {1L, null},
                    {2L, null}
                });

        show("All equal", Objective.MIN, new Long[][] {
            {0L, 0L, 0L},
            {0L, 0L, 0L}
        });

        show("One row", Objective.MIN, new Long[][] {
            {10L, -7L, 4L}
        });

        show("Reassignment chain", Objective.MIN,
                new Long[][] {
                    {1L, 2L},
                    {1L, null}
                });

        show("Square max", Objective.MAX, square);
        show("Rectangular max", Objective.MAX, rectangular);

        show("Extreme min", Objective.MIN, new Long[][] {
            {Long.MIN_VALUE, 5L},
            {7L, Long.MIN_VALUE}
        });

        show("Extreme max", Objective.MAX, new Long[][] {
            {Long.MAX_VALUE, 0L},
            {0L, Long.MAX_VALUE}
        });

        show("Empty", Objective.MIN, new Long[][] {});
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 HungarianAssignmentDemo.java
java HungarianAssignmentDemo
~~~

**Program output:**

~~~text
Square min: cost=5, jobs=[2, 1, 3]
Rectangular min: cost=11, jobs=[2, 4, 3]
Negative min: cost=-9, jobs=[1, 2, 3]
Forbidden feasible: cost=3, jobs=[1, 2]
Forbidden impossible: IMPOSSIBLE
All equal: cost=0, jobs=[1, 2]
One row: cost=-7, jobs=[2]
Reassignment chain: cost=3, jobs=[2, 1]
Square max: cost=11, jobs=[1, 3, 2]
Rectangular max: cost=23, jobs=[4, 1, 2]
Extreme min: cost=-18446744073709551616, jobs=[1, 2]
Extreme max: cost=18446744073709551614, jobs=[1, 2]
Empty: cost=0, jobs=[]
~~~

### Notable Implementation Details

**`Long[][]` instead of `long[][]`:** represents forbidden pairs with `null` without numeric `INF`. When data is large and all cells are valid, **`long[][]`** saves RAM, requiring an appropriate overload or preprocessing.

**Negation on `BigInteger`:** MAX mode handles `Long.MIN_VALUE` safely because `BigInteger.negate()` never overflows.

**`minv[j]==null`:** means no valid path/pair has reached column j in the current augmentation pass. When no column has a valid slack, returns `IMPOSSIBLE` instead of fabricating a fake matching.

**Dummy column 0:** `p[0]=i` initializes the new row. It must never appear in `jobByWorker`.

**Do not subtract `long` costs to compare:** potential arithmetic uses `BigInteger`. Even when writing a `long` comparator, never subtract two weights due to overflow.

**`jobByWorker` uses 1-based job IDs:** convenient for comparing with 1-indexed job tables. Java arrays remain 0-based for rows, so worker 1 is read at `jobByWorker[0]`.

**Non-unique results:** when multiple optimal assignments exist (e.g., all costs 0), column scan order picks a deterministic result. Another implementation may return a different optimal matching, so QA should prioritize **total cost and assignment validity**, rather than insisting on one exact `jobs` sequence.

## 15. Detailed Analysis of Examples with Forbidden Pairs

Consider:

~~~text
          Job1   Job2   Job3
Worker1     1    X       5
Worker2     X     2      3

X = forbidden
~~~

A full assignment exists:

- Worker1 → Job1, cost 1.
- Worker2 → Job2, cost 2.

Total 3.

Even with missing edges, the algorithm works because augmenting paths to free columns exist through valid pairs.

Conversely:

~~~text
          Job1   Job2
Worker1     1    X
Worker2     2    X
~~~

Only Job1 is usable, while both rows must take a job. No full matching exists.

### Failure of Replacing `X` with `BIG_M`

Suppose `X` is replaced by a large finite number. Standard Hungarian will still try to match both rows; it may "pick" an `X` cell for lack of alternatives and return a huge cost.

If the program fails to check whether the assignment used a forbidden cell, the result is **fundamentally wrong**. Using `null` and augmenting-path checks ensures `IMPOSSIBLE` is returned accurately.

### If the Problem Asks to Match as Many Pairs as Possible

When no full matching exists and we want the **maximum number of pairs**, the objective has changed. **Hopcroft–Karp** finds a maximum-cardinality matching. If cost must also be minimized among maximum-cardinality matchings, further optimization (such as min-cost max-flow) is needed; do not treat the `IMPOSSIBLE` output of a full-assignment solver as the entire answer.

## 16. From Hungarian to Assignment with Additional Constraints

Standard Hungarian fits when each row needs one column, each column takes at most one row, and total cost is the sum of chosen cells.

If the problem has other constraints, check whether it can be reduced to standard assignment.

### Multiple Slots per Job

Suppose Job A accepts up to 3 workers. You can create **three column copies of A** if the slot count is small and slots share identical costs, then run Hungarian on the expanded columns.

However, cloning can widen the matrix significantly; if capacities are large, min-cost flow on a bipartite network is usually preferable.

### Workers Allowed to Remain Unassigned

You can add enough **dummy jobs** so every row still gets a column. Costs to dummy jobs must reflect the model:

- 0 if leaving idle is free.
- A specific penalty if leaving unassigned incurs a fine.
- Forbidding dummy jobs for specific workers who must receive real jobs.

Never automatically add cost-0 dummies when the user/problem forbids leaving workers unassigned.

### Assignment with Validity Preprocessing

Use `null` in cells failing eligibility checks such as skills, deadlines, or compatibility.

If conditions depend **simultaneously on multiple chosen pairs** (e.g., two workers cannot be in the same group), it is no longer an independent per-cell assignment and standard Hungarian cannot solve those interacting constraints automatically.

### Multi-Objective Optimization

To prioritize **pair count first, cost second**, or load balancing, define priority order explicitly. Blending everything into one cost via a constant `M` is safe only with a proved bound ensuring the higher-priority objective cannot be overturned by the lower-priority one.

## 17. Complexity Compared to Other Matching Algorithms

| Problem | Typical Tool | Remarks |
| --- | --- | --- |
| Bipartite, maximize **pair count** only | Augmenting DFS / Hopcroft–Karp | Does not optimize weights |
| Bipartite, **cost** per pair, must cover all rows | Hungarian | `O(n²m)` for `n≤m`, `O(n³)` if square |
| Weighted pairing with arbitrary arc/column capacities | Min-cost flow | More flexible model, may take more operations |
| Matching on **non-bipartite** graphs | Blossom and variants | Assignment-form Hungarian does not apply directly |
| Balancing/optimizing complex logic constraints | ILP / CP-SAT or specialized model | No longer standard assignment |
| Exhaustive assignment search | DFS / backtracking | Only for tiny n, m or special pruning |

**Do not confuse Hungarian with unweighted Kuhn DFS matching.** The two may be taught side by side in bipartite matching, yet their objectives and weight handling differ.

**Do not confuse Hungarian with general-graph shortest-path algorithms.** The potentials version uses costed augmenting paths, yet solves the very specific bipartite assignment structure.

### Why Does Hungarian Usually Fit Dense Matrices?

The `O(n²m)` implementation scans many columns each pass, fitting problems whose data already forms an **`n×m` cost matrix**, where most pairs are valid and `n,m` are moderate.

If valid edges are very sparse relative to `n·m`, weighted matching via **min-cost flow on adjacency lists** can use less memory by avoiding the full matrix. Hungarian still works with `null`, though memory efficiency drops when m is huge.

## 18. Independent Test Suite via Brute Force

To QA Hungarian, do not merely compare output against a second Hungarian implementation, as both might share a potential-update or indexing bug.

For `n≤5, m≤7`, use **assignment-enumerating DFS** as an oracle:

1. Pick a valid column for the first row.
2. Mark that column used.
3. For the next row, try every unused column with non-null cost.
4. Once all n rows are matched, compute the sum.
5. For MIN take the smallest sum; for MAX take the largest sum.
6. If no full n-row assignment exists, the oracle returns `IMPOSSIBLE`.

This reference algorithm **uses no potentials, `minv`, or augmenting paths**, making it mechanically independent.

### Checking the Full Matching Result

For every feasible Hungarian result:

- **`jobByWorker`** has **exactly n numbers**.
- Every job is in `1..m`.
- No two workers share the same job.
- No `null` cell is chosen.
- Sum of costs of chosen pairs **exactly equals `total`**.
- `total` equals the minimum/maximum found by the brute-force oracle.

For infeasible results, the oracle must confirm no full assignment exists.

### Key Edge Cases

| Case | What to Verify |
|---|---|
| `n=0` | Empty assignment, cost 0 |
| `n=1`, multiple columns | Picks the single best column |
| `n=m`, all cells valid | Optimal weighted perfect matching |
| `n<m` | Matches all rows, leaves some columns free |
| Forbidden cell via `null` | Never picks forbidden pairs |
| No full matching exists | `IMPOSSIBLE` |
| Tied costs | Multiple optimal matchings possible |
| All costs negative | No non-negativity assumption used |
| MAX objective | Negates properly, prints original sum |
| `Long.MIN_VALUE` in MAX mode | No overflow on negate |
| Total cost exceeds `long` | `BigInteger` prints exact sum |
| A row has only one valid job | Mandatory choice preserved |
| Rows contending for one column | May need to rotate old matching |
| `m<n` | Input violates solver contract |

**QA note:** a `jobs` sequence differing from the oracle's can still be right when multiple optimal assignments exist. Treat it as wrong only if the mapping is invalid or total cost fails to reach optimum.

## 19. Proof of Why Hungarian Ideas Work

A full proof of Hungarian typically rests on **linear programming duality** and **complementary slackness**. The core can be understood via three invariants.

### Invariant 1: The Matching Is Always Valid

`p[j]` holds at most one row per column. When an augmenting path ends at a free column, flipping edges along the path merely **shifts each row to another column**, never putting two rows in the same column.

After inserting row i, pair count grows by exactly 1. After n successful passes, all n rows are matched.

### Invariant 2: Slacks Guide Potential Adjustments

While trying to match a new row, `minv[j]` records the **smallest known cost adjustment** to reach an unvisited column from the active row/column tree.

Choosing the smallest `delta` and updating potentials opens at least one new tight edge without losing optimality of the partial matching. The updates match shortest steps in the alternating graph.

If no new usable column exists at the end of expansion, no augmenting path can cover one more row: precisely when no full matching exists.

### Invariant 3: Final Matching Meets the Dual Bound

After all rows are matched, adjusted potentials supply a dual lower bound for minimization; chosen edges are corresponding **tight edges** (reduced cost 0), provided slacks/potentials were updated properly.

By complementary slackness, assignment total cost equals the dual certificate value, so no valid assignment has lower cost.

For MAX mode, because the code runs MIN Hungarian on **`−benefit`** and restores the original sum, MAX optimality follows immediately from MIN optimality.

### Assumptions Required by the Proof

- Costs are finite arithmetic values for each valid pair.
- Every row must get one column, with no repeated columns.
- No cross-pair interaction constraints exist.
- Potential, reduced-cost, and comparison arithmetic is **exact**.
- Forbidden pairs are truly skipped and never enter the matching.

Altering the `delta` update or skipping `used`/`way` breaks these invariants.

## 20. Common Implementation Mistakes

1. **Greedily picking the smallest cell per row** and assuming global optimality.
2. **Allowing two rows to share one column** when they share the cheapest cost.
3. **Picking a maximum-cardinality matching and calling it minimum-cost assignment** without optimizing cost.
4. **Assuming `n≤m` guarantees a full matching**, even when forbidden pairs violate Hall's condition.
5. **Replacing forbidden cells with `10⁹`**, letting the algorithm pick invalid cells when alternatives are expensive or absent.
6. **Failing to detect `IMPOSSIBLE`**, returning a bogus matching through forbidden cells.
7. **Not enforcing `n≤m` per input contract**, causing out-of-bounds/path bugs.
8. **Arbitrarily adding cost-0 dummies**, silently allowing dropped rows when forbidden.
9. **Confusing dummy column 0 with a real job** and returning job 0.
10. **Forgetting `p[0]=i`** before augmenting for the next row.
11. **Not resetting `minv` and `used` per row**, reusing stale slacks.
12. **Updating `way[j]` without matching `minv[j]` branch**, corrupting augmenting-path traceback.
13. **Taking `delta` over already `used` columns**, instead of unused columns with slack.
14. **Using an `INF` number as a valid cost**, leading to picking forbidden edges.
15. **Updating `u,v` potentials with the wrong sign**, corrupting reduced costs and optimal sum.
16. **Forgetting to subtract `delta` from `minv` on unused columns**, leaving slacks stale.
17. **Flipping augmenting paths left-to-right in the wrong order**, assigning two rows to one column or dropping an old row.
18. **Updating `p[j0]` only once without tracing `way[]` back to column 0**, failing to grow the matching properly.
19. **Mixing 0-based and 1-based indices** when indexing input vs. `p`/`way`.
20. **Computing `−Long.MIN_VALUE` in `long`**, overflowing in maximize mode.
21. **Summing multiple `long` values out of range**, printing wrong sums despite valid edge weights.
22. **Comparing by subtracting two `long`s**, risking overflow and inverted order.
23. **Printing the negated sum in MAX** instead of the original total benefit.
24. **Checking exact `jobs` array against an oracle** when multiple optimal matchings exist, falsely flagging WA.
25. **Using Hungarian when only maximum cardinality on a sparse graph is asked**, missing faster unweighted matching.
26. **Confusing single-pair assignment costs with cross-pair constraints**, misapplying standard assignment.
27. **Thinking Hungarian works on general non-bipartite graphs**, when general matching needs different theory.
28. **Treating `null` as cost 0**, accidentally allowing forbidden pairs.
29. **Failing to verify rectangular rows have equal length**, indexing out of bounds.
30. **Estimating Hungarian complexity as `n!`**, confusing it with brute force.
31. **Claiming all initial zero potentials are dual-feasible under negative costs**, which is false.
32. **Ignoring memory of the converted `BigInteger` matrix**, underestimating Java object overhead.

## 21. Self-Check Questions

**Question 1.** What problem does Hungarian solve?  
**Answer:** Pairing every row with a distinct column to minimize total cost (or maximize total benefit via negation) in a bipartite assignment model.

**Question 2.** Why can greedily picking the cheapest cell per row fail?  
**Answer:** One row can grab a column another row badly needs, driving total cost sharply up; re-pairing via augmenting paths is required.

**Question 3.** How are the constraints of full row assignment written?  
**Answer:** Each row gets exactly one column; each column gets at most one row; only valid pairs are chosen.

**Question 4.** If `n<m`, must all m columns be used?  
**Answer:** No. All n rows are matched, and remaining columns go unused.

**Question 5.** If `n>m`, how does this program handle it?  
**Answer:** Rejects the input; n rows cannot all match distinct columns when fewer than n columns exist.

**Question 6.** If two rows can only match column 1, does a full matching exist?  
**Answer:** No, Hall's condition is violated.

**Question 7.** Why should forbidden cells use `null` instead of `INF`?  
**Answer:** Eliminates any risk of picking a forbidden cell and avoids overflow during potential updates.

**Question 8.** What does `p[j]` represent?  
**Answer:** The row currently matched to column j, or 0 if the column is free.

**Question 9.** What is `way[j]` used for?  
**Answer:** Backtracking columns of the augmenting path to flip the matching.

**Question 10.** How is `delta` chosen?  
**Answer:** Minimum of known slacks `minv[j]` over unused columns.

**Question 11.** What is the complexity of square `n×n` Hungarian?  
**Answer:** `O(n³)` arithmetic operations in this potentials-based version.

**Question 12.** What is the complexity of an `n×m` matrix with `n≤m`?  
**Answer:** `O(n²m)`, with O(n+m) auxiliary space excluding the O(nm) cost matrix.

**Question 13.** How do you convert maximization to minimization?  
**Answer:** Use `transformedCost=−benefit`, then print the original total benefit.

**Question 14.** Why is `BigInteger` needed in the extreme-value demos?  
**Answer:** Negating `Long.MIN_VALUE` and summing multiple `long`s can overflow `long`.

**Question 15.** Does Hungarian automatically return a minimum-cost maximum matching when forbidden pairs make a full matching impossible?  
**Answer:** No. The code returns `IMPOSSIBLE`; minimum-cost maximum matching needs a different objective formulation.

**Question 16.** If two matchings share the optimal total, which algorithm is right?  
**Answer:** Both, provided both have n valid pairs, distinct columns, and the optimal total.

**Question 17.** When might min-cost flow suit better than Hungarian?  
**Answer:** When multi-unit capacities exist, pair count must be maximized when rows cannot all be covered, or valid edges are very sparse and adjacency lists are preferred.

**Question 18.** Can Hungarian be used directly with cross-pair constraints like "these two workers cannot be in the same group"?  
**Answer:** Not directly, because that is a side constraint coupling pair choices outside standard assignment.

## 22. Summary and Application Checklist

**The Hungarian algorithm** is a strong choice for **weighted assignment** on bipartite graphs where each row takes one column and no column is used twice.

Before implementing:

1. Identify **MIN vs. MAX** objective; do not confuse total weight with pair count.
2. Check whether **all rows** must be matched; this code requires **`n≤m`** and saturates all n rows.
3. Explicitly read **forbidden pairs**, representing them via `null` or real edge structures instead of arbitrary `INF`.
4. Understand **`p[j]`**, **`way[j]`**, **`minv[j]`**, **`used[j]`**, u, v, and dummy column 0.
5. For each new row: find an augmenting path via reduced costs, adjust potentials by `delta`, then flip the augmenting path.
6. If no free column is reachable via valid edges, return **`IMPOSSIBLE`**; never fabricate an assignment.
7. For **MAX**, negate safely and return the **original total**.
8. Verify total cost matches the exact chosen cells, with no repeated columns.
9. Account for `O(n²m)` time and `O(nm)` matrix space; if input is very sparse or capacities vary, consider flow models.
10. QA with **brute force on small matrices**, verifying feasibility, mapping, and optimal value.

**Key idea to remember:** Hungarian does not "greedily pick the cheapest cell". It **adjusts potentials to find valid augmenting paths**, enabling **reassignment of old pairs**, thereby achieving **globally optimal total cost**.
