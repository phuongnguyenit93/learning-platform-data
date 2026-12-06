# Resources: time, memory, data movement, and operation counts

A correct algorithm can still be unusable in practice if it runs too slowly, occupies too much memory, or must transfer a volume of data exceeding the system's capacity. Therefore, algorithm analysis does not stop at proving the result is correct. We also need to determine which resources the algorithm consumes, how resource usage changes as the input grows, and which computation model is being assumed.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, evaluating algorithms combines asymptotic notation, loop and recurrence analysis, amortized and probabilistic analysis, lower bounds, problem difficulty, parallel computation, I/O cost, and empirical measurement. This lesson builds the foundation for reading and presenting those results: distinguishing time, memory, data movement, and operation counts; knowing how to count them; and understanding why an algorithm can be good in one resource yet expensive in another.

## 1. Four types of resources to track

### 1.1. Computation time

Computation time describes the amount of work the algorithm must perform. In theoretical analysis, we usually do not measure directly in seconds. We count the number of basic steps under a chosen computation model, then express that step count as a function of input size.

Let \(T(n)\) be the number of steps of the algorithm on an input of size \(n\). If each basic step counts as one unit, \(T(n)\) is the number of operations or abstract steps. In practice, running time also depends on the processor, compiler, language, operating system, cache, data, and system load.

Therefore, we must distinguish:

- **Time complexity**: a function describing the number of steps as a function of input size in a model.
- **CPU time**: the time the processor actually spends executing the program.
- **Wall-clock time**: the duration the user waits from start to finish, which may include waiting for I/O, scheduling, and network communication.

An algorithm with few operations that frequently waits for disk or network can have a large wall-clock time. Conversely, an algorithm performing many independent operations can utilize multiple processors and reduce wall-clock time.

### 1.2. Memory

Memory describes the amount of storage space the algorithm needs while running. When analyzing, pay attention to the maximum amount of memory used simultaneously, not just the total number of bytes ever allocated throughout the program.

Common components include:

- Input data kept in memory.
- Auxiliary data structures such as visited arrays, queues, stacks, hash tables, and trees.
- Temporary variables, buffers, and memory regions allocated by the algorithm.
- The function call stack, including information of still-active recursive calls.
- Output data if the algorithm creates and holds the result in memory.

We usually distinguish **total memory** and **auxiliary space**. Total memory counts both the live input and output storage regions. Auxiliary space counts only the extra memory the algorithm needs beyond how the input is stored, and under some conventions also excludes the output storage region. When reporting space complexity, state clearly which convention is used.

For example, an in-place sorting algorithm may need only \(O(1)\) or \(O(\log n)\) auxiliary memory, depending on the algorithm and implementation. A standard merge sort needs \(O(n)\) auxiliary memory to store the merge buffer, in addition to a recursion stack of depth \(O(\log n)\).

### 1.3. Data movement and I/O

Data movement is transferring information between storage levels or computing components. Data can move from disk to RAM, from RAM to CPU cache, between machines over a network, or between processors in a parallel system.

Data movement cost can be measured by:

- The number of bytes or bits read, written, or sent.
- The number of accesses or the number of data blocks transferred.
- The number of messages and communication latency.
- Wait time due to bandwidth or random accesses.

In the block-based I/O model, suppose one transfer can move \(B\) bytes. If the algorithm must read \(N\) bytes sequentially, the minimum number of block transfers is approximately \(\lceil N/B\rceil\). An algorithm reading the same byte volume while jumping randomly across many locations may need many more I/Os because each access may touch a different block.

### 1.4. Operation counts

Operation counts are a way to quantify work at a finer granularity. We can count additions, multiplications, comparisons, assignments, array accesses, swaps, or operations on data structures.

Operation counts are usually the basis for deriving time complexity. However, not every operation has the same cost. Adding two machine integers can be treated as constant in the word-RAM model; adding two integers with millions of bits requires processing more bits. A RAM access and a disk read also have very different costs.

Therefore, when saying “the algorithm performs \(O(n)\) operations”, state which operations count as basic and which model is being used.

## 2. Expressing resources as functions

For input size \(n\), we can describe an algorithm using a group of functions:

| Symbol | Quantity | Question to answer |
|---|---|---|
| \(T(n)\) | Time or step count | How many computational steps are needed? |
| \(S(n)\) | Memory space | What is the maximum simultaneous memory needed? |
| \(Q(n)\) | Number of I/O block transfers | How many data transfers between storage levels are needed? |
| \(C(n)\) | Amount of data transferred | How many bits/bytes need to be read, written, or sent? |
| \(W(n)\) | Total work | What is the total number of operations across all processes in a parallel algorithm? |
| \(D(n)\) | Depth or critical path | How many sequential steps are on the longest dependency chain? |

