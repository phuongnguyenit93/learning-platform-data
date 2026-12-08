# Borůvka's Algorithm and Component-Wise Merging

**Borůvka** (also spelled *Boruvka*) is an algorithm for finding a **minimum spanning tree (MST)** on a **connected, weighted, undirected graph**. If the graph has multiple connected components, the exact same algorithm naturally returns a **minimum spanning forest (MSF)**, containing one minimum spanning tree per component. Borůvka's defining trait is that it **does not grow from a single vertex**: it maintains **multiple disjoint components**, selects for each component its **lightest outgoing edge**, and **merges components via DSU/Union-Find**. After each round, the larger clusters again find their lightest outgoing edges to merge into other clusters.

The algorithm is a clear example of **safe greedy choices justified by the cut property**. Since each component is already a subtree of the forest being built, the cheapest edge crossing the cut separating that component from the rest is a choice that can appear in an MST. Merging with **Disjoint Set Union (DSU)** prevents adding cycle-forming edges and quickly queries whether both endpoints already lie in the same component.

This lesson belongs to the **Spanning Trees** group in Computer Science Algorithms, focusing on "component-wise merging," round-by-round operation, safety conditions, complexity, disconnected graphs, negative/equal/parallel/loop edges, comparisons with Kruskal and Prim, and a standalone **Java 17+** program cross-checked against Kruskal across **300 test graphs**.

## 1. Problem Statement and Distinguishing Spanning Trees from Spanning Forests

Given an undirected graph `G=(V,E,w)`; each edge `e={u,v}` connects two vertices and has weight `w(e)`. Weights can be positive, zero, or negative unless restricted by the problem.

A **spanning tree** of a connected graph is an edge set satisfying:

1. Contains **all vertices** of the graph (even degree-1 vertices).
2. **Connected**: a path exists between every pair of vertices.
3. **Acyclic**.
4. With `V` vertices and `V≥1`, it has exactly **`V−1` edges**.

A **minimum spanning tree (MST)** is a spanning tree with minimum total weight `Σ w(e)`. Here "minimum" refers to **total edge weight**, not vertex count or edge count: every spanning tree of the same connected graph has `V−1` edges.

If the graph has **`k` connected components**, there is no **single tree** connecting all vertices using only available edges. Instead, we find a **minimum spanning forest (MSF)**: each connected component of the original graph receives one minimum spanning tree. With `n` vertices and `k` initial connected components, the forest has exactly `n−k` edges.

**Boundary conventions:**

- A **single-vertex, edgeless** graph has a trivial MST of total weight 0.
- An **empty graph (`n=0`)** returns an empty forest of total weight 0; by reporting convention, the program does not call this "a tree."
- An **isolated vertex** is a single-vertex component needing zero edges for its component spanning tree.
- A **self-loop** `u−u` cannot connect two distinct components, and adding it to the forest would create a cycle, so it is skipped regardless of negative weight.
- **Parallel edges** between the same vertex pair are allowed: each edge has its own ID, and the algorithm can pick the cheaper one.
- This algorithm is for **undirected** graphs. Directed graphs require different concepts like rooted directed trees (arborescences) and dedicated algorithms rather than unmodified Borůvka.

### Do Not Confuse MST with Shortest Path

A minimum spanning tree minimizes the **total weight of all edges in the tree**, not the distance from a source to each vertex. A path between two vertices in an MST is **not necessarily a shortest path** in the original graph. If a problem asks for shortest paths, use BFS, Dijkstra, or another path algorithm depending on weights; if it asks to **connect all vertices with minimum total cost**, consider MST.

## 2. Core Idea: Each Component Picks Its Lightest Outgoing Edge

Initially, no edges are chosen; each vertex is its own **separate component**. That is a forest of `n` single-vertex trees. One Borůvka round performs four steps:

1. **Identify current components:** each vertex belongs to a cluster represented by a **DSU root**.
2. **Scan all edges:** for edge `e=(u,v,w)`, compute `ru=find(u)` and `rv=find(v)`. If `ru==rv`, the edge is internal to the cluster and does not connect clusters, so skip it. Otherwise, consider `e` as a **lightest outgoing** candidate for **both** clusters `ru` and `rv`.
3. **Collect the round's candidates:** each cluster has at most one cheapest edge crossing to another cluster. One edge may be picked by both clusters simultaneously, so **deduplicate by edge ID**.
4. **Merge:** iterate through the candidate edges and call `union(u,v)`. If the two endpoints lie in different clusters, add the edge to the forest, add its weight, and merge. If they are already in the same cluster because earlier edges in **the same round** merged them, skip adding it to avoid cycles.

After the round, clusters have merged into larger trees. We **reset the cheapest-edge array**, rescan edges for the new clusters, and continue.

The algorithm stops when **no merges occur** in a round. If originally connected and only one cluster remains, it can stop immediately with an MST. If the graph is disconnected, once each final cluster equals an original connected component and no edges bridge between clusters, the algorithm terminates with an MSF.

### Visualizing by Clusters

~~~text
Initially, 6 vertices:
{0}  {1}  {2}       {3}  {4}  {5}

Internal edges of the two groups have small weights:
{0}--1--{1}--1--{2}       {3}--1--{4}--1--{5}
                 \                         /
                   --10---- connects both groups

Round 1 picks the cheap internal edges:
{0,1,2}                 {3,4,5}

Round 2 picks the edge connecting the two clusters:
{0,1,2,3,4,5}
~~~

Key takeaway: Borůvka selects **one edge per component**, not just **the single cheapest edge in the whole graph** per round. Many edges can be added in **the same round**, provided all pass DSU checks to maintain acyclicity.

## 3. DSU / Union-Find: The Tool for Component Merging

**Disjoint Set Union** maintains a collection of **disjoint** vertex groups. It supports two basic operations:

- `find(x)`: returns the **representative (root)** ID of the group containing `x`.
- `union(x,y)`: if `x` and `y` belong to **two different groups**, merges them and returns `true`; if already in the same group, **does not merge** and returns `false`.

Example:

~~~text
Start:
0 | 1 | 2 | 3 | 4 | 5

union(0,1):
{0,1} | 2 | 3 | 4 | 5

union(1,2):
{0,1,2} | 3 | 4 | 5

find(0)==find(2)   -> true
find(0)==find(3)   -> false
~~~

