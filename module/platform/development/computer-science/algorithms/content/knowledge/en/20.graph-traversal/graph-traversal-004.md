# Recursive DFS and Stack-Based DFS

## Learning Objectives

**Depth-First Search (DFS)** is a graph traversal algorithm that explores deep along a branch first and **backtracks** when that branch has no new vertices left. There are two common implementations: using **recursion's call stack** and using an **explicit stack**. Both can visit the exact same set of reachable vertices; however, not every stack-based DFS produces the **same entry/exit order, parent tree, or finish times** as recursive DFS.

After this lesson, you will be able to:

1. Write recursive DFS on an adjacency list and determine `visited`, `parent`, `preorder`, and `postorder`.
2. Traverse from a single source or build a **DFS forest** for an entire graph, including isolated vertices and directed graphs.
3. Write DFS using a **vertex-only stack**, understanding **mark-on-push** versus **mark-on-pop**.
4. Recognize why merely reversing neighbor push order does not guarantee matching recursive DFS.
5. Use a **frame stack (vertex, nextNeighbor)** to accurately simulate the recursive execution flow.
6. Prove correctness, termination, and the `O(V+E)` time bound when using adjacency lists.
7. Apply DFS to path reconstruction, three-color directed cycle detection, topological ordering of DAGs, and components.
8. Run a complete **Java 17+** program with verifiable output.

---

## 1. The Graph Traversal Problem

Given a graph `G=(V,E)`, where V is the set of vertices and E is the set of edges. In the examples, vertices are numbered `0` to `n−1` and a directed graph is represented by an **adjacency list**:

```text
graph[v] = list of vertices u having an edge v -> u.
```

If the graph is undirected, each edge `{u,v}` must be added to **both adjacency lists**, unless the input construction already does so.

Consider the graph:

```text
0: [1, 2]
1: [2, 3]
2: [4]
3: [4]
4: [1]
5: [6]
6: []
```

There are seven vertices. From 0 we can reach `0,1,2,3,4` but not 5 or 6. Edge `4→1` creates cycle `1→2→4→1`. Component `5→6` forms another search tree when traversing the entire graph.

### 1.1. What Is DFS Used For?

DFS can serve several different requirements:

- **Reachability:** which vertices are reachable from vertex s?
- **Full-graph traversal:** list all vertices without missing parts unreachable from s.
- **DFS tree:** record the edge used to discover a vertex for the first time.
- **Preorder:** record a vertex right when it is entered/discovered.
- **Postorder:** record a vertex once all needed neighbors are checked and execution returns to its parent.
- **Cycles:** detect edges back to an **active** ancestor in directed DFS.
- **Other graph algorithms:** topological sort, Tarjan/Kosaraju, bridges, and articulation points in appropriate models.

Not every application only needs to "visit all vertices." If exact **finish times** are needed, the DFS implementation must preserve the exact **descend, backtrack, continue remaining neighbors** semantics.

### 1.2. DFS vs. BFS

| Aspect | DFS | BFS |
| --- | --- | --- |
| Strategy | Go deep down one branch, backtrack | Explore by distance layers |
| Structure | Call stack or explicit stack | Queue |
| Path found | An actual valid path, not necessarily shortest | Minimum edges on unweighted graphs |
| Adjacency list complexity | `O(V+E)` | `O(V+E)` |
| Typical applications | Cycles, topo, SCC, DFS tree | Minimum-edge path length, distance layers |

For example, with edges `0→1`, `1→2`, `2→3`, `0→3`: DFS checking 1 first can reach 3 in **three edges**, whereas BFS finds path `0→3` in **one edge**. Never use DFS parents as a certificate of shortest path.

---

## 2. `visited`, `parent`, and Entry/Exit Orders

### 2.1. `visited[]`

`visited[v]` indicates whether v has been marked under the chosen traversal policy. With **recursion**, we mark immediately upon **entering the `DFS(v)` call**. That stops re-invoking a vertex on a cycle:

```text
DFS(v):
    visited[v] = true
    for u in graph[v]:
        if !visited[u]:
            DFS(u)
```

If we waited until after scanning neighbors to mark, cycle `1→2→4→1` would cause infinite recursion.

### 2.2. `parent[]`

`parent[u]=v` means u was first discovered via edge `v→u`. For the root of a DFS tree, set `parent[root]=-1`.

`parent` is not necessarily **the unique vertex with an edge into u**: a graph can have many incoming edges. It is simply a tree edge chosen according to the algorithm's **order and discovery timing**. Changing neighbor order or marking timing can change `parent`.

### 2.3. Preorder and Postorder

In standard recursive DFS:

```text
DFS(v):
    visited[v] = true
    preorder.add(v)               // enter

    for u in graph[v]:
        if !visited[u]:
            parent[u] = v
            DFS(u)

    postorder.add(v)              // exit
```

- `preorder` records the **first entry** into a vertex.
- `postorder` records when **all neighbors** of the vertex are finished.

With the graph from Section 1 and scanning all roots in ascending order:

```text
Roots:      [0, 5]
Preorder:   [0, 1, 2, 4, 3, 5, 6]
Postorder:  [4, 2, 3, 1, 0, 6, 5]
Parent:     [-1, 0, 1, 1, 2, -1, 5]
```

Notice the cycle at 1–2–4 **does not cause infinite looping**, because when inspecting edge `4→1`, 1 is already marked.

### 2.4. Order Is Not Unique Unless Adjacency Lists Are Fixed

The two lists `graph[0]=[1,2]` and `graph[0]=[2,1]` contain the same set of neighbors yet yield **different entry orders**. Therefore, if an exact output sequence is required, the specification or program must define the neighbor inspection order, such as ascending ID.

