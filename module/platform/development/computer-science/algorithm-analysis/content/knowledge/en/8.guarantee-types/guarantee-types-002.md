# Best-case, worst-case, and average-case analysis

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we learn how to analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions as input scale grows.

This lesson belongs to the **Types of Guarantees** chapter. The same algorithm can perform vastly different numbers of operations on inputs of the same size. An already ordered array can let a sorting algorithm finish quickly; a reversed array can force it to shift many elements. To describe these differences, we analyze the best case, worst case, and average case.

These three cases are three ways of constructing a cost function from a set of inputs. Only after identifying which function is being considered do we use the notation \(O\), \(\Omega\), or \(\Theta\) to describe asymptotic bounds. Properly distinguishing these two steps helps avoid confusing “Big O is worst case” or “average case is the arithmetic mean of best and worst”.

## 1. Cost Model for Inputs of the Same Size

Suppose algorithm A takes input x. We choose a measure of size, denoted n, and consider the set \(I_n\) consisting of all valid inputs of size n.

Let:

\[
C_A(x)
\]

be the cost of running A on input x. The cost may be the number of comparisons, number of primitive operations, running time, number of memory accesses, number of block reads/writes, or another resource. During analysis, a clear cost type must be chosen.

For a fixed n, the inputs in \(I_n\) have the same size but different contents. That content itself can cause the number of operations to differ.

For example, for an array of n elements:

- The position of the target element may differ.
- The array may be sorted, reversed, or contain many duplicate elements.
- A condition in the algorithm may become true early or only after many iterations.
- A recursive branch may produce subproblems of different sizes.

Therefore, knowing only n does not necessarily determine the exact number of operations. We need to examine how cost varies across the entire set \(I_n\).

### 1.1. Defining Size Before Analysis

The size n must reflect the amount of data the algorithm processes. For example:

| Problem | Usable size measure |
|---|---|
| Searching in an array | Number of elements n |
| String processing | Number of bytes or characters |
| Graphs | Number of vertices V and edges E |
| Sorting records with string keys | Number of records n and key length L |
| Processing multiple queries | Data size n and number of queries q |
| Big-integer arithmetic | Number of bits representing the operands |

If the cost depends on multiple dimensions, keep multiple parameters. For instance, graph processing time may be \(T(V,E)\), and should not automatically be collapsed into \(T(n)\) without stating the relationship between V and E.

The definitions of best, worst, and average case are meaningful only after the input domain and size have been defined.

## 2. Best Case

The **best case** is the minimum cost that an algorithm can achieve over valid inputs of the same size n.

For a finite input set \(I_n\), we define:

\[
T_A^{\mathrm{best}}(n)
=\min_{x\in I_n} C_A(x)
\]

It answers the question:

> Among valid inputs of size n, which most favorable input causes the algorithm to incur the least cost?

The best case is useful for understanding early termination capability, behavior when data has favorable structure, and the minimum achievable cost.

However, it does not describe the amount of work the algorithm must guarantee for all inputs. An algorithm with a very fast best case can still be very slow on other inputs.

### 2.1. Linear Search Example

Consider the algorithm to find x in array A:

~~~text
LINEAR-SEARCH(A, n, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Suppose n is greater than 0 and each comparison takes constant cost.

If x is at the first element, the algorithm needs only one comparison and returns. Therefore:

\[
T^{\mathrm{best}}(n)=\Theta(1)
\]

This is the best case. It occurs when the data makes the found condition satisfied on the very first check.

If the array is empty, the algorithm performs no comparisons. The case n = 0 must be handled separately when describing the size domain; the conclusion \(\Theta(1)\) above refers to sufficiently large, positive n.

### 2.2. When Is the Best Case Useful?

The best case can be important if an application frequently supplies favorable data and there is a clear reason to expect early termination conditions. For example:

- An element often sits at the front because data is ordered by popularity.
- A query frequently matches the first element in cache immediately.
- An algorithm can detect already sorted data and stop after one verification pass.
- A computation can return a result immediately upon encountering a simple special case.

Even so, one must distinguish “can run fast” from “usually runs fast”. The best case considers only the most favorable input and tells nothing about how frequently that input appears.

## 3. Worst Case

The **worst case** is the maximum cost that an algorithm can possibly incur over valid inputs of the same size n.

We define:

\[
T_A^{\mathrm{worst}}(n)
=\max_{x\in I_n} C_A(x)
\]

It answers the question:

> For size n, which valid input causes the algorithm to incur the most cost?

The worst case is commonly used to provide a safety guarantee: if we prove that the worst-case cost does not exceed a bound, every valid input within the scope of the model is covered by that bound.

For example, if:

\[
T_A^{\mathrm{worst}}(n)\in O(n^2)
\]

then suitable constants exist such that for all sufficiently large inputs, the algorithm's cost does not exceed a fixed multiple of \(n^2\).

### 3.1. Linear Search in the Worst Case

For linear search, if x is at the last position or does not appear in the array, the algorithm must check all n elements.

Therefore:

\[
T^{\mathrm{worst}}(n)=\Theta(n)
\]

This conclusion tells us the worst-case cost grows linearly with the number of elements.

The worst case is useful when:

- Latency or resources must be bounded in all valid cases.
- Inputs may be controlled by users or adversaries.
- The system has limits on time, memory, or number of operations.
- One wants to prove a guarantee that does not depend on data distribution.

### 3.2. Insertion Sort Example

Insertion sort maintains a sorted prefix and inserts the next element in turn into its appropriate position:

~~~text
INSERTION-SORT(A, n):
    for i = 1 to n - 1:
        key = A[i]
        j = i - 1

        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = key
~~~

In the worst case, the initial array is sorted in reverse order. On insertion pass i, the new element may have to move past all i preceding elements.

The total number of shifts has the form:

\[
1+2+\cdots+(n-1)
=\frac{n(n-1)}{2}
\]

Therefore:

\[
T^{\mathrm{worst}}(n)=\Theta(n^2)
\]

This is a tight bound for the worst-case time of insertion sort. If we write only \(O(n^2)\), we have stated only an upper bound; if we write only \(\Omega(n^2)\), we have stated only a lower bound. Combining both gives \(\Theta(n^2)\).

### 3.3. Worst-Case Inputs Are Not Necessarily Common Inputs

The worst case may be very rare in real workloads. However, if a system must guarantee staying within limits on every valid input, it remains vital information.

Conversely, an algorithm with a high worst-case bound does not necessarily run slowly on all data. Insertion sort has a \(\Theta(n^2)\) worst-case bound, yet on nearly sorted arrays the number of shifts can be small and actual running time nearly linear.

Therefore, the worst case is a guarantee on a limit, not a default prediction for every run.

## 4. Average Case

The **average case** is the expected cost over inputs of the same size, according to a specified probability distribution.

Let \(D_n\) be a distribution over the set \(I_n\). Then:

\[
T_A^{\mathrm{avg}}(n)
=\mathbb{E}_{x\sim D_n}[C_A(x)]
\]

If the input set is finite and the probability of each input x is \(p_x\), we have:

\[
T_A^{\mathrm{avg}}(n)
=\sum_{x\in I_n}p_x C_A(x)
\]

with:

\[
p_x\geq 0,\qquad
\sum_{x\in I_n}p_x=1
\]

If all inputs in \(I_n\) are assumed to be equally likely, the formula becomes the arithmetic mean:

\[
T_A^{\mathrm{avg}}(n)
=\frac{1}{|I_n|}
\sum_{x\in I_n}C_A(x)
\]

However, a uniform distribution is only one specific assumption. In real applications, inputs can occur with very different probabilities.

### 4.1. Linear Search Example When Position Is Uniformly Distributed

Suppose x always exists in an array of n elements, and the position containing x is chosen with equal probability among the n positions.

If x is at the first position, the algorithm needs one comparison. If at the second position, two comparisons are needed. Continuing this way, the number of comparisons can be 1, 2, ..., n each with probability \(1/n\).

The expectation is:

\[
\begin{aligned}
E[C]
&=\frac1n(1+2+\cdots+n)\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}
\end{aligned}
\]

