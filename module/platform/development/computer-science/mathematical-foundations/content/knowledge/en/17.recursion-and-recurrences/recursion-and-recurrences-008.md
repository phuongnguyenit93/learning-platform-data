# Non-homogeneous linear recurrences

A sequence can be generated from previous terms together with an external influence that varies with the index. For example, an account balance in the next period may equal the current balance plus interest plus a new deposit; the state of a computational model may depend linearly on previous states and a new input quantity. Such rules are described by **non-homogeneous linear recurrences**.

To solve this type of recurrence, we usually split the problem into two parts: solving the corresponding homogeneous recurrence and finding a particular solution for the external influence part. The sum of those two solutions forms the general solution. This lesson focuses on linear recurrences with constant coefficients, the characteristic equation, how to choose the form of a particular solution, and the resonance case when the guessed form coincides with the homogeneous solution.

## 1. What is a linear recurrence?

A `k`-th order linear recurrence has the general form:

\[
a_n+c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}=g(n)
\]

for `n` from a sufficiently large index onward. In this lesson:

- \(a_n\) is the term to be determined.
- \(c_1,\ldots,c_k\) are constants, with \(c_k\ne0\) so that the recurrence truly has order \(k\).
- \(g(n)\) is a known function, called the **non-homogeneous term** or **forcing function**.
- \(k\) consecutive initial conditions are needed to uniquely determine the sequence, when the coefficient of \(a_n\) has been normalized to 1 and \(c_k\ne0\).

The recurrence is **linear** because the terms \(a_n,a_{n-1},\ldots,a_{n-k}\) appear only to the first power, are not multiplied together, and do not sit inside a nonlinear function.

Linear example:

\[
a_n=3a_{n-1}-2a_{n-2}+n
\]

Nonlinear example:

\[
a_n=a_{n-1}^2+1
\]

because the previous term is squared.

If \(g(n)=0\) for all \(n\), we have a **homogeneous linear recurrence**. If \(g(n)\) is not identically 0, the recurrence is **non-homogeneous**.

## 2. Why split into a homogeneous part and a particular solution?

Consider the recurrence:

\[
a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}=g(n)
\]

First consider the corresponding homogeneous equation:

\[
a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}=0
\]

Let \(a_n^{(h)}\) be a solution of the homogeneous equation. Next, find one sequence \(a_n^{(p)}\) satisfying the original non-homogeneous equation:

\[
a_n^{(p)}+c_1a_{n-1}^{(p)}+\cdots+c_ka_{n-k}^{(p)}=g(n)
\]

Then:

\[
a_n=a_n^{(h)}+a_n^{(p)}
\]

is a solution of the original recurrence, because the linear operator distributes over addition:

\[
\begin{aligned}
&a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}\\
={}&
\big(a_n^{(h)}+c_1a_{n-1}^{(h)}+\cdots+c_ka_{n-k}^{(h)}\big)\\
&+\big(a_n^{(p)}+c_1a_{n-1}^{(p)}+\cdots+c_ka_{n-k}^{(p)}\big)\\
={}&0+g(n)=g(n)
\end{aligned}
\]

The solution set of the homogeneous part forms a solution space. If \(a_n^{(p)}\) is a particular solution, then every solution of the non-homogeneous recurrence has the form \(a_n^{(p)}+a_n^{(h)}\), where \(a_n^{(h)}\) is a homogeneous solution. A particular solution is not necessarily unique; any two particular solutions differ only by a homogeneous solution.

## 3. Solving the homogeneous part via the characteristic equation

Consider the constant-coefficient homogeneous recurrence:

\[
a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}=0
\]

We try a solution of the form:

\[
a_n=r^n
\]

Substituting into the recurrence:

\[
r^n+c_1r^{n-1}+\cdots+c_kr^{n-k}=0
\]

If \(r\ne0\), dividing by \(r^{n-k}\) yields the **characteristic equation**:

\[
r^k+c_1r^{k-1}+\cdots+c_k=0
\]

The roots of the characteristic polynomial determine the form of the homogeneous solution.

