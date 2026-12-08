# Strongly Connected Components and the Condensation Graph

## 1. Why Analyze Connectivity Structure in Directed Graphs?

In an **undirected** graph, two vertices are called connected if a path exists between them; this relation partitions the vertices into **connected components**. In a **directed** graph, being able to reach v from u **does not** guarantee a return path from v back to u. Hence a stricter notion is needed: the **Strongly Connected Component (SCC)**.

Two vertices u and v are **strongly connected** if:

- There is a directed path following edge orientations from u to v.
- Simultaneously, there is a directed path following edge orientations from v to u.

An SCC is a **maximal set of pairwise strongly connected vertices**. Maximal means no additional vertex can be added to the set while preserving this property.

Example:

~~~text
0 -> 1 -> 2
^         |
|_________|

2 -> 3 -> 4
     ^    |
     |____|

4 -> 5
~~~

Vertices 0, 1, and 2 have paths in both directions between every pair, so they form one SCC. Vertices 3 and 4 form another SCC. If there is no path from 5 back to 4, then 5 belongs to its own SCC, even though a path 0→...→5 exists. **One-way reachability is not enough to merge two SCCs.**

SCCs are especially useful for understanding **circular dependencies**, groups of states that can revisit one another, and the ordering structure between groups when individual vertices cannot be linearly sorted due to cycles.

Common applications:

- Detecting groups of software modules with circular dependencies.
- Finding states in a system that can transition back and forth via directed state transitions.
- Grouping mutually reachable pages/vertices to analyze inter-group flow.
- Reducing a large reachability problem to relationships between **components**.
- Preparing for dynamic programming on the **DAG of SCCs**, analyzing sources/sinks or dependency chains.

Crucial result: after contracting each SCC into **one super-vertex**, the condensation graph is always a **DAG — a directed acyclic graph**, regardless of how many cycles the original graph contained.

## 2. Exact Definition and Properties of SCCs

Given a directed graph G=(V,E), write `u⇝v` if a directed path exists from u to v. **Zero-length paths** from a vertex to itself are allowed: `u⇝u` always holds. Definition:

~~~text
u ~ v if and only if (u ⇝ v) AND (v ⇝ u).
~~~

The relation `~` is an **equivalence relation**:

1. **Reflexive:** every u reaches itself via a length-0 path, so `u~u`.
2. **Symmetric:** if `u⇝v` and `v⇝u`, swapping the two sides still holds, so `u~v` implies `v~u`.
3. **Transitive:** if `u~v` and `v~w`, concatenating `u⇝v` with `v⇝w` yields `u⇝w`; the reverse `w⇝v⇝u` also exists, so `u~w`.

Because it is an equivalence relation, it partitions **the entire vertex set V** into disjoint equivalence classes. Each equivalence class is an SCC. Consequently:

- Every vertex belongs to **exactly one** SCC.
- Two distinct SCCs share no vertices.
- The union of all SCCs equals V.
- Every SCC is non-empty.
- If two vertices are in the same SCC, you can travel between them in both directions.
- If two vertices are in different SCCs, they **cannot** both reach each other simultaneously.

### A Single Vertex Standing Alone Is Also an SCC

Even an isolated vertex v with no edges still forms the SCC **{v}**, since a length-0 path exists from v to v. A vertex v with a self-loop `v→v` can also form a single-vertex SCC **{v}** if it cannot combine with any other vertex into a larger strongly connected group.

**A self-loop is a cycle**, yet **it does not turn a single-vertex SCC into a multi-vertex SCC**. If a problem asks for "SCCs containing a cycle," distinguish:

- An SCC with **two or more vertices** always contains a cycle.
- A **single-vertex** SCC contains a directed cycle if it has a **self-loop**.
- A single-vertex SCC **without a self-loop** contains no positive-length directed cycle, even though the vertex is strongly connected to itself via a length-0 path.

### Strong, Weak, and Disconnected

Directed graphs also have the notion of **weakly connected components**: temporarily ignore edge directions and find undirected connected components.

Example `0→1→2`:

~~~text
SCC:  {0}, {1}, {2}
Weak connected component: {0,1,2}
~~~

Although 0 reaches 2, 2 cannot return to 0, so the three cannot be merged into one SCC. A standard BFS/DFS from 0 may visit all three, yet that visited set **is not an SCC**.

## 3. Main Example: Five SCCs in a Nine-Vertex Graph

We use a directed graph with vertices 0..8 and edges:

~~~text
0 -> 1
1 -> 2
2 -> 0          (cycle 0,1,2)

2 -> 3
0 -> 3          (two distinct edges from group A to group B)
3 -> 4
4 -> 3          (cycle 3,4)

4 -> 5
3 -> 5          (two edges from B to C)

2 -> 6
6 -> 7
7 -> 6          (cycle 6,7)
7 -> 5

5 -> 8
~~~

The exact SCCs are:

~~~text
A = {0,1,2}
B = {3,4}
C = {5}
D = {6,7}
E = {8}
~~~

Why?

- In A, vertices `0→1→2→0` form a loop; every vertex reaches every other.
- In B, both `3→4` and `4→3` exist.
- In D, both `6→7` and `7→6` exist.
- C={5} and E={8} are single-vertex SCCs, because no return path exists to merge them with any other group.
- From A one can reach B or D, from both B and D there are paths to C, and C goes to E; yet **no edge returns from later groups back to A**. Thus groups cannot be merged into larger SCCs.

A summary of inter-group relationships:

~~~text
A ----> B ----> C ----> E
 \               ^
  \----> D ------|
~~~

Every arrow in this group diagram is an **edge of the condensation graph**. The diagram omits all edges internal to each SCC and keeps only edges **between distinct groups**.

**Analytical mindset:** inside an SCC there may be many ways to loop, but among SCCs there can never be a closed loop. This turns a cyclic graph into a cleaner DAG structure for analysis.

## 4. The Slow Approach and Motivation for an O(V+E) Algorithm

A direct idea is to run DFS or BFS from **every vertex** to compute reachability:

~~~text
reachable[u][v] = true if u has a path to v

u and v are in the same SCC
    when reachable[u][v] AND reachable[v][u].
~~~

For small graphs, all-pairs reachability can be computed and grouped by equivalence. However, running BFS/DFS from every vertex takes O(V×(V+E)) time and O(V²) memory if storing a reachability matrix. Floyd–Warshall also finds reachability in O(V³), unsuitable for large graphs.

There are two classic **O(V+E)** algorithms for finding SCCs on adjacency lists:

- **Kosaraju:** two DFS passes, the second on the **transpose graph** in decreasing order of finish time.
- **Tarjan:** one DFS pass maintaining discovery indices and **low-link** values, using a stack to pop SCCs at appropriate roots.

This lesson explains both, implements **Kosaraju** in Java 17 for clean separation, and then builds the **condensation graph** and computes its topological order. There is no need to run a DFS from every vertex as in the slow approach.

## 5. Transpose Graph and Why Edges Must Be Reversed

Given G=(V,E), the **transpose graph Gᵀ** keeps the same vertex set V while **reversing the direction of every edge**:

~~~text
If G has edge    u -> v
then G^T has edge v -> u.
~~~

Example:

~~~text
G:    0 -> 1 -> 2
G^T:  0 <- 1 <- 2
~~~

If G has two parallel edges `u→v`, then Gᵀ has two edges `v→u`; if G has a self-loop `u→u`, reversing it still yields `u→u`.

### Two Crucial Properties

1. **SCCs do not change when all edges are reversed.** If `u⇝v` and `v⇝u` in G, reversing those paths gives `v⇝u` and `u⇝v` in Gᵀ. Mutual reachability remains identical.
2. **Edge directions between SCCs reverse.** If there is an edge from SCC A to SCC B in G, there is an edge from B to A in Gᵀ.

Therefore Gᵀ makes preventing traversal out of an SCC into unwanted regions easy when SCCs are processed in the right order. This is why Kosaraju uses the transpose in the second DFS pass.

### Building the Transpose Using Adjacency Lists

~~~text
transpose = list of V empty lists

for u from 0 to V-1:
    for v in adj[u]:
        transpose[v].add(u)
~~~

This takes O(V+E) time and O(V+E) memory for the transposed graph.

**Note:** you cannot reverse edges simply by reversing the order of elements inside each vertex's adjacency list. You must swap the **source and destination** of every edge.

## 6. Kosaraju – Two DFS Passes to Identify SCCs

Kosaraju operates in three main steps.

### Step 1: DFS on G and Record Finish Order

Traverse every unvisited vertex in G with DFS. Only **after exploring all outgoing edges and all descendants** do we append vertex u to `finishOrder`.

~~~text
dfsFinish(u):
    visited[u] = true
    for v in adj[u]:
        if not visited[v]:
            dfsFinish(v)
    finishOrder.add(u)  // Postorder: after finishing u.
~~~

Outer loop:

~~~text
for u from 0 to V-1:
    if not visited[u]:
        dfsFinish(u)
~~~

**Append the vertex upon exiting DFS**, not upon entry. Entry order (preorder) reflects discovery order; Kosaraju requires **decreasing finish time order**.

On the 9-vertex example, with the listed edge order and DFS starting at vertex 0, one possible finish list is:

~~~text
finishOrder = [8,5,4,3,7,6,2,1,0]
~~~

Pass 2 therefore iterates through vertices in reverse:

~~~text
[0,1,2,6,7,3,4,5,8]
~~~

Not every input yields this exact `finishOrder`; it depends on vertex/edge iteration order. Yet when implemented properly, the **resulting SCC partition does not depend on that order**.

### Step 2: Build Gᵀ

Reverse all edges of the original graph. Reset `visited` entirely to `false` for the second pass. Never reuse the `visited` array from pass 1 without resetting, because pass 1 already visited every vertex.

### Step 3: DFS on Gᵀ in Decreasing Finish Order

Process vertices in `finishOrder` **from back to front**. Whenever a vertex is unvisited in pass 2, run DFS on Gᵀ from it; **all vertices collected in that single DFS form one SCC**.

~~~text
clear visited
components = []

for i from finishOrder.size()-1 down to 0:
    u = finishOrder[i]
    if visited[u]:
        continue

    currentComponent = []
    dfsCollectOnTranspose(u, currentComponent)
    components.add(currentComponent)
~~~

**Result:** `components` is a partition of all vertices into SCCs. Each vertex is visited once per DFS pass. Including constructing Gᵀ, runtime is O(V+E).

### Why Is Decreasing Finish Order Essential?

Consider graph `0→1` with no return edge. The two SCCs are `{0}` and `{1}`. Running DFS on G from 0 finishes 1 first and then 0, so decreasing finish order starts at 0.

In Gᵀ, the edge is `1→0`. Starting pass 2 at 0, DFS cannot reach 1 and collects `{0}`; the next step collects `{1}`. Had we started mistakenly at 1, DFS on Gᵀ would reach 0 and **erroneously merge both into one group**.

The decreasing finish-time rule is precisely what keeps pass 2 DFS from spilling into another unextracted SCC.

## 7. Why Does Kosaraju Work?

Consider the **SCC condensation graph** (formally defined in Section 10). That graph is always a DAG; in G, an edge between SCC A and SCC B creates arc `A→B`.

**Observation:** in pass 1 DFS, for an arc `A→B` between two distinct SCCs, the **maximum** finish time in A is strictly greater than the maximum finish time in B. Consider two cases:

- If DFS enters A before exploring B, B is reachable from A; all of B finishes before the DFS call containing A closes.
- If DFS enters B first, because no path returns from B to A (otherwise both would be mutually reachable and merged), B finishes first; A is explored later and thus still finishes later than B.

Hence on the DAG of SCCs, choosing an SCC by **decreasing finish time** selects a **source** of the remaining unprocessed DAG.

