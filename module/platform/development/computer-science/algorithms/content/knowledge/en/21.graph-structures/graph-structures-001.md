# Topological Sorting via Indegree

**Topological sorting** is the process of creating a linear ordering of vertices in a **directed graph** such that **for every directed edge u → v, u appears before v**. This problem arises whenever one task must be completed before another: registering for prerequisite courses, scheduling software builds, executing dependent jobs, ordering data processing steps, and deploying workflow stages.

The algorithm that uses **indegree** is commonly known as **Kahn's algorithm**. The main idea: at each step, pick a vertex that **has no remaining incoming edges from unprocessed vertices**; append that vertex to the result; treat its outgoing edges as removed; and update the indegrees of its destination vertices. If all vertices are processed in the end, we obtain a topological ordering. If vertices remain but **no vertex has indegree 0**, the graph contains a directed cycle and **no full topological ordering exists**.

This lesson focuses on **definitions and existence conditions, dynamic indegree mechanics, BFS/queues, cycle detection, correctness proofs, O(V+E) complexity analysis, multiple valid orderings, choosing the lexicographically smallest ordering using a heap, edge cases, and a Java 17+ implementation**. Terminology and assumptions are introduced from scratch; no other lesson is needed to understand or run the examples.

## 1. Directed Graphs and the Meaning of an Edge

Given a directed graph `G=(V,E)`:

- `V` is the set of vertices, which may represent courses, software packages, tasks, or workflow steps.
- `E` is the set of directed edges. An edge `u → v` means **u must appear before v**.
- With `n=|V|`, the demonstration program numbers vertices from `0` to `n−1`.
- If u is a prerequisite of v, the correct edge direction is `u → v`, **not** `v → u`.

A valid ordering `order=[v0,v1,...,v(n−1)]` must satisfy:

1. It contains **exactly n distinct vertices**, each vertex appearing once.
2. For every edge `u → v`, the position of u in `order` is **smaller than** the position of v.

Verification formula:

```text
position[order[i]] = i

For every edge (u,v) in E:
    position[u] < position[v]
```

Example:

```text
0 ---> 2 ---> 3
 \           ^
  \-> 1 -----|

Edges: (0,2), (0,1), (2,3), (1,3)
```

Both orderings `[0,1,2,3]` and `[0,2,1,3]` are valid. No edge requires 1 to appear before 2 or vice versa, so either relative position is allowed.

**Topological sorting is not sorting by weight, name, or vertex number.** Names and indices may only be used to break ties among multiple equally valid choices, never to violate edge constraints.

### When Does a Topological Ordering Exist?

**A finite directed graph has a full topological ordering if and only if it has no directed cycles**, meaning it is a **DAG** (*directed acyclic graph*).

If there is a cycle:

```text
a -> b -> c -> a
```

a valid ordering would require a before b, b before c, and c before a. These conditions contradict a linear ordering, so no complete result can exist.

Conversely, a non-empty finite DAG always has at least one vertex with no incoming edges. If every vertex had at least one incoming edge, repeatedly following an incoming edge backward from any vertex would, since the number of vertices is finite, repeat a vertex and form a cycle, contradicting the DAG assumption. This is the mathematical foundation of Kahn's algorithm.

## 2. What Is Indegree?

The **indegree** of a vertex v is the number of edges whose destination is v:

```text
indegree[v] = number of edges u -> v in the graph under consideration
```

Example:

```text
0 ---> 2 ---> 3
1 ---------> 3

Edges: (0,2), (2,3), (1,3)

indegree[0]=0
indegree[1]=0
indegree[2]=1
indegree[3]=2
```

Vertices 0 and 1 can be executed immediately because no other vertices need to precede them. Vertex 2 requires processing 0 first. Vertex 3 requires processing **both 1 and 2** first.

**Dynamic indegree, not just initial indegree:** Once a vertex u has been processed, we **logically delete** the edges `u → v` from the remaining graph. For each such edge, decrement:

```text
indegree[v]--
```

When `indegree[v]` drops to **exactly 0**, v has satisfied all its prerequisites in this model and is added to the candidate queue.

**Do not decrement the indegree of u when traversing an edge u→v.** The affected vertex is the **destination v**, because we have removed one requirement for v.

### What Does Indegree Equal to 0 Mean?

At the start of the algorithm, `indegree[v]=0` means v has no incoming edges in the original graph. In later steps, `indegree[v]=0` means **there are no remaining incoming edges from unprocessed vertices**. It does **not** mean v never had predecessors; its predecessors may already have been removed from the graph.

A vertex that has been removed is considered processed, so it is never added to the queue again.

## 3. Kahn's Algorithm Step by Step

The algorithm consists of four phases:

1. **Build the outgoing adjacency list and count initial indegrees.**
2. **Enqueue all vertices with indegree=0.**
3. **Loop:** Dequeue a vertex, append it to the result, and decrement the indegree of each vertex at the end of its outgoing edges; when a vertex's indegree becomes 0, enqueue it.
4. **Check the number of processed vertices.** If equal to n → a topological ordering exists; if fewer than n → a cycle exists.

Pseudocode:

```text
TOPOLOGICAL-SORT(n, edges):
    adjacency = list of vertices v with edge u -> v
    indegree[0..n-1] = 0

    for each (u,v) in edges:
        adjacency[u].add(v)
        indegree[v] += 1

    ready = empty FIFO queue
    for v = 0..n-1:
        if indegree[v] == 0:
            ready.add(v)

    order = empty list

    while ready is not empty:
        u = ready.remove()
        order.add(u)

        for each v in adjacency[u]:
            indegree[v] -= 1
            if indegree[v] == 0:
                ready.add(v)

    if order.size == n:
        return DAG, order
    else:
        return CYCLE_DETECTED, partial_order=order
```

