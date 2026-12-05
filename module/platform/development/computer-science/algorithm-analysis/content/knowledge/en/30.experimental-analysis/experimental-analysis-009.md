# Counting comparisons, allocations, or data accesses

Asymptotic complexity describes how an algorithm's cost grows as input size increases. To test that model empirically, we must observe concrete events occurring while the program runs. Three commonly useful event types are comparisons, memory allocations, and data accesses.

Counting these events helps answer different questions. Comparison count indicates how many order or condition checks the algorithm performs. Allocation count and requested bytes indicate how the algorithm uses dynamic memory. Read, write, or element-access counts indicate how the algorithm moves and uses data.

Counters are meaningful only when counting rules are clearly defined. A comparator call may count as one three-way comparison, whereas two separate relational expressions may count as two comparisons. An allocator call does not equal a cache miss. An element read in source code does not necessarily generate a DRAM access, because CPUs have caches, prefetchers, and instruction optimizations.

This lesson builds an event-counting model, guides placing counters in code, analyzes searching and sorting examples, distinguishes allocation counts from peak memory, and establishes a repeatable measurement workflow. The goal is using empirical figures to test hypotheses about time and memory while understanding why different counters can lead to different conclusions.

## 1. Learning objectives

After this lesson, you can:

- Explain the role of event counters in algorithm analysis.
- Precisely define a comparison and choose a consistent counting rule.
- Count comparator calls in binary search and insertion sort.
- Distinguish allocation count, requested bytes, deallocation count, and peak memory.
- Analyze allocation cost when a dynamic array grows capacity.
- Distinguish logical accesses in the program from hardware memory accesses.
- Count reads, writes, and element accesses using wrappers or counters.
- Avoid double-counting or missing events when adding instrumentation.
- Compare counter values across input sizes and distributions.
- Normalize counts by n or by business operations.
- Recognize effects of instrumentation, compiler optimizations, and parallelism.
- Design repeatable experiments and report results with sufficient context.

## 2. Why count events?

### 2.1. From cost models to data

An analytical model can express running time in the form:

\[
T(n)=aC(n)+bA(n)+cR(n)+dW(n)+T_0,
\]

where:

- \(C(n)\): number of comparisons.
- \(A(n)\): number of allocations.
- \(R(n)\): number of data reads.
- \(W(n)\): number of data writes.
- a, b, c, d: corresponding average costs in a specific environment.
- \(T_0\): fixed costs such as initialization and function calls.

This is an approximate model. Actual cost can depend on caches, branching, data size, allocator, parallelism, and system state. Even so, event counting helps isolate part of the causes from total time.

For instance, two algorithms may have close times on small data yet their comparison counts grow by different laws. As n increases, the difference can become clearer. Conversely, two algorithms with similar comparison counts can still differ in time because one accesses sequentially while the other jumps randomly through memory.

### 2.2. Which questions do counters answer?

| Counter | Primary question | What cannot be inferred directly |
|---|---|---|
| Comparisons | How many relation or order evaluations? | Time per comparison |
| Allocations | How many dynamic allocation requests? | Peak memory or cache misses |
| Allocated bytes | What is the total requested capacity? | Physical memory actually retained |
| Reads | How many elements or fields does the program read? | Number of DRAM reads |
| Writes | How many elements or fields does the program write? | Number of main-memory writes |
| Cache misses | How many accesses miss in a cache tier? | Program logical accesses without proper mapping |

These columns should not be collapsed into one number if they describe different cost sources.

### 2.3. Static counting and dynamic counting

**Static counting** examines code structure or how many times a statement can execute under a model. It is useful when deriving theoretical formulas.

**Dynamic counting** increments counters when events actually occur during a run. Results depend on input data, control branches, and program state.

For example, a linear search loop can read at most n elements. On data where the target is at the start of the array, reads may be just 1; on data without the target, reads equal n.

## 3. Defining a comparison

### 3.1. Comparison as a logical event

A comparison is one time the algorithm asks to evaluate a relation between two values or between a value and a condition. In sorting analysis, we usually count calls to a comparator determining the order of two keys.

For example:

~~~text
if a < b:
    ...
~~~

can be counted as one comparison.

Yet the snippet:

~~~text
if a < b:
    ...
else if a == b:
    ...
~~~

can perform two comparisons along the path entering the second branch. Counting rules must accurately reflect actual evaluations.

### 3.2. Three-way comparator

A comparator can return:

- Negative value if a precedes b.
- 0 if a is equivalent to b in order.
- Positive value if a follows b.

Each call to the comparator counts as one comparison event, even though the internal implementation may inspect multiple fields.

This counting method is useful when comparing sorting algorithms because every algorithm invokes the same comparator interface.

However, if the comparator handles strings, large objects, or multi-field keys, the cost of a single call can vary widely. One can additionally count characters, fields, or primitive comparisons inside the comparator.

### 3.3. Do not mistakenly count assignments as comparisons

The following operations have distinct meanings:

- Comparing two keys.
- Checking a loop condition.
- Assigning a value.
- Incrementing an index.
- Reading an element.
- Writing an element.

A model may count all of them, yet must place them in separate counters. If the goal is counting key comparisons, do not add index assignments into the same counter.

### 3.4. Loop conditions

A condition like i less than n is also a comparison in the sense that the execution machine evaluates a relation. Yet in sorting algorithm analysis, people usually distinguish:

- Key comparisons: determining order of two elements.
- Control comparisons: checking indexes or termination conditions.

Report them separately if both are meaningful. Never change rules between algorithms being compared.

## 4. Counting comparisons in searching algorithms

### 4.1. Linear search

Linear search inspects elements one by one:

~~~text
LinearSearch(A, x):
    for i = 0 .. n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

If the element is at the first position, there is only one key comparison. If at the last position, n comparisons. If absent, also n comparisons.

With uniformly distributed positions and assuming the target is guaranteed present, the average comparison count is:

\[
\frac{1+2+\cdots+n}{n}
=
\frac{n+1}{2}.
\]

If the probability of not finding the target is also substantial, include the not-found case in the average model.

### 4.2. Binary search

Binary search requires a sorted array. Each step picks the middle element and discards the half that cannot contain the key.

If using one three-way comparator for each middle element, each loop iteration generates one comparator call.

By halving the search interval, worst-case comparisons are bounded by:

\[
C_{\max}(n)\le\lceil\log_2(n+1)\rceil.
\]

If implemented with two separate checks like less-than then equal-to, primitive comparisons can exceed loop iterations. When reporting, state clearly whether counting comparators or relational operators.

### 4.3. Comparing the two methods

| Size n | Linear, worst case | Binary, comparator bound |
|---:|---:|---:|
| 8 | 8 | 4 |
| 64 | 64 | 7 |
| 1,024 | 1,024 | 11 |
| 1,048,576 | 1,048,576 | 21 |

The table illustrates event counts under the three-way comparator model. Binary search also requires sorted data, and the cost of creating that order can be significant. Do not compare only the search operation if the application must sort data before every query.

## 5. Counting comparisons in insertion sort

### 5.1. Pseudocode

~~~text
InsertionSort(A):
    for i = 1 .. n - 1:
        key = A[i]
        j = i - 1

        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = key
~~~

We count separately the comparator evaluations between A[j] and key. The condition j non-negative is a control comparison and is tracked separately if needed.

### 5.2. Best case

If the array is already ascending, each outer iteration compares keys only once and stops.

For n elements:

\[
C_{\mathrm{best}}(n)=n-1.
\]

Hence key comparison count is \(\Theta(n)\).

### 5.3. Worst case

If the array is descending, at the i-th outer iteration the key must be compared with i preceding elements.

Total key comparisons:

\[
C_{\mathrm{worst}}(n)
=
1+2+\cdots+(n-1)
=
\frac{n(n-1)}{2}.
\]

Therefore:

\[
C_{\mathrm{worst}}(n)=\Theta(n^2).
\]

### 5.4. Average case

If the input order is a random permutation with distinct keys, the number of shifts relates to the inversion count. Expected inversions:

\[
\mathbb{E}[I]=\frac{n(n-1)}{4}.
\]

