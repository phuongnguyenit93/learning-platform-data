# Why the same result can be achieved with vastly different costs

## Learning objectives

After this lesson, you can:

- Explain the difference between the result to be achieved and how an algorithm produces that result.
- Compare two algorithms solving the same problem using an appropriate cost model.
- Analyze the effects of input size, input structure, initial conditions, and number of queries on cost.
- Recognize trade-offs among time, memory, and I/O.
- Distinguish best-case, worst-case, average-case, amortized, and randomized algorithm costs.
- Choose a solution based on correctness requirements, data scale, and resource constraints.

## 1. The same result does not mean the same execution method

A problem is usually described by a **specification**: what inputs are allowed, what conditions the output must satisfy, and what constraints must be maintained. The specification tells us what constitutes a correct solution. It does not force the algorithm to follow a single fixed sequence of steps.

For example, given a sequence of numbers, the requirement to find the maximum value only demands returning the element with the largest value in the sequence. We can traverse the sequence once to keep the largest value seen so far. We can also sort the entire sequence and take the last element. If both methods handle the same input domain properly and return the same result per the specification, both are correct solutions. However, the second method performs a great deal of unnecessary work when the goal is only to find the maximum.

Three concepts must be distinguished:

- **Problem** specifies what needs to be computed or decided.
- **Algorithm** describes a finite procedure to solve the problem.
- **Cost** measures the amount of resources the algorithm uses when running that procedure.

Many algorithms can solve the same problem. Even when using the same algorithm, different inputs can lead to different step counts. Therefore, to evaluate a solution, we must examine both the solution method and the kind of inputs it will process.

Algorithm analysis studies correctness and cost as a function of input scale. It helps answer questions such as: does the algorithm always return the right result, how fast does time grow when data gets larger, how much memory is needed, and are there limits that every algorithm for that problem must face?

## 2. Same task of finding the maximum value, two different amounts of work

Consider the problem: given a sequence of \(n\) numbers, return the maximum value. Assume \(n \geq 1\).

### Approach 1: single pass

We maintain a variable **maxValue**, initially equal to the first element. Each subsequent element is compared against the held value; if larger, we update the variable.

~~~text
MAX-ONE-PASS(A):
    maxValue = A[0]
    for i = 1 to length(A) - 1:
        if A[i] > maxValue:
            maxValue = A[i]
    return maxValue
~~~

The algorithm performs exactly \(n-1\) comparisons between elements. Each element is examined once, so time is \(\Theta(n)\). Counting only auxiliary memory, the algorithm uses a fixed number of variables, i.e., \(\Theta(1)\).

### Approach 2: sort then take the last element

We sort the sequence in ascending order, then return the last element.

~~~text
MAX-BY-SORT(A):
    sort A in ascending order
    return A[length(A) - 1]
~~~

With a standard efficient comparison sort, time is usually \(\Theta(n \log n)\). The algorithm solved a larger problem than requested: it determined the relative order of every pair of elements needed for sorting, whereas the maximum problem only needs to identify one element no smaller than any other.

| Criterion | Single pass | Sort then take last |
|---|---|---|
| Result | Maximum value | Maximum value |
| Typical time | \(\Theta(n)\) | \(\Theta(n \log n)\) |
| Auxiliary memory | \(\Theta(1)\) when updating in place with a variable | Depends on sorting algorithm |
| Required work | Comparisons to find the maximum | Ordering the entire sequence |

For large inputs, the gap between \(n\) and \(n \log n\) grows clearer. For instance, when \(n\) doubles, the step count of the single-pass approach roughly doubles; the step count of sorting increases by slightly more than double, by a factor of \(\frac{2n\log(2n)}{n\log n}\).

In the comparison model, finding the maximum needs at least \(n-1\) comparisons: every non-maximum element must lose at least one comparison to be eliminated as a candidate for the maximum. Hence, the single-pass algorithm achieves the optimal asymptotic lower bound \(\Theta(n)\) for this model. Sorting the entire sequence to find one maximum value did more work than necessary.

