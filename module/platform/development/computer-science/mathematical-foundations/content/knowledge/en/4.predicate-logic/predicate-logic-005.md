# Negating quantified statements

In the module **Computer Science Mathematical Foundations**, predicate logic helps express properties of objects and relations among them. When specifying data or proving an algorithm, we often encounter sentences such as "every element is valid" or "there exists a path satisfying the condition". To test such a statement, one needs to know how to negate universal and existential quantifiers accurately. The core rule is: negating a universal quantifier yields an existential quantifier, negating an existential quantifier yields a universal quantifier, while negating the inner proposition.

## 1. Quantifiers and domains of discourse

Propositional logic views a sentence as a true or false unit. Predicate logic goes further by describing a property of a variable. For example, `Even(x)` can denote "x is even". When `x` is not yet known, `Even(x)` is a **predicate**; when a concrete value is substituted in, we obtain a proposition with a truth value.

Two basic quantifiers:

- **Universal quantifier `∀`**: read as "for all" or "every". `∀x P(x)` asserts that `P(x)` is true for every `x` in the domain under consideration.
- **Existential quantifier `∃`**: read as "there exists at least one". `∃x P(x)` asserts that there is at least one `x` in the domain that makes `P(x)` true.

The **domain of discourse** is the set of values a variable is permitted to take. The same expression can change truth value when changing the domain. For instance, `∃x (x² = 2)` is false over the integer domain yet true over the real number domain.

For example, let the domain be `D = {1, 2, 3, 4}` and `P(x): x > 2`. Then:

```text
∀x ∈ D, P(x)     Sai
∃x ∈ D, P(x)     Đúng
```

The universal statement is false because `1` and `2` are not greater than `2`. The existential statement is true because elements `3` and `4` satisfy the condition.

## 2. Negating the universal quantifier

The negation of the sentence "every object has property P" is "there is at least one object that does not have property P". Notation:

```text
¬(∀x ∈ D, P(x))  ⇔  ∃x ∈ D, ¬P(x)
```

To disprove a statement of the form `∀`, we only need to find **one counterexample** in the right domain of discourse. The counterexample must satisfy the domain condition yet make the inner predicate false.

Example:

- Statement: "Every integer is non-negative."
- Negation: "There exists a negative integer."

```text
¬(∀n ∈ ℤ, n ≥ 0)
⇔ ∃n ∈ ℤ, n < 0
```

The number `n = -1` is a counterexample to the original statement.

Set example: "Every element of `A` belongs to `B`" can be written `∀x ∈ A, x ∈ B`. Its negation is `∃x ∈ A, x ∉ B`. This is precisely how to express that `A` is not a subset of `B`.

```text
¬(A ⊆ B)
⇔ ¬(∀x ∈ A, x ∈ B)
⇔ ∃x ∈ A, x ∉ B
```

One should not negate the sentence "every element satisfies P" as "every element does not satisfy P". The second phrasing is much stronger: it asserts that no element satisfies P, whereas the original negation only needs one element not satisfying P.

## 3. Negating the existential quantifier

The negation of the sentence "at least one object has property P" is "every object does not have property P". Notation:

```text
¬(∃x ∈ D, P(x))  ⇔  ∀x ∈ D, ¬P(x)
```

To prove an existential statement false, we must prove that no object in the domain satisfies the predicate. A few unsuccessful attempts are not enough to prove that.

Example:

- Statement: "There exists an integer `n` such that `n² = -1`."
- Negation: "For every integer `n`, `n² ≠ -1`."

```text
¬(∃n ∈ ℤ, n² = -1)
⇔ ∀n ∈ ℤ, n² ≠ -1
```

Because the square of an integer is always non-negative, the negated statement is true.

Data validation example:

- Statement: "At least one record is invalid."
- Negation: "All records are not invalid."

```text
¬(∃r ∈ Records, Invalid(r))
⇔ ∀r ∈ Records, ¬Invalid(r)
```

## 4. Two De Morgan rules for quantifiers

The two rules above are commonly called De Morgan's laws for quantifiers:

| Original statement | Equivalent negation |
|---|---|
| `∀x ∈ D, P(x)` | `∃x ∈ D, ¬P(x)` |
| `∃x ∈ D, P(x)` | `∀x ∈ D, ¬P(x)` |

They can be remembered in two steps:

1. Flip the quantifier: `∀` becomes `∃`, or `∃` becomes `∀`.
2. Negate the entire predicate inside the quantifier.

