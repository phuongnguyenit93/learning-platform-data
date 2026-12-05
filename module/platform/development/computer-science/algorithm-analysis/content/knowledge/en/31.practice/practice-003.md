# Counting dependent loops and verifying with small examples

To analyze the running time of an algorithm with loops, one must first determine precisely how many times each loop executes. For nested loops, the iteration count of the inner loop can depend on the value of the outer loop's variable. In that case, one cannot always take the iteration counts of individual loops and multiply them together. The right approach is to describe the execution condition, write the total iteration count, and simplify the sum in terms of input size.

Small examples help verify counting: we can list index values, count how many times the loop body runs, and compare with the formula. Yet a few examples do not prove a formula holds for all inputs. Complete analysis requires combining loop modeling, finite sums, asymptotic bounds, and reasoning about stopping conditions.

This lesson belongs to the **Capstone Practice** chapter of module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module analyzes correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. Loop counting is a foundational step for turning code structure into a verifiable cost model.

## 1. Counting loop body executions

When analyzing a loop, distinguish:

- Number of condition checks.
- Number of loop body executions.
- Number of control-variable updates.
- Number of function calls or operations performed inside the body.

Example:

~~~text
for i = 0 to n - 1:
    work()
~~~

If 'i' takes values from 0 through 'n - 1' sequentially, the loop body runs exactly 'n' times. The termination condition may be checked one additional time depending on the language's loop semantics.

In Big-O analysis, a difference of one check usually does not change the growth order. However, when exact operation counts are needed, specify whether the final check is counted.

One way to avoid confusion is to make a table:

| Component | Count |
|---|---:|
| Valid index values | \(n\) |
| Loop body executions | \(n\) |
| Index updates after each run | Usually \(n\) |
| Condition checks | Usually \(n+1\) |

Exact numbers depend on loop syntax and semantics, but the analysis must be consistent.

## 2. Loops with a fixed upper bound

Consider:

~~~text
for i = 1 to n:
    work()
~~~

If \(n\ge1\), the loop body runs for:

\[
1,2,\ldots,n
\]

so there are exactly \(n\) executions.

If the loop body has constant cost \(c\), the total cost is:

\[
T(n)=cn+d,
\]

where \(d\) is initialization and fixed overhead.

Therefore:

\[
T(n)\in\Theta(n).
\]

If \(n=0\), the loop body does not run. When writing a formula for all \(n\), state the domain \(n\ge0\) or handle the empty case separately.

## 3. Nested loops with independent bounds

Consider two loops:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        work()
~~~

The inner loop runs \(m\) times for each value of 'i'. The outer loop has \(n\) values. Total executions of 'work()' is:

\[
T(n,m)=\sum_{i=0}^{n-1}m=nm.
\]

If \(m=n\), we have:

\[
T(n)=n^2\in\Theta(n^2).
\]

If \(m\) is a constant independent of the input, the sum is \(\Theta(n)\). If \(m\) and \(n\) are two independent parameters, keep the result \(\Theta(nm)\) instead of assuming they are equal.

This is a case where the iteration counts of two loops can be multiplied because the inner loop's run count does not depend on the specific value of 'i'.

## 4. Inner loop depending on the outer variable

Consider:

~~~text
for i = 1 to n:
    for j = 1 to i:
        work()
~~~

The inner loop does not run \(n\) times in every iteration. When \(i=1\), it runs once; when \(i=2\), twice; and so on.

Total number of loop body executions is:

\[
T(n)=\sum_{i=1}^{n}i.
\]

Using the arithmetic series sum formula:

\[
T(n)=\frac{n(n+1)}{2}
=\frac12n^2+\frac12n.
\]

Hence:

\[
\boxed{T(n)\in\Theta(n^2).}
\]

Do not conclude \(\Theta(n^2)\) merely because there are two loops. The right conclusion comes from summing the loop body execution counts.

## 5. Illustration with index pairs

For \(n=4\), the code in the previous section generates the pairs:

| \(i\) | Values of \(j\) | Count |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | 1, 2 | 2 |
| 3 | 1, 2, 3 | 3 |
| 4 | 1, 2, 3, 4 | 4 |

Total number of pairs is:

\[
1+2+3+4=10.
\]

Each pair corresponds to one loop body execution. This small example verifies the formula \(n(n+1)/2\) at \(n=4\), though the summation formula is still required to prove it for all \(n\).

## 6. Inner loop running from \(i+1\) to \(n\)

Consider:

~~~text
for i = 0 to n - 1:
    for j = i + 1 to n - 1:
        work()
