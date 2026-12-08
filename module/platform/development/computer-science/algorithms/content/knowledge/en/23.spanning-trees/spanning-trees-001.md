# Minimum Spanning Tree, Spanning Forest, and Connectivity Conditions

> **Topic:** Computer Science Algorithms → Spanning Trees.  
> **Focus:** Understand **when a spanning tree exists**, distinguish a spanning tree from a **minimum spanning tree (MST)** and a spanning forest from a **minimum spanning forest (MSF)**, prove the safe-edge rule, handle disconnected graphs, and correctly implement Kruskal/Prim on weighted undirected graphs. Examples use **Java 17+**, including standalone runnable programs, stdout, exercises, and brute-force cross-checks.

## 1. From Undirected Graphs to Spanning Trees

Given an undirected graph `G=(V,E)` with `n=|V|` vertices and `m=|E|` edges. An edge `{u,v}` has weight `w(u,v)`, which can be negative, zero, or positive unless restricted by the problem statement.

A **tree** is an undirected graph that is **connected** and **acyclic**. For `n>=1`, three classical properties are equivalent when a graph has exactly `n` vertices:

1. Connected and acyclic.
2. Connected and has exactly `n−1` edges.
3. Acyclic and has exactly `n−1` edges.

A **spanning tree** of `G` is a tree `T=(V,E_T)` that uses **all original vertices** while taking only edges belonging to `G`:

- `V(T)=V(G)`.
- `E_T ⊆ E(G)`.
- `T` is connected and acyclic.
- For `n>=1`, `|E_T|=n−1`.

The word "spanning" means **not omitting any vertex**. A spanning tree may omit many edges of `G`, but it must not omit any vertex, even vertices with few incident edges.

### 1.1. Tree Weight and the MST Problem

For a spanning tree `T`, its total weight is:

`weight(T) = Σ_(e∈E_T) w(e)`.

A **Minimum Spanning Tree — MST** is a spanning tree with the **minimum total weight** among all spanning trees of the same graph.

There is no requirement that "every edge is the lightest" or that "paths from a root to every vertex are shortest paths." The objective is to **minimize the total weight of the entire edge set connecting all vertices**.

In cable networks, pipelines, or bidirectional connection systems, an MST models connecting all points with the **minimum total construction cost**, provided costs are additive over edges and there are no additional constraints.

### 1.2. A Spanning Tree May Not Be Unique

A graph can have many spanning trees. Even an MST can have multiple optimal solutions with the same total weight.

For example, a triangle whose three edges all have weight 1: choosing any **two edges** connects all three vertices without creating a cycle, giving total 2. Therefore, there are **three distinct MSTs**.

When a problem asks only for **one MST**, Kruskal/Prim may return any optimal solution. When a problem asks for all MSTs, the count of MSTs, or lexicographical edge ordering, additional mechanisms must be designed.

## 2. Existence Condition for a Spanning Tree: Connectivity Is Mandatory

For an undirected graph with **at least one vertex**:

> **G has a spanning tree if and only if G is connected.**

### 2.1. Proof of Necessity

If `G` has a spanning tree `T`, then between any two vertices `u` and `v` there is a path in `T` because `T` is connected. Every edge of `T` also belongs to `G`, so `u` and `v` have a path in `G`. Therefore **G is connected**.

### 2.2. Proof of Sufficiency

Suppose `G` is connected. We can start from one vertex and run DFS/BFS; whenever a new vertex is discovered, keep the edge that led to it.

- Every vertex is discovered, because `G` is connected.
- Every vertex other than the source has exactly **one parent edge** when first discovered.
- The parent edges form no cycles, because each edge connects a visited vertex to an **unvisited** vertex.
- There are exactly `n−1` parent edges.

Those chosen edges form a spanning tree. Since the set of spanning trees is finite for a finite graph, a spanning tree with the minimum total weight also exists: **an MST exists**.

### 2.3. The Case n=1

A graph with **only one vertex** and no edges is still considered **connected**. Its unique spanning tree is that single vertex itself, with **0 edges** and total weight **0**.

This case is very easy to mishandle if code rigidly requires "at least one edge was selected."

### 2.4. The Case n=0

A graph with **no vertices** has different conventions across references: "is the empty graph connected?" or "is there an empty spanning tree?" are not always defined the same way.

**Programming convention of this lesson:** for `n=0`, return an empty forest with total cost 0, **component count 0**, and `hasSpanningTree=false` because there is no tree with at least one vertex. For `n>=1`, check the exact theorem `components==1`.

A problem statement may specify a different convention; in that case, follow **the problem's input/output contract**, rather than applying this convention blindly.

### 2.5. What If G Is Disconnected?

If `G` has `k>=2` connected components, we cannot pick edges of `G` to connect those components, because **there are no edges between them**. Therefore **there is no spanning tree for all of G**, and likewise **no graph-wide MST**.

Do not return a small tree inside one component and call it the MST of all of `G`. Instead, you can return a **minimum spanning forest (MSF)**, consisting of one MST for **each component**.

## 3. Spanning Forest and Minimum Spanning Forest

A **forest** is an undirected **acyclic** graph; each of its connected components is a tree, where an isolated single vertex is also a tree.

In this lesson, a **spanning forest** of `G` is defined strictly as follows:

- Contains **all vertices of G**.
- Uses **only edges belonging to G**.
- Is acyclic.
- **Within each original connected component of G**, those vertices are connected together by **one tree** of the forest.

The last condition distinguishes a full spanning forest from an **acyclic subgraph that does not yet span completely**. For example, "taking no edges" is an acyclic subgraph, but it is **not** a full spanning forest if `G` has edges connecting vertices that need to be connected.

A **Minimum Spanning Forest (MSF)** is a spanning forest with the minimum total weight. Equivalently:

> Take an independent MST for **each connected component** of `G` and combine the trees.

If `G` is connected, the MSF has only **one tree**, which is the MST. If `G` is disconnected, the MSF has two or more trees; each isolated vertex forms **a single-vertex tree with no edges and weight 0**.

### 3.1. Edge Count Formula

Suppose `G` has `n` vertices and `k` connected components. The `i`-th component has `n_i` vertices. An MST of that component has `n_i−1` edges. Hence every full spanning forest has:

`Σ_i(n_i−1) = Σ_i n_i−k = n−k` edges.

**Fundamental formula:**

`edgesInSpanningForest = n − components`.

This applies even when a component is an isolated vertex (`n_i=1`, having 0 edges). With `n=0` and `k=0` by convention, the formula also yields 0.

### 3.2. Connectivity, Edge Count, and Cycles

On an arbitrary undirected graph, knowing only `m=n−1` is **not enough** to conclude connectivity or that it is a tree without additionally checking acyclicity/connectivity.

For example, `n=4`, with edges forming a triangle among three vertices (3 edges) and the fourth vertex isolated: `m=3=n−1`, yet `G` is **disconnected** and contains a cycle. This is not a tree.

Conversely, if a graph is **acyclic** and has exactly `n−1` edges with `n>=1`, it is connected. If a graph is **connected** and has `n−1` edges, it is acyclic.

### 3.3. MSF Formula from Components

Suppose the components are `C_1,...,C_k`, and `MST(C_i)` is a minimum spanning tree of the induced subgraph on component `i`. Then:

`weight(MSF(G)) = Σ_(i=1..k) weight(MST(C_i))`.

**Proof:** every spanning forest must connect all vertices **within each component**, and there are no edges between different components to trade off weights. Minimizing the sum equals the sum of independent optimization problems.

There is no need to "pad" with artificial huge-weight edges to force the graph to be connected. Adding edges outside `G` changes the problem.

## 4. Example with Isolated Vertex, Negative Edge, and Self-Loop

Consider an undirected graph with 7 vertices `0..6` and edges:

