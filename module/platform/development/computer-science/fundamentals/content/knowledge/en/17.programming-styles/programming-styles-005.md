# Functional Programming: Pure Functions, Immutable Data, and Composing Transformations

> **Chapter:** Programming Styles  
> **Focus:** Understand and practice the three core ideas of **functional programming**: **pure functions**, **immutable data**, and **composing small transformations**. Examples use Python 3, while explaining execution limits and connecting to algorithms, data structures, networks, operating systems, and databases.

A library program needs to calculate the total number of available book copies, filter lendable titles, and produce a report. One approach is writing one large function that reads files, mutates lists, computes totals, and writes to a database all together. When the output is wrong, it is very hard to tell whether the bug lies in reading, computing, mutating state, or writing.

The **functional programming** style suggests separating the steps:

```text
Input data
     |
     v
Validate and normalize
     |
     v
Filter by business rules
     |
     v
Transform to result structure
     |
     v
Aggregate into report
     |
     v
Write/display at system boundary
```

Each computation step should have clear inputs, outputs, and rules; input data must not be modified unexpectedly. This makes each step independently testable, composable into larger pipelines, and less dependent on shared state.

However, **functional programming does not mean a program may never read files, call APIs, or write to databases**. A real application must interact with the outside world. The design issue is **placing side effects at observable, controllable boundaries**, so the core computation can be reasoned about and tested effectively.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **imperative**, **object-oriented**, and **functional** styles, and recognize how styles combine within one application.
2. Define a **pure function** in terms of output depending on inputs and having no observable side effects.
3. Explain **referential transparency** and why it aids reasoning, testing, and memoization.
4. Distinguish **rebinding a name**, **in-place mutation**, and **creating a new value**, including with nested objects.
5. Use immutable data or appropriate immutable interfaces in Python; recognize the limits of `tuple` and `@dataclass(frozen=True)`.
6. Read and build pipelines using `map`, `filter`, `reduce`, comprehensions, and higher-order functions.
7. Compose single-purpose functions into larger transformations, tracking types and input–output contracts at each step.
8. Analyze the difference between **eager** and **lazy** evaluation, especially with iterators/generators.
9. Separate the **functional core** from the **imperative shell** when dealing with files, APIs, databases, time, and randomness.
10. Analyze trade-offs in memory, complexity, persistent data structures, and concurrency; write invariant- and property-based tests.

## 2. Programming Style Is a Way to Organize Reasoning

One problem can be implemented in multiple styles. Consider the requirement: "Given a list of book copy counts, sum the positive values."

### 2.1. Writing via State-Changing Steps

```python
copy_counts = [0, 3, -1, 5]
total = 0

for n in copy_counts:
    if n > 0:
        total += n

assert total == 8
```

This is the **imperative** style: we express explicit steps, use an accumulator variable `total`, and update it inside a loop. This style is simple and clear in many cases, and is not automatically a poor design.

### 2.2. Expressing as a Transformation

```python
copy_counts = [0, 3, -1, 5]
total = sum(n for n in copy_counts if n > 0)

assert total == 8
```

Here the question is stated closer to its **meaning**: take the positive numbers and sum them. No accumulator variable appears in caller code, even though the underlying library still performs computation steps.

### 2.3. The Core Difference Is Not Merely Syntax

| Approach | Central question | Good fit |
| --- | --- | --- |
| Imperative | What **steps does the program execute**, and how does state change? | System interaction, algorithms needing in-place optimization, explicit flow control. |
| Object-oriented | **Which object owns the data** and what behavior does it expose? | Modeling objects with lifecycles, ownership, and stable interfaces. |
| Functional | **How is data transformed** from inputs to outputs? | Computation, data processing, business rules, composable and testable components. |

The three styles do not exclude each other. One application can use classes to manage connections, pure functions to compute fees, and imperative loops to stream data. **The goal is reducing complexity and bugs**, not labeling every statement "purely functional."

## 3. What Is a Pure Function?

A function is considered **pure** when, within the observation model under consideration:

1. Given the **same inputs and specified conditions**, it produces the same output.
2. It causes no **observable side effects** outside its return value: it does not modify shared state, perform I/O, mutate parameters, or implicitly depend on a clock, network, or random number generator.

Example:

```python
def line_total(quantity: int, unit_price: int) -> int:
    return quantity * unit_price


assert line_total(3, 120_000) == 360_000
assert line_total(3, 120_000) == 360_000
```

If both arguments are valid integers in the chosen domain, the function only computes the result and changes no external state. We can replace the call `line_total(3, 120_000)` with `360_000` when reasoning about expressions, provided no observable behavior changes.

### 3.1. A Function That Looks Pure Yet Reads Global State

```python
DISCOUNT_RATE = 0.10


def discounted_price_from_global(price: float) -> float:
    return price * (1 - DISCOUNT_RATE)
```

If `DISCOUNT_RATE` can be reassigned, calls with the same `price` can return different results at different times. The function **depends on external state** not passed explicitly.

A clearer design:

```python
def discounted_price(
    price: float,
    discount_rate: float,
) -> float:
    return price * (1 - discount_rate)


assert discounted_price(100.0, 0.10) == 90.0
assert discounted_price(100.0, 0.20) == 80.0
```

When exact currency handling is required, use integers in the smallest currency unit or `Decimal` with explicit rounding rules. The `float` example merely illustrates the relationship **explicit inputs → result**.

### 3.2. Impure Function Because It Mutates a Parameter

```python
def append_code_in_place(codes: list[str], code: str) -> None:
    codes.append(code)


codes = ["BK-127"]
append_code_in_place(codes, "BK-128")
assert codes == ["BK-127", "BK-128"]
```

The function does not merely return a result; it **modifies an object held by the caller**. That is an observable side effect.

Approach returning a new value:

```python
def with_appended_code(codes: tuple[str, ...], code: str) -> tuple[str, ...]:
    return (*codes, code)


initial = ("BK-127",)
updated = with_appended_code(initial, "BK-128")

assert initial == ("BK-127",)
assert updated == ("BK-127", "BK-128")
```

In this version, the old data stays intact. However, creating a new tuple typically copies all references in the sequence, so appending at the end can cost \(O(n)\), not automatically faster than `list.append`.

### 3.3. Impure Because It Reads the Clock, Randomness, or I/O

```python
from datetime import datetime, timezone


def current_year() -> int:
    return datetime.now(timezone.utc).year
```

It takes no parameters yet its result can change over time; `datetime.now` depends on the system clock. Similarly, `random.random()`, reading files, and calling APIs depend on external state.

Instead of letting a calculation implicitly read the clock:

```python
from datetime import datetime


def is_overdue(due_date: datetime, current_time: datetime) -> bool:
    return current_time > due_date
```

The caller supplies `current_time` as an explicit input; the computation becomes deterministic and easy to test with fixed timestamps.

### 3.4. Can a Pure Function Still Use Local Variables?

**Yes.** Purity does not forbid all variables or loops. Example:

```python
def sum_of_squares(a: tuple[int, ...]) -> int:
    total = 0
    for x in a:
        total += x * x
    return total


assert sum_of_squares((1, 2, 3)) == 14
```

`total` is updated **locally**; nothing outside can observe intermediate states, and the output depends solely on the input. The function remains pure under standard observational semantics. Therefore "no assignments" is a stricter coding style, **not a mandatory definition of every pure function**.

## 4. Referential Transparency

An expression is **referentially transparent** if, within the context under consideration, replacing that expression with its value **does not change the observable behavior** of the program.

Given:

```python
def double(x: int) -> int:
    return x * 2


result = double(4) + double(4)
assert result == 16
```

We can reason:

\[
\operatorname{double}(4)+\operatorname{double}(4)
=8+8=16.
\]

If `double` is pure, evaluating each call separately, evaluating once and reusing, or substituting the value produces the same observable outcome.

### 4.1. Case with Side Effects

```python
call_count = 0


def increment_counter() -> int:
    global call_count
    call_count += 1
    return call_count


assert increment_counter() + increment_counter() == 3
assert call_count == 2
```

Two calls are **not equivalent** to taking the first call's result and using it twice; each call both returns a different value and mutates state.

### 4.2. Benefits for Reasoning and Testing

With pure functions, it is easy to:

- Compute expected results from concrete inputs.
- Test each function in isolation without resetting global state.
- Repeat tests without depending on the order of other tests.
- Memoize results by input when input stability is ensured.
- Swap implementations while preserving the input–output contract.
- Formulate mathematical properties to check many cases rather than only isolated examples.

