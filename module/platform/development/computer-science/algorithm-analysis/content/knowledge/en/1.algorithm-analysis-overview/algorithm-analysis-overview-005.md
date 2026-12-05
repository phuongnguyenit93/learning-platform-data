# From problem specification to input parameters and cost models

Analyzing an algorithm starts before counting loops or writing \(O\) notation. First, we must understand precisely what the problem requires, how the input data is structured, and what quantity measures the data size. Only then do we choose a cost model to count time and memory. If we choose the wrong input parameters or unsuitable computation assumptions, the analysis result may be arithmetically right yet fail to describe the work the program actually has to perform.

This lesson belongs to the **Overview** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. Evaluation also places algorithms in relation to lower bounds, problem difficulty, parallel processing, I/O cost, and empirical measurement. To carry out those analyses, we need clearly defined input and cost models.

## 1. Why model the problem first?

A natural-language description often states the goal without providing enough detail for analysis. For example:

> Given a list of integers, find two elements whose sum equals a given value.

To turn this requirement into an analyzable problem, we need to clarify:

- Can the list be empty? Can it contain negative numbers or duplicate numbers?
- Must the two chosen elements be at two distinct positions?
- If multiple valid pairs exist, should we return any pair, all pairs, or just a yes/no answer?
- Is the data guaranteed to be sorted?
- Do the integers have bounded magnitude or can they have arbitrarily many digits?
- Must results be output immediately or is determining existence enough?

Each answer can change the algorithm, correctness conditions, and cost. For example, if the list is sorted, two pointers can find a pair in linear time. If the list is unordered, a hash table can give linear expected time in the number of elements, or we can sort first then search. If every pair must be enumerated, output size can be up to quadratic; in that case one cannot expect time to always be linear in the number of elements.

Modeling separates three questions:

1. **What result does the problem require?** This is the problem specification.
2. **How does the algorithm produce that result?** This is the solution method.
3. **How many resources does the method need as a function of data size?** This is complexity analysis.

One should not use the cost of a specific implementation to define the problem size. Size must describe the data and problem requirements, independent of the algorithm we plan to choose.

## 2. Turning a description into an input-output specification

A sufficiently clear specification usually contains the following components.

### 2.1. Input domain

State the type and structure of the data: integer array, character string, record list, graph, matrix, or set of intervals. If the data has constraints, state them clearly, such as non-decreasing sorted array, undirected graph, non-negative weights, or unique keys.

Data types and constraints determine which operations are valid. Binary search is only correct when the sequence is sorted according to the same comparison rule the algorithm uses. A two-pointer algorithm may rely on sequence order; without this condition, the algorithm's reasoning no longer holds.

### 2.2. Required output

The output can be:

- A value, such as a sum, maximum, or length.
- A position or an element satisfying a condition.
- A new data structure, such as a sorted sequence.
- A true/false answer.
- A list that may contain multiple results.

Describe both the no-solution case and the multiple-solution case. For example, the problem of finding the maximum element in an empty array has no result unless the specification defines a fallback value or excludes empty arrays from the input domain.

### 2.3. Preconditions and postconditions

**Preconditions** describe what must hold before the algorithm runs. **Postconditions** describe what the algorithm must guarantee upon termination. These two conditions help verify correctness.

For example, for the problem of finding the position of value \(x\) in array \(A\):

- Precondition: \(A\) is an array of \(n\) elements; valid indices are from 0 to \(n-1\).
- Output: an index \(i\), or an indicator stating not found.
- Postcondition if returning index \(i\): \(0\leq i<n\) and \(A[i]=x\).
- Postcondition if reporting not found: for every valid index \(j\), \(A[j]\ne x\).

If the algorithm uses binary search, the precondition must add that \(A\) is sorted. This specification prevents us from accidentally applying an algorithm valid under one condition to data that does not meet it.

### 2.4. Boundary cases

Boundary cases often expose unclear parts of a specification:

- Empty input or single-element input.
- First or last element is the answer.
- No answer or multiple answers.
- Equal, negative, zero values, or values at data-type limits.
- Degenerate data structures, such as a graph with no edges or a tree with only one branch.

A specification does not need to list every possible dataset, yet it needs to specify enough to know what the algorithm must do in important situations.

## 3. Identifying input parameters

