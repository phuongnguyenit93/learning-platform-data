# Conditional Expressions in Programs and How They Differ from Mathematical Logic

> **Chapter:** Logic and Reasoning  
> **Scope:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting to how programs execute across operating systems, networks, databases, and real-world problems.

In mathematics, we can state "a person may view a document if and only if they are logged in and have access permission." In a program, that statement must become an expression like `authenticated and authorized`. It looks very similar to logical **and** (\(\land\)), yet for the program to behave correctly we also need to know: what value `authenticated` holds, which operand is evaluated first, whether the expression can throw an error or mutate state, and whether data can take an unknown value.

Understanding the differences between **mathematical propositions** and **machine-evaluated expressions** helps write accurate conditions, prove algorithms, avoid authorization bugs, and process data reliably. This lesson progresses from truth tables, logical transformations, and propositional definitions to the real-world semantics of `if`, `and`, `or`, `not`, comparisons, missing data, and concurrent access.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish propositions, predicates, conditional expressions, and branching statements.
2. Construct truth tables for negation, conjunction, disjunction, implication, and biconditional.
3. Translate verbal requirements into logical conditions, then implement them in code with clear grouping parentheses.
4. Explain **short-circuit evaluation**, evaluation order, side effects, and the difference between Boolean values and **truthiness**.
5. Identify where standard logical transformations require extra assumptions: `NULL` in SQL, `NaN`, missing values, exceptions, impure computations, and concurrency.
6. Use truth tables, boundary testing, and precondition/invariant reasoning to safeguard expression correctness.

## 2. Mathematical Propositions and Program Expressions

### 2.1. Propositions and Truth Values

A **proposition** is a declarative statement that has a true or false value under the considered interpretation. In **classical two-valued propositional logic**, \(T\) (true) and \(F\) (false) denote the two truth values; a proposition cannot simultaneously hold both values.

Examples:

- "8 is divisible by 2" is a true proposition.
- "9 is a prime number" is a false proposition.
- "This book can still be borrowed" becomes an evaluable proposition only when **which book** and **its state at which point in time** are specified.

The expression \(x>0\) with unassigned variable \(x\) is a **predicate**, not yet a closed proposition. When fixing \(x=4\), the predicate is true; when fixing \(x=-1\), it is false. We can also **quantify** it: \(\forall x\in\mathbb{N},\,x\ge0\) or \(\exists x\in\mathbb{Z},\,x<0\).

Not all mathematical logics are two-valued. Many-valued logic, intuitionistic logic, and temporal logic have their own rule systems. In this lesson, truth tables and basic transformations use **classical two-valued propositional logic**, then compare with the semantics of programming languages and SQL.

### 2.2. Expressions Are *Evaluated*, Statements Are *Executed*

In a Python program:

~~~python
age = 20
is_student = True

eligible = (age >= 18) and is_student
if eligible:
    print("Eligible")
~~~

- `age >= 18` and `is_student` are expressions; they are **evaluated** against the program's current state.
- `(age >= 18) and is_student` combines results according to Python's operator semantics.
- `if eligible:` is a **control-flow statement**, selecting which block runs.
- `print(...)` is an action with a **side effect**: writing to output.

The mathematical notation \(P\land Q\) describes a truth relation. By itself it does not instruct a machine to compute \(P\) before \(Q\) or vice versa, and it does not call functions or print messages. An expression in a programming language can perform such actions during evaluation.

### 2.3. State and Context Determine Conditions

The expression `balance >= amount` returns a result based on **the values of balance and amount at evaluation time**. If either variable changes before the program uses the result, the conclusion may no longer hold. In database workloads, two concurrent transactions may also see different states depending on isolation levels.

To reason rigorously, specify the **data domain**, **observation time**, **comparison rules**, and **actions that can mutate state**. This bridges logic, information representation, and computer systems.

## 3. Basic Logical Operations and Truth Tables

Let \(P,Q\) be two propositions with values T or F. Basic operations:

- **Negation** \(\neg P\): true when P is false.
- **Conjunction** \(P\land Q\): true when both P and Q are true.
- **Inclusive disjunction** \(P\lor Q\): true when at least one of P or Q is true; when both are true, the result is still true.
- **Implication** \(P\to Q\): false only when P is true and Q is false.
- **Biconditional** \(P\leftrightarrow Q\): true when P and Q share the same truth value.
- **Exclusive disjunction** \(P\oplus Q\): true when exactly one of P, Q is true.

| P | Q | ¬P | P ∧ Q | P ∨ Q | P → Q | P ↔ Q | P ⊕ Q |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F | F | T | F | F | T | T | F |
| F | T | T | F | T | T | F | T |
| T | F | F | F | T | F | F | T |
| T | T | F | T | T | T | T | F |

Under two-valued semantics, implication can be written:

\[
P\to Q\;\equiv\;\neg P\lor Q.
\]

Therefore "if P then Q" does **not** assert P is true; when P is false, the implication is true under this definition. This is **material implication** in propositional logic, which does not by itself describe real-world cause-and-effect relationships.

### 3.1. Implication Differs from an `if` Statement

Consider the requirement "If an account is active, then the account must have an identifier":

\[
\text{active}\to\text{hasId}.
\]

It corresponds to an invariant-check condition:

~~~python
def valid_account(active: bool, has_id: bool) -> bool:
    return (not active) or has_id
~~~

Conversely, the statement:

~~~python
if active:
    issue_notification()
~~~

only expresses **when to execute** `issue_notification`; it does not produce a truth value equivalent to `active → notification_sent`. The function may fail, mutate state, or fail to send the notification. To check postconditions after an operation, inspect the post-execution state and failure cases.

### 3.2. "If and Only If" Is Stronger Than "If"

\(P\to Q\) states only that P is a **sufficient condition** to deduce Q in the model; it does not say Q occurs only when P holds. \(P\leftrightarrow Q\) requires both \(P\to Q\) and \(Q\to P\).

For example, `allow = active and authorized` describes **if and only if** both conditions are satisfied is access granted. Knowing only "someone who is active and authorized can view the document" does not let us infer the rule for all other cases: there might be a special permission group. The specification must decide before coding.

