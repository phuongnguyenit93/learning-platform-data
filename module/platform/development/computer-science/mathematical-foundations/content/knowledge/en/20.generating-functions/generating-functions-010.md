# Formal manipulation vs. analytic convergence

## 1. Two interpretations of a generating function

In discrete mathematics, a generating function is a tool for representing a sequence of numbers by the coefficients of a power series. For a sequence \((a_n)_{n\ge0}\), we write

\[
A(x)=\sum_{n\ge0}a_nx^n.
\]

This expression can be interpreted in two different ways:

- **Formal generating function:** \(A(x)\) is a sequence of coefficients written in series form. We manipulate coefficients according to algebraic rules, without needing to assign numerical values to \(x\) and without requiring the series to converge.
- **Analytic power series:** \(A(x)\) is viewed as an infinite sum at specific values of \(x\). In that case, one must determine the domain of convergence and check conditions so that transformations preserve the value of the sum.

These two interpretations often use the same notation, yet the questions they answer are different. Formal generating functions help encode and solve discrete relations using coefficient algebra. The analytic interpretation allows evaluating series, studying functions, growth rates, and coefficient estimates.

In mathematical foundations for computer science, distinguishing the two interpretations helps us turn sequences and recurrences into algebraic expressions without drawing false conclusions about the value of an infinite series.

## 2. Formal generating functions

Let \(R\) be a coefficient ring, such as \(\mathbb Z\), \(\mathbb Q\), \(\mathbb R\), or \(\mathbb C\). A formal power series is an expression

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
=\sum_{n\ge0}a_nx^n,\qquad a_n\in R.
\]

The set of such series is denoted \(R[[x]]\). In the formal interpretation, \(x\) is an algebraic symbol. We do not need to ask what \(x\) equals, nor do we need to sum infinitely many real or complex numbers.

Two formal series are equal if and only if coefficients of the same degree are equal:

\[
A(x)=B(x)
\quad\Longleftrightarrow\quad
a_n=b_n\ \text{for all }n\ge0.
\]

This is the most important criterion for proving a formal identity: comparing coefficients, or performing algebraic transformations using operations already defined on series.

### 2.1. Formal addition and multiplication

With

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n,
\]

the sum is defined coefficient by coefficient:

\[
A(x)+B(x)=\sum_{n\ge0}(a_n+b_n)x^n.
\]

The product is defined via the Cauchy product:

\[
A(x)B(x)=\sum_{n\ge0}c_nx^n,
\qquad
c_n=\sum_{k=0}^{n}a_kb_{n-k}.
\]

A notable point is that for each degree \(n\), the sum computing \(c_n\) has only \(n+1\) terms. Therefore, each coefficient of the product is determined by a finite addition; there is no need to assume convergence of an infinite sum at some value of \(x\).

**Example.** Consider

\[
A(x)=1+x+x^2+\cdots,\qquad B(x)=1-x.
\]

The degree-0 coefficient of the product equals 1. For every degree \(n\ge1\), the coefficient is \(1-1=0\). Therefore, in \(R[[x]]\),

\[
\boxed{(1-x)(1+x+x^2+\cdots)=1}.
\]

This is a formal identity, proved by coefficients.

### 2.2. Formal derivative and integral

The formal derivative is defined by

\[
A'(x)=\sum_{n\ge1}na_nx^{n-1}.
\]

If coefficients belong to \(\mathbb Q\), \(\mathbb R\), or \(\mathbb C\), the formal integral with integration constant equal to 0 is defined by

\[
\int A(x)\,dx
=\sum_{n\ge0}\frac{a_n}{n+1}x^{n+1}.
\]

These operations only change coefficients and exponents. They do not require the original series to converge. When working over a ring of positive characteristic, note that division by \(n+1\) may not exist; therefore defining integration as above requires a suitable coefficient field or corresponding invertibility condition.

### 2.3. Formal inverse

A series \(A(x)\) has a formal multiplicative inverse when the constant coefficient \(a_0\) is invertible in the coefficient ring. If

\[
A(x)B(x)=1,\qquad B(x)=\sum_{n\ge0}b_nx^n,
\]

then comparing coefficients gives

\[
b_0=a_0^{-1}
\]