However, "seemingly identical inputs" are not enough if a function uses mutable objects that can change between calls. Talking about purity requires specifying **input values, observable state, and the operation domain**.

## 5. Immutable Data: Never Mutate Created Values

**Immutability** is the property that a value/object **cannot be modified in place** after creation under the semantic interface considered. To obtain a different state, we construct a **new value**.

### 5.1. Rebinding a Name Is Not Mutating an Object

```python
x = 10
y = x
x = x + 1

assert x == 11
assert y == 10
```

Python's `int` is immutable. `x = x + 1` makes the name `x` reference a different value; it does not modify the old integer that `y` references.

### 5.2. Mutable Objects and Aliasing

```python
a = [1, 2]
b = a
b.append(3)

assert a == [1, 2, 3]
assert b is a
```

Both names point to the same list; `append` mutates the object, so code using `a` also sees the change. Bugs like this commonly occur when multiple functions operate on one container without clear ownership.

### 5.3. Shallow Copying Does Not Guarantee Deep Immutability

```python
original = [[1], [2]]
copied = original.copy()
copied[0].append(9)

assert original == [[1, 9], [2]]
assert copied[0] is original[0]
```

`copy()` creates only a new **outermost** list; the inner lists are still shared by reference. To apply an immutable style to nested data, one must know **which objects are actually permitted to change**.

### 5.4. Tuples Can Contain Mutable Elements

```python
items = ([1, 2], "BK-127")
items[0].append(3)

assert items == ([1, 2, 3], "BK-127")
```

You cannot directly replace `items[0]` with a new element via index assignment on a tuple, yet that element is a mutable list. Hence a **tuple is immutable in its slot bindings, without ensuring every nested object inside it is immutable**.

### 5.5. `frozen=True` Also Protects Only One Level

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Book:
    book_id: str
    tags: tuple[str, ...]


book = Book("BK-127", ("algorithm", "basic"))

# Attribute reassignment is disallowed:
# book.book_id = "BK-128"
```

`@dataclass(frozen=True)` blocks ordinary attribute reassignments, yet does not prove "all nested data inside is immutable."

```python
@dataclass(frozen=True)
class UnsafeBook:
    tags: list[str]


book = UnsafeBook(["algorithm"])
book.tags.append("new")
assert book.tags == ["algorithm", "new"]
```

To maintain contractual immutability, choose appropriate field types (such as a tuple of strings) and validate incoming data. `frozen=True` is not a mechanism preventing modification via reflection or low-level internals.

### 5.6. Why Does Immutability Aid Reasoning?

Once a value has been validated and cannot be modified, downstream functions can rely on those properties without guessing when another component might have altered the data.

In multithreaded systems, genuinely immutable data also reduces the risk of **data races from concurrent writes to the same object**. Still, if an operation interacts with shared resources like files, networks, or databases, immutability of one object **does not automatically make the whole system concurrency-safe**.

## 6. Creating New State Instead of Mutating Old State

Consider a book title record with the number of copies currently available to borrow:

```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class BookStock:
    book_id: str
    available: int


def reserve_one(stock: BookStock) -> BookStock:
    if stock.available <= 0:
        raise ValueError("No copies available")
    return replace(stock, available=stock.available - 1)


before = BookStock("BK-127", 3)
after = reserve_one(before)

assert before.available == 3
assert after.available == 2
assert before is not after
```

`reserve_one` returns a **new record** without mutating `before`. This helps when you need to:

- Compare before/after states.
- Test preconditions and postconditions.
- Support undo or keep version history.
- Separate calculation rules from database writes.

Yet there are three key limitations:

1. `BookStock` is only a **snapshot** at a point in time. Two requests reading `available=1` can still both compute `0`. Transactions/constraints are needed when persisting to avoid double lending.
2. `replace` constructs a new instance; if a field holds a mutable object, those fields may still be shared by reference.
3. Allocating many object copies incurs memory/allocation cost; for large data, choose suitable structures.

### 6.1. A Pure State-Transition Model

We can view a function:

\[
f:S\times A\longrightarrow S'
\]

where \(S\) is the state, \(A\) is the action, and \(S'\) is the new state, for example:

\[
\operatorname{reserveOne}(\operatorname{Stock}(3))
=\operatorname{Stock}(2).
\]

This idea does not mean the system has **durably persisted** the new state. A pure function describes the **state-transition rule**; storage and state synchronization belong to another layer.

## 7. Higher-Order Functions: Passing Functions as Values

A **higher-order function** accepts a function as an argument, returns a function, or both.

### 7.1. Passing a Transformation Rule into a Function

```python
from collections.abc import Callable, Iterable
from typing import TypeVar

T = TypeVar("T")
U = TypeVar("U")


def transform(
    values: Iterable[T],
    f: Callable[[T], U],
) -> list[U]:
    return [f(value) for value in values]


def double(x: int) -> int:
    return x * 2


assert transform((1, 2, 3), double) == [2, 4, 6]
```

`transform` does not know specifically what "doubling" means; it applies a transformation supplied as a value. When `f` is pure, the operation can be reasoned about easily from input–output relations.

### 7.2. A Function That Returns a Function

```python
from collections.abc import Callable


def add_by(amount: int) -> Callable[[int], int]:
    def add(x: int) -> int:
        return x + amount
    return add


add_five = add_by(5)
assert add_five(10) == 15
assert add_by(2)(10) == 12
```

`add_by` returns a **closure** capturing `amount` from its enclosing scope. With immutable integers and no external state, the resulting transformation can be used as a pure function.

### 7.3. Higher-Order Functions Do Not Automatically Make Everything Pure

```python
log: list[int] = []


def record(x: int) -> int:
    log.append(x)
    return x * 2


result = transform((1, 2, 3), record)
assert result == [2, 4, 6]
assert log == [1, 2, 3]
```

`transform` receives a function with side effects, so the call **also produces side effects**, even though `transform` itself does not call APIs or edit globals. Analyzing a pipeline's purity requires checking **all functions passed into it**.

## 8. `map`, `filter`, and Comprehensions: Common Transformations

Given a sequence of counts:

```python
counts = [0, 3, -1, 4, 0, 2]
```

We can express:

- **`filter`:** keep elements satisfying a condition.
- **`map`:** transform each element.
- **`reduce`/fold:** combine elements into one accumulated value.

### 8.1. Filtering with `filter` or a Comprehension

```python
counts = [0, 3, -1, 4, 0, 2]

positive = list(filter(lambda n: n > 0, counts))
positive_again = [n for n in counts if n > 0]

assert positive == [3, 4, 2]
assert positive_again == positive
assert counts == [0, 3, -1, 4, 0, 2]
```

Both ways yield the positive numbers. In Python, comprehensions are often easier to read for short expressions; `filter` is handy when a named predicate function already exists.

### 8.2. Mapping with `map` or a Comprehension

```python
positive = [3, 4, 2]

doubled = list(map(lambda n: n * 2, positive))
doubled_again = [n * 2 for n in positive]

assert doubled == [6, 8, 4]
assert doubled_again == doubled
```

`map` preserves the relative order of elements from the traversed input. It **does not automatically speed up via parallel execution** in Python. Calling `map` does not mean "distributed MapReduce."

### 8.3. Filter-Then-Map Pipeline

```python
counts = [0, 3, -1, 4, 0, 2]
result = [n * 2 for n in counts if n > 0]

assert result == [6, 8, 4]
```

Writing a single comprehension avoids allocating an intermediate list when only the final result is needed. Yet for long pipelines, naming intermediate steps can aid semantic verification and debugging.

### 8.4. Ordered Data and Position Shifting

`map` normally preserves element count and positional correspondence; `filter` can **reduce the element count**. This matters when records relate to original indices. When linking results back to their source, use **stable identifiers** rather than assuming post-filter indices equal original positions.

### 8.5. Do Not Hide Data Errors Behind Arbitrary Filtering

If `-1` represents an **invalid** stock count, filtering `n > 0` can silently drop bad data. Distinguish:

- "Filter titles that **have available copies**" is a query requirement.
- "Drop all records with negative stock without raising an error" may hide invariant violations.

A correct pipeline needs an appropriate **data validation** step before selecting records eligible for processing.

## 9. Fold/Reduce: Collapsing a Sequence into One Result

A **fold** processes a sequence with an accumulation rule. Given a combining function `combine(acc, x)` and an initial value `initial`:

\[
acc_0=initial,\qquad
acc_{i+1}=\operatorname{combine}(acc_i,x_i).
\]

The result after \(n\) elements is \(acc_n\).

### 9.1. Sum and `reduce`

```python
from functools import reduce

