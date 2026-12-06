# Conjunctive normal form, disjunctive normal form, and conversion

In the **Propositional Logic** chapter, this lesson presents two commonly used ways of normalizing logical formulas: conjunctive normal form (CNF) and disjunctive normal form (DNF). Learners will recognize the structure of each form, convert formulas using equivalence laws, build normal forms from truth tables, and understand why these forms are useful in modeling as well as in verifying program correctness.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time it trains the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. CNF and DNF help express a logical condition in a structured, regular way, making it convenient for inference, digital circuit design, condition specification, and logical satisfiability problems.

After the lesson, learners can:

- Distinguish literal, clause, term, CNF, and DNF.
- Recognize when a formula is already in conjunctive normal form or disjunctive normal form.
- Use equivalence laws to eliminate implication and biconditional, push negation inward, and distribute conjunction/disjunction.
- Convert a formula to CNF or DNF while preserving its truth value.
- Build canonical normal forms from rows of a truth table.
- Understand the difference between logical equivalence and equisatisfiability in certain transformations used for SAT.

## 1. Reviewing logical connectives

A propositional logic formula is constructed from propositional variables and logical connectives. In this lesson, we use the notations:

| Symbol | Name | Meaning |
|---|---|---|
| `¬P` | Negation | True when `P` is false |
| `P ∧ Q` | Conjunction (AND) | True when both `P` and `Q` are true |
| `P ∨ Q` | Disjunction (OR) | True when at least one of `P`, `Q` is true |
| `P → Q` | Implication | False when `P` is true and `Q` is false |
| `P ↔ Q` | Biconditional | True when `P` and `Q` have the same truth value |

The symbol `⊤` denotes truth (true), and `⊥` denotes contradiction (false). When parentheses are omitted, connective precedence conventions must be followed; to avoid ambiguity, explicit parentheses should be used in multi-level formulas.

A **truth assignment** assigns each propositional variable one of two values `0` (false) or `1` (true). The value of a formula is determined from the assignment and the semantics of the connectives. Two formulas `F` and `G` are **logically equivalent**, denoted `F ≡ G`, if they have the same truth value under every assignment to the variables appearing in the two formulas.

## 2. Literal, clause, and term

These three concepts are the foundation for describing CNF and DNF.

- **Literal:** a propositional variable `p` or its negation `¬p`.
- **Clause:** a disjunction of one or more literals, for example `p ∨ ¬q ∨ r`.
- **Term:** a conjunction of one or more literals, for example `p ∧ ¬q ∧ r`.

A single literal can be viewed simultaneously as a one-literal clause and a one-literal term. In this context, “term” refers to a conjunction component in DNF, not an arithmetic term.

For example, with the formula:

\[
(p \lor \neg q) \land (r \lor s \lor \neg t)
\]

we have two clauses: `(p ∨ ¬q)` and `(r ∨ s ∨ ¬t)`. The two clauses are joined together by conjunction.

With the formula:

\[
(p \land \neg q) \lor (r \land s)
\]

we have two terms: `(p ∧ ¬q)` and `(r ∧ s)`. The two terms are joined together by disjunction.

## 3. Conjunctive normal form (CNF)

**Conjunctive Normal Form** (abbreviated CNF) is a formula structured as a conjunction of clauses; each clause is a disjunction of literals.

General form:

\[
C_1 \land C_2 \land \cdots \land C_m,
\]

where each clause has the form:

\[
C_i = (\ell_{i1} \lor \ell_{i2} \lor \cdots \lor \ell_{ik_i}),
\]

and each `ℓ` is a literal. Example:

\[
(p \lor q \lor \neg r)
\land (\neg p \lor s)
\land (q \lor \neg s).
\]

A CNF formula is true when every clause is true. Each clause only needs at least one true literal; thus the entire formula is a conjunction of disjunctive conditions.

In CNF, negation appears only directly in front of propositional variables, not negating an entire compound expression. For example, `¬(p ∧ q)` is not yet in CNF according to this structural definition; the equivalent formula `¬p ∨ ¬q` is a clause and is already in CNF.

