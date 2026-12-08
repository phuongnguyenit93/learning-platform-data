# Comparing Build, Update, Traversal, and Batch Query Costs

A data structure should not be chosen solely because one isolated operation has an attractive Big-O complexity. In a real application, data must be loaded, updated, traversed, searched, and sometimes processed in batches. A structure with very fast point queries may incur high build or memory costs; a structure that updates easily may perform poorly on traversals and range queries.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we choose among arrays, linked lists, hash tables, trees, heaps, and related structures based on invariants, operations, and time and memory costs. This lesson places four operation groups into a single comparison framework: **build**, **update**, **traversal**, and **batch queries**.

## 1. Start from the Workload, Not the Structure Name

Before picking a structure, describe how the application actually uses the data. A workload can be summarized using:

- \(N\): number of elements to store.
- \(B\): number of elements loaded or processed in one batch.
- \(U\): number of insertions, modifications, or deletions over a period.
- \(Q\): number of queries to execute.
- \(S\): number of full or near-full data scans.
- \(K\): total number of elements returned by queries.

Not every workload needs all of these parameters. What matters is distinguishing point queries from range queries, single operations from batch operations, and online updates from updates that can be grouped.

For example, two applications both store one million records yet have very different needs:

| Workload | Dominant Operation Pattern | Initial Selection Direction |
|---|---|---|
| Per-user-ID counters | Load once, look up and update by key | Hash table |
| Nearly static product catalog | Sort once, search and scan by price range | Sorted array |
| Large dataset index on SSD | Frequent updates, searches, and range queries | B+ tree |
| Job processing queue | Add jobs, pop highest-priority element | Heap |
| Single-pass data stream | Load and process sequentially | Array or sequential buffer |

This is only a starting point. Data size, key distribution, update frequency, ordering requirements, memory limits, and I/O costs must also be considered.

## 2. Overall Cost Framework

A practical way to compare options is to estimate total work across an operating cycle:

\[
T_{\text{total}} =
T_{\text{build}}
+ U \cdot T_{\text{update}}
+ Q \cdot T_{\text{query}}
+ S \cdot T_{\text{scan}}
+ T_{\text{batch}}.
\]

This is a cost-accounting model, not a single Big-O formula. Individual operation times can vary by operation type; \(T_{\text{batch}}\) represents the cost of processing passes that can be grouped or jointly optimized.

For each structure, answer four questions:

1. **Build:** how much does it cost to construct the structure from raw data? Is sorting, allocating many nodes, or building secondary indexes needed?
2. **Update:** how much does inserting, modifying, or deleting one element cost? Does it require shifting elements, rebalancing, expanding a table, or rewriting pages?
3. **Traversal:** in what order are all elements read? Does it take advantage of contiguous memory and cache?
4. **Batch queries:** if thousands of keys or ranges need to be queried, can queries be sorted, processed in a single pass, have I/O batched, or reuse intermediate results?

Big-O describes growth rate with respect to input size, but does not fully capture allocation overhead, cache misses, page reads, constant factors, lock contention, or bytes moved. For small datasets, those costs can decide the outcome.

## 3. Comparing Common Structures

The table below uses common assumptions: a dynamic vector has indexed access; a hash table has a good hash function and controlled load factor; search trees are balanced; update operations on a linked list already hold the predecessor node or required position for the list type. If those assumptions change, the costs change as well.

| Structure | Build from \(N\) Elements | Single-Element Update | Full Traversal | Suitable Batch Queries |
|---|---|---|---|---|
| Unsorted vector | \(O(N)\) when appending at amortized cost | Modify by index \(O(1)\); middle insert/delete \(O(N)\) | \(O(N)\), good locality | Single scan for multiple predicates; each linear search query can cost \(O(N)\) |
| Sorted vector | \(O(N\log N)\) if sorting is needed; \(O(N)\) if input is already ordered | Find position \(O(\log N)\), insert/delete \(O(N)\) due to shifting | \(O(N)\), in order | \(Q\) independent point queries \(O(Q\log N)\); sorted queries can use merge scan |
| Linked list | \(O(N)\) if linking nodes in one pass | Insert/delete \(O(1)\) once predecessor node or suitable position is held; finding position is still \(O(N)\) | \(O(N)\), typically poor locality | Often requires \(O(N)\) scan; little advantage for key queries |
| Hash table | \(O(N)\) expected, may trigger rehash | Lookup/insert/delete \(O(1)\) expected | Typically \(O(N+C)\), where \(C\) is bucket count; no key order | \(Q\) key-equality queries \(O(Q)\) expected; range queries unsuitable |
| Balanced search tree | \(O(N\log N)\) for sequential inserts; can be \(O(N)\) when built directly from valid sorted data | \(O(\log N)\) | \(O(N)\) in key order | Point lookups \(O(Q\log N)\); range query \(O(\log N+K)\) |
| Binary heap | \(O(N)\) via bottom-up heapify | Insert/extract extremum \(O(\log N)\); key update depends on position and tracking | \(O(N)\), unsorted | Retrieve \(K\) priority elements \(O(K\log N)\); arbitrary key search typically \(O(N)\) |
| B+ tree | Bulk-load from sorted data roughly \(O(N/B)\) page writes after data prep | Roughly \(O(\log_F N)\) I/Os to locate leaf and update, excluding splits/merges | Ordered traversal roughly \(O(N/B)\) I/Os | Range queries and ordered key batches use leaf links, roughly \(O(\log_F N+K/B)\) I/Os for a contiguous range |

