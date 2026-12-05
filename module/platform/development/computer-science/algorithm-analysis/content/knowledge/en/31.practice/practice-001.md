# Workflow for reading code, identifying parameters, and selecting a cost model

Complexity analysis of a program begins with code and ends with an explainable mathematical model. We need to understand what the program actually does, identify which input sizes dominate the work, count the meaningful operations, and then choose a cost model suited to the execution environment. Skipping a step easily leads to wrong results: taking line count as running time, using only n even when the input has multiple dimensions, assuming every operation costs O(1), or applying the RAM model to an I/O-bound algorithm.

A good workflow does not just produce a notation like O(n log n). It also states clearly what n is, which parameters are kept independent, which input case is being considered, which operations are counted, which memory is measured, and which assumptions make the conclusion valid. The same piece of code may have multiple valid models: RAM time, bit complexity, number of block reads, work and span in a parallel environment, or empirical time on a specific configuration.

This lesson builds a code-reading workflow applicable to loops, recursion, data structures, and data-processing programs. We will move from semantics and input parameters to operation counting, then choose among the RAM, bit, I/O, amortized, probabilistic, or parallel models. The examples illustrate how to analyze a single scan, nested loops, two pointers, sort-then-query, BFS, and recursive algorithms.

In module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, we analyze correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; at the same time, we examine lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Capstone Practice** chapter and focuses on the workflow for reading code, identifying parameters, and selecting a cost model.

After this lesson, you can:

- Read code along control flow and data flow before counting operations.
- State the input, output, validity conditions, and invariants to maintain.
- Identify one or more size parameters such as n, m, V, E, q, or bit count.
- Distinguish data size, numeric value, and their representation length.
- Count the number of executions of loops, function calls, and data structure operations.
- Analyze nested loops, dependent loops, and loops with stopping conditions.
- Formulate recurrence relations for recursive calls and determine stack depth.
- Choose the RAM, bit, I/O, amortized, probabilistic, or parallel model according to the question.
- Analyze time, auxiliary space, and data transfer volume separately.
- Verify results using upper bounds, lower bounds, and appropriate empirical measurement.

## 1. General workflow: from code to model

An analysis workflow can be divided into eight steps. These steps are not mechanical procedures; they help ensure the conclusion ties to the right program and the right question.

1. Identify the program's task and input/output contract.
2. Identify the parameters representing data size and structure.
3. Read the control flow: conditions, loops, recursion, branches, and early exits.
4. Read the data flow: which variables change, which structures are accessed, which data is copied.
5. Choose elementary operations and a cost model.
6. Formulate counting expressions or recurrence relations for time and space.
7. Simplify asymptotically, stating the cases and assumptions.
8. Verify with bounds, boundary examples, and experiments if needed.

### 1.1. Answer questions before counting

Before checking how many times a loop runs, answer:
- What problem does the program solve?
- What form does the input take?
- What output needs to be produced?
- What validity conditions are assumed?
- Can the program terminate early?
- Is any state retained across multiple calls?
- Are we analyzing a single run, a sequence of operations, or the entire data lifecycle?

For example, a search function might be called once on a sorted array, or called one million times after the program has to build an index. The two situations have different total costs.

### 1.2. Do not start with line count

Line count does not measure the amount of work:
- One line can call an O(n log n) sorting function.
- One line can traverse an entire graph.
- One expression can multiply two very large integers.
- One short loop can execute millions of times.
- One file-write line can wait on a storage device.

The unit of analysis is operations and their dependencies, not line count.

### 1.3. Separate correctness from cost

First, we need to understand whether the program performs its task correctly. Only then do we analyze the cost of the execution paths.

An incorrect program can run very fast. A correct program can have high complexity. Both questions must be checked separately, even though proving correctness often provides useful invariants for analysis.

## 2. Reading the contract and semantics of the code

### 2.1. Input and output

Record:
- Types and number of input objects.
- Valid value domain.
- Whether empty input is allowed.
- Whether duplicate elements are allowed.
- Whether an existing order is present.
- Whether the output size depends on the input.
- Whether there are requirements for stability, exactness, or specific ordering.

For example, for a graph G=(V,E), the size is not only the number of vertices V but also the number of edges E. An algorithm traversing adjacency lists usually depends on both.

### 2.2. Preprocessing conditions

A function may assume data is already sorted, the graph is already validated, or an index is already built. Identify where that condition is guaranteed.

If a function is only called after preprocessing, we can analyze separately:
- Preprocessing cost.
- Per-call cost.
- Total cost when called q times.

Do not silently ignore preprocessing if it is performed within the same application workflow.

### 2.3. Invariants and state

Invariants help understand operation counts:
- The left pointer is always less than or equal to the right pointer.
- The BFS queue contains vertices discovered but not yet processed.
- A heap always satisfies the heap property.
- The processed array has a sorted prefix.
- A counter variable always equals the number of elements satisfying the condition.

Invariants also help prove that a loop makes progress and does not run infinitely.

### 2.4. Side effects

Record operations such as:
- Allocating or freeing memory.
- Copying arrays or strings.
- Reading/writing files.
- Network access.
- Locks and synchronization.
- Updating data structures.
- Calling external libraries.

Side effects can determine the cost model. A library function call is not automatically O(1); we need to know its contract or analyze its implementation if it matters.

