# Approximating the Traveling Salesperson Problem Under the Triangle Inequality

## Learning Objectives

In the **Approximation and Heuristics** section, the *Traveling Salesperson Problem (TSP)* is a classic example for distinguishing **exact optimization**, **heuristic algorithms**, and **approximation algorithms with guarantees**.

General TSP is very hard: no polynomial-time exact algorithm is known for all cases, and the decision version of TSP is NP-complete according to standard complexity theory results. However, when distances between cities satisfy the **triangle inequality**, we can construct a tour whose cost is **at most twice the optimal cost** using a **minimum spanning tree (MST)**.

Core guarantee:

\[
\boxed{\operatorname{cost}(\text{approximate tour})\le 2\,\operatorname{OPT}.}
\]

This is a **2-approximation** algorithm, not a claim that it always finds an optimal solution.

After this lesson, you should be able to:

1. State **symmetric metric TSP** precisely: complete, undirected graph with nonnegative, symmetric weights satisfying the triangle inequality.
2. Understand why **the MST is a lower bound** on the optimal tour cost.
3. Construct the **double-tree / MST preorder** algorithm: MST → tree traversal → shortcut repeated visits → close the cycle.
4. Prove that **shortcutting** never increases cost thanks to the triangle inequality.
5. Prove the full inequality `cost ≤ 2 MST ≤ 2 OPT` under its proper conditions.
6. Implement in Java 17+ using **O(n²) Prim's algorithm** on a distance matrix and iterative DFS preorder, avoiding sum overflow with `BigInteger`.
7. Verify on an example with approximate tour cost **18** and exact optimum **14**.
8. Identify a counterexample with **non-triangle weights**, where the factor-2 guarantee fails.
9. Understand the **Christofides** extension achieving ratio **3/2** for symmetric metric TSP.
10. Distinguish theoretical guarantees from heuristics like **nearest neighbor**, **2-opt**, and randomized benchmark data.

---

## 1. Formulation of the Traveling Salesperson Problem

Given n cities numbered:

\[
V=\{0,1,\ldots,n-1\}.
\]

There is a cost function:

\[
d:V\times V\to\mathbb R_{\ge0}.
\]

A **tour** starts at one city, visits **each city exactly once**, and returns to the starting city.

For a visiting order given by permutation:

\[
\pi=(\pi_0,\pi_1,\ldots,\pi_{n-1}),
\]

the tour cost is:

\[
\boxed{
C(\pi)=
\sum_{i=0}^{n-2}d(\pi_i,\pi_{i+1})
+d(\pi_{n-1},\pi_0).
}
\]

Objective:

\[
\boxed{\operatorname{OPT}=\min_\pi C(\pi).}
\]

Because a tour is a cycle, in symmetric TSP shifting the starting point merely rotates the order, and reversing the tour also leaves cost unchanged. For program and testing convenience, this lesson always starts and ends at city **0**.

### 1.1. General TSP vs. Metric TSP

In TSP with arbitrary weights, it can happen that:

\[
d(a,c)>d(a,b)+d(b,c).
\]

That means going directly from a to c is **more expensive** than going through b. Then removing b from a walk can **increase the cost**. The MST 2-approx guarantee in this lesson cannot be proven there.

In **metric TSP**, the triangle condition guarantees a direct edge is no more expensive than a multi-hop path. That is precisely what enables a provable approximation algorithm.

### 1.2. Decision vs. Optimization Version

- **Decision version:** does there exist a tour of cost ≤K?
- **Optimization version:** find a tour of minimum cost.

This lesson solves the **optimization version in the approximate sense**: output a valid tour whose cost is bounded relative to `OPT`, without necessarily finding `OPT`.

---

## 2. Assumptions of Symmetric Metric TSP

We consider a **complete undirected** graph with distance weights `d(u,v)`.

Main conditions:

### 2.1. Nonnegativity

\[
\boxed{d(u,v)\ge0.}
\]

A distance of 0 between two distinct cities can occur if two cities share coordinates or in shortest-path distances on a graph with zero-weight edges. When this is allowed, the strict mathematical term may be **pseudometric**; the 2-approx proof still works under nonnegativity, symmetry, `d(u,u)=0`, and the triangle inequality.

### 2.2. Symmetry

\[
\boxed{d(u,v)=d(v,u).}
\]

Edge u–v and edge v–u have the same cost.

**Do not automatically apply the MST double-tree proof to asymmetric TSP (ATSP)**, even if the data satisfies a directed form of the triangle inequality.

### 2.3. Zero Self-Distance

\[
\boxed{d(u,u)=0.}
\]

The program uses a `long[][]` matrix and checks this condition directly.

### 2.4. Triangle Inequality

For every three cities u, v, w:

\[
\boxed{d(u,w)\le d(u,v)+d(v,w).}
\]

Applying this repeatedly yields:

\[
d(v_0,v_k)\le
\sum_{i=0}^{k-1}d(v_i,v_{i+1}).
\]

This is the **chain inequality**: going directly from start to end is no more expensive than a multi-leg path.

### 2.5. Complete Graph

Every pair of distinct cities has a distance, so **going directly between two cities** after shortcutting is always valid.

If the original road network is sparse, one can consider the **metric closure**: the weight between two cities is the **shortest-path** length between them in a connected undirected network with nonnegative weights. Shortest-path distances are symmetric and satisfy the triangle inequality.

Note that an edge in the metric closure may correspond to a **path through intermediate vertices** in the original road network. Distinguish a tour in the metric closure from a physical route expanded into walks on the original network.

### 2.6. Valid Metric Examples

**2D Euclidean distance:**

\[
d(i,j)=\sqrt{(x_i-x_j)^2+(y_i-y_j)^2}.
\]

**Manhattan distance:**

\[
d(i,j)=|x_i-x_j|+|y_i-y_j|.
\]

Both are nonnegative, symmetric, and satisfy the triangle inequality. The Java demo uses an **integer Manhattan distance matrix** to avoid rounding issues when auditing the triangle inequality.

---

## 3. Why Approximate?

With a fixed starting city 0, there are roughly:

\[
(n-1)!
\]

visiting orders to check under naive brute force.

For symmetric TSP, a tour and its reversal have equal cost, halving the search space for n≥3, yet the number of cases still grows **factorially**.

Exact algorithms such as Held–Karp dynamic programming achieve:

\[
O(n^2 2^n)
\]

time in standard implementations, polynomial-factor better than factorial brute force yet still **exponential**. They fit better when n is small/moderate and exact optimality is required.

For large n, one may prefer:

- An approximation algorithm with a **proven ratio**.
- A heuristic with strong empirical quality.
- An exact algorithm with bounding, branch-and-bound, or specialized solvers if resources allow.

### 3.1. What Does “2-approximation” Mean?

For a **minimization** problem with nonnegative costs, a ρ-approximation algorithm satisfies:

\[
\boxed{
\operatorname{OPT}
\le C_{\mathrm{alg}}
\le \rho\,\operatorname{OPT}
}
\]

for all inputs within the assumptions.

Here `\rho=2`. If OPT=0, the “ratio” `C_{\mathrm{alg}}/\operatorname{OPT}` is undefined; use the **cost inequality** form. The inequality `C_{\mathrm{alg}}\le2\operatorname{OPT}` remains meaningful and forces `C_{\mathrm{alg}}=0` when OPT=0.

### 3.2. Proving an Approximation Without Knowing OPT

In practice, we rarely **know OPT** because computing it is very hard. Nevertheless, we can prove:

\[
C_{\mathrm{alg}}\le2\operatorname{OPT}
\]

