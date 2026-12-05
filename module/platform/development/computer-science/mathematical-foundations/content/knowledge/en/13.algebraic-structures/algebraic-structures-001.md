# Binary operations, closure, and fundamental properties

In the **Computer Science Mathematical Foundations** module, algebraic structures help describe operations on sets using precise rules. When designing or analyzing a computation, we need to know whether an operation always produces a result within the set under consideration, whether operand order matters, whether grouping operations changes the result, and whether there are special elements acting as an identity or inverse. These questions begin with the concepts of **binary operation** and **closure**.

## 1. Binary operation

Let `S` be a set. A **binary operation** on `S` is a function:

```text
*: S × S → S
```

For each ordered pair `(a, b) ∈ S × S`, the operation assigns a unique result `a * b ∈ S`.

Three points to note:

- The operation takes **two operands** belonging to `S`.
- The pair `(a, b)` is ordered; in general `a * b` may differ from `b * a`.
- The result must belong to `S`; this requirement is precisely the closure of the operation on `S`.

The symbol `*` is merely a placeholder name for the operation. In examples, the operation can be `+`, `×`, `max`, set union, set intersection, or function composition.

For example, integer addition is a binary operation on `ℤ`:

```text
+: ℤ × ℤ → ℤ
(a, b) ↦ a + b
```

For any two integers `a`, `b`, the sum `a + b` is still an integer.

## 2. Closure

A set `S` is **closed under the operation** `*` if:

```text
∀a, b ∈ S, a * b ∈ S
```

In other words, performing the operation on two elements of `S` does not produce a result outside `S`.

Closure is always tied to both the set under consideration and the operation. An operation can be closed on one set but not closed on another.

### 2.1. Examples of closed and non-closed sets

| Set `S` | Operation | Closed on `S`? | Reason |
|---|---|---:|---|
| `ℤ` | Addition `+` | Yes | The sum of two integers is an integer |
| `ℤ` | Subtraction `−` | Yes | The difference of two integers is an integer |
| `ℕ₀ = {0,1,2,...}` | Subtraction `−` | No | `2 − 5 = −3` does not belong to `ℕ₀` |
| `ℤ` | Division `÷` | No | `1 ÷ 2` is not an integer; division by `0` is also undefined |
| `ℚ` | Multiplication `×` | Yes | The product of two rational numbers is a rational number |
| `ℚ \ {0}` | Division `÷` | Yes | The denominator is nonzero; the quotient of two nonzero rational numbers is still rational and nonzero |

In the last row, the set `ℚ \ {0}` excludes `0`, so division is meaningful for every pair of elements and the result remains nonzero. Therefore, division is genuinely a binary operation on this set.

Conversely, division on all of `ℚ` is not a binary operation because pairs whose second element is `0` have no result.

### 2.2. Closure of a subset

Suppose `S` lies inside a larger set `U`, where the operation `*` is already defined. The subset `S` is closed under `*` if the result of two elements in `S` remains in `S`.

For example, the set of even integers:

```text
2ℤ = {2k | k ∈ ℤ}
```

is closed under addition because if `a = 2m` and `b = 2n`, then:

```text
a + b = 2m + 2n = 2(m + n) ∈ 2ℤ
```

The set of odd integers is not closed under addition: the sum of two odd numbers is an even number. However, the set of odd integers is closed under multiplication because the product of two odd numbers remains odd.

### 2.3. How to prove closure

To prove that `S` is closed under `*`:

1. Take two arbitrary elements `a, b ∈ S`.
2. Use the definitions of `S` and the operation to express `a * b`.
3. Prove that the result satisfies the definition of `S`.

To disprove closure, it suffices to find one pair `a, b ∈ S` such that `a * b ∉ S` or the operation is undefined on that pair.

## 3. Commutativity

An operation `*` on `S` is **commutative** if:

```text
∀a, b ∈ S, a * b = b * a
```

Swapping the order of the two operands does not change the result.

