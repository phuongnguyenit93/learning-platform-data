# Integral bounds for summations in growth analysis

## 1. From discrete sums to area under a curve

In many computer science problems, an accumulated quantity is generated over many discrete steps. For example:

- An algorithm performs \(k^2\) operations at step \(k\).
- A system receives an additional amount of work that varies over time.
- A simulation process accumulates error or cost after each iteration.
- A data structure performs a decreasing number of operations as the remaining size shrinks.

If the cost at step \(k\) is \(f(k)\), the total cost after \(n\) steps is

\[
\boxed{S_n=\sum_{k=1}^{n}f(k).}
\]

When \(n\) is large, computing the sum directly can be lengthy or finding a closed-form formula can be difficult. Single-variable calculus provides a way to estimate the sum using an integral:

\[
\int f(x)\,dx.
\]

The idea is to view the discrete values \(f(1),f(2),\ldots,f(n)\) as heights of rectangles of base length 1. The area under the graph of \(f\) can bound the sum from above or below if the function is monotonic.

The integral does not automatically equal the sum. We need to use monotonicity, determine the proper integration interval, and control the error caused by the endpoints.

## 2. Comparing a sum with an integral when the function is increasing

Suppose \(f:[1,n+1]\to[0,\infty)\) is continuous and non-decreasing. Then:

\[
\boxed{
\int_1^n f(x)\,dx
\le
\sum_{k=1}^{n}f(k)
\le
\int_1^{n+1}f(x)\,dx.
}
\]

These are the two basic bounds for the sum of a non-negative, non-decreasing function.

### 2.1. Explanation using rectangles

For each \(k=2,\ldots,n\), since \(f\) is non-decreasing, on the interval \([k-1,k]\),

\[
f(x)\le f(k).
\]

Therefore,

\[
\int_{k-1}^{k}f(x)\,dx\le f(k).
\]

Summing from \(k=2\) to \(n\):

\[
\int_1^n f(x)\,dx
\le\sum_{k=2}^{n}f(k)
\le S_n.
\]

To obtain the upper bound, on the interval \([k,k+1]\), we have \(f(x)\ge f(k)\). Thus,

\[
f(k)\le\int_k^{k+1}f(x)\,dx.
\]

Summing from \(k=1\) to \(n\):

\[
S_n\le\int_1^{n+1}f(x)\,dx.
\]

Combining the two inequalities yields the formula to be proved.

### 2.2. Example with the sum of integers

Consider

\[
S_n=\sum_{k=1}^{n}k.
\]

Choose \(f(x)=x\), which is non-negative and increasing on \([1,\infty)\). We have

\[
\int_1^n x\,dx
\le S_n\le
\int_1^{n+1}x\,dx.
\]

Evaluating the integrals:

\[
\frac{n^2-1}{2}
\le S_n\le
\frac{(n+1)^2-1}{2}.
\]

Both bounds have growth order \(n^2\), so

\[
\boxed{S_n=\Theta(n^2).}
\]

We know the exact formula is \(S_n=n(n+1)/2\), yet the integral comparison is already sufficient to determine the growth order without needing to find the closed-form formula.

## 3. Comparing a sum with an integral when the function is decreasing

Suppose \(f:[1,\infty)\to(0,\infty)\) is continuous and non-increasing. Then, for every \(n\ge1\),

\[
\boxed{
\int_1^{n+1}f(x)\,dx
\le
\sum_{k=1}^{n}f(k)
\le
f(1)+\int_1^n f(x)\,dx.
}
\]

This is the form commonly used when the terms decrease, such as \(1/k\), \(1/k^2\), or \(1/k^p\).

### 3.1. Proof of the two bounds

Since \(f\) is non-increasing, on the interval \([k,k+1]\) we have \(f(x)\le f(k)\). It follows that

\[
\int_k^{k+1}f(x)\,dx\le f(k).
\]

Summing from \(k=1\) to \(n\):

\[
\int_1^{n+1}f(x)\,dx\le S_n.
\]

On the other hand, on the interval \([k-1,k]\), for \(k\ge2\), we have \(f(x)\ge f(k)\). Therefore,

\[
f(k)\le\int_{k-1}^{k}f(x)\,dx.
\]

Summing from \(k=2\) to \(n\), then adding the term \(f(1)\):