In Borůvka, **each DSU component is one tree** of the forest being built. When `union(u,v)` succeeds, edge `(u,v)` connects **two distinct trees**, so adding it **cannot create a cycle**. The two trees then become one larger tree.

### Fast Implementation Structure

DSU typically stores:

- `parent[x]`: parent in the representative structure.
- `size[root]`: number of vertices in the group rooted at `root`.
- `components`: remaining number of groups, decremented by one on each successful union.

**Path compression:** during `find(x)`, update parents along the path directly to the root so subsequent queries run faster.

**Union by size:** always attach the root of the smaller group under the root of the larger group. When sizes tie, you can prefer the smaller root ID so output and processing stay reproducible.

Combining both techniques yields **amortized `O(α(V))`** time per DSU operation, where `α` is the extremely slowly growing **inverse Ackermann function** — virtually constant in practice.

**Do not confuse a root ID with a special graph vertex.** A DSU root is just a temporary representative label. After a union, a cluster's root may change; the algorithm must never treat an old root as the permanent identity of a component.

## 4. Choosing the Lightest Edge for Each Cluster

Given edge list `edges`. In each round, allocate `cheapest[root]`, initially null. Scan every edge:

~~~text
a = find(edge.u)
b = find(edge.v)

if a == b:
    skip                 // Internal edge does not connect clusters.

if edge is better than cheapest[a]:
    cheapest[a] = edge

if edge is better than cheapest[b]:
    cheapest[b] = edge
~~~

This simultaneously evaluates the edge from **both sides of the cut**. An edge joining cluster `A` and cluster `B` is both a candidate leaving `A` and a candidate leaving `B`. Updating only one side could miss the cheapest edge for the other side.

### Tie-Breaking Rule

If two edges leaving a cluster share the same weight, pick the **smaller edge ID**. Define the comparison key:

`key(edge) = (weight, edgeId)`

Compare **lexicographically ascending**: smaller weight first; on tie, smaller ID first. Each input edge has a unique ID, so this defines a deterministic total order.

**Why need a rule?** An MST may not be unique when weights tie. On the same input, different traversal orders or tie-breaking can return **different trees with the same total weight**. The `(weight,edgeId)` rule keeps program output consistent and supports reasoning as if edge keys were distinct.

**Never** make edge ID the primary criterion and weight secondary. An edge with a small ID yet heavier weight is not a lightest crossing edge.

### Why Collect Candidates Before Unioning?

Within a round, `cheapest` must be computed against a **snapshot of components at the start of the round**. If you union immediately while scanning edges, components change mid-scan; some clusters would evaluate "lightest" against the old state while others evaluate against the new state, blurring the round semantics of Borůvka.

Clear procedure:

1. Scan the full edge list to populate `cheapest`.
2. Gather candidates for **each pre-merge root**; deduplicate by edge ID.
3. Only then iterate over candidates and call `union`.

Even after deduplicating edge IDs, you must still check `union` before adding to the answer: **distinct candidate edges** could form a cycle if components are not rechecked after earlier unions in the same round. Under a consistent `(weight,ID)` total order, lightest candidates possess structural cycle-free properties, yet checking DSU remains a clean and exact safeguard in implementation.

## 5. Detailed Example: Two Merge Rounds and an Isolated Vertex

Consider a **7-vertex graph (`0..6`)**, consisting of two triangles linked by a heavier edge, one parallel edge, and one self-loop:

| Edge ID | Endpoints | Weight | Role |
| ---: | --- | ---: | --- |
| 0 | 0–1 | 1 | Cheap edge in left group |
| 1 | 1–2 | 1 | Cheap edge in left group |
| 2 | 0–2 | 3 | Third edge of left triangle |
| 3 | 3–4 | 1 | Cheap edge in right group |
| 4 | 4–5 | 1 | Cheap edge in right group |
| 5 | 3–5 | 3 | Third edge of right triangle |
| 6 | 2–3 | 10 | Edge connecting both groups |
| 7 | 0–1 | 2 | Parallel to ID 0, costlier |
| 8 | 5–5 | -100 | Self-loop, never selected |

**Vertex 6 has no edges**, so the graph is disconnected: no single MST covers all 7 vertices; the correct result is an **MSF**.

### Round 1: From 7 Components Down to 3

Initially `components=7` and each vertex is its own root.

- Cluster `{0}` sees edge ID 0 of weight 1 as best; cluster `{1}` may also pick ID 0.
- Cluster `{2}` picks ID 1 of weight 1.
- Clusters `{3}` and `{4}` pick ID 3; cluster `{5}` picks ID 4.
- Cluster `{6}` has no outgoing edges.
- Edge ID 8 is a self-loop; both endpoints start in the same cluster, skipped despite weight -100.

Deduplicating choices from both ends gives candidates in ascending root order in the program: `[0,1,3,4]`. All four join distinct components and are accepted.

~~~text
After round 1:

Left cluster: {0,1,2}   -- selected IDs 0,1
Right cluster: {3,4,5}  -- selected IDs 3,4
Isolated cluster: {6}

components = 3
totalWeight = 1+1+1+1 = 4
~~~

### Round 2: From 3 Components Down to 2

Between the two large clusters lies edge ID 6 `(2,3,10)`. Both recognize it as their lightest outgoing edge; after ID deduplication, one candidate remains. `union(2,3)` succeeds:

~~~text
Large cluster: {0,1,2,3,4,5}
Isolated cluster: {6}

components = 2
totalWeight = 4+10 = 14
selectedIds = [0,1,3,4,6]
~~~

### Termination

The next check round finds no edges connecting the two remaining clusters because vertex 6 is isolated. No new unions occur, so the algorithm stops. Per the program's definition, **only rounds with at least one merge are counted**, giving:

~~~text
weight=14
components=2
rounds=2
afterRounds=[3,2]
selected=[0,1,3,4,6]
~~~

Exactly `7−2=5` edges are accepted. If isolated vertex 6 is removed and we consider only the 6 vertices `0..5` with the same edge list, the result is an **MST** with `components=1`, `weight=14`, `afterRounds=[2,1]`, still taking two merge rounds.

**The self-loop weight of -100 is never added.** An MST/MSF accepts only edges that **connect two vertices in different components**, since loops always create cycles and add no connectivity.

## 6. Standard Borůvka Pseudocode

