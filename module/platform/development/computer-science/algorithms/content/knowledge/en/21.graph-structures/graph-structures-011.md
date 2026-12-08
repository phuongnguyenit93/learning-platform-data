# Using Graph Structure to Shrink Problems

In many graph problems, the main difficulty lies not just in the final solver algorithm, but in **processing far too many vertices, edges, or states that do not actually affect the query**. Before running BFS, DFS, shortest paths, dynamic programming, combinatorial search, or optimization, you can exploit **graph structure** to split a problem into independent parts, contract equivalent vertices, or prune regions incapable of participating in any solution.

The topic **"Using Graph Structure to Shrink Problems"** is not a single isolated algorithm. It is a **solution-design methodology**: identify which graph properties are preserved under a reduction, apply a proven transformation, solve a smaller problem, and map the answer back to the original data.

Three core techniques are presented and implemented in this lesson:

1. **Connected-component decomposition** in undirected graphs: solve each component independently when problem constraints separate cleanly.
2. **Strongly connected component (SCC) contraction** in directed graphs: turn a potentially cyclic graph into a **condensation DAG** to handle group-level reachability and dependencies.
3. **Peeling vertices of degree less than 2** (*2-core peeling*) in simple undirected graphs: retain a smaller core guaranteed to contain **every vertex lying on any simple cycle**, aiding cycle-focused problems.

In addition, this lesson covers **filtering source-to-target corridors** using forward/backward searches, pitfalls when contracting SCCs, connections to bridges and articulation points, counterexamples against unsafe reductions, a complete **Java 17+** program, testing strategies, and exercises with solutions.

**Guiding principle:** Only delete, contract, or split after proving the transformation **preserves the exact property queried by the problem**. A reduction valid for *reachability* may be invalid for *path counts*, *shortest-path weights*, or *task-scheduling counts*.

## 1. What Does "Shrinking" a Graph Problem Mean?

Given an original graph `G=(V,E)` and a query `Q(G)`, we construct a smaller structure `H` or multiple substructures `G1,G2,...`, and compute the result on them.

A useful reduction must clearly specify:

- **What is kept?** E.g., source–target vertices, SCC groups, or cycle-capable vertices.
- **What is discarded or merged?** E.g., components unable to reach the target, vertices peeled outside the 2-core, or vertices inside the same SCC.
- **What is the mapping between original and reduced graphs?** E.g., `componentOf[v]` identifying which cluster owns vertex v.
- **What is preserved?** Path existence, cycle existence, component independence, or an optimal value with a well-defined combining rule.
- **How is the solution reconstructed?** An ordering of SCC groups is not automatically an ordering of all individual vertices if groups contain cycles. A path across SCCs must be materialized using real edges if the problem asks for an explicit route.

### Preserving Properties Differs from Preserving Numeric Answers

Suppose two vertices u and v lie in the same SCC. They can reach each other, so contracting them into one vertex works when answering **which groups reach which groups**. However, if paths inside that SCC have lengths 5 and 100, contracting the SCC into **a single zero-cost node** breaks weighted shortest-path queries.

Similarly, in an undirected graph, two disconnected components share no edges so **vertex counts per component** are independent. Yet if the problem imposes a **global budget k** to pick k vertices total across all components, you cannot optimize each component independently and sum without coordinating the budget.

Always complete this sentence first: **"This transformation preserves ____."** Until you can fill in a concrete property and prove it, do not reduce the graph.

## 2. Picking the Right Graph Model

A graph can be **undirected** or **directed**:

- **Undirected:** Edge `{u,v}` allows movement from u to v and v to u. Connected components partition V into sets with no edges between distinct sets.
- **Directed:** Arc `u→v` allows one-way movement. Two vertices may have a path from u to v with no return path.
- **Weighted graphs:** Each edge/arc also carries a cost, length, or value. Reductions must account for **weights** whenever optimization depends on them.
- **Simple graphs:** No self-loops and no duplicate copies of the same undirected edge. This matters when counting degrees for 2-core.
- **Multigraphs:** Parallel arcs may exist; SCCs and reachability still work, while path counting or degree calculations require handling multiplicities consistently.

In the demonstration program:

- **The undirected module** deduplicates repeated edges into one edge and **rejects self-loops** to follow the exact simple-graph 2-core definition.
- **The directed module** allows parallel arcs and self-loops since they do not alter reachability; when building the condensation DAG, duplicate arcs between the same two SCCs are merged.
- Vertices are numbered `0..n−1`; examples scan indices ascending for reproducible results.

Never use an ambiguous notion of "connected" on directed graphs: **weak connectivity** and **strong connectivity** are distinct properties. Contracting by weak connectivity can falsely imply "backward traversal is possible."

## 3. First Technique: Undirected Connected-Component Decomposition

In an undirected graph, a **connected component** is a maximal set of vertices such that **every pair in the set is joined by a path**.

Example:

```text
0 --- 1 --- 2      3 --- 4      5

Component 0: {0,1,2}
Component 1: {3,4}
Component 2: {5}
```

No edge connects distinct components, so movement within this graph is independent across components.

### 3.1. Finding Components via BFS/DFS

Idea:

1. Initialize `componentOf[v]=-1` for all vertices.
2. Scan `v` from `0` to `n−1`; if unlabeled, launch BFS from `v`.
3. Every vertex reached by BFS from `v` belongs to **the same component**; assign label `c`.
4. Record component size, then advance to the next unlabeled vertex.

Pseudocode:

```text
components(G):
    id[v] = -1 for all v
    count = 0

    for start = 0..n-1:
        if id[start] != -1:
            continue

        queue = [start]
        id[start] = count
        size = 0

        while queue is not empty:
            u = queue.remove()
            size++
            for each neighbor v of u:
                if id[v] == -1:
                    id[v] = count
                    queue.add(v)

        sizes[count] = size
        count++

    return id, sizes
```

With adjacency lists, building and traversing takes **O(V+E)** time, **O(V+E)** total space including the graph, and **O(V)** auxiliary space for labels and queue.

### 3.2. When Can Components Truly Be Solved Independently?

You can split the problem when **there is no cross-component interaction** and the objective/constraints decompose cleanly.

| Query | How to exploit components? |
| --- | --- |
| Is there a path from s to t in an undirected graph? | If `id[s] != id[t]`, definitely **no path exists** |
| Largest component size? | Take `max(sizes)` |
| How many vertex pairs lie in the **same** component? | Sum `size*(size−1)/2` over components |
| Picking independent per-component answers with additive score | Solve per component and sum, **if no global constraint links them** |
| Minimum edges needed to connect all c components freely | `max(0,c−1)` |
| Path between two vertices in different components | Return "does not exist" without running path search |

**Same-component pairs example:** Given sizes `[3,2,1]`, the number of unordered pairs is:

```text
C(3,2) + C(2,2) + C(1,2)
= 3 + 1 + 0
= 4
```

Running a separate BFS from every vertex to count pairs wastes work; compute directly from component sizes.

### 3.3. When Component Answers Cannot Simply Be Added

If a problem asks to choose **exactly k vertices across the whole graph**, even without edges between components, picking vertices in component A consumes shared budget from B. Solving exactly may require **knapsack-style DP merging component results**.

If edges may be added to link components at **costs depending on which component pair is joined**, the optimal answer is no longer simply `c−1`; `c−1` is only the **minimum edge count**, while minimum cost may require an MST over a component graph weighted by connection costs.

