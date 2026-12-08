# Topological Sorting via DFS Finish Order

**Topological sorting** is a way of ordering the vertices of a **Directed Acyclic Graph (DAG)** so that every edge `u→v` goes **from an earlier vertex to a later vertex** in the ordering. This technique is essential whenever tasks, modules, courses, compilation steps, or dynamic programming states have **before–after dependency relationships**.

A classic approach to producing a topological ordering uses **DFS and finish order**:

> Run DFS across **all vertices**; once DFS finishes processing all vertices reachable from `u`, append `u` to a list **in finish order**. If the graph has no cycles, **reversing that list** yields a valid topological ordering.

The condition "if it has no cycles" is critical: **reversing the DFS finish order of a cyclic graph does not turn it into a DAG**. A correct solver must detect cycles, report that no topological ordering exists, and never return an invalid list labeled as a "result."

This lesson belongs to **Graph Structures**. We will clarify DFS **discovery/finish** times, how to prove every edge goes in the right direction, the three colors **WHITE/GRAY/BLACK** for cycle detection, iterative DFS using a **stack frame** to avoid Java call stack overflow, handling isolated vertices or disconnected branches, comparisons with **Kahn's algorithm**, and a Java 17+ program independently verified across **4,166 small directed graphs**.

## 1. Mathematical Definition of a Topological Ordering

Given a directed graph `G=(V,E)`, where `V={0,1,...,n−1}` and an edge `(u,v)∈E` means `u→v`, a **topological ordering** is a **permutation** `order[0..n−1]` of all `n` vertices satisfying:

```text
For every edge u -> v:
    position[u] < position[v]
```

where `position[x]` is the index of vertex `x` in the `order` array.

Two mandatory requirements:

1. **All vertices are present, each exactly once.** A list missing an isolated vertex is not a topological ordering of the entire graph.
2. **Every edge points from left to right** in the list. Checking that the list is merely a permutation is not enough.

Example:

```text
0 -> 2
0 -> 3
1 -> 3
1 -> 4
2 -> 5
3 -> 5
4 -> 6
5 -> 6
7 is an isolated vertex
```

Both orderings below are valid:

```text
[0, 1, 2, 3, 4, 5, 6, 7]
[7, 1, 4, 0, 3, 2, 5, 6]
```

In both, the tail `u` of every edge `u→v` appears before `v`. Vertex `7` has no constraints with any other vertex, so it can stand in many different positions.

**A topological ordering need not be unique.** If a problem only asks for "a valid ordering," do not require code to match a single sample ordering. If a problem asks for the **lexicographically smallest ordering**, standard DFS reverse finish order **does not guarantee** that; Kahn's algorithm with a **min-priority queue** can be used instead.

### Dependency Interpretation

If `u→v` means "`u` must be completed before `v` can start," a topological ordering is a sequential execution schedule honoring all dependencies. Applications include:

- Choosing a course order when course A is a prerequisite for course B.
- Compiling software modules according to a dependency graph.
- Scheduling jobs with precedence constraints.
- Traversing DAG states in dynamic programming.
- Computing longest/shortest paths on a DAG in an appropriate topological order.

Graphs here are **directed**. Do not drop edge directions: dropping directions erases the mandatory "before–after" ordering information.

## 2. When Does a Topological Ordering Exist? Exactly When the Graph Is a DAG

A fundamental theorem:

> **A finite directed graph has a topological ordering if and only if it contains no directed cycles.**

### If a Cycle Exists, No Ordering Is Possible

Suppose there is a cycle:

```text
a -> b -> c -> a
```

A topological ordering would force:

```text
position[a] < position[b]
position[b] < position[c]
position[c] < position[a]
```

This implies `position[a]<position[a]`, a contradiction. Longer cycles fail the same way. Even a **self-loop `u→u`** is a cycle of length 1 requiring `position[u]<position[u]`, which is impossible.

### If No Cycle Exists, an Ordering Can Always Be Constructed

In any non-empty DAG, there is always at least one vertex with **no incoming edges** (*indegree* equal to 0). If every vertex had an incoming edge, starting at any vertex and repeatedly stepping backward along an incoming edge would eventually repeat a vertex since the vertex set is finite, forming a cycle and contradicting the assumption.

We can take an indegree-0 vertex as the start of the ordering, remove that vertex and its outgoing edges, and repeat. This is the idea behind **Kahn's algorithm**. DFS reverse finish order provides a different proof, presented in Section 5.

### Cycle Detection Differs from "Trying to Sort Anyway"

Never return a topological ordering when the graph contains a cycle; even a list containing all `n` vertices cannot satisfy every edge. A clear API can return:

```text
DAG:    order = a valid permutation of all vertices
Cyclic: order = [] and cycle = an example directed cycle
```

For the empty graph `n=0`, an empty permutation exists, so the empty graph is a **DAG** and its valid topological ordering is `[]`. Therefore **checking only whether `order` is empty to infer a cycle is wrong** when `n=0`; return an explicit `isDAG` flag or compare the order length against `n`.

## 3. DFS Has Two Timestamps: Discovery and Finish

In **Depth-First Search (DFS)**, a vertex `u` passes through three states:

1. **WHITE (0):** not yet discovered.
2. **GRAY (1):** entered DFS of `u` but **not yet finished**; `u` is currently on the active DFS path stack.
3. **BLACK (2):** all outgoing edges of `u` have been examined and all recursive child DFS calls from `u` have finished.

If we assign an incrementing timestamp, we have:

```text
discover[u] = time of WHITE -> GRAY transition
finish[u]   = time of GRAY -> BLACK transition

discover[u] < finish[u]
```

**Discovery order** differs from **finish order**. Topological sorting via DFS must take the **reverse of the finish order**, not merely the order in which vertices were first discovered.

### Path Example

```text
A -> B -> C
```

DFS starting at A:

```text
Discover:       A, B, C
Finish:         C, B, A
Reverse finish: A, B, C
```

If a vertex were added to the list **upon discovery** and then reversed, we would get `C,B,A`, violating every dependency. A vertex must be appended **after** all of its outgoing edges have been processed.

### Postorder and Reverse Postorder

