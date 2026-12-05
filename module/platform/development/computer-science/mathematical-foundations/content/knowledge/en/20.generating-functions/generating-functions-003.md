# Index shifting and multiplying by powers

An ordinary generating function (*ordinary generating function*, OGF) encodes a numerical sequence into a power series. When multiplying a generating function by `x`, `x²`, or a power `x^r`, the coefficients are shifted in position: the initial coefficients move to higher degrees and the new positions are filled with 0. Conversely, to drop several initial coefficients and bring the remainder back to an index starting at 0, we subtract the initial part before dividing by `x^r`.

These transformations are especially useful when turning a recurrence equation into an algebraic equation for the generating function. They help handle initial conditions accurately, avoid off-by-one or off-by-two index errors, and turn sums starting from `n=r` into easy-to-manipulate expressions. In discrete mathematics, this is a foundational tool for solving recurrences and counting configurations.

## 1. Ordinary generating function of a sequence

For a sequence `a₀,a₁,a₂,...`, the ordinary generating function is defined as:

\[
\boxed{A(x)=\sum_{n=0}^{\infty}a_nx^n
=a_0+a_1x+a_2x^2+a_3x^3+\cdots.}
\]

The coefficient `aₙ` lies at degree `n` of `x`. Therefore, the sequence can be recovered from the generating function using coefficient extraction notation:

\[
\boxed{a_n=[x^n]A(x).}
\]

For example, for the sequence `1,2,3,4,...`:

\[
A(x)=1+2x+3x^2+4x^3+\cdots.
\]

In this lesson, we use indices starting from 0. If a sequence is given starting from `a₁`, one needs to re-index or state the convention clearly before applying the formulas.

### Generating functions as formal series

We can view `A(x)` as a formal power series: addition and multiplication are carried out coefficient-wise, without yet needing to assume the series converges at a specific numerical value of `x`. When viewing a generating function as an analytic function, the radius of convergence must also be considered. The index-shifting identities in this lesson hold both in the formal view and, in an appropriate domain of convergence, in the analytic view.

## 2. Multiplying a generating function by x

Multiplying `A(x)` by `x`:

\[
\begin{aligned}
xA(x)
&=x(a_0+a_1x+a_2x^2+a_3x^3+\cdots)\\
&=a_0x+a_1x^2+a_2x^3+a_3x^4+\cdots.
\end{aligned}
\]

The coefficient `a₀` moves from degree 0 to degree 1, `a₁` moves from degree 1 to degree 2, and so on. This can be rewritten:

\[
\boxed{xA(x)=\sum_{n=1}^{\infty}a_{n-1}x^n.}
\]

If we define a new sequence `b₀,b₁,...` with `b₀=0` and `bₙ=aₙ₋₁` for `n≥1`, then `xA(x)` is the generating function of the new sequence:

\[
0,a_0,a_1,a_2,a_3,\ldots
\]

Therefore, multiplying by `x` shifts the entire coefficient sequence one position to the right and prepends a 0.

**Example:**

\[
A(x)=1+2x+3x^2+4x^3+\cdots
\]

then:

\[
xA(x)=x+2x^2+3x^3+4x^4+\cdots.
\]

The coefficient at degree 0 is 0; the coefficient at degree 1 is 1; the coefficient at degree 2 is 2.

## 3. Multiplying by a power x^r

For an integer `r≥0`, multiplying the generating function by `x^r`:

\[
\begin{aligned}
x^rA(x)
&=x^r\sum_{n=0}^{\infty}a_nx^n\\
&=\sum_{n=0}^{\infty}a_nx^{n+r}\\
&=\sum_{m=r}^{\infty}a_{m-r}x^m.
\end{aligned}
\]

In the last step, we change the index `m=n+r`. Therefore:

\[
\boxed{[x^m](x^rA(x))=
\begin{cases}
0,&0\le m<r,\\
a_{m-r},&m\ge r.
\end{cases}}
\]

In other words, multiplying by `x^r` shifts the coefficient sequence `r` positions to the right and inserts `r` zeros at the beginning.

**Example:** if:

\[
A(x)=2+5x+7x^2+\cdots,
\]

then:

\[
x^3A(x)=2x^3+5x^4+7x^5+\cdots.
\]

The three coefficients at degrees 0, 1, 2 are all 0. The old coefficient `a₀=2` is at degree 3.

