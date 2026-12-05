# Definition of Ω and the meaning of a lower bound on a cost function

When analyzing algorithms, we often want to know how fast the running time grows as the input size increases. The \(O\) notation describes an asymptotic upper bound; the \(\Omega\) notation describes an asymptotic lower bound. A lower bound is meaningful because it indicates the minimum amount of work a cost function must perform relative to the input scale. In some problems, a lower bound also indicates that no algorithm in a specified model of computation can solve the problem faster than a certain rate.

This lesson belongs to the **Asymptotic Notation** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module teaches how to analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. Evaluation also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on the mathematical definition of \(\Omega\), how to prove a lower bound, and how to interpret lower bounds for an algorithm as well as for the problem itself.

## 1. Lower bounds in algorithm analysis

Let \(n\) be the input size and \(T(n)\) be a non-negative cost function, such as the number of comparisons or the running time in the chosen model. A lower bound states that \(T(n)\) cannot be smaller than a reference function \(g(n)\), up to a constant factor, when \(n\) is sufficiently large.

For example, if an algorithm must inspect every element of an array of \(n\) elements, we can prove that the number of inspections is at least proportional to \(n\). In that case, the lower bound is linear. If an algorithm requires at least a number of comparisons proportional to \(n\log n\), we have an \(n\log n\) lower bound.

Lower bounds answer different questions depending on the function under consideration:

- For a specific algorithm, a lower bound on its time function tells us at least how much work that algorithm takes as a function of the input size.
- For a problem, a lower bound tells us at least how much work every algorithm in a specific model of computation must take in the case under consideration.
- For an operation or data structure, a lower bound can describe unavoidable work, such as having to read at least \(n\) elements if the output depends on all of them.

One must clearly state which cost function, which input case, and which model of computation are being discussed. Otherwise, the statement "the problem has a linear lower bound" may be too vague to evaluate.

## 2. Definition of Ω notation

Given two functions \(f(n)\) and \(g(n)\) that are non-negative from a sufficiently large threshold onward. We say:

\[
f(n)=\Omega(g(n))
\]

if there exist two positive constants \(c\) and \(n_0\) such that:

\[
\boxed{f(n)\geq c\,g(n)\quad\text{for all }n\geq n_0.}
\]

In words: from a sufficiently large input size onward, \(f(n)\) is always at least a positive constant times \(g(n)\).

In this definition:

- \(f(n)\) is the function to describe, usually the number of operations or running time.
- \(g(n)\) is the function used as the lower-bound benchmark.
- \(c>0\) is a constant factor, independent of \(n\).
- \(n_0\) is the threshold from which the inequality must hold.

The important condition is that \(c\) and \(n_0\) must be fixed as \(n\) varies. We cannot choose a different factor \(c\) for each input size to make the inequality hold.

### 2.1. Graphical intuition

If we plot \(f(n)\) and \(c g(n)\) against \(n\), the definition requires the curve \(f(n)\) to lie on or above the curve \(c g(n)\) starting from \(n_0\). Before that threshold, the two curves may intersect or \(f(n)\) may be lower than \(c g(n)\); the definition places no condition on this finite region.

What needs to be checked is the relationship from a threshold onward, not every small input value.

### 2.2. Direct example

Consider:

\[
f(n)=5n+12.
\]

We want to prove \(f(n)=\Omega(n)\). For all \(n\geq1\):

\[
5n+12\geq5n.
\]

Choose \(c=5\) and \(n_0=1\). The inequality in the definition is satisfied, therefore:

\[
5n+12=\Omega(n).
\]

We could also choose a smaller factor, such as \(c=1\), as long as the inequality still holds from a fixed threshold onward. The factor in the definition does not have to be as large as possible.

### 2.3. A lower bound can be weak

For the same function \(f(n)=5n+12\), we also have:

\[
f(n)=\Omega(1).
\]

This is a true but weak statement, because it only says the cost is bounded below by a positive constant. The \(\Omega(n)\) bound provides more information about the growth rate.

The goal when proving a lower bound is usually to find a function \(g(n)\) strong enough to rule out overly optimistic possibilities. A lower bound that is smaller is still mathematically true, but may be less useful when evaluating whether an algorithm can be improved.

