# Halving loops and logarithmic step counts

Not every loop processes one more element per iteration. Some algorithms reduce a quantity by half after each step, or double an index to quickly reach a threshold. The number of steps of such loops is usually proportional to the logarithm of the input size.

For example, binary search repeatedly eliminates roughly half of the search space after each comparison. A loop that multiplies an index by 2 also needs only about \(\log_2 n\) iterations to bring the index from 1 to at least \(n\). Understanding proportional-change mechanisms distinguishes linear loops from logarithmic loops, while avoiding step-counting errors caused by integer rounding or stopping conditions.

This lesson belongs to the **Loops** chapter of the course on analyzing correctness, time, and memory of algorithms. After this lesson, the learner can:

- Recognize halving loops, loops shrinking by a fixed ratio, and exponentially growing loops.
- Set up inequalities describing a variable's value after \(k\) iterations.
- Compute or bound loop iteration counts using logarithms and handle stopping conditions accurately.
- Analyze binary search and algorithms that narrow the search space.
- Distinguish iteration count from total work when per-iteration cost varies.
- Analyze nested loops with variables changing proportionally.

## 1. From additive change to multiplicative change

Consider two loops:

~~~text
i = 0
while i < n:
    process(i)
    i = i + 1
~~~

and:

~~~text
i = 1
while i < n:
    process(i)
    i = 2 * i
~~~

In the first loop, variable \(i\) increases by 1. After \(k\) iterations:

\[
i_k=k
\]

To reach \(i\geq n\), about \(n\) iterations are needed, so the iteration count is \(\Theta(n)\).

In the second loop, variable \(i\) is multiplied by 2. After \(k\) iterations:

\[
i_k=2^k
\]

The stopping condition \(2^k\geq n\) is equivalent to:

\[
k\geq\log_2 n
\]

Since \(k\) is an integer, the iteration count is the smallest integer satisfying the condition, namely \(\lceil\log_2 n\rceil\) for \(n>1\). Hence the iteration count is \(\Theta(\log n)\).

The core difference lies in how the quantity changes:

- Increasing or decreasing by a fixed amount usually leads to a number of steps linear in the distance.
- Multiplying or dividing by a fixed factor greater than 1 usually leads to a number of steps logarithmic in the ratio between the initial value and the threshold.

## 2. Halving loops

A halving loop typically has the form:

~~~text
x = n
while x > 1:
    process(x)
    x = floor(x / 2)
~~~

Assume \(n\) is a positive integer. After \(k\) iterations, the value of \(x\) is:

\[
x_k=\left\lfloor\frac{n}{2^k}\right\rfloor
\]

The loop stops when \(x_k\leq1\). This condition is equivalent to:

\[
\left\lfloor\frac{n}{2^k}\right\rfloor\leq1
\quad\Longleftrightarrow\quad
n<2^{k+1}
\]

The exact iteration count with floor integer division and condition \(x>1\) is:

\[
k=\lfloor\log_2 n\rfloor
\]

for \(n\geq1\). For example:

| Initial \(n\) | Sequence of values of \(x\) before each iteration | Iterations |
|---:|---|---:|
| 1 | No iterations | 0 |
| 2 | 2 | 1 |
| 5 | 5, 2 | 2 |
| 8 | 8, 4, 2 | 3 |
| 13 | 13, 6, 3 | 3 |

Therefore:

\[
T(n)=\Theta(\log n)
\]

if each iteration performs constant work. When only an asymptotic bound is needed, distinguishing \(\lfloor\log_2 n\rfloor\) from \(\lceil\log_2 n\rceil\) does not change the growth order. However, when writing exact iteration counts or handling boundary cases, the rounding rule must be specified.

### 2.1. Integer division and floating-point division

In a program, division can be integer division or real division. If \(x\) is an integer and updated via integer division, the value usually becomes:

\[
x\leftarrow\left\lfloor x/2\right\rfloor
\]

If ceiling rounding is used:

\[
x\leftarrow\left\lceil x/2\right\rceil
\]

then the number of iterations to bring \(x\) down to 1 or less can differ for values that are not powers of 2. For instance, with \(n=5\), floor division produces the sequence \(5,2,1\), requiring 2 iterations; ceiling division produces the sequence \(5,3,2,1\), requiring 3 iterations.

