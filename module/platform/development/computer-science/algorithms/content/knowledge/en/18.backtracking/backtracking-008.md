# Graph Coloring with a Bounded Number of Colors

**Bounded graph coloring** (*graph k-coloring / m-coloring*) is the problem of deciding whether each **vertex** of an **undirected graph** can be assigned a color from a set of at most k colors such that **adjacent vertices always have different colors**. It is a classic example of **backtracking**: build a solution step by step, immediately reject choices violating constraints, and backtrack to try another color when the current branch cannot be completed.

Unlike a greedy algorithm that merely picks the first color that looks valid, **backtracking does not conclude failure when an initial sequence of choices hits a dead end**. It restores state and explores other possibilities. Provided the algorithm explores all legal choices (and prunes only branches proven to have no solution), it finds a solution whenever one exists and reports **impossible** only after ruling out all options.

This lesson covers modeling, invariants, pseudocode, two vertex-selection strategies (fixed order and **DSATUR**), constraint checking, **forward checking**, correctness proofs, complexity, edge cases, and a self-contained **Java 17+** program.

## 1. Exact Problem Statement

Given an undirected graph `G=(V,E)` with `n=|V|` vertices numbered 0..n−1, and an integer `k≥0`. Find a coloring function:

```text
color: V -> {1, 2, ..., k}

for every undirected edge {u,v} in E:
    color[u] != color[v]
```

If such an assignment exists, the graph is called **k-colorable**; we may return a color array of length n. If none exists, return `false` or an outcome indicating no solution.

**The goal here is using at most k colors**, not necessarily using all k colors. For example, an even cycle colorable with 2 colors is also **k-colorable for k=3 or k=4**, even though the solution actually uses only two colors.

**Not edge coloring.** In vertex coloring, adjacent vertices must differ in color; edges sharing a vertex are not constrained to differ in color. Edge coloring has different objects and constraints; do not apply the formulas below directly to it.

### A Valid Coloring Must Satisfy Both Conditions

1. **Color domain:** Each vertex gets an integer from 1 to k; no vertex is left uncolored.
2. **Edge constraints:** Every edge {u,v} has `color[u] != color[v]`.

During backtracking, **0** serves as the **uncolored** marker; 0 is **not a valid color** in the final result.

### Basic Examples

Triangle graph:

```text
     0
    / \
   1---2

Edges: (0,1), (1,2), (2,0)
```

With k=2, no valid coloring exists: if 0 has color 1, both 1 and 2 must have color 2, yet they are adjacent. With k=3, `[1,2,3]` by vertex indices 0,1,2 is valid.

Four-vertex cycle graph:

```text
0 ----- 1
|       |
|       |
3 ----- 2

Edges: (0,1), (1,2), (2,3), (3,0)
```

With k=2, a valid coloring is `[1,2,1,2]`. Non-adjacent vertices **are allowed to share colors**.

## 2. Input Assumptions to Specify

The standard problem in the Java program uses a **simple undirected graph**:

- Vertices are integers 0..n−1.
- Each input edge is a pair [u,v]; the program automatically sets both adjacency entries `adj[u][v]` and `adj[v][u]`.
- **No self-loops** {v,v}. A vertex adjacent to itself requires `color[v] != color[v]`, impossible for any color. The Java code **rejects** self-loops via an exception to enforce the "simple graph" contract; another API might return `impossible`, provided the convention is stated clearly.
- Duplicate edges add no new constraint and are merged when building the adjacency matrix.
- The graph may be disconnected; all connected components must be colored.
- Color count k is non-negative; if n>0 and k=0, coloring is impossible because no colors exist to choose from.
- For an empty graph n=0, an empty color array **is a valid solution** even when k=0.

Do not silently treat directed data as undirected. If asked to color a **directed graph**, clarify the conflict relation (usually ignoring edge direction between endpoints) before converting into a suitable model.

### Does "More Colors Than Vertices" Make It Harder?

For a simple undirected graph of n vertices, **n colors always suffice**: assign a distinct color to each vertex. Hence if k>n, when only requiring **at most k colors**, we can cap the practical palette at:

```text
effectiveK = min(k, n)
```

This loses no solutions: if k≥n a solution always exists for n>0, and any assignment using ≤n colors also uses ≤k colors. The Java code applies this cap to avoid allocating a huge array when k≫n. For n=0, return an empty solution before recursing.

## 3. Decision vs. Finding a Witness vs. Counting vs. Chromatic Number

Similar-sounding problems have different outputs:

| Problem | Question / Output |
| --- | --- |
| **k-colorability (decision)** | Does a coloring with **at most k colors** exist? |
| **Find one coloring** | Return a valid color array or report no solution |
| **Count colorings** | How many valid color assignments exist, with labeled colors? |
| **Chromatic number** `χ(G)` | The **minimum** number of colors needed to color the graph |
| **List coloring** | Each vertex has its **own allowed color list**; must pick from that list |
| **Precoloring extension** | Some vertices have fixed colors; extend without changing locked colors |

The program here solves **decision and finding one witness**, not counting all solutions or directly minimizing color count. To find the chromatic number for small graphs, one can test k from a lower bound up to an upper bound using the decision solver; that still incurs very high worst-case cost.

**Do not confuse labeled assignments with color-agnostic partitions.** Using labeled colors 1,2,3 means permuting color names creates distinct assignments corresponding to the same vertex partition. Counting problems must specify whether colors are treated as distinct labels.