- **Postorder / finish order:** vertices are recorded in the list at DFS finish time.
- **Reverse postorder:** reversing the postorder list, equivalent to sorting vertices in **descending order of finish time**.

In a DAG, reverse postorder is a valid topological ordering. Even when directed edges create multiple branches and multiple DFS roots, the result remains valid provided DFS covers **the entire vertex set**.

## 4. Recursive DFS Topological Sort Pattern

Assuming the graph is already known to be a DAG, the basic template is:

```text
visited[0..n-1] = false
finishOrder = []

dfs(u):
    visited[u] = true
    for v in adj[u]:
        if not visited[v]:
            dfs(v)
    finishOrder.add(u)     // AFTER processing all neighbors

for root = 0..n-1:
    if not visited[root]:
        dfs(root)

topologicalOrder = reverse(finishOrder)
```

**Condition:** The template above produces a reliable topological ordering on its own only when **DAG status is guaranteed by the input or another check**. To both find an ordering and detect cycles, replace the simple `visited` flag with **three colors** (Section 6).

### Why Is There an Outer Loop Over All Vertices?

A single `dfs(0)` only follows directed edges starting from 0. It cannot reach vertices unreachable from 0, including vertices with edges pointing **into** 0, independent branches, or isolated vertices.

If the problem asks to order the entire graph, we must run:

```text
for root = 0..n-1:
    if WHITE:
        DFS(root)
```

Starting from an unvisited vertex creates **a new tree in the DFS forest**. Do not conflate trees in a **directed DFS forest** with weakly or strongly connected components; the goal here is to **cover all vertices** and build the finish order, not to partition connectivity groups.

### What Must Be Initialized Before DFS?

- `color[v]=WHITE` for all vertices.
- `parent[v]=-1` if reconstructing a cycle witness.
- `finishOrder=[]` empty.
- `clock=0` if recording discovery and finish timestamps.
- `stack=[]` before each DFS from a new root, or ensure the previous stack is empty.

**Do not reset colors between root iterations:** doing so would allow a vertex to be explored multiple times, introduce duplicates into `finishOrder`, and break `O(V+E)` complexity.

## 5. Proof That Reverse Finish Order Is Topological in a DAG

We need to prove: for **every edge `u→v` in a DAG**, `finish[u]>finish[v]`. If this holds, sorting vertices by descending finish time places `u` before `v`.

Consider the moment DFS inspects edge `u→v`. There are three cases for `v`:

**Case 1 — `v` is still WHITE.**

DFS enters `v`, explores and finishes the entire subtree of `v` **before** finishing `u`. Therefore:

```text
finish[v] < finish[u]
```

**Case 2 — `v` is already BLACK.**

`v` finished before the edge from `u` was examined, while `u` is still GRAY and unfinished. Hence:

```text
finish[v] < finish[u]
```

**Case 3 — `v` is currently GRAY.**

`v` is currently on the active DFS path from an ancestor to `u`. Edge `u→v` forms a **directed cycle**: the DFS tree path from `v` down to `u`, followed by edge `u→v`. This case **cannot occur in a DAG**.

Thus, if the graph is a DAG, for every edge `u→v` we have:

```text
finish[u] > finish[v]
```

Sorting by descending finish time gives `position[u]<position[v]`. Moreover, each vertex finishes exactly once, so the list is a permutation of all `n` vertices. Therefore it is a **topological ordering**.

**This proof holds for the entire graph**, not just a single DFS tree. Even if `u` and `v` belong to different DFS trees, for an edge `u→v` in a DAG, `v` cannot be GRAY when the edge is examined. It is either already BLACK or will be visited from `u`, so the finish-time inequality still holds.

### Connection to DFS Edge Classification

In a directed graph, edges fall into:

- **Tree edge:** to a WHITE vertex, becoming a DFS tree edge.
- **Back edge:** to a GRAY vertex, proving a directed cycle exists.
- **Forward edge / cross edge:** to a BLACK vertex; though their ancestor relationships differ, neither breaks topological ordering in a DAG.

Do not conclude "an edge to a visited vertex means a cycle." Only an edge to a **currently GRAY** vertex—one on the active DFS path—is immediate proof of a cycle.

## 6. Three-Color Cycle Detection and Constructing a Concrete Cycle

Suppose DFS is examining edge `u→v`.

| Color of `v` | Action | Meaning |
| --- | --- | --- |
| WHITE | Mark GRAY and DFS(v) | First discovery of v |
| GRAY | Report **directed cycle** | Edge back to an active ancestor |
| BLACK | Ignore in DFS (do not reopen) | v has already finished processing |

In this implementation, **GRAY represents being on the active recursion stack / frame stack**, not merely "visited at some point."

### Cycle Example

```text
0 -> 1 -> 2 -> 0
          |
          v
          3
```

When DFS is at 2 and sees edge `2→0`, vertex 0 is still GRAY. The parent chain in the DFS tree is:

```text
0 -> 1 -> 2
```

Adding edge `2→0` closes the cycle:

```text
[0,1,2,0]
```

The witness can be constructed as follows:

1. Start from `u=2`.
2. Follow `parent[2]=1`, `parent[1]=0` back to `v=0`.
3. Reverse the backward sequence to `[0,1,2]`.
4. Append `0` at the end to represent edge `2→0`.

Every consecutive pair of vertices in the witness must have an edge in the **correct direction**. Both endpoints match because it represents a closed walk.

### Self-Loops and Parallel Edges

- For a self-loop `u→u`, while exploring `u` it is still GRAY; the cycle is `[u,u]`. A graph with even a single self-loop **has no topological ordering**.
- Two copies of an edge `u→v` **do not create a cycle**; if `v` is BLACK, both can be ignored. If `v` is WHITE on the first copy, DFS explores `v` and returns; the second copy simply sees `v` as BLACK.
- If both `u→v` and `v→u` exist, that is a two-vertex cycle `[u,v,u]`.

**Do not apply the raw "edge to GRAY = cycle" rule directly to undirected graphs** without ignoring the edge back to the immediate parent: an undirected edge is stored in both directions, so a child sees its parent as GRAY even on a normal tree edge. This lesson focuses strictly on **directed graphs**.