The key lesson is: **identify the exact required output before choosing how much work must be performed**. An algorithm solving a more general problem may be correct, yet usually pays a higher cost.

## 3. Input structure can change the cost

Size \(n\) is an important metric, yet it does not always describe the entire input. Two inputs both having \(n\) elements can still send an algorithm down different branches or stop at different moments.

### Example: linear search

Suppose we search for a value in an array by checking from left to right and stopping as soon as it is found.

- If the value is at the first position, only one comparison is needed.
- If the value is at the last position, \(n\) comparisons are needed.
- If the value does not appear, \(n\) comparisons are also needed.

For the same size \(n\), cost on a concrete input depends on where the value appears or whether it appears at all. The best case is \(\Theta(1)\), and the worst case is \(\Theta(n)\).

If the element is guaranteed to appear and its position is uniformly distributed across the \(n\) positions, the average number of comparisons is

\[
\frac{1}{n}\sum_{j=1}^{n}j
=\frac{n+1}{2}
=\Theta(n).
\]

This average result depends on the uniform-distribution assumption and the assumption that the element is always present. If the data has a nonzero probability of not containing the target, or positions are not equiprobable, the expectation will differ.

### Example: insertion sort and number of inversions

Insertion sort processes a sequence by inserting each element in turn into the already sorted portion. Its cost depends on how disordered the input is.

The number of inversions of sequence \(A\) is

\[
\operatorname{Inv}(A)
=\left|\{(i,j)\mid i<j,\ A[i]>A[j]\}\right|.
\]

An inversion is a pair of elements standing out of relative order. With a standard insertion sort implementation, the number of element shifts relates directly to the number of inversions; total time has the form

\[
T(A)=\Theta(n+\operatorname{Inv}(A)).
\]

- An already ascending sequence has no inversions, so time is \(\Theta(n)\).
- A descending sequence has \(n(n-1)/2\) inversions, so time is \(\Theta(n^2)\).
- A nearly ascending sequence has few inversions, so insertion sort can run much faster than its worst-case bound.

This explains why the same algorithm can be very suitable for nearly sorted data yet unsuitable for completely reversed data.

## 4. Initial conditions and data preparation costs

A fast algorithm often relies on some precondition of the input. If that condition is not already satisfied, we may have to pay a cost to establish it.

### Linear search and binary search

Linear search can process an unsorted array and needs at most \(\Theta(n)\) comparisons for one query.

Binary search requires a sorted array. Each step compares with the middle element and eliminates roughly half the remaining range, so time is \(\Theta(\log n)\).

If the array is already sorted beforehand, binary search has a clear advantage. Yet if the initial data is unordered and we search only once, sorting time must be included:

\[
T_{\text{sort-and-search}}(n)
=\Theta(n\log n)+\Theta(\log n)
=\Theta(n\log n).
\]

In the case of just one query, a \(\Theta(n)\) linear scan is usually cheaper than sorting and then searching.

### Multiple queries on the same data

Suppose there are \(q\) search queries on the same unsorted array. There are two strategies:

1. Linear scan for each query: worst-case total cost \(O(qn)\).
2. Sort once, then use binary search: total cost \(O(n\log n+q\log n)\), not counting update costs if data changes.

When query count is large enough, data preparation cost is shared across many queries and the second strategy can save overall time. With hidden constants and simple model assumptions, the break-even point is typically around query counts on the scale of \(\log n\); in real applications, structure construction, memory, and update costs must also be measured or accounted for.

This is an example of **preprocessing**: paying a one-time cost to make later operations cheaper. When evaluating algorithms in real systems, consider the entire data usage lifecycle rather than comparing the time of a single isolated operation.

## 5. Same result, yet algorithms can repeat work differently

A classic example is computing the \(n\)-th Fibonacci number, with

\[
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\quad (n\geq 2).
\]

### Direct recursion

~~~text
FIB-RECURSIVE(n):
    if n <= 1:
        return n
    return FIB-RECURSIVE(n - 1)
         + FIB-RECURSIVE(n - 2)
