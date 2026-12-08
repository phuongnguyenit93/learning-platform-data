# Detecting When No Topological Ordering Exists

## 1. What Is a Topological Ordering and When Does the Problem Have No Solution?

Given a **directed** graph G=(V,E), a **topological ordering** is a permutation of **all vertices** such that for **every directed edge u→v**, vertex u appears **before** vertex v in that permutation.

An edge u→v can be read as a **precedence constraint**: u must be completed before v can be executed. A vertex may have multiple prerequisites; all of them must be placed before that vertex.

Task example:

~~~text
A -> C
B -> C
C -> D

Valid order: A, B, C, D
Valid order: B, A, C, D
Invalid order: A, C, B, D
~~~

In the example above, A and B do not have a fixed relative order with each other. However, C must come after **both A and B**, and D must come after C.

**Core question of this lesson:** when does **no** permutation satisfy all edges? The fundamental answer is:

> A directed graph has a topological ordering **if and only if** it **contains no directed cycle**. A directed graph with no cycles is called a **DAG** (Directed Acyclic Graph).

Unsortable example:

~~~text
A -> B
B -> C
C -> A
~~~

If A must precede B, B must precede C, and C must precede A, no linear arrangement can satisfy all constraints simultaneously. Any rearrangement violates at least one edge.

Applications: course schedules with prerequisites, job scheduling, library dependencies, build systems, workflows, execution ordering for data pipelines, and various dependency checks. When a cycle appears, the real-world issue is often **conflicting dependency data** rather than a buggy sorting algorithm.

**Scope:** this lesson covers **directed graphs**. Undirected graphs do not have a topological ordering under this definition unless edges are oriented into precedence constraints. Two vertices joined by an undirected edge do not specify which must come first.

## 2. Foundational Theorem: Topological Ordering Exists If and Only If DAG

### Direction 1: A Cycle Makes a Topological Ordering Impossible

Suppose there is a cycle:

~~~text
v0 -> v1 -> v2 -> ... -> vk -> v0
~~~

In any valid topological ordering, we must have:

~~~text
position(v0) < position(v1)
position(v1) < position(v2)
...
position(vk) < position(v0)
~~~

By transitivity, these inequalities imply `position(v0) < position(v0)`, which is absurd. Therefore, **having even a single directed cycle in any component** makes it impossible to topologically sort all vertices.

A **self-loop** u→u is also a single-edge cycle. It requires `position(u)<position(u)`, immediately leaving the problem with no solution.

### Direction 2: No Cycle Means a Topological Ordering Can Always Be Built

Any finite, non-empty DAG always has at least one vertex with **indegree equal to 0**: a vertex with no incoming edges from any vertex in the DAG.

Reason: if every vertex had at least one incoming edge, pick a vertex and repeatedly step backward along an incoming edge. Because the graph has finitely many vertices, a vertex would eventually repeat, forming a directed cycle and contradicting the DAG property.

Therefore we can:

1. Pick a vertex with indegree=0 and place it at the front of the ordering.
2. Remove that vertex along with its outgoing edges.
3. Repeat on the remaining graph.

Removing vertices and edges cannot create new cycles, so the remainder stays a DAG; while vertices remain, another indegree-0 vertex exists. This process eventually extracts **every vertex** and yields a topological ordering.

This is the foundation of **Kahn's algorithm**, and simultaneously proves that an acyclic directed graph always admits a topological ordering.

**Conclusion:** detecting "no topological ordering exists" is equivalent to **detecting a directed cycle**, though there are multiple ways to perform it: Kahn reveals impossibility via the processed vertex count, whereas three-color DFS can produce a concrete cycle as a witness.

## 3. Kahn's Algorithm: Checking Topological Order via Indegree and Queue

**Indegree[v]** is the number of directed edges pointing **into** v from vertices currently remaining in the graph. If there are **two parallel edges** u→v, both contribute one unit to `indegree[v]`; it must be decremented twice when u is processed.

Kahn's algorithm:

~~~text
topologicalSort(n, edges):
    indegree[v] = 0 for every vertex v

    for each edge (u, v):
        indegree[v]++

    queue = FIFO
    for v from 0 to n-1:
        if indegree[v] == 0:
            queue.addLast(v)

    order = []

    while queue is not empty:
        u = queue.removeFirst()
        order.add(u)

        for v in outgoingNeighbors[u]:
            indegree[v]--
            if indegree[v] == 0:
                queue.addLast(v)

    if order.size() == n:
        return "EXISTS", order
    else:
        return "NO TOPOLOGICAL ORDER", order as partial result
~~~

Practical implementations typically use an **adjacency list** to access outgoing edges from u.

### Why Track Indegree Instead of Outdegree?

A topological ordering requires all **predecessors** of v to be output before v. When `indegree[v]` in the remaining graph reaches 0, no unprocessed task still needs to run before v; hence v can safely proceed.

`outdegree=0` characterizes a vertex with nothing depending on it afterward, which suits building an ordering from back to front with a different algorithm. **Standard Kahn** takes vertices with `indegree=0` and appends them **from front to back**.

### Why Decrement Indegree When Dequeuing a Vertex?

Once u is placed in the ordering, the constraint u→v is considered satisfied, so that edge is logically removed from the remaining problem. Each edge u→v corresponds to one decrement of `indegree[v]`. When all incoming edges to v from unprocessed vertices have vanished, `indegree[v]` becomes 0 and v is enqueued.

Because a vertex is enqueued only at the exact moment its indegree transitions from positive to 0, each vertex is enqueued at most once when initialization and updates are consistent.