### What Should Be Returned When a Cycle Exists?

Return explicitly:

```text
dag = false
order = []
cycle = a closed witness, e.g. [0,1,2,0]
```

The finish order at the moment a cycle is detected may be **incomplete**. Never take the finished portion, reverse it, and label it as a topological order. In the Java program, when a cycle is found, the `order` and `finishOrder` lists in the result are intentionally set **empty**; the timestamp arrays are only an incomplete trace and must not be interpreted as a topological ordering.

## 7. Iterative DFS with Stack Frames: Avoiding Java Call Stack Overflow

Recursive DFS is concise, but on a very long path graph (e.g., several hundred thousand vertices), call nesting depth can cause Java to throw `StackOverflowError`.

We can simulate function entry/exit using an explicit **frame stack** on the heap. Each frame stores:

```text
vertex       // Vertex currently on the DFS stack
nextNeighbor // Index of the next unexamined neighbor
```

Execution flow:

```text
for root = 0..n-1:
    if root is BLACK: skip
    if root is WHITE:
        color[root] = GRAY
        discover[root] = ++clock
        stack.push(Frame(root,0))

        while stack has frames:
            frame = stack.peek()
            u = frame.vertex

            if frame.nextNeighbor == adj[u].size:
                color[u] = BLACK
                finish[u] = ++clock
                finishOrder.add(u)
                stack.pop()
                continue

            v = adj[u][frame.nextNeighbor]
            frame.nextNeighbor++

            if color[v] == WHITE:
                parent[v] = u
                color[v] = GRAY
                discover[v] = ++clock
                stack.push(Frame(v,0))

            else if color[v] == GRAY:
                detect cycle and return failure result

after all roots:
    topo = reverse(finishOrder)
```

**Why must `nextNeighbor` be stored?** When descending into a child vertex, the parent frame must "pause" at the exact next neighbor index. Once the child finishes, the algorithm resumes examining the rest of the parent's adjacency list. Only after all neighbors have been examined does the parent frame finish and get appended to `finishOrder`.

### A Vertex-Only Stack Can Break Finish Order

If you use:

```text
pop u from stack
finishOrder.add(u)
push neighbors onto stack
```

then `u` is recorded as "finished" **before its child vertices complete**. That is not DFS postorder; reversing it can violate edges. You must use **frames with a neighbor index** or an **enter/exit event** technique that properly preserves colors and finish order.

### When Should Colors Be Assigned?

- Upon discovery → `WHITE→GRAY`, right before pushing the frame.
- When the frame finishes all neighbors → `GRAY→BLACK`, right before popping and recording finish.
- Do not transition directly WHITE→BLACK at push time: when encountering an edge back to the active path, GRAY information would be missing to detect the cycle.

Each vertex has its frame pushed once, and each adjacency entry is examined once. Thus this structure preserves `O(n+m)` time for DFS given an adjacency list.

## 8. Detailed Trace on a DAG with Branches and an Isolated Vertex

Revisit the 8-vertex graph:

```text
0 -> 2, 0 -> 3
1 -> 3, 1 -> 4
2 -> 5
3 -> 5
4 -> 6
5 -> 6

Vertex 7 has no edges.
```

The program also adds **a duplicate copy of `2→5`** to test parallel edges; that does not change the DAG.

Conventions:

- Iterate roots in order `0,1,...,7`.
- Each vertex's adjacency list **is sorted in ascending order**.
- The timestamp counter starts at `0`; increments once on discovery and once on finish.

### DFS Execution Trace

Starting `root=0`:

```text
0 -> 2 -> 5 -> 6
                   finish 6, then 5, then 2

back to 0 -> 3
                 3 sees 5 is BLACK, so does not reopen
                 finish 3, then finish 0
```

Continuing the root loop: `1` is still WHITE.

```text
1 -> 3 is BLACK, skip
1 -> 4 -> 6 is BLACK, finish 4, then finish 1
```

Finally `root=7` is still WHITE; as an isolated vertex, it is discovered and immediately finishes.

**Finish order (postorder):**

```text
[6, 5, 2, 3, 0, 4, 1, 7]
```

**Reversed (reverse postorder = topological ordering):**

```text
[7, 1, 4, 0, 3, 2, 5, 6]
```

Discovery/finish time table:

| Vertex | `discover[v]` | `finish[v]` |
| ---: | ---: | ---: |
| 0 | 1 | 10 |
| 1 | 11 | 14 |
| 2 | 2 | 7 |
| 3 | 8 | 9 |
| 4 | 12 | 13 |
| 5 | 3 | 6 |
| 6 | 4 | 5 |
| 7 | 15 | 16 |

For example, `0→2`: `finish[0]=10>finish[2]=7`, so 0 precedes 2 in descending finish order. Similarly, `3→5`: `9>6`; `5→6`: `6>5`. Every edge satisfies this decreasing finish-time relation.

Vertex 7 is appended last to `finishOrder` because it is the last root in the outer scan; after reversal, it stands **at the start of the topological ordering**. This is valid: 7 has no dependencies on any vertex, so it can be placed at either the beginning or the end.

### Kahn's Ordering on the Same DAG Can Differ

Using Kahn's algorithm with a **min-priority queue** for indegree-0 vertices produces:

```text
[0, 1, 2, 3, 4, 5, 6, 7]
```

Both orderings are valid. The fact that the two algorithms print different outputs **does not prove either is wrong**. To compare outputs, verify **`position[u]<position[v]` for every edge** rather than comparing arrays element-by-element.

## 9. Comparing DFS Finish Order and Kahn's Algorithm

Two ways to solve the same problem from opposite directions:

| Aspect | DFS reverse finish order | Kahn indegree |
| --- | --- | --- |
| Core idea | Complete downstream dependent vertices first, then reverse list | Output vertices with no remaining incoming dependencies first |
| Auxiliary data | Color 0/1/2, DFS stack, finish order | Indegree, queue or priority queue |
| Cycle detection | Edge to a GRAY vertex | Fewer than `n` vertices dequeued |
| Deterministic order? | If root and adjacency order are fixed | If indegree-0 tie-breaking policy is fixed |
| Correctness argument | For every `u→v`, `finish[u]>finish[v]` | When dequeuing u, all incoming edges to u have been removed |
| Base runtime | `O(n+m)` | `O(n+m)` with regular queue |
| Runtime for lexicographically smallest | Standard DFS does not directly guarantee it | `O((n+m)log n)` with min-priority queue |
| Diagnostic on cycle | Can return a **witness** via parent pointers | Can report remaining un-dequeued vertices |