Input parameters are quantities used to express scale or characteristics affecting cost. Most commonly it is \(n\), though many problems need multiple parameters.

### 3.1. A single size parameter

For an array of \(n\) elements, we usually use \(n\) as the input size. For a string of \(n\) characters, \(n\) can be the number of characters or code units depending on the model. For a collection of \(n\) records, \(n\) is the number of records.

The important point is to state the unit clearly. “String of length \(n\)” can mean number of bytes, code units, code points, or user-perceived characters. These quantities are not always equal, especially with Unicode text. If an algorithm traverses bytes, the natural cost depends on byte count; if it traverses characters under another definition, a corresponding model is needed.

### 3.2. Multiple independent parameters

A single parameter can obscure data structure. For graphs, we commonly use:

- \(V\): number of vertices.
- \(E\): number of edges.

An algorithm traversing adjacency lists usually has cost \(O(V+E)\), because it processes vertices and edges. Writing only \(O(V)\) will fail to describe the cost properly when edge count grows significantly relative to vertex count.

For a matrix with \(r\) rows and \(c\) columns, the natural size is the two parameters \(r,c\). Scanning the entire matrix requires \(\Theta(rc)\) operations. Writing only \(n\) without stating whether \(n\) is the number of rows, columns, or total cells can cause confusion.

For two strings, keep separate lengths \(n\) and \(m\). Comparing two strings completely may take time depending on the length of their common part; dynamic programming algorithms for some two-string problems often have a table of size \((n+1)(m+1)\), leading to \(\Theta(nm)\) cost.

### 3.3. Data size differs from numerical value

A common error is using an integer's value as the input size. Consider a positive integer \(x\):

- The numerical value is \(x\).
- The number of binary digits needed to represent \(x\) is approximately \(\lfloor\log_2 x\rfloor+1\).

If the algorithm loops from 1 to \(x\), the iteration count depends on the value \(x\). Yet if the algorithm only reads or compares an integer stored in one machine word, the cost can be treated as constant in the RAM model assuming a machine word fits that value.

When integers have arbitrary length, the appropriate parameter may be \(b\), the number of bits representing the integer. Adding two \(b\)-bit integers by the standard algorithm needs \(O(b)\) time, not \(O(1)\). This is why one must choose a computation model suited to the data type and value range.

### 3.4. Output size

Output can also affect time. If the problem requires listing all pairs of elements satisfying a condition, the result count can be \(\Theta(n^2)\). Merely writing out each result already requires time at least proportional to output size.

When analyzing, one can denote \(k\) as the number of output elements. General cost can depend on both \(n\) and \(k\). If \(k\) does not exceed a known function of \(n\), one can substitute or simplify after stating assumptions. If no such bound exists, keeping \(k\) separate is more accurate.

## 4. Choosing units for measuring input size

Input size is usually measured by number of elements, characters, vertices, edges, or bits. Choose the unit based on the amount of data the algorithm must process.

| Data form | Common parameters | What to clarify |
|---|---|---|
| Array or list | \(n\), number of elements | Does each element have fixed or variable size? |
| String | \(n\), string length | Counting bytes, code units, or characters? |
| Graph | \(V,E\) | Represented by adjacency matrix or adjacency list? |
| Matrix | \(r,c\) | Are all cells processed or only non-zero cells? |
| Large integer | \(b\), number of bits | Do operation costs depend on bit length? |
| Result list | \(k\), number of results | How large can the output be? |

It is not always necessary to keep every parameter. If one parameter is bounded by a function of another, the expression can be simplified. For example, a simple graph has \(E=O(V^2)\), yet that does not mean \(E\) should always be dropped: a sparse graph can have \(E=O(V)\), whereas a dense graph has edge count near quadratic. Keeping both \(V,E\) shows how the algorithm responds to graph sparsity.

## 5. What is a cost model?

A cost model specifies which operations are counted and how much each operation costs. A model is a set of assumptions that turns a program into an analyzable calculation. Without a model, the statement “the algorithm performs one operation” is not clear enough: reading an element in RAM, reading a block from disk, and sending a packet over a network have very different costs.

### 5.1. The RAM model and basic operations

In the simple Random Access Machine (RAM) model, we assume:

- Memory consists of addressable cells.
- Accessing one memory cell, assignment, comparison, or basic arithmetic on one machine word has constant cost.
- Programs execute sequentially, unless a parallel model is stated separately.
- One machine word is large enough to hold addresses and word-sized values as assumed by the model.

This model fits many basic algorithm analyses. For example, accessing A[i] is treated as \(O(1)\), and comparing two machine integers has \(O(1)\) cost.

However, simple RAM does not mean every operation in a real program has equal cost. Copying a long string, allocating a large memory region, reading a file, or sending data over a network are not constant-time operations with respect to data size. We must extend the model or analyze those costs separately when they matter.

### 5.2. Choosing basic operations

A basic operation is the representative operation we count to estimate work. One can choose:

- Comparisons, when the algorithm primarily searches or sorts.
- Assignments or updates, when analyzing loops and state.
- Element accesses, when data traversal cost is the focus.
- Multiplications or divisions, when the algorithm performs arithmetic.
- Block reads/writes, when data resides on storage devices.

An algorithm may have multiple operation types. We can count each type separately or use one representative operation if operations are treated as constant cost in the model. If one operation type is significantly more expensive, such as disk access, do not lump it with a regular CPU operation without explanation.

### 5.3. Counting operations instead of lines of code

Line count does not directly reflect cost. One line calling a function can traverse an entire array; one expression can copy a large string. Conversely, many variable assignment lines might perform only a fixed number of operations.

Example:

~~~text
dem = 0
for x in A:
    if x > 0:
        dem = dem + 1
~~~

If A has \(n\) elements, the loop executes \(n\) times. Each iteration has one comparison and at most one addition and assignment. Total cost has the form \(an+b\) with constants \(a,b\), so time is \(\Theta(n)\).

When analyzing, count loop conditions, variable updates, operations in the body, and function call costs. For nested loops, the execution count of the inner body can be a product or a sum depending on the relationship between control variables.

## 6. Important cost models

### 6.1. The word-RAM model

This is the default model in many basic problems. Each operation on data of one machine-word size counts as constant. It helps compare algorithm step counts without depending on a specific processor.

The machine-word assumption needs to be stated explicitly when handling very large data. If an integer has millions of bits, adding or comparing it cannot be treated as a constant operation merely because the programming language provides an addition or comparison operator.

### 6.2. The bit-complexity model

The bit model measures cost by the number of bits of the data. It fits arithmetic algorithms on large integers, fractions, or arbitrary-precision numbers.

Let \(b\) be the bit count of an integer. Adding two \(b\)-bit integers with the standard algorithm takes \(O(b)\) time because carries may propagate across bit positions. Thus, when the input is an integer \(x\) encoded in binary, input size is around \(\log_2 x\) bits. An algorithm running in \(O(x)\) steps is polynomial time in the numerical value \(x\), yet can be exponential time in the input representation length \(\log x\).

This distinction is especially important when classifying algorithms by encoding size. For example, an algorithm looping \(x\) times is not considered polynomial in the bit count of \(x\), because \(x\) can be exponentially large relative to \(\log x\).

### 6.3. The block I/O model

When data is larger than main memory, read and write costs can dominate. The I/O model typically considers:

- \(N\): number of data elements.
- \(B\): number of elements transferable in one block.
- \(M\): main memory capacity in number of elements.

A sequential scan of \(N\) elements needs approximately \(\Theta(N/B)\) block transfers, if data is stored contiguously and block reading is efficient. This cost differs from counting \(N\) CPU operations. Two algorithms both reading \(N\) elements yet using sequential access versus random access can have very different performance.

This model is useful for databases, big data processing, external sorting, and file algorithms.

### 6.4. The parallel model

With multiple processors, total work must be distinguished from completion time. Let \(W(n)\) be total work, \(D(n)\) be the depth or critical path of dependencies, and \(p\) be the number of processors. In an ideal model, parallel time is lower-bounded by:

\[
T_p(n)\geq \max\left(\frac{W(n)}{p},D(n)\right).
\]

This bound shows that increasing processors cannot eliminate the sequential work on the critical path. Real systems also incur communication, synchronization, data partitioning, and load imbalance costs.

Hence, a sequential model and a parallel model can evaluate the same algorithm on different quantities. State clearly whether measuring total work, running time on \(p\) processors, or speedup over the sequential version.