and for \(n\ge1\),

\[
b_n=-a_0^{-1}\sum_{k=1}^{n}a_kb_{n-k}.
\]

Thus, the coefficients of the inverse are determined sequentially by a finite recurrence.

**Example.** Since the constant coefficient of \(1-x\) equals 1, this series has a formal inverse:

\[
\frac{1}{1-x}=1+x+x^2+\cdots
\]

The fraction bar here denotes the inverse in the ring of formal series. It does not yet assert that the infinite sum has a value at every number \(x\).

### 2.4. Formal composition

Given

\[
F(x)=\sum_{n\ge0}a_nx^n,\qquad
G(x)=\sum_{n\ge0}b_nx^n.
\]

The composition \(F(G(x))\) is formally well-defined if \(G(0)=0\), that is, \(b_0=0\). Then, the power \(G(x)^k\) has lowest degree at least \(k\). Therefore, the coefficient of \(x^n\) in

\[
F(G(x))=\sum_{k\ge0}a_kG(x)^k
\]

only receives contributions from \(k\le n\), and is thus computed by a finite sum.

If \(G(0)\ne0\), a low coefficient of the expression above may receive contributions from infinitely many values of \(k\). That sum does not automatically make sense in \(R[[x]]\). In the case where \(F\) is a polynomial, composition is still defined because there are only finitely many terms.

## 3. Convergence of power series

When viewing the series

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

as a numerical series at \(x\in\mathbb C\), we need to examine the partial sums

\[
S_N(x)=\sum_{n=0}^{N}a_nx^n.
\]

The series converges at \(x\) if the sequence of partial sums \(S_N(x)\) has a finite limit as \(N\to\infty\). If there is no such limit, the series diverges at \(x\).

### 3.1. Radius of convergence

Every complex power series has a radius of convergence \(R\), with \(0\le R\le\infty\). The Cauchy–Hadamard formula states

\[
\boxed{
\frac{1}{R}=\limsup_{n\to\infty}|a_n|^{1/n}
}.
\]

Adopt the conventions \(1/0=\infty\) and \(1/\infty=0\).

- If \(|x|<R\), the series converges absolutely.
- If \(|x|>R\), the series diverges.
- If \(|x|=R\), the radius formula is inconclusive; each boundary point must be examined individually.

Therefore, the radius of convergence determines an open disk around the origin, but does not by itself determine what happens on the boundary circle.

### 3.2. Examples of different domains of convergence

**Geometric series.** With

\[
A(x)=1+x+x^2+\cdots,
\]

we have \(a_n=1\), so the radius of convergence equals 1. The series converges absolutely when \(|x|<1\), and in that case

\[
\sum_{n\ge0}x^n=\frac{1}{1-x}.
\]

If \(|x|\ge1\), the term \(x^n\) does not approach 0 (on the unit circle it has modulus 1), so the series diverges. The fraction formula can still be viewed as a rational function at many other points, yet at points outside the disk of convergence, it is not the sum of the original geometric series.

**Series with radius 0.** Consider

\[
B(x)=\sum_{n\ge0}n!x^n.
\]

We have \(\limsup (n!)^{1/n}=\infty\), so the radius of convergence equals 0. This series is still a valid element of \(\mathbb R[[x]]\) or \(\mathbb C[[x]]\), yet does not converge at any \(x\ne0\). This is a direct example showing that a formal series does not necessarily define an analytic function in a neighborhood of the origin.

**Boundary points need separate examination.** The series

\[
\sum_{n\ge1}\frac{(-1)^{n+1}}{n}x^n
\]

has radius of convergence 1. At \(x=1\), the series converges conditionally; at \(x=-1\), the series becomes the negative harmonic series and diverges. Two points have the same modulus but different behavior.

## 4. When are analytic transformations valid?

Inside the disk \(|x|<R\), a power series converges absolutely and converges uniformly on every smaller closed disk. These properties allow carrying out many familiar transformations of analysis.

### 4.1. Addition and multiplication

If two power series have radii of convergence \(R_A\) and \(R_B\) respectively, their sum converges in the intersection of the two disks of convergence. The product can be computed via the Cauchy product in that domain:

\[
A(x)B(x)
=\sum_{n\ge0}
\left(\sum_{k=0}^{n}a_kb_{n-k}\right)x^n.
\]

Here, absolute convergence guarantees that grouping and rearranging terms is valid. In formal algebra, the Cauchy product is valid because each coefficient is just a finite sum; in analysis, we must also ensure the series sums are meaningful and changing order does not alter the value.

### 4.2. Term-by-term differentiation and integration

Inside the disk of convergence, a power series can be differentiated term by term:

\[
A'(x)=\sum_{n\ge1}na_nx^{n-1}.
\]

The derivative series has the same radius of convergence as the original series. Similarly, term-by-term integration over a domain inside the disk of convergence gives

\[
\int_0^x A(t)\,dt
=\sum_{n\ge0}\frac{a_n}{n+1}x^{n+1}.
\]

These are analytic theorems about power series. They explain why the result of formal differentiation and integration is also the Taylor representation of the corresponding functions within the domain of convergence.

### 4.3. Inverse and division

If \(A(x)\) converges near 0 and \(a_0\ne0\), the function \(A(x)\) is continuous at 0 and therefore nonzero in a sufficiently small neighborhood of 0. Thus, the function \(1/A(x)\) is analytic in that neighborhood and has a Taylor expansion.

The Taylor coefficients of the analytic inverse coincide with the coefficients found by the formal inverse recurrence. This conclusion requires the condition \(a_0\ne0\) and a neighborhood where the denominator is nonzero.

### 4.4. Composition

In formal algebra, the condition \(G(0)=0\) guarantees that each coefficient of \(F(G(x))\) depends on only finitely many coefficients of \(F\) and \(G\).

In analysis, we must also ensure \(F\) converges at the values \(G(x)\) under consideration. A commonly used sufficient condition is that \(F\) converges in \(|z|<R_F\), \(G\) is analytic near 0, \(G(0)=0\), and we choose a neighborhood small enough so that \(|G(x)|<R_F\). Then the composition defines an analytic function near 0.

## 5. A formal identity does not allow arbitrary value substitution

The identity

\[
(1-x)(1+x+x^2+\cdots)=1
\]

holds in the ring of formal series. When viewing the series as an analytic sum, we only have

\[
1+x+x^2+\cdots=\frac{1}{1-x}
\qquad\text{when }|x|<1.
\]

If we substitute \(x=2\), the right-hand side of the rational expression equals \(-1\), yet the series

\[
1+2+4+8+\cdots
\]

diverges because the terms do not approach 0. Therefore, one cannot say this series sums to \(-1\) at \(x=2\).

The rational function \(1/(1-x)\) can be evaluated at \(x=2\). Extending the function expression to that point is a separate analytic operation; it does not turn the original geometric series into a convergent series at that point.

This is an important distinction:

- **Formal identity** compares coefficients of two series.
- **Analytic function identity** compares values of two functions in a domain where the relevant series converge.
- **Analytic continuation** can extend a function beyond its original disk of convergence, but does not assert that the original Taylor series converges at every point extended to.

## 6. Example: formal generating function of the Fibonacci sequence

Given the Fibonacci sequence defined by