~~~text
ALGORITHM BORUVKA(n, edges)
    REQUIRE graph is undirected
    REQUIRE endpoints in 0..n-1
    REQUIRE each edge has a unique ID

    dsu <- make n singleton sets
    selected <- empty list
    totalWeight <- 0

    REPEAT
        cheapest[0..n-1] <- null

        // A. Find the cheapest edge crossing each component.
        FOR EACH edge e=(u,v,w,id) IN edges DO
            a <- dsu.find(u)
            b <- dsu.find(v)
            IF a = b THEN
                CONTINUE
            END IF
            IF cheapest[a] is null OR
               key(e) < key(cheapest[a]) THEN
                cheapest[a] <- e
            END IF
            IF cheapest[b] is null OR
               key(e) < key(cheapest[b]) THEN
                cheapest[b] <- e
            END IF
        END FOR

        // B. Collect by pre-merge root at the start of the phase.
        candidates <- empty list
        seenEdgeId[0..E-1] <- false
        FOR vertex FROM 0 TO n-1 DO
            IF dsu.find(vertex) != vertex THEN
                CONTINUE
            END IF
            e <- cheapest[vertex]
            IF e != null AND NOT seenEdgeId[e.id] THEN
                seenEdgeId[e.id] <- true
                APPEND e TO candidates
            END IF
        END FOR

        // C. Union to keep the forest acyclic.
        merged <- 0
        FOR EACH e IN candidates DO
            IF dsu.union(e.u,e.v) THEN
                APPEND e.id TO selected
                totalWeight <- totalWeight + e.weight
                merged <- merged + 1
            END IF
        END FOR

        IF merged = 0 THEN
            BREAK
        END IF

        RECORD dsu.componentCount AS afterRound
    UNTIL dsu.componentCount = 1

    RETURN (selected,totalWeight,dsu.componentCount)
END ALGORITHM
~~~

Notes:

- `cheapest` **must be reset** at the start of **each round**. After unions, roots and component boundaries have changed.
- `seenEdgeId` deduplicates **the exact same edge** picked by two clusters, without suppressing parallel edges since those have distinct IDs.
- `union` acts as the cycle filter. Only when it returns true do we **add weight** and append the ID to the answer.
- Borůvka has no requirement to **sort all edges**; it simply scans `E` edges each round and keeps the lightest candidate.
- When no cross-cluster edges remain, `merged=0` and the algorithm has completed the MSF, even if `componentCount>1`.

## 7. Why Is the Algorithm Correct? The Cut Property

### Cuts and Light Edges

A **cut** of a graph partitions vertices into two non-empty sets `S` and `V\S`. An edge **crosses the cut** if one endpoint is in `S` and the other is outside `S`.

**Cut property:** given a partition into `S` and the rest, choosing a minimum-weight edge among those crossing the cut is **safe** to add to an already-chosen forest compatible with the cut. When weights tie, consistent tie-breaking can be assumed for clean reasoning.

#### Exchange Argument

Suppose `F` is the already-selected forest and an MST `T` exists containing `F`. Consider a component `S` of `F`. Since `S` is a component of `F`, **no edge of `F` crosses the cut `(S,V\S)`**.

Let `e` be a **lightest edge** connecting `S` to outside `S`. If `T` already contains `e`, nothing needs to be changed. If `T` does not contain `e`, adding `e` to `T` creates **one cycle**. That cycle must contain another edge `f` crossing the same cut `S`, since `e` leaves `S` and to close the cycle it must cross back. Edge `f` is not in `F`, because `F` has no edges crossing the cut. Because `e` is lightest, `w(e)<=w(f)`. Dropping `f` and keeping `e` produces a spanning tree weighing no more than `T`, hence still optimal and still containing `F` plus `e`.

This shows selecting `e` is safe. To pick multiple edges in the same round without ambiguity from ties, the program uses the **unique key `(weight,id)`**. Think of this as an infinitesimal secondary tie-breaker that never alters the primary total-weight objective: for every cut, the lightest edge by key is **unique**. By the cut property, it belongs to the minimum spanning tree determined by that key order. Every edge selected by components in the round is compatible with that same key-optimal tree/forest; DSU still checks so cycles are never added.

**No misconception:** using another tie-breaking rule while still always picking a minimum-weight crossing edge still finds a spanning tree of **optimal total weight**. IDs only make the choice deterministic, rather than turning IDs into the problem's weights.

### Invariant of the Forest Being Built

After every successful union:

1. Selected edges form a **forest** with no cycles.
2. Each tree of the forest is **one DSU component**.
3. The selected forest can be extended to an optimal MSF of the original graph.

**Base case:** the empty forest has `n` vertices, no cycles, and is a subset of any MSF.

**Maintenance:** candidates are picked from lightest crossing edges of each start-of-round component. By the cut property and consistent tie-breaking, those choices are safe for an optimal forest; `union` accepts only edges joining distinct components. Hence the new forest remains acyclic and extensible to an optimal MSF.

**Termination:** once no edge connects two different DSU components, each DSU component equals a **connected component of the original graph**. The built forest connects all vertices **inside** each such component. Since the forest is a subset of an optimal MSF and already contains `n−k` edges spanning `k` components, it **is the optimal MSF**.

### Why Can Multiple Edges Be Selected in One Round?

Borůvka can be viewed as executing multiple safe-edge selections concurrently across **component cuts**. Secondary ordering by ID removes ambiguity under ties; `union` acts as the final check preventing cycles. This is a crucial difference from "blindly adding all cheapest edges proposed by vertices": summing proposals without DSU could double-count an edge or create cycles under inconsistent tie handling.

## 8. Why Does the Number of Rounds Grow So Slowly?

Consider an initial connected component with `k` vertices, `k≥2`. At the start of a round, every DSU component that is **not yet the entire original component** has at least **one outgoing edge** to another DSU component; Borůvka selects one such edge.

View the temporary graph for the round with each DSU component as a "super-vertex" and each candidate edge as an edge joining two super-vertices. Every super-vertex still needing merges participates in at least one candidate edge. After all unions, each new component contains at least **two old super-vertices**. Hence the number of active clusters inside an unfinished original component drops by **at least half** after every non-final round.

~~~text
k clusters -> at most ceil(k/2)
           -> at most ceil(k/4)
           -> ...
           -> 1 cluster
~~~

Thus at most **`O(log V)` merge rounds** are needed. That is why Borůvka takes very few rounds even though many edges can be added per round.

**Note on disconnected graphs:** distinct original components and isolated vertices **never merge with each other**. It is wrong to claim "the total component count of the whole graph always halves every round" when isolated vertices exist. The halving argument applies **within each unfinished original connected component**, and the total round count remains bounded by `O(log V)` via the largest component.

