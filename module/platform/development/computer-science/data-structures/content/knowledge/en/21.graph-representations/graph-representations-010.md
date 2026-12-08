# Compressed Representations CSR, CSC, and Update Trade-offs

Sparse graphs have far fewer edges than possible vertex pairs. Storing a full V × V adjacency matrix wastes space on every absent edge. **Compressed Sparse Row (CSR)** and **Compressed Sparse Column (CSC)** store primarily non-zero entries alongside row or column delimiters, reducing memory from O(V²) down to O(V+E) for sparse graphs.

CSR and CSC contain the exact same information about an adjacency matrix, yet arrange data along two different axes. CSR groups edges by source vertex, favoring outgoing-neighbor iteration. CSC groups by target vertex, favoring incoming-edge iteration. In return, both are optimized for reading and computing over the compressed structure; arbitrary edge insertions or deletions are typically expensive because contiguous arrays must be shifted or rebuilt.

This lesson belongs to the **Graph Representations** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, focusing on **invariants, operations, and time/space complexity**. This lesson explains the three-array structure of CSR/CSC, construction and conversion, edge queries, zero-weight and parallel edges, and the trade-off between sequential access and dynamic updates.

## 1. Why Do We Need Compressed Sparse Graph Representations?

With V vertices, an adjacency matrix has V² cells. In a directed graph, each cell `A[u,v]` represents an arc from u to v; in an undirected graph, the matrix is symmetric.

If V = 100,000 yet there are only E = 400,000 edges, a dense matrix requires roughly 10¹⁰ cells, whereas an edge list or CSR needs space proportional to V+E.

A **sparse graph** has E small relative to V². There is no fixed density threshold across all systems; the choice depends on data types, index width, allocation costs, and hardware.

CSR/CSC are compressed sparse matrix formats. They avoid storing empty cells while keeping data in contiguous arrays, often yielding strong cache locality during traversal.

## 2. Adjacency Matrix Convention Used in This Lesson

To avoid directional confusion, this lesson uses matrix A with the convention:

\[
A[u,v] = \text{weight of arc }u\rightarrow v.
\]

- Row u holds arcs leaving u.
- Column v holds arcs entering v.
- If no arc u → v exists, that position is not stored.
- If the graph is unweighted, the values array can be omitted, storing only adjacent vertex indices.
- If the graph is undirected, each non-loop edge is typically represented in both `A[u,v]` and `A[v,u]`.

Under this convention:

- **CSR** compresses by rows, so row u is the list of vertices reachable from u.
- **CSC** compresses by columns, so column v is the list of vertices entering v.

Some libraries invert matrix orientation or source/target conventions. When using a specific API, always verify which direction rows and columns represent.

## 3. What Three Arrays Make Up CSR?

CSR typically uses three arrays:

- **indptr**: pointer array of length V+1; delimits the data slice for each row.
- **indices**: column/target vertex index of each stored entry.
- **data**: value or weight corresponding to each index in `indices`.

For row u, the row's entries reside in the slice:

\[
p\in[indptr[u],indptr[u+1]).
\]

Target vertices are `indices[p]`, and weights are `data[p]`.

The `indptr` array has V+1 elements because both the start and end bounds of the final row are needed. Two consecutive values give the number of entries in the row:

\[
outdegree(u)=indptr[u+1]-indptr[u]
\]

provided each arc is stored once in its source row and parallel arcs are kept as separate entries.

### 3.1. CSR Example

Consider a directed graph with weighted arcs:

| Source | Target | Weight |
|---|---|---:|
| 0 | 1 | 4 |
| 0 | 3 | 2 |
| 1 | 2 | 5 |
| 2 | 0 | 7 |
| 2 | 3 | 1 |
| 3 | 2 | 6 |

Adjacency matrix:

~~~text
       col 0  1  2  3
row 0      0  4  0  2
row 1      0  0  5  0
row 2      7  0  0  1
row 3      0  0  6  0
~~~