| Edge | Weight | Role |
|---|---:|---|
| 0—1 | 4 | First component |
| 0—2 | 3 | First component |
| 1—2 | 1 | First component |
| 1—3 | 2 | First component |
| 2—3 | 5 | First component |
| 0—3 | 8 | First component |
| 4—5 | −2 | Second component |
| 1—1 | −100 | **Self-loop**, cannot enter the forest |
| 2—1 | 6 | **Parallel edge** between 1 and 2, heavier than edge 1—2 of weight 1 |

Vertex 6 has no edges.

The vertex set partitions into **3 connected components**:

- `{0,1,2,3}`.
- `{4,5}`.
- `{6}`.

There is no path from 0 to 5 or 6; thus **no spanning tree exists for all 7 vertices**.

### 4.1. MSF of the Example

An MSF selects the following edges:

```text
4—5  weight −2
1—2  weight  1
1—3  weight  2
0—2  weight  3
```

Total weight:

`−2 + 1 + 2 + 3 = 4`.

There are exactly `7−3=4` edges and 3 trees:

```text
Tree 1:
0 --(3)-- 2 --(1)-- 1 --(2)-- 3

Tree 2:
4 --(-2)-- 5

Tree 3:
6   (isolated vertex)
```

Tree 1 has sum 6. Tree 2 has sum −2. Tree 3 has sum 0. Thus the MSF of the entire graph has total **4**.

### 4.2. A Very Negative Self-Loop Is Still Not Chosen

The edge `1—1` of weight −100 connects no additional vertices. It forms a cycle of length 1, so it **cannot belong to any spanning tree/spanning forest**, no matter how attractive its weight is.

This is the difference between minimizing total weight **over an arbitrary edge set** and minimizing total weight **of a valid spanning forest**.

### 4.3. Parallel Edges Are Allowed in the Multigraph Model

Two edges between the same pair of vertices 1 and 2 with weights 1 and 6 are **two distinct edges**. Once edge 1—2 of weight 1 is selected, selecting edge 2—1 of weight 6 creates a cycle of length 2 in the multigraph; DSU rejects it because both endpoints are already in the same component.

If both parallel edges have the same lightest weight, they can produce **multiple distinct MSTs** depending on which edge is picked; if a problem considers only vertex pairs without distinguishing edge IDs, solution counting must be defined accordingly.

## 5. Two Core Properties: Cut and Cycle

Why can we select edges in increasing order of weight and still stay optimal? The answer lies in the **cut property** and the **cycle property**.

### 5.1. Cut

A cut partitions the vertex set of a component into two non-empty groups `(S,V\S)`. An edge is said to **cross the cut** if one endpoint is in `S` and the other is in `V\S`.

A **light edge** crossing the cut has the smallest weight among all edges crossing the cut.

**Cut property:** for a connected undirected graph, **a lightest edge crossing a cut always belongs to at least one MST**. If an edge set `A` has already been chosen and the cut **respects `A`** (no edge of `A` crosses the cut), a lightest edge crossing the cut can be **safely** added to `A` while building an MST.

**Caution with tied weights:** saying "every light edge must belong to **every** MST" is false. We can only assert that a light edge is **safe for at least one compatible MST**. If that edge is the **unique lightest** crossing the cut, then it belongs to **every MST**.

### 5.2. Proof by Exchange Argument

Choose an MST `T` that we want to adjust so that it contains the lightest crossing edge `e=(u,v)`.

- If `T` already contains `e`, we are done.
- If `T` does not contain `e`, adding `e` to `T` creates exactly **one cycle**.
- The cycle must contain at least one other edge `f` that also crosses the cut, because going from `u` in `S` to `v` outside `S` and returning must cross the boundary between the groups.
- Since `e` is lightest across the cut: `w(e) <= w(f)`.
- Removing `f` from the cycle and keeping `e` yields a spanning tree `T'` with:

  `weight(T') = weight(T) + w(e) − w(f) <= weight(T)`.

Because `T` is already optimal, `T'` is also optimal, and `T'` contains `e`. That is why `e` can be chosen without losing the ability to complete an MST.

### 5.3. Cycle Property

In any cycle, if an edge `e` is **strictly the heaviest**, `e` **cannot belong to any MST**.

Proof: if an MST `T` contains `e`, removing `e` splits `T` into two parts. The remaining edges of the cycle form a path connecting the endpoints of `e`; on that path there is an edge `f` crossing between the two parts with `w(f)<w(e)`. Replacing `e` with `f` gives a tree with strictly smaller total weight, contradicting optimality.

If multiple edges tie for heaviest, we **cannot** claim each heaviest edge is forbidden in all MSTs. One solution may use one of them and another solution may use another.

### 5.4. Bridges and Unique Cuts

A **bridge** is an edge whose removal increases the number of connected components. For an original component with at least two vertices, every spanning tree of the component **must contain that bridge**: otherwise, the two sides of the bridge have no connecting path.

This holds whether the bridge has a large, small, or negative weight. MST optimization cannot skip a mandatory edge in exchange for a "cheaper" edge across that cut that does not exist.

## 6. Kruskal: Sort Edges and Merge Components

**Kruskal** starts from a forest of `n` single-vertex trees. It examines edges in **non-decreasing order of weight** and selects an edge if it connects **two different components** of the forest being built.

Pseudocode:

```text
Kruskal(G):
    create DSU with n singleton components
    selected = empty
    total = 0

    sort all edges by weight ascending
    for edge (u,v,w) in sorted edges:
        if DSU.find(u) != DSU.find(v):
            DSU.union(u,v)
            selected.add(edge)
            total += w

    components = DSU.componentCount()
    return selected, total, components
```

Because it only adds edges connecting two different sets, it **creates no cycles**. Each added edge reduces the number of DSU components by exactly 1.

After inspecting all edges, DSU accurately represents **the connected components of the original graph**, and the selected forest fully spans each component. Since every selected edge is a lightest edge across an appropriate cut, the forest has minimum weight: an **MSF**.

### 6.1. What Is DSU (Disjoint Set Union)?

DSU, also called Union–Find, manages the groups of vertices already connected in the forest:

- `find(x)`: finds the representative of the group containing `x`.
- `union(a,b)`: if the two representatives differ, merges the groups and returns `true`; if they are in the same group, returns `false`.
- `components`: the current number of groups.

Two classic optimizations:

1. **Path compression:** when finding a representative, update parent pointers along the path directly to the representative so future lookups are faster.
2. **Union by size/rank:** attach the smaller DSU tree under the larger tree to keep depth small.

With both techniques, a sequence of operations has **nearly constant amortized cost**, commonly written `O(α(n))` per operation, where `α` is the extremely slowly growing inverse Ackermann function.

DSU **does not directly store the MST edges**. Therefore code must maintain a list of edges whose `union` succeeded in order to print the result.

### 6.2. Invariant of Kruskal

After inspecting a prefix of the sorted edge list:

- The chosen edges form a **forest**.
- DSU accurately represents connectivity within that forest.
- The chosen edge set **can be extended** to an MST of each original component (safe-edge property).
- Whenever a `union` succeeds, `chosenEdgeCount` increases by 1 and `components` decreases by 1.

At termination, no edge of `G` connects two different DSU components. If one existed, Kruskal would have inspected it and merged the two groups while they were still distinct, a contradiction. Hence the forest spans each original component completely.

### 6.3. Checking Connectivity Directly with Kruskal

Upon completion:

- `components==1` with `n>=1` ⇒ `G` is connected, and the forest is a graph-wide **MST**.
- `components>1` ⇒ `G` is disconnected; there is only an **MSF**, and no graph-wide MST.
- `n==0` ⇒ by this lesson's convention, an empty MSF, `components=0`, `hasSpanningTree=false`.

Additionally:

`selectedEdgeCount = n − components`.

This is a very useful testing invariant. If it fails, the code may have added a cycle-forming edge, forgotten an isolated vertex, or miscounted components.

## 7. Java 17 — Kruskal Returning Both MSF and Connectivity Status

Save as **KruskalMinimumSpanningForestDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class KruskalMinimumSpanningForestDemo {
    record Edge(int u, int v, long weight, int inputIndex) {}

    record Result(long totalWeight, int components,
                  boolean hasSpanningTree, List<Edge> selected) {}

    static final class DSU {
        final int[] parent;
        final int[] size;
        int components;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
            components = n;

            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        int find(int x) {
            if (parent[x] != x) {
                parent[x] = find(parent[x]); // Path compression.
            }
            return parent[x];
        }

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
    }

    static Result solve(int n, Edge[] edges) {
        Objects.requireNonNull(edges, "edges");
        if (n < 0) {
            throw new IllegalArgumentException("Negative n");
        }

        for (Edge e : edges) {
            Objects.requireNonNull(e, "edge");

            if (e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n) {
                throw new IllegalArgumentException("Endpoint out of range");
            }
        }

        Edge[] sorted = edges.clone();
        Arrays.sort(sorted, Comparator
                .comparingLong(Edge::weight)
                .thenComparingInt(Edge::inputIndex));

        DSU dsu = new DSU(n);
        List<Edge> chosen = new ArrayList<>();
        long weight = 0L;

        for (Edge e : sorted) {
            if (dsu.union(e.u(), e.v())) {
                chosen.add(e);
                weight = Math.addExact(weight, e.weight());
            }
        }

        boolean spanningTree = n >= 1 && dsu.components == 1;
        return new Result(weight, dsu.components,
                spanningTree, List.copyOf(chosen));
    }

    static Edge[] example() {
        return new Edge[]{
            new Edge(0, 1, 4, 0),
            new Edge(0, 2, 3, 1),
            new Edge(1, 2, 1, 2),
            new Edge(1, 3, 2, 3),
            new Edge(2, 3, 5, 4),
            new Edge(0, 3, 8, 5),
            new Edge(4, 5, -2, 6),
            new Edge(1, 1, -100, 7), // Loop: union false.
            new Edge(2, 1, 6, 8)     // Heavier parallel edge.
        };
    }

    static String formatEdges(List<Edge> edges) {
        StringJoiner s = new StringJoiner(", ", "[", "]");
        for (Edge e : edges) {
            s.add("(" + e.u() + "-" + e.v() + ":" + e.weight() + ")");
        }
        return s.toString();
    }

    public static void main(String[] args) {
        Result r = solve(7, example());

        System.out.println("Components: " + r.components());
        System.out.println("Has spanning tree: " + r.hasSpanningTree());
        System.out.println("MSF weight: " + r.totalWeight());
        System.out.println("Edges: " + formatEdges(r.selected()));
        System.out.println("Edges count: " + r.selected().size());

        Result singleton = solve(1, new Edge[0]);
        System.out.println("Singleton connected: "
                + singleton.hasSpanningTree());
        System.out.println("Singleton cost: "
                + singleton.totalWeight());

        Result isolated = solve(3, new Edge[0]);
        System.out.println("No-edge components: "
                + isolated.components());

        Edge[] firstComponent = Arrays.copyOf(example(), 6);
        System.out.println("Connected graph MST cost: "
                + solve(4, firstComponent).totalWeight());
    }
}
```

Run with Java 17 or higher:

```bash
javac -encoding UTF-8 KruskalMinimumSpanningForestDemo.java
java KruskalMinimumSpanningForestDemo
```

Stdout:

```text
Components: 3
Has spanning tree: false
MSF weight: 4
Edges: [(4-5:-2), (1-2:1), (1-3:2), (0-2:3)]
Edges count: 4
Singleton connected: true
Singleton cost: 0
No-edge components: 3
Connected graph MST cost: 6
```

### 7.1. Why Is the Negative Self-Loop Ignored?

When inspecting `(1,1,-100)`, `find(1)==find(1)`, so `union(1,1)` returns false. The edge is not added, even though it was sorted to the front because of its negative weight. The forest remains acyclic.

### 7.2. Why Is an Edge Written in Reverse Order Treated as the Same Undirected Type?

For DSU, `union(1,2)` and `union(2,1)` attempt to connect the same two groups. The edge `(2,1,6)` is **another parallel edge** in the input, not a one-way directed edge. Both endpoints are symmetric in the merge operation.

### 7.3. Arithmetic Accuracy

`weight` is a `long`, and `Math.addExact` detects if the sum overflows the `long` range instead of overflowing silently. If a problem allows weights or edge counts whose true sum can exceed `long`, switch to `BigInteger`.

The comparator uses `comparingLong`, never subtraction `(int)(a.weight-b.weight)`, because subtraction can overflow and violate sorting rules.

### 7.4. Kruskal Complexity

Let `V=n`, `E=m`. With an implementation that sorts all edges:

- Initialize DSU: `O(V)`.
- Sort: `O(E log E)` (`E=0` is an empty sort).
- Check/merge edges: `O(E α(V))` amortized; DSU cost can be treated as nearly constant in practice.
- Total: `O(V + E log E + E α(V))`.
- Memory: `O(V+E)` for DSU, the cloned sorted edge array, and the selected list.

For simple graphs with no parallel edges, `E<=V(V−1)/2`, so the sorting part is often written `O(E log V)` when `V` is sufficiently large. The formula `O(E log E)` remains clearer and accurate for multigraphs with many parallel edges.

## 8. Prim: Growing a Tree from a Root Vertex

**Prim** selects the lightest edge **leaving the current set of tree vertices** to a vertex not yet in the tree.

For a connected graph:

1. Pick any root vertex `r`.
2. Mark `r` as in the tree.
3. Among edges with one endpoint in the tree and the other outside the tree, pick the lightest edge.
4. Add the new vertex and connecting edge to the tree.
5. Repeat until all vertices are in the tree.

Each chosen edge is a **lightest edge crossing the cut between the chosen set and the unchosen set**, so it is safe by the cut property.

### 8.1. Prim Is Usually Introduced for Connected MSTs

If you only run Prim from vertex 0 on a **disconnected graph**, the algorithm **only traverses the component containing 0**. It cannot reach other components, and calling the result a graph-wide MST is wrong.

To build an **MSF** with Prim, add an outer loop:

```text
for root = 0 .. n-1:
    if root is unvisited:
        start a new tree from root
        grow the tree with Prim until the heap is empty
