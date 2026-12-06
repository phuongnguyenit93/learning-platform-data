# Proof by contrapositive

Proof by contrapositive is a method of proving an implication by proving a proposition equivalent to it. Instead of starting from hypothesis `P` and trying to deduce conclusion `Q`, we assume `Q` is false and prove that `P` must also be false. In classical propositional logic, the two statements `P → Q` and `¬Q → ¬P` are equivalent, so proving the second statement is sufficient to conclude that the original statement is true.

This method is especially useful when negating the conclusion produces a condition easier to work with than the original conclusion. In discrete mathematics and computer science, we often use the contrapositive to prove properties of integers, divisibility relations, bounds on data structures, or propositions about inputs and outputs of algorithms.

## 1. Logical basis of the contrapositive

Let `P` and `Q` be two propositions. The implication `P → Q` is false only when `P` is true and `Q` is false. Its contrapositive is:

\[
\neg Q\rightarrow\neg P.
\]

The contrapositive is also false only when `¬Q` is true and `¬P` is false, that is, when `Q` is false and `P` is true. This is the exact case that makes `P → Q` false. Because the two propositions are false under the same truth-value assignment, they have the same truth table:

| `P` | `Q` | `P → Q` | `¬Q` | `¬P` | `¬Q → ¬P` |
|---|---|---|---|---|---|
| True | True | True | False | False | True |
| True | False | False | True | False | False |
| False | True | True | False | True | True |
| False | False | True | True | True | True |

Therefore, in classical logic:

\[
\boxed{P\rightarrow Q\ \equiv\ \neg Q\rightarrow\neg P}
\]

The symbol `≡` denotes logical equivalence: the two propositions have the same truth value under every assignment to their component propositions. The contrapositive is not a guess or a trick of manipulation; it is a consequence of the definition of implication.

## 2. Structure of a contrapositive proof

To prove `P → Q` by contrapositive, we carry out four steps:

1. Clearly identify the hypothesis `P` and the conclusion `Q`.
2. Write the negation of the conclusion as `¬Q`.
3. Assume `¬Q` is true and use definitions, domain hypotheses, or known theorems to deduce `¬P`.
4. Conclude that `¬Q → ¬P` is true; since this proposition is equivalent to `P → Q`, the proposition to be proved is also true.

It can be presented concisely following the template:

```text
Mục tiêu: P -> Q.

Chứng minh phản đảo:
  Giả sử Q sai (¬Q).
  Từ giả sử và các định nghĩa, suy ra P sai (¬P).
  Vậy ¬Q -> ¬P đúng.

Do P -> Q tương đương với ¬Q -> ¬P,
ta có điều phải chứng minh.
```

The important point is to negate the conclusion accurately, and then prove the negation of the premise. If we only prove a statement that looks somewhat similar to `¬Q → ¬P`, we have not completed the argument.

## 3. Arithmetic example: even square implies even number

**Proposition:** For every integer `n`, if `n²` is even, then `n` is even.

Let:

- `P`: `n²` is even.
- `Q`: `n` is even.

We need to prove `P → Q`. The contrapositive is: if `n` is not even, then `n²` is not even. Since `n` is an integer, `n` not even means `n` is odd.

Assume `n` is odd. By the definition of an odd number, there exists an integer `k` such that:

\[
n=2k+1.
\]

Squaring both sides:

\[
\begin{aligned}
n^2&=(2k+1)^2\\
   &=4k^2+4k+1\\
   &=2(2k^2+2k)+1.
\end{aligned}
\]

Since `2k² + 2k` is an integer, `n²` has the form `2m + 1` with `m` an integer. Thus `n²` is odd, meaning it is not even. We have proved `¬Q → ¬P`.

By the equivalence between an implication and its contrapositive, it follows that:

\[
\forall n\in\mathbb{Z},\quad n^2\text{ even}\rightarrow n\text{ even}.
\]

In this example, working with the hypothesis "`n` is odd" immediately gives us the form `2k+1`, from which expanding the square is very convenient.

## 4. Divisibility example: if a product is divisible by a prime then a factor is divisible

**Proposition:** For a prime number `p` and integers `a`, `b`, if `p` divides the product `ab`, then `p` divides `a` or `p` divides `b`.

The notation `p | ab` means there exists an integer `k` such that `ab = pk`. The conclusion is `p | a ∨ p | b`.

Let:

- `P`: `p | ab`.
- `Q`: `p | a ∨ p | b`.

The contrapositive of the proposition is:

\[
\neg(p\mid a\lor p\mid b)\rightarrow\neg(p\mid ab).
\]

By De Morgan's law, the contrapositive hypothesis is equivalent to `p ∤ a` and `p ∤ b`. Since `p` is prime, if `p` does not divide `a` then `a` has a modular inverse modulo `p`; similarly, `b` also has a modular inverse modulo `p`. The product of two invertible elements modulo `p` remains invertible, so it cannot be congruent to 0 modulo `p`. Therefore `p ∤ ab`.

We have proved the contrapositive, so the original proposition is true. This example shows that the contrapositive can be combined with properties of a mathematical structure such as modular arithmetic.

## 5. Computer science example: non-negative sum

Consider a finite array of real numbers `a[0], a[1], ..., a[n-1]`. The proposition to be proved is:

> If every element of the array is non-negative, then the sum of the elements is non-negative.

Written in predicate logic, with `n ≥ 0`:

\[
P:\quad\forall i\;(0\le i<n\rightarrow a_i\ge 0)
\]

\[
Q:\quad\sum_{i=0}^{n-1}a_i\ge 0.
\]

We need to prove `P → Q`. The contrapositive is:

\[
\sum_{i=0}^{n-1}a_i<0
\quad\rightarrow\quad
\exists i\;(0\le i<n\land a_i<0).
\]

Assume the sum is less than 0. If all elements were non-negative, their finite sum would have to be non-negative, contradicting the assumption. Therefore there must be at least one negative element. This is precisely `¬P`.

This reasoning helps explain a check in a program: if we compute the sum of a finite sequence and obtain a negative result, we know for certain that at least one input element is negative. When using `double`, the example below assumes the elements are all finite and not `NaN`; machine floating-point addition can round or overflow, so one must clearly state the data domain and arithmetic properties that the program relies on.

```java
static boolean allNonNegative(double[] values) {
    for (double value : values) {
        if (!Double.isFinite(value) || value < 0) {
            return false;
        }
    }
    return true;
}

static double sum(double[] values) {
    double total = 0.0;
    for (double value : values) {
        total += value;
    }
    return total;
}
```

The mathematical proposition assumes exact addition on real numbers. In a program using `double`, floating-point rounding error can affect results near 0; with bounded integer types, overflow can also change the sign of the sum. Therefore, when translating a proof into source code, assumptions about the value domain and representation must be stated.

## 6. Contrapositive with quantified propositions

In many problems, the proposition to be proved has the general form:

\[
\forall x\in D,\quad P(x)\rightarrow Q(x).
\]

We can prove this by contrapositive element by element:

\[
\forall x\in D,\quad \neg Q(x)\rightarrow\neg P(x).
\]

The procedure is to take an arbitrary `x` in the domain `D`, assume `Q(x)` is false, and deduce that `P(x)` is false. Because `x` was chosen arbitrarily, the result holds for every element in `D`.

For example, the proposition "for every integer `n`, if `n` is divisible by 6 then `n` is divisible by 3" has the contrapositive: "for every integer `n`, if `n` is not divisible by 3 then `n` is not divisible by 6". When proving, we take an arbitrary `n` and use the definition of divisibility to reason.

For propositions with multiple quantifiers, the entire conclusion must be negated accurately. For example:

\[
\neg\forall x\,P(x)\equiv\exists x\,\neg P(x),
\]

and

\[
\neg\exists y\,Q(y)\equiv\forall y\,\neg Q(y).
\]

One must not replace `¬∀x P(x)` with `∀x ¬P(x)`: the first sentence says there is at least one counterexample; the second says no element has that property. The two meanings are different.

## 7. How does contrapositive differ from proof by contradiction?

The two methods are closely related, but the goal of the argument must be distinguished.

| Method | How to start | What must be reached |
|---|---|---|
| Direct proof of `P → Q` | Assume `P` is true | Deduce `Q` |
| Proof by contrapositive | Assume `¬Q` is true | Deduce `¬P` |
| Proof by contradiction for `P → Q` | Assume `P` and `¬Q` are both true | Deduce a contradiction |

In a proof by contrapositive, the intermediate goal is an equivalent implication `¬Q → ¬P`. In a proof by contradiction for `P → Q`, we simultaneously assume the premise is true and the conclusion is false, then prove that this combination cannot occur.

In classical logic, the following two presentations can lead to the same chain of reasoning: assume `¬Q`; to prove `¬P`, further assume `P` and deduce a contradiction. Then conclude `¬P`, which completes the contrapositive. Even so, calling the method by the right name helps the reader see clearly which goal is being proved.

