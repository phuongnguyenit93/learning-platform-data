# Harmonic sums and bounding techniques

In algorithm analysis, many loops do not perform the same number of operations on every iteration. One iteration may perform only one operation, while another performs about \(n/2\), \(n/3\), or \(n/k\) operations. When summing the costs of the iterations, we often encounter the sum:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
=\sum_{k=1}^{n}\frac1k
\]

This is the **\(n\)-th harmonic number**. The harmonic sum grows slower than any positive power function, yet still grows without bound. The most important bound is:

\[
\boxed{\ln(n+1)\le H_n\le 1+\ln n}
\qquad(n\ge1)
\]

Therefore:

\[
H_n=\Theta(\log n)
\]

This lesson explains how to construct bounds for the harmonic sum using integral comparison, how to prove the harmonic sum diverges, how to tighten the bounds using Euler's constant, and how to use the result to analyze algorithms. This is a foundational mathematical tool of the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, helping turn a multi-term sum into comparable growth bounds.

## 1. Summation notation and harmonic numbers

For a sequence \(a_1,a_2,\ldots,a_n\), the notation:

\[
\sum_{k=1}^{n}a_k
\]

means:

\[
a_1+a_2+\cdots+a_n
\]

The index \(k\) is the running variable, 1 is the lower bound, and \(n\) is the upper bound. Example:

\[
\sum_{k=1}^{4}\frac1k
=1+\frac12+\frac13+\frac14
=\frac{25}{12}
\]

The \(n\)-th harmonic number is defined as:

\[
H_n=\sum_{k=1}^{n}\frac1k,\qquad n\ge1
\]

Sometimes \(H_0=0\) is additionally defined for convenience when writing recurrence formulas. By definition:

\[
H_n=H_{n-1}+\frac1n
\]

with \(H_0=0\).

A few initial values:

| \(n\) | \(H_n\) |
|---:|---:|
| 1 | \(1\) |
| 2 | \(3/2=1.5\) |
| 3 | \(11/6\approx1.8333\) |
| 4 | \(25/12\approx2.0833\) |
| 5 | \(137/60\approx2.2833\) |
| 10 | \(\approx2.9290\) |

The terms \(1/k\) decrease as \(k\) increases, yet the sum still increases because every term is positive. What needs to be determined is how fast the sum grows.

## 2. Comparing the sum with the area under a curve

The main tool for bounding \(H_n\) is the function:

\[
f(x)=\frac1x,\qquad x\ge1
\]

This function is positive and decreasing. Decreasingness allows comparing each term \(1/k\) with the area of a rectangle or an integral over a unit interval.

On the interval \([k,k+1]\), we have \(1/x\le1/k\). Therefore:

\[
\int_k^{k+1}\frac{1}{x}\,dx\le\frac1k
\]

Summing from \(k=1\) to \(n\):

\[
\int_1^{n+1}\frac1x\,dx
\le\sum_{k=1}^{n}\frac1k
\]

It follows that:

\[
\boxed{\ln(n+1)\le H_n}
\]

This is the lower bound of the harmonic sum.

To obtain an upper bound, consider the interval \([k-1,k]\) for \(k\ge2\). On this interval \(1/x\ge1/k\), so:

\[
\frac1k\le\int_{k-1}^{k}\frac1x\,dx
\]

Summing from \(k=2\) to \(n\):

\[
\sum_{k=2}^{n}\frac1k
\le\int_1^n\frac1x\,dx
\]

Adding the first term equal to 1:

\[
H_n
=1+\sum_{k=2}^{n}\frac1k
\le1+\int_1^n\frac1x\,dx
\]

It follows that:

\[
\boxed{H_n\le1+\ln n}
\]

Combining both sides, for all \(n\ge1\):

\[
\boxed{\ln(n+1)\le H_n\le1+\ln n}
\]

Here \(\ln\) is the natural logarithm, i.e., logarithm base \(e\).

### 2.1. Why does integral comparison work?

Each term \(1/k\) can be viewed as the height of a rectangle of width 1. Because \(1/x\) decreases:

- The rectangle on \([k,k+1]\) has height \(1/k\), so it lies above the curve.
- The rectangle on \([k-1,k]\) has height \(1/k\), so it lies below the curve.

Summing the areas of the rectangles yields the two inequalities. This method does not require computing every term exactly; it only requires knowing that the corresponding continuous function is positive and monotonic.

### 2.2. The case \(n=1\)

