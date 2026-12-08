# Choosing Data Structures Based on Required Algorithm Operations

## 1. Core mindset: choose by operation, not by structure name

For the same dataset, two algorithms may require completely different supporting structures. If you need to check whether an element exists many times, a hash table is a strong candidate. If you need to repeatedly extract the smallest element, a priority queue is more suitable. If you need to process elements in exact arrival order, a double-ended queue can handle it at low cost. The selection problem therefore starts from **the operations that must be performed**, their frequencies, and the constraints, and only then decides on the data structure.

A supporting structure is how an algorithm organizes intermediate state: storing unprocessed items, memoizing computed results, marking visited items, managing priority order, storing adjacency relationships, or answering queries quickly. It differs from the input data structure: an algorithm may read data from an array while additionally using a `HashMap`, `ArrayDeque`, or `PriorityQueue` during processing.

Before choosing, identify:

1. **Primary operations:** index-based access, set membership testing, frequency counting, insertion/deletion, min/max retrieval, finding the next element in order, merging sets, range queries, neighbor traversal, and so on.
2. **Frequency:** executed once or millions of times; what is the ratio of reads to updates?
3. **Size and distribution:** `n` elements, `u` distinct elements, `V` vertices and `E` edges, small or large key domain, sparse or dense data?
4. **Result semantics:** do you need to preserve insertion order, ascending order, allow duplicate values, or require FIFO/LIFO operations?
5. **Constraints:** time, memory, mutability/update capability, initialization cost, and worst-case guarantees.
6. **Validity and invariants:** is the data sorted, are indices within bounds, and does the structure maintain a valid state after every operation?

**The goal is to optimize the total cost of the entire pipeline**, including building the structure, processing all operations, updates, memory, and maintenance cost—not just optimizing a single isolated lookup.

## 2. Reference table mapping operations to common structures

The following table presents common per-operation complexities for `n` elements, unless another parameter is noted. Expected/average costs are not worst-case guarantees.

| Dominant operation | Structures to consider | Typical cost | Trade-offs or conditions |
| --- | --- | --- | --- |
| Frequent access to the `i`-th element | Array, `ArrayList` | Access `O(1)` | Mid-sequence insert/delete `O(n)`; arrays have fixed size |
| Append at the end and sequential traversal | `ArrayList`, dynamic array | Amortized `O(1)` append; `O(n)` traversal | Occasionally requires reallocation and copying |
| Add/remove at both ends for FIFO, LIFO | `ArrayDeque` | Amortized `O(1)` at both ends | Does not support random access by index |
| Key existence, key → value mapping, counting | `HashSet`, `HashMap` | Expected `O(1)` lookup/insert/delete | Depends on hash function; no sorted order |
| Ordered keys, finding nearest smaller/larger key | `TreeSet`, `TreeMap` | `O(log n)` lookup/insert/delete | Slower than a hash table for plain lookups |
| Repeatedly extracting minimum/maximum element | `PriorityQueue` (heap) | `peek` `O(1)`, `offer`/`poll` `O(log n)` | No fast arbitrary lookup or removal; iterator is unordered |
| Static sorted data; repeated searches | Sorted array + binary search | Search `O(log n)` | Initial sort `O(n log n)`; inserting into array `O(n)` |
| Sums of many ranges, rarely changing data | Prefix sums array | Build `O(n)`, range sum query `O(1)` | Updating one element invalidates many stored sums |
| Prefix/range sums interleaved with point updates | Fenwick tree (BIT) | Update `O(log n)`, query `O(log n)` | Suitable for sums and compatible algebraic structures |
| Range min/max/sum queries and updates | Segment tree | Build `O(n)`, point query/update `O(log n)` | Higher memory and code complexity; range updates need lazy propagation |
| Check if two vertices are in the same component while adding edges | Disjoint Set Union (DSU) | Nearly `O(1)` amortized, strictly `O(α(n))` | Not suitable for edge deletion or finding paths |
| Traverse neighbors in a sparse graph | Adjacency list | Storage `O(V + E)`, full traversal `O(V + E)` | Checking an arbitrary edge may take `O(vertex degree)` |
| Frequent edge `(u,v)` checks on medium/dense graphs | Adjacency matrix | Edge check `O(1)`, storage `O(V²)` | Memory-heavy for graphs with many vertices |
| Prefix-based string queries | Trie | Traverse prefix of length `L` in `O(L)` | Pointer/node memory overhead can be high |
| Set of non-negative integers in a moderate range | `BitSet` | Efficient bit check/mark | Capacity depends on max index, not only present element count |

