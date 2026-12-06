# Stale entries in heaps when using lazy insertion

In many graph algorithms, a priority queue is implemented with a heap to always extract the state with the smallest or largest priority. A common operation is updating the priority of a vertex already in the heap. If the data structure supports decrease-key, we can modify the existing element directly. However, a simpler implementation is to insert a new entry with a better key and leave the old entry in the heap.

This approach creates multiple entries for the same vertex. When extracting an element, an entry may already be stale because a better value for that vertex was inserted later. The old entry still remains in the heap, but no longer represents the current state. The algorithm must recognize and skip it before processing.

This technique is commonly called **lazy deletion** or **lazy invalidation** (marking as stale and skipping upon extraction). It is widely used in Dijkstra with heaps that do not support decrease-key, and also appears in Prim, A*, and many event-driven algorithms where priorities can change.

This lesson belongs to the **Graphs and Representations** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized and probabilistic analysis; it also examines lower bounds, computational hardness, parallel algorithms, I/O costs, and empirical measurement. This lesson explains how to manage stale heap entries, the condition for identifying current entries, correctness, and total cost when inserting new entries instead of using decrease-key.

## 1. Why can a heap contain multiple entries for the same vertex?

Consider the single-source shortest path problem from source \(s\). Dijkstra's algorithm maintains the best currently known distance to each vertex:

\[
dist[v]=\text{length of the best known path from }s\text{ to }v.
\]

When a better path to \(v\) is found, the algorithm updates \(dist[v]\). If the priority queue supports decrease-key, we locate the element representing \(v\) in the heap and decrease its key.

An ordinary binary heap only provides fairly simple insert and extract-min operations. Finding an arbitrary element by vertex may require \(O(n)\) without maintaining an additional position table. Therefore, an alternative implementation is:

1. Write the new value into the dist array.
2. Insert a new pair \((dist[v],v)\) into the heap.
3. Leave the old pair in the heap.
4. When the old pair is extracted, check whether it still matches the current dist; if not, skip it.

The heap now serves as a collection of **candidates** to process, while the dist array is where the best current state is stored.

### 1.1. Current entries and stale entries

For a vertex \(v\), suppose successive discoveries of better paths produce:

\[
(20,v),\quad (12,v),\quad (7,v).
\]

After the last update:

\[
dist[v]=7.
\]

All three entries may coexist in the heap. Only \((7,v)\) is the current entry. The two entries \((20,v)\) and \((12,v)\) are **stale entries**.

A stale entry does not necessarily have to be removed immediately at the moment dist changes. We only need to ensure that it is not used to expand the vertex or produce invalid updates when extracted later.

### 1.2. Two places storing information have different roles

A clear design distinguishes:

- **State array:** stores the latest authoritative value, such as dist, version, or settled status.
- **Heap:** stores candidate entries in priority order, including candidates that are already stale.

The heap is not the source of truth for the current distance. An entry popped from the heap is processed only after verifying it is still valid according to the state array.

## 2. How to identify stale entries by key

For Dijkstra with non-negative weights, each heap entry can contain the pair:

\[
(d,v),
\]

where \(d\) is the distance at the time the entry was inserted, and \(v\) is the vertex.

When popping \((d,v)\), compare \(d\) with \(dist[v]\):

- If \(d=dist[v]\), the entry is still current.
- If \(d>dist[v]\), a better path has already been found; the current entry is stale and must be skipped.

Pseudocode for the check:

~~~text
(d, v) = heap.pop_min()

if d != dist[v]:
    continue
~~~

With the rule of updating only when a **strictly smaller** distance is found, an old entry always has a key greater than the current dist value. This check is sufficient to discard stale entries.

One should not merely check whether the vertex has ever appeared in the heap. A vertex can have multiple entries, and the existence of an entry does not tell which entry reflects the latest state.

## 3. Step-by-step example

Consider a directed graph with the following edges and weights:

- \(s\to a\) has weight 10.
- \(s\to b\) has weight 2.
- \(b\to a\) has weight 3.
- \(a\to t\) has weight 4.
- \(b\to t\) has weight 20.

We run Dijkstra from \(s\).