Key comparison count also grows as \(\Theta(n^2)\), though the exact formula depends on boundary checks and counting conventions.

### 5.5. Why specify the data?

If run only on sorted arrays, we observe near n comparisons and might mistakenly conclude the algorithm is always linear. For a complete evaluation, test distributions such as:

- Ascending.
- Descending.
- Random permutation.
- Many duplicate keys.
- Nearly ascending with some displaced elements.

Input characteristics are part of the empirical result.

## 6. Counting memory allocations

### 6.1. Quantities to keep distinct

When discussing allocations, distinguish at least four quantities:

1. **Allocation request count:** how many times the program calls the allocator.
2. **Total requested bytes:** sum of capacities of allocation requests over the entire run.
3. **Deallocation count:** how many times the program returns memory to the allocator.
4. **Peak live memory:** capacity of allocated-but-unfreed memory at peak usage.

For example, a program allocating and freeing a 1 MB region one thousand times may have total requested bytes around 1 GB, yet peak memory need not exceed 1 MB plus overhead.

Conversely, a program allocating one large region and holding it until the end may have lower total requested bytes yet higher peak memory.

### 6.2. Dynamic allocation

Operations typically needing observation:

- malloc, calloc, realloc in C.
- new in C++.
- Buffer allocations when a vector grows capacity.
- Creating strings, linked list nodes, or objects.
- Allocating buffers for I/O operations.
- Allocations inside libraries or the runtime.

A single object-creation call does not necessarily trigger exactly one heap allocation. An object may own other memory regions, or the allocator may serve from pre-held space. Accurate counting requires choosing the observation layer: API calls in code, actual allocator events, or OS memory requests.

### 6.3. Dynamic array resizing

Suppose a dynamic array starts with capacity 1 and doubles whenever full.

When appending n elements, capacities may sequentially be:

\[
1,2,4,8,\ldots,2^k
\]

with \(2^{k-1}<n\le2^k\).

Number of new capacity allocations is:

\[
O(\log n).
\]

If each resize allocates a new region and copies old data, total copied elements are:

\[
1+2+4+\cdots+2^{k-1}<2^k<2n.
\]

Thus total copy work from resizing is \(O(n)\), and insertion cost can be amortized to \(O(1)\) per call.

### 6.4. Allocation count is not byte count

With a doubling policy, allocation count is \(O(\log n)\), while total requested capacity across new regions can be:

\[
1+2+4+\cdots+2^k=O(n).
\]

Both counts and bytes must be reported. Two programs can both perform 5 allocations while one requests regions of a few dozen bytes and the other requests multiple gigabytes.

### 6.5. Peak memory and total bytes

If each expansion allocates a new region before freeing the old region, both regions can coexist during transition. Hence peak memory can exceed final capacity.

With realloc, the region might grow in place or have to move; behavior depends on the allocator and heap state. A counter of requested bytes does not by itself tell how much physical RAM is used.

## 7. Counting data accesses

### 7.1. Logical access

A logical access is one time the program reads or writes an element, field, or data location under the defined model.

One can separate:

- \(R(n)\): number of reads.
- \(W(n)\): number of writes.
- \(A_x(n)\): combined access count, if \(A_x=R+W\) is clearly defined.

Example:

~~~text
x = A[i]       // một lần đọc phần tử
A[i] = x + 1   // một lần ghi phần tử
~~~

In practice, compilers can keep values in registers, coalesce, or eliminate reads/writes. Source-code counters measure instrumented logical events, not necessarily actual CPU load/store instructions.

### 7.2. Reads and writes differ

Reading data usually does not alter program state; writing data can incur different costs due to:

- Dirtying cache lines.
- Write allocate.
- Cross-core synchronization.
- Flushing to memory or storage devices.
- Updating auxiliary data structures.

Therefore, do not lump reads and writes together if the algorithm performs many updates.

### 7.3. Sequential vs. random access

Two algorithms with the same logical read count can differ in time if access patterns differ.

**Sequential:** reading A[0], A[1], A[2], ... usually exploits cache lines and prefetching.

**Random:** jumping to non-contiguous locations can trigger more cache misses and TLB misses.