## 4. How Backtracking Represents the Problem

Maintain array `color[0..n−1]`:

- `color[v]=0`: vertex v is uncolored.
- `color[v]=c`, 1≤c≤k: vertex v has been colored c.

At each step:

1. Pick an **uncolored vertex** v.
2. Try colors c from 1 to k sequentially.
3. Temporarily assign c only if **no already-colored neighbor** of v has color c.
4. After assigning, solve the rest recursively.
5. If all vertices are finished, return success.
6. If the branch fails, **undo** `color[v]=0` and try the next color.
7. If no color succeeds, return failure to the caller.

The algorithm only needs to check conflicts with **already-colored vertices**, without testing colors of uncolored vertices inside the local check. Remaining constraints will be checked later when those vertices are colored.

### Search Tree

Each node of the search tree is a **partial color assignment**. Each branch chooses a color for one vertex. If k colors are always available to try, the raw search tree has up to k choices across n levels, meaning around `k^n` leaf assignments. Conflict checks and pruning cut nodes substantially in many cases, yet **do not remove the exponential worst-case bound**.

```text
                 no vertices colored
                  /    |    \
             v0=1    v0=2   ... v0=k
             / | \    ...
          v1=1 v1=2 ...
            X    |
     conflict   continue

When branch X has no valid color left:
  color[v] = 0
  backtrack to try the next color of the prior choice
```

The essence of **backtracking** is **complete state restoration**. If a recursive call assigns a color and fails to reset `color[v]=0` after a failed branch, later branches see "stale" colors from an abandoned path and can return wrong results.

## 5. Basic Backtracking by Fixed Vertex Order

The simplest approach colors vertices in fixed order 0,1,...,n−1:

```text
BACKTRACK(v):
    if v == n:
        return true  // all vertices colored

    for c = 1..k:
        if SAFE(v,c):
            color[v] = c

            if BACKTRACK(v+1):
                return true

            color[v] = 0  // undo

    return false

SAFE(v,c):
    for u = 0..n-1:
        if adjacent(v,u) and color[u] == c:
            return false
    return true
```

Initial call is `BACKTRACK(0)` with `color` all zeros.

If a solution is found, it stops immediately at the first valid solution. If the root call returns false, every valid color choice along the vertex order was tried or rejected for conflicts, so **no k-coloring exists**.

### Key Invariant

At the entry of every backtracking call:

- Colored vertices have colors in 1..k.
- No edge connects two colored vertices of the same color.
- Uncolored vertices have `color=0`.
- Each recursion level controls only **one chosen vertex's color**, and must reset it to 0 if the branch fails.

Checking `SAFE(v,c)` preserves the invariant when adding a vertex. Setting `color[v]=0` restores the caller's invariant.

**No need to recheck the entire graph** on every assignment: edges between previously colored vertices were already verified valid. Only edges incident to v can introduce a new conflict.

## 6. Example Where Greedy Fails Yet Backtracking Succeeds

Consider a **four-vertex path graph** with edge order:

```text
0 -- 2 -- 3 -- 1

Edges: (0,2), (2,3), (3,1)
Limit: k=2
Fixed coloring order: vertices 0,1,2,3
```

An algorithm that picks only the **smallest valid color** and **never backtracks** behaves as follows:

1. Vertex 0 has no colored neighbors → takes color 1.
2. Vertex 1 has no colored neighbors → also takes color 1.
3. Vertex 2 is adjacent to vertex 0 (color 1) → must take color 2.
4. Vertex 3 is adjacent to both vertex 1 (color 1) and vertex 2 (color 2) → **no color left**.

Concluding "the graph is not 2-colorable" here would be wrong. In fact a solution exists:

```text
color[0]=1
color[1]=2
color[2]=2
color[3]=1

Edges:
(0,2): 1 != 2
(2,3): 2 != 1
(3,1): 1 != 2
```

Backtracking can return to **vertex 1**, change its color from 1 to 2, and finish. This proves that "one assignment order and color choice failing" is **not equivalent** to "no valid coloring exists".

**Note:** this graph can be 2-colored in linear time via *bipartite checking* because k=2. The example illustrates backtracking mechanics, rather than recommending backtracking as fastest for every k.

## 7. Which Vertex to Pick First? The DSATUR Heuristic

Order 0..n−1 is simple to implement and prove, yet may explore many unnecessary branches. We can pick **hard-to-color vertices first** to expose conflicts early. A common strategy is **DSATUR** (*Degree of Saturation*).

For an **uncolored** vertex v, its **saturation degree** is:

```text
saturation(v) =
    number of DISTINCT colors already used
    by colored neighbors of v.
```

If v has three colored neighbors with colors [1,1,2], then `saturation(v)=2`, **not 3**. Two neighbors sharing a color eliminate only one color choice.

In the Java code:

1. Prioritize the uncolored vertex with the **highest saturation**.
2. On saturation ties, prefer **higher degree**.
3. If still tied, pick the **smaller vertex index** for deterministic results.

**Degree** in the code is the number of neighbors of v in the original graph, not uncolored neighbor count. Either tie-break style works as a heuristic, provided the implemented choice is documented accurately.

DSATUR detects color-constrained vertices early and cuts trial counts. In a triangle with k=2, once two adjacent vertices receive different colors, the third has no color left. Picking it early lets the branch fail immediately.

### Is DSATUR an Always-Optimal Greedy Algorithm?