The notation `α(n)` is the inverse Ackermann function, which grows extremely slowly. With `HashMap`/`HashSet`, `O(1)` is the **expected** cost given a suitable hash distribution; it should not be claimed that every single case has constant cost. For structures holding external data outside nodes/management structures, overall space complexity also depends on how values are stored.

## 3. Case 1: need positional access or maintaining processing order?

### Arrays and `ArrayList`: when indices matter

If a loop reads `a[i]` very frequently, arrays and `ArrayList` provide `O(1)` access. Data is typically stored contiguously in memory, which favors sequential traversal; for primitive types, an `int[]` array also avoids `Integer` boxing overhead. When gradual growth is needed, `ArrayList` is suitable because appending at the end is typically `O(1)` amortized.

A linked list is not automatically faster than `ArrayList`. Although inserting/deleting at an **already known** node is `O(1)`, reaching the node at index `i` is still `O(n)`, and scattered node objects consume extra memory and reduce cache locality. Do not pick `LinkedList` merely because you hear "fast insertion."

### `ArrayDeque`: when extraction order defines the algorithm

- **FIFO (first in, first out):** BFS, task processing queues; append at the tail with `addLast`, remove from the head with `removeFirst`.
- **LIFO (last in, first out):** iterative DFS using a stack, expression evaluation; push and pop at the same end with `push`/`pop`.
- **Double-ended:** maintaining a monotonic sliding window, or 0-1 BFS adding weight-0 edges to the front and weight-1 edges to the back.

In Java, `ArrayDeque` is usually the best choice for single-threaded stacks/queues. It disallows `null` elements; there is no need to use the legacy `Stack` class or `LinkedList` if you only need head/tail operations. A priority queue differs from FIFO: `PriorityQueue` extracts by **comparison order**, not arrival time.

**Invariant to preserve:** BFS processes vertices in non-decreasing edge-count distance from the source in an unweighted graph; using FIFO preserves level order. Replacing a FIFO queue with a stack turns the traversal into DFS and no longer guarantees shortest paths by edge count.

## 4. Case 2: asking "seen before?", counting, or needing key order?

### `HashSet` and `HashMap`: repeated key lookups

`HashSet` is useful for marking `visited`, detecting duplicates, or testing membership. `HashMap` is useful for frequency tables, `id → position` mappings, memoizing computed states, or storing distances by vertex.

For example, if the dataset has `n` elements and requires `m` existence checks:

- Linearly scanning a `List` takes `O(n)` per query, totaling `O(mn)`.
- Building a `HashSet` takes expected `O(n)`, then `m` `contains` calls take expected `O(m)`, totaling `O(n + m)`, at the cost of `O(u)` memory where `u` is the number of distinct values.
- If `m` or `n` is very small, allocation/hashing overhead may not be worthwhile compared to a simple array scan.

Never assume that iterating over a `HashMap` yields a fixed order. If the algorithm must output keys in ascending order, you can sort the final result or use `TreeMap`/`TreeSet`; be sure to account for the cost of sorting or maintaining order. `LinkedHashMap` preserves insertion order (or access order when configured accordingly), but does not sort by key value.

### `TreeMap` and `TreeSet`: when ordered neighbors are needed

A balanced search tree supports `ceiling`, `floor`, `higher`, `lower`, min/max keys, and range queries with logarithmic cost to locate the starting point. If a problem asks for "the latest timestamp not exceeding `t`" after every insertion, `TreeMap` is generally better suited than `HashMap`. If you only need exact-key counting, `HashMap` is typically leaner in operations.

Note on `TreeMap`/`TreeSet`: the comparator defines key equivalence in an ordered structure; an inconsistent comparator can cause two objects to be treated as the same key even when business logic intends them to be distinct.

## 5. Case 3: always extracting the highest-priority element

