# Input space, output space, and auxiliary space

*Chapter: Space and Allocation*

In algorithm analysis, running time indicates how much work a solution requires, whereas space analysis indicates how much memory a solution needs as the data size grows. Two algorithms may produce the same result and have similar running times yet have very different memory requirements. An algorithm suitable for data of a few thousand elements may no longer be usable when the data grows to millions of elements because it creates many additional arrays, lookup tables, or recursion frames.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. Within the scope of the module, learners evaluate the correctness, time, and memory of algorithms using asymptotic notation, loop and recursion analysis, amortized analysis, and probability; they also examine lower bounds, hardness, parallel processing, I/O cost, and empirical measurement. Separating input space, output space, and auxiliary space is a foundational step for comparing solutions fairly.

## 1. Three types of space to distinguish

Suppose an algorithm receives an input of size \(n\), processes the data, and produces a result. When analyzing memory, identify the following three parts.

| Component | Meaning | Examples |
|---|---|---|
| **Input space** | Memory used to represent the data that the algorithm receives | Array of \(n\) numbers, adjacency list of a graph, input matrix |
| **Output space** | Memory needed to store the result according to the specification | Newly sorted array, list of elements satisfying a condition, path found |
| **Auxiliary space** | Additional memory used by the computation process outside the input and output storage regions | Temporary variables, visited/marking arrays, queues, memoization tables, recursion stack |

**Auxiliary space** is usually the quantity asked about when a problem requests an analysis of extra memory. By common convention, it excludes separate input and output regions, while including data structures that the algorithm creates to perform its work. Some sources use the term "algorithm space" under a convention that includes output or even input. Therefore, when presenting a result, state clearly which convention is being used.

If the three storage regions are distinct and coexist simultaneously, we can write:

\[
S_{\text{total}}(n)
= S_{\text{input}}(n)
+ S_{\text{output}}(n)
+ S_{\text{auxiliary}}(n)
\]

This is a classification for inventorying memory. If the output overwrites the input, two regions share memory, or one structure is merely a view over another structure, do not count the same region twice. When evaluating actual consumption, the important quantity is the amount of memory live simultaneously at the peak moment.

### Why separate them?

- The input has usually already been allocated by the caller of the algorithm. Counting it as auxiliary memory can make an in-place algorithm appear to consume more memory than it actually does.
- The output may be a mandatory requirement of the problem. If a list of \(n\) elements must be returned, the result itself already requires \(\Theta(n)\) storage cells when materialized.
- Auxiliary space reflects the additional cost due to how the computation is organized. This is the part that can often be reduced by reusing memory, processing piecewise, or changing the data structure.

For example, an algorithm that reverses an array directly on that array may need only a few temporary variables, whereas an algorithm that creates a new reversed array needs additional memory proportional to the number of elements. Both process the same input and produce the same result order, but their memory allocation differs.

## 2. Memory measurement model and input size

### 2.1. Determining the size \(n\)

Space must be expressed in terms of an input size that is meaningful for the problem. Some examples:

- Array with \(n\) elements: usually take \(n\) as the number of elements.
- Graph with \(V\) vertices and \(E\) edges: use both \(V\) and \(E\), because the number of edges affects the representation size.
- Matrix with \(r\) rows and \(c\) columns: the number of cells is \(rc\).
- String with \(n\) characters: determine whether a character is treated as one storage unit or has variable encoding length.
- Large integers: consider the number of bits used to represent values, not just the number of integer variables.

In many basic analyses, we use the **word-RAM** model: one machine word has a fixed size sufficient to hold an index or an integer in the domain under consideration; reading, writing, and operating on one word are counted as constant cost. Under this model, an array of \(n\) words has \(\Theta(n)\) space.

If input values can grow arbitrarily large, the fixed-word model can hide the true cost. For instance, an integer with \(b\) bits requires \(\Theta(b)\) bits to store; an array of \(n\) such numbers requires \(\Theta(nb)\) bits, not counting structure management overhead. When analyzing arbitrary-precision arithmetic or encoded data, state clearly whether measurement is in machine words or in bits.

### 2.2. Asymptotic notation

Space is commonly described using these notations:

- \(O(f(n))\): asymptotic upper bound; memory grows no faster than a constant multiple of \(f(n)\), starting from a sufficiently large size.
- \(\Omega(f(n))\): asymptotic lower bound.
- \(\Theta(f(n))\): upper and lower bounds of the same order, meaning the growth rate is tightly determined.

