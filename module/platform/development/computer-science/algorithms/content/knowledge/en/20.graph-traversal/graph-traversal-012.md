# Entry/Exit Times and DFS Edge Classification

## 1. Goal: Reading Hidden Structure in a Single Deep Traversal

**DFS (Depth-First Search)** starts at a vertex, prioritizes visiting unvisited adjacent vertices, and backtracks only when no unvisited choices remain. Beyond marking visited vertices, DFS also produces two important timestamps:

- **Discovery time (`tin[u]`):** the time vertex `u` is first discovered, right when entering it.
- **Finish/exit time (`tout[u]`):** the time all adjacent edges outgoing from `u` finish processing and DFS leaves `u`.

With this pair of timestamps, we can tell whether one vertex is an **ancestor/descendant in the DFS forest** or lies in a separate branch. When traversing a **directed graph**, we can further classify every edge as a **tree edge**, **back edge**, **forward edge**, or **cross edge**.

This information is useful in:

- Detecting **directed cycles**.
- Topological sorting of a **DAG** (Directed Acyclic Graph).
- Understanding ancestor relationships in a DFS tree/forest.
- Building algorithms for **strongly connected components**, **bridges**, **articulation points**, **low-link**, and many other graph structures—each with its own extra conditions.
- Verifying DFS solutions via interval and edge-classification invariants.

**Core note:** the four-edge classification is the standard formulation for **directed graphs**. In undirected graphs, if each physical edge is classified once, DFS yields only **tree** and **back** edges; do not mechanically label reverse copies of the same undirected edge as forward or cross edges.

## 2. Graph Conventions, DFS Clock, and Vertex Colors

We work first with a directed graph `G=(V,E)`, with `V={0,1,\ldots,n-1}`. Adjacency list `adj[u]` stores targets `v` of every directed edge `u\to v` in **listed order**.

The graph may:

- Be **not weakly or not strongly connected**; must start from multiple roots to cover all vertices.
- Have **parallel edges** between the same two vertices.
- Have **self-loops** such as `u\to u`.
- Have **isolated** vertices or be empty (`n=0`).

Adjacency list order and root selection order affect the **DFS forest, timestamps, and edge types**. These quantities are not necessarily unique for a given graph; they must be consistent with **one specific traversal**.

### Three Colors Describing Recursion State

| Color | Meaning | Status of `tin/tout` |
|---|---|---|
| **WHITE (0)** | Undiscovered | Neither entry nor exit time assigned |
| **GRAY (1)** | Entered, not yet exited; currently on the **active DFS stack** | `tin` assigned, `tout` not yet assigned |
| **BLACK (2)** | Finished processing all adjacent edges, exited DFS | Both `tin` and `tout` assigned |

**GRAY** differs from generic "visited": it distinguishes an **active ancestor** from a **finished vertex**, which is vital for detecting back edges.

### Entry–Exit Clock

Use one **global `timer` across the entire DFS forest**, initialized to `0`. Each vertex performs exactly two clock operations:

1. Upon entering `u`: `tin[u]=++timer` and set color to GRAY.
2. After scanning all adjacent edges of `u`: `tout[u]=++timer` and set color to BLACK.

Thus for a graph with `n` vertices, the timestamps are **`1,2,\ldots,2n`**, each used once. For every vertex:

\[
tin[u]<tout[u].
\]

Do not reset `timer=0` at each new component: doing so breaks interval consistency across the entire DFS forest.

**Do not confuse entry/exit times with wall-clock time**: these are event sequence numbers during one DFS run, not milliseconds and not graph shortest distances.

## 3. Computing Entry and Exit Times

Full pseudocode for a directed graph:

```text
timer = 0
color[u] = WHITE for all u
parent[u] = -1 for all u

dfs(u):
    color[u] = GRAY
    tin[u] = ++timer

    for v in adj[u] in given order:
        if color[v] == WHITE:
            parent[v] = u
            dfs(v)
        // Other edge types are classified in Section 5.

    color[u] = BLACK
    tout[u] = ++timer

for u = 0 .. n-1:
    if color[u] == WHITE:
        dfs(u)               // u is the root of a new DFS tree
```

From a root, DFS descends through WHITE vertices before backtracking. When `dfs(u)` calls `dfs(v)`, all work inside `dfs(v)` completes **before** `dfs(u)` moves on to its next neighbor.

In disconnected graphs, the outer loop builds a **DFS forest** of multiple trees. Each tree has a root with `parent[root]=-1`; child vertices have `parent[v]` equal to the vertex that discovered them via a tree edge.

### Small Example

Given the directed graph:

```text
0 -> 1
1 -> 2
2 -> (no edges)
```

DFS starting at `0`:

```text
Event                  timer
Enter 0                  1
Enter 1                  2
Enter 2                  3
Exit 2                   4
Exit 1                   5
Exit 0                   6

tin  = [1, 2, 3]
tout = [6, 5, 4]
```

`2`'s interval lies completely inside `1`'s interval, and `1`'s lies completely inside `0`'s. This is no coincidence: it is a fundamental property of DFS.

## 4. Interval Nesting Theorem: Identifying Ancestors and Descendants

Define vertex `u`'s interval:

\[
I(u)=[tin[u],tout[u]].
\]

For a DFS traversal with the clock above, **the intervals of any two distinct vertices are either completely nested or completely disjoint**.

If `u` is a proper ancestor of `v` in the **DFS forest**, then:

\[
tin[u]<tin[v]<tout[v]<tout[u].
\]

If two vertices lie in branches with no ancestor/descendant relation, their intervals are **disjoint**:

\[
tout[u]<tin[v]\quad\text{or}\quad tout[v]<tin[u].
\]

Hence an ancestor check **including the vertex itself** is:

\[
u\text{ is an ancestor of }v
\iff tin[u]\le tin[v]\ \land\ tout[v]\le tout[u].
\]

For **proper ancestor** (`u\ne v`), use strict inequalities on both ends accordingly.

### Why Can't Intervals Partially Overlap?

Once DFS begins `u`, it never assigns `tout[u]` until **every child recursive call** returns. Any vertex `v` discovered inside `dfs(u)` enters **after** `u` and exits **before** `u`. If `v` is not in `u`'s subtree, it finishes completely **before** `u` starts or starts **after** `u` finishes; one interval can never straddle one endpoint of another.

This is called the **parenthesis theorem**: DFS entry (open) and exit (close) events form a well-nested sequence of parentheses.

### Two Common Misconceptions

1. **DFS ancestor does not equal directed reachability.** A directed path `u\rightsquigarrow v` can exist even if `v` was discovered earlier from a different root; `u` will not be a DFS ancestor of `v`. `tin/tout` intervals describe **one specific search tree**, not the full reachability relation.
2. **Two vertices in different DFS trees** have disjoint intervals. Sharing a single `timer` ensures ancestor checks never mix separate trees.

## 5. Four Edge Types in Directed Graphs

Inspect a directed edge `u\to v` **at the exact moment DFS scans it**. At that moment, `u` is GRAY.

| Edge Type | State of `v` when scanning `u\to v` | Meaning in the DFS Forest |
|---|---|---|
| **TREE** | `v` WHITE | Edge that directly discovers `v`, setting `parent[v]=u` |
| **BACK** | `v` GRAY | Goes from `u` back to an **active ancestor** `v`; includes self-loops |
| **FORWARD** | `v` BLACK and `tin[u]<tin[v]` | Goes to a **proper descendant** of `u`, not the tree edge that discovered it |
| **CROSS** | `v` BLACK and `tin[u]>tin[v]` | Connects to a finished vertex that is neither a descendant nor an active DFS ancestor |

### 5.1. TREE — Tree Edge

Edge `u\to v` is **TREE** if `v` is WHITE when inspected. DFS sets `parent[v]=u` and calls `dfs(v)`. These edges make up the DFS forest.

In a forest with `c` roots, there are always **`n-c` tree edges**, since every non-root vertex is discovered once via one tree edge.

Example `0\to1\to2`: both `0\to1` and `1\to2` are TREE when starting at `0` with adjacency lists in that order.

### 5.2. BACK — Back Edge to an Active Ancestor

Edge `u\to v` is **BACK** if `v` is GRAY when inspected. GRAY means `v` is still on the DFS call stack leading to `u`, so `v` is an ancestor of `u` or `v=u` (a self-loop).

Example: while traversing `0\to1\to2`, hitting edge `2\to0` sees `0` still GRAY, so `2\to0` is BACK.

A BACK edge immediately proves a **directed cycle**: follow TREE edges from `v` down to `u`, then take `u\to v` back to `v`. For a self-loop, the cycle has length one.

### 5.3. FORWARD — Non-Tree Forward Edge

Edge `u\to v` is **FORWARD** if `v` is BLACK and is a proper descendant of `u` in the DFS forest. Example:

```text
0 -> 1 -> 2
 \------> 2
```

If DFS takes `0\to1` first, discovers `2` through `1`, and backtracks to `0`, then `0\to2` is scanned last when `2` is already BLACK and a descendant of `0`. It is classified **FORWARD**, not TREE.

While `dfs(u)` is active and `v` is BLACK, `tin[v]>tin[u]` implies `v` lies in an already-finished child subtree of `u` (since `u` has not exited yet), so it is FORWARD. After traversal ends, the equivalent condition is:

\[
tin[u]<tin[v]<tout[v]<tout[u].
\]

**Parallel edges:** if two distinct edges `u\to v` exist and the first discovers `v`, the second may be classified **FORWARD** when scanned later; never assume every `u\to v` is TREE just because `parent[v]=u`. Classification applies **per edge occurrence** at the exact time it is scanned.

### 5.4. CROSS — Cross Edge

Edge `u\to v` is **CROSS** if `v` is BLACK and **not a descendant of `u`**. It may point into a finished sibling branch, an earlier DFS tree, or another branch created by traversal order.

Example:

```text
0 -> 1 -> 3
|         
+ -> 2 -> 3
```

If DFS from `0` traverses `1` and `3` first, then upon reaching `2`, `3` is already BLACK and outside `2`'s DFS subtree. Edge `2\to3` is CROSS.

Because `u` is still GRAY when scanning `u\to v` and `v` is BLACK, `tin[v]<tin[u]` means `v` was discovered before `u` and is no longer active: that is CROSS. In the final DFS forest, `v`'s interval lies completely **before** `u`'s interval.

### Do Not Classify Using Only "Visited"

Using only boolean `visited[v]` distinguishes WHITE from "not WHITE," without knowing whether `v` is **GRAY** or **BLACK**. You cannot reliably separate BACK from FORWARD/CROSS, and directed cycle detection breaks.

You need at least **three-color** state or equivalent `visited + inStack` to identify BACK edges.

## 6. Complete Example: One DFS Containing All Four Edge Types

Consider an eight-vertex directed graph. The adjacency lists below define the **exact edge-scanning order**:

```text
0: [1, 2, 4]
1: [2, 3]
2: [0, 3]
3: [1]
4: [2, 5]
5: [6]
6: [4]
7: [6]

Outer loop checks roots in order 0,1,...,7.
```

### Walkthrough

DFS starts at `0`:

1. `0\to1`: TREE; from `1` take `1\to2`: TREE.
2. At `2`, edge `2\to0` sees `0` GRAY, so BACK. Next `2\to3` is TREE.
3. At `3`, `3\to1` sees `1` GRAY, so BACK. Finish `3`, then `2`.
4. Back at `1`, `1\to3` sees `3` BLACK inside `1`'s subtree, so FORWARD. Finish `1`.
5. Back at `0`, `0\to2` is FORWARD (`2` finished as a descendant of `0`).
6. `0\to4` is TREE. At `4`, `4\to2` is CROSS: `2` finished in another branch. `4\to5` and `5\to6` are TREE.
7. At `6`, `6\to4` sees `4` GRAY, so BACK. Finish `6,5,4,0`.
8. Vertex `7` is still WHITE, becoming the **second DFS root**. Edge `7\to6` is CROSS because `6` is already BLACK in the first tree.

### Timestamps and Parent Tree

| Vertex `u` | `tin[u]` | `tout[u]` | `parent[u]` |
|---:|---:|---:|---:|
| 0 | 1 | 14 | -1 |
| 1 | 2 | 7 | 0 |
| 2 | 3 | 6 | 1 |
| 3 | 4 | 5 | 2 |
| 4 | 8 | 13 | 0 |
| 5 | 9 | 12 | 4 |
| 6 | 10 | 11 | 5 |
| 7 | 15 | 16 | -1 |

Two roots `0` and `7` have `parent=-1`. Number of TREE edges is `8-2=6`.

Edge scan events, in exact order:

```text
0->1 TREE
1->2 TREE
2->0 BACK
2->3 TREE
3->1 BACK
1->3 FORWARD
0->2 FORWARD
0->4 TREE
4->2 CROSS
4->5 TREE
5->6 TREE
6->4 BACK
7->6 CROSS
```

Out of `13` total edges, they classify into:

- **6 TREE**.
- **3 BACK**.
- **2 FORWARD**.
- **2 CROSS**.

Checking intervals:

- `I(0)=[1,14]` encloses `I(1)=[2,7]` and `I(4)=[8,13]`.
- `I(1)` encloses `I(2)=[3,6]`, and `I(2)` encloses `I(3)=[4,5]`.
- `I(4)` encloses `I(5)=[9,12]` and `I(6)=[10,11]`.
- `I(7)=[15,16]` is disjoint from the entire tree rooted at `0`.

Precisely because `2` and `4` lie in disjoint DFS branches, `4\to2` is CROSS. It is **not** BACK, since `2` was already **BLACK** when that edge was scanned—no longer on the active DFS stack.

## 7. Edge Classification and Directed Cycle Detection

For **directed graphs**, a foundational theorem states:

\[
\boxed{G\text{ has a directed cycle}
\iff\text{DFS encounters at least one BACK edge}.}
\]

### Direction 1: Encountering BACK Implies a Cycle

If at `u` we see `u\to v` with `v` GRAY, then `v` is an ancestor of `u` in the DFS tree (or `v=u`). The TREE path from `v` down to `u`, joined with `u\to v`, forms a directed cycle.

Thus BACK `\Rightarrow` cycle.

### Direction 2: Having a Cycle Implies Encountering BACK

Suppose cycle `v_0\to v_1\to\cdots\to v_t\to v_0` exists. Pick vertex `v` on the cycle with the **earliest discovery time** during DFS. From `v`, directed cycle edges reach every other vertex on the cycle.

While `dfs(v)` remains active, DFS will explore those reachable vertices if not already discovered earlier. Because `v` is the first vertex on the cycle to be discovered, no other vertex on the cycle can have turned BLACK before `v` started. Eventually, the cycle edge entering `v` from its predecessor on the cycle sees `v` still GRAY and is classified BACK.

Thus cycle `\Rightarrow` BACK.

### Two Consequences

1. On directed graphs, encountering an edge **to GRAY** immediately proves a cycle. You do not need to wait for full `tin/tout` completion.
2. With **no BACK edges**, the graph is a DAG and can be topologically sorted by **reversing DFS finish order**.

**Never use "edge to a visited vertex" to detect directed cycles.** FORWARD and CROSS edges occur in DAGs and are not cycles.

## 8. Exit Times and Topological Sorting of a DAG

A **topological order** is a vertex ordering such that for every edge `u\to v`:

\[
position[u]<position[v].
\]

It exists only if the directed graph is **acyclic**.

In any DAG, every edge `u\to v` satisfies:

\[
tout[u]>tout[v].
\]

Because:

- If `v` is a DFS descendant of `u` (TREE or FORWARD), `v` finishes before `u`.
- If CROSS, `v` finished before `u` continued/was discovered, so `tout[v]<tout[u]` still holds.
- No BACK edges can exist in a DAG.

Therefore, sorting vertices by **descending `tout`** yields a valid topological order.

During DFS, append `finishOrder.add(u)` right upon exiting `u`. This list has **ascending `tout`**, so reversing it after traversal gives a topological order.

### A DAG with Both FORWARD and CROSS Edges

```text
0: [1, 2, 3]
1: [3]
2: [3]
3: []
4: [2]
```

Scanning from `0` and then remaining WHITE vertices gives:

```text
tin  = [1, 2, 6, 3, 9]
tout = [8, 5, 7, 4, 10]

Edges in scan order:
0->1 TREE
1->3 TREE
0->2 TREE
2->3 CROSS
0->3 FORWARD
4->2 CROSS

Finish order: [3, 1, 2, 0, 4]
Reversed topological order: [4, 0, 2, 1, 3]
```

Checking every edge points **left to right** in `[4,0,2,1,3]`:

- `4\to2`: `4` precedes `2`.
- `0\to1,0\to2,0\to3`: `0` precedes all three targets.
- `1\to3` and `2\to3`: `3` follows both `1` and `2`.

