# Starting from the Dominant Operation and Required Guarantees

## Why Start from Operations?

There is no single data structure that is best for every problem. An array enables very fast element access by index, but inserting into the middle may require shifting many elements. A linked list makes inserting or deleting at a position where a pointer is already held convenient, but finding the `i`-th element requires traversing the preceding nodes. A hash table typically performs key lookups very quickly, but it does not maintain key order. An ordered search tree supports range queries, whereas a heap focuses on retrieving the highest- or lowest-priority element.

Therefore, choosing a data structure should begin with the question: **which operation does the program perform most frequently, and what guarantees does that operation require?**

An inventory management system may frequently look up products by code, yet also need to list products by price. One job-processing queue needs to retrieve the job that arrived first; another scheduler needs to retrieve the job with the highest priority. Both problems store jobs, yet their differing operational requirements call for different structures.

In the data structures module, we study arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs along with their invariants, operations, and time and memory complexity. To apply that knowledge, we must describe the workload, define the behavioral contract, and only then compare the costs of each option.

## Step 1: Describe the Workload

A workload is the set of operations a program performs on data, along with their frequencies and scale. Do not merely say “need to store a list of users”; describe what the program will do with that list.

A useful workload description typically includes:

- **Operations:** access by index, search by key, insert, delete, update, iterate, retrieve the minimum/maximum element, query paths.
- **Relative frequency:** read-heavy or write-heavy; which operations lie on the hot path.
- **Scale:** current number of elements, expected maximum size, data growth rate.
- **Access pattern:** sequential, random, clustered, by key order, or by neighborhood.
- **Mutability:** static data, value-only updates, frequent insertions/deletions, or resizing.
- **Environment:** single-threaded or multi-threaded, in-RAM or external-memory data, memory limits, and latency requirements.

For example, an application storing `N` records has the following workload:

| Operation | Assumed Share | Requirement |
|---|---:|---|
| Lookup by identifier | 70% | Return the exact matching record |
| Update status by ID | 15% | Do not lose updates |
| Insert new record | 10% | Do not create duplicate IDs |
| List chronologically | 5% | Ascending order |

The percentages above are hypothetical for illustration. When designing a real system, collect figures from logs or representative measurements. If lookups by ID account for most operations, a hash table may be a good choice for the primary access path. However, the requirement to list records in chronological order may require an additional ordered index or a different structure. A single structure does not necessarily serve every query efficiently.

## Step 2: Identify the Required Guarantees

Complexity is not the only criterion. The data structure must also satisfy the exact semantics required by the program.

### Does Order Need to Be Maintained?

Distinguish among the types of order:

- **Insertion order:** elements are traversed in the order they were added.
- **Key order:** elements are traversed in ascending or descending key value order.
- **Priority order:** the element with the highest priority is retrieved first.
- **Arrival order:** the element that entered first is processed first.
- **No order required:** it is only necessary to know whether an element exists.

An array or a list can preserve insertion order. An ordered search tree maintains key order. A heap allows retrieving the priority element, but does not support traversing all elements in sorted order in linear time. A queue guarantees FIFO (first-in, first-out), while a stack guarantees LIFO (last-in, first-out).

### Are Duplicate Keys Allowed?

If multiple records share the same key, the structure must clearly define how they are handled:

- Reject duplicate keys.
- Overwrite the old value.
- Store multiple values under the same key.
- Treat each record as a distinct entry and add a tie-breaking component.

A hash table typically maps one key to one value, though that value can be a list of records. A search tree can store duplicate keys by attaching a counter, a list of values, or a secondary key. Do not let duplicate-key behavior depend on unintended implementation details.

### Are Range Queries or Nearest-Element Lookups Needed?

Searching for an exact key and finding all keys in the interval `[a, b]` are two different requirements. A hash table fits exact-key lookup; an ordered search tree fits better when you need the next key, the previous key, the minimum/maximum element, or a range.

### What Time Guarantees Are Needed?

When reading a complexity table, check carefully whether it refers to:

- **Worst-case:** an upper bound on cost for every valid input.
- **Average or expected:** depends on assumptions about the data, hash function, or access distribution.
- **Amortized:** the average cost per operation over a sequence of operations, even though an individual operation may be expensive.
- **Actual latency:** includes cache misses, memory allocation, I/O, lock contention, and runtime overhead.

