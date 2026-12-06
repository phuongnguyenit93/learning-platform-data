# Converse, inverse, and contrapositive

From an implication proposition `P → Q`, we can form three related propositions by swapping the two sides or negating one or both sides. Those three forms are commonly called the **converse**, the **inverse**, and the **contrapositive**. They have very similar formulas yet different logical relationships: the contrapositive is equivalent to the original proposition, while the converse is equivalent to the inverse.

Accurately distinguishing these forms is very important when proving theorems, checking a conditional statement, reading specifications, and reasoning about program correctness. If one merely reverses the direction or adds negation signs without examining equivalence relationships, one may draw an unwarranted conclusion.

## 1. The implication proposition as a starting point

Given two propositions `P` and `Q`. The implication proposition:

\[
P\rightarrow Q
\]

is read as “if `P` then `Q`”. `P` is the antecedent (condition), `Q` is the consequent (conclusion). According to the truth table of implication, the proposition is false only when `P` is true and `Q` is false.

For example, consider integers `n` and let:

- `P`: `n` is divisible by 4.
- `Q`: `n` is divisible by 2.

The proposition `P → Q` states: “If an integer is divisible by 4 then that number is divisible by 2”. This is a true proposition for all integers, because every multiple of 4 is a multiple of 2.

From this original proposition, we form three new forms. The meanings of `P` and `Q` must be kept unchanged throughout the transformation process; do not arbitrarily alter the domain of objects or assumptions.

## 2. The three derived proposition forms

With the original proposition `P → Q`, the corresponding forms are:

| Form | Formula | How it is formed |
|---|---|---|
| Converse | `Q → P` | Swap the positions of the antecedent and conclusion |
| Inverse | `¬P → ¬Q` | Negate both the antecedent and conclusion, keeping the same order |
| Contrapositive | `¬Q → ¬P` | Swap the two sides and then negate both |

In some references, the inverse is also called the negation of both sides. This lesson uses the term **inverse** for the formula `¬P → ¬Q` to distinguish it clearly from the **contrapositive** `¬Q → ¬P`.

Applying to the divisibility example:

- **Original:** If `n` is divisible by 4 then `n` is divisible by 2.
- **Converse:** If `n` is divisible by 2 then `n` is divisible by 4.
- **Inverse:** If `n` is not divisible by 4 then `n` is not divisible by 2.
- **Contrapositive:** If `n` is not divisible by 2 then `n` is not divisible by 4.

Both the converse and the inverse are false in this example. Take `n = 6`: the number 6 is divisible by 2 yet not divisible by 4. Therefore, the converse is false. At the same time, 6 is not divisible by 4 yet is divisible by 2, so the inverse is also false. The contrapositive is true: if a number is not divisible by 2 then it is certainly not divisible by 4.

## 3. Truth table of the four propositions

We can determine the relationships among the forms by constructing a truth table. The table below examines every assignment of values to `P` and `Q`.

| `P` | `Q` | `P → Q` (original) | `Q → P` (converse) | `¬P → ¬Q` (inverse) | `¬Q → ¬P` (contrapositive) |
|---|---|---|---|---|---|
| True | True | True | True | True | True |
| True | False | False | True | True | False |
| False | True | True | False | False | True |
| False | False | True | True | True | True |

The two columns `P → Q` and `¬Q → ¬P` are identical in every row. The two columns `Q → P` and `¬P → ¬Q` are also identical in every row. Therefore:

\[
\boxed{P\rightarrow Q\ \equiv\ \neg Q\rightarrow\neg P}
\]

\[
\boxed{Q\rightarrow P\ \equiv\ \neg P\rightarrow\neg Q}
\]

The symbol `≡` denotes logical equivalence: two formulas have the same truth value under every assignment of values to the component propositions.

The key point to remember is that reversing direction and negating are not arbitrary operations. The original proposition pairs equivalently with the contrapositive; the converse pairs equivalently with the inverse.

## 4. Equivalence and non-equivalence relationships

### The original proposition and contrapositive are equivalent

We have:

\[
P\rightarrow Q\ \equiv\ \neg Q\rightarrow\neg P.
\]

This means that proving an implication proposition also proves its contrapositive, and vice versa. The two propositions differ only in phrasing.

For example, the following two statements are equivalent:

- If an integer is divisible by 4 then it is divisible by 2.
- If an integer is not divisible by 2 then it is not divisible by 4.

Therefore, if a direct proof is difficult to carry out, we can try proving the contrapositive. This approach is commonly called **proof by contraposition**.

