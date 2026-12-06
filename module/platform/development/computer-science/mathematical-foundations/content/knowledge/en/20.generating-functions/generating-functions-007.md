# Solving recurrence relations with generating functions

A recurrence relation describes the current term of a sequence through earlier terms. We can compute terms one by one, but that approach often does not reveal the closed-form formula or the growth rate of the sequence. **Generating functions** turn an entire sequence into a power series, in which the term \(a_n\) becomes the coefficient of \(x^n\). When transforming the recurrence relation, we typically obtain an algebraic equation in the generating function; solving that equation and then extracting coefficients yields the formula for the sequence.

For a sequence \(a_0,a_1,a_2,\ldots\), the ordinary generating function is defined as:

\[
A(x)=\sum_{n=0}^{\infty}a_nx^n
=a_0+a_1x+a_2x^2+\cdots
\]

For example, the geometric sequence \(a_n=r^n\) has generating function:

\[
A(x)=\sum_{n=0}^{\infty}r^nx^n
=\frac{1}{1-rx}
\]

In this lesson, we build the method for converting linear recurrences into generating function equations, handling initial conditions and non-homogeneous parts, and solving via partial fractions. Examples include the Fibonacci sequence, the number of binary strings without two consecutive 1 bits, and Catalan numbers. This is an important tool of the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module for solving recurrences, counting discrete structures, and analyzing algorithms.

## 1. Ordinary generating function of a sequence

Given a sequence of numbers:

\[
a_0,a_1,a_2,\ldots
\]

The **ordinary generating function** (OGF) of the sequence is:

\[
\boxed{A(x)=\sum_{n\ge0}a_nx^n}
\]

Where \(x\) is the formal variable, and \(a_n\) is the coefficient standing in front of \(x^n\).

We write:

\[
[x^n]A(x)=a_n
\]

The notation \([x^n]\) means extracting the coefficient of \(x^n\) in the power series. Therefore, solving a problem with generating functions usually consists of two tasks: finding the expression \(A(x)\), and then extracting the coefficient to recover \(a_n\).

### 1.1. Simple examples

If:

\[
a_n=1\qquad(n\ge0)
\]

then:

\[
A(x)=1+x+x^2+x^3+\cdots
\]

By the formal geometric progression formula:

\[
\boxed{A(x)=\frac{1}{1-x}}
\]

If:

\[
a_n=2^n
\]

then:

\[
A(x)=1+2x+4x^2+8x^3+\cdots
=\boxed{\frac{1}{1-2x}}
\]

If:

\[
a_0=0,\quad a_n=1\ (n\ge1)
\]

then:

\[
A(x)=x+x^2+x^3+\cdots
=\frac{x}{1-x}
\]

These formulas can be understood in two ways:

- **Formal:** two series are equal if the coefficients of every power \(x^n\) are equal.
- **Analytic:** the series converges to a function when \(x\) lies in the domain of convergence.

When solving recurrences, the formal interpretation is usually sufficient. We do not need to assume the series converges at a specific numerical value of \(x\).

## 2. Basic transformations of generating functions

To turn a recurrence relation into an algebraic equation, we need to know how to shift indices, multiply by \(x\), and add or multiply series.

### 2.1. Index shifting

If:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

then:

\[
xA(x)=\sum_{n\ge0}a_nx^{n+1}
=\sum_{n\ge1}a_{n-1}x^n
\]

Similarly:

\[
x^2A(x)=\sum_{n\ge2}a_{n-2}x^n
\]

In general:

\[
\boxed{x^kA(x)=\sum_{n\ge k}a_{n-k}x^n}
\]

This is the most important transformation when handling recurrences: a backward-indexed term \(a_{n-k}\) is represented by multiplying the generating function by \(x^k\).

### 2.2. Subtracting initial terms when changing summation bounds

If we only want to sum from \(n=k\), we drop the initial terms:

\[
\sum_{n\ge k}a_nx^n
=A(x)-(a_0+a_1x+\cdots+a_{k-1}x^{k-1})
\]

Compactly written:

\[
\boxed{
\sum_{n\ge k}a_nx^n
=A(x)-\sum_{j=0}^{k-1}a_jx^j
}
\]

This explains why initial conditions appear in the numerator of the rational function after solving the recurrence.

### 2.3. Formal derivative

The derivative of an ordinary generating function is:

\[
A'(x)=\sum_{n\ge1}na_nx^{n-1}
\]

Multiplying by \(x\):

\[
\boxed{xA'(x)=\sum_{n\ge0}na_nx^n}
\]

Therefore, if a recurrence contains factors of \(n\), \(n^2\), or polynomial expressions in the index, formal differentiation can help represent the corresponding sums.

Example:

\[
\sum_{n\ge0}(n+1)a_nx^n
=A(x)+xA'(x)
\]

because the coefficient of \(x^n\) on the right-hand side is \(a_n+na_n=(n+1)a_n\).

### 2.4. Product of two generating functions and convolution

Given:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n
\]

When multiplying two series:

\[
A(x)B(x)
=\sum_{n\ge0}\left(\sum_{i=0}^{n}a_i b_{n-i}\right)x^n
\]

Therefore:

\[
\boxed{
[x^n]A(x)B(x)=\sum_{i=0}^{n}a_i b_{n-i}
}
\]

The sum on the right-hand side is called convolution. It arises naturally when an object is formed by combining two parts whose sizes add up to \(n\).

For example, if the number of ways to form an object of size \(n\) equals the sum of ways to split it into a left part of size \(i\) and a right part of size \(n-i\), the product of two generating functions can describe that combination.

## 3. Converting a linear recurrence into a generating function equation

Consider a linear recurrence of order \(k\):

\[
a_n=c_1a_{n-1}+c_2a_{n-2}
+\cdots+c_ka_{n-k}+f_n
\qquad(n\ge k)
\]

Where \(c_1,\ldots,c_k\) are constants, \(f_n\) is the non-homogeneous part, and there are \(k\) initial conditions:

\[
a_0,a_1,\ldots,a_{k-1}
\]

Set:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

and define the sum of the non-homogeneous part starting from the recurrence threshold:

\[
F_k(x)=\sum_{n\ge k}f_nx^n
\]

Multiply the recurrence by \(x^n\), then sum for all \(n\ge k\):

\[
\sum_{n\ge k}a_nx^n
=
\sum_{j=1}^{k}c_j
\sum_{n\ge k}a_{n-j}x^n
+F_k(x)
\]

The left-hand side is:

\[
A(x)-\sum_{j=0}^{k-1}a_jx^j
\]

For each \(j\), the sum on the right-hand side is index-shifted:

\[
\sum_{n\ge k}a_{n-j}x^n
=x^j\left(
A(x)-\sum_{i=0}^{k-j-1}a_ix^i
\right)
\]

Adopt the convention that an empty sum equals 0. Substituting in, we get:

\[
\begin{aligned}
A(x)-\sum_{i=0}^{k-1}a_ix^i
={}&\sum_{j=1}^{k}c_jx^j
\left(A(x)-\sum_{i=0}^{k-j-1}a_ix^i\right)\\
&+F_k(x)
\end{aligned}
\]

Move terms containing \(A(x)\) to one side:

\[
\boxed{
\left(1-\sum_{j=1}^{k}c_jx^j\right)A(x)
=
\sum_{i=0}^{k-1}a_ix^i
-\sum_{j=1}^{k}c_jx^j
\sum_{i=0}^{k-j-1}a_ix^i
+F_k(x)
}
\]

The right-hand side contains only initial conditions, recurrence coefficients, and the generating function of the non-homogeneous part. Therefore we can solve algebraically for \(A(x)\).

### 3.1. Homogeneous recurrence case

If \(f_n=0\), we have:

\[
F_k(x)=0
\]

Therefore:

\[
A(x)=
\frac{
\displaystyle
\sum_{i=0}^{k-1}a_ix^i
-\sum_{j=1}^{k}c_jx^j
\sum_{i=0}^{k-j-1}a_ix^i
}{
1-c_1x-c_2x^2-\cdots-c_kx^k
}
\]

This is a rational function: a ratio of two polynomials. This property explains why linear recurrences with constant coefficients have rational ordinary generating functions.

### 3.2. Second-order recurrence

With:

\[
a_n=pa_{n-1}+qa_{n-2}+f_n
\qquad(n\ge2)
\]

we have:

\[
A(x)-a_0-a_1x
=px(A(x)-a_0)+qx^2A(x)+F_2(x)
\]

Hence:

\[
\boxed{
A(x)=
\frac{a_0+(a_1-pa_0)x+F_2(x)}
{1-px-qx^2}
}
\]