In the table, \(C\) is the hash table's bucket capacity, \(B\) is records per page, \(F\) is the branching factor of the B+ tree, and \(K\) is the number of result elements. I/O counts are approximate models; buffers, caches, and record placement affect actual device accesses. B+ tree range query estimates are most favorable when records reside inside leaf pages or are clustered in key order; if leaves only store pointers to scattered records, reading actual records can incur extra random I/O.

### 3.1. Unsorted Vector

Vectors fit when contiguous storage, fast traversal, and mostly tail updates are needed. Appending at the end has amortized \(O(1)\) cost: occasionally a new region must be allocated and \(N\) elements copied, but that cost is spread across many appends.

Inserting or deleting in the middle of a vector typically shifts trailing elements, costing \(O(N)\). If only one key needs to be found, an unsorted vector must scan linearly. However, if multiple predicates apply to all records, a single scan can check all conditions and avoid repeating separate scans.

### 3.2. Sorted Vector

Sorting data initially costs \(O(N\log N)\), after which point lookups via binary search cost only \(O(\log N)\), and range queries can return \(K\) elements at cost \(O(\log N+K)\).

The weakness is that middle updates cost \(O(N)\) due to shifting elements. If a large batch of updates arrives, it is sometimes more efficient to collect the changes, sort them, and merge with the old vector into a new one. One rebuild can cost less than thousands of individual insertions.

### 3.3. Linked List

A linked list allows fast linking or unlinking of nodes when a pointer to the exact position is already held. Yet locating a node by key still requires traversing from the head, and each node incurs extra pointer memory overhead. Nodes often live in scattered memory regions, so traversal can cause many cache misses.

Do not choose a linked list solely because insert/delete is \(O(1)\). If the application frequently searches for the position before inserting, the \(O(N)\) search cost can outweigh the update benefit.

### 3.4. Hash Table

Hash tables fit when queries are predominantly exact-key lookups. Lookup, insert, and delete costs are typically \(O(1)\) expected, but can degrade with a poor hash function, adversarial keys, or an overly high load factor. Rehashing can make a single update cost \(O(N)\), even though insertion cost is amortized over expansions.

Hash tables do not preserve key order. Retrieving all keys in a range usually requires scanning the entire table or maintaining an additional ordered structure. If the application needs both key-equality and range queries, account for the cost and memory of maintaining two indexes.

### 3.5. Balanced Search Tree

A balanced search tree maintains key order and bounds height to \(O(\log N)\). It supports point lookups, insertions, deletions, and range queries. Inorder traversal returns keys in order in \(O(N)\).

Building a tree by inserting \(N\) elements one by one typically costs \(O(N\log N)\). If the data is already sorted, a balanced tree can be constructed directly by picking the middle element as the root and recursing on the two halves, achieving \(O(N)\). Direct construction must produce a properly balanced structure and must not simply insert in ascending order into a non-self-balancing binary search tree.

### 3.6. Heap

Heaps are optimized for repeatedly extracting the minimum or maximum element. Building a heap from an array via bottom-up heapify costs \(O(N)\), better than \(O(N\log N)\) from repeated individual inserts. However, a heap does not support efficient arbitrary key search, and traversing the heap array does not yield sorted order.

If all elements are needed in sorted order, you can repeatedly pop for a total cost of \(O(N\log N)\), or use heapsort. If only the top \(K\) are needed, a heap is usually a natural choice.

## 4. Build Once or Update Continuously?

Build cost must be weighed together with update frequency. There are two typical scenarios:

**Static or nearly static data.** Data is loaded in batches and then serves many read queries. You can pay the sort or bulk-build cost once to reduce per-query cost. For instance, a product catalog updated nightly can be sorted and indexed before publishing a new version.

**Continuously changing data.** Insertions, deletions, and edits interleave with queries. You need a structure supporting online updates, such as a hash table for point lookups or a balanced tree for both order and range queries.

