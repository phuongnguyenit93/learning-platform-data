# Recognizing Premature Optimization and When to Change Representation

In the **Selection and Design** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn to select data structures based on actual operations, invariants, and time and memory costs. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while developing the analytical skill to match structures to specific problems.

A slow program does not automatically mean the wrong data structure is being used. Conversely, a structure with strong theoretical complexity does not guarantee fast execution on real data and hardware. Good design requires knowing when to keep a representation simple, when to measure, and when evidence shows it is time to change the data structure.

**Premature optimization** is adding complexity to improve performance before understanding the workload or identifying bottlenecks. **Changing representation** is altering how data is stored and organized to better fit the operations accounting for most of the cost. The two are related yet distinct: optimization may change only a small code snippet, whereas changing representation affects invariants, APIs, memory, and many operations simultaneously.

## 1. Why Premature Optimization Easily Causes Waste

At the start of a problem, we often do not yet know:

- Typical and maximum data sizes.
- Ratios of reads, writes, inserts, deletes, and traversals.
- Key distribution, duplicate rates, and access locality.
- Latency, throughput, and memory limits.
- Which parts of the program actually spend the time.

Optimizing without this information risks solving a problem that does not exist. For example, replacing a simple dynamic array with a complex tree structure to speed up middle insertions when the application almost exclusively appends at the end and traverses sequentially. The new structure increases allocation overhead, pointer management, testing, and maintenance without improving the primary workload.

Optimizing too early can also lock a design into a false assumption. A hash-table-based algorithm may be fast when keys distribute evenly, yet if real data has heavy collisions or requires ordered traversal, costs and requirements change. If too much code depends on internal hash table details, switching to an ordered tree becomes harder.

This does not mean ignoring performance during design. Choose a structure whose complexity fits the expected scale, avoiding options clearly incapable of meeting limits. What to avoid is building complex optimizations without evidence that they are necessary.

## 2. Distinguish Three Levels of Decisions

Performance decisions can be viewed at three levels.

### Level 1: Choose an Appropriate Structure from the Start

This is basic design grounded in known requirements. If indexed access is frequent, a dynamic array is usually natural. If repeatedly retrieving the highest-priority element is needed, a heap may fit. If fast membership checks by key are required, a hash table may fit.

At this level, we do not need millisecond precision. We need to avoid a structure whose complexity is clearly mismatched to the required scale and operations.

### Level 2: Keep the Design Simple and Measure in Practice

When several options are reasonable, implement the easiest-to-understand, easiest-to-verify version first. Measure time, memory, and operation counts on representative data. Measurements reveal where costs actually concentrate.

For instance, linear search in a list may be fast enough for a few dozen elements. Switching to a hash table can raise initialization time, memory, and code complexity. If element counts are small and queries are rare, that change may yield no benefit.

### Level 3: Change When Evidence Demands It

If measurements show a frequent operation dominates runtime or the current structure exceeds memory budgets, there is concrete reason to change algorithm or representation. Tie the decision to a testable goal, such as reducing p95 lookup latency, cutting allocation counts, or capping peak memory.

These three levels form a loop: understand requirements, pick a sensible design, measure the workload, find bottlenecks, change, and re-measure.

## 3. Complexity Is the First Filter, Not a Benchmark Result

Big-O analysis predicts how cost grows with input size. It is especially useful when comparing algorithms with different growth rates.

| Operation | Dynamic Array | Singly Linked List | Typical Hash Table |
|---|---:|---:|---:|
| Access by index | O(1) | O(n) | Not a natural operation |
| Search by value/key | O(n) without index | O(n) | O(1) expected |
| Append at end | O(1) amortized with spare capacity | O(n) without tail pointer; O(1) with one | O(1) expected |
| Insert at front | O(n) due to shifting | O(1) once new node is created | Not directly applicable |
| Delete a located element | O(n) due to shifting | O(1) once predecessor is held and links updated properly | O(1) expected by key |

Complexities in the table are high-level models. They omit element size, hashing cost, collisions, allocations, caching, and implementation details. A linked list can delete a node in O(1) once a pointer to its predecessor is held; if that node must be searched for first, total work remains O(n).

Big-O does not reveal constant factors, allocation overhead, or cache utilization. For small n, a linear loop over a contiguous array can beat a tree structure even though the tree has O(log n) search time. When n grows very large or operations repeat often enough, growth trends become decisive.

Therefore, use complexity analysis to filter out unsuitable options, then use measurements to evaluate the remaining candidates.

## 4. Why Contiguous Representations Are Often Faster Than Expected

A dynamic array stores elements contiguously in memory. During traversal, the CPU reads nearby elements, exploiting cache lines and hardware prefetching. Indexed access also avoids pointer chasing.

A linked list stores nodes in potentially scattered locations. Each traversal step must read the `next` pointer to discover the next address. The CPU struggles to predict the next node's address, and a cache miss can stall the traversal thread waiting on memory.

Hence, even though both traversals have O(n) complexity, real-world cost can differ dramatically. A simple illustration:

~~~text
Array:
[ A ][ B ][ C ][ D ][ E ][ F ]
   ->   ->   ->   ->   ->

Linked list:
[ A ] -> [ D ] -> [ B ] -> [ F ] -> [ C ] -> [ E ]
  each node may reside in a different memory region
~~~

This does not mean arrays are always better. Linked lists can insert or delete at a known position without shifting an entire sequence of elements. However, if the workload is traversal-heavy, memory locality can outweigh in-place update advantages.

When choosing a representation, ask not only “is the operation O(1) or O(log n)?” but also “where does the data sit, is it accessed sequentially, how many allocations occur, and how many cache lines does each operation touch?”

## 5. Example: When to Switch from a Linked List to a Dynamic Array

Suppose an application stores a task list. Initially, a linked list was chosen under the assumption that elements would be inserted and deleted frequently. After measuring, the program actually:

- Traverses nearly the entire list on every processing tick.
- Appends elements mostly at the end.
- Deletes elements only occasionally.
- Keeps task counts within a relatively stable range.

A linked list may no longer fit. A dynamic array enables fast sequential traversal, cuts per-node allocations, and supports direct indexed access. Appending has O(1) amortized cost; occasionally the array allocates a larger region and copies elements, yet that cost amortizes across many appends.

Conversely, if the application frequently inserts/deletes in the middle, holds position pointers, and needs no random access, a linked list may still make sense.

Before switching, check:

1. Must element order stay unchanged?
2. Do other components hold pointers or iterators to nodes?
3. Are stable element addresses required?
4. Can maximum capacity be estimated ahead of time to reserve space?
5. Is the element-shifting cost on deletion acceptable?

Changing representation alters more than internal structure. It can change reference validity, ordering, deletion costs, and how other components interact with the structure.

## 6. Example: Hash Table, Ordered Tree, and Sorted Array

All three structures can store key–value pairs yet serve different workloads.

| Need | Hash Table | Balanced Search Tree | Sorted Array |
|---|---|---|---|
| Look up a key | O(1) expected | O(log n) | O(log n) via binary search |
| Traverse in key order | Not natural | O(n) | O(n) |
| Get min/max key | Not natural without auxiliary structure | O(log n), or O(1) if ends cached | O(1) |
| Insert new key | O(1) expected, may resize | O(log n) | O(n) due to shifting |
| Auxiliary memory | Buckets and spare capacity | Nodes, pointers, and balance metadata | Can be low, though needs contiguous capacity |

If the workload is mainly exact key lookups without needing order, a hash table is usually a good choice. If range queries, minimum retrieval, or ordered traversal are needed, a balanced tree fits better. If data changes little while reads and scans dominate, a sorted array can save memory and exploit locality.

Do not swap a hash table for a tree merely because trees have steadier worst-case Big-O. Switch when ordering requirements, range queries, latency bounds, or actual key distributions make a tree meet goals better.

## 7. Example: Choosing a Graph Representation by Density

Graphs can be stored using an adjacency matrix or an adjacency list.

- **Adjacency matrix** uses O(V²) storage cells. Checking an edge between two vertices is O(1), yet for sparse graphs most cells are empty.
- **Adjacency list** uses O(V + E) memory. Traversing outgoing edges from a vertex takes time proportional to its degree; checking an edge may require scanning the adjacency list.

If the graph is dense (edge count E approaches V²) and edge checks are constant, an adjacency matrix may fit. If the graph is sparse, an adjacency list saves substantial memory and suits BFS/DFS.

Another option is storing adjacency lists in contiguous arrays such as CSR (*Compressed Sparse Row*). CSR packs each vertex's edges into contiguous segments, reducing pointer overhead and improving sequential scans. However, dynamic edge updates can be harder because storage segments must be re-sorted or rebuilt.

This clearly illustrates workload-driven representation: the same logical graph can warrant different storage layouts depending on query and update demands.

## 8. Signs It Is Time to Change Representation

Do not change structures simply because an alternative sounds more optimal. Look for measurable or observable signs:

- **One operation dominates runtime:** for example, most time is spent in linear search or traversing scattered nodes.
- **Data scale has outgrown initial assumptions:** a structure suited for hundreds of items no longer scales to millions.
- **Memory exceeds budget:** pointer overhead, object headers, spare buckets, or temporary copies consume a large share.
- **Operation ratios shifted:** the system moved from read-heavy to write-heavy, or began requiring range queries.
- **Tail costs are too high:** median latency looks fine, yet p95/p99 violate targets due to resizes, allocations, compaction, or worst cases.
- **Auxiliary structures grow overly complex:** extra caches, indexes, and copies are bolted on just to compensate for the original representation.
- **Invariants become hard to maintain:** multiple code paths must synchronize parallel structures, raising bug risk.

A single symptom is insufficient proof. Rising latency might stem from I/O, networking, lock contention, or another algorithm rather than the data structure. Pinpoint where the cost lies before changing.

## 9. Measure Properly Before Optimizing

A useful benchmark must represent how the program is actually used.

### 9.1. Use Representative Data

