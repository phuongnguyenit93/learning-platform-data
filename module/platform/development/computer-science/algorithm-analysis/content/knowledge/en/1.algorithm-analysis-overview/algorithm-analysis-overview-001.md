# What algorithm analysis is and the questions it answers

Algorithm analysis is the process of determining whether an algorithm solves a problem correctly, how many resources it needs to run, and how those costs change as the input grows larger. This is the foundation for evaluating a solution before implementation, choosing among multiple approaches, and predicting a system's scalability.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. This module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. The scope also includes lower bounds, problem difficulty, parallel algorithms, I/O cost, and empirical measurement. Therefore, algorithm analysis is not just counting the number of loops: we need to choose an appropriate model, state assumptions clearly, and examine both theoretical behavior and actual runtime results.

## Learning objectives

After this lesson, you can:

- Explain what algorithm analysis is and distinguish correctness from efficiency.
- Identify the input size, computation model, and case type being analyzed.
- Read and use \(O\), \(\Omega\), and \(\Theta\) to describe the growth rate of costs.
- Estimate time and memory from loops, recursion, and operations on data structures.
- Recognize when amortized, probabilistic, lower-bound, parallel, or I/O analysis is needed.
- Design comparable and explainable empirical measurements.

## 1. What questions does algorithm analysis need to answer?

When examining an algorithm, ask the following questions in order:

1. **What are the problem and input contract?** What data is allowed to appear? What conditions must the output satisfy? Are there assumptions such as a sorted array, a connected graph, or non-negative values?
2. **Does the algorithm always produce the correct result?** Does the result satisfy the specification for every valid input? Does the algorithm terminate?
3. **How large is the input?** Do we measure size by the number of elements, the number of characters, the number of vertices and edges, or the number of bits to represent an integer?
4. **How do resources grow?** How do running time, auxiliary memory, number of data accesses, or number of data block transfers grow with input size?
5. **Which case is being considered?** The most favorable input, the least favorable input, the average over a distribution, or the expectation over the algorithm's random choices?
6. **Are there any theoretical limits?** What level can the best algorithm achieve in the model under consideration? Is there a lower bound proving that one cannot do better?
7. **Do the results fit the real-world environment?** Does the system have enough RAM? Does the data fit in main memory? Can multiple processors be utilized? Do measurements confirm the predicted trend?

Not every problem needs deep answers to all seven questions. However, stating the relevant questions and the assumptions behind the answers helps avoid comparing results under different conditions.

## 2. Defining the problem and input size

Analysis is only meaningful when we know exactly what the algorithm receives and what it must produce. A problem description should state:

- **Input domain:** the values or data structures that are accepted.
- **Output:** the result to return or the state to produce.
- **Validity conditions:** the preconditions that the algorithm is allowed to assume.
- **Input size:** the quantity representing the amount of information the algorithm must process.

The symbol \(n\) is commonly used for input size, but \(n\) is not always a single number:

| Input type | Common size |
| --- | --- |
| Array or list | Number of elements \(n\) |
| String | Number of characters or bytes |
| Graph | Number of vertices \(V\) and number of edges \(E\) |
| Matrix | Number of rows \(r\) and number of columns \(c\) |
| Very large integer | Number of bits needed to represent that number |
| Set of queries on data | Data size \(n\) and number of queries \(q\) |

Choosing the wrong size can lead to wrong conclusions. For example, an integer with a very large value does not necessarily have an input size corresponding to its value. If the algorithm performs operations on the binary representation, the number of bits \(b\) is the quantity that reflects the data length. An algorithm looping from 1 to the value \(x\) can take \(O(x)\) steps, whereas \(x\) is represented using only about \(\log_2 x\) bits.

For graphs, using only \(V\) can hide the impact of the number of edges. An algorithm traversing every edge typically has a cost related to \(V+E\), while an algorithm on an adjacency matrix may examine up to \(V^2\) positions. Keep multiple parameters if they are independent and significantly affect the cost.

## 3. Correctness: does the algorithm solve the problem correctly?

Correctness is the first requirement. A program that runs very fast but returns a wrong result is still not a valid solution.

We typically describe an algorithm's contract using:

- **Precondition:** what must be true before the algorithm starts.
- **Postcondition:** what must be true when the algorithm finishes.

Proving correctness requires showing that for every input satisfying the precondition, the algorithm terminates and the result satisfies the postcondition. It can be split into two parts:

- **Partial correctness:** if the algorithm terminates, then the result satisfies the specification.
- **Termination:** the algorithm actually stops after a finite number of steps.

When combined, we have total correctness.

### Loop invariants

A loop invariant is a statement that is always true at a specific point in every iteration. A common proof method consists of three steps:

1. **Initialization:** the invariant is true before the first iteration.
2. **Maintenance:** if the invariant is true before an iteration and the loop body runs, it remains true at the next iteration.
3. **Termination:** when the loop stops, the invariant together with the stopping condition implies the postcondition.

For example, finding the position of value \(x\) in an array \(A\) with \(n\) elements:

~~~text
LINEAR-SEARCH(A, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return -1
~~~

At the start of the iteration with index \(i\), the invariant is: **no position in the range from 0 to \(i-1\) contains \(x\)**. The invariant holds initially because this range is empty. If \(A[i]\) differs from \(x\), moving to \(i+1\) preserves the invariant. If \(x\) is found, the algorithm returns a valid position containing that value. If the loop finishes without returning, every element has been checked and differs from \(x\), so returning \(-1\) is correct.

The loop also terminates because the index \(i\) increases by one and is bounded by \(n-1\). This example shows that proving correctness often requires understanding the meaning of each variable and the stopping condition, rather than just looking at test-run results.

For recursive algorithms, we often use induction on the problem size: prove the base case is correct, then assume calls with smaller sizes are correct and prove that the current call produces the correct result. At the same time, we must prove that each recursive branch moves closer to the base case to guarantee termination.

## 4. Efficiency: how are time and memory measured?

In the basic analysis model, we count the number of primitive operations such as comparisons, assignments, additions, or element accesses. Each operation is assumed to have constant cost. This is an abstract model that helps compare solutions without depending directly on the speed of a specific machine.

Let \(T(n)\) be the computation time as a function of input size \(n\). Let \(S(n)\) be the amount of memory needed. These two functions describe two different types of resources:

- **Time:** the number of steps or total operation cost the algorithm performs.
- **Memory:** the amount of space needed during execution, usually focusing on auxiliary memory beyond the input data.

Actual cost also depends on the processor, compiler, operating system, data structures, cache, memory allocation, and data characteristics. The operation-counting model does not predict the exact number of milliseconds, but it helps understand trends as scale increases.

### Best, worst, and average cases

For the same size \(n\), different inputs can cause the algorithm to perform different numbers of steps:

- **Best case:** the smallest cost among valid inputs of size \(n\).
- **Worst case:** the largest cost among valid inputs of size \(n\).
- **Average case:** the expected or average cost according to a specified input distribution.

With linear search, the best case is when the target element is right at the start of the array, so only one comparison is needed. The worst case is when the element is at the end or does not exist, so up to \(n\) elements must be checked. Thus, the best-case time is \(\Theta(1)\), while the worst-case time is \(\Theta(n)\).

One cannot speak rigorously about average time without stating an input distribution. If every position is equally likely to appear and the element is guaranteed to be found, the average number of comparisons of linear search is \((n+1)/2\), which belongs to \(\Theta(n)\). If the data has a different distribution, the average result may differ.

## 5. Asymptotic notation describes growth rates

When \(n\) is large, we usually care about the growth rate of the cost function rather than specific constants. Asymptotic notation allows comparing algorithms at large scale.

- \(O(g(n))\) is an **asymptotic upper bound**: there exist constants \(c>0\) and \(n_0\) such that \(f(n) \leq c g(n)\) for all \(n \geq n_0\).
- \(\Omega(g(n))\) is an **asymptotic lower bound**: there exist \(c>0\) and \(n_0\) such that \(f(n) \geq c g(n)\) for all \(n \geq n_0\).
- \(\Theta(g(n))\) is an **asymptotically tight bound**: the function belongs to both \(O(g(n))\) and \(\Omega(g(n))\).

Example:

\[
f(n) = 3n^2 + 10n + 7 = \Theta(n^2)
\]

When \(n\) is sufficiently large, the \(n^2\) term dominates the growth rate. The coefficient 3 and lower-order terms do not change the asymptotic class. That does not mean they do not affect running time on small data; they simply do not dominate the growth rate as scale becomes very large.

Some common classes, ordered from slowest to fastest growth rate:

| Class | Common example | Intuitive meaning |
| --- | --- | --- |
| \(\Theta(1)\) | Accessing an array element by index | Cost nearly constant with respect to \(n\) |
| \(\Theta(\log n)\) | Binary search | Each step sharply reduces the search space |
| \(\Theta(n)\) | Traversing an array | Each element is processed a constant number of times |
| \(\Theta(n\log n)\) | Merge sort | Divides the problem into multiple levels, with linear total work per level |
| \(\Theta(n^2)\) | Comparing every pair of elements | Number of pairs grows quadratically |
| \(\Theta(2^n)\) | Enumerating every subset | Number of possibilities grows exponentially |
| \(\Theta(n!)\) | Enumerating every permutation | Number of possible orderings grows extremely fast |

**Big-O is not synonymous with worst case.** \(O\) only speaks about an upper bound. We can describe average time with \(O(n)\), or worst-case time with \(\Theta(n^2)\), depending on the cost function under consideration. When writing conclusions, state the case and resource clearly: for instance, “worst-case time is \(\Theta(n\log n)\)” is clearer than just writing “the algorithm is \(O(n\log n)\)”.

## 6. Loop analysis

For iterative algorithms, determine how many times the loop body runs and the cost per iteration. If the loop body has constant cost, the total time is usually proportional to the number of iterations.

### A single linear loop

~~~text
for i = 0 to n - 1:
    process(A[i])
~~~

The loop body runs \(n\) times, each taking \(O(1)\), so the total time is \(\Theta(n)\).

### Two nested loops

~~~text
for i = 1 to n:
    for j = 1 to n:
        process(i, j)
~~~

Each iteration of the outer loop runs the inner loop \(n\) times. The total number of calls to process is \(n \times n = n^2\), so the time is \(\Theta(n^2)\).

If the inner loop bound depends on \(i\):

~~~text
for i = 1 to n:
    for j = 1 to i:
        process(i, j)
~~~

The number of executions is:

\[
1 + 2 + \cdots + n = \frac{n(n+1)}{2} = \Theta(n^2)
\]

Two nested loops do not automatically mean \(\Theta(n^2)\). One needs to compute the bounds of each loop and how their limits depend on one another.

### Loop growing geometrically

~~~text
i = 1
while i < n:
    process(i)
    i = 2 * i
~~~

After \(k\) iterations, \(i=2^k\). The loop stops when \(2^k \geq n\), so \(k\) is approximately \(\log_2 n\). The time is \(\Theta(\log n)\).

### Sequential loops

If one segment runs in \(\Theta(n)\) and the next segment runs in \(\Theta(n^2)\), the total cost is:

\[
\Theta(n) + \Theta(n^2) = \Theta(n^2)
\]

For sequential segments, we add the costs. For nested loops, we consider the combined number of iterations. For loops with complex conditions, write the total number of executions as a sum or inequality instead of guessing the complexity class from the shape of the source code.

## 7. Analyzing recursive algorithms with recurrence relations

A recursive algorithm solves a problem of size \(n\) by solving one or more subproblems. The cost is often described by a recurrence relation:

\[
T(n) = \text{cost of subcalls} + \text{cost outside subcalls}
\]

Some examples:

| Recurrence | Asymptotic result | Interpretation |
| --- | --- | --- |
| \(T(n)=T(n/2)+\Theta(1)\) | \(\Theta(\log n)\) | Size halved at each level |
| \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) | Two subproblems of half size and total non-recursive work is linear |
| \(T(n)=T(n-1)+\Theta(n)\) | \(\Theta(n^2)\) | Each step reduces size by one but performs linear work |

