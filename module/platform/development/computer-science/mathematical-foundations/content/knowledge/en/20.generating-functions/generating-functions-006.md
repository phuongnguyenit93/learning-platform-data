# Extracting coefficients from standard expansions

In the **Generating Functions** chapter, this lesson presents how to extract the coefficient of a power from standard expansions such as the geometric series, Newton's binomial theorem, the exponential function, logarithms, and trigonometric functions. Instead of directly multiplying out long expansions, we recognize the standard form, use algebraic transformations or derivatives to bring the expression into a known form, and then read off the required coefficient.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it trains reasoning about correctness, analyzing algorithm growth, and modeling problems with mathematical notation and structures. Coefficient extraction skills help exploit generating functions to count configurations, solve recurrence relations, and analyze combinatorial algorithms.

After this lesson, learners will be able to:

- Interpret the coefficient extraction notation `[xⁿ]F(x)`.
- Recognize and use geometric series, Newton's binomial, and familiar function series expansions.
- Extract coefficients using variable substitution, index shifting, differentiation, and integration.
- Use the Cauchy product to turn products of generating functions into coefficient convolutions.
- Decompose rational functions into partial fractions to read coefficients.
- Combine multiple expansions to compute the coefficient of a complex expression.
- Distinguish ordinary generating functions and exponential generating functions when reading coefficients.
- Check formal conditions or convergence conditions before using an expansion.

## 1. Coefficient extraction notation

Given a power series:

\[
F(x)=\sum_{n\ge0}a_nx^n
=a_0+a_1x+a_2x^2+\cdots.
\]

The notation:

\[
\boxed{[x^n]F(x)=a_n}
\]

is called **coefficient extraction**. It simply takes the coefficient standing in front of `xⁿ` in the expansion of `F(x)`.

Example:

\[
F(x)=4-3x+7x^2+0x^3+5x^4+\cdots
\]

then:

\[
[x^0]F(x)=4,\quad [x^1]F(x)=-3,
\]

\[
[x^2]F(x)=7,\quad [x^3]F(x)=0.
\]

If `F(x)` is the ordinary generating function of the sequence `(aₙ)`, i.e., `F(x)=Σaₙxⁿ`, then `[xⁿ]F(x)` is precisely `aₙ`.

## 2. Formal generating functions and analytic expansions

A generating function can be viewed as a **formal power series**. In that view, we manipulate coefficients by algebraic rules, without needing to assume the series converges at a specific numerical value of `x`.

For example:

\[
\frac{1}{1-x}=1+x+x^2+x^3+\cdots
\]

is a formal series identity because multiplying the right-hand side by `1−x` gives precisely the constant series `1`.

If the expressions are viewed as analytic functions, the domain of convergence must be considered. For the geometric series above, the expansion converges when:

\[
|x|<1.
\]

The two perspectives serve different purposes:

- In combinatorics, formal series are usually sufficient for extracting coefficients and representing sequences.
- In analysis, the domain of convergence must be taken into account when evaluating functions, derivatives, or integrals at a point.

One should not use convergence conditions to reject a valid formal coefficient extraction; conversely, one should not conclude a series converges at all `x` merely because a formal expansion has been written.

## 3. Geometric series and variants

Basic expansion:

\[
\boxed{\frac{1}{1-x}=\sum_{n\ge0}x^n.}
\]

Therefore:

\[
[x^n]\frac{1}{1-x}=1.
\]

Replacing `x` with `cx`:

\[
\frac{1}{1-cx}=\sum_{n\ge0}c^nx^n,
\]

so:

\[
\boxed{[x^n]\frac{1}{1-cx}=c^n.}
\]

Replacing `x` with `−x`:

\[
\frac{1}{1+x}=\sum_{n\ge0}(-1)^nx^n,
\]

so:

\[
[x^n]\frac{1}{1+x}=(-1)^n.
\]

### Example

Find `[x⁷] 1/(1−3x)`. From the geometric series with `c=3`:

\[
\frac{1}{1-3x}=\sum_{n\ge0}3^nx^n.
\]

Thus:

\[
\boxed{[x^7]\frac{1}{1-3x}=3^7=2187.}
\]

## 4. Powers of the geometric series

For an integer `r≥1`:

\[
\boxed{
\frac{1}{(1-x)^r}
=\sum_{n\ge0}\binom{n+r-1}{r-1}x^n.
}
\]

Therefore:

\[
\boxed{
[x^n](1-x)^{-r}
=\binom{n+r-1}{r-1}.
}
\]

This is the negative binomial expansion with a negative integer exponent. It can also be understood via the product of `r` geometric series:

\[
(1-x)^{-r}
=\underbrace{(1+x+x^2+\cdots)\cdots
(1+x+x^2+\cdots)}_{r\text{ factors}}.
\]

The coefficient of `xⁿ` counts the number of ways to write `n` as an ordered sum of `r` non-negative integers. By the stars-and-bars method, the number of ways is `C(n+r−1,r−1)`.

### Example: squared denominator

\[
\frac{1}{(1-x)^2}
=1+2x+3x^2+4x^3+\cdots
\]

Therefore:

\[
[x^n](1-x)^{-2}=n+1.
\]

With a cubed denominator:

\[
\frac{1}{(1-x)^3}
=\sum_{n\ge0}\binom{n+2}{2}x^n,
\]

so the coefficient of `xⁿ` is `(n+1)(n+2)/2`.

## 5. Newton's binomial theorem for non-negative integer exponents

For an integer `m≥0`:

\[
\boxed{(1+x)^m
=\sum_{k=0}^{m}\binom{m}{k}x^k.}
\]

Therefore:

\[
[x^k](1+x)^m=\binom{m}{k}
\]

if `0≤k≤m`; outside that range, the coefficient equals 0.

For the expression `(a+bx)^m`, we have:

\[
(a+bx)^m
=\sum_{k=0}^{m}\binom{m}{k}a^{m-k}b^kx^k,
\]

so:

\[
\boxed{[x^k](a+bx)^m
=\binom{m}{k}a^{m-k}b^k.}
\]

### Example

Find the coefficient of `x⁴` in `(2+3x)⁶`:

\[
\begin{aligned}
[x^4](2+3x)^6
&=\binom64 2^{6-4}3^4\\
&=15\cdot4\cdot81\\
&=4860.
\end{aligned}
\]

We only need to pick the exact `k=4` term in the expansion, without writing all seven terms.

## 6. Generalized binomial theorem and non-integer exponents

For a parameter `α`, define the generalized binomial coefficient:

\[
\binom{\alpha}{n}
=\frac{\alpha(\alpha-1)\cdots(\alpha-n+1)}{n!},
\]

where `C(α,0)=1`.

The generalized binomial expansion is:

\[
\boxed{
(1+x)^\alpha
=\sum_{n\ge0}\binom{\alpha}{n}x^n.
}
\]

When `α` is not a non-negative integer, the series usually has infinitely many terms. Viewed as an analytic series around `x=0`, this expansion converges for `|x|<1` (except in the case of a non-negative integer exponent, where the series terminates into a polynomial).

For a negative integer exponent `−r`, `r≥1`:

\[
\binom{-r}{n}=(-1)^n\binom{n+r-1}{r-1}.
\]

Therefore:

\[
(1+x)^{-r}
=\sum_{n\ge0}(-1)^n
\binom{n+r-1}{r-1}x^n.
\]

### Example

\[
\frac{1}{(1+x)^3}
=1-3x+6x^2-10x^3+15x^4-\cdots.
\]

Therefore:

\[
[x^4](1+x)^{-3}
=(-1)^4\binom{6}{2}=15.
\]

## 7. Exponential expansion

The Maclaurin expansion of the exponential function is:

\[
\boxed{e^x=\sum_{n\ge0}\frac{x^n}{n!}.}
\]

In general:

\[
e^{cx}=\sum_{n\ge0}\frac{c^n}{n!}x^n,
\]

so:

\[
\boxed{[x^n]e^{cx}=\frac{c^n}{n!}.}
\]

For `e^{x^2}`:

\[
e^{x^2}=\sum_{n\ge0}\frac{x^{2n}}{n!}.
\]

Coefficients of odd-degree powers equal 0, while:

\[
[x^{2n}]e^{x^2}=\frac1{n!}.
\]

Example:

\[
[x^6]e^{2x}=\frac{2^6}{6!}=\frac{4}{45}.
\]