## 4. Disjunctive normal form (DNF)

**Disjunctive Normal Form** (abbreviated DNF) is a formula structured as a disjunction of terms; each term is a conjunction of literals.

General form:

\[
T_1 \lor T_2 \lor \cdots \lor T_n,
\]

where each term has the form:

\[
T_i = (\ell_{i1} \land \ell_{i2} \land \cdots \land \ell_{ik_i}).
\]

Example:

\[
(p \land \neg q)
\lor (r \land s \land \neg t)
\lor (\neg p \land q).
\]

A DNF formula is true when at least one term is true. Each term is a conjunction of conditions, so all literals in that term must be true at the same time.

Similar to CNF, negation in DNF appears only directly in front of variables. The formula `¬(p ∨ q)` is not in DNF, but the equivalent formula `¬p ∧ ¬q` is a term and is already in DNF.

## 5. Comparing CNF and DNF

| Criterion | CNF | DNF |
|---|---|---|
| Outermost structure | Conjunction (`∧`) | Disjunction (`∨`) |
| Inner components | Clauses, each clause is a disjunction of literals | Terms, each term is a conjunction of literals |
| Condition for formula to be true | Every clause is true | At least one term is true |
| Intuitive view | All constraints must be satisfied | Only one condition scenario needs to be satisfied |
| Common applications | SAT solvers, constraints, and logic circuits | Enumerating cases that make a formula true, describing conditional branches |

For example, the same condition can be expressed in both forms:

\[
(p \land \neg r) \lor (q \land \neg r)
\]

is DNF; by the distributive law, the equivalent formula is:

\[
(p \lor q) \land \neg r,
\]

which is CNF.

CNF and DNF are two different structures, yet any propositional formula can be converted into an equivalent CNF formula and an equivalent DNF formula. The equivalent formulas can differ significantly in number of literals and size.

## 6. Equivalence laws used in conversion

Formula conversion must preserve truth values. We use the following equivalence laws.

### 6.1. Eliminating implication and biconditional

Implication can be replaced with negation and disjunction:

\[
P \to Q \equiv \neg P \lor Q.
\]

Biconditional can be replaced with two directions of implication:

\[
P \leftrightarrow Q
\equiv (P \to Q) \land (Q \to P)
\]

or:

\[
(\neg P \lor Q) \land (\neg Q \lor P).
\]

Another representation of biconditional is:

\[
(P \land Q) \lor (\neg P \land \neg Q).
\]

After this step, the formula contains only the operations `¬`, `∧`, `∨`.

### 6.2. De Morgan's laws and double negation

To push negation directly onto variables, use:

\[
\neg(P \land Q) \equiv \neg P \lor \neg Q,
\]

\[
\neg(P \lor Q) \equiv \neg P \land \neg Q,
\]

\[
\neg(\neg P) \equiv P.
\]

Example:

\[
\neg(p \land (q \lor \neg r))
\equiv \neg p \lor \neg(q \lor \neg r)
\equiv \neg p \lor (\neg q \land r).
\]

The result has negations only in front of variables. This intermediate form is called **Negation Normal Form** (NNF).

### 6.3. Distributive laws

To convert to CNF, we need to distribute disjunction over conjunction:

\[
P \lor (Q \land R)
\equiv (P \lor Q) \land (P \lor R).
\]

To convert to DNF, we distribute conjunction over disjunction:

\[
P \land (Q \lor R)
\equiv (P \land Q) \lor (P \land R).
\]

The distributive laws can be applied repeatedly to compound subexpressions, not just single variables.

### 6.4. Commonly used simplification laws

After distribution, a formula may contain redundancies. The following laws help simplify:

| Law | Conjunction | Disjunction |
|---|---|---|
| Idempotence | `P ∧ P ≡ P` | `P ∨ P ≡ P` |
| Identity | `P ∧ ⊤ ≡ P` | `P ∨ ⊥ ≡ P` |
| Domination (annihilator) | `P ∧ ⊥ ≡ ⊥` | `P ∨ ⊤ ≡ ⊤` |
| Complement | `P ∧ ¬P ≡ ⊥` | `P ∨ ¬P ≡ ⊤` |
| Absorption | `P ∧ (P ∨ Q) ≡ P` | `P ∨ (P ∧ Q) ≡ P` |

