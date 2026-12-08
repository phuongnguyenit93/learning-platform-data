# Dynamic Programming on Directed Acyclic Graphs

**Dynamic programming on a directed acyclic graph** (*DAG DP*) is a technique for computing the result at each vertex based on the results of its predecessor vertices, in an order that guarantees **all required data is already available before processing the current vertex**. A DAG is a particularly favorable case: because there are no directed cycles, we can always find a **topological order** to compute the states in a single pass over the vertices and edges.

Many seemingly different problems actually share this same mechanism: **counting paths**, **weighted shortest paths**, **longest paths**, **project critical paths**, or **optimizing costs along dependent steps**. The main differences lie in the **state meaning**, **initial values**, and **combination operation during state transitions**.

This lesson focuses on four questions: how dependency relationships on a DAG are represented; why processing must follow topological order; how to write the correct recurrence for each problem; and how to handle unreachable vertices, cycles, negative weights, and integer overflow when implementing in **Java 17+**.

## 1. DAGs and the Meaning of Dependency Relationships

Given a directed graph \(G=(V,E)\), where an edge \(u\to v\) represents a directed relationship from vertex u to vertex v. A **DAG** (*Directed Acyclic Graph*) is a graph in which **no directed cycle exists**: there is no directed path starting from a vertex and returning to that same vertex using at least one edge.

For example, the edges:

~~~text
0 -> 1
0 -> 2
1 -> 3
2 -> 3
1 -> 4
3 -> 4
~~~

form a DAG. The vertices can be processed in the order `0,1,2,3,4` or `0,2,1,3,4`. Both ensure that for every edge `u -> v`, u appears **before** v.

Conversely:

~~~text
A -> B -> C -> A
~~~

is a directed cycle; it is impossible to find a linear order that simultaneously places A before B, B before C, and C before A. Therefore, no topological order exists for that graph.

### Why Do Dependency Relationships Lead to DP?

Suppose a value \(dp[v]\) must be computed from the values \(dp[u]\) along edges \(u\to v\):

\[
dp[v]=F_v\bigl(\{dp[u]\mid u\to v\}\bigr).
\]

The vertices u are the **predecessors** of v. If v is computed before all relevant u are ready, we may miss the contribution of some paths. Topological ordering resolves this by placing **all predecessors before any vertex that uses their results**.

**Note:** Not every edge in a graph automatically means the formula depends in that direction. You must read the specification to determine the direction of state transitions. For example, if a problem computes results backward from a target to a source, you may need to traverse the **reversed topological order**.

## 2. Topological Order: A Valid Evaluation Schedule

A topological order is a list of all vertices:

\[
v_1,v_2,\ldots,v_{|V|}
\]

such that for every edge \(u\to v\), u appears before v in the list.

Important properties:

- **Every DAG has at least one topological order.**
- The topological order **may not be unique**; vertices with no direct or indirect ordering constraint between them can swap positions.
- **Vertex indices are not a topological order.** For instance, with the edge `5 -> 2`, vertex 5 must come before 2 even though 5 is numerically larger than 2.
- Vertices **unreachable from the query source** can still appear in the topological order of the whole graph. We must handle them safely rather than assuming every vertex has a path from the source.

### Kahn's Algorithm for Constructing a Topological Order

Kahn's algorithm uses **indegree** and a queue.

1. Compute `indegree[v]`: the number of directed edges entering v.
2. Enqueue all vertices with indegree 0.
3. Dequeue a vertex u and append it to the topological list.
4. For each edge \(u\to v\), decrement `indegree[v]` by one. When it reaches 0, enqueue v.
5. Repeat until the queue is empty.
6. If the number of dequeued vertices is **less than \(|V|\)**, a cycle remains in the graph; no topological order exists for the entire graph.

Pseudocode:

~~~text
topologicalOrder(graph):
    indegree[v] = number of incoming edges to v for each vertex v
    ready = queue of vertices v with indegree[v] = 0
    order = empty list

    while ready is not empty:
        u = ready.removeFirst()
        order.append(u)

        for each edge u -> v:
            indegree[v]--
            if indegree[v] == 0:
                ready.addLast(v)

    if order.size() != number of vertices:
        report error: graph contains a cycle

    return order
~~~

With an adjacency list, Kahn's algorithm runs in **\(O(V+E)\)** time: each vertex enters and leaves the queue once, and each edge decrements an indegree exactly once. The indegree array, queue, and order list take \(O(V)\) auxiliary space, excluding the adjacency list storage.

**Correctness of Kahn's algorithm:** A vertex is enqueued only when all edges entering it have been removed by processing earlier vertices. Thus, when v is added to `order`, all predecessors u of v have already appeared. If unprocessed vertices remain while no vertex has indegree 0, the remaining subgraph must contain a directed cycle.

### Alternative: DFS Postorder

