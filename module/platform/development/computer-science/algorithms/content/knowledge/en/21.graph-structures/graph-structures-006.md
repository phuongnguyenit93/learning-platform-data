# Tarjan's Algorithm for Strongly Connected Components

**Tarjan's algorithm** finds all **strongly connected components (SCCs)** of a **directed graph** in **O(V+E)** time using an adjacency list. Tarjan requires only **a single full-graph DFS pass**, combining discovery timestamps `index`, `lowlink` values, and a stack holding vertices **not yet permanently assigned to an SCC**.

Key idea: vertices belonging to the same SCC can **reach one another in both directions**. During DFS, edges returning to vertices still on the stack reveal that multiple exploration branches belong to a strongly connected cycle. Whenever a vertex u satisfies **`low[u] == index[u]`**, u is the **root of an open SCC**; popping from the top of the stack down to u extracts that entire SCC.

This lesson explains this mechanism in detail, distinguishes `lowlink` from `index` and `onStack` from `visited`, proves why popping yields the exact group, handles disconnected graphs, self-loops/parallel edges, builds the **condensation DAG**, analyzes complexity, and provides a complete **Java 17+** program with verified stdout.

## 1. What Is an SCC? Distinguishing It from Ordinary Connectivity

Given a directed graph \(G=(V,E)\), we say vertex u **reaches** v if a path following edge directions exists from u to v.

Two vertices u,v belong to the same **strongly connected component** if and only if:

\[
u\leadsto v\quad\text{and}\quad v\leadsto u.
\]

An SCC is a **maximal vertex set** in which every pair of vertices reaches each other. "Maximal" means no external vertex can be added without breaking this property.

SCCs form a **unique partition of the vertex set V**: every vertex belongs to exactly one SCC, SCCs are disjoint, and their union is all of V.

### Three Small Examples

**Example 1 — One-way edge:**

~~~text
0 -> 1
~~~

From 0 you can reach 1, yet from 1 you cannot reach 0. Thus the SCCs are **`{0}`** and **`{1}`**, not `{0,1}`.

**Example 2 — Cycle:**

~~~text
0 -> 1 -> 2
^         |
|_________|
~~~

Directed paths exist between every pair of vertices, so `{0,1,2}` is **one SCC**.

**Example 3 — Two cycles with a one-way edge between them:**

~~~text
  0 -> 1 -> 2         3 -> 4 -> 5
  ^         |         ^         |
  |_________|         |_________|

          2 --------> 3
~~~

Paths run from the left cycle to the right cycle, with no return path. The result consists of **two SCCs**: `{0,1,2}` and `{3,4,5}`.

### Undirected Graphs Are Not the Intended Input for SCCs

With undirected edges, traversal goes both ways; every **undirected connected component** trivially satisfies strong connectivity if represented as two opposite arcs. However, Tarjan's SCC algorithm is designed for **directed graphs**. If a problem asks for connected components of an undirected graph, standard BFS/DFS is simpler.

Nor should SCCs be confused with **weakly connected components** of a directed graph: weak connectivity ignores edge direction, whereas SCCs respect edge orientation when checking reachability in both directions.

## 2. Why Is One DFS Pass with `visited` Not Enough?

Standard DFS only marks `visited[u]` to explore vertices from a source. That captures **one-way reachability**, insufficient to conclude visited vertices share an SCC.

Consider the path:

~~~text
0 -> 1 -> 2 -> 3
~~~

A DFS from 0 visits all four vertices, yet no path returns from 3 to 0. Hence there are **four individual SCCs**.

Even when cycles exist, never merge everything DFS visits into one SCC. Example:

~~~text
0 <-> 1 -> 2 <-> 3
~~~

Vertex 0 reaches 2 and 3, yet from 2 and 3 you cannot return to 0 and 1. The result is `{0,1}` and `{2,3}`.

Tarjan tracks information that `visited` lacks:

- **`index[u]`**: the order in which u is first discovered.
- **`low[u]`**: the earliest discovery timestamp reachable from u's DFS branches **within the still-open SCC portion**, following Tarjan's update rules.
- **Tarjan stack**: stores vertices already discovered but **not yet finalized into an SCC**.
- **`onStack[u]`**: tracks whether a discovered vertex **is still on the Tarjan stack or has already been popped**.

These variables determine when a set of vertices truly has mutual reachability and can be **closed** into an SCC.

## 3. Tarjan's Data Structures

For V vertices `0..V-1`, we maintain:

| Variable | Initial value | Role |
|---|---|---|
| `index[u]` | -1 | DFS discovery order of u; -1 means unvisited |
| `low[u]` | Undefined for unvisited vertices | Lowlink value under Tarjan transitions |
| `onStack[u]` | false | Is u still on the unclosed SCC stack? |
| `stack` | Empty | Vertices discovered but not yet in a completed SCC |
| `nextIndex` | 0 | Incrementing counter assigning `index` |
| `componentOf[u]` | -1 | ID of the SCC containing u; assigned upon popping SCC |
| `components` | Empty list | List of finalized SCC groups |

When DFS first enters u:

~~~text
index[u] = low[u] = nextIndex
nextIndex = nextIndex + 1
stack.push(u)
onStack[u] = true
~~~

Each vertex is **pushed onto the SCC stack once** and **popped once** when its SCC is determined. Never push a vertex that already has an `index`.

### Two Very Different Stacks Often Confused

**Recursive DFS call stack:** active `dfs(u)` function frames, growing and shrinking automatically on recursion entry and return.

**Tarjan stack:** vertices discovered yet **not assigned an SCC**. A `dfs` call may have already returned while the vertex remains on the Tarjan stack waiting for a larger SCC to close.

Therefore:

> **`onStack[u]` does not mean u is currently on the DFS call stack.**

