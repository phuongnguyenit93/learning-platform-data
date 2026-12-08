# Cycle Detection in Directed Graphs

A **directed cycle** is a path following edge directions that ends back at its starting vertex. Cycle detection helps validate task dependency systems, course prerequisites, build/program-analysis pipelines, and the existence condition for **topological sorting**.

There are two fundamental techniques, both running in **O(V+E)** when using adjacency lists:

- **Three-color DFS (WHITE, GRAY, BLACK):** an edge leading to a GRAY vertex currently on the DFS stack proves a cycle. Using a `parent` array, you can **reconstruct a concrete cycle**.
- **Kahn's algorithm (removing indegree-0 vertices):** if fewer than V vertices can be removed, the graph has a cycle; otherwise the removal order is a **topological order**.

This lesson belongs to **Graph Traversal**. It explains correctness conditions, invariants, witness construction, disconnected graphs, self-loops, parallel edges, proofs, a standalone Java 17 program, exhaustive testing, and practical pitfalls.

## 1. Definition and Differences from Undirected Graphs

A directed graph \(G=(V,E)\) has edges \(u\to v\). This edge allows going only from u to v, **not automatically** from v back to u.

A **simple directed cycle** consists of edges:

\[
v_0\to v_1\to\cdots\to v_{k-1}\to v_0,\quad k\ge1,
\]

where vertices \(v_0,\ldots,v_{k-1}\) are distinct. When printing a cycle, repeat the starting vertex at the end to represent the closing edge: `[v0, v1, ..., v0]`.

Example:

~~~text
0 → 1 → 2
↑       |
└───────┘

Closed directed walk: 0→1→2→0
Witness list: [0, 1, 2, 0]
~~~

Cases to remember:

| Graph | Cycle? | Explanation |
| --- | --- | --- |
| Single vertex 0, no edges | No | No edge to traverse |
| Only `0→1` | No | No path back to 0 |
| `0→1, 1→0` | Yes | Two-edge cycle `[0,1,0]` |
| `0→0` | Yes | Self-loop is a one-edge cycle `[0,0]` |
| Two same-direction edges `0→1` | No | Parallel edges create no return path |
| `0→1, 1→2, 2→0` | Yes | Three-edge cycle |
| `0→1,0→2,1→3,2→3` | No | Two branches converging at 3 still form a DAG |

**Self-loops** are valid cycles. Two **same-direction** parallel edges only increase edge count and do not create a cycle. If two vertices have **bidirectional** edges, that is a two-edge cycle.

### DAGs and Topological Sorting

A directed graph **with no cycles** is called a DAG (*Directed Acyclic Graph*). A topological order is a list containing **each vertex exactly once** such that for every edge \(u\to v\), u appears **before** v.

Fundamental property:

\[
\boxed{\text{A finite directed graph is a DAG}
\iff \text{a complete topological order exists}.}
\]

If a cycle \(v_0\to v_1\to\cdots\to v_0\) exists, ordering constraints require \(v_0\) before \(v_1\), ..., and eventually before \(v_0\) itself, which is impossible.

**The graph need not be connected.** One component may be acyclic while another has a cycle. To conclude for the whole graph, traverse all vertices, not just those reachable from 0.

## 2. Data Representation and Edge Direction

With n vertices numbered `0..n-1`, adjacency list:

~~~text
adj[u] = vertices v such that edge u→v exists
~~~

Diamond DAG example:

~~~text
0 → 1 → 3
 \      ↑
  → 2 ─┘

adj[0] = [1,2]
adj[1] = [3]
adj[2] = [3]
adj[3] = []
~~~

With n vertices and m edges, building adjacency lists takes **O(n+m)** time and space. An edge `u→v` is added only to `adj[u]`, **never to `adj[v]`** unless input actually contains the reverse edge.

**Indegree** `indegree[v]` is the **number of incoming edges into v**, not the number of distinct predecessor vertices. Two parallel edges `0→1` make `indegree[1]=2`. Kahn's algorithm must decrement both when processing 0.