When \(n=1\), the sum is just \(H_1=1\). The two bounds become:

\[
\ln2\le1\le1+\ln1
\]

and both hold. The upper bound also holds because \(\ln1=0\).

## 3. Concluding the growth rate

From the integral inequality:

\[
\ln(n+1)\le H_n\le1+\ln n
\]

We can conclude \(H_n=\Theta(\log n)\).

To see this, for \(n\ge2\):

\[
\ln(n+1)\ge\ln n
\]

so:

\[
\ln n\le H_n\le1+\ln n
\]

Since \(\ln n\ge\ln2\), the constant 1 can be bounded by a fixed multiple of \(\ln n\). Thus there exist positive constants \(c_1,c_2\) such that:

\[
c_1\ln n\le H_n\le c_2\ln n
\]

for all sufficiently large \(n\). This is precisely the definition of:

\[
H_n=\Theta(\ln n)=\Theta(\log n)
\]

The base of the logarithm does not affect the \(\Theta\) class, because for \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}
\]

Two logarithmic functions differ only by a multiplicative constant.

## 4. Another way to construct bounds: grouping into power-of-2 blocks

Integral comparison usually gives the cleanest bounds, but splitting the sum into blocks of doubling size is another intuitive way. This method is useful when there is no easy-to-compute antiderivative or when wanting to prove the growth rate directly.

Split the indices into blocks:

\[
[1],\ [2,3],\ [4,7],\ [8,15],\ldots
\]

The \(j\)-th block, starting at \(2^j\), has at most \(2^j\) terms. Each term in that block is at most \(1/2^j\). Thus the sum of each block does not exceed 1:

\[
\sum_{k=2^j}^{2^{j+1}-1}\frac1k
\le 2^j\cdot\frac1{2^j}=1
\]

If \(m=\lfloor\log_2 n\rfloor\), the blocks from \(j=0\) to \(j=m\) cover indices from 1 to \(n\), with the last block possibly only partially filled. There are \(m+1\) blocks, each with a sum not exceeding 1. Therefore:

\[
\boxed{H_n\le1+\lfloor\log_2 n\rfloor}
\]

This is an upper bound sufficient to conclude \(H_n=O(\log n)\).

We can also obtain a lower bound by considering complete blocks. In the block:

\[
2^j\le k\le2^{j+1}-1
\]

there are \(2^j\) terms and each term is at least \(1/2^{j+1}\). The block sum is at least:

\[
2^j\cdot\frac1{2^{j+1}}=\frac12
\]

Because the number of complete blocks grows as \(\log_2 n\), the sum \(H_n\) has a lower bound proportional to \(\log n\). The block-splitting method therefore also proves:

\[
H_n=\Theta(\log n)
\]

The core idea of block splitting is that each block has twice as many elements as the previous one, while the magnitude of each term decreases proportionally. The sum of each block therefore remains at a constant level.

## 5. Divergence of the harmonic sum

A sequence of partial sums \(H_n\) is said to diverge to infinity if it grows without bound as \(n\) increases.

From the lower bound already proved:

\[
H_n\ge\ln(n+1)
\]

And since:

\[
\lim_{n\to\infty}\ln(n+1)=+\infty
\]

it follows that:

\[
\boxed{\lim_{n\to\infty}H_n=+\infty}
\]

Therefore the harmonic series:

\[
\sum_{k=1}^{\infty}\frac1k
\]

diverges.

This is noteworthy because the term \(1/k\) approaches 0 as \(k\to\infty\), yet the infinite sum still does not converge. The condition that terms approach 0 is a necessary condition for a series to converge, not a sufficient condition.

### 5.1. Proof of divergence by grouping terms

One can prove this without integrals by grouping the terms:

\[
\begin{aligned}
H_{2^m}
&=1+\frac12\\
&\quad+\left(\frac13+\frac14\right)\\
&\quad+\left(\frac15+\cdots+\frac18\right)\\
&\quad+\cdots\\
&\quad+\left(
\frac1{2^{m-1}+1}+\cdots+\frac1{2^m}
\right)
\end{aligned}
\]

The \(j\)-th block, from \(2^{j-1}+1\) to \(2^j\), has \(2^{j-1}\) terms. Each term is no smaller than \(1/2^j\), so the block sum is at least:

\[
2^{j-1}\cdot\frac1{2^j}=\frac12
\]

There are \(m\) blocks after the first term, so:

\[
H_{2^m}\ge1+\frac m2
\]

