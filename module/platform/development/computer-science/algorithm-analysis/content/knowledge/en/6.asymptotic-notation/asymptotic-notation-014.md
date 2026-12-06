# Why Big-Ω does not mean best-case

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we learn how to analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Asymptotic Notation** chapter. A common confusion is thinking Big O always speaks about the worst case, Big Ω always speaks about the best case, and Big Θ always speaks about the average case. That mapping is inaccurate. O, Ω, and Θ describe growth relationships between functions. Best case, worst case, and average case describe how we aggregate costs across inputs of the same size.

These are two independent choices. We can analyze an upper bound on the best case, a lower bound on the worst case, or a tight bound on the average case. To read a conclusion properly, one must identify both **the cost function under consideration** and **the asymptotic relation being used**.

## 1. Big Ω is a relationship between two functions

Given two non-negative functions \(f(n)\) and \(g(n)\), with \(g(n)>0\) when n is sufficiently large. We say:

\[
f(n)\in\Omega(g(n))
\]

if there exist a constant \(c>0\) and an integer \(n_0\) such that:

\[
f(n)\geq c\,g(n),\quad \forall n\geq n_0
\]

In words, from a sufficiently large size onward, f is not smaller than a fixed positive multiple of g. Therefore, Ω denotes an **asymptotic lower bound**.

The three commonly used notations mean:

| Notation | Condition from a sufficiently large size | How to read |
|---|---|---|
| \(f(n)\in O(g(n))\) | \(f(n)\leq c g(n)\) for some \(c>0\) | Asymptotic upper bound |
| \(f(n)\in\Omega(g(n))\) | \(f(n)\geq c g(n)\) for some \(c>0\) | Asymptotic lower bound |
| \(f(n)\in\Theta(g(n))\) | \(c_1g(n)\leq f(n)\leq c_2g(n)\) for \(c_1,c_2>0\) | Asymptotic tight bound |

The constants and thresholds n₀ may differ across relations. Asymptotic notation does not require the two functions to be equal, nor does it describe the exact number of operations at individual small sizes.

For example, if:

\[
f(n)=3n^2+5n+7
\]

then:

\[
f(n)\in O(n^2),\quad
f(n)\in\Omega(n^2),\quad
f(n)\in\Theta(n^2)
\]

Therefore, Ω is not the name of a type of input or a way of choosing a case. It is a mathematical statement about the growth rate of function f relative to function g.

### 1.1. A lower bound does not have to be a tight bound

If \(f(n)=n^2\), we have both:

\[
f(n)\in\Omega(n^2)
\]

and:

\[
f(n)\in\Omega(n)
\]

Both are true. However, \(\Omega(n)\) is a weaker lower bound because it does not fully reflect the growth rate of f.

Similarly, a function belonging to \(O(n^3)\) does not mean it actually grows cubically. If the function is \(n^2\), the statement \(O(n^3)\) is still true yet loose. To accurately describe the growth order, one usually seeks a tight bound \(\Theta(g(n))\).

When reading an Ω statement, ask: is this the strongest lower bound being proved, or just a true yet weak lower bound?

## 2. Best case and worst case are ways of selecting inputs

Suppose algorithm A processes valid inputs of size n. Let \(I_n\) be the set of inputs of that size, and \(C_A(x)\) be the actual cost when running A on input x.

We define the worst-case cost function:

\[
T_A^{\mathrm{worst}}(n)
=\max_{x\in I_n}C_A(x)
\]

This is the largest cost among inputs of size n.

The best-case cost function is:

\[
T_A^{\mathrm{best}}(n)
=\min_{x\in I_n}C_A(x)
\]

This is the smallest cost among inputs of size n.

If there is a probability distribution D on inputs, the average or expected cost is described by:

\[
T_A^{\mathrm{avg}}(n)
=\mathbb{E}_{x\sim D_n}[C_A(x)]
\]

