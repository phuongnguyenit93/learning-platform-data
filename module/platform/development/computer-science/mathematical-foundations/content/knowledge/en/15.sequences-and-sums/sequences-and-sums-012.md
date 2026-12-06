# Verifying formulas via edge cases and induction

In the **Sequences and Summations** chapter, this lesson guides how to verify a conjectured formula for a number sequence or finite sum. First, we determine the exact index domain, numbering convention, and edge cases such as the first index or empty sum. Then, we use mathematical induction to prove the formula holds for every index in the stated domain. Checking edge cases helps catch errors early; induction provides the general argument.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; while also developing skills in reasoning about correctness, analyzing algorithm growth, and modeling problems with mathematical notation and structures. Verifying sequence and sum formulas using edge cases together with induction helps confirm closed-form formulas, analyze iterative algorithms, and prove invariants by input size.

After the lesson, learners can:

- Identify the index domain and numbering convention before verifying a formula.
- Check edge cases such as `n=0`, `n=1`, starting index, and empty sum.
- Distinguish verification by examples from proof for all indices.
- Write an induction predicate suitable for a sequence or sum formula.
- Prove a formula using the base case and inductive step.
- Use the inductive hypothesis to move from `n` to `n+1`.
- Verify formulas for sequences defined by recurrence and sums with bounds depending on `n`.
- Detect errors caused by index offsets, missing special cases, or applying a formula outside its domain of definition.

## 1. Why check edge cases?

A formula is often inferred from the first few values, from observing a pattern of numbers, or from manipulating an expression. Before proving it, test the smallest inputs and special values allowed by the definition.

For a sequence `a₀,a₁,a₂,...`, the initial values are usually `a₀`, `a₁`, `a₂`. If the sequence is numbered from 1, the initial values are `a₁`, `a₂`, `a₃`. These two conventions cannot be arbitrarily interchanged.

For the sum:

\[
S_n=\sum_{k=1}^{n}a_k,
\]

we need to determine whether `n` is allowed to equal 0. By the empty sum convention, if the upper bound is less than the lower bound then the sum equals 0. Therefore:

\[
S_0=\sum_{k=1}^{0}a_k=0.
\]

This is often an important edge case for checking a closed-form formula.

A formula can be true for the first values yet fail later. For instance, the two expressions:

\[
F(n)=\frac{n(n+1)}2
\]

and

\[
G(n)=\frac{n(n+1)}2+
\frac{n(n-1)(n-2)}6
\]

yield the same result at `n=0`, `n=1`, `n=2`, but differ at `n=3`. Thus checking finitely many examples only helps find errors; it does not prove the formula holds for all `n`.

## 2. Clearly state the statement to be proved

Before substituting numbers or writing an induction proof, turn the formula into a statement with a clearly specified domain of definition.

For example, the statement:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\]

does not specify which set `n` belongs to and whether it starts from 0 or not. We can write precisely:

\[
P(n):\quad
\sum_{k=1}^{n}k=\frac{n(n+1)}2,
\qquad n\in\mathbb N_0.
\]

Here `ℕ₀={0,1,2,...}` and the sum when `n=0` is understood as the empty sum equal to 0.

If the problem specifies `n≥1`, the base case must start at `n=1`. If the domain is `n≥0`, the base case must check `n=0`. One cannot prove a statement for a domain by starting at a different index without an additional argument.

For formulas with parameters, one must also record the conditions on the parameters. For example:

\[
1+r+r^2+\cdots+r^{n-1}
=\frac{r^n-1}{r-1}
\]

only uses the fractional form when `r≠1`. The case `r=1` must be handled separately because the denominator equals 0.

## 3. Mathematical induction: proof structure

Suppose we need to prove the statement `P(n)` holds for all integers `n≥n₀`. The principle of mathematical induction consists of two parts:

1. **Base case:** prove `P(n₀)` holds.
2. **Inductive step:** take an arbitrary integer `k≥n₀`, assume `P(k)` holds, and prove `P(k+1)` holds.

Once both parts are complete, we conclude `P(n)` holds for all `n≥n₀`.

Argument diagram:

```mermaid
flowchart TD
    A[Chọn chỉ số bắt đầu n₀] --> B[Chứng minh P(n₀)]
    B --> C{Bước cơ sở đúng?}
    C -- Không --> D[Kiểm tra lại công thức hoặc miền chỉ số]
    C -- Có --> E[Giả sử P(k) đúng với k tùy ý]
    E --> F[Chứng minh P(k+1)]
    F --> G{Bước quy nạp đúng?}
    G -- Không --> H[Tìm liên hệ giữa trường hợp k và k+1]
    G -- Có --> I[Kết luận P(n) đúng với mọi n ≥ n₀]
```