This formula is a convenient form for solving many second-order recurrences. One must preserve the initial conditions and the starting bound \(n=2\); omitting them will make the numerator wrong.

## 4. Example 1: solving the Fibonacci sequence using generating functions

The Fibonacci sequence is defined by:

\[
F_0=0,\qquad F_1=1
\]

\[
F_n=F_{n-1}+F_{n-2}\qquad(n\ge2)
\]

Set the generating function:

\[
F(x)=\sum_{n\ge0}F_nx^n
\]

Multiply the recurrence by \(x^n\), sum from \(n=2\) onward:

\[
\sum_{n\ge2}F_nx^n
=
\sum_{n\ge2}F_{n-1}x^n
+
\sum_{n\ge2}F_{n-2}x^n
\]

Handle each sum:

\[
\sum_{n\ge2}F_nx^n=F(x)-F_0-F_1x=F(x)-x
\]

\[
\sum_{n\ge2}F_{n-1}x^n=xF(x)
\]

and:

\[
\sum_{n\ge2}F_{n-2}x^n=x^2F(x)
\]

Therefore:

\[
F(x)-x=xF(x)+x^2F(x)
\]

Rearrange:

\[
F(x)(1-x-x^2)=x
\]

Hence the generating function:

\[
\boxed{
F(x)=\frac{x}{1-x-x^2}
}
\]

We have turned a recurrence relation into a rational fraction.

### 4.1. Extracting coefficients to get the closed-form formula

Factor the denominator:

\[
1-x-x^2=(1-\varphi x)(1-\psi x)
\]

with:

\[
\varphi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}
\]

Since \(\varphi-\psi=\sqrt5\), decompose into partial fractions:

\[
F(x)=\frac1{\sqrt5}
\left(
\frac1{1-\varphi x}
-\frac1{1-\psi x}
\right)
\]

Using the geometric expansion:

\[
\frac1{1-rx}=\sum_{n\ge0}r^nx^n
\]

we obtain:

\[
F(x)=
\sum_{n\ge0}
\frac{\varphi^n-\psi^n}{\sqrt5}x^n
\]

Comparing coefficients of \(x^n\):

\[
\boxed{
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}
}
\]

This is Binet's formula. Thus, generating functions not only give a rational expression but also help recover the closed-form formula of the sequence.

### 4.2. Deducing the growth rate

We have \(|\psi|<1\), while \(\varphi>1\). Therefore \(\psi^n\) approaches 0 and the \(\varphi^n\) component dominates:

\[
F_n\sim\frac{\varphi^n}{\sqrt5}
\]

Therefore:

\[
F_n=\Theta(\varphi^n)
\]

The roots of the denominator \(1-x-x^2\) are directly related to the characteristic roots of the recurrence. The characteristic roots are \(\varphi,\psi\), while the roots of the denominator in variable \(x\) are \(1/\varphi,1/\psi\).

## 5. Example 2: non-homogeneous recurrence

Consider the sequence:

\[
a_0=0,\qquad a_n=2a_{n-1}+1
\qquad(n\ge1)
\]

Set:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

Multiply the recurrence by \(x^n\) and sum from \(n=1\):

\[
\sum_{n\ge1}a_nx^n
=
2\sum_{n\ge1}a_{n-1}x^n
+\sum_{n\ge1}x^n
\]

We have:

\[
\sum_{n\ge1}a_nx^n=A(x)-a_0=A(x)
\]

\[
\sum_{n\ge1}a_{n-1}x^n=xA(x)
\]

and:

\[
\sum_{n\ge1}x^n=\frac{x}{1-x}
\]

Therefore:

\[
A(x)=2xA(x)+\frac{x}{1-x}
\]

Solve for \(A(x)\):

\[
A(x)(1-2x)=\frac{x}{1-x}
\]

\[
\boxed{
A(x)=\frac{x}{(1-x)(1-2x)}
}
\]

Decompose into partial fractions:

\[
A(x)=\frac1{1-2x}-\frac1{1-x}
\]

Expand the two geometric series:

\[
A(x)=\sum_{n\ge0}2^nx^n-\sum_{n\ge0}x^n
\]

Compare coefficients:

\[
\boxed{a_n=2^n-1}
\]

