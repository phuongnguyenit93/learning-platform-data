# Building a Decision Table by Data Volume, Memory, and Operation Mix

Choosing a data structure is a workload and resource decision. You need to know how many elements exist, how many bytes each element occupies, whether the dataset fits in RAM, how much memory must be reserved for the operating system and other tasks, and the proportions of lookups, scans, inserts, deletes, range queries, and priority retrievals. A hash table can be very fast for exact lookups yet consume significant memory; a balanced tree supports ordering and range queries yet adds node and pointer overhead; a contiguous array minimizes overhead and exploits cache yet costs O(n) for middle insertions.

This lesson belongs to the **Selection and Design** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in data structures across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/memory complexity to select appropriate structures. This lesson builds a decision table from three sets of inputs: **data volume and footprint**, **memory budget**, and **operation mix**. We will estimate memory, compare complexity, examine cache locality and growth headroom, and apply them to concrete workloads.

## 1. Start with the Right Questions

Do not start by asking “is a hash table or a tree faster?”. First answer:

1. How many elements exist now and are projected in the future?
2. What key, value, metadata, and payload comprise a single element?
3. Does the data fit in RAM after reserving room for the runtime, caches, requests, and headroom?
4. What are the ratios of reads, writes, deletes, scans, range queries, and min/max retrievals?
5. Is stable ordering required, or only lookup by key?
6. What limits exist on p95/p99 latency, throughput, and initialization time?
7. Can data spike suddenly or must it outlive a single run?

The right structure is one that meets the workload within resource limits, not necessarily the structure with the smallest Big-O for one isolated operation.

## 2. Describe Data Volume

Let:
- `n`: current element count.
- `n_max`: projected maximum element count across the workload lifecycle.
- `b_payload`: average payload bytes per element.
- `b_key`: key bytes.
- `b_metadata`: metadata required by the structure.
- `M_data`: total data and structural footprint.

Simple estimate:

\[
M_{data}\approx n\cdot(b_{payload}+b_{key}+b_{metadata}).
\]

This is a preliminary model. A hash table also has empty buckets, capacity slack, and collision metadata; a tree has node objects and pointers; a dynamic array has capacity larger than size; allocators may add overhead and fragmentation.

When element sizes are non-uniform, do not rely solely on the mean. Inspect p95/p99 sizes, maximum size, and payload distribution. A few very large records can significantly alter footprint and latency.

## 3. Determine the Usable RAM Budget

Never treat total physical RAM as memory available to your data structure. An estimation workflow:

\[
M_{available}=M_{physical}-M_{OS}-M_{runtime}-M_{other}-M_{reserve}.
\]

Where:
- `M_OS`: memory needed by the operating system and background services.
- `M_runtime`: process heap, stack, code, libraries, and runtime overhead.
- `M_other`: caches, connections, concurrent requests, and other tasks.
- `M_reserve`: headroom to avoid swapping, OOM, or memory pressure.

Then compare projected footprint against `M_available`, not just installed physical RAM.

Reserve headroom depends on environment and operational policy; no single fixed percentage fits every system. For production services, use measurements from production-like environments and retain headroom for peak load, resizing, or compaction.

## 4. Account for Capacity and Temporary Memory

Required memory is not just live data:

\[
M_{total}=M_{live}+M_{unused\ capacity}+M_{index}+M_{temporary}+M_{runtime\ overhead}.
\]

For example:
- Dynamic arrays have size `n` yet capacity `c >= n`.
- Hash tables maintain empty buckets to preserve load factor.
- Resizing a hash table may temporarily hold both old and new tables simultaneously.
- Sorting or compaction may require extra buffers/outputs.
- Snapshots/copy-on-write may keep both old and new pages alive for a period.
- Concurrent workloads need per-worker queues, request contexts, and buffers.

A design that barely fits in RAM at steady state can still OOM during resizing, index rebuilding, or compaction. Estimate peak memory during state transitions.

## 5. Quantify the Operation Mix

Let `p_i` be the proportion of operation type `i` in the total workload, summing to 1. For example:
- `p_lookup`: lookup ratio.
- `p_insert`: insert ratio.
- `p_delete`: delete ratio.
- `p_scan`: full scan ratio.
- `p_range`: range query ratio.
- `p_priority`: min/max or priority extraction ratio.

An average-cost model can provide an initial comparison:

\[
T_{avg}\approx\sum_i p_i\cdot T_i(n).
\]

`T_i` must be measured or estimated under matching conditions, rather than plugging raw Big-O into the formula. An O(1) lookup can incur multiple cache misses; an O(n) scan can be very fast due to sequential access.

Beyond ratios, know the absolute rate. 99% lookups at 100 requests/second is vastly different from 99% lookups at 1 million requests/second.