### 3.1. Initialization

Set:

\[
dist[s]=0,
\qquad
dist[v]=\infty\quad(v\ne s).
\]

Insert \((0,s)\) into the heap.

### 3.2. Processing source s

Pop \((0,s)\). Since \(0=dist[s]\), the entry is valid.

Scan outgoing edges:

- Via \(s\to a\): found distance 10, set \(dist[a]=10\), insert \((10,a)\).
- Via \(s\to b\): found distance 2, set \(dist[b]=2\), insert \((2,b)\).

The heap can be represented as:

~~~text
(2, b)
(10, a)
~~~

### 3.3. Processing b and improving a

Pop \((2,b)\). Since \(2=dist[b]\), the entry is valid.

Scan edge \(b\to a\):

\[
2+3=5<dist[a]=10.
\]

Update \(dist[a]=5\), then insert the new entry \((5,a)\). The entry \((10,a)\) remains in the heap but is now stale.

The heap now contains:

~~~text
(5, a)     current
(10, a)    stale
~~~

### 3.4. Popping a with distance 5

Pop \((5,a)\). Since \(5=dist[a]\), this is the current entry. The algorithm can process the outgoing edges of \(a\).

Via edge \(a\to t\):

\[
5+4=9<dist[t]=\infty.
\]

Update \(dist[t]=9\), insert \((9,t)\).

### 3.5. Skipping the stale entry of a

When \((10,a)\) is popped afterward, check:

\[
10\ne dist[a]=5.
\]

The entry is stale. The algorithm skips it and does not rescan the outgoing edges of \(a\).

If an old entry were processed as a new state, the algorithm could repeat work, increasing running time and making it harder to reason about the number of expansions per vertex. Without the stale check, some variants updating states or paths could act on a key that is no longer current.

## 4. Dijkstra using lazy deletion

Full pseudocode with adjacency list and min-heap:

~~~text
DIJKSTRA_LAZY(G, source):
    for each vertex v:
        dist[v] = INFINITY
        parent[v] = NONE

    dist[source] = 0

    heap = empty min-priority-queue
    heap.push((0, source))

    while heap is not empty:
        (d, u) = heap.pop_min()

        if d != dist[u]:
            continue

        for each edge (u, v, weight) in G.adj[u]:
            candidate = d + weight

            if candidate < dist[v]:
                dist[v] = candidate
                parent[v] = u
                heap.push((candidate, v))

    return dist, parent
~~~

Every time a better path is found, the algorithm inserts a new entry. It does not need to locate and modify the old entry in the heap.

The check condition must be placed right after popping the element and before scanning the adjacency list. That way, a stale entry does not cause redundant edge scans.

### 4.1. Why use d instead of dist[u] when expanding?

After checking \(d=dist[u]\), the two values are equal. Using \(d\) in the calculation:

\[
candidate=d+w(u,v)
\]

makes it clear that the algorithm expands the exact entry that was verified. If dist[u] is used, the result is equivalent at that point, provided the rule of checking first is preserved.

### 4.2. Weight condition

Dijkstra requires non-negative edge weights:

\[
w(u,v)\ge0.
\]

If there are negative edges, popping the vertex with the currently smallest distance no longer guarantees that its distance is optimal. The stale check does not fix this limitation; lazy deletion is only a priority queue implementation technique and does not change the correctness conditions of Dijkstra.

With negative weights, a suitable algorithm such as Bellman–Ford or another method meeting the specification is required.

## 5. State invariants and correctness

To prove that inserting new entries and skipping old entries is correct, we separate two invariants.

**Invariant 1 — dist is the best discovered distance:** \(dist[v]\) is always equal to the smallest length among paths from the source to \(v\) discovered through processed vertices.

**Invariant 2 — heap entry is a snapshot at insertion time:** each entry \((d,v)\) holds the value of dist[v] at the time it was created. If dist[v] later decreases, the old entry is no longer current.

When popping \((d,u)\):

- If \(d\ne dist[u]\), the entry does not represent the current state. Skipping it does not lose a better path because the better value has already been recorded in dist[u] and the corresponding entry has been inserted.
- If \(d=dist[u]\), we have a current candidate with the smallest key in the heap. With non-negative weights, Dijkstra's minimum-vertex selection argument confirms that the distance of \(u\) is optimal when the vertex is validly popped.