Note that the exponential generating function of the sequence `(aₙ)` is usually written `Σ aₙxⁿ/n!`. Therefore the `[xⁿ]` coefficient of the exponential generating function is `aₙ/n!`, not directly `aₙ`.

## 8. Logarithmic expansions

Two familiar expansions around `x=0` are:

\[
\boxed{\log(1-x)
=-\sum_{n\ge1}\frac{x^n}{n}}
\]

and:

\[
\boxed{\log(1+x)
=\sum_{n\ge1}(-1)^{n+1}\frac{x^n}{n}.}
\]

Therefore, for `n≥1`:

\[
[x^n]\log(1-x)=-\frac1n,
\]

\[
[x^n]\log(1+x)=\frac{(-1)^{n+1}}n.
\]

There is no constant term because `log(1)=0`.

### Example

\[
[x^5]\log(1-x)=-\frac15.
\]

If the coefficient of `xⁿ` in `log(1−cx)` is needed, replace `x` with `cx`:

\[
\log(1-cx)
=-\sum_{n\ge1}\frac{c^n}{n}x^n,
\]

so the coefficient is `−cⁿ/n`.

## 9. Trigonometric expansions

Maclaurin expansions of sin and cos:

\[
\boxed{
\sin x=\sum_{n\ge0}(-1)^n
\frac{x^{2n+1}}{(2n+1)!}
}
\]

\[
\boxed{
\cos x=\sum_{n\ge0}(-1)^n
\frac{x^{2n}}{(2n)!}.
}
\]

Because `sin x` has only odd-degree powers, the coefficient of `x^{2n}` equals 0. Similarly, `cos x` has only even-degree powers.

Example:

\[
[x^7]\sin x=-\frac1{7!}=-\frac1{5040},
\]

\[
[x^6]\cos x=-\frac1{6!}=-\frac1{720}.
\]

For `sin(cx)` or `cos(cx)`, the corresponding coefficient is multiplied by `c` raised to the power of `x`.

## 10. Coefficient extraction by differentiation

If `F(x)` has the expansion:

\[
F(x)=\sum_{n\ge0}a_nx^n,
\]

then the `n`-th derivative at 0 gives:

\[
F^{(n)}(0)=n!a_n.
\]

Therefore:

\[
\boxed{[x^n]F(x)=\frac{F^{(n)}(0)}{n!}.}
\]

This is the formula for extracting coefficients from a Taylor expansion. It is useful when differentiating the original expression is easier than multiplying expansions.

### Example

Find `[x³] e^{2x}`. We have:

\[
F^{(3)}(x)=8e^{2x},
\]

so:

\[
[x^3]e^{2x}=\frac{F^{(3)}(0)}{3!}
=\frac8{6}=\frac43.
\]

Differentiation also gives an index-shifting rule. If:

\[
F'(x)=\sum_{n\ge0}(n+1)a_{n+1}x^n,
\]

then:

\[
\boxed{[x^n]F'(x)=(n+1)[x^{n+1}]F(x).}
\]

In general, for `k≥0`:

\[
[x^n]F^{(k)}(x)
=\frac{(n+k)!}{n!}[x^{n+k}]F(x).
\]

## 11. Coefficient extraction by integration

Formal integration of a power series is defined by integrating term by term:

\[
\int F(x)\,dx
=C+\sum_{n\ge0}\frac{a_n}{n+1}x^{n+1}.
\]

If we choose the constant of integration to be 0, we have:

\[
\boxed{[x^n]\int_0^x F(t)\,dt
=\frac{[x^{n-1}]F(x)}{n}\quad(n\ge1).}
\]

Example:

\[
\int_0^x\frac{1}{1-t}\,dt
=\sum_{n\ge0}\frac{x^{n+1}}{n+1}
=-\log(1-x).
\]

Therefore the coefficient of `xⁿ` in `−log(1−x)` is `1/n` for `n≥1`.

## 12. Variable substitution and index shifting

Given:

\[
F(x)=\sum_{n\ge0}a_nx^n.
\]

### Replacing `x` with `cx`

\[
F(cx)=\sum_{n\ge0}a_nc^nx^n,
\]

so:

\[
\boxed{[x^n]F(cx)=c^na_n.}
\]

### Multiplying by a power `x^m`

\[
x^mF(x)=\sum_{n\ge0}a_nx^{n+m}.
\]

Therefore:

\[
[x^n]x^mF(x)=
\begin{cases}
0,&n<m,\\
a_{n-m},&n\ge m.
\end{cases}
\]

### Dividing by `x^m`

If `a₀=a₁=...=aₘ₋₁=0`, then:

\[
\frac{F(x)}{x^m}
=\sum_{n\ge0}a_{n+m}x^n,
\]

so `[xⁿ]F(x)/xᵐ=aₙ₊ₘ`.

### Negating the variable

\[
F(-x)=\sum_{n\ge0}(-1)^na_nx^n,
\]

so:

\[
[x^n]F(-x)=(-1)^na_n.
\]

Variable substitutions and index shifts are fast ways to transform a familiar expansion into the expression to be computed.

## 13. Cauchy product and coefficient convolution

Given two series:

\[
F(x)=\sum_{n\ge0}a_nx^n,\qquad
G(x)=\sum_{n\ge0}b_nx^n.
\]

Their product has the expansion:

\[
F(x)G(x)=\sum_{n\ge0}c_nx^n,
\]

where:

\[
\boxed{c_n=\sum_{k=0}^{n}a_kb_{n-k}.}
\]

Therefore:

\[
\boxed{[x^n]F(x)G(x)
=\sum_{k=0}^{n}[x^k]F(x)\,[x^{n-k}]G(x).}
\]

This is the **Cauchy product**; the sequence `(cₙ)` is the convolution of the two coefficient sequences.

### Example

Find the coefficient of `x⁴` in:

\[
\frac{1}{1-x}\cdot\frac{1}{1-x}.
\]

Each factor has all coefficients equal to 1. Therefore:

\[
[x^4](1-x)^{-2}
=\sum_{k=0}^{4}1\cdot1=5.
\]

The result also matches the formula `C(4+2−1,2−1)=5` in the geometric series powers section.

## 14. Combining binomial and geometric series

A commonly encountered expression has the form:

\[
(1+x)^m(1-x)^{-r}.
\]

We expand each factor:

\[
(1+x)^m=\sum_{j=0}^{m}\binom mjx^j,
\]

\[
(1-x)^{-r}
=\sum_{k\ge0}\binom{k+r-1}{r-1}x^k.
\]

By the Cauchy product:

\[
\boxed{
[x^n](1+x)^m(1-x)^{-r}
=\sum_{j=0}^{\min(m,n)}
\binom mj\binom{n-j+r-1}{r-1}.
}
\]

### Concrete calculation example

Find `[x⁴](1+3x)^5(1−x)⁻²`.

We have:

\[
(1+3x)^5=\sum_{j=0}^{5}\binom5j3^jx^j,
\]

and:

\[
(1-x)^{-2}=\sum_{k\ge0}(k+1)x^k.
\]

Therefore:

\[
\begin{aligned}
[x^4]& (1+3x)^5(1-x)^{-2}\\
={}&\binom50 3^0\cdot5
+\binom51 3^1\cdot4\\
&+\binom52 3^2\cdot3
+\binom53 3^3\cdot2\\
&+\binom54 3^4\cdot1\\
= {}&5+60+270+540+405\\
= {}&1280.
\end{aligned}
\]

We only need to pair exponent pairs whose sum equals 4.

## 15. Partial fraction decomposition to extract coefficients

When a generating function is a rational function, we can decompose it into simpler parts with known expansions.

Example:

\[
F(x)=\frac{1}{(1-x)^2(1-2x)}.
\]

Decompose into partial fractions:

\[
\frac{1}{(1-x)^2(1-2x)}
=-\frac{1}{(1-x)^2}
-\frac{2}{1-x}
+\frac{4}{1-2x}.
\]

Using the expansions:

\[
\frac1{(1-x)^2}=\sum_{n\ge0}(n+1)x^n,
\]

\[
\frac1{1-x}=\sum_{n\ge0}x^n,
\]

\[
\frac4{1-2x}=4\sum_{n\ge0}2^nx^n,
\]

we obtain:

\[
\begin{aligned}
[x^n]F(x)
&=-(n+1)-2+4\cdot2^n\\
&=\boxed{2^{n+2}-n-3}.
\end{aligned}
\]

For `n=6`, the coefficient is:

\[
2^8-6-3=247.
\]

This method is especially effective when the denominator factors into linear factors or powers thereof.

## 16. Multinomial expansion

The multinomial theorem states:

\[
(x_1+x_2+\cdots+x_k)^n
=\sum_{a_1+\cdots+a_k=n}
\frac{n!}{a_1!a_2!\cdots a_k!}
x_1^{a_1}\cdots x_k^{a_k}.
\]

Therefore the coefficient of `x₁^{a₁}...xₖ^{aₖ}` is:

\[
\boxed{\frac{n!}{a_1!a_2!\cdots a_k!}}
\]

when `a₁+...+aₖ=n`; if the sum of exponents differs from `n`, the coefficient equals 0.

### Example

The coefficient of `x²y³z` in `(x+y+z)⁶` is:

\[
\frac{6!}{2!3!1!}=60.
\]

This is a way to extract coefficients directly from a multinomial expansion without writing all terms.

## 17. Ordinary generating functions and exponential generating functions

The two types of generating functions have different coefficient conventions.

**Ordinary generating function** of sequence `(aₙ)`:

\[
A(x)=\sum_{n\ge0}a_nx^n.
\]

Then:

\[
a_n=[x^n]A(x).
\]

**Exponential generating function** of sequence `(aₙ)`:

\[
\widehat A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}.
\]