The demo program accepts self-loops and parallel edges, while requiring non-negative n, valid endpoints in `0..n-1`, and no mid-run mutation of adjacency lists.

## 3. Why Is Boolean `visited` Alone Insufficient?

A common wrong approach: "in DFS, seeing an edge to **any already-visited vertex** means there is a cycle."

The counterexample is precisely the diamond DAG:

~~~text
0→1→3
↓   ↑
2───┘
~~~

Suppose DFS from 0 visits 1 then 3 and finishes that branch. Later DFS backtracks to 0, visits 2, and sees edge `2→3`. Vertex 3 is already visited, yet **is no longer on the active branch**; this edge forms no cycle.

We must distinguish **currently exploring** from **finished exploring**. Three-color DFS represents:

| Color | Value | Meaning |
| --- | ---: | --- |
| **WHITE** | 0 | Not yet started |
| **GRAY** | 1 | Currently on the DFS call stack |
| **BLACK** | 2 | Finished all outgoing edges |

When `dfs(u)` starts, set `color[u]=GRAY`. After scanning all outgoing edges without finding a cycle, set `color[u]=BLACK`.

When inspecting edge **u→v**:
- **WHITE:** v is unvisited; set `parent[v]=u` and recurse into v.
- **GRAY:** v is an **active ancestor** of u in the DFS tree; this edge is a **back edge**, proving a cycle exists.
- **BLACK:** v is finished; this edge is **not cycle evidence**, continue traversal.

If you prefer not to use colors, use two boolean arrays `visited[]` and `onStack[]`. Only `onStack[v]==true` corresponds to seeing GRAY, not `visited[v]==true` in general.

### The GRAY Invariant

During recursive DFS, currently GRAY vertices form the chain of **ancestors leading to the current vertex** along tree edges. If edge \(u\to v\) finds v GRAY, a tree-edge path already exists:

\[
v\to\cdots\to u.
\]

Adding edge \(u\to v\) closes a cycle. BLACK vertices may have been on the DFS path earlier, yet already returned; they are no longer active ancestors.

### Covering All Components

You need an outer loop:

~~~text
for start = 0 .. n-1:
    if color[start] == WHITE:
        dfs(start)
~~~

Calling only `dfs(0)` can miss cycles in disconnected components. Each vertex transitions from WHITE to GRAY once, so total time remains linear in vertices and edges.

## 4. Reconstructing a Cycle When Seeing an Edge to GRAY

Problems asking only `true/false` can stop immediately upon finding a back edge. To **print a cycle** as a witness, maintain the **`parent`** array.

Suppose at u we see edge `u→v` with v GRAY. Since v is an ancestor of u, `parent` records tree edges from v down to u. Do:

1. Start `x=u`, append x to `reversed`.
2. While `x!=v`, set `x=parent[x]` and append x. The list becomes `[u,...,v]`, running opposite to tree edges.
3. **Reverse** the list to `[v,...,u]`.
4. Append v again at the end. The final list `[v,...,u,v]` is a cycle following **actual edge directions**.

Example:

~~~text
0 → 1 → 2 → 0
        |
        ↓
        3
~~~

Traversing from 0: `parent[1]=0`, `parent[2]=1`; at 2 we hit an edge to GRAY 0.

~~~text
u=2, v=0
Backward parent chain: [2,1,0]
Reversed:              [0,1,2]
Close loop:            [0,1,2,0]
~~~

Vertex 3 is in the graph yet **does not belong to this cycle**.

For a self-loop `u→u`, `reversed` holds only `[u]`, and appending `v=u` gives `[u,u]`.

**Never walk `parent` chains on edges to BLACK.** When v is BLACK, it is not guaranteed to be an ancestor; walking `parent` from u may never reach v or may form a wrong-direction sequence.

### Three-Color DFS Pseudocode