For the common divide-and-conquer form:

\[
T(n)=aT(n/b)+f(n)
\]

where \(a\) is the number of subproblems, each subproblem has size approximately \(n/b\), and \(f(n)\) is the cost of dividing, combining, and processing outside the subcalls. The Master Theorem provides a quick way to solve many standard cases. Let \(d=\log_b a\):

- If \(f(n)\) grows slower than \(n^d\) by a polynomial factor, then \(T(n)=\Theta(n^d)\).
- If \(f(n)=\Theta(n^d\log^k n)\) with \(k\geq 0\), then \(T(n)=\Theta(n^d\log^{k+1}n)\).
- If \(f(n)\) grows faster than \(n^d\) by a polynomial factor and satisfies an appropriate regularity condition, then \(T(n)=\Theta(f(n))\).

These are standard cases, not rules to apply mechanically to every recurrence. If subproblem sizes are unequal, the number of branches varies, or the cost does not satisfy the theorem's conditions, one must use a recursion tree, substitution, or another method.

Besides time, recursion also uses the call stack. An algorithm with \(\Theta(n)\) time but \(\Theta(n)\) recursion depth can require \(\Theta(n)\) stack memory.

## 8. Memory analysis

When discussing memory, distinguish between:

- **Input memory:** the space holding the data the algorithm receives.
- **Auxiliary space:** additional memory used by the algorithm for processing.
- **Peak memory:** the amount of memory held simultaneously at the moment of highest usage.

