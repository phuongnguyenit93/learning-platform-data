# Linear constant-coefficient recurrences and characteristic equations

A sequence of numbers can be defined by describing each new element in terms of a number of preceding elements. For example, the Fibonacci sequence satisfies:

\[
F_n=F_{n-1}+F_{n-2}.
\]

This is a **linear constant-coefficient recurrence**: each element is a linear combination of some preceding elements, with coefficients that do not change with the index \(n\).

The characteristic equation turns a recurrence of this kind into the problem of finding the roots of a polynomial. From the roots and their multiplicities, we construct an explicit formula for the sequence, and then determine its growth rate for large \(n\). This method is useful in algorithm analysis, especially when the number of operations, the number of recursive calls, or a cost quantity obeys a linear recurrence.

This lesson belongs to the course **Computer Science Algorithm Analysis**, which studies the correctness, time, and memory of algorithms with respect to input scale. We will analyze homogeneous and non-homogeneous recurrences, distinct and repeated roots, complex roots, how to use initial conditions to determine constants, and how to extract the order of growth from the dominant root.

After this lesson, you will be able to:

- Recognize a linear constant-coefficient recurrence and determine its order.
- Form the characteristic polynomial from a homogeneous recurrence.
- Solve a recurrence when the characteristic polynomial has distinct roots or repeated roots.
- Write a real solution when the polynomial has complex conjugate pairs of roots.
- Use initial conditions to determine the constants in the general solution.
- Find a particular solution for some common non-homogeneous recurrences.
- Deduce the asymptotic growth rate from the root with the largest modulus.
- Recognize when the characteristic-equation method is suitable and when another method is needed.

## 1. What is a linear constant-coefficient recurrence?

A linear constant-coefficient recurrence of order \(k\) has the form:

\[
\boxed{
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}+f(n)
}
\]

with:

- \(a_n\) is the \(n\)-th element of the sequence.
- \(c_1,\ldots,c_k\) are fixed coefficients, independent of \(n\).
- \(f(n)\) is the forcing function, or non-homogeneous term.
- \(k\) is the number of preceding elements used to determine the current element.

Usually, we assume \(c_k\neq0\), so that the recurrence truly has order \(k\), and provide \(k\) initial conditions:

\[
a_0,a_1,\ldots,a_{k-1}.
\]

If \(f(n)=0\), the recurrence is called **homogeneous**:

\[
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}.
\]

If \(f(n)\neq0\), the recurrence is **non-homogeneous**.

### Example of a first-order recurrence

\[
a_n=3a_{n-1},\qquad a_0=2.
\]

Each element equals three times the previous element. The sequence is:

\[
2,\ 6,\ 18,\ 54,\ldots
\]

and has the formula:

\[
a_n=2\cdot3^n.
\]

### Example of a second-order recurrence

\[
a_n=5a_{n-1}-6a_{n-2},
\]

with two initial conditions \(a_0,a_1\). To uniquely determine the sequence, both initial values are needed because each step depends on two preceding elements.

### Why is it called linear?

Preceding elements appear only to the first power and are multiplied by fixed coefficients. Example:

\[
a_n=2a_{n-1}-a_{n-2}+1
\]

is linear, whereas:

\[
a_n=a_{n-1}^2+a_{n-2}
\]

is nonlinear because it has the square of a preceding element.

A recurrence with index-dependent coefficients, such as \(a_n=na_{n-1}\), also does not belong to the constant-coefficient type.

## 2. From a homogeneous recurrence to the characteristic equation

Consider the homogeneous recurrence:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}.
\]

The idea is to try a solution of power form:

\[
a_n=r^n.
\]

Substitute into the recurrence:

\[
r^n=c_1r^{n-1}+c_2r^{n-2}+\cdots+c_kr^{n-k}.
\]

If \(r\neq0\), divide both sides by \(r^{n-k}\):

\[
r^k=c_1r^{k-1}+c_2r^{k-2}+\cdots+c_k.
\]

