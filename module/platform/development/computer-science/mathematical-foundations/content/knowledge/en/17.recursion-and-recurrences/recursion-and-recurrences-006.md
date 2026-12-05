# Characteristic equations and distinct roots

Many recursive problems in computer science lead to a sequence of numbers defined from previous values. For example, the number of ways to construct a structure of size \(n\) may depend on the number of ways to construct structures of smaller sizes. A **recurrence relation** describes that dependency. To find an explicit formula and analyze the growth rate, we often convert a homogeneous linear recurrence relation with constant coefficients into an algebraic equation called the **characteristic equation**.

When the characteristic equation has distinct roots, the solution to the recurrence relation is a linear combination of powers of those roots. For a second-order recurrence with two distinct roots \(r_1,r_2\), the general form is:

\[
a_n=A r_1^n+B r_2^n
\]

The constants \(A,B\) are determined from the initial conditions. If there are repeated roots, the formula must be supplemented with factors in \(n\); therefore one must check the multiplicity of each root before writing the general solution.

This lesson belongs to the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, in the Recursion and Recurrences chapter. We will construct the characteristic equation, prove the solution formula when the roots are distinct, solve systems for the constants, handle complex roots, and use the dominant root to understand the growth rate of a sequence.

## 1. Homogeneous linear recurrence relations

A `k`-th order linear recurrence relation with constant coefficients has the form:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}
\qquad(n\ge k)
\]

Where:

- \(a_n\) is the term to be determined.
- \(c_1,\ldots,c_k\) are fixed coefficients.
- \(a_0,a_1,\ldots,a_{k-1}\) are the \(k\) initial conditions.

The relation is called **linear** because previous terms appear only to the first power and are not multiplied together. It is **homogeneous** because there is no additive component depending solely on \(n\), such as \(+3^n\) or \(+n\).

Example:

\[
a_n=5a_{n-1}-6a_{n-2}
\]

is a second-order homogeneous linear recurrence with constant coefficients.

Meanwhile:

\[
a_n=5a_{n-1}-6a_{n-2}+n
\]

is a non-homogeneous linear recurrence, whereas:

\[
a_n=a_{n-1}^2+1
\]

is not a linear recurrence.

We assume the last coefficient \(c_k\ne0\), so that the recurrence genuinely has order \(k\). If \(c_k=0\), it can be reduced to a recurrence of lower order. The coefficients and sequence may be real or complex numbers; the characteristic equation is considered over the complex numbers so that there are always enough roots counting multiplicity.

## 2. Idea of trying a power form

To solve a homogeneous linear recurrence, we try finding a solution of the form:

\[
a_n=r^n
\]

where \(r\) is a constant to be determined.

Substituting into the `k`-th order recurrence:

\[
r^n=c_1r^{n-1}+c_2r^{n-2}
+\cdots+c_kr^{n-k}
\]

Since \(c_k\ne0\), the root \(r=0\) does not occur. We divide both sides by \(r^{n-k}\):

\[
r^k=c_1r^{k-1}+c_2r^{k-2}
+\cdots+c_{k-1}r+c_k
\]

Moving everything to one side:

\[
\boxed{
p(r)=r^k-c_1r^{k-1}-c_2r^{k-2}
-\cdots-c_{k-1}r-c_k=0
}
\]

This is the **characteristic equation** of the recurrence relation. The polynomial \(p(r)\) is called the characteristic polynomial.

Each root \(r\) of the characteristic equation produces a sequence \(r^n\) satisfying the recurrence. If \(k\) distinct roots are found, we have \(k\) independent solution sequences and can combine them to express any solution of the `k`-th order recurrence.

## 3. Characteristic equation of a second-order recurrence

Consider the relation:

\[
a_n=\alpha a_{n-1}+\beta a_{n-2}
\]

with \(\beta\ne0\). Try \(a_n=r^n\):

\[
r^n=\alpha r^{n-1}+\beta r^{n-2}
\]

Divide by \(r^{n-2}\):

