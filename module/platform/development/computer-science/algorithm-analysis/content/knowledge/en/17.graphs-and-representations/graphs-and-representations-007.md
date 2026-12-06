# Dijkstra with arrays, binary heaps, and decrease-key operations

Dijkstra's algorithm finds the shortest paths from a single source vertex to the remaining vertices in a graph with non-negative edge weights. The core point of the algorithm is to always select the unsettled vertex with the smallest tentative distance label, then use that vertex to improve the distances to its adjacent vertices.

The way the smallest vertex is chosen determines a large part of the execution cost. One can scan a distance array to find the minimum in \(O(V)\) time per iteration, or use a binary heap priority queue to extract the minimum and update keys more efficiently. When using a heap that supports decrease-key, each vertex currently in the heap has only one entry, and that entry's key is decreased immediately when a better path is found.

The main formulas for the two implementations are:

\[
\boxed{T_{\mathrm{array}}=O(V^2+E)}
\]

with a linear minimum-finding array and adjacency list, and:

\[
\boxed{T_{\mathrm{heap}}=O((V+E)\log V)}
\]

with a binary heap supporting decrease-key and adjacency list. Here \(V\) is the number of vertices, and \(E\) is the number of edges. For an undirected graph, an adjacency list usually stores each edge twice; this only changes a constant factor in the analysis.

This lesson belongs to the **Computer Science Algorithm Analysis** course, which studies the correctness, time, and memory of algorithms as a function of input size. We will analyze Dijkstra, prove why greedily choosing the vertex with the smallest label works, implement it with arrays and binary heaps, explain decrease-key together with the position mapping table, compare the two approaches by graph density, and identify the cases where Dijkstra cannot be applied.

After this lesson, you will be able to:

- State the non-negative weight condition for Dijkstra to guarantee correctness.
- Distinguish tentative distances from finalized distances.
- Explain the edge relaxation operation and predecessor update.
- Describe Dijkstra using an array to find the minimum by linear scan.
- Analyze a binary heap and the insert, extract-min, and decrease-key operations.
- Explain why a mapping from vertex to heap position is needed when supporting decrease-key.
- Derive the complexities \(O(V^2+E)\) and \(O((V+E)\log V)\).
- Choose an implementation suitable for sparse or dense graphs.
- Distinguish a heap with decrease-key from the variant that allows duplicate entries and discards stale entries.
- Reconstruct the shortest path using the predecessor array.

## 1. Problem model and applicability condition

Given a directed or undirected graph:

\[
G=(V,E)
\]

where each edge \((u,v)\) has weight \(w(u,v)\). We choose a source vertex \(s\) and need to find the shortest distance from \(s\) to each reachable vertex.

The length of a path is the sum of the weights of the edges on the path:

\[
w(P)=\sum_{e\in P}w(e).
\]

The shortest distance from \(s\) to \(v\) is denoted:

\[
\delta(s,v)=\min_{P:s\leadsto v}w(P).
\]

If there is no path from \(s\) to \(v\), we define the distance by convention as \(+\infty\).

### Important condition

Dijkstra requires all edge weights to be non-negative:

\[
\boxed{w(u,v)\geq 0\quad\forall (u,v)\in E.}
\]

A weight of \(0\) is allowed. Negative weights are not, because a path thought to be optimal could later be improved upon encountering a negative edge.

Dijkstra is not a shortest-path algorithm for every weighted graph. If the graph has negative edges, another suitable algorithm can be used, such as Bellman–Ford when handling negative edges and detecting negative cycles reachable from the source is needed.

### Some input assumptions

- The graph may be disconnected.
- There may be multiple paths with the same shortest length.
- There may be parallel edges between two vertices.
- There may be self-loops, though non-negative self-loops do not reduce distances.
- Weights can be integers or floating-point numbers, provided addition and comparison are performed reliably according to the model in use.

## 2. Graph representation

How the graph is represented affects the cost of traversing edges.

### Adjacency list

For each vertex \(u\), store the list of outgoing edges:

\[
Adj[u]=\{(v,w(u,v))\mid (u,v)\in E\}.
\]

The total space of the adjacency list is \(O(V+E)\). When scanning the adjacency list of \(u\), we only inspect the edges actually leaving \(u\).

This is the representation commonly used with heap-based Dijkstra, especially when the graph is sparse.

### Adjacency matrix

Matrix \(A\) has \(V\times V\) cells. Cell \(A[u][v]\) stores the edge weight or a value indicating no edge.

The memory is \(O(V^2)\). To scan the row of a vertex, we scan \(V\) positions, including positions with no edge.

An adjacency matrix is often convenient for dense graphs or when quickly checking whether an edge exists between two vertices.

### Choosing a representation

| Representation | Memory | Scanning outgoing edges of a vertex |
|---|---:|---:|
| Adjacency list | \(O(V+E)\) | \(O(\deg^+(u))\) |
| Adjacency matrix | \(O(V^2)\) | \(O(V)\) |

