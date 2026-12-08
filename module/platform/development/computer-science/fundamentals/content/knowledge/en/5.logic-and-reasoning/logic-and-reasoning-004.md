# Negating Propositions and De Morgan's Laws

> **Chapter:** Logic and Reasoning  
> **Focus:** Understand how to negate a logical statement, prove and apply De Morgan's two laws; transform conditions in algorithms, programs, sets, and models with quantifiers.

Suppose a library system allows borrowing a book only when **the user is logged in and the account is active**. A developer needs to determine the condition to **reject** the borrow operation. Should the user be rejected only when both *not logged in* **and** *the account is not active*?

No. If even **one** of the two mandatory conditions is not met, the operation must already be rejected. We must distinguish:

- Allow condition: "Logged in **and** account is active".
- Correct negation: "**Not logged in or** account is **not** active".

Transforming **not (A and B)** into **(not A) or (not B)** is one of the two **De Morgan's laws**. They appear constantly in program branching, testing, data querying, logic circuit design, and reasoning about system behavior.

## 1. Learning Objectives

After this lesson, you can:

1. Identify propositions, true/false values, and the meaning of negation.
2. State De Morgan's two laws accurately in words, logical notation, and truth tables.
3. Negate nested conditions, comparisons, and statements with the quantifiers "for all" and "there exists".
4. Distinguish the negation of an implication from ordinary negation of each side.
5. Apply the laws to Python conditionals, authorization, database queries, and test design.
6. Recognize limitations when programming with non-Boolean values, `NULL`, or special floating-point numbers.

## 2. Propositions and Truth Values

In **propositional logic**, a **proposition** is a statement with a definite truth value: **true** (denoted \(T\)) or **false** (denoted \(F\)). For instance:

| Statement | Is it a proposition? | Explanation |
| --- | --- | --- |
| "2 is an even number." | Yes | True. |
| "7 is less than 3." | Yes | False. |
| "Book code `000127` currently exists in the catalog." | Yes, when the catalog and time are specified | True or false according to data at the time checked. |
| "Open the door!" | Not in the standard propositional sense | This is an imperative sentence, not asserting true/false fact. |
| "\(x > 5\)" with \(x\) undetermined | It is an **open proposition**, lacking a fixed truth value | Needs an assignment to \(x\) or a quantifier. |

Statement \(P\) can be written:

\[
P = \text{"The user is logged in"}.
\]

Statement \(Q\) can be written:

\[
Q = \text{"The account is active"}.
\]

We will use the symbols:

| Symbol | Name | Meaning |
| --- | --- | --- |
| \(\neg P\) | Negation (*NOT*) | "Not \(P\)". |
| \(P\land Q\) | Conjunction (*AND*) | Both \(P\) and \(Q\) are true. |
| \(P\lor Q\) | Inclusive disjunction (*OR*) | At least one of \(P,Q\) is true; both being true still satisfies it. |
| \(P\Rightarrow Q\) | Implication (*implication*) | "If \(P\) then \(Q\)" in the formal logic sense. |
| \(P\Leftrightarrow Q\) | Biconditional (*biconditional*) | \(P,Q\) have the same truth value. |

**Note on OR:** In standard propositional logic, \(\lor\) is **inclusive OR**. If the requirement is "exactly one of the two", that is **exclusive OR** (*XOR*), a different operator. Never assume "or" in natural language means XOR without an explicit constraint.

### 2.1. Truth Table of NOT, AND, and OR

| \(P\) | \(Q\) | \(\neg P\) | \(P\land Q\) | \(P\lor Q\) |
| :---: | :---: | :---: | :---: | :---: |
| T | T | F | T | T |
| T | F | F | F | T |
| F | T | T | F | T |
| F | F | T | F | F |

A truth table lists Boolean input combinations and shows the expression's output for each combination. With \(n\) independent propositional variables, a full table has \(2^n\) rows.

## 3. What Does Negating a Proposition Mean?

The negation of \(P\), written \(\neg P\), is the statement that is true when \(P\) is false and false when \(P\) is true.

| \(P\) | \(\neg P\) |
| :---: | :---: |
| T | F |
| F | T |

Example:

- \(P\): "Available book copies are greater than 0".
- \(\neg P\): "Available book copies are **not greater than 0**".
- If the book count is a standard integer, \(\neg P\) is equivalent to "book copies are less than or equal to 0".

Negation must apply to the **entire meaning** of the statement. One cannot simply insert the word "not" at an arbitrary spot and assume the result is correct.

### 3.1. Double Negation

The negation of a negation brings us back to the original proposition:

\[
\neg(\neg P)\equiv P.
\]

For example, "it is false that the user is **not** logged in" is equivalent to "the user **is** logged in", in a two-valued true/false model where the proposition is clearly defined.

Here the symbol \(\equiv\) denotes **logical equivalence**: two expressions yield the same truth value for every assignment of variables. This is not variable assignment in a program.

### 3.2. Negation Differs from Arbitrary Sign Flipping

Consider the proposition "all records are valid". The correct negation is "**there exists at least one invalid record**", not "all records are invalid".

Similarly, the negation of "the user has permission A or permission B" is "the user lacks permission A **and** lacks permission B". Changing **or** to **and** is mandatory when pushing negation inside two clauses, as shown next.

## 4. De Morgan's Two Laws

For two propositions \(P,Q\), we have:

\[
\boxed{\neg(P\land Q)\equiv(\neg P)\lor(\neg Q)}
\]

\[
\boxed{\neg(P\lor Q)\equiv(\neg P)\land(\neg Q)}
\]

Read in words:

1. **Not both P and Q** is equivalent to **not P or not Q**.
2. **Not (P or Q)** is equivalent to **not P and not Q**.

Remember the rule of manipulation: **when pushing NOT through parentheses, switch AND to OR, switch OR to AND, and negate each inner term.**

### 4.1. Intuitive Understanding of the First Law

The condition `P AND Q` is true only when **both** sides are true. Therefore, the condition **fails** if **at least one** side is false:

\[
\neg(P\land Q)\equiv\neg P\lor\neg Q.
\]

Example:

> "It is not true that the borrower is logged in **and** still has borrowing privileges."

This means:

> "The borrower is **not logged in** **or** **no longer has borrowing privileges**."

Both negated conditions may hold simultaneously. OR here does not require that only one condition be false.

### 4.2. Intuitive Understanding of the Second Law

The condition `P OR Q` is true when **at least one** side is true. To make it **false**, **both** sides must be false:

\[
\neg(P\lor Q)\equiv\neg P\land\neg Q.
\]

Example:

> "It is not true that the user is the document owner **or** an administrator."

This means:

> "The user is **not** the document owner **and** **not** an administrator."

### 4.3. Proof by Truth Table

To confirm two expressions are equivalent, simply compare their result columns across every combination of \(P,Q\):

| \(P\) | \(Q\) | \(\neg(P\land Q)\) | \(\neg P\lor\neg Q\) | \(\neg(P\lor Q)\) | \(\neg P\land\neg Q\) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| T | T | F | F | F | F |
| T | F | T | T | F | F |
| F | T | T | T | F | F |
| F | F | T | T | T | T |

Column 3 matches column 4 completely, and column 5 matches column 6 completely. Thus, both De Morgan's laws hold for **every** Boolean assignment to \(P,Q\).

A single example only illustrates, whereas a full truth table is an **exhaustive verification** for this two-variable expression.

## 5. How to Negate a Compound Condition

We follow this procedure:

1. Identify **the entire expression to be negated**.
2. Place explicit parentheses to clarify the `AND` and `OR` structure.
3. Apply De Morgan's laws from outside in; flip the connectives and negate the components.
4. Simplify double negations if any exist.
5. Double-check using a truth table, counterexample, or boundary cases.

### 5.1. Two-Condition Example

Original expression:

\[
P\land Q.
\]

Negate the entire expression:

\[
\neg(P\land Q).
\]

By De Morgan's law:

\[
\neg P\lor\neg Q.
\]

The negation is **not** \(\neg P\land\neg Q\), because that result is true only when **both** sides are false, whereas the negation of `P AND Q` must be true as soon as **one** side is false.

### 5.2. Three-Condition Example

Suppose inventory intake is allowed when:

```text
co_quyen AND (ma_sach_hop_le OR duoc_phep_tao_ma)
```

Let \(A=\) has permission, \(B=\) valid code, \(C=\) allowed to create code. The rejection condition is:

\[
\begin{aligned}
&\neg\bigl(A\land(B\lor C)\bigr)\\
&\equiv\neg A\lor\neg(B\lor C)\\
&\equiv\neg A\lor(\neg B\land\neg C).
\end{aligned}
\]

Read as: **lacks permission**, or **both has an invalid code and is not allowed to create a code**.

This is a common programming mistake: transforming it into

```text
(NOT A OR NOT B) AND NOT C
```

This wrong expression alters the grouping of conditions. When negating nested structures, preserve parentheses at every step.

### 5.3. Two-Group Condition Example

We want to negate:

\[
(A\land B)\lor(C\land\neg D).
\]

Steps:

\[
\begin{aligned}
&\neg\bigl((A\land B)\lor(C\land\neg D)\bigr)\\
&\equiv\neg(A\land B)\land\neg(C\land\neg D)\\
&\equiv(\neg A\lor\neg B)\land(\neg C\lor\neg\neg D)\\
&\equiv(\neg A\lor\neg B)\land(\neg C\lor D).
\end{aligned}
\]

In the last step, \(\neg\neg D\equiv D\) by the double negation rule. Parentheses cannot be rearranged arbitrarily; the result must maintain the condition's grouping structure.

### 5.4. Extension to Multiple Clauses

For \(n\) propositions:

\[
\neg(P_1\land P_2\land\cdots\land P_n)
\equiv \neg P_1\lor\neg P_2\lor\cdots\lor\neg P_n,
\]

\[
\neg(P_1\lor P_2\lor\cdots\lor P_n)
\equiv \neg P_1\land\neg P_2\land\cdots\land\neg P_n.
\]

The rule applies by repeating the two-term formula; \(\land\) and \(\lor\) are associative. The condition "not every step succeeded" therefore means "at least one step failed", provided each step has a definite true/false status.

## 6. Negating Comparisons and Watching Boundaries

In standard ordered numeric domains, comparisons can be negated as follows:

| Condition | Negation |
| --- | --- |
| \(x=5\) | \(x\ne5\) |
| \(x\ne5\) | \(x=5\) |
| \(x>5\) | \(x\le5\) |
| \(x\ge5\) | \(x<5\) |
| \(x<5\) | \(x\ge5\) |
| \(x\le5\) | \(x>5\) |

This allows simplifying conditions that contain multiple comparisons.

### 6.1. Negating a Value Range

A product receives a discount when \(100\le x\le500\), where \(x\) is the order value:

\[
\text{In range}=(x\ge100)\land(x\le500).
\]

Negation:

\[
\begin{aligned}
\neg\bigl((x\ge100)\land(x\le500)\bigr)
&\equiv (x<100)\lor(x>500).
\end{aligned}
\]

Outside the range means **less than 100 or greater than 500**. The two endpoints 100 and 500 do **not** lie outside if the original interval includes both endpoints.

Conversely:

\[
\neg((x<100)\lor(x>500))
\equiv(x\ge100)\land(x\le500).
\]

### 6.2. Boundary Bug Example

Initial condition:

```python
hop_le = (0 <= so_luong <= 100)
```

Correct negation, with `so_luong` being an integer:

```python
khong_hop_le = (so_luong < 0) or (so_luong > 100)
```

The expression

```python
khong_hop_le = (so_luong <= 0) or (so_luong >= 100)
```

is **wrong** if 0 and 100 are permitted: it rejects both endpoints. When transforming conditions, test values **right at the boundaries**, not just inside or outside the interval.

### 6.3. Limitations: Non-Standard Numbers, NaN, and Missing Values

In Python, the special floating-point value `nan` (*Not a Number*) does not obey standard total-order comparisons:

```python
x = float("nan")
print(not (x > 0))  # True
print(x <= 0)        # False
```

With `NaN`, the expression `not (x > 0)` is **not equivalent** to `x <= 0`. This **does not refute De Morgan**: De Morgan still holds for Boolean expressions `P` and `Q`. What fails is the auxiliary step of **flipping the comparison operator**, which implicitly assumes values have a total order.

If data can be `NaN`, `None`, or missing, explicitly define how to handle them before replacing negations with "dual" comparison operators. The algebraic examples above assume ordinary numbers with standard ordering.

## 7. Negating an Implication

Besides AND/OR, there are statements of the form "if \(P\) then \(Q\)":

\[
P\Rightarrow Q.
\]

In propositional logic:

\[
P\Rightarrow Q \equiv \neg P\lor Q.
\]

To negate:

\[
\begin{aligned}
\neg(P\Rightarrow Q)
&\equiv\neg(\neg P\lor Q)\\
&\equiv\neg\neg P\land\neg Q\\
&\equiv P\land\neg Q.
\end{aligned}
\]

Thus, **the negation of "if P then Q" is "P is true and Q is false"**.

Example:

> Rule: "If a borrow request is accepted, then the system creates a borrow record."

To prove the rule is **violated**, one must show:

> "There is an accepted request **yet** the system **did not** create a borrow record."

The fact that "a request was not accepted" by itself does **not** refute the rule above, because the implication \(P\Rightarrow Q\) is false only when \(P\) is true and \(Q\) is false.