The scope of domain `D` stays unchanged. We only change the assertion about the number of objects and negate the condition on each object.

### 4.1. Truth table by meaning

With a finite domain `D = {a, b, c}`, the statement `∀x ∈ D, P(x)` is true when all three of `P(a)`, `P(b)`, and `P(c)` are true. Its negation is true when at least one of the three predicates is false. Similarly, `∃x ∈ D, P(x)` is true when at least one predicate is true; its negation is true when all three are false.

| `P(a)` | `P(b)` | `P(c)` | `∀x∈D P(x)` | `∃x∈D P(x)` |
|---|---|---|---|---|
| T | T | T | T | T |
| T | T | F | F | T |
| T | F | T | F | T |
| T | F | F | F | T |
| F | T | T | F | T |
| F | T | F | F | T |
| F | F | T | F | T |
| F | F | F | F | F |

Over a finite domain, one can view the universal quantifier as the conjunction of all cases, and the existential quantifier as the disjunction of all cases. Negating a conjunction produces a disjunction of negations; negating a disjunction produces a conjunction of negations.

### 4.2. Empty domain

In classical logic, `∀x ∈ ∅, P(x)` is regarded as true because no element of the empty domain violates the condition. Conversely, `∃x ∈ ∅, P(x)` is false because no element serves as a witness for existence. Both negation rules still hold over the empty domain:

```text
¬(∀x ∈ ∅, P(x))  ⇔  ∃x ∈ ∅, ¬P(x)   (Sai ⇔ Sai)
¬(∃x ∈ ∅, P(x))  ⇔  ∀x ∈ ∅, ¬P(x)   (Đúng ⇔ Đúng)
```

This is useful when writing general definitions for algorithms or data structures that can be empty.

## 5. Conditional or bounded quantifiers

In mathematics, we often write quantifiers over a subset or with a condition. The logical structure must be preserved when negating.

The statement "every `x` in `A` has property `P(x)`" is:

```text
∀x ∈ A, P(x)
```

The expanded form over a general domain can be written:

```text
∀x (x ∈ A ⇒ P(x))
```

The negation is:

```text
∃x (x ∈ A ∧ ¬P(x))
```

Or written compactly as `∃x ∈ A, ¬P(x)`. The reason is that to be a counterexample, `x` must both belong to `A` and fail to satisfy `P`.

Conversely, the statement "there exists `x` in `A` satisfying `P(x)`" is:

```text
∃x (x ∈ A ∧ P(x))
```

Its negation is:

```text
∀x (x ∈ A ⇒ ¬P(x))
```

Or `∀x ∈ A, ¬P(x)`. One must not swap the domain condition into a conjunction or an implication arbitrarily; one must adhere strictly to the meaning of the bounded quantifier.

For example, the statement "every activated user has a valid email address" can be written:

```text
∀u ∈ Users, Activated(u) ⇒ ValidEmail(u)
```

Negation:

```text
∃u ∈ Users, Activated(u) ∧ ¬ValidEmail(u)
```

This means there is at least one user in the system who is activated yet whose email is invalid. An unactivated user is not a counterexample, because they do not satisfy the original applicability condition.

## 6. Negating nested quantifiers

A statement can contain multiple quantifiers. When negating, apply the rule from outside to inside: flip each quantifier and negate the final predicate.

General example:

```text
¬(∀x ∈ X, ∃y ∈ Y, R(x, y))
⇔ ∃x ∈ X, ¬(∃y ∈ Y, R(x, y))
⇔ ∃x ∈ X, ∀y ∈ Y, ¬R(x, y)
```

The original statement means "for each `x`, there is at least one `y` related to `x`". The negation means "there is an `x` not related to any `y`".

Example in an authorization system:

- Original: "Each user has at least one permission."
- Negation: "There is a user who has no permissions."

```text
∀u ∈ Users, ∃p ∈ Permissions, HasPermission(u, p)
```

Negation:

```text
∃u ∈ Users, ∀p ∈ Permissions, ¬HasPermission(u, p)
```

### 6.1. Quantifier order is crucial

The following two statements do not have the same meaning:

```text
∀x ∈ X, ∃y ∈ Y, R(x, y)
∃y ∈ Y, ∀x ∈ X, R(x, y)
```

The first statement allows each `x` to have a different `y`. The second statement requires a single `y` chosen to satisfy the relation with every `x`. Therefore, quantifier order must not be swapped during transformation.

