# Local variables, auxiliary structures, and temporary buffers

When analyzing an algorithm, besides running time we need to know how much data the program must keep in memory to finish its work. A loop may use very little memory if it only keeps a few counter variables; another algorithm may create auxiliary arrays, hash tables, queues, stacks, or copies of the input data. These components determine **auxiliary space** and can become an important limit as input size grows.

Memory usage is not just the total number of declared variables. We must consider the size of each variable, the number of elements in data structures, recursive call depth, buffer capacity, and the amount of data live simultaneously. A program may allocate a lot of memory over its run while keeping only a small portion at any single point in time; conversely, several large copies may coexist and sharply increase peak memory usage.

This lesson belongs to the **Space and Allocation** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies algorithm correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. In this lesson, the focus is how to identify and compute memory dedicated to local variables, auxiliary data structures, the stack, and temporary buffers.

## Learning objectives

After this lesson, you can:

- Distinguish input space, output space, and auxiliary space.
- Estimate the memory of local variables based on count and representation size.
- Compute the memory of arrays, hash tables, queues, stacks, and auxiliary structures.
- Analyze stack memory created by recursive calls or nested function calls.
- Determine peak memory by examining simultaneously live data.
- Distinguish total allocated volume from memory currently retained.
- Evaluate temporary buffers, data copies, and trade-offs between time and memory.

## 1. Types of memory to distinguish

Let \(n\) be the input size and \(S(n)\) be the amount of memory required under a chosen representation model. Before computing, define the scope of memory being measured.

### Input space

This is the memory used to store the data received by the algorithm. For example, an array of \(n\) integers, each occupying \(w\) bytes, needs roughly \(wn\) bytes for the raw data.

In many algorithm analyses, the input is treated as already present and excluded from auxiliary space. However, when evaluating the memory usage of the entire program, the input still occupies RAM and must be counted.

### Output space

This is the memory used to store the result that the algorithm must return. An algorithm that produces a result array of \(n\) elements typically requires \(O(n)\) output space.

Some sources count output in total space, while some report output and auxiliary space separately. Therefore, when reading a conclusion such as \(O(n)\) memory, check whether the author includes the result array.

### Auxiliary space

Auxiliary space is the additional memory used by the algorithm outside the input storage region, usually considered separately from the output result region. Common components include:

- Local variables and parameters.
- Temporary arrays or data structures.
- Copies of the input or part of the input.
- Function call and recursion stack.
- Buffers for sorting, reading/writing, or transforming data.

A clear way to report is to state separately:

\[
S_{\mathrm{total}}(n)
=S_{\mathrm{input}}(n)
+S_{\mathrm{output}}(n)
+S_{\mathrm{aux}}(n)
\]

This is a conceptual decomposition; in a real program, some regions may be shared or freed before another region is allocated.

## 2. Local variables and parameters

Local variables usually need only a fixed amount of memory if the number of variables does not depend on input size and each variable has a fixed representation size in the model being used.

For example:

~~~text
SUM(A, n):
    total = 0
    i = 0
    while i < n:
        total = total + A[i]
        i = i + 1
    return total
~~~

The algorithm needs only a few variables such as total and i. In the RAM model with machine words large enough to hold indices and sums, auxiliary space is \(O(1)\), even if the input array has \(n\) elements.

### When local variables are no longer constant

Not every variable declared inside a function uses \(O(1)\) memory. The size of the object referenced by a variable may depend on the input:

~~~text
PROCESS(A, n):
    temporary = new array[n]
    ...
~~~

The reference variable temporary may occupy only one machine word, yet the array region it points to requires \(O(n)\) memory. Analysis must count the allocated data region, not only the size of the reference variable.

Similarly, a large integer variable may need multiple machine words as the bit length of its value grows with the input. In the bit model, an integer with \(b\) bits needs \(O(b)\) bits of storage; it cannot always be treated as a variable with constant space cost.

### Function parameters and copies

Passing an array by reference usually passes only an address or region descriptor, so it does not create a copy of the entire array. Passing by value in a language or API may copy the object, depending on the data type and call semantics.

For example, if each call copies an \(n\)-element array, a single call may need \(O(n)\) extra memory. If the function only receives a reference, extra memory for the parameter is typically \(O(1)\), excluding structures created by the function.

When analyzing, determine:

- Whether parameters are by value, by reference, or a form of view/slice.
- Whether data is copied on function call.
- Whether the function makes a copy to avoid modifying the input.
- Whether copies coexist in nested calls.

## 3. Auxiliary data structures

An algorithm often needs auxiliary structures to store processed state, pending elements, intermediate results, or lookup information. A structure's memory typically depends on the number of elements it holds.