### 7.1. Truth Table for Negating Implication

| \(P\) | \(Q\) | \(P\Rightarrow Q\) | \(\neg(P\Rightarrow Q)\) | \(P\land\neg Q\) |
| :---: | :---: | :---: | :---: | :---: |
| T | T | T | F | F |
| T | F | F | T | T |
| F | T | T | F | F |
| F | F | T | F | F |

Only one row is a counterexample to the implication. When designing tests and specifications, finding **cases where the antecedent is true yet the conclusion is false** is the natural way to test an "if... then..." rule.

## 8. Negating "For All" and "There Exists" Statements

In practice, technical requirements often refer to **all** elements or **at least one** element:

- "**Every** valid request must be checked for permissions."
- "**There exists** a duplicate book code in the catalog."
- "**No** record has a negative borrowed copy count."

The words "every/all" and "there exists" are formalized using **quantifiers**:

| Symbol | Name | Interpretation |
| --- | --- | --- |
| \(\forall x\in D: P(x)\) | Universal quantifier | For every \(x\) in domain \(D\), \(P(x)\) is true. |
| \(\exists x\in D: P(x)\) | Existential quantifier | There is at least one \(x\) in \(D\) such that \(P(x)\) is true. |

### 8.1. Two Quantifier Negation Rules

\[
\boxed{\neg(\forall x\in D:\ P(x))
\equiv\exists x\in D:\ \neg P(x)}
\]

\[
\boxed{\neg(\exists x\in D:\ P(x))
\equiv\forall x\in D:\ \neg P(x)}
\]

Read:

1. **Not every \(x\) satisfies \(P\)** ⇔ **There exists at least one \(x\) not satisfying \(P\)**.
2. **There exists no \(x\) satisfying \(P\)** ⇔ **Every \(x\) does not satisfy \(P\)**.

Examples:

| Statement | Correct Negation |
| --- | --- |
| "Every borrow record has a responsible user." | "There exists at least one borrow record without a responsible user." |
| "At least one user is currently logged in." | "No user is currently logged in." |
| "Every request responds under 1 second." | "At least one request has a response time **not under 1 second**." |
| "There exists a record with a duplicate book code." | "Every pair of distinct records has different book codes." |

In the last row, to state it accurately we must specify the domain as **pairs of distinct records**; avoid confusing a condition on a single record with uniqueness across the entire set.

### 8.2. Why "Not All" Is Not "All Are Not"

Suppose three borrow requests have statuses `Approved, Pending, Approved`.

- "All requests are approved" is **false**.
- "Not all requests are approved" is **true**, because one request is pending.
- "All requests are unapproved" is **false**, because two requests are still approved.

This is a very common linguistic error: when negating a universal quantifier, you must switch to **existence of a counterexample**, not turn the entire domain into the negation.

### 8.3. Empty Domain

If the domain \(D\) is empty:

- \(\forall x\in D:P(x)\) is considered **true** in classical logic, because there is no counterexample.
- \(\exists x\in D:P(x)\) is **false**, because there is no element to act as a witness.

Hence the quantifier negation rules remain consistent even with an empty domain. In testing, this reminds us to check **empty lists**: an `all(...)` call can return `True` on an empty list and remain mathematically true by definition, even if business rules require the list to have at least one item.

### 8.4. Nested Quantifiers

Suppose "every user has **at least one** favorite book":

\[
\forall u\in U:\ \exists b\in B:\ Favorite(u,b).
\]

Negation:

\[
\begin{aligned}
&\neg\bigl(\forall u\in U:\exists b\in B:Favorite(u,b)\bigr)\\
&\equiv\exists u\in U:\neg\bigl(\exists b\in B:Favorite(u,b)\bigr)\\
&\equiv\exists u\in U:\forall b\in B:\neg Favorite(u,b).
\end{aligned}
\]

This means **there exists a user who does not favor any book** in domain \(B\). Quantifier order matters greatly: "everyone has at least one favorite book" is **not** synonymous with "there is one book favored by everyone".

## 9. Extending De Morgan's Laws to Sets and Filter Conditions

Propositional logic connects directly to set operations.

Suppose \(D\) is all books in the catalog:

- \(A\): set of books in the computer science category.
- \(B\): set of books with available copies.

Then:

- \(A\cap B\): books **in the computer science category and available**.
- \(A\cup B\): books **in the computer science category or available**.
- \(D\setminus A\): books **not** in the computer science category within domain \(D\).

De Morgan's two laws for sets:

\[
D\setminus(A\cap B)
=(D\setminus A)\cup(D\setminus B),
\]

