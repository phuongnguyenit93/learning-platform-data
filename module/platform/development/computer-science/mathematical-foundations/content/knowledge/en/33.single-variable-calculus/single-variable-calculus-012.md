# Infinite series and basic convergence tests

An **infinite series** is formed by adding infinitely many terms of a sequence. Because infinite addition cannot be performed in a single step, we define a series via the limit of finite sums, called **partial sums**. A series converges when the sequence of partial sums approaches a finite limit; if there is no finite limit, the series diverges.

In single-variable calculus, infinite series help represent real numbers, approximate functions, study errors, and solve infinite accumulation problems. Convergence tests allow us to conclude whether a series converges or not without directly computing its sum. Each test has its own hypotheses, so we must correctly identify the form of the terms before applying one.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, this topic trains reasoning with limits, inequalities, and algebraic structures. The lesson presents the definition of a series, the necessary condition, benchmark series, the comparison, integral, alternating, ratio, and root tests, along with a procedure for choosing an appropriate test.

## 1. Sequences and series

A real sequence is a function defined on the positive integers:

\[
a:\mathbb N\to\mathbb R,\qquad n\mapsto a_n
\]

From the sequence \((a_n)\), we form the series:

\[
\boxed{\sum_{n=1}^{\infty}a_n
=a_1+a_2+a_3+\cdots}
\]

This notation denotes the process of taking the limit of finite sums, not adding infinitely many terms directly.

### 1.1. Partial sums

The \(N\)-th partial sum of the series is:

\[
\boxed{S_N=\sum_{n=1}^{N}a_n}
\]

The partial sums form a sequence:

\[
S_1,\ S_2,\ S_3,\ldots
\]

The series \(\sum_{n=1}^{\infty}a_n\) **converges** if there exists a finite limit:

\[
\boxed{
\lim_{N\to\infty}S_N=S
}
\]

In that case \(S\) is called the sum of the series:

\[
\sum_{n=1}^{\infty}a_n=S
\]

If the limit does not exist or is infinite, the series diverges.

Example:

\[
1+\frac12+\frac14+\frac18+\cdots
\]

has partial sums:

\[
S_N=1+\frac12+\cdots+\frac1{2^{N-1}}
=2-\frac1{2^{N-1}}
\]

Since:

\[
\lim_{N\to\infty}S_N=2
\]

the series converges and has sum 2.

### 1.2. Remainder of a series

If a series converges with sum \(S\), the remainder after \(N\) terms is:

\[
\boxed{R_N=S-S_N}
\]

The remainder gives the error when approximating the infinite sum by a partial sum. Proving that a series converges does not automatically give an error estimate; some tests such as the alternating series test and the integral test also provide bounds for \(R_N\).

## 2. Necessary condition for convergence

If the series:

\[
\sum_{n=1}^{\infty}a_n
\]

converges, then the general term must tend to 0:

\[
\boxed{
\lim_{n\to\infty}a_n=0
}
\]

Indeed, if \(S_N\to S\), then:

\[
a_N=S_N-S_{N-1}
\]

As \(N\to\infty\), both \(S_N\) and \(S_{N-1}\) approach \(S\), so the difference approaches 0.

This is a **necessary condition**, not a sufficient condition.

### 2.1. The \(n\)-th term test for divergence

If:

\[
\lim_{n\to\infty}a_n\ne0
\]

or the limit does not exist, the series diverges.

Example:

\[
\sum_{n=1}^{\infty}\frac{n}{n+1}
\]

since:

\[
\lim_{n\to\infty}\frac{n}{n+1}=1\ne0
\]

the series diverges.

### 2.2. Terms tending to 0 is not enough

The harmonic series:

\[
\sum_{n=1}^{\infty}\frac1n
\]

satisfies:

\[
\lim_{n\to\infty}\frac1n=0
\]

yet it still diverges. Therefore, one must not conclude that a series converges merely from the fact that its terms tend to 0.

