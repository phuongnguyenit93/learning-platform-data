# Proving biconditional equivalence in both directions

In the module **Computer Science Mathematical Foundations**, mathematical proof helps confirm that a conclusion is always true based on the hypotheses. An important skill is proving two propositions are equivalent. When saying `P` if and only if `Q`, we must confirm both directions: `P` is sufficient to deduce `Q`, and at the same time `P` is also necessary for `Q` to be true. Therefore, proving an equivalence always consists of two independent implications.

## 1. Meaning of logical equivalence

Let `P` and `Q` be two propositions on the same domain and the same background system of hypotheses. The notation:

```text
P ⇔ Q
```

is read as "P if and only if Q". By definition:

```text
P ⇔ Q  ≡  (P ⇒ Q) ∧ (Q ⇒ P)
```

This means the two propositions have the same truth value in every case within the scope under consideration. Whenever `P` is true, `Q` must be true; whenever `Q` is true, `P` must also be true.

We usually call:

- `P ⇒ Q` the forward direction if we choose `P` as the hypothesis and `Q` as the conclusion.
- `Q ⇒ P` the converse direction according to the original order of writing.

The names "forward" and "converse" only describe the order of presentation. What matters is that both directions must be proved, and each direction must have its own separate argument.

## 2. Relationship with necessary and sufficient conditions

In the statement `P ⇔ Q`, each proposition is both a necessary condition and a sufficient condition for the remaining proposition:

| Direction | Phrasing | Role of conditions |
|---|---|---|
| `P ⇒ Q` | If `P` then `Q` | `P` is a sufficient condition for `Q`; `Q` is a necessary condition for `P` |
| `Q ⇒ P` | If `Q` then `P` | `Q` is a sufficient condition for `P`; `P` is a necessary condition for `Q` |

For example, for an integer `n`:

```text
n chẵn  ⇔  tồn tại k ∈ ℤ sao cho n = 2k
```

The right-hand side is the phrasing according to the definition of an even number. To prove the equivalence, we still need to show both directions:

1. If `n` is even then there exists an integer `k` such that `n = 2k`.
2. If there exists an integer `k` such that `n = 2k` then `n` is divisible by `2`, so `n` is even.

One cannot conclude equivalence from only one direction of implication. If only `P ⇒ Q` has been proved, we only know `P` is sufficient for `Q`; there might still be a case where `Q` is true while `P` is false.

## 3. Template for a two-way proof

When you need to prove `P ⇔ Q`, split the problem into two clear parts:

```text
Chứng minh P ⇔ Q

Chiều 1: P ⇒ Q
Giả sử P đúng.
... suy luận từ giả thiết P ...
Kết luận Q đúng.

Chiều 2: Q ⇒ P
Giả sử Q đúng.
... suy luận từ giả thiết Q ...
Kết luận P đúng.

Vậy P ⇔ Q.
```

In each direction:

- State clearly which hypotheses are being used.
- Use only definitions, known theorems, and permitted hypotheses.
- Do not place the conclusion of that direction itself into the hypotheses.
- Check the domain of variables and accompanying conditions.
- End with the exact conclusion to be proved for that direction.

The two directions may use different techniques. One direction may be proved directly, while the remaining direction may be more convenient using contrapositive or contradiction. There is no need to force both parts to have the same style of presentation.

## 4. Example 1: An integer is even if and only if its square is even

We prove that for every integer `n`:

```text
n chẵn  ⇔  n² chẵn
```

**Direction 1: If `n` is even then `n²` is even.**

Since `n` is even, there exists `k ∈ ℤ` such that `n = 2k`. Then:

```text
n² = (2k)²
   = 4k²
   = 2(2k²)
```

Since `2k²` is an integer, `n²` is divisible by `2`; thus `n²` is even.

**Direction 2: If `n²` is even then `n` is even.**

We prove this by contrapositive. The contrapositive of "if `n²` is even then `n` is even" is "if `n` is not even then `n²` is not even". For integers, not even means odd.

Assume `n` is odd. Then there exists `k ∈ ℤ` such that `n = 2k + 1`. Squaring both sides:

```text
n² = (2k + 1)²
   = 4k² + 4k + 1
   = 2(2k² + 2k) + 1
```

