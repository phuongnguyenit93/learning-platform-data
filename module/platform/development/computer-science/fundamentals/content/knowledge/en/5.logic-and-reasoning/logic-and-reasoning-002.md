# Truth Tables and Checking Logical Equivalence

> **Chapter:** Logic and Reasoning  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting them to how programs execute across operating systems, networks, databases, and real-world problems.

A developer wants to rewrite the condition:

~~~text
not (is_admin and is_active)
~~~

as:

~~~text
(not is_admin) or (not is_active)
~~~

Do these two expressions always produce the same result? To answer accurately, we need to define the meaning of each operator, examine every combination of input values, and compare the outputs. A **truth table** is the systematic tool for doing this. It helps explain why a transformation is valid, find a counterexample when it is invalid, and strengthen reasoning before writing or optimizing code.

After this lesson, you can:

1. Distinguish propositions, propositional variables, and truth values.
2. Construct truth tables for negation, conjunction, disjunction, exclusive OR, implication, and biconditional.
3. Compute the truth table of a multi-operator expression using intermediate columns.
4. Prove two expressions are **logically equivalent** or refute equivalence with a counterexample assignment.
5. Identify tautologies, contradictions, and satisfiable expressions.
6. Apply logical laws to transform conditions and recognize when a Boolean model is insufficient for real-world code.

## 1. Propositions and Truth Values

In **propositional logic**, a *proposition* is a statement that can be determined to be **true** or **false** under a specific interpretation. We denote:

- **T** (*true*): true.
- **F** (*false*): false.
- **P, Q, R**: propositional variables, representing statements whose values are not yet fixed.

Example for an access session:

| Symbol | Statement | Value in a Specific Session |
|---|---|---|
| \(P\) | The user is authenticated | T or F |
| \(Q\) | The user still has access permission | T or F |
| \(R\) | The resource is available | T or F |

When writing \(P\land Q\), we are asking: "Is the user authenticated **and** still authorized?" To compute the result, we must know the values of both \(P\) and \(Q\).

Questions like "Have you logged in?" or commands like "Log in!" are not propositions in this simple sense. An expression containing an unassigned variable, such as "\(x>5\)", only has a definite value when \(x\) is known or when governed by quantification rules in an appropriate logical system.

### 1.1. Distinguishing Symbols from Meaning

The variables \(P, Q\) are abstract symbols: a truth table does not need to know whether they refer to login state, arithmetic, or a sensor. As long as all input variables take Boolean values, the table computation is the same.

However, **the input model** must be accurate. If a data field can take an "unknown" value, or a check can raise an exception, we cannot treat it as a variable taking only T/F without specifying how those cases are handled. The end of the lesson returns to this limitation.

## 2. Basic Logical Operators

### 2.1. Negation: NOT (\(\neg P\))

Negation flips the truth value:

| \(P\) | \(\neg P\) |
|:---:|:---:|
| T | F |
| F | T |

If \(P\) is "logged in", \(\neg P\) is "not logged in". Negation affects only **the proposition it covers**: \(\neg(P\land Q)\) is not another way of writing \((\neg P)\land Q\).

### 2.2. Conjunction: AND (\(P\land Q\))

\(P\land Q\) is true **only when both propositions are true**. This condition commonly appears when an operation requires multiple permissions or multiple constraints simultaneously.

### 2.3. Inclusive Disjunction: OR (\(P\lor Q\))

\(P\lor Q\) is true if **at least one** proposition is true; this includes the case where **both are true**. In propositional logic, OR defaults to **inclusive OR**, unless otherwise specified.

### 2.4. Exclusive Disjunction: XOR (\(P\oplus Q\))

\(P\oplus Q\) is true when **exactly one** of the two propositions is true. It differs from inclusive OR on the row \(P=T, Q=T\): OR is true, whereas XOR is false.

### 2.5. Implication: \(P\to Q\)

Read as "if \(P\) then \(Q\)". Under **material implication** in classical propositional logic, \(P\to Q\) is **false only when \(P\) is true and \(Q\) is false**. When \(P\) is false, the implication is considered true by definition.

Example: "If a number is divisible by 4, then it is even." For the number 3, the antecedent "divisible by 4" is false; there is no counterexample to this statement. That **does not assert** that 3 is even. Logical implication differs from cause-and-effect relationships in natural language.