## 4. Useful Logical Transformations

For two-valued propositions, we have the following rules:

| Rule | Formula | Usage |
| --- | --- | --- |
| Double negation | ¬¬P ≡ P | Remove repeated negation |
| De Morgan 1 | ¬(P ∧ Q) ≡ ¬P ∨ ¬Q | Negate simultaneous requirements |
| De Morgan 2 | ¬(P ∨ Q) ≡ ¬P ∧ ¬Q | Negate "at least one" condition |
| Commutative | P ∧ Q ≡ Q ∧ P; P ∨ Q ≡ Q ∨ P | Swap when only truth value matters |
| Associative | (P ∧ Q) ∧ R ≡ P ∧ (Q ∧ R) | Group conditions |
| Distributive | P ∧ (Q ∨ R) ≡ (P ∧ Q) ∨ (P ∧ R) | Rewrite conditional structure |
| Absorption | P ∨ (P ∧ Q) ≡ P | Remove logically redundant branch |
| Excluded middle | P ∨ ¬P ≡ T | Guaranteed only in classical two-valued logic |
| Contradiction | P ∧ ¬P ≡ F | Identify unsatisfiable conditions |

In Python, if subexpressions **always return bool and have no side effects or exceptions**, these transformations preserve the Boolean result. Yet programs also care about **execution order**, so two truth-functionally equivalent expressions are not necessarily behaviorally equivalent when operands call functions, access the network, or mutate data.

### 4.1. De Morgan Example in a Filter

Rule "not both verified and active":

~~~python
def cannot_use_feature(verified: bool, active: bool) -> bool:
    original = not (verified and active)
    rewritten = (not verified) or (not active)
    assert original == rewritten
    return original
~~~

With two pure Boolean variables, the two forms are equivalent. However, if `verified` and `active` are replaced by function calls with side effects or potential exceptions, check the change in execution order before treating the two snippets as safe replacements.

### 4.2. Using Counterexamples to Refute Invalid Inference

Claiming "from P → Q and Q, infer P" is **affirming the consequent**, a fallacy. For example: "If a book is a Python programming book then it belongs to the tech category; this book belongs to the tech category; therefore it is a Python book" is invalid. A networking book also belongs to the tech category.

Valid patterns are:

- **Modus ponens:** from P → Q and P, infer Q.
- **Modus tollens:** from P → Q and ¬Q, infer ¬P.

In code reviews, distinguishing **necessary** from **sufficient** conditions helps avoid checking an indirect signal and concluding permissions or states that the signal does not guarantee.

## 5. Booleans in Programs and Truthiness Rules

### 5.1. Boolean Values vs. Values Treated as True

In Python, `True` and `False` are the two values of type `bool`. Yet `if`, `while`, `and`, `or` also evaluate the **truthiness** of many other data types: a value is treated as true or false when used in a conditional context.

~~~python
assert bool(1) is True
assert bool(0) is False
assert bool("text") is True
assert bool("") is False
assert bool("False") is True   # A non-empty string is still truthy.
assert bool([]) is False
assert bool([0]) is True
assert bool(None) is False
~~~

**The string `"False"` is not the Boolean value `False`.** The list `[0]` is also truthy because it is non-empty, even though its element is 0. Implicit conversion can be convenient when checking "whether data is present", yet should not be used when business logic must distinguish **0**, **empty**, **not entered**, **invalid**, and **not permitted**.

Example:

~~~python
def show_discount(discount_percent: int | None) -> str:
    if discount_percent is None:
        return "No discount information yet"
    if discount_percent == 0:
        return "No discount"
    return f"Discount {discount_percent}%"
~~~

If `is None` is replaced with `if not discount_percent`, the missing-information state (`None`) gets merged with the 0% discount. **Business correctness depends on distinguishing value semantics**, not just truthiness.

### 5.2. `and` and `or` in Python Return Operands

When using `and`/`or`, Python does not necessarily return `True` or `False`:

~~~python
assert (0 or 10) == 10
assert ("A" and "B") == "B"
assert ([] and 5) == []
assert ("x" or "fallback") == "x"

result = None or "no name"
assert result == "no name"
~~~

Rules:

- `a and b`: returns **a** if a is falsy; if a is truthy, evaluates and returns **b**.
- `a or b`: returns **a** if a is truthy; if a is falsy, evaluates and returns **b**.
- `not a`: returns a **`bool`** representing the negation of a's truthiness.

For example, `user_name = supplied_name or "Guest"` works if you also want to replace empty strings, yet **is not equivalent to checking `supplied_name is None`**. When combining values in data structures, remembering that `and`/`or` can return original values rather than pure Booleans prevents type and interpretation bugs.

In Java, `&&` and `||` operate on Boolean expressions; in JavaScript, `&&` and `||` also have operand-returning semantics based on truthy/falsy rules. **You cannot copy Boolean rules from one language to another without checking its specification.**

### 5.3. Two Languages Can Evaluate Truthiness Differently

Example in JavaScript:

~~~javascript
Boolean([]) === true;       // An empty array is truthy.
Boolean("") === false;      // An empty string is falsy.
Boolean("false") === true;  // A non-empty string is truthy.
Boolean(0) === false;

0 == "0";                   // true: loose comparison with type coercion.
0 === "0";                  // false: strict comparison.
~~~

Unlike Python, an empty array `[]` in JavaScript is truthy. JavaScript's `==` has complex type-coercion rules; most business conditions require comparing both value and type explicitly, such as using `===`, and normalizing input data first. This is not saying every `==` is wrong, but rather that **coercion semantics must be understood** before treating a comparison like mathematical equality.

### 5.4. When to Convert to Boolean Explicitly?

If you need to store or return a result **strictly of type `bool`**, you can use:

~~~python
def has_items(items: list[str]) -> bool:
    return bool(items)


def has_valid_name(name: str | None) -> bool:
    return name is not None and len(name.strip()) > 0
~~~