Since `2k² + 2k` is an integer, `n²` has the form `2m + 1`, so `n²` is odd. We have proved the contrapositive, so the direction `n²` even `⇒` `n` even also holds.

Both directions hold, so `n` is even if and only if `n²` is even.

## 5. Example 2: Two sets are equal if and only if mutual inclusion holds

For any two sets `A` and `B`, we have:

```text
A = B  ⇔  (A ⊆ B và B ⊆ A)
```

**Direction 1: If `A = B` then `A ⊆ B` and `B ⊆ A`.**

If two sets are equal, they have the same elements. Therefore every element of `A` belongs to `B`, and every element of `B` belongs to `A`. Both inclusion relations hold.

**Direction 2: If `A ⊆ B` and `B ⊆ A` then `A = B`.**

Take an arbitrary element `x`. If `x ∈ A` then from `A ⊆ B` it follows that `x ∈ B`. Conversely, if `x ∈ B` then from `B ⊆ A` it follows that `x ∈ A`. Therefore:

```text
∀x, (x ∈ A ⇔ x ∈ B)
```

The two sets have the exact same elements, so `A = B`.

This example shows that two-way proofs often appear right within definitions and are a basic tool when proving set identities.

## 6. Example 3: Divisible by 6 if and only if divisible by 2 and 3

For an integer `n`, prove:

```text
6 | n  ⇔  (2 | n và 3 | n)
```

Here, `a | n` means there exists an integer `k` such that `n = ak`.

**Direction 1: If `6 | n` then `2 | n` and `3 | n`.**

Since `6 | n`, there exists `k ∈ ℤ` such that `n = 6k`. We write:

```text
n = 2(3k) = 3(2k)
```

`3k` and `2k` are both integers, so `n` is divisible by both `2` and `3`.

**Direction 2: If `2 | n` and `3 | n` then `6 | n`.**

Since `2 | n`, there exists `k ∈ ℤ` such that `n = 2k`. At the same time `3 | n`, so `3 | 2k`. Since `gcd(2, 3) = 1`, by Euclid's lemma, from `3 | 2k` it follows that `3 | k`. Therefore there exists `m ∈ ℤ` such that `k = 3m`. Substituting in:

```text
n = 2k
  = 2(3m)
  = 6m
```

Therefore `6 | n`. Both directions have been proved, so the equivalence proposition holds. The condition `gcd(2, 3) = 1` is why divisibility by both coprime numbers can be combined into divisibility by their product.

## 7. Choosing an appropriate technique for each direction

Not every direction is easy to prove directly. One can choose a method based on the form of the hypotheses and the conclusion.

| Technique | How it is used | When it is useful |
|---|---|---|
| Direct proof | Assume the left-hand side is true and transform to the right-hand side | When definitions or manipulations lead naturally to the conclusion |
| Contrapositive | Replace `P ⇒ Q` with `¬Q ⇒ ¬P` | When assuming the negation of the conclusion makes deducing the negation of the hypothesis easier |
| Contradiction | Assume the conclusion is false and derive a contradiction | When negating the conclusion creates a structure easy to exploit |
| Definition-based | Expand both sides according to exact definitions | When one or both sides are different descriptions of the same concept |

The even-number example used a direct proof for the forward direction and contrapositive for the remaining direction. This approach is completely valid because the contrapositive is logically equivalent to the original implication.

### Distinguishing contrapositive and converse

For the proposition `P ⇒ Q`:

- The converse is `Q ⇒ P`; it is not always equivalent to the original proposition.
- The contrapositive is `¬Q ⇒ ¬P`; it is always equivalent to the original proposition.

To prove `P ⇔ Q`, we must prove `P ⇒ Q` and `Q ⇒ P`. Proving the contrapositive can replace one of the two directions, whereas proving the converse does not automatically complete the remaining direction.

## 8. Using truth tables to check equivalence

For finite logical propositions, a truth table can confirm that both directions hold together. We construct columns for `P`, `Q`, and `P ⇔ Q`:

| `P` | `Q` | `P ⇒ Q` | `Q ⇒ P` | `P ⇔ Q` |
|---|---|---|---|---|
| T | T | T | T | T |
| T | F | F | T | F |
| F | T | T | F | F |
| F | F | T | T | T |