Non-empty rows:

~~~text
row 0: (1,4), (3,2)
row 1: (2,5)
row 2: (0,7), (3,1)
row 3: (2,6)
~~~

Resulting arrays:

~~~text
indptr  = [0, 2, 3, 5, 6]
indices = [1, 3, 2, 0, 3, 2]
data    = [4, 2, 5, 7, 1, 6]
~~~

Reading row 2:

- `indptr[2] = 3`.
- `indptr[3] = 5`.
- Slice `indices[3:5] = [0, 3]`.
- Slice `data[3:5] = [7, 1]`.

This means arc 2 → 0 has weight 7 and arc 2 → 3 has weight 1.

### 3.2. CSR Invariants

A valid CSR must satisfy:

1. `indptr` has length V+1.
2. `indptr[0] = 0`.
3. `indptr` is non-decreasing.
4. `indptr[V] = len(indices)`.
5. If `data` is present, `len(data) = len(indices)`.
6. Every index in `indices` lies in `[0, V)`.
7. Row u is exactly the slice from `indptr[u]` to `indptr[u+1]`.
8. If sorted column indices are required, `indices` within each row must be non-decreasing.
9. For simple graphs, no two entries in one row share the same target; if parallel edges are allowed, an explicit multiplicity policy is required.

## 4. What Three Arrays Make Up CSC?

CSC uses the same idea but groups entries by **column**:

- **indptr**: pointer array to each column's data slice.
- **indices**: row index of each stored entry.
- **data**: corresponding values.

For column v, entries lie in:

\[
p\in[indptr[v],indptr[v+1]).
\]

Because column v holds arcs entering v, the number of entries in column v is `indegree(v)` when each arc is stored once.

### 4.1. CSC Example of the Same Graph

Using the same matrix from the previous section, grouped by column:

~~~text
col 0: (row 2, 7)
col 1: (row 0, 4)
col 2: (row 1, 5), (row 3, 6)
col 3: (row 0, 2), (row 2, 1)
~~~

CSC arrays:

~~~text
indptr  = [0, 1, 2, 4, 6]
indices = [2, 0, 1, 3, 0, 2]
data    = [7, 4, 5, 6, 2, 1]
~~~

Reading column 2:

- `indptr[2] = 2`.
- `indptr[3] = 4`.
- `indices[2:4] = [1, 3]`.
- `data[2:4] = [5, 6]`.

This means two arcs enter vertex 2: 1 → 2 with weight 5 and 3 → 2 with weight 6.

## 5. Comparing CSR and CSC

| Feature | CSR | CSC |
| --- | --- | --- |
| Data grouping | By row | By column |
| `indices` array | Column indices | Row indices |
| One `indptr` slice | Entries in one row | Entries in one column |
| Directed graph | Edges leaving a vertex | Edges entering a vertex |
| Natural query | Iterate successors / out-neighbors | Iterate predecessors / in-neighbors |
| Directly read degree | Out-degree | In-degree |
| Suited for product | A × x | Aᵀ × x is typically convenient |
| Structural updates | Expensive | Comparably expensive |

CSR is not faster than CSC for every task. Each format optimizes the axis along which it groups data. If a workload frequently needs both outgoing and incoming edges, keeping both formats or building an auxiliary index trades higher memory for speed.

## 6. Building CSR from an Edge List

One way to build CSR in O(V+E) is counting entries per row, computing prefix sums for `indptr`, and then filling `indices` and `data`.

Steps:

1. Compute `counts[u]` equal to the number of arcs with source u.
2. Compute `indptr[0] = 0` and `indptr[u+1] = indptr[u] + counts[u]`.
3. Copy `indptr[0:V]` into write cursors `cursor`.
4. For each edge `(u,v,w)`, write `v` and `w` at `cursor[u]`, then increment `cursor[u]`.
5. Each row lands cleanly in its slice.

Pseudocode:

~~~text
counts = [0] * V

for (u, v, w) in edges:
    counts[u] += 1