Examples:

- Integer addition is commutative: `a + b = b + a`.
- Real number multiplication is commutative: `ab = ba`.
- Subtraction is not commutative in general: `7 − 2 = 5`, while `2 − 7 = −5`.
- Set union and intersection are commutative: `A ∪ B = B ∪ A`, `A ∩ B = B ∩ A`.

Commutativity is not a mandatory requirement of a binary operation. Matrix multiplication is usually not commutative: it is possible that `AB ≠ BA`, and one of the two products may even be undefined if matrix dimensions are incompatible.

## 4. Associativity

An operation `*` is **associative** if:

```text
∀a, b, c ∈ S, (a * b) * c = a * (b * c)
```

Changing how parentheses are placed when combining three operands does not change the result. Associativity allows grouping a sequence of operations without having to change the order of the operands.

Examples:

- Addition is associative: `(a + b) + c = a + (b + c)`.
- Multiplication is associative: `(ab)c = a(bc)`.
- Subtraction is not associative: `(9 − 5) − 2 = 2`, while `9 − (5 − 2) = 6`.
- Function composition is associative: `(h ∘ g) ∘ f = h ∘ (g ∘ f)` when domains and codomains are compatible.

**Associativity does not mean commutativity.** Matrix multiplication is associative when dimensions match, but not commutative in general. Subtraction can be performed on integers and is closed, but is not associative.

## 5. Identity element

An element `e ∈ S` is an **identity element** of the operation `*` if for all `a ∈ S`:

```text
e * a = a  và  a * e = a
```

This is a two-sided identity. Since the operation need not be commutative, both equalities must be checked; having only one side is not enough.

Examples:

| Operation | Set | Identity element |
|---|---|---|
| Addition `+` | `ℤ` | `0`, because `0+a=a+0=a` |
| Multiplication `×` | `ℤ` | `1`, because `1a=a1=a` |
| Union `∪` | Set of subsets of `U` | `∅`, because `A∪∅=∅∪A=A` |
| Intersection `∩` | Set of subsets of `U` | `U`, because `A∩U=U∩A=A` |
| String concatenation | Strings over an alphabet | Empty string `ε` |

The identity element, if it exists, is unique. Indeed, if both `e` and `e'` are identities, then:

```text
e = e * e' = e'
```

Therefore `e = e'`.

## 6. Inverse element

Suppose the operation has an identity element `e`. An element `b ∈ S` is a **two-sided inverse** of `a ∈ S` if:

```text
a * b = e  và  b * a = e
```

In addition, `b` is commonly called the additive inverse (or opposite) of `a`; in multiplication, it is commonly called the multiplicative inverse.

Examples:

- In `(ℤ, +)`, the additive inverse of `a` is `−a`, because `a + (−a) = (−a) + a = 0`.
- In `(ℚ \ {0}, ×)`, the multiplicative inverse of `a` is `1/a`.
- In `(ℤ, ×)`, not every element has an inverse in `ℤ`; for instance, `2` has no integer `b` such that `2b = 1`.

For a non-commutative operation, both left inverse and right inverse must be checked. In a group structure, associativity guarantees that the two-sided inverse is unique.

## 7. Absorbing element and idempotence

### 7.1. Absorbing element

An element `z ∈ S` is **absorbing** if:

```text
z * a = z  và  a * z = z
```

For example, `0` is the absorbing element of multiplication on integers because `0a = a0 = 0`. The empty set is the absorbing element of intersection on the family of subsets of `U`, because `A ∩ ∅ = ∅`.

### 7.2. Idempotence

An operation is **idempotent** if:

```text
∀a ∈ S, a * a = a
```

For example, union and intersection are both idempotent: `A ∪ A = A` and `A ∩ A = A`. Addition on integers is not idempotent in general because `a + a` is not always equal to `a`.

Idempotence is often useful when an operation can be repeated without changing the result after the first application, such as merging a permission set with itself or reapplying a normalization that has already reached a steady state.