~~~

For each \(i\), the number of \(j\) values is \(n-i-1\). Total runs:

\[
T(n)=\sum_{i=0}^{n-1}(n-i-1).
\]

Setting \(r=n-i-1\), we get:

\[
T(n)=\sum_{r=0}^{n-1}r
=\frac{n(n-1)}2.
\]

Therefore:

\[
T(n)\in\Theta(n^2).
\]

This is also the number of index pairs \(0\le i<j<n\), which commonly appears when iterating over all pairs of distinct elements in an array.

## 7. Decreasing inner loop

Consider:

~~~text
for i = 1 to n:
    for j = i downto 1:
        work()
~~~

For each \(i\), variable \(j\) takes \(i,i-1,\ldots,1\), totaling \(i\) values. Total executions:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2).
\]

Whether a variable increases or decreases does not determine complexity. What matters is the number of values the variable traverses.

## 8. Loops with other linearly dependent bounds

Consider:

~~~text
for i = 1 to n:
    for j = 1 to 2 * i:
        work()
~~~

For each \(i\), the inner loop runs \(2i\) times. Total:

\[
T(n)=\sum_{i=1}^{n}2i
=2\cdot\frac{n(n+1)}2
=n(n+1).
\]

Hence:

\[
T(n)\in\Theta(n^2).
\]

The factor 2 changes the exact sum but does not change the asymptotic order.

In general, if the inner loop runs \(ai+b\) times with coefficients chosen so the count is nonnegative, we have:

\[
T(n)=\sum_{i=1}^{n}(ai+b)
=a\frac{n(n+1)}2+bn
=\Theta(n^2)
\]

when \(a>0\). If \(a=0\) and \(b>0\), the sum is only \(\Theta(n)\).

## 9. Inner loop bounded by the square of the outer variable

Consider:

~~~text
for i = 1 to n:
    for j = 1 to i * i:
        work()
~~~

The inner loop runs \(i^2\) times on iteration \(i\). Total:

\[
T(n)=\sum_{i=1}^{n}i^2.
\]

Using the formula:

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6.
\]

Expanding shows the highest-order term is \(n^3/3\). Therefore:

\[
\boxed{T(n)\in\Theta(n^3).}
\]

The nesting depth is still two, yet the inner loop bound grows as \(i^2\), making the sum cubic.

## 10. Exponentially dependent loop

Consider:

~~~text
i = 1
while i <= n:
    work()
    i = 2 * i
~~~

The values of \(i\) are:

\[
1,2,4,8,\ldots,2^k.
\]

The loop terminates when:

\[
2^k>n.
\]

This implies the iteration count \(k+1\) is approximately \(\log_2 n+1\). Hence:

\[
T(n)\in\Theta(\log n).
\]

If the variable is multiplied by a constant \(c>1\), the iteration count remains \(\Theta(\log n)\), since:

\[
c^k>n
\iff
k>\log_c n.
\]

## 11. Loop dividing the variable by two

Consider:

~~~text
i = n
while i > 1:
    work()
    i = floor(i / 2)
~~~

Each iteration, the variable's value decreases by roughly half. After \(k\) iterations:

\[
i_k\approx\frac{n}{2^k}.
\]

The loop stops when:

\[
\frac{n}{2^k}\le1,
\]

that is, \(k\ge\log_2 n\). The iteration count is:

\[
T(n)\in\Theta(\log n).
\]

Flooring may alter the exact step count for a few small values, but does not change the order of growth.

## 12. Two nested loops whose total is \(n\log n\)

Consider:

~~~text
for i = 1 to n:
    j = 1
    while j <= n:
        work()
        j = 2 * j
~~~

The inner loop runs \(\Theta(\log n)\) times for each \(i\). The outer loop runs \(n\) times. Total:

\[
T(n)=\sum_{i=1}^{n}\Theta(\log n)
=\Theta(n\log n).
\]

This example shows that one cannot deduce order \(n^2\) solely from the number of nested loops.

## 13. Inner loop depending logarithmically on outer variable

Consider:

~~~text
for i = 1 to n:
    j = 1
    while j <= i:
        work()
        j = 2 * j
~~~

For each \(i\), the inner loop runs \(\lfloor\log_2 i\rfloor+1\) times. Total:

\[
T(n)=\sum_{i=1}^{n}
(\lfloor\log_2 i\rfloor+1).
\]

Each term does not exceed \(\log_2 n+1\), so:

\[
T(n)=O(n\log n).
\]