\[
D\setminus(A\cup B)
=(D\setminus A)\cap(D\setminus B).
\]

The first law tells us: books **not both in the category and available** are books **not in the category or no longer available**. The second tells us: books **neither in the category nor available** are books **outside both sets**.

### 9.1. Visualizing with Filter Conditions

A filter to "exclude books belonging to both \(A\) and \(B\)" retains every element **outside the intersection** \(A\cap B\). The condition for retained elements is:

```text
(not in A) OR (not in B)
```

Not:

```text
(not in A) AND (not in B)
```

The second, incorrect condition keeps only books belonging to **neither set**, dropping elements that belong to only one set. This is a crucial distinction when designing queries and UI filters.

## 10. Applying De Morgan's Laws in Source Code

### 10.1. Simplifying Denial Conditions

Suppose an API allows an operation only if the user is **authenticated** and (**is the owner** or **is an administrator**):

```python
def duoc_phep(xac_thuc: bool, chu_so_huu: bool, quan_tri: bool) -> bool:
    return xac_thuc and (chu_so_huu or quan_tri)


def bi_tu_choi(xac_thuc: bool, chu_so_huu: bool, quan_tri: bool) -> bool:
    return (not xac_thuc) or ((not chu_so_huu) and (not quan_tri))
```

We have:

\[
\begin{aligned}
&\neg(A\land(B\lor C))\\
&\equiv\neg A\lor\neg(B\lor C)\\
&\equiv\neg A\lor(\neg B\land\neg C).
\end{aligned}
\]

The denial condition becomes easy to read as:

> "Deny if **not authenticated**, or **neither the owner nor an administrator**."

In real systems, variables must be derived from authoritative sources. Rewriting Boolean expressions alone does not solve authentication, authorization, or identity spoofing.

### 10.2. Verifying Two Expressions Over All Boolean Combinations

To self-check whether a transformation is valid, we can iterate through \(2^3=8\) combinations of three conditions:

```python
from itertools import product


for a, b, c in product((False, True), repeat=3):
    goc = not (a and (b or c))
    de_morgan = (not a) or ((not b) and (not c))
    assert goc == de_morgan
```

This is exhaustive verification for **three Boolean variables**; it does not mean we can exhaustively test every input and state of a real application. Matching across both expressions proves **logical equivalence** in the considered domain, not that the original business rule was chosen correctly.

### 10.3. Keeping Parentheses Clear

In Python, for the logical operators `not`, `and`, `or`, the precedence order is:

1. `not`,
2. `and`,
3. `or`.

Therefore:

```python
not a and b       # (not a) and b
not (a and b)     # (not a) or (not b)
```

The two expressions are **not equivalent**. For instance, \(a=True\), \(b=False\) gives:

| Expression | Result |
| --- | --- |
| `(not a) and b` | `False` |
| `not (a and b)` | `True` |

In nested conditions, adding parentheses usually clarifies intent better than relying on operator precedence.

### 10.4. Non-Boolean Values in Python

In Python, `not` always returns a Boolean value, whereas `and` and `or` can **return the operand itself** rather than `True` or `False`:

```python
print("" or "du_phong")  # "du_phong"
print("" and "du_phong") # ""
print(not "")            # True
```

The operators rely on **truthiness** rules. Therefore, if you write:

```python
ket_qua = a or b
```

do not assume `ket_qua` always has type `bool`. To discuss De Morgan's laws as true/false logical transformations, ensure propositions represent Boolean values or clearly understand how the language converts values to Booleans.

**Short-circuit evaluation:** with `and` and `or`, Python may skip evaluating the second side once the result is determined. The two basic De Morgan forms **preserve operand order** and inspect the same operands under normal Boolean conditions. However, **other** logical refactorings such as reordering, distributing, or duplicating expressions can change how many times or in what order side effects occur (writing files, sending requests, incrementing counters), even when the expressions remain truth-functionally equivalent for pure propositions. When refactoring, keeping conditions pure (side-effect-free) makes verification much easier.

## 11. Databases: Boolean Logic and NULL Values

SQL commonly uses **three-valued logic** in expressions involving `NULL`:

- `TRUE`,
- `FALSE`,
- `UNKNOWN` — when the result cannot be determined from data, such as comparing an unknown value.

For example, `age >= 18` can be `UNKNOWN` if `age IS NULL`. The operator `NOT UNKNOWN` remains `UNKNOWN`; it does not turn into `TRUE`.

### 11.1. Caution When Filtering Missing Data

Suppose a users table has an `active` column that can be `TRUE`, `FALSE`, or `NULL`.