\[
r^2-\alpha r-\beta=0
\]

This is a quadratic characteristic equation.

Its roots are:

\[
r_{1,2}=
\frac{\alpha\pm\sqrt{\alpha^2+4\beta}}{2}
\]

There are three possibilities:

1. Two distinct real roots if \(\alpha^2+4\beta>0\).
2. One repeated real root if \(\alpha^2+4\beta=0\).
3. Two complex conjugate roots if \(\alpha^2+4\beta<0\).

This lesson focuses on the case of two distinct roots. The double-root case is mentioned to distinguish the solution forms.

## 4. Solution formula when roots are distinct

Suppose the `k`-th degree characteristic equation has `k` distinct roots:

\[
r_1,r_2,\ldots,r_k
\]

Then the general solution of the recurrence is:

\[
\boxed{
a_n=A_1r_1^n+A_2r_2^n+\cdots+A_kr_k^n
}
\]

Where \(A_1,\ldots,A_k\) are constants determined from the initial conditions.

### 4.1. Why is each power a solution?

For each characteristic root \(r_i\), we have:

\[
r_i^k-c_1r_i^{k-1}-\cdots-c_k=0
\]

Multiply both sides by \(r_i^{n-k}\):

\[
r_i^n=c_1r_i^{n-1}+\cdots+c_kr_i^{n-k}
\]

Thus the sequence \(r_i^n\) satisfies the recurrence.

Because the recurrence is homogeneous linear, every linear combination of solutions is also a solution. Therefore:

\[
a_n=\sum_{i=1}^{k}A_ir_i^n
\]

satisfies the relation for any choice of constants \(A_i\).

### 4.2. Why does the formula cover all solutions?

A `k`-th order recurrence is uniquely determined by \(k\) initial values \(a_0,\ldots,a_{k-1}\). To determine the constants, we solve the system:

\[
\begin{aligned}
a_0&=A_1+A_2+\cdots+A_k\\
a_1&=A_1r_1+A_2r_2+\cdots+A_kr_k\\
&\ \vdots\\
a_{k-1}&=A_1r_1^{k-1}+\cdots+A_kr_k^{k-1}
\end{aligned}
\]

The coefficient matrix of this system is the Vandermonde matrix:

\[
V=
\begin{bmatrix}
1&1&\cdots&1\\
r_1&r_2&\cdots&r_k\\
r_1^2&r_2^2&\cdots&r_k^2\\
\vdots&\vdots&\ddots&\vdots\\
r_1^{k-1}&r_2^{k-1}&\cdots&r_k^{k-1}
\end{bmatrix}
\]

Its determinant is:

\[
\det(V)=\prod_{1\le i<j\le k}(r_j-r_i)
\]

Because the roots are distinct, every factor \(r_j-r_i\) is nonzero. Hence \(\det(V)\ne0\), and the system has a unique solution \(A_1,\ldots,A_k\) for every tuple of initial conditions.

Since the formula produces a solution matching the initial conditions, and the recurrence uniquely determines the sequence from those conditions, the formula is the general solution.

## 5. Specific formula for two distinct roots

For the second-order recurrence:

\[
a_n=\alpha a_{n-1}+\beta a_{n-2}
\]

if the characteristic equation has two distinct roots \(r_1,r_2\), we write:

\[
\boxed{a_n=Ar_1^n+Br_2^n}
\]

Using the two initial conditions \(a_0,a_1\):

\[
a_0=A+B
\]

\[
a_1=Ar_1+Br_2
\]

Solving the system of two equations:

\[
\boxed{
A=\frac{a_1-a_0r_2}{r_1-r_2}
}
\]

\[
\boxed{
B=\frac{a_0r_1-a_1}{r_1-r_2}
}
\]

The nonzero denominator is precisely the condition that the two roots are distinct.

After determining \(A,B\), substitute into the formula to obtain an explicit expression for every \(a_n\), without needing to compute preceding terms one by one.

## 6. Example 1: recurrence with two distinct integer roots

