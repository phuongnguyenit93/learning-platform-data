# Triangular loops and bounds dependent on outer indices

When analyzing two nested loops, we often encounter the case where the inner loop's iteration count depends on the current value of the outer loop. For instance, the outer loop runs from 1 to n, while the inner loop runs from 1 to i. On the first outer iteration, the inner loop runs only once; on the next, it runs twice; the count continues to grow. The domain of pairs (i,j) forms a triangular region, which is why this loop pattern is often called a **triangular loop**.

Counting the iterations of a triangular loop requires setting up a summation over the outer index. One cannot always take the maximum inner iteration count and multiply it by the outer iteration count, because doing so can produce an overly loose upper bound. We need to express the exact iteration count for each value i, then evaluate or bound the sum.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze time and memory using asymptotic notation, loops, recurrence relations, probability, and amortized analysis. This lesson belongs to the **Loops** chapter and focuses on triangular loops, lower and upper bounds depending on outer indices, and how to convert iteration domains into sums to determine complexity.

After this lesson, you can:

- Recognize rectangular iteration domains and triangular iteration domains.
- Write the sum of inner loop execution counts in terms of the outer loop index.
- Analyze bounds of the form j ≤ i, j ≤ n-i, j ≤ i², j ≤ n/i, and j ≤ log i.
- Compute exact sums or estimate the asymptotic order of iteration counts.
- Analyze multi-level loops with mutually dependent bounds.
- Avoid common errors when replacing varying bounds with the maximum bound or ignoring loop body cost.

## 1. From rectangular loops to triangular loops

Consider two pseudocode snippets:

**Rectangular loop**

    for i = 1 to n:
        for j = 1 to n:
            work(i, j)

**Triangular loop**

    for i = 1 to n:
        for j = 1 to i:
            work(i, j)

In the rectangular loop, every value of i is paired with n values of j. The total number of calls to work is:

\[
T(n)=\sum_{i=1}^{n}n=n^2
\]

In the triangular loop, the inner iteration count equals i, so:

\[
T(n)=\sum_{i=1}^{n}i
\]

Using the formula for the sum of consecutive integers:

\[
T(n)=\frac{n(n+1)}{2}
\]

Both have complexity \(\Theta(n^2)\), although the exact iteration counts differ. The triangular loop executes roughly half as many iterations as the rectangular loop, yet the factor 1/2 does not change the asymptotic order.

### 1.1. Visualizing the domain of index pairs

For the loop 1 ≤ i ≤ n, 1 ≤ j ≤ i, the executed pairs are:

| i | Values of j |
|---:|---|
| 1 | 1 |
| 2 | 1, 2 |
| 3 | 1, 2, 3 |
| 4 | 1, 2, 3, 4 |
| ... | ... |
| n | 1, 2, ..., n |

Each pair (i,j) can be viewed as a point in the integer plane. The condition j ≤ i selects only the points below or on the diagonal j = i inside the square 1 ≤ i,j ≤ n. Therefore, the number of points grows as a triangular sum.

Another perspective is counting by columns instead of rows. For each j, index i runs from j to n. Thus:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1
=
\sum_{j=1}^{n}\sum_{i=j}^{n}1
\]

Both ways of summing count the exact same set of index pairs and yield the same result.

## 2. General formula for two dependent loops

Consider the structure:

    for i = a to b:
        for j = L(i) to U(i):
            work(i, j)

Suppose the bounds are integers and the step size of both loops is 1. For a given value i, the inner loop iteration count is:

\[
N_i=\max(0,U(i)-L(i)+1)
\]

The max function handles the case where the lower bound is greater than the upper bound, in which case the inner loop runs zero iterations.

If each execution of the loop body has cost \(\Theta(1)\), the total number of body executions is:

\[
T(n)=\sum_{i=a}^{b}N_i
=
\sum_{i=a}^{b}\max(0,U(i)-L(i)+1)
\]

One must also add the cost of checking conditions and updating control variables. For ordinary loops, these control costs usually have the same or lower order than the total number of body executions. If the inner loop is empty for many values of i, the cost of initializing and checking the inner loop must still be counted for each outer iteration.