## 3. Identifying size parameters

Parameters are quantities that describe the scale of the input or work. A problem may require multiple independent parameters.

### 3.1. Common parameters

| Problem or structure | Suggested parameter | Meaning |
|---|---|---|
| Array, list | n | Number of elements |
| Two strings | n, m | Length of each string |
| Matrix | r, c | Number of rows and columns |
| Graph | V, E | Number of vertices and edges |
| Tree | n, h | Number of nodes and height |
| Queries on a structure | n, q | Data size and number of queries |
| Hash table | n, capacity, load factor | Number of keys, capacity, and load factor |
| Large integer | b or L | Number of bits or digits |
| Text | N, alphabet | Length and alphabet size |
| Parallel task | W, S, P | Work, span, and number of processors |
| External-memory processing | N, B, M | Number of elements, block size, and internal memory |

Do not force every problem into a single parameter n if doing so loses important information.

### 3.2. One parameter or multiple parameters?

Suppose an algorithm compares two arrays of lengths n and m. The time might be:

\[
T(n,m)=O(n+m)
\]

If we simply set N=n+m, we could write O(N), but the two-parameter expression clearly shows the contribution of each array.

For graphs, O(V+E) expresses cost growing with both vertices and edges. Writing O(V²) may be a valid bound in a simple graph because E=O(V²), but it can be too loose for sparse graphs.

### 3.3. Independent parameters and relationships between them

Record structural relationships:
- A simple graph has E=O(V²).
- A tree with n nodes has exactly n−1 edges if it is a nonempty tree.
- An array of n elements where each element has variable length may require an additional parameter L.
- A string of N characters may have an alphabet of size \(\sigma\).

If simplifying using relationships between parameters, state that assumption explicitly.

### 3.4. Numeric value is not synonymous with representation size

A variable x with a very large value is not necessarily stored in a fixed machine word. In an arbitrary-precision integer model, cost depends on the number of bits:

\[
b=\lceil\log_2(|x|+1)\rceil
\]

Reading or adding two b-bit numbers has cost growing with b in the bit model. If we treat all arithmetic operations as O(1), we are using a word-RAM assumption with bounded word size, not a general bit model.

### 3.5. Output also has size

If an algorithm must print or generate k elements, merely writing the output requires at least \(\Omega(k)\) operations in the standard sequential computation model. Never report a time smaller than the cost required to emit the result without explaining that the output is represented implicitly or deferred.

## 4. Reading control flow

After identifying parameters, trace every possible execution path.

### 4.1. Sequential statements

If two blocks A and B run sequentially, the total time is:

\[
T(n)=T_A(n)+T_B(n)
\]

In asymptotic notation, if both are nonnegative:

\[
O(f(n))+O(g(n))=O(f(n)+g(n))
\]

For common growth functions, the largest term usually dominates, but independent parameters must be kept if they cannot be compared.

### 4.2. Conditional branches

For an if/else structure, analyze the branches:
- Best-case may take the cheap branch.
- Worst-case takes the branch with the largest possible cost.
- Average-case requires a probability distribution for each branch.

If the condition only reads one element, the check cost may be O(1) in the RAM model. However, if the condition compares two strings or two large integers, the cost may depend on their length.

### 4.3. Early exit

Statements like break, return, or exception can cause the number of loop iterations to vary with the input.

For example, finding the first element satisfying a condition:
- Best-case: the first element satisfies it, checking only one element.
- Worst-case: no element satisfies it, checking all n elements.
- Average-case: depends on probability and the position of the first satisfying element.

One cannot assign a single number without stating the case.

### 4.4. Data-dependent loops

A while loop has a condition based on changing values. Identify:
- Where the control variable starts.
- How each iteration changes the variable.
- Which quantity moves closer to the stopping condition.
- Whether the number of iterations can be proved bounded.
- Whether there is any non-terminating case.

A loop without a proven measure of progress may not have a finite time bound.

## 5. Counting elementary operations

### 5.1. Choosing the counting unit

In a simple RAM model, we can count:
- Assignments.
- Additions, subtractions, multiplications, divisions.
- Comparisons.
- Array element accesses.
- Variable reads/writes.
- Jumps and condition checks.

It is not necessary to count every machine instruction. Choose a consistent set of operations sufficient to analyze the order of growth.

### 5.2. Constant cost

If a statement performs a fixed number of operations independent of n, its cost is O(1) in the model being used.

For example, accessing A[i] is O(1) in the RAM model when i is a machine-word index and the array supports random access. If A is a linked list, accessing the i-th element can be O(i).

### 5.3. Exact counting functions

We can write:

\[
T(n)=c_0+c_1n
\]

or:

\[
T(n)=c_0+c_1n+c_2n^2
\]

The constants depend on the cost of individual operations. When only the asymptotic order is needed, we simplify to O(n) or O(n²). When benchmarking and comparing practical constants, the coefficients may still matter.

### 5.4. Library costs

Do not treat a library function as an O(1) black box if it processes a dataset. For example:
- Sort is usually O(n log n) depending on the comparison model and specific library.
- Copying an n-element array is O(n).
- Hash table lookup is usually expected O(1), but worst-case can be O(n).
- String concatenation may copy the entire current string.