## 7. Time and memory analysis

### 7.1. Running time

Let \(T(I)\) be the number of cost units of the algorithm on a specific input \(I\). If only size \(n\) is considered, one can write \(T(n)\), yet this notation implicitly assumes we have specified how inputs of the same size are handled, such as worst case or expectation.

For example, traversing an array to compute its sum:

~~~text
tong = 0
for i = 0 to n - 1:
    tong = tong + A[i]
return tong
~~~

The algorithm reads each element once, performs one addition per element, and has a fixed number of initialization and termination operations. Therefore:

\[
T(n)=a n+b=\Theta(n),
\]

with \(a,b\) positive constants in the RAM model.

### 7.2. Auxiliary memory

Let \(S(n)\) be the amount of auxiliary memory the algorithm needs when the input has size \(n\). Specify clearly whether the space storing the input is counted. In algorithm analysis, “auxiliary memory” usually excludes the space holding the input, yet includes newly created data structures, buffers, and the recursion stack.

For example, summing an array using an accumulator variable needs only \(\Theta(1)\) auxiliary memory. Creating a copy of the array needs \(\Theta(n)\) auxiliary memory. A recursive algorithm with depth \(\Theta(\log n)\) can use \(\Theta(\log n)\) stack memory, even though each call stores only a fixed number of variables.

### 7.3. Do not merge time and memory into one quantity

Two algorithms can have the same time yet use different memory, or trade time for memory. For example, pre-storing results for fast lookup can increase memory; recomputing results when needed can save memory yet cost time.

An analysis report should state separately:

- Time complexity in terms of input parameters.
- Auxiliary space complexity in terms of those parameters.
- Assumptions on data representation and cost model.

## 8. Input cases and data distributions

For the same size \(n\), different inputs can cause the algorithm to perform different numbers of operations. Thus one must identify the analysis type:

- **Best case**: smallest cost among valid inputs of size \(n\).
- **Worst case**: largest cost among valid inputs of size \(n\).
- **Average case**: average cost over a specified probability distribution on inputs.
- **Expected cost of a randomized algorithm**: taking expectation over the algorithm's random choices, potentially while also considering an input distribution.

For example, linearly searching for a value in an array:

~~~text
for i = 0 to n - 1:
    if A[i] == x:
        return i
return KHONG_TIM_THAY
~~~

If the target value is at the first position, the algorithm needs only one comparison. If it is at the end or absent, the algorithm needs to check \(n\) elements. Thus the best case is \(\Theta(1)\), and the worst case is \(\Theta(n)\).

To compute average time, one must know assumptions about the target element's position and its probability of appearing. One cannot call a result “average” without stating over which distribution it is averaged.

Amortized analysis is a different concept. It evaluates the total cost of a sequence of operations and distributes it to individual operations, without requiring probabilistic assumptions. For example, an append to a dynamic array must sometimes copy many elements, yet over a long sequence of appends, the amortized cost per operation can be constant.

## 9. Examples of turning specifications into cost models

### 9.1. Finding the maximum value in an array

**Specification:** Given a numeric array with at least one element. Return the maximum value.

**Parameter:** \(n\), number of elements.

**Model:** RAM; each comparison and element access has constant cost.

**Algorithm:**

~~~text
lon_nhat = A[0]
for i = 1 to n - 1:
    if A[i] > lon_nhat:
        lon_nhat = A[i]
return lon_nhat
~~~

**Analysis:** The algorithm performs exactly \(n-1\) comparisons and some initialization and update operations. Time is \(\Theta(n)\); auxiliary memory is \(\Theta(1)\). For non-empty inputs, the worst-case lower bound is \(\Omega(n)\) checks, because an unexamined element could still be the maximum. The algorithm achieves this lower bound.

### 9.2. Traversing every cell of a matrix

**Specification:** Given a matrix with \(r\) rows and \(c\) columns. Count the number of cells with positive values.

**Parameters:** \(r,c\).

**Model:** RAM; accessing and comparing one cell has constant cost.

**Algorithm:**

~~~text
dem = 0
for i = 0 to r - 1:
    for j = 0 to c - 1:
        if A[i][j] > 0:
            dem = dem + 1
return dem
~~~

