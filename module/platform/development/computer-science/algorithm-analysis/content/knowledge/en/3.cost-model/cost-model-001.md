# Choosing primitive operations and cost units

When analyzing an algorithm, we often want to answer the question: how does the amount of work grow as the input data grows larger? To answer meaningfully, we must first determine **what work we are counting** and **how each unit of work is measured**. An algorithm may perform comparisons, additions, memory accesses, memory allocations, and disk reads. These activities do not necessarily have the same cost.

This lesson belongs to the **Cost Models** chapter of the algorithm analysis course. The content focuses on how to choose a primitive operation, determine input size, and state the cost model so that analysis results can be understood and compared accurately.

After this lesson, learners can:

- Identify the parameters that describe the input size of a problem.
- Choose a primitive operation suitable for the goal and structure of the algorithm.
- Distinguish the number of operation executions from actual running time.
- Describe cost units using the RAM model, weighted cost model, bit model, or I/O model.
- Formulate an operation-counting expression and explain the assumptions behind it.

## 1. Why must we choose an operation and a measurement unit?

Source code only shows the statements that are written. To analyze it, we need to convert those statements into a countable quantity. For instance, for an algorithm searching for an element in an array, we can count the number of comparisons between the key and array elements. For a sorting algorithm, the number of key comparisons is often a useful measure. For a graph algorithm, the number of edge traversals or the number of times a vertex is removed from a queue can reflect the amount of work.

A **primitive operation** is an operation chosen as a representative to measure a significant part of an algorithm's work. It is usually an operation repeated many times, directly tied to the task to be solved, and countable in each run.

A **cost unit** specifies how the price paid for an operation or a resource is calculated. For example:

- A comparison of two fixed-width integers is counted as one unit in a simple RAM model.
- Reading a block of data from disk is counted as one block transfer in the I/O model.
- An operation on large integers can be measured by the number of bit operations instead of counting the whole operation as one unit.
- Memory can be measured in machine words, bytes, or the peak auxiliary memory held simultaneously.

No single unit fits every algorithm. Counting comparisons is reasonable when key comparisons dominate the work, but it can be misleading if each comparison has to process a very long string. Counting arithmetic operations may fit a matrix computation program, but may not accurately reflect an algorithm bounded by disk access.

Therefore, an analysis result is only clear when the author states at least three things: how the input size is defined, which operation or resource is measured, and the model specifying the cost of that unit.

## 2. Determining the input size

Before counting operations, identify the variable describing the data scale. The symbol $n$ is commonly used for the number of elements, but not every problem has only one parameter.

| Problem type | Common parameters | Meaning |
|---|---|---|
| Array search or sort | $n$ | Number of elements in the array |
| Graph | $V, E$ | Number of vertices and number of edges |
| Matrix | $r, c$, or $n$ | Number of rows, number of columns; $n$ if square matrix |
| Strings | $n$, $L$ | Number of strings and string length, depending on the problem |
| Large integers | $b$ | Number of bits needed to represent a value |
| Data file | $N$, $B$ | Number of records and number of records in an I/O block |

For instance, two graphs with the same number of vertices but very different numbers of edges can produce different amounts of work. If an algorithm traverses every edge, using only $V$ to describe the size is insufficient; $E$ is also needed. Similarly, two arrays with the same number of elements but containing integers with very different bit lengths can have different arithmetic costs.

When there are multiple parameters, keep them in the expression until there is justification to simplify. Writing $T(V,E)$ usually provides clearer information than arbitrarily replacing everything with a single variable $n$. If a composite parameter is needed, its definition must be stated clearly, such as input size measured by the total number of encoded bits.

## 3. How to choose a primitive operation

An operation can be chosen following this procedure.

1. **Identify the main task.** Is the algorithm searching, sorting, performing arithmetic, traversing a graph, or transferring data?
2. **Find the repeated operation tied to the task.** Inspect loops, recursive calls, and data structure operations. Determine which operation is executed many times or directly reflects the required work.
3. **Check countability.** For a given input, is it possible to determine how many times the operation occurs by tracing the algorithm?
4. **Check cost assumptions.** Can each execution of the operation be treated as constant? Does the cost depend on data length, number size, or access location?
5. **State the choice clearly.** Specify the operation name, unit, and reason for choosing it. If multiple operations are important, count each type separately.

Some common choices:

| Problem or algorithm | Candidate primitive operation | When is this choice useful? |
|---|---|---|
| Searching in an array | Comparing the search key with an element | The number of comparisons reflects the number of positions inspected |
| Sorting | Comparing two keys | Suitable when comparisons determine ordering and account for a substantial portion of work |
| Multiplying two matrices | Multiplying two scalar elements; or adding products | Allows direct counting of arithmetic operations in the triple-nested loop |
| Graph traversal | Checking or traversing an edge; removing a vertex from a queue | Suitable when workload depends on $V$ and $E$ |
| Finding GCD via Euclid's algorithm | Modulo division | The number of loop iterations is tied to the number of pair updates |
| Processing large files | Reading or writing a data block | Suitable when data transfer between main memory and storage is the main cost |

The chosen operation is not necessarily the only operation of interest. For example, in sorting, the number of comparisons can be a good measure for theoretical analysis; when implemented on large data, the number of element moves or memory accesses can also have a significant impact. If a chosen operation does not reflect the system bottleneck, add another measure instead of trying to interpret a single number as the entire cost.

## 4. Cost unit models

### 4.1. RAM model and unit-cost assumption

The RAM (Random Access Machine) model abstracts a computer into a machine with a processor executing one operation at a time and memory allowing access by address. In the simple RAM model, primitive operations on a machine word, such as addition, subtraction, comparison, assignment, or reading a memory cell, are usually assumed to have $O(1)$ cost.

This assumption is useful because it focuses on how the number of operations grows with input size rather than depending on a specific processor. However, its scope must be understood properly:

- A fixed-width machine word can only hold values within a certain range.
- Operations on arbitrarily large integers do not automatically have constant cost.
- The simple model usually does not fully capture cache, memory hierarchy, disk access, or network latency.
- Constant cost in the model is an analytical assumption, not a claim that every instruction on a real machine takes the same number of cycles.

If an algorithm executes a primitive operation $C(n)$ times and each execution is counted as one unit, we can use $C(n)$ as the cost function under that model. If all operations are assigned constant cost and their execution counts have the same order of growth, a representative operation is usually sufficient to determine the asymptotic order.

### 4.2. Weighted cost model

In a more detailed model, each operation type has its own weight. Let $N_i(n)$ be the number of times operation type $i$ is executed, and $c_i$ be the cost of one execution of that operation. Then:

\[
T(n) = \sum_{i=1}^{k} c_i N_i(n) + T_{\text{aux}}(n)
\]

Where $T_{\text{aux}}(n)$ may include loop control, initialization, allocation, or operations not listed separately. When analyzing under the simple RAM model, primitive costs are usually treated as constants. When estimating on a specific platform, weights can be estimated from measurements or hardware documentation.

The weighted model is useful when multiplication is more expensive than addition, memory access has significant cost, or operations have very different characteristics. Weights must be in the same unit system, such as processor cycles or seconds. Do not add bytes directly to seconds without a conversion rule.

### 4.3. Bit complexity model

In the bit complexity model, cost is measured by the number of operations on data bits. This model is important for large integers, rational numbers, cryptography, and arithmetic algorithms.

For example, adding two $b$-bit integers requires processing a number of bits proportional to $b$, so addition can no longer be treated as a constant-time operation as $b$ grows. Large-integer multiplication also has a cost depending on representation length and the multiplication algorithm used. Therefore, when data can grow in length, include the bit count $b$ in the model instead of only counting arithmetic operations.

In the word-RAM model, an operation on a fixed-width word can be counted as constant. In the bit model, the same operation on a number with thousands of bits needs more detailed analysis. These two results do not contradict each other; they answer two different questions under two different models.

### 4.4. I/O model and parallel model

For data much larger than main memory, the transfer time between main memory and storage devices can dominate. The I/O model usually divides data into blocks, each containing $B$ elements, and counts the number of block transfers. For instance, with $N>0$, sequentially reading $N$ elements requires about $\Theta(1 + N/B)$ block reads if the data is stored contiguously; if the file is empty, no block transfer is needed. In this case, counting the program's additions may not reflect the main cost.

For parallel algorithms, two important quantities are:

- **Work (W):** total number of operations all processors must perform.
- **Span (S):** length of the longest dependency path, i.e., the minimum number of steps along the longest sequential chain of computation.

With $P$ processors, parallel running time is lower-bounded by both $W/P$ and $S$, without fully accounting for scheduling, synchronization, and data communication overhead. Therefore, counting total operations alone is not enough to evaluate parallelizability.

## 5. From primitive operation to cost function

After choosing the operation and model, we count the number of executions in terms of input size. Let $C(n)$ be the number of times the primitive operation is executed on an input of size $n$. The analysis steps are usually:

1. Locate the operation in the pseudocode or source code.
2. Count how many times the loop containing the operation executes; for recursion, set up a recurrence relation for the number of calls or operations.
3. Determine whether the execution count depends on the input data.
4. Separate best, worst, or average cases when the operation count varies with the data.
5. Convert the operation count into a cost function according to the stated model.

If only one primitive operation is measured with unit cost, the cost function can simply be $C(n)$. If multiple operation types are counted, use a weighted sum. Only afterwards simplify to asymptotic notation such as $O(n)$, $\Theta(n^2)$, or $\Omega(n\log n)$, depending on the result and the type of bound under consideration.

Input cases should not be ignored. An algorithm may stop as soon as it finds a result, so the operation count varies by element position or data structure. It is also necessary to distinguish:

- **Best case:** the fewest operations among inputs of the same size.
- **Worst case:** the most operations among inputs of the same size.
- **Average or expected case:** the average number of operations under a clearly stated input distribution.

Average does not mean arbitrarily averaging the best case and the worst case. To compute expectation, the probability distribution or probabilistic assumption must be specified.

## 6. Example 1: Choosing comparison for linear search

Consider an algorithm searching for value `x` in an array `A` of $n$ elements. We choose the primitive operation to be **comparing `A[i]` with `x`** because each element is checked using this comparison and the comparison result determines whether the algorithm can stop.

```text
LinearSearch(A, x):
    n = length(A)
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return -1
```

Let $C(n)$ be the number of key comparisons. If `x` appears at position $k$, with 0-based indexing, the algorithm performs $k+1$ comparisons. If it does not appear, the algorithm performs $n$ comparisons.

| Case | Number of key comparisons |
|---|---:|
| Found at the first element | $1$ |
| Found at position $k$ | $k+1$ |
| Not found | $n$ |
| Worst case | $n$ |

The best case has $C(n)=1$ when $n\geq 1$. The worst case has $C(n)=n$, so the number of comparisons in the worst case is $\Theta(n)$.

If `x` is known to be present and its position is uniformly distributed across the $n$ positions, the expected number of comparisons is:

\[
\mathbb{E}[C(n)] = \frac{1+2+\cdots+n}{n} = \frac{n+1}{2}
\]

If the probability that `x` is present is $q$, and when present its position is uniformly distributed, while when absent the algorithm must check the entire array, we have:

\[
\mathbb{E}[C(n)] = q\frac{n+1}{2} + (1-q)n
\]

The expectation formulas above depend on the stated distribution assumptions. If data typically places the target element near the start of the array, the actual expectation will differ.

In the RAM model with fixed-size elements, each comparison is counted as one unit. Then the number of comparisons is an appropriate measure for the time order of linear search. However, if each element is a string of maximum length $L$, a string comparison may have to inspect up to $L$ characters. In that case, string length must be included or a weighted cost model must be used; one should not automatically treat each string comparison as $O(1)$.

## 7. Example 2: Multiple operation types in matrix multiplication

Assume $n\geq 1$. Consider multiplying two square matrices $A$ and $B$, each of size $n\times n$. The element in row $i$, column $j$ of the result matrix is the sum of $n$ corresponding products.

```text
MatrixMultiply(A, B):
    for i = 0 to n - 1:
        for j = 0 to n - 1:
            s = A[i][0] * B[0][j]
            for k = 1 to n - 1:
                s = s + A[i][k] * B[k][j]
            C[i][j] = s
    return C
```

We can choose scalar multiplication as the primitive operation. Each element of $C$ needs $n$ multiplications and there are $n^2$ result elements, so the total number of multiplications is:

\[
M(n) = n^2\cdot n = n^3
\]

If we choose addition as the primitive operation, each result element needs $n-1$ additions to sum the products, so:

\[
A(n) = n^2(n-1)
\]

Both choices are reasonable, but they measure two different types of operations. If each multiplication and addition has constant cost $c_m$ and $c_a$ respectively, we can describe the arithmetic cost portion by:

\[
T_{\text{arithmetic}}(n) = c_m n^3 + c_a n^2(n-1)
\]

Under the RAM model and constant cost for scalar operations, the running time, including loop control cost, has order $\Theta(n^3)$. If the elements are large integers, the cost of multiplication and addition depends on their bit counts; in that case, one must switch to the bit model or include bit length in the cost function.

This example shows that a primitive operation is an analytical choice. The writer must state that choice, and can count multiple operation types when a more accurate cost description is needed.

## 8. Measuring memory, I/O, and empirical time