We can check \(a_0=0\), \(a_1=1\), \(a_2=3\), \(a_3=7\), matching the recurrence. This example illustrates how generating functions handle the non-homogeneous part \(+1\) by bringing its sum into the equation.

## 6. Example 3: counting binary strings without two consecutive 1 bits

Let \(b_n\) be the number of binary strings of length \(n\) containing no two consecutive 1 bits.

We have:

\[
b_0=1,\qquad b_1=2
\]

For \(n\ge2\), partition valid strings into two groups:

- Strings ending in 0: drop the last bit, and the remainder is a valid string of length \(n-1\). There are \(b_{n-1}\) strings.
- Strings ending in 1: the bit preceding it must be 0. Drop the last two bits 01, and the remainder is a valid string of length \(n-2\). There are \(b_{n-2}\) strings.

Since the two groups are disjoint and cover all valid strings:

\[
b_n=b_{n-1}+b_{n-2}
\]

This is the Fibonacci recurrence with different initial conditions. Set:

\[
B(x)=\sum_{n\ge0}b_nx^n
\]

Multiply the recurrence by \(x^n\), sum from \(n=2\):

\[
B(x)-1-2x=x(B(x)-1)+x^2B(x)
\]

Rearrange:

\[
B(x)(1-x-x^2)=1+x
\]

Thus:

\[
\boxed{
B(x)=\frac{1+x}{1-x-x^2}
}
\]

Since \(b_0=1,b_1=2\) and it shares the Fibonacci recurrence, we have:

\[
b_n=F_{n+2}
\]

Example:

| Length \(n\) | Valid strings \(b_n\) |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 3 |
| 3 | 5 |
| 4 | 8 |
| 5 | 13 |

The counting problem shows that generating functions connect a combinatorial structure with an arithmetic recurrence. Case-splitting on the last bit creates the recurrence; the generating function solves the recurrence and gives a rational expression.

## 7. Partial fractions and coefficient extraction

After finding \(A(x)\), the goal is to determine the coefficient \([x^n]A(x)\). If \(A(x)\) is a rational function, we usually factor the denominator into linear or quadratic factors and then use partial fractions.

### 7.1. Distinct linear factors

If:

\[
A(x)=\frac{P(x)}
{(1-r_1x)(1-r_2x)}
\]

and the two factors are distinct, we can write:

\[
A(x)=\frac{C_1}{1-r_1x}
+\frac{C_2}{1-r_2x}
\]

Since:

\[
\frac1{1-r_ix}=\sum_{n\ge0}r_i^nx^n
\]

we get:

\[
\boxed{a_n=C_1r_1^n+C_2r_2^n}
\]

This is precisely the solution form obtained from the characteristic equation.

With \(k\) distinct linear factors, the similar formula is:

\[
A(x)=\sum_{i=1}^{k}\frac{C_i}{1-r_ix}
\]

and:

\[
a_n=\sum_{i=1}^{k}C_ir_i^n
\]

provided the fraction is proper and the numerator has appropriate degree. If the numerator has degree greater than or equal to the denominator, polynomial division must be done first before decomposing the proper fraction part.

### 7.2. Repeated factors

If the denominator contains \((1-rx)^m\), partial fractions have the components:

\[
\frac{C_1}{1-rx}
+\frac{C_2}{(1-rx)^2}
+\cdots+
\frac{C_m}{(1-rx)^m}
\]

We use the binomial expansion:

\[
\frac1{(1-rx)^m}
=
\sum_{n\ge0}
\binom{n+m-1}{m-1}r^nx^n
\]

Therefore the coefficient has the form of a combination of expressions:

\[
\binom{n+m-1}{m-1}r^n
\]

Since the binomial coefficient in \(n\) is a polynomial of degree \(m-1\), the corresponding solution has the form:

\[
P_{m-1}(n)r^n
\]

where \(P_{m-1}\) is a polynomial of degree at most \(m-1\). This corresponds to repeated roots in the characteristic equation method.

### 7.3. Denominator with quadratic factors irreducible over the reals

If the denominator has a pair of complex conjugate roots, we can factor over complex numbers or keep real quadratic factors. When factoring over complex numbers, conjugate components combine into a real sequence of the form:

\[
\rho^n\left(C\cos(n\theta)+D\sin(n\theta)\right)
\]

Therefore rational generating functions still yield a closed-form formula, even when the characteristic roots are not real.