Therefore, skipping a stale entry does not discard a better state; it only discards an outdated copy of a state that has already been improved.

### 5.1. Why is a new entry not mistakenly skipped?

Suppose dist[v] decreased from 10 to 5 and the heap has entry \((5,v)\). If there is no further decrease, when this entry is popped, it still satisfies \(5=dist[v]\), so it is processed.

If dist[v] decreases further to 3, entry \((5,v)\) becomes stale and entry \((3,v)\) is the new candidate. Only the entry matching the latest state is processed.

With strict updates, every change to dist produces a smaller value, so an old entry can never become current again.

## 6. Why not delete old entries immediately?

Deleting an arbitrary element from a binary heap requires knowing that element's position. If the heap only stores pairs \((d,v)\) without maintaining a mapping table from vertex to heap position, locating the position can take \(O(H)\), where \(H\) is the number of entries currently in the heap.

One could maintain a position table to support updates and deletions, but then every swap in the heap must update this table. The structure becomes more complex and prone to synchronization bugs between the heap and the position table.

Lazy deletion chooses another way:

- Only insert a new entry.
- Do not search for the old entry.
- Check validity upon popping.
- Skip entries that are already stale.

This approach reduces implementation complexity and is often suitable when the number of updates is not too large compared to the number of edges. In return, the heap may contain more entries than the number of vertices.

## 7. Analysis of the number of insertions and extractions

Let:

- \(V\): number of vertices.
- \(E\): number of arcs in a directed graph or number of edge entries in the adjacency list. For an undirected graph, each edge is usually stored as two arcs; when counting physical edges instead of arcs, bounds in \(E\) change only by a constant factor.
- \(R\): number of successful relaxations, i.e., the number of times an edge produces a distance smaller than the current dist.
- \(P\): number of entries inserted into the heap.

Lazy Dijkstra inserts one initial entry for the source, then inserts one additional entry for each successful relaxation:

\[
P=1+R.
\]

Each edge is scanned at most once from a validly processed vertex. Since there are \(E\) edges:

\[
R\le E.
\]

Therefore:

\[
P\le E+1.
\]

Each entry inserted into the heap can be popped at most once. The number of pops also does not exceed the number of pushes:

\[
\#pop\le P\le E+1.
\]

This is the basis for analyzing total heap cost. One must not multiply the pop cost by \(V\) if the algorithm can insert up to \(E+1\) entries.

## 8. Time analysis of lazy Dijkstra

With a binary heap, push and pop-min on a heap with \(H\) elements take \(O(\log(H+1))\).

### 8.1. Cost of scanning adjacency lists

Each vertex is validly processed at most once. When processing a vertex, the algorithm scans its outgoing edges. The total number of scanned edges does not exceed \(E\), so:

\[
T_{\text{scan}}=O(V+E).
\]

The \(V\) term includes initializing dist, parent arrays, and state structures.

### 8.2. Heap cost

There are at most \(E+1\) pushes and \(E+1\) pops. The heap size also does not exceed the total number of inserted entries:

\[
H_{\max}=O(E+1).
\]

Each heap operation takes at most \(O(\log(E+2))\), even when the heap has only one entry. Therefore:

\[
T_{\text{heap}}
=
O((E+1)\log(E+2)).
\]

### 8.3. Total time

Adding initialization, edge scanning, and heap operations:

\[
\boxed{
T(V,E)
=
O\left(
V+E+(E+1)\log(E+2)
\right).
}
\]

This can be written compactly as:

\[
T(V,E)=O\left(V+(E+1)\log(E+2)\right).
\]

For a simple graph, the number of edges is bounded by \(O(V^2)\). When \(V\ge2\), we have \(\log(E+2)=O(\log V)\), so the bound is often written as:

\[
T(V,E)=O((V+E)\log V).
\]

In many texts, Dijkstra using a binary heap and adjacency list is described by \(O((V+E)\log V)\). The bound in \(E+1\) above clarifies why: lazy deletion can create a number of heap entries proportional to the number of successful relaxations, not just the number of vertices.

