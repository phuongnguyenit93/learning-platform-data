# Peak live memory versus total bytes allocated

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions as input scale grows.

This lesson belongs to the chapter **Space and Allocation**. When analyzing memory, there are two distinct questions: at a single point in time, how much memory must the algorithm hold simultaneously; and across the entire run, how many total bytes did the algorithm request to allocate, including temporary regions that were later freed?

The first quantity is **peak live space**. The second quantity is **cumulative allocated volume**. They can grow at different asymptotic orders. A program may need only \(O(n)\) simultaneous memory yet request a total allocation of \(\Theta(n^2)\) bytes over the course of execution.

Distinguishing the two quantities helps us choose the right model for RAM limits, design data structures, evaluate allocators and garbage collectors, and measure real-world performance.

## 1. Memory at one point in time vs. memory over the whole lifetime

Suppose an algorithm runs from start to finish. During execution, it may create many memory regions:

- Arrays or objects holding input data.
- Auxiliary structures such as stacks, queues, hash tables, or trees.
- Temporary buffers for transforming data.
- Results retained to be returned.
- Function call frames on the execution stack.
- Internal memory used by libraries or the allocator.

A memory region can be created, used, and then freed before the next region is created. Therefore, the total size of all memory regions ever allocated does not necessarily equal the amount of memory needed at the same time.

### 1.1. Peak live space

At time t, let \(L(t)\) be the total size of live memory regions under the chosen memory model. Peak live space is:

\[
S_{\mathrm{peak}}(n)=\max_t L(t)
\]

where n is the input size. This is the quantity commonly used when analyzing an algorithm's space: it measures the amount of memory that must exist simultaneously at the most memory-intensive moment.

If an algorithm needs an auxiliary array of n elements and some scalar variables, peak auxiliary space is usually \(O(n)\). If an algorithm processes each element using a fixed B-byte buffer and reuses that buffer, that auxiliary memory portion can be \(O(B)\), regardless of how many records need to be processed.

### 1.2. Cumulative allocated volume

Suppose a program performs m allocation requests. The j-th request asks for a region of size \(a_j\) bytes. Cumulative allocated volume is:

\[
A_{\mathrm{total}}=\sum_{j=1}^{m}a_j
\]

This quantity sums the sizes of every allocation request throughout the run, even when a region has been freed before the next request.

We can also count the number of allocations:

\[
N_{\mathrm{alloc}}=m
\]

These two measures differ. A program might allocate very many small objects, or a few very large regions. Both the number of calls to the allocator and the total bytes can affect performance.

### 1.3. Two quantities answer two questions

| Quantity | What does it measure? | Practical question |
|---|---|---|
| \(S_{\mathrm{peak}}(n)\) | Largest simultaneously live memory | Does it exceed RAM or heap limits at any point in time? |
| \(A_{\mathrm{total}}(n)\) | Total bytes requested for allocation over the whole run | How much data does the program create and discard during execution? |
| \(N_{\mathrm{alloc}}(n)\) | Total number of allocation requests | Are there too many allocator calls or small object creations? |
| Peak RSS | Volume of process memory pages resident in RAM | How many RAM pages does the operating system actually have to keep for the process? |

In many algorithm analyses, \(S_{\mathrm{peak}}\) is the focus of space complexity. When evaluating implementation performance, \(A_{\mathrm{total}}\), \(N_{\mathrm{alloc}}\), heap capacity, and RSS can also be very important.

One should not call all these quantities by one generic name and compare them without stating definitions.

## 2. Example: allocate and free in each iteration

Consider an algorithm performing n iterations. In iteration i, it allocates a buffer of i cells, uses the buffer, and frees it before moving to the next iteration.

~~~text
PROCESS(n):
    for i = 1 to n:
        buffer = allocate(i elements)
        use(buffer)
        free(buffer)
~~~

Assume each element takes w bytes and freeing completes before the next allocation. In iteration i, the buffer size is \(wi\) bytes. Since only one temporary buffer is live at a time:

\[
S_{\mathrm{peak}}(n)=wn=\Theta(n)
\]

However, the cumulative allocated volume is:

\[
\begin{aligned}
A_{\mathrm{total}}(n)
&=w(1+2+\cdots+n)\\
&=w\frac{n(n+1)}2\\
&=\Theta(n^2)
\end{aligned}
\]

Thus the same program has \(S_{\mathrm{peak}}(n)=\Theta(n)\) and \(A_{\mathrm{total}}(n)=\Theta(n^2)\). There is no contradiction: total allocated volume accumulates over time, whereas peak space counts only what is live simultaneously.

### 2.1. What if every buffer is kept?

Instead of freeing the buffer at the end of each iteration, suppose the program keeps them in a list until completion:

~~~text
PROCESS-AND-KEEP(n):
    buffers = empty list

    for i = 1 to n:
        buffer = allocate(i elements)
        use(buffer)
        buffers.append(buffer)

    return buffers
~~~

Now, all buffers remain live at the end of the program. Peak space is:

\[
S_{\mathrm{peak}}(n)
=w\sum_{i=1}^{n}i
=\Theta(n^2)
\]

Cumulative allocated volume is also \(\Theta(n^2)\). The difference comes from the lifetime of the memory regions. If data is freed or reused, it does not necessarily increase peak space. If data is retained, it contributes to the amount of live memory.

### 2.2. Same buffer size, many iterations

If each iteration allocates n bytes and immediately frees them, repeated q times, we have:

\[
S_{\mathrm{peak}}(n,q)=\Theta(n)
\]

but:

\[
A_{\mathrm{total}}(n,q)=\Theta(qn)
\]

As q increases, peak space remains unchanged if allocations do not overlap. Total allocated volume grows linearly with q. This situation commonly arises when a task repeatedly creates temporary buffers, intermediate strings, or per-request objects.

## 3. Temporary allocations in data processing algorithms

Consider a program reading n records. For each record, the program creates a temporary object to normalize the data, uses it to compute a result, and then drops the reference.

~~~text
PROCESS-RECORDS(records):
    result = 0

    for each record in records:
        temporary = normalize(record)
        result = result + evaluate(temporary)
        release(temporary)

    return result
~~~

Assume each record has maximum size L bytes, the temporary object has size \(O(L)\), only one temporary object is held at a time, and the result is just a scalar number.

Peak auxiliary space is \(O(L)\), not directly dependent on n. If L is bounded by a constant, auxiliary memory can be considered \(O(1)\) in terms of n.

If each normalization creates an object of size roughly L bytes, total allocated volume across n iterations is:

\[
A_{\mathrm{total}}(n,L)=O(nL)
\]

Such a program can have small peak space while generating a very large volume of temporary data during a single pass over a large dataset.

### 3.1. Buffer reuse

If the normalization operation allows writing the result into an already allocated buffer, we can create the buffer once and reuse it:

~~~text
PROCESS-RECORDS-REUSE(records):
    buffer = allocate(MAX_RECORD_SIZE)
    result = 0

    for each record in records:
        normalize_into(record, buffer)
        result = result + evaluate(buffer)

    free(buffer)
    return result
~~~

In this model, the buffer is allocated once. If the maximum size is L bytes:

\[
S_{\mathrm{peak}}(n,L)=O(L)
\]

and the buffer allocation part is:

\[
A_{\mathrm{total}}(n,L)=O(L)
\]

instead of \(O(nL)\).

Reusing can reduce the number of allocator calls and cumulative allocated bytes. However, it requires careful buffer lifecycle and state management: data must not be overwritten while another operation still needs to use it, and capacity must be guaranteed sufficient for the largest record.

## 4. Dynamic arrays: total allocated volume depends on growth strategy

A dynamic array is a classic example of the difference between peak capacity and total allocated volume. Suppose we need to append n elements to an array.

### 4.1. Reallocating exact size on each append

A simple but costly approach is, each time one element is added, creating a new array of size larger by one, copying the old data, and freeing the old array.

~~~text
APPEND-EXACTLY(arr, x):
    newArr = allocate(arr.length + 1)
    copy all elements of arr into newArr
    newArr[arr.length] = x
    free(arr)
    arr = newArr
~~~

After n appends, the allocation requests have sizes 1, 2, ..., n elements. If each element takes w bytes, total allocated volume is:

\[
A_{\mathrm{total}}(n)
=w\sum_{i=1}^{n}i
=\Theta(n^2)
\]

At the moment of copying, the old array and new array coexist. On the last append, the sizes of the two arrays are n - 1 and n elements, so the peak space of these two regions is:

\[
w(n-1)+wn=\Theta(n)
\]

Peak memory in use is only linear, even though total allocated volume is quadratic. Furthermore, the total number of elements copied is also:

\[
0+1+2+\cdots+(n-1)=\Theta(n^2)
\]

Therefore, this strategy has both high cumulative allocated bytes and quadratic copying cost.

### 4.2. Exponential capacity growth

A common strategy is doubling capacity when the array is full. Capacities in sequence may be 1, 2, 4, 8, ..., up to a value C sufficient to hold n elements.

If C is the smallest power of two not less than n, then:

\[
n\leq C<2n
\]

The total capacity of arrays allocated across expansions is:

\[
1+2+4+\cdots+C<2C=O(n)
\]

Hence, total allocated volume in terms of array capacity is \(O(n)\).

During expansion, the old and new arrays may coexist while copying. If the old capacity is C/2 and the new capacity is C, the combined capacity of the two arrays is \(3C/2=O(n)\). Peak space is still \(O(n)\).

The number of elements copied across all expansions also sums to:

\[
1+2+4+\cdots+\frac C2<C=O(n)
\]

Therefore, the total copying work across n appends is linear. This is the basis for the \(O(1)\) amortized cost result for appending to the end of a dynamic array with a geometric growth strategy.

### 4.3. Comparing the two strategies

| Quantity | Allocate exact size each time | Double capacity |
|---|---:|---:|
| Number of allocations | \(\Theta(n)\) | \(O(\log n)\) expansions, plus initial allocation |
| Total capacity of allocated array regions | \(\Theta(n^2)\) | \(O(n)\) |
| Peak memory during copying | \(O(n)\) | \(O(n)\) |
| Total number of elements copied | \(\Theta(n^2)\) | \(O(n)\) |
| Amortized cost per append | \(\Theta(n)\) in this model | \(O(1)\) |

The table assumes the old array is freed after copying and counts only the data capacity of array regions. A real allocator may retain freed regions or add metadata, alignment, and spare capacity.

This example shows two solutions with the same peak space order that differ enormously in total allocated volume and copying time.

## 5. Recursion: stack depth differs from total number of calls

For recursive algorithms, stack memory is usually analyzed by the number of simultaneously active call frames.

Assume each call frame has size \(O(1)\) and the maximum recursion depth is h. Peak stack space is:

\[
S_{\mathrm{stack,peak}}(n)=O(h)
\]

However, the total number of function calls over the entire run can be much larger than h. If each call creates a frame and then returns, old frames are reused over time; they do not necessarily exist simultaneously.

For example, recursively traversing a tree with n nodes:

- Total number of calls can be \(\Theta(n)\), if each node is visited once.
- Peak stack depth is \(O(h)\), where h is the height of the tree.
- If the tree is balanced, h can be \(O(\log n)\).
- If the tree is skewed into a path, h can be \(O(n)\).

Thus, the total number of call frames created during the whole process can be \(\Theta(n)\), while the number of simultaneously live frames is only \(O(\log n)\) for a balanced tree.

One must distinguish total number of calls from recursion depth. Counting all calls and treating that as peak stack memory exaggerates the space required simultaneously.

### 5.1. When calls retain their own data

If each call frame keeps a temporary array whose size depends on depth or subproblem size, peak space must sum the live regions across all active frames.

For example, a recursive algorithm halves an array and each call creates a temporary array of the same size as the subproblem. Along one recursion branch, temporary regions of parent calls may still be live while child calls run. Then peak space can be the sum across levels:

\[
n+\frac n2+\frac n4+\cdots=O(n)
\]

One cannot look only at \(O(\log n)\) depth and conclude memory is \(O(\log n)\); the size of data retained by each frame must be considered.

## 6. Garbage collectors and unused memory regions

In languages with a garbage collector (GC), programs usually do not free objects immediately via a call corresponding to free. An object may no longer be referenced by the program yet still occupy space in the heap until GC runs.