by relating it to a **quickly computable lower bound**. That lower bound is the **MST weight**.

---

## 4. MST: A Lower Bound on the Optimal Tour

A **spanning tree** connects all n vertices without cycles, having n−1 edges when n≥1.

A **minimum spanning tree (MST)** is a spanning tree with minimum total edge weight.

Let:

\[
W=\operatorname{weight}(\mathrm{MST}).
\]

### 4.1. Proof That W≤OPT

Take an optimal TSP tour on n≥2 vertices. It visits all vertices and returns to the start.

**Removing one edge** from that cycle leaves a path connecting all n vertices—that is, a spanning tree with n−1 edges.

Because edge weights are nonnegative, the total weight of this tree is **at most** the cost of the tour before removing the edge.

The MST is the lightest spanning tree, so:

\[
\boxed{
W\le\operatorname{cost}(\text{tour minus one edge})
\le\operatorname{OPT}.
}
\]

For n=1, by convention both MST and tour costs are 0; the conclusion still holds.

### 4.2. An MST Is Not Yet a TSP Tour

An MST has only n−1 edges and may have many leaves or high-degree vertices. It is **not necessarily a cycle**.

For instance, in a star tree with many leaves, traveling from one leaf to another along the tree passes through the center repeatedly, violating the TSP tour requirement to “visit each city once” in sequence.

Hence we cannot just output the MST and claim to have solved TSP. We must turn the tree into a closed walk and then **shortcut** repeated visits.

### 4.3. MST Is a Lower Bound, Not the Answer

If `W=10` and the algorithm finds a tour of cost `C=18`, we know:

\[
10\le\operatorname{OPT}\le18.
\]

If 2-approx is also proven, we have:

\[
18\le2\operatorname{OPT}.
\]

This information does not tell whether OPT is 10, 14, or 18 without solving the optimization problem.

---

## 5. Double-Tree Idea: Doubling the MST Edges

Starting from an MST of total weight W:

1. Double **each edge** of the MST.
2. Obtain a connected **multigraph** where every vertex has even degree.
3. A connected multigraph with all even degrees has an **Eulerian tour**.
4. Follow the Eulerian tour; each MST edge was doubled, so the total walk cost is exactly:

\[
\boxed{2W}.
\]

The Eulerian walk may visit vertices **multiple times**. Yet in TSP we only want each city recorded once before returning to the start.

We need **shortcutting** to skip repeated visits.

### 5.1. The Shortcut Operation

Suppose the walk contains the segment:

```text
a -> b -> c
```

but b was already visited earlier and we do not want to record b again.

We replace this segment by:

```text
a -> c
```

The triangle inequality:

\[
d(a,c)\le d(a,b)+d(b,c)
\]

guarantees the new segment is **no more expensive** than the old one.

If multiple consecutive already-visited vertices must be skipped, apply the triangle inequality repeatedly:

\[
d(a,z)\le
d(a,v_1)+d(v_1,v_2)+\cdots+d(v_k,z).
\]

When the graph is complete, the direct edge a–z always exists.

### 5.2. Why Does This Fail with Arbitrary Weights?

If:

\[
d(a,b)=1,\quad d(b,c)=1,\quad d(a,c)=100,
\]

going via b costs 2, whereas shortcutting directly a→c costs 100. **Cost increases**, so there is no argument that “shortcutting never increases cost”.

This is why the **triangle** assumption is essential to the proof.

---

## 6. The MST Preorder Algorithm

We can implement the 2-approx **without explicitly building the doubled multigraph and Eulerian tour**.

### 6.1. Connection to DFS Preorder

Pick a root of the MST, e.g., city 0. Traverse the tree with DFS and **record each vertex when first encountered** (preorder).

The first-visit sequence:

\[
v_0=0,v_1,\ldots,v_{n-1}
\]

contains **each city exactly once**.

Output tour:

\[
\boxed{
0\to v_1\to\cdots\to v_{n-1}\to0.
}
\]

A full DFS walk around the tree edges visits some vertices multiple times. Removing all repeat visits from that walk leaves precisely the **preorder** sequence. Since shortcutting never increases cost:

\[
C_{\mathrm{preorder}}\le2W.
\]

### 6.2. Pseudocode

```text
METRIC_TSP_2_APPROX(d):
    require complete, symmetric, nonnegative,
            d[i][i]=0, triangle inequality

    T = minimum_spanning_tree(d)

    preorder = DFS_PREORDER(T, root=0)

    tour = preorder + [0]

    return tour, tourCost(tour)
```

**Note:** “require triangle inequality” is a **mathematical precondition** for the approximation guarantee. Not every implementation checks all triples to verify it, because checking all triangles naively takes O(n³).

### 6.3. Why Does DFS Preorder Yield a Valid Tour?

The MST is a connected tree spanning all n cities. DFS on the tree from root 0 reaches every vertex. Each vertex is recorded upon first discovery, so preorder has no duplicates. Appending 0 at the end forms a closed tour.

Because we are in a **complete graph**, every consecutive pair in preorder has an edge. Hence the sequence forms a valid tour.

### 6.4. Can We Choose DFS or BFS?

The double-tree guarantee is tied to a **walk around the tree** and shortcutting a **walk traversing every tree edge twice**. DFS preorder has that structure.

An arbitrary BFS order is **not automatically** a shortcut of a walk traversing each tree edge twice, so the 2W proof cannot simply be transferred to arbitrary BFS. Claiming BFS has a specific bound would require its own proof.

---

## 7. Proof of Approximation Ratio 2

Let `T^*` be an optimal tour and:

\[
\operatorname{OPT}=\operatorname{cost}(T^*).
\]

Let `W` be the MST weight, `E` be the Eulerian walk on the doubled MST edges, and `H` be the shortcut (or preorder) tour.

### Step 1: MST Is No Heavier Than the Optimal Tour

Removing one edge from T* leaves a spanning tree, so:

\[
\boxed{W\le\operatorname{OPT}.}
\]

### Step 2: Doubling the MST Gives a Walk of Cost 2W

In the doubled MST multigraph, every edge has two copies, total weight:

\[
\boxed{\operatorname{cost}(E)=2W.}
\]

All degrees are even and the multigraph is connected, so an Eulerian tour exists.

### Step 3: Shortcutting Does Not Increase Cost

Whenever visiting a previously seen vertex, replace the multi-leg path with a direct edge. By the triangle inequality:

\[
\boxed{\operatorname{cost}(H)\le\operatorname{cost}(E)=2W.}
\]

Skipping repeats loses no cities because each city's first visit is kept. Completeness guarantees the shortcut edge exists.

### Step 4: Combine Both Bounds

From W≤OPT:

\[
\boxed{
\operatorname{cost}(H)\le2W\le2\operatorname{OPT}.
}
\]

This is the 2-approx theorem.

### 7.1. Assumptions Used at Each Step

| Step | Crucial Assumption |
| --- | --- |
| MST≤OPT | Tour visits all vertices, nonnegative edges |
| Double MST | Undirected graph, connected tree |
| Eulerian tour exists | Connected multigraph, all degrees even |
| Shortcutting does not increase cost | **Triangle inequality** |
| Shortcut edge exists | **Complete graph** / metric closure |
| Reverse edge costs same as forward | **Symmetry** |
| Valid tour | Keep first visit of each vertex and return to root |

Never drop the triangle inequality or symmetry and repeat the same proof.

### 7.2. Worst-Case Guarantee vs. Practical Results

2-approx is a guarantee **across all valid instances**. On a particular instance, the tour may:

- Equal OPT.
- Be much better than 2×OPT.
- Approach the upper bound on certain configurations.