**No** if it only colors each vertex with the first fitting color without backtracking. Greedy coloring in DSATUR order is a heuristic that can use more colors than the chromatic number or fail under limit k even when a solution exists.

The program below uses DSATUR **only to select the next vertex**, while still **trying all valid colors and backtracking**. Because no branch is arbitrarily dropped, search completeness is preserved.

**Relation to MRV:** MRV (*minimum remaining values*) selects the variable with the fewest remaining valid values. When every vertex shares the same 1..k palette and has no custom color list, the number of remaining colors for an uncolored vertex is `k−saturation(v)`. Thus prioritizing highest saturation is equivalent to prioritizing fewest available colors in the basic model. When vertices have individual allowed lists or extra constraints, MRV and DSATUR are no longer necessarily identical.

## 8. Safe Pruning via Forward Checking

After tentatively assigning a color, check the uncolored vertices:

> Is there any uncolored vertex for which **all** colors from 1..k are already blocked by colored neighbors?

If so, there is no way to complete the current coloring, because coloring other vertices **cannot remove conflicts with already-fixed vertices**. Hence this branch can be pruned immediately.

```text
FORWARD-CHECK:
    for every uncolored vertex v:
        exists = false
        for c = 1..k:
            if SAFE(v,c):
                exists = true
                break
        if not exists:
            return false
    return true
```

**Forward checking is a necessary condition, not a sufficient condition.** Every vertex having at least one usable color **does not guarantee** uncolored vertices can simultaneously take those colors. For instance, a triangle with k=2 before coloring any vertex: every vertex has 2 available colors, yet the graph is still not 2-colorable.

Therefore, when forward checking returns true, the algorithm **must still continue backtracking**. Only conclude failure when forward checking returns false; never conclude solved merely because all color domains are non-empty.

**Extra cost:** scanning all uncolored vertices and trying colors increases per-node work. On hard graphs it can cut enough branches to pay off, yet is not guaranteed **always faster** than plain backtracking. In this lesson, forward checking is enabled only in DSATUR mode to compare the two solvers.

## 9. Tracing DSATUR on a Four-Vertex Path

Graph has edges (0,2), (1,3), (2,3), k=2.

Vertex degrees:

```text
degree(0)=1
degree(1)=1
degree(2)=2
degree(3)=2
```

Initially every vertex has saturation 0. DSATUR picks vertex 2 because degree=2 and index 2 < 3.

- **Vertex 2:** color 1.
- **Vertex 0:** adjacent to vertex 2 (color 1), saturation=1. Vertex 3 also has saturation=1, yet degree=2 exceeds vertex 0's degree, so **DSATUR picks vertex 3 first**, assigning color 2.
- **Vertex 0:** adjacent to vertex 2 (color 1), saturation=1, gets color 2.
- **Vertex 1:** adjacent to vertex 3 (color 2), gets color 1.

Result in vertex order 0..3:

```text
[2, 1, 1, 2]
```

Valid coloring with **zero backtracks** in this branch. Fixed order 0..3 is still correct yet needs to retry vertex 1's color; the difference is **search efficiency**, not **solvability**.

### Tracking Backtrack Counts

For visibility, the program keeps counters:

- `attempts`: number of tentative color assignments **that passed the SAFE check**.
- `backtracks`: number of times a tentative assignment failed to yield a solution and had to **reset color to 0**.
- `calls`: number of recursive calls entered, including the call at a fully colored state.

On the path above:

```text
Fixed order: 2 undos before finding a solution.
DSATUR + forward checking: 0 undos.
```

Backtrack counts **depend on vertex order, color order, and pruning**. They are not mathematical invariants of the graph and should not judge correctness, only compare efficiency within a specified implementation.

## 10. Proving Correctness of Graph-Coloring Backtracking

### 10.1. Invariant: Every Maintained Partial Assignment Is Valid

Initially all vertices are uncolored, so no edge connects two colored vertices of the same color; the invariant holds.

Assume the invariant holds before coloring v. `SAFE(v,c)` returns true only when **all colored neighbors** of v have colors other than c. Hence after setting `color[v]=c`, every edge between two colored vertices stays valid: edges not touching v are unchanged, and edges touching v were checked.

If the branch fails, setting `color[v]=0` restores the caller's state. Thus the invariant is maintained throughout.

When all vertices are colored, every edge has **both endpoints colored** and was checked when its second endpoint was colored. Therefore the returned array is a **valid coloring**. This proves **soundness**: the algorithm never returns an invalid solution.

### 10.2. Completeness: No Solutions Missed

Fix any hypothetical valid coloring T of the entire graph. Consider a partial state compatible with T.

- The algorithm selects an uncolored vertex v (by fixed order or DSATUR).
- Because T is a valid coloring, color `T[v]` does not conflict with vertices already colored under T. Thus `T[v]` is one of the colors the loop will try.
- Upon choosing `T[v]`, the new state remains compatible with T. The algorithm continues recursing.
- By induction on uncolored vertex count, a branch sequence always leads to T.

If forward checking eliminates a state, some uncolored vertex has **no color** compatible with already-fixed colors. Thus that state **cannot** lie on any complete solution. Forward checking prunes only unsolvable branches, preserving completeness.

Hence if a valid k-coloring exists, backtracking finds a solution; if it finishes exploring and returns failure, none exists. Selecting vertices via DSATUR **does not affect the proof** because it still chooses an uncolored vertex and tries all valid colors.

