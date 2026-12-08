# Maximum Spanning Trees and Changing Selection Criteria

A **maximum spanning tree (MaxST)** is a tree using edges of a connected undirected graph to connect all vertices, without creating cycles, while making the **selected total weight as large as possible**. It is the dual of a **minimum spanning tree (MST)**, where total weight is minimized.

If the graph is disconnected, no single tree spans the whole graph. Instead we find a **maximum spanning forest (MaxSF)**: each original connected component is connected by a tree of maximum total weight. Both MaxST and MaxSF can be solved by **Kruskal sorting edges descending** or **Prim with a max-priority queue of edges**.

However, changing selection criteria is not always just flipping a comparator. This lesson distinguishes switching from **minimum sum to maximum sum** from adding degree constraints, budgets, edge directions, bottlenecks, or multi-level objectives; those changes can invalidate the greedy proof.

This lesson belongs to the **Spanning Trees** group. You will get complete definitions, examples with negative/parallel/loop/isolated cases, correctness proofs via cuts and edge exchanges, standalone **Java 17+** implementations, spanning-forest checks, maximum bottleneck paths, and Kruskal–Prim cross-checks against a brute-force oracle across **4,166 weighted undirected graphs**.

## 1. Definitions and Spanning Requirements

Given an undirected graph `G=(V,E)` with `n` vertices, `m` edges, and weight function `w:E→ℤ`. Negative edges, zero weights, or parallel edges may exist.

A **spanning tree** `T⊆E` of a **connected** graph must satisfy all three properties:

1. All vertices belong to the same connected component in `(V,T)`.
2. `T` forms no cycles.
3. When `n≥1`, `T` has exactly `n−1` edges.

Conditions 1 and 2 imply condition 3 on finite graphs; condition 3 is a quick check. Objective:

```text
maximize sum(weight(e)) over all valid spanning trees T
```

For a disconnected graph with `c` original components, a valid spanning forest must have exactly **`n−c` edges**, contain no cycles, and preserve the **same connectivity partition** as the original graph. MaxSF maximizes the total weight among such forests.

A single-vertex component is represented by a tree with **no edges**, contributing 0 to the total. For `n=0`, by convention an empty forest has 0 components, 0 edges, and total 0.

### Important: Spanning Differs from an Arbitrary Forest

A graph with two vertices `0,1` has only a single edge of weight `−5`. Its spanning tree must accept this edge; total is `−5`. Returning two isolated vertices with total 0 is not a MaxST, because it **fails to connect two vertices that are connected in the original graph**.

Therefore never use a rule like "stop Kruskal once weight `≤0`" for standard MaxST/MaxSF. If a problem allows dropping negative links for profit, that is a **different forest-selection problem** with modified spanning requirements.

## 2. Example Graph Covering All Common Cases

Consider graph `n=8` with vertices `0..7` and undirected edges assigned IDs in order of appearance:

| Edge ID | Endpoints | Weight | Notes |
| ---: | --- | ---: | --- |
| 0 | `0–1` | 8 | Strong edge |
| 1 | `0–2` | 8 | Strong edge |
| 2 | `1–2` | 6 | Can create a cycle |
| 3 | `1–3` | −2 | Negative weight |
| 4 | `2–3` | 7 | Connects vertex 3 |
| 5 | `2–4` | 4 | Connects vertex 4 |
| 6 | `3–4` | 0 | Zero weight |
| 7 | `0–4` | 3 | Alternative edge |
| 8 | `0–1` | 8 | Parallel to ID 0 |
| 9 | `4–4` | 100 | Very heavy self-loop |
| 10 | `5–6` | −5 | Mandatory edge for 5 and 6 |
| 11 | `5–6` | −7 | Parallel yet worse than ID 10 |

Vertex `7` has no edges and is an **isolated vertex**. The original graph has three components:

```text
{0, 1, 2, 3, 4}
{5, 6}
{7}
```

With `n=8,c=3`, a spanning forest must have `8−3=5` edges. An optimal MaxSF solution:

```text
ID 0: 0--1, w= 8
ID 1: 0--2, w= 8
ID 4: 2--3, w= 7
ID 5: 2--4, w= 4
ID 10:5--6, w=-5

Total = 8 + 8 + 7 + 4 - 5 = 22
```

Self-loop `4–4` carries weight **100**, yet cannot be selected because it forms a cycle. Edge `5–6` with negative weight **−5** is mandatory, because omitting it leaves vertices 5 and 6 disconnected in the forest.

Switching to a **minimum spanning forest** using ascending order gives a solution:

```text
IDs [11, 3, 6, 7, 5]
Weights [-7, -2, 0, 3, 4]

Minimum total = -7 -2 +0 +3 +4 = -2
```

Both forests are structurally valid yet optimal for **opposite objectives**: maximum sum 22 and minimum sum −2.

## 3. Maximum Kruskal: Change Priority Order, Keep DSU

**Kruskal** starts with an edgeless forest. It inspects edges in some order, accepting an edge only if it connects **two disconnected groups** in the already-chosen forest. To find a MaxST/MaxSF, sort by **descending weight**.

```text
maximumSpanningForest(graph):
    edges = sort by weight DESCENDING
    DSU = n singleton sets
    chosen = []
    total = 0

    for (u,v,w) in edges:
        if DSU.union(u,v) succeeds:
            chosen.add((u,v,w))
            total += w

    return chosen, total, DSU.componentCount
```

DSU (*Disjoint Set Union*, or *Union-Find*) provides:

- `find(x)`: returns the representative of vertex `x`'s group;
- `union(u,v)`: merges the two groups if distinct, returning `true` when a merge occurs;
- **Path compression** and **union by size**: keep amortized operation cost near constant (`O(α(n))`).

If `find(u)==find(v)`, a path from `u` to `v` already exists in the chosen forest. Adding the new edge closes a cycle, so it must be skipped regardless of weight.

