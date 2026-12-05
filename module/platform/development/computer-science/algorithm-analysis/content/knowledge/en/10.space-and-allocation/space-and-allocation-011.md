# Memoized caches, object lifetimes, and reclaimability

## Learning objectives

After this lesson, you will be able to:

- Distinguish caches, buffers, and storing intermediate results via memoization.
- Estimate memory capacity based on entry count, key size, value size, and metadata.
- Analyze how the number of computed states affects an algorithm's memory.
- Describe an object's lifecycle from allocation until it is no longer used and is reclaimed.
- Distinguish allocated memory, live memory, reachable memory, and reclaimed memory.
- Explain manual memory management, reference counting, RAII, and garbage collection.
- Compute peak memory when multiple objects coexist, including the recursion stack and output.
- Evaluate the effects of replacement policies, fragmentation, and repeated allocation.
- Balance runtime, cache capacity, recomputation cost, and memory limits.

## 1. Memory is a resource with a lifetime

Algorithm analysis often begins with operation counts, but memory can also determine whether a solution is usable. An algorithm can reduce time by storing computed results, keeping index structures, or creating intermediate objects. In return, that data occupies memory and must be managed throughout the program's lifetime.

When analyzing memory, three questions must be answered:

1. What data is created or allocated?
2. What data is still needed at the same point in time?
3. When can the memory region be reclaimed or reused?

The number of bytes ever allocated across an entire run is not the same as the memory needed at a single moment. A program can allocate and free millions of small objects sequentially while keeping only a few objects alive simultaneously. Conversely, a cache that retains every result from start to finish can cause live memory to grow with the number of queries.

To describe this accurately, we usually care about **live memory** and **peak memory**, alongside total allocation volume.

## 2. Distinguishing cache, buffer, and memoization

All three concepts relate to holding data, but their purposes differ.

| Mechanism | Purpose | Example | Lifecycle question |
|---|---|---|---|
| Cache | Keep data that may be needed again to avoid re-accessing or recomputing | Caching query results, web pages, decoded data | When is an entry evicted or expired? |
| Buffer | Temporarily hold data during transfer, reading, writing, or batch processing | File read buffer, batching data before writing | When is data consumed and the buffer reused? |
| Memoization | Store results of function calls by input or state to avoid recomputation | Storing solved states in dynamic programming | How many distinct states are stored? |

A buffer is usually reused after its data is consumed. A cache can retain data across multiple operations to serve subsequent accesses. Memoization is usually a form of storing results keyed by parameters or state; the result table may live until the computation ends or longer if held in a shared object.

These concepts can overlap. For example, a system might use a buffer to batch cached results before writing them to disk. During analysis, identify each structure's purpose and release timing.

## 3. Capacity model of a cache

Suppose a cache holds \(k\) entries. Each entry consists of:

- Key, used to look up the entry.
- Value, the result to retain.
- Metadata, such as creation time, expiration time, access counter, or links in an LRU list.

If each entry has a nearly fixed average size, cache capacity has the form:

\[
S_{\mathrm{cache}}(k)=O(k).
\]

If a more detailed byte-level model is needed, one can write:

\[
M_{\mathrm{cache}}
=
\sum_{i=1}^{k}
\left(
B_{\mathrm{key},i}
+B_{\mathrm{value},i}
+B_{\mathrm{meta},i}
\right)
+M_{\mathrm{index}},
\]

where \(M_{\mathrm{index}}\) is memory for the hash table, search tree, or index structure.

If keys and values vary in size, bounding the entry count is not enough to deduce an accurate byte bound. A cache with 1,000 small entries can be lighter than a cache with 100 entries containing large arrays.

### Example: query result cache

Suppose each cache entry holds:

- Query key with average length 80 bytes.
- Result with average length 2,000 bytes.
- Metadata and link structures taking 120 bytes.

With \(k=500\) entries, payload and metadata total approximately:

\[
500(80+2000+120)=1{,}100{,}000\text{ bytes}.
\]

The actual number can be even larger due to object headers, memory alignment, hash table spare capacity, and the allocator. This calculation is a logical size estimate, not a guarantee of the bytes the process will use.