Therefore, distinguish:

1. **Logically live objects:** still reachable by the program through existing references.
2. **Unreferenced objects:** eligible for collection, though not necessarily collected immediately.
3. **Heap memory allocated to the runtime:** regions held by the memory manager to serve allocations, possibly not yet returned to the operating system.
4. **Process resident memory:** memory pages currently in RAM as measured by the operating system.

If a loop creates millions of temporary objects and drops references, the amount of logically live memory at one moment may be small. However, before GC runs, the heap may contain many uncollected garbage objects. The runtime may also retain the expanded heap region for reuse in future allocations.

Hence, heap or RSS measurements at one moment do not necessarily equal cumulative allocated volume, nor do they necessarily equal the total size of objects still referenced by the program.

### 6.1. Rapid allocation can cause GC pressure

Suppose a service creates many small objects on each request and discards them right after processing. Peak live space can be low if objects are short-lived. Yet allocation rate can be high:

\[
R_{\mathrm{alloc}}=\frac{A_{\mathrm{total}}}{\Delta t}
\]

where \(\Delta t\) is the running time interval. If this rate is high, GC may have to run more frequently, increasing CPU spent on collection and potentially causing pauses.

An application may therefore not run out of RAM yet still be slow due to allocation churn: creating and discarding too many temporary objects. Optimizing buffer reuse or reducing intermediate objects can improve performance even without changing the peak space order.

### 6.2. Retained references can increase the peak

If a structure accidentally holds references to objects that are no longer needed, GC cannot collect them. Then the number of live objects grows and peak live space can be larger than expected.

For example, an unbounded-size cache may retain every result ever computed. Even though each request needs only one temporary result, the cache keeps accumulated results referenced. Total live volume can grow with the number of requests.

Creating many temporary objects (allocation churn) must be distinguished from retaining too many objects (retention). The two issues have different remedies.

## 7. Allocators and RSS: why freeing may not immediately reduce RAM?

In programs using dynamic allocation, calling free or dropping references does not necessarily make RSS decrease immediately.

The allocator may retain freed blocks for reuse, reducing the cost of requesting more memory from the operating system. It may also manage regions by size classes, alignment, or paging. Some regions cannot be returned to the operating system immediately due to still-in-use blocks or how the heap is organized.

Therefore, distinguish at least three quantities:

- Bytes currently held and needed by the application.
- Bytes currently managed by the allocator or runtime.
- Bytes resident in RAM according to process measurements.

RSS can be higher than peak live payload due to metadata, free space in the heap, fragmentation, libraries, and other mapped regions. RSS can also vary with operating system activity and allocation policies.

When reporting memory, state clearly whether the metric is total capacity requested from allocation functions, live object volume, used or committed heap size, process RSS or working set, or peak auxiliary memory from algorithm analysis.

One should not use a single RSS number to assert an algorithm's space complexity directly without explaining the remaining components.

## 8. Input memory, auxiliary memory, and output memory

In algorithm analysis, there must be agreement on whether input and output memory are included.

- **Input memory:** the region holding the data received by the algorithm.
- **Auxiliary memory:** additional regions needed by the algorithm during processing, excluding input under a common convention.
- **Output memory:** the region holding the generated result.

For example, an in-place sorting algorithm may use \(O(1)\) auxiliary memory, yet if the input occupies n elements, total process memory is still at least \(O(n)\). An algorithm producing a result list of n elements needs \(O(n)\) output memory if the entire result must be retained.

When comparing two algorithms, use the same convention. If one algorithm is reported without input while the other includes input, the numbers cannot be compared directly.

### 8.1. Reusable buffers and streaming processing

A program can process data in chunks rather than loading the entire dataset into memory.

Suppose there are N records, each chunk containing at most B records. If only one input chunk and one output chunk are held, auxiliary memory can be \(O(B)\), or \(O(BL)\) if each record has maximum size L.

Total bytes read and processed remain proportional to total data size, yet peak live space does not need to grow with N.

Streaming is a design approach for reducing simultaneous memory. However, if the program retains every result or every processed record, peak memory can still grow with N.