## 3. Distinguishing Ω, O, and Θ

The three notations describe three types of asymptotic relationships:

| Notation | Meaning | Inequality from a sufficiently large threshold |
|---|---|---|
| \(O(g(n))\) | Upper bound | \(f(n)\leq c\,g(n)\) |
| \(\Omega(g(n))\) | Lower bound | \(f(n)\geq c\,g(n)\) |
| \(\Theta(g(n))\) | Tight bound | \(c_1g(n)\leq f(n)\leq c_2g(n)\) |

In each case, the coefficients are positive constants and the inequality holds for all sufficiently large \(n\). For \(\Theta\), the two coefficients \(c_1,c_2\) may differ.

For example:

\[
7n^2+3n+8=\Omega(n^2),
\]

and at the same time:

\[
7n^2+3n+8=O(n^2).
\]

Because it has both an upper bound and a lower bound of the same order:

\[
7n^2+3n+8=\Theta(n^2).
\]

A statement \(f(n)=\Omega(g(n))\) does not automatically tell us \(f(n)=\Theta(g(n))\). The function \(n^2\) is \(\Omega(n)\), but not \(\Theta(n)\), because it grows faster than linearly.

Similarly, \(O(g(n))\) is not a lower bound. If \(f(n)=n\), the statement \(f(n)=O(n^2)\) is true but does not tell us whether the function is at least linear; lower-bound information must be proved separately.

## 4. What Ω does not assert

### 4.1. Does not mean equal

Writing \(f(n)=\Omega(g(n))\) does not mean \(f(n)=g(n)\), nor does it mean the two functions have the same growth rate.

For example:

\[
n^3=\Omega(n^2)
\]

because \(n^3\geq n^2\) for \(n\geq1\). But \(n^3\) does not belong to \(\Theta(n^2)\). The lower bound \(n^2\) is true, yet not tight.

### 4.2. Not necessarily the best bound

If \(f(n)=\Theta(n^2)\), then the statements \(f(n)=\Omega(n)\), \(f(n)=\Omega(n\log n)\), and \(f(n)=\Omega(n^2)\) are all true for sufficiently large \(n\). Among them, \(\Omega(n^2)\) is the bound of the same order as the function and the strongest of the three stated bounds.

Therefore, when reporting a lower bound, one must state clearly which bound it is and whether there is a corresponding upper bound to conclude \(\Theta\).

### 4.3. Does not necessarily speak about every individual input

Suppose \(T_{\mathrm{worst}}(n)\) is the worst-case cost of an algorithm over all valid inputs of size \(n\). If:

\[
T_{\mathrm{worst}}(n)=\Omega(n),
\]

then from a sufficiently large threshold, for each size \(n\), there exists at least one input whose cost reaches at least a constant times \(n\). That does not mean every input of size \(n\) forces the algorithm to perform linear work.

For example, linear search can find the target at the first element after only one comparison. But the worst case needs to check the entire array if the target is at the end or does not appear.

If we consider the best-case, average-case, or expected cost function, that function must be defined separately. A lower bound for the worst-case function does not automatically become a lower bound for the best-case function.

### 4.4. Not automatically a lower bound for every algorithm solving the problem

Proving that a specific algorithm has \(\Omega(n)\) time only speaks about that algorithm and the cost function under consideration. To say that the problem requires at least \(\Omega(n)\) time, this must be proved for every algorithm in the specified model of computation.

This distinction is very important when evaluating whether an algorithm is optimal. Knowing only that algorithm A has a lower bound \(\Omega(n)\) does not allow concluding that no faster algorithm B exists.

## 5. Proving Ω using inequalities

The direct method is to find a constant \(c>0\), a threshold \(n_0\), and prove:

\[
f(n)\geq c\,g(n)
\]

for all \(n\geq n_0\).

### 5.1. Polynomial example

Given:

\[
f(n)=3n^2+8n+4.
\]

For \(n\geq1\), the terms \(8n\) and 4 are both non-negative, so:

\[
f(n)=3n^2+8n+4\geq3n^2.
\]

Choose \(c=3\), \(n_0=1\), we obtain:

\[
f(n)=\Omega(n^2).
\]

At the same time, for \(n\geq1\), we have \(8n\leq8n^2\) and \(4\leq4n^2\), therefore:

\[
f(n)\leq15n^2.
\]

The two inequalities show that:

\[
f(n)=\Theta(n^2).
\]

### 5.2. Example with a logarithm

Consider:

\[
f(n)=4n\log_2 n+9n.
\]

For \(n\geq2\), \(\log_2 n\geq1\), so:

\[
f(n)\geq4n\log_2 n.
\]

Choose \(c=4\) and \(n_0=2\), we have:

\[
f(n)=\Omega(n\log n).
\]

We can change \(\log_2 n\) to a logarithm of another fixed base without changing the growth class.

### 5.3. Operation-counting example

Suppose an algorithm executes a loop exactly \(n\) times and each iteration has at least one comparison. The number of comparisons \(C(n)\) satisfies:

\[
C(n)\geq n.
\]

Choose \(c=1\), \(n_0=1\), which implies:

\[
C(n)=\Omega(n).
\]

If each loop iteration performs multiple operations, the lower bound still holds; the additional operations may make the actual bound stronger.

## 6. Proving using ratio limits

For functions that are positive from a sufficiently large threshold, consider:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}.
\]

If the limit is a positive constant or \(+\infty\), then:

\[
f(n)=\Omega(g(n)).
\]

Reason: if the ratio approaches a positive number \(L\), we can choose a constant \(c\) smaller than \(L\), such as \(L/2\), and from a sufficiently large threshold onward the ratio will not be smaller than \(c\). If the ratio approaches infinity, we can choose \(c=1\) after a sufficiently large threshold.

Example:

\[
\lim_{n\to\infty}\frac{n^2+5n}{n\log n}
=\lim_{n\to\infty}\frac{n+5}{\log n}
=+\infty.
\]

Therefore:

\[
n^2+5n=\Omega(n\log n).
\]

Conversely, if the limit equals 0, then \(f(n)=o(g(n))\) and \(f(n)\) cannot be \(\Omega(g(n))\) for functions positive from a sufficiently large threshold.

Example:

\[
\lim_{n\to\infty}\frac{n}{n^2}=0,
\]

so \(n\) is not \(\Omega(n^2)\).

The limit method is convenient when the two functions are complex, but computing a limit is not always necessary. A simple inequality can prove a lower bound faster and more clearly.

## 7. Lower bounds from having to read or output data

Some lower bounds arise directly from the requirements of the problem, without needing to analyze a specific algorithm.

### 7.1. Having to read every element

Consider the problem of finding the maximum value in an unsorted array of \(n\) numbers. In the comparison model, an algorithm must examine enough information to rule out the possibility that an unread element is the maximum.

If the algorithm does not inspect an element \(x\), we can replace the value of \(x\) with a number larger than every already-inspected element without changing any of the previous observations. The algorithm will not notice this change, yet the correct answer may change. Therefore, in the worst case, every element must be inspected.

That yields an \(\Omega(n)\) lower bound on the number of inspections. A single-pass array scan uses \(n-1\) comparisons and has \(\Theta(n)\) time, thus achieving the lower bound in growth order.

### 7.2. Having to output results

If a problem requires outputting \(k\) elements or \(k\) records, just writing each element already requires at least \(\Omega(k)\) operations in a model where writing one element has constant cost.

For example, if it is required to list all pairs of positions satisfying a condition, the number of output pairs can be \(\Theta(n^2)\). In that case, no algorithm can output the entire result in \(o(n^2)\) time in a model that writes one result at a time, because the output itself already has quadratic size.

This is a lower bound due to output size. An algorithm can find ways to generate results efficiently, but cannot avoid the cost of representing the entire output if the specification requires outputting all of it.

## 8. Lower bound for comparison-based sorting

An important result is that every comparison-based sorting algorithm requires \(\Omega(n\log n)\) comparisons in the worst case when the keys are distinct.

### 8.1. Decision tree model

Suppose the algorithm can only learn the order of the elements through comparison outcomes. Each comparison between two keys can have two outcomes: the first key is smaller or larger than the second key, when the keys are distinct.