If a query gives source `s` and target `t`, **knowing both share a component** tells you a path exists, not the shortest path. You still must compute distance/path inside that relevant component if details are requested.

## 4. Second Technique: Strongly Connected Components (SCC) in Directed Graphs

In a directed graph, two vertices `u,v` belong to the same **strongly connected component** when:

```text
A path u -> ... -> v exists
AND
A path v -> ... -> u exists
```

This "mutually reachable" relation is an equivalence relation partitioning V into disjoint classes. Each class is a maximal SCC.

Example:

```text
0 -> 1 -> 2 -> 0

0,1,2 belong to one SCC:
every pair reaches one another.
```

Adding arc `2→3` with **no path from 3 back to 0,1,2** places vertex 3 in a separate SCC, even though 0 reaches 3.

### 4.1. Do Not Confuse SCCs with Weakly Connected Components

Consider the graph:

```text
0 -> 1 -> 2
```

Ignoring directions connects all three; that is **one weakly connected component**. Yet in the directed graph, no path goes from 2 back to 1 or 0. Hence there are **three separate SCCs**: `{0}`, `{1}`, `{2}`.

Contracting all three into one vertex via weak connectivity would falsely claim 2 can reach 0. This tiny example shows that **the equivalence relation used for grouping must match the exact property we want to preserve**.

### 4.2. Kosaraju: Finding SCCs with Two DFS Passes

Kosaraju's algorithm executes:

1. On original graph G, run DFS across all vertices and record **finish order**: append a vertex once all its outgoing arcs have been explored.
2. Build the **reversed** graph Gᵀ: every arc `u→v` of G becomes `v→u`.
3. Process vertices in **decreasing finish order**, running DFS on Gᵀ from each unassigned vertex. Each DFS collects **one SCC**.

Pseudocode:

```text
finished = []
visited = false

for v = 0..n-1:
    if not visited[v]:
        DFS_FINISH_G(v):
            visited[v] = true
            for each v -> w:
                if not visited[w]: DFS_FINISH_G(w)
            finished.append(v)

sccOf[v] = -1
sccCount = 0

for v in reverse(finished):
    if sccOf[v] == -1:
        DFS_ASSIGN_ON_REVERSED_GRAPH(v, sccCount)
        sccCount++
```

**Why reverse the graph?** Finish order selects a component from which DFS on the reversed graph **never leaks into an unassigned SCC**. All vertices inside an SCC reach one another both ways, so they stay strongly connected when arcs reverse. Inter-SCC arcs flip direction; finish order ensures we extract each maximal group cleanly.

Two DFS passes and building the transpose take **O(V+E)** time and space with adjacency lists. An alternative is **Tarjan's algorithm**, finding SCCs in one DFS pass via discovery indices and low-link, also in O(V+E).

**Java engineering note:** recursive DFS can trigger `StackOverflowError` on very long chains; the sample program uses recursion for clarity. For graphs with hundreds of thousands of vertices or more, use iterative DFS with an explicit stack.

## 5. Contracting SCCs into a Condensation DAG

Once `sccOf[v]` is known, construct a new graph:

- Each SCC of G becomes **one vertex** of H.
- For each arc `u→v` of G, if `sccOf[u] != sccOf[v]`, add arc `sccOf[u] → sccOf[v]` to H.
- Arcs **lying entirely inside one SCC** are dropped because they do not affect inter-group relationships.
- **Parallel arcs** between the same two SCCs may be merged if only reachability is needed.

Graph H is called the **condensation graph**.

### 5.1. Why Is the Condensation Graph Always a DAG?

Suppose H had a cycle among distinct SCCs:

```text
C1 -> C2 -> ... -> Ck -> C1
```

Every arc between two SCCs represents an actual arc in G; inside each SCC, all vertices reach one another. Thus from any vertex in `C1`, one can traverse through the cycle of clusters and return to `C1`; likewise for all clusters on the cycle. Therefore `C1..Ck` **must actually be mutually strongly connected**, contradicting that they were maximal distinct SCCs.

Hence the condensation graph **contains no directed cycles**. This is a powerful **structural transformation**: from a graph full of cycles, we obtain **a smaller DAG** suitable for topological sorting, DAG DP, or analyzing region-level dependencies.

### 5.2. Reachability Is Preserved Properly

Let `u,v` be original vertices, and `C(u),C(v)` be their SCCs:

```text
u reaches v in G
    if and only if
C(u) reaches C(v) in the condensation DAG.
```

Forward direction: take a path `u→...→v` in G, replace each vertex with its SCC label, and drop intra-SCC steps. This gives a path in H.

Reverse direction: each arc `C_i→C_j` in H comes from a real arc `x→y` in G. Within each SCC, we can walk from the current vertex to `x` and from `y` onward because vertices within an SCC reach each other. Splicing internal segments with inter-SCC arcs constructs a path in G.

If `C(u)=C(v)`, `u` and `v` reach each other directly by the SCC definition.

**What is preserved is path existence, not a specific route or path length.** Reconstructing an actual path requires storing representative inter-SCC arcs and finding paths inside each SCC.

### 5.3. You Cannot "Contract SCC = Zero-Cost Vertex" for Every Problem

Suppose inside an SCC there are multiple routes from an entry vertex to an exit vertex with differing costs. When contracted into one vertex, **the cost of crossing the cluster depends on the entry/exit pair**, not a single constant.

For example, consider two-way arcs between A and B:

```text
A -> B cost 100
B -> A cost 1
```

A and B share one SCC. Contracting them into one vertex with zero internal traversal cost would artificially drop the **weighted shortest path** from A to B by 100 units. Preserving exact costs requires keeping portal-to-portal distances or running shortest paths on the original graph.

Similarly, **path counts**, simple path counts, cycles, reward collection, Hamiltonian paths, and optimization with intra-SCC constraints are **not automatically preserved** by SCC labels alone.

## 6. Directed Graph Example with Multiple SCCs

Consider `n=10`, arcs:

```text
0 -> 1
1 -> 2
2 -> 0       => SCC A = {0,1,2}

2 -> 3
3 -> 4
4 -> 3       => SCC B = {3,4}

4 -> 5
5 -> 6
6 -> 5       => SCC C = {5,6}

6 -> 7
0 -> 7       => SCC D = {7}
7 -> 7       (self-loop inside SCC D)

1 -> 8      => SCC E = {8}
9 -> 7      => SCC F = {9}

2 -> 3      (duplicate arc)
```

The program numbers SCCs **by the smallest vertex index in each group** for deterministic output:

| SCC id | Vertices in group |
| ---: | --- |
| 0 | {0,1,2} |
| 1 | {3,4} |
| 2 | {5,6} |
| 3 | {7} |
| 4 | {8} |
| 5 | {9} |

Label array:

```text
component = [0,0,0,1,1,2,2,3,4,5]
```

Inter-SCC arcs **after deduplicating copies**:

```text
0 -> 1    (2 -> 3)
0 -> 3    (0 -> 7)
0 -> 4    (1 -> 8)
1 -> 2    (4 -> 5)
2 -> 3    (6 -> 7)
5 -> 3    (9 -> 7)
```

Arc `7→7` does not create a self-loop in the condensation DAG; it is dropped as internal to SCC 3. The second `2→3` creates no extra `0→1` arc when only reachability matters.

A topological ordering of the condensation DAG using a min-heap is:

```text
[0,1,2,4,5,3]
```

**Note:** This sequence orders **the SCCs**, not the 10 original vertices; the original graph has cycles and thus **no full topological ordering**. That is why vertex level and cluster level must stay distinct.