values = [3, 4, 2]
total = reduce(lambda acc, x: acc + x, values, 0)

assert total == 9
assert sum(values) == 9
```

For integer addition, `sum` is shorter and more idiomatic than `reduce`. The purpose of using `reduce` here is seeing the **accumulation pattern**, which applies to many result types.

### 9.2. The Initial Value Is Part of the Specification

```python
assert reduce(lambda acc, x: acc + x, [], 0) == 0
assert reduce(lambda acc, x: acc * x, [], 1) == 1
```

The sum of an empty sequence typically has identity 0; the product of an empty sequence has identity 1. Omitting `initial` when calling `reduce` on an empty sequence raises `TypeError` because there is no first element to start accumulation.

### 9.3. Not Every Combining Operation Is Commutative or Associative

With subtraction:

\[
(10-3)-2=5,\qquad 10-(3-2)=9.
\]

Changing parentheses or order in subtraction changes the result. **Order-dependent** folds must not be arbitrarily split, reordered, or parallelized.

Even floating-point addition is not strictly associative due to rounding:

```python
a, b, c = 1e16, -1e16, 1.0
assert (a + b) + c == 1.0
assert a + (b + c) == 0.0
```

### 9.4. When Can Folds Be Combined in Parallel?

If an operation is **associative** with a suitable **identity element**, we have an algebraic structure convenient for splitting data into chunks and merging partial results. This relates to a *monoid*.

For example, concatenating lists **in exact order**:

\[
(A+B)+C=A+(B+C)
\]

under sequence concatenation, with the empty sequence as identity. Sequence concatenation is not **commutative**: `A+B` usually differs from `B+A`, so chunk order must still be preserved.

Note that associativity speaks to **result values**, not guaranteeing that different implementations have identical allocation/copying costs.

## 10. Function Composition: From Small Steps to Large Workflows

Given two functions:

\[
g:A\to B,\qquad f:B\to C,
\]

we can **compose** them:

\[
(f\circ g)(x)=f(g(x)).
\]

The key requirement is that the **output of \(g\)** must match the **input of \(f\)**.

### 10.1. Simple Example

```python
def add_two(x: int) -> int:
    return x + 2


def square(x: int) -> int:
    return x * x


assert square(add_two(3)) == 25
assert add_two(square(3)) == 11
```

**Composition order matters.** In general \(f\circ g\neq g\circ f\). "Add 2 then square" differs from "square then add 2."

### 10.2. Building a Compose Function

```python
from collections.abc import Callable
from typing import TypeVar

A = TypeVar("A")
B = TypeVar("B")
C = TypeVar("C")


def compose(
    f: Callable[[B], C],
    g: Callable[[A], B],
) -> Callable[[A], C]:
    def combined(x: A) -> C:
        return f(g(x))
    return combined


def add_two(x: int) -> int:
    return x + 2


def square(x: int) -> int:
    return x * x


add_then_square = compose(square, add_two)
assert add_then_square(3) == 25
```

`compose` is a **higher-order function**. Type variables `A`, `B`, `C` express the relationship across steps for Python type checkers. Python type annotations **do not enforce all those relationships at runtime**; run a static checker for static diagnostics.

### 10.3. Left-to-Right Reading Order

For data pipelines, many people prefer reading:

```text
raw
  -> normalize
  -> validate
  -> transform
  -> summarize
```

In Python, this can be written with intermediate variables:

```python
def normalize(code: str) -> str:
    return code.strip().upper()


def has_bk_prefix(code: str) -> bool:
    return code.startswith("BK-")


raw = "  bk-127  "
normalized = normalize(raw)
valid = has_bk_prefix(normalized)

assert normalized == "BK-127"
assert valid is True
```

Intermediate names do not make transformations less "functional." On the contrary, they aid debugging in long pipelines and provide places to check **each step's postcondition**.

### 10.4. Matching Types Is Not Enough: Semantics Must Match

Two steps both typed `str -> str` can still be invalid to compose in the business domain. For example:

- One function returns an ISBN string.
- Another function expects a string representing a user ID.

The `str` type matches, yet the **identifier semantics** do not. In large systems, wrapper types like `BookId`/`UserId` and pre/post-condition checks help prevent wiring incompatible steps.

### 10.5. Composition Can Improve Substitutability

If the ID normalization step changes while preserving its output contract, later steps do not need to know implementation details:

```python
def normalize_book_id(raw: str) -> str:
    return raw.strip().upper()


def is_book_id(value: str) -> bool:
    return value.startswith("BK-") and len(value) > 3
```

Each small function is easy to test; however, the composed pipeline must still be tested on **real data**, especially if normalization rules can collapse two distinct codes into one.

## 11. Transforming Structured Data, Not Just Numbers

To illustrate the functional style in business logic, define a book title record:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Book:
    book_id: str
    title: str
    category: str
    available: int
    unit_price_vnd: int


catalog: tuple[Book, ...] = (
    Book("BK-101", "Computational Thinking", "CS", 3, 100_000),
    Book("BK-102", "History of Mathematics", "MATH", 0, 150_000),
    Book("BK-103", "Data Structures", "CS", 2, 120_000),
)
```

Filtering function:

```python
def books_available(books: tuple[Book, ...]) -> tuple[Book, ...]:
    return tuple(book for book in books if book.available > 0)


assert tuple(
    book.book_id for book in books_available(catalog)
) == ("BK-101", "BK-103")
```

Formatting transformation:

```python
def to_display(book: Book) -> str:
    return f"{book.title} ({book.available} copies)"


visible = tuple(to_display(book) for book in books_available(catalog))
assert visible == (
    "Computational Thinking (3 copies)",
    "Data Structures (2 copies)",
)
```

Aggregation function:

```python
def total_available(books: tuple[Book, ...]) -> int:
    return sum(book.available for book in books)


assert total_available(catalog) == 5
```

Each function expresses **one transformation** and does not modify `catalog`. This makes results predictable and testable, yet does not mean `catalog` is automatically valid data: if an entry has `available=-2`, the sum still adds -2. Validation is a separate step required at the data boundary.

### 11.1. Representing Results with Records Instead of Unlabeled Tuples

To pass results across multiple steps, a structure with named fields can be clearer than a long tuple:

```python
@dataclass(frozen=True)
class CatalogSummary:
    available_titles: int
    available_copies: int


def summarize(books: tuple[Book, ...]) -> CatalogSummary:
    available = books_available(books)
    return CatalogSummary(
        available_titles=len(available),
        available_copies=total_available(available),
    )


assert summarize(catalog) == CatalogSummary(2, 5)
```

`CatalogSummary` is a **data type for results**, completely compatible with functional style. **Functional programming does not forbid defining classes or record types**; what matters is who is allowed to mutate state and whether transformations have hidden dependencies.

### 11.2. Preconditions and Postconditions

`summarize` can be specified as:

- Precondition: all records have `available >= 0` and valid title identities.
- Postcondition: `available_titles` equals the count of records with `available > 0`; `available_copies` equals the sum of `available` across those records.
- Invariant: input data is unchanged.

Explicit conditions help build tests and clarify which **validation steps** must execute before persisting data.

## 12. Lazy vs. Eager Evaluation

In Python, `map` and `filter` return iterators; generator expressions also create iterators. They may **defer running the transformation** until consumed.

### 12.1. When Is the Function Called?

```python
events: list[int] = []


def double_and_log(x: int) -> int:
    events.append(x)
    return x * 2


iterator = map(double_and_log, [1, 2, 3])
assert events == []           # Iterator not yet consumed.

first = next(iterator)
assert first == 2
assert events == [1]

rest = list(iterator)
assert rest == [4, 6]
assert events == [1, 2, 3]
```

This example uses a side-effecting function to **observe timing** of transformations. In a pipeline intended to be pure, the function passed to `map` should not rely on logging or global state like this.

### 12.2. An Iterator Can Be Traversed Only Once

```python
items = (x * 2 for x in (1, 2, 3))

assert list(items) == [2, 4, 6]
assert list(items) == []      # Iterator has been exhausted.
```

Do not treat an iterator like an immutable list that can be looped over repeatedly forever. Consuming it **mutates the iterator's internal state**, even if the inner operation is pure.

### 12.3. Mutable Inputs Can Change Before Consumption

```python
numbers = [1, 2]
result = map(lambda x: x * 2, numbers)

numbers.append(3)
assert list(result) == [2, 4, 6]
```

The iterator had not processed the list when created. The list was extended before consumption, so the result reflects the contents at traversal time in this example. Specific behavior when **mutating a container during iteration** depends on container type and should generally not be relied upon without clear contracts.