Solve the recurrence:

\[
a_n=5a_{n-1}-6a_{n-2}
\]

with:

\[
a_0=1,\qquad a_1=4
\]

**Step 1: Form the characteristic equation.**

Try \(a_n=r^n\), giving:

\[
r^2-5r+6=0
\]

Factor:

\[
(r-2)(r-3)=0
\]

The two roots are:

\[
r_1=2,\qquad r_2=3
\]

They are distinct.

**Step 2: Write the general solution.**

\[
a_n=A2^n+B3^n
\]

**Step 3: Use the initial conditions.**

For \(n=0\):

\[
A+B=1
\]

For \(n=1\):

\[
2A+3B=4
\]

Subtract twice the first equation from the second equation:

\[
B=2
\]

It follows that \(A=-1\).

**Result:**

\[
\boxed{a_n=-2^n+2\cdot3^n}
\]

**Check:**

- \(n=0\): \(-1+2=1=a_0\).
- \(n=1\): \(-2+6=4=a_1\).
- \(n=2\): \(-4+18=14\), and the recurrence gives \(5\cdot4-6\cdot1=14\).

The explicit formula matches the initial conditions and recurrence steps.

## 7. Example 2: the Fibonacci sequence

The Fibonacci sequence is defined as:

\[
F_0=0,\qquad F_1=1
\]

\[
F_n=F_{n-1}+F_{n-2}\qquad(n\ge2)
\]

**Step 1: Characteristic equation.**

Try \(F_n=r^n\):

\[
r^2-r-1=0
\]

Solve the equation:

\[
r=\frac{1\pm\sqrt5}{2}
\]

Set:

\[
\varphi=\frac{1+\sqrt5}{2},
\qquad
\psi=\frac{1-\sqrt5}{2}
\]

The two roots are distinct.

**Step 2: Write the general solution.**

\[
F_n=A\varphi^n+B\psi^n
\]

**Step 3: Use the initial conditions.**

For \(n=0\):

\[
A+B=0
\]

For \(n=1\):

\[
A\varphi+B\psi=1
\]

From \(B=-A\):

\[
A(\varphi-\psi)=1
\]

Since \(\varphi-\psi=\sqrt5\), we get:

\[
A=\frac1{\sqrt5},\qquad B=-\frac1{\sqrt5}
\]

Therefore:

\[
\boxed{
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}
}
\]

This is Binet's formula. It allows computing the `n`-th Fibonacci number directly in an exact mathematical model, although in computer implementations one must pay attention to floating-point errors and integer size.

### 7.1. Growth rate of Fibonacci

We have:

\[
|\psi|=\left|\frac{1-\sqrt5}{2}\right|<1
\]

so \(\psi^n\to0\). The component \(\varphi^n\) dominates the formula:

\[
F_n\sim\frac{\varphi^n}{\sqrt5}
\]

The symbol \(\sim\) means the ratio of the two sides approaches 1. Thus:

\[
F_n=\Theta(\varphi^n)
\]

The Fibonacci sequence grows exponentially with base \(\varphi\), even though the recurrence itself merely adds the two previous terms.

## 8. Example 3: third-order recurrence with three distinct roots

Consider:

\[
a_n=6a_{n-1}-11a_{n-2}+6a_{n-3}
\]

with initial conditions:

\[
a_0=6,\qquad a_1=14,\qquad a_2=36
\]

**Step 1: Form the characteristic equation.**

\[
r^3-6r^2+11r-6=0
\]

Factor:

\[
(r-1)(r-2)(r-3)=0
\]

The three distinct roots are \(1,2,3\).

**Step 2: Write the general solution.**

\[
a_n=A+B2^n+C3^n
\]

**Step 3: Use the three initial conditions.**

\[
\begin{cases}
A+B+C=6\\
A+2B+3C=14\\
A+4B+9C=36
\end{cases}
\]

Subtract the first equation from the second:

\[
B+2C=8
\]

Subtract the second equation from the third:

\[
2B+6C=22
\]