### Failure Detection Condition

**If the queue becomes empty before `order` reaches `n` vertices**, unprocessed vertices still remain, yet none of them has indegree 0. By the theorem above, the remaining subgraph contains a directed cycle. Therefore, no topological ordering exists for the entire original graph.

The right check is **`order.size()==n`**, not merely "some vertex was dequeued" or "the queue is now empty." The queue is always empty at termination, even on success; the outcome is decided by the **number of vertices extracted**.

## 4. Tracing Kahn on a Multi-Source DAG

Given a 7-vertex directed graph 0..6 with edges:

~~~text
0 -> 1
0 -> 2
1 -> 3
2 -> 3
3 -> 4
5 -> 6
~~~

Both vertices 0 and 5 have indegree=0; vertex 6 is unrelated to the 0→...→4 chain other than the edge from 5. Adjacency lists in edge-insertion order:

~~~text
0: [1,2]
1: [3]
2: [3]
3: [4]
4: []
5: [6]
6: []
~~~

Initial indegrees:

~~~text
vertex:   0 1 2 3 4 5 6
indegree: 0 1 1 2 1 0 1
queue:    [0,5]
~~~

Trace:

| Step | Dequeued u | Indegree updates | Queue after step | Order |
| --- | --- | --- | --- | --- |
| 1 | 0 | 1:1→0, 2:1→0 | [5,1,2] | [0] |
| 2 | 5 | 6:1→0 | [1,2,6] | [0,5] |
| 3 | 1 | 3:2→1 | [2,6] | [0,5,1] |
| 4 | 2 | 3:1→0 | [6,3] | [0,5,1,2] |
| 5 | 6 | No outgoing edges | [3] | [0,5,1,2,6] |
| 6 | 3 | 4:1→0 | [4] | [0,5,1,2,6,3] |
| 7 | 4 | No outgoing edges | [] | [0,5,1,2,6,3,4] |

7 out of 7 vertices were extracted, so **a topological ordering exists**. One valid result is:

~~~text
[0, 5, 1, 2, 6, 3, 4]
~~~

Check every edge:

- 0 precedes 1 and 2.
- Both 1 and 2 precede 3.
- 3 precedes 4.
- 5 precedes 6.

All are satisfied. Many other valid orderings exist, such as swapping 0 and 5, or changing how indegree-0 vertices are prioritized. **Lacking a unique topological ordering** does not mean "no topological ordering exists"; as long as one valid permutation exists, the answer is **yes**.

### Queue Behavior and Determinism

If indegree-0 vertices are seeded into the FIFO in ascending ID order and neighbors are traversed in list order, Kahn's algorithm returns a **deterministic ordering for that input representation**.

If the FIFO is replaced by a priority queue selecting the smallest ID, we obtain the **lexicographically smallest topological ordering** when IDs represent desired priority, at an extra logarithmic cost. Both are valid for existence testing. There is no need for a priority queue when only existence is queried.

## 5. Kahn Terminates Early When a Directed Cycle Exists

Consider a 5-vertex directed graph:

~~~text
0 -> 1
1 -> 2
2 -> 1
2 -> 3
3 -> 4
~~~

Here `1→2→1` is a two-edge cycle. The path `2→3→4` is a "tail" branching out from the cycle.

Initial indegrees:

~~~text
vertex:   0 1 2 3 4
indegree: 0 2 1 1 1
queue:    [0]
~~~

Kahn dequeues vertex 0 and removes edge 0→1. At that point:

~~~text
processed order = [0]

remaining indegree:
1: 1      (edge 2 -> 1)
2: 1      (edge 1 -> 2)
3: 1      (edge 2 -> 3)
4: 1      (edge 3 -> 4)

queue = []
~~~

No vertex has indegree=0 anymore. Kahn stops with **1/5 vertices processed**, concluding **no topological ordering exists** for the whole graph.

To prove this with a concrete witness, it suffices to point out:

~~~text
1 -> 2 -> 1
~~~

This cycle creates the contradiction "1 must precede 2" and "2 must precede 1." There is no need to trace every path in the graph.

### Why Does a Single Cycle Suffice?

A topological ordering must satisfy **every** edge across the entire graph. A cycle in any component creates an unsatisfiable constraint, so even if the rest of the graph is completely a DAG, **the graph as a whole has no topological ordering**.

For example, consider two disconnected vertex groups: group A is a DAG, while group B contains a cycle. Kahn can process all of group A but gets stuck in B; the resulting order length is still less than n. The completion condition must check **the total vertex count**, not just vertices reachable from vertex 0.

## 6. Unprocessed Vertices Do Not All Necessarily Lie on a Cycle

A very common mistake when reporting the cause of failure is stating: "every remaining vertex after Kahn belongs to a cycle." This is **false**.

In the example:

~~~text
1 -> 2 -> 1
     |
     v
     3 -> 4
~~~

Kahn fails to process vertices 1, 2, 3, and 4. However:

- **1 and 2** genuinely belong to the cycle 1→2→1.
- **3 and 4** merely lie **downstream** of the cycle along edge direction. They are held back because incoming edges from stuck vertices cannot be cleared.
- There is no path from 3 or 4 back to 1 or 2 in the sample graph, so 3 and 4 are not on this cycle.

Thus, an **unprocessed/residual** list is the set of vertices Kahn did not dequeue, **not the exact set of vertices lying on cycles**. The residual set may include vertices depending **downstream** on a cycle, and may also contain multiple cycles.