Thus **FORWARD and CROSS edges do not prevent topological sorting**. Only cycles—equivalent to BACK edges in directed DFS—make topological ordering impossible.

**Note:** never output a "topological order" if DFS encounters a BACK edge. Reversing finish order on a cyclic graph still produces a vertex list, yet that list **cannot** satisfy every edge.

## 9. Undirected Graphs: Handling Two Entries per Edge

In **undirected** graphs, each physical edge `{u,v}` usually appears as **two entries** in adjacency lists:

```text
u: ... v ...
v: ... u ...
```

Treating those two entries as independent directed edges means after visiting `v` from `u`, the entry `v\to u` sees `u` GRAY and gets labeled BACK. Yet **that is merely the reverse direction of the tree edge just traversed**, not an independent cycle.

Hence in simple undirected graphs, DFS normally **skips the parent edge** when stepping back from child to parent. Physical edges then classify solely as:

- **TREE:** discovers an unvisited vertex.
- **BACK:** connects a vertex to an already-visited ancestor across **a different physical edge**.

There are no separate FORWARD/CROSS edges when classifying **each undirected edge once** in a standard DFS traversal.

### 9.1. Pseudocode for Undirected Graphs Potentially Having Parallel Edges

If a graph can contain **parallel edges** between the same pair of vertices, checking `if(v==parent[u]) continue` is **not enough**. Two distinct physical edges joining `u` to its parent are different edges: skipping all of them hides 2-edge cycles in **multigraphs**.

The reliable fix is assigning a **unique ID per undirected edge**; both adjacency entries of an edge carry the same ID. Then mark processed edges:

```text
for each undirected edge e = {u,v}:
    adj[u].add((v, e.id))
    adj[v].add((u, e.id))
    // For a self-loop, still keep one consistent edge ID.

dfs(u):
    color[u] = GRAY
    tin[u] = ++timer

    for (v, edgeId) in adj[u]:
        if seenEdge[edgeId]:
            continue
        seenEdge[edgeId] = true   // classify each physical edge once

        if color[v] == WHITE:
            classify edgeId as TREE
            parent[v] = u
            dfs(v)
        else if color[v] == GRAY:
            classify edgeId as BACK
        else:
            // In standard undirected DFS,
            // an unprocessed physical edge to BLACK does not occur.

    color[u] = BLACK
    tout[u] = ++timer
```

For **simple undirected graphs** (no self-loops, no parallel edges), you can simply skip the edge to the parent; for multigraphs, edge IDs cleanly distinguish each copy.

### 9.2. Example

Given physical edges:

```text
0--1, 1--2, 2--0, 2--3
```

Starting DFS at `0` along `0-1-2-3`, the three edges `0-1`, `1-2`, `2-3` are TREE. The remaining edge `2-0` is BACK because it joins `2` to ancestor `0` across an edge distinct from the parent edge. Hence undirected cycle `0-1-2-0` exists.

Conversely, if the graph has only edge `0--1`, the reverse entry `1\to0` is **not** a new cycle.

### 9.3. Distinguishing Cycle-Detection Rules

- **Directed:** an edge `u\to v` to GRAY forms a directed cycle. Do not skip edges to "parent" because an actual directed edge `u\to parent[u]`, if present, is a real edge that forms a cycle.
- **Undirected:** the physical edge used to step from parent to child must be skipped in reverse, ideally via **edge ID** when parallel edges/self-loops exist.

Never share a single "skip edge to parent" condition across both graph types.

## 10. Complete Java 17+: Timestamps, Edge Types, Cycles, and Topological Order

The program below operates on **directed graphs**, taking `int[][] graph` as adjacency lists in listed order. It:

1. Validates all neighbor indices are in `[0,n-1]` and rejects `null` adjacency rows.
2. Runs DFS from all WHITE roots in ascending order.
3. Records `tin[]`, `tout[]`, and `parent[]` using a shared clock.
4. Logs an event for **each directed edge** right when scanned, including parallel edges and self-loops if present.
5. Detects cycles upon seeing BACK edges.
6. Returns topological order only when the graph is **acyclic**, by reversing `finishOrder`.

**Clock policy:** entry is `++timer`, exit is `++timer`. The first timestamp is `1`. Thus the sample output below does not depend on system time.