Both have \(\Theta(\log n)\) steps. Asymptotic analysis does not replace stating the exact update and stopping condition.

### 2.2. Stopping at a threshold other than 1

Suppose a loop halves until \(x\leq q\), where \(q\geq1\) is a constant:

~~~text
x = n
while x > q:
    process(x)
    x = floor(x / 2)
~~~

After \(k\) iterations, ignoring rounding effects to obtain a bound, we have:

\[
x_k\leq\frac{n}{2^k}
\]

To reach \(x_k\leq q\), it suffices that:

\[
\frac{n}{2^k}\leq q
\quad\Longrightarrow\quad
k\geq\log_2(n/q)
\]

Since \(q\) is fixed, the iteration count is \(O(\log n)\). If \(n\) is larger than \(q\) and each step genuinely shrinks by half, the iteration count also has a lower bound of the same order, hence \(\Theta(\log n)\).

If \(q\) is also an input parameter, keep the ratio \(n/q\). The step count depends on \(\log(n/q)\) and cannot always be simplified to \(\Theta(\log n)\).

## 3. Doubling loops

A doubling loop has the form:

~~~text
i = 1
while i < n:
    process(i)
    i = 2 * i
~~~

After \(k\) iterations, \(i=2^k\). The loop stops when \(2^k\geq n\), so the iteration count is:

\[
k=\lceil\log_2 n\rceil
\]

for \(n>1\), and equals 0 if \(n\leq1\). Hence the iteration count is \(\Theta(\log n)\) as \(n\) grows.

Doubling loops commonly appear when:

- Finding an upper bound by testing values 1, 2, 4, 8, ...
- Expanding a search range until finding a value exceeding a threshold.
- Constructing size levels as powers of 2.
- Traversing step sizes that grow exponentially.

For example, if an algorithm needs to find an unknown integer \(x\) known to satisfy \(x\geq1\), it can try 1, 2, 4, 8, ... until encountering a value no smaller than \(x\). The first trial value greater than or equal to \(x\) is no larger than \(2x\), so the bound-finding process requires \(O(\log x)\) trials. Afterward, the exact value can be found within the bracketed interval by binary search.

## 4. Generalization: shrinking by a fixed ratio

It does not have to be halving. Suppose each iteration reduces variable \(x\) to at most \(q x\), with \(0<q<1\):

\[
x_{i+1}\leq qx_i
\]

After \(k\) iterations:

\[
x_k\leq q^k x_0
\]

To achieve \(x_k\leq t\), with \(0<t<x_0\), it suffices that:

\[
q^k x_0\leq t
\]

Taking logarithms:

\[
k\ln q\leq\ln(t/x_0)
\]

Since \(\ln q<0\), when dividing by \(\ln q\), the inequality direction flips:

\[
k\geq\frac{\ln(x_0/t)}{\ln(1/q)}
=\log_{1/q}(x_0/t)
\]

Thus the required number of iterations is bounded by:

\[
O\left(\log_{1/q}\frac{x_0}{t}\right)
\]

If \(q\) is a constant independent of the input, the logarithm base only affects a constant factor:

\[
\log_{1/q}n=\frac{\ln n}{\ln(1/q)}=\Theta(\log n)
\]

This is why in asymptotic notation, a logarithm base greater than 1 usually does not matter:

\[
\log_a n=\Theta(\log_b n)
\]

for all constants \(a,b>1\).

If the reduction factor \(q\) varies with \(n\), the denominator \(\ln(1/q)\) must not be treated as constant. For instance, shrinking by a factor \(1-1/n\) close to 1 can require more than logarithmically many steps.

## 5. Analyzing loop counts using an exponential invariant

A systematic way to analyze a multiplicative or divisive loop is to express the variable in terms of iteration count \(k\).

For a doubling loop:

\[
i_k=i_0\cdot2^k
\]

For a loop multiplying by factor \(a>1\):

\[
i_k=i_0a^k
\]

For a halving loop:

\[
x_k\approx x_0/2^k
\]

Then substitute this expression into the continuation condition or stopping condition. For example, if the loop continues while \(i_k<n\), we solve:

\[
i_0a^k<n
\]

\[
k<\log_a(n/i_0)
\]

The iteration count is \(O(\log(n/i_0))\), with positive \(i_0\) and fixed \(a>1\).

