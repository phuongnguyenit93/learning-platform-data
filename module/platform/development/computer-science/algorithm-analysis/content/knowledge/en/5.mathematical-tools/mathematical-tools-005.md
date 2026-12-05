# Harmonic series and logarithmic approximations

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Mathematical Tools** chapter. The harmonic series is a sum that appears frequently when counting loop iterations, analyzing algorithms with multiple size levels, computing expected costs, and studying data structures. Even though each of its terms decreases, the sum still grows without bound. The growth rate of the harmonic series is close to logarithmic, a result that helps identify \(\Theta(\log n)\) or \(\Theta(n\log n)\) complexity in many problems.

We will define the harmonic series, prove bounds via integral comparison, explore the Euler–Mascheroni constant, and use these results to analyze iterative code as well as a probability example.

## 1. Definition of the Harmonic Series

For an integer \(n\geq 1\), the **harmonic sum of order n** is defined as:

\[
H_n=\sum_{k=1}^{n}\frac{1}{k}
=1+\frac12+\frac13+\cdots+\frac1n
\]

By convention, \(H_0=0\). A few initial values:

| n | \(H_n\) |
|---:|---:|
| 1 | 1 |
| 2 | 1.5 |
| 3 | 1.8333... |
| 4 | 2.0833... |
| 5 | 2.2833... |
| 10 | 2.9290... |

The terms \(1/k\) get smaller and smaller. However, the sum does not approach a constant. It keeps growing, though more slowly than the sum of a constant term.

From the definition, we have the recurrence relation:

\[
H_n=H_{n-1}+\frac1n,\quad n\geq 1
\]

This relation shows that when n increases by one, the sum only increases by \(1/n\). The increment gets smaller and smaller, yet the sum of all increments remains unbounded.

### 1.1. The harmonic series is not bounded by a constant

A common misconception is seeing the term \(1/k\) approach 0 and concluding that the sum converges. That is not true. Having terms approach 0 is a necessary condition for an infinite series to converge, but not a sufficient condition.

The harmonic series grows without bound:

\[
\lim_{n\to\infty}H_n=\infty
\]

Nevertheless, the growth rate is very slow. For instance, doubling n only increases the harmonic sum by an amount close to \(\ln 2\), rather than doubling it.

### 1.2. Sum over a range

If we need to sum reciprocals from a to b, with \(1\leq a\leq b\), we have:

\[
\sum_{k=a}^{b}\frac1k=H_b-H_{a-1}
\]

This formula is useful when a loop or a counting step only considers a range of indices. Instead of expanding every term, we can use two harmonic sums and then apply a logarithmic approximation.

## 2. Logarithmic Bounds via Integral Comparison

The function \(f(x)=1/x\) is positive and decreasing on the domain \(x>0\). Therefore, the area under its graph can be used to bound the sum of rectangles of height \(1/k\).

For each \(k\geq 1\), on the interval \([k,k+1]\), we have:

\[
\frac{1}{x}\leq\frac{1}{k}
\]

Hence:

\[
\int_k^{k+1}\frac{1}{x}\,dx\leq\frac1k
\]

Summing from \(k=1\) to \(n\):

\[
\int_1^{n+1}\frac{1}{x}\,dx
\leq \sum_{k=1}^{n}\frac1k
\]

The integral of \(1/x\) is the natural logarithm, so:

\[
\boxed{\ln(n+1)\leq H_n}
\]

This is the lower bound.

To get an upper bound, for \(k\geq 2\), on the interval \([k-1,k]\), we have:

\[
\frac1x\geq\frac1k
\]

It follows that:

\[
\frac1k\leq\int_{k-1}^{k}\frac1x\,dx
\]

Summing the terms from 2 to n and keeping the first term separate:

\[
H_n
=1+\sum_{k=2}^{n}\frac1k
\leq 1+\int_1^n\frac1x\,dx
\]

Therefore:

\[
\boxed{H_n\leq 1+\ln n}
\]

Combining both sides:

\[
\boxed{\ln(n+1)\leq H_n\leq 1+\ln n}
\]

### 2.1. Asymptotic conclusion

For sufficiently large n, \(\ln(n+1)\) and \(\ln n\) have the same order of growth. The upper and lower bounds tell us:

\[
H_n=\Theta(\ln n)
\]

Because the logarithm base only changes a constant factor:

\[
\log_b n=\frac{\ln n}{\ln b},\quad b>1
\]

in asymptotic notation we can also write:

\[
H_n=\Theta(\log n)
\]

It must be understood that this is a relation about growth order. It does not say \(H_n\) equals \(\ln n\) exactly, nor does it allow dropping constants when estimating actual operation counts.

### 2.2. Intuition by grouping into powers of two

We can understand why the harmonic series grows logarithmically by partitioning the terms into groups:

- The first group consists of the term \(1\).
- The group of indices from 2 to 2 consists of the term \(1/2\).
- The group of indices from 3 to 4 consists of \(1/3+1/4\).
- Continue dividing into index intervals whose lengths nearly double.

Consider the group with indices from \(2^{j-1}+1\) to \(2^j\). This group has about \(2^{j-1}\) terms. Each term lies between \(1/2^j\) and approximately \(1/2^{j-1}\). Therefore, the sum of each group is bounded above and below by positive constants.

The number of groups up to n is about \(\log_2 n\). Each group contributes a constant-order amount, so the sum has order \(\Theta(\log n)\).

This grouping technique is often useful when an algorithm proof creates size levels that halve.

## 3. More Accurate Approximations and the Euler–Mascheroni Constant

Integral bounds suffice to prove \(H_n=\Theta(\log n)\). In some analyses, we want a more accurate approximation.

The difference between the harmonic sum and the natural logarithm approaches a constant:

\[
\gamma=\lim_{n\to\infty}(H_n-\ln n)
\]

The constant \(\gamma\) is called the **Euler–Mascheroni constant**, with approximate value:

\[
\gamma\approx 0.5772156649
\]

Therefore:

\[
H_n=\ln n+\gamma+o(1)
\]

A more accurate expansion is:

\[
H_n=\ln n+\gamma+\frac{1}{2n}
-\frac{1}{12n^2}+O\left(\frac{1}{n^4}\right)
\]

This is an asymptotic approximation when n is large. If exact values for small n are needed, one should compute the sum directly or use an appropriate error bound.

### 3.1. Using the approximation for estimation

Suppose an algorithm performs about \(nH_n\) operations. For large n:

\[
nH_n\approx n\ln n+\gamma n
\]

The dominant term is \(n\ln n\); the \(\gamma n\) part is of lower order. Hence:

\[
nH_n=\Theta(n\log n)
\]

If a concrete operation count estimate is needed, the \(\gamma n\) part and smaller error terms can still be significant. If only classifying asymptotic complexity, we focus on the term with the fastest growth rate.

### 3.2. Difference of two harmonic sums

For \(n\geq m\geq 1\):

\[
H_n-H_m=\sum_{k=m+1}^{n}\frac1k
\]

Integral comparison shows this sum has size close to:

\[
H_n-H_m\approx\ln\frac{n}{m}
\]

This result is useful when an algorithm only processes size levels from m to n, or when analyzing cost over a segment of a process.

If n and m grow together while the ratio \(n/m\) is kept fixed, the difference of the two harmonic sums can be merely constant-order. If m is fixed while n grows, the difference grows as \(\Theta(\log n)\).

## 4. Harmonic Series Appearing in Loop Analysis

One of the most common applications is counting the number of executions of a loop whose step size depends on an outer variable.

Consider the pseudocode:

~~~text
for i = 1 to n:
    j = i
    while j <= n:
        process(i, j)
        j = j + i
~~~

For a fixed i, j takes the values:

\[
i,2i,3i,\ldots,\left\lfloor\frac ni\right\rfloor i
\]

Therefore, the inner loop runs exactly \(\lfloor n/i\rfloor\) times. The total number of calls to process is:

\[
C(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
\]

Using the property:

\[
\frac ni-1<\left\lfloor\frac ni\right\rfloor\leq\frac ni
\]

we see:

\[
nH_n-n<C(n)\leq nH_n
\]

It follows that:

\[
C(n)=nH_n+O(n)
\]

Since \(H_n=\Theta(\log n)\), we have:

\[
\boxed{C(n)=\Theta(n\log n)}
\]

If process has constant cost, the running time of the entire loop is \(\Theta(n\log n)\). If process has a cost depending on i or j, that cost must be multiplied or added per iteration rather than applying this result mechanically.

### 4.1. Another example: iterating over multiples

Suppose for each integer i from 1 to n, we iterate over all multiples of i not exceeding n:

~~~text
for i = 1 to n:
    for multiple = i; multiple <= n; multiple += i:
        mark(multiple)
~~~

The number of multiples visited for i is \(\lfloor n/i\rfloor\). Thus the total number of marking steps is also:

\[
\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(nH_n)=\Theta(n\log n)
\]

This counting pattern appears in algorithms related to divisors, multiples, number-theoretic sieves, and processing divisibility relations.

### 4.2. Do not confuse the harmonic series with two n-iteration loops

If both the inner loop and the outer loop run n times, the total iteration count is \(n^2\). The harmonic series only appears when the inner loop's iteration count depends on the outer index in a form close to \(n/i\), or when the per-step cost has a similar reciprocal form.

Count the actual iterations at each value of i before recognizing a familiar sum. The label "nested loops" by itself does not determine the complexity.

## 5. Nested Sums Containing Harmonic Numbers

Some expressions do not directly have the form of a harmonic sum, yet can be transformed into harmonic sums.

Consider:

\[
S_n=\sum_{i=1}^{n}H_i
\]

Substituting the definition of \(H_i\):

\[
S_n=\sum_{i=1}^{n}\sum_{j=1}^{i}\frac1j
\]

Swapping the order of summation: for a fixed j, the term \(1/j\) appears in the sums from \(H_j\) to \(H_n\), meaning it appears \(n-j+1\) times. Thus:

\[
S_n=\sum_{j=1}^{n}\frac{n-j+1}{j}
\]

Splitting the sum:

\[
S_n=(n+1)\sum_{j=1}^{n}\frac1j-\sum_{j=1}^{n}1
\]

This yields the exact formula:

\[
\boxed{\sum_{i=1}^{n}H_i=(n+1)H_n-n}
\]

Since \(H_n=\Theta(\log n)\), we have:

\[
\sum_{i=1}^{n}H_i=\Theta(n\log n)
\]

This result is very useful when an algorithm stage has cost \(H_i\) and we must sum that cost over many sizes i.

### 5.1. Harmonic sum divided by the index

Another form is:

\[
R_n=\sum_{i=1}^{n}\frac{H_i}{i}
\]

Since \(H_i\) has order \(\Theta(\log i)\), this sum has order:

\[
R_n=\Theta((\log n)^2)
\]

The intuition is that we are summing terms of the form \((\log i)/i\). The corresponding integral is:

\[
\int_1^n\frac{\ln x}{x}\,dx
=\frac12(\ln n)^2
\]

Thus, one logarithm comes from \(H_i\), and then summing with weight \(1/i\) produces one more logarithmic factor.

## 6. Generalized Harmonic Series

Not every sum of reciprocals has the same growth rate. We can consider the generalized harmonic series of order p:

\[
H_n^{(p)}=\sum_{k=1}^{n}\frac1{k^p}
\]

For \(p\geq 0\), the asymptotic behavior changes according to p:

| Value of p | Behavior as n grows |
|---|---|
| \(0\leq p<1\) | \(\Theta(n^{1-p})\) |
| \(p=1\) | \(\Theta(\log n)\) |
| \(p>1\) | \(\Theta(1)\), the sum approaches a finite limit |

The case \(p=1\) is the familiar harmonic series.

When \(p>1\), the infinite series \(\sum_{k=1}^{\infty}1/k^p\) converges. When \(0\leq p<1\), the partial sums grow faster than logarithmically, with order \(n^{1-p}\).

This shows that the exponent in the denominator directly affects the growth rate of the sum. One should not apply the conclusion \(H_n=\Theta(\log n)\) to every sum with reciprocal terms.

## 7. Application in Probabilistic Analysis: The Coupon Collector Problem

The harmonic series also arises naturally in expectation analysis.

Suppose there are n distinct types of coupons. On each draw, we receive a coupon chosen independently and uniformly at random from the n types. We want to know the expected number of draws needed to collect all n types.

When k distinct types have already been collected, the number of uncollected types is \(n-k\). The probability that the next draw yields a new type is:

\[
p_k=\frac{n-k}{n}
\]

The expected number of draws to obtain the next new type is:

\[
E_k=\frac1{p_k}=\frac{n}{n-k}
\]

This is a property of the geometric distribution: if each independent trial has success probability p, the expected number of trials until success is \(1/p\).

To collect all n types, we must successively receive a new type when we already have 0, 1, 2, ..., n-1 types. Using linearity of expectation:

\[
E[T]=\sum_{k=0}^{n-1}\frac{n}{n-k}
\]

Changing variables with \(j=n-k\):

\[
E[T]=n\sum_{j=1}^{n}\frac1j
\]

Therefore:

\[
\boxed{E[T]=nH_n}
\]

And because \(H_n=\ln n+\gamma+o(1)\):

\[
E[T]=n\ln n+\gamma n+o(n)
\]

So the expected number of draws grows as \(\Theta(n\log n)\), even though each draw only picks one coupon. The reason is that the closer we get to completion, the smaller the probability of receiving the last missing type becomes.

This example illustrates how a harmonic series can arise from varying expected waiting times. It also shows that probabilistic analysis requires modeling states and transition probabilities, rather than merely counting operations along a fixed execution path.

## 8. Recognizing the Harmonic Series in a New Problem

When analyzing an algorithm, watch for the following signs:

- A loop with an iteration count close to \(n/i\), where i is an outer variable.
- Each size level i contributes a cost close to \(1/i\).
- An algorithm that processes the divisors or multiples of each number.
- A process whose success probability decreases with the number of completed states.
- A nested sum whose summation order can be swapped to obtain reciprocal terms.
- Sizes partitioned into multiple groups by powers of a base.

When encountering an expression of the form:

\[
\sum_{i=1}^{n}\frac1i
\]

we can replace it with \(\Theta(\log n)\) if the goal is asymptotic analysis.

If the expression is:

\[
\sum_{i=1}^{n}\frac{n}{i}
\]

we factor n out:

\[
n\sum_{i=1}^{n}\frac1i=nH_n
\]

and conclude \(\Theta(n\log n)\).

If there are integer floor values, such as \(\lfloor n/i\rfloor\), use the bounds:

\[
\frac ni-1<\left\lfloor\frac ni\right\rfloor\leq\frac ni
\]

The total difference is at most n, so the order \(n\log n\) is preserved.

## 9. How to Use Logarithmic Approximations Safely

The approximation \(H_n\approx\ln n+\gamma\) is very useful, but must be used for the right purpose.

### 9.1. When only growth order is needed

If the question asks for asymptotic complexity, we usually only need:

\[
H_n=\Theta(\log n)
\]

There is no need to keep the Euler–Mascheroni constant or correction terms.

### 9.2. When upper or lower bounds are needed

If you want to prove an algorithm takes at most some number of iterations, use:

\[
H_n\leq 1+\ln n
\]

If you want to prove a sum grows at least logarithmically, use:

\[
H_n\geq\ln(n+1)
\]

Using explicit bounds is usually better than just writing an approximation sign without stating the error.

### 9.3. When estimating operation counts is needed

If you need to predict actual running time or operation counts, consider constants, correction terms, and the cost of each operation. An asymptotic formula cannot by itself predict exact runtime on a specific machine.

For small n, using the sum directly can be more accurate and simpler. For large n, the logarithmic approximation gives a good estimate, though error bounds and the cost model must still be known.

### 9.4. Logarithm base

In calculus, \(\ln n\) is the natural logarithm. In algorithms, we sometimes use \(\log_2 n\) due to halving analysis. For a fixed base greater than 1:

\[
\ln n=(\ln 2)\log_2 n
\]

Because they differ by a constant factor, \(\Theta(\ln n)\) and \(\Theta(\log_2 n)\) are equivalent. However, when computing concrete operation counts or tree levels, the base can carry practical meaning and must be written accurately.

## 10. Common Mistakes

**Assuming that terms approaching 0 means the sum converges.** The harmonic series is the classic counterexample: each term gets smaller, yet the sum still grows without bound.

**Confusing \(H_n\) with exact \(\ln n\).** They share the same asymptotic order, but differ by a constant and correction terms.

**Ignoring index limits.** When converting the sum \(\sum_{i=1}^{n}\lfloor n/i\rfloor\), one must determine the exact iteration count and the error from taking the floor.

**Treating all nested loops as \(O(n^2)\).** One must count the inner iterations for each value of the outer variable. If the count is close to \(n/i\), the sum can be \(O(n\log n)\).

**Using the wrong logarithm base in numerical results.** Different bases do not affect the asymptotic order, yet can affect concrete estimates.

**Applying the harmonic series to every sum of reciprocals.** For \(\sum 1/k^p\), the result depends on p; only the case p = 1 has logarithmic order.

**Using approximations when n is too small without checking error.** Integral bounds or direct summation are usually better when exact results are needed at small scales.

**Ignoring probabilistic assumptions.** In the coupon collector problem, the result \(nH_n\) relies on each type being chosen independently and with equal probability. If the distribution is non-uniform, the expectation can differ significantly.

## 11. Procedure for Solving a Harmonic-Form Sum

When encountering a sum in algorithm analysis, one can follow this sequence:

1. **Identify the general term.** Write clearly which index the expression depends on.
2. **Identify the sum bounds.** Check the starting index, ending index, and whether there is a step size.
3. **Reduce to a familiar form.** Look for ways to factor out constants or parameters, e.g., \(n/i\) into \(n\cdot(1/i)\).
4. **Use integral bounds.** Apply \(\ln(n+1)\leq H_n\leq 1+\ln n\).
5. **Handle floor/truncation.** Bound the total error to determine whether it affects the growth order.
6. **Check nested sums.** One may swap the summation order to obtain a simpler formula.
7. **State the type of conclusion clearly.** Distinguish between exact equality, numerical approximation, upper bound, lower bound, and asymptotic notation.

## 12. Self-Check Exercises

**Exercise 1.** Write the definition of \(H_n\) and prove the recurrence relation between \(H_n\) and \(H_{n-1}\).

**Exercise 2.** Use integral comparison to prove:

\[
\ln(n+1)\leq H_n\leq 1+\ln n
\]

**Exercise 3.** An outer loop runs i from 1 to n. An inner loop runs j from i to n with step size i. Determine the number of times the loop body executes and the complexity.

**Exercise 4.** Prove:

\[
\sum_{i=1}^{n}H_i=(n+1)H_n-n
\]

**Exercise 5.** An algorithm performs \(3n/i\) operations at level i, for i from 1 to n. Find the growth order of the total number of operations.

**Exercise 6.** In the coupon collector problem, when k distinct types have already been collected, what is the probability of receiving a new type? Why is the expected total number of draws \(nH_n\)?

**Exercise 7.** How does the sum \(H_n^{(p)}=\sum_{k=1}^{n}1/k^p\) behave differently when p is less than, equal to, and greater than 1?

### Answer Hints

1. \(H_n=\sum_{k=1}^{n}1/k\) and \(H_n=H_{n-1}+1/n\), with \(H_0=0\).
2. Because \(1/x\) decreases on positive x, comparing the areas over intervals \([k,k+1]\) and \([k-1,k]\) with rectangles of height \(1/k\) gives the two integral bounds.
3. For fixed i, j takes i, 2i, ..., \(\lfloor n/i\rfloor i\), so there are \(\lfloor n/i\rfloor\) iterations. The sum is \(\sum_{i=1}^{n}\lfloor n/i\rfloor=\Theta(nH_n)=\Theta(n\log n)\).
4. Swap the summation order: each \(1/j\) appears in the sums \(H_j,H_{j+1},...,H_n\), i.e., \(n-j+1\) times. From there we obtain \((n+1)H_n-n\).
5. The total number of operations is \(3n\sum_{i=1}^{n}1/i=3nH_n=\Theta(n\log n)\).
6. There are \(n-k\) uncollected types out of n total types, so the probability of receiving a new type is \((n-k)/n\). The expected waiting time in that state is \(n/(n-k)\); summing over k from 0 to n-1 gives \(nH_n\).
7. For \(0\leq p<1\), the sum has order \(\Theta(n^{1-p})\); for p = 1, the sum has order \(\Theta(\log n)\); for p > 1, the sum is bounded and approaches a finite limit.

## Conclusion

The harmonic series \(H_n\) is the sum of reciprocals from 1 to n. Even though each term decreases, the sum still grows without bound and has order \(\Theta(\log n)\). Integral bounds give a concise proof; the Euler–Mascheroni constant and asymptotic expansions provide more accurate approximations when needed.

In algorithm analysis, the harmonic series often appears when the iteration count at level i is proportional to \(n/i\), when summing costs across multiple sizes, or when computing expectations of waiting times. Recognizing this form of sum helps turn a complicated count into a familiar conclusion such as \(\Theta(\log n)\) or \(\Theta(n\log n)\), with assumptions and limits clearly stated.