If a **stable snapshot** is needed, create a tuple from input data before building the iterator:

```python
numbers = [1, 2]
snapshot = tuple(numbers)
result = (x * 2 for x in snapshot)
numbers.append(3)

assert list(result) == [2, 4]
```

### 12.4. What Does Laziness Help and Complicate?

Benefits:

- Avoids storing all intermediate results in memory.
- Supports **short-circuiting** once a desired element is found.
- Can stream large datasets incrementally.

Trade-offs:

- Errors and side effects occur **at consumption time**, not at pipeline definition time.
- Iterators can be consumed only once.
- Resources like files/sockets may have to stay open throughout traversal.
- Debugging multi-stage iterators can be harder than inspecting eager steps.

### 12.5. `any` and Early Stopping

```python
def contains_negative(numbers: tuple[int, ...]) -> bool:
    return any(x < 0 for x in numbers)


assert contains_negative((2, 5, -1, 9)) is True
assert contains_negative((2, 5, 9)) is False
```

`any` stops as soon as it encounters a truthy value. If the condition had side effects, subsequent elements would **not be processed**. Therefore use short-circuiting functions when the goal is **testing a condition**, not "forcing an action to run for every element."

## 13. Pure Functions and Error Handling: Don't Hide Failures

A real data pipeline must separate **valid values** from **invalid data**. Never silently filter out errors and pretend the output is complete.

### 13.1. Validation Functions as Contracted Transformations

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ValidQuantity:
    value: int


def validate_quantity(raw: object) -> ValidQuantity:
    if type(raw) is not int:
        raise TypeError("Quantity must be an integer, not bool/str")
    if not 1 <= raw <= 5:
        raise ValueError("Quantity must be in [1,5]")
    return ValidQuantity(raw)


assert validate_quantity(3) == ValidQuantity(3)
```

This function computes solely from its input and mutates no external state. Under some interpretations, **raising exceptions** is considered a control-flow effect requiring separate modeling; even without mutating state, it is no longer a **total function** returning a normal value for every input. To compose errors as data, return an explicit result type.

### 13.2. Modeling Success/Failure as Values

```python
from dataclasses import dataclass
from typing import TypeAlias


@dataclass(frozen=True)
class Ok:
    quantity: int


@dataclass(frozen=True)
class Err:
    message: str


QuantityResult: TypeAlias = Ok | Err


def parse_quantity(raw: object) -> QuantityResult:
    if type(raw) is not int:
        return Err("quantity must be int")
    if not 1 <= raw <= 5:
        return Err("quantity out of [1,5]")
    return Ok(raw)


assert parse_quantity(3) == Ok(3)
assert parse_quantity("3") == Err("quantity must be int")
assert parse_quantity(0) == Err("quantity out of [1,5]")
```

Here `parse_quantity` explicitly represents a **two-branch result**, rather than passing bad data downstream to fail unexpectedly later.

### 13.3. Proceeding Only When the Previous Step Succeeded

```python
def double_checked(raw: object) -> QuantityResult:
    result = parse_quantity(raw)
    if isinstance(result, Err):
        return result
    return Ok(result.quantity * 2)


assert double_checked(3) == Ok(6)
assert double_checked("3") == Err("quantity must be int")
```

This idea commonly appears as **Result/Either** in functional libraries and languages. Operators like `map` and `bind/flatMap` can compose steps that execute only when prior steps succeeded.

**Note:** an `Ok/Err` return type does not automatically replace permission checks, inventory validation, or DB transactions. It makes **failure flows explicit** inside the computation layer.

### 13.4. Error Semantics Must Be Specified

An error may belong to distinct categories:

- Input data violating the contract.
- Disallowed business state.
- Temporary I/O or external service failure.
- Bug in the source code.

Do not catch every `Exception` and convert them all uniformly into `Err("An error occurred")`, as that hides bugs and complicates retries. External effects may need dedicated retry, rollback, or reporting policies.

## 14. Functional Core, Imperative Shell: Reconciling with the Real World

The **functional core / imperative shell** architecture splits a program into:

- **Functional core:** the inner core computing business rules from inputs and returning values; kept pure where possible.
- **Imperative shell:** the outer shell interacting with HTTP, time, randomness, files, databases, logs, and other resources; feeds read data into the core, then executes the resulting write intents/responses.

```mermaid
flowchart LR
    A["HTTP / file / database"] --> B["Shell: read, auth, supply data"]
    B --> C["Core: pure function computes result"]
    C --> D["Shell: transaction, write, respond"]
    D --> E["External systems"]
```

### 14.1. Example: Checking a Borrow Request

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class BorrowDecision:
    allowed: bool
    reason: str
    remaining: int


def decide_borrow(
    available: int,
    quantity: int,
    user_active: bool,
) -> BorrowDecision:
    if available < 0 or quantity <= 0:
        return BorrowDecision(False, "Invalid data", available)
    if not user_active:
        return BorrowDecision(False, "Account locked", available)
    if quantity > available:
        return BorrowDecision(False, "Insufficient copies", available)
    return BorrowDecision(True, "Allowed", available - quantity)


assert decide_borrow(3, 2, True) == BorrowDecision(True, "Allowed", 1)
assert decide_borrow(1, 2, True).allowed is False
```

The core function **does not read the database** and creates no real loan record. It accepts a state snapshot and returns the intended decision.

### 14.2. The Shell Executes Side-Effecting Steps

Pseudocode:

```text
BEGIN TRANSACTION
    Read available copy count and user status
    decision = decide_borrow(available, quantity, user_active)
    If decision.allowed == false:
        ROLLBACK / return business rejection
    If allowed:
        Perform conditional update protecting invariant
        Create loan record within same transaction
        COMMIT
END
```

**Crucial point:** a pure decision based on a **snapshot** cannot by itself prevent two concurrent requests from borrowing the last copy. When the shell writes, the database must still enforce constraints and coordinate transactions appropriately. Correct design is **clear computation + protected updates**, not computing purely and writing blindly.

### 14.3. Why Does This Separation Aid Testing?

We can test `decide_borrow` on fixed inputs **without a database**, without credentials, and without network waits. The shell undergoes integration testing for transactions, connection errors, races, and rollbacks.

If code mixes DB reads, email sending, and fee calculation in one big function, unit tests must mock extensive infrastructure or rely on environment state.

### 14.4. The Pure Core Can Still Be Modules or Classes

A "functional core" does not have to be a single file of top-level functions. It can contain immutable classes, state models, and state transitions. What matters is that **observable behavior of core calculations does not depend on hidden state**.

## 15. Time, Randomness, and External Dependencies as Parameters

A common error is mixing non-deterministic sources directly into rule-calculation functions.

### 15.1. Time

Impure:

```python
from datetime import datetime, timezone


def overdue_hidden(due_at: datetime) -> bool:
    return datetime.now(timezone.utc) > due_at
```

Separated:

```python
from datetime import datetime, timezone


def is_overdue(due_at: datetime, now: datetime) -> bool:
    if due_at.tzinfo is None or now.tzinfo is None:
        raise ValueError("Datetimes must include timezone info")
    return now > due_at


due = datetime(2026, 11, 29, 9, tzinfo=timezone.utc)
now = datetime(2026, 11, 29, 10, tzinfo=timezone.utc)
assert is_overdue(due, now) is True
```

The shell reads the clock once and passes `now` into calculations. This keeps all steps using **one consistent timestamp**, aids testing, and prevents a multi-step workflow from reading different clock values unintentionally.

### 15.2. Randomness

If a function implicitly calls `random`, identical inputs produce different outputs across runs. We can separate it:

```python
def choose_index(length: int, random_index: int) -> int:
    if length <= 0:
        raise ValueError("Empty list")
    if not 0 <= random_index < length:
        raise ValueError("Index out of bounds")
    return random_index
```

The shell or a dedicated component generates the random number, while the core function **validates and uses the supplied value**. Security-sensitive systems require cryptographically secure RNGs; separating dependencies does not mean substituting predictable numbers.

### 15.3. Configuration and Policy Versions

A fee-calculation function should receive the **determined fee schedule** rather than implicitly reading a mutable global variable. When schedules change, historical transactions may need the applied policy version recorded to reproduce past decisions accurately.

Example:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class PricingPolicy:
    daily_fee_vnd: int
    maximum_fee_vnd: int