If the library provides a formal guarantee, use that guarantee and state its conditions clearly.

## 6. Analyzing single loops

### 6.1. Loop running n times

    count = 0
    for i = 0 to n - 1:
        count = count + 1

Each iteration has constant cost. There are n iterations, so:

\[
T(n)=c_0+c_1n=\Theta(n)
\]

### 6.2. Fixed step size

    for i = 0; i < n; i += 3:
        process(i)

The number of iterations is approximately n/3, therefore:

\[
T(n)=\Theta(n)
\]

The factor 1/3 is absorbed in Theta notation.

### 6.3. Geometric step size

    i = 1
    while i < n:
        process(i)
        i = 2 * i

After k iterations, i=2^k. It stops when \(2^k\geq n\), so k is approximately \(\log_2 n\):

\[
T(n)=\Theta(\log n)
\]

### 6.4. Decrementing by one

    i = n
    while i > 0:
        process(i)
        i = i - 1

The loop runs n times:

\[
T(n)=\Theta(n)
\]

### 6.5. Halving each iteration

    while n > 1:
        n = floor(n / 2)

After k iterations, the size is approximately n/2^k. It stops when n/2^k≤1, hence k=Theta(log n).

### 6.6. Do not look only at the update expression

If a loop updates i=i+1 but the condition depends on data, the iteration count is not necessarily n. For instance, linear search can return early; a while loop traversing a list may depend on the actual number of nodes. Identify which variable controls the stopping condition.

## 7. Analyzing nested loops

### 7.1. Two independent loops

    for i = 1 to n:
        for j = 1 to n:
            work()

The inner loop runs n times for each i, and the outer loop has n values:

\[
T(n)=n\cdot n=\Theta(n^2)
\]

### 7.2. Bound depending on i

    for i = 1 to n:
        for j = 1 to i:
            work()

Total number of executions:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

Do not count the inner loop as always running n times; the actual bound depends on i.

### 7.3. Reverse triangular domain

    for i = 1 to n:
        for j = i to n:
            work()

Total count:

\[
T(n)=\sum_{i=1}^{n}(n-i+1)
=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

The two loops have different bounds yet the same order.

### 7.4. Three nested loops

If each loop runs n times independently, the total operation count is n³, hence Theta(n³). If the bounds depend on one another, we must set up a triple sum instead of multiplying n³ mechanically.

### 7.5. Logarithmic inner loop

    for i = 1 to n:
        j = 1
        while j < n:
            work()
            j = 2 * j

The outer loop has n iterations, and each iteration of the inner loop has Theta(log n) iterations:

\[
T(n)=\Theta(n\log n)
\]

### 7.6. Add or multiply?

Sequential blocks generally add their costs. Nested loops generally multiply iteration counts if the counts are independent; if bounds depend on each other, use summation. These are two different counting rules.

## 8. Two-pointer loops and total step analysis

A piece of code with two loops or two pointers is not necessarily O(n²).

### 8.1. Each pointer moves only forward

    left = 0
    right = n - 1

    while left < right:
        if condition(left, right):
            left = left + 1
        else:
            right = right - 1

Each iteration advances or retreats at least one pointer toward the other. left increases at most n times; right decreases at most n times. The total number of shifts is bounded by O(n), so the while loop is O(n), assuming condition has O(1) cost.

### 8.2. Proof via a simple potential

Set the distance:

\[
\Phi=right-left
\]

Each iteration decreases \(\Phi\) by at least 1. Initially \(\Phi\leq n-1\), and \(\Phi\) is nonnegative. Thus the number of iterations does not exceed n−1.

### 8.3. Crucial condition

If an iteration does not move either pointer, the above argument no longer holds. One must verify that every branch reduces the distance or has a similar progress quantity.

### 8.4. Multi-pass analysis

An algorithm with three sequential passes over an array is still O(n), because the sum is 3n. Do not multiply to n³ just because three loops appear in the code.

## 9. Loops with complex stopping conditions

### 9.1. Sequential search

    for i = 0 to n - 1:
        if A[i] == target:
            return i
    return NOT_FOUND

- Best-case: Theta(1).
- Worst-case: Theta(n).
- Average-case: depends on the probability of the target appearing and its position.

If the target is equally likely to appear at each position and is guaranteed to exist, the expected number of checks is (n+1)/2, which is still Theta(n).

### 9.2. Value-decrementing while loop

    while x > 0:
        x = x - 1

The iteration count depends on the numeric value x, not the representation length of x. If x is input with b bits, its value can be up to roughly 2^b, so the iteration count can be Theta(2^b). This example shows why value and bit-length input size must be distinguished.

### 9.3. Constant-dividing while loop

    while x > 1:
        x = floor(x / 2)

The iteration count is Theta(log x), equivalent to O(b) if x has b bits.

### 9.4. Proving loop termination

Find a nonnegative integer quantity:
- Strictly decreasing on each iteration.
- With a bounded initial value.
- That cannot decrease infinitely.

This quantity both proves termination and bounds the number of iterations.

## 10. Reading function calls and data structures

### 10.1. Helper functions

When encountering a helper call:
1. Identify the helper's input.
2. Find the cost in terms of parameter sizes.
3. Determine how many times the helper is called.
4. Add or multiply costs according to the call structure.

If a helper is called n times and each call takes O(log n), the total can be O(n log n).

### 10.2. Arrays and linked lists

| Operation | Random-access array | Linked list |
|---|---:|---:|
| Read element by index | O(1) | O(n) if traversing from head |
| Full traversal | O(n) | O(n) |
| Insert at head | Can be O(n) if shifting required | O(1) given head node |
| Insert at tail | O(1) amortized for dynamic array | O(1) if tail pointer maintained |
| Search by value | O(n) | O(n) |

One cannot analyze an access statement from syntax alone; one must know the data structure.

### 10.3. Search trees

For a binary search tree:
- If the tree is balanced, height is O(log n).
- If the tree degenerates into a path, height is O(n).
- Search, insertion, and deletion usually depend on height.

If the structure is self-balancing and guarantees logarithmic height, that bound can be used. For an unbalanced binary tree, worst-case is not O(log n).

### 10.4. Hash table

Lookup or insertion in a hash table usually has expected O(1) time under suitable hash-function and key-distribution assumptions. Worst-case can be O(n) if many keys fall into the same bucket or collision resolution degenerates.

One must state explicitly whether expected-time or worst-case is being used.

### 10.5. Heap

On a binary heap with n elements:
- Peeking the max/min element at the root is usually O(1).
- Inserting an element is O(log n).
- Extracting the root and restoring the heap is O(log n).
- Building a heap from an array can be O(n), not necessarily O(n log n).

One should not infer build-heap cost by multiplying n by the insertion cost if the build algorithm uses bottom-up heapification.

## 11. Analyzing recursion via recurrence relations

### 11.1. Identifying calls

For each recursive call, record:
- How many child calls are made?
- What is the size of each call?
- What work occurs outside child calls?
- What is the stopping condition?
- Are there branches not called depending on data?

Example:

    function solve(n):
        if n <= 1:
            return constant
        a = solve(floor(n / 2))
        b = solve(ceil(n / 2))
        combine(a, b, n)

If combine takes Theta(n), we get the form:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n)
\]