## 8. Distributivity between two operations

When a set has two operations, we can examine **distributivity**. The operation `*` distributes over `+` if both corresponding equalities hold:

```text
a * (b + c) = (a * b) + (a * c)
(b + c) * a = (b * a) + (c * a)
```

In non-commutative structures, left distributivity and right distributivity must be distinguished; one side cannot be automatically deduced from the other.

For example, on integers, multiplication distributes over addition:

```text
3 × (4 + 5) = 3 × 4 + 3 × 5
27 = 12 + 15
```

For sets, intersection distributes over union and union distributes over intersection:

```text
A ∩ (B ∪ C) = (A ∩ B) ∪ (A ∩ C)
A ∪ (B ∩ C) = (A ∪ B) ∩ (A ∪ C)
```

The distributive law is fundamental for transforming algebraic expressions, Boolean expressions, and set queries.

## 9. Summary table of properties

For a binary operation `*` on `S`, the basic properties can be summarized as:

| Property | Condition |
|---|---|
| Closure | `a,b∈S ⇒ a*b∈S` |
| Commutativity | `a*b=b*a` |
| Associativity | `(a*b)*c=a*(b*c)` |
| Identity | `e*a=a*e=a` |
| Inverse | `a*b=b*a=e` for a suitable element `b` |
| Absorbing | `z*a=a*z=z` |
| Idempotence | `a*a=a` |
| Distributivity | One operation distributes left/right over another operation |

Not every operation has all of these properties. When describing an algebraic structure, we state exactly which properties are satisfied rather than assuming they always hold.

## 10. From operations to algebraic structures

Several algebraic structures are defined by combining properties of operations:

- **Semigroup:** a nonempty set together with an associative binary operation.
- **Monoid:** a semigroup that additionally has an identity element.
- **Group:** a monoid in which every element has a two-sided inverse.
- **Abelian group:** a group that additionally has commutativity.

Examples:

| Structure | Operation | Key properties |
|---|---|---|
| `(ℤ, +)` | Addition | Associative, commutative, identity `0`, every element has an additive inverse |
| `(ℕ₀, +)` | Addition | Associative, commutative, identity `0`; not a group because positive elements lack additive inverses in `ℕ₀` |
| `(ℤ, ×)` | Multiplication | Associative, commutative, identity `1`; not a group because not every element has an inverse in `ℤ` |
| Strings over an alphabet | Concatenation | Associative, identity is the empty string; not commutative in general |

These structures allow us to reason about operations based on axioms without needing to examine individual values separately.

## 11. Example analyzing a specific operation

Consider the set `S = ℤ` with the operation:

```text
a * b = a + b + 1
```

We check the properties:

**Closure:** for `a, b ∈ ℤ`, `a + b + 1 ∈ ℤ`, so the operation is closed.

**Commutativity:**

```text
a * b = a + b + 1 = b + a + 1 = b * a
```

**Associativity:**

```text
(a * b) * c
= (a + b + 1) + c + 1
= a + b + c + 2

a * (b * c)
= a + (b + c + 1) + 1
= a + b + c + 2
```

Both sides are equal, so the operation is associative.

**Identity:** find `e` such that `a * e = a`:

```text
a + e + 1 = a
e = -1
```

Check the other side: `e * a = -1 + a + 1 = a`. Thus the identity is `−1`.

**Inverse:** for `a`, we need to find `b` such that:

```text
a * b = -1
a + b + 1 = -1
b = -a - 2
```

`b` is an integer for every `a ∈ ℤ`; since the operation is commutative, this is also the inverse on the other side. Therefore, this structure is an Abelian group.

This example shows that an operation whose form differs from ordinary addition can still form a group if it satisfies the corresponding axioms.

## 12. Applications in computer science

**Merging permission sets.** Union `∪` is closed on the set of subsets of a ground set, and is commutative, associative, and idempotent; the empty set is the identity. These properties make it possible to merge permissions from multiple roles independently of the merge order.

