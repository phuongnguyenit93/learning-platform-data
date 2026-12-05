# Polynomials, polynomial division, and roots

A polynomial is an algebraic expression formed from coefficients and nonnegative integer powers of a variable. Polynomials can be added, subtracted, multiplied, and divided according to an algorithm with remainder analogous to integer division. When a value is substituted for the variable, we obtain the value of the polynomial; if the result equals 0, that value is a root.

Three ideas are closely linked: polynomial division produces a quotient and a remainder; the remainder theorem states that the remainder upon dividing by `x-a` is precisely `f(a)`; the factor theorem turns the condition `f(a)=0` into divisibility by `x-a`. These results help analyze roots, factor expressions, and build expression-processing algorithms in computer science.

## 1. Definition of a polynomial

Let `F` be a number field, such as `ℚ`, `ℝ`, or `ℂ`. A polynomial in one variable `x` over `F` has the form:

\[
f(x)=a_nx^n+a_{n-1}x^{n-1}+\cdots+a_1x+a_0,
\]

where `a₀,...,aₙ ∈ F`, `n` is a nonnegative integer, and the numbers `aᵢ` are called coefficients. If `aₙ ≠ 0`, the degree of the polynomial is `n`:

\[
\deg f=n.
\]

The coefficient `aₙ` is called the *leading coefficient*. The term `aₙxⁿ` is the leading term.

Example:

\[
f(x)=3x^4-2x^2+7x-5
\]

has degree 4, leading coefficient 3, and constant term -5. The coefficient of `x³` equals 0; a missing intermediate power does not change the definition of a polynomial.

A polynomial without the variable is essentially a constant polynomial. For example, `f(x)=7` has degree 0. For the zero polynomial `f(x)=0`, the common convention is to set the degree to `−∞` or leave the degree undefined; the convention must be stated when a formula may apply to the zero polynomial.

## 2. Polynomials as formal objects

A polynomial is determined by its sequence of coefficients, not merely by its values at a few points. For instance:

\[
f(x)=x^2-1,\qquad g(x)=(x-1)(x+1)
\]

are two ways of writing the same polynomial because expanding gives the same coefficients.

Over an infinite field such as `ℚ`, `ℝ`, or `ℂ`, two distinct polynomials cannot take the same value at every element of the field. However, over a finite field, two distinct formal polynomials can define the same function on the elements of the field. For example, over the field `F₂={0,1}`:

\[
x^2\quad\text{and}\quad x
\]

take the same value at both 0 and 1, even though they are two distinct polynomials. When doing polynomial algebra, one must distinguish a formal polynomial from the function obtained when evaluating the polynomial over a finite domain.

## 3. Basic operations

Two polynomials are added or subtracted by adding or subtracting the coefficients of matching powers. Example:

\[
\begin{aligned}
&(2x^3-x^2+4x+1)\\
&\quad +(x^3+3x^2-2x+5)\\
&=3x^3+2x^2+2x+6.
\end{aligned}
\]

When multiplying, apply distributivity and the rule `xᶦ·xʲ=xⁱ⁺ʲ`:

\[
\begin{aligned}
(x+2)(x^2-3x+1)
&=x^3-3x^2+x\\
&\quad+2x^2-6x+2\\
&=x^3-x^2-5x+2.
\end{aligned}
\]

If `f,g` are nonzero polynomials, their degrees satisfy:

\[
\deg(f+g)\le\max(\deg f,\deg g),
\]

\[
\deg(fg)=\deg f+\deg g.
\]

The inequality for addition can be strict because leading terms can cancel out. For example `(x²+1)+(-x²+3)=4`, where the degree of the sum is smaller than the degree of each polynomial.

## 4. Evaluating a polynomial at a value

Given a polynomial `f(x)` and a value `a∈F`, the value `f(a)` is computed by substituting `a` for every `x` and performing the operations in the field `F`.

Example:

\[
f(x)=2x^3-x^2+3x-4.
\]

At `x=2`:

\[
f(2)=2(8)-4+6-4=14.
\]

Polynomial evaluation can be carried out by computing each power directly, yet Horner's method usually reduces the number of multiplications:

\[
a_nx^n+\cdots+a_1x+a_0
=(((a_nx+a_{n-1})x+a_{n-2})x+\cdots)x+a_0.
\]

With the example above:

\[
f(x)=((2x-1)x+3)x-4.
\]

Horner evaluation requires a number of operations linear in the degree of the polynomial.

## 5. Polynomial division algorithm

Given two polynomials `f(x)` and `g(x)` over a field `F`, with `g(x)≠0`. The polynomial division theorem guarantees the existence of two unique polynomials `q(x)` and `r(x)` such that:

\[
\boxed{f(x)=q(x)g(x)+r(x)}
\]

