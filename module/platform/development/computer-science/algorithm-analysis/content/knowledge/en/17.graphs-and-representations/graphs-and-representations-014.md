# Path reconstruction and output formatting costs

Many graph algorithms do not only need to determine whether a destination is reachable or compute the distance to it. They also must return the **concrete path**: a list of vertices, a list of edges, or the weights along the path from source to destination. Finding the path and reconstructing/outputting the path have different costs and must be analyzed separately.

In DFS, BFS, Dijkstra, and shortest-path algorithms, we usually store a **parent** (previous vertex) or **predecessor** array. When the algorithm discovers a vertex v via u or finds a better way to reach v through u, it records u as the predecessor of v. After the search finishes, we trace backward from the destination along these pointers to rebuild the path.

If a path has L edges, it has L+1 vertices. Simply constructing and outputting the vertex list already requires time proportional to the output size, namely \(\Omega(L+1)\) in a model where each vertex is written as one unit. Therefore, when evaluating an algorithm, we must separate the costs of searching, path reconstruction, result formatting, and I/O. An algorithm can find a path quickly yet still spend linear time in the number of elements that must be output.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; at the same time we consider lower bounds, complexity, parallel algorithms, I/O costs, and empirical measurement. This lesson belongs to the **Graphs and Representations** chapter and focuses on how to store predecessors, reconstruct paths, compute costs by output size, and choose appropriate output methods.

After this lesson, you can:

- Distinguish the cost of finding a path from the cost of reconstructing and outputting it.
- Use a parent or predecessor array to store path structure.
- Reconstruct a path from destination back to source and then reverse the order.
- Handle cases with no path, source equal to destination, and invalid predecessor chains.
- Analyze the time to reconstruct a path in terms of the number of edges or vertices on the path.
- Compute the total cost when outputting paths to multiple destinations.
- Explain why storing the full path for every vertex can make memory grow quadratically.
- Separate formatting, data transmission, and I/O costs from core algorithm cost.

## 1. Paths and output size

Given a graph \(G=(V,E)\). A path from source s to destination t is a sequence of vertices:

\[
P=(v_0,v_1,\ldots,v_L)
\]

where \(v_0=s\), \(v_L=t\), and each consecutive pair is connected by an edge or a properly directed arc.

If the path has L edges, it has L+1 vertices. One should state clearly whether length is measured by number of edges or number of vertices to avoid an off-by-one discrepancy in formulas.

### 1.1. Source equals destination

If \(s=t\), the path has 0 edges, but the vertex list typically contains one element:

\[
P=(s)
\]

Therefore, the cost of outputting a path should be expressed in terms of L+1 rather than L alone.

### 1.2. No path exists

If no path exists from s to t, the algorithm must explicitly represent the unreachable state, such as returning NOT_FOUND or an optional result containing no path. One should not return an empty list without defining its meaning, because an empty list could be mistaken for uninitialized data or a valid path of 0 vertices.

### 1.3. Output consisting of vertices, edges, or both

Depending on requirements, a path can be represented by a vertex list, an edge-ID list, a list of vertex-edge pairs, or a vertex list accompanied by weights. If the graph has parallel edges, storing only the predecessor vertex may not identify the exact edge chosen. When specific edges must be output, store parent_edge[v] as well.

With variable-length vertex or edge labels, the element count does not fully reflect output size. One must consider the total bytes or characters written.

## 2. Storing paths via predecessors

Instead of storing the entire path when discovering each vertex, algorithms typically store only the vertex immediately preceding it on the chosen path:

\[
parent[v]=u
\]

For the source s, we usually set \(parent[s]=NONE\). If v has not been discovered or is unreachable, parent[v] may also be NONE; hence a reached status or infinite distance is needed to distinguish the source from an unreachable vertex.

### 2.1. Example

Suppose the chosen path is:

\[
A\rightarrow C\rightarrow D\rightarrow F
\]

| Vertex | parent |
|---|---|
| A | NONE |
| C | A |
| D | C |
| F | D |

To reconstruct the path from A to F, we start at F and follow F, D, C, A. This is the reverse order. Reversing the list yields A, C, D, F.

### 2.2. Why do predecessors save memory?

With V vertices, the parent array requires O(V) memory cells. Each reachable vertex only needs to store a single link to its preceding vertex.