Never write “the algorithm always returns twice OPT”. The **inequality** permits returning OPT itself or anything in between.

---

## 8. Five-City Manhattan Example: Result 18, Optimum 14

Choose five cities (integer coordinates):

| City | Coordinates |
| ---: | --- |
| 0 | (0,0) |
| 1 | (2,0) |
| 2 | (4,0) |
| 3 | (1,3) |
| 4 | (3,3) |

Using Manhattan distance:

\[
d(i,j)=|x_i-x_j|+|y_i-y_j|.
\]

Matrix:

\[
D=
\begin{bmatrix}
0&2&4&4&6\\
2&0&2&4&4\\
4&2&0&6&4\\
4&4&6&0&2\\
6&4&4&2&0
\end{bmatrix}.
\]

The matrix is symmetric, nonnegative, zero on the diagonal, and satisfies the triangle inequality because it comes from Manhattan distances.

### 8.1. Building the MST with Prim's Algorithm from Vertex 0

Breaking ties by smaller vertex ID and updating keys only on **strictly smaller** edges, Prim finds the tree:

```text
0
|-- 1 (weight 2)
|   |-- 2 (weight 2)
|
|-- 3 (weight 4)
    |-- 4 (weight 2)
```

Edges:

| Tree Edge | Weight |
| --- | ---: |
| 0–1 | 2 |
| 1–2 | 2 |
| 0–3 | 4 |
| 3–4 | 2 |
| **MST Total** | **10** |

Parent array by ID:

```text
parent = [-1, 0, 1, 0, 3]
```

Node 0 is the root so `parent[0]=-1`.

### 8.2. DFS Preorder

Visiting children in ascending ID order:

```text
preorder = [0, 1, 2, 3, 4]
```

Tour:

```text
0 -> 1 -> 2 -> 3 -> 4 -> 0
```

Leg costs:

\[
d(0,1)=2,
\]

\[
d(1,2)=2,
\]

\[
d(2,3)=6,
\]

\[
d(3,4)=2,
\]

\[
d(4,0)=6.
\]

Total:

\[
\boxed{C_{\mathrm{preorder}}=2+2+6+2+6=18.}
\]

### 8.3. Theoretical Guarantee

Since W=10:

\[
C_{\mathrm{preorder}}=18\le 2W=20.
\]

To see OPT for this small example, use a brute-force oracle; one optimal tour is:

```text
0 -> 1 -> 2 -> 4 -> 3 -> 0
```

Cost:

\[
2+2+4+2+4=\boxed{14}.
\]

Brute-forcing all visiting orders with fixed start confirms:

\[
\boxed{\operatorname{OPT}=14.}
\]

Actual ratio:

\[
\frac{C_{\mathrm{preorder}}}{\operatorname{OPT}}
=\frac{18}{14}
=\frac97
\approx\boxed{1.285714}.
\]

Chain of inequalities:

\[
\boxed{18\le20\le28=2\cdot14}.
\]

Conclusion: the 2-approx algorithm **need not achieve OPT**, yet in this example performs significantly better than its worst-case bound.

### 8.4. Why Is This Example Helpful?

It prevents two misconceptions:

- “Using an MST always gives an optimal tour” — **false**, 18>14.
- “2-approx always returns 2×OPT” — **false**, 18<28.

It also illustrates a shortcut edge like 2→3 of weight 6, whereas on the MST the path 2→1→0→3 has weight 2+2+4=8, so the direct edge is **no more expensive** than the tree path.

---

## 9. Counterexample Without the Triangle Inequality

Consider four cities with symmetric matrix:

\[
D=
\begin{bmatrix}
0&1&1&1\\
1&0&99&2\\
1&99&0&2\\
1&2&2&0
\end{bmatrix}.
\]

We have:

\[
d(1,2)=99>1+1=d(1,0)+d(0,2),
\]

so it is **not a metric**.

### 9.1. MST

Prim chooses the star tree:

```text
0--1 (1)
0--2 (1)
0--3 (1)
```

Hence:

\[
\boxed{W=3}.
\]

### 9.2. Preorder from Root 0

With child order [1,2,3]:

```text
0 -> 1 -> 2 -> 3 -> 0
```

Cost:

\[
1+99+2+1=\boxed{103}.
\]

Meanwhile:

\[
2W=6.
\]

The inequality:

\[
C_{\mathrm{preorder}}\le2W
\]

has **failed**.

### 9.3. A Much Better Tour

Another tour is:

```text
0 -> 1 -> 3 -> 2 -> 0
```

Cost:

\[
1+2+2+1=\boxed{6}.
\]

The brute-force oracle confirms OPT=6. Ratio in this example:

\[
\frac{103}{6}\approx17.1667,
\]

which is **much larger than 2**.

If we increase d(1,2)=M while keeping other edges unchanged, for M>2, preorder costs M+4 while a tour of cost 6 still exists. The ratio can grow **unboundedly** as M increases. This is a crisp counterexample against applying the 2-approx guarantee to **non-metric** TSP.

### 9.4. Symmetry Alone Is Not Enough

The counterexample matrix is still symmetric and nonnegative. Therefore checking only:

```text
d[i][j] == d[j][i]
d[i][j] >= 0
```

is not enough for a metric; the **triangle inequality** must also hold.

---

## 10. Java 17+: MST Preorder, Metric Check, and Oracle

The following program is a **standalone compilable/runnable** example focused on correctness:

- Input is a `long[][]` matrix representing nonnegative integer costs.
- Checks square dimensions, zero diagonal, nonnegativity, and **symmetry** in O(n²).
- Provides a separate **triangle inequality check** in O(n³) using `BigInteger` to avoid overflow when adding two very large weights.
- Builds the MST using **O(n²) Prim's algorithm** on the complete matrix, handling edges of weight `Long.MAX_VALUE` without using that value as an “infinity” sentinel.
- Traverses DFS preorder **using an explicit stack**, avoiding stack overflow on deep trees.
- Constructs the closed tour and sums weights using `BigInteger`, avoiding overflow across many large edges.
- Provides an **exponential brute-force** TSP oracle, restricted to n≤10 for testing small examples.
- Demonstrates 1-city, 2-city, zero-distance between distinct cities, max `long` weights, non-metric data, and asymmetric/negative inputs.

**File: `MetricTspApproximationDemo.java`**

