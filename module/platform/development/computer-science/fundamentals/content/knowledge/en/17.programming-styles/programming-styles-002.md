# Procedural Programming and Organizing Programs with Functions

A small program often starts with a few statements: read data, check conditions, compute, and print results. As the number of rules grows, statements can get tangled into one long block: the input function also grades scores, the scoring loop also writes files, and a global variable is modified in multiple places. The program may still run, but it becomes hard to tell **which step is responsible for which result**.

**Procedural programming** organizes problem solving into **clear execution steps** and reusable **procedures/functions**. Each function should accept data under a defined contract, perform a meaningful task, and return a result or perform declared side effects. In this way, large programs are built from smaller parts that are easier to verify and modify.

This lesson is part of the **Programming Styles** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**: building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; and connecting those ideas to how programs operate on operating systems, networks, databases, and real-world problems.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the **procedural style**, distinguishing it from **imperative programming**, **structured programming**, **object-oriented programming**, and **functional programming**.
2. Break a large requirement into **processing steps** and **functions with clear responsibilities**.
3. Distinguish **value-returning functions**, **procedures that primarily produce side effects**, and **coordinating functions**.
4. Describe how **function calls, parameters, local variables, return, and the call stack** work together at runtime.
5. Understand passing **object references** in Python and the risks of mutating mutable data.
6. Use **loops, branching, and functions** to build readable algorithms with boundary checks.
7. Set sensible boundaries between **input/output**, **data validation**, **business rules**, **computation**, and **presentation**.
8. Identify the harms of **mutable global variables**, hidden parameters, and undeclared side effects.
9. Write a complete program composed of small functions and a **main entry point**.
10. Reason about correctness, complexity, and test both individual functions and the overall workflow.

## 2. The Essence of Procedural Programming

The procedural style views a program as a **process for carrying out work**. A task is decomposed into ordered operations, and groups of operations sharing a meaningful purpose are placed into **procedures** or **functions**.

For example, a score summary program might consist of:

~~~text
1. Receive list of submissions
2. Validate format of each record
3. Normalize student IDs
4. Compute statistics
5. Build report
6. Output report
~~~

Each step can become a function called from a coordinating function. Readers can understand the overall process before diving into details of score validation or how the average is computed.

### 2.1. Common Characteristics

- **Sequence:** statements execute along control flow.
- **Selection:** `if/elif/else` branches handle conditions.
- **Iteration:** `for/while` repeats work.
- **Function/procedure calls:** encapsulate a named piece of behavior.
- **Data passing:** use parameters, return values, or controlled shared state.
- **Separation of responsibilities:** each step has a defined purpose, conditions, and output.

The procedural style is not just "writing many functions." What matters is **a process that can be understood, verified, and composed from parts with clear contracts**.

### 2.2. Short Example

~~~python
def is_passing(score, passing_threshold):
    return score >= passing_threshold


def count_passing(scores, passing_threshold):
    count = 0
    for score in scores:
        if is_passing(score, passing_threshold):
            count += 1
    return count


def main():
    scores = [82, 59, 75]
    passing_threshold = 70
    passed = count_passing(scores, passing_threshold)
    print(f"Passing students: {passed}")


if __name__ == "__main__":
    main()
~~~

One function decides **pass or not**, one function **counts**, and **main** coordinates using the data and printing the report. No classes are needed to organize this problem.

## 3. How Do Procedures, Functions, and Algorithms Differ?

In mathematics, a **function** maps each valid input to an output. In programming, the term function usually refers to a callable unit of code, **which may or may not have side effects**.

A **procedure**, in the traditional sense, primarily describes execution steps, sometimes without returning a value. Many languages have separate procedure syntax; in Python, both are typically written with **def**.

### 3.1. Value-Returning Function

~~~python
def square(value):
    return value * value


area = square(5)
print(area)  # 25
~~~

**square** returns a result. The call site can use that result inside another expression.

### 3.2. Procedure Producing Side Effects

~~~python
def print_header(title):
    print(f"=== {title} ===")


print_header("Report")
~~~

**print_header** writes to standard output. Without an explicit return, Python returns **None**. It does not return a reusable report string.

### 3.3. An Algorithm Is Not Synonymous with One Function

An **algorithm** is a computational method with steps and correctness criteria; it can be described in prose, flowcharts, or pseudocode. An algorithm can be implemented by one function or several; conversely, a function might simply call an external service without implementing any substantial algorithm.

A business process can also include steps that are **not purely computational**, such as writing to a database, sending notifications, or waiting on I/O.

### 3.4. Do Not Rely Only on the Name to Infer Side Effects

~~~python
def get_student(student_id):
    ...
~~~

A function's name does not by itself tell you whether it accesses only memory, reads a file, queries a database, or makes an HTTP call. The contract must specify that whenever it affects performance, errors, or testability.

## 4. Procedural, Imperative, and Structured: Related Concepts

**Imperative programming** describes **what steps the computer must perform**, typically using statements, state changes, and loops.

**Procedural programming** is an imperative style in which the program is organized into callable procedures/functions.

**Structured programming** emphasizes control structures such as sequence, selection, and iteration, avoiding arbitrary jumps in control flow that make code hard for readers to follow.

They are related, not three completely synonymous names.

| Concept | Focus | Example |
| --- | --- | --- |
| Imperative | Execute commands, update state | Variable assignment, `for` loop, writing data |
| Procedural | Split workflow into functions/procedures | validate → calculate → report |
| Structured | Use clear control flow | `if/else`, `for`, `while`, `return` |
| Object-oriented | Organize data and behavior around objects | `Course`, `EnrollmentService` |
| Functional | Prefer functions and value transformations; often emphasizes purity/immutability | `map/filter`, function composition |

**Python is a multi-paradigm language**: the same program can use procedural functions, objects, functional expressions, and declarative constructs. There is no need to force the entire system under a single label.

## 5. Three Foundational Control Structures

A procedural program can usually be read through three main forms.

### 5.1. Sequence

~~~python
raw_code = " cs 101 "
normalized_code = raw_code.strip().upper()
print(normalized_code)  # CS 101
~~~

The later step uses the result of the earlier step. Changing the order sometimes changes the result.

### 5.2. Branching

~~~python
def classify_score(score):
    if score >= 90:
        return "excellent"
    elif score >= 70:
        return "passed"
    else:
        return "not_passed"
~~~

Conditions are evaluated top to bottom. With **score=95**, the first branch executes and returns, so the remaining branches do not run.

### 5.3. Loops

~~~python
def sum_scores(scores):
    total = 0
    for score in scores:
        total += score
    return total
~~~

After each iteration, **total** is the sum of the values processed so far. This is a useful **loop invariant** for reasoning about correctness.

### 5.4. Why Group Using Functions?