\[
S_n\le f(1)+\int_1^n f(x)\,dx.
\]

These two bounds allow estimating the sum without adding term by term.

### 3.2. Example with the harmonic sum

Consider the harmonic sum

\[
H_n=\sum_{k=1}^{n}\frac1k.
\]

The function \(f(x)=1/x\) is positive, continuous, and decreasing on \([1,\infty)\). Applying the two bounds:

\[
\int_1^{n+1}\frac1x\,dx
\le H_n
\le
1+\int_1^n\frac1x\,dx.
\]

Hence,

\[
\boxed{
\ln(n+1)\le H_n\le1+\ln n.
}
\]

The two bounds have the same growth order, so

\[
\boxed{H_n=\Theta(\log n).}
\]

Here \(\ln\) is the natural logarithm. In complexity analysis, \(\log n\) is often used without fixing a base because bases greater than 1 differ only by a constant factor.

## 4. Testing convergence of a series using an integral

The comparison method is also used to decide whether an infinite series

\[
\sum_{k=1}^{\infty}a_k
\]

converges or diverges.

**Integral test theorem.** Suppose \(f(x)\) is continuous, positive, and non-increasing on \([1,\infty)\), and \(a_k=f(k)\). Then:

\[
\boxed{
\sum_{k=1}^{\infty}f(k)
\text{ converges}
\iff
\int_1^\infty f(x)\,dx
\text{ converges}.
}
\]

The two expressions may have different values, but they converge together or diverge together.

### 4.1. The p-series

Consider the series

\[
\sum_{k=1}^{\infty}\frac1{k^p},
\qquad p>0.
\]

The function \(f(x)=x^{-p}\) is positive, continuous, and decreasing on \([1,\infty)\). We examine the improper integral:

\[
\int_1^\infty x^{-p}\,dx.
\]

If \(p\ne1\), the integral over a finite interval is

\[
\int_1^b x^{-p}\,dx
=\frac{b^{1-p}-1}{1-p}.
\]

- If \(p>1\), \(b^{1-p}\to0\), so the integral converges with value \(1/(p-1)\).
- If \(0<p<1\), \(b^{1-p}\to\infty\), so the integral diverges.
- If \(p=1\), the integral equals \(\ln b\), approaching infinity.

Therefore,

\[
\boxed{
\sum_{k=1}^{\infty}\frac1{k^p}
\begin{cases}
\text{converges},&p>1,\\
\text{diverges},&0<p\le1.
\end{cases}
}
\]

This result is very useful when evaluating sums of errors, costs, or contributions that decrease with the index.

### 4.2. Estimating the tail of a convergent series

If \(f\) is positive, continuous, and decreasing, and the series \(\sum f(k)\) converges, the tail after \(n\) terms is

\[
R_n=\sum_{k=n+1}^{\infty}f(k).
\]

We have the bounds:

\[
\boxed{
\int_{n+1}^{\infty}f(x)\,dx
\le R_n
\le
\int_n^{\infty}f(x)\,dx.
}
\]

For example, with \(f(x)=1/x^2\),

\[
\frac1{n+1}
\le
\sum_{k=n+1}^{\infty}\frac1{k^2}
\le
\frac1n.
\]

Thus, the tail is of order \(O(1/n)\). This result helps determine how many terms must be taken so that the remaining error is smaller than a given threshold.

## 5. Estimating power sums

A form of summation that appears frequently in algorithm analysis is

\[
S_n=\sum_{k=1}^{n}k^p,
\qquad p\ge0.
\]

Because \(f(x)=x^p\) is non-decreasing on \([1,\infty)\), we have

\[
\int_1^n x^p\,dx
\le S_n
\le\int_1^{n+1}x^p\,dx.
\]

For \(p\ge0\),

\[
\int_1^n x^p\,dx
=\frac{n^{p+1}-1}{p+1}.
\]

Similarly, the integral in the upper bound has order \((n+1)^{p+1}\). Because the two bounds have the same growth order,

\[
\boxed{
\sum_{k=1}^{n}k^p=\Theta(n^{p+1})
\qquad(p\ge0).
}
\]

Some common cases:

| Sum | Growth order |
|---|---|
| \(\sum_{k=1}^{n}1\) | \(\Theta(n)\) |
| \(\sum_{k=1}^{n}k\) | \(\Theta(n^2)\) |
| \(\sum_{k=1}^{n}k^2\) | \(\Theta(n^3)\) |
| \(\sum_{k=1}^{n}k^3\) | \(\Theta(n^4)\) |
| \(\sum_{k=1}^{n}\sqrt{k}\) | \(\Theta(n^{3/2})\) |

The exact formula may be useful in certain problems, yet for comparing algorithm performance, the \(\Theta\) order is usually the needed information.

## 6. Estimating logarithmic and factorial sums

Consider the sum

\[
S_n=\sum_{k=1}^{n}\ln k.
\]

Since \(\ln x\) is non-decreasing on \([1,\infty)\), we have

\[
\int_1^n\ln x\,dx
\le S_n
\le\int_1^{n+1}\ln x\,dx.
\]

Antiderivative:

\[
\int\ln x\,dx=x\ln x-x+C.
\]

The lower bound is

\[
\int_1^n\ln x\,dx
=n\ln n-n+1.
\]

The upper bound is

\[
\int_1^{n+1}\ln x\,dx
=(n+1)\ln(n+1)-(n+1)+1.
\]

The two bounds differ by a quantity of order \(O(\log n)\), so

\[
\boxed{
\sum_{k=1}^{n}\ln k
=n\ln n-n+O(\log n).
}
\]

Since \(\sum_{k=1}^{n}\ln k=\ln(n!)\), we deduce

\[
\ln(n!)=n\ln n-n+O(\log n).
\]

Taking the exponential gives an approximate interpretation of scale:

\[
n!\approx \left(\frac ne\right)^n
\]

at the exponential scale; the full Stirling formula also includes the factor \(\sqrt{2\pi n}\). In many growth comparisons, the logarithmic form is already enough to see that the factorial grows very fast.

## 7. Geometric sums and exponential growth

Another frequently encountered sum is

\[
G_n=\sum_{k=0}^{n}r^k.
\]

For \(r\ne1\),

\[
\boxed{
G_n=\frac{r^{n+1}-1}{r-1}.
}
\]

If \(r>1\), the last term dominates the sum and

\[
G_n=\Theta(r^n).
\]

If \(0<r<1\), the sum is bounded above by the infinite geometric series:

\[
G_n\le\frac1{1-r}.
\]

Hence \(G_n=\Theta(1)\).

To relate this to an integral, one can consider \(f(x)=r^x\). For \(r>1\), the function is increasing; upper and lower integral bounds show that the sum has the same order \(r^n\). However, for geometric sums, the exact formula is usually simpler than using integrals.

For example, if a process doubles the amount of work after each round, the total work over \(n\) rounds is

\[
1+2+4+\cdots+2^n=2^{n+1}-1=\Theta(2^n).
\]

This is exponential growth, faster than any fixed polynomial \(n^p\) when \(n\) is sufficiently large.

## 8. Using integrals to analyze total algorithm cost

Suppose an algorithm performs \(f(k)\) operations in iteration \(k\). The total number of operations after \(n\) iterations is

\[
T(n)=\sum_{k=1}^{n}f(k).
\]

Integrals help determine the growth order of \(T(n)\), especially when \(f\) is monotonic and has a simple antiderivative.

### 8.1. Cost per iteration grows linearly

If iteration \(k\) performs roughly \(k\) operations, we have

\[
T(n)=\sum_{k=1}^{n}k.
\]

Using the integral of \(f(x)=x\):

\[
T(n)=\Theta\left(\int_1^n x\,dx\right)
=\Theta(n^2).
\]

Therefore, the algorithm has quadratic total cost.

### 8.2. Cost per iteration grows quadratically

If iteration \(k\) performs roughly \(k^2\) operations:

\[
T(n)=\sum_{k=1}^{n}k^2.
\]

The integral gives

\[
T(n)=\Theta\left(\int_1^n x^2\,dx\right)
=\Theta(n^3).
\]

An outer loop of \(n\) iterations, with an inner loop whose cost grows with the outer index, can produce a cubic total cost.

### 8.3. Cost per iteration decreases inversely

If the cost at iteration \(k\) is proportional to \(1/k\), the total cost is

\[
T(n)=\sum_{k=1}^{n}\frac1k
=\Theta(\ln n).
\]

The sum grows more slowly than linear, even though each iteration still has a positive cost.

### 8.4. Quick reference table

