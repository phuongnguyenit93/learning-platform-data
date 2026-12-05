# Topological sort using in-degrees and a queue

*Chapter: Graphs and Representations*

A directed acyclic graph (DAG) often represents dependency relationships: one task must be completed before another task, one course needs to be taken before the next course, or one job needs data from another job. We want to find a linear order such that all dependency relationships are respected. Such an order is called a **topological ordering**.

Kahn's algorithm solves this problem by counting the **in-degree** of each vertex and maintaining a queue containing vertices that currently have no incoming edges from the remaining vertices. Each time a vertex is removed from the queue, we append it to the result and remove the effect of its outgoing edges. Any vertices whose in-degree just became 0 are added to the queue.

With an adjacency list representation, the algorithm runs in:

\[
\boxed{O(V+E)}
\]

where \(V\) is the number of vertices and \(E\) is the number of edges. If all \(V\) vertices are processed, the graph is a DAG and the resulting list is a topological ordering. If the queue becomes empty while unprocessed vertices remain, the graph has a cycle and thus no topological ordering exists for the entire graph.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Topological sort is an example of analyzing a graph algorithm in terms of vertex count, edge count, and graph representation.

## 1. Directed graphs and dependency relationships

A directed graph is written:

\[
G=(V,E),
\]

where:

- \(V\) is the vertex set.
- \(E\) is the directed edge set.
- An edge \((u,v)\) represents a relation from \(u\) to \(v\), commonly understood as requiring \(u\) to be processed before \(v\).

For example, if task \(A\) must finish before task \(B\), we add the edge:

\[
A\to B.
\]

A topological ordering is a permutation:

\[
v_1,v_2,\ldots,v_{|V|}
\]

such that for every edge \(u\to v\), vertex \(u\) appears before \(v\) in the permutation.

Topological sort is only defined for DAGs. If a graph contains a directed cycle, the dependency relationships form a loop: a vertex would have to precede itself through a chain of edges. No linear ordering can satisfy all those relationships.

## 2. In-degree and out-degree

For a vertex \(v\):

- **In-degree** \(indegree(v)\) is the number of edges entering \(v\).
- **Out-degree** \(outdegree(v)\) is the number of edges leaving \(v\).

For example, if there are edges:

\[
A\to C,\quad B\to C,\quad B\to D,
\]

then:

- \(indegree(A)=0\).
- \(indegree(B)=0\).
- \(indegree(C)=2\).
- \(indegree(D)=1\).

A vertex with in-degree 0 does not depend on any other vertex in the current graph. Therefore, it can be placed at the beginning of a remaining topological ordering.

Once we have processed a vertex \(u\), every outgoing edge \(u\to v\) is no longer a constraint among the unprocessed vertices. We decrement the remaining in-degree of \(v\) by 1. If the new in-degree equals 0, all predecessors of \(v\) have been processed, so \(v\) is ready to be chosen.

## 3. Idea of Kahn's algorithm

Kahn's algorithm maintains two structures:

1. An in-degree array or map storing the number of incoming edges from unprocessed vertices.
2. A FIFO queue containing unprocessed vertices with in-degree 0.

Steps:

1. Compute the initial in-degree of every vertex.
2. Enqueue all vertices with in-degree 0.
3. While the queue is not empty:
   - Dequeue a vertex \(u\).
   - Append \(u\) to the result list.
   - For each edge \(u\to v\), decrement the remaining in-degree of \(v\) by 1.
   - If the in-degree of \(v\) becomes 0, enqueue \(v\).
4. If the result contains all \(V\) vertices, return the topological ordering.
5. If the result has fewer than \(V\) vertices, the graph contains a cycle and has no complete topological ordering.

The queue can be FIFO. Any vertex with in-degree 0 is valid to pick next. Thus, if no special priority order is required, using a FIFO queue suffices.

## 4. Pseudocode

~~~text
topological_sort_Kahn(G):
    for each vertex v in V:
        indegree[v] = 0

    for each directed edge (u, v) in E:
        indegree[v] = indegree[v] + 1

    queue = empty queue
    for each vertex v in V:
        if indegree[v] == 0:
            queue.push_back(v)

    order = empty list

    while queue is not empty:
        u = queue.pop_front()
        order.append(u)

        for each v in Adj[u]:
            indegree[v] = indegree[v] - 1
            if indegree[v] == 0:
                queue.push_back(v)

    if length(order) == |V|:
        return order
    else:
        report that G contains a directed cycle
~~~

Here **Adj[u]** is the list of vertices \(v\) such that there is an edge \(u\to v\). Both computing in-degrees and traversing adjacency lists process each vertex or each edge a constant number of times.