You cannot explain a large system solely as a list of thousands of statements. Functions let readers move from asking **"what tasks does the program perform?"** to **"how is each task performed?"** without holding every detail in mind at once.

## 6. From Requirements to Processing Steps

Before writing code, describe **inputs**, **outputs**, and **rules**.

Example: "From a list of scores, generate a report of student count, passing count, and average score."

Minimal specification:

- Each record has **student_id** and **score**.
- `score` is an integer from **0 to 100**.
- After stripping leading and trailing whitespace, ID must be non-empty.
- Two records with the same normalized ID are not allowed.
- A student passes when **score ≥ 70**.
- If the list is empty, student count is 0 and **average score is undefined** (do not force it to 0).
- The program only reads and summarizes; it does not write to a database itself.

From there, divide the steps:

~~~mermaid
flowchart TD
    A["Raw data"] --> B["Validate and normalize"]
    B --> C["Valid (student_id, score) list"]
    C --> D["Compute statistics"]
    D --> E["Structured result"]
    E --> F["Format report"]
    F --> G["Print / save / send via interface"]
~~~

A common design mistake is starting to write a `for` loop before knowing whether **bad data should be skipped, auto-corrected, or rejected with an error**. These decisions are **business requirements**, not line-count details.

## 7. Top-Down Decomposition

With a **top-down** approach, we begin with the high-level workflow and then refine each step into clearly named functions.

~~~python
def main():
    rows = load_input()
    validated_rows = validate_and_normalize(rows)
    summary = calculate_summary(validated_rows)
    output = format_summary(summary)
    display_output(output)
~~~

This is an **illustrative skeleton**, not a runnable program until the functions are defined.

The skeleton helps identify:

- **load_input** interfaces with the data source.
- **validate_and_normalize** determines valid data.
- **calculate_summary** handles computation.
- **format_summary** builds the display string.
- **display_output** performs I/O.

### 7.1. How Far Should Steps Be Split?

A function is useful when it:

1. Has an **easily nameable purpose**.
2. Has **clear inputs and outputs**.
3. Can be verified for correctness relatively independently.
4. Hides some details that callers do not need to know.
5. Or is genuinely reused in multiple places.

There is no need to create a separate function for every **`x += 1`** statement. Mechanical splitting can force readers to jump across many one-line functions.

### 7.2. Bottom-Up Also Has Its Place

If well-tested libraries for validating IDs, reading CSVs, or computing statistics already exist, we can **compose bottom-up**. Both directions can work together:

- **Top-down:** determine the main flow and required responsibilities.
- **Bottom-up:** reuse or build small components satisfying each contract.

Avoid building a system from vague generic helpers before knowing the actual requirements.

## 8. Choosing Function Boundaries Around a Single Responsibility

Compare:

~~~python
def process_everything(rows):
    # Normalize ID
    # Validate score
    # Compute statistics
    # Save file
    # Send email
    ...
~~~

with:

~~~python
def normalize_id(raw_id):
    ...

def validate_score(score):
    ...

def calculate_summary(valid_rows):
    ...

def format_summary(summary):
    ...
~~~

The second approach exposes **decision units** and **transformations** that can be tested separately.

### 8.1. One Responsibility Does Not Mean One Line

**calculate_summary** may involve multiple additions, a loop, an empty-list check, and building the result. All of these can serve **one responsibility: computing statistics**.

Conversely, a 10-line function that simultaneously **charges money, changes order status, and sends an email** may be mixing responsibilities that need to change independently.

### 8.2. Naming by Behavior

| Vague name | Intent-revealing name |
| --- | --- |
| run_data | calculate_completion_summary |
| do_stuff | normalize_student_id |
| check | validate_score |
| output | format_report |
| handle | process_submission |
| x | active_enrollment_count |

Names matching **inputs, results, units, and side effects** help functions be reused properly.

## 9. Parameters Make Dependencies Explicit

Look at two functions:

~~~python
PASSING_THRESHOLD = 70

def is_passing_global(score):
    return score >= PASSING_THRESHOLD
~~~

and:

~~~python
def is_passing(score, threshold):
    return score >= threshold
~~~

The second function shows **all data needed for the decision** in its parameter list. It can be used across multiple courses with different thresholds without mutating a global configuration variable.

### 9.1. Positional and Keyword Arguments

~~~python
is_passing(82, 70)
is_passing(score=82, threshold=70)
~~~

When two arguments share the same numeric type and their roles are easy to confuse, **keyword arguments** make the call easier to verify.

### 9.2. Passing the Right Units

~~~python
def has_timed_out(elapsed_seconds, timeout_seconds):
    return elapsed_seconds >= timeout_seconds
~~~

If a caller passes milliseconds into **timeout_seconds**, the code may raise no type error yet still produce the wrong result. Names, data types, and domain checks are all parts of the **function contract**.

### 9.3. Default Parameters

~~~python
def is_passing(score, threshold=70):
    return score >= threshold
~~~

A default value is appropriate when it has **stable semantics**, not merely to spare callers from passing an argument. If each course has its own rule, the threshold should be passed from course data.

## 10. Return Is Not the Same as Print

A common misconception:

~~~python
def average_bad(scores):
    total = sum(scores)
    print(total / len(scores))
~~~

This function **prints** the average, but does not return it. The call evaluates to **None** when there is no explicit return.

~~~python
result = average_bad([60, 80])
print(result)
# The line inside the function prints 70.0; the next line prints None.
~~~

A suitable version when the value is needed elsewhere:

~~~python
def average_or_none(scores):
    if not scores:
        return None
    return sum(scores) / len(scores)


value = average_or_none([60, 80])
print(value)  # 70.0
~~~

### 10.1. Why Does the Distinction Matter?

- **return** gives data back to the caller; computation can continue.
- **print** produces a side effect on standard output.
- **raise** transfers control through the exception mechanism.
- No explicit return in Python → return value is **None**.

If a computation function prints instead of returning data, reusing it in an API, PDF report, or unit test becomes much harder.

### 10.2. Empty Output Must Be Meaningful

For an empty list, the average is **undefined**, because division by 0 is impossible. Returning **None** is a clear choice if the contract specifies it. Returning 0 is not automatically right because 0 is a **valid average score** for non-empty data.

## 11. Variable Scope and Lifetime

In Python, a function has local variables created when called. Ordinary local variables cannot be accessed directly from outside the function by that name.

~~~python
def calculate_total(scores):
    total = 0
    for score in scores:
        total += score
    return total


print(calculate_total([10, 20]))  # 30
# print(total)  # NameError: total is not in this scope.
~~~

### 11.1. Local Variables Reduce Hidden Dependencies

If multiple functions modify a global variable **total**, the result can depend on **call order**:

~~~python
total = 0

def add_score(score):
    global total
    total += score
~~~

This code works in a simple process, but:

- Calling the function a second time affects the result of the first call.
- Tests must know about and reset **total**.
- Two datasets cannot be computed independently without managing state.
- Concurrent execution requires additional synchronization constraints.

A version using parameters and return is easier to reason about:

~~~python
def add_score(current_total, score):
    return current_total + score


total_a = add_score(0, 10)
total_b = add_score(0, 40)
~~~

### 11.2. Not Every Global Variable Is Bad

**Constants** such as an error code or fixed threshold can live at module level if the rule is genuinely invariant within that scope. The major problem is **mutable state shared implicitly** across multiple parts of a program.

## 12. How Does Python Pass Objects?

A Python function call **binds parameters to the passed objects**. This calling convention is often described as *call by sharing* or *object-reference passing*.

Distinguish **rebinding a parameter name** from **mutating the mutable object itself**.

### 12.1. Rebinding a Parameter Does Not Change the Caller's Variable

~~~python
def increase_local(value):
    value = value + 1
    return value


number = 10
new_number = increase_local(number)

print(number)      # 10
print(new_number)  # 11
~~~

**value** is rebound to point to a new integer; the name **number** at the call site remains bound to 10.

### 12.2. Mutating a List Is Observable Outside

~~~python
def add_score_in_place(scores, score):
    scores.append(score)


course_scores = [70, 80]
add_score_in_place(course_scores, 90)

print(course_scores)  # [70, 80, 90]
~~~

Both **scores** inside the function and **course_scores** at the call site reference the same list; **append** mutates the shared object.

### 12.3. Copying to Avoid Mutating Original Data

~~~python
def with_added_score(scores, score):
    new_scores = scores.copy()
    new_scores.append(score)
    return new_scores


original = [70, 80]
updated = with_added_score(original, 90)

print(original)  # [70, 80]
print(updated)   # [70, 80, 90]
~~~

In return, there is an **O(n)** time and memory cost for copying n elements. Note that **list.copy()** is a **shallow copy**: if elements are deeply nested mutable objects, both lists can still contain references to the same inner elements.

### 12.4. Why Can "Pass by Reference" Be Misleading?

In some languages, *call by reference* means a function can **rebind a variable at the call site**. Python does not allow that through ordinary parameter reassignment. Phrasing it as "passing object references / call by sharing" is more accurate for the examples above.

## 13. Side Effects: Declare Them, Don't Eliminate Them at All Costs

A **side effect** is an observable change beyond the return value: writing a file, mutating a shared object, querying/writing a database, sending an HTTP request, printing to the screen, or updating global state.

### 13.1. Two Functions with Different Responsibilities

~~~python
def calculate_discounted_price(price, discount_ratio):
    return price * (1 - discount_ratio)


def save_price(repository, product_id, discounted_price):
    repository.update_price(product_id, discounted_price)
~~~

The first function computes. The second **persists state**.

Separating the two steps helps:

- Test the calculation without a database.
- Swap the storage implementation without modifying the formula.
- Clearly identify where I/O errors can occur.
- Place write steps inside an appropriate transaction.

### 13.2. Functions with Side Effects Are Still Necessary

The goal of real programs is to produce useful changes. You cannot have only pure functions if results must be saved or communicated to users.

What is needed is **controlling the location and order of side effects**; do not hide sending an email inside a function named **normalize_score**.

### 13.3. Idempotency

An **idempotent** operation produces the same state outcome whether executed once or multiple times under appropriate assumptions. For example, setting **status="active"** can be state-idempotent; **increase_count()** typically is not.

When a workflow retries due to network errors, idempotency or an **idempotency key** can be critical to prevent duplicate writes or duplicate sends. This is a system requirement that does not appear automatically just because we split code into functions.

## 14. Mutable Default Arguments: A Classic Python Pitfall

Avoid:

~~~python
def collect_scores(score, scores=[]):
    scores.append(score)
    return scores
~~~

The default value **[]** is created once at **function definition time**, not recreated on each call that omits the argument.

~~~python
print(collect_scores(70))  # [70]
print(collect_scores(80))  # [70, 80] — can be surprising.
~~~

A clearer version:

~~~python
def collect_scores(score, scores=None):
    if scores is None:
        scores = []
    scores.append(score)
    return scores
~~~

Here, every call that **omits scores** gets a fresh list. If a caller passes an existing list, the function still **mutates that list directly**. Document this side effect explicitly or write a copying version if the requirement forbids altering original data.

### 14.1. Principle

Immutable default values such as **None**, numbers, and strings generally avoid sharing mutable objects. Yet even for immutables, default values are evaluated at **function definition time**. Do not use default values depending on the current time in a way that misleads readers into thinking they are recomputed on every call.

## 15. Conditionals, Guard Clauses, and Readable Control Flow

A function with many conditions can become deeply nested:

~~~python
def can_publish(course):
    if course is not None:
        if course["is_reviewed"]:
            if len(course["lessons"]) > 0:
                if not course["is_archived"]:
                    return True
    return False
~~~

Using **guard clauses** brings rejection cases to the top of the function:

~~~python
def can_publish(course):
    if course is None:
        return False

    if not course["is_reviewed"]:
        return False

    if not course["lessons"]:
        return False

    return not course["is_archived"]
~~~

Both examples yield the same result across the expected data domain: **course** is None or a mapping with all valid fields. Refactoring must not arbitrarily alter evaluation order, error behavior, or expression side effects.

### 15.1. Return, Break, and Continue

- **return:** exits the current function.
- **break:** exits the nearest enclosing loop.
- **continue:** advances to the next loop iteration.
- **raise:** raises an exception, which may be handled elsewhere.

Example skipping invalid records:

~~~python
def positive_scores(scores):
    result = []
    for score in scores:
        if score <= 0:
            continue
        result.append(score)
    return result
~~~

This example **filters** according to a specific policy; it does not replace **validate_score** when bad data must be rejected. **Skipping** and **reporting an error** are two different business behaviors.

## 16. Loops and Invariants: Reasoning About Correctness

Summation example:

~~~python
def sum_scores(scores):
    total = 0
    for score in scores:
        total += score
    return total
~~~

We can state a **loop invariant**:

> After processing the first i elements, total equals the sum of those exact i elements.

Proof by induction:

1. **Initialization:** i=0, the sum of an empty sequence is 0; total=0.
2. **Maintenance:** assume true after i elements. Adding the (i+1)-th element to total gives the sum of i+1 elements.
3. **Termination:** when i=n, total equals the sum of all n elements.

This connects **procedural control flow** with **logic and algorithm proofs**, rather than relying solely on seeing the program pass a few examples.

### 16.1. Termination Condition

With a `while` loop:

~~~python
def count_digits_positive(n):
    if type(n) is not int or n <= 0:
        raise ValueError("n must be a positive integer")

    digits = 0
    while n > 0:
        n //= 10
        digits += 1
    return digits
~~~