The deciding question is *whether the condition checks existence, having a value, validity, or access permission?* A variable named `is_valid` should reflect a definite business rule, not merely the vague truthiness of whatever data was passed in.

## 6. Short-Circuiting: Which Operands Get Executed?

### 6.1. Short-Circuit Semantics

**Short-circuit evaluation** stops evaluating once an operand suffices to determine the result or return value under operator rules.

- For `a and b` in Python, if `a` is falsy then `b` **is not evaluated**.
- For `a or b`, if `a` is truthy then `b` **is not evaluated**.

~~~python
def fail() -> bool:
    raise RuntimeError("Should not be called in this case")


assert (False and fail()) is False  # fail() does not run.
assert (True or fail()) is True     # fail() does not run.
~~~

Short-circuiting not only saves work, it **guards operations that are valid only when a prior condition holds**.

~~~python
def first_is_positive(values: list[int]) -> bool:
    return len(values) > 0 and values[0] > 0


assert first_is_positive([]) is False
assert first_is_positive([3, -1]) is True
~~~

If the order is reversed to `values[0] > 0 and len(values) > 0`, an empty list causes `IndexError`. In classical logic, \(P\land Q\equiv Q\land P\); in programming, when **Q is undefined for some states**, the two evaluation orders do not behave the same.

### 6.2. Side-Effecting Conditions Make Swapping Dangerous

~~~python
events: list[str] = []

def check_a() -> bool:
    events.append("A")
    return False

def check_b() -> bool:
    events.append("B")
    return True

value = check_a() and check_b()
assert value is False
assert events == ["A"]  # check_b() was skipped.
~~~

If written `check_b() and check_a()`, the final Boolean value is still `False`, yet `events` becomes `["B", "A"]`. There could also be logging, payments, network queries, database updates, or exceptions. Thus **truth-table equivalence does not mean program-behavior equivalence**.

Optimizing or simplifying expressions via logical laws is safe only once you have confirmed:

1. Do the subexpressions return pure Boolean values?
2. Can they throw exceptions, fail to terminate, or read mutable state?
3. Do they have side effects like mutating variables, writing files, or sending requests?
4. Is evaluation order part of the program's contract?

### 6.3. Guard Checks Before Accessing Data

~~~python
def contains_admin_tag(tags: list[str] | None) -> bool:
    return tags is not None and "admin" in tags


assert contains_admin_tag(None) is False
assert contains_admin_tag(["public", "admin"]) is True
~~~

`tags is not None` is a **guard**: when tags is `None`, the right operand is skipped without error. This is a common pattern when reading data from APIs, files, databases, or models with optional fields. Still, if the data type has "not loaded yet" or "permissions not yet verified" states, deciding whether to return `False` or raise an error must follow business requirements.

## 7. Precedence, Grouping Parentheses, and Comparisons

### 7.1. Operator Precedence in Python

Among common logical operators, **`not` has higher precedence than `and`, and `and` has higher precedence than `or`**. Comparisons such as `==`, `<`, `>=` bind tighter than these logical operators. Even so, when writing long business conditions, use **meaning-clarifying parentheses** so readers can verify intent easily.

~~~python
is_admin = False
is_owner = True
is_active = False

loose = is_admin or is_owner and is_active
explicit = is_admin or (is_owner and is_active)
assert loose == explicit
~~~

When translating requirements into code, the sentence "the account must be active and be an admin or owner" can be read in two ways:

| Interpretation | Expression |
| --- | --- |
| Must be active, and also admin **or** owner | `active and (admin or owner)` |
| Admin can view even if inactive; owner must be active | `admin or (owner and active)` |

These are **two different policies**, not merely two parenthesis styles. For example, with `active=False, admin=True, owner=False`, the first expression is False while the second is True. To prevent authorization bugs, write down **the verbal policy and case table** before coding.

### 7.2. Chained Comparisons and Single Evaluation

Python supports chained comparisons:

~~~python
age = 20
assert 18 <= age < 65
~~~

The expression above has truth semantics matching `18 <= age and age < 65`, yet in a **chained comparison**, the middle operand is evaluated only once and comparisons execute according to language rules. If the middle operand is a function with side effects, rewriting it as two function calls alters behavior:

~~~python
counter = 0

def next_number() -> int:
    global counter
    counter += 1
    return counter


result = 0 < next_number() < 3
assert result is True
assert counter == 1
~~~

When evaluating conditions, extract stateful computations into intermediate variables if you want clear results and order.

### 7.3. Value Equality, Identity, and Data Types

In Python:

- `==` asks whether **two values are considered equal** according to the type's definition.
- `is` asks whether **two references point to the exact same object**.
- `is None` is the appropriate way to check for the `None` sentinel.

~~~python
a = [1, 2]
b = [1, 2]
assert a == b       # List values are equal.
assert a is not b   # Two distinct objects.

x = None
assert x is None
~~~

**Never use `is` instead of `==` for numbers or strings** merely because a few small examples seem to match; object reuse is an implementation detail, not a value-equality contract.

Conversely, `==` can be **overridden by a type** or apply coercion rules. String comparison also depends on encoding, Unicode normalization, and, in databases, `collation` rules. Thus equality in code must be understood in light of data types, not automatically equated with mathematical equality in a specification.

## 8. Floating-Point and NaN: Conditions Are Not as Simple as Real-Number Ordering

### 8.1. Approximate Representation Leads to Surprising Comparisons

Computers usually store real numbers in finite floating-point format. Some decimal values have no finite binary representation:

~~~python
assert (0.1 + 0.2) != 0.3
~~~

This is a consequence of arithmetic on **machine approximations**, not that mathematical addition \(0.1+0.2=0.3\) is wrong. When comparing measurements or arithmetic outputs, `math.isclose` can be used with tolerances chosen for the requirement:

~~~python
import math

assert math.isclose(0.1 + 0.2, 0.3, rel_tol=1e-9, abs_tol=0.0)
~~~

Tolerances should not be chosen arbitrarily; near 0, `abs_tol` can be critical. For currency or quantities needing exact precision, choose an appropriate numeric type and rounding rule instead of assuming approximate comparisons are valid.

