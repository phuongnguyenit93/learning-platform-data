# Formal power series and coefficient extraction

A sequence of numbers can be rewritten as an algebraic expression by attaching the n-th element of the sequence to the coefficient of `xⁿ`. For instance, the sequence `1, 1, 1, 1, ...` is encoded by `1+x+x²+x³+...`, while the Fibonacci sequence starting `0,1,1,2,3,5,...` is encoded by `x+x²+2x³+3x⁴+5x⁵+...`. Such an expression is called a **formal power series**.

From the series, we can read back each element by taking the coefficient in front of a specific power. Series addition adds coefficients of the same degree; series multiplication produces the convolution of coefficients. These operations help turn sequence problems into algebraic problems, especially useful when solving recurrence relations and counting configurations in computer science.

This lesson belongs to the **Generating Functions** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The focus is on the definition of formal power series, how to compare and manipulate coefficients, how to extract coefficients using the `[xⁿ]` notation, and the necessary conditions when multiplying, dividing, differentiating, or composing series.

After this lesson, you will be able to:

- Write a sequence as a formal power series.
- Distinguish formal series from power series tested for convergence in analysis.
- Extract the coefficient of a degree using the `[xⁿ]F(x)` notation.
- Add and multiply series using coefficient formulas.
- Explain how series multiplication produces the convolution of two sequences.
- Determine when a series has a multiplicative inverse and when two series can be composed.
- Use formal series to represent cumulative sequences and set up the generating function for a simple recurrence relation.

## 1. From sequences to power series

Given a coefficient sequence:

\[
a_0,a_1,a_2,a_3,\ldots
\]

We attach the coefficient `aₙ` to the power `xⁿ` and write:

\[
\boxed{A(x)=a_0+a_1x+a_2x^2+a_3x^3+\cdots
=\sum_{n=0}^{\infty}a_nx^n.}
\]

The expression A(x) is called a formal power series. The variable x here is a formal symbol. We do not assign a numerical value to x and do not require the series to converge.

Examples:

| Coefficient sequence | Formal series |
|---|---|
| `1,1,1,1,...` | `1+x+x²+x³+...` |
| `0,1,2,3,...` | `x+2x²+3x³+...` |
| `1,0,1,0,1,0,...` | `1+x²+x⁴+x⁶+...` |
| `1,2,4,8,16,...` | `1+2x+4x²+8x³+...` |

Each series corresponds to exactly one coefficient sequence. Conversely, every coefficient sequence over a chosen set of coefficients determines a formal series.

### Coefficient field

Typically, we choose coefficients `aₙ` belonging to a field such as the real numbers `ℝ`, the rational numbers `ℚ`, or the complex numbers `ℂ`. More generally, one can work over a commutative ring with identity R. The set of formal series is then denoted:

\[
R[[x]].
\]

This notation is read as “R formal power series in x”. In most introductory examples, the coefficients are integers, rationals, or reals.

## 2. Formal series vs. analytic power series

In analysis, a power series:

\[
\sum_{n=0}^{\infty}a_nx^n
\]

is viewed as an expression that has a value when x is substituted with an appropriate number and the series converges. In that case, we care about the radius of convergence, the domain of convergence, and theorems about limits.

In formal algebra, a series is viewed as an infinite sequence of coefficients with operations defined directly on the coefficients. We do not ask whether the infinite sum converges at a value of x.

For example, the formal series:

\[
1+x+x^2+x^3+\cdots
\]

is compactly denoted as:

\[
\frac{1}{1-x}.
\]

This is an algebraic notation because it is the formal inverse of `1−x`; we can verify it by coefficient multiplication. There is no need to assume `|x|<1` in the formal context. If viewed as a real or complex number series, the convergence condition is a separate issue.

| Perspective | Formal power series | Analytic power series |
|---|---|---|
| Object | Coefficient sequence | Function represented by a series |
| Variable x | Formal symbol | Value in a number domain |
| Convergence condition | Not required | Convergence must be checked |
| Equality | Two series are equal when all coefficients are equal | Two expressions have the same value on the domain under consideration |
| Common goals | Algebra, combinatorics, recurrence relations | Function evaluation, approximation, and analysis |

A series can be both studied formally and convergent in some domain. The two perspectives can support each other, but formal manipulations do not need to rely on convergence.

## 3. Equality of two series and coefficient extraction

Two formal series:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n
\]

are considered equal if and only if all corresponding coefficients are equal:

\[
\boxed{A(x)=B(x)\iff a_n=b_n\text{ for all }n\ge0.}
\]

This is the fundamental principle for reading and comparing series. There is no need to substitute numbers for x or compute an infinite sum.

### Coefficient extraction notation

The notation:

\[
\boxed{[x^n]A(x)=a_n}
\]

is called extracting the coefficient of `xⁿ` in A(x).

For example, with:

\[
A(x)=4-3x+7x^2+0x^3+5x^4+\cdots,
\]

we have:

\[
[x^0]A(x)=4,\quad [x]A(x)=-3,
\]

\[
[x^2]A(x)=7,\quad [x^3]A(x)=0,\quad [x^4]A(x)=5.
\]

If no exponent is written, `[x]A(x)` means the coefficient of x, i.e., the degree-1 coefficient. We need to distinguish `[xⁿ]A(x)` from `A(x)`: one side is a coefficient, the other is the entire series.

### Reading coefficients from an expression

Given:

\[
F(x)=2+5x+3x^2+8x^3.
\]

The degree-2 coefficient is:

\[
[x^2]F(x)=3.
\]

The degree-5 coefficient equals 0 because there is no `x⁵` term:

\[
[x^5]F(x)=0.
\]

We usually adopt the convention that any unwritten coefficients are 0 for finite polynomials. For infinite series, the coefficient of each degree is still determined individually.

## 4. Addition and scalar multiplication

Given:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n.
\]

Addition is defined coefficient-by-coefficient:

\[
\boxed{A(x)+B(x)=\sum_{n\ge0}(a_n+b_n)x^n.}
\]

Multiplying a series by a constant c:

\[
\boxed{cA(x)=\sum_{n\ge0}(ca_n)x^n.}
\]

Example:

\[
A(x)=1+2x+3x^2+\cdots,
\]

\[
B(x)=4-x+5x^2+\cdots.
\]

Then:

\[
A(x)+B(x)=5+x+8x^2+\cdots.
\]

At each degree, we only add two coefficients of the same degree. No `x²` term is added to an x term.

## 5. Series multiplication and coefficient convolution

The product of two series is defined so that the coefficient of `xⁿ` is the sum of products whose exponents sum to n:

\[
\boxed{
A(x)B(x)=\sum_{n\ge0}c_nx^n,
\qquad c_n=\sum_{k=0}^{n}a_kb_{n-k}.
}
\]

The formula:

\[
c_n=a_0b_n+a_1b_{n-1}+\cdots+a_nb_0
\]

is called the **convolution** of the two coefficient sequences.

For each fixed n, the sum has only `n+1` terms. Therefore, the coefficient `cₙ` is always computed with finitely many additions and multiplications, even though A and B have infinitely many coefficients.

### Product calculation example

Given:

\[
A(x)=1+2x+3x^2,\qquad
B(x)=1-x+x^2.
\]

The product coefficients are calculated:

\[
c_0=1\cdot1=1,
\]

\[
c_1=1\cdot(-1)+2\cdot1=1,
\]

\[
c_2=1\cdot1+2\cdot(-1)+3\cdot1=2,
\]

\[
c_3=2\cdot1+3\cdot(-1)=-1,
\]

\[
c_4=3\cdot1=3.
\]

Therefore:

\[
\boxed{A(x)B(x)=1+x+2x^2-x^3+3x^4.}
\]

### Visualizing convolution

To form the degree-n coefficient, we pair every pair of coefficients whose indices sum to n:

| Target coefficient | Contributing products |
|---|---|
| `c₀` | `a₀b₀` |
| `c₁` | `a₀b₁ + a₁b₀` |
| `c₂` | `a₀b₂ + a₁b₁ + a₂b₀` |
| `c₃` | `a₀b₃ + a₁b₂ + a₂b₁ + a₃b₀` |

This rule is the foundation of the Cauchy product for formal series and also arises when combining two independent configurations: the total size of the combined configuration equals the sum of the sizes of the two components.

## 6. Basic algebraic properties

With coefficients in a commutative ring with identity, formal series form a ring `R[[x]]` under the addition and multiplication just defined.

Familiar properties are inherited:

- Addition is commutative: `A+B=B+A`.
- Addition is associative: `(A+B)+C=A+(B+C)`.
- The 0 series is the additive identity.
- The 1 series is the multiplicative identity.
- Multiplication is associative and commutative when the coefficient ring is commutative.
- Multiplication distributes over addition.

The zero element and identity element are:

\[
0=0+0x+0x^2+\cdots,
\]

\[
1=1+0x+0x^2+\cdots.
\]

These properties can be verified by examining the coefficients of each degree and using the corresponding properties in the ring R.

## 7. Geometric series and formal inverses

An important example is the geometric series:

\[
G(x)=1+x+x^2+x^3+\cdots.
\]

Multiplying by `1−x`:

\[
\begin{aligned}
(1-x)G(x)
&=(1+x+x^2+x^3+\cdots)\\
&\quad-(x+x^2+x^3+x^4+\cdots)\\
&=1.
\end{aligned}
\]

All positive-degree coefficients cancel, leaving the degree-0 coefficient equal to 1. Therefore:

\[
\boxed{1+x+x^2+\cdots=\frac1{1-x}}
\]

in the sense of an inverse in the ring of formal series.

Similarly:

\[
\boxed{\frac1{1+x}=1-x+x^2-x^3+\cdots.}
\]

We verify this by multiplying `(1+x)` with the series on the right; coefficients from degree 1 onward cancel.

### When does a series have a multiplicative inverse?

Suppose:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots.
\]

To find B(x) such that `A(x)B(x)=1`, write:

\[
B(x)=b_0+b_1x+b_2x^2+\cdots.
\]

Comparing coefficients:

\[
a_0b_0=1,
\]

and for `n≥1`:

\[
\sum_{k=0}^{n}a_kb_{n-k}=0.
\]

If `a₀` is invertible in the coefficient ring (in particular, if the coefficients belong to a field and `a₀≠0`), we determine:

\[
\boxed{b_0=a_0^{-1},}
\]

\[
\boxed{
b_n=-a_0^{-1}\sum_{k=1}^{n}a_kb_{n-k}
\quad(n\ge1).
}
\]

Because degree n depends only on the already known coefficients `b₀,...,bₙ₋₁`, the formula determines all coefficients of the inverse sequentially. The condition that the constant term be invertible is also necessary: from `a₀b₀=1`, a₀ must have an inverse.

For example, find the inverse of `A(x)=2+3x+x²` over rational coefficients. We have:

\[
b_0=\frac12.
\]

At degree 1:

\[
2b_1+3b_0=0
\Rightarrow b_1=-\frac34.
\]

At degree 2:

\[
2b_2+3b_1+b_0=0
\Rightarrow b_2=\frac78.
\]

Thus the first three coefficients of the inverse are:

\[
A(x)^{-1}=\frac12-\frac34x+\frac78x^2+\cdots.
\]

## 8. Shifting series and re-indexing

Multiplying a series by x shifts the coefficients up by one degree:

\[
xA(x)=a_0x+a_1x^2+a_2x^3+\cdots.
\]

Therefore:

\[
[x^0](xA(x))=0,
\]

and for `n≥1`:

\[
\boxed{[x^n](xA(x))=a_{n-1}.}
\]

In general, for a positive integer r:

\[
[x^n](x^rA(x))=
\begin{cases}
0,&n<r,\\
a_{n-r},&n\ge r.
\end{cases}
\]

Conversely, dropping the first coefficient and shifting indices is often represented by dividing by x when the series has constant term 0. If `A(x)=a₁x+a₂x²+...`, then:

\[
\frac{A(x)}x=a_1+a_2x+a_3x^2+\cdots.
\]

Division by x here is only an index shift, not the multiplicative inverse of x in `R[[x]]`; x has no inverse in the ring of formal power series.

## 9. Series of cumulative sequences

Given a sequence `a₀,a₁,...` and define the prefix-sum sequence:

\[
b_n=\sum_{k=0}^{n}a_k.
\]

Set:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n.
\]

We have:

\[
\begin{aligned}
B(x)&=\sum_{n\ge0}\left(\sum_{k=0}^{n}a_k\right)x^n\\
&=\left(\sum_{k\ge0}a_kx^k\right)
  \left(1+x+x^2+\cdots\right).
\end{aligned}
\]

Since the degree-n coefficient of the product is `a₀+a₁+...+aₙ`, we have:

\[
\boxed{B(x)=\frac{A(x)}{1-x}.}
\]

This is a direct application of convolution and the geometric series. It tells us that taking cumulative sums of a sequence corresponds to multiplying its generating function by `1/(1−x)`.

For example, if `aₙ=1` for all n then:

\[
A(x)=\frac1{1-x}.
\]

The prefix-sum sequence is `bₙ=n+1`, so:

\[
B(x)=\frac1{(1-x)^2}
=1+2x+3x^2+4x^3+\cdots.
\]

## 10. Formal derivative

The formal derivative is defined directly on coefficients:

\[
\boxed{
A'(x)=\sum_{n\ge1}na_nx^{n-1}.
}
\]

There is no need to consider limits or convergence. For example:

\[
A(x)=3+2x+5x^2+4x^3+\cdots
\]

gives:

\[
A'(x)=2+10x+12x^2+\cdots.
\]

The formal derivative obeys the linearity rule and the product rule:

\[
(A+B)'=A'+B',
\]

\[
(AB)'=A'B+AB'.
\]

These identities are proved by comparing coefficients and using convolution. If formal integration is needed by dividing coefficients by `n+1`, we need the numbers `1,2,3,...` to be invertible in the coefficient ring; this always holds over `ℚ`, `ℝ`, or `ℂ`, but does not hold in every coefficient field of positive characteristic.

## 11. Composition of formal series

Given:

\[
F(x)=\sum_{n\ge0}a_nx^n,
\qquad G(x)=\sum_{n\ge0}g_nx^n.
\]

We want to substitute x in F with G(x), forming `F(G(x))`. For formal series, the standard condition for composition to be well-defined is:

\[
\boxed{G(0)=g_0=0.}
\]

Then:

\[
F(G(x))=\sum_{n\ge0}a_nG(x)^n.
\]

Since G has no constant term, the power `G(x)^n` only has degrees n and above. Therefore, to compute the coefficient of `x^m`, we only need to consider terms with n not exceeding m; the total contribution to each coefficient is finite.

If `G(0)≠0`, composition is not defined in general in the ring of formal series: even the constant term can receive contributions from infinitely many terms of F. Therefore, one must not substitute one series into another while ignoring the constant-term condition.

For example, with `F(x)=1+x+x²+...` and `G(x)=x+x²`, we have `G(0)=0`, so composition is formally well-defined. We have:

\[
F(G(x))=1+G(x)+G(x)^2+G(x)^3+\cdots.
\]

To extract the degree-2 coefficient, we only need to consider `1`, G, and `G²`, because powers of degree 3 and higher cannot contribute to `x²`.

## 12. Generating function example for the Fibonacci sequence

The Fibonacci sequence is defined by:

\[
F_0=0,\quad F_1=1,\quad
F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

The first terms are:

\[
0,1,1,2,3,5,8,13,\ldots
\]

Define the formal series:

\[
F(x)=\sum_{n\ge0}F_nx^n.
\]

Multiply the recurrence relation by `xⁿ` and sum from n=2 onward:

\[
\sum_{n\ge2}F_nx^n
=\sum_{n\ge2}F_{n-1}x^n
+\sum_{n\ge2}F_{n-2}x^n.
\]

We have:

\[
\sum_{n\ge2}F_nx^n=F(x)-x,
\]

\[
\sum_{n\ge2}F_{n-1}x^n=xF(x),
\]

\[
\sum_{n\ge2}F_{n-2}x^n=x^2F(x).
\]

Hence:

\[
F(x)-x=xF(x)+x^2F(x).
\]

Rearranging:

\[
(1-x-x^2)F(x)=x.
\]

Since the constant term of `1−x−x²` is 1, this series has a formal inverse. Therefore:

\[
\boxed{F(x)=\frac{x}{1-x-x^2}.}
\]

This equality is a formal representation of the Fibonacci sequence. It does not mean we have had to examine the domain of convergence; if one wants to study the corresponding real or complex function, that is a separate analytic step.

## 13. Reading coefficients and manipulating generating functions: practical workflow

When given a formal series or a sequence to represent, follow these steps:

1. **Identify the coefficient sequence:** clearly note whether the index starts at 0 or 1 and the initial values.
2. **Write the series:** set `A(x)=Σ aₙxⁿ`, without omitting the constant term.
3. **Read the coefficient:** use `[xⁿ]A(x)` to point to the exact element to extract.
4. **When adding:** add coefficients of the same degree.
5. **When multiplying:** use `cₙ=Σₖ₌₀ⁿ aₖbₙ₋ₖ`, checking pairs of indices that sum to n.
6. **When taking the inverse:** check that the constant term is invertible before solving the coefficient recurrence.
7. **When composing:** check that the inner series has constant term 0.
8. **When using for a recurrence relation:** multiply each term by the appropriate power of x, sum over the index range, and handle initial values separately.
9. **Verify:** expand the first few coefficients to confirm the series formula matches the original sequence.

| Goal | Tool |
|---|---|
| Extract the n-th element of a sequence | `[xⁿ]A(x)` |
| Add two sequences position-by-position | `A(x)+B(x)` |
| Combine two sequences by index sum | Product `A(x)B(x)` and convolution |
| Shift a sequence by one position | Multiply by x |
| Form the prefix-sum sequence | Multiply by `1/(1−x)` |
| Find the inverse | Invertible constant term condition and coefficient recurrence formula |
| Formal variable substitution | Composition with an inner series having constant term 0 |

## 14. Common mistakes

- **Treating formal series as already convergent numerical sums:** in formal algebra, x is a symbol and no convergence condition is needed.
- **Confusing `[xⁿ]A(x)` with A(x):** bracket notation extracts one coefficient; it does not return the whole series.
- **Misreading indices:** the coefficient of `x⁰` is `a₀`; the coefficient of x is `a₁`.
- **Multiplying coefficients of the same index:** the degree-n coefficient of a product is the sum `aₖbₙ₋ₖ`, not just `aₙbₙ`.
- **Assuming the product of two series needs infinitely many additions for one coefficient:** each product coefficient has only finitely many `n+1` contributions.
- **Dividing by a series with constant term 0:** a series has a multiplicative inverse in R[[x]] only when the constant term is an invertible element.
- **Assuming x has an inverse in R[[x]]:** dividing by x in some transformations is an index shift on a series with constant term 0, not multiplication by an inverse of x in the ring.
- **Composing when the inner series has a nonzero constant term:** composition may be formally undefined because a coefficient receives infinitely many contributions.
- **Ignoring coefficient conditions when integrating:** dividing by positive integers may not be valid in every coefficient ring.
- **Forgetting initial values when transforming a recurrence:** initial terms excluded from the sum must be included in the generating function equation.
- **Using a rational expression while forgetting its formal meaning:** a fraction represents a series inverse when the denominator has an invertible constant term.

## 15. Self-check exercises

**Exercise 1 – Writing series.** Write the formal series for the sequences: (a) `2,2,2,2,...`; (b) `0,1,0,1,...`; (c) `1,3,9,27,...`.

**Exercise 2 – Reading coefficients.** Given `A(x)=5−2x+4x³+7x⁵`. Compute `[x⁰]A(x)`, `[x]A(x)`, `[x²]A(x)`, and `[x⁵]A(x)`.

**Exercise 3 – Addition.** Given `A(x)=1+2x+3x²+...` and `B(x)=2−x+4x²+...`. Write the first three coefficients of `A(x)+B(x)`.

**Exercise 4 – Multiplication.** Given `A(x)=1+x+x²` and `B(x)=1−x+2x²`. Use convolution to compute the coefficients from degree 0 to degree 4 of the product.

**Exercise 5 – Geometric series.** Prove by coefficient multiplication that `(1−x)(1+x+x²+...)=1` in the ring of formal series.

**Exercise 6 – Inverse.** Find the first three coefficients of the formal inverse of `A(x)=1−2x`, then check by multiplying back.

**Exercise 7 – Cumulative sequence.** If `A(x)=1+2x+3x²+...`, write the generating function expression for the prefix-sum sequence and compute the first three coefficients.

**Exercise 8 – Composition.** With `F(x)=1+x+x²+...` and `G(x)=x+x²`, explain why `F(G(x))` is formally well-defined. Find the coefficients of degree 0, 1, and 2.

**Exercise 9 – Fibonacci.** Use the Fibonacci recurrence relation to derive `F(x)=x/(1−x−x²)`. Explicitly state the initial terms that need to be separated when summing from n=2.

**Comprehensive exercise:** A sequence `aₙ` is defined by `a₀=1` and `aₙ=2aₙ₋₁+1` for `n≥1`. Set `A(x)=Σₙ≥0 aₙxⁿ`. Multiply the recurrence relation by `xⁿ`, sum over n, separate the first term, find the formal expression for A(x), and expand the first few coefficients to verify they match the original sequence.

Formal power series encode a sequence by placing the coefficient `aₙ` in front of `xⁿ`; the `[xⁿ]` notation reads back that exact element. Series multiplication produces convolution, while inverses and composition require specific conditions on the constant term. When using generating functions to solve sequence problems, keep indices and initial values clear so every coefficient is determined accurately.