For multigraphs that can have more than \(V^2\) edges, the expression \(\log(E+2)\) should be kept to accurately describe the heap size.

## 9. Memory analysis

Lazy deletion saves effort in updating the heap, but may use additional memory for old entries.

Memory consists of:

- Adjacency list: \(O(V+E)\).
- dist array: \(O(V)\).
- parent array: \(O(V)\).
- Heap: at most \(O(E+1)\) entries.
- Auxiliary state arrays: typically \(O(V)\).

Therefore, the total memory of the lazy implementation with an adjacency list is:

\[
S(V,E)=O(V+E).
\]

If considering only auxiliary memory outside the input graph, dist, parent, and the heap still require \(O(V+E)\), of which the heap can be \(O(E)\).

### 9.1. Sparse graphs and dense graphs

- For sparse graphs, \(E=O(V)\), the maximum number of heap entries is \(O(V)\); heap memory is of the same order as the number of vertices.
- For dense graphs, \(E=O(V^2)\), the number of heap entries can be significantly larger than \(V\).
- For multigraphs, \(E\) can be much larger than \(V^2\), and stale entries can cause the heap to grow with \(E\).

Thus, lazy deletion can be very suitable for sparse graphs, but memory must be considered when the number of edges is very large or the number of successful relaxations is high.

## 10. Comparing lazy deletion with decrease-key

There are two common ways to maintain the priority of a vertex in Dijkstra.

### 10.1. Method 1: insert a new entry and skip old entries

When a better path is found:

~~~text
dist[v] = candidate
heap.push((candidate, v))
~~~

Do not modify the old entry. When popping, compare the key with dist[v] and skip if stale.

Advantages:

- Simple implementation.
- The heap only needs push and pop-min.
- No mapping from vertices to heap positions is needed.
- Easy to use with priority queue libraries that only support insert/pop.

Disadvantages:

- There can be multiple entries for the same vertex.
- The heap may contain \(O(E)\) entries.
- Many pops only serve to discard stale entries.
- Heap cost depends on the number of successful relaxations.

### 10.2. Method 2: decrease-key

Maintain one element for each vertex currently in the heap. When dist[v] decreases, update that element's key and sift it up to its proper position.

With a binary heap with a position table:

- Each vertex has at most one entry in the heap.
- The heap has at most \(O(V)\) elements.
- There are at most \(O(E)\) decrease-key operations.
- Each heap operation takes \(O(\log V)\).

Typical time bound:

\[
O((V+E)\log V).
\]

Heap memory is \(O(V)\), excluding the graph and state arrays.

### 10.3. Comparison table

| Criterion | Lazy deletion | Decrease-key |
|---|---|---|
| When dist decreases | Insert new entry | Modify existing element's key |
| Old entries | Retained and skipped on pop | No old entries needed |
| Heap size | Can be \(O(E)\) | \(O(V)\) |
| Operations needed | Push, pop-min | Push, pop-min, decrease-key |
| Position table | Not required | Usually needed |
| Implementation complexity | Simpler | More bookkeeping |
| Heap memory | Can be larger | Bounded by vertex count |

Neither choice is best for every environment. If the heap library does not support decrease-key, lazy deletion is a practical solution. If the graph is large, memory is constrained, or updates are frequent, an indexed heap may be worth considering.

## 11. Using a version counter instead of key comparison

Checking \(d=dist[v]\) works well when keys are numeric and can be compared accurately in the exact way they were inserted. However, some applications have complex keys, multiple fields, or floating-point values.

A general approach is to attach a version to each state.

Maintain:

\[
version[v]\in\mathbb{N}.
\]

Each time the state of \(v\) is updated:

1. Increment version[v].
2. Write the new state.
3. Insert entry \((priority,v,version[v])\).

When popping \((p,v,ver)\), process only if:

\[
ver=version[v].
\]

Pseudocode:

~~~text
UPDATE_PRIORITY(v, new_priority):
    priority[v] = new_priority
    version[v] = version[v] + 1

    heap.push((new_priority, v, version[v]))

