# Power series and radius of convergence

In calculus and scientific computing, a complex function can sometimes be represented or approximated by an infinite sum of powers of a variable. For instance, the geometric series represents \(1/(1-x)\) when \(|x|<1\), while Taylor series help approximate exponential, trigonometric, and many other functions using polynomials.

A **power series** has the form:

\[
\boxed{
\sum_{n=0}^{\infty}a_n(x-c)^n
}
\]

where \(a_n\) are the coefficients and \(c\) is the center of the series. The series may converge for some values of \(x\), yet diverge for other values. The **radius of convergence** \(R\) describes the distance from the center to the boundary of the convergence region: the series converges absolutely when \(|x-c|<R\) and diverges when \(|x-c|>R\). The two endpoints at distance exactly \(R\) from the center must be tested separately.

## 1. Power series

A power series around the center \(c\) is the infinite series:

\[
f(x)=\sum_{n=0}^{\infty}a_n(x-c)^n
=a_0+a_1(x-c)+a_2(x-c)^2+\cdots.
\]

Where:

- \(x\) is the variable.
- \(c\) is the center of the series.
- \(a_n\) is the coefficient of the \(n\)-th power.
- \(n\) runs over the non-negative integers.

When \(c=0\), the series takes the Maclaurin form:

\[
\sum_{n=0}^{\infty}a_nx^n.
\]

When \(c\ne0\), the series is written in powers of \(x-c\).

### 1.1. Partial sums and the sum of the series

The \(N\)-th partial sum is the polynomial:

\[
S_N(x)=\sum_{n=0}^{N}a_n(x-c)^n.
\]

If the limit:

\[
\lim_{N\to\infty}S_N(x)
\]

exists and is finite, the series converges at \(x\); that limit is the sum of the series at that point. If the limit does not exist or is not finite, the series diverges at \(x\).

A power series therefore does not automatically define a function on the entire number line. It only defines a function at those points where the series converges.

## 2. Basic example: geometric series

For \(|r|<1\), we have:

\[
1+r+r^2+\cdots=\frac1{1-r}.
\]

Substituting \(r=x\):

\[
\boxed{
\sum_{n=0}^{\infty}x^n=\frac1{1-x},
\qquad |x|<1.
}
\]

At \(x=1\), all terms are equal to 1 so the series diverges. At \(x=-1\), the series becomes:

\[
1-1+1-1+\cdots,
\]

whose partial sums oscillate between 1 and 0, so it also diverges.

Therefore, the interval of convergence of this geometric series is:

\[
(-1,1),
\]

and the radius of convergence is 1.

## 3. Interval of convergence and radius of convergence

For the series:

\[
\sum_{n=0}^{\infty}a_n(x-c)^n,
\]

there exists a number \(R\in[0,\infty]\), called the **radius of convergence**, such that:

- The series converges absolutely when \(|x-c|<R\).
- The series diverges when \(|x-c|>R\).
- At \(|x-c|=R\), each endpoint must be tested separately.

If \(R>0\), the convergence region on the real line always contains the open interval:

\[
(c-R,c+R).
\]

The real domain of convergence can be:

\[
(c-R,c+R),\quad
[c-R,c+R),\quad
(c-R,c+R],\quad
[c-R,c+R].
\]

It can also be just \(\{c\}\) if \(R=0\), or the entire \(\mathbb R\) if \(R=\infty\). The two endpoints are not automatically included in or excluded from the interval of convergence based solely on the radius.

### 3.1. Geometric meaning

On the number line, the radius \(R\) produces two points at distance \(R\) from the center \(c\):

\[
x_-=c-R,\qquad x_+=c+R.
\]

Between these two points the series converges absolutely; outside them the series diverges. The two points \(x_-\) and \(x_+\) are the boundary points that need to be tested separately.

## 4. Cauchy–Hadamard criterion

For the power series:

\[
\sum_{n=0}^{\infty}a_n(x-c)^n,
\]

set:

\[
L=\limsup_{n\to\infty}\sqrt[n]{|a_n|}.
\]

The **Cauchy–Hadamard formula** gives the radius of convergence:

\[
\boxed{
R=\frac1L
=\frac1{\displaystyle\limsup_{n\to\infty}
\sqrt[n]{|a_n|}}.
}
\]

Conventions:

- If \(L=0\), then \(R=\infty\).
- If \(L=\infty\), then \(R=0\).

