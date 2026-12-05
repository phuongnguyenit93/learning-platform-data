# Propositions, definitions, hypotheses, theorems, and proofs

In the **Mathematical Foundations Map** chapter, this lesson establishes how to read and construct a mathematical argument: identifying what is being asserted, understanding terminology precisely, determining the conditions permitted for use, and then proving the conclusion through valid reasoning steps.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. The skills to cultivate are reasoning about correctness, analyzing algorithm growth, and modeling problems with mathematical notation and structures. Those skills all rely on stating propositions clearly and proving what one asserts.

After this lesson, learners can:

- Distinguish propositions, predicates, definitions, hypotheses, and conclusions.
- Read a statement with quantifiers and correctly identify the value domain.
- Write a theorem in terms of conditions and conclusions, while distinguishing the forward direction, converse, and equivalence statements.
- Choose an appropriate proof method and know how to use counterexamples to refute universal statements.
- Present a proof with sufficient justification for others to check step by step.

## 1. Components of a mathematical argument

An argument usually begins with already-defined concepts and accepted or previously proved propositions. From there, we state hypotheses, reason, and arrive at a conclusion.

| Component | Role | Question to answer |
|---|---|---|
| Proposition | A statement with a definite true or false value | What are we asserting? |
| Definition | Precisely specifies the meaning of a term | What does this term mean? |
| Hypothesis | A condition given or temporarily accepted within the scope of the argument | What are we permitted to use? |
| Conclusion | What needs to be deduced from the hypotheses | What must we prove? |
| Theorem | A mathematical proposition established by a proof | Which conclusion has been proved under which conditions? |
| Proof | A chain of valid deductions from premises to conclusion | Why must the conclusion necessarily be true? |

These components are related but do not replace one another. A definition clarifies the meaning of a concept; it does not automatically prove every property of that concept. A hypothesis allows us to begin reasoning; it is not the conclusion to be proved. An example illustrates how a statement works; it does not replace a proof for all cases.

## 2. Propositions and predicates

### 2.1. What is a proposition?

A **proposition** is a declarative statement whose truth value, under a specified interpretation and domain of discourse, can be determined as true or false. According to classical logic, each proposition has exactly one of two truth values: true or false.

Examples:

- "The number 8 is even" is a true proposition.
- "The number 9 is divisible by 2" is a false proposition.
- "Every prime number greater than 2 is odd" is a true proposition.

Questions, imperative sentences, or exclamations are not propositions because they do not assert something with a true or false value. For instance, "Compute the sum of two numbers" is a request, not a proposition.

A sentence that looks like a declarative statement may still lack a determinate truth value if context is missing. For instance, "This number is very large" leaves unclear which number "this number" is and by what criterion "very large" is understood. To use it in a proof, one must specify the object and concrete criterion.

### 2.2. Predicates and open statements

An expression containing variables, such as `P(x): x > 5`, is often called a **predicate** or open statement. When we do not know what `x` is and have not quantified the variable, we cannot yet conclude whether the expression is true or false.

There are two common ways to turn a predicate into a proposition:

1. Substitute a specific value for the variable. `P(8)` is a true proposition, while `P(3)` is a false proposition.
2. Use quantifiers to speak about values in a definite domain.

The two basic quantifiers are:

- `∀x ∈ S, P(x)`: for every element `x` belonging to set `S`, `P(x)` is true.
- `∃x ∈ S, P(x)`: there exists at least one element `x` belonging to set `S` such that `P(x)` is true.

For example, `∀n ∈ ℤ, n² ≥ 0` is a true proposition. The proposition `∃n ∈ ℤ, n² = 2` is false because no integer squares to 2.

**The value domain is part of the statement.** The sentence "every number has a square root" can be true if "number" refers only to non-negative real numbers and refers to the principal square root; it is false if the domain is all real numbers. When stating a theorem, one must state the domain under consideration clearly or specify it through unambiguous context.

### 2.3. Quantifier order changes meaning

Quantifiers cannot be swapped arbitrarily. Consider two statements:

\[
\forall x \in \mathbb{Z},\; \exists y \in \mathbb{Z}: y > x
\]

This statement is true: for each integer `x`, we can choose `y = x + 1`.