### 11.2. Single call decrementing by one

    function f(n):
        if n <= 0:
            return
        f(n - 1)
        work()

Recurrence:

\[
T(n)=T(n-1)+\Theta(1)
\]

There are n levels, so T(n)=Theta(n). Stack depth is also Theta(n).

### 11.3. Single halving call

    function search(A, low, high):
        if low > high:
            return NOT_FOUND
        mid = floor((low + high) / 2)
        if A[mid] == target:
            return mid
        if target < A[mid]:
            return search(A, low, mid - 1)
        return search(A, mid + 1, high)

Each step keeps one half of the search range and performs constant work:

\[
T(n)=T(n/2)+\Theta(1)
\]

This yields T(n)=Theta(log n). Stack depth is also Theta(log n).

### 11.4. Two halving calls

If there are two calls of size n/2 and non-recursive work Theta(n):

\[
T(n)=2T(n/2)+\Theta(n)
\]

Under standard assumptions, the solution is Theta(n log n). Base cases and rounding must be checked when applying to arbitrary n.

### 11.5. Recursion tree

The tree helps count:
- Cost per node.
- Number of nodes at each level.
- Total cost per level.
- Number of levels.
- Leaf cost.

After making a guess, it can be proved using a fitting theorem or substitution/induction.

### 11.6. Depth does not equal total number of calls

A recursion tree can have logarithmic depth while having linear or larger number of nodes. Depth mainly helps analyze stack space; total work must count all nodes and the work at each node.

## 12. Selecting the RAM cost model

The simple RAM model assumes basic operations on machine words have constant cost.

### 12.1. When to use RAM?

Suitable when:
- Data fits in main memory.
- Values fit within machine words.
- Basic operations are considered O(1).
- The goal is to compare operation counts by data size.

### 12.2. Assumptions that must be stated

A RAM analysis usually assumes:
- Accessing a memory cell by address is O(1).
- Addition, comparison, and word operations are O(1).
- The number of memory cells and indices lie within representable ranges.
- The model does not describe cache, TLB, or bandwidth details.

This is a useful abstraction, not a complete description of a CPU.

### 12.3. When RAM is not enough

If a program manipulates arbitrary-precision integers, files larger than RAM, or data-transfer cost is the bottleneck, a bit or I/O model is needed in addition.

If the program runs in parallel, sequential RAM does not indicate how many workers can be exploited or the synchronization cost.

## 13. Selecting the bit complexity model

### 13.1. Representation length

For an integer x, the input size relates to bit count:

\[
b=\Theta(\log(|x|+1))
\]

If x has b bits, adding two numbers may require O(b) bit operations in the bit model; standard multiplication may require O(b²), while faster algorithms have different bounds.

### 13.2. Example of a value-based loop

    for i = 1 to x:
        constant_work()

If x is binary-encoded with b bits, the loop can run up to 2^b times. Polynomial time in the value x does not mean polynomial time in the input length b.

### 13.3. Large integers in arithmetic algorithms

When multiplying two large numbers, one should not automatically count each multiplication as O(1). If each number has b bits, the cost depends on the multiplication algorithm and can dominate the entire recurrence.

### 13.4. Pseudopolynomial time

