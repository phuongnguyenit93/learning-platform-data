# Analyzing a Flawed Design Caused by Choosing an Unsuitable Data Structure

A design may pass on small data yet fail as data scales. Sometimes the root cause is neither an algorithm bug nor one slow snippet, but **a data structure that mismatches the workload**. In such cases, micro-optimizing a few lines of code fixes only the surface; the dominant cost stems from how data is stored and accessed.

This lesson analyzes a concrete design flaw: a routing system storing a sparse road network in an **adjacency matrix**. A matrix makes checking a single edge very fast, yet wastes memory quadratically in vertex count and forces neighbor iteration to scan an entire row. For networks with vast numbers of vertices where each vertex connects to only a few others, this is an unsuitable choice.

We will characterize the workload, quantify the costs, replace it with an **adjacency list** or **CSR** depending on update needs, and verify that the new design preserves pathfinding outcomes. At the end, we build a general process to diagnose and fix data-structure mismatches in other systems.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish algorithmic bugs from data-structure selection flaws.
- Describe workloads via element count, link count, density, and operation frequencies.
- Analyze why adjacency matrices fail for large-scale sparse graphs.
- Compare adjacency matrices, adjacency lists, neighbor hash sets, and CSR.
- Estimate memory and complexity from realistic data scales.
- Choose structures based on dominant operations and update requirements.
- Refactor from an adjacency matrix to an adjacency list while preserving graph semantics.
- Design tests verifying identical results before and after switching structures.
- Recognize scenarios where an adjacency matrix remains a good choice.
- Apply this diagnostic workflow to arrays, hash tables, heaps, trees, and other structures.

## 1. Context: A City Road Network

A routing service stores a road network as a graph:

- Each vertex is an intersection.
- Each edge is a road segment connecting two intersections.
- The graph may be undirected for two-way streets, or directed for one-way streets.
- The system routinely runs BFS for fewest-hop paths, or Dijkstra when road segments carry weights.
- Network data is loaded once, queried heavily, and updated only in batches.

Suppose the system has:

\[
V=100\,000\quad\text{vertices},\qquad E=300\,000\quad\text{undirected edges}.
\]

On average, each vertex has only:

\[
\frac{2E}{V}=\frac{600\,000}{100\,000}=6
\]

neighbors. This is a sparse graph: edges grow roughly linearly with vertices, whereas possible vertex pairs grow quadratically.

The primary workload is iterating neighbors and running multi-source pathfinding. Checking "is `u` connected to `v`?" is useful, yet not the sole operation and insufficient to dictate the representation.

## 2. The Flawed Design: Storing the Graph in an Adjacency Matrix

An adjacency matrix uses a 2D array `matrix[u][v]`:

- `True` if an edge exists from `u` to `v`.
- `False` if no edge exists.
- For undirected graphs, adding edge `(u, v)` sets both `matrix[u][v]` and `matrix[v][u]`.

A simple implementation:

~~~python
class MatrixGraph:
    def __init__(self, vertex_count):
        self.n = vertex_count
        self.matrix = [
            [False] * vertex_count
            for _ in range(vertex_count)
        ]

    def add_edge(self, u, v):
        self.matrix[u][v] = True
        self.matrix[v][u] = True

    def has_edge(self, u, v):
        return self.matrix[u][v]

    def neighbors(self, u):
        return [
            v for v in range(self.n)
            if self.matrix[u][v]
        ]
~~~

For small or dense graphs, this is clean and offers one clear advantage: checking an edge takes a single array lookup, O(1).

Trouble arises when applying the same design to a network of 100,000 vertices and only 300,000 edges. The matrix allocates space for every vertex pair, even though almost all pairs have no road connecting them.

### How Is BFS Affected?

BFS on a matrix is typically written:

~~~python
from collections import deque


def bfs_matrix(graph, source):
    distance = [-1] * graph.n
    distance[source] = 0
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v in range(graph.n):
            if graph.matrix[u][v] and distance[v] == -1:
                distance[v] = distance[u] + 1
                queue.append(v)

    return distance
~~~

For each visited vertex, the loop inspects all V columns. If the graph is connected and BFS visits most vertices, check count approaches V², even though each vertex has only a handful of actual neighbors.

This design may produce right answers, yet execution cost is completely out of proportion to actual edges.

## 3. Diagnosis: Workload and Data Structure Are Mismatched

The question to ask is not "is an adjacency matrix a good structure?", but "is an adjacency matrix good for this workload?".