indptr[0] = 0
for u in 0..V-1:
    indptr[u+1] = indptr[u] + counts[u]

cursor = copy(indptr[0:V])

for (u, v, w) in edges:
    p = cursor[u]
    indices[p] = v
    data[p] = w
    cursor[u] += 1
~~~

The algorithm makes a fixed number of passes over the edge list, taking O(V+E). It preserves parallel edges because each input record is written as a separate entry. Target order within each row depends on input edge list order; if binary search by target is needed, sort each row afterward.

### 6.1. Python Implementation

~~~python
def build_csr(vertex_count, edges):
    if (
        not isinstance(vertex_count, int)
        or isinstance(vertex_count, bool)
        or vertex_count < 0
    ):
        raise ValueError("vertex_count must be a non-negative integer")

    edge_list = list(edges)
    counts = [0] * vertex_count

    for u, v, weight in edge_list:
        if (
            not isinstance(u, int)
            or isinstance(u, bool)
            or not isinstance(v, int)
            or isinstance(v, bool)
        ):
            raise TypeError("vertex ID must be an integer")
        if not (0 <= u < vertex_count and 0 <= v < vertex_count):
            raise IndexError("vertex out of range")
        counts[u] += 1

    indptr = [0] * (vertex_count + 1)
    for u in range(vertex_count):
        indptr[u + 1] = indptr[u] + counts[u]

    indices = [0] * len(edge_list)
    data = [None] * len(edge_list)
    cursor = indptr[:-1].copy()

    for u, v, weight in edge_list:
        position = cursor[u]
        indices[position] = v
        data[position] = weight
        cursor[u] += 1

    return indptr, indices, data
~~~

This function builds CSR for directed arcs using source-as-row. It preserves duplicate-target entries as distinct arcs; it does not automatically sum weights or deduplicate edges.

If `vertex_count` is 0, `indptr` is `[0]` and `indices` and `data` are empty. If a vertex has no outgoing edges, its two `indptr` delimiters are equal.

### 6.2. Sorting Indices Within Each Row

If binary search or canonical representation is needed, entries within each row can be sorted by target:

~~~python
def sort_csr_rows(indptr, indices, data):
    for u in range(len(indptr) - 1):
        start = indptr[u]
        end = indptr[u + 1]

        pairs = sorted(
            zip(indices[start:end], data[start:end]),
            key=lambda item: item[0],
        )

        indices[start:end] = [v for v, _ in pairs]
        data[start:end] = [weight for _, weight in pairs]
~~~

Counting and filling takes O(V+E). Additional sorting costs:

\[
O\left(\sum_{u\in V} degree^+(u)\log degree^+(u)\right).
\]

If parallel edges exist, sorting by target can still leave multiple entries with the same target; keeping relative order deterministic among them requires an edge ID as a tie-breaker.

## 7. Building CSC and Converting Between Both Formats

CSC can be built directly by counting incoming arcs per vertex and filling by columns. Alternatively, CSC of A is structurally identical to CSR of the transpose matrix Aᵀ.

For each arc u → v in A, when building CSR for Aᵀ, we add arc v → u with the same value. Row v of Aᵀ then corresponds to column v of A.

~~~python
def csr_to_csc(vertex_count, indptr, indices, data):
    transposed_edges = []

    for u in range(vertex_count):
        for p in range(indptr[u], indptr[u + 1]):
            v = indices[p]
            transposed_edges.append((v, u, data[p]))

    # CSR of A^T has the exact structure of CSC of A.
    return build_csr(vertex_count, transposed_edges)
~~~

Conversion scans V rows and E entries, then builds the target format, taking O(V+E) without sorting. The resulting CSC keeps the same edge values and multiplicity as the original CSR.

### 7.1. Do Not Confuse Format Transposition with Arbitrarily Reversing Graph Semantics

For directed graphs, converting CSR to CSC neither deletes edges nor changes graph meaning. It re-groups the exact same matrix A. Only building CSR of Aᵀ flips each arc u → v to v → u.