| Structure | Typical maximum elements | Typical auxiliary memory |
| --- | ---: | --- |
| A few counter variables | Constant | \(O(1)\) |
| Marking array | \(n\) | \(O(n)\) |
| Visited set | Up to \(n\) vertices | \(O(n)\) |
| BFS queue | Up to \(n\) vertices | \(O(n)\) |
| Explicit DFS stack | Up to \(n\) vertices | \(O(n)\) |
| Hash table storing \(n\) keys | \(n\) keys | \(O(n)\) expected in number of stored keys |
| \(n\times n\) matrix | \(n^2\) cells | \(O(n^2)\) |

### Example: graph traversal with BFS

Breadth-first search (BFS) typically uses:

- A visited array or set to mark visited vertices.
- A queue holding vertices waiting to be processed.
- Possibly parent or distance arrays to store results.

For a graph with \(V\) vertices and \(E\) edges, these auxiliary structures require \(O(V)\) memory. If the graph's adjacency list is included, the input representation needs \(O(V+E)\). Thus, one should distinguish:

\[
S_{\mathrm{aux}}=O(V),\qquad
S_{\mathrm{graph}}=O(V+E)
\]

The auxiliary space of BFS is linear in the number of vertices, while the total memory of the program also depends on how the graph is stored.

### Data structures with varying size

A queue may hold very few elements at some points and nearly \(V\) elements at other points. When analyzing space, take the maximum capacity that can occur during execution, not just the average number of elements.

If the algorithm uses multiple auxiliary structures, sum the memory of those live simultaneously. If they are used sequentially and an earlier region is freed before the next is created, peak memory can be smaller than total allocated capacity over the entire program.

## 4. Temporary buffers and data copies

Temporary buffers are often created to transform, sort, merge, or read/write data more efficiently. Memory cost depends on buffer size and how long it exists.

### Full array copy

~~~text
COPY-AND-PROCESS(A, n):
    temporary = copy(A)
    process(temporary)
    return result
~~~

If A has \(n\) elements and each element has fixed size, the copy requires \(O(n)\) auxiliary memory. If the input and copy coexist, the total data region of the two arrays is about \(2n\) elements, still \(O(n)\), yet the memory constant factor increases significantly.

### Block buffer

When reading a large file, a program may hold only a block of \(B\) elements instead of loading all \(n\) elements into RAM:

~~~text
while more_data:
    block = read_next_block(B)
    process(block)
~~~

If each block is processed and freed before reading the next block, auxiliary memory for the buffer is \(O(B)\), without depending directly on the total number of elements \(n\). This model is especially useful when data is larger than RAM.

If the algorithm needs to retain additional state or results for every element, total memory can still be \(O(n)\). Switching only to sequential reading does not automatically make the entire algorithm use constant memory.

### Double buffering

Some systems use two buffers: while one buffer is being processed, the other receives the next data. If each buffer has \(B\) elements, buffer memory is \(O(2B)=O(B)\). The factor of 2 can matter when RAM limits are tight, even though it does not change the asymptotic class.

## 5. Function call stack and recursion

Each function call typically needs a stack frame to store information such as parameters, local variables, return address, and execution state. When calls are nested, unfinished frames coexist on the stack.

Let \(d(n)\) be the maximum call depth and \(s_i\) be the frame size at level \(i\). Stack memory is:

\[
S_{\mathrm{stack}}(n)=\sum_{i=1}^{d(n)}s_i
\]

If each frame has size \(O(1)\), we have:

\[
S_{\mathrm{stack}}(n)=O(d(n))
\]

### Linear recursion

~~~text
FACTORIAL(n):
    if n <= 1:
        return 1
    return n * FACTORIAL(n - 1)
~~~

The recursion depth is \(O(n)\). Each call keeps a few variables and return information of constant size in the RAM model, so the stack requires \(O(n)\) memory.

### Halving recursion

~~~text
BINARY-SEARCH(A, low, high, x):
    if low > high:
        return NOT_FOUND
    mid = floor((low + high) / 2)
    if A[mid] == x:
        return mid
    if x < A[mid]:
        return BINARY-SEARCH(A, low, mid - 1, x)
    return BINARY-SEARCH(A, mid + 1, high, x)
~~~

Each call creates at most one child call and the search range size is halved. The depth is \(O(\log n)\), so the recursion stack is \(O(\log n)\). If implemented with a loop, it can require only \(O(1)\) auxiliary memory besides control variables.

### Branching recursion

A function may create multiple child calls, yet the total number of calls does not necessarily equal the number of stack frames existing simultaneously. If child calls are processed sequentially, the stack typically holds only one path from the root to the current node along with some pending state at each level. If calls run in parallel, multiple branches can coexist and peak memory can be larger.

Therefore, distinguish the total number of nodes in the recursion tree from the maximum depth of the stack. The total number of nodes usually determines time; depth and how branches are executed determine stack memory.