### 6.1. Application: Shrinking Region-Level Propagation

Suppose each SCC represents a zone where all tasks/vertices **can mutually affect each other**, and the query asks "which zones can be reached from this zone?" or "how many distinct zones can be affected?". Solving on the condensation DAG simplifies the problem because:

- Vertex count drops from `n` to `c` SCCs.
- No directed cycles remain among groups.
- Groups can be processed in topological order.
- Reachability or dependency metrics can be computed on the DAG when well-defined.

**Never assume every SCC carries weight 1 vertex.** If you need the number of affected original vertices, keep `sizeOfSCC[c]` to convert cluster counts back to vertex counts.

## 7. Third Technique: Keeping Only the `s`-to-`t` "Corridor"

Sometimes a query concerns only **a single source `s` and a single target `t`** in a directed graph. We can prune vertices guaranteed **never to lie on any `s→t` path** using two searches.

Define:

- `fromS[v]`: a directed path exists from `s` to `v` in G.
- `toT[v]`: a directed path exists from `v` to `t` in G.

To compute `fromS`, run BFS/DFS from `s` on the **original graph**.

To compute `toT`, **reverse all arcs** and run BFS/DFS from `t` on the **reversed graph Gᵀ**. In Gᵀ, a path `t→...→v` corresponds exactly to `v→...→t` in G.

Keep vertices:

```text
corridor = {v | fromS[v] && toT[v]}
```

If `t` is not in `fromS`, no path exists from `s` to `t`. If `s=t`, by length-0 convention a path from `s` to `t` exists; additional kept vertices reflect walks **looping back to `s`**, not necessarily belonging to a simple path.

### 7.1. Why Is This Pruning Safe?

Every vertex on an actual `s→t` path is reachable from `s` and can reach `t`. Hence any vertex outside the intersection **cannot appear on any `s→t` path**. Deleting it removes zero valid paths.

This filter preserves **path existence**, preserves all existing `s→t` paths, and shrinks shortest-path inputs once weight/cycle assumptions are respected.

**Caution on the converse:** A vertex reachable from `s` that can also reach `t` **does not necessarily** lie on a **simple** `s→t` path. It definitely lies on an `s→t` **walk** if repeating vertices is allowed, by concatenating an `s→v` path with a `v→t` path; the combined walk may repeat vertices.

### 7.2. Counterexample: "Kept Does Not Mean Guaranteed on a Simple Path"

Arcs:

```text
0 -> 1
1 -> 0
0 -> 2

Source s=0, target t=2.
```

Vertex 1 lies in the corridor because `0→1` and `1→0→2`. Yet any route passing through 1 before reaching 2 must revisit 0, so **no simple `0→2` path passes through 1**. The sole simple path is `0→2`.

Thus the corridor is a **safe superset** of possibly relevant vertices, not an exact detector of vertices appearing on simple source–target paths.

### 7.3. Example Combined with SCCs

On the 10-vertex graph in Section 6, pick `s=0` and `t=7`.

- Vertex 8 is reachable from 0 via `0→1→8` yet **has no path from 8 to 7**, so it is pruned.
- Vertex 9 has path `9→7` yet **is unreachable from 0**, so it is pruned.
- Vertices `0..7` are both reachable from 0 and able to reach 7, so they are kept.

```text
corridor(0,7) = [0,1,2,3,4,5,6,7]
```

Picking `t=8` keeps only SCC `{0,1,2}` and vertex 8 in the corridor:

```text
corridor(0,8) = [0,1,2,8]
```

Two BFS/DFS runs with adjacency lists and the reversed graph cost **O(V+E)** time and **O(V+E)** memory before any heavy optimization runs.

## 8. Fourth Technique: Peeling Degree `< 2` Vertices to Find the 2-Core

In a **simple undirected** graph, the degree of vertex `v` is its number of neighbors. A vertex belonging to a **simple cycle** must have **at least two distinct edges** to two vertices on that cycle: one edge to enter and one to exit around the cycle.

Consequently:

- Degree-0 vertices (isolated) **cannot lie on any cycle**.
- Degree-1 vertices (leaves) **cannot lie on any cycle**.
- After removing those, other vertices may become leaves. We must **peel iteratively**.

What remains when no more vertices can be peeled is the **2-core**: the largest induced subgraph in which every remaining vertex has degree at least 2 within that subgraph.

Pseudocode:

```text
TWO_CORE(G):
    degree[v] = number of neighbors of v
    removed[v] = false

    queue = all v with degree[v] < 2

    while queue is not empty:
        v = queue.remove()
        if removed[v]:
            continue

        removed[v] = true

        for each neighbor u of v:
            if not removed[u]:
                degree[u]--
                if degree[u] < 2:
                    queue.add(u)

    return all v with removed[v] == false
```

No new graph needs to be rebuilt on each removal. Maintaining current degrees and a queue resembles Kahn's indegree loop, except here **edges are undirected** and the peeling condition is `degree<2`.

### 8.1. Why Do All Vertices on Simple Cycles Survive?

Consider a simple cycle C. Each vertex `v` in C has two **distinct neighbors also on C**, so as long as no vertex of C has been removed, the remaining degree of every `v` in C stays at least 2.

Suppose for contradiction a first vertex of C were peeled. Right before it was peeled, all vertices of C were still present, so that vertex had at least two cycle edges, contradicting `degree<2`. Contradiction.

Therefore:

```text
v lies on a simple cycle
    => v belongs to the 2-core.
```

This **necessary condition** makes shrinking safe when searching for **a cycle** or all cycles: removing vertices outside the 2-core **cannot destroy any simple cycle**.

### 8.2. Does the Converse Hold?

**No.** "Being in the 2-core" **does not imply** "lying on a simple cycle."

Look at the "barbell" graph consisting of two triangles joined by a path:

```text
      0
     / \
    1---2---3---4---5---6
                  \   /
                   7

Edges:
(0,1),(1,2),(2,0)
(2,3),(3,4),(4,5)
(5,6),(6,7),(7,5)
```

Every vertex `0..7` has degree at least 2 in the whole graph:

- Both triangles contain simple cycles.
- Vertices 3 and 4 lie on the path joining the triangles, each with degree 2.
- Edges `2–3`, `3–4`, `4–5` are **bridges**: deleting any one increases the number of connected components.

Thus **the 2-core retains both 3 and 4**, even though they **do not belong to any simple cycle**. Finding exact cycle-membership vertices requires further analysis, such as finding bridges; in a simple undirected graph, **an edge lies on a cycle if and only if it is not a bridge**.

### 8.3. Adding a Single-Edge Component

Suppose we add vertices 8 and 9 with edge `8–9`. This separate component has two degree-1 vertices and is peeled away completely. Result:

```text
component sizes = [8,2]
2-core          = [0,1,2,3,4,5,6,7]
```

The 2-core removes parts wholly incapable of holding cycles, yet **does not guarantee every surviving vertex lies on a cycle**.

### 8.4. Never Use 2-Core for Arbitrary Path Problems

Path `0–1–2–3` is a 4-vertex undirected graph. Peeling `degree<2` removes every vertex; the 2-core is empty.

Yet a path from 0 to 3 **still exists**, so using the 2-core for connectivity or shortest paths **breaks the problem**. 2-core is safe only when the target property to preserve is **cycles**, or when a problem is proven to depend solely on that core.

## 9. Reduction via Bridges and Articulation Points

Beyond the three main algorithms, two other structures decompose undirected graphs:

- **Bridge:** An edge whose removal **increases the number of connected components**.
- **Articulation point:** A vertex whose removal **increases the number of connected components** among remaining vertices.

Bridges and articulation points can be found via DFS with discovery times and `low` values in **O(V+E)**. They reveal bottlenecks, partition graphs into **biconnected blocks**, or build a **bridge tree / block-cut tree** to answer queries on a simpler tree structure.

### When Is This Useful?

If you need to know whether losing a link disconnects a network, bridges answer directly. If you need vertices through which all communication between two regions must pass, articulation points give the structure.

Note, however, that blocks split at an articulation point still **share boundary vertices**. Optimizing each block independently and summing may double-count state at articulation points or miss boundary compatibility constraints. Algorithms on a block-cut tree typically need **interface state** (whether the cut vertex was chosen, connection cost, etc.).

**Takeaway:** Finding a structural decomposition does not automatically mean answers add cleanly. Write down the exact shared constraints and how partial solutions merge across boundaries.

## 10. Table for Selecting the Right Graph Reduction

| Goal | Structure to exploit | What is preserved | Warning |
| --- | --- | --- | --- |
| Test whether two vertices are connected (undirected) | Connected components | Mutual reachability | Does not return path costs |
| Sum independent per-component values | Connected components | Partitions problem into groups | Check for global budgets/constraints |
| Query directed reachability with many cycles | SCC + condensation DAG | Group-to-group reachability | Costs/path counts are not auto-preserved |
| Order dependencies across regions with internal cycles | SCC + DAG topo sort | Order **among SCCs**, not individual original vertices | Internal SCCs contain cycles |
| Queries restricted from s to t | `Reachable-from-s ∩ can-reach-t` | Drops no real `s→t` path | Corridor may hold nodes off simple paths |
| Find a simple cycle in simple undirected graph | 2-core peeling | Retains all simple cycles | 2-core may retain non-cycle vertices |
| Identify bottleneck edges | Bridges | Edges whose removal splits components | Never replace with simple degree checks |
| Split at vertex bottlenecks | Articulation / block-cut tree | Structure joined at boundary vertices | Must track interface state |
| Count paths or find minimum-cost paths | Model-dependent, often needs extra data | Only use reductions proven to keep values | Never assign SCCs "cost 0" blindly |

**Clues in problem statements:** phrases like "independent," "no connections between," "mutually reachable," "dependency groups," "only vertices reachable from s that can reach t," or "cycles" signal checking components, SCCs, corridors, or 2-core **before picking a heavy optimizer**.

## 11. A Structured Solving Workflow

Suppose a problem asks a question on a large graph. A safe workflow:

1. **Lock down direction and weights:** Directed or undirected? Parallel edges, self-loops, negative weights? 0-based or 1-based input?
2. **Write the correctness condition:** Must every vertex be considered, or just an `s,t` pair? Simple cycle, simple path, count, cost, or existence?
3. **Inspect connected/weak components if undirected:** Are components without the source irrelevant?
4. **Compute SCCs if directed and cyclic:** Can SCCs contract into a DAG when the query depends on group reachability?
5. **Filter corridor if `s,t` exist:** Run forward/reverse reachability and keep only vertices that can lie on an `s→t` walk.
6. **Peel 2-core if only simple cycles in simple undirected graphs matter:** Never apply to general path problems.
7. **Save mappings and boundary data:** `componentOf`, SCC sizes, inter-cluster arcs, source/target nodes, and any required internal weights.
8. **Run the core algorithm on the smaller structure:** DFS/BFS, topo DP, combinatorial search, shortest paths, or specialized solver.
9. **Verify equivalence:** Compare small cases against a direct unreduced solver.
10. **Reconstruct answers if needed:** Never output an SCC topological order as if it were a vertex topological order.

**Not every step is needed every time.** Apply a step only when it genuinely helps and **preserves the problem's objective**. On tiny graphs, running Kosaraju + condensation can take more code than a direct BFS.

## 12. Complete Java 17+ Program for Three Reductions

The program includes:

- `analyzeUndirected(n,edges)`: finds connected components via BFS, records sizes, and computes the 2-core by peeling vertices with `degree<2`.
- `analyzeDirected(n,arcs)`: finds SCCs via Kosaraju, numbers SCCs by **smallest vertex**, builds the condensation DAG with duplicate arcs merged, and finds the **DAG's topological order** using a min-heap.
- `sourceTargetCorridor(n,arcs,s,t)`: intersects vertices reachable from `s` with vertices that can reach `t` via the reversed graph.

For runnable, reproducible output, the code uses:

- `HashSet<Long>` to deduplicate repeated undirected edges before counting degrees.
- `TreeSet<Long>` to sort/deduplicate inter-SCC arcs by `(from, to)` index pair.
- `PriorityQueue<Integer>` to produce deterministic topological order picking the smallest ready SCC ID.
- Two **recursive** DFS passes in Kosaraju; very deep graphs need iterative DFS to avoid JVM stack limits.
- Freshly allocated arrays and edge lists without mutating input arrays.

**API rules:**

- `n≥0`; when `n=0`, analysis returns empty arrays.
- Every edge/arc must have two valid indices in `[0,n−1]`.
- The undirected analyzer accepts only **simple graphs**, merging duplicate edges and rejecting self-loops.
- The directed analyzer allows self-loops and parallel arcs; they do not change the SCC partition.
- The corridor method requires valid vertices `s` and `t`, so when `n=0` no valid query vertices exist.
- SCCs can be numbered in multiple ways; the program normalizes by **smallest vertex index**, without inferring topological order directly from IDs.