A useful rule is to compare the cost of individual updates with the cost of batching:

\[
T_{\text{individual}} = U \cdot T_{\text{update}}
\]

and

\[
T_{\text{rebuild}} =
T_{\text{collect}} + T_{\text{sort/build}} + T_{\text{publish}}.
\]

If updates can be deferred and batched, choose the approach with the lower total cost that still meets latency and consistency requirements. Batch rebuilding cannot be used if the application requires every change to take effect immediately.

### 4.1. Example: Updating a Sorted Vector

Suppose a vector has \(N\) keys and \(U\) new keys must be inserted. Inserting each key using binary search to locate the position still requires shifting elements:

\[
O(U\log N + UN)
\]

in the worst case if each insertion shifts a long segment.

If new keys can be batched, sort the new batch and merge the two sorted sequences:

\[
O(U\log U + N + U).
\]

When \(U\) is sufficiently large, one sequential merge typically outperforms many shifts. If \(U\) is very small and immediate updates are required, individual insertion may still be appropriate.

## 5. Full Traversal: Locality and Access Order

Two structures may both traverse \(N\) elements in \(O(N)\), yet real-world execution times can differ significantly.

- **Vector:** elements are contiguous in memory; the CPU often prefetches and utilizes cache lines effectively.
- **Linked list:** must follow pointers from node to node; nodes may be scattered, causing cache misses and hindering vectorization.
- **Hash table:** traverses buckets and element storage; order is unstable, and empty buckets may have to be scanned.
- **Tree:** traverses via pointers; inorder can yield sorted results, but scattered node layouts can have worse locality than vectors.
- **Heap:** the heap array has good locality, though traversal order guarantees only parent-child relationships rather than total order.

If full scans are the dominant operation, pay attention to bytes read, allocation count, cache misses, and memory layout alongside \(O(N)\). A vector can beat a linked list even though both perform linear scans, because the vector exploits contiguous memory.

## 6. Batch Queries: Grouping Work to Reduce Cost

A thousand queries do not have to run as a thousand independent queries. If all queries are known up front, they can be sorted or grouped to share work.

### 6.1. Multiple Point Queries on Sorted Data

Suppose dataset \(A\) is sorted and there are \(Q\) query keys. The straightforward approach runs binary search for each key, costing:

\[
O(Q\log N).
\]

If a copy of the query list can be sorted, two pointers can be used:

1. Sort the queries by key while preserving original indices to return results in input order.
2. Scan the data and the sorted query list from smallest to largest.
3. When the data key is smaller than the query key, advance the data pointer; when equal, record the result; when larger, move to the next query.

The cost is:

\[
O(Q\log Q + N + Q).
\]

When \(Q\) is large, the dataset can be scanned once instead of jumping across many positions via binary search. If the query list is already sorted, the \(O(Q\log Q)\) sorting term disappears.

### 6.2. Multiple Range Queries

With sorted data, a single range query \([L,R]\) can find left and right bounds using two binary searches and then read \(K\) results:

\[
O(\log N + K).
\]

If there are multiple non-overlapping ranges sorted by \(L\), the data and range list can be scanned together with two pointers. Each traversed segment of data is examined once. With overlapping ranges, you must decide whether an element may appear in multiple results; avoiding duplicate reads may require buffers or a different result representation.

### 6.3. Multiple Key-Equality Queries on a Hash Table

For \(Q\) independent keys, a hash table typically has \(O(Q)\) expected cost. If each query needs to look up one key, this can outperform scanning the entire dataset. However, if queries aggregate across multiple conditions or inspect every record, a single table scan may be cheaper than repeating many lookups and deduplicating.

### 6.4. Batch Aggregation Queries

Suppose we need to count orders by customer ID. You can:

- Scan once and update a counter hash table: expected \(O(N)\).
- Sort orders by customer ID and scan consecutive groups: \(O(N\log N)\) to sort, then \(O(N)\) to group.
- If data already resides in a B+ tree keyed by customer ID, traversing leaves in order can support sequential aggregation.

The choice depends on whether the data is already ordered, whether output order must be preserved, and whether the current structure can be reused across multiple aggregations.

## 7. Example Selection by Workload

Suppose a service stores \(N=2\,000\,000\) profiles. In one day, the system:

- Reloads the entire dataset once at the start of the day.
- Executes \(Q=1\,500\,000\) queries by profile ID.
- Executes \(R=30\,000\) range queries by creation date.
- Receives \(U=2\,000\) small updates.
- Exports all profiles ordered by creation date at the end of the day.

