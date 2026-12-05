# Comparing constant, logarithmic, linear, and linearithmic growth

When evaluating an algorithm, the important question is not only how fast a program runs on one specific dataset, but also how time and memory change as the input size increases. An algorithm that processes a few hundred elements very quickly can become unsuitable when it has to process millions of elements. Growth-rate analysis helps predict that change and compare different ways of solving the same problem.

This lesson belongs to the **Growth Rates** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module teaches how to analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. Evaluation also needs to consider lower bounds, problem hardness, parallel algorithms, I/O cost, and empirical measurement. The four growth rates compared here form the foundation for carrying out those evaluations.

## 1. Input size and growth rate

Let \(n\) be the input size. Depending on the problem, \(n\) can be the number of elements in an array, the number of characters in a string, the number of records to process, or the number of vertices of a graph. For graphs, a single variable \(n\) is sometimes not enough: the number of edges \(m\) can also significantly affect the cost.

We usually describe running time by \(T(n)\), that is, the number of basic operations that the algorithm performs on an input of size \(n\). Auxiliary memory is similarly described by \(S(n)\). A basic operation may be a comparison, an assignment, an element access, or another operation appropriate to the algorithm being analyzed.

In the simple RAM model, we assume operations on a memory word have constant cost. This is a useful model for comparing algorithm structure, but it does not fully describe every cost of a real computer. Disk accesses, network data transfers, memory allocation, and cache latency can change actual running time.

Asymptotic analysis focuses on the trend when \(n\) is sufficiently large. We care about whether a function grows fast or slowly, rather than trying to predict the exact number of milliseconds on a specific machine. The four common groups have the growth order:

\[
1 \prec \log n \prec n \prec n\log n.
\]

The symbol \(\prec\) here means that the function on the left grows slower than the function on the right as \(n\) approaches infinity.

## 2. Constant growth: \(\Theta(1)\)

An algorithm has constant time growth if the number of operations does not depend on the input size. We write \(T(n)=\Theta(1)\).

For example, if an array supports indexed access in the RAM model, retrieving an element at a known position takes only a fixed number of operations:

~~~text
gia_tri = mang[vi_tri]
~~~

Reading a fixed-length field from a record is also usually regarded as constant time. Similarly, checking a simple condition or swapping two variables requires a fixed number of operations.

"Constant" does not mean the operation is instantaneous. An operation may take a microsecond or longer, but if that cost does not grow with \(n\), the asymptotic model still classifies it as \(\Theta(1)\).

Attention must be paid to assumptions about data size. If you take a string and copy the entire string, the cost depends on the length of the string and is no longer constant. If you compute the length of an array by traversing every element, that operation is linear; if the data structure already stores the length, reading the length field can be constant.

Appending an element to a dynamic array usually has constant cost, but when the buffer runs out of space, the system must allocate a larger memory region and copy the old elements. Therefore, an individual append can take \(\Theta(n)\), whereas the amortized average cost over a sequence of many appends is \(\Theta(1)\). This is an example showing the need to distinguish the time of a single operation from the amortized cost of an entire sequence of operations.

## 3. Logarithmic growth: \(\Theta(\log n)\)

Logarithmic time usually appears when each step reduces the size of the remaining part of the problem to be processed by a fixed ratio, such as halving.

### 3.1. Binary search

Binary search applies to an already sorted sequence. Each time the middle element is compared with the target value, the algorithm eliminates about half of the remaining range.

~~~text
trai = 0
phai = n - 1

while trai <= phai:
    giua = floor((trai + phai) / 2)
    if mang[giua] == x:
        return giua
    if mang[giua] < x:
        trai = giua + 1
    else:
        phai = giua - 1

return KHONG_TIM_THAY
~~~

After \(k\) halvings, the number of remaining elements does not exceed roughly \(n/2^k\). The process ends when the range has at most one element left:

\[
\frac{n}{2^k}\leq 1
\quad\Longrightarrow\quad
k\geq \log_2 n.
\]

Therefore the number of loop iterations is \(\Theta(\log n)\). If found immediately on the first comparison, the best case can be \(\Theta(1)\); the worst-case time bound remains \(\Theta(\log n)\).

### 3.2. Loops that multiply or divide a counter variable

A loop with a variable that doubles after each iteration also runs according to the number of doublings needed to reach \(n\):

~~~text
k = 1
while k < n:
    xu_ly_mot_buoc()
    k = 2 * k
~~~

After \(i\) iterations, \(k=2^i\). The stopping condition occurs when \(2^i\geq n\), so the number of iterations is \(\lceil\log_2 n\rceil\), that is, \(\Theta(\log n)\).