Not every problem needs all of the above functions. For a small program running on one machine, \(T(n)\) and \(S(n)\) may suffice for basic comparison. For databases, large file processing, or distributed computing, \(Q(n)\), \(C(n)\), and data transfer latency can decide performance.

The notations \(O\), \(\Omega\), \(\Theta\) are used for each resource. For instance, \(T(n)=O(n\log n)\) describes an upper bound on time under the chosen model; \(S(n)=O(n)\) describes an upper bound on memory. Big-O notation by itself does not say whether it is worst-case, average-case, or expected. The analysis type must be stated explicitly.

We typically care about:

- **Best case**: the smallest cost among inputs of the same size.
- **Worst case**: the largest cost among inputs of the same size.
- **Average case**: the average cost over a specified input distribution.
- **Expected cost**: the expectation over the randomness of the algorithm, of the input, or both; one must state which random variable is averaged over.

Amortized analysis answers a different question: for a sequence of operations, how can the total cost be bounded and what is the average cost per operation? An amortized result does not require operations to actually be chosen randomly. Amortized cost should not be confused with average time over a probability distribution.

## 3. Counting operations in loops

Counting operations starts by identifying the basic unit. For a loop, we need to know how many times the loop body runs and how many operations each iteration performs.

### 3.1. Single loop

Consider the pseudocode:

~~~text
count = 0
for i = 0 to n - 1:
    count = count + 1
~~~

The loop body runs exactly \(n\) times. Each iteration performs one addition and one assignment, so the number of operations in the body is \(2n\). Loop initialization and condition checking add only an amount of operations proportional to \(n\) or constant, depending on counting conventions. The total step count is \(\Theta(n)\).

If only the growth order is needed, we do not have to count every comparison and counter increment exactly. We can write \(T(n)=an+b\), with \(a,b\) positive constants, and conclude \(T(n)=\Theta(n)\).

### 3.2. Nested loops

Consider:

~~~text
for i = 0 to n - 1:
    for j = 0 to n - 1:
        process(i, j)
~~~

For each value of \(i\), the inner loop runs \(n\) times; the outer loop has \(n\) values. The total number of calls to process is \(n\cdot n=n^2\), hence time is \(\Theta(n^2)\) if the process operation has constant cost.

Not every nested loop has \(n^2\) iterations. If the inner loop bound depends on the outer variable:

\[
\sum_{i=0}^{n-1} i=\frac{n(n-1)}{2}=\Theta(n^2).
\]

If the inner loop runs \(n-i\) times, the total number of iterations is also:

\[
\sum_{i=0}^{n-1}(n-i)=\frac{n(n+1)}{2}=\Theta(n^2).
\]

Compute the total number of loop-body executions, rather than just counting loop statements.

### 3.3. Loop growing geometrically

Consider:

~~~text
i = 1
while i < n:
    process(i)
    i = 2 * i
~~~

After \(k\) iterations, the value of \(i\) is \(2^k\). The loop stops when \(2^k\ge n\), so the number of iterations is approximately \(\lceil\log_2 n\rceil\). If the loop body has constant cost, time is \(\Theta(\log n)\).

If the loop body has cost \(O(n)\), total time will be \(O(n\log n)\). One must multiply iteration count by per-iteration cost, and never assume that a logarithmic loop always has logarithmic total time.

### 3.4. Loop with varying body cost

Suppose at step \(i\), the algorithm processes \(i\) elements:

~~~text
for i = 1 to n:
    process i items
~~~

Total work is:

\[
T(n)=\sum_{i=1}^{n} \Theta(i)=\Theta(n^2).
\]

In the general case, if a loop has \(n\) iterations and the cost of the \(i\)-th iteration is \(f(i)\), we need to analyze:

\[
T(n)=\sum_{i=1}^{n} f(i).
\]

This perspective is useful for algorithms whose data changes per iteration, such as inserting elements into a sorted array or traversing adjacency lists of varying lengths.

## 4. Counting work in recursive algorithms

For recursive algorithms, the number of operations is often described by a recurrence relation. A recurrence relation expresses the cost of the current call and the cost of subcalls.

For example, an algorithm that splits an array into two halves, sorts each half, and merges the two results can be described by:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d,
\]