For example, linear search on an array can use \(\Theta(1)\) auxiliary space because it only needs a few variables. An algorithm that copies an array into a new array needs \(\Theta(n)\) auxiliary space. Merge sort typically needs extra memory proportional to \(n\) for merging, while the recursive version also needs the call stack.

An algorithm is called in-place when it typically needs only a constant or very small amount of auxiliary memory compared to the input. Still, one must account for the recursion stack and temporary storage; one should not conclude memory is \(O(1)\) merely because the algorithm does not create an explicit auxiliary array.

## 9. Amortized analysis for sequences of operations

A single operation may take a lot of time, but if that operation happens rarely, the average cost over the entire sequence of operations remains small. **Amortized analysis** proves a cost bound for a sequence of operations in the worst case, without needing probabilistic assumptions about the input.

A classic example is appending elements to a dynamic array:

- If the array still has space, appending an element takes \(O(1)\).
- If the array is full, the system allocates a larger region and copies the old elements; that single append alone can take \(O(n)\).
- If capacity is doubled whenever full, large copying does not occur on every append.

Over \(m\) appends, the total number of elements copied across capacity increases forms a geometric series and is bounded by a constant times \(m\). Therefore, the total cost of \(m\) operations is \(O(m)\), implying an amortized cost per operation of \(O(1)\).

There are three common ways to prove amortized bounds:

1. **Aggregate method:** directly compute the total cost of the whole sequence and divide by the number of operations.
2. **Accounting method:** charge an amortized fee on cheap operations to accumulate credit to pay for expensive operations later.
3. **Potential method:** assign a potential function to the state of the data structure and use potential changes to distribute costs.

An amortized cost of \(O(1)\) does not mean every append runs in constant time. It guarantees that the total cost of the sequence of operations has a linear bound. This is also not probabilistic average time: amortized analysis is a guarantee on a sequence of operations in the worst case.

## 10. Probabilistic analysis and randomized algorithms

Some algorithms use random choices to avoid systematic worst-case behavior or to simplify the solution. Then, cost can be a random variable and we analyze the expected value:

\[
\mathbb{E}[T(n)] = \text{expected running time}
\]

For example, randomized quicksort picks the partition pivot using a random choice. The algorithm's expected time is \(O(n\log n)\), while the worst case can still be \(O(n^2)\) if consecutive partitions are very unbalanced.

Distinguish two ways of averaging:

- **Average over inputs:** fix the algorithm, examine the cost over a distribution of inputs.
- **Expectation over the algorithm's randomness:** fix the input, examine the cost over the random choices the algorithm makes.

A responsible probabilistic analysis needs to state clearly which random variable is averaged over, which distribution or assumptions are used, and whether the result is an expectation, a failure probability, or a high-probability guarantee. One should not use the word “average” without specifying what factor is being averaged over.

## 11. Lower bounds and problem difficulty