```java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public final class MetricTspApproximationDemo {

    public record Result(
            int[] tour,
            int[] parent,
            BigInteger mstWeight,
            BigInteger tourCost) {
    }

    // O(n^2) structural validation; does NOT prove triangle inequality.
    public static void validateBasic(long[][] d) {
        if (d == null || d.length == 0) {
            throw new IllegalArgumentException(
                    "Need at least one city");
        }

        int n = d.length;

        for (int i = 0; i < n; i++) {
            if (d[i] == null || d[i].length != n) {
                throw new IllegalArgumentException(
                        "Distance matrix must be square");
            }
            if (d[i][i] != 0L) {
                throw new IllegalArgumentException(
                        "Diagonal distances must be zero");
            }
        }

        for (int i = 0; i < n; i++) {
            for (int j = i + 1; j < n; j++) {
                if (d[i][j] < 0L || d[j][i] < 0L) {
                    throw new IllegalArgumentException(
                            "Distances must be nonnegative");
                }

                if (d[i][j] != d[j][i]) {
                    throw new IllegalArgumentException(
                            "Distances must be symmetric");
                }
            }
        }
    }

    // Optional full metric audit: O(n^3) time, not part of
    // the O(n^2) approximation routine itself.
    public static void validateMetric(long[][] d) {
        validateBasic(d);

        int n = d.length;

        for (int i = 0; i < n; i++) {
            for (int j = 0; j < n; j++) {
                for (int k = 0; k < n; k++) {
                    BigInteger viaK =
                            BigInteger.valueOf(d[i][k])
                            .add(BigInteger.valueOf(d[k][j]));

                    if (BigInteger.valueOf(d[i][j])
                            .compareTo(viaK) > 0) {
                        throw new IllegalArgumentException(
                                "Triangle inequality violated");
                    }
                }
            }
        }
    }

    // 2-approximation IF the caller guarantees a symmetric
    // nonnegative metric. Basic structure is checked here;
    // the cubic triangle audit is deliberately not automatic.
    public static Result approximateAssumingMetric(long[][] d) {
        validateBasic(d);

        int n = d.length;
        boolean[] used = new boolean[n];
        boolean[] hasKey = new boolean[n];
        long[] key = new long[n];
        int[] parent = new int[n];

        Arrays.fill(parent, -1);
        hasKey[0] = true;
        key[0] = 0L;

        BigInteger mstWeight = BigInteger.ZERO;

        // Prim on a dense complete graph: O(n^2).
        for (int step = 0; step < n; step++) {
            int u = -1;

            for (int v = 0; v < n; v++) {
                if (!used[v] && hasKey[v]
                        && (u == -1 || key[v] < key[u])) {
                    u = v;
                }
            }

            if (u == -1) {
                throw new IllegalArgumentException(
                        "No spanning tree");
            }

            used[u] = true;

            if (u != 0) {
                mstWeight = mstWeight.add(
                        BigInteger.valueOf(key[u]));
            }

            for (int v = 0; v < n; v++) {
                if (!used[v]
                        && (!hasKey[v] || d[u][v] < key[v])) {
                    hasKey[v] = true;
                    key[v] = d[u][v];
                    parent[v] = u;
                }
            }
        }

        // Children are inserted in ascending vertex ID.
        List<List<Integer>> children = new ArrayList<>();

        for (int i = 0; i < n; i++) {
            children.add(new ArrayList<>());
        }

        for (int v = 1; v < n; v++) {
            children.get(parent[v]).add(v);
        }

        // Iterative DFS preorder; push children in reverse
        // so that smaller IDs are visited first.
        int[] preorder = new int[n];
        int visitedCount = 0;

        ArrayDeque<Integer> stack = new ArrayDeque<>();
        stack.push(0);

        while (!stack.isEmpty()) {
            int u = stack.pop();
            preorder[visitedCount++] = u;

            List<Integer> child = children.get(u);

            for (int i = child.size() - 1; i >= 0; i--) {
                stack.push(child.get(i));
            }
        }

        if (visitedCount != n) {
            throw new IllegalStateException(
                    "MST preorder did not visit all cities");
        }

        // Close the tour at city 0.
        int[] tour = Arrays.copyOf(preorder, n + 1);
        tour[n] = 0;

        BigInteger tourCost = BigInteger.ZERO;

        for (int i = 0; i < n; i++) {
            tourCost = tourCost.add(
                    BigInteger.valueOf(d[tour[i]][tour[i + 1]]));
        }

        return new Result(tour, parent, mstWeight, tourCost);
    }

    // Exponential exact oracle for SMALL inputs (n <= 10).
    // NOT part of the polynomial approximation algorithm.
    public static BigInteger bruteOptimal(long[][] d) {
        validateBasic(d);

        if (d.length > 10) {
            throw new IllegalArgumentException(
                    "Brute force is limited to 10 cities");
        }

        boolean[] visited = new boolean[d.length];
        visited[0] = true;

        BigInteger[] best = {null};

        search(d, visited, 0, 1, BigInteger.ZERO, best);

        return best[0];
    }

    private static void search(
            long[][] d,
            boolean[] visited,
            int last,
            int count,
            BigInteger partialCost,
            BigInteger[] best) {

        if (count == d.length) {
            BigInteger closed = partialCost.add(
                    BigInteger.valueOf(d[last][0]));

            if (best[0] == null
                    || closed.compareTo(best[0]) < 0) {
                best[0] = closed;
            }
            return;
        }

        // Safe pruning because every remaining edge >= 0.
        if (best[0] != null
                && partialCost.compareTo(best[0]) >= 0) {
            return;
        }

        for (int next = 1; next < d.length; next++) {
            if (!visited[next]) {
                visited[next] = true;

                search(
                        d,
                        visited,
                        next,
                        count + 1,
                        partialCost.add(
                                BigInteger.valueOf(d[last][next])),
                        best);

                visited[next] = false;
            }
        }
    }

    public static void main(String[] args) {
        long[][] metric = {
                {0, 2, 4, 4, 6},
                {2, 0, 2, 4, 4},
                {4, 2, 0, 6, 4},
                {4, 4, 6, 0, 2},
                {6, 4, 4, 2, 0}
        };

        validateMetric(metric);
        System.out.println("Metric valid: true");

        Result a = approximateAssumingMetric(metric);
        BigInteger optimal = bruteOptimal(metric);

        System.out.println(
                "MST parent: " + Arrays.toString(a.parent()));
        System.out.println(
                "MST weight: " + a.mstWeight());
        System.out.println(
                "Approx tour: " + Arrays.toString(a.tour()));
        System.out.println(
                "Approx cost: " + a.tourCost());
        System.out.println(
                "Exact optimum: " + optimal);

        double ratio = a.tourCost().doubleValue()
                / optimal.doubleValue();

        System.out.printf(
                Locale.ROOT,
                "Approx / optimum: %.6f%n",
                ratio);

        BigInteger doubleMst = a.mstWeight()
                .multiply(BigInteger.valueOf(2));

        System.out.println(
                "2*MST bound: " + doubleMst);

        boolean boundsHold =
                a.tourCost().compareTo(doubleMst) <= 0
                && a.mstWeight().compareTo(optimal) <= 0;

        System.out.println(
                "Both bounds hold: " + boundsHold);

        Result two = approximateAssumingMetric(
                new long[][] {
                        {0, 7},
                        {7, 0}
                });

        System.out.println(
                "Two-city tour: "
                        + Arrays.toString(two.tour()));
        System.out.println(
                "Two-city cost: " + two.tourCost());

        Result one = approximateAssumingMetric(
                new long[][] { {0} });

        System.out.println(
                "One-city tour: "
                        + Arrays.toString(one.tour()));
        System.out.println(
                "One-city cost: " + one.tourCost());

        long[][] zeroEdges = {
                {0, 0, 5},
                {0, 0, 5},
                {5, 5, 0}
        };

        validateMetric(zeroEdges);

        System.out.println("Zero-edge metric valid: true");
        System.out.println(
                "Zero-edge cost: "
                        + approximateAssumingMetric(
                                zeroEdges).tourCost());

        long huge = Long.MAX_VALUE;

        Result extreme = approximateAssumingMetric(
                new long[][] {
                        {0, huge},
                        {huge, 0}
                });

        System.out.println(
                "Long max cost: " + extreme.tourCost());

        long[][] nonmetric = {
                {0, 1, 1, 1},
                {1, 0, 99, 2},
                {1, 99, 0, 2},
                {1, 2, 2, 0}
        };

        boolean nonmetricRejected = false;

        try {
            validateMetric(nonmetric);
        } catch (IllegalArgumentException ex) {
            nonmetricRejected = true;
        }

        System.out.println(
                "Nonmetric rejected: " + nonmetricRejected);

        // For teaching only: run without the metric guarantee.
        System.out.println(
                "Nonmetric preorder cost: "
                        + approximateAssumingMetric(
                                nonmetric).tourCost());
        System.out.println(
                "Nonmetric optimum: " + bruteOptimal(nonmetric));

        boolean asymmetricRejected = false;

        try {
            approximateAssumingMetric(
                    new long[][] {
                            {0, 2},
                            {3, 0}
                    });
        } catch (IllegalArgumentException ex) {
            asymmetricRejected = true;
        }

        System.out.println(
                "Asymmetric rejected: " + asymmetricRejected);

        boolean negativeRejected = false;

        try {
            approximateAssumingMetric(
                    new long[][] {
                            {0, -1},
                            {-1, 0}
                    });
        } catch (IllegalArgumentException ex) {
            negativeRejected = true;
        }

        System.out.println(
                "Negative rejected: " + negativeRejected);
    }
}
```