When all edges are reversed in Gᵀ, that source SCC becomes an SCC with **no outgoing edges** to any unextracted SCC in the transpose. Therefore pass 2 DFS starting at a vertex in that SCC **cannot escape outside the unprocessed SCC**, while mutual reachability inside the SCC guarantees DFS visits **every vertex of the SCC**.

After marking that SCC done, pick the unvisited vertex with the next largest finish time and repeat the argument on the remaining graph. Eventually every SCC is extracted exactly once.

This explains why both **transpose** and **decreasing finish order** are mandatory. Omitting either lets DFS cross an inter-SCC edge and mix groups, or split an SCC incorrectly.

**Distinction:** this proves the DFS ordering for Kosaraju on the SCC condensation DAG; it does **not** mean the printed vertex order is a topological order of the **original graph**. The original graph may contain cycles and thus have no vertex-level topological order; only the condensation graph is a DAG.

## 8. Tarjan – Single-Pass DFS with Discovery Time and Low-Link

**Tarjan's algorithm** is another O(V+E) SCC algorithm requiring only a single DFS pass on G, **without building Gᵀ**. Tarjan maintains:

- `index[u]` / `discovery[u]`: discovery timestamp of u; initially -1.
- `low[u]`: smallest discovery index reachable along DFS paths involving vertices **still on the SCC stack**.
- `stack`: stores vertices already discovered but **not yet assigned to a completed SCC**.
- `onStack[u]`: whether u is currently on the SCC stack.

Pseudocode:

~~~text
dfsTarjan(u):
    index[u] = low[u] = nextIndex++
    stack.push(u)
    onStack[u] = true

    for v in adj[u]:
        if index[v] == -1:
            dfsTarjan(v)
            low[u] = min(low[u], low[v])
        else if onStack[v]:
            low[u] = min(low[u], index[v])

    if low[u] == index[u]:
        start a new SCC
        repeat:
            v = stack.pop()
            onStack[v] = false
            add v to SCC
        until v == u
~~~

An outer loop runs `dfsTarjan` on every unvisited vertex.

### Two Different Forms of Low-Link Update

If v is an **undiscovered** vertex, DFS descends into v and uses **`low[v]`** to propagate the subtree's result back up to u.

If v is already discovered and **still on the stack**, edge `u→v` connects to an active vertex within the unclosed portion. Here **`index[v]`** updates `low[u]`, not blindly `low[v]` in all cases.

If v is already discovered but **no longer on the stack**, v's SCC is already finalized. Do not use edge `u→v` to lower `low[u]`, as doing so could falsely merge completed SCCs.

When `low[u]==index[u]`, u is the root of an SCC in the current DFS tree. Popping from the stack down to u extracts exactly the vertices of that SCC.

### Kosaraju or Tarjan?

| Aspect | Kosaraju | Tarjan |
| --- | --- | --- |
| Number of DFS passes | Two | One |
| Requires transpose graph | Yes | No |
| Key state | `visited`, `finishOrder`, `transpose` | `index`, `low`, `stack`, `onStack` |
| Explainability | Intuitive via edge reversal and postorder | Fewer passes, but low-link is subtler |
| Complexity | O(V+E) | O(V+E) |
| Recursion depth | Up to O(V) | Up to O(V) |
| When to use | Easy to implement, easy to trace step by step | Avoid building transpose, single DFS pass |

In this lesson's Java 17 demo, **Kosaraju** is used so the boundary between finding SCCs and constructing the condensation graph stays clear. Tarjan's mechanism is fully introduced so learners can choose the right tool when avoiding transpose memory overhead.

## 9. Assigning Stable SCC IDs

SCC algorithms normally return **the exact set of groups**, yet **the ordering of groups and vertices inside groups is not fixed**. For instance, these two outputs represent **the same partition**:

~~~text
[[0,1,2],[3,4],[5],[6,7],[8]]
[[8],[7,6],[5],[4,3],[2,1,0]]
~~~

Never test correctness by comparing literal group ordering if the algorithm does not specify one.

For reproducible output, the Java code **normalizes**:

1. Sort vertices in **ascending order** inside each SCC.
2. Sort the list of SCCs by the **smallest vertex** in each group in ascending order.
3. Assign component IDs from 0 to K-1 in normalized order.
4. Build array `componentOf[v]` = ID of the SCC containing v.

For the 9-vertex graph in Section 3:

~~~text
components = [[0,1,2],[3,4],[5],[6,7],[8]]
componentOf = [0,0,0,1,1,2,3,3,4]
~~~

Normalization makes `componentOf` and printed output easy to verify, **not a requirement for Kosaraju correctness**. If pure linear-time performance is desired, keep SCC IDs in discovery order without sorting.

### Complexity of Normalization

Base Kosaraju is O(V+E). Sorting vertices within groups can add O(V log V) worst-case time, and sorting K groups can take O(K log K). Building condensation with `TreeSet` in the demo adds an O(E log(K+1)) upper bound. This is the **cost for readability/determinism in the demo**, not the inherent complexity of finding SCCs.

## 10. What Is the Condensation Graph?

Suppose there are K SCCs: `C0,C1,...,C(K-1)`. The **condensation graph** H is constructed as follows:

- Each SCC `Ci` becomes **one super-vertex** `i` of H.
- For every original edge `u→v`, let `a=componentOf[u]`, `b=componentOf[v]`.
- If `a==b`: the edge lies **inside an SCC**; **do not add a self-loop** to the condensation graph.
- If `a!=b`: add directed edge `a→b` to H.
- If multiple original edges map to the same pair `a→b`, typically **deduplicate into a single edge** for structural/reachability problems.

~~~text
for each SCC id c:
    condensation[c] = empty set

for each original edge u -> v:
    a = componentOf[u]
    b = componentOf[v]

    if a != b:
        condensation[a].add(b)
~~~

**Do not add edge `a→a` when `a==b`**: in the original graph, an SCC often contains cycles, yet we intentionally compress all internal walks within an SCC into **a single super-vertex**. Keeping internal self-loops would violate the standard DAG property of the condensation graph.

### Result on the 9-Vertex Example

With the normalized IDs from Section 9:

~~~text
SCC 0 = {0,1,2}  (A)
SCC 1 = {3,4}    (B)
SCC 2 = {5}      (C)
SCC 3 = {6,7}    (D)
SCC 4 = {8}      (E)
~~~

Edges between SCCs:

~~~text
0 -> 1
0 -> 3
1 -> 2
3 -> 2
2 -> 4
~~~

Condensation adjacency list, deduplicated and sorted by ascending ID:

~~~text
0: [1,3]
1: [2]
2: [4]
3: [2]
4: []
~~~

This graph **has no cycles**. One valid topological ordering, produced by Kahn's algorithm with a FIFO queue and ascending neighbor order, is:

~~~text
[0,1,3,2,4]
~~~

We can process work corresponding to SCC 0 first, then SCC 1 and SCC 3 in a valid order; both SCC 1 and SCC 3 must finish before SCC 2, and SCC 2 must finish before SCC 4.

**Meaning of this topological order:** this ordering holds for **SCCs as units**, not claiming that vertices inside SCC 0, SCC 1, or SCC 3 can be topologically ordered respecting every internal edge. Cyclic SCCs have no valid internal topological ordering satisfying all edges.

## 11. Why Is the Condensation Graph Always a DAG?

This is the most important structural theorem when studying SCCs.

**Suppose for contradiction** that condensation H has a cycle of distinct SCCs:

~~~text
C0 -> C1 -> C2 -> ... -> Ck -> C0
~~~

For each edge `Ci→Ci+1` of H, there exists at least one original edge `u→v` from a vertex in `Ci` to a vertex in `Ci+1`. **Inside each SCC**, every pair of vertices has paths in both directions, so we can move from any vertex in `Ci` to the tail of the next outgoing edge.

Concatenating **intra-SCC** paths with **inter-SCC** edges along the cycle in H produces a directed path from every SCC in the cycle to the next and eventually back to the starting SCC. Traveling in the reverse positional direction is equally achievable by continuing forward around the cycle until reaching the desired vertex.

Therefore all vertices across `C0,...,Ck` have two-way paths to one another. By definition, they must belong to **a single larger SCC**, contradicting the assumption that they were **maximal** distinct SCCs.

This contradiction proves **H cannot contain any directed cycle**. Hence the condensation graph is always a DAG and always admits at least one topological ordering.

### Three Practical Consequences

1. **Dynamic programming can run on the condensation.** Since H is a DAG, components can be processed in topological order or reverse topological order depending on the DP recurrence.
2. **SCCs serve as maximal cyclic units.** Cycles live inside SCCs; moving between SCCs can never return to an exited SCC when following edge orientations.
3. **Source/sink components can be analyzed.** Source SCCs are super-vertices with `indegree=0` in H; sink SCCs have `outdegree=0`. Every non-empty finite DAG has at least one source and at least one sink.

**Common misconception:** condensation is a DAG **regardless** of how many cycles the original graph has. Saying "the original graph has a cycle so condensation has no topological order" is false. The original graph and the condensation graph operate at two different levels of abstraction.

## 12. Reachability Is Preserved at the Component Level

Use `componentOf[u]` to map an original vertex u to its SCC c. For any two vertices u,v:

> A directed path `u⇝v` exists in G **if and only if** a path `componentOf[u]⇝componentOf[v]` exists in H.

Note that if u,v share the same SCC, a length-0 path from c to c satisfies the component-level statement, while in G every pair in an SCC actually reaches each other.

**Forward direction:** each edge along a path from u to v either stays inside the same SCC (not changing the super-vertex) or goes from SCC a to SCC b, creating edge `a→b` in H. Skipping intra-SCC steps yields a path between SCCs in H.

**Reverse direction:** given a path between SCCs `C0→C1→...→Ct` in H, each arc corresponds to an original edge between consecutive SCCs. By strong connectivity inside each SCC, we can bridge those original edges using internal paths to go from u in `C0` to v in `Ct`.

Therefore, if there are many reachability queries on a static graph, you can compute SCCs once and run DAG algorithms on H. Still, **SCC compression does not automatically answer every query in O(1)**: when two vertices lie in different SCCs, you still must check whether a path exists in the condensation graph.

### Same SCC Does Not Mean Only One Shortest Path

Two vertices in the same SCC reach each other both ways, yet shortest distances between them may differ by direction; contracting the whole SCC into one node discards internal edge counts and weights.

Hence **condensation preserves reachability**, not **shortest-path distances between original vertices**. Weighted shortest-path problems must retain internal edge/cost information or use another model rather than treating each super-vertex as a zero-cost step.

### Application Example on the Sample Graph

Vertices 0 and 2 share SCC 0, so paths exist in both directions. Vertices 2 and 5 lie in different SCCs (0 and 2); paths `2→3→5` and `2→6→7→5` exist, yet no path returns from 5 to 2. Thus 2 and 5 are **not** strongly connected.

In the condensation graph, paths `0→1→2` and `0→3→2` exist, so every vertex in SCC 0 can reach SCC 2. However, because H is a DAG with no path from 2 back to 0, those two SCCs cannot be merged.

## 13. Topological Sorting and DP on the Condensation Graph

Once condensation H and its K super-vertices are built, **Kahn's algorithm** can run:

1. Compute the indegree of each super-vertex.
2. Enqueue all super-vertices with `indegree=0`.
3. Repeatedly dequeue one, append it to the order, and remove the effect of its outgoing edges.
4. The result must contain all K super-vertices, since H is always a DAG.

Example H:

~~~text
0 -> 1 -> 2 -> 4
 \         ^
  -> 3 ---|
~~~

The FIFO topological order here is `[0,1,3,2,4]`. In a problem where "each SCC carries a weight," topological order can drive dynamic programming.

**Illustrative example — maximum number of components along a path:** let `dp[c]` be the maximum number of **super-vertices** along a path ending at c; initially `dp[c]=1`. Processing edges `c→v` in topological order:

~~~text
dp[v] = max(dp[v], dp[c] + 1)
~~~