Algorithm analysis is not only about time. Suitable measurement units must also be specified for the resource of interest.

**Memory:** Can be counted in memory cells, machine words, or bytes. For auxiliary space complexity, usually the peak additional memory used during execution is counted, excluding the input storage region. However, some sources count both input and output; therefore, the convention must be stated. Peak memory differs from the total bytes allocated over the entire run: memory freed and then reallocated can make total allocation large without occupying that amount of memory simultaneously.

**I/O:** Can count the number of block reads/writes, bytes transferred, or access requests. For systems processing large files, the number of block transfers is often more meaningful than the number of arithmetic operations. The block size and assumptions about data layout must be stated.

**Empirical time:** Can be measured in seconds, milliseconds, or processor cycles. Results depend on processor, memory, operating system, compiler, compilation flags, test data, and system load. A timing measurement is evidence of a run under specific conditions; it does not by itself prove an asymptotic bound for all inputs.

To compare theory with practice, one can add a counter for the primitive operation and run across multiple sizes and data patterns. The counter helps verify the operation count; the clock helps observe actual time. The two measurements answer different questions and should be recorded separately.

## 9. Common pitfalls

- **Choosing an operation that is easy to count but does not represent the work.** For example, counting only assignments in an algorithm whose main cost lies in reading data from disk.
- **Not stating the model.** Saying a multiplication is one unit without stating whether numbers have fixed width or are large integers leaves the result without applicability conditions.
- **Using only one input parameter.** For graphs, omitting the number of edges can lose most information about the scale of work.
- **Changing the operation mid-analysis.** If comparisons are counted initially but the result is later interpreted as memory accesses, the argument is no longer consistent.
- **Equating operation count with seconds.** One million operations do not correspond to a fixed time interval on every machine and every program.
- **Computing an average without stating the distribution.** Expectation is only meaningful when the probabilistic assumption on inputs is specified.
- **Ignoring the cost of variable-length data.** String comparison, big-integer arithmetic, and long-record processing can take more work than a single primitive operation on a machine word.

## 10. Pre-conclusion checklist

Before publishing analysis results, check yourself:

- [ ] Described the input and necessary size parameters.
- [ ] Stated the primitive operation or operation types counted.
- [ ] Specified the cost unit and assumed computer model.
- [ ] Explained why the chosen operation reflects the algorithm's work.
- [ ] Counted operation executions accurately according to loop structure, stopping conditions, or recursion.
- [ ] Distinguished best, worst, and expected cases when needed.
- [ ] Checked whether the cost of a single operation depends on data length.
- [ ] Separated operation-counting results from empirical time measurements.

## 11. Practice exercises

**Exercise 1.** An algorithm scans an array from left to right to find the minimum element. It initializes `minValue = A[0]`, then compares each remaining element with `minValue` and updates if needed. Choose the primitive operation and determine the number of comparisons in terms of $n$, for $n\geq 1$.

**Suggested answer:** Choose comparing two values. The first element is used for initialization so the remaining loop performs exactly $n-1$ comparisons. The number of comparisons is $C(n)=n-1$, which is in $\Theta(n)$. The number of updates to `minValue` depends on the data ordering and is a different quantity.

**Exercise 2.** A program sequentially reads $N$ records from a file. The storage device transfers one block of $B$ records at a time. If the file is stored contiguously, what cost unit should be chosen to evaluate the data-reading portion?

**Suggested answer:** Choose one block transfer as the I/O cost unit. For $N>0$, the number of block reads is approximately $\lceil N/B\rceil$, which is in $\Theta(1+N/B)$; if the file is empty, the number of block reads is 0. Counting comparisons or assignments in the program does not directly reflect the amount of data transferred from storage.

**Exercise 3.** An algorithm adds two integers of length at most $b$ bits. Why should we not assume by default that addition always has constant cost?

**Suggested answer:** In the word-RAM model, addition on a fixed-width word is usually counted as $O(1)$. However, when $b$ grows and integers require multiple machine words, the algorithm must process multiple bits or multiple words. In the bit model, the cost of addition depends on $b$, usually growing linearly with the number of bits. A model matching the value range under consideration must be chosen.

## Conclusion

Choosing a primitive operation lays the foundation for all cost counting. A good choice must be tied to the algorithm's task, countable, and appropriate for the resource being evaluated. The cost unit must go hand in hand with the computational model: RAM, weighted cost, bit complexity, I/O, or parallel. Only when these assumptions are stated clearly do the cost function and asymptotic conclusions become meaningful, verifiable, and fairly comparable.
