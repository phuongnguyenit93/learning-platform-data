# Membership, subset, equality, and equivalence notation

In the **Computer Science Mathematical Foundations** module, we use logic, sets, relations, and proofs to model data as well as reason about algorithm correctness. The four notions of membership, inclusion, equality, and equivalence are the foundation of that language. They help express precisely whether an element belongs to a set, whether a set is contained in another set, and whether two objects are identical or merely equivalent according to a criterion.

## 1. Membership and non-membership notation

A **set** is a well-defined collection of objects. We usually name a set with a capital letter and write its elements inside curly braces.

```text
A = {1, 2, 3}
```

The symbol **∈** is read as “belongs to” or “is in”. The expression `x ∈ A` asserts that `x` is an element of the set `A`. The symbol **∉** is read as “does not belong to” or “is not in”; `x ∉ A` asserts that `x` is not an element of `A`.

```text
2 ∈ A
5 ∉ A
```

The membership relation holds between **an object** and **a set**. That object may be a number, string, point, function, or even another set. For example, if `S = {red, green, yellow}` is the set of colors supported by an application, then `green ∈ S` indicates that green is in the valid color set.

We can also describe a set using a condition:

```text
E = {n ∈ ℤ | n chia hết cho 2}
```

Here, `ℤ` is the set of integers; the bar `|` means “such that”. Thus `E` is the set of even integers. We have `4 ∈ E` and `5 ∉ E`.

Listing order and repetition count do not create new elements in a set. For instance, `{1, 2, 2, 3}` and `{3, 2, 1}` have the same elements. The empty set, denoted **∅**, is the set containing no elements.

## 2. Inclusion and subset notation

The symbol **⊆** is read as “is a subset of” or “is contained in”. `A ⊆ B` means every element of `A` is an element of `B`:

```text
A ⊆ B  ⇔  ∀x (x ∈ A ⇒ x ∈ B)
```

`∀x` means “for all x”; `⇒` is implication. The condition above shows that to prove `A ⊆ B`, we take an arbitrary element of `A` and prove that element also belongs to `B`.

Example:

```text
A = {1, 2}
B = {1, 2, 3}

A ⊆ B
B ⊄ A
```

`B ⊄ A` means `B` is not a subset of `A`. Finding just one counterexample, such as `3 ∈ B` but `3 ∉ A`, is enough to refute the inclusion relation.

A **proper subset** is a smaller subset, meaning there is at least one element of the larger set that does not belong to the smaller set. The symbol **⊊** denotes this relation:

```text
A ⊊ B  ⇔  A ⊆ B và A ≠ B
```

Some texts use `⊂` for proper subset, while some texts use it in the sense of subset in general. To avoid ambiguity, this lesson uses `⊆` for a subset that may equal the larger set and `⊊` for a proper subset.

The symbol **⊇** is the reverse inclusion direction: `B ⊇ A` is equivalent to `A ⊆ B`. There are two properties that always hold for every set `A`:

- `A ⊆ A`: every set is a subset of itself.
- `∅ ⊆ A`: the empty set is a subset of every set, because there exists no element of the empty set that can violate the inclusion condition.

### Distinguishing element and subset

This is one of the most common confusions:

- `2 ∈ A` says that the number `2` is an element of `A`.
- `{2} ⊆ A` says that the set containing only the number `2` is a subset of `A`.

If `A = {1, 2, 3}`, then both expressions above are true. However, `{2} ∈ A` is false in this example, because the elements of `A` are the numbers, not the set `{2}`. If a set contains another set as an element, that membership relation must be stated explicitly in the definition.

## 3. Equality and inequality notation

The symbol **=** is read as “equals”. For numerical values, `a = b` asserts that two expressions represent the same value. The symbol **≠** is read as “does not equal”.

```text
3 + 4 = 7
3 + 4 ≠ 8
```

For sets, two sets are equal if and only if they have the exact same elements. By the axiom of extensionality:

```text
A = B  ⇔  ∀x (x ∈ A ⇔ x ∈ B)
```

Therefore, listing order does not affect set equality and duplicate elements make no difference:

```text
{1, 2, 3} = {3, 2, 1}
{1, 2, 2} = {1, 2}
{1, 2} ≠ {1, 2, 3}
```

A common way to prove two sets are equal is to prove **mutual inclusion**:

1. Prove `A ⊆ B`.
2. Prove `B ⊆ A`.