## 6. Peak memory and simultaneously live data

To measure space, the key quantity is usually the amount of memory currently held at the same point in time, or **peak live memory**. A memory region that has been freed or is no longer referenced may no longer be live data of the algorithm, even if the allocator or garbage collector has not immediately returned that region to the operating system.

For example:

~~~text
first = create_array(n)
process(first)
release(first)

second = create_array(n)
process(second)
release(second)
~~~

If first is freed before second is created and memory can be reused, peak memory for the two arrays does not have to be \(2n\). If both coexist:

~~~text
first = create_array(n)
second = create_array(n)
process(first, second)
~~~

then the two arrays together occupy about \(2n\) elements. Both approaches are in class \(O(n)\), yet actual usage differs.

### Summing memory by lifetime

When analyzing a multi-phase program:

1. List memory regions created in each phase.
2. Determine when each region begins to exist.
3. Determine when the region is freed or no longer needed.
4. Sum the capacities of live regions at each point in time.
5. Take the maximum value across all points in time.

If regions have sizes \(S_1,S_2,\ldots\) and overlap in existence, the total at that time is the sum of the sizes of the overlapping regions. Peak memory is the maximum value over the entire execution.

## 7. Dynamic allocation and spare capacity

Dynamic data structures often allocate more than the current number of elements to reduce the number of expansions. Therefore, distinguish:

- **Logical size:** the number of elements currently stored.
- **Capacity:** the number of elements the memory region can hold before having to expand.
- **Allocated memory:** actual capacity plus related management overhead.

For example, a dynamic array has 700 elements yet a capacity of 1,024. The memory of the element region is allocated for 1,024 cells, not 700 cells. If capacity grows by a fixed factor, capacity is usually bounded by a constant times the current number of elements, so space is still \(O(n)\).

### Allocation and freeing are not synonymous with peak memory

An algorithm may allocate and free many small regions throughout execution. Cumulative bytes ever allocated can be large, while simultaneously live memory is much lower. Conversely, if references to every created region are kept, live memory can grow continuously.

In environments with a garbage collector, objects no longer used may not be reclaimed immediately. In empirical measurement, process RAM usage may reflect allocation policy, reserved memory regions, and garbage collection timing. Algorithm analysis usually describes logically required memory; implementation measurement needs to consider runtime behavior as well.

## 8. Auxiliary memory in familiar algorithms

| Algorithm or implementation | Typical auxiliary memory | Notes |
| --- | --- | --- |
| Array scan with a few variables | \(O(1)\) | Does not create auxiliary structures scaling with \(n\) |
| Iterative binary search | \(O(1)\) | Keeps only indices and temporary variables |
| Recursive binary search | \(O(\log n)\) | Stack proportional to depth |
| Merge sort | \(O(n)\) | Temporary array when merging; recursion stack typically \(O(\log n)\) |
| In-place quicksort | \(O(\log n)\) expected for stack with randomized balanced partitioning; \(O(n)\) worst case | Stack space depends on recursion depth |
| BFS | \(O(V)\) | visited, queue, and per-vertex auxiliary data |
| Recursive DFS | \(O(V)\) worst case | Stack can be as deep as the number of vertices |
| Counting sort | \(O(k)\) or \(O(n+k)\) depending on how output is produced | Depends on key range \(k\) |
| Hash table storing \(n\) keys | \(O(n)\) | Includes spare capacity and metadata |

The figures are typical levels for the stated implementations, not mandatory properties of every variant. For example, quicksort can be implemented to process the smaller branch first to bound stack depth; merge sort has external-memory or in-place variants with different trade-offs.

## 9. Time-memory trade-offs

An algorithm can use extra memory to reduce time:

- Hash tables use \(O(n)\) memory to support expected nearly \(O(1)\) lookups.
- Preprocessing arrays or prefix sums use \(O(n)\) memory to answer many range-sum queries faster.
- Memoization caches subproblem results to avoid recomputation, trading memory for time.
- Read/write buffers use RAM to reduce accesses to slow devices.

Conversely, one can save memory by recomputing data, processing in blocks, or using in-place algorithms. These choices can increase operation counts, I/O operations, or implementation complexity.

### Example: prefix sum

Given an array \(A\) of \(n\) elements. We construct:

\[
P[0]=0,\qquad P[i]=P[i-1]+A[i]
\]

The prefix sum array needs \(O(n)\) auxiliary memory. After \(O(n)\) preprocessing, the range sum from \(l\) to \(r\) can be computed by:

\[
\operatorname{sum}(l,r)=P[r]-P[l-1]
\]

at \(O(1)\) cost per query. With \(q\) queries, total time is \(O(n+q)\), accompanied by \(O(n)\) auxiliary memory. If prefix sums are not stored and the range is scanned for each query, auxiliary memory can be \(O(1)\) yet time can reach \(O(qn)\).