This is why the three-color `GRAY/BLACK` array used for directed cycle detection cannot blindly replace Tarjan's `onStack`. A vertex may finish examining all neighbors yet still need to remain on the SCC stack to merge with an appropriate ancestor.

## 4. Core Formula for Lowlink

After discovering u, inspect each **directed** edge \(u\to v\).

### Case A — v Is Undiscovered

If `index[v] == -1`, recurse into v:

~~~text
dfs(v)
low[u] = min(low[u], low[v])
~~~

Reason: if the subtree at v can reach back to an open vertex with a smaller index, u can follow edge `u→v` to reach it as well. We **propagate lowlink from child to DFS parent**.

### Case B — v Is Discovered and Still on the Tarjan Stack

If `index[v] != -1` and `onStack[v] == true`:

~~~text
low[u] = min(low[u], index[v])
~~~

Edge `u→v` leads to a vertex **whose SCC is not yet closed**, so it may link u with an earlier-discovered open group.

**Note the use of `index[v]`, not `low[v]` in this branch.** This is Tarjan's standard transition rule when encountering a discovered vertex still on the stack. It records the direct edge `u→v`, whereas `low[v]` could already aggregate information from other branches; substituting `low[v]` alters the standard invariant being proven.

### Case C — v Has Already Been Popped from the Stack

If `index[v] != -1` yet `onStack[v] == false`:

~~~text
Do not modify low[u]
~~~

The SCC containing v **is already finalized**. An edge from an open SCC to a finalized SCC **is not evidence of a return path** to merge them. Using `index[v]` here could pull `low[u]` down erroneously, merging components connected only one way.

### Complete Formula

\[
low[u]=\min\left(
index[u],
\ \{low[v]: u\to v,\ v\text{ unvisited when edge is examined}\},
\ \{index[v]: u\to v,\ v\text{ visited and still on stack}\}
\right)
\]

noting that this applies **progressively during DFS**: after Case A we use the completed `low[v]`; in Case B we only use `index[v]` of vertices currently on the stack at that moment. Never interpret this as taking the minimum across all visited vertices **after DFS finishes**; already-popped SCCs must be excluded from lowlink updates.

## 5. When Is an SCC Found?

After inspecting all outgoing edges of u, check:

\[
\boxed{low[u]=index[u].}
\]

If equal, u is the **root of an open SCC** in the DFS structure. Pop vertices from the **top of the Tarjan stack** down to and including u:

~~~text
if low[u] == index[u]:
    component = []
    do:
        w = stack.pop()
        onStack[w] = false
        component.add(w)
        componentOf[w] = component_sequence_number
    while w != u
    record component
~~~

Because the stack stores vertices in discovery order and every closed SCC is popped **as a contiguous block**, the slice from the stack top down to u is precisely that SCC. Vertices below u belong to earlier open components and must not be popped past u.

**Never pop a vertex merely because it finished checking all neighbors.** In Tarjan, a vertex may return from its DFS call yet wait for an ancestor with `low==index` to pop together as one SCC. This is the main difference between the Tarjan stack and the recursion call stack.

### Why Equality?

Initially `low[u]=index[u]`, and every update takes `min`, so `low[u]\le index[u]` always holds.

- If `low[u]<index[u]`, u's DFS subtree connects to a vertex **discovered earlier than u** within the open portion; u cannot close an SCC yet.
- If `low[u]==index[u]`, no lowlink information forces the unclosed group rooted at u to link to any vertex discovered earlier than u. Thus u marks the boundary to finalize this mutually reachable group.

This is a criterion specific to **standard Tarjan's algorithm**, not a universal rule for every DFS algorithm.

## 6. Standard Tarjan Pseudocode

~~~text
tarjan(G):
    for each vertex u:
        index[u] = -1
        onStack[u] = false
        componentOf[u] = -1

    nextIndex = 0
    stack = empty
    components = empty

    for each vertex u in V:
        if index[u] == -1:
            strongConnect(u)

    return components, componentOf


strongConnect(u):
    index[u] = nextIndex
    low[u] = nextIndex
    nextIndex++

    stack.push(u)
    onStack[u] = true

    for v in adj[u]:
        if index[v] == -1:
            strongConnect(v)
            low[u] = min(low[u], low[v])
        else if onStack[v]:
            low[u] = min(low[u], index[v])
        else:
            // v belongs to an already completed SCC
            // do not update low[u]

    if low[u] == index[u]:
        group = empty
        repeat:
            w = stack.pop()
            onStack[w] = false
            componentOf[w] = components.size
            group.add(w)
        until w == u

        components.add(group)
~~~

**The outer loop is mandatory** to find SCCs across **the entire graph**, including vertices unreachable from vertex 0. Calling only `strongConnect(0)` omits vertices outside 0's reachable region.

**A single-vertex SCC is valid**: an isolated vertex or acyclic vertex is still an SCC of size 1 because every vertex reaches itself via a length-0 path. A self-loop `u→u` likewise **does not force a multi-vertex SCC**.

## 7. Running Example: 11 Vertices, Multiple SCCs and One-Way Edges

Consider a directed graph with 11 vertices `0..10`. Edges:

~~~text
0 -> 1
1 -> 2, 3, 6
2 -> 0
3 -> 4
4 -> 5
5 -> 3, 6
6 -> 7
7 -> 6, 8
8 -> 9
9 -> (no outgoing edges)
10 -> (isolated vertex)
~~~

Diagram of the connected groups:

~~~text
      +-------------+
      |   0 -> 1    |
      |   ^    |    |
      |   +-- 2     |
      +-------------+
             | from 1
             v
      +-------------+       +-----------+
      |  3 -> 4     | ----> | 6 <-> 7   | ---> 8 ---> 9
      |  ^    |     |       +-----------+
      |  +-- 5      |
      +-------------+

Also direct edge 1 -> 6.
Vertex 10 is isolated.
~~~

The example graph builds adjacency lists **in the exact order listed**, so the Java program reproduces the exact DFS trace.