**The cycle detection signal is the number of dequeued vertices**, not a remaining edge count that could be miscounted, nor a single BFS branch ending early.

When vertices remain yet there are no indegree-0 candidates, a cycle lies in the unprocessed portion of the graph. The `order` result at that point is only the **processed prefix**, **not a topological ordering of the entire graph**.

### Why Don't We Need to Actually Delete Edges from the Adjacency List?

In code, when processing an edge u→v, we execute `indegree[v]--`. Thus, the count of remaining incoming edges is accurately updated without removing elements from the adjacency list. The adjacency list stays intact so its edges are traversed exactly once when u is dequeued.

This is an example of **simulating deletion with counters**. Thinking in terms of "deleting edges" helps understand the algorithm, while the actual implementation primarily mutates the `indegree` array.

## 4. Tracing a Multi-Branch DAG

Consider a six-vertex graph with the following edges:

```text
5 -> 2
5 -> 0
4 -> 0
4 -> 1
2 -> 3
3 -> 1
```

Initial indegrees:

| Vertex | 0 | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| indegree | 2 | 2 | 1 | 1 | 0 | 0 |

Initially, two vertices are ready: **4 and 5**. With a FIFO queue initialized by iterating indices 0..5, the initial queue is `[4,5]`.

Trace following the exact listed edge order:

| Step | Dequeued | Indegree updates | Queue after step | Result |
| ---: | ---: | --- | --- | --- |
| 1 | 4 | indegree[0]:2→1; indegree[1]:2→1 | [5] | [4] |
| 2 | 5 | indegree[2]:1→0; indegree[0]:1→0 | [2,0] | [4,5] |
| 3 | 2 | indegree[3]:1→0 | [0,3] | [4,5,2] |
| 4 | 0 | No outgoing edges | [3] | [4,5,2,0] |
| 5 | 3 | indegree[1]:1→0 | [1] | [4,5,2,0,3] |
| 6 | 1 | No outgoing edges | [] | [4,5,2,0,3,1] |

FIFO result:

```text
[4, 5, 2, 0, 3, 1]
```

Check every edge:

```text
5 before 2 and 0
4 before 0 and 1
2 before 3
3 before 1
```

All hold true.

### Why Doesn't There Need to Be a Unique Result?

At step 2, both 2 and 0 appear in the queue simultaneously; these two vertices have no relative ordering constraint between them. Choosing 0 before 2 still yields a valid ordering:

```text
[4, 5, 0, 2, 3, 1]
```

**Topological sorting can have multiple valid answers.** Unless a problem asks for the lexicographically smallest ordering, a result should not be judged wrong merely because it differs from a single example's list.

## 5. Why Is This Algorithm Sometimes Called BFS?

Kahn's algorithm is often written with a **queue**, so many references place it alongside BFS or call it "BFS-based topological sort." However, its goal is not to compute shortest distances or visit vertices in order of distance from a single source.

Differences:

| Aspect | Traditional BFS | Indegree-based Kahn |
| --- | --- | --- |
| Enqueue criterion | Discovered for the first time from the current vertex | **All unprocessed predecessors have been released**, indegree equals 0 |
| Initialization | Usually from one source s | **All vertices with indegree 0**, possibly multiple sources |
| Result | Visitation order, BFS distances/layers | **An ordering consistent with all edges** |
| DAG required? | No | Yes, to complete all vertices |
| Update mechanism | Visited state | **Decrement destination vertex's indegree** |

A vertex with multiple predecessors **is not enqueued merely because it was seen from its first predecessor**. It must wait until **all remaining incoming edges** have been reduced to 0.

Example:

```text
0 -> 3
1 -> 3
2 -> 3
```

Vertex 3 cannot be enqueued right after processing 0, because conditions 1 and 2 are not yet complete. The indegree of 3 goes from 3 down to 2, then 1, then 0; **only when it reaches 0** is it added to the queue.

## 6. O(V+E) Complexity Using an Adjacency List

Let n=|V| and m=|E|:

- Creating an adjacency list of n empty lists: **O(n)**.
- Iterating over m edges to populate the adjacency list and increment indegrees: **O(m)**.
- Scanning n vertices to initialize the queue: **O(n)**.
- Each vertex is added to the queue **at most once**, because indegree only decreases and reaches 0 at most once: **O(n)** total enqueue/dequeue operations.
- Each edge u→v is traversed exactly once when u is dequeued: **O(m)** total indegree decrements.

Therefore:

```text
Time:   O(V + E)
Memory: O(V + E)
```

Memory includes the O(V+E) adjacency list, O(V) indegree array, O(V) queue, and O(V) result array. The demo code also keeps an O(V) processed-vertex flag array to print the list of unresolved vertices.

**Condition for the linear bound:** Dequeuing an element from the FIFO queue must take O(1) amortized/structure-appropriate time. In Java, use `ArrayDeque<Integer>` for two-ended operations. Using `ArrayList.remove(0)` shifts elements on every front removal in O(V), breaking the O(V+E) guarantee.

If an n×n **adjacency matrix** is used and each dequeue scans all n possible outgoing edges, the runtime becomes **O(n²)** even on very sparse graphs. For sparse graphs, an adjacency list is generally preferable.

### What Does "Linear" Mean for Dense Graphs?

For a simple directed graph, m can approach n(n−1), so O(V+E) becomes equivalent to O(n²) on very dense graphs. That is still **linear in the size of the adjacency-list representation**, since the input itself already contains Θ(n²) edges.

## 7. Cycle Detection via Processed Vertex Count

If `order.length == n`, every vertex was dequeued, and a complete ordering exists.

If `order.length < n`, unprocessed vertices remain even though the queue is empty. In the remaining graph, every vertex has at least one incoming edge from another unprocessed vertex; if any vertex had indegree=0, it would have been enqueued. A finite directed graph in which every vertex has indegree at least one **must contain a cycle**. Hence no full topological ordering can exist.

