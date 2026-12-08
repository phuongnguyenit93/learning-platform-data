# Function Abstraction and Information Hiding

> **Chapter:** Functions and Modules  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting those concepts to how programs operate on operating systems, networks, databases, and real-world problems.

As a program grows, the challenge is not only the number of lines of code. Every time a developer reads part of a program, they have to keep track of which variables are changing, what data is valid, which code performs computation, which code performs external reads/writes, and what other places a small change might affect. **Functions** help control that complexity by giving a meaningful operation a name and allowing other parts of the program to use it through an **interface**, rather than needing to know every internal step.

For example, when calling `calculate_total(items)`, the caller wants to know **what rules govern the total**, **what constitutes valid input**, and **what the result means**. They do not necessarily need to know whether the function uses a `for` loop, `sum`, dynamic programming, or a numerical library. Separating "**what it does**" from "**how it does it**" is the core of **abstraction** and **information hiding**.

Hiding implementation details does not mean protecting code as a secret. A program can have open source code and still have a well-designed interface: users only need to rely on the contract without depending on internal structure. Conversely, a function with a nice name that mutates many global variables or produces unpredictable results **does not yet create a useful abstraction**.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **function abstraction** and distinguish the public interface from the implementation.
2. Identify **preconditions**, **postconditions**, return values, side effects, and error handling in a function contract.
3. Refactor a long, duplicated, or multi-responsibility code block into functions with clear names and boundaries.
4. Distinguish **parameters**, **arguments**, **local variables**, **return values**, **shared state**, and the effects of mutable data types.
5. Explain how **hiding internal data and algorithms** reduces coupling between parts of a program.
6. Recognize the benefits and limits of **pure functions**, **determinism**, **side effects**, and **dependency injection**.
7. Design function/module interfaces that can be tested and whose implementation can change without forcing all callers to change.
8. Analyze risks of bad abstraction: vague contracts, hidden parameters, state leakage, swallowed errors, arithmetic inaccuracies, and optimizations that alter results.

## 2. Abstraction: Focusing on What Needs to Be Known

### 2.1. "What?" vs. "How?"

Compare these two expressions:

~~~text
Detailed expression:
  set total to 0
  iterate over each value in prices
  add the current value to total
  return total

Function expression:
  total = calculate_subtotal(prices)
~~~

The second statement **does not eliminate the computation**. It changes the perspective: at the call site, we use a **meaningful operation name**, while the concrete steps sit behind the function's interface.

A good abstraction helps the reader hold **fewer details in mind at one time**. When we need to modify the algorithm inside `calculate_subtotal`, we go to the function's definition; when we only need to understand the business flow, we look at the function name and its contract.

### 2.2. Common Abstraction Layers

In an application:

~~~mermaid
flowchart TD
    A["Business flow: generate report"] --> B["Function load_records()"]
    A --> C["Function summarize(records)"]
    A --> D["Function render_report(summary)"]
    B --> E["Read files, network, or database"]
    C --> F["Traverse, filter, sum, and group data"]
    D --> G["Format as JSON, HTML, or text"]
~~~

At the top layer, we see the **business steps**. At the lower layer, each step may use multiple data-processing functions. The designer decides **which details to expose** via names, parameters, results, and errors.

**You should not abstract every single statement into a separate function.** If a function merely wraps a simple addition, has a name that adds no clarity, and is used exactly once, splitting it out may force readers to jump across many definitions without gaining value. Good abstraction comes from **meaningful boundaries**, not merely from the goal of reducing line counts in a function.

### 2.3. Functions as Black Boxes with a Contract

Consider:

~~~python
def is_even(number: int) -> bool:
    return number % 2 == 0


assert is_even(4) is True
assert is_even(-3) is False
~~~

The caller only needs to know: pass in an integer, receive a boolean value indicating evenness. They do not need to depend on the expression `number % 2 == 0`; an alternative implementation like `number & 1 == 0` can also satisfy the same contract within the integer domain under consideration.

A **black box** is not a guarantee that the function will always work without conditions: users still need to know valid inputs, costs, edge cases, and side effects. Hiding **how it is implemented** does not mean hiding **the information needed to use it correctly**.

### 2.4. Functions and Procedures

In much of the literature, a **function** emphasizes **returning a value**, while a **procedure** emphasizes **performing an action**. Many languages use the same `function` or `def` construct for both:

~~~python
def square(x: int) -> int:
    return x * x  # Returns a value.


def log_message(message: str) -> None:
    print(message)  # Side effect: writes to standard output.
~~~

The `return` keyword or a `None` return type annotation is not the sole criterion for distinguishing **pure** functions from those **with side effects**. A function returning `int` can still write to a file or mutate a global variable; a function returning `None` might just perform a check and exit. When designing, examine **observable behavior** rather than just naming.

## 3. Function Contracts: Inputs, Outputs, and Guarantees

### 3.1. An Interface Is More Than a Signature

A **signature** typically gives the function name and parameter information, possibly including types and return type. However, two functions with identical signatures can still have **different semantics**.

~~~python
def average(numbers: list[int]) -> float:
    ...
~~~

That signature does not answer:

- What happens for an empty list?
- Is the result allowed to have floating-point rounding error?
- Does the function modify `numbers`?
- Is there a limit on data size?
- What happens if the sum becomes very large?

A complete contract should state at least the **input domain**, **expected result**, **error cases**, and **side effects**. Requirements regarding complexity, order stability, access permissions, or response time can also be part of the contract when the application needs them.

### 3.2. Preconditions and Postconditions

A **precondition** is what the caller or an outer guard layer must ensure before calling. A **postcondition** is what the function commits to when it completes successfully under that precondition.

For example:

~~~python
def average_nonempty(numbers: list[int]) -> float:
    """Compute the arithmetic mean of a non-empty list of integers.

    Preconditions:
        numbers contains at least one integer element.
    Postconditions (on normal completion):
        returns the sum of elements divided by the number of elements,
        under Python float rounding semantics.
    Side effects:
        does not modify the input list.
    """
    if not numbers:
        raise ValueError("At least one value is required")
    return sum(numbers) / len(numbers)


assert average_nonempty([2, 4, 6]) == 4.0
~~~

Here the function **actively checks** the non-empty condition and raises `ValueError` instead of dividing by zero. The function does not verify that every element is an `int` at runtime; type annotations in Python **do not automatically reject** a list containing inappropriate values. If data from outside is untrusted, type checking/normalization must occur at the appropriate boundary.

### 3.3. Expressing Contracts with Hoare Triples

In program logic, a function or code block C can be described by:

\[
\{P\}\ C\ \{Q\}.
\]

Under **partial correctness**, the expression means: if C is executed from a state satisfying P **and C terminates normally**, then the final state satisfies Q. To conclude **total correctness**, termination under the stated precondition must also be guaranteed.

For a function summing integers:

\[
P:\ \texttt{values}\text{ is a finite list of integers},
\]

\[
Q:\ \texttt{result}=\sum_{i=0}^{n-1}\texttt{values}[i].
\]

A left-to-right traversal algorithm can prove the postcondition via an invariant: after processing i elements, `total` equals the sum of the first i elements. Function specification becomes the **bridge** between algorithm design and program correctness.

### 3.4. Side Effects Are Part of the Contract

A **side effect** is an observable state change outside the return value, for example:

- Writing a file or updating a database.
- Printing logs or sending network requests.
- Modifying a passed-in list.
- Mutating a global variable or a shared object.
- Reading the current time or generating random numbers, making the result environment-dependent.

Not all side effects are bad: a function that saves an order must cause a data change. The issue is that **the caller must know what can happen**; a function named `calculate_tax` that silently sends emails or updates an invoice table makes the interface unpredictable.

### 3.5. Errors and Missing-Result Cases

Distinguish between:

| Situation | Meaning | Possible contract choice |
| --- | --- | --- |
| Valid result exists | Computation succeeded | Return the value |
| Not found | A normal domain state of the problem | Return `None` or an `Option` type |
| Invalid input | Precondition violated | `ValueError`, validation error, explicit error type |
| I/O failure | Network/disk/database unavailable | Exception or structured error result |
| Resource exhaustion | Out of RAM/time | Raise error, timeout, or cancel with a defined policy |

There is no single "most correct" way to use exceptions or `None` across all languages. What matters is **consistency** and **not conflating errors with valid results**. If an index-search function can return 0, you must not use `if result:` in Python to check whether an element was found.

### 3.6. Explicit Specifications Reduce Coupling

Suppose a function promises to return **a new list, preserving the order of valid elements**. Callers can rely on that commitment **without depending on the internal filtering algorithm**. We can switch from a `for` loop to a list comprehension, a generator converted to a list, or an optimized library, as long as the result, order, return type, and error rules remain intact.

Conversely, if callers read local variables, rely on unpromised ordering details, or directly mutate internal structures, internal changes easily break many places. **Information hiding is precisely about preventing unnecessary dependencies from forming.**

## 4. From Duplicated Code to a Meaningful Function

### 4.1. Identifying Common Work

Suppose a program needs to sum **positive** numbers in multiple lists:

~~~python
data_a = [3, -1, 5]
data_b = [-2, 7, 0, 4]

total_a = 0
for number in data_a:
    if number > 0:
        total_a += number

total_b = 0
for number in data_b:
    if number > 0:
        total_b += number
~~~