Moving everything to one side, we obtain the **characteristic equation**:

\[
\boxed{
P(r)=r^k-c_1r^{k-1}-c_2r^{k-2}-\cdots-c_k=0.
}
\]

Each root \(r\) of the characteristic polynomial generates a solution of the form \(r^n\) of the homogeneous recurrence.

For an order-\(k\) recurrence, the characteristic polynomial has degree \(k\) and has \(k\) roots counted with multiplicity in the complex numbers. The structure of the solution depends on whether the roots are distinct or repeated.

### Example: second-order recurrence

Consider:

\[
a_n=5a_{n-1}-6a_{n-2}.
\]

Substitute the trial solution \(a_n=r^n\):

\[
r^n=5r^{n-1}-6r^{n-2}.
\]

Divide by \(r^{n-2}\):

\[
r^2-5r+6=0.
\]

Factor:

\[
(r-2)(r-3)=0.
\]

The two characteristic roots are \(r_1=2\) and \(r_2=3\). Since they are distinct, the general solution has the form:

\[
a_n=A2^n+B3^n.
\]

The constants \(A,B\) will be determined from the initial conditions.

## 3. Distinct characteristic roots

If the degree-\(k\) characteristic polynomial has \(k\) distinct roots \(r_1,\ldots,r_k\), the general solution of the homogeneous recurrence is:

\[
\boxed{
a_n=A_1r_1^n+A_2r_2^n+\cdots+A_kr_k^n.
}
\]

The constants \(A_i\) are determined by \(k\) initial conditions.

### Complete example

Given:

\[
a_n=5a_{n-1}-6a_{n-2},
\]

with:

\[
a_0=2,\qquad a_1=5.
\]

**Step 1 — Form the characteristic equation.**

\[
r^2-5r+6=0.
\]

**Step 2 — Find the roots.**

\[
(r-2)(r-3)=0
\quad\Longrightarrow\quad r_1=2,\ r_2=3.
\]

**Step 3 — Write the general solution.**

\[
a_n=A2^n+B3^n.
\]

**Step 4 — Use the initial conditions.**

For \(n=0\):

\[
A+B=2.
\]

For \(n=1\):

\[
2A+3B=5.
\]

Subtract twice the first equation from the second equation:

\[
B=1.
\]

It follows that \(A=1\). Therefore:

\[
\boxed{a_n=2^n+3^n.}
\]

Check:

- \(a_0=1+1=2\).
- \(a_1=2+3=5\).
- \(a_2=4+9=13\), matching \(5\cdot5-6\cdot2=13\).

This example illustrates the full procedure: forming the polynomial, finding the roots, writing the general form, and solving the linear system from the initial conditions.

## 4. Repeated characteristic roots

If a root \(r\) appears multiple times in the characteristic polynomial, one cannot simply write multiple identical copies of \(r^n\). We need to multiply by powers of \(n\) to produce enough linearly independent solutions.

If \(r\) is a root of multiplicity \(m\), the corresponding components in the general solution are:

\[
\boxed{
(A_0+A_1n+\cdots+A_{m-1}n^{m-1})r^n.
}
\]

In other words, a root of multiplicity \(m\) contributes \(m\) terms:

\[
r^n,\ nr^n,\ n^2r^n,\ldots,n^{m-1}r^n.
\]

### Example: double root equal to one

Consider:

\[
a_n=2a_{n-1}-a_{n-2}.
\]

Characteristic equation:

\[
r^2-2r+1=0
\quad\Longleftrightarrow\quad
(r-1)^2=0.
\]

The root \(r=1\) has multiplicity \(2\), so the general solution is:

\[
a_n=(A+Bn)1^n=A+Bn.
\]

If \(a_0=1\) and \(a_1=4\), we have:

\[
A=1,\qquad A+B=4.
\]

It follows that \(B=3\), therefore:

\[
\boxed{a_n=1+3n.}
\]

### Example: double root different from one

Consider:

\[
a_n=6a_{n-1}-9a_{n-2}.
\]