Save as **`GraphStructureReductionDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.TreeSet;

public class GraphStructureReductionDemo {
    record UndirectedReport(int[] component,
                            int[] sizes,
                            int[] twoCore) {}

    record DirectedReport(int count,
                          int[] component,
                          int[][] dagEdges,
                          int[] topo) {}

    private static void checkN(int n) {
        if (n < 0) {
            throw new IllegalArgumentException(
                    "n must be nonnegative");
        }
    }

    private static void checkVertex(int n, int v) {
        if (v < 0 || v >= n) {
            throw new IllegalArgumentException(
                    "vertex index out of range");
        }
    }

    private static void checkEdge(int n, int[] edge) {
        if (edge == null || edge.length != 2) {
            throw new IllegalArgumentException(
                    "each edge must contain two vertices");
        }
        checkVertex(n, edge[0]);
        checkVertex(n, edge[1]);
    }

    // Connected components + 2-core of a SIMPLE UNDIRECTED graph.
    static UndirectedReport analyzeUndirected(
            int n, int[][] edges) {
        checkN(n);
        Objects.requireNonNull(
                edges, "edges must not be null");

        List<List<Integer>> adj = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            adj.add(new ArrayList<>());
        }

        Set<Long> seenEdges = new HashSet<>();
        for (int[] edge : edges) {
            checkEdge(n, edge);
            int a = edge[0];
            int b = edge[1];

            if (a == b) {
                throw new IllegalArgumentException(
                        "self-loop not allowed in simple graph");
            }
            int lo = Math.min(a, b);
            int hi = Math.max(a, b);
            long key = (long) lo * n + hi;

            // {a,b} and {b,a} represent the same edge.
            if (seenEdges.add(key)) {
                adj.get(a).add(b);
                adj.get(b).add(a);
            }
        }

        int[] component = new int[n];
        Arrays.fill(component, -1);
        List<Integer> sizes = new ArrayList<>();

        for (int start = 0; start < n; start++) {
            if (component[start] != -1) {
                continue;
            }

            int id = sizes.size();
            int size = 0;
            ArrayDeque<Integer> q = new ArrayDeque<>();
            component[start] = id;
            q.addLast(start);

            while (!q.isEmpty()) {
                int u = q.removeFirst();
                size++;

                for (int v : adj.get(u)) {
                    if (component[v] == -1) {
                        component[v] = id;
                        q.addLast(v);
                    }
                }
            }
            sizes.add(size);
        }

        int[] degree = new int[n];
        boolean[] removed = new boolean[n];
        ArrayDeque<Integer> peel = new ArrayDeque<>();

        for (int v = 0; v < n; v++) {
            degree[v] = adj.get(v).size();
            if (degree[v] < 2) {
                peel.addLast(v);
            }
        }

        while (!peel.isEmpty()) {
            int v = peel.removeFirst();
            if (removed[v]) {
                continue;
            }
            removed[v] = true;

            for (int u : adj.get(v)) {
                if (!removed[u]) {
                    degree[u]--;
                    if (degree[u] < 2) {
                        peel.addLast(u);
                    }
                }
            }
        }

        int[] sizeArray = new int[sizes.size()];
        for (int i = 0; i < sizes.size(); i++) {
            sizeArray[i] = sizes.get(i);
        }

        int keep = 0;
        for (boolean r : removed) {
            if (!r) {
                keep++;
            }
        }
        int[] core = new int[keep];
        for (int v = 0, p = 0; v < n; v++) {
            if (!removed[v]) {
                core[p++] = v;
            }
        }

        return new UndirectedReport(
                component, sizeArray, core);
    }

    private static void finishDfs(
            int u, List<List<Integer>> graph,
            boolean[] seen, List<Integer> finished) {
        seen[u] = true;
        for (int v : graph.get(u)) {
            if (!seen[v]) {
                finishDfs(v, graph, seen, finished);
            }
        }
        finished.add(u);
    }

    private static void assignDfs(
            int u, List<List<Integer>> reverse,
            int[] rawComponent, int id) {
        rawComponent[u] = id;
        for (int v : reverse.get(u)) {
            if (rawComponent[v] == -1) {
                assignDfs(v, reverse, rawComponent, id);
            }
        }
    }

    // Kosaraju + SCC contraction into condensation DAG.
    static DirectedReport analyzeDirected(
            int n, int[][] arcs) {
        checkN(n);
        Objects.requireNonNull(arcs, "arcs must not be null");

        List<List<Integer>> out = new ArrayList<>();
        List<List<Integer>> reverse = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            out.add(new ArrayList<>());
            reverse.add(new ArrayList<>());
        }
        for (int[] arc : arcs) {
            checkEdge(n, arc);
            int u = arc[0];
            int v = arc[1];
            out.get(u).add(v);
            reverse.get(v).add(u);
        }

        boolean[] seen = new boolean[n];
        List<Integer> finished = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            if (!seen[v]) {
                finishDfs(v, out, seen, finished);
            }
        }

        int[] rawComponent = new int[n];
        Arrays.fill(rawComponent, -1);
        int count = 0;

        for (int j = finished.size() - 1; j >= 0; j--) {
            int v = finished.get(j);
            if (rawComponent[v] == -1) {
                assignDfs(
                        v, reverse, rawComponent, count);
                count++;
            }
        }

        // Normalize SCC ID by each SCC's smallest vertex.
        int[] smallest = new int[count];
        Arrays.fill(smallest, Integer.MAX_VALUE);
        for (int v = 0; v < n; v++) {
            int id = rawComponent[v];
            smallest[id] = Math.min(smallest[id], v);
        }

        Integer[] oldIds = new Integer[count];
        for (int i = 0; i < count; i++) {
            oldIds[i] = i;
        }
        Arrays.sort(oldIds,
                Comparator.comparingInt(id -> smallest[id]));

        int[] renumber = new int[count];
        for (int i = 0; i < count; i++) {
            renumber[oldIds[i]] = i;
        }

        int[] component = new int[n];
        for (int v = 0; v < n; v++) {
            component[v] = renumber[rawComponent[v]];
        }

        // Encode DAG edges as (from * count + to)
        // to deduplicate and sort by index pair.
        TreeSet<Long> encoded = new TreeSet<>();
        for (int[] arc : arcs) {
            int a = component[arc[0]];
            int b = component[arc[1]];
            if (a != b) {
                encoded.add((long) a * count + b);
            }
        }

        int[][] dagEdges = new int[encoded.size()][2];
        int index = 0;
        for (long key : encoded) {
            dagEdges[index][0] = (int) (key / count);
            dagEdges[index][1] = (int) (key % count);
            index++;
        }

        List<List<Integer>> dagOut = new ArrayList<>();
        int[] indegree = new int[count];
        for (int i = 0; i < count; i++) {
            dagOut.add(new ArrayList<>());
        }
        for (int[] edge : dagEdges) {
            dagOut.get(edge[0]).add(edge[1]);
            indegree[edge[1]]++;
        }

        PriorityQueue<Integer> ready = new PriorityQueue<>();
        for (int i = 0; i < count; i++) {
            if (indegree[i] == 0) {
                ready.add(i);
            }
        }

        int[] topo = new int[count];
        int p = 0;
        while (!ready.isEmpty()) {
            int u = ready.remove();
            topo[p++] = u;
            for (int v : dagOut.get(u)) {
                indegree[v]--;
                if (indegree[v] == 0) {
                    ready.add(v);
                }
            }
        }
        if (p != count) {
            throw new AssertionError(
                    "condensation graph must be a DAG");
        }

        return new DirectedReport(
                count, component, dagEdges, topo);
    }

    private static boolean[] reachable(
            List<List<Integer>> adj, int start) {
        int n = adj.size();
        boolean[] seen = new boolean[n];
        ArrayDeque<Integer> q = new ArrayDeque<>();
        seen[start] = true;
        q.addLast(start);

        while (!q.isEmpty()) {
            int u = q.removeFirst();
            for (int v : adj.get(u)) {
                if (!seen[v]) {
                    seen[v] = true;
                    q.addLast(v);
                }
            }
        }
        return seen;
    }

    // Filter vertices in the intersection of "reachable from s"
    // and "can reach t" on a DIRECTED graph.
    static int[] sourceTargetCorridor(
            int n, int[][] arcs, int source, int target) {
        checkN(n);
        checkVertex(n, source);
        checkVertex(n, target);
        Objects.requireNonNull(
                arcs, "arcs must not be null");

        List<List<Integer>> out = new ArrayList<>();
        List<List<Integer>> reverse = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            out.add(new ArrayList<>());
            reverse.add(new ArrayList<>());
        }
        for (int[] arc : arcs) {
            checkEdge(n, arc);
            out.get(arc[0]).add(arc[1]);
            reverse.get(arc[1]).add(arc[0]);
        }

        boolean[] fromSource = reachable(out, source);
        boolean[] toTarget = reachable(reverse, target);

        int length = 0;
        for (int v = 0; v < n; v++) {
            if (fromSource[v] && toTarget[v]) {
                length++;
            }
        }
        int[] kept = new int[length];
        for (int v = 0, i = 0; v < n; v++) {
            if (fromSource[v] && toTarget[v]) {
                kept[i++] = v;
            }
        }
        return kept;
    }

    static void showUndirected(
            String title, int n, int[][] edges) {
        UndirectedReport r = analyzeUndirected(n, edges);
        System.out.println(title
                + ": components=" + r.sizes().length
                + ", id=" + Arrays.toString(r.component())
                + ", sizes=" + Arrays.toString(r.sizes())
                + ", 2core=" + Arrays.toString(r.twoCore()));
    }

    static void showDirected(
            String title, int n, int[][] arcs) {
        DirectedReport r = analyzeDirected(n, arcs);
        System.out.println(title
                + ": scc=" + r.count()
                + ", id=" + Arrays.toString(r.component())
                + ", dagEdges=" + Arrays.deepToString(r.dagEdges())
                + ", topo=" + Arrays.toString(r.topo()));
    }

    static void showCorridor(
            String title, int n, int[][] arcs,
            int source, int target) {
        System.out.println(title
                + ": corridor=" + Arrays.toString(
                        sourceTargetCorridor(
                                n, arcs, source, target)));
    }

    public static void main(String[] args) {
        int[][] barbell = {
                {0, 1}, {1, 2}, {2, 0},
                {2, 3}, {3, 4}, {4, 5},
                {5, 6}, {6, 7}, {7, 5},
                {8, 9}
        };

        int[][] mainArcs = {
                {0, 1}, {1, 2}, {2, 0},
                {2, 3}, {3, 4}, {4, 3},
                {4, 5}, {5, 6}, {6, 5},
                {6, 7}, {0, 7}, {1, 8},
                {9, 7}, {7, 7}, {2, 3}
        };

        showUndirected("Barbell with tail", 10, barbell);
        showUndirected("Path", 4,
                new int[][]{{0, 1}, {1, 2}, {2, 3}});
        showUndirected("Duplicate triangle", 3,
                new int[][]{
                        {0, 1}, {0, 1}, {1, 2}, {2, 0}});
        showUndirected("Undirected empty", 0, new int[0][]);

        showDirected("Directed SCC", 10, mainArcs);
        showDirected("Directed DAG", 4,
                new int[][]{
                        {0, 2}, {1, 2}, {2, 3}});
        showDirected("Self-loop", 3,
                new int[][]{
                        {0, 1}, {1, 0}, {2, 2}});
        showDirected("Directed empty", 0, new int[0][]);

        showCorridor("Corridor 0->7",
                10, mainArcs, 0, 7);
        showCorridor("Corridor 0->8",
                10, mainArcs, 0, 8);
        showCorridor("Walk not simple", 3,
                new int[][]{
                        {0, 1}, {1, 0}, {0, 2}},
                0, 2);

        try {
            analyzeUndirected(2,
                    new int[][]{{0, 0}});
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad undirected loop: " + ex.getMessage());
        }

        try {
            analyzeDirected(3,
                    new int[][]{{0, 3}});
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad endpoint: " + ex.getMessage());
        }

        try {
            sourceTargetCorridor(
                    0, new int[0][], 0, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad corridor source: " + ex.getMessage());
        }

        try {
            analyzeUndirected(3,
                    new int[][]{{0}});
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad edge shape: " + ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac GraphStructureReductionDemo.java
java GraphStructureReductionDemo
```