### Distinct characteristic roots

If the characteristic equation has \(k\) distinct roots \(r_1,\ldots,r_k\), the general solution of the homogeneous part is:

\[
a_n^{(h)}=C_1r_1^n+C_2r_2^n+\cdots+C_kr_k^n
\]

The constants \(C_i\) are determined from the initial conditions after a particular solution has been found.

### Repeated roots

If \(r\) is a root of multiplicity \(m\), the corresponding components in the homogeneous solution are:

\[
(C_0+C_1n+\cdots+C_{m-1}n^{m-1})r^n
\]

For example, if the characteristic equation has root \(r=2\) of multiplicity 2, the corresponding solution part has the form:

\[
(C_1+C_2n)2^n
\]

If there are multiple distinct roots, we sum the solution components corresponding to each root and its multiplicity. For complex conjugate roots, two conjugate components can be combined into a real expression using sin and cos.

## 4. Finding a particular solution by guessing the form

After solving the homogeneous part, we need to find a particular solution \(a_n^{(p)}\). For constant-coefficient recurrences, the form of \(g(n)\) usually suggests the form of the particular solution.

### Right-hand side is a constant or polynomial

If:

\[
g(n)=P_d(n)
\]

where \(P_d\) is a polynomial of degree \(d\), we usually try a general polynomial of the same degree:

\[
a_n^{(p)}=A_dn^d+\cdots+A_1n+A_0
\]

Then substitute into the recurrence and equate coefficients.

If \(r=1\) is a root of the characteristic equation with multiplicity \(s\), the guessed form must be multiplied by \(n^s\):

\[
a_n^{(p)}=n^sQ_d(n)
\]

where \(Q_d\) is a polynomial of degree \(d\). This is the resonance case.

### Right-hand side is an exponential function

If:

\[
g(n)=C\lambda^n,\qquad \lambda\ne0
\]

we try:

\[
a_n^{(p)}=A\lambda^n
\]

If \(\lambda\) is not a root of the characteristic equation, this form usually works. If \(\lambda\) is a root of multiplicity \(s\), we must multiply by \(n^s\):

\[
a_n^{(p)}=A n^s\lambda^n
\]

### Right-hand side is a polynomial times an exponential

If:

\[
g(n)=P_d(n)\lambda^n
\]

we try:

\[
a_n^{(p)}=\lambda^nQ_d(n)
\]

where \(Q_d\) is a polynomial of degree \(d\). If \(\lambda\) is a characteristic root of multiplicity \(s\), multiply by \(n^s\):

\[
a_n^{(p)}=n^s\lambda^nQ_d(n)
\]

### Right-hand side is a sum of multiple forms

If \(g(n)\) is a sum of multiple components, such as:

\[
g(n)=P(n)+Q(n)\lambda^n
\]

we can find a particular solution as the sum of the corresponding particular solutions. Each component must be checked for resonance independently.

## 5. Example 1: non-resonant exponential right-hand side

Solve the recurrence:

\[
a_n-3a_{n-1}=2^n,\qquad n\ge1
\]

with initial condition \(a_0=0\).

### Step 1: solve the homogeneous part

Homogeneous recurrence:

\[
a_n-3a_{n-1}=0
\]

Try \(a_n=r^n\), giving:

\[
r^n-3r^{n-1}=0
\]

Characteristic equation is:

\[
r-3=0\Rightarrow r=3
\]

Thus:

\[
a_n^{(h)}=C3^n
\]

### Step 2: find a particular solution

The right-hand side is \(2^n\). Since 2 is not a characteristic root (the characteristic root is 3), try:

\[
a_n^{(p)}=A2^n
\]

Substitute:

\[
A2^n-3A2^{n-1}=2^n
\]

\[
A2^{n-1}(2-3)=2^n
\]

It follows that:

\[
-\frac{A}{2}=1\Rightarrow A=-2
\]

Therefore \(a_n^{(p)}=-2\cdot2^n\).

### Step 3: general solution and initial condition

\[
a_n=C3^n-2\cdot2^n
\]

Substitute \(a_0=0\):