CSC of A is column-grouped storage of A; in array structure, it mirrors CSR of Aᵀ.

## 8. Querying on CSR and CSC

### 8.1. Iterating Outgoing Edges

With CSR, all outgoing edges from u lie contiguously:

~~~python
def outgoing_edges(u, indptr, indices, data):
    for p in range(indptr[u], indptr[u + 1]):
        yield indices[p], data[p]
~~~

Cost is O(outdegree(u)) because only row u's slice is scanned.

### 8.2. Iterating Incoming Edges

With CSC, all incoming edges to v lie contiguously:

~~~python
def incoming_edges(v, indptr, indices, data):
    for p in range(indptr[v], indptr[v + 1]):
        yield indices[p], data[p]
~~~

Cost is O(indegree(v)).

### 8.3. Checking Whether an Edge Exists

To check u → v:

- Unsorted CSR: scan row u, O(outdegree(u)).
- Target-sorted CSR: binary search, O(log outdegree(u)).
- Unsorted CSC: scan column v for source u.
- Dense adjacency matrix: read `A[u,v]` in O(1), at O(V²) space cost.

With parallel edges, "does an edge exist?" differs from "how many edges?" and "which edges?". Binary search finds one matching entry; finding all duplicate-target entries requires identifying the full equal range or using edge IDs/auxiliary indices.

### 8.4. Counting Degree

In CSR for a directed graph, `outdegree(u)` is `indptr[u+1] - indptr[u]` when each arc has one entry.

In CSC, `indegree(v)` is `indptr[v+1] - indptr[v]`.

For undirected graphs, if each non-loop edge is stored in both directions, each row holds outgoing incidences from that vertex. Self-loops need a consistent convention: store two incidences in the same row so degree equals row length, or store one diagonal entry and add one extra when computing standard degree. Never mix conventions.

## 9. Parallel Edges, Self-Loops, and Weight-0 Values

CSR/CSC are sparse matrix formats, so handling entries at duplicate coordinates must be explicitly decided.

### 9.1. Parallel Edges

Two arcs u → v can be stored in two ways:

- **Keep each edge:** two entries with index v in row u, each holding its own weight or edge ID.
- **Coalesce into one matrix coordinate:** sum, take min/max, or apply an aggregation fitting the problem.

If a specific edge must be deleted or routes distinguished, keep individual edges via edge IDs or edge records. Many sparse matrix libraries temporarily allow duplicate indices yet coalesce them in certain operations; check library semantics before relying on duplicate entries.

### 9.2. Self-Loops

For directed arc u → u, CSR stores an entry with column index u in row u; CSC stores the matching entry in column u.

For undirected graphs, a self-loop has coinciding endpoints. If the model stores adjacency incidences twice so standard degree counts 2, you need two entries or separate metadata. In an adjacency matrix, one diagonal cell typically represents one self-loop, yet degree counts that loop twice.

### 9.3. Weight-0 Edges

Never assume `data[p] = 0` means no edge. A valid edge can have weight 0. In CSR/CSC, edge presence is determined by entries in `indices` and `indptr`, not by `data` values.

Some sparse libraries provide operations to eliminate explicit zeros. If zero-weight edges are meaningful, never invoke those operations blindly; keep a separate edge list/edge ID or use a structure separating presence from value.

## 10. Which Algorithms Fit CSR, and Which Fit CSC?

### 10.1. CSR for Traversing from Source Vertices

CSR is advantageous when algorithms frequently ask "where can we go from u?":

- BFS/DFS along outgoing edges.
- Dijkstra using source-indexed adjacency.
- Push-style PageRank distributing contributions from u to targets.
- Summing outgoing weights or counting out-neighbors per vertex.
- Row-wise matrix-vector multiplication A × x.

In BFS/DFS, each row is scanned once when its vertex is processed; total entries inspected are O(E), giving O(V+E) total time on CSR adjacency.