| Characteristic | Road Network Workload | Adjacency Matrix |
|---|---|---|
| Vertex count | Very large | Allocates V² cells |
| Edge count | Sparse, near O(V) | Does not shrink cells when edges are few |
| Neighbor iteration | Very frequent | Scans all V columns |
| Single-edge check | Occasionally used | O(1), very fast |
| Edge updates | Batched | O(1) |
| Memory budget | Tight | O(V²) |

An adjacency matrix optimizes a secondary operation at the cost of making the primary operation (neighbor iteration) and memory prohibitively expensive.

That is the classic symptom of a structure mismatch: optimizing a minor operation by crippling the dominant workload and space footprint.

## 4. Quantifying Wasted Memory

For V = 100,000:

\[
V^2=10^{10}\text{ cells}.
\]

Different representations show the scale of waste:

| Matrix Representation | Estimated Data Payload Size |
|---|---:|
| 1 byte per cell | 10 GB |
| Bit-packed, 1 bit per cell | 1.25 GB |
| Python list-of-lists | Roughly 80 GB just for 8-byte reference slots |

In Python, `[[False] * n for _ in range(n)]` stores references to the singleton `False` in each slot. Not every cell allocates a separate boolean object, yet each cell still consumes an 8-byte pointer slot. Thus 10¹⁰ reference slots already consume roughly 80 GB, excluding list headers, over-allocation, and other program structures.

With 300,000 undirected edges, an adjacency list stores roughly 600,000 endpoints. A CSR using 64-bit offsets and 32-bit neighbor IDs uses roughly:

- Offsets: `(V + 1) × 8 ≈ 0.8 MB`.
- Neighbor IDs: `2E × 4 = 2.4 MB`.
- Total roughly 3.2 MB, excluding metadata or edge weights.

A Python adjacency list has higher per-object overhead than CSR, yet still scales with vertices and edges rather than V². Exact numbers depend on container types, allocation strategy, and whether edge weights are stored.

### Graph Density

For a simple undirected graph, density is computed as:

\[
\rho=\frac{2E}{V(V-1)}.
\]

In this example, density is roughly 0.00006, or 0.006%. Nearly every matrix cell is false. We are paying for an enormous space of possible edges while only a tiny fraction actually exist.

## 5. Time Impact: O(V²) Instead of O(V+E)

| Operation | Adjacency Matrix | Adjacency List |
|---|---:|---:|
| Space | O(V²) | O(V+E) |
| Edge check `(u, v)` | O(1) | O(deg(u)) with a list |
| Iterate neighbors of `u` | O(V) | O(deg(u)) |
| BFS | O(V²) | O(V+E) |
| Add edge | O(1) | O(1) amortized on append |
| Remove edge | O(1) | O(deg(u)+deg(v)) with plain lists |

`deg(u)` is vertex `u`'s neighbor count. BFS over an adjacency list touches each vertex and edge a constant number of times, yielding O(V+E).

On sparse graphs, E is near O(V), so adjacency-list BFS runs in near O(V). A matrix still scans V columns per visited vertex, keeping BFS near O(V²).

If frequent edge lookups are required, use a neighbor `set` instead of a list. Membership checks drop to O(1) expected time, trading off extra memory and hash overhead. Do not add sets automatically if the workload primarily traverses and needs compact storage.

## 6. A Better Design: Adjacency List

An adjacency list stores only existing neighbors for each vertex:

\[
adj[u]=\{v\mid (u,v)\in E\}.
\]

For undirected graphs, each edge is stored in two lists. For directed graphs, it is stored only in the source vertex's list.

A simple implementation for an undirected simple graph:

~~~python
from collections import deque


class ListGraph:
    def __init__(self, vertex_count):
        self.n = vertex_count
        self.adj = [[] for _ in range(vertex_count)]

    def add_edge(self, u, v):
        self._check_vertex(u)
        self._check_vertex(v)
        self.adj[u].append(v)
        self.adj[v].append(u)

    def _check_vertex(self, u):
        if not 0 <= u < self.n:
            raise IndexError("vertex out of range")

    def neighbors(self, u):
        self._check_vertex(u)
        return self.adj[u]

    def bfs(self, source):
        self._check_vertex(source)
        distance = [-1] * self.n
        distance[source] = 0
        queue = deque([source])

        while queue:
            u = queue.popleft()
            for v in self.adj[u]:
                if distance[v] == -1:
                    distance[v] = distance[u] + 1
                    queue.append(v)

        return distance
~~~

An adjacency list stores only edges that exist. When iterating neighbors, the loop runs exactly `deg(u)` times instead of V times.

