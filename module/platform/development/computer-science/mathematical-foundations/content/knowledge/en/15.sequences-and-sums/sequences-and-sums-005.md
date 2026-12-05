# Sums of integer powers and common summation identities

In discrete mathematics and algorithm analysis, we often have to sum a sequence of values that depend on the index: the sum of natural numbers, sum of squares, sum of cubes, sum of a geometric progression, or sum of expressions that can partially cancel out. These sums have clear patterns and frequently appear when counting the number of operations, the number of elements processed, the number of choices, or the cost of nested loops.

A basic power sum has the form `1^p + 2^p + ... + n^p`, where `p` is a non-negative integer. Closed-form formulas help compute sums quickly, prove statements by induction, and recognize the growth rate of algorithms. Beyond formulas, one needs to understand pairing, telescoping consecutive differences, and simplifying sums in order to solve problems that do not appear in exact standard form in a formula table.

## 1. Sigma summation notation

The summation notation:

\[
\sum_{k=m}^{n} a_k
\]

is read as the sum of the values `a_k` as the index `k` runs from `m` to `n`:

\[
\sum_{k=m}^{n}a_k=a_m+a_{m+1}+\cdots+a_n.
\]

In this notation:

- `k` is the running index.
- `m` is the lower bound of the index.
- `n` is the upper bound of the index.
- `a_k` is the `k`-th term.

Example:

\[
\sum_{k=1}^{4}k^2=1^2+2^2+3^2+4^2=30.
\]

If the lower bound is greater than the upper bound, the sum is defined by convention as the empty sum equal to 0. For instance, `Σ(k=1 to 0) k = 0`.

The running index is a dummy variable: its name can be changed without changing the value of the sum, provided the expression and summation bounds are updated consistently:

\[
\sum_{k=1}^{n}k^2=\sum_{i=1}^{n}i^2.
\]

When renaming an index, one must rename it consistently throughout the entire expression and keep the summation bounds unchanged.

## 2. Rules for manipulating sums

### Linearity

For sequences `a_k`, `b_k` and a constant `c`:

\[
\sum_{k=m}^{n}(a_k+b_k)
=\sum_{k=m}^{n}a_k+\sum_{k=m}^{n}b_k,
\]

\[
\sum_{k=m}^{n}c a_k
=c\sum_{k=m}^{n}a_k.
\]

Example:

\[
\sum_{k=1}^{n}(3k+2)
=3\sum_{k=1}^{n}k+2\sum_{k=1}^{n}1.
\]

### Splitting a summation range

If `m≤r<n`, we have:

\[
\sum_{k=m}^{n}a_k
=\sum_{k=m}^{r}a_k+\sum_{k=r+1}^{n}a_k.
\]

### Index shifting

Let `j=k-c`; we can rewrite the sum using the new index:

\[
\sum_{k=m}^{n}a_{k-c}
=\sum_{j=m-c}^{n-c}a_j.
\]

Both the expression and both bounds must be shifted; if only the expression is changed while forgetting to shift the bounds, the sum will be different.

### Sum over a segment starting at `m`

If we know:

\[
S(n)=\sum_{k=1}^{n}a_k,
\]

then for `1≤m≤n`:

\[
\boxed{\sum_{k=m}^{n}a_k=S(n)-S(m-1).}
\]

Example:

\[
\sum_{k=5}^{10}k
=\frac{10\cdot11}{2}-\frac{4\cdot5}{2}=55-10=45.
\]

## 3. Sum of consecutive integers

The sum of the first `n` positive integers is:

\[
\boxed{\sum_{k=1}^{n}k=\frac{n(n+1)}{2}.}
\]

### Proof by pairing

Write the sum in two directions:

\[
S=1+2+\cdots+(n-1)+n,
\]

\[
S=n+(n-1)+\cdots+2+1.
\]

Adding column by column, each column sums to `n+1`, and there are `n` columns:

\[
2S=n(n+1).
\]

Hence `S=n(n+1)/2`.

### Proof by induction