**Pointer-based:** traversing linked lists must follow pointers to the next node, causing pointer chasing that is hard to prefetch.

Thus, record access pattern characteristics as well, not just read counts.

### 7.4. Logical access vs. hardware access

One read of A[i] may be:

- Served from a register if the compiler keeps the value.
- Served from L1 cache.
- Served from L2 or L3 cache.
- Fetched from DRAM.

One cache line can hold multiple elements, so one line fetch serves many subsequent logical reads.

Conversely, one logical read can lead to multiple hardware operations depending on architecture and cache state.

To measure cache misses, use hardware counters or suitable profiler tools. Exact cache misses cannot be deduced solely from array access counts in code.

## 8. Placing counters in a program

### 8.1. Counter structure

A basic structure might include:

~~~text
Counters:
    key_comparisons = 0
    control_comparisons = 0
    allocation_calls = 0
    allocated_bytes = 0
    deallocation_calls = 0
    logical_reads = 0
    logical_writes = 0
~~~

Counters are reset before each run. If per-phase statistics are needed, save snapshots before and after each phase.

### 8.2. Counting comparators

~~~text
compare(a, b):
    counters.key_comparisons += 1
    if a < b:
        return LESS
    if a > b:
        return GREATER
    return EQUAL
~~~

Each time the algorithm calls compare, it counts exactly once under the three-way comparator convention.

If primitive comparisons inside need counting, add separate counters for less-than and greater-than checks. Do not sum both comparator calls and internal comparisons into one total, as that double-counts.

### 8.3. Counting allocations

~~~text
allocate(bytes):
    pointer = allocator(bytes)
    if pointer is valid:
        counters.allocation_calls += 1
        counters.allocated_bytes += bytes
    return pointer

deallocate(pointer):
    if pointer is valid:
        counters.deallocation_calls += 1
    allocator_release(pointer)
~~~

In real programs, wrappers must properly handle failed allocations, null/zero-size regions, and APIs with differing semantics. If the allocator may allocate more than requested, distinguish requested bytes from bytes actually held by the allocator.

### 8.4. Counting logical reads and writes

~~~text
read_item(A, i):
    counters.logical_reads += 1
    return A[i]

write_item(A, i, value):
    counters.logical_writes += 1
    A[i] = value
~~~

This measures locations accessed through the wrapper. If part of the code reads the array directly bypassing the wrapper, counters will miss it.

For complex data structures, instrument get, set, find, insert methods or a lower access layer. Pick one layer and stay consistent.

### 8.5. Combined pseudocode

~~~text
run_experiment(input):
    reset_all_counters()

    result = algorithm(input)

    report:
        result
        key_comparisons
        control_comparisons
        allocation_calls
        allocated_bytes
        deallocation_calls
        logical_reads
        logical_writes
~~~

Do not print logs inside hot loops. Keep counters in memory and output results only after the algorithm finishes.

## 9. Combined example: linear search and binary search

### 9.1. Linear search

Each iteration reads one element and compares it with the key.

If found at position i, both read count and key comparison count equal \(i+1\) under 0-based indexing.

If not found:

\[
R(n)=C(n)=n.
\]

### 9.2. Binary search

Each iteration reads the middle element and calls the comparator. Maximum loop count is \(O(\log n)\), so both middle-element reads and comparator calls are \(O(\log n)\).

However, reads are non-contiguous. Therefore cache misses and actual running time do not necessarily scale directly with logical read counts.

### 9.3. Data preparation cost

If initial data is unsorted:

- Linear search can be used directly.
- Binary search requires a prior sorting step or a pre-built index.

If there are q queries on the same array, sorting cost can be amortized across q queries. Measure both construction cost and query cost for a fair comparison.

### 9.4. Illustrative table

| n | Linear, not found | Binary, iteration bound |
|---:|---:|---:|
| 16 | 16 | 5 |
| 256 | 256 | 9 |
| 4,096 | 4,096 | 13 |
| 65,536 | 65,536 | 17 |

Binary iteration counts illustrate the \(\lceil\log_2(n+1)\rceil\) bound for one three-way comparator per iteration. If source code uses multiple relational operators, primitive comparison counts will differ.