### 10.2. CSC for Incoming Edge Queries

CSC is advantageous when algorithms need to ask "who points to v?":

- Iterating predecessors of a vertex.
- Finding incoming edges in directed graphs.
- Pull-style algorithms where each vertex gathers contributions from sources.
- Aᵀ × x multiplication or column-wise computations.
- Reverse graph traversal without building a separate adjacency list.

With only CSR, finding all edges entering v can require scanning all E edges. CSC reduces that operation to O(indegree(v)).

### 10.3. Keeping Both CSR and CSC

If a workload frequently traverses both outgoing and incoming directions, both can be stored. Then:

- Memory for `indices`/`data` nearly doubles.
- Every structural update must update both copies.
- Inconsistency risks arise if only one format is modified.
- A shared edge ID is needed to reconcile edges between both copies.

Another option is keeping CSR as the canonical source and building CSC in batches when reverse queries are needed.

## 11. Updating Data: Where CSR/CSC Make Trade-offs

CSR and CSC excel when structure rarely changes. Arbitrary edge insertions/deletions are hard because row/column data are packed contiguously.

### 11.1. Modifying the Weight of an Existing Edge

If exact position `p` in `data` is known, updating `data[p] = new_weight` is O(1).

If only u and v are known:

- CSR row of u may need an O(outdegree(u)) scan.
- If `indices` in the row are sorted, binary search locates the position in O(log outdegree(u)).
- If parallel edges exist, an edge ID or selection policy is needed to pick the right entry.
- CSC behaves symmetrically by searching column v.

Updating values does not alter structure as long as the edge still exists.

### 11.2. Inserting a New Edge

Suppose we want to add u → v to CSR:

- The new entry belongs inside row u's slice.
- Inserting into `indices` and `data` may shift all trailing entries.
- `indptr` delimiters of subsequent rows must be incremented.
- If arrays are fixed-size buffers like NumPy arrays, reallocation or rebuilding is usually required.

With contiguous arrays, a single insertion can cost O(E+V) worst-case. Appending at the end does not automatically produce valid CSR if the new entry belongs in a middle row; you must maintain a separate staging area or rebuild.

CSC has the symmetric issue: a new edge must be inserted into column v and shifts delimiters of later columns.

### 11.3. Removing an Edge

Deleting an entry from the middle of an array requires compacting trailing entries to leave no gaps and updating `indptr`. Worst-case cost is O(E+V).

Using tombstones or marking edges deleted avoids immediate shifting yet forces queries to skip dead entries; memory retains garbage until compaction/rebuild.

With parallel edges, deleting by pair `(u,v)` cannot identify which edge. You need an edge ID or delete-all semantics for the endpoint pair.

### 11.4. Batch Updates

When many edges are added or removed together, it is usually better to:

1. Collect delta edges.
2. Apply duplicate/delete policies by edge ID.
3. Rebuild CSR/CSC once.
4. Swap to the new version once complete.

Rebuilding from an edge list takes O(V+E) once data is prepared; sorting individual rows adds sorting cost. One large batch is typically far more efficient than repeated single insertions/deletions shifting arrays.

## 12. Structures Supporting Dynamic Updates

If the graph changes continuously, use a different structure during the update phase and convert to CSR/CSC for the read/compute phase.

### 12.1. Dynamic Adjacency List

An adjacency list using a vector/list per vertex allows appending edges fairly conveniently. Deleting by edge ID still needs locating the entry or using an auxiliary index; removing from an array shifts elements within that single row.

The advantage is modifying only the affected row/column rather than shifting all E edges. The downside is many small objects/lists, yielding worse locality and higher memory overhead than CSR.

### 12.2. COO or Edge List

Coordinate format (COO) stores each entry as a triple `(row, column, value)`. It is convenient for accumulating new edges and concatenating batches. For efficient repeated computation, sort/coalesce and convert to CSR or CSC.

COO is not optimal for iterating a vertex's full row without an auxiliary index.