Both loops share a **clear business policy**: sum elements greater than 0. Copying code increases risk when rules change: one place might change the condition to `>= 0` while another keeps the old one; or one place adds type handling that another lacks.

### 4.2. Naming the Operation and Parameterizing What Varies

~~~python
def sum_positive(numbers: list[int]) -> int:
    """Return the sum of integers greater than 0, leaving input unchanged."""
    total = 0
    for number in numbers:
        if number > 0:
            total += number
    return total


assert sum_positive([3, -1, 5]) == 8
assert sum_positive([-2, 7, 0, 4]) == 11
assert sum_positive([]) == 0
assert sum_positive([-5, -1]) == 0
~~~

The new function has **a named responsibility**, accepts the data to process, and returns the result. Callers do not need to manage `total_a`, `total_b`, or know loop details:

~~~python
totals = [
    sum_positive([3, -1, 5]),
    sum_positive([-2, 7, 0, 4]),
]
assert totals == [8, 11]
~~~

### 4.3. When Is Extracting a Function Reasonable?

Good signals for extracting a function include:

- A group of steps has **independent meaning** and can be named clearly.
- Logic is used in multiple places and should have **a single source of truth**.
- Part of the code needs **independent testing** or has many edge cases.
- The implementation is likely to change while the **usage contract** should remain stable.
- A block of code mixes **multiple abstraction levels**, obscuring the main workflow.

However, short line counts do not automatically create quality. A chain of `step1()`, `step2()`, `do_it()` merely moves code elsewhere without clarifying meaning, constraints, or responsibility.

### 4.4. A Function Need Not Have Only One Statement

"Single responsibility" in design does not mean every function must do only **one CPU operation**. A `parse_user_record` function may need to validate multiple fields, normalize them, and construct an object; all of these still belong to **one responsibility** if they serve the same meaningful outcome and share the same reason to change.

Conversely, a `handle_everything` function that reads data, calculates taxes, sends emails, writes to the DB, formats UI, and opens network connections has many reasons to change. It is hard to test and prone to unintended side effects. **Boundaries are based on meaning and contracts**, not line counts.

## 5. Top-Down Decomposition: An Order Checkout Flow

### 5.1. Start in the Problem's Domain Language

Suppose we need to compute the **checkout total after a percentage discount**, excluding taxes, shipping, or special promotion rules. An item has a **unit price in the smallest currency unit (cents)** and a **positive integer quantity**. The discount percentage is an integer from 0 to 100; the discount amount is **rounded down to cents**. This is an illustrative model, not a universal payment rule.

At a high level, we can state:

~~~text
calculate_checkout_total(lines, discount_percent):
    validate and normalize line items
    compute subtotal
    compute discount amount
    return checkout total
~~~

Readers can understand the workflow without knowing the multiplications, additions, or rounding. Describing **steps at the same abstraction level** helps find the right function boundaries.

### 5.2. Named Data Models

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class LineItem:
    unit_price_cents: int
    quantity: int


def validate_line(item: LineItem) -> None:
    if type(item.unit_price_cents) is not int or item.unit_price_cents < 0:
        raise ValueError("Unit price must be a non-negative integer")
    if type(item.quantity) is not int or item.quantity <= 0:
        raise ValueError("Quantity must be a positive integer")
~~~

The `LineItem` type gives **names to two concepts** instead of passing pairs of numbers whose positions are easy to mix up. `frozen=True` restricts attribute reassignment on the object after creation in ordinary usage; it **does not automatically enforce preconditions**, so `validate_line` is still needed. Nor is it an absolute security mechanism or an immutability guarantee for every nested attribute type.

### 5.3. Separating Computations by Responsibility

~~~python
def subtotal_cents(items: list[LineItem]) -> int:
    for item in items:
        validate_line(item)
    return sum(item.unit_price_cents * item.quantity for item in items)


def percentage_discount_cents(subtotal: int, percent: int) -> int:
    if type(subtotal) is not int or subtotal < 0:
        raise ValueError("Subtotal must be a non-negative integer")
    if type(percent) is not int or not (0 <= percent <= 100):
        raise ValueError("Discount percent must be an integer in [0,100]")

    # Round down to cents according to the problem rule.
    return subtotal * percent // 100


def calculate_checkout_total(
    items: list[LineItem], discount_percent: int
) -> int:
    subtotal = subtotal_cents(items)
    discount = percentage_discount_cents(subtotal, discount_percent)
    return subtotal - discount


cart = [
    LineItem(unit_price_cents=2500, quantity=2),
    LineItem(unit_price_cents=750, quantity=1),
]

assert subtotal_cents(cart) == 5750
assert percentage_discount_cents(5750, 10) == 575
assert calculate_checkout_total(cart, 10) == 5175
assert calculate_checkout_total([], 0) == 0
~~~

The contract and processing are divided into three operations:

| Function | What the caller needs to know | Details free to change behind the scenes |
| --- | --- | --- |
| `subtotal_cents` | Returns sum of unit price × quantity; invalid data is rejected | Using loop, `sum`, batch calculation |
| `percentage_discount_cents` | Computes integer-percentage discount rounded down | How integer multiplication/division is implemented |
| `calculate_checkout_total` | Returns subtotal minus discount per the two functions above | How the processing steps are orchestrated |

This example uses **integer cents** to avoid introducing binary `float` precision errors into simple money calculations. In a real product, currency, taxes, refunds, rounding policies, and very large values must also be specified; an illustrative contract should not be stretched blindly to all transactions.

### 5.4. Making the Dependency Flow Explicit

~~~mermaid
flowchart TD
    A["calculate_checkout_total(items, percent)"] --> B["subtotal_cents(items)"]
    B --> C["validate_line(item)"]
    A --> D["percentage_discount_cents(subtotal, percent)"]
    B --> E["Sum of cents across lines"]
    D --> F["Discount per rounding rule"]
    E --> G["Checkout total"]
    F --> G
~~~

**Information hiding** does not mean eliminating all dependencies. `calculate_checkout_total` depends on the **contracts** of `subtotal_cents` and `percentage_discount_cents`; those dependencies are **necessary and intentional**. What should be avoided is having the higher-level function know temporary variable names, traversal mechanics, cache tables, or internal structures it does not need to use.

### 5.5. When Rules Change, Change in the Right Place

If the product changes the discount policy from "round down" to "round half up", the **contract and tests** of `percentage_discount_cents` must be updated before changing the implementation. Changing the internal expression while leaving documentation saying "round down" is a **public semantic change**, not merely an implementation detail change.

Conversely, replacing `sum` with a `for` loop in `subtotal_cents`, with the same data domain and identical results, is generally an **internal implementation** change. Callers do not need to be modified.

## 6. Parameters, Return Values, and State: Designing Clear Boundaries

### 6.1. Parameters vs. Arguments

In:

~~~python
def repeat_text(text: str, times: int) -> str:
    if times < 0:
        raise ValueError("times must be non-negative")
    return text * times


result = repeat_text("CS", 3)
assert result == "CSCSCS"
~~~

`text` and `times` are **parameters** in the function definition; `"CS"` and `3` are **arguments** at the call site. The function receives needed data via parameters instead of reading a fixed-name variable somewhere else in the program.

Passing dependencies via parameters allows a function to be reused across inputs, tested easily, and less coupled to calling context. However, you should not dump every system factor into an unstructured list of twenty parameters; when parameters belong to a single concept, encapsulate them in an appropriate data type.

### 6.2. Local Variables and Visibility Scope

~~~python
def rectangle_area(width: int, height: int) -> int:
    area = width * height
    return area


assert rectangle_area(3, 4) == 12
~~~

`area` is a **local variable** inside the function call. The caller receives the **return value** and should not depend on the name `area` or whether the function uses a temporary variable. Changing it to `return width * height` preserves the result contract.

Variable scoping helps reduce name collisions and avoid accidentally modifying another component's state. However, a local variable can hold a **reference to a shared object**, so "local variable" does not guarantee "data visible only to this function."

### 6.3. References and Mutable Objects

In Python, a function receives a reference to the passed object. If the object is a `list`, in-place modifications can be observed by the caller:

~~~python
def append_marker_in_place(items: list[str]) -> None:
    items.append("DONE")


def with_marker_copy(items: list[str]) -> list[str]:
    return [*items, "DONE"]


names = ["A", "B"]
append_marker_in_place(names)
assert names == ["A", "B", "DONE"]

more_names = with_marker_copy(names)
assert names == ["A", "B", "DONE"]
assert more_names == ["A", "B", "DONE", "DONE"]
~~~

**Two different contracts**:

- `append_marker_in_place`: mutates the passed-in list itself and does not return a new list.
- `with_marker_copy`: creates a new list without modifying the input list.

Function names, documentation, and tests must reflect this difference. There is no rule saying "functions must always avoid mutating data": in-place sorting algorithms and update operations can be well-designed. However, mutating shared data must be **intentional**, not surprising.

### 6.4. Mutable Default Argument Trap in Python

A classic bug:

~~~python
# AVOID if you want a fresh list on every call:
def bad_collect(value, bucket=[]):
    bucket.append(value)
    return bucket


first = bad_collect(1)
second = bad_collect(2)
assert first is second
assert second == [1, 2]
~~~

The default list object is created when the **function is defined**, not recreated per call. Thus calls that omit `bucket` share the same list, causing state to persist **beyond the scope of a single call**.

How to write it if each call should get a fresh list:

~~~python
def collect(value, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(value)
    return bucket


assert collect(1) == [1]
assert collect(2) == [2]
~~~

This is not a universal rule across all languages; it is a characteristic of **how Python evaluates default arguments**. With immutable types like integers and strings, default arguments typically do not cause this mutable-sharing bug, though function logic still matters.

### 6.5. Return Types and Clarity

A function can return multiple values via a tuple, or a named type:

~~~python
from typing import NamedTuple


class Stats(NamedTuple):
    minimum: int
    maximum: int
    count: int


def stats_nonempty(values: list[int]) -> Stats:
    if not values:
        raise ValueError("At least one element is required")
    return Stats(min(values), max(values), len(values))


summary = stats_nonempty([4, 1, 8])
assert summary.minimum == 1
assert summary.maximum == 8
assert summary.count == 3
~~~

Field names help callers avoid confusing `result[0]` with `result[1]`. For public interfaces, a structured result type is usually easier to extend, document, and test than a positional tuple with hard-to-remember slots. However, changing the return type of an existing API can break callers; distinguish **initial design** from **post-release changes**.

## 7. Hiding State Details Behind a Controlled Interface

### 7.1. Prevent Callers from Depending Directly on Internal Representation

Suppose a system stores inventory quantities. If it exposes a mutable list or dictionary for anyone to edit freely, it is hard to preserve the invariant "non-negative quantity."

The design can use **an object with named operations** instead of letting callers assign state variables directly:

~~~python
class Stock:
    def __init__(self, initial_quantity: int):
        self._check_positive_or_zero(initial_quantity)
        self._quantity = initial_quantity

    @staticmethod
    def _check_positive_or_zero(value: int) -> None:
        if type(value) is not int or value < 0:
            raise ValueError("Quantity must be a non-negative integer")

    @property
    def quantity(self) -> int:
        return self._quantity

    def add(self, amount: int) -> None:
        self._check_positive_or_zero(amount)
        self._quantity += amount

    def take(self, amount: int) -> bool:
        self._check_positive_or_zero(amount)
        if amount > self._quantity:
            return False
        self._quantity -= amount
        return True


stock = Stock(5)
assert stock.quantity == 5
assert stock.take(3) is True
assert stock.quantity == 2
assert stock.take(9) is False
assert stock.quantity == 2
stock.add(4)
assert stock.quantity == 6
~~~

Callers use `add`, `take`, and the read property `quantity` without needing to know whether the quantity is stored in `_quantity`, in a DB record, or computed from multiple events. The invariant **`quantity >= 0`** is maintained if all updates go through the validated API, use valid input types, and no mutations occur outside those operations.

### 7.2. Representation Invariants and Encapsulation

A **representation invariant** is a condition that must always hold for an object's internal state after public operations complete. For `Stock`:

\[
I:\quad \texttt{quantity}\in\mathbb{Z}
\ \land\ \texttt{quantity}\ge0.
\]

**Initialization:** the constructor rejects negative quantities and non-integers. **Preservation:** `add` only adds non-negative values; `take` only subtracts when sufficient quantity remains. **Conclusion:** callers can use the API expecting `quantity` to remain non-negative when operations complete normally.

If callers can modify `_quantity` by bypassing the interface, the argument that "all changes go through the API" no longer holds. In Python, a leading underscore is a **convention for internal attributes**, not a security wall or hard `private` mechanism.

### 7.3. Information Hiding Is Not Security

An API that does not expose `_quantity` helps **reduce coupling to how state is stored**, but it does not stop an attacker from modifying data outside the rules if they can execute code in the same process or access the database directly.

To protect data, a system also needs **authentication, authorization, DB constraints, transactions, process isolation, and access controls at appropriate layers**. **Information hiding is a software design principle; access control is a permission enforcement measure.** They can complement each other, but they are not equivalent.

### 7.4. Do Not Use Single-Threaded Examples to Claim Concurrency Safety

`Stock.take` illustrates an invariant under **a single sequential thread of execution**. If multiple processes/threads concurrently read and update the quantity, a check-then-subtract sequence may not be atomic under concurrency. Real systems require mutexes, conditional update transactions, isolation levels, and appropriate consistency mechanisms.

You cannot conclude a design prevents overselling inventory merely because `_quantity` is hidden. **Abstraction clarifies operation boundaries, but atomicity must be guaranteed separately.**

### 7.5. Hiding Storage for Easier Change

Today `Stock` keeps an integer in RAM. Tomorrow it might use a persistent data store. If callers depend only on `take(amount)` and `quantity`, we have a chance to swap the **storage mechanism** with minimal impact on other code.

However, replacing local memory with a database introduces **latency, connection errors, transactions, and potential failure modes**. If the new version can fail over the network, the contract may need to expand to describe those errors. Do not claim to "hide all differences" when those differences **affect observable behavior**.

## 8. Functions in Modules: Setting Boundaries Beyond One File

### 8.1. What Is a Module?

A **module** is typically an organizational unit for code, names, interfaces, and dependencies. In Python, a `.py` file is usually a module; in other languages, a module may be a package, namespace, library, or compilation unit with its own import/export rules.

If a program has distinct responsibility groups such as **pricing rules**, **data storage**, and **user interface**, separating them into modules helps:

- Group related functions in one place.
- Publish a **public API** set of names.
- Keep implementation helpers internal.
- Test parts independently and track dependencies.
- Change implementations without editing the entire project as long as contracts remain compatible.

### 8.2. Illustration with Two Python Modules

Suppose these are the contents of **two separate files** in an example project structure, not files required to be created for this lesson:

~~~python
# File: pricing.py

def discount_amount(subtotal_cents: int, percent: int) -> int:
    """Public: return discount cents, rounded down."""
    _validate_discount(subtotal_cents, percent)
    return subtotal_cents * percent // 100


def _validate_discount(subtotal: int, percent: int) -> None:
    """Internal helper by Python convention."""
    if type(subtotal) is not int or subtotal < 0:
        raise ValueError("Invalid subtotal")
    if type(percent) is not int or not (0 <= percent <= 100):
        raise ValueError("Invalid percent")
~~~

~~~python
# File: app.py
from pricing import discount_amount


def checkout(subtotal_cents: int, percent: int) -> int:
    return subtotal_cents - discount_amount(subtotal_cents, percent)


if __name__ == "__main__":
    print(checkout(2500, 10))  # 2250
~~~

In `app.py`, the code relies only on the public function `discount_amount` and does not call `_validate_discount`. If the internal validation or calculation changes while preserving the contract, `app.py` may not need any modification.

**The `_` prefix in Python is a convention** for internal names; technically, callers can still import the helper directly. Boundary stability depends on **API design and usage discipline**, not solely on a character in a name.

### 8.3. Imports Execute Top-Level Code

When importing a Python module, top-level statements in the module may execute during loading (subject to the runtime's module cache within the same process). Therefore, avoid placing heavy or unintended side effects in import-time initialization:

~~~python
# Avoid doing this merely because the module was imported:
# request_payment()
# delete_old_files()
# start_background_server()
~~~

Operations with significant effects should be placed inside **named functions called at an appropriate coordination point**, or a specified startup sequence. The `if __name__ == "__main__":` guard separates running a file as the main program from importing it as a module in Python.

### 8.4. Unidirectional Dependencies Aid Replaceability

A simple system might have the following dependency direction:

~~~mermaid
flowchart TD
    A["Application / API"] --> B["Business rules"]
    A --> C["I/O orchestration layer"]
    C --> D["Database adapter"]
    B --> E["Computation functions and data types"]
~~~

If the pure computation layer directly imports the application to read configuration while the application imports it to compute results, a **circular dependency** can arise that is hard to initialize, test, and maintain.

A useful rule of thumb is that abstraction layers **should not depend on unnecessary details of other layers**. However, not every multi-layer diagram is beneficial: in a small application, splitting into dozens of modules just to add meaningless pass-through layers can make code harder to follow.

### 8.5. Expose Just Enough

The more names and mutable state a module exposes publicly, the more chances other parts have to depend on details you later want to change. **A public API should be small and consistent**, yet informative enough to be used properly:

| Should be public | Can stay internal |
| --- | --- |
| Functions carrying business meaning | Loops, helpers serving only the algorithm |
| Types and data structures callers need | Temporary caches, intermediate indices |
| Input constraints and observable errors | How processing branches are structured |
| Ordering, precision, and side-effect guarantees | Optimizations that do not alter semantics |
| Costs/limits significant to callers | Storage structures unless promised in API |

**Hiding does not mean writing less documentation.** The smaller the interface, the clearer the chosen public information — preconditions, postconditions, types, errors, consistency — needs to be.

## 9. Pure Functions, Determinism, and the I/O Boundary

### 9.1. What Is a Pure Function?

A **pure function** has two core properties in the model considered here:

1. **Same input arguments, same result**, without depending on hidden mutable state.
2. **No observable side effects** beyond the return value.

For example:

~~~python
def area_rectangle(width: int, height: int) -> int:
    if width < 0 or height < 0:
        raise ValueError("Dimensions must be non-negative")
    return width * height


assert area_rectangle(3, 5) == 15
assert area_rectangle(3, 5) == 15
~~~

This function computes its result from its parameters and modifies no external state within the defined integer domain. Writing it this way enables **local reasoning**: there is no need to check a global variable that might change between two calls.

### 9.2. A Function That Looks Simple but Has a Hidden Dependency

~~~python
from datetime import date


def is_past_due_hidden(due_date: date) -> bool:
    return due_date < date.today()
~~~

The result of `is_past_due_hidden(d)` may differ tomorrow, even with the same `due_date` argument. This does not make the function useless, but the current time is **a dependency** not visible on the function's interface.

To make the logic easy to test:

~~~python
from datetime import date


def is_past_due(due_date: date, today: date) -> bool:
    return due_date < today


assert is_past_due(date(2026, 1, 1), date(2026, 1, 2))
assert not is_past_due(date(2026, 1, 2), date(2026, 1, 2))


def check_past_due_now(due_date: date) -> bool:
    return is_past_due(due_date, date.today())
~~~

`is_past_due` is the **pure logic**; `check_past_due_now` performs **reading the system clock** at the outer boundary. If the application cares about time zones, business calendars, or timestamps instead of dates, the contract must add the corresponding policy; do not assume "today" is a single universal concept in all systems.

### 9.3. Functional Core, Imperative Shell

A useful organizational pattern is:

- **Functional core:** functions that receive data, compute, and return data without performing I/O.
- **Imperative shell:** the layer reading files, handling HTTP, fetching from DB, reading the clock, writing results, or emitting events.

~~~mermaid
flowchart TD
    A["HTTP/file/DB: fetch data"] --> B["Normalize input"]
    B --> C["Pure business functions"]
    C --> D["Build result data"]
    D --> E["Write DB / return HTTP / print report"]
~~~

The goal is not "every program must be pure." A useful service must interact with the outside world. The goal is to **place computation in an area with clear contracts and easy testing**, while performing necessary side effects **in a controlled manner**.

### 9.4. Dependency Injection: Turning Dependencies into Inputs

**Dependency injection** means supplying a component's dependencies from the outside rather than letting it construct or look them up hard-coded internally. With functions, sometimes passing **a callable** suffices.

~~~python
from collections.abc import Callable


def sum_external_values(fetch: Callable[[], list[int]]) -> int:
    values = fetch()
    return sum(values)


def fake_fetch() -> list[int]:
    return [4, -1, 7]


assert sum_external_values(fake_fetch) == 10
~~~

In tests, `fake_fetch` replaces file/DB reads. In the real application, `fetch` can be a database query function with the same contract. The author of `sum_external_values` does not need to know connection strings or SQL statements; the dependency **is declared in the parameter**, making testing straightforward.

However, dependency injection **does not automatically make a function pure**: `fetch()` can still perform I/O, fail, or return changing data. To reason purely about addition, extract `sum_values(values)` taking already-provided data.

### 9.5. When Is an Abstraction Layer Unnecessary?

In small programs, passing a function or an explicit object is enough; creating multiple interfaces and adapters just to call `a+b` can add needless complexity. Choose the abstraction level based on **dependencies that genuinely need to be swapped, tested, or kept stable**, not from a desire to apply every design pattern.

## 10. Designing Error Behavior: Hide Processing Details, Make Important Errors Clear

### 10.1. Distinguishing Valid Results from Errors

Suppose a function searches for the first occurrence index of a value:

~~~python
def first_index(values: list[int], target: int) -> int | None:
    for i, value in enumerate(values):
        if value == target:
            return i
    return None


assert first_index([5, 3, 5], 5) == 0
assert first_index([5, 3, 5], 9) is None
~~~

`0` is a **valid result**: the element was found at the first position. In Python:

~~~python
answer = first_index([5, 3, 5], 5)
assert answer is not None  # Correct.
assert not bool(answer)     # 0 is falsy, but does not mean "not found".
~~~

Therefore `None` is used to signal **no result**, rather than relying on truthiness checks. Another API might choose `-1`, `Option`, or a `Result` type, but it must specify clearly so it is not confused with the actual value domain.

### 10.2. Report Errors Instead of Silently Fixing or Swallowing Them

Example parsing a non-negative integer from a string:

~~~python
def parse_nonnegative_integer(text: str) -> int:
    if not isinstance(text, str):
        raise TypeError("String required")

    normalized = text.strip()
    if not normalized:
        raise ValueError("Cannot be empty")

    try:
        result = int(normalized, 10)
    except ValueError as exc:
        raise ValueError("String does not represent a decimal integer") from exc

    if result < 0:
        raise ValueError("Value must be non-negative")
    return result


assert parse_nonnegative_integer(" 42 ") == 42
assert parse_nonnegative_integer("0") == 0
~~~

The contract here uses **Python's `int(text,10)` parsing rules** (with the string forms the runtime accepts), strips leading/trailing whitespace, and rejects negative numbers. If the application requires **ASCII digits 0–9 only** or forbids a `+` sign, it must specify and validate additionally; the name `parse_nonnegative_integer` alone does not convey every input rule.

Avoid writing:

~~~python
def bad_parse(text: str) -> int:
    try:
        return int(text)
    except Exception:
        return 0  # Wrong: invalid input disguised as a valid 0.
~~~

If callers use the result to compute prices, enforce limits, or record quantities, treating every error as 0 can cause serious discrepancies. A **well-abstracted function does not hide errors that matter to the caller**.

### 10.3. Do Not Catch and Ignore All Exceptions

~~~python
# Dangerous pattern:
# try:
#     save_order(order)
# except Exception:
#     pass
~~~

In reality, `save_order` can fail due to network issues, constraint checks, full disk, or programming bugs. Swallowing every error and continuing as if saving succeeded violates the **business postcondition**. Depending on the specification, you may need **bounded retries**, structured error returns, proper logging, or transaction rollback.

If translating an infrastructure exception into a named business error, **preserve necessary context** while avoiding leaking sensitive information in messages returned to clients.

### 10.4. Errors as Part of the Public API

A useful interface might state:

> `lookup_user(user_id)` returns `User` if found, `None` if the ID is valid but no user exists, raises `InvalidIdError` if the ID format is invalid, and raises `StorageUnavailableError` when the data store is unresponsive.

Users do not need to know which SQL query the system runs, but they **must distinguish missing data from inability to query data**. Otherwise, the program could mistake "DB is down" for "user does not exist."

### 10.5. Contracts Can Include Termination and Resource Limits

A recursive function on a graph with cycles may run forever if it does not track visited vertices; a function processing large files may exhaust RAM if it reads everything at once instead of streaming. "Hiding implementation" cannot be an excuse to ignore critical limits.

For APIs serving network queries, limits on **timeouts**, **maximum records**, **payload size**, **retries**, and **cancellation** can be essential parts of the contract. Callers need to know when a call **may block** or **may fail** to design the rest safely.

## 11. Data Types and Testable Function Interfaces

### 11.1. Type Hints Help Describe Value Domains

In Python:

~~~python
def find_nonnegative(values: list[int]) -> list[int]:
    return [x for x in values if x >= 0]


assert find_nonnegative([-1, 0, 2]) == [0, 2]
~~~

Type hints like `list[int]` help readers, IDEs, and static analyzers, but Python does not automatically validate all input elements at runtime. A call passing `["a", "b"]` can still enter the function body and fail when comparing with 0.

Therefore, when receiving data from files, HTTP, or databases, **validation at trust boundaries** is necessary rather than treating type hints as proof of valid inputs.

### 11.2. Return Types Clarify Non-Existent Results

`int | None` suggests the function can return an integer or no result. However, this type **does not tell the whole story**: does `None` mean "not found," "unprocessed," "unauthorized," or "service error"? When multiple states exist, consider a tagged result type:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class LookupFound:
    value: str


@dataclass(frozen=True)
class LookupMissing:
    reason: str = "not_found"


LookupResult = LookupFound | LookupMissing


def local_lookup(data: dict[str, str], key: str) -> LookupResult:
    if key in data:
        return LookupFound(data[key])
    return LookupMissing()


outcome = local_lookup({"a": "Alice"}, "a")
assert isinstance(outcome, LookupFound)
assert outcome.value == "Alice"
~~~

The two result types provide clearer **semantic tags** than a special sentinel value. If adding a connection error state, you can add a corresponding type or raise an exception per project conventions. Switching an existing API from returning `None` to a new type union is a **contract change** requiring inspection of callers and tests.

### 11.3. Generalizing with Type Parameters When There Is a Common Pattern

A function that "finds the first element matching a condition" can work across many element types:

~~~python
from collections.abc import Callable, Iterable
from typing import TypeVar

T = TypeVar("T")


def first_matching(
    values: Iterable[T],
    predicate: Callable[[T], bool]
) -> T | None:
    for value in values:
        if predicate(value):
            return value
    return None


assert first_matching([3, 8, 11], lambda x: x > 5) == 8
assert first_matching(["a", "bb"], lambda s: len(s) == 3) is None
~~~

Here, `first_matching` abstracts the **iteration and stop-on-match mechanism**, while `predicate` represents the **variable condition**. For data that might legitimately contain `None`, using `None` as the not-found signal becomes ambiguous. When all T including `None` must be supported, use a **dedicated sentinel** or a tagged result type.

Not every algorithm needs to be made generic. Over-generalization can make contracts hard to read, require many callbacks, and obscure the original problem. Only generalize parts that are **genuinely common and stable**.

### 11.4. Interfaces in Statically Typed Languages

In TypeScript, Java, C#, or C++, function interfaces can be checked by a stronger static type system than Python's default type hints. For example in TypeScript:

~~~typescript
type PriceLine = {
  unitPriceCents: number;
  quantity: number;
};

function lineTotal(line: PriceLine): number {
  return line.unitPriceCents * line.quantity;
}

const total = lineTotal({ unitPriceCents: 2500, quantity: 2 });
// total = 5000
~~~

TypeScript checks structural types during development, yet types **do not automatically validate at runtime** JSON arriving over the network. Furthermore, `number` in JavaScript/TypeScript uses standard floating-point numbers, so for exact per-unit monetary calculations with large values and many operations, safe integer ranges, rounding rules, and appropriate representations must be considered.

**Data types are one layer of a contract, not a replacement for the entire contract.** Rules like "positive quantity," "user is authorized," or "data must be sorted" often require validation, finer-grained types, or separate proofs.

### 11.5. Naming with Units to Prevent Bugs

`total`, `amount`, and `time` are ambiguous names if they do not state **units**. By contrast, `price_cents`, `timeout_seconds`, and `distance_meters` give callers much clearer information.

In large APIs, you can define **distinct types for units of measurement** instead of raw `int`/`float`, reducing the chance of mixing up cents and dollars, or seconds and milliseconds. This is a meaningful form of abstraction: a type naming a concept and its validity rules.

## 12. Changing Implementation Without Breaking the Contract

### 12.1. What Counts as an Internal Change?

Suppose the public API is:

~~~python
def contains_value(values: list[int], target: int) -> bool:
    return target in values
~~~

Contract: accepts a list of integers and an integer, returns `True` if an element equals `target`, without mutating the input list.

Another version could use a manual loop:

~~~python
def contains_value_loop(values: list[int], target: int) -> bool:
    for value in values:
        if value == target:
            return True
    return False
~~~

Both approaches produce the same result, the same not-found case, and the same non-mutating behavior in the model. Replacing one with the other while keeping **external** promises intact is an example of changing **implementation details**.

### 12.2. Changes That Look Small but Actually Break the Contract

Suppose the new version:

- Only checks the first 100 elements to run faster.
- Sorts `values` in place before searching.
- Returns an index instead of a boolean.
- Returns `True` when data cannot be read.
- Switches comparison from **case-sensitive** to **case-insensitive** without notice.

These changes affect **behavior observable by the caller**. Do not call them "just a refactor" if the prior specification did not permit them.

### 12.3. Backward Compatibility Has Multiple Levels

| Level | Example | Risk |
| --- | --- | --- |
| Syntactic compatibility | Name, parameters, and return type stay unchanged | Does not guarantee identical semantics |
| Semantic compatibility | Same results, errors, and side effects per contract | Requires tests and reasoning |
| Performance compatibility | Does not degrade key latency or RAM guarantees | Changing algorithms can increase latency |
| Data compatibility | Same schema, units, formats, committed ordering | Changing representation can lose data |
| Operational compatibility | Same config, permissions, connections, resource needs | Swapping backend may require new infrastructure |

Sometimes the technical signature does not change, yet the new system makes a network call that can time out while the old one read from RAM. In an application with strict deadlines or offline needs, that is a **significant change for callers**. Information hiding succeeds only when **material commitments are preserved**.

### 12.4. API Versioning and Controlled Evolution

When a contract must change, you can:

1. Add a new API with a clear name/type alongside the old one.
2. Announce changes, constraints, and migration paths.
3. Write regression tests for preserved behavior.
4. Remove the old version after a transition period per project policy.

Versioning schemes (such as *semantic versioning*) only help when a project **defines what its public API actually is**. Bumping a version number does not automatically make a breaking change safe for existing consumers.

### 12.5. Information Hiding Is a Two-Sided Architectural Commitment

The **designer** must keep the interface stable within committed bounds and avoid leaking internal implementation details unnecessarily. The **consumer** must avoid depending on unpromised details: internal helper names, unguaranteed traversal orders, cache keys, or speeds tied to one specific implementation.

When both sides respect that boundary, changes to computation, storage, and optimization can happen with **fewer cascading edits**. That is the practical payoff of abstraction and information hiding for software maintenance.

## 13. Abstraction Has a Cost: Do Not Let Interfaces Hide Complexity

### 13.1. A Short Function Does Not Mean Cheap Execution

Consider:

~~~python
def sorted_copy(values: list[int]) -> list[int]:
    return sorted(values)
~~~

The function body is only **one line**, yet `sorted` has to sort the elements. For general comparison-based sorting of n elements under the standard model, complexity can be **\(O(n\log n)\)** and requires memory for the copy/temporary structures. Renaming the operation `sorted_copy` does not make the work disappear.

Conversely, a longer function computing a fixed expression from three arguments can still be \(O(1)\). **Counting lines of code or function calls is not complexity analysis.**

### 13.2. Call Overhead vs. Maintainability Benefits

A function call can involve:

- Preparing arguments and an execution frame.
- Type checking or conversion at the boundary.
- Executing the function body and returning a value.
- Allocating the result or temporary data.
- Logging, timing, or permission checks if required by the contract.

A compiler or runtime may **inline** a function, reducing call overhead where appropriate. That is a **tooling optimization**, not a reason to skip API contracts. For ordinary code, function clarity often outweighs a few calls; in hot loops processing billions of items, measure performance after getting the design right.

### 13.3. Total Cost Across Layers

Suppose `process_request` calls `load_records`, `filter_records`, and then `save_result`. A simple model:

\[
T_{\mathrm{request}}
=T_{\mathrm{load}}
+T_{\mathrm{filter}}
+T_{\mathrm{save}}
+T_{\mathrm{overhead}}.
\]

If `filter_records` scans n elements once, CPU work may be \(O(n)\), but `load_records` reading n rows from network or disk may dominate **wall-clock time**. If `save_result` calls the database **once per record**, the number of round trips can be O(n), incurring heavy I/O cost.

When optimizing:

1. **Measure at real boundaries** to identify bottlenecks.
2. Preserve input/output contracts and correctness.
3. Change internal algorithms/data structures, or reduce I/O via batching/indexing where appropriate.
4. Re-verify side effects, ordering, and error cases.

A clear API allows internal replacement; however, if the interface forces per-record DB calls, that boundary **may need redesign** to support batching. That is an intentional contract change, not purely an internal optimization.

### 13.4. Abstraction Also Affects Memory

A function may return a **new list** to avoid side effects:

~~~python
def doubled_copy(values: list[int]) -> list[int]:
    return [x * 2 for x in values]
~~~

This is easy to reason about because it does not mutate the input list, but it requires **\(O(n)\)** memory for the result list plus element objects. If the data is huge and callers only iterate once, a generator can be used:

~~~python
from collections.abc import Iterable, Iterator


def doubled_stream(values: Iterable[int]) -> Iterator[int]:
    for x in values:
        yield x * 2


assert list(doubled_stream([1, 2, 3])) == [2, 4, 6]
~~~

The generator preserves execution state and computes lazily on iteration. However, **the contract changes**: the result is not a list, may be single-pass if the source is single-pass, and processing errors may surface **during iteration** rather than when the generator is created. Therefore, switching from a list to a generator is not always a completely transparent refactor.

### 13.5. Caching/Memoization Changes Context

For a **pure function** whose inputs are hashable keys and whose results do not change over time, memoization can eliminate repeated computation:

~~~python
from functools import lru_cache


@lru_cache(maxsize=128)
def fibonacci(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)
~~~

As long as the cache holds the needed states and n does not exceed the recursion limit, memoization avoids recomputing overlapping subproblems. In return, the cache uses extra **memory** and applies an eviction policy. For large n, recursive calls can still hit the stack limit even though memoization reduces total work.

If a function depends on **time, user permissions, or DB state** not included in the cache key/version, caching can return **stale or invalid results**. A good interface does not hide **data freshness** assumptions that callers need to know.

### 13.6. Complexity Belongs in the Contract When Feasibility Depends on It

Many APIs do not promise exact timings, yet some systems have strict limits on n, deadlines, or memory budgets. For instance, an optimization solver might take exponential time on large inputs; hiding it behind `optimize()` does not make it suitable for a 2-second HTTP request timeout.

If a method can run very long, consume heavy RAM, or block on I/O, document **limits, timeout behavior, cancellation, and intended scope**. Hiding implementation details must not become **hiding operational risks**.

## 14. Testing by Contract Instead of Coupling to Implementation Details

### 14.1. Unit Tests Should Ask "Did It Keep Its Promise?"

For `sum_positive`:

~~~python
def test_sum_positive() -> None:
    assert sum_positive([]) == 0
    assert sum_positive([-7, -1]) == 0
    assert sum_positive([0, 3, -2, 5]) == 8
    assert sum_positive([1, 2, 3]) == 6

    original = [4, -1, 2]
    assert sum_positive(original) == 6
    assert original == [4, -1, 2]  # Does not mutate input.
~~~

These checks rely on **output semantics and side effects**. They do not assume the function uses a specific `for` loop. If we later rewrite it as `sum(x for x in numbers if x > 0)`, the tests remain valid.

### 14.2. Testing Layers Should Complement Each Other

| Test type | Primary question | Example |
| --- | --- | --- |
| **Unit test** | Does a function uphold its contract? | `percentage_discount_cents` rounds accurately |
| **Property-based test** | Do general invariants hold across many inputs? | Sum of positives is non-negative |
| **Integration test** | Do combined components interact properly? | Load order, compute price, write DB |
| **Contract test** | Does an adapter fulfill the published interface? | Real and fake stores share error rules |
| **Regression test** | Did code changes break existing behavior? | Previously fixed bug does not recur |
| **Performance test** | Do time/RAM/I/O meet thresholds? | 100,000-row batch within resource limits |

**Unit tests do not replace integration tests**: a fake DB returning expected data does not prove the real SQL query is right or that a transaction committed. Conversely, integration tests are usually slower and harder to isolate failures in.

### 14.3. Test Doubles Must Accurately Model the Contract

Dependency injection lets a fake adapter substitute for a real one:

~~~python
from collections.abc import Callable


def count_positive_from(fetch: Callable[[], list[int]]) -> int:
    values = fetch()
    return sum(1 for x in values if x > 0)


def fake_fetch() -> list[int]:
    return [-2, 0, 3, 9]


assert count_positive_from(fake_fetch) == 2
~~~

However, an overly "friendly" fake might **never raise network errors**, never return empty data, or never produce duplicates like a real source. Therefore, when testing I/O-dependent components, include **error cases**, **timeouts**, **not-found cases**, and **integration tests** against appropriate infrastructure.

### 14.4. Property Testing Helps Catch Bugs Missed by Single Examples

For `sum_positive` on integer lists, properties include:

\[
\operatorname{sumPositive}(a\mathbin{+\!\!+}b)
=\operatorname{sumPositive}(a)
+\operatorname{sumPositive}(b),
\]

where \(+\!\!+\) is **sequence concatenation**, not element-wise addition. And:

\[
\operatorname{sumPositive}(a)\ge0.
\]

We can generate many small lists to check both properties:

~~~python
from itertools import product


for n in range(5):
    for values in product((-2, -1, 0, 1, 2), repeat=n):
        a = list(values)
        assert sum_positive(a) >= 0
        assert sum_positive(a + [3, -7]) == sum_positive(a) + 3
~~~

Exhaustively testing a small domain is effective for finding counterexamples; however, **empirical testing does not prove** correctness for all lengths and all integers. A general proof requires reasoning from properties of addition and the filter condition.

### 14.5. Tests Should Not Rely on Internal Helpers Outside the Contract

Suppose a public function calls `_normalize`. If a test asserts that the helper has three statements or calls `str.strip` once, a harmless implementation change breaks the test. That **erodes the benefit of information hiding**.

Prefer testing **values, exceptions, side effects, and promised properties**. For complex algorithms, testing internal helpers can help isolate bugs, provided you accept they may change during refactoring.

### 14.6. Edge Cases to Consider When Designing Functions

- Empty data, single element, many elements.
- Zero, negative, positive, duplicate values.
- No match, one match, multiple matches.
- Wrong input types, missing fields, out-of-bounds values.
- Library/system errors: missing file, lost connection, timeout.
- Side effects executed **twice** on retry.
- Mutable objects shared across calls.
- Unicode, time zones, currencies, bit widths when within the data domain.

These are not an identical mandatory checklist for every problem. Derive cases from the **API's preconditions, postconditions, and environment**; that is the advantage of having an explicit contract.

## 15. Information Hiding in Real Systems: Security, Concurrency, and Data

### 15.1. A Function Boundary Is Not a Trust Boundary

A `save_user(user)` function may hide the underlying SQL, but it does not automatically make data safe. At points accepting input from untrusted sources, the system still needs to:

- Verify the caller **is authenticated**.
- Check **authorization** on the target object.
- Validate/normalize input **format and size limits**.
- Use **parameterized queries**, never concatenating raw input into SQL syntax.
- Prevent returned error messages from leaking secrets, tokens, or sensitive queries.

**Hiding a SQL statement inside a helper does not prevent SQL injection if the helper still builds strings unsafely.** Correctness and safety must be enforced at the layer authorized to handle that data.

### 15.2. A Simple-Looking API May Contain Multiple Non-Atomic Operations

For example:

~~~text
reserve_stock(product_id, quantity):
    read stock
    if sufficient, subtract stock
    write order
~~~

The caller sees **one function call**, yet internally there may be **multiple DB statements**. If two requests run concurrently or one step fails, the operation can lose consistency.

To guarantee "if ordering succeeds, stock decreases exactly once and the order is recorded," you need **transactions**, **conditional update mechanisms**, **idempotency**, and infrastructure-level retry handling. Naming a function `reserve_stock` does not make it atomic.

### 15.3. Audit Trails and Observability

Information hiding does not mean **suppressing logs or metrics**. In operations, you may need to know:

- How long did a DB operation take?
- How many retries occurred?
- Was the error caused by input data, infrastructure, or transaction conflict?
- Did a request succeed or fail?

Good design keeps **internal details out of unrelated business interfaces**, while still offering controlled **operational observability**. Logs must avoid recording passwords, tokens, or unnecessary personal data; if a correlation ID is used, it should aid tracing without leaking secrets.

### 15.4. Mutating Objects While Multiple Threads Are Reading

A pure function on a list of integers is only easy to reason about if the input **is not unexpectedly mutated** during computation. If another thread modifies the same list, results may depend on read timing, or the runtime may exhibit a data race under the language's semantics.

Use **immutable snapshots**, **single-thread ownership**, **mutexes**, **message passing**, or contract-compliant concurrent structures. Do not assume "putting logic in a function" creates isolation.

### 15.5. Distinguishing Processing Boundaries from Storage Boundaries

A `get_summary()` function may query a DB and aggregate; if a cache layer serves stale data, the result may differ from current source data. The interface must define:

- Is strict **freshness** required, or is staleness acceptable?
- From what snapshot can a call return data?
- When the source cannot be queried, return an error or stale data?
- Must reads stay consistent with concurrent updates?

These are facts callers **need to know to use the API correctly**, even though storage algorithms, cache keys, and SQL queries remain hidden. **Useful abstraction hides unnecessary complexity, not risks that affect the contract.**

## 16. Synthesis Case Study: Layered Log Parsing

### 16.1. Problem and Specification

A tool needs to read logs to count succeeded and failed requests. Each line has the form:

~~~text
kind,count
~~~

Format contract:

- `kind` is `ok` or `error`, case-sensitive.
- `count` is a **non-negative** decimal integer written with ASCII digits `0`–`9`, no plus/minus signs, and at most 1,000,000.
- Whitespace is allowed at the start/end of the line and around the comma; no extra fields allowed.
- A line longer than 256 characters is invalid.
- An empty stream produces both totals as 0. A **blank line** inside the stream is a **malformed line**, not silently skipped.

Output consists of integer totals for `ok` and `error`, plus the error percentage formatted to one decimal place. Counts must be **exact**; the percentage representation may be rounded for formatting.

### 16.2. Decomposing Responsibilities

~~~mermaid
flowchart TD
    A["Line stream: file or list"] --> B["parse_event_line(line)"]
    B --> C["Event(kind, count)"]
    C --> D["summarize_events(lines)"]
    D --> E["Summary(ok, error)"]
    E --> F["format_summary(summary)"]
    F --> G["Text report"]
~~~

We have three independently testable behavior groups:

1. **Parsing one line:** syntax, types, range, and errors.
2. **Summarizing multiple lines:** accurate totals, empty stream, and malformed-line handling.
3. **Formatting:** rendering results to strings without altering integer totals.

Each group has **one primary reason to change**. Changing percentage display does not require editing the parser; optimizing traversal does not alter input formatting rules.

### 16.3. Data Types and Parser

~~~python
from dataclasses import dataclass
from typing import Literal
import re


@dataclass(frozen=True)
class Event:
    kind: Literal["ok", "error"]
    count: int


@dataclass(frozen=True)
class Summary:
    ok: int
    error: int

    @property
    def total(self) -> int:
        return self.ok + self.error


def parse_event_line(line: str) -> Event:
    if not isinstance(line, str):
        raise TypeError("Record must be a string")
    if len(line) > 256:
        raise ValueError("Line is too long")

    pieces = line.strip().split(",")
    if len(pieces) != 2:
        raise ValueError("Exactly two fields kind,count are required")

    kind, raw_count = (piece.strip() for piece in pieces)
    if re.fullmatch(r"[0-9]+", raw_count) is None:
        raise ValueError("count must be a non-negative decimal integer")

    count = int(raw_count)
    if count > 1_000_000:
        raise ValueError("count exceeds allowed limit")

    if kind == "ok":
        return Event("ok", count)
    if kind == "error":
        return Event("error", count)
    raise ValueError("kind must be ok or error")


assert parse_event_line("ok,3") == Event("ok", 3)
assert parse_event_line(" error , 2 ") == Event("error", 2)
assert parse_event_line("ok,0") == Event("ok", 0)
~~~

`Event` represents a validated record. `frozen=True` restricts attribute reassignment in normal use, but **does not automatically force every caller creating `Event` to go through `parse_event_line`**. If external code directly constructs `Event("ok", -3)`, it violates domain rules. If stronger protection is needed, put validation in the constructor or use a controlled factory.

### 16.4. Summarizing and Formatting

~~~python
from collections.abc import Iterable


def summarize_events(lines: Iterable[str]) -> Summary:
    ok_total = 0
    error_total = 0

    for line_number, line in enumerate(lines, start=1):
        try:
            event = parse_event_line(line)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Line {line_number} is invalid") from exc

        if event.kind == "ok":
            ok_total += event.count
        else:
            error_total += event.count

    return Summary(ok=ok_total, error=error_total)


def format_summary(summary: Summary) -> str:
    error_percent = (
        0.0 if summary.total == 0
        else 100.0 * summary.error / summary.total
    )
    return (
        f"ok={summary.ok}; error={summary.error}; "
        f"error_rate={error_percent:.1f}%"
    )


sample_lines = ["ok,3\n", "error,2\n", "ok,5\n"]
summary = summarize_events(sample_lines)
assert summary == Summary(ok=8, error=2)
assert summary.total == 10
assert format_summary(summary) == (
    "ok=8; error=2; error_rate=20.0%"
)

assert summarize_events([]) == Summary(0, 0)
assert format_summary(Summary(0, 0)).endswith("0.0%")
~~~

`summarize_events` can accept a **generator or file stream**, without requiring the entire input to reside in memory. Under a constant-cost integer addition and operation model, time is **\(O(n)\)** for n lines and accumulator memory is **\(O(1)\) slots** excluding the current line's size. For integers with very large bit widths, both totals still grow in bit size; byte-accurate analysis must account for bit costs.

If it encounters a malformed line, the function **raises an error**, rather than returning a partial summary as if everything succeeded. That is a contract decision. Another application might skip malformed lines, but it would have to publish that policy and count skipped lines rather than silently altering the parser.

### 16.5. Keeping File Reading Outside Pure Logic

~~~python
from pathlib import Path


def summarize_file(path: Path) -> Summary:
    with path.open("r", encoding="utf-8") as stream:
        return summarize_events(stream)
~~~

With this split, `parse_event_line` is tested with strings, `summarize_events` with lists/generators, and `format_summary` with a known `Summary`. Only `summarize_file` needs file access and must handle I/O errors.

**Security boundaries must still be designed separately.** If `path` comes from untrusted input, the system must specify which files may be read and verify permissions/access. A function wrapping `Path.open` **does not by itself prevent unauthorized file access**.

### 16.6. Proof via Invariant and Property Testing

At the start of each loop iteration in `summarize_events`, a useful invariant is:

> `ok_total` equals the sum of `count` for all successfully parsed `ok` records; `error_total` equals the sum of `count` for all successfully parsed `error` records; both totals are non-negative.

**Initialization:** before any lines, both totals are 0. **Maintenance:** each valid line contributes to exactly one total. **Termination:** when the stream ends without error, both totals represent all records.

We can also test the property of **combining two streams by adding their two results**:

~~~python
def test_summary_contract() -> None:
    first = ["ok,2", "error,3"]
    second = ["ok,5", "error,1"]

    one = summarize_events(first)
    two = summarize_events(second)
    combined = summarize_events(first + second)

    assert combined == Summary(
        ok=one.ok + two.ok,
        error=one.error + two.error,
    )
    assert combined.total == combined.ok + combined.error
    assert combined.ok >= 0 and combined.error >= 0


test_summary_contract()
~~~

This tests one concrete case and a property grounded in addition; it does not replace a proof over all inputs. Changing the aggregation to a DB query or batch processing can still preserve the output contract. Changing the input format from `ok,3` to JSON, however, is a **contract change** unless a compatibility adapter is introduced.

### 16.7. What Is Hidden vs. What Must Be Public?

| Can be hidden in implementation | Must be clear in API/contract |
| --- | --- |
| Using `split`, regex, or another parser | Valid format and error reporting |
| Using `for` or parallel reduction | Totals must be exact |
| File reading chunk/buffer size | Encoding, invalid-data policy |
| How intermediate variables are stored | Input mutation, side effects |
| How percentage is rendered | Units, rounding rule, zero-total case |

**Core lesson:** decomposing into functions is not just about shortening a program. It creates independent boundaries for **input syntax**, **business computation**, and **presentation**, giving each part its own contract and tests.

## 17. Misconceptions and Signs of Poor Abstraction

### 17.1. Common Misconceptions

| Misconception | Better understanding |
| --- | --- |
| "Putting code in a function is good abstraction." | A function must have a **clear meaning/contract**, not merely relocated lines. |
| "Shorter functions are always better." | Length is a heuristic to inspect, **not the sole metric**; a multi-statement function can still have a single responsibility. |
| "A well-named function needs no docs." | Names cannot express all preconditions, errors, side effects, units, and limits. |
| "The signature defines the entire contract." | Two functions with identical parameters/return types can behave very differently. |
| "A function returning no value isn't a function." | Many languages use the same function mechanism for action-performing procedures returning `None`/`void`. |
| "Local variables never involve shared state." | A local variable can hold a reference to a shared list/object. |
| "Type hints validate data at runtime." | In Python, standard type annotations **do not automatically reject** mistyped values. |
| "Functions with `@property` and `_private` names are secure." | These are design mechanisms/conventions, not substitutes for authorization and isolation. |
| "If the caller can't see the DB, the operation is atomic." | Multiple internal steps inside a function can still interleave or fail partway. |
| "Every good function must be pure." | I/O and state-updating functions can be necessary; what matters is that side effects are **explicit and managed**. |
| "Using dependency injection means no more I/O." | Injected dependencies can still call DBs, clocks, or networks. |
| "Internal optimizations never change the API." | Changing types, order, errors, units, freshness, or limits can break the contract. |
| "No exception means the operation succeeded." | A function may swallow errors and return bad values; an explicit error contract is needed. |
| "Unit tests with a fake DB prove the whole system works." | Fakes do not verify real SQL, transactions, permissions, or connections. |
| "A one-line function definitely runs in \(O(1)\)." | One line can invoke sorting, read a huge file, or execute many DB queries. |
| "Information hiding means no logging." | Implementation can be hidden from callers while retaining controlled **operational observability**. |
| "Changing a list to a generator doesn't affect callers." | Result type, execution timing, iteration count, and error timing can change. |
| "A not-found error is the same as DB unreadable." | The two states have different meanings and different recovery actions. |

### 17.2. Design "Smells" Worth Inspecting

**God function:** a single function parsing input, computing, writing DB, sending notifications, and rendering HTML. Consider splitting by stages with separate contracts, though do not split solely because it "exceeds 20 lines."

**Multi-mode control flags:** a function with many booleans like `format(data, compact, json_mode, skip_invalid, send_mail)` may bundle too many responsibilities. When modes have distinct meanings, splitting into `to_json`, `to_text`, or a named configuration can be clearer. However, a small, intuitive, stable flag is **not automatically an error**.

**Hidden dependencies:** a function reading global variables, default time zones, environment variables, or singletons unknown to callers. Consider turning data or dependencies into parameters, declared configuration, or adapters.

**Primitive obsession:** using the same `(str, int)` pair to represent multiple concepts like currency code and cents. Named data types with validation can prevent unit mix-ups.

**Leaking implementation details:** callers having to read `._cache`, mutate `._items`, know temporary keys, or rely on unpromised traversal order. Add meaningful public operations and protect invariants.

**Shotgun surgery:** changing one business rule forces edits in dozens of places. This often signals that **the rule is not centralized in a named function/module** or is being reimplemented everywhere.

**Excessive wrapper layers:** `run() → execute() → perform() → apply() → do_work()` where each function simply forwards arguments without adding meaning, guarantees, or substitutability. This obscures flow instead of clarifying it.

### 17.3. Example of Faulty "Hiding" Due to Implicit Dependency

~~~python
# Hard to test and easy to misuse.
CURRENT_DISCOUNT_PERCENT = 10


def total_after_global_discount(subtotal_cents: int) -> int:
    return subtotal_cents - (
        subtotal_cents * CURRENT_DISCOUNT_PERCENT // 100
    )
~~~

If `CURRENT_DISCOUNT_PERCENT` changes via configuration, calls with the same `subtotal_cents` can return different results without the interface showing why. In multithreaded environments, shared mutable state also makes behavior harder to control.

Clearer design:

~~~python
def total_after_discount(
    subtotal_cents: int, discount_percent: int
) -> int:
    discount = percentage_discount_cents(
        subtotal_cents, discount_percent
    )
    return subtotal_cents - discount


assert total_after_discount(1000, 10) == 900
assert total_after_discount(1000, 20) == 800
~~~

Now the discount rate dependency is **an explicit argument**. If the discount policy must be fetched from a DB or user permissions, an orchestration layer can fetch that policy and call the computation. There is no need to put SQL inside `total_after_discount` merely because it needs a query's output.

### 17.4. Questions to Evaluate an Abstraction

Before accepting a new function/module, ask:

1. Does the **name** express meaningful work at the same abstraction level as the caller?
2. Do the **inputs** include all needed dependencies, or is there hidden data?
3. Are the **outputs** clear, distinguishing valid results from errors?
4. Are **side effects** explicitly stated and reasonable for the operation name?
5. Can the internal **implementation change** without forcing most callers to update?
6. Can it be **tested** with small inputs, including edge and error cases?
7. Can preconditions, postconditions, and invariants be clearly stated?
8. Is there information about **cost, freshness, transactions, and resources** callers need to know?
9. Does this boundary make the system **less coupled**, or merely add pass-through layers?

Not every question requires a separate page of documentation. For a tiny local helper, its name and signature may suffice; for a **public API**, payment operation, or sensitive-data handler, commitments must be far clearer.

## 18. Practice Exercises, Self-Check, and Summary

### Exercise 1 — Write the Contract Before Writing Code

**Prompt:** Design a function `clamp(value, lower, upper)` that returns `value` if it lies in \([lower,upper]\), `lower` if less than lower, and `upper` if greater than upper.

**Task:** State preconditions, postconditions, and three edge cases.

**Suggested answer:** assuming three integer arguments, require `lower <= upper`. The postcondition is:

\[
\texttt{lower}\le\texttt{result}\le\texttt{upper}
\]

and \(\texttt{result}\) equals the value in the interval closest to \(\texttt{value}\) under the clamping rule. One implementation:

~~~python
def clamp(value: int, lower: int, upper: int) -> int:
    if lower > upper:
        raise ValueError("lower must be <= upper")
    return min(max(value, lower), upper)


assert clamp(5, 0, 10) == 5
assert clamp(-2, 0, 10) == 0
assert clamp(12, 0, 10) == 10
assert clamp(5, 5, 5) == 5
~~~

If the function must reject mistyped arguments at runtime, add corresponding validation; type hints are not enough.

### Exercise 2 — Extract Duplicated Code into a Named Operation

**Prompt:** Two places in a program count elements greater than a threshold. One uses a `for` loop, the other a `while` loop. Design a shared function.

**Suggestion:**

~~~python
def count_greater_than(values: list[int], threshold: int) -> int:
    return sum(1 for value in values if value > threshold)


assert count_greater_than([2, 5, 1, 9], 4) == 2
assert count_greater_than([], 4) == 0
~~~

Contract: counts only elements **strictly greater than** the threshold, without modifying the list. If the problem changes the condition to `>=`, that is a semantic change requiring updated documentation and tests, not just an implementation swap.

### Exercise 3 — Identifying Side Effects

**Prompt:** Do these two functions have the same observable behavior?

~~~python
def sort_in_place(values: list[int]) -> None:
    values.sort()


def sorted_result(values: list[int]) -> list[int]:
    return sorted(values)
~~~

**Answer:** No. The first **mutates the caller's passed-in list**, while the second **returns a new list**. Even though the final lists contain elements in the same order, their **contracts for side effects and return values** differ.

### Exercise 4 — Pointing Out Hidden Dependencies

**Prompt:** `is_past_due_hidden(due_date)` reads `date.today()`. Why can the result be hard to test? Redesign it.

**Suggestion:** Depending on the clock introduces time-varying data not represented in parameters. Use `is_past_due(due_date, today)` to test with a fixed date; the outer coordinator fetches `date.today()` in production. This separates **business rules** from **environmental data sources**.

### Exercise 5 — Distinguishing Not Found from Errors

**Prompt:** `lookup_user(user_id)` sometimes returns `None` because the ID is not in the DB, and sometimes because the DB connection failed. What is wrong with this design?

**Suggestion:** Callers cannot distinguish **non-existence** from **inability to verify**. Return `None` only when the query succeeded and found nothing, while infrastructure failures can be represented by a separate exception or result type. In authorization or payment systems, conflating the two can cause faulty behavior.

### Exercise 6 — Mutable Default Argument Bug

**Prompt:** Why can calling `bad_collect(1)` then `bad_collect(2)` leave both result variables pointing to the same list `[1,2]`?

**Answer:** The default list is created **once at function definition time**, not on each call. When a fresh list is desired, use `None` as the default and create `[]` in the body when no argument is supplied.

### Exercise 7 — Building an Invariant for a Stateful Interface

**Prompt:** For `Stock` in Section 7, state the invariant and prove `add` and `take` preserve it in a **single-threaded model**.

**Suggestion:** \(quantity\in\mathbb Z\) and \(quantity\ge0\). The constructor rejects negative values; `add` only adds non-negative numbers; `take` only subtracts non-negative numbers if enough stock remains, otherwise returning `False` and preserving state. **What is not proven** is atomicity when multiple threads/processes run concurrently; separate synchronization/transaction mechanisms are needed.

### Exercise 8 — Refactor vs. Contract Break

**Prompt:** A filter function returns a new list of valid elements in their **original order of appearance**. Consider four changes:

1. Use a list comprehension instead of a loop.
2. Reverse the result order.
3. Change to a generator, computing lazily during iteration.
4. Use a different algorithm returning the same list and errors on the input domain.

**Suggestion:** (1) and (4) are generally **implementation changes** when all other guarantees hold. (2) breaks the ordering commitment. (3) changes return type, computation timing, and potentially error timing; it cannot be treated as a fully transparent refactor if callers expect a list.

### Exercise 9 — Designing Module Boundaries

**Prompt:** A customer-data program reads CSV, normalizes phone numbers, groups by province, computes counts, and exports JSON. Propose functions and where to place I/O.

**Suggestion:** You might use `load_rows(path)`, `normalize_phone(text)`, `group_by_province(rows)`, `count_groups(groups)`, and `render_json(summary)`. File reading and output belong in the orchestration layer; normalization and aggregation functions can be tested with in-memory data. Contracts must specify **normalization rules**, missing values, and malformed-record handling, not just split function names.

### Exercise 10 — Testing Database-Dependent Code

**Prompt:** `count_positive_from(fetch)` returns the count of positive elements from fetched data. Write two types of tests.

**Suggestion:**

- **Unit test:** pass `lambda: [-2,0,5]`, expect 1, no real DB required.
- **Integration test:** run the adapter reading from a test DB under configured permissions, schema, and transactions; verify empty-data policies and connection failures.

A test using a lambda **does not prove** real SQL or DB configuration is correct. Integration tests also do not automatically cover every possible data input.

### Exercise 11 — Finding a Bug from Changing Data Boundaries

**Prompt:** A reporting API returned `Summary(ok, error)`. The new version switches to a `dict` because it is "easy to JSON-serialize." Are all callers guaranteed to keep working?

**Answer:** No. Calling code might access `summary.ok`, rely on type annotations, or perform `isinstance(..., Summary)` checks. Switching to `dict` changes the **public output structure**. Keep `Summary` in the business layer and convert to JSON/dict at the **HTTP boundary**, or publish a new API with a compatibility migration path.

### Exercise 12 — Cost Analysis Behind a Short Call

**Prompt:** `def get_all_users(): return database.query("SELECT ...")` is one line. Is it guaranteed to run in \(O(1)\) time and \(O(1)\) RAM?

**Answer:** No. Cost depends on the query, record count, indexes, transport protocol, how the driver reads results, and whether an entire list is materialized in RAM. A one-line function is only a **call interface**, not a computational bound. Callers need to know important **resource limits and failure modes** even without seeing the SQL.

### 18.1. Quick Self-Assessment

**1. What is the difference between abstraction and implementation?**  
Abstraction states **a meaningful operation and its contract**; implementation is the **concrete steps executing that operation**.

**2. Does information hiding prevent others from viewing source code?**  
No. It is a way to **reduce dependencies on internals**, not a mechanism for secrecy or access control.

**3. Is a function signature enough to prove correctness?**  
No. Semantics, preconditions, postconditions, errors, and side effects must be specified; appropriate reasoning or testing is needed to verify them.

**4. What are the benefits of pure functions?**  
Results depend only on inputs and produce no side effects, making them easy to reason about locally, test, reuse, and memoize under suitable conditions.

**5. Why can changing internal implementation still break an API?**  
If results, types, order, errors, side effects, freshness, or key limits change, callers can observe differences that violate their assumptions.

**6. Why does a function boundary not create a transaction?**  
Because multiple internal steps can still interleave or fail; proper transaction and synchronization mechanisms must exist in infrastructure.

**7. When should dependencies be passed into a function?**  
When dependencies like clocks, files, or DBs need to be made explicit, swapped in tests, or configured per environment without adding needless complexity.

**8. Is a function that does not modify globals guaranteed to be pure?**  
Not necessarily: it might read time, generate random values, mutate passed-in objects, or perform I/O.

### 18.2. Function Design Checklist

Before treating a function as a stable interface, answer:

1. **What does it do?** Does the name convey a clear action or calculation?
2. **Who calls it?** What are callers permitted to assume?
3. **Valid inputs?** Value domains, units, empty cases, types, and bounds?
4. **Outputs?** Values, result types, ordering, rounding, not-found states?
5. **Errors?** What happens on precondition violations or infrastructure failures?
6. **Side effects?** Does it mutate data, write DB, send network calls, read the clock, or depend on hidden state?
7. **Invariants?** What conditions must hold across operations?
8. **Costs?** Are time, RAM, query count, or deadlines critical to callers?
9. **Replaceability?** Can the algorithm or storage change without editing most call sites?
10. **Evidence of correctness?** Are there edge tests, error tests, integration tests, and sound reasoning?

### 18.3. Conclusion

**Function abstraction** turns a sequence of processing steps into **a named operation with clear inputs, outputs, and contracts**. Callers can focus on "what the function promises to do" without depending on loops, temporary variables, data storage, or internal optimizations. **Information hiding** is valuable because it limits the assumptions different parts of a program make about one another, reducing change cost and improving testability.

A good function is not merely short, and a good module is not merely full of functions. Quality lies in **responsibility boundaries**, **understandable and verifiable preconditions and postconditions**, **controlled state and side effects**, and **a clear separation between public contracts and changeable details**. Errors, resource limits, correctness rules, and access controls that affect callers **must not be hidden** just to make an interface look simple.

This mindset connects **functions and modules** to broader foundations of computer science: logic expresses contracts, algorithms produce results, data structures hold state, cost analysis evaluates feasibility, and systems engineering ensures calls interact safely with **operating systems, networks, and databases**. With well-designed boundaries, we can **change how things are implemented** while keeping our promises to the program's users.
