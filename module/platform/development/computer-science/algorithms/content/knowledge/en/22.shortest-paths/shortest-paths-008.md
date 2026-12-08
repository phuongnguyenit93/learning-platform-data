# Floyd–Warshall Algorithm and Loop Order

## 1. Problem: Shortest Paths Between All Pairs of Vertices

Given a **weighted graph** `G=(V,E)` with `n` vertices numbered `0,1,\ldots,n-1`. Each edge has a weight (cost) `w`. We want to know the shortest-path cost from **every source vertex `i`** to **every target vertex `j`**.

This problem is called **All-Pairs Shortest Paths (APSP)**. When many `(i,j)` queries must be answered on the same graph of moderate size, the **Floyd–Warshall** algorithm is a fundamental, easy-to-implement choice:

- Solves shortest paths simultaneously for **all pairs of vertices**.
- Accepts **negative-weight edges**, without requiring all weights to be nonnegative like Dijkstra.
- Features a very short dynamic programming recurrence and **`O(n^3)`** time.
- Uses a single distance matrix of **`O(n^2)`** memory, optionally with a path-reconstruction matrix.
- Detects negative cycles via diagonal entries and identifies source–target pairs whose distance is **unbounded below (`-\infty`)**.

**Key point of the lesson:** the order of the three loops **cannot be swapped arbitrarily**. In the standard in-place Floyd–Warshall recurrence, **intermediate vertex `k` must be introduced stage by stage in the outermost loop**. The two inner loops over `i` and `j` can be swapped with each other; moving `k` inside can produce wrong results even though the code compiles and looks plausible.

This lesson explains **why**, provides a **small hand-traceable counterexample**, proves correctness, describes negative-cycle handling, and includes a complete Java 17 program with sample run output.

## 2. Concepts and Data Contract

### 2.1. Paths, Walks, and Costs

A **walk** from `i` to `j` is a sequence of vertices:

\[
i=v_0\to v_1\to\cdots\to v_t=j,
\]

where each step has a valid edge. A walk may repeat vertices/edges; a **simple path** does not repeat vertices (aside from the special convention for cycles). Total cost is the sum of traversed edge weights.

The shortest-path problem seeks the **minimum cost** among walks from `i` to `j`. When no negative cycle can be used on any route from `i` to `j`, the minimum cost is a finite number if `j` is reachable from `i`.

If there exists a cycle of negative total weight that can be reached from `i`, and from which `j` can be reached, one can traverse that cycle **arbitrarily many times** to lower total cost infinitely. Then no “shortest path” exists in the sense of finite minimum cost; we denote:

\[
dist(i,j)=-\infty.
\]

**Unreachable** and **`-\infty`** are two distinct states:

- **`+\infty` / INF / UNREACHABLE:** no walk exists from `i` to `j`.
- **Finite number:** walks exist and a minimum value is attained.
- **`-\infty`:** walks from `i` to `j` exist with unboundedly decreasing cost because a negative cycle can be traversed.

### 2.2. Directed and Undirected Graphs

Floyd–Warshall applies to both **directed** and **undirected** graphs. For directed graphs, edge `u\to v` does not automatically create `v\to u`. For an undirected edge `\{u,v\}` of weight `w`, insert both arcs `u\to v` and `v\to u` into the initial distance matrix.

**Note on negative undirected weights:** if an undirected edge has negative weight and walks may traverse that edge repeatedly, going `u\to v\to u` creates a closed walk of total cost `2w<0`. Thus the connected component containing the negative edge can yield `-\infty` pairs. This differs from problems restricted to **simple paths**, where traversing an edge and immediately returning is disallowed. Never treat Floyd–Warshall with negative cycles as a solver for **minimum simple paths in arbitrary negative graphs** without checking the definition.

### 2.3. Parallel Edges, Self-Loops, and Empty Paths

- If multiple edges `u\to v` exist, keep only the **smallest weight** among them in the initial matrix. Parallel edges with identical endpoints do not break correctness when taking the minimum.
- For every vertex `i`, the empty walk from `i` to itself costs **0**, so initialize `dist[i][i]=0`.
- If a **negative self-loop** `i\to i` of weight `-3` exists, take the minimum of `0` and `-3`; that self-loop is a negative cycle and will be detected.
- If a positive self-loop exists, the empty walk costing `0` remains better.
- If no path exists from `i` to `j` at all, maintain the **unreachable** state—never treat it as a cost-`0` path.

## 3. Dynamic Programming over Sets of Intermediate Vertices

To understand why `k` belongs on the outside, state the exact meaning of the DP state rather than memorizing three `for` loops.

Let `D^{(k)}[i][j]` be the minimum cost of a walk from `i` to `j` whose **intermediate vertices** belong to `\{0,1,\ldots,k\}`. The two endpoints `i` and `j` are **not restricted** by this set.

Before allowing any intermediate vertex, set:

\[
D^{(-1)}[i][j]=
\begin{cases}
0,&i=j,\\
\min\limits_{(i,j,w)\in E}w,&\text{if a direct edge exists},\\
+\infty,&\text{if no direct edge exists}.
\end{cases}
\]

When `i=j` and a negative self-loop exists, take the minimum of `0` and the self-loop weight. When no negative cycle can affect the pairs considered, the DP minima represent finite minimum values.

### 3.1. Two Possibilities for an Optimal Path

When first allowing **vertex `k`** as an intermediate vertex, an optimal path from `i` to `j` has two possibilities:

1. **Does not use `k` as an intermediate vertex**: the best cost remains `D^{(k-1)}[i][j]`.
2. **Uses `k` as an intermediate vertex**: split the path at `k` into segment `i\rightsquigarrow k` and segment `k\rightsquigarrow j`. Each segment needs only earlier intermediate vertices `0,\ldots,k-1`, giving candidate cost:

\[
D^{(k-1)}[i][k]+D^{(k-1)}[k][j].
\]

This yields the **Floyd–Warshall** recurrence:

\[
\boxed{
D^{(k)}[i][j]
=
\min\left(
D^{(k-1)}[i][j],
D^{(k-1)}[i][k]+D^{(k-1)}[k][j]
\right).
}
\]

We iterate through stages `k=0,1,\ldots,n-1`. At the end, every vertex is allowed as an intermediate, so `D^{(n-1)}` is the shortest-path matrix when distances are finite and unaffected by negative cycles.