For example, if an algorithm always keeps an auxiliary array of \(n\) elements, its auxiliary space is \(\Theta(n)\). If it uses only a fixed number of variables and does not create structures that grow with \(n\), its auxiliary space is \(\Theta(1)\).

When only an upper bound is known, write \(O(n)\) rather than concluding \(\Theta(n)\) automatically. To assert \(\Theta(n)\), one needs both an argument that the algorithm uses at most order \(n\) and an argument that in the case under consideration it actually requires an amount of memory of order \(n\).

### 2.3. Peak live memory and total allocated volume

Space analysis usually cares about **peak live memory**, not the total number of bytes ever allocated over the entire execution.

For example, a loop creates a temporary array of size \(n\), uses it and frees it, and only then creates another temporary array of the same size. Total allocation across the whole lifetime may be many times \(n\), but if the two arrays do not coexist, peak auxiliary memory is still \(O(n)\). Conversely, if all arrays are retained, memory may grow with the number of loop iterations.

Total allocated volume is still meaningful when analyzing allocation time, pressure on the garbage collector, or memory traffic. However, that quantity should not be confused with peak space.

## 3. Rules for inventorying memory

Before computing complexity, identify what data is actually stored and its lifetime.

1. **List retained structures.** Record arrays, lists, sets, hash tables, queues, stacks, trees, buffers, and variables whose size depends on the input.
2. **Determine the size of each structure.** A counter variable usually needs \(O(1)\) words; an \(n\)-element array needs \(O(n)\) words; an \(n \times n\) matrix needs \(O(n^2)\) cells.
3. **Include the call stack.** Each active recursive call holds a call frame. If the maximum depth is \(d(n)\) and each frame has constant size, the stack uses \(O(d(n))\).
4. **Consider coexistence in time.** Sum the sizes of regions that are live simultaneously; do not add regions that have already been freed or cannot exist at the same time.
5. **Classify input, output, and auxiliary space.** State clearly which region belongs to each category and whether the output overwrites the input.
6. **Simplify by order of growth.** If \(O(n)\), \(O(\log n)\), and \(O(1)\) regions coexist, the sum is \(O(n+\log n+1)=O(n)\).

With multiple structures of different sizes, keep the expression in terms of the parameters before simplifying. For example, a graph may require \(O(V+E)\) cells to represent the input and \(O(V)\) auxiliary cells for searching.

## 4. Basic examples

### 4.1. Summing elements of an array

~~~python
def tinh_tong(a):
    tong = 0
    for x in a:
        tong += x
    return tong
~~~

Assume the input is an array of \(n\) numbers and each number occupies one word in the model being used:

- Input: array \(a\), occupying \(\Theta(n)\).
- Output: a single sum value, occupying \(O(1)\) words in the machine word model.
- Auxiliary: the variable **tong** and the loop variable, whose count does not grow with \(n\), so it is \(\Theta(1)\).

Therefore, auxiliary space is \(\Theta(1)\). If the input region is included, total memory has order \(\Theta(n)\). If integers can grow in bit length with \(n\), the number of bits of the sum variable must also be analyzed.

### 4.2. Reversing an array in place

~~~python
def dao_nguoc_tai_cho(a):
    trai = 0
    phai = len(a) - 1
    while trai < phai:
        a[trai], a[phai] = a[phai], a[trai]
        trai += 1
        phai -= 1
~~~

The algorithm swaps elements at both ends and moves inward toward the middle. It does not create a new array whose size depends on \(n\). The indices and temporary value use a constant number of words, so auxiliary space is \(\Theta(1)\). The input array already holds the result after processing; if the specification allows modifying the input, a separate output region does not need to be counted.

This is an example of an **in-place** algorithm. In many problems, "in-place" means the algorithm uses a constant or very small amount of auxiliary memory compared to the input. Read the specific definition in the problem because some sources still allow \(O(\log n)\) stack memory when calling an algorithm in-place.

### 4.3. Copying an array

~~~python
def sao_chep(a):
    ket_qua = []
    for x in a:
        ket_qua.append(x)
    return ket_qua
~~~

The array **ket_qua** contains at most \(n\) elements. If it is treated as output, output space is \(O(n)\); the loop and temporary variables are \(O(1)\). If the problem defines all newly created memory as auxiliary space, the result is reported as \(O(n)\) extra memory. The two phrasings do not contradict each other: they are using two different classification conventions. What matters is stating explicitly whether the result array is counted under output or auxiliary space.

### 4.4. Filtering elements