Commutativity and associativity also allow reordering or regrouping components without changing truth values. When simplifying, equivalence laws must be applied; one must not arbitrarily drop a literal or clause merely because it “looks unnecessary”.

## 7. Procedure for converting a formula to CNF

A general procedure to bring a formula into CNF:

1. **Eliminate `→` and `↔`:** replace them with `¬`, `∧`, `∨` according to equivalence laws.
2. **Convert to NNF:** use De Morgan's laws and double negation so that every negation sign stands only before a variable.
3. **Distribute `∨` over `∧`:** apply `P ∨ (Q ∧ R) ≡ (P ∨ Q) ∧ (P ∨ R)` until the expression becomes a conjunction of clauses.
4. **Simplify:** remove duplicate literals in a clause, duplicate clauses, and redundant parts when equivalence can be proved.
5. **Check structure:** confirm the outermost formula is `∧` of expressions consisting only of `∨` and literals.

### Example: converting a formula to CNF

Consider:

\[
F = \neg(p \to q) \lor (r \land s).
\]

**Step 1 — Eliminate implication.** Since `p → q ≡ ¬p ∨ q`, we have:

\[
F \equiv \neg(\neg p \lor q) \lor (r \land s).
\]

**Step 2 — Push negation inward.** By De Morgan's law and double negation:

\[
F \equiv (p \land \neg q) \lor (r \land s).
\]

**Step 3 — Distribute disjunction over conjunction.** Distribute the two components of the first term one by one:

\[
\begin{aligned}
F &\equiv (p \lor (r \land s))
      \land (\neg q \lor (r \land s)) \\
  &\equiv (p \lor r) \land (p \lor s)
      \land (\neg q \lor r) \land (\neg q \lor s).
\end{aligned}
\]

The result is a CNF consisting of four clauses:

\[
\boxed{(p \lor r) \land (p \lor s)
\land (\neg q \lor r) \land (\neg q \lor s)}.
\]

Each clause is a disjunction of literals and all clauses are joined by conjunction. All transformation steps use equivalence laws, so the resulting formula is logically equivalent to the original `F`.

## 8. Procedure for converting a formula to DNF

The procedure to bring a formula into DNF is similar, except using the distributive law in the reverse direction:

1. **Eliminate `→` and `↔`.**
2. **Convert to NNF.**
3. **Distribute `∧` over `∨`:** apply `P ∧ (Q ∨ R) ≡ (P ∧ Q) ∨ (P ∧ R)` until the expression becomes a disjunction of terms.
4. **Simplify:** remove duplicate literals, duplicate terms, and redundant parts when justified by equivalence.
5. **Check structure:** confirm the outermost formula is `∨` of expressions consisting only of `∧` and literals.

### Example: converting a formula to DNF

Consider the CNF formula:

\[
G = (p \lor q) \land \neg r.
\]

Distribute conjunction `∧` over disjunction `∨`:

\[
\begin{aligned}
G &\equiv (p \land \neg r) \lor (q \land \neg r).
\end{aligned}
\]

Result:

\[
\boxed{(p \land \neg r) \lor (q \land \neg r)}.
\]

This is a DNF consisting of two terms. The formula is true when `r` is false and at least one of `p`, `q` is true.

## 9. Canonical normal forms from a truth table

In addition to using equivalence laws and distribution, we can construct CNF and DNF directly from a truth table. The two forms constructed this way are commonly called **canonical forms**: each term or clause contains exactly one literal for each variable under consideration.

### 9.1. Canonical disjunctive normal form from true rows

For each row of the truth table where the formula takes the value `1`, form a **minterm** by taking the conjunction of all variables:

- A variable with value `1` in the row is written in unnegated form.
- A variable with value `0` in the row is written in negated form.

The minterm is true solely at that exact row. Taking the disjunction of all minterms of the true rows yields the canonical DNF.

### 9.2. Canonical conjunctive normal form from false rows