Or:

\[
B+3C=11
\]

Subtract the two new equations:

\[
C=3,\qquad B=2
\]

It follows that:

\[
A=1
\]

**Result:**

\[
\boxed{a_n=1+2^n+3\cdot3^n}
\]

This can be written \(a_n=1+2^n+3^{n+1}\). Checking \(n=0,1,2\) yields 6, 14, 36 respectively, matching the initial conditions.

This example shows the direct extension of the method: a `k`-th order recurrence with `k` distinct roots needs `k` initial conditions to find `k` constants.

## 9. Distinct complex roots and real sequences

A characteristic polynomial with real coefficients can have complex roots. If \(r=a+bi\) is a non-real root, its conjugate \(\overline r=a-bi\) is also a root.

With two conjugate roots:

\[
r=\rho e^{i\theta},\qquad
\overline r=\rho e^{-i\theta}
\]

the two corresponding components have the form:

\[
Ar^n+\overline A\,\overline r^{\,n}
\]

If the initial conditions and recurrence coefficients are all real, the accompanying constants are conjugates. Writing \(A=Re^{i\phi}\), we get:

\[
Ar^n+\overline A\,\overline r^{\,n}
=2R\rho^n\cos(n\theta+\phi)
\]

This is a real expression. Thus complex roots do not mean the original sequence must take complex values; conjugate pairs combine into a real oscillatory component.

### 9.1. Example of complex roots

Consider the recurrence:

\[
a_n=2a_{n-1}-2a_{n-2}
\]

Characteristic equation:

\[
r^2-2r+2=0
\]

has two roots:

\[
r_1=1+i,\qquad r_2=1-i
\]

Written in polar form:

\[
1\pm i=\sqrt2\,e^{\pm i\pi/4}
\]

The general real solution has the form:

\[
a_n=(\sqrt2)^n
\left(C\cos\frac{n\pi}{4}
+D\sin\frac{n\pi}{4}\right)
\]

where \(C,D\) are real constants determined from the two initial conditions.

The amplitude grows as \((\sqrt2)^n\), while the trigonometric factors create oscillation with \(n\). This example illustrates that complex characteristic roots encode both growth and oscillation of the sequence.

## 10. Distinct roots and repeated roots

It is necessary to distinguish the two cases because the general solution forms differ.

### 10.1. All roots are distinct

If the `k`-th degree characteristic equation has `k` distinct roots \(r_1,\ldots,r_k\), then:

\[
a_n=A_1r_1^n+\cdots+A_kr_k^n
\]

Each root contributes a separate power component.

### 10.2. Repeated roots exist

If a root \(r\) has multiplicity \(m\), the corresponding components have the form:

\[
r^n,\ nr^n,\ n^2r^n,\ldots,n^{m-1}r^n
\]

Therefore, if \(r\) is a double root of a second-order recurrence, the general solution is:

\[
a_n=(A+Bn)r^n
\]

If there are two distinct roots \(r_1,r_2\) and \(r_1\) has multiplicity two in a third-order recurrence, the solution form is:

\[
a_n=(A+Bn)r_1^n+Cr_2^n
\]

One must not use a formula containing only \(A_ir_i^n\) when a root is repeated; in that case the additional independent components contain powers of \(n\).

### 10.3. Short example of a double root

Consider:

\[
a_n=4a_{n-1}-4a_{n-2}
\]

Characteristic equation:

\[
r^2-4r+4=(r-2)^2=0
\]

The root \(r=2\) has multiplicity two, so the general solution is:

\[
a_n=(A+Bn)2^n
\]

This form differs from \(A2^n+B2^n\), because the second expression has only one degree of freedom after combining the two coefficients.

## 11. Dominant root and growth rate

After finding the general solution, we can use the magnitudes of the characteristic roots to analyze the growth rate.

Suppose:

\[
a_n=A_1r_1^n+\cdots+A_kr_k^n
\]

and there exists a unique root \(r_j\) with the largest modulus:

\[
|r_j|>|r_i|\qquad(i\ne j)
\]

If \(A_j\ne0\), we can factor out \(r_j^n\):

\[
a_n=A_jr_j^n
\left(
1+\sum_{i\ne j}\frac{A_i}{A_j}
\left(\frac{r_i}{r_j}\right)^n
\right)
\]

Since \(|r_i/r_j|<1\), the inner ratios approach 0. Hence:

\[
\boxed{a_n\sim A_jr_j^n}
\]

This conclusion requires that the dominant root be unique and its coefficient be nonzero. If two or more roots share the largest modulus, those components may cause oscillation or cancellation at some indices; in that case, the components must be analyzed together rather than choosing a single root.

### 11.1. Dominant root example

From the example:

\[
a_n=-2^n+2\cdot3^n
\]

the two roots have moduli 2 and 3. The root 3 is uniquely dominant, and its coefficient 2 is nonzero. We have:

\[
a_n=2\cdot3^n
\left(1-\frac12\left(\frac23\right)^n\right)
\]

The parenthesized term approaches 1. Therefore:

\[
a_n\sim2\cdot3^n
\]

and:

\[
a_n=\Theta(3^n)
\]

The term \(-2^n\) does not affect the final growth order because it is strictly smaller than \(3^n\).

## 12. Connection to algorithm analysis

Recurrence relations appear when an algorithm calls itself on smaller inputs or when the number of structures at the current size depends on previous sizes.

### 12.1. Recurrence describing the number of ways

If the number of ways at step \(n\) is the sum of the number of ways at the two previous steps:

\[
C_n=C_{n-1}+C_{n-2}
\]

then the sequence has the same growth form as Fibonacci. The characteristic equation shows:

\[
C_n=A\varphi^n+B\psi^n
\]

with constants depending on the initial conditions. If \(A\ne0\), the \(\varphi^n\) component dominates.

### 12.2. Recurrence describing running time

An algorithm may have an operation count satisfying:

\[
T(n)=3T(n-1)-2T(n-2)+O(1)
\]

The corresponding homogeneous recurrence has the characteristic equation:

\[
r^2-3r+2=0
\]

with two distinct roots 1 and 2. The homogeneous solution has the form:

\[
T_h(n)=A+B2^n
\]

Because the original recurrence has a non-homogeneous component \(O(1)\), we need to find an additional particular solution or use an appropriate method for the non-homogeneous part before concluding the full formula. The characteristic equation of the homogeneous part still provides the fundamental roots and indicates which growth components may appear.

### 12.3. When is the characteristic method appropriate?

This method applies directly when the recurrence is:

- Linear in the previous terms.
- With coefficients independent of \(n\).
- Homogeneous.
- Provided with a number of initial conditions matching the recurrence order.

For non-homogeneous recurrences, we usually solve the homogeneous part first and then add a particular solution. For coefficients depending on \(n\), such as \(a_n=n a_{n-1}+a_{n-2}\), the constant-coefficient characteristic equation does not apply directly.

## 13. Procedure for solving recurrences via the characteristic equation

For a homogeneous linear recurrence with constant coefficients, follow this sequence:

1. **Identify the order:** count how many previous terms are used and record all initial conditions.
2. **Write the recurrence in proper form:** \(a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}\).
3. **Form the characteristic polynomial:** \(p(r)=r^k-c_1r^{k-1}-\cdots-c_k\).
4. **Solve the equation:** find all roots, including complex roots and multiplicities.
5. **Classify the roots:** check whether they are distinct or have repeated roots.
6. **Write the general solution form:** for distinct roots use \(\sum A_ir_i^n\); for a root of multiplicity \(m\), include factors \(1,n,\ldots,n^{m-1}\).
7. **Use initial conditions:** set up the system of equations to determine the constants.
8. **Check:** substitute the first few indices into the formula and the recurrence to catch algebraic errors.
9. **Analyze growth:** examine the largest-modulus root and its accompanying coefficient; watch out for multiple roots with the same modulus.