## 10. Combined example: sorting and allocation

### 10.1. In-place insertion sort

Insertion sort usually does not need to allocate an auxiliary array of size n. It uses one temporary variable for the key and shifts elements within the array.

Under a heap allocation model, auxiliary allocation count can be 0. Yet the algorithm still performs many reads, writes, and comparisons.

On descending inputs, key comparison count is:

\[
\frac{n(n-1)}{2}.
\]

Element shifts also grow as \(\Theta(n^2)\).

### 10.2. Merge sort

Merge sort typically needs an auxiliary buffer to merge two halves. Buffer management affects allocation counts:

- Allocate one n-element buffer and reuse it: usually only one main allocation is needed.
- Allocate a new buffer at every merge: allocation requests can grow with nodes in the recursion tree, typically \(O(n)\) in a simple implementation.
- Allocate per branch and hold memory until recursion finishes can make peak memory differ from total requested bytes.

The same algorithm can have different allocation counts depending on implementation design. Hence, allocation count is a property of the specific program and allocator, not just the algorithmic idea.

### 10.3. Reads and writes in the merge step

When merging two sorted sequences, the algorithm reads the first unprocessed element of each sequence, compares them, and writes the smaller element to the output buffer.

For a merge of m total elements, writes to the output buffer equal m. Read counts depend on implementation and how element re-reads are counted; maximum comparisons usually do not exceed m−1 when both sequences still have elements and each comparison picks one of the two.

If merging into an auxiliary buffer and copying back to the original array, writes can nearly double the number of merged elements. Using another implementation changes the numbers.

## 11. Measuring memory properly

### 11.1. Total requested bytes

Total requested bytes:

\[
B_{\mathrm{total}}
=
\sum_{j=1}^{m}b_j
\]

where \(b_j\) is the requested size of the j-th allocation.

This measures cumulative allocation traffic. It does not measure bytes held simultaneously.

### 11.2. Live memory

If allocation j has size \(b_j\), allocation time \(t_j^a\), and deallocation time \(t_j^f\), live memory at time t is:

\[
B_{\mathrm{live}}(t)
=
\sum_j b_j
\mathbf{1}[t_j^a\le t<t_j^f].
\]

Peak memory is:

\[
B_{\mathrm{peak}}=\max_t B_{\mathrm{live}}(t).
\]

In practice, the allocator may retain freed blocks for reuse. Hence program live memory and heap memory held by the process from the OS can also differ.

### 11.3. Peak memory is not only the heap

If the goal is measuring total process memory, consider:

- Thread stacks.
- Heap.
- Library buffers.
- Memory-mapped files.
- Shared memory.
- Runtime or virtual machine memory.
- GPU memory if the algorithm uses accelerators.

A wrapper counter around malloc cannot represent total process memory.

### 11.4. Distinguishing allocation count from allocation cost

A small allocation can be very fast if the allocator grabs a block from an existing pool. A large allocation may need to request more memory pages from the OS.

Beyond counts, measure requested bytes, time spent in the allocator, and peak memory if those quantities matter to the application.

## 12. Designing experiments so counts are comparable

### 12.1. Define hypotheses

Examples:

- Insertion sort comparison count grows quadratically on descending data.
- Binary search comparator calls grow as log n.
- A doubling dynamic array reallocates only \(O(\log n)\) times.
- A sequential-scan algorithm has more logical reads yet fewer cache misses than a random-access algorithm with the same read count.

Each hypothesis should tie to a corresponding counter.

### 12.2. Fix inputs

Specify:

- Size n.
- Data distribution.
- Random generation seed.
- Duplicate key ratio.
- Sorted or unsorted state.
- Cache state or data initialization method.
- Number of queries or business operations.

Use the same dataset when comparing two algorithms, unless the experiment intentionally studies different distributions.

### 12.3. Choose instrumentation method

Define clearly which events are counted and at which layer.

Examples:

- Comparators counted at every comparison function call.
- Allocations counted at every successful allocator request.
- Logical accesses counted at every wrapper element read or write.
- Cache misses taken separately from hardware counters.