The code above assumes inputs contain no duplicate edges and require no fast edge deletion. If data can hold duplicates or needs frequent edge checks, select an appropriate policy and adjust the container.

## 7. Choosing Lists, Sets, or CSR for Adjacency Storage

"Adjacency list" is a storage model; the concrete container depends on workload.

| Variant | Pros | Costs / Limits | Best When |
|---|---|---|---|
| `list[list[int]]` | Fast traversal, smaller than sets in Python | Checking/removing a neighbor requires scanning | Heavy BFS/DFS traversals, append updates |
| `list[set[int]]` | O(1) expected membership, automatically deduplicates edges | Higher memory and hash overhead | Frequent edge existence checks |
| CSR (Compressed Sparse Row) | Contiguous data, compact, strong cache locality | Hard to add/remove individual edges; usually rebuilt | Large static or batch-updated graphs |
| Bit matrix / adjacency matrix | O(1) edge check, sequential row scan | O(V²) bits/cells | Dense graphs or small V |

### What Is CSR?

CSR packs all neighbor IDs into a single `neighbors` array, while `offsets[u]` and `offsets[u+1]` slice out `u`'s neighbors:

~~~text
offsets:   [0, 2, 3, 5, 6]
neighbors: [1, 3, 0, 0, 2, 1]

Vertex 0 -> neighbors[0:2] = [1, 3]
Vertex 1 -> neighbors[2:3] = [0]
Vertex 2 -> neighbors[3:5] = [0, 2]
Vertex 3 -> neighbors[5:6] = [1]
~~~

This example illustrates slicing only; a real graph must ensure `neighbors` and `offsets` match all input edges consistently.

CSR excels when the graph rarely changes and is traversed heavily. Because a vertex's neighbors lie contiguously in memory, the CPU gets far better cache locality than across scattered lists or sets.

## 8. Same Problem, Two BFS Implementations

Matrix and adjacency list yield identical BFS results for the same graph. The difference lies in how much work is done.

~~~python
from collections import deque


def bfs_adjacency_list(adjacency, source):
    n = len(adjacency)
    distance = [-1] * n
    distance[source] = 0
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v in adjacency[u]:
            if distance[v] == -1:
                distance[v] = distance[u] + 1
                queue.append(v)

    return distance


def bfs_adjacency_matrix(matrix, source):
    n = len(matrix)
    distance = [-1] * n
    distance[source] = 0
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v, connected in enumerate(matrix[u]):
            if connected and distance[v] == -1:
                distance[v] = distance[u] + 1
                queue.append(v)

    return distance


adjacency = [
    [1, 2],
    [0, 3],
    [0, 3],
    [1, 2],
]

matrix = [
    [False, True,  True,  False],
    [True,  False, False, True ],
    [True,  False, False, True ],
    [False, True,  True,  False],
]

assert bfs_adjacency_list(adjacency, 0) == [0, 1, 1, 2]
assert bfs_adjacency_matrix(matrix, 0) == [0, 1, 1, 2]
~~~

On tiny examples, both run fast and match. That proves nothing about scalability. Complexity reveals the divergence once V grows while E stays sparse.

Proper verification compares results on identical inputs first, then measures time and memory separately across scales. Never extrapolate large-scale performance from a four-vertex example.

## 9. Refactoring Without Changing Data Semantics

When replacing a matrix with an adjacency list, the goal is changing representation while keeping the logical graph intact.

A safe workflow:

1. Lock down conventions: directed vs. undirected; self-loops, parallel edges, and weights allowed or not.
2. Write a converter from matrix to adjacency list.
3. Verify edge counts before and after conversion.
4. Verify symmetry if undirected.
5. Run identical queries on both representations over small datasets.
6. Compare BFS/DFS or path outputs on reference datasets.
7. Benchmark with datasets whose V and E resemble real workloads.
8. Migrate readers/writers to the new structure.
9. Remove the old matrix only after correctness and operational metrics are confirmed.

For simple undirected graphs, total neighbor entries across all lists must equal 2E. For directed graphs, total entries equal E. This simple check catches many conversion bugs.

### Do Not Keep Both Copies Forever

During migration you may keep both representations temporarily for cross-checking, yet once verified, discard the old matrix. Retaining both indefinitely forfeits the memory savings you refactored for.

## 10. Verifying Correctness with Invariants and Tests

After swapping structures, verify both representation invariants and algorithm behavior.

### Adjacency List Invariants

For a simple undirected graph:

- Every vertex `u` has a valid neighbor list.
- Every `v` in `adj[u]` lies in `0..V-1`.
- If `v` is in `adj[u]`, then `u` is also in `adj[v]`.
- No duplicates appear in any list if parallel edges are disallowed.
- Total length across all lists equals 2E.

For directed graphs, drop symmetry and check total length equals E.

### Test Groups to Include

| Group | Example | Bugs Exposed |
|---|---|---|
| Empty graph | V vertices, 0 edges | Out-of-bounds access, assuming edges exist |
| Single vertex | V = 1 | Self-loops and bounds |
| Line graph | 0—1—2—3 | Traversal or distance errors |
| Star graph | One hub linked to many leaves | High-degree vertex handling |
| Disconnected components | Two unlinked groups | Unreachable vertices |
| Dense graph | Nearly all edges present | Cost and representation limits |
| Parallel edges | Two edges on same pair | Duplicate policy |
| Self-loop | `(u, u)` | Self-edge convention |

### Differential Testing

On randomly generated small graphs:

1. Create a canonical edge set.
2. Build both matrix and adjacency list from the exact same edges.
3. Run BFS from each source.
4. Compare distance arrays.
5. Check symmetry and edge-count invariants.

A matrix can act as a simple reference oracle in small tests even though it fails at scale. This turns a structure unsuitable for production into a trustworthy test oracle at small scale.

## 11. When Is an Adjacency Matrix Still the Right Choice?

Do not turn this case study into a dogma "never use an adjacency matrix." Matrices fit when:

- V is small, so V² cells sit comfortably inside the memory budget.
- The graph is dense, with edge counts near V².
- Edge-existence queries happen constantly and require O(1).
- Algorithms routinely scan full rows or all vertex pairs.
- Packed bitsets/matrices allow parallel bit-level operations across edges.

For instance, an interaction graph among a few hundred devices is small enough that a matrix is refreshingly simple. At V = 500, a boolean matrix has just 250,000 cells, an easily acceptable cost.

Good structures match scale and workload. Even the same data may warrant different representations during ingest, processing, and storage.

## 12. Other Examples of Poor Data Structure Choices

The lesson from graphs applies across structures:

| Workload | Error-Prone Choice | Problem | Structures to Consider |
|---|---|---|---|
| FIFO with frequent front pops | Python `list` | Front pop is O(n) due to shifting | `queue` / `deque` |
| Frequent lookups by ID | Scanning a `list` | Search is O(n) | Hash map |
| Repeatedly extracting minimum | Re-sorting a `list` on every insert | Repeated sorting overhead | Min-heap |
| Updating priorities by ID | Heap without index map | Finding the element is O(n) | Indexed heap |
| Prefix/point sum queries | Scanning array every time | O(n) per query | Fenwick tree or segment tree |
| Membership on changing sets | `list` | Lookup is O(n) | Hash set |
| Static data, range frequency/k-th queries | Re-sorting each subrange | Slow per query | Wavelet tree or suitable offline structure |

Never pick a structure out of habit. Examine actual operations and their cost bounds.

## 13. Decision Workflow for Data Structure Design

Before picking a structure, document:

**1. What is the data scale?**

- Element count `n`.
- Link count `E` or distinct key count.
- Value domain and distribution.
- Expected growth.

**2. Which operations occur?**

- Indexed access.
- Key lookup.
- Insert, delete, update.
- Min/max extraction.
- Neighbor iteration.
- Range or historical queries.

**3. Relative frequency of operations?**

A structure can make inserts fast while making queries slow. If reads outnumber writes thousands-to-one, trade-offs differ completely from write-heavy systems.

**4. Which resource limits matter?**

- Main memory.
- Disk reads/writes.
- Cache locality.
- p95/p99 latency.
- Allocation and garbage collection costs.

**5. Which invariants must hold?**

For instance, heap-order, undirected graph symmetry, key uniqueness, or consistent prefix sums.

**6. Is there a simpler option that suffices?**

Do not add extra indices, caches, or auxiliary structures unless the workload demands them. Every added structure creates another synchronization invariant to verify.

## 14. Reading Benchmarks Properly

Benchmarks must mirror the workload rather than measuring one operation flattering the chosen structure.

For the graph case study, measure:

- Build time from the same edge list.
- Peak memory after build.
- BFS time across multiple sources.
- Edge-check time if important.
- Edge insert/remove cost if the graph mutates.
- Conversion time and dual-representation overhead during migration.

Hold constant:

- Identical vertices and edges.
- Identical algorithms and edge-handling rules.
- Identical runtime versions and environment.
- Adequate warm-up and repetitions to reduce noise.
- Report medians and high percentiles instead of cherry-picking the single fastest run.