One can use **DFS** with three states `UNVISITED`, `VISITING`, `DONE`; after finishing all descendants from a vertex, push that vertex onto a postorder list. **Reversing the postorder list** yields a topological order if no edge leads to a vertex currently in `VISITING`. DFS also runs in \(O(V+E)\) time, but a recursive implementation in Java can hit `StackOverflowError` on very deep DAGs. The runnable example below uses Kahn's algorithm with `ArrayDeque`.

## 3. Three DP Problems on the Same DAG

Let s be the **source vertex** for a query. With edge \(u\to v\) having weight \(w(u,v)\), the following three problems can be solved once a topological order is available.

### 3.1. Counting Paths from the Source

Definition:

\[
ways[v]=\text{number of directed paths from }s\text{ to }v.
\]

We treat **each edge as a distinct transition choice**. When the graph has parallel edges, paths differing by edge choice are counted as distinct; if a problem specifies counting by vertex sequences, it must define how parallel edges are handled.

Base state:

\[
ways[s]=1,\qquad ways[v]=0\quad (v\ne s).
\]

The value 1 at the source counts the **path of length 0** from s to itself. For each edge \(u\to v\), when visiting u in topological order:

\[
\boxed{ways[v]\mathrel{+}=ways[u].}
\]

Every path to v (other than the length-0 path at the source itself) ends with an edge from a predecessor u. Each path to u can be extended by the edge u→v to form a path to v. Since every edge is processed once, no contribution is missed.

**Do not count paths by enumerating all paths.** The number of paths in a DAG can **grow exponentially** with the number of layers, yet each edge only needs a single addition to update the count. However, the **value of `ways[v]` itself** can become very large and overflow `long`.

### 3.2. Shortest Path on a Weighted DAG

Definition:

\[
dist_{\min}[v]=\text{minimum total weight of a path from }s\text{ to }v.
\]

Base state: `distMin[s]=0`; unreachable vertices do not yet have a valid distance.

For each edge \(u\to v\), if u is reachable from s, consider:

\[
candidate=dist_{\min}[u]+w(u,v),
\]

and update:

\[
\boxed{dist_{\min}[v]\leftarrow
\min\bigl(dist_{\min}[v],candidate\bigr).}
\]

If v has not been reached before, the first candidate initializes its value. If already reached, replace it only when the candidate is smaller.

Special point: **negative weights are allowed** when computing shortest paths on a **DAG**. Because there are no directed cycles, no negative cycle exists that could be traversed infinitely to reduce cost. Unlike standard Dijkstra's algorithm (which requires non-negative weights for correctness), DP in topological order remains valid for edges with negative weights.

### 3.3. Longest Path on a Weighted DAG

Definition:

\[
dist_{\max}[v]=\text{maximum total weight of a path from }s\text{ to }v.
\]

Base state is similar: `distMax[s]=0`; unreachable vertices must not be treated as having value 0.

For each edge \(u\to v\) from a reachable u:

\[
\boxed{dist_{\max}[v]\leftarrow
\max\bigl(dist_{\max}[v],dist_{\max}[u]+w(u,v)\bigr).}
\]

The formula mirrors shortest path, replacing **min** with **max**.

**Do not initialize all of `distMax` to 0 and treat that as a valid value** if negative paths are possible. For example, if the only edge is s→v with weight -5: the sole path to v has value -5, not 0. Use a `reachable[v]` flag or a safe negative-infinity sentinel to distinguish "not yet reached" from "a path with total weight 0".

On a DAG, the longest path from a given source can be computed in \(O(V+E)\), even with negative weights. On general graphs with cycles, the longest simple path problem is much harder; **never blindly apply the DAG result to arbitrary graphs**.

## 4. Two Ways to Write State Transitions

### Approach 1: Pulling Information from Predecessors (*Pull*)

When reaching v, every u with an edge u→v has already been computed:

\[
ways[v]=\sum_{u\to v}ways[u],
\]

\[
dist_{\min}[v]=\min_{u\to v,\ reachable[u]}
(dist_{\min}[u]+w(u,v)).
\]

For the longest path, use max. The pull approach is convenient if we have an **incoming edge list** for each v.

### Approach 2: Pushing Information Along Outgoing Edges (*Push*)

When taking u in topological order, consider u's value finalized; for each edge u→v, push u's contribution into the state being built for v:

~~~text
for u in topologicalOrder:
    if u is not reachable from s:
        continue

    for edge (u -> v, weight):
        ways[v] += ways[u]
        shortest[v] = min(shortest[v], shortest[u] + weight)
        longest[v]  = max(longest[v], longest[u] + weight)
~~~

This is the approach used in the Java code. A vertex v may be **updated multiple times from its predecessors** before v's turn arrives, but it only **propagates its result forward after its own turn** in topological order. You must never take a temporary value of v and process its outgoing edges early, because v might still have an unprocessed predecessor yet to contribute.