Meanwhile,

\[
\exists y \in \mathbb{Z},\; \forall x \in \mathbb{Z}: y > x
\]

is false: there is no single fixed integer greater than all integers.

When reading specifications in computer science, quantifier order can determine whether a requirement refers to a single value shared across all inputs or a value that can vary with each input.

## 3. Definitions: fixing the meaning of terms

A **definition** specifies precisely how a mathematical term is understood within the scope under consideration. Definitions help eliminate ambiguity and allow replacing a concept with the corresponding formal condition when reasoning.

For example, for `n ∈ ℤ`:

- `n` is an **even number** if and only if there exists `k ∈ ℤ` such that `n = 2k`.
- `n` is an **odd number** if and only if there exists `k ∈ ℤ` such that `n = 2k + 1`.

From the definition of an even number, when knowing `n` is even, we are permitted to write `n = 2k` for some integer `k`. This is the transition from ordinary language to an expression that can be manipulated in a proof.

A good definition should:

- Clearly state the object being defined and the domain under consideration.
- Give a condition precise enough to test whether an object falls under the concept.
- Avoid using the term being defined itself in a way that makes reasoning circular.
- Use consistent notation and explain variables and sets appearing in the definition.

Example of an injective function: a function `f: A → B` is **injective** if

\[
\forall x_1, x_2 \in A,\quad f(x_1) = f(x_2) \Rightarrow x_1 = x_2.
\]

This definition says that two inputs having the same output must be the same input. When proving a function is injective, we must start from the condition `f(x₁) = f(x₂)` and deduce `x₁ = x₂`.

Definitions are usually not proved like theorems; they establish how terms are used. Nevertheless, properties deduced from definitions still require reasoning. For example, after defining even numbers, the proposition "the sum of two even numbers is an even number" still needs to be proved.

## 4. Hypotheses and conclusions

A **hypothesis** is a condition given or temporarily accepted in an argument. A **conclusion** is what needs to be deduced. For a statement of the form "if `P` then `Q`", we write:

\[
P \Rightarrow Q.
\]

Here `P` is the hypothesis and `Q` is the conclusion. A theorem can have multiple hypotheses:

\[
(P_1 \land P_2 \land \cdots \land P_k) \Rightarrow Q.
\]

This means that if all conditions `P₁, P₂, ..., Pₖ` are true together, then `Q` must be true.

Example:

> If `n` is an even integer, then `n²` is an even integer.

The hypothesis is `n ∈ ℤ` and `n` is even. The conclusion is `n²` is even. The condition `n ∈ ℤ` is very important because the concept of even/odd in this statement is defined for integers.

When stating a theorem, check:

1. Which domain do the objects belong to: integers, real numbers, sets, graphs, or another structure?
2. Which conditions must hold before applying the theorem?
3. What is the exact conclusion? Is it asserting something stronger than what the hypotheses permit?
4. Are there implicit conditions such as a non-zero denominator, non-empty set, or finite graph that need to be stated?

Do not omit hypotheses when applying a theorem. If a theorem is only true for positive integers, we cannot automatically use it for all real numbers.

## 5. Theorems and forms of logical statements

A **theorem** is a mathematical proposition that has been proved from definitions, axioms, hypotheses, and previously established results. A statement without a proof may be a conjecture, but should not yet be presented as an established theorem.

In mathematical literature, several common names are encountered:

- **Lemma:** an intermediate result proved to support proving another result.
- **Theorem:** a result considered important or needing independent use.
- **Corollary:** a result deduced relatively directly from an existing theorem.
- **Proposition:** a proved result, usually with a smaller scope or role than a main theorem in the document.

These names describe presentation roles; all results asserted to be true require valid justification.

### 5.1. Implication statements

The proposition `P ⇒ Q` is false only in the case where `P` is true and `Q` is false. When `P` is false, the implication statement is still considered true in classical logic. Therefore, a conditional theorem does not assert that `Q` is true in all circumstances; it only guarantees `Q` when the hypotheses `P` are satisfied.

Example:

> If an integer is divisible by 4, then that number is even.

The statement is true. However, the converse "if an integer is even, then that number is divisible by 4" is false, because `2` is even but not divisible by `4`.