## 9. Complexity and Resources

Let `V=n` be the vertex count and `E=m` be the edge count.

**Per round:**

- Initialize `cheapest` of length `V`: `O(V)`.
- Scan all edges and call `find` at both endpoints: `O(E·α(V))` amortized.
- Gather candidates by root and deduplicate: `O(V·α(V))` for root checks plus `O(E)` to initialize `seenEdgeId`.
- Merge up to `O(V)` candidates via DSU: `O(V·α(V))`.
- No full edge sort is needed.

**Across `O(log V)` rounds:** an exact bound for DSU with path compression + union by size is:

`O((V+E)·α(V)·log V)`

for `V≥2` (handle `V=0` or `1` as boundary cases). Because `α(V)` is tiny, algorithm descriptions often write **`O((V+E) log V)`** or **`O(E log V)`** for connected graphs with `E≥V−1`, treating DSU operations as near `O(1)`.

**Memory:**

- Input edges: `O(E)`.
- DSU `parent`/`size`, `cheapest` array: `O(V)`.
- `seenEdgeId`: `O(E)`.
- Candidate list and selected edges: `O(V)`.
- Round-by-round component history: `O(log V)`.

Total memory **`O(V+E)`**. The Java program uses `Math.addExact` when summing `long` weights to detect overflow instead of silently returning wrong sums.

**Not polynomial in the total number of possible MSTs:** Borůvka finds **one** MST/MSF, rather than enumerating all minimum spanning trees. When many equal-weight MSTs exist, there can be exponentially many; finding one greedily remains fast.

## 10. Java 17+ — Borůvka Cross-Checked Against Kruskal

The program below includes:

- `Graph`: validates vertices and edges, assigns **IDs by input position**, allows parallel edges, self-loops, and negative weights.
- `DSU`: `find` with path compression; `union` by size, breaking size ties toward the smaller root ID.
- `boruvka`: each round finds each root's cheapest edge by `(weight,id)`, **collects candidates before unioning**, deduplicates IDs, and adds an edge only when union succeeds.
- `kruskalReference`: independent solver sorting edges then running DSU, acting as an oracle for total weight and component count.
- `verifyForest`: verifies valid IDs, no duplicate edge IDs, no cycles, accurate total weight, `n−components` edge count, and connectivity matching the original graph's connected components.
- `randomCrossCheck`: generates **300 small graphs** with a fixed seed, covering disconnected graphs, parallel edges, loops, equal weights, 0, and negative weights; cross-checks both methods.
- `Result`: outputs total weight, component count, selected edge IDs, cluster-count history after merge rounds, and checks whether the result is a tree or forest.