If the body cost depends on both i and j, let c(i,j) be the number of operations or cost at that index pair. Then:

\[
T(n)=\Theta\left(
(b-a+1)+\sum_{i=a}^{b}\sum_{j=L(i)}^{U(i)}c(i,j)
\right)
\]

This formula assumes loop initialization, checking, and updating have constant cost each time. When data accesses, I/O, or procedure calls with non-constant cost occur, the actual cost must be placed into c(i,j).

### 2.1. Counting procedure

For a nested loop with dependent bounds, proceed in order:

1. Determine the value domain of the outer index.
2. For each outer index value i, determine the lower bound and upper bound of the inner index.
3. Compute the inner loop's iteration count as upper bound minus lower bound plus 1, if the domain is non-empty.
4. Sum the iteration counts over all values of i.
5. If the loop body does not have constant cost, replace the iteration count with the sum of costs over each index pair.
6. Simplify the sum and determine the asymptotic order.

This approach avoids guessing complexity merely by seeing two loops.

## 3. Basic form: inner bound equals outer index

Consider the algorithm:

    for i = 1 to n:
        for j = 1 to i:
            work()

The inner iteration count at outer iteration i is i. Therefore:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\]

For n ≥ 1:

\[
\frac{n^2}{2}
\leq
\frac{n(n+1)}{2}
\leq n^2
\]

Therefore:

\[
T(n)=\Theta(n^2)
\]

This is a proof providing both a lower bound and an upper bound. The exact iteration count is n(n+1)/2, yet in asymptotic analysis we only need to know that it grows quadratically in n.

### 3.1. Lower bound starting from 0

If the inner loop runs from 0 to i:

    for i = 1 to n:
        for j = 0 to i:
            work()

The iteration count at i is i+1. Total:

\[
T(n)=\sum_{i=1}^{n}(i+1)
=\frac{n(n+1)}{2}+n
=\frac{n(n+3)}{2}
\]

We still have:

\[
T(n)=\Theta(n^2)
\]

Changing the lower bound or including both endpoints changes lower-order terms or coefficients, though it does not necessarily change the asymptotic order.

### 3.2. Upper bound equal to a multiple of the outer index

If the inner loop runs from 1 to 3i, the iteration count at outer iteration i is 3i:

\[
T(n)=\sum_{i=1}^{n}3i
=3\frac{n(n+1)}{2}
=\Theta(n^2)
\]

For any constant c > 0, the sum \(\sum_{i=1}^{n}ci\) still has order \(\Theta(n^2)\). Constant factors do not change the asymptotic growth rate.

## 4. Inverted triangle form: inner bound equals n minus outer index

Consider:

    for i = 1 to n:
        for j = i to n:
            work()

For each i, the inner loop runs through i,i+1,...,n, so there are:

\[
N_i=n-i+1
\]

Total iteration count:

\[
T(n)=\sum_{i=1}^{n}(n-i+1)
\]

Substituting k = n-i+1, we have:

\[
T(n)=\sum_{k=1}^{n}k
=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

On the first outer iteration, the inner loop runs n times. On the last iteration, the inner loop runs only once. The iteration counts decrease instead of increasing, yet the total is still a triangular number.

A variant:

    for i = 0 to n - 1:
        for j = 0 to n - i - 1:
            work()

The iteration count at i is n-i, so:

\[
T(n)=\sum_{i=0}^{n-1}(n-i)
=\sum_{k=1}^{n}k
=\Theta(n^2)
\]

### 4.1. Counting the same domain in a different order

Under 1 ≤ j ≤ i ≤ n, we can reverse the order of summation:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1
=
\sum_{j=1}^{n}\sum_{i=j}^{n}1
\]

The left-hand side corresponds to outer loop i, inner loop j. The right-hand side corresponds to fixing j and counting i from j to n.

This explains why the following two pseudocode snippets perform the same number of body calls:

    for i = 1 to n:
        for j = 1 to i:
            work(i, j)

    for j = 1 to n:
        for i = j to n:
            work(i, j)