For example, appending an element to a dynamic array is typically `O(1)` amortized. When the array is full, a single append may need to allocate a new region and copy `n` elements, costing `O(n)`. If strict per-operation time bounds are required, this behavior must be taken into account.

### Is Thread Safety Needed for Concurrent Access?

If multiple threads read and write concurrently, you must identify which operations need to be atomic and which invariants must be protected. A structure that is fast in a single-threaded environment may not be safe under concurrent access. You may need mutexes, fine-grained locking, dedicated concurrent data structures, or sharding the data.

## Step 3: Match Operations to Data Structures

The following table summarizes common choices. Complexities assume the structure has already been built and exclude out-of-memory I/O costs unless explicitly noted.

| Structure | Dominant Access/Search | Insert/Delete | Notable Guarantee | Main Trade-off |
|---|---|---|---|---|
| Static array | By index `O(1)`; unindexed search `O(n)` | Middle insert/delete `O(n)` | Positional order, contiguous storage | Fixed size; shifting elements |
| Dynamic array | By index `O(1)`; linear search `O(n)` | Append `O(1)` amortized; middle insert `O(n)` | Fast random access, good locality | May allocate and copy on expansion |
| Linked list | Find position `O(n)` | Insert/delete `O(1)` once node/position and appropriate access are held | Local insert/delete without shifting elements | Pointer memory overhead, poor locality |
| Stack | Top `O(1)` | Push/pop `O(1)` | LIFO | Only accesses the top of the stack |
| Queue | Front/back `O(1)` with suitable implementation | Enqueue/dequeue `O(1)` | FIFO | Does not support efficient arbitrary access |
| Hash table | Search by key `O(1)` expected | Insert/delete `O(1)` expected | Exact-key lookup | Does not maintain order; worst case can be `O(n)` |
| Balanced search tree | Search, min/max, predecessor/successor `O(log n)` | Insert/delete `O(log n)` | Key order and range queries | Multiple links, balancing, and node allocations |
| Heap | Peek extremum `O(1)` | Insert/extract extremum `O(log n)` | Efficient min or max retrieval | Does not support efficient arbitrary search or ordered traversal |
| Graph | Depends on representation and algorithm | Add vertex/edge depends on representation | Models relationships and paths | Cost depends on vertex count, edge count, and query type |

The table is a starting point, not a substitute for analyzing the specific contract. For instance, deleting an element in a linked list is `O(1)` only when you already hold a pointer to the node to remove and have sufficient information to update the links. If you only know the value to delete, you must still find the node first, making the total time `O(n)`.

## Arrays vs. Linked Lists: Access or Local Updates?

### Choose Arrays When Indexed Access and Traversal Dominate

An array stores elements in contiguous locations. The address of the `i`-th element can be computed directly from the base address, index, and element size. Therefore, indexed access is `O(1)`.

Contiguous data also makes good use of the CPU cache: when reading one element, neighboring elements may already reside in the cache line. This makes arrays fast in practice for sequential traversal, even when certain operations share the same Big-O complexity as another structure.

Choose an array or dynamic array when:

- Random access by index is needed.
- Most of the data is traversed frequently.
- The number of elements is relatively stable or capacity can be estimated ahead of time.
- You want to reduce individual allocations and take advantage of locality.

### Choose Linked Lists When Local Operations Dominate

A linked list stores each element in a node containing pointers to other nodes. Inserting or deleting at a known position only requires changing a few links, without shifting an entire block of elements.

Choose a linked list when:

- A pointer/iterator to the insertion or deletion position is already available.
- The number of elements changes frequently and shifting elements is disadvantageous.
- Frequent indexed access is not needed.

Do not choose a linked list solely because insert/delete is `O(1)`. If each insertion must find its position by traversing from the head, the total operation is still `O(n)`. Each node also requires memory for pointers and can cause cache misses during traversal.

## Stacks and Queues: Choosing by Processing Order

Stacks and queues are structures that restrict how elements are retrieved in order to provide a clear processing rule.

### Stack for LIFO

A stack fits:

- Call stacks and backtracking state management.
- Undo/redo where the most recent action is undone first.
- Depth-first traversal (DFS) and expression evaluation.
- Tracking brackets or nested states.

If operations only happen at the top, either a dynamic array or a linked list can implement a stack. A dynamic array typically offers good locality; a linked list avoids copying on expansion at the cost of per-node allocations.