## 5. Step-by-step example

Consider a graph with vertices:

\[
V=\{A,B,C,D,E,F\}
\]

and edges:

\[
E=\{A\to C,\ B\to C,\ B\to D,\ C\to E,\ D\to E,\ E\to F\}.
\]

Initial in-degrees:

| Vertex | Predecessors | In-degree |
|---|---|---:|
| A | None | 0 |
| B | None | 0 |
| C | A, B | 2 |
| D | B | 1 |
| E | C, D | 2 |
| F | E | 1 |

Initially the queue contains \(A,B\). We process step by step:

| Step | Dequeued vertex | In-degree changes | Queue after step | Result |
|---:|---|---|---|---|
| 0 | — | Initial computation | [A, B] | [] |
| 1 | A | C: 2 → 1 | [B] | [A] |
| 2 | B | C: 1 → 0; D: 1 → 0 | [C, D] | [A, B] |
| 3 | C | E: 2 → 1 | [D] | [A, B, C] |
| 4 | D | E: 1 → 0 | [E] | [A, B, C, D] |
| 5 | E | F: 1 → 0 | [F] | [A, B, C, D, E] |
| 6 | F | No outgoing edges | [] | [A, B, C, D, E, F] |

Result:

\[
A,B,C,D,E,F.
\]

This ordering is valid because every edge goes from a vertex appearing earlier to a vertex appearing later.

This is not the only ordering. For instance, \(B\) could be taken before \(A\), as long as \(A\) and \(B\) are processed before \(C\), \(C\) and \(D\) before \(E\), and \(E\) before \(F\).

## 6. Queue and result set invariants

During execution, we maintain the invariants:

1. Each vertex in the result list has been processed exactly once.
2. The result list always respects every edge whose target vertex has been processed: if \(u\to v\) and \(v\) has been processed, \(u\) must also have been processed before \(v\).
3. For each unprocessed vertex, its remaining in-degree equals the number of incoming edges from unprocessed vertices.
4. The queue contains unprocessed vertices with remaining in-degree 0; a vertex is enqueued only when its in-degree transitions from 1 to 0.

The third invariant is crucial. If in-degrees are not updated accurately, the algorithm might pick a vertex before all of its predecessors are processed, yielding a wrong result.

## 7. Proof of correctness

We prove two properties: if the algorithm processes all vertices, the result is a topological ordering; if the algorithm stops with unprocessed vertices remaining, the graph has a cycle.

### 7.1. Every chosen vertex can come next

When \(u\) is dequeued, the remaining in-degree of \(u\) is 0. By the invariant, there are no remaining edges from an unprocessed vertex into \(u\).

Thus, all predecessors of \(u\) have already been processed and appear before \(u\) in the result list. Appending \(u\) to the end of the list violates no edge.

By induction over the dequeue steps, every edge with both endpoints processed has its source appearing before its target.

### 7.2. If all vertices are processed, the result is a topological ordering

If the result list has exactly \(|V|\) vertices, each vertex appears once. By the argument above, for every edge \(u\to v\), \(u\) must be processed before \(v\). Hence the result list is a topological ordering.

### 7.3. If the algorithm gets stuck, the graph has a cycle

Suppose the queue is empty while at least one unprocessed vertex remains. Every unprocessed vertex must have remaining in-degree greater than 0; if it had in-degree 0, it would already be in the queue.

Therefore, in the subgraph induced by the unprocessed vertices, each vertex has at least one incoming edge from a vertex that is also unprocessed.

Start from an unprocessed vertex and repeatedly walk backward along an incoming edge. Since the graph has finitely many vertices, eventually we must revisit a vertex already traversed. That closed segment forms a directed cycle.

It follows that the graph has a cycle and no topological ordering exists.

Combining the parts above, Kahn's algorithm returns a topological ordering if and only if the graph is a DAG.

## 8. Cycle detection via processed vertex count

Let \(processed\) be the number of vertices dequeued. After the algorithm terminates:

- If \(processed=V\), all vertices were processed and the graph is a DAG.
- If \(processed<V\), unprocessed vertices remain; the graph contains at least one directed cycle.

We do not need to run a separate cycle-detection algorithm to know whether a cycle exists. This condition is obtained directly during topological sorting.

However, the remaining set of vertices does not necessarily consist solely of vertices lying on a cycle. It can also contain vertices downstream of a cycle, because those vertices are blocked by predecessors that are never processed.

Example:

\[
A\to B,\quad B\to C,\quad C\to A,\quad C\to D.
\]