### Differences from Minimum MST

| Aspect | Minimum Kruskal | Maximum Kruskal |
| --- | --- | --- |
| Edge inspection order | Weight ascending | Weight descending |
| Cycle check | DSU rejects same-group edges | **Identical** |
| Edge count with `c` original groups | `n−c` | **`n−c`** |
| Negative-weight edges | Can be chosen | Can be chosen, even mandatory |
| Complexity | `O(m log m)` dominant | **Same** |

No new DSU structure is needed. The difference lies solely in **which direction picks the best edge** for the sum objective.

### Equal Weights and Edge IDs

When two edges tie in weight, break ties by ascending ID for **deterministic output**:

```text
weight DESC;
when tied, edgeID ASC.
```

Kruskal with this tie-breaker produces a deterministic result on the same input. Yet that **does not prove the optimal tree is unique**. The sample graph has two `0–1` edges of weight 8 (IDs 0 and 8), creating **two distinct optimal edge-ID sets**.

## 4. Maximum Prim Using a Max-Priority Queue

**Prim** builds a tree by maintaining a selected vertex set `S` and picking the **heaviest edge going from `S` to outside `S`** (crossing the cut). Add the newly reached vertex and expand the frontier.

```text
maxPrimForest(graph):
    visited[0..n-1] = false
    selected = []

    for root = 0..n-1:
        if visited[root]: continue

        visited[root] = true
        PQ = max-heap of candidate edges from root

        while PQ not empty:
            e=(u,v,w) = pop maximum weight

            if both endpoints visited:
                continue  // stale edge; would create a cycle

            if exactly one endpoint visited:
                next = unvisited endpoint
                mark next visited
                selected.add(e)
                push edges from next to unvisited neighbors
```

The `for root` loop is mandatory when the graph may be **disconnected**. The current component's queue empties before moving to the next root. An isolated vertex becomes a component with zero edges.

### Java Max-Heap Pitfall

`PriorityQueue` defaults to a min-heap. With `long` weights near numeric limits, **never** write a comparator as:

```java
return (int) (b.weight() - a.weight());
```

Subtraction can overflow and casting to `int` corrupts order. Safe version:

```java
Comparator<Edge> MAX_ORDER = (a, b) -> {
    int c = Long.compare(b.weight(), a.weight());
    return c != 0 ? c : Integer.compare(a.id(), b.id());
};
```

Swapping arguments in `Long.compare(b.weight(),a.weight())` produces **heaviest first**. Never negate `-weight`, because `-Long.MIN_VALUE` cannot be represented in `long`.

### Do Not Pick "Heaviest Edge Around Each Vertex" Independently

Prim selects the best edge **crossing the cut of the entire growing set `S`**, not one heaviest edge per individual vertex combined arbitrarily. The cut maintains global validity; independent per-vertex picks can form cycles or suboptimal structures.

## 5. Proving Optimality via the Cut Property

A **cut** partitions vertices into two sides `S` and `V\S`. An edge with one endpoint on each side **crosses the cut**.

**Maximum cut property:** if edge `e` has the **largest** weight among edges crossing a cut, and the cut respects the edges already chosen while building the forest, `e` is a **safe choice**: there exists an optimal spanning tree/forest containing the already-chosen edges together with `e`.

### Proof by Edge Exchange

Suppose `T` is an optimal MaxST not yet containing `e`. Adding `e=(u,v)` to `T` forms exactly one **cycle**. On that cycle there is another edge `f` crossing `e`'s cut. Because `e` is heaviest across the cut:

```text
w(e) >= w(f)
```

Dropping `f` from the cycle and keeping `e` yields a new tree:

```text
T' = T + e - f
weight(T') = weight(T) + w(e) - w(f)
           >= weight(T)
```

Since `T` already achieved the maximum sum, `T'` is also optimal. Thus swapping never forfeits reaching a MaxST; accepting `e` is justified.

### Why Does Kruskal Pick Safe Edges?

When Kruskal inspects `e` connecting two distinct DSU groups, all edges with **strictly greater** weight have already been examined. Any heavier edge crossing the cut around one endpoint's group would already have merged those groups when examined. Since the groups are still distinct, `e` is a heaviest remaining edge compatible with that cut and is safely accepted.

Repeating this choice while rejecting same-DSU edges produces a forest extensible to an optimum. Once all edges are processed, every original component is fully spanned into a tree, giving a MaxSF.

### Why Is Prim Also Safe?

In Prim, `S` is the visited vertex set in the current tree. The max-heap picks a maximum-weight edge joining `S` to an unvisited vertex. That is a heaviest edge crossing the cut, hence safe by the same proof. Once a component runs out of frontier edges, the algorithm starts a new tree in another component.

**This proof relies on additive edge weights and standard spanning-tree constraints.** If a problem adds vertex degree bounds, edge-type quotas, or nonlinear objectives, never reuse the argument without re-verifying it.

## 6. Cycle Property: Unique Lightest Edge of a Cycle

A useful dual statement:

> In any cycle of an undirected graph, if one edge has **strictly minimum** weight, that edge cannot belong to any MaxST.

If a MaxST contained the unique lightest edge `e` of a cycle, removing `e` splits the tree into two parts. Another edge `f` in the cycle must reconnect those two parts. Since `w(f)>w(e)`, replacing `e` with `f` increases the total, contradicting optimality.

If **multiple edges tie for lightest**, we cannot conclude all of them are forbidden from every MaxST. For instance, a three-edge cycle with weights `5,5,5` can drop any single edge and pick the other two.

Kruskal automatically skips edges closing a cycle with already-selected edges of weight **greater than or equal**. This directly reflects why we cannot simply take all heavy edges, and must enforce acyclicity.