### 8.2. NaN Breaks Many Ordering Inferences

`NaN` (Not a Number) is a special floating-point value, not an ordinary real number. Under IEEE 754 comparisons used in Python, NaN **does not equal itself**, and ordered comparisons with NaN return False:

~~~python
import math

x = float("nan")
assert math.isnan(x)
assert (x == x) is False
assert (x < 10) is False
assert (x <= 10) is False
assert (x > 10) is False
assert (x >= 10) is False
assert (x != 10) is True
~~~

Hence the following two expressions **differ** when `x` is NaN:

~~~python
limit = 10
assert not (x <= limit)  # True when x is NaN.
assert (x > limit) is False
~~~

In mathematics, for **totally ordered real numbers**, negating \(x\le a\) can turn into \(x>a\). On floating-point values containing NaN, that assumption breaks. This is an example of a transformation requiring **a domain precondition**.

When receiving numbers from sensors, data models, or math libraries, if NaN is invalid, check explicitly:

~~~python
def is_acceptable_temperature(value: float) -> bool:
    return math.isfinite(value) and (-40.0 <= value <= 85.0)
~~~

`math.isfinite` excludes both NaN and infinity. Do not use `if value:` to check whether a number is "valid": NaN has truthiness True in Python.

## 9. SQL and Three-Valued Logic: TRUE, FALSE, UNKNOWN

### 9.1. What Does `NULL` Represent?

In SQL, `NULL` usually denotes **a missing or undetermined value**, not the number 0, an empty string, or Boolean `FALSE`. For standard comparisons like `=`, `<`, or `<>`, if `NULL` is involved the result can be **UNKNOWN**, the third truth value in SQL logic.

Suppose table `books` has column `rating`, with some books unrated:

~~~sql
SELECT title, rating
FROM books
WHERE rating >= 4;
~~~

A row with `rating = NULL` evaluates `rating >= 4` to **UNKNOWN**. The `WHERE` clause keeps only rows whose condition evaluates to **TRUE**; both FALSE and UNKNOWN rows are excluded.

Similarly, `WHERE rating < 4` also **does not return NULL rows**. To retrieve unrated books, write explicitly:

~~~sql
SELECT title, rating
FROM books
WHERE rating < 4 OR rating IS NULL;
~~~

Avoid writing `rating = NULL` or `rating <> NULL`: in standard SQL, those comparisons are not how NULL is checked. Use **`IS NULL`** or **`IS NOT NULL`**.

### 9.2. Three-Valued Truth Tables

Let `U` stand for UNKNOWN. The tables below illustrate **NOT**, **AND**, and **OR** in standard SQL three-valued logic.

| P | NOT P |
| --- | --- |
| T | F |
| F | T |
| U | U |

| P | Q | P AND Q | P OR Q |
| --- | --- | --- | --- |
| T | T | T | T |
| T | F | F | T |
| T | U | U | T |
| F | T | F | T |
| F | F | F | F |
| F | U | F | U |
| U | T | U | T |
| U | F | F | U |
| U | U | U | U |

Some rules still hold in SQL three-valued logic, such as **De Morgan's laws** for truth operators AND/OR/NOT over T, F, U. However, some identities guaranteed only in two-valued logic **no longer hold**:

\[
P\lor\neg P \neq \text{always TRUE}
\]

because if P is UNKNOWN then both `P` and `NOT P` are UNKNOWN, so `P OR NOT P` is also UNKNOWN. Likewise, `P AND NOT P` can be UNKNOWN rather than always FALSE.

**Important note:** rules involving comparisons such as `NOT (rating <= 4)` and `rating > 4` must consider how SQL handles NULL. With NULL, both conditions evaluate to UNKNOWN, yet when embedded in other constructs or intending to filter NULLs, one cannot rely on reasoning "every row is either <= 4 or > 4". Specify missing-data cases explicitly.

### 9.3. Why Can `NOT IN` Be Surprising?

A SQL query like:

~~~sql
SELECT id
FROM books
WHERE id NOT IN (SELECT book_id FROM loans);
~~~

can yield unexpected results if the subquery returns a **NULL** value. `NOT IN` is equivalent to the negation of a chain of set-membership comparisons; NULL can turn the result into UNKNOWN even when no value matches the tested id. To find books with no loans, one can use a **`NOT EXISTS`** form with a proper correlated condition:

~~~sql
SELECT b.id
FROM books AS b
WHERE NOT EXISTS (
    SELECT 1
    FROM loans AS l
    WHERE l.book_id = b.id
);
~~~

Exact semantics still depend on table design and foreign-key constraints; this example illustrates **accounting for NULL and SQL semantics**, not claiming one query form always performs faster.

### 9.4. Python's `None` and SQL's `NULL` Are Not the Same Operation

In Python, `None` is a singleton object; `x is None` returns a Boolean. Comparing `None < 4` in Python 3 raises `TypeError`, whereas `NULL < 4` in SQL is UNKNOWN. `if None:` is treated as falsy, yet SQL **does not automatically treat NULL as FALSE in all logical expressions**.

When passing data between a Python API and a database, check the rules clearly:

- Does JSON `null` map to `None`?
- Should the column allow SQL `NULL` or require `NOT NULL`?
- Does a missing value mean unknown, not applicable, unentered, or rejected?
- Should the query **exclude** or **include** records with missing data?

This is the difference between **meaningful values in the problem domain** and **how a computing environment evaluates conditions**.

## 10. Quantifiers, Sets, and `all`/`any`

### 10.1. "For All" and "There Exists" Differ

Two common quantifiers:

- \(\forall x\in S:\ P(x)\) — **every** element x in set S satisfies P.
- \(\exists x\in S:\ P(x)\) — **there exists at least one** element x in S satisfying P.

For example, with a list of exam scores:

~~~python
scores = [7, 8, 9]
all_pass = all(score >= 5 for score in scores)
any_perfect = any(score == 10 for score in scores)

assert all_pass is True
assert any_perfect is False
~~~

