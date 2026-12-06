# When an algorithm matches a lower bound and asymptotic optimality

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and space of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Lower Bounds** chapter. A lower bound states that every correct algorithm in a computation model must pay at least a certain amount of cost. An algorithm matches a lower bound when it has an upper bound matching that limit, with respect to the same cost metric, the same model, and the same analysis type.

If every algorithm requires at least \(\Omega(f(n))\) cost, while algorithm A solves the problem with \(O(f(n))\) cost, we have:

\[
T_A(n)=\Theta(f(n))
\]

Then A is asymptotically optimal in the model under consideration. This conclusion has strong meaning: no algorithm within the model's scope can improve the asymptotic growth order. However, it does not assert that A is fastest on all input sizes, has the smallest constants, uses the least memory, or is best suited for every real system.

The lesson establishes the conditions for concluding optimality, illustrates them with comparison-based sorting, finding the maximum, and searching, and distinguishes asymptotic optimality from absolute optimality, empirical optimality, and optimality in another model.

## 1. Lower bounds, upper bounds, and tight bounds

Suppose n is the input size and \(T_A(n)\) is the cost of algorithm A in a defined model.

### 1.1. Upper bound O

\[
T_A(n)=O(f(n))
\]

means there exist constants c > 0 and n₀ such that:

\[
T_A(n)\leq c f(n),\qquad n\geq n_0
\]

An upper bound limits the growth rate of cost. It tells us the algorithm does not grow faster than a constant multiple of f(n), when n is sufficiently large.

### 1.2. Lower bound Ω

\[
T_A(n)=\Omega(f(n))
\]

means there exist c > 0 and n₀ such that:

\[
T_A(n)\geq c f(n),\qquad n\geq n_0
\]

If this bound applies to one algorithm A, it describes the limit of A. If this bound applies to every correct algorithm solving problem P in model M, it is a lower bound of the problem in model M.

### 1.3. Tight bound Θ

\[
T_A(n)=\Theta(f(n))
\]

when simultaneously:

\[
T_A(n)=O(f(n))
\quad\text{and}\quad
T_A(n)=\Omega(f(n))
\]

A Θ bound accurately describes the asymptotic growth order of cost.

Crucially, both sides must talk about the same thing. One cannot take a worst-case lower bound of the problem and pair it with an expected-case upper bound of the algorithm to conclude Θ without an argument bridging those two analysis models.

## 2. Conditions for an algorithm to match a problem's lower bound

Let P be the problem and M be the computation model. Suppose we have proved:

1. Every correct algorithm solving P in M has worst-case cost at least \(\Omega(f(n))\).
2. Algorithm A solves P in M with worst-case cost \(O(f(n))\).

Then:

\[
\Omega(f(n))\leq T_A(n)\leq O(f(n))
\]

and:

\[
\boxed{T_A(n)=\Theta(f(n))}
\]

A matches the problem's lower bound in asymptotic order.

### 2.1. Must match the model

The lower bound and upper bound must use the same operation model. For example:

- The comparison sorting lower bound counts comparisons.
- Merge Sort's upper bound in the comparison model also counts comparisons or operations at the same cost level.
- One must not take a comparison lower bound and compare it against an algorithm exploiting integer operations without adjusting the model.

### 2.2. Must match the analysis type

Common analysis types:

- Worst-case: largest cost over all inputs of size n.
- Best-case: smallest cost over inputs of size n.
- Average-case: expectation over a specified input distribution.
- Expected cost of a randomized algorithm: expectation over the algorithm's random choices, possibly taking worst-case over inputs.
- High-probability: a bound holding with probability at least \(1-\delta\).

To prove an algorithm is worst-case optimal, one must pair a worst-case problem lower bound with a worst-case algorithm upper bound. An average-case lower bound under distribution D does not automatically prove worst-case optimality.

### 2.3. Must match the cost metric

An algorithm can be optimal in comparison count yet not optimal in memory or I/O. Clearly state whether optimizing:

- Time or step count.
- Number of comparisons.
- Number of memory accesses.
- Auxiliary memory.
- Number of I/O blocks.
- Number of communication rounds.
- A weighted combination of multiple cost types.