The notation \(\deg^+(u)\) is the number of outgoing edges of vertex \(u\). For an undirected graph, the number of items in the adjacency list of \(u\) is the degree of that vertex, if each edge is stored at both endpoints.

## 3. State of Dijkstra

Dijkstra maintains three main kinds of information:

- \(dist[v]\): the best known length of a path from \(s\) to \(v\).
- \(parent[v]\): the vertex immediately before \(v\) on the best currently known path.
- \(settled[v]\): indicates whether the distance of \(v\) has been finalized.

Initialization:

\[
dist[s]=0
\]

and:

\[
dist[v]=+\infty\quad\text{for }v\neq s.
\]

All vertices are initially unsettled, and their predecessors are undefined.

### Tentative distance and finalized distance

A label \(dist[v]\) is not always the true shortest distance. It is only the best length found from the paths examined so far.

When Dijkstra selects the unsettled vertex with the smallest \(dist\), that vertex's distance becomes fixed. We call this operation settling/finalizing the vertex.

With non-negative weights, after \(u\) is settled:

\[
dist[u]=\delta(s,u).
\]

There is no need to settle a vertex with label \(+\infty\). If the smallest remaining vertex has infinite distance, all unsettled vertices are unreachable from the source and the algorithm can stop.

## 4. The edge relaxation operation

Once vertex \(u\) is settled, we examine an edge \((u,v)\) with weight \(w(u,v)\). If going through \(u\) produces a better path to \(v\), we update the label.

The new candidate is:

\[
candidate=dist[u]+w(u,v).
\]

Improvement condition:

\[
dist[u]+w(u,v)<dist[v].
\]

When the condition holds, update:

\[
dist[v]\leftarrow dist[u]+w(u,v),
\]

\[
parent[v]\leftarrow u.
\]

This operation is called edge relaxation.

### Relaxation pseudocode

~~~text
RELAX(u, v, w):
    candidate = dist[u] + w
    if candidate < dist[v]:
        dist[v] = candidate
        parent[v] = u
~~~

In the heap-based implementation, if \(v\) is currently in the heap, then after updating \(dist[v]\), we must also call decrease-key to restore the heap property.

Only update when there is a strict improvement. If the new path equals the known path, there is no need to change the predecessor; this also avoids unnecessary changes when there are multiple paths of the same length.

## 5. Greedy idea and invariant

In each iteration, Dijkstra selects the unsettled vertex with the smallest label:

\[
u=\arg\min_{v:\neg settled[v]}dist[v].
\]

Then it settles \(u\) and relaxes all outgoing edges from \(u\).

Why can we immediately settle the vertex with the smallest label? Because all edges have non-negative weights. Any other path to \(u\) must pass through some unsettled vertex; the remaining part of the path cannot decrease the total length below the smallest label currently being chosen.

### Invariant

At the start of each iteration:

1. Every settled vertex has a distance equal to the true shortest distance from the source.
2. For every unsettled vertex, \(dist[v]\) is the smallest length among paths from the source to \(v\) whose intermediate vertices are settled and whose final edge can go to \(v\).
3. Every finite distance label is the length of an actual path from the source.

When settling the vertex with the smallest label, the first invariant is extended by one vertex. Relaxing the edges of that vertex produces new candidates for the unsettled vertices.

### Intuitive proof via the first diverging point

Suppose \(u\) is the unsettled vertex with the smallest \(dist[u]\), yet there still exists a shorter path to \(u\). Consider such a shortest path and let \(x\) be the first vertex on the path that is not yet settled; let \(y\) be the vertex immediately before \(x\).

Since \(y\) was settled before \(u\), when processing \(y\), the algorithm already relaxed the edge \((y,x)\). Therefore:

\[
dist[x]\leq \delta(s,y)+w(y,x)=\delta(s,x).
\]

Because the weights are non-negative, a prefix of the shortest path to \(u\) is no longer than the whole path. It follows that:

\[
dist[x]\leq \delta(s,u).
\]

On the other hand, \(u\) was chosen with the smallest label among unsettled vertices, so:

\[
dist[u]\leq dist[x].
\]

Combining with the fact that every finite label is the length of an actual path, we have:

\[
\delta(s,u)\leq dist[u]\leq dist[x]\leq\delta(s,u).
\]

Therefore \(dist[u]=\delta(s,u)\), contradicting the assumption. The selected vertex has the optimal distance and can be settled.

The non-negativity condition is essential in this argument.

## 6. Dijkstra using an array for linear minimum search

The simplest way to choose the unsettled vertex with the smallest distance label is to scan the entire distance array.

In each iteration:

1. Traverse the unsettled vertices.
2. Find the vertex with the smallest \(dist\).
3. Settle that vertex.
4. Traverse outgoing edges and relax them.

### Pseudocode with adjacency list