## 8. How are generating functions and characteristic equations related?

For a homogeneous recurrence:

\[
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}
\]

the denominator of the ordinary generating function is:

\[
Q(x)=1-c_1x-c_2x^2-\cdots-c_kx^k
\]

The characteristic equation of the recurrence is:

\[
p(r)=r^k-c_1r^{k-1}-\cdots-c_k=0
\]

The two expressions are related by:

\[
\boxed{Q(x)=x^kp(1/x)}
\]

if \(x\ne0\), and this equality also holds as a polynomial identity after expansion.

Therefore, if \(r\) is a nonzero characteristic root, then \(x=1/r\) is a root of the denominator \(Q(x)\). A characteristic root large in modulus corresponds to a pole closer to the origin in the complex plane, and usually determines the growth rate of the coefficients.

The Fibonacci example has:

\[
p(r)=r^2-r-1
\]

and:

\[
Q(x)=1-x-x^2
\]

The roots of \(p\) are \(\varphi,\psi\), while the roots of \(Q\) are \(1/\varphi,1/\psi\).

This relationship shows that the two ways of solving recurrences — characteristic equation and generating functions — are compatible perspectives. The characteristic equation focuses on the powers \(r^n\); generating functions focus on rational fractions with denominators containing \(1-rx\).

## 9. Example 4: Catalan numbers and nonlinear recurrences

Not all recurrences are linear. Generating functions are also especially useful for recurrences containing product sums, because multiplying two generating functions produces convolution.

The Catalan sequence is defined by:

\[
C_0=1
\]

and for \(n\ge1\):

\[
C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i}
\]

Set:

\[
C(x)=\sum_{n\ge0}C_nx^n
\]

We multiply the recurrence by \(x^n\) and sum from \(n=1\):

\[
\sum_{n\ge1}C_nx^n
=
\sum_{n\ge1}\sum_{i=0}^{n-1}
C_iC_{n-1-i}x^n
\]

The left-hand side is:

\[
C(x)-C_0=C(x)-1
\]

The right-hand side is \(xC(x)^2\), because the coefficient of \(x^{n-1}\) in \(C(x)^2\) is precisely:

\[
\sum_{i=0}^{n-1}C_iC_{n-1-i}
\]

Therefore:

\[
C(x)-1=xC(x)^2
\]

or:

\[
\boxed{C(x)=1+xC(x)^2}
\]

This is a quadratic algebraic equation in \(C(x)\).

### 9.1. Solving the generating function equation

Rearrange:

\[
xC(x)^2-C(x)+1=0
\]

Using the quadratic formula:

\[
C(x)=\frac{1\pm\sqrt{1-4x}}{2x}
\]

We choose the minus sign because the generating function must have constant coefficient \(C_0=1\) and have no pole at \(x=0\):

\[
\boxed{
C(x)=\frac{1-\sqrt{1-4x}}{2x}
}
\]

Using the generalized binomial expansion of the square root, we obtain:

\[
\boxed{
C_n=\frac1{n+1}\binom{2n}{n}
}
\]

The first Catalan numbers are:

\[
1,\ 1,\ 2,\ 5,\ 14,\ 42,\ 132,\ldots
\]

### 9.2. What structures do Catalan numbers count?

Catalan numbers appear in many combinatorial problems with the same recursive structure, such as:

- The number of ways to parenthesize a product of \(n+1\) factors correctly.
- The number of full binary trees with \(n\) internal nodes matching the counting convention.
- The number of Dyck paths with \(n\) up-steps and \(n\) down-steps, never going below level 0.
- The number of ways to triangulate a convex polygon with \(n+2\) vertices using non-intersecting diagonals.

The common feature is that a structure can be split into two substructures whose sizes add up according to a rule. Convolution in the recurrence is precisely the multiplication of two generating functions.

### 9.3. Growth rate of Catalan numbers

From the closed-form formula and Stirling's approximation:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n
\]

we deduce:

\[
\binom{2n}{n}\sim\frac{4^n}{\sqrt{\pi n}}
\]

Therefore:

\[
\boxed{
C_n\sim\frac{4^n}{\sqrt{\pi}\,n^{3/2}}
}
\]

The result shows that Catalan numbers grow exponentially with base 4, accompanied by a polynomial factor \(n^{-3/2}\). The generating function also reveals this through its singularity closest to the origin at \(x=1/4\).

