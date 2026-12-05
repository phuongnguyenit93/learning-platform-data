# Asymptotic lower bounds with Big-Omega notation

In the **Computer Science Mathematical Foundations** module, function growth analysis helps describe the resources an algorithm requires as the input size increases. **Ω (Big-Omega)** notation expresses an asymptotic lower bound: from a sufficiently large size onward, the function under consideration is no smaller than a fixed positive multiple of the reference function. This notation helps answer questions such as "at least what rate does the running time grow?" or "at least how many operations can a problem force every algorithm to perform in the chosen model?".

## 1. Meaning of an asymptotic lower bound

Suppose `f(n)` describes the number of operations, running time, or memory usage in terms of input size `n`. We want to compare `f(n)` with a reference function `g(n)` as `n` grows larger.

Writing:

```text
f(n) ∈ Ω(g(n))
```

means that `f` has an asymptotic lower bound in terms of `g`: there exists a positive constant such that from a sufficiently large threshold onward, `f(n)` is always at least that constant times `g(n)`.

Key points:

- Only behavior when `n` is sufficiently large is considered; small initial values may not satisfy the inequality.
- The multiplier must be a positive constant, independent of `n`.
- `Ω(g(n))` describes a class of functions whose growth rate is no lower than `g(n)` in an asymptotic sense.
- A lower bound is not necessarily a tight bound; the actual function may grow much faster.

For example, `5n² + 3n + 7 ∈ Ω(n²)` because for all `n ≥ 1`, we have `5n² + 3n + 7 ≥ 5n²`. This function also belongs to `Ω(n)`, but `n²` describes a stronger lower bound.

## 2. Formal definition

Let `f` and `g` be real-valued functions defined on sufficiently large integers, typically `n ∈ ℕ`. Assume `g(n) > 0` from some threshold onward. We define:

```text
f(n) ∈ Ω(g(n))
```

if there exist constants `c > 0` and `n₀ ≥ 0` such that:

```text
f(n) ≥ c · g(n), với mọi n ≥ n₀
```

In algorithm analysis, `f` is typically a non-negative function such as operation count or memory, so we usually assume both `f` and `g` are non-negative from a sufficiently large threshold onward.

The three components in the definition have distinct roles:

- `c > 0`: fixed scaling factor.
- `n₀`: starting threshold from which the inequality must hold.
- `∀n ≥ n₀`: the inequality must hold for all sufficiently large input sizes, not just for a few values.

`c` and `n₀` may depend on the two functions `f`, `g`, but must not vary with `n`.

## 3. How to prove a function is in Ω

To prove `f(n) ∈ Ω(g(n))`, find two constants `c > 0`, `n₀` and prove the inequality:

```text
f(n) ≥ c · g(n)  với mọi n ≥ n₀
```

A common approach:

1. Write out `f(n)` and `g(n)` clearly.
2. Keep the components that help form a lower bound; for non-negative functions, one can drop non-negative terms to obtain a simpler inequality.
3. Choose an appropriate constant `c > 0`.
4. Determine the threshold `n₀` so that all auxiliary conditions hold.
5. Conclude by matching directly against the definition.

There is no need to find the largest `c` or the smallest `n₀`. Just one valid pair of constants suffices.

## 4. Examples of proving lower bounds

### 4.1. Quadratic polynomial

Consider:

```text
f(n) = 7n² + 4n + 9
g(n) = n²
```

For all `n ≥ 1`, we have `4n ≥ 0` and `9 ≥ 0`, therefore:

```text
f(n) = 7n² + 4n + 9 ≥ 7n²
```

Choose `c = 7`, `n₀ = 1`. By definition:

```text
7n² + 4n + 9 ∈ Ω(n²)
```

### 4.2. Linear function

Consider `f(n) = 5n + 3`. For `n ≥ 1`:

```text
5n + 3 ≥ 5n
```

Choose `c = 5`, `n₀ = 1`, which gives:

```text
5n + 3 ∈ Ω(n)
```

### 4.3. A quadratic function also has a linear lower bound

For `f(n) = n² + 100n`, we have `n² ≥ n` when `n ≥ 1`. Hence:

```text
n² + 100n ≥ n
```

Choose `c = 1`, `n₀ = 1`, which gives `f(n) ∈ Ω(n)`. However, `Ω(n²)` is a stronger lower bound and is also true because `f(n) ≥ n²` for all `n ≥ 1`.

This example reminds us that a function can belong to many different Ω classes. In algorithm analysis, we usually want to find a lower bound with the highest provable growth order.