PROCESS_NEXT():
    while heap is not empty:
        (p, v, ver) = heap.pop_min()

        if ver != version[v]:
            continue

        return p, v

    return EMPTY
~~~

Versions help distinguish the current entry even if two updates have the same priority value. They also avoid relying on floating-point equality comparisons.

### 11.1. When is version needed?

Use version when:

- The state has multiple fields and cannot be compared by priority alone.
- A priority may repeat while content or decisions have changed.
- Keys are floating-point numbers and you do not want to rely on exact equality comparison.
- You need to detect an old event after multiple state changes.

If simply running Dijkstra with integer distances or numeric types that have exact comparisons and strict updates, comparing \(d\) with dist[v] is usually simple enough.

## 12. Floating-point comparisons and the stale condition

In some problems, weights or priorities are floating-point numbers. One should not automatically replace the check condition with an approximate comparison using an arbitrary epsilon.

An inappropriate epsilon can cause an old entry to be treated as current or a new entry to be skipped. It can also alter the ordering relation required by the algorithm.

Safer options:

- Use scaled integers if the data domain permits.
- Use numeric types and rounding rules consistently across all calculations.
- Attach a version to heap entries.
- Clearly define the priority comparison and update condition of the problem.

In Dijkstra, the relaxation condition is typically:

\[
candidate<dist[v].
\]

If using floating-point numbers, how candidate is computed and how dist is stored must be consistent for the stale check to be meaningful.

## 13. Handling tied keys and paths of equal length

Suppose two different paths to \(v\) have the same length. If the algorithm only needs the shortest distance, updating when:

\[
candidate<dist[v]
\]

will not insert a new entry when candidate equals dist[v]. This avoids unnecessary duplicate entries.

If multiple optimal paths need to be stored or shortest paths need to be counted, the specification changes. It may be necessary to update predecessor information or path counts even when the distance does not decrease. In that case, comparing only the key with dist[v] may not be enough to determine the current entry; version or a richer state model is needed.

Distinguish between:

- Finding a shortest distance.
- Finding a shortest path.
- Finding all shortest paths.
- Counting shortest paths.

Each requirement has different update rules and costs.

## 14. Application to lazy Prim

Prim's algorithm builds a minimum spanning tree by repeatedly selecting the lightest edge connecting the current tree to a vertex not yet added to the tree.

An implementation can push a new edge candidate into the heap whenever a better edge for a vertex is found. Old edges remain in the heap. When popping edge \((w,u,v)\), if vertex \(v\) has already been added to the tree, that edge is no longer a valid choice and must be skipped.

General pseudocode:

~~~text
PRIM_LAZY(G, start):
    visited[v] = false for each vertex v
    heap = empty min-heap
    heap.push((0, start, NONE))

    while heap is not empty:
        (weight, v, parent) = heap.pop_min()

        if visited[v]:
            continue

        visited[v] = true
        if parent is not NONE:
            add edge (parent, v) to MST

        for each edge (v, u, w) in G.adj[v]:
            if not visited[u]:
                heap.push((w, u, v))

    return MST
~~~

In lazy Prim, the stale condition is usually based on the visited state, not necessarily comparing against a dist array. A vertex is accepted into the tree only once; remaining candidate edges leading to an already visited vertex are skipped.

The pseudocode above starts from one vertex and thus assumes the graph is connected if the goal is to form a spanning tree for the whole graph. For a disconnected graph, rerun the procedure from each unvisited vertex to form a minimum spanning forest.

For undirected graphs, each edge may be pushed into the heap from one endpoint before the other endpoint is visited. The number of heap entries can be proportional to \(E\), leading to the common bound \(O(E\log E)\), which is equivalent to \(O(E\log V)\) for simple graphs.

This is the same principle: the heap stores candidates; external state determines whether a candidate is still valid.

## 15. Application to A* and search algorithms

A* maintains an evaluation score:

\[
f(v)=g(v)+h(v),
\]

where:

- \(g(v)\) is the current path cost from the source to \(v\).
- \(h(v)\) is the heuristic estimating the remaining cost to the goal.