Three-vertex cycle example:

```text
0 -> 1 -> 2 -> 0

indegree = [1,1,1]
initial ready = []
order = []
processed count = 0 < 3
=> cycle exists, no full topological order.
```

### Partial Progress Despite a Cycle

Consider:

```text
0 -> 1
1 -> 2
2 -> 1
2 -> 3
```

Vertex 0 has indegree 0, so it is processed first. However, vertices 1 and 2 form the cycle 1→2→1. Vertex 3 receives an edge from 2, so it cannot be processed either.

Kahn returns:

```text
partial order = [0]
unresolved    = [1,2,3]
dag           = false
```

**Important note:** Vertex 3 in the `unresolved` list **is not part of the cycle 1↔2**; it is merely blocked by the cycle. Therefore, **the list of unresolved vertices is not the exact set of vertices belonging to cycles**.

To list a specific cycle, an additional cycle-tracing algorithm is needed (such as three-color DFS or strongly connected components), or separate processing of the incomplete subgraph. Basic Kahn tells **whether a cycle exists**, without directly providing a cycle witness as a vertex sequence.

### A Self-Loop Is a Cycle

An edge `u→u` forms a cycle of length 1. If self-loops are kept in the input, `indegree[u]` is incremented by 1 and cannot drop to 0 before u is processed; yet u cannot be processed while its indegree>0. Kahn correctly detects that no full topological order exists.

Thus the sample code **allows self-loops as valid directed-graph input edges** and returns `dag=false`, rather than treating them as a formatting error. This is a deliberate, tested API choice.

## 8. When Is the Topological Ordering Unique?

Assume the graph has already been confirmed to be a **DAG**. Consider the number of ready choices at each step of Kahn's algorithm.

- If **at every step** the queue contains **exactly one vertex**, the choice is always forced, so the topological order is **unique**.
- If **at some step** the queue contains **at least two** distinct vertices u,v, both currently have indegree=0. We can choose u before v or v before u, and then complete the DAG into a valid topological ordering. Thus **at least two** distinct topological orderings exist.

Criterion:

```text
unique = DAG && (number of ready vertices at every step == 1)
```

All it takes is one boolean variable:

```java
boolean forcedAtEveryStep = true;

while (!ready.isEmpty()) {
    if (ready.size() > 1) {
        forcedAtEveryStep = false;
    }
    int u = ready.remove();
    // Process outgoing edges...
}
```

If the algorithm finishes with `processed<n`, the question "unique topological order" cannot be true because **no full topological ordering exists at all**. The code returns `unique=false` in this case.

### Why Does Swapping Two Candidates Cause No Error?

If u and v both have indegree=0 in the unprocessed portion of the graph:

- There cannot be a direct edge u→v, otherwise `indegree[v]>0`.
- Similarly, there cannot be a direct edge v→u.
- Nor can there be a directed path u⇝v or v⇝u through unprocessed vertices, otherwise the target vertex would have an unprocessed predecessor.

Hence they do not constrain each other's order. Choosing one first does not cause the other to lose readiness, because operations only **decrement** indegree. After choosing both, the rest of the DAG can still be completed. The two choices lead to two distinct orderings.

**Note on counting queue size:** Check the queue size **right before removing u**, not after removing and updating. That is the exact moment showing how many valid choices are currently available.

## 9. Finding the Lexicographically Smallest Ordering Using a Priority Queue

In many programming problems, if multiple topological orderings exist, the requirement is to return the **lexicographically smallest order**. With vertices numbered 0..n−1, at each step we must pick the **vertex with the smallest index among those currently ready**.

Approach:

- Keep the same indegree array and adjacency list.
- Replace the `FIFO queue` with a **min-heap/priority queue**.
- Repeatedly extract the smallest vertex from the heap, then update outgoing edges as before.

In Java:

```java
Queue<Integer> ready = new PriorityQueue<>();
```

**Why greedily picking the smallest vertex is correct:** At any moment, the vertices with indegree=0 are **precisely the vertices that can appear next** in a topological ordering of the remaining graph. To obtain the lexicographically smallest sequence, the current position must take the smallest value among valid choices. After choosing it, solve the same problem on the remaining graph.

On the six-vertex example from Section 4:

```text
FIFO:
[4,5,2,0,3,1]

Min-heap:
[4,5,0,2,3,1]
```

At one point, both 0 and 2 have indegree=0; the min-heap prioritizes 0 even though 2 entered the ready set earlier.

### Heap Cost

Each vertex enters the heap at most once and is removed at most once. Each heap operation takes O(log V), and each edge is still traversed once. Therefore:

```text
FIFO Kahn:     O(V + E) time
Min-heap Kahn: O(V + E + V log V) time

Memory both:   O(V + E)
```

One can write the looser bound `O((V+E) log V)`, but `O(V+E+VlogV)` makes clear that **there is no separate heap operation per edge**; a heap operation occurs only when a vertex transitions to indegree=0.

A min-heap does not alter the **existence or uniqueness** of the topological order. It merely selects the smallest representative when multiple answers exist.

## 10. Three Common Graph Representations

### 10.1. Edge List

Input may look like:

```text
n = 4
edges = [(0,1),(0,2),(1,3),(2,3)]
```

Convenient for reading input, validating pairs, and building other structures. However, scanning the **entire edge list** to find all edges from vertex u on each step can take O(VE), losing linear time.

### 10.2. Adjacency List

```text
out[0] = [1,2]
out[1] = [3]
out[2] = [3]
out[3] = []
```

Kahn's algorithm should use this representation: when dequeuing u, iterate directly over outgoing edges from u. Building the adjacency list once from an edge list costs O(V+E).