**Simple Kahn's algorithm:**

```text
indegree[v] = number of edges entering v
queue = all vertices with indegree 0

while queue is not empty:
    dequeue a vertex u
    append u to order
    for each edge u -> v:
        indegree[v]--
        if indegree[v] becomes 0: enqueue v

if order.size == n:
    order is a topological order
else:
    graph has a cycle
```

In a **multigraph with parallel edges**, indegree must **count every stored edge**, and processing `u` must **decrement once per stored edge**. If initialization counts duplicate edges while decrementing silently deduplicates them, a vertex may never reach 0 even in a valid DAG.

### When to Choose Which?

- **DFS finish order:** convenient when already running DFS for another task, wanting exact edge before/after finish invariants, or needing to reconstruct a cycle via parent pointers.
- **Kahn with queue:** clearly models "do what has all prerequisites satisfied first"; easy to apply to scheduling.
- **Kahn with priority queue:** suitable when the problem requires the **lexicographically smallest** topological ordering. Many distinct topological orderings are valid if no tie-break is specified.
- **Need SCCs:** do not call topological DFS on a cyclic graph and expect a vertex ordering; decompose into SCCs with Tarjan/Kosaraju if the problem requires condensing the graph into a DAG.

## 10. Java 17+ — Three-Color DFS, Stack Frames, Cycles, and Verification

The program **TopoDFSFinishDemo.java** is designed to read as a self-contained mini-project:

1. `fromEdges` takes a vertex count and **directed edge** list; validates endpoints and builds **sorted** adjacency lists for deterministic stdout. Supports self-loops and parallel edges.
2. `topologicalByDFS` uses **iterative frame-based DFS**, detecting cycles immediately upon encountering a GRAY vertex; on a DAG it returns the topological order, finish order, and timestamp arrays.
3. `kahnMin` is an independent solver using **indegree and a min-priority queue**.
4. `validTopological` checks that a list is a full permutation and every edge `u→v` satisfies `position[u]<position[v]`.
5. `validCycleWitness` verifies that the returned cycle walk genuinely follows directed edges.
6. `existsTopologicalByPermutations` is a **brute-force oracle** for tiny inputs: tries vertex permutations and uses `validTopological` to determine whether an ordering exists, without relying on DFS or Kahn.
7. `verifyAllSmallDigraphs` tests **every simple directed graph without self-loops for `n=0..4`**, cross-checking three perspectives: DFS, Kahn, and brute force, while verifying every edge has valid finish times in every DAG.

**For cyclic graphs**, topological order and finish order are returned **empty**, accompanied by a cycle witness. The timestamp arrays may hold partially computed values and **must not be used** as a complete finish order.

### Full Source Code

Save as **TopoDFSFinishDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.PriorityQueue;

public class TopoDFSFinishDemo {
    record Graph(int n, List<List<Integer>> out) {}

    record Result(
        boolean dag,
        List<Integer> order,
        List<Integer> finishOrder,
        List<Integer> cycle,
        int[] discover,
        int[] finish
    ) {}

    record Counts(int graphs, int dags, int cyclic) {}

    // DFS frame tracking the next unexamined neighbor index.
    static final class Frame {
        final int vertex;
        int nextIndex;

        Frame(int vertex) {
            this.vertex = vertex;
        }
    }

    // Directed graph only. Does not modify caller's edges array.
    static Graph fromEdges(int n, int[][] edges) {
        if (n < 0 || edges == null) {
            throw new IllegalArgumentException("bad n or edges");
        }

        List<List<Integer>> out = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            out.add(new ArrayList<>());
        }
        for (int[] e : edges) {
            if (e == null || e.length != 2) {
                throw new IllegalArgumentException("need a directed edge");
            }
            int u = e[0], v = e[1];
            if (u < 0 || v < 0 || u >= n || v >= n) {
                throw new IllegalArgumentException("edge outside [0,n)");
            }
            out.get(u).add(v);
        }