### Auxiliary memory and output memory

When analyzing an algorithm, state clearly whether output data is counted. If an algorithm returns a list of \(k\) results and keeps that list in memory, the output can occupy \(O(k)\). If it only writes results to a stream without storing them, auxiliary memory can be smaller.

Similarly, an application's shared cache can be viewed as long-lived storage state or per-request auxiliary memory, depending on the scope being analyzed. Define the measurement boundary before summing components.

## 4. Memoization and the number of computed states

Memoization stores the results of solved states. In recursive dynamic programming, the same state may be requested many times. Storing results avoids recomputation, but each stored state requires memory.

Let:

- \(q\) be the number of distinct states actually computed.
- \(b\) be the average size for the key, result, and metadata of one state.
- \(h\) be the maximum recursive call depth.

When the memo table has \(q\) entries, table memory is approximately:

\[
S_{\mathrm{memo}}=O(qb).
\]

If \(b\) is constant under a word-counting model, we write \(O(q)\). If each state's value contains a large structure, we must account for that structure's size rather than treating each entry as one memory word.

The recursion stack is a separate component. If each call frame occupies constant space and maximum depth is \(h\), the stack uses \(O(h)\). Total auxiliary memory can be:

\[
S(n)=O(qb+h).
\]

Do not equate the number of function calls with the number of states. A state may be requested many times yet computed and stored only once. The total number of calls can be much larger than \(q\).

### Example: Fibonacci with memoization

The Fibonacci sequence is defined as:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2).
\]

Direct recursion recomputes many intermediate values. If results are stored by index, each state from 0 to \(n\) only needs to be computed once.

~~~text
FIB-MEMO(n, memo):
    if n is 0 or n is 1:
        return n

    if memo contains n:
        return memo[n]

    value = FIB-MEMO(n - 1, memo)
          + FIB-MEMO(n - 2, memo)

    memo[n] = value
    return value
~~~

There are \(O(n)\) distinct states and the memo table holds \(O(n)\) results. Maximum recursion depth is also \(O(n)\). Thus, total auxiliary memory is \(O(n)\) if each value and call frame is counted as constant size.

Time drops from the exponential growth of repeated recursion to \(O(n)\) state evaluations, assuming arithmetic operations have constant cost. If Fibonacci numbers grow large enough to require multi-byte integers, arithmetic cost and value size grow with \(n\); in that case, the constant-word model is a simplification that must be stated explicitly.

## 5. Stored states can be fewer than the entire state space

One benefit of memoization is storing only the states actually accessed. Let \(N\) be the total number of possible states and \(q\) be the number of states requested in a single run. We have:

\[
q\leq N.
\]

If a problem has very many potential states but a specific input touches only a small fraction, memoization can use less memory than a full dynamic programming table.

Conversely, if almost all states are accessed, the memoization table can be nearly as large as a tabulation table. In that case, the recursive approach also pays the extra cost of call stack frames.

### Example: paths in a grid with obstacles

A table with \(m\) rows and \(n\) columns has at most \(mn\) position states. If only a small region is reachable from the starting cell, memoization may store only the visited cells. In the worst case, every cell may be visited and the memo table requires \(O(mn)\) entries.

Iterative dynamic programming tabulation usually allocates the entire table upfront, so memory is \(O(mn)\) regardless of how many cells are visited in the run. Memory can be reduced if the recurrence only needs a few previous rows or columns, though that depends on the dependency relation among states.

### Comparison table

| Storage approach | Number of stored entries | Additional components |
|---|---|---|
| Sparse memoization | Actually visited states \(q\) | Keys, hash table, recursion frames |
| Full tabulation | Entire table \(N\) | Result array or matrix |
| Rolling tabulation | Rows/columns needed for current step | Previous-row and current-row buffers |

Which approach to choose depends on the density of accessed states, lookup cost, recursion depth, and the ability to optimize state dependencies.

## 6. Bounded caches and replacement policies

An unbounded cache can keep growing in memory as new keys appear. A practical cache usually has a limit by entry count, byte count, or a resource budget.