**Exact stdout:**

```text
Barbell with tail: components=2, id=[0, 0, 0, 0, 0, 0, 0, 0, 1, 1], sizes=[8, 2], 2core=[0, 1, 2, 3, 4, 5, 6, 7]
Path: components=1, id=[0, 0, 0, 0], sizes=[4], 2core=[]
Duplicate triangle: components=1, id=[0, 0, 0], sizes=[3], 2core=[0, 1, 2]
Undirected empty: components=0, id=[], sizes=[], 2core=[]
Directed SCC: scc=6, id=[0, 0, 0, 1, 1, 2, 2, 3, 4, 5], dagEdges=[[0, 1], [0, 3], [0, 4], [1, 2], [2, 3], [5, 3]], topo=[0, 1, 2, 4, 5, 3]
Directed DAG: scc=4, id=[0, 1, 2, 3], dagEdges=[[0, 2], [1, 2], [2, 3]], topo=[0, 1, 2, 3]
Self-loop: scc=2, id=[0, 0, 1], dagEdges=[], topo=[0, 1]
Directed empty: scc=0, id=[], dagEdges=[], topo=[]
Corridor 0->7: corridor=[0, 1, 2, 3, 4, 5, 6, 7]
Corridor 0->8: corridor=[0, 1, 2, 8]
Walk not simple: corridor=[0, 1, 2]
Bad undirected loop: self-loop not allowed in simple graph
Bad endpoint: vertex index out of range
Bad corridor source: vertex index out of range
Bad edge shape: each edge must contain two vertices
```

### Explaining Notable Results

**Barbell with tail:** The graph has two undirected components of sizes 8 and 2. Vertices 8 and 9 form an isolated edge and are peeled from the 2-core since both have degree 1. Bridge-path vertices 3 and 4 survive in the 2-core despite **not lying on any simple cycle**.

**Path:** All four vertices are connected yet the 2-core is empty, proving **2-core does not preserve connectivity or paths**.

**Duplicate triangle:** Edge `{0,1}` appears twice in the input, yet is normalized to one edge before counting degrees; thus the three vertices form a proper triangle with no fake "2-edge cycle" from duplicate counting.

**Directed SCC:** Contracts 10 vertices into six SCCs. Inter-cluster arcs form a DAG with topological order `[0,1,2,4,5,3]`. SCC 3 contains vertex 7 with a self-loop, yet **the condensation DAG has no self-loop**. This illustrates internal cycles collapsing while keeping label information about "mutually reachable groups."

**Directed DAG:** Every vertex is its own SCC because the original graph is already acyclic. SCC contraction reduces zero vertices; in this case it offers no size reduction.

**Self-loop:** SCC `{2}` stays a lone vertex despite loop `2→2`; SCC `{0,1}` has two mutually reachable vertices. The condensation DAG has no arcs between the two SCCs.

**Corridor `0→7`:** Prunes vertex 8 (cannot reach 7) and vertex 9 (unreachable from 0) without losing any `0→7` path.

**Corridor `0→8`:** Keeps only vertices `0,1,2,8`; SCC `{0,1,2}` allows looping around without forcing every vertex of the SCC onto a simple path to 8.

**Walk not simple:** Vertex 1 lies in the corridor because walk `0→1→0→2` exists, yet no **simple** `0→2` path passes through 1.

**Input errors:** Undirected module rejects self-loops; directed module rejects out-of-range vertices; corridor on an empty graph has no valid source; every edge must contain exactly two vertices.

### Optimization Level and Implementation Cost

All three underlying algorithms—**component BFS**, **Kosaraju**, and **2-core peeling**—have linear **O(V+E)** core bounds on adjacency lists. The program adds extra steps for **deterministic output**, raising the directed branch's cost:

- Normalizing SCC IDs by smallest vertex: sorting `c` groups takes O(c log c).
- Deduplicating/sorting condensation arcs via `TreeSet<Long>`: O(E log(E+1)) loosely.
- Computing topological order via min-heap: O(c log(c+1)+E_c), where E_c is the condensation arc count.
- Undirected deduplication via `HashSet` runs in **expected** O(V+E) time and O(V+E) space.

Therefore **never claim this exact program is strictly O(V+E) worst-case**: output normalization sorting introduces log factors. Dropping stable SCC IDs and sorted DAG arcs by using hash sets and FIFO topological sort achieves **expected** O(V+E) complexity.

**Memory** across core structures is O(V+E), covering original/reversed graphs, component arrays, edge sets, queues, and recursion stacks. For very deep graphs, switching to iterative DFS is essential due to JVM stack limits.

