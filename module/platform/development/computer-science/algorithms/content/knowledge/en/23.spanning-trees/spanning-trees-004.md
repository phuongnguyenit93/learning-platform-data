# Kruskal's Algorithm with DSU

## 1. The Minimum Spanning Tree Problem

Given an **undirected, weighted** graph `G=(V,E)`, each edge connects two vertices `u,v` and has cost `w(u,v)`. A **spanning tree** is a set of edges connecting all vertices into **a single tree**: connected and acyclic.

If the graph has `n` vertices and is connected, every spanning tree must have exactly **`n-1` edges**. Among those spanning trees, a **Minimum Spanning Tree** (abbreviated MST) is a tree with the **minimum total edge weight**.

Mathematical model:

~~~text
Choose T as a subset of E.

Conditions:
    (V,T) is connected
    (V,T) is acyclic
    |T| = |V|-1        (for a connected graph, |V| >= 1)

Objective:
    minimize SUM(weight(e)) for all e in T
~~~

Real-world examples: choosing cable routes connecting buildings, pipe networks linking stations, or links between points so that **total construction cost is minimized** while keeping all points connected.

Key characteristics:

- An MST optimizes **total network weight**, not shortest-path distances from a single source to every vertex.
- A graph can have multiple distinct MSTs with the same total weight, especially when equal-weight edges exist.
- Edge weights can be **negative, zero, or positive**; Kruskal remains valid because the cut and cycle properties do not require non-negative weights.
- A self-loop **never** appears in a spanning tree, even with a very negative weight, because it forms a cycle by itself and connects no two distinct vertices.
- Parallel edges between the same two vertices are allowed in multigraphs; the algorithm picks or skips them based on weight and connectivity status.

### What If the Graph Is Disconnected?

A disconnected undirected graph **has no single spanning tree connecting all vertices**, because no edges connect some components to others.

In that case, Kruskal can produce a **Minimum Spanning Forest** (MSF): one minimum spanning tree for **each connected component** of the original graph. If the graph has `n` vertices and `c` connected components, the spanning forest contains exactly **`n-c` edges**.

"Minimum" here means the forest must **fully span each original component** and have the smallest total weight among forests satisfying that condition. It does not mean arbitrarily picking an empty edge set just to keep total weight small; even when all edges have positive weights, vertices within the same component must still be fully connected.

### Specific Scope of the Algorithm

**Kruskal** solves the MST/MSF problem for **undirected** graphs. For directed graphs requiring a rooted branching tree (minimum arborescence), standard Kruskal **does not apply**; a directed algorithm such as Chu–Liu/Edmonds is needed under appropriate conditions.

## 2. Greedy Idea: Inspect Light Edges First, Take Only If Acyclic

Kruskal is a **greedy** algorithm. At each step, it examines the edge with the smallest weight **among unexamined edges**, and:

- **Keeps the edge** if its two endpoints currently lie in **two different components of the chosen forest**. Merging them reduces the component count by one without creating a cycle.
- **Skips the edge** if both endpoints already belong to **the same component**. There is already a path between them using chosen edges; adding the new edge would create a cycle.

The algorithm starts with a forest of `n` single-vertex trees and no edges. It repeats until all edges are processed; if the graph is known to be connected and `n-1` edges have been chosen, it may also stop early when only the MST is needed.

~~~text
Kruskal(G):
    selected = []
    sort all edges by nondecreasing weight
    initialize DSU with each vertex in its own set

    for edge e=(u,v,w) in sorted edges:
        if DSU.union(u,v) succeeds:
            selected.add(e)
        else:
            skip e because it closes a cycle

    if DSU.components == 1 and n>0:
        selected is an MST
    else:
        selected is an MSF
~~~

Here **DSU** (Disjoint Set Union) is the data structure that quickly determines whether two vertices are already connected in the forest. Kruskal is the **edge-selection strategy**; DSU is the **efficient cycle-check implementation**.

**Do not confuse:** Kruskal does not try to take every negative-weight edge, does not try to pick the lightest edge for each vertex individually, and does not find shortest paths from a source. It chooses edges in **global order**, subject to the **no-cycle** condition.

### Structural Invariant of the Selection Process

After every step, `selected` is always a **forest**:

1. Initially `n` isolated vertices form a forest.
2. If an edge connecting two distinct trees is added, the two trees merge into one tree, still acyclic.
3. If both endpoints are in the same tree, the edge is skipped; the forest does not change.

Thus the number of chosen edges never exceeds `n-1` when `n>0`, and in the disconnected case never exceeds `n-c`, where `c` is the component count of the original graph.

## 3. What Is DSU? Three Core Operations

**Disjoint Set Union (DSU)**, also called **Union–Find**, manages a partition of elements into **disjoint** sets. It supports:

- **`makeSet(v)`:** initially each vertex `v` is its own singleton set.
- **`find(v)`:** finds the **representative (root)** of the set containing `v`.
- **`union(u,v)`:** merges the sets of `u` and `v` if they differ; reports whether a merge actually occurred.

In Kruskal, two vertices share the same root **if and only if** they are already connected by edges in the currently selected forest.

A typical DSU layout:

~~~text
parent[v]: parent of v in the representative forest
size[root]: size of the set represented by root
components: current number of sets

Initially:
    parent[v] = v
    size[v] = 1
    components = n
~~~

### `find(v)` and Path Compression

If `parent[v]=v`, then `v` is the root. Otherwise, follow `parent` pointers up to the root.

**Path compression** flattens the representative tree: while finding the root, update parent pointers along the path so future `find` calls are faster. Iterative **path halving** can also be used:

~~~text
find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x
~~~

In each iteration, `x` moves closer to the root and partially compresses the path. This avoids recursion in `find`.

### Union by Size

When merging two sets with different roots, attach the **smaller** tree under the root of the **larger** tree:

~~~text
union(a,b):
    ra = find(a)
    rb = find(b)

    if ra == rb:
        return false

    if size[ra] < size[rb]:
        swap ra, rb

    parent[rb] = ra
    size[ra] += size[rb]
    components -= 1
    return true
~~~