When the cache is full, the system must choose entries to evict. Common policies include:

- **LRU (Least Recently Used):** evicts the entry accessed least recently.
- **FIFO (First In, First Out):** evicts the entry inserted earliest.
- **LFU (Least Frequently Used):** prefers keeping entries with high access frequency.
- **TTL (Time To Live):** entries expire after a period of time.
- **Size-based:** evicts an entry or group of entries to bring total capacity below budget.

With a cache of at most \(k\) bounded-size entries, payload and metadata memory is bounded by \(O(k)\) in a model where each entry has bounded size. With a byte limit \(B\), the system can control data volume better, though index and object overhead still need to be accounted for.

### Example: LRU with a hash table and linked list

An LRU implementation often combines:

- A hash table mapping keys to nodes.
- A doubly linked list storing recent access order.
- Each node containing key, value, and two links.

With \(k\) entries, both the hash table and list use \(O(k)\) memory. Retrieving an entry by key and moving the node to the front of the list typically takes \(O(1)\) expected time when the hash table operates under standard assumptions. That is the operation time cost; cache capacity still grows with the number of retained entries.

~~~text
GET(key):
    if key not in table:
        return MISS

    node = table[key]
    move node to front of recencyList
    return node.value

PUT(key, value):
    if key exists:
        node = table[key]
        update value
        move node to front
        return

    create node and insert at front
    add node to table

    if cache exceeds capacity:
        victim = remove node from back
        remove victim.key from table
~~~

When evicting a node, references in both the list and the hash table must be removed. If only one side is removed, the node may still be retained and not reclaimed. In a garbage-collected environment, removing references makes the node eligible for reclamation when no other references remain. In a manually managed environment, the memory must be freed properly according to ownership rules.

## 7. Caches need consistency and invalidation policies

A cache entry is only useful if it remains accurate with respect to the data the application needs. When source data changes, old results can become stale. Therefore, a cache needs a policy defining when an entry remains valid.

Common approaches include:

- Event-based invalidation when source data changes.
- TTL to limit entry age.
- Versions or timestamps in cache keys.
- Clearing the entire cache when configuration or data source changes.
- Re-checking validity conditions before use.

This policy directly affects memory. If entries are never deleted or expired, entry count can grow with the number of keys ever seen. If TTL only marks entries as expired without a cleanup step, actual memory may still hold those entries longer than expected.

One must distinguish **logically expired** from **freed from memory**. An expired entry can remain in the table until an access, cleanup task, or reclamation policy runs.

## 8. Lifecycle of an object

An object typically goes through these stages:

1. **Allocation:** the program requests a memory region to hold the object.
2. **Initialization:** fields are assigned valid values and invariants are established.
3. **Use:** one or more variables, data structures, or program components hold references to the object.
4. **End of use:** the object is no longer needed for the current task.
5. **Unreachability or deallocation:** the last reference is removed, or the program invokes a deallocation mechanism according to the management model.
6. **Reclamation and reuse:** the memory region is returned to the allocator or runtime so it can be used for other allocations.

These stages do not always occur close together. An object may stop being logically needed yet still have references in a cache, global variable, closure, or queue. In that case, the runtime still considers it retained.

In automatic memory management systems, an object that is no longer reachable usually becomes a candidate for collection. Collection may occur later, not necessarily immediately when the final reference disappears.

## 9. Stack, heap, and storage regions with different lifetimes

Two commonly mentioned storage regions are the stack and the heap.

### Call stack

Each function call can create a call frame containing parameters, local variables, return address, and execution information. When the function ends, the frame is usually popped from the stack.

If recursion depth is \(h\) and each frame occupies space \(c\), stack memory is approximately:

\[
S_{\mathrm{stack}}=O(ch)=O(h)
\]

when \(c\) is constant.

Deep recursion can cause stack overflow even when the algorithm holds little data on the heap. Converting to a loop can eliminate most call frames, though one must check whether the algorithm has to save state in an explicit stack of its own.

### Heap and dynamic allocation

The heap is usually used for objects whose size or lifetime is not simply tied to the scope of a single function call. Heap objects can be held by multiple components and outlive the function that created them.

