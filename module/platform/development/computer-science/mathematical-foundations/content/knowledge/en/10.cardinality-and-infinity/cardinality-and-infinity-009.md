# Infinity vs. arbitrarily large finite sets

In the **Computer Science Mathematical Foundations** module, set cardinality helps measure the number of elements in a data domain, while the concept of infinity helps describe domains that cannot be counted out by any finite natural number. A set with trillions of trillions of elements is still finite if its number of elements is a definite natural number. Conversely, the set of natural numbers is infinite because there exists no natural number that can count all elements of the set. This distinction is important when modeling state spaces, input domains, and algorithm limits.

## 1. Cardinality of a set

The **cardinality** of a set `A`, denoted `|A|`, is the number of elements in that set when the set is finite. Example:

```text
A = {a, b, c}
|A| = 3
```

Two finite sets have the same cardinality if each element of one set can be paired with exactly one element of the other without leaving any element out. That pairing is a **bijection**: a function that is both injective (does not map two different elements to the same element) and surjective (every element in the target set is mapped to).

For example, `A = {a, b, c}` and `B = {10, 20, 30}` have the same cardinality because there is a bijection:

```text
a ↔ 10
b ↔ 20
c ↔ 30
```

For finite sets, cardinality is always a non-negative integer. The empty set has cardinality `0`; a set with exactly `n` elements has cardinality `n`.

## 2. A very large finite set is still finite

A set is **finite** if there exists a natural number `n` such that the set can be paired one-to-one with `{0, 1, ..., n - 1}`. If one can count the elements and stop after exactly `n` steps for a fixed `n`, that set is finite.

Example:

- The set of all PIN codes consisting of exactly 6 digits has `10^6` elements if leading `0`s are allowed.
- The set of all binary strings of length `100` has `2^100` elements.
- The set of all configurations of a grid with `100` cells, each cell having only two states, has `2^100` configurations.

These numbers are extremely large, yet each number is still a finite natural number. There is a concrete value bounding the number of elements and mathematically, we can number all elements from `0` to `n - 1`.

The key point is not how large the set is or whether a computer has enough time to traverse it all. The question is whether there exists a finite natural number `n` that counts every element of the set exactly.

### 2.1. There is no largest natural number

For every natural number `n`, the number `n + 1` is still a natural number and is greater than `n`. Therefore there is no largest natural number:

```text
∀n ∈ ℕ, ∃m ∈ ℕ sao cho m > n
```

This does not mean a specific number like `10^100` is infinite. It only says that no matter how large a finite number we choose, we can always find a finite natural number larger than it.

## 3. When is a set infinite?

A set is **infinite** if it is not finite. In other words, there exists no finite natural number `n` that can count all elements of the set.

The basic example is the set of natural numbers:

```text
ℕ = {0, 1, 2, 3, ...}
```

For any `n`, the set `ℕ` still has the element `n + 1` not included in the list `0` through `n`. There is no endpoint to counting.

The following sets are also infinite:

- `ℤ`: the set of negative integers, `0`, and positive integers.
- `ℚ`: the set of rational numbers.
- `ℝ`: the set of real numbers.
- The set of all finite strings over an alphabet with at least two symbols.

The three sets `ℕ`, `ℤ`, `ℚ` are all countably infinite; the set `ℝ` is uncountably infinite. The next section explains the difference between these two types of infinity.

## 4. Recognizing infinity by reasoning

To prove a set is infinite, we often assume the set is finite and derive a contradiction, or construct a way showing there is always a new element.

### 4.1. Proving the set of natural numbers is infinite

Suppose `ℕ` is finite. Then there must exist a largest natural number `m`. But `m + 1` also belongs to `ℕ` and is greater than `m`, contradicting the assumption that `m` is the largest. Hence `ℕ` is infinite.

### 4.2. Infinite subsets

If `A` is an infinite set and `A ⊆ B`, then `B` is also infinite. Indeed, if `B` were finite then every subset of `B` would be finite; in that case `A` would have to be finite, contradicting the assumption.

For example, the set of non-negative even numbers is a subset of `ℕ` and has infinitely many elements, so the set of natural numbers is also infinite.

### 4.3. Finite unions of finite sets

A union of finitely many finite sets is always finite. If `A` has `m` elements and `B` has `n` elements then:

```text
|A ∪ B| ≤ m + n
```

Equality holds when `A` and `B` are disjoint. If the two sets share common elements, the union has fewer elements than the sum of the two cardinalities. Extending by induction, the union of `k` finite sets remains finite when `k` is finite.

Conversely, the union of an infinite family of finite sets can be infinite. For example:

```text
A_n = {n}, với n ∈ ℕ
⋃_{n∈ℕ} A_n = ℕ
```

Each `A_n` has only one element, yet the union of infinitely many singleton sets is the infinite set of natural numbers.

## 5. Countably infinite vs. uncountably infinite

Not every infinite set has the same cardinality. To compare the cardinalities of infinite sets, we use bijections.