~~~python
def loc(a, dieu_kien):
    ket_qua = []
    for x in a:
        if dieu_kien(x):
            ket_qua.append(x)
    return ket_qua
~~~

Let \(k\) be the number of elements satisfying the condition, with \(0 \leq k \leq n\). The output requires \(O(k)\) elements. Besides the result list, the loop needs only a constant amount of memory. Therefore:

- Output space: \(O(k)\).
- Auxiliary space excluding output: \(O(1)\).
- If all newly created memory is counted as extra memory: \(O(k)\), and the upper bound in terms of \(n\) is \(O(n)\).

If the result is sent incrementally to a write stream and the receiver does not retain all elements, the algorithm can maintain \(O(1)\) auxiliary memory. The memory used by the receiver falls under the receiver's scope, unless the problem asks to analyze the entire system.

### 4.5. Iterative and recursive binary search

The iterative version maintains only two bounds and a middle position:

~~~python
def tim_nhi_phan(a, x):
    trai, phai = 0, len(a) - 1
    while trai <= phai:
        giua = (trai + phai) // 2
        if a[giua] == x:
            return giua
        if a[giua] < x:
            trai = giua + 1
        else:
            phai = giua - 1
    return -1
~~~

The auxiliary space of the iterative version is \(\Theta(1)\). If written using recursive calls, each step reduces the search interval size by roughly half. The maximum recursion depth is \(\Theta(\log n)\), so the call stack uses \(O(\log n)\) memory. The two implementations have the same \(O(\log n)\) time order, yet different auxiliary memory requirements.

## 5. Recursion and stack memory

Each active function call may need to store parameters, local variables, the return address, and execution state. This information is kept in a call frame (stack frame). Therefore, the space of a recursive algorithm must include call depth, even when each call holds only a few variables.

If each frame has size \(O(1)\) and the maximum depth is \(d(n)\), the stack space is \(O(d(n))\). Some common cases:

| Recursion pattern | Maximum depth | Stack space |
|---|---:|---:|
| Recursion reducing \(n\) by 1 | \(O(n)\) | \(O(n)\) |
| Recursion halving the size | \(O(\log n)\) | \(O(\log n)\) |
| Branching recursion processed sequentially branch by branch | Depends on the deepest path | By concurrent calls, not total number of calls |

The last row of the table is very important. A recursion tree may generate \(O(n)\) calls in total without keeping all of them on the stack at the same time. If one branch finishes processing before moving to the next branch, stack memory usually depends on the maximum depth. If branches run in parallel or intermediate results of every branch are retained, memory may be larger.

### Example: merge sort

Merge sort splits the array into two halves, sorts each half, and merges the results. With an implementation that uses a temporary array for merging:

- Input array: \(\Theta(n)\).
- Temporary array used during merging: \(\Theta(n)\).
- Recursion stack: \(O(\log n)\), because each step halves the problem size.

Auxiliary space is \(\Theta(n+\log n)=\Theta(n)\). One should not look only at the recursion depth and conclude that the entire algorithm needs \(O(\log n)\): the temporary array is the part that takes much more memory.

### Example: quicksort

Quicksort can partition the array directly in the input region. Partitioning usually needs only \(O(1)\) temporary variables, but recursive calls still use the stack:

- With favorable pivot choices and data, the depth typically has order \(O(\log n)\).
- In the worst case, highly unbalanced partitions can make the depth \(O(n)\).

Thus, a standard recursive implementation has expected stack space \(O(\log n)\) under a suitable randomized pivot assumption, whereas the worst-case bound can be \(O(n)\). Some implementations reduce depth by always recursing into the smaller segment and iterating on the larger segment; this technique bounds the stack at \(O(\log n)\), though worst-case running time still needs separate analysis.

## 6. Space of common data structures

| Auxiliary structure | Typical size | Notes |
|---|---:|---|
| Fixed number of variables and counters | \(O(1)\) | Does not grow with input size |
| Array or list of \(n\) elements | \(O(n)\) | Distinguish allocated capacity from number of elements in use |
| \(n \times n\) matrix | \(O(n^2)\) | Can become too large as \(n\) grows |
| Hash table storing \(k\) keys | \(O(k)\) | Also includes spare capacity and management overhead |
| Stack or queue of at most \(n\) elements | \(O(n)\) | Actual size depends on simultaneous elements |
| Tree with \(n\) nodes | \(O(n)\) | Includes nodes and links; depth also affects stack during recursive traversal |

### Graphs: adjacency list and adjacency matrix

For a graph with \(V\) vertices and \(E\) edges:

- An adjacency list stores vertices and edge links, requiring \(O(V+E)\) memory.
- An adjacency matrix requires \(O(V^2)\) cells, even when the graph is sparse with few edges.
- Breadth-first search (BFS) usually needs a visited/marking array and a queue of at most \(O(V)\) elements. If the graph is already allocated, the auxiliary part of BFS is \(O(V)\).
- Depth-first search (DFS) needs a visited/marking array and traversal state. A recursive implementation may need an \(O(V)\) stack in the deepest case; an iterative implementation may also need an \(O(V)\) stack.

When reporting BFS on an adjacency list, state clearly: input occupies \(O(V+E)\), auxiliary memory is \(O(V)\), and if the traversal order is stored as a separate result list then output may occupy \(O(V)\). This way of reporting helps the reader understand precisely which part is being counted.

## 7. Large outputs and stream processing

Some problems have an output much larger than the state needed to compute the result. For instance, listing all ordered pairs from \(n\) elements can produce \(\Theta(n^2)\) results. If the entire list of pairs must be held in memory, the output alone requires \(\Theta(n^2)\) cells.

If the specification allows emitting each pair to a file or output stream, the algorithm can generate and write each pair and discard it, keeping only a few loop indices. Then auxiliary space can be \(O(1)\), even though the total amount of data output is still \(\Theta(n^2)\).

The difference lies in the interface requirement:

- **Materializing the result:** all results must coexist in a structure that can be accessed again; output memory must be counted.
- **Streaming the result:** each element is handed off to the receiver when ready; the algorithm may need to keep only small state.
- **Returning a generator or iterator:** internal state can be small, but if the caller converts the iterator into a list, the memory of the list belongs to the caller.

Output space is part of the problem specification. One cannot claim an algorithm uses \(O(1)\) memory for a requirement that must keep \(n^2\) results in RAM by ignoring the result storage region. Conversely, if output is written to an external device as a stream, state clearly that the measurement scope is the algorithm's internal memory.

## 8. Dynamic memory and amortized analysis

Dynamic arrays usually have capacity larger than the current number of elements to support fast appending. When capacity is full, the structure may allocate a larger region and copy the old elements.

Suppose a dynamic array grows capacity by a fixed factor greater than 1, such as doubling. With \(n\) elements currently stored:

- The number of meaningful elements is \(n\).
- The allocated capacity still has order \(O(n)\).
- When replacing the old region with the new region, both regions may coexist during copying. Total peak memory is still \(O(n)\), though the constant factor increases.

Amortized analysis is often used to prove that the average time cost per append operation is \(O(1)\) over a sequence of operations. An amortized time result does not mean the structure uses only \(O(1)\) memory: when holding \(n\) elements, it still needs \(O(n)\) memory. Two questions must be answered separately:

1. How much total time does a sequence of operations take?
2. At a given moment, how much data and capacity does the structure hold at most?

In addition, some languages have a garbage collector or an allocator that retains freed memory regions for reuse. Memory that a process holds from the operating system may not drop immediately after objects are no longer referenced. Algorithm analysis typically counts live data regions under an abstract model; measuring process RAM usage can additionally reflect runtime and allocator behavior.

## 9. Space in randomized algorithms

For randomized algorithms, memory usage can depend on the outcomes of random choices. In that case, state clearly whether you are considering:

- **Worst-case space:** the maximum memory that can possibly occur.
- **Expected space:** the average value under the stated random distribution.
- **High-probability bound:** a bound that the algorithm satisfies with probability very close to 1, under specific parameters and assumptions.

For example, randomized-pivot quicksort has expected stack depth \(O(\log n)\), while an extremely unbalanced sequence of partitions can still lead to depth \(O(n)\). If one writes only "\(O(\log n)\) memory" without stating that it is an expectation under which assumption, the report omits the worst case.

Another example is an algorithm that randomly samples \(k\) elements from a data stream of length \(n\). If only the sample needs to be kept, it can use \(O(k)\) memory even though the stream has \(n\) elements. If it is required to retain all data read so far, memory will differ. The analysis must stick to the state that actually needs to be maintained.

## 10. Space in parallel algorithms

When an algorithm runs in parallel, distinguish:

- **Total space:** the total memory of active tasks, threads, or processors.
- **Space per processor:** the amount of memory used by one processor or worker.
- **Peak simultaneous memory:** the total amount of live state at the moment the system uses the most memory.