Do not change rules between versions.

### 12.4. Separate counting runs and timing runs

Instrumentation can slow down the program by:

- Incrementing counter variables.
- Calling wrappers.
- Adding conditional branches.
- Causing contention across threads.
- Altering inlining or optimization opportunities.

A good practice is having two modes:

1. Event-counting mode to gather logical metrics.
2. Timing mode without counters interfering on the hot path.

Both modes must use the same algorithm and workload. If instrumentation significantly alters behavior or optimizations, state the limitation clearly.

### 12.5. Repeat

Perform multiple runs to reduce system noise impact. Report:

- Repetition count.
- Median or mean.
- Dispersion, such as interquartile range or standard deviation.
- Minimum and maximum if useful.
- Excluded runs and reasons.

Logical counters may remain identical across runs if input and execution path are identical. Running time usually fluctuates more.

### 12.6. Record the environment

An experimental report should state:

- CPU and core count.
- RAM.
- Operating system.
- Compiler or runtime.
- Optimization level.
- Library versions.
- Allocator configuration if applicable.
- Single-threaded or multithreaded mode.
- Profiler tool or hardware counters.

Missing environment information can make results difficult to reproduce.

## 13. Analyzing trends from counters

### 13.1. Comparing counts when doubling n

If a metric has the form \(C(n)=an\), doubling n yields an expected ratio:

\[
\frac{C(2n)}{C(n)}\approx 2.
\]

If \(C(n)=an^2\), the expected ratio is near 4.

If \(C(n)=an\log n\), the ratio is near:

\[
\frac{C(2n)}{C(n)}
=
2\frac{\log(2n)}{\log n}.
\]

At large n, this ratio approaches 2 from slightly above 2.

Empirical ratios can deviate due to lower-order terms, branch thresholds, data, and instrumentation method.

### 13.2. Normalizing by size

Useful metrics:

\[
\frac{C(n)}{n},
\qquad
\frac{C(n)}{n\log_2 n},
\qquad
\frac{A(n)}{n},
\qquad
\frac{R(n)+W(n)}{n}.
\]

If \(C(n)=\Theta(n)\), the ratio \(C(n)/n\) may approach a constant. If \(C(n)=\Theta(n\log n)\), normalizing by \(n\log n\) helps compare across data sizes.

Do not pick the denominator after viewing results merely to create a flat curve. Determine the model to test beforehand.

### 13.3. Model fitting

Candidate models can be compared:

- \(a n+b\).
- \(a n\log n+b\).
- \(a n^2+bn+c\).

Use multiple input sizes and inspect residuals. A model fitting well over an interval of n does not prove it is the true asymptotic order. Empirical results provide supporting evidence, not a replacement for proofs.

### 13.4. Reading counters together

For example, if an algorithm has:

- Low comparison count.
- High read count.
- Low allocation count.

it may be trading comparison cost for data accesses.

If an algorithm has high total allocated bytes yet low peak memory, it may be allocating and freeing many regions in phases.

A single counter in isolation rarely explains time or memory fully.

## 14. Instrumentation in parallel programs

### 14.1. Shared counters

If multiple threads increment the same counter variable, updates may require atomics or locks. This creates contention and alters running time.

### 14.2. Thread-local counters

An alternative is each thread keeping its own counter:

~~~text
thread_local Counters local

worker():
    thực hiện công việc và cập nhật local

sau khi các luồng kết thúc:
    cộng các bộ đếm local
~~~

This reduces contention on hot paths. Properly handle newly spawned threads, exiting threads, and work migrated across threads.

### 14.3. Event totals and wall-clock time

In parallel programs:

- Total comparison count is the sum across threads.
- Actual running time is elapsed wall time of the entire program.
- Total CPU time across threads can exceed elapsed time.
- Atomic counters can increase synchronization overhead.

Do not use total event count to infer speedup directly. Measure time and describe counters separately.

### 14.4. Counting duplicated events from retried work

If a parallel algorithm retries work after conflicts or uses speculative execution, some computations may be performed whose results are discarded. Decide whether to count all executed events or only events contributing to the final result.