Analyzing one algorithm typically gives us an **upper bound**: how few resources the current solution needs at most under the chosen model. A **lower bound** answers the opposite question: how many resources at least any algorithm in that model needs to solve the problem.

For example, in the comparison-based sorting model, there are \(n!\) input orderings to distinguish. The algorithm's decision tree must have at least \(n!\) leaves, so the tree height is at least:

\[
\log_2(n!) = \Omega(n\log n)
\]

Therefore, any comparison-based sorting algorithm requires \(\Omega(n\log n)\) comparisons in the worst case. Merge sort has time \(O(n\log n)\), thus achieving the asymptotically optimal bound in this model. That conclusion is tied to the comparison model; algorithms like counting sort can exploit different assumptions about the value domain.

Distinguish the **difficulty of a problem** from the **complexity of a specific algorithm**. An algorithm may be inefficient even though the problem has a faster solution. Conversely, a lower bound can prove that no algorithm in a given model can beat a certain cost level.

In complexity theory, for decision problems:

- **P** is the class of problems solvable in polynomial time by a deterministic computer.
- **NP** is the class of problems for which a proposed solution can be verified in polynomial time.
- **NP-complete** are problems in NP that can represent the difficulty of every problem in NP via polynomial-time reductions.

NP does not mean “not solvable in polynomial time”. Whether \(P=NP\) remains an open problem. In practice, difficulty classification helps decide whether to seek an exact algorithm, an approximation algorithm, a heuristic, or a way to restrict the input domain.

## 12. Analysis of parallel algorithms

Parallel algorithms split work across multiple processors or cores. Two useful quantities are:

- **Work \(W\):** total amount of work, corresponding to the amount of operations if executed sequentially.
- **Span \(S\):** length of the longest dependency path; this is the minimum time in an ideal model if enough processors are available.

With \(p\) processors, the running time \(T_p\) has the lower bound:

\[
T_p \geq \max\left(\frac{W}{p}, S\right)
\]

The \(W/p\) term reflects the limit of total processing capacity; the \(S\) term reflects the portion of work forced to follow a dependency chain. In an ideal scheduling model, an upper bound is often expressed close to \(W/p + S\), but real programs also incur task creation, synchronization, data transfer, and load imbalance costs.

**Speedup** is the ratio of sequential time to parallel time. Increasing the number of processors does not guarantee linear speedup. If a portion of work must run sequentially, that portion limits the speedup; Amdahl's law describes this limit. Therefore, when evaluating a parallel algorithm, one must look simultaneously at work, span, number of processors, and communication cost.

## 13. Input/Output (I/O) cost

For data larger than main memory, the time to read and write data can dominate computation time. The traditional RAM model treats memory access as a basic operation, whereas the I/O model cares about the number of data block transfers between external memory and internal memory.

In the simple external-memory model:

- \(M\) is the internal memory capacity, measured in the number of elements it can hold.
- \(B\) is the number of elements transferred in one block.
- \(n\) is the number of elements in the data.

Sequentially reading all data requires \(\Theta(n/B)\) block transfers, rather than counting each element individually. For external sorting, a typical bound in this model has the form:

\[
O\left(\frac{n}{B}\log_{M/B}\frac{n}{B}\right)
\]

for the number of block transfers, under standard assumptions on memory sizes and algorithm organization. This formula explains why block-based processing, sequential access, and reducing the number of data passes are very important for databases, large file processing, and data analytics systems.

When an algorithm has low CPU cost but must read data randomly from disk or network, merely reporting \(O(n)\) operations may fail to describe the true bottleneck. Choose the model that matches the limiting resource.

## 14. Empirical measurement to check real behavior

Asymptotic analysis provides trends by scale; empirical measurement shows how a specific implementation behaves in a specific environment. The two approaches complement each other.

A comparable measurement should follow these steps:

1. **State the measurement question:** comparing time, peak memory, number of I/Os, or throughput?
2. **Choose representative data:** include multiple sizes and suitable input shapes such as random, sorted, many duplicates, or boundary cases.
3. **Keep conditions fair:** use the same hardware, runtime environment, compiler version, configuration, and data generation method.
4. **Separate preparation from the measured part:** for example, do not include data generation time in search time if the goal is only to measure search.
5. **Run repeatedly:** execute enough times to reduce the impact of noise; report the median or an appropriate percentile rather than picking just one favorable run.
6. **Measure multiple resources:** time, memory, CPU, I/O, and throughput can tell different stories.
7. **Compare against predictions:** explain discrepancies via constants, memory allocation, cache, conditional branches, I/O, or model limitations.