If the full path from the source to every vertex is stored, a vertex at depth d requires d+1 elements. The total length of all paths can reach quadratic size. Storing parent defers building the full list until a query is made.

### 2.3. The parent structure must be valid

For a fixed source, the parent pointers typically form a tree rooted at the source over the reachable vertices. Every vertex other than the source has one parent. The parent chain from any vertex must terminate at the source and contain no cycles.

In BFS, parent[v] is usually assigned when v is first discovered. In Dijkstra, parent[v] is updated when a better path via u is found. The update rule must agree with the correctness of the algorithm.

If parent contains a cycle or points to a vertex not on a path from the source, the reconstruction procedure must detect invalid data instead of looping indefinitely.

## 3. Reconstructing a single path

The common approach is to follow parent from the destination back to the source, store the vertices in a temporary list, and then reverse the list.

    function reconstruct_path(source, target, parent, reached, V):
        if source == target:
            return [source]

        if not reached[target]:
            return NOT_FOUND

        reversed_path = empty list
        current = target

        for step = 0 to |V| - 1:
            if current == NONE:
                return INVALID_PARENT_CHAIN

            reversed_path.append(current)

            if current == source:
                reverse(reversed_path)
                return reversed_path

            current = parent[current]

        return INVALID_PARENT_CHAIN

The bound of \(|V|\) steps prevents an infinite loop if parent is corrupted or contains a cycle. A simple path in a V-vertex graph has at most V-1 edges, so a valid chain always terminates at the source within this limit.

If there is no separate reached array, an infinite distance or equivalent status can be used to check whether the destination has been discovered.

### 3.1. Why is tracing backward and reversing correct?

Suppose parent[v] is always the vertex immediately before v on the path from source s. Starting at t and repeatedly moving to parent[current], we obtain:

\[
t,\ldots,v_2,v_1,s
\]

Reversing the list gives:

\[
s,v_1,v_2,\ldots,t
\]

Each consecutive pair in the reversed list has the predecessor relationship in the source-to-destination direction, so it is a valid edge or arc.

### 3.2. Using a stack

One can push the traced-back vertices onto a stack. When popped from the stack, the order will be source to destination. This approach still requires O(L+1) memory. Reversing an array in place and using a stack have the same time and memory orders.

### 3.3. Using recursion to output

    function print_path_to(v, source, parent):
        if v == source:
            print(source)
            return

        if parent[v] == NONE:
            report_not_found()
            return

        print_path_to(parent[v], source, parent)
        print(v)

This approach outputs in source-to-destination order without needing a separate reversed array, but the call stack has depth L+1. Very long paths can cause a stack overflow. If parent is not guaranteed valid, cycle checking or a depth limit must be added.

## 4. Cost of reconstructing a single path

Let L be the number of edges on the path. The vertex list has L+1 elements. Following parent visits each vertex on the path exactly once; appending an element to the temporary list takes O(1) amortized time each, and reversing the list takes O(L+1) operations.

Therefore:

\[
T_{\text{reconstruct}}(L)=O(L+1)
\]

If an explicit vertex list must be returned:

\[
T_{\text{output}}(L)=\Omega(L+1)
\]

This is a lower bound by output size: the algorithm must write at least as many elements as must be returned.

Thus, the cost of reconstructing and outputting a path is:

\[
\boxed{\Theta(L+1)}
\]

in a model where each parent lookup, element append, reversal, and vertex write has constant cost.

### 4.1. Separating search and reconstruction

For BFS on an unweighted graph using an adjacency list:

- BFS from the source has a general bound of O(V+E).
- Reconstructing one path has cost O(L+1).
- Outputting the vertex list requires at least \(\Omega(L+1)\).

If only one path is output:

\[
T=O(V+E+L)
\]

Because a simple path in a BFS tree has L not exceeding V-1, the reconstruction part does not increase the overall order. However, separating them is still necessary when one search result is used to reconstruct paths multiple times, when labels are long, or when I/O dominates.

### 4.2. The longest path can be close to V

For a simple path in a V-vertex graph:

\[
0\leq L\leq V-1
\]

In a graph that is a straight line, the path from one end to the other has V-1 edges. Thus, reconstruction can take O(V); one should not assume every path is short.

### 4.3. Weighted paths