Save as **`DfsEdgeClassificationDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class DfsEdgeClassificationDemo {
    private DfsEdgeClassificationDemo() {
    }

    private static final int WHITE = 0;
    private static final int GRAY = 1;
    private static final int BLACK = 2;

    public static final class Result {
        private final int[] tin;
        private final int[] tout;
        private final int[] parent;
        private final int[] color;
        private final List<String> edgeEvents = new ArrayList<>();
        private final List<Integer> finishOrder = new ArrayList<>();

        private int timer;
        private boolean hasCycle;

        private Result(int n) {
            tin = new int[n];
            tout = new int[n];
            parent = new int[n];
            color = new int[n];
            Arrays.fill(parent, -1);
        }

        public int[] discovery() {
            return tin.clone();
        }

        public int[] finish() {
            return tout.clone();
        }

        public int[] parents() {
            return parent.clone();
        }

        public List<String> edges() {
            return List.copyOf(edgeEvents);
        }

        public List<Integer> finishingOrder() {
            return List.copyOf(finishOrder);
        }

        public boolean hasCycle() {
            return hasCycle;
        }

        public List<Integer> topologicalOrder() {
            if (hasCycle) {
                throw new IllegalStateException(
                    "A directed cycle prevents topological sorting"
                );
            }
            List<Integer> result = new ArrayList<>(finishOrder);
            Collections.reverse(result);
            return List.copyOf(result);
        }
    }

    public static Result analyze(int[][] graph) {
        Objects.requireNonNull(graph, "graph");
        int n = graph.length;

        // Validate entire input before starting DFS.
        for (int u = 0; u < n; u++) {
            if (graph[u] == null) {
                throw new IllegalArgumentException(
                    "Adjacency row must not be null"
                );
            }
            for (int v : graph[u]) {
                if (v < 0 || v >= n) {
                    throw new IllegalArgumentException(
                        "Neighbor outside 0..n-1"
                    );
                }
            }
        }

        Result result = new Result(n);
        for (int u = 0; u < n; u++) {
            if (result.color[u] == WHITE) {
                dfs(u, graph, result);
            }
        }
        return result;
    }

    private static void dfs(int u, int[][] graph, Result r) {
        r.color[u] = GRAY;
        r.tin[u] = ++r.timer;

        for (int v : graph[u]) {
            if (r.color[v] == WHITE) {
                r.edgeEvents.add(u + "->" + v + " TREE");
                r.parent[v] = u;
                dfs(v, graph, r);
            } else if (r.color[v] == GRAY) {
                r.edgeEvents.add(u + "->" + v + " BACK");
                r.hasCycle = true;
            } else {
                // v is BLACK; u is still GRAY.
                // tin[v] > tin[u] => v finished in u's subtree.
                String type = r.tin[u] < r.tin[v]
                    ? "FORWARD"
                    : "CROSS";
                r.edgeEvents.add(u + "->" + v + " " + type);
            }
        }

        r.color[u] = BLACK;
        r.tout[u] = ++r.timer;
        r.finishOrder.add(u);
    }

    public static void main(String[] args) {
        int[][] directed = {
            {1, 2, 4},
            {2, 3},
            {0, 3},
            {1},
            {2, 5},
            {6},
            {4},
            {6}
        };

        Result a = analyze(directed);
        System.out.println("Directed tin: "
            + Arrays.toString(a.discovery()));
        System.out.println("Directed tout: "
            + Arrays.toString(a.finish()));
        System.out.println("Directed parent: "
            + Arrays.toString(a.parents()));
        System.out.println("Directed edges:");
        for (String edge : a.edges()) {
            System.out.println(edge);
        }
        System.out.println("Directed has cycle: "
            + a.hasCycle());

        int[][] dag = {
            {1, 2, 3},
            {3},
            {3},
            {},
            {2}
        };

        Result b = analyze(dag);
        System.out.println("DAG tin: "
            + Arrays.toString(b.discovery()));
        System.out.println("DAG tout: "
            + Arrays.toString(b.finish()));
        System.out.println("DAG edges:");
        for (String edge : b.edges()) {
            System.out.println(edge);
        }
        System.out.println("DAG has cycle: "
            + b.hasCycle());
        System.out.println("DAG topological: "
            + b.topologicalOrder());

        Result empty = analyze(new int[0][]);
        System.out.println("Empty vertices: "
            + empty.discovery().length);

        Result selfLoop = analyze(new int[][] {{0}});
        System.out.println("Self-loop edges: "
            + selfLoop.edges());
        System.out.println("Self-loop cycle: "
            + selfLoop.hasCycle());

        boolean rejected = false;
        try {
            analyze(new int[][] {{1}});
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Invalid neighbor rejected: " + rejected);
    }
}
```

Compile and run with **JDK 17 or newer**:

```bash
javac -encoding UTF-8 DfsEdgeClassificationDemo.java
java DfsEdgeClassificationDemo
```

**Expected Output:**

```text
Directed tin: [1, 2, 3, 4, 8, 9, 10, 15]
Directed tout: [14, 7, 6, 5, 13, 12, 11, 16]
Directed parent: [-1, 0, 1, 2, 0, 4, 5, -1]
Directed edges:
0->1 TREE
1->2 TREE
2->0 BACK
2->3 TREE
3->1 BACK
1->3 FORWARD
0->2 FORWARD
0->4 TREE
4->2 CROSS
4->5 TREE
5->6 TREE
6->4 BACK
7->6 CROSS
Directed has cycle: true
DAG tin: [1, 2, 6, 3, 9]
DAG tout: [8, 5, 7, 4, 10]
DAG edges:
0->1 TREE
1->3 TREE
0->2 TREE
2->3 CROSS
0->3 FORWARD
4->2 CROSS
DAG has cycle: false
DAG topological: [4, 0, 2, 1, 3]
Empty vertices: 0
Self-loop edges: [0->0 BACK]
Self-loop cycle: true
Invalid neighbor rejected: true
```

### Important Code Explanation

- `analyze` handles every vertex in the outer loop. If a vertex is already BLACK from an earlier DFS tree, it will not become a root again. Vertex `7` in the `directed` example becomes a new root because no path from root `0` discovered it.
- On an edge to WHITE, the code records TREE, sets `parent`, and calls child DFS. The event is recorded **before** descending so print order matches actual edge-scan order.
- On an edge to GRAY, the code records BACK and sets `hasCycle`. Self-loop `0\to0` encounters vertex `0` itself as GRAY and is handled properly.
- On an edge to BLACK, the code compares `tin` to distinguish FORWARD/CROSS. This is valid because **`u` is still GRAY when scanning the edge**, so any BLACK `v` discovered **after `u`** must lie in `u`'s DFS subtree.
- `finishOrder.add(u)` happens **after** completing all outgoing edges of `u`. `topologicalOrder` reverses this list while **throwing an exception on cycles**, never emitting an invalid ordering.
- Arrays returned by `discovery()`, `finish()`, and `parents()` are cloned via `clone()` so callers cannot accidentally mutate internal analysis data.

### Difference Between `tin`, `tout`, and `parent`

