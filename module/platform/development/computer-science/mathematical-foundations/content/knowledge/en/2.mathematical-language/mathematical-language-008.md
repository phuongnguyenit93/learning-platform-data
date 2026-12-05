# Necessary, sufficient, and necessary-and-sufficient conditions

In the **Computer Science Mathematical Foundations** module, logic and proof methods help us describe precisely when a conclusion is guaranteed from hypotheses. Necessary conditions, sufficient conditions, and necessary-and-sufficient conditions are ways of expressing that relationship. They appear in mathematical theorems, program specifications, input data validation, and algorithm correctness proofs.

## 1. Propositions and implication

Suppose `P` and `Q` are two propositions considered over the same domain of objects and the same background assumptions. Each proposition has one of two truth values: true or false. The notation:

```text
P ⇒ Q
```

is read as “if P then Q” or “P implies Q”. This proposition asserts that whenever `P` is true, `Q` is also true. It is false only in the case where `P` is true while `Q` is false.

| `P` | `Q` | `P ⇒ Q` |
|---|---|---|
| True | True | True |
| True | False | False |
| False | True | True |
| False | False | True |

When `P` is false, the implication is still considered true because there is no case where `P` is true and `Q` is false. This is the standard logical convention, keeping inference rules consistent.

For example, consider integers `n` and two propositions:

- `P`: `n` is divisible by `4`.
- `Q`: `n` is even.

We have `P ⇒ Q`, because every integer divisible by `4` is divisible by `2`. However, `Q ⇒ P` does not hold: `n = 6` is even but not divisible by `4`.

## 2. Sufficient condition

`P` is a **sufficient condition** for `Q` to hold when:

```text
P ⇒ Q
```

In other words, `P` being true is enough for us to conclude that `Q` is true. `P` guarantees `Q`, though `Q` can still be true for other reasons even when `P` is false.

In the example above, “`n` is divisible by `4`” is a sufficient condition for “`n` is even”. Knowing that `n` is divisible by `4`, we need no additional hypothesis to deduce that `n` is even.

A sufficient condition is not necessarily the only condition. For instance, for an integer `n`, each of the following conditions is sufficient to conclude that `n` is even:

- `n` is divisible by `4`.
- `n` is divisible by `6`.
- `n = 2k` for some integer `k`.

All three conditions lead to the same conclusion, yet they are not the same proposition.

## 3. Necessary condition

`P` is a **necessary condition** for `Q` to hold when:

```text
Q ⇒ P
```

This means: if `Q` is true, then `P` must be true. `Q` cannot hold when `P` is false. However, knowing only that `P` is true is not enough to conclude that `Q` is true.

For the two divisibility propositions above, “`n` is even” is a necessary condition for “`n` is divisible by `4`”. Every number divisible by `4` is even. Yet `n` being even is not sufficient to conclude `n` is divisible by `4`, since `n = 6` is a counterexample.

A condition can be necessary without being sufficient. For example, for an integer to be divisible by `6`, it must be divisible by `3`; however, being divisible by `3` is not sufficient for being divisible by `6` (consider `n = 9`).

## 4. Necessary and sufficient condition

`P` is a **necessary and sufficient condition** for `Q` to hold when both implication directions hold:

```text
P ⇔ Q

P ⇔ Q  nghĩa là  (P ⇒ Q) và (Q ⇒ P)
```

The symbol `⇔` is read as “if and only if”. In that case:

- `P` is a sufficient condition for `Q`.
- `P` is also a necessary condition for `Q`.
- `Q` is also a necessary and sufficient condition for `P`.

For example, for every integer `n`, we have:

```text
n là số chẵn  ⇔  tồn tại k ∈ ℤ sao cho n = 2k
```

Left-to-right direction: if `n` is even, then by definition there is an integer `k` such that `n = 2k`. Right-to-left direction: if `n = 2k` with `k` an integer, then `n` is divisible by `2`, so `n` is even. Both directions hold, so this is a necessary and sufficient condition.

Another example: for an integer `n`, `n` is divisible by `6` if and only if `n` is divisible by `2` and simultaneously divisible by `3`. Together, the two requirements are both necessary and sufficient to characterize divisibility by `6`.

## 5. Reading verbal phrasing accurately

Natural language can cause us to reverse the direction of implication. Convert prose into symbols before reasoning:

| Phrasing | Notation | Meaning |
|---|---|---|
| If `P` then `Q` | `P ⇒ Q` | `P` is sufficient for `Q`; `Q` is necessary for `P` |
| `Q` if `P` | `P ⇒ Q` | `P` is a sufficient condition for `Q` |
| `Q` only if `P` | `Q ⇒ P` | `P` is a necessary condition for `Q` |
| `P` is a necessary condition for `Q` | `Q ⇒ P` | Having `Q` requires having `P` |
| `P` is a sufficient condition for `Q` | `P ⇒ Q` | Having `P` guarantees having `Q` |
| `P` if and only if `Q` | `P ⇔ Q` | Both implication directions hold |

Examples with an integer `n`:

- “If `n` is divisible by `4` then `n` is even” means `4 | n ⇒ 2 | n`.
- “`n` is even only if `n` is divisible by `2`” means `n` is even `⇒ 2 | n`.
- “`n` is divisible by `4` if and only if `n = 4k` for some integer `k`” expresses two equivalent conditions by the definition of divisibility.

In particular, the phrase “`Q` only if `P`” must be understood as `Q ⇒ P`. `P` is a mandatory condition for `Q`, whereas `P` by itself is not sufficient to conclude `Q`.

## 6. Converse, inverse, and contrapositive

For the implication `P ⇒ Q`, there are three related forms to distinguish:

| Form | Expression | Relationship to `P ⇒ Q` |
|---|---|---|
| Original statement | `P ⇒ Q` | The proposition under consideration |
| Converse | `Q ⇒ P` | Not necessarily equivalent to the original statement |
| Inverse | `¬P ⇒ ¬Q` | Not necessarily equivalent to the original statement |
| Contrapositive | `¬Q ⇒ ¬P` | Always equivalent to the original statement |

`¬P` is read as “not P”. A statement and its contrapositive always have the same truth value:

```text
P ⇒ Q  ⇔  ¬Q ⇒ ¬P
```

Conversely, one cannot automatically deduce the converse or inverse from the original statement. For instance:

- Original: if `n` is divisible by `4`, then `n` is even.
- Converse: if `n` is even, then `n` is divisible by `4` — false for `n = 6`.
- Inverse: if `n` is not divisible by `4`, then `n` is not even — also false for `n = 6`.
- Contrapositive: if `n` is not even, then `n` is not divisible by `4` — true.

The contrapositive is often a convenient method of proof. To prove `P ⇒ Q`, we can prove that `¬Q ⇒ ¬P`. For example, to prove “if the square of an integer `n` is odd then `n` is odd”, one can prove the contrapositive: if `n` is even, write `n = 2k`, then `n² = 4k² = 2(2k²)` is even.

## 7. How to prove and refute

To prove a **sufficient condition** (`P ⇒ Q`), assume `P` is true and reason to obtain `Q`. One must not assume in advance what is to be proved.

To prove a **necessary condition** (`Q ⇒ P`), start from the hypothesis `Q` and prove `P`. One may use the contrapositive `¬P ⇒ ¬Q` if that route is shorter.

To prove a **necessary and sufficient condition** (`P ⇔ Q`), one must prove both directions:

1. `P ⇒ Q`: prove `P` is sufficient for `Q`.
2. `Q ⇒ P`: prove `P` is necessary for `Q`.

Proving only one direction is not enough to conclude equivalence. If the second direction is missing, the strongest conclusion that can be drawn is only a single implication.

To refute `P ⇒ Q`, it suffices to provide **one counterexample** that makes `P` true and `Q` false. To refute `P ⇔ Q`, it suffices to show at least one of the two directions fails. When finding a counterexample, ensure the object lies in the stated domain and satisfies the background assumptions.

### Example of a two-way proof

Consider an integer `n`. We prove `n` is even if and only if `n²` is even.

**Direction 1 — If `n` is even, then `n²` is even.** Since `n` is even, there exists `k ∈ ℤ` such that `n = 2k`. Then `n² = 4k² = 2(2k²)`, so `n²` is even.

**Direction 2 — If `n²` is even, then `n` is even.** Prove by contrapositive: suppose `n` is odd. Then there exists `k ∈ ℤ` such that `n = 2k + 1`. We have `n² = 4k² + 4k + 1 = 2(2k² + 2k) + 1`, so `n²` is odd. Therefore if `n²` is even then `n` cannot be odd; since `n` is an integer, `n` must be even.