def fine_vnd(overdue_days: int, policy: PricingPolicy) -> int:
    if overdue_days < 0:
        raise ValueError("Overdue days cannot be negative")
    if policy.daily_fee_vnd < 0 or policy.maximum_fee_vnd < 0:
        raise ValueError("Invalid fee schedule")
    return min(overdue_days * policy.daily_fee_vnd, policy.maximum_fee_vnd)


policy = PricingPolicy(2000, 20_000)
assert fine_vnd(3, policy) == 6000
assert fine_vnd(20, policy) == 20_000
```

When fees change, pass a different policy **input value**, rather than making `fine_vnd` read hidden state.

## 16. Memoization and Caching: Safe Only When Inputs Are Understood

**Memoization** stores results of computed calls to avoid recomputing for identical inputs.

### 16.1. Fibonacci Example

```python
from functools import lru_cache


@lru_cache(maxsize=None)
def fibonacci(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)


assert fibonacci(10) == 55
assert fibonacci(20) == 6765
```

Naive uncached recursive Fibonacci recomputes many subproblems repeatedly; caching computes each `fibonacci(k)` far fewer times at the expense of memory. This is a good example of a **function whose output is determined by its input**.

### 16.2. Caching a Time-Dependent Function Can Be Wrong

```python
from functools import lru_cache
from datetime import datetime, timezone


@lru_cache(maxsize=None)
def current_year_cached() -> int:
    return datetime.now(timezone.utc).year
```

The function takes no parameters yet depends on the clock. The cache can hold a stale value too long and **fail to update** when the year rolls over. A clearer way is passing the chosen timestamp into a `year` calculation or managing cache expiration policies in an outer layer.

### 16.3. Mutable Inputs and Caches

`lru_cache` requires hashable keys per its API contract. A list is unhashable by default, and mutating an object while used as a key violates hash-table assumptions.

Do not force mutable structures into cache keys without understanding lifetimes and equality semantics. Use an immutable representation of the **value**, such as a tuple of suitable hashable elements.

### 16.4. Caching Is a Form of State at the Edge

A computation function can be pure **in its result**, while an internal cache wrapper maintains implementation state. This does not break referential transparency if cache state affects only performance, not observable outputs/behavior.

Still, caching can affect:

- Memory usage and retention limits.
- When errors occur if results are cached.
- Logging/invocation counts.
- How long sensitive data stays in memory.

In system design, separate **pure function semantics** from **optimization and result-caching policies**.

## 17. Immutable Data, Persistent Data Structures, and Structural Sharing

If every update required copying a massive structure, immutability would cost prohibitive time and memory. Functional languages and libraries often use **persistent data structures** to reduce this cost.

**Persistent** here means that after an "update," **previous versions remain usable**. The term does not mean "durably written to disk" as in databases.

### 17.1. Full-Copy Approach

```python
def replace_at(
    items: tuple[int, ...],
    index: int,
    value: int,
) -> tuple[int, ...]:
    if not 0 <= index < len(items):
        raise IndexError("Index out of range")
    return items[:index] + (value,) + items[index + 1:]


old = (10, 20, 30, 40)
new = replace_at(old, 2, 99)

assert old == (10, 20, 30, 40)
assert new == (10, 20, 99, 40)
```

For a tuple of \(n\) elements, this allocates a new tuple holding roughly \(n\) references, typically costing \(O(n)\) time and result memory.

### 17.2. Structural Sharing Instead of Copying Every Node

For example, an **immutable singly linked list** can be prepended with a new node pointing to the old version:

```text
old -> [B] -> [C] -> None
        ^
        |
new -> [A] --+
```

Both versions share the tail `[B] -> [C]`. Because old nodes are **never mutated**, sharing does not alter the old version's contents.

A small Python illustration:

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class Cons(Generic[T]):
    value: T
    tail: Cons[T] | None = None


old = Cons("B", Cons("C"))
new = Cons("A", old)

assert old.value == "B"
assert new.tail is old
```

With this singly linked list, **prepending** allocates only one node and reuses the tail, taking \(O(1)\) time in constant-node-allocation steps.

### 17.3. Persistent Tree Structures

Many persistent trees or vectors allocate **new nodes along the path to the modified position**, sharing the remaining subtrees. If the tree is balanced with suitable branching factor, an update may allocate \(O(\log n)\) new nodes instead of copying all \(n\) elements.

```text
Version 1:                   Version 2:
           Root1                        Root2*
          /     \                       /     \
        Left    Right                 Left   Right*
               /    \                       /    \
             R1      R2                   R1     R2*

Nodes Left and R1 are shared; nodes marked * are newly allocated.
```

Actual complexity depends on the specific structure, tree height, and operation; not every "immutable" container automatically achieves \(O(\log n)\).

### 17.4. Structural Sharing Requires Shared Parts to Be Immutable

If a subtree is referenced by **both versions** and one side can mutate it in place, the old version changes unexpectedly. Thus effective structural sharing depends on shared nodes **never being mutated after publication**.

This connects to **aliasing** in programming generally: sharing references is safer when shared objects disallow mutation.

## 18. Recursion, Folds, and Loops: Related, Not Identical

Functional programming is often taught alongside **recursion**, since a problem can be expressed via solutions to smaller subproblems. However, **a pure function does not have to be recursive**.

### 18.1. Recursive Summation

```python
def sum_recursive(values: tuple[int, ...]) -> int:
    if not values:
        return 0
    return values[0] + sum_recursive(values[1:])


assert sum_recursive((1, 2, 3)) == 6
```

This matches the mathematical definition clearly, yet creating slice tuples `values[1:]` at every step incurs roughly \(O(n^2)\) total copied elements, alongside recursion overhead and stack space. On long sequences, it can hit Python's recursion limit.

### 18.2. Index-Based Recursion Avoiding Slice Copies

```python
def sum_recursive_index(values: tuple[int, ...]) -> int:
    def go(i: int) -> int:
        if i == len(values):
            return 0
        return values[i] + go(i + 1)

    return go(0)


assert sum_recursive_index((1, 2, 3)) == 6
```

No tuple slice is copied per step, so additions are \(O(n)\), yet there are still \(O(n)\) recursive call frames without tail-call optimization.

### 18.3. Loops Inside a Pure Function

```python
def sum_iterative(values: tuple[int, ...]) -> int:
    total = 0
    for value in values:
        total += value
    return total


assert sum_iterative((1, 2, 3)) == 6
```

The function uses local variable `total`, mutates no external objects, and returns a result determined by its input. It runs in \(O(n)\) time and \(O(1)\) auxiliary memory under constant-cost integer addition. For arbitrary-width integers, arithmetic cost also depends on digit representation length.

**Python does not guarantee tail-call optimization**, so avoid very deep recursion merely because other functional languages optimize it.

### 18.4. Fold Is an Abstraction of Accumulation

`sum_iterative` performs a fold for addition with identity 0. When a problem has a simple reduction, `sum`/`any`/`all` or `reduce` can express intent more clearly than hand-written loops.

When a loop must maintain multiple state variables or complex stopping conditions, explicit imperative code inside a pure function can be clearer and faster than forcing everything into a `reduce` with an oversized accumulator.

## 19. Performance: Shorter Expressions Are Not Automatically Faster

Code in a functional style can be easy to reason about, yet performance depends on **specific algorithms and data structures**.

### 19.1. Multiple Intermediate Lists

```python
values = list(range(100_000))

positive = [x for x in values if x > 0]
doubled = [x * 2 for x in positive]
total = sum(doubled)
```

This snippet allocates two intermediate lists `positive` and `doubled`. For large datasets, a generator avoids holding full intermediate sequences in memory:

```python
total_streamed = sum(x * 2 for x in values if x > 0)
assert total_streamed == total
```

This choice **saves memory for intermediate values**, while `values` itself remains in memory since it was already created. If the data source is a streamable iterator, memory can be reduced further by not loading the entire source into RAM.

### 19.2. Short-Circuiting Reduces Work

```python
def first_large(values, threshold):
    return next((x for x in values if x > threshold), None)


assert first_large((1, 5, 9, 3), 7) == 9
assert first_large((1, 5, 3), 7) is None
```

`next` consumes only enough elements to find the first match. Ensure `None` cannot be a valid matching element needing distinction; otherwise use a tagged result or dedicated sentinel.

### 19.3. Repeated Concatenation Can Cost \(O(n^2)\)

```python
def build_slow(parts: tuple[str, ...]) -> str:
    result = ""
    for part in parts:
        result = result + part
    return result
```

In the general model where each concatenation copies the entire accumulated string, total cost can grow quadratically in character count, especially when parts have similar sizes. Some runtimes optimize special cases, yet one should not rely on that everywhere.