Order also depends on:
- Whether adjacency lists are sorted or kept in input order.
- Whether recursive DFS or a vertex stack is used.
- Whether marking happens on push or on pop.
- How vertices already queued/stacked but not yet processed are handled.

---

## 3. Recursive DFS

Recursive DFS aligns most directly with the definition: upon meeting an unvisited vertex u in v's adjacency list, we **call `DFS(u)` immediately** and only return to inspect v's next neighbor after u's branch finishes.

### 3.1. Single-Source Pseudocode

```text
recursiveDFS(v):
    visited[v] = true
    preorder.append(v)

    for u in order in graph[v]:
        if !visited[u]:
            parent[u] = v
            recursiveDFS(u)

    postorder.append(v)
```

To consider only vertices reachable from s:

```text
visited = all false
parent = all -1
recursiveDFS(s)
```

For a graph with V vertices, s must lie in `[0,V)`.

### 3.2. DFS Forest for the Whole Graph

To avoid missing vertices unreachable from s:

```text
for v = 0..V-1:
    if !visited[v]:
        roots.add(v)
        recursiveDFS(v)
```

Each call from a new root creates a **tree** in the **DFS forest**.

**Undirected graph:** the number of roots/trees in a full-graph DFS forest equals the number of **connected components**.

**Directed graph:** the number of trees from the outer loop **does not by default** equal the number of SCCs or weakly connected components; it can change with root ordering. For SCCs, use an algorithm like Tarjan/Kosaraju; for weak connectivity, evaluate the graph after ignoring edge directions.

### 3.3. DFS Tree of the Example

From the order in Section 2, the tree edges are:

```text
0
└── 1
    ├── 2
    │   └── 4
    └── 3

5
└── 6
```

Edges `0→2`, `3→4`, and `4→1` exist in the graph but are not tree edges in this traversal.

### 3.4. Recursion Invariants

While `recursiveDFS(v)` is running:

1. v is marked exactly once upon entry.
2. Active calls form a tree path from the root to v.
3. All neighbors before the current position have been inspected; if descending into an unvisited neighbor was needed, **that branch has completed** before inspecting the next neighbor.
4. Once the loop ends, all outgoing edges from v have been inspected; only then is postorder recorded.
5. When returning to the parent call, execution resumes at the **exact position right after the neighbor just processed**.

Point 5 dictates how to simulate recursion using an explicit stack.

---

## 4. Why Is Explicit-Stack DFS Needed?

In Java, each recursive call occupies a **frame on the call stack**. On a very deep one-way path:

```text
0 -> 1 -> 2 -> ... -> 200000
```

the number of call frames grows with V. Each thread's stack size is finite; the program can hit `StackOverflowError` even when the algorithm logic is correct and the graph is acyclic.

Using `ArrayDeque` on the heap to manage work manually avoids the **call stack limit of recursive DFS**, though it does not eliminate memory requirements. An explicit stack can still need `O(V)` elements and can still exhaust the heap.

### 4.1. Two Different Stack Choices

**Vertex-only stack:**

```text
stack: [vertex, vertex, ...]
```

Convenient if you only need to visit reachable vertices, record a tree under a push policy, or run one action per vertex.

**Frame stack:**

```text
stack: [Frame(vertex, nextNeighbor), ...]
```

Necessary when simulating **suspended call states**, preserving exact preorder, postorder, and parents under the same adjacency order as recursion.

Conflating these two structures is a common reason traversal outputs differ from expectations.

---

## 5. Vertex-Only Stack DFS, Mark-on-Push

### 5.1. Pseudocode

```text
vertexStackDFS(s):
    stack.push(s)
    visited[s] = true

    while !stack.empty():
        v = stack.pop()
        popOrder.append(v)

        for u in reverse order of graph[v]:
            if !visited[u]:
                visited[u] = true
                parent[u] = v
                stack.push(u)
```

We iterate neighbors in **reverse** so the first neighbor in `graph[v]` ends up on **top of the stack**, popped before v's other neighbors:

```text
graph[v] = [a, b, c]
push(c), push(b), push(a)
=> pop(a) before b and c
```

However, this only **reverses the order among neighbors of a single expansion**; it does not faithfully reproduce how recursion descends and backtracks.

### 5.2. Invariants of Mark-on-Push

- A vertex is marked **when pushed onto the stack**, not when popped.
- If `visited[u]` is already true, u is already scheduled or processed, so it is not pushed a second time.
- Each vertex is popped once, and each adjacency list is scanned at most once.
- u's parent is set when u is first pushed.

**Name the list printed on pop `popOrder` or `processingOrder`.** In this variant, a vertex may have been marked long before being popped, so `popOrder` is not strictly "the order in which `visited` was marked."

### 5.3. Decisive Counterexample

Reusing the graph:

```text
0: [1,2]
1: [2,3]
2: [4]
3: [4]
4: [1]
5: [6]
6: []
```

**Recursive** from 0 processes:

```text
0 -> 1 -> 2 -> 4 -> backtrack -> 3
preorder from 0: [0,1,2,4,3]
```

**Mark-on-push vertex stack, reversed push order**:

```text
Pop 0, push 2 then 1.
Visited now contains 0,1,2; stack top-first = [1,2].

Pop 1: 2 is already visited so skip 2;
       push 3; stack = [3,2].
Pop 3: push 4; stack = [4,2].
Pop 4: edge to 1 is already visited.
Pop 2: edge to 4 is already visited.
```

Pop order from 0:

```text
[0,1,3,4,2]
```

Different from recursive preorder:

```text
[0,1,2,4,3]
```

Different parent results:

```text
Recursive:     parent[2] = 1, parent[4] = 2.
Vertex stack:  parent[2] = 0, parent[4] = 3.
```