### 2.6. Biconditional: \(P\leftrightarrow Q\)

\(P\leftrightarrow Q\) is true when **both sides have the same truth value**: both T or both F. It means "\(P\) if and only if \(Q\)", equivalent to \((P\to Q)\land(Q\to P)\).

### 2.7. Combined Truth Table for Two Variables

| \(P\) | \(Q\) | \(\neg P\) | \(P\land Q\) | \(P\lor Q\) | \(P\oplus Q\) | \(P\to Q\) | \(P\leftrightarrow Q\) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| T | T | F | T | T | F | T | T |
| T | F | F | F | T | T | **F** | F |
| F | T | T | F | T | T | T | F |
| F | F | T | F | F | F | T | T |

Key point to remember: **only one row makes \(P\to Q\) false**, which is \(P=T, Q=F\). Similarly, OR and XOR differ only when both are true. Reading the table accurately matters more than memorizing vague verbal paraphrases.

## 3. Precedence and Parentheses

A long expression should be grouped clearly before constructing a table. In standard logical notation, the precedence order from highest to lowest is:

1. Parentheses \((\cdots)\).
2. Negation \(\neg\).
3. Conjunction \(\land\).
4. Disjunction \(\lor\) (and XOR if present, depending on convention).
5. Implication \(\to\).
6. Biconditional \(\leftrightarrow\).

**Precedence is not completely identical across all textbooks, languages, or tools.** Especially with XOR and operators of nearby precedence, use parentheses to avoid guessing.

The following two expressions are **different**:

\[
(\neg P)\land Q
\qquad\text{and}\qquad
\neg(P\land Q).
\]

Take \(P=F, Q=F\):

- \((\neg P)\land Q=T\land F=F\).
- \(\neg(P\land Q)=\neg F=T\).

A single assignment already yields two different results. Therefore, logical notation must clearly show **the scope of negation**.

## 4. Building a Truth Table Step by Step

Suppose we need to evaluate:

\[
F(P,Q)=(P\lor Q)\land\neg P.
\]

**Step 1 — Identify variables.** There are two independent variables \(P, Q\), each with two values, giving \(2^2=4\) assignments.

**Step 2 — List all assignments.** Use TT, TF, FT, FF or any order that is **complete and without duplicates**.

**Step 3 — Create intermediate columns.** Compute \(\neg P\) and \(P\lor Q\) first, then compute their conjunction.

| \(P\) | \(Q\) | \(\neg P\) | \(P\lor Q\) | \((P\lor Q)\land\neg P\) |
|:---:|:---:|:---:|:---:|:---:|
| T | T | F | T | F |
| T | F | F | T | F |
| F | T | T | T | **T** |
| F | F | T | F | F |

The result is true **only when \(P\) is false and \(Q\) is true**. From this, we might suspect \(F(P,Q)\) is equivalent to the shorter expression:

\[
G(P,Q)=\neg P\land Q.
\]

Check the result column of \(G\):

| \(P\) | \(Q\) | \(F=(P\lor Q)\land\neg P\) | \(G=\neg P\land Q\) | Equal? |
|:---:|:---:|:---:|:---:|:---:|
| T | T | F | F | Yes |
| T | F | F | F | Yes |
| F | T | T | T | Yes |
| F | F | F | F | Yes |

Because **every row has the same value**, the two expressions are logically equivalent:

\[
(P\lor Q)\land\neg P\ \equiv\ \neg P\land Q.
\]

Here the symbol \(\equiv\) states a **relationship between two expressions**: they yield the same result under every assignment. This differs from \(\leftrightarrow\), which is **an operator** producing a Boolean expression, even though the two concepts are closely related.

## 5. What Is Logical Equivalence?

Two Boolean expressions \(F\) and \(G\) are called **logically equivalent**, written \(F\equiv G\), if:

\[
\forall\,v,\quad F(v)=G(v),
\]

where \(v\) ranges over **every T/F assignment to the variables appearing in the two expressions**.

There are two equivalent ways to express this:

- The two result columns in the truth table are **identical across all rows**.
- The expression \(F\leftrightarrow G\) is a **tautology**, meaning always T.