~~~

This approach directly reflects the mathematical definition, yet many calls recompute the same values. For instance, to compute \(F(5)\), both the branch computing \(F(4)\) and the branch computing \(F(3)\) need to compute \(F(3)\) or smaller values that already appeared in another branch.

The number of calls satisfies an exponentially growing recurrence relation, with time \(\Theta(\varphi^n)\) where \(\varphi=(1+\sqrt{5})/2\). Stack depth is \(O(n)\).

### Dynamic programming with memoization

We store the result of each computed value. When a value is requested again, we return the stored result.

~~~text
FIB-MEMO(n):
    tạo bảng memo
    nếu n <= 1:
        return n
    nếu memo[n] đã có:
        return memo[n]
    memo[n] = FIB-MEMO(n - 1) + FIB-MEMO(n - 2)
    return memo[n]
~~~

Each value from \(0\) to \(n\) is computed only once. Thus, the number of additions is \(O(n)\), time in the unit-cost integer arithmetic model is \(O(n)\), and memory for the table and stack is \(O(n)\).

### Iterative approach with constant memory

We only need to keep the two immediately preceding Fibonacci values:

~~~text
FIB-ITERATIVE(n):
    if n <= 1:
        return n
    previous = 0
    current = 1
    for i = 2 to n:
        next = previous + current
        previous = current
        current = next
    return current
~~~

The iterative approach also needs \(O(n)\) additions in the unit-cost integer model, yet uses only \(O(1)\) auxiliary variables. All three approaches return the same \(F(n)\), yet the differences in time and memory are vast.

**Note on the arithmetic model:** the \(O(n)\)-additions analysis above assumes each integer addition has constant cost, as in a machine-integer model with suitable fixed width. The \(n\)-th Fibonacci number has \(\Theta(n)\) bits. If counting bit-level cost for arbitrary-length integers, each addition can take \(O(n)\) bit operations toward the end; the total cost of the simple iterative approach can be \(O(n^2)\) bit operations. Hence, an analysis result must state the cost unit clearly.

The Fibonacci example shows that avoiding repeated computation can improve time from exponential to linear. Then, replacing the memo table with a few variables can reduce auxiliary memory from linear to constant while preserving linear time.

## 6. Cost is a vector of resources, not just time

When saying an algorithm is faster, we are usually comparing running time. Yet a solution also consumes several kinds of resources:

- **Time:** number of operations or running time.
- **Memory:** amount of auxiliary memory needed, measurable in elements, machine words, or bits.
- **I/O:** number of reads and writes, number of data blocks transferred between main memory and storage devices.
- **Communication and synchronization:** costs of exchanging data, waiting, and coordinating in parallel algorithms.

We can describe the cost of algorithm \(A\) on input \(x\) as a tuple of quantities:

\[
C_A(x)=\big(T_A(x),S_A(x),IO_A(x)\big),
\]

where \(T\) is time, \(S\) is auxiliary memory, and \(IO\) is input/output cost under the chosen model.

An algorithm can be faster while using more memory. For example, a hash table can enable fast lookups with extra memory; an in-place sorting algorithm can save memory yet have different time from an algorithm using a buffer. There is no single best choice for all goals when different resources are constrained differently.

### When data is larger than main memory

If data resides on disk or external storage, the number of block reads/writes can matter more than CPU operations. An algorithm scanning data sequentially may perform more comparisons yet utilize sequential access efficiently. An algorithm jumping to many scattered positions may use fewer comparisons yet trigger many expensive block reads.

Therefore, when processing large data, ask:

- Does the data fit in main memory?
- Does the algorithm read data sequentially or access it randomly?
- Can data be sorted or grouped to reduce I/O counts?
- Is the cost of writing intermediate results significant?

The RAM model is well suited for analyzing many in-memory algorithms, yet does not always describe I/O-bound programs well. Choosing the right cost model is an essential step before concluding which algorithm is better.

### When multiple processors can be used

Parallel algorithms can shorten time by dividing work. However, running time also depends on processor count, the parallelizable portion of work, critical-path length, communication, and synchronization.