Characteristic polynomial:

\[
r^2-6r+9=(r-3)^2.
\]

General solution:

\[
a_n=(A+Bn)3^n.
\]

If the initial conditions are \(a_0=1,a_1=6\), then:

\[
A=1,\qquad 3(A+B)=6.
\]

It follows that \(B=1\), so:

\[
a_n=(n+1)3^n.
\]

The factor \(n\) appears because the characteristic root has multiplicity two.

## 5. Complex roots and real trigonometric form

A characteristic polynomial with real coefficients can have complex roots. If \(r=\rho e^{i\theta}\) is a root, its conjugate \(\bar r=\rho e^{-i\theta}\) is also a root.

The two complex components:

\[
Ar^n+B\bar r^n
\]

can be combined into a real expression:

\[
\boxed{
\rho^n(C\cos(n\theta)+D\sin(n\theta)).
}
\]

With \(C,D\) being real constants determined from the initial conditions.

If the complex root has multiplicity \(m\), the general expression also has polynomial coefficients in \(n\) of degree at most \(m-1\):

\[
\rho^n
\sum_{j=0}^{m-1}
n^j(C_j\cos(n\theta)+D_j\sin(n\theta)).
\]

### Example: pair of roots on the unit circle

Consider:

\[
a_n=2\cos\theta\,a_{n-1}-a_{n-2}.
\]

Characteristic equation:

\[
r^2-2\cos\theta\,r+1=0.
\]

The two roots are:

\[
r_1=e^{i\theta},\qquad r_2=e^{-i\theta}.
\]

General real solution:

\[
a_n=C\cos(n\theta)+D\sin(n\theta).
\]

Since both roots have modulus equal to \(1\), the sequence oscillates yet remains bounded if \(C,D\) are fixed. The sequence does not necessarily converge; boundedness differs from convergence.

### Concrete example

Consider:

\[
a_n=-a_{n-2},\qquad a_0=1,\ a_1=0.
\]

Characteristic polynomial:

\[
r^2+1=0
\quad\Longrightarrow\quad r=\pm i.
\]

The sequence is:

\[
1,\ 0,\ -1,\ 0,\ 1,\ 0,\ldots
\]

The sequence is periodic, bounded, and does not grow exponentially. This is why one cannot look solely at the order of the recurrence to conclude the growth rate; one must examine the moduli of the roots.

## 6. Using initial conditions to determine a unique solution

For an order-\(k\) recurrence, we usually need \(k\) initial conditions to determine the sequence. After finding the form of the general solution, substitute \(n=0,1,\ldots,k-1\) to obtain a system of linear equations for the constants.

For example, with the general solution:

\[
a_n=A_1r_1^n+\cdots+A_kr_k^n,
\]

the initial conditions form the system:

\[
\begin{cases}
A_1+\cdots+A_k=a_0,\\
A_1r_1+\cdots+A_kr_k=a_1,\\
\quad\vdots\\
A_1r_1^{k-1}+\cdots+A_kr_k^{k-1}=a_{k-1}.
\end{cases}
\]

When the roots are distinct, the coefficient matrix is a Vandermonde matrix and is invertible. Therefore, the system has a unique solution.

For repeated roots, the columns of the system are replaced by the corresponding \(n^jr^n\) terms. There are still enough independent constants to match the \(k\) initial conditions.

### Initial conditions can eliminate the dominant root

The root with the largest modulus does not always appear with a nonzero coefficient in a specific sequence. Initial conditions can make that root's coefficient equal \(0\).

For example, a recurrence with two characteristic roots \(2\) and \(3\) has the form:

\[
a_n=A2^n+B3^n.
\]

If the initial conditions lead to \(B=0\), the sequence retains only \(A2^n\), even though \(3\) is the root with the largest modulus. When analyzing the growth rate of a specific sequence, one must check the actual coefficients after solving the initial conditions.

## 7. Growth rate from the dominant root

The root with the largest modulus among the characteristic roots that have nonzero coefficients usually determines the growth rate of the sequence. Let:

\[
R=\max\{|r_i|: \text{the component for }r_i\text{ has a nonzero coefficient}\}.
\]

A root with a larger modulus usually grows faster than roots with smaller moduli.

### 7.1. Dominant root with modulus greater than one

If the dominant root is a simple positive real root \(R>1\), with nonzero coefficient, then:

\[
a_n=\Theta(R^n)
\]

when the remaining components are asymptotically smaller.

If the positive dominant root has multiplicity \(m\), the main component has the form:

\[
n^{m-1}R^n
\]

and usually gives:

\[
a_n=\Theta(n^{m-1}R^n)
\]

when the highest-degree coefficient is nonzero and there is no cancellation with components of the same modulus.

### 7.2. Dominant root with modulus equal to one

If all remaining components have modulus at most \(1\), the sequence may be bounded, oscillate, or grow as a polynomial due to repeated unit roots.

Examples:

- \(a_n=1\): simple root \(1\), constant sequence.
- \(a_n=n\): double root \(1\), linearly growing sequence.
- \(a_n=(-1)^n\): root \(-1\), oscillating and bounded sequence.
- \(a_n=n(-1)^n\): double root \(-1\), magnitude grows linearly and sign alternates.

### 7.3. All roots with modulus less than one

If all roots with nonzero coefficients have modulus less than \(1\), the components of the form \(n^j r^n\) tend to \(0\). The sequence converges to \(0\) in this homogeneous recurrence case.

### 7.4. Multiple roots with the same largest modulus

If there are multiple roots with the same modulus \(R\), especially complex conjugate pairs, the components may oscillate and cancel at some indices. Then, the upper bound usually has the form:

\[
a_n=O(n^{m-1}R^n)
\]

where \(m\) is the largest multiplicity among the dominant roots. To conclude a \(\Theta\) bound for all \(n\), one must check the possibility of cancellation and the sign of the sequence. One should not automatically turn an \(O\) bound into \(\Theta\).

### Quick identification table

| Dominant root | Typical growth form |
|---|---|
| \(R>1\), simple and positive | \(\Theta(R^n)\) |
| \(R>1\), multiplicity \(m\) | Usually \(\Theta(n^{m-1}R^n)\) if no cancellation |
| \(R=1\), repeated root of multiplicity \(m\) | Polynomial component of degree \(m-1\) |
| \(R<1\) for all roots | Components tend to \(0\) |
| Complex pair of modulus \(R\) | Oscillates with envelope of order \(R^n\), multiplied by a polynomial if repeated |

## 8. Important example: the Fibonacci sequence

The Fibonacci sequence is defined by:

\[
F_0=0,\qquad F_1=1,
\]

and:

\[
F_n=F_{n-1}+F_{n-2},\qquad n\geq2.
\]

Characteristic equation:

\[
r^2-r-1=0.
\]

Solving the quadratic equation:

\[
r_{1,2}=\frac{1\pm\sqrt5}{2}.
\]

Set:

\[
\varphi=\frac{1+\sqrt5}{2},
\qquad
\psi=\frac{1-\sqrt5}{2}.
\]

The two roots are distinct, so:

\[
F_n=A\varphi^n+B\psi^n.
\]

Using the initial conditions:

\[
A+B=0,
\]

\[
A\varphi+B\psi=1.
\]

From \(B=-A\):

\[
A(\varphi-\psi)=1.
\]

Since \(\varphi-\psi=\sqrt5\), we have:

\[
A=\frac1{\sqrt5},\qquad
B=-\frac1{\sqrt5}.
\]

Therefore:

\[
\boxed{
F_n=
\frac{\varphi^n-\psi^n}{\sqrt5}.
}
\]

We have \(\varphi\approx1.618\) and \(|\psi|<1\). The component \(\psi^n\) tends to \(0\), while \(\varphi^n\) grows exponentially. Hence:

\[
\boxed{F_n=\Theta(\varphi^n).}
\]