On the other hand, for at least half the values of \(i\) from 1 to \(n\), we have \(\log_2 i=\Theta(\log n)\). Therefore:

\[
T(n)=\Omega(n\log n).
\]

Combining:

\[
\boxed{T(n)\in\Theta(n\log n).}
\]

## 14. Loop depending on the sum of two variables

Consider:

~~~text
for i = 1 to n:
    for j = 1 to n - i:
        work()
~~~

For each \(i\), the inner loop runs \(n-i\) times. Total:

\[
T(n)=\sum_{i=1}^{n}(n-i)
=\sum_{r=0}^{n-1}r
=\frac{n(n-1)}2.
\]

Hence \(T(n)\in\Theta(n^2)\).

A common mistake is writing \(n\cdot n\) without checking the actual bound of the inner loop. In this example, multiplying \(n^2\) gives the right asymptotic order yet the wrong exact execution count. When proving or comparing coefficients, summation must be used.

## 15. Loop with varying step increment

Consider:

~~~text
for i = 1 to n:
    for j = 1 to n step i:
        work()
~~~

For a fixed value \(i\), \(j\) takes the values:

\[
1,\ 1+i,\ 1+2i,\ldots
\]

The iteration count is roughly \(n/i\), specifically:

\[
\left\lfloor\frac{n-1}{i}\right\rfloor+1.
\]

Total:

\[
T(n)=\sum_{i=1}^{n}
\left(\left\lfloor\frac{n-1}{i}\right\rfloor+1\right).
\]

Dropping rounding to inspect the order:

\[
T(n)=\Theta\left(
n\sum_{i=1}^{n}\frac1i+n
\right).
\]

Harmonic sum:

\[
H_n=\sum_{i=1}^{n}\frac1i
=\Theta(\log n).
\]

Therefore:

\[
\boxed{T(n)\in\Theta(n\log n).}
\]

This is an important example: the inner loop count depends inversely on \(i\), so the sum yields harmonic numbers rather than an arithmetic series.

## 16. Using the harmonic sum

The harmonic sum:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
\]

satisfies:

\[
\ln(n+1)\le H_n\le1+\ln n.
\]

Thus:

\[
H_n\in\Theta(\log n).
\]

This sum appears in:

- Loops with step increments proportional to the outer variable.
- Analysis of certain selection algorithms.
- Expected-value analysis of certain randomized processes.
- Algorithms decomposing data unevenly.

When encountering a sum of the form \(\sum 1/i\), think of \(\Theta(\log n)\), while still verifying summation bounds and coefficients.

## 17. Loops with data-dependent conditions

Consider:

~~~text
i = 0
while i < n and A[i] != target:
    i = i + 1
~~~

The iteration count depends on the position of 'target':

- If 'target' is at the start of the array, the loop stops very early.
- If at the end of the array, the loop runs nearly to completion.
- If 'target' is absent, the loop may traverse the entire array.

For an array of \(n\) elements:

- Best-case: \(\Theta(1)\).
- Worst-case: \(\Theta(n)\).

For average-case analysis, a probability model for the position or existence of 'target' is required. One cannot call a case average-case without stating a distribution.

## 18. Loops with break

Consider:

~~~text
for i = 0 to n - 1:
    if condition(i):
        break
    work()
~~~

The run count depends on the first position where 'condition(i)' holds. If the condition holds immediately at \(i=0\), the body 'work()' may not run at all. If it holds only near the end or never holds, the loop can run \(\Theta(n)\) times.

When analyzing, separate:

1. Cost of evaluating the condition.
2. Cost of the loop body before exiting.
3. Distribution of the stopping position if average-case is needed.

A loop with upper bound \(n\) still has \(O(n)\) worst-case, even though actual counts can be much lower.

## 19. Loops with multiple stopping conditions

Consider:

~~~text
while i < n and j > 0:
    ...
~~~

The loop stops when at least one of the two conditions no longer holds. The iteration count depends on which variable hits its threshold first.

If each iteration:

- Increases \(i\) by at least 1.
- Decreases \(j\) by at least 1.
- Initially \(0\le i<n\) and \(0<j\le n\).

then the iteration count does not exceed \(\min(n-i_0,j_0)\) if both updates happen on every step. Yet if one variable is not updated on all branches, each control path must be analyzed separately.

To prove termination, one must demonstrate a bounded progress quantity or another condition guaranteeing no infinite loop.

## 20. Loop depending on the output of the previous loop

Consider:

~~~text
i = 1
while i <= n:
    for j = 1 to i:
        work()
    i = 2 * i
~~~