### The converse and inverse are equivalent to each other

We also have:

\[
Q\rightarrow P\ \equiv\ \neg P\rightarrow\neg Q.
\]

Therefore, the converse and the inverse always have the same truth value. If one proposition is true then the other is true; if one proposition is false then the other is false.

### The converse is not equivalent to the original proposition

In general:

\[
P\rightarrow Q\ \not\equiv\ Q\rightarrow P.
\]

The original proposition states that `P` is a sufficient condition for `Q`, whereas the converse states that `Q` is a sufficient condition for `P`. These two requirements differ. A conclusion can be true for many different conditions, so knowing `Q` is true is not enough to assert that `P` is true.

For example, divisibility by 4 guarantees divisibility by 2, but divisibility by 2 does not guarantee divisibility by 4. The number 6 is a counterexample to the converse.

## 5. Counterexamples and evaluating a proposition

To prove an implication proposition false, it suffices to find one case where the antecedent is true and the conclusion is false. Such a case is called a counterexample.

For each form, the condition creating a counterexample is:

| Form | Case making the proposition false |
|---|---|
| Original `P → Q` | `P` true, `Q` false |
| Converse `Q → P` | `Q` true, `P` false |
| Inverse `¬P → ¬Q` | `P` false, `Q` true |
| Contrapositive `¬Q → ¬P` | `Q` false, `P` true |

The false cases of the original proposition and the contrapositive coincide. The false cases of the converse and the inverse also coincide. This is another way to check the two equivalent pairs.

When finding a counterexample, the defined domain of the statement must be preserved. If the proposition speaks about all integers, the counterexample must be an integer. If the proposition speaks about users in a system, the provided data must satisfy the input conditions of that system.

A single example can refute a universal proposition, but cannot by itself prove a universal proposition true. To prove it true, reasoning is needed for all cases within the defined scope.

## 6. Proof by contraposition

Proof by contraposition is the method of proving `P → Q` by proving the equivalent proposition `¬Q → ¬P`.

The procedure consists of the steps:

1. Identify the antecedent `P` and conclusion `Q` of the proposition to be proved.
2. Negate the conclusion to obtain `¬Q`.
3. From the hypothesis `¬Q`, reason to prove `¬P`.
4. Conclude `¬Q → ¬P` is true, hence `P → Q` is true because the two propositions are equivalent.

**Example:** Prove that if `n²` is odd then `n` is odd, where `n` is an integer.

Let:

- `P`: `n²` is odd.
- `Q`: `n` is odd.

We prove the contrapositive: if `n` is not odd then `n²` is not odd. For integers, `n` not odd means `n` is even. Then there exists an integer `k` such that `n = 2k`. It follows that:

\[
n^2=(2k)^2=4k^2=2(2k^2).
\]

Since `2k²` is an integer, `n²` is even. We have proved `¬Q → ¬P`, therefore the original proposition `P → Q` is true.

This method is not proving by arbitrarily assuming the opposite and searching for a contradiction. We are proving an equivalent implication proposition, with the antecedent being the negation of the conclusion and the conclusion being the negation of the antecedent.

## 7. Distinguishing proof by contraposition from proof by contradiction

The two methods are related yet not identical.

**Proof by contraposition** converts the goal `P → Q` into the equivalent goal `¬Q → ¬P`. We assume `¬Q` and deduce `¬P`.

**Proof by contradiction** aims to prove a proposition `R`: we assume `¬R` and then derive a contradiction. From that contradiction, we conclude `R` is true.

In proof by contraposition, we do not necessarily have to produce a contradiction; we only need to deduce the negation of the antecedent. In proof by contradiction, a contradiction is the core step. A proof by contraposition can sometimes be presented in the form of a proof by contradiction, but the logical goals of the two ways of reasoning are different.

## 8. Applications in specifications and programming

The three proposition forms frequently appear when writing conditions, validating data, and proving program correctness.

### Conditions and input validation

Suppose a system requires: “If a user is granted admin privileges then the account must be authenticated”. Let:

- `P`: the user is granted admin privileges.
- `Q`: the account is authenticated.

The rule is `P → Q`. The three related forms are:

- Converse: if the account is authenticated then the user is granted admin privileges (`Q → P`).
- Inverse: if the user is not granted admin privileges then the account is not authenticated (`¬P → ¬Q`).
- Contrapositive: if the account is not authenticated then the user is not granted admin privileges (`¬Q → ¬P`).