When a better path is found, \(g(v)\) decreases and \(f(v)\) may also decrease. If the priority queue does not support decrease-key, we insert a new entry \((f(v),g(v),v)\) and leave the old entry behind.

Upon popping, one can check whether the entry still matches g[v] or version[v]. If not, skip it.

The correctness of A* also depends on heuristic properties, how open/closed nodes are handled, and the possibility of reopening vertices. Lazy deletion only addresses the fact that an old heap entry no longer represents the current state; it does not replace the conditions of the search algorithm.

## 16. Dependency graphs and mutable states

The principle of lazy deletion is not just for path distances. It suits any problem with:

1. A set of objects or states.
2. A priority that can change.
3. A heap or priority queue that does not support in-place updates.
4. A state outside the heap that can verify whether an entry is still current.

Examples:

- Task schedulers: a task's priority time changes.
- Event simulation: a scheduled event is replaced by a new event.
- Map pathfinding: the estimate or cost of a state is improved.
- Alert processing systems: an alert's priority level changes.
- Branch-and-bound algorithms: the bound of a search node is updated.

In all cases, how to identify a stale entry must be clearly defined. Without a version, timestamp, or current value to compare against, the algorithm may not be able to tell new entries apart from old ones.

## 17. Total cost when there are many old entries

Suppose \(P\) entries are inserted into the heap throughout the algorithm, and the heap is a binary heap.

Each push takes \(O(\log P)\) in the upper bound; each pop also takes \(O(\log P)\). Since each entry is popped at most once, the total heap cost has bound:

\[
O(P\log(P+1)).
\]

If every priority update inserts a new entry, \(P\) is the number of updates plus the number of initial entries. One cannot use only the number of objects \(V\) in the calculation if an object can be updated multiple times.

With lazy Dijkstra:

\[
P\le E+1,
\]

so the total heap cost is:

\[
O((E+1)\log(E+2)).
\]

This is the way to sum costs by the total number of entries, including stale entries. Stale entries do not cause additional edge scans, but still incur storage, push, and pop costs.

### 17.1. The cost of skipping stale entries is non-zero

When a stale entry is popped:

- The heap must perform a pop-min operation.
- The algorithm must read the entry and check the version or key.
- Statistics counters or logs may need to be updated if the system requires them.

Therefore, a stale entry costs no vertex expansion work, yet still costs heap operations and checks. A proper analysis must account for these pops.

### 17.2. Number of stale entries in the heap at one time

The total number of inserted entries does not mean all entries are in the heap simultaneously. Some have already been popped. However, a simple and safe upper bound for heap size is the total number of entries ever inserted:

\[
H_{\max}\le P.
\]

Therefore, \(O(P)\) is a convenient bound for heap memory. A tighter bound requires analyzing the specific insertion and pop schedule.

## 18. Common implementation mistakes

- **Forgetting to check stale after pop.** A vertex can be expanded multiple times from old entries.
- **Placing the check after scanning edges.** The stale entry has already caused redundant work before being discarded.
- **Using the heap as the source of truth.** The current priority value must reside in dist, version, or an equivalent state.
- **Inserting a new entry without updating dist.** Upon popping, the check condition may not reflect the true state.
- **Updating dist without pushing a new entry.** The new state may never be processed.
- **Using arbitrary approximate equality.** An inappropriate epsilon can break stale detection.
- **Not bounding the number of updates in analysis.** Entry count depends on the number of pushes, which can be \(O(E)\) instead of \(O(V)\).
- **Assuming all old entries are removed immediately.** Lazy deletion keeps them until popped.
- **Confusing lazy deletion with decrease-key.** One adds a new entry, while the other modifies an existing element.
- **Using Dijkstra with negative edges.** Skipping stale entries does not make Dijkstra correct with negative weights.
- **Not handling tied keys according to specification.** If multiple optimal paths are required, a strict update condition may not meet the requirement.
- **Forgetting to account for heap memory.** Old entries can make the heap grow with the number of relaxations.
- **Ignoring stale entries in benchmarks.** They still generate pushes/pops and affect time and memory.
- **Using visited instead of comparing dist in every algorithm.** The validity condition depends on the algorithm; Dijkstra and Prim have different state rules.

## 19. Design and analysis procedure

