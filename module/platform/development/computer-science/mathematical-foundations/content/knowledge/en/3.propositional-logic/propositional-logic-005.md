# Truth tables and formula evaluation

Propositional logic provides a language for describing statements that take true or false values and how to combine them into complex conditions. A truth table is a tool that lists the result of a formula under every assignment of values to its component propositions. Thereby, we can evaluate a logical expression, check whether two formulas are equivalent, determine whether a formula is always true or always false, and analyze conditions in programs.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, logic is a foundation for modeling constraints, reasoning about correctness, and understanding the conditions an algorithm must satisfy. This lesson presents how to construct truth tables and evaluate formulas from basic logical connectives to multi-variable formulas.

## 1. Propositions and logical formulas

A **proposition** is a statement with a definite truth value: true (True, denoted T) or false (False, denoted F). Examples:

- “The number 8 is even” is a true proposition.
- “The number 9 is divisible by 2” is a false proposition.
- “Enter your password” is an imperative sentence, not a proposition.
- “x is greater than 5” is not yet a proposition when the value of x is unknown or the variable is not yet quantified.

We commonly use letters such as \(p,q,r\) to represent simple propositions. A **propositional formula** is constructed by combining simple propositions with negation and logical connectives. For instance:

\[
(p \land q) \rightarrow r
\]

is a formula stating that if both \(p\) and \(q\) are true, then \(r\) is true.

A truth assignment specifies a value T or F for each simple proposition. Once an assignment is given, the entire formula has a definite truth value according to the rules of the logical connectives.

## 2. Basic logical connectives

### 2.1. Negation

The negation of \(p\), denoted \(\neg p\), has the opposite value to \(p\):

| \(p\) | \(\neg p\) |
|---|---|
| T | F |
| F | T |

For example, if \(p\) is “the service is running”, then \(\neg p\) is “the service is not running”.

### 2.2. Conjunction - the AND operation

The proposition \(p \land q\) (read as “p and q”) is true only when both components are true:

| \(p\) | \(q\) | \(p \land q\) |
|---|---|---|
| T | T | T |
| T | F | F |
| F | T | F |
| F | F | F |

For example, a request is accepted only when the user is logged in and the account is not locked. Let \(p\) be “logged in” and \(q\) be “account is not locked”; the condition is \(p \land q\).

### 2.3. Disjunction - the inclusive OR operation

The proposition \(p \lor q\) (read as “p or q”) is true when at least one of the two components is true. This is inclusive OR: if both are true, the result is still true.

| \(p\) | \(q\) | \(p \lor q\) |
|---|---|---|
| T | T | T |
| T | F | T |
| F | T | T |
| F | F | F |

For example, an administrative action is allowed if the user is the resource owner or has an admin role. If the user satisfies both conditions simultaneously, the expression is still true.

### 2.4. Implication

The proposition \(p \rightarrow q\) (read as “if p then q”) is false only in the case where \(p\) is true while \(q\) is false:

| \(p\) | \(q\) | \(p \rightarrow q\) |
|---|---|---|
| T | T | T |
| T | F | F |
| F | T | T |
| F | F | T |

This is a connective that often causes confusion. When \(p\) is false, the implication proposition is considered true by the definition of classical logic. This does not assert that \(p\) causes \(q\), or that there is a causal relationship between the two events. It only says that there is no case where \(p\) is true while \(q\) is false.

For example, the statement “if an integer is divisible by 4 then it is divisible by 2” is true. For a number not divisible by 4, the implication condition is still true because the violating case (divisible by 4 yet not divisible by 2) does not occur.

Implication can be converted into OR and NOT:

\[
p \rightarrow q \equiv \neg p \lor q
\]

This formula directly explains why implication is false only when \(p=T\) and \(q=F\): in that case both \(\neg p\) and \(q\) are false.

### 2.5. Biconditional equivalence

The proposition \(p \leftrightarrow q\) (read as “p if and only if q”) is true when the two components have the same truth value:

| \(p\) | \(q\) | \(p \leftrightarrow q\) |
|---|---|---|
| T | T | T |
| T | F | F |
| F | T | F |
| F | F | T |