The key point is that in the inductive step, `k` must be an arbitrary index in the domain, not just one specific value. We are allowed to use the hypothesis `P(k)`, but must not assume what needs to be proved, `P(k+1)`.

## 4. Checking edge cases before induction

For a sequence or sum formula, one can use the following checklist:

| Case | Question to check |
|---|---|
| First index | Does the formula match the initial value of the sequence? |
| `n=0` | Does the domain allow 0? If it is a sum, how is the empty sum handled? |
| `n=1` | Do the summation bounds include the first term exactly once? |
| Starting index other than 0 | Is the formula off by one unit due to using `a₀` instead of `a₁`? |
| Special parameter | Is there a case that makes a denominator equal 0 or changes the definition? |
| Summation bounds | Is the upper bound `n`, `n−1`, or another expression? |
| Negative values | Does the domain include negative integers, and is the formula proved on that domain? |

Not every formula needs every row in the table checked. The goal is to identify cases where the definition, expression, or reasoning may change.

## 5. Example 1: proving the sum of the first natural numbers

We need to prove:

\[
\boxed{1+2+\cdots+n=\frac{n(n+1)}2}
\]

for all `n≥0`, where the empty sum equals 0.

Let:

\[
P(n):\quad\sum_{k=1}^{n}k=\frac{n(n+1)}2.
\]

### Base case

For `n=0`:

\[
\sum_{k=1}^{0}k=0
\]

and:

\[
\frac{0(0+1)}2=0.
\]

Both sides are equal, so `P(0)` holds.

### Inductive step

Assume `P(k)` holds for some `k≥0`, that is:

\[
\sum_{i=1}^{k}i=\frac{k(k+1)}2.
\]

We need to prove:

\[
\sum_{i=1}^{k+1}i
=\frac{(k+1)(k+2)}2.
\]

Separating out the last term:

\[
\begin{aligned}
\sum_{i=1}^{k+1}i
&=\left(\sum_{i=1}^{k}i\right)+(k+1)\\
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{k(k+1)+2(k+1)}2\\
&=\frac{(k+1)(k+2)}2.
\end{aligned}
\]

This is precisely the formula to be proved at `k+1`. By the principle of induction, the formula holds for all `n≥0`.

### Checking a few initial values

| `n` | Direct sum | `n(n+1)/2` |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 1 | 1 |
| 2 | 1+2=3 | 3 |
| 3 | 1+2+3=6 | 6 |
| 4 | 1+2+3+4=10 | 10 |

The table helps verify arithmetic and indexing. Only the induction proof guarantees the result holds for all indices in the domain.

## 6. Example 2: sum of the first odd numbers

We conjecture:

\[
1+3+5+\cdots+(2n-1)=n^2.
\]

Precise statement:

\[
P(n):\quad\sum_{k=1}^{n}(2k-1)=n^2,
\qquad n\ge0.
\]

### Base case

For `n=0`, the empty sum equals 0 and `0²=0`, so `P(0)` holds.

### Inductive step

Assume:

\[
\sum_{k=1}^{m}(2k-1)=m^2.
\]

When adding the next odd number `2(m+1)-1=2m+1`, we have:

\[
\begin{aligned}
\sum_{k=1}^{m+1}(2k-1)
&=\sum_{k=1}^{m}(2k-1)+(2m+1)\\
&=m^2+2m+1\\
&=(m+1)^2.
\end{aligned}
\]

Thus `P(m+1)` holds. It follows that:

\[
\boxed{\sum_{k=1}^{n}(2k-1)=n^2\quad\text{for all }n\ge0.}
\]

This example shows the common structure when proving a summation formula: the sum at `n+1` equals the sum at `n` plus the new term.

## 7. Example 3: geometric sum and special case

For `r` a real number and `n≥1`, the geometric sum formula is:

\[
1+r+r^2+\cdots+r^{n-1}
=\frac{r^n-1}{r-1},\qquad r\ne1.
\]

We must check the condition `r≠1` before using the formula. If `r=1`, the left-hand side equals `n`, while the right-hand side is undefined due to division by 0. The complete formula must separate two cases:

\[
\sum_{k=0}^{n-1}r^k=
\begin{cases}
n,&r=1,\\
\dfrac{r^n-1}{r-1},&r\ne1.
\end{cases}
\]

### Proving the case `r≠1`

Let:

\[
P(n):\quad\sum_{k=0}^{n-1}r^k=\frac{r^n-1}{r-1}.
\]

**Base case `n=1`:**

\[
\sum_{k=0}^{0}r^k=1
\]

and:

\[
\frac{r^1-1}{r-1}=1.
\]

**Inductive step:** assume the formula holds for `n`:

\[
\sum_{k=0}^{n-1}r^k=\frac{r^n-1}{r-1}.
\]

Then:

\[
\begin{aligned}
\sum_{k=0}^{n}r^k
&=\sum_{k=0}^{n-1}r^k+r^n\\
&=\frac{r^n-1}{r-1}+r^n\\
&=\frac{r^n-1+r^n(r-1)}{r-1}\\
&=\frac{r^{n+1}-1}{r-1}.
\end{aligned}
\]

Thus the formula holds for `n+1`; by induction, it holds for all `n≥1` when `r≠1`.

For `r=1`, the sum has exactly `n` terms all equal to 1, so it equals `n`. This case is verified directly or proved by a separate induction.

## 8. Formula for a sequence defined by recurrence

A sequence can be given by an initial value and a rule to generate the next element. For instance:

\[
a_0=2,\qquad a_{n+1}=a_n+3.
\]

We conjecture the closed-form formula:

\[
a_n=2+3n.
\]

Let `P(n): aₙ=2+3n`.

**Base case:** for `n=0`, `a₀=2=2+3·0`.

**Inductive step:** assume `aₖ=2+3k`. By the recurrence rule:

\[
\begin{aligned}
a_{k+1}
&=a_k+3\\
&=(2+3k)+3\\
&=2+3(k+1).
\end{aligned}
\]

Thus the closed-form formula holds for all `n≥0`.

When proving a formula for a recurrence sequence, one must use the exact next-element generation rule and the exact initial values. If the recurrence depends on two preceding elements, such as the Fibonacci sequence, the base step usually must check two initial values and the inductive step must use all required hypotheses.

## 9. When is strong induction needed?

Ordinary induction assumes `P(k)` to prove `P(k+1)`. In some recurrences, the next element depends on multiple previous elements, or requires using a smaller case than `k` that is not necessarily `k`.

**Strong induction** allows assuming:

\[
P(n_0),P(n_0+1),\ldots,P(k)
\]

all hold, and then proving `P(k+1)`.

For example, the Fibonacci sequence is defined by:

\[
F_0=0,\qquad F_1=1,
\]

\[
F_{n+2}=F_{n+1}+F_n.
\]

To prove a formula for `Fₙ`, both initial values `F₀`, `F₁` must be handled. The inductive step can use two consecutive hypotheses `P(k)` and `P(k+1)` to prove `P(k+2)`. This is a two-step form of induction; it can also be formulated via strong induction.

One should not check only `P(0)` and move straight to `P(1)` if the recurrence definition requires two preceding values. The number of base cases must match how the sequence is defined.

## 10. Sums with a lower bound other than 1

A common mistake is changing the lower bound of a sum while keeping the formula intended for a sum starting at 1.

Example:

\[
\sum_{k=0}^{n}k
=\sum_{k=1}^{n}k
=\frac{n(n+1)}2,
\]

because the `k=0` first term equals 0.

However, with the sum of squares:

\[
\sum_{k=0}^{n}k^2
=\sum_{k=1}^{n}k^2,
\]

it also equals the formula:

\[
\frac{n(n+1)(2n+1)}6,
\]

because the `0²` term equals 0. If the lower bound is 2, we must subtract the omitted terms:

\[
\sum_{k=2}^{n}k^2
=\frac{n(n+1)(2n+1)}6-1.
\]

Here `n≥2`; this index domain guarantees the sum has at least one term and the formula is used within its proper scope.

Checking the smallest valid `n` usually immediately reveals mismatches due to summation bounds.

## 11. How to check a summation formula via the structure `Sₙ₊₁=Sₙ+aₙ₊₁`

For the sum:

\[
S_n=\sum_{k=m}^{n}a_k,
\]

if `n≥m`, we have the relation:

\[
S_{n+1}=S_n+a_{n+1}.
\]

This is the direct bridge between the inductive step and the definition of a sum. If the conjectured formula is `Sₙ=F(n)`, we need to check:

1. Does `F(m−1)` equal 0 if an empty sum before the first term is allowed?
2. Does the formula hold at the first base index?
3. Does the identity `F(n+1)=F(n)+aₙ₊₁` hold?

If these three conditions are proved, the summation formula is confirmed for the entire corresponding index domain.

### Structural example

Suppose we conjecture:

\[
S_n=\sum_{k=1}^{n}a_k=F(n).
\]

We compute:

\[
S_{n+1}=S_n+a_{n+1}=F(n)+a_{n+1}.
\]

If the right-hand side can be transformed into `F(n+1)`, the inductive step is complete. This approach is often shorter than transforming the entire sum from scratch at every step.

## 12. Edge cases and domain of definition of expressions

Not every formula is defined for every integer. Before proving, check the operations appearing in the expression.

- Denominators must be nonzero.
- Square roots in real numbers require the radicand to be non-negative.
- Real logarithms require a positive argument and a valid base.
- The factorial `n!` under the usual definition requires `n` to be a non-negative integer.
- Negative exponents may require a nonzero base.
- Empty sums must be clearly defined by convention if the index domain can make the upper bound smaller than the lower bound.