~~~text
color[] = WHITE; parent[] = -1

visit(u):
    color[u] = GRAY
    for v in adj[u]:
        if color[v] == WHITE:
            parent[v] = u
            if visit(v) found a cycle: return true
        else if color[v] == GRAY:
            reconstruct [v,...,u,v] using parent
            return true
    color[u] = BLACK
    return false

for start in 0 .. n-1:
    if color[start] == WHITE and visit(start):
        return reconstructed cycle

return no cycle
~~~

Once a cycle is found, we can return immediately without turning remaining GRAY vertices BLACK, because the task is finished. If colors must be reused afterward, design proper state cleanup.

### Complexity

With adjacency lists, each vertex starts traversal at most once and each edge is inspected at most once:

\[
\boxed{O(V+E)\ \text{time};\quad O(V)\ \text{auxiliary space}.}
\]

Auxiliary space covers colors, `parent`, recursion stack, and the returned cycle. The adjacency-list graph itself takes O(V+E) separately.

**Java recursion limit:** on very long paths, recursive DFS can trigger `StackOverflowError`. You can convert to an **explicit stack** of `(vertex, nextEdgeIndex)` frames, keeping GRAY until the frame completes and only then switching to BLACK. Never mark BLACK immediately upon pushing onto the stack.

## 5. Kahn's Algorithm: Peeling Indegree-0 Vertices and Checking Topological Order

An approach to cycle detection **distinct from DFS** is Kahn's algorithm:

1. Compute `indegree[v]` for all v by scanning all edges `u→v`.
2. Push all vertices with `indegree==0` into a queue.
3. Pop u and append it to `order`.
4. For **each edge** `u→v`, decrement `indegree[v]`. If it reaches 0, push v into the queue.
5. Repeat until the queue empties; check how many vertices were popped.

Conclusion:

\[
\boxed{\text{hasCycle}=(|order|<V).}
\]

If `order.size()==V`, the graph is a DAG and `order` is a complete topological order.

### Tracing the Diamond DAG

With `0→1,0→2,1→3,2→3`:

~~~text
indegree = [0,1,1,2]
initial queue = [0]

Pop 0: order=[0], vertices 1,2 drop to indegree 0
Pop 1: order=[0,1], indegree[3] drops from 2 to 1
Pop 2: order=[0,1,2], indegree[3] drops from 1 to 0
Pop 3: order=[0,1,2,3]
~~~

All four vertices are popped, so no cycle exists; `[0,1,2,3]` is a valid topological order. Other valid topological orders may exist, such as swapping 1 and 2.

### Tracing with a Cycle

With `0→1,1→2,2→0,2→3`:

~~~text
indegree = [1,1,1,1]
initial queue = []
order = []
~~~

No vertices can be popped: **0/4 vertices** are removed. The cycle is `0→1→2→0`, yet vertex 3 also remains because it depends on 2.

**Never conclude every remaining vertex after Kahn lies on a cycle.** A vertex outside the cycle yet reachable from it still keeps positive indegree and is never popped.

Nor is it true that "whenever a cycle exists, the initial queue is empty." On `0→1,1→2,2→1`, Kahn still pops vertex 0 first before getting stuck on cycle `1↔2`, removing **1/3 vertices**.

### Handling Parallel Edges

With two parallel same-direction edges `0→1`, `indegree[1]=2`. When popping 0, iterate through both entries in `adj[0]=[1,1]`, decrement twice, and enqueue 1 **exactly once** when indegree drops from 1 to 0. This graph has **no cycle**.

Counting indegree by edge count while deduplicating edges during decrement would falsely report a cycle. Keep counting consistent with exact edge counts.

### Kahn's Complexity

Computing indegrees takes O(V+E). Each vertex enters/leaves the queue at most once, and each edge decrements indegree once, giving **O(V+E)** time and O(V) auxiliary space for `indegree`, `queue`, and `order`.