### 4.4. Function with a logarithm

Consider:

```text
f(n) = n log₂ n + 4n
g(n) = n log₂ n
```

For `n ≥ 2`, `log₂ n > 0`, so `4n ≥ 0` and:

```text
f(n) ≥ n log₂ n
```

Choose `c = 1`, `n₀ = 2`. Hence `f(n) ∈ Ω(n log n)`. The base of the logarithm does not affect the growth order because changing the base only multiplies by a positive constant.

## 5. Proof using ratios

When `g(n) > 0` from some threshold onward, one can examine the ratio:

```text
f(n) / g(n)
```

If there exists a constant `c > 0` such that the ratio is always no smaller than `c` from some threshold onward, then `f(n) ∈ Ω(g(n))`.

A convenient criterion:

- If `lim inf_{n→∞} f(n)/g(n) > 0`, then `f ∈ Ω(g)`.
- If `f(n)/g(n) → L` with `0 < L < ∞`, then `f ∈ Θ(g)` and hence also belongs to `Ω(g)`.
- If `f(n)/g(n) → ∞`, then `f` grows faster than `g` in the sense `f ∈ ω(g)`, so it also belongs to `Ω(g)`.

Example:

```text
f(n) = 3n² + 2n
g(n) = n²

f(n)/g(n) = 3 + 2/n → 3
```

The limit equals `3`, so `f(n) ∈ Θ(n²)` and in particular `f(n) ∈ Ω(n²)`.

It is not mandatory to use limits for proofs. Direct inequalities are often shorter and clearer, especially for polynomial functions.

## 6. Distinguishing Ω, O, Θ, and ω

The notations are often used together:

| Notation | Meaning | Intuitive definition |
|---|---|---|
| `O(g(n))` | Asymptotic upper bound | `f(n)` does not exceed a fixed multiple of `g(n)` when `n` is sufficiently large |
| `Ω(g(n))` | Asymptotic lower bound | `f(n)` is no smaller than a fixed positive multiple of `g(n)` when `n` is sufficiently large |
| `Θ(g(n))` | Asymptotic tight bound | Has both upper bound `O(g)` and lower bound `Ω(g)` |
| `ω(g(n))` | Strict lower bound | `f(n)` is larger than every fixed multiple of `g(n)` when `n` is sufficiently large |

For functions that are non-negative from some threshold onward:

```text
f ∈ Θ(g)  ⇔  f ∈ O(g) và f ∈ Ω(g)
```

`Ω` does not mean "grows strictly faster". It only says that the function is no lower than a bound of the stated order. The notation `ω` is what expresses a strictly faster growth rate in the sense that the ratio approaches infinity.

Examples:

- `3n² + 2n ∈ Ω(n²)` and also belongs to `O(n²)`, so it belongs to `Θ(n²)`.
- `n² ∈ Ω(n)`, but does not belong to `Θ(n)`.
- `n ∈ Ω(n)` and `n ∈ O(n)`, so `n ∈ Θ(n)`.
- `n log n ∈ ω(n)` because `(n log n)/n = log n → ∞`.

## 7. Comparing growth orders

For sufficiently large `n` and fixed exponents `0 < a < b`, we have:

```text
n^b ∈ Ω(n^a)
```

Because `n^b / n^a = n^(b-a) ≥ 1` when `n ≥ 1`.

A commonly encountered growth order:

```text
1  ≺  log n  ≺  n^a  ≺  n^b  ≺  c^n  ≺  n!  ≺  n^n
```

with fixed `0 < a < b` and `c > 1`; the notation `≺` here indicates strictly smaller growth asymptotically.

For example, `2^n ∈ Ω(n^k)` for every fixed integer `k ≥ 0`. This does not mean `2^n` is infinite at a specific input; for each finite `n`, the value `2^n` is still finite.

For positive reference functions, if `g ∈ O(f)` then equivalently `f ∈ Ω(g)`. One can use this relationship to turn a known upper-bound proof into a lower-bound statement in the reverse direction.

## 8. Some manipulation rules for Ω

The following rules apply conveniently when the involved functions are non-negative from a sufficiently large threshold onward and the reference functions are positive:

### 8.1. Multiplying by a positive constant

If `f ∈ Ω(g)` and `a > 0` is a constant, then:

```text
a f ∈ Ω(g)  và  f ∈ Ω(a g)
```

Multiplying a function by a positive constant does not change its growth order.

### 8.2. Adding a non-negative function

If `f ∈ Ω(g)` and `h(n) ≥ 0` from some threshold onward, then:

```text
f + h ∈ Ω(g)
```

Because `f+h ≥ f ≥ c g` when `n` is sufficiently large.

### 8.3. Sum of two lower bounds

If `f ∈ Ω(g)` and `h ∈ Ω(k)`, with `f,h,g,k` eventually non-negative, then:

```text
f + h ∈ Ω(g + k)
```

Indeed, there exist `c₁,c₂ > 0` such that `f ≥ c₁g`, `h ≥ c₂k`. Choosing `c = min(c₁,c₂)`, we have:

```text
f + h ≥ c₁g + c₂k ≥ c(g + k)
```

### 8.4. Product of two lower bounds

If `f ∈ Ω(g)` and `h ∈ Ω(k)`, and the functions are eventually non-negative, then:

```text
f · h ∈ Ω(g · k)
```

Because from a sufficiently large threshold onward, `f ≥ c₁g` and `h ≥ c₂k`; multiplying two non-negative inequalities yields `fh ≥ c₁c₂gk`.

### 8.5. Maximum function

For two eventually non-negative functions:

```text
max(f, g) ∈ Ω(f)
max(f, g) ∈ Ω(g)
```

Since `max(f,g)` is always no smaller than each component function.

One must not apply these rules while ignoring sign conditions. Multiplying an inequality by a negative quantity can reverse its direction; therefore the eventual non-negativity assumption is very important.

## 9. Proving a statement is not in Ω

To refute `f ∈ Ω(g)`, one must show that there exists no pair of constants `c > 0`, `n₀` satisfying the definition.

A common method is to prove:

```text
f(n) / g(n) → 0
```

if `g(n) > 0` eventually. When the ratio approaches `0`, for any `c > 0`, there will be sufficiently large `n` such that `f(n) < c g(n)`, so no fixed positive lower bound can exist.

For example, `n ∉ Ω(n²)` because:

```text
n / n² = 1/n → 0
```

We can also prove directly by contradiction. Suppose there exist `c > 0`, `n₀` such that `n ≥ c n²` for all `n ≥ n₀`. For `n > 1/c`, this inequality is equivalent to `1 ≥ cn`, which cannot hold as `n` grows arbitrarily large.

Another example: `log n ∉ Ω(n)` because `(log n)/n → 0`.

## 10. Lower bounds of algorithms

Suppose `T_A(n)` is the number of operations of algorithm `A` on an input of size `n`. If:

```text
T_A(n) ∈ Ω(g(n))
```

then the cost of that algorithm has an asymptotic lower bound in terms of `g(n)` in the case being measured (best, worst, or average). One must clearly state the case type and cost model.

For example, if an algorithm traverses all `n` elements and performs at least one inspection operation per element, then the number of operations is at least `n`. Hence the running time belongs to `Ω(n)` in that operation-counting model.

### 10.1. Lower bound for an algorithm vs. lower bound for a problem

These are two different statements:

- **Lower bound of an algorithm:** proves that a specific algorithm requires at least `Ω(g(n))` operations under the chosen analysis.
- **Lower bound of a problem:** proves that every algorithm solving the problem in a specified computation model requires at least `Ω(g(n))` operations.

Proving that an existing algorithm requires `Ω(n²)` does not mean the problem itself must require `Ω(n²)`; there may exist another faster algorithm. To prove a lower bound for a problem, one must reason about all algorithms in the stated model.

### 10.2. Lower bound for finding the maximum element

In the comparison model, to find the maximum element of an array of `n` distinct elements, an algorithm must determine which element is larger than all remaining elements.

Every element except the maximum must lose at least one comparison. A single comparison can only prove that one element is not the maximum, so at least `n−1` comparisons are required.

Hence the number of comparisons in the worst case has the lower bound:

```text
T(n) ≥ n - 1
```

For `n ≥ 2`, `n−1 ≥ n/2`, so `T(n) ∈ Ω(n)`. This bound is a lower bound for the maximum-finding problem in the comparison model.

### 10.3. Lower bound for comparison-based sorting

Consider the problem of sorting `n` distinct keys using only comparisons. There are `n!` possible input orderings. A correct algorithm must distinguish all of these orderings, so the comparison decision tree must have at least `n!` leaves.

Since each comparison between two distinct keys has two outcomes (`<` or `>`), a binary decision tree of height `h` has at most `2^h` leaves. Therefore:

```text
2^h ≥ n!
h ≥ log₂(n!)
```

We have:

```text
log₂(n!) = Σ_{k=1}^{n} log₂ k
```

And because `log₂ x` is increasing on `x ≥ 1`:

```text
Σ_{k=1}^{n} log₂ k ≥ ∫₁ⁿ log₂ x dx
```

The integral on the right has growth order `n log n`, so `log₂(n!) ∈ Ω(n log n)`. It follows that every comparison-based sorting algorithm has a worst case requiring:

```text
Ω(n log n)
```

This is a lower bound in the comparison model; it does not claim that every sorting algorithm in every model must have that bound. For example, an algorithm exploiting a bounded integer key domain can use information outside comparisons to achieve a different running time.

## 11. A lower bound is not necessarily a tight bound

Suppose an algorithm has running time `T(n) = 4n² + 2n + 1`. We have:

```text
T(n) ∈ Ω(n)
T(n) ∈ Ω(n²)
T(n) ∈ Ω(1)
```

Among the bounds above, `Ω(n²)` is stronger because it describes a higher growth rate. Yet to describe the exact growth order of `T`, we also need an upper bound:

```text
T(n) ∈ Θ(n²)
```

Therefore, when reporting analysis results, one must distinguish an "at least Ω" statement from an "exact Θ" statement.

## 12. Common mistakes

1. **Reading Ω as an upper bound:** `O` is an upper bound, whereas `Ω` is a lower bound.
2. **Assuming Ω is always a tight bound:** a function can belong to `Ω(n)` even if it actually grows like `n²`.
3. **Choosing a constant that depends on `n`:** `c` must be a fixed positive constant.
4. **Checking only a few initial values:** the definition requires the inequality to hold for all `n ≥ n₀`.
5. **Ignoring the threshold `n₀`:** an asymptotic bound does not need to hold for all small inputs.
6. **Forgetting the positivity condition on the reference function:** the standard comparison definition assumes `g(n)>0` from some threshold onward.
7. **Using the product rule when functions can be negative:** multiplying inequalities preserves direction only when factors have appropriate signs.
8. **Confusing an algorithm lower bound with a problem lower bound:** analyzing one algorithm does not prove every algorithm has the same limit.
9. **Failing to state the computation model:** the lower bound for comparison sorting does not automatically apply to algorithms that can exploit key structure.
10. **Confusing Ω with ω:** `Ω` allows the same growth order; `ω` requires the ratio to grow without bound.

## 13. Process for solving Ω exercises

When you need to prove or use an asymptotic lower bound, do the following:

1. Identify the function `f(n)` to analyze and the reference function `g(n)`.
2. Check that `g(n)` is positive from a sufficiently large threshold onward; if using algebraic rules, check the signs of the involved functions as well.
3. Find a way to compare `f(n)` directly with `c g(n)` or examine the ratio `f(n)/g(n)`.
4. Choose specific `c > 0` and `n₀`.
5. Prove the inequality for all `n ≥ n₀`.
6. If proving non-membership in Ω, use contradiction or show the ratio approaches `0`.
7. If the problem concerns an algorithm, clearly state the analyzed case and cost model.
8. If concluding about the complexity of a problem, ensure the reasoning applies to all algorithms in that model.

## 14. Self-check

1. Which constants does the definition `f(n) ∈ Ω(g(n))` require? Answer: there exist `c>0`, `n₀` such that `f(n) ≥ c g(n)` for all `n ≥ n₀`.
2. Does `4n² + 3n + 1` belong to `Ω(n²)`? Yes; for `n≥1`, the function is no smaller than `4n²`.
3. Does `n` belong to `Ω(n²)`? No; the ratio `n/n²` approaches `0`.
4. If `f ∈ Ω(g)` and `f ∈ O(g)`, what do we conclude? `f ∈ Θ(g)`.
5. Does `Ω(g)` require the function to grow faster than `g`? No; the same order suffices, and a lower bound need not be tight.
6. Why is the lower bound for comparison-based sorting `Ω(n log n)`? The decision tree needs at least `n!` leaves, so its height is at least `log₂(n!) = Ω(n log n)`.
7. Does proving a specific algorithm is `Ω(n²)` prove the problem must require `Ω(n²)`? No; a lower bound applying to all algorithms in the model is needed.
8. What distinguishes `Ω(g)` from `ω(g)`? `Ω` allows the ratio to be bounded below by a positive constant; `ω` requires the ratio to approach infinity.

Ω notation provides a precise language for talking about minimum cost asymptotically. When using it, clearly specify the measured function, reference function, constant, and threshold; in algorithm analysis, state both the measured case and the computation model. In doing so, a lower bound becomes a verifiable argument rather than merely a remark that an algorithm "must take at least this much time".