In a real system, a user can be authenticated without being an administrator. Therefore the converse cannot be inferred from the original rule. A user who is not authenticated cannot be granted admin privileges is the content of the contrapositive and is logically equivalent to the original rule.

### Boolean expressions

The implication `P → Q` is equivalent to `!p || q`. The converse and inverse can be checked respectively with `!q || p` and `p || !q`; the contrapositive can be written `q || !p`.

```java
static boolean implies(boolean p, boolean q) {
    return !p || q;
}

static boolean converse(boolean p, boolean q) {
    return !q || p;
}

static boolean inverse(boolean p, boolean q) {
    return p || !q;
}

static boolean contrapositive(boolean p, boolean q) {
    return q || !p;
}
```

Where:

- `implies(p, q)` computes `P → Q`.
- `converse(p, q)` computes `Q → P`.
- `inverse(p, q)` computes `¬P → ¬Q`.
- `contrapositive(p, q)` computes `¬Q → ¬P`.

For all Boolean values, `implies(p, q)` must produce the same result as `contrapositive(p, q)`, and `converse(p, q)` must produce the same result as `inverse(p, q)`. These are two relationships that can be verified by truth tables or by exhaustive testing of all four cases.

### Specifications and algorithm proofs

A program specification often takes the form: “If precondition `P` holds and the program terminates then postcondition `Q` must hold”. When needing to prove the implication between two conditions, we can try proving the contrapositive. For instance, instead of directly proving that an output has property `Q` when the input satisfies `P`, it is sometimes easier to assume the output lacks `Q` and then show the input could not have satisfied `P`.

However, the input domain, program state, and data type assumptions must be properly specified. A proof over mathematical integers does not automatically cover every value of a finite `int` type. The implementation must ensure operations do not overflow and conditions are evaluated on the right state.

## 9. Common errors

**Assuming the converse is always true when the original proposition is true.** This is the error of reversing implication. One must prove `Q → P` independently or find a counterexample.

**Confusing the inverse with the contrapositive.** `¬P → ¬Q` is the inverse; `¬Q → ¬P` is the contrapositive. The order of negation and swapping is very important.

**Assuming the inverse is equivalent to the original proposition.** The inverse is equivalent to the converse. The form equivalent to the original proposition is the contrapositive.

**Using a few examples to prove a universal statement.** True examples only illustrate; to refute a universal proposition, one valid counterexample suffices; to prove it true, reasoning over the entire domain is required.

**Ignoring the domain.** A statement can be true over integers yet false over another domain or when assumptions change. Each transformation must preserve the domain and applicability conditions.

**Equating proof by contraposition with proof by contradiction.** Identify the goal of the reasoning: deducing `¬P` from `¬Q`, or deriving a contradiction from assuming the negation of the entire conclusion.

## 10. Self-check

1. For the proposition `P → Q`, write the formulas of the converse, inverse, and contrapositive.
2. Which pairs of propositions are equivalent to each other? Explain using a truth table.
3. Given `P`: “`n` is divisible by 6” and `Q`: “`n` is divisible by 3”. Write the four proposition forms and find a counterexample for the converse.
4. Why can the contrapositive be used to prove the original implication proposition?
5. Distinguish proof by contraposition and proof by contradiction.
6. In Java, why must `implies(p, q)` and `contrapositive(p, q)` return the same result for every Boolean pair?

**Suggested answers:**

1. Converse: `Q → P`; inverse: `¬P → ¬Q`; contrapositive: `¬Q → ¬P`.
2. `P → Q` is equivalent to `¬Q → ¬P`; `Q → P` is equivalent to `¬P → ¬Q`. The pairs have identical value columns in the truth table.
3. Converse: if `n` is divisible by 3 then `n` is divisible by 6. Take `n = 3`: the antecedent is true while the conclusion is false, so this is a counterexample.
4. Because `P → Q` and `¬Q → ¬P` are logically equivalent, proving one proposition also proves the other.
5. Contraposition proves `¬Q → ¬P`; contradiction assumes the negation of what needs to be proved and derives a contradiction.
6. Because the two formulas represent two equivalent propositions, they have the same truth value under every Boolean assignment.

## Conclusion

For an implication proposition `P → Q`, the converse is `Q → P`, the inverse is `¬P → ¬Q`, and the contrapositive is `¬Q → ¬P`. The original proposition is equivalent to the contrapositive; the converse is equivalent to the inverse. Mastering these two equivalent pairs helps avoid reasoning errors when reversing conditions, while also providing a useful proof method in mathematics and computer science. When applying them, always clearly identify the antecedent, conclusion, and domain before transforming a formula.