### Queue for FIFO

A queue fits:

- Queues of incoming requests processed in order.
- Producer-consumer buffers.
- BFS on graphs.
- Job scheduling in arrival order.

A queue can use a circular buffer to utilize a fixed memory region or a dynamic array to grow. With a circular buffer, two indices `head` and `tail` move modulo capacity; full and empty states must be distinguished using a counter or the convention of leaving one slot empty.

If priority-based processing is required, a standard FIFO queue is unsuitable; consider a heap or priority queue instead.

## Hash Tables vs. Ordered Trees: Exact Match or Range Queries?

### Hash Table for Key Lookup

A hash table uses a hash function to map a key to a bucket index. With a well-distributed hash function and a controlled load factor, search, insert, and delete take `O(1)` expected time.

Suitable when:

- You need to check whether a key exists.
- You need to map an ID to a record.
- You need to count frequencies or group by key.
- You do not need to traverse in key order.

Collisions must be handled by choosing a chaining or open addressing policy, and resizing when the load factor exceeds a threshold. The worst-case time of an operation can be `O(n)`. Performance also depends on hash function quality, key distribution, and key comparison cost.

### Balanced Search Tree for Ordering

A balanced search tree such as an AVL or Red-Black tree keeps keys in order and bounds height to `O(log n)`. Search, insert, delete, min/max, and successor/predecessor queries can all be performed in `O(log n)`.

Suitable when:

- You need to list keys in order.
- You need to find the minimum/maximum or the element nearest to a key.
- You need range queries `[a, b]`.
- You need to maintain order while data is continuously updated.

If retrieving `k` consecutive elements in order from a balanced tree, the cost typically has the form `O(log n + k)`: locate the first element and then step through subsequent elements.

A hash table and an ordered tree can coexist if the system needs both fast exact lookups and ordered traversal. However, both indexes must be kept consistent on insert, delete, or record update, increasing memory usage and write cost.

## Heap: When the Priority Element Is the Focus

A heap is a structure that satisfies a parent-child priority relationship. In a min-heap, a parent node's key is no greater than its children's keys; the root is the smallest element. A max-heap applies the opposite direction.

A heap is suitable when you need to:

- Retrieve the highest-/lowest-priority job.
- Schedule events by the earliest timestamp.
- Maintain top-k over a data stream.
- Use in Dijkstra's or Prim's algorithm as a priority queue.

Typical operations:

- Peek at the extremum at the root: `O(1)`.
- Insert an element: `O(log n)`.
- Extract the extremum: `O(log n)`.
- Build a heap from an array: `O(n)` via bottom-up heapify.

A heap does not keep all elements sorted. If you need to retrieve all elements in ascending order, you can repeat extract-min for a total cost of `O(n log n)`. If you need to search for an arbitrary key, a heap typically must scan `O(n)` elements.

## Graphs: Choosing a Representation by Density and Queries

A graph models relationships between vertices. Its representation directly impacts the cost of traversing neighbors and checking edges.

### Adjacency List

Each vertex stores a list of adjacent vertices. With `V` vertices and `E` edges, memory is `O(V + E)` (for an undirected graph, each edge is typically stored in two lists).

Suitable for sparse graphs, where each vertex connects to only a small fraction of the remaining vertices. Iterating over all neighbors of a vertex takes time proportional to that vertex's degree.

### Adjacency Matrix

A `V × V` matrix stores whether an edge exists between each pair of vertices. Memory is `O(V²)`, and checking an edge is `O(1)`.

Suitable for dense graphs or problems that frequently ask whether an edge exists between two vertices, when `V` is small enough to store the matrix.

| Query | Adjacency List | Adjacency Matrix |
|---|---:|---:|
| Memory | `O(V + E)` | `O(V²)` |
| Check edge `(u, v)` | Typically `O(deg(u))` without a secondary index | `O(1)` |
| Traverse neighbors of `u` | `O(deg(u))` | `O(V)` |
| Best fit | Sparse graphs | Dense graphs or continuous edge checks |

If both fast edge checks and efficient neighbor traversal are needed, you can use sets or hash tables for adjacency lists at the cost of extra memory.

## Problem-Based Selection Examples

### Product Management

Requirements: look up products by code, update inventory, and list by price.