### 10.3. Termination

Every deeper recursive call **colors exactly one more vertex**, so the uncolored vertex count strictly decreases. Recursion depth is at most n. At each level, the number of colors to try is finite (at most k or min(k,n)). After a branch returns, the algorithm undoes or terminates; thus no infinite cycles exist in the search tree.

### 10.4. Correctness on Multi-Component Graphs

Vertices in different connected components **share no edges**, so they can reuse the same color names. The algorithm operates over the entire color array and all edges; connectivity is not required.

If handling components individually, each component can be colored with up to k colors. Combining component colorings using the same labels 1..k remains valid because no edges cross between components. Splitting by components can save time when components are small.

## 11. Complexity and Solution Limits

Let n=|V|, m=|E|, K=min(k,n) when n>0.

### Fixed-Order Backtracking

- Building adjacency matrix: O(n²+m) initialization time/space for matrix size; the matrix itself uses O(n²) space.
- At each vertex, try up to K colors; checking one color scans n neighbors in O(n).
- The search tree can contain up to `1+K+K²+...+K^n` partial assignment states (crude bound without pruning).

For K≥2, the time bound is often written **O(n·K^(n+1))** counting K color trials per node and O(n) checks; an even simpler safe bound across all K≥1 is **O(n²·(K+1)^n)**. In standard terms, this is **exponential time in n**, often abbreviated O(K^n) when ignoring polynomial factors or treating validity checks as constant.

For K=1, the search tree does not branch by color yet still must scan edge checks; writing `O(K^n)=O(1)` **fails to reflect true cost**. Data setup and checking steps must be included.

### DSATUR and Forward Checking

Each search node must additionally:

1. Select an uncolored vertex by saturation and degree; with an adjacency matrix, scanning candidates and neighbor colors can take O(n²+nK) operations.
2. Try colors; each `SAFE` check takes O(n).
3. After assignment, forward checking can test up to n vertices × K colors × O(n) neighbors = O(n²K).

Thus per-node cost has an upper bound of **O(n²K)**, and node counts still grow exponentially in the worst case. DSATUR/forward checking often cut **actual node counts**, without replacing worst-case complexity proofs.

**Memory:** adjacency matrix O(n²), color/degree arrays O(n), counters O(1), recursion stack O(n), saturation scratch array O(K). Total **O(n²+n+K)**, practically O(n²) for n≥1 and K≤n. Using adjacency lists can save color-checking and saturation work on sparse graphs, though bounds must be recalculated by vertex degree.

### Computational Hardness

Deciding whether a graph can be colored with **3 colors** is **NP-complete** in general. For any fixed color count k≥3, k-colorability is likewise NP-complete in general (barring special graph classes). This explains why backtracking can blow up on large graphs.

Simpler cases:

- **k=0:** Only vertex-less graphs have a solution under the 0-color convention.
- **k=1:** For simple graphs with n>0, solvable **if and only if there are no edges**.
- **k=2:** Solvable **if and only if the graph is bipartite**. Checkable via BFS/DFS in **O(n+m)** with adjacency lists.
- **k≥n:** Every n-vertex simple undirected graph is solvable, since each vertex can receive its own color.
- **Complete graph K_t:** Requires at least t colors.
- **Even cycle:** 2 colors suffice; **odd cycle:** at least 3 colors.

Handle easy cases with dedicated algorithms for performance rather than always using backtracking.

## 12. Complete Java 17+ Program

The code has two modes:

- `Mode.ORDER`: backtracking in **increasing vertex index order**, easy to trace and serving as a reference baseline.
- `Mode.DSATUR`: picks vertex by **highest saturation**, breaking ties by highest degree, then smallest index; after each assignment runs **forward checking** to prune branches whose uncolored vertices lost all color options.

Both return `Result(possible, colors, calls, attempts, backtracks)`. When unsolvable, `possible=false` and `colors=[]`; an empty graph n=0 is solvable with `possible=true` and also `colors=[]`. Therefore **an empty array alone cannot distinguish the two cases**; check the `possible` flag.

Input is an undirected edge list. The program constructs an adjacency matrix and rejects vertex indices outside [0,n−1], malformed edge pairs, self-loops, and negative parameters. Duplicate edges do not alter the graph. Actual tried colors are capped at min(k,n) to avoid allocating huge palettes for k≫n inputs.