As \(m\to\infty\), the right-hand side approaches infinity. Hence the harmonic sum diverges.

This proof shows that simply grouping terms into intervals of doubling length reveals the unbounded growth.

## 6. Bounds for a segment of the harmonic sum

In many problems, the sum does not start from 1 but from an index \(m\). Let:

\[
S_{m,n}=\sum_{k=m}^{n}\frac1k,\qquad 1\le m\le n
\]

We apply the same integral comparison.

With the decreasing function \(1/x\):

\[
\int_m^{n+1}\frac1x\,dx
\le\sum_{k=m}^{n}\frac1k
\]

and:

\[
\sum_{k=m}^{n}\frac1k
\le\frac1m+\int_m^n\frac1x\,dx
\]

It follows that:

\[
\boxed{
\ln\frac{n+1}{m}
\le
\sum_{k=m}^{n}\frac1k
\le
\frac1m+\ln\frac nm
}
\]

In particular, if \(m\) and \(n\) have a fixed ratio, this bound describes the sum in terms of the logarithm of the ratio of the two endpoints.

For example:

\[
\sum_{k=n}^{2n}\frac1k
\]

has lower bound:

\[
\ln\frac{2n+1}{n}>\ln2
\]

and upper bound:

\[
\frac1n+\ln2
\]

Therefore the sum above lies between two positive constants as \(n\) increases. It has order \(\Theta(1)\), even though it has about \(n+1\) terms. Each term only has magnitude approximately \(1/n\), so the sum does not grow like \(n\).

## 7. Tighter approximation using the Euler–Mascheroni constant

Integral bounds are enough to determine the \(\Theta(\log n)\) class. If a tighter approximation is needed, we use the Euler–Mascheroni constant:

\[
\gamma=\lim_{n\to\infty}(H_n-\ln n)
\]

This limit exists. To see that, let:

\[
a_n=H_n-\ln n
\]

We have:

\[
\begin{aligned}
a_n-a_{n+1}
&=\ln\left(1+\frac1n\right)-\frac1{n+1}
\end{aligned}
\]

Because:

\[
\ln\left(1+\frac1n\right)
=\int_n^{n+1}\frac1x\,dx
>\frac1{n+1}
\]

we have \(a_n>a_{n+1}\): the sequence strictly decreases.

On the other hand, the integral lower bound gives:

\[
a_n=H_n-\ln n
\ge\ln(n+1)-\ln n
=\ln\left(1+\frac1n\right)>0
\]

The sequence \(a_n\) decreases and is bounded below by 0, so it converges. Its limit is denoted \(\gamma\).

This constant has approximate value:

\[
\gamma\approx0.57721
\]

We can also construct an error bound. Because \(\ln(1+1/k)<1/k\):

\[
\begin{aligned}
0<a_k-a_{k+1}
&=\ln\left(1+\frac1k\right)-\frac1{k+1}\\
&<\frac1k-\frac1{k+1}\\
&=\frac1{k(k+1)}
\end{aligned}
\]

Summing from \(k=n\) to infinity, the right-hand side is a telescoping sum:

\[
\sum_{k=n}^{\infty}\frac1{k(k+1)}
=\frac1n
\]

It follows that:

\[
0<a_n-\gamma<\frac1n
\]

or:

\[
\boxed{
\ln n+\gamma
<
H_n
<
\ln n+\gamma+\frac1n
}
\]

Therefore:

\[
H_n=\ln n+\gamma+O\left(\frac1n\right)
\]

This is a tighter approximation than the bound \( \ln(n+1)\le H_n\le1+\ln n \). In asymptotic complexity analysis, the term \(\gamma\) and error \(O(1/n)\) usually do not change the \(\Theta(\log n)\) class, but they are useful when needing to estimate specific operation counts.

## 8. Generalized harmonic sums

An extension is the harmonic sum of order \(p\):

\[
H_n^{(p)}=\sum_{k=1}^{n}\frac1{k^p}
\]

with \(p>0\). We continue using the decreasing function \(f(x)=1/x^p\) and integral comparison:

\[
\int_1^{n+1}\frac1{x^p}\,dx
\le H_n^{(p)}
\le
1+\int_1^n\frac1{x^p}\,dx
\]

If \(p=1\), we return to the harmonic sum and get growth rate \(\Theta(\log n)\).

If \(0<p<1\), the integral has value:

\[
\int_1^n x^{-p}\,dx
=\frac{n^{1-p}-1}{1-p}
\]

Therefore:

\[
H_n^{(p)}=\Theta(n^{1-p})
\]

If \(p>1\), the integral:

\[
\int_1^\infty x^{-p}\,dx=\frac1{p-1}
\]

is finite. Since the partial sums increase and are bounded above, the series:

\[
\sum_{k=1}^{\infty}\frac1{k^p}
\]

converges. The case \(p=1\) is the boundary: the harmonic sum diverges, while for every \(p>1\) the series converges.

Summary table:

| Value of \(p\) | Growth of \(H_n^{(p)}\) | Behavior as \(n\to\infty\) |
|---|---|---|
| \(0<p<1\) | \(\Theta(n^{1-p})\) | Grows without bound |
| \(p=1\) | \(\Theta(\log n)\) | Grows without bound |
| \(p>1\) | \(\Theta(1)\) | Converges to a finite limit |

For \(p>1\), the limit is denoted by the Riemann zeta function at \(p\):

\[
\zeta(p)=\sum_{k=1}^{\infty}\frac1{k^p}
\]

One does not need to compute the exact value of \(\zeta(p)\) to conclude the series converges; integral comparison is enough.

## 9. Application: analyzing loops stepping by multiples

Consider the pseudocode:

~~~text
count = 0
for i = 1 to n:
    for j = i; j <= n; j = j + i:
        count = count + 1
~~~

The outer loop picks \(i\) from 1 to \(n\). For a fixed value of \(i\), the inner loop takes values:

\[
i,2i,3i,\ldots,\left\lfloor\frac ni\right\rfloor i
\]

Therefore the number of iterations of the inner loop is:

\[
\left\lfloor\frac ni\right\rfloor
\]

The total number of times the counter-increment statement executes is:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
\]

Using the inequality:

\[
\frac{x}{2}\le\lfloor x\rfloor\le x
\qquad(x\ge1)
\]

The lower inequality holds because if \(1\le x<2\) then \(\lfloor x\rfloor=1\ge x/2\); if \(x\ge2\) then \(\lfloor x\rfloor\ge x-1\ge x/2\). The upper inequality is a basic property of the floor function.

we have:

\[
\frac{n}{2i}
\le
\left\lfloor\frac ni\right\rfloor
\le
\frac ni
\]

Summing over \(i=1,\ldots,n\):

\[
\frac n2\sum_{i=1}^{n}\frac1i
\le T(n)\le
n\sum_{i=1}^{n}\frac1i
\]

Therefore:

\[
\frac n2 H_n\le T(n)\le nH_n
\]

And since \(H_n=\Theta(\log n)\), it follows that:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

This example shows that the harmonic sum arises naturally when the inner loop iteration count is proportional to \(n/i\). If one merely looks at the outer and inner loops as two nested loops, one might wrongly conclude \(O(n^2)\). One must count the actual iterations for each value of \(i\) and sum them up.

## 10. How to construct bounds for a sum in algorithm analysis

When encountering a sum close in form to a harmonic sum, follow these steps:

1. **Write the sum in sigma notation:** identify the exact starting index, ending index, and general term.
2. **Identify a comparison function:** check whether the term can be written as or bounded by \(f(k)\), usually a positive and decreasing function.
3. **Choose an interval splitting:** use unit intervals for integral comparison, or power-of-2 blocks for a grouping proof.
4. **Construct a lower bound:** find a smaller sum or an integral lying below the sum under consideration.
5. **Construct an upper bound:** find a larger sum or an integral lying above the sum under consideration.
6. **Evaluate the comparison integral or sum:** reduce the result to a familiar function such as \(\ln n\), \(n^\alpha\), or a constant.
7. **Compare both sides:** if both bounds have the same growth order, conclude \(\Theta\).
8. **Preserve the index domain:** check the first term, last term, and cases \(n=1\) or \(n=0\).

For example, with the sum:

\[
S(n)=\sum_{k=1}^{n}\frac{3}{2k+1}
\]

We can compare with \(1/k\). For \(k\ge1\):

\[
\frac{1}{k+1}\le\frac{3}{2k+1}\le\frac{3}{2k}
\]

Therefore:

\[
\sum_{k=1}^{n}\frac1{k+1}
\le S(n)\le
\frac32H_n
\]

The left-hand side is \(H_{n+1}-1\), which has order \(\Theta(\log n)\); the right-hand side also has order \(\Theta(\log n)\). It follows that:

\[
S(n)=\Theta(\log n)
\]