### 8.2. Output cannot always be excluded from the model

If the problem requirement is to return all n elements, the algorithm must hold or write them somewhere. If results can be streamed incrementally to an output stream, memory may decrease, but the problem model and return interface have changed.

When reporting auxiliary space, state clearly whether results are held in RAM, written to disk, or streamed piecewise.

## 9. Memory in parallel algorithms

In parallel programs, each thread or task may have its own buffers, stack, and temporary data.

If there are P simultaneously running tasks, each holding a temporary region of size B, total simultaneous memory can be:

\[
S_{\mathrm{peak}}=O(PB)
\]

If tasks are run sequentially, the same buffer can be reused and the peak is only \(O(B)\).

Cumulative allocated volume must also account for the number of tasks and executions. A program can keep its peak low by limiting the number of concurrent tasks, yet total allocated volume across all work remains large.

### 9.1. Concurrency limit is a parameter

If P grows with input size, P cannot be treated as a constant. For example, one task per element can spawn n concurrent tasks if the system does not limit concurrency. If each task holds a B-byte buffer, the peak can be \(O(nB)\).

A scheduler that caps active concurrent tasks at most p can keep the peak at \(O(pB)\), plus shared data. This is why limiting worker count or batch size is often important for large-data processing systems.

### 9.2. Sharing data vs. copying data

If tasks reference the same immutable data region, space does not necessarily multiply by P. If each task copies the entire input data, memory can grow with P.

Shared data must be distinguished from independent copies. Thread count alone does not determine memory; data organization and the lifetime of each copy determine it.

## 10. How does total allocated volume relate to performance?

Cumulative allocated volume is not peak space complexity, yet it can affect many other resources.

### 10.1. Allocator call overhead

Each allocation may need to find a suitable block, update metadata, align addresses, or synchronize internal structures. Many small requests can create significant overhead even when total live capacity is low.

### 10.2. Initialization and copying

A new memory region may need to be initialized or written with data. If a program allocates large arrays and copies contents many times, both total bytes allocated and total bytes copied can be large.

### 10.3. Cache pressure

Creating many intermediate objects can increase the amount of data flowing through cache, causing extra memory accesses and reducing locality. A solution that reuses memory regions can reduce allocation churn and improve locality.

### 10.4. Garbage collection and fragmentation

In a GC runtime, high total allocated volume can cause GC to run frequently. In manual allocation systems, varying sizes and lifetimes can create fragmentation, making it hard for the allocator to find suitable regions even when substantial total free space remains.

### 10.5. Allocation rate

Two programs with the same total allocated volume but different distributions over time can create different pressure. Bursty allocation over a short interval can raise heap peaks or GC frequency. Therefore, when deep evaluation is needed, measure total bytes, allocation count, allocation rate, and peak live space.

## 11. How to measure both quantities empirically

To measure accurately, choose tools that can distinguish allocations, deallocations, live objects, and process memory.

An empirical procedure can include:

1. Record input size n and other parameters such as record length, thread count, or query count.
2. Measure total number of allocations and total bytes requested for allocation in one run.
3. Measure live memory or heap in use over time.
4. Record peak live space or peak heap.
5. Measure RSS/working set separately if operating system pressure needs to be known.
6. Repeat across multiple input sizes and the same defined workload.
7. Compare asymptotic predictions with data, while stating the environment and measurement tools clearly.

### 11.1. Sample results table

The table below is a recording template, not empirical measurements:

| n | Allocation count | Total bytes allocated | Peak live space | Peak RSS |
|---:|---:|---:|---:|---:|
| 1,000 | Not measured | Not measured | Not measured | Not measured |
| 10,000 | Not measured | Not measured | Not measured | Not measured |
| 100,000 | Not measured | Not measured | Not measured | Not measured |

If peak live space grows nearly linearly while total bytes allocated grows nearly quadratically, the program may be creating many temporary regions and freeing them. If RSS does not decrease after temporary regions are freed, the allocator or runtime may be retaining heap for reuse.

### 11.2. Measuring by phase

For programs with preprocessing, main processing, and result output, measure separately:

- Memory after loading input.
- Peak while building indices or structures.
- Peak while processing queries.
- Total bytes allocated in each phase.
- Memory remaining after completion.
- Process memory after freeing or collection.

Phase-by-phase measurement helps identify which part causes the peak and which part creates heavy allocation churn.

### 11.3. Beware of measurement changing the program

A profiler may add metadata, slow down the program, or change GC timing. Logging every allocation can also generate extra allocations and skew measurements.

Use appropriate tools, measure multiple times, compare with and without a profiler when needed, and state clearly how data was collected. Empirical results are evidence for the tested workload; they do not replace complexity proofs for all inputs.

## 12. How to present space conclusions

A memory conclusion should state clearly the quantity being measured.

For example, for the program that allocates and frees a buffer of size i in iteration i:

- Peak live space of buffers: \(\Theta(n)\).
- Total allocated volume of buffers: \(\Theta(n^2)\).
- Number of allocations: \(\Theta(n)\).
- Total copying cost: if copying i elements in iteration i, it is \(\Theta(n^2)\).

A complete phrasing:

> Over n iterations, each allocating an i-element buffer and freeing it before the next iteration, peak live space is \(\Theta(n)\) elements. The total capacity requested for allocation across the entire run is \(\Theta(n^2)\) elements. The conclusion assumes the old buffer's lifetime has ended before the next allocation and excludes allocator metadata.

This wording prevents the reader from mistaking \(\Theta(n^2)\) for the amount of RAM required simultaneously.

### 12.1. Choosing appropriate notation

Separate notations can be used:

\[
S_{\mathrm{peak}}(n)
\]

for peak live space, and:

\[
A_{\mathrm{total}}(n)
\]

for cumulative bytes allocated.

If needed, one can add:

\[
N_{\mathrm{alloc}}(n)
\]

for the number of allocation requests.

Avoid writing generic \(S(n)\) if the problem needs to distinguish these quantities. If using the term "space complexity", clarify whether peak auxiliary memory, peak total memory, or another measure is being computed.

## 13. Common mistakes

**Summing every memory region ever allocated to compute the peak.** That computes cumulative allocated volume. Regions that have been freed no longer occupy simultaneous live logical space.

**Looking only at the peak and ignoring allocation churn.** A program with a low peak can still create millions of temporary objects, causing allocation and GC overhead.

**Assuming free always makes RSS drop immediately.** The allocator can retain free regions for reuse; the runtime and operating system manage memory at different layers.

**Confusing total recursive calls with stack depth.** Peak stack depends on simultaneously active frames, whereas total calls is the number of frames created across the entire process.

**Treating every allocation as constant cost in all environments.** Allocation cost depends on the allocator, synchronization, block size, GC, and heap state. An algorithmic model may use constant cost for counting, but benchmarks must check actual overhead.

**Ignoring coexistence of old and new regions during array expansion.** While copying, both may be live. The peak must count both, even though the old region is subsequently freed.

**Treating shared data as private copies.** Multiple threads referencing one immutable region do not necessarily multiply capacity by the number of threads. Conversely, copying separately per thread can make the peak grow with concurrency.

**Not stating whether input and output are included.** Auxiliary memory \(O(1)\) does not mean the entire process uses only \(O(1)\) bytes if input or output has size n.

**Using RSS as the sole proxy for space complexity.** RSS includes many components beyond live logical payload and depends on the runtime, allocator, libraries, and operating system.

## 14. Memory analysis procedure for an algorithm

When analyzing an algorithm with dynamic allocation, follow these steps:

1. **List memory regions:** input, output, auxiliary structures, buffers, temporary objects, and the call stack.
2. **Determine lifetimes:** which regions coexist simultaneously, and which are freed before the next allocation?
3. **Compute peak live space:** sum the sizes of live regions at each phase and take the maximum value.
4. **Compute total allocated volume:** sum the sizes of every allocation request over the entire run.
5. **Count requests:** determine the number of allocator calls or object creations.
6. **Account for operation costs:** if there is copying, initialization, or freeing, include that work in time as well.
7. **Consider the runtime:** if there is GC, distinguish live objects, objects awaiting collection, and heap retained by the runtime.
8. **Consider concurrency:** sum memory regions of tasks that truly run simultaneously; distinguish shared data from copied data.
9. **Select empirical metrics:** peak heap, total allocation, allocation count, RSS, or working set depending on the question.
10. **State assumptions explicitly:** specify conventions for input/output counting, element size, allocator, and data lifecycle.