The values of \(i\) are \(1,2,4,\ldots,2^k\), so the total number of inner body executions is:

\[
T(n)=1+2+4+\cdots+2^k,
\]

with \(2^k\le n<2^{k+1}\).

Geometric series sum:

\[
T(n)=2^{k+1}-1.
\]

Since \(2^k\le n<2^{k+1}\), we have:

\[
n\le T(n)+1\le2n.
\]

Hence:

\[
\boxed{T(n)\in\Theta(n).}
\]

The outer loop runs \(\Theta(\log n)\) times, yet the total inner work is \(\Theta(n)\), neither \(\Theta(\log n)\) nor \(\Theta(n\log n)\).

## 21. Loop with arithmetic increment but dependent body cost

Consider:

~~~text
for i = 1 to n:
    process(i)
~~~

If 'process(i)' has cost \(c(i)\), total cost is:

\[
T(n)=\sum_{i=1}^{n}c(i).
\]

Examples:

- If \(c(i)=\Theta(1)\), total is \(\Theta(n)\).
- If \(c(i)=\Theta(i)\), total is \(\Theta(n^2)\).
- If \(c(i)=\Theta(\log i)\), total is \(\Theta(n\log n)\).
- If \(c(i)=\Theta(i^2)\), total is \(\Theta(n^3)\).

Do not treat a function call as constant cost without analyzing its body or knowing its cost contract.

## 22. Analyzing loops that call another algorithm

Consider:

~~~text
for i = 1 to n:
    binary_search(A, key[i])
~~~

If 'binary_search' runs on a sorted array of \(n\) elements and each call costs \(\Theta(\log n)\), total:

\[
T(n)=n\cdot\Theta(\log n)
=\Theta(n\log n).
\]

If each search has a different size \(m_i\), write:

\[
T=\sum_i\Theta(\log m_i).
\]

Nested analysis must include the cost of called functions, not just loops appearing directly in the code snippet.

## 23. Three dependent loops

Consider:

~~~text
for i = 1 to n:
    for j = 1 to i:
        for k = 1 to j:
            work()
~~~

Total execution count:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}j.
\]

Inner sum:

\[
\sum_{j=1}^{i}j=\frac{i(i+1)}2.
\]

Thus:

\[
T(n)=\frac12\sum_{i=1}^{n}(i^2+i).
\]

Using:

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6,
\]

and:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2,
\]

we get:

\[
T(n)=\Theta(n^3).
\]

Three loops do not produce cubic order merely from having three levels; the result arises from twice accumulating dependent bounds.

## 24. Nested loops over triangular or geometric domains

Many loops traverse an index domain rather than a full rectangle.

Triangular domain example:

\[
1\le j\le i\le n.
\]

Number of pairs is:

\[
\binom{n+1}{2}=\frac{n(n+1)}2.
\]

Three-dimensional domain:

\[
1\le k\le j\le i\le n
\]

has number of triples:

\[
\binom{n+2}{3}
=\frac{n(n+1)(n+2)}6.
\]

Combinatorial formulas count index tuples directly. They frequently arise in algorithms processing all pairs, triples, or prefixes of a sequence.

## 25. From pseudocode to summations

A reliable workflow for counting loops:

1. Identify each loop's control variable.
2. Write the variable's value domain from start condition, continuation condition, and update step.
3. For each outer iteration, compute how many times the inner loop runs.
4. Write nested sums for the execution count of the innermost body.
5. If the body has non-constant cost, replace 1 with the corresponding cost.
6. Simplify the sum using summation formulas or bound comparisons.
7. Check edge cases like \(n=0\), \(n=1\), final index, and update step.
8. Distinguish exact counts from asymptotic bounds.

If break, continue, return, or exceptions are present, separate execution paths or specify worst-case, best-case, and average distribution.

## 26. Exact counting and asymptotic analysis

Exact counting helps verify algorithms, while asymptotic analysis usually needs only growth order.

Example:

\[
T(n)=\frac{n(n-1)}2
=\frac12n^2-\frac12n.
\]

When \(n\) is large, the quadratic term dominates:

\[
T(n)\in\Theta(n^2).
\]

The factor \(1/2\) and the linear term do not alter the \(\Theta(n^2)\) class.

However, for small inputs or implementation comparisons, coefficients and lower-order terms can significantly impact actual running time. Thus do not omit them in performance reports simply because Big-O ignores constants.

## 27. Upper bounds by bounding each iteration

When exact summation is difficult, one can bound the inner loop's iteration count.

Example:

~~~text
for i = 1 to n:
    for j = 1 to 3 * i + 2:
        work()
~~~

On each iteration \(i\le n\), the inner loop runs at most \(3n+2\) times. The outer loop runs \(n\) times. Thus:

\[
T(n)\le n(3n+2)=O(n^2).
\]

To prove the lower bound \(\Omega(n^2)\), we can use \(i\ge n/2\) for at least half the iterations. In those iterations, the inner loop runs at least \(3n/2\) times (ignoring rounding differences), giving \(\Omega(n^2)\) runs.

Combining:

\[
T(n)\in\Theta(n^2).
\]

This argument is useful when exact sums are complex yet upper and lower bounds of the same order can be found.

## 28. Using invariants or progress quantities to check while loops

Counting iterations makes sense only if the loop terminates. For while loops, one must prove the stopping condition is reachable.

One approach is finding a **loop variant**: a nonnegative integer quantity \(V\) such that:

- \(V\ge0\) at the start of every iteration.
- Each iteration decreases \(V\) by at least one unit or by a known law.
- When \(V\) reaches a threshold, the loop terminates.

Example:

~~~text
while i > 0:
    i = i - 1
~~~

Choose \(V=i\). Each iteration decreases it by 1, so the loop runs exactly \(i_0\) times if initially \(i_0\) is a nonnegative integer.

If a variable can increase, oscillate, or go un-updated on some branch, analyze it separately. One cannot infer loop termination merely by seeing a variable appear in the condition.

## 29. Loop invariants and correctness

A loop variant proves termination; a loop invariant helps prove correctness of the result.

An invariant is typically proved in three steps:

1. **Initialization:** the invariant holds before the first iteration.
2. **Maintenance:** if it holds before an iteration and the loop continues, it still holds after that iteration.
3. **Termination:** the invariant together with the stopping condition implies the desired result.

Linear search example:

~~~text
i = 0
while i < n and A[i] != x:
    i = i + 1
~~~

A suitable invariant is: all positions smaller than \(i\) have been checked and do not contain \(x\). When the loop stops:

- If \(x\) is found, position \(i\) is a matching position.
- If \(i=n\), no element equals \(x\).

Proving correctness and counting time are related yet distinct tasks. Invariants tell what the algorithm accomplishes; counting tells how many steps it takes.

## 30. Verification with small examples: purpose and limits

Small examples help:

- Spot loop bounds off by one.
- Check variable update order.
- Observe the traversed index values.
- Test summation formulas on a few values.
- Detect loops that fail to run or run extra times.
- Check break and continue branches.

Yet small examples do not prove a formula holds for all \(n\). A formula can match at \(n=1,2,3\) and fail starting at \(n=4\).

Use examples as a cross-check for reasoning, not as a substitute for reasoning.

## 31. Small example for a triangular loop

Consider:

~~~text
count = 0
for i = 1 to n:
    for j = 1 to i:
        count = count + 1
~~~

For \(n=1\), result is 1.

For \(n=2\), result is \(1+2=3\).

For \(n=3\), result is \(1+2+3=6\).

For \(n=4\), result is \(1+2+3+4=10\).

These results match:

\[
count=\frac{n(n+1)}2.
\]

Automated checks can be added for small values, yet the formula must still be derived from the sum:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2.
\]

## 32. Checking edge cases

When testing a loop, test at least:

- \(n=0\): no elements or empty domain.
- \(n=1\): only one valid value.
- \(n=2\): checks step increment and final bound.
- A small odd \(n\) and a small even \(n\).
- Sizes right before and after a division or multiplication threshold.

Example loop:

~~~text
for i = 0 to n - 1:
    ...
~~~

does not run for \(n=0\). Yet the loop:

~~~text
i = 1
while i <= n:
    ...
    i = 2 * i
~~~

has differing iteration counts around powers of 2. Testing \(n=7,8,9\) helps check the <= condition and stopping threshold.

## 33. Counting with an operation counter

In practice, a counter can be added to verify how many times an operation runs:

~~~text
count = 0
for i = 1 to n:
    for j = 1 to i:
        count = count + 1
~~~

The result count should match \(n(n+1)/2\).

Counters are useful because they measure logical operation counts without relying heavily on hardware speed. However:

- The counter itself can add overhead.
- Not all operations have the same machine cost.
- Compilers may optimize code differently when instrumentation is added.
- Counting one operation type does not capture full cost if cache misses, I/O, or allocations occur.

Therefore, use counters to verify the operation model, and use separate benchmarks to measure real running time.