**Choose Kahn when** a task/topological execution order is needed if acyclic, or to avoid recursion stacks. **Choose three-color DFS when** you need to output an actual dependency cycle so users know which edges to fix.

## 6. Proofs of Correctness for Both Approaches

### DFS: Seeing GRAY Implies a Real Cycle

If DFS sees edge \(u\to v\) to a GRAY vertex, v is currently an active ancestor of u. Tree edges lead from v down to u in directed orientation. Combining with edge `u→v` forms a closed directed walk, so reporting a cycle is sound.

Conversely, if the graph contains a directed cycle, during the DFS traversal visiting that cycle there must be an edge back to a vertex still GRAY; this is the standard property that **a directed graph has no DFS back edges if and only if it is a DAG**. The outer loop starts from every unvisited vertex, so no component is missed.

### Kahn: Every Finite Non-Empty DAG Has an Indegree-0 Vertex

Any finite non-empty DAG has at least one vertex with indegree 0. If every vertex had an incoming edge, walking backward along incoming edges indefinitely would repeat a vertex (by finiteness) and form a cycle, contradicting DAG. Removing an indegree-0 vertex and its outgoing edges from a DAG leaves a smaller DAG, so Kahn removes all vertices.

If a cycle exists, the **first cycle vertex** cannot be removed: before it is removed, its predecessor on the cycle still remains, so its indegree cannot hit 0. Thus at least the cycle vertices remain at the end; Kahn cannot pop all V vertices.

Combining:

\[
\boxed{\text{Has cycle}
\iff \text{DFS hits an edge to GRAY}
\iff \text{Kahn removes fewer than V vertices}.}
\]

This reasoning and code apply to **directed graphs**, not the undirected parent-edge-skip rule.

## 7. Standalone Runnable Java 17 Program