**File:** `BoruvkaComponentsDemo.java`

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class BoruvkaComponentsDemo {
    record Edge(int id, int u, int v, int weight) {}

    static final Comparator<Edge> BY_WEIGHT_ID =
            Comparator.comparingInt(Edge::weight)
                    .thenComparingInt(Edge::id);

    record Result(
            long totalWeight,
            int components,
            List<Integer> selectedIds,
            List<Integer> afterRounds) {

        int rounds() {
            return afterRounds.size();
        }

        boolean isTree(int vertexCount) {
            return vertexCount > 0
                    && components == 1
                    && selectedIds.size() == vertexCount - 1;
        }
    }

    static final class Graph {
        final int n;
        final List<Edge> edges = new ArrayList<>();

        Graph(int n, int[][] tuples) {
            Objects.requireNonNull(tuples, "edges");
            if (n < 0) {
                throw new IllegalArgumentException("Negative n");
            }
            this.n = n;

            for (int id = 0; id < tuples.length; id++) {
                int[] tuple = tuples[id];
                if (tuple == null || tuple.length != 3) {
                    throw new IllegalArgumentException(
                            "Expected {u,v,weight}");
                }
                int u = tuple[0];
                int v = tuple[1];
                int weight = tuple[2];

                if (u < 0 || u >= n || v < 0 || v >= n) {
                    throw new IllegalArgumentException(
                            "Endpoint out of range");
                }
                // Parallel edges, negative weights and loops allowed.
                edges.add(new Edge(id, u, v, weight));
            }
        }
    }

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
            int root = x;
            while (root != parent[root]) {
                root = parent[root];
            }
            while (x != root) {
                int next = parent[x];
                parent[x] = root;
                x = next;
            }
            return root;
        }

        boolean union(int a, int b) {
            a = find(a);
            b = find(b);
            if (a == b) {
                return false;
            }
            if (size[a] < size[b]
                    || (size[a] == size[b] && a > b)) {
                int swap = a;
                a = b;
                b = swap;
            }

            parent[b] = a;
            size[a] += size[b];
            components--;
            return true;
        }
    }

    // An edge is better if its weight is smaller,
    // or weights tie and its ID is smaller.
    private static Edge pickBetter(Edge old, Edge candidate) {
        if (old == null || BY_WEIGHT_ID.compare(candidate, old) < 0) {
            return candidate;
        }
        return old;
    }

    public static Result boruvka(Graph g) {
        Objects.requireNonNull(g, "graph");
        DSU dsu = new DSU(g.n);
        List<Integer> selected = new ArrayList<>();
        List<Integer> afterRounds = new ArrayList<>();
        long totalWeight = 0L;

        while (true) {
            Edge[] cheapest = new Edge[g.n];

            // A. Pick lightest outgoing edge for each component.
            for (Edge e : g.edges) {
                int a = dsu.find(e.u());
                int b = dsu.find(e.v());

                if (a == b) {
                    continue; // Internal edge or self-loop.
                }
                cheapest[a] = pickBetter(cheapest[a], e);
                cheapest[b] = pickBetter(cheapest[b], e);
            }

            // B. Snapshot round candidates BEFORE unioning.
            boolean[] seenId = new boolean[g.edges.size()];
            List<Edge> candidates = new ArrayList<>();

            for (int v = 0; v < g.n; v++) {
                if (dsu.find(v) != v) {
                    continue; // Only current roots.
                }
                Edge e = cheapest[v];
                if (e != null && !seenId[e.id()]) {
                    seenId[e.id()] = true;
                    candidates.add(e);
                }
            }

            // C. Merge, keeping the forest acyclic.
            int merged = 0;
            for (Edge e : candidates) {
                if (dsu.union(e.u(), e.v())) {
                    selected.add(e.id());
                    totalWeight = Math.addExact(
                            totalWeight, (long) e.weight());
                    merged++;
                }
            }

            if (merged == 0) {
                break;
            }

            afterRounds.add(dsu.components);
            if (dsu.components == 1) {
                break;
            }
        }

        return new Result(totalWeight, dsu.components,
                List.copyOf(selected),
                List.copyOf(afterRounds));
    }

    // Oracle: Kruskal on the same graph, sorted by weight/ID.
    public static Result kruskalReference(Graph g) {
        DSU dsu = new DSU(g.n);
        List<Edge> sorted = new ArrayList<>(g.edges);
        sorted.sort(BY_WEIGHT_ID);

        List<Integer> chosen = new ArrayList<>();
        long weight = 0L;

        for (Edge e : sorted) {
            if (dsu.union(e.u(), e.v())) {
                chosen.add(e.id());
                weight = Math.addExact(weight, (long) e.weight());
            }
        }

        return new Result(weight, dsu.components,
                List.copyOf(chosen), List.of());
    }

    // Test oracle: chosen forest must be acyclic,
    // span each original component, have no duplicate IDs,
    // and match the reported total weight.
    private static void verifyForest(Graph g, Result r) {
        boolean[] selected = new boolean[g.edges.size()];
        DSU forest = new DSU(g.n);
        long total = 0L;

        for (int id : r.selectedIds()) {
            if (id < 0 || id >= g.edges.size() || selected[id]) {
                throw new AssertionError("Invalid/duplicate edge ID");
            }
            selected[id] = true;
            Edge e = g.edges.get(id);

            if (!forest.union(e.u(), e.v())) {
                throw new AssertionError("Cycle/self-loop selected");
            }
            total = Math.addExact(total, (long) e.weight());
        }

        if (total != r.totalWeight()
                || forest.components != r.components()
                || r.selectedIds().size() != g.n - r.components()) {
            throw new AssertionError("Invalid forest size/weight");
        }

        DSU original = new DSU(g.n);
        for (Edge e : g.edges) {
            original.union(e.u(), e.v());
        }

        if (original.components != r.components()) {
            throw new AssertionError("Original components mismatch");
        }

        for (int u = 0; u < g.n; u++) {
            for (int v = u + 1; v < g.n; v++) {
                boolean originallyConnected =
                        original.find(u) == original.find(v);
                boolean connectedByForest =
                        forest.find(u) == forest.find(v);

                if (originallyConnected != connectedByForest) {
                    throw new AssertionError(
                            "Spanning connectivity mismatch");
                }
            }
        }
    }

    private static void show(
            String name, int n, int[][] tuples) {
        Graph g = new Graph(n, tuples);
        Result answer = boruvka(g);
        Result oracle = kruskalReference(g);

        verifyForest(g, answer);
        verifyForest(g, oracle);

        if (answer.totalWeight() != oracle.totalWeight()
                || answer.components() != oracle.components()) {
            throw new AssertionError(name + " not optimal");
        }

        System.out.println(name
                + " weight=" + answer.totalWeight()
                + " components=" + answer.components()
                + " rounds=" + answer.rounds()
                + " selected=" + answer.selectedIds()
                + " after=" + answer.afterRounds()
                + " tree=" + answer.isTree(n));
    }

    private static void randomCrossCheck() {
        Random random = new Random(2026L);

        for (int test = 0; test < 300; test++) {
            int n = random.nextInt(9); // 0..8.
            int m = n == 0 ? 0
                    : random.nextInt(2 * n * n + 1);
            int[][] tuples = new int[m][3];

            for (int i = 0; i < m; i++) {
                tuples[i][0] = random.nextInt(n);
                tuples[i][1] = random.nextInt(n);
                tuples[i][2] = random.nextInt(31) - 15;
            }

            Graph g = new Graph(n, tuples);
            Result b = boruvka(g);
            Result k = kruskalReference(g);

            verifyForest(g, b);
            verifyForest(g, k);

            if (b.totalWeight() != k.totalWeight()
                    || b.components() != k.components()) {
                throw new AssertionError(
                        "Wrong MST/MSF at test " + test);
            }
        }

        System.out.println("randomCrossCheck=PASS (300 graphs)");
    }

    public static void main(String[] args) {
        int[][] edges = {
            {0,1,1}, {1,2,1}, {0,2,3},
            {3,4,1}, {4,5,1}, {3,5,3},
            {2,3,10}, {0,1,2}, {5,5,-100}
        };

        show("main", 7, edges);       // Isolated vertex 6.
        show("connected", 6, edges);  // Same edges, no isolated vertex.

        show("ties", 4, new int[][]{
            {0,1,1}, {1,2,1}, {2,3,1},
            {3,0,1}, {0,2,2}, {1,3,2}
        });

        show("negative", 4, new int[][]{
            {0,1,-5}, {1,2,0}, {2,3,7},
            {0,3,10}, {1,3,1}
        });

        show("parallel", 2, new int[][]{
            {0,1,8}, {0,1,-3}, {0,0,-100}
        });

        show("single", 1, new int[0][3]);
        show("empty", 0, new int[0][3]);
        show("noEdges", 3, new int[0][3]);

        randomCrossCheck();
    }
}
~~~

**Run with JDK 17 or higher:**

~~~bash
javac BoruvkaComponentsDemo.java
java BoruvkaComponentsDemo
~~~

**Exact output:**

~~~text
main weight=14 components=2 rounds=2 selected=[0, 1, 3, 4, 6] after=[3, 2] tree=false
connected weight=14 components=1 rounds=2 selected=[0, 1, 3, 4, 6] after=[2, 1] tree=true
ties weight=3 components=1 rounds=1 selected=[0, 1, 2] after=[1] tree=true
negative weight=-4 components=1 rounds=1 selected=[0, 1, 4] after=[1] tree=true
parallel weight=-3 components=1 rounds=1 selected=[1] after=[1] tree=true
single weight=0 components=1 rounds=0 selected=[] after=[] tree=true
empty weight=0 components=0 rounds=0 selected=[] after=[] tree=false
noEdges weight=0 components=3 rounds=0 selected=[] after=[] tree=false
randomCrossCheck=PASS (300 graphs)
~~~

### How to Interpret the Output

**`main`:** 7 vertices with vertex 6 isolated, returning a **forest** with 2 components and 5 edges, total weight 14. `after=[3,2]` records cluster counts **after each round with merges**, excluding the final check round that performs no unions.