If work only counts or processes each pair independently, both traversal orders have the same index domain. However, if the loop body has data dependencies or updates state where execution order affects the result, one must not swap loop order without proving equivalence.

## 5. Bounds depending on a power of the outer index

Not every triangular loop has an iteration count growing linearly in i. Consider:

    for i = 1 to n:
        for j = 1 to i * i:
            work()

The inner loop iteration count at iteration i is i². Total:

\[
T(n)=\sum_{i=1}^{n}i^2
\]

Using the sum-of-squares formula:

\[
T(n)=\frac{n(n+1)(2n+1)}{6}
\]

For n ≥ 1, we have:

\[
\frac{n^3}{3}
\leq
\frac{n(n+1)(2n+1)}{6}
\leq n^3
\]

It follows that:

\[
T(n)=\Theta(n^3)
\]

### 5.1. General rule

For a constant p ≥ 0, consider:

    for i = 1 to n:
        for j = 1 to floor(i^p):
            work()

The inner loop iteration count at iteration i is approximately i^p. The sum has the form:

\[
T(n)=\sum_{i=1}^{n}\lfloor i^p\rfloor
\]

For p > 0, the sum has order:

\[
T(n)=\Theta(n^{p+1})
\]

If p = 0, each outer iteration has an inner iteration count of 1 and the sum is \(\Theta(n)\), which also agrees with the expression \(n^{p+1}\).

Intuitive reason: there are n terms, each not exceeding n^p, so the sum is \(O(n^{p+1})\). For a lower bound, consider the second half of the indices, roughly from n/2 to n. There are \(\Theta(n)\) terms and each has order \(\Theta(n^p)\), so the sum is at least \(\Omega(n^{p+1})\).

Therefore, when the inner loop bound grows as i^p, the overall iteration count generally grows as a power whose exponent is one greater than p.

## 6. Logarithmically dependent bounds

Consider:

    for i = 1 to n:
        for j = 1 to floor(log2(i)):
            work()

The inner loop iteration count at iteration i is \(\lfloor\log_2 i\rfloor\). Total:

\[
T(n)=\sum_{i=1}^{n}\lfloor\log_2 i\rfloor
\]

Each term does not exceed \(\log_2 n\), so:

\[
T(n)\leq n\log_2 n
\]

Thus T(n) = O(n log n).

For a lower bound, consider indices i from \(\lceil\sqrt n\rceil\) to n. There are \(\Theta(n)\) indices in this range. For each index:

\[
\log_2 i\geq \log_2\sqrt n
=\frac12\log_2 n
\]

Ignoring rounding effects for sufficiently large sizes, each outer iteration in this range has at least a constant times log n inner iterations. Therefore:

\[
T(n)=\Omega(n\log n)
\]

Combining both sides:

\[
T(n)=\Theta(n\log n)
\]

This example shows that an inner loop with a slowly growing bound can still produce a superlinear total when executed in every iteration of the outer loop.

## 7. Inverse-dependent bounds: the harmonic sum

A noteworthy pattern is:

    for i = 1 to n:
        for j = 1 to floor(n / i):
            work()

The inner loop iteration count at iteration i is \(\lfloor n/i\rfloor\). Total:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor
\]

Using the inequality:

\[
\frac{n}{2i}\leq
\left\lfloor\frac{n}{i}\right\rfloor
\leq\frac{n}{i}
\]

for 1 ≤ i ≤ n. The lower inequality holds because n/i ≥ 1 and \(\lfloor x\rfloor\geq x/2\) for all x ≥ 1.

Summing over i:

\[
\frac n2\sum_{i=1}^{n}\frac1i
\leq T(n)\leq
n\sum_{i=1}^{n}\frac1i
\]

The harmonic sum \(H_n=\sum_{i=1}^{n}1/i\) has order \(\Theta(\log n)\). Therefore:

\[
T(n)=\Theta(n\log n)
\]