Then:

\[
a_n=n![x^n]\widehat A(x).
\]

For example, `eˣ=Σxⁿ/n!` is the exponential generating function of the constant sequence `aₙ=1`. If read as an ordinary generating function, the coefficient sequence is instead `1/n!`. Therefore one must identify the type of generating function before interpreting coefficients.

## 18. Table of commonly used expansions

| Function | Expansion around `x=0` | Coefficients to remember |
|---|---|---|
| `1/(1−x)` | `Σₙ≥₀ xⁿ` | `[xⁿ]=1` |
| `1/(1−cx)` | `Σₙ≥₀ cⁿxⁿ` | `[xⁿ]=cⁿ` |
| `(1−x)⁻²` | `Σₙ≥₀(n+1)xⁿ` | `[xⁿ]=n+1` |
| `(1−x)⁻ʳ` | `Σₙ≥₀ C(n+r−1,r−1)xⁿ` | `C(n+r−1,r−1)` |
| `(1+x)^m` | `Σₖ₌₀ᵐ C(m,k)xᵏ` | `C(m,n)` in range `0≤n≤m` |
| `eˣ` | `Σₙ≥₀ xⁿ/n!` | `1/n!` |
| `log(1−x)` | `−Σₙ≥₁ xⁿ/n` | `−1/n` for `n≥1` |
| `log(1+x)` | `Σₙ≥₁(−1)ⁿ⁺¹xⁿ/n` | `(−1)ⁿ⁺¹/n` |
| `sin x` | `Σₙ≥₀(−1)ⁿx²ⁿ⁺¹/(2n+1)!` | odd degrees only |
| `cos x` | `Σₙ≥₀(−1)ⁿx²ⁿ/(2n)!` | even degrees only |

In the table, `C(a,b)` is the notation for the binomial coefficient `\binom ab`. The infinite series formulas are understood formally; when examining analytic convergence, the corresponding domain of convergence must be used.

## 19. Applications in combinatorial counting and recurrences

Ordinary generating functions turn a numerical sequence into an algebraic expression. When the expression is factored into familiar products or rational fractions, we can extract coefficients to recover the number of configurations.

### Counting distributions of identical objects

The generating function of one box that can contain a non-negative number of objects is:

\[
1+x+x^2+\cdots=\frac1{1-x}.
\]

With `r` distinct boxes, the generating function is:

\[
(1-x)^{-r}.
\]

The coefficient:

\[
[x^n](1-x)^{-r}
=\binom{n+r-1}{r-1}
\]

counts the number of ways to distribute `n` identical objects into `r` distinct boxes.

### Solving the Fibonacci recurrence with generating functions

With `F₀=0`, `F₁=1`, and `Fₙ=Fₙ₋₁+Fₙ₋₂`, the ordinary generating function:

\[
F(x)=\sum_{n\ge0}F_nx^n
\]