**Countably infinite**: a set that can be placed in a bijection with `ℕ`. One can imagine the elements being listed as a list:

```text
a₀, a₁, a₂, a₃, ...
```

Each element appears at some finite position in the list.

**Uncountable**: no bijection exists between that set and `ℕ`; it is impossible to list all elements in a natural-number-indexed list without leaving any out.

### 5.1. Natural numbers and even numbers have the same cardinality

The set of non-negative even numbers:

```text
E = {0, 2, 4, 6, ...}
```

is a proper subset of `ℕ`, yet has a bijection with `ℕ` via the function:

```text
f: ℕ → E
f(n) = 2n
```

This function is injective because `2a = 2b` implies `a = b`; surjective because every non-negative even number has the form `2n`. Hence `ℕ` and `E` have the same cardinality, commonly denoted `ℵ₀` (aleph-null).

This is an important difference between finite sets and infinite sets. For finite sets, a proper subset always has fewer elements than the original set. For infinite sets, a proper subset can still have the same cardinality as the original set.

### 5.2. Integers are also countable

The integers can be listed in order:

```text
0, 1, -1, 2, -2, 3, -3, ...
```

Each integer appears at a finite position, so `ℤ` is countable. Even though `ℤ` contains both negative and positive numbers, it still has the same cardinality as `ℕ`.

### 5.3. Real numbers are uncountable

The set of real numbers `ℝ` is uncountable. A famous proof is Cantor's diagonal argument on the real numbers in the interval `(0, 1)`.

Suppose all real numbers in that interval could be listed:

```text
r₁ = 0.a₁₁a₁₂a₁₃...
r₂ = 0.a₂₁a₂₂a₂₃...
r₃ = 0.a₃₁a₃₂a₃₃...
...
```

We construct a number `r = 0.b₁b₂b₃...` such that the digit `bₙ` differs from the `n`-th digit of `rₙ` (choosing a digit-generation rule that avoids dual decimal representations like `0.4999... = 0.5000...`). Then `r` differs from `r₁` in the first digit, differs from `r₂` in the second digit, and in general differs from `rₙ` in the `n`-th digit. Therefore `r` is not in the list, contradicting the assumption that the list contains every real number in `(0, 1)`. Hence the interval `(0, 1)`, and consequently `ℝ`, is uncountable.

Thus there are at least two different levels of infinite cardinality: countably infinite and uncountably infinite.

## 6. Potential infinity and actual infinity

In some problems, one must distinguish two ways of speaking about infinity:

- **Potential infinity:** a process that can continue without a predetermined final step. For example, for each natural number `n`, we can always produce `n + 1`.
- **Actual infinity:** viewing an entire infinite set as a completed mathematical object, such as the set `ℕ` containing all natural numbers.

In modern mathematics, sets like `ℕ`, `ℤ`, and `ℝ` are studied as completed objects. In programming, we usually generate only finitely many elements at any given time, even though the generation rule may continue without bound.

For example, a `while` loop whose condition never becomes false can run infinitely. At any moment of execution, only finitely many steps have occurred; “infinite” describes the absence of a finite termination point.

## 7. Infinity is not a very large real number

The symbol `∞` is often used to represent the notion of infinity or unbounded growth behavior, yet `∞` is not an ordinary real number. One cannot replace `∞` with a very large number and then apply all algebraic rules of real numbers.

Example:

- For every finite real number `M`, there is still a real number `M + 1` greater than `M`.
- No finite real number equals `∞`.
- The expression `∞ - ∞` is not defined like real-number subtraction; in limits, this form is an indeterminate form requiring further analysis.

In analysis, the notation `x → ∞` usually means `x` grows beyond every finite bound, not that `x` approaches a real number named infinity.

Example:

```text
lim_{n→∞} 1/n = 0
```

The meaning is that for every `ε > 0`, one can choose a natural number `N` such that for `n ≥ N` we have `1/n < ε`. Each `n` remains finite; the limit describes behavior as `n` grows without bound.

## 8. Arbitrarily large finite sets in computer science

In computer science, many search spaces have sizes that grow very quickly with the input. This easily leads to mistakenly calling them infinite, even though mathematically they remain finite.

### 8.1. Bit spaces

A bit string of length `n` has exactly:

```text
2^n
```

distinct possibilities, because each position has two independent choices. For `n = 128`, the space has `2^128` strings. This is a finite yet enormous number.

For each finite `n`, the set of bit strings of length `n` is finite. The set of all bit strings of finite length, however, is countably infinite:

```text
{ε} ∪ {0, 1} ∪ {00, 01, 10, 11} ∪ ...
```

`ε` is the empty string. We can list strings by increasing length and lexicographical order within each length, so the entire set of finite strings over a finite alphabet is countable.

Conversely, the set of all infinite bit strings is uncountable; it corresponds to infinite sequences of two choices and can be proved via the diagonal argument.

### 8.2. State spaces

A system with `n` Boolean variables has at most `2^n` states. For any finite `n`, that state space is finite. However, the number of states can be so large that exhaustive traversal is infeasible.

