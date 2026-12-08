# Syntax, Semantics, and the Difference Between Valid Code and Correct Code

A program can be accepted by an interpreter, run to completion without throwing an error, and still **produce the wrong result**. For example, the problem states "a student passes the course with a score of 60 or higher", but the programmer writes `score > 60`. This code is completely valid in Python syntax; yet a score of 60 is marked as failing, violating the business rule.

To understand why, we need to distinguish a programming language's **syntax** and **semantics**, and then compare both against the **problem specification**. Syntax answers: "Is the source code written according to the rules of the language?" Semantics answers: "When executed, what meaning and behavior do those constructs have?" Specification answers: "What behavior does the user actually need?"

This lesson belongs to the **Programming Languages** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. These distinctions form the foundation for studying computational thinking, logic, algorithms, data structures, and complexity, while helping you accurately read what a program actually does when interacting with the operating system, network, databases, and users.

## Learning Objectives

After studying this lesson, you will be able to:

1. Explain the differences between **symbols/tokens, syntax, type rules, execution semantics, and requirements specifications**.
2. Recognize code with syntax errors, syntactically valid code that fails at runtime, and code that finishes running but returns incorrect results.
3. Analyze the meaning of expressions, statements, variables, assignments, conditionals, loops, and function calls using a simple state model.
4. Distinguish **data types**, **values**, **object identity**, **value equality**, and **side effects**.
5. Translate verbal requirements into **preconditions, postconditions, invariants**, and boundary cases.
6. Detect logic bugs using counterexamples, unit testing, property-based testing, and comparison against the specification.
7. Explain why syntax checking, type checkers, trial runs, and testing **do not completely replace** correctness proofs.
8. State the differences between "correct code" and "production-ready code" regarding performance, security, reliability, and environment compatibility.

## 1. Four Layers to Separate When Saying "This Code Is Correct"

From a source file to a working feature, we can think in terms of multiple layers:

~~~mermaid
flowchart TD
    A["Source code: characters"] --> B["Lexical and syntactic analysis"]
    B --> C{"Syntactically valid?"}
    C -- "No" --> X["Syntax error"]
    C -- "Yes" --> D["Check names, types, language constraints"]
    D --> E["Execute in a specific environment"]
    E --> F{"Finished running for this case?"}
    F -- "No" --> G["Exception, runtime error, hang, out of resources"]
    F -- "Yes" --> H["Compare output and effects with specification"]
    H --> I{"Meets requirements?"}
    I -- "No" --> J["Logic error / contract violation"]
    I -- "Yes" --> K["Check additional non-functional requirements"]
~~~

This diagram is a **conceptual model**, not a mandatory order for every tool. One language may check types at compile time, while another checks many errors at runtime; some checks occur across multiple stages.

| Layer | Question | Error Example |
| --- | --- | --- |
| **Syntax** | Does the source code follow the language grammar? | Missing `:` after `if` in Python |
| **Language semantics/types** | How are names, types, and operations interpreted? | Referencing an undefined variable |
| **Execution behavior** | What does the program do with data, state, and environment? | Division by zero, non-terminating loop |
| **Business specification** | Does the result solve the actual problem? | Using `>` instead of `>=` |
| **Non-functional requirements** | Is it fast enough, secure, memory-efficient, and reliable? | O(n²) on millions of records, data leak |

**Core message:** valid syntax is a **necessary condition** for code to be processed as a program in the chosen language, but it is **not sufficient** to conclude that the program meets requirements.

## 2. From Characters to Tokens and Syntactic Structure

Source code is a sequence of characters. A language's parser pipeline typically goes through these concepts:

1. **Characters and encoding**: the file is read/decoded into text.
2. **Tokens**: variable names, numbers, keywords, operators, delimiters, strings.
3. **Grammatical structure**: does the combination of tokens form a valid expression or statement?
4. **Syntax tree**: the structure that the compiler or interpreter uses for further processing.

Example:

~~~python
total = price * quantity + shipping
~~~

We can identify the tokens `total`, `=`, `price`, `*`, `quantity`, `+`, `shipping`. However, an arbitrary sequence of tokens does not necessarily form a valid statement.

### 2.1. Grammar Defines Shape, Not the Problem Goal

A simple illustrative rule, **not the full Python grammar**:

~~~text
assignment := NAME "=" expression
expression := term (("+" | "-") term)*
term       := factor (("*" | "/") factor)*
factor     := NUMBER | NAME | "(" expression ")"
~~~

This rule helps explain why multiplication has higher structural precedence than addition in familiar expressions:

~~~python
result_a = 2 + 3 * 4   # 14
result_b = (2 + 3) * 4 # 20
~~~

Both expressions are syntactically valid, but **different syntax trees** lead to **different computational meanings**.

### 2.2. Syntax Often Includes Newlines or Indentation

Python uses indentation to identify code blocks:

~~~python
if score >= 60:
    print("Passed")
else:
    print("Not passed")
~~~

Incorrect example:

~~~python
# Python syntax error: missing ':' after condition.
if score >= 60
    print("Passed")
~~~

The parser can report `SyntaxError` before any program logic is executed. If indentation is inconsistent, `IndentationError` can also occur.

**Note:** every language has its own grammar. Curly braces and semicolons are valid in the context of some other languages, but that style cannot simply be copied verbatim into Python.

## 3. Valid Syntax, Language Semantics, and Specification Are Three Different Things

Consider the Python examples:

~~~python
# A. Syntax error: cannot be parsed into a valid Python statement.
# if x > 0 print(x)

# B. Syntactically valid, but fails at runtime when reaching here.
x = 0
# print(10 / x)           # ZeroDivisionError