```

The outer loop also handles **isolated vertices**: a root with no edges still contributes **a single-vertex tree**, incrementing the component count by 1 without adding edges or weight.

### 8.2. How Prim and Kruskal Differ in State

- **Kruskal:** inspects edges globally in increasing order; DSU maintains multiple trees simultaneously and merges them when safe.
- **Prim:** focuses on growing **one tree** until all reachable vertices are covered; a priority queue maintains candidate edges crossing the tree boundary.
- Both rely on the **cut property** and do not require non-negative weights.
- On graphs where the MST is not unique, the two algorithms may select **different edge sets**, yet both achieve the optimal MST/MSF total weight.

### 8.3. Lazy Priority-Queue Prim

Instead of performing decrease-key on individual vertices, we can push multiple **candidate edges** into a `PriorityQueue`.

When popping an edge:

- If the destination vertex is **already in the current tree**, the edge is stale/adds no new vertex ⇒ skip it.
- If the destination vertex is **not yet in the tree**, select that edge, mark the destination visited, and push outgoing edges from the destination to unvisited vertices.

For an undirected graph, the adjacency list has **two arcs** for each edge `{u,v}`; however, when adding candidate edges from a visited vertex, pushing only toward **unvisited** vertices avoids inserting self-loops into the heap.

## 9. Java 17 — Multi-Component Prim with Isolated Vertices

Save as **PrimMinimumSpanningForestDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.StringJoiner;

public class PrimMinimumSpanningForestDemo {
    record Edge(int u, int v, long weight) {}
    record Arc(int to, long weight, int inputIndex) {}
    record Candidate(int from, int to, long weight, int inputIndex) {}
    record Chosen(int from, int to, long weight) {}

    record Result(long totalWeight, int components,
                  boolean hasSpanningTree, List<Integer> roots,
                  List<Chosen> selected) {}

    static void addCandidates(
            int from, boolean[] visited,
            List<List<Arc>> graph, PriorityQueue<Candidate> heap) {
        for (Arc arc : graph.get(from)) {
            if (!visited[arc.to()]) {
                heap.add(new Candidate(from, arc.to(),
                        arc.weight(), arc.inputIndex()));
            }
        }
    }

    static Result solve(int n, Edge[] edges) {
        Objects.requireNonNull(edges, "edges");
        if (n < 0) {
            throw new IllegalArgumentException("Negative n");
        }

        List<List<Arc>> graph = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            graph.add(new ArrayList<>());
        }

        for (int i = 0; i < edges.length; i++) {
            Edge e = Objects.requireNonNull(edges[i], "edge");

            if (e.u() < 0 || e.u() >= n
                    || e.v() < 0 || e.v() >= n) {
                throw new IllegalArgumentException("Invalid endpoint");
            }

            // A self-loop cannot connect a new vertex.
            if (e.u() == e.v()) {
                continue;
            }

            // Undirected graph: add both directions.
            graph.get(e.u()).add(new Arc(e.v(), e.weight(), i));
            graph.get(e.v()).add(new Arc(e.u(), e.weight(), i));
        }

        PriorityQueue<Candidate> heap = new PriorityQueue<>(
                Comparator.comparingLong(Candidate::weight)
                        .thenComparingInt(Candidate::to)
                        .thenComparingInt(Candidate::from)
                        .thenComparingInt(Candidate::inputIndex));

        boolean[] visited = new boolean[n];
        List<Integer> roots = new ArrayList<>();
        List<Chosen> chosen = new ArrayList<>();
        long totalWeight = 0L;

        for (int root = 0; root < n; root++) {
            if (visited[root]) {
                continue;
            }

            roots.add(root);
            visited[root] = true;
            addCandidates(root, visited, graph, heap);

            // Heap becomes empty once the root's component is exhausted.
            while (!heap.isEmpty()) {
                Candidate candidate = heap.remove();
                int to = candidate.to();

                if (visited[to]) {
                    continue;
                }

                visited[to] = true;
                chosen.add(new Chosen(
                        candidate.from(), to, candidate.weight()));
                totalWeight = Math.addExact(
                        totalWeight, candidate.weight());

                addCandidates(to, visited, graph, heap);
            }
        }

        int components = roots.size();
        boolean spanningTree = n >= 1 && components == 1;

        return new Result(totalWeight, components,
                spanningTree, List.copyOf(roots), List.copyOf(chosen));
    }

    static Edge[] example() {
        return new Edge[]{
            new Edge(0, 1, 4),
            new Edge(0, 2, 3),
            new Edge(1, 2, 1),
            new Edge(1, 3, 2),
            new Edge(2, 3, 5),
            new Edge(0, 3, 8),
            new Edge(4, 5, -2),
            new Edge(1, 1, -100),
            new Edge(2, 1, 6)
        };
    }

    static String show(List<Chosen> chosen) {
        StringJoiner s = new StringJoiner(", ", "[", "]");
        for (Chosen e : chosen) {
            s.add("(" + e.from() + "-" + e.to()
                    + ":" + e.weight() + ")");
        }
        return s.toString();
    }

    public static void main(String[] args) {
        Result r = solve(7, example());

        System.out.println("Prim component roots: " + r.roots());
        System.out.println("Prim components: " + r.components());
        System.out.println("Prim MSF weight: " + r.totalWeight());
        System.out.println("Prim edges: " + show(r.selected()));
        System.out.println("Has spanning tree: "
                + r.hasSpanningTree());

        Edge[] oneComponent = Arrays.copyOf(example(), 6);
        System.out.println("Connected n=4 MST weight: "
                + solve(4, oneComponent).totalWeight());
        System.out.println("No-edge roots: "
                + solve(3, new Edge[0]).roots());
    }
}
```

Run:

```bash
javac -encoding UTF-8 PrimMinimumSpanningForestDemo.java
java PrimMinimumSpanningForestDemo
```

Stdout:

```text
Prim component roots: [0, 4, 6]
Prim components: 3
Prim MSF weight: 4
Prim edges: [(0-2:3), (2-1:1), (1-3:2), (4-5:-2)]
Has spanning tree: false
Connected n=4 MST weight: 6
No-edge roots: [0, 1, 2]
```

### 9.1. Explaining Prim's Edge Order

Starting at root 0:

1. Among edges leaving 0, the lightest is `0—2` of weight 3.
2. Once `{0,2}` is in the tree, the lightest edge crossing the cut is `2—1` of weight 1.
3. Once `{0,1,2}` is in the tree, the lightest edge to connect 3 is `1—3` of weight 2.
4. The heap empties; the first tree has weight 6.
5. The next unvisited root is 4, selecting `4—5` of weight −2.
6. The final root is 6, with no edges, forming a single-vertex tree.

Thus there are 3 component roots, 4 selected edges, and total cost 4.

Kruskal may pick the same **undirected edges** but in globally increasing order of weight, so its output list order differs from Prim's. Do not compare two lists by string order and conclude an algorithm is wrong.

### 9.2. Complexity of Lazy Prim

When using an adjacency list and an edge heap:

- Building the adjacency list: `O(V+E)` time and memory.
- Each undirected edge has two arcs in the adjacency list; with the rule of only enqueueing edges toward unvisited vertices, each edge is pushed into the heap at most once when its first endpoint becomes visited, excluding skipped self-loops.
- There can be `O(E)` entries in the heap ⇒ heap operations cost `O(log(E+1))`.
- Total time: `O(V+E log(E+1))`.
- Memory: `O(V+E)` for adjacency lists, `visited`, heap, and selected edges.

For **simple graphs**, since `E<=V²`, this is commonly written as `O(E log V)` (plus `V` initialization). For multigraphs with many parallel edges, keep `log E` explicit.

A Prim variant using a `minEdge[v]` array and a decrease-key heap has a different analysis. Regardless of variant, **never assume heap operations are constant time**.

## 10. Verification by Brute Force on Small Graphs

Both Kruskal and Prim rely on the cut property. When testing code, also use an **independent oracle**: brute-forcing all small edge subsets.

With `n` vertices, `m` edges, and `k` original connected components:

1. Compute `k` from **all original edges**.
2. Every full spanning forest must have exactly `n−k` edges.
3. Iterate over edge subsets of size exactly `n−k`.
4. For each subset, use an independent DSU to verify **acyclicity**.
5. If acyclic and the resulting component count equals `k`, the subset is a valid spanning forest.
6. Compute its total weight; track the minimum sum and count how many spanning forests achieve that sum.

This approach is **exponential in `m`**, used only as an oracle for **very small** graphs; it does not replace Kruskal/Prim for real inputs.

### 10.1. Why Are `n−k` Edges and Acyclicity Sufficient?

If we pick edges from `G` and the chosen set is acyclic, the number of components of the chosen set is:

`n−selectedEdgeCount`.

If the edge count is `n−k`, the chosen forest has exactly `k` components. Since all chosen edges belong to `G`, **a forest component cannot contain vertices from two different components of `G`**. If the forest has exactly `k` components — matching the original component count — then every original component has been fully connected into **one tree**.

Hence a full spanning forest can be checked by `acyclic && selectedEdgeCount==n−k`, together with the constraint that chosen edges belong to `G`. The code still checks the final component count for clarity.

### 10.2. Equal-Weight Edges and Multiple MSTs

Consider a four-vertex graph:

```text
0—1 : 1
1—2 : 1
0—2 : 1
1—3 : 2
2—3 : 2
```

In the triangle among `0,1,2`, we must choose **two of the three** weight-1 edges: 3 ways.

To connect vertex 3, choose one of the two weight-2 edges `1—3` or `2—3`: 2 ways.

There are exactly:

`3×2 = 6 MSTs`,

each with total weight:

`1+1+2=4`.