## 7. Negative Weights, Zero Weights, Self-Loops, and Multi-Edges

**Negative edges:** never skip an edge merely for being negative. In a two-vertex component with edges `−5` and `−7`, MaxST must pick `−5`, because `−5>−7`. Taking no edges fails to span.

**Zero-weight edges:** if needed to join two groups, they must be picked. A weight-0 edge does not raise the sum yet may be the sole way to complete spanning.

**Self-loops `u–u`:** do not join distinct vertices. In Kruskal `union(u,u)` always fails; in Prim both endpoints are already visited once `u` is visited, so it never crosses a cut. Even a huge-weight self-loop is invalid.

**Parallel edges:** given two edges with the same endpoints, after one is picked the other connects vertices already in the same group (Kruskal) or both visited (Prim). When two parallel edges share the optimal weight with distinct IDs, we get **two distinct optimal edge sets by ID**.

**Isolated vertices:** form single-vertex components with 0 edges. Never infer vertex count solely from endpoints appearing in the edge list; the graph must know `n` even when all edges are absent.

**Disconnected graphs:** if a MaxSF is requested, build one tree per original component. If a **single spanning tree covering all vertices** is requested, report none exists when `c>1`. Never pass off a MaxSF as a single tree without stating so.

**Empty graphs:** for `n=0`, empty forest has total 0 and 0 components. For `n=3, m=0`, there are 3 components, 0 edges, total 0.

## 8. Multiple Optimal Solutions and the Role of Tie-Breaking

If all edge weights are **distinct**, the optimal spanning tree of a connected graph is unique. If equal weights exist, multiple MaxSTs **may** exist, yet having two equal-weight edges **does not force** multiple solutions.

For example, a triangle with three weight-5 edges: picking any two gives total 10, so there are **three** optimal edge sets.

In the sample graph, IDs 0 and 8 both connect `0–1` with weight 8. Picking ID 0 or ID 8 alongside the other edges both give total 22. Brute force confirms there are exactly **2 maximum spanning forests by edge-ID set** in this example.

Distinguish carefully:

- **Optimal value:** a single number (22 in the example).
- **One specific solution:** one set or list of chosen edge IDs.
- **Number of distinct solutions by edge ID:** counts optimal subsets of `E`.
- **Number of distinct vertex-pair structures:** may be smaller if parallel edges with identical endpoints are treated as equivalent.

Kruskal/Prim solve value optimization and return **one** solution. The two algorithms can return **different edge sets** under ties; comparing edge-ID arrays alone never proves an algorithm wrong. Check forest validity and optimal total instead.

Counting all MaxST/MaxSF on large graphs is a separate problem; do not treat union counts or tied-edge counts as the number of solutions. Matrix–Tree / weight-group tree counting may be required, whereas `2^m` brute force suits only tiny inputs.

## 9. Maximum Bottleneck: Path Property on a MaxST

Beyond maximizing **total tree weight**, a MaxST also answers **widest path / maximum bottleneck path** queries (maximizing the minimum edge capacity along a path).

For a path `P`, define:

```text
bottleneck(P) = min(weight(e) for every edge e on P)

widest(u,v) = max over all u-v paths P of bottleneck(P)
```

**Theorem:** if `T` is a MaxST, the unique path between `u` and `v` in `T` has bottleneck equal to `widest(u,v)` in the original graph. For a MaxSF, this holds for any two vertices in the same original component.

### Why?

Take a lightest edge `e` on the `T`-path from `u` to `v`, with weight `b`. Removing `e` splits `T` into two sides separating `u` and `v`. Any `u–v` path in the original graph must cross that cut. If some path had **every edge heavier than `b`**, that path would contain an edge `f` crossing the cut with `w(f)>b`. Replacing `e` with `f` increases the MaxST sum, contradicting optimality. Thus no path has bottleneck exceeding `b`; the `T`-path achieves `b` and is optimal.

In the sample graph, the `T`-path from 1 to 4 is `1–0–2–4` with weights `8,8,4`. Its bottleneck is **4**, which is also the maximum over all paths between 1 and 4 in the original graph.

### Maximum Bottleneck Spanning Tree vs. Maximum Total Spanning Tree

Every MaxST is also a **maximum bottleneck spanning tree** (maximizing the smallest edge weight in the tree). Yet the converse **does not always hold**.

For example, a triangle with weights `9,8,8`. Tree `9+8` has total 17 and bottleneck 8; tree `8+8` has total 16 yet also bottleneck 8. Hence maximizing the bottleneck does not guarantee maximizing the total sum.

If a problem asks for **a widest path between two vertices**, you can use the MaxST path or a max-min variant of Dijkstra. If it asks for **a maximum-total spanning tree**, optimize the MaxST sum directly; do not maximize only the weakest edge and assume total sum follows.

## 10. Changing Selection Criteria: Three Problem Categories

### A. Only Flipping the Total-Weight Optimization Direction

The feasible set remains **all valid undirected spanning trees**; we only change:

```text
maximize sum(weight(e))
```

to:

```text
minimize sum(weight(e))
```

Here reversing edge order suffices:

- **MaxST/MaxSF:** Kruskal sorts **descending**, Prim uses max-heap.
- **MinST/MinSF:** Kruskal sorts **ascending**, Prim uses min-heap.

The cut/exchange proof swaps "heaviest crossing cut" with "lightest crossing cut." In Java, **reverse the comparator** rather than negating `−w`: for `Long.MIN_VALUE`, negation overflows.

### B. Changing Each Edge's Fixed Score Function

If a problem assigns an independent `score(e)` to each edge and optimizes `sum(score(e))` over the **same spanning-tree set**, Kruskal/Prim can still sort by `score`. For example, scores representing predefined capacity, importance, or link quality.