The three vertices \(A,B,C\) form a cycle. Vertex \(D\) does not lie on the cycle, yet it also cannot be processed because it still has an incoming edge from \(C\). Kahn will leave all four vertices remaining.

If we need to list the exact vertices belonging to a cycle or find a specific cycle, we can run DFS with state colors or a strongly connected components algorithm on the remaining part.

## 9. Disconnected graphs and isolated vertices

A graph may consist of multiple disconnected components. The algorithm remains correct if **all** vertices with in-degree 0 are initially placed into the queue.

An isolated vertex has no incoming edges and no outgoing edges, so its in-degree is 0. It is placed in the queue and appears somewhere in the result.

Do not initialize the queue from just one arbitrary source vertex. A DAG can have multiple sources belonging to different components; missing a source will cause the result to lack vertices even though the graph has no cycles.

For example, if a graph consists of two independent chains:

\[
A\to B,\qquad X\to Y,
\]

both \(A\) and \(X\) must be placed in the initial queue. The orderings \(A,B,X,Y\), \(X,A,Y,B\), or \(A,X,B,Y\) are all valid.

## 10. Why might the topological ordering not be unique?

At a given point, if multiple unprocessed vertices simultaneously have in-degree 0, any one of them can be chosen. Each choice may lead to a different topological ordering.

For the example graph in section 5, both \(A\) and \(B\) are sources. Either \(A\) or \(B\) can be chosen first. The dependency relationships do not prescribe an order between them.

A DAG has a unique topological ordering if and only if during Kahn's algorithm, at every step before dequeuing a vertex, the queue contains exactly one vertex to choose from.

- If at some point the queue contains two or more vertices, those two vertices can be chosen in two different orders; both choices are valid at that moment, so the topological ordering is not unique.
- If at every step the queue has only one vertex, the next choice is always forced; therefore there is only one topological ordering.

This criterion applies to DAGs and does not require enumerating all topological orderings.

## 11. Using a priority queue for the lexicographically smallest ordering

A FIFO queue produces a valid topological ordering, but not necessarily the lexicographically smallest one.

If vertices are comparable and the lexicographically smallest ordering is needed, replace the FIFO queue with a min-heap priority queue:

1. Insert all vertices with in-degree 0 into the min-heap.
2. At each step, extract the smallest vertex.
3. Decrement the in-degrees of adjacent vertices and insert any vertex that just reached 0 into the heap.

Each vertex is inserted into and extracted from the heap at most once. Each heap operation takes \(O(\log V)\), so the total time with an adjacency list is:

\[
O(E+V\log V).
\]

Do not use a min-heap if any topological ordering suffices, because a FIFO queue costs \(O(V+E)\) and is simpler.

## 12. Time analysis with an adjacency list

Assume the graph is stored using an adjacency list.

### 12.1. Computing in-degrees

Initialize an in-degree array of \(V\) elements, taking \(O(V)\). Then traverse each adjacency list once to count incoming edges:

\[
T_{\mathrm{indegree}}=O(V+E).
\]

### 12.2. Initializing the queue

We scan \(V\) vertices and enqueue those with in-degree 0:

\[
T_{\mathrm{queue-init}}=O(V).
\]

### 12.3. Processing vertices

Each vertex is enqueued at most once and dequeued at most once, so the total cost of queue operations is \(O(V)\).

When processing vertex \(u\), we traverse \(u\)'s adjacency list. The total number of elements across all adjacency lists equals \(E\), so every edge is examined exactly once:

\[
T_{\mathrm{edges}}=O(E).
\]

### 12.4. Total time

Summing the components:

\[
T(V,E)=O(V)+O(E)+O(V)+O(V)+O(E).
\]

Therefore:

\[
\boxed{T(V,E)=O(V+E).}
\]

This is a tight bound for a general implementation that must initialize and process the vertices and edges. For empty graphs or special cases, the actual operation count may be lower, but the expression \(O(V+E)\) accurately describes the cost in terms of representation size.

## 13. Memory analysis

With an adjacency list, the graph requires \(O(V+E)\) memory. Besides the graph, Kahn uses:

- In-degree array: \(O(V)\).
- Queue: at most \(O(V)\).
- Result list: \(O(V)\).

Thus auxiliary memory beyond the graph representation is:

\[
O(V).
\]

Including the input graph, total memory is:

\[
O(V+E).
\]

The algorithm can release the queue and in-degree array after obtaining the result if the application does not need to keep them.

## 14. Adjacency list and adjacency matrix

Complexity depends on how the graph is stored.