        // Sort on NEW lists without mutating edges.
        for (int u = 0; u < n; u++) {
            Collections.sort(out.get(u));
            out.set(u, List.copyOf(out.get(u)));
        }
        return new Graph(n, List.copyOf(out));
    }

    static Result topologicalByDFS(Graph g) {
        int n = g.n();
        // 0=WHITE, 1=GRAY, 2=BLACK.
        byte[] color = new byte[n];
        int[] parent = new int[n];
        int[] discover = new int[n];
        int[] finish = new int[n];
        Arrays.fill(parent, -1);

        List<Integer> finished = new ArrayList<>(n);
        int clock = 0;

        for (int root = 0; root < n; root++) {
            if (color[root] != 0) {
                continue;
            }

            ArrayDeque<Frame> stack = new ArrayDeque<>();
            color[root] = 1;
            discover[root] = ++clock;
            stack.push(new Frame(root));

            while (!stack.isEmpty()) {
                Frame current = stack.peek();
                int u = current.vertex;
                List<Integer> neighbors = g.out().get(u);

                if (current.nextIndex == neighbors.size()) {
                    // FINISH only after all outgoing edges are examined.
                    color[u] = 2;
                    finish[u] = ++clock;
                    finished.add(u);
                    stack.pop();
                    continue;
                }

                int v = neighbors.get(current.nextIndex++);

                if (color[v] == 0) {
                    parent[v] = u;
                    color[v] = 1;
                    discover[v] = ++clock;
                    stack.push(new Frame(v));
                } else if (color[v] == 1) {
                    // Back edge u->v where v is an ancestor
                    // still GRAY on the stack: build v..u..v.
                    List<Integer> backward = new ArrayList<>();
                    int x = u;
                    backward.add(x);

                    while (x != v) {
                        x = parent[x];
                        if (x < 0) {
                            throw new IllegalStateException(
                                "broken DFS parent chain");
                        }
                        backward.add(x);
                    }
                    Collections.reverse(backward);
                    backward.add(v);

                    // On cycle, do not return an incomplete
                    // topo/finish order as a result.
                    return new Result(
                        false, List.of(), List.of(),
                        List.copyOf(backward), discover, finish);
                }
                // color[v]==2: already BLACK, do not reopen.
            }
        }

        ArrayList<Integer> order = new ArrayList<>(finished);
        Collections.reverse(order);
        return new Result(
            true, List.copyOf(order), List.copyOf(finished),
            List.of(), discover, finish);
    }

    // Check validity, NOT against a single sample order.
    static boolean validTopological(Graph g, List<Integer> order) {
        if (order == null || order.size() != g.n()) {
            return false;
        }

        int[] position = new int[g.n()];
        Arrays.fill(position, -1);
        for (int index = 0; index < order.size(); index++) {
            int u = order.get(index);
            if (u < 0 || u >= g.n() || position[u] != -1) {
                return false;
            }
            position[u] = index;
        }

        for (int u = 0; u < g.n(); u++) {
            for (int v : g.out().get(u)) {
                if (position[u] >= position[v]) {
                    return false;
                }
            }
        }
        return true;
    }

    // Kahn + min-priority queue. Another valid solution may
    // differ from DFS reverse finish order.
    static List<Integer> kahnMin(Graph g) {
        int n = g.n();
        int[] indegree = new int[n];
        for (int u = 0; u < n; u++) {
            for (int v : g.out().get(u)) {
                indegree[v]++;      // Count parallel edges as well.
            }
        }

        PriorityQueue<Integer> ready = new PriorityQueue<>();
        for (int v = 0; v < n; v++) {
            if (indegree[v] == 0) {
                ready.add(v);
            }
        }

        ArrayList<Integer> order = new ArrayList<>(n);
        while (!ready.isEmpty()) {
            int u = ready.remove();
            order.add(u);
            for (int v : g.out().get(u)) {
                indegree[v]--;
                if (indegree[v] == 0) {
                    ready.add(v);
                }
            }
        }
        return order.size() == n
            ? List.copyOf(order) : List.of();
    }

    // Verify witness of a simple directed cycle.
    // Self-loop is represented as [u,u].
    static boolean validCycleWitness(Graph g, List<Integer> cycle) {
        if (cycle == null || cycle.size() < 2
                || !cycle.get(0).equals(
                    cycle.get(cycle.size() - 1))) {
            return false;
        }

        boolean[] seen = new boolean[g.n()];
        for (int i = 0; i + 1 < cycle.size(); i++) {
            int u = cycle.get(i), v = cycle.get(i + 1);
            if (u < 0 || v < 0 || u >= g.n() || v >= g.n()
                    || seen[u] || !g.out().get(u).contains(v)) {
                return false;
            }
            seen[u] = true;
        }
        return true;
    }

    // Independent oracle: try all permutations, only for n<=4.
    static boolean existsTopologicalByPermutations(Graph g) {
        int[] permutation = new int[g.n()];
        boolean[] used = new boolean[g.n()];
        return tryPermutation(g, permutation, used, 0);
    }

    static boolean tryPermutation(Graph g, int[] permutation,
                                  boolean[] used, int depth) {
        if (depth == g.n()) {
            ArrayList<Integer> order = new ArrayList<>(g.n());
            for (int v : permutation) {
                order.add(v);
            }
            return validTopological(g, order);
        }

        for (int v = 0; v < g.n(); v++) {
            if (used[v]) {
                continue;
            }
            used[v] = true;
            permutation[depth] = v;
            boolean found = tryPermutation(
                g, permutation, used, depth + 1);
            used[v] = false;
            if (found) {
                return true;
            }
        }
        return false;
    }

    // Exhaustive n<=4: DFS vs Kahn vs brute-force permutations.
    static void verifySmallGraph(Graph g) {
        Result dfs = topologicalByDFS(g);
        List<Integer> kahn = kahnMin(g);
        boolean brute = existsTopologicalByPermutations(g);
        boolean kahnFound = kahn.size() == g.n();

        if (dfs.dag() != brute || kahnFound != brute) {
            throw new AssertionError("DAG classification differs");
        }

        if (brute) {
            if (!validTopological(g, dfs.order())
                    || !validTopological(g, kahn)
                    || dfs.finishOrder().size() != g.n()) {
                throw new AssertionError("bad topological order");
            }

            // Core property: every edge u->v has f[u]>f[v].
            for (int u = 0; u < g.n(); u++) {
                for (int v : g.out().get(u)) {
                    if (dfs.finish()[u] <= dfs.finish()[v]) {
                        throw new AssertionError("finish-time proof");
                    }
                }
            }
        } else {
            if (!dfs.order().isEmpty()
                    || !validCycleWitness(g, dfs.cycle())) {
                throw new AssertionError("cycle witness is invalid");
            }
        }
    }

    // n=0:1, n=1:1, n=2:4, n=3:64, n=4:4096.
    static Counts verifyAllSmallDigraphs() {
        int checked = 0, dags = 0, cyclic = 0;
        for (int n = 0; n <= 4; n++) {
            List<int[]> possible = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = 0; v < n; v++) {
                    if (u != v) {
                        possible.add(new int[]{u, v});
                    }
                }
            }

            int graphs = 1 << possible.size();
            for (int bits = 0; bits < graphs; bits++) {
                ArrayList<int[]> selected = new ArrayList<>();
                for (int i = 0; i < possible.size(); i++) {
                    if ((bits & (1 << i)) != 0) {
                        selected.add(possible.get(i));
                    }
                }
                Graph g = fromEdges(
                    n, selected.toArray(new int[0][]));
                verifySmallGraph(g);
                checked++;
                if (topologicalByDFS(g).dag()) {
                    dags++;
                } else {
                    cyclic++;
                }
            }
        }
        return new Counts(checked, dags, cyclic);
    }

    public static void main(String[] args) {
        Graph sample = fromEdges(8, new int[][]{
            {0,2}, {0,3}, {1,3}, {1,4}, {2,5},
            {3,5}, {4,6}, {5,6}, {2,5}
        });
        Result r = topologicalByDFS(sample);
        if (!r.dag() || !validTopological(sample, r.order())) {
            throw new AssertionError("sample must be a DAG");
        }
        System.out.println("Sample finish order: "
                           + r.finishOrder());
        System.out.println("Sample topo by DFS: "
                           + r.order());
        System.out.println("Sample topo by Kahn: "
                           + kahnMin(sample));
        System.out.println("Sample DFS valid: "
                           + validTopological(sample, r.order()));
        System.out.println("Sample finish times: "
                           + Arrays.toString(r.finish()));

        Graph cyclic = fromEdges(4, new int[][]{
            {0,1}, {1,2}, {2,0}, {2,3}
        });
        Result ring = topologicalByDFS(cyclic);
        System.out.println("Cycle graph DAG: " + ring.dag());
        System.out.println("Cycle witness: " + ring.cycle());

        Result selfLoop = topologicalByDFS(
            fromEdges(2, new int[][]{{0,0}}));
        System.out.println("Self-loop witness: "
                           + selfLoop.cycle());

        Result isolated = topologicalByDFS(
            fromEdges(4, new int[0][]));
        System.out.println("Isolated topo: " + isolated.order());

        Result empty = topologicalByDFS(
            fromEdges(0, new int[0][]));
        System.out.println("Empty DAG: " + empty.dag());

        Counts counts = verifyAllSmallDigraphs();
        System.out.println(
            "Exhaustive directed graphs n<=4: "
            + counts.graphs() + " OK ("
            + counts.dags() + " DAG, "
            + counts.cyclic() + " cyclic)");
    }
}
```

### Compiling and Running

Use **JDK 17 or later** and save under the exact public class filename:

```bash
javac -encoding UTF-8 TopoDFSFinishDemo.java
java TopoDFSFinishDemo
```

**Expected stdout:**

```text
Sample finish order: [6, 5, 2, 3, 0, 4, 1, 7]
Sample topo by DFS: [7, 1, 4, 0, 3, 2, 5, 6]
Sample topo by Kahn: [0, 1, 2, 3, 4, 5, 6, 7]
Sample DFS valid: true
Sample finish times: [10, 14, 7, 9, 13, 6, 5, 16]
Cycle graph DAG: false
Cycle witness: [0, 1, 2, 0]
Self-loop witness: [0, 0]
Isolated topo: [3, 2, 1, 0]
Empty DAG: true
Exhaustive directed graphs n<=4: 4166 OK (573 DAG, 3593 cyclic)
```

### Component Breakdown of the Program

**`Graph/fromEdges`:** Every edge `(u,v)` is added **only in the direction `u→v`**. It never automatically adds a reverse edge as in undirected graphs. The function creates new adjacency lists and sorts them without modifying the caller's `edges[][]`. Duplicate edges may appear in the adjacency list without breaking DFS/Kahn.

**`Result`:** When `dag=true`, `order` is the topological order, `finishOrder` is the DFS finish order, and `discover[]/finish[]` are the complete timestamp traces. When `dag=false`, only `cycle` is a meaningful result; both `order` and `finishOrder` are empty by contract to prevent misusing an incomplete ordering. Timestamp arrays may contain uncomputed entries and must not be interpreted when a cycle is detected.

**`Frame`:** Each frame holds a vertex and its next outgoing edge index. It simulates **recursive DFS call state**, enabling exact detection of when a vertex finishes.

**`topologicalByDFS`:** WHITE vertices turn GRAY before pushing; once their adjacency list finishes, they turn BLACK and are appended to `finished`. Encountering an edge to a GRAY vertex triggers cycle reconstruction via `parent[]`; no fake topological order is produced for cyclic graphs.

**`validTopological`:** Simply constructs `position[]` and checks every edge `u→v`. The checker **does not depend on DFS order**, making it effective for catching bugs in topological order generation.

**`kahnMin`:** Uses **indegree and a priority queue**, completely distinct from DFS finish times. Multiple valid orderings exist; picking the smallest vertex ID among those with indegree 0 yields the **lexicographically smallest** topological ordering. The priority queue adds a `log n` factor to vertex insertion/extraction operations.

**`validCycleWitness`:** Checks that the witness has at least two entries, closes back to its starting vertex, follows valid directed edges at each step, and does not repeat intermediate vertices (aside from the repeated start/end vertex). Self-loops `[u,u]` are accepted.

**`existsTopologicalByPermutations`:** Tests every permutation on tiny inputs; a permutation is accepted if all edges go from left to right. Because it relies on neither DFS nor Kahn, it serves as an **independent oracle for topological-order existence**, though its runtime grows as `n!`.

**`verifyAllSmallDigraphs`:** With `n` vertices and no self-loops, there are `n(n−1)` distinct ordered vertex pairs eligible as edges. Each edge can be included or omitted, giving `2^{n(n−1)}` graphs. For `n=0..4`:

```text
n=0 : 1 graph
n=1 : 1 graph
n=2 : 4 graphs
n=3 : 64 graphs
n=4 : 4096 graphs
Total: 4166 graphs