`all` corresponds to "for all", and `any` corresponds to "there exists" **over the sequence of elements actually iterated**, under Python's truthiness rules. Note that the sequence might come from a generator with side effects or errors, and both functions **stop early** once the result is determined.

### 10.2. Vacuous Truth

~~~python
assert all([]) is True
assert any([]) is False
~~~

In classical set logic, \(\forall x\in\varnothing, P(x)\) is true because **no counterexample exists**; \(\exists x\in\varnothing, P(x)\) is false because no element witnesses existence.

This is very useful in mathematics and generic APIs, yet may **not match business intent**. For example, "All answers are correct" when a student has not answered any question might need to return **incomplete**, rather than a full score.

~~~python
def passed_all_questions(answers: list[bool]) -> bool:
    return bool(answers) and all(answers)


assert passed_all_questions([]) is False
assert passed_all_questions([True, True]) is True
~~~

Here `bool(answers)` is an **additional business condition**: there must be at least one answer. `all([]) == True` itself is not a language bug.

### 10.3. Negation of Quantifiers

In classical logic:

\[
\neg(\forall x\in S,\ P(x))
\equiv
\exists x\in S,\ \neg P(x),
\]

\[
\neg(\exists x\in S,\ P(x))
\equiv
\forall x\in S,\ \neg P(x).
\]

For pure Boolean-returning predicates and finite sequences:

~~~python
numbers = [2, 4, 5]

not_all_even = not all(x % 2 == 0 for x in numbers)
exists_odd = any(x % 2 != 0 for x in numbers)
assert not_all_even == exists_odd

none_negative = not any(x < 0 for x in numbers)
all_nonnegative = all(x >= 0 for x in numbers)
assert none_negative == all_nonnegative
~~~

The condition "every value is non-negative" must be distinguished from "no negative value exists" when the domain includes NaN: `not (x < 0)` can be True for NaN, while `x >= 0` is False. Converting a negated comparison to its dual comparison is valid only when **the domain satisfies ordering assumptions**.

### 10.4. Finite Sequences, Infinite Sequences, and Termination

Logic can state \(\forall x\in\mathbb{N}, P(x)\), yet a program cannot generally **iterate over every natural number** to decide that quantifier. On finite sets, `all` can finish; on an infinite generator without a counterexample, `all` will not terminate.

To verify a property over an infinite set, we generally need a **proof**, or a conditional decision procedure within an appropriate theory, rather than brute-force enumeration. This is a fundamental difference between **logical expressiveness** and **a computation with finite resources**.

## 11. Conditions and Operations Valid Only on a Defined Domain

### 11.1. Avoiding Division by Zero with Preconditions

In mathematics, \(1/x\) is undefined at \(x=0\) over real numbers. In Python, dividing by zero raises `ZeroDivisionError`.

~~~python
def is_reciprocal_small(x: float) -> bool:
    return x != 0.0 and abs(1.0 / x) < 10.0


assert is_reciprocal_small(0.0) is False
~~~

Thanks to short-circuiting, division occurs only when `x != 0.0`. However, this function is not yet a complete finite-real checker: for NaN or infinity, outputs must be specified further if the problem disallows those values.

### 11.2. Preconditions, Postconditions, and Invariants

A **function contract** can be expressed as:

- **Precondition:** condition required before calling the function.
- **Postcondition:** guarantee satisfied after the function completes normally.
- **Invariant:** condition maintained at defined points, such as after each loop iteration.

Example maximum-finding function:

~~~python
def maximum(values: list[int]) -> int:
    if not values:
        raise ValueError("List must be non-empty")

    best = values[0]
    for value in values[1:]:
        if value > best:
            best = value
    return best
~~~

**Precondition after passing the guard:** the list is non-empty. **Loop invariant:** after processing k elements, `best` equals the largest value among those k elements. **Postcondition:** the result is an element of the input and is no smaller than any other element. Writing `if value > best` without clarifying the data domain could produce unexpected results if the list contains incomparable values or NaN.

### 11.3. Pure Expressions and Substitutability

A **pure** expression causes no observable side effects and, given identical inputs/fixed dependencies, always returns the same result. Such expressions can easily be replaced with equivalent expressions or extracted into intermediate variables.

Conversely, `fetch_balance()` reading a database, `datetime.now()` reading a clock, `random.random()` generating randomness, and `withdraw_money()` mutating state all involve **time, randomness, I/O, or side effects**. Two calls cannot be assumed equal simply because the function name is the same.

Example:

~~~python
# Two reads may observe two different states:
# if fetch_stock() > 0 and fetch_stock() <= 5: ...

# If reasoning over a single state snapshot is needed:
# stock = fetch_stock()
# if 0 < stock <= 5: ...
~~~

Storing into a variable ensures **the same read value** is used within one evaluation, yet does not guarantee data **remains unchanged** when subsequent updates happen. Concurrency issues require additional mechanisms at the storage layer.

## 12. From Logical Conditions to Correctness in Concurrent Systems

### 12.1. Time-of-Check to Time-of-Use (TOCTOU) Bugs

Consider a ticket-selling system. The business rule is: **sell a ticket only when remaining seats are greater than 0**. A seemingly reasonable snippet:

~~~python
# Pseudocode: intentionally unsafe example in a concurrent environment.
remaining = database.get_remaining(seat_type)
if remaining > 0:
    database.set_remaining(seat_type, remaining - 1)
    database.create_booking(customer_id, seat_type)
~~~

If two requests run concurrently and both read `remaining = 1`, both can decide "allowed to sell"; both can write `remaining = 0` and create two bookings for a single seat. **At the moment of each check, `remaining > 0` was true**, yet checking and updating did not execute as an uninterruptible operation.

This is a **time-of-check to time-of-use (TOCTOU)** bug. It cannot be fixed simply by adding another Boolean condition or re-reading multiple times without coordination guarantees.

### 12.2. Moving Invariants into Atomic Operations or Transactions

In a relational database, one can design a conditional update:

~~~sql
UPDATE seat_inventory
SET remaining = remaining - 1
WHERE seat_type = :seat_type
  AND remaining > 0;
~~~