Each iteration integer-divides n by 10. For positive integer n, n decreases to 0 in finitely many iterations. The number of iterations is \(\lfloor\log_{10}n\rfloor+1\). If n is an arbitrarily large integer, timing analysis must consider bit-level division cost in addition to iteration count.

### 16.2. Do Not Put a While Loop in a Function and Forget the Invariant

A well-named function can still loop forever if the control variable is not updated properly or no termination condition is guaranteed.

## 17. Preconditions, Postconditions, and Errors

A function must define its **valid input domain**. Example for academic scores:

~~~python
def validate_score(score):
    if type(score) is not int:
        raise ValueError("score must be an integer")
    if not 0 <= score <= 100:
        raise ValueError("score must be in [0, 100]")
~~~

In Python, **bool** is a subclass of `int`. Using **`type(score) is int`** in this example rejects True/False as scores, matching the **exact integer** contract.

### 17.1. Validation Is Not Computation

~~~python
def is_passing(score, threshold):
    return score >= threshold
~~~

This function **assumes** `score` and `threshold` already satisfy business rules; if called with wrong types or values, the result may be meaningless. We can either:

- Require callers to ensure preconditions.
- Or validate inside the function if it is a public API receiving untrusted data.

What matters is **defining responsibility boundaries**, not necessarily repeating validation on every line.

### 17.2. Exceptions Differ from Business Outcomes

A score of 60 is **valid data representing not passing**, not a program error. A score of -5 is **invalid data**, requiring an error-reporting mechanism per contract. A database connection error is an **infrastructure error**.

Do not collapse every situation into **None** if callers need to distinguish **not passing, invalid data, and system failure**.

## 18. Exception Handling and Resource Cleanup

In procedural programs, exceptions can cause control flow to unwind across multiple function calls. One must determine where enough context exists to handle the error.

~~~python
def read_first_line(path):
    with open(path, "r", encoding="utf-8") as stream:
        return stream.readline()
~~~

**with** uses a context manager to close the resource even when returning early or when an error occurs inside the block.

### 18.1. Catching Specific Exceptions

~~~python
def load_optional_text(path):
    try:
        with open(path, "r", encoding="utf-8") as stream:
            return stream.read()
    except FileNotFoundError:
        return None
~~~

This function specifies **file not found → None**, while other errors such as **PermissionError** can propagate to the caller. This is just one example contract; if a missing file is a critical failure, it should not be converted to None.

### 18.2. Avoid Swallowing Errors

~~~python
def unsafe_example():
    try:
        do_everything()
    except Exception:
        return None
~~~

An overly broad **except Exception** block can hide programming bugs or system failures. When recovery is unknown, let the error propagate to an appropriate coordinator or error handler, accompanied by observable diagnostics without leaking sensitive data.

### 18.3. Cleanup After Early Return

Returning inside a function must not skip closing files, releasing locks, or deciding to commit/roll back transactions. Use **with**, **finally**, or appropriate lifecycle management instead of relying on programmers remembering cleanup on every exit path.

## 19. Recursion Is Also a Way to Structure Procedures

**Recursion** occurs when a function calls itself directly or indirectly. Each call needs its **own state**: parameters, local variables, and return address are managed by the call mechanism.

Factorial example:

~~~python
def factorial(n):
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n <= 1:
        return 1
    return n * factorial(n - 1)


print(factorial(5))  # 120
~~~

- **Base case:** n≤1 → 1.
- **Recursive step:** n! = n×(n−1)!.
- **Progress variable:** n decreases, reaching the base case for valid n.

### 19.1. Iterative Version

~~~python
def factorial_iterative(n):
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    result = 1
    for value in range(2, n + 1):
        result *= value
    return result
~~~

The iterative version uses **O(1)** auxiliary variables in a model ignoring result integer size. The recursive version creates **O(n)** call frames; for very large n, Python can exceed its recursion depth limit.

Both perform linearly many (n) multiplications under a **constant-cost multiplication model**, though accounting for the bit length of n! increases multiplication cost and result memory; one should not claim bit-level O(n) complexity without stating assumptions.

### 19.2. Not Every Problem Needs Recursion

- **Iteration** often makes resource control easier for long sequential tasks.
- **Recursion** is natural for trees, nested expressions, and divide-and-conquer.
- Many recursive algorithms can be converted into iteration with an explicit stack.

Choose based on **problem structure, stack limits, and testability**, not stylistic preference.

## 20. Call Stack and Control Flow During Function Calls

When calling a function, the runtime must keep information to resume after the call finishes.

Example:

~~~python
def double(x):
    return x * 2

def add_then_double(a, b):
    total = a + b
    return double(total)

def main():
    result = add_then_double(3, 4)
    print(result)  # 14
~~~

Call flow:

~~~mermaid
flowchart TD
    M["main()"] --> A["add_then_double(3, 4)"]
    A --> B["double(7)"]
    B --> R1["Return 14 to add_then_double"]
    R1 --> R2["Return 14 to main"]
    R2 --> P["print(14)"]
~~~

### 20.1. Call Frames

Conceptually, each call has:

- The parameters for that call.
- Needed local variables.
- Control information to return to the caller.
- Execution state managed by the runtime.

Two calls to **double** with different arguments do not share local variable **x** in the sense of per-call local variables.

### 20.2. Tracing Errors

A **stack trace** typically shows the chain of function calls leading to an error. When functions have clear names and relatively independent responsibilities, reading a stack trace is faster. However, logs and traces should avoid recording secrets or unnecessary personal information.

## 21. Organizing a Program with Main

A procedural program should have a **clear entry point**, where configuration is read, input is received, and processing steps are called.

In Python:

~~~python
def main():
    print("Starting processing")


if __name__ == "__main__":
    main()
~~~

This check means:

- When running the file as the **main program**, `main` is called.
- When **importing** the module, `main` does not auto-execute thanks to that guard.

### 21.1. Avoid Placing Heavy Side Effects at Import Time

If module-level code opens a database connection or calls an API immediately on import, tests and other modules can accidentally trigger I/O. Putting application initialization inside `main` or components with explicit lifecycles is easier to manage.

### 21.2. Main Should Not Contain the Entire Algorithm

If `main` is hundreds of lines long and computes every detail inline, the entry point no longer helps readers see the workflow. Use `main` for **coordination** and delegate real work to descriptive named steps.

## 22. Complete Case Study: Summarizing Study Results with Functions

We write a self-contained program **without accessing a database, files, or network** to illustrate the procedural style.

### 22.1. Contract

Input is a list of dictionaries, each record having:

- **student_id:** non-empty string after strip.
- **score:** integer in [0,100].
- Each **normalized student_id** may appear at most once.
- **passing_threshold:** integer in [0,100], default 70.

Output includes:

- **total_students:** number of valid records.
- **passed_students:** count with score ≥ threshold.
- **failed_students:** count with score below threshold.
- **average_score:** arithmetic mean, or **None** if the list is empty.

Conventions:

- Data error → **ValueError**.
- Do not silently skip invalid records.
- Do not mutate input dictionaries.
- Only **main** prints the report.

### 22.2. Complete Source Code

~~~python
def normalize_student_id(raw_student_id):
    if not isinstance(raw_student_id, str):
        raise ValueError("student_id must be a string")

    student_id = raw_student_id.strip()
    if not student_id:
        raise ValueError("student_id cannot be empty")

    return student_id


def validate_score(score):
    if type(score) is not int or not 0 <= score <= 100:
        raise ValueError("score must be an integer in [0, 100]")


def validate_threshold(threshold):
    if type(threshold) is not int or not 0 <= threshold <= 100:
        raise ValueError("threshold must be an integer in [0, 100]")


def prepare_score_records(raw_rows):
    records = []
    seen_student_ids = set()

    for row in raw_rows:
        try:
            raw_student_id = row["student_id"]
            score = row["score"]
        except (KeyError, TypeError) as exc:
            raise ValueError("Each row must have student_id and score") from exc

        student_id = normalize_student_id(raw_student_id)
        validate_score(score)

        if student_id in seen_student_ids:
            raise ValueError(f"Duplicate student_id: {student_id}")

        seen_student_ids.add(student_id)
        records.append((student_id, score))

    return records


def calculate_score_summary(records, passing_threshold=70):
    validate_threshold(passing_threshold)

    total_students = len(records)
    passed_students = 0
    total_score = 0

    for student_id, score in records:
        # records are guaranteed valid after prepare_score_records.
        total_score += score
        if score >= passing_threshold:
            passed_students += 1

    failed_students = total_students - passed_students
    average_score = (
        total_score / total_students if total_students > 0 else None
    )

    return {
        "total_students": total_students,
        "passed_students": passed_students,
        "failed_students": failed_students,
        "average_score": average_score,
    }


def format_score_report(summary):
    average = summary["average_score"]
    average_text = "N/A" if average is None else f"{average:.1f}"

    return (
        f"Total students: {summary['total_students']}\n"
        f"Passing students: {summary['passed_students']}\n"
        f"Failing students: {summary['failed_students']}\n"
        f"Average score: {average_text}"
    )


def main():
    raw_rows = [
        {"student_id": " U01 ", "score": 80},
        {"student_id": "U02", "score": 65},
        {"student_id": "U03", "score": 85},
    ]

    records = prepare_score_records(raw_rows)
    summary = calculate_score_summary(records, passing_threshold=70)
    report = format_score_report(summary)
    print(report)


if __name__ == "__main__":
    main()
~~~

Expected output:

~~~text
Total students: 3
Passing students: 2
Failing students: 1
Average score: 76.7
~~~

### 22.3. Notable Boundaries

- **normalize_student_id:** rules for a valid ID.
- **validate_score / validate_threshold:** value-domain conditions.
- **prepare_score_records:** turns raw data into algorithm-ready data while checking duplicate IDs.
- **calculate_score_summary:** computes solely from normalized data.
- **format_score_report:** turns results into a string.
- **main:** decides call order and output method.

This is **procedural decomposition**, requiring no classes to wrap every function.

### 22.4. Characteristics of Data Assumptions

**prepare_score_records** requires rows to be subscriptable by keys **student_id** and **score**. With standard dictionaries, missing keys become `ValueError`. If `row` is another type with unusual subscript behavior, other errors could occur; if the program accepts untrusted network data, add a suitable **schema check**.

The example code only trims whitespace from IDs. It **does not fold lowercase to uppercase**; thus **"u01"** and **"U01"** are treated as two distinct IDs. That is a contract choice. If the system requires case-insensitive IDs, specify and test the normalization policy before changing it.

## 23. Tracing the Entire Workflow on an Input

Input:

~~~python
raw_rows = [
    {"student_id": " U01 ", "score": 80},
    {"student_id": "U02", "score": 65},
    {"student_id": "U03", "score": 85},
]
~~~

After normalization:

~~~text
records = [("U01", 80), ("U02", 65), ("U03", 85)]
~~~

Inside **calculate_score_summary** with threshold 70:

| Iteration | student_id | score | total_score after step | passed_students after step |
| ---: | --- | ---: | ---: | ---: |
| Init | — | — | 0 | 0 |
| 1 | U01 | 80 | 80 | 1 |
| 2 | U02 | 65 | 145 | 1 |
| 3 | U03 | 85 | 230 | 2 |

At completion:

\[
total\_students=3,\qquad passed\_students=2,
\]

\[
failed\_students=3-2=1,
\]

\[
average\_score=\frac{230}{3}\approx76.6667.
\]

**format_score_report** rounds for **displaying one decimal place**. The average inside the result data remains an unrounded float at the calculation step.

### 23.1. An Invariant of the Summary Loop

After processing i records:

- **total_score** is the exact sum of the first i records.
- **passed_students** is the count of records with score≥threshold among the first i records.
- \(0\le passed\_students\le i\).

When i=total_students, both count and sum cover the entire list. This provides a **correctness argument**, not just an example output table.

## 24. Testing Functions Independently Before Testing Main

When steps have clear inputs and outputs, they can be tested directly:

~~~python
def test_normalize_student_id():
    assert normalize_student_id(" U01 ") == "U01"


def test_score_summary():
    records = [("U01", 80), ("U02", 65), ("U03", 85)]
    summary = calculate_score_summary(records, passing_threshold=70)

    assert summary["total_students"] == 3
    assert summary["passed_students"] == 2
    assert summary["failed_students"] == 1
    assert abs(summary["average_score"] - (230 / 3)) < 1e-10


def test_empty_summary():
    summary = calculate_score_summary([])
    assert summary["total_students"] == 0
    assert summary["passed_students"] == 0
    assert summary["average_score"] is None


def test_prepare_records():
    rows = [
        {"student_id": " U01 ", "score": 80},
        {"student_id": "U02", "score": 65},
    ]
    assert prepare_score_records(rows) == [("U01", 80), ("U02", 65)]
    assert rows[0]["student_id"] == " U01 "
~~~

### 24.1. Testing Expected Errors