Biconditional equivalence can be written as two implications holding simultaneously:

\[
p \leftrightarrow q \equiv (p \rightarrow q)\land(q \rightarrow p)
\]

For example, for an integer \(n\), the statement “n is even if and only if n is divisible by 2” expresses two equivalent conditions.

### 2.6. XOR - exclusive OR

Exclusive disjunction, commonly denoted \(p \oplus q\), is true when exactly one of the two propositions is true:

| \(p\) | \(q\) | \(p \oplus q\) |
|---|---|---|
| T | T | F |
| T | F | T |
| F | T | T |
| F | F | F |

XOR differs from inclusive OR in the first row: \(p \lor q\) is true when both are true, whereas \(p \oplus q\) is false when both are true. XOR can be represented by:

\[
p \oplus q \equiv (p \lor q)\land\neg(p\land q)
\]

## 3. Truth tables of formulas with multiple connectives

When a formula has multiple connectives, we evaluate it component by component. Each intermediate column represents the value of a part of the formula; the last column is the value of the entire formula.

For example, consider:

\[
F=(p\land q)\rightarrow\neg r
\]

We create columns for \(p\land q\), \(\neg r\), and then combine them with implication.

| \(p\) | \(q\) | \(r\) | \(p\land q\) | \(\neg r\) | \(F\) |
|---|---|---|---|---|---|
| T | T | T | T | F | F |
| T | T | F | T | T | T |
| T | F | T | F | F | T |
| T | F | F | F | T | T |
| F | T | T | F | F | T |
| F | T | F | F | T | T |
| F | F | T | F | F | T |
| F | F | F | F | T | T |

How to read the first row:

1. \(p=T, q=T, r=T\).
2. \(p\land q=T\).
3. \(\neg r=F\).
4. \(T\rightarrow F=F\).

In the remaining rows, \(p\land q\) is false or \(\neg r\) is true, so the implication is true. Therefore, the formula is false only when \(p,q,r\) are all true.

### 3.1. Procedure for constructing a table

For a formula with \(n\) distinct simple propositions:

1. List all simple propositions and determine the number of variables.
2. Create \(2^n\) rows, corresponding to all T/F assignments.
3. Fill in the assignments for each simple proposition.
4. Decompose the formula into smaller components according to the parenthesis structure.
5. Compute intermediate columns from the innermost components to the outermost components.
6. Read the result column to conclude the properties of the formula.

The number of rows is \(2^n\) because each of the \(n\) simple propositions has two choices, T or F. Examples:

| Number of simple propositions \(n\) | Number of rows \(2^n\) |
|---:|---:|
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 10 | 1,024 |

As the number of variables increases, truth tables grow exponentially. Therefore, truth tables are very useful for small formulas and for verifying logical rules, but can become expensive for formulas with many variables.

### 3.2. Evaluation order and parentheses

When a formula lacks sufficient parentheses, an operator precedence convention is needed. A commonly used convention is:

1. Negation \(\neg\).
2. Conjunction \(\land\).
3. Disjunction \(\lor\) and XOR.
4. Implication \(\rightarrow\).
5. Biconditional \(\leftrightarrow\).

Precedence conventions may vary across documents or specification languages. In particular, implication should not be arbitrarily associated in one direction when parentheses are missing. When writing formulas that need to be read by others or translated into code, parentheses should be added to show the structure explicitly.

Example:

\[
\neg p \lor q \land r
\]

under the convention above is understood as:

\[
(\neg p)\lor(q\land r)
\]

If one wants to negate the entire disjunction, one must write:

\[
\neg(p\lor q)
\]

These two expressions are not equivalent in general. Parentheses specify the exact part of the formula on which an operation acts.

## 4. Evaluating a formula under a specific assignment

We do not always need to construct an entire truth table. If the values of the simple propositions are already known, those values can be substituted into the formula and computed step by step.

Consider:

\[
G=(p\lor q)\land\neg r
\]

With the assignment \(p=F, q=T, r=F\):

1. \(p\lor q=F\lor T=T\).
2. \(\neg r=\neg F=T\).
3. \(G=T\land T=T\).