The program implements:
- Building a 0-based directed graph, validating n and edges.
- Three-color DFS returning a closed cycle as `List<Integer>`, or empty list if acyclic.
- Kahn returning `hasCycle` and `order`; `order` is a complete topological order only if `hasCycle=false`.
- Two validators verifying cycle witnesses and topological orders.
- An **independent oracle** computing path reachability closure via Warshall; used only on small graphs.
- Exhaustive testing across all simple directed graphs `n=0..4` against the oracle.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class DirectedCycleDetectionDemo {
    static final int WHITE = 0;
    static final int GRAY = 1;
    static final int BLACK = 2;

    record KahnResult(boolean hasCycle, List<Integer> order) {}

    static List<List<Integer>> graph(int n, int[][] edges) {
        if (n < 0 || edges == null) {
            throw new IllegalArgumentException("Invalid graph");
        }
        List<List<Integer>> g = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            g.add(new ArrayList<>());
        }
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2
                    || edge[0] < 0 || edge[0] >= n
                    || edge[1] < 0 || edge[1] >= n) {
                throw new IllegalArgumentException("Invalid edge");
            }
            g.get(edge[0]).add(edge[1]);
        }
        return g;
    }

    static List<Integer> findCycleDFS(List<List<Integer>> g) {
        int n = g.size();
        int[] color = new int[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);
        List<Integer> cycle = new ArrayList<>();

        for (int u = 0; u < n; u++) {
            if (color[u] == WHITE
                    && dfs(u, g, color, parent, cycle)) {
                return List.copyOf(cycle);
            }
        }
        return List.of();
    }

    static boolean dfs(
            int u, List<List<Integer>> g, int[] color,
            int[] parent, List<Integer> cycle) {
        color[u] = GRAY;

        for (int v : g.get(u)) {
            if (color[v] == WHITE) {
                parent[v] = u;
                if (dfs(v, g, color, parent, cycle)) {
                    return true;
                }
            } else if (color[v] == GRAY) {
                // Edge u->v closes a cycle.
                List<Integer> reversed = new ArrayList<>();
                int x = u;
                reversed.add(x);
                while (x != v) {
                    x = parent[x];
                    reversed.add(x);
                }
                Collections.reverse(reversed);
                reversed.add(v);
                cycle.addAll(reversed);
                return true;
            }
        }

        color[u] = BLACK;
        return false;
    }

    static KahnResult kahn(List<List<Integer>> g) {
        int n = g.size();
        int[] indegree = new int[n];
        for (int u = 0; u < n; u++) {
            for (int v : g.get(u)) {
                indegree[v]++;
            }
        }

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int u = 0; u < n; u++) {
            if (indegree[u] == 0) {
                queue.addLast(u);
            }
        }

        List<Integer> order = new ArrayList<>();
        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            order.add(u);
            for (int v : g.get(u)) {
                indegree[v]--;
                if (indegree[v] == 0) {
                    queue.addLast(v);
                }
            }
        }
        return new KahnResult(
                order.size() < n, List.copyOf(order));
    }

    static String showCycle(List<Integer> cycle) {
        return cycle.isEmpty() ? "none" : cycle.toString();
    }

    // Oracle: reachability closure, independent of color DFS/Kahn.
    static boolean hasCycleClosure(List<List<Integer>> g) {
        int n = g.size();
        boolean[][] reach = new boolean[n][n];
        for (int u = 0; u < n; u++) {
            for (int v : g.get(u)) {
                reach[u][v] = true;
            }
        }
        for (int k = 0; k < n; k++) {
            for (int i = 0; i < n; i++) {
                for (int j = 0; j < n; j++) {
                    if (reach[i][k] && reach[k][j]) {
                        reach[i][j] = true;
                    }
                }
            }
        }
        for (int u = 0; u < n; u++) {
            if (reach[u][u]) return true;
        }
        return false;
    }

    static boolean validCycle(
            List<List<Integer>> g, List<Integer> cycle) {
        int n = g.size();
        if (cycle.size() < 2
                || !cycle.get(0).equals(
                        cycle.get(cycle.size() - 1))) {
            return false;
        }

        boolean[] seen = new boolean[n];
        for (int i = 0; i + 1 < cycle.size(); i++) {
            int u = cycle.get(i);
            int v = cycle.get(i + 1);
            if (u < 0 || u >= n || v < 0 || v >= n
                    || seen[u] || !g.get(u).contains(v)) {
                return false;
            }
            seen[u] = true;
        }
        return true;
    }

    static boolean validTopo(
            List<List<Integer>> g, List<Integer> order) {
        int n = g.size();
        if (order.size() != n) return false;
        int[] pos = new int[n];
        Arrays.fill(pos, -1);
        for (int i = 0; i < n; i++) {
            int v = order.get(i);
            if (v < 0 || v >= n || pos[v] != -1) {
                return false;
            }
            pos[v] = i;
        }
        for (int u = 0; u < n; u++) {
            for (int v : g.get(u)) {
                if (pos[u] >= pos[v]) {
                    return false;
                }
            }
        }
        return true;
    }

    static int verifySmallGraphs() {
        int checked = 0;
        for (int n = 0; n <= 4; n++) {
            int total = 1 << (n * n);
            for (int mask = 0; mask < total; mask++) {
                List<List<Integer>> g = new ArrayList<>();
                for (int u = 0; u < n; u++) {
                    g.add(new ArrayList<>());
                }
                for (int u = 0; u < n; u++) {
                    for (int v = 0; v < n; v++) {
                        if ((mask & (1 << (u * n + v))) != 0) {
                            g.get(u).add(v);
                        }
                    }
                }

                boolean expected = hasCycleClosure(g);
                List<Integer> cycle = findCycleDFS(g);
                KahnResult k = kahn(g);
                boolean dfsHasCycle = !cycle.isEmpty();

                if (dfsHasCycle != expected
                        || k.hasCycle() != expected
                        || (dfsHasCycle && !validCycle(g, cycle))
                        || (!expected && !validTopo(g, k.order()))) {
                    throw new AssertionError(
                            "Mismatch n=" + n + " mask=" + mask);
                }
                checked++;
            }
        }
        return checked;
    }

    public static void main(String[] args) {
        List<List<Integer>> dag = graph(4, new int[][]{
            {0, 1}, {0, 2}, {1, 3}, {2, 3}
        });
        KahnResult dk = kahn(dag);
        System.out.println(
                "dagDFS=" + showCycle(findCycleDFS(dag)));
        System.out.println(
                "dagKahn=" + dk.hasCycle()
                + " topo=" + dk.order());

        List<List<Integer>> cyclic = graph(4, new int[][]{
            {0, 1}, {1, 2}, {2, 0}, {2, 3}
        });
        KahnResult ck = kahn(cyclic);
        System.out.println(
                "cycleDFS=" + showCycle(findCycleDFS(cyclic)));
        System.out.println(
                "cycleKahn=" + ck.hasCycle()
                + " removed=" + ck.order().size()
                + "/" + cyclic.size());

        List<List<Integer>> self = graph(2, new int[][]{
            {0, 0}, {0, 1}
        });
        System.out.println(
                "selfLoopDFS=" + showCycle(findCycleDFS(self)));

        List<List<Integer>> parallel = graph(2, new int[][]{
            {0, 1}, {0, 1}
        });
        System.out.println(
                "parallelOnlyDFS="
                + showCycle(findCycleDFS(parallel)));

        List<List<Integer>> disconnected = graph(5, new int[][]{
            {0, 1}, {2, 3}, {3, 2}
        });
        System.out.println(
                "disconnectedDFS="
                + showCycle(findCycleDFS(disconnected)));

        List<List<Integer>> empty = graph(0, new int[0][0]);
        KahnResult ek = kahn(empty);
        System.out.println(
                "emptyKahn=" + ek.hasCycle()
                + " topo=" + ek.order());

        System.out.println("checked=" + verifySmallGraphs());
    }
}
~~~