~~~text
DIJKSTRA_ARRAY(G, s):
    for each vertex v:
        dist[v] = INF
        parent[v] = NIL
        settled[v] = false

    dist[s] = 0

    repeat at most V times:
        u = NIL

        for each vertex v:
            if not settled[v] and
               (u == NIL or dist[v] < dist[u]):
                u = v

        if u == NIL or dist[u] == INF:
            break

        settled[u] = true

        for each edge (u, v, w) in Adj[u]:
            if not settled[v] and dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u

    return dist, parent
~~~

Here finding the minimum uses a linear scan over \(V\) vertices. Relaxing an edge with an adjacency list is done when the head vertex of the edge is settled.

### Why is it called the array approach?

We store the distance labels and settled status in arrays of size \(V\). There is no heap structure. Extracting the smallest vertex is performed by a linear scan over all unsettled vertices.

This is a simple priority queue in which finding the minimum takes \(O(V)\), while updating a label during relaxation is just an \(O(1)\) array assignment.

## 7. Time analysis of the array approach

There are at most \(V\) iterations. Each iteration finds the unsettled vertex with the smallest label by scanning \(V\) vertices:

\[
T_{\mathrm{select}}=O(V^2).
\]

Each vertex is settled at most once. With an adjacency list, each edge is examined at most once when processing its starting vertex:

\[
T_{\mathrm{relax}}=O(E).
\]

Therefore:

\[
\boxed{
T_{\mathrm{array}}=O(V^2+E).
}
\]

In a simple graph, \(E=O(V^2)\), so it is often written as:

\[
T_{\mathrm{array}}=O(V^2).
\]

For a dense graph with \(E=\Theta(V^2)\), the time is \(\Theta(V^2)\). For a sparse graph with \(E=O(V)\), the array scan still dominates and the time is \(O(V^2)\).

### If using an adjacency matrix

Each iteration to pick the smallest vertex still takes \(O(V)\), totaling \(O(V^2)\). After settling a vertex, scanning the entire matrix row to find outgoing edges also takes \(O(V)\). Over at most \(V\) vertices, the row scanning part is \(O(V^2)\).

Therefore, Dijkstra using an array and an adjacency matrix has time:

\[
\boxed{O(V^2)}
\]

and is often the natural choice for dense graphs stored as a matrix.

## 8. Memory of the array approach

Besides the graph structure, the algorithm needs:

- Array \(dist\): \(O(V)\).
- Array \(parent\): \(O(V)\).
- Array \(settled\): \(O(V)\).
- A few control variables: \(O(1)\).

Thus, the auxiliary memory is:

\[
\boxed{O(V).}
\]

If including the graph as well:

- Adjacency list: \(O(V+E)\).
- Adjacency matrix: \(O(V^2)\).

One must distinguish the auxiliary memory of the algorithm from the memory of the input representation. When comparing two implementations, use the same graph representation or state the difference clearly.

## 9. What is a binary heap?

A binary heap is a nearly complete binary tree stored in an array. For a min-heap, the key of each node is no greater than the keys of its children:

\[
key(parent(i))\leq key(i).
\]

Therefore, the element with the smallest key is always at the root of the heap.

Binary heaps are commonly used to implement priority queues. In Dijkstra, a vertex's key is its distance label \(dist[v]\).

### Storing the heap in an array

With \(0\)-based indexing:

- Parent of node at \(i>0\):

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor.
\]

- Left child:

\[
left(i)=2i+1.
\]

- Right child:

\[
right(i)=2i+2.
\]

A heap with \(N\) elements has height \(H=O(\log N)\). Therefore, operations traversing a path from a leaf to the root or from the root to a leaf take \(O(\log N)\).

### Main operations

| Operation | Meaning | Time |
|---|---|---:|
| insert | Add a new entry | \(O(\log N)\) |
| find-min | Read the smallest element at the root | \(O(1)\) |
| extract-min | Retrieve and remove the smallest element | \(O(\log N)\) |
| decrease-key | Decrease the key of an existing entry | \(O(\log N)\) |

In Dijkstra, extract-min selects the next vertex to settle; decrease-key updates the priority when a shorter path is found.

## 10. Binary heap insert and extract-min

### Insert

To add a new entry:

1. Place the entry at the end of the heap array.
2. Compare its key with its parent's key.
3. If smaller than the parent, swap the two entries.
4. Repeat until there is no violation or it reaches the root.

This operation is called sift-up or bubble-up. The path has length at most the heap height, so:

\[
T_{\mathrm{insert}}=O(\log N).
\]

### Extract-min

To retrieve the smallest element:

1. Save the element at the root to return.
2. Move the last element of the array to the root.
3. Remove the last slot.
4. Compare the new element at the root with its two children.
5. Swap with the child that has the smaller key if needed.
6. Repeat until the min-heap property is restored.

This operation is called sift-down or bubble-down. Since it traverses at most the height of the heap:

\[
T_{\mathrm{extract-min}}=O(\log N).
\]

Reading the root without removing it takes only \(O(1)\), but Dijkstra must remove settled vertices from the queue so as not to select them again.

## 11. What is decrease-key?

Suppose the heap currently contains an entry representing vertex \(v\) with current key \(12\). When relaxing an edge, we find a new path of length \(7\). We need to change the key of \(v\) from \(12\) down to \(7\).

The operation of updating a key downward is called decrease-key:

\[
key[v]\leftarrow newKey,\qquad newKey<key[v].
\]

In a min-heap, a smaller key may cause the entry to violate its relationship with its parent node. Therefore, after decreasing the key, we perform sift-up:

~~~text
DECREASE_KEY(H, i, newKey):
    assert newKey <= H[i].key
    H[i].key = newKey

    while i > 0:
        p = parent(i)
        if H[p].key <= H[i].key:
            break

        swap(H[p], H[i])
        i = p
~~~

Since the entry can only move up along a path from its current position to the root, the time is:

\[
\boxed{T_{\mathrm{decrease-key}}=O(\log N).}
\]

If the key does not actually decrease, this operation must not be used as an arbitrary update. Increasing a key in a min-heap requires sift-down and is a different operation.

## 12. Why does the heap need to know the position of each vertex?

In a heap storing pairs \((dist[v],v)\), when relaxing an edge to \(v\), we must find the entry of \(v\) in the heap to decrease its key. If we only have the heap array, finding the position of \(v\) by a linear scan can take \(O(V)\), defeating the benefit of decrease-key.

The solution is to maintain a position array:

\[
pos[v]=\text{current index of vertex }v\text{ in the heap}.
\]

If \(v\) is not in the heap, we set:

\[
pos[v]=NIL.
\]

Whenever two entries at positions \(i,j\) are swapped, both mappings must be updated:

\[
pos[heap[i]]\leftarrow i,
\qquad
pos[heap[j]]\leftarrow j.
\]

Thanks to this, the position of a vertex can be found in \(O(1)\), and then sift-up is performed in \(O(\log V)\).

### The position table is part of the heap structure

A heap supporting efficient decrease-key in Dijkstra typically consists of:

- A heap array containing vertices or priority entries.
- Corresponding priority keys, usually taken from \(dist[v]\).
- An array \(pos\) mapping vertices to positions.
- The current heap size.

If you forget to update \(pos\) after a swap, the decrease-key operation may affect the wrong entry and produce incorrect results.

## 13. Operations of an indexed binary heap

An indexed binary heap uses the vertex as the identifier of an entry and keeps a position array for direct access.

### Swapping two entries

~~~text
SWAP(i, j):
    swap(heap[i], heap[j])
    pos[heap[i]] = i
    pos[heap[j]] = j
~~~

Updating \(pos\) after swapping is mandatory.

### Inserting a vertex

~~~text
INSERT(v):
    heap[size] = v
    pos[v] = size
    size = size + 1
    SIFT_UP(pos[v])
~~~

The new vertex is added at the end and then moves up if its key is smaller than its parent's.

### Decreasing a key

~~~text
DECREASE_KEY(v, newDistance):
    i = pos[v]
    assert i != NIL
    dist[v] = newDistance
    SIFT_UP(i)
~~~

If using \(dist[v]\) as the key in the comparator, after updating \(dist[v]\), sift-up must be called immediately to restore heap order.

### Extracting the minimum

~~~text
EXTRACT_MIN():
    u = heap[0]
    SWAP(0, size - 1)
    size = size - 1
    pos[u] = NIL

    if size > 0:
        SIFT_DOWN(0)

    return u
~~~

In an actual implementation, make sure the position of the extracted element is marked as no longer in the heap, while all remaining entries have accurate \(pos\).

## 14. Dijkstra with a binary heap and decrease-key

We only put the source into the heap at the beginning. Another vertex is inserted for the first time when it obtains a finite label. If a better path is found while the vertex is still in the heap, we use decrease-key instead of inserting a duplicate.

Each unsettled vertex has at most one entry in the heap. On extract-min, the vertex is removed from the heap and marked settled.

### Pseudocode

~~~text
DIJKSTRA_BINARY_HEAP(G, s):
    for each vertex v:
        dist[v] = INF
        parent[v] = NIL
        settled[v] = false
        pos[v] = NIL

    dist[s] = 0
    INSERT(s)

    while heap is not empty:
        u = EXTRACT_MIN()
        settled[u] = true

        for each edge (u, v, w) in Adj[u]:
            if not settled[v]:
                candidate = dist[u] + w

                if candidate < dist[v]:
                    dist[v] = candidate
                    parent[v] = u

                    if pos[v] == NIL:
                        INSERT(v)
                    else:
                        SIFT_UP(pos[v])

    return dist, parent
~~~