The stopping condition can be greater than, greater than or equal to, or less than or equal to. Those differences affect the exact iteration count and rounding, yet usually do not affect the \(\Theta(\log n)\) order when initial parameters and thresholds are constants.

## 6. Important example: binary search

Binary search looks up a value in a sorted array. At each step, the algorithm compares the target value with the middle element and discards the half of the domain that cannot contain the result.

~~~text
BinarySearch(A, target):
    lo = 0
    hi = length(A) - 1
    while lo <= hi:
        mid = lo + floor((hi - lo) / 2)
        if A[mid] == target:
            return mid
        if A[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return NOT_FOUND
~~~

Suppose initially there are \(n\) elements. After each comparison that does not find the target, the number of remaining candidate elements does not exceed half of the previous count, ignoring rounding differences. After \(k\) steps, the number of candidates is bounded by:

\[
N_k\leq\frac{n}{2^k}
\]

When \(N_k<1\), the search space is empty. A sufficient condition is:

\[
\frac{n}{2^k}<1
\quad\Longrightarrow\quad
k>\log_2 n
\]

Therefore the worst-case number of comparisons is \(O(\log n)\). For \(n\geq1\), the tight bound is \(\Theta(\log n)\), because there are cases that must keep halving for a number of steps proportional to \(\log n\). If the target sits right in the middle, the algorithm can finish after one comparison; that is the \(O(1)\) best case.

### 6.1. Step-counting example

For \(n=16\), the maximum number of candidate elements across steps can be visualized as:

| Before step | Max candidates |
|---:|---:|
| 1 | 16 |
| 2 | 8 |
| 3 | 4 |
| 4 | 2 |
| 5 | 1 |

After about \(\log_2 16=4\) halvings, one element remains; at most one additional comparison is needed to confirm or eliminate that element. Exact counting depends on whether the final element check is counted and how the loop condition is implemented. The asymptotic order remains \(\Theta(\log n)\).

### 6.2. Correctness and step count are two separate arguments

To prove binary search correct, one must show that if the value exists it always lies within the current index interval \([lo,hi]\), and each update discards a portion that cannot contain the value. That is an invariant and correctness argument.

To prove the algorithm finishes quickly, one must show the length of the candidate interval shrinks by a fixed ratio after each step. That is a step-count argument. A complete analysis should check both: the algorithm discards the right region and the region shrinks fast enough.

## 7. Loops halving yet having non-constant work per iteration

A logarithmic iteration count does not automatically mean total time is \(O(\log n)\). The cost of the loop body must be accounted for.

Suppose a loop has values \(x=n,n/2,n/4,\ldots\), yet each iteration processes \(O(x)\) elements. The total work is:

\[
n+\frac n2+\frac n4+\cdots
<2n
\]

Thus the total time is \(O(n)\), even though there are only \(O(\log n)\) iterations.

Conversely, if each iteration performs a constant operation, total time is \(O(\log n)\). If each iteration sorts or scans a structure with cost depending on \(x\), one must sum over the sizes at each iteration.

Example:

~~~text
x = n
while x > 1:
    for j = 1 to x:
        process(j)
    x = floor(x / 2)
~~~

The total number of process executions is bounded by:

\[
\sum_{i=0}^{\lfloor\log_2 n\rfloor}
\left\lfloor\frac{n}{2^i}\right\rfloor
=O(n)
\]

This is a decreasing geometric series, whose sum is less than \(2n\). Do not multiply the \(O(\log n)\) iterations by the maximum cost \(O(n)\) to conclude \(O(n\log n)\) when the actual cost across iterations shrinks with \(x\).

## 8. Nested loops with logarithmic variables

When there are nested loops, determine the iteration count of each loop and whether the inner iteration count depends on the outer loop.

### 8.1. Both loops have logarithmic iteration counts

~~~text
i = 1
while i < n:
    j = 1
    while j < n:
        process(i, j)
        j = 2 * j
    i = 2 * i
~~~

The outer loop runs \(\Theta(\log n)\) iterations. Each time the outer loop runs, the inner loop also runs \(\Theta(\log n)\) iterations. Therefore:

\[
T(n)=\Theta(\log n\cdot\log n)
=\Theta((\log n)^2)
\]

### 8.2. Linear outer loop, logarithmic inner loop

~~~text
for i = 1 to n:
    j = 1
    while j < n:
        process(i, j)
        j = 2 * j
~~~

The outer loop runs \(n\) iterations; each outer iteration invokes the inner loop for \(\Theta(\log n)\) iterations. Hence:

\[
T(n)=\Theta(n\log n)
\]

### 8.3. Inner loop depending on outer loop variable

~~~text
i = 1
while i <= n:
    j = 1
    while j < i:
        process(i, j)
        j = 2 * j
    i = 2 * i
~~~

The outer loop takes the values \(1,2,4,\ldots\), so it has \(\Theta(\log n)\) iterations. At the iteration where \(i=2^r\), the inner loop runs about \(r=\Theta(\log i)\) iterations. The total number of body executions is:

\[
\sum_{r=0}^{\lfloor\log_2 n\rfloor}O(r)
=O((\log n)^2)
\]

When there are enough levels up to near \(n\), this sum also has a lower bound of the same order, hence \(\Theta((\log n)^2)\). This is an example showing why one cannot simply count the two loops separately and multiply mechanically; one must sum the actual inner iterations over each outer iteration.

## 9. Doubling loops and geometric sums

Not every loop with a doubling variable has total time \(O(\log n)\). That is true only if the work per iteration is \(O(1)\).

Consider:

~~~text
i = 1
while i <= n:
    for j = 1 to i:
        process(j)
    i = 2 * i
~~~

The values of \(i\) are \(1,2,4,\ldots,2^r\), with \(2^r\leq n\). The outer iteration count is \(\Theta(\log n)\), yet the total number of process executions is:

\[
1+2+4+\cdots+2^r
=2^{r+1}-1
=\Theta(2^r)
=\Theta(n)
\]

Here \(2^r\) is the largest power of 2 not exceeding \(n\), so \(2^r=\Theta(n)\). Total time is \(\Theta(n)\), not \(\Theta(\log n)\).

A helpful mnemonic:

- Counting iterations: use logarithms when the variable is multiplied or divided by a fixed ratio.
- Counting total work: sum the cost of each iteration; an increasing or decreasing geometric series may appear.

## 10. Related loop forms

### 10.1. Halving the remaining portion

~~~text
remaining = n
while remaining > 0:
    process_one_part()
    remaining = floor(remaining / 2)
~~~

The loop has \(O(\log n)\) iterations if each update brings the value down to at most half. With integer division, when \(n>0\), the iteration count down to 0 is \(\lfloor\log_2 n\rfloor+1\).

### 10.2. Growing by a fixed factor

~~~text
i = 1
while i < n:
    process(i)
    i = 3 * i
~~~

After \(k\) iterations, \(i=3^k\). The iteration count is \(\lceil\log_3 n\rceil\) when \(n>1\), and belongs to \(\Theta(\log n)\).

### 10.3. Doubling until exceeding a threshold

~~~text
bound = 1
while bound < target:
    bound = 2 * bound
~~~

If target is a positive integer, the iteration count is \(\lceil\log_2 target\rceil\) when target is greater than 1. The final bound value is less than \(2\cdot target\), so the algorithm not only has logarithmic iterations but also produces an upper bound not exceeding twice the target value.

## 11. Logarithms and input measurement units

In algorithm analysis, logarithms may have base 2, 10, or \(e\). For any constant base greater than 1:

\[
\log_a n=\frac{\log_b n}{\log_b a}
\]

The factor \(1/\log_b a\) is constant, so:

\[
\log_a n=\Theta(\log_b n)
\]

Therefore, when considering only asymptotic order, we commonly write \(O(\log n)\) without specifying the base. Yet when computing exact iteration counts, the base must match the loop's multiplier or divisor.

Sometimes input size is measured in number of bits rather than numeric value. An integer \(N\) requires roughly \(\log_2 N\) bits to represent. Consequently, a loop that halves the numeric value \(N\) has \(O(\log N)\) iterations, which is linear in the input bit length. Distinguishing these two ways of measuring is very important in bit-complexity models.

For instance, if an integer has \(b\) bits, its value can reach nearly \(2^b\). Halving that number down to 1 takes \(O(b)\) iterations, not \(O(\log b)\) iterations.

## 12. Common errors when counting logarithmic loops

- **Confusing additive updates with multiplicative updates.** \(i=i+1\) and \(i=2i\) have vastly different growth rates.
- **Forgetting the initial value.** If starting from \(i_0\) instead of 1, the step count depends on the ratio \(n/i_0\).
- **Ignoring the stopping condition.** Using \(i<n\) versus \(i\leq n\) can differ by one iteration at the boundary.
- **Not accounting for rounding.** Floor integer division and ceiling division have different exact step counts.
- **Concluding \(O(\log n)\) time solely from iteration count.** The loop body may cost \(O(n)\), \(O(i)\), or another cost.
- **Multiplying outer and inner iteration counts without checking dependence.** The inner loop may run progressively fewer or more times according to the outer variable.
- **Forgetting small input domains.** For \(n\leq1\), some loops do not run; logarithmic formulas must be stated with suitable conditions.
- **Confusing the logarithm of a value with the logarithm of representation length.** If input is already measured in bit count \(b\), the logarithm of the value can be proportional to \(b\).
- **Treating a shrinkage factor near 1 as a strong constant reduction.** If the factor depends on \(n\), the iteration count may no longer be \(\Theta(\log n)\).

## 13. Procedure for analyzing a halving loop

When encountering a loop that changes a variable proportionally, follow these steps:

1. Record the initial value of the variable and the loop continuation condition.
2. Write the formula of the variable after \(k\) iterations, e.g., \(i_k=i_0a^k\) or \(x_k\leq x_0q^k\).
3. Substitute the formula into the stopping condition to set up an inequality in \(k\).
4. Take logarithms and watch for flipping the inequality direction when dividing by a negative logarithm.
5. Round the iteration count to match integer conditions and handle boundary cases.
6. Count the cost of the loop body at each iteration.
7. If there are nested loops, set up a summation over actual iteration counts instead of multiplying bounds mechanically.
8. State the asymptotic bound in terms of the proper input size parameter.

## 14. Practice exercises

**Exercise 1.** A loop starts with \(x=n\), continues while \(x>1\), and updates \(x=\lfloor x/2\rfloor\). Write the exact iteration count when \(n\geq1\), then deduce the time order if the loop body has constant cost.

**Answer hint:** The iteration count is \(\lfloor\log_2 n\rfloor\). For \(n=1\), the iteration count equals 0. As \(n\) grows, the iteration count is \(\Theta(\log n)\), so the time is also \(\Theta(\log n)\) if each iteration takes \(O(1)\) and has a constant lower bound.

**Exercise 2.** A loop sets \(i=3\), updates \(i=3i\) on each iteration, and stops when \(i\geq n\). Estimate the iteration count in terms of \(n\).

**Answer hint:** After \(k\) iterations, \(i=3^{k+1}\). We need \(3^{k+1}\geq n\), so \(k\geq\log_3 n-1\). The iteration count is \(O(\log n)\) and as \(n\) grows it is \(\Theta(\log n)\).

**Exercise 3.** A loop halves \(x\) from \(n\) down to 1. In each iteration, the algorithm traverses \(x\) elements. Determine the total time.

**Answer hint:** The iteration count is \(\Theta(\log n)\), yet the cost per iteration is bounded by \(n,n/2,n/4,\ldots\) respectively. The sum is:

\[
n+\frac n2+\frac n4+\cdots<2n
\]

Because the first iteration traverses all \(n\) elements, total time has lower bound \(\Omega(n)\). Combined with the upper bound above, total time is \(\Theta(n)\).

**Exercise 4.** An outer loop doubles \(i\) from 1 to \(n\). Each outer iteration runs an inner loop of \(i\) iterations. Determine the total number of inner loop body executions.

**Answer hint:** The values of \(i\) are \(1,2,4,\ldots,2^r\), with \(2^r\leq n<2^{r+1}\). The total iteration count is \(1+2+\cdots+2^r=2^{r+1}-1=\Theta(n)\).

## Conclusion

A loop that halves or multiplies a variable by a fixed factor usually has an iteration count proportional to the logarithm of the ratio between the initial value and the stopping threshold. To prove this, express the variable after \(k\) iterations as a power, solve the stopping inequality, and handle rounding properly. Logarithmic iteration counts yield logarithmic time only when the cost per iteration is constant; if the loop body processes a varying number of elements, the costs of all iterations must be summed. This style of analysis is foundational for understanding binary search, exponential range expansion, and many search-space-narrowing algorithms.