When both directions hold, each set contains all elements of the other, so `A = B`. Conversely, to prove two sets are not equal, it suffices to find one element belonging to one set but not the other.

In programming, the `=` sign may be used by a language for assignment or for comparison depending on syntax. When reading code, one must distinguish the language's convention from the mathematical meaning of the equals sign. In a mathematical model, `A = B` is a proposition asserting that two objects are equal.

## 4. Equivalence: same result under a criterion

Two objects are **equivalent** when they share a property of interest, according to a defined criterion. Equivalence does not necessarily mean the two objects are equal.

### 4.1. Logical equivalence

For two propositions `P` and `Q`, the notation **P ⇔ Q** is read as “P if and only if Q”. This proposition is true when `P` and `Q` have the same truth value: both true or both false.

For example, by De Morgan's law:

```text
¬(P ∧ Q) ⇔ (¬P ∨ ¬Q)
```

The two sides are logically equivalent because they have the same truth value under every truth assignment to `P` and `Q`. The symbol `⇒` only expresses the forward implication direction; it does not automatically assert the converse direction. Thus `P ⇒ Q` is not synonymous with `P ⇔ Q`.

Some texts use **≡** to denote logical equivalence or an identity that holds in all cases. The specific convention depends on context and the text. When clarity is needed, state explicitly whether one is speaking of logical equivalence or an equivalence relation on a set.

### 4.2. Equivalence relations on a set

In set theory, a relation `~` on a set `S` is an **equivalence relation** if it simultaneously satisfies three properties:

- **Reflexivity:** for all `x ∈ S`, `x ~ x`.
- **Symmetry:** for all `x, y ∈ S`, if `x ~ y` then `y ~ x`.
- **Transitivity:** for all `x, y, z ∈ S`, if `x ~ y` and `y ~ z` then `x ~ z`.

These three properties ensure that objects are grouped consistently according to the equivalence criterion. A familiar example is congruence modulo `n` on the integers, where `n` is a positive integer:

```text
a ≡ b (mod n)  ⇔  n chia hết (a - b)
```

For instance, `12 ≡ 2 (mod 5)` because `12 - 2 = 10` is divisible by `5`. However, `12 ≠ 2`: the two numbers are not equal; they merely have the same remainder when divided by `5`.

The integers congruent modulo `5` to `2` form an equivalence class:

```text
[2] = {..., -8, -3, 2, 7, 12, 17, ...}
```

Each equivalence class consists of elements equivalent to one another under the chosen relation. The equivalence classes of an equivalence relation partition the original set into disjoint groups; every element belongs to exactly one class.

In computer science, this idea is useful when grouping states with the same observable behavior, normalizing data representations, or grouping values with the same logical key. For example, if the criterion is “two strings have the same content after trimming leading and trailing whitespace”, two strings with different initial formatting can be equivalent under that criterion. The criterion must be clearly defined; if it is meant to form an equivalence relation, reflexivity, symmetry, and transitivity must be checked.

## 5. Quick comparison of symbols

| Symbol | Reading | Meaning | Example |
|---|---|---|---|
| `∈` | belongs to / is in | An object is an element of a set | `3 ∈ {1, 2, 3}` |
| `∉` | does not belong to / is not in | An object is not an element of a set | `4 ∉ {1, 2, 3}` |
| `⊆` | is a subset of | Every element of the first set belongs to the second set | `{1, 2} ⊆ {1, 2, 3}` |
| `⊊` | is a proper subset of | Is a subset and the two sets are not equal | `{1, 2} ⊊ {1, 2, 3}` |
| `⊇` | contains or includes | Inclusion relation in the reverse direction | `{1, 2, 3} ⊇ {1, 2}` |
| `=` | equals | Two values or objects are equal | `{1, 2} = {2, 1}` |
| `≠` | does not equal | Two values or objects are not equal | `2 ≠ 3` |
| `⇔` | if and only if | Two propositions have the same truth value | `P ⇔ Q` |
| `≡` | identically equal / congruent / equivalent | Meaning depends on context; read the definition | `12 ≡ 2 (mod 5)` |
| `~` | equivalent under relation | Two elements are related by a defined equivalence relation | `x ~ y` |

## 6. Applications in computer science

**Domain validation.** Suppose `ValidStatus` is the set of statuses accepted by a service. The condition `status ∈ ValidStatus` expresses that the input value is valid. The condition `status ∉ ValidStatus` identifies cases that need to be rejected or handled as errors.