\[
F_0=0,\qquad F_1=1,\qquad
F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

Set the formal generating function

\[
F(x)=\sum_{n\ge0}F_nx^n.
\]

From the recurrence, we have

\[
\begin{aligned}
F(x)
&=x+\sum_{n\ge2}(F_{n-1}+F_{n-2})x^n\\
&=x+xF(x)+x^2F(x).
\end{aligned}
\]

Index shifting and multiplying by \(x\) are both valid in the ring of formal series. Rearranging:

\[
(1-x-x^2)F(x)=x.
\]

Since the constant coefficient of \(1-x-x^2\) equals 1, it has a formal inverse. Therefore,

\[
\boxed{F(x)=\frac{x}{1-x-x^2}}
\]

is a formal identity. Expanding the right-hand side at 0 gives coefficients \(0,1,1,2,3,5,8,\ldots\), matching the Fibonacci sequence.

If complex analysis is considered, the denominator equals 0 at two roots

\[
x=\frac{-1+\sqrt5}{2},\qquad
x=\frac{-1-\sqrt5}{2}.
\]

The singularity closest to the origin has modulus \((\sqrt5-1)/2\), so the Taylor series of the generating function has radius of convergence

\[
R=\frac{\sqrt5-1}{2}.
\]

Therefore, the rational expression and the Fibonacci series have the same value in the disk \(|x|<R\). Outside this disk, one cannot assume the Fibonacci series is a convergent sum merely because the rational expression can still be evaluated at a point. For instance, at \(x=1\), the series \(\sum F_n\) diverges, even though the rational expression \(x/(1-x-x^2)\) has value \(-1\).

This example shows the common approach in combinatorics: first solve the problem at the coefficient level using formal algebra; afterward, if evaluating the series or growth rate is needed, analyze the radius of convergence and singularities.

## 7. From radius of convergence to coefficient growth rate

Analytic convergence also provides information about the magnitude of coefficients. If a series has radius of convergence \(R>0\), the Cauchy–Hadamard formula gives

\[
\limsup_{n\to\infty}|a_n|^{1/n}=\frac1R.
\]

Therefore, the radius of convergence tells the \(n\)-th root growth rate of the coefficients. If a generating function has a singularity close to the origin, that point usually dominates the asymptotic growth rate of the coefficients.

However, knowing only the radius of convergence is usually not enough to deduce an exact asymptotic formula. To obtain additional polynomial factors or exact constants, one must analyze the type of singularity and the behavior of the function near that point. This is why analytic generating function methods often combine formal algebra with theorems of complex analysis.

## 8. Workflow for checking a generating function transformation

When transforming a generating function, clearly determine the goal of the calculation:

1. **Only need to find coefficients or solve a recurrence:** work in \(R[[x]]\). Check whether each operation is formally well-defined, especially inverse and composition.
2. **Want to substitute \(x\) with a specific value:** determine the radius of convergence and check that the point lies inside the domain of convergence.
3. **Want to multiply two series as infinite sums:** check absolute convergence or appropriate conditions to apply the Cauchy product.
4. **Want to differentiate or integrate a series:** determine the domain of convergence and use term-by-term differentiation and integration theorems.
5. **Want to compose two functions:** check the formal condition \(G(0)=0\) if working in \(R[[x]]\), and also check that the range of \(G\) lies in the domain of convergence of \(F\) when doing analysis.
6. **Want to use a rational expression outside the disk of convergence:** distinguish the value of the rational function or analytic continuation from the sum of the original Taylor series.

A rigorous way to write it is to explicitly state “identity in \(R[[x]]\)” for coefficient arguments, or explicitly state the domain \(|x|<R\) for identities between functions represented by convergent series.

## 9. Self-check exercises

**Exercise 1.** Explain why the product of two formal series is defined without needing a convergence condition. Write the formula for the degree-\(n\) coefficient of the product.

**Exercise 2.** Find the radius of convergence of the series

\[
\sum_{n\ge0}3^nx^n.
\]

Does the series converge at \(x=1/3\)?

**Exercise 3.** Consider the series \(\sum_{n\ge0}n!x^n\). Is the series a valid formal generating function? What is its radius of convergence?

**Exercise 4.** From the Fibonacci recurrence, explain why transforming into

\[
(1-x-x^2)F(x)=x
\]

is valid in the ring of formal series. Why does the result not allow concluding that the series \(\sum F_n\) converges at \(x=1\)?

**Check answers:**

- Exercise 1: The degree-\(n\) coefficient is \(\sum_{k=0}^{n}a_kb_{n-k}\), a finite sum.
- Exercise 2: \(R=1/3\). At \(x=1/3\), the series becomes \(\sum 1\), so it diverges.
- Exercise 3: Yes. Every coefficient sequence determines a formal series; the radius of convergence equals 0.
- Exercise 4: Multiplying by \(x\) only shifts coefficient indices and each coefficient in the addition is determined by finitely many terms. At \(x=1\), the term \(F_n\) does not approach 0, so the series diverges.

Distinguishing formal and analytic views helps use generating functions for the right purpose: coefficient algebra handles discrete structures and recurrences; convergence theory determines when a series represents a function and when transformations are meaningful in value.