Both can be useful, yet must be clearly named.

## 15. Errors and limitations of counting

### 15.1. Counters can alter the program

Adding a counter increment to every read can make code:

- Harder to vectorize.
- No longer inlined.
- Perform extra memory accesses for the counter itself.
- Create thread contention.
- Alter CPU scheduling.

Therefore, counts should be treated as data from an instrumented version, while primary timings should be measured on a build matching deployment targets.

### 15.2. Compiler optimizations

A read in source code may be eliminated if it does not affect results. A value may be kept in a register. A comparison may be fused with machine branch instructions.

If the goal is logical event counts, place instrumentation at the appropriate source layer. If the goal is machine instruction counts, use machine-code analysis tools or hardware counters.

### 15.3. Allocators may coalesce or reuse

A program may call the allocator many times while the allocator reuses existing blocks. Conversely, the runtime may allocate extra internal memory invisible to application-level wrappers.

State clearly whether counters measure API calls, allocator events, or OS memory requests.

### 15.4. Do not infer cache misses from read counts

High logical read counts do not necessarily mean high cache misses. If reads concentrate in a small region, data may remain in cache.

Low logical read counts also do not guarantee few cache misses if every access jumps to a new memory region.

### 15.5. Counters do not replace correctness testing

An algorithm with fewer comparisons or allocations can still return wrong results. Before interpreting performance, confirm the compared versions solve the same problem and answer correctly on test data.

## 16. Complete practical workflow

The following workflow can be used when evaluating an algorithm:

**Step 1: Define problem and inputs.**

Specify n, distribution, constraints, and required output.

**Step 2: Choose event model.**

Define what constitutes one comparison, one allocation, one requested byte, one read, and one write.

**Step 3: Place instrumentation.**

Use wrappers or counters at a consistent layer. Avoid double-counting across layers.

**Step 4: Validate counters.**

Use small hand-calculable inputs to confirm counters increment accurately.

**Step 5: Generate workloads.**

Generate multiple sizes n and multiple meaningful input distributions.

**Step 6: Collect data.**

Save counters, times, memory, and environment configuration.

**Step 7: Repeat and summarize.**

Use multiple runs, report medians or appropriate statistics, and save seeds.

**Step 8: Compare models.**

Check whether counts align with \(O(n)\), \(O(n\log n)\), \(O(n^2)\), or the predicted model.

**Step 9: Explain discrepancies.**

If comparison counts match yet times differ, check memory accesses, allocations, cache, branching, and parallelism.

**Step 10: Report limitations.**

State clearly the instrumentation layer, counter overhead, environment, and unobserved events.

## 17. Example results report

Suppose two implementations both sort n elements. The table below illustrates report formatting, not measurements from a specific machine:

| Metric | Implementation A | Implementation B |
|---|---:|---:|
| Key comparisons | 120,000 | 95,000 |
| Allocations | 1 | 18 |
| Total requested bytes | 800,000 | 1,600,000 |
| Logical reads | 450,000 | 620,000 |
| Logical writes | 300,000 | 410,000 |
| Measured peak memory | 1.2 MB | 1.8 MB |

Limited observations can be drawn:

- B uses fewer comparisons.
- B requests allocations more times.
- B has more logical reads and writes.
- A has lower peak memory in this measurement.

One cannot yet conclude A is faster from the table alone. Measure running time on the same workload, same environment, repeat multiple times, and check per-event costs. If B uses sequential access while A uses random access, time may not follow the order of read counts.

## 18. Common mistakes

- **Not defining a comparison.** Counts between two programs are no longer comparable.
- **Merging key comparisons and control comparisons.** The two events play different roles.
- **Counting comparators plus internal comparisons.** Can lead to double-counting.
- **Counting only allocation counts.** Ignores requested bytes and peak memory.
- **Treating total allocated bytes as peak memory.** Both metrics measure different facets.
- **Treating one logical read as one cache miss.** Cache lines and CPU optimizations separate the two.
- **Incomplete instrumentation.** Direct accesses bypassing wrappers can be missed.
- **Printing logs inside hot loops.** Log I/O can overwhelm algorithm cost.
- **Using atomic counters on every parallel operation.** Counters can create heavy contention.
- **Running only one input size.** Insufficient to identify growth trends.
- **Using only favorable data.** Results may hide worst cases or other distributions.
- **Measuring time on instrumented builds without cross-checking.** Counters can alter machine code and scheduling.
- **Comparing two algorithms solving different problems.** Same semantics and same input conditions are required.
- **Treating counts as proof of correctness.** Counters measure behavior, not output validity.
- **Concluding asymptotic order from a few points.** Proofs or theoretical reasoning must be combined.