## 34. Automated verification across many small sizes

A practical technique is writing two versions:

- A direct version simulating the loops and counting executions.
- A version computing the closed-form or summation formula.

Then compare across many small values:

~~~text
for n = 0 to N:
    measured = count_by_simulation(n)
    predicted = n * (n + 1) / 2
    assert measured == predicted
~~~

This cross-checks simulation against formula. It can expose implementation or reasoning bugs, though it only tests finitely many values \(0,\ldots,N\).

If the formula uses integers, watch for overflow when \(n\) grows. In languages with fixed-width integers, \(n(n+1)\) can overflow before dividing by 2. One can divide an even factor before multiplying or use a sufficiently wide numeric type.

## 35. Checking step increments and rounding

With the loop:

~~~text
i = 1
while i <= n:
    work()
    i = floor(3 * i / 2)
~~~

One cannot simply say “multiplying by 1.5 each time gives logarithmic” while ignoring rounding. Check:

- Can small values fail to increase?
- Does any value cause \(i\) to repeat?
- From what threshold does \(i\) grow by at least a ratio strictly greater than 1?
- Is the stopping condition guaranteed to be reached?

If floor(3*i/2) equals \(i\) at some small value, the loop can get stuck. For example, \(i=1\) gives floor(1.5)=1, so the loop makes no progress if started from 1.

Fixing initialization or the update step can make the algorithm terminate, but the actual code must be analyzed as written. This is why small examples are so helpful: they can catch a non-terminating loop missed by careless “multiply by 1.5” analysis.

## 36. Care with integer division

Consider:

~~~text
i = n
while i > 0:
    work()
    i = floor(i / 2)
~~~

For \(n>0\), integer division still reduces \(i\) and eventually reaches 0. The iteration count is:

\[
\lfloor\log_2 n\rfloor+1.
\]

However, if the update is replaced by:

~~~text
i = floor(i / 3)
~~~

then the iteration count is \(\lfloor\log_3 n\rfloor+1\).

If floating-point division or ceiling rounding is used, step counts can differ at boundary cases. Always analyze according to the exact numeric-type semantics of the language used.

## 37. Best-case, worst-case, and average-case

For data-dependent loops, iteration counts can vary across inputs of the same size.

Array linear search example:

- Best-case: element at first position.
- Worst-case: element at last position or absent.
- Average-case: depends on position distribution and existence probability.

If the element definitely exists and each position has equal probability \(1/n\), the expected comparison count is:

\[
\mathbb E[C]
=\frac1n\sum_{i=1}^{n}i
=\frac{n+1}{2}
=\Theta(n).
\]

If the element is absent with significant probability, the full-scan case must be weighted according to the distribution.

Average-case is not an arbitrary midpoint between best and worst. It is defined relative to a specific input distribution or randomized model.

## 38. Counting iterations in branching algorithms

Consider:

~~~text
for i = 1 to n:
    if A[i] < pivot:
        left_work()
    else:
        right_work()
~~~

The outer loop runs \(n\) times. If both branches have constant cost, total time is \(\Theta(n)\) regardless of branch distribution.

If one branch calls an algorithm with data-dependent cost, write the sum over the iterations entering that branch.

Example:

~~~text
for i = 1 to n:
    if condition(i):
        expensive_work(i)
~~~

Let \(S\) be the set of indices satisfying the condition. Total:

\[
T(n)=\Theta(n)+\sum_{i\in S}c(i).
\]

If the distribution of \(S\) is unknown, analyze worst-case by assuming all indices satisfy the condition, or introduce a model to compute expectation.

## 39. Loop optimization while preserving the cost model

After counting, optimizations may be applied:

- Eliminate redundant repeated computations.
- Precompute values invariant across the outer loop.
- Use data structures that reduce per-iteration cost.
- Replace linear search with binary search when conditions allow.
- Reduce memory or I/O accesses.

Example:

~~~text
for i = 1 to n:
    for j = 1 to n:
        x = expensive_constant()
        work(i, j, x)
~~~

If expensive_constant() does not depend on \(i,j\) and has no side effects, it can be hoisted out:

~~~text
x = expensive_constant()
for i = 1 to n:
    for j = 1 to n:
        work(i, j, x)
~~~

Call count drops from \(n^2\) to 1. Yet one must prove the hoisting preserves semantics—for instance, the function reads no mutable state and has no side effects.

Complexity of the remaining code may still be \(\Theta(n^2)\), while practical constants drop. Asymptotic analysis and performance measurement complement each other.

## 40. Heterogeneous loop body costs