Size, distribution, and access patterns should match production. Testing a hash table on uniformly distributed keys when production sees skewed keys will misrepresent real performance. Comparing matrix and list representations on dense test graphs when real graphs are sparse will skew results.

### 9.2. Measure Multiple Metrics

Depending on goals, track:

- Median, p95, and p99 latency.
- Throughput, operations per second.
- Peak and average memory.
- Allocation, deallocation, and resize counts.
- Cache misses or measurable hardware counters.
- I/O read/write counts if data exceeds RAM.
- CPU utilization and lock wait time.

A structure may lower mean time while raising p99 or peak memory. If the goal is meeting deadlines, tail values can matter more than averages.

### 9.3. Compare Fairly

When comparing two representations, keep data, operations, runtime environment, and measurement conditions identical. Run enough iterations to reduce system noise. Separate initialization time from operation time if the real application is long-lived; if the program runs once and exits, initialization is part of the workload.

Do not conclude from a single run or an overly tiny microbenchmark. Microbenchmarks help understand individual operations, yet results must be confirmed inside the full application.

## 10. Changing Representation Without Breaking Behavior

Once evidence shows a change is needed, proceed in verifiable steps.

1. **Document current behavior:** specify ordering, duplicate rules, missing-key handling, and reference guarantees.
2. **Set measurable targets:** e.g., reduce p95 lookup latency by 30%, cut memory by 20%, or handle a target dataset size within budget.
3. **Establish a stable access layer:** have the rest of the program call operations like `insert`, `find`, `erase`, `iterate` instead of coupling directly to pointers or internal layout.
4. **Swap the internal representation:** keep observable behavior identical unless requirements changed.
5. **Verify invariants:** after every operation, data must satisfy ordering, uniqueness, link, or heap conditions.
6. **Compare outputs and performance:** confirm both correctness and performance targets.
7. **Monitor after rollout:** production workloads can differ from benchmarks; keep observing and stay ready to adjust.

For instance, replacing a linked list with a dynamic array can invalidate element iterators or pointers on resize. The API should clarify reference rules or adopt more stable indices/handles if other components hold long-lived references.

If live data must be migrated while running, you may have to build the new representation in parallel, copy data, synchronize concurrent updates during migration, and cut over access to the new structure. That is a dedicated consistency and concurrency problem; never assume a single copy suffices when active writers exist.

## 11. Switching Thresholds and Avoiding Oscillation

Some systems choose representations based on data size or density. For example, a small set can use a linear array to save memory and scan quickly; as element count grows, it switches to a hash table or tree.

If switching thresholds sit too close together, the system can thrash back and forth when size fluctuates. Switching incurs copying, allocation, and deallocation costs. You can use **hysteresis**: set the threshold for upgrading to the larger structure higher than the threshold for downgrading.

Illustrative example:

~~~text
n < 64       -> store as small array
n >= 96      -> switch to hash table
n <= 48      -> may switch back to small array
48 < n < 96  -> keep current representation
~~~

Numbers are illustrative only. Actual thresholds must be measured on the target workload and platform. The hysteresis band prevents thrashing when `n` oscillates around a single cutoff.

Beyond size, decisions can rely on graph density, update ratio, query count, or memory budget. Ensure transitions preserve data and invariants.

## 12. Pre-Change Questionnaire

Before changing a representation, answer these questions:

| Question | What to Determine |
|---|---|
| Which operation takes the most time? | Frequency and actual cost of each operation |
| What is the data scale? | Typical size, peak size, and growth rate |
| Does the data need ordering? | Ordered traversal, range queries, min/max |
| Are stable addresses needed? | Pointers, iterators, handles, and reference lifetimes |
| What is the read/write ratio? | Read-heavy, write-heavy, or mixed workload |
| What memory limits exist? | Primary data, overhead, caches, and peak memory |
| What latency must be met? | Median, p95, p99, throughput |
| Is migration safe? | Copying, synchronizing updates, and publishing the new structure |
| Is rollback possible? | Ability to revert if real-world results miss targets |

If bottleneck questions cannot yet be answered, measure further before writing a new optimization. Once evidence is clear, pick the smallest change addressing the root cause and re-verify invariants.

## 13. Self-Check

1. Why can optimizing before knowing the workload make a program more complex without making it faster?
2. What does Big-O help with, and which performance factors does it omit?
3. Why can traversing a contiguous array outperform traversing a linked list even though both are O(n)?
4. When does a hash table fit better than a balanced search tree, and when is the reverse true?
5. Why do adjacency lists typically save memory over adjacency matrices on sparse graphs?
6. Name three measurable signs that a current data structure is no longer suitable.
7. Why do benchmarks require representative data and access patterns?
8. When replacing a dynamic array with another structure, which references or iterators may be affected?
9. What problem does hysteresis prevent when switching representations automatically?
10. How can you prove a change both improves performance and preserves behavior?

When designing data structures, start from operations and invariants, use complexity to screen options, and measure on representative workloads. Change representation when data demonstrates current costs no longer fit goals. This process balances performance, memory, clarity, and maintainability.