```python
def build_join(parts: tuple[str, ...]) -> str:
    return "".join(parts)


assert build_join(("BK-", "127")) == "BK-127"
```

`join` clearly expresses joining many parts and typically avoids allocating quadratic intermediate strings.

### 19.4. Trade-offs Between Immutability and In-Place Updates

| Update strategy | Advantage | Trade-off |
| --- | --- | --- |
| Mutate a list/dict in place | Fewer allocations, efficient operations. | Risks aliasing, mutation-order bugs, concurrency hazards. |
| Create tuple or copied dict | Preserves old version if nested items aren't mutated. | Copying can cost \(O(n)\). |
| Persistent structure with sharing | Preserves old versions, lowers copy cost for some operations. | Higher metadata, algorithmic, and library complexity. |
| Iterator/generator | Avoids storing intermediate results, supports early stop. | Stateful consumption, deferred errors/side effects. |

Big O is only part of the decision: on small datasets, call overhead, allocations, CPU caches, and standard-library C implementations matter too. **Measure on realistic workloads** before concluding which style is faster.

## 20. Functional Style and Concurrency

A practical benefit of pure functions is that concurrent calls **do not need to share mutable state**.

```python
def square(x: int) -> int:
    return x * x
```

Two tasks calling `square(3)` and `square(4)` cannot conflict because the function mutates no shared data. That reduces synchronization complexity for the **pure computation portion**.

### 20.1. No Shared Mutation Does Not Mean Automatic Parallelism

Standard Python `map(square, values)` **does not automatically run across multiple CPU cores**. Parallel execution requires explicit mechanisms like a process pool, thread pool, or parallel computing library, weighing data-transfer overhead and runtime limits.

### 20.2. Results Still Must Be Merged Properly

If data is split into chunks and each task computes a partial result, results must be merged with a compatible combining operation.

For non-overflowing integers without side effects, addition is mathematically associative; chunking and merging is straightforward. With floating-point numbers, different summation orders can yield different rounding results. With order-dependent operations like string concatenation, chunk order must be preserved.

### 20.3. Database Writes Still Need Invariant Protection

Consider the pure function:

```python
def new_available(old: int, borrowed: int) -> int:
    if old < borrowed or borrowed <= 0:
        raise ValueError("Cannot borrow")
    return old - borrowed
```

Two requests reading `old=1` can both compute `new_available(1,1)==0`. If both create loan records, the system breaks.

Therefore:

\[
\text{Pure function}\ \not\Rightarrow\
\text{Automatically safe distributed transactions}.
\]

The write layer must coordinate via **constraints, conditional updates, transactions, locks, or consistency strategies** appropriate to the design.

### 20.4. Immutable State Does Not Automatically Secure Sensitive Data

An immutable object containing an access token is still sensitive information. If improperly cached or logged, the data can still leak. Immutability is a property of **modifiability**, not a policy for **security, retention, or read permissions**.

## 21. Testing Pure Functions with Examples and Properties

An advantage of pure functions is testing without reconstructing an entire environment. Beyond concrete examples, we can state **properties** that must hold across an input domain.

### 21.1. Input–Output Table Testing

```python
def clamp(value: int, low: int, high: int) -> int:
    if low > high:
        raise ValueError("low cannot exceed high")
    return min(max(value, low), high)


assert clamp(-4, 0, 10) == 0
assert clamp(3, 0, 10) == 3
assert clamp(14, 0, 10) == 10
```

The function has no external side effects and depends solely on its parameters. We can test the property:

\[
low\le\operatorname{clamp}(x,low,high)\le high
\quad\text{when }low\le high.
\]

### 21.2. Idempotency Property

A transformation is **idempotent** if applying it twice gives the same result as applying it once:

\[
f(f(x))=f(x).
\]

Simple whitespace-normalization example:

```python
def normalize_spaces(text: str) -> str:
    return " ".join(text.split())


sample = "  Intro   to   algorithms  "
once = normalize_spaces(sample)
twice = normalize_spaces(once)

assert once == "Intro to algorithms"
assert twice == once
```

Not every pure function is idempotent: `double(double(2))=8` differs from `double(2)=4`. **Purity** and **idempotency** are distinct properties.

### 21.3. Non-Mutation of Inputs Property

```python
def sorted_copy(values: tuple[int, ...]) -> tuple[int, ...]:
    return tuple(sorted(values))


before = (4, 1, 3)
after = sorted_copy(before)

assert before == (4, 1, 3)
assert after == (1, 3, 4)
```

Tests can verify input values before and after, though nested mutable structures require deeper checks because **shallow copies** can retain aliases.

### 21.4. Multiset-Preservation Property

A sorting function must neither lose nor invent elements. We can test:

```python
from collections import Counter


values = (3, 1, 3, 2)
ordered = sorted_copy(values)

assert Counter(ordered) == Counter(values)
```

This checks **occurrence-count preservation**. It is stronger than merely asserting `ordered` is non-decreasing, because a function returning `()` is vacuously sorted yet drops all data.

### 21.5. Property-Based Testing Is Not a Complete Proof

Running many randomly generated inputs can uncover counterexamples, yet does not guarantee covering **every** case. For critical invariants, combine tests with type constraints, algorithmic reasoning, and boundary analysis.

### 21.6. Testing Composition

With `normalize_spaces` and a lowercasing function, we can test:

```python
def lower(text: str) -> str:
    return text.lower()


def normalize_label(text: str) -> str:
    return lower(normalize_spaces(text))


assert normalize_label("  DATA   STRUCTURES  ") == "data structures"
```

Each sub-function can be tested individually; composed results still need tests to confirm **ordering and contracts between steps**.

## 22. End-to-End Problem: From JSON Input to Catalog Report

Consider the requirement:

> "Receive a book catalog, validate each record, select titles with available copies, sort by ID, and generate a report of title count and total copies."

This exercises all three core ideas:

1. **Data validation** functions with clear inputs and outputs.
2. Valid data converted into **immutable records**.
3. **Filtering, sorting, summarizing, and formatting** functions composed without mutating source data.

### 22.1. Step A — Choose Target Data Types

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogBook:
    book_id: str
    title: str
    available: int
```

Here `book_id` and `title` are strings and `available` is a non-negative integer. We choose an immutable type across all three fields so transformations cannot silently alter records after validation.

### 22.2. Step B — Validate One Record

```python
def parse_book(value: object) -> CatalogBook:
    if not isinstance(value, dict):
        raise TypeError("Each record must be an object")

    book_id = value.get("book_id")
    title = value.get("title")
    available = value.get("available")

    if not isinstance(book_id, str) or not book_id.strip():
        raise ValueError("book_id must be a non-empty string")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")
    if type(available) is not int or available < 0:
        raise ValueError("available must be a non-negative integer")

    return CatalogBook(
        book_id=book_id.strip(),
        title=title.strip(),
        available=available,
    )
```

Checking `type(available) is int` intentionally rejects `True` as a valid count, because `bool` subclasses `int` in Python. Real systems may also require length limits, code format rules, and checks against authoritative catalog data.

### 22.3. Step C — Validate the Entire Catalog

```python
def parse_catalog(value: object) -> tuple[CatalogBook, ...]:
    if not isinstance(value, list):
        raise TypeError("Catalog must be a JSON array")

    books = tuple(parse_book(item) for item in value)
    ids = [book.book_id for book in books]

    if len(set(ids)) != len(ids):
        raise ValueError("book_id cannot be duplicated")

    return books
```

This returns a **tuple of validated records**. If any record is invalid, it raises an exception before returning; it writes no half-finished data to a database.

In large pure pipelines, one could also return an `Ok/Err` result or structured error list instead of raising exceptions. That choice depends on the system's error contract.

### 22.4. Step D — Single-Purpose Transformations

```python
@dataclass(frozen=True)
class Report:
    titles: int
    copies: int
    lines: tuple[str, ...]


def only_available(
    books: tuple[CatalogBook, ...],
) -> tuple[CatalogBook, ...]:
    return tuple(book for book in books if book.available > 0)


def order_by_id(
    books: tuple[CatalogBook, ...],
) -> tuple[CatalogBook, ...]:
    return tuple(sorted(books, key=lambda book: book.book_id))


def make_report(
    books: tuple[CatalogBook, ...],
) -> Report:
    lines = tuple(
        f"{book.book_id}: {book.title} — {book.available} copies"
        for book in books
    )
    return Report(
        titles=len(books),
        copies=sum(book.available for book in books),
        lines=lines,
    )