Splitting a problem into multiple tasks can increase memory because each task needs its own state, work queue, or region for intermediate results. For example, a parallel recursive computation that spawns many subtasks ahead of time may hold many stack frames and unmerged results simultaneously. A sequential version that finishes one branch before moving to the next may use less peak memory.

Therefore, increasing the number of workers does not guarantee reducing total memory. When analyzing a parallel algorithm, determine how many tasks can be active at once, which data is shared, which data is copied, and how long intermediate results are retained. If multiple workers read the same immutable data region, that region does not necessarily have to be counted multiple times; if each worker makes its own copy, each copy must be counted.

## 11. Memory space and I/O cost

In large-data processing systems, the entire dataset may not fit in RAM. In that case, analysis must separate:

- **Internal memory:** RAM or working memory directly accessed by the algorithm.
- **External memory:** files, disks, or storage systems used to hold data exceeding RAM.
- **Buffers:** blocks of data temporarily held in RAM to reduce the number of reads/writes to external devices.

I/O analysis commonly uses \(M\) to denote internal memory capacity and \(B\) to denote the number of elements or bytes in one transfer block. An algorithm can use \(O(M)\) RAM yet process much larger total data by reading and writing block by block. The number of block transfers is a different cost metric from the number of RAM cells in use.

For example, a streaming filter algorithm can read one block into a buffer, inspect each record, and write matching records out to a file. It does not need to load the entire file into RAM. If replaced by reading the whole file into an array, internal memory requirements will grow with the data size.

When comparing two solutions for large data, report separately RAM space, external storage capacity if applicable, and I/O cost. A solution that saves RAM yet reads/writes too many times can still be slow; a solution that uses extra buffers can reduce I/O operations and improve time.

## 12. Measuring space empirically

Asymptotic analysis indicates the trend as input grows. Empirical measurement helps verify the behavior of a specific program on a specific runtime, machine, and dataset. The two approaches complement each other.

A measurement procedure can be carried out as follows:

1. **Choose the metric to measure.** Distinguish live heap memory in use, peak process memory, object-level allocations, and input/output data size.
2. **Generate datasets of increasing size.** Keep data distribution and structure consistent when comparing.
3. **Measure the baseline.** Record the process memory level before running the algorithm to identify runtime and environment overhead.
4. **Measure the peak during execution.** The measurement tool should record peak memory, because the value at program end may be lower than the peak once temporary regions have been freed.
5. **Repeat and control conditions.** Use the same program version, same configuration, and equivalent data; avoid having other tasks skew measurements.
6. **Compare against predictions.** If \(O(n)\) is predicted, observe whether memory grows nearly linearly as \(n\) increases. If \(O(n^2)\) is predicted, growth is usually noticeably faster.

For example, peak memory usage of a Python program can be measured using the runtime's allocation tracer or the operating system's process memory monitor. These tools have different observation scopes: the runtime allocation tracer may not include all native regions; process RSS metrics may include libraries, the allocator, and memory kept for reuse. When publishing results, state the tool, units, measurement method, and memory scope.

One should not infer complexity from a single run or a single input size. Combine multiple sizes, inspect the growth shape, and explain discrepancies between the theoretical model and actual measurements.

## 13. Procedure for analyzing an algorithm

When asked to "analyze space complexity", you can follow this sequence:

**Step 1 — State the model and size.** Identify what the input is, and whether \(n\), \(V\), \(E\), \(r\), \(c\), or bit count is used to describe size. State assumptions about the size of one element.

**Step 2 — Choose the convention.** State whether auxiliary space or total space is being computed; whether output is counted as auxiliary memory; and whether input may be modified in place.

**Step 3 — List memory regions.** Record data structures, temporary variables, buffers, recursion frames, and intermediate results.

**Step 4 — Compute the size of each region.** For example: an \(n\)-element array is \(O(n)\), an \(n \times n\) matrix is \(O(n^2)\), and a stack of depth \(d\) is \(O(d)\).

**Step 5 — Consider simultaneity.** Sum regions live at the same time; for freed or shared regions, avoid double counting. For parallel processing, consider the number of concurrent tasks.

**Step 6 — Separate the results.** Present input, output, and auxiliary space separately. Only then provide the total if the problem requires it.

**Step 7 — Consider cases and assumptions.** If size depends on execution branches or random choices, distinguish worst-case, average-case, expected, or high-probability bounds.

**Step 8 — Check by intuition and measurement.** Try small sizes, find which structure takes the most memory, and compare against peak measurements when possible.

A good conclusion does not merely write "\(O(n)\)". It explains which memory region grows with \(n\), why that region exists, and what convention is used.