## 13. How to Test Graph Reductions

A reduction program can compile cleanly while **breaking the property it is supposed to preserve**. Test not only ID array shapes, but also **mathematical invariants**.

### 13.1. Testing Undirected Components

For every pair `u,v` in small graphs:

```text
component[u] == component[v]
    if and only if
an undirected path exists from u to v.
```

Direct BFS from every vertex serves as an oracle on small graphs. Every vertex must receive a valid label; the sum of sizes must equal `n`; component labels must partition vertices without overlap.

### 13.2. Testing SCCs

For small directed graphs, compute reachability via per-vertex BFS or a transitive closure matrix:

```text
sccOf[u] == sccOf[v]
    iff
reachable(u,v) AND reachable(v,u)
```

Also verify every arc of the condensation DAG joins distinct clusters, contains no self-loops, and admits a complete topological ordering of all SCCs.

### 13.3. Testing Corridors

Compare results against two independently computed reachability arrays. Every kept vertex must satisfy both directions; every pruned vertex must fail at least one direction. Specifically test vertices **only reachable from `s`**, vertices **only able to reach `t`**, isolated vertices, `s=t`, and graphs with no `s→t` path.

### 13.4. Testing 2-Core

After peeling:

- Every surviving vertex has **at least two surviving neighbors**.
- Every vertex belonging to any **simple cycle** of the original graph must remain in the core.
- A forest (acyclic graph) must yield an empty 2-core.
- Components connecting two cycles via a bridge path may still contain vertices outside cycles; that is **not** a bug.

For tiny `n`, enumerate simple cycles by brute force and verify "in a cycle ⇒ kept." Never test the converse "kept ⇒ in a cycle," because that converse is false.

### 13.5. Testing Java Outputs

For the listed tests:

- `Barbell with tail` must return component sizes `[8,2]` and 2-core `0..7`.
- `Directed SCC` must yield **six groups** and a DAG topological order covering all six IDs.
- `Corridor 0→7` drops precisely `8,9`.
- `Walk not simple` keeps `1` even though no simple path crosses it.
- `n=0` is supported in component and SCC analysis, while corridor rejects `n=0` for lacking a valid source.
- Duplicate undirected edges do not inflate degrees, and parallel directed arcs leave SCCs unchanged.

Fuzzing many small random graphs—including directed self-loops, disconnected components, and duplicate edges—quickly catches labeling bugs, reversed arcs, and wrong degree updates.

## 14. When Do Reductions Help Greatly and When Do They Not?

Reductions pay off when:

- A graph has **many small components** while queries touch only one component.
- A graph has **dense cycles inside large SCCs** yet only inter-SCC relationships matter.
- Source `s` and target `t` lie in a **narrow corridor** while most vertices are dead ends unable to reach `t`.
- An undirected simple-cycle search runs on a graph full of **dangling trees, leaves, and non-cycle branches**.
- Many queries run repeatedly, justifying structural preprocessing for fast per-query answers.

Reductions may not be worthwhile when:

- All vertices already form one component, one giant SCC, or one giant 2-core, yielding negligible shrinkage.
- The direct algorithm already runs once in O(V+E); SCC preprocessing plus contraction adds constant-factor overhead.
- Every query has a different `s,t` pair; running per-query corridor filtering costs O(V+E) per query unless paired with better preprocessing.
- Output requires explicit vertex-level paths, vertex orderings, or detailed vertex costs; solution reconstruction complicates the pipeline.
- The reduction preserves a different property than the objective; in that case **never apply it, regardless of how much time it saves**.

What you want to optimize is not just remaining vertex count, but **total effort across proving, implementing, and reconstructing answers** compared to solving directly.

## 15. Common Pitfalls

1. **Using undirected connected components for directed graphs.** Weakly connected vertices need not reach each other in both directions.
2. **Confusing SCCs with weakly connected components.** Merge two vertices only when reachable **in both directions**.
3. **Contracting SCCs and setting all internal traversal costs to 0.** Breaks weighted shortest paths.
4. **Contracting SCCs and discarding group sizes when counting original vertices.** Counting `c` SCCs is not counting `n` vertices.
5. **Adding intra-SCC arcs into the condensation DAG.** Creates self-loops and destroys DAG structure.
6. **Failing to merge parallel condensation arcs when arc counts or multiplicity-sensitive indegrees matter.** Clarify whether reachability or arc multiplicity is needed.
7. **Assuming SCC IDs are automatically a topological order.** IDs come from algorithm numbering and usually are not topological; run a topological sort if needed.
8. **Printing a condensation topological order as a vertex topological order.** Cyclic original graphs have no full vertex topological order.
9. **Running Kosaraju pass 2 on the original graph instead of the reversed graph.** Falsely merges SCCs.
10. **Scanning finish order ascending instead of descending in pass 2.** Leaks across SCC boundaries.
11. **Forgetting to traverse edgeless vertices.** Isolated vertices are still components and singleton SCCs.
12. **Not marking `visited` when enqueuing in BFS.** Enqueues the same vertex repeatedly, corrupting component sizes.
13. **Not normalizing undirected edges `{u,v}` and `{v,u}`.** Double-counting degrees creates fake 2-cores.
14. **Allowing self-loops in simple-graph degree formulas without convention.** Self-loops add 2 in multigraphs and mislead 2-core/simple-cycle checks.
15. **Peeling initial leaves only once.** Removing leaves turns other vertices into leaves; iterate until convergence.
16. **Peeling only `degree=1` while skipping `degree=0`.** Isolated vertices must be excluded from the 2-core.
17. **Assuming every vertex surviving in the 2-core lies on a simple cycle.** Barbells have bridge paths with non-cycle vertices still in the 2-core.
18. **Using 2-core to answer shortest paths or connectivity.** A plain path graph peels away completely.
19. **Finding corridors via two forward BFS passes from `s` and `t`.** Reaching `t` from `v` requires BFS from `t` on the **reversed graph**.
20. **Confusing reachable-from-`s` with can-reach-`t`.** Lying on an `s→t` walk requires **both**.
21. **Assuming every corridor vertex lies on a simple `s→t` path.** Only a walk through it is guaranteed; vertices may have to repeat.
22. **Mishandling `s=t`.** A length-0 path already satisfies reachability by standard convention.
23. **Deleting vertices of another component when a global budget constraint exists.** Components still compete for shared budget.
24. **Summing per-component answers when the objective is non-additive.** Budget DP or boundary state merging may be required.
25. **Treating bridges and articulation points identically.** Bridges are edges, articulation points are vertices; deletion behavior differs.
26. **Splitting at articulation points and ignoring boundary state.** Blocks share articulation vertices and risk double-counting if summed blindly.
27. **Claiming SCC contraction always shrinks the graph.** If the input is already a DAG, every vertex stays its own SCC.
28. **Discarding the `componentOf` mapping.** Prevents answering original-vertex queries or reconstructing solutions.
29. **Omitting representative arcs between SCCs when path reconstruction is required.** Knowing a condensation arc exists doesn't identify which original `u→v` arc was used.
30. **Applying unweighted reductions to weighted graphs while dropping needed weights.** Preserving reachability does not preserve total cost.
31. **Claiming code using `TreeSet`/`PriorityQueue` is still O(V+E) worst-case.** Output-stabilizing sorting adds log overhead.
32. **Using deep recursive DFS without considering JVM stack overflow.** Use iterative DFS for large inputs.
33. **Failing to validate vertex indices and edge shapes.** Out-of-bounds indices cause memory errors or corrupted data.
34. **Counting components via unvisited vertices after DFS without properly resetting `visited`.**
35. **Deduplicating parallel edges in one step while keeping them in another.** Keep degree, indegree, and reachability conventions consistent.
36. **Thinking "shrinking" always means deleting vertices.** Sometimes switching to a component DAG or component labels speeds up queries.
37. **Reporting a cycle merely because the condensation has many arcs.** Condensation is always a DAG even when G has internal cycles.
38. **Using SCC count as the undirected connected-component count of a directed graph.** Those are different concepts.
39. **Computing pairs in a component by adding raw sizes directly.** For a component of size `s`, unordered pairs equal `s(s−1)/2`.
40. **Forgetting to reconstruct an explicit vertex path when requested.** A sequence of SCC IDs is not an original-vertex route.