An algorithm whose running time is polynomial in an integer's value yet exponential in its bit length may be pseudopolynomial. For example, a dynamic programming algorithm taking O(nW) time where W is a capacity value may not be polynomial in the bit count log W.

When reading a complexity result, verify whether the parameter is a numeric value or a representation size.

## 14. Selecting the I/O and external-memory model

### 14.1. When data does not fit in RAM

For very large datasets, block transfer time between external storage and RAM can dominate CPU operation counts.

A commonly used external-memory model:
- N: number of data elements.
- B: number of elements in an I/O block.
- M: internal memory capacity measured in elements.

### 14.2. Counting I/O blocks

Instead of counting only comparisons, count block reads/writes. A sequential scan of N elements may require Theta(N/B) block transfers in the idealized model.

### 14.3. External sorting example

External sorting typically uses passes:
1. Read chunks of data that fit in RAM and sort them into runs.
2. Write the runs out to external storage.
3. Merge multiple runs block-by-block.
4. Repeat until one final run remains.

The I/O cost depends on N, B, M, and the number of merge passes. An I/O bound cannot be inferred solely from CPU comparison counts.

### 14.4. Distinguishing logical reads and physical reads

A read in code does not necessarily cause a device read:
- Data may reside in the page cache.
- Buffers may coalesce multiple requests.
- The runtime may perform read-ahead.
- The system may execute asynchronous I/O.

Specify the model or measure at the right layer of interest.

## 15. Memory and space analysis

Time and space are two distinct quantities. Reading code requires identifying which data exists simultaneously.

### 15.1. Input space and auxiliary space

- Input space: memory used to store the input.
- Auxiliary space: extra memory used by the algorithm beyond the input, according to problem convention.
- Output space: memory required to store the result.

Some references fold output into auxiliary space; state the convention when reporting.

### 15.2. Counting structures

Record sizes:
- Auxiliary array of n elements: O(n).
- Visited table over V vertices: O(V).
- Adjacency list: O(V+E).
- Hash table of n keys: O(n) expected capacity or by configuration.
- Recursion stack of depth h: O(h) frames, if each frame uses constant space.

### 15.3. Peak memory

If a program allocates, holds, and frees data over time, total bytes allocated does not equal simultaneous peak memory.

Peak memory depends on the set of objects alive at the same time. Two arrays of size n used sequentially may need O(n) peak memory; if both exist simultaneously, they may need around 2n elements, still O(n) but with a different constant.

### 15.4. Recursion and stack

Recursion depth h with O(1) frames gives O(h) stack space. If each frame holds an array whose size depends on n, total stack space must sum the sizes of live frames.

Do not take total call count as stack space; many calls may have already finished before another branch is processed.

### 15.5. Copying and allocation

An expression creating a full array copy can cost O(n) time and O(n) memory. A seemingly short function call can still trigger an implicit copy if the language or API passes by value.

## 16. Amortization and sequences of operations

An individual operation can be expensive while a sequence of operations has low average cost.

### 16.1. Dynamic arrays

When an array is full, expanding capacity and copying n elements can cost O(n) for a single append. However, if capacity grows by a fixed factor greater than 1, the total copy cost across m operations is O(m).

Therefore, append has O(1) amortized cost, even though an individual operation can still be O(n).

### 16.2. Three ways of amortized analysis

- Aggregate method: compute the total cost of m operations and divide by m.
- Accounting method: assign an amortized charge to each operation and store credit.
- Potential method: use a potential function to track accumulated work.

### 16.3. When to use it?

Use amortized analysis when:
- A structure maintains state across operations.
- An expensive operation alters state so many subsequent operations are cheaper.
- A guarantee on average cost over any operation sequence is needed, without relying on a probability distribution.

Amortized is not synonymous with average-case. It is a guarantee over a sequence of operations under the stated model and initial state.

## 17. Probabilistic and expected-value analysis

### 17.1. When input is random

If the algorithm or input involves randomness, the cost can be a random variable. Average-case requires stating the input distribution; a randomized algorithm requires stating the random choices made by the algorithm.

### 17.2. Expected time

An expected O(f(n)) result usually means the expected running time over the specified source of randomness is bounded by a constant times f(n).

One cannot say “average O(n)” without stating over which distribution the average is taken.

### 17.3. Worst-case can still be large

An algorithm with expected O(n) can have some inputs or random outcomes costing O(n²). Separate:
- Worst-case deterministic.
- Expected over input distribution.
- Expected over algorithm randomness.
- High-probability bound.

### 17.4. Hash table example

Expected lookup time is near O(1) when the hash function distributes keys appropriately and the load factor is controlled. If all keys collide into the same bucket, worst-case can be O(n).

A probabilistic model must explicitly state assumptions about keys, hash functions, and adversaries.

## 18. Parallel analysis

### 18.1. Work and span

- Work W is the total amount of work across all operations.
- Span S is the length of the longest dependency path.

With P processors:

\[
T_P\geq\max(W/P,S)
\]

This is an idealized lower bound. Actual time also incurs scheduling, synchronization, communication, and contention overhead.

### 18.2. Read dependencies before counting workers

A loop with n iterations is not necessarily parallelizable if iteration i depends on the result of iteration i−1. Conversely, if iterations are independent, work can be divided, but merge and memory-access costs must be included.

### 18.3. Speedup and efficiency