| Task | Adjacency list | Adjacency matrix |
|---|---:|---:|
| Store graph | \(O(V+E)\) | \(O(V^2)\) |
| Compute in-degrees | \(O(V+E)\) | \(O(V^2)\) |
| Traverse outgoing edges of a vertex | \(O(outdegree(v))\) | \(O(V)\) |
| Total Kahn time | \(O(V+E)\) | \(O(V^2)\) |
| Graph memory | \(O(V+E)\) | \(O(V^2)\) |

For sparse graphs, adjacency lists generally save time and memory. For dense graphs, \(E=\Theta(V^2)\), the two approaches can have the same asymptotic time order, though a matrix can be convenient for \(O(1)\) edge lookup.

When using an adjacency matrix, after dequeuing a vertex \(u\), we must scan the entire row \(u\) to find outgoing edges. There are \(V\) rows and each row has \(V\) columns, so the total time is \(O(V^2)\).

## 15. Duplicate edges and self-loops

If the representation allows multiple edges in the same direction between two vertices, the in-degree computation and in-degree decrement must be consistent:

- Each edge is counted once in the target's in-degree.
- Each corresponding edge is decremented exactly once when the source vertex is processed.

If there are two parallel edges \(u\to v\), the in-degree of \(v\) increases by 2. When \(u\) is processed, both edges are traversed and the in-degree decreases by 2. Vertex \(v\) is enqueued only when the value reaches 0.

A self-loop \(u\to u\) makes the in-degree of \(u\) at least 1. \(u\) cannot be chosen without a way to remove its incoming edge; because that edge is only removed when \(u\) is processed, the algorithm gets stuck. This is correct because a self-loop is a cycle of length 1.

If the problem defines a simple graph and disallows duplicate edges, the input data should be normalized according to that definition. Do not count duplicates in the first step while deduplicating during edge traversal, or vice versa.

## 16. Complete Python code

The code below uses integer vertices from 0 to \(n-1\), an adjacency list, and a double-ended queue:

~~~python
from collections import deque

def topological_sort(n, edges):
    adj = [[] for _ in range(n)]
    indegree = [0] * n

    for u, v in edges:
        adj[u].append(v)
        indegree[v] += 1

    queue = deque(
        v for v in range(n)
        if indegree[v] == 0
    )

    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in adj[u]:
            indegree[v] -= 1
            if indegree[v] == 0:
                queue.append(v)

    if len(order) != n:
        return None

    return order
~~~

Example:

~~~python
edges = [
    (0, 2),
    (1, 2),
    (1, 3),
    (2, 4),
    (3, 4),
    (4, 5),
]

order = topological_sort(6, edges)
print(order)
~~~

One valid result is:

~~~text
[0, 1, 2, 3, 4, 5]
~~~

If the input contains a cycle, the function returns **None**. In real applications, this value can be replaced by an exception or a result structure containing both success/failure status.

## 17. Using topological order to compute longest paths on a DAG

An important application of topological sort is dynamic programming on a DAG. Since every edge goes from an earlier vertex to a later vertex, we can process states in order without needing to iterate to resolve cycles.

For example, finding the longest path from source \(s\) in an edge-weighted DAG. Set:

\[
dist[s]=0,
\]

and all other vertices initially to \(-\infty\). Iterate through vertices in topological order; for each edge \(u\to v\) with weight \(w(u,v)\), update:

\[
dist[v]=\max(dist[v],dist[u]+w(u,v)).
\]

Because all predecessors of \(v\) have been processed before \(v\), when it is \(v\)'s turn, every candidate from possible paths reaching \(v\) has been examined. Each edge is relaxed once, so the time is:

\[
O(V+E).
\]

On graphs with cycles, the general longest-path formulation can be much harder; DAGs allow topological order to solve it efficiently.

## 18. Layer-by-layer topological ordering

If instead of taking one vertex at a time, we take all vertices with in-degree 0 at the start of a round as a layer, and process that entire layer before moving to the next layer, we obtain layers by dependency level.

Set:

\[
level(v)=
\begin{cases}
0,&indegree(v)=0\text{ initially},\\
1+\max_{u\to v}level(u),&\text{if }v\text{ has predecessors}.
\end{cases}
\]

When processing edge \(u\to v\), we can update:

\[
level(v)=\max(level(v),level(u)+1).
\]

After processing finishes, vertices in the same layer do not depend directly on each other via a path of length greater than 0. These layers can suggest tasks to run in parallel, provided the tasks themselves have no shared resources causing conflicts.