This formula explains why Fibonacci numbers grow exponentially. It also helps analyze the number of calls of the naive recursive Fibonacci algorithm, which has a recurrence close to that of the Fibonacci sequence itself.

## 9. Non-homogeneous recurrences: general solution and particular solution

Consider:

\[
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}+f(n).
\]

We solve in two parts:

\[
\boxed{a_n=a_n^{(h)}+a_n^{(p)}}
\]

where:

- \(a_n^{(h)}\) is the general solution of the corresponding homogeneous recurrence, i.e., setting \(f(n)=0\).
- \(a_n^{(p)}\) is a particular solution satisfying the non-homogeneous recurrence.

Then use the initial conditions to determine the remaining constants in the general solution.

### Example: forcing is a power different from the characteristic root

Consider:

\[
a_n=2a_{n-1}+3^n.
\]

**Step 1 — Solve the homogeneous part.**

\[
a_n^{(h)}=2a_{n-1}^{(h)}.
\]

The characteristic root is \(r=2\), so:

\[
a_n^{(h)}=C2^n.
\]

**Step 2 — Guess a particular solution.**

Since the forcing is \(3^n\) and \(3\) is not a characteristic root, try:

\[
a_n^{(p)}=K3^n.
\]

Substitute into the recurrence:

\[
K3^n=2K3^{n-1}+3^n.
\]

Divide by \(3^{n-1}\):

\[
3K=2K+3.
\]

It follows that \(K=3\), so:

\[
a_n^{(p)}=3\cdot3^n.
\]

**Step 3 — Combine the two parts.**

\[
a_n=C2^n+3\cdot3^n.
\]

If \(a_0=1\), we have \(C+3=1\), hence \(C=-2\). Thus:

\[
\boxed{a_n=-2\cdot2^n+3\cdot3^n.}
\]

## 10. Resonance phenomenon in non-homogeneous recurrences

If the forcing form coincides with a root of the characteristic equation, the initial guess for the particular solution will coincide with a homogeneous solution and fail to produce a new solution. Then we need to multiply the guessed form by \(n\) sufficiently many times.

If the forcing has the form:

\[
f(n)=P_s(n)\lambda^n,
\]

where \(P_s(n)\) is a polynomial of degree \(s\), and \(\lambda\) is a characteristic root of multiplicity \(m\), the particular solution form usually must be multiplied by \(n^m\):

\[
a_n^{(p)}=n^mQ_s(n)\lambda^n,
\]

with \(Q_s\) being a polynomial to be determined.

### Example: forcing coincides with a characteristic root

Consider:

\[
a_n=2a_{n-1}+2^n.
\]

The homogeneous part has characteristic root \(r=2\). If we try \(K2^n\), we get a form already lying in the homogeneous solution, so \(K\) cannot be determined.

Since the root \(2\) has multiplicity one, try:

\[
a_n^{(p)}=Kn2^n.
\]

Substitute in:

\[
Kn2^n
=
2K(n-1)2^{n-1}+2^n.
\]

Simplify:

\[
Kn2^n=K(n-1)2^n+2^n.
\]

Divide by \(2^n\):

\[
Kn=K(n-1)+1.
\]

It follows that \(K=1\). Therefore:

\[
a_n=C2^n+n2^n.
\]

If \(a_0=0\), we have \(C=0\), so:

\[
\boxed{a_n=n2^n.}
\]

### Example: constant forcing and characteristic root equal to one

Consider:

\[
a_n=a_{n-1}+1.
\]

The homogeneous part has solution \(a_n^{(h)}=C\), corresponding to characteristic root \(r=1\). Since the forcing is constant and coincides with \(1^n\), try particular solution \(Kn\):

\[
Kn=K(n-1)+1.
\]

It follows that \(K=1\). General solution:

\[
a_n=C+n.
\]

If \(a_0=5\), then:

\[
a_n=n+5.
\]

## 11. Some common forcing forms