satisfies:

\[
F(x)=x+xF(x)+x^2F(x).
\]

Hence:

\[
F(x)=\frac{x}{1-x-x^2}.
\]

Extracting the coefficient `[xⁿ]F(x)` gives back the Fibonacci numbers. Factoring the denominator into linear factors over the real or complex numbers brings us to geometric expansions and a closed-form formula.

## 20. Common mistakes when extracting coefficients

| Mistake | Why is it wrong or incomplete? | How to fix |
|---|---|---|
| Misreading `[xⁿ]F(x)` as the value `F(n)` | Coefficient extraction notation, not substituting `x=n` | Write the expansion in powers and identify the coefficient |
| Forgetting factor `cⁿ` when replacing `x` with `cx` | Each `xⁿ` term is multiplied by `cⁿ` | Use `[xⁿ]F(cx)=cⁿ[xⁿ]F(x)` |
| Using the finite Newton binomial for arbitrary exponents | Non-integer or negative exponents usually give infinite series | Use generalized binomial coefficients and check convergence domain when needed |
| Forgetting alternating signs in `(1+x)⁻ʳ` or `log(1+x)` | Negating the variable introduces `(-1)ⁿ` | Write out the expansion clearly before extracting coefficients |
| Forgetting convolution bounds | Only exponent pairs summing to `n` contribute | Use `Σₖ₌₀ⁿ aₖbₙ₋ₖ` |
| Confusing ordinary generating functions with exponential generating functions | Exponential generating functions have coefficient `aₙ/n!` | Multiply the extracted coefficient by `n!` when recovering `aₙ` |
| Wrong partial fraction decomposition | Wrong coefficients for partial parts make all coefficients wrong | Combine over a common denominator to double-check the rational identity |
| Ignoring convergence conditions when evaluating function values | The expansion may not converge at the point under consideration | Distinguish formal manipulation from analytic evaluation |
| Not checking out-of-range coefficients | Some finite expansions have 0 coefficients beyond the maximum degree | Explicitly note the index range of binomial coefficients |

## 21. Workflow for extracting a coefficient

When needing to compute `[xⁿ]F(x)`, follow these steps:

1. **Identify the expression type:** polynomial, rational function, series product, or familiar analytic function.
2. **Recognize the standard form:** geometric series, binomial, exponential, logarithmic, or trigonometric.
3. **Reduce to standard variable:** use variable substitution `cx`, sign negation, or factor extraction.
4. **Choose a transformation:** use differentiation, integration, Cauchy product, or partial fraction decomposition if appropriate.
5. **Track indices:** check index shifts when multiplying/dividing by `xᵐ` or differentiating.
6. **Compute the coefficient:** apply the formula for the exact degree `n`.
7. **Check signs and ranges:** verify alternating signs, parameter conditions, and index bounds.
8. **Cross-check:** expand the first few terms or substitute a small value to check if the expression allows.
9. **Interpret:** if it is a generating function, relate the coefficient to the count or term of the original sequence.

Before concluding, ask yourself:

- Is the coefficient to be extracted for `xⁿ` or for another power?
- Has the expression been written in the right variable and standard form?
- Is there an extra multiplicative factor due to variable substitution or index shifting?
- Has the product of two series been handled with convolution using the right bounds?
- Is this an ordinary generating function or an exponential generating function?
- Are there parameter conditions or convergence conditions that need to be stated?

## 22. Key takeaways

- `[xⁿ]F(x)` is the coefficient of `xⁿ` in the expansion of `F(x)`.
- The geometric series gives `[xⁿ](1−cx)⁻¹=cⁿ`.
- For `r≥1`, `[xⁿ](1−x)⁻ʳ=C(n+r−1,r−1)`.
- Newton's binomial gives coefficient `C(m,n)` in `(1+x)^m`; the generalized binomial extends to non-integer exponents.
- Differentiation and integration help shift indices and change coefficients by definite formulas.
- The Cauchy product turns generating function multiplication into coefficient convolution.
- Partial fraction decomposition reduces rational functions to familiar expansions.
- Exponential generating functions have coefficients `aₙ/n!`, so one must multiply by `n!` to recover the sequence.
- One must track signs, indices, parameters, and domains of convergence when using expansions.