# C. Syntactically valid, can run successfully, but violates requirements.
def passed_wrong(score: int) -> bool:
    return score > 60      # Problem statement: 60 or higher.

# D. Satisfies the threshold rule for already-validated score inputs.
def passed_threshold(score: int) -> bool:
    return score >= 60
~~~

Example C is often **more dangerous than a syntax error**: the program produces no warning, and most test cases such as 70, 80, and 90 still return the expected result. Only at the **boundary 60** does the discrepancy appear.

### 3.1. Identification Matrix

| Code snippet/case | Syntactically valid? | Executes successfully in that case? | Meets requirements? |
| --- | :---: | :---: | :---: |
| Missing `:` after `if` | No | Does not run as expected | Cannot be evaluated as a valid program |
| `10 / 0` | Yes | No, raises `ZeroDivisionError` | No if the contract requires returning a normal value |
| `score > 60` with `score=60` | Yes | Yes | **No** per the rule "from 60" |
| `score >= 60` with valid score | Yes | Yes | Yes for the simple threshold rule |
| `score >= 60` with `score="60"` | Yes | No, string–int comparison fails in Python 3 | Does not yet satisfy an arbitrary-input contract |

Saying "meets requirements" must include the **input domain and postconditions**. Function D does not validate types or score ranges; it is only correct for the stated requirement when inputs are guaranteed valid.

## 4. What Does Semantics Mean?

**Programming language semantics** describes how an expression or statement is interpreted and executed within a model.

For example, in Python:

- `x = 5`: assigns/binds the name `x` to an object value.
- `x + 1`: computes addition according to the rules of the data types.
- `if condition: ...`: chooses a branch based on the truthiness value of the condition.
- `while condition: ...`: loops while the condition remains true and re-evaluates it on each iteration.
- `return value`: terminates the current function call with a return value.
- `raise Error(...)`: raises an exception and transfers control according to the exception-handling mechanism.

### 4.1. Semantics Is Not Just "What Gets Printed"

A program can:

- Return a value.
- Mutate a list passed into it.
- Write to a file.
- Send a network request.
- Modify rows in a database.
- Raise an exception.
- Never terminate.

All of these are **observable behaviors** and can matter to the specification.

~~~python
def append_item(items: list[int], value: int) -> None:
    items.append(value)


data = [1, 2]
result = append_item(data, 3)

assert data == [1, 2, 3]  # The list was mutated.
assert result is None     # Did not return a new list.
~~~

If the requirement is "return a new list without modifying the input", this code **violates requirements** even though it runs successfully. When evaluating correctness, we must consider both **return values and side effects**.

### 4.2. Three Common Ways to Describe Semantics

| Approach | Idea | Appropriate Question |
| --- | --- | --- |
| **Operational semantics** | A program transforms state step by step | "After this statement, how do variables and memory change?" |
| **Denotational semantics** | Assigns a mathematical object/mapping to a program | "Which function does this program compute?" |
| **Axiomatic semantics** | Uses preconditions, postconditions, and logical reasoning | "If input satisfies P, is Q guaranteed after execution?" |

For beginners, we can start with **state tracing**, then move on to **function contracts** and **invariants** for general reasoning.

## 5. State Tracing: What Transformation Does the Source Code Describe?

Consider:

~~~python
x = 2
y = x + 3
x = y * 2
print(x, y)
~~~

One way to trace it:

| Step | Statement just executed | `x` | `y` | Notes |
| ---: | --- | ---: | ---: | --- |
| 0 | Not yet run | — | — | No bindings yet in the illustrative scope |
| 1 | `x = 2` | 2 | — | Bind x to 2 |
| 2 | `y = x + 3` | 2 | 5 | Evaluate x before assigning y |
| 3 | `x = y * 2` | 10 | 5 | Rebind name x |
| 4 | `print(x, y)` | 10 | 5 | Prints `10 5` |

A common mistake when reading code is **treating assignment like an immutable mathematical equation**. In algebra, `x = x + 1` has no real-number solution. In programming, `x += 1` typically means **read the current value of x, add 1, and update x** according to the language's rules.

### 5.1. Values and Variables Are Not the Same Concept

In Python, names typically **refer to objects**, rather than being simple physical boxes holding numbers. For immutable objects such as `int`, the assignment `x = x + 1` binds the name x to a new integer object or corresponding value. For mutable objects such as `list`, an operation on the object can affect multiple names referring to the same object.

The exact semantics of an operation also depend on the data type and how the language defines that operator.

## 6. Evaluation Order and Parentheses Can Change Meaning

~~~python
a = 10 - 3 - 2       # 5: subtraction is left-associative.
b = 10 - (3 - 2)     # 9
c = 2 + 3 * 4        # 14
d = (2 + 3) * 4      # 20
~~~

All of these are syntactically valid. **Operator precedence rules**, **associativity**, and **evaluation order** determine the result.

### 6.1. Floor Division and True Division

~~~python
assert 7 / 2 == 3.5
assert 7 // 2 == 3
assert -7 // 2 == -4  # Python rounds down toward negative infinity.
~~~

If the requirement is "divide into groups of at most 2 people", using `n // 2` for odd n will **be short one group**. This problem requires \(\lceil n/2 \rceil\) groups, which can be computed for non-negative integers n as:

~~~python
def groups_needed(n: int, group_size: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if type(group_size) is not int or group_size <= 0:
        raise ValueError("group_size must be a positive integer")
    return (n + group_size - 1) // group_size


assert groups_needed(7, 2) == 4
assert groups_needed(8, 2) == 4
assert groups_needed(0, 2) == 0
~~~

The syntax of `//` does not tell you whether it matches the user's **rounding goal**.

### 6.2. Short-Circuit Logic

~~~python
def valid_ratio(numerator: float, denominator: float) -> bool:
    return denominator != 0 and numerator / denominator > 0.5


assert valid_ratio(3, 4) is True
assert valid_ratio(1, 0) is False
~~~

In Python, `and` evaluates the left-hand side first; if the left-hand side is falsy, the right-hand side is not evaluated. Because of this, when the denominator is 0, the division does not happen.

**Note:** `and` and `or` in Python return **one of their operands**, not necessarily a `bool`. In the function above, both operands are Boolean comparison results, so the result is a Boolean.

## 7. Data Types Affect the Semantics of the Same Operator

~~~python
assert 2 + 3 == 5
assert "2" + "3" == "23"
assert [2] + [3] == [2, 3]
~~~

The `+` operator behaves differently depending on operand types. Nor does every pair of types have a valid addition operation:

~~~python
# Python 3: syntactically valid, but raises TypeError at runtime.
# result = "2" + 3
~~~

### 7.1. Static and Dynamic Type Checking

**Static type checking** examines type constraints before running the program, according to the rules of the language and tooling. **Dynamic type checking** determines the validity of an operation against actual values at runtime.

Python uses dynamic typing; **type hints** are useful for documentation, IDEs, and tools like mypy/Pyright, but **are normally not enforced by Python itself at function call boundaries**.

~~~python
def double(value: int) -> int:
    return value * 2


assert double(3) == 6
assert double("ha") == "haha"  # Python can still run this.
~~~

Calling with a string **violates the function's type intent**, yet Python does not necessarily block it at runtime; multiplying a string by an integer still has valid semantics.

A static type checker can warn about that call if it knows the argument type. **Static types eliminate a class of errors**, but they do not prove business correctness.

### 7.2. Well-Typed Code Can Still Violate Requirements

~~~python
def calculate_discount(price: int) -> int:
    return price + 10  # Wrong if the spec is a discount of 10 units.
~~~

Both input and output types are `int`; nothing in the type hints forces the operator to be `-` instead of `+`.

### 7.3. Booleans Are a Caveat in Python

~~~python
assert isinstance(True, int) is True
assert (type(True) is int) is False
~~~

In Python, `bool` is a subclass of `int`. If the contract requires **a score to be a true integer, rejecting true/false**, an appropriate check is needed:

~~~python
def validate_score(score: object) -> int:
    if type(score) is not int:
        raise TypeError("score must be an integer, not a bool")
    if not 0 <= score <= 100:
        raise ValueError("score must be in [0, 100]")
    return score
~~~

A good type model helps check data structure, but still needs **value domains** and **business rules**.

## 8. Value Equality, Object Identity, and Mutable Data

Python distinguishes:

- `a == b`: whether two values are considered equal according to the type's definition.
- `a is b`: whether two names point to the **exact same object**.

~~~python
a = [1, 2]
b = [1, 2]
c = a

assert a == b
assert a is not b
assert a is c

c.append(3)
assert a == [1, 2, 3]
assert b == [1, 2]
~~~

Two lists having equal contents does not mean they are the same object. If a function accidentally modifies a list referenced in multiple places, the program can cause **unintended side effects**.

### 8.1. Mutable Default Argument Trap

~~~python
# Wrong when you want each call to get its own list:
def add_wrong(item, bucket=[]):
    bucket.append(item)
    return bucket
~~~

The default list is created **when the function is defined**, not recreated on each call. Therefore, calls that omit `bucket` can share the same list.

A clear alternative:

~~~python
def add_item(item, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(item)
    return bucket


assert add_item(1) == [1]
assert add_item(2) == [2]
~~~

Both versions are **syntactically valid**. Only the second satisfies the specification "each call uses a new list by default".

## 9. "Runs Without Errors" Does Not Mean the Return Value Is Correct

Consider two functions:

~~~python
def average_wrong(numbers: list[int]) -> float:
    return sum(numbers) / (len(numbers) + 1)


def average_correct(numbers: list[int]) -> float:
    if not numbers:
        raise ValueError("Cannot compute average of an empty list")
    return sum(numbers) / len(numbers)
~~~

`average_wrong([4, 6])` returns \(10/3\), a valid number with no exception raised, yet **the required arithmetic mean is 5**.

`average_correct` checks the empty case before dividing. If the specification requires returning `None` for an empty list instead of raising an error, the contract and implementation must be adjusted accordingly. **There is no universal error-return rule for every business domain.**

### 9.1. Output Can Be Wrong Even When Every Step Is Valid

~~~python
def total_price_wrong(unit_price: int, quantity: int) -> int:
    return unit_price + quantity
~~~

The `+` operator is used completely validly on two integers, but if the requirement is "total price = unit price × quantity", the correct formula must use multiplication.

The error here **does not belong to language syntax**; it belongs to the **mapping from the problem description to the algorithm**.

## 10. Write a Clear Enough Specification Before Coding

To check true/false correctness, we first have to know **what counts as correct**. A good specification usually answers:

1. **What is the input data?** Types, units, value domains, required/optional fields.
2. **What is the output data?** Types, meaning, and representation of the result.
3. **Which input–output relationship must hold?** Formulas, boundary conditions, ordering.
4. **How are errors handled?** Exceptions, error values, HTTP status codes, logs.
5. **Can state be modified?** Mutating inputs, writing to DB, emitting events.
6. **Are there resource limits?** Time, RAM, payload size.
7. **Are there security or access-control requirements?**

### 10.1. Preconditions and Postconditions

Example requirement for checking a passing score:

**Preconditions (P):**

- `score` is an integer (not a Boolean).
- `0 <= score <= 100`.
- Passing threshold is fixed at 60 for this example.

**Postconditions (Q):**

- Result is a `bool`.
- Result is `True` **if and only if** `score >= 60`.
- The function does not modify any external state.

### 10.2. Do Not Infer the Specification from Buggy Code

If code uses `score > 60`, you cannot treat the code as the "source of truth" and declare "60 does not pass". You need an authoritative specification/acceptance criterion or business decision to determine **whether the threshold 60 is inclusive or not**.

When a verbal problem statement is ambiguous—such as "a score above 60 passes" versus "60 and above passes"—its meaning must be clarified before choosing the operator. Those two sentences can lead to **two different specifications**.

## 11. Running Example: A Pass-Checking Function with a Contract

In this lesson, we choose an illustrative rule:

- A score is an **integer from 0 to 100**, rejecting `bool`.
- Passing holds if and only if `score >= 60`.
- The function only checks the score; it does **not** decide whether the student is eligible to sit the exam, submitted on time, or satisfied other academic regulations.
- Invalid scores must raise an error, **not** be silently converted to 0.

### 11.1. Implementation Matching the Specification

~~~python
def passed_course(score: int) -> bool:
    if type(score) is not int:
        raise TypeError("score must be an integer, not bool")
    if not 0 <= score <= 100:
        raise ValueError("score must be in [0, 100]")
    return score >= 60


assert passed_course(0) is False
assert passed_course(59) is False
assert passed_course(60) is True
assert passed_course(61) is True
assert passed_course(100) is True
~~~

### 11.2. Three Kinds of "Correct" for the Function Above

| Level | What is guaranteed? | What is **not** yet guaranteed? |
| --- | --- | --- |
| Syntactically valid | The Python parser can read the definition | Says nothing about the passing formula |
| Type/domain contract | The function rejects invalid types or out-of-range scores | Does not check other academic rules |
| Correct threshold rule | For valid scores, returns `True` iff score ≥ 60 | Does not prove correctness of the entire system |

A simple function that implements the threshold rule accurately can still be **used in the wrong context** if the system ignores other business conditions, such as a student not completing a prerequisite course.

### 11.3. Is Error Handling Part of the Output?

Yes. If the contract states "scores outside [0, 100] must be rejected", raising `ValueError` can be an appropriate behavior. If a public API requires returning an error JSON with code `INVALID_SCORE`, a boundary layer can **translate the exception into the contract response**.

You should avoid `except Exception: return False` for all errors: that can mask programming bugs or system failures as a "failed" grade, corrupting business data.

## 12. Counterexamples and Boundary-Case Testing

To prove an implementation **wrong**, you typically only need **one valid input** whose result violates the specification. That input is called a *counterexample*.

For the buggy function `score > 60`, a counterexample is `score=60`.

~~~python
def passed_wrong(score: int) -> bool:
    return score > 60


assert passed_wrong(70) is True    # Still matches the requirement.
assert passed_wrong(60) is False   # Violates the requirement.
~~~

### 12.1. Equivalence Partition Testing

We partition the input domain into groups with similar expected behavior:

| Input partition | Examples | Expected |
| --- | --- | --- |
| Valid score below threshold | 0, 30, 59 | `False` |
| Exact threshold | 60 | `True` |
| Above threshold | 61, 85, 100 | `True` |
| Negative score | -1 | `ValueError` |
| Above 100 | 101 | `ValueError` |
| Non-integer type | `"60"`, `60.0`, `True`, `None` | `TypeError` |

### 12.2. Boundary-Value Analysis

With the condition `score >= 60`, the three values **59, 60, 61** are especially valuable: they distinguish `>` from `>=` and catch certain *off-by-one* errors.

Similarly, for the 0..100 bounds, we should test -1, 0, 1 and 99, 100, 101. Boundary points generally have a higher probability of exposing bugs than testing only 50 or 80.

### 12.3. Contract Error Testing

~~~python
def expect_error(exc_type, value):
    try:
        passed_course(value)
    except exc_type:
        return
    raise AssertionError(
        f"Missing exception {exc_type.__name__} for {value!r}"
    )


expect_error(ValueError, -1)
expect_error(ValueError, 101)
expect_error(TypeError, "60")
expect_error(TypeError, 60.0)
expect_error(TypeError, True)
expect_error(TypeError, None)
~~~

The `assert` snippets in this lesson are **illustrative code for learners to practice on**, not a claim that a test suite was executed in a project.

## 13. Testing Many Cases Is Not Equivalent to a General Proof

Suppose a function has infinitely many inputs (such as lists of integers of arbitrary length). Even if you test one million lists, an **untested** list may still exist that makes the program return the wrong answer.

We must distinguish:

- **Example-based tests**: illustrate behavior on specific inputs.
- **Property-based tests**: generate many inputs and verify a general rule.
- **Differential testing**: compare against an independent reference implementation.
- **Proof**: argue that the condition holds for **every input in the defined domain**, under the model's assumptions.

### 13.1. Property-Based Testing

For example, with lists of integers, if `sum_list` is designed to compute the sum:

\[
\operatorname{sum\_list}(a \mathbin{+\!\!+} b)
=\operatorname{sum\_list}(a)+\operatorname{sum\_list}(b),
\]

where \(\mathbin{+\!\!+}\) denotes **list concatenation**, not element-wise addition. This is the **linearity property over list concatenation** in integer arithmetic.

~~~python
def sum_list(values: list[int]) -> int:
    total = 0
    for value in values:
        total += value
    return total


assert sum_list([]) == 0
assert sum_list([1, 2] + [3, 4]) == (
    sum_list([1, 2]) + sum_list([3, 4])
)
~~~

A data generator can automatically test many pairs of lists. Still, passing all tested cases **does not prove** the function is correct for every possible list.

### 13.2. Oracle: Where Does the Expected Truth Come From?

To detect errors, tests must have an **independent expected result**. If a test computes the expected value by calling the very function under test, the test cannot detect a wrong formula.

An oracle can come from:

- Hand-calculated examples from the specification.
- A simple reference algorithm that has been independently verified.
- Mathematical invariants or properties.
- Approved business contracts.

In many hard problems, **determining a valid oracle** is itself an important design task.

## 14. Reasoning with Preconditions, Postconditions, and Invariants

A common notation is the **Hoare triple**:

\[
\{P\}\ C\ \{Q\}.
\]

- \(P\): precondition.
- \(C\): statement or program.
- \(Q\): postcondition guaranteed **if C terminates normally** from a state satisfying P (the partial-correctness interpretation).

If we also prove that **the program terminates** on every input in domain P, we can achieve **total correctness** with respect to that contract.

### 14.1. Loop Invariant Example for Summation

~~~python
def sum_prefix(values: list[int]) -> int:
    total = 0
    index = 0
    while index < len(values):
        total += values[index]
        index += 1
    return total
~~~

Invariant after each condition check:

\[
0\le index\le n
\quad\text{and}\quad
total=\sum_{j=0}^{index-1}values[j],
\]

with \(n=\operatorname{len}(values)\) and the sum of an empty sequence equal to 0.

**Initialization:** `index=0`, `total=0`; the sum of the first 0 elements is 0.

**Maintenance:** if `index<n`, the loop adds the element at `index` and increments the index by 1. Thus the stored sum still equals the sum of the first elements up to the new index.

**Termination:** the condition `index<n` is false. Combining with the invariant `index<=n` implies `index=n`; therefore `total` equals the sum of all elements.

**Halting:** each iteration increments `index` by exactly 1, bounded above by n. With n finite and unchanged during the loop, the number of iterations does not exceed n.

This proof assumes elements can be added in the intended mathematical sense without raising exceptions or overflowing; if floating-point numbers are used, summation is also subject to rounding error.

## 15. Control Semantics: Branches, Loops, and Ordering

An algorithm specifies not only *what* to do, but also **when** each step executes.

### 15.1. Independent `if` Statements and `elif` Are Not Equivalent

~~~python
def classify_v1(score: int) -> str:
    result = "Not passed"
    if score >= 60:
        result = "Passed"
    if score >= 90:
        result = "Excellent"
    return result


def classify_v2(score: int) -> str:
    if score >= 90:
        return "Excellent"
    elif score >= 60:
        return "Passed"
    return "Not passed"
~~~

Both functions can return the same results on standard cases, but condition order and assignment policy matter greatly. If you move the `if score >= 60` branch first in an `if/elif` chain and return immediately, a student scoring 95 gets classified as **"Passed"** instead of "Excellent".

### 15.2. Loop with the Wrong Stopping Condition

~~~python
def find_first(values: list[int], target: int) -> int | None:
    for index, value in enumerate(values):
        if value == target:
            return index
    return None
~~~

Specification: return the **first position** or `None` if not found. A version that saves the index every time it sees `target` without stopping would return the **last position**. It is still syntactically valid, runs, and returns a valid index, yet violates the word **"first"**.

### 15.3. An Algorithm May Not Terminate

~~~python
# Syntactically valid, but has no termination condition:
# while True:
#     pass
~~~

This snippet does not violate Python grammar. If the specification requires "returning a result in finite time", an infinite loop **fails to satisfy it**, even though it does not necessarily raise an exception.

## 16. Side Effects, State, and Observation Order

Consider two versions:

~~~python
def sorted_copy(values: list[int]) -> list[int]:
    return sorted(values)


def sort_in_place(values: list[int]) -> None:
    values.sort()
~~~

Given `data=[3,1,2]`:

- `sorted_copy(data)` creates and returns a new sorted list; `data` keeps its original order.
- `sort_in_place(data)` mutates **the list itself** and returns `None`.

If the requirement is "return a sorted copy without changing the original data", only the first function satisfies it.

### 16.1. Order of Side Effects Can Change the Outcome

~~~python
events = []
events.append("validate")
events.append("save")
events.append("notify")
~~~

This event list can represent an intended order. If `notify` is sent **before `save` succeeds**, the notification recipient might observe data that does not yet exist. Therefore, in multi-component systems, **side-effect semantics** encompass timing, transactions, failures, and replayability.

### 16.2. Do Not Mask Failures with Plausible-Looking Results

~~~python
# Wrong if a DB error means we cannot verify the record was saved:
# try:
#     repository.save(record)
# except Exception:
#     return {"status": "saved"}
~~~

The code runs cleanly and returns well-typed JSON, yet **lies about system state**. Correctness is not just arithmetic; it is also the **commitment of outputs to real effects**.

## 17. The Same Behavior Can Differ Across Languages

Syntax and semantics are defined by a **specific language**, not by general programming intuition.

| Topic | Python | JavaScript | What to check |
| --- | --- | --- | --- |
| Adding string and number | `"2" + 3` raises `TypeError` | `"2" + 3` produces `"23"` | Type conversion rules |
| Dividing two integers | `5 / 2` → `2.5` | `5 / 2` → `2.5` with Number | Result type |
| Integer division | `5 // 2` → `2` | No `//` integer division operator | Equivalent operation |
| Empty list/array in condition | `bool([])` is `False` | `Boolean([])` is `true` | Truthiness rules |
| Equality comparison | `==` by type; `is` checks identity | `===` is stricter than `==` in many cases | Types and coercion |
| Integer type | `int` arbitrary precision up to memory | `Number` is floating-point; separate `BigInt` | Overflow, precision |

JavaScript example:

~~~javascript
console.log("2" + 3);          // "23"
console.log(5 / 2);            // 2.5
console.log(Boolean([]));      // true
console.log(0 === false);      // false
console.log(0 == false);       // true (coercion)
~~~

When porting an algorithm from one language to another, changing only **syntax** is not enough. You must check **type rules, evaluation order, truthy/falsy values, numeric limits, and side effects**.

### 17.1. Distinguish Language, Version, and Environment

Some behaviors are guaranteed by the language, while others depend on version/runtime/libraries. For instance, Python 3 has rules that differ from Python 2; browser JavaScript environments differ from Node.js regarding system APIs.

Thus, when stating "this code runs", you must know the **language and version**, libraries, and target environment.

## 18. Compilation vs. Interpretation Does Not Decide Whether Code Is Correct

A compiler can:

- Parse syntax.
- Check types and many static rules.
- Generate machine code or intermediate code.
- Optimize the program under the language's assumptions and semantic rules.

An interpreter can read and execute a program in various ways, sometimes with an intermediate compilation stage. Python typically compiles source code into bytecode before running on the Python virtual machine; JavaScript engines often have multiple interpretation/JIT tiers.

**Avoid the oversimplification "compiled languages are correct, interpreted languages do no checks."** Both mechanisms are ways of executing programs, not guarantees that business formulas are accurate.

### 18.1. Successfully Compiled Code Can Still Be Wrong

~~~c
/* C example that is syntactically valid with valid integer expressions.
   If the requirement is "60 or higher", > still violates the spec. */
int passed(int score) {
    return score > 60;
}
~~~

The compiler has no way to deduce the requirement "60 must pass" if that condition **is not expressed** in a form the tool can check.

### 18.2. Runtime Errors and Undefined Behavior

Some languages, such as C/C++, have the concept of **undefined behavior** for certain operations outside valid language rules (such as out-of-bounds memory access). A program can have valid syntax and compile cleanly yet have **no guaranteed behavior** when executing that operation.

In another language, the same operation might be stopped by an exception or bounds check. You cannot infer from a single "non-crashing" run that the invalid behavior is safe.

## 19. Across Input/Output Boundaries, Semantics Also Depends on Representation

An API might receive:

~~~json
{
  "score": 60,
  "lesson_id": "intro-cs"
}
~~~

Before computing, distinguish:

- **Bytes** on the wire (e.g., UTF-8).
- **Decoded JSON text**.
- **Parsed data values**: objects, numbers, strings.
- **Schema rules**: `score` must be an integer in [0, 100], `lesson_id` matches a pattern.
- **Business rules**: is the learner eligible to receive that score?

### 19.1. Successful JSON Parsing Does Not Guarantee Valid Types

~~~python
import json

payload = json.loads('{"score": "60"}')
assert type(payload["score"]) is str
~~~

Python can process the string `"60"`, but the specification "`score` must be an integer in JSON" has been violated. Silently coercing the string to a number can hide client bugs if the contract forbids it.

### 19.2. Easily Confused Cases

| Input | Issue | Decision needed |
| --- | --- | --- |
| `"score": 60` | JSON number, Python usually parses as int | Check range 0..100 |
| `"score": "60"` | String instead of number | Reject or convert per contract? |
| `"score": true` | Boolean, related to int in Python | Reject if true int required |
| `"score": null` | Missing value represented as null | Is it allowed? |
| Missing `score` | Field absent | Required or has a default? |
| `"score": 60.0` | JSON number, Python parser may produce float | Are floats allowed for integer scores? |

These cases show that **values looking identical on screen** do not necessarily share the **same type and semantics**.

## 20. Right Value Result, Wrong System Outcome

In real-world applications, output can depend on **state** and **consistency**. Consider a service transferring reward points between two accounts:

1. Check whether the sender has enough points.
2. Deduct points from account A.
3. Add points to account B.
4. Confirm the transaction.

If step 2 succeeds and step 3 fails yet the system still confirms "transfer successful", the program **violates requirements**, even though the addition and subtraction arithmetic were correct.

### 20.1. Transactions and Invariants

An invariant might be:

\[
\text{A's points}+\text{B's points}
=\text{total before transfer}
\]

if there are no fees, bonus rewards, or other adjustments. An appropriate **transaction** mechanism or compensating workflow is needed to preserve the invariant across completion or failure handling.

### 20.2. Syntactically Valid SQL Can Still Update the Wrong Data

~~~sql
-- Example syntax valid in DBMSs supporting this form,
-- but the statement can modify every user instead of one.
UPDATE users
SET active = FALSE;
~~~

If the requirement is to disable only **one account**, omitting `WHERE` is a severe specification error. The SQL statement can parse, execute, and commit cleanly while producing the wrong outcome.

### 20.3. Concurrency Semantics

Two workers both read `balance=10`, each computes `balance+1`, and writes 11. Without concurrency protection, the final result can be 11 instead of 12. Each individual thread has valid syntax and arithmetic, yet the system fails the contract "each request increments exactly once".

You must analyze **atomicity, isolation, locks/transactions**, or appropriate atomic operations, not just check the expression `x+1`.

## 21. Functionally Correct, Yet Failing Non-Functional Requirements

A program can return the right answer for every valid input and still be unsuitable for production if it:

- Is too slow on large datasets.
- Uses more RAM than allowed.
- Misses real-time latency targets.
- Has security vulnerabilities.
- Cannot tolerate network errors or lost DB connections.
- Leaks internal or secret data to unauthorized users.

### 21.1. Same Result, Different Complexity

~~~python
def has_duplicate_slow(values: list[int]) -> bool:
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if values[i] == values[j]:
                return True
    return False


def has_duplicate_fast(values: list[int]) -> bool:
    seen = set()
    for value in values:
        if value in seen:
            return True
        seen.add(value)
    return False
~~~

For lists of hashable integers:

- Both functions answer "is there at least one duplicate element?"
- The nested-loop function has worst-case \(\Theta(n^2)\) comparisons and O(1) auxiliary space.
- The set-based function has expected O(n) time under a suitable hash model and O(n) worst-case auxiliary space for distinct keys.

**Logic correctness** alone does not decide which algorithm fits. If RAM is severely constrained and n is small, the nested loops can make sense; if n is large and RAM is sufficient, a set is usually preferable.

### 21.2. Security Is Part of Requirements

Code that builds SQL strings by directly concatenating user input can work on ordinary inputs while remaining vulnerable to **SQL injection**. You must use **parameterized queries** supported by the driver, alongside authorization and input validation:

~~~python
# Placeholder "?" syntax is an example from sqlite3.
cursor.execute(
    "SELECT score FROM results WHERE learner_id = ?",
    (learner_id,),
)
~~~

Validation does not replace parameterization or authorization. A query that is **syntactically valid and returns data** still violates security requirements if a user can read someone else's scores.

## 22. A Repeatable Code Evaluation Process

~~~mermaid
flowchart TD
    A["Read requirements and acceptance examples"] --> B["Write preconditions / postconditions"]
    B --> C["Identify boundary cases and counterexamples"]
    C --> D["Choose algorithm and data structures"]
    D --> E["Write valid code and type-check"]
    E --> F["Reason about invariants / correctness"]
    F --> G["Run unit, property, and error tests"]
    G --> H["Run integration tests and check side effects"]
    H --> I["Measure time, memory, and security"]
    I --> J{"Meets specification?"}
    J -- "Yes" --> K["Document assumptions, deliver, and monitor"]
    J -- "No" --> C
~~~

**Step 1 — State requirements with examples and rules.** Determine whether "pass" means `>= 60` or `> 60`; define invalid inputs and how error cases must be handled.

**Step 2 — Separate inputs and outputs.** Specify data types, units, bounds, state, exceptions, and allowed side effects.

**Step 3 — Check syntax and types.** Use parsers, linters, and type checkers when available; do not treat "tools are green" as proof of business correctness.

**Step 4 — Reason about the algorithm.** Use state tables, loop invariants, or case analysis; when total proof is not feasible, document the confidence boundary.

**Step 5 — Test against the specification.** Include boundary values, wrong types, empty inputs, adversarial inputs, and both outputs and state changes.

**Step 6 — Validate against the real environment.** Check OS, DB, network, library versions, performance, security, and failure behavior.

**Step 7 — Record what has and has not been proved.** Avoid claiming "guaranteed bug-free" after trying only a few cases; distinguish evidence from assumptions.

## 23. Common Mistakes

| Mistake | Why is it wrong? | How to fix |
| --- | --- | --- |
| "If it runs, it's right" | Only shows one execution path did not error | Check against specification and boundary cases |
| "No SyntaxError means types are right" | Type errors may appear only at runtime | Check types and input data |
| "With type hints, Python blocks all bad types" | Type hints are not runtime validators by default | Use a type checker or validate at boundaries |
| "Testing a few examples is a proof" | Does not cover all inputs | Look for counterexamples, reason with invariants/properties |
| "`>` and `>=` are basically the same" | They differ at the boundary point | Confirm exact requirement and test boundaries |
| "`==` is always the same as `is`" | One compares value, the other compares identity | Choose the operator matching the intended meaning |
| "Use `if value` to check required fields" | 0/False can be valid values | Check presence and type explicitly |
| "Only the return value matters" | Side effects can corrupt state | Specify and test state changes |
| "Running forever without errors is fine" | Fails termination requirements | Prove a progress measure and stopping condition |
| "Same operator syntax means same semantics across languages" | Coercion, division, truthiness differ | Check the language and version specification |
| "Proving O(n) proves output correctness" | Complexity and correctness are separate questions | Verify both input–output mapping and cost |
| "Return 201 even before DB save succeeds" | Misreports system state | Tie success to transactional postconditions |
| "Parsing JSON means the data is safe" | Parsing checks neither authorization, schema, nor size | Validate, authorize, and bound resources |
| "SQL executed cleanly so it must be right" | Might update an entire table by mistake | Constrain scope and test side effects |

## 24. Practice Exercises

### Exercise 1 — Classify Errors

Given the situations:

1. Missing `:` in a Python `if` statement.
2. `10/0` raises an exception.
3. A summation function uses subtraction, yet runs normally.
4. A function returns the right number but overwrites the input file.
5. An algorithm produces the right result but exceeds the RAM limit.

Classify each error by **syntax, runtime, specification logic, side effect, and non-functional requirement**. One situation may involve multiple layers.

### Exercise 2 — Disproving by Counterexample

Problem statement: "A score of 60 or higher passes." The code uses `score > 60`. Identify an input where the code fails and explain why testing 80 a hundred times does not prove it correct.

### Exercise 3 — Syntax and Expression Trees

Compute the results of `2 + 3 * 4` and `(2 + 3) * 4`. Draw simple expression trees and explain why both snippets are syntactically valid yet differ in semantics.

### Exercise 4 — Type Conversion Across Languages

Compare `"2" + 3` in Python 3 and JavaScript. Why is porting code between languages by only changing braces and semicolons insufficient?

### Exercise 5 — Values and References

Given:

~~~python
a = [1, 2]
b = a
c = [1, 2]
b.append(3)
~~~

Predict `a`, `b`, `c`; then evaluate `a == b`, `a is b`, `a == c`, `a is c`.

### Exercise 6 — Arithmetic Mean Contract

Write preconditions and postconditions for a function computing the average of numbers. How should an empty list be handled? May it return 0 on its own if the specification does not say so? Provide at least three test cases.

### Exercise 7 — Loop Invariant

For `sum_prefix`, explain why the invariant "`total` equals the sum of elements before `index`" holds at initialization, is maintained, and suffices to conclude correctness when the loop terminates.

### Exercise 8 — `if/elif` Branches

Write a classification function:

- `score >= 90`: Excellent.
- `60 <= score < 90`: Passed.
- `score < 60`: Not passed.

For valid scores in [0, 100], test 59, 60, 89, 90, and 100. What happens if `score >= 60` is checked first and returned immediately?

### Exercise 9 — Types and Booleans

Why can `double("ha")` run in Python even though the type hint specifies `int`? Why can `True` pass `isinstance(value, int)`? Fix a function so it accepts only true integers.

### Exercise 10 — Exceptional Cases

Fix `average_wrong` to use the right formula and handle empty lists according to a documented contract. Write tests for `[]`, `[5]`, `[4,6]`.

### Exercise 11 — Property-Based Verification

Find a mathematical property of the list-sum function and write test code for multiple pairs of lists. Explain why property testing increases confidence yet does not prove correctness for all inputs.

### Exercise 12 — Runtime and Environment Errors

A program reads a config file and sends an API request. It is syntactically valid, but the file does not exist; on another machine the file exists, yet the API times out. Which layer do these errors belong to? Which environmental assumptions should be documented?

### Exercise 13 — Syntactically Valid SQL, Wrong Requirement

An `UPDATE users SET active = FALSE` statement runs cleanly. The problem asks to disable only account `U42`. Identify the scope error, propose a query with a condition, and explain how to check the affected row count.

### Exercise 14 — Right Output, Wrong Resource Usage

Two functions check for duplicates: one uses nested loops, one uses a set. Compare their worst-case or expected time, auxiliary space, and conditions for choosing the right one.

### Exercise 15 — Concurrent Systems

Two workers both read a counter of 10, increment it, and write 11. Why does each `x+1` expression being correct still lead to an incorrect overall result? Name one mechanism to prevent lost updates.

### Exercise 16 — Write the Specification Before Coding

Design a shipping-fee function with the hypothetical rule: base fee 15,000 VND; if weight is **greater than** 2 kg, add 5,000 VND per excess kg, rounding the excess up to whole kg; negative weight is invalid. Write preconditions, postconditions, rounding policy, and tests at 0, 2, 2.1, and 3 kg **before writing code**.

### Exercise 17 — True/False Questions with Explanations

1. "Code accepted by the parser is guaranteed to have no runtime errors."
2. "Code that finishes running without errors is guaranteed to meet requirements."
3. "A type checker can catch every formula error."
4. "One valid counterexample suffices to refute a claim for all inputs."
5. "Proving an algorithm returns the right value means it meets all security and performance requirements."

*Reference answers:* (1) False; (2) False; (3) False; (4) True; (5) False.

## 25. Checklist for Evaluating "Is This Code Correct?"

1. **What are the language and version?** Is the code accepted by the parser/compiler?
2. **Are types and names valid?** Are there type, name, scope, or implicit conversion bugs?
3. **Do expressions have the right meaning?** Precedence, division, comparisons, truthiness, short-circuiting?
4. **Is the verbal specification clear?** "Above 60" or "60 and above", "first" or "last"?
5. **What are the preconditions and postconditions?** Valid inputs, exceptions, outputs, and units?
6. **Are there boundary counterexamples?** -1/0/1, 59/60/61, empty, wrong types, very large data?
7. **Are there side effects?** Mutating inputs, writing DB, writing files, emitting events, mutating shared objects?
8. **Do loops have invariants and termination conditions?** Does recursion have base cases?
9. **Do tests have an independent oracle?** Are error paths and properties tested, not just happy paths?
10. **Is the code right in a real system?** Concurrency, authorization, network failures, transactions, rollback?
11. **Is the cost acceptable?** Time, RAM, I/O, and resource limits?
12. **Has security been addressed?** Validation, parameterized SQL, access control, sensitive data?
13. **Are assumptions documented?** Numeric types, Unicode, runtime version, data structures?
14. **What is the level of evidence?** Parse PASS, type-check PASS, unit test PASS, partial/total proof, or benchmark?
15. **Are you conflating "no bugs observed" with "no bugs exist"?** Conclusions must match the evidence.

## Takeaways

- **Syntax** is the set of rules for constructing structurally valid source code; **language semantics** specifies what operations and effects that code carries out; **specification** defines the behavior the user actually needs.
- There are at least three distinct kinds of failures: **syntax errors**, **syntactically valid code that fails at runtime**, and **code that finishes running yet violates requirements**. A program can also fail on performance, security, or consistency.
- **Type hints or successful compilation do not prove business correctness.** Type checking is a useful layer of assurance, but it cannot deduce the intended formula on its own.
- Correctness depends on **preconditions, postconditions, side effects, boundary cases, and termination**. Use counterexamples, state tables, and invariants to reason systematically.
- **Testing** provides evidence on the tested cases; **proof** is general reasoning based on stated assumptions. Testing a few cases does not prove correctness for all inputs.
- The same snippet can mean different things across **languages, versions, or environments** due to differing types, operators, libraries, and execution models.
- A practical solution must **satisfy the specification and meet system constraints**, including resources, operational errors, and security.

**Self-check question:** If a Python function is syntactically valid, passes a type checker, and passes a hundred ordinary test cases, what additional evidence do you need to claim that it is **correct for all valid scores**, **correct at boundary 60**, and **causes no unauthorized side effects**?