Optimality with respect to one metric does not mean optimality with respect to all metrics.

## 3. Example: comparison-based sorting

The sorting problem receives n keys and must output them in nondecreasing order. In the comparison-based model, the algorithm may infer relations between keys only via comparisons.

### 3.1. Lower bound of the problem

With n distinct keys, there are n! input permutations to distinguish. The decision tree of a comparison-based sorting algorithm is a binary tree: each node performs a comparison and has at most two outcome branches.

If the tree has height h then it has at most \(2^h\) leaves. Since at least n! leaves are needed:

\[
2^h\geq n!
\]

Hence:

\[
h\geq\log_2(n!)
\]

By Stirling's formula:

\[
\log_2(n!)=\Omega(n\log n)
\]

Therefore every comparison-based sorting algorithm requires:

\[
\boxed{\Omega(n\log n)}
\]

comparisons in the worst case.

### 3.2. Algorithm matching the bound: Merge Sort

Merge Sort splits the array into two halves, recursively sorts each half, and merges the two sorted sequences. Time recurrence:

\[
T(n)=2T(n/2)+\Theta(n)
\]

By the Master theorem:

\[
T(n)=\Theta(n\log n)
\]

The number of comparisons also has an O(n log n) upper bound. Pairing with the Ω(n log n) lower bound of all comparison sorts:

\[
\boxed{T^*_{\mathrm{comparison-sort}}(n)
=\Theta(n\log n)}
\]

Merge Sort achieves asymptotic optimality in the comparison-based sorting model.

### 3.3. What has been proved?

The conclusion does not say Merge Sort is the only optimal algorithm. Heap Sort and many other algorithms also have O(n log n) worst-case comparisons.

The conclusion also does not say Merge Sort is always fastest in practice. Another algorithm can have smaller constants, utilize cache better, allocate less, or be faster on small arrays.

What is proved is that no comparison sort has worst-case growing slower than order n log n on general inputs consisting of distinct keys.

### 3.4. Why does Counting Sort not contradict?

Counting Sort can run in O(n+k) when keys are integers in a sufficiently small range from 0 to k. It uses array indexing to count frequencies, rather than using only comparisons between keys.

Therefore, Counting Sort lies outside the comparison-based model to which the Ω(n log n) lower bound applies. When k = O(n), Counting Sort can run in O(n) in an appropriate RAM model.

A lower bound only restricts algorithms belonging to the stated model; changing the model or adding assumptions about the data domain can change the limit.

## 4. Example: finding the maximum element

Given an array of n elements, return an element with the maximum value. We consider the comparison model, in which the algorithm can determine element order only by comparing.

### 4.1. Lower bound of n−1 comparisons

Initially, every element can be the maximum. A comparison between two elements allows eliminating the loser from candidacy as maximum. Each comparison eliminates at most one candidate.

To uniquely identify one remaining candidate capable of being the maximum, at least n−1 elements must be eliminated. Thus every correct algorithm needs at least:

\[
n-1
\]

comparisons in the worst case.

### 4.2. Algorithm matching the bound

~~~text
FIND-MAX(A):
    best = A[0]

    for i = 1 to n - 1:
        if A[i] > best:
            best = A[i]

    return best
~~~

The algorithm compares each remaining element with the current maximum, totaling exactly n−1 comparisons.

Therefore:

\[
T^*_{\max}(n)=n-1=\Theta(n)
\]

The linear scan algorithm achieves the exact lower bound, not merely the same asymptotic order.

### 4.3. Asymptotic optimality and exact optimality

In this example, both the lower bound and the algorithm take n−1 comparisons. We have a stronger result than merely matching order Θ(n): the optimal worst-case comparison count is determined exactly.

Not every problem can find such an exact formula. Usually we only prove bounds that have different constants yet the same asymptotic order.

## 5. Example: searching in an unsorted array

The problem receives an unsorted array and a key x, and must return the position if x appears or report non-existence.

### 5.1. Worst-case lower bound