Thus formula \(G\) is true under the given assignment.

If we substitute \(p=F, q=F, r=F\):

1. \(p\lor q=F\).
2. \(\neg r=T\).
3. \(G=F\land T=F\).

Thus the formula is false under the second assignment.

Evaluation can be described as a syntax tree: simple propositions are leaves, connectives are internal nodes, and values are computed from leaves up to the root node. This approach aligns with expression parsers in compilers, expression evaluators, and condition-checking systems.

## 5. Classifying formulas by the result column

After constructing a truth table, we can classify a formula based on all values in the final column.

### 5.1. Tautology

A formula is a **tautology** if it is true under every truth assignment.

Example:

\[
p\lor\neg p
\]

| \(p\) | \(\neg p\) | \(p\lor\neg p\) |
|---|---|---|
| T | F | T |
| F | T | T |

The final column is all T, so the formula is a tautology. This is the law of excluded middle in classical propositional logic.

### 5.2. Contradiction

A formula is a **contradiction** if it is false under every truth assignment.

Example:

\[
p\land\neg p
\]

| \(p\) | \(\neg p\) | \(p\land\neg p\) |
|---|---|---|
| T | F | F |
| F | T | F |

The final column is all F, so the formula is a contradiction. A condition such as “the account is both active and not active” is modeled in the form of a contradiction if the two states are exact negations of each other.

### 5.3. Contingency

A formula is a **contingency** if there is at least one assignment that makes it true and at least one assignment that makes it false.

For example, \(p\land q\) is a contingency: it is true when both \(p,q\) are true and false in the remaining three assignments.

The three types above partition all classical propositional formulas: a formula is either always true, always false, or has both true rows and false rows.

## 6. Comparing two formulas with a truth table

Two formulas \(A\) and \(B\) are **logically equivalent** if they have the same truth value under every assignment. Notation:

\[
A \equiv B
\]

To check, construct a single shared table with columns \(A\) and \(B\). If the two columns are identical in every row, the two formulas are equivalent.

For example, check:

\[
p\rightarrow q \equiv \neg p\lor q
\]

| \(p\) | \(q\) | \(p\rightarrow q\) | \(\neg p\lor q\) |
|---|---|---|---|
| T | T | T | T |
| T | F | F | F |
| F | T | T | T |
| F | F | T | T |

The last two columns are identical, so the two formulas are equivalent.

### 6.1. De Morgan's laws

The two De Morgan's laws are important equivalences:

\[
\neg(p\land q)\equiv \neg p\lor\neg q
\]

\[
\neg(p\lor q)\equiv \neg p\land\neg q
\]

The first law states that the negation of “both p and q” is equivalent to “not p or not q”. The second law states that the negation of “p or q” is equivalent to “not p and not q”.

For example, the negation of the condition “the user is logged in and the account is not locked” is “the user is not logged in or the account is locked”. Applying De Morgan's laws properly helps transform complex conditions while preserving their logical meaning.

### 6.2. Equivalence and logical entailment

A formula \(A\) logically entails \(B\), denoted:

\[
A \models B
\]

if every assignment that makes \(A\) true also makes \(B\) true. This can be checked by constructing a table for \(A\rightarrow B\): if the result column is all T, then \(A\models B\).

One must distinguish:

- \(A\rightarrow B\) is a formula, having a T/F value per assignment.
- \(A\models B\) is a statement about an entailment relation between two formulas: there is no assignment that makes \(A\) true and \(B\) false.
- \(A\equiv B\) means both \(A\models B\) and \(B\models A\).

This distinction is important when reading proofs, specifications, and documents on logical inference.

## 7. Applications of truth tables in computer science

### 7.1. Analyzing conditions in programs

A conditional expression in a program often combines multiple Boolean propositions. For example, an operation is allowed when the user is authenticated and is the resource owner or has an admin role:

\[
Allowed = Authenticated \land (Owner\lor Admin)
\]

The truth table clearly shows the allowed cases:

| Authenticated | Owner | Admin | Allowed |
|---|---|---|---|
| F | F | F | F |
| F | F | T | F |
| F | T | F | F |
| F | T | T | F |
| T | F | F | F |
| T | F | T | T |
| T | T | F | T |
| T | T | T | T |

This table is a logical specification for the condition. It helps the development team recognize that ownership or admin privileges only take effect when the user is authenticated.

### 7.2. Testing conditional branches

Truth tables can help generate test cases for Boolean expressions. For a condition with few variables, all T/F combinations can be enumerated to check that the program produces the right result in each case.

However, truth-table testing of an expression does not automatically prove the entire program is correct. A program also has state, data, errors, side effects, and other execution paths. Truth tables focus on the logical semantics of the modeled condition.

A practical strategy is to choose test cases so that each component condition can be observed as true and false, while also testing important combinations. With many conditions, one must weigh the desired coverage against the exponentially growing number of combinations.

### 7.3. Digital circuits and logic gates

Logical connectives correspond to basic gates in digital circuits:

- NOT corresponds to the inverter gate.
- AND corresponds to the conjunction gate.
- OR corresponds to the disjunction gate.
- XOR corresponds to the exclusive-OR gate.

The truth table of a circuit gives the output for every input combination. For example, a circuit implementing \(Y=(A\land B)\lor C\) can be analyzed by creating an intermediate column \(A\land B\), then combining it with \(C\). This is the direct connection between propositional logic and combinational circuit design.

### 7.4. Constraints and satisfiability checking

A set of conditions can be combined into a single formula. If there exists at least one assignment that makes the formula true, that formula is **satisfiable**. If no assignment makes it true, the formula is a contradiction and unsatisfiable.

The SAT problem asks whether a Boolean formula has an assignment that makes it true. This is a foundational problem in hardware verification, scheduling, constraint solving, and many software analysis tools. For large formulas, SAT tools use specialized algorithms instead of necessarily enumerating the entire truth table.

## 8. How to evaluate a formula systematically

When needing to evaluate a formula, follow these steps:

1. **Identify propositional variables:** list each simple proposition and its meaning.
2. **Read the structure:** identify the connectives and parentheses; if needed, rewrite the formula with full parentheses.
3. **Determine the requirement:** whether to evaluate under a single assignment, construct the full table, check for tautology, or compare equivalence.
4. **Create intermediate columns:** start from the smallest components, evaluating negations first and then outer connectives according to the structure.
5. **Check the result column:** read T/F in each row and match against the requirement.
6. **Reinterpret in words:** confirm that the formula accurately reflects the real-world condition being modeled.

A short example: with \(H=\neg p\lor(q\land r)\), suppose \(p=T,q=T,r=F\):

- \(\neg p=F\).
- \(q\land r=F\).
- \(H=F\lor F=F\).

Without separating intermediate columns, it is very easy to confuse operator precedence or apply negation to the wrong scope.

## 9. Limitations and notes when using truth tables

Truth tables describe the semantics of classical propositional logic, in which each proposition has exactly one of two values, T or F. Some practical systems may use an additional unknown state, missing data, or NULL values. In such cases, a two-valued table cannot be applied directly without defining additional logical rules.

Furthermore, a logical expression and how a program executes the expression may differ. For instance, the AND operator in a language may perform short-circuit evaluation: if the left side is false, the program does not need to evaluate the right side. The truth table still gives the logical result of the expression, but does not describe execution order or side effects of each side. Therefore, one should not place function calls with side effects inside Boolean expressions and then deduce behavior solely from a truth table.

Finally, the number of rows \(2^n\) grows quickly with the number of variables. With many variables, one can use equivalence laws, Boolean algebraic transformations, syntax trees, or SAT solvers for analysis instead of generating the full table.

## Conclusion

Truth tables list the outcome of a logical formula under every assignment to its component propositions. By mastering the rules of negation, conjunction, disjunction, implication, biconditional, and XOR, learners can compute intermediate columns and determine the value of a formula.

The result column also tells whether a formula is a tautology, a contradiction, or a contingency; comparing two columns helps verify logical equivalence and transformation laws. In computer science, this skill supports reading program conditions, designing tests, analyzing digital circuits, and modeling constraints.