DAG: 573
Cyclic: 3593
```

Every graph is cross-checked by all three methods. For DAGs, **`finish[u]>finish[v]` is also checked on every edge**. For cyclic graphs, the witness is verified to be a genuine directed cycle. **Self-loops and parallel edges** are tested in dedicated examples, because the exhaustive set above only includes edges between **two distinct vertices** with no duplicate edges.

### Testing Reliability and Limitations

The exhaustive 4,166-graph suite catches finish-comparison sign errors, missing outer loops, incorrect color transitions, misclassifying edges to BLACK vertices as cycles, and broken witness parent chains. However:

- Real-world performance on graphs with millions of vertices cannot be inferred from `n≤4` tests.
- The Java code is sized for in-memory sample inputs; it includes no stdin parser for massive graphs.
- General correctness comes from the proofs in Sections 5–6, while testing confirms the implementation over a finite domain.
- If a problem requires a specific tie-breaking rule or string labels, the vertex selection/sorting policy must be adjusted without breaking the topological condition.

## 11. Complexity and Memory Optimization

Let `n=|V|` and `m=|E|` be the number of stored directed edges:

**Basic DFS topological sort (given an adjacency list):**

- Initializing colors, parents, and timestamps: `O(n)`.
- Discovering and finishing each vertex once: `O(n)`.
- Examining each outgoing edge once: `O(m)`.
- Reversing `finishOrder`: `O(n)`.
- **Total `O(n+m)` time**, **`O(n)` auxiliary memory** for color/parent/stack/finishOrder and timestamp arrays, excluding the adjacency list itself.

**Building and sorting adjacency lists for deterministic output:**

```text
O(n+m) to build the lists,
O(sum_v degreeOut(v) * log(max(1,degreeOut(v)))) to sort
```

Thus the sample program incurs extra overhead for sorting adjacency lists; sorting is **not required** for topological-sort correctness, only for deterministic output.

**Kahn:**

- With a FIFO queue: `O(n+m)` time and `O(n)` auxiliary memory.
- With a **min-priority queue**: typically `O(n+m+nlog n)`, or the convenient upper bound **`O((n+m)log n)`** when bounding priority operations by vertex count; vertex insertions/removals total `O(n)`, while each edge is still examined once. Edge traversal and indegree updates take `O(m)`, and priority queue operations total `O(nlog n)`. Min-heap Kahn gives the lexicographically smallest topological order, though it is not necessarily faster than DFS.

**Permutation oracle:**

```text
Up to n! permutations × O(n+m) to check one permutation
```

Hence brute force should only be used to verify **very small `n`**, never as a production algorithm for large `n`.

### Stack Depth

Recursive DFS can reach depth `n` on a long path `0→1→...→n−1` and trigger `StackOverflowError` in the JVM. The heap-based frame stack version still uses **`O(n)` memory** without consuming Java call stack frames proportional to graph depth.

However, `ArrayDeque<Frame>` still allocates `Frame` objects; if `n,m` are huge and RAM is tight, you can optimize using two primitive arrays `stackVertex[]` and `stackNextNeighbor[]` or a CSR structure. Be sure to preserve the semantics of "finishing only after exhausting the adjacency list" when optimizing memory.

## 12. Common Traps and Self-Verification Tips

**1. Confusing DFS discovery order with finish order.** Vertices must be recorded upon **exiting DFS**, then reversed. Recording at discovery and reversing is incorrect.

**2. Forgetting to reverse finish order.** Finish order typically places dependent vertices earlier; topological order needs the **reverse**.

**3. Running only `dfs(0)`.** The graph may have multiple independent branches or isolated vertices. Loop externally over all `0..n−1`.

**4. Using only `visited[]` without cycle checking.** Reversing finish order is valid only on a DAG. To detect cycles in the same DFS pass, use three colors or an equivalent active-stack state.

**5. Treating every edge to a visited vertex as a cycle.** An edge to a BLACK vertex in a directed graph can be a perfectly normal forward or cross edge. Only an edge to a **GRAY** vertex indicates a cycle-forming back edge.

**6. Marking BLACK immediately upon pushing a DFS frame.** A vertex must remain GRAY until all its neighbors are processed; otherwise cycles will be missed.

**7. Using a vertex stack that finishes immediately on pop.** Child vertices may not have finished yet. Use neighbor-index frames or proper enter/exit events.

**8. Returning a topological order when the graph contains a self-loop.** Edge `u→u` is a cycle; witness `[u,u]` suffices to rule out a topological ordering.

**9. Thinking parallel edges create a cycle.** Two copies of `u→v` do not create a path from v back to u; the graph remains a DAG if no return path exists.

**10. Building a directed graph as undirected.** Automatically adding `v→u` creates a fake 2-vertex cycle from every edge `u→v`, breaking results.

**11. Forgetting to initialize/reset state before solving a new graph.** Never reuse color/timestamp arrays from a previous input without resetting; in the sample code, each call allocates fresh arrays.

**12. Testing by comparing output arrays against a single example.** A DAG can have many valid topological orderings. Build `position[]` and verify **every edge**; match a specific sequence only when a specific tie-break is required.

**13. Assuming DFS reverse finish order is always lexicographically smallest.** Output depends on root and adjacency list order. If lexicographically smallest is required, use Kahn's min-priority queue or prove another strategy.

**14. Confusing finish time with discovery time.** For edge `u→v` in a DAG, `finish[u]>finish[v]` holds, whereas `discover[u]<discover[v]` does not necessarily hold on every edge due to cross edges.

**15. Failing to validate edge endpoints.** With `n=4`, valid vertex indices are 0..3. An edge containing 4 must be rejected before array access.

**16. Failing to distinguish `n=0` from cyclic.** An empty graph has a valid empty topological ordering. Use a DAG flag or compare order length with `n`.

**17. Tracing a cycle witness in the wrong direction.** The parent chain walked backward from u to v must be reversed before appending v at the end; otherwise consecutive pairs may not be actual directed edges.

**18. Mishandling parallel edges in Kahn.** If indegree is incremented for every stored edge, it must be decremented for every stored edge when processing `u`.

**19. Applying directed color logic to undirected graphs while forgetting the parent edge.** In an undirected graph stored bidirectionally, seeing a GRAY parent is normal; that is not the topological sort problem covered here.

**20. Outputting an incomplete finish order as a topological order when a cycle is detected.** You must report failure and never claim a valid ordering exists.

## 13. Applications and Variants to Watch

### Course or Task Scheduling

A dependency graph `u→v` represents that `u` must precede `v`. If a dependency cycle exists, no sequential schedule can satisfy all constraints. A practical system should display a **cycle witness** so users know which constraints need fixing.

### Dynamic Programming on a DAG

Suppose state `dp[v]` depends on vertices `u` with edges `u→v`. Once a topological ordering is found, iterating `v` **in topological order** ensures all predecessors are computed beforehand (if transitions follow edge direction). This is the basis for longest/shortest paths on DAGs.

Not every problem uses forward topological order: if `dp[u]` depends on **successors `v`** via edges `u→v`, you may need to iterate in **reverse topological order**. The iteration order must match the **actual state dependency direction**, not the algorithm's name.

### Checking Existence vs. Specific Orderings

- Only need to know if a topological order exists: check for cycles (three-color DFS or whether Kahn dequeues all `n` vertices).
- Need any topological order: return DFS reverse finish order or Kahn.
- Need lexicographically smallest: min-heap Kahn.
- Need to enumerate **all** topological orderings: a much harder problem requiring backtracking over indegree-0 vertices at each step; the output count can grow factorially (an edgeless graph has `n!` topological orderings).

### Uniqueness vs. Non-Uniqueness

If at some step Kahn has **more than one indegree-0 vertex** ready, multiple choices exist, proving more than one topological ordering exists. If **every step has exactly one choice**, the topological ordering is unique. This criterion relies on peeling vertices in a DAG, not on DFS happening to return a deterministic list.

### Topological Sorting After SCC Condensation

If a graph contains cycles, no topological ordering exists over **individual vertices**. However, you can find **strongly connected components (SCCs)** with Tarjan/Kosaraju and contract each SCC into a super-vertex. The **condensation graph** among SCCs is always a DAG, allowing you to topologically sort the **SCC groups**—not the original vertices as if cycles had vanished.

## 14. Practice Exercises

**Exercise 1 — Position-based topological verification.** For the DAG in Section 8, build `position[]` for `[7,1,4,0,3,2,5,6]` and verify `position[u]<position[v]` for every edge `u→v`.

**Exercise 2 — DFS trace.** For `0→1, 0→2, 1→3, 2→3`, scan roots and adjacency lists in ascending order. Record discovery/finish times, finish order, and reverse finish order. Explain why reversing discovery order fails.

**Exercise 3 — Isolated vertices.** With `n=5` and only edges `0→2, 1→3`, find a full topological ordering including vertex 4. If only `dfs(0)` is called, which vertices are missing?

**Exercise 4 — Cycle witness.** For edges `0→1, 1→2, 2→0`, trace the three colors and parent pointers. When DFS at 2 sees 0 is GRAY, construct the witness `[0,1,2,0]`.

**Exercise 5 — Self-loop.** Why does a graph with only edge `(3,3)` already have no topological ordering, even if all other vertices are independent? How should the cycle be printed?

**Exercise 6 — Parallel edges.** With `n=3`, edges `0→1` twice and `1→2` once, run DFS topological sort and Kahn. Why must Kahn decrement `indegree[1]` twice when processing 0?

**Exercise 7 — Two valid orderings.** Given two independent vertices with no edges, list all topological orderings. Explain why DFS returning `[1,0]` and min-heap Kahn returning `[0,1]` is not a contradiction.

**Exercise 8 — DAG versus cyclic.** Apply the check "every edge u→v has finish[u]>finish[v]" on a DAG, then show why on a cyclic graph at least one edge violates this relation if you force an unverified finish order.

**Exercise 9 — Iterative DFS.** Reimplement DFS topological sort using two stack event types `ENTER` and `EXIT` instead of a neighbor-index frame. Ensure a vertex is recorded as finished **only after** its outgoing edges are processed while still detecting cycles via GRAY.

**Exercise 10 — Kahn and lexicographical order.** Write Kahn with a standard queue and with `PriorityQueue<Integer>`. Compare outputs and complexities; prove that the min-heap selects the lexicographically smallest topological order.

**Exercise 11 — Exhaustive small-graph verification.** Generate all simple directed graphs with `n=4` and no self-loops (`2^{12}=4096` graphs). Use brute-force permutations to test topological-order existence and compare against three-color DFS.

**Exercise 12 — Weighted DAG.** If edge `u→v` has weight `w(u,v)` and the graph is a DAG, use topological order to compute the longest path from a source. Why is edge-respecting order required for DP to have valid predecessor values?

**Exercise 13 — Dependency cycle.** Create courses `A→B, B→C, C→A`. Write user-friendly cycle witness formatting; after removing one constraint to make it a DAG, run topological sort again.

**Exercise 14 — SCC.** On a cyclic graph, find SCCs and condense into a DAG. Why does the topological order of the condensation DAG only order **the groups**, rather than claiming vertices within an SCC can be ordered respecting all internal edges?

## 15. Pre-Submission Checklist

1. **Confirmed edge direction?** `u→v` means `u` before `v`, never reversed or merged bidirectionally.
2. **Input validated?** `n≥0` and all edge endpoints within `0..n−1`?
3. **All `n` vertices covered?** Including isolated vertices and branches unreachable from the first root?
4. **Colors initialized properly?** 0/1/2 consistent with WHITE/GRAY/BLACK?
5. **Recorded finish at the right time?** Only after all neighbors of the vertex are processed?
6. **Back edges detected?** An edge to GRAY in directed DFS reports a cycle?
7. **Edges to BLACK not misclassified?** Finished vertices need no reopening and do not prove a cycle.
8. **Handled cyclic output properly?** Report no topological order, never return an incomplete finish order as a valid result?
9. **Topological order verified?** Reverse finish order and check `position[u]<position[v]` for every edge?
10. **Specific tie-break required?** If any topological order suffices, do not force matching a single sample; if lexicographically smallest is required, use min-heap Kahn.
11. **Adjacency order dependency understood?** Sort if deterministic output is needed, without counting sorting as part of basic `O(V+E)` DFS.
12. **Risk of `StackOverflowError`?** For very long paths, consider iterative DFS with frames or proper enter/exit events.
13. **Edge cases tested?** `n=0`, `n=1`, no edges, parallel edges, self-loop, 2-vertex cycle, multi-branch DAG, cycle in a separate component?
14. **Complexity and memory accurate?** DFS is `O(n+m)` given an adjacency list with `O(n)` auxiliary memory; min-heap Kahn adds `O(nlog n)`.
15. **Test oracle available?** On small graphs, are permutation brute force + `validTopological`, Kahn indegree, and cycle witness verification sufficient to catch bugs?

**Completion criteria:** You can prove that every DAG has a topological ordering, run three-color DFS across all vertices, record **finish times** and reverse **postorder** accurately, detect cycles via edges to GRAY, write frame-based iterative DFS and reconstruct a cycle witness, recognize that valid orderings may not be unique, and verify Java 17+ implementations against an independent algorithm.