Therefore:

\[
T^{\mathrm{avg}}(n)=\Theta(n)
\]

This result depends on the assumption that the target always exists and its position is equally likely. If the target usually lies near the beginning of the array, the expectation can be lower. If the target often does not exist, the algorithm must scan the entire array on those queries.

### 4.2. Changing the Distribution Changes the Average-Case Result

Suppose the probability that the target lies at position i is \(p_i\). If the target always exists, the expected number of comparisons is:

\[
E[C]=\sum_{i=1}^{n}i\,p_i
\]

with:

\[
\sum_{i=1}^{n}p_i=1
\]

If probability concentrates on early positions, the expectation is smaller than in the uniform-distribution case. If probability concentrates near the end, the expectation is larger.

Thus, the statement “linear search has average time equal to n/2” is not completely accurate without the distribution assumption. With the target existing and position equally likely, the exact expectation is \((n+1)/2\), which is of order \(\Theta(n)\).

### 4.3. Average Case Is Not the Midpoint of Best and Worst Case

One cannot compute the average case by taking:

\[
\frac{T^{\mathrm{best}}(n)+T^{\mathrm{worst}}(n)}2
\]

The average must be computed according to the probabilities of individual inputs or input classes. If the worst case is very rare, it may have little effect on the expectation. If bad inputs occur frequently, the expectation may lie close to the worst-case bound.

The distribution must be stated explicitly before drawing an average-case conclusion.

## 5. Comparing the Three Cases Through One Algorithm

The following table summarizes the linear search example, assuming positive n:

| Case | Input condition | Number of comparisons | Asymptotic order |
|---|---|---:|---|
| Best | Target at first position | 1 | \(\Theta(1)\) |
| Worst | Target at end or absent | n | \(\Theta(n)\) |
| Average | Target exists, position equally likely | \((n+1)/2\) | \(\Theta(n)\) |

We can see that the average case has the same asymptotic order as the worst case, even though the expected number of comparisons is only about half the worst-case comparisons under this assumption.

Asymptotic notation ignores constant multiplicative factors, so both are \(\Theta(n)\). If one needs to compare concrete operation counts, more exact expressions must be kept rather than looking only at growth order.

## 6. Insertion Sort Example Across the Three Cases

Insertion sort is a clear example of how the same algorithm has different cost functions depending on data structure.

### 6.1. Best Case: Sorted Array

If the array is already increasing, each new element is checked against the element immediately before it and requires no shifts. The outer loop executes n - 1 passes, each with constant work:

\[
T^{\mathrm{best}}(n)=\Theta(n)
\]

### 6.2. Worst Case: Reversed Array

If the array is reversed, the element on pass i must shift past i preceding elements. The total number of shifts is:

\[
\sum_{i=1}^{n-1}i=\frac{n(n-1)}2
\]

Therefore:

\[
T^{\mathrm{worst}}(n)=\Theta(n^2)
\]

### 6.3. Average Case: Random Permutation of Distinct Elements

Suppose all permutations of n distinct elements are equally likely. The number of inversions is the number of index pairs \(i<j\) such that \(A[i]>A[j]\).

Each pair has probability \(1/2\) of being an inversion. There are \(n(n-1)/2\) pairs, so the expected number of inversions is:

\[
E[\mathrm{Inv}]
=\frac12\cdot\frac{n(n-1)}2
=\frac{n(n-1)}4
\]

Insertion sort shifts elements according to the number of inversions, so the expected number of shifts has order \(\Theta(n^2)\). Comparisons also have this order in the model under consideration. Therefore:

\[
T^{\mathrm{avg}}(n)=\Theta(n^2)
\]

The average-case result has the same order as the worst case, but that does not mean every permutation takes the same number of operations. An already sorted array still takes linear time.