\[
Speedup(P)=T_1/T_P
\]

\[
Efficiency(P)=Speedup(P)/P
\]

When benchmarking, measure the exact same scope for T1 and TP, including completion synchronization if measuring parallel execution time.

### 18.4. Contention analysis

If multiple workers update the same counter, lock, or queue, the cost can serialize. Local aggregation and reduction can reduce contention, yet the merge step still must be counted.

## 19. Complete analysis examples

### 19.1. Example A: finding the maximum value

Pseudocode:

    function maximum(A):
        best = A[0]
        for i = 1 to n - 1:
            if A[i] > best:
                best = A[i]
        return best

**Parameter:** n is the number of elements; assume n≥1.

**Elementary operations:** each iteration performs one comparison and at most one assignment.

**Number of iterations:** n−1.

**Time:**

\[
T(n)=c_0+c_1(n-1)=\Theta(n)
\]

**Auxiliary space:** one variable best and index i, so O(1).

**Lower bound:** in the comparison model, an algorithm finding the maximum must inspect every element in the worst case; if it skips an unread element, that element could be larger than all seen elements. Thus Omega(n) comparisons are needed in the worst case.

Conclusion: Theta(n) time, O(1) auxiliary space.

### 19.2. Example B: pair of elements summing to target

Brute-force approach:

    for i = 0 to n - 1:
        for j = i + 1 to n - 1:
            if A[i] + A[j] == target:
                return (i, j)
    return NOT_FOUND

**Parameter:** n elements.

**Number of pairs:** each pair of indices i<j is checked once:

\[
\sum_{i=0}^{n-1}(n-i-1)=\frac{n(n-1)}{2}
\]

**Worst-case:** no matching pair or found only at the end; Theta(n²) time.

**Best-case:** the first checked pair matches; Theta(1) time.

**Auxiliary space:** O(1), if addition and comparison are O(1) in the RAM model.

If using a hash set to achieve expected O(n) time, one must additionally analyze O(n) space and hash assumptions.

### 19.3. Example C: two pointers on a sorted array

    left = 0
    right = n - 1
    while left < right:
        s = A[left] + A[right]
        if s == target:
            return true
        if s < target:
            left = left + 1
        else:
            right = right - 1
    return false

**Parameter:** n.

**Invariant:** no discarded pair can form the target sum given the array's sorted order.

**Number of steps:** each iteration decreases the distance right−left by at least one, initially at most n−1. There are O(n) iterations.

**Time:** O(n), and worst-case Omega(n) since it may have to scan nearly the entire array; hence Theta(n).

**Auxiliary space:** O(1).

The sorted-array condition is a prerequisite for correctness. If the array must be sorted first, total cost is O(n log n)+O(n)=O(n log n). If the array is already sorted and reused across q queries, add one-time construction cost and q scans.

### 19.4. Example D: sort once then search multiple times

Suppose we need to answer q search queries on the same n-element array.

Strategy:
1. Sort the array once.
2. For each query, use binary search.

Costs:
- Sort: O(n log n).
- One query: O(log n).
- q queries: O(q log n).

Total:

\[
T(n,q)=O(n\log n+q\log n)
\]

If the array is already sorted beforehand, the query portion costs O(q log n). If there is only one query and the input is unsorted, sorting first may not be the best choice; O(n) linear search can be cheaper.

### 19.5. Example E: BFS on a graph

With an adjacency-list representation:

    queue = [source]
    mark source visited

    while queue not empty:
        u = queue.pop_front()
        for v in adjacency[u]:
            if not visited[v]:
                mark v visited
                queue.push_back(v)

**Parameters:** V vertices, E edges.

Each vertex is enqueued at most once. Each adjacency list is scanned once. For an undirected graph, each edge appears in the adjacency lists of both endpoints; total adjacency entries are 2E.

**Time:** O(V+E).

**Space:** visited O(V), queue O(V), input adjacency list O(V+E) if counting the graph representation.

If an adjacency matrix is used, processing each vertex may scan V cells, totaling O(V²). The representation model directly affects the result.

### 19.6. Example F: merge sort

Each call splits the array into two halves, sorts recursively, and merges linearly:

\[
T(n)=2T(n/2)+\Theta(n)
\]

By the recursion tree:
- Each level has total work Theta(n).
- Number of levels is Theta(log n).
- Total work is Theta(n log n).

Auxiliary space for the merge buffer is usually O(n); stack depth is O(log n). If an implementation copies arrays at each level differently, actual peak memory must be checked.

### 19.7. Example G: large integers

A function looping b times to add or process each bit takes O(b) time. If the input is a number x with b=Theta(log x) bits, one can write O(log x) by value or O(b) by representation size.

If a loop runs x times, O(x) time is pseudopolynomial in the binary representation b, because x can grow exponentially in b.

## 20. Simplifying results and stating assumptions

### 20.1. Keep the expression before simplifying

Example:

\[
T(n)=3n^2+7n+12
\]

Only then conclude Theta(n²). Keeping the expression helps spot omitted terms and explain why one term dominates.

### 20.2. Use O, Omega, and Theta properly

- O(g(n)): asymptotic upper bound.
- Omega(g(n)): asymptotic lower bound.
- Theta(g(n)): tight bound when both sides hold.