where \(cn\) is the merge cost and \(d\) is the base cost. The result is:

\[
T(n)=\Theta(n\log n).
\]

We can understand this result using a recursion tree. At each level, the total size of the segments to merge is \(n\), so the cost per level is \(\Theta(n)\). The number of halving levels is \(\Theta(\log n)\). The total cost is \(\Theta(n\log n)\).

Recursive time and memory are two distinct resources. In the example above, active calls lie along one branch of the recursion tree, so stack depth is \(O(\log n)\). The auxiliary array for merging needs \(O(n)\) cells. Thus overall auxiliary memory is \(O(n)\), even though the recursion stack occupies only \(O(\log n)\).

When analyzing recursion, identify separately:

1. Number of subcalls and subproblem sizes.
2. Non-recursive cost per call.
3. Total work across all calls.
4. Number of simultaneous calls remaining on the stack.
5. Auxiliary memory regions retained while subcalls execute.

Total call count can be large while stack depth is small. Conversely, linear recursion may make only \(O(n)\) calls yet hold \(O(n)\) stack frames simultaneously.

## 5. Analyzing memory by time of usage

To calculate memory, identify the storage regions existing simultaneously during runtime. If multiple regions are allocated and freed before the next region appears, one does not necessarily sum the capacities of all those regions to compute peak memory.

### 5.1. Arrays and data structures

An array with \(n\) elements, each using \(w\) bits, occupies:

\[
S(n)=\Theta(nw)\text{ bits}.
\]

If \(w\) is a model constant, we usually write \(\Theta(n)\) machine words. An \(r\times c\) matrix with \(w\)-bit elements needs \(\Theta(rcw)\) bits. A linked list or hash table also needs space for pointers, keys, control metadata, and possibly slack capacity; practical analysis should count these parts if they are significant.

### 5.2. Auxiliary memory and output

Suppose an algorithm takes an input array of \(n\) elements and creates a new result array also of \(n\) elements. If counting both input and output, total data memory is \(\Theta(n)\). If the input is provided beforehand and we measure only auxiliary memory, the result array may be counted separately as output space; the convention must be stated clearly.

An algorithm modifying the array in place may need only a few temporary variables, i.e., \(O(1)\) auxiliary memory. However, if the algorithm needs a recursion stack of depth \(n\), auxiliary memory can still be \(O(n)\), even without creating an auxiliary array.

### 5.3. Peak memory and object lifetimes

Let \(M(t)\) be the amount of memory held at time \(t\). Peak memory is:

\[
S_{\max}=\max_t M(t).
\]

This is the appropriate quantity for evaluating the risk of exceeding memory limits. The total amount of memory allocated across all times can be much larger than \(S_{\max}\), especially in programs creating and freeing many objects sequentially.

In languages with garbage collection, the time memory is reclaimed may not coincide immediately with when an object loses references. Therefore, the actual process byte count can be higher than the live data size according to algorithm analysis.

## 6. Counting data movement and I/O cost

An algorithm may perform few operations yet run slowly because data must move extensively. This often happens when data is larger than RAM, when memory accesses are non-contiguous, or when processors must exchange data over a network.

### 6.1. Block-based I/O model

Suppose the system transfers data in blocks of \(B\) bytes. One sequential scan through \(N\) bytes needs approximately:

\[
Q(N)=\left\lceil\frac{N}{B}\right\rceil
\]

block reads. If the algorithm re-reads the same region multiple times, the transfer count can increase. If random accesses hit many different blocks, I/O cost can also be high even if the total useful bytes used is not large.

Some external-memory sorting algorithms are designed to reduce the number of block reads and writes, because the cost of moving data between disk and RAM can exceed the cost of comparisons in RAM.

### 6.2. Latency and bandwidth

In network or inter-processor communication, total transfer time usually depends on both message count and message size. A simple model for a message of \(M\) bytes is:

\[
T_{\text{message}}\approx \alpha+\beta M,
\]

where \(\alpha\) represents fixed latency to initiate a transfer, and \(\beta\) is transfer time per byte (inverse of effective bandwidth). This model shows that many small messages can be slow because latency is paid many times, whereas batching data into fewer larger messages can reduce startup overhead.

This is an approximate model. Network congestion, resource contention, protocols, packet sizes, and topology can cause actual times to differ.

### 6.3. Sequential access and random access

Sequential reading makes good use of spatial locality: after fetching a block, the program usually uses multiple nearby elements. Random access can cause many block loads and degrade cache effectiveness.