### 3.2. Why Can It Be Split into Two Segments?

In a graph with no negative cycles along the paths considered, an optimal path exists that need not repeat vertices, except possibly weight-`0` cycles that can be removed without increasing cost. If an optimal path uses `k` as an intermediate, we can pick an optimal path that does not repeat `k` and split **exactly once** at `k`.

This is why the recurrence based on “using/not using intermediate `k`” is valid. If a negative cycle passes through `k`, the shortest-walk problem may lack a finite minimum; **`-\infty` must be classified separately** after running the algorithm, rather than treating every matrix entry as a valid finite answer.

### 3.3. From Layered States to a Single Matrix

The recurrence references two values from **stage `k-1`**. Storing a separate matrix for every `k` would require **`O(n^3)` memory**. Standard Floyd–Warshall updates **in place on one `dist[][]` matrix**, which remains valid without negative cycles due to the stage invariant.

Standard code:

```text
dist[i][i] = 0
dist[u][v] = min(dist[u][v], weight(u,v))
dist[i][j] = INF if no direct path and i != j

for k = 0 .. n-1:
    for i = 0 .. n-1:
        for j = 0 .. n-1:
            if dist[i][k] != INF and dist[k][j] != INF:
                dist[i][j] = min(
                    dist[i][j],
                    dist[i][k] + dist[k][j]
                )
```

When iteration `k` finishes, `dist[i][j]` has incorporated choices passing through all intermediates in `\{0,\ldots,k\}`, without needing to store `D^{(k-1)}` separately.

## 4. Why Must the `k` Loop Be Outermost?

**Core invariant:**

> Before pass `k`, `dist[i][j]` holds the best answer using only intermediate vertices with indices less than `k`. After pass `k`, it holds the best answer when `k` is also allowed.

If `k` is placed in an inner loop and many cells change along `i` or `j`, a cell can be computed **before** a better subpath it needs has been discovered. Afterward, the program never revisits that cell, so multi-intermediate paths can be missed.

### 4.1. Valid Orders

Two standard forms:

```java
for (int k = 0; k < n; k++) {
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            relax(i, k, j);
        }
    }
}
```

And:

```java
for (int k = 0; k < n; k++) {
    for (int j = 0; j < n; j++) {
        for (int i = 0; i < n; i++) {
            relax(i, k, j);
        }
    }
}
```

Both execute **stage by stage over `k`**. When there are no negative cycles, swapping the two inner loops `i` and `j` does not violate the DP invariant.

### 4.2. Commonly Seen Wrong Order

```java
// WRONG if run for a single pass as a general APSP algorithm:
for (int i = 0; i < n; i++) {
    for (int j = 0; j < n; j++) {
        for (int k = 0; k < n; k++) {
            relax(i, k, j);
        }
    }
}
```

It “finalizes” pairs `(i,j)` one by one too early. There is no guarantee that `dist[i][k]` and `dist[k][j]` at that moment have allowed all necessary intermediate vertices.

**Important:** never claim “any algorithm with `k` in the inner loop is useless.” One can design algorithms that iterate to a fixed point, or different algorithms with different proofs. The exact statement is that **standard single-pass `O(n^3)` in-place Floyd–Warshall requires stage `k` on the outside**; you cannot arbitrarily permute the loops and still rely on the same proof.

## 5. Small Counterexample: `i–j–k` Returns Wrong Answer

Consider an acyclic **directed** graph with exactly four vertices:

```text
0 --(1)--> 3 --(1)--> 2 --(1)--> 1

Edges:
0 -> 3, weight 1
3 -> 2, weight 1
2 -> 1, weight 1

No direct edge 0 -> 1 or 0 -> 2.
```

Exact answer:

\[
dist(0,1)=1+1+1=3.
\]

The intermediate vertices on the best path are `3` and `2`.

### 5.1. With `k` Outside

- At stage `k=2`, we discover `3\to1` has cost `2` via `3\to2\to1`.
- At stage `k=3`, we discover `0\to1` has cost `3` via `0\to3\to1`.
- Finally `dist[0][1]=3`.

The stage invariant holds because the program always introduces intermediates `0,1,2,3` in expanding order.

### 5.2. Running `i–j–k`

At `i=0, j=1`, the `k` loop runs immediately, yet:

- `dist[0][2]=INF` because pair `(0,2)` has not been processed yet.
- `dist[3][1]=INF` because pairs related to `(3,1)` have not been processed yet.
- No `k` reduces `dist[0][1]`; it remains **INF**.

Later at `i=0,j=2`, the code finds `dist[0][2]=2` via `3`. However, cell `dist[0][1]` **has already had its turn** and is never revisited. At the end of the loops, it stays **INF**, contradicting the true answer `3`.

Table:

| Execution | `dist(0,1)` |
|---|---|
| Floyd–Warshall `k–i–j` | **3** |
| Floyd–Warshall `k–j–i` | **3** |
| Single-pass update `i–j–k` | **INF — wrong** |

This counterexample has only **positive weights and is a DAG**, so the bug **does not** come from negative edges or negative cycles. It comes purely from **dynamic programming order**.

### 5.3. Why Do Some Inputs Pass with the Wrong Order?

On many simple graphs, optimal paths need only one intermediate or are already found before a cell is processed. Then swapped loops can accidentally match the right answer. A test suite consisting only of triangles, complete graphs, or two-edge paths can miss the bug.

To test loop order, you must include cases where the best path **depends on a cell improved late**, such as counterexample `0\to3\to2\to1`.

## 6. Why Is In-Place Updating Still Valid When `k` Is Outside?

A natural concern: the formula for `D^{(k)}` uses values from `D^{(k-1)}`, yet the code writes directly into `dist[][]` during the same stage `k`. Why doesn't it read “newly updated values from the same layer”?

In a graph **with no negative cycles**, after stages prior to `k`, we have:

\[
dist[k][k]=0.
\]

While processing `k`, cells `dist[i][k]` and `dist[k][j]` are not improved by **inserting intermediate `k`** into a segment already ending or starting at `k`, because:

\[
\min(dist[i][k],dist[i][k]+dist[k][k])
=dist[i][k]
\]

and similarly for `dist[k][j]`. Here `dist[k][k]=0` when there are no negative cycles.