For example, a function creates a result list and returns it to the caller. The nodes of the list can continue living after the function's call frame has disappeared.

Do not treat the stack and heap as regions with the same reclamation rules. The stack usually follows call-and-return order; the heap requires separate ownership, deallocation, or collection rules.

## 10. Manual memory management

In a manual management model, the program or programmer must free memory when it is no longer in use. Allocation and deallocation usually appear as explicit pairs of operations.

~~~text
buffer = allocate(size)

if allocation failed:
    return ERROR

use(buffer)
release(buffer)
~~~

If unnecessary memory is forgotten and not freed, the program can suffer a memory leak. If freed too early while references still use it, the program can access invalid memory. If the same region is freed multiple times, behavior can be undefined or corrupt the allocator, depending on the system.

### Ownership rules

One way to reduce errors is to clearly specify who owns an object and who has the right to free it. An object should have an understandable ownership rule:

- The owner creates the object and is responsible for ending its lifetime.
- Borrowers only use it within the permitted duration.
- When ownership is transferred, the old owner no longer frees or uses it as owner.
- If multiple parties share it, reference counting or appropriate synchronization rules must be in place.

In C++, RAII ties a resource to an object's lifetime: when the owning object goes out of scope or is destroyed, the destructor releases the resource. Smart pointers such as unique_ptr and shared_ptr express different forms of ownership. RAII is also useful for files, locks, and sockets, not only memory.

In Rust, ownership and the borrow checker help control reference usage and object destruction timing; Rc and Arc support sharing via reference counting when needed. These mechanisms change how lifetimes are expressed, but do not eliminate the need to analyze capacity and live object counts.

## 11. Reference counting and its limitations

Reference counting attaches to each object a counter of how many references currently hold it. When a new reference is created, the counter increments; when a reference is removed, the counter decrements. When the counter reaches 0, the object can be freed immediately under this mechanism.

Advantages:

- Lifetimes are often more predictable than batch collection.
- Unreferenced objects can be reclaimed quickly.
- Can be combined with shared ownership.

Limitations:

- Every reference change incurs the overhead of updating the counter.
- Counters and synchronization operations can be expensive in multithreaded environments.
- Reference cycles can keep objects holding onto each other even when no access path remains from the program.

### Example of a reference cycle

Suppose object A holds a reference to B and B holds a reference to A. When external code drops both references, each object's counter remains greater than 0 due to the internal reference in the cycle. Pure reference counting cannot conclude that both are no longer usable.

Some runtimes solve this with a tracing garbage collector, weak references, or design rules avoiding ownership cycles. When using a cache containing objects with circular links, understand the mechanism the runtime uses.

## 12. Garbage collection and reclaimability

Garbage collection (GC) automatically identifies objects no longer held by the program from its root set (roots) and reclaims their memory.

A tracing collector usually starts from roots such as the active stack, global variables, and runtime references, then marks reachable objects. Unmarked objects can be reclaimed.

GC algorithms have many variants:

- **Mark-sweep:** marks live objects, then sweeps and reclaims unmarked regions.
- **Copying collector:** copies live objects to another region and discards the old region.
- **Generational collector:** prioritizes collecting young objects because many objects have short lifetimes.
- **Incremental or concurrent GC:** splits collection work into parts or runs concurrently with the application to reduce long pauses.

These techniques carry CPU and metadata overhead and can cause pauses. GC does not make memory infinite. If a program keeps references to every result in an unbounded cache, GC cannot reclaim those results because they remain reachable.

### Reclaimable does not mean reclaimed

When an object loses its last strong reference, it may become eligible for GC collection. However, when GC runs is decided by the runtime. Memory reclaimed at the allocator level is also not necessarily returned immediately to the operating system; the allocator may retain it to serve future allocations.

Therefore, distinguish:

- Object is no longer reachable (cannot be reached from roots).
- Object has been reclaimed by GC.
- Memory region has been marked reusable by the allocator.
- Memory has been returned to the operating system.

These four states can occur at different times.

## 13. Objects retained even when the program no longer needs them

A common source of memory growth is leftover references. An object may remain reachable and thus not be reclaimed, even after its original task has finished.