**Conclusion:** an algorithm that returns just one of those 6 solutions is still correct if the problem only asks for one MST. Counting MSTs requires an additional algorithm, and is not simply "counting ties during sorting."

## 11. Java 17 — Small Oracle and Counting Minimum Spanning Forests

Save as **MinimumSpanningForestBruteOracleDemo.java**:

```java
import java.util.Objects;

public class MinimumSpanningForestBruteOracleDemo {
    record Edge(int u, int v, long weight) {}

    record Analysis(int components, long minimumWeight,
                    long minimumForests, long validForests) {}

    static final class DSU {
        int[] parent;
        int[] size;
        int components;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
            components = n;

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

        boolean union(int a, int b) {
            int x = find(a);
            int y = find(b);
            if (x == y) {
                return false;
            }
            if (size[x] < size[y]) {
                int tmp = x;
                x = y;
                y = tmp;
            }
            parent[y] = x;
            size[x] += size[y];
            components--;
            return true;
        }
    }

    static Analysis bruteForce(int n, Edge[] edges) {
        Objects.requireNonNull(edges, "edges");

        if (n < 0 || edges.length > 20) {
            throw new IllegalArgumentException(
                    "Small graphs only: n>=0, m<=20");
        }

        DSU original = new DSU(n);
        for (Edge edge : edges) {
            Objects.requireNonNull(edge, "edge");

            if (edge.u() < 0 || edge.u() >= n
                    || edge.v() < 0 || edge.v() >= n) {
                throw new IllegalArgumentException("Invalid endpoint");
            }
            original.union(edge.u(), edge.v());
        }

        int originalComponents = original.components;
        int neededEdges = n - originalComponents;

        boolean found = false;
        long best = 0L;
        long optimalCount = 0L;
        long validCount = 0L;

        long limits = 1L << edges.length;
        for (long mask = 0; mask < limits; mask++) {
            if (Long.bitCount(mask) != neededEdges) {
                continue;
            }

            DSU selected = new DSU(n);
            boolean acyclic = true;
            long total = 0L;

            for (int i = 0; i < edges.length; i++) {
                if ((mask & (1L << i)) == 0L) {
                    continue;
                }

                Edge edge = edges[i];
                if (!selected.union(edge.u(), edge.v())) {
                    acyclic = false;
                    break;
                }
                total = Math.addExact(total, edge.weight());
            }

            if (!acyclic || selected.components != originalComponents) {
                continue;
            }

            validCount++;
            if (!found || total < best) {
                found = true;
                best = total;
                optimalCount = 1L;
            } else if (total == best) {
                optimalCount++;
            }
        }

        if (!found) {
            throw new IllegalStateException(
                    "Every finite graph has a spanning forest");
        }

        return new Analysis(originalComponents, best,
                optimalCount, validCount);
    }

    public static void main(String[] args) {
        Edge[] tied = {
            new Edge(0, 1, 1),
            new Edge(1, 2, 1),
            new Edge(0, 2, 1),
            new Edge(1, 3, 2),
            new Edge(2, 3, 2)
        };
        Analysis a = bruteForce(4, tied);
        System.out.println("Equal-weight graph: components="
                + a.components() + ", optimum=" + a.minimumWeight()
                + ", min forests=" + a.minimumForests());
        System.out.println("Valid spanning trees: "
                + a.validForests());

        Edge[] stillUnique = {
            new Edge(0, 1, 1),
            new Edge(1, 2, 1),
            new Edge(0, 2, 2)
        };
        System.out.println("Repeated 1s do not force non-uniqueness: "
                + bruteForce(3, stillUnique).minimumForests());

        Edge[] disconnected = {
            new Edge(0, 1, -3),
            new Edge(2, 3, 4)
        };
        Analysis b = bruteForce(4, disconnected);
        System.out.println("Disconnected: components=" + b.components()
                + ", optimum=" + b.minimumWeight()
                + ", min forests=" + b.minimumForests());

        Analysis single = bruteForce(1, new Edge[0]);
        System.out.println("Singleton: components="
                + single.components() + ", optimum="
                + single.minimumWeight() + ", min forests="
                + single.minimumForests());
    }
}
```

Run:

```bash
javac -encoding UTF-8 MinimumSpanningForestBruteOracleDemo.java
java MinimumSpanningForestBruteOracleDemo
```

Stdout:

```text
Equal-weight graph: components=1, optimum=4, min forests=6
Valid spanning trees: 8
Repeated 1s do not force non-uniqueness: 1
Disconnected: components=2, optimum=1, min forests=1
Singleton: components=1, optimum=0, min forests=1
```

### 11.1. Why Is the Total Number of Valid Spanning Trees 8?

In the 4-vertex, 5-edge graph of the `tied` example, we must pick **3 edges** to form a tree. There are `C(5,3)=10` three-edge combinations.

- Picking all three edges of triangle `0–1–2` creates a cycle and leaves vertex 3 disconnected ⇒ invalid.
- Picking the three edges `0—1`, `1—3`, `2—3` is valid, but its total exceeds the optimum.
- In total there are **8 valid spanning trees**; of these, **6 trees** have sum 4.

The code does not deduce via a fixed formula: it genuinely tests every mask, discarding sets that contain cycles or fail to span all components.

### 11.2. Counting Pitfalls with Parallel Edges

If a multigraph has two parallel edges with the same endpoints and the same weight, the program treats them as **two distinct edge choices** because they sit at different input indices. If a problem defines "two MSTs selecting the same vertex pairs are considered one," the counting must be normalized to match that semantics.

### 11.3. Oracle Complexity

With `m` edges, there are `2^m` masks, and each mask checks at most `m` edges (DSU). A straightforward upper bound:

- Time: `O(2^m·(m α(n)+n))` since a fresh DSU is built for each mask.
- Auxiliary memory: `O(n+m)` beyond the input when keeping only the optimum and count; each mask is processed sequentially.

The `m<=20` limit only prevents **accidentally running brute force on large graphs**. It is not a mathematical limit on MSF existence.

## 12. Why Do Kruskal and Prim Find the Same Weight?

Both algorithms rely on the same safe-edge principle while traversing differently:

- Kruskal chooses the **globally** lightest edge among unexamined edges, provided it connects two different DSU groups.
- Prim chooses the lightest edge **crossing the cut of a growing tree**.

Every selected edge can be proven to belong to an MST compatible with prior choices. After adding `n−k` edges, the selected set is an MSF, so both achieve the arithmetically unique optimal total weight.

If all edge weights are distinct and the MST is unique, both algorithms must pick **the exact same edge set** (though in different orders). If multiple MSTs tie for optimal, the edge sets may differ.

### 12.1. Do Negative Edge Weights Break the Rules?

**No.** The cut property, cycle property, Kruskal, and Prim all depend only on comparing **weights** and tree structure, without assuming non-negative weights.

For example, edge `4—5` of weight −2 is the only edge connecting the two vertices in component `{4,5}`. It must appear in the MSF. Adding negative weights to get total 4 is completely valid.

**Distinction from Dijkstra:** Dijkstra's shortest-path algorithm requires **non-negative** weights to finalize vertices; MST requires no such assumption.

### 12.2. Can We Pick a Forest with Negative Total Weight Without Full Spanning?

Suppose we pick only a few negative edges and drop all positive edges. The selected set might have a smaller sum than an MSF, yet if it **fails to fully connect each original component**, it is **not a full spanning forest** and cannot be compared.

Optimization must satisfy **all structural constraints**, not merely minimize a sum expression.

## 13. An MST Is Not a Shortest-Path Tree

These are two distinct objectives that are often confused:

- **MST:** minimizes the **total weight of all edges in the tree**, with no fixed source.
- **Shortest Path Tree — SPT:** given a source `s`, the tree path from `s` to each vertex must equal the **shortest-path distance in G**.

Example 4-vertex graph:

```text
0—1:2, 0—2:2, 0—3:2
1—2:1, 2—3:1
```

If shortest paths from source 0 are needed:

- Shortest path from 0 to 1 has length 2.
- Shortest path from 0 to 2 has length 2.
- Shortest path from 0 to 3 has length 2.

A natural SPT takes the three star edges `0—1`, `0—2`, `0—3`, total weight **6**.

An MST, however, can choose:

`1—2 (1), 2—3 (1), 0—1 (2)`,

with total weight **4**. Yet the path from 0 to vertex 3 in the MST has length `2+1+1=4`, longer than the direct edge `0—3` of length 2.

Thus an MST **does not** guarantee shortest paths from a source to every vertex. Conversely, an SPT does not guarantee the minimum total tree edge weight.

Do not use Prim/Kruskal to solve **shortest-path** problems just because both prioritize by weight. Dijkstra selects vertices by **accumulated distance from the source**; Prim selects edges by **weight crossing a cut**.

## 14. When Is an MST Unique?

### 14.1. Pairwise Distinct Weights ⇒ Unique MST

If **all edges have distinct weights**, the MST of a connected graph is unique. Intuition: at every cut, the lightest edge is unique, so safe-edge choices are structurally forced.

Proof by contradiction: suppose there are two distinct MSTs `T` and `T'`. Pick the lightest edge `e` in the symmetric difference of the two edge sets; without loss of generality `e` belongs to `T` but not `T'`. Adding `e` to `T'` creates a cycle; on that cycle there is an edge `f` in `T'` that is not in `T`. Since `e` was chosen as the lightest in the symmetric difference and all weights are distinct, `w(e)<w(f)`. Replacing `f` with `e` makes `T'` lighter, a contradiction.

### 14.2. Duplicate Weights Do Not Imply Multiple MSTs

Consider a triangle:

```text
0—1:1
1—2:1
0—2:2
```

Both weight-1 edges must be picked for optimality; the unique MST has total 2, even though there are **two equal-weight edges**.

Therefore:

- **All distinct edge weights:** a **sufficient** condition to guarantee uniqueness.
- **Equal edge weights exist:** not enough by itself to conclude uniqueness or non-uniqueness.

### 14.3. A Criterion for Checking a Chosen MST

Suppose `T` is an MST of a connected undirected graph. For every edge `e=(u,v)` **not in `T`** and not a self-loop, there is a unique path between `u` and `v` in `T`.

Let `maxWeightOnTreePath(u,v)` be the maximum edge weight along that path.

- Since `T` is an MST, we must have `w(e) >= maxWeightOnTreePath(u,v)`.
- If there exists a non-tree edge with `w(e) == maxWeightOnTreePath(u,v)`, we can swap `e` with a heaviest edge on the path to form **another MST** with the same total.
- If **every** non-tree edge satisfies `w(e) > maxWeightOnTreePath(u,v)`, then `T` is the **unique** MST.

For disconnected graphs, apply the criterion to each component tree of the MSF. Self-loops do not produce alternative trees. Parallel edges are considered as distinct edges with their own IDs if solution definitions distinguish edges.

This criterion is very useful for **verifying** a solution or classifying uniqueness, though it requires data structures for max-edge-on-path queries such as DFS for small inputs, or binary lifting/LCA for many queries on large trees.

## 15. Connectivity, MSF, and Other Problem Variations

### 15.1. Problem Asks for "MST" When Input May Be Disconnected

Check the output contract:

- Return "**IMPOSSIBLE**" or `-1` if no graph-wide spanning tree exists.
- Return the minimum spanning forest and tree count.
- Return the minimum total weight possible to connect as many vertices as are reachable by existing edges.

Do not silently change this requirement by allowing edges outside `G` to be added, unless the problem defines extra connection costs or all-pairs edges.

In the three Java programs, the result always provides the **MSF**; the `hasSpanningTree` field indicates whether that result can be called an MST for the **entire** graph `G`.

### 15.2. Problem Only Asks to Check Connectivity

There is no need to compute an MSF if weights are not needed. Run BFS/DFS from one vertex or use DSU to union all edges and check `components==1` for `n>=1`. For undirected graphs, `O(V+E)` time suffices to check connectivity via BFS/DFS.

Kruskal must sort edges because it also **optimizes weight**; sorting is unnecessary if only connectivity is asked.

### 15.3. Problem Asks for the Minimum Number of Edges to Connect a Network

If **new edges may be added between components**, a graph with `k` components needs at least `k−1` new edges to become connected (for `n>=1`), provided suitable connecting edges can be added.

However, **which `k−1` new edges to choose, what they cost, and whether all component pairs are allowed** are additional constraints. The `k−1` formula describes only the **structural minimum count**, not the MST cost on the existing graph.

### 15.4. Maximum Spanning Tree

If the goal is to **maximize** total weight, change Kruskal's edge order to **descending**, or have Prim pick the heaviest edge crossing the cut.

That gives a **maximum spanning tree/forest**, not an MST. Do not confuse "minimum" and "maximum" when changing the comparator. Connectivity remains the condition for a graph-wide spanning tree to exist.

### 15.5. Directed Graphs

The undirected spanning tree concept in this lesson **does not apply directly** to directed graphs. The corresponding problem may be a **minimum directed spanning arborescence** with a root, where every vertex is reachable via directed paths and in-degree constraints apply.

The Kruskal/Prim algorithms presented here are **for undirected graphs**. Simply stripping edge directions and running Kruskal **changes the model** and does not solve the original arborescence problem.

## 16. Verifying a Selected Spanning Forest

An edge set reported as an MSF must pass **two verification layers**:

**Structural layer:**

1. Every selected edge exists in the input (in multigraphs, match edge IDs).
2. All endpoints lie within the valid vertex set.
3. All vertices are included in the forest, including isolated vertices.
4. No cycles, self-loops, or 2-edge parallel cycles are present.
5. Edge count equals `n−k`, where `k` is the component count of original `G`.
6. Forest component count equals `k`, connecting each component of `G` properly.

**Optimality layer:**

1. Total weight is computed accurately without overflow.
2. For small inputs, cross-check against brute force.
3. For large inputs, cross-check independent Kruskal and Prim implementations.
4. Verify no non-tree edge can replace a strictly heavier edge on its tree path; if one exists, the tree is not optimal.
5. If uniqueness is required, check whether any non-tree edge can swap at equal weight.

The structural layer alone is **not sufficient** to conclude optimality: any spanning tree is acyclic and has `n−1` edges, yet may be heavier than an MST.

### 16.1. Checking `totalWeight` with Negative Edges

A negative total does not mean the algorithm failed. If the graph has negative edges, the MSF total can be negative; all comparisons must use proper signed sums.

In the 7-vertex example, the first tree weighs 6, the second −2, and the third 0 ⇒ `totalWeight=4`.

### 16.2. Graph with Multiple Components and Redundant Edges

When inspecting an edge connecting two vertices **already in the same DSU group**, that edge forms a cycle and must be rejected. This holds whether the edge is negative, positive, or tied in weight with a chosen edge.

Conversely, when an edge connects **two different components**, selecting it may be necessary to span the original component; if it is a lightest edge across an appropriate cut, Kruskal has a safe basis to select it.

## 17. Comparing Kruskal, Prim, and BFS/DFS

| Criterion | BFS/DFS | Kruskal | Prim |
|---|---|---|---|
| Main problem | Connectivity, DFS/BFS trees, traversal | Weight-optimal MST/MSF | Weight-optimal MST/MSF |
| Considers weights? | No, for connectivity checks | Yes, sorts ascending | Yes, picks min across cut |
| Primary structures | Queue/stack, visited | DSU + sorted edge list | Adjacency + visited + min-heap |
| Disconnected graphs | Produces forest if run from all sources | Naturally produces MSF | Must restart per component |
| Isolated vertices | Single-vertex component | DSU retains component | New root adds no edges |
| Negative weights | Does not affect connectivity | Supported | Supported |
| Minimum total output? | **Not guaranteed** | Yes | Yes |
| Typical cost | `O(V+E)` | `O(V+E log E+Eα(V))` | `O(V+E log(E+1))` lazy |