Conversely, if a variable is halved until it equals zero or is less than one, the number of iterations also has logarithmic growth order. When analyzing loops, track the number of exponential changes rather than only counting lines of code.

### 3.3. Base of the logarithm

In algorithm analysis, \(\log n\) is often written without specifying a base. For all fixed bases \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

The two expressions differ only by a constant factor, so they belong to the same class \(\Theta(\log n)\). Base 2 naturally appears in halving algorithms, but changing to base 10 or base \(e\) does not alter the asymptotic growth class.

## 4. Linear growth: \(\Theta(n)\)

Linear time grows proportionally with the number of input elements. If the number of operations to be performed is approximately a constant times \(n\), we have \(T(n)=\Theta(n)\).

For example, summing the elements of an array requires examining every element:

~~~text
tong = 0
for moi_phan_tu trong mang:
    tong = tong + moi_phan_tu
return tong
~~~

The loop runs exactly \(n\) times. Each iteration performs a constant number of operations, so:

\[
T(n)=c_1n+c_2=\Theta(n).
\]

Finding the maximum value in an unsorted array also requires linear time: in the general case, the algorithm must check every element to be sure it does not miss the maximum value. Traversing a list to filter elements satisfying a condition is also usually \(\Theta(n)\).

A loop running from 1 to \(n\) usually produces linear cost if the loop body has constant cost. However, if the loop body calls a procedure that takes \(\Theta(\log n)\), the total cost becomes \(\Theta(n\log n)\). Therefore, one cannot look only at the outermost loop count; one must also analyze the cost inside.

## 5. Linearithmic growth: \(\Theta(n\log n)\)

The \(n\log n\) group, also called linear-times-logarithmic or linearithmic, often appears in divide-and-conquer algorithms that have \(\Theta(n)\) work at each level and \(\Theta(\log n)\) levels.

### 5.1. Merge sort

Merge sort splits the sequence into two halves, sorts each half, and then merges the two sorted subsequences. At one level of recursion, the total number of elements processed during merging is \(n\), so the work of that level is \(\Theta(n)\). Halving produces about \(\log_2 n\) levels before the subsequences have only one element left.

The recurrence relation has the form:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d,
\]

where \(c,d\) are positive constants. The recursion tree can be visualized as follows:

~~~text
Cap 0:                 n
                     /   \
Cap 1:             n/2     n/2
                   / \     / \
Cap 2:           ...       ...
                  ...
Cap cuoi:       cac day con kich thuoc 1
~~~

At each level, the total size of the sequences to be merged remains \(n\). There are \(\Theta(\log n)\) levels, therefore:

\[
T(n)=\Theta(n)\cdot\Theta(\log n)
     =\Theta(n\log n).
\]

Merge sort has \(\Theta(n\log n)\) time in the best, average, and worst cases under the standard implementation. It usually requires an extra \(\Theta(n)\) auxiliary memory to merge the sequences.

### 5.2. Nested loop with a logarithmic inner loop

Consider the structure:

~~~text
for i = 1 to n:
    k = 1
    while k < n:
        xu_ly_mot_buoc()
        k = 2 * k
~~~

The outer loop runs \(n\) times. For each iteration of the outer loop, the inner loop runs \(\Theta(\log n)\) times. The total number of executions of the inner body is:

\[
n\cdot\Theta(\log n)=\Theta(n\log n).
\]

This is the product of the iteration counts of two nested loops. It differs from two loops that each run \(n\) times, which usually produce \(\Theta(n^2)\) operations.

## 6. Quantitative comparison and growth order

The following table uses base-2 logarithms for illustration. The values are the relative operation counts of each function, not actual running times.

| Size \(n\) | \(\log_2 n\) | \(n\) | \(n\log_2 n\) |
|---:|---:|---:|---:|
| 16 | 4 | 16 | 64 |
| 1,024 | 10 | 1,024 | 10,240 |
| 1,000,000 | about 19.93 | 1,000,000 | about 19,931,569 |

When \(n\) increases from 1,024 to 1,000,000, the logarithmic function only increases from 10 to about 19.93. The linear function grows in proportion to \(n\), while \(n\log n\) grows faster than linear because it also has the logarithmic factor.

The ordering can be proven by examining the ratios:

\[
\lim_{n\to\infty}\frac{\log n}{1}=\infty,
\qquad
\lim_{n\to\infty}\frac{n}{\log n}=\infty,
\qquad
\lim_{n\to\infty}\frac{n\log n}{n}=\infty.
\]

Therefore, for sufficiently large \(n\):

\[
\Theta(1)\;<\;\Theta(\log n)\;<\;\Theta(n)\;<\;\Theta(n\log n)
\]