Benefit: keeps the representative tree depth small, preventing long parent chains. Combining union by size with path compression / path halving achieves **nearly constant amortized** complexity, commonly written `O(α(n))` per operation, where `α` is the extremely slowly growing inverse Ackermann function.

**The root need not be the smallest vertex** in the set. For example, `union(5,1)` may make `5` the root even though `1` is smaller. Kruskal's correctness only compares roots and **does not depend on root names**.

### Why Is Returning Boolean from `union` Most Convenient?

Kruskal wants to know "does this edge connect **two different trees**?" Instead of calling `find(u)`, `find(v)`, and then calling `union` again, we let `union` perform both the check and the merge:

~~~text
if dsu.union(u,v):
    add edge to MST
else:
    ignore edge
~~~

When `union` returns false, both endpoints already belong to the same set, so the edge would form a cycle; the self-loop case `u==v` also automatically returns false.

## 4. Full Simulation of Kruskal on a Six-Vertex Graph

Consider an **undirected graph** with 6 vertices `0..5`. The edges and weights are given to the program in the following order:

~~~text
0--1   weight 4
0--2   weight 3
1--2   weight 1
1--3   weight 2
2--3   weight 4
3--4   weight 2
4--5   weight 6
3--5   weight 7
2--5   weight 10
0--0   weight -9    (self-loop)
1--2   weight 5     (parallel, heavier)
0--3   weight 5
~~~

The graph is **connected** because every vertex is reachable via edges. We have `n=6`, so we need exactly **5 edges** to form a spanning tree.

Sort edges ascending by weight, breaking ties by normalized endpoint pair `(min(u,v),max(u,v))`. Examination order:

~~~text
(0,0,-9)
(1,2, 1)
(1,3, 2)
(3,4, 2)
(0,2, 3)
(0,1, 4)
(2,3, 4)
(0,3, 5)
(1,2, 5)
(4,5, 6)
(3,5, 7)
(2,5,10)
~~~

Trace:

| Edge examined | Two roots before union | Decision | Why |
| --- | --- | --- | --- |
| 0–0 (-9) | Same root 0 | Skip | Self-loop does not join two sets |
| 1–2 (1) | Different | Take | Merge {1} with {2} |
| 1–3 (2) | Different | Take | Merge {1,2} with {3} |
| 3–4 (2) | Different | Take | Merge {1,2,3} with {4} |
| 0–2 (3) | Different | Take | Merge {0} with {1,2,3,4} |
| 0–1 (4) | Same | Skip | Path 0→2→1 already exists in forest |
| 2–3 (4) | Same | Skip | Creates cycle in current tree |
| 0–3 (5) | Same | Skip | Already connected |
| 1–2 (5) | Same | Skip | Heavier parallel edge |
| 4–5 (6) | Different | Take | Attach vertex 5 to forest |
| 3–5 (7) | Same | Skip | Creates cycle |
| 2–5 (10) | Same | Skip | Creates cycle |

**Note on roots:** the "different/same" column expresses set membership, not requiring roots to have the smallest label. DSU `parent` values depend on union order and union by size; only the "same set" relation is the needed invariant.

Selected edges in order:

~~~text
(1-2:1)
(1-3:2)
(3-4:2)
(0-2:3)
(4-5:6)
~~~

Total weight:

~~~text
1 + 2 + 2 + 3 + 6 = 14
~~~

The result has 5 edges on 6 vertices, connects all vertices, and has no cycles, so it is an **MST**. Seven edges were skipped (including the self-loop); there is no need to report skipped edges if a problem only asks for the MST total weight.

### Why Not Take the Self-Loop of Weight -9?

If the objective were simply minimum total weight without tree constraints, adding self-loop `-9` would lower the sum. However, a spanning tree **must be acyclic and connect distinct vertices**. Edge `0–0` creates a single-edge cycle and adds no new connectivity, so it must be skipped despite being very cheap.

### Can We Stop Early at 5 Edges?

For a graph **known to be connected** when only one MST is needed, once `selected=n-1` you can stop: no edge can be added to a tree without forming a cycle.

However, if you need **statistics on all rejected edges** like the program in Section 11, you must scan the entire input. For a disconnected graph, you cannot conclude an error merely from having fewer than `n-1` edges partway through scanning; you must inspect all edges or know connectivity in advance.

## 5. Disconnected Graph Example: Minimum Spanning Forest

Consider `n=6` with edges:

~~~text
0--1 weight  2
1--2 weight -1
0--2 weight  5
3--4 weight  0

Vertex 5 is isolated.
~~~

Three initial connected components of the original graph:

~~~text
{0,1,2}
{3,4}
{5}
~~~

Kruskal sorts by weight:

~~~text
(1-2:-1) -> take
(3-4: 0) -> take
(0-1: 2) -> take
(0-2: 5) -> skip, since 0 and 2 are already in the same set
~~~

Minimum spanning forest:

~~~text
Selected edges = [(1-2:-1),(3-4:0),(0-1:2)]
Total weight = -1+0+2 = 1
Components = 3
Selected edge count = n-c = 6-3 = 3
~~~

Kruskal spanned each original component, yet **no spanning tree connects all six vertices** because vertex 5 has no path to the others. The Java API returns **`hasSpanningTree=false`**, while still providing a complete **minimum spanning forest**.

Do not report "MST weight = 1" as if a single tree connects all vertices. The accurate phrasing is **MSF weight = 1; components = 3; no spanning tree**.

### MSF Definition to Avoid Misconceptions

If one asked only for an acyclic edge set of minimum sum **without requiring spanning each original component**, one could pick negative edges and omit positive ones (or pick the empty set when all edges are positive). That is **not the standard MSF problem**. In an MSF, every original connected component must be connected into a tree.

For an isolated vertex like `5`, its component tree has **0 edges and weight 0**. It still contributes one unit to the component count `c`.

## 6. Why Is Kruskal Correct? The Cut Property

A **cut** partitions the vertex set into two non-empty sets `S` and `V\S`. An edge **crosses the cut** if it has one endpoint in `S` and the other in `V\S`.

**Cut property:** given a cut not crossed by any edge in the already-selected safe forest, an edge with the **minimum weight** among edges crossing the cut is **safe**: there exists at least one MST containing the current forest and that edge.