For each row where the formula takes the value `0`, form a **maxterm** by taking the disjunction of all variables:

- A variable with value `1` in the row is written in negated form.
- A variable with value `0` in the row is written in unnegated form.

The maxterm is false solely at that exact row. Taking the conjunction of all maxterms of the false rows yields the canonical CNF.

### 9.3. Example: XOR of two variables

Consider the formula `F = p ⊕ q`, true when the two variables have different values.

| `p` | `q` | `p ⊕ q` | Minterm if true | Maxterm if false |
|---:|---:|---:|---|---|
| 0 | 0 | 0 | — | `p ∨ q` |
| 0 | 1 | 1 | `¬p ∧ q` | — |
| 1 | 0 | 1 | `p ∧ ¬q` | — |
| 1 | 1 | 0 | — | `¬p ∨ ¬q` |

From the two true rows, the canonical DNF is:

\[
F \equiv (\neg p \land q) \lor (p \land \neg q).
\]

From the two false rows, the canonical CNF is:

\[
F \equiv (p \lor q) \land (\neg p \lor \neg q).
\]

The two formulas have different structures yet both represent XOR accurately. This construction method is systematic and useful when the number of variables is small, but a truth table has `2^n` rows for `n` variables and thus quickly grows large as the number of variables increases.

If a formula is always true, there are no false rows to form maxterms; CNF can be represented by `⊤` (empty conjunction). If a formula is always false, there are no true rows to form minterms; DNF can be represented by `⊥` (empty disjunction). This is a logical algebra convention allowing both boundary cases to be handled.

## 10. Distinguishing normal form and canonical normal form

In some literature, “CNF/DNF” is used for general normal forms; “canonical CNF/DNF” refers specifically to the canonical normal form built from all false/true rows of a truth table.

- In **general CNF**, a variable may not appear in a clause; clauses can have different numbers of literals.
- In **canonical CNF**, each maxterm contains every variable exactly once, in positive or negated form.
- In **general DNF**, a term may contain only a subset of the variables.
- In **canonical DNF**, each minterm contains every variable exactly once, in positive or negated form.

For example, `(p ∨ q) ∧ ¬r` is general CNF, but not yet canonical CNF over the variable set `{p, q, r}` because the clause `¬r` does not contain `p` and `q`. The corresponding canonical CNF form can be obtained from the truth table by forming a maxterm for every false row.

A canonical normal form is a structured, regular representation choice, not necessarily the shortest. A general CNF or DNF can be much more compact while still being logically equivalent.

## 11. Equivalence, simplification, and verifying results

A correct conversion must preserve truth values for every assignment. There are several ways to verify:

1. **Cross-check applied laws:** explicitly note at each step which law (implication, De Morgan, distribution, or simplification) was applied.
2. **Use a truth table:** for a small number of variables, compare the result columns of the original formula and the converted formula.
3. **Use two-way transformation:** prove the original formula implies the new formula and vice versa.
4. **Test boundary assignments:** check all variables false, all true, and special combinations. This is a useful sanity check, though it becomes a complete proof only if all assignments are checked.

When simplifying CNF/DNF, distinguish the following rules:

- **Duplicate literals in a clause/term:** `p ∨ p ≡ p`, `p ∧ p ≡ p`.
- **Duplicate clauses/terms:** `C ∧ C ≡ C`, `T ∨ T ≡ T`.
- **A clause containing both `p` and `¬p`:** that clause is always true; the whole CNF can drop that clause because `X ∧ ⊤ ≡ X`.
- **A term containing both `p` and `¬p`:** that term is always false; the whole DNF can drop that term because `X ∨ ⊥ ≡ X`.
- **Absorption:** subsumed redundant parts can be removed, such as `(p) ∧ (p ∨ q) ≡ p` in CNF or `(p) ∨ (p ∧ q) ≡ p` in DNF.

An always-true clause and an always-false term behave differently in the two structures; check the outer conjunction or disjunction carefully before eliminating them.

## 12. Applications in computer science

### 12.1. Propositional satisfiability problem (SAT)