The method of undetermined coefficients uses a guessed particular solution form based on the form of \(f(n)\), and then substitutes into the recurrence to solve for the coefficients.

| Forcing \(f(n)\) | Guessed particular solution form when non-resonant |
|---|---|
| Constant \(c\) | Constant \(K\) |
| Polynomial of degree \(s\), \(P_s(n)\) | Polynomial \(Q_s(n)\) of the same degree |
| \(\lambda^n\) | \(K\lambda^n\) |
| \(P_s(n)\lambda^n\) | \(Q_s(n)\lambda^n\) |
| Sum of several forms above | Sum of the corresponding guessed forms |

If \(\lambda\) coincides with a characteristic root of multiplicity \(m\), multiply the corresponding guess form by \(n^m\). If the forcing is a sum of multiple components, use the superposition principle: find a particular solution for each component and add them together.

This method is especially convenient with constant coefficients and forcing of simple forms. If the forcing is complicated or has no useful guess form, one can use generating functions, variation of parameters, or other techniques.

## 12. Connection to algorithm analysis

Linear constant-coefficient recurrences appear when a quantity at size \(n\) depends on a number of preceding sizes with fixed coefficients. This quantity may be a number of ways, number of operations, number of calls, or number of states.

### 12.1. Counting calls of recursive Fibonacci

Consider the algorithm:

~~~text
function fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Let \(C_n\) be the total number of function calls when computing `fib(n)`, counting the current call as well.

For \(n=0\) or \(n=1\), there is only one call:

\[
C_0=C_1=1.
\]

For \(n\geq2\), the current call creates two child calls:

\[
C_n=1+C_{n-1}+C_{n-2}.
\]

This is a non-homogeneous recurrence. The homogeneous part has characteristic equation:

\[
r^2-r-1=0,
\]

with two roots \(\varphi,\psi\). A constant particular solution \(K\) satisfies:

\[
K=1+2K
\quad\Longrightarrow\quad K=-1.
\]

Therefore:

\[
C_n=A\varphi^n+B\psi^n-1.
\]

Using the initial conditions, it can be simplified to:

\[
C_n=2F_{n+1}-1.
\]

Since \(F_{n+1}=\Theta(\varphi^n)\), it follows that:

\[
\boxed{C_n=\Theta(\varphi^n).}
\]

This is the analysis of the number of calls. If each call does constant work, the running time also has order \(\Theta(\varphi^n)\).

### 12.2. A linear accumulation loop

Consider the algorithm:

~~~text
i = 1
while i <= n:
    do_constant_work()
    i = i + 1
~~~

The time satisfies:

\[
T(n)=T(n-1)+\Theta(1)
\]

when written in terms of remaining size. This is a first-order recurrence with characteristic root \(r=1\), plus constant forcing. The solution grows linearly:

\[
T(n)=\Theta(n).
\]

In this case, it can be solved directly by summation; the characteristic method still illustrates the role of the root \(1\) and the \(n\) term from accumulating a constant.

### 12.3. When should the characteristic equation not be used?

Divide-and-conquer recurrences such as:

\[
T(n)=2T(n/2)+n
\]

are not linear constant-coefficient recurrences in the indices \(n,n-1,\ldots,n-k\). The subproblem size is \(n/2\), not a fixed number of backward steps. For this form, recursion trees or the Master theorem are usually more suitable.

Characteristic equations are especially useful when the recurrence relates immediately preceding elements or elements separated by a fixed number of steps, for example \(a_n\) depending on \(a_{n-1},a_{n-2}\), or when counting a process with index-based states.

## 13. Procedure for solving linear constant-coefficient recurrences

When encountering a recurrence, follow these steps:

1. **Identify the order:** find the number of preceding elements used; check whether the coefficient of the farthest-back element is nonzero.
2. **Classify:** homogeneous or non-homogeneous recurrence.
3. **Write the characteristic polynomial:** for a homogeneous recurrence, convert to \(P(r)=0\).
4. **Find roots and multiplicities:** factor or use root formulas.
5. **Write the general solution form:** use \(r^n\) for simple roots, multiply by a polynomial in \(n\) for repeated roots.
6. **Handle complex roots:** combine conjugate pairs into real sine and cosine forms if a real solution is needed.
7. **If non-homogeneous:** find a particular solution; check for resonance and multiply by \(n^m\) when needed.
8. **Use initial conditions:** solve the linear system to find the constants.
9. **Verify:** substitute the first few indices and compare directly with the recurrence.
10. **Asymptotic analysis:** examine the modulus of the dominant root with a nonzero coefficient, while checking multiplicity and possible cancellation.

### Short solution template

With:

\[
a_n=4a_{n-1}-4a_{n-2},
\]

we form:

\[
r^2-4r+4=0
\quad\Longrightarrow\quad
(r-2)^2=0.
\]

The double root \(r=2\) gives the form:

\[
a_n=(A+Bn)2^n.
\]

Then substitute initial conditions to determine \(A,B\). If \(B\neq0\), the main component has order \(n2^n\), so:

\[
a_n=\Theta(n2^n)
\]

when the coefficient and sign of the main component guarantee the corresponding lower bound.

## 14. Common mistakes

**Forgetting to flip signs when forming the characteristic polynomial.** For the recurrence \(a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}\), the polynomial is \(r^k-c_1r^{k-1}-\cdots-c_k\). Substitute the trial solution \(r^n\) to check.

**Using the wrong form for repeated roots.** A double root \(r\) needs \((A+Bn)r^n\), not just \(Ar^n+Br^n\), because the latter two terms are linearly dependent.

**Ignoring initial conditions.** The characteristic polynomial gives the general solution form, not yet uniquely determining the specific sequence. One must solve for the constants from enough initial conditions.

**Picking only the largest root without checking coefficients.** Initial conditions can make the coefficient of the dominant root equal \(0\). Solve the specific solution before concluding.

**Ignoring complex roots.** Complex conjugate roots create sine and cosine oscillations. The modulus determines the growth envelope, while the angle determines the oscillation.

**Concluding \(\Theta\) when cancellation occurs.** Multiple roots of the same modulus can cause oscillation or cancellation at some indices. An \(O\) bound is not automatically a \(\Theta\) bound.

**Guessing a particular solution that coincides with the homogeneous solution.** When the forcing resonates with a characteristic root, one must multiply the guess form by \(n\) according to the root's multiplicity.

**Applying characteristic equations to divide-and-conquer recurrences.** A recurrence with \(T(n/2)\) is not a linear constant-coefficient recurrence in fixed backward indices. Choose a recursion tree or the Master theorem.

**Confusing the growth rate of a sequence with the cost of an algorithm.** If \(a_n\) counts the number of calls and each call has a different cost, one must sum the total cost rather than just taking \(a_n\).

## 15. Self-check exercises

### Exercise 1 — Second-order recurrence with two distinct roots

Solve:

\[
a_n=4a_{n-1}-3a_{n-2},
\qquad a_0=2,\ a_1=5.
\]

**Hint:** The characteristic polynomial is \(r^2-4r+3\).

**Answer:** The two roots are \(1,3\), so \(a_n=A+B3^n\). From \(A+B=2\) and \(A+3B=5\), it follows that \(A=\frac12,B=\frac32\). Therefore:

\[
a_n=\frac12+\frac32\,3^n.
\]

### Exercise 2 — Double root

Solve:

\[
a_n=4a_{n-1}-4a_{n-2},
\qquad a_0=1,\ a_1=4.
\]

**Hint:** The characteristic root \(r=2\) has multiplicity two.

**Answer:** \(a_n=(A+Bn)2^n\). From \(A=1\), \(2(A+B)=4\), it follows that \(B=1\). Hence:

\[
a_n=(n+1)2^n.
\]

### Exercise 3 — Fibonacci

Form the characteristic equation of Fibonacci and explain why:

\[
F_n=\Theta(\varphi^n).
\]