Save as **DirectedCycleDetectionDemo.java**, run on **JDK 17 or higher**:

~~~bash
javac DirectedCycleDetectionDemo.java
java DirectedCycleDetectionDemo
~~~

**Exact Expected Output:**

~~~text
dagDFS=none
dagKahn=false topo=[0, 1, 2, 3]
cycleDFS=[0, 1, 2, 0]
cycleKahn=true removed=0/4
selfLoopDFS=[0, 0]
parallelOnlyDFS=none
disconnectedDFS=[2, 3, 2]
emptyKahn=false topo=[]
checked=66067
~~~

### Meaning of Outputs and Limitations

- `dagDFS=none`: DFS saw no edge to GRAY. Kahn returns `false` and a complete 4-vertex topological order.
- `cycleDFS=[0,1,2,0]`: a closed list; must verify every edge `0→1`, `1→2`, `2→0` actually exists.
- `cycleKahn=true removed=0/4`: no initial indegree-0 vertices; concludes a cycle exists, yet **does not construct a closed walk**.
- `selfLoopDFS=[0,0]`: a self-loop is a cycle.
- `parallelOnlyDFS=none`: two same-direction edges do not form a cycle; Kahn still counts/decrements both edges if called.
- `disconnectedDFS=[2,3,2]`: even though `0→1` does not reach 2, the DFS outer loop still checks the remaining component.
- `emptyKahn=false topo=[]`: an empty graph is acyclic; an empty topological order is valid.
- `checked=66067`: number of graphs exhaustively verified against the oracle, not the vertex count or DFS call count on a single graph.

`findCycleDFS` returns **an arbitrary cycle found in traversal order**, not guaranteed shortest or unique. If a deterministic order is required, specify start-vertex and adjacency-list orders; the program uses `0..n−1` and edge insertion order.

**Stack overflow note:** the program uses recursive DFS to make GRAY coloring easy to follow; on very deep paths it risks `StackOverflowError`. For very large graphs, use an explicit stack (or Kahn if only boolean/topo is needed). Never drop GRAY too early when converting DFS to iterative form.