Java's `PriorityQueue` is a **min-heap** by default: `peek` views the smallest element in `O(1)`, `offer` inserts in `O(log n)`, and `poll` retrieves and removes the smallest in `O(log n)`. A reversed comparator creates a max-heap.

It is a standard tool in:

- **Dijkstra:** extracting the candidate with the smallest tentative distance; commonly uses a `PriorityQueue` of `(distance, vertex)` pairs. Java's `PriorityQueue` does not directly support decrease-key; a simple approach is to insert a new distance entry and **skip stale entries** upon extraction after comparing against the current `dist`.
- **Merging `k` sorted sequences:** keep the current head of each sequence in a heap of size `k`; repeatedly extract the smallest element and push the next element from that same sequence.
- **Top-`k` smallest/largest:** maintain a heap of size `k` instead of sorting all `n` values. To keep the `k` smallest values, use a **max-heap of size `k`**; the largest element among the `k` selected values is the candidate to evict when a smaller value arrives.

Do not confuse `poll` with iterator traversal: `PriorityQueue`'s iterator **does not guarantee priority order**. Removing an arbitrary element by value or searching for a non-top element typically takes `O(n)`; a heap is not suitable for general key queries.

## 6. Case 4: many queries over data ranges

Problems that receive an initial array and then answer many range queries `[l, r]` can choose a structure based on the **aggregation operation** and **update frequency**.

| Requirement | Solution | Preprocessing | Query | Point update |
| --- | --- | --- | --- | --- |
| Range sum, static array | Prefix sum | `O(n)` | `O(1)` | `O(n)` if maintained directly |
| Range sum with many point updates | Fenwick tree | `O(n)` or `O(n log n)`, depending on build | `O(log n)` | `O(log n)` |
| Range min/max/sum, point updates | Segment tree | `O(n)` | `O(log n)` | `O(log n)` |
| Sliding window min/max of width `k` | Monotonic deque | No full-array preprocessing needed | `O(n)` across all `n` windows | Not applicable to general query-update pattern |

For prefix sums, define `prefix[0] = 0` and `prefix[i+1] = prefix[i] + a[i]`, so `sum(l, r) = prefix[r+1] - prefix[l]` for `0 ≤ l ≤ r < n`. A `long[]` array should be considered when sums may exceed `int` limits, though `long` also has limits; the problem must specify the input bounds.

A Fenwick tree has the advantage of a compact implementation for sums: updating a value and querying a prefix sum both run in `O(log n)`. A segment tree is more versatile when you need min/max, multiple combined statistics, or complex range updates. If there is only a single query, building a tree may be unnecessary overhead; an `O(n)` scan is often better in practice.

**Important:** an aggregation operation must match the structure's properties. You cannot subtract two "prefix minimums" to obtain a range minimum the way you can with sums.

## 7. Case 5: graph algorithms

The choice of edge storage directly affects complexity. For a graph with `V` vertices and `E` edges:

- **Adjacency list:** each vertex stores its list of neighbors; `O(V + E)` memory, `O(V + E)` for BFS/DFS. Well suited for sparse graphs and edge-traversal algorithms. For undirected graphs, each edge typically appears twice across lists; space remains `O(V + E)`.
- **Adjacency matrix:** `m[u][v]` indicates whether an edge exists; `O(1)` edge check, `O(V²)` memory. For each vertex, `O(V)` slots must be scanned to find neighbors, so matrix-based BFS/DFS typically takes `O(V²)`.
- **Edge list:** useful when iterating over all edges, such as in Kruskal's algorithm after sorting by weight; does not support fast neighbor queries for a vertex without auxiliary indexing.

The core operation also determines the **intermediate structure**:

| Algorithm / query | Key supporting structure | Reason |
| --- | --- | --- |
| Unweighted graph BFS | FIFO `ArrayDeque` + `visited`/`distance` array | Processes vertices level by level in edge count |
| Iterative DFS | LIFO `ArrayDeque` + `visited` | Explores depth-first while avoiding recursion stack overflow on very deep graphs |
| Dijkstra with non-negative edge weights | `PriorityQueue` + `dist[]`/`Map` | Always processes the candidate with the smallest tentative distance |
| Kruskal | Sorted edges + DSU | Iterates edges by weight, checking whether endpoints belong to the same component |
| Connectivity checks with edge additions only | DSU | Very fast `Union`/`Find`, though it does not yield paths |
| Vertex degree counting | `int[]` array or `Map` | Choose array for contiguous vertex IDs, `Map` for sparse keys |