### Explanation via Remaining Indegree

When the queue empties with residual vertices remaining, every residual vertex has positive indegree **in the residual subgraph**. Tracing incoming edges backward within a finite set forces a repeated vertex and yields a cycle. However, this argument only guarantees **at least one cycle exists in the residual subgraph**, not that every residual vertex lies on a cycle.

To determine the exact **vertices belonging to one or more cycles**, one can compute **strongly connected components (SCCs)**. An SCC with at least two vertices always contains a cycle, while a single-vertex SCC contains a cycle only if it has a self-loop. If you only need to know whether a topological ordering exists, Kahn suffices; computing SCCs is unnecessary.

### Can Kahn's Result on Failure Still Be Useful?

The partial order produced by Kahn can still be helpful to inspect which tasks were already eligible to run. However, it is **not a topological ordering of the full graph** and must never be returned as a complete solution. In the Java code, the API returns both an `exists` flag and the partial order to distinguish them.

If an intuitive explanation of "why it failed" is desired, include a concrete cycle witness rather than printing only the residual set.

## 7. Three-Color DFS: Direct Cycle Detection

Another approach is **Depth-First Search (DFS)** using three color states per vertex:

| Color | Meaning |
| --- | --- |
| WHITE = 0 | Not yet started exploring this vertex |
| GRAY = 1 | Currently on the active DFS recursion stack, not yet finished |
| BLACK = 2 | Finished exploring all outgoing edges of this vertex |

Upon entering `dfs(u)`, set `color[u]=GRAY`. Inspect each edge `u→v`:

1. If `v` is WHITE, call `dfs(v)` and record `parent[v]=u`.
2. If `v` is GRAY, there is an edge pointing **back to an active ancestor** on the current stack: this is a **back edge**, and a directed cycle exists.
3. If `v` is BLACK, `v` has already finished processing. Simply seeing an edge to a BLACK vertex **does not** prove a cycle, so do not report one.
4. If no cycle is found in any branch, set `color[u]=BLACK` and return.

~~~text
dfs(u):
    color[u] = GRAY

    for v in outgoing[u]:
        if color[v] == WHITE:
            parent[v] = u
            if dfs(v) detects cycle:
                return true
        else if color[v] == GRAY:
            return true

    color[u] = BLACK
    return false

for every vertex u:
    if color[u] == WHITE and dfs(u) detects cycle:
        return NO TOPOLOGICAL ORDER

return HAS TOPOLOGICAL ORDER
~~~

**The outer loop over all vertices is mandatory** because the graph may have multiple components, or a cycle in a component unreachable from the first vertex.

### Why Is an Edge to GRAY a Cycle?

If `v` is GRAY when `dfs(u)` inspects edge `u→v`, then `v` lies on the **current recursion path** and is an ancestor of `u` (or `u` itself in a self-loop). DFS tree edges provide a directed path **v→...→u**, and edge `u→v` closes it into a directed cycle.

If `v` is BLACK, it is no longer on the current stack. Edge `u→v` is either a forward edge or a cross edge in the DFS structure; it does not form a cycle by itself.

### Why Not Use a Single Boolean `visited` Array?

If only `visited[v]=true` represents both "entered but not exited" and "finished," you cannot distinguish:

- `v` is an ancestor still on the stack → edge `u→v` indicates a cycle.
- `v` is a vertex already finished in another branch → edge `u→v` is completely normal.

For example, consider the diamond DAG `0→1, 0→2, 1→3, 2→3`. DFS through 1 visits 3 and returns; later, DFS through 2 sees 3 already visited. Treating every `visited` hit as a cycle would falsely report a **spurious cycle** even though the graph is a DAG.

Using two boolean arrays `visited` and `inStack` is equivalent to the three-state `color` array; `color` is usually cleaner and easier to read.

## 8. Constructing a Concrete Cycle Using DFS and Parent Pointers

Kahn reaches "no topological ordering" simply, but does not directly provide a cycle as proof. When dependency errors must be reported, **three-color DFS** can construct a **cycle witness**.

When at `u` and finding edge `u→v` with `color[v]=GRAY`:

1. A DFS tree path exists from `v` to `u` via `parent` pointers.
2. Starting at `u`, follow `parent` backward until reaching `v`.
3. Reverse the sequence to obtain the path `v→...→u`.
4. Append `v` again at the end to represent the cycle-closing edge `u→v`.

Example for cycle `1→2→1`:

~~~text
When dfs(2) sees edge 2 -> 1:
color[1] = GRAY

parent[2] = 1
backward trace: [2,1]
reversed order: [1,2]
append start:   [1,2,1]
~~~

We typically print the **starting vertex repeated at the end** so readers can see the closed cycle. For a self-loop `u→u`, the witness is `[u,u]`—two occurrences of the same vertex representing **a single edge back to itself**.

**Important:** the `parent` array here is the **parent in the DFS tree**, not the `parent` array of shortest-path BFS. Two arrays may share a name while being produced by different algorithms for different purposes.

### Witness Validity

If the output is `[c0,c1,...,ck]` with `c0=ck`, verify:

- Every consecutive pair `(ci,ci+1)` is a real **directed edge** in E.
- Intermediate vertices do not repeat for a simple cycle constructed by this back-edge technique.
- `k≥1` (self-loops are allowed).
- Edge directions were not inverted when walking `parent` pointers.

In large graphs, finding **one** witness is sufficient; never attempt to enumerate all cycles: the number of cycles can be astronomical, far exceeding the O(V+E) cost of an existence check.