If only an upper bound is proved, one cannot conclude Theta.

### 20.3. Worst-case, best-case, and average-case

Each conclusion should be tied to a case:
- Worst-case takes the input maximizing cost over the domain.
- Best-case takes the most favorable input.
- Average-case takes expectation over a defined distribution.

Do not say “average” without stating the distribution.

### 20.4. Incomparable parameters

With T(n,m)=O(n+m), one cannot always drop m or n without a relationship between them. Simplify only under stated assumptions such as m≤n, m=Theta(n), or m=O(n²).

### 20.5. State the model

A complete conclusion can be written as:

> In the RAM model with O(1)-cost word integer operations, the adjacency-list traversal algorithm has O(V+E) worst-case time and O(V) auxiliary space, excluding the memory storing the input graph.

This statement is clearer than saying “the algorithm is O(n)”.

## 21. Cross-checking with empirical measurement

Theoretical analysis and benchmarking complement each other but do not replace each other.

### 21.1. Choose data according to parameters

If theory depends on n and m, benchmarks should vary both over meaningful ranges. If only n varies while m stays fixed, the effect of m is not observed.

### 21.2. Measure the right scope

Separate data generation, preprocessing, core logic, verification, and output emission. If the application cares about end-to-end, take an additional measurement covering all actual stages.

### 21.3. Use multiple sizes

Measure multiple n values to observe trends, but do not expect timing ratios to match the asymptotic function immediately at small sizes. Constants, cache, allocation, and hardware limits strongly affect the small-input regime.

### 21.4. Do not infer proof from benchmarks

If time nearly quadruples when n doubles, that is empirical evidence consistent with quadratic growth on the measured samples, not a proof of worst-case Theta(n²).

### 21.5. Record configuration and statistics

Record:
- Input size and distribution.
- Seed.
- CPU, RAM, operating system.
- Compiler/runtime and optimization flags.
- Warm-up, cache, and iteration count.
- Median, quantiles, and variance.
- Scope of measured time.

## 22. Common analysis mistakes

### 22.1. Using n for every input

A graph has both V and E; a system has n records and q queries; a large integer has bit length b. Dropping parameters can hide the dominant factor.

### 22.2. Confusing value with representation length

A loop running x times is not polynomial in the bit count of x if x is binary-encoded. Check the bit model.

### 22.3. Multiplying loops without checking bounds

Two nested loops may have a triangular sum, a while loop may run only log n times, and two pointers may advance together at most n steps. Set up the sum or prove the step count.

### 22.4. Ignoring library function costs

A call to sort, copy, hash, or serialize may process the entire dataset. Check its cost contract or analyze it.

### 22.5. Ignoring rounding and base cases

Recurrences with floor/ceil, stopping conditions, and small sizes must be handled explicitly. Do not apply an equal-split formula without justification.

### 22.6. Confusing recursion depth with total work

Depth gives the maximum number of frames along one branch. Total work must count all nodes of the recursion tree.

### 22.7. Confusing amortization with expectation

Amortized guarantees average cost over an operation sequence based on state and analysis method. Expectation depends on a probability distribution.

### 22.8. Using RAM for I/O-bound problems

An O(N) scan in RAM and a file scan of O(N/B) I/O blocks describe two different resources. State clearly which quantity is being counted.

### 22.9. Ignoring parallel merge cost

Workers' work is not the entire running time. Span, synchronization, communication, and reduction steps must be accounted for.

### 22.10. Concluding Theta from a single bound

O(n²) is not enough to prove Theta(n²). A matching lower bound is required.

## 23. Model selection decision table

| Question or characteristic | Appropriate model | Primary quantity |
|---|---|---|
| Data fits in RAM, word operations | RAM | Operation count, time |
| Integers have very many bits | Bit complexity | Bit count and operation cost |
| Data larger than RAM | I/O or external-memory | Block reads/writes |
| Many operations on stateful structure | Amortized | Total cost of operation sequence |
| Random input or randomized algorithm | Probabilistic | Expectation, probability, tail bound |
| Multiple workers or processors | Parallel | Work, span, speedup, communication |
| Need performance on a specific machine | Empirical | Wall time, CPU time, throughput, memory |

Multiple models may be needed simultaneously. For example, a parallel algorithm processing large integers from a file may incur bit, I/O, and span costs. Separate the cost sources and identify which dominates within the scope under study.

## 24. Checklist for reading code and modeling

Before submitting an analysis, check the following questions.

**Semantics**
- What are the input and output?
- What are the validity conditions and edge cases?
- Is there preprocessing or state from prior calls?
- Are there important side effects or library calls?

**Parameters**
- What does n represent?
- Are there m, V, E, q, b, B, or other parameters?
- What relationships exist between parameters?
- Does representation size differ from numeric value?

**Control flow**
- How many times does each loop run?
- Which variable does the inner loop bound depend on?
- Are there break, return, or data-dependent branches?
- Does every while loop have a proof of progress and termination?

**Recursion and structures**
- How many child calls are there and what is each call's size?
- What is the non-recursive work?
- What is the stack depth?
- What is the cost of data structure operations?

**Model**
- RAM, bit, I/O, amortized, probabilistic, or parallel?
- Counting time, memory, I/O blocks, or work?
- Worst-case, best-case, average-case, or expected?
- Which assumptions need to be explicitly stated?