When analyzing large data, describe both data volume and access pattern. Saying only “read \(N\) elements” may not suffice to predict the number of block transfers.

## 7. Resources in parallel computation

In parallel algorithms, total operation count and completion time are no longer the same quantity. We typically use:

- **Work \(W(n)\)**: total number of operations performed by all processors.
- **Span \(D(n)\)**: number of steps on the longest dependency path, i.e., the length of the chain of work that must execute sequentially.
- **\(P\)**: number of available processors.
- **Communication**: data that must be exchanged between processors or between machines.

An ideal lower bound for parallel running time is:

\[
T_P(n)\ge \max\left(\frac{W(n)}{P},D(n)\right).
\]

The \(W/P\) term reflects the limit of evenly dividing total work across \(P\) processors; the \(D\) term reflects the dependent portion that cannot run in parallel. In practice there are also scheduling, synchronization, task creation, memory contention, and data transfer overheads, so time is usually larger than the ideal bound.

For example, if an algorithm has \(W(n)=\Theta(n^2)\) and \(D(n)=\Theta(n)\), increasing processor count can reduce time until limited by the critical path or by communication cost. If processors must continually send data to one another, bandwidth and latency can become bottlenecks.

Therefore, a parallel algorithm cannot be evaluated by operation count alone. One must consider work, span, memory, and communication simultaneously.

## 8. Synthesis example: matrix-vector multiplication

Given an \(n\times n\) square matrix \(A\) and an \(n\)-element vector \(x\), compute \(y=A x\). The direct algorithm:

~~~text
for i = 0 to n - 1:
    sum = 0
    for j = 0 to n - 1:
        sum = sum + A[i][j] * x[j]
    y[i] = sum
~~~

Assume each multiplication and addition on an element has constant cost in the word model.

**Time and operation count.** The inner loop executes \(n\) times for each row, and there are \(n\) rows. The algorithm performs \(n^2\) multiplications and approximately \(n^2\) additions. Hence:

\[
T(n)=\Theta(n^2).
\]

**Memory.** If the input matrix and vector are already allocated, the algorithm only needs a sum variable and loop indices to compute each element. Auxiliary memory excluding the output is \(O(1)\). Result vector \(y\) needs \(O(n)\) elements. If counting input and output and assuming each element has fixed size, total data volume is \(\Theta(n^2)\).

**Amount of data accessed.** Each matrix element is read once, meaning \(n^2\) reads of matrix elements. Vector \(x\) is referenced \(n^2\) times per the pseudocode. If the vector is small enough to stay in cache, subsequent references may not need re-reading from RAM; otherwise, actual transfer cost can be higher. The result has \(n\) elements to write.

**I/O.** If the matrix is stored row-by-row contiguously, traversing \(A[i][0],\ldots,A[i][n-1]\) is sequential within each row. With blocks containing \(B\) bytes, reading the matrix has a scan bound of roughly \(\Theta(n^2w/B)\) blocks if each element occupies \(w\) bytes and blocks are fully utilized. Actual block count also depends on alignment, block size, cache, and how the vector is stored.

This example shows that an analysis result should separate time, auxiliary memory, output, and data movement. A single \(O(n^2)\) number does not describe the algorithm's full behavior.

## 9. Empirical measurement of resources

Asymptotic analysis shows trends as input size grows large. Empirical measurement shows how a specific program behaves on specific hardware and data. The two approaches complement each other.

When measuring, do so in a controlled manner:

1. **Verify correctness first.** A fast program returning wrong results is not a valid solution.
2. **Choose multiple input sizes.** Use an increasing sequence of sizes to observe growth rate, do not measure only one case.
3. **Isolate what is measured.** If the goal is to measure the algorithm, separate file reading, parsing, preprocessing, and computation time.
4. **Repeat measurements.** Run multiple times under similar conditions; use median or suitable statistics to reduce the impact of random fluctuations.
5. **Control the environment.** Record CPU, RAM, OS, compiler version, optimization flags, and significant background processes.
6. **Measure the right resource type.** Wall-clock time, CPU, peak memory, bytes read/written, and message counts are different metrics.
7. **Report the input too.** Record size, data distribution, data structure, and how test data is generated.

When doubling input size, an ideal linear algorithm sees time nearly double, while a quadratic algorithm may increase nearly fourfold. This is only an empirical indicator, not proof of complexity. At small sizes, startup overhead and constants can obscure the trend; at large sizes, cache, paging, or I/O limits can alter the curve.