### 4.1. Why does the formula arise?

Consider the absolute value of the general term:

\[
|a_n(x-c)^n|
=|a_n|\,|x-c|^n.
\]

By the \(n\)-th root test, the \(n\)-th root of this expression has limit superior:

\[
\limsup_{n\to\infty}
\sqrt[n]{|a_n(x-c)^n|}
=|x-c|L.
\]

- If \(|x-c|L<1\), the series converges absolutely.
- If \(|x-c|L>1\), the general term does not approach 0, so the series diverges.
- If \(|x-c|L=1\), the root test is inconclusive.

Hence the boundary occurs at \(|x-c|=1/L\), which is precisely the radius \(R\).

### 4.2. Example using Cauchy–Hadamard

Consider:

\[
\sum_{n=1}^{\infty}\frac{x^n}{n}.
\]

We have:

\[
a_n=\frac1n,\qquad
\sqrt[n]{|a_n|}=\frac1{\sqrt[n]{n}}.
\]

Since:

\[
\lim_{n\to\infty}\frac1{\sqrt[n]{n}}=1,
\]

we get:

\[
\boxed{R=1.}
\]

The series converges absolutely when \(|x|<1\), and diverges when \(|x|>1\). At \(x=1\) and \(x=-1\), separate testing is required.

## 5. Ratio test

In many problems, the ratio test is easier to use than the limsup formula.

If the limit:

\[
L=\lim_{n\to\infty}
\left|\frac{a_{n+1}}{a_n}\right|
\]

exists, then the radius of convergence is:

\[
\boxed{R=\frac1L.}
\]

Conventions \(1/0=\infty\) and \(1/\infty=0\). This formula applies when the limit of the ratio of coefficients exists; if the limit does not exist, Cauchy–Hadamard can be used.

### 5.1. Example

Consider:

\[
\sum_{n=0}^{\infty}\frac{(x-2)^n}{3^n}.
\]

Coefficients:

\[
a_n=\frac1{3^n}.
\]

Ratio:

\[
\left|\frac{a_{n+1}}{a_n}\right|
=\frac13.
\]

Therefore:

\[
\boxed{R=3.}
\]

The series converges absolutely when:

\[
|x-2|<3
\iff -1<x<5,
\]

and diverges when \(x<-1\) or \(x>5\). The two endpoints \(-1\) and 5 are tested in the next section.

## 6. Testing the two endpoints

After finding \(R\), one cannot conclude the interval of convergence merely as the open interval \((c-R,c+R)\). We must substitute each endpoint into the original series and examine the resulting numerical series.

Procedure:

1. Find the radius \(R\).
2. Write the two endpoints \(x=c-R\) and \(x=c+R\).
3. Substitute the left endpoint into the series.
4. Check whether the numerical series converges.
5. Do the same for the right endpoint.
6. Write the interval of convergence with square brackets or parentheses according to the results.

### 6.1. Example: both endpoints diverge

Consider:

\[
\sum_{n=0}^{\infty}\left(\frac{x-2}{3}\right)^n.
\]

This is a geometric series with radius \(R=3\) and center \(c=2\). The interior of the interval of convergence is:

\[
(-1,5).
\]

At \(x=5\), the general term is equal to 1:

\[
1+1+1+\cdots,
\]

so it diverges.

At \(x=-1\), the general term is equal to \((-1)^n\):

\[
1-1+1-1+\cdots,
\]

which has no limit of partial sums, so it diverges.

Exact interval of convergence:

\[
\boxed{(-1,5).}
\]

### 6.2. Example: one endpoint converges conditionally

Consider:

\[
\sum_{n=1}^{\infty}\frac{(-1)^{n+1}x^n}{n}.
\]

Since \(|a_n|=1/n\), the radius of convergence is \(R=1\).

For \(|x|<1\), the series converges absolutely.

At \(x=1\):

\[
1-\frac12+\frac13-\frac14+\cdots
\]

is an alternating series whose terms decrease to 0, so it converges by the Leibniz criterion. However, the series of absolute values:

\[
\sum_{n=1}^{\infty}\frac1n
\]

diverges. Therefore the series at \(x=1\) converges conditionally.

At \(x=-1\):

\[
-1-\frac12-\frac13-\frac14-\cdots
\]

diverges.

The interval of convergence is:

\[
\boxed{(-1,1].}
\]

Within the interval of convergence, the sum of the series equals \(\ln(1+x)\); at \(x=1\), the sum equals \(\ln2\).

### 6.3. Example: both endpoints converge absolutely

Consider:

\[
\sum_{n=1}^{\infty}\frac{x^n}{n^2}.
\]

We have \(R=1\). At \(x=1\):

\[
\sum_{n=1}^{\infty}\frac1{n^2}
\]

converges. At \(x=-1\):

\[
\sum_{n=1}^{\infty}\frac{(-1)^n}{n^2}
\]

also converges absolutely because the series of absolute values is a \(p\)-series with \(p=2>1\).

Hence the interval of convergence is:

\[
\boxed{[-1,1].}
\]

The three examples show that with the same radius \(R=1\), both endpoints may be excluded, only one endpoint may be included, or both endpoints may be included.

## 7. Absolute convergence and conditional convergence

A series:

\[
\sum_{n=0}^{\infty}u_n
\]

**converges absolutely** if:

\[
\sum_{n=0}^{\infty}|u_n|
\]

converges.

A series **converges conditionally** if the original series converges but the series of absolute values diverges.

For power series:

- Every point strictly inside the radius of convergence gives absolute convergence.
- Every point outside the radius of convergence gives divergence.
- At the two endpoints there may be absolute convergence, conditional convergence, or divergence.

Absolute convergence is stronger than ordinary convergence. One must not conclude that the series at an endpoint converges absolutely merely because the original series converges.

## 8. Radius of convergence equal to 0 or infinity

Not every power series has a finite positive radius.

### 8.1. Infinite radius

Consider:

\[
\sum_{n=0}^{\infty}\frac{x^n}{n!}.
\]

We have:

\[
\left|\frac{a_{n+1}}{a_n}\right|
=\frac1{n+1}\to0.
\]

Hence \(R=\infty\). The series converges absolutely for all \(x\in\mathbb R\), and its sum is:

\[
e^x=\sum_{n=0}^{\infty}\frac{x^n}{n!}.
\]

### 8.2. Radius equal to 0

Consider:

\[
\sum_{n=1}^{\infty}n!x^n.
\]

The coefficients have ratio:

\[
\left|\frac{a_{n+1}}{a_n}\right|=n+1\to\infty.
\]

Therefore \(R=0\). For every \(x\ne0\), the series diverges; at \(x=0\), all terms equal 0 so the series converges.

The domain of convergence is only \(\{0\}\).

## 9. Functions represented by power series

If the series:

\[
\sum_{n=0}^{\infty}a_n(x-c)^n
\]

converges in \(|x-c|<R\), we can define the function:

\[
f(x)=\sum_{n=0}^{\infty}a_n(x-c)^n
\]

on that interval of convergence.

In the interior of the interval of convergence, a power series has strong properties:

- Absolute convergence.
- Uniform convergence on every closed interval lying completely inside the interval of convergence.
- Can be differentiated and integrated term by term.
- The sum function has derivatives of all orders within the interval of convergence.

These properties are the reason power series are especially useful in calculus.

## 10. Term-by-term differentiation

If:

\[
f(x)=\sum_{n=0}^{\infty}a_n(x-c)^n
\]

has radius of convergence \(R>0\), then in the interval \(|x-c|<R\):

\[
\boxed{
f'(x)=\sum_{n=1}^{\infty}
na_n(x-c)^{n-1}.
}
\]

The differentiated series has the same radius of convergence \(R\) as the original series. However, convergence behavior at the two endpoints may change; separate testing is needed if one wants to know the interval of convergence of the differentiated series.

### 10.1. Example

From the geometric series:

\[
\frac1{1-x}=\sum_{n=0}^{\infty}x^n,
\qquad |x|<1,
\]

differentiating both sides:

\[
\frac1{(1-x)^2}
=\sum_{n=1}^{\infty}nx^{n-1},
\qquad |x|<1.
\]

Shifting the index \(k=n-1\):

\[
\boxed{
\frac1{(1-x)^2}
=\sum_{k=0}^{\infty}(k+1)x^k,
\qquad |x|<1.
}
\]

This is one way to generate new sum formulas from known series.

## 11. Term-by-term integration

Within the interval of convergence:

\[
f(x)=\sum_{n=0}^{\infty}a_n(x-c)^n,
\]