One way to prove that the harmonic series diverges is by grouping terms:

\[
\begin{aligned}
1+\frac12
&+\left(\frac13+\frac14\right)\\
&+\left(\frac15+\cdots+\frac18\right)
+\cdots
\end{aligned}
\]

Each group after the first has sum at least \(1/2\):

- The group \(\frac13+\frac14\) has sum greater than \(1/2\).
- The group from \(\frac15\) to \(\frac18\) has 4 terms, each at least \(1/8\), so the sum is at least \(1/2\).
- The next group has 8 terms, each at least \(1/16\), so the sum is at least \(1/2\).

There are infinitely many groups contributing at least \(1/2\), so the partial sums grow without bound. The series diverges.

## 3. Geometric series

A geometric series has the form:

\[
\boxed{
\sum_{n=0}^{\infty}ar^n
=a+ar+ar^2+\cdots
}
\]

where \(a\) is the first term and \(r\) is the common ratio.

Partial sum:

\[
S_N=a+ar+\cdots+ar^N
\]

If \(r\ne1\), multiply by \(r\):

\[
rS_N=ar+ar^2+\cdots+ar^{N+1}
\]

Take the difference:

\[
(1-r)S_N=a-ar^{N+1}
\]

Hence:

\[
S_N=a\frac{1-r^{N+1}}{1-r}
\]

If \(|r|<1\), we have \(r^{N+1}\to0\), so:

\[
\boxed{
\sum_{n=0}^{\infty}ar^n
=\frac{a}{1-r},\qquad |r|<1
}
\]

If \(|r|\ge1\) and \(a\ne0\), the term \(ar^n\) does not tend to 0, so the series diverges.

In the case \(a=0\), every term is 0 and the series converges with sum 0.

### 3.1. Examples

Consider:

\[
3+\frac32+\frac34+\frac38+\cdots
\]

We have \(a=3\), \(r=1/2\), so:

\[
S=\frac{3}{1-1/2}=6
\]

Conversely:

\[
1+2+4+8+\cdots
\]

has \(r=2\), so the terms do not tend to 0, and hence it diverges.

### 3.2. Applications of geometric series

Geometric series appear in:

- The total cost of an algorithm that decreases by a fixed ratio at each step.
- Runtime analysis across input size levels \(n,n/2,n/4,\ldots\).
- Depreciation or proportional decay models.
- Representations of repeating decimals.
- Approximation and iterative error analysis.

## 4. \(p\)-series

A \(p\)-series has the form:

\[
\boxed{
\sum_{n=1}^{\infty}\frac1{n^p}
}
\]

where \(p\) is a real number.

Basic criterion:

\[
\boxed{
\sum_{n=1}^{\infty}\frac1{n^p}
\begin{cases}
\text{converges},&p>1\\
\text{diverges},&p\le1
\end{cases}
}
\]

For \(p\le0\), the terms do not tend to 0, so the series diverges. For \(0<p\le1\), the integral test can be used to prove divergence.

### 4.1. Proof using the integral test

Consider the function:

\[
f(x)=\frac1{x^p}
\]

For \(p>0\), the function is positive, continuous, and decreasing on \([1,\infty)\). We compute:

\[
\int_1^\infty\frac1{x^p}\,dx
\]

If \(p\ne1\):

\[
\int_1^b x^{-p}\,dx
=
\frac{b^{1-p}-1}{1-p}
\]

- If \(p>1\), \(b^{1-p}\to0\), the integral converges.
- If \(0<p<1\), \(b^{1-p}\to\infty\), the integral diverges.

If \(p=1\):

\[
\int_1^b\frac1x\,dx=\ln b\to\infty
\]

By the integral test, the series has the same convergence behavior as the corresponding integral. Combining with the case \(p\le0\), we obtain the conclusion above.

### 4.2. Examples

- \(\sum 1/n^2\) converges because \(p=2>1\).
- \(\sum 1/\sqrt n\) diverges because \(p=1/2\le1\).
- \(\sum 1/n\) diverges because \(p=1\).