This is an important example: the inner iteration count decreases as 1/i, yet the sum of those bounds still produces a logarithmic factor.

### 7.1. Why can't we take the maximum bound times n?

The maximum bound of the inner loop is n, at i=1. Taking n times n outer iterations gives O(n²). This bound is true, yet not tight.

The actual sum is:

\[
n+\frac n2+\frac n3+\cdots+\frac nn
\]

and has order \(\Theta(n\log n)\), smaller than n² in growth rate.

Lesson: multiplying the outer iteration count by the maximum inner iteration count can give a valid upper bound, yet often ignores the changing structure of the bound. To get a tight result, sum the iteration counts for each value of the outer index.

## 8. When the body cost depends on the inner index

Counting iterations is insufficient if each iteration performs a different amount of work.

Consider:

    for i = 1 to n:
        for j = 1 to i:
            work(j)

Suppose work(j) has cost \(\Theta(j)\). The cost of outer iteration i is:

\[
\sum_{j=1}^{i}\Theta(j)=\Theta(i^2)
\]

Overall total:

\[
T(n)=\sum_{i=1}^{n}\Theta(i^2)
=\Theta(n^3)
\]

If we only counted the number of calls to work, we would get \(\Theta(n^2)\), yet that is not the total number of operations inside work.

### 8.1. Cost is the sum of i and j

Suppose each pair (i,j) costs \(\Theta(i+j)\):

    for i = 1 to n:
        for j = 1 to i:
            work_in_proportion_to(i + j)

Total cost:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}(i+j)
\]

Splitting the sum:

\[
T(n)=
\sum_{i=1}^{n}\left(
\sum_{j=1}^{i}i+
\sum_{j=1}^{i}j
\right)
\]

For each i:

\[
\sum_{j=1}^{i}i=i^2
\]

and:

\[
\sum_{j=1}^{i}j=\frac{i(i+1)}2
\]

Hence the sum has order \(\sum_i i^2=\Theta(n^3)\). Thus T(n) = \(\Theta(n^3)\).

### 8.2. General total cost model

If the outer loop runs i = 1,...,n, the inner loop runs j = L(i),...,U(i), and the cost per call is c(i,j), use:

\[
T(n)=
\sum_{i=1}^{n}
\sum_{j=L(i)}^{U(i)}c(i,j)
\]

If there are conditional branches, one can analyze each index region separately or use upper and lower bounds for c(i,j). Then add the parts according to the exact regions in which they execute.

## 9. Three-level loops with mutually dependent bounds

Consider:

    for i = 1 to n:
        for j = 1 to i:
            for k = 1 to j:
                work()

For a fixed i, the j loop runs from 1 to i. For each j, the k loop runs j times. The corresponding count for the outer level is:

\[
\sum_{j=1}^{i}j=\frac{i(i+1)}2
\]

Total number of iterations overall:

\[
T(n)=\sum_{i=1}^{n}\frac{i(i+1)}2
\]

Splitting the sum:

\[
T(n)=\frac12\left(
\sum_{i=1}^{n}i^2+
\sum_{i=1}^{n}i
\right)
\]

Using the sum of squares and sum of consecutive integers formulas:

\[
T(n)=\frac{n(n+1)(n+2)}6
\]

Therefore:

\[
T(n)=\Theta(n^3)
\]

### 9.1. Perspective via triples of indices

The loop executes the triples:

\[
1\leq k\leq j\leq i\leq n
\]

This is a three-dimensional region containing \(n(n+1)(n+2)/6\) integer points. Counting via nested sums and counting triples yield the same result.

For multi-level loops, the bounds of each index may depend on one or more outer indices. Dependency relationships must be preserved when setting up summations. One cannot automatically replace every bound with n, because doing so can turn a triangular or monotonic region into a larger box and make the bound loose.

## 10. Swapping summation order to simplify

A nested sum can be evaluated in several orders as long as we still count the exact same set of points and the sum is finite. Over a finite domain, reversing the order of summation is algebraically valid.

Example:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}1
\]

Reversing the order:

\[
T(n)=\sum_{j=1}^{n}\sum_{i=j}^{n}1
\]

Evaluating by j, the number of i values is n-j+1, so:

\[
T(n)=\sum_{j=1}^{n}(n-j+1)
=\frac{n(n+1)}2
\]

Sometimes one summation order simplifies the terms or reveals a familiar sum. For complex domains, one can sketch the index domain or describe it with inequalities before reversing the order.

**Program note:** reversing the order of summation in analysis does not automatically mean it is valid to swap the execution order of two loops in code. If iterations have data dependencies, shared updates, or side effects, swapping execution order can change the result. We are only changing how we count the same set of operations.

## 11. Quick upper bounds and when they are too loose

A simple estimate is multiplying the outer iteration count by the maximum inner iteration count. If the outer loop runs n times and the inner loop runs at most n times, the total does not exceed n². This is a valid upper bound for many triangular loops.

However, this bound is not always tight:

| Inner loop bound | Exact or equivalent sum | Tight bound |
|---|---|---|
| j = 1,...,i | \(\sum i\) | \(\Theta(n^2)\) |
| j = 1,...,i² | \(\sum i^2\) | \(\Theta(n^3)\) |
| j = 1,...,\(\lfloor n/i\rfloor\) | n times harmonic sum in order | \(\Theta(n\log n)\) |
| j = 1,...,\(\lfloor\log i\rfloor\) | sum of log i in order | \(\Theta(n\log n)\) |

If one merely uses the maximum bound n for the inner loop in all four cases, one might conclude O(n²) for all four. That result is wrong for the i² case, because the actual sum is of order n³; and too loose for the two cases whose sums are n log n.

Thus, a maximum bound is useful for a quick estimate or an initial safe bound. To determine the exact asymptotic order, the dependence on the outer index must be kept.

## 12. Boundary cases and implementation details

When translating code into sums, check how the programming language handles loop bounds.

### 12.1. Inclusive and exclusive bounds

In pseudocode for j = 1 to i, both 1 and i are executed, so the iteration count is i.

In half-open syntax such as for j in range(0, i), the values are 0 to i-1, so the iteration count is also i.

However, for j in range(1, i) runs only i-1 iterations. When analyzing, read the language's exact bound convention.

### 12.2. Inner loop can be empty

Consider:

    for i = 1 to n:
        for j = i + 1 to n:
            work()

For i=n, the inner loop does not run. The iteration count at i is n-i, not n-i+1. Total:

\[
T(n)=\sum_{i=1}^{n}(n-i)
=\frac{n(n-1)}2
=\Theta(n^2)
\]

At size n=1, the sum equals 0. That does not contradict the asymptotic conclusion, which describes behavior when n is sufficiently large.

### 12.3. Step size other than 1

If the inner loop runs:

    for j = 1 to i step 2:
        work()

then the iteration count is \(\lceil i/2\rceil\), which has order \(\Theta(i)\). Summing over i=1,...,n is still \(\Theta(n^2)\).

If the step size is a positive constant s, the iteration count is approximately (U(i)-L(i))/s. Because s is constant, it does not change the asymptotic order.

If the step size depends on i or data state, the actual iteration count must be re-analyzed.

### 12.4. Data-dependent bounds

A loop may run up to a value computed from the data, such as the number of elements satisfying a condition. Then the bound may depend on both i and the input. To obtain a worst-case bound for size n, we need to find an input configuration maximizing the total iteration count.

If analyzing the average or expected case, a probabilistic model is needed for that data bound. An average bound should not be used as a worst-case guarantee.

## 13. Procedure for analyzing triangular loops

When encountering a nested loop with varying bounds, record the following information:

1. **Domain of the outer index:** identify start value, end value, and step size.
2. **Inner loop bounds:** write down the lower bound L(i) and upper bound U(i) explicitly.
3. **Iterations at each outer iteration:** compute U(i)-L(i)+1, handling the empty-domain case.
4. **Body cost:** determine whether each iteration has constant cost or depends on the indices.
5. **Global sum:** set up the sum over i, or multi-level sums if there are more loops.
6. **Choose tools:** use integer sums, sums of squares, geometric sums, harmonic numbers, or suitable inequalities.
7. **Prove bounds:** if Θ is required, provide both upper and lower bounds.
8. **Check control and boundary costs:** include condition checks, initializations, step updates, and cases where the inner loop is empty.