**`connected`:** same edges with `n=6`; after two rounds 1 component remains with 5 edges, giving an MST (`tree=true`).

**`ties`:** 4-vertex cycle with four weight-1 edges; the algorithm picks a 3-edge tree summing to 3, choosing `[0,1,2]` by ID tie-breaking. Another triple of edges could also be an MST under a different tie-breaker.

**`negative`:** weight `-5` is accepted, and remaining optimal edges produce sum `-4`. The algorithm does not require positive weights; the cut property still holds with negative weights.

**`parallel`:** two edges joining `0–1` have weights 8 and -3; ID 1 of weight -3 is chosen. Self-loop of weight -100 is skipped even though smaller than -3 because it **does not join two distinct components**.

**`single`:** one vertex with no edges is a trivial spanning tree, so `tree=true` per program convention.

**`empty`:** `n=0` has an empty forest without being considered "a tree." **`noEdges`:** `n=3`, no edges, so each vertex is its own component; the result is a forest of three single-vertex trees.

**`randomCrossCheck`:** 300 small graphs allowing duplicate endpoint pairs, parallel edges, negative weights, or tied weights; the code compares Borůvka's total weight against **Kruskal** and verifies the chosen forest is acyclic, spans each component properly, and has `n−k` edges. Any discrepancy throws `AssertionError` before printing PASS.

**Note on printed ID order:** `selected` is **the order of successful unions over each round's candidates**, not guaranteed globally sorted by weight. Reference Kruskal inspects edges by weight/ID, whereas Borůvka works without sorting all edges.

## 11. How Do Borůvka, Kruskal, and Prim Differ?

| Property | Borůvka | Kruskal | Prim |
| --- | --- | --- | --- |
| Greedy idea | Each **existing component** picks its lightest outgoing edge | Inspect edges ascending by weight, accept if joining two components | Grow one tree from a vertex, pick lightest edge leaving the tree |
| State | Multiple trees/clusters growing concurrently | Forest of trees gradually merging | One growing tree |
| Primary tools | DSU + per-round edge scan | Edge sort + DSU | Min-heap or vertex-key array |
| Requires full edge sort? | No | Yes in standard version | No |
| Typical complexity | `O(E log V)`, hiding DSU factor | `O(E log E)` from sort | `O(E log V)` via heap, structure-dependent |
| Disconnected graphs | Naturally produces MSF | Naturally produces MSF | Must restart from uncovered vertices for MSF |
| Parallelizability | Picks edges for many clusters per round | Sort/union have ordering dependencies | One tree advances from a single frontier |

**Same goal:** when connected, all three find an MST; when disconnected, Borůvka and Kruskal naturally find an MSF. Under weight ties, returned edge sets may differ across implementations, yet **the optimal total weight must match**.

### When Is Borůvka Worth Considering?

- When you want to **merge clusters simultaneously** using each cluster's cheapest outgoing edge.
- When working with **large graphs** where multi-round edge scanning can be parallelized.
- When combining **a few initial Borůvka rounds** to shrink the number of super-vertices, then switching to Kruskal or Prim on the contracted graph.
- When learning the essence of **cut property, DSU, safe-edge selection**, and how a forest gradually becomes a tree.

Borůvka is not always faster than Kruskal or Prim on a single machine. It **rescans all edges over multiple rounds**. Practical performance depends on graph shape, round count, DSU overhead, memory layout, and parallelism.

### Difference from Shortest-Path Algorithms

Prim and Borůvka both aim to **connect all vertices with minimum total cost**, whereas Dijkstra solves shortest paths **from one source**. The fact that both algorithms "pick cheap edges" does not make their outputs interchangeable.

## 12. Tricky Cases and Variants

### 12.1. Disconnected Graphs

With `k` original connected components, there is no way to merge across them because no cross-edges exist. Borůvka stops once every cluster covers an original component, returning `components=k` and `selectedEdges=n-k`. Never report an "MST" for the whole graph if `k>1`.

For problems requiring **one network connecting all vertices**, `k>1` may require reporting "no spanning tree exists" instead of printing a forest, depending on the output contract. The algorithm still returns the MSF so callers see what can be connected.

### 12.2. Negative or Zero Weights

MST does not require positive weights. A negative edge joining two components can be preferred and make the total weight negative. There is no need to shift all weights to be positive. Negative self-loops are still skipped because they do not help spanning.

### 12.3. Multiple Equal-Weight Edges

With tied edges, multiple MSTs may exist. Comparing `(weight,id)` makes choices deterministic in code, yet changing IDs or input order can change which edges get selected. Optimal total weight never changes.

When testing two algorithms, **compare total weight, component count, and forest validity**, without assuming edge-ID lists must match unless both follow the exact same tie-breaking total order.

### 12.4. Parallel Edges

Each parallel edge has its own ID. The `seenId` array only suppresses **the same ID proposed by two clusters**, rather than erasing other edges sharing endpoints. In the example `(0,1,8)` and `(0,1,-3)`, `-3` must be chosen when connecting the two components. Negative weights do not change the merging rule.

### 12.5. Self-Loops and Internal Edges

Whenever `find(u)==find(v)`, skip that edge. That covers both **self-loops** from the start and edges that become internal within a cluster after earlier rounds. No matter how small their weight, adding them creates a cycle or adds no new vertices.

### 12.6. Multiple Rounds and Cycle-Producing Proposals

Within one round, an edge may be proposed by both endpoints' clusters; store it **once**. Distinct proposals must also be checked with `union` after earlier merges in the round. Never increment the edge counter or add weight before knowing whether `union` succeeded.

### 12.7. Requiring Ordered Output or Huge Weights

The program stores total weight in `long` using `Math.addExact`. Each input weight is `int`. If `long` edge weights are needed, switch record fields and comparators to `Long.compare` and guard against sum overflow. If a problem asks for edges listed in globally ascending order, **sort the output list afterward**; that does not change the MST and adds `O(V log V)` work.

### 12.8. Very Large or Distributed Graphs

Borůvka chooses the cheapest edge **per component**; edges can be scanned in parallel to find local minima and aggregate per component. However, merges must be **synchronized**: workers must not accept edges independently in ways that close cycles and count edges twice. Distributed implementations must also manage root IDs across rounds, sync component state, and deduplicate edges.

A few initial Borůvka rounds can dramatically reduce super-vertex count. Afterward, you can **contract the graph**: treat each DSU component as a super-vertex, keep crossing edges with their original weights, and finish with an appropriate MST algorithm. Internal edges must be discarded.