## 14. Common misconceptions

| Misconception | Correct analysis |
|---|---|
| Having two nested loops means space is \(O(n^2)\) | Loop count usually affects time. If only a few variables are used and no result matrix is stored, space can be \(O(1)\). |
| A recursive algorithm only uses local variables so space is \(O(1)\) | All active call frames and maximum depth must be counted. |
| Output is not part of the algorithm's memory | If the algorithm must create and hold results in RAM, the output still consumes memory; it can only be separated into its own category. |
| Total bytes ever allocated equals peak memory | Peak memory depends on the amount of simultaneously live data; freed regions do not necessarily still count as live data. |
| An in-place algorithm uses strictly no extra memory | It may use temporary variables or stack space; the definition of in-place being applied must be stated. |
| Dynamic arrays have capacity larger than logical size so complexity has a different order | With a constant capacity growth factor, capacity still has linear order in the number of elements. |
| Measuring RSS is the same as measuring theoretical auxiliary space | RSS also reflects the runtime, libraries, allocator, and environment; the measurement scope must be defined. |
| \(O(n)\) always means the algorithm truly needs \(\Theta(n)\) | \(O(n)\) is only an upper bound. A lower bound must be proved to conclude \(\Theta(n)\). |

## 15. Comprehensive analysis example

Consider an adjacency-list traversal algorithm to find all vertices reachable from a starting vertex. The algorithm uses:

- A marking array **da_tham** of \(V\) Boolean values.
- A queue holding vertices waiting to be processed, at most \(V\) vertices.
- A list **ket_qua** recording the order of visited vertices.
- The input graph represented by an adjacency list, containing \(V\) vertices and \(E\) edges.

Memory classification:

| Memory region | Size | Classification |
|---|---:|---|
| Adjacency list | \(O(V+E)\) | Input |
| Array **da_tham** | \(O(V)\) | Auxiliary |
| Queue | \(O(V)\) | Auxiliary |
| List **ket_qua** | \(O(V)\) | Output, if returned separately |

Auxiliary space is \(O(V+V)=O(V)\). Output has upper bound \(O(V)\). If the input graph is included, total space has order \(O(V+E)\). If the result list is also used directly as the structure storing visited vertices, do not add those two regions as if they were independent; in that case, describe the shared structure and update the inventory.

This example shows that the same algorithm can be described by three different numbers without contradiction: input \(O(V+E)\), auxiliary \(O(V)\), output \(O(V)\). Each number answers a different question.

## 16. Self-check exercises

### Exercise 1

An algorithm receives an array of \(n\) elements, scans it once, and keeps only a counter variable for the number of positive elements. It returns an integer. State the input, output, and auxiliary space in the word-RAM model.

**Answer:** Input \(\Theta(n)\), output \(O(1)\), auxiliary \(\Theta(1)\). If input is included, the total has order \(\Theta(n)\).

### Exercise 2

An algorithm creates a new \(n \times n\) matrix, then fills each cell by computing from input data. Excluding the input, how much space does the result matrix alone require?

**Answer:** \(\Theta(n^2)\) cells. If the matrix is the returned result, this is output space; if the problem classifies all newly created regions into auxiliary space, state that convention explicitly.

### Exercise 3

A recursive function calls itself with \(n-1\) until \(n=0\). Each call holds only a fixed number of local variables. What is the space order of the stack?

**Answer:** There are at most \(O(n)\) active calls, each frame \(O(1)\), so the stack requires \(O(n)\) space.

### Exercise 4

A program reads a file of \(n\) records, checks each record, and immediately writes qualifying records to another file. It does not retain processed records. If buffers have fixed size, does auxiliary internal memory grow with \(n\)?

**Answer:** No. Auxiliary memory is \(O(1)\) in \(n\), assuming the number and size of buffers are fixed. Input and output file sizes belong to external memory, while the number of reads/writes must be analyzed via I/O cost.

## 17. Key takeaways

When analyzing memory, first clearly identify input data, output results, and additional state created by the algorithm. Auxiliary space usually counts temporary variables, working data structures, buffers, and the recursion stack; input and output are reported separately according to the chosen convention.

Space complexity depends on the amount of data live simultaneously, not merely the number of allocations or loops. For recursion, consider depth; for randomized algorithms, state the type of bound; for parallel processing, consider the state of concurrent tasks; for data outside RAM, separate internal memory and I/O cost. By combining asymptotic reasoning with peak memory measurement, we can evaluate whether an algorithm will continue to perform well as input scale grows.