in growth rate. The less-than sign in this expression denotes growth rate, not a claim that every program in the left class always runs faster than every program in the right class on every input.

## 7. \(O\), \(\Omega\), and \(\Theta\) notation

Growth classes are usually described using three asymptotic notations:

- \(O(g(n))\) is an asymptotic upper bound: from a sufficiently large size onward, the cost function grows no faster than a constant times \(g(n)\).
- \(\Omega(g(n))\) is an asymptotic lower bound: from a sufficiently large size onward, the cost function is at least a positive constant times \(g(n)\).
- \(\Theta(g(n))\) is a tight bound: the function has both an upper bound \(O(g(n))\) and a lower bound \(\Omega(g(n))\).

Examples:

\[
7n+20=\Theta(n),\qquad
3n\log n+5n=\Theta(n\log n).
\]

Constant coefficients and lower-order terms do not change the \(\Theta\) class when \(n\) is sufficiently large. In the second example, \(n\log n\) grows faster than \(n\), so the \(5n\) term does not determine the eventual growth rate.

One must use the notation that matches the claim being made. Saying an algorithm has \(O(n)\) time only asserts a linear upper bound; that algorithm might actually run in \(\Theta(1)\), \(\Theta(\log n)\), or \(\Theta(n)\). If both linear upper and lower bounds have been proven, the more accurate expression is \(\Theta(n)\).

Logarithms are usually considered only for sufficiently large positive \(n\). In actual code, an expression like \(\log(n+1)\) may be more convenient to avoid the \(n=0\) case, but for large \(n\), \(\log(n+1)\) and \(\log n\) have the same growth rate.

## 8. Constant factors, crossover points, and practical performance

Asymptotic analysis drops constant factors, but real computers still pay the cost for them. Suppose two algorithms have estimated operation counts:

\[
T_A(n)=8n,\qquad T_B(n)=n\log_2 n.
\]

For \(n=128\), we have \(T_A=1,024\) and \(T_B=896\), so algorithm B's expression is smaller. For \(n=1,024\), we have \(T_A=8,192\) and \(T_B=10,240\), so algorithm A is smaller. The two expressions switch order around \(\log_2 n=8\), that is, \(n=256\).

This example shows that an \(n\log n\) algorithm can compete well over a certain size range, while a linear algorithm can dominate when the input is larger. On real machines, the crossover point also depends on the cost of individual operations, memory access patterns, cache utilization, data allocation, the compiler, and hardware.

Therefore, asymptotic analysis and empirical measurement answer two complementary questions. Asymptotic analysis tells us the trend as scale increases; empirical measurement tells us the cost on a specific deployment environment. One should neither infer exact running time from \(O\) notation alone, nor conclude that an algorithm scales well from a single measurement on a small input.

## 9. Best, average, and worst-case time

An algorithm can perform different numbers of operations on inputs of the same size. Therefore, when stating complexity, it is necessary to specify which case is being considered:

- **Best case**: the most favorable input within the scope under consideration.
- **Average or expected case**: the average cost over an input distribution or over the algorithm's internal randomness; it must be stated clearly what is being averaged over.
- **Worst case**: the largest cost among inputs of that size.

Binary search can terminate after a single comparison if the element is right in the middle, yet the worst case is still \(\Theta(\log n)\). Linearly scanning an unsorted array can find the element at the very beginning in the best case, yet the worst case is \(\Theta(n)\).

A randomized sorting algorithm can have \(\Theta(n\log n)\) expected time yet \(\Theta(n^2)\) worst-case time, depending on the algorithm and how the pivot is chosen. Expectation under randomization must not be equated with amortized cost: expectation relies on a probability model, whereas amortized analysis evaluates the total cost of a sequence of operations even when there is no probability.

## 10. Lower bounds and problem limits

An algorithm's growth rate needs to be placed alongside the lower bound of the problem itself. A lower bound indicates the amount of work that any algorithm in a given model of computation must perform.

For example, if the input is an unsorted array and we need to determine the maximum element, in the worst case every element must be checked. If one unread element is skipped, that element could be larger than all the elements seen so far. Therefore the problem has a lower bound of \(\Omega(n)\) checks; the \(\Theta(n)\) array-scanning algorithm achieves this bound and is optimal in growth order in that model.

For comparison-based sorting, there is a lower bound of \(\Omega(n\log n)\) comparisons in the worst case. Merge sort achieves \(\Theta(n\log n)\), and is thus asymptotically optimal in order within the comparison-based sorting model. This conclusion carries specific assumptions: if keys are integers in a bounded value domain, some algorithms that do not rely solely on comparisons can have different costs, for example depending on \(n\) and the key-domain size.