The comparison technique does not require the sum to be identical to \(H_n\). It only requires finding two sums whose bounds have the same growth order.

## 11. Distinguishing upper bounds, lower bounds, and asymptotic bounds

When presenting results, one must state clearly which type of bound is being proved.

- \(H_n\le1+\ln n\) is a concrete upper bound.
- \(H_n\ge\ln(n+1)\) is a concrete lower bound.
- \(H_n=O(\log n)\) states that \(H_n\) does not grow faster than a constant multiple of the logarithm for sufficiently large \(n\).
- \(H_n=\Omega(\log n)\) states that \(H_n\) grows at least as fast as a constant multiple of the logarithm.
- \(H_n=\Theta(\log n)\) combines both sides.

One should not use \(O(\log n)\) in place of an exact equality. Big-O notation describes an asymptotic bound; it does not say \(H_n\) equals \(\log n\).

One must also distinguish:

\[
H_n=\Theta(\log n)
\]

from:

\[
H_n\approx\ln n+\gamma
\]

The first expression describes the growth class; the second is an approximation with smaller error and contains the Euler–Mascheroni constant.

## 12. Common mistakes

1. **Assuming the sum converges if terms approach 0:** \(1/k\to0\), yet the harmonic series still diverges.
2. **Confusing the harmonic sum with a geometric sum:** the terms \(1/k\) do not have a fixed common ratio.
3. **Reversing integral inequality directions:** the function \(1/x\) decreases, so one must identify clearly whether rectangles lie above or below the curve.
4. **Omitting the first term:** the upper bound \(H_n\le1+\ln n\) requires separating out the term \(1\).
5. **Using logarithms without stating the base:** integral proofs use \(\ln\); in the \(\Theta\) class, the base can be changed because it only differs by a constant.
6. **Concluding \(\Theta\) from one side:** an upper bound alone gives \(O\), a lower bound alone gives \(\Omega\); both are needed to conclude \(\Theta\).
7. **Ignoring the floor function in iteration counts:** an integer iteration count is usually \(\lfloor n/i\rfloor\), not exact \(n/i\).
8. **Confusing an asymptotic bound with the exact value:** \(H_n\) does not equal \(\ln n\), but includes an additional constant and error term.
9. **Failing to check the domain of applicability:** the bounds stated here use \(n\ge1\); if \(H_0\) is used, a separate convention must be followed.

## 13. Self-check exercises

**Exercise 1.** Use integral bounds to prove:

\[
\ln(n+1)\le H_n\le1+\ln n
\]

**Hint:** consider \(f(x)=1/x\), then compare \(1/k\) with the integrals on \([k,k+1]\) and \([k-1,k]\).

**Exercise 2.** Prove:

\[
\sum_{k=1}^{n}\frac1{2k}
=\frac12H_n
\]

From that, determine the growth order of the sum.

**Answer:** the sum equals \(\frac12H_n\), so it has order \(\Theta(\log n)\).

**Exercise 3.** Determine the growth order of:

\[
S(n)=\sum_{k=1}^{n}\frac1{k+3}
\]

**Hint:** rewrite the sum as \(H_{n+3}-H_3\). Removing or adding a finite number of terms does not change the \(\Theta(\log n)\) order.

**Exercise 4.** An algorithm performs \(\lfloor n/i\rfloor\) operations on the \(i\)-th iteration, for \(i=1,\ldots,n\). Determine the total number of operations.

**Answer:** the sum is \(\sum_{i=1}^{n}\lfloor n/i\rfloor\). Using \(\frac{n}{2i}\le\lfloor n/i\rfloor\le n/i\), it follows that the sum has order \(\Theta(n\log n)\).

## Conclusion

The harmonic number:

\[
H_n=\sum_{k=1}^{n}\frac1k
\]

is a fundamental sum in discrete mathematics and algorithm analysis. Because the function \(1/x\) is positive and decreasing, area comparison gives the bound:

\[
\ln(n+1)\le H_n\le1+\ln n
\]

From this it follows that \(H_n=\Theta(\log n)\) and the harmonic series diverges. Splitting terms into power-of-2 blocks also gives an intuitive proof. When a tighter approximation is needed, the Euler–Mascheroni constant gives:

\[
H_n=\ln n+\gamma+O(1/n)
\]

In algorithm analysis, harmonic sums frequently appear when the number of operations in iteration \(i\) is proportional to \(n/i\). Recognizing the sum form, constructing bounds on both sides, and checking the index domain help determine the algorithm's growth order accurately.