| Cost at step \(k\) | Sum over \(n\) steps | Growth order |
|---|---|---|
| \(1\) | \(\sum 1\) | \(\Theta(n)\) |
| \(k\) | \(\sum k\) | \(\Theta(n^2)\) |
| \(k^2\) | \(\sum k^2\) | \(\Theta(n^3)\) |
| \(k^p,\ p\ge0\) | \(\sum k^p\) | \(\Theta(n^{p+1})\) |
| \(1/k\) | \(\sum 1/k\) | \(\Theta(\log n)\) |
| \(1/k^p,\ p>1\) | \(\sum 1/k^p\) | \(\Theta(1)\) |
| \(r^k,\ r>1\) | \(\sum r^k\) | \(\Theta(r^n)\) |

The results above assume the cost is indeed proportional to the expression in the first column, ignoring constant positive factors.

## 9. Connection to Riemann sums

Comparing a sum to an integral also has a foundation in Riemann sums. If \(f\) is continuous on the interval \([a,b]\), divide the interval into \(n\) equal subintervals of width

\[
\Delta x=\frac{b-a}{n}.
\]

Choosing a sample point \(x_k\) in each subinterval, we have

\[
\boxed{
\int_a^b f(x)\,dx
=
\lim_{n\to\infty}
\sum_{k=1}^{n}f(x_k)\Delta x.
}
\]

A Riemann sum is the sum of areas of rectangles; as the width \(\Delta x\) becomes smaller, the sum approaches the area under the graph.

In discrete growth problems, the sum \(\sum f(k)\) usually has each rectangle's base equal to 1. The monotonic bounds in earlier sections are a way of controlling the error between the rectangle sum and the integral area.

If a grid step \(h\) different from 1 is used, the factor \(h\) must be kept:

\[
h\sum_k f(x_k)\approx\int f(x)\,dx.
\]

Forgetting this factor can distort the scale of the approximation.

## 10. When is integral comparison useful?

This method is especially useful when:

- The function \(f\) is non-negative and monotonic on the domain under consideration.
- The integral of \(f\) is easier to compute than the discrete sum.
- The goal is to find the growth order \(O\), \(\Omega\), or \(\Theta\), rather than an exact formula.
- One needs to prove whether a positive series converges or diverges.
- One needs to bound the error of the series tail.

However, there are situations requiring caution:

- If \(f\) oscillates strongly and is not monotonic, the simple bounds no longer apply directly.
- If the function has discontinuities or is infinite at an endpoint, improper integrability must be checked.
- If the sum starts at \(k=0\) instead of \(k=1\), the initial term and the domain of the function must be handled separately.
- If a very accurate approximation is needed, the two integral bounds may be too wide; the Euler–Maclaurin expansion or another approximation method may be required.
- For signed sums, one cannot directly apply the integral test theorem for positive decreasing functions without first handling the signs or absolute convergence.

## 11. Procedure for estimating a sum using an integral

When encountering a sum depending on \(n\), one can follow these steps:

1. Clearly write the sum \(S_n=\sum_{k=a}^{n}f(k)\) and the domain of \(f\).
2. Check whether \(f\) is non-negative, continuous, and monotonic on the domain under consideration.
3. Choose the appropriate bounds:
   - Non-decreasing function: \(\int_1^n f\le S_n\le\int_1^{n+1}f\).
   - Positive non-increasing function: \(\int_1^{n+1}f\le S_n\le f(1)+\int_1^n f\).
4. Compute the antiderivative and substitute the exact limits.
5. Simplify the two bounds, dropping lower-order terms when only the growth order is needed.
6. Compare the orders of the lower bound and upper bound:
   - If same order, conclude \(\Theta\).
   - If only an upper bound is available, conclude \(O\).
   - If only a lower bound is available, conclude \(\Omega\).
7. For infinite series, use the integral test to conclude convergence or divergence; if needed, estimate the tail.
8. Interpret the result in terms of the problem: total operations, total error, total load, or total number of events.

One should not skip the monotonicity condition merely because the graph appears increasing or decreasing. In a proof, the condition must be stated clearly and must hold on the entire integration domain being used.

## 12. Common misconceptions