## 16. Self-Check Exercises with Answers

**Exercise 1.** An undirected graph has three components of sizes 3, 2, 1. How many unordered vertex pairs share a component?

**Answer:** `C(3,2)+C(2,2)+C(1,2)=3+1+0=`**`4`**.

**Exercise 2.** An undirected graph has `c=5` components and any edges may be added freely. What is the minimum number of edges to make it connected?

**Answer:** **`4`**, because each edge added between two components reduces the component count by at most 1, and four edges suffice to link five components sequentially.

**Exercise 3.** Given directed graph `0→1→2`, how many SCCs exist?

**Answer:** **`3`**. There is no path from 2 back to 1 or 0, so each vertex is its own SCC despite forming one weakly connected component.

**Exercise 4.** Given directed cycle `0→1→2→0`, how many SCCs exist?

**Answer:** **`1`**, consisting of `{0,1,2}`, since every vertex reaches every other along the cycle.

**Exercise 5.** Why is the SCC condensation graph always acyclic?

**Answer:** A cycle among SCCs would allow every group on the cycle to traverse through the others and return, forcing them into one larger strongly connected component and contradicting SCC maximality.

**Exercise 6.** In the directed `n=10` example from Section 6, what SCC ID do vertices 5 and 6 receive in the code?

**Answer:** ID **`2`**, because SCCs are normalized by the smallest vertex index in each group.

**Exercise 7.** How many vertices and distinct arcs does the condensation DAG of the `n=10` example have?

**Answer:** **`6` vertices** and **`6` arcs**: `(0,1),(0,3),(0,4),(1,2),(2,3),(5,3)`.

**Exercise 8.** Does a self-loop on an original vertex inside an SCC create a self-loop in the condensation graph?

**Answer:** No. Intra-SCC arcs are dropped when building condensation so H stays a DAG. The self-loop in G still matters if the query asks about cycles in the original graph.

**Exercise 9.** In a directed graph, how do you filter out vertices guaranteed not to lie on any path from `s` to `t`?

**Answer:** BFS/DFS from `s` on G computes `fromS`; BFS/DFS from `t` on reversed graph Gᵀ computes `toT`; keep vertices `v` with `fromS[v] && toT[v]`.

**Exercise 10.** In the `s=0, t=7` example, why are 8 and 9 removed?

**Answer:** 8 is reachable from 0 yet cannot reach 7; 9 can reach 7 yet is unreachable from 0. Neither can lie on a `0→7` path.

**Exercise 11.** Given arcs `0→1, 1→0, 0→2`, does vertex 1 belong to `corridor(0,2)`? Does it lie on a simple `0→2` path?

**Answer:** Yes, it belongs to the corridor via walk `0→1→0→2`. No **simple** path passes through 1 because reaching 2 requires returning to 0.

**Exercise 12.** What is the 2-core of an undirected tree with at least one edge?

**Answer:** **Empty.** Every finite tree has leaves; peeling leaves iteratively leaves zero vertices. No cycles exist to retain.

**Exercise 13.** Which vertices make up the 2-core of an undirected triangle?

**Answer:** All three vertices. Each has degree 2 in the subgraph and survives peeling.

**Exercise 14.** Why does the 2-core of the barbell retain vertices 3 and 4 even though neither lies on a cycle?

**Answer:** Both vertices on the bridge path have degree 2, so neither is peeled; yet the connecting edges are bridges outside any simple cycle. The 2-core is a **superset** of cycle vertices, not identical to them.

**Exercise 15.** If a problem only asks for a path from 0 to 3 on graph `0–1–2–3`, can we delete everything outside the 2-core?

**Answer:** No. The path's 2-core is empty even though a path from 0 to 3 exists. That filter does not preserve path existence.

**Exercise 16.** Given disconnected components and a global budget of `k` choices, can we simply sum optimal answers from each component independently?

**Answer:** Not necessarily. You must allocate `k` across components, typically combining component options via DP or another method respecting the global constraint.

**Exercise 17.** Must two vertices `u,v` in the same SCC always have shortest distance 0?

**Answer:** No. Mutual membership only guarantees **paths exist in both directions**. Lengths/costs may be positive, unequal, or direction-dependent; assigning cost 0 internally when contracting SCCs breaks general shortest paths.

**Exercise 18.** What is Kosaraju's complexity? Why does the demo code incur extra log overhead when printing condensation?

**Answer:** Two DFS passes and reversing the graph take O(V+E). The code also sorts SCC labels and uses `TreeSet`/`PriorityQueue` for stable output, adding O(c log c) and O(E log E) coarsely.

**Exercise 19.** Why doesn't the parallel arc `(2,3)` in the directed example increase the distinct condensation arc count?

**Answer:** Both copies represent the same relation from SCC 0 to SCC 1. Since the code tracks **existence of inter-group links**, `TreeSet` merges them into one arc `(0,1)`. If **original arc multiplicity** is needed, store counts explicitly.

**Exercise 20.** How do you verify an SCC mapping on a small `n` graph?

**Answer:** Compute reachability from every vertex. For all `u,v`, `sccOf[u]==sccOf[v]` must hold **if and only if** `u` reaches `v` and `v` reaches `u`. Also verify the condensation has no cycles.

**Exercise 21.** Why can't we deduce a vertex-level topological order from an SCC topological order?

**Answer:** The original graph may contain cycles internal to each SCC. An SCC topological order orders **groups** along inter-group arcs without resolving cyclic conflicts inside original cycles.

**Exercise 22.** What information must a good reduction retain to reconstruct solutions?

**Answer:** Original-to-group mapping, vertices in each group, representative inter-group arcs if needed, relevant boundary weights/nodes, and the exact invariant preserved.

## Key Takeaways

**Using graph structure to shrink a problem** means applying a transformation **faithful to the query** before running a heavy solver. Undirected graphs split into **connected components** to limit search scope or solve independently when constraints separate. Directed graphs contract **SCCs** into a **condensation DAG** preserving group reachability and enabling topological dependency processing. Single-pair **`s`-to-`t`** queries can discard vertices outside `reachableFrom(s)∩canReach(t)`, forming a safe superset of source–target walks. For **simple cycles** in simple undirected graphs, peeling `degree<2` yields the **2-core** without losing any cycle.

Connected components, Kosaraju, corridors, and 2-core peeling all have **O(V+E)** algorithmic cores on adjacency lists. Sorting labels or arcs for deterministic output adds log overhead. Most importantly: **prove that the reduction preserves the exact property or objective value asked by the problem**. Never equate "same SCC" with "zero-cost path," "in 2-core" with "on a cycle," or "in corridor" with "on a simple path."