\[
0=C-2\Rightarrow C=2
\]

Thus the solution is:

\[
\boxed{a_n=2\cdot3^n-2\cdot2^n}
\]

Check the first two terms: \(a_0=0\), \(a_1=2\). The recurrence at \(n=1\) gives \(a_1-3a_0=2=2^1\), which is correct.

## 6. Example 2: resonance with a characteristic root

Solve:

\[
a_n-2a_{n-1}=2^n,\qquad n\ge1
\]

with \(a_0=1\).

The homogeneous part has characteristic equation:

\[
r-2=0
\]

so the homogeneous solution is \(a_n^{(h)}=C2^n\).

The right-hand side also contains \(2^n\). If we try \(A2^n\), the left-hand side expression will equal 0 because \(2^n\) is already a homogeneous solution. Thus, this guessed form cannot produce the right-hand side \(2^n\). We multiply by \(n\) and try:

\[
a_n^{(p)}=An2^n
\]

Substitute:

\[
An2^n-2A(n-1)2^{n-1}
=A\big(n-(n-1)\big)2^n
=A2^n
\]

To equal \(2^n\), choose \(A=1\). General solution:

\[
a_n=(C+n)2^n
\]

The condition \(a_0=1\) gives \(C=1\). Thus:

\[
\boxed{a_n=(n+1)2^n}
\]

This is **resonance**: the form of the right-hand side matches a component of the homogeneous solution, so the guessed form must be multiplied by \(n\). If the characteristic root has multiplicity \(s\), we multiply by \(n^s\).

## 7. Example 3: polynomial right-hand side and resonance at 1

Solve:

\[
a_n-a_{n-1}=n,\qquad n\ge1
\]

with \(a_0=0\).

Homogeneous part:

\[
a_n-a_{n-1}=0
\]

has characteristic equation \(r-1=0\), so:

\[
a_n^{(h)}=C
\]

The right-hand side \(n\) is a polynomial of degree 1. Because \(r=1\) is a characteristic root of multiplicity 1, we multiply the guessed degree-1 polynomial by \(n\):

\[
a_n^{(p)}=n(An+B)=An^2+Bn
\]

Substitute:

\[
a_n^{(p)}-a_{n-1}^{(p)}
=A(n^2-(n-1)^2)+B(n-(n-1))
\]

\[
=A(2n-1)+B
=2An+(B-A)
\]

Compare with \(n\):

\[
2A=1,\qquad B-A=0
\]

It follows that \(A=B=\frac12\). Therefore:

\[
a_n^{(p)}=\frac{n(n+1)}{2}
\]

General solution:

\[
a_n=C+\frac{n(n+1)}{2}
\]

Substituting \(a_0=0\), we get \(C=0\). Result:

\[
\boxed{a_n=\frac{n(n+1)}{2}}
\]

We can verify by taking the difference of two consecutive terms:

\[
\frac{n(n+1)}2-\frac{(n-1)n}2=n
\]

## 8. Resonance and multiplicity of characteristic roots

The rule of multiplying by \(n\) applies not only when the characteristic root appears once.

Suppose the right-hand side has the form:

\[
g(n)=P_d(n)\lambda^n
\]

and \(\lambda\) is a root of the characteristic polynomial with multiplicity \(s\). Then the trial particular solution form is:

\[
a_n^{(p)}=n^s\lambda^nQ_d(n)
\]

where \(Q_d(n)\) is an unknown polynomial of degree \(d\).

Examples:

- If \(\lambda\) is not a characteristic root, use \(\lambda^nQ_d(n)\).
- If \(\lambda\) is a simple root, use \(n\lambda^nQ_d(n)\).
- If \(\lambda\) is a root of multiplicity 2, use \(n^2\lambda^nQ_d(n)\).
- If \(\lambda\) is a root of multiplicity 3, use \(n^3\lambda^nQ_d(n)\).

Multiplying by \(n^s\) moves the guessed form outside the homogeneous solution space so that it can generate the required forcing term.

## 9. Superposition principle

The linear difference operator:

\[
L[a]_n=a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}
\]