In both approaches, the correctness condition is the same: **by the time a vertex is treated as finalized, all of its predecessors have already made their full contributions**.

## 5. Worked Example: A DAG with a Negative Edge and an Unreachable Vertex

Consider 7 vertices `0,1,2,3,4,5,6`, with weighted edges:

| Edge | Weight | Notes |
|---|---:|---|
| 0 → 1 | 2 | First branch |
| 0 → 2 | 4 | Second branch |
| 1 → 3 | 3 | Via vertex 1 |
| 2 → 3 | **-2** | Negative weight valid on a DAG |
| 1 → 4 | 6 | Direct from 1 to 4 |
| 3 → 4 | 2 | Via vertex 3 |
| 4 → 5 | 1 | Path to target 5 |
| 2 → 5 | 10 | Direct branch from 2 to 5 |

Vertex **6 is isolated**, with no incoming or outgoing edges. The source is **0**; the target of interest is **5**.

Relationship diagram:

~~~text
          (2)        (3)
     0 --------> 1 --------> 3
     |             \          ^  \
 (4) |              \ (6)     |   \ (2)
     v               v       |    v
     2 ------------> 4 <-----+    4
      \    (-2)  /             |
       \------->3 ------------/
        \
         \---------> 5
                (10)

     4 ---------> 5  (1)       6 (isolated)
~~~

**Note:** the ASCII diagram above only illustrates the connections; **the edge table is the authoritative data**. We can draw the graph cleanly with Mermaid to avoid confusion:

~~~mermaid
flowchart LR
  A["0"] -->|"2"| B["1"]
  A -->|"4"| C["2"]
  B -->|"3"| D["3"]
  C -->|"-2"| D
  B -->|"6"| E["4"]
  D -->|"2"| E
  E -->|"1"| F["5"]
  C -->|"10"| F
  G["6: isolated"]
~~~

With Kahn's algorithm, if vertices with indegree 0 are initially enqueued in **increasing vertex index order**, and edges are examined in the exact table order, one topological order obtained is:

~~~text
[0, 6, 1, 2, 3, 4, 5]
~~~

Vertex 6 can appear right after 0 because it is independent; that does **not** mean 0 can reach 6. Other topological orders can also be valid. The DP algorithm only propagates from vertices **reachable** from s.

### Tracing State Transitions

Start with `reachable[0]=true`, `ways[0]=1`, `shortest[0]=longest[0]=0`. All other vertices are unreachable and have `ways=0`.

| Vertex processed | Key updates | Intermediate results |
|---|---|---|
| **0** | 0→1 (2), 0→2 (4) | ways[1]=1, shortest[1]=2; ways[2]=1, shortest[2]=4 |
| **6** | Unreachable from 0; skipped | ways[6]=0, reachable[6]=false |
| **1** | 1→3 (3), 1→4 (6) | ways[3]=1, shortest[3]=5; ways[4]=1, shortest[4]=8 |
| **2** | 2→3 (-2), 2→5 (10) | ways[3]=2, shortest[3]=2; ways[5]=1, shortest[5]=14 |
| **3** | 3→4 (2) | ways[4]=3, shortest[4]=4 |
| **4** | 4→5 (1) | ways[5]=4, shortest[5]=5 |
| **5** | Target vertex, no outgoing edges | Finished |

Final values:

| Vertex v | Reachable from 0? | ways[v] | Shortest path from 0 | Longest path from 0 |
|---:|---|---:|---:|---:|
| 0 | Yes | 1 | 0 | 0 |
| 1 | Yes | 1 | 2 | 2 |
| 2 | Yes | 1 | 4 | 4 |
| 3 | Yes | 2 | **2** | **5** |
| 4 | Yes | 3 | **4** | **8** |
| 5 | Yes | **4** | **5** | **14** |
| 6 | No | 0 | Undefined | Undefined |

The **shortest** path from 0 to 5 is:

\[
0\to2\to3\to4\to5,\qquad 4+(-2)+2+1=\boxed{5}.
\]

The **longest** path from 0 to 5 is:

\[
0\to2\to5,\qquad 4+10=\boxed{14}.
\]

There are **4** distinct paths from 0 to 5:

1. \(0\to1\to3\to4\to5\).
2. \(0\to1\to4\to5\).
3. \(0\to2\to3\to4\to5\).
4. \(0\to2\to5\).

**Distinction:** `ways[5]=4` is the total count of **all paths**, not the count of shortest paths. To count **shortest paths**, we must maintain an additional count state paired with the min update: replace the count when a strictly better distance is found, and add to the count when an equal best distance is found. Never confuse these two quantities.

## 6. Proof That DP on a DAG Always Computes Correctly

The proof uses **induction on the topological order** \(v_1,\ldots,v_{|V|}\).

### 6.1. Base Case

Before any vertex is processed, the source s has:

\[
ways[s]=1,\quad dist_{\min}[s]=dist_{\max}[s]=0.
\]

Other vertices have no discovered path from s, so `reachable=false` and `ways=0`. All initial values match the empty path at the source and the absence of propagation elsewhere.

### 6.2. Inductive Step

Assume every vertex appearing before v in the topological order has been finalized correctly.

Every nonempty path from s to v must end with an edge \(u\to v\), where u lies **before v** in topological order. Because the results at u are already correct:

- Each path to u is extended by edge u→v and contributes exactly one to `ways[v]`. Summing over all incoming edges to v counts all paths to v completely.
- Each path to v has total weight equal to the total weight of a path to u plus \(w(u,v)\). Taking the min of candidates across all reachable predecessors yields the **shortest path**.
- Taking the max of candidates similarly yields the **longest path**.

Updates from all u occur **before propagating results out of v**, so when v's turn arrives, v's states are exact.

### 6.3. Conclusion and Acyclicity Requirement

By induction, every vertex holds the correct state after the loop completes; the answer at the target is correct. Each edge is used only once, with no need for repeated relaxation passes until convergence.

If the graph has a **directed cycle**, no topological order exists for the entire graph. Attempting a single-pass DP in vertex-index order can read incomplete states or omit contributions; for counting **walks** through a cycle, the count may not even be finite. Therefore, you **must verify the DAG condition** or use an algorithm suited to the specification on cyclic graphs.

## 7. Java 17+: Counting, Shortest, Longest, and Path Reconstruction

The program below is a **complete, compilable, and runnable** Java 17 example. It performs:

- Building an adjacency list from a list of weighted directed edges.
- Generating a topological order using **Kahn's algorithm**, detecting cycles in any component of the graph.
- Computing simultaneously **path counts**, **minimum total weight**, and **maximum total weight** from a single source.
- Storing **parentShortest[v]** to reconstruct a shortest path when the target is reachable.
- Using `reachable` to distinguish **unreachable vertices** from **paths with total weight 0 or negative**.
- Using `Math.addExact` for `long` additions to **detect overflow** rather than silently wrapping around.

**Convention:** each edge in the list is a distinct edge; if parallel edges exist, `ways` counts them as separate choices. Vertex labels are integers from 0 to `vertices-1`.