The sum of a \(p\)-series when \(p>1\) is related to the Riemann zeta function:

\[
\zeta(p)=\sum_{n=1}^{\infty}\frac1{n^p}
\]

Not every value \(p>1\) has a simple elementary closed-form expression for its sum.

## 5. Telescoping series

A telescoping series has terms written as a difference:

\[
a_n=b_n-b_{n+1}
\]

When adding the terms, many parts cancel out:

\[
\begin{aligned}
S_N
&=(b_1-b_2)+(b_2-b_3)+\cdots+(b_N-b_{N+1})\\
&=b_1-b_{N+1}
\end{aligned}
\]

Therefore:

\[
\boxed{
\sum_{n=1}^{\infty}(b_n-b_{n+1})
=b_1-\lim_{n\to\infty}b_{n+1}
}
\]

if the limit on the right-hand side exists and is finite.

### 5.1. Partial fraction decomposition example

Consider:

\[
\sum_{n=1}^{\infty}\frac1{n(n+1)}
\]

We decompose:

\[
\frac1{n(n+1)}
=\frac1n-\frac1{n+1}
\]

Partial sum:

\[
\begin{aligned}
S_N
&=\left(1-\frac12\right)
+\left(\frac12-\frac13\right)
+\cdots
+\left(\frac1N-\frac1{N+1}\right)\\
&=1-\frac1{N+1}
\end{aligned}
\]

Taking the limit:

\[
\boxed{
\sum_{n=1}^{\infty}\frac1{n(n+1)}=1
}
\]

### 5.2. Recognizing telescoping series

When encountering a rational fraction, one can try:

- Decomposing into partial fractions.
- Separating into a difference of two consecutive expressions.
- Writing out the first few partial sums to observe cancellation.

Not every rational-term series telescopes; one must prove the form \(b_n-b_{n+1}\) or an equivalent form.

## 6. Direct comparison test

The comparison test is commonly used for series with nonnegative terms.

Suppose from a sufficiently large index onward:

\[
0\le a_n\le b_n
\]

Then:

1. If \(\sum b_n\) converges, then \(\sum a_n\) converges.
2. If \(\sum a_n\) diverges, then \(\sum b_n\) diverges.

Reason: the partial sums of a nonnegative series increase with \(N\). If they are bounded above, they have a finite limit. Term-by-term inequalities produce inequalities between partial sums.

### 6.1. Example of proving convergence

Consider:

\[
\sum_{n=1}^{\infty}\frac1{n^2+3n}
\]

For \(n\ge1\):

\[
0\le\frac1{n^2+3n}
\le\frac1{n^2}
\]

Since the \(p\)-series \(\sum1/n^2\) converges, the given series converges by the comparison test.

### 6.2. Example of proving divergence

Consider:

\[
\sum_{n=1}^{\infty}\frac1{n+1}
\]

For \(n\ge1\):

\[
\frac1{n+1}\ge\frac1{2n}
\]

Since the harmonic series:

\[
\sum_{n=1}^{\infty}\frac1{2n}
=\frac12\sum_{n=1}^{\infty}\frac1n
\]

diverges, the original series also diverges.

### 6.3. Inequality is only needed from some index onward

Finitely many initial terms do not affect convergence. Therefore the inequality does not need to hold for all \(n\), only for all \(n\ge N_0\) for some \(N_0\).

## 7. Limit comparison test

When it is hard to find a direct inequality, we compare the decay rates of the two terms.

Suppose \(a_n,b_n>0\) from a sufficiently large index onward and:

\[
\boxed{
\lim_{n\to\infty}\frac{a_n}{b_n}=L
}
\]

If \(0<L<\infty\), the two series:

\[
\sum a_n,\qquad\sum b_n
\]

either both converge or both diverge.

Because the ratio approaches a positive finite constant, from a sufficiently large index onward we can find two constants \(c_1,c_2>0\) such that:

\[
c_1b_n\le a_n\le c_2b_n
\]

and then apply the direct comparison test.

### 7.1. Example

Consider:

\[
\sum_{n=1}^{\infty}\frac{3n+1}{n^3+2}
\]

Compare with \(1/n^2\):

\[
\lim_{n\to\infty}
\frac{(3n+1)/(n^3+2)}{1/n^2}
=
\lim_{n\to\infty}
\frac{3n^3+n^2}{n^3+2}
=3
\]

Since \(3\) lies in \((0,\infty)\) and \(\sum1/n^2\) converges, the given series converges.

### 7.2. The two cases where the limit is 0 or infinity

If \(a_n,b_n\ge0\) and:

\[
\lim_{n\to\infty}\frac{a_n}{b_n}=0
\]

then \(a_n\) is of smaller order than \(b_n\) from a sufficiently large index onward. If \(\sum b_n\) converges, \(\sum a_n\) also converges.

If:

\[
\lim_{n\to\infty}\frac{a_n}{b_n}=\infty
\]

then \(a_n\) is of larger order than \(b_n\). If \(\sum b_n\) diverges, \(\sum a_n\) also diverges.

In these two cases, one cannot deduce the converse merely from the limit being 0 or infinity. Keep the direction of the comparison test right.

## 8. Integral test

Suppose \(a_n=f(n)\), where \(f\) is continuous, positive, and decreasing on \([N,\infty)\). Then:

\[
\boxed{
\sum_{n=N}^{\infty}a_n
\text{ converges}
\iff
\int_N^\infty f(x)\,dx
\text{ converges}
}
\]

This is the **integral test**.

Geometric idea: for a decreasing function, the area under the graph can be bounded by rectangles of width 1 and heights equal to the terms of the series. Thus the total area and the sum of the terms have the same convergence behavior.

### 8.1. Example

Consider:

\[
\sum_{n=2}^{\infty}\frac1{n\ln n}
\]

Set:

\[
f(x)=\frac1{x\ln x}
\]

The function is positive, continuous, and decreasing for \(x\ge2\). We have:

\[
\int_2^b\frac1{x\ln x}\,dx
=
\ln(\ln b)-\ln(\ln2)
\]

As \(b\to\infty\), the integral tends to infinity. Therefore:

\[
\boxed{
\sum_{n=2}^{\infty}\frac1{n\ln n}
\text{ diverges}
}
\]

### 8.2. Remainder bounds

For \(f\) positive, continuous, and decreasing, if the series converges then the remainder after \(N\) terms satisfies:

\[
\boxed{
\int_{N+1}^{\infty}f(x)\,dx
\le R_N
\le
\int_N^{\infty}f(x)\,dx
}
\]

This bound is useful when choosing the number of terms needed to approximate the sum with an error not exceeding a given tolerance.

### 8.3. Cautions when applying

One cannot use the integral test just because \(a_n=f(n)\). One must check that \(f\) is positive, continuous, and decreasing on an interval from a sufficiently large index onward. If the function is not decreasing or changes sign repeatedly, another test is needed.

## 9. Alternating series and Leibniz's test

An alternating series has signs that alternate from term to term, usually of the form:

\[
\boxed{
\sum_{n=1}^{\infty}(-1)^{n-1}b_n
=b_1-b_2+b_3-b_4+\cdots
}
\]

with \(b_n\ge0\).

**Leibniz's test:** if:

1. \(b_n\) decreases steadily from a sufficiently large index onward (often assumed decreasing from the start).
2. \(\lim_{n\to\infty}b_n=0\).

then the alternating series converges.

### 9.1. Proof idea

Consider the even partial sums:

\[
S_{2N}=(b_1-b_2)+\cdots+(b_{2N-1}-b_{2N})
\]

Each pair in parentheses is nonnegative because \(b_{2j-1}\ge b_{2j}\). Hence \(S_{2N}\) increases with \(N\).