## 10. In-place algorithms and the meaning of auxiliary space

An **in-place** algorithm typically modifies the input structure directly and uses only a small amount of auxiliary memory. In a simple model, an in-place algorithm can be described as using \(O(1)\) auxiliary space.

However, how counting is done must be stated clearly:

- Is the recursion stack counted?
- Are small buffers or temporary variables counted?
- Is the input allowed to be modified?
- Are hidden copies created by libraries or the language?

A sorting algorithm that modifies an array directly yet uses \(O(n)\)-deep recursion may still require \(O(n)\) stack memory. Therefore, "in-place" does not necessarily mean total auxiliary memory is always \(O(1)\).

## 11. Parallelization and memory

When an algorithm runs on \(p\) threads or processors, each thread may need its own local variables, stack, and buffers. If each thread uses \(O(B)\) temporary memory, total memory for buffers can be \(O(pB)\).

Parallelization can reduce time yet increase:

- Number of thread stacks and state regions.
- Intermediate buffers for each task.
- Memory to store local results before merging.
- Synchronization and work-queue overhead.

If all threads access a shared data structure, memory can be smaller than copying the entire structure for each thread, yet synchronization and contention must be handled. When evaluating a parallel algorithm, report both total memory and peak memory as a function of thread count.

## 12. Measuring memory empirically

Asymptotic analysis shows how memory grows with input size in the chosen model. To evaluate a real program, one can measure:

- Live heap memory in use.
- Allocated heap memory or heap capacity.
- Thread stacks.
- Resident Set Size (RSS), i.e., the amount of process memory pages resident in RAM as reported by the operating system.
- Peak memory throughout the run.
- Bytes allocated and allocation count if the runtime supports statistics.

These metrics are not identical. RSS can include program code, libraries, heap, stack, and shared pages; allocated heap can contain reserved free space; logical memory of a data structure does not reflect all metadata.

When benchmarking:

1. Use multiple input sizes.
2. Keep the same data generation method and same configuration when comparing.
3. Measure peak memory, rather than snapping only an arbitrary point in time.
4. Separate input, output, and auxiliary memory if tools allow.
5. Record the runtime, garbage collector, thread count, and memory limits clearly.
6. Repeat measurements if memory fluctuates with data or allocation timing.

If memory grows linearly with \(n\) across tested sizes, that is empirical evidence consistent with a linear model in the measured range; it does not replace proofs or structural analysis of the algorithm.

## 13. Procedure for analyzing auxiliary space

When reading or designing an algorithm, follow these steps:

1. Determine input size and representation units, such as number of elements, bytes, or bits.
2. Decide whether you are reporting total space, auxiliary space, or peak memory.
3. List local variables, parameters, and their representation sizes.
4. List auxiliary structures and the maximum number of elements they can hold.
5. Determine whether input is copied, intermediate outputs are created, or buffers are allocated.
6. Compute recursion depth and the size of each stack frame.
7. Determine the lifetimes of memory regions to know which coexist simultaneously.
8. Sum capacities of simultaneously live regions and take the peak.
9. State assumptions about the RAM model, machine word, libraries, allocator, and runtime.
10. If implementation evaluation is needed, measure RSS or peak memory on representative data.

## 14. Common mistakes

- **Counting variables instead of data regions:** a small reference variable may point to a large array.
- **Ignoring copies:** passing parameters or transforming data can create additional memory regions.
- **Forgetting the recursion stack:** an algorithm using few auxiliary structures can still have a deep stack.
- **Confusing total allocation with peak memory:** regions freed before the next region is created do not necessarily occupy RAM together.
- **Ignoring spare capacity:** dynamic arrays and hash tables often allocate more than the logical number of elements.
- **Calling an in-place algorithm \(O(1)\) without counting the stack:** state clearly the definition of auxiliary space being used.
- **Adding input into auxiliary space:** follow a clear convention without mixing two reporting styles.
- **Ignoring I/O buffers:** block-based processing still needs memory for blocks and may need multiple buffers.
- **Measuring only heap:** stack, libraries, and other memory pages can also contribute to RSS.
- **Forgetting thread count:** each thread can create its own stack and buffers.

## Conclusion

Local variables create \(O(1)\) space only when their count and representation size do not grow with the input. Auxiliary structures, copies, buffers, and the stack can make space grow with \(n\), \(V\), recursion depth, or block size. To analyze accurately, define the memory scope, the size of each region, lifetimes, and simultaneously live data.

Auxiliary space, total memory, and peak memory answer different questions. A complete evaluation needs to state conventions for counting input and output clearly, analyze auxiliary structures and stack, and verify with peak memory measurements during implementation. Choices such as block processing, in-place algorithms, memoization, and parallelization represent direct trade-offs between time, capacity, and system complexity.