An average result is only meaningful when the distribution \(D_n\) is specified. A uniform distribution over all inputs, a distribution based on real-world data, and a distribution induced by a randomized algorithm can lead to different expectation functions.

The three functions above answer three different questions:

- Best case: is there an input of size n that lets the algorithm run least expensively?
- Worst case: which input of size n makes the algorithm most expensive?
- Average case: under the chosen distribution, what is the expected cost?

Only after defining one of these functions do we use O, Ω, or Θ to describe its growth rate.

## 3. Combining two axes: input case and asymptotic notation

We can combine the types of cost functions with the asymptotic notations:

| Cost function | Upper bound | Lower bound | Tight bound |
|---|---|---|---|
| Best case \(T^{\mathrm{best}}(n)\) | \(O(g(n))\) | \(\Omega(g(n))\) | \(\Theta(g(n))\) |
| Worst case \(T^{\mathrm{worst}}(n)\) | \(O(g(n))\) | \(\Omega(g(n))\) | \(\Theta(g(n))\) |
| Average case \(T^{\mathrm{avg}}(n)\) | \(O(g(n))\) | \(\Omega(g(n))\) | \(\Theta(g(n))\) |

For example, the following statements are all meaningful:

- The worst case has upper bound \(O(n^2)\).
- The worst case has lower bound \(\Omega(n\log n)\).
- The best case has tight bound \(\Theta(n)\).
- The average case has tight bound \(\Theta(n\log n)\), under a specific input distribution.

No notation by itself decides which case type we are considering. The description of the cost function decides that.

### 3.1. How to read a statement accurately

Consider the sentence:

> The worst-case time of the algorithm belongs to \(\Omega(n)\).

This sentence means there exist c and n₀ such that for all sufficiently large n, the worst-case cost at size n is at least \(cn\). Because the worst-case cost is the maximum value, this statement guarantees that at every sufficiently large size there is at least one input causing the algorithm to take at least that much.

It does not say every input of size n requires at least \(cn\) operations. Nor does it say the best-case input requires linear time.

Conversely, if one says:

> The best-case time belongs to \(\Omega(n)\).

Because best-case time is the minimum value over all inputs of size n, this statement is stronger: from a sufficiently large size onward, even the most favorable input requires at least \(cn\) operations. Then every input of the same size also has at least that cost.

## 4. Example: linear search

Consider the algorithm for finding value x in an array A of n elements:

~~~text
LINEAR-SEARCH(A, n, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Assume each comparison between A[i] and x has constant cost.

**Best case:** x is at the first position. The algorithm only performs one comparison, so:

\[
T^{\mathrm{best}}(n)=\Theta(1)
\]

**Worst case:** x is at the last position or does not exist. The algorithm must check n elements, so:

\[
T^{\mathrm{worst}}(n)=\Theta(n)
\]

From here, we can say:

\[
T^{\mathrm{worst}}(n)\in\Omega(n)
\]

and:

\[
T^{\mathrm{best}}(n)\in\Omega(1)
\]

However, we also have:

\[
T^{\mathrm{worst}}(n)\in\Omega(1)
\]

The last statement is mathematically true yet too weak to describe worst-case behavior. It does not turn the worst case into the best case.

This example shows two independent ideas:

- Best case or worst case is determined by the position or characteristics of the input.
- Ω indicates what growth rate a chosen cost function is bounded below by.

If writing "linear search has Ω(n)", one must specify which cost function is being discussed. In ordinary analysis contexts, writers often mean a lower bound for the worst case, yet it should be stated explicitly rather than left for the reader to guess.

## 5. A lower bound of the worst case does not describe the best case

With linear search, we saw:

\[
T^{\mathrm{worst}}(n)=\Theta(n)
\]

while:

\[
T^{\mathrm{best}}(n)=\Theta(1)
\]

Therefore, the statement \(T^{\mathrm{worst}}(n)\in\Omega(n)\) is completely compatible with there being inputs where the algorithm needs only one comparison.

This is an important point when reading books or documents: the phrase "lower bound" is often used to talk about a lower bound of a cost function, and many problems focus on the worst-case cost function. That does not mean Ω is notation for the best case.

### 5.1. Example: sorting with insertion sort

Insertion sort inserts each element into the right position within the already-sorted part:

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

If the array is already sorted in ascending order, the inner loop condition fails immediately on every iteration. With the implementation above, the number of checks and work is linear in n:

\[
T^{\mathrm{best}}(n)=\Theta(n)
\]

If the array is sorted in reverse order, each new element may have to shift past most of the elements before it. The total number of shifts is proportional to:

\[
1+2+\cdots+(n-1)=\frac{n(n-1)}2
\]

Therefore:

\[
T^{\mathrm{worst}}(n)=\Theta(n^2)
\]

Both functions can be described using Ω:

\[
T^{\mathrm{best}}(n)\in\Omega(n)
\]

\[
T^{\mathrm{worst}}(n)\in\Omega(n^2)
\]

Here, the Ω(n) lower bound of the best case and Ω(n²) of the worst case do not contradict. They apply to two different functions.

## 6. Understanding quantifiers when proving Ω

The quantifier definition helps avoid confusion.

For the worst-case function:

\[
T^{\mathrm{worst}}(n)
=\max_{x\in I_n}C_A(x)
\]

If we prove:

\[
T^{\mathrm{worst}}(n)\in\Omega(g(n))
\]

then there exist \(c>0\) and \(n_0\) such that for all \(n\geq n_0\):

\[
\max_{x\in I_n}C_A(x)\geq c g(n)
\]

By the definition of maximum, that means at every sufficiently large size, there is at least one input reaching a cost of \(cg(n)\) or more.

For the best-case function:

\[
T^{\mathrm{best}}(n)
=\min_{x\in I_n}C_A(x)
\]

If we prove:

\[
T^{\mathrm{best}}(n)\in\Omega(g(n))
\]

then:

\[
\min_{x\in I_n}C_A(x)\geq c g(n)
\]

Therefore, every input of size n has cost at least \(cg(n)\). This is a strong guarantee: no favorable input lets the algorithm run faster than order g(n).

The difference lies in taking max or min before applying Ω. The Ω notation does not change the meaning of that extremum operation.

## 7. Lower bound of an algorithm and lower bound of a problem

Another distinction that is also important is a lower bound for a specific algorithm and a lower bound for the problem itself.

### 7.1. Lower bound of an algorithm

When saying algorithm A has worst-case time \(\Omega(n)\), we are describing the behavior of A. Another algorithm solving the same problem might be faster or slower.

For example, linear search on an unsorted array has worst-case time \(\Theta(n)\). If the data is already sorted and binary search can be used, query time can be \(\Theta(\log n)\), not counting data-preparation cost.

### 7.2. Lower bound of a problem

A problem lower bound seeks to prove that **every algorithm** in a specified model of computation needs at least a certain amount of a resource in the case under consideration.

For example, in the comparison model, sorting n distinct elements has a worst-case lower bound of \(\Omega(n\log n)\) comparisons. This is a result about the comparison-based sorting problem, not just about one specific implementation.

A problem lower bound is usually harder to prove because it must cover the entire class of allowed algorithms. The statement also needs to specify the model: comparison algorithms, the RAM model, the I/O model, or another model.

### 7.3. Why are lower bounds useful?

Lower bounds help evaluate whether an algorithm is close to optimal. If an algorithm has an upper bound \(O(n\log n)\), while the problem has a lower bound \(\Omega(n\log n)\) in the same model and same case, we can conclude the optimal order is:

\[
\Theta(n\log n)
\]

If the upper bound and lower bound are still far apart, there may still be room to improve the algorithm or the analysis model is not tight enough.

One cannot conclude optimality merely from the algorithm having some Ω lower bound. One must compare the upper bound of the algorithm with the lower bound of the problem under the same conditions.

## 8. A lower bound can be true yet unhelpful

Because a lower bound does not need to be tight, an algorithm can have many true Ω statements.

For insertion sort in the worst case:

\[
T^{\mathrm{worst}}(n)=\Theta(n^2)
\]

From that, all of the following statements are true:

\[
T^{\mathrm{worst}}(n)\in\Omega(1)
\]

\[
T^{\mathrm{worst}}(n)\in\Omega(n)
\]

\[
T^{\mathrm{worst}}(n)\in\Omega(n\log n)
\]

\[
T^{\mathrm{worst}}(n)\in\Omega(n^2)
\]

However, only the last bound is tight in growth order. The weaker bounds are not wrong; they simply do not give us much information.

When reporting an analysis, seek the strongest lower bound that can be proved. If there is not yet enough basis to prove a tight bound, explicitly state the existing bound as a lower bound or upper bound, without elevating it to Θ on your own.

## 9. The average case also needs a distribution

The average case is not a level lying halfway between best case and worst case in a simple arithmetic sense. It is an expectation over an input distribution.

With linear search, suppose:

- The array has n elements.
- The value to find is always present.
- Each position has equal probability of being the position containing the value.
- The algorithm scans from left to right.

The expected number of comparisons is:

\[
E[C]
=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
\]

Therefore:

\[
T^{\mathrm{avg}}(n)=\Theta(n)
\]

If the probability that the element lies near the front of the array is much higher, the expectation can be smaller. If the element is often absent, every not-found query must scan the entire array. When the distribution changes, the average-case function can also change.

We can say:

\[
T^{\mathrm{avg}}(n)\in\Omega(n)
\]

in the uniform-distribution model above. This is a lower bound of the expectation function, not an assertion that we are considering the best case.

## 10. How to read and write complexity conclusions

A clear conclusion needs three components:

1. **Algorithm and resource:** which algorithm is being considered, time or memory, number of comparisons or number of I/O operations?
2. **Cost function:** best case, worst case, average case, or expectation under which distribution?
3. **Asymptotic relation:** upper bound O, lower bound Ω, or tight bound Θ?

Examples of good phrasing:

- "The number of comparisons in the worst case of linear search is \(\Theta(n)\)."
- "With uniformly distributed target positions and the target always present, the expected number of comparisons is \(\Theta(n)\)."
- "The best case of linear search is \(\Theta(1)\)."
- "In the comparison model, every algorithm sorting n distinct elements requires \(\Omega(n\log n)\) comparisons in the worst case."

Sentences like "the algorithm's Big Ω is best case" or "Big O is worst case" are not precise enough because they lack the cost function and scope of application.

### 10.1. A notation pattern to use

When taking notes, subscripted notations can be used to avoid ambiguity:

\[
T_A^{\mathrm{best}}(n),\quad
T_A^{\mathrm{worst}}(n),\quad
T_A^{\mathrm{avg}}(n)
\]

Then write the corresponding bound, for example:

\[
T_A^{\mathrm{best}}(n)\in\Theta(1)
\]

\[
T_A^{\mathrm{worst}}(n)\in\Theta(n)
\]

This notation clearly shows which function is being bounded. If not using subscripts, state it in words right in the sentence.

## 11. Procedure to avoid confusion when analyzing

When encountering a question about Big Ω, follow this order:

1. **Identify the input domain:** what are the valid inputs of size n?
2. **Define the cost:** which operation, time, memory, or resource is counted?
3. **Select the case function:** taking minimum, maximum, or expectation under a distribution?
4. **Write the function explicitly:** such as \(T^{\mathrm{worst}}(n)\), rather than just writing T(n) if there is any risk of ambiguity.
5. **Prove the bound:** find constant c and threshold n₀ according to the definition of O, Ω, or Θ.
6. **Check tightness:** can both an upper bound and a lower bound of the same order be proved?
7. **State the model:** if the result depends on the RAM, comparison, I/O, or bit model, state it clearly.

A quick self-check is to replace the phrase "Big Ω" with "at least a constant multiple of function g from a sufficiently large size onward". If the interpreted sentence does not match the cost function under consideration, you may have confused a lower bound with an input case.

## 12. Common misconceptions

**"Ω is the best case."** False. Ω is a lower bound of a function. That function can be best-case, worst-case, or average-case.

**"O is always the worst case."** False. O can upper-bound any chosen cost function, including the best-case function or the expected function.

**"If worst-case time is Ω(n), every input needs Ω(n)."** Incorrect. Since the worst-case function takes the maximum value, that bound only guarantees there is a sufficiently expensive input at every sufficiently large size.

**"Ω(n) means running time is exactly n."** Incorrect. Ω(n) only says the time does not grow slower than a constant multiple of n; the function can grow as \(n\log n\), \(n^2\), or faster.

**"A weak lower bound also fully describes the algorithm."** Incorrect. If the time is \(\Theta(n^2)\), the statement \(\Omega(1)\) is true yet not as useful as \(\Omega(n^2)\).

**"The average case is the average of the best case and worst case."** Incorrect. Average case depends on the input distribution and the cost on each instance.

**"A lower bound of one algorithm is a lower bound of the problem."** Incorrect. A bound of one algorithm only speaks about that algorithm. A problem lower bound must apply to every algorithm in the stated model.

**"Having an upper bound and a lower bound is enough to conclude Θ without checking."** Only when both bounds apply to the same function, the same resource, the same input domain, and have the same growth order.

## 13. Self-check exercises

**Exercise 1.** What does the statement \(f(n)\in\Omega(n)\) mean according to the definition with a constant and threshold n₀?

**Exercise 2.** An algorithm has best-case time \(\Theta(1)\) and worst-case time \(\Theta(n)\). Does the statement "worst-case time belongs to \(\Omega(n)\)" contradict the best case? Explain.

**Exercise 3.** If \(f(n)=n^2\), which of the statements \(f\in\Omega(1)\), \(f\in\Omega(n)\), \(f\in\Omega(n^2)\), \(f\in\Omega(n^3)\) are true?

**Exercise 4.** For linear search, determine the best-case and worst-case cost functions when the target is always present in the array.

**Exercise 5.** Why is proving an \(\Omega(n\log n)\) lower bound for every comparison-based sorting algorithm stronger than proving the same bound for one specific implementation?

**Exercise 6.** A document writes "the algorithm has Big Ω of \(n^2\)". List the information that needs to be added for the statement to have clear meaning.

### Answer hints

1. There exist \(c>0\) and \(n_0\) such that for all \(n\geq n_0\), \(f(n)\geq c n\).
2. No contradiction. The two statements speak about two different functions: the worst-case function and the best-case function.
3. The first three statements are true; \(n^2\notin\Omega(n^3)\) because \(n^2/n^3=1/n\) approaches 0.
4. If the target is at the first position, best-case is \(\Theta(1)\). If at the end, worst-case is \(\Theta(n)\).
5. A bound for all algorithms covers the entire class of algorithms in the comparison model. A bound for one implementation only describes the behavior of that implementation alone.
6. Must state the algorithm or problem, the resource being measured, the best/worst/average cost function, the input domain, and the model of computation.

## Conclusion

Big Ω denotes an asymptotic lower bound of a function. Best case, worst case, and average case are ways of constructing a cost function from an input set. Therefore, Ω does not mean best case; it can be applied to any defined cost function.

When analyzing, identify the cost function first, and only then choose O, Ω, or Θ to describe the growth rate. Clear phrasing such as "lower bound of worst-case time" or "tight bound of average-case time under a uniform distribution" keeps conclusions accurate, verifiable, and unambiguous.
