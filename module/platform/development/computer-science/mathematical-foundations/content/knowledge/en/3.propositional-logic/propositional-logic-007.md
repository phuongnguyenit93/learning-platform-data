# Logical equivalences and De Morgan's laws

In the **Computer Science Mathematical Foundations** module, propositional logic provides a language for describing conditions, checking correctness, and transforming Boolean expressions. Logical equivalence laws allow replacing an expression with another expression that has the same truth value in all cases. Among them, the two De Morgan's laws are particularly useful when negating a condition composed of multiple parts.

## 1. What is logical equivalence?

A **proposition** is an assertive sentence that has a truth value of true or false. We commonly use `P`, `Q`, `R` to name propositions. Basic logical operations include:

- `¬P`: negation of `P`, read as “not P”.
- `P ∧ Q`: conjunction, read as “P and Q”; true when both propositions are true.
- `P ∨ Q`: disjunction, read as “P or Q” in the inclusive sense; true when at least one of the two propositions is true.
- `P ⇒ Q`: implication, read as “if P then Q”; false only when `P` is true and `Q` is false.
- `P ⇔ Q`: biconditional equivalence, read as “P if and only if Q”; true when the two propositions have the same truth value.

Two logical expressions `A` and `B` are **logically equivalent** if they have the same truth value under every assignment of values to the component propositions. Notation:

```text
A ≡ B
```

We can also express this by a proposition that is always true:

```text
A ≡ B  khi và chỉ khi  (A ⇔ B) là hằng đúng
```

For example, `P ∧ Q` is equivalent to `Q ∧ P`, because swapping the order of the two sides of a conjunction does not change the result. Logical equivalence allows us to simplify expressions while preserving their meaning.

Three commonly encountered types of expressions:

- **Tautology:** always true, regardless of the values of component propositions. For example, `P ∨ ¬P`.
- **Contradiction:** always false. For example, `P ∧ ¬P`.
- **Contingency:** sometimes true, sometimes false. For example, `P ∧ Q`.

## 2. Basic logical equivalence laws

In the table below, `T` is true and `F` is false. The laws hold for all propositions `P`, `Q`, `R`.

| Law name | Conjunction `∧` | Disjunction `∨` |
|---|---|---|
| Identity | `P ∧ T ≡ P` | `P ∨ F ≡ P` |
| Domination | `P ∧ F ≡ F` | `P ∨ T ≡ T` |
| Idempotence | `P ∧ P ≡ P` | `P ∨ P ≡ P` |
| Complement | `P ∧ ¬P ≡ F` | `P ∨ ¬P ≡ T` |
| Commutativity | `P ∧ Q ≡ Q ∧ P` | `P ∨ Q ≡ Q ∨ P` |
| Associativity | `(P ∧ Q) ∧ R ≡ P ∧ (Q ∧ R)` | `(P ∨ Q) ∨ R ≡ P ∨ (Q ∨ R)` |

### 2.1. Double negation law

Negating a proposition twice returns to the original proposition:

```text
¬(¬P) ≡ P
```

For example, “not invalid” is equivalent to “valid”, if the two true/false states are determined according to the same criterion.

### 2.2. Distributive laws

Conjunction distributes over disjunction and disjunction distributes over conjunction:

```text
P ∧ (Q ∨ R) ≡ (P ∧ Q) ∨ (P ∧ R)
P ∨ (Q ∧ R) ≡ (P ∨ Q) ∧ (P ∨ R)
```

This is the logical version of the distributive rule in algebra. The law allows expanding or factoring expressions.

### 2.3. Absorption laws

```text
P ∨ (P ∧ Q) ≡ P
P ∧ (P ∨ Q) ≡ P
```

If `P` is already true then `P ∨ (P ∧ Q)` is true regardless of `Q`; if `P` is false then both sides are false. Therefore the added expression part `Q` does not change the result. The absorption law often helps eliminate redundant conditions.

### 2.4. Expressing implication and biconditional equivalence

Implication can be written using negation and disjunction:

```text
P ⇒ Q ≡ ¬P ∨ Q
```

Because if `P` is false then `¬P ∨ Q` is true; if `P` is true then the remaining expression depends on `Q`, being true precisely when `Q` is true.

Biconditional equivalence can be written as two implications or two cases with the same truth value:

```text
P ⇔ Q ≡ (P ⇒ Q) ∧ (Q ⇒ P)
P ⇔ Q ≡ (P ∧ Q) ∨ (¬P ∧ ¬Q)
```

The contrapositive of an implication proposition is equivalent to the proposition itself:

```text
P ⇒ Q ≡ ¬Q ⇒ ¬P
```

One must not confuse the contrapositive with the converse `Q ⇒ P`; the converse is not always equivalent to the original proposition.

## 3. The two De Morgan's laws

De Morgan's laws describe how to push negation inside a conjunction or disjunction expression. When negating a group of conditions, we change `AND` to `OR` or `OR` to `AND`, while simultaneously negating each component condition.

**First De Morgan's law:** the negation of a conjunction is the disjunction of the negations:

```text
¬(P ∧ Q) ≡ ¬P ∨ ¬Q
```

That means “not both P and Q are true” is equivalent to “P is false or Q is false”. As soon as at least one of the two conditions is not met, the entire conjunction is not met.

**Second De Morgan's law:** the negation of a disjunction is the conjunction of the negations:

```text
¬(P ∨ Q) ≡ ¬P ∧ ¬Q
```

That means “neither P nor Q is true” is equivalent to “P is false and Q is false”. To negate a disjunction, all options must be false.

### 3.1. Verification with a truth table

| `P` | `Q` | `¬(P ∧ Q)` | `¬P ∨ ¬Q` | `¬(P ∨ Q)` | `¬P ∧ ¬Q` |
|---|---|---|---|---|---|
| T | T | F | F | F | F |
| T | F | T | T | F | F |
| F | T | T | T | F | F |
| F | F | T | T | T | T |

The two columns `¬(P ∧ Q)` and `¬P ∨ ¬Q` are identical in every row, so the two expressions are equivalent. Similarly, the two columns `¬(P ∨ Q)` and `¬P ∧ ¬Q` are identical in every row, confirming the second De Morgan's law.

### 3.2. Extension to multiple conditions

For a finite list of propositions, De Morgan's laws extend as follows:

```text
¬(P1 ∧ P2 ∧ ... ∧ Pn) ≡ ¬P1 ∨ ¬P2 ∨ ... ∨ ¬Pn
¬(P1 ∨ P2 ∨ ... ∨ Pn) ≡ ¬P1 ∧ ¬P2 ∧ ... ∧ ¬Pn
```

For example, “not all three checks passed” means “at least one check did not pass”. Conversely, “none of the checks passed” means “all three checks did not pass”.

## 4. How to apply De Morgan's laws

When transforming an expression with negation outside parentheses, perform sequentially:

1. Identify the operation immediately inside the scope of the negation: conjunction (`∧`) or disjunction (`∨`).
2. Change that operation to the other one: `∧` becomes `∨`, or `∨` becomes `∧`.
3. Negate each component proposition.
4. Preserve the parenthesis scope properly and continue applying if the expression still has a negation of a subgroup.

Example:

```text
¬(P ∨ (Q ∧ R))
≡ ¬P ∧ ¬(Q ∧ R)       (De Morgan)
≡ ¬P ∧ (¬Q ∨ ¬R)      (De Morgan)
```

The result shows that the original expression is false only when `P` is true or when both `Q` and `R` are true. The transformation has pushed negation down to each atomic proposition.

### Example of factoring and simplifying an expression

Consider the expression:

```text
(P ∧ Q) ∨ (P ∧ ¬Q)
≡ P ∧ (Q ∨ ¬Q)       (phân phối)
≡ P ∧ T              (luật bù)
≡ P                  (luật đồng nhất)
```

Therefore, even though the original expression appears to depend on `Q`, the final value depends only on `P`.

## 5. Applications in program conditions

In programs, Boolean expressions often combine multiple conditions. De Morgan's laws help write negated conditions accurately and can make code easier to read.

Suppose a request is accepted only when the user is logged in and the account is active:

```java
boolean canAccess = isLoggedIn && isActive;
```

The negation of the access condition is:

```java
boolean cannotAccess = !isLoggedIn || !isActive;
```

This is precisely:

```text
¬(isLoggedIn ∧ isActive)
≡ ¬isLoggedIn ∨ ¬isActive
```

Another example: an operation is blocked if the user is not an administrator or the session has expired. The condition allowing the operation is the negation of the blocking condition:

```java
boolean blocked = !isAdmin || sessionExpired;
boolean allowed = isAdmin && !sessionExpired;
```

The expression `allowed` is derived from `¬(!isAdmin ∨ sessionExpired)` by De Morgan's law and double negation.

### Distinguishing “at least one” and “all”