## 8. Independent Verification Across 66,067 Graphs

The oracle in the program uses **reachability closure**: initializing `reach[u][v]=true` whenever **an actual edge** `u→v` exists, then using intermediate vertices k to discover directed paths of positive length. Crucially, **never pre-set `reach[u][u]=true`** at initialization, because that would make every vertex appear to have a cycle.

After computing closure, a cycle exists iff some u satisfies `reach[u][u]=true`: there is a non-empty directed path from u back to u.

For n vertices, each ordered pair `(u,v)` either has or lacks an edge, including `u=v`, giving \(2^{n^2}\) simple directed graphs. Exhaustively checking n from 0 to 4:

| n | Number of Graphs |
| ---: | ---: |
| 0 | 1 |
| 1 | 2 |
| 2 | 16 |
| 3 | 512 |
| 4 | 65,536 |
| **Total** | **66,067** |

For each graph, the code checks:
1. DFS's boolean cycle result against the oracle.
2. Kahn's boolean cycle result against the oracle.
3. If DFS returns a cycle, **every consecutive pair must exist in the adjacency list in the right direction**, the list must be closed, and no internal vertex may repeat.
4. If the oracle finds a DAG, Kahn must return a topological order **containing every vertex once** such that for every edge `u→v`, u's position precedes v's.

This exhaustive suite covers `n=0`, self-loops, 2-edge cycles, longer cycles, and disconnected graphs. Because it considers each ordered pair `u→v` at most once, it **excludes parallel edges**; the `parallel` case in `main` demonstrates that case separately.

The oracle takes **O(n³) time and O(n²) space per graph**, so it is strictly for testing small graphs. Both main algorithms run in **O(V+E)** time thanks to adjacency lists.

**Testing does not replace proof:** exhaustive testing for `n≤4` validates the implementation on a finite set; general correctness stems from DFS's GRAY invariant and the indegree-0 theorem for DAGs.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reporting a cycle whenever hitting `visited[v]` | False positive on diamond DAGs | Report only when v is **GRAY** |
| Running DFS only from vertex 0 | Misses cycles in other components | Scan all WHITE vertices |
| Skipping edge to parent like undirected graphs | Misses `0→1→0` cycle | Do not skip real directed edges |
| Not handling self-loops | Misses `[u,u]` cycle | Mark GRAY upon entering u |
| Confusing two parallel `0→1` edges with a bidirectional cycle | False cycle report | Require an actual path from 1 back to 0 |
| Counting indegree by edges but decrementing once per distinct neighbor | Kahn gets stuck falsely | Scan/decrement per edge |
| Comparing removed edge count against V | Wrong conclusion | Compare removed **vertex** count |
| Treating partial `order` as complete topo | Cycles may remain | Valid topo only when `order.size()==V` |
| Assuming all vertices left after Kahn lie on cycles | Confuses cycle-dependent nodes with cycles | Use DFS to extract cycle or find SCCs |
| Walking `parent` after hitting a BLACK vertex | May fail to reach an ancestor | Reconstruct only when v is GRAY |
| Not reversing the parent chain | Pairs point in wrong direction | Reverse `[u,...,v]`, append v |
| Adding reverse edges to adjacency list | Solves a different problem | Keep exact input direction |
| Using recursive DFS on very deep paths | Risk of stack overflow | Explicit-stack DFS or Kahn |
| Equating ordinary cycle detection with negative-cycle detection | Wrong objective | Weighted problems need specialized algorithms |
| Not validating cycle witness | Can return invalid sequences | Check every directed edge exists |

### Distinguishing Advanced Goals

If asked only **whether a cycle exists**, DFS or Kahn suffices. If needing a **topological order**, Kahn outputs `order` for DAGs. If needing **an actual cycle**, DFS with `parent` is convenient. If needing **all groups of mutually cyclic dependencies**, find **strongly connected components (SCCs)** with Tarjan or Kosaraju; an SCC with more than one vertex has cycles, while a single-vertex SCC has a cycle iff it has a self-loop.