Suppose the algorithm has not checked a position. If every checked position does not contain x, the unchecked element could still be x. The algorithm cannot distinguish that input from an input where x does not appear, because the observations performed are identical.

Therefore, in the case where x is absent, a correct algorithm must check all n positions:

\[
T^*_{\mathrm{unsorted-search}}(n)=\Omega(n)
\]

### 5.2. Algorithm matching the bound

Linear Search checks elements one by one. It uses at most n checks, so it has an O(n) upper bound.

Combining the two sides:

\[
T^*_{\mathrm{unsorted-search}}(n)=\Theta(n)
\]

Linear Search is asymptotically optimal for this problem in the access model without preprocessing.

### 5.3. What if the array is already sorted?

With a sorted array, Binary Search can find the key in O(log n) comparisons. This does not contradict the Ω(n) lower bound just stated, because the input assumption differs.

If the array must be sorted before searching, preprocessing cost must be counted. If the array is used for multiple queries, sorting cost can be amortized over multiple queries; the optimal problem then depends on query count and how cost is measured.

## 6. Asymptotic optimality does not mean absolute optimality

If A has time Θ(n log n) and the problem lower bound is Ω(n log n), A is optimal in asymptotic order. However, many aspects cannot be concluded from those two notations.

### 6.1. Hidden constants

Two algorithms can both be Θ(n log n):

\[
T_A(n)=2n\log n+10n
\]

\[
T_B(n)=20n\log n+n
\]

For sufficiently large n, both have the same asymptotic order, yet A can be significantly faster. Conversely, for small sizes, the linear term and fixed costs can reverse the ranking.

The Θ notation ignores constant multipliers and lower-order terms. It is not enough to rank all implementations.

### 6.2. Finite input sizes

Asymptotic bounds speak about sufficiently large n. In applications, n may lie only in a small range. An algorithm with a better growth order yet high initialization overhead can be slower over practical input ranges.

For example, Insertion Sort has worst-case Θ(n²), yet is often effective on very small or nearly sorted arrays. A sorting library may use Insertion Sort for short segments inside a hybrid algorithm.

### 6.3. Memory and time are different objectives

Merge Sort needs linear auxiliary memory in common array implementations. Heap Sort can sort in place with O(1) auxiliary memory, yet has different cache characteristics and operation constants.

Both can be asymptotically optimal in comparison count in the corresponding model, yet do not simultaneously optimize every resource.

### 6.4. Hardware and systems

Actual performance also depends on:

- Cache and access locality.
- Memory allocation cost.
- Vectorization capability.
- Thread count and synchronization overhead.
- I/O and data format.
- Memory allocator and runtime.
- Characteristics of input data distribution.

Theoretical lower bounds remain valid in their model, yet do not replace measurements on the target system.

## 7. Lower and upper bounds must match on the same criteria

A common mistake is pairing two results that look similar yet actually speak about different quantities.

### 7.1. Example of mismatched analysis types

Suppose we have:

- Lower bound Ω(n log n) for worst-case.
- Upper bound O(n log n) for expected cost of a randomized algorithm.

These two results are not enough to conclude expected cost is Θ(n log n), nor do they prove the algorithm achieves the worst-case lower bound. The worst-case lower bound could be caused by a few rare inputs or runs, while expectation remains lower.

### 7.2. Example of mismatched models

Suppose an Ω(n log n) lower bound is proved in the comparison-based model, yet the algorithm uses integer operations and counting tables. One cannot conclude the algorithm violates the lower bound; the algorithm is using a stronger model.

### 7.3. Example of mismatched metrics

An Ω(n log n) lower bound on comparison count cannot directly prove an Ω(n log n) lower bound on I/O bytes or memory. Each metric needs a separate argument or a proved transformation.

### 7.4. Checklist before pairing two bounds

| Component | Question to answer |
|---|---|
| Problem | Do both results talk about the exact same problem and same input constraints? |
| Model | Are the permitted operations identical? |
| Metric | Are both counting time, comparisons, memory, or I/O? |
| Analysis type | Are both worst-case, expected, average-case, or high-probability? |
| Size | Is n defined identically? Are bit length or value range counted? |
| Preprocessing | Do both include or exclude preprocessing cost in the same way? |
| Correctness | Does the lower bound apply to all correct algorithms under the same output criterion? |