### 10.3. Adjacency Matrix

A matrix `adj[u][v]` indicates whether edge u→v exists. Suitable for small/dense graphs or fast edge-existence queries, but consumes O(V²) memory. With a matrix, scanning an entire row to find neighbors takes O(V) per vertex.

**Note on duplicate edges:** If the input list has two identical entries (0,1), that may be interpreted as **two parallel edges** in a directed multigraph. The program in Section 13 **preserves duplicate edges**: each copy increments `indegree[1]` once and decrements it once when 0 is processed. The ordering constraint u before v is unchanged, as both copies impose the same ordering constraint.

If you choose to normalize into a simple graph, deduplicate edges **before both** counting indegrees and building the adjacency list. Never deduplicate in one step while keeping duplicates in the other; otherwise the indegree counter will never match the number of edges actually traversed.

## 11. Indegree Updates on an Example with Parallel Edges

Consider:

```text
Edges:
0 -> 1
0 -> 1   (second edge between the same pair of vertices)
1 -> 2

indegree[0] = 0
indegree[1] = 2
indegree[2] = 1
```

Initial queue [0]. Processing 0:

```text
First edge 0->1:  indegree[1] 2 -> 1
Second edge 0->1: indegree[1] 1 -> 0
=> only now is 1 added to the queue.
```

Processing 1 lowers `indegree[2]` from 1 to 0, and then 2 is processed. The topological order remains:

```text
[0,1,2]
```

**Common bug:** Counting `indegree[1]=2` while `adjacency[0]` was deduplicated to contain 1 only once, and then decrementing only once. Then `indegree[1]` stays at 1, the queue empties, and the algorithm **falsely reports a cycle** even though the graph is acyclic.

### Why Enqueue When Indegree Equals **Exactly 0**, Not Less Than or Equal to 0?

With consistently constructed data, indegree can never become negative. A vertex should be enqueued only when the final decrement changes its indegree from 1 to 0. If code accidentally decrements more times than the initial edge count, a `<=0` check can mask the bug and enqueue duplicates. Use `==0`, while maintaining the invariant of updating once per edge.

## 12. Correctness Proof of Kahn's Algorithm

### 12.1. Invariant of the Indegree Array

After having removed a set of vertices S:

> For every unprocessed vertex v, `indegree[v]` equals the **number of edges from unprocessed vertices to v**; parallel edges are counted by multiplicity if the input allows multigraphs.

**Base case:** S is empty; the array is counted across the entire edge list, so the invariant holds.

**Maintenance step:** Dequeue u from the queue. Since u has indegree=0, there are no remaining edges from other unprocessed vertices into u. We mark u as processed and decrement `indegree[v]` once for **each edge u→v**. This is the exact number of edges that just ceased to originate from an unprocessed vertex. Other vertices are unaffected. Thus the invariant continues to hold.

**Corollary:** A vertex v is enqueued if and only if it has no remaining unprocessed predecessors, meaning it can safely appear next in a topological ordering.

### 12.2. The Generated Ordering Violates No Edge

Suppose the algorithm dequeues u and later dequeues v, or vice versa, and there is an edge u→v. While u has not been dequeued, `indegree[v]` still counts this edge, so v **cannot** have indegree=0. Thus v cannot be dequeued **before u**. Only after u is processed is that edge subtracted from `indegree[v]`.

Therefore, for every edge u→v between two vertices in the full result, u always appears before v. If all n vertices are processed, the sequence also contains each vertex exactly once, so it is a valid topological ordering.

### 12.3. If the Queue Empties Before n Vertices, a Cycle Must Exist

When the queue is empty while unprocessed vertices remain, by the invariant every remaining vertex has at least one incoming edge from an unprocessed vertex. Pick any remaining vertex and repeatedly trace backward along incoming edges in the remaining graph.

Since the vertex set is finite, tracing backward indefinitely must repeat a vertex, meaning a directed cycle exists. Hence the graph is not a DAG and has no full topological ordering.

Conversely, a non-empty finite DAG always has an indegree-0 vertex; after removing it, the remainder is still a DAG, so another indegree-0 vertex exists if vertices remain. Thus Kahn's algorithm processes all vertices of any DAG.

### 12.4. Termination

Each loop iteration removes and marks one additional unprocessed vertex. A vertex is enqueued only when its indegree drops to 0; indegrees only decrease, and no edge returns a processed vertex to the queue. The number of dequeues is at most n. Each adjacency list is finite, so the algorithm is guaranteed to terminate.

Correctness does not depend on choosing FIFO vs. min-heap; the two structures only change **which indegree=0 vertex is picked first**, leaving the invariant unchanged.

## 13. Complete Java 17+ Program

The program uses an **adjacency list** and supports two strategies:

- **FIFO** using `ArrayDeque<Integer>`, total time O(V+E).
- **LEXICOGRAPHIC** using `PriorityQueue<Integer>`, choosing the smallest vertex index in the ready set, total time O(V+E+VlogV).

The result is a record:

```text
Result(
    dag,        // true when a full topological order exists
    order,      // topological order if dag, or prefix only if cyclic
    unique,     // true if DAG and only one topological order exists
    unresolved  // vertices not processed when a cycle exists
)
```

**Caution:** `unresolved` may include vertices **blocked downstream of a cycle**, not all of which lie on a cycle.

### Input Validation Policy

- `vertexCount≥0`; if 0, the empty ordering is valid and unique.
- Each edge is an array with exactly **two endpoints**; endpoint indices lie in 0..n−1.
- The graph is **directed**; only edge u→v is added, never v→u automatically.
- Self-loops and duplicate edges are allowed, as the algorithm handles them cleanly: self-loops cause a cycle; duplicate edges are counted/decremented the same number of times.
- Does not mutate the input array. All indegree counters are freshly allocated per call, so the method can be re-run on the same input.

Save as **`KahnIndegreeTopologicalDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.Queue;

public class KahnIndegreeTopologicalDemo {
    enum Strategy {
        FIFO, LEXICOGRAPHIC
    }

    record Result(boolean dag,
                  int[] order,
                  boolean unique,
                  int[] unresolved) {}

    static Result sort(
            int vertexCount, int[][] edges, Strategy strategy) {
        if (vertexCount < 0) {
            throw new IllegalArgumentException(
                    "vertexCount must be nonnegative");
        }
        Objects.requireNonNull(edges, "edges must not be null");
        Objects.requireNonNull(strategy, "strategy must not be null");

        int n = vertexCount;
        List<List<Integer>> outgoing = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            outgoing.add(new ArrayList<>());
        }

        int[] indegree = new int[n];
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException(
                        "each edge must have two endpoints");
            }
            int u = edge[0];
            int v = edge[1];
            if (u < 0 || u >= n || v < 0 || v >= n) {
                throw new IllegalArgumentException(
                        "vertex index out of range");
            }

            // Directed: only add u -> v.
            // Duplicate edges are counted and processed each time.
            outgoing.get(u).add(v);
            indegree[v]++;
        }

        Queue<Integer> ready =
                strategy == Strategy.FIFO
                        ? new ArrayDeque<>()
                        : new PriorityQueue<>();

        // Iterate indices in ascending order for deterministic FIFO
        // output on a given fixed-order input.
        for (int v = 0; v < n; v++) {
            if (indegree[v] == 0) {
                ready.add(v);
            }
        }

        int[] all = new int[n];
        boolean[] processed = new boolean[n];
        int count = 0;
        boolean forcedAtEveryStep = true;

        while (!ready.isEmpty()) {
            if (ready.size() > 1) {
                forcedAtEveryStep = false;
            }

            int u = ready.remove();
            processed[u] = true;
            all[count++] = u;

            for (int v : outgoing.get(u)) {
                indegree[v]--;
                if (indegree[v] == 0) {
                    ready.add(v);
                }
            }
        }

        boolean dag = count == n;
        int[] order = Arrays.copyOf(all, count);

        int[] unresolved = new int[n - count];
        int index = 0;
        for (int v = 0; v < n; v++) {
            if (!processed[v]) {
                unresolved[index++] = v;
            }
        }

        return new Result(
                dag, order,
                dag && forcedAtEveryStep,
                unresolved);
    }

    // Independently checks the conditions of a FULL TOPO ORDER.
    // Does not treat a prefix when a cycle exists as a valid answer.
    static boolean validFullOrder(
            int vertexCount, int[][] edges, int[] order) {
        if (order.length != vertexCount) {
            return false;
        }

        int[] position = new int[vertexCount];
        Arrays.fill(position, -1);

        for (int i = 0; i < order.length; i++) {
            int v = order[i];
            if (v < 0 || v >= vertexCount
                    || position[v] != -1) {
                return false;
            }
            position[v] = i;
        }

        for (int[] edge : edges) {
            if (position[edge[0]] >= position[edge[1]]) {
                return false;
            }
        }
        return true;
    }

    static void show(String label, int vertices, int[][] edges) {
        Result fifo = sort(vertices, edges, Strategy.FIFO);
        Result lex = sort(vertices, edges, Strategy.LEXICOGRAPHIC);

        if (fifo.dag() != lex.dag()
                || fifo.unique() != lex.unique()
                || !Arrays.equals(
                        fifo.unresolved(), lex.unresolved())
                || (fifo.dag()
                    && (!validFullOrder(
                              vertices, edges, fifo.order())
                        || !validFullOrder(
                              vertices, edges, lex.order())))) {
            throw new AssertionError(
                    "invalid or inconsistent Kahn results");
        }

        System.out.println(label
                + ": dag=" + fifo.dag()
                + ", fifo=" + Arrays.toString(fifo.order())
                + ", lex=" + Arrays.toString(lex.order())
                + ", unique=" + fifo.unique()
                + ", unresolved="
                + Arrays.toString(fifo.unresolved()));
    }

    public static void main(String[] args) {
        show("Classic DAG", 6, new int[][]{
                {5, 2}, {5, 0}, {4, 0}, {4, 1},
                {2, 3}, {3, 1}
        });

        show("Chain", 5, new int[][]{
                {0, 1}, {1, 2}, {2, 3}, {3, 4}
        });

        show("Diamond", 4, new int[][]{
                {0, 1}, {0, 2}, {1, 3}, {2, 3}
        });

        show("Disconnected", 5, new int[][]{
                {0, 1}, {2, 3}
        });

        show("Parallel edges", 3, new int[][]{
                {0, 1}, {0, 1}, {1, 2}
        });

        show("Simple cycle", 3, new int[][]{
                {0, 1}, {1, 2}, {2, 0}
        });

        show("Cycle downstream", 4, new int[][]{
                {0, 1}, {1, 2}, {2, 1}, {2, 3}
        });

        show("Self-loop", 3, new int[][]{
                {0, 1}, {1, 1}, {1, 2}
        });

        show("No edges", 3, new int[0][]);
        show("Single", 1, new int[0][]);
        show("Empty", 0, new int[0][]);

        show("Two sources", 4, new int[][]{
                {0, 2}, {1, 2}, {2, 3}
        });

        try {
            sort(-1, new int[0][], Strategy.FIFO);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad count: " + ex.getMessage());
        }

        try {
            sort(3, new int[][]{{0, 3}}, Strategy.FIFO);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad endpoint: " + ex.getMessage());
        }

        try {
            sort(2, new int[][]{{0}}, Strategy.FIFO);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad shape: " + ex.getMessage());
        }
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac KahnIndegreeTopologicalDemo.java
java KahnIndegreeTopologicalDemo
```