In the example, `0→1→2→4` visits 4 super-vertices; `0→3→2→4` also visits 4 super-vertices. This counts the **number of SCCs** along a path in the condensation graph, not the maximum number of vertices/edges along a **simple** path in the original graph.

If each SCC has weight `w[c]` equal to its vertex count or total score, the recurrence becomes:

~~~text
dp[v] = max(dp[v], dp[c] + w[v])
~~~

with `dp[c]` initialized at sources according to the problem semantics. Use this only when each SCC may legitimately be collected as a **whole score unit**. For problems restricted to **simple** paths without repeating vertices, you cannot assume entering an SCC lets you visit all vertices inside it without repetition.

### Multiple Valid Topological Orders

Kahn can yield multiple topological orderings depending on tie-breaking among SCCs currently at `indegree=0`. This does not affect DAG validity or dependency satisfaction; when deterministic output is required, sort adjacency lists or prioritize smaller IDs.

Some systems ask to "schedule tasks with circular dependencies": SCCs **detect** circular dependency groups, which does not automatically yield an execution order inside a group. You need cycle-resolution rules or dependency fixes before executing individual tasks inside such an SCC.

## 14. Java 17 – Standalone Kosaraju, Condensation Graph, and Topological Sort

The complete program below:

- Builds a **directed graph** from an edge list, checking vertex bounds.
- Finds SCCs using **two-pass Kosaraju DFS**, with pass 2 on the transpose graph.
- Normalizes vertices inside each SCC and group order for stable output.
- Populates `componentOf` for all original vertices.
- Builds the condensation graph, **dropping internal edges** and **deduplicating parallel inter-SCC edges** via `TreeSet`.
- Uses **Kahn's algorithm** to topologically sort the SCCs.
- Tests self-loops, parallel edges, isolated vertices, an empty graph, and out-of-range edges.