A loop can perform different operations in different iterations:

~~~text
for i = 1 to n:
    if i is even:
        cheap_work()
    else:
        expensive_work(i)
~~~

Total cost:

\[
T(n)=\sum_{i=1}^{n}c_i,
\]

where \(c_i\) is the actual cost at iteration \(i\).

If \(c_i\le C\) for a constant \(C\), the sum is \(O(n)\). If some iterations have cost growing with \(i\), compute the corresponding sum.

When exact evaluation is impossible, bound it:

\[
nc_{\min}\le T(n)\le nc_{\max}
\]

if bounds \(c_{\min},c_{\max}\) apply to every iteration. To deduce \(\Theta(n)\), both lower and upper bounds must be positive constants.

## 41. Verifying a summation formula by induction

Example to prove:

\[
1+2+\cdots+n=\frac{n(n+1)}2.
\]

**Base case:** for \(n=1\), both sides equal 1.

**Inductive hypothesis:** assume:

\[
1+\cdots+n=\frac{n(n+1)}2.
\]

**Inductive step:**

\[
\begin{aligned}
1+\cdots+n+(n+1)
&=\frac{n(n+1)}2+(n+1)\\
&=\frac{(n+1)(n+2)}2.
\end{aligned}
\]

This is precisely the formula for \(n+1\). Thus the formula holds for all \(n\ge1\).

Induction is well suited for proving counting formulas derived from loops. Small examples check the base cases, while the inductive step provides the general proof.

## 42. Using integrals to bound sums

For a nonnegative, monotonically increasing function \(f(i)\), a sum can be bounded by integrals:

\[
\int_0^n f(x)\,dx
\le
\sum_{i=1}^{n}f(i)
\le
\int_1^{n+1}f(x)\,dx.
\]

Example:

\[
\sum_{i=1}^{n}i^p
\]

for \(p\ge0\) has order:

\[
\Theta(n^{p+1}).
\]

With \(f(x)=1/x\), integration yields:

\[
\sum_{i=1}^{n}\frac1i=\Theta(\log n).
\]

This method is useful when exact closed forms are unavailable or when asymptotic bounds suffice.

## 43. Table of common sums in loop counting

| Summation form | Asymptotic result |
|---|---|
| \(\sum_{i=1}^{n}1\) | \(\Theta(n)\) |
| \(\sum_{i=1}^{n}i\) | \(\Theta(n^2)\) |
| \(\sum_{i=1}^{n}i^2\) | \(\Theta(n^3)\) |
| \(\sum_{i=1}^{n}i^p\), fixed \(p\ge0\) | \(\Theta(n^{p+1})\) |
| \(\sum_{i=1}^{n}\log i\) | \(\Theta(n\log n)\) |
| \(\sum_{i=1}^{n}1/i\) | \(\Theta(\log n)\) |
| \(1+2+4+\cdots+2^k\) | \(\Theta(2^k)\) |
| \(\sum_{i=1}^{n}n\) | \(\Theta(n^2)\) |

When applying the table, verify starting indices, ending bounds, and coefficients. The table gives asymptotic order, not a substitute for exact counting when specific operation counts are required.

## 44. Multi-parameter loop analysis

An algorithm can take two sizes \(n,m\). Example:

~~~text
for i = 1 to n:
    for j = 1 to m - i:
        work()
~~~

If \(m\ge n\), sum:

\[
T(n,m)=\sum_{i=1}^{n}(m-i)
=nm-\frac{n(n+1)}2.
\]

One cannot always write \(\Theta(nm)\) if \(m\) is not larger than \(n\) by an appropriate ratio. If \(m=n\), the result is \(\Theta(n^2)\). If \(m\) is much larger than \(n\), the \(nm\) term dominates. If \(m=n+O(1)\), the formula becomes \(n^2/2+O(n)\), so it is still \(\Theta(n^2)\).

Keeping parameters separate avoids hidden assumptions about relationships between sizes.

## 45. Counting loops depending on remaining elements

Consider:

~~~text
remaining = n
while remaining > 0:
    process_one_batch(remaining)
    remaining = floor(remaining / 2)
~~~

The outer loop runs \(\Theta(\log n)\) times. Yet total cost also depends on process_one_batch.

If each iteration processes all remaining elements, total elements processed is:

\[
n+\frac n2+\frac n4+\cdots<2n,
\]

so the total is \(O(n)\).

If each iteration performs only a constant operation, total is \(\Theta(\log n)\).

Thus the outer loop's iteration count alone is insufficient to conclude total time. One must multiply or sum with the body cost at each iteration.