**Algorithm specification and proof.** If an algorithm accepts only inputs from a domain `D`, we can write `input ∈ D`. If the set of results produced by the algorithm is `R` and every result is required to lie in the allowed domain `Allowed`, we need to prove `R ⊆ Allowed`. This notation turns a general requirement into a proposition verifiable by proof.

**Comparing data sets.** When two sets represent the same group of users, permissions, or states, we prove them equal via mutual inclusion. This method is useful when checking the results of two set-building algorithms or proving that a transformation does not alter data content.

**Grouping by equivalence.** In some problems, two distinct values are still treated as one when viewed under a specific criterion. For example, numbers with the same remainder modulo `n` are grouped into the same class. In data structure design, the equivalence criterion must also be consistent with comparison and hash generation; if two objects are considered equivalent, handling them must follow the same rule.

## 7. Reasoning patterns and common mistakes

To choose the right symbol, determine what kind of objects appear on both sides:

- If the left side is an element and the right side is a set, consider `∈` or `∉`.
- If both sides are sets and you are comparing element coverage, consider `⊆`, `⊊`, or `⊇`.
- If you need to assert that two objects have the same value or the same elements, use `=`; to negate that, use `≠`.
- If two propositions have the same truth value, use `⇔`; if two elements are compared by a relational criterion, define that relation before using `~` or `≡`.

Four basic proof patterns:

**Proving membership:** substitute the defining condition of the set into the object under consideration. For example, to prove `8 ∈ E` where `E` is the set of even integers, show that `8` is an integer and is divisible by `2`.

**Proving inclusion:** take an arbitrary `x` such that `x ∈ A`, then deduce `x ∈ B`. Since `x` was chosen arbitrarily, conclude `A ⊆ B`.

**Proving equality of two sets:** prove `A ⊆ B` and `B ⊆ A`. If only one direction is proved, we only have an inclusion relation, not enough to conclude the two sets are equal.

**Refuting inclusion or equality:** find one element as a counterexample. If there exists `x ∈ A` such that `x ∉ B`, then `A ⊄ B` and `A ≠ B`.

Mistakes to avoid:

1. Writing `x ⊆ A` when meaning `x` is an element; element membership must use `x ∈ A`.
2. Concluding `A = B` from `A ⊆ B` alone; one must also prove `B ⊆ A`.
3. Assuming `A ⊆ B` always means `A` is smaller than `B`; two equal sets still satisfy `A ⊆ B`.
4. Treating equivalence as equality; two integers congruent modulo `n` can have different values.
5. Using `≡` without checking context; this symbol may denote modular congruence, logical equivalence, or an identity depending on the text's convention.

## 8. Combined example

Given the sets:

```text
A = {1, 2}
B = {2, 1, 1}
C = {1, 2, 3}
D = {1, 3}
```

We have:

- `1 ∈ A` and `3 ∉ A`.
- `A = B`, because the two sets have the same elements; order and repeated elements have no effect.
- `A ⊊ C`, because every element of `A` belongs to `C`, and at the same time `3 ∈ C` while `3 ∉ A`.
- `D ⊄ A`, because `3 ∈ D` while `3 ∉ A`.
- `{2} ⊆ A`, but `{2} ∉ A` because `A` contains the numbers `1` and `2`, not the set `{2}` as an element.

Consider also two propositions `P: n` is divisible by `4` and `Q: n` is divisible by `2` for an integer `n`. We have `P ⇒ Q`, but not `Q ⇒ P` in all cases; for example `n = 6` makes `Q` true and `P` false. Therefore one cannot conclude `P ⇔ Q`.

## 9. Self-check

1. Given `X = {a, b}`. Which expression asserts that `b` is an element of `X`: `b ∈ X` or `{b} ⊆ X`? Both are true, but they express two different relations.
2. Given `M = {1, 2}` and `N = {1, 2, 3}`. Which relation is true: `M = N`, `M ⊆ N`, or `M ⊊ N`? The latter two are true; the equality relation is false.
3. Why does `15 ≡ 3 (mod 4)` not mean `15 = 3`? Because the two numbers have the same remainder when divided by `4`, but they have different values.
4. To prove `A = B` for any two sets, what must be proved? Both `A ⊆ B` and `B ⊆ A` must be proved.

You should be able to explain for yourself the difference between an element and a subset, between a subset and a proper subset, and between equality and equivalence under a criterion. When these distinctions are clear, reading definitions, writing specifications, and constructing proofs in discrete mathematics will be more accurate.