Weights do not change the number of steps following parent. If a path has L edges, it still takes L predecessor transitions and L+1 vertices to output. If edge weights are also output, one additional weight lookup per edge is required; the cost remains O(L) when arithmetic operations and weight lookups have constant cost.

## 5. Reconstruction after BFS and Dijkstra

The parent array is usually constructed during the search, but the parent assignment rule depends on the algorithm.

### 5.1. BFS

When BFS first discovers v from u:

    visited[v] = true
    parent[v] = u
    distance[v] = distance[u] + 1
    enqueue(v)

BFS processes vertices in increasing layers of distance, so discovering v for the first time gives the shortest distance in number of edges from the source. The parent chain reconstructs a shortest path by edge count.

If multiple shortest paths exist, neighbor ordering determines which path is chosen first. The distance does not change, but the vertex list may differ.

### 5.2. Dijkstra

With non-negative edge weights, Dijkstra updates distance and predecessor when a better path is found:

    if dist[u] + weight(u, v) < dist[v]:
        dist[v] = dist[u] + weight(u, v)
        parent[v] = u
        push_or_decrease_key(v)

After the algorithm finishes, tracing parent backward from t to s reconstructs a shortest path by total weight. Standard Dijkstra requires non-negative weights; with negative edges, this correctness conclusion cannot be applied.

If multiple paths have the same weight, a tie-breaking rule must be specified if deterministic output is desired. The implementation must also ensure the parent update rule does not create cycles.

### 5.3. Bellman-Ford and negative cycles

Bellman-Ford handles negative edges and finds finite shortest distances when no reachable negative cycle makes the distance unbounded below.

Parent is updated when a relaxation step improves the distance. If a negative cycle affects the destination, no finite shortest path exists in the usual sense. The negative-cycle state must be handled before reconstructing and outputting results.

### 5.4. Parallel edges

If multiple edges exist between u and v, parent[v]=u identifies only the preceding vertex, not the specific edge. When the chosen edges must be output, store both:

    parent_vertex[v] = u
    parent_edge[v] = edge_id

This is important when parallel edges have different weights or labels.

## 6. Reconstructing paths to multiple destinations

After one search from source s, we can have parent for every reachable vertex. Let \(L_t\) be the number of edges on the reconstructed path to destination t. For a set of destinations Q:

\[
T_{\text{paths}}=O\left(\sum_{t\in Q}(L_t+1)\right)
\]

The formula counts each path list construction separately. If paths share common prefixes, independent reconstruction will trace the same prefix multiple times.

### 6.1. Path-graph example

Consider the tree:

\[
v_0-v_1-v_2-\cdots-v_{n-1}
\]

Take \(v_0\) as the source. The path to \(v_i\) has i edges and i+1 vertices. If paths to all vertices are output, the total number of vertices written is:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\]

The output alone already has size \(\Theta(n^2)\). Even though BFS builds parent in O(V+E)=O(n), outputting all paths explicitly still requires \(\Theta(n^2)\) time.

### 6.2. Outputting the predecessor tree

If users need to query paths later, one can store or output the predecessor tree instead of all paths:

- One parent for each reachable vertex.
- Root ID or component ID if needed.
- Distance if needed.

The tree has at most V-1 edges, so its size is O(V). A path to a specific destination is then reconstructed on demand at cost O(L+1).

### 6.3. Repeated queries

If the same path is requested multiple times, the reconstructed list can be cached to reduce parent-tracing time. In return, memory grows with the total size of the stored paths.

If parent or the graph changes, cached paths may become invalid. The cache must be tied to a data version or invalidated upon updates.

## 7. Do not arbitrarily store full paths for every vertex

A simple implementation is, upon discovering v, to copy u's path and append v:

    path[v] = copy(path[u])
    path[v].append(v)

This is convenient because paths can be returned immediately, but it copies prefixes repeatedly.

In a line tree with n vertices, the path from the source to the i-th vertex has i+1 elements. The total number of stored elements is:

\[
\sum_{i=0}^{n-1}(i+1)=\frac{n(n+1)}2
\]

Memory grows to \(\Theta(n^2)\), whereas the parent array requires only O(n).

### 7.1. Copying cost

If path[v] is created by copying path[u], the work is proportional to the depth of v in the predecessor tree. Total time is:

\[
O\left(\sum_{v\in R}(depth(v)+1)\right)
\]

where R is the set of vertices reachable from the source. On a line tree, this sum is \(\Theta(V^2)\). On a balanced tree, the sum of depths can be near \(O(V\log V)\).

### 7.2. When storing full paths can be reasonable

This approach may be appropriate if the number of destinations is small, paths are short, repeated queries are frequent and memory suffices, or an API needs to hold independent copies. One should compare the one-time construction cost against query and memory costs across the full data lifecycle.

## 8. Lower bounds imposed by output size

Suppose the output must list q vertices. If each vertex is written as a unit, the algorithm needs at least q write operations:

\[
T_{\text{emit}}=\Omega(q)
\]

For a path with L edges, q=L+1:

\[
T_{\text{emit}}=\Omega(L+1)
\]

It is impossible to output an explicit list of many elements in constant time if every element must be written.

### 8.1. Variable-length labels

If vertex names are strings, let \(b_i\) be the number of bytes of the i-th vertex label and \(d_i\) be the number of separator/syntax bytes. Total bytes:

\[
B=\sum_{i=0}^{L}b_i+\sum_i d_i
\]

The write cost is at least \(\Omega(B)\). If parent operations take constant time, construction and writing time is bounded by O(L+1+B). When labels have variable lengths, B reflects output size better than vertex count.

### 8.2. Computation and transmission

Building the list in RAM can be faster than sending it over a network or writing it to a file. Transmission cost depends on byte count, channel throughput, and latency. One should not lump all of it into BFS complexity without stating what model is being measured.

## 9. Formatting and outputting results

After reconstructing the path, the program may convert the data into a text string, a JSON array, a list of edge IDs, weighted records, or binary data. Formatting also has a cost.

### 9.1. String concatenation

If each concatenation creates a new string and copies the entire old content, total copying cost can be superlinear in the final byte count. Use a StringBuilder, a growable buffer, a list of fragments joined once, or a streaming writer.

Analyze by final total bytes and number of allocations/copies, not merely element count.

### 9.2. Streaming output

Writing incrementally to a buffer or stream reduces memory dedicated to the result string and allows transmission to start before the entire text is generated.

However, parent only permits tracing backward from destination to source. To output in source-to-destination order, a list or stack is still needed to reverse the order, unless the protocol allows reverse output.

### 9.3. Buffered I/O

Writing character by character with a small I/O call can trigger many system calls. Buffering groups multiple elements into larger blocks, reducing the number of write calls. Buffering does not reduce total bytes, but it can increase throughput.

### 9.4. JSON and structured formats

JSON has brackets, commas, quotes, and escape characters. Labels containing special characters need escaping, with cost proportional to the number of bytes processed.

The API should clearly specify whether vertices/edges/weights are returned, vertex ordering, how no-path is represented, response size limits, and pagination or streaming behavior.

## 10. I/O costs and result limits

A simple model for the entire task is:

\[
T_{\text{total}}=
T_{\text{search}}+
T_{\text{reconstruct}}+
T_{\text{format}}+
T_{\text{I/O}}
\]

where the components are searching, reconstruction, formatting, and writing/transmitting data, respectively. If asynchronous streaming is used, some parts may overlap, but the additive model is a useful starting point.

### 10.1. Minimum transmission time

If B bytes must be transmitted over a channel with effective throughput R bytes/second, the ideal transmission time cannot be smaller than roughly:

\[
T_{\text{transfer}}\geq\frac{B}{R}
\]

In practice, there are also latency, protocol overhead, encryption, compression, and resource contention. Compression reduces byte count but adds CPU and memory cost.

### 10.2. Output limits

An API may cap the number of vertices or bytes in a single response. If the result exceeds the limit, a clear behavior must be chosen: return an error, paginate, stream, return a file reference, or return the predecessor tree so the client can query individual paths.

One should not silently truncate a path while still reporting success, because a truncated result is no longer a complete path.

### 10.3. Enumerating all paths

A source-destination pair can have many paths. If only one shortest path is needed, a predecessor tree can provide one representative. If all simple paths are required to be listed, the number of paths can grow exponentially in V.

Output time is at least proportional to the total size of all paths output:

\[
\Omega(\text{total number of elements across all output paths})
\]