we can integrate term by term:

\[
\boxed{
\int f(x)\,dx
=C+\sum_{n=0}^{\infty}
\frac{a_n}{n+1}(x-c)^{n+1}.
}
\]

The antiderivative series has the same radius of convergence \(R\). As with differentiation, the two endpoints must be examined separately if one needs to determine the interval of convergence at the boundary.

### 11.1. Example

From:

\[
\frac1{1+x}
=\sum_{n=0}^{\infty}(-1)^nx^n,
\qquad |x|<1,
\]

integrating from 0 to \(x\):

\[
\begin{aligned}
\ln(1+x)
&=\sum_{n=0}^{\infty}
\frac{(-1)^n}{n+1}x^{n+1}\\
&=\boxed{
\sum_{n=1}^{\infty}
\frac{(-1)^{n+1}}n x^n
},
\qquad |x|<1.
\end{aligned}
\]

This is the power series for \(\ln(1+x)\). The point \(x=1\) still converges conditionally as already examined; \(x=-1\) diverges.

## 12. Relation to Taylor and Maclaurin series

If a function \(f\) has derivatives of all orders at the center \(c\), the formal Taylor series of the function is:

\[
\boxed{
\sum_{n=0}^{\infty}
\frac{f^{(n)}(c)}{n!}(x-c)^n.
}
\]

When \(c=0\), the series is called a Maclaurin series:

\[
\sum_{n=0}^{\infty}
\frac{f^{(n)}(0)}{n!}x^n.
\]

A function may have a Taylor series yet not necessarily equal the sum of that series at every point where the series converges. To assert that the Taylor representation equals the function, one needs to check that the Taylor remainder approaches 0 on the domain under consideration.

For example, familiar expansions:

\[
e^x=\sum_{n=0}^{\infty}\frac{x^n}{n!},
\qquad R=\infty,
\]

\[
\sin x=\sum_{n=0}^{\infty}
(-1)^n\frac{x^{2n+1}}{(2n+1)!},
\qquad R=\infty,
\]

\[
\cos x=\sum_{n=0}^{\infty}
(-1)^n\frac{x^{2n}}{(2n)!},
\qquad R=\infty.
\]

These series converge for all real numbers \(x\).

## 13. How to find the radius of convergence in practice

When encountering a series:

\[
\sum_{n=0}^{\infty}a_n(x-c)^n,
\]

one can follow the sequence:

1. Identify the center \(c\) and coefficients \(a_n\).
2. Try the ratio test:
   \[
   R=\frac1{\lim |a_{n+1}/a_n|}
   \]
   if the limit exists.
3. If the ratio has no limit, use Cauchy–Hadamard:
   \[
   R=\frac1{\limsup\sqrt[n]{|a_n|}}.
   \]
4. Write the open interval of absolute convergence:
   \[
   (c-R,c+R)
   \]
   when \(0<R<\infty\).
5. Substitute each endpoint into the original series.
6. Use appropriate numerical series tests: general term, comparison, ratio, root, alternating series, or \(p\)-series.
7. Write the final interval of convergence, closing only those endpoints that have been proved to converge.

Do not use the ratio test or root test to draw conclusions at the boundary when the limit value equals 1.

## 14. Applications in computer science

### 14.1. Approximating functions for numerical computation

The functions \(e^x\), \(\sin x\), \(\cos x\) can be approximated using partial sums of power series. For instance:

\[
e^x\approx1+x+\frac{x^2}{2!}
+\frac{x^3}{3!}+\cdots+\frac{x^N}{N!}.
\]

As \(N\) increases, the partial sum approaches \(e^x\) for every real \(x\). In numerical programs, truncation error and rounding error need to be considered.

### 14.2. Algorithm analysis and generating functions

Power series have a form close to generating functions, where coefficients encode information about the number of ways, number of configurations, or number of objects by size. The radius of convergence helps study the growth rate of coefficients and the asymptotic behavior of sequences.

In algorithm analysis, generating functions are often used to represent counting sequences, solve recurrences, and deduce growth rates. One must distinguish between power series used to represent an analytic function and formal generating functions in combinatorics; formal generating functions can be manipulated algebraically without requiring numerical convergence.

### 14.3. Controlling the valid domain of an approximation