Save as file **`BoundedGraphColoringDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;

public class BoundedGraphColoringDemo {
    enum Mode { ORDER, DSATUR }

    record Result(boolean possible, int[] colors,
                  long calls, long attempts, long backtracks) {}

    private static final class Stats {
        long calls;
        long attempts;
        long backtracks;
    }

    static Result solve(int vertexCount, int[][] edges,
                        int maxColors, Mode mode) {
        if (vertexCount < 0) {
            throw new IllegalArgumentException(
                    "vertexCount must be nonnegative");
        }
        if (maxColors < 0) {
            throw new IllegalArgumentException(
                    "maxColors must be nonnegative");
        }
        Objects.requireNonNull(edges, "edges must not be null");
        Objects.requireNonNull(mode, "mode must not be null");

        int n = vertexCount;
        boolean[][] adjacent = new boolean[n][n];
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException(
                        "each edge must have two endpoints");
            }
            int a = edge[0];
            int b = edge[1];
            if (a < 0 || a >= n || b < 0 || b >= n) {
                throw new IllegalArgumentException(
                        "vertex index out of range");
            }
            if (a == b) {
                throw new IllegalArgumentException(
                        "self-loops are not allowed");
            }
            adjacent[a][b] = true;
            adjacent[b][a] = true;
        }

        int[] degree = new int[n];
        for (int v = 0; v < n; v++) {
            for (int u = 0; u < n; u++) {
                if (adjacent[v][u]) {
                    degree[v]++;
                }
            }
        }

        if (n == 0) {
            return new Result(true, new int[0], 0, 0, 0);
        }
        if (maxColors == 0) {
            return new Result(false, new int[0], 0, 0, 0);
        }

        // n colors always suffice for simple undirected graphs.
        int palette = Math.min(maxColors, n);
        int[] colors = new int[n]; // 0 = uncolored
        Stats stats = new Stats();

        boolean possible = backtrack(
                adjacent, degree, colors, palette, mode, stats);

        return new Result(
                possible,
                possible ? colors.clone() : new int[0],
                stats.calls, stats.attempts, stats.backtracks);
    }

    private static boolean safe(
            boolean[][] adjacent, int[] colors,
            int vertex, int candidate) {
        for (int u = 0; u < colors.length; u++) {
            if (adjacent[vertex][u]
                    && colors[u] == candidate) {
                return false;
            }
        }
        return true;
    }

    private static int chooseVertex(
            boolean[][] adjacent, int[] degree,
            int[] colors, int palette, Mode mode) {
        if (mode == Mode.ORDER) {
            for (int v = 0; v < colors.length; v++) {
                if (colors[v] == 0) {
                    return v;
                }
            }
            return -1;
        }

        int choice = -1;
        int bestSaturation = -1;
        int bestDegree = -1;

        // Per call, reuse scratch buffer marking
        // distinct colors around each vertex.
        boolean[] seenColor = new boolean[palette + 1];

        for (int v = 0; v < colors.length; v++) {
            if (colors[v] != 0) {
                continue;
            }
            Arrays.fill(seenColor, false);
            int saturation = 0;

            for (int u = 0; u < colors.length; u++) {
                int c = colors[u];
                if (adjacent[v][u] && c != 0
                        && !seenColor[c]) {
                    seenColor[c] = true;
                    saturation++;
                }
            }

            // Iterate v ascending: if both tie,
            // keep the smaller vertex index.
            if (saturation > bestSaturation
                    || (saturation == bestSaturation
                        && degree[v] > bestDegree)) {
                choice = v;
                bestSaturation = saturation;
                bestDegree = degree[v];
            }
        }
        return choice;
    }

    private static boolean forwardPossible(
            boolean[][] adjacent,
            int[] colors, int palette) {
        for (int v = 0; v < colors.length; v++) {
            if (colors[v] != 0) {
                continue;
            }
            boolean hasChoice = false;

            for (int c = 1; c <= palette; c++) {
                if (safe(adjacent, colors, v, c)) {
                    hasChoice = true;
                    break;
                }
            }
            if (!hasChoice) {
                return false;
            }
        }
        return true;
    }

    private static boolean backtrack(
            boolean[][] adjacent, int[] degree,
            int[] colors, int palette, Mode mode,
            Stats stats) {
        stats.calls++;
        int vertex = chooseVertex(
                adjacent, degree, colors, palette, mode);

        if (vertex == -1) {
            return true; // all vertices colored
        }

        for (int c = 1; c <= palette; c++) {
            if (!safe(adjacent, colors, vertex, c)) {
                continue;
            }

            stats.attempts++;
            colors[vertex] = c;

            boolean worthExploring =
                    mode == Mode.ORDER
                    || forwardPossible(adjacent, colors, palette);

            if (worthExploring
                    && backtrack(adjacent, degree, colors,
                                 palette, mode, stats)) {
                return true;
            }

            colors[vertex] = 0; // mandatory undo
            stats.backtracks++;
        }
        return false;
    }

    private static boolean validAnswer(
            int n, int[][] edges, int k, Result answer) {
        if (!answer.possible()) {
            return answer.colors().length == 0;
        }
        if (answer.colors().length != n) {
            return false;
        }
        for (int c : answer.colors()) {
            if (c < 1 || c > k) {
                return false;
            }
        }
        for (int[] e : edges) {
            if (answer.colors()[e[0]]
                    == answer.colors()[e[1]]) {
                return false;
            }
        }
        return true;
    }

    static void show(
            String label, int n, int[][] edges, int k) {
        Result ordered = solve(n, edges, k, Mode.ORDER);
        Result heuristic = solve(n, edges, k, Mode.DSATUR);

        if (ordered.possible() != heuristic.possible()
                || !validAnswer(n, edges, k, ordered)
                || !validAnswer(n, edges, k, heuristic)) {
            throw new AssertionError(
                    "solvers disagree or invalid coloring");
        }

        System.out.println(label + " (k=" + k + ")"
                + ": possible=" + heuristic.possible()
                + ", colors=" + Arrays.toString(heuristic.colors())
                + ", backtracks=" + ordered.backtracks()
                + "->" + heuristic.backtracks());
    }

    public static void main(String[] args) {
        int[][] triangle = {{0, 1}, {1, 2}, {2, 0}};
        int[][] square = {
            {0, 1}, {1, 2}, {2, 3}, {3, 0}
        };
        int[][] oddCycle = {
            {0, 1}, {1, 2}, {2, 3}, {3, 4}, {4, 0}
        };
        int[][] clique4 = {
            {0, 1}, {0, 2}, {0, 3},
            {1, 2}, {1, 3}, {2, 3}
        };
        int[][] trickyPath = {
            {0, 2}, {1, 3}, {2, 3}
        };

        show("Triangle", 3, triangle, 2);
        show("Triangle", 3, triangle, 3);
        show("Square", 4, square, 2);
        show("Odd cycle", 5, oddCycle, 2);
        show("Odd cycle", 5, oddCycle, 3);
        show("Clique K4", 4, clique4, 3);
        show("Clique K4", 4, clique4, 4);
        show("Disconnected", 5,
                new int[][]{{0, 1}, {2, 3}}, 2);
        show("Edgeless", 3, new int[0][], 1);
        show("Empty", 0, new int[0][], 0);
        show("No colors", 1, new int[0][], 0);
        show("Tricky path", 4, trickyPath, 2);

        try {
            solve(1, new int[][]{{0, 0}}, 2, Mode.ORDER);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid loop: " + ex.getMessage());
        }

        try {
            solve(2, new int[][]{{0, 2}}, 2, Mode.ORDER);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid vertex: " + ex.getMessage());
        }

        try {
            solve(2, new int[][]{{0}}, 2, Mode.ORDER);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid edge: " + ex.getMessage());
        }

        try {
            solve(1, new int[0][], -1, Mode.ORDER);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid k: " + ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac BoundedGraphColoringDemo.java
java BoundedGraphColoringDemo
```