Therefore, from `P ⇒ Q` one cannot automatically deduce `Q ⇒ P`.

### 5.2. Equivalence statements

The notation `P ⇔ Q` means both directions are true:

\[
P \Leftrightarrow Q
\quad\text{is equivalent to}\quad
(P \Rightarrow Q) \land (Q \Rightarrow P).
\]

We say `P` is a sufficient condition for `Q` and `Q` is a necessary condition for `P` when `P ⇒ Q`. If `P ⇔ Q`, each condition is both necessary and sufficient for the other.

For example, for an integer `n`, the statement "`n` is even if and only if `n²` is even" must be proved in both directions:

- If `n` is even, then `n²` is even.
- If `n²` is even, then `n` is even.

Proving only one direction is not enough to conclude that two propositions are equivalent.

### 5.3. Negation of quantified propositions

The negations of universal and existential quantifiers are determined as follows:

\[
\neg(\forall x \in S, P(x)) \equiv \exists x \in S: \neg P(x),
\]

\[
\neg(\exists x \in S: P(x)) \equiv \forall x \in S, \neg P(x).
\]

Therefore, to refute the statement "every element of `S` has property `P`", one only needs to find one element in `S` that does not have that property. That element is called a **counterexample**.

## 6. What is a proof?

A **proof** is a finite sequence of valid reasoning steps, in which each step is based on hypotheses, definitions, axioms, logical rules, or previously proved results. The sequence of deductions must be sufficient for the reader to see that the conclusion cannot be false if the initial premises are true.

A proof is not just an intuitive explanation. Diagrams, empirical data, or multiple examples can help form a conjecture, but by themselves they do not prove a statement true for all objects in the domain under consideration.

### 6.1. Direct proof

To prove `P ⇒ Q` directly, we assume `P` is true and then use definitions and known results to deduce `Q`.

**Example: The sum of two even integers is an even integer.**

Assume `a` and `b` are two even integers. By definition, there exist `k, m ∈ ℤ` such that `a = 2k` and `b = 2m`. Then:

\[
a + b = 2k + 2m = 2(k + m).
\]

Since `k + m ∈ ℤ`, the sum `a + b` has the form `2t` with `t ∈ ℤ`. By definition, `a + b` is an even number. Thus the sum of two even integers is always an even integer.

The important point of the proof is using the exact definition of an even number and verifying that `k + m` remains in the integer domain.

### 6.2. Proof by contrapositive

To prove `P ⇒ Q`, we can prove the contrapositive proposition `¬Q ⇒ ¬P`. These two propositions are logically equivalent.

**Example: If `n²` is an odd integer, then `n` is an odd integer.**

We prove the contrapositive: if `n` is even, then `n²` is even. Assume `n = 2k` with `k ∈ ℤ`. Then:

\[
n^2 = (2k)^2 = 4k^2 = 2(2k^2).
\]

Since `2k²` is an integer, `n²` is even. Therefore, by the equivalence between a proposition and its contrapositive, if `n²` is odd then `n` is not even. Every integer is either even or odd, so `n` is odd.

### 6.3. Proof by contradiction

In a proof by contradiction, we assume what needs to be proved is false, and then deduce a contradiction with a hypothesis, definition, or known result. Because assuming the negation leads to a contradiction, the original conclusion must be true.

When needing to prove `P ⇒ Q`, we can assume `P` is true and `Q` is false, then find a contradiction. One must point out where the contradiction lies; simply saying "this is absurd" without explanation is not yet a complete proof.

### 6.4. Proof by cases

If the domain under consideration is partitioned into cases covering all possibilities, we can prove the conclusion in each case. Two things must be verified:

- The stated cases cover the entire domain under consideration.
- The conclusion is proved in each case.

For example, when examining an integer `n`, we can split into two cases: `n` even and `n` odd. This split is exhaustive because under division with remainder by 2, every integer has remainder 0 or 1.

### 6.5. Proof of existence

To prove `∃x ∈ S: P(x)`, the most direct way is to give a specific object `x₀ ∈ S` and verify that `P(x₀)` is true.

For example, the statement "for every integer `n`, there exists an integer greater than `n`" is proved by choosing `m = n + 1`. We have `m ∈ ℤ` and `m > n`, so the desired object exists.