- **Treating the sum as equal to the integral:** a discrete sum and a continuous integral are two different quantities; inequalities or limits are needed to relate them.
- **Changing integration limits incorrectly:** shifting the limit from \(n\) to \(n+1\) plays a role in the upper and lower bounds.
- **Using the wrong monotonicity formula:** increasing functions and decreasing functions have different inequality directions.
- **Forgetting the first term:** for decreasing functions, the upper bound includes an extra \(f(1)\).
- **Concluding convergence merely because terms go to 0:** the condition \(a_k\to0\) is necessary but not sufficient for a series to converge; the harmonic series is a counterexample.
- **Confusing \(O\) with \(\Theta\):** an upper bound alone is not enough to conclude the same order; a lower bound of the same order is also needed.
- **Using the integral test for non-decreasing or sign-changing functions:** the theorem requires a positive, continuous, and non-increasing function on the domain under consideration.
- **Omitting the grid step factor:** in Riemann sums, \(\Delta x\) must be kept when the subinterval width is not equal to 1.

## 13. Self-check exercises

**Exercise 1.** Use an integral to prove

\[
\sum_{k=1}^{n}k^2=\Theta(n^3).
\]

**Exercise 2.** Use integral bounds to prove

\[
\ln(n+1)\le
\sum_{k=1}^{n}\frac1k
\le1+\ln n.
\]

From this, deduce the growth order of the harmonic sum.

**Exercise 3.** Use the integral test to determine the values of \(p>0\) such that the series

\[
\sum_{k=1}^{\infty}\frac1{k^p}
\]

converges.

**Exercise 4.** An algorithm performs \(3k+2\) operations in iteration \(k\). Write the total cost after \(n\) iterations and determine the growth order using integral comparison.

**Exercise 5.** Given \(R_n=\sum_{k=n+1}^{\infty}1/k^2\). Use integral bounds to find an interval containing \(R_n\).

**Exercise 6.** Why is the condition \(a_k\to0\) not sufficient to conclude that \(\sum a_k\) converges? Use the harmonic sum to illustrate.

**Exercise 7.** If \(f\) is not monotonic on the interval under consideration, can we immediately apply the sum–integral bounds in this lesson? State a possible way to handle this.

**Check answers:**

- Exercise 1: The function \(f(x)=x^2\) is non-negative and increasing. Therefore,

\[
\int_1^n x^2\,dx
\le\sum_{k=1}^{n}k^2
\le\int_1^{n+1}x^2\,dx.
\]

It follows that

\[
\frac{n^3-1}{3}
\le\sum_{k=1}^{n}k^2
\le\frac{(n+1)^3-1}{3}.
\]

Both bounds have order \(n^3\), so the sum is \(\Theta(n^3)\).

- Exercise 2: The function \(1/x\) is positive, continuous, and decreasing. The bound formula for decreasing functions gives

\[
\int_1^{n+1}\frac{dx}{x}
\le H_n
\le1+\int_1^n\frac{dx}{x}.
\]

Evaluating the integrals yields \(\ln(n+1)\le H_n\le1+\ln n\), so \(H_n=\Theta(\log n)\).

- Exercise 3: The integral \(\int_1^\infty x^{-p}dx\) converges if and only if \(p>1\). Therefore the series converges when \(p>1\), and diverges when \(0<p\le1\).

- Exercise 4:

\[
T(n)=\sum_{k=1}^{n}(3k+2)
=3\sum_{k=1}^{n}k+2n.
\]

From \(\sum k=\Theta(n^2)\), we deduce \(T(n)=\Theta(n^2)\). One can use the integral of \(3x+2\) to obtain the same order.

- Exercise 5: The function \(1/x^2\) is positive and decreasing, so

\[
\boxed{
\frac1{n+1}
\le R_n
\le\frac1n.
}
\]

- Exercise 6: \(a_k\to0\) only states that individual terms become small; it does not control the accumulated sum. With \(a_k=1/k\), the terms go to 0 yet the harmonic sum grows like \(\log n\), so the series diverges.

- Exercise 7: One cannot directly apply the monotonic bounds stated above. One can split the domain into intervals where the function is monotonic and find separate bounds for each interval, or use other techniques such as Riemann sums and appropriate error bounds.

Estimating sums using integrals transforms a discrete accumulation problem into a continuous area problem. When the function is non-negative and monotonic, integral bounds make it possible to prove growth orders, determine convergence of series, and control error tails. This is a useful tool for analyzing the total cost of algorithms and cumulative processes in computer science.