On the other hand, the even partial sums are bounded above by \(b_1\). Therefore they converge. The odd partial sums lie between two consecutive even partial sums, and the distance between them is \(b_{2N+1}\to0\). Hence the entire sequence of partial sums converges.

### 9.2. Example: the alternating harmonic series

Consider:

\[
1-\frac12+\frac13-\frac14+\cdots
\]

We have:

\[
b_n=\frac1n
\]

The sequence \(b_n\) decreases and tends to 0. By Leibniz's test, the series converges.

The positive harmonic series \(\sum1/n\) diverges, yet the alternating harmonic series converges. This is an important example showing that the signs of the terms can change convergence behavior.

### 9.3. Alternating remainder estimate

If the Leibniz conditions are satisfied, the error when taking \(N\) terms does not exceed the first omitted term:

\[
\boxed{
|R_N|\le b_{N+1}
}
\]

Moreover, the true sum lies between two consecutive partial sums:

\[
S_{N+1}\le S\le S_N
\]

or vice versa, depending on the sign of the omitted term.

This remainder bound helps determine the number of terms needed to reach a desired accuracy.

## 10. Absolute convergence and conditional convergence

For a series that may have negative terms:

\[
\sum_{n=1}^{\infty}a_n
\]

we consider the series of absolute values:

\[
\sum_{n=1}^{\infty}|a_n|
\]

If the series of absolute values converges, the original series is called **absolutely convergent**.

\[
\boxed{
\sum|a_n|\text{ converges}
\implies
\sum a_n\text{ converges}
}
\]

This is an important theorem: absolute convergence implies ordinary convergence.

A series that converges while its series of absolute values diverges is called **conditionally convergent**.

### 10.1. Example of absolute convergence

Consider:

\[
\sum_{n=1}^{\infty}\frac{(-1)^n}{n^2}
\]

We have:

\[
\sum_{n=1}^{\infty}
\left|\frac{(-1)^n}{n^2}\right|
=
\sum_{n=1}^{\infty}\frac1{n^2}
\]

which is a \(p\)-series with \(p=2>1\), so it converges. Therefore the original series converges absolutely.

### 10.2. Example of conditional convergence

The series:

\[
\sum_{n=1}^{\infty}\frac{(-1)^{n-1}}n
\]

converges by Leibniz's test. However, the series of absolute values is:

\[
\sum_{n=1}^{\infty}\frac1n
\]

which diverges. Thus the alternating harmonic series converges conditionally.

### 10.3. Why is absolute convergence stronger?

When the sum of absolute values is finite, the sum of all positive parts and the sum of the magnitudes of all negative parts are both finite. Hence cancellation between positive and negative terms is not the sole reason the series converges.

For conditional convergence, sign cancellation plays an essential role. In advanced analysis, Riemann's theorem states that rearranging the terms of a conditionally convergent real series can change its sum or make it diverge. An absolutely convergent series does not have its sum changed by permuting its terms.

## 11. Ratio test

Given a series:

\[
\sum_{n=1}^{\infty}a_n
\]

consider the limit:

\[
\boxed{
L=\lim_{n\to\infty}
\left|\frac{a_{n+1}}{a_n}\right|
}
\]

if the limit exists.

The ratio test states:

- If \(L<1\), the series converges absolutely.
- If \(L>1\) or \(L=\infty\), the series diverges.
- If \(L=1\), the test is inconclusive.

This test is especially useful for terms involving factorials, powers, or products of many factors.

### 11.1. Example of convergence

Consider:

\[
\sum_{n=1}^{\infty}\frac{n}{2^n}
\]

We have:

\[
\left|\frac{a_{n+1}}{a_n}\right|
=
\frac{(n+1)/2^{n+1}}{n/2^n}
=
\frac{n+1}{2n}
\]

Hence:

\[
L=\lim_{n\to\infty}\frac{n+1}{2n}
=\frac12<1
\]

The series converges absolutely.

### 11.2. Example of divergence

Consider:

\[
\sum_{n=1}^{\infty}\frac{n!}{3^n}
\]

We have:

\[
\frac{a_{n+1}}{a_n}
=
\frac{(n+1)!/3^{n+1}}{n!/3^n}
=
\frac{n+1}{3}
\to\infty
\]

Because the ratio does not approach a number less than 1, the terms eventually grow and in particular do not tend to 0. The series diverges.

### 11.3. The \(L=1\) case is inconclusive

Consider two series:

\[
\sum_{n=1}^{\infty}\frac1n
\qquad\text{and}\qquad
\sum_{n=1}^{\infty}\frac1{n^2}
\]

For both, the ratio of consecutive terms approaches 1. Yet the first series diverges while the second converges. Therefore \(L=1\) yields no conclusion.

## 12. Root test

Consider:

\[
\boxed{
L=\limsup_{n\to\infty}\sqrt[n]{|a_n|}
}
\]

The root test states:

- If \(L<1\), the series converges absolutely.
- If \(L>1\), the series diverges.
- If \(L=1\), the test is inconclusive.

Using \(\limsup\) allows stating the test even when the ordinary \(n\)-th root limit does not exist.

### 12.1. Example

Consider:

\[
\sum_{n=1}^{\infty}\left(\frac{2n+1}{5n+3}\right)^n
\]

We have:

\[
\sqrt[n]{|a_n|}
=
\frac{2n+1}{5n+3}
\]

so:

\[
L=\lim_{n\to\infty}\frac{2n+1}{5n+3}
=\frac25<1
\]

The series converges absolutely.

### 12.2. When to choose the root test?

The root test is usually convenient when the terms have the form:

\[
a_n=(c_n)^n
\]

or contain \(n\)-th powers. If the ratio expression \(a_{n+1}/a_n\) is simpler, the ratio test may be more suitable.

## 13. Cauchy criterion for series

A series:

\[
\sum_{n=1}^{\infty}a_n
\]

converges if and only if for every \(\varepsilon>0\), there exists \(N\) such that for all \(m>n\ge N\):

\[
\boxed{
\left|\sum_{k=n+1}^{m}a_k\right|<\varepsilon
}
\]

This is the Cauchy criterion. It states that sums of sufficiently far tail segments must be arbitrarily small.

If the series converges, the partial sums \(S_N\) form a Cauchy sequence, so the difference between two sufficiently distant partial sums is small. Conversely, if the Cauchy condition holds, the sequence of partial sums is a Cauchy sequence; because \(\mathbb R\) is complete, that sequence converges.

The Cauchy criterion is a foundational test, though in specific problems it is often harder to apply directly than comparison, integral, or ratio tests.

### 13.1. Corollary for nonnegative series

If \(a_n\ge0\), the partial sums increase. The series converges if and only if the sequence of partial sums is bounded above.

This is a consequence of the completeness of the real numbers: every increasing sequence bounded above converges.

## 14. Summary table of convergence tests

| Series form or information | Test | Conclusion |
|---|---|---|
| \(\lim a_n\ne0\) or does not exist | General term | Diverges |
| \(ar^n\) | Geometric series | Converges when \(|r|<1\) |
| \(1/n^p\) | \(p\)-series | Converges when \(p>1\) |
| \(b_n-b_{n+1}\) | Telescoping series | Compute partial sums then take limit |
| \(0\le a_n\le b_n\) | Direct comparison | Smaller series converges if larger converges |
| \(a_n/b_n\to L\in(0,\infty)\) | Limit comparison | Both series have the same convergence |
| \(a_n=f(n)\), \(f\) positive, continuous, decreasing | Integral | Series and integral have the same convergence |
| \((-1)^{n-1}b_n\), \(b_n\downarrow0\) | Leibniz | Converges; error at most the next term |
| \(|a_{n+1}/a_n|\to L\) | Ratio | \(L<1\): absolutely convergent; \(L>1\): diverges |
| \(\limsup\sqrt[n]{|a_n|}=L\) | Root | \(L<1\): absolutely convergent; \(L>1\): diverges |
| \(\sum|a_n|\) converges | Absolute convergence | \(\sum a_n\) converges |