Only when these items are compatible does pairing Ω and O yield a meaningful Θ conclusion.

## 8. Levels of optimality conclusions

From weak to strong, several conclusions can be distinguished.

### 8.1. An algorithm has a tight bound for itself

If we prove:

\[
T_A(n)=\Theta(f(n))
\]

we know the growth order of A. It is not necessarily true that A is optimal for the problem, because a faster B may exist.

### 8.2. An algorithm matches the problem's lower bound

If every algorithm in M has lower bound Ω(f(n)) and A has upper bound O(f(n)), then A is asymptotically optimal in M with respect to that cost metric.

### 8.3. Exact optimality by operation count

If the lower bound is g(n) operations and the algorithm performs exactly g(n) operations in the worst case, we can say the algorithm achieves the exact bound in that counting model.

For example, finding the maximum by comparison requires and suffices with n−1 comparisons.

### 8.4. Optimality in constants

Constant-factor optimality requires comparing specific coefficients, not merely asymptotic order. An Ω(f(n)) lower bound with constant c and an O(f(n)) algorithm with constant C do not tell us the algorithm achieves the optimal constant.

In many problems, finding the optimal constant is much harder than determining the asymptotic order.

### 8.5. Empirical optimality

Calling an implementation fastest in a benchmark holds only for the chosen dataset, hardware, configuration, and measurement method. Empirical results do not prove it is optimal for all inputs or all models.

A non-asymptotically-optimal algorithm can still be faster at practical sizes due to low constants, good locality, or structured data.

## 9. Optimality depends on the computation model

Lower bounds are always tied to the operations the model permits.

### 9.1. Comparison model

In the comparison model, key order is discovered only via comparisons. The Ω(n log n) sorting bound applies to every algorithm in this model.

### 9.2. Word-RAM

Word-RAM allows operations on w-bit words at O(1) cost under the model. If keys are integers in an appropriate range, algorithms can use bit operations or direct access by value.

A lower bound based solely on comparison trees does not necessarily apply to word-RAM algorithms.

### 9.3. Bit model

The bit model counts cost by the number of input bits and bits needing processing. If keys have length B bits, reading and comparing them can incur cost depending on B.

A Θ(n log n) statement by element count can ignore key-length cost. For a more accurate analysis, both n and B must be considered.

### 9.4. I/O model

When data is larger than RAM, block read and write costs can dominate. An algorithm optimal in CPU operations is not necessarily optimal in block transfers.

In the I/O model, block size B and internal memory capacity M must be stated. The I/O lower bound and the matching algorithm must be compared in the same model.

### 9.5. Parallel algorithms

In parallel models, one can measure:

- Work: total operations across all processors.
- Span: sequential critical-path length.
- Running time with p processors.
- Communication and synchronization cost.

An algorithm can be work-optimal yet not span-optimal, or vice versa. A lower bound on work is not automatically a lower bound on parallel time.

## 10. Lower bounds and optimality for randomized algorithms

For randomized algorithms, one must identify the source of randomness and the guarantee type.

### 10.1. Worst-case expected cost

For a fixed input x, let R be the algorithm's random choices. Expected cost on x:

\[
T_A(x)=\mathbb E_R[cost(A,x;R)]
\]

Worst-case expected cost over inputs of size n:

\[
T_A^{\mathrm{exp-worst}}(n)
=\max_{|x|=n}\mathbb E_R[cost(A,x;R)]
\]

If the problem lower bound applies to worst-case expected cost and A has an upper bound of the same type, we can conclude A is optimal under that criterion.

### 10.2. Expected cost is not synonymous with worst-case over random bits

A randomized algorithm can have expectation Θ(f(n)) yet there may exist a random-bit string producing much larger cost. If the goal is a guarantee over all random strings, one must consider worst-case over both inputs and random choices.

One must not use an expected bound to claim a worst-case bound.

### 10.3. High-probability