An existence proof can also avoid pointing directly to the object, but in that case there must be a valid argument sufficient to establish existence. In computer science, if the goal is to build an algorithm, proving only that an object exists without providing a way to find the object may not meet implementation requirements.

### 6.6. Proof of uniqueness

To prove that an object satisfying a condition is unique, two parts are usually performed:

1. Prove there is at least one object satisfying the condition.
2. Assume there are any two objects simultaneously satisfying the condition and prove they are equal.

The first part establishes existence; the second part rules out the possibility of two distinct solutions. Proving existence alone is not enough to conclude uniqueness.

### 6.7. Proof by mathematical induction

Mathematical induction is often used to prove that a proposition `P(n)` is true for all natural numbers from a starting value `n₀` onward. A standard inductive proof has two steps:

1. **Base case:** prove `P(n₀)` is true.
2. **Inductive step:** take an arbitrary `k ≥ n₀`, assume `P(k)` is true, and prove `P(k + 1)` is true.

When both steps are valid, we conclude `P(n)` is true for all `n ≥ n₀` in the natural number domain under consideration.

Example, proving the sum `1 + 2 + ... + n = n(n + 1)/2` for all `n ≥ 1`:

- Base case `n = 1`: both sides equal 1.
- Assume the formula holds for `n = k`, i.e., `1 + 2 + ... + k = k(k + 1)/2`.
- Then:

  \[
  \begin{aligned}
  1 + 2 + \cdots + k + (k+1)
  &= \frac{k(k+1)}{2} + (k+1) \\
  &= \frac{(k+1)(k+2)}{2}.
  \end{aligned}
  \]

  This is precisely the formula at `n = k + 1`.

Thus the formula is true for all integers `n ≥ 1`. Do not skip the base case or only check a few initial values; the inductive hypothesis must be used to prove the next step.

## 7. Counterexamples: how to refute a universal assertion

A statement of the form `∀x ∈ S, P(x)` needs only one counterexample to prove it is false. The counterexample must belong to the exact domain `S` and make `P(x)` false.

For example, the following assertion is false:

> For every integer `n`, if `n² > 4`, then `n > 2`.

Choose `n = -3`. We have `n² = 9 > 4`, yet `-3` is not greater than `2`. Therefore `n = -3` is a counterexample and the given assertion is false.

When looking for a counterexample, one should try boundary values, negative values, 0, the smallest value in the domain, and cases with special structure. However, a counterexample only refutes the statement; it does not automatically tell what revised statement will be true.

## 8. Comprehensive example: proving a function is injective

Consider the function:

\[
f: \mathbb{Z} \to \mathbb{Z},\qquad f(n) = 2n + 1.
\]

We want to prove `f` is injective. By definition, we need to prove that for all `a, b ∈ ℤ`, if `f(a) = f(b)`, then `a = b`.

**Proof.** Take arbitrary `a, b ∈ ℤ` and assume `f(a) = f(b)`. By the formula of the function:

\[
2a + 1 = 2b + 1.
\]

Subtracting 1 from both sides and dividing by 2 gives `a = b`. Since `a` and `b` were chosen arbitrarily, the condition in the definition of injectivity is satisfied. Therefore `f` is injective.

This example illustrates a commonly used workflow: read the definition of the property to be proved, translate the definition into a logical goal, take arbitrary objects in the right domain, and reason from the hypothesis to the goal.

## 9. Example linked to algorithm growth analysis

Complexity statements are also mathematical propositions and must state conditions clearly. For instance, to prove `T(n) = 3n + 2` belongs to `O(n)` with `n` being a positive integer, we use the definition:

\[
T(n) \in O(n)
\quad\text{if there exist } c > 0, n_0 \text{ such that}
\quad 0 \le T(n) \le cn
\]

for all `n ≥ n₀`.

Choose `c = 5` and `n₀ = 1`. For all `n ≥ 1`:

\[
0 \le 3n + 2 \le 5n,
\]

because `2 ≤ 2n`. We have exhibited constants satisfying the definition, so `3n + 2 ∈ O(n)`.

The thing to remember is that a remark like "this algorithm runs linearly" must be turned into a statement with a clear input domain, measured quantity, computation model, and conditions. Only then can it be proved using inequalities or appropriate reasoning.