## 4. Coefficient formula when multiplying by x^r

Multiplication by `x^r` can be described concisely using the coefficient extraction operator:

\[
\boxed{[x^n](x^rA(x))=[x^{n-r}]A(x)}
\]

for `n≥r`. If `n<r`, the coefficient equals 0.

For example, to find the degree-8 coefficient of `x³A(x)`, we simply take the degree-5 coefficient of `A(x)`:

\[
[x^8](x^3A(x))=[x^5]A(x)=a_5.
\]

There is no need to expand the entire series. This rule is very useful when the generating function expression is long or only a specific coefficient is needed.

## 5. Dropping initial terms of a generating function

From the definition:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots,
\]

if we want to keep terms from degree `r` onward, we subtract the first `r` terms:

\[
\boxed{
\sum_{n=r}^{\infty}a_nx^n
=A(x)-\sum_{j=0}^{r-1}a_jx^j.
}
\]

For example, dropping the first two terms:

\[
A(x)-a_0-a_1x=a_2x^2+a_3x^3+a_4x^4+\cdots.
\]

This subtraction preserves the original degree of each coefficient: `a₂` remains attached to `x²`, `a₃` remains attached to `x³`.

This is an expression that commonly appears when a recurrence only holds from `n=r` onward. We need to remove the initial values outside the domain where the recurrence applies before changing indices.

## 6. Shifting the tail back to an index starting from 0

After subtracting the initial terms, we have:

\[
A(x)-\sum_{j=0}^{r-1}a_jx^j
=\sum_{n=r}^{\infty}a_nx^n.
\]

Setting `k=n-r`, or `n=k+r`, we get:

\[
\begin{aligned}
\sum_{n=r}^{\infty}a_nx^n
&=\sum_{k=0}^{\infty}a_{k+r}x^{k+r}\\
&=x^r\sum_{k=0}^{\infty}a_{k+r}x^k.
\end{aligned}
\]

Dividing both sides by `x^r` as a series with low degrees removed:

\[
\boxed{
\sum_{k=0}^{\infty}a_{k+r}x^k
=\frac{A(x)-a_0-a_1x-\cdots-a_{r-1}x^{r-1}}{x^r}.
}
\]

The left-hand side is the generating function of the sequence shifted left by `r` positions:

\[
a_r,a_{r+1},a_{r+2},\ldots.
\]

### Example of shifting left by two positions

Given:

\[
A(x)=1+2x+3x^2+4x^3+5x^4+\cdots.
\]

To create the generating function for the sequence `3,4,5,...`, we subtract the first two terms and then divide by `x²`:

\[
\begin{aligned}
B(x)&=\frac{A(x)-1-2x}{x^2}\\
&=3+4x+5x^2+6x^3+\cdots.
\end{aligned}
\]

Subtracting `1+2x` before dividing is mandatory so that negative-power terms `x^{-2}` or `x^{-1}` do not appear.

## 7. Index-shifting formulas to remember

With `A(x)=Σₙ₌₀∞ aₙxⁿ` and an integer `r≥1`:

| Expression | Indexed expansion | Meaning |
|---|---|---|
| `xA(x)` | `Σₙ₌₁∞ aₙ₋₁xⁿ` | Shift right 1 position, prepend 0 |
| `x^rA(x)` | `Σₙ₌ᵣ∞ aₙ₋ᵣxⁿ` | Shift right `r` positions, prepend `r` zeros |
| `A(x)-a₀` | `Σₙ₌₁∞ aₙxⁿ` | Drop degree-0 coefficient, keep degrees |
| `(A(x)-a₀)/x` | `Σₙ₌₀∞ aₙ₊₁xⁿ` | Shift tail left 1 position |
| `A(x)-Σⱼ₌₀ʳ⁻¹aⱼxʲ` | `Σₙ₌ᵣ∞ aₙxⁿ` | Drop first `r` terms |
| `[A(x)-Σⱼ₌₀ʳ⁻¹aⱼxʲ]/x^r` | `Σₙ₌₀∞ aₙ₊ᵣxⁿ` | Shift tail left `r` positions |

In particular:

\[
\boxed{\sum_{n=1}^{\infty}a_nx^n=A(x)-a_0,}
\]

\[
\boxed{\sum_{n=1}^{\infty}a_{n-1}x^n=xA(x),}
\]