is linear:

\[
L[u+v]=L[u]+L[v]
\]

Therefore, if:

\[
g(n)=g_1(n)+g_2(n)
\]

and \(p_n^{(1)}\), \(p_n^{(2)}\) are particular solutions corresponding to \(g_1\), \(g_2\) respectively, then:

\[
a_n^{(p)}=p_n^{(1)}+p_n^{(2)}
\]

is a particular solution corresponding to \(g\).

For example, if the right-hand side is:

\[
g(n)=3+2^n
\]

we separately find a solution for the constant part 3 and a solution for the \(2^n\) part, then add the two results. One must check separately whether 1 or 2 is a characteristic root to handle resonance.

The superposition principle applies to the solution part of a linear equation. It does not mean one can arbitrarily add solutions of a nonlinear equation.

## 10. Initial conditions determine the constants

For a `k`-th order linear recurrence, the general solution usually contains \(k\) arbitrary constants, counting the degrees of freedom of the homogeneous solution. We use \(k\) appropriate initial conditions to determine them.

For example, with:

\[
a_n-4a_{n-1}+4a_{n-2}=5
\]

the characteristic equation of the homogeneous part is:

\[
r^2-4r+4=(r-2)^2=0
\]

Homogeneous solution:

\[
a_n^{(h)}=(C_1+C_2n)2^n
\]

The right-hand side is the constant 5. Since 1 is not a characteristic root, we try a constant particular solution \(A\):

\[
A-4A+4A=5\Rightarrow A=5
\]

General solution:

\[
a_n=5+(C_1+C_2n)2^n
\]

Two initial conditions, such as \(a_0\) and \(a_1\), will form a system of two equations to find \(C_1,C_2\).

## 11. Procedure for solving non-homogeneous linear recurrences

For constant-coefficient recurrences, the following procedure can be used:

1. **Normalize the recurrence:** bring the coefficient of \(a_n\) to 1 if that coefficient is nonzero.
2. **Separate the homogeneous part:** replace \(g(n)\) with 0.
3. **Form the characteristic equation:** try \(r^n\) and find the roots with multiplicities.
4. **Write the homogeneous solution:** use \(C r^n\), or a polynomial in \(n\) times \(r^n\) when a root is repeated.
5. **Analyze the right-hand side:** identify constants, polynomials, exponentials, or sums of forms.
6. **Check for resonance:** if the exponential base of the right-hand side is a characteristic root, multiply the guessed form by \(n^s\), where \(s\) is the multiplicity of that root.
7. **Find a particular solution:** substitute the guessed form into the recurrence and equate coefficients.
8. **Add the two parts:** the general solution is the homogeneous solution plus the particular solution.
9. **Use initial conditions:** solve for the unknown constants.
10. **Verify by substitution:** substitute the found solution into the recurrence and check the initial conditions.

If the right-hand side does not belong to familiar forms, the undetermined coefficients method may be inconvenient. In that case, generating functions, transformations, or cumulative sums suited to the recurrence structure may be needed.

## 12. Connection to models and algorithms

### Model with input at each step

Suppose the amount of resource \(R_n\) in period \(n\) is updated according to:

\[
R_n=\alpha R_{n-1}+\beta
\]

where \(\alpha\) is the fraction of resource retained or scaling factor, and \(\beta\) is the fixed addition per period. When \(\beta\ne0\), this is a non-homogeneous linear recurrence.

If \(\alpha\ne1\), the solution has the form:

\[
R_n=\alpha^nR_0+\beta\frac{\alpha^n-1}{\alpha-1}
\]

If \(\alpha=1\), we have:

\[
R_n=R_0+n\beta
\]

The solution shows the cumulative effect of the initial state and the additions over many periods.

### Counting ways when new choices are added

A counting sequence may have the form:

\[
C_n=C_{n-1}+g(n)
\]

where \(g(n)\) is the number of new ways added at step \(n\). This is a first-order non-homogeneous linear recurrence. We can expand:

\[
C_n=C_0+\sum_{i=1}^{n}g(i)
\]