However, if the objective is a **product** of reliability probabilities, summing probabilities is not equivalent to multiplying them. When independent probabilities fit, multiplying positive probabilities can be converted to summing logarithms; verify and state assumptions first. If an edge's score depends on which other edges were already chosen, the objective is **no longer independently additive**, and the standard cut property no longer proves correctness automatically.

For **multi-objective** goals like prioritizing count of type-A edges before total weight, do not pack them into one number using a "huge multiplier" unless numeric bounds are proven, to avoid overflow and preserve exact priority order.

### C. Changing the Feasible Solution Set

If you add constraints such as:

- Every vertex degree `≤2`;
- A specific vertex allowed only one edge;
- Mandatory inclusion/exclusion of edge groups;
- Budget or quota on edge types;
- Directed edges requiring a rooted directed tree;

then it is no longer standard MaxST. A new comparator cannot fix the fact that **greedy may no longer be safe**.

For example, a spanning tree over `n` vertices with all degrees `≤2` must be **a Hamiltonian path**; that is far harder than unconstrained MaxST. If the graph is directed, a **maximum arborescence** algorithm is required instead of default undirected Kruskal/Prim.

**Method-selection rule:** first define the **valid solution set**, then define the **objective function**, and only then choose or adapt the algorithm.

## 11. Complexity and Memory

Let `n` be the vertex count and `m` be the stored undirected edge count, including parallel edges and self-loops.

| Algorithm | Time | Auxiliary memory |
| --- | --- | --- |
| Kruskal with sort + DSU | `O(n+m log(m+1)+mα(n))` | `O(n+m)` if cloning edges for sorting |
| Prim with adjacency list + max-heap | `O(n+m log(m+1))` | `O(n+m)` |
| Brute force over all edge subsets | `O(2^m·poly(n,m))` | Depends on checks, tiny `n,m` only |
| All-pairs max-min Floyd for bottleneck testing | `O(n³)` | `O(n²)` |

In Kruskal, `α(n)` is the inverse Ackermann function, growing extremely slowly. Edge sorting typically dominates. In adjacency-list Prim, each undirected edge appears in at most two adjacency lists, and by pushing only edges to unvisited endpoints in the code, at most one useful candidate entry is generated per edge.

**Never run brute force on large graphs**: even `m=40` has roughly `2^40` edge subsets.

### Edge Count Is Exactly `n−c`

DSU starts with `n` groups, and each accepted cross-group edge decreases the group count by 1. After inspecting all edges, the group count equals `c` of the original graph, so **`n−c`** edges are accepted. This is a quick sanity invariant, though insufficient alone: also verify connectivity and acyclicity.

### Total Weight Can Overflow `long`

Even when every `w(e)` fits in `long`, summing many edges may not. The demo uses `Math.addExact` to throw `ArithmeticException` if an intermediate sum exceeds numeric bounds. When totals can exceed 64 bits, use `BigInteger` or an appropriate numeric type instead of wrapping silently.

Never use `-Long.MIN_VALUE` or weight subtraction inside comparators, as both can overflow. `Long.compare` preserves order even at minimum/maximum extremes.

## 12. Full Java 17+: Max/Min Kruskal, Prim, and Oracles

Save the program below as **`MaximumSpanningForestDemo.java`**. It includes:

- Undirected `Graph` with `n` vertices and `Edge(id,u,v,weight)` edges, allowing parallel edges, self-loops, negative/zero weights.
- `DSU` with path compression and union by size.
- `kruskal(g,true)` for MaxSF; `kruskal(g,false)` for MinSF; overflow-safe comparator via `Long.compare`.
- `primMaximum` expanding via heaviest crossing edge across all components, including isolated vertices.
- `verifyForest` checking chosen edges are acyclic, count `n−c`, match original connectivity, and match total weight.
- `bruteMaximum` testing all edge subsets when `m≤20`, returning optimal sum and count of optimal edge-ID sets.
- Two bottleneck oracles: **all-pairs max-min Floyd** on the original graph and bottlenecks along unique paths in the chosen forest.
- Exhaustive generator of **4,166 simple weighted undirected graphs for `n≤4`**, cross-checking Kruskal, Prim, brute force, and bottlenecks; multi-edge/loop sample graph checked separately.