**Answer:** \(r^2-r-1=0\), the two roots are \(\varphi=(1+\sqrt5)/2\) and \(\psi=(1-\sqrt5)/2\). Since \(|\psi|<1<\varphi\), the component \(\varphi^n/\sqrt5\) dominates.

### Exercise 4 — Complex roots

Solve the recurrence:

\[
a_n=-a_{n-2},\qquad a_0=1,\ a_1=0.
\]

Is the sequence bounded?

**Answer:** \(r^2+1=0\), roots are \(\pm i\). The sequence \(1,0,-1,0,\ldots\) is periodic and bounded.

### Exercise 5 — Non-homogeneous recurrence

Solve:

\[
a_n=2a_{n-1}+3^n,\qquad a_0=1.
\]

**Answer:** Homogeneous solution \(C2^n\); particular solution \(3\cdot3^n\). From \(a_0=1\), \(C=-2\). Thus:

\[
a_n=-2\cdot2^n+3\cdot3^n.
\]

### Exercise 6 — Resonance

Solve:

\[
a_n=2a_{n-1}+2^n,\qquad a_0=0.
\]

**Hint:** \(2\) is a characteristic root, so try particular solution \(Kn2^n\).

**Answer:**

\[
a_n=n2^n.
\]

### Exercise 7 — Counting recursive calls

For naive recursive Fibonacci, let \(C_n\) be the number of function calls, including the current call. Write the recurrence and determine the order of growth.

**Answer:** \(C_0=C_1=1\), \(C_n=1+C_{n-1}+C_{n-2}\). The solution has dominant component \(\varphi^n\), hence \(C_n=\Theta(\varphi^n)\).

### Exercise 8 — Identifying the appropriate method

Between the two recurrences below, which one suits linear constant-coefficient characteristic equations?

\[
T_1(n)=3T_1(n-1)-2T_1(n-2)+1
\]

\[
T_2(n)=2T_2(n/2)+n.
\]

**Answer:** \(T_1\) is a linear constant-coefficient recurrence in fixed backward indices. \(T_2\) is a divide-and-conquer recurrence, usually solved with a recursion tree or the Master theorem.

### Exercise 9 — Determining the dominant root

A general solution has the form:

\[
a_n=5\cdot4^n-2\cdot2^n+7.
\]

Determine the growth rate.

**Answer:** The component \(5\cdot4^n\) dominates because \(4>2>1\), so \(a_n=\Theta(4^n)\).

### Exercise 10 — Dominant root canceled out

A recurrence has general solution \(a_n=A3^n+B2^n\). If the initial conditions make \(A=0\) and \(B\neq0\), what is the growth rate of the sequence?

**Answer:** The component \(3^n\) does not appear in the specific sequence. Therefore \(a_n=\Theta(2^n)\), not \(\Theta(3^n)\).

## 16. Lesson completion criteria

You have mastered linear constant-coefficient recurrences and characteristic equations when you can:

- Recognize an order-\(k\) recurrence and identify sufficient initial conditions.
- Distinguish homogeneous from non-homogeneous recurrences.
- Correctly form the characteristic polynomial from the recurrence.
- Write the general solution for distinct roots.
- Handle repeated roots using \(n^jr^n\) terms.
- Convert complex conjugate root pairs into real sine and cosine expressions.
- Use initial conditions to find the constants.
- Find a particular solution for constant, polynomial, or exponential forcing.
- Handle resonance by multiplying the guess form by the appropriate power of \(n\).
- Determine the dominant root and deduce the growth rate.
- Distinguish linear constant-coefficient recurrences from divide-and-conquer recurrences.
- Apply the method to counting calls and analyzing algorithm costs.

The characteristic equation provides a bridge between the algebraic structure of a recurrence and the growth rate of the sequence. Distinct roots produce power components; repeated roots produce additional polynomial factors in \(n\); complex roots produce oscillations. After using initial conditions and handling non-homogeneous terms, we obtain a formula for the sequence and can identify the dominant component for grounded asymptotic analysis.