## 6. Choose Appropriate Performance Metrics

Do not measure only mean time. Production workloads typically need monitoring of:

| Metric | Meaning | When It Matters |
| --- | --- | --- |
| Throughput | Operations per second | High load, batch processing |
| p50 latency | Median latency | Typical experience |
| p95/p99 latency | Tail latency | SLAs, interactive systems |
| Peak memory | Maximum memory usage | Avoiding OOM and swap |
| Build time | Time to construct structure/index | Static data or periodic rebuilds |
| Update cost | Insert/delete/update cost | Dynamic workloads |
| Scan bandwidth | Sequential read speed | Exports, analytics, range scans |

A structure with high throughput yet severe p99 spikes from resizing or lock contention may fail services requiring steady latency.

## 7. Complexity Table of Common Structures

The table below gives typical bounds; assumptions and implementation details can alter results.

| Structure | Lookup | Insert | Delete | Ordered Traversal |
| --- | --- | --- | --- | --- |
| Unsorted array | O(n) | O(1) if appending | O(n) to locate | No |
| Sorted array | O(log n) | O(n) | O(n) | Yes |
| Dynamic array | O(1) by index | O(1) amortized at end | O(n) in middle | By position |
| Linked list | O(n) | O(1) if position is held | O(1) if node is held | By links |
| Hash table | O(1) expected | O(1) expected | O(1) expected | Not guaranteed |
| Balanced BST | O(log n) | O(log n) | O(log n) | Yes |
| Binary heap | O(n) for arbitrary key | O(log n) | O(log n) to extract root | Only root is priority-ordered |
| Bitset | O(1) membership | O(1) set bit | O(1) clear bit | Can scan by bits |

Hash tables have O(n) worst case for search/insert/delete under adversarial collision models. Balanced BSTs must maintain balance to keep O(log n). Heaps are not ordered sets: they do not efficiently support range queries or predecessors.

## 8. Decision Table by Data Volume and RAM

The “small,” “medium,” and “large” tiers below are defined by measured footprint relative to `M_available`, not fixed element-count cutoffs.

| Volume / Footprint | RAM Status | Selection Direction | Watch Out For |
| --- | --- | --- | --- |
| Small, fits in cache | Abundant | Array, sorted array, small hash table | Favor simplicity and locality |
| Medium, fits in RAM | Headroom available | Hash table, balanced BST, dynamic array | Pick by operation mix |
| Large, near RAM limit | Low headroom | Packed arrays, CSR/CSC, compact indexes, partitioning | Avoid object overhead and resize spikes |
| Larger than RAM | Cannot stay fully resident | B+ tree, LSM-tree, external sort, streaming | Optimize block I/O and caching |
| Sparse set on huge domain | Full-domain array infeasible | Hash map, domain-matched sparse set, adjacency list | Do not allocate blindly by universe size |

If footprint exceeds RAM, adding RAM is not the only option. You can partition by key, stream-process, store sorted runs, or use a B+ tree or LSM-tree to load only needed blocks.

## 9. Decision Table by Operation Mix

| Dominant Mix | Structures to Consider | Reason |
| --- | --- | --- |
| Exact lookup, insert/delete, no order needed | Hash table | O(1) expected |
| Exact lookup, order and range queries needed | Balanced BST or ordered index | O(log n), range O(log n + k) |
| Heavy indexed reads and scans | Array/dynamic array | O(1) access, good locality |
| Read-heavy, rarely changing data | Sorted array or static index | Binary search, compact storage |
| Continuous appends, read in insertion order | Dynamic array or append log | Amortized O(1) append |
| Insert/delete at known nodes | Linked list | O(1) pointer updates |
| Continuous priority extraction | Heap/priority queue | Peek O(1), push/pop O(log n) |
| Membership on small, dense domain | Direct array or bitset | Indexed access |
| Sparse graph, neighbor traversal | Adjacency list | O(V+E) memory |
| Dense graph, constant edge checks | Adjacency matrix | O(1) edge check |
| Larger than RAM, write-heavy | LSM-tree | Sequential writes, compaction |
| Larger than RAM, key/range queries | B+ tree or external index | Page/block access |

`k` in the range query formula `O(log n + k)` is the number of returned elements.

## 10. Static Data, Dynamic Data, and Update Cost

Static or rarely changing data lets you pay build costs once:
- Sort an array and binary search.
- Build indexes or compact representations.
- Block-compress data.
- Build CSR/CSC from sparse matrices.
- Precompute lookup tables.

Dynamic data requires frequent updates:
- Hash table fits key-based lookup/update.
- Balanced BST fits when both updates and ordering are needed.
- Dynamic array fits appends and indexed access.
- Linked list fits local changes when nodes are already held.
- LSM-tree fits larger-than-RAM append/merge writes.