Turning the recurrence into a sum makes the cumulative contribution of each step clear.

### Distinguishing from divide-and-conquer recurrences

Not every recurrence in algorithm analysis is a constant-coefficient linear recurrence. For example:

\[
T(n)=2T(n/2)+n
\]

is a divide-and-conquer recurrence with subproblem index \(n/2\), not the linear form in immediately preceding terms \(T(n-1),T(n-2),\ldots\) studied in this lesson.

When choosing a solution method, identify the recurrence structure properly rather than applying the characteristic equation to every formula involving recursion.

## 13. Common mistakes

- **Dropping the forcing term:** a non-homogeneous recurrence must retain \(g(n)\) when finding a particular solution.
- **Solving only the homogeneous equation:** the homogeneous solution is not yet the full solution to the original problem.
- **Forgetting to add the particular solution:** the general solution must include both the homogeneous part and the particular part.
- **Guessing the wrong particular solution form:** the guessed form must match the type of function on the right-hand side.
- **Not checking for resonance:** if the base of the exponential is a characteristic root, multiply by \(n^s\).
- **Mistaking the multiplicity of the characteristic root:** a root of multiplicity \(s\) requires multiplying by \(n^s\), not just a single factor of \(n\).
- **Applying initial conditions too early:** find the general solution first, then solve for the constants.
- **Missing initial conditions:** a `k`-th order recurrence typically requires \(k\) consecutive initial values.
- **Confusing linearity with constant coefficients:** a linear recurrence can have `n`-dependent coefficients; the simple characteristic equation in this lesson applies to constant coefficients.
- **Misapplying to divide-and-conquer recurrences:** \(T(n)=2T(n/2)+n\) does not have the same form as a linear recurrence over immediately preceding indices.
- **Not substituting the solution back:** checking catches sign errors, coefficient errors, and initial-condition mistakes.

## 14. Self-check

**Exercise 1.** Which recurrence is non-homogeneous linear?

\[
a_n=2a_{n-1}+n
\]

This is a linear recurrence because the sequence terms appear to the first power; it is non-homogeneous because the right-hand side has the nonzero component \(n\).

**Exercise 2.** Find the general solution of:

\[
a_n-4a_{n-1}=0
\]

Characteristic equation \(r-4=0\), so:

\[
a_n^{(h)}=C4^n
\]

**Exercise 3.** Solve:

\[
a_n-3a_{n-1}=2^n,\qquad a_0=0
\]

Homogeneous solution is \(C3^n\). Try particular solution \(A2^n\); substituting gives \(A=-2\). Hence \(a_n=C3^n-2\cdot2^n\). From \(a_0=0\), it follows that \(C=2\):

\[
a_n=2\cdot3^n-2\cdot2^n
\]

**Exercise 4.** Why does the recurrence \(a_n-2a_{n-1}=2^n\) require trying a particular solution of the form \(An2^n\)?

Because 2 is a root of the characteristic equation \(r-2=0\). The form \(A2^n\) already lies in the homogeneous solution and thus cannot produce a nonzero right-hand side; multiply by \(n\) to handle resonance.

**Exercise 5.** Solve:

\[
a_n-a_{n-1}=n,\qquad a_0=0
\]

Homogeneous solution is \(C\). Since 1 is a characteristic root of multiplicity 1 and the right-hand side is a degree-1 polynomial, try particular solution \(An^2+Bn\). Substitute:

\[
2An+B-A=n
\]

It follows that \(A=B=1/2\), and the initial condition gives \(C=0\). Thus:

\[
a_n=\frac{n(n+1)}2
\]

**Exercise 6.** If the right-hand side is \(3+2^n\), how can a particular solution be found?

Find one separately for the constant component 3 and separately for the \(2^n\) component, check resonance for each component, and then add the two particular solutions by the superposition principle.

Non-homogeneous linear recurrences describe a system that both depends on previous states and receives a known influence at each step. Separating the homogeneous solution and particular solution, using the characteristic equation, identifying resonance, and applying initial conditions help find explicit formulas, verify models, and understand how external effects accumulate over time.