**String concatenation and data stream joining.** String concatenation is closed on the set of all strings, associative, and has the empty string as identity, but is not commutative. Because the operation is associative, a string can be split into parts and joined in different groupings while still preserving the result.

**Matrices and linear transformations.** Addition of matrices of the same size forms an Abelian group; multiplication of square matrices is associative and has an identity matrix. Matrix multiplication is not commutative in general, so the order in which transformations are applied matters.

**Boolean expressions.** The AND and OR operations are both commutative, associative, and idempotent. They distribute over each other and have different identity elements: `true` is the identity for AND, `false` is the identity for OR.

**API design and data processing.** When a reduction/aggregation operation is proven to be associative, a system can split data into batches, compute the result of each batch, and then combine them. If the operation is also commutative, the processing order of the batches can also change without altering the result. Closure ensures that intermediate results remain in the expected type or data domain.

## 13. How to check an operation

When given a set `S` and a rule `*`, check in sequence:

1. **Determine the domain:** is the operation defined for every pair in `S × S`?
2. **Check closure:** does the result always belong to `S`?
3. **Check commutativity:** compare `a*b` with `b*a` for two arbitrary elements.
4. **Check associativity:** expand `(a*b)*c` and `a*(b*c)`.
5. **Find the identity:** simultaneously solve `e*a=a` and `a*e=a` for all `a`.
6. **Find inverses:** after determining the identity `e`, solve `a*b=e` and `b*a=e`.
7. **Check additional properties:** absorbing element, idempotence, distributivity, or cancellation if the problem requires them.

To disprove a universal property, a single counterexample suffices. To prove it, an argument for arbitrary elements in the domain is required.

## 14. Common mistakes

1. **Checking only a few pairs and concluding closure:** finite examples do not replace a proof for all pairs.
2. **Forgetting that the operation must be defined on every pair:** division on `ℚ` is not a binary operation because division by `0` is undefined.
3. **Confusing closure with commutativity or associativity:** these are independent properties; subtraction on `ℤ` is closed but neither commutative nor associative.
4. **Checking only a one-sided identity:** in a non-commutative operation, both `e*a=a` and `a*e=a` must be confirmed.
5. **Assuming every element has an inverse:** this is only required in a group, not in every monoid.
6. **Confusing the identity element with an absorbing element:** the identity leaves an element unchanged; an absorbing element turns the result into itself.
7. **Treating associativity as synonymous with commutativity:** associativity changes grouping with parentheses, while commutativity swaps operand order.
8. **Ignoring the set under consideration:** an operation can be closed on `ℤ` but not closed on `ℕ₀`; every conclusion must clearly state the domain.

## 15. Self-check

1. What functional form does a binary operation on `S` have? Answer: `*: S × S → S`.
2. What does closure require? Answer: for all `a,b ∈ S`, the result `a*b` also belongs to `S`.
3. Is subtraction closed on `ℤ`? Yes; the difference of two integers is still an integer.
4. Is subtraction closed on `ℕ₀`? No; for example `2−5=−3` lies outside `ℕ₀`.
5. How do commutativity and associativity differ? Commutativity changes operand order; associativity changes how parentheses are placed.
6. What equalities must an identity element satisfy? `e*a=a` and `a*e=a` for all `a`.
7. Why is `(ℤ, ×)` not a group? Because integers such as `2` do not have a multiplicative inverse belonging to `ℤ`.
8. Is string concatenation commutative? Not in general, because `"ab" + "c"` differs from `"c" + "ab"`.
9. If a combine operation is associative, why is that useful? Data can be split into groups, each group computed, and the results combined without depending on parenthesization.

Binary operations are the foundation for building algebraic structures. Always begin by identifying the set and checking closure, and only then examine commutativity, associativity, identity, inverses, and other properties. When we know exactly which rules hold, we can transform expressions, organize computations, and design algorithms on a sound basis.