Hence the **row `k` and column `k`** values used as sources for relaxations remain unchanged during stage `k`. Every cell `dist[i][j]` receives the exact candidate `dist[i][k]+dist[k][j]` from the previous stage, making in-place updates equivalent to using two separate before/after matrices when finite answers exist.

When a **negative cycle** exists, `dist[k][k]` can become negative. The “row/column `k` unchanged” argument no longer holds; computed finite numbers may continue shrinking depending on processing order. Nevertheless, Floyd–Warshall with standard relaxation still serves to **detect negative cycles** and identify `-\infty` pairs, not to return “finite distances” for affected pairs.

**Never take raw `dist[i][j]` numbers after three loops as shortest-path answers** for pairs that can traverse a negative cycle. The `-\infty` state must be marked separately.

## 7. `INF` Distances: Never Add an “Unreachable” Value

If using integer arrays with an `INF` sentinel, never write:

```java
// Dangerous if one segment is unreachable, or addition overflows:
dist[i][j] = Math.min(
    dist[i][j],
    dist[i][k] + dist[k][j]
);
```

If either segment is `INF`, the candidate through `k` **is not a valid walk**. Any arithmetic on the sentinel then is bogus math.

Check first:

```java
if (dist[i][k] != INF && dist[k][j] != INF) {
    // Only add after confirming both segments exist.
}
```

### 7.1. Overflow Issues

Even when both values are finite, `long+long` can exceed `Long.MAX_VALUE` or fall below `Long.MIN_VALUE`. If using `INF=Long.MAX_VALUE/4`, you must guarantee **all finite path sums under consideration** stay in range and strictly below the sentinel; otherwise, a valid yet very expensive path can be mislabeled unreachable.

Safe options for large edges/weights:

- Use `Math.addExact` and error when sums exceed type bounds, if the problem only allows results fitting in `long`.
- Or use **`BigInteger`** for costs and **`null` to represent unreachable**, as in this lesson's complete program.

With `BigInteger`, sums larger than `Long.MAX_VALUE` remain accurately represented. `null` denotes **no path exists**, so no fake sentinel is ever added. In trade-off, big-integer arithmetic uses more time and memory than `long`.

### 7.2. Do Not Confuse `INF` with `-INF`

- `null` in the Java example's cost matrix = **INF, unreachable**.
- `negativeInfinite[i][j]==true` = **`-INF`, cost can decrease unboundedly**.
- `BigInteger.ZERO` = an actual finite cost equal to **0**.

These three states must be handled distinctly in APIs and displayed output.

## 8. Negative Edges and Negative Cycles

Floyd–Warshall accepts negative-weight edges, for example:

```text
0 -> 1  (4)
1 -> 2  (-2)
2 -> 3  (3)
```

Path `0\to1\to2\to3` totals `4-2+3=5`. If no negative cycle exists on any route from `0` to `3`, distance `5` is completely valid.

Negative edges **are not synonymous** with negative cycles. A DAG can have many negative edges without any cycle.

### 8.1. Detecting Negative Cycles via the Diagonal

After running Floyd–Warshall, if there exists `k` with:

\[
dist[k][k]<0,
\]

the graph has a **negative-weight closed walk**, i.e., a **negative cycle**.

Why? Initially `dist[k][k]=0` (empty walk). If it ends up strictly less than `0`, there must exist a walk from `k` back to `k` with negative sum. Every closed walk with negative sum contains at least one negative cycle.

Conversely, if a negative cycle exists, while processing vertices of that cycle Floyd–Warshall records a negative diagonal value at some vertex on the cycle. Thus:

\[
\boxed{\text{Negative cycle exists}
\iff \exists k:\ dist[k][k]<0.}
\]

**Not every `dist[k][k]` needs to be negative.** A single negative diagonal entry suffices to prove a negative cycle exists somewhere in the graph.

### 8.2. Not All Pairs Are `-INF`

Consider the graph:

```text
4 -> 0 -> 1 -> 2 -> 3
          ^    |
          |    |
          +----+
Edges and weights:
4 -> 0 :  5
0 -> 1 :  2
1 -> 2 :  1
2 -> 1 : -3
2 -> 3 :  2

Cycle 1 -> 2 -> 1 has sum 1 + (-3) = -2.
```

- From `0` to `3`: reach the negative cycle, loop arbitrarily, then take `2\to3` ⇒ **`-\infty`**.
- From `4` to `3`: via `4\to0` into the negative cycle ⇒ **`-\infty`**.
- From `4` to `0`: direct edge costs `5`; the downstream negative cycle **cannot return to `0`** ⇒ **finite distance 5**.
- From `3` to `0`: no path ⇒ **INF**.
- From `0` to `0` itself: empty walk costs `0`; no path returns to `0` through the negative cycle ⇒ **finite 0**.
- From `1` to `1` itself: repeatable negative cycle ⇒ **`-\infty`**.

Never mark the **entire matrix** `-\infty` merely because a negative cycle was detected.

### 8.3. Exact Condition for a `-INF` Pair

After computing paths sufficiently to determine **reachability** and vertices in negative-cycle regions, mark:

\[
negativeInfinite[i][j]
\iff
\exists k:
\begin{cases}
dist[k][k]<0,\\
i\rightsquigarrow k,\\
k\rightsquigarrow j.
\end{cases}
\]

In the matrix, `i\rightsquigarrow k` means `dist[i][k]` is not `INF`, and `k\rightsquigarrow j` means `dist[k][j]` is not `INF`.

When the condition holds, one can travel from `i` to `k`, repeat a negative closed walk starting/ending at `k` arbitrarily, and then reach `j`. Cost drops without bound.

If a pair has **no** negative cycle on any connecting route like that, its shortest-path cost remains finite or `INF` depending on reachability.

### 8.4. Why Not Reconstruct a Path for `-INF` Pairs?

For `-\infty`, no **unique finite walk** attains `-\infty`. Any finite walk traversed still has a concrete integer sum; one can always reduce cost further by looping the negative cycle. Therefore a `next[][]` array cannot represent a “finite shortest path” for an affected pair.

A good API should return status **`NEGATIVE_INFINITY`** instead of trying to build a `List<Integer>`. For `INF` pairs, no path can be built either since none exists.

## 9. Path Reconstruction Using the `next` Matrix