```sql
SELECT user_id
FROM users
WHERE NOT (active = TRUE);
```

This query returns rows where the `WHERE` condition is `TRUE`. With `active = NULL`, the comparison `active = TRUE` is `UNKNOWN`; its negation remains `UNKNOWN`, so the row is excluded from the result.

If business logic defines "inactive" to include undetermined values, the designer must **write the rule explicitly**:

```sql
SELECT user_id
FROM users
WHERE active = FALSE OR active IS NULL;
```

The two queries return different results because business requirements for missing data differ. Never assume `NULL` means `FALSE`.

### 11.2. Do De Morgan's Laws Still Hold in SQL?

For SQL's standard logical operators `AND`, `OR`, and `NOT`, De Morgan's identities **still hold in standard SQL three-valued logic**:

```sql
-- Two logically equivalent conditions in SQL:
NOT (a AND b)
(NOT a) OR (NOT b)
```

Yet the result can be `UNKNOWN`; `WHERE` retains only rows where the condition is `TRUE`. Bugs usually arise from **assumptions about NULL** or replacing `NOT` with a dual comparison operator without considering data types, not from De Morgan's laws themselves.

For example, with `NULL`:

```sql
-- Both expressions yield UNKNOWN when x is NULL:
NOT (x > 5)
x <= 5
```

In SQL, both cases above evaluate to `UNKNOWN` when `x IS NULL`, so both expressions *have the same UNKNOWN result in this case*. However, the critical point when wanting to select missing rows is that **neither selects NULL rows**. If the requirement is "value not greater than 5 or unknown", add an explicit condition:

```sql
WHERE x <= 5 OR x IS NULL
```

Do not assume `NOT (x > 5)` will include rows with missing values. For standard numeric types in SQL, `NOT (x > 5)` and `x <= 5` are logically equivalent, **even when both yield UNKNOWN on NULL**; the difference lies in how the business logic wants to treat UNKNOWN.

### 11.3. `NOT IN` and NULL Values

A common source of bugs:

```sql
SELECT book_id
FROM books
WHERE book_id NOT IN (
    SELECT book_id FROM reserved_books
);
```

If the subquery result contains `NULL`, the `NOT IN` check can produce `UNKNOWN` for values that do not explicitly match, causing rows to be dropped unexpectedly. When checking "there exists no related record", in many cases consider `NOT EXISTS` with an explicit correlated condition:

```sql
SELECT b.book_id
FROM books AS b
WHERE NOT EXISTS (
    SELECT 1
    FROM reserved_books AS r
    WHERE r.book_id = b.book_id
);
```

This is an example of translating **negation of existence** into a query: "there exists no reservation record with the same book ID". Key constraints, missing values, and business semantics still need separate specification.

## 12. Applications in Testing and Specifications

### 12.1. Deriving Failure Conditions from Success Conditions

Suppose an order is valid when:

\[
Valid = HasStock \land Paid \land HasAddress.
\]

The **invalid** condition:

\[
\neg Valid = \neg HasStock \lor\neg Paid\lor\neg HasAddress.
\]

From there, minimal test cases for each failure cause can be organized:

| Case | Has Stock | Paid | Has Address | Valid? |
| --- | :---: | :---: | :---: | :---: |
| All satisfied | T | T | T | Yes |
| Out of stock | F | T | T | No |
| Unpaid | T | F | T | No |
| Missing address | T | T | F | No |
| Two conditions unsatisfied | F | F | T | No |

The first four rows test the valid case and each individual failure cause; the last row illustrates multiple simultaneous errors. If the system must return **a single prioritized error code**, acceptance criteria must also specify **error priority ordering**. Logic decides validity; it does not by itself decide which message must appear first.

### 12.2. Constructing Counterexamples for a "For All" Requirement

Requirement:

> "Every successful borrow request records exactly one borrow slip and decrements available book copies by exactly one."

Negation:

> "There exists at least one successful borrow request that **does not record exactly one slip or does not decrement copies by exactly one**."

We can seek counterexamples via scenarios:

- The system returns success without saving the slip.
- The system saves two slips for the same operation.
- The system decrements two copies due to duplicate request processing.
- The system creates the slip without decrementing the copy count.

In testing, **finding one valid counterexample** suffices to refute "all requests are correct". Conversely, testing several requests and seeing them pass does not prove all possible requests will pass.

### 12.3. System Invariants

An invariant typically has the form:

\[
\forall s\in ReachableStates:\ P(s).
\]

Negation:

\[
\exists s\in ReachableStates:\ \neg P(s).
\]