The application must check **the number of rows actually updated**, handle the sold-out case, and place booking creation in **the same appropriate transaction** so creating the booking and decrementing stock do not split apart on failure. The `:seat_type` syntax illustrates a query parameter; exact parameter binding syntax depends on the driver.

Data constraints like `CHECK (remaining >= 0)` should be added when supported by the DBMS and suitable for the model. Concurrency safety also depends on the DBMS, isolation level, locking, and access patterns; a single SQL statement cannot be assumed to solve every form of contention.

**Lesson:** logical operations tell us **what condition must hold at one state**; system correctness also requires preserving that state consistently across different operations, times, and processes.

### 12.3. Business Conditions and Security Conditions

A requirement "only the owner or administrator may view the document" needs clear answers to:

- Has the user been **authenticated**?
- Is the account **active**?
- Does the admin role apply in this **scope/tenant**?
- Is ownership derived from **trusted data** or from user-submitted parameters?
- Do we distinguish **not found**, **unauthorized**, and **unknown state**?

If you use a mathematically right condition on forgeable inputs, the policy remains unprotected. For instance, `request.user_id == document.owner_id` is not proof of ownership if `request.user_id` is a user-supplied string rather than an authenticated identity.

In authorization, default to **denying when required data is missing**, and allow only when policy conditions are verified. This differs from pure logical inference: policy must specify behavior when information is incomplete, times out, or the auth service errors.

## 13. Full Example: Turning a Policy into Testable Expressions

### 13.1. Writing the Policy in Words

Suppose an internal document system has the rule:

> A user may read a document **if and only if** the user is authenticated at a trusted layer, the account is **active**, the document exists, and the user **is an administrator within the right scope** or **is the document owner**.

In the small example below, assume `User` has been created by a trusted auth layer; the `is_admin` attribute has already been verified as valid for the document under inspection. Do not use arbitrary client-sent fields to self-assert admin rights.

Notation:

- \(A\): account active.
- \(M\): has appropriate admin permission.
- \(O\): is document owner.
- \(E\): user and document exist, passed authentication/trusted scope.

Then the authorization rule is:

\[
\operatorname{allow}\;\leftrightarrow\;E\land A\land(M\lor O).
\]

This is a policy where **even admins must be active**. It differs from \(E\land(M\lor(A\land O))\), which could grant access to an inactive admin.

### 13.2. Implementation with Preconditions and Clear Parentheses

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    id: int
    active: bool
    is_admin: bool


@dataclass(frozen=True)
class Document:
    owner_id: int


def can_read(user: User | None, doc: Document | None) -> bool:
    if user is None or doc is None:
        return False

    is_owner = user.id == doc.owner_id
    return user.active and (user.is_admin or is_owner)


assert can_read(User(1, True, False), Document(1)) is True
assert can_read(User(1, False, True), Document(2)) is False
assert can_read(User(1, True, False), Document(2)) is False
assert can_read(None, Document(1)) is False
~~~

The function returns a `bool` because all logical components are `bool`, has an explicit `None` guard, and uses grouping parentheses reflecting policy. `User`/`Document` classes illustrate a normalized trusted model; in a real product, access may also depend on tenant, document type, revocation status, expiration, organizational roles, and other constraints.

### 13.3. Building a Decision Table

When E is true, the three variables A, M, O have \(2^3=8\) combinations:

| Active A | Admin M | Owner O | `A and (M or O)` | Allow view? |
| --- | --- | --- | --- | --- |
| F | F | F | F | No |
| F | F | T | F | No |
| F | T | F | F | No |
| F | T | T | F | No |
| T | F | F | F | No |
| T | F | T | T | Yes |
| T | T | F | T | Yes |
| T | T | T | T | Yes |

All combinations can be checked systematically:

~~~python
from itertools import product

for active, is_admin, is_owner in product((False, True), repeat=3):
    owner_id = 7 if is_owner else 8
    user = User(id=7, active=active, is_admin=is_admin)
    doc = Document(owner_id=owner_id)

    expected = active and (is_admin or is_owner)
    assert can_read(user, doc) == expected
~~~

This test snippet is useful for checking consistency between **the logical description** and **the code function**. However, because `expected` reuses the same policy expression, it **cannot by itself prove that the policy was interpreted properly from business requirements**. Decision tables, stakeholder discussions, and independent test cases remain essential.

### 13.4. Finding Bugs with Distinguishing Cases

Suppose someone mistakenly writes:

~~~python
def incorrect_rule(active: bool, admin: bool, owner: bool) -> bool:
    return admin or (owner and active)
~~~

Simply testing `active=False, admin=True, owner=False` finds a counterexample: the buggy rule returns True while the policy requires False. Testing all 8 combinations catches parenthesis bugs fast and cheaply, yet in systems with many conditions, combinations grow **exponentially as \(2^n\)**. In those cases, choose boundary testing, pairwise/combinatorial testing, property testing, or condition-analysis methods commensurate with risk.

## 14. Testing, Proving, and How to Verify Conditional Expressions

### 14.1. Different Levels of Verification

| Verification Method | Question Answered | Limitations |
| --- | --- | --- |
| Truth table | What does each pure Boolean combination yield? | Does not reflect missing data, I/O, or side effects unless modeled |
| Unit testing | Does the function behave properly on selected inputs? | Does not cover infinitely many inputs |
| Property-based testing | Does a property hold across many generated inputs? | Depends on generator and oracle; does not replace proof |
| Integration testing | Does the condition work when interacting with DB/API? | Depends on environment and execution scenario |
| Concurrency testing | Are there races, broken transactions, or schedule-dependent behavior? | Hard to explore all interleavings via testing alone |
| Logical proof | Does the property hold in every state of the model? | Depends on assumptions and accuracy of the model |
| Specification review | Is the expression truly the desired policy? | Requires confirmation from domain stakeholders |

For pure logic with n Boolean variables, a truth table needs at most **\(2^n\)** rows. For simple conditions, checking all combinations is often feasible; for real systems with numeric data, state, timing, and network failures, supplement with modeling and targeted testing.

### 14.2. Boundary Cases That Must Be Tested