Let \(W\) be total work and \(D\) be critical-path length. On \(p\) processors, parallel time \(T_p\) has the fundamental lower bounds:

\[
T_p\geq \max\left(\frac{W}{p},D\right).
\]

If most work cannot be parallelized, increasing processor count does not reduce time proportionally. An algorithm with larger total work can sometimes still have shorter running time due to better parallelism, though task creation and data exchange costs must be accounted for.

## 7. Type of guarantee determines the meaning of a cost number

A cost number is only meaningful when we know which case it describes.

With \(I_n\) as the set of valid inputs of size \(n\), we can define:

- **Best case:** \(T_{\mathrm{best}}(n)=\min_{x\in I_n}T_A(x)\).
- **Worst case:** \(T_{\mathrm{worst}}(n)=\max_{x\in I_n}T_A(x)\).
- **Average case:** \(T_{\mathrm{avg}}(n)=\mathbb{E}_{x\sim D_n}[T_A(x)]\), where \(D_n\) is a specified input distribution.

With non-negative costs and a distribution supported on \(I_n\),

\[
T_{\mathrm{best}}(n)
\leq T_{\mathrm{avg}}(n)
\leq T_{\mathrm{worst}}(n).
\]

Worst-case analysis gives a limit for all inputs of the same size. Average-case analysis describes expectation under a specific distribution; one must not say “average” while omitting how data is assumed to be chosen.

With randomized algorithms, even when keeping input \(x\) fixed, individual runs can differ. In that case, distinguish expectation over the algorithm's randomness on a fixed input, worst-case over inputs of expected time, and expectation over both the data distribution and internal randomness.

Amortized analysis also has its own meaning. It bounds the average cost per operation across a sequence of operations, without needing to assume operations are chosen randomly. Amortized guarantees should not be confused with probabilistic expectation.

## 8. Asymptotic notation helps compare as scale grows

When input size is large, we usually care about the growth rate of cost rather than exact times on a specific machine.

- \(O(g(n))\) represents an asymptotic upper bound.
- \(\Omega(g(n))\) represents an asymptotic lower bound.
- \(\Theta(g(n))\) represents upper and lower bounds of the same order.

For example, if an algorithm takes \(\Theta(n)\) time, when size doubles, time grows linearly in the asymptotic model. With \(\Theta(n^2)\) time, doubling size increases cost roughly fourfold. With \(\Theta(n\log n)\), the increase lies between these two cases.

Asymptotic notation ignores constant multipliers and lower-order terms. Hence, it does not guarantee that an algorithm with a lower growth order will always be faster at every small size. A \(1000n\) algorithm can be slower than \(n^2\) when \(n\) is still small; when \(n\) is large enough, the growth trend decides the advantage.

When comparing two solutions, combine:

1. Asymptotic analysis to understand behavior as data grows.
2. Constant and startup cost analysis to understand practical sizes.
3. Empirical measurement on representative data to test model assumptions.
4. Evaluation of memory, I/O, and other operational constraints.

## 9. Lower bounds show how far improvement can go

If an algorithm is taking a lot of time, we can seek ways to reduce step count. Yet some problems inherently have high lower bounds in the computation model under consideration.

A problem's lower bound is a cost limit that every algorithm solving that problem must incur under the model's assumptions. For instance, finding the maximum in the comparison model requires at least \(n-1\) comparisons. The single-pass algorithm uses \(n-1\) comparisons, so it achieves this lower bound.

For comparison sorting, there are \(n!\) possible orderings of \(n\) distinct elements. A binary decision tree needs enough leaves to distinguish those orderings, leading to a lower bound of \(\Omega(n\log n)\) comparisons. A comparison sorting algorithm taking \(O(n\log n)\) time is therefore asymptotically optimal in the comparison model.

Lower bounds depend on the model. If keys are integers in a sufficiently small domain and an algorithm exploits key-domain structure, a non-comparison sorting algorithm with different cost may exist. Therefore, when stating a problem has a certain lower bound, state the model and related assumptions.