A standalone hash table handles profile-ID equality queries fast in expectation, but does not support date range queries or ordered exports. A vector sorted by date handles ranges and sequential export well, yet individual insert/delete updates can cost \(O(N)\). A balanced tree or B+ tree by date supports both updates and range queries; a secondary hash table by profile ID can supplement point lookups.

If the data fits in RAM and must serve both query styles, you can maintain two indexes: a hash table by ID and a tree by date. The cost is increased memory and having to update both indexes within the same logical operation on every change. If the data exceeds RAM, a B+ tree is generally more suitable for the ordered index on external storage.

If profiles rarely change during the day, another option is building both indexes from the morning batch, logging new updates into a small separate region, and merging periodically. This reduces update cost on large indexes while complicating consistent reads across the main dataset and the delta region.

This example shows that a single optimal structure does not always exist. An application can use a primary structure plus secondary indexes, provided synchronized update costs, memory, and rebuild overhead are accounted for.

## 8. Memory and Hidden Costs

Beyond time Big-O, compare memory footprint and operational costs:

- **Vector:** minimal metadata, contiguous elements; may have spare capacity when capacity exceeds size.
- **Linked list:** each node needs one or more pointers; per-node allocation increases overhead and fragmentation.
- **Hash table:** requires extra buckets to keep load factor reasonable; temporary rehashing may require memory for the new table.
- **Balanced tree:** each node holds child pointers and balance or color info; node allocation increases overhead.
- **Heap:** typically stored in a vector, with low metadata and good locality.
- **B+ tree:** requires node pages, separator keys, pointers, and possibly free space to accommodate updates without excessive splitting.

For large datasets, bytes per element can decide which structure fits in RAM. If the structure fits in RAM, queries can avoid out-of-memory I/O; if it exceeds RAM, page reads and locality become far more critical.

## 9. Common Comparison Mistakes

1. **Comparing only one operation.** Expected \(O(1)\) lookup is not enough to pick a hash table if the workload is mainly ordered scans or range queries.
2. **Ignoring build cost.** A balanced tree with fast queries that must be rebuilt constantly can be costlier than a vector or hash table.
3. **Ignoring batch updates.** \(U\) individual insertions can cost more than sorting and merging an update batch.
4. **Equating \(O(N)\) with identical runtime.** Traversing a vector usually exploits cache far better than traversing a linked list with scattered nodes.
5. **Ignoring output size.** If a query must return \(K\) elements, at least \(O(K)\) work is needed to produce or transfer the results.
6. **Using average cost without stating assumptions.** Hash table expected cost depends on the hash function, key distribution, and load factor; worst case can differ greatly.
7. **Forgetting secondary index memory.** Maintaining both a hash table and a tree speeds up queries but raises memory usage and update cost.
8. **Not measuring a representative workload.** Real data, query distribution, caching, and record sizes can make results diverge from theoretical predictions.

## 10. Decision Process

When selecting a structure for a problem, proceed step by step:

1. Write down the operations to support and the invariants to maintain.
2. Estimate \(N\), update count \(U\), query count \(Q\), scan count \(S\), and result volume \(K\).
3. Determine whether queries need key order, exact match, ranges, top-\(K\), or full aggregation.
4. Calculate one-time build cost and update cost over the data lifecycle.
5. Check whether updates or queries can be batched to scan/sort/merge in a single pass.
6. Estimate memory, locality, allocations, cache misses, and I/O.
7. Pick the simplest structure meeting requirements; add secondary indexes only when query gains exceed memory and update costs.
8. Benchmark on a representative workload, recording time, memory, throughput, and high-percentile latency.

A simple scoring model can weight the operation groups:

\[
C =
w_b C_{\text{build}}
+ w_u C_{\text{update}}
+ w_s C_{\text{scan}}
+ w_q C_{\text{query}}
+ w_m C_{\text{memory}},
\]

where \(w_b,w_u,w_s,w_q,w_m\) represent the importance of each cost category in the application. This is not a formula to replace benchmarking; it clarifies why a structure is selected. Weights must come from product requirements, operation frequencies, and resource constraints.

## 11. Takeaways

Build, update, traversal, and batch query costs must be evaluated together. Vectors fit contiguous data, fast traversal, and tail updates; sorted vectors fit searches and range queries with rare updates; hash tables fit key lookups; balanced trees preserve order alongside mutability; heaps excel at retrieving priority elements; B+ trees suit large datasets needing ordered and range queries.

When multiple queries or updates are known in advance, look for ways to batch them: sort queries for a merge scan, merge an update batch into a sorted vector, or bulk-load an index. Batch processing reduces redundant work and takes better advantage of locality.

There is no best data structure for every workload. Start from actual invariants and operations, compute total lifecycle cost, factor in memory and locality, and measure on representative data before finalizing the design.