\[
\boxed{\sum_{n=0}^{\infty}a_{n+1}x^n
=\frac{A(x)-a_0}{x}.}
\]

These formulas are the index changes that appear most frequently when converting recurrences to generating functions.

## 8. Why can't A(x) be divided by x arbitrarily?

If:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
\]

then formally dividing by `x` gives:

\[
\frac{A(x)}x=a_0x^{-1}+a_1+a_2x+\cdots.
\]

If `a₀≠0`, the expression contains the negative power `x^{-1}` and is no longer an ordinary power series with degrees starting from 0.

To shift left by one position, the term `a₀` must be removed first:

\[
\boxed{\frac{A(x)-a_0}{x}
=a_1+a_2x+a_3x^2+\cdots.}
\]

In general, to shift left by `r` positions, the entire initial polynomial must be subtracted:

\[
a_0+a_1x+\cdots+a_{r-1}x^{r-1}
\]

before dividing by `x^r`. This is the way to avoid initial-condition errors when solving recurrences.

## 9. Index shifting when setting up a generating function for a recurrence

Consider the recurrence:

\[
a_n=a_{n-1}+a_{n-2},\qquad n\ge2,
\]

with initial conditions `a₀=0`, `a₁=1`. Set:

\[
A(x)=\sum_{n=0}^{\infty}a_nx^n.
\]

We multiply the recurrence by `x^n` and sum from `n=2` to infinity:

\[
\sum_{n=2}^{\infty}a_nx^n
=\sum_{n=2}^{\infty}a_{n-1}x^n
+\sum_{n=2}^{\infty}a_{n-2}x^n.
\]

Handle each side.

**Left-hand side:** drop the first two terms of `A(x)`:

\[
\sum_{n=2}^{\infty}a_nx^n=A(x)-a_0-a_1x=A(x)-x.
\]

**First sum on the right:** set `k=n-1`, or use the multiply-by-`x` formula:

\[
\begin{aligned}
\sum_{n=2}^{\infty}a_{n-1}x^n
&=x\sum_{k=1}^{\infty}a_kx^k\\
&=x(A(x)-a_0)=xA(x).
\end{aligned}
\]

**Second sum on the right:** set `k=n-2`:

\[
\sum_{n=2}^{\infty}a_{n-2}x^n
=x^2\sum_{k=0}^{\infty}a_kx^k=x^2A(x).
\]

Substitute into the equation:

\[
A(x)-x=xA(x)+x^2A(x).
\]

Move terms containing `A(x)` to one side:

\[
A(x)(1-x-x^2)=x.
\]

Thus:

\[
\boxed{A(x)=\frac{x}{1-x-x^2}.}
\]

This is the generating function of the Fibonacci sequence under the convention `a₀=0`, `a₁=1`. The example shows that handling the first two terms and shifting indices accurately is the decisive step in setting up the algebraic equation.

## 10. Example of a recurrence with a non-homogeneous term

Consider:

\[
a_n=2a_{n-1}+1,\qquad n\ge1,\qquad a_0=0.
\]

Set `A(x)=Σₙ₌₀∞aₙxⁿ`. Multiply the recurrence by `x^n` and sum from `n=1`:

\[
\sum_{n=1}^{\infty}a_nx^n
=2\sum_{n=1}^{\infty}a_{n-1}x^n
+\sum_{n=1}^{\infty}x^n.
\]

Use the index-shifting formulas:

\[
A(x)-a_0=2xA(x)+\frac{x}{1-x}.
\]

Since `a₀=0`:

\[
A(x)=2xA(x)+\frac{x}{1-x}.
\]

Hence:

\[
\begin{aligned}
A(x)(1-2x)&=\frac{x}{1-x},\\
\boxed{A(x)}&=\boxed{\frac{x}{(1-x)(1-2x)}}.
\end{aligned}
\]

We can verify using partial fraction decomposition:

\[
\frac{x}{(1-x)(1-2x)}
=\frac1{1-2x}-\frac1{1-x}.
\]

Since:

\[
\frac1{1-2x}=\sum_{n=0}^{\infty}2^nx^n,
\qquad
\frac1{1-x}=\sum_{n=0}^{\infty}x^n,
\]

we get:

\[
A(x)=\sum_{n=0}^{\infty}(2^n-1)x^n.
\]

Therefore `aₙ=2ⁿ-1`, satisfying `a₀=0` and `aₙ=2aₙ₋₁+1`.