## 13. Counterexamples of Wrong Approaches

### Picking the Lightest Edge Out of Each **Vertex** Once Is Not Enough

Choosing edges per vertex in **the first round** can form several separate clusters. Stopping there does not yield an MST. In the two-triangle example joined by edge 10, round 1 picks only weight-1 edges forming two clusters; a **second round** is required to pick edge 10.

Borůvka differs from "each vertex picks its nearest neighbor and stops": after unions, you must recompute **the cheapest edge leaving each merged cluster**.

### Picking Cheapest Edges Without DSU Checks Creates Cycles

A triangle with edge weights `1,1,1`. Blindly accepting all three "cheap" edges for the three vertices creates a cycle and 3 edges instead of `V−1=2`. Checking `union` accepts only edges joining distinct clusters, preserving acyclicity.

### Failing to Reset `cheapest` After Unions

In round 1, edge `0–1` may be best for cluster `{0}`, yet in round 2 once `0` and `1` share a cluster, it is an **internal edge**, no longer a cross-cluster candidate. Reusing stale `cheapest` entries can cause premature termination, infinite loops, or missed required edges. Each round must rebuild `cheapest` from the **latest** DSU state.

### Confusing MST Sum with Sum of Proposed Edges

One edge can be **chosen by two components**. Summing every proposal double-counts that edge. The true sum adds weight only on successful `union` calls. Likewise, if `union` returns false because both endpoints already share a cluster, do not add it.

### Running the Algorithm on Directed Graphs

Borůvka as presented uses the cut property of **undirected spanning trees**. If edges are directed, an arc travels one way and optimizing a directed branching structure has a different definition; you cannot simply erase arrowheads or add reverse arcs and claim to solve the original problem.

## 14. Testing and Evaluation

Tests should cover **both optimality and forest validity**:

| Case | What to verify |
| --- | --- |
| Connected 6-vertex graph, two triangles joined by edge 10 | MST has 5 edges, total 14, two merge rounds. |
| Same graph with isolated 7th vertex | MSF has 2 components, 5 edges, total 14. |
| 4-vertex cycle, four weight-1 edges | Picks 3 edges, total 3; rejects 4th cycle edge. |
| Negative-weight edges present | Negative edge joining two clusters can be accepted, total can be negative. |
| Parallel edges | Prefers lighter edge when crossing a cut. |
| Very negative self-loop | Never appears in MST/MSF. |
| One vertex, no edges | Trivial tree, total 0, 0 rounds. |
| No vertices | Empty forest, 0 components. |
| Several vertices with no edges | Forest of singleton vertices, 0 rounds. |
| Many equal-weight edges | Optimal total preserved, edge list may depend on tie-breaking. |
| Disconnected graph with many clusters | Accepted edge count equals `n−k`. |
| 300 randomly generated graphs | Borůvka matches Kruskal on total weight and component count. |

**Comparing total weight alone is not enough to declare a result correct.** A buggy program could pick duplicate edges or fail to connect all vertices while coincidentally getting the right sum. Hence `verifyForest` also checks:

1. Every edge ID is valid and appears **at most once**.
2. Every selected edge joined two distinct components when added to the forest (**acyclic**).
3. Recomputing total weight from chosen edges matches the reported total.
4. Edge count equals `n−k`, where `k` is the final component count.
5. Pairwise connectivity in the chosen forest **matches** pairwise connectivity in the original graph.

For large graphs, checking all vertex pairs is `O(V²)` and should only be used on **small graphs in unit tests**. Cross-checking against Kruskal uses edge sorting, completely distinct from Borůvka's component-wise strategy, helping expose cut/union bugs.

## 15. Common Implementation Mistakes

1. **Taking one globally cheapest edge per round** and calling it Borůvka; you must find the cheapest edge **per component**.
2. **Using stale component labels after union**, indexing `cheapest` wrongly; always call `find` on current DSU.
3. **Not resetting `cheapest` at the start of each round**, leaving formerly good edges that are now internal.
4. **Forgetting to update candidate edges for both roots** of a crossing edge.
5. **Not skipping internal edges `find(u)==find(v)`**, creating cycles or processing loops fruitlessly.
6. **Not deduplicating IDs** when two components propose the same edge.
7. **Adding weight even when `union` fails**, double-counting an edge.
8. **Not checking `union`**, allowing cycles to be selected.
9. **Merging immediately while searching for `cheapest`**, breaking the round's start-of-phase snapshot.
10. **Stopping when multiple components remain without checking for outgoing edges**, abandoning a connected graph prematurely.
11. **Not stopping when zero merges occur**, causing an infinite loop on disconnected graphs.
12. **Treating an MSF as a graph-wide MST on disconnected graphs**, when no single tree spans all vertices.
13. **Confusing MST edge count with `V`**; it is `V−1` for `V≥1`.
14. **Confusing MSF edge count with `V−1`** when `k>1`; it is `V−k`.
15. **Omitting isolated vertices from component count**, leaving the forest incomplete.
16. **Rejecting all negative weights**, even though MST handles negative edges properly.
17. **Selecting a negative self-loop** because its weight is smallest; loops do not join clusters.
18. **Collapsing parallel edges arbitrarily**, potentially discarding the cheapest edge.
19. **Comparing weights via `int` subtraction** which can overflow; use `Integer.compare` or a safe comparator.
20. **Using ID as the primary tie-breaking key** instead of weight.
21. **Assuming every MST shares the same edge set**, false under equal weights.
22. **Assuming Borůvka always needs to sort `E` edges**, whereas each round only scans.
23. **Claiming the total graph component count always halves**, ignoring isolated vertices; halving applies per active original component.
24. **Ignoring DSU and `O(E)` rescan costs** and falsely promising `O(E)` total time.
25. **Confusing minimum spanning tree with shortest-path tree from a source**.
26. **Applying directly to directed graphs**, overlooking arborescence differences.
27. **Tracking chosen edges by endpoint pair** instead of ID, breaking parallel edges.
28. **Not keeping deterministic tie-breaking**, making results hard to reproduce/debug even when totals match.
29. **Checking only total weight** without verifying proper component spanning and acyclicity.
30. **Using unnecessary recursive DFS in DSU `find`**, risking deep stacks; iterative `find` is easier to control.

## 16. Self-Study Exercises with Answers