`P ⇔ Q` is true when the two propositions have the same truth value. The table also shows that if we only have `P ⇒ Q`, we can still encounter the case where `P` is false and `Q` is true; that case makes the reverse direction `Q ⇒ P` false.

Truth tables are a way to check the semantics of logical expressions, but for mathematical theorems over infinite domains, we usually need a general proof based on definitions and mathematical properties.

## 9. Applications in computer science

**Specifying validity conditions.** Suppose `i` is an integer index of an array of length `n`. The valid-index condition is described accurately by:

```text
ValidIndex(i, n)  ⇔  (i ∈ ℤ và 0 ≤ i < n)
```

Forward direction: if the index is valid, it must be an integer, non-negative, and less than the array length. Converse direction: if `i` is an integer and `0 ≤ i < n`, it lies within the valid index domain. Both directions ensure the specification is tight enough, neither wrongly rejecting valid values nor accepting out-of-range values.

**Proving correctness of transformations.** When optimizing a Boolean expression or replacing an algorithm with another version, we often need to prove that the outputs are equivalent by definition. A two-way proof shows that every result accepted by one version is also accepted by the other, and vice versa.

**Defining a data structure.** An element belongs to the intersection of two sets if and only if it belongs to both sets:

```text
x ∈ A ∩ B  ⇔  (x ∈ A và x ∈ B)
```

A two-way proof makes clear both the necessary requirement and the sufficient condition for an element to be considered in the intersection.

**Specification-based testing.** When a specification states `P ⇔ Q`, tests can be designed for both directions: cases where `P` is true must lead to `Q` being true, and every case where `Q` is true must also satisfy `P`. Testing is useful for detecting implementation bugs, while mathematical proof provides guarantees for the entire stated domain.

## 10. Common mistakes

1. **Proving only one direction:** concluding `P ⇔ Q` from `P ⇒ Q`. One must additionally prove `Q ⇒ P`.
2. **Using the conclusion as a hypothesis:** in the direction `P ⇒ Q`, do not assume `Q` is true if it has not been proved.
3. **Omitting the domain:** a conclusion may be true for integers yet false for real numbers or another set of objects.
4. **Confusing converse with contrapositive:** the contrapositive is equivalent to the original implication; the converse is not necessarily so.
5. **Omitting side conditions:** in the example of divisibility by a product, one must check coprimality or use an appropriate condition; being divisible by each factor does not always imply being divisible by the product.
6. **Writing "hence equivalent" when the two parts are incomplete:** after writing the proof, check whether there is a clear conclusion for both directions.
7. **Relying on multiple numerical examples:** examples only illustrate; to prove for every element of an infinite domain, general reasoning is required.

## 11. Checklist for an equivalence proof

Before finishing, ask yourself:

- Have both implication directions been clearly written?
- Does each direction have its own hypothesis and conclusion?
- Are the correct domain and side conditions used?
- Do the transformations preserve equivalence?
- If contrapositive or contradiction is used, has the equivalent proposition being used been pointed out?
- Does the final conclusion rely on both directions?

## 12. Self-check

1. To prove `P ⇔ Q`, which propositions must be proved? Answer: `P ⇒ Q` and `Q ⇒ P`.
2. If only `P ⇒ Q` is proved, what do we know? `P` is a sufficient condition for `Q`, but we do not yet know whether `P` is necessary for `Q`.
3. Which proposition is equivalent to `P ⇒ Q`: `Q ⇒ P` or `¬Q ⇒ ¬P`? Answer: the contrapositive `¬Q ⇒ ¬P`.
4. Why is it necessary to check `gcd(2, 3) = 1` in the proof of divisibility by `6`? Because coprimality allows deducing `3 | k` from `3 | 2k`.
5. In proving two sets are equal, what do the two inclusion directions correspond to? Every element of `A` belongs to `B`, and every element of `B` belongs to `A`.
6. In which cases does a truth table show `P ⇔ Q` is true? When `P` and `Q` are both true or both false.

An equivalence proof is a reasoning structure with two clear directions. Separate the two directions, choose an appropriate technique for each direction, and conclude equivalence only after both are complete. This approach helps express definitions, theorems, and specifications in computer science accurately.