**A DFS/BFS tree** of a connected graph is a **spanning tree**, but generally **not** an MST when edge weights differ. BFS minimizes **edge count along paths from the source**, not total tree weight.

### 17.1. Choosing Kruskal or Prim?

- If the input is an **edge list**, disconnected graphs must be handled, and straightforward code is preferred, **Kruskal + DSU** is usually easy.
- If the input is an **adjacency list** or the graph is dense, **Prim** may fit well; consider heap/array variants and edge costs.
- If the graph is disconnected and an MSF is needed, **Kruskal** handles it automatically, whereas **Prim** needs an outer restart loop.
- If only connectivity is needed, BFS/DFS/DSU **needs no sorting**.

Neither algorithm is unconditionally faster on every graph, as data structures, edge density, sorting cost, and heap overhead differ.

## 18. Common Pitfalls

### Pitfall 1 — Reporting an MST When the Graph Is Disconnected

If there are `k>1` components, no graph-wide spanning tree exists. A multi-tree output of Kruskal/Prim is an **MSF**, not an MST.

### Pitfall 2 — Dropping Isolated Vertices from V

If input has `n=7` but edges appear only on vertices `0..5`, vertex 6 must still be counted. The component count is 3 rather than 2. The MSF includes the tree `{6}`.

### Pitfall 3 — Confusing Edge Count with Connectivity

Knowing only `m=n−1` does not guarantee a tree. There may be a cycle in one component and an isolated vertex in another.

### Pitfall 4 — Selecting Every Negative-Weight Edge

A negative self-loop or a negative edge between two vertices already in the same component creates a cycle; it must not enter the spanning forest. The goal is the **minimum sum among valid spanning forests**, not the sum of negative edges.

### Pitfall 5 — Omitting Cycle Checks in Kruskal

Picking edges in increasing order without DSU can create cycles, yield more than `n−k` edges, and fail to produce a forest.

### Pitfall 6 — Running Prim from One Root Only and Calling It an MSF

If the graph is disconnected, an empty heap only proves **the current component** is finished. You must restart from every unvisited root to return the graph-wide MSF.

### Pitfall 7 — Unnecessarily Forbidding Negative Weights

Kruskal/Prim support negative edges. Do not copy Dijkstra's `w>=0` assumption to MST unless the problem states it.

### Pitfall 8 — Subtracting Two Weights in a Comparator

Returning `(int)(a.weight-b.weight)` can overflow and corrupt sorting. Use `Long.compare` or `Comparator.comparingLong`.

### Pitfall 9 — Using `int` for Large Sums

The sum of many edges can exceed `int` even when individual weights fit in `int`. Use `long` with overflow checks; for larger inputs use `BigInteger`.

### Pitfall 10 — Failing to Handle Self-Loops

A self-loop helps connect no new vertices, yet may have a tiny negative weight. DSU `find(u)==find(v)` rejects it automatically; Prim should skip loops when building adjacency lists or examining candidates.

### Pitfall 11 — Unconditionally Treating Parallel Edges as One

In a multigraph, parallel edges with distinct IDs or weights are **separate choices**. Accidentally dropping one can increase the MST sum or miscount MSTs.

### Pitfall 12 — Using DSU After Only Partially Scanning Edges to Check Connectivity

The DSU of **chosen** edges may not reflect the component count of **original `G`** before scanning all input. To determine connectivity of `G`, process all original edges or run BFS/DFS on `G`.

### Pitfall 13 — Confusing Any Acyclic Forest with a Full Spanning Forest

Selecting no edges is certainly acyclic, yet usually **fails** to connect vertices belonging to the same original component. We need `n−k` edges spanning each component properly.

### Pitfall 14 — Expecting Identical MST Edge Lists When Ties Exist

Equal-weight edges can produce multiple MSTs. Kruskal and Prim may print different edge sets while achieving the **same optimal sum**.

### Pitfall 15 — Concluding Multiple MSTs Solely Because Duplicate Weights Exist

Distinct weights are a **sufficient** condition for uniqueness, not a necessary one. Triangle `1,1,2` still has a unique MST.

### Pitfall 16 — Using an MST to Answer Shortest-Path Queries

An MST minimizes total edge weight in the tree. A path from a source in the MST can be longer than the shortest path in the original graph.

### Pitfall 17 — Applying Undirected Kruskal/Prim to Directed Graphs

Both algorithms here rely on undirected structure. Minimum directed arborescence requires a different algorithm.

### Pitfall 18 — Not Tracking Component Count After Unions

Without maintaining `components` or computing `n−selectedCount`, it is hard to verify full spanning, especially on disconnected inputs.

### Pitfall 19 — Forgetting to Mark Prim's `visited` Before Pushing New Edges

A vertex added to the tree must be marked visited as soon as the edge into it is selected. Delaying this can allow multiple edges into the same vertex and create a cycle.

### Pitfall 20 — Not Skipping Stale Heap Entries in Prim

The heap may hold edges to an already-visited vertex; skip them when popped. Never add stale entry weights to the total.

### Pitfall 21 — Not Creating Bidirectional Adjacency Lists

In an undirected graph, adding only `u→v` without `v→u` can prevent Prim from seeing the edge when expanding from the opposite side.

### Pitfall 22 — Miscounting Components When `n=0` or `n=1`

A single-vertex graph has **one component** and an empty MST of weight 0. A 0-vertex graph follows **the problem convention**, rather than blindly asserting `components==1`.

### Pitfall 23 — Confusing Minimum and Maximum

Ascending Kruskal yields **minimum**; descending yields **maximum**. A reversed comparator flips the problem.

### Pitfall 24 — Assuming Input-Order-Dependent Output Is Always Fixed

When multiple edges share the same weight, inspection order decides which MST is chosen. For deterministic tests, break ties by original edge index or an explicit rule.

## 19. Mandatory Test Cases for MST and MSF

| Graph | Expected behavior to verify |
|---|---|
| One vertex, no edges | Connected, 0-edge MST, total 0 |
| Three vertices, no edges | 3 components, 0-edge MSF, **no graph-wide MST** |
| Two vertices, one edge weight −3 | Connected, MST includes negative edge, total −3 |
| Three vertices forming triangle 1,2,3 | MST picks 1 and 2, total 3 |
| Triangle 1,1,1 | 3 distinct MSTs, all with total 2 |
| Triangle 1,1,2 | Unique MST, total 2 |
| 7-vertex example from Section 4 | 3 components, 4 MSF edges, total 4 |
| Self-loop −100 | Never selected into the forest |
| Two parallel edges weights 1 and 6 | Edge 6 rejected once 1 connects the two vertices |
| Very heavy bridge edge | Bridge still mandatory in every spanning tree of the component |
| Connected graph with all distinct weights | Unique MST |
| Graph with multiple MSTs | Kruskal/Prim may return different edge lists with equal cost |
| `n=0` | By convention: empty MSF, 0 components, no spanning tree |
| `n=2` with edge `0—1=0` | MST total 0 despite a real edge |
| Graph with two components and all positive edges | Must still connect each component fully; cannot drop "expensive" mandatory edges |

### 19.1. Cross-Checking on Small Graphs

A reliable evaluation workflow:

1. Generate a small undirected graph, possibly disconnected.
2. Keep full `n`, including vertices with no edges.
3. Compute original component count using DSU/BFS over **all edges**.
4. Run Kruskal to obtain MSF and total.
5. Run Prim with restart loop to obtain MSF and total.
6. Run brute force when `m` is small to obtain an independent optimal MSF.
7. Compare: all three totals match, tree count equals original component count, selected edge count equals `n−k`.
8. Verify every chosen edge belongs to the input and no cycles exist.
9. When multiple MSTs exist, **do not** require identical edge lists.
10. Test negative weights, zero weights, duplicates, self-loops, and parallel edges.

### 19.2. A Simple Structural Oracle

Given a list of edges chosen by the algorithm:

```text
checkForest(n, allEdges, chosen):
    originalComponents = DSU union allEdges
    selectedComponents = DSU union chosen
    if any union(chosenEdge) returns false:
        FAIL (cycle)
    if selectedComponents != originalComponents:
        FAIL (not fully spanning)
    if chosen.size() != n-originalComponents:
        FAIL
    if any chosenEdge is not in allEdges:
        FAIL
    if sum(chosen.weight) != reportedCost:
        FAIL
    PASS structurally
```

This checks structure only. To verify **minimum**, you still need an independent optimum comparison or cut/cycle property proof.

## 20. Self-Study Exercises with Answers

### Exercise 1 — Existence Condition

An undirected graph has 8 vertices and 2 connected components. Does a spanning tree exist for the entire graph?

**Answer:** No. A graph-wide spanning tree exists if and only if the graph is connected; two components have no connecting edges.

### Exercise 2 — Edge Count of an MSF

A graph has `n=10`, `k=4` components. How many edges does a full spanning forest have?

**Answer:** `n−k=10−4=6`.

### Exercise 3 — Isolated Vertex

A graph has 4 vertices connected into one component and 1 isolated vertex. With 5 vertices total, how many trees are in the MSF?

**Answer:** 2 trees: one on the 4 vertices and one single-vertex tree for the isolated vertex.

### Exercise 4 — Single-Vertex Tree

Does the graph `V={0}`, `E=∅` have an MST, and what is its weight?

**Answer:** Yes, an empty-edge tree on one vertex, total 0.

### Exercise 5 — Negative Edge

A two-vertex graph on 0 and 1 has an edge of weight −7. What is the MST total?

**Answer:** −7. The edge is the sole bridge connecting the two vertices and must be chosen.

### Exercise 6 — Negative Self-Loop

A graph has an edge `2—2` of weight −1000. Can it belong to a spanning forest?

**Answer:** No, because it is a cycle by itself and connects no additional vertices.

### Exercise 7 — Triangle

What is the MST total of a triangle with edge weights 2, 5, 7?

**Answer:** Choose the two lightest edges 2 and 5, total 7.

### Exercise 8 — Edge Count

A connected graph has 15 vertices. How many edges does every spanning tree have?

**Answer:** `15−1=14`.

### Exercise 9 — Multi-Component MSF

Three components have MST totals 8, −3, and 0 respectively. What is the MSF total?

**Answer:** `8−3+0=5`.

### Exercise 10 — Kruskal and DSU

If an edge connects `u` and `v` where `find(u)==find(v)`, does Kruskal select that edge?

**Answer:** No. Selecting it creates a cycle in the current forest.

### Exercise 11 — Disconnected Prim

Prim starts at vertex 0 and the heap empties, yet unvisited vertices remain. Can we conclude the graph-wide MSF is complete?

**Answer:** No. You must restart from an unvisited vertex and continue until every vertex is processed.

### Exercise 12 — Unique MST

All edges have distinct weights. Is the MST guaranteed to be unique?

**Answer:** Yes, for a connected undirected graph. If disconnected, each component has a unique MST, so the MSF is also unique in edge set.

### Exercise 13 — Equal Weights

Some edges have equal weights. Are there guaranteed to be multiple MSTs?

**Answer:** No. A triangle with weights 1, 1, 2 has a unique MST.

### Exercise 14 — Cut Property

A cut has three crossing edges with weights 2, 4, 9; can the weight-2 edge be safely selected?

**Answer:** Yes, it is the lightest crossing edge. If the cut respects the already-chosen forest, adding that edge is a safe MST step.

### Exercise 15 — Unique Lightest Edge

If `e` is the **unique** lightest edge crossing a cut, does `e` lie in every MST?

**Answer:** Yes. If any MST omitted `e`, an exchange would strictly reduce the total, contradicting optimality.

### Exercise 16 — Cycle Property

A cycle has edge weights 1, 3, 8, 5. Can the unique weight-8 edge belong to an MST?

**Answer:** No. It is the strictly heaviest edge on the cycle and could be replaced by a lighter edge to reduce the total.

### Exercise 17 — Bridge

A bridge edge has a very large weight. Can an MST omit that bridge because it is too expensive?

**Answer:** No; removing it disconnects the component, so every spanning tree must contain the bridge.

### Exercise 18 — MST vs SPT

A graph has edges `0—1`, `0—2`, `0—3` each of weight 2, and `1—2`, `2—3` of weight 1. What are the costs of the MST and the shortest-path tree rooted at 0?

**Answer:** MST total 4; star-shaped SPT from 0 total 6. The two problems optimize different criteria.

### Exercise 19 — Kruskal Result on the Example

For the 7-vertex graph in Section 4, how many edges and trees does Kruskal select, and what is the total weight?

**Answer:** 4 edges, 3 trees, total 4.

### Exercise 20 — Co-Optimal MST Solutions

A four-vertex graph consists of a triangle with three weight-1 edges and two weight-2 edges connecting the fourth vertex. How many MSTs exist?

**Answer:** `3×2=6`, each with total 4.

### Exercise 21 — Checking Connectivity via Edge Count

A graph has 4 vertices and 3 edges, consisting of a triangle and an isolated vertex. Does it have a spanning tree?

**Answer:** No. Even though `m=n−1`, the graph is disconnected and contains a cycle.

### Exercise 22 — Graph Type

A one-way road network allows travel from `u` to `v` but not back. Can Kruskal/Prim be used unmodified for a directed arborescence?

**Answer:** No. You must use a suitable directed spanning-tree model/algorithm, or the problem must clarify that undirected connectivity is intended.

## 21. Pre-Submission Checklist for MST/MSF Solutions

1. **Is the graph undirected?** If directed, a different problem definition applies.
2. **Does the problem ask for a graph-wide MST or a per-component MSF?**
3. **Is `G` guaranteed connected?** If not, is `components>1` handled per the contract?
4. **Can `n` be 0 or 1?** Is the output convention clear?
5. **Are all vertices, including isolated ones, counted in `n` and DSU/visited?**
6. **Can edges be negative/0/parallel/self-loops?** Does the algorithm handle them correctly?
7. **Does Kruskal sort weights ascending and union two distinct groups?**
8. **Does the comparator avoid integer overflow?**
9. **Does Prim pick the lightest crossing edge and check `visited` upon popping?**
10. **If disconnected, does Prim restart from every unvisited root?**
11. **Does the selected edge count equal `n−components`?**
12. **Is the edge set truly acyclic and spanning each original component?**
13. **Is total weight checked for overflow?** Is `BigInteger` needed?
14. **Are `hasSpanningTree` and `MSF cost` returned separately to avoid confusion?**
15. **If counting MSTs, are ties handled and parallel edges defined properly as distinct solutions?**
16. **If checking MST uniqueness, is it tested properly rather than inferred merely from "ties exist"?**
17. **If only connectivity is needed, is BFS/DFS/DSU used instead of unnecessary sorting?**
18. **If finding shortest paths, was an SPT algorithm chosen instead of MST?**
19. **Have negative weights, bridges, self-loops, isolated vertices, duplicates, and empty graphs been tested?**
20. **Have Kruskal, Prim, and brute force been cross-checked on small graphs?**
21. **Has the greedy choice been justified via cut/exchange argument?**
22. **Is the conclusion accurate: connected gives MST, disconnected gives MSF?**

**Takeaway:** for an undirected graph with at least one vertex, **a graph-wide spanning tree exists if and only if the graph is connected**. If the graph has `k` components, a **full spanning forest** has `n−k` edges and **k trees**, including single-vertex trees for isolated vertices. An **MSF** is the union of the MSTs of each component; **Kruskal** builds an MSF automatically via DSU, whereas **Prim** must restart at each component. Optimality is guaranteed by the **cut property and exchange argument**, not by an assumption of non-negative weights. Finally, an MST minimizes **total edge weight in the tree**, which is not synonymous with a shortest-path tree from a source.