The maximum layer depth is the length in number of edges of the longest path in the DAG. Kahn still examines each vertex and edge a constant number of times, so computing layers can stay in \(O(V+E)\) time.

## 19. Implementation notes

- **Initialize all vertices:** including isolated vertices and vertices not in components with edges.
- **Use the right edge direction:** if \(u\) must precede \(v\), store \(u\to v\), do not reverse it.
- **Compute in-degree from edges:** do not confuse it with out-degree.
- **Decrement in-degree once per edge:** ensure consistency with initial counting.
- **Enqueue only when in-degree equals 0:** do not re-enqueue an already-processed vertex.
- **Do not require a unique result:** multiple different orderings can be simultaneously valid.
- **Check the result vertex count:** length smaller than \(V\) means there is a cycle.
- **Preserve index meaning:** if using arbitrary labels, map labels to indices or use a suitable data structure.
- **Handle invalid data:** check that edge endpoints lie within valid bounds before indexing arrays.

## 20. Common mistakes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Using out-degree instead of in-degree to find sources | A source in Kahn is a vertex with no predecessors | Count incoming edges |
| Enqueuing only one source | May miss other components or isolated vertices | Enqueue all vertices with in-degree 0 initially |
| Decrementing the source vertex's in-degree instead of the target's | Corrupts remaining edge counts of vertices | For edge \(u\to v\), decrement the in-degree of \(v\) |
| Decrementing in-degree twice | A vertex may be enqueued too early | Traverse each edge exactly once when processing its source |
| Thinking topological order is unique | Independent vertices can swap positions | Accept any order satisfying all edges |
| Treating all remaining vertices as cycle vertices | Downstream vertices blocked by a cycle may remain | Use DFS/SCC if exact cycle vertices are needed |
| Using Kahn on an undirected graph | In-degree and directed dependency order do not apply this way | Use only on directed graphs |
| Writing \(O(V+E)\) when using an adjacency matrix | Each processed vertex must scan a row of \(V\) cells | Write \(O(V^2)\) for a matrix |
| Not handling self-loops | A self-loop is a cycle of length 1 | Let in-degree reflect that edge and detect that the algorithm gets stuck |

## 21. Self-check exercises

### Exercise 1

A graph has edges \(A\to B\), \(A\to C\), \(B\to D\), \(C\to D\). Which vertices have initial in-degree 0?

**Answer:** \(A\) is the only vertex with in-degree 0.

### Exercise 2

For the graph in Exercise 1, list one valid topological ordering.

**Answer:** \(A,B,C,D\) or \(A,C,B,D\).

### Exercise 3

If Kahn's queue becomes empty while the result only has \(V-2\) vertices, what do we conclude?

**Answer:** The graph contains at least one directed cycle; no topological ordering exists for the entire graph.

### Exercise 4

Why can a vertex downstream of a cycle still remain in the unprocessed list even though it does not belong to the cycle itself?

**Answer:** Because it may have an incoming edge from a vertex in the cycle. That predecessor is never processed, so the remaining in-degree of the downstream vertex can never reach 0.

### Exercise 5

With an adjacency list, why is the total number of adjacency list traversals across all vertices \(O(E)\)?

**Answer:** Each directed edge \(u\to v\) appears exactly once in \(u\)'s adjacency list, so the sum of lengths of all adjacency lists equals \(E\).

### Exercise 6

To produce the lexicographically smallest topological ordering, which structure should be changed and what is the time complexity?

**Answer:** Use a min-heap instead of a FIFO queue. With an adjacency list, the time is \(O(E+V\log V)\).

### Exercise 7

If during Kahn's algorithm the queue at some point contains two distinct vertices both with in-degree 0, what does that indicate about the uniqueness of the topological ordering?

**Answer:** The topological ordering is not unique, because those two vertices can be chosen in two different orders and both choices are valid at that moment.

## 22. Conclusion

Topological sort places the vertices of a DAG into a linear order such that every edge \(u\to v\) has \(u\) appearing before \(v\). Kahn's algorithm achieves this by repeatedly choosing a vertex with remaining in-degree 0, adding it to the result, and decrementing the in-degrees of its adjacent vertices.

With an adjacency list, each vertex is enqueued and dequeued at most once, and each edge is processed exactly once, so the time is \(O(V+E)\) and auxiliary memory is \(O(V)\). If all \(V\) vertices are processed, the result is a topological ordering; if unprocessed vertices remain when the queue becomes empty, the graph has a cycle and cannot be completely topologically sorted. A FIFO queue produces any valid ordering; a min-heap can produce the lexicographically smallest ordering at a higher cost.