When Kruskal inspects `e=(u,v,w)` and DSU sees `u,v` belong to two different trees, let `S` be the vertex set in the DSU tree containing `u` **just before taking `e`**. Edge `e` crosses the cut `(S,V\S)`, and no already-chosen edge crosses that cut.

Because the algorithm inspects edges in non-decreasing weight order, if any edge crossing the cut were **lighter than `e`**, it would have been examined earlier. At that earlier time its two endpoints **could not have been in the same DSU tree** (trees only merge, never split, and currently they are on opposite sides of the cut), so Kruskal would have selected it and changed the cut. Contradiction. Thus `e` is a **lightest edge** crossing this cut, with ties handled by fixed order.

By the cut property, adding `e` preserves the ability to complete an MST. Repeating from the empty forest until all vertices are connected yields an MST.

### Exchange Argument for the Cut Property

Assume there is already an MST `T` containing all edges Kruskal selected previously. If `T` already contains `e`, nothing needs to be done.

If `T` does not contain `e`, adding `e` to `T` creates **a cycle**. That cycle must contain another edge `f` that also crosses the cut `(S,V\S)` (because it goes from `S` outside `S` and back to `S`). Since `e` is lightest across the cut, `w(e)≤w(f)`.

Replace `f` with `e`:

~~~text
T' = T + e - f
~~~

`T'` still connects all vertices and is acyclic, so it is a spanning tree. Total weight:

~~~text
weight(T') = weight(T) + w(e) - w(f)
weight(T') <= weight(T)
~~~

Since `T` is already an MST, `T'` is also an MST; meanwhile `T'` contains `e` and retains all edges Kruskal previously selected. Therefore `e` is safe to select.

The argument applies whether `w` is negative or tied, since it relies solely on weight comparison rather than assuming `w≥0`.

### Disconnected Graphs

If the original graph has multiple components, apply the argument separately to each **connected** component. There are no edges between two original components, so the algorithm cannot merge them. Within each component, the chosen edges form an MST of that component. The union of these trees is an **MSF**.

## 7. Cycle Property and Edge-Rejection Decisions

**Cycle property:** if an edge `e` is **uniquely heaviest (strictly heavier)** in a cycle, then `e` **belongs to no MST** of the corresponding connected graph.

When multiple edges tie for the largest weight, we cannot conclude every heaviest edge is excluded from **all** MSTs; different MSTs may choose different edges from the tied group.

In Kruskal, if `union(u,v)=false`, the chosen forest already has a path from `u` to `v`. Adding `e=(u,v)` closes a cycle. Because every edge on that path was examined and selected **before `e`**, their weights are **no greater than** `w(e)` by sort order.

Thus `e` is **a heaviest edge** on the newly formed cycle. Skipping `e` is safe for building an MST/MSF with Kruskal, even when weights tie. Under ties, another MST might pick `e` instead of another edge, yet the algorithm only needs to return **one** MST.

### Triangle Example

~~~text
0--1 weight 1
1--2 weight 2
0--2 weight 3
~~~

Kruskal picks edge 1 then edge 2; upon seeing edge `0–2` of weight 3, both endpoints are already connected by path `0–1–2`. Adding edge 3 forms a cycle, so it is skipped; MST total is 3.

If all three edges had weight 1, any two edges form an MST of weight 2. There is no unique MST, yet Kruskal remains correct under a consistent tie-breaking rule.

### Parallel Edges

Two edges between the same vertex pair `u,v` can also form a length-two cycle in an undirected multigraph. Kruskal inspects the cheaper edge first, merging `u,v`. When the heavier edge arrives, DSU reports the same set and skips it. If tied in weight, picking either gives the same MST total.

### Why Can't We Always Pick the Cheapest Edge for Each Vertex?

Locally optimal choices per vertex do not guarantee a spanning tree: "locally cheapest" edges can form cycles, leave other vertices disconnected, or fail global optimality. Kruskal examines edges **in graph-wide order** and uses DSU to maintain a safe forest structure.

## 8. Negative Weights, Equal Weights, and Special Edges

### Negative Weights Do Not Break Kruskal

Consider `n=4` with edges:

~~~text
0--1 weight -3
1--2 weight  2
0--2 weight  4
2--3 weight -1
1--3 weight  6
~~~

The examination order starts with `-3, -1, 2`. Selected edges:

~~~text
(0-1:-3)
(2-3:-1)
(1-2:2)
~~~

MST total:

~~~text
-3 + (-1) + 2 = -2
~~~

The remaining two edges would form cycles when added to the current forest. For MST, negative weights are valid: we simply want a tree spanning all vertices with minimum sum. This differs from **Dijkstra's shortest path**, where negative edges break the standard algorithm's guarantee.

### Equal-Weight Edges

If two edges share the same weight, the order in which they are inspected can affect the **shape of the MST**, but not the **minimum total weight**. For reproducible output, the Java code chooses tie-breaking:

~~~text
1. Ascending by weight.
2. If tied, ascending by min(u,v).
3. If still tied, ascending by max(u,v).
4. If edges are completely identical, preserve input order.
~~~

Note that undirected edges `(u,v)` and `(v,u)` represent the **same vertex pair**; normalizing endpoints during comparison avoids dependence on input direction.

Example where all edges have weight 1:

~~~text
0--1, 0--2, 1--2, 1--3, 2--3
~~~

After sorting, Kruskal takes `(0,1)`, `(0,2)`, skips `(1,2)` as cyclic, and takes `(1,3)`. MST total = 3. Other selections could still achieve weight 3.

### Self-Loops and Duplicate Edges

- **Self-loop `(u,u)`:** `DSU.find(u)==DSU.find(u)`, always skipped; no special rule is needed in Kruskal's loop.
- **Parallel edges with same endpoints:** each edge is inspected individually. DSU guarantees at most one of them can merge the two sets at the appropriate time.
- **Isolated vertices:** remain singleton sets in DSU, each contributing a component to the spanning forest.
- **Edgeless graph:** for `n>0`, each vertex is a single-vertex tree; MSF has `n` components and weight 0.
- **Graph `n=1`:** spanning tree has 0 edges, weight 0, even if self-loops exist (self-loops are skipped).

### Empty Graph `n=0`

A graph with zero vertices has an empty spanning forest, total weight 0, and 0 components. Conventions on "does an empty graph have an MST?" vary across problems and texts. This lesson's API **defines `hasSpanningTree=false` for `n=0`**, because there is no non-empty vertex set to span. This is purely a **clear output contract**, not a universal theorem about empty graphs.

## 9. Implementing DSU Correctly and Subtle Bugs

### Always Update `size` at the Root

When unioning two sets with roots `ra` and `rb`, after attaching `rb` under `ra`, update **`size[ra] += size[rb]`**. Never update `size` on an arbitrary non-root vertex and treat it as the set size.

After `union`, `size[rb]` may keep its old value; code only reads `size` at the **current root**, so updating every vertex's size is unnecessary. To get the size of the set containing `v`, compute `root=find(v)` and read `size[root]`.

### Must Use `find` to Check Connectivity

Checking `parent[u]==parent[v]` directly can fail, because a node's parent may be an intermediate node rather than the final representative. Only **`find(u)==find(v)`** reliably tells whether two vertices lie in the same set.

Path compression / path halving can alter `parent` pointers without **changing** the partition. So do not compare `parent` arrays byte-for-byte to test DSU correctness; verify same-set relations and sizes at roots.

### If `union` Fails to Decrement `components`

A common bug is decrementing `components` on every `union` call, even when both endpoints are already in the same set. That makes the component count negative or causes false connectivity reports. Only decrement **`components--`** when the two roots differ and a merge occurs.

### Validate Indices Before Accessing Arrays

The demo DSU uses arrays of size `n`; valid vertices must lie in `[0,n)`. If an input edge has `u<0` or `u≥n`, `find/union` can throw an index error. The `kruskal` API validates all edges **before** sorting and unioning, producing clear semantic error messages.

### Comparator Must Not Subtract Weights

Never write:

~~~java
return (int) (a.weight() - b.weight());
~~~

Subtracting `long` values can **overflow**, and casting `long` to `int` can truncate bits and corrupt sort order, ultimately returning a suboptimal MST.

Use `Comparator.comparingLong(Edge::weight)`, or `Long.compare(a.weight(),b.weight())`. Both compare accurately across the full `long` range without manual subtraction.

### Total Weight May Overflow `long`

Even when **each edge's** weight fits in `long`, the sum of `n-1` edges can exceed `Long.MAX_VALUE` or fall below `Long.MIN_VALUE`. For instance, two edges both weighing `Long.MAX_VALUE` sum to:

~~~text
9223372036854775807 + 9223372036854775807
= 18446744073709551614
~~~

In the code, the MST/MSF total uses **`BigInteger`** to prevent overflow; do not use `long += weight` if problem constraints allow the sum to exceed 64 bits.

## 10. Complexity: Edge Sorting Dominates, DSU Nearly Constant

Let `n=|V|`, `m=|E|`. Kruskal performs:

1. Initialize DSU with `n` singletons: **`O(n)`** time and space.
2. Copy and sort `m` edges by weight: **`O(m log(m+1))`** time.
3. For each edge, perform at most one union and corresponding finds: **`O(m α(n))`** amortized time with path compression and union by size.
4. Store the selected edge list: at most `n-c` edges, at most `n-1` when `n>0`.

Total:

~~~text
Time: O(n + m log(m+1) + m * alpha(n))
      commonly written O(m log m) when m is large enough.

Extra memory: O(n + m) in the Java demo code
              (DSU O(n), sorted edges O(m), selected <= n-1).
~~~

The function `α(n)`, inverse Ackermann, grows extremely slowly; for practical sizes, amortized `find` steps are tiny. **Sorting the edges** usually takes most of the runtime.

### If the Input Graph Is Disconnected

DSU still processes all edges, and the final `components` count equals **the undirected connected-component count of the original graph**. The final `selected` count is **`n-components`**. There is no need to run a separate DFS/BFS beforehand if the goal is to get an MSF and report whether an MST exists.

### Accurately Accounting for `BigInteger` Cost

The `O(m log m + m α(n))` analysis assumes `long` weight comparisons and unit-cost total additions. In the program, each time an edge is chosen, `BigInteger` is updated; the bit length of the sum can grow with input size, so `BigInteger` arithmetic time can depend on bit length. In return, the total never overflows `long`. For problems with tight weight bounds, `long` with overflow checks can be faster.

### Can We Stop Early?

Once all `n` vertices of a connected graph are joined (`components==1`, `n>0`), no remaining edge can be safe, so you can `break` if only the MST result is needed.

The demo code **does not stop early** because it prints the count of edges rejected due to cycles (`rejectedCycleEdges`). That is a reporting choice and does not alter the chosen MST set or correctness.

## 11. Java 17 — Standalone Kruskal and DSU

The program below uses:

- `record Edge(u,v,weight)` for undirected edges.
- DSU with **path halving** and **union by size**, tracking component count.
- Comparator sorting by weight, then normalized endpoints.
- **`BigInteger`** to accumulate total weight without `long` overflow.
- `ForestResult` returning chosen edges, total cost, component count, spanning-tree flag, and rejected edge count.
- Demonstration cases: connected MST, disconnected MSF, negative weights, ties, parallel edges, singleton/self-loop, empty graph, sum exceeding `long`, and out-of-range edge.

**Save as a single file named `KruskalDsuDemo.java`**:

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class KruskalDsuDemo {

    record Edge(int u, int v, long weight) {
        @Override
        public String toString() {
            return "(" + u + "-" + v + ":" + weight + ")";
        }
    }

    record ForestResult(
            List<Edge> chosen,
            BigInteger totalWeight,
            int components,
            boolean hasSpanningTree,
            int rejectedCycleEdges) {}

    static final class Dsu {
        private final int[] parent;
        private final int[] size;
        private int components;

        Dsu(int n) {
            parent = new int[n];
            size = new int[n];
            components = n;
            for (int v = 0; v < n; v++) {
                parent[v] = v;
                size[v] = 1;
            }
        }

        // Find with iterative path halving.
        int find(int x) {
            while (parent[x] != x) {
                parent[x] = parent[parent[x]];
                x = parent[x];
            }
            return x;
        }

        // Return true only when two different sets merge.
        boolean union(int a, int b) {
            int ra = find(a);
            int rb = find(b);
            if (ra == rb) {
                return false;
            }
            if (size[ra] < size[rb]) {
                int temp = ra;
                ra = rb;
                rb = temp;
            }
            parent[rb] = ra;
            size[ra] += size[rb];
            components--;
            return true;
        }

        int components() {
            return components;
        }
    }

    static ForestResult kruskal(int n, List<Edge> input) {
        if (n < 0) {
            throw new IllegalArgumentException(
                    "n must be nonnegative");
        }
        Objects.requireNonNull(input, "input");

        // Validate all endpoints before sorting/union.
        for (Edge e : input) {
            if (e == null
                    || e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n) {
                throw new IllegalArgumentException("invalid edge");
            }
        }

        List<Edge> sorted = new ArrayList<>(input);
        sorted.sort(
                Comparator.comparingLong(Edge::weight)
                        .thenComparingInt(
                                e -> Math.min(e.u(), e.v()))
                        .thenComparingInt(
                                e -> Math.max(e.u(), e.v())));

        Dsu dsu = new Dsu(n);
        List<Edge> chosen = new ArrayList<>();
        BigInteger totalWeight = BigInteger.ZERO;
        int rejectedCycleEdges = 0;

        for (Edge e : sorted) {
            if (dsu.union(e.u(), e.v())) {
                chosen.add(e);
                totalWeight = totalWeight.add(
                        BigInteger.valueOf(e.weight()));
            } else {
                rejectedCycleEdges++;
            }
        }

        // Contract: empty graph has an empty forest, not an MST.
        boolean hasSpanningTree =
                n > 0 && dsu.components() == 1;

        return new ForestResult(
                List.copyOf(chosen),
                totalWeight,
                dsu.components(),
                hasSpanningTree,
                rejectedCycleEdges);
    }

    public static void main(String[] args) {
        ForestResult connected = kruskal(6, List.of(
                new Edge(0, 1, 4),
                new Edge(0, 2, 3),
                new Edge(1, 2, 1),
                new Edge(1, 3, 2),
                new Edge(2, 3, 4),
                new Edge(3, 4, 2),
                new Edge(4, 5, 6),
                new Edge(3, 5, 7),
                new Edge(2, 5, 10),
                new Edge(0, 0, -9),
                new Edge(1, 2, 5),
                new Edge(0, 3, 5)));

        System.out.println("connected edges = " +
                connected.chosen());
        System.out.println("connected weight = " +
                connected.totalWeight());
        System.out.println("connected components = " +
                connected.components());
        System.out.println("connected has MST = " +
                connected.hasSpanningTree());
        System.out.println("connected rejected = " +
                connected.rejectedCycleEdges());

        ForestResult disconnected = kruskal(6, List.of(
                new Edge(0, 1, 2),
                new Edge(1, 2, -1),
                new Edge(0, 2, 5),
                new Edge(3, 4, 0)));
        System.out.println("disconnected edges = " +
                disconnected.chosen());
        System.out.println("disconnected weight = " +
                disconnected.totalWeight());
        System.out.println("disconnected components = " +
                disconnected.components());
        System.out.println("disconnected has MST = " +
                disconnected.hasSpanningTree());

        ForestResult negative = kruskal(4, List.of(
                new Edge(0, 1, -3),
                new Edge(1, 2, 2),
                new Edge(0, 2, 4),
                new Edge(2, 3, -1),
                new Edge(1, 3, 6)));
        System.out.println("negative edges = " +
                negative.chosen());
        System.out.println("negative weight = " +
                negative.totalWeight());

        ForestResult equal = kruskal(4, List.of(
                new Edge(0, 1, 1),
                new Edge(0, 2, 1),
                new Edge(1, 2, 1),
                new Edge(1, 3, 1),
                new Edge(2, 3, 1)));
        System.out.println("tie edges = " + equal.chosen());

        ForestResult parallel = kruskal(2, List.of(
                new Edge(0, 1, 5),
                new Edge(0, 1, 2),
                new Edge(0, 1, 2)));
        System.out.println("parallel edges = " +
                parallel.chosen());

        ForestResult singleton = kruskal(1, List.of(
                new Edge(0, 0, -5)));
        System.out.println("singleton components = " +
                singleton.components() +
                ", has MST = " + singleton.hasSpanningTree());

        ForestResult empty = kruskal(0, List.of());
        System.out.println("empty components = " +
                empty.components() +
                ", has MST = " + empty.hasSpanningTree());

        ForestResult huge = kruskal(3, List.of(
                new Edge(0, 1, Long.MAX_VALUE),
                new Edge(1, 2, Long.MAX_VALUE)));
        System.out.println("overflow-safe weight = " +
                huge.totalWeight());

        try {
            kruskal(2, List.of(new Edge(0, 2, 1)));
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid input: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac KruskalDsuDemo.java
java KruskalDsuDemo
~~~

**Exact stdout** with the program's tie-breaking:

~~~text
connected edges = [(1-2:1), (1-3:2), (3-4:2), (0-2:3), (4-5:6)]
connected weight = 14
connected components = 1
connected has MST = true
connected rejected = 7
disconnected edges = [(1-2:-1), (3-4:0), (0-1:2)]
disconnected weight = 1
disconnected components = 3
disconnected has MST = false
negative edges = [(0-1:-3), (2-3:-1), (1-2:2)]
negative weight = -2
tie edges = [(0-1:1), (0-2:1), (1-3:1)]
parallel edges = [(0-1:2)]
singleton components = 1, has MST = true
empty components = 0, has MST = false
overflow-safe weight = 18446744073709551614
invalid input: invalid edge
~~~

### How to Read the Java Examples

In the `connected` graph, the negative self-loop `-9` is rejected by `DSU.union(0,0)`. Five selected edges sum to 14, and the remaining edges form cycles so `rejected=7`. `components=1` and `hasSpanningTree=true` confirm they form an MST.

In the `disconnected` graph, the selected edges span the two components that have edges while leaving vertex 5 isolated, so `components=3` and `hasSpanningTree=false`. Total 1 is the **MSF weight**, not the weight of a single tree spanning the whole graph.

In the `negative` example, edges `-3` and `-1` are completely valid; the spanning tree has negative total `-2`. The `tie` example shows one specific MST summing to 3. The `parallel` example picks the cheapest edge and skips the remaining two because the vertex pair is already connected.

For `singleton`, a single-vertex graph is treated as having an empty spanning tree (0 edges), even with a negative self-loop. For `empty`, the program follows the convention of reporting no MST even though an empty MSF exists. These cases are stated explicitly to avoid confusion when learners write tests.

In the `overflow` example, the sum of two `Long.MAX_VALUE` weights is **`18446744073709551614`**, exceeding `long`, yet `BigInteger` displays it accurately.

### Data Contract and Invariants

- `n` must be non-negative; every endpoint must lie in `[0,n)`. Out-of-range edges are rejected before invoking DSU.
- Input is a list of **undirected edges**. Do not insert both `(u,v)` and `(v,u)` out of habit from building adjacency lists; doing so creates duplicate parallel edges, which still yield the right weight yet cause redundant work.
- `Edge` is a record; `ForestResult` holds `List.copyOf(chosen)`, and each `Edge` is immutable. DSU is not exposed externally so callers cannot mutate the partition after solving.
- The comparator picks a tie-breaking rule, yet a graph may have multiple valid MSTs. Never test for a single unique edge order unless the problem or algorithm specifies tie-breaking.
- The code prioritizes clarity: cases `n=0`, `n=1`, and graphs with self-loops are clearly defined. Another API might choose to throw on `n=0`; either way the contract must be stated.
- If input edge weights themselves exceed `long`, `Edge.weight` must be changed to `BigInteger` or an appropriate numeric type, not just the accumulator variable.

## 12. Proving DSU and Kruskal Correctness

### DSU Invariant

At any time, two vertices `u,v` have the same `find` root **if and only if** they lie in the same connected component of the `selected` forest.

**Base case:** before choosing any edges, there are no connecting edges; each vertex is a singleton, and DSU likewise has one set per vertex.

**Inductive step:** if we inspect an edge `u–v` with `find(u)==find(v)`, the two vertices are already connected by a path in the forest; skipping the edge leaves both the forest structure and DSU partition unchanged.

If `find(u)!=find(v)`, the two vertices belong to different trees; selecting the edge connects those trees and `union` merges the corresponding sets. Both forest connectivity and DSU same-root equivalence merge identically. The invariant is preserved.

Corollary: `DSU.union` returns `true` precisely when adding the edge creates no cycle. If `union` returns `false`, a path already exists between the endpoints, so adding the edge forms a cycle.

### Greedy Forest Safety Invariant

After every step, the `selected` forest can be extended to an MST of each connected component in the original graph.

**Base case:** the empty forest is a subset of some MST in each original component (assuming the component has at least one vertex).

**Step:** when Kruskal takes `e` joining two different sets, the cut property and exchange argument in Section 6 ensure there exists an MST containing both old `selected` and `e`. When Kruskal skips `e`, `selected` is unchanged so the property holds.

### At Termination

All `E` edges have been examined. Suppose two vertices belong to **the same connected component of the original graph** yet still sit in two different DSU sets; there exists a path in the original graph between them. Along that path there must be at least one edge connecting two distinct DSU sets at the end of the algorithm. That edge was inspected, and since DSU sets only merge and never split, when inspected it also connected two distinct sets and would have been selected. Contradiction.

Thus each original component has been merged into exactly one tree in the `selected` forest; the edge count is `n-c`. Combined with the safety of each selected edge, we obtain an **optimal MSF**. If `c=1` and `n>0`, that is an **MST**.

### Still Valid Under Negative and Tied Edges

The proof uses only `w(e)≤w(f)`, without assuming `w≥0`, so negative weights do not break correctness. When `w(e)==w(f)`, the exchange argument still yields another MST of equal total; the algorithm may pick any edge in the tied group and remain safe.

## 13. Comparison with Prim and Other Methods

| Algorithm | How MST/MSF is built | Typical data structures | Common complexity |
| --- | --- | --- | --- |
| Kruskal | Sort edges globally, take edges not creating cycles | DSU + sort | `O(m log m + m α(n))` |
| Prim | From a growing tree, take lightest edge crossing cut | Min-heap + adjacency list | `O(m log n)` typical |
| Borůvka | Each component simultaneously picks its lightest outgoing edge | DSU + edge scans | `O(m log n)` |
| DFS/BFS | Traverse a graph, build spanning tree depending on order | Stack/queue | `O(n+m)`, **does not guarantee minimum weight** |

### How Do Kruskal and Prim Differ?

**Kruskal:** starts with `n` single-vertex trees and merges them. It needs no source vertex. When inspecting light edges, it can pick an edge in any component across the whole graph.

**Prim:** starts from a source vertex and grows **one tree** using the lightest edge connecting the current tree to a new vertex. On a disconnected graph, one Prim pass from a single source finds only the tree in that source's component; an MSF requires iterating over remaining components.

Both rely on the **cut property**. Both remain valid with negative weights in MST problems; never confuse Prim with Dijkstra just because both can use a priority queue.

### When Should You Choose Kruskal?

- The input is already in **edge-list** form.
- An MSF is needed even when the graph is disconnected.
- A clean implementation using sorting and DSU is preferred.
- The graph is sparse; DSU checks cycles very efficiently.

### When Should You Choose Prim?

- The graph is already stored as an adjacency list and you want to grow a tree from a region.
- You can benefit from not needing to sort **the entire** edge list at once in certain implementations/data regimes.
- Dense graphs with an adjacency matrix can use a simple `O(n²)` Prim variant, sometimes preferable to sorting `m≈n²` edges.

No single MST algorithm is always fastest in time and memory across all inputs; look at edge density, data structures, and output requirements.

## 14. An MST Is Not a Shortest-Path Tree (SPT)

This is a crucial distinction between the two topics **Spanning Trees** and **Shortest Paths**.

An MST minimizes the **total weight of all edges in the tree**. A **shortest-path tree (SPT)** from source `s` keeps distances from `s` to every vertex optimal with respect to the original graph.

Consider the triangle:

~~~text
0--1 weight 2
1--2 weight 2
0--2 weight 3
~~~

Kruskal picks the two weight-2 edges, forming an MST of total 4:

~~~text
0 --(2)-- 1 --(2)-- 2
~~~

Yet the distance from `0` to `2` **in the MST** is `2+2=4`, whereas in the original graph there is a direct edge `0–2` of weight 3. Thus the MST is **not** an SPT from `0`.

Conversely, an SPT may use longer edges to shorten individual paths from the source while making the **total weight of all tree edges** larger than the MST.

**Which algorithm to choose?**

- "Connect all points with minimum **network construction cost**" → MST, Kruskal/Prim.
- "From point A to every other point with minimum **travel path cost**" → shortest-path algorithms (BFS/Dijkstra/Bellman–Ford depending on weights).

If a problem says "minimum cost to connect all nodes," verify whether it means total cost of **built edges** or sum of **travel distances**; the two objectives are not the same.

## 15. Property-Based Testing and Brute-Force Cross-Checks

Kruskal always returns something "tree-like," yet can return wrong weights when comparators, DSU, or connectivity logic have bugs. Testing should verify both validity and optimality.

### Required Properties

1. **Acyclic:** run a fresh DSU over `chosen` edges; every union of a chosen edge must return true.
2. **Spans original components:** for all `u,v` connected in the original graph, they must also be connected in the `chosen` forest. Compare partitions using an independent DSU/BFS.
3. **Correct edge count:** if the graph has `c` components, `selected.size()==n-c`.
4. **Correct sum:** `totalWeight` equals the sum of weights of `chosen` edges without overflow.
5. **Correct status:** for `n>0`, `hasSpanningTree` iff `components==1`; `n=0` is `false` per contract.
6. **Every chosen edge belongs to input:** do not invent new edges or modify weights.
7. **Self-loops are never selected**, regardless of weight.
8. **Parallel edges** never connect the same vertex pair twice once endpoints are already in the same set.
9. **Permuting input edge order** does not change the optimal MST/MSF weight; with identical tie-breaking, it usually leaves the ID-based edge set unchanged as well.
10. **Negative weights** do not invalidate the forest.

### Brute Force as an Oracle on Small Graphs

For `n≤7, m≤14`, enumerate all edge subsets. For connected graphs:

- Keep only subsets with exactly `n-1` edges.
- Use DSU to verify acyclicity.
- Check all vertices belong to one component.
- Take the minimum weight among valid subsets.

For disconnected graphs:

- Compute `c` via an independent DFS/DSU over **all original edges**.
- Consider only subsets with `n-c` edges and no cycles.
- Verify they span each original component accurately.
- Take the minimum sum among valid forests.

The brute-force result must equal Kruskal's sum. With many edges, `2^m` brute force grows exponentially and cannot solve large inputs; it is strictly a test oracle for small data.

### Cross-Checking with Prim

On random connected undirected graphs, run both Kruskal and an independent Prim implementation; MST totals must match, even if edge lists differ under ties. For disconnected graphs, run Prim on **each component** to build an MSF and compare its total with Kruskal.

Do not use a Prim implementation that artificially restricts weights to non-negative as an oracle for graphs with negative edges; **Prim for MST handles negative edges** when implemented properly.

### Essential Edge Cases

| Case | Expected result |
| --- | --- |
| `n=0, m=0` | Empty forest, `components=0`, `hasMST=false` per API |
| `n=1`, no edges | Empty forest, `components=1`, `hasMST=true` |
| `n=1`, self-loop `-5` | Self-loop skipped, empty MST |
| `n=2`, one edge `-4` | MST has one edge, weight `-4` |
| `n=2`, two parallel edges `5` and `2` | Picks weight-2 edge |
| `n=3`, triangle weights `1,2,3` | Picks edges 1 and 2, total 3 |
| `n=4`, all edges equal weight | Multiple MSTs, same total |
| `n=4`, example with negative edges | MST `total=-2` |
| `n=6`, connected graph from lesson | MST `total=14`, 5 edges chosen |
| `n=6`, disconnected graph | MSF `total=1`, `components=3` |
| Isolated vertex present | No graph-wide MST if `n>1` |
| `Long.MAX_VALUE` weights on 2 tree edges | `BigInteger total=18446744073709551614` |
| Edge with endpoint outside `[0,n)` | `IllegalArgumentException` |
| Negative `n`, null list, or null `Edge` | Input rejected per API |

### A Useful Metamorphic Test

Relabel vertices using any permutation and update all edge endpoints accordingly. **The optimal MST/MSF weight must remain unchanged**, since graph structure and weights are mathematically unchanged. The printed edge list will reflect the new labels, so do not compare strings literally.

Replacing all weights `w` with `w+c` for the same constant `c` **does not necessarily** keep the total weight unchanged, yet because every full spanning forest has the exact same number of edges `n-c`, every forest's sum increases by **`c(n-c)`**. Therefore the set of optimal forests does not change when adding the same constant to every weight (assuming no overflow); this is an excellent correctness check.

Similarly, multiplying all weights by a **positive** constant preserves comparison order and optimality; multiplying by a negative constant reverses the order, so it does not preserve the MST in the same simple way.

## 16. Common Errors and How to Fix Them

| Error | Consequence | Fix |
| --- | --- | --- |
| Sorting descending | Produces maximum spanning tree or wrong MST | Sort weights ascending |
| Comparing in comparator by subtracting `long`s | Overflow, wrong edge order | `Long.compare` / `comparingLong` |
| Picking all negative edges even if cyclic | Result is no longer a tree | Still check `union` |
| Not checking cycles | Can select more than `n-1` edges | Let `DSU.union` decide |
| Comparing `parent[u]==parent[v]` | Fails when `parent` is an intermediate node | Use `find(u)==find(v)` |
| No path compression | `find` can be slow | Path compression / path halving |
| Repeatedly attaching large tree under small tree | Deeper representative trees | Union by size/rank |
| Decrementing `components` even when `union=false` | Wrong component count | Decrement only when actually merging |
| Not initializing all vertices | Drops isolated vertices | `DSU(n)` with `n` elements |
| Assuming graph is always connected | Returns a forest labeled as an MST | Check `components==1` |
| Thinking MSF may drop positive edges freely | Fails to span original components | Must have `n-c` edges |
| Adding both directions as two input edges | Duplicate edges, extra iterations | Undirected input needs one record per edge |
| Confusing Kruskal with topological sort or Dijkstra | Wrong algorithm for the objective | Distinguish spanning trees vs. paths |
| Treating negative self-loops as beneficial | Violates acyclicity | `union(u,u)=false` |
| Merging duplicate edges inconsistently | Drops cheap edge or alters weights | Keep each `Edge` properly or normalize safely |
| Unchecked `long` sum for total weight | Overflows when summing many edges | `BigInteger` or `addExact` |
| Expecting unique MST under ties | False test failures | Compare total and validity |
| Stating `O(nm)` despite using good DSU | Inaccurate worst-case bound | `O(m log m + m α(n))` |
| Not validating endpoints | Array index errors | Check indices before `union` |
| Stopping before scanning all edges on disconnected graph | Misses components | Scan all edges to build MSF |
| Checking MST solely by `n-1` edge count | May miss vertices if cycles are unchecked | Check both connected and acyclic |

**Important note:** a `selected` forest with `n-c` edges and no cycles, **if those edges properly span the original components**, is a spanning forest. However, "correct edge count" and "acyclic" must be checked against the true `c` of the original graph; never guess `c` from only the vertices appearing in input edges.

## 17. Practice Exercises

1. Given a triangle with edges `0–1 (1)`, `1–2 (2)`, `0–2 (3)`. Trace Kruskal and DSU, recording after each edge: `find(u)`, `find(v)`, decision, and component count.
2. For the 6-vertex connected graph in Section 4, sort edges using the tie-breaking rule and fill in the union table. Prove the MST total of 14 via the cut property on each chosen edge.
3. Remove edge `4–5 (6)` from the Section 4 graph. Re-run Kruskal and see which edge connects vertex 5 and how the MST total changes.
4. For the disconnected graph in Section 5, compute component count `c` independently via BFS. Verify `selected.size()==n-c` and explain why no graph-wide MST exists.
5. Implement DSU with recursive path compression instead of path halving, paired with union by rank; measure `find` counts on random inputs and compare against union by size.
6. Write a DSU with `componentSize(x)` returning `size[find(x)]`. Verify after every union that the sum of sizes of current roots equals `n`.
7. Given a graph with multiple negative self-loops and parallel edges. Explain why self-loops are always rejected, while a cheaper parallel edge can supersede an earlier one if inspected sooner.
8. Use brute force to enumerate all edge subsets for `n≤6, m≤12`. Compare MST/MSF weights with Kruskal across at least 100 random graphs.
9. Replace the sort comparator with subtraction cast to `int` and create two weights near `Long.MIN_VALUE`/`Long.MAX_VALUE`. Find a counterexample producing wrong sort order.
10. Write an **early-stopping** Kruskal version that breaks as soon as `selected.size()==n-1`, used only when all `n` vertices are connected. Compare edges processed against the full-scan version that counts rejections.
11. Add a requirement "return each forest tree" by grouping vertices by `find` root after processing all edges; do not assume the root is the smallest ID in the group.
12. With `n=1` and a self-loop of weight `-100`, prove the MST still has 0 edges and weight 0; explain using the definition of a cycle.
13. Compare Kruskal and Prim on a graph with negative weights, then on a graph with all weights equal; explain why edge lists may differ while optimal totals match.
14. Give a graph where Kruskal's MST **is not** a shortest-path tree from 0. Use the Section 14 triangle example and compare distances from 0 to 2.
15. Suppose we want to maximize the total weight of a spanning tree (maximum spanning tree). How would you change the sort order? Does DSU need to change?
16. Test adding a constant `k` to all edge weights, verifying the MSF total increases by `k(n-c)` while the optimal forest set stays unchanged, assuming no overflow.
17. Check `n=0, m=0`: compare the contract returning an empty forest against another specification defining an empty graph as having an empty MST. Why must an API state its convention explicitly?
18. For directed graphs, find an example showing DSU/Kruskal does not guarantee a valid arborescence. Look into when Chu–Liu/Edmonds is used.
19. Analyze memory when there are millions of edges but very few vertices. Compare sorting and DSU costs, and ways to handle parallel edges / streaming depending on requirements.
20. If edges are added or deleted after an MST is found, explain why dynamic MST algorithms or recomputation are needed; DSU only supports **merging sets**, not splitting sets when edges are deleted.

## 18. Summary and Application Checklist

Before applying Kruskal with DSU, ask:

- **Is the goal to connect all vertices with minimum total edge weight?** If shortest paths are asked, an MST algorithm is not the answer.
- **Is the graph undirected?** If directed, a different model for branching trees is needed.
- **Could there be multiple components?** If disconnected, return an MSF and a no-MST flag; do not pretend a single tree connects everything.
- **Have all vertices been initialized in DSU?** Do not omit isolated vertices.
- **Are edges sorted ascending by weight using proper numeric comparison?** Avoid subtraction comparators that overflow.
- **Does DSU use true `find`, path compression, and union by size/rank?**
- **Are edges added only when `union=true`?** If `union=false`, the edge closes a cycle and must be skipped.
- **Can the total weight overflow the numeric type?** Consider `BigInteger` or overflow checks.
- **Do we need rejected-edge statistics?** If not, we can stop once all `n` vertices are connected.
- **Have self-loops, parallel edges, negative weights, tied weights, `n=0`, and `n=1` been tested?**
- **Has correctness been verified via the cut property / exchange argument and small-graph tests?**

**Conclusion:** Kruskal builds a minimum spanning tree/forest by **sorting all edges in ascending weight order** and **selecting only edges connecting two distinct components**. DSU with path compression and union by size detects cycles quickly, while the **cut property** proves the greedy strategy safe, even with negative or tied weights. Connected graphs yield an MST of `n-1` edges; disconnected graphs yield an MSF of `n-c` edges. Always distinguish **optimizing total network cost** from **optimizing path distances**.