In this pseudocode, INSERT and SIFT_UP read keys from the dist array. After updating dist[v], if v is already in the heap, calling SIFT_UP at pos[v] is decrease-key.

Another way to write it is to provide a DECREASE_KEY(v, candidate) function so that it updates dist and adjusts the heap in the same operation. The important thing is that the position of v is accessed directly via pos[v].

### Do not decrease the key of a settled vertex

The condition not settled[v] is necessary. With non-negative weights, when u is extracted with the smallest key, u's distance is already optimal. No subsequent path can decrease the label of a settled vertex.

If an implementation detects an edge improving the distance to a settled vertex, check the weight condition, addition, processing order, or correctness of the heap.

## 15. Time analysis of heap-based Dijkstra

With an indexed binary heap, each vertex is inserted at most once and extracted at most once:

- At most \(V\) insert operations.
- At most \(V\) extract-min operations.
- Each edge is examined at most once from its starting vertex.
- Each successful relaxation may cause one decrease-key or one initial insert for a newly discovered vertex.

The number of successful key updates does not exceed \(E\), because each update corresponds to an edge examination.

The heap has at most \(V\) entries, so insert, extract-min, and decrease-key all take \(O(\log V)\).

Total cost:

\[
O(V\log V)
+
O(V\log V)
+
O(E\log V).
\]

Hence:

\[
\boxed{
T_{\mathrm{heap}}=O((V+E)\log V).
}
\]

If omitting the \(V\) part in a connected graph with many edges, the expression is sometimes written compactly as \(O(E\log V)\). The form \(O((V+E)\log V)\) fully reflects both vertex and edge processing costs, including graphs with few edges.

### Memory

Besides the adjacency list \(O(V+E)\), the algorithm uses:

- \(dist\): \(O(V)\).
- \(parent\): \(O(V)\).
- \(settled\): \(O(V)\).
- \(pos\): \(O(V)\).
- Heap with at most \(V\) entries: \(O(V)\).

Auxiliary memory outside the graph is:

\[
\boxed{O(V).}
\]

Total memory including the adjacency list is \(O(V+E)\).

## 16. Comparison of the two implementations

| Criterion | Linear-scan array | Binary heap with decrease-key |
|---|---:|---:|
| Finding smallest vertex | \(O(V)\) | \(O(1)\) reading root |
| Extracting and deleting minimum | \(O(V)\) due to scanning | \(O(\log V)\) |
| Updating label | \(O(1)\) in array | \(O(\log V)\) with decrease-key |
| Total time with adjacency list | \(O(V^2+E)\) | \(O((V+E)\log V)\) |
| Auxiliary memory | \(O(V)\) | \(O(V)\) |
| Typical suitability | Dense graphs, simple implementation | Sparse graphs, needing fewer minimum searches |

### Sparse graphs

If \(E=O(V)\), the array approach still takes \(O(V^2)\) due to scanning for the minimum. The binary heap has time:

\[
O(V\log V).
\]

For sufficiently large sparse graphs, the heap is usually more advantageous asymptotically.

### Dense graphs

If \(E=\Theta(V^2)\), the array approach has time:

\[
O(V^2).
\]

The binary heap has time:

\[
O(V^2\log V).
\]

In this model, a linear-scan array can be better. In particular, if the graph is already stored as an adjacency matrix, every iteration must scan an entire matrix row; using a heap does not eliminate that cost.

### There is no single best choice in all cases

The decision also depends on:

- Edge density.
- Graph representation.
- Memory access cost.
- Constant factors of the heap and the array.
- Key size and comparison cost.
- Requirements for simplicity, testability, and maintainability.

Asymptotic analysis helps choose an initial direction; empirical measurement with representative data helps evaluate actual performance.

## 17. Trace example of Dijkstra and decrease-key updates

Consider a directed graph with edges:

| Edge | Weight |
|---|---:|
| \(s\to a\) | 4 |
| \(s\to b\) | 1 |
| \(b\to a\) | 2 |
| \(b\to c\) | 5 |
| \(a\to c\) | 1 |
| \(a\to d\) | 7 |
| \(c\to d\) | 3 |

The source is \(s\). Initially:

\[
dist[s]=0,\qquad
dist[a]=dist[b]=dist[c]=dist[d]=\infty.
\]

### Step 1 — Settle source \(s\)

Extract \(s\) from the heap. Relax two edges:

- \(s\to a\): \(dist[a]=4\).
- \(s\to b\): \(dist[b]=1\).

The heap has priority entries \(b:1\), \(a:4\).

### Step 2 — Settle \(b\)

Extract \(b\) because the smallest key is \(1\). Examine edges:

- \(b\to a\): candidate \(1+2=3\), better than \(4\). Decrease key of \(a\) from \(4\) to \(3\).
- \(b\to c\): candidate \(1+5=6\), so \(dist[c]=6\) and insert \(c\).

The heap currently has \(a:3\), \(c:6\).