**Exercise 1.** What quantity does Borůvka optimize? **Answer:** total edge weight of a spanning tree for connected graphs; for disconnected graphs, the sum of minimum spanning trees across all components.

**Exercise 2.** Initially there are `n` vertices and no chosen edges. How many DSU components exist? **Answer:** `n`, each vertex is a singleton.

**Exercise 3.** Which edge should a component `C` pick? **Answer:** a minimum-weight edge **crossing from `C` to another component**; ties can break by smaller ID.

**Exercise 4.** Why skip edge `(u,v)` when `find(u)==find(v)`? **Answer:** it connects no new component and adding it to the forest would create a cycle.

**Exercise 5.** Two components both pick edge `e`. How many times is `e`'s weight added? **Answer:** once when unioning `e`'s endpoints succeeds; never add per proposal.

**Exercise 6.** In the 7-vertex example, which edge IDs are accepted? **Answer:** `[0,1,3,4,6]` in program order, total weight 14.

**Exercise 7.** Why does the 7-vertex example have only an MSF and no graph-wide MST? **Answer:** vertex 6 is isolated, with no edges connecting it to the rest.

**Exercise 8.** With `n=7` and `k=2` original components, how many edges does the MSF have? **Answer:** `n−k=5`.

**Exercise 9.** If the same example has only the 6 vertices `0..5`, how many edges and what total weight does the MST have? **Answer:** 5 edges, total 14.

**Exercise 10.** Can a bridge of weight 10 between two groups need to be selected even when many internal edges have weight 1? **Answer:** yes. With no cheaper alternative connecting the two groups, cost 10 must be paid.

**Exercise 11.** A self-loop at vertex 5 has weight -100. Should it be taken? **Answer:** no, because loops do not connect distinct vertices and create cycles.

**Exercise 12.** Two parallel edges join `0–1` with weights 8 and -3. Which is preferred when the two vertices are not yet in the same cluster? **Answer:** the weight `-3` edge.

**Exercise 13.** For a 4-vertex cycle with all four edges weight 1, what is the MST total? **Answer:** 3, using 3 edges to form a tree and skipping one edge to avoid a cycle.

**Exercise 14.** Why should `union` return a Boolean? **Answer:** to tell whether the edge genuinely merged two clusters; only when true do we add the edge and its weight.

**Exercise 15.** If multiple MSTs share the same sum, is Borůvka wrong when its output differs from Prim? **Answer:** no, provided both produce valid trees/forests with optimal total weight.

**Exercise 16.** Why is the rule "lightest edge leaving a cluster" safe? **Answer:** by the cut property; a heavier crossing edge in an MST can be replaced without increasing the total.

**Exercise 17.** Why must `cheapest` be refreshed after each round? **Answer:** clusters have changed after unions; old edges may now be internal or no longer the best outgoing edge.

**Exercise 18.** Inside a connected component currently having `k` supercomponents, at most roughly how many remain after one Borůvka round? **Answer:** at most `ceil(k/2)` when `k>1` and every supercomponent has an outgoing edge selected.

**Exercise 19.** What is the asymptotic bound on the number of rounds? **Answer:** `O(log V)` merge rounds, considered within active initial connected components.

**Exercise 20.** What is Borůvka's core complexity with near-`O(1)` DSU on connected graphs? **Answer:** often written `O(E log V)`; more precisely with DSU factor, `O((V+E)α(V)log V)`.

**Exercise 21.** How does Kruskal's edge selection differ from Borůvka's? **Answer:** Kruskal sorts all edges ascending by weight and inspects them sequentially; Borůvka picks the cheapest edge **per component** each round.

**Exercise 22.** How does Prim differ from Borůvka? **Answer:** Prim grows one tree from a source, whereas Borůvka grows **multiple trees concurrently** and merges them.

**Exercise 23.** If a problem has a directed graph, can this Borůvka algorithm be applied directly? **Answer:** no; identify the directed spanning tree problem and its corresponding algorithm.

**Exercise 24.** Besides comparing total weight, what else verifies a result? **Answer:** valid non-duplicate edge IDs, acyclicity, full spanning of each connected component, and exact `n−k` edge count.

**Exercise 25.** With 5 vertices and zero edges, what is the result? **Answer:** 5 singleton components, 0 edges, total weight 0, no MST connecting all vertices.

**Exercise 26.** If two outgoing edges of a cluster tie for best weight, can the smaller-ID edge be picked? **Answer:** yes; that is a stable tie-breaking rule and still chooses a minimum-weight edge.

## 17. Checklist for Implementing Borůvka and Component-Wise Merging

1. **Is the graph weighted and undirected?** If directed, re-verify the problem definition.
2. **Does the problem require an MST or an MSF?** For disconnected graphs, report no global MST or return MSF per contract.
3. **Do edges have unique IDs?** Parallel edges must not be accidentally collapsed.
4. **Is each vertex initialized as a DSU singleton?** `components=n`.
5. **Does `find` use path compression and `union` use size/rank?** Does `components` decrement on successful merges?
6. **Is `cheapest[root]` reset at the start of every round?**
7. **Does each edge check both roots and skip `rootU==rootV`?**
8. **Are candidates selected by minimum weight with clear tie-breaking?**
9. **Are candidates collected against pre-merge components before merging?**
10. **Are duplicate IDs proposed by two clusters deduplicated?**
11. **Is each edge added and summed only when `union` returns true?**
12. **Does termination occur cleanly when no merges happen or 1 component remains?**
13. **Are total optimal weight and shortest paths kept distinct?**
14. **Are negative weights, parallel edges, self-loops, isolated vertices, and `n=0/1` handled?**
15. **Is the forest verified acyclic, spanning each component, with `n−k` edges?**
16. **Has the total been cross-checked against Kruskal/Prim on small, tied, and disconnected inputs?**
17. **Are `O(log V)` rounds and `O((V+E)α(V)log V)` DSU complexity stated accurately?**
18. **Are `O(V+E)` memory bounds, `long` totals, and overflow risks accounted for?**

**Takeaway:** Borůvka executes multiple greedy selections **per component** in each round: scan edges, pick each cluster's lightest outgoing edge, check with DSU, merge, and repeat on larger clusters. The **cut property** ensures safe choices; **union-find** ensures acyclicity; **rapid cluster halving** bounds rounds to `O(log V)`. On connected graphs we obtain an MST; on disconnected graphs we obtain an MSF, never forcing connections between vertices with no paths between them.