## 10. How to choose among multiple algorithms yielding the same result

When multiple correct solutions exist, evaluate them in sequence:

1. **Specification and correctness:** do the solutions handle the same input domain and satisfy all requirements? Do they preserve order, handle duplicates, and handle boundary cases properly?
2. **Input size:** how many elements, bits, vertices/edges does the data have, or are there multiple parameters to keep separate?
3. **Data structure:** is the data already sorted, does it have many repeated values, is it nearly ordered, sparse or dense, in RAM or on disk?
4. **Usage frequency:** does the operation run only once or repeat on the same data? Can preprocessing reduce query cost?
5. **Resource model:** which constraint matters most — time, memory, I/O, energy, communication, or latency?
6. **Type of guarantee:** do we need worst-case limits for all inputs, expected performance on realistic data, or probabilistic guarantees?
7. **Lower bounds:** can growth order be improved or has the algorithm already reached the problem's limit in the current model?
8. **Empirical measurement:** test on representative data, measure repeatedly, state the environment clearly, and avoid concluding from too small a sample.

One should not optimize a single isolated number when system requirements have multiple constraints. A solution with the lowest time that exceeds memory limits is still not a usable solution. Conversely, an algorithm using extra memory to reduce latency can be a good choice if memory is plentiful and queries occur frequently.

## 11. Common mistakes

- **Looking only at the output.** The same result does not tell how much work the algorithm performed.
- **Comparing algorithms while ignoring input conditions.** Binary search applies directly only when data already has appropriate ordering.
- **Ignoring preprocessing costs.** An index speeds up queries yet must be built and updated.
- **Measuring only time, ignoring memory and I/O.** The resource bottleneck may lie outside the CPU.
- **Equating average cost with amortized cost.** Probabilistic expectation needs a distribution; amortization considers sequences of operations.
- **Treating asymptotic notation as exact running time.** Constants, startup costs, and hardware affect practical sizes.
- **Optimizing before confirming correctness.** A fast algorithm violating the specification does not solve the problem.

## 12. Self-check

### Question 1

Two algorithms both find the maximum value in an \(n\)-element array. One algorithm makes a single pass, while the other sorts then takes the last element. Why is the first algorithm usually more efficient?

**Answer:** The problem only needs to identify the maximum element. A single pass needs \(n-1\) comparisons and \(\Theta(n)\) time. Sorting determines the order of the entire sequence, typically requiring \(\Theta(n\log n)\) comparisons in the comparison sorting model.

### Question 2

Binary search takes \(O(\log n)\) time. Why might it not be the cheapest choice when there is only a single query on an unsorted array?

**Answer:** Binary search requires sorted data. If sorting beforehand is required, total cost is \(O(n\log n)\), whereas linear search on an unsorted array needs only \(O(n)\).

### Question 3

Why can direct recursion for Fibonacci be much slower than dynamic programming even though both return \(F(n)\)?

**Answer:** Direct recursion repeatedly computes many subvalues. Dynamic programming stores results so each value is computed only once, reducing operation count from exponential to linear in the unit-cost integer addition model.

### Question 4

An algorithm uses more memory yet significantly reduces query time. When is this choice reasonable?

**Answer:** When memory remains within limits, queries are frequent enough, and total latency benefit outweighs the costs of building, storing, and updating the extra structure.

### Question 5

A benchmark shows algorithm A is faster than algorithm B on a dataset. Can we conclude A is always better than B?

**Answer:** No. The result reflects only the data, sizes, distribution, environment, and measurement method used. One must analyze complexity, test other cases, and measure on data representative of the target application.

## Conclusion

The same problem and the same output result can be produced by multiple algorithms with vastly different amounts of work. The difference comes from required step counts, input structure, initial conditions, query counts, and how algorithms use time, memory, I/O, or parallelism. Algorithm analysis helps describe those differences via cost functions, asymptotic notation, lower bounds, and suitable types of guarantees. A good choice must both be correct according to the specification and fit the data scale and resource constraints of the usage environment.