We model the algorithm with a decision tree:

- Each internal node is a comparison.
- Each branch corresponds to one outcome of the comparison.
- Each leaf represents the sorted result chosen by the algorithm.

With \(n\) distinct elements, there are \(n!\) different input orderings. A correct sorting algorithm must distinguish all those orderings; each ordering must lead to a corresponding leaf so the algorithm determines the exact output ordering.

A binary tree of height \(h\) has at most \(2^h\) leaves. Since the tree needs at least \(n!\) leaves:

\[
2^h\geq n!.
\]

Taking the base-2 logarithm:

\[
h\geq\log_2(n!).
\]

By Stirling's approximation:

\[
\log_2(n!)=\Theta(n\log n).
\]

Therefore the height of the tree, corresponding to the worst-case number of comparisons, must be:

\[
\boxed{\Omega(n\log n).}
\]

### 8.2. Scope of the result

This lower bound applies to the comparison-only sorting model and distinct keys. It does not assert that every sorting algorithm requires \(\Omega(n\log n)\) in every model.

If keys are integers belonging to a suitable and bounded value range, an algorithm can exploit the key representation instead of only comparing pairs. Counting sort or radix sort can achieve different costs, depending on \(n\), the value range, or the number of digits.

Therefore, a lower bound must always be tied to the model of computation and input assumptions. Ignoring the model can cause one to apply a theorem outside its scope.

## 9. Algorithm lower bounds and problem lower bounds

Let us distinguish three statements:

1. **Lower bound of a cost function:** \(T(n)=\Omega(g(n))\). This is a relationship between two functions.
2. **Lower bound of an algorithm:** the algorithm's time function, such as worst-case time, belongs to \(\Omega(g(n))\).
3. **Lower bound of a problem:** every algorithm solving the problem in the chosen model has cost at least \(\Omega(g(n))\) in the case under consideration.

A problem lower bound is stronger than a lower bound of an individual algorithm. To prove a problem lower bound, the argument must apply to any algorithm meeting the specification, not just to one specific implementation.

### 9.1. An algorithm achieving the lower bound

If a problem has a lower bound \(\Omega(g(n))\) and we find an algorithm with an upper bound \(O(g(n))\), that algorithm achieves optimality in growth order in the model and case under consideration:

\[
T(n)=O(g(n))\quad\text{and}\quad T(n)=\Omega(g(n))
\]

so that:

\[
T(n)=\Theta(g(n)).
\]

For example, in the comparison model, merge sort has \(O(n\log n)\) time, while every comparison-based sorting algorithm has an \(\Omega(n\log n)\) lower bound in the worst case. Therefore merge sort is asymptotically optimal in growth order in that model.

This conclusion does not mean merge sort is always the fastest in every practical situation. Constant factors, auxiliary memory, data access patterns, and input characteristics can still influence implementation choices.

### 9.2. When the lower bound is still weak

Suppose we prove that a problem requires \(\Omega(n)\), while the best currently known algorithm takes \(O(n^2)\) time. The gap between the lower bound and the upper bound is still large. It could be that:

- A better algorithm exists that we have not found yet.
- The current lower bound is not strong enough.
- Or the problem is genuinely harder, but a stronger proof is needed to confirm it.

One cannot conclude that an \(O(n^2)\) algorithm is optimal just because an \(\Omega(n)\) lower bound has been established.

## 10. Lower bounds for best-case, worst-case, and average-case

A cost function must specify how inputs of the same size are aggregated. Let \(C(A,I)\) be the cost of algorithm \(A\) on input \(I\) of size \(n\). We can define:

\[
T_{\mathrm{best}}(n)=\min_{|I|=n}C(A,I),
\]

\[
T_{\mathrm{worst}}(n)=\max_{|I|=n}C(A,I).
\]

Average-case time requires a probability distribution \(P_n\) over the inputs:

\[
T_{\mathrm{avg}}(n)=
\mathbb{E}_{I\sim P_n}[C(A,I)].
\]

When writing \(T_{\mathrm{worst}}(n)=\Omega(n)\), we are talking about a lower bound on the worst-case cost. When writing \(T_{\mathrm{best}}(n)=\Omega(n)\), we are saying that even the most favorable input in that scope requires at least linear work. These are two very different assertions.