- A hash table maps product codes to records, serving exact lookups.
- An ordered tree by price supports retrieving products within a price range.
- Product records can be stored separately; the two indexes hold references to the same record.

When updating a price or deleting a product, both indexes must be updated. If one step succeeds and the other fails, the data becomes inconsistent. Transactions, appropriate locks, or rollback-capable update operations can be used.

### Job Scheduler

Requirement: always pick the job with the earliest deadline.

A min-heap keyed by deadline is a suitable choice: peek at the earliest job in `O(1)`, and insert or extract a job in `O(log n)`. If an arbitrary job needs to be canceled by ID, a basic heap does not support fast ID lookup. You can combine it with a hash table mapping IDs to heap positions and update positions on swaps, or use another structure that supports deletion by key.

### Social Network Traversal

Requirement: starting from a user, find people reachable within a few hops.

A graph with an adjacency list is typically suitable when each person connects to only a small fraction of total users. BFS uses a queue to traverse by shortest edge count in an unweighted graph. If the network is very dense or edge checks are performed constantly on a moderate vertex set, an adjacency matrix may make more sense.

## Evaluating Complexity and Real-World Costs

### Look Beyond Big-O

Two structures can both have an `O(1)` operation yet differ in real-world speed because of:

- Number of memory allocations.
- Number of pointer dereferences and cache misses.
- Per-element metadata overhead.
- Sequential traversal capability.
- Key hashing or comparison cost.
- Synchronization overhead when multiple threads access concurrently.

Arrays generally utilize the cache better than linked lists. Hash tables can be very fast at low load, but require spare memory to reduce collisions. Balanced trees incur pointer and balancing overhead, yet maintain order. Heaps use a contiguous array for good locality, though they only provide priority ordering at the root.

### Account for Memory Too

With `n` elements, do not count only payload memory. Also account for:

- Pointers or references in each node.
- Unused capacity in dynamic arrays.
- Empty buckets and hash table metadata.
- Parent/child pointers and balancing metadata in trees.
- Keys, secondary indexes, or data copies.
- Buffers and synchronization structures.

At very large data scales, a difference of a few bytes per element can become significant.

### Distinguish Average and Amortized Cost

Dynamic arrays usually have `O(1)` amortized append because expansions occur rarely. Hash tables may also need to resize and redistribute buckets. When reporting performance, state clearly that a single operation can cost `O(n)` even though the average cost over a sequence of operations is smaller.

If the application has strict per-request latency requirements, measure high percentiles (p95, p99) and timings during resize or large allocation events, not just average throughput.

## An Actionable Design Process

1. **Write down the primary operations:** list queries, updates, inserts, deletes, and traversals.
2. **Estimate ratios and scale:** use real data or grounded load scenarios.
3. **Specify the contract:** ordering, duplicate keys, consistency, latency bounds, and concurrent access.
4. **Eliminate unsuitable candidates:** for instance, do not use a heap as an index for ordered range queries.
5. **Compare remaining candidates:** analyze time, memory, locality, update cost, and implementation complexity.
6. **Build a simple version:** prefer an easily verifiable structure when performance meets requirements.
7. **Measure with a representative workload:** monitor throughput, latency, memory, and outlier slow operations.
8. **Optimize only measured bottlenecks:** consider secondary indexes, hybrid structures, caches, or partitioned locking when backed by evidence.

### Pre-Decision Checklist

- [ ] I know which operation is performed most frequently.
- [ ] I know the current and projected data scale.
- [ ] I have determined whether ordering, unique keys, or range queries are required.
- [ ] I understand whether the complexity is worst-case, expected, or amortized.
- [ ] I have accounted for metadata memory and allocation costs.
- [ ] I have considered access patterns and cache locality.
- [ ] I have defined synchronization if multiple threads are involved.
- [ ] I have tested against a representative workload.

## Conclusion

Choosing a data structure starts with the dominant operation and the guarantees the program needs. Arrays fit indexed access and sequential traversal; linked lists fit local updates when the position is already known; stacks and queues encode processing order; hash tables optimize exact key lookups; trees maintain order and support range queries; heaps serve priority-element retrieval; graphs represent relationships and paths.

After identifying requirements, compare time complexity, memory, locality, update costs, and synchronization overhead. A good choice is a structure that satisfies the contract at an appropriate cost for the real workload while remaining simple enough to maintain and verify.