Tests can be combined. For instance, the ratio test can prove absolute convergence, from which ordinary convergence follows. The limit comparison test is often used to reduce a complex expression to a \(p\)-series.

## 15. Procedure for choosing a test

When given a series \(\sum a_n\) to test, one can follow this order:

1. **Check the general term:** compute \(\lim a_n\). If it is not 0, conclude divergence immediately.
2. **Recognize benchmark series:** check for geometric series, \(p\)-series, or telescoping series.
3. **Check signs:** if \(a_n\ge0\), prioritize comparison, limit comparison, or the integral test.
4. **If signs alternate:** set \(b_n=|a_n|\), and check whether \(b_n\) decreases to 0 using Leibniz's test.
5. **Check absolute convergence:** examine \(\sum|a_n|\) before concluding about a series with arbitrary signs.
6. **If there are factorials or products:** try the ratio test.
7. **If there are \(n\)-th power expressions:** try the root test.
8. **If terms are close to a simple function:** try limit comparison with \(1/n^p\), \(1/n\), or a known series.
9. **Check hypotheses:** verify positivity, monotonicity, continuity, or the required limit of the test.
10. **State the conclusion clearly:** name the test, the conditions satisfied, and the convergence/divergence result.

Do not apply multiple tests sequentially in a mechanical way. Choose the test that matches the structure of the terms and rigorously verify all hypotheses.

## 16. Comprehensive examples

### 16.1. Series with terms equivalent to \(1/n^2\)

Consider:

\[
\sum_{n=1}^{\infty}\frac{2n^2+1}{n^4+3}
\]

Limit compare with \(1/n^2\):

\[
\lim_{n\to\infty}
\frac{(2n^2+1)/(n^4+3)}{1/n^2}
=
\lim_{n\to\infty}
\frac{2n^4+n^2}{n^4+3}
=2
\]

Since the limit is a finite positive number and \(\sum1/n^2\) converges, the given series converges.

### 16.2. Series that alternates but is not absolutely convergent

Consider:

\[
\sum_{n=1}^{\infty}\frac{(-1)^{n-1}}{\sqrt n}
\]

We have \(b_n=1/\sqrt n\) decreasing and tending to 0, so the series converges by Leibniz's test.

However:

\[
\sum_{n=1}^{\infty}\left|
\frac{(-1)^{n-1}}{\sqrt n}
\right|
=
\sum_{n=1}^{\infty}\frac1{n^{1/2}}
\]

is a \(p\)-series with \(p=1/2\), so it diverges. Therefore the original series converges conditionally.

### 16.3. Series using the ratio test

Consider:

\[
\sum_{n=1}^{\infty}\frac{4^n}{n!}
\]

We have:

\[
\frac{a_{n+1}}{a_n}
=
\frac{4^{n+1}/(n+1)!}{4^n/n!}
=
\frac4{n+1}\to0
\]

Since the limit is less than 1, the series converges absolutely.

### 16.4. Series using the integral test

Consider:

\[
\sum_{n=2}^{\infty}\frac1{n(\ln n)^2}
\]

The function:

\[
f(x)=\frac1{x(\ln x)^2}
\]

is positive, continuous, and decreasing for \(x\ge2\). The integral:

\[
\int_2^\infty\frac1{x(\ln x)^2}\,dx
=
\left[-\frac1{\ln x}\right]_2^\infty
=\frac1{\ln2}
\]

converges. Therefore the series converges by the integral test.

## 17. Common mistakes