**Exact stdout:**

```text
Triangle (k=2): possible=false, colors=[], backtracks=4->4
Triangle (k=3): possible=true, colors=[1, 2, 3], backtracks=0->0
Square (k=2): possible=true, colors=[1, 2, 1, 2], backtracks=0->0
Odd cycle (k=2): possible=false, colors=[], backtracks=8->8
Odd cycle (k=3): possible=true, colors=[1, 2, 1, 2, 3], backtracks=0->0
Clique K4 (k=3): possible=false, colors=[], backtracks=15->15
Clique K4 (k=4): possible=true, colors=[1, 2, 3, 4], backtracks=0->0
Disconnected (k=2): possible=true, colors=[1, 2, 1, 2, 1], backtracks=0->0
Edgeless (k=1): possible=true, colors=[1, 1, 1], backtracks=0->0
Empty (k=0): possible=true, colors=[], backtracks=0->0
No colors (k=0): possible=false, colors=[], backtracks=0->0
Tricky path (k=2): possible=true, colors=[2, 1, 1, 2], backtracks=2->0
Invalid loop: self-loops are not allowed
Invalid vertex: vertex index out of range
Invalid edge: each edge must have two endpoints
Invalid k: maxColors must be nonnegative
```

### Explaining the Output

- **Triangle k=2:** Unsolvable; both solvers traverse feasible branches and backtrack before concluding.
- **Triangle k=3:** Three pairwise adjacent vertices need three colors; `[1,2,3]` is valid.
- **Square k=2:** Even cycle; alternating 1,2 suffices.
- **Odd cycle k=2:** Odd cycle is non-bipartite; backtracking finds no solution. With k=3, the first four vertices alternate and the last gets color 3.
- **Clique K4:** Four pairwise adjacent vertices require four colors; k=3 fails, k=4 succeeds.
- **Disconnected:** Separate components may reuse colors 1,2; isolated vertices can take color 1.
- **Edgeless:** No edges, so one color suffices for all vertices.
- **Empty:** With no vertices, an empty array is valid for k=0.
- **No colors:** Vertices exist yet k=0, leaving no valid color values.
- **Tricky path:** Fixed order must **backtrack twice**, whereas DSATUR picks higher-degree vertices first and finds a solution with zero backtracks.
- **Invalid:** Self-loops, out-of-range vertices, malformed edges, and negative k are explicitly checked. If wanting self-loops treated as unsolvable rather than invalid input, adjust the API; never silently color them.

### Why Can Both Modes Return Different Arrays?

A graph has multiple valid colorings. ORDER assigns vertices by index; DSATUR picks vertices by color saturation, resulting in a different decision sequence. Both enforce the same constraints and limit k, so **they only need to agree on feasibility and return valid color arrays**; identical arrays are not required.

In `show`, `validAnswer` checks array length, color range, and every input edge. This cross-check is useful implementation testing, though **not a substitute for mathematical proof** across all graphs.

### Why Validate `mode` and `null`?

The code rejects `null` for the edge list and `Mode`, rather than silently falling back to a default strategy. With the input array kept immutable during calls, ORDER and DSATUR always run on the exact same graph. Passing `null` or edges of length other than 2 triggers an informative contract exception instead of obscure out-of-bounds array errors.

## 13. What Further Optimizations Are Possible?

### 13.1. Adjacency Lists on Sparse Graphs

In the sample code, `boolean[n][n]` makes `SAFE` edge checks fast yet uses O(n²) space. If n is large and m is small, adjacency lists `List<Integer>[]` are usually preferable:

- Checking a color at v only scans neighbors of v, O(degree(v)).
- Degree comes from adjacency list length.
- DSATUR inspects colors only on actual neighbors.

However, duplicate edges in adjacency lists must be deduplicated if degree/saturation counts **distinct** neighbors; inserting an edge twice skews degree counts if not normalized.