### Full Source Code

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class MaximumSpanningForestDemo {
    record Edge(int id, int u, int v, long weight) {}

    record Forest(long totalWeight, int components,
                  List<Edge> chosen) {}

    record Brute(long weight, long ways, int components) {}

    static final class Graph {
        final int n;
        final List<Edge> edges = new ArrayList<>();

        Graph(int n) {
            if (n < 0) {
                throw new IllegalArgumentException("n must be >= 0");
            }
            this.n = n;
        }

        void addEdge(int u, int v, long weight) {
            if (u < 0 || v < 0 || u >= n || v >= n) {
                throw new IllegalArgumentException("invalid endpoint");
            }
            edges.add(new Edge(edges.size(), u, v, weight));
        }
    }

    static final class DSU {
        final int[] parent, size;
        int parts;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
            parts = n;
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        int find(int x) {
            while (parent[x] != x) {
                parent[x] = parent[parent[x]];
                x = parent[x];
            }
            return x;
        }

        boolean unite(int a, int b) {
            a = find(a);
            b = find(b);
            if (a == b) {
                return false;
            }
            if (size[a] < size[b]) {
                int temp = a;
                a = b;
                b = temp;
            }
            parent[b] = a;
            size[a] += size[b];
            parts--;
            return true;
        }
    }

    static final Comparator<Edge> MAX_ORDER = (a, b) -> {
        int cmp = Long.compare(b.weight(), a.weight());
        return cmp != 0 ? cmp : Integer.compare(a.id(), b.id());
    };

    static final Comparator<Edge> MIN_ORDER = (a, b) -> {
        int cmp = Long.compare(a.weight(), b.weight());
        return cmp != 0 ? cmp : Integer.compare(a.id(), b.id());
    };

    // maximum=true: MaxSF; false: MinSF.
    static Forest kruskal(Graph graph, boolean maximum) {
        ArrayList<Edge> ordered = new ArrayList<>(graph.edges);
        ordered.sort(maximum ? MAX_ORDER : MIN_ORDER);

        DSU dsu = new DSU(graph.n);
        ArrayList<Edge> picked = new ArrayList<>();
        long total = 0;
        for (Edge e : ordered) {
            if (dsu.unite(e.u(), e.v())) {
                picked.add(e);
                total = Math.addExact(total, e.weight());
            }
        }
        return new Forest(total, dsu.parts, List.copyOf(picked));
    }

    static Forest primMaximum(Graph graph) {
        List<List<Edge>> adjacent = new ArrayList<>();
        for (int i = 0; i < graph.n; i++) {
            adjacent.add(new ArrayList<>());
        }
        for (Edge e : graph.edges) {
            adjacent.get(e.u()).add(e);
            if (e.u() != e.v()) {
                adjacent.get(e.v()).add(e);
            }
        }

        boolean[] visited = new boolean[graph.n];
        ArrayList<Edge> picked = new ArrayList<>();
        int components = 0;
        long total = 0;

        for (int root = 0; root < graph.n; root++) {
            if (visited[root]) {
                continue;
            }

            components++;
            visited[root] = true;
            PriorityQueue<Edge> frontier =
                new PriorityQueue<>(MAX_ORDER);

            for (Edge e : adjacent.get(root)) {
                int other = e.u() == root ? e.v() : e.u();
                if (!visited[other]) {
                    frontier.add(e);
                }
            }

            while (!frontier.isEmpty()) {
                Edge e = frontier.remove();
                boolean uSeen = visited[e.u()];
                boolean vSeen = visited[e.v()];

                if (uSeen == vSeen) {
                    // Both visited => stale; cannot join the cut.
                    continue;
                }

                int next = uSeen ? e.v() : e.u();
                visited[next] = true;
                picked.add(e);
                total = Math.addExact(total, e.weight());

                for (Edge out : adjacent.get(next)) {
                    int other = out.u() == next ? out.v() : out.u();
                    if (!visited[other]) {
                        frontier.add(out);
                    }
                }
            }
        }
        return new Forest(total, components, List.copyOf(picked));
    }

    static List<Integer> chosenIds(Forest forest) {
        ArrayList<Integer> ids = new ArrayList<>();
        for (Edge e : forest.chosen()) {
            ids.add(e.id());
        }
        return List.copyOf(ids);
    }

    // Structural oracle: chosen edges must span every original
    // component, be acyclic, and sum to recorded total.
    static void verifyForest(Graph graph, Forest forest) {
        DSU original = new DSU(graph.n);
        for (Edge e : graph.edges) {
            original.unite(e.u(), e.v());
        }

        if (forest.components() != original.parts
                || forest.chosen().size() != graph.n - original.parts) {
            throw new AssertionError("wrong forest edge count");
        }

        DSU selected = new DSU(graph.n);
        boolean[] used = new boolean[graph.edges.size()];
        long total = 0;

        for (Edge e : forest.chosen()) {
            if (e.id() < 0 || e.id() >= graph.edges.size()
                    || used[e.id()]
                    || !graph.edges.get(e.id()).equals(e)) {
                throw new AssertionError("bad edge ID");
            }
            used[e.id()] = true;
            if (!selected.unite(e.u(), e.v())) {
                throw new AssertionError("cycle");
            }
            total = Math.addExact(total, e.weight());
        }

        if (total != forest.totalWeight()) {
            throw new AssertionError("incorrect total");
        }
        for (int u = 0; u < graph.n; u++) {
            for (int v = 0; v < graph.n; v++) {
                if ((original.find(u) == original.find(v))
                        != (selected.find(u) == selected.find(v))) {
                    throw new AssertionError("does not span component");
                }
            }
        }
    }

    // Independent exhaustive oracle; m <= 20 edges only.
    static Brute bruteMaximum(Graph graph) {
        int m = graph.edges.size();
        if (m > 20) {
            throw new IllegalArgumentException("too many edges");
        }

        DSU original = new DSU(graph.n);
        for (Edge e : graph.edges) {
            original.unite(e.u(), e.v());
        }
        int required = graph.n - original.parts;

        boolean found = false;
        long best = 0;
        long ways = 0;
        for (int mask = 0; mask < (1 << m); mask++) {
            if (Integer.bitCount(mask) != required) {
                continue;
            }

            DSU chosen = new DSU(graph.n);
            boolean cycle = false;
            long total = 0;
            for (int i = 0; i < m; i++) {
                if ((mask & (1 << i)) == 0) {
                    continue;
                }
                Edge e = graph.edges.get(i);
                if (!chosen.unite(e.u(), e.v())) {
                    cycle = true;
                    break;
                }
                total = Math.addExact(total, e.weight());
            }

            if (cycle || chosen.parts != original.parts) {
                continue;
            }
            boolean sameGroups = true;
            for (int u = 0; u < graph.n && sameGroups; u++) {
                for (int v = 0; v < graph.n; v++) {
                    if ((original.find(u) == original.find(v))
                            != (chosen.find(u) == chosen.find(v))) {
                        sameGroups = false;
                        break;
                    }
                }
            }
            if (!sameGroups) {
                continue;
            }

            if (!found || total > best) {
                found = true;
                best = total;
                ways = 1;
            } else if (total == best) {
                ways++;
            }
        }

        if (!found) {
            throw new AssertionError("no spanning forest found");
        }
        return new Brute(best, ways, original.parts);
    }

    // Floyd max-min oracle for widest bottleneck paths.
    // null represents unreachable; diagonal is +infinity.
    static Long[][] widestAllPairs(Graph graph) {
        Long[][] capacity = new Long[graph.n][graph.n];
        for (int v = 0; v < graph.n; v++) {
            capacity[v][v] = Long.MAX_VALUE;
        }

        for (Edge e : graph.edges) {
            int u = e.u(), v = e.v();
            if (u == v) {
                continue;
            }
            if (capacity[u][v] == null
                    || e.weight() > capacity[u][v]) {
                capacity[u][v] = e.weight();
                capacity[v][u] = e.weight();
            }
        }

        for (int k = 0; k < graph.n; k++) {
            for (int i = 0; i < graph.n; i++) {
                for (int j = 0; j < graph.n; j++) {
                    if (capacity[i][k] == null
                            || capacity[k][j] == null) {
                        continue;
                    }
                    long via = Math.min(
                        capacity[i][k], capacity[k][j]);
                    if (capacity[i][j] == null
                            || via > capacity[i][j]) {
                        capacity[i][j] = via;
                    }
                }
            }
        }
        return capacity;
    }

    // Independent bottleneck traversal over the selected forest.
    static Long[][] treeBottlenecks(int n, List<Edge> chosen) {
        List<List<Edge>> adj = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            adj.add(new ArrayList<>());
        }
        for (Edge e : chosen) {
            adj.get(e.u()).add(e);
            adj.get(e.v()).add(e);
        }

        Long[][] result = new Long[n][n];
        for (int root = 0; root < n; root++) {
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            seen[root] = true;
            result[root][root] = Long.MAX_VALUE;
            queue.addLast(root);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Edge e : adj.get(u)) {
                    int v = e.u() == u ? e.v() : e.u();
                    if (!seen[v]) {
                        seen[v] = true;
                        result[root][v] = Math.min(
                            result[root][u], e.weight());
                        queue.addLast(v);
                    }
                }
            }
        }
        return result;
    }

    static void verifyGraph(Graph graph) {
        Forest a = kruskal(graph, true);
        Forest b = primMaximum(graph);
        Brute expected = bruteMaximum(graph);

        verifyForest(graph, a);
        verifyForest(graph, b);

        if (a.totalWeight() != expected.weight()
                || b.totalWeight() != expected.weight()
                || a.components() != expected.components()
                || b.components() != expected.components()) {
            throw new AssertionError("wrong maximum total");
        }

        Long[][] widest = widestAllPairs(graph);
        Long[][] onTree = treeBottlenecks(
            graph.n, a.chosen());
        for (int u = 0; u < graph.n; u++) {
            for (int v = 0; v < graph.n; v++) {
                if (!Objects.equals(widest[u][v], onTree[u][v])) {
                    throw new AssertionError("wrong widest bottleneck");
                }
            }
        }
    }

    // All simple undirected weighted graphs n=0..4.
    // Each pair u<v: absent, weight -2, 0, or 3.
    static int verifyAllSmallGraphs() {
        int checked = 0;
        for (int n = 0; n <= 4; n++) {
            ArrayList<int[]> pairs = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = u + 1; v < n; v++) {
                    pairs.add(new int[]{u, v});
                }
            }

            int variants = 1;
            for (int i = 0; i < pairs.size(); i++) {
                variants *= 4;
            }

            for (int code = 0; code < variants; code++) {
                Graph graph = new Graph(n);
                int remaining = code;
                for (int[] pair : pairs) {
                    int kind = remaining % 4;
                    remaining /= 4;
                    if (kind != 0) {
                        long weight = kind == 1 ? -2L
                                    : kind == 2 ? 0L : 3L;
                        graph.addEdge(pair[0], pair[1], weight);
                    }
                }
                verifyGraph(graph);
                checked++;
            }
        }
        return checked;
    }

    public static void main(String[] args) {
        Graph sample = new Graph(8);
        long[][] edgeData = {
            {0,1,8}, {0,2,8}, {1,2,6}, {1,3,-2},
            {2,3,7}, {2,4,4}, {3,4,0}, {0,4,3},
            {0,1,8}, {4,4,100}, {5,6,-5}, {5,6,-7}
        };
        for (long[] e : edgeData) {
            sample.addEdge((int) e[0], (int) e[1], e[2]);
        }

        Forest maximum = kruskal(sample, true);
        Forest prim = primMaximum(sample);
        Forest minimum = kruskal(sample, false);
        Brute brute = bruteMaximum(sample);

        System.out.println(
            "Max Kruskal: weight=" + maximum.totalWeight()
            + ", components=" + maximum.components()
            + ", ids=" + chosenIds(maximum));
        System.out.println(
            "Max Prim: weight=" + prim.totalWeight()
            + ", components=" + prim.components()
            + ", ids=" + chosenIds(prim));
        System.out.println(
            "Min Kruskal: weight=" + minimum.totalWeight()
            + ", ids=" + chosenIds(minimum));
        System.out.println(
            "Optimal edge-ID forests (brute): " + brute.ways());
        System.out.println(
            "Widest bottleneck 1 to 4: "
            + widestAllPairs(sample)[1][4]);

        Graph empty = new Graph(0);
        System.out.println(
            "Empty graph: weight=" + kruskal(empty, true).totalWeight()
            + ", components=" + primMaximum(empty).components());

        Graph isolated = new Graph(3);
        System.out.println(
            "No edges n=3: components="
            + kruskal(isolated, true).components());

        Graph extreme = new Graph(2);
        extreme.addEdge(0, 1, Long.MIN_VALUE);
        System.out.println(
            "Long.MIN_VALUE edge retained: "
            + (kruskal(extreme, true).totalWeight()
               == Long.MIN_VALUE));

        verifyGraph(sample);
        System.out.println(
            "Exhaustive weighted graphs n<=4: "
            + verifyAllSmallGraphs() + " OK");
    }
}
```

### Compile and Run Commands

Requires **JDK 17 or newer** because the example uses `record`.

```bash
javac -encoding UTF-8 MaximumSpanningForestDemo.java
java MaximumSpanningForestDemo
```

**Expected stdout:**

```text
Max Kruskal: weight=22, components=3, ids=[0, 1, 4, 5, 10]
Max Prim: weight=22, components=3, ids=[0, 1, 4, 5, 10]
Min Kruskal: weight=-2, ids=[11, 3, 6, 7, 5]
Optimal edge-ID forests (brute): 2
Widest bottleneck 1 to 4: 4
Empty graph: weight=0, components=0
No edges n=3: components=3
Long.MIN_VALUE edge retained: true
Exhaustive weighted graphs n<=4: 4166 OK
```

### Explaining Stdout

- **Max Kruskal** and **Max Prim** both achieve total 22 and accept 5 edges. In this example with ascending IDs and roots, they happen to choose the exact same ID list `[0,1,4,5,10]`. On other inputs with ties, lists may differ and still be valid.
- **Min Kruskal** sums to `−2` by reversing weight order, not due to any DSU bug.
- **Brute 2:** there are two optimal MaxSF edge-ID sets, differing between IDs 0 and 8, which share endpoints and weight.
- **Widest 4:** the MaxST path between 1 and 4 has minimum edge weight 4, matching independent Floyd max-min.
- **Empty graph** has 0 components, while the 3-vertex edgeless graph has 3 components.
- **`Long.MIN_VALUE`** can still be a mandatory edge of a two-vertex spanning tree; the code does not negate weights.
- **Exhaustive 4166** verifies forest structure, sum against brute force, and widest bottlenecks for every vertex pair in each small graph.

## 13. Independent Testing: Why Need More Than One Algorithm?

To verify a MaxSF output, Kruskal and Prim returning **the same total** is not proof enough if both accidentally share a wrong assumption. Therefore the code includes **`bruteMaximum`**, which computes the optimum without Kruskal's sort order or Prim's frontier.

### Brute Force Directly Against the Specification

For small `m`, enumerate subsets of `E`:

```text
for each subset of edges:
    if edgeCount != n - originalComponentCount:
        skip
    if subset contains a cycle:
        skip
    if subset fails to connect each original component:
        skip

    maximize totalWeight(subset)