If updates happen only in batches, you can keep a read-optimized structure and rebuild periodically. Account for rebuild duration, peak memory, and the window where old and new versions must serve simultaneously.

## 11. Data Density and Dense/Sparse Choice

Given a domain of U positions and N populated positions:

\[
density=\frac{N}{U}.
\]

- High density: direct array, bitset, or dense matrix can be effective.
- Low density: hash map, sparse array, COO/CSR/CSC, or adjacency list usually saves space.
- Density changing over time: consider format conversion by threshold and factor in conversion cost.

With a bitset, payload is roughly U/8 bytes. With a direct-address array of b-byte values, payload is roughly U×b bytes. A sparse map needs N entries plus key/value/bucket overhead. The break-even point must be computed from actual data types and implementation.

## 12. Ordered vs. Unordered: Deciding by Query Type

If you only ask “does key exist?” or fetch a value by key, a hash table is usually a strong candidate. If you need:
- All keys in `[a,b]`.
- Nearest element less than or greater than x.
- Ascending traversal.
- Continuous min/max.

then a balanced BST or sorted index is more suitable.

You can combine two structures, e.g., a hash map for ID lookup and a sorted index for range queries. However, account for duplicate memory and the cost of updating both indexes synchronously. If one index fails to update, invariants between structures can break.

## 13. Actual Memory: Array, Hash Table, and Tree

An illustrative comparison for `n` elements:

- Packed array: roughly `n × element size`, plus unused capacity.
- Hash table: `n` entries plus empty buckets, key/value storage, hash metadata, and allocator overhead.
- Balanced tree: `n` nodes plus two or more pointers, balance metadata, and allocator overhead.
- Linked list: `n` nodes plus next/prev pointers and allocator overhead.
- Heap: roughly `capacity × element size` in a contiguous array.

No single overhead factor holds across every language and library. Measure with a profiler or memory snapshot on your exact runtime. In particular, Python object graphs typically incur much higher overhead than packed arrays or C-style buffers.

Hypothetical measured example:
- One packed record occupies 32 bytes.
- One hash map entry after buckets/metadata averages 80 bytes.

With n = 10 million, corresponding footprints are roughly 320 MB and 800 MB (decimal units). These are illustrative figures using hypothetical numbers; substitute measured footprints from your actual implementation.

## 14. Cache Locality and Access Cost

Big-O does not capture full real-world runtime.

- Arrays store elements contiguously, aiding prefetching and avoiding pointer chasing.
- Linked lists scatter nodes, so each step can trigger a cache miss.
- Hash tables take few average steps, yet buckets may scatter across RAM.
- Balanced trees traverse multiple nodes and branches.
- Heaps use arrays, so parent/child hops have better locality than linked trees.
- CSR/CSC packs sparse elements into contiguous segments, helping row/column scans.

When `n` fits in cache, an array or sorted array can beat structures with better Big-O yet heavy pointer usage. When data exceeds cache, sequential vs. random access patterns become even more consequential.

## 15. Larger Than RAM: Moving to External-Memory Models

If data cannot stay fully resident in RAM, pick structures optimizing block I/O:
- B+ trees pack many separators and child pointers per page, fitting point lookups and range scans on storage.
- LSM-trees write to memtable/WAL then flush SSTables and compact, fitting write-heavy workloads.
- External merge sort produces RAM-sized sorted runs and merges multiple runs.
- Streaming processes blocks or records without holding the entire dataset.
- Partitioning splits the key space or workload into memory-sized pieces.

In block I/O models, let `B` be elements per block and `M` be elements fitting in RAM. Sequential block reads are usually far cheaper than many random accesses. Therefore consider both read/write amplification and cache hit rates, not just comparison counts.

## 16. Decision Examples for Three Workloads

**A. Read-Heavy Catalog Updated Nightly**
- Data fits in RAM; needs key lookup and range scans.
- Build a sorted array nightly for range scans; if exact lookups dominate, add a hash index.
- Measure build time and peak memory when creating the new index.

**B. Continuously Updated Session Store**
- Lookup by session ID, frequent inserts/deletes, no ordered traversal needed.
- Hash table is the primary candidate.
- If data exceeds RAM or requires persistence/durability, consider partitioning or a suitable storage engine.

**C. Priority Task Queue**
- Add tasks and extract the highest-priority task.
- Heap/priority queue fits; if arbitrary tasks must be canceled by ID, a secondary map from ID to heap position may be needed.
- Maintain invariants between the heap and secondary map whenever nodes swap.

## 17. Building a Weighted Decision Table

When multiple candidates exist, score them across criteria and assign weights by importance. For example:

| Criterion | Illustrative Weight |
| --- | ---: |
| Lookup latency | 30% |
| Update throughput | 20% |
| Memory footprint | 25% |
| Range query | 15% |
| Implementation complexity | 10% |

Rate each candidate on the same scale, such as 1–5. Total score:

\[
Score(structure)=\sum_i weight_i\cdot rating_i.
\]

This is a decision aid, not absolute scientific proof. Never let total score mask a hard constraint: if a structure exceeds RAM or misses p99 latency targets, high scores elsewhere cannot save it.

Eliminate candidates violating hard constraints first, then rank the remaining options.

## 18. Benchmarking and Validating Assumptions

Benchmarks must represent real workloads:
1. Use data matching production size and distribution.
2. Reproduce accurate ratios of lookup/insert/delete/range/scan.
3. Warm up the runtime and caches where appropriate.
4. Measure throughput, p50/p95/p99 latency, and peak memory.
5. Measure build, resize, compaction, and recovery times if applicable.
6. Repeat multiple runs and record variance.
7. Compare on the same machine, runtime, configuration, and semantics.

Do not benchmark only favorable cases. Test key skew, unfavorable hash collisions within reasonable bounds, sudden data spikes, cold caches, and delete/update heavy runs. Benchmark results are meaningful only if both structures perform the same work with the same correctness guarantees.

## 19. Common Mistakes When Building a Decision Table

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Using only `n` without measuring bytes/record | Wrong RAM estimate | Measure actual entry footprint |
| Treating total RAM as the budget | OOM on peak or resize | Subtract OS, runtime, and headroom |
| Comparing only Big-O | Ignores cache misses and allocations | Benchmark representative workloads |
| Optimizing only lookup | Range queries or updates become bottlenecks | Use operation ratios for weighted cost |
| Picking hash table despite needing order | Requires extra sorting or scanning | Use ordered index or dual structures |
| Picking linked list just for O(1) insert/delete | O(n) position lookup, poor locality | Check whether position is held or must be searched |
| Picking sparse despite nearly dense data | Metadata exceeds savings | Calculate memory crossover |
| Ignoring peak memory on rebuild | OOM during index cutover | Account for both old and new structures |
| Benchmarking too-small datasets | Misses resize, cache, and memory pressure | Test at production scale |
| Using weighted scores to ignore hard limits | Picks an unrunnable structure | Filter out constraint violations first |

## 20. Decision Process and Self-Check Questions

### Decision Process

1. **Quantify data:** `n`, `n_max`, key/value sizes, and payload.
2. **Estimate footprint:** include entries, capacity slack, metadata, indexes, and temporary memory.
3. **Compute RAM budget:** subtract OS, runtime, caches, concurrent requests, and headroom from physical RAM.
4. **Describe mix:** proportions of lookup, insert, delete, scan, range, and priority operations.
5. **Set constraints:** p95/p99 latency, throughput, build time, durability, and growth headroom.
6. **Pick candidate groups:** array, hash table, balanced tree, heap, sparse representation, graph representation, or external-memory structure.
7. **Compare complexities:** average, expected, and worst case; include key comparison cost if relevant.
8. **Examine locality and peak memory:** cache misses, pointer overhead, resizes, rebuilds, and compaction.
9. **Eliminate candidates violating hard constraints:** exceeding RAM or missing SLAs.
10. **Benchmark and revisit:** use representative workloads, measure empirically, and review as data evolves.

### Self-Check Questions

1. Why is element count `n` alone insufficient to estimate memory?
2. Which items separate `M_available` from physical RAM?
3. Why must peak memory during resizing or rebuilding be accounted for?
4. How do operation ratios `p_i` help construct a decision table?
5. When is a hash table preferable to a balanced BST?
6. When is a balanced BST worth choosing even though lookups are typically slower than a hash table?
7. Why cannot a heap replace an ordered set?
8. When is an adjacency matrix more suitable than an adjacency list?
9. How does density `N/U` influence the dense/sparse choice?
10. Why can an array outperform a linked list even though both traverse in O(n)?
11. When data exceeds RAM, which workloads do B+ trees, LSM-trees, and external sorts address?
12. After which check should weighted scores be applied?
13. Which metrics beyond mean time should benchmarks measure?
14. As a workload shifts, what signs indicate it is time to re-evaluate the structure?

**Takeaway:** A good decision table starts from measured footprint and actual RAM budget, then factors in operation mix and latency requirements. Arrays suit indexed access and scans; hash tables suit unordered key lookups; balanced BSTs suit range queries; heaps suit priority extraction; sparse representations suit large domains with few elements; B+ trees, LSM-trees, and external algorithms suit datasets exceeding RAM. Eliminate candidates violating hard constraints first, then benchmark the remaining options on representative workloads.