`parent[v]` reflects only the **TREE edge that directly discovered `v`**. A FORWARD edge from an ancestor to a descendant never alters `parent[v]`. A CROSS edge between branches does not alter parents either.

`tout[u]` is assigned only when `u` turns BLACK. While `v` is still GRAY, do not use `tout[v]` to classify BACK edges; rely on **color**. After DFS ends, `tin/tout` can verify ancestor relationships.

## 11. Proof of Correctness for Timestamps and Edge Types

### 11.1. Color Invariant

While `dfs(u)` is active:

- `u` has been discovered so it is not WHITE.
- `u` has not exited yet, so it is GRAY.
- All pending recursive calls lie along a **single ancestor path** to `u`.
- A BLACK vertex has completed scanning all of its edges and will never have DFS called on it again.

Because each vertex transitions `WHITE→GRAY→BLACK` once, the algorithm never rediscovers vertices and terminates in finite steps.

### 11.2. Exhaustive and Disjoint Edge Classification Proof

Each edge `u\to v` is scanned once in `u`'s neighbor loop. At that moment `v` has exactly one of three colors:

- WHITE: `v` is newly discovered via this edge ⇒ **TREE**.
- GRAY: `v` is on the DFS stack and an ancestor of `u` ⇒ **BACK**.
- BLACK: `v` is already finished. If `tin[v]>tin[u]`, `v` was discovered after `u` became active; since `u` has not finished yet, `v` lies in `u`'s subtree ⇒ **FORWARD**. If `tin[v]<tin[u]`, `v` finished earlier or in a prior branch ⇒ **CROSS**.

Because discovery times of two distinct vertices cannot be equal, the last two cases are mutually exclusive. Thus each edge receives **exactly one** of the four classifications.

**Note on parallel edges:** two occurrences of `u\to v` can get different classifications, since `v`'s color changes after scanning the first edge. That is not a bug; each physical edge has its own scan instant.

### 11.3. Ancestor Interval Proof

DFS never exits `u` before all its child DFS calls finish. Hence for any descendant `v`, `u`'s entry time precedes `v`'s, and `u`'s exit time follows `v`'s. For any two vertices without an ancestor relation, intervals cannot partially overlap because of the nested DFS call stack.

This yields the `tin/tout` inequality test for ancestors, which also enables post-DFS verification of FORWARD and CROSS edges.

### 11.4. Correctness of Topological Order When Acyclic

In a DAG, no BACK edges exist. For any TREE or FORWARD edge, `v` is a descendant so `tout[v]<tout[u]`. For any CROSS edge to BLACK, `v` finished before `u` finished, so `tout[v]<tout[u]` holds as well. Sorting by descending `tout` ensures every edge points from an earlier vertex to a later vertex—the topological condition.

## 12. Complexity and Java Recursion Limits

Let `V` be the number of vertices and `E` the **number of directed edges**, including duplicates in adjacency lists:

- Each vertex transitions `WHITE→GRAY→BLACK` **once**.
- Each adjacency list is scanned **once**, so every edge is checked **once**.
- Total DFS and edge-classification time: **`O(V+E)`**.
- Color, `tin`, `tout`, `parent`, finish list, and DFS stack take **`O(V)`** space.
- The demo also stores a string description per **edge**, taking **`O(E)` event records**. Total auxiliary space of the **demo itself** is **`O(V+E)`**, excluding input adjacency lists.
- If only cycle detection or timestamps are needed, drop `edgeEvents` and keep **`O(V)` auxiliary space** (excluding graph storage).

### Deep Recursion

On a long path `0→1→2→...→(n-1)`, recursion depth reaches `O(V)`. Java can throw `StackOverflowError` if `V` is large and JVM stack limits are exceeded.

You can convert to **iterative DFS with a frame stack**, storing the **next neighbor index** per frame rather than pushing vertices alone:

```text
Frame(u, nextNeighborIndex)

When pushing new frame u:
    set u to GRAY
    assign tin[u] = ++timer

In the loop:
    peek top frame (u, nextNeighborIndex)
    if neighbors remain:
        inspect the next edge; increment nextNeighborIndex
        if v is WHITE:
            set parent[v]=u and push frame v
        if v is GRAY/BLACK:
            classify edge just like recursive DFS
    if no neighbors remain:
        assign tout[u] = ++timer
        set u to BLACK
        append u to finishOrder
        pop frame
```

Assigning `tout[u]` when **pushing `u` onto the stack** instead of when **popping after all neighbors finish** corrupts intervals and breaks the nesting theorem. Simply using an iterative stack does not automatically yield correct exit times: you must simulate **both entry and exit events**.

## 13. Extended Applications and Inferences to Avoid

### 13.1. Topological Sort and Cycle Detection

For directed graphs, three colors alone suffice to detect cycles and obtain topological order by reversing finish order. Upon finding a BACK edge, stop or report no topological order exists.

If the graph has multiple components, still scan every WHITE root. A DFS starting from `0` may never touch vertex `7`; returning results only for `0`'s component is incomplete.

### 13.2. Kosaraju: DFS Exit Order

In **Kosaraju's** strongly connected components algorithm, one DFS pass records **finish order**; a second DFS pass on the **transposed graph** (or equivalent formulation) uses the appropriate order to collect SCCs.

Understand precisely **which graph is traversed first**, **which graph has edges reversed**, and **the root order** when studying that algorithm. Knowing `tout` is foundational, yet `tin/tout` from a single standard DFS does not by itself identify all SCCs.

### 13.3. Bridges, Articulation Points, and `low[]` in Undirected Graphs

In **undirected** graphs, entry times `tin[u]` combined with `low[u]` find:

- **Bridges:** a TREE edge `(u,v)`, with `u` as `v`'s parent, is a bridge iff `low[v]>tin[u]`.
- **Articulation points:** separate conditions apply to the DFS root and non-root vertices based on children's `low` values.

Here `low[u]` summarizes the minimum discovery time reachable from `u`'s subtree via downward TREE paths and at most one suitable BACK edge. It is **not** `tout[u]` and not the minimum `tin` across all globally reachable vertices.

If parallel edges exist, skip **only the exact TREE edge used to enter the child**, by **edge ID**, rather than skipping all edges to the parent vertex; otherwise bridge detection reports false positives.

### 13.4. FORWARD/CROSS Edges in Directed Graphs Differ from Undirected Edges

A CROSS edge in a directed graph **does not necessarily connect two different connected components**; it can join two branches inside the same DFS tree. A FORWARD edge is still a real edge of the graph even though it lies outside the DFS tree.

Edge classification describes **relations with respect to the constructed DFS forest**. By itself, it does not determine whether an edge belongs to a cycle, is a bridge, or can be removed without changing reachability. Drawing such conclusions requires proofs tailored to the specific problem.

### 13.5. Do Not Confuse DFS with Single-Timestamp Euler Tours

Some tree algorithms use an **Euler tour** where `timer` increments **only on entry**, setting `tin[u]` on entry and `tout[u]` after scanning children without incrementing the clock on exit. Then `[tin[u],tout[u]]` represents a contiguous range in entry order and uses different inequality rules.

In this lesson, `timer` increments **twice per vertex**, at both entry and exit. Never copy code or theorems assuming an entry-only clock straight onto this two-clock format without checking comparison operators.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using only boolean `visited[]` | Cannot separate GRAY from BLACK; false cycles | Use three colors or `inRecursionStack[]` |
| Setting `tout[u]` upon entering `u` | Fails to reflect child completion, breaks nesting theorem | Assign `tout` **after** all adjacent edges |
| Resetting `timer` per DFS tree | Intervals from multiple trees overlap | Share one clock across the entire forest |
| Running DFS only from vertex `0` | Misses components unreachable from `0` | Outer loop over all WHITE vertices |
| Confusing BLACK with GRAY | Calls CROSS/FORWARD a BACK edge; false cycles | GRAY is on current stack; BLACK is finished |
| Reporting a directed cycle on any "visited" target | DAGs also contain FORWARD/CROSS edges | Report cycles only on edges to GRAY |
| Using `tin[v]>tin[u]` to test BACK | Wrong because BACK points to an ancestor with smaller `tin` | Check **GRAY color** at scan time |
| Assigning FORWARD immediately when `tin[u]<tin[v]` | Could be TREE | Check WHITE first; FORWARD only when `v` is BLACK |
| Treating every `u\to v` with `parent[v]=u` as TREE | Parallel edges may be FORWARD | Classify **each edge at scan time** |
| Forgetting self-loop `u\to u` | Misses length-1 cycle | `u` itself is GRAY ⇒ BACK |
| Using undirected "skip parent edge" on directed graphs | Drops real reverse edges and misses cycles | Directed graphs **never** skip parent edges |
| In undirected multigraphs, skipping all edges to parent vertex | Drops parallel edges and misreports bridges/cycles | Use **physical edge IDs** |
| Treating both adjacency entries of an undirected edge as independent directed edges | Counts reverse entry as fake BACK edge | Classify **each physical edge once** |
| Reversing finish order for topo even when BACK exists | Produces invalid non-topological order | Emit topo only when **acyclic** |
| Calling CROSS an "edge between two components" | Can connect two branches in the same tree | Rely on DFS intervals rather than intuitive names |
| Thinking `tin/tout` determines reachability | DFS ancestry is not equivalent to directed paths | Distinguish the DFS tree from the whole graph |
| Not validating vertex IDs in adjacency lists | Out-of-bounds array access | Validate `0<=v<n` |
| Converting DFS to iterative stack without storing next-edge index | Wrong `tout`, scrambled event order | Use `(u,nextNeighborIndex)` frames |
| Using `int timer` for huge `V` overflowing 32-bit int | Overflow reverses timestamp comparisons | Bound feasible `V` or use `long` timestamps |
| Assuming `tin/tout` are independent of neighbor order | Timestamps shift when neighbor order changes | Fix neighbor/root order in examples and tests |

## 15. How to Test Timestamps and Edge Classification Properly

### 15.1. Structural Timestamp Checks

After DFS finishes on `n` vertices:

1. Every vertex has one `tin[u]` and one `tout[u]`.
2. Using a clock incremented from `0` on entry and exit, **`1..2n` each appear exactly once**.
3. `tin[u]<tout[u]` for every `u`.
4. Whenever `parent[v]=u`, `tin[u]<tin[v]<tout[v]<tout[u]` holds.
5. For every pair of distinct vertices, intervals are **completely nested or disjoint**; never partially overlapping.
6. The number of TREE edges equals `n` minus the number of DFS roots.

### 15.2. Edge and Cycle Checks

- Total edge events equal total length of all adjacency lists, **including parallel edges**.
- TREE always goes to a newly discovered vertex.
- BACK connects a vertex to a GRAY ancestor at scan time; when DFS finishes, the ancestor's interval encloses the source's interval (self-loops allowed).
- FORWARD connects a proper ancestor to a descendant without being the edge that discovered the target.
- CROSS has disjoint intervals.
- Cross-check **`hasCycle`** against an independent algorithm: **Kahn's indegree topological sort**. If Kahn cannot peel all `n` vertices, the graph has a cycle; this must match DFS finding at least one BACK edge.
- If acyclic, verify every edge `u\to v` satisfies `pos[u]<pos[v]` in the returned topological order.

### 15.3. Edge Cases to Test