### Step 3 — Settle \(a\)

Extract \(a\) with distance \(3\). Examine:

- \(a\to c\): candidate \(3+1=4\), better than \(6\). Decrease-key of \(c\) from \(6\) to \(4\).
- \(a\to d\): candidate \(3+7=10\), insert \(d\) with key \(10\).

The heap currently has \(c:4\), \(d:10\).

### Step 4 — Settle \(c\)

Extract \(c\) with distance \(4\). Examine edge:

- \(c\to d\): candidate \(4+3=7\), better than \(10\). Decrease-key of \(d\) from \(10\) to \(7\).

The heap currently has \(d:7\).

### Step 5 — Settle \(d\)

Extract \(d\) with distance \(7\). There are no improving edges.

Result:

| Vertex | Distance from \(s\) | Predecessor |
|---|---:|---|
| \(s\) | 0 | NIL |
| \(a\) | 3 | \(b\) |
| \(b\) | 1 | \(s\) |
| \(c\) | 4 | \(a\) |
| \(d\) | 7 | \(c\) |

The example shows that decrease-key is not just a heap detail: it reflects discovering a better path after a vertex is already present in the priority queue.

## 18. Path reconstruction using predecessor

Dijkstra usually returns both the distance array and the predecessor array. If the path from \(s\) to \(t\) is needed, start from \(t\) and trace backward:

\[
t,\ parent[t],\ parent[parent[t]],\ldots
\]

until reaching \(s\) or NIL. Then reverse the sequence of vertices to obtain the path in the direction from source to target.

### Pseudocode

~~~text
RECONSTRUCT_PATH(parent, s, t):
    if t != s and parent[t] == NIL:
        return NO_PATH

    path = empty list
    v = t

    while v != NIL:
        append v to path
        if v == s:
            break
        v = parent[v]

    if last(path) != s:
        return NO_PATH

    reverse(path)
    return path
~~~

A simple path in the graph has at most \(V-1\) edges, so reconstruction time is \(O(V)\) in the general case and proportional to the number of vertices on the path. Result memory is \(O(V)\) in the worst case.

If only distances are needed, keeping predecessors is not necessary. If all paths are needed or one wants to list all shortest paths, the problem is more complex: tied predecessors must be stored and the possibility of multiple equal-length paths must be handled.

## 19. Heap with decrease-key and heap with duplicate entries

There is a variant of Dijkstra that uses a priority queue library that does not support decrease-key. When a better distance is found, instead of locating and modifying the old entry, the algorithm inserts a new entry:

\[
(newDist,v).
\]

The old entry remains in the heap. Upon extraction, if the entry's key no longer equals \(dist[v]\), we discard it because it is a stale entry.

### Pseudocode of the lazy variant

~~~text
push (0, s)

while heap is not empty:
    (du, u) = extract_min()

    if du != dist[u]:
        continue

    for each edge (u, v, w):
        candidate = du + w

        if candidate < dist[v]:
            dist[v] = candidate
            parent[v] = u
            push (dist[v], v)
~~~

This variant does not use decrease-key. Each successful relaxation creates a new entry. The number of insertions can reach \(O(E)\), so the heap can contain \(O(E)\) entries during execution.

For a simple graph, \(E=O(V^2)\), so:

\[
\log E=O(\log V).
\]

Therefore, for a simple graph, a commonly used bound is \(O((V+E)\log V)\). For a multigraph with a number of edges much larger than \(V^2\), the heap can contain \(O(E)\) entries and the heap size must be retained in the analysis. A general bound, including the cost of initializing state arrays, is \(O(V+(E+1)\log(E+1))\).

### Comparison of the two approaches

| Feature | Indexed heap with decrease-key | Lazy heap with duplicate entries |
|---|---|---|
| One entry per waiting vertex | Yes | Not necessarily |
| Needs position array \(pos\) | Yes | No |
| Updating a better label | Modify old entry | Insert new entry |
| Stale entries | Not created from decrease-key | Discarded on extract-min |
| Heap size | \(O(V)\) | Can be \(O(E)\) |
| Implementation | Requires managing positions and swaps | Often simpler if a library is available |

Both approaches can be correct. When reporting complexity, clearly state whether a heap with decrease-key or a lazy heap is being used, and do not mix operations from the two models.

## 20. Edge cases and implementation bugs

### Unreachable vertices

If the heap is empty or the smallest remaining vertex label is \(+\infty\), stop the algorithm. The remaining unsettled vertices are unreachable from the source; their distances remain \(+\infty\).

### Zero weights

Edges of weight \(0\) are valid. The algorithm remains correct because the required condition is non-negative weights, not positive.

### Parallel edges

If there are multiple edges from \(u\) to \(v\), each edge can be relaxed. An edge with a smaller weight can improve the label. If desired, one can preprocess to keep the smallest edge between each pair of vertices, though this is not required.

### Self-loops