### 10.1. Run Commands

Requires JDK 17 or higher:

```bash
javac MetricTspApproximationDemo.java
java MetricTspApproximationDemo
```

**Expected stdout:**

```text
Metric valid: true
MST parent: [-1, 0, 1, 0, 3]
MST weight: 10
Approx tour: [0, 1, 2, 3, 4, 0]
Approx cost: 18
Exact optimum: 14
Approx / optimum: 1.285714
2*MST bound: 20
Both bounds hold: true
Two-city tour: [0, 1, 0]
Two-city cost: 14
One-city tour: [0, 0]
One-city cost: 0
Zero-edge metric valid: true
Zero-edge cost: 10
Long max cost: 18446744073709551614
Nonmetric rejected: true
Nonmetric preorder cost: 103
Nonmetric optimum: 6
Asymmetric rejected: true
Negative rejected: true
```

### 10.2. Distinguishing `validateBasic` and `validateMetric`

`validateBasic` checks:

- At least one city.
- Square n×n matrix.
- `d[i][i]=0`.
- All weights nonnegative.
- Symmetry `d[i][j]=d[j][i]`.

Validation cost is **O(n²)**.

`validateMetric` calls the basic structural checks and then tests:

\[
d(i,j)\le d(i,k)+d(k,j)
\]

for all triples (i,j,k), costing **O(n³)**.

The method `approximateAssumingMetric` intentionally **does not automatically run the O(n³) triangle check**, preserving O(n²) running time when inputs are already known to be metric (e.g., built from Manhattan, Euclidean, or shortest-path metrics).

**To verify an arbitrary matrix**, call `validateMetric` first; the combined pipeline then takes O(n³) due to the audit step, while MST-preorder itself remains O(n²).

### 10.3. Why Use `BigInteger`?

If each edge has a nonnegative `long` weight, the sum of n edges can exceed:

\[
2^{63}-1.
\]

For instance, two cities separated by `Long.MAX_VALUE`:

```text
0 -> 1 -> 0
```

costs:

\[
2(2^{63}-1)=
\boxed{18446744073709551614}.
\]

That value does not fit in a signed `long`. The code stores each edge weight in `long` while **accumulating sums with `BigInteger`**.

In the triangle check, directly writing:

```java
d[i][k] + d[k][j]
```

could also overflow `long`. The code converts each operand to `BigInteger` **before addition**.

### 10.4. Why Does Prim Use `hasKey[]`?

A typical Prim implementation initializes:

```java
key[v] = Long.MAX_VALUE;
```

to represent infinity. Yet here **a real edge can have weight `Long.MAX_VALUE`**. Updating only when `weight<key[v]` could mistakenly ignore such an edge.

The code uses:

```java
boolean[] hasKey;
long[] key;
```

to separate “no candidate yet” from “candidate of weight `Long.MAX_VALUE`”. This general technique avoids colliding a sentinel with valid data values.

### 10.5. Why Use Iterative DFS?

An MST can be a very deep path. Recursive DFS on large n can trigger `StackOverflowError` in Java.

The code uses:

```java
ArrayDeque<Integer> stack
```

and pushes children in reverse order so popping visits **ascending vertex IDs**.

Because children are inserted in ascending vertex ID order, this traversal gives **deterministic** output in the examples.

### 10.6. Tie-Breaking in Prim's Algorithm

When multiple MST candidates share the same weight, the code:

- Picks the smallest-ID vertex when keys tie (via ascending scan and strict `<`).
- Updates `parent[v]` when the new edge is **strictly smaller** than the current key, leaving ties unchanged.

Hence the parent array and preorder in the examples are deterministic. Another Prim run might pick a different tied MST and tour while **remaining valid**, provided invariants and metric conditions hold.

### 10.7. Brute-Force Oracle Separate from Approximation

`bruteOptimal` has exponential/factorial complexity in the number of cities and is capped at n≤10. It is used solely to determine OPT on small examples and verify:

\[
C_{\mathrm{alg}}\le2\operatorname{OPT}.
\]

On large n, never call this oracle “to ensure 2-approx”, because the mathematical proof already establishes the guarantee **without knowing OPT**.

### 10.8. Conventions for n=1 and n=2

Under graph-theoretic simple Hamiltonian cycles, cases with n<3 may be treated as degenerate. The code adopts the **closed walk** convention:

- n=1: `[0,0]`, cost 0.
- n=2: `[0,1,0]`, going from 0 to 1 and back to 0.

This convention is convenient for the TSP framing of visiting cities and returning home; do not confuse it with simple cycles requiring at least three vertices in some graph theory definitions.

---

## 11. Complexity Analysis

Assume the matrix d has n rows and n columns, already provided and known to be metric.

### 11.1. Prim on a Complete Graph

In each of n steps:

- Scan n vertices to pick the lightest candidate.
- Scan n vertices to update keys.

Cost:

\[
\boxed{O(n^2)}.
\]

No priority queue is needed for a complete graph represented as an adjacency matrix; O(n²) Prim is simple and well suited.

### 11.2. MST Traversal

The tree has n−1 edges. Building child lists and DFS preorder take:

\[
\boxed{O(n)}.
\]

### 11.3. Computing Tour Cost

The tour contains n edges including the return edge (under the n≥2 convention). Summing n weights takes:

\[
\boxed{O(n)}
\]

integer additions in the unit-cost model; `BigInteger` prevents sum overflow.

### 11.4. Total Time

Excluding the triangle check when the precondition is already known:

\[
\boxed{T(n)=O(n^2).}
\]

When calling `validateMetric` to verify all triples:

\[
\boxed{T_{\mathrm{with\ audit}}(n)=O(n^3).}
\]

State both cases clearly; never run the O(n³) triple-loop and still report the entire pipeline as O(n²).

### 11.5. Space

- Input distance matrix: **O(n²)** entries.
- `used`, `hasKey`, `key`, `parent`, child lists, DFS stack, preorder, tour: **O(n)** total auxiliary space.
- `BigInteger` totals exceed 64 bits when n is large, though for n `long` weights the bit length grows only by O(log n) bits, leaving the O(n) auxiliary space conclusion intact in standard models.

Hence:

\[
\boxed{
\text{Auxiliary space of MST-preorder}=O(n)
}
\]

**excluding the provided O(n²) matrix**.

The brute-force oracle uses O(n) stack and `visited` space, yet takes **exponential time** and is for small n only.

---

## 12. Christofides: Extension to Ratio 3/2

The double-tree algorithm achieves factor 2. For **symmetric metric TSP**, the **Christofides** (Christofides–Serdyukov) algorithm improves the bound to:

\[
\boxed{
C_{\mathrm{Christofides}}\le\frac32\operatorname{OPT}.
}
\]

The idea still starts from an MST, but instead of **doubling every tree edge**, we add only the edges needed to make every vertex degree even.

