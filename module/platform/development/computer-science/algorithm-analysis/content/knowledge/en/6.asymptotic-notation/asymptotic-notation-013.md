# Why Big-O does not mean worst-case

In algorithm literature, we often read sentences like "linear search has complexity \(O(n)\)" or "insertion sort has complexity \(O(n^2)\)". Many people immediately assume that Big O literally means worst-case running time. That interpretation is mathematically inaccurate. **Big O describes an asymptotic upper bound of a function; best case, average case, or worst case specifies how the cost function is constructed from the inputs.** The two concepts answer two different questions.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we use asymptotic notation to describe time, memory, number of operations, and other resources as input size grows. To properly read a conclusion like \(O(n\log n)\), one needs to know which function is being bounded: best-case, worst-case, average-case, or expected cost function. This lesson separates those two axes, explains how each function is constructed, and provides ways to write clear conclusions when analyzing or comparing algorithms.

## 1. Two independent questions in complexity analysis

When analyzing an algorithm, we need to answer two questions:

1. **Which type of case is being considered?** The most favorable input, the least favorable input, the average under a distribution, or the expectation over randomness?
2. **With which asymptotic bound are we describing the cost function?** Upper bound \(O\), lower bound \(\Omega\), tight bound \(\Theta\), or strict relations \(o,\omega\)?

These are two independent axes. The worst case can be \(O(n^2)\), \(\Theta(n^2)\), or even only have an upper bound \(O(n^3)\) if we have not yet proved a tight bound. The best case can also be described using \(O\), \(\Omega\), or \(\Theta\). None of the notations \(O,\Omega,\Theta,o,\omega\) by itself selects best case or worst case.

For example, if an algorithm has worst-case time \(\Theta(n^2)\), then the statement "the worst-case time is \(O(n^2)\)" is true. However, \(O(n^2)\) is a way of stating an upper bound for the worst-case time function; the phrase "worst-case" comes from the function under consideration, not from the \(O\) notation.

## 2. From individual inputs to cost functions

Let \(\mathcal I_n\) be the set of valid inputs of size \(n\). For algorithm \(A\), denote:

\[
C_A(x)
\]

as the cost of executing the algorithm on a specific input \(x\). Cost can be the number of operations, number of comparisons, peak memory bytes, number of I/O block transfers, or another quantity. The unit must be specified before analyzing.

Since inputs of the same size \(n\) can differ, \(C_A(x)\) does not necessarily have the same value for all \(x\in\mathcal I_n\). We can construct functions of \(n\) in different ways.

### 2.1. Best case

The best-case cost is the smallest cost among inputs of size \(n\):

\[
T_{\mathrm{best}}(n)
=\min_{x\in\mathcal I_n} C_A(x).
\]

This function answers: among valid inputs of the same size, how fast can the algorithm run? It describes the most favorable situation.

### 2.2. Worst case

The worst-case cost is the largest cost among inputs of size \(n\):

\[
T_{\mathrm{worst}}(n)
=\max_{x\in\mathcal I_n} C_A(x).
\]

This function answers: for an input of size \(n\), what is the maximum cost we need to budget for? This is the common choice when wanting a guarantee for all valid inputs.

### 2.3. Average case

If there is a probability distribution \(D_n\) over inputs of size \(n\), the average-case cost is:

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{X\sim D_n}[C_A(X)].
\]

For a finite input set with probabilities \(p_x\), this expression is:

\[
T_{\mathrm{avg}}(n)
=\sum_{x\in\mathcal I_n}p_x C_A(x),
\qquad
\sum_{x\in\mathcal I_n}p_x=1.
\]

There is no single unique "average" value without specifying the input distribution. The average over equiprobable permutations can differ from the average over nearly sorted data. When using the term average-case, one must state the assumption about the distribution or data generation model.

## 3. Big O is an asymptotic upper bound

Given two functions \(f(n)\) and \(g(n)\), with \(g(n)>0\) from a sufficiently large index onward. We say:

\[
f(n)=O(g(n))
\]