For linear search:

- The best case is \(\Theta(1)\) if the element is at the first position.
- The worst case is \(\Theta(n)\) if the element is at the end or absent.
- Average-case time depends on the position distribution and the probability that the element does not appear.

One must not take a worst-case lower bound and assign it to every input or to the best case.

## 11. Lower bounds in parallel and I/O models

Lower bounds do not apply only to sequential operation counts.

### 11.1. Parallel model

Let \(W(n)\) be the total work, \(D(n)\) be the critical-path length, and \(p\) be the number of processors. The parallel running time \(T_p(n)\) in an ideal model is bounded below by:

\[
T_p(n)\geq\max\left(\frac{W(n)}{p},D(n)\right).
\]

The \(W(n)/p\) component states that total work cannot be completed faster than an ideal even split; the \(D(n)\) component states that the longest dependency chain cannot be parallelized completely. Increasing the number of processors cannot make the time smaller than the critical path.

In real systems, communication, synchronization, and load imbalance can make the time larger than this ideal bound.

### 11.2. Block I/O model

If the data consists of \(N\) elements stored on external storage and each transfer can read at most \(B\) elements, a full scan of the data requires at least:

\[
\Omega(N/B)
\]

block transfers, assuming all data must be read and each block contains at most \(B\) elements.

This is a lower bound on the number of data transfers, different from a lower bound on the number of CPU operations. An algorithm with few arithmetic operations can still be slow if it requires too many random disk accesses.

### 11.3. Output-driven lower bounds

If \(k\) results must be written and each write handles a fixed amount of data, output time has an \(\Omega(k)\) lower bound. If each result has variable size, one must account for the total output size, such as \(L_{\mathrm{out}}\) bytes, to obtain a lower bound based on the amount of data that must be written.

## 12. Common ways to prove lower bounds

Depending on the problem, one or more methods can be used:

1. **Counting mandatory operations:** show that the algorithm must read, write, compare, or process at least a certain number of elements.
2. **Adversary argument:** assume the algorithm has not inspected a part of the data, then construct two inputs that are indistinguishable from the observations made so far yet have different answers.
3. **Decision tree:** count the number of outcomes or cases the algorithm must distinguish; from the minimum number of leaves, deduce the minimum height.
4. **Output size bound:** every byte, element, or record that must be generated and output creates unavoidable work.
5. **Critical-path bound:** in parallel algorithms, a sequential dependency chain sets a time lower bound.
6. **Block transfer bound:** in the I/O model, a limit on the data per transfer leads to a minimum number of reads/writes.
7. **Inequalities or limits:** directly prove \(f(n)\geq c g(n)\), or use ratio limits to confirm the asymptotic relation.

A good lower-bound proof must state the assumptions and why that work is unavoidable. Merely observing that a current algorithm performs many operations is not enough to conclude that every algorithm must do so.

## 13. Procedure for stating and checking a lower bound

When wanting to prove a lower bound, follow this sequence:

1. **Identify the cost function:** number of comparisons, time, memory, number of block transfers, or parallel time.
2. **Identify the case:** best, worst, average, expected, or a sequence of operations.
3. **State the model of computation:** RAM, comparison, bit, I/O, or parallel; note the assumptions on operations and data.
4. **Choose the benchmark function \(g(n)\):** the function to be proved as a lower bound, such as \(n\), \(n\log n\), or \(N/B\).
5. **Find \(c>0\) and \(n_0\):** if using the direct definition, determine the fixed constants.
6. **Prove the inequality:** show \(f(n)\geq c g(n)\) for all \(n\geq n_0\).
7. **Check the scope:** ensure the argument holds for all inputs or all algorithms to be considered according to the stated claim.
8. **Compare with the upper bound:** if there is an algorithm achieving \(O(g(n))\), combine both bounds to conclude \(\Theta(g(n))\).

If proving via an adversary argument or decision tree, replace the step of finding an inequality with proving the number of cases that must be distinguished or the number of unavoidable operations. Regardless of the method used, the final statement still needs to clarify the object, model, and case.

## 14. Common mistakes when using Ω