- **Base case:** for `n=1`, the sum equals 1 and the formula gives `1·2/2=1`.
- **Inductive step:** assume the formula holds for `n`. When adding the `(n+1)`-th term:

  \[
  \begin{aligned}
  \sum_{k=1}^{n+1}k
  &=\frac{n(n+1)}2+(n+1)\\
  &=\frac{(n+1)(n+2)}2.
  \end{aligned}
  \]

  This is precisely the formula for `n+1`.

Thus the formula holds for every positive integer `n`.

## 4. Sum of the first odd and even numbers

The sum of the first `n` positive odd numbers is:

\[
\boxed{1+3+5+\cdots+(2n-1)=n^2.}
\]

We can see this from the difference of two consecutive squares:

\[
k^2-(k-1)^2=2k-1.
\]

Summing from `k=1` to `n`, the terms telescope in a chain:

\[
\sum_{k=1}^{n}(2k-1)=n^2-0^2=n^2.
\]

The sum of the first `n` positive even numbers is:

\[
\boxed{2+4+\cdots+2n=n(n+1).}
\]

Because:

\[
\sum_{k=1}^{n}2k=2\sum_{k=1}^{n}k=n(n+1).
\]

These two formulas are useful when counting steps in loops that iterate only over even or odd indices.

## 5. Sum of squares

The sum of squares of the first `n` positive integers is:

\[
\boxed{\sum_{k=1}^{n}k^2
=\frac{n(n+1)(2n+1)}{6}.}
\]

Example with `n=3`:

\[
1^2+2^2+3^2=1+4+9=14,
\]

and the formula gives `3·4·7/6=14`.

### Deriving via difference of cubes

We use the identity:

\[
(k+1)^3-k^3=3k^2+3k+1.
\]

Summing both sides from `k=0` to `n`:

\[
\begin{aligned}
\sum_{k=0}^{n}((k+1)^3-k^3)
&=3\sum_{k=0}^{n}k^2
 +3\sum_{k=0}^{n}k+(n+1).
\end{aligned}
\]

The left-hand side telescopes to `(n+1)^3`. Since the `k=0` terms of `k` and `k²` are 0, we have:

\[
(n+1)^3=3\sum_{k=1}^{n}k^2
 +3\frac{n(n+1)}2+(n+1).
\]

Solving the equation for the sum of squares:

\[
\begin{aligned}
3\sum_{k=1}^{n}k^2
&=(n+1)^3-\frac{3n(n+1)}2-(n+1)\\
&=\frac{n(n+1)(2n+1)}2.
\end{aligned}
\]

Dividing both sides by 3 yields the formula to be proved.

## 6. Sum of cubes

The sum of cubes of the first `n` positive integers equals the square of the sum of those integers:

\[
\boxed{\sum_{k=1}^{n}k^3
=\left(\frac{n(n+1)}2\right)^2.}
\]

Example with `n=4`:

\[
1^3+2^3+3^3+4^3=1+8+27+64=100,
\]

and:

\[
\left(\frac{4\cdot5}{2}\right)^2=10^2=100.
\]

### Proof via difference of two squares

Let the triangular number be:

\[
T_k=\frac{k(k+1)}2.
\]

We have:

\[
\begin{aligned}
T_k^2-T_{k-1}^2
&=\frac{k^2(k+1)^2-k^2(k-1)^2}{4}\\
&=\frac{k^2((k+1)^2-(k-1)^2)}4\\
&=\frac{k^2(4k)}4\\
&=k^3.
\end{aligned}
\]

Summing from `k=1` to `n`, the left-hand side telescopes:

\[
\sum_{k=1}^{n}k^3=T_n^2-T_0^2=T_n^2.
\]

Since `T₀=0`, we obtain the sum of cubes formula.

## 7. Sum of fourth powers

Another common formula is:

\[
\boxed{
\sum_{k=1}^{n}k^4
=\frac{n(n+1)(2n+1)(3n^2+3n-1)}{30}.
}
\]

Example with `n=2`:

\[
1^4+2^4=1+16=17.
\]

Substituting `n=2` into the formula:

\[
\frac{2\cdot3\cdot5\cdot(12+6-1)}{30}=17.
\]

The formula can be derived from:

\[
(k+1)^5-k^5=5k^4+10k^3+10k^2+5k+1,
\]

by summing over `k`, using the telescoping property of consecutive differences, and substituting the known power sum formulas of degrees 1, 2, and 3. When needing to compute higher-degree sums, the same approach produces equations relating the power sums.

## 8. Table of basic power sum formulas

For `n` a positive integer:

| Sum | Formula |
|---|---|
| `Σ 1` | `n` |
| `Σ k` | `n(n+1)/2` |
| `Σ k²` | `n(n+1)(2n+1)/6` |
| `Σ k³` | `[n(n+1)/2]²` |
| `Σ k⁴` | `n(n+1)(2n+1)(3n²+3n−1)/30` |
| `Σ (2k−1)` | `n²` |
| `Σ 2k` | `n(n+1)` |

In the table, sums without written bounds are all taken from `k=1` to `n`. For `p=0`, `k^0=1` for `k≥1`, so the sum equals `n`.

For a fixed non-negative integer `p`, the sum:

\[
S_p(n)=\sum_{k=1}^{n}k^p
\]

is a polynomial in `n` of degree `p+1`. The formulas for `p=1,2,3,4` are the initial cases of the general power sum formula, often associated with the name Faulhaber. There is no need to memorize all higher-degree formulas; they can usually be derived using differences of powers or induction.

## 9. Arithmetic series sum

An arithmetic progression has first term `a`, common difference `d`, and `k`-th term:

\[
a_k=a+(k-1)d.
\]

The sum of the first `n` terms is:

\[
\boxed{S_n=\frac n2(a_1+a_n)
=\frac n2(2a+(n-1)d).}
\]

Reason: write the sum in forward and reverse order. Each symmetric pair of terms sums to `a₁+aₙ`; pairing the whole sequence yields `n` pairs under double counting, so divide by 2.

Example: sum of numbers from 5 to 25, spaced by 5:

\[
5+10+15+20+25
=\frac52(5+25)=75.
\]

The sum of consecutive integers is the case `a=1`, `d=1`.

## 10. Geometric series sum

A geometric progression has first term `a` and common ratio `r`:

\[
a, ar, ar^2,\ldots, ar^{n-1}.
\]

The sum of the first `n` terms is:

\[
\boxed{
S_n=a\frac{1-r^n}{1-r},\quad r\ne1.
}
\]

If `r=1`, all terms equal `a`, so `S_n=na`.

### Proof of the formula

Let:

\[
S=a+ar+ar^2+\cdots+ar^{n-1}.
\]

Multiply both sides by `r`:

\[
rS=ar+ar^2+\cdots+ar^n.
\]

Taking `S-rS`, the middle terms cancel out:

\[
(1-r)S=a-ar^n=a(1-r^n).
\]

For `r≠1`, dividing by `1-r` gives the formula.

Example:

\[
1+2+4+8+16=\frac{1-2^5}{1-2}=31.
\]

## 11. Telescoping sum

A telescoping sum has terms that cancel pairwise when expanded. General form:

\[
\sum_{k=m}^{n}(a_k-a_{k+1})=a_m-a_{n+1}.
\]

Example:

\[
\begin{aligned}
\sum_{k=1}^{n}\frac1{k(k+1)}
&=\sum_{k=1}^{n}\left(\frac1k-\frac1{k+1}\right)\\
&=1-\frac1{n+1}\\
&=\frac n{n+1}.
\end{aligned}
\]

The intermediate terms `1/2, 1/3, ..., 1/n` appear once with a plus sign and once with a minus sign, so they cancel out.

Another pattern comes from differences of powers:

\[
(k+1)^{p+1}-k^{p+1}.
\]

When summing over multiple values of `k`, the left-hand side always cancels to the two terms at the two ends. The binomial expansion then creates a relation among the sums `Σk^p`.

## 12. Harmonic sums and sums of inverse squares

The harmonic sum is defined as:

\[
H_n=\sum_{k=1}^{n}\frac1k.
\]

This sum has no elementary closed-form formula analogous to `Σk` or `Σk²`, but it has an important bound:

\[
\ln(n+1)\le H_n\le1+\ln n.
\]

Therefore:

\[
H_n=\Theta(\log n).
\]

The sum of inverse squares:

\[
\sum_{k=1}^{n}\frac1{k^2}
\]

is bounded above by a constant independent of `n` and converges as `n` grows infinitely. In analysis, this infinite sum equals `π²/6`; in algorithm analysis, what is usually needed is knowing that it has a bounded finite sum, i.e., `Θ(1)` with respect to `n`.

## 13. Using sums to analyze loops

Sums often directly describe the number of times a code block is executed.

### A linear loop

```java
for (int i = 1; i <= n; i++) {
    process(i);
}
```

The loop body runs `n` times:

\[
T(n)=\sum_{i=1}^{n}1=n=\Theta(n).
\]

### Two nested loops with bound depending on `i`

```java
for (int i = 1; i <= n; i++) {
    for (int j = 1; j <= i; j++) {
        process(i, j);
    }
}
```

For each `i`, the inner loop runs `i` times. The total number of calls is:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2).
\]

### Decreasing loop

```java
for (int i = n; i >= 1; i--) {
    for (int j = 1; j <= i; j++) {
        process(i, j);
    }
}
```

The number of executions is still:

\[
n+(n-1)+\cdots+1=\frac{n(n+1)}2.
\]

Increasing or decreasing order does not change the total number of calls in this example.

### Loop with iteration count equal to square of index

If in iteration `i`, an operation is performed `i²` times, the sum is:

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6
=\Theta(n^3).
\]

This is why one must correctly identify the term inside the sum before concluding Big-O.

## 14. Growth rate of power sums

For fixed `p≥0`:

\[
\boxed{\sum_{k=1}^{n}k^p=\Theta(n^{p+1}).}
\]

Intuition: there are `n` terms, each not exceeding `n^p`, so:

\[
\sum_{k=1}^{n}k^p\le n\cdot n^p=n^{p+1}.
\]

For `p≥0`, there are at least about `n/2` final terms no smaller than `(n/2)^p`, so the sum also has a lower bound proportional to `n^{p+1}` when `n` is sufficiently large. Both bounds give the Theta result.

Some cases:

| Sum | Growth rate |
|---|---|
| `Σ 1` | `Θ(n)` |
| `Σ k` | `Θ(n²)` |
| `Σ k²` | `Θ(n³)` |
| `Σ k³` | `Θ(n⁴)` |
| `Σ k^p` for fixed `p` | `Θ(n^(p+1))` |
| `Σ 1/k` | `Θ(log n)` |
| `Σ 1/k²` | `Θ(1)` |

For a geometric progression with fixed common ratio `r>1`:

\[
\sum_{k=0}^{n-1}r^k=\Theta(r^n).
\]

If `r=1`, the sum equals `n`; if `0<r<1`, the sum is bounded above by a constant as `n` grows. Therefore, geometric sums can grow faster than power sums.

## 15. Nested sums and pair counting

Some algorithms have two indices with the condition `i<j`. The total number of index pairs is:

\[
\sum_{i=1}^{n-1}(n-i)
= (n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2.
\]

This is also the number of ways to choose 2 elements from `n` elements:

\[
\binom n2=\frac{n(n-1)}2.
\]

For example, a loop iterating over all pairs of distinct indices with `i<j` has `Θ(n²)` processing steps, not exact `n²`. Summation bounds help count the number of pairs without simulating the loop.

With three loops iterating over `1≤i<j<k≤n`, the number of triples is:

\[
\binom n3=\frac{n(n-1)(n-2)}6,
\]

so it has order `Θ(n³)`.

## 16. How to choose the right formula

When encountering a sum, identify the term structure before applying a formula:

1. **Constant term:** use `Σ c = cn`.
2. **Linear index `ak+b`:** split the sum into `aΣk+bΣ1`.
3. **Power `k^p`:** use the power sum formula or derive using differences of powers.
4. **Arithmetic progression:** check whether the difference between consecutive terms is constant.
5. **Geometric progression:** check whether the ratio between consecutive terms is constant.
6. **Difference of two consecutive expressions:** try writing it in the form `a_k-a_{k+1}` to cancel terms.
7. **Number of index pairs or tuples:** determine the number of remaining choices after fixing the outer index.
8. **Sum of reciprocals:** check whether it can be decomposed into a harmonic sum, telescoping sum, or bounded by integrals.

After finding a formula, substitute small values like `n=1`, `n=2`, or `n=3` to check for off-by-one errors and summation bounds. Checking examples does not replace a proof, but often catches algebraic mistakes early.

## 17. Common mistakes

**Wrong summation bounds.** `Σ(k=1 to n) k` has `n` terms, whereas `Σ(k=0 to n) k` has `n+1` terms even though the first term is 0. One must count the number of indices accurately.

**Confusing the sum of squares with the square of the sum.** In general:

\[
\sum_{k=1}^{n}k^2\ne\left(\sum_{k=1}^{n}k\right)^2.
\]

Only the sum of cubes has the special identity `Σk³=(Σk)²`.

**Using the geometric progression formula when the common ratio is 1.** The formula has denominator `1-r`, so the case `r=1` must be handled separately.

**Forgetting remaining boundary terms in a telescoping sum.** Upon cancellation, the first and last terms usually remain. Write out a few terms to see the remaining parts clearly.

**Confusing iteration count with growth rate.** `Σk` equals `n(n+1)/2`, not `n`; two nested loops can produce a quadratic sum.

**Ignoring operations inside a loop.** If the loop body performs work whose cost depends on `i`, the total time must sum that cost, not just count the number of iterations.

**Applying summation formulas over real numbers without checking index domains.** The formulas in this lesson apply to suitable integer bounds; if the index starts at 0 or at an `m` different from 1, the bounds must be shifted.

## 18. Self-check

1. Compute `Σ(k=1 to 5) k`.
2. Compute `Σ(k=1 to 4) k²`.
3. Compute `Σ(k=1 to 4) k³` using the square of the sum of the first integers.
4. Prove that the sum of the first `n` odd numbers equals `n²`.
5. Compute `Σ(k=3 to 8) k` using prefix sums.
6. Compute `1+3+9+27+81` using the geometric progression formula.
7. Simplify `Σ(k=1 to n) 1/[k(k+1)]`.
8. An algorithm has an outer loop `i=1..n` and an inner loop `j=1..i`. What is the total number of inner body executions and what is its growth rate?
9. How many pairs `(i,j)` satisfy `1≤i<j≤n`?
10. What is the growth rate of the sum `Σ(k=1 to n) k^4`?

**Suggested answers:**

1. `5·6/2=15`.
2. `1+4+9+16=30`.
3. `(1+2+3+4)²=10²=100`.
4. Use `k²-(k-1)²=2k-1` then sum from 1 to `n`; the left-hand side telescopes to `n²`.
5. `8·9/2 - 2·3/2 = 36-3=33`.
6. `a=1`, `r=3`, `n=5`: `(1-3^5)/(1-3)=121`.
7. `Σ(1/k-1/(k+1))=1-1/(n+1)=n/(n+1)`.
8. `Σ(i=1 to n)i=n(n+1)/2`, which has growth rate `Θ(n²)`.
9. `C(n,2)=n(n-1)/2` pairs.
10. `Θ(n^5)` because a power sum of degree 4 has growth rate `p+1=5`.

## Conclusion

The power sum `Σ(k=1 to n)k^p` has concrete formulas for the initial degrees and grows as `Θ(n^(p+1))` for fixed `p`. Other important patterns include arithmetic sums, geometric sums, telescoping sums, and harmonic sums. Sigma notation along with linearity, index shifting, and range splitting rules help manipulate sums systematically. In algorithm analysis, recognizing the sum generated by loops is a key step to accurately counting operations and determining growth rates.
