# Tautologies, contradictions, and satisfiability

When reading a logical formula, we need to know whether that formula is true in all cases, false in all cases, or true only under some truth-value assignments. These three possibilities correspond to a **tautology**, a **contradiction**, and a **satisfiable formula**. They help classify formulas accurately and form the basis for checking constraints, reasoning about programs, and solving the SAT problem in computer science.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, propositional logic provides a language for expressing conditions and checking correctness. This lesson belongs to the **Propositional Logic** chapter, focusing on how to determine whether a formula is satisfiable and how to distinguish a formula that is true under every assignment from one that is true only in certain cases.

After the lesson, you will be able to:

- Identify a truth-value assignment and the value of a formula under that assignment.
- Distinguish tautologies, contradictions, and formulas that are satisfiable but not tautologies.
- Use truth tables or equivalence reasoning to classify formulas.
- Explain the relationship among satisfiability, negation, and tautology.
- Model a group of conditions as a formula and recognize when the conditions cannot be simultaneously true.

## 1. Propositional formulas and truth assignments

A **propositional variable** is a symbol representing a proposition with a truth value of true or false. We commonly use `p`, `q`, `r` to name these variables. A **propositional formula** is constructed from propositional variables, truth constants, and logical connectives such as negation `¬`, conjunction `∧`, disjunction `∨`, implication `⇒`, and biconditional `⇔`.

In classical two-valued logic, each propositional variable takes one of two values:

- `T` (True): true.
- `F` (False): false.

A **truth assignment** specifies a value T or F for each variable appearing in the formula. Once an assignment is given, the value of the entire formula is determined by the truth tables of the connectives.

| p | q | `¬p` | `p ∧ q` | `p ∨ q` | `p ⇒ q` | `p ⇔ q` |
|---|---|---|---|---|---|---|
| T | T | F | T | T | T | T |
| T | F | F | F | T | F | F |
| F | T | T | F | T | T | F |
| F | F | T | F | F | T | T |

In particular, the implication `p ⇒ q` is false only when p is true and q is false. If p is false, the implication is considered true in classical logic, regardless of what value q takes. This is an important convention when classifying formulas that contain implication.

For example, with the formula `p ∨ q`, the assignment `p=T, q=F` makes the formula true; the assignment `p=F, q=F` makes the formula false. Therefore, just looking at the formula's name or a single assignment is not enough to conclude whether it is a tautology or a contradiction.

## 2. Tautology

A formula `φ` is a **tautology** if it is true under every truth assignment for its propositional variables. We write:

\[
\models \varphi
\]

This notation is read as “φ is semantically valid” or “φ is true under every assignment”. No assignment whatsoever can make a tautology false.

### Basic examples

Consider the formula:

\[
p\lor\neg p.
\]

| p | `¬p` | `p ∨ ¬p` |
|---|---|---|
| T | F | T |
| F | T | T |

When p is true, the side `p` is true. When p is false, the side `¬p` is true. Because at least one of the two sides is always true, the formula `p ∨ ¬p` is a tautology. This is the law of excluded middle in classical logic.

Another example is:

\[
(p\land q)\Rightarrow p.
\]

If `p ∧ q` is true then p is certainly true; if `p ∧ q` is false then the implication is also true. Therefore the formula is true under every assignment.

### How to prove a formula is a tautology

One of the following methods can be used:

1. **Construct a truth table:** list all assignments of the variables and verify that the result column is always T.
2. **Equivalence transformation:** use known logical laws to transform the formula into an obvious tautology, such as `T`.
3. **Case-by-case reasoning:** examine the possibilities for a variable or subexpression, and prove that the result is always true.

If a formula has n distinct propositional variables, the full truth table has `2^n` rows. Each row corresponds to one assignment. With a small number of variables, this is an intuitive method; with a large number of variables, enumerating all rows can be time-consuming.

## 3. Contradiction

A formula `φ` is a **contradiction** (always false) if it is false under every truth assignment. There exists no assignment that makes the formula true. We can express this by:

\[
\models \neg\varphi.
\]

This means the negation of φ is a tautology.

### Basic examples

Consider the formula:

\[
p\land\neg p.
\]