The SCCs under mutual reachability are:

\[
\{0,1,2\},\quad
\{3,4,5\},\quad
\{6,7\},\quad
\{8\},\quad
\{9\},\quad
\{10\}.
\]

**Edges `1→3, 1→6, 5→6, 7→8, 8→9` go only one way between groups.** No return path exists to merge distinct groups into a larger SCC.

### DFS Timeline

Scanning vertices in ascending order and neighbors in adjacency-list order:

1. DFS discovers 0 (index 0), 1 (index 1), 2 (index 2).
2. Edge `2→0` hits 0 **still on the stack**, so `low[2]=0`.
3. Backtracks to 1; after propagation, `low[1]=0`.
4. From 1 it visits 3 (index 3), 4 (index 4), 5 (index 5). Edge `5→3` keeps `low[5]=3`.
5. From 5 it visits 6 (index 6), 7 (index 7). Edge `7→6` sets `low[7]` to 6.
6. From 7 it visits 8 (index 8), 9 (index 9). Vertex 9 has no outgoing edges so `low[9]==index[9]`; pops SCC `{9}`. Next 8 also satisfies the condition and pops as `{8}`.
7. Backtracks to 6: `low[6]=6`, pops 7 down to 6 ⇒ SCC **`{6,7}`**.
8. Backtracks to 5, then 4, then 3: `low[3]=3`; pops 5 down to 3 ⇒ SCC **`{3,4,5}`**.
9. Now 1 inspects edge `1→6`. Vertex 6 belongs to an **already-popped** SCC, `onStack[6]=false`, so **`low[1]` is not lowered**. Then 1 finishes and returns to 0.
10. `low[0]=index[0]=0`; pops 2 down to 0 ⇒ SCC **`{0,1,2}`**.
11. The outer loop sees 10 is unvisited, runs `DFS(10)`, and pops singleton SCC **`{10}`**.

**Most important detail:** edge **`1→6`** only allows reaching `{6,7}`; it does not mean 6 can return to 1. Because 6 is already finalized, it must be **ignored** when updating `low[1]`.

### Final `index` and `lowlink` Values

| u | index[u] | low[u] | SCC |
|---:|---:|---:|---|
| 0 | 0 | 0 | {0,1,2} |
| 1 | 1 | 0 | {0,1,2} |
| 2 | 2 | 0 | {0,1,2} |
| 3 | 3 | 3 | {3,4,5} |
| 4 | 4 | 3 | {3,4,5} |
| 5 | 5 | 3 | {3,4,5} |
| 6 | 6 | 6 | {6,7} |
| 7 | 7 | 6 | {6,7} |
| 8 | 8 | 8 | {8} |
| 9 | 9 | 9 | {9} |
| 10 | 10 | 10 | {10} |

Note: `index` and `low` values **depend on DFS traversal order**, and lowlink is determined dynamically as the algorithm executes. **The SCC sets themselves do not depend on traversal order.** Running Tarjan with reordered neighbors can produce different IDs and output order while remaining completely correct.

### Why Are SCCs Popped in "Reverse" Order?

In the example, SCCs emerge as DFS completes the deepest branches first:

~~~text
[9]
[8]
[6,7]
[3,4,5]
[0,1,2]
[10]
~~~

Assigning component IDs by pop order gives:

~~~text
Vertex:         0  1  2  3  4  5  6  7  8  9  10
Component ID:   4  4  4  3  3  3  2  2  1  0   5
~~~

IDs are simply labels **assigned by the algorithm**, not an "importance" ranking or metric of an SCC. To output groups sorted by smallest vertex ID, normalize **after computation**; do not confuse changing print order with altering the result sets.

## 8. Invariants and Correctness Proof

A rigorous proof of Tarjan typically relies on three groups of invariants.

### 8.1. `index` Accurately Reflects Discovery Order

Each vertex is assigned `index[u]` **exactly once** upon starting `DFS(u)`. Indices increase monotonically, so a smaller index indicates earlier discovery.

While processing vertex u, an unvisited neighbor v becomes a **DFS child of u**. Already-visited neighbors never trigger `DFS(v)` a second time.

### 8.2. The Stack Holds Exactly Unassigned Vertices

A vertex is pushed upon discovery. It remains on the stack until an appropriate SCC root pops it; after popping, `onStack[u]` turns false and `componentOf[u]` gets a permanent ID.

Because each vertex is pushed once and popped once, it cannot belong to two different SCCs. Edges to already-popped SCCs are ignored for lowering lowlink so finalized SCCs never merge back into open groups.

This invariant explains why `onStack` matters more than a boolean `visited`: **`visited` only says seen; `onStack` says still eligible to merge within an open SCC**.

### 8.3. Lowlink Captures Links Within the Open DFS Portion

Initializing `low[u]=index[u]` anchors each vertex to its own discovery time.

- When encountering a **new DFS child** v, v's lowlink propagates to u via edge `u→v`.
- When encountering an edge to a **visited and `onStack`** vertex v, v's `index` reflects an open-portion landmark reachable from u.
- When encountering an **already-popped** v, it cannot serve as evidence for merging the active SCC, since v's SCC is already complete and cannot return.

Lowlink is not simply **the smallest index reachable via arbitrary paths in the original graph**. It is a quantity tied to the **DFS context and unclosed stack**. A one-way path to an already-popped SCC must not reduce lowlink.

### 8.4. Why Popping Captures Exactly One SCC

Consider u with `low[u]==index[u]` after processing all outgoing edges:

1. Vertices sitting above u on the stack were discovered in the search region after u opened its SCC. Paths and lowlink updates kept them in the same **unclosed** region as u.
2. If any subset of those vertices had a path back to an open component with index smaller than `index[u]`, lowlink would propagate that smaller index up to u, contradicting `low[u]==index[u]`.
3. Since u is the earliest anchor needed in this group, popping the stack slice from the top down to u produces a **maximal SCC**.
4. Vertices below u are not popped because they belong to regions discovered before u and have not been shown to share a group with u.
5. After popping, this SCC never merges with any other SCC, and ignoring edges pointing to it when computing future lowlinks is safe.