Since both directions hold, we conclude `n` is even `⇔` `n²` is even.

## 8. Applications in computer science

**Specifying index domains.** Suppose an array has length `n` and `i` is an integer. The index `i` is valid if and only if:

```text
0 ≤ i < n
```

The condition `i ≥ 0` is necessary but not sufficient: for `n = 5`, index `i = 7` is non-negative yet still out of bounds. The condition `i < n` is also necessary but not sufficient: `i = -1` is less than `n` yet invalid. Combining the two conditions forms a necessary and sufficient condition for a valid index (with `n ≥ 0`).

```java
boolean isValidIndex(int i, int length) {
    return i >= 0 && i < length;
}
```

**Preconditions and postconditions.** When specifying a function or algorithm, the precondition `P` states what must hold before execution; the postcondition `Q` states the result that must be guaranteed after execution. For a program proved correct and satisfying termination assumptions, `P` is sufficient to guarantee `Q`. If the precondition is too weak, there may exist inputs for which the postcondition fails to hold.

For example, a function computing the real square root over the real numbers requires the input condition `x ≥ 0`. This condition allows the function to return a real value `r` satisfying `r² = x` and `r ≥ 0`. To describe the result completely, we can write the postcondition using both propositions `r² = x` and `r ≥ 0`.

**Validating and classifying data.** A necessary condition can reject definitely invalid data, but is not sufficient to confirm valid data. For example, non-negative string length is a necessary condition for a string stored in memory under standard models, but it is not sufficient to guarantee the string matches an email format. A validator needs additional conditions or an equivalent specification that matches the exact notion of validity.

**Definitions via two directions.** Many algorithm specifications have the form “the result is true if and only if ...”. For instance, an element `x` belongs to the intersection of two sets `A` and `B` if and only if it belongs to both sets:

```text
x ∈ A ∩ B  ⇔  (x ∈ A và x ∈ B)
```

The forward direction tells us an element of the intersection must belong to each set; the converse direction tells us an element belonging to both sets certainly belongs to the intersection. Having both directions makes the definition complete and supports proving set transformations.

## 9. Common confusions

1. **Reversing necessary and sufficient conditions:** concluding `Q ⇒ P` from `P ⇒ Q`. This is a common mistake; the converse must be proved separately.
2. **Confusing “if” and “only if”:** “`Q` if `P`” is `P ⇒ Q`, whereas “`Q` only if `P`” is `Q ⇒ P`.
3. **Treating a necessary condition as sufficient:** `n` being even is necessary for `n` to be divisible by `4`, but `n = 6` shows that condition is not sufficient.
4. **Proving equivalence with only one direction:** `P ⇒ Q` is not enough to conclude `P ⇔ Q`.
5. **Omitting the domain of discourse:** a proposition can be true over the integers yet false over the real numbers, or vice versa. Always state the domain and hypotheses before concluding.
6. **Using examples in place of a proof:** many true cases do not prove a proposition holds for all objects. One counterexample suffices to refute a universal statement, but proving one requires a general argument.

## 10. Self-check

1. For an integer `n`, what kind of condition is “divisible by `8`” for “divisible by `4`”? It is a sufficient condition because `8 | n ⇒ 4 | n`.
2. For an integer `n`, what kind of condition is “divisible by `3`” for “divisible by `6`”? It is a necessary condition because `6 | n ⇒ 3 | n`, but not sufficient (consider `n = 9`).
3. If `P ⇒ Q`, which statement is always equivalent to it: `Q ⇒ P`, `¬P ⇒ ¬Q`, or `¬Q ⇒ ¬P`? The answer is the contrapositive `¬Q ⇒ ¬P`.
4. To prove `P ⇔ Q`, how many directions must be proved? Both `P ⇒ Q` and `Q ⇒ P` must be proved.
5. Why is `i ≥ 0` not sufficient to assert an array index is valid? Because `i < length` is also needed.

When reading or writing a condition, convert the phrasing into an implication first. Identify clearly which condition must hold and which condition is guaranteed, then check each direction with a proof or a counterexample. This habit helps program specifications and mathematical arguments avoid conclusions that go beyond their hypotheses.