1. **Assuming \(a_n\to0\) is sufficient for a series to converge:** this is only a necessary condition; the harmonic series is a counterexample.
2. **Confusing partial sums with terms:** a series converges when the sequence of partial sums has a finite limit.
3. **Using comparison in the wrong direction:** a series smaller than a convergent series converges; a series larger than a divergent series diverges.
4. **Applying comparison to sign-changing terms without handling signs:** the basic direct comparison test requires nonnegative terms.
5. **Using limit comparison when the limit is 0 or infinity and concluding both have the same convergence:** only when the limit belongs to \((0,\infty)\) is there a two-way conclusion.
6. **Applying the integral test when the function is not decreasing:** one must check positivity, continuity, and decreasing behavior from some point onward.
7. **Forgetting to check \(b_n\to0\) in Leibniz's test:** being decreasing alone is not enough.
8. **Confusing convergence with absolute convergence:** absolute convergence implies convergence, but the converse is false.
9. **Concluding from the ratio or root test when \(L=1\):** this case is inconclusive.
10. **Confusing the ratio test with the necessary condition \(a_n\to0\):** they are two different checks.
11. **Ignoring finitely many initial terms:** convergence does not change when adding or removing finitely many terms, but undefined initial terms must be handled separately.
12. **Using the geometric series sum formula when \(|r|\ge1\):** the infinite sum formula applies only when \(|r|<1\) (or the series has no nonzero terms).

## 18. Self-check exercises

**Exercise 1.** State the definition of a convergent series via partial sums.

**Answer:** A series \(\sum a_n\) converges if the sequence of partial sums \(S_N=\sum_{n=1}^Na_n\) has a finite limit as \(N\to\infty\).

**Exercise 2.** If \(\lim_{n\to\infty}a_n=5\), does \(\sum a_n\) converge?

**Answer:** No. The terms do not tend to 0, so the series diverges.

**Exercise 3.** What is the sum of the geometric series \(\sum_{n=0}^{\infty}5(1/3)^n\)?

**Answer:**

\[
S=\frac5{1-1/3}=\frac{15}{2}
\]

**Exercise 4.** Does the series \(\sum_{n=1}^{\infty}1/n^{3/2}\) converge or diverge?

**Answer:** It converges because it is a \(p\)-series with \(p=3/2>1\).

**Exercise 5.** Does the series \(\sum_{n=1}^{\infty}1/n^{2/3}\) converge or diverge?

**Answer:** It diverges because \(p=2/3\le1\).

**Exercise 6.** Compute the sum:

\[
\sum_{n=1}^{\infty}\frac1{n(n+1)}
\]

**Answer:** Write it as \(1/n-1/(n+1)\). The terms cancel in the partial sums and the sum of the series equals 1.

**Exercise 7.** What type of convergence does \(\sum(-1)^{n-1}/n\) have?

**Answer:** Conditional convergence: it converges by Leibniz's test, but the series of absolute values is the divergent harmonic series.

**Exercise 8.** If \(\lim|a_{n+1}/a_n|=0.7\), what can be concluded?

**Answer:** The series converges absolutely by the ratio test.

**Exercise 9.** If \(\limsup\sqrt[n]{|a_n|}=1\), what does the root test tell us?

**Answer:** It is inconclusive; another test must be used.

**Exercise 10.** What conditions allow applying the integral test?

**Answer:** One can write \(a_n=f(n)\), where \(f\) is positive, continuous, and decreasing on \([N,\infty)\) for a sufficiently large \(N\).

## Conclusion

Infinite series are defined through the limit of partial sums. A necessary condition for convergence is that the general term tends to 0, though this condition is not sufficient. Geometric series and \(p\)-series provide standard models; telescoping series allow computing sums by cancellation; comparison, integral, and Leibniz tests help handle many different types of series.

For series with arbitrary signs, one must distinguish absolute convergence from conditional convergence. The ratio test suits factorials and products, while the root test is often convenient for terms with \(n\)-th powers. The Cauchy criterion provides a general foundation for the concept of convergence.

When solving a problem, check the general term first, recognize standard series, determine signs, and select a test with matching hypotheses. Clearly stating the hypotheses, inequalities, or limits used in a proof makes the convergence or divergence conclusion mathematically rigorous.