Never present unmeasured estimates as benchmark results. Big-O predicts trends; real workload benchmarks confirm constant factors, caching, and implementation overhead.

## 15. Common Pitfalls When Fixing a Design

1. **Looking at only one operation:** picking a matrix for O(1) edge checks while ignoring BFS and memory.
2. **Skipping scale estimates:** O(V²) looks fine at 100 vertices and explodes at 100,000 vertices.
3. **Confusing vertex count with edge count:** sparse graphs leave almost all vertex pairs unconnected.
4. **Picking an adjacency list with the wrong container:** lists hurt membership checks; sets waste overhead on traversal-only workloads.
5. **Unspecified parallel edges:** lists keep duplicates whereas sets silently collapse them.
6. **Forgetting undirected symmetry:** adding an edge on one side breaks symmetry.
7. **Migrating without recounting edges:** data gets dropped or duplicated silently.
8. **Testing only on tiny graphs:** hides V² scaling costs.
9. **Benchmarking only BFS:** omits build, edge updates, and membership if relevant.
10. **Micro-optimizing before fixing the structure:** shaving a few operations cannot overcome O(V²).
11. **Using CSR on constantly edge-mutated graphs:** rebuild costs may dominate.
12. **Assuming matrices are always bad:** dense or small graphs still benefit from matrices.
13. **Ignoring resource caps:** a fast design can still exceed machine RAM.
14. **Changing semantics during structure swaps:** handling self-loops, parallel edges, or direction differently from the old system.
15. **Keeping both representations indefinitely:** migration finishes yet legacy memory overhead stays.

## 16. Self-Check Exercises

**Q1.** With V = 100,000 and E = 300,000 undirected edges, why is this graph sparse?

**Q2.** How many cells does an adjacency matrix need for V vertices?

**Q3.** Why can BFS on an adjacency matrix cost O(V²) even when E is O(V)?

**Q4.** For an undirected graph, why do adjacency list lengths sum to 2E?

**Q5.** When should you use `list[set[int]]` instead of `list[list[int]]`?

**Q6.** How do CSR representations save memory and boost locality? In return, which operations become harder?

**Q7.** If you need both O(1) edge checks and frequent neighbor iteration, what options exist?

**Q8.** Why does an adjacency matrix remain reasonable for dense graphs or small V?

**Q9.** When migrating from a matrix to an adjacency list, which invariants must be verified?

**Q10.** Why compare BFS results on the same dataset before and after refactoring?

**Q11.** Give another example where workload shows the data structure should change.

**Q12.** Why avoid concluding performance from a single benchmark run?

### Answer Hints

1. Density \(\rho=2E/(V(V-1))\) is tiny; each vertex averages just 6 neighbors.
2. V² cells.
3. For every visited vertex, BFS scans all V columns for neighbors, totaling up to V².
4. Each undirected edge `(u, v)` is stored in both `adj[u]` and `adj[v]`.
5. When frequent neighbor membership checks or automatic edge deduplication are needed, trading extra memory.
6. CSR uses contiguous `offsets` and `neighbors` arrays; single-edge additions/removals are hard because backing storage may need shifting or rebuilding.
7. Use adjacency sets, or keep a bit matrix if V is small enough; choice depends on memory and operation rates.
8. Because V² is small or most pairs have edges; O(1) edge checks may pay off.
9. Valid vertex IDs, undirected symmetry, accurate edge counts, consistent self-loop/duplicate rules, and unchanged traversal results.
10. To confirm the refactor swapped only representation without altering graph semantics or algorithm outputs.
11. FIFO with frequent front pops should use `deque` over `list`; priority updates by ID should use an indexed heap over a plain heap.
12. Single runs suffer warm-up, cache, system load, and noise effects; run multiple trials on the same workload and report proper percentiles.

## Takeaways

Data structures must match real data scale, distribution, operations, and access frequencies. In this case study, an adjacency matrix gave O(1) edge checks yet cost O(V²) memory and O(V²) BFS on large sparse graphs. An adjacency list cuts memory to O(V+E) and BFS to O(V+E); CSR fits even better for large static graphs needing compact sequential storage.

Fixing a flawed design is more than swapping containers. Preserve graph semantics, verify invariants, cross-check algorithm outputs, and benchmark against representative workloads. Matrices remain suitable for small or dense graphs; adjacency lists suit mutable sparse graphs; CSR suits static cache-friendly access. Base structure decisions on workload evidence, then verify both correctness and cost.