Examples:

- A global variable holding a list of results from every request.
- An unbounded cache that never deletes old keys.
- A closure capturing a reference to a large object.
- A listener or callback not detached from a closed component.
- A queue holding completed tasks that have not been removed.
- A small view holding a reference to an entire large underlying buffer.

### Example: a view retaining an entire large array

Suppose a large array is 100 MB. The program creates a view representing only 1 KB of data, but the view keeps a reference to the original buffer. While the view is retained, the 100 MB buffer can remain alive.

The size of data visible through a view does not necessarily equal the size of the memory retained. When analyzing memory, trace references back to the original allocation.

### Memory leaks across different models

- With manual management, leaks occur when allocated memory loses every path to being freed.
- With tracing GC, leaks usually occur when unneeded references are kept, keeping objects reachable.
- With reference counting, reference cycles can keep objects alive if there is no cycle-handling mechanism.

Therefore, "having GC" does not mean memory leaks are impossible.

## 14. Peak memory and the live object set

To analyze space, view memory as a function of execution time \(t\).

Let \(L(t)\) be the total size of objects alive at time \(t\). Peak memory is:

\[
M_{\mathrm{peak}}=\max_t L(t).
\]

If components coexist simultaneously, we can estimate:

\[
M_{\mathrm{peak}}
\approx
M_{\mathrm{cache}}
+M_{\mathrm{working}}
+M_{\mathrm{stack}}
+M_{\mathrm{output}}
+M_{\mathrm{runtime}}.
\]

This formula is a breakdown for inventorying; avoid double-counting a memory region referenced by multiple variables. \(M_{\mathrm{runtime}}\) may include metadata, allocator memory, GC management tables, and other internal structures.

### Many allocations do not necessarily make peak memory large

Suppose an algorithm processes records one by one:

~~~text
for record in input:
    temp = allocateTemporary(record)
    process(temp)
    release(temp)
~~~

If only one temporary object is kept at a time and freed before the next iteration, concurrent live temporary memory can be \(O(1)\), even though total allocations are \(O(n)\).

If instead the program keeps every object in a list until the end:

~~~text
all = []

for record in input:
    temp = allocateTemporary(record)
    all.append(temp)
~~~

retained memory can grow to \(O(n)\).

Two programs can perform the same number of object creations, yet different lifetimes lead to different peak memory.

## 15. Evaluating memory by entry count and by bytes

Limiting a cache by entry count is easy to implement but poorly reflects variable sizes. A cache of 10,000 entries may hold very small values or a few huge values.

There are two types of limits:

- **Entry-count limit:** at most \(k\) keys.
- **Capacity limit:** total estimated bytes does not exceed budget \(B\).

If each entry has maximum size \(b_{\max}\), an entry-count limit \(k\) gives a payload bound of \(O(kb_{\max})\). If size is unbounded, knowing only entry count is insufficient to give a byte bound.

With a byte limit, when adding a new entry of size \(b\), the cache must account for key size, value size, and overhead. Some systems use estimated sizes because exact object size can be hard to measure.

Data structure slack must also be counted. For example, hash tables usually allocate more buckets than current entries to maintain load factor; dynamic arrays can keep capacity larger than length. Thus, used bytes can exceed total payload size.

## 16. Fragmentation and allocation cost

Repeatedly allocating and freeing blocks of different sizes can create memory fragmentation.

- **Internal fragmentation:** an allocated block is larger than the data actually needed, and the excess cannot be used for other objects.
- **External fragmentation:** total free memory is large enough but split into small pieces, making a large contiguous request hard to satisfy.

Allocators may use size classes, pools, slabs, or other strategies to reduce fragmentation and speed up allocation. These mechanisms may retain spare memory after objects have been freed.

### Pool and arena allocation

If many objects have nearly identical lifetimes, allocating from a pool or arena can reduce per-allocation overhead. When the entire group of objects is no longer needed, the whole region can be reclaimed at once.

For example, a compiler may create many syntax nodes while processing a file. If all nodes only need to live during one compilation phase, an arena for that phase can simplify management and reduce individual allocation costs.