For an edge \((u,u)\) with non-negative weight, the candidate \(dist[u]+w\) is no smaller than \(dist[u]\), so it does not improve the label.

### Multiple paths of equal length

Using the strict improvement condition \(<\) will keep the first predecessor found. If all shortest paths need to be stored, equality cases must be handled separately and carefully with \(0\)-weight cycles.

### Integer overflow

If bounded integers are used, the calculation \(dist[u]+w\) can overflow. Choose a wide enough type or check before adding. The value INF must also be chosen so that addition does not cause overflow.

### Floating-point comparisons

With floating-point weights, representation errors can affect comparisons. An appropriate arithmetic model and comparison rule must be defined. One should not arbitrarily add an epsilon without analyzing its impact on correctness.

### Updating the heap but forgetting the position array

If two entries are swapped without updating \(pos\), subsequent decrease-key calls may target the wrong vertex. This is a common implementation bug in indexed heaps.

### Updating distance without adjusting the heap

If \(dist[v]\) is decreased without sifting up, the element may sit below a parent with a larger key. The next extract-min may return the wrong vertex.

### Failing to skip stale entries in a lazy heap

If using a heap that allows duplicate entries without checking the popped key against \(dist[u]\), a vertex may be processed repeatedly with old distances, increasing work and potentially causing confusion in updates.

## 21. When is Dijkstra unsuitable?

Dijkstra does not correctly solve the shortest-path problem when there are negative edges. Example:

\[
s\to a:2,\qquad s\to b:5,\qquad b\to a:-10.
\]

Dijkstra may settle \(a\) with distance \(2\) before processing \(b\), yet the path \(s\to b\to a\) has total weight \(-5\). The settled distance is wrong.

Some algorithm selection guidelines:

- **BFS:** suitable when all edges have the same weight, such as weight \(1\).
- **0–1 BFS:** suitable when edge weights are only \(0\) or \(1\).
- **Dijkstra:** suitable when all weights are non-negative.
- **Bellman–Ford:** handles negative edges and can detect negative cycles reachable from the source.
- **Floyd–Warshall:** solves the all-pairs shortest paths problem in graphs with a moderate number of vertices, at cost \(O(V^3)\).

Choosing the algorithm must be based on weight conditions, the number of source queries, and graph size.

## 22. Procedure for analyzing Dijkstra

When reading or designing a Dijkstra implementation, follow these steps:

1. **Check the weight condition:** all edges must be non-negative.
2. **Identify the graph representation:** adjacency list or adjacency matrix.
3. **Identify the state:** arrays dist, parent, and settled.
4. **Identify the minimum-selection structure:** array scan, indexed binary heap, or lazy heap.
5. **Describe relaxation:** improvement condition and predecessor update.
6. **If using decrease-key:** specify how to locate a vertex's position in the heap and how to update it after each swap.
7. **Count operations:** number of settled vertices, edges examined, inserts, extract-mins, and decrease-keys.
8. **Compute time:** use the cost of each operation and total call counts.
9. **Compute memory:** include the graph, heap, position array, and state arrays.
10. **Consider density:** compare \(O(V^2+E)\) with \(O((V+E)\log V)\).
11. **Check edge cases:** unreachable vertices, zero weights, negative numbers, overflow, and multiple tied paths.
12. **State the variant:** heap with decrease-key or lazy heap with duplicate entries.

### Sample analysis report

“The graph has \(V\) vertices and \(E\) edges, stored using an adjacency list. Dijkstra uses an indexed binary min-heap; each waiting vertex has at most one entry and array pos maps vertices to positions in the heap. There are at most \(V\) inserts, \(V\) extract-mins, and \(O(E)\) successful key updates. Each heap operation takes \(O(\log V)\), and each edge is relaxed in \(O(1)\) outside heap operations. Therefore the time is \(O((V+E)\log V)\), and auxiliary memory outside the graph is \(O(V)\). The conclusion assumes all weights are non-negative.”

## 23. Common mistakes

**Using Dijkstra with negative edges.** Then a settled vertex can still be improved, breaking the greedy argument.

**Confusing tentative labels with optimal distances.** Only when extracting the vertex with the smallest label from the priority queue and settling it do we know its distance is optimal under the non-negative weight condition.

**Ignoring the minimum-finding cost of the array.** Scanning \(V\) vertices in each iteration incurs \(O(V^2)\) cost, even when the graph is very sparse.

**Assuming a heap is always faster.** A heap improves minimum selection but adds \(O(\log V)\) cost for updates. For dense graphs, array scanning may have a better bound.

**Not maintaining pos.** If locating a vertex by scanning the heap, decrease-key can take \(O(V)\) and lose the benefit of the heap.

**Not updating pos after a swap.** The position array must always reflect the current position of each vertex.

**Decreasing a key without sifting up.** The min-heap property may be broken, causing extract-min to fail.