## 9. Comparing Kahn and Three-Color DFS

Both algorithms accurately determine whether a topological ordering exists in **O(V+E)** time using an adjacency list. Differences lie mainly in result interpretation and resource usage.

| Criterion | Kahn – indegree + queue | Three-color DFS |
| --- | --- | --- |
| Mechanism | Repeatedly extracts vertices with no remaining predecessors | Detects edges pointing back to an active ancestor on the stack |
| Output on DAG | Directly produces a topological ordering | Can produce a topological ordering by reversing DFS finish order |
| Output on cycle | `order.size()` is less than V | Encounters an edge to a GRAY vertex |
| Diagnostic evidence | Residual subgraph contains at least one cycle | Can reconstruct an exact cycle via `parent` pointers |
| Auxiliary space | O(V) indegree, queue, order | O(V) color, parent, stack |
| Stack depth | Iterative, non-recursive | Recursion can reach O(V) depth |
| Selection order | Depends on indegree-0 order and queue | Depends on DFS traversal order |
| Multiple components | Seed all vertices with indegree=0 | Outer loop over all unvisited vertices |

If you need an **execution schedule**, Kahn is very natural. If you need to **pinpoint a circular dependency**, three-color DFS with parent pointers is convenient. Both can be combined: run Kahn to build the schedule; if it fails, run DFS to provide a concrete cycle.

### DFS Can Produce a Topological Order on a DAG

If DFS finds no cycles, append each vertex to a list **after finishing all of its outgoing edges**. Reversing the finish-time list (reverse postorder) yields a topological ordering. However, if DFS detects a cycle, the finish list cannot become a valid topological ordering even if reversed.

**Do not** run DFS only from vertex 0 and conclude the entire graph is acyclic, since a cycle may reside in a component unreachable from 0.

## 10. Java 17 – Complete Program to Check Topological Order and Build a Cycle Witness

The code below provides:

1. **`directedGraph`:** builds a properly oriented adjacency list from edges `(u,v)` meaning `u→v`, validating vertex bounds.
2. **`topologicalSortKahn`:** returns an `exists` flag, processed ordering, and `unprocessed` vertices on failure.
3. **`findDirectedCycle`:** uses three-color DFS and `parent` pointers to return **a concrete cycle**, or an empty list for a DAG.
4. A `main` method testing a DAG, a cyclic graph, a self-loop, parallel edges, an empty graph, and an out-of-range edge error.

**Output contract:** If `exists=false`, the `order` field is a **partial order**, not a topological ordering of the whole graph. The `unprocessed` field contains vertices not processed by Kahn, **without claiming all of them lie on a cycle**. The DFS cycle witness starts and ends with the same vertex.