For the condition `minimum <= x <= maximum`, test:

- `x` less than `minimum`.
- `x == minimum`.
- `x` in the middle.
- `x == maximum`.
- `x` greater than `maximum`.
- Empty values or wrong types if the interface accepts untrusted input.
- `NaN`, infinity, or type-overflow values if the technical domain can contain them.

Example "off-by-one" bug: age requirement from 18 **through** 60 differs from 18 **to under** 60; choose `<= 60` or `< 60` per specification. In time-interval problems, half-open intervals **[start, end)** also help concatenate adjacent intervals without overlapping endpoints, provided open/closed endpoint conventions are applied consistently.

### 14.3. Avoiding Overly Long Conditions or Nested Negations

These two expressions have the same meaning for pure Boolean inputs:

~~~python
def should_send_notice(active: bool, subscribed: bool, blocked: bool) -> bool:
    return active and subscribed and not blocked


def should_send_notice_alt(
    active: bool, subscribed: bool, blocked: bool
) -> bool:
    return not (not active or not subscribed or blocked)
~~~

For long real-world expressions, name meaningful predicates:

~~~python
can_contact = active and not blocked
wants_notice = subscribed
should_send = can_contact and wants_notice
~~~

Variable names should express **real policies**; avoid generic names like `valid` or `ok` when actually asking "authenticated", "authorized", or "approved".

### 14.4. When Verifying, Assume Input Data Can Be Wrong

A correctly written logical expression given invalid input can still be wrong in business terms. For HTTP inputs:

- Use parsers and schemas to validate types first, avoiding comparing numbers with strings.
- Verify identity from validated sessions/tokens rather than trusting client-supplied role parameters.
- For databases, use **parameterized queries** rather than concatenating raw input into SQL.
- When authentication fails or critical information is missing, handle via an explicit policy, usually **denying access**.
- Do not check conditions only on the client; the server must validate required permissions and state at business-logic execution time.

**Correct logic is necessary for right decisions, yet insufficient if data representation, trust sources, or timing are wrong.**

## 15. Misconceptions That Make Conditional Expressions Bug-Prone

| Misconception | Reality to Remember | How to Self-Check |
| --- | --- | --- |
| "`if P:` is identical to \(P\to Q\)." | `if` controls action execution; implication is a truth-valued proposition. | State postconditions and behavior when the action fails. |
| "`and`/`or` always return bool." | In Python and JavaScript, operators can return an operand itself. | Check return type and truthiness. |
| "Swapping two `and` conditions changes nothing." | Short-circuiting, errors, side effects, or state can change behavior. | Test empty inputs and functions with side effects. |
| "The string `'False'` means False." | Non-empty strings are truthy in Python. | Parse/validate input data types. |
| "`None` and 0 are both falsy, so they are equivalent." | They carry different business meanings. | Test missing data, zero, and empty strings separately. |
| "In every language, an empty array is falsy." | Python `[]` is falsy, JavaScript `[]` is truthy. | Check specific language and type rules. |
| "`==` in code is always mathematical equality." | Coercion, custom types, NaN, Unicode/collation exist. | Inspect domain and comparison definition. |
| "`not (x <= a)` is always `x > a`." | Fails for NaN in standard floating-point math. | Test NaN; specify finite numeric domain. |
| "Every value in SQL is TRUE/FALSE." | Comparisons involving NULL can be UNKNOWN. | Use SQL truth tables, `IS NULL`. |
| "`NOT IN` always works on lists containing NULL." | NULL in the value set can turn the result UNKNOWN. | Consider `NOT EXISTS` with proper semantics. |
| "`all([]) == True` is a bug." | Matches universal quantifier semantics on empty sets. | If business requires at least one item, add a condition. |
| "Reading state then `if` prevents races." | State can change before updating. | Use conditional updates, transactions, and constraints. |
| "Truth tables suffice to prove an authorization system secure." | Still need to check forged data, state, concurrency, and auth. | Add integration tests and trust-boundary analysis. |

## 16. Practice Exercises and Suggested Answers

### Exercise 1. Build a Truth Table for a Policy

**Prompt:** Given three Boolean variables `logged_in`, `active`, `has_permission`, tabulate all combinations and determine the output of:

\[
\text{allow} = \text{logged\_in}\land\text{active}\land\text{has\_permission}.
\]

Then write an expression using negation to check **denial**:

\[
\text{deny}\equiv
\neg\text{logged\_in}\lor
\neg\text{active}\lor
\neg\text{has\_permission}.
\]

**Hint:** there are \(2^3=8\) combinations. `allow` is true only when all three variables are True; for every other combination, `deny` is true. De Morgan's law guarantees `deny == not allow` in two-valued logic. In a system with an "unknown" authentication state, explicitly define handling before converting to Boolean.

### Exercise 2. Find Bugs from Short-Circuiting and Evaluation Order

Given the code:

~~~python
def second_is_odd(items: list[int]) -> bool:
    return items[1] % 2 == 1 and len(items) >= 2
~~~

**Task:** identify inputs that make the function raise an error and rewrite it safely.

**Suggested answer:**

~~~python
def second_is_odd(items: list[int]) -> bool:
    return len(items) >= 2 and items[1] % 2 == 1


assert second_is_odd([]) is False
assert second_is_odd([1]) is False
assert second_is_odd([1, 3]) is True
~~~

The condition `len(items) >= 2` must be evaluated first. This is not merely "swapping two `and` operands": it establishes the precondition for safely accessing `items[1]`.

### Exercise 3. Find a Counterexample to Rewriting an Expression

Consider the claim: "For every float value `x`, `not (x <= 100.0)` is equivalent to `x > 100.0`."

**Hint:** choose `x = float("nan")`. Then `x <= 100.0` is False, `not (x <= 100.0)` is True, yet `x > 100.0` is False. Only when the domain of x contains finite real numbers compared under standard order is the transformation justified.

### Exercise 4. Distinguish Empty, Missing, and Zero Values

An API receives `quantity`, which may be `None` or a non-negative integer. Write a function returning a string:

- `None` → "Quantity not provided".
- `0` → "No items ordered".
- Positive integer → "Ordered N items".
- Negative integer or other type → data error.

**Suggested answer:**

~~~python
def describe_quantity(quantity: int | None) -> str:
    if quantity is None:
        return "Quantity not provided"
    if type(quantity) is not int or quantity < 0:
        raise ValueError("Quantity must be a non-negative integer")
    if quantity == 0:
        return "No items ordered"
    return f"Ordered {quantity} items"
~~~

Here `type(quantity) is int` is used to **reject bool** as a quantity, because in Python `bool` subclasses `int` and `isinstance(True, int)` returns True. Whether a type is accepted belongs to the **business schema**, rather than defaulting from type inheritance.

### Exercise 5. Predict SQL Results with NULL

Table `scores` has `score` values: 8, 4, and NULL. Predict the row count of three queries:

~~~sql
SELECT * FROM scores WHERE score >= 5;
SELECT * FROM scores WHERE score < 5;
SELECT * FROM scores WHERE score IS NULL;
~~~

**Hint:** each query returns **one row** if those three rows are all the data. Row 8 satisfies `>=5`; row 4 satisfies `<5`; the NULL row satisfies only `IS NULL`. The NULL row is not returned by either comparison because both `NULL >= 5` and `NULL < 5` evaluate to UNKNOWN.

### Exercise 6. Quantifiers and Empty Sets

Given a list `submission_results` of Boolean values. Write two policies:

1. **Every existing result passed**, allowing an empty list.
2. **At least one result exists and all passed**.

**Hint:** policy (1) uses `all(submission_results)`; policy (2) uses `bool(submission_results) and all(submission_results)`. Test `[]`, `[True]`, `[False]`, `[True, False]` and explain why the empty list differs.

### Exercise 7. Condition Constraints in Concurrent Systems

A system has only one last ticket left. Two booking requests run in parallel and both call `get_remaining()`. Describe the sequence that causes **two booking records**, even though each check saw `remaining > 0`.

**Hint:** both read 1, both pass `if`, both update/insert bookings. Propose a transaction with conditional inventory decrement, checking affected row count, creating the booking in the same transaction, and adding appropriate data constraints. Note that adding a second `if` at the application layer does not create atomicity.

### Exercise 8. Write a Testable Authorization Policy

A system requires: the user must be **authenticated**, **active**, and either the **document owner** or have an **admin role scoped to the document**. Tasks:

1. Write the logical expression with grouping parentheses.
2. Build a decision table for active, owner, admin once authentication is guaranteed.
3. Find one case proving `admin or (owner and active)` is **not equivalent** to `active and (admin or owner)`.
4. State what happens if admin status is taken from an `is_admin` field sent by the browser.

**Hint:** admin True, active False, owner False separates the two groupings. Permissions from the browser are untrusted data; obtain them from a trusted auth/authorization source and validate server-side.

## 17. Self-Check of Fundamental Knowledge

**Question 1.** In what case is the implication \(P\to Q\) false?  
**Answer:** P is true and Q is false. When P is false, material implication is true by truth-table definition.

**Question 2.** Why is `if x:` not identical to `if x is True:` in Python?  
**Answer:** `if x:` uses the truthiness of many types; `x is True` holds only when x is the exact Boolean object `True`.

**Question 3.** Does `False and dangerous_call()` invoke the trailing function?  
**Answer:** No, because `and` short-circuits. For conditionals in other languages, check the corresponding operator semantics.

**Question 4.** Do De Morgan's laws still hold when `P` is UNKNOWN in SQL logic?  
**Answer:** For SQL's standard three-valued truth operators AND/OR/NOT, De Morgan's laws still hold; however, the law of excluded middle `P OR NOT P` is not always TRUE when P is UNKNOWN.

**Question 5.** Why does `all([])` return True?  
**Answer:** There is no counterexample element, matching the universal quantifier over an empty set. If business rules require data to exist, add a non-empty check.

**Question 6.** When comparing two visually identical strings with different Unicode representations, is `==` necessarily True?  
**Answer:** No. Normalization and comparison rules are needed when comparing by textual meaning.

**Question 7.** Are `not (x <= 5)` and `x > 5` equal when x is NaN?  
**Answer:** No, under standard Python floating-point comparisons.

**Question 8.** Why does `WHERE score != 5` not select rows with `score = NULL`?  
**Answer:** `NULL != 5` evaluates to UNKNOWN, and `WHERE` retains only TRUE.

**Question 9.** Why can a valid `remaining > 0` check still lead to overselling tickets?  
**Answer:** Two operations read stale state concurrently; check and update lack atomicity. Concurrency/transaction mechanisms and proper constraints are needed.

**Question 10.** When is swapping `P and Q` to `Q and P` behaviorally safe in Python?  
**Answer:** When expressions are guaranteed to return pure Booleans, always be defined/terminate, and have no side effects or observable order dependencies. Having the same truth table alone is insufficient.

## 18. Conclusion: Logic Gives Correctness Criteria, the Programming Language Determines Evaluation

**Propositional logic** provides a clear way to express truth, implication, necessary/sufficient conditions, quantifiers, and transformations. When bringing logic into programs, we must supplement it with **language semantics**: data types, truthiness, evaluation order, short-circuiting, exceptions, side effects, and comparison rules.

For real-world data, logic must also be tied to the **value domain**: floating-point numbers have NaN, optional fields have `None`, SQL has `NULL/UNKNOWN`, strings have Unicode rules, and input data may be untrusted. For multi-process systems, a condition's result reflects only a single instant; preserving business invariants also requires transactions, synchronization, and error handling.

Whenever writing an important condition, answer in order: **(1)** what policy it asserts, **(2)** how variables are defined and sourced, **(3)** in what order and under what rules the expression evaluates, **(4)** whether missing/invalid/boundary/concurrent cases exist, and **(5)** how to verify the result. This approach connects **logic and reasoning** with **computational thinking, algorithms, data structures, complexity, operating systems, networks, and databases** — the essential foundations for programs that both run and meet requirements accurately.