An algorithm can achieve:

\[
P(T_A(n)\leq C f(n))\geq1-\delta(n)
\]

This is a high-probability guarantee. To compare optimality, the lower bound must also be stated in a compatible probabilistic form or have a sufficiently strong argument to compare.

### 10.4. Lower bounds for randomized algorithms

A lower bound can apply to all randomized algorithms, yet the proof usually requires techniques such as Yao's principle or minimax arguments. One must clearly state the input distribution, how expectation is taken, and the cost metric.

A lower bound meant only for deterministic algorithms does not automatically constrain randomized algorithms.

## 11. When does an algorithm not yet match a lower bound?

If the problem lower bound is Ω(f(n)) yet algorithm A has upper bound O(g(n)) with g(n) growing faster than f(n), we have not proved A is optimal.

For example:

\[
\text{Problem lower bound }=\Omega(n\log n)
\]

yet:

\[
T_A(n)=O(n\log^2n)
\]

Algorithm A still has an asymptotic gap relative to the lower bound. A better algorithm may exist; or the known lower bound is not yet strong enough to determine optimal complexity.

### 11.1. Gap between upper and lower bounds

If we know:

\[
\Omega(f(n))\leq T^*(n)\leq O(g(n))
\]

and f(n) differs in order from g(n), the gap between the two sides is an open problem or a research target.

One should not call g(n) optimal merely because no better algorithm is known yet. Nor should one conclude a weak lower bound is the true limit of the problem.

### 11.2. Improving the algorithm or improving the lower bound?

There are two directions:

- Design a better algorithm to reduce the upper bound.
- Find a stronger lower bound proof to narrow the gap.

A new result on one side can change our understanding of the problem's difficulty without changing the other side.

## 12. Procedure for proving an algorithm matches a lower bound

When wanting to claim algorithm A is asymptotically optimal, follow these steps:

1. **Define problem P:** state input, output, and correctness condition.
2. **Choose model M:** comparison, word-RAM, bit, I/O, parallel, or another model.
3. **Choose cost metric:** time, comparisons, memory, I/O, work, or span.
4. **Choose analysis type:** worst-case, expected, average-case, or high-probability.
5. **Prove problem lower bound:** applicable to every correct algorithm in M.
6. **Describe algorithm A:** clearly identify version and data structures.
7. **Prove correctness:** ensure A truly solves P.
8. **Prove upper bound:** analyze A to have cost O(f(n)) under the same model and criterion.
9. **Pair the two sides:** deduce A's cost is Θ(f(n)).
10. **Check assumptions:** value range, preprocessing, bit length, randomness source, and input format.
11. **State optimality scope:** specify which model, metric, and analysis type optimality holds under.
12. **Evaluate practice separately:** benchmark constants, memory, cache, and I/O if the goal is choosing an implementation.

### 12.1. Rigorous statement template

"Every correct algorithm solving P in model M requires at least Ω(f(n)) operations in the worst case. Algorithm A solves P and performs O(f(n)) operations in the same model and worst case. Therefore A has complexity Θ(f(n)) and achieves asymptotic optimality for P in M with respect to operation count."

If only a lower bound for A is available, replace "every correct algorithm solving P" with "algorithm A"; then do not conclude A is optimal for the problem.

## 13. Common mistakes

**Assuming A having Θ(f(n)) suffices to call A optimal.** A problem lower bound applying to all algorithms in the model is needed.

**Pairing lower and upper bounds from different models.** Ω(n log n) in the comparison model cannot be paired arbitrarily with an algorithm using integer operations.

**Pairing worst-case with expected-case.** Two different analysis types do not directly form a Θ bound.

**Not specifying the cost metric.** Optimality in comparison count does not automatically optimize memory, I/O, or actual time.

**Ignoring constants and small sizes.** Asymptotic optimality does not guarantee fastest at every finite n.

**Saying absolute optimality when only asymptotic optimality holds.** O, Ω, Θ notations ignore constants and lower-order terms.

**Using an algorithm's lower bound in place of a problem's lower bound.** A slow algorithm does not prove the problem is hard.