## 7. Quicksort Example and the Role of Pivot Selection

Quicksort picks a pivot, partitions elements into two sides, and recursively sorts each side.

If each time the pivot splits the array into two nearly equal parts, the recursion tree depth is close to \(\log n\), and each level does linear total partitioning work. Then:

\[
T(n)=2T(n/2)+\Theta(n)
\]

which implies:

\[
T(n)=\Theta(n\log n)
\]

If the pivot is always the smallest or largest element, one side has n - 1 elements and the other side is empty. The recurrence has the form:

\[
T(n)=T(n-1)+\Theta(n)
\]

so:

\[
T(n)=\Theta(n^2)
\]

Therefore, for a deterministic pivot selection rule, the input structure can determine whether partitions are balanced or skewed.

### 7.1. Average Case on a Random Permutation

If the input is a random permutation and the pivot is chosen according to an appropriate rule, quicksort has expected time \(\Theta(n\log n)\). If the algorithm chooses the pivot independently at random, then for a fixed input consisting of distinct keys, the expected time over the pivot choices is also of order \(\Theta(n\log n)\).

One must clearly state whether expectation is taken over the input data or over the algorithm's random choices. These are two different probability models, even though in some analyses they lead to the same growth order.

### 7.2. The Worst-Case Bound Still Exists

Having good expected time for randomized quicksort does not eliminate bad execution paths. A specific sequence of pivot choices can still produce skewed partitions and \(\Theta(n^2)\) time.

Therefore, if a worst-case time guarantee is required, a strategy with an appropriate worst-case bound or another algorithm must be used. If the workload permits evaluation by expectation, randomized quicksort can be an effective choice.

## 8. The Three Cases and O, Ω, Θ Notation

Best, worst, and average cases define **cost functions**. Asymptotic notations define **the relationship between that cost function and another growth function**.

For example, for insertion sort:

\[
T^{\mathrm{best}}(n)=\Theta(n)
\]

\[
T^{\mathrm{worst}}(n)=\Theta(n^2)
\]

\[
T^{\mathrm{avg}}(n)=\Theta(n^2)
\]

From there, lower-bound or upper-bound statements can be written separately for each function:

\[
T^{\mathrm{worst}}(n)\in O(n^2)
\]

\[
T^{\mathrm{worst}}(n)\in\Omega(n^2)
\]

Both statements combine into the tight bound \(\Theta(n^2)\).

One should not simply say “Big O is worst case” or “Big Ω is best case”. A best-case function can also be upper-bounded by O and lower-bounded by Ω. Similarly, a worst-case function can also have a tight bound Θ.

### 8.1. Lower Bound of the Worst Case

If:

\[
T^{\mathrm{worst}}(n)\in\Omega(g(n))
\]

then at each sufficiently large size, there is at least one input causing the algorithm to spend at least a constant multiple of g(n). This statement does not say every input spends at least that much.

### 8.2. Lower Bound of the Best Case

If:

\[
T^{\mathrm{best}}(n)\in\Omega(g(n))
\]

then even the most favorable input requires at least a constant multiple of g(n). Because the best-case function is the minimum cost, this implies that every input of the same size also has cost at least that much.

This is a much stronger guarantee than a lower bound on the worst-case function. Always identify the function before interpreting the bound.

## 9. Average Case and Randomized Algorithms

There are two sources of randomness to distinguish.

**Randomness from input:** the algorithm is deterministic, but we assume the input is drawn according to a distribution. Expectation is computed over the input data.

**Randomness from the algorithm:** the input may be fixed, but the algorithm uses random choices such as pivot selection, sampling, or randomized hashing. Expectation is computed over internal random outcomes.

Let r be the random outcome of the algorithm and \(C_A(x,r)\) be the cost. For a fixed input x, the expected time is:

\[
\mathbb{E}_r[C_A(x,r)]
\]

If we want an expectation guarantee for all inputs, we can consider:

\[
T^{\mathrm{exp-worst}}(n)
=\max_{x\in I_n}\mathbb{E}_r[C_A(x,r)]
\]

This is the worst-case expected time over inputs. It differs from the worst case over both inputs and all random outcomes:

\[
\max_{x\in I_n,r}C_A(x,r)
\]

An algorithm can have good expectation for every input while still having some sequences of random choices that lead to large running time. Therefore, the type of guarantee being used must be stated explicitly.

## 10. Average Case Differs from Amortized Analysis

Both average-case analysis and amortized analysis can produce a “per-operation” cost, but their reasoning differs.

- **Average-case analysis:** uses probability over inputs or random choices. Results depend on a probability distribution.
- **Amortized analysis:** examines the total cost of a sequence of operations and proves a bound for that total, without needing probabilistic assumptions.

For example, appending an element to a dynamic array is usually cheap. When the array runs out of space, a single append may have to allocate a larger array and copy many elements. Amortized analysis proves that the total cost of a sequence of n appends can be \(O(n)\), even though an individual operation sometimes costs \(O(n)\).

One cannot call that result an average time over an input distribution without a probability model. Amortization is a structural guarantee over a sequence of operations, whereas average case is an expectation under a distribution.

## 11. Choosing the Right Type of Analysis for the Question

No single case type is always better than the others. One must choose according to system requirements.

| Goal | Type of analysis to focus on |
|---|---|
| Guarantee not exceeding an upper limit | Worst case |
| Understand the most favorable cost level | Best case |
| Predict cost under a workload with a clear distribution | Average case |
| Evaluate a randomized algorithm | Expected time and exceedance probability |
| Evaluate a sequence of operations with cost spikes | Amortized analysis |
| Evaluate service latency | Percentiles, worst case, and real workload |
| Evaluate data controlled by an adversary | Worst-case bound or adversarial analysis |

For example, a service handling user requests should not rely solely on the best case. A batch-processing system with data having a stable distribution may need both expectation and a worst-case bound. A dynamic data structure requires amortized analysis for an update sequence.

## 12. Empirical Measurement of the Three Cases

When benchmarking, we can construct datasets representing the three types of behavior:

- **Best case:** data triggering the favorable execution path, such as target at the front of the array or an already sorted array for insertion sort.
- **Worst case:** data triggering the most operations, such as target at the end or absent in linear search, or a reversed array for insertion sort.
- **Average case:** data generated according to a stated distribution, such as uniformly likely random permutations.

Data generation methods and random seeds must be documented. Simply creating a few random arrays and averaging them does not automatically represent real input distributions.

An appropriate benchmark workflow:

1. Identify n and the data characteristics affecting the algorithm.
2. Define criteria for best case, worst case, and the distribution for average case.
3. Generate multiple independent inputs for each group.
4. Run multiple times and record time, operation counts, or memory.
5. Report median, mean, and dispersion when appropriate.
6. Compare measurements against theoretical analysis.
7. Clearly state the environment, configuration, and limitations of the results.

Empirical measurement helps test assumptions and detect discrepancies between the model and implementation. It does not prove that the worst case over all inputs has been found, unless a finite domain is exhaustively explored and the cost measurement method is exact.

## 13. Common Pitfalls

**Equating best case with the lower bound Ω.** Best case is taking min over inputs; Ω is a lower-bound relation on the resulting function. The two concepts belong to two different steps.

**Equating worst case with the upper bound O.** Worst case is taking max. The worst-case function can be upper-bounded by O, lower-bounded by Ω, and tightly described by Θ.

**Computing an average without stating a distribution.** Expectation is undefined without a probability model or assumptions about input frequencies.

**Averaging the two extremes.** The average must sum costs weighted by the probability of each case, not take the arithmetic midpoint between best and worst.

**Treating a best case as typical behavior.** The most favorable input may be very rare in practice.

**Treating a worst-case bound as a prediction for every run.** A worst-case bound guarantees a limit, but many inputs may run significantly faster.