If only distance values are needed, `dist[][]` suffices. To print a **concrete shortest path** for pairs with finite cost, also maintain:

```text
next[i][j] = the vertex immediately following i
             on a currently chosen path from i to j.
```

Initialization:

- `next[i][i]=i` for the empty walk.
- If a best direct edge `i\to j` exists with `i\ne j`, then `next[i][j]=j`.
- If no direct path exists, `next[i][j]=-1`.

When relaxing through `k` yields a **strictly smaller** cost:

```java
dist[i][j] = via;
next[i][j] = next[i][k];
```

Reason: if the better path is `i\rightsquigarrow k\rightsquigarrow j`, its first step is the first step of path `i\rightsquigarrow k`.

Do not update `next` when the candidate **equals** current cost in this example. That tie-breaking policy avoids changing paths needlessly; multiple different shortest paths may all be valid.

### 9.1. Reconstructing a Path

For `i,j` with finite distance:

```text
path = [i]
while i != j:
    i = next[i][j]
    append i to path
```

For example, if:

```text
next[0][3] = 1
next[1][3] = 2
next[2][3] = 3
```

it returns `[0,1,2,3]`.

### 9.2. Safeguards When Backtracking

1. **UNREACHABLE:** `dist[i][j]==null`, no path.
2. **-INF:** `negativeInfinite[i][j]==true`, no finite answer, do not reconstruct.
3. **Invalid indices:** validate `0\le i,j<n`.
4. **Unexpected cycle in `next`:** cap backtracking steps; if exceeding vertex count for a finite pair, report an implementation/state error instead of looping infinitely.
5. **Parallel edges:** keep only the minimum-weight direct edge during initialization.
6. **Multiple optimal paths:** the returned path depends on update order and tie-breaking rules, not necessarily unique.
7. **Path validity:** total weight of edges along the path must match `dist[i][j]`. With parallel edges, each consecutive vertex pair must match **an actual edge** with the weight used when choosing the path.

## 10. Complete Java 17+: Correct `k` Loop, Swapped-Loop Counterexample, and Negative Cycles

The code below is a **standalone runnable program**, not pseudocode. It includes:

- `floydWarshall`: standard implementation with `k` outermost, `BigInteger` for distances, `null` for unreachable, `next[][]` for path reconstruction, and `negativeInfinite[][]` marking pairs affected by negative cycles.
- `wrongIJk`: an **intentionally wrong** version (running single-pass `i–j–k`) **solely to demonstrate the counterexample**. Never use it to solve actual APSP.
- Tests for **parallel edges, negative self-loops, empty graphs, and values exceeding `long`**.
- Querying results across all three states: **finite number with path**, **UNREACHABLE**, **-INF**.

Using `BigInteger[][]` avoids assuming all sums stay below an `INF` sentinel. In return, `BigInteger` addition/comparison costs depend on operand magnitude; `O(n^3)` below measures **number of relaxations**, not exact bit-level cost for arbitrarily huge numbers.