## 19. Self-check exercises

### Exercise 1: Linear search

An array has 40 elements and the key is absent. How many key comparisons does linear search perform?

**Solution.** Each element is checked once, so there are 40 key comparisons.

### Exercise 2: Binary search

With n = 1,023, what is the comparator bound per \(\lceil\log_2(n+1)\rceil\)?

**Solution.**

\[
\lceil\log_2(1024)\rceil=10.
\]

The bound is 10 comparator calls under the stated model.

### Exercise 3: Insertion sort

With n = 6 and a descending input, how many key comparisons occur in insertion sort?

**Solution.**

\[
\frac{6\cdot 5}{2}=15.
\]

### Exercise 4: Best case

With n = 20 and an ascending input, how many key comparisons does insertion sort perform under the lesson's pseudocode?

**Solution.**

\[
n-1=19.
\]

### Exercise 5: Dynamic array allocation

An array starts at capacity 1 and doubles. To hold 100 elements, what is the minimum final capacity under this policy?

**Solution.** The capacity sequence is 1, 2, 4, 8, 16, 32, 64, 128. Final capacity is 128.

### Exercise 6: Allocation count

Under the same doubling policy from capacity 1 to 128, how many capacity allocations occur if counting the initial allocation?

**Solution.** There are 8 capacities: 1, 2, 4, 8, 16, 32, 64, 128, so 8 allocations if each capacity corresponds to a new request.

### Exercise 7: Total bytes

A program allocates regions of 100, 200, and 400 bytes and frees each before allocating the next. What are total requested bytes?

**Solution.**

\[
100+200+400=700\text{ bytes}.
\]

Peak memory used by these regions is only 400 bytes if no other regions are live.

### Exercise 8: Reads and writes

A code snippet reads A[i], adds 1, and writes back to A[i]. When counting logical accesses via dedicated wrappers, how many reads and writes occur?

**Solution.** One read and one write, assuming the read value is stored in a temporary variable and A[i] is not re-read.

### Exercise 9: Cache

Two algorithms both perform 1,000 logical reads. Can we conclude they incur the same number of cache misses?

**Solution.** No. Access patterns, cache lines, locality, prefetching, and cache state may differ.

### Exercise 10: Doubling size

A counter increases from 10,000 to 20,100 when n doubles. Which model is this trend closer to: linear or quadratic?

**Solution.** Ratio \(20,100/10,000=2.01\), near 2, thus more consistent with a linear trend over that measured interval. This is not yet proof of asymptotic order.

### Exercise 11: Parallel instrumentation

Why can incrementing a shared atomic counter on every data access distort running time?

**Solution.** Multiple threads must synchronize on the same memory location. Contention and atomic operations increase overhead, alter scheduling, and can mask algorithm performance.

## 20. Conclusion

Counting comparisons, allocations, and data accesses turns algorithm analysis models into observable quantities. Comparisons reflect relation evaluations; allocation counters reflect dynamic memory demands; read and write counts reflect logical program access behavior.

For figures to be meaningful, measurement layers and counting rules must be clearly defined. Allocation count differs from total bytes and peak memory. Logical accesses differ from cache misses and DRAM accesses. Three-way comparators differ from internal relational operators. Instrumentation can also alter running time, especially in parallel programs.

A good experiment combines counters with time, memory, multiple sizes, and multiple input distributions. Validate counters on small hand-calculable cases, repeat measurements, record environment configs, and compare trends with theoretical models. When figures diverge, use them to ask questions about data structures, locality, allocation, and optimization rather than jumping to conclusions from a single number.