def catalog_report(
    books: tuple[CatalogBook, ...],
) -> Report:
    selected = only_available(books)
    ordered = order_by_id(selected)
    return make_report(ordered)
```

Each step has a clear contract:

| Step | Takes in | Returns | Key invariant |
| --- | --- | --- | --- |
| `parse_catalog` | Untrusted data. | Tuple of valid records. | Unique IDs, non-negative counts. |
| `only_available` | Tuple of records. | Tuple of records with `available>0`. | Does not mutate input, preserves relative order. |
| `order_by_id` | Tuple of records. | Tuple sorted ascending by `book_id`. | Neither adds/drops nor alters record contents. |
| `make_report` | Tuple of records. | `Report` record. | `titles` is record count; `copies` is sum of copies. |

### 22.5. Step E — Exercise the Pipeline on Sample Data

```python
import json


payload = """
[
  {"book_id": "BK-103", "title": "Data Structures", "available": 2},
  {"book_id": "BK-102", "title": "Algorithm Theory", "available": 0},
  {"book_id": "BK-101", "title": "Computational Thinking", "available": 3}
]
"""

raw_data: object = json.loads(payload)
books = parse_catalog(raw_data)
report = catalog_report(books)

assert report.titles == 2
assert report.copies == 5
assert report.lines == (
    "BK-101: Computational Thinking — 3 copies",
    "BK-103: Data Structures — 2 copies",
)

assert len(books) == 3              # Validated source data was not filtered in place.
assert books[0].book_id == "BK-103" # Original order was not re-sorted either.
```

The code snippets in Section 22 are designed to be **read and run sequentially from 22.1 through 22.5**. When assembling a standalone file, place imports and type/function definitions before the code that invokes them.

### 22.6. Step F — Keep I/O in the Shell

In a real server, `payload` may arrive from HTTP, a message queue, or a file. The shell must:

1. Read data according to the appropriate protocol.
2. Enforce size limits and authenticate/authorize access.
3. Parse and validate the data contract.
4. Invoke `catalog_report` or equivalent core functions.
5. Write logs, send HTTP responses, export reports, or persist to DB.

`catalog_report` needs no knowledge of HTTP status codes, credentials, sockets, or how the report is delivered to users.

### 22.7. Assumptions That Must Be Stated Explicitly

The example above does **not** automatically address:

- Catalogs too large to load entirely into memory.
- Concurrent inventory updates across multiple services.
- Read permissions per book title.
- Damaged, reserved, or discontinued book statuses.
- Locale-specific collation when titles contain special characters.
- Book ID normalization and post-normalization duplicate detection.

These are additional requirements that may change validation, data models, or shell architecture. Pipeline clarity helps **locate where changes belong**, not claim a short example covers all production needs.

## 23. Common Mistakes and Misconceptions

| Misconception / risky pattern | Why it is wrong or limited | Improvement |
| --- | --- | --- |
| "Functional programming forbids loops." | A function using local variables can still be observationally pure. | Choose whichever loop or fold is clearer and efficient enough. |
| "Using `map` runs in parallel." | Standard Python `map` is a sequential iterator. | Use actual parallel tools when needed and evaluate overhead. |
| "Every lambda is a pure function." | Lambdas can read mutable globals or call side-effecting functions. | Inspect all dependencies of the function. |
| "Not assigning globals guarantees purity." | It can still read the clock, external data, or mutate parameters. | Check hidden inputs and side effects alike. |
| "A pure function must return the same result even if input objects are mutated." | The actual input changed when the mutable object changed. | Clarify input values, snapshots, and ownership. |
| "Tuples make everything inside immutable." | Tuples can hold mutable lists. | Use immutable types at every layer where needed. |
| "`frozen=True` makes an object deeply immutable." | List fields can still be mutated. | Choose immutable field types or copy defensively. |
| "Copying a list once eliminates aliasing." | Shallow copies still share child objects. | Control nested structures and sharing contracts. |
| "Immutability is always more memory-efficient." | Copying large tuples/dicts can cost \(O(n)\). | Consider structural sharing, iterators, or controlled in-place updates. |
| "Using `reduce` always makes code better." | Complex accumulators hurt readability. | Use `sum`, `any`, comprehensions, or loops when clearer. |
| "Any `reduce` can be reordered freely." | Many operations are non-associative or non-commutative. | Analyze the combining operation and ordering constraints. |
| "Float addition is associative like real numbers." | Rounding can alter results under different groupings. | Choose precision policies and test carefully. |
| "Iterators act like lists and can be re-traversed." | Generators/`map`/`filter` are usually single-pass. | Materialize into containers when repeated traversal is needed. |
| "Creating an iterator runs all transformations immediately." | Computation and errors occur at consumption time. | Identify consumption points and resource lifetimes. |
| "A pure core eliminates the need for transactions." | Concurrent requests can still race on shared state. | Guard writes in the DB/coordination layer. |
| "Immutable objects are automatically access-safe." | Sensitive data can still be read or leaked. | Enforce authorization and retention policies separately. |
| "Memoization works for any function." | Clock-, random-, or mutable-state-dependent functions return stale results. | Cache deterministic computations with expiration policies. |
| "Splitting chunks and merging with any operator works." | Requires appropriate associativity; order may matter. | Verify merge conditions and preserve ordering. |
| "Bad input data can just be filtered out." | Can mask invariant violations like negative stock. | Validate first, then filter per query rules. |
| "Fewer lines means easier maintenance." | Nested lambda pipelines are hard to debug and read. | Name steps and intermediate data types. |
| "Pure functions don't need tests." | Formulas can still be wrong despite having no side effects. | Test values, properties, and boundary cases. |

## 24. Practice Exercises and Solutions

### Exercise 1 — Classifying Pure Functions

Classify:

```python
def a(x: int) -> int:
    return x * 2


count = 0


def b(x: int) -> int:
    global count
    count += 1
    return x * 2
```

**Answer:** `a` is pure for valid integer arguments under the model. `b` is impure because it modifies `count`; even though identical inputs return identical numbers, the call has an observable side effect.

### Exercise 2 — Function Reading a Mutable Global

```python
discount = 0.10


def price_after_discount(price: float) -> float:
    return price * (1 - discount)
```

**Question:** why does the hidden dependency hinder testing?

**Solution:** `discount` can be reassigned between calls, changing results for the same `price`. Pass `discount` as a parameter or supply an immutable policy object as input.

### Exercise 3 — Mutating a List vs. Creating a New List

```python
a = [1, 2]
b = a

c = a + [3]
b.append(4)
```

**Answer:** `a == [1,2,4]`, `b is a`, `c == [1,2,3]`. `+` creates a new list; `append` mutates the shared list.

### Exercise 4 — Tuple Containing a List

```python
x = ([1], "ID")
x[0].append(2)
```

**Answer:** valid; `x == ([1,2],"ID")`. A tuple forbids rebinding its slots, yet the inner list remains mutable. Deep immutability requires controlling the type of every element.

### Exercise 5 — Composing Two Functions

Given \(f(x)=x^2\) and \(g(x)=x+3\). Compute \(f(g(2))\) and \(g(f(2))\).

**Answer:** \(f(g(2))=25\), \(g(f(2))=7\). Composition is not generally commutative; transformation order is part of the specification.

### Exercise 6 — Filter Then Map

Given `values=(-2,0,3,5)`. Write an expression returning a tuple of **squares of positive numbers** without mutating `values`.

**Solution:**

```python
values = (-2, 0, 3, 5)
result = tuple(x * x for x in values if x > 0)
assert result == (9, 25)
assert values == (-2, 0, 3, 5)
```

### Exercise 7 — Difference Between `map` and `filter`

Given `(1, 2, 3, 4)`, state the effect on element counts for:

- `map(lambda x: x*2, values)`
- `filter(lambda x: x%2==0, values)`

**Answer:** `map` normally produces one output per consumed input, yielding 4 values `(2,4,6,8)`; `filter` keeps elements matching the predicate, yielding 2 values `(2,4)`. In Python, both directly return iterators that must be consumed to obtain a tuple/list.

### Exercise 8 — Fold Initial Value

On an empty sequence, evaluate:

```python
from functools import reduce

a = reduce(lambda acc, x: acc + x, [], 0)
b = reduce(lambda acc, x: acc * x, [], 1)
```

**Answer:** `a==0`, `b==1`. These are the identity elements for addition and multiplication over suitable numeric domains.

### Exercise 9 — Can `reduce` Be Reordered?

Given `values=(10,3,2)` and subtraction `acc-x`, compare `((10-3)-2)` with `(10-(3-2))`.

**Answer:** 5 and 9. Subtraction is not associative; chunks cannot be split and parenthesized arbitrarily.

### Exercise 10 — Single-Pass Iterator

```python
it = (x + 1 for x in (1, 2))
a = list(it)
b = list(it)
```

**Answer:** `a == [2,3]` and `b == []`. The generator is exhausted. To reuse multiple times, create a fresh iterator from the source or store results in a container.

### Exercise 11 — Timing of Side Effects in `map`

```python
log = []