A simple breakdown table:

| Component | Peak to consider | Total allocation to consider |
|---|---|---|
| Input loaded once | Live input size | Initial allocation |
| Reused temporary buffer | Buffer size | Usually only one allocation |
| Temporary object created per iteration | Simultaneous temporary objects | Total size across all iterations |
| Retained results | Entire live results | Total size of generated results |
| Recursion stack | Total size of active frames | Number of frames created across calls |
| Per-worker memory | Simultaneous workers | Total allocation of all workers |

## 15. Self-check exercises

**Exercise 1.** A program loops n times. Each iteration allocates an array of n elements, uses it, and frees it before the next iteration. Determine peak live space and total allocated volume if each element occupies w bytes.

**Exercise 2.** A program also allocates an array of n elements in each iteration, yet keeps all arrays in a list until the end. How do peak live space and total allocated volume change?

**Exercise 3.** A dynamic array grows capacity by exactly one element after each append. Why is the total capacity of allocated arrays \(\Theta(n^2)\), even though the peak during copying is only \(O(n)\)?

**Exercise 4.** If a dynamic array doubles its capacity, explain why the total capacity of allocated array regions is \(O(n)\).

**Exercise 5.** A recursive algorithm on a tree with n nodes and height h calls each node exactly once. What is the total number of calls, and what quantity does peak stack depend on?

**Exercise 6.** A service creates 1 KB of temporary objects per request, finishes processing, and drops references. After q requests, distinguish total allocated volume from peak live space if only one request is processed at a time.

**Exercise 7.** Why might RSS remain high after a program frees many objects?

**Exercise 8.** There are P concurrent workers, each holding a B-byte buffer. If the buffers are independent, what is the order of the peak for the buffer portion? What if all workers share one immutable buffer?

### Answer hints

1. Each iteration has one array of size wn bytes and does not overlap with the next iteration. Peak is \(\Theta(wn)=\Theta(n)\) bytes; total allocated volume is \(n\cdot wn=\Theta(n^2)\) bytes.
2. All n arrays remain live together at the end. Peak and total allocated volume are both \(n\cdot wn=\Theta(n^2)\) bytes.
3. The allocations have sizes w, 2w, ..., nw bytes. The sum is \(w(1+2+\cdots+n)=\Theta(n^2)\). During copying only the old and new arrays are live together, and their combined size is \(O(n)\).
4. Allocated capacities are powers of two. The geometric sum \(1+2+4+\cdots+C\) is less than \(2C\), and C is less than \(2n\), so the sum is \(O(n)\).
5. There are n calls if each node is called exactly once. Peak stack depends on height h, typically \(O(h)\) if each frame has constant size.
6. Total allocated volume is q KB. If only one request is active at a time and objects are reclaimed before the next request, the temporary payload peak is about 1 KB, plus baseline memory and metadata.
7. The allocator or runtime may keep freed regions for reuse; RSS also includes metadata, free heap, fragmentation, and other process regions. Logical freeing does not force RAM pages to be returned immediately to the operating system.
8. If each worker has an independent buffer, the peak for this part is \(O(PB)\). If all share one immutable buffer and need no copies, that data portion can be only \(O(B)\), plus each worker's private memory.

## Conclusion

Peak live memory measures how much memory must exist simultaneously at the highest point. Cumulative allocated volume sums the sizes of all allocation requests throughout the run, including temporary regions that have been freed. The two quantities can differ in asymptotic order: a program can keep its peak at \(\Theta(n)\) while requesting a total allocation of \(\Theta(n^2)\) bytes.

When analyzing memory, track the lifetime of each region, sum the regions live simultaneously, and sum total allocated volume and allocator call count separately. For dynamic arrays, recursion, GC, and parallel processing, consider temporary regions, active frames, retained data, and concurrent workers. Stating quantities and assumptions clearly ensures that space conclusions accurately reflect algorithm and system behavior.