### 12.3. LIL and DOK

Some sparse libraries provide:

- **LIL (List of Lists):** each row is a list of entries; more convenient for row-wise edits.
- **DOK (Dictionary of Keys):** maps `(u,v)` coordinates to values; convenient for single-coordinate lookup/update, though unable to hold multiple edges at the same coordinate if keys are strictly `(u,v)`.

These formats usually fit construction/editing phases. Once structure stabilizes, convert to CSR/CSC for computation.

### 12.4. Delta + Base CSR

A hybrid design:

- Base CSR is a large, infrequently changing snapshot.
- Delta adjacency stores new edges added since the last compaction.
- Tombstones or an edge-ID set track deleted edges.
- Queries combine base with delta while filtering tombstones.
- Periodically compact by applying delta to base and building a new CSR.

This avoids rebuilding after every update yet complicates queries and requires managing duplicates between base and delta.

## 13. Memory and Locality

For a CSR with V vertices and E entries:

- `indptr` has V+1 indices.
- `indices` has E indices.
- `data` has E values if weighted.
- Approximate space is O(V+E).

With 32-bit indices and 64-bit weights, `indices` and `data` occupy roughly 12E bytes, plus about 4(V+1) bytes for `indptr`, excluding object/header overhead and alignment. If V or E exceeds 32-bit limits, wider index types are required.

CSC has the same space order. Keeping both nearly doubles edge storage costs.

### 13.1. Locality and Cache

In CSR, a vertex's row lies contiguously in memory. Algorithms scanning neighbors read sequentially, reducing pointer chasing compared to scattered object/list structures.

CSR is especially well suited for:
- Iterating through all edges.
- Linear computations over rows.
- Batch processing and sparse matrix-vector multiplication.
- Large graphs needing minimal per-edge overhead.

CSC offers similar locality when scanning columns. In return, inserting/deleting in contiguous memory costs more than in dynamic structures.

### 13.2. CSR Is Not Always Smaller Than an Adjacency List

CSR usually saves overhead by using dense arrays and fewer objects. However, on tiny graphs, a dense matrix can be simpler and faster; if vertices have very few edges and the runtime uses optimized vectors, memory differences depend on implementation. Do not pick solely by format name; compare actual sizes and workloads.

## 14. Checking CSR/CSC Invariants

A CSR validator should verify:

1. `indptr` has V+1 elements.
2. `indptr` starts at 0 and is non-decreasing.
3. `indptr[-1]` equals the entry count.
4. `indices` values lie within the vertex range.
5. `data`, if present, has the same entry count.
6. Rows are properly segmented.
7. If sorted indices are required, each row is non-decreasing.
8. For simple graphs, duplicate destinations in a row are rejected.
9. For undirected graphs, symmetric entries match according to weight/multiplicity policy.

Basic validator example:

~~~python
def validate_csr(vertex_count, indptr, indices, data=None,
                 require_sorted=False):
    if len(indptr) != vertex_count + 1:
        return False

    if not indptr or indptr[0] != 0:
        return False

    if indptr[-1] != len(indices):
        return False

    if data is not None and len(data) != len(indices):
        return False

    previous = 0
    for pointer in indptr:
        if not isinstance(pointer, int) or isinstance(pointer, bool):
            return False
        if pointer < previous:
            return False
        previous = pointer

    if previous != len(indices):
        return False

    for index in indices:
        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or not 0 <= index < vertex_count
        ):
            return False

    if require_sorted:
        for row in range(vertex_count):
            start = indptr[row]
            end = indptr[row + 1]
            for p in range(start + 1, end):
                if indices[p - 1] > indices[p]:
                    return False

    return True
~~~

A CSC validator performs the exact same array-structure checks, except `indices` holds row indices rather than column indices. To verify an undirected graph, additionally check symmetry between pairs `(u,v)` and `(v,u)` and specify rules for self-loops and parallel edges.

## 15. Testing CSR and CSC Against a Reference Model