**Results**
- Was the counting expression kept before simplifying?
- Were both upper and lower bounds proved if concluding Theta?
- Were input/output space and auxiliary space separated?
- Do benchmarks cover the same boundary and workload?

## 25. Self-check exercises

### Exercise 1: Identifying parameters

An algorithm processes two strings of lengths n and m. Should time be expressed with one or two parameters?

**Reference answer:** Use T(n,m) if the two lengths are independent; simplify to one parameter only when stating the relationship between them.

### Exercise 2: Loop counting

A loop increments i from 0 to n−1, performing constant work each iteration. What is the time?

**Reference answer:** Theta(n).

### Exercise 3: Doubling loop

A variable starts at 1 and doubles each iteration until reaching at least n. How many iterations are there?

**Reference answer:** Theta(log n), because after k iterations the value is 2^k.

### Exercise 4: Triangular sum

Two loops have i from 1 to n and j from 1 to i. What is the total number of calls to work?

**Reference answer:** \(n(n+1)/2\), hence Theta(n²).

### Exercise 5: Two pointers

Two pointers start at opposite ends of an array and each iteration advances at least one inward. Why is the total number of iterations O(n)?

**Reference answer:** The distance between the two pointers decreases by at least one each iteration and is initially at most n−1.

### Exercise 6: Sequential search

What are the best-case and worst-case of finding the first element satisfying a condition?

**Reference answer:** Best-case Theta(1), worst-case Theta(n); average-case depends on the position distribution or probability of occurrence.

### Exercise 7: Graphs

What is the time complexity of BFS using an adjacency list?

**Reference answer:** O(V+E), because each vertex is processed once and the total number of adjacency entries scanned is O(E).

### Exercise 8: Adjacency matrix

Why can BFS using an adjacency matrix cost O(V²)?

**Reference answer:** When processing each vertex, the algorithm may scan V cells to find neighbors; doing so for V vertices yields O(V²).

### Exercise 9: Recurrence

An algorithm makes one recursive call of size n−1 and does O(1) non-recursive work. What is the time?

**Reference answer:** T(n)=T(n−1)+O(1), which solves to O(n); if every step is genuinely required, Theta(n).

### Exercise 10: Stack depth

What is the stack depth of recursive binary search?

**Reference answer:** O(log n), because the search range halves on each call.

### Exercise 11: Value and bits

A loop runs x times, where x is input in binary with b bits. What is the bound in terms of b?

**Reference answer:** x can reach roughly 2^b, so time can be O(2^b), which is not polynomial in b.

### Exercise 12: Dynamic arrays

An append can cost O(n) when expanding the array. Why is append still O(1) amortized under a geometric capacity growth strategy?

**Reference answer:** The total number of elements copied across m expansions is O(m); adding m new writes gives O(m) total, so the amortized cost per operation is O(1).

### Exercise 13: Hash table

Why must hash table lookup specify expected vs. worst-case?

**Reference answer:** Under appropriate key-distribution assumptions, expected time can be O(1); concentrated collisions can make worst-case O(n).

### Exercise 14: Choosing a model

A program sorts a file larger than RAM. Is counting comparisons alone enough?

**Reference answer:** No. An I/O model is needed to count block reads/writes; data transfer time can dominate.

### Exercise 15: Parallelism

A loop has n independent iterations. Work is O(n), but is that enough to conclude time on P cores is O(n/P)?

**Reference answer:** Not yet. One must consider span, scheduling overhead, synchronization, communication, contention, and memory limits.

### Exercise 16: Theta

T(n)=O(n log n) has been proved. Can one conclude Theta(n log n)?

**Reference answer:** Not yet. A matching lower bound Omega(n log n) is also required.

### Exercise 17: Multiple queries

An index takes O(n log n) to build and each query takes O(log n). What is the total cost of q queries?

**Reference answer:** O(n log n + q log n), if the index is built once and reused.

### Exercise 18: Distribution

A benchmark using uniform random data shows low average time. Can that be called a general average-case?

**Reference answer:** No, unless that uniform distribution is precisely the defined average-case model. The distribution and input domain must be stated clearly.

## 26. Key takeaways

Reading code for complexity analysis is the process of translating program semantics into a cost model with explicit assumptions. Before counting, understand the input, output, validity conditions, state, data structures, and library operations. Then identify all necessary parameters: n, m, V, E, q, bit length, or block size.

For control flow, count iterations according to actual bounds, set up sums for dependent loops, and prove a progress quantity for while loops. For recursion, determine the number of calls, subproblem sizes, non-recursive work, base cases, and stack depth. Do not confuse depth with the total number of nodes in the recursion tree.

Choose the RAM model when word operations and in-memory data are appropriate; the bit model for large integers; the I/O model for external-memory data; amortized analysis for stateful operation sequences; probabilistic models when distributions or randomness are involved; and work/span when the program runs in parallel. Multiple models may need to be combined.

Finally, keep the cost expression and assumptions before simplifying, distinguish worst-case, best-case, and average-case, separate time from memory, and use benchmarks to inspect trends on specific workloads. A good conclusion does not merely state O(n log n); it states clearly what n is, which resource is counted, under which model, and why the steps in the code produce that bound.