**Ignoring preprocessing costs.** When comparing algorithms over multiple queries, one must include the cost of preparing data if the application actually pays that cost.

**Confusing expectation of a randomized algorithm with input-averaged case.** One must specify whether expectation is taken over internal random choices, the input distribution, or both.

**Using benchmark results to replace proofs.** Benchmarks only measure the runs performed; mathematical proofs and analysis are what establish bounds within the scope of the model.

## 14. Workflow for Analyzing an Algorithm

For a new algorithm, one can follow this sequence:

1. **Define the input domain:** what does n measure and which inputs are valid?
2. **Choose the resource:** time, comparisons, memory, I/O, or another resource?
3. **Construct the cost function:** determine \(C_A(x)\) for a specific input.
4. **Find the best case:** determine the minimum cost across inputs of the same size.
5. **Find the worst case:** determine the maximum cost across inputs of the same size.
6. **Choose a distribution if analyzing the average case:** state probabilities of inputs or input classes.
7. **Compute the expectation:** use a probability-weighted sum.
8. **Apply asymptotic notation:** find O, Ω, or Θ for each cost function.
9. **Check assumptions:** does the model account for preprocessing, domain data, and representation size?
10. **Verify empirically:** measure a suitable workload and state the limitations of the measurement.

A conclusion should clearly state both the case and the bound. For example: “For linear search, the worst-case number of comparisons is \(\Theta(n)\); if the target position always exists and is equally likely, the expected number of comparisons is also \(\Theta(n)\).”

## 15. Self-Check Exercises

**Exercise 1.** For linear search on an array of n elements, state the inputs that produce the best case and worst case. What are the corresponding numbers of comparisons?

**Exercise 2.** Suppose the target position in the array is chosen with equal probability and the target always exists. Compute the expected number of comparisons.

**Exercise 3.** For insertion sort, why does a sorted array produce \(\Theta(n)\) time, whereas a reversed array produces \(\Theta(n^2)\) time?

**Exercise 4.** A document states “the average time of the algorithm is \(O(n\log n)\)”. What additional information is needed to interpret this statement accurately?

**Exercise 5.** Distinguish the expected time of randomized quicksort on a fixed input from the average time of quicksort over input permutations.

**Exercise 6.** Why is amortized analysis of a dynamic array not synonymous with probabilistic average-case analysis?

**Exercise 7.** An algorithm has best case \(\Theta(1)\) and worst case \(\Theta(n^2)\). Can we conclude the average case is \(\Theta(n)\)? Explain.

### Suggested Answers

1. Best case: target at the first position, one comparison, \(\Theta(1)\). Worst case: target at the end or absent, n comparisons, \(\Theta(n)\).
2. \(E[C]=(1+2+\cdots+n)/n=(n+1)/2\), so it is of order \(\Theta(n)\).
3. A sorted array requires no element shifts, so each outer pass does only constant work. A reversed array produces a total number of shifts \(1+2+\cdots+(n-1)=\Theta(n^2)\).
4. One needs to know the cost function being measured, the input distribution, whether the algorithm is randomized, and which expectation O is upper-bounding.
5. With a fixed input, randomized quicksort takes expectation over pivot choices. With a random input, a deterministic algorithm takes expectation over the permutation distribution. Both models can yield similar results, but they are not the same statement.
6. Amortization proves the total cost of any sequence of operations is structurally bounded, without needing a probability distribution. Average-case analysis computes expectation under a chosen distribution.
7. No, we cannot conclude that. The average case depends on the input distribution and per-case costs. It can have many different orders between the two extremes.

## Conclusion

Best, worst, and average cases are three ways of aggregating costs over inputs of the same size. Best case takes the minimum cost, worst case takes the maximum cost, and average case computes the expectation under a specified distribution.

Only after choosing the right cost function do we use O, Ω, and Θ to describe upper bounds, lower bounds, and tight bounds. Clearly presenting input size, resource, distribution, and case type makes conclusions meaningful, verifiable, and aligned with the practical requirements of the algorithm.