**Exact stdout:**

```text
Classic DAG: dag=true, fifo=[4, 5, 2, 0, 3, 1], lex=[4, 5, 0, 2, 3, 1], unique=false, unresolved=[]
Chain: dag=true, fifo=[0, 1, 2, 3, 4], lex=[0, 1, 2, 3, 4], unique=true, unresolved=[]
Diamond: dag=true, fifo=[0, 1, 2, 3], lex=[0, 1, 2, 3], unique=false, unresolved=[]
Disconnected: dag=true, fifo=[0, 2, 4, 1, 3], lex=[0, 1, 2, 3, 4], unique=false, unresolved=[]
Parallel edges: dag=true, fifo=[0, 1, 2], lex=[0, 1, 2], unique=true, unresolved=[]
Simple cycle: dag=false, fifo=[], lex=[], unique=false, unresolved=[0, 1, 2]
Cycle downstream: dag=false, fifo=[0], lex=[0], unique=false, unresolved=[1, 2, 3]
Self-loop: dag=false, fifo=[0], lex=[0], unique=false, unresolved=[1, 2]
No edges: dag=true, fifo=[0, 1, 2], lex=[0, 1, 2], unique=false, unresolved=[]
Single: dag=true, fifo=[0], lex=[0], unique=true, unresolved=[]
Empty: dag=true, fifo=[], lex=[], unique=true, unresolved=[]
Two sources: dag=true, fifo=[0, 1, 2, 3], lex=[0, 1, 2, 3], unique=false, unresolved=[]
Bad count: vertexCount must be nonnegative
Bad endpoint: vertex index out of range
Bad shape: each edge must have two endpoints
```

### Interpreting Key Test Cases

**Classic DAG:** FIFO enqueues vertex 2 before vertex 0, so it dequeues 2 before 0. Min-heap picks 0 before 2 because 0 is smaller; both orderings satisfy every edge. The topological order is not unique.

**Chain:** Edges `0→1→2→3→4` form a forced dependency chain. At every step there is only one vertex with indegree=0, so `unique=true`.

**Diamond:** 0 must come before 1 and 2; both 1 and 2 must come before 3. Vertices 1 and 2 have no relative ordering constraint, so `unique=false` even though FIFO and heap happen to print the same sequence.

**Disconnected:** There are two components 0→1, 2→3 and an isolated vertex 4. FIFO selects from the queue by enqueue time, producing `[0,2,4,1,3]`; heap always takes the smallest available, giving `[0,1,2,3,4]`.

**Parallel edges:** Both edges 0→1 are counted twice and then removed when 0 is processed. The result is still the unique topological order 0,1,2.

**Simple cycle:** No vertex has indegree=0 initially. The queue is empty and no vertex is processed.

**Cycle downstream:** Vertex 0 is processed before stopping; 1 and 2 belong to the cycle, while 3 is only **dependent on the cycle**, not necessarily part of the cycle itself.

**Self-loop:** Vertex 1 has self-edge 1→1, so it can never release its own indegree. Vertex 2 is blocked by vertex 1.

**No edges:** There are n=3 independent vertices. Every permutation is valid, so the topological order is **not unique**, even though both strategies happen to pick `[0,1,2]`.

**Single/Empty:** A one-vertex graph and an empty graph have exactly one valid complete ordering by convention, `[0]` and `[]` respectively.

**Two sources:** Both vertices 0 and 1 are sources for vertex 2. Either 0 or 1 can be chosen first; `unique=false`.

**Bad count/endpoint/shape:** Illustrates validation for negative vertex counts, out-of-range vertices, and edges lacking two endpoints. These are **data errors**, distinct from a valid graph that contains a cycle.

## 14. Practical Extensions

### 14.1. Scheduling Prerequisite Courses

Treat each course as a vertex; if A must be taken before B, add edge A→B. Kahn returns a course registration order guaranteeing all prerequisites are completed before dependent courses.

If the queue contains multiple courses, it means multiple courses are eligible to be taken next. This does **not** mean all of them must be taken in the same semester; if there is a per-semester course cap or resource cost, an additional scheduling algorithm is needed.

If there is a prerequisite cycle, e.g. A→B→C→A, the curriculum is infeasible under those constraints; a partially sorted prefix must not be used as evidence that the full program can be completed.

### 14.2. Build Dependencies

If library package L must be built before application A, add edge L→A. Kahn finds a valid build order. When multiple vertices have indegree=0, independent tasks can run in parallel provided there are no resource conflicts outside the dependency graph.

**Be careful when modeling:** Topological sort only expresses dependency constraints. It **does not automatically handle** CPU limits, concurrency caps, task durations, or shared resources. Those factors may require additional scheduling algorithms.

### 14.3. Assigning Earliest Processing Levels to Each Vertex

In a DAG, the topological ordering just found can be used to compute the **longest path length in edge count from any source**, equivalent to the "earliest dependency layer" if each edge takes one unit of time:

```text
level[v] = 0 initially for all v

Iterate u in topological order:
    for each edge u -> v:
        level[v] = max(level[v], level[u] + 1)
```

In a DAG, every predecessor u of v is processed before v, so the values are accurate. A source vertex has level 0; a vertex reachable only after a three-edge chain has level at least 3.

**Do not use this formula as a valid result if topological sort reports a cycle.** In that case no full dependency ordering exists, and the notion of finite progressive levels under cyclic constraints ceases to be straightforward.

### 14.4. Counting the Number of Topological Orderings

Knowing multiple orderings exist does not mean it is easy to **count** them exactly. Standard Kahn only finds **one** ordering, or uses queue size to detect **uniqueness**.

For small n, subset DP can be used:

```text
ways[mask] = number of ways to order vertices already in mask

ways[0] = 1

Pick v not in mask with all predecessors of v already in mask:
    ways[mask | (1 << v)] += ways[mask]
```

If all masks and conditions are checked properly, complexity grows as 2ⁿ (usually with an extra factor of n), no longer linear in V+E. If only a single topological order is needed, do not use this much more expensive method.

### 14.5. Handling Multiple DAGs on the Same Vertices

In some applications, a topological sort is needed again whenever a few edges change. Re-running Kahn from scratch in O(V+E) is simple and easy to verify. Techniques exist to **maintain a dynamic topological order**, but updating one edge can shift the positions of many vertices and requires more complex data structures.

The Java program here builds a **fresh indegree array on each call**, without mutating the input graph object. This avoids a common bug: running Kahn once reduces all indegrees to 0, and running it a second time on the **destroyed array** yields unreliable results.

## 15. When to Use Kahn vs. DFS Topological Sort?

Two common fundamental approaches exist:

| Aspect | Kahn (indegree) | DFS topological sort |
| --- | --- | --- |
| Idea | Repeatedly remove vertices with indegree 0 | Append vertex **after** exploring all outgoing edges, then reverse |
| Cycle detection | Number of dequeued vertices is **less than n** | Encounter an edge back to a vertex **currently on the DFS stack** |
| Main structures | Indegree + queue/heap + adjacency | Adjacency + 3 states or DFS stack |
| Linear complexity | O(V+E) with queue | O(V+E) |
| Convenient property | Clearly shows tasks currently ready to run | Easy to trace a cycle using the stack when implemented properly |
| Common limitation | Does not directly return the sequence of vertices forming a cycle | Recursion can overflow the stack on very long paths unless iterative DFS is used |

**Do not use a naive "mark visited then reverse finish order" DFS without back-edge detection.** On cyclic graphs, reversing DFS completion order can print a plausible-looking sequence that fails to satisfy all edges. When a full-graph topological order is required, both Kahn and DFS must **detect and handle cycles**.

Kahn maps naturally to a ready-task queue; DFS fits well when already using a depth-first traversal framework or when needing to trace a concrete cycle. Both are correct on DAGs when fully implemented.

## 16. Common Pitfalls

1. **Using an undirected graph instead of a directed one.** Turning each edge into two directions creates length-2 cycles and fails to represent prerequisites.
2. **Reversing edge direction.** If A must precede B, the edge must be A→B, not B→A.
3. **Counting initial indegrees without decrementing after processing.** Dependent vertices are never released.
4. **Decrementing the indegree of source u instead of destination v.** Corrupts the remaining predecessor count of v.
5. **Enqueueing v the first time one predecessor is processed.** Must wait until **all** remaining incoming edges are eliminated.
6. **Enqueueing when `indegree <= 0` instead of `== 0`.** Can mask undercounting/over-decrementing bugs and enqueue duplicates.
7. **Adding the same vertex to the queue multiple times.** Each vertex should be enqueued only when its indegree drops from 1 to 0, or initially if 0.
8. **Failing to check the processed vertex count.** Returning a partial prefix on a cycle and mistaking it for a complete answer.
9. **Assuming every unresolved vertex lies on a cycle.** Unresolved vertices can include nodes downstream of a cycle.
10. **Failing to handle self-loops.** Edge u→u is a cycle and must trigger non-DAG detection.
11. **Inconsistent duplicate-edge handling.** Keeping duplicates during counting while deduplicating in the adjacency list breaks indegree alignment.
12. **Assuming disconnected graphs have no topological order.** All components and isolated vertices can be ordered.
13. **Assuming every DAG has only one topological order.** Whenever two sources exist simultaneously, at least two orderings exist.
14. **Mistaking FIFO for lexicographically smallest.** FIFO depends on enqueue timing and adjacency list order; a min-heap is required for lexicographically smallest.
15. **Using a heap while still claiming O(V+E) for that code.** A heap adds O(VlogV) overhead.
16. **Using `ArrayList.remove(0)` instead of an O(1) queue.** Shifting trailing elements breaks linear time.
17. **Failing to seed all initial sources into the queue.** Leaves out independent components/vertices.
18. **Marking visited too early like standard BFS.** Kahn uses indegree to decide readiness, not "neighbor already seen."
19. **Computing path lengths on an unverified topological order.** When a cycle exists, no full ordering exists.
20. **Reading 1-based vertices directly into 0-based arrays.** Conventions must be converted consistently.
21. **Accessing vertex indices outside `[0,n−1]`.** Validate bounds before adding edges.
22. **Treating an empty initial queue on an empty graph as an error.** For n=0, `order=[]` is a valid topological order.
23. **Claiming n=1 always has a topological order.** If the single vertex has a self-loop, a cycle exists and no topological order exists.
24. **Checking edge positions without verifying `order` is a full permutation of n vertices.** A sequence missing vertices may satisfy some position checks without being a topological order.
25. **Misreporting uniqueness when a cycle exists.** Without a full topological order, `unique=true` cannot be reported.
26. **Confusing parallel edges with a cycle.** Two u→v edges in the same direction do not form a cycle; only a backward edge v→u can create one.
27. **Using an adjacency matrix while claiming O(V+E) space.** A matrix always uses O(V²) space.
28. **Forgetting that a PQ only changes selection policy, not the correctness of indegree decrements.**
29. **Treating a topological order as an optimal execution schedule.** Topological order only guarantees prerequisites, ignoring resources and durations.
30. **Equating vertex numbers with domain priority.** Colors/names/indices are only tie-breakers if requested by the specification.
31. **Reusing mutated indegree arrays across runs.** A consumed indegree array no longer holds initial indegrees.
32. **Treating a queue holding two vertices as an error.** That is completely normal on a DAG with multiple valid orderings.