## 11. Index shifting with higher-order recurrences

Suppose a recurrence has the form:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ra_{n-r},
\qquad n\ge r.
\]

Multiply both sides by `x^n` and sum from `n=r` to infinity. The left-hand side is:

\[
\sum_{n=r}^{\infty}a_nx^n
=A(x)-\sum_{j=0}^{r-1}a_jx^j.
\]

For a right-hand side term with lag `i`:

\[
\begin{aligned}
\sum_{n=r}^{\infty}a_{n-i}x^n
&=x^i\sum_{k=r-i}^{\infty}a_kx^k\\
&=x^i\left(A(x)-\sum_{j=0}^{r-i-1}a_jx^j\right),
\end{aligned}
\]

with `1≤i≤r`. The initial terms must be kept accurately according to the lower bound `r-i`.

If the recurrence starts from `n=r`, this general formula gives:

\[
\boxed{
A(x)-\sum_{j=0}^{r-1}a_jx^j
=\sum_{i=1}^{r}c_ix^i
\left(A(x)-\sum_{j=0}^{r-i-1}a_jx^j\right).
}
\]

This is a unified way of writing it, though in concrete calculations it is advisable to expand each sum to avoid misreading bounds. In particular, for `i=r`, the sum of initial terms in parentheses is an empty sum equal to 0, so that part is `A(x)`.

## 12. Multiplying by x^r vs. substituting x with x^r

Two transformations look similar but have different effects.

### Multiplying by `x^r`

\[
x^rA(x)=\sum_{n=0}^{\infty}a_nx^{n+r}.
\]

Each coefficient is moved to a degree higher by `r`; all degrees from 0 to `r-1` have coefficient 0.

### Substituting variable `x` with `x^r`

\[
A(x^r)=\sum_{n=0}^{\infty}a_nx^{rn}.
\]

The coefficient `aₙ` is moved from degree `n` to degree `rn`. Only degrees that are multiples of `r` can have nonzero coefficients.

For example, with:

\[
A(x)=1+2x+3x^2+4x^3+\cdots,
\]

we have:

\[
x^2A(x)=x^2+2x^3+3x^4+4x^5+\cdots,
\]

but:

\[
A(x^2)=1+2x^2+3x^4+4x^6+\cdots.
\]

The first operation shifts the entire sequence two positions to the right; the second inserts zero coefficients between consecutive positions.

## 13. Index shifting in finite sequences

The rules above also apply to polynomials, i.e., generating functions of finite sequences. For example, the sequence `2,0,5` has the polynomial:

\[
A(x)=2+5x^2.
\]

Multiplying by `x³`:

\[
x^3A(x)=2x^3+5x^5,
\]

corresponding to the coefficient sequence:

\[
0,0,0,2,0,5.
\]

This is useful when representing delayed states, late start times, or a sequence of events that only appears from step `r` onward.

## 14. Combinatorial meaning of multiplying by a power

If `aₙ` counts the number of configurations of size or weight `n`, then `x^rA(x)` represents a new family of configurations where each old configuration has a part of fixed weight `r` attached to it. Total weight increases from `n` to `n+r`, so the coefficient moves from degree `n` to degree `n+r`.

For example, if `A(x)` counts binary strings by length and we require prepending a fixed 3-bit prefix, each old string of length `n` creates a new string of length `n+3`. The new generating function is:

\[
x^3A(x).
\]

If the prefix has multiple choices, one must also multiply by a coefficient counting the prefixes; if the added part has various lengths, one must multiply by the generating function of the added part instead of just a monomial.

## 15. Common mistakes

**Multiplying by `x^r` but shifting coefficients to the left.** Multiplying by a power increases the exponent, so coefficients move `r` positions to the right and `r` leading zeros appear.

**Dividing `A(x)` by `x` without subtracting the first coefficient.** If `a₀≠0`, division creates the term `a₀x⁻¹`. To shift the tail left, `(A(x)-a₀)/x` must be used.

**Forgetting to subtract enough initial terms.** Shifting left by `r` positions requires subtracting `a₀+a₁x+...+aᵣ₋₁xᵣ⁻¹`, not just `a₀`.

**Mistaking the starting bound of the recurrence.** If the recurrence only holds from `n=r`, one must sum from `n=r`; initial values `a₀,...,aᵣ₋₁` must not be replaced by the recurrence formula.