When using a heap with the lazy insertion approach, answer in order:

1. **Where is the authoritative state stored?** For example dist[v], version[v], or visited[v].
2. **When is a new entry inserted?** Only when priority improves, or every time the state changes?
3. **What fields does an entry contain?** Priority, object id, version, or necessary metadata.
4. **What is the condition for identifying stale entries?** Comparing key, version, or completed status?
5. **Where is the stale check performed?** Immediately after pop and before expanding or performing side effects.
6. **How many pushes are there?** Calculated from the maximum number of relaxations/updates.
7. **How many pops are there?** Each entry is extracted at most once; include stale entries.
8. **How large can the heap get?** Bounded by the total number of entries that can be inserted.
9. **What is the total heap cost?** Number of operations times the cost per push/pop according to heap size.
10. **What is the auxiliary memory?** Include the heap along with state arrays.
11. **What is the correctness condition of the underlying algorithm?** For example, Dijkstra requires non-negative weights.
12. **Should decrease-key be used instead?** Compare implementation complexity, memory, and update load.

## 20. Self-check exercises

1. Why can a vertex appear multiple times in the heap when using lazy insertion?
2. In lazy Dijkstra, when is an entry \((d,v)\) considered stale?
3. Why must the stale check be done immediately after pop and before scanning edges?
4. If dist[v] decreases sequentially from 15 to 9 and then to 4, which entries can be in the heap?
5. With \(E\) edges, can the number of successful relaxations exceed \(E\) if each edge is scanned at most once?
6. Why is the number of pushes in lazy Dijkstra bounded by \(E+1\)?
7. If there are \(P\) pushes, by what expression is the total binary heap cost bounded?
8. Why can lazy deletion require \(O(E)\) heap memory?
9. Compare lazy deletion and decrease-key regarding the position table requirement.
10. Why does a stale check not make Dijkstra correct when there are negative edges?
11. When should version be used instead of comparing priority with dist?
12. In lazy Prim, what state is the condition for skipping a candidate edge usually based on?

**Suggested answers**

1. Every time a better priority is found, the algorithm inserts a new entry without locating and deleting the old entry.
2. When the key in the entry no longer equals the current dist[v]; with strict decreasing updates, an old entry has a larger key.
3. So that a stale entry does not cause extra vertex expansions or edge scans.
4. The heap may contain \((15,v)\), \((9,v)\), \((4,v)\); only \((4,v)\) is current after the last update.
5. No. Each edge is checked at most once, and each successful relaxation corresponds to a checked edge.
6. There is one entry for the source and at most one push per successful relaxation, so it does not exceed \(E+1\).
7. \(O(P\log(P+1))\), because there are at most \(P\) pushes and \(P\) pops, each logarithmic in heap size.
8. Because up to \(E+1\) entries can be inserted before all are popped; the heap is not limited to one entry per vertex.
9. Lazy deletion only needs push/pop and state arrays; decrease-key usually needs a mapping from vertex to heap position to modify keys.
10. Dijkstra relies on the property that when popping the vertex with the smallest distance, there cannot be a better path through an unprocessed vertex; negative edges break this argument.
11. When priority is complex, can repeat across multiple updates, or when one does not want to rely on floating-point equality comparisons.
12. If the destination vertex of the candidate edge has already been added to the spanning tree, that edge is no longer needed and is skipped.

## 21. Key takeaways

When a heap does not support decrease-key, we can update priorities by inserting a new entry and leaving the old entry in the heap. State arrays such as dist or version hold the current value; the heap only stores candidates. Upon popping, validity must be checked immediately and stale entries must be skipped before processing the vertex or scanning edges.

For Dijkstra using an adjacency list and binary heap, the number of successful relaxations does not exceed \(E\), so the number of pushes does not exceed \(E+1\). Stale entries still incur push/pop costs and memory; total heap cost is bounded by \(O((E+1)\log(E+2))\), while heap memory can be \(O(E)\). Lazy deletion simplifies implementation at the trade-off of extra entries. Analyze according to the total number of entries actually inserted, choose an appropriate stale condition, and always preserve the correctness assumptions of the underlying graph algorithm.