For example, "each student has a favorite subject" is not synonymous with "there is a subject that every student likes".

## 7. Steps to negate a statement

When encountering a long sentence, convert it into a formula before negating:

1. Identify the domain of each variable. If the domain is not explicitly stated, note the assumption or ask which values the variable is allowed to take.
2. Break the sentence into predicates and logical relations such as `∧`, `∨`, `⇒`.
3. Place the negation sign in front of the entire statement.
4. Flip each quantifier according to the rules `¬∀ ⇔ ∃¬` and `¬∃ ⇔ ∀¬`.
5. Negate the predicates and inner logical operations using appropriate equivalence laws.
6. Read the result back in words and check whether it accurately describes the case that makes the original statement false.

Example:

```text
P: Mọi số nguyên chẵn đều chia hết cho 2.
```

Written in symbols:

```text
∀n ∈ ℤ, Even(n) ⇒ DivisibleBy2(n)
```

Negation:

```text
∃n ∈ ℤ, ¬(Even(n) ⇒ DivisibleBy2(n))
⇔ ∃n ∈ ℤ, Even(n) ∧ ¬DivisibleBy2(n)
```

This is the sentence "there exists an even integer not divisible by 2". By the definition of even numbers, there is no such number; hence the negation is false and the original statement is true.

## 8. Applications in computer science

**Checking invariants and data conditions.** A requirement such as "every element in the list is non-null" has a universal form. Its negation is "there is at least one null element". This is a useful condition for generating negative test cases or finding violating data.

```text
∀x ∈ Items, x ≠ null
```

Negation:

```text
∃x ∈ Items, x = null
```

**Access-control specifications.** The requirement "every admin account has multi-factor authentication enabled" can be written:

```text
∀a ∈ Accounts, Admin(a) ⇒ MFAEnabled(a)
```

The negation is that there is an account that is both an administrator and does not have MFA enabled:

```text
∃a ∈ Accounts, Admin(a) ∧ ¬MFAEnabled(a)
```

**Testing search algorithms.** The statement "the algorithm returns an element satisfying the condition if such an element exists" is often split into existential and universal propositions. When debugging, negation helps pinpoint a case to look for: data satisfying the condition exists yet the algorithm fails to return it, or the algorithm returns an element that does not satisfy the condition.

**Specifying relations and graphs.** "Every vertex has a path to the destination vertex" has a universal form over the vertex set. The negation is "there exists a vertex with no path to the destination". This phrasing helps identify counterexamples for connectivity or reachability.

## 9. Common errors

1. **Not flipping the quantifier:** `¬∀x P(x)` is not equivalent to `∀x ¬P(x)`; it must be flipped to `∃x ¬P(x)`.
2. **Not negating the predicate:** `¬∃x P(x)` must become `∀x ¬P(x)`, not `∀x P(x)`.
3. **Changing the domain incorrectly:** when negating, the domain of the variable stays the same. One must not look for counterexamples outside the domain.
4. **Confusing one counterexample with all counterexamples:** negating a universal sentence only requires one violating case; it does not assert that every case violates it.
5. **Dropping the bounding condition:** negating "every activated user is valid" must look for an activated and invalid user; an unactivated user does not qualify as a counterexample.
6. **Swapping nested quantifiers:** `∀x∃y` and `∃y∀x` speak about different requirements.
7. **Using finite testing to conclude universally:** testing many inputs can find a counterexample, but it does not prove a proposition true for all values when the domain is infinite.

## 10. Self-check

1. What is the negation of `∀x ∈ A, P(x)`? Answer: `∃x ∈ A, ¬P(x)`.
2. What is the negation of `∃x ∈ A, P(x)`? Answer: `∀x ∈ A, ¬P(x)`.
3. What is the negation of "every record is valid"? Answer: "at least one record is invalid".
4. What is the negation of "there is a user who owns every permission"? Answer: "for every user, there exists at least one permission that user does not own".
5. Why does an unactivated user not disprove the sentence "every activated user has a valid email"? Because the original condition only applies to activated users.
6. What is the negation of `∀x∈X ∃y∈Y R(x,y)`? Answer: `∃x∈X ∀y∈Y ¬R(x,y)`.

When negating a quantified statement, keep the domain of discourse unchanged, flip the quantifier, and negate the inner condition. For nested statements, proceed layer by layer in the exact order. The result should be read back in words to make sure it accurately describes a counterexample or the absence of any satisfying case.