### 13.2. Lower-Bound Checks on Color Count

If a graph contains a **clique** of size t, at least t colors are needed. Detecting a clique with t>k allows concluding **unsolvable** immediately. Finding the maximum clique is hard in general; one only needs a sufficiently large clique as a pruning witness, without assuming lower bounds come for free.

A **clique K4** demands four colors; this is a direct witness since all four vertices are mutually adjacent and cannot share colors.

### 13.3. Color Symmetry Breaking

Color names 1..k can be permuted without altering validity. A common optimization requires any newly introduced color to be the **smallest unused color**, or permits only colors from 1 up to (used colors + 1). Symmetry breaking can eliminate many redundant branches.

**However:** one must prove the symmetry-breaking rule does not discard all valid representative permutations of a solution. In the sample program, to keep search behavior easy to verify, this symmetry-breaking prune is **not applied**.

### 13.4. Solving Connected Components Independently

If a graph has multiple components, a joint k-coloring exists if and only if **each component** is k-colorable. Each component can be processed separately, reusing labels 1..k; new colors are unnecessary for subsequent components.

This can reduce practical difficulty compared to searching the whole graph when components are small.

### 13.5. Variable Selection by MRV, Degree, or Constraint Influence

DSATUR is a form of fewest-remaining-colors selection when all vertices share the same palette; variants may prefer degree among **uncolored vertices** on ties, or pick the vertex impacting the most remaining vertices (*most constraining variable*).

These choices are **ordering** heuristics, not necessary conditions for correctness. A heuristic that shines on one graph class may struggle on another; measure search node counts and per-node costs.

### 13.6. Harder Variants Requiring Different State

If each vertex v may only pick from a personal color list `allowed[v]`, the "remaining domain" no longer depends solely on saturation. State transitions must try **only allowed colors**.

If some vertices have **pre-fixed** colors, backtracking must never alter their colors; check initial conflicts and select only unlocked vertices.

If needing to **minimize color count**, run the k-coloring solver repeatedly with decreasing/increasing k using bounds, or use branch-and-bound directly for chromatic number. Never mistake "solvable with k=4" for "chromatic number equals 4".

## 14. Common Mistakes

1. **Assigning a color without checking colored neighbors.** Can create same-colored adjacent endpoints and wrong answers.
2. **Forgetting to restore `color[v]=0` after a failed branch.** Leftover colors corrupt subsequent branches.
3. **Trying only the first color without backtracking.** Hitting a dead end does not mean the graph is not k-colorable.
4. **Confusing "at most k" with "must use all k".** These are two different requirements.
5. **Treating 0 as the first color.** In code, 0 means uncolored; valid colors are 1..k.
6. **Overlooking n=0.** An empty graph has an empty solution for k=0.
7. **Overlooking n>0, k=0.** No colors to assign, hence unsolvable.
8. **Ignoring self-loops.** With edge {v,v}, `color[v] != color[v]` is impossible; the code rejects such inputs.
9. **Applying undirected algorithms to directed graphs without redefining conflicts.**
10. **Counting neighbor occurrences instead of distinct colors.** DSATUR counts **distinct colors** around v.
11. **Confusing saturation with vertex degree.** Degree is neighbor count; saturation is distinct colors on colored neighbors.
12. **Treating greedy DSATUR as a feasibility proof.** DSATUR without backtracking can fail even when a solution exists.
13. **Treating forward checking as a sufficient condition.** Non-empty domains do not guarantee uncolored vertices are mutually compatible.
14. **Pruning because "no good choice is visible" without proof.** Unsound pruning breaks completeness.
15. **Checking edges only between consecutive vertex indices.** Edges can join any pair.
16. **Dropping one direction of an undirected edge when building the graph.** The sample sets both `adj[u][v]` and `adj[v][u]`.
17. **Assuming non-adjacent vertices must differ in color.** They may share colors.
18. **Forgetting isolated vertices.** Even with no edges, each vertex needs a color when n>0.
19. **Mishandling duplicate edges.** Adjacency lists can miscount degrees if unnormalized; adjacency matrices merge them automatically.
20. **Returning `colors=[]` without a `possible` flag.** An empty array represents both n=0 solved and unsolvable; use a separate flag.
21. **Claiming "every k=2 graph needs backtracking".** 2-colorability has a linear-time BFS/DFS solution.
22. **Allocating size-k arrays without checking huge k.** For k>n, cap practical palette at n for simple graphs.
23. **Asserting DSATUR always cuts backtracks.** Heuristics have overhead and depend on graph shape; no universal guarantee.
24. **Missing the termination condition.** Return true only when **all vertices** are colored.
25. **Trying colors outside 1..k.** A solution using k+1 colors does not solve k-colorability.
26. **Confusing vertex coloring with edge coloring.** Different objects must differ in color.
27. **Claiming polynomial cost for general k≥3.** Fixed k-colorability for k≥3 is NP-complete; backtracking remains exponential.
28. **Finding chromatic number from a single k run.** Solving for one k only tells whether `χ(G)≤k` or `χ(G)>k`, not the exact value of χ.
29. **Not verifying the output array.** Even when search returns true, tests should verify vertex count, color range, and all edges.
30. **Leaving DSATUR tie-break rules unspecified.** Different tie choices produce different color arrays and backtrack counts, breaking reproducible output.
31. **Conflating unsolvable with invalid input.** The code states self-loops violate simple graphs, whereas a triangle with k=2 is a valid unsolvable graph.
32. **Inferring unsolvability from one failing branch.** Only after exhausting all colors at the root with no valid branch can infeasibility be concluded.