There is no way to explicitly output an exponential result in time polynomial in V. One must limit the result count or generate lazily as a stream.

## 11. Reconstructing multiple paths from the same tree

One BFS run builds a predecessor tree; each reachable vertex has a unique path in the tree from the source. If paths to multiple destinations are output, the paths may share prefixes. Reconstructing each path independently will trace common prefixes multiple times.

Options:

- Independent reconstruction: simple, cost proportional to total path length.
- Cache requested paths: repeated queries are faster but consume memory.
- Output the predecessor tree once: O(V) data, the client builds paths itself.
- Traverse the tree and reuse prefixes in a buffer: requires designing the output order.

Let depth(v) be the number of edges from the root to v. If paths to all reachable vertices R are output, the total number of output vertices is:

\[
\sum_{v\in R}(depth(v)+1)
\]

Since depth(v) does not exceed V-1 and there are at most V vertices, the sum is bounded by O(V²), achieved on a line tree. On a star tree, every path has only one edge, so the total number of elements is O(V).

Therefore, if BFS builds parent in O(V+E) and then outputs paths to all vertices, the full time must account for:

\[
O\left(V+E+\sum_{v\in R}(depth(v)+1)\right)
\]

One should not report only O(V+E) when the output can be larger.

## 12. Correctness of the predecessor chain

For correct reconstruction, the following conditions are required:

1. The source has parent equal to NONE.
2. Every reachable vertex other than the source has a valid predecessor.
3. The predecessor connects to the current vertex by a properly directed edge/arc.
4. Tracing parent from a reachable vertex eventually reaches the source.
5. The parent chain contains no cycles.

In BFS, parent is assigned when a vertex is first discovered; every parent was already discovered earlier, so the chain leads back to the source.

In Dijkstra, predecessor updates must be consistent with finalizing distances. If tie-breaking rules are used, they must guarantee no parent cycles are formed.

### 12.1. Detecting faulty chains

If V vertices have been traversed without encountering the source, the chain may contain a cycle or corrupted parent data. One can use a local_seen array to detect repeated vertices at O(V) memory cost, or set a step limit to prevent infinite loops without an auxiliary array.

If a parent chain ends at NONE before reaching the source, a partially reversed list must not be returned as a complete path.

### 12.2. Edge validation

If parent data may have been modified or comes from an untrusted source, one can verify that each pair parent[v], v has a valid edge. If parent_edge is stored, verify that the edge ID has the right two endpoints and direction.

Extra validation takes O(L) edge lookups; the concrete lookup cost depends on the data structure.

## 13. Memory

- parent array: O(V).
- parent_edge array if needed: O(V).
- distance array: O(V).
- One reconstructed path list: O(L+1).
- Stack or recursion call stack: O(L+1).
- List of multiple paths: total number of elements across all stored paths.
- Complete JSON/text string: O(B) bytes, where B is the output size.

If streaming is used, the buffer can be bounded by a configurable capacity C, though if the path list is still held in RAM, the list's memory must still be counted separately.

When reporting memory, clarify whether the input graph, parent, constructed paths, and output buffer are included.

## 14. Empirical measurement of reconstruction and output costs

Measure separately:

- Search time.
- Time tracing predecessors.
- Time reversing or building the list.
- Time formatting string/JSON.
- Time writing to file or sending over network.
- Number of vertices, edges, and bytes output.

A single total time figure does not tell whether the bottleneck lies in BFS/Dijkstra or in output.

### 14.1. Test datasets

One can use long lines, stars, balanced trees, multi-component graphs, graphs with multiple equal shortest paths, and graphs with parallel edges. These structures create different relationships between V, L, and total output length.

### 14.2. Counters

Record the number of parent reads, elements appended to the list, reversal operations, formatted bytes, write calls, and buffer size. For a simple path with L edges, the number of predecessor reads does not exceed L when counting transitions from destination back to source; the list has L+1 vertices.

If the step count exceeds V without reaching the source, check for cycles or data corruption.

### 14.3. Comparing parent and full paths

Use the same predecessor tree to compare:

- Approach A: store parent and reconstruct only the queried path.
- Approach B: store full paths for every vertex immediately upon discovery.

Measure construction time, peak memory, and query time. On a line tree, approach B can grow quadratically due to prefix copying; approach A keeps O(V) memory and answers in O(L) on query.