For example, the expression:

\[
\frac{n^2-1}{n-1}
\]

is undefined at `n=1`, even though it can be simplified to `n+1` when `n≠1`. If a conjectured formula needs to hold at `n=1`, one cannot use the simplification to ignore the point excluded from the domain of definition. One must return to the original expression or define the value separately at that point.

## 13. Verification by computation and limits of testing

For a complex formula, a program can be written to directly compute some initial values to compare both sides. This approach is useful for:

- Detecting indexing errors.
- Detecting missing `n=0` or `n=1` cases.
- Checking algebraic manipulations and computational results.
- Finding a counterexample to a false formula.

Pseudocode example:

```text
for n from 0 to N:
    direct = compute_sum_from_definition(n)
    predicted = formula(n)
    assert direct == predicted
```

If the program finds an `n` making the two sides differ, the formula is refuted. However, if all tested values are equal, the conclusion holds only within the range of tested values. No fixed finite `N` replaces an induction proof for an infinite domain.

With large integers or floating-point operations, overflow and rounding errors must be noted. A computer check can report two results as different due to representation error, or report them as equal due to limited precision; therefore test results do not replace exact algebraic reasoning.

## 14. Common mistakes in proofs by induction

| Mistake | Why it is wrong or insufficient? | How to fix |
|---|---|---|
| Not stating the domain of `n` | Unclear from which index the proof should start | Clearly state `n≥n₀` or `n∈ℕ₀` |
| Choosing the wrong base step | The formula may not hold at the starting index | Check the definition and the smallest valid value |
| Testing only a few values and concluding | Finite examples do not cover an infinite domain | Use the inductive step to prove generally |
| Assuming what needs to be proved | The inductive step becomes circular reasoning | Only assume `P(k)`, then deduce `P(k+1)` |
| Not using the inductive hypothesis | Fails to connect case `k` and case `k+1` | Separate the new term or use the recurrence to introduce `P(k)` |
| Forgetting the new term of the sum | The formula at `n+1` is missing `aₙ₊₁` | Write `Sₙ₊₁=Sₙ+aₙ₊₁` before manipulating |
| Using one base case for a multi-step recurrence | Insufficient initial data to start induction | Check enough base cases according to the recurrence |
| Ignoring special parameters | The formula may have a zero denominator or undefined expression | Split parameter cases and state conditions |
| Confusing `∑ₖ₌₀ⁿ` with `∑ₖ₌₁ⁿ` | May include an extra first term or miss one | Write bounds clearly and check the smallest sum |

## 15. Procedure for verifying and proving a formula

When given a formula for a sequence or sum, follow this sequence:

1. **Rewrite the statement:** state the formula in clear notation.
2. **Identify the domain:** record the index set, starting index, and parameter conditions.
3. **Check domain of definition conditions:** look for denominators, roots, logarithms, factorials, or operations that could be invalid.
4. **Check edge cases:** test the first index, `n=0` if valid, `n=1`, and special parameters.
5. **Define the predicate `P(n)`:** the entire equality to be proved must lie inside the predicate.
6. **Prove the base case:** substitute the exact first index and compare both sides.
7. **Assume `P(k)`:** state the inductive hypothesis clearly for an arbitrary `k` in the domain.
8. **Prove `P(k+1)`:** separate the new term or use the recurrence relation, then apply the inductive hypothesis.
9. **Conclude on the right domain:** state the result for all stated indices, without extending the domain beyond the scope proved.
10. **Cross-check computationally if needed:** use small values to detect presentation errors, while keeping the proof as the basis for the conclusion.

Before finishing, ask yourself:

- Does the formula start at `n=0`, `n=1`, or another index?
- Are empty sums or the first term handled correctly?
- Are there parameters that alter the formula or make the expression undefined?
- Does the inductive step genuinely use the hypothesis `P(k)` and deduce `P(k+1)`?
- If the recurrence needs multiple previous values, have enough base cases been checked?
- Is the conclusion properly restricted to the domain proved?

## 16. Key takeaways

- Checking edge cases helps catch errors regarding indices, summation bounds, domains of definition, and special parameters.
- Testing finitely many examples does not prove a formula holds for all indices.
- Induction consists of a base case and an inductive step from `P(k)` to `P(k+1)`.
- The base case must match the smallest index in the domain of definition.
- For sums, the relation `Sₙ₊₁=Sₙ+aₙ₊₁` is often the key to the inductive step.
- For multi-step recurrence sequences, multiple base cases or strong induction may be required.
- Formulas with special parameters, such as a geometric progression at `r=1`, need separate case splitting.
- An induction conclusion applies only on the stated and proved domain.