where:

\[
r(x)=0\quad\text{or}\quad\deg r<\deg g.
\]

`q(x)` is the quotient and `r(x)` is the remainder. The degree condition on the remainder guarantees that division terminates after finitely many steps and that the representation is unique.

### Step-by-step division

Suppose the degree of `f` is greater than or equal to the degree of `g`:

1. Divide the leading term of the current polynomial by the leading term of `g` to find a term of the quotient.
2. Multiply the newly found term by `g`.
3. Subtract that product from the current polynomial to cancel the highest-degree term.
4. Repeat until the remaining polynomial equals 0 or has degree smaller than `g`.

Because the leading coefficient of `g` must have an inverse, division is guaranteed when coefficients belong to a field. With coefficients in a ring such as `ℤ`, division may fail to produce a quotient with integer coefficients.

## 6. Example of polynomial division with remainder

Divide:

\[
f(x)=2x^3-3x^2+4x-5
\]

by:

\[
g(x)=x-2.
\]

**Step 1:** divide the leading term `2x³` by `x`, obtaining `2x²`. Multiply and subtract:

\[
\begin{aligned}
&(2x^3-3x^2+4x-5)\\
&\quad-(2x^2)(x-2)\\
&=x^2+4x-5.
\end{aligned}
\]

**Step 2:** divide `x²` by `x`, obtaining `x`. Multiply and subtract:

\[
(x^2+4x-5)-x(x-2)=6x-5.
\]

**Step 3:** divide `6x` by `x`, obtaining `6`. Multiply and subtract:

\[
(6x-5)-6(x-2)=7.
\]

The remainder 7 has degree 0, smaller than the degree 1 of `x-2`, so we stop. We have:

\[
\boxed{2x^3-3x^2+4x-5=(x-2)(2x^2+x+6)+7.}
\]

Thus the quotient is `2x²+x+6` and the remainder is 7.

## 7. Divisibility by a polynomial

A polynomial `g(x)` divides `f(x)` if there exists a polynomial `q(x)` such that:

\[
f(x)=q(x)g(x).
\]

This is equivalent to the remainder in the division of `f` by `g` being the zero polynomial.

Example:

\[
x^3-2x^2+4x-8=(x-2)(x^2+4).
\]

Because the remainder equals 0, `x-2` divides the polynomial `x³-2x²+4x-8`.

Note: if dividing polynomials with integer coefficients, the quotient may have rational coefficients. For example, `x` divided by `2` has quotient `x/2` in `ℚ[x]`, yet has no quotient in `ℤ[x]`. Statements about division must always specify the coefficient field or ring under consideration.

## 8. Remainder theorem

If a polynomial `f(x)` is divided by `x-a`, the remainder is a constant because the divisor has degree 1. The remainder theorem states that this constant is precisely `f(a)`.

**Remainder theorem:** For a polynomial `f(x)` over a field `F` and `a∈F`, when dividing `f(x)` by `x-a`, we have:

\[
f(x)=q(x)(x-a)+r,
\]

where `r∈F`. Substituting `x=a`:

\[
f(a)=q(a)(a-a)+r=r.
\]

Therefore:

\[
\boxed{r=f(a).}
\]

For example, with `f(x)=2x³-3x²+4x-5`, when dividing by `x-2`, the remainder must be:

\[
f(2)=16-12+8-5=7,
\]

matching the division result from the previous section.

The remainder theorem allows finding the remainder without performing the full polynomial division.

## 9. Factor theorem and roots of a polynomial

An element `a∈F` is called a root of the polynomial `f` if:

\[
f(a)=0.
\]

The *factor theorem* states:

\[
\boxed{f(a)=0\quad\Longleftrightarrow\quad(x-a)\text{ divides }f(x).}
\]

**Proof:** by the remainder theorem, the remainder when dividing `f(x)` by `x-a` is `f(a)`. The remainder equals 0 if and only if the division is exact, so the equivalence holds.

Example:

\[
f(x)=x^2-5x+6=(x-2)(x-3).
\]

Hence `f(2)=0` and `f(3)=0`; the two roots are 2 and 3.

Another example:

\[
g(x)=x^2+1.
\]

Over the field of real numbers, `g(x)>0` for all `x∈ℝ`, so there are no real roots. Over the field of complex numbers, the two roots are `i` and `-i`. Roots are always understood relative to the field under consideration.

## 10. Number of roots does not exceed degree

Every nonzero polynomial of degree `n` over a field has at most `n` distinct roots in that field. There is no need to assume the field has more than `n` elements.

**Idea of proof by induction on degree:**