It is important to consider **the union of variables appearing** on both sides. For example, \(P\) and \(P\land(Q\lor\neg Q)\) are compared over both \(P,Q\). Even though the left-hand side does not contain \(Q\), its value is still computed at each assignment and equals the right-hand side on every row.

### 5.1. Procedure for Proving via a Truth Table

1. Write both expressions with clear parentheses.
2. List every variable appearing in **either** expression.
3. Create all \(2^n\) rows for \(n\) variables.
4. Compute intermediate columns and then the final result column of each expression.
5. Compare **row by row**, not just a few convenient examples.
6. If all rows match: conclude **logical equivalence** within the defined Boolean logic. If any row differs: provide the **counterexample assignment** and conclude they are not equivalent.

A few matching rows **do not constitute a proof**. Conversely, **a single differing row** is sufficient to refute the claim of "equivalence under all assignments".

## 6. Proof Example: De Morgan's Law

The following two expressions are equivalent:

\[
\neg(P\land Q)\ \equiv\ \neg P\lor\neg Q.
\]

Read verbally: "Not both are true" is equivalent to "At least one of the two is not true".

| \(P\) | \(Q\) | \(P\land Q\) | \(\neg(P\land Q)\) | \(\neg P\) | \(\neg Q\) | \(\neg P\lor\neg Q\) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| T | T | T | **F** | F | F | **F** |
| T | F | F | **T** | F | T | **T** |
| F | T | F | **T** | T | F | **T** |
| F | F | F | **T** | T | T | **T** |

The two bold columns are identical across all four rows. This is a complete truth-table proof for two variables.

De Morgan's law also has a dual form:

\[
\neg(P\lor Q)\ \equiv\ \neg P\land\neg Q.
\]

Read: "Neither is true" is equivalent to "Both are false". Do not write incorrectly \(\neg(P\lor Q)\equiv\neg P\lor\neg Q\): taking \(P=T,Q=F\) immediately reveals the difference.

### 6.1. Applying to Program Conditions

If \(P=\text{is_admin}\) and \(Q=\text{is_active}\), we have:

~~~python
def denied_a(is_admin: bool, is_active: bool) -> bool:
    return not (is_admin and is_active)


def denied_b(is_admin: bool, is_active: bool) -> bool:
    return (not is_admin) or (not is_active)
~~~

With **two pure Boolean inputs** and no side effects in evaluating the variables, the two functions return the same result across all combinations. However, "not both an administrator and active" **is not necessarily the right business rule** for denying access: that must be specified separately.

## 7. Refutation Example: Two Directions of Implication Differ

Consider:

\[
F=P\to Q,\qquad G=Q\to P.
\]

One might mistakenly reason: "If you have admin permission then you can view the report" means "If you can view the report then you have admin permission". The two sentences differ because a non-administrator might also be allowed to view the report under another rule.

| \(P\) | \(Q\) | \(P\to Q\) | \(Q\to P\) |
|:---:|:---:|:---:|:---:|
| T | T | T | T |
| T | F | **F** | **T** |
| F | T | **T** | **F** |
| F | F | T | T |

Right at the row \(P=T,Q=F\), the two outputs differ. **Refutation evidence** is that specific assignment; no further rows need checking to conclude the two expressions are **not equivalent**.

### 7.1. Converse, Contrapositive, and Inverse

From \(P\to Q\):

| Name | Expression | Equivalent to \(P\to Q\)? |
|---|---|---|
| Original proposition | \(P\to Q\) | Itself |
| Converse | \(Q\to P\) | **No**, in general |
| Inverse | \(\neg P\to\neg Q\) | **No**, in general |
| Contrapositive | \(\neg Q\to\neg P\) | **Yes** |

We can verify the contrapositive rule algebraically:

\[
P\to Q\ \equiv\ \neg P\lor Q
\ \equiv\ \neg Q\to\neg P.
\]

Note that terminology in Vietnamese texts can be translated differently; look at **the formula** to identify the exact transformation. Never replace "if P then Q" with "if Q then P" merely because it sounds natural.

## 8. Truth Table with Three Variables

Three independent variables \(P,Q,R\) create \(2^3=8\) assignments. Consider two expressions:

\[
F=(P\lor Q)\to R,
\qquad
G=(P\to R)\land(Q\to R).
\]