- “At least one condition is true” corresponds to disjunction `P ∨ Q ∨ R`.
- “All conditions are true” corresponds to conjunction `P ∧ Q ∧ R`.
- “None of the conditions is true” corresponds to `¬P ∧ ¬Q ∧ ¬R`.
- “Not all conditions are true” corresponds to `¬P ∨ ¬Q ∨ ¬R`.

Distinguishing the last two sentences is very important: “none of the conditions is true” is stronger than “not all conditions are true”. With `P` true and `Q` false, the second sentence is true while the first sentence is false.

## 6. Transforming expressions and normalization

Equivalence laws can be combined to bring an expression into a normal form. Two commonly used forms are:

- **Disjunctive normal form (DNF):** a disjunction of conjunction groups, for example `(P ∧ Q) ∨ (¬P ∧ R)`.
- **Conjunctive normal form (CNF):** a conjunction of disjunction groups, for example `(P ∨ Q) ∧ (¬P ∨ R)`.

Distributive laws support converting between forms; De Morgan's laws support pushing negation inward. Normalization is useful when comparing expressions, building SAT solvers, optimizing logic circuits, or generating automated test conditions.

Example of converting an expression to CNF:

```text
¬(P ∧ (Q ∨ R))
≡ ¬P ∨ ¬(Q ∨ R)       (De Morgan)
≡ ¬P ∨ (¬Q ∧ ¬R)      (De Morgan)
≡ (¬P ∨ ¬Q) ∧ (¬P ∨ ¬R)  (phân phối)
```

At every step, the new expression is logically equivalent to the previous expression. Therefore the final result preserves the true/false behavior of the original expression.

## 7. How to prove a logical identity

There are two common ways to prove two expressions are equivalent.

**Method 1: Construct a truth table.** List all value assignments for the component propositions, compute the values of both expressions in each row, and then compare. If the two result columns are identical in every row, the two expressions are equivalent. With `n` independent propositions, the table has `2^n` rows; this method is clear but laborious when `n` is large.

**Method 2: Transform using known laws.** Replace part of an expression with an equivalent expression step by step according to each law, clearly stating the applied law. If one side can be transformed into the other side, the identity is proved. One must ensure each step preserves equivalence and does not omit assumptions.

Proof example:

```text
¬(P ⇒ Q)
≡ ¬(¬P ∨ Q)          (định nghĩa kéo theo)
≡ ¬¬P ∧ ¬Q           (De Morgan)
≡ P ∧ ¬Q             (phủ định kép)
```

The result shows that the negation of “if P then Q” is precisely the case “P is true and Q is false” — the only case that makes implication false.

## 8. Common mistakes

1. **Only changing the operator while forgetting to negate each component.** `¬(P ∧ Q)` must become `¬P ∨ ¬Q`, not `P ∨ Q`.
2. **Changing to the wrong operator.** The negation of conjunction turns into disjunction; the negation of disjunction turns into conjunction.
3. **Negating the wrong scope.** In `¬(P ∨ (Q ∧ R))`, the negation sign applies to the entire group inside the first parentheses.
4. **Confusing “not all” with “none”.** The two expressions are respectively `¬(P ∧ Q)` and `¬P ∧ ¬Q`; they are not equivalent.
5. **Treating `OR` as always exclusive.** In standard propositional logic, `∨` is inclusive disjunction; when both `P` and `Q` are true, `P ∨ Q` is still true.
6. **Transforming based on code syntax without considering semantics.** The laws here apply to pure Boolean values. If an expression calls functions with side effects, changing the evaluation order or number of evaluations can alter program behavior.

In SQL, the `NULL` value can lead to three-valued logic (TRUE, FALSE, UNKNOWN). In that case, one should not assume a two-valued Boolean truth table applies without considering the semantics of the database management system.

## 9. Self-check

1. What is the negation of `P ∧ Q`? Answer: `¬P ∨ ¬Q`.
2. What is the negation of `P ∨ Q`? Answer: `¬P ∧ ¬Q`.
3. Which expression is `¬(P ⇒ Q)` equivalent to? Answer: `P ∧ ¬Q`.
4. What does “not all three checks passed” mean? At least one of the three checks did not pass.
5. Why can `P ∨ (P ∧ Q)` be replaced by `P`? Because this is the absorption law and the two expressions have the same truth value in all cases.
6. To prove two expressions are equivalent using a truth table, what is required? The two result columns must be identical under all value assignments.

When handling a complex condition, identify the scope of negation first, apply De Morgan's laws layer by layer, and then simplify using equivalence laws. This controlled approach helps avoid errors when flipping `AND`/`OR`, while also providing a basis to prove that Boolean expressions in programs preserve their meaning.