def f(x):
    log.append(x)
    return x + 1


it = map(f, (1, 2, 3))
```

**Question:** What does `log` contain right after creating `it`, and after `next(it)`?

**Answer:** Initially `[]`; after `next(it)` it is `[1]`. Python's `map` evaluates lazily; `f`'s side effects occur as elements are consumed.

### Exercise 12 — Late Binding in Closures

```python
funcs = [lambda: i for i in range(3)]
values = [f() for f in funcs]
```

**Answer:** typically `values == [2,2,2]` under Python semantics because the lambdas read the shared variable `i` from the comprehension scope. To capture per-iteration value, use `lambda i=i: i`. Do not confuse creating a function with freezing every object it may reference.

### Exercise 13 — Replacing Old State with New State

A state `BookStock("BK-127",3)` needs updating to 2 copies. Why does returning a new `BookStock` make testing easier?

**Solution:** Both before and after states are retained for comparison; the function does not mutate an object held by other code. However, if multiple requests rely on the prior state, the DB layer must still prevent conflicting updates.

### Exercise 14 — Designing Time-Handling Functions

An overdue-check function calls `datetime.now()` internally. Change its interface for easier testing.

**Solution:** Pass `now` as a parameter: `is_overdue(due_at, now)`. The shell obtains the clock under a unified timezone/contract. Tests can supply fixed timestamps.

### Exercise 15 — Error States as Data

An API receives `quantity="3"` while the contract accepts only JSON integers. Should it silently multiply the string by two and return `"33"`?

**Answer:** No. Validate before calculating and return an error result such as `Err("quantity must be int")`, or a structured protocol error. Any implicit type conversion must be an explicit policy, not accidental operator behavior.

### Exercise 16 — Structural Sharing

Given immutable node chain `B -> C`, how can you construct `A -> B -> C` without copying B and C?

**Answer:** Allocate a new node A whose `tail` points to the existing node B. Because B and C are never mutated, the old version stays intact. Prepending can cost \(O(1)\) in newly allocated nodes.

### Exercise 17 — Why Can Recursion Be Slow?

A recursive tuple sum uses `values[1:]` at each step. Why can it take \(O(n^2)\) despite performing only \(n\) additions?

**Answer:** Each slice allocates a tuple containing the tail, copying roughly \(n-1,n-2,\dots,1\) references. Total copies are roughly \(n(n-1)/2\), i.e. \(O(n^2)\) for copying, aside from call overhead.

### Exercise 18 — Two Requests and One Book Copy

Two requests both read stock 1, each calls a pure function returning stock 0, and both create loan records. Why do two loans exist even though the pure function worked properly?

**Answer:** Correct calculation against each snapshot does not replace coordinating writes. The DB must enforce the invariant "at most one active loan per copy" with appropriate constraints and transactions.

### Exercise 19 — Normalization Properties

Given `normalize_spaces` from Section 21, state and test its idempotency property.

**Solution:** For strings in the valid domain, verify `normalize_spaces(normalize_spaces(s)) == normalize_spaces(s)`. Test strings with leading, trailing, and multiple consecutive spaces. The property does not prove adherence to every Unicode/natural-language convention, so a concrete specification is still needed.

### Exercise 20 — Testing Sorting

For a sorting function returning a new tuple, besides "sorted ascending," what properties should be verified?

**Answer:** Preserving element multiplicities (multiset), not mutating the input, and defined behavior on empty or duplicate-containing sequences. `collections.Counter` can compare multisets.

### Exercise 21 — Assigning Steps to Core vs. Shell

Classify:

- Receive HTTP request.
- Check `quantity` is in range 1–5.
- Calculate price from unit price and quantity.
- Read current stock from DB.
- Persist loan record and send confirmation email.

**Answer:** Receiving HTTP, reading DB, and writing DB/sending email belong in the shell. Range validation and price calculation can live in the pure core when depending only on passed-in values. The shell still supplies authoritative data and coordinates transactions as needed.

### Exercise 22 — Limits of an API Returning an Internal List

A function directly returns an internal list to callers. Can it maintain the invariant "list is always sorted ascending" if callers can call `append` arbitrarily?

**Answer:** No guarantee, because callers can mutate the list outside control. Return a tuple/copy or provide a read view plus validated update methods; choose based on performance and write permissions.

### Exercise 23 — Which Structure Fits Better?

A service performs millions of key-based ID lookups, rarely traverses sequentially, and needs fast updates. Must all data use immutable tuples?

**Solution:** No. A dict or suitable hash-table structure can serve exact lookups better; if multi-version snapshots are needed, consider a persistent map. Choose based on query/update patterns and resource budgets, not a dogma that "all data must be immutable."

### Exercise 24 — Is a Pipeline Pure When a Callback Logs?

```python
log = []


def log_and_double(x):
    log.append(x)
    return x * 2


result = list(map(log_and_double, (1, 2)))
```

**Answer:** Observationally impure because the callback mutates `log`. Returning the right `[2,4]` result does not erase the side effect. Separate the pure transformation `double` from shell-level logging if needed.

## 25. Checklist Before Applying Functional Style

| Question | Passing criterion |
| --- | --- |
| Can business rules be expressed as inputs–outputs? | Functions have clear contracts and no hidden external state dependencies. |
| Do functions have side effects? | Computation is separated from logging, network, file, and DB writes. |
| Can input data be mutated? | Appropriate immutability/copy policies exist; aliasing and nested data are checked. |
| Do `tuple`/`frozen` protect deeply enough? | Fields containing mutable lists/dicts have been checked. |
| Do steps match in both types and semantics? | Prior step's postcondition satisfies the next step's precondition. |
| Are filter, map, or fold needed? | Clear syntax chosen; avoid abusing lambdas/`reduce`. |
| Could invalid data arrive? | Validated before filtering; `Err`/exceptions handled per contract. |
| Are lazy iterators used? | Consumption timing, pass count, and resource lifetimes are understood. |
| Are reductions split across chunks? | Associativity and ordering preservation are verified. |
| Is memoization used? | Only deterministic inputs are cached; memory and expiration are managed. |
| Are immutable copy costs high? | Structural sharing, generators, and benchmarks are considered. |
| Is deep recursion used? | Runtime stack limits and slice costs are checked. |
| Are authoritative state updates performed? | Shell uses transactions/constraints, not just pure snapshots. |
| Are multiple requests/threads running? | Unintended shared mutable state is avoided; synchronization added where needed. |
| Is sensitive data involved? | Access control and retention policies are handled independently of immutability. |
| Are property-based tests present? | Non-mutation, algebraic properties, and edge cases are tested. |
| Is code maintainable? | Steps have meaningful names without hiding errors/effects in long pipelines. |

## 26. Summary

Functional programming treats a program as a **composition of data transformations** with clear input–output contracts. Three foundational ideas reinforce one another:

- **Pure functions** eliminate hidden dependencies and side effects: identical valid inputs produce identical outputs without altering state observable by other components.
- **Immutable data** prevents old state from unexpected mutation; updates produce new values/versions. Watch out for aliasing, mutable objects nested inside tuples/frozen dataclasses, and copy costs.
- **Composing transformations** builds larger programs from small steps like normalizing, validating, filtering, mapping, sorting, and summarizing. Both the type and **semantics** of a prior step's output must fit the next step's input.

Higher-order functions, `map`, `filter`, `reduce`, closures, and generators are common **tools**, not automatic guarantees of purity or correctness. Recursion is not mandatory either: a function using loops and local variables can be pure if it produces no observable side effects.

In real systems, keep **I/O, time, randomness, and transactions** at controllable boundaries. The pure core computes decisions or next states, while the write layer preserves **data invariants under concurrency**. Good software is not software completely devoid of state, but software whose **state and side effects are explicitly represented, owned, tested, and managed**.

When designing a function or pipeline, ask: **"Which inputs does the output depend on? Are any objects or resources mutated beyond the return value? Is the old data still trustworthy after this step? Are transformations composed in the right order under matching contracts? Which layer owns the remaining side effects?"** Answering those questions enables applying functional programming pragmatically alongside algorithms, data structures, and reliable software architecture.