We want to check the statement: "If P or Q then R" is equivalent to "If P then R, and if Q then R".

| \(P\) | \(Q\) | \(R\) | \(P\lor Q\) | \(F=(P\lor Q)\to R\) | \(P\to R\) | \(Q\to R\) | \(G=(P\to R)\land(Q\to R)\) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| T | T | T | T | **T** | T | T | **T** |
| T | T | F | T | **F** | F | F | **F** |
| T | F | T | T | **T** | T | T | **T** |
| T | F | F | T | **F** | F | T | **F** |
| F | T | T | T | **T** | T | T | **T** |
| F | T | F | T | **F** | T | F | **F** |
| F | F | T | F | **T** | T | T | **T** |
| F | F | F | F | **T** | T | T | **T** |

The last columns of \(F\) and \(G\) are equal across all eight rows, so:

\[
(P\lor Q)\to R\ \equiv\ (P\to R)\land(Q\to R).
\]

An easily confused row is **F, F, F**: the antecedent \(P\lor Q\) is false, so both implications in \(G\) and the implication in \(F\) are true, even though \(R\) is false.

### 8.1. Checking Row Counts

With \(n\) independent Boolean variables, the truth table has:

\[
2^n\ \text{rows}.
\]

| Variables | Rows |
|---:|---:|
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 10 | 1,024 |
| 20 | 1,048,576 |

As the number of variables increases, the table grows very large. For 2–4 variables, building tables by hand is very useful for learning; for many variables, we generally use programs or deduction, simplification, and satisfiability-solving techniques to assist.

## 9. Commonly Used Logical Equivalence Laws

Truth tables can confirm the laws below. Once understood, we use them as **transformation rules** to simplify expressions without rebuilding the entire table every time.

| Law Name | Equivalent Form |
|---|---|
| Identity | \(P\land T\equiv P\); \(P\lor F\equiv P\) |
| Domination | \(P\lor T\equiv T\); \(P\land F\equiv F\) |
| Idempotent | \(P\land P\equiv P\); \(P\lor P\equiv P\) |
| Double negation | \(\neg\neg P\equiv P\) |
| Complement | \(P\lor\neg P\equiv T\); \(P\land\neg P\equiv F\) |
| Commutative | \(P\land Q\equiv Q\land P\); \(P\lor Q\equiv Q\lor P\) |
| Associative | \((P\land Q)\land R\equiv P\land(Q\land R)\); similarly for \(\lor\) |
| Distributive | \(P\land(Q\lor R)\equiv(P\land Q)\lor(P\land R)\) |
| Dual distributive | \(P\lor(Q\land R)\equiv(P\lor Q)\land(P\lor R)\) |
| Absorption | \(P\lor(P\land Q)\equiv P\); \(P\land(P\lor Q)\equiv P\) |
| De Morgan | \(\neg(P\land Q)\equiv\neg P\lor\neg Q\) |
| Dual De Morgan | \(\neg(P\lor Q)\equiv\neg P\land\neg Q\) |
| Implication elimination | \(P\to Q\equiv\neg P\lor Q\) |
| Biconditional elimination | \(P\leftrightarrow Q\equiv(P\to Q)\land(Q\to P)\) |
| XOR | \(P\oplus Q\equiv(P\land\neg Q)\lor(\neg P\land Q)\) |

In the table, \(T\) and \(F\) on the right-hand side are **Boolean constants**, not unknown variables. Some laws can be applied in either direction; which direction to choose depends on the goal of simplification or normalization.

### 9.1. Simplification Example Using Distributive and Complement Laws

Consider:

\[
H=(P\land Q)\lor(P\land\neg Q).
\]

Factor out \(P\):

\[
\begin{aligned}
H
&\equiv P\land(Q\lor\neg Q)
&&\text{(distributive law)}\\
&\equiv P\land T
&&\text{(complement law)}\\
&\equiv P
&&\text{(identity law).}
\end{aligned}
\]

This means \(H\) **does not depend on Q** in terms of Boolean output, even though \(Q\) appears in the original writing.

### 9.2. Simplification Example Using the Absorption Law

\[
P\lor(P\land Q)\equiv P.
\]

Explanation by cases:

- If \(P=T\), both sides are true, regardless of \(Q\).
- If \(P=F\), \(P\land Q=F\), so both sides are false.

These two cases cover every possibility for \(P\) in classical Boolean logic. You can double-check with a 4-row table if desired.

## 10. Tautology, Contradiction, and Satisfiability

An expression can be classified by the set of rows in its truth table:

| Category | Condition | Example |
|---|---|---|
| **Tautology** | True on **every** assignment | \(P\lor\neg P\) |
| **Contradiction** | False on **every** assignment | \(P\land\neg P\) |
| **Satisfiable** | True on **at least one** assignment | \(P\land Q\) |
| **Contingency** | Has both true rows and false rows | \(P\to Q\) |

A tautology is also **satisfiable**. A contradiction is **unsatisfiable**. A contingency is also satisfiable, though not a tautology.

| \(P\) | \(\neg P\) | \(P\lor\neg P\) | \(P\land\neg P\) |
|:---:|:---:|:---:|:---:|
| T | F | **T** | **F** |
| F | T | **T** | **F** |

Important connection to equivalence:

\[
F\equiv G
\quad\Longleftrightarrow\quad
(F\leftrightarrow G)\text{ is a tautology}.
\]

Or, equivalently:

\[
F\equiv G
\quad\Longleftrightarrow\quad
(F\oplus G)\text{ is a contradiction}.
\]

The XOR expression \(F\oplus G\) is true precisely on rows where \(F\) and \(G\) **differ**. If no such row exists, the two expressions are equivalent. This is the basis for many equivalence-checking and counterexample-finding tools using satisfiability solvers.

## 11. Proof by Truth Table or Algebraic Transformation?

The two methods serve slightly different purposes:

| Method | Approach | Advantages | Limitations |
|---|---|---|---|
| Truth table | List all T/F assignments and compare columns | Visual, mechanical, gives concrete counterexamples | \(2^n\) rows grow rapidly |
| Algebraic law transformation | Replace parts with known equivalent expressions | Concise; explains structure | Easy to misapply laws if parentheses are dropped |
| Programmatic checking | Generate assignments, evaluate both functions, compare | Fast, avoids manual transcription errors | Depends on evaluator correctness and still scales exponentially |
| Satisfiability checking (*SAT*) | Search for assignment making \(F\oplus G=T\) | Can handle many practical problems larger than manual tables | Not always cheap; requires accurate problem encoding |

For introductory exercises, it is good practice to **build tables for small expressions** and try **step-by-step transformations** to practice both forms of understanding. Whenever claiming "equivalence", state the justification clearly: full table, valid sequence of transformations, or another verification method.

### 11.1. A Good Counterexample Must Include an Explicit Assignment

Saying "\(P\to Q\) differs from \(Q\to P\)" without indicating a specific row makes verification hard for the reader. A rigorous refutation:

> Choose \(P=T, Q=F\). Then \(P\to Q=F\), whereas \(Q\to P=T\); because the two results differ under one assignment, the two expressions are not equivalent.

One counterexample is enough to refute a **universal claim**, though not enough to prove another law always holds.

## 12. Automatically Generating Truth Tables with Python

The Python 3 example below uses `itertools.product` to generate all Boolean combinations for two variables. Python's `bool` type has two values, `True` and `False`; the code uses operators only on Boolean values.

~~~python
from itertools import product


def de_morgan_left(p: bool, q: bool) -> bool:
    return not (p and q)


def de_morgan_right(p: bool, q: bool) -> bool:
    return (not p) or (not q)


def check_equivalence(left, right):
    """Returns (True, None) if equal for all p, q;
    otherwise returns (False, (p, q)) as a counterexample.
    """
    for p, q in product((False, True), repeat=2):
        if left(p, q) != right(p, q):
            return False, (p, q)
    return True, None


print(check_equivalence(de_morgan_left, de_morgan_right))
# (True, None)
~~~

To find a counterexample for the two directions of implication, define \(P\to Q\) as \(\neg P\lor Q\):

~~~python
def implies(p: bool, q: bool) -> bool:
    return (not p) or q


same, counterexample = check_equivalence(
    lambda p, q: implies(p, q),
    lambda p, q: implies(q, p),
)

print(same, counterexample)
# False (False, True)
~~~