## 17. Self-Check Exercises with Answers

**Exercise 1.** Give the exact definition of a topological ordering.

**Answer:** A full permutation of all vertices of a directed graph such that for every edge u→v, u appears before v. It exists if and only if the graph has no directed cycles.

**Exercise 2.** Why does Kahn's algorithm pick an indegree=0 vertex at each step?

**Answer:** That vertex has no remaining unprocessed predecessors, so it can appear next without violating any edge. After removing it, we decrement the indegree of destinations along its outgoing edges.

**Exercise 3.** Given edges (0,2), (1,2), (2,3), what are the indegrees of vertices 0..3?

**Answer:** `[0,0,2,1]`. The initial queue has 0 and 1; vertex 2 becomes ready only after both 0 and 1 are processed.

**Exercise 4.** Give a topological ordering for the six-vertex DAG in Section 4.

**Answer:** Either `[4,5,2,0,3,1]` or `[4,5,0,2,3,1]` is valid. Verify all six given edges.

**Exercise 5.** If a graph has the cycle 0→1→2→0, how many vertices does Kahn process?

**Answer:** None of those three vertices if the graph consists solely of that cycle, since each vertex starts with indegree 1. The queue is empty and `processed=0<n`.

**Exercise 6.** Can a graph have a cycle while the initial queue is non-empty?

**Answer:** Yes, for example 0→1, 1→2, 2→1, 2→3. Vertex 0 is processed first; then the algorithm gets stuck at cycle 1↔2.

**Exercise 7.** In the example above, `unresolved=[1,2,3]`. Does vertex 3 necessarily lie on a cycle?

**Answer:** No. Only 1 and 2 lie on the cycle; 3 is blocked because it depends on 2.

**Exercise 8.** If two vertices have indegree=0 at some point in a DAG, is the topological ordering unique?

**Answer:** No. Either vertex can be picked first; both orderings can be completed because they do not constrain each other.

**Exercise 9.** If at every step Kahn has exactly one ready vertex and processes all n vertices, what can we conclude?

**Answer:** The DAG has a **unique topological order**, because every position in the sequence is forced by the edges.

**Exercise 10.** Do FIFO and a priority queue necessarily give the same result?

**Answer:** No. FIFO selects by enqueue time; a min-heap selects the smallest ready index. They can produce different, yet equally valid, topological orderings.

**Exercise 11.** What is the complexity of Kahn using an adjacency list and `ArrayDeque`?

**Answer:** O(V+E) time and O(V+E) space. Each vertex is processed at most once, and each edge has its destination indegree decremented once.

**Exercise 12.** If FIFO is replaced with a `PriorityQueue` to obtain the lexicographically smallest order, what does the runtime become?

**Answer:** O(V+E+VlogV), because there are O(V) heap insertions/removals, each costing O(log V).

**Exercise 13.** Do two duplicate edges (0,1), (0,1) create a cycle?

**Answer:** No, if they point in the same direction and there is no path back to 0. They increment `indegree[1]` twice and decrement it twice when 0 is processed; placing 0 before 1 remains valid.

**Exercise 14.** Given n=0 vertices and no edges, what should be returned?

**Answer:** By convention, `[]` is the valid and unique topological order of the empty graph. The algorithm processes 0 vertices and concludes `dag=true`.

**Exercise 15.** A single vertex 0 has edge 0→0. Does a topological ordering exist?

**Answer:** No. That is a cycle of length 1; `indegree[0]=1`, so Kahn can never dequeue it.

**Exercise 16.** For an edgeless graph with n=3, how many topological orderings exist?

**Answer:** Every permutation of the three vertices is valid, giving 3!=6 orderings. FIFO Kahn returns only **one** of them; `unique=false`.

**Exercise 17.** Given `order=[0,2,1,3]` for edges (0,1), (0,2), (1,3), (2,3), is the order valid?

**Answer:** Yes. 0 precedes both 1 and 2, and both precede 3; there is no edge between 1 and 2.

**Exercise 18.** How can you independently verify the output of a topological sort algorithm?

**Answer:** Verify that `order` contains each vertex exactly once; build `position[v]` for all vertices; check `position[u]<position[v]` for every edge (u,v). If the graph has a cycle, do not treat a prefix as a successful output.

**Exercise 19.** Why shouldn't you run standard DFS and reverse completion order without checking for cycles?

**Answer:** On a cyclic graph, a reversed DFS completion order can still be produced, yet it cannot satisfy every edge. You must detect edges to vertices currently on the stack or use Kahn's processed count.

**Exercise 20.** After topological sorting, how do you compute the earliest dependency layer of each vertex in a DAG?

**Answer:** Initialize `level[v]=0` and iterate u in topological order; for each edge u→v, update `level[v]=max(level[v],level[u]+1)`. Because every predecessor is processed beforehand, values propagate accurately.

## Key Takeaways

**Kahn's algorithm** performs topological sorting **via indegrees** on a **directed graph**. Count `indegree[v]` from all edges u→v; place all vertices with indegree=0 into a queue. Each time you dequeue u, append u to the ordering, and for every edge u→v **decrement `indegree[v]`**; only when `indegree[v]` reaches 0 do you add v to the queue.

If **exactly n vertices** are dequeued, the result is a valid topological order and the graph is a DAG. If the queue empties with vertices remaining, **a cycle exists**, and what was processed is **only a prefix**. With an adjacency list and FIFO, time and space are **O(V+E)**. With a min-heap, the **lexicographically smallest** topological order can be found in O(V+E+VlogV) time. On a DAG, if at **every step there is only one ready choice**, the topological order is **unique**; if multiple choices ever exist simultaneously, multiple valid orderings exist. Understanding **dynamic indegree and the n-vertex completion condition** is the key to using the algorithm safely.