This is the phenomenon of **state-space explosion**: the difficulty comes from the very rapid growth rate of a finite space, not because that space is infinite.

For example, adding one independent Boolean variable doubles the number of states. Increasing from `n` to `n + 1` variables increases the number of states from `2^n` to `2^(n+1) = 2 × 2^n`.

### 8.3. Algorithm complexity

Complexity analysis usually considers a family of inputs of size `n`. Each specific input has finite length, yet `n` is allowed to grow arbitrarily in the mathematical model.

- `O(n)`: the number of operations grows linearly with input size.
- `O(2^n)`: the number of operations grows exponentially; even for moderate `n` it can already be huge.
- An algorithm may fail to terminate on some inputs; that is the halting problem, which differs from an input set having infinite cardinality.

One should not say an `O(2^n)` algorithm “runs infinitely.” For each finite `n`, the bound `2^n` remains finite; the algorithm may simply be too slow to execute within practical resource limits.

## 9. Limits of computers and mathematical models

Physical computers have finite memory, time, and numeric types. A fixed-width integer type only represents a finite set of values, even if the largest value can be very large.

For example, a 64-bit signed integer in two's complement representation has the range:

```text
-2^63 đến 2^63 - 1
```

This range has exactly `2^64` values and is finite. If an operation exceeds the range, the program may overflow, report an error, or produce a result according to language and data-type rules.

In algorithm theory, we often model integers of unbounded magnitude or expandable memory to study general behavior. This is a useful abstract model, not a claim that a physical computer actually has infinite memory.

One should also distinguish:

- **Value domain of a data type:** can be finite, such as 32-bit integers.
- **Mathematical domain of a variable:** can be `ℤ` or `ℕ`, infinite.
- **Set of values used by an actual execution:** always bounded by time, memory, and the execution environment.

## 10. Comparing very large finite vs. infinite

| Criterion | Very large finite | Infinite |
|---|---|---|
| Cardinality | A definite natural number `n` | Not equal to any finite natural number |
| Is there a last element in a suitable enumeration? | Can be numbered from `0` to `n - 1` | No last element in a bijective enumeration with `ℕ` |
| Can there still be elements outside any finite list? | Possibly if the list has not finished; not once fully listed | Always elements outside every finite list |
| Example | All bit strings of length 128 | Set of all finite bit strings |
| Computational difficulty | May lack resources to exhaustively traverse | Cannot be exhaustively traversed by a finite process |

Note: a countably infinite set can be enumerated according to `ℕ`, yet that list cannot be completed in finitely many steps. An uncountably infinite set cannot even be completely listed by natural number indexing.

## 11. Common mistakes

1. **Calling a very large number infinite:** `10^100`, `2^1000`, or the largest integer of a machine type are all finite.
2. **Confusing having no upper bound with an infinite value:** the fact that for every `n` there is `n + 1` does not turn any specific `n` into infinity.
3. **Assuming all infinite sets have the same cardinality:** `ℕ` is countable, whereas `ℝ` is uncountable.
4. **Assuming a proper subset always has fewer elements:** this holds for finite sets, yet does not hold for infinite sets; `2ℕ` is a proper subset of `ℕ` and has the same cardinality.
5. **Treating `∞` as a real number:** this symbol represents infinite behavior or the concept of infinity, not an element of `ℝ`.
6. **Confusing fast growth with infinity:** `2^n` is very large when `n` is large, yet finite for each finite `n`.
7. **Confusing an infinite input domain with an infinite input:** an algorithm may accept all finite strings; the set of all inputs is infinite, yet each specific string remains finite.
8. **Ignoring the computation model:** real machines have finite resources, whereas theoretical models may assume unbounded number domains or memory.

## 12. Self-check

1. Is a set with `2^500` elements finite or infinite? Answer: finite, because `2^500` is a definite natural number.
2. Why is the set of natural numbers infinite? Because for every natural number `n`, the number `n + 1` still belongs to the set and is greater than `n`.
3. Do `ℕ` and the set of non-negative even numbers have the same cardinality? Yes, via the bijection `f(n) = 2n`.
4. Is the set of real numbers in `(0, 1)` countable? No; Cantor's diagonal argument proves it cannot be completely listed.
5. How many states does the state space of `n` Boolean variables have? `2^n`, finite when `n` is finite.
6. Why does `O(2^n)` not mean the algorithm runs infinitely? Because for each input of finite size `n`, the bound `2^n` remains finite.
7. Is `∞ - ∞` a valid real-number subtraction? No; it is an indeterminate form in the context of limits.
8. Does a 64-bit integer type have a finite or infinite domain? Finite, having exactly `2^64` values under a 64-bit representation.

Distinguish very large finite sets from infinite sets by asking about cardinality, not by an impression of magnitude. A finite number may far exceed practical processing capacity, yet still have an exact counting value. Infinite sets cannot be counted out by any finite natural number; understanding this difference clearly helps model data domains, analyze algorithms, and read cardinality arguments accurately.