Save the complete code in **`SccCondensationDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.TreeSet;

public class SccCondensationDemo {

    record SccResult(
            List<List<Integer>> components,
            int[] componentOf,
            List<List<Integer>> condensation,
            List<Integer> topoOrder) {}

    // Each edge int[]{u,v} denotes directed u -> v.
    static List<List<Integer>> directedGraph(
            int n, int[][] edges) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be nonnegative");
        }
        Objects.requireNonNull(edges, "edges");

        List<List<Integer>> graph = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            graph.add(new ArrayList<>());
        }
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("invalid edge");
            }
            int u = edge[0], v = edge[1];
            if (u < 0 || u >= n || v < 0 || v >= n) {
                throw new IllegalArgumentException("vertex out of range");
            }
            graph.get(u).add(v);
        }
        return graph;
    }

    // DFS pass 1: record vertex AFTER finishing descendants.
    private static void dfsFinish(
            int u, List<List<Integer>> graph,
            boolean[] visited, List<Integer> finishOrder) {
        visited[u] = true;
        for (int v : graph.get(u)) {
            if (!visited[v]) {
                dfsFinish(v, graph, visited, finishOrder);
            }
        }
        finishOrder.add(u);
    }

    // DFS pass 2 on transpose: collect one SCC.
    private static void dfsCollect(
            int u, List<List<Integer>> transpose,
            boolean[] visited, List<Integer> members) {
        visited[u] = true;
        members.add(u);
        for (int v : transpose.get(u)) {
            if (!visited[v]) {
                dfsCollect(v, transpose, visited, members);
            }
        }
    }

    // Kahn on condensation DAG.
    private static List<Integer> topoOfDag(
            List<List<Integer>> dag) {
        int k = dag.size();
        int[] indegree = new int[k];
        for (List<Integer> outgoing : dag) {
            for (int v : outgoing) {
                indegree[v]++;
            }
        }

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int c = 0; c < k; c++) {
            if (indegree[c] == 0) {
                queue.addLast(c);
            }
        }

        List<Integer> order = new ArrayList<>();
        while (!queue.isEmpty()) {
            int c = queue.removeFirst();
            order.add(c);
            for (int v : dag.get(c)) {
                indegree[v]--;
                if (indegree[v] == 0) {
                    queue.addLast(v);
                }
            }
        }
        return List.copyOf(order);
    }

    static SccResult analyze(List<List<Integer>> graph) {
        Objects.requireNonNull(graph, "graph");
        int n = graph.size();

        // Step 1. DFS FINISH order on original graph.
        boolean[] visited = new boolean[n];
        List<Integer> finishOrder = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            if (!visited[u]) {
                dfsFinish(u, graph, visited, finishOrder);
            }
        }

        // Step 2. Build transpose: reverse all edges.
        List<List<Integer>> transpose = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            transpose.add(new ArrayList<>());
        }
        for (int u = 0; u < n; u++) {
            for (int v : graph.get(u)) {
                transpose.get(v).add(u);
            }
        }

        // Step 3. DFS on transpose in decreasing finish time.
        Arrays.fill(visited, false);
        List<List<Integer>> components = new ArrayList<>();
        for (int i = finishOrder.size() - 1; i >= 0; i--) {
            int start = finishOrder.get(i);
            if (visited[start]) {
                continue;
            }

            List<Integer> members = new ArrayList<>();
            dfsCollect(start, transpose, visited, members);
            Collections.sort(members);
            components.add(List.copyOf(members));
        }

        // Normalize SCC IDs by smallest vertex.
        components.sort((a, b) ->
                Integer.compare(a.get(0), b.get(0)));
        int k = components.size();
        int[] componentOf = new int[n];
        Arrays.fill(componentOf, -1);
        for (int c = 0; c < k; c++) {
            for (int v : components.get(c)) {
                componentOf[v] = c;
            }
        }

        // Step 4. Condense SCCs: keep only edges BETWEEN SCCs.
        // TreeSet deduplicates edges and sorts target IDs.
        List<TreeSet<Integer>> nextSets = new ArrayList<>();
        for (int c = 0; c < k; c++) {
            nextSets.add(new TreeSet<>());
        }
        for (int u = 0; u < n; u++) {
            for (int v : graph.get(u)) {
                int a = componentOf[u];
                int b = componentOf[v];
                if (a != b) {
                    nextSets.get(a).add(b);
                }
            }
        }

        List<List<Integer>> condensation = new ArrayList<>();
        for (TreeSet<Integer> outgoing : nextSets) {
            condensation.add(List.copyOf(outgoing));
        }

        // Step 5. Topo sort of SCCs. Condensation is always a DAG.
        List<Integer> topo = topoOfDag(condensation);
        if (topo.size() != k) {
            throw new IllegalStateException(
                    "condensation must be a DAG");
        }

        return new SccResult(
                List.copyOf(components),
                componentOf,
                List.copyOf(condensation),
                topo);
    }

    public static void main(String[] args) {
        List<List<Integer>> graph = directedGraph(9,
                new int[][]{
                        {0,1}, {1,2}, {2,0},
                        {2,3}, {0,3},
                        {3,4}, {4,3},
                        {4,5}, {3,5},
                        {2,6}, {6,7}, {7,6},
                        {7,5}, {5,8}
                });
        SccResult result = analyze(graph);

        System.out.println("SCCs = " + result.components());
        System.out.println("componentOf = " +
                Arrays.toString(result.componentOf()));
        System.out.println("condensation = " +
                result.condensation());
        System.out.println("component topo = " +
                result.topoOrder());

        System.out.println("same SCC 0,2 = " +
                (result.componentOf()[0] == result.componentOf()[2]));
        System.out.println("same SCC 2,5 = " +
                (result.componentOf()[2] == result.componentOf()[5]));

        SccResult isolated = analyze(
                directedGraph(4, new int[0][2]));
        System.out.println("isolated SCCs = " +
                isolated.components());

        SccResult parallel = analyze(
                directedGraph(3,
                        new int[][]{{0,1}, {0,1}, {1,2}}));
        System.out.println("parallel condensed = " +
                parallel.condensation());

        SccResult selfLoop = analyze(
                directedGraph(3,
                        new int[][]{{0,0}, {1,1}}));
        System.out.println("self-loop SCCs = " +
                selfLoop.components());

        SccResult empty = analyze(
                directedGraph(0, new int[0][2]));
        System.out.println("empty SCCs = " + empty.components());

        try {
            directedGraph(2, new int[][]{{0,2}});
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid edge: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac SccCondensationDemo.java
java SccCondensationDemo
~~~

**Exact stdout** with the edge order in the code and normalization rules:

~~~text
SCCs = [[0, 1, 2], [3, 4], [5], [6, 7], [8]]
componentOf = [0, 0, 0, 1, 1, 2, 3, 3, 4]
condensation = [[1, 3], [2], [4], [2], []]
component topo = [0, 1, 3, 2, 4]
same SCC 0,2 = true
same SCC 2,5 = false
isolated SCCs = [[0], [1], [2], [3]]
parallel condensed = [[1], [2], []]
self-loop SCCs = [[0], [1], [2]]
empty SCCs = []
invalid edge: vertex out of range
~~~

### Reading Each Output Line

- **SCCs:** 5 main groups matching A={0,1,2}, B={3,4}, C={5}, D={6,7}, E={8}.
- **componentOf:** every original vertex maps to exactly one SCC ID; notably 0 and 2 share ID 0, while 2 and 5 have different IDs.
- **condensation:** only 5 super-vertices remain with inter-SCC edges compressed; the two `A→B` edges in the original data produce **one arc `0→1`**, and similarly two `B→C` edges produce one arc `1→2`.
- **component topo:** `[0,1,3,2,4]` satisfies all condensation edges.
- **isolated SCCs:** when there are no edges, each vertex stands alone as an SCC.
- **parallel condensed:** the two parallel `0→1` edges are merged by `TreeSet` into one arc.
- **self-loop SCCs:** self-loops do not force a vertex to merge with others.
- **empty SCCs:** a 0-vertex graph has 0 SCCs and 0 super-vertices; no errors.
- **invalid edge:** the builder rejects endpoint 2 when `n=2` (valid IDs are only 0,1).

### Limitations of the Sample API

**The graph must be directed.** `directedGraph` does not add reverse edges; when vertices have string names, map each name to an ID and keep the reverse map for printing.

**Inputs must be consistent.** `analyze` accepts an adjacency list passed by the caller; the demo builds it via `directedGraph` with endpoint checks. If accepting external adjacency lists, validate each index `v` in `[0,n)`, ensure non-null lists, and prevent concurrent mutation.

**Sorting is only for stable printing.** The SCC list may appear in a different order if normalization is omitted; do not assume component IDs form a topological order. In the example, SCC ID 2 must come after ID 3 in topological order, even though 2 < 3.

**Result contains an `int[]` array:** `SccResult` is a `record`, yet `int[] componentOf` remains mutable through its accessor. The demo only reads the array. For deeply immutable production APIs, clone arrays defensively on construction/access or wrap in an immutable structure.

**Deep recursive DFS:** the Kosaraju demo is easy to read, but on graphs with very long paths Java may throw `StackOverflowError`. Both DFS passes can be replaced with an **explicit frame stack**; the replacement must preserve true finish order (postorder) in pass 1 rather than simply reversing a preorder visit order.

## 15. Standard Complexity Analysis and Normalized Variant

Let V be vertex count, E directed edge count of G, K SCC count, and A distinct inter-SCC edge count after condensation. Then `0≤K≤V` and `0≤A≤E`.

**Base Kosaraju:**

- DFS pass 1: O(V+E).
- Build transpose: O(V+E) time and O(V+E) memory.
- DFS pass 2: O(V+E).
- Assign component IDs: O(V).
- Without sorting and using a hash set to deduplicate edges, building condensation achieves **O(V+E) expected time**.

Thus **the cost of finding SCCs via Kosaraju is O(V+E)** time and O(V+E) auxiliary space including the transpose; recursive DFS uses up to O(V) stack depth.

**The Java demo adds two tasks for deterministic output:**

1. Sorting vertices inside each SCC and sorting groups by smallest vertex: O(V log V) upper bound.
2. `TreeSet` to deduplicate edges and sort destination IDs: up to E insertions at O(log(K+1)) each, giving O(E log(K+1)) upper bound.

Kahn on the condensation takes O(K+A). Hence the total complexity of the demo can be written:

~~~text
Time:
    O(V + E + V log(V+1) + E log(K+1) + K + A)

Space:
    O(V+E+K+A) including transpose and condensation,
    plus recursion stack O(V).
~~~

This can be simplified to `O(V log(V+1)+E log(K+1))` in many non-empty cases, while writing out separate terms clarifies **the linear SCC core versus normalization overhead**.

**Base Tarjan:** O(V+E) time, O(V) stack/array auxiliary state beyond the adjacency list. Because no transpose is needed, it often saves memory in implementations.

### Multi-Query Scenarios

If thousands of queries ask whether two vertices share an SCC, compute SCCs **once**, then compare `componentOf[u]==componentOf[v]` in O(1) per query. If querying reachability between **two distinct SCCs**, you still need path search or DAG reachability preprocessing; `componentOf` alone is insufficient.

If graph edges change dynamically, SCCs and condensation can change drastically after a single new edge. For instance, adding one edge from a sink SCC back to a source SCC can merge many SCCs along the path into one. Never reuse a stale `componentOf` array after mutating the graph without a valid update mechanism.

## 16. Common Mistakes When Finding SCCs and Building the Condensation DAG

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Running one BFS from a source and calling reachable set an SCC | Merges vertices with only one-way paths | Require mutual reachability or use an SCC algorithm |
| Using weakly connected components instead of SCCs | Discards edge directions | Only drop directions when weak connectivity is requested |
| Forgetting to loop over all vertices in both Kosaraju passes | Misses SCCs in other components | Use an outer loop over all unvisited vertices |
| Recording DFS preorder in pass 1 | Wrong order for pass 2 | Append to `finishOrder` upon exiting DFS |
| Iterating `finishOrder` front-to-back | Can falsely merge SCCs | Iterate in decreasing finish-time order |
| Not resetting `visited` between passes | Pass 2 collects no components | Reset `visited` after pass 1 |
| Running pass 2 on G instead of Gᵀ | Can mix distinct SCCs | Build transpose and traverse it |
| Reversing neighbor lists instead of edge orientation | Not the transpose graph | Convert each `u→v` into `v→u` |
| Tarjan using `low[v]` for all visited vertices | Merges completed SCCs | Only use `index[v]` if `v` is `onStack` |
| Not popping all the way to the SCC root | Splits groups incorrectly | When `low[u]==index[u]`, pop through `u` |
| Adding internal edges `a→a` to condensation | Spurious self-loop in condensation | Skip when `componentOf[u]==componentOf[v]` |
| Counting duplicate edges inconsistently | Wrong Kahn indegrees or extra DAG arcs | Deduplicate or handle consistently |
| Assuming SCC IDs are already a topological order | Wrong DP processing order | Run an actual topological sort on condensation |
| Assuming every SCC has at least two vertices | Drops singletons / isolated vertices | Every vertex belongs to exactly one SCC |
| Thinking a singleton with a self-loop merges with others | Wrong grouping | Require two-way paths to other vertices |
| Assuming condensation preserves shortest-path distances | Wrong costs/path lengths | Rely on it only for reachability |
| Comparing raw group strings instead of vertex sets | Spurious test failures | Normalize or compare partitions |
| Using recursion on huge chains | `StackOverflowError` | Use iterative DFS or an alternative |
| Forgetting to invalidate SCCs after edge edits | Stale component cache | Recompute or use dynamic SCC maintenance |
| Treating an SCC as an internal execution order | Fails to resolve internal circular dependencies | SCCs diagnose cycles, not internal schedules |

**A very strong sanity check:** after condensation, run Kahn on the condensation graph. If fewer than K super-vertices are extracted, there is almost certainly a bug in `componentOf` or in condensation edge construction (assuming valid directed input). By theorem, a true condensation **must always be a DAG**.

## 17. Testing Correctness by Invariants and Oracles

### Invariants of SCC Results

- Every original vertex appears in **exactly one** component list.
- Sum of all SCC sizes equals V.
- No SCC is empty.
- `componentOf[v]` lies in `[0,K)` for all v when `V>0`.
- For every pair u,v with the same component ID, `u⇝v` and `v⇝u` in the graph.
- For every pair u,v with different component IDs, paths do **not** exist in both directions simultaneously.
- For every edge `u→v` between distinct SCCs, condensation must contain `componentOf[u]→componentOf[v]`.
- If condensation has edge `a→b`, at least one original edge must go from a vertex in SCC a to SCC b.
- Condensation **has no self-loops**, and no duplicate edges if the spec expects one arc per component pair.
- Kahn on the condensation must process **all K** super-vertices.

### Independent Oracle for Small V

For `V≤8`, run BFS/DFS from **every vertex** to build a reachability matrix. Group u and v together whenever `reachable[u][v] && reachable[v][u]` is true, and compare against Kosaraju/Tarjan SCCs.

This oracle is independent of Kosaraju's DFS finish order, strong enough to catch common bugs such as traversing Gᵀ incorrectly or forgetting to reverse `finishOrder`.

Further verify condensation reachability:

~~~text
for every u, v:
    G has path u -> v
        iff H has path componentOf[u] -> componentOf[v]
~~~

Compare using BFS on the original graph and on H, including cases where u,v share an SCC (length-0 path in H). **Do not compare shortest distances**, because SCC contraction does not preserve path lengths between individual vertices.

### Edge Cases

| Input | Expected SCCs |
| --- | --- |
| V=0, E=0 | `[]` |
| V=1, E=0 | `[[0]]` |
| V=1, self-loop 0→0 | `[[0]]` |
| V=4, no edges | `[[0],[1],[2],[3]]` |
| 0→1→2 with no return edge | `[[0],[1],[2]]` |
| 0→1→2→0 | `[[0,1,2]]` |
| Parallel 0→1 twice, plus 1→2 | `[[0],[1],[2]]`; condensation has single 0→1 |
| 0↔1 and 2↔3, 4 isolated | `[[0,1],[2,3],[4]]` |
| Main 9-vertex graph | `[[0,1,2],[3,4],[5],[6,7],[8]]` |
| Graph with cycle in a separate component | Cyclic SCC must be detected |
| Input containing out-of-range edge | Rejected before running SCC |

### Randomized and Metamorphic Testing

1. **Shuffle edge order:** reorder adjacency lists; the SCC partition stays identical even when internal DFS order changes.
2. **Add a parallel edge `u→v`:** leaves SCCs and deduplicated inter-group condensation unchanged.
3. **Reverse all edges:** SCCs of G and Gᵀ must have the **same partition**, while condensation reverses inter-group arcs.
4. **Relabel vertices by a permutation:** SCC IDs shift, but group structure matches after inverse relabeling.
5. **Add an isolated vertex:** adds one singleton SCC and one edgeless super-vertex.
6. **Add a self-loop to a vertex:** leaves the SCC partition unchanged since it creates no reachability to other vertices.
7. **Add an edge between two SCCs:** may preserve or merge SCCs if the new edge closes a cycle; never assume it always leaves them unchanged.
8. **Run both Kosaraju and Tarjan:** partitions must match on the same graph.
9. **Verify condensation topological sort:** for every arc `a→b`, the position of `a` in topological order is smaller than `b`.
10. **Check data staleness:** changing inputs must recompute or update old results rather than reusing stale caches.

## 18. Practice Exercises

1. For G with edges `0→1, 1→2, 2→0, 2→3`, determine all SCCs. Why does 3 not belong to SCC `{0,1,2}` even though 2 reaches 3?
2. For the 9-vertex graph in this lesson, explain why A={0,1,2}, B={3,4}, C={5}, D={6,7}, E={8} are **maximal** SCCs, not merely strongly connected subsets.
3. Manually construct Gᵀ for the 9-vertex graph. Run pass 1 DFS on G, recording `finishOrder` upon **exiting** each call, then run pass 2 on Gᵀ in reverse `finishOrder`.
4. Using graph `0→1` without `1→0`, show the consequence if Kosaraju iterates `finishOrder` **from front to back** in pass 2.
5. Write Tarjan's algorithm with `index`, `low`, `onStack`. On cycle `0→1→2→0`, trace `low` across DFS returns and describe when the SCC is popped.
6. For a DAG with edges `0→1, 0→2, 1→3, 2→3`, identify the SCCs. Why is each vertex a singleton even though paths exist between many pairs?
7. Add edge `8→0` to the main graph. Predict which SCCs will merge, then run Kosaraju and explain via two-way paths.
8. Add two parallel edges from SCC A to B. Write the condensation step properly so H contains only **one** arc `A→B` while preserving reachability.
9. For condensation `0→1, 0→3, 1→2, 3→2, 2→4`, run Kahn and write down a topological order. Can 2 appear before 3? Why?
10. Write `sameComponent(u,v)` using `componentOf` to answer in O(1) per query after preprocessing. Analyze total time for Q queries on a static graph.
11. Write a cross-check program: across all small directed graphs with `V≤6`, compare Kosaraju against grouping via reachability matrices built by per-source BFS.
12. Verify that the SCCs of a graph and its transpose match, whereas **inter-SCC edges** reverse direction. Test on an asymmetric graph with multiple SCCs.
13. For two vertices in different SCCs, design `reachableComponents(a,b)` using BFS on the condensation graph. Why does comparing `componentOf` alone fail to answer this reachability query?
14. Prove that condensation cannot contain a cycle by assuming a cycle among super-vertices and splicing internal paths within each SCC.
15. For the problem "visit the maximum number of SCCs from a source," construct a DP over the condensation DAG in topological order. Distinguish counting **SCCs** from counting **distinct vertices on a simple path**.
16. Describe a scenario using SCCs to detect circular dependency groups in a build system. Explain how to report faulty groups and identify modules located **downstream** of faulty groups that are not on the cycle itself.
17. Write a **non-recursive** version of Kosaraju using a stack frame with a current-edge index. Record `finishOrder` only once a frame has exhausted all outgoing edges.
18. Estimate the cost of sorting SCCs and `TreeSet` edge deduplication in the Java demo. If prioritizing strict O(V+E) speed, how would you remove normalization or swap data structures?

## 19. Summary and Design Checklist

When tackling a directed graph problem with cycles, ask yourself:

- Does the question ask for **one-way reachability**, **two-way strong connectivity**, or **weak connectivity** ignoring directions?
- Do you need **each SCC**, only the count of SCCs, or just whether two vertices share an SCC?
- Have you covered **all vertices**, including isolated vertices and separate components, rather than starting from a single source?
- Choose **Kosaraju** (two DFS passes, transpose, `finishOrder`) or **Tarjan** (one DFS pass, `index`/`low`/`onStack`)?
- When contracting SCCs, did you **drop internal edges `a→a`** and handle duplicate inter-group edges as specified?
- Does `componentOf` assign **exactly one ID** per vertex, and is it normalized if deterministic output is required?
- Did you verify condensation via topological sort to confirm it is a **DAG**?
- If running DP on condensation, what is the DP quantity actually measuring? Are you confusing SCC counts with path length/cost in the original graph?
- Do SCCs need to be recomputed when edges are added or removed?
- Have you tested self-loops, no edges, parallel edges, empty graphs, and deep DFS chains?

**Conclusion:** SCCs are **maximal groups of vertices with two-way paths between every pair**, forming a unique partition of the vertex set. Kosaraju finds SCCs via two DFS passes using finish order and the transpose graph; Tarjan uses discovery time/low-link and a stack in one DFS pass. **Contracting each SCC into a super-vertex**, dropping internal edges, and keeping inter-group arcs always yields a **DAG**, ideal for topological sorting, source–sink analysis, and DP over group-level dependencies. Contraction preserves **component-level reachability**, though it does not automatically preserve costs or shortest paths between individual original vertices.