if there exist constants \(c>0\) and \(n_0\) such that:

\[
0\le f(n)\le c\,g(n)
\qquad\text{for all }n\ge n_0.
\]

In other words, from a sufficiently large size onward, \(g(n)\) multiplied by a constant factor is an upper bound of \(f(n)\). The constant \(c\) and threshold \(n_0\) do not need to apply to all small values of \(n\).

This definition contains no min, max, or expectation over inputs. It only speaks about the relationship between two functions. Therefore, we can apply Big O to any defined cost function, such as:

\[
T_{\mathrm{best}}(n)=O(g(n)),
\]

\[
T_{\mathrm{worst}}(n)=O(g(n)),
\]

\[
T_{\mathrm{avg}}(n)=O(g(n)).
\]

Each line is a different statement because the function on the left-hand side is different, even though all use the \(O\) notation.

### 3.1. Big O does not have to be a tight bound

If \(f(n)=\Theta(n)\), it is also true to say:

\[
f(n)=O(n),\qquad f(n)=O(n^2),\qquad f(n)=O(n^3).
\]

The bounds \(O(n^2)\) and \(O(n^3)\) are true yet looser. Therefore, when wanting to say the function grows strictly at the order of \(n\), we usually use \(\Theta(n)\), because this notation provides both an upper bound and a lower bound.

Big O does not mean "equal to" the function written inside. For example, \(O(n^2)\) does not mean the algorithm always performs \(n^2\) operations; it only means the cost is bounded above by a constant multiple of \(n^2\) when \(n\) is sufficiently large.

### 3.2. Relationship with other notations

| Notation | Role |
|---|---|
| \(O(g(n))\) | Asymptotic upper bound |
| \(\Omega(g(n))\) | Asymptotic lower bound |
| \(\Theta(g(n))\) | Upper and lower bounds of the same order |
| \(o(g(n))\) | Smaller than \(g\) in the sense that the ratio approaches 0 |
| \(\omega(g(n))\) | Larger than \(g\) in the sense that the ratio approaches infinity |

These notations describe growth relationships between functions. They do not encode the type of input case.

## 4. Table combining the two axes

We can place the case type on one axis and the asymptotic notation on the other axis:

| Cost function under consideration | Example statement |
|---|---|
| Best case | \(T_{\mathrm{best}}(n)=O(n)\) |
| Worst case | \(T_{\mathrm{worst}}(n)=O(n^2)\) |
| Average case | \(T_{\mathrm{avg}}(n)=\Theta(n\log n)\) |
| Expected over randomness | \(\mathbb E[T(n)]=O(n\log n)\) |

The statements above have different meanings. The phrases "best", "worst", "average", or "expected" specify how the cost function is constructed. The \(O\) or \(\Theta\) notation specifies how tight the bound is.

In many books and exercises, the sentence "the algorithm has complexity \(O(f(n))\)" is often used under an implicit convention that worst-case time is being discussed. That is a common presentation convention, not the definition of Big O. When there is potential for confusion, write explicitly \(T_{\mathrm{worst}}(n)=O(f(n))\) or \(T_{\mathrm{avg}}(n)=O(f(n))\).

## 5. Example 1: Linear search

Given an array \(A\) of \(n\) elements and a value \(x\) to find. Linear search checks sequentially from the beginning of the array:

~~~text
linearSearch(A, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

The cost here is measured by the number of comparisons \(A[i]==x\).

### Best case

If \(x\) is at the first position, the algorithm needs only one comparison:

\[
T_{\mathrm{best}}(n)=1=\Theta(1).
\]

Since \(\Theta(1)\) is also \(O(n)\) for \(n\ge1\), we can write \(T_{\mathrm{best}}(n)=O(n)\), yet that is a loose bound. A more useful tight bound is \(\Theta(1)\).

### Worst case

If \(x\) is at the end of the array or does not appear, the algorithm may check all \(n\) elements:

\[
T_{\mathrm{worst}}(n)=n=\Theta(n).
\]

Therefore the statement "the worst-case time of linear search is \(O(n)\)" is accurate. However, \(O(n)\) does not inherently carry the meaning of worst case; we already specified the worst-case function before applying the upper bound.

### Average case

Suppose \(x\) is definitely in the array and its position is chosen uniformly at random among the \(n\) positions. The numbers of comparisons are \(1,2,\ldots,n\), so:

\[
T_{\mathrm{avg}}(n)
=\frac1n\sum_{i=1}^{n}i
=\frac{n+1}{2}
=\Theta(n).
\]

In this model, the average-case time also has linear order. If the position distribution is different, or the probability that \(x\) does not exist is non-zero, the average expression changes; however, with the uniform distribution stated above, the conclusion is \(\Theta(n)\).

| Case | Number of comparisons | Tight bound |
|---|---:|---|
| Best case | \(1\) | \(\Theta(1)\) |
| Worst case | \(n\) | \(\Theta(n)\) |
| Average case, uniform successful position | \((n+1)/2\) | \(\Theta(n)\) |

This example shows that the same algorithm has multiple cost functions. Big O only describes an upper bound of the function we select.

## 6. Example 2: Insertion sort

Insertion Sort builds the sorted segment by taking each next element and inserting it into the right position:

~~~text
insertionSort(A):
    for i = 1 to n - 1:
        key = A[i]
        j = i - 1
        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1
        A[j + 1] = key
~~~

### Best case

If the array is already sorted in non-decreasing order, the condition A[j] > key is false on the very first check of each iteration. The outer loop runs \(n-1\) times, so:

\[
T_{\mathrm{best}}(n)=\Theta(n).
\]

### Worst case

If the array is sorted in strictly decreasing order, the element in iteration \(i\) must pass through \(i\) preceding elements. The total number of shifts is proportional to:

\[
1+2+\cdots+(n-1)
=\frac{n(n-1)}2
=\Theta(n^2).
\]

Therefore:

\[
T_{\mathrm{worst}}(n)=\Theta(n^2).
\]

### Average case

Suppose all permutations of \(n\) distinct keys are equally likely. The expected number of inversions of a permutation is:

\[
\mathbb E[I]=\frac{n(n-1)}4.
\]

Each inversion creates one shift during insertion. In addition, there is a linear cost to traverse the elements. Therefore the average-case time is:

\[
T_{\mathrm{avg}}(n)=\Theta(n^2).
\]

In this example, best-case time is \(\Theta(n)\), while average and worst cases are both \(\Theta(n^2)\). Saying "Insertion Sort is \(O(n^2)\)" usually means an upper bound for the worst case by common convention. If wanting a complete description, state each case clearly.

## 7. Example 3: Binary search

Binary search requires a sorted array. At each comparison, the algorithm eliminates roughly half of the remaining search range.

~~~text
binarySearch(A, x):
    left = 0
    right = n - 1
    while left <= right:
        mid = left + floor((right - left) / 2)
        if A[mid] == x:
            return mid
        if x < A[mid]:
            right = mid - 1
        else:
            left = mid + 1
    return NOT_FOUND
~~~

If the element is right in the middle on the first check, the best-case cost is \(\Theta(1)\). If halving must continue until the search range is empty or only one element remains, the number of comparisons is \(\Theta(\log n)\). Therefore:

\[
T_{\mathrm{best}}(n)=\Theta(1),\qquad
T_{\mathrm{worst}}(n)=\Theta(\log n).
\]

If choosing uniformly among the \(n\) successful positions, or uniformly among the \(n+1\) insertion intervals for an unsuccessful query, the average-case time is also of order \(\Theta(\log n)\). However, the specific average value depends on the query distribution.

We can say the worst-case time is \(O(\log n)\), or the best-case time is \(O(1)\). It is also true as an upper bound to say \(T_{\mathrm{best}}(n)=O(\log n)\), though that statement is not as tight as \(\Theta(1)\).

## 8. Example 4: Hash tables and expected time

A hash table stores keys in a finite number of slots by applying a hash function. If the load factor is kept at an appropriate level and the hash function distributes keys sufficiently evenly under the assumed model, search, insert, or delete operations usually have expected time \(O(1)\).

However, if many keys collide into the same slot and are stored in a long chain, an operation may have to inspect up to \(n\) keys. Therefore, the worst-case lookup time can reach:

\[
T_{\mathrm{worst}}(n)=\Theta(n).
\]

In a good hashing model, the expected time can be:

\[
\mathbb E[T(n)]=O(1).
\]

The two statements do not contradict because they describe two different functions. When saying "a hash table has \(O(1)\)", the writer is usually referring to the expected time or amortized time of an operation under specific assumptions. Without stating the assumptions, that sentence can mislead readers into thinking every operation has a constant worst-case bound.

## 9. What are input-averaged expectation and algorithmic-randomness expectation?

Two concepts are often both called "average", yet they can differ.

### 9.1. Average over input distribution

For a deterministic algorithm, the same input always produces the same execution path. We draw a random input \(X\) according to distribution \(D_n\), and compute:

\[
\mathbb E_{X\sim D_n}[C_A(X)].
\]

This is average-case analysis over the input. The result depends on \(D_n\). If the way data is generated changes, the average time can change.

### 9.2. Expectation over random choices of the algorithm

For a randomized algorithm, a fixed input can produce different execution paths depending on coin flips, pivot choices, or sampling. Holding input \(x\) fixed, we can consider:

\[
\mathbb E_R[C_A(x,R)],
\]

where \(R\) represents the internal random choices of the algorithm.

For example, randomized Quick Sort picks a random pivot. For a fixed input consisting of distinct keys, the expectation over pivot choices can be \(\Theta(n\log n)\), while there still exists a sequence of pivot choices making the number of comparisons reach \(\Theta(n^2)\).

### 9.3. Combining both sources of randomness

If both the input and the algorithm are random, we can take the expectation over both:

\[
\mathbb E_{X\sim D_n,R}[C_A(X,R)].
\]

If wanting a guarantee for all inputs while still allowing a randomized algorithm, another quantity is the worst-case expectation:

\[
\max_{x\in\mathcal I_n}\mathbb E_R[C_A(x,R)].
\]

When presenting an expected result, state clearly whether the randomness comes from the input, from the algorithm, or from both.

### 9.4. Amortized analysis is not probabilistic average-case analysis

Amortized analysis also speaks about average cost over multiple operations, yet does not need to assume inputs are chosen randomly. We consider the total cost of an arbitrary sequence of operations and divide by the number of operations to obtain the amortized bound per operation.

For example, a dynamic array doubles its capacity when full. Most append operations simply write into the next slot, costing \(O(1)\). When the array is full, an append must allocate a new region and copy \(n\) elements, so that individual operation takes \(O(n)\). Nonetheless, over \(m\) consecutive appends, copies occur at capacities 1, 2, 4, 8, ...; the total number of copied elements is bounded by a geometric series summing to \(O(m)\). Therefore the total cost of \(m\) operations is \(O(m)\), and the amortized cost per operation is \(O(1)\).

This is a guarantee over a sequence of operations, not an expectation under a probability distribution. An individual operation can still take \(O(n)\). When saying "appending to a dynamic array has amortized cost \(O(1)\)", Big O is bounding the amortized cost function; it does not assert that every append has \(O(1)\) worst-case time, nor does it say the data is chosen randomly.

## 10. Why is Big O usage often associated with worst-case?

In introductory courses, the worst case is often chosen for several reasons:

- It provides a guarantee for all valid inputs of the same size.
- It requires no assumption on the probability distribution of data.
- It helps budget time and memory limits in unfavorable situations.
- It provides a conservative basis for comparing algorithms.

Therefore, many texts shorten "the worst-case time function belongs to \(O(g(n))\)" to "the time complexity is \(O(g(n))\)". This shorthand is convenient when the context has already standardized worst-case analysis.

However, if the context is not yet clear, the sentence "the algorithm is \(O(n^2)\)" fails to specify whether it refers to:

- best-case time;
- worst-case time;
- average-case time;
- expected time;
- auxiliary memory;
- or another quantity.

Therefore, a complete presentation should state both the cost function and the bound type.

## 11. How to write unambiguous conclusions

Instead of merely writing:

> The algorithm has complexity \(O(n^2)\).

Write more specifically:

- "The number of comparisons in the worst case is \(T_{\mathrm{worst}}(n)=O(n^2)\)."
- "For a sorted input, the best-case time of Insertion Sort is \(\Theta(n)\)."
- "If input permutations are equiprobable, the average-case time of Insertion Sort is \(\Theta(n^2)\)."
- "Assuming uniform hashing and a bounded load factor, the expected time for a lookup is \(O(1)\)."
- "The auxiliary memory of the algorithm is \(O(n)\), regardless of whether best-case or worst-case time is considered if the allocated memory does not vary across execution paths."

A good report should also state:

1. What the input size is measured by.
2. Whether the counted resource is time, comparisons, memory, or I/O.
3. Which case type the cost function belongs to.
4. Whether the asymptotic notation is an upper bound, lower bound, or tight bound.
5. Any assumptions about data distribution or randomness.

## 12. Common mistakes

- **Saying Big O literally is worst-case.** Big O is an upper bound; worst-case is taking the maximum over inputs of the same size.
- **Omitting which function is being bounded.** \(T_{\mathrm{best}}\), \(T_{\mathrm{avg}}\), and \(T_{\mathrm{worst}}\) are different functions.
- **Treating \(O(g(n))\) as a tight bound.** If wanting to describe the exact order, both upper and lower bounds must be proved to use \(\Theta(g(n))\).
- **Using "average" without stating a distribution.** An average value is undefined without knowing the probabilities of inputs.
- **Confusing expectation over inputs with expectation over the algorithm.** One randomizes the data, the other randomizes the execution path.
- **Comparing quantities of different kinds.** For example, the comparison count of one algorithm with the I/O byte count of another algorithm.
- **Inferring actual runtime solely from asymptotic order.** Constants, cache memory, data access, and hardware can still decide outcomes at practical scales.
- **Forgetting algorithm preconditions.** Binary search is only valid when the data is sorted under the same comparison rule.

## 13. Self-check

**Question 1.** What does Big O describe?

**Answer:** Big O describes an asymptotic upper bound of a function. It does not by itself determine whether that function is best-case, worst-case, average-case, or expected-case time.

**Question 2.** If \(T_{\mathrm{worst}}(n)=\Theta(n^2)\), can we write \(T_{\mathrm{worst}}(n)=O(n^2)\)?

**Answer:** Yes. \(\Theta(n^2)\) includes both an upper bound and a lower bound, so it implies \(O(n^2)\).

**Question 3.** Why can the statement \(T_{\mathrm{best}}(n)=O(n^2)\) be true yet unhelpful?

**Answer:** Because a best-case function of \(\Theta(n)\) is also \(O(n^2)\). That bound is true yet too loose; \(\Theta(n)\) describes it more accurately.

**Question 4.** What are the best-case and worst-case times of linear search, respectively?

**Answer:** If found immediately at the first element, best-case is \(\Theta(1)\). If the element is at the end or absent, worst-case is \(\Theta(n)\).

**Question 5.** Can we say an algorithm's average-case time is \(\Theta(n)\) without stating the input distribution?

**Answer:** We should not. One must clearly state the probability distribution or input model used to take the average.

**Question 6.** Does the expected time of randomized Quick Sort necessarily equal its worst-case time over all pivot choices?

**Answer:** No. Expectation averages over the algorithm's random choices; worst case considers the most unfavorable choice. The two quantities can have different orders.

---

Big O is the language for describing an upper bound of a cost function. Best case, worst case, average case, and expected case are different ways of defining that cost function. When writing or reading a complexity conclusion, identify the function under consideration first, and only then choose \(O\), \(\Omega\), \(\Theta\), \(o\), or \(\omega\). This separation makes conclusions accurate, verifiable, and meaningful when comparing algorithms by input scale.