A useful empirical report should state the measurement method, environment, repetition count, aggregation method, and factors that might affect results. One should never present just a running time without describing the input and measurement conditions.

## 10. Trade-offs among resource types

Optimizing one resource often changes another:

- Storing a lookup table can increase memory yet reduce repeated computations.
- Using an in-place algorithm can reduce auxiliary memory yet make code more complex or increase element moves.
- Compressing data reduces storage and transfer volume, yet requires extra operations to compress and decompress.
- Preprocessing can cost initial time and memory yet help many subsequent queries answer faster.
- Increasing processor count can reduce computation time yet increase synchronization and data transfer costs.

Therefore, the “best algorithm” depends on the practical constraints of the problem. If memory is very limited, we may prefer a low-space algorithm. If data resides on disk, reducing I/O may matter more than saving a few additions. If the system needs fast response, worst-case time or tail latency may matter more than average throughput.

A well-evaluated algorithm must satisfy correctness first, then compare the resources relevant to requirements. One should not optimize one number while ignoring the system's most critical constraint.

## 11. Common errors when analyzing resources

- **Equating operation counts with real seconds.** Step count is a result in the model; running time also depends on environment and per-step cost.
- **Omitting the computation model.** A big-integer operation, a RAM access, and a disk read do not have the same cost.
- **Counting only statements.** One must compute how many times each statement executes and the cost of the loop body.
- **Confusing total memory with auxiliary memory.** State clearly whether input, output, and recursion stack are included.
- **Summing all allocated memory regions.** Peak memory depends on regions existing simultaneously.
- **Ignoring I/O.** Reading and writing large data can dominate time even if CPU operation count is low.
- **Evaluating parallelism only by processor count.** Work, span, communication, and synchronization all affect time.
- **Confusing amortization with probabilistic expectation.** Amortization bounds total cost of a sequence of operations; expectation depends on a specified probability model.
- **Concluding complexity from a single benchmark.** Combine theoretical analysis with multiple controlled measurements.

## 12. Process for writing a resource analysis

When presenting the analysis of an algorithm, you can use the following sequence:

1. Identify input size and necessary structural parameters.
2. State the computation model and the unit of basic operation.
3. Count operations via loops, sums, recurrence relations, or appropriate reasoning.
4. Derive the time function and state clearly which case is considered.
5. Identify memory regions held simultaneously, then compute peak memory and auxiliary memory per the chosen convention.
6. If data is large or distributed, compute I/O count, byte volume, and communication cost.
7. For parallel algorithms, present work, span, and data movement costs.
8. If benchmarks exist, describe the environment and measurement method to compare against analysis.

Not every problem needs a long section for every resource. Focus on the resources that actually dominate the problem, while always stating assumptions so the reader knows the limits of the conclusion.

## 13. Self-check

**Question 1.** A loop runs \(n\) times, each time performing 3 basic operations. What is the time complexity?

**Answer:** Total operations are \(3n\), so time is \(\Theta(n)\) in the model where each operation has constant cost.

**Question 2.** An algorithm uses an auxiliary array of \(n\) elements and a recursion stack of depth \(\log n\). What order is auxiliary memory?

**Answer:** \(O(n+\log n)=O(n)\), because the auxiliary array dominates.

**Question 3.** A program reads \(N\) bytes sequentially, with each I/O block containing \(B\) bytes. What order is the number of block reads?

**Answer:** Approximately \(\lceil N/B\rceil\), or \(O(N/B+1)\) block transfers in the block-based I/O model.

**Question 4.** In a parallel algorithm, why can increasing processor count not make time smaller than span?

**Answer:** Steps on the longest dependency path must execute in order. Even with many processors, this dependency chain still needs at least \(D(n)\) steps.

**Question 5.** Is amortized analysis synonymous with taking average time on random inputs?

**Answer:** No. Amortized analysis bounds the total cost of a sequence of operations and derives the amortized cost per operation. It does not need to assume a probability distribution for inputs.

**Question 6.** Why can an algorithm with \(O(n)\) operations still run slowly when data is large?

**Answer:** Each operation may not have constant cost in the real model; the algorithm can also be limited by memory, I/O, random accesses, or network communication.

---

When evaluating an algorithm, state clearly whether you are measuring time, memory, operation count, or data movement. Count accurately according to the model, distinguish memory regions and data transfers, and express results using asymptotic functions. This approach creates a foundation for comparing algorithms, explaining measurement results, and choosing a solution suited to system scale and constraints.