Save as **DagDpDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class DagDpDemo {
    record Arc(int from, int to, long weight) {}

    record Analysis(
        List<Integer> topo,
        long[] shortest,
        long[] longest,
        long[] ways,
        boolean[] reachable,
        int[] parentShortest
    ) {}

    static Analysis analyze(int vertices, List<Arc> edges, int source) {
        Objects.requireNonNull(edges, "edges");
        if (vertices <= 0 || source < 0 || source >= vertices) {
            throw new IllegalArgumentException("invalid vertices/source");
        }

        List<List<Arc>> outgoing = new ArrayList<>();
        for (int v = 0; v < vertices; v++) {
            outgoing.add(new ArrayList<>());
        }

        int[] indegree = new int[vertices];
        for (Arc arc : edges) {
            Objects.requireNonNull(arc, "arc");
            if (arc.from() < 0 || arc.from() >= vertices
                    || arc.to() < 0 || arc.to() >= vertices) {
                throw new IllegalArgumentException("invalid edge endpoint");
            }
            outgoing.get(arc.from()).add(arc);
            indegree[arc.to()]++;
        }

        // Kahn: every predecessor appears before its successor.
        ArrayDeque<Integer> ready = new ArrayDeque<>();
        for (int v = 0; v < vertices; v++) {
            if (indegree[v] == 0) {
                ready.addLast(v);
            }
        }

        List<Integer> topo = new ArrayList<>();
        while (!ready.isEmpty()) {
            int u = ready.removeFirst();
            topo.add(u);

            for (Arc arc : outgoing.get(u)) {
                int v = arc.to();
                if (--indegree[v] == 0) {
                    ready.addLast(v);
                }
            }
        }

        if (topo.size() != vertices) {
            throw new IllegalArgumentException("graph is not a DAG");
        }

        long[] shortest = new long[vertices];
        long[] longest = new long[vertices];
        long[] ways = new long[vertices];
        boolean[] reachable = new boolean[vertices];
        int[] parent = new int[vertices];
        Arrays.fill(parent, -1);

        reachable[source] = true;
        ways[source] = 1L;
        // shortest[source] and longest[source] are 0.

        for (int u : topo) {
            if (!reachable[u]) {
                continue;
            }

            for (Arc arc : outgoing.get(u)) {
                int v = arc.to();
                long candidateMin =
                    Math.addExact(shortest[u], arc.weight());
                long candidateMax =
                    Math.addExact(longest[u], arc.weight());

                boolean firstPathToV = !reachable[v];
                if (firstPathToV || candidateMin < shortest[v]) {
                    shortest[v] = candidateMin;
                    parent[v] = u;
                }
                if (firstPathToV || candidateMax > longest[v]) {
                    longest[v] = candidateMax;
                }

                reachable[v] = true;
                ways[v] = Math.addExact(ways[v], ways[u]);
            }
        }

        return new Analysis(
            List.copyOf(topo), shortest, longest, ways, reachable, parent
        );
    }

    static List<Integer> shortestPath(Analysis result, int target) {
        Objects.requireNonNull(result, "result");
        if (target < 0 || target >= result.reachable().length) {
            throw new IllegalArgumentException("invalid target");
        }
        if (!result.reachable()[target]) {
            return List.of();
        }

        List<Integer> backwards = new ArrayList<>();
        for (int v = target; v != -1; v = result.parentShortest()[v]) {
            backwards.add(v);
        }
        Collections.reverse(backwards);
        return backwards;
    }

    public static void main(String[] args) {
        List<Arc> edges = List.of(
            new Arc(0, 1, 2),
            new Arc(0, 2, 4),
            new Arc(1, 3, 3),
            new Arc(2, 3, -2),
            new Arc(1, 4, 6),
            new Arc(3, 4, 2),
            new Arc(4, 5, 1),
            new Arc(2, 5, 10)
        );

        Analysis result = analyze(7, edges, 0);
        System.out.println("Topological order: " + result.topo());
        System.out.println("Shortest 0 -> 5: " + result.shortest()[5]);
        System.out.println("Shortest path: " + shortestPath(result, 5));
        System.out.println("Longest 0 -> 5: " + result.longest()[5]);
        System.out.println("Number of paths 0 -> 5: " + result.ways()[5]);
        System.out.println("Vertex 6 reachable: " + result.reachable()[6]);
        System.out.println("Paths 0 -> 6: " + result.ways()[6]);

        try {
            analyze(2, List.of(
                new Arc(0, 1, 1),
                new Arc(1, 0, 1)
            ), 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("Cycle rejected: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac DagDpDemo.java
java DagDpDemo
~~~

**Exact stdout:**

~~~text
Topological order: [0, 6, 1, 2, 3, 4, 5]
Shortest 0 -> 5: 5
Shortest path: [0, 2, 3, 4, 5]
Longest 0 -> 5: 14
Number of paths 0 -> 5: 4
Vertex 6 reachable: false
Paths 0 -> 6: 0
Cycle rejected: graph is not a DAG
~~~

### Explanation of Engineering Choices

**Whole-graph cycle detection.** Kahn's algorithm runs even on vertices unreachable from the source. If a disconnected component contains a cycle, `topo.size()!=vertices` still detects and rejects it, matching the contract that the input must be a DAG.

**The source does not necessarily have indegree 0.** A query source vertex may have incoming edges from other vertices that the source itself cannot reach. We still initialize `ways[source]=1` to count paths starting at the source; unreachable predecessors contribute nothing. A whole-graph topological order guarantees correct propagation.

**Unreachable vertices do not use default distances.** Java's `shortest` and `longest` arrays default to 0; only indices with `reachable[v]=true` represent valid distances. If `reachable[v]=false`, a 0 in the distance array is **not a path of cost 0**.

**When multiple shortest paths tie in cost**, the code updates the parent only when a candidate is **strictly smaller**. Thus `shortestPath` returns **an arbitrary shortest path** determined by edge traversal order, without guaranteeing fewest edges or lexicographically smallest order. A different tie-breaking rule requires extra criteria.

**With negative edge weights**, `Math.addExact` adds `long` values and throws `ArithmeticException` on overflow. Using `long` does not automatically guarantee exact unbounded results; if a problem's path sums or path counts exceed the `long` range, use `BigInteger` or modular arithmetic as specified.

**The result record** stores all three DP arrays plus `parent` for path reconstruction. Never overwrite `parentShortest` when updating the longest path; those are separate objectives. If longest-path reconstruction is needed, maintain a separate `parentLongest` array and update it only when a strictly better max candidate is found.

**Do not introduce a fixed numeric sentinel instead of reachability** while ignoring addition. For example, `Long.MAX_VALUE + weight` can overflow, and an actual path distance equal to the sentinel creates ambiguity. The `reachable` flag keeps path existence distinct from numeric distance.

## 8. Complexity Analysis

Let \(V=|V|\) be the number of vertices and \(E=|E|\) be the number of edges.

| Step | Time | Space beyond input |
|---|---:|---:|
| Build adjacency list and indegree | \(O(V+E)\) | \(O(V+E)\) |
| Kahn: construct topological order | \(O(V+E)\) | \(O(V)\) for indegree, queue, order |
| Initialize DP arrays | \(O(V)\) | \(O(V)\) |
| Traverse topo, process each edge once | \(O(V+E)\) | \(O(V)\) for DP and parent arrays |
| Reconstruct one path to target | \(O(L)\) with L vertices on path | \(O(L)\) for path list |

Total time:

\[
\boxed{O(V+E)}.
\]

Total space in the demo program, including the adjacency list and results:

\[
\boxed{O(V+E)}.
\]

If the adjacency list is already provided and storing the full topological order/separate result structure is not needed, the **extra** auxiliary space can be just \(O(V)\) for indegree, queue, and state arrays beyond the graph data.

This is the distinct advantage of a DAG: path problems can be solved in a single DP pass without repeated edge-relaxation loops to "converge". However, never claim that DAG DP is always \(O(V+E)\) for **all state types**: that bound holds when each vertex/edge does O(1) work. If each state stores a large set, polynomial, or long distribution, merging states can cost more.

### Path Counts Can Grow Extremely Large

A DAG with many branching and merging layers can have an **exponentially growing number of paths**, even though counting them takes only O(V+E) additions. For exact counts, the result can exceed `long`. Options include:

- Use **BigInteger** if the problem requires exact arbitrary-precision integers.
- Use **modulo M** if the problem asks only for the remainder; perform modular addition and guard against data-type overflow.
- Use `Math.addExact` to detect overflow when `long` is required and no modulo rule applies.

Never assume `long` is large enough for every DAG. With `BigInteger`, time and memory also depend on the bit length of the resulting numbers.

## 9. Critical Path of Dependent Tasks as DAG DP

A practical application closely related to this model is **task scheduling with precedence constraints** (*critical path method* in its simplified form).

Each vertex v is a task with duration \(duration[v]\ge0\); an edge \(u\to v\) means **u must finish before v can start**. Assume:

- Unlimited staff/machines, so independent tasks can run in parallel.
- No waiting time beyond precedence dependencies.
- Tasks are non-preemptive (cannot be interrupted mid-way).

Define:

\[
finish[v]=\text{earliest completion time of task v}.
\]

If v has no predecessors:

\[
finish[v]=duration[v].
\]

If it has predecessors:

\[
\boxed{finish[v]=duration[v]
+\max_{u\to v}finish[u].}
\]

We process tasks in **topological order**. When reaching v, every required `finish[u]` is already computed, so taking the max is exact. The minimum completion time for the **entire project** when all tasks must finish is:

\[
\max_v finish[v].
\]

A path achieving this maximum value can be called a **critical path** in this model: the tasks along that path determine the lower bound on project completion time.

**Do not confuse this with shortest paths on edge-weighted graphs.** Here durations live on **vertices**, and the result must add the current task's duration. You can convert vertex weights to edge weights or write the recurrence directly as above, provided you stay consistent about whether source and target task durations are included.

### Task Example

Tasks A, B, C, D have durations:

| Task | Duration | Predecessors |
|---|---:|---|
| A | 3 | None |
| B | 5 | None |
| C | 4 | A and B |
| D | 2 | C |

Evaluating in order A, B, C, D:

- `finish[A]=3`.
- `finish[B]=5`.
- `finish[C]=4+max(3,5)=9`.
- `finish[D]=2+9=11`.

The project needs at least **11** time units if enough resources exist to run A and B in parallel. The critical path is **B → C → D** with \(5+4+2=11\).

If there are resource constraints (only one machine, limited staff, shift schedules, dedicated rooms), finding an optimal schedule can be much harder; the basic DAG recurrence **does not automatically solve** those resource constraints.

## 10. Counting Shortest Paths Needs a Different State from Counting All Paths

A common mistake is computing `shortest[v]` and then treating `ways[v]` from section 3 as the **number of shortest paths**. That is wrong: `ways` sums **all paths**, including longer ones.

If you need both the shortest distance and the **number of paths achieving that distance**, set `cntMin[s]=1`. When inspecting an edge \(u\to v\) from a reachable u, compute `candidate=distMin[u]+w`.

- If v is **not yet reachable**, or candidate is **strictly less than** the current `distMin[v]`: update `distMin[v]=candidate`, and **set `cntMin[v]=cntMin[u]`**.
- If candidate **equals** the current `distMin[v]`: keep the distance unchanged, and **add `cntMin[u]` to `cntMin[v]`**.
- If candidate is **greater**: ignore it for shortest-path counting.

Example:

~~~text
0 -> 1 (1)
0 -> 2 (1)
1 -> 3 (2)
2 -> 3 (2)
~~~

There are two paths from 0 to 3 with the same total weight **3**: `0→1→3` and `0→2→3`. Because both give candidates equal to the best value, `cntMin[3]=2`. If another branch had a larger total weight, it would still be counted in **total paths**, but not in `cntMin`.

With negative edge weights on a DAG, this rule remains valid because there are no directed cycles and all predecessors are finalized before transitions out of them occur. If parallel edges exist, whether paths are counted by edge or by vertex sequence must be specified separately.

## 11. When Do You Need Reversed Topological Order?

Not every formula on a DAG depends on **predecessors**. Some problems ask for the result of paths **from v to a target t**, which requires states at the **successors** of v.

For example:

\[
bestToTarget[t]=0,
\]

\[
bestToTarget[u]
=\min_{u\to v}
(w(u,v)+bestToTarget[v])
\]

for vertices u that have a path to t, while any u that cannot reach t is marked invalid.

To compute `bestToTarget[u]`, we need `bestToTarget[v]` for vertices appearing **after u**. Therefore, we must traverse the **reversed topological order**: if the topological order is `[0,1,2,3]`, evaluate states in order `[3,2,1,0]`.

An alternative is to **reverse every edge** and solve from a new source t, though reversing edges requires reinterpreting both the recurrence and reachability conditions accurately. Using "reversed topological order" is often simpler when doing DP toward a single target.

**Rule for choosing traversal direction:** if the state at v uses **dp of predecessors**, go in **forward** topological order; if it uses **dp of successors**, go in **reverse** topological order.

## 12. Unreachable States and Edge Cases

DAG algorithms often use a huge value `INF` for shortest paths and `-INF` for longest paths. That approach is convenient, but prone to bugs:

- Computing `INF + weight` overflows or produces bogus results.
- A real path distance may happen to equal the chosen sentinel.
- Failing to check whether `dist[u]` is valid before relaxing edges out of u.
- Initializing longest paths to 0 and accidentally discarding negative-total paths.

The Java code chooses **`reachable[]`** to separate path existence from weight values. Thus **a reachable path of total 0** and **an unreachable vertex** are two distinct states.

| Case | Correct handling |
|---|---|
| Single vertex and no edges | From that vertex to itself: ways=1, min/max distance=0 |
| Vertex unreachable from s | ways=0, reachable=false; do not read min/max as a valid distance |
| Graph with multiple components | Topological order still includes all vertices; DP from s propagates only to vertices reachable from s |
| Source has incoming edges from unreachable component | Can still pick s as query source; unreachable predecessors contribute 0 |
| Multiple parallel edges u→v | If counting paths by **edge**, each edge is a distinct choice |
| Edges with negative weight | Shortest/longest on a DAG still work via topological order, no Dijkstra needed |
| All valid paths to v are negative | longest[v] can be negative; do not replace with default 0 |
| Multiple tied shortest paths | parent records one path; counting all optimal paths requires cntMin |
| Cycle in any component | Kahn processes fewer than V vertices; reject input as not a DAG |
| Self-loop v→v | Counts as a cycle; report error |
| Path count overflows long | Use BigInteger/modulo or report overflow per contract |
| Weight sum overflows long | Detect overflow; do not rely on silent `long` wrapping |

**Note on DFS:** a graph with a cycle can still have finite simple paths; that does not make it a DAG. Counting **simple** paths or finding the longest simple path on a cyclic graph requires different methods and analysis. Never apply topological DP formulas when no topological order exists.

## 13. Common Mistakes

1. **Iterating vertices in numerical order 0,1,2,... and treating that as topological:** wrong whenever an edge goes from a larger index to a smaller one.
2. **Not verifying acyclicity:** a single-pass computation may read incomplete states or miss contributions.
3. **Running topological sort only on the reachable part while claiming whole-graph DAG validation:** cycles in disconnected components can slip through. If the contract requires the whole graph to be a DAG, check the whole graph.
4. **Initializing `ways[v]=1` for all vertices:** this counts paths starting from every vertex, not only from source s; set `ways[s]=1` and all others to 0.
5. **Setting `ways[s]=0` by mistake:** drops the length-0 path, causing all counts from the source to stay 0.
6. **Adding counts from unreachable vertices:** keep `ways[u]=0` and skip invalid distances.
7. **Initializing longest path of every vertex to 0:** produces wrong answers when valid paths have negative total weight.
8. **Using `INF` without guarding additions against `INF`:** can overflow or create fake paths.
9. **Processing outgoing edges of v before all incoming edges to v have contributed:** downstream states receive incomplete values.
10. **Updating v once and marking it "done" on first visit:** v may still have unvisited predecessors; only topological order guarantees readiness.
11. **Counting shortest paths using total `ways[v]`:** those are two different quantities.
12. **When counting shortest paths, forgetting to reset the count when a strictly better distance is found:** retains non-optimal paths in the count.
13. **Using standard Dijkstra on a graph with negative edges:** Dijkstra's invariant breaks; on a DAG, use topological DP for shortest paths.
14. **Assuming longest path on arbitrary graphs is also linear time:** the \(O(V+E)\) bound here relies on the graph being a DAG.
15. **Forgetting that the query source might not have indegree 0:** the query source need not be a topological source of the whole graph.
16. **Claiming topological order is unique:** many DAGs have independent vertices that yield multiple valid orders.
17. **Using one parent array for both min and max:** trace back according to the objective stored.
18. **Ignoring duplicate/parallel edges when counting paths:** clarify whether distinct paths are counted by edge sequence or vertex sequence.
19. **Not checking overflow on path counts and weight sums:** results can fail silently with ordinary addition.
20. **Assuming every DAG DP has only one state per vertex:** some problems must track extra dimensions such as time, step count, resources, or a state set; topological order determines evaluation order, not state dimensionality.

## 14. Practice Exercises and Self-Check Questions

**Exercise 1 — Choosing an order.** Given edges `5→2`, `5→3`, `2→1`, is `1,2,3,5` valid? Give a valid order.

*Answer:* **No**, because 5 must precede 2 and 3, and 2 must precede 1. A valid order is **5,2,3,1** (or **5,3,2,1**).

**Exercise 2 — Counting paths.** Given edges `0→1`, `0→2`, `1→3`, `2→3`, with source 0, compute `ways[3]`.

*Answer:* **2**, from the two paths `0→1→3` and `0→2→3`.

**Exercise 3 — Negative edge.** A DAG has `0→1` weight 5, `0→2` weight 2, and `2→1` weight -4. What is the shortest path from 0 to 1?

*Answer:* **-2** via `0→2→1`, since \(2+(-4)=-2<5\). A DAG allows solving shortest paths with negative weights using topological order.

**Exercise 4 — Negative longest path.** A graph has only one edge `0→1` of weight -7, source 0. What is the exact value of `longest[1]`?

*Answer:* **-7**, not 0. Vertex 1 has a valid path whose total weight is negative.

**Exercise 5 — Unreachable vertex.** In the main example, vertex 6 is isolated. Why is 6 in the topological order while `ways[6]=0`?

*Answer:* Topological order lists **all vertices of the DAG** to respect edge constraints; it does not imply source 0 can reach every vertex. There is no path 0→6, so the path count from 0 to 6 is 0.

**Exercise 6 — Cycles.** If edge `4→1` is added to a graph already containing `1→3→4`, can Kahn's algorithm still compute single-pass DP?

*Answer:* **No**, because it creates a cycle \(1\to3\to4\to1\). Kahn's algorithm will fail to process all vertices and must report that the input is not a DAG.

**Exercise 7 — Path reconstruction.** If two shortest paths to v have the same total weight, how many paths can a single `parent[v]` array reconstruct?

*Answer:* Usually it stores **one** chosen predecessor, so it reconstructs **one** path. Counting or enumerating multiple optimal paths requires additional data and can be expensive relative to the output size.

**Exercise 8 — Critical path.** Task A takes 2, B takes 5, C takes 3, and both A and B must complete before C. With enough resources to run A and B in parallel, what is the earliest project finish time?

*Answer:* \(finish[C]=3+\max(2,5)=\boxed{8}\). Branch B→C is the critical path.

**Exercise 9 — Reverse traversal.** If \(dp[u]\) needs the values of successor vertices v for edges u→v, which topological direction should be used?

*Answer:* **Reversed topological order**, because each v must be computed before u.

## 15. Practical Workflow for New DAG DP Problems

1. **Verify structure:** is the graph directed and guaranteed acyclic? If not, use Kahn/DFS to confirm; never apply topological order blindly to a general graph.
2. **Identify source/target or source/target sets:** is the problem from one vertex, multiple vertices, or over all paths in the graph?
3. **Define states clearly:** what exactly do `ways[v]`, `distMin[v]`, `distMax[v]`, `finish[v]`, or a multi-dimensional state represent?
4. **Fix base cases:** e.g. `ways[source]=1`, `dist[source]=0`, and all other vertices initially **unreachable**.
5. **Write the transition on each edge:** addition, min, max, or a specific combine operation. Check conditions for transitioning from u to v.
6. **Choose topological direction:** predecessor-to-successor transitions → forward topo; using successor results → reverse topo.
7. **Relax edges only from finalized states:** in push-DP, propagate from u only when u's turn arrives in the topological order.
8. **Store reconstruction metadata if paths are needed:** parent for min, parent for max, separate counts for counting problems; never mix objectives.
9. **Handle boundaries and arithmetic:** unreachable vertices, negative weights, parallel edges, ties, overflow, and cycles.
10. **Analyze complexity by state and transition cost:** with one scalar value and O(1) work per edge, DP usually takes \(O(V+E)\) time, and \(O(V+E)\) space if storing the whole graph.

**Takeaway:** The essence of DAG DP is **computing states in an order that respects every dependency**. Sort topologically once, initialize the source and unreachable states properly, and propagate across edges with the appropriate **sum / min / max** operation. Because there are no cycles, predecessors always finish before successors: we can count paths and find shortest/longest paths **in \(O(V+E)\)** when each edge takes O(1) work, even when the graph contains negative edge weights.