- Degree 0: a nonzero constant polynomial has no roots.
- Inductive step: if a polynomial `f` of degree `n` has a root `a`, by the factor theorem we write `f(x)=(x-a)g(x)`, where `g` has degree `n-1`. Every root of `f` distinct from `a` is a root of `g`. By the inductive hypothesis, `g` has at most `n-1` distinct roots. Adding `a`, `f` has at most `n` roots.

Important corollary: if two polynomials of degree at most `n` over a field having more than `n` elements take the same value at more than `n` distinct points, then they are the same polynomial. Considering their difference, we obtain a polynomial of degree at most `n` with more than `n` roots; the difference must be the zero polynomial.

In a finite field with `q` elements, the conclusion still holds that the number of distinct roots cannot exceed the degree, yet a polynomial of large degree can vanish at every element of the field. For example, `x^q-x` equals 0 on every element of a finite field with `q` elements.

## 11. Multiplicity of a root

If `a` is a root and we can factor:

\[
f(x)=(x-a)^m g(x),\qquad g(a)\ne0,
\]

then `a` is a root of *multiplicity `m`*. When `m=1`, the root is called a simple root; when `m≥2`, it is a multiple root.

Example:

\[
f(x)=(x-1)^2(x+2).
\]

The root `1` has multiplicity 2, while the root `-2` has multiplicity 1. The sum of multiplicities of the factored-out roots does not exceed the degree of the polynomial.

In a field of characteristic 0, derivatives can be used to test multiple roots: if `f(a)=0` and `f'(a)≠0`, then `a` is a simple root. If `f(a)=f'(a)=0`, the root has multiplicity at least 2. In a field of positive characteristic, care is needed because the formal derivative can be 0 for non-constant polynomials; for instance, the derivative of `x^p` in characteristic `p` is 0.

## 12. Synthetic division

When dividing by a linear polynomial `x-a`, synthetic division can be used to compute the quotient and remainder faster. For the polynomial:

\[
f(x)=a_nx^n+a_{n-1}x^{n-1}+\cdots+a_0,
\]

we only need to work with the sequence of coefficients `aₙ,...,a₀` and the value `a`.

Example dividing `2x³-3x²+4x-5` by `x-2`:

```text
2 |  2  -3   4  -5
  |      4   2  12
  ----------------
     2   1   6   7
```

The bottom row gives the quotient coefficients `2,1,6` and remainder `7`. Hence:

\[
f(x)=(x-2)(2x^2+x+6)+7.
\]

Synthetic division is a way of organizing polynomial division by `x-a`; it does not replace general division when the divisor has degree greater than 1.

## 13. Representing and dividing polynomials in programs

One way to represent a polynomial is an array of coefficients in ascending order of powers:

```text
coeff[i] = hệ số của x^i
```

For example, `3x³ - 2x + 5` is stored as `[5, -2, 0, 3]`. This representation is convenient for accessing coefficients and performing addition, multiplication, or division.

### Pseudocode for long division

Suppose coefficients belong to a field and trailing zero coefficients have been removed from the array, except when the zero polynomial is represented by an empty array:

```text
divide(f, g):
    require g is not the zero polynomial
    q = zero polynomial
    r = copy(f)

    while r is not zero and degree(r) >= degree(g):
        k = degree(r) - degree(g)
        c = leadingCoefficient(r) / leadingCoefficient(g)
        q[k] = q[k] + c

        for i from 0 to degree(g):
            r[i + k] = r[i + k] - c * g[i]

        trimTrailingZeroCoefficients(r)

    return (q, r)
```

In each iteration, the leading term of `r` is eliminated. The degree of the remainder decreases strictly, so the algorithm terminates. The result satisfies `f=qg+r` and `r=0` or `deg(r)<deg(g)`.

If `deg(f)=n` and `deg(g)=m≤n`, this direct implementation performs at most `n-m+1` iterations; each iteration updates at most `m+1` coefficients. The complexity in number of field operations is `O((n-m+1)(m+1))`, often written compactly as `O(nm)` when `n,m` are positive. Faster polynomial multiplication/division algorithms can improve complexity for high-degree polynomials, though they are unnecessary for basic examples.

### Note on floating-point arithmetic

If coefficients are stored using `double`, divisions and subtractions can introduce rounding errors. A theoretically zero coefficient may become a very small nonzero number, making degree or remainder determination via exact comparison `== 0.0` unreliable. For problems requiring exact results, rational numbers or exact arithmetic can be used; if floating-point is used, an error tolerance threshold must be specified and its impact analyzed.

## 14. Applications in computer science

### Polynomial interpolation

Given `n+1` points with coordinates in a field and pairwise distinct x-coordinates, there exists a unique polynomial with coefficients in that field, of degree at most `n`, passing through all the points. This is the basis of Lagrange and Newton interpolation, used in data approximation, numerical computation, and coding.

### Polynomial hashing and modular evaluation