Because the code generates assignments in order `False` before `True`, the first counterexample it finds is \(P=F,Q=T\). Any differing row is valid; the program **does not necessarily** return the same counterexample if the iteration order changes.

### 12.1. Checking Three Variables

~~~python
from itertools import product


def implies(p: bool, q: bool) -> bool:
    return (not p) or q


def left_expr(p: bool, q: bool, r: bool) -> bool:
    return implies(p or q, r)


def right_expr(p: bool, q: bool, r: bool) -> bool:
    return implies(p, r) and implies(q, r)


for p, q, r in product((False, True), repeat=3):
    lhs = left_expr(p, q, r)
    rhs = right_expr(p, q, r)
    print(p, q, r, lhs, rhs)
    assert lhs == rhs
~~~

This snippet is an **illustrative example**, allowing you to run and verify against the 8-row table in Section 8. It does not replace the meaning of implication: the `implies` function **defines implication** in terms of basic operators.

### 12.2. Cost of Enumeration

With \(n\) variables, full enumeration requires \(2^n\) assignments. If evaluating each expression takes \(O(m)\) operations for an expression of size \(m\), direct checking takes \(O(2^n m)\) time under a simple cost model. If **printing the entire table**, memory to hold a full table also grows with the row count; whereas if comparing **each assignment and discarding it**, memory used solely for the result set can remain small.

If a differing row is found, we can **stop immediately** and return the counterexample. Yet to prove two expressions equivalent by enumeration, we must check **all rows**.

## 13. Applications in Programming and Real Systems

### 13.1. Authentication and Authorization Conditions

Suppose a system allows a user to receive a report when:

- \(V\): the account is verified.
- \(P\): the account has paid.
- \(T\): the account is in a trial period.

Business rule:

\[
\text{allow}=(V\land P)\lor(V\land T).
\]

Using distributivity:

\[
(V\land P)\lor(V\land T)
\equiv V\land(P\lor T).
\]

Code can be written as:

~~~python
def can_access(verified: bool, paid: bool, trial: bool) -> bool:
    return verified and (paid or trial)
~~~

The transformation highlights the rule: **must always be verified**, and then either paid **or** on trial. If a new requirement adds an administrator exception, the expression must be updated and rechecked with a three- or four-variable table; do not assume the old rule covers the new requirement.

### 13.2. Boolean-Equivalent Expressions May Not Safely Replace Code with Side Effects

In pure Boolean logic:

\[
P\lor(P\land Q)\equiv P.
\]

However, when \(P\) and \(Q\) in program code are **function calls that may write logs, mutate state, raise exceptions, or perform I/O**, replacing one with another can alter observable behavior beyond the Boolean value.

~~~python
def should_allow(user):
    # Both calls may be expensive or have side effects.
    return has_permission(user) or (
        has_permission(user) and log_attempt(user)
    )
~~~

In terms of **truth value**, the expression looks like the absorption law with \(P=\text{has_permission(user)}\), but in the original code, when the first call returns `False`, `has_permission` may be called **a second time**. If the function is impure, two calls may yield different results. Furthermore, `log_attempt` may have a side effect. Therefore, apply logical transformations directly only to expressions that are **pure, deterministic, and produce Boolean values per their contract**. For code with side effects, evaluation order and observable behavior must be checked.

For precomputed Boolean values, the expression:

~~~python
allowed = is_verified and (is_paid or is_trial)
~~~

can be compared via truth tables in the Boolean sense. For function calls, one must also examine **execution order, short-circuiting, exceptions, and state effects**. In Python, `and` and `or` can also **return one of the operands** rather than strictly returning `True`/`False` if operands are non-Boolean.

### 13.3. Data Filters and SQL: Watch Out for NULL

This lesson's propositional logic uses **two values T/F**. In SQL, many comparisons involving **NULL** yield **UNKNOWN**, creating a three-valued logic system in query contexts.

For example, a condition analogous to \(P\lor\neg P\) is always true in two-valued Boolean logic. Yet in SQL, if column `score` is `NULL`, the expression:

~~~sql
score > 10 OR NOT (score > 10)
~~~

can evaluate to **UNKNOWN**, so that row is not retained by `WHERE`, which selects only **TRUE** conditions. Thus, one cannot automatically apply the conclusion "always true, so the filter can be removed" without checking how SQL handles NULL. One must understand the semantics of data types and operators in the target system.