**Filename:** `FloydWarshallLoopOrderDemo.java`.

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public final class FloydWarshallLoopOrderDemo {
    private FloydWarshallLoopOrderDemo() {
    }

    public record Edge(int from, int to, long weight) {
    }

    public static final class AllPairs {
        private final BigInteger[][] dist;
        private final int[][] next;
        private final boolean[][] negativeInfinite;
        private final boolean hasNegativeCycle;

        private AllPairs(
                BigInteger[][] dist, int[][] next,
                boolean[][] negativeInfinite,
                boolean hasNegativeCycle) {
            this.dist = dist;
            this.next = next;
            this.negativeInfinite = negativeInfinite;
            this.hasNegativeCycle = hasNegativeCycle;
        }

        public int size() {
            return dist.length;
        }

        public boolean hasNegativeCycle() {
            return hasNegativeCycle;
        }

        private void checkVertex(int u) {
            if (u < 0 || u >= dist.length) {
                throw new IllegalArgumentException(
                    "vertex outside 0..n-1"
                );
            }
        }

        public String distanceText(int from, int to) {
            checkVertex(from);
            checkVertex(to);
            if (negativeInfinite[from][to]) {
                return "-INF";
            }
            if (dist[from][to] == null) {
                return "INF";
            }
            return dist[from][to].toString();
        }

        public String rowText(int from) {
            checkVertex(from);
            List<String> cells = new ArrayList<>();
            for (int to = 0; to < size(); to++) {
                cells.add(distanceText(from, to));
            }
            return cells.toString();
        }

        public String describe(int from, int to) {
            checkVertex(from);
            checkVertex(to);

            if (negativeInfinite[from][to]) {
                return "-INF (reachable negative cycle)";
            }
            if (dist[from][to] == null) {
                return "UNREACHABLE";
            }

            List<Integer> path = new ArrayList<>();
            path.add(from);
            int current = from;

            while (current != to) {
                current = next[current][to];
                if (current < 0 || path.size() > size() + 1) {
                    throw new IllegalStateException(
                        "invalid next matrix"
                    );
                }
                path.add(current);
            }
            return "distance=" + dist[from][to]
                + " path=" + path;
        }
    }

    private static void validate(int n, List<Edge> edges) {
        Objects.requireNonNull(edges, "edges");
        if (n < 0) {
            throw new IllegalArgumentException(
                "number of vertices must be nonnegative"
            );
        }
        for (Edge e : edges) {
            Objects.requireNonNull(e, "edge");
            if (e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n) {
                throw new IllegalArgumentException(
                    "edge endpoint outside 0..n-1"
                );
            }
        }
    }

    // null = unreachable; keep smallest direct edge.
    private static BigInteger[][] initialDistances(
            int n, List<Edge> edges) {
        validate(n, edges);
        BigInteger[][] dist = new BigInteger[n][n];

        for (int i = 0; i < n; i++) {
            dist[i][i] = BigInteger.ZERO;
        }
        for (Edge e : edges) {
            BigInteger weight =
                BigInteger.valueOf(e.weight());
            BigInteger old = dist[e.from()][e.to()];
            if (old == null || weight.compareTo(old) < 0) {
                dist[e.from()][e.to()] = weight;
            }
        }
        return dist;
    }

    public static AllPairs floydWarshall(
            int n, List<Edge> edges) {
        BigInteger[][] dist = initialDistances(n, edges);
        int[][] next = new int[n][n];

        for (int i = 0; i < n; i++) {
            Arrays.fill(next[i], -1);
            for (int j = 0; j < n; j++) {
                if (dist[i][j] != null) {
                    next[i][j] = (i == j) ? i : j;
                }
            }
        }

        // CORRECT ORDER: stage k is the outermost loop.
        for (int k = 0; k < n; k++) {
            for (int i = 0; i < n; i++) {
                if (dist[i][k] == null) {
                    continue;
                }
                for (int j = 0; j < n; j++) {
                    if (dist[k][j] == null) {
                        continue;
                    }

                    BigInteger via =
                        dist[i][k].add(dist[k][j]);
                    if (dist[i][j] == null
                            || via.compareTo(dist[i][j]) < 0) {
                        dist[i][j] = via;
                        next[i][j] = next[i][k];
                    }
                }
            }
        }

        boolean[] negativeVertex = new boolean[n];
        boolean hasNegativeCycle = false;
        for (int k = 0; k < n; k++) {
            if (dist[k][k] != null
                    && dist[k][k].signum() < 0) {
                negativeVertex[k] = true;
                hasNegativeCycle = true;
            }
        }

        boolean[][] negativeInfinite = new boolean[n][n];

        for (int k = 0; k < n; k++) {
            if (!negativeVertex[k]) {
                continue;
            }
            for (int i = 0; i < n; i++) {
                if (dist[i][k] == null) {
                    continue;
                }
                for (int j = 0; j < n; j++) {
                    if (dist[k][j] != null) {
                        negativeInfinite[i][j] = true;
                    }
                }
            }
        }

        return new AllPairs(
            dist, next, negativeInfinite, hasNegativeCycle
        );
    }

    // INTENTIONALLY WRONG for general graphs: counterexample demo only.
    public static BigInteger[][] wrongIJk(
            int n, List<Edge> edges) {
        BigInteger[][] dist = initialDistances(n, edges);

        for (int i = 0; i < n; i++) {
            for (int j = 0; j < n; j++) {
                for (int k = 0; k < n; k++) {
                    if (dist[i][k] == null
                            || dist[k][j] == null) {
                        continue;
                    }
                    BigInteger via =
                        dist[i][k].add(dist[k][j]);
                    if (dist[i][j] == null
                            || via.compareTo(dist[i][j]) < 0) {
                        dist[i][j] = via;
                    }
                }
            }
        }
        return dist;
    }

    private static String rawText(BigInteger value) {
        return value == null ? "INF" : value.toString();
    }

    public static void main(String[] args) {
        List<Edge> dag = List.of(
            new Edge(0, 1, 9),  // Worse parallel edge.
            new Edge(0, 1, 4),
            new Edge(0, 2, 11),
            new Edge(0, 3, 20),
            new Edge(1, 2, -2),
            new Edge(1, 3, 10),
            new Edge(2, 3, 3)
        );

        AllPairs a = floydWarshall(4, dag);
        System.out.println("DAG negative cycle: "
            + a.hasNegativeCycle());
        System.out.println("DAG row 0: " + a.rowText(0));
        System.out.println("DAG 0->3: " + a.describe(0, 3));
        System.out.println("DAG 3->0: " + a.describe(3, 0));
        System.out.println("DAG 2->2: " + a.describe(2, 2));

        List<Edge> negative = List.of(
            new Edge(0, 1, 2),
            new Edge(1, 2, 1),
            new Edge(2, 1, -3),
            new Edge(2, 3, 2),
            new Edge(4, 0, 5)
        );

        AllPairs b = floydWarshall(5, negative);
        System.out.println("Negative graph cycle: "
            + b.hasNegativeCycle());
        System.out.println("Negative 0->3: "
            + b.describe(0, 3));
        System.out.println("Negative 4->3: "
            + b.describe(4, 3));
        System.out.println("Negative 4->0: "
            + b.describe(4, 0));
        System.out.println("Negative 3->0: "
            + b.describe(3, 0));
        System.out.println("Negative 0->0: "
            + b.describe(0, 0));
        System.out.println("Negative 1->1: "
            + b.describe(1, 1));

        List<Edge> orderCounterexample = List.of(
            new Edge(0, 3, 1),
            new Edge(3, 2, 1),
            new Edge(2, 1, 1)
        );

        AllPairs correct = floydWarshall(
            4, orderCounterexample
        );
        BigInteger[][] wrong = wrongIJk(
            4, orderCounterexample
        );
        System.out.println("Correct k-i-j 0->1: "
            + correct.distanceText(0, 1));
        System.out.println("Wrong i-j-k 0->1: "
            + rawText(wrong[0][1]));
        System.out.println("Wrong order equals correct: "
            + rawText(wrong[0][1]).equals(
                correct.distanceText(0, 1)
            ));

        AllPairs loop = floydWarshall(
            1, List.of(new Edge(0, 0, -1))
        );
        System.out.println("Negative self-loop 0->0: "
            + loop.describe(0, 0));

        AllPairs large = floydWarshall(
            3, List.of(
                new Edge(0, 1, Long.MAX_VALUE),
                new Edge(1, 2, Long.MAX_VALUE)
            )
        );
        System.out.println("BigInteger 0->2: "
            + large.describe(0, 2));

        AllPairs empty = floydWarshall(0, List.of());
        System.out.println("Empty vertices: "
            + empty.size());

        boolean rejected = false;
        try {
            floydWarshall(
                2, List.of(new Edge(0, 2, 1))
            );
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Invalid edge rejected: "
            + rejected);
    }
}
```

Save the UTF-8 source file, then compile and run with **JDK 17 or newer**:

```bash
javac -encoding UTF-8 FloydWarshallLoopOrderDemo.java
java FloydWarshallLoopOrderDemo
```

**Exact standard output:**

```text
DAG negative cycle: false
DAG row 0: [0, 4, 2, 5]
DAG 0->3: distance=5 path=[0, 1, 2, 3]
DAG 3->0: UNREACHABLE
DAG 2->2: distance=0 path=[2]
Negative graph cycle: true
Negative 0->3: -INF (reachable negative cycle)
Negative 4->3: -INF (reachable negative cycle)
Negative 4->0: distance=5 path=[4, 0]
Negative 3->0: UNREACHABLE
Negative 0->0: distance=0 path=[0]
Negative 1->1: -INF (reachable negative cycle)
Correct k-i-j 0->1: 3
Wrong i-j-k 0->1: INF
Wrong order equals correct: false
Negative self-loop 0->0: -INF (reachable negative cycle)
BigInteger 0->2: distance=18446744073709551614 path=[0, 1, 2]
Empty vertices: 0
Invalid edge rejected: true
```

### 10.1. Meaning of the DAG Group Results

- `DAG row 0` gives shortest costs from `0`: `[0,4,2,5]`.
- Edge `1\to2` has negative weight `-2`, yet there is no negative cycle because the graph has no cycles at all.
- Best `0\to3` goes through `0\to1\to2\to3`, totaling `4+(-2)+3=5`, not the direct edge of weight `20`.
- `3\to0` cannot be traversed along edge direction, so status is **UNREACHABLE**.
- `2\to2` uses the empty walk costing `0` and returns path `[2]`.

### 10.2. Meaning of the Negative-Cycle Group Results

- Cycle `1\to2\to1` has weight `-2`, making `0\to3` and `4\to3` unbounded below.
- `4\to0` stays finite `5` because one cannot traverse the negative cycle and return to `0`.
- `3\to0` is **unreachable**, not `-\infty`.
- `0\to0` remains finite at `0`; yet `1\to1` can repeat the negative cycle so it is `-\infty`.

### 10.3. Meaning of the Loop-Order Counterexample

`wrongIJk` is not “an alternative valid Floyd–Warshall.” It deliberately puts `i,j` outside `k` and relaxes each triple exactly once. Graph `0\to3\to2\to1` forces the program to reuse an intermediate result discovered late. With `i–j–k`, cell `(0,1)` is already passed and never updated again, yielding **INF** despite a cost-**3** path existing.

### 10.4. Why Use `BigInteger` Instead of a Large `INF`?

The cost of path `0\to1\to2` in the last example is:

\[
2\cdot Long.MAX\_VALUE
=18446744073709551614.
\]

This number exceeds signed `long` range yet is a completely valid sum of two `long`-weighted edges. Using `BigInteger` and `null` avoids both **overflow** and **confusing very expensive paths with the `INF` sentinel**.

For problems guaranteeing sums always fit in `long` with clear bounds, `long[][]` can be substituted for speed; however, sentinel bounds and checked addition must match the specification.

## 11. Proof of Correctness for Floyd–Warshall (No Negative Cycles)

We prove by induction on the allowed intermediate set.

### 11.1. Base Case

Before stage `k=0`, no intermediate vertex is allowed. A walk from `i` to `j` with no intermediates can only be:

- The empty walk costing `0` if `i=j`; or
- A direct edge `i\to j`; or
- Nonexistent, corresponding to `INF`.

The initial matrix stores the exact minimum among those options (accounting for parallel edges and self-loops).

### 11.2. Inductive Step

Assume before stage `k`, `dist[i][j]` equals the shortest cost using only intermediates in `\{0,\ldots,k-1\}`.

A shortest path when `k` is added:

- Either does not use `k` as an intermediate, already covered by `dist[i][j]` from the previous stage.
- Or uses `k` as an intermediate. In a graph with no negative cycles, an optimal path can be chosen that does not repeat `k`. Splitting at `k`, both optimal halves use intermediates prior to `k`, so the candidate equals `dist[i][k]+dist[k][j]`.

Taking the minimum per the formula produces the stage-`k` answer. During in-place updates, since `dist[k][k]=0`, supporting cells in row/column `k` do not change during the stage, so every relaxation reads sources satisfying the inductive hypothesis.

After stage `n-1`, all vertices are allowed as intermediates. Thus the matrix holds shortest costs for all reachable pairs; unreachable pairs remain `INF`.

### 11.3. Proof of Path Reconstruction

At initialization, if `i\ne j` and an optimal direct edge `i\to j` exists, the next vertex is `j`, so `next[i][j]=j` is correct.

When a better path is found through `k`, the first segment of the new path is an optimal path from `i` to `k`; hence the next step of the `i\to j` path is `next[i][k]`. Updating `next[i][j]=next[i][k]` preserves the meaning “first step on a path of cost `dist[i][j]`.”

For pairs with **finite distance** unaffected by negative cycles, repeating the next step constructs a path whose total weight equals `dist[i][j]`. Because no **negative** cycle exists to loop infinitely, and the example updates only on strictly smaller cost, a simple shortest path can be traced in at most `n-1` edges when `i\ne j`. The code includes a guard against matrix corruption.

### 11.4. Scope of Proof When Negative Cycles Exist

If a source–target pair can traverse a negative cycle, a “finite shortest value” does not exist. Meanwhile, after the three-loop relaxation, negative diagonal elements and reachability still enable marking **`-\infty`** pairs as in Section 8.3.

This does not claim the final numeric value of `dist[i][j]` itself equals `-\infty`. It is merely a **placeholder number left by relaxation**, and the API must check `negativeInfinite[][]` before returning a cost or reconstructing a path.

## 12. Time and Memory Complexity

With `n=|V|`, `m=|E|`:

- Building the `n\times n` matrix: **`O(n^2+m)`**.
- Three loops `k,i,j`: **`O(n^3)`** triples, each performing a check and potentially a cost addition/comparison.
- Marking pairs affected by negative cycles: at most **`O(n^3)`** additional checks.
- Checking whether a pair `i,j` is `INF`/finite/`-INF`: **`O(1)`** after preprocessing.
- Reconstructing a finite path: **`O(\ell)`** where `\ell` is the number of edges on the path, at most `n-1` if simple.
- Matrix memory for `dist,next,negativeInfinite`: **`O(n^2)`**.

Total:

\[
\boxed{\text{Time }O(n^3+m),\qquad
\text{Memory }O(n^2).}
\]

This is complexity in **number of matrix operations**. With `BigInteger`, each numeric addition/comparison costs proportional to value bit length; with compact fixed-width weights, this is treated as constant cost in standard algorithm analysis.

### When Should Floyd–Warshall Be Used?

- **Use it when:** moderate vertex count, many all-pairs queries, negative weights possible, graph may be dense, clean DP code desired.
- **Consider alternatives when:** `n` is very large and the graph is sparse, only one source is needed, or frequent dynamic edge additions/deletions occur.
- **Dijkstra:** single-source, efficient for **nonnegative** weights; not directly applicable to graphs with arbitrary negative edges.
- **Bellman–Ford:** single-source, handles negative edges and detects negative cycles reachable from source; runs in `O(nm)` in typical implementations.
- **Johnson:** solves APSP on sparse graphs by reweighting and running Dijkstra; handles negative cycles per algorithm contract.
- **BFS:** if all edges share the same weight (especially `1`), finds fewest-edge distances; typically simpler and faster than Floyd for single source.

Never pick Floyd–Warshall if only one path from `s` to `t` is needed in a huge, sparse, nonnegative graph; an appropriate single-source algorithm saves substantial work.

## 13. Independent Cross-Checking Against Bellman–Ford

Because swapped loops can pass many examples, test the algorithm using a **structurally different oracle**, not merely comparing two Floyd variants.

### 13.1. Oracle for Small Graphs

For each source `s`:

1. Run **Bellman–Ford** from `s`, relaxing all edges for up to `n-1` passes.
2. If an edge `u\to v` can still relax when `u` is reachable, mark `v` as potentially affected by a negative cycle.
3. From newly affected vertices, traverse along edge direction to mark **every vertex reachable from negative-cycle regions**. Those pairs `(s,t)` have status `-\infty`.
4. Unaffected vertices: if still unreachable, `INF`; if reachable, Bellman–Ford distance after `n-1` passes is the finite result.
5. Compare **all `n^2` states** against Floyd–Warshall: strictly distinguish **`INF`, `-INF`, and finite numbers**.

For a truly independent oracle, Bellman–Ford does not use Floyd's intermediate `k` formula and does not read Floyd's `dist[][]` matrix.

### 13.2. Verifying Returned Paths

For a pair with finite distance:

- `path[0]==source` and the last element equals `target`.
- Each consecutive vertex pair on the path must have an actual edge in the right direction.
- With parallel edges, pick the exact edge weight used or verify a valid edge selection sums to the reported distance.
- Total weight along the path equals Floyd's reported distance; do not merely check vertex presence.
- For `i=j` with no affecting negative cycle: path `[i]` costs `0`.

For `-\infty` pairs, **do not require a finite path**. For `INF` pairs, **do not require a path** because none exists.

### 13.3. Important Boundary Cases

```text
n=0: empty graph
n=1: no edges, distance 0->0 = 0
n=1: negative self-loop 0->0 = -1, status -INF
n=2: one-way 0->1 without 1->0
n=4: 0->3->2->1, i-j-k counterexample
Parallel edges with differing weights
Negative edges in a DAG without negative cycles
Negative cycle affecting only certain source-target pairs
Two disconnected components, each with/without negative cycles
Shortest path passing through many intermediate vertices
Dense graphs, sparse graphs, and isolated vertices
Path sum exceeding Long.MAX_VALUE
Edges weighted Long.MIN_VALUE (BigInteger avoids addition errors)
Multiple equal paths (testing reconstruction tie-breaking)
```

### 13.4. Seeded Random Test Generation

Generate small `n`, add directed edges with weights in `[-10,10]`, allowing both **self-loops** and **parallel edges**. Compare Floyd–Warshall against Bellman–Ford from every source.

Include all three case types:

- **DAG**: edges only go from smaller to larger indices, with negative edges yet no cycles possible.
- **Arbitrary directed graphs**: negative cycles may appear.
- **Multi-component graphs**: yielding `INF` pairs alongside finite/`-INF` pairs.

On any mismatch, save the seed, edge list, source/target, and first mismatched state. Then strip edges, reduce vertices, and simplify weights to produce a **minimal counterexample**.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Swapping loops to `i–j–k` or `j–i–k` | Breaks intermediate stage invariant, can miss better paths | Keep `k` outermost; swap only `i`/`j` inside |
| Thinking “all three loops are `O(n³)` so swapping is equivalent” | Confuses complexity with correctness | Prove the invariant over `k` |
| Not initializing `dist[i][i]=0` | Breaks empty walks and negative-cycle detection | Initialize diagonal `0`, min with self-loops |
| Later parallel edge overwriting a better edge | Inflates distances | Initialize with min weight of `u\to v` edges |
| Automatically adding reverse edges for directed graphs | Invents nonexistent paths | Assign `dist[u][v]` in direction only |
| Not checking `INF` before adding | Spurious paths, sentinel corruption | Skip relax if either segment is unreachable |
| Choosing `INF` too small | Misclassifies expensive valid paths as unreachable | Use proven bounds or `BigInteger` + `null` |
| Allowing `long` overflow when adding | Spurious negative/positive distances | `Math.addExact` or big integers |
| Equating negative edges with negative cycles | Wrongly rejects DAGs with negative edges | Check diagonal after Floyd |
| Setting entire matrix to `-INF` upon finding one negative cycle | Mislabels pairs that cannot traverse the cycle | Check `i\rightsquigarrow k\rightsquigarrow j` per pair |
| Trying to trace `next` for `-INF` pairs | No finite shortest path exists, risk of infinite loop | Return dedicated status |
| Treating `INF` and `-INF` identically | Confuses unreachable with unboundedly low cost | Use separate enum/status |
| Updating `next[i][j]` with `next[k][j]` | Wrong first step when `i\ne k` | Use `next[i][k]` |
| Not validating reconstructed paths | May return vertex sequence not matching distance | Verify edges/direction and weight sum |
| No step limit in reconstruction | Corrupted `next` matrix causes infinite loop | Cap steps, throw clear error |
| Comparing exact paths on ties | Two valid shortest paths can differ | Compare cost and validity, fix tie-break if needed |
| Using Floyd on undirected negative-edge graphs demanding finite answers | Walks bounce back and forth costing `-INF` | Check negative cycles and problem definition |
| Checking only `dist[n-1][n-1]` in tests | Misses bugs in other pairs | Compare the entire status matrix |
| Not testing the loop-order counterexample | Wrong order may still pass simple tests | Keep `0\to3\to2\to1` as a regression test |
| Storing every `D^k` matrix needlessly | Wastes `O(n³)` memory | Update in place with `k` outside |
| Computing all pairs when only one source is needed | Wasteful on large graphs | Pick Dijkstra/Bellman–Ford appropriately |

## 15. Self-Practice Exercises and Answers

**Exercise 1 — Initialization.** For two vertices `0,1` with only edge `0\to1` weight `7`, what is the initial matrix?

*Answer:* `[[0,7],[INF,0]]`, since path `1\to0` does not exist.

**Exercise 2 — Parallel edges.** If two edges `0\to1` have weights `9` and `4`, what is the initial value of `dist[0][1]`?

*Answer:* `4`, regardless of the order of the two edges in the input list.

**Exercise 3 — Intermediate.** Graph has `0\to1` weight `5`, `1\to2` weight `-2`, `0\to2` weight `10`. After allowing `k=1` as intermediate, what is `dist[0][2]`?

*Answer:* `min(10,5-2)=3`.

**Exercise 4 — Loop swap.** With chain `0\to3\to2\to1`, each edge weight `1`, why can `i–j–k` return `INF` for `(0,1)`?

*Answer:* Cell `(0,1)` is processed before `(0,2)` gets distance `2` or `(3,1)` gets distance `2`; afterward it is never revisited. `k–i–j` returns `3`.

**Exercise 5 — Two inner loops.** Why is `k–j–i` still a valid order for standard Floyd–Warshall?

*Answer:* All relaxations for a given `k` still belong to stage `k`. Without negative cycles, row/column `k` used as sources stay constant during the stage; only the order of updating `(i,j)` pairs changes.

**Exercise 6 — Negative cycle.** Edges `0\to1` weight `2`, `1\to2` weight `1`, and `2\to1` weight `-3`. Is `dist(0,2)` finite or `-\infty`?

*Answer:* `-\infty`. Cycle `1\to2\to1` totals `-2`, reachable from `0` and reaching `2` after arbitrary repetitions.

**Exercise 7 — Unaffected pair.** In the Section 8 example, why is `dist(4,0)=5` rather than `-\infty`?

*Answer:* From `4` one can reach the negative cycle, yet from that cycle **one cannot return to `0`**. The condition of reaching the cycle and then going from the cycle to target `0` fails.

**Exercise 8 — Unreachable.** If `dist[3][0]=INF`, should `-\infty` be returned merely because a negative cycle exists elsewhere in the graph?

*Answer:* No. There is no walk from `3` to `0`, so the result is **INF**, not `-\infty`.

**Exercise 9 — Negative edges without cycles.** Must a DAG with negative edges report a negative cycle?

*Answer:* No; a DAG has no cycles at all. Floyd handles negative edges normally.

**Exercise 10 — Backtracking.** When finding a better path `i\rightsquigarrow k\rightsquigarrow j`, why use `next[i][j]=next[i][k]`?

*Answer:* The first step from `i` on the new path is the first step of segment `i\rightsquigarrow k`, not the step from `k` to `j`.

**Exercise 11 — Arithmetic.** If two consecutive edges both have weight `Long.MAX_VALUE`, what must the total cost be represented as?

*Answer:* `18446744073709551614`, exceeding signed `long`. `BigInteger` stores it accurately; normal `long` addition overflows.

**Exercise 12 — Self-testing.** Generate directed graphs up to `8` vertices, weights from `-10` to `10`, possibly containing self-loops/parallel edges. Use Bellman–Ford from each source as an oracle for Floyd.

*Expected answer:* every pair must match status **INF / finite / -INF**. For finite pairs, verify returned paths follow directed edges and match total cost.

**Exercise 13 — Memory limit.** If storing all `D^{(k)}` for `k=-1,\ldots,n-1` instead of updating in place, memory complexity increases from what to what?

*Answer:* From `O(n^2)` to `O(n^3)`.

**Exercise 14 — Scope.** Can Floyd's distance table after three loops be used directly to return a “shortest” number for a pair passing through a negative cycle?

*Answer:* No; that pair has infimum `-\infty` and no finite minimum. `negativeInfinite[i][j]` must be marked and a separate status returned.

## 16. Exam Checklist When Writing Floyd–Warshall

Before trusting the output, verify sequentially:

1. Is the graph **directed or undirected**? Were reverse edges added properly when needed?
2. Was `dist[i][i]` initialized to `0`? Are there negative self-loops to minimize with?
3. Did parallel edges take the **minimum weight**?
4. Is there a separate state for **unreachable**?
5. Are additions guarded against **INF and overflow**?
6. **Is `k` the outermost loop?** Inner `i,j` can swap, yet never pull `k` inside arbitrarily.
7. Can you justify the invariant “allowing intermediates `0..k`”?
8. Are there negative edges? Did you check `dist[k][k]<0` after the three loops?
9. When negative cycles exist, did you mark the **exact pairs** `i\rightsquigarrow k\rightsquigarrow j` as `-\infty`?
10. Are **INF, finite numbers, and -INF** distinguished in results/APIs?
11. If printing paths, did you use and check `next[][]`, avoiding reconstruction on `INF`/`-INF` pairs?
12. Did you test the **loop-swap counterexample** `0\to3\to2\to1`?
13. Did you cross-check all pairs on small graphs against a **structurally different** oracle like Bellman–Ford?
14. Does **`O(n^3)`** complexity fit the problem's `n` and query count?

## Takeaway

Floyd–Warshall is a DP over **the set of allowed intermediate vertices**:

\[
\boxed{
dist[i][j]\gets
\min\bigl(dist[i][j],dist[i][k]+dist[k][j]\bigr)
\quad\text{with }k\text{ outermost}.
}
\]

- **`k–i–j` or `k–j–i`** preserves the dynamic programming invariant; single-pass **`i–j–k`** fails even on DAG `0\to3\to2\to1` with positive weights.
- Negative edges **still work**; with negative cycles, affected pairs must be classified as **`-\infty`**.
- `dist[k][k]<0` detects negative cycles; a pair `(i,j)` is `-\infty` when one can walk from `i` to the cycle and then to `j`.
- **UNREACHABLE** differs from **`-INF`**; never add an `INF` sentinel or let addition overflow.
- `next[][]` can reconstruct a **finite** shortest path; never trace paths for unreachable or negative-cycle-unbounded pairs.
- Standard time **`O(n^3)`**, memory **`O(n^2)`**.

**Loop order in Floyd–Warshall is not a matter of syntax. It represents the expansion order of the DP state space. Understanding the invariant on `k` ensures correct implementation, catches swapped-loop bugs, and explains why the algorithm finds all shortest paths.**