## 10. Rational generating functions and growth rates

For homogeneous linear recurrences with constant coefficients, the ordinary generating function is a rational function. The factors of the denominator determine the form of the coefficients.

Suppose the denominator factors as:

\[
Q(x)=\prod_{i=1}^{s}(1-r_ix)^{m_i}
\]

where the \(r_i\) are distinct and \(m_i\) are multiplicities. After partial fraction decomposition, the sequence has the finite sum form:

\[
a_n=\sum_{i=1}^{s}P_i(n)r_i^n
\]

where \(P_i(n)\) is a polynomial of degree at most \(m_i-1\).

If there is a single dominant characteristic root \(r\) with largest modulus and its corresponding coefficient is nonzero, the component \(P(n)r^n\) usually determines the order of growth. If multiple roots have the same largest modulus, components may oscillate or cancel, requiring closer analysis.

### 10.1. From radius of convergence to coefficient growth

If viewing the generating function as an analytic series, the radius of convergence \(R\) relates to the coefficient growth rate via the Cauchy–Hadamard formula:

\[
\frac1R=\limsup_{n\to\infty}|a_n|^{1/n}
\]

For a rational function, the radius of convergence equals the distance from the origin to the nearest pole, if that pole is not canceled by the numerator.

For instance, Fibonacci has its pole closest to the origin at \(x=1/\varphi\), so:

\[
\limsup_{n\to\infty}|F_n|^{1/n}=\varphi
\]

This agrees with \(F_n=\Theta(\varphi^n)\).

For Catalan numbers, the nearest singularity is \(x=1/4\), so the exponential growth base is 4. The square-root part at the singularity creates an additional polynomial factor \(n^{-3/2}\).

One must distinguish two levels of conclusion: the radius of convergence usually determines the exponential rate via \(\limsup\), whereas to get a full asymptotic like \(a_n\sim c\,r^n n^\alpha\), one must analyze the type of singularity and local coefficients.

## 11. Ordinary generating functions and exponential generating functions

Ordinary generating functions use coefficients \(a_n\) directly:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

Exponential generating functions (EGF) are defined as:

\[
\boxed{
\widehat A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}
}
\]

Ordinary generating functions are usually suitable for unlabeled structures or recurrences based on size combination. Exponential generating functions are usually suitable for labeled structures, where label permutations play an important role.

For example, the number of permutations of \(n\) elements is \(a_n=n!\). Its ordinary generating function is:

\[
\sum_{n\ge0}n!x^n
\]

which has radius of convergence 0. Meanwhile, its exponential generating function is:

\[
\sum_{n\ge0}n!\frac{x^n}{n!}
=\sum_{n\ge0}x^n
=\frac1{1-x}
\]

This difference shows that choosing the type of generating function affects transformations and analyzability. This lesson focuses on ordinary generating functions for solving recurrence relations; one should not insert \(n!\) into the denominator of an ordinary generating function if the recurrence formula is being handled with an OGF.

## 12. Workflow for solving recurrences with generating functions

When encountering a recurrence relation, follow these steps:

1. **Clearly record the sequence and initial conditions:** identify \(a_0,a_1,\ldots\) and the starting index of the recurrence.
2. **Define the generating function:** set \(A(x)=\sum_{n\ge0}a_nx^n\).
3. **Multiply the recurrence by \(x^n\):** ensure every term is multiplied by the corresponding power.
4. **Sum over the exact index domain:** if the recurrence starts at \(n=k\), separate the initial terms from \(A(x)\).
5. **Shift indices:** turn \(\sum a_{n-j}x^n\) into \(x^jA(x)\) and subtract missing terms.
6. **Reduce to an algebraic equation:** group components containing \(A(x)\) on one side.
7. **Solve for the generating function:** use partial fractions, algebraic equations, or appropriate expansion tools.
8. **Extract coefficients:** take \([x^n]A(x)\) to find the formula for \(a_n\).
9. **Verify:** substitute the initial values into the formula and check against the recurrence.
10. **Analyze growth:** examine roots of the denominator, the pole closest to the origin, or asymptotic coefficient methods.

A quick checklist:

| Question | Purpose |
|---|---|
| At which \(n\) does the recurrence start? | Avoid omitting initial conditions |
| Were indices shifted properly? | Preserve the coefficient of each power |
| Was the non-homogeneous part added? | Do not lose the forcing component |
| Was the generating function solved accurately? | Have the exact expression \(A(x)\) |
| Were coefficients extracted? | Obtain the formula of the sequence |
| Were the first few terms checked? | Catch algebraic and index errors |

## 13. Common mistakes

1. **Ignoring initial conditions:** when summing from \(n=k\), one must subtract the exact first \(k\) terms from the generating function.
2. **Wrong index shifting:** \(\sum_{n\ge k}a_{n-j}x^n\) equals \(x^j\) times the sum starting from index \(k-j\), not always \(x^jA(x)\) intact.
3. **Forgetting the non-homogeneous part:** if the recurrence has \(f_n\), one must add \(F_k(x)=\sum_{n\ge k}f_nx^n\).
4. **Confusing the generating function with the sequence:** \(A(x)\) is the series containing all coefficients; to get \(a_n\), one must extract \([x^n]A(x)\).
5. **Using the geometric progression formula without formal consideration:** \(\frac1{1-rx}\) is understood as the formal series \(\sum r^nx^n\); if considering analytic convergence, the additional condition \(|rx|<1\) is needed.
6. **Partial fraction decomposition missing repeated factors:** if the denominator has \((1-rx)^m\), all powers from 1 to \(m\) must be included.
7. **Choosing the wrong branch when solving an algebraic equation:** for a generating function, the branch must match the initial conditions and expansion at \(x=0\).
8. **Using OGF for labeled problems without considering EGF:** the two types of generating functions encode coefficients differently.
9. **Deducing growth rate from a pole without checking the numerator:** a pole can be canceled if numerator and denominator share a common factor.
10. **Equating exponential rate with the full formula:** the radius of convergence gives information about the exponential rate, but does not by itself determine polynomial factors or asymptotic constants.

## 14. Self-check exercises

**Exercise 1.** Find the ordinary generating function of the sequence \(a_n=3^n\).

**Answer:**

\[
A(x)=\sum_{n\ge0}3^nx^n=\frac1{1-3x}
\]

**Exercise 2.** Solve the recurrence:

\[
a_0=1,\qquad a_n=a_{n-1}+2
\quad(n\ge1)
\]

**Hint:** Multiply the recurrence by \(x^n\), sum from \(n=1\), use \(\sum_{n\ge1}x^n=x/(1-x)\).

**Answer:** We have:

\[
A(x)-1=xA(x)+\frac{2x}{1-x}
\]

so:

\[
A(x)=\frac{1+x}{(1-x)^2}
\]

Since \((1-x)^{-2}=\sum_{n\ge0}(n+1)x^n\), it follows that:

\[
a_n=2n+1
\]

**Exercise 3.** A binary string of length \(n\) has no two consecutive 1 bits. Write the recurrence and initial conditions.

**Answer:** \(b_0=1,b_1=2\), and \(b_n=b_{n-1}+b_{n-2}\) for \(n\ge2\). The generating function is:

\[
B(x)=\frac{1+x}{1-x-x^2}
\]

**Exercise 4.** Why does the product of two generating functions produce a convolution sum?

**Answer:** When multiplying two series, the coefficient of \(x^n\) comes from all pairs of exponents \(i,j\) satisfying \(i+j=n\), so it equals \(\sum_{i=0}^{n}a_i b_{n-i}\).

**Exercise 5.** What equation does the generating function of the Catalan sequence satisfy?

**Answer:**

\[
C(x)=1+xC(x)^2
\]

and the solution with constant coefficient equal to 1 is:

\[
C(x)=\frac{1-\sqrt{1-4x}}{2x}
\]

## Conclusion

Ordinary generating functions turn a sequence \(a_0,a_1,\ldots\) into a series:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

By multiplying by \(x^k\), subtracting initial terms, and using convolution, we can convert a recurrence relation into an algebraic equation in \(A(x)\). For linear recurrences with constant coefficients, the ordinary generating function is a rational function; partial fraction decomposition followed by coefficient extraction gives a closed-form formula. For recurrences containing product sums such as the Catalan sequence, generating function multiplication creates a nonlinear algebraic equation.

This method links recurrences, characteristic equations, structure counting, and growth rates. When applying it, it is crucial to keep initial conditions, summation bounds, and non-homogeneous parts exact; after finding the generating function, one must extract coefficients and verify the formula against the original recurrence.