A sequence of coefficients can be viewed as a polynomial:

\[
H(x)=c_0+c_1x+\cdots+c_nx^n\pmod p.
\]

Evaluating at a base `b` produces a polynomial-form hash value. If `p` is prime, the computation is performed in the finite field `F_p`. The difference of two distinct sequences can form a nonzero polynomial; by the root-count theorem, a polynomial of degree `n` has at most `n` roots in `F_p`. This is the basis for certain collision probability analyses when the base is chosen at random. However, parameter selection, string encoding, and the adversary model all affect practical guarantees; simple polynomial hashing is not automatically a cryptographic hash function.

### Root detection and expression checking

The remainder theorem enables quickly checking whether a value is a root by computing `f(a)`. The factor theorem allows factoring out `x-a` once `f(a)=0` is confirmed. These techniques are used in computer algebra systems, expression processors, and certain root-finding algorithms.

## 15. Common mistakes

**Dividing when the divisor is the zero polynomial.** The division theorem requires `g(x)≠0`. One cannot take the inverse of the leading coefficient of the zero polynomial.

**Forgetting the remainder degree condition.** A division result is complete only when `r=0` or `deg(r)<deg(g)`. If the remainder still has degree greater than or equal to the divisor, division is not finished.

**Using coefficient division outside a field.** Over `ℤ[x]`, the quotient might not have integer coefficients. One must specify whether coefficients belong to `ℚ`, `ℝ`, `ℂ`, or another structure.

**Confusing roots with having constant term equal to 0.** A constant term `a₀=0` indicates `f(0)=0`, so 0 is a root; however, a polynomial can have other roots even when the constant term is nonzero.

**Assuming every polynomial has real roots.** `x²+1` has no roots in `ℝ`, even though it has roots in `ℂ`.

**Confusing number of roots with degree when there are repeated roots.** A polynomial of degree `n` has at most `n` distinct roots; if counted with multiplicity, the sum of multiplicities of the roots also does not exceed `n`.

**Using exact floating-point comparison to determine a zero remainder.** Rounding error can make a very small coefficient nonzero. An appropriate arithmetic representation must be chosen.

## 16. Workflow for solving polynomial problems

1. Identify the coefficient field and write the polynomial in order of powers.
2. Determine the degree and leading coefficient; handle the zero polynomial separately if needed.
3. If division is needed, ensure the divisor is nonzero and its leading coefficient has an inverse.
4. Perform long division or synthetic division if the divisor has the form `x-a`.
5. Recheck the identity `f=qg+r` and the degree condition on the remainder.
6. If testing a root `a`, compute `f(a)`; if it equals 0, apply the factor theorem.
7. When counting roots, distinguish the field under consideration and the multiplicity of each root.
8. If implementing, choose the coefficient representation and analyze error/complexity.

## 17. Self-check

1. Determine the degree and leading coefficient of `f(x)=4x⁵-3x²+7`.
2. Divide `2x³-3x²+4x-5` by `x-2`; find the quotient and remainder.
3. By the remainder theorem, what is the remainder when dividing `f(x)=x³-4x+1` by `x-2`?
4. Why is `a` a root of `f` if and only if `x-a` divides `f(x)`?
5. At most how many distinct roots can a nonzero polynomial of degree 4 have in a field?
6. Does `x²+1` have roots in `ℝ`? What about in `ℂ`?
7. Why is polynomial division guaranteed over `ℚ[x]`, yet does not always have a quotient in `ℤ[x]`?
8. For `f(x)=(x-1)²(x+2)`, state the roots and their multiplicities.

**Suggested answers:**

1. Degree 5, leading coefficient 4.
2. Quotient `2x²+x+6`, remainder 7.
3. `f(2)=8-8+1=1`, so the remainder is 1.
4. By the remainder theorem, the remainder when dividing by `x-a` is precisely `f(a)`; the remainder is 0 if and only if division is exact.
5. At most 4 distinct roots.
6. No real roots; two complex roots `i` and `-i`.
7. Because the leading coefficient of the divisor might not have an inverse in `ℤ`; for example, dividing `x` by 2 requires coefficient `1/2`.
8. Root 1 has multiplicity 2; root -2 has multiplicity 1.

## Conclusion

A polynomial is a finite expression in nonnegative integer powers of a variable with coefficients belonging to a field. Polynomial division produces a unique quotient and a remainder of smaller degree than the divisor. When dividing by `x-a`, the remainder equals `f(a)`, so `a` is a root if and only if `x-a` is a factor of `f`. A nonzero polynomial of degree `n` has at most `n` distinct roots; root multiplicity describes how many times a linear factor appears. These results are foundational for polynomial-processing algorithms, interpolation, modular computation, and expression analysis in computer science.