A simple edge list can act as a reference oracle. After building CSR:

- Each CSR row must contain exactly the arcs with that source.
- Total entries must match the input arc count if every edge is kept.
- Sum of row lengths equals E.
- Converting CSR to CSC and iterating by columns must recover the exact same set of arcs and weights.
- For directed graphs, total out-degree equals E and total in-degree equals E.

Example:

~~~python
edges = [
    (0, 1, 4),
    (0, 3, 2),
    (1, 2, 5),
    (2, 0, 7),
    (2, 3, 1),
    (3, 2, 6),
]

indptr, indices, data = build_csr(4, edges)
assert validate_csr(4, indptr, indices, data)

csc_ptr, csc_rows, csc_data = csr_to_csc(
    4, indptr, indices, data
)
assert validate_csr(4, csc_ptr, csc_rows, csc_data)

assert indptr == [0, 2, 3, 5, 6]
assert indices == [1, 3, 2, 0, 3, 2]
assert data == [4, 2, 5, 7, 1, 6]

assert csc_ptr == [0, 1, 2, 4, 6]
assert csc_rows == [2, 0, 1, 3, 0, 2]
assert csc_data == [7, 4, 5, 6, 2, 1]
~~~

If parallel edges exist, tests must compare multiplicities or edge IDs rather than turning rows into sets, which drops duplicates.

### 15.1. Edge Cases

- Empty graph V=0, E=0.
- Isolated vertices with zero-length rows/columns.
- Single vertex with no edges.
- Self-loop.
- Multiple parallel edges.
- Edge with weight 0.
- Negative weights if permitted by downstream algorithms.
- Vertex with only outgoing or only incoming edges.
- Boundary vertex indices 0 and V-1.
- Empty rows/columns at the start, middle, and end of `indptr`.

## 16. Choosing CSR, CSC, or Dynamic Structures?

| Workload | Suitable choice | Reason |
| --- | --- | --- |
| Stable graph, heavy outgoing edge traversal | CSR | Each row is contiguous |
| Stable graph, heavy incoming edge queries | CSC | Each column is contiguous |
| Need both directions frequently | CSR + CSC | Avoids scanning all edges for reverse direction |
| Continuous edge updates | Adjacency list/LIL/DOK or delta | Modifies only affected regions |
| Batch data construction | COO/edge list, then CSR/CSC | Easy to collect then compress |
| Very dense matrix | Dense adjacency matrix | O(1) access, may be more efficient |
| Need edge IDs and many parallel edges | Edge list + CSR/CSC with auxiliary edge IDs | Distinguishes individual edges |
| Repeated A × x multiplications | CSR | Iterates by row |
| Repeated Aᵀ × x multiplications | CSC or CSR of Aᵀ | Iterates by column of A |

A real-world system can use different representations across stages: update with adjacency lists or COO, then freeze into CSR/CSC for analysis.

## 17. Common Mistakes

1. **Confusing CSR and CSC.** CSR groups by row; CSC groups by column.
2. **Reading `indices` as source vertex indices in CSR.** With `A[u,v]`, `indices` in row u are target vertices v.
3. **Making `indptr` length V.** You need V+1 delimiters to mark the final end bound.
4. **Forgetting `indptr[V]` equals E.** Trailing entries can be missed or overflow bounds.
5. **Treating `data` equal to 0 as no edge.** A weight-0 edge can still be a valid entry.
6. **Using sets when parallel edges must be kept.** Duplicate destinations get collapsed.
7. **Assuming every library preserves duplicate indices across all operations.** Some operations coalesce or canonicalize them.
8. **Using CSR for frequent incoming queries.** Can force scanning all E edges without CSC.
9. **Inserting mid-array while forgetting to update subsequent `indptr` entries.** Row slicing breaks.
10. **Deleting an entry without compacting data or updating `indptr`.** Subsequent rows read wrong slices.
11. **Keeping both CSR and CSC while updating only one copy.** Both representations fall out of sync.
12. **Thinking CSR-to-CSC conversion reverses graph direction.** CSC of A still represents A; CSR of Aᵀ represents the transpose matrix.
13. **Forgetting self-loop conventions in undirected graphs.** Degrees can be undercounted or double-counted.
14. **Using binary search when `indices` are unsorted.** Results are unreliable.
15. **Omitting sorting costs when reporting build time.** Counting/prefix/fill is O(V+E); sorting each row adds extra cost.