**Analysis:** Each cell is examined exactly once, total cells are \(rc\). Time is \(\Theta(rc)\), auxiliary memory is \(\Theta(1)\). If the matrix is square \(n\times n\), the expression becomes \(\Theta(n^2)\). One must state the assumption that the matrix is stored in main memory; if read from disk, block transfer count must be analyzed additionally.

### 9.3. Graph traversal with adjacency lists

**Specification:** Given a graph and a starting vertex \(s\). Find all vertices reachable from \(s\).

**Parameters:** \(V\) vertices and \(E\) edges.

**Model:** RAM; each vertex and each adjacency-list entry is processed in constant cost.

In breadth-first search (BFS), each vertex is enqueued at most once if there is a visited array. The adjacency lists of visited vertices are scanned; total adjacency entries examined do not exceed \(O(E)\) for an undirected graph if counting each edge appearing in two lists. Thus time is \(O(V+E)\), and auxiliary memory is \(O(V)\) for the visited array and queue. If using an adjacency matrix, scanning a vertex's row can require \(O(V)\), leading to \(O(V^2)\) time overall. Same problem, yet the data representation changes the cost model.

### 9.4. Finding all pairs of elements summing to a target

**Specification:** Given an array \(A\) of \(n\) numbers and target \(x\). Return all index pairs \(i<j\) such that \(A[i]+A[j]=x\).

**Parameters:** \(n\) and \(k\), where \(k\) is the number of result pairs.

**Model:** RAM; each addition, comparison, and writing an index has constant cost.

A simple method checking every pair of indices has two loops, needing \(\Theta(n^2)\) checks in general. If all pairs must be output, time must also suffice to write \(k\) results; hence there is a lower bound \(\Omega(k)\) for outputting. A hash-table approach can achieve \(O(n+k)\) expected time assuming constant expected-time hash table operations and properly designed duplicate-pair handling. This example shows that both output requirements and data-structure assumptions need to appear in the model.

## 10. Cost models must match the deployment environment

The RAM model is a good starting point, yet some applications need more detailed models:

- **Databases:** page reads, page writes, index accesses, and query selectivity can matter more than in-memory comparisons.
- **Big data processing:** data may reside across multiple files or storage nodes; bandwidth, number of passes, and data transfer cost must be considered.
- **Networking:** latency, message size, round trips, and bandwidth are quantities to track.
- **Parallel systems:** processor count, critical path, synchronization, and load balance affect completion time.
- **Arbitrary-precision arithmetic:** operand bit count affects addition, multiplication, division, and comparison costs.

It is unnecessary to use a complex model for every problem. The goal is to retain the factors that significantly influence engineering decisions. If I/O cost accounts for most of the time, counting only CPU operations leads to wrong choices. If data is small and resides entirely in RAM, the RAM model may suffice to compare algorithms.

## 11. From theoretical models to empirical measurement

Theoretical analysis predicts trends by input size; empirical measurement checks a specific implementation in a real environment. The two approaches complement each other.

A sound measurement procedure includes:

1. State the input parameters clearly, e.g., \(n\), \(m\), bit size, or result count.
2. Generate representative data for important cases: random, sorted, nearly sorted, many duplicates, or degenerate structures.
3. Scale sizes across multiple levels, such as doubling \(n\), and keep measurement conditions consistent.
4. Measure multiple times, record median or percentiles, and track peak memory and read/write counts if relevant.
5. Record the environment: hardware, OS, compiler or runtime version, flags, and data generation method.
6. Compare the growth ratio with model predictions, then explain discrepancies via constant costs, cache, I/O, synchronization, or resource limits.

If an algorithm is predicted to take linear time, doubling the element count ideally nearly doubles the time when \(n\) is sufficiently large and other factors stay constant. If time grows faster, there may be another size-dependent operation inside the loop body, memory reallocation, non-sequential data access, or hardware limits.

A few measurements cannot prove asymptotic complexity for all inputs. Conversely, asymptotic notation does not tell exactly how many milliseconds a program will run. When reporting results, present both the model, assumptions, and measured data.

## 12. Practical workflow from problem statement to complexity

When receiving a new problem statement, follow this sequence:

1. **Restate the goal:** express the desired output in one clear sentence.
2. **List inputs:** identify types, structures, value domains, and constraints.
3. **Lock in preconditions and postconditions:** state valid cases, no-solution cases, and result representation.
4. **Choose parameters:** use \(n\) when there is one size; keep \(n,m,V,E,r,c,b,k\) or appropriate parameters separate when independent.
5. **Define how size is measured:** elements, bytes, bits, edges, blocks, or messages.
6. **Choose cost model:** RAM, bit, I/O, parallel, or hybrid model; state assumptions.
7. **Choose representative operations:** decide whether to count comparisons, accesses, arithmetic operations, block transfers, or parallel work.
8. **Describe algorithm and prove correctness:** ensure the algorithm satisfies the specification for all valid inputs.
9. **Count time and memory:** examine loops, recursion, data structures, input cases, and output cost.
10. **Compare with reality:** check if I/O, data movement, memory, or parallelism needs additional analysis; design measurements to verify predictions.

## 13. Common modeling mistakes

- **Choosing parameters by variable names in code:** the name \(n\) is not automatically the right size. One must explain whether it counts elements, bits, or another quantity.
- **Using numerical value instead of representation length:** a very large integer can occupy far fewer bits than its numerical value.
- **Merging multiple independent parameters:** for graphs or two strings, dropping one parameter can hide an important cost component.
- **Ignoring output size:** algorithms enumerating many results must spend time generating and outputting them.
- **Omitting input conditions:** binary search is not guaranteed correct on unsorted sequences.
- **Treating every operation as constant:** this assumption does not fit arbitrary integers, long strings, I/O, or network transfers.
- **Counting lines of code instead of operations:** one line can call a function taking linear time or more.
- **Confusing time with memory:** operation count and auxiliary memory amount must be determined separately.
- **Stating average time without a distribution:** average always requires a probability model or specific averaging rule.
- **Using an overly simple model for real systems:** if I/O or communication dominates, counting only CPU misses the bottleneck.

## 14. Self-check

**Question 1.** Why must the output be defined clearly before choosing an algorithm?

**Answer:** Because requiring one answer, any answer, or all answers changes the amount of work and sometimes changes the lower bound due to output size.

**Question 2.** For a graph with \(V\) vertices and \(E\) edges, why is it usually necessary to keep both parameters?

**Answer:** Because cost can depend separately on vertex count and edge count. An adjacency-list traversal algorithm typically takes \(O(V+E)\) time, and edge count reflects graph density.

**Question 3.** An algorithm loops \(x\) times on an input that is an integer \(x\) encoded in binary. Why might \(O(x)\) time not be polynomial in the input size?

**Answer:** The representation length of \(x\) is only about \(\log_2 x\) bits. The value \(x\) can grow exponentially relative to the bit count, so \(O(x)\) is exponential time in the representation length.

**Question 4.** In the RAM model, when can addition be treated as \(O(1)\)?

**Answer:** When operands fit within one machine word and the model assumes word operations have constant cost. For arbitrary-length integers, bit count must be considered.

**Question 5.** An algorithm traverses an \(r\times c\) matrix exactly once. What is the time?

**Answer:** \(\Theta(rc)\), because the matrix has \(rc\) cells and each cell is processed at constant cost.

**Question 6.** Why distinguish \(T(n)\) and \(S(n)\)?

**Answer:** \(T(n)\) measures time or operations, while \(S(n)\) measures auxiliary memory. An algorithm can be faster by using more memory, so the two quantities must be reported separately.

**Question 7.** To compute the average time of linear search, what additional assumption is needed?

**Answer:** A probability distribution for the position where the target element appears and the probability it is absent, or an equivalent input model.

**Question 8.** When data is larger than RAM, why might the RAM model be insufficient?

**Answer:** Because block read/write counts, sequential versus random access patterns, and main memory capacity can dominate time. An I/O model is needed to account for data movement cost.

## Conclusion

To analyze algorithms reliably, one must first turn natural descriptions into specifications with clear inputs, outputs, conditions, and boundary cases. Next, choose parameters accurately reflecting data scale, even when the problem has multiple independent quantities or arithmetic on arbitrary-length data. Finally, choose an appropriate cost model and identify the operations to count. A good model lays the groundwork for proving correctness, analyzing time and memory, comparing with lower bounds, evaluating I/O and parallelism, and verifying empirically.