The full argument can be formalized via DFS tree properties and mutual reachability. What matters for correct implementation is **never breaking these three invariants** and using the exact lowlink update formulas. Replacing `onStack` with `visited`, or popping upon `dfs(u)` return rather than `low==index`, invalidates the proof.

### 8.5. Completeness and Disjointness

The outer loop inspects every u lacking an index, ensuring every vertex in the graph is explored. Each vertex stays on the stack until its SCC closes, so no vertex is omitted. Because each vertex pops once, SCCs form a **disjoint partition** of V.

**Relational correctness:** if two vertices pop in the same group, they belong to an SCC under Tarjan's criterion; if two vertices belong to a true SCC of the graph, lowlink and stack rules prevent splitting them into separate groups.

## 9. Condensation DAG

Once `componentOf[u]` is computed, we can **contract each SCC into a single vertex**. For every original edge \(u\to v\):

- If `componentOf[u]==componentOf[v]`: the edge lies **inside the same SCC**, so omit it from the condensation graph.
- Otherwise: add edge \(\operatorname{comp}(u)\to\operatorname{comp}(v)\) to the condensation graph.

**Deduplicate** edges between the same SCC pair when multiple original edges share endpoints, keeping the DAG adjacency list clean.

### Why Is the Condensation Guaranteed to Be a DAG?

Suppose the condensation graph has a cycle:

\[
C_0\to C_1\to \cdots\to C_k\to C_0.
\]

Inside each SCC, all vertices reach one another. A cycle among SCCs allows moving from any vertex in \(C_i\) to any vertex in \(C_j\) and back by chaining connecting edges with internal paths. Hence all SCCs on the cycle would actually form **one larger SCC**, contradicting their maximality as distinct strongly connected components.

Therefore the condensation graph **contains no directed cycles**.

### Condensation Graph of the Example

With pop-order SCC IDs from Section 7, the edge relationships are:

~~~text
SCC 4 ({0,1,2}) -> SCC 3 ({3,4,5})
SCC 4 ({0,1,2}) -> SCC 2 ({6,7})
SCC 3 ({3,4,5}) -> SCC 2 ({6,7})
SCC 2 ({6,7})   -> SCC 1 ({8})
SCC 1 ({8})     -> SCC 0 ({9})
SCC 5 ({10})    -> (no edges)
~~~

The DAG adjacency list by ID (sorted/deduplicated) is:

~~~text
[[], [0], [1], [2], [2, 3], []]
~~~

The condensation graph is useful for **DP on DAGs**, counting/aggregating source or sink SCCs, analyzing dependency orders, and analyzing cyclic behavior at the group level rather than vertex by vertex.

**Note:** the number of **source** SCCs (`indegree=0`) or **sink** SCCs (`outdegree=0`) is a property of the condensation DAG. It does not equal the number of roots in the initial DFS forest. Nor are SCC IDs guaranteed to be in ascending topological order if renumbered arbitrarily; compute actual indegrees or topological order when needed.

## 10. Java 17+: Runnable Tarjan Implementation and Condensation DAG

The program below implements **standard Tarjan SCC** using recursive DFS. It uses `ArrayDeque<Integer>` for the SCC stack and `TreeSet<Integer>` to deduplicate inter-SCC edges in the condensation graph.

**Conventions:**

- Vertices are `0..vertices-1`; the graph is **directed**.
- `index=-1` indicates undiscovered.
- SCC groups **are finalized in pop order**, while each group is **sorted ascending for printing** to simplify verification.
- `componentOf[v]` is the group's index in the returned list.
- `onStack` differs from `visited`: only vertices whose SCC is not yet finalized stay `onStack`.
- Rejects invalid edge endpoints; empty graph `V=0` returns an empty SCC list.
- Java recursion stack depth can be too deep on massive path graphs; Section 13 discusses the iterative alternative.