Lower bounds help distinguish an algorithm that is not yet good from a problem that inherently requires a lot of work. If an algorithm already meets the appropriate lower bound, significant improvement may require changing the model, exploiting special structure of the data, or changing the output requirements.

## 11. Memory, I/O cost, and parallel processing

### 11.1. Time and memory are two separate quantities

Two algorithms with the same \(\Theta(n\log n)\) time can still use very different amounts of memory. Standard merge sort needs \(\Theta(n)\) auxiliary memory for merging; an in-place sort may need only \(\Theta(1)\) or \(\Theta(\log n)\) auxiliary memory, depending on the algorithm and how the recursion stack is counted.

Iterative binary search has \(\Theta(1)\) auxiliary memory, whereas the recursive version typically uses \(\Theta(\log n)\) call stack. When evaluating a solution, time and memory should be reported separately, while specifying whether input data, buffers, and stack are counted in auxiliary memory.

### 11.2. I/O cost

The RAM model treats a single element access as having constant cost. When data resides on disk or a block-based storage device, data transfer cost can matter more than CPU operation count.

Let \(B\) be the number of elements that can be transferred in one block. Sequentially scanning \(n\) elements requires about \(\Theta(n/B)\) block transfers. Binary search on an array residing on disk may require \(\Theta(\log n)\) random block accesses; the B-tree structure is designed to have a large branching factor and reduce the number of access levels. For data larger than main memory, external sorting usually organizes reads and writes into sequential passes. Thus two algorithms with the same CPU operation count can still have substantially different actual running times due to I/O access patterns.

### 11.3. Parallel algorithms

When \(p\) processors are available, running time also depends on the total amount of work and the length of the sequential dependency chain. Let \(W(n)\) be the total work and \(D(n)\) be the critical-path length, i.e., the minimum number of sequential steps along the longest dependency path. A commonly used lower bound is:

\[
T_p(n)\geq \max\left(\frac{W(n)}{p},D(n)\right).
\]

If the work is linear, dividing it evenly across multiple processors can reduce the work per processor, but coordination overhead and the critical path remain. Parallel sum reduction can have \(\Theta(n)\) total work and \(\Theta(\log n)\) depth when organized as a tree. Increasing the number of processors indefinitely does not decrease time indefinitely, because eventually the critical path, communication cost, or synchronization cost will dominate.

Therefore, one cannot simply divide sequential complexity by the number of processors and treat that as actual running time. One must consider how divisible the work is, data dependencies, data transfer overhead, and the useful number of processors.

## 12. Empirical measurement to verify predictions

Measurement helps check whether a specific implementation exhibits the trend predicted by analysis. A useful measurement procedure consists of the following steps:

1. Clearly define \(n\) and how inputs are generated. If data has multiple forms, prepare datasets representative of each form.
2. Increase sizes exponentially, such as doubling \(n\) after each measurement. This choice helps observe growth rates across multiple scales.
3. Measure multiple times under similar conditions, eliminating or recording the effects of startup, compilation, caching, and background tasks. Use the median or percentiles to reduce the impact of anomalous runs.
4. Record time, peak memory, and environmental factors such as processor, RAM capacity, program version, and runtime configuration.
5. Compare growth ratios between sizes, rather than looking at only a single time figure.

If \(n\) is doubled, ideal functions tend to change as follows:

| Cost function | Approximate ratio when replacing \(n\) by \(2n\) |
|---|---:|
| \(1\) | \(1\) |
| \(\log_2 n\) | \((\log_2 n+1)/\log_2 n\) |
| \(n\) | \(2\) |
| \(n\log_2 n\) | \(2(\log_2 n+1)/\log_2 n\) |

For large \(n\), the ratio of the logarithmic function approaches 1, the linear ratio equals 2, and the \(n\log n\) ratio is slightly larger than 2 and also approaches 2. These are signals to cross-check against measured data. System noise, memory limits, compiler optimizations, and changes in cache behavior can cause measurements to deviate from the simple model.

Measurement does not replace correctness proofs or asymptotic analysis. A finite dataset cannot prove that an algorithm has \(\Theta(n)\) complexity for all inputs. Conversely, asymptotic analysis cannot give the exact latency of a service on specific hardware. Both analysis and experimentation must be used to make informed decisions.

## 13. Procedure for analyzing an algorithm

When encountering a new algorithm, one can proceed in the following sequence:

1. **Identify the input**: state clearly what \(n\) represents; if there are multiple parameters such as number of vertices and number of edges, keep them separate.
2. **Choose the operation to count**: identify the comparison, access, arithmetic operation, or data transfer that represents the cost.
3. **Count loops**: determine the iteration count of each loop. Loops incrementing by one unit usually suggest linear; loops multiplying or dividing by a fixed ratio usually suggest logarithmic.
4. **Analyze nesting**: multiply iteration counts when loops are genuinely nested; use a summation when the inner loop's iteration count varies with the outer loop.
5. **Analyze recursion**: set up a recurrence relation, identifying the branching factor, subproblem size, and work at each level.
6. **Specify the case**: state whether it is best, average/expected, or worst case, and assumptions about the input distribution if any.
7. **Analyze memory**: count auxiliary data, buffers, and the recursion stack.
8. **Compare against lower bounds and runtime environment**: check whether the algorithm meets an appropriate lower bound, whether the data exceeds RAM, and what parts can be parallelized.
9. **Benchmark**: run on increasing sizes and compare the trend against the analyzed model.

## 14. Common misconceptions

- **Assuming every loop is linear**: a loop that doubles a counter variable is usually logarithmic; a linear loop containing a logarithmic loop is usually \(n\log n\).
- **Confusing two nested loops with \(n\log n\)**: if both run \(n\) times, the total number of iterations is usually \(n^2\).
- **Ignoring the cost inside the loop body**: a loop running \(n\) times does not guarantee \(\Theta(n)\) time if each iteration calls an operation whose cost depends on \(n\).
- **Treating \(O(n)\) as always being \(\Theta(n)\)**: \(O(n)\) is only an upper bound; concluding a tight bound requires a lower bound as well.
- **Assuming constant factors do not matter in practice**: coefficients do not change the asymptotic class, but they can decide which algorithm is faster at deployment scale.
- **Equating time with memory**: the two quantities must be analyzed independently.
- **Equating expectation with amortization**: one quantity is based on a probability distribution; the other distributes the total cost of a sequence of operations.
- **Measuring only one input size**: a single measurement point does not reveal the scaling trend.

## 15. Self-check

**Question 1.** An algorithm accesses exactly one array element using a known index. In the RAM model, which class does the time of this operation belong to?

**Answer:** \(\Theta(1)\), because the number of operations does not depend on the number of elements in the array under the model's array-access assumption.

**Question 2.** A loop starts with \(k=1\), multiplies \(k\) by 2 each iteration, and stops when \(k\geq n\). Which class does the number of iterations belong to?

**Answer:** \(\Theta(\log n)\), because after \(i\) iterations, \(k=2^i\), so roughly \(\log_2 n\) doublings are needed.

**Question 3.** An algorithm traverses all \(n\) elements and performs a fixed number of operations per element. Which class does the time belong to?

**Answer:** \(\Theta(n)\), because there are \(n\) processing steps with constant cost each.

**Question 4.** An outer loop runs \(n\) times; in each iteration, an inner loop doubles a counter variable until it reaches \(n\). Which class does the time belong to if the inner body has constant cost?

**Answer:** \(\Theta(n\log n)\), because there are \(n\) outer iterations and \(\Theta(\log n)\) inner iterations per outer iteration.

**Question 5.** Why does standard merge sort have \(\Theta(n\log n)\) time?

**Answer:** Each level of the recursion tree processes a total of \(\Theta(n)\) elements during merging, and halving creates \(\Theta(\log n)\) levels. Multiplying the two quantities yields \(\Theta(n\log n)\).

**Question 6.** If an algorithm has \(O(n)\) time, can we conclude its time is \(\Theta(n)\)?

**Answer:** No. \(O(n)\) only indicates a linear upper bound. One must also prove a lower bound \(\Omega(n)\) before concluding \(\Theta(n)\).

**Question 7.** Why can a linear algorithm run slower than an \(n\log n\) algorithm on small inputs?

**Answer:** Constant factors, initialization costs, and the cost of individual operations can be larger in the linear algorithm. Asymptotic notation describes the trend when \(n\) is sufficiently large, and does not determine the time ordering at all sizes.

**Question 8.** When data resides on disk, why is CPU operation count insufficient to compare two algorithms?

**Answer:** The number of block reads/writes and whether the access pattern is sequential or random can dominate the running time. I/O cost must be considered alongside CPU time.

## Conclusion

The four growth classes describe four common scaling patterns: constant is independent of \(n\), logarithmic grows slowly as the problem repeatedly shrinks by a ratio, linear processes work proportional to the input, and \(n\log n\) typically combines linear work per level with a logarithmic number of levels. Growth order helps predict scalability, but a complete evaluation must also consider constant factors, input cases, memory, lower bounds, I/O cost, parallelism, and measurement results in the real environment.
