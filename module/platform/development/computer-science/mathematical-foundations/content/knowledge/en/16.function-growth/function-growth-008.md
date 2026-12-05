# Asymptotic manipulation rules and hidden constants

When analyzing the growth rate of a function, we typically ignore fixed coefficients and smaller parts when the input is sufficiently large. For example, `3n²+7n+4` has the same growth order as `n²`; `log₂ n` and `ln n` also have the same growth order. However, not every modification is harmless: replacing `n` with `2n` in a polynomial function only changes a coefficient, whereas in the exponential function `2ⁿ`, replacing `n` with `2n` produces `4ⁿ`, a different growth rate.

To manipulate bounds correctly, we need to understand the roles of the two constants in asymptotic notation: the multiplicative constant `c` and the threshold `n₀`. They allow ignoring a finite initial segment of a function and comparing growth rates from a sufficiently large point onward. This lesson belongs to the **Growth of Functions** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, where asymptotic bounds are used to describe the growth of operation counts and algorithm resources.

After this lesson, you can:

- Explain the meaning of multiplicative constants and thresholds in O, Ω, and Θ.
- Choose or adjust bounding constants without changing the asymptotic conclusion.
- Use inequalities to prove a function is bounded above, bounded below, or sandwiched between two functions.
- Recognize valid transformations such as dropping fixed coefficients, changing logarithm bases, and shifting inputs by a fixed amount.
- Distinguish scaling the input by a fixed factor for polynomials, logarithms, and exponentials.
- Avoid errors such as omitting the threshold, letting constants depend on n, or dropping a term that is not of lower order.

## 1. Review of asymptotic bound definitions

In this lesson, the functions considered are non-negative from some threshold onward. For two functions `f(n)` and `g(n)`, we assume `g(n)>0` when n is sufficiently large.

### Big-O upper bound

We say:

\[
f(n)=O(g(n))
\]

if there exist constants `c>0` and integer `n₀` such that:

\[
\boxed{0\le f(n)\le c\,g(n)\quad\text{for all }n\ge n_0.}
\]

Meaning: from a sufficiently large threshold onward, f does not exceed a fixed multiple of g.

### Big-Omega lower bound

We say:

\[
f(n)=\Omega(g(n))
\]

if there exist `c>0` and `n₀` such that:

\[
\boxed{0\le c\,g(n)\le f(n)\quad\text{for all }n\ge n_0.}
\]

Meaning: from a sufficiently large threshold onward, f is at least a fixed multiple of g.

### Big-Theta tight bound

We say:

\[
f(n)=\Theta(g(n))
\]

if there exist two constants `c₁,c₂>0` and `n₀` such that:

\[
\boxed{0\le c_1g(n)\le f(n)\le c_2g(n)\quad\text{for all }n\ge n_0.}
\]

Meaning: f and g grow at the same order, because f is bounded both below and above by fixed multiples of g.

| Notation | Condition to prove | Role of constants |
|---|---|---|
| `O(g)` | `f(n)≤c g(n)` when n is sufficiently large | c is the upper-bounding factor |
| `Ω(g)` | `f(n)≥c g(n)` when n is sufficiently large | c is the lower-bounding factor |
| `Θ(g)` | `c₁g(n)≤f(n)≤c₂g(n)` when n is sufficiently large | Two factors sandwich f on both sides |

The important point is that the inequalities only need to hold from `n₀` onward. A number of small values of n may fail to satisfy them without affecting the asymptotic conclusion.

## 2. What do the multiplicative constant c and threshold n₀ mean?

In the Big-O definition, the two constants play different roles:

- `c` adjusts the height of the bounding function. Choosing a larger c makes the upper bound wider.
- `n₀` specifies the starting point from which the inequality must hold continuously for all n greater than or equal to it.

These two constants must be fixed for the problem under consideration. They may depend on parameters treated as fixed, but must not change with n.

### Example: prove `3n²+7n+4=O(n²)`

For `n≥1`, we have:

\[
7n\le7n^2,\qquad4\le4n^2.
\]

Therefore:

\[
3n^2+7n+4\le3n^2+7n^2+4n^2=14n^2.
\]

Choose `c=14` and `n₀=1`. By definition:

\[
3n^2+7n+4=O(n^2).
\]

We do not need to find the smallest c. Any valid upper bound suffices to prove Big-O.

### Example: prove the same function is in Θ(n²)

For `n≥1`, the terms `7n` and 4 are non-negative, so:

\[
3n^2\le3n^2+7n+4.
\]

Combining with the upper bound just proved:

\[
3n^2\le3n^2+7n+4\le14n^2.
\]

Choose `c₁=3`, `c₂=14`, `n₀=1`. Thus:

\[
\boxed{3n^2+7n+4=\Theta(n^2).}
\]

### Can c or n₀ be increased?

If `f(n)≤c g(n)` holds for all `n≥n₀`, then:

- For all `C≥c`, the inequality `f(n)≤C g(n)` also holds from n₀ onward.
- For all `N≥n₀`, the inequality still holds when considering only `n≥N`.

Therefore, an upper bound can be widened by increasing the factor or increasing the threshold. For a lower bound, if `f(n)≥c g(n)`, replacing c with a positive constant less than or equal to c still preserves the lower bound; increasing c may make the inequality false.

For Θ, one can increase `c₂`, decrease `c₁`, or increase `n₀` and still preserve the tight bound, as long as the constants remain positive and the ordering of the two bounds is maintained.

## 3. Constants do not need to be optimal

Asymptotic notation describes growth order, not finding the best coefficient. For instance, if we have already proved:

\[
f(n)\le14n^2\quad(n\ge1),
\]

then we can also conclude:

\[
f(n)=O(20n^2),\quad f(n)=O(100n^2).
\]

These bounds are less tight in their coefficients, yet still true. In Big-O proofs, choosing a simple c is usually better than trying to find the smallest c.

Similarly, if `f(n)≥3n²` for all `n≥1`, then one can also use `f(n)≥n²` to prove `f(n)=Ω(n²)`. A weaker lower bound is still valid.

### Constants must be independent of n

One must not choose `c=n` to make the inequality hold, because c in the definition must be a fixed constant. For example, the expression:

\[
n^2\le n\cdot n
\]

holds for all n, yet it does not prove `n²=O(n)` because the factor here is n itself and grows with the input. In fact:

\[
n^2\notin O(n),
\]

because there exists no fixed constant c such that `n²≤cn` for all sufficiently large n.

Dividing both sides by positive n shows that this condition is equivalent to `n≤c`; it cannot hold for all unbounded n.

## 4. Dropping fixed multiplicative constants

For a constant `a>0`:

\[
\boxed{a\,g(n)=\Theta(g(n)).}
\]

Indeed, choose `c₁=c₂=a` and any appropriate threshold. Therefore:

\[
5n^2=\Theta(n^2),\qquad
0.01n^3=\Theta(n^3),\qquad
1000n=\Theta(n).
\]

In algorithm analysis, fixed coefficients usually depend on the number of operations performed in each pass. Θ notation ignores differences in these coefficients to focus on the growth trend when the input size is large.

### A coefficient of 0 is a different case

One cannot apply the rule above with `a=0` to conclude `0=Θ(g(n))` for a positive function g. The 0 function does not have a positive lower bound in terms of g. Therefore the condition `a>0` is essential.

## 5. Dropping lower-order terms

For a polynomial with a positive leading coefficient:

\[
f(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0,
\qquad a_d>0,
\]

we have:

\[
\boxed{f(n)=\Theta(n^d).}
\]

When n is sufficiently large, the term `n^d` grows faster than terms with smaller exponents. The coefficients and lower-order terms only change the multiplicative bounds and threshold.

Example:

\[
6n^4+2n^3+9n+20=\Theta(n^4).
\]

This is not deleting terms in an algebraic identity. The two expressions are not equal; they merely have the same growth order under Θ.

### When must a term not be dropped?

One cannot drop a term if it has a growth order equal to or higher than the term being kept. Example:

\[
n^3+5n^4=\Theta(n^4),
\]

not Θ(n³), because `5n⁴` grows faster. If the leading coefficient is 0, one must re-identify the term with the genuinely highest nonzero degree.

For non-negative functions, the sum of two functions of different orders usually has the same order as the larger function. For instance:

\[
n^2+n\log n+n=\Theta(n^2).
\]

## 6. Adding functions and choosing the fastest-growing term

If f and g are non-negative from some threshold onward, we have the rule:

\[
\boxed{f(n)+g(n)=\Theta(\max\{f(n),g(n)\})}
\]

where the `max` expression is understood pointwise at each n. Reason:

\[
\max(f,g)\le f+g\le2\max(f,g).
\]

Since 1 and 2 are positive constants, the sum has the same order as the larger function.

Example:

\[
T(n)=4n^3+9n^2+20n+7.
\]

The term `n³` grows fastest, so:

\[
T(n)=\Theta(n^3).
\]

This rule is useful when adding the costs of sequential program segments. If functions can be negative and cancel each other out, one cannot apply the inequality above directly; in running-time analysis, costs are usually non-negative.

## 7. Changing the base of a logarithm

For two fixed bases a,b satisfying `a>0`, `a≠1`, `b>0`, `b≠1`, we have the change-of-base formula:

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Since `1/log_b(a)` is a nonzero constant, for bases greater than 1 commonly used in algorithm analysis:

\[
\boxed{\log_a n=\Theta(\log_b n).}
\]

Hence:

\[
\log_2 n=\Theta(\log_{10}n)=\Theta(\ln n).
\]

Differences in base only produce a fixed multiplicative factor. When writing asymptotic complexity, we usually write `Θ(log n)` without specifying the base.

The condition that the bases be fixed is required. If the base or parameter of the logarithm varies with n, one must not automatically apply the change-of-base rule as if the factor were constant.

## 8. Shifting the input by a fixed amount

For common growth functions and a fixed constant d, shifting the input from n to `n+d` usually does not change the growth order, provided the expression is defined and positive when n is sufficiently large.

Example with a degree-d polynomial:

\[
(n+5)^3=n^3+15n^2+75n+125=\Theta(n^3).
\]

Similarly:

\[
\log(n+5)=\Theta(\log n),
\]

and for a fixed exponential base `a>1`:

\[
a^{n+5}=a^5a^n=\Theta(a^n).
\]

A fixed shift only affects a coefficient or lower-order terms for these function classes. This is not a rule that holds for every growth function. For instance:

\[
(n+1)!=(n+1)n!,
\]

so `(n+1)!` does not belong to `Θ(n!)`: the ratio `(n+1)!/n!=n+1` is not bounded by a constant. Therefore, when shifting the input, one must examine the specific type of function.

### New threshold after shifting

If an inequality only holds when `n≥n₀`, after substituting `m=n+d`, one must ensure m still lies in the proved domain. For example, if `m≥m₀` and d is fixed, choose n sufficiently large so that `n+d≥m₀`. Do not ignore the domain when shifting the input.

## 9. Scaling the input by a constant: polynomials and logarithms

For a fixed constant `a>0`:

### For polynomials

\[
(an)^d=a^dn^d.
\]

Since `a^d` is a positive constant:

\[
\boxed{(an)^d=\Theta(n^d).}
\]

Example:

\[
(4n)^3=64n^3=\Theta(n^3).
\]

### For logarithms

\[
\log(an)=\log n+\log a.
\]

`log a` is a constant, so:

\[
\boxed{\log(an)=\Theta(\log n).}
\]

For example, `log(10n)=log n+1` when using base-10 log; adding the term 1 does not change the growth order.

### For exponentials

One must not apply the same conclusion to exponentials. For `a>1` and a positive integer input scaling constant k:

\[
a^{kn}=(a^k)^n.
\]

This is an exponential function with base `a^k`, larger than a when k>1. Example:

\[
2^{2n}=4^n,
\]

and `4ⁿ` does not belong to `Θ(2ⁿ)`, because the ratio `4ⁿ/2ⁿ=2ⁿ` is not bounded by a constant.

Therefore, one must examine the function type before concluding whether replacing n with kn preserves the growth order.

## 10. Floor, ceiling, and integer bounds

In algorithms, iteration counts are typically integers so bounds may contain the floor function `⌊x⌋` or ceiling function `⌈x⌉`.

For a fixed constant `k>0`:

\[
\left\lfloor\frac nk\right\rfloor=\Theta(n),
\qquad
\left\lceil\frac nk\right\rceil=\Theta(n).
\]

For instance, for `n≥2`:

\[
\frac n3\le\left\lfloor\frac n2\right\rfloor\le\frac n2.
\]

Hence `⌊n/2⌋=Θ(n)`. A loop running `⌊n/2⌋` iterations still has a linear iteration count in n.

When using integer bounds, one can relax them into easier-to-handle inequalities. For example, `⌈n/2⌉≤n` for positive n. However, one must keep the bound tight enough on the side being proved; an overly wide upper bound may not suffice to deduce Θ.

## 11. Combining rules to prove bounds

Transformations are often used together. Consider:

\[
T(n)=5(n+2)^2+3n\log_2 n+8.
\]

Expand:

\[
T(n)=5n^2+20n+20+3n\log_2 n+8.
\]

For `n≥1`, we have `log₂ n≤n`, `n≤n²`, and `1≤n²`. Therefore:

\[
\begin{aligned}
T(n)&=5n^2+20n+20+3n\log_2n+8\\
&\le5n^2+20n^2+20n^2+3n^2+8n^2\\
&=56n^2.
\end{aligned}
\]

The quadratic term also forms a lower bound because:

\[
T(n)\ge5n^2.
\]

Combining both sides, choose `c₁=5`, `c₂=56`, and `n₀=1`. Thus:

\[
\boxed{T(n)=\Theta(n^2).}
\]

We do not need to find optimal constants; we only need to choose fixed constants and a sufficiently large threshold so the inequalities hold.

### Transitivity of bounds

If:

\[
f(n)=O(g(n)),\qquad g(n)=O(h(n)),
\]

then:

\[
f(n)=O(h(n)).
\]

Indeed, if `f(n)≤c₁g(n)` from `n₁` and `g(n)≤c₂h(n)` from `n₂`, then:

\[
f(n)\le c_1c_2h(n)
\]

for all `n≥max(n₁,n₂)`. The new factor is the product of the two constants and the new threshold is the larger threshold.

Similarly, the Θ relation is transitive. Simple intermediate bounds can be used to avoid directly proving a complicated inequality.

## 12. Invalid transformations when conditions are missing

| Transformation | Preserves order? | Reason |
|---|---|---|
| Multiplying output by positive constant | Yes | Only changes coefficient |
| Adding constant to a polynomial growing to infinity | Same order as dominant term | Constant is a lower-order term |
| Changing fixed log base greater than 1 | Yes | Change-of-base formula produces a fixed factor |
| Replacing n with `n+d` for fixed d | Yes for common function classes noted in this lesson | Only shifts starting point |
| Replacing n with `kn` in polynomial, fixed positive k | Yes | `(kn)^d=k^dn^d` |
| Replacing n with `kn` in `aⁿ`, k>1 | Not in general | Effective base becomes `a^k` |
| Multiplying output by n | Not in general | Factor is no longer fixed |
| Choosing c dependent on n | Invalid | Violates definition of asymptotic bound |

### Counterexample: multiplying output by n

We have `f(n)=n²=Θ(n²)`. If we multiply the output by n, we get `n³`, which is no longer Θ(n²). Because n grows without bound, it is not a fixed factor that can be absorbed.

### Counterexample: dropping the dominant term

For `f(n)=n⁴+n³`, we have `f(n)=Θ(n⁴)`, not Θ(n³). Keeping the lower-order term produces a bound that is not large enough as n grows.

## 13. Constants in algorithm analysis

When analyzing running time, we often write:

\[
T(n)=O(n^2)
\]

instead of writing a detailed formula for every single operation. The constant c in Big-O can absorb the cost of:

- Fixed number of operations inside a loop body.
- Cost of function calls or data structure accesses if bounded by a constant.
- Factors due to a fixed number of branches or statements.

The threshold n₀ tells from which input size onward the chosen bound takes effect. For small inputs, an algorithm may incur initialization overhead or special branches so the asymptotic formula does not yet reflect it accurately.

For example, if:

\[
T(n)=12n^2+50n+100,
\]

then `T(n)=Θ(n²)`. The coefficient 12 and remaining terms affect actual running time; Θ only states that when n grows sufficiently large, running time is proportional to n² within two positive constants.

When comparing two algorithms with the same Θ order, this notation is not enough to determine which algorithm runs faster at practical input sizes. In that case, one must inspect constant factors, memory costs, data access patterns, and expected input sizes.

## 14. Process for choosing constants and proving bounds

When you need to prove a function belongs to O, Ω, or Θ, follow this procedure:

1. **Identify the domain:** is n a positive integer or does it have another starting domain? Is the function non-negative and is g positive when n is sufficiently large?
2. **Find the dominant term:** for polynomials, pick the highest degree; for sums of non-negative costs, examine the fastest-growing component.
3. **Write inequalities:** use conditions such as `n≥1`, `n≥n₀` to bound the remaining terms.
4. **Choose c:** pick a simple positive constant sufficiently large for an upper bound or sufficiently small for a lower bound.
5. **Choose n₀:** take a threshold from which all intermediate inequalities hold.
6. **Check constancy:** confirm c does not depend on n and n₀ is a fixed value.
7. **Conclude:** use one bound for O or Ω; use both sides for Θ.
8. **Check transformations:** if you changed bases, shifted, or scaled the input, verify the conditions of the corresponding rule.

For example, to prove `4n²+3n=Θ(n²)`, for `n≥1`:

\[
4n^2\le4n^2+3n\le7n^2.
\]

Choose `c₁=4`, `c₂=7`, `n₀=1`. Both bounds have fixed factors and hold from that threshold onward.

## 15. Self-check exercises

**Exercise 1 – Choosing constants.** Prove `5n²+4n+9=O(n²)` by finding a simple pair `(c,n₀)`. No need to find the smallest c.

**Exercise 2 – Tight bound.** Prove `5n²+4n+9=Θ(n²)` using two inequalities. Clearly state c₁, c₂, and n₀.

**Exercise 3 – Constant depending on n.** A solution writes `n²≤n·n` and concludes `n²=O(n)`. Explain where the error lies and prove whether the conclusion is true or false by definition.

**Exercise 4 – Logarithm change of base.** Use the change-of-base formula to prove `log₂ n=Θ(ln n)`. What is the multiplicative factor between the two functions?

**Exercise 5 – Shifting input.** Determine the growth order of `(n+4)^3+2(n+4)^2`. Explain why shifting the input by a constant does not change the degree of a polynomial.

**Exercise 6 – Scaling input.** Compare `n^4` with `(3n)^4`, then compare `2^n` with `2^(3n)`. Which pair has the same Θ order? Explain.

**Exercise 7 – Floor function.** Prove `⌊n/3⌋=Θ(n)` for sufficiently large n using two linear bounds.

**Exercise 8 – Dominant term.** Find the Θ order of `7n^5+2n^3 log n+100n²+9`. Explain why the remaining terms do not change the conclusion.

**Comprehensive exercise:** An algorithm has running time:

\[
T(n)=8(n+3)^2+5n\log_2(4n)+12n+30.
\]

Expand or transform each component, identify the dominant term, and prove `T(n)=Θ(n²)` using a specific pair of bounds and a threshold n₀. Then explain what changes if the first part is replaced by `8·2^(2n)`.

Constants in asymptotic notation are tools for proving an inequality holds from a fixed threshold onward. One can relax bounds by choosing appropriate factors and ignoring a finite initial segment, but must never let a factor depend on n. Before dropping terms, changing bases, or substituting inputs, identify the function type and check whether the transformation truly produces only a fixed factor.