For example, to refute the invariant "available copies are always non-negative", one only needs to find a **reachable state** with a negative copy count. **Reachability** is critical: fabricating a nonsensical combination of data does not prove the system can produce that combination through valid operations.

Model checking can search event sequences leading to a counterexample; formal proof attempts to guarantee no reachable state violates the condition, within the modeled assumptions.

## 13. Connections to Digital Circuits, Operating Systems, and Computer Networks

### 13.1. Logic Circuits

`AND`, `OR`, `NOT` gates in digital circuit design implement Boolean operations. Two common gates:

- **NAND:** output \(\neg(P\land Q)\).
- **NOR:** output \(\neg(P\lor Q)\).

De Morgan's laws allow expressing:

\[
NAND(P,Q)=\neg P\lor\neg Q,
\]

\[
NOR(P,Q)=\neg P\land\neg Q.
\]

For instance, a NAND circuit can be interpreted as an OR gate receiving **two inverted inputs**, in terms of Boolean function. Choosing how to wire real gates also depends on component types, propagation delay, power consumption, and design constraints.

### 13.2. Operating Systems

A task is eligible to run if:

\[
Ready\land HasResources.
\]

The **cannot run yet** condition is:

\[
\neg Ready\lor\neg HasResources.
\]

This helps express waiting-handler branches cleanly. However, a real scheduler also checks priorities, process states, CPU policies, and many other conditions. The expression is **a simplified model**, not a full description of the operating system's scheduling algorithm.

### 13.3. Networks and Services

A request may be accepted when:

\[
Authenticated\land(Owner\lor Admin).
\]

Rejected when:

\[
\neg Authenticated\lor(\neg Owner\land\neg Admin).
\]

The expression helps build **authorization tests**, yet does not by itself prevent network errors, missing authentication, or authorization checks based on stale data. Services must enforce conditions in an authoritative component and handle unknown states safely.

In distributed systems, "service fails health check **or** does not respond in time" may trigger an alert. Yet "no response received" does not necessarily prove the service has crashed: it could be a network partition. Conditional logic must be tied to the **definition of observed signals**.

## 14. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| \(\neg(P\land Q)\equiv\neg P\land\neg Q\) | Negating AND needs only **one** side false. | Use \(\neg P\lor\neg Q\). |
| \(\neg(P\lor Q)\equiv\neg P\lor\neg Q\) | Negating OR requires **both** sides false. | Use \(\neg P\land\neg Q\). |
| "Not all are true" → "All are false". | Wrongly changes universal quantifier. | "There exists at least one false element." |
| Negating "If P then Q" with "If P then not Q". | The new expression can be true when \(P\) is false; not the negation. | Use \(P\land\neg Q\). |
| `not a and b` instead of `not (a and b)`. | Parentheses determine the scope of NOT. | `(not a) or (not b)`. |
| Turning `not (x >= 0)` into `x < 0` without checking special values. | With NaN or other data types, standard ordering laws may not apply. | Define data domain and special-value handling. |
| Treating `NULL` as `FALSE` in SQL. | `NULL` produces UNKNOWN in many comparisons. | State missing-data rules explicitly, use `IS NULL` where appropriate. |
| Reordering conditions while ignoring side effects or evaluation order. | Logically equivalent expressions may execute side-effecting tasks a different number of times. | Keep conditions pure; verify short-circuiting and effects. |

## 15. Practice Exercises and Suggested Answers

### Exercise 1 — Negating Simple Conditions

With \(P=\) "authenticated", \(Q=\) "email confirmed", negate:

1. \(P\land Q\).
2. \(P\lor Q\).
3. \(\neg P\land Q\).

**Answer:**

\[
\begin{aligned}
\neg(P\land Q)&\equiv\neg P\lor\neg Q,\\
\neg(P\lor Q)&\equiv\neg P\land\neg Q,\\
\neg(\neg P\land Q)&\equiv P\lor\neg Q.
\end{aligned}
\]

In part 3, the last step uses both De Morgan's law and double negation.

### Exercise 2 — Negating Nested Conditions

Suppose a system issues a slip only when:

```text
nguoi_dung_hop_le AND
(con_sach OR duoc_dat_truoc) AND
khong_bi_khoa
```

Write the condition for **not eligible to issue a slip**, keeping parentheses clear.

**Suggested answer:** Let \(A=\) valid user, \(B=\) book in stock, \(C=\) reserved, \(D=\) not locked:

\[
\begin{aligned}
\neg(A\land(B\lor C)\land D)
&\equiv\neg A\lor\neg(B\lor C)\lor\neg D\\
&\equiv\neg A\lor(\neg B\land\neg C)\lor\neg D.
\end{aligned}
\]

The user is ineligible if **invalid**, or **neither in stock nor reserved**, or **locked**.

### Exercise 3 — Negating an Interval

Write the negation of:

\[
(x\ge 18)\land(x<65).
\]

**Answer:** \(x<18\lor x\ge65\), for \(x\) in a standard ordered numeric domain. Pay special attention to boundaries 18 and 65: 18 is in the valid interval, while 65 is outside.

### Exercise 4 — Negating a Quantified Proposition

Negate the sentence:

> "Every test case has at least one successful run."

**Answer:** "**There exists at least one test case that has no successful runs**."

Formally:

\[
\begin{aligned}
&\neg\left(\forall t\in Tests:\ \exists r\in Runs(t): Success(r)\right)\\
&\equiv\exists t\in Tests:\ \forall r\in Runs(t):\neg Success(r).
\end{aligned}
\]

The result still holds if a test case has never been run: an empty domain `Runs(t)` makes the universal quantifier on the right true. In business terms, distinguish **"never run"** from **"ran and failed"** if reporting requires it.

### Exercise 5 — Finding a Bug in Code

A developer writes:

```python
if (not da_dang_nhap) and (not tai_khoan_hieu_luc):
    tu_choi_muon()
```

The system requirement is "allow borrowing only when **logged in and account is active**". Is the code correct?

**Answer:** No. The code rejects only when **both** conditions are false. It lets through someone who is logged in with an inactive account, and someone not logged in whose account is marked active. Correct condition:

```python
if (not da_dang_nhap) or (not tai_khoan_hieu_luc):
    tu_choi_muon()
```

If the system has unknown states or permission-check errors, add a safe handling policy for those states; Boolean conditions cover only determined two-valued cases.

### Exercise 6 — Verifying by Truth Table

Build a truth table for:

\[
\neg(P\land(Q\lor R))
\]

and

\[
\neg P\lor(\neg Q\land\neg R).
\]

There are \(2^3=8\) combinations to check. If all pairs of values match, the two expressions are equivalent. You can use Python to list combinations as in Section 10.2, then explain each row in natural language.

### Exercise 7 — SQL with Unknown Data

Suppose column `active` can hold `TRUE`, `FALSE`, `NULL`. Explain the difference between:

```sql
WHERE NOT (active = TRUE)
```

and

```sql
WHERE active = FALSE OR active IS NULL
```

**Answer:** The first query keeps only records where `NOT (active = TRUE)` is `TRUE`. With `NULL`, the expression evaluates to `UNKNOWN`, so the record is excluded. The second query keeps both `FALSE` and `NULL` per the explicitly written business rule. This is a difference in **missing-data handling policy**, not a failure of De Morgan's laws.

## 16. Checklist When Negating Conditions

Before modifying a logical condition in code, queries, or specifications, ask yourself:

1. Are the original proposition and **scope of the NOT operator** clearly marked with parentheses?
2. When pushing NOT through parentheses, did I **flip AND ↔ OR** and negate each term?
3. Did I simplify double negations accurately?
4. If "for all" or "there exists" appears, did I **flip the quantifier** along with negating the inner proposition?
5. If "if... then..." appears, did I identify the right counterexample \(P\land\neg Q\)?
6. For comparisons, did I test **boundary values** and specify the **data domain**?
7. Are there `NULL`, `NaN`, non-Boolean values, or side effects during evaluation?
8. Can I build a truth table or write tests to compare the old and new expressions?
9. Do the two expressions share the same **business meaning** and error-handling policy, or are they only equivalent in an ideal Boolean model?

## 17. Summary

**Accurate negation** is a core skill of logical thinking. De Morgan's two laws to remember:

\[
\boxed{\neg(P\land Q)\equiv\neg P\lor\neg Q}
\qquad
\boxed{\neg(P\lor Q)\equiv\neg P\land\neg Q}
\]

From them, we derive negations of nested conditions, "for all/there exists" statements, set conditions, authorization checks, and system invariants. The negation of "if \(P\) then \(Q\)" is **\(P\) is true and \(Q\) is false**, and the negation of "every case is true" is proven by **a single valid counterexample**.

When bringing logic into real programs, make sure the model matches the data: Booleans may differ from language truthiness, missing values can be UNKNOWN, and side effects can cause rewrites to change how the program executes. **Correct logical conditions, clear data scopes, and tested boundary cases** form the foundation for reliable algorithms, queries, and systems.