Dijkstra does not apply directly when negative-weight edges exist; swapping `PriorityQueue` for another structure will not fix the algorithm's preconditions. When vertices are numerous with contiguous IDs from `0` to `V-1`, `int[]`/`boolean[]` for `dist`/`visited` is usually lighter than `HashMap<Integer, ...>`. For sparse IDs such as strings or UUIDs, `Map`/`Set` is more suitable, or an index-compression step is needed.

## 8. Java 17+ example: three goals, three supporting structures

The standalone example below illustrates: **counting with `HashMap`**, **finding the `k` smallest values with a size-bounded max-heap**, and **shortest path by edge count with BFS + `ArrayDeque`**. They solve three different operation profiles over simple data.

Save as **StructureChoiceDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;

public class StructureChoiceDemo {
    // Many frequency queries: Map gives key-based lookup.
    static Map<String, Integer> frequencies(List<String> items) {
        if (items == null) {
            throw new IllegalArgumentException("items must not be null");
        }
        Map<String, Integer> count = new HashMap<>();
        for (String item : items) {
            if (item == null) {
                throw new IllegalArgumentException("item must not be null");
            }
            count.merge(item, 1, Integer::sum);
        }
        return count;
    }

    // Only need k smallest values: keep a max-heap of size k.
    static List<Integer> smallestK(int[] values, int k) {
        if (values == null) {
            throw new IllegalArgumentException("values must not be null");
        }
        if (k < 0 || k > values.length) {
            throw new IllegalArgumentException("k out of range");
        }
        if (k == 0) {
            return List.of();
        }

        PriorityQueue<Integer> heap =
                new PriorityQueue<>(Comparator.reverseOrder());
        for (int value : values) {
            if (heap.size() < k) {
                heap.offer(value);
            } else if (value < heap.peek()) {
                heap.poll();
                heap.offer(value);
            }
        }

        List<Integer> answer = new ArrayList<>(heap);
        Collections.sort(answer);
        return answer;
    }