```

This directly tests the specification "forest spanning each original component, acyclic, maximum total." Parallel edges with distinct IDs count as **two distinct subset choices**.

### The Exhaustive 4,166-Graph Suite

With `n` vertices, there are `n(n−1)/2` unordered pairs. Each pair has four states: **absent, weight `−2`, weight `0`, weight `3`**. So the graph count for each `n` is:

```text
n=0: 4^0 =    1
n=1: 4^0 =    1
n=2: 4^1 =    4
n=3: 4^3 =   64
n=4: 4^6 = 4096

Total:      4166 graphs
```

Each graph is tested three ways:

1. **Descending Kruskal**;
2. **Max-heap Prim**;
3. **Brute force** picking the best subset.

Then the code independently compares **path bottlenecks in Kruskal's forest** against **Floyd max-min** on the original graph. Results are compared by **value and validity**, without forcing both algorithms to return the same IDs under ties.

The exhaustive suite uses **simple graphs** (no self-loops or parallel edges) to bound case count. The sample graph with parallel edges and self-loops is verified separately by brute force. Finite testing does not replace the general cut/exchange proof, yet reliably exposes comparator, negative-handling, component-count, cycle, and tie-breaking bugs.

### Distinguishing Test Oracles from Production Algorithms

Brute force checks `2^m` subsets and fits only small inputs (capped at 20 edges in code). Floyd max-min takes `O(n³)` and is mainly for cross-checking or small vertex counts. For large graphs, the real solution is Kruskal/Prim in roughly `O(m log m)`.

Never deploy brute-force code on real systems with hundreds of thousands of edges.

## 14. Edge Cases and API Limits

**`n=0`:** empty forest, weight 0, components 0. No ordinary spanning tree exists.

**`n=1`:** one vertex is a 0-edge tree, weight 0. Any self-loop on it is still rejected.

**No edges:** with `n` vertices, there are `n` single-vertex components. The optimal forest has 0 edges and sum 0.

**Graph with only negative edges:** if original vertices are connected via negative edges, MaxSF must still take enough edges to span all groups. Pick the **least damaging** negative edges among valid trees, rather than dropping all edges.

**Parallel edges of different weights:** between two vertices with only `−5` and `−7`, maximum picks `−5`, minimum picks `−7`. With more groups/cycles, choices still follow global rules.

**Huge self-loop:** never accepted. In the sample graph, edge ID 9 of weight 100 is discarded rather than raising the optimal weight to 122.

**Same sum, different edges:** never force Kruskal and Prim outputs to match; verify totals and forest properties.

**`Long.MIN_VALUE` weight:** the comparator must be safe and avoid negation. Total can be valid if one edge carries extreme negative weight; if adding multiple edges overflows, `Math.addExact` rejects it.

**Total exceeding `long`:** a representation limit; use `BigInteger` if inputs allow sums beyond 64 bits. Never blame the graph algorithm merely because the chosen numeric type is too narrow.

**Directed graphs:** when direction truly matters, undirected spanning trees solve the wrong problem; use arborescence models and algorithms.

**Dynamic inputs:** if edges are added or deleted after building a MaxST, the old tree may become suboptimal. Recompute Kruskal/Prim; dynamic graph data structures are a separate topic rather than reusing stale DSU state.

## 15. Common Pitfalls

1. **Swapping max to min in comparator:** returns minimum sum instead of maximum.
2. **Dropping negative edges:** the forest fails to span an original component.
3. **Dropping zero-weight edges:** a group may remain disconnected even though total does not increase.
4. **Accepting high-weight self-loops:** violates acyclicity.
5. **Picking every very heavy edge:** can create cycles; DSU/`visited` remains mandatory.
6. **Expecting `n−1` edges on disconnected graphs:** a valid forest has `n−c` edges.
7. **Calling Prim only from root 0:** misses other components, especially isolated vertices.
8. **Not skipping stale edges in Prim:** accepts edges with both endpoints visited, forming cycles.
9. **Thinking Prim picks each vertex's heaviest edge:** edges must cross **the cut of the already-built vertex set**, not arbitrary local maxima.
10. **Comparing weights by subtraction cast to `int`:** overflows and breaks order.
11. **Using `−Long.MIN_VALUE` to reuse MinST:** arithmetic overflow.
12. **Not checking sum overflow:** large positive totals can wrap to bogus negative numbers.
13. **Counting parallel edges as one when counting edge-ID sets:** gives wrong solution counts.
14. **Counting edge-ID sets as distinct vertex-pair topologies:** overcounts solutions.
15. **Requiring Kruskal and Prim to share identical edge lists:** under ties, distinct trees can both be optimal.
16. **Assuming every maximum bottleneck tree is also a maximum total tree:** the converse is false.
17. **Using spanning-tree greedy logic under extra constraints:** degree bounds, colors, or budgets can break the cut property.
18. **Applying undirected Kruskal to directed graphs:** ignores essential direction constraints.
19. **Checking only edge count without connectivity/acyclicity:** total might match by coincidence with an invalid structure.
20. **Not distinguishing "a tree" from "a forest":** when disconnected, the output contract changes significantly.

## 16. Practice Exercises

**Exercise 1 — Triangle:** three edges with weights `9,8,1`. Find the maximum and minimum spanning trees and explain why they use different edge sets.

**Exercise 2 — Mandatory negative:** two vertices, one edge `−5`. Why does the maximum tree have total `−5`, not `0`?

**Exercise 3 — Forest:** a graph consists of 5 vertices in one group, 2 vertices in another, and one isolated vertex. Determine `n`, `c`, and edge count of a valid forest.

**Exercise 4 — Kruskal trace:** on the Section 2 graph, sort edges descending; record DSU acceptance/rejection for each edge ID, especially self-loop 9 and negative edge 10.

**Exercise 5 — Prim trace:** starting from 0, record the frontier after visiting each vertex. Why must edges with both endpoints visited be skipped?

**Exercise 6 — Ties:** find two optimal edge-ID forests on the Section 2 graph by swapping ID 0 with ID 8. Compare totals and counts if parallel copies are considered equivalent.

**Exercise 7 — Cut proof:** pick a cut of a graph and prove replacing a lighter crossing edge with a heaviest crossing edge keeps or increases the total.

**Exercise 8 — Cycle proof:** prove the unique minimum-weight edge on a cycle cannot belong to a MaxST. What if multiple edges tie for lightest?

**Exercise 9 — Bottleneck:** triangle `9,8,8` has two trees with bottleneck 8 yet different totals. Explain why maximizing bottleneck does not imply maximizing total.

**Exercise 10 — Choosing weights:** if each edge has capacity and latency, when do you use MaxST by capacity vs. MinST by latency? Why can't you blend both objectives without defining a priority order?

**Exercise 11 — Comparator:** create a graph with `Long.MIN_VALUE` and `Long.MAX_VALUE` edges; use `Long.compare` to sort safely without negation or subtraction.

**Exercise 12 — Brute oracle:** for `n≤4`, generate graphs with weights `−2,0,3`; test all edge subsets to cross-check totals with Kruskal/Prim.

**Exercise 13 — Many widest-path queries:** preprocess a MaxST using LCA/binary lifting, storing min edge weight on jump paths to answer `u–v` bottlenecks; check same component first.

**Exercise 14 — Degree constraints:** give a graph whose MaxST has a vertex of degree greater than 2. Why can't you simply run Kruskal and delete violating edges while guaranteeing optimality?

**Exercise 15 — Zero edges and disconnected:** construct a graph with a component connected solely by a weight-0 edge plus an isolated vertex. Compare the optimal forest against arbitrarily dropping weight-0 edges.

## 17. Completion Checklist

1. Is the graph **undirected** or directed?
2. Does the problem ask for a **tree** (must be connected) or a **forest** when disconnected?
3. Is the objective **maximum sum**, minimum sum, bottleneck, or another criterion?
4. Are all `n` vertices accounted for, including isolated ones?
5. For MaxST/MaxSF, are weights sorted **descending** or stored in a **max-heap**?
6. Are DSU/`visited` cycle checks in place, especially for self-loops?
7. Are negative and zero-weight edges kept when required for spanning?
8. Do parallel edges/ties have clear IDs and output rules?
9. When the graph has `c` components, does the chosen edge count equal `n−c`?
10. Does the forest match the original graph's connectivity partition?
11. Is total weight computed in a wide enough type without silent overflow?
12. Does the comparator use `Long.compare` instead of weight subtraction or negation?
13. Can you justify selections via the **cut/exchange property**?
14. If extra constraints were added, have you checked whether greedy assumptions still hold?
15. Have you distinguished maximum total from maximum bottleneck?
16. Have you tested empty, edgeless, multi-component, self-loop, duplicate, negative, zero, tied, and `long`-boundary graphs?
17. On small inputs, have you cross-checked totals against a brute-force oracle and bottlenecks against an independent method?

**Completion criterion:** you can explain, prove, and implement **maximum spanning tree/forest** via descending Kruskal or max-heap Prim; handle disconnected graphs, negative weights, zero weights, self-loops, and parallel edges; recognize when **changing criteria** merely flips a comparator versus when altered constraints require a different algorithm; and understand why MaxST paths possess the **widest bottleneck path** property.