On weighted graphs, having **any cycle** differs from having a **negative-weight cycle** or **shortest cycle**. Those problems require their own algorithms and assumptions.

## 10. Practice Exercises with Answers

**Exercise 1.** A graph has only `0→1, 1→2`. Does it have a cycle?

*Answer:* No. There is no path returning to the starting vertex.

**Exercise 2.** A graph has `0→1, 1→0`. When DFS goes from 0 to 1 and checks `1→0`, what color is 0?

*Answer:* 0 is GRAY. Edge `1→0` closes cycle `[0,1,0]`.

**Exercise 3.** A single-vertex graph with self-loop `0→0`. What cycle is printed?

*Answer:* `[0,0]`, a one-edge cycle.

**Exercise 4.** Given `0→1,0→2,1→3,2→3`, can DFS encounter 3 already BLACK when checking `2→3`? Is there a cycle?

*Answer:* It can encounter BLACK, yet there is **no cycle**. One valid topological order is `[0,1,2,3]`.

**Exercise 5.** For the diamond DAG, what are Kahn's initial indegrees and vertex removal order if the queue prioritizes `0..3` insertion order?

*Answer:* Indegrees `[0,1,1,2]`, order `[0,1,2,3]`.

**Exercise 6.** On `0→1,1→2,2→1`, how many vertices does Kahn remove?

*Answer:* It removes vertex 0, then gets stuck on cycle `1↔2` and stops. A cycle exists.

**Exercise 7.** On `0→1,1→2,2→0,2→3`, which vertices lie on the cycle and which remain after Kahn?

*Answer:* Cycle vertices are 0,1,2. Kahn removes zero vertices so 0,1,2,3 all remain; vertex 3 does not belong to the cycle.

**Exercise 8.** Are two parallel same-direction edges `0→1` a cycle? How must Kahn decrement indegrees?

*Answer:* No. `indegree[1]=2`; when processing vertex 0, decrement twice so it reaches 0.

**Exercise 9.** Given `0→1` and another component `2→3,3→2`. If traversing only from 0, is the cycle detected?

*Answer:* No. You must continue over remaining WHITE vertices, finding `[2,3,2]`.

**Exercise 10.** Why does edge `u→v` to GRAY prove a cycle, whereas an edge to BLACK does not?

*Answer:* GRAY denotes an active ancestor on the stack with tree path `v→...→u`; adding `u→v` closes a loop. BLACK has already finished and has no guaranteed tree path in that direction.

**Exercise 11.** With n vertices and m edges, what is the complexity of DFS and Kahn?

*Answer:* Both take O(n+m) time and O(n) auxiliary space beyond adjacency lists.

**Exercise 12.** To find **all groups of vertices with circular dependencies**, is printing one DFS cycle enough?

*Answer:* No. One cycle is only a single witness; SCC analysis via Tarjan/Kosaraju identifies all strongly connected cyclic groups.

## Summary

- **Directed cycles** must follow edge directions. Self-loops are cycles; parallel same-direction edges do not by themselves form cycles.
- **Three-color DFS:** WHITE unvisited, GRAY on stack, BLACK finished. An edge to **GRAY** detects a cycle; use `parent` to reconstruct `[v,...,u,v]`.
- **Kahn:** repeatedly remove indegree-0 vertices; if fewer than V vertices are removed, the graph has a cycle. If all V are removed, `order` is topological.
- **Do not traverse only one component**, do not apply undirected parent-edge skipping, and do not assume all remaining vertices after Kahn lie on cycles.
- **O(V+E) time, O(V) auxiliary space** for both approaches on adjacency lists.
- **Oracle cross-checking and edge-by-edge witness validation** catch implementation bugs; DFS invariants and the indegree-0 DAG theorem guarantee general correctness.