| p | `¬p` | `p ∧ ¬p` |
|---|---|---|
| T | F | F |
| F | T | F |

There cannot be an assignment that makes both p and `¬p` true at the same time. Therefore `p ∧ ¬p` is a contradiction. This is the law of non-contradiction.

Another example:

\[
(p\Rightarrow q)\land p\land\neg q.
\]

The part `p ∧ ¬q` is true only when p is true and q is false; precisely in that case, `p ⇒ q` is false. Under every other assignment, at least one of the two components p or `¬q` is false, so the entire conjunction is false. Therefore, there is no assignment that makes all three components true together, and the formula is a contradiction.

A formula containing both `p` and `¬p` is not necessarily a contradiction. For instance, `p ∨ ¬p` is a tautology. One must look at how the components are combined by logical connectives, rather than just counting occurrences of a variable and its negation.

## 4. Satisfiable formulas

A formula `φ` is **satisfiable** if there exists at least one truth assignment that makes it true. We write:

\[
\exists v:\;v(\varphi)=T,
\]

where `v` is a truth assignment and `v(φ)` is the value of φ under that assignment. An assignment that makes a formula true is called a **model** of the formula.

For example, the formula:

\[
p\land q
\]

is satisfiable because the assignment `p=T, q=T` makes the formula true. This formula is not a tautology because other assignments, such as `p=T, q=F`, make it false.

A satisfiable formula is not necessarily true in all cases. The condition “there is at least one true assignment” is weaker than the condition “every assignment is true”.

### Satisfiable formulas that are not tautologies

Consider:

\[
p\lor q.
\]

| p | q | `p ∨ q` |
|---|---|---|
| T | T | T |
| T | F | T |
| F | T | T |
| F | F | F |

There are three assignments that make the formula true, so the formula is satisfiable. However, the last row makes it false; therefore it is not a tautology. A formula that is both satisfiable and not a tautology is commonly called a **contingency**: its value depends on the assignment.

### Relationship among the three concepts

The three concepts are related as follows:

| Formula type | Number of assignments making formula true | Number of assignments making formula false |
|---|---:|---:|
| Tautology | All | 0 |
| Contradiction | 0 | All |
| Satisfiable but not a tautology | At least 1 | At least 1 |

By definition, every tautology is satisfiable in classical propositional logic. A contradiction is unsatisfiable. Therefore, “satisfiable” covers two cases: tautologies and contingencies.

The classification relationship can be visualized with a diagram:

```mermaid
flowchart TD
    A[Công thức mệnh đề] --> B{Có phép gán làm công thức đúng?}
    B -->|Không| C[Hằng sai / Không thỏa được]
    B -->|Có| D{Mọi phép gán đều đúng?}
    D -->|Có| E[Hằng đúng]
    D -->|Không| F[Thỏa được nhưng không hằng đúng]
```

## 5. Relationship between a formula and its negation

Negation helps convert checking one type of formula into checking another type:

- `φ` is a tautology if and only if `¬φ` is a contradiction.
- `φ` is a contradiction if and only if `¬φ` is a tautology.
- `φ` is satisfiable if and only if `¬φ` is not a tautology.
- `φ` is unsatisfiable if and only if `¬φ` is a tautology.

In particular, to prove φ is not a tautology, one only needs to find one assignment that makes φ false. To prove φ is unsatisfiable, one must show that every assignment makes φ false, or prove that the negation of φ is a tautology.

### Example using negation

Given:

\[
\varphi=(p\Rightarrow q)\land p\land\neg q.
\]

We transform:

\[
\begin{aligned}
\neg\varphi
&=\neg\big((p\Rightarrow q)\land p\land\neg q\big)\\
&=\neg(p\Rightarrow q)\lor\neg p\lor q\\
&=(p\land\neg q)\lor\neg p\lor q.
\end{aligned}
\]

The final expression is always true: if p is false then `¬p` is true; if p is true and q is false then `p ∧ ¬q` is true; if p is true and q is true then q is true. Therefore `¬φ` is a tautology and φ is a contradiction.

## 6. Classifying formulas with truth tables

A truth table is a systematic method to check all assignments. Basic procedure:

1. List all distinct propositional variables in the formula.
2. Generate all T/F combinations for the variables. With n variables, there are `2^n` combinations.
3. Create columns for subexpressions according to operator precedence or parenthesis structure.
4. Compute the value of each column from inside out.
5. Read the final column: all T is a tautology; all F is a contradiction; having both T and F is a contingency and therefore satisfiable.

### Example: checking the implication law

We want to classify the formula:

\[
\varphi=(p\Rightarrow q)\Leftrightarrow(\neg p\lor q).
\]

| p | q | `p ⇒ q` | `¬p` | `¬p ∨ q` | `φ` |
|---|---|---|---|---|---|
| T | T | T | F | T | T |
| T | F | F | F | F | T |
| F | T | T | T | T | T |
| F | F | T | T | T | T |

The final column is all T, so the formula is a tautology. The result also shows that implication is equivalent to `¬p ∨ q` in classical propositional logic.

### Reading a truth table to find a model

If a formula is satisfiable, any row with a final value of T is a model. For example, with `p ∨ q`, the rows `(T,T)`, `(T,F)`, and `(F,T)` are three models. The row `(F,F)` is not a model because the formula is false.

When needing to prove a formula is unsatisfiable, the final column must have no T rows. If there is even a single T row, the formula already has a model and is therefore satisfiable.

## 7. Checking satisfiability by search

For a formula with few variables, all assignments can be enumerated. This clarifies the definition and is useful when checking small examples.

```text
function isSatisfiable(formula, variables):
    for each assignment in all T/F assignments of variables:
        if evaluate(formula, assignment) == T:
            return true, assignment
    return false, none
```

If the function finds an assignment that makes the formula true, it returns `true` along with that assignment. This assignment is direct evidence that the formula is satisfiable. If all assignments have been checked without finding one, the formula is unsatisfiable.

With n variables, the number of assignments is `2^n`. Therefore, the brute-force algorithm has a number of evaluations that grows exponentially with the number of variables. This approach is suitable for small formulas, exercises, and verifying examples; for large formulas, specialized SAT algorithms and data structures that support more efficient search are required.

### The SAT problem

**SAT (Boolean satisfiability problem)** asks whether a Boolean formula has at least one assignment that makes it true. A SAT solver can answer:

- `SAT` and provide a satisfying model if a suitable assignment is found.
- `UNSAT` if it is proved that no assignment exists that satisfies the formula.

A satisfying model is evidence that is easy to check: simply substitute the values into the formula and evaluate. An UNSAT result requires a proof process showing that no assignment exists; modern SAT solvers can produce certificates for independent checkers to verify.

SAT is a foundational problem in theoretical computer science. The general version of SAT is NP-complete. That does not mean every instance is equally hard: formula structure, number of variables, number of clauses, and constraints can allow a solver to handle many very large practical problems.

## 8. Application: checking whether a group of conditions can hold together

In software, many rules are expressed as Boolean conditions. Satisfiability helps answer whether there exists a data state that meets all the rules.

### Example: access conditions

Suppose:

- `a`: the user is logged in.
- `m`: the user has an administrator role.
- `r`: the user is granted read permission on the document.

A rule might be: the user can read if logged in and an administrator, or granted read permission:

\[
R=(a\land m)\lor r.
\]

The formula is satisfiable; for example, the assignment `a=T, m=T, r=F` makes R true. The formula is not a tautology because the assignment with all three variables F makes R false. Thus the system has some states that allow reading and some states that do not allow reading.

Suppose another requirement accidentally applies two rules simultaneously:

- Only logged-in accounts are allowed access: `a`.
- Non-logged-in accounts are allowed access: `¬a`.

The group of conditions is:

\[
C=a\land\neg a.
\]

`C` is a contradiction, so no state exists that satisfies both rules. This is a sign of a conflicting configuration or requirements that cannot be fulfilled simultaneously.

### Checking compatibility of multiple constraints

Suppose a configuration must satisfy conditions `C_1`, `C_2`, ..., `C_k`. We combine them using conjunction:

\[
C=C_1\land C_2\land\cdots\land C_k.
\]