When presenting results, indicate whether the sum counts body executions or the total cost of the entire program. The two quantities coincide only when each body execution has constant cost.

## 14. Self-check exercises

### Exercise 1: Basic triangular loop

Consider:

    for i = 1 to n:
        for j = 1 to i:
            work()

Set up the iteration sum and determine the complexity.

**Reference answer:**

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2)
\]

### Exercise 2: Inverted triangle

Consider:

    for i = 1 to n:
        for j = i to n:
            work()

Compute the exact iteration count.

**Reference answer:**

\[
T(n)=\sum_{i=1}^{n}(n-i+1)
=\frac{n(n+1)}2
\]

Therefore T(n) = \(\Theta(n^2)\).

### Exercise 3: Quadratic bound

Consider:

    for i = 1 to n:
        for j = 1 to i * i:
            work()

Determine the asymptotic order.

**Reference answer:**

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6
=\Theta(n^3)
\]

### Exercise 4: Inverse bound

Consider:

    for i = 1 to n:
        for j = 1 to floor(n / i):
            work()

Determine the asymptotic order and state the familiar sum that appears.

**Reference answer:**

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(nH_n)
=\Theta(n\log n)
\]

where H_n is the harmonic number.

### Exercise 5: Logarithmic bound

Consider:

    for i = 1 to n:
        for j = 1 to floor(log2(i)):
            work()

Prove that the total iteration count is \(\Theta(n\log n)\).

**Reference answer:** An upper bound is n log₂ n. For a lower bound, consider at least half of the values of i in the range from the square root of n to n; each value has log₂ i ≥ (1/2)log₂ n. Hence the sum is \(\Omega(n\log n)\). Combining both sides gives \(\Theta(n\log n)\).

### Exercise 6: Three dependent loops

Consider:

    for i = 1 to n:
        for j = 1 to i:
            for k = 1 to j:
                work()

Write the sum and determine the asymptotic order.

**Reference answer:**

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}j
=\sum_{i=1}^{n}\frac{i(i+1)}2
=\frac{n(n+1)(n+2)}6
=\Theta(n^3)
\]

### Exercise 7: Body cost depending on j

The outer loop runs i=1,...,n, and the inner loop runs j=1,...,i. Each body call costs \(\Theta(j)\). Determine the total cost.

**Reference answer:**

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}\Theta(j)
=\sum_{i=1}^{n}\Theta(i^2)
=\Theta(n^3)
\]

One cannot simply count the number of body calls as \(\Theta(n^2)\), because the cost per call is non-constant.

### Exercise 8: Spotting a loose bound

Someone analyzes a loop with inner bound j ≤ n/i, and concludes O(n²) because each inner loop runs at most n times and the outer loop runs n times. Is this bound wrong? How can it be tightened?

**Reference answer:** The O(n²) bound is not wrong, yet it is too loose. Set up the sum for each i:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
\]

Comparing with nH_n yields the tight result \(\Theta(n\log n)\).

## 15. Takeaways

Triangular loops occur when the inner loop's iteration count depends on the outer loop index. With a constant-cost body, the total iteration count is the sum of the number of values taken by the inner index across each outer iteration. For instance, bound j ≤ i produces the sum \(\sum i=\Theta(n^2)\), bound j ≤ i² produces \(\sum i^2=\Theta(n^3)\), while bound j ≤ n/i produces the harmonic sum \(\Theta(n\log n)\).

Construct the sum from the exact lower bound, upper bound, and step size of the loop. If the body cost depends on the index, include that cost in the sum instead of counting only the number of calls. Multiplying the maximum bound by the outer iteration count can provide a safe upper bound yet is often not tight; retaining the dependence on the outer index accurately determines the algorithm's growth rate.