Save the complete code in **`TopologicalFailureDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class TopologicalFailureDemo {

    record TopoResult(
            boolean exists,
            List<Integer> order,
            List<Integer> unprocessed) {}

    // Each edge int[]{u,v} means directed u -> v.
    static List<List<Integer>> directedGraph(int n, int[][] edges) {
        if (n < 0) {
            throw new IllegalArgumentException(
                    "n must be nonnegative");
        }
        Objects.requireNonNull(edges, "edges");

        List<List<Integer>> graph = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            graph.add(new ArrayList<>());
        }

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("invalid edge");
            }
            int u = edge[0];
            int v = edge[1];
            if (u < 0 || u >= n || v < 0 || v >= n) {
                throw new IllegalArgumentException(
                        "vertex out of range");
            }
            graph.get(u).add(v);
        }
        return graph;
    }

    static TopoResult topologicalSortKahn(
            List<List<Integer>> graph) {
        Objects.requireNonNull(graph, "graph");
        int n = graph.size();
        int[] indegree = new int[n];

        for (List<Integer> outgoing : graph) {
            for (int v : outgoing) {
                indegree[v]++;
            }
        }

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int v = 0; v < n; v++) {
            if (indegree[v] == 0) {
                queue.addLast(v);
            }
        }

        List<Integer> order = new ArrayList<>();
        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            order.add(u);

            for (int v : graph.get(u)) {
                indegree[v]--;
                if (indegree[v] == 0) {
                    queue.addLast(v);
                }
            }
        }

        List<Integer> unprocessed = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            if (indegree[v] > 0) {
                unprocessed.add(v);
            }
        }

        return new TopoResult(
                order.size() == n,
                List.copyOf(order),
                List.copyOf(unprocessed));
    }

    // Returns a cycle of vertices, repeating the start vertex.
    static List<Integer> findDirectedCycle(
            List<List<Integer>> graph) {
        Objects.requireNonNull(graph, "graph");
        int n = graph.size();
        byte[] color = new byte[n];  // 0=WHITE,1=GRAY,2=BLACK
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        List<Integer> cycle = new ArrayList<>();
        for (int start = 0; start < n; start++) {
            if (color[start] == 0 &&
                    dfsCycle(start, graph, color, parent, cycle)) {
                break;
            }
        }
        return List.copyOf(cycle);
    }

    private static boolean dfsCycle(
            int u,
            List<List<Integer>> graph,
            byte[] color,
            int[] parent,
            List<Integer> cycle) {

        color[u] = 1; // GRAY: currently on recursion stack.
        for (int v : graph.get(u)) {
            if (color[v] == 0) {
                parent[v] = u;
                if (dfsCycle(v, graph, color, parent, cycle)) {
                    return true;
                }
            } else if (color[v] == 1) {
                // v is a GRAY ancestor. Path v->...->u + u->v.
                List<Integer> reversed = new ArrayList<>();
                for (int at = u; at != v; at = parent[at]) {
                    reversed.add(at);
                }
                reversed.add(v);
                Collections.reverse(reversed);
                reversed.add(v);
                cycle.addAll(reversed);
                return true;
            }
        }
        color[u] = 2; // BLACK: finished processing.
        return false;
    }

    public static void main(String[] args) {
        List<List<Integer>> dag = directedGraph(7,
                new int[][]{
                        {0, 1}, {0, 2}, {1, 3},
                        {2, 3}, {3, 4}, {5, 6}
                });
        TopoResult d = topologicalSortKahn(dag);
        System.out.println("DAG exists = " + d.exists());
        System.out.println("DAG order = " + d.order());
        System.out.println("DAG unprocessed = " + d.unprocessed());
        System.out.println("DAG cycle witness = " +
                findDirectedCycle(dag));

        List<List<Integer>> cyclic = directedGraph(5,
                new int[][]{
                        {0, 1}, {1, 2}, {2, 1},
                        {2, 3}, {3, 4}
                });
        TopoResult c = topologicalSortKahn(cyclic);
        System.out.println("Cycle exists = " + c.exists());
        System.out.println("Cycle processed prefix = " + c.order());
        System.out.println("Cycle unprocessed = " + c.unprocessed());
        System.out.println("Cycle witness = " +
                findDirectedCycle(cyclic));

        List<List<Integer>> selfLoop = directedGraph(2,
                new int[][]{{0, 0}, {0, 1}});
        System.out.println("Self-loop exists = " +
                topologicalSortKahn(selfLoop).exists());
        System.out.println("Self-loop witness = " +
                findDirectedCycle(selfLoop));

        List<List<Integer>> parallel = directedGraph(3,
                new int[][]{{0, 1}, {0, 1}, {1, 2}});
        TopoResult p = topologicalSortKahn(parallel);
        System.out.println("Parallel edges exists = " + p.exists());
        System.out.println("Parallel edges order = " + p.order());

        TopoResult empty = topologicalSortKahn(
                directedGraph(0, new int[0][2]));
        System.out.println("Empty DAG exists = " + empty.exists());
        System.out.println("Empty order = " + empty.order());

        try {
            directedGraph(2, new int[][]{{0, 2}});
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid edge: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac TopologicalFailureDemo.java
java TopologicalFailureDemo
~~~

**Exact stdout** with the edges added in the exact order shown in code:

~~~text
DAG exists = true
DAG order = [0, 5, 1, 2, 6, 3, 4]
DAG unprocessed = []
DAG cycle witness = []
Cycle exists = false
Cycle processed prefix = [0]
Cycle unprocessed = [1, 2, 3, 4]
Cycle witness = [1, 2, 1]
Self-loop exists = false
Self-loop witness = [0, 0]
Parallel edges exists = true
Parallel edges order = [0, 1, 2]
Empty DAG exists = true
Empty order = []
Invalid edge: vertex out of range
~~~

### Explanation of the Java Methods

**`directedGraph`:** adds only one-way edges u→v, never v→u. Each edge must have exactly two endpoints within `[0,n)`. Duplicate edges are preserved; self-loops are also preserved to detect genuine cycles.

**`topologicalSortKahn`:** each edge entering v increments `indegree[v]`. Seeds the queue in ascending vertex ID order; when dequeuing u, decrements indegree **for each edge** in `graph.get(u)`. Vertex v is enqueued only when `indegree[v]` just reaches 0. Thus parallel edges u→v are subtracted individually rather than merged erroneously.

If `n` vertices are extracted, `exists=true` and `order` is a valid topological ordering. Otherwise `exists=false`, `order` is merely the processed prefix, and `unprocessed` contains vertices still having positive indegree after stripping away all processable vertices. A partial prefix is never returned as a fully resolved dependency schedule.

**`findDirectedCycle`:** uses three-state `color` and checks every unvisited DFS root. When edge `u→v` meets a GRAY `v`, the parent path from `u` back to ancestor `v` together with edge `u→v` creates a witness. The code reverses the parent chain to print the cycle in forward edge direction, e.g., `[1,2,1]`. If `v==u` (self-loop), the witness is `[u,u]`. On a DAG, no edge hits a GRAY vertex and the result is `[]`.

**The Java output is a standalone runnable example**, not disconnected pseudocode snippets needing manual assembly. Because cycle finding uses recursion, graphs with very long paths can trigger `StackOverflowError` in Java; in those cases use iterative DFS with a stack frame or Kahn if only existence is needed.

### Contracts and Code Limitations

- Input uses **vertex indices `0..n-1`**. For task names such as `"build-api"` or `"run-tests"`, build a `name→id` map before calling, then map resulting IDs back to names.
- Both analysis methods accept an existing adjacency list and assume vertex indices are valid. The builder validates edge inputs so the examples satisfy this assumption; public library APIs should validate externally provided graphs before analysis.
- If a caller mutates the adjacency list between the Kahn check and cycle detection, the two results may correspond to **two different versions of the graph**. Keep the graph immutable between operations being compared.
- Witness-finding DFS **may stop immediately upon detecting a cycle**, since only one witness is needed to disprove a topological ordering. Any remaining GRAY entries on the recursion path upon returning `true` do not affect correctness because the algorithm halts; do not use that `color` array as a complete classification of the entire graph.
- The empty graph `n=0` is a DAG by definition and has exactly one topological ordering, the empty list. This is distinct from "no topological ordering exists."
- With an extremely large number of edges, `int` indegree counters have range limits; for normal `n,m` fitting in Java memory they are suitable, while ultra-large graphs require checking overflow and memory limits.

## 11. Proof That Kahn Correctly Detects Missing Topological Orderings

### Indegree Invariant

After each step, let R be the set of **un-dequeued** vertices. For every `v∈R`, `indegree[v]` equals the number of edges entering `v` **from vertices also in R**.

- Initially `R=V`, and `indegree` is summed across all edges, so the invariant holds.
- When removing `u` from `R`, outgoing edges from `u` to vertices `v` still in `R` are eliminated. Each such edge decrements `indegree[v]` by 1. Edges between remaining vertices are unchanged.
- Thus after processing `u`, `indegree` still accurately reflects the number of unfinished predecessors.

A vertex is enqueued when its indegree reaches 0, meaning it has no unprocessed predecessors. Placing it into the ordering cannot violate any edge from an unprocessed vertex into it.

### If Kahn Extracts All `n` Vertices

Consider any edge `u→v`. When `v` is dequeued, `u` must already have been dequeued beforehand; if `u` were still in `R`, edge `u→v` would keep `indegree[v]>0` and `v` could not enter the queue. Hence `u` precedes `v`, and `order` satisfies **every edge**. Since `order` contains all `n` vertices, it is a valid topological ordering.

### If Kahn Stops Before `order` Reaches `n`

The queue is empty, yet `R` is non-empty. By the invariant, **every vertex in `R` has positive indegree within the subgraph induced by `R`**. By repeatedly stepping backward along incoming edges in a finite graph, there must be a directed cycle inside `R`. By the theorem in Section 2, a graph with a cycle cannot have a topological ordering. Thus `exists=false` is correct.

### If the Graph Is a DAG

Every non-empty finite DAG has a vertex with indegree=0. Each time Kahn removes a vertex, the remainder stays a DAG, so while vertices remain, the queue will hold at least one eligible vertex. The algorithm cannot halt prematurely; it eventually extracts all `n` vertices and sets `exists=true`.

**Completeness:** Kahn never reports failure on a DAG, and never reports success on a cyclic graph. These are the two directions required to use `order.size()!=n` as a non-existence test.

## 12. Proof That Three-Color DFS Correctly Detects Cycles

Maintain the invariant: `color[u]=GRAY` precisely while `u` **is on the active DFS recursion path**, and `color[u]=BLACK` once all its outgoing edges have been examined and it has popped from the call stack.

**Back edge `u→v` to a GRAY vertex:** `v` is an ancestor of `u` on the DFS path, so a directed path of DFS tree edges runs from `v` to `u`. Adding edge `u→v` forms a cycle. Therefore, whenever an edge to a GRAY vertex is found, concluding the graph is cyclic is valid.

**If a cycle exists, DFS must encounter a back edge:** suppose there is a cycle. Consider the first vertex of that cycle discovered by DFS across all visits to vertices of the cycle. From that vertex, following subsequent cycle edges either discovers new WHITE vertices before that branch finishes, or hits a GRAY vertex already on the stack. Eventually the cycle-closing edge reaches a vertex that is still GRAY (possibly the initial vertex), causing DFS to report a cycle.

Equivalently by contradiction: if DFS finishes without seeing any edge to a GRAY vertex, the **reverse of the DFS finish order** is a topological ordering. Since a cyclic graph cannot have a topological ordering, the assumption of encountering no back edges is false.

**Cycle witness:** `parent` is assigned when stepping from `u` to a WHITE `v`, so every `parent[v]→v` is an actual graph edge. Upon finding `u→v` with `v` GRAY, the parent chain from `v` to `u` is a DFS tree path; appending `u→v` produces a closed walk of genuine directed edges. Thus the witness is independently verifiable proof.

## 13. Complexity and Scalability

With V vertices, E edges, and an adjacency list:

| Method | Time | Auxiliary memory | Notes |
| --- | --- | --- | --- |
| Kahn | O(V+E) | O(V) | indegree, queue, order |
| Three-color DFS | O(V+E) | O(V) | color, parent, recursion stack, and witness |
| Kahn then DFS on failure | O(V+E) | O(V) | Higher constant factor, same asymptotic bound |
| Verify all edges of proposed order | O(V+E) | O(V) | Build `position[v]`, scan edges |

**Why O(V+E)?** Allocating/initializing arrays takes O(V); computing indegrees scans all edges in O(E). Kahn dequeues each vertex at most once and scans each outgoing edge once when its source is dequeued. DFS likewise visits each vertex at most once and checks each edge at most once during cycle inspection.

When `E=0`, every vertex has indegree=0, so Kahn processes all V vertices in O(V), producing an arbitrary permutation. When a graph has a cycle, Kahn can stop before traversing all E outgoing edges of residual vertices; that helps in practice, though the worst-case upper bound remains O(V+E).

**Graph storage cost** is O(V+E) for an adjacency list. Auxiliary memory excludes the graph structure itself and adds O(V) for indegree/queue or color/parent arrays. If an adjacency matrix were used instead, row scans would raise runtime to O(V²).

### Deep Recursion Issues

Recursive three-color DFS can reach depth O(V), so Java may throw `StackOverflowError` on very long chain DAGs (even without cycles). If stability for millions of vertices is needed, iterative Kahn is generally stack-safer. If a cycle witness is required without recursion, use an explicit frame stack storing the vertex and next-edge index alongside WHITE/GRAY/BLACK states.

### Can All Cycles Be Found?

The two algorithms here serve only **existence checking** and, when needed, returning **one** witness. Enumerating all cycles can produce an enormous number of outputs (especially in dense graphs), making an O(V+E) bound impossible for such output volume.

If users need "which tasks participate in dependency loops," SCCs are a complementary tool. However, SCC output does not replace a topological ordering; they are two distinct graph queries.

## 14. Edge Cases and Mistakes Causing False Positives / False Negatives

| Case | Correct result | Common mistake |
| --- | --- | --- |
| Empty graph V=0 | Empty topological order exists | Thinking no solution exists |
| V>0, E=0 | Topological order exists: any permutation is valid | Forgetting to seed all indegree=0 vertices |
| Single self-loop u→u | No topological order | Ignoring self-edges |
| Two parallel edges u→v | Does not create a cycle by itself | Incrementing indegree twice but decrementing once |
| Cycle in disconnected component | Whole graph has no topological order | Running DFS from a single source only |
| Diamond DAG 0→1, 0→2, 1→3, 2→3 | Topological order exists | Boolean DFS treating visited as a cycle |
| Cycle with an outgoing tail | No topological order | Thinking all residual vertices lie on the cycle |
| Multiple indegree=0 vertices | Multiple topological orders may exist | Mistaking non-uniqueness for failure |
| Undirected graph | Must orient edges per problem semantics | Running topological sort on bidirectional edges |
| Isolated vertices in input | Isolated vertices must appear in order | Initializing only vertices appearing in the edge list |
| Edge endpoint outside `[0,n)` | Invalid input | `IndexOutOfBounds` or wrong result |
| Edge u→v entered backward | Order violates real dependencies | Unclear edge direction convention |
| Using outdegree in standard Kahn | Picks wrong end of ordering | Using remaining graph's indegree instead |
| Marking DFS BLACK too early | Misses back edges | Marking BLACK only after checking all children |
| Returning partial order with `exists=false` | Publishes schedule violating dependencies | Returning clear failure flag |

### Parallel Edges Do Not Necessarily Form a Cycle

Consider `V={0,1,2}` with edges:

~~~text
0 -> 1
0 -> 1   (second edge)
1 -> 2
~~~

Vertex 1 starts with indegree 2. After Kahn dequeues 0, it must traverse **both entries of 1** in `adjacency[0]`, decrementing 1's indegree `2→1→0`. Only then is 1 enqueued once, followed by 2; the topological order is `[0,1,2]`.

Using a `Set` to merge parallel edges into a single edge is also valid **if indegrees are computed from the already-merged graph**. Bugs happen when the graph and indegree counts are **inconsistent**: counting two edges while removing only one.

### A Self-Loop Is a Single-Edge Cycle

With one vertex 0 and edge `0→0`, `indegree[0]=1` leaves Kahn with no source vertex. DFS from 0 encounters edge `0→0` while `color[0]=GRAY`, returning witness `[0,0]`. Do not reject self-loops as malformed data when the goal is **circular dependency detection**: it is a critical case to catch.

### Directed Edges Differ from Undirected Edges

An undirected edge `(u,v)` is typically stored as **two directed arcs** `u→v` and `v→u`. Passing that representation straight into topological sort produces a two-arc cycle `u→v→u` even though the original undirected graph had just one edge. That conclusion does not reflect a valid precedence problem, as the graph was reinterpreted as **two contradictory constraints**. Determine real edge orientations before applying topological sort.

## 15. Independent Result Verification and Testing

### Verifying a Returned Topological Ordering

If `exists=true` and `order` is returned, verify:

1. `order` has **exactly V elements**.
2. Each ID in `[0,V)` appears **exactly once**.
3. Build `position[v]` = index of `v` in `order`.
4. For **every edge `u→v`**, check `position[u]<position[v]`.

If all checks pass, `order` is a valid topological ordering. This check takes O(V+E) and is independent of whichever algorithm produced `order`, making it ideal as a **test oracle**.

If `exists=false`, a cycle witness must have matching start and end vertices with each consecutive edge present in the graph. A genuine witness serves as **independent proof** that no topological ordering can exist.

### Permutation Enumeration Testing for Small V

For `V≤8`, enumerate all `V!` vertex permutations and check each against `position[u]<position[v]`. If at least one permutation satisfies all edges, the graph is a DAG; if none does, the graph has a cycle. Cross-check this boolean against both Kahn and three-color DFS.

Use brute force **only for small test sizes**, never on large graphs because `V!` grows explosively.

### Randomized Graph Testing

A strong test suite can:

- Generate a random vertex permutation P.
- Add edges only from **earlier** positions to **later** positions in P. The graph is guaranteed to be a DAG; both Kahn and DFS must report existence and validate the order.
- Select a chain of distinct vertices in a fresh graph and add edges forming a cycle, e.g., `a→b→c→a`. The graph is guaranteed cyclic; Kahn must report failure and DFS must return a valid witness.
- Add self-loops to test length-1 cycles.
- Add parallel edges to a DAG without reversing direction or adding backward edges; the result must remain a DAG.

Never build cycle tests by adding random edges and **assuming** a cycle was formed: verify a concrete closed walk or compare against an independent oracle.

### Reference Test Cases

| Input | Kahn exists | Notable Kahn order / witness |
| --- | --- | --- |
| 7-vertex DAG example | true | `[0,5,1,2,6,3,4]` |
| 5 vertices with 1→2→1 | false | partial `[0]`, witness `[1,2,1]` |
| Self-loop 0→0 and edge 0→1 | false | witness `[0,0]` |
| Parallel 0→1 twice, 1→2 | true | `[0,1,2]` |
| Empty graph V=0 | true | `[]` |
| V=4, edges 0→1 and 2→3 | true | `[0,2,1,3]` with ID-ordered FIFO |
| V=1, no edges | true | `[0]` |
| V=1, edge 0→0 | false | `[0,0]` |
| Diamond DAG 0→1, 0→2, 1→3, 2→3 | true | Multiple valid topological orders |
| Cycle only in component without 0 | false | Must iterate over all vertices to detect |
| Edge 0→2 when n=2 | Input error | Rejected due to out-of-range ID |

### Properties to Assert

- `exists` equals `(order.size()==V)`.
- If `exists`, `unprocessed` must be empty.
- If not `exists`, `unprocessed` is non-empty and every element has positive remaining indegree.
- If not `exists`, `findDirectedCycle` must return a non-empty witness on the unchanged graph.
- If `exists`, `findDirectedCycle` must return an empty list.
- If `exists` and `V>0`, `order` includes isolated vertices as well.
- For every edge `u→v` of a DAG, `indexOf(u)<indexOf(v)` in `order`.
- Kahn and DFS must agree on DAG vs. cyclic for every valid graph.
- Reordering adjacency lists or queue seed order **must not change** `exists`.
- Removing one edge in a cycle **may** turn a graph into a DAG if no other cycle exists, though removing an arbitrary single edge is not guaranteed to suffice.

## 16. Practice Exercises

1. For the graph `0→1, 1→2, 2→0`, prove via position inequalities that no topological ordering can exist. Trace Kahn by hand and identify the exact step where it stops.
2. For the 7-vertex DAG in this lesson, fill out the indegree, queue, and order table step by step. Verify every edge in `[0,5,1,2,6,3,4]`.
3. Add edge `4→0` to the sample DAG. Determine whether it creates a cycle; if so, state a concrete cycle and trace where Kahn halts.
4. For the graph `0→1, 1→2, 2→1, 2→3, 3→4`, explain why `residual=[1,2,3,4]` even though **not all four vertices lie on a cycle**.
5. Given `V=4` and edges `0→1, 2→3`, compute the order using ascending-ID FIFO seeding. Reorder the queue and list two additional valid orderings.
6. Trace three-color DFS on the diamond DAG `0→1, 0→2, 1→3, 2→3`. Why does seeing vertex 3 as BLACK from the second branch **not** allow reporting a cycle?
7. Given self-loop `5→5` in a 6-vertex graph, describe the indegrees, Kahn output, and DFS witness; why is `[5,5]` a valid cycle?
8. Given a graph with two parallel edges `0→1` and one edge `1→2`, compute each vertex's indegree and trace each decrement so 1 is not enqueued prematurely.
9. Write a function `verifyTopo(order,edges,n)` running in O(V+E) that returns `false` if `order` is missing/duplicating vertices or has any edge `u→v` with `position[u]≥position[v]`.
10. Extend the Java program to return **task names** instead of IDs. Input provides a list of names and dependencies; report an error if a dependency references an unknown name.
11. Use a priority queue in Kahn to return the lexicographically smallest topological ordering by ID. Compare the result with FIFO on a multi-source DAG.
12. Implement **non-recursive** three-color DFS using a stack frame holding the current edge index. Ensure GRAY strictly means "on the stack" and BLACK means "all edges processed."
13. Write a randomized test that builds a DAG from a permutation P, runs Kahn, then adds a three-vertex cycle and verifies `false` along with a valid witness.
14. Use brute-force permutations for `V≤8` to check Kahn's results, covering `E=0`, self-loops, parallel edges, and cycles in disconnected components.
15. Given a dependency graph with SCC `{A,B,C}` and tail `C→D→E`, distinguish vertices belonging to the cycle from vertices merely **blocked** downstream of it; explain how SCCs help diagnostics.
16. If a graph changes over time (adding/removing dependencies), analyze why cached topological/cycle results become stale and propose re-checking or dynamic topological maintenance according to system requirements.

## 17. Application Checklist and Conclusion

When asked to "verify an execution order," "detect circular dependencies," or "check if tasks can be scheduled," check step by step:

- **Is the model right?** Vertices represent the right entities; edge `u→v` means `u` strictly **precedes** `v`; the graph is directed.
- **Are all vertices included?** Isolated vertices and components unreachable from vertex 0 must also participate.
- **Which method fits?** Pick Kahn for a topological ordering and success flag; pick three-color DFS to detect and construct a concrete cycle witness.
- **What is the decision condition?** Kahn: all `n` vertices extracted means a topological order exists; fewer means it does not. DFS: an edge to a GRAY vertex means a cycle exists.
- **How is failure reported?** Never return a partial order as a complete solution; optionally report the unprocessed vertex count and a concrete cycle.
- **Are edge cases handled?** Empty graph, self-loops, parallel edges, disconnected components, and out-of-range ID errors.
- **Proven and verified?** When `exists=true`, verify `position[u]<position[v]` for all edges; when `exists=false`, verify the witness is an actual directed cycle.

**Core takeaway:** a topological ordering exists **if and only if the directed graph is a DAG**. **Kahn's algorithm** detects non-existence when the queue empties before all vertices are processed; **three-color DFS** detects non-existence when an edge leads back to a GRAY vertex currently on the stack, while also constructing a cycle witness. Never confuse "multiple topological orderings" with "no topological ordering," and never confuse "vertices remaining after Kahn" with "vertices lying on a cycle."