A single measurement does not prove asymptotic complexity. When doubling \(n\), a linear algorithm typically sees time nearly double, while a quadratic algorithm typically increases nearly fourfold in the regime where other costs do not dominate. However, small data can be strongly affected by fixed overhead, cache, and the optimizer. One must measure at multiple sufficiently large scales and explain measurement limitations.

## 15. Synthesis example: searching once or many times?

Suppose we have an array of \(n\) elements and need to answer \(q\) queries asking whether a value appears.

**Approach 1: linear search for each query.** Each query has worst-case time \(\Theta(n)\). Total time for \(q\) queries is \(\Theta(qn)\), and auxiliary memory is \(\Theta(1)\).

**Approach 2: sort first then binary search.** Sorting once takes \(\Theta(n\log n)\) with an efficient comparison sort. Each binary search query takes \(\Theta(\log n)\). Total time is:

\[
\Theta(n\log n + q\log n)
\]

Approach 2 is beneficial when the number of queries is large enough to offset the sorting cost. However, it adds a condition: the data must be sorted before binary searching. If the array changes continuously, the cost of maintaining order must also be counted. If there are only a few queries, linear search can be simpler and faster in practice because no preparation step is needed.

This example illustrates complete decision-making: verifying preconditions and correctness, choosing input sizes, analyzing total cost in terms of \(n\) and \(q\), and measuring on representative data. The conclusion depends on scale, query count, update frequency, and runtime environment.

## 16. Process for analyzing an algorithm

When encountering a new algorithm, you can use the following process:

1. Restate the problem, inputs, outputs, and preconditions.
2. Choose appropriate size variables; keep multiple variables if the input has multiple dimensions.
3. Prove that the algorithm terminates and the result satisfies the specification.
4. Choose the cost model: RAM operations, memory, I/O, or parallel model.
5. Identify whether the best, worst, average, or expected case is being analyzed.
6. Count operations in loops; form recurrence relations for recursion; use amortized analysis for operation sequences and probability when the algorithm has randomness.
7. Express results with asymptotic bounds, while stating which resource and case each bound applies to.
8. Find a lower bound if you need to know whether the solution is already close to optimal.
9. Evaluate memory, I/O, and parallelism if they could become bottlenecks.
10. Measure empirically across multiple sizes and data shapes to verify predictions.

### Common misconceptions

- **Counting only lines of code:** a single line may sit inside a large loop or call an expensive function. One must analyze the number of executions and the cost of operations.
- **Assuming two loops are always \(O(n^2)\):** the inner loop's bound may depend on the outer loop; compute the actual sum.
- **Treating \(O(n)\) as exact time:** Big-O is an asymptotic upper bound and does not give milliseconds or constants.
- **Not stating the case type:** best, worst, and average times can differ substantially.
- **Calling amortized cost probabilistic average:** amortized analysis guarantees total cost over a sequence of operations and is not based on a probability distribution.
- **Ignoring input conditions:** binary search is only correct when the data satisfies the appropriate ordering condition.
- **Measuring only one size:** a single measurement point does not show the growth trend as the input scales.
- **Considering only CPU:** memory, cache, I/O, synchronization, and data transfer can be the real bottleneck.

## Conclusion

Algorithm analysis combines two requirements: proving a solution is correct and understanding its cost as input scale changes. Asymptotic notation helps describe growth rates; loops and recurrence relations help compute costs; amortized and probabilistic analysis handle special patterns of behavior; lower bounds help evaluate achievable limits; and parallel models, I/O models, and empirical measurement bring analysis closer to the deployment environment.

A good analysis conclusion always states **which problem is being solved, what assumptions are used, which resource is measured, which case is examined, and where the limits of the result lie**. Thereby, we have a clear basis for choosing a suitable algorithm instead of relying only on intuition or a single test run.