**Ignoring preprocessing.** If input is sorted or indexed beforehand, that cost must be counted or declared.

**Not counting bit length.** With large integers, element count n does not describe total input size.

**Using sequential lower bounds to conclude parallel optimality.** Work, span, and time with p processors are different quantities.

**Using worst-case results for applications with special workloads.** Real inputs may have structure allowing another algorithm to run faster.

**Calling benchmark results a proof of optimality.** Experiments only test a specific set of conditions; they do not prove limits for all algorithms.

## 14. Self-check exercises

**Exercise 1.** State two necessary conditions to prove algorithm A matches a problem's Ω(f(n)) lower bound.

**Exercise 2.** Why do the comparison sorting lower bound Ω(n log n) and Merge Sort's upper bound O(n log n) prove Merge Sort is asymptotically optimal?

**Exercise 3.** Finding the maximum by comparison requires at least how many comparisons? How does the scan algorithm match that bound?

**Exercise 4.** An algorithm A has Θ(n²), yet the problem lower bound is only Ω(n log n). Can we conclude A is optimal?

**Exercise 5.** Why does Counting Sort not contradict the Ω(n log n) lower bound of comparison sorting?

**Exercise 6.** An algorithm has worst-case O(n log n), while the problem lower bound is expected Ω(n log n). Is this enough to conclude worst-case optimality?

**Exercise 7.** State two reasons an algorithm with the same Θ(f(n)) can be slower than another algorithm on small inputs.

**Exercise 8.** If the lower bound is Ω(n log n) and algorithm A is O(n log² n), what gap remains?

**Exercise 9.** Why must the model be specified when declaring an algorithm optimal?

**Exercise 10.** Distinguish asymptotic optimality and exact optimality in comparison count.

**Exercise 11.** For randomized algorithms, which sources of randomness must be distinguished when analyzing expected cost?

**Exercise 12.** A benchmark shows A is fastest on a dataset. Why does that not yet prove A is optimal for the problem?

### Suggested answers

1. An Ω(f(n)) lower bound for all correct algorithms in the same model and an O(f(n)) upper bound for A under the same metric and analysis type.
2. Every comparison sort needs Ω(n log n), while Merge Sort achieves O(n log n), so its cost is Θ(n log n) and the order cannot be improved in that model.
3. At least n−1. The scan algorithm compares each new element with the current maximum exactly n−1 times.
4. No. The lower bound is only a weak limit; A may be slower than another algorithm. An algorithm matching the lower bound or a stronger lower bound is needed.
5. Counting Sort exploits integer value domains and counting array access, not belonging to the comparison-only model.
6. No. Worst-case and expected-case do not match. Lower and upper bounds of the same analysis type are needed.
7. Constant multipliers, initialization overhead, allocation, cache locality, and lower-order terms can differ.
8. The upper bound is currently larger than the lower bound by a log n factor; optimality of A is not yet proved.
9. The model specifies permitted operations and costs; changing the model can change the lower bound.
10. Asymptotic optimality matches only the growth order; exact optimality determines the minimum operation count for each n or in the worst case.
11. Inputs can be random and the algorithm's internal choices can be random; one must state which source the expectation is taken over.
12. Benchmarks examine only the measured data, hardware, and configuration; they do not prove limits for all algorithms and all inputs.

## Conclusion

An algorithm matches a problem's lower bound when the lower bound applies to every correct algorithm in the chosen model and the algorithm has a matching upper bound under the same cost metric, same analysis type, and same input assumptions. Then, if both sides are f(n), the algorithm has complexity Θ(f(n)) and is asymptotically optimal within that scope.

Comparison-based sorting is a classic example: every algorithm requires Ω(n log n) comparisons, Merge Sort achieves O(n log n), hence achieving asymptotic optimality. Finding the maximum requires and suffices with n−1 comparisons in the worst case, giving an even stronger exact optimality result. Even so, asymptotic optimality does not mean fastest on all sizes or optimal for all resources. Always state the model, metric, analysis type, and scope of conclusion; then use benchmarks to evaluate constants and practical behavior.