If C is satisfiable, there exists at least one configuration meeting every condition. If C is unsatisfiable, the group of constraints has a conflict. In practice, one needs to review the assumptions, precedence rules, or input data to identify the cause.

### Connection to program testing and verification

A conditional formula can describe an input state to be tested. If the formula is satisfiable, the found model can be converted into a test case. If the formula represents an error state that we want to prove cannot occur, the unsatisfiability of the formula is logical proof that such a state cannot appear under the constructed model.

For example, to check whether a program branch can run, we combine the path conditions from the start of the function to that branch. If the path condition formula is unsatisfiable, that branch cannot be reached under the encoded assumptions. The conclusion is accurate only when the model fully describes all relevant conditions; omitting constraints can produce spurious models or miss real bugs.

## 9. Some common errors

- **Confusing satisfiable with tautology:** one assignment making a formula true only proves it is satisfiable. To conclude it is a tautology, all assignments must be checked.
- **Confusing a contradiction with a formula that is false in one case:** a contradiction must be false under every assignment. One F row is not enough to draw that conclusion.
- **Only finding a model yet concluding the formula is a tautology:** a model only shows there is at least one true assignment.
- **Omitting variables when constructing a table:** each distinct propositional variable needs a value column; the number of rows must be `2^n`.
- **Miscalculating implication:** `p ⇒ q` is false solely when p=T and q=F.
- **Failing to preserve parentheses and operator precedence:** determine the structure of the formula before building intermediate columns.
- **Treating a trial result as an UNSAT proof:** to conclude unsatisfiability, all assignments must be ruled out or a valid proof must be used.

## 10. Practice procedure

When assigned to classify a formula, follow this procedure:

1. List the propositional variables and identify the formula to evaluate.
2. Rewrite the formula with clear parentheses if there is a risk of confusing connective precedence.
3. Choose an approach: truth table for small formulas; equivalence transformation or a SAT solver for appropriate cases.
4. If a true assignment is found, record the model and conclude the formula is satisfiable.
5. If all assignments are true, conclude it is a tautology; if all are false, conclude it is a contradiction.
6. If there are both true rows and false rows, conclude the formula is a contingency: it is satisfiable but not a tautology.
7. Double-check the conclusion using the relationship between the formula and its negation.

## 11. Self-check exercises

**Exercise 1 – Direct classification.** Classify the following formulas as a tautology, a contradiction, or satisfiable but not a tautology:

\[
\begin{aligned}
\varphi_1&=p\lor\neg p,\\
\varphi_2&=p\land\neg p,\\
\varphi_3&=p\land q,\\
\varphi_4&=(p\land q)\Rightarrow p.
\end{aligned}
\]

For each formula, state an assignment that makes it true if possible; if it is a contradiction, explain why no such assignment exists.

**Exercise 2 – Finding models.** For the formula `(p ∨ q) ∧ ¬r`, find all assignments that make the formula true and point out one assignment that makes it false.

**Exercise 3 – Using negation.** Explain why proving `¬φ` is a tautology is sufficient to conclude φ is a contradiction. Apply this to `φ=(p ⇒ q) ∧ p ∧ ¬q`.

**Exercise 4 – Truth table.** Construct a truth table for `(p ⇒ q) ⇔ (¬p ∨ q)` and classify the formula.

**Exercise 5 – Conflicting constraints.** A system requires `x` to be true and simultaneously requires `x` to be false. Write the representing formula, classify it, and explain its meaning for the system configuration.

**Comprehensive exercise:** An authorization system has variables `l` (logged in), `a` (is administrator), `o` (resource owner), and `g` (granted permission by group). The access rule is `l ∧ (a ∨ o ∨ g)`. Find a model that allows access and an assignment that is denied. Then add the requirement “only non-logged-in users are allowed access” (`¬l`) to the constraint group and prove whether the new group of conditions is satisfiable. Explain what needs to be reviewed in the specification if the system must have at least one valid access state.

Once you distinguish “all assignments”, “at least one assignment”, and “no assignment”, you can accurately read logical conclusions in problems and programs. Always explicitly state the model or the argument ruling out models before concluding whether a formula is satisfiable or unsatisfiable.