An expansion may converge only within an interval. If a program uses a partial sum outside that interval, the approximation may fail to converge to the target function. The radius of convergence is therefore necessary information when choosing the input domain for an approximation method.

## 15. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Thinking a power series converges for all \(x\) | The domain of convergence depends on the coefficients | Compute the radius first |
| Confusing center \(c\) with radius \(R\) | The center determines location, the radius determines boundary distance | Write \(|x-c|<R\) explicitly |
| Using \(R\) as the two endpoints | The endpoints are \(c-R\) and \(c+R\) | Compute both boundary points |
| Concluding an endpoint converges from the ratio test having limit 1 | The ratio test is inconclusive in this case | Substitute each endpoint and test the numerical series |
| Assuming both endpoints have the same behavior | Each endpoint yields a different numerical series | Test left and right separately |
| Using square brackets for both endpoints by default | Not every endpoint converges | Only close endpoints that have been checked |
| Confusing convergence with absolute convergence | Some series converge while their series of absolute values diverges | Examine \(\sum|u_n|\) separately |
| Thinking differentiation changes the radius of convergence | Term-by-term differentiation preserves the radius | Distinguish the radius from boundary behavior |
| Thinking a Taylor series always equals the function | The function may not be analytic or the remainder may not go to 0 | Check the Taylor representation conditions |
| Confusing formal generating functions with convergent series | Formal generating functions do not necessarily have to be treated as numerical sums | Identify whether the purpose is algebraic or analytic |

## 16. Self-check exercises

**Question 1.** Define a power series around center \(c\).

**Question 2.** State the Cauchy–Hadamard formula for finding the radius of convergence.

**Question 3.** Find the radius of convergence of:

\[
\sum_{n=0}^{\infty}\frac{(x-1)^n}{4^n}.
\]

**Question 4.** Find the radius of convergence of:

\[
\sum_{n=1}^{\infty}\frac{x^n}{n}.
\]

**Question 5.** Examine the two endpoints of the series:

\[
\sum_{n=1}^{\infty}\frac{(-1)^{n+1}x^n}{n}.
\]

**Question 6.** At which endpoints of the interval of convergence does the series \(\sum x^n/n^2\) converge?

**Question 7.** State the difference between absolute convergence and conditional convergence.

**Question 8.** If a power series has radius \(R\), what are the radii of the differentiated series and the antiderivative series?

**Question 9.** Find the radius of convergence of:

\[
\sum_{n=0}^{\infty}\frac{x^n}{n!}.
\]

**Question 10.** Why can we not rely solely on the formal Taylor series to assert that a function equals the sum of the series?

### Answer hints

1. \(\sum_{n=0}^{\infty}a_n(x-c)^n\), where \(a_n\) are the coefficients and \(c\) is the center.
2. \(R=1/\limsup_{n\to\infty}\sqrt[n]{|a_n|}\), with the convention \(R=\infty\) if the limsup equals 0 and \(R=0\) if the limsup is infinite.
3. The ratio of coefficients is \(1/4\), so \(R=4\), center \(c=1\).
4. \(\limsup(1/n)^{1/n}=1\), so \(R=1\).
5. At \(x=1\), the alternating harmonic series converges conditionally; at \(x=-1\), the negative harmonic series diverges. The interval of convergence is \((-1,1]\).
6. Both \(x=1\) and \(x=-1\) converge absolutely because \(\sum1/n^2\) converges.
7. Absolute convergence holds when the series of absolute values converges; conditional convergence holds when the original series converges but the series of absolute values diverges.
8. Both the differentiated series and the antiderivative series have the same radius \(R\); behavior at the endpoints may differ.
9. The ratio of coefficients goes to 0, so \(R=\infty\).
10. It is necessary to check that the Taylor remainder goes to 0 in the domain under consideration; the existence of derivatives is not sufficient to guarantee the series equals the function.

## Conclusion

A power series \(\sum a_n(x-c)^n\) represents a sum depending on the input \(x\). The radius of convergence \(R\) determines the region of absolute convergence inside \(|x-c|<R\) and the region of divergence outside \(|x-c|>R\); the two endpoints must be tested separately using numerical series tests. Cauchy–Hadamard and the ratio test help find the radius, while convergence theorems allow term-by-term differentiation and integration inside the interval of convergence. These tools form the foundation for Taylor series, numerical approximation, and generating functions in mathematical analysis and computer science.