- **Using Ω as notation for "exact equality":** \(\Omega(g(n))\) is only a lower bound; \(O(g(n))\) is also needed to conclude \(\Theta(g(n))\).
- **Confusing an algorithm lower bound with a problem lower bound:** one slow algorithm does not prove every algorithm is slow.
- **Omitting the case under consideration:** a worst-case time lower bound does not automatically apply to best-case time.
- **Allowing constants to depend on \(n\):** \(c\) and \(n_0\) in the definition must be fixed.
- **Checking only a few small values:** the definition requires the inequality to hold for all \(n\) from a threshold onward.
- **Forgetting the model of computation:** the \(\Omega(n\log n)\) bound for comparison sorting does not apply directly to every key representation.
- **Giving a bound that is too weak and concluding optimality:** an \(\Omega(n)\) bound is not enough to prove an \(O(n^2)\) algorithm is optimal.
- **Assuming the worst-case bound applies to all inputs:** the worst-case function picks the most expensive input at each size; many cheaper inputs may exist.
- **Ignoring output:** if many results must be listed, the cost of writing them creates its own lower bound.
- **Confusing a limit of 0 with a lower bound:** if \(f(n)/g(n)\to0\), the result indicates \(f\) is asymptotically smaller than \(g\), not that \(f=\Omega(g)\).

## 15. Self-check

**Question 1.** What is the definition of \(f(n)=\Omega(g(n))\)?

**Answer:** There exist constants \(c>0\) and \(n_0\) such that \(f(n)\geq c g(n)\) for all \(n\geq n_0\), assuming the functions are non-negative from a sufficiently large threshold.

**Question 2.** Why does \(n^3=\Omega(n^2)\) not mean \(n^3=\Theta(n^2)\)?

**Answer:** \(\Omega(n^2)\) only gives a lower bound. \(n^3\) grows faster than \(n^2\), so there is no \(O(n^2)\) upper bound.

**Question 3.** For \(f(n)=3n^2+8n+4\), state \(c,n_0\) to prove \(f(n)=\Omega(n^2)\).

**Answer:** Choose \(c=3\), \(n_0=1\). For \(n\geq1\), \(3n^2+8n+4\geq3n^2\).

**Question 4.** If the worst-case time of an algorithm is \(\Omega(n)\), does that mean every input of size \(n\) takes linear time?

**Answer:** No. It states that the worst-case cost at size \(n\) has a linear lower bound; it may be that only some hard inputs reach that level, while other inputs are cheaper.

**Question 5.** Why does comparison-based sorting have an \(\Omega(n\log n)\) lower bound in the worst case for distinct keys?

**Answer:** A decision tree needs at least \(n!\) leaves to distinguish all input orderings. A binary tree of height \(h\) has at most \(2^h\) leaves, so \(h\geq\log_2(n!)=\Omega(n\log n)\).

**Question 6.** If an algorithm has an upper bound \(O(n\log n)\) and the problem has a lower bound \(\Omega(n\log n)\) in the same model and case, what do we conclude?

**Answer:** The algorithm achieves optimality in growth order in that model and case; its time belongs to \(\Theta(n\log n)\).

**Question 7.** If \(k\) elements must be output and each element is written with one constant-cost operation, what is the lower bound for the output part?

**Answer:** \(\Omega(k)\), because each output element must be generated or written at least once.

**Question 8.** When the limit of \(f(n)/g(n)\) equals 0, can we conclude \(f(n)=\Omega(g(n))\)?

**Answer:** No. For positive functions, a limit of 0 shows \(f(n)=o(g(n))\), meaning \(f\) grows slower than \(g\).

## Conclusion

The \(\Omega\) notation describes an asymptotic lower bound: from a sufficiently large size, the cost function is at least a positive constant times the benchmark function. A lower bound can be proved using inequalities, limits, counting mandatory operations, adversary arguments, decision trees, output size, critical paths, or block transfers. When using it, one must distinguish the lower bound of a function, of an algorithm, and of the entire problem; and also clearly state the case and model of computation. If the problem's lower bound matches the upper bound of an algorithm, we have a basis to conclude that the algorithm is optimal in asymptotic order within the proved scope.