**Both still reach the exact same set of vertices** from 0, but the discovery schedule and generated tree differ. If the problem only checks reachability, this usually does not matter. If it needs the **exact DFS tree, entry/exit times, or edge classification** of recursion, you must use the frame version.

### 5.4. What Is Mark-on-Pop?

Another style pushes the source onto the stack without **marking it immediately**:

```text
stack.push(s)

while !stack.empty():
    v = stack.pop()
    if visited[v]:
        continue

    visited[v] = true
    process(v)

    for u in reverse order in graph[v]:
        if !visited[u]:
            stack.push(u)
```

Here, a vertex **can be pushed multiple times** before its first pop (because different sources do not yet see it as visited). You must include `if visited[v] continue` after popping so it is not expanded again.

If multiple edges enter u, the number of pending stack entries can exceed V. Still, because each vertex is **expanded once** and each edge of an expanded vertex is checked once, total pushes are bounded by `O(V+E)`. Time remains `O(V+E)`, but **stack space can reach `O(V+E)`**, no longer bounded by `O(V)` as in mark-on-push.

**Parent note:** if you want `parent` to reflect actual discovery in a mark-on-pop version, do not arbitrarily assign parent whenever a duplicate copy is pushed: u may have been pushed from multiple edges before being processed the first time. Either store the parent alongside the stack entry or assign parent under a proven consistent policy.

---

## 6. Exact Simulation of Recursion: Frame Stack

In `DFS(v)`, when descending into neighbor u, the runtime retains v along with "how far through `graph[v]` we have scanned." When `DFS(u)` returns, it resumes from the next position in `graph[v]`.

A stack element holding only v cannot store that **resumption position**. We use:

```text
Frame {
    vertex        // Vertex whose call is active
    nextNeighbor  // Index of the next neighbor to check
}
```

### 6.1. Frame-Based Pseudocode

```text
frameDFS(s):
    visited[s] = true
    preorder.append(s)
    stack.push(Frame(s, nextNeighbor=0))

    while !stack.empty():
        f = stack.peek()

        if f.nextNeighbor == graph[f.vertex].length:
            postorder.append(f.vertex)
            stack.pop()
            continue

        u = graph[f.vertex][f.nextNeighbor]
        f.nextNeighbor++

        if !visited[u]:
            visited[u] = true
            parent[u] = f.vertex
            preorder.append(u)
            stack.push(Frame(u, nextNeighbor=0))
```

In this simulation:

- `peek()` inspects the top frame **without removing it**.
- If neighbors remain, we examine **one** neighbor per step.
- If the neighbor is unvisited, push a child frame immediately; the parent frame stays underneath, **waiting**.
- If no neighbors remain, record `postorder` and pop the frame—equivalent to a `return` statement in recursive DFS.

### 6.2. Frame Stack Invariants

At every moment:

1. Frames from bottom to top correspond to **active recursive calls** in parent–child order.
2. Each frame recorded preorder and marked its vertex **right when pushed**.
3. `nextNeighbor` is the exact next neighbor that the corresponding call must inspect.
4. A parent frame **does not** continue scanning while a child frame remains above it.
5. When a frame is popped, its entire adjacency list has been checked and postorder is recorded.

Therefore, with the **same adjacency order**, frame DFS yields the exact same **preorder, postorder, and parent** as recursion.

### 6.3. Short Execution Trace

With `graph[0]=[1,2]`:

```text
push Frame(0,0) -> preorder 0
Frame 0 inspects 1, nextNeighbor becomes 1
push Frame(1,0) -> preorder 1

While Frame 1 is active,
Frame 0 DOES NOT inspect 2.

Only after Frame 1's branch finishes
does Frame 0 inspect neighbor 2.
```

This is the core difference from popping 0 and **pushing all neighbors immediately**.

### 6.4. When Are Frames Needed?

If you need:

- Exact finish order.
- DFS `tin/tout` arrays.
- A DFS tree structure matching recursion.
- Detection of edges to an **active** ancestor.
- Topological sorting based on postorder.
- Converting a deep recursive algorithm to iterative without changing semantics.

then a frame stack is the clear choice. If you only need to visit every vertex once and emit one value per vertex, a mark-on-push vertex stack can be simpler.

---

## 7. Java 17+: Three Runnable Implementations

Save the program as **`DfsRecursiveAndStackDemo.java`**. The program performs:

- **Recursive** DFS on the entire graph.
- **Mark-on-push vertex-stack** DFS; prints pop order.
- **Frame-stack** DFS, exactly simulating recursion.
- Directed cycle detection via **three colors WHITE/GRAY/BLACK**.
- Tests on a cyclic directed graph, a DAG, and an empty graph.
- Leaves adjacency list data unmodified.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.List;
import java.util.Objects;

public class DfsRecursiveAndStackDemo {

    public record DfsResult(
            List<Integer> roots,
            List<Integer> preorder,
            List<Integer> postorder,
            int[] parent) {
    }

    public record StackResult(
            List<Integer> roots,
            List<Integer> popOrder,
            int[] parent) {
    }

    private static final class Frame {
        final int vertex;
        int nextNeighbor;

        Frame(int vertex) {
            this.vertex = vertex;
            this.nextNeighbor = 0;
        }
    }

    private static void validate(int[][] graph) {
        Objects.requireNonNull(graph, "graph");

        int n = graph.length;
        for (int v = 0; v < n; v++) {
            if (graph[v] == null) {
                throw new IllegalArgumentException(
                        "null adjacency list at " + v);
            }

            for (int u : graph[v]) {
                if (u < 0 || u >= n) {
                    throw new IllegalArgumentException(
                            "invalid neighbor " + u + " of " + v);
                }
            }
        }
    }