```text
Empty graph: n=0
Single vertex, no edges: n=1, adj[0]=[]
Single self-loop: n=1, adj[0]=[0]
Two-vertex bidirectional cycle: 0->1, 1->0
Two parallel edges: 0->1, 0->1
Long chain: 0->1->2->...->(n-1)
Diamond DAG: 0->1, 0->2, 1->3, 2->3
Multiple components: vertices/groups unreachable from root 0
Dense graph: enough edges to exercise all four types TREE/BACK/FORWARD/CROSS
Undirected graph with two parallel edges: must use edge IDs
```

During randomized testing, keep **seed** and **adjacency list order** fixed so timestamps and edge types are exactly reproducible. When debugging mismatches, print `tin`, `tout`, `parent`, target color at scan time, and the full edge-event trace.

**Note:** two DFS implementations using different neighbor orders are not required to produce **identical timestamps or edge classifications**. Compare order-independent invariants such as **cycle existence**, or match both input/neighbor orders when comparing details.

## 16. Practice Exercises

**Exercise 1 — Chain Timestamps.** Given `0\to1\to2`, starting at `0` with clock incremented on entry and exit, compute `tin/tout`.

*Answer:* `tin=[1,2,3]`, `tout=[6,5,4]`.

**Exercise 2 — Ancestor Check.** If `I(1)=[2,7]` and `I(3)=[4,5]`, is vertex `1` a DFS ancestor of `3`?

*Answer:* yes, because `2<4<5<7`.

**Exercise 3 — Tree and Forward Edges.** A graph has `0\to1`, `1\to2`, `0\to2` and scans `0\to1` first. Classify the three edges.

*Answer:* `0\to1` TREE, `1\to2` TREE, `0\to2` FORWARD.

**Exercise 4 — Cross Edge.** In DAG `0\to1\to3` and `0\to2\to3`, after branch `1\to3` finishes, what type is `2\to3`?

*Answer:* CROSS, because `3` is BLACK and not in `2`'s DFS subtree.

**Exercise 5 — Cycle.** While at `6`, edge `6\to4` sees `4` GRAY. What do we know for sure?

*Answer:* it is BACK and a directed cycle exists: the TREE path from `4` down to `6` plus edge `6\to4`.

**Exercise 6 — Self-Looping Vertex.** Does `adj[0]=[0]` have a cycle? What edge type is it?

*Answer:* yes, a length-`1` cycle; `0\to0` is BACK.

**Exercise 7 — DFS Forest.** In Section 6's timestamp table, does vertex `7` belong to `0`'s DFS subtree?

*Answer:* no. `I(0)=[1,14]` and `I(7)=[15,16]` are disjoint; `7` is another root.

**Exercise 8 — Reversing Exit Order.** In Section 8's DAG, `finishOrder=[3,1,2,0,4]`. What is the topological order?

*Answer:* `[4,0,2,1,3]`, obtained by reversing finish order since the graph has no BACK edges.

**Exercise 9 — Parallel Edges in Directed Graphs.** Two edges `0\to1` are scanned consecutively in DFS from `0`. The first is TREE; must the second also be TREE?

*Answer:* no. After the first edge and `dfs(1)` returns, `1` is already BLACK and a descendant of `0`, so the second edge is FORWARD.

**Exercise 10 — Undirected Graph and Parent Edge.** An undirected graph has only `0--1`. When DFS goes from `0` to `1`, why doesn't the adjacency entry from `1` back to `0` prove a cycle?

*Answer:* it is the **same physical edge** used to discover `1`. You must skip it when checking undirected cycles; with parallel edges, distinguish by edge ID.

**Exercise 11 — Independent Cycle Check.** Write Kahn's algorithm computing indegrees, repeatedly removing indegree-`0` vertices and decrementing neighbors' indegrees. When does a cycle exist?

*Answer:* if fewer than **`n`** vertices are removed, part of the graph contains a cycle, matching DFS having at least one BACK edge.

**Exercise 12 — Entry–Exit Without Recursion.** Design a stack frame holding a vertex and next neighbor index. When is `tout[u]` assigned?

*Answer:* only when `u`'s frame has no remaining neighbors to inspect, right before popping from the stack.

**Exercise 13 — Reachability vs. Ancestry.** If a CROSS edge `u\to v` exists, does `u` have a path to `v`? Must `u` be a DFS ancestor of `v`?

*Answer:* there is a direct path `u\to v`, yet `u` is **not** a DFS ancestor of `v` because their intervals are disjoint. This shows reachability is not equivalent to DFS-forest ancestry.

## Key Takeaways

**Three-color DFS** with a clock incremented at **both entry and exit** produces `tin[u],tout[u]`. Vertex `u` is a DFS ancestor of `v` (including itself) iff `tin[u]\le tin[v]` and `tout[v]\le tout[u]`. Intervals of any two distinct vertices are **completely nested or disjoint**.

When scanning **directed edge `u\to v`**:

- `v` **WHITE** ⇒ **TREE** (discovers vertex).
- `v` **GRAY** ⇒ **BACK** (to ancestor, cycle exists).
- `v` **BLACK** and `tin[u]<tin[v]` ⇒ **FORWARD**.
- `v` **BLACK** and `tin[u]>tin[v]` ⇒ **CROSS**.

A **BACK edge exists if and only if the directed graph has a directed cycle**. Without BACK edges, reversing finish order yields a **topological order**. In **undirected graphs**, both adjacency entries of an edge must be treated as **one physical edge**; in multigraphs, use **edge IDs** so parallel edges are never skipped by mistake.

Full DFS runs in **`O(V+E)`** time. More important than memorizing the four edge names is understanding **target color at scan time**, **how intervals nest**, and **the difference between directed and undirected edges**.