Quick checklist table:

| Item | Question to answer |
|---|---|
| Recurrence order | How many initial conditions are needed? |
| Characteristic polynomial | Are the signs and coefficients right? |
| Roots | Are there \(k\) roots counting multiplicity? |
| Distinct or repeated | Does the solution formula have the right form? |
| Constants | Have all initial conditions been used? |
| Verification | Does the formula reproduce the initial terms accurately? |
| Growth | Which root is dominant and is its coefficient nonzero? |

## 14. Common mistakes

1. **Sign errors in the characteristic polynomial:** for \(a_n=c_1a_{n-1}+c_2a_{n-2}\), the equation is \(r^2-c_1r-c_2=0\).
2. **Forgetting initial conditions:** the general solution has undetermined constants; `k` initial conditions are required.
3. **Using the distinct-root formula for repeated roots:** repeated roots require additional factors in powers of \(n\).
4. **Confusing characteristic roots with sequence terms:** \(r_i\) is a root of the polynomial, whereas \(A_ir_i^n\) is a component in the sequence formula.
5. **Ignoring complex roots:** complex conjugate roots can combine into real expressions containing sin and cos.
6. **Assuming the root with largest modulus always dominates:** if its corresponding coefficient is 0 then that component does not appear; if there are multiple roots with the largest modulus then oscillation may occur.
7. **Treating a non-homogeneous recurrence as if it were homogeneous:** the characteristic equation only solves the homogeneous part; a particular solution must be added.
8. **Using the characteristic equation for \(n\)-dependent coefficients:** this method does not apply directly when coefficients vary with the index.
9. **Checking only a few values:** checking a few terms helps detect errors, while proving the general formula relies on substitution and the uniqueness of the recurrence.

## 15. Self-check exercises

**Exercise 1.** Solve the recurrence:

\[
a_n=3a_{n-1}-2a_{n-2},\qquad
a_0=2,\quad a_1=5
\]

**Answer:** Characteristic equation:

\[
r^2-3r+2=(r-1)(r-2)=0
\]

General solution \(a_n=A+B2^n\). Initial conditions give \(A+B=2\), \(A+2B=5\), so \(A=-1,B=3\). Thus:

\[
a_n=-1+3\cdot2^n
\]

**Exercise 2.** Determine the characteristic equation of:

\[
a_n=4a_{n-1}+5a_{n-2}
\]

**Answer:**

\[
r^2-4r-5=0
\]

which has distinct roots \(r=5\) and \(r=-1\).

**Exercise 3.** For the recurrence:

\[
a_n=2a_{n-1}-a_{n-2}
\]

what form does the characteristic equation have and why is the two-distinct-roots formula not used?

**Answer:** \(r^2-2r+1=(r-1)^2=0\). The root 1 is a double root, so the general form is:

\[
a_n=A+Bn
\]

**Exercise 4.** If the distinct characteristic roots are \(r_1=4\), \(r_2=2\), and the coefficient of \(4^n\) is nonzero, which component determines the growth rate?

**Answer:** The component \(4^n\) is uniquely dominant, so the sequence has growth order \(\Theta(4^n)\), assuming no other component of the same modulus cancels it.

## Conclusion

For a homogeneous linear recurrence with constant coefficients, the trial \(a_n=r^n\) leads to the characteristic equation:

\[
r^k-c_1r^{k-1}-\cdots-c_k=0
\]

If the equation has \(k\) distinct roots \(r_1,\ldots,r_k\), the general solution is:

\[
a_n=A_1r_1^n+\cdots+A_kr_k^n
\]

The constants are uniquely determined from the \(k\) initial conditions thanks to the nonzero Vandermonde determinant. Complex conjugate roots can be combined into real expressions; repeated roots require additional factors in powers of \(n\). After finding the formula, the modulus of the dominant root and its corresponding coefficient help determine the growth rate of the sequence. This is an important tool for analyzing recurrences arising in recursive algorithms, counting structures, and modeling discrete processes.