## 8. When should proof by contrapositive be used?

The contrapositive is often convenient when:

- Negating the conclusion creates a form easier to use than the original conclusion, such as "not even" being equivalent to "odd" on integers.
- Assuming the conclusion is false helps exploit a definition, such as non-divisibility, non-existence, or having no element satisfying a condition.
- The negated premise has a structure easier to prove than the original premise.
- The problem has a known theorem in contrapositive form or that can be applied directly when the conclusion is known not to occur.

It is not necessary to use the contrapositive for every implication. If `Q` can be deduced immediately from `P` using definitions or simple manipulations, a direct proof is usually shorter and easier to read. Choose the proof approach that makes the relationship between hypotheses and conclusion clearest.

## 9. Common mistakes

**Negating the conclusion incorrectly.** If `Q` is "`a > 0`", the negation must be `a ≤ 0`, not `a < 0`. If `Q` is "`A` and `B`", the negation is "not `A` or not `B`".

**Mistakenly proving the converse.** From `P → Q`, the contrapositive is `¬Q → ¬P`; the converse `Q → P` is not equivalent in general. Swapping without negating is a logical error.

**Failing to prove the negation of the premise.** Assuming `¬Q` and merely making a remark related to `P` is not enough. One must clearly deduce `¬P`.

**Omitting the domain.** "Not even implies odd" holds for integers, but not every numeric domain is partitioned into even and odd. Every proof must state the correct domain of the variables.

**Using hidden assumptions.** When using theorems about prime numbers, order properties, or operations, ensure the conditions of the theorem are satisfied.

**Ignoring representation limits when applying to programs.** A proof on mathematical integers or real numbers does not automatically prove that operations in `int` or `double` yield the same result. Overflow, rounding, and the input domain must be considered.

## 10. Checklist for a contrapositive proof

After finishing writing, check:

1. Is the original proposition written accurately in the form `P → Q`?
2. Is the negation `¬Q` truly the full negation of the conclusion?
3. Have the assumptions about the domain and applicability conditions been stated?
4. From `¬Q`, does each reasoning step lead to `¬P`?
5. Is a conclusion equivalent to what is being proved used circularly?
6. Does the conclusion state clearly why `¬Q → ¬P` implies `P → Q`?
7. If translated to a program, do the data types and operations preserve the mathematical assumptions?

A good proof must show the reader clearly which hypothesis is used at each step, rather than only giving the final conclusion.

## 11. Self-check

1. Write the contrapositive of the proposition: "If `n` is divisible by 10, then `n` is divisible by 5", where `n` is an integer.
2. Prove by contrapositive: if `n²` is odd, then `n` is odd.
3. Negate the proposition "Every element in the array is non-negative" using predicate logic.
4. If the sum of a finite sequence of real numbers is negative, what can be concluded about the elements of the sequence? Present it via contrapositive.
5. Distinguish the goal of a proof by contrapositive and a proof by contradiction for a proposition `P → Q`.
6. Why is it necessary to state the domain when proving "not even implies odd"?
7. When implementing addition with a bounded integer type, which assumption must be checked before using the proof about non-negative sums?

**Suggested answers:**

1. If `n` is not divisible by 5, then `n` is not divisible by 10.
2. Assume `n` is even, write `n = 2k`. Then `n² = 4k² = 2(2k²)` is even. This is the contrapositive of the proposition to be proved.
3. There exists at least one valid index `i` such that `a[i] < 0`.
4. At least one element must be negative; if every element were non-negative, their sum could not be negative.
5. Contrapositive assumes `¬Q` and deduces `¬P`; contradiction assumes both `P` and `¬Q`, then deduces a contradiction.
6. Because parity is defined for integers; on the domain of real numbers, that statement does not have the same meaning.
7. One must ensure intermediate sums do not overflow and that the executed operations preserve the order relation and signs of the values.

## Conclusion

Proof by contrapositive is based on the logical equivalence of `P → Q` and `¬Q → ¬P`. The method requires negating the conclusion, assuming that negation is true, and deducing the negation of the premise. It is useful when the contrapositive hypothesis is easier to exploit than the original hypothesis, especially in proofs about integers, divisibility, data structures, and algorithm properties. To prove rigorously, one must determine the domain correctly, negate accurately, present each step of reasoning, and check assumptions when transferring mathematical results to programs.