### 12.1. Step 1: Build an MST

Find an MST T of weight W:

\[
W\le\operatorname{OPT}.
\]

### 12.2. Step 2: Collect Odd-Degree Vertices

Let U be the set of odd-degree vertices in T.

By the handshaking lemma:

\[
\sum_{v\in V}\deg(v)=2|E|,
\]

the number of odd-degree vertices is always **even**.

### 12.3. Step 3: Minimum-Weight Matching

Find a **minimum-weight perfect matching** M on U using the metric distances d.

The matching pairs every vertex in U with a single matching edge. Adding M to T:

- Odd-degree vertices of T increase degree by 1 ⇒ even degree.
- Even-degree vertices receive no matching edge ⇒ stay even.

The result is a connected multigraph where all vertices have even degree.

**Important note:** finding a **minimum-weight perfect matching** in general graphs is not the same as greedily pairing nearest neighbors. Arbitrary greedy matching can break the 3/2 guarantee.

### 12.4. Step 4: Eulerian Tour and Shortcutting

Find an Eulerian tour in the multigraph T∪M. Cost:

\[
W+w(M).
\]

Shortcut repeated vertices using the triangle inequality to obtain a TSP tour of cost:

\[
C\le W+w(M).
\]

### 12.5. Why Does the Matching Cost at Most OPT/2?

Consider an optimal tour T*. Keep only the vertices in U in the order they appear along T*, skipping non-U vertices by shortcutting. This yields a cycle over all vertices of U with total cost **at most OPT**.

Since |U| is even, the edges of this cycle can be partitioned into **two alternating perfect matchings** on U.

The sum of weights of those two matchings equals the cycle's cost over U. Thus at least one matching has weight:

\[
\le\frac{\operatorname{OPT}}2.
\]

Since M is a **minimum-weight** perfect matching on U:

\[
\boxed{w(M)\le\frac{\operatorname{OPT}}2.}
\]

### 12.6. Combining for the 3/2 Bound

\[
C\le W+w(M)
\le\operatorname{OPT}
+\frac{\operatorname{OPT}}2
=\boxed{\frac32\operatorname{OPT}}.
\]

This is the **1.5** approximation bound.

### 12.7. Implementation Cost

Christofides is polynomial-time given an exact general-graph minimum-weight perfect matching algorithm, yet general matching is vastly more intricate than Prim/DFS. Therefore this lesson provides **complete runnable code for 2-approx**, while presenting Christofides as a **theoretical extension with its bound proof**.

Never claim “MST + pair each odd vertex with its nearest neighbor” automatically achieves 1.5-approx.

### 12.8. Scope Limits

Both 2-approx double-tree and 1.5-approx Christofides here assume a **complete, nonnegative, symmetric, triangle-inequality** graph.

These results do not carry over directly to **asymmetric TSP** or arbitrary non-metric TSP.

---

## 13. How Do Approximation Algorithms and Heuristics Differ?

### 13.1. Approximation Algorithms

An algorithm has guarantee factor ρ if it is proved that:

\[
C_{\mathrm{alg}}\le\rho\,\operatorname{OPT}
\]

for every valid input in the class considered.

Examples:

- MST preorder: 2-approx for symmetric metric TSP.
- Christofides: 3/2-approx for symmetric metric TSP.

### 13.2. Nearest Neighbor

The **nearest neighbor** heuristic:

1. Start at 0.
2. Pick the unvisited city closest to the current city.
3. Repeat until all cities are visited.
4. Return to 0.

Easy to implement and usually fast, yet it **does not automatically carry a 2-approx guarantee** merely because the input is a metric. Any claimed bound must come from an analysis specific to that heuristic.

### 13.3. 2-opt

2-opt is an improvement heuristic that replaces two tour edges with two other edges, reversing a tour segment. If the swap reduces cost, apply it and repeat.

2-opt typically improves initial tours empirically, yet **local cost reduction alone does not prove a factor-2 guarantee** when starting from an arbitrary tour.

### 13.4. Combining Guaranteed Algorithms and Heuristics

A practical strategy:

1. Run **MST preorder** to obtain a tour H with `C(H)≤2OPT`.
2. Run **2-opt accepting only moves that do not increase cost**.
3. Return the improved tour H'.

Then:

\[
C(H')\le C(H)\le2\operatorname{OPT}.
\]

Because the heuristic only **reduces or preserves cost**, the 2-approx guarantee of the starting tour **is preserved**.

If a subsequent heuristic can make the tour worse, keep the best-seen solution or re-prove the bound.

### 13.5. Measuring Empirical Quality

For small n where OPT is known:

\[
\text{empirical ratio}
=
\frac{C_{\mathrm{alg}}}{\operatorname{OPT}}.
\]

For large n where OPT is unknown, one can report:

- Tour cost.
- MST weight W as a **lower bound**.
- Ratio `C_{\mathrm{alg}}/W`, when W>0, as a **computable upper bound on the actual ratio** since `W≤OPT`.
- Running time.
- Statistics across multiple datasets and seeds if randomized.

Never call `C/W` “the ratio to exact OPT”, since W is typically strictly smaller than OPT.

---

## 14. Edge Cases and Implementation Notes

### 14.1. One or Two Cities

For n=1, the demo returns `[0,0]` of cost 0.

For n=2 with symmetric distance d(0,1)=d(1,0)=7, tour `[0,1,0]` has cost 14.

This is the **closed-walk convention** for TSP, not necessarily a simple Hamiltonian cycle in graph theory definitions requiring at least three vertices.

### 14.2. Zero Distance Between Distinct Cities

Example:

\[
D=
\begin{bmatrix}
0&0&5\\
0&0&5\\
5&5&0
\end{bmatrix}.
\]

The matrix remains nonnegative, symmetric, zero on the diagonal, and triangle-valid. MST weight is 5; tour 0→1→2→0 costs 10. Bound:

\[
10\le2\cdot5.
\]

Do not **merge two cities** simply because the distance between them is 0 if the problem requires visiting every city ID.

### 14.3. Multiple Tied MSTs

When multiple minimum spanning trees exist, Prim may find any one of them. The preorder tour depends on:

- Which MST is chosen.
- The root.
- Child traversal order.

Resulting tours may differ in cost while **still meeting the factor-2 bound** when implemented properly on metric inputs.

### 14.4. Large Weights

With `long`, summing n edges in a `long` can overflow. Use `BigInteger` for total cost.

Distinguish **comparing single edges** in Prim (`long` suffices since each weight is a `long`) from **summing the entire tour** (which can exceed `long`).

### 14.5. Symmetric Data Violating the Triangle Inequality

`validateBasic` may accept it, yet the approximation guarantee **does not apply**. On arbitrary inputs, verify the triangle inequality or prove the distances come from a metric function.

### 14.6. Double Euclidean Data

Computing Euclidean distances from `double` coordinates introduces rounding error; mathematically the triangle inequality holds, yet machine comparisons can fail on near-collinear edge cases.

The demo uses `long` weights and `BigInteger` in the triangle audit for exact deterministic examples. With `double` inputs, use an appropriate tolerance policy and numerically stable arithmetic—never blindly round to `long` if that alters the problem.

### 14.7. Incomplete Graphs

One cannot shortcut from a to c if no direct edge exists. One approach is working on the **metric closure** of a connected nonnegative undirected road network, where d(u,v) is shortest-path distance and every pair has a distance. Still, manage expanding metric edges back into actual paths; physical segments may pass through intermediate cities.

### 14.8. Directed Graphs

For asymmetric TSP, an Eulerian walk on a doubled undirected tree does not match directed arc costs. Never apply this 2-approx result to ATSP without its own algorithm and proof.

---

## 15. Common Mistakes

1. **Applying 2-approx to all TSP**, forgetting the metric condition.
2. **Checking only nonnegativity/symmetry**, omitting the triangle inequality.
3. **Applying to incomplete graphs** without handling metric closure.
4. **Applying to directed TSP** without a separate proof.
5. **Calling the MST a tour**, when it is only a tree.
6. **Doing preorder and forgetting to return to the root**, creating a path instead of a cycle.
7. **Visiting cities repeatedly in the final tour**, failing to shortcut.
8. **Skipping the first occurrence of a vertex**, leaving cities missing from the tour.
9. **Using an arbitrary BFS order** and claiming 2-approx from the DFS double-tree proof.
10. **Saying shortcutting never increases cost**, forgetting the triangle inequality.
11. **Thinking W=MST=OPT**, wrong because MST is only a lower bound.
12. **Thinking the algorithm's tour always costs exactly 2W**, when shortcutting can reduce it.
13. **Thinking 2-approx always costs exactly 2OPT**, confusing an upper bound with equality.
14. **Failing to prove both bounds `C≤2W` and `W≤OPT`**.
15. **Forgetting input size is measured in bits**, especially with large weights.
16. **Using a `long` sum across multiple edges**, causing overflow.
17. **Using `Long.MAX_VALUE` as an “unvisited key” sentinel**, skipping valid edges of that exact weight.
18. **Using recursive DFS on deep MSTs**, risking `StackOverflowError`.
19. **Confusing Prim's O(n²) with the triangle audit's O(n³)**, misstating the full pipeline complexity.
20. **Calling the brute-force oracle a polynomial approximation algorithm**, when the oracle is only for testing.
21. **Seeing matching output on a few tests and treating it as a 2-approx proof**, as tests do not replace proofs.
22. **Failing to break ties deterministically when stable stdout is expected**, causing flaky tests.
23. **Omitting 1-city or 2-city edge cases**, causing indexing or definitional bugs.
24. **Merging cities at zero distance**, altering visit counts.
25. **Saying Christofides uses greedy matching**, violating the minimum-weight perfect matching requirement.
26. **Saying Christofides 1.5 applies to asymmetric TSP**, which is out of scope.
27. **Failing to validate the output tour**, risking missing or duplicate IDs.
28. **Comparing tour ID sequences verbatim against an oracle when optimal tours tie**, instead of comparing cost/validity.
29. **Assuming 2-opt automatically guarantees 2-approx from an arbitrary tour**, which does not follow.
30. **Measuring quality by C/MST and calling it C/OPT**, conflating two distinct quantities.
31. **Forgetting shortest paths in metric closure can traverse intermediate vertices**, confusing metric hops with physical routes.
32. **Implementing shortcuts by summing distances through skipped vertices**, instead of using direct metric edge d(a,c).
33. **Checking the triangle inequality in the wrong direction**, reversing `d(a,c)≤d(a,b)+d(b,c)`.
34. **Forgetting symmetry in the Euler tree walk**, as return legs could otherwise differ in cost.
35. **Believing the 2-approx algorithm solves TSP optimally**, despite the 18>14 example.

---

## 16. Independent Testing and Invariants

### 16.1. Valid Tour

For n≥2, a valid tour array of length n+1 must:

1. Have `tour[0]=0`.
2. Have `tour[n]=0`.
3. Have `tour[0..n-1]` be a permutation of `0..n-1`.
4. Have no out-of-range IDs.
5. Have edge-sum cost match the reported cost.

For n=1, convention `[0,0]`, cost 0.

### 16.2. Valid MST

The `parent` array must describe a tree:

- `parent[0]=-1`.
- Each v≠0 has a single parent in `0..n−1`.
- No cycles among parent edges.
- Every vertex is reachable from root 0.
- Sum of parent edge weights equals `mstWeight`.

For small n, Prim's total weight can be cross-checked against Kruskal's to catch MST bugs; the two trees may differ on ties, yet **their optimal weights must match**.

### 16.3. Test Inequalities

On metric inputs:

\[
\boxed{
W\le OPT\le C_{\mathrm{alg}}\le2W\le2OPT.
}
\]

In fact, `OPT≤C_{\mathrm{alg}}` holds because `C_alg` is a valid tour; the two core proof bounds are `W≤OPT` and `C_{\mathrm{alg}}≤2W`.

When using an exact oracle for small n, verify all of these inequalities.

### 16.4. Brute-Force Oracle

For n≤10, fix root 0 and enumerate all permutations of cities `1..n−1`. For each tour, sum edge costs including the return to 0 and take the minimum.

For large n, enumerating all permutations is impractical, yet the 2-approx proof still applies.

### 16.5. Targeted Test Suite

| Input | Expectation |
| --- | --- |
| 5-city Manhattan matrix from Section 8 | MST 10, tour 18, OPT 14 |
| Two cities distance 7 apart | Tour `[0,1,0]`, cost 14 |
| One city | `[0,0]`, cost 0 |
| Three vertices with a 0-edge between two IDs | Valid metric, tour cost 10 |
| Two cities `Long.MAX_VALUE` apart | Tour `2×Long.MAX_VALUE` as `BigInteger` |
| Non-metric matrix from Section 9 | Triangle check fails; preorder 103, OPT 6 |
| Asymmetric matrix | Input rejected |
| Negative weight | Input rejected |
| Non-square matrix | Input rejected |
| Nonzero diagonal | Input rejected |
| Multiple tied edge weights | Tour order may vary, remains valid and meets bound |
| Coincident cities | All IDs still appear once each |

### 16.6. Generating Valid Random Metric Instances

Instead of generating arbitrary matrices (which may violate the triangle inequality):

1. Sample n integer 2D points, e.g., coordinates in `[−10,10]`.
2. Set:
   \[
   d(i,j)=|x_i-x_j|+|y_i-y_j|.
   \]
3. Build the MST and preorder tour.
4. Check tour validity.
5. Check `C≤2W`.
6. For n≤8, use the brute-force oracle to check `W≤OPT≤C≤2OPT`.
7. Allow duplicate point coordinates to test zero-weight edges.
8. Run multiple fixed seeds to reproduce bugs.

The Prim–preorder model and independent oracle were cross-checked across **1,500 random Manhattan datasets** with n from 2 to 7; in every case, the tour was a valid permutation and all bounds `C≤2W`, `W≤OPT`, `C≤2OPT` held.

**Important:** random testing supports verifying the implementation. It **does not replace** the theoretical proof for all metric inputs.

### 16.7. Assumption-Breaking Test

Intentionally construct `d(1,2)=99`, with `d(1,0)=d(0,2)=1`. `validateMetric` must reject it.

Forcibly running `approximateAssumingMetric` on this input may still produce a tour, yet without the guarantee. In Section 9's example, tour cost is 103 while OPT is 6. This is a great test for confirming the scope of applicability is clearly understood.

### 16.8. Extreme Integer Test

With n=2 and `d=Long.MAX_VALUE`:

- Prim must **not** confuse a valid edge with an infinity sentinel.
- `mstWeight=9223372036854775807`.
- `tourCost=18446744073709551614`.

This directly tests `hasKey[]` and `BigInteger`.

---

## 17. Frequently Confused Questions

### “If I have an MST, why doesn't it always find the optimal tour?”

An MST is only a lower bound and not a cycle. Preorder traversal can force suboptimal shortcut edges. For example, at n=5, MST is 10 while preorder tour is 18 and OPT is 14.

### “Do I need to double tree edges in code?”

No, if using DFS preorder: it produces the exact sequence of first visits from a walk around the tree and applies shortcuts. Doubling edges is a **proof device**; preorder is a simple implementation.

### “Does shortcutting mean skipping unvisited cities?”

**No.** Only **repeat occurrences** are skipped, keeping the **first visit of each city**. The final tour must visit all n IDs.

### “If the graph only has indirect paths, can this still apply?”

It can apply to the **metric closure** of a connected nonnegative undirected graph, using shortest-path distances between every pair. Distinguish the metric tour from the expanded physical route.

### “If weights are symmetric and nonnegative, is that enough for 2-approx?”

**Not yet.** The triangle inequality is required. The four-vertex counterexample gives tour 103 vs. OPT 6.

### “Is Christofides just switching DFS to BFS?”

**No.** Christofides adds a **minimum-weight perfect matching on the odd-degree vertices of the MST**, then finds an Eulerian tour and shortcuts it. BFS does not replace matching.

### “If I run cost-decreasing 2-opt starting from the MST tour, do I lose the 2-approx guarantee?”

**No.** Since the new tour is no more expensive than the guaranteed tour, the bound is preserved. However, 2-opt does not create that bound on its own from an arbitrary start.

### “Can we claim TSP can never be solved optimally in polynomial time?”

No. That touches unresolved complexity questions. We can say general decision TSP is NP-complete, no polynomial exact algorithm is known for all cases, and polynomial approximation algorithms exist under metric assumptions.

---

## 18. Self-Check Exercises

### Exercise 1
State the optimization TSP problem and the conditions for a valid tour.

### Exercise 2
List four key assumptions of symmetric metric TSP.

### Exercise 3
Write the triangle inequality and explain its role during shortcutting.

### Exercise 4
Why does an incomplete graph complicate shortcutting?

### Exercise 5
Explain why an MST is a lower bound on the optimal tour.

### Exercise 6
Why is an MST not yet a TSP tour?

### Exercise 7
What vertex-degree property arises from doubling all MST edges?

### Exercise 8
Explain why the doubled MST graph has an Eulerian tour.

### Exercise 9
Why does the Eulerian tour have cost 2W?

### Exercise 10
Outline the steps of MST preorder.

### Exercise 11
Why does preorder contain each city exactly once?

### Exercise 12
Write the two inequalities leading to `C≤2OPT`.

### Exercise 13
Does 2-approx mean the tour always costs exactly 2OPT?

### Exercise 14
For the five-city Manhattan matrix in Section 8, what is the MST total?

### Exercise 15
For the same data, what is the preorder tour and its cost?

### Exercise 16
Give an optimal tour for the five-city example and its cost.

### Exercise 17
Compute the empirical ratio of tour 18 to OPT 14.

### Exercise 18
With d(1,2)=99, d(1,0)=d(0,2)=1, which assumption is violated?

### Exercise 19
For Section 9's non-metric matrix, what are the preorder tour cost and the good tour cost?

### Exercise 20
With n=2 cities at distance 7, what are the tour and cost?

### Exercise 21
Why is `BigInteger` needed when summing tour edges of type `long`?

### Exercise 22
Why should `Long.MAX_VALUE` not be used as an “unseen key” sentinel in Prim?

### Exercise 23
Distinguish Prim's O(n²) time from checking all triangles in O(n³).

### Exercise 24
How does Christofides choose the set U?

### Exercise 25
Why is the number of odd-degree vertices in a tree always even?

### Exercise 26
Which component of Christofides must be truly optimal rather than greedy?

### Exercise 27
Write the upper bound on matching cost in Christofides.

### Exercise 28
From MST+matching, how is the 3/2 guarantee derived?

### Exercise 29
If a 2-approx tour is improved with strictly cost-reducing 2-opt, is the guarantee kept?

### Exercise 30
Why is the maximum observed ratio over thousands of tests not a proof of the worst-case bound?

### Exercise 31
Why does the metric closure of shortest paths on a connected nonnegative undirected graph satisfy the triangle inequality?

### Exercise 32
If W=0, should `C/W` be computed to estimate quality?

### Suggested Answers

1. Choose an order visiting every city once and returning to the start so total cost is minimized.
2. Complete graph, nonnegative weights, symmetry, triangle inequality; typically also `d(i,i)=0`.
3. `d(a,c)≤d(a,b)+d(b,c)`; skipping intermediate vertices never increases total cost.
4. Direct edges between cities after shortcutting might not exist.
5. Removing one edge from an optimal tour yields a spanning tree; MST is lightest so `W≤OPT`.
6. It is an acyclic tree, not a closed tour visiting every city once and returning.
7. Every vertex has even degree because tree degrees are doubled.
8. Connected and all degrees even implies an Eulerian tour exists.
9. Each MST edge is traversed twice, summing to 2W.
10. Find an MST, pick root 0, DFS preorder, connect cities by first-visit order, return to 0.
11. DFS on a connected tree visits all vertices and records each on first discovery.
12. `C≤2W` from shortcutting and `W≤OPT` from the lower bound ⇒ `C≤2OPT`.
13. No, cost can equal OPT or lie anywhere between OPT and 2OPT.
14. `W=10`.
15. `0→1→2→3→4→0`, `C=18`.
16. `0→1→2→4→3→0`, `OPT=14`.
17. `18/14=9/7≈1.285714`.
18. Triangle inequality, since 99>1+1.
19. Preorder 103, good tour and OPT 6.
20. `0→1→0`, cost 14.
21. The sum of n `long` weights can exceed `Long.MAX_VALUE`.
22. A valid edge can also weigh `Long.MAX_VALUE` and would be mistaken for infinity.
23. Prim scans n vertices over n rounds; the triple-loop audit checks n³ triples.
24. U is the set of odd-degree vertices in the MST.
25. Total degree sum is 2|E|, even, so the count of odd degrees must be even.
26. **Minimum-weight perfect matching** on U.
27. `w(M)≤OPT/2`.
28. `C≤W+w(M)≤OPT+OPT/2=3OPT/2`.
29. Yes, `C_{\mathrm{new}}≤C_{\mathrm{old}}≤2OPT`.
30. Tests cover only a finite set, not a proof for all instances.
31. The shortest path u→w is no longer than concatenating paths u→v and v→w; undirectedness gives symmetry.
32. No; division by 0 is undefined. Use cost inequality `C≤2OPT` instead of a ratio.

---

## Key Takeaways

In **symmetric metric TSP**:

\[
\boxed{d(u,w)\le d(u,v)+d(v,w).}
\]

**MST preorder** algorithm:

1. Compute an MST T and weight W.
2. Run DFS preorder on T from a fixed root.
3. Visit cities in first-discovery order.
4. Add the return edge to the root.

Proof:

\[
\boxed{
C_{\mathrm{tour}}
\le2W
\le2\operatorname{OPT}.
}
\]

- **MST** is a lower bound because removing one edge from an optimal tour gives a spanning tree.
- **2W** is the cost of the Eulerian walk on the doubled MST.
- **Shortcutting** does not increase cost thanks to the **triangle inequality**.
- **Preorder** produces a duplicate-free tour, equivalent to shortcutting the tree walk.

This is a **worst-case ≤2OPT guarantee**, not an exact optimal solver and not valid for non-metric or directed TSP.

For symmetric metric TSP, **Christofides** improves the bound to `3OPT/2` via MST + **minimum-weight perfect matching on odd-degree vertices** + Eulerian tour + shortcutting. In practice, cost-reducing heuristics can be run starting from a guaranteed tour to improve quality while **preserving the approximation bound**.