## 46. Loop structure alone cannot infer actual cost

Even when loop body execution counts are known, actual time also depends on per-operation cost:

- Sequential array access can leverage cache.
- Random pointer chasing can cause cache misses.
- An operation may read data from disk.
- A call may allocate memory or wait on network.
- A loop may be vectorized or optimized by the compiler.

The RAM model generally treats certain elementary operations as constant cost. This is a useful abstraction, not a complete model of every system.

When real-world performance matters, combine operation counting with timing, memory, and I/O measurements.

## 47. Checklist for analyzing a dependent loop

Before concluding complexity, check:

- Where does the control variable start?
- What is the continuation condition?
- Is the variable updated before or after the loop body?
- Is the step increment/decrement constant, proportional, or data-dependent?
- Are there break, continue, return, or exceptions?
- Which outer variable does the inner loop depend on?
- Is the loop body cost constant?
- Are there other function calls or I/O accesses?
- Is the loop guaranteed to terminate?
- Are we analyzing best-case, worst-case, average-case, or expected?
- Does input size have one or multiple parameters?
- Have small examples checked edge cases?
- Has the summation formula been proved?

## 48. Common mistakes

- **Multiplying loop counts mechanically:** valid only when inner loop counts do not vary across outer iterations or when multiplication still yields a valid bound.
- **Counting nesting levels instead of run counts:** two loops can be \(n^2\), \(n\log n\), or another order.
- **Ignoring stopping conditions:** while loops may not terminate if updates make no progress.
- **Forgetting integer division:** rounding can keep a variable unchanged and create an infinite loop.
- **Ignoring break:** run counts depend on data or stopping position.
- **Assuming function calls are constant:** function body cost may depend on size.
- **Confusing condition check count with body run count:** they usually differ by one.
- **Using small examples as proof:** finite checks do not prove a formula for all \(n\).
- **Ignoring \(n=0\):** the loop may not execute or formulas may apply only to positive domains.
- **Failing to distinguish parameters:** \(\Theta(nm)\) can be wrong if special relations hold between \(n\) and \(m\).
- **Adding costs with mismatched units:** operation counts, time, and I/O require separate models.
- **Using Big-O alone:** concluding \(\Theta\) requires both upper and lower bounds.
- **Leaving average-case distribution unspecified:** average must be tied to a specific input model.

## 49. Self-check

**Question 1.** How many times does the body of loop 'for i = 1 to n' run?

**Answer:** \(n\) times for \(n\ge1\), if the upper bound is inclusive.

**Question 2.** What is the total run count of two loops 'i = 1..n', 'j = 1..i'?

**Answer:** \(\sum_{i=1}^{n}i=n(n+1)/2\), belonging to \(\Theta(n^2)\).

**Question 3.** Why can two nested loops take only \(\Theta(n\log n)\)?

**Answer:** If the inner loop runs \(\Theta(\log n)\) times per outer iteration and the outer loop runs \(n\) times, total is \(\Theta(n\log n)\).

**Question 4.** How many times does loop 'while i <= n: i = 2*i' run when starting from \(i=1\)?

**Answer:** \(\lfloor\log_2 n\rfloor+1\) times for \(n\ge1\), belonging to \(\Theta(\log n)\).

**Question 5.** What order does the sum \(\sum_{i=1}^{n}1/i\) have?

**Answer:** \(\Theta(\log n)\), called the harmonic sum.

**Question 6.** Are small examples sufficient to prove a loop-counting formula?

**Answer:** No. Examples help verify and spot mistakes; summation formulas, induction, or mathematical bounds are needed for general proof.

**Question 7.** Why must loop body cost be analyzed?

**Answer:** Because a function call or operation inside can have size-dependent cost; iteration count alone does not represent total time.

**Question 8.** How can we verify whether a while loop terminates?

**Answer:** One can find a nonnegative loop variant that strictly decreases each iteration, or another argument proving the stopping condition is reached.

## Conclusion

Counting dependent loops requires accurately describing each variable's value domain and summing body executions across outer iterations. When inner bounds vary, sums can be arithmetic series, sums of squares, harmonic sums, or geometric series; nesting depth is insufficient to infer complexity. For while loops, verify variable progress and termination. Small examples help uncover index errors, stopping-condition bugs, and rounding issues, while general proof requires summation formulas, bounds, or induction. Finally, distinguish iteration counts from per-iteration cost, specify worst-case or average-case, and combine counting with time, space, and I/O measurement when evaluating practical implementations.