~~~python
def expect_value_error(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("Must raise ValueError")


expect_value_error(lambda: validate_score(-1))
expect_value_error(lambda: validate_score(101))
expect_value_error(lambda: validate_score(True))
expect_value_error(lambda: normalize_student_id("   "))
expect_value_error(lambda: validate_threshold(101))

expect_value_error(
    lambda: prepare_score_records([
        {"student_id": " U01", "score": 80},
        {"student_id": "U01 ", "score": 75},
    ])
)
~~~

These test examples assume the functions are defined or imported from Section 22. There is no need to run **main** or mock I/O to verify counting logic.

### 24.2. Integration Testing

After unit tests, an integration test calling **prepare_score_records → calculate_score_summary → format_score_report** verifies that steps connect properly and formatting does not unexpectedly change.

**main** has the side effect of printing; when console output needs testing, standard output can be captured with an appropriate test utility. Do not force every computation function to print just to inspect results conveniently.

### 24.3. Testing Does Not Replace Contracts

A few passing cases do not prove the program handles all data. Boundary tests are also needed, such as:

- Empty list.
- Single student.
- Scores 0 and 100.
- Thresholds 0 and 100.
- Whitespace-only ID.
- Two IDs colliding after strip.
- Score as bool, float, None, or string.
- Record missing keys.
- Large inputs and multiple independent calls.

## 25. Complexity of a Function-Decomposed Program

Assume n valid input records.

### 25.1. Step by Step

| Step | Typical time cost | Auxiliary space |
| --- | --- | --- |
| Normalize one ID | O(L) in string length L | O(L) if creating a new string |
| Validate one machine score | O(1) under word-RAM model | O(1) |
| Prepare n records | O(n) if ID length is bounded; generally depends on total ID length | O(n) for records and seen |
| Compute statistics over n records | O(n) | O(1) besides fixed output |
| Format fixed report | O(1) in n under bounded number size | O(1) in n |
| Print fixed report | O(1) in n, but has real I/O cost | O(1) in n |

With **bounded ID length** and O(1) numeric operations:

\[
T(n)=O(n),\qquad S_{aux}(n)=O(n).
\]

The O(n) space comes mainly from **normalized records** and the **seen_student_ids set**. Splitting into multiple functions **does not by itself change asymptotic time**, though intermediate data copies or I/O calls can add cost.

### 25.2. Multiple Sequential Functions

If three sequential steps take O(n), O(n), and O(n), the total is:

\[
O(n)+O(n)+O(n)=O(n).
\]

Not O(n³), because the steps are **sequential**, not three nested loops of size n.

### 25.3. Function Calls Are Not Entirely Free

Every call incurs cost to allocate/manage a frame, pass arguments, and jump to code. Big-O usually ignores this constant factor as n grows. However, if a tiny helper is called hundreds of millions of times, call overhead can affect real runtime.

Optimize **after measuring**, rather than erasing meaningful function boundaries merely by guessing calls will be slow.

## 26. I/O Boundaries When Connecting to the Real World

The Section 22 example uses in-memory data. Real applications may need:

~~~text
HTTP request
    -> Parse/validate
    -> Domain computation
    -> Database transaction
    -> HTTP response
~~~

or:

~~~text
CSV file
    -> Parse rows
    -> Validate
    -> Aggregate
    -> Format
    -> Write report
~~~

### 26.1. Do Not Hide Queries Inside Computation Loops

~~~python
def active_courses(course_ids, repository):
    result = []
    for course_id in course_ids:
        course = repository.get_by_id(course_id)
        if course["active"]:
            result.append(course)
    return result
~~~

If each **get_by_id** hits the database once, n `course_ids` can cause **n round-trips**. The code has just one `for` loop yet can still be slow due to network, database, and I/O.

Consider **batch queries**, caching with a clear policy, or proper indexes. When changing query patterns, preserve **result ordering, access permissions, and missing-data semantics**.

### 26.2. Business Rules and Transactions

A pure function checking **enrolled count < capacity** may be true at check time. Yet if two concurrent requests both see one remaining seat, both may attempt to write.

Invariants must be protected via **transactions**, **database constraints**, conditional updates, or appropriate synchronization. Calling a shared check function must not be treated as sufficient to prevent race conditions.

### 26.3. Network Operations and Errors

A notification procedure may suffer timeouts or response errors. If the user retries, the service needs to know whether the operation already ran, how to handle duplicates, and how to log.

Separating **format_message** from **send_message** allows testing formatting independently, but message delivery reliability still requires infrastructure design.

## 27. Cohesion and Coupling Between Functions

**Cohesion** describes how closely parts within a unit serve a single purpose. **Coupling** describes how much units need to know about or depend on one another.

A maintainable procedural program generally aims for:

- Each function having a **meaningful purpose** with few unrelated responsibilities.
- Functions calling each other through **small, clear interfaces**.
- Minimal reliance on **mutable global state**.
- Ability to change internal implementation without forcing edits at every call site.

### 27.1. Signs of High Coupling

~~~python
def summarize():
    # Uses module variables: current_course, current_students,
    # global_threshold, database_connection, output_file, ...
    ...
~~~

Readers cannot see input data through parameters, testing the function in isolation is hard, and running two reports concurrently is difficult.

### 27.2. Using Contracts as Boundaries

~~~python
def summarize(records, threshold):
    ...
~~~

An interface returning structured data and taking only needed information is usually easier to understand than a function using numerous implicit variables.

### 27.3. Do Not Turn Independence into Excessive Wrappers

If **helper_a** only calls **helper_b** without adding policy, transformation, or a useful contract, that middle layer can lengthen code without adding clarity.

Split by **meaning and reason to change**, not merely to satisfy a 10-line maximum per function.

## 28. Splitting into Modules as the Program Grows

A single Python file containing I/O, validation rules, computation, and reporting may suffice for a learning example. As a system grows, it can be organized as:

~~~text
student_reports/
    __init__.py
    validation.py
    statistics.py
    formatting.py
    application.py
    cli.py
    tests/
        test_validation.py
        test_statistics.py
        test_application.py
~~~

Illustrative roles:

- **validation.py:** data normalization and validation.
- **statistics.py:** summary formulas.
- **formatting.py:** display strings.
- **application.py:** use-case coordination.
- **cli.py:** command-line entry point.
- **tests/:** tests.

### 28.1. A Module Is Not a Dumping Ground for Arbitrary Functions

A giant **utils.py** holding all sorts of unrelated helpers can become a tangled dependency hub. Group by **concepts and responsibilities**, not merely because functions are short.

### 28.2. Watch Out for Circular Imports

If module A imports B, B imports C, and C imports A, initialization can become confusing or fail. Dependency direction should be deliberate.

Shared **types/contracts** can be placed in an appropriate unit, with the I/O layer depending on the computation domain rather than the computation core depending on CLI/HTTP details.

### 28.3. Do Not Create Many Modules Before Actually Needed

A 100-line program may be easy to understand in one file. Splitting files is a means to improve maintainability, not a target for directory count.

## 29. Procedural vs. Other Styles: Choosing by Need

### 29.1. Compared to Object-Oriented

**Procedural:** typically highlights **workflows and functions**.

~~~python
def deposit(balance, amount):
    return balance + amount
~~~

**Object-oriented:** typically binds state to objects with related behavior.

~~~python
class Account:
    def __init__(self, balance):
        self.balance = balance

    def deposit(self, amount):
        self.balance += amount
~~~

These two snippets illustrate different organization, **not a complete banking implementation**: production systems require exact money representation, validation, transactions, and concurrency control.

Simple problems need only pure functions; systems having entities with lifecycles, rich state, and tightly coupled invariants can benefit from object orientation.

### 29.2. Compared to Functional Style

~~~python
scores = [50, 75, 90]

# Imperative / procedural:
passed = []
for score in scores:
    if score >= 70:
        passed.append(score)

# Filter expression:
passed_other = [score for score in scores if score >= 70]

assert passed == passed_other
~~~

Both approaches can be equally correct. Which reads more clearly also depends on step count and condition complexity. Functional style emphasizes **value transformations, avoiding shared mutable state, and pure functions**; procedural style can apply those techniques without losing its procedural character.

### 29.3. Compared to Declarative Style

An SQL query expresses the **desired result**:

~~~sql
SELECT student_id
FROM results
WHERE score >= 70;
~~~

Whereas a procedural `for` loop describes **steps of iterating and checking**. The DBMS can choose an execution plan based on indexes, statistics, and resources.

One should never claim one style is always faster or safer. **Algorithms, data, constraints, and actual implementation** determine many performance and correctness characteristics.

## 30. Common Mistakes in Procedural Programming

| Mistake | Consequence | Way to improve |
| --- | --- | --- |
| Putting every statement in main | Hard to see responsibilities and test | Extract meaningful steps into functions |
| Extracting every line into a helper | Hard to follow flow, many forwarding layers | Split by purpose and contract |
| Function only prints computed results | Result cannot be used elsewhere | Return data; let outer layer print |
| Using many mutable global variables | Results depend on call order | Pass parameters or manage state explicitly |
| Mutating input list without notice | Hard-to-spot side effects | Document contract clearly or copy |
| Using [] as default then appending | Data shared across calls | Use None and create a new list when needed |
| Skipping input validation | Errors or wrong outputs hard to trace | Validate at appropriate boundaries |
| Catching all Exceptions and returning None | Hides infrastructure and programming bugs | Classify errors and handle purposefully |
| Not handling empty lists | Division by zero or meaningless results | Define boundary behavior |
| Overly generic function names | Unclear side effects and outputs | Names reflecting behavior |
| Mixing formulas with database I/O | Hard to test, increases latency | Separate computation from data access |
| Querying per item in a loop | Many round-trips | Batch/index where appropriate |
| Trusting a shared check function for concurrency safety | Race conditions | Protect invariants at write time |
| Writing recursion without a base case | Non-termination, stack overflow | Prove progress and termination conditions |
| Ignoring result ordering | Reports change unexpectedly | Specify and test ordering |
| Measuring only line count, ignoring complexity | Cosmetic optimization increasing cost | Evaluate algorithms and I/O |
| Assuming passing tests mean all cases are correct | Misses boundary conditions and invariants | Combine testing with correctness reasoning |

## 31. Practice Exercises

### Exercise 1 — Identifying Styles

Explain why a program using `for` loops, `if`, and multiple functions can be called **procedural**, while also being **imperative** and **structured**. Are these three terms mutually exclusive?

### Exercise 2 — Splitting a Program

A function **generate_course_report** currently reads a CSV, validates each score, computes the average, prints to the screen, and sends an email. Propose at least four functions with distinct responsibilities, indicating which should return data and which have side effects.

### Exercise 3 — Return and Print

Given:

~~~python
def double_bad(x):
    print(x * 2)

result = double_bad(4)
~~~

What is the value of `result`? Rewrite the function so `result` receives 8 without printing anything.

### Exercise 4 — Variable Scope

Given:

~~~python
total = 0

def add(x):
    global total
    total += x
~~~

State two problems when using this function to compute totals for multiple independent reports. Write a function taking `current_total` and `x` and returning the new total.

### Exercise 5 — Mutable Arguments

Predict the output:

~~~python
def append_item(items):
    items.append("A")

data = []
append_item(data)
print(data)
~~~

Why can we not conclude "the parameter was copied" from the example above?

### Exercise 6 — Mutable Default Values

Predict the output of two consecutive calls:

~~~python
def add_point(point, points=[]):
    points.append(point)
    return points

print(add_point(1))
print(add_point(2))
~~~

Write a version avoiding unintended sharing of the default list.

### Exercise 7 — Input Validation

Write **validate_percentage(value)** accepting strictly `int` or finite `float` in [0,100], rejecting `bool` and `NaN`. State why `bool` must be checked explicitly in Python.

### Exercise 8 — Loops and Invariants

Write a function summing non-negative integers in a list. State a loop invariant proving the result; determine what happens on an empty list.

### Exercise 9 — Branching and Guard Clauses

Rewrite:

~~~python
def has_access(user, resource):
    if user is not None:
        if resource is not None:
            if user["active"]:
                if resource["published"]:
                    return True
    return False
~~~

using guard clauses, preserving behavior for valid mappings.

### Exercise 10 — Recursion and Iteration

Write a function computing n! with a `for` loop. Analyze the **number of multiplications** of iterative and recursive versions, and distinguish auxiliary memory from the call stack.

### Exercise 11 — Tracing Function Calls

Given:

~~~python
def step_a(x):
    return x + 2

def step_b(x):
    return x * 3

def run(x):
    return step_b(step_a(x))
~~~

For x=4, what is the result? If reversed to `step_a(step_b(x))`, does the result stay the same?

### Exercise 12 — Module Testing

Based on the score summary case in Section 22, list at least six edge cases to test before using the program with API data.

### Exercise 13 — Algorithm Cost

A program runs **prepare_score_records** over n items, then **calculate_score_summary** over n items. Assuming each ID has bounded length, explain why total time is O(n), not O(n²). Where does auxiliary space cost come from?

### Exercise 14 — Real Systems

Two users concurrently enroll in a course with only one seat left. Both call the shared **can_enroll()** function and receive True. Why can the program still exceed capacity? What protection is needed at the data layer?

### Exercise 15 — Function Reuse

A function **normalize_student_id** is used by both an API and a batch job. The batch job wants uppercase IDs, while the API does not. Should you silently modify the shared function? Propose how to handle genuinely different policies.

### Exercise 16 — Choosing a Style

A one-off script reads 30 records, normalizes them, and prints results; another system manages millions of accounts with many states and complex lifecycles. Should both be forced to use the same class and module structure? Explain the choice based on actual complexity.

## 32. Solution Hints

**Exercise 1.** Imperative describes executing commands and updating state; procedural organizes work into functions; structured uses clear sequence, branching, and loops. They **can appear together** in one program.

**Exercise 2.** One can use **read_csv_rows** (I/O), **validate_and_normalize_scores** (validation/transformation), **calculate_summary** (computation), **format_report** (returns string), **send_report** (network I/O), and **main** to coordinate. The scoring function should not send emails itself.

**Exercise 3.** `result` is **None**, because `double_bad` only prints. Value-returning version:

~~~python
def double(x):
    return x * 2

result = double(4)  # 8
~~~

**Exercise 4.** Two reports sharing **total** interfere with each other; tests depend on resetting state and call order. Clearer version:

~~~python
def add(current_total, value):
    return current_total + value
~~~

**Exercise 5.** Output is **['A']**. Parameter **items** and variable **data** reference the same list, so `append` mutates the shared object. Rebinding the parameter name would not rebind the caller's variable.

**Exercise 6.** First prints **[1]**; second prints **[1, 2]** because the default list is reused. Fix:

~~~python
def add_point(point, points=None):
    if points is None:
        points = []
    points.append(point)
    return points
~~~

Note the new version still mutates a list passed in by the caller, per contract.

**Exercise 7.** Example:

~~~python
import math

def validate_percentage(value):
    if type(value) not in (int, float):
        raise ValueError("Need int or float")
    if not math.isfinite(value) or not 0 <= value <= 100:
        raise ValueError("Value must be finite in [0, 100]")
~~~

In Python, **bool is a subclass of int**, so plain `isinstance(value, int)` can accidentally accept True/False. For very large integers, **math.isfinite** can raise `OverflowError` when converting to float; an implementation needing arbitrary-precision integers can check `int` bounds first, then call `isfinite` only for `float`:

~~~python
def validate_percentage_robust(value):
    if type(value) is int:
        if not 0 <= value <= 100:
            raise ValueError("Out of [0, 100]")
        return
    if type(value) is float and math.isfinite(value) and 0 <= value <= 100:
        return
    raise ValueError("Need finite number in [0, 100]")
~~~

**Exercise 8.** Example:

~~~python
def sum_nonnegative(values):
    total = 0
    for value in values:
        if type(value) is not int or value < 0:
            raise ValueError("Need non-negative integer")
        total += value
    return total
~~~

Invariant: after i iterations, `total` is the exact sum of the i checked values. An empty list returns **0**, matching the empty sum.

**Exercise 9.** One way to write it:

~~~python
def has_access(user, resource):
    if user is None or resource is None:
        return False
    if not user["active"]:
        return False
    return bool(resource["published"])
~~~

**Exercise 10.** `for`-loop version:

~~~python
def factorial_iterative(n):
    if type(n) is not int or n < 0:
        raise ValueError("n must be non-negative")
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result
~~~

Both perform Θ(n) multiplications as n grows under the simple model; the recursive version needs O(n) stack frames, while the iterative version uses O(1) auxiliary variables excluding result integer size.

**Exercise 11.** **step_a(4)=6**, then **step_b(6)=18**. If reversed: **step_b(4)=12**, then **step_a(12)=14**. Composition is **not commutative** in general.

**Exercise 12.** Cases: empty list; single record; score=0; score=100; score=-1; score=True; empty student_id; two IDs colliding after strip; row missing key; threshold=0/100; threshold out of range; large input.

**Exercise 13.** Two sequential traversals execute **n+n=2n** steps, hence O(n); they are not nested. O(n) auxiliary space comes from **records** and **seen_student_ids** in preparation.

**Exercise 14.** Both check calls can read stale state before either write succeeds. Sharing a decision function does not make **read–check–write** atomic. Transactions and capacity-protection mechanisms (appropriate locks, conditional updates, or suitable isolation level) plus data constraints are needed.

**Exercise 15.** Do not modify the shared function so one caller changes policy unbeknownst to the other. Decide whether **IDs are case-sensitive** at the shared contract level. If the two domains genuinely differ, separate **strip_student_id** and **normalize_case_insensitive_id**, or use two valid adapters, avoiding one name for two semantics.

**Exercise 16.** A one-off task may need just a few functions in one file. A large system may need multiple modules, classes, interfaces, and state management mechanisms. Choose structure based on **responsibilities, lifecycles, points of change, and testing needs**, not rigid rules on class or file counts.

## 33. Procedural Program Design Checklist

### Requirements Analysis

- [ ] Are **inputs, outputs, and boundary conditions** clearly stated?
- [ ] Is **invalid data** distinguished from **valid business results that do not pass**?
- [ ] Have invariants that must always hold been identified?
- [ ] Is it clear which steps access network, files, or databases?

### Function Design

- [ ] Does each function have a **purpose describable in one sentence**?
- [ ] Do function/variable names accurately reflect data, units, and side effects?
- [ ] Do parameters carry sufficient data, avoiding hidden reliance on mutable globals?
- [ ] Are outputs or exceptions clearly contracted?
- [ ] Do computation functions **return data** instead of only printing?
- [ ] Are mutable default arguments avoided?
- [ ] If an input object is mutated, is that behavior declared?
- [ ] Are unnecessary forwarding wrappers avoided?

### Correctness and Maintainability

- [ ] Do loops have proper termination conditions and invariants?
- [ ] Does recursion have a base case and progress toward it?
- [ ] Do `return`/`raise`/`continue` preserve correct control flow?
- [ ] Are side effects placed at proper boundaries?
- [ ] Are resources closed even on errors or early returns?
- [ ] Are condition evaluation orders and missing data checked?
- [ ] Is silently ignoring infrastructure errors avoided?

### Testing and Systems

- [ ] Are there unit tests for decision and computation functions?
- [ ] Are there tests linking steps across the full workflow?
- [ ] Have empty, duplicate, missing-field, and wrong-type inputs been tested?
- [ ] Have time/memory and **I/O cost per record** been considered?
- [ ] If writing to a database, are transactions and concurrency constraints present?
- [ ] If making network calls, are timeout/retry/idempotency rules defined?
- [ ] As it grows, can modules be split without breaking public contracts?

## 34. Summary

**Procedural programming** organizes a program into **ordered steps** and **functions/procedures** with clear responsibilities. Sequence, selection, and iteration express how the program executes; functions break large work into understandable, verifiable, and reusable units.

A good procedural program does not just have many functions. It has **transparent data flow**, **meaningful parameters and returns**, **minimal hidden state**, **handled edge cases**, **controlled side effects**, and a **readable coordinating entry point**. Splitting functions should reduce cognitive load rather than create mechanical fragmentation.

In real applications, procedural decomposition must go hand in hand with algorithmic reasoning, complexity measurement, error handling, I/O management, and protecting invariants when data changes concurrently. **One correct computation function does not automatically guarantee an entire system is correct**, but functions with clear contracts make it possible to prove and test each part of the system.

When designing, ask: **"What steps does the program need to perform, what does each step accept and guarantee, how does data flow through the steps, and which side effects must be managed separately?"** That is the foundation for using the procedural style effectively, clearly, and scalably.