In exchange, objects in an arena usually cannot be freed individually. An object that is no longer needed early still occupies space until the entire arena is reclaimed. Therefore, region-based allocation fits when object lifetimes are similar.

## 17. Caches and the time–space tradeoff

Caches typically reduce time by avoiding recomputation or slow data-source accesses. However, caches require memory and management operations.

Let:

- \(T_{\mathrm{compute}}\) be the time to compute a result on a cache miss.
- \(T_{\mathrm{lookup}}\) be the cache lookup time.
- \(p\) be the cache hit probability.

The expected time for a request can be described simply by:

\[
\mathbb E[T]
=
pT_{\mathrm{lookup}}
+(1-p)(T_{\mathrm{lookup}}+T_{\mathrm{compute}}).
\]

This expression assumes both hits and misses require a cache lookup, and misses must compute the result. It does not yet include costs of updating, eviction, synchronization, or writing data to storage.

If the cache is too small, the hit rate can be low and management overhead brings little benefit. If the cache is too large, memory is tied up, which can increase GC pressure, paging, or resource contention with other components.

### Not every result is worth caching

A result used only once, very small, or cheap to recompute may not be worth storing. Caching is more useful when:

- A key is likely to be accessed multiple times.
- Recomputation or source access cost is high.
- The result is small enough relative to the benefit gained.
- Data has clear expiration or invalidation rules.
- Appropriate capacity limits can be enforced.

Memoization in dynamic programming is usually beneficial because recurring states produce large amounts of duplicate computation. However, if every state is called only once and the lookup table has high overhead, storing may not save time.

## 18. Concurrency and shared caches

In multithreaded programs, multiple threads can access the same cache. Sharing avoids storing multiple copies, but the structure must be protected from inconsistent concurrent updates.

Some costs to consider:

- Locks or synchronization mechanisms.
- Temporary data copies when multiple requests compute the same key simultaneously.
- Memory for pending tasks or update queues.
- Thread-local copies of data.
- Data held by a slow task even though other tasks have finished.

If each thread has its own cache of size \(k\) and there are \(p\) threads, total cache capacity can reach \(O(pk)\). A shared cache can reduce duplicates but incurs synchronization cost and can become a point of contention.

A common situation is multiple requests encountering a cache miss for the same key simultaneously. If all recompute, temporary memory and CPU can spike. Single-flight or request-coalescing mechanisms can allow one task to compute the result while others wait for it. This reduces duplicate work but requires maintaining waiting state and handling errors or timeouts.

## 19. Memory analysis process for caches and objects

When evaluating an algorithm or component that stores results:

1. **Define measurement scope:** are we counting auxiliary memory, output, shared cache, or the entire process?
2. **List storage structures:** arrays, hash tables, lists, trees, queues, buffers, and temporary objects.
3. **Count maximum entries:** how many states or keys can be retained?
4. **Estimate entry size:** include keys, values, metadata, headers, and links.
5. **Determine lifetime:** does an entry live for one loop, one request, one session, or the entire process?
6. **Trace references:** which components hold the object after main work finishes?
7. **Identify reclamation mechanism:** manual deallocation, RAII, reference counting, GC, or region-based reclamation?
8. **Compute peak memory:** find when multiple structures are alive together and sum non-overlapping portions.
9. **Examine limits and eviction:** is the cache bounded by entries or bytes, and are expired entries cleaned up?
10. **Account for overhead:** allocators, metadata, fragmentation, spare capacity, and synchronization can raise actual usage.
11. **Compare time and space:** does the cache reduce computation enough to justify the retained memory?
12. **State assumptions:** value sizes, thread count, hit rate, access distribution, and release timing.

## 20. Comprehensive example: caching the result of an analysis

A service receives many requests to analyze the same data. Results are cached under a key consisting of the data ID and algorithm version.

Suppose:

- The cache holds at most \(k\) entries.
- Each result has average size \(b_v\).
- Keys and metadata have average size \(b_m\).
- The index structure requires an additional \(M_i(k)\) bytes.

Estimated capacity:

\[
M_{\mathrm{cache}}
=
O(k(b_v+b_m)+M_i(k)).
\]

When a new data version arrives, a new key is created. Without deleting or expiring old versions, the cache can hold many results that are no longer useful. The limit \(k\) or byte budget \(B\) caps growth, but a replacement policy is needed to decide which entries are evicted.

Suppose a cache-miss request creates a large buffer of size \(r\) while computing the result. If at most \(p\) requests are processed concurrently, temporary memory can reach \(O(pr)\). Therefore, peak memory is not just cache capacity:

\[
M_{\mathrm{peak}}
\approx
M_{\mathrm{cache}}+O(pr)+M_{\mathrm{runtime}}.
\]

After the request completes, the temporary buffer can be freed or become eligible for GC. If a result object keeps a reference to the original buffer, the buffer can remain alive even if only part of the result is used. The actual reference graph must be examined to determine which regions are reclaimed.

This example shows that bounding cache entry count is not enough to guarantee the whole process stays within budget. Results, metadata, in-flight tasks, temporary data, and the timing of reference removal must all be accounted for.

## 21. Common mistakes

- **Counting total allocations as peak memory.** Peak memory depends on the amount of concurrently live data.
- **Counting only payload.** Keys, headers, metadata, links, and spare capacity also take space.
- **Assuming an entry-bounded cache has an accurate byte bound.** Values can vary widely in size.
- **Assuming TTL-expired entries are already freed.** Logical expiration and physical reclamation can occur at different times.
- **Confusing an unneeded object with an unreachable object.** Leftover references can keep an object alive.
- **Assuming GC reclaims immediately when the last reference disappears.** Collection timing depends on the runtime.
- **Ignoring reference cycles.** Pure reference counting may fail to reclaim cycles.
- **Ignoring the recursion stack.** Memoization may use \(O(q)\) for the table plus \(O(h)\) for the stack.
- **Double-counting shared memory.** Multiple variables can reference the same object; do not add the object's size multiple times.
- **Ignoring indirectly retained objects.** Closures, listeners, views, and queues can keep large buffers alive.
- **Assuming a larger cache is always better.** A cache can cause memory pressure, GC pressure, and starve other components of resources.
- **Failing to analyze concurrency.** Multiple requests creating buffers or thread-local caches can make peak memory grow with task count.

## 22. Self-check

### Question 1

A memoization table stores \(q\) states. Each entry has constant average size. How much memory does the table require?

**Answer:** \(O(q)\). If each entry has variable size, the key, value, and metadata sizes of each entry must be summed instead of counting only states.

### Question 2

A recursive algorithm has maximum depth \(h\) and a memo table of \(q\) states. What components make up auxiliary memory?

**Answer:** The memo table uses \(O(q)\) when each entry has constant size; the call stack uses \(O(h)\). The total is \(O(q+h)\), excluding output or runtime overhead.

### Question 3

Does a cache limited to 1,000 entries guarantee not exceeding a fixed byte budget?

**Answer:** No, if entry value sizes are unbounded. To bound bytes, entry sizes must be measured or estimated and a capacity budget enforced.

### Question 4

In tracing GC, will an object that is no longer needed but still referenced by a global variable be reclaimed?

**Answer:** No. It is still reachable from a root and is therefore considered live. The reference must be removed or the lifetime of the holding structure bounded.

### Question 5

A program allocates and frees a constant-size buffer in every iteration of an \(n\)-iteration loop. Is peak temporary memory necessarily \(O(n)\)?

**Answer:** No. If each buffer is freed before the next one is created and no copies or references are retained, concurrent live temporary memory can be \(O(1)\), even though total allocations are \(O(n)\).

## Conclusion

Caches and memoization reduce repeated work by retaining data or computed results, but capacity grows with entry count, value sizes, and metadata. To evaluate accurately, track each object's lifetime, identify which references retain it, and understand the reclamation mechanism in use. Peak memory depends on regions alive simultaneously, including caches, temporary data, stack, output, and runtime overhead. Capacity limits, replacement policies, ownership rules, and release timing help control memory usage; caching decisions must balance time-saving benefits against storage and management costs.