### 13.4. Networks, Operating Systems, and Flag Bits

Some systems store state using flag bits. When inspecting two flags such as `connected` and `authorized`, Boolean logic tells us whether a condition like "connected **and** authorized" holds. However, data may be updated **concurrently**, or flags may be read at different times. Truth tables accurately describe relationships between **input values at a single instant or consistent snapshot**, but by themselves they do not prove the actual input values were read consistently.

Similarly, for network packets, a rule "process only if format check succeeds and source is allowed" can be written with Boolean conjunction, yet overall system security also depends on the inspected data, check timing, and how the system executes subsequent operations.

### 13.5. Algorithms, Data Structures, and Conditional Expressions

Loop conditions, tree traversals, null-element checks, and termination conditions often combine multiple comparisons. Truth tables help check transformations:

\[
\neg(\text{hasItem}\land\text{isValid})
\equiv
\neg\text{hasItem}\lor\neg\text{isValid}.
\]

However, in a loop, one must check whether a condition is evaluated when an index is out of bounds. For example, in Python:

~~~python
# For a list items and index i:
safe = (i < len(items)) and (items[i] == target)
~~~

If `i` is a **non-negative** integer index and `items` does not change during the check, the right side is evaluated only when the index is still less than the length. However, to guarantee a completely valid index in Python, one must check **`0 <= i < len(items)`** because negative indices have a special meaning. Reversing the order of the two sides:

~~~python
# May access an invalid index before checking the length condition.
unsafe = (items[i] == target) and (i < len(items))
~~~

can raise `IndexError` when `i` is out of bounds. This illustrates how truth tables of **already computed Boolean values** do not fully model evaluation of code that can fail.

## 14. Common Reasoning Mistakes

| Misconception | Why It Is Wrong | How to Fix |
|---|---|---|
| "OR means exactly one side" | \(\lor\) includes the TT case | Use XOR \(\oplus\) if you want exactly one side |
| "If P then Q" means "If Q then P" | The converse states something different | Find the counterexample \(P=T,Q=F\) |
| "P false makes P→Q false" | Implication is only false when P is true and Q is false | Look up the implication row |
| "Not (P and Q)" equals "not P and not Q" | De Morgan's law changes AND to OR | \(\neg(P\land Q)\equiv\neg P\lor\neg Q\) |
| "Two expressions match on 3 examples, so they are equivalent" | Not all assignments were checked | Build the full table or prove using laws |
| "An expression with a true row is a tautology" | That is only satisfiability | Check **every** row |
| "Rewriting a condition cannot change behavior" | Code may have side effects, exceptions, or non-Boolean data | Check language semantics and evaluation order |
| "Extra variables don't need to be in the table" | Must consider every variable present in either expression | Use the union of variables from both sides |
| "Enough rows, but columns can be shuffled" | Columns must refer to **the same assignment on the same row** | Label rows P, Q, R clearly |

A quick check tip: when suspecting two expressions are equivalent, test **all T**, **all F**, and then individual variations. If a differing row appears, you immediately have a counterexample; if none appears yet, you still need a full check or general proof.

## 15. Self-Practice Exercises

Build truth tables or transform using laws before viewing the answers. For each equivalence claim, state clearly **why it holds for every assignment** or provide **a counterexample row**.

**Exercise 1 — Two-variable table.** Evaluate \(P\land\neg Q\), \(P\lor\neg Q\), and \(P\to Q\) across the four assignments TT, TF, FT, FF.

**Exercise 2 — De Morgan.** Check:

\[
\neg(P\lor Q)\ \stackrel{?}{\equiv}\ \neg P\land\neg Q.
\]

**Exercise 3 — Absorption.** Prove \(P\land(P\lor Q)\equiv P\) using a table or the two cases \(P=T/F\).

**Exercise 4 — Reversing implication.** Is \(P\to Q\) equivalent to \(Q\to P\)? If not, give a counterexample.

**Exercise 5 — Contrapositive.** Prove \(P\to Q\equiv\neg Q\to\neg P\). Hint: replace implication with \(\neg P\lor Q\).

**Exercise 6 — Negating implication.** Check:

\[
\neg(P\to Q)\ \stackrel{?}{\equiv}\ P\land\neg Q.
\]

**Exercise 7 — Three variables.** Check equivalence:

\[
P\land(Q\lor R)\ \stackrel{?}{\equiv}\
(P\land Q)\lor(P\land R).
\]

**Exercise 8 — Counting rows.** How many rows does a truth table with 5 variables need? With 12 variables? Why does this count affect verification?

**Exercise 9 — Reading code conditions.** For three Boolean variables `verified`, `paid`, `trial`, is the expression:

~~~python
(verified and paid) or (verified and trial)
~~~

equivalent to:

~~~python
verified and (paid or trial)
~~~

? If Boolean variables are replaced by API calls with side effects, what else must be considered?

**Exercise 10 — SQL.** In SQL, why can we not immediately claim `(x > 10) OR NOT (x > 10)` always selects every row? Give a concrete data scenario.

### Suggested Answers

**Exercise 1.** Comparison table:

| \(P\) | \(Q\) | \(\neg Q\) | \(P\land\neg Q\) | \(P\lor\neg Q\) | \(P\to Q\) |
|:---:|:---:|:---:|:---:|:---:|:---:|
| T | T | F | F | T | T |
| T | F | T | T | T | F |
| F | T | F | F | F | T |
| F | F | T | F | T | T |

**Exercise 2.** Yes. When \(P,Q\) are both false, both sides are true; on the remaining three assignments, both sides are false. This is De Morgan's second law.

**Exercise 3.** Yes. If \(P=T\), \(P\land(P\lor Q)=T\); if \(P=F\), the entire expression equals F. The two cases cover all \(P\).

**Exercise 4.** No. Choose \(P=T, Q=F\): \(P\to Q=F\), whereas \(Q\to P=T\).

**Exercise 5.** Yes:

\[
\neg Q\to\neg P
\equiv \neg(\neg Q)\lor\neg P
\equiv Q\lor\neg P
\equiv\neg P\lor Q
\equiv P\to Q.
\]

**Exercise 6.** Yes:

\[
\neg(P\to Q)\equiv\neg(\neg P\lor Q)
\equiv\neg\neg P\land\neg Q
\equiv P\land\neg Q.
\]

**Exercise 7.** Yes, that is the distributive law. You can build an eight-row table, or check that if \(P=F\) both sides are false, and if \(P=T\) both sides equal \(Q\lor R\).

**Exercise 8.** 5 variables have \(2^5=32\) rows; 12 variables have \(2^{12}=4096\) rows. Row counts grow exponentially, making manual tables quickly impractical.

**Exercise 9.** Yes, if inputs are already pure Booleans, by the distributive law. With API calls, one must consider side effects, evaluation order, short-circuiting, exceptions, the possibility of two calls returning different results, and business requirements.

**Exercise 10.** If `x` is **NULL**, the condition `x > 10` can be **UNKNOWN**; `NOT UNKNOWN` is also UNKNOWN, and `UNKNOWN OR UNKNOWN` remains UNKNOWN. The filter in `WHERE` does not select that row.

## 16. Checklist Before Concluding Two Expressions Are Equivalent

- [ ] I have clearly identified the **propositions and variable set** of both sides.
- [ ] I used the exact meanings of **NOT, AND, OR, XOR, →, ↔**.
- [ ] I placed parentheses to eliminate precedence ambiguity.
- [ ] I have all **\(2^n\)** rows, without duplicating or omitting assignments.
- [ ] I computed intermediate columns and compared the **final two columns on the same assignment**.
- [ ] I understand that **one differing row is a sufficient counterexample**.
- [ ] If concluding equivalence, I checked **every row** or provided a valid transformation/proof.
- [ ] I distinguished tautologies, contradictions, satisfiability, and logical equivalence.
- [ ] When translating into code, I accounted for data types, evaluation order, side effects, exceptions, and undefined data.

**Main takeaway:** truth tables turn a logical claim into a systematic check over **all Boolean value combinations**. They help prove equivalence, refute via counterexamples, and verify inference rules. When applying them to algorithms, program conditionals, operating systems, networks, or databases, keep a clear boundary between **equivalence of truth values** and **the overall behavior of a real system**.