The SAT problem asks whether there exists an assignment of values to variables that makes a logical formula true. Many SAT solvers accept formulas in CNF, often represented as a set of clauses. The solver searches for an assignment that makes all clauses true or concludes that no such assignment exists.

Example:

\[
(p \lor q) \land (\neg p \lor r) \land (\neg q \lor \neg r)
\]

is a CNF formula with three clauses. The solver needs to find an assignment that satisfies all three clauses simultaneously.

### 12.2. Constraints and configuration checking

A configuration requirement can be expressed using propositional logic. For instance:

- `A`: enable authentication.
- `B`: allow remote access.
- `C`: require using a secure connection.

The condition “if remote access is allowed then authentication and a secure connection must be enabled” is written:

\[
B \to (A \land C).
\]

Converting to CNF:

\[
(\neg B \lor A) \land (\neg B \lor C).
\]

The two clauses express two constraints that must be satisfied: either remote access is not enabled, or authentication is enabled; and at the same time either remote access is not enabled, or a secure connection is used.

### 12.3. Digital circuits and conditional expressions

The AND, OR, and NOT operations correspond to basic logic gates. A CNF formula can be implemented in a structure of OR gates for each clause followed by joining outputs with AND; DNF can be implemented with AND gates for each term followed by joining with OR. Which representation is suitable depends on gate count, circuit depth, optimization potential, and design goals.

In programming, a multi-branch condition can be rewritten in CNF or DNF to clarify constraints. However, evaluation order, short-circuiting, and side effects of expressions in a programming language are separate operational issues; logical transformations are safe only when subexpressions have pure semantics or re-evaluation does not alter behavior.

### 12.4. Formula size and the Tseitin transformation

Direct distribution can cause a formula to grow very rapidly. For example, distributing a disjunction across many conjunction groups can produce the product of clause counts; similarly, converting to DNF can produce a very large number of terms. An initially short formula can therefore have an equivalent CNF or DNF that is exponentially longer.

In SAT, a commonly used technique is the **Tseitin transformation**: introducing auxiliary variables for subexpressions and adding clauses that describe the relationship between each auxiliary variable and the corresponding subexpression. This approach produces a CNF whose size typically grows linearly with the size of the original expression, while preserving satisfiability when taking the auxiliary variables into account. It is usually not a replacement for a logically equivalent formula over the original variable set alone; the preserved property is that there exists an extended assignment for the auxiliary variables corresponding to the satisfiability of the original formula.

## 13. Common mistakes during conversion

| Mistake | Consequence | How to avoid |
|---|---|---|
| Distributing in the wrong direction | The new formula is not equivalent | Remember CNF uses `∨` distributed over `∧`; DNF uses `∧` distributed over `∨` |
| Applying De Morgan's law but forgetting to flip the connective | Wrong truth value | When negating conjunction it must become disjunction; negating disjunction must become conjunction |
| Eliminating only the outermost negation | Negations still remain before compound expressions | Bring the entire formula to NNF before distributing |
| Confusing CNF with DNF | The result has the opposite structure from what was requested | Check the outermost connective and the inner structure |
| Dropping a clause/term without a law | Changes the set of satisfying assignments | Simplify only using known equivalence laws |
| Confusing equivalence with equisatisfiability | May use the wrong formula in a proof | Clearly identify auxiliary variables and the preserved property |
| Checking only a few assignments | May miss failing cases | Use a full truth table or general equivalence reasoning |

## 14. Key takeaways

- A literal is a variable or the negation of a variable; a clause is a disjunction of literals; a term is a conjunction of literals.
- CNF is a conjunction of clauses; DNF is a disjunction of terms.
- To perform an equivalent conversion, first eliminate implication/biconditional, push negations onto variables, and then distribute according to the target form.
- CNF uses disjunction distributed over conjunction; DNF uses conjunction distributed over disjunction.
- Canonical DNF can be constructed from true rows and canonical CNF from false rows of a truth table.
- Every equivalence transformation step must preserve truth values; simplify only when justified by a law.
- CNF is useful in SAT and constraint representation, though direct distribution can cause formula size to blow up.