## 15. Self-Practice Exercises with Answers

**Exercise 1.** Can a triangle graph be 2-colored? What about 3-colored?

**Answer:** Impossible with 2 colors since three pairwise adjacent vertices need distinct colors. Possible with 3 colors, e.g., `[1,2,3]`.

**Exercise 2.** What is a solution for the 4-cycle `(0,1),(1,2),(2,3),(3,0)` with k=2?

**Answer:** `[1,2,1,2]`. Opposite non-adjacent vertices can share colors.

**Exercise 3.** Can a 5-cycle be 2-colorable?

**Answer:** No. It is an odd cycle, not bipartite. Needs at least 3 colors; `[1,2,1,2,3]` is valid if edges run consecutively around the cycle.

**Exercise 4.** On path `0—2—3—1` with assignment order 0,1,2,3, why does smallest-color greedy get stuck?

**Answer:** Greedy sets `0=1,1=1,2=2`, leaving 3 adjacent to both 1 and 2. Backtracking flips 1's color to 2, producing `[1,2,2,1]`, so the graph is indeed 2-colorable.

**Exercise 5.** Does DSATUR prefer a vertex with three neighbors colored `[1,1,2]` or two neighbors colored `[1,2]`? What if their degrees differ?

**Answer:** Both have saturation=2, because only **distinct colors** count. Under the code's policy, on saturation ties pick the vertex with **higher degree**, then smaller index.

**Exercise 6.** Forward checking finds an uncolored vertex with no compatible color left. Can the entire branch be discarded?

**Answer:** Yes. The branch cannot be completed because coloring other vertices cannot erase existing conflicts. This is safe pruning.

**Exercise 7.** Forward checking finds every vertex still has at least one color. Can we declare a solution found?

**Answer:** No. Uncolored vertices might require the same color while being adjacent, so remaining choices can still conflict. Backtracking must continue.

**Exercise 8.** What is the minimum number of colors needed by K4?

**Answer:** Four. Every pair of vertices is adjacent, so no two can share a color.

**Exercise 9.** Graph has n=0, k=0. Result? What if n=1, k=0?

**Answer:** n=0 has an empty solution. n=1 with k=0 has no valid color for the single vertex, so no solution.

**Exercise 10.** Can two disconnected components reuse the same color palette?

**Answer:** Yes. Constraints forbid equal colors only at **two endpoints of an edge**; without inter-component edges, reusing colors is valid.

**Exercise 11.** If k=n+10 for a simple n-vertex graph, must we iterate through all k colors per vertex?

**Answer:** No. n colors suffice by giving every vertex its own color. Use `effectiveK=min(k,n)` without losing solutions.

**Exercise 12.** In the code, what signal indicates the entire graph has been colored?

**Answer:** Vertex selection returns −1, meaning no vertex has `color=0`. Every edge is valid by the invariant checked on every assignment, so return true.

**Exercise 13.** Why must `color[v]=0` be set when the child call returns false?

**Answer:** It is the **undo** step so the caller can try another color on the clean original state. Omitting it retains failed-branch choices, causing wrong results.

**Exercise 14.** A valid coloring uses 2 colors under limit k=4. Is the graph 4-colorable in the sense of "using at most 4 colors"?

**Answer:** Yes. The limit is **at most**, not requiring all 4 colors to be used.

**Exercise 15.** If only checking k=2, should a large graph use backtracking or BFS/DFS?

**Answer:** Use BFS/DFS **bipartiteness checking** in O(n+m), which is faster and more predictable than general backtracking search.

**Exercise 16.** Given a graph with a self-loop `(2,2)`. Does it have a valid vertex coloring for any finite number of colors?

**Answer:** No. `color[2] != color[2]` is impossible. Under the **simple graph** contract, the sample code rejects self-loop inputs; in multigraph models allowing loops, return unsolvable.

**Exercise 17.** Why can't `solve(k=3)` returning true prove the chromatic number is 3?

**Answer:** The graph might already be 1- or 2-colorable. True for k=3 proves only `χ(G)≤3`, not `χ(G)=3`.

**Exercise 18.** If at a partial coloring state DSATUR picks a different vertex than order 0..n−1, does correctness change?

**Answer:** No, provided the algorithm still picks **an uncolored vertex**, tries **all legal colors**, undoes accurately, and prunes no solvable branches. Heuristics alter traversal order, not solvability.

## Key Takeaways

**Bounded graph coloring** asks whether **at most k colors** can be assigned to all vertices of a simple undirected graph so edge endpoints receive **distinct colors**. Backtracking proceeds vertex by vertex, tries colors 1..k, checks colored neighbors, recurses, and **undoes `color[v]=0`** on failure. Correctness rests on the **conflict-free invariant**, **completeness from trying all choices**, and **termination via decreasing uncolored vertices**.

**DSATUR** prioritizes vertices with the **most distinct neighbor colors**, exposing conflicts earlier; **forward checking** prunes only when an uncolored vertex has zero colors left. These are practical optimizations, **not** substitutes for trying all legal colors. Worst-case complexity remains **exponential** in n; specifically for **k=2**, use O(n+m) bipartiteness checking. When a greedy branch fails, do not assume the graph is unsolvable: **backtracking to try alternatives** is the core idea.