**Miscounting decrease-key calls.** Each edge is examined at most once; the number of successful relaxations does not exceed \(E\), not \(V\) in general graphs.

**Applying the decrease-key heap formula to a lazy heap.** A lazy heap can contain multiple entries for the same vertex and must discard stale entries; heap size is not necessarily \(O(V)\).

**Ignoring graph representation.** A heap with an adjacency matrix still has to scan matrix rows; to achieve the \(O((V+E)\log V)\) bound, an adjacency list is normally used.

**Not handling INF and overflow.** Adding infinite distance to a weight can cause overflow if safe types and conventions are not chosen.

**Forgetting predecessors when paths are needed.** The dist array only gives lengths; to reconstruct paths, parent or equivalent information must be stored.

## 24. Self-check exercises

### Exercise 1 — Applicability condition

Can Dijkstra be used when the graph has edges of weight \(0\)? Can it be used when there is an edge of weight \(-1\)?

**Answer:** Weight \(0\) is valid because Dijkstra requires non-negative weights. An edge of \(-1\) violates the condition and can cause wrong results.

### Exercise 2 — Array and adjacency list

What is the running time of Dijkstra using a linear-scan array with an adjacency list?

**Answer:** \(O(V^2+E)\): finding the minimum at most \(V\) times, scanning \(V\) vertices each time; total edges relaxed is \(O(E)\).

### Exercise 3 — Binary heap

A heap has \(N\) entries. What are the times of insert, extract-min, and decrease-key?

**Answer:** Each operation takes \(O(\log N)\), because the heap has height \(O(\log N)\). find-min only reads the root so it is \(O(1)\).

### Exercise 4 — Role of pos

Why does an indexed heap need the pos array?

**Answer:** To find the current position of a vertex in the heap in \(O(1)\). Without pos, one would have to scan the heap to locate the vertex before decrease-key.

### Exercise 5 — Updating positions

When swapping heap[i] and heap[j], which entries in the pos array must be updated?

**Answer:** Update pos[heap[i]]=i and pos[heap[j]]=j after swapping.

### Exercise 6 — Operation counts

With an indexed binary heap, what are the maximum numbers of insert, extract-min, and decrease-key operations in Dijkstra?

**Answer:** At most \(V\) inserts, \(V\) extract-mins, and \(O(E)\) decrease-keys or successful key updates, since each corresponds to a successful edge relaxation.

### Exercise 7 — Heap complexity

Derive the time complexity of Dijkstra with an adjacency list and indexed binary heap.

**Answer:** \(O((V+E)\log V)\), because there are \(O(V+E)\) heap operations, each taking \(O(\log V)\), plus edge traversal cost.

### Exercise 8 — Dense graphs

If \(E=\Theta(V^2)\), compare the time bounds of the array approach and the binary heap.

**Answer:** The array approach is \(O(V^2)\); the binary heap is \(O(V^2\log V)\). Array scanning can have a better asymptotic bound on dense graphs.

### Exercise 9 — Lazy heap

If a heap library does not support decrease-key, how can distances be updated?

**Answer:** Insert a new entry with a smaller key. On extract-min, skip the entry if its key no longer equals dist[v]. The heap may contain multiple duplicate entries for a vertex.

### Exercise 10 — Path reconstruction

To reconstruct the path from source \(s\) to target \(t\), what must be stored and how is it performed?

**Answer:** Store parent[v] upon successful relaxation. Start at \(t\), trace back parent to \(s\), then reverse the order. If \(t\) is unreachable, return no path.

## 25. Lesson completion criteria

You have mastered Dijkstra with arrays, binary heaps, and decrease-key when you can:

- Clearly state the condition that all edge weights are non-negative.
- Distinguish tentative labels from finalized distances.
- Describe the relaxation operation and predecessor update.
- Explain why selecting the unsettled vertex with the smallest label is correct.
- Implement finding the minimum via array scanning.
- Derive \(O(V^2+E)\) with an adjacency list and \(O(V^2)\) with an adjacency matrix.
- Describe a binary min-heap stored in an array.
- Explain insert, extract-min, and decrease-key.
- Maintain a consistent pos array after every swap.
- Derive \(O((V+E)\log V)\) for an indexed binary heap.
- Distinguish an indexed heap from a lazy heap with duplicate entries.
- Choose a data structure based on graph density and input representation.
- Reconstruct a path using the parent array.
- Identify bugs caused by negative edges, overflow, INF, or improper heap updates.

Dijkstra combines a greedy strategy with a priority queue structure. Linear array scanning has a minimum-selection cost of \(O(V)\) per iteration, suitable for dense graphs and simple implementations. A binary heap reduces the cost of extracting the minimum and updating labels to \(O(\log V)\); for efficient decrease-key, a mapping from each vertex to its current position in the heap is needed and must be updated after every swap. By keeping clear track of the non-negative weight condition, graph representation, and heap type being used, one can prove correctness and accurately analyze the time and memory of each variant.