## 10. How to write an easily verifiable proof

A good proof does not have to be long. It needs sufficient justification, the right domain, and no skipped important reasoning steps. One can follow this workflow:

1. **Rewrite the goal:** determine the exact proposition to be proved, including the value domain and quantifiers.
2. **List hypotheses:** clearly record the given facts and applicable conditions.
3. **Expand relevant definitions:** replace terms with formal conditions when that helps reasoning.
4. **Choose a strategy:** direct proof, contrapositive, contradiction, splitting into cases, existence/uniqueness proof, or induction.
5. **Present step by step:** for each transformation, ensure that step follows from hypotheses, definitions, logical rules, or known results.
6. **Check against the conclusion:** verify that what was just proved is exactly the original goal, not a similar-looking proposition or only one direction of the statement.

Before finishing, self-check:

- Are the domains of all variables clear?
- Were all necessary hypotheses used, and were no new hypotheses accidentally added?
- Are quantifiers in the right order and with the right scope?
- If the statement has the form "if and only if", have both directions been proved?
- Is every division, simplification, or transformation valid in the case under consideration?
- If using induction, are both the base case and inductive step complete?
- Does the conclusion follow logically from the preceding steps?

## 11. Common reasoning errors

| Error | Why is it invalid? | How to fix |
|---|---|---|
| Using a few examples to prove a "for all" proposition | Some true cases do not guarantee all cases are true | Use a general proof; use a counterexample if refuting |
| Reversing the implication direction | `P ⇒ Q` does not automatically allow deducing `Q ⇒ P` | Prove the converse separately or only conclude the proved direction |
| Forgetting the value domain | An expression can be true on one domain yet false on another | State the domain of each variable and check every operation |
| Using the statement to be proved itself as justification | Circular reasoning provides no independent justification | Trace back to definitions, axioms, or previously proved results |
| Dividing by an expression that can equal 0 | The transformation is not equivalent in the case where the denominator is 0 | Prove the denominator is non-zero or separate the denominator-equals-0 case |
| Proving only existence when uniqueness is required | There may be multiple objects satisfying the condition simultaneously | Additionally prove that any two satisfying objects are equal |
| Skipping the inductive base case | There is no starting point to apply the inductive step | Prove the proposition at the starting value first |

When detecting an error, identify the first step no longer guaranteed by preceding justifications. Fixing that exact step is usually clearer than rewriting the entire proof without knowing where the reasoning went wrong.

## 12. Connection to computer science thinking

In computer science, propositions and proofs appear when specifying data, verifying functions, analyzing algorithms, and reasoning about program state.

- **Specification:** input and output conditions can be written as propositions. A function only guarantees its result when its precondition is satisfied.
- **Correctness:** proving an algorithm returns a result satisfying the postcondition for all valid inputs. For loops, a loop invariant is a proposition that must be proved true at initialization, preserved after each iteration, and strong enough to imply the result upon termination.
- **Data structures:** properties such as the ordering of a search tree or uniqueness of keys must be stated precisely and maintained across update operations.
- **Complexity:** assertions about `O`, `Ω`, or `Θ` must be proved from definitions using appropriate bounds and constants.
- **Modeling:** quantifiers, implication relations, and definitions help turn natural-language requirements into conditions that can be analyzed or verified.

When a software requirement is phrased as "every element is unique" or "the result is always sorted", translate it into a proposition with a clear domain, conditions, and quantifiers. Then determine what evidence is needed to guarantee that property. This is the foundation for moving from a program that seems to run right on a few examples to a grounded argument about correctness.

## 13. Key takeaways

- A proposition is a declarative statement with a definite true or false value in a clear domain and interpretation.
- A definition fixes the meaning of a term; a hypothesis provides conditions for reasoning; a conclusion is what needs to be deduced.
- A theorem is a result established by proof. An implication proposition only guarantees the conclusion when hypotheses hold; an equivalence requires proving both directions.
- A proof must rely on valid justifications. Examples help illustrate, whereas a single counterexample suffices to refute a universal assertion.
- Choose a proof method according to the problem structure and always check value domains, quantifiers, hypotheses, and each step of reasoning.