    private static void recursiveVisit(
            int[][] graph,
            int v,
            boolean[] visited,
            int[] parent,
            List<Integer> preorder,
            List<Integer> postorder) {

        visited[v] = true;
        preorder.add(v);

        for (int u : graph[v]) {
            if (!visited[u]) {
                parent[u] = v;
                recursiveVisit(graph, u, visited, parent,
                        preorder, postorder);
            }
        }

        postorder.add(v);
    }

    public static DfsResult recursiveForest(int[][] graph) {
        validate(graph);
        int n = graph.length;

        boolean[] visited = new boolean[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        List<Integer> roots = new ArrayList<>();
        List<Integer> preorder = new ArrayList<>();
        List<Integer> postorder = new ArrayList<>();

        for (int root = 0; root < n; root++) {
            if (!visited[root]) {
                roots.add(root);
                recursiveVisit(graph, root, visited, parent,
                        preorder, postorder);
            }
        }

        return new DfsResult(roots, preorder, postorder, parent);
    }

    // Vertex-only stack, mark when pushing, print when popping.
    public static StackResult vertexStackForest(int[][] graph) {
        validate(graph);
        int n = graph.length;

        boolean[] visited = new boolean[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        List<Integer> roots = new ArrayList<>();
        List<Integer> popOrder = new ArrayList<>();
        Deque<Integer> stack = new ArrayDeque<>();

        for (int root = 0; root < n; root++) {
            if (visited[root]) {
                continue;
            }

            roots.add(root);
            visited[root] = true;
            stack.push(root);

            while (!stack.isEmpty()) {
                int v = stack.pop();
                popOrder.add(v);

                // Reverse the push order, not necessarily
                // the same traversal as recursive DFS.
                for (int i = graph[v].length - 1; i >= 0; i--) {
                    int u = graph[v][i];

                    if (!visited[u]) {
                        visited[u] = true;
                        parent[u] = v;
                        stack.push(u);
                    }
                }
            }
        }

        return new StackResult(roots, popOrder, parent);
    }

    // Exact simulation of recursive enter/exit events.
    public static DfsResult frameStackForest(int[][] graph) {
        validate(graph);
        int n = graph.length;

        boolean[] visited = new boolean[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        List<Integer> roots = new ArrayList<>();
        List<Integer> preorder = new ArrayList<>();
        List<Integer> postorder = new ArrayList<>();
        Deque<Frame> stack = new ArrayDeque<>();

        for (int root = 0; root < n; root++) {
            if (visited[root]) {
                continue;
            }

            roots.add(root);
            visited[root] = true;
            preorder.add(root);
            stack.push(new Frame(root));

            while (!stack.isEmpty()) {
                Frame top = stack.peek();
                int v = top.vertex;

                if (top.nextNeighbor == graph[v].length) {
                    postorder.add(v);
                    stack.pop();
                    continue;
                }

                int u = graph[v][top.nextNeighbor];
                top.nextNeighbor++;

                if (!visited[u]) {
                    visited[u] = true;
                    parent[u] = v;
                    preorder.add(u);
                    stack.push(new Frame(u));
                }
            }
        }

        return new DfsResult(roots, preorder, postorder, parent);
    }

    // 0=WHITE, 1=GRAY (active), 2=BLACK (finished).
    private static boolean cycleVisit(
            int[][] graph, int v, int[] color) {

        color[v] = 1;

        for (int u : graph[v]) {
            if (color[u] == 1) {
                return true;
            }

            if (color[u] == 0 && cycleVisit(graph, u, color)) {
                return true;
            }
        }

        color[v] = 2;
        return false;
    }

    public static boolean hasDirectedCycle(int[][] graph) {
        validate(graph);

        int[] color = new int[graph.length];

        for (int v = 0; v < graph.length; v++) {
            if (color[v] == 0 && cycleVisit(graph, v, color)) {
                return true;
            }
        }

        return false;
    }

    public static void main(String[] args) {
        int[][] graph = {
                {1, 2},
                {2, 3},
                {4},
                {4},
                {1},
                {6},
                {}
        };

        DfsResult recursive = recursiveForest(graph);
        StackResult vertices = vertexStackForest(graph);
        DfsResult frames = frameStackForest(graph);

        System.out.println(
                "Recursive roots: " + recursive.roots());
        System.out.println(
                "Recursive preorder: " + recursive.preorder());
        System.out.println(
                "Recursive postorder: " + recursive.postorder());
        System.out.println(
                "Recursive parents: "
                        + Arrays.toString(recursive.parent()));

        System.out.println(
                "Vertex stack roots: " + vertices.roots());
        System.out.println(
                "Vertex stack pop order: " + vertices.popOrder());
        System.out.println(
                "Vertex stack parents: "
                        + Arrays.toString(vertices.parent()));

        System.out.println(
                "Frame stack preorder: " + frames.preorder());
        System.out.println(
                "Frame stack postorder: " + frames.postorder());
        System.out.println(
                "Frame stack parents: "
                        + Arrays.toString(frames.parent()));

        boolean matches =
                recursive.preorder().equals(frames.preorder())
                && recursive.postorder().equals(frames.postorder())
                && Arrays.equals(
                        recursive.parent(), frames.parent());

        System.out.println(
                "Frame matches recursive: " + matches);
        System.out.println(
                "Directed cycle exists: "
                        + hasDirectedCycle(graph));

        int[][] dag = {
                {1, 2},
                {3},
                {3},
                {}
        };

        System.out.println(
                "DAG cycle exists: " + hasDirectedCycle(dag));
        System.out.println(
                "Empty graph roots: "
                        + recursiveForest(new int[0][]).roots());
    }
}
```

Compile/run on **JDK 17 or newer**:

```bash
javac DfsRecursiveAndStackDemo.java
java DfsRecursiveAndStackDemo
```

**Exact stdout output** with the adjacency lists in the program:

```text
Recursive roots: [0, 5]
Recursive preorder: [0, 1, 2, 4, 3, 5, 6]
Recursive postorder: [4, 2, 3, 1, 0, 6, 5]
Recursive parents: [-1, 0, 1, 1, 2, -1, 5]
Vertex stack roots: [0, 5]
Vertex stack pop order: [0, 1, 3, 4, 2, 5, 6]
Vertex stack parents: [-1, 0, 0, 1, 3, -1, 5]
Frame stack preorder: [0, 1, 2, 4, 3, 5, 6]
Frame stack postorder: [4, 2, 3, 1, 0, 6, 5]
Frame stack parents: [-1, 0, 1, 1, 2, -1, 5]
Frame matches recursive: true
Directed cycle exists: true
DAG cycle exists: false
Empty graph roots: []
```

### 7.1. Detailed Explanation of Output

**Recursive:** 0→1→2→4, checks `4→1` is already visited, returns to 2 and 1, continues to neighbor 3; finally inspects 0's neighbor 2 (already visited). After root 0's tree, the outer loop starts 5 and discovers 6. Hence `roots=[0,5]`.

**Vertex stack:** pops 0, pushes 2 and 1 and marks both. When popping 1, 2 is already visited, so the next branch goes through 3 then 4; 2 is popped later. Parents also differ because 2 was discovered from 0 instead of 1.

**Frame stack:** after pushing `Frame(1)`, `Frame(0)` has not yet processed neighbor 2. `Frame(1)` goes deep into 2 and 4 before returning to 1 to check 3. Hence preorder, postorder, and parents match the recursive version identically.

**Cycles:** along path `1→2→4`, edge `4→1` points to a GRAY vertex so the cycle detector returns true. In the reference DAG there is no edge to a GRAY vertex, so it returns false.

### 7.2. Why Does the Code Need `validate`?

With `int[][]`, an adjacency list could be `null` or contain an index u outside `[0,n)`. Then `visited[u]` would read out of bounds or throw an exception. `validate` catches this upfront; self-loops and duplicate edges remain allowed and do not break traversal.

For an undirected graph, both `u→v` and `v→u` must be added to the adjacency array; the program does not infer that input is symmetric.

### 7.3. Note on `record` and Immutability

`DfsResult` and `StackResult` are Java 17 records. They bundle results but **do not automatically deep-copy** `List` or `int[]`. In the example, each call allocates its own arrays/lists and does not mutate them afterward, so results stay accurate. If building a public library that must return immutable data, use `List.copyOf` and copy arrays at the API boundary.

### 7.4. Practical Limitations of the Example

All three traversal methods and the cycle detector in the example store the adjacency list in RAM. `recursiveForest` and `hasDirectedCycle` use recursion and thus still risk `StackOverflowError` on very deep graphs. `frameStackForest` avoids recursion for traversal, yet still uses the heap to hold frames.

There is no fixed theoretical limit on `n` in the `O(V+E)` algorithm; in practice it depends on available memory for adjacency lists, `visited`, `parent`, output, and the stack.

---

## 8. Proof of Correctness

### 8.1. Every Vertex Discovered from a Source Is Reachable

By induction on marking order:

- Source s reaches itself via a 0-length path.
- Every vertex u other than s is only discovered from an already-discovered vertex v via an **actual edge `v→u`**. If s reaches v, appending `v→u` forms a path from s to u.

Thus every vertex discovered in a pass from s truly **has a path from s**.

### 8.2. Every Reachable Vertex Is Discovered

Suppose vertex t is reachable from s yet unvisited after the algorithm terminates. Along a path from s to t, take the first edge `v→u` where v is visited and u is unvisited.

When processing v, the algorithm must inspect every edge in `graph[v]`. Upon seeing unvisited u, it pushes/calls `DFS(u)`. Contradiction.

Hence every vertex reachable from s is discovered. If the outer loop restarts at remaining unvisited roots, **all vertices in the whole graph** are marked.

### 8.3. Why No Infinite Looping on Cycles?

- Recursive: marks right before scanning neighbors, never re-calls a visited vertex.
- Vertex stack mark-on-push: each vertex is pushed at most once.
- Frame stack: each vertex gets at most one frame; the frame's neighbor pointer advances step by step and eventually the frame pops.

With finitely many vertices and edges, the algorithms always terminate.

### 8.4. Correctness of the Parent Tree

Each non-root vertex receives its parent at **first discovery** along an actual edge. The parent was discovered before the child, so parent chains cannot form cycles and eventually lead back to a root. Because each vertex is first-marked once, it has a unique parent.

Different DFS approaches may choose different tree edges. **Correctness of the discovery forest** does not mean every variant must produce the same `parent` array.

### 8.5. Equivalence Between Recursion and Frame Stack

View each recursive call as a frame `(v,nextNeighbor)`:

- Calling `DFS(v)` ↔ pushing `Frame(v,0)`, marking visited, and recording preorder.
- Checking the next edge ↔ reading `graph[v][nextNeighbor]` and incrementing `nextNeighbor`.
- Calling `DFS(u)` ↔ pushing frame u while frame v waits below.
- Returning ↔ recording postorder and popping frame v.

Because each action has a one-to-one correspondence and updates `visited/parent` identically, the frame version **faithfully simulates** recursion's entry/exit order.

---

## 9. `O(V+E)` Time and Space

Assuming an adjacency list, operations on `visited`, `push/pop`, and appending to output lists take amortized `O(1)` time.

- Each vertex is **discovered/expanded** at most once: `O(V)` total.
- When expanding vertex v, we scan `graph[v]` completely once.
- Total adjacency entries in a directed graph is E; in an undirected graph stored bidirectionally it is `2E`.

Thus:

\[
\boxed{T(V,E)=O(V+E)}.
\]

| Implementation | Max Stack | `visited` and `parent` | General Auxiliary Space |
| --- | --- | --- | --- |
| Recursive DFS | `O(V)` call frames | `O(V)` | `O(V)` |
| Vertex stack mark-on-push | `O(V)` items | `O(V)` | `O(V)` |
| Vertex stack mark-on-pop | Up to `O(V+E)` pending items | `O(V)` | `O(V+E)` |
| Frame stack | `O(V)` frames | `O(V)` | `O(V)` |

`preorder/postorder/roots` results contain at most V vertices, `O(V)` per list. Space for the adjacency-list graph representation is `O(V+E)` and is counted **separately** when discussing algorithm auxiliary space.

### 9.1. Why Is the Adjacency List Important?

If using a **`V×V` adjacency matrix** and expanding v scans all V columns for neighbors, total traversal time is typically `O(V²)`, even for sparse graphs.

When learning DFS complexity, do not just memorize `O(V+E)`; state the **graph representation assumption**.

### 9.2. Recursion and Explicit Stack Differ in Runtime Limits

Both can use `O(V)` space, yet the recursive version can hit the **thread call stack** limit before heap memory runs out. An explicit stack reduces DFS `StackOverflowError` risk, though it does not guarantee enough heap for massive graphs.

---

## 10. Three-Color Directed Cycle Detection

Directed graph traversal sometimes needs to know whether an edge leads back to a vertex **currently active** on the same DFS branch. Boolean `visited` cannot distinguish "discovered but not finished" from "discovered and finished."

Use three states:

| Color | Meaning |
| --- | --- |
| WHITE (0) | Undiscovered |
| GRAY (1) | Discovered, not finished, currently on active DFS path |
| BLACK (2) | Finished all neighbors |

Pseudocode:

```text
dfsCycle(v):
    color[v] = GRAY

    for u in graph[v]:
        if color[u] == GRAY:
            return true
        if color[u] == WHITE and dfsCycle(u):
            return true

    color[v] = BLACK
    return false
```

An edge `v→u` to **GRAY** creates a cycle: u is an active ancestor of v, so there is a tree path `u⇢v`; adding edge `v→u` closes the loop.

### 10.1. An Edge to BLACK Does Not Necessarily Form a Cycle

Consider a DAG:

```text
0: [1,2]
1: [3]
2: [3]
3: []
```

After `0→1→3` finishes, vertex 3 is BLACK. When traversing branch 2 and checking `2→3`, this edge to BLACK **does not form a cycle**.

Hence `if (visited[u]) cycle=true` is **wrong** on directed graphs. Only an edge to a vertex still GRAY is a DFS back edge indicating a cycle.

### 10.2. Non-Recursive Cycle Detection

You can use the frame stack from Section 6 and maintain colors:

- Push new frame → mark vertex GRAY.
- From the active frame, seeing a GRAY neighbor → cycle found.
- Seeing WHITE → create child frame.
- When popping a frame after inspecting all neighbors → change to BLACK.

A simple mark-on-push vertex stack **does not distinguish** discovered from finished, so never treat all `visited` as GRAY.

### 10.3. Undirected Graphs Are Different

In a **simple undirected graph**, DFS can detect a cycle when encountering a visited neighbor that **differs from `parent[v]`**. The edge to `parent` is merely the reverse direction of the traversed tree edge.

In a **multigraph with parallel edges**, two edges connecting u and v can form a two-edge cycle; skipping **all** edges to the parent misses it. To be exact, store **edge IDs** and skip only the exact edge used to enter v. A self-loop is also a cycle under standard conventions.

Do not apply the undirected parent-skip rule directly to directed cycle detection.

---

## 11. Using DFS to Reconstruct a Path

If a path from s to t is needed, run DFS **starting at s** and store `parent` when discovering new vertices.

If t is unvisited, no directed path from s exists. If t is visited, trace backward:

```text
path = []
current = t

while current != -1:
    path.add(current)
    if current == s:
        break
    current = parent[current]

if current != s:
    return "no path from s to t"

reverse(path)
return path
```

Every `parent[u]→u` edge is real, so the reversed sequence is a valid path.

**Forest pitfall:** if using the output of a **full-graph traversal**, t might be visited because it belongs to a tree rooted at something other than s. `visited[t]==true` alone does not prove t is reachable from s. You must check that the parent chain leads back to s or run a separate DFS from s.

### 11.1. DFS Does Not Give Shortest Paths

On unweighted graphs, DFS parents may follow a longer path than optimal. If the goal is **minimum edges**, use BFS. If the graph has non-negative weights and minimum total weight is required, consider Dijkstra; that is a different problem from plain reachability traversal.

---

## 12. Postorder and Topological Order of a DAG

On a **Directed Acyclic Graph (DAG)**, taking the **reverse of postorder** from standard DFS yields a valid topological order.

Given the DAG:

```text
0: [1,2]
1: [3]
2: [3]
3: []
```

Traversing in listed order:

```text
Preorder:  [0,1,3,2]
Postorder: [3,1,2,0]
Reversed postorder: [0,2,1,3]
```

The order `[0,2,1,3]` is valid because for every edge `u→v`, u appears **before** v.

### 12.1. Why Is Reversed Postorder Valid?

In standard DFS on a DAG, when inspecting edge `u→v`:
- If v is WHITE, v's branch finishes before u finishes.
- If v is BLACK, v already finished before u.
- v cannot be GRAY, because an edge to GRAY would create a cycle.

Thus u's finish time is always **after** v's. Reversing finish order places u before v.

**Do not use this method when the graph has cycles**: no topological order exists. Nor should you "reverse `popOrder` of a mark-on-push vertex stack" in place of standard postorder, because that processing schedule does not carry finish-time semantics.

---

## 13. Entry/Exit Times and Ancestor Relations

Some DFS algorithms store:

- `tin[v]`: discovery time of v.
- `tout[v]`: finish time of v.

Example:

```text
timer = 0
DFS(v):
    visited[v] = true
    tin[v] = ++timer

    for u in graph[v]:
        if !visited[u]:
            parent[u] = v
            DFS(u)

    tout[v] = ++timer
```

With standard recursion, u is a **strict ancestor** of v in the DFS tree if and only if:

\[
tin[u]<tin[v]<tout[v]<tout[u].
\]

For non-strict ancestors (allowing u=v), adjust the inequalities accordingly.

A frame stack reproduces exact **push frame = enter** and **pop frame = exit** timings, preserving this property. A mark-on-push vertex stack does not reproduce active frames since it may push multiple neighbors before processing the first branch.

### 13.1. Edge Classification in Directed DFS

With full three-color state and a standard DFS tree:

- **Tree edge:** edge used to discover a WHITE vertex for the first time.
- **Back edge:** edge to a GRAY active ancestor.
- **Forward edge:** non-tree edge to an already-finished descendant.
- **Cross edge:** edge to an already-finished vertex without the ancestor–descendant relation above.

Do not classify these edges using a `popOrder` generated by a simple vertex stack without proving equivalence to **standard DFS entry/exit timings**.

---

## 14. Edge Cases

| Case | Result or Note |
| --- | --- |
| Empty graph | **Forest** traversal returns empty lists; single-source traversal must reject source |
| One vertex, no edges | Preorder and postorder are both `[0]` |
| Self-loop `0→0` | Visited once; `directed cycle=true` |
| Two same-direction edges `0→1` | Does not discover 1 twice |
| Edges into a vertex from multiple sources | Parent depends on marking policy / traversal schedule |
| Disconnected graph | Needs root loop to visit all vertices |
| Directed graph `1→0` | From 0, 1 is not necessarily reachable |
| Vertex has neighbor outside `[0,n)` | Report invalid input |
| Null adjacency row | Report invalid input |
| Very long deep path | Recursive version risks `StackOverflowError` |
| Changing neighbor order | Preorder, parent, and postorder can change |
| Undirected multigraph | Cycle detection needs per-edge identification |

With `int[][]`, self-loops and repeated neighbors may appear. All three traversal versions avoid infinite loops by marking at the proper time; edge-classification or cycle algorithms may need detailed multigraph policies.

---

## 15. Testing Correctness

### 15.1. Forest Properties

For a valid graph with V vertices, a **full-graph** traversal result must satisfy:

1. Exactly V elements in `preorder` or `popOrder`.
2. Every vertex ID from 0 to V−1 appears **exactly once**.
3. Every root has `parent[root]=-1`.
4. Every non-root vertex has a valid parent, and an actual edge `parent[v]→v` exists.
5. Parent chains lead back to a root without cycles.
6. For recursion and frame stack, `postorder` also contains V vertices, once each.
7. With the same neighbor order, recursion and frames must have **identical roots, preorder, postorder, and parent**.

### 15.2. Cross-Checking Tests

For small n (0 to 10), generate many random directed graphs, potentially with self-loops, multi-edges to the same target, empty graphs, and converging edges:

1. Run `recursiveForest`.
2. Run `frameStackForest`.
3. Compare all `roots/preorder/postorder` lists and parent arrays for exact equality.
4. Run `vertexStackForest`; check vertex coverage and valid parent edges, **without demanding recursive order**.
5. Cross-check directed cycle detection against an independent algorithm such as **Kahn's algorithm** (repeatedly removing indegree-0 vertices): Kahn cannot remove all vertices if a cycle exists.

These tests catch bugs in incrementing `nextNeighbor` or updating `visited` before/after push.

### 15.3. Testing Output Order

Do not hard-code a preorder for a graph unless **adjacency list order is fixed**. If a program processes neighbors in input order, permuting edges in the input produces a different yet still valid preorder.

In the lesson's Java program, adjacency lists have fixed order matching the declared arrays, so the shown stdout is **deterministic**.

---

## 16. Common Pitfalls

1. Forgetting `visited[]` or marking too late, letting cycles recurse infinitely.
2. Not starting DFS from unvisited vertices when the goal is **full-graph** traversal.
3. Using a mark-on-push vertex stack and expecting preorder/parents to match recursion on all graphs.
4. Forgetting to **reverse push order** when wanting the first neighbor of a node popped first.
5. Thinking reversing push order suffices to mimic recursion, overlooking vertices marked before the first branch runs.
6. Calling `popOrder` "discovery order at visited time" even though marking happened at push.
7. Mark-on-pop without checking `visited` after popping, expanding a vertex multiple times.
8. Assigning `parent` when pushing duplicates in mark-on-pop without a policy for which copy takes effect.
9. Frame stack not storing `nextNeighbor`, forcing parent frames to rescan from index 0 on every return.
10. Incrementing `nextNeighbor` at the wrong place, skipping or repeating neighbors.
11. Recording postorder **when a frame finishes**, not just upon popping a vertex in a simple stack.
12. Using boolean `visited` to detect directed cycles, confusing BLACK with GRAY.
13. Applying the undirected "neighbor != parent" rule to directed graphs.
14. Forgetting that undirected multigraphs need **edge IDs** to detect cycles accurately.
15. Returning a parent path as the **shortest** path when DFS gives no such guarantee.
16. Treating forest `visited` as proof of reachability from an arbitrary source s.
17. Forgetting to reject out-of-range neighbors or null adjacency rows.
18. Using recursion on extremely long chains without considering call stack limits.
19. Assuming an explicit stack cannot run out of memory, though it still takes `O(V)` or more.
20. Calling reversed `popOrder` a topological order without standard postorder and DAG guarantees.
21. Confusing the number of DFS trees in a directed graph with the number of SCCs or weak components.
22. Stating `O(V+E)` while forgetting that scanning rows of an adjacency matrix typically takes `O(V²)`.

---

## 17. Self-Check Exercises

**Exercise 1 — Recursion Trace.** On the graph from Section 1, manually compute `roots`, `preorder`, `postorder`, and `parent` of recursive DFS when scanning roots ascending.

**Exercise 2 — Vertex Stack.** From the same graph, use a LIFO mark-on-push stack pushing neighbors in reverse order. What is the full-graph pop order? Why does it differ from recursion?

**Exercise 3 — Frames.** To accurately simulate `DFS(v)`, what must be stored in a frame? When must `postorder` be recorded?

**Exercise 4 — Cycles.** Given edges `1→2,2→4,4→1`, which vertex is GRAY when inspecting edge `4→1`? Why does this prove a cycle?

**Exercise 5 — DAG.** Given `0→1,0→2,1→3,2→3`, compute recursive postorder and reverse it to obtain a topological order.

**Exercise 6 — DFS Forest.** For an undirected graph with `0–1,1–2,3–4` and isolated vertex 5, how many DFS trees are there? If the edges are directed, does that conclusion still hold automatically?

**Exercise 7 — Complexity.** Prove that adjacency-list DFS runs in `O(V+E)` time. What happens if we switch to an adjacency matrix and scan every column for each vertex?

**Exercise 8 — Parent.** Given `parent=[-1,0,1,1,2,-1,5]`, reconstruct the tree path from 0 to 4. Can this forest tell us whether 0 reaches 6?

**Exercise 9 — Stack Overflow.** On a graph containing a 200,000-vertex path, would you choose recursion or a frame stack if standard postorder is needed? Why?

**Exercise 10 — Mark-on-Pop.** Why can a vertex be pushed multiple times? How do you ensure each vertex is expanded only once?

**Exercise 11 — Parallel Edges.** In an undirected graph with two distinct edges connecting the same u and v, why can checking `neighbor != parent` miss a two-edge cycle?

**Exercise 12 — Directed Cycle.** If an edge points to a BLACK vertex, can you conclude there is a cycle? Give an example.

**Exercise 13 — Path Tracing.** A DFS from source s produced `parent` for vertex t. What conditions must be checked before claiming a path `s→t` was found?

**Exercise 14 — DFS Frame.** After reading neighbor u at `graph[v][nextNeighbor]`, why must frame v's pointer be incremented **before pushing frame u**?

**Exercise 15 — Boundary.** A 0-vertex graph is passed to a forest traversal function. What should it return? If asked to traverse from `s=0`, how should it be handled?

### Suggested Answers

1. Roots `[0,5]`; preorder `[0,1,2,4,3,5,6]`; postorder `[4,2,3,1,0,6,5]`; parent `[-1,0,1,1,2,-1,5]`.
2. Pop order `[0,1,3,4,2,5,6]`. Vertex 2 was marked when pushed from 0, preventing 1 from descending into 2 as in recursion.
3. Store `vertex` and `nextNeighbor`. Record `postorder` and pop only after all neighbors of that frame have been checked.
4. Vertex 1 is GRAY, on the active call path `1→2→4`; edge `4→1` closes a cycle.
5. Postorder `[3,1,2,0]`, reversed `[0,2,1,3]` is a valid topological order.
6. Three trees: `{0,1,2}`, `{3,4}`, `{5}`. For directed graphs, the number of DFS trees depends on root ordering and does not by default equal weak components or SCCs.
7. Each vertex is expanded once and each adjacency entry is checked once → `O(V+E)`. With a matrix scanning all V columns, `O(V²)`.
8. Trace backward 4→2→1→0, reverse to `0→1→2→4`. You cannot conclude 0 reaches 6 from 6 being visited because 6 lies in the tree rooted at 5.
9. Choose a frame stack to avoid deep call stacks while preserving exact recursive postorder and parents.
10. Before the first pop, multiple edges may push the same unvisited vertex. After popping, check and mark; any later copies are skipped.
11. When meeting the second edge to `parent`, comparing by vertex ID still matches `parent` and skips it even though it is a different edge; edge IDs are required.
12. No. In DAG `0→1→3` and `0→2→3`, traversing via 2 sees edge `2→3` pointing to BLACK without forming a cycle.
13. You must use `parent/visited` from a DFS starting at **the exact source s**, or verify that t's parent chain leads back to s; every parent–child edge must exist.
14. Because after the child finishes, frame v must resume at the **next neighbor**, not re-process u or push the child again.
15. Forest returns empty lists/arrays. Traversal from source 0 must be rejected because 0 is not in the vertex set.

---

## Key Takeaways

DFS runs in `O(V+E)` time on adjacency lists and uses `O(V)` auxiliary space for the recursive, **mark-on-push** vertex stack, and frame stack versions. **Recursion** is concise and expresses the descend-and-backtrack flow directly, yet risks `StackOverflowError` on very long paths. **Vertex-only stacks** are a convenient iterative option for reachability; when marking on push, even **reversing push order** does not guarantee matching recursive preorder/parents. **Frame stacks** store `(vertex,nextNeighbor)` and pop only after finishing all neighbors, faithfully reproducing recursive **preorder, postorder, parents, and enter/exit timings**. Always distinguish **single-source** traversal from a **full-graph forest**, directed versus undirected graphs, and the problem's true objective: visiting all vertices, path tracing, cycle detection, or postorder processing.