    // BFS on an unweighted graph with vertices numbered 0..V-1.
    static int shortestHops(List<List<Integer>> graph, int source, int target) {
        if (graph == null) {
            throw new IllegalArgumentException("graph must not be null");
        }
        int n = graph.size();
        if (source < 0 || source >= n || target < 0 || target >= n) {
            throw new IllegalArgumentException("vertex out of range");
        }
        for (List<Integer> neighbors : graph) {
            if (neighbors == null) {
                throw new IllegalArgumentException("neighbors must not be null");
            }
            for (int next : neighbors) {
                if (next < 0 || next >= n) {
                    throw new IllegalArgumentException("edge endpoint out of range");
                }
            }
        }

        int[] distance = new int[n];
        Arrays.fill(distance, -1);
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        distance[source] = 0;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            if (u == target) {
                return distance[u];
            }
            for (int v : graph.get(u)) {
                if (distance[v] == -1) {
                    distance[v] = distance[u] + 1;
                    queue.addLast(v);
                }
            }
        }
        return -1;
    }

    public static void main(String[] args) {
        Map<String, Integer> counts =
                frequencies(List.of("login", "view", "login", "buy", "login"));
        System.out.println("login count = " + counts.getOrDefault("login", 0));
        System.out.println("buy count = " + counts.getOrDefault("buy", 0));

        System.out.println(
                "smallest 3 = " + smallestK(new int[]{8, 3, 6, 3, 1}, 3)
        );

        List<List<Integer>> graph = List.of(
                List.of(1, 2),
                List.of(0, 3),
                List.of(0, 3),
                List.of(1, 2, 4),
                List.of(3)
        );
        System.out.println("hops 0 to 4 = " + shortestHops(graph, 0, 4));
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac StructureChoiceDemo.java
java StructureChoiceDemo
~~~

Exact output:

~~~text
login count = 3
buy count = 1
smallest 3 = [1, 3, 3]
hops 0 to 4 = 3
~~~

**Analysis:**

- `frequencies` scans `n` strings; `HashMap` takes expected `O(n)` time and `O(u)` memory for `u` distinct keys. The print statements use `getOrDefault`, so they do not depend on `HashMap` iteration order.
- `smallestK` keeps at most `k` values. The heap keeps the largest element at its root, so when encountering a number smaller than the root, we evict the largest of the kept group. After `n` steps, the group holds the `k` smallest values (including duplicates); the sort step makes the returned list ascending. Time complexity is `O(n log k + k log k)` for `k ≥ 1`, ignoring constant behavior at `k = 1`; space is `O(k)`. When `k = 0`, it returns an empty list.
- `shortestHops` uses an adjacency list, validates inputs, and runs BFS. Each vertex is enqueued at most once because `distance[v]` is set before enqueueing. The first time a vertex is reached at level `d` is a shortest `d`-edge path from the source, so popping `target` returns the minimum edge count. Total time is `O(V + E)` and auxiliary space is `O(V)` (excluding `graph`). If `target` is unreachable, it returns `-1`.
- Precondition: `graph` consists of neighbor lists containing valid vertex indices. For an undirected graph as in the example, each edge is recorded at both endpoints. For a directed graph, BFS still works, following only the stored directed edges. Do not use BFS to deduce minimum total weight when edges have differing weights.

This example simply returns results rather than building a production-grade API: very large input counts may require handling `int` counter overflow, and concurrent data structures are needed if multiple threads update shared state.

## 9. Choosing based on query and update workload

There is no single structure optimal for all operations. Consider three scenarios:

**Scenario A – fixed list of users with millions of lookups:** building a `HashSet`/`HashMap` once and performing repeated lookups can pay off. If alphabetical order is needed and data rarely changes, sorting an array and using binary search is also reasonable; if both key lookup and ordered output are required, you can use a `TreeMap` or maintain two controlled representations.

**Scenario B – continuously adding events and asking "which is the earliest unprocessed event?":** a FIFO `ArrayDeque` handles this directly without a heap. If asking "which event has the highest priority?", `PriorityQueue` is appropriate, but you must define tie-breaking rules when priorities are equal; a heap does not automatically guarantee FIFO order on ties.

**Scenario C – `n` numbers, only querying sums of `q` ranges:** scanning each range takes `O(n)` once. For large `q` and an immutable array, prefix sums total `O(n + q)`. With interleaved updates, a Fenwick or segment tree reduces updates from linear to logarithmic cost. If there is only a single query, building a tree may offer no benefit.

You can visualize the break-even point via the total cost formula: **T = T_init + num_queries × T_query + num_updates × T_update**. This is only an asymptotic model; real-world performance also depends on memory, data size, key distribution, CPU cache, and Java boxing/GC overhead.

## 10. Practical decision-making workflow

1. **Write operations with precise verbs.** Does "find" mean exact-key lookup, nearest neighbor, minimum, or shortest path? Each corresponds to a different structure.
2. **Rank operations by frequency.** If `contains` calls vastly outnumber `insert`, prioritize lookup-optimized structures. If updates are frequent, evaluate update cost as well.
3. **Define result constraints.** Ordering, duplicates, tie-breaking stability, traversal order, or path reconstruction requirements can dictate the choice.
4. **Bound `n`, `m`, `V`, `E`, `k`.** Compare data structures at actual scale, not just Big-O. With `V = 100` on a dense graph, an adjacency matrix can make sense; with `V = 1,000,000` and `E ≈ V`, an `O(V²)` matrix is infeasible.
5. **Account for the full pipeline.** You may need to build a map, maintain a queue, and extract results into an array; do not count only a single inner loop.
6. **Identify data invariants.** For instance, the heap always holds the `k` smallest values seen so far; BFS marks visited immediately upon enqueueing; DSU represents components after every `union`.
7. **Choose the minimal required interface.** If the algorithm only needs `offer`/`poll`, use `PriorityQueue` directly rather than building a complex general-purpose structure.
8. **Test edge cases, then measure if needed.** Edge cases include empty sets, `k = 0`, many duplicate keys, sparse IDs, disconnected graphs, and equal-priority ties. For Java performance, use a proper benchmark like JMH when decisions hinge on constant factors.

### Quick cheat sheet

- Need positional access or contiguous scanning → array / `ArrayList`.
- Need FIFO/LIFO → `ArrayDeque`.
- Need membership checks or counting by key → `HashSet` / `HashMap`.
- Need predecessor/successor key lookup or maintaining sorted order → `TreeSet` / `TreeMap`.
- Need to repeatedly extract min/max → `PriorityQueue`.
- Need range sums on an immutable array → prefix sums; interleaved point updates → Fenwick / segment tree.
- Need to merge components and check same-set membership → DSU.
- Need to traverse edges in a sparse graph → adjacency list; very frequent direct edge checks in a moderately dense graph → consider an adjacency matrix.

These are conditional starting points, not rigid rules. For example, finding the **`k` largest elements** once can use sorting, a size-`k` heap, or an order-selection algorithm; the choice depends on `k`, whether sorted output is needed, and worst-case guarantees.

## 11. Common pitfalls

- **Choosing based on "`O(1)` is faster than `O(log n)`" while forgetting the query type.** `HashMap` does not support fast nearest-key queries, whereas `TreeMap` does.
- **Creating unnecessary multiple indices.** Consumes memory, increases update cost, and risks indices drifting out of sync.
- **Using `PriorityQueue` as a sorted list.** Its iterator does not return elements in order; to get sorted order you must `poll` sequentially or copy and sort.
- **Confusing an adjacency list with `O(1)` edge checks.** An adjacency list typically scans `O(deg(u))` to check edge `(u,v)`; fast checks require neighbor sets at the cost of extra memory.
- **Ignoring update counts.** Prefix sums excel at range sum queries on static arrays, but are poor when values change frequently.
- **Forgetting data properties.** `HashMap` requires consistent `equals`/`hashCode` on keys; `TreeMap` requires an appropriate comparator; BFS cannot replace Dijkstra on uneven edge weights.
- **Forgetting duplicates and stability.** `Set` deduplicates; `PriorityQueue` is not tie-stable by default; algorithms may need an original index or sequence number.
- **Equating asymptotic complexity with actual speed.** `ArrayList` often benefits from cache locality; node-heavy structures put pressure on the allocator and garbage collector.
- **Treating DSU as a path-finding tool.** DSU answers whether two vertices share a component; it does not provide the path itself and does not support simple edge deletion.
- **Counting per-operation Big-O while ignoring the overall pipeline.** A size-`k` heap beats sorting `n` elements when `k` is small, but if you ultimately must output all elements in sorted order anyway, reconsider.

## 12. Practice exercises and self-check

1. Given `n = 100,000` product codes and `m = 1,000,000` queries asking "does this code exist?", compare scanning a `List`, using a `HashSet`, and using a sorted array + binary search in build time, query time, and memory. If each query also asks for "the nearest smaller valid code," how does the choice change?
2. A system receives `10,000` tasks, each with a priority level and arrival timestamp. You must always pick the highest priority; on ties, pick the earliest-arriving task. Design a heap with a composite comparator (priority descending, arrival ascending) and explain why pure FIFO is insufficient.
3. An array of `n` numbers undergoes `100,000` operations of two types: add `delta` at index `i`, or query the sum of range `[l, r]`. State the invariant and cost of a Fenwick tree compared to prefix sums.
4. A graph has `V = 200,000`, `E = 400,000`, and you need the minimum number of edges from a source to every vertex. Choose an edge representation and queue structure, and prove `O(V + E)`. If the question changes to "same connected component?" after each edge addition, what do you choose?
5. Given `k = 20` out of `n = 1,000,000` numbers, you only need the `20` smallest numbers in ascending order. Compare sorting the entire array against a max-heap of size `k`, including the final cost of sorting the `20` elements.

**Self-check takeaway:** Try changing exactly **one** requirement (e.g., "is ordering required?", "are there updates?", "is the graph weighted?") and observe why the chosen structure should change. The core skill is designing the operations and invariants first, then evaluating which structure executes them correctly, simply, and efficiently.