## 15. Design workflow for path reconstruction and output

1. **Determine the output:** vertex list, edges, weights, or all of them.
2. **Choose the pathfinding algorithm:** BFS for unweighted graphs; Dijkstra for non-negative weights; another suitable algorithm when negative edges exist.
3. **Store predecessor at the right time:** following the algorithm's rule.
4. **Distinguish unreachable vertices:** use reached or infinite distance.
5. **Reconstruct from destination:** trace parent with a step limit or cycle check.
6. **Reverse the order:** orient the list from source to destination.
7. **Validate:** the chain must end at the source and consecutive pairs must be properly directed edges.
8. **Calculate size:** L edges have L+1 vertices; variable-length labels require total bytes.
9. **Choose output format:** JSON, text, buffered, or streaming.
10. **Separate costs:** searching, reconstruction, formatting, and I/O.
11. **Consider multiple queries:** count total path lengths, not only number of destinations.
12. **Consider lifecycle:** if the graph or parent changes, invalidate old results.

## 16. Self-check exercises

### Exercise 1: Number of vertices on a path

A path has 7 edges. If outputting the vertex list, how many elements are needed?

**Reference answer:** 8 vertices, because a path with L edges has L+1 vertices.

### Exercise 2: Tracing predecessors backward

Given parent[B]=A, parent[C]=B, and parent[D]=C. To reconstruct the path from A to D, in what order must we trace before reversing?

**Reference answer:** D, C, B, A. Reverse the list to obtain A, B, C, D.

### Exercise 3: Unreachable destination

If destination t has not been discovered during BFS, what should the reconstruction procedure return?

**Reference answer:** NOT_FOUND or a defined no-path status; do not output an incomplete parent chain.

### Exercise 4: Source equals destination

If s=t, how many edges does the path have and how many elements does the vertex list contain?

**Reference answer:** 0 edges and one vertex, namely s.

### Exercise 5: Output lower bound

Why does outputting a path of L+1 vertices require at least \(\Omega(L+1)\) time?

**Reference answer:** Each vertex must be represented in the output, so the algorithm must write at least that many elements.

### Exercise 6: Multiple destinations on a line

A predecessor tree is a line of n vertices, rooted at one end. What is the asymptotic total number of elements if paths from the root to every vertex are output?

**Reference answer:** \(1+2+\cdots+n=n(n+1)/2=\Theta(n^2)\).

### Exercise 7: Storing parent or path?

Why does a parent array usually save more memory than storing full paths to every vertex?

**Reference answer:** Parent stores only one link per vertex, requiring O(V). Full paths copy prefixes and can take \(\Theta(V^2)\).

### Exercise 8: Parallel edges

If there are two parallel edges between u and v with different weights, is parent[v]=u enough to identify the chosen edge?

**Reference answer:** No. One must store parent_edge[v] to identify the exact edge.

### Exercise 9: Dijkstra

When can Dijkstra use parent to reconstruct a shortest path?

**Reference answer:** When edge weights are non-negative and the algorithm is implemented correctly. Parent is updated when a better path is found; tracing parent builds a shortest path.

### Exercise 10: Output and I/O

A program finds paths quickly but must transmit millions of bytes of results. Why can total time still be large?

**Reference answer:** Formatting and transmitting data scale with output size; channel throughput sets a lower bound on transmission time.

## 17. Key takeaways

A path with L edges contains L+1 vertices. Pathfinding algorithms typically store predecessors to avoid copying full paths for every vertex. When results are needed, we trace parent from destination back to source, store the vertices, and then reverse the order. For a single simple path, reconstruction cost is O(L+1), while explicit output requires at least \(\Omega(L+1)\) time in a model where each vertex is one unit.

If only parent is stored, memory is typically O(V). If full paths are stored for every vertex, the total number of elements can grow to \(\Theta(V^2)\), such as on a line tree. When outputting multiple destinations, account for the total length of returned paths; when outputting all paths, output size can grow exponentially.

Separate the costs of searching, reconstruction, formatting, and I/O. Check whether the destination is reachable, ensure the parent chain terminates at the source, store edge IDs if parallel edges exist, and pick an output method suited to the result size. The complexity of a complete algorithm must include the data the user requests to receive.