## 18. Practice Exercises and Hints

**Exercise 1.** For CSR of a 5-vertex graph, `indptr = [0, 2, 2, 4, 5, 5]`. How many outgoing edges does each vertex have?

*Hint:* Subtract consecutive delimiters: 2, 0, 2, 1, 0.

**Exercise 2.** Why does `indptr` need V+1 elements instead of V?

*Hint:* Each row needs a start and an end index; the last element marks the end of the final row.

**Exercise 3.** Under the convention that `A[u,v]` is arc u → v, what do `indices` in row u of CSR represent?

*Hint:* Target vertices v of arcs leaving u.

**Exercise 4.** Which operation is CSC suited for that CSR does not support directly?

*Hint:* Listing sources with arcs entering a vertex v.

**Exercise 5.** Does converting CSR of A to CSC of A require reversing edge directions?

*Hint:* No. Structurally it matches CSR of Aᵀ yet stores A by columns; only building CSR of Aᵀ swaps source and target in the matrix.

**Exercise 6.** Is an edge u → v with weight 0 stored in CSR?

*Hint:* Yes. Existence is determined by entries in `indices`/`indptr`, not by non-zero `data`.

**Exercise 7.** A sorted CSR row has 20 neighbors. What is the asymptotic cost of finding a specific target with binary search?

*Hint:* O(log 20), generally O(log outdegree(u)).

**Exercise 8.** Why can inserting an edge into the middle of CSR cost O(E+V)?

*Hint:* Contiguous arrays must shift trailing entries and update `indptr` delimiters of later rows.

**Exercise 9.** An application runs BFS along outgoing edges while also frequently finding all predecessors. Which structures should be maintained?

*Hint:* CSR for BFS/outgoing and CSC for incoming; account for increased memory and update synchronization.

**Exercise 10.** If CSR contains two entries with the same target in one row, can we conclude the data is wrong?

*Hint:* Not necessarily. They could be separate parallel edges; check the graph's and library's duplicate semantics.

## 19. Key Takeaways

- CSR and CSC store sparse matrices in contiguous arrays, avoiding the V² cells of dense matrices.
- CSR consists of **indptr, indices, data**; `indptr` slices data into rows.
- CSC also uses three arrays, with `indptr` slicing data into columns.
- With `A[u,v]` representing u → v, CSR suits outgoing edges and CSC suits incoming edges.
- `indptr` has V+1 elements starting at 0 and ending at E; row/column i spans `[indptr[i], indptr[i+1])`.
- Building CSR/CSC via counting, prefix sum, and array fill takes O(V+E); sorting each row/column adds extra cost.
- CSR of Aᵀ shares structure with CSC of A; converting formats does not reverse data direction.
- Parallel edges require explicit duplicate-keeping or coalescing policies; weight-0 edges remain entries if `indices` stores them.
- Updating a value at a known position can be O(1), whereas arbitrary structural inserts/deletes typically require shifting or O(V+E) rebuilds.
- CSR fits row reads, CSC fits column reads; keeping both supports both directions at higher memory and sync cost.
- Under continuous updates, consider adjacency lists, COO, LIL, DOK, or delta + base CSR with batch compaction.
- Validators must check `indptr` length, monotonicity, final delimiter, `indices` bounds, `data`, and graph edge conventions.

Choose CSR when work is dominated by reading and traversing outgoing edges per vertex; choose CSC when reading incoming edges per vertex. If edge structure changes continually, use an update-friendly representation during mutation phases and compress into CSR/CSC for scanning and computation.