**Changing indices while forgetting to change bounds.** When setting `k=n-r`, the bound `n=r` becomes `k=0`. Both the expression and the summation bound must be changed.

**Confusing `x^rA(x)` with `A(x^r)`.** Multiplying by `x^r` shifts all coefficients by `r` degrees; substituting the variable with `x^r` places coefficients at degrees that are multiples of `r`.

**Using index-shifting formulas with a different indexing convention.** If the generating function starts from `a₁` instead of `a₀`, initial terms and summation bounds must be adjusted.

**Forgetting convergence conditions when replacing `x` with a specific number.** Formal transformations remain valid at the coefficient level; if evaluating the series at a numerical value, it must lie within the appropriate domain of convergence.

## 16. Index-shifting workflow when solving recurrences

1. **Write the generating function clearly:** choose `A(x)=Σₙ₌₀∞aₙxⁿ` and record initial conditions.
2. **Record the exact domain of the recurrence:** determine which `n=r` the recurrence starts at.
3. **Multiply by `x^n`:** convert each term of the recurrence into a power sum.
4. **Handle the left-hand side:** subtract initial terms `a₀,...,aᵣ₋₁` to express the sum from `n=r` in terms of `A(x)`.
5. **Handle each delayed term:** for `aₙ₋ᵢ`, set `k=n-i`, factor out `x^i`, and check the new bound.
6. **Keep initial conditions:** do not discard necessary terms in the tail of each sum.
7. **Solve the equation for `A(x)`:** move terms containing `A(x)` to the same side.
8. **Verify:** expand the first few coefficients and check against the initial conditions and original recurrence.

An auxiliary table recording `n`, `k=n-i`, the new lower bound, and the factor `x^i` for each sum often helps avoid errors in higher-order recurrences.

## 17. Self-check

1. If `A(x)=1+2x+3x²+...`, write `xA(x)`.
2. For the same `A(x)`, write `x³A(x)` and state the first three coefficients.
3. If `A(x)=a₀+a₁x+a₂x²+...`, what expression is the generating function of the sequence `a₁,a₂,a₃,...`?
4. Write the generating function of the sequence `a₂,a₃,a₄,...` in terms of `A(x)`.
5. Why can't `A(x)/x` be used to shift left if `a₀≠0`?
6. Distinguish `x²A(x)` and `A(x²)`.
7. Given `aₙ=aₙ₋₁+1` for `n≥1`, `a₀=0`. Set up the generating function equation.
8. For the Fibonacci recurrence `aₙ=aₙ₋₁+aₙ₋₂` from `n=2`, why is the left-hand side `A(x)-a₀-a₁x`?
9. Find the generating function of the sequence `aₙ=2aₙ₋₁+1`, `a₀=0`, `n≥1`.
10. If we need the degree-9 coefficient of `x⁴A(x)`, which degree coefficient of `A(x)` do we need to take?

**Answer hints:**

1. `x+2x²+3x³+...`.
2. `x³+2x⁴+3x⁵+...`; the three coefficients at degrees 0, 1, 2 are all 0.
3. `(A(x)-a₀)/x`.
4. `(A(x)-a₀-a₁x)/x²`.
5. Because the term `a₀x⁻¹` appears, so it is no longer a power series starting from degree 0.
6. `x²A(x)` shifts all coefficients two positions to the right; `A(x²)` moves the degree-`n` coefficient to degree `2n`.
7. `A(x)=xA(x)+x/(1-x)`, so `A(x)=x/(1-x)^2`.
8. Because the recurrence only holds from `n=2`; summing from `n=2` drops the first two terms of the generating function.
9. `A(x)=x/[(1-x)(1-2x)]`.
10. Degree `9-4=5` of `A(x)`.

## Conclusion

For a generating function `A(x)=Σₙ₌₀∞aₙxⁿ`, multiplying by `x^r` shifts coefficients `r` positions to the right and prepends `r` zeros: `x^rA(x)=Σₙ₌ᵣ∞aₙ₋ᵣxⁿ`. To shift the tail `aᵣ,aᵣ₊₁,...` back to an index starting at 0, one must subtract the first `r` terms and then divide by `x^r`. These formulas allow accurate re-indexing in recurrence sums, preserving initial conditions, and setting up algebraic equations for the generating function. One must distinguish multiplying by `x^r` from substituting the variable with `x^r`, and always check summation bounds after each index change.