Save as **`TarjanSccDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.TreeSet;

public class TarjanSccDemo {
    record SccResult(
        List<List<Integer>> components,
        int[] componentOf,
        int[] index,
        int[] lowlink
    ) {}

    static List<List<Integer>> buildGraph(int vertices, int[][] edges) {
        Objects.requireNonNull(edges, "edges");
        if (vertices < 0) {
            throw new IllegalArgumentException("negative vertex count");
        }
        List<List<Integer>> graph = new ArrayList<>();
        for (int u = 0; u < vertices; u++) {
            graph.add(new ArrayList<>());
        }
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2
                    || edge[0] < 0 || edge[0] >= vertices
                    || edge[1] < 0 || edge[1] >= vertices) {
                throw new IllegalArgumentException("invalid edge");
            }
            graph.get(edge[0]).add(edge[1]);
        }
        return graph;
    }

    static SccResult tarjan(List<List<Integer>> graph) {
        Objects.requireNonNull(graph, "graph");
        int n = graph.size();
        for (List<Integer> next : graph) {
            if (next == null) {
                throw new IllegalArgumentException("null adjacency list");
            }
            for (Integer v : next) {
                if (v == null || v < 0 || v >= n) {
                    throw new IllegalArgumentException("invalid neighbor");
                }
            }
        }
        return new TarjanSearch(graph).solve();
    }

    static final class TarjanSearch {
        private final List<List<Integer>> graph;
        private final int[] index;
        private final int[] lowlink;
        private final int[] componentOf;
        private final boolean[] onStack;
        private final ArrayDeque<Integer> stack = new ArrayDeque<>();
        private final List<List<Integer>> components = new ArrayList<>();
        private int nextIndex = 0;

        TarjanSearch(List<List<Integer>> graph) {
            this.graph = graph;
            int n = graph.size();
            index = new int[n];
            lowlink = new int[n];
            componentOf = new int[n];
            onStack = new boolean[n];
            Arrays.fill(index, -1);
            Arrays.fill(componentOf, -1);
        }

        SccResult solve() {
            for (int u = 0; u < graph.size(); u++) {
                if (index[u] == -1) {
                    dfs(u);
                }
            }
            return new SccResult(
                List.copyOf(components),
                componentOf.clone(),
                index.clone(),
                lowlink.clone()
            );
        }

        private void dfs(int u) {
            index[u] = lowlink[u] = nextIndex++;
            stack.push(u);
            onStack[u] = true;

            for (int v : graph.get(u)) {
                if (index[v] == -1) {
                    // Tree edge to an undiscovered descendant.
                    dfs(v);
                    lowlink[u] = Math.min(lowlink[u], lowlink[v]);
                } else if (onStack[v]) {
                    // Edge to an unfinished SCC. Use index[v],
                    // NOT lowlink[v], for an already visited v.
                    lowlink[u] = Math.min(lowlink[u], index[v]);
                }
                // Already assigned SCC: no lowlink update.
            }

            if (lowlink[u] == index[u]) {
                int componentId = components.size();
                List<Integer> group = new ArrayList<>();

                while (true) {
                    int v = stack.pop();
                    onStack[v] = false;
                    componentOf[v] = componentId;
                    group.add(v);
                    if (v == u) {
                        break;
                    }
                }
                Collections.sort(group); // Display normalization only.
                components.add(List.copyOf(group));
            }
        }
    }

    static List<List<Integer>> condensation(
        List<List<Integer>> graph, SccResult result
    ) {
        int count = result.components().size();
        List<TreeSet<Integer>> outgoing = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            outgoing.add(new TreeSet<>());
        }

        for (int u = 0; u < graph.size(); u++) {
            int cu = result.componentOf()[u];
            for (int v : graph.get(u)) {
                int cv = result.componentOf()[v];
                if (cu != cv) {
                    outgoing.get(cu).add(cv);
                }
            }
        }

        List<List<Integer>> dag = new ArrayList<>();
        for (TreeSet<Integer> set : outgoing) {
            dag.add(List.copyOf(set));
        }
        return List.copyOf(dag);
    }

    public static void main(String[] args) {
        int[][] edges = {
            {0, 1}, {1, 2}, {2, 0},
            {1, 3}, {3, 4}, {4, 5}, {5, 3},
            {5, 6}, {6, 7}, {7, 6},
            {7, 8}, {8, 9}, {1, 6}
        };
        List<List<Integer>> graph = buildGraph(11, edges);
        SccResult result = tarjan(graph);

        System.out.println("Tarjan SCCs: "
            + result.components());
        System.out.println("Component ID by vertex: "
            + Arrays.toString(result.componentOf()));
        System.out.println("Index: "
            + Arrays.toString(result.index()));
        System.out.println("Lowlink: "
            + Arrays.toString(result.lowlink()));
        System.out.println("Same SCC 0,2: "
            + (result.componentOf()[0] == result.componentOf()[2]));
        System.out.println("Same SCC 0,4: "
            + (result.componentOf()[0] == result.componentOf()[4]));
        System.out.println("Condensation DAG: "
            + condensation(graph, result));

        List<List<Integer>> special = buildGraph(
            3, new int[][] {
                {0, 0}, {0, 1}, {0, 1}, {1, 2}, {2, 1}
            }
        );
        System.out.println("Self-loop/parallel SCCs: "
            + tarjan(special).components());

        List<List<Integer>> chain = buildGraph(
            4, new int[][] {{0, 1}, {1, 2}, {2, 3}}
        );
        System.out.println("DAG SCCs: "
            + tarjan(chain).components());
        System.out.println("Empty graph SCCs: "
            + tarjan(buildGraph(0, new int[][] {})).components());

        try {
            buildGraph(3, new int[][] {{0, 3}});
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid edge rejected: "
                + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac TarjanSccDemo.java
java TarjanSccDemo
~~~

**Exact stdout with the given data:**

~~~text
Tarjan SCCs: [[9], [8], [6, 7], [3, 4, 5], [0, 1, 2], [10]]
Component ID by vertex: [4, 4, 4, 3, 3, 3, 2, 2, 1, 0, 5]
Index: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
Lowlink: [0, 0, 0, 3, 3, 3, 6, 6, 8, 9, 10]
Same SCC 0,2: true
Same SCC 0,4: false
Condensation DAG: [[], [0], [1], [2], [2, 3], []]
Self-loop/parallel SCCs: [[1, 2], [0]]
DAG SCCs: [[3], [2], [1], [0]]
Empty graph SCCs: []
Invalid edge rejected: invalid edge
~~~

### 10.1. Mapping Code to Tarjan's Formula

- `index[u] = lowlink[u] = nextIndex++`: assigns discovery order and initializes lowlink to the same value.
- `stack.push(u)` and `onStack[u]=true`: retains u in the unclosed SCC set.
- Branch `index[v]==-1`: runs child DFS and takes `min` with **`lowlink[v]`**.
- Branch `onStack[v]`: `v` is already visited and still unclosed; takes `min` with **`index[v]`**.
- Remaining branch: `v` belongs to a closed SCC, **no update**.
- `lowlink[u]==index[u]`: pops cleanly down to `u`, assigning the same `componentId` to every popped vertex.
- `Collections.sort(group)` only changes **display formatting** within each SCC, without changing how Tarjan finds components.
- The `for (u=0;u<n;u++)` loop ensures even **isolated vertex 10** is processed.

### 10.2. Why Does Condensation Use `TreeSet`?

Multiple original edges may connect the same pair of SCCs. A condensation DAG usually only needs to know whether **at least one edge** exists between that SCC pair. `TreeSet<Integer>` both deduplicates and sorts destination IDs ascending, making stdout easy to verify.

Deduplicating edges does not change DAG reachability. If an application requires **counting parallel edges** between two SCCs, do not collapse them with `TreeSet`; store counts explicitly per specification.

### 10.3. Arrays Inside Java Records Remain Mutable

`SccResult` is a `record`, yet `int[] componentOf`, `index`, `lowlink` remain mutable arrays via their accessors. The solver clones them on return to isolate internal state, though **it does not clone on every accessor call**.

The demo only reads data after solving. For multi-consumer production APIs, expose read-only query methods, defensive copies in accessors, or immutable structures so callers cannot corrupt result consistency.

## 11. Counterexample: Why Must We Check `onStack`?

Consider the graph:

~~~text
0 -> 1 -> 2
     |
     +----> 3
~~~

There are no return edges, so each vertex is a singleton SCC. Traversing from 0:

1. `DFS(0)` goes to 1 then 2; vertex 2 is popped as SCC `{2}`.
2. Returns to 1 and continues to 3; vertex 3 is popped as SCC `{3}`.
3. 1 is popped as `{1}`, then 0 as `{0}`.

If the algorithm later encounters an edge to an **already-popped** vertex, that edge does not make the two SCCs strongly connected.

More concretely, add edge `0→2`:

~~~text
0 -> 1 -> 2
|         ^
+---------+
~~~

Returning to 0 after the branch through 1, vertex 2 has already popped. Edge `0→2` only confirms 0 **reaches** 2, with no path `2→0`. Updating `low[0]=min(low[0],index[2])` happens to cause no harm here only because `index[2] > index[0]`; however, on cross edges to completed SCCs discovered **earlier than u**, taking that index can pull `low[u]` down too far and merge unrelated components.

An even clearer failing example:

~~~text
      0
     / \
    v   v
    1   2
        |
        v
        1
~~~

Adjacency lists `adj[0]=[1,2]`, `adj[1]=[]`, `adj[2]=[1]`:

- `DFS(0)` enters 1 first. SCC `{1}` is popped immediately.
- Next 0 enters 2; 2 has edge `2→1`, yet `onStack[1]=false`.
- If you **wrongly** use `index[1]` to lower `low[2]`, you get `low[2]=index[1]=1 < index[2]=2`. Then 2 will not pop as an independent SCC in `DFS(2)`, and can get falsely merged when 0 pops.
- The **correct** code ignores the edge to popped 1, keeping `low[2]=index[2]=2`; `{2}` pops separately. The true SCCs remain `{0}`, `{1}`, `{2}`.

This is why **knowing "vertex was visited" is not enough**. Membership on the **Tarjan stack** determines whether an edge to a discovered vertex can update lowlink.

## 12. Edge Cases: Self-Loops, Parallel Edges, Disconnected Graphs

### 12.1. A Vertex with No Edges

An isolated vertex u has `low[u]==index[u]` right after initialization. With no neighbors to alter lowlink, the algorithm pops `{u}` as a singleton SCC.

### 12.2. Self-Loop `u→u`

When `DFS(u)` sees an edge to `u` itself, `onStack[u]=true`, so:

\[
low[u]=\min(low[u],index[u])=index[u].
\]

A self-loop is a cycle of length 1, yet **requires no additional vertices** in the SCC. `{u}` remains a valid SCC.

### 12.3. Parallel Edges

Two identical edges `u→v` may be examined twice. After the first, `v` is discovered; the second finds `v` either `onStack` or already popped. Tarjan's rules remain valid; each vertex is still pushed/popped once. Complexity in terms of E includes **parallel edges**.

### 12.4. Graph with No Edges

V vertices and `E=0` yield exactly **V singleton SCCs**—never one empty SCC holding all vertices.

### 12.5. Empty Graph

`V=0` has no vertices, so the SCC list is **empty `[]`**. If an application API requires at least one vertex, it may reject empty input; the demo permits `V=0` and returns empty results.

### 12.6. Disconnected Graphs

The outer loop `for u in 0..V-1` starts a new DFS at any vertex with `index=-1`. Thus Tarjan processes **all SCCs**, not just those reachable from vertex 0. Pop order varies with DFS, while the component partition is unique.

### 12.7. All Vertices in One SCC

In cycle `0→1→...→(V-1)→0`, each later vertex propagates lowlink back to `index[0]`. When `DFS(0)` finishes, `low[0]==index[0]` and **all V vertices** pop as a single SCC.

### 12.8. DAG

In a DAG, no two distinct vertices reach each other in both directions, otherwise a cycle would exist. Hence **all SCCs are singletons**. Running on chain `0→1→2→3` outputs `[[3],[2],[1],[0]]` in pop order.

## 13. Complexity: Why O(V+E)?

Assume the graph uses an **adjacency list**.

- DFS is called **once** per vertex, since `index[u]` becomes non-`-1` upon discovery.
- Each edge \(u\to v\) is examined **once** while scanning `adj[u]`.
- Each vertex is **pushed once** and **popped once** from the Tarjan stack.
- Each `Math.min`, `onStack` toggle, ID assignment, and pop check takes O(1).

Therefore:

\[
\boxed{T_{\text{Tarjan}}=O(V+E).}
\]

The arrays `index`, `lowlink`, `onStack`, `componentOf`, and the Tarjan stack each take at most O(V) space. The recursion stack can reach depth O(V):

\[
\boxed{S_{\text{aux}}=O(V)}
\]

beyond graph storage and result lists.

**Output formatting cost in the demo:** the code sorts vertices inside **each SCC**, adding \(\sum_i O(|C_i|\log|C_i|)\le O(V\log V)\) time. This is **output normalization overhead**, not required by Tarjan itself. Omitting `Collections.sort(group)` keeps pure SCC computation strictly **O(V+E)**.

**Condensation DAG construction cost:** each edge is visited once, yet the demo uses `TreeSet` to deduplicate/sort IDs, taking O(log C) per insertion where C is the SCC count. Thus the illustrative condensation builder has an \(O(V+E\log V)\) bound rather than O(V+E) due to balanced trees. One can use `HashSet` for expected O(1) insertion (producing unsorted lists) for expected O(V+E), or marker arrays keyed by SCC ID to deduplicate in linear time when appropriate.

### Java Call Stack Overflow

Standard Tarjan in the demo uses **recursion**. On graphs with long paths (e.g., hundreds of thousands of chained vertices), Java may throw `StackOverflowError`, even though theoretical auxiliary space is O(V).

An **iterative** Tarjan implementation can maintain an explicit frame stack storing `vertex`, `nextNeighborIndex`, and a "just returned from child" state to update the parent's lowlink at the exact right moment. However, you must keep **two distinct stacks/roles**: the DFS frame stack controlling traversal and the Tarjan stack holding unfinalized SCC vertices. Never collapse both into one stack without redesigning the invariants.

If V is huge and recursion must be avoided, consider a well-tested iterative Tarjan or another iterative SCC algorithm. Never fall back to visited-only DFS, which loses SCC semantics.

### Adjacency Matrix

If storing the graph in a **V×V adjacency matrix**, scanning all neighbors of each `u` takes V steps, raising traversal time to **O(V²)**. The O(V+E) bound relies on adjacency lists or edge iterators proportional to actual edge count.

## 14. Comparing Tarjan and Kosaraju

Both find SCCs in **O(V+E)** on adjacency lists.

| Feature | Tarjan | Kosaraju |
|---|---|---|
| Full-graph DFS passes | Usually **one pass** | **Two passes** |
| Core state | `index`, `lowlink`, SCC stack, `onStack` | Finish order, reversed graph, `visited` |
| Needs transpose graph? | **No** | **Yes**, or equivalent reverse-edge traversal |
| Closing an SCC | When `low[u]==index[u]`, pop down to u | DFS on transpose in appropriate finish order |
| Complexity | O(V+E) | O(V+E) |
| Error-prone points | `onStack`, two lowlink update branches | Finish order and pass 2 edge orientation |

**Tarjan** is convenient when wanting single-pass SCCs without allocating a transpose graph. **Kosaraju** has an intuitive two-pass structure once DFS finish order is understood. Fewer DFS passes do not automatically mean faster runtime in every codebase or input; constant factors, memory layout, DFS depth, and graph structure still matter.

## 15. Common Pitfalls

1. **Using only `visited`** and merging everything reached from a source into one SCC.
2. **Forgetting the outer loop**, missing SCCs unreachable from vertex 0.
3. **Using `lowlink` for both edge cases**, instead of `low[v]` for a new DFS child and `index[v]` for a visited `onStack` vertex.
4. **Failing to check `onStack`** on visited vertices, letting an edge to a closed SCC pull lowlink down falsely.
5. **Popping whenever `dfs(u)` returns**, instead of popping only when `low[u]==index[u]`.
6. **Popping only `u`** when `low[u]==index[u]`, leaving other vertices of the same SCC above it on the stack.
7. **Popping past `u`**, pulling in vertices from other open SCCs.
8. **Forgetting to set `onStack[v]=false`** on pop, causing later edges to treat `v` as still mergeable.
9. **Forgetting to assign `componentOf[v]`** to every popped vertex.
10. **Initializing `index` to 0 and checking `index==0` as unvisited**, when the first discovered vertex also gets 0.
11. **Forgetting to increment `nextIndex`** upon discovering a new vertex, giving multiple vertices the same index.
12. **Confusing `index`/`lowlink` with distance or DFS depth**; they are discovery timestamps and aggregated min timestamps, not shortest paths.
13. **Confusing the Tarjan stack with the DFS call stack**, popping early or using GRAY as `onStack`.
14. **Merging SCCs joined by one-way edges** because A reaches B.
15. **Assuming pop order / SCC IDs are unique**, writing tests asserting a fixed order even when neighbor order varies.
16. **Equating singleton SCCs with isolated vertices**, forgetting that a DAG vertex with outgoing edges can still be a singleton SCC.
17. **Mishandling self-loops**, even though they do not change SCC vertex membership.
18. **Accidentally stripping parallel edges by mutating the graph** when edge multiplicity matters, or forgetting E includes parallel edges in complexity.
19. **Running SCCs on an inadvertently reversed graph**; the SCC partition is invariant under full reversal, yet traversal order and condensation orientation flip.
20. **Keeping internal edges during SCC contraction**, creating self-loops in the condensation DAG and falsely detecting cycles.
21. **Failing to deduplicate condensation DAG arcs** when only reachability relations are desired.
22. **Ignoring Java recursion stack limits**, causing theoretical O(V+E) code to crash on deep chains.
23. **Using too small an `int` for weights/sums in downstream problems**, though Tarjan itself only stores vertex indices.
24. **Conflating pure Tarjan O(V+E) with SCC/DAG sorting overhead**, which introduces log factors.
25. **Exposing shared mutable result arrays**, letting callers accidentally corrupt group IDs after execution.

## 16. Workflow for Applying Tarjan to a New Graph Problem

1. **Verify edge orientation.** SCCs mean two-way reachability in directed graphs. If input is undirected and asks for connected components, plain BFS/DFS suffices.
2. **Check vertex domain.** Ensure valid IDs, include isolated vertices, and clarify self-loop and parallel-edge handling.
3. **Build adjacency lists.** Follow original edge directions; never auto-add reverse edges.
4. **Initialize all `index=-1`**, `onStack=false`, empty stack, `nextIndex=0`.
5. **Cover the whole graph.** For every unvisited `u`, call `strongConnect(u)`.
6. **Discover `u`.** Set `index` and `lowlink` to `nextIndex++`; push `u` and mark `onStack`.
7. **Inspect each edge `u→v`.** If `v` is unvisited, `DFS(v)` and `min` with `low[v]`. If `v` is visited and `onStack`, `min` with `index[v]`. If `v` was already popped, skip for lowlink.
8. **Pop only when `low[u]==index[u]`.** Pop down to `u`, clear `onStack`, assign the same `componentId`.
9. **Validate the partition.** Every vertex must have one `componentId` in `[0,C-1]`; total SCC sizes must equal V.
10. **If the problem needs a condensation DAG**, create one node per SCC, add edges between distinct IDs, and handle parallel arcs per spec.
11. **Compute on the condensation DAG** as needed for DP, topological sort, source/sink SCC counts, or cycle-collapsed logic.
12. **Test on small graphs** featuring one-way edges, cycles, cross edges to popped SCCs, isolated vertices, self-loops, and parallel edges.
13. **Assess V/E bounds and recursion depth**, picking an implementation matching memory and max depth limits.

### Verifying with an Independent Oracle on Tiny Graphs

For small V, run BFS/DFS from **every vertex u** to compute reachability matrix `reach[u][v]` (or use Floyd–Warshall). Then:

\[
u\sim v \iff reach[u][v]\ \land\ reach[v][u].
\]

The equivalence classes of this relation must match Tarjan's SCCs **independent of ID/pop order**. This provides a strong check against `lowlink`/`onStack` bugs.

Additionally verify that the condensation DAG is truly acyclic; a cycle among distinct IDs signals either wrong SCCs or a condensation builder bug.

## 17. Self-Check Exercises

**Exercise 1 — One-way SCC.** With single edge `0→1`, how many SCCs exist?

*Answer:* **Two**: `{0}` and `{1}`. 0 reaches 1, yet 1 cannot reach 0.

**Exercise 2 — Backward edge.** With `0→1→2→0`, what SCCs does Tarjan produce?

*Answer:* **One SCC** `{0,1,2}`, since every vertex reaches every other along the cycle.

**Exercise 3 — New DFS child.** When `u` traverses neighbor `v` with `index[v]=-1`, after `DFS(v)` finishes, do you update `low[u]` with `index[v]` or `low[v]`?

*Answer:* **`low[v]`**, because `v` is a **new DFS child** and lowlink reachability from `v`'s entire subtree must propagate back to `u`.

**Exercise 4 — Visited vertex still `onStack`.** If `v` already has an `index` and `onStack[v]=true`, what is the update formula?

*Answer:* `low[u]=min(low[u],index[v])`. Never blindly use `low[v]` in this branch.

**Exercise 5 — Already-popped vertex.** If `u` has an edge to `v` whose SCC is already closed (`onStack[v]=false`), what do you do?

*Answer:* **Do not update `low[u]`** from this edge. A one-way edge into another SCC does not imply mutual reachability.

**Exercise 6 — Pop criterion.** When may an SCC group be popped from the Tarjan stack?

*Answer:* After examining all neighbors of `u`, if **`low[u]==index[u]`**, pop continuously up to and including `u`. Never pop individual vertices merely because their DFS call returns.

**Exercise 7 — Tarjan stack vs. call stack.** Can a vertex have returned from its DFS call while remaining `onStack=true`?

*Answer:* **Yes.** It may be waiting to join an SCC rooted at an ancestor or an open group. The Tarjan stack is distinct from the recursion call stack.

**Exercise 8 — Singleton SCC.** If vertex `u` has self-loop `u→u`, must `u`'s SCC contain another vertex?

*Answer:* **No.** `{u}` remains an SCC if no other vertex can both be reached from `u` and return to `u`.

**Exercise 9 — Condensation DAG.** Why can there be no cycle among SCCs in the condensation graph?

*Answer:* A cycle among SCCs would allow every group on the cycle to reach every other in both directions, forcing them into **one larger SCC**, contradicting initial maximality.

**Exercise 10 — Complexity.** Why does Tarjan run in O(V+E) using an adjacency list?

*Answer:* Each vertex is discovered once, each edge is inspected once, and each vertex is pushed/popped from the SCC stack once. All `lowlink` and `onStack` updates take O(1).

**Exercise 11 — Misleading cross edge.** Given `0→1`, `0→2`, `2→1`, when DFS walks `0→1`, pops `{1}`, and then visits `2→1`, should `low[2]` be lowered using `index[1]`?

*Answer:* **No.** 1 has already been popped; lowering `low[2]` could prevent popping singleton SCC `{2}` and wrongly merge it with `{0}`.

**Exercise 12 — Disconnected graph.** If DFS from 0 does not reach vertex 10, will Tarjan skip 10?

*Answer:* **No**, when implemented properly. The outer loop sees `index[10]=-1`, calls `DFS(10)`, and records SCC `{10}`.

**Exercise 13 — Comparison.** How do Tarjan and Kosaraju differ structurally?

*Answer:* Tarjan uses **one DFS pass with `index`/`lowlink`/SCC stack**; Kosaraju uses **finish order, a transposed graph, and two DFS passes**. Both run in O(V+E) time.

**Exercise 14 — Output ordering.** If neighbor order changes while edges stay the same, may the SCC list and IDs change?

*Answer:* **Pop order and IDs may change**, yet **the vertex sets of each SCC must not change**. When testing, normalize each set and the list of sets if no specific ordering is required.

**Summary:** Tarjan finds **SCCs of a directed graph** in **O(V+E)** using **a single DFS pass**, `index`, `lowlink`, and a stack of unclosed vertices. Rules to remember: **new DFS child ⇒ `min` with `low[v]`**; **visited and `onStack` ⇒ `min` with `index[v]`**; **already popped ⇒ ignore**. When `low[u]==index[u]`, pop from the stack down to `u` to form an SCC. Contracting SCCs always produces a **DAG**, forming the foundation for many downstream algorithms.
