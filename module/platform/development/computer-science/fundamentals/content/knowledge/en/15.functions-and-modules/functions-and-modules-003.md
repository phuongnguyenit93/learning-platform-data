# Parameters, Return Values, and Explicit Dependency Passing

Suppose a learning platform needs to record that a learner has completed a lesson. The simplest approach is writing a function `complete_lesson`. However, one implementation might **fetch the learner ID from a global variable**, **read the current time from the system clock**, **query the database**, and **send notifications** directly inside the function. Another approach receives the learner ID, lesson ID, and required components through an explicit interface, then returns a specified result.

Both can produce the same outcome in a single run. Yet the second approach is usually **easier to understand, test, adapt across execution environments, and verify for correctness**, because it has fewer hidden dependencies. The key lies in **parameters**, **return values**, and **how dependencies are passed**.

This lesson belongs to the **Functions and Modules** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. The module builds computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity, while connecting those concepts to how programs run on operating systems, networks, databases, and real-world problems. Examples use **Python 3.10+**, though the design principles apply across many languages.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish a **parameter** in a function definition from an **argument** at a call site.
2. Design a **function contract** specifying preconditions, postconditions, return values, and side effects.
3. Correctly use **positional** arguments, **keyword** arguments, parameters with **default values**, `*args`, `**kwargs`, plus `/` and `*` markers in Python signatures.
4. Distinguish **returning a value** from **printing to output**, **mutating input objects**, and **raising exceptions**.
5. Understand how parameter names bind to objects in Python; accurately predict **mutation**, **rebinding**, **aliasing**, and mutable default-value bugs.
6. Recognize **explicit** and **hidden** dependencies, especially clocks, databases, networks, files, randomness, and environment variables.
7. Pass dependencies via **objects, functions, or abstract interfaces**, rather than forcing business logic to construct every resource itself.
8. Organize modules by responsibility, place side-effect boundaries, and write isolated, repeatable tests.
9. Evaluate trade-offs regarding correctness, complexity, reusability, performance, and safety under concurrency.

## 2. Functions as Interfaces with Contracts

At a basic level, a function describes how to transform **inputs** into **outputs**. In real programs, functions can also mutate state and interact with external systems.

Example function checking whether a learner met the minimum passing score:

```python
def passed(score: float, threshold: float) -> bool:
    return score >= threshold


assert passed(8.0, 5.0) is True
assert passed(3.0, 5.0) is False
```

Contract of `passed`:

- **Inputs:** `score` and `threshold` are two comparable numbers.
- **Output:** a Boolean value, true if `score ≥ threshold`.
- **Side effects:** does not mutate input objects, performs no I/O or external state access.
- **Determinism:** identical input values produce identical results under the chosen arithmetic model.

In practice, value bounds, `NaN` handling, rounding rules, and whether scores lie within allowed ranges must also be clarified. A typed signature **does not replace a complete business specification**.

### 2.1. Preconditions and Postconditions

Example function computing completion rate:

```python
def completion_rate(completed: int, total: int) -> float:
    if (
        isinstance(completed, bool)
        or isinstance(total, bool)
        or not isinstance(completed, int)
        or not isinstance(total, int)
        or total <= 0
        or not 0 <= completed <= total
    ):
        raise ValueError("Require 0 <= completed <= total and total > 0")

    return completed / total


assert completion_rate(3, 4) == 0.75
assert completion_rate(0, 10) == 0.0
```

**Preconditions:** `total > 0` and `0 ≤ completed ≤ total`, both true integers (rejecting Booleans). **Postconditions:** returns the exact ratio `completed/total`, within `[0,1]`. Inputs violating preconditions are rejected with `ValueError`.

Do not silently assume `total=0` yields 0 or 100. That is a business decision that must be stated at the **contract boundary**.

### 2.2. Pure Functions vs. Functions with Side Effects

| Aspect | Pure function | Function with side effects |
| --- | --- | --- |
| Result depends on | Explicit inputs | May depend on external state/sources |
| Changes external state | No | Possibly |
| Examples | Compute ratio, filter into a new collection | Write DB, send HTTP, write file |
| Testing | Usually just supply inputs and compare outputs | Must control or observe interactions |
| Reuse | Often convenient inside algorithms | Must consider environment and call order |

Functions with side effects are not wrong: programs must persist data, send notifications, and read files. The goal is to **make those effects explicit and place them at appropriate boundaries**.

## 3. How Parameters Differ from Arguments

**Parameters** appear in a function definition, acting as placeholder names for data the function will receive. **Arguments** are the expressions or values supplied at the time the function is called.

```python
def calculate_score(correct: int, total: int) -> float:
    return correct / total


result = calculate_score(8, 10)
assert result == 0.8
```

In this example:

- `correct`, `total` are **parameters**.
- `8`, `10` are **arguments**.
- `0.8` is the **return value**, bound to the name `result`.

To read code more clearly, distinguish "the parameters the function expects" from "the arguments the caller passes," even if the two words are used loosely in casual conversation.

### 3.1. Each Call Creates Its Own Name Scope

```python
def add_bonus(score: int, bonus: int) -> int:
    new_score = score + bonus
    return new_score


score = 70
updated = add_bonus(score, 5)

assert score == 70
assert updated == 75
```

`new_score` is a local name within the function call. Binding names inside the function does not rebind `score` in the caller's scope. However, if the argument is a mutable object, **mutating that object itself** can be observed by the caller; Section 8 analyzes this in detail.

### 3.2. Inputs Should Express Business Meaning

Compare:

```python
# Easy to mix up positions since both arguments are numbers.
def f(a: int, b: int) -> bool:
    return a >= b


# Clearer meaning.
def meets_threshold(score: int, minimum_score: int) -> bool:
    return score >= minimum_score
```

Function names and parameter names are **part of the readable interface**. They do not guarantee correctness, yet they reduce cognitive load for callers and maintainers.

## 4. Positional and Keyword Arguments

Python lets ordinary parameters be passed by **position** or by **name (keyword)**:

```python
def format_progress(learner_id: str, completed: int, total: int) -> str:
    return f"{learner_id}: {completed}/{total}"


a = format_progress("sv-01", 3, 5)
b = format_progress(
    total=5,
    learner_id="sv-01",
    completed=3,
)

assert a == b == "sv-01: 3/5"
```

With keyword arguments, written order does not determine parameter binding. However, a parameter cannot be supplied **twice**, nor can ordinary positional arguments appear after keyword arguments.

### 4.1. When Should Keyword Arguments Be Preferred?

Calls containing multiple values of the same type are prone to argument-swapping bugs:

```python
def create_window(start: int, end: int, limit: int) -> tuple[int, int, int]:
    return start, end, limit


window = create_window(start=10, end=20, limit=100)
assert window == (10, 20, 100)
```

Keyword arguments are especially helpful for **Boolean flags**, **thresholds**, **timeouts**, **retries**, **formatting options**, or clearly named dependencies.

### 4.2. Do Not Change Parameter Meaning Based on Call Style

A well-designed API should not behave differently depending on whether a caller passes the same values positionally or by keyword. Those two mechanisms are merely **ways of mapping arguments to parameters**; function semantics should tie to parameter names and values unless an API intentionally separates distinct parameter kinds.

## 5. `/` and `*` in Signatures: Defining Passing Modes

Python supports categorizing parameters:

- **Positional-only**: appearing before `/`.
- **Positional-or-keyword**: ordinary parameters.
- **Keyword-only**: appearing after a bare `*` or after `*args`.

```python
def build_report(
    learner_id: str,
    /,
    course_id: str,
    *,
    include_details: bool = False,
    max_items: int = 20,
) -> dict[str, object]:
    return {
        "learner": learner_id,
        "course": course_id,
        "include_details": include_details,
        "max_items": max_items,
    }


report = build_report(
    "sv-01",
    course_id="cs-fundamentals",
    include_details=True,
    max_items=50,
)

assert report["learner"] == "sv-01"
assert report["max_items"] == 50
```

In this signature:

| Parameter | Valid passing style |
| --- | --- |
| `learner_id` | Positional-only |
| `course_id` | Positional or keyword |
| `include_details` | Keyword-only |
| `max_items` | Keyword-only |

`build_report(learner_id="sv-01", course_id="cs-fundamentals")` is invalid because `learner_id` is positional-only. `build_report("sv-01", "cs-fundamentals", True)` is invalid because `include_details` is keyword-only.

### 5.1. Design Rationale

**Positional-only** parameters are useful when parameter names are implementation details or the interface models a familiar mathematical operation. **Keyword-only** parameters highlight important options, avoid ordering dependencies, and reduce the risk of misordering arguments of the same type.

Do not force one style onto every API. For long-lived public functions, choosing `/` and `*` is also a decision about **compatibility when evolving signatures**.

## 6. Default Values and Shared Mutable-Object Bugs

Default values simplify calls:

```python
def greeting(name: str, *, prefix: str = "Hello") -> str:
    return f"{prefix}, {name}!"


assert greeting("Lan") == "Hello, Lan!"
assert greeting("Lan", prefix="Welcome") == "Welcome, Lan!"
```

**In Python, default value expressions are evaluated when the function is defined**, not recreated on every call. This matters especially for mutable lists, dictionaries, or sets.

### 6.1. A Classic Anti-Pattern

```python
def bad_add_lesson(lesson: str, completed: list[str] = []) -> list[str]:
    completed.append(lesson)
    return completed


first = bad_add_lesson("cs-01")
second = bad_add_lesson("logic-01")

assert first == ["cs-01", "logic-01"]
assert second == ["cs-01", "logic-01"]
assert first is second
```

Both calls omitting `completed` mutate **the same default list object**. An author might expect `first` to remain `["cs-01"]`, yet the second call altered it.

### 6.2. Fixing with a `None` Sentinel

```python
def add_lesson(
    lesson: str,
    completed: list[str] | None = None,
) -> list[str]:
    if completed is None:
        completed = []
    completed.append(lesson)
    return completed


first = add_lesson("cs-01")
second = add_lesson("logic-01")

assert first == ["cs-01"]
assert second == ["logic-01"]
assert first is not second
```

Calls omitting a list create a fresh list. **However, if a caller explicitly passes an existing list, the function still mutates that list in place.** Thus fixing the default bug does not automatically make the function pure.

### 6.3. When `None` Is Also a Valid Value

To distinguish "omitted," "`None` passed," and "another value passed," use a dedicated sentinel:

```python
_MISSING = object()


def describe_optional(value: object = _MISSING) -> str:
    if value is _MISSING:
        return "Not provided"
    if value is None:
        return "Provided with value None"
    return f"Provided: {value!r}"


assert describe_optional() == "Not provided"
assert describe_optional(None) == "Provided with value None"
```

A sentinel is **an object with unique identity**. Compare using `is` rather than `==` so it does not depend on how another object defines equality.

## 7. `*args` and `**kwargs`: Collecting and Forwarding Arguments

`*args` collects remaining positional arguments into a tuple; `**kwargs` collects remaining keyword arguments into a dict. These are **common naming conventions**, not special keywords beyond the `*` and `**` syntax.

```python
def record_call(*args: object, **kwargs: object) -> tuple:
    return args, kwargs


positionals, keywords = record_call(
    "sv-01", "cs-01", source="mobile", retry=False
)

assert positionals == ("sv-01", "cs-01")
assert keywords == {"source": "mobile", "retry": False}
```

### 7.1. Unpacking Tuples/Lists and Dicts at Call Sites

```python
def calculate(a: int, b: int, *, scale: int = 1) -> int:
    return (a + b) * scale


numbers = (2, 3)
options = {"scale": 4}

assert calculate(*numbers, **options) == 20
```

`*numbers` unpacks into positional arguments; `**options` unpacks into keyword arguments. Keys unpacked via `**` into a regular signature must be valid string parameter names; passing the same parameter twice raises `TypeError`.

### 7.2. Do Not Overuse Variadic Arguments

A public function written as:

```python
# Unclear for a business API:
# def complete_lesson(*args, **kwargs):
#     ...
```

does not tell readers whether it needs **learner ID**, **lesson ID**, **repository**, **clock**, or which options. When the contract is known, **explicitly named parameters** catch bugs earlier and improve IDE/type-checker support.

`*args` and `**kwargs` are useful for **wrappers**, general utilities, or APIs that genuinely accept flexible argument counts. For business functions, prefer signatures expressing their responsibilities.

## 8. Object Passing in Python: Mutation vs. Rebinding

In Python, a function call binds parameter names to the **objects passed in**. There is no automatic deep copy of arguments. Nor does rebinding a parameter inside a function rebind a variable in the caller.

### 8.1. Mutating a Shared Object

```python
def append_lesson(completed: list[str], lesson: str) -> None:
    completed.append(lesson)


lessons = ["cs-01"]
alias = lessons

append_lesson(lessons, "logic-01")

assert lessons == ["cs-01", "logic-01"]
assert alias == lessons
assert alias is lessons
```

`append` mutates the list in place. Because both caller and function hold references to the same list, state observed outside changes.

### 8.2. Local Rebinding Does Not Change the Caller's Binding

```python
def replace_local(items: list[int]) -> None:
    items = [9, 9]  # Rebinds local name items to a new list.


numbers = [1, 2]
replace_local(numbers)
assert numbers == [1, 2]
```

If that line were `items[:] = [9, 9]`, the original list would be mutated. Two statements look quite similar yet have different state contracts.

### 8.3. Returning New Results While Preserving Inputs

```python
def with_lesson(completed: frozenset[str], lesson: str) -> frozenset[str]:
    return completed | {lesson}


before = frozenset({"cs-01"})
after = with_lesson(before, "logic-01")

assert before == frozenset({"cs-01"})
assert after == frozenset({"cs-01", "logic-01"})
```

The function creates a **new set value** rather than mutating a variable holding the old set. This is a clean way to separate **logical state transitions** from **publishing the new state**.

### 8.4. Semantics Table

| Action | Is old object mutated? | Do callers holding aliases see the change? |
| --- | --- | --- |
| `items.append(x)` | Yes | Yes |
| `items[0] = x` | Yes | Yes |
| `items = [x]` inside function | No | No |
| `items = items + [x]` | Does not mutate old list | Not via old alias |
| `items += [x]` on list | Usually updates list in place | Yes |
| Returning new tuple/frozenset | Does not mutate old value | No |

**Immutability** does not mean "a variable cannot be reassigned": `count = count + 1` rebinds the name to a new integer without mutating the old integer object.

## 9. Return Values vs. Printing and Side Effects

`return` **hands back a value** to the caller and ends the current function call. `print` writes text to **standard output**, typically for display or debugging; it is not a substitute for returning a result.

```python
def print_score(score: int) -> None:
    print(f"Score: {score}")


def format_score(score: int) -> str:
    return f"Score: {score}"


result = format_score(85)
assert result == "Score: 85"
```

`print_score(85)` has no explicit `return`, so Python returns `None`. The caller does not receive `"Score: 85"` as the call's value, even though a user sees it on screen.

### 9.1. Early Returns

```python
def grading_label(score: int) -> str:
    if score < 0 or score > 100:
        raise ValueError("Score must be in 0..100")
    if score >= 85:
        return "Excellent"
    if score >= 70:
        return "Good"
    if score >= 50:
        return "Pass"
    return "Fail"


assert grading_label(90) == "Excellent"
assert grading_label(75) == "Good"
assert grading_label(50) == "Pass"
assert grading_label(49) == "Fail"
```

Each `return` exits the function, avoiding nested `else` blocks after returning guards. Still, ensure **every valid path** returns a value matching the contract's type and semantics.

### 9.2. Falling Off Without `return` Means `None`

```python
def maybe_result(ok: bool) -> str | None:
    if ok:
        return "success"
    # No return in False branch -> None.


assert maybe_result(True) == "success"
assert maybe_result(False) is None
```

Here `None` is **intentionally permitted** by the return type. If callers expect a string in every case, a branch missing `return` is a contract bug, not a valid default.

## 10. One Return Value, Multiple Pieces of Information

Python can return a tuple containing multiple values:

```python
def divmod_nonnegative(a: int, b: int) -> tuple[int, int]:
    if a < 0 or b <= 0:
        raise ValueError("Require a >= 0 and b > 0")
    return a // b, a % b


quotient, remainder = divmod_nonnegative(17, 5)
assert (quotient, remainder) == (3, 2)
```

This returns **one tuple object**, which the caller **unpacks** into two names. When there are many fields or distinct meanings that are easy to mix up, consider a **named-field record**.

### 10.1. Result Records with `dataclass`

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class GradeSummary:
    total_items: int
    correct_items: int
    passed: bool


def summarize_grade(
    correct: int, total: int, *, required_ratio: float = 0.6
) -> GradeSummary:
    if total <= 0 or not 0 <= correct <= total:
        raise ValueError("Require 0 <= correct <= total and total > 0")
    if not 0.0 <= required_ratio <= 1.0:
        raise ValueError("required_ratio must be in [0,1]")

    return GradeSummary(
        total_items=total,
        correct_items=correct,
        passed=(correct / total >= required_ratio),
    )


summary = summarize_grade(7, 10, required_ratio=0.7)
assert summary.total_items == 10
assert summary.correct_items == 7
assert summary.passed is True
```

Named result records **reduce field-order mistakes** and scale cleanly with documentation. `frozen=True` mainly blocks ordinary attribute reassignment; it **does not deeply freeze** nested mutable lists/dicts inside the record.

### 10.2. Normal Outcomes vs. Errors

Avoid using sentinel values like `-1`, empty string, or `None` for errors if they can also be **valid data** without an unambiguous rule distinguishing them.

Three common representations:

- **Raise exceptions:** contract-violating inputs or failed I/O operations.
- **Optional value:** return `T | None` when "not found" is a normal scenario.
- **Status result record:** holds `ok`, payload, and error details under a uniform interface.

No single option fits every API. What matters is that callers understand how the **success path**, **no-data path**, and **error path** differ.

## 11. Types in Signatures: A Promise to Readers, Not Automatic Runtime Validation

Python supports **type hints** to express parameter and return types:

```python
def find_lesson(
    lessons: list[str], target: str
) -> int | None:
    for index, lesson in enumerate(lessons):
        if lesson == target:
            return index
    return None
```

`int | None` states that the result is an integer index or `None`. However, **the Python interpreter does not automatically reject mistyped arguments just because annotations exist**. Combine static type checkers, runtime validation at data boundaries, and tests.

### 11.1. Use Abstract Types When Concrete Operations Are Unneeded

If a function only reads sequentially, `Sequence[str]` may fit better than `list[str]`:

```python
from collections.abc import Sequence


def count_items(lessons: Sequence[str]) -> int:
    return len(lessons)


assert count_items(["a", "b"]) == 2
assert count_items(("a", "b", "c")) == 3
```

If it only iterates, `Iterable[str]` is a broader contract; if it needs `len` or `lessons[i]`, choose an interface offering those operations. **Do not pick an overly broad type if the code actually needs more capabilities.**

### 11.2. Types Do Not Replace Domain Checks

`score: float` does not state the score is in `[0,100]`; `total: int` does not state it is positive; `learner_id: str` does not guarantee the learner ID exists.

A solid contract typically covers:

1. **Structural types:** what shape is the data?
2. **Domain constraints:** which values are valid?
3. **Cross-parameter relations:** `completed ≤ total`, `start ≤ end`.
4. **Error semantics:** how are violated conditions handled?

## 12. What Is Explicit Dependency Passing?

A **dependency** is a component a function or module needs to perform its job. It can be:

- A **configuration value**: passing threshold, required lesson set.
- A **time source**: current clock.
- An **ID or random generator**.
- A **data store**: repository, database, file.
- A **notification channel**: email, HTTP, message broker.
- A **logger** or metrics collector.

**Explicit dependency passing** means a component **receives** the capabilities it needs via function parameters, constructor arguments, or a published interface, rather than silently discovering and constructing every resource internally.

### 12.1. Example of a Hidden Dependency

```python
from datetime import datetime, timezone


def make_message_hidden(learner_id: str) -> str:
    # Directly reads the real clock inside.
    now = datetime.now(timezone.utc)
    return f"{learner_id} at {now.isoformat()}"
```

The output for the same `learner_id` varies with execution time. That is fine if current time is required, yet it makes tests asserting an exact output string fragile.

### 12.2. Passing the Timestamp as a Parameter

```python
from datetime import datetime, timezone


def make_message(
    learner_id: str, *, recorded_at: datetime
) -> str:
    return f"{learner_id} at {recorded_at.isoformat()}"


fixed_time = datetime(2026, 1, 2, 9, 30, tzinfo=timezone.utc)
assert make_message(
    "sv-01", recorded_at=fixed_time
) == "sv-01 at 2026-01-02T09:30:00+00:00"
```

`make_message` now solely **formats provided data**. The caller decides **which timestamp** is used and can pass the exact same timestamp across multiple steps of a business transaction.

### 12.3. Two Ways to Supply Dependencies

| Approach | Example | When appropriate |
| --- | --- | --- |
| Pass a **value** | `recorded_at=datetime(...)` | Only a single datum is needed for the call |
| Pass a **capability/behavior** | `clock.now()` or `get_now()` | The function must actively request time during execution |
| Pass a **service interface** | `repository.get/save` | Multiple operations and stateful resource lifecycles |

Do not inject a heavy object graph when a simple integer suffices. The goal is **reducing hidden dependencies**, not maximizing abstraction at all costs.

## 13. Passing a Function as a Dependency

In Python, functions are first-class values. Passing a function is a lightweight way to inject substitutable behavior into an algorithm.

### 13.1. Passing a Pricing Strategy

```python
from collections.abc import Callable, Iterable


def total_cost(
    items: Iterable[int],
    *,
    price_of: Callable[[int], int],
) -> int:
    total = 0
    for item_id in items:
        total += price_of(item_id)
    return total


prices = {101: 20, 102: 35, 103: 50}
assert total_cost(
    [101, 103],
    price_of=lambda item_id: prices[item_id],
) == 70
```

`total_cost` does not need to know whether prices come from a **dict, cache, or database**. It only expects a behavior: given an item ID (here an integer), return an integer unit price.

However, if `price_of` calls the network or has side effects, **the aggregate function is no longer pure** at runtime and outputs can vary across runs. Passing dependencies makes dependencies explicit; it does not turn an external resource into a pure function.

### 13.2. Passing a Policy Instead of Confusing Flags

```python
from collections.abc import Callable, Sequence


def select_scores(
    scores: Sequence[int],
    *,
    accept: Callable[[int], bool],
) -> list[int]:
    return [score for score in scores if accept(score)]


scores = [30, 60, 75, 90]
assert select_scores(
    scores,
    accept=lambda score: score >= 70,
) == [75, 90]
```

This is **passing behavior** (*higher-order function*), not necessarily a complex dependency injection framework. It lets the traversal algorithm reuse an explicitly passed **selection rule**.

### 13.3. Passed Callables Can Also Carry State

A closure can read/write variables enclosed in surrounding scope; a callable object can hold counters or caches. Thus, **"accepting a callback" does not guarantee absence of side effects**. If purity or thread safety is required, specify it in the **callback's contract** and test it.

## 14. Running Case Study: Completing a Lesson with a Repository and Clock

Consider the use case: learner `sv-01` marks `logic-01` completed. The system must:

1. Verify the lesson ID exists in the valid lesson catalog.
2. Read the learner's current progress.
3. If the lesson is already completed, **do not write again** and do not increment the version.
4. If not yet completed, build new progress adding the lesson, update timestamp, and increment version by one.
5. Ask the repository to save the new state, checking the prior version.

A hard-to-test design lets the business function **connect to the DB directly** and **read the system clock directly**:

```python
# Sketch — avoid using directly in application logic:
#
# def complete_lesson_hidden(learner_id, lesson_id):
#     db = create_production_connection()
#     current = db.query(learner_id)
#     updated_at = datetime.now(timezone.utc)
#     ...
#     db.save(...)
#
# Design flaw: connection and clock are hidden inside business logic.
```

Instead, we pass **repository** and **clock** via keyword-only parameters. This preserves persistence requirements while separating **business decisions** from **infrastructure provisioning**.

### 14.1. Defining an Immutable State Record

```python
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Protocol


@dataclass(frozen=True)
class Progress:
    learner_id: str
    completed: frozenset[str]
    version: int = 0
    updated_at: datetime | None = None
```

`completed` uses a `frozenset` of lesson-ID strings, so constructing a new state never mutates the previous version's completed lessons in place. `version` supports conflict detection on save. `updated_at` updates only when an actual change occurs.

**Model boundary:** this is an illustrative record, not a full production progress-tracking model. For instance, it omits grades, submission history, permissions, course metadata, and certificate rules.

### 14.2. Defining Required Capabilities via `Protocol`

```python
class ProgressRepository(Protocol):
    def get(self, learner_id: str) -> Progress:
        """Load progress; raise KeyError if missing."""
        ...

    def save(
        self,
        progress: Progress,
        *,
        expected_version: int,
    ) -> None:
        """Persist if current version still matches expected_version.

        Must raise an error on conflict; never silently overwrite.
        """
        ...


class Clock(Protocol):
    def now(self) -> datetime:
        """Return current timestamp."""
        ...
```

`ProgressRepository` and `Clock` describe **the operations business logic needs**, without tying immediately to PostgreSQL, SQLite, an HTTP API, files, or a specific clock library. This is moderate-scale **dependency on abstractions**.

In Python, `Protocol` supports **structural typing**: objects implementing matching methods satisfy the protocol without explicit inheritance. Static type checkers primarily enforce this; **annotations do not fully verify interface behavior at runtime**.

### 14.3. Business Logic Receiving Explicit Dependencies

```python
def complete_lesson(
    learner_id: str,
    lesson_id: str,
    *,
    catalog: frozenset[str],
    repository: ProgressRepository,
    clock: Clock,
) -> Progress:
    """Record new progress; return saved or existing Progress.

    repository and clock dependencies are supplied by the caller.
    """
    if not isinstance(learner_id, str) or not learner_id:
        raise ValueError("Invalid learner_id")
    if (
        not isinstance(lesson_id, str)
        or not lesson_id
        or lesson_id not in catalog
    ):
        raise ValueError("lesson_id not in catalog")

    current = repository.get(learner_id)
    if current.learner_id != learner_id:
        raise ValueError("Repository returned mismatched learner_id")
    if not current.completed <= catalog:
        raise ValueError("Progress data inconsistent with catalog")
    if current.version < 0:
        raise ValueError("Invalid progress version")

    # State-level idempotency: do not re-save if already completed.
    if lesson_id in current.completed:
        return current

    proposed = replace(
        current,
        completed=current.completed | {lesson_id},
        version=current.version + 1,
        updated_at=clock.now(),
    )
    repository.save(
        proposed,
        expected_version=current.version,
    )
    return proposed
```

Reading the signature immediately reveals all inputs:

- `learner_id`, `lesson_id`: business data.
- `catalog`: allowed lesson catalog.
- `repository`: progress persistence capability.
- `clock`: time source.

The `*` forces dependencies to be passed **by keyword**, preventing mix-ups across objects playing different roles.

### 14.4. Invariants and Postconditions

Let `C` be the set of completed lessons and `U` be the valid catalog set. If `C ⊆ U` and `x ∈ U`, then:

```text
C' = C ∪ {x}
⇒ C' ⊆ U
⇒ C ⊆ C'.
```

Hence the update **never loses previously completed lessons** and stays within the catalog. If x is already in C, `C' = C`; the function skips saving to uphold content and version idempotency.

**Important:** `repository.save` is designed to report version conflicts. If the real implementation does not perform that check **atomically**, explicit parameters alone cannot prevent lost updates across multiple processes.

## 15. Implementing Dependencies and Testing Without a Database

One benefit of `ProgressRepository` is providing an in-memory **fake** for testing. A fake simulates essential behavior without needing a live DB connection.

### 15.1. Fake Repository and Fixed Clock

```python
class VersionConflict(Exception):
    pass


class InMemoryProgressRepository:
    def __init__(self, records: dict[str, Progress]) -> None:
        self._records = dict(records)
        self.read_calls = 0
        self.save_calls = 0

    def get(self, learner_id: str) -> Progress:
        self.read_calls += 1
        return self._records[learner_id]

    def save(
        self,
        progress: Progress,
        *,
        expected_version: int,
    ) -> None:
        current = self._records[progress.learner_id]
        if current.version != expected_version:
            raise VersionConflict("Data was already updated")
        if progress.version != expected_version + 1:
            raise ValueError("Proposed version is not sequential")
        self._records[progress.learner_id] = progress
        self.save_calls += 1


class FixedClock:
    def __init__(self, instant: datetime) -> None:
        self._instant = instant
        self.calls = 0

    def now(self) -> datetime:
        self.calls += 1
        return self._instant
```

This fake models **sequential** execution. The "read current version" and "write" steps inside `save` **are not lock-protected**; thus it is **not** thread-safe or multi-process-safe. Its purpose is testing the **business contract** before separately testing DB adapters.

### 15.2. Testing the Success Path

Snippets in Section 15 assume the Section 14 definitions exist in the same context:

```python
catalog = frozenset({"cs-01", "logic-01", "db-01"})
original = Progress(
    learner_id="sv-01",
    completed=frozenset({"cs-01"}),
)
repo = InMemoryProgressRepository({"sv-01": original})
fixed = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
clock = FixedClock(fixed)

updated = complete_lesson(
    "sv-01",
    "logic-01",
    catalog=catalog,
    repository=repo,
    clock=clock,
)

assert original.completed == frozenset({"cs-01"})
assert original.version == 0
assert updated.completed == frozenset({"cs-01", "logic-01"})
assert updated.version == 1
assert updated.updated_at == fixed
assert repo.get("sv-01") == updated
assert repo.save_calls == 1
assert clock.calls == 1
```

Tests do not need to **fake or patch the OS clock**. Passing a `FixedClock` returning a fixed timestamp yields exact, repeatable results.

### 15.3. Testing Idempotency

```python
same = complete_lesson(
    "sv-01",
    "logic-01",
    catalog=catalog,
    repository=repo,
    clock=clock,
)

assert same is updated
assert repo.save_calls == 1    # No second write.
assert clock.calls == 1       # Did not fetch new time when unchanged.
```

This is **idempotency of the state transition** for an already-completed lesson. It does not mean the whole system automatically achieves **exactly-once processing** under network failures; event emission and acknowledgments still require separate design.

### 15.4. Testing Invalid Input Before Touching the Repository

```python
reads_before = repo.read_calls

try:
    complete_lesson(
        "sv-01",
        "unknown-lesson",
        catalog=catalog,
        repository=repo,
        clock=clock,
    )
except ValueError:
    pass
else:
    raise AssertionError("Must reject lesson not in catalog")

assert repo.read_calls == reads_before
assert repo.save_calls == 1
```

The test confirms that **validating inputs before touching infrastructure** avoids unnecessary I/O. Depending on the domain, some checks must still occur **after reading** current state.

### 15.5. System Clock Supplied Only at the Boundary

```python
class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)
```

In production, the **composition root** selects `SystemClock`. In tests, it swaps in `FixedClock` **without changing `complete_lesson`**.

## 16. Dependency Injection Is a Way of Providing Dependencies, Not Just a Library

**Dependency injection (DI)** means a component **receives** needed dependencies from outside rather than creating or looking them up implicitly inside. Common forms include:

| Form | How it works | When appropriate |
| --- | --- | --- |
| **Function/parameter injection** | Pass `repository=...` at call time | Pure or lightly stateful business functions |
| **Constructor injection** | Pass dependencies when instantiating an object | A service reuses the same dependencies across methods |
| **Setter/property injection** | Assign dependencies after object creation | Swappable config, though uninitialized state must be guarded |
| **Factory injection** | Pass a capability to create resources on demand | Each task needs its own resource session |

You do not need a **DI container** or framework to practice DI. A Python call supplying `repository` and `clock` cleanly is already DI.

### 16.1. Constructor Injection for a Service

```python
class ProgressService:
    def __init__(
        self,
        repository: ProgressRepository,
        clock: Clock,
        catalog: frozenset[str],
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._catalog = catalog

    def complete(self, learner_id: str, lesson_id: str) -> Progress:
        return complete_lesson(
            learner_id,
            lesson_id,
            catalog=self._catalog,
            repository=self._repository,
            clock=self._clock,
        )


service = ProgressService(repo, clock, catalog)
assert service.complete("sv-01", "logic-01") == updated
```

Dependencies live inside the service instance and are reused across method calls. **Callers do not need to pass `repository` and `clock` on every call** when they are stable dependencies of the service.

### 16.2. Relationship Diagram

```mermaid
flowchart TD
    ENTRY["Composition root"] --> SERVICE["ProgressService"]
    ENTRY --> CLOCK["SystemClock / FixedClock"]
    ENTRY --> REPO["DB Repository / Fake Repository"]
    SERVICE --> LOGIC["complete_lesson"]
    LOGIC --> IREPO["ProgressRepository (Protocol)"]
    LOGIC --> ICLOCK["Clock (Protocol)"]
    REPO -. implements .-> IREPO
    CLOCK -. implements .-> ICLOCK
```

The diagram separates **logic consuming interfaces** from **concrete implementations**. Arrows do not imply all objects live in one process or every feature requires heavy class hierarchies.

### 16.3. Do Not Inject Dependencies Where There Is No Responsibility

For instance, `completion_rate` only needs two numbers. Forcing it to take `repository`, `logger`, `http_client`, and `clock` to "match a framework" bloats its interface and creates useless coupling.

**Principle:** pass the **minimum capabilities** needed for the task; existing values should not be turned into services just to mimic an architectural pattern.

## 17. Composition Root: Wiring Infrastructure to Logic

The **composition root** is the boundary where the program selects concrete implementations, initializes resources, and connects them to business functions/services.

In an application:

```text
Application startup
    |
    +-- Read config, validate environment variables
    +-- Create repository connections/adapters
    +-- Create clock, logger, HTTP client
    +-- Assemble ProgressService(repository, clock, catalog)
    +-- Run handlers/APIs/jobs
    +-- Close resources on shutdown
```

Business functions see only **provided dependencies**, without needing to know how to read DB passwords from the environment, open connections, or configure loggers.

### 17.1. Running Locally Without a Real DB

```python
def run_example() -> Progress:
    local_catalog = frozenset({"cs-01", "logic-01"})
    local_repo = InMemoryProgressRepository({
        "sv-01": Progress(
            learner_id="sv-01",
            completed=frozenset({"cs-01"}),
        )
    })
    local_clock = FixedClock(
        datetime(2026, 11, 1, 12, tzinfo=timezone.utc)
    )
    service = ProgressService(
        local_repo,
        local_clock,
        local_catalog,
    )
    return service.complete("sv-01", "logic-01")


assert "logic-01" in run_example().completed
```

**Having a composition root does not mean dependencies must be global.** An initialization function can create the needed objects and pass them directly to components with matching lifecycles.

### 17.2. Where Resources Are Allocated Is Also Where Disposal Must Be Planned

DB connections, HTTP clients, files, and transactions are not mere parameters: they have **resource lifecycles**.

```python
# Sketch: use the real library's context manager.
#
# with open_repository(config) as repository:
#     service = ProgressService(
#         repository=repository,
#         clock=SystemClock(),
#         catalog=catalog,
#     )
#     handle_requests(service)
#
# Exiting `with` closes the repository per the adapter's contract.
```

Do not open a new connection per simple calculation, nor hold a single transaction open inside a global singleton if that lifecycle breaks concurrency or resource cleanup.

## 18. Should a Function Return a Result or Perform an Action Directly?

Sometimes it helps to separate a function **deciding what to do** from a function **executing the external effect**.

For example:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Notification:
    learner_id: str
    subject: str
    message: str


def compose_notification(
    learner_id: str,
    lesson_title: str,
) -> Notification:
    return Notification(
        learner_id=learner_id,
        subject="Lesson completed",
        message=f"You have completed: {lesson_title}",
    )


notification = compose_notification(
    "sv-01", "Propositional Logic"
)
assert notification.learner_id == "sv-01"
assert "Propositional Logic" in notification.message
```

`compose_notification` **returns data describing the notification** without sending an email. Another component can decide to send it via email, push it to a queue, or store it in history.

### 18.1. Benefits of Separating Decision from Execution

- Content-generation logic is testable purely by **inputs and outputs**.
- The delivery component can be swapped per environment.
- When delivery fails, the program holds a **notification descriptor** ready to retry or log.
- Permission checks, rate limits, and logging can be standardized at the I/O boundary.

### 18.2. You Cannot Undo External Effects by Rebinding Variables

Suppose an email sends successfully and then the DB update raises an exception. Recreating an old `Progress` object **does not recall the sent email**.

When a workflow must coordinate multiple systems, you may need **transactions**, the *outbox pattern*, compensating actions, or idempotency keys. DI makes dependencies **visible and swappable**, yet **does not automatically ensure atomicity across DB and network**.

## 19. Exceptions, Not-Found Results, and Infrastructure Errors

A function can fail for three distinct groups of reasons:

1. **Invalid inputs per contract:** empty lesson ID, out-of-range rate, negative size.
2. **Valid query, missing item:** searching for a learner absent from a dataset, element not found.
3. **Operational errors:** exhausted DB connections, network timeouts, write conflicts, permission denied.

Do not collapse all cases into `return None` if callers then cannot tell whether to **display "not found,"** **fix input data**, or **retry**.

### 19.1. Example Optional Value for Search

```python
def find_first(
    values: list[str], target: str
) -> int | None:
    for index, value in enumerate(values):
        if value == target:
            return index
    return None


assert find_first(["A", "B"], "B") == 1
assert find_first(["A", "B"], "C") is None
```

Here `None` means **element not found**, with no I/O or infrastructure errors involved. If the list itself might be invalid, specify a separate validation policy.

### 19.2. Do Not Assume Write Failure Means Nothing Was Written

A DB write over the network might **have been accepted by the server** before the client lost the response. Catching the error and retrying blindly can create **duplicate records** or emit multiple events.

Design **idempotency**, current-state checks, request identifiers, or transactions depending on the operation. A solid repository interface documents **error and retry semantics** in its contract, not merely the method name `save`.

### 19.3. Do Not Swallow All Exceptions

```python
# Dangerous if semantics are unclear:
# try:
#     repository.save(progress)
# except Exception:
#     return progress
#
# Reports "success" even though save may have failed.
```

Catch only error categories with a defined recovery path. If there is no safe recovery, let the exception propagate to an appropriate application layer to log and return an accurate error response.

## 20. Versioned State and Concurrent Updates

Two requests can read the same progress `version=7` and compute two different new states:

```text
Initial state: {cs-01}, version 7

A reads version 7, adds logic-01 -> proposes version 8
B reads version 7, adds db-01    -> proposes version 8

If B overwrites after A:
  the logic-01 update can be lost.
```

An immutable `Progress` object gives each request its **own state snapshot**, yet does not solve **who is allowed to commit the next version to official storage**.

### 20.1. Version-Checking Contract in the DB

Illustrative SQL statement:

```sql
UPDATE course_progress
SET completed_payload = :payload,
    updated_at = :updated_at,
    version = :expected_version + 1
WHERE learner_id = :learner_id
  AND version = :expected_version;
```

The repository must check the **number of updated rows**. If 0, distinguish missing record from version conflict per the contract; never treat 0 updated rows as success.

Inside an appropriate transaction, `version = expected_version` and incrementing the version execute together as **one atomic DB update**. The Section 15 fake only simulates version checking **in a single sequential thread**.

### 20.2. Handling Conflicts

If an operation can be reapplied:

1. Reload the latest state.
2. Check whether the request has already been applied.
3. If not, compute a new proposed state from the fresh version.
4. Attempt to save under bounded retry and timeout policies.

Retries must account for **side effects**: if an email was sent before saving, retrying can send multiple emails. Place transaction and notification boundaries carefully.

### 20.3. Explicit Dependencies Do Not Guarantee Thread Safety

Even when a service receives `repository` and `clock` via constructor injection, sharing **one non-thread-safe repository across threads** can still corrupt state. DI contracts must clarify:

- Can the dependency be **shared**, or must it be created per request?
- Does it hold internal **mutable state**?
- Are reads/writes **synchronized** or transactionally scoped?
- When does the dependency's lifecycle end?

## 21. Module Boundaries: Expose Interfaces, Hide Implementations

A **module** is a code organization unit grouping related functions, classes, and constants that other parts **import**. In Python, a `.py` file is typically a module. Yet "splitting into many files" **does not automatically produce good design**; what matters is responsibility and dependency direction.

One responsibility split for the progress example:

| Conceptual component | Primary responsibility |
| --- | --- |
| `domain` | Lesson completion rules, progress invariants |
| `ports` | `ProgressRepository`, `Clock` interfaces |
| `adapters` | Concrete DB, clock, HTTP, logger implementations |
| `application` | Orchestrating operations, errors, transactions per use case |
| `entrypoint` | Creating concrete dependencies, starting the app, handling requests |

This is an **illustrative responsibility map**, not a mandate to create matching directories or files in every project. For small programs, one module with well-named functions can be clearer than many layers.

### 21.1. Avoiding Circular Imports

If A imports B and B imports A to call an initialization helper, module loading can fail with a **partially initialized module** error. A design smell worth checking is business logic importing the "application startup" module just to grab a repository or configuration.

A clean separation:

```text
entrypoint -> application -> domain/ports
entrypoint -> adapters    -> ports

domain and ports do not import entrypoint
```

**Dependency direction** is cleaner when concrete components depend on interfaces published by business logic, rather than business logic importing every concrete adapter.

### 21.2. Do Not Perform Heavy I/O at Module Import Time

```python
# Avoid placing this at module top level if only importing:
#
# repository = connect_to_production_database()
# start_background_worker()
#
# Merely importing in a test could open a DB connection
# or start a worker unexpectedly.
```

Assemble dependencies and trigger startup actions **explicitly at the entrypoint**. A standalone script commonly uses:

```python
def main() -> None:
    print("Starting program with concrete configuration")


if __name__ == "__main__":
    main()
```

This snippet illustrates a **script guard**; in a server or framework, the entrypoint may be invoked differently. The guard does not make I/O safe if other imported modules already executed top-level side effects.

## 22. Configuration, Secrets, and Time Sources Are Also Dependencies

Not every dependency should be a complex service object. Configuration can often be **validated once at the boundary** and passed to functions that use it:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class GradingPolicy:
    pass_threshold: float
    max_attempts: int


def classify_attempt(
    score: float,
    *,
    policy: GradingPolicy,
) -> str:
    if score >= policy.pass_threshold:
        return "passed"
    return "retry"


policy = GradingPolicy(pass_threshold=60.0, max_attempts=3)
assert classify_attempt(75.0, policy=policy) == "passed"
```

**Example limitation:** `classify_attempt` only uses `pass_threshold` and does not enforce `max_attempts`. In a real app, whoever constructs `GradingPolicy` must validate `0≤pass_threshold≤100`, `max_attempts≥0`, types, and rounding rules.

### 22.1. Pass Validated Data Instead of Reading Environment Variables Everywhere

A business module should not call `os.getenv("PASS_THRESHOLD")` on every invocation if that value is **stable application config**. A more manageable flow:

1. Entrypoint reads environment variables.
2. Validates presence, types, and valid ranges.
3. Builds a config record.
4. Passes config to components needing it.

If the app uses **dynamic configuration**, specify when new versions are read and how updates synchronize; never assume every reference automatically sees a consistent snapshot.

### 22.2. Do Not Put Secrets in Logs or Error Messages

Credentials, tokens, and API keys are sensitive data. When supplied to an adapter:

- Limit the **scope** of components permitted to access them.
- Never print, serialize, or log raw secrets.
- Prefer secret managers and proper rotation mechanisms.
- Never bury credential usage inside unrelated computation functions.

DI clarifies **which component receives access**, though it does not itself enforce authorization, encryption, or secure secret storage.

## 23. Dependency Injection, Service Locators, and Globals

Compare two ways a function locates a repository:

```python
# Hidden dependency approach (sketch):
#
# def complete_hidden(learner_id, lesson_id):
#     repo = global_services.get("progress_repository")
#     ...

# Explicit dependency approach:
#
# def complete_explicit(
#     learner_id, lesson_id, *, repository: ProgressRepository
# ):
#     ...
```

A **service locator** is a pattern where a component fetches dependencies from a central registry. It may have a role at certain infrastructure bootstrap points, yet if **every business function queries a global service registry**, signatures stop showing what functions actually require.

### 23.1. Harms of Hidden Dependencies

- Reading the signature does not reveal DB or clock access.
- Tests must mutate or *patch* global state.
- Test execution order can leak state across tests.
- Running two distinct configurations in one process becomes hard.
- Resource lifecycles become unclear.

### 23.2. Not Every Global Variable Is Bad

An immutable constant like `MAX_SCORE = 100` expressing a **fixed domain rule** can be completely reasonable at module scope. The problem is **implicitly depending on mutable state or external capabilities**, especially dependencies that vary by environment, request, or test.

You do not need to inject standard math operators or fixed constants. Distinguish **effectful/configurable dependencies** from **stable, unchanging concepts**.

## 24. Return Values and Side Effects in Recursive Algorithms

Recursion also uses parameters to **carry subproblem state** and return values to **combine results**.

### 24.1. Passing Subproblem Size

```python
def factorial(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n == 0:
        return 1
    return n * factorial(n - 1)


assert factorial(0) == 1
assert factorial(5) == 120
```

Each call has a **local parameter n** and returns the subproblem result. Under a unit-cost arithmetic model, time is `T(n)=T(n-1)+Θ(1)=Θ(n)` and stack depth is `Θ(n)`. For large integers, bit-level multiplication cost and Python's recursion limit must be considered separately.

### 24.2. Avoid Unnecessary Global State Accumulation

```python
# Avoid using a global total variable to compute:
# global_total = 0
# def sum_rec(values, i):
#     global global_total
#     ...
```

Return the subproblem result instead:

```python
def sum_recursive(values: tuple[int, ...], i: int = 0) -> int:
    if i == len(values):
        return 0
    return values[i] + sum_recursive(values, i + 1)


assert sum_recursive((2, 3, 5)) == 10
```

This function assumes initial `i` satisfies `0≤i≤len(values)`; the example omits full validation if callers pass invalid i. For long sequences, iteration avoids stack limits and fits better.

### 24.3. Passing Dependencies in Recursion

If a recursive algorithm needs an external **evaluation rule**, pass that rule via a parameter and forward it unchanged down recursive calls. Still, ask:

- Does every recursive call truly need to hit an external service?
- Can we **load the data once** in the orchestration layer and recurse over pure data?
- Does the dependency carry mutable state or caches needing synchronization?

Querying a database at **every node of a recursion tree** can trigger huge numbers of queries. A clean interface does not guarantee good performance if the I/O interaction model is wrong.

## 25. Cost of Parameters and Return Values

When passing an object reference in Python, an ordinary call **does not copy the entire list/object**. Thus passing an n-element list as a parameter does not inherently incur `Θ(n)` cost.

```python
def count_lessons(lessons: list[str]) -> int:
    return len(lessons)


lessons = ["cs-01", "logic-01"]
assert count_lessons(lessons) == 2
```

However, if the function **iterates**, **copies**, or **serializes** the contents, cost scales with size:

| Operation in Python | Typical cost |
| --- | --- |
| Passing a list reference to a function | `O(1)` for passing itself in the standard model |
| `len(list)` | `O(1)` |
| `list.copy()` | `O(n)` for n top-level elements |
| `tuple(list)` | `O(n)` to build a new tuple from the list |
| `sum(numbers)` | `O(n)` additions |
| Returning an already-constructed list | Does not copy elements merely due to `return` |
| Deep copying | Depends on the object graph; may be large or unsupported |

### 25.1. Returning Mutable Structures and Ownership

```python
def get_items_bad() -> list[str]:
    # Sketch: directly returns module's shared list.
    return shared_items
```

If `shared_items` is a module-level mutable list, callers can mutate shared state unexpectedly. When publishing an interface:

- Return a **copy** if callers should mutate independently.
- Return a **tuple/frozenset** when appropriate for an immutable snapshot.
- Return a **read-only view**, clearly distinguishing a **live changing view** from an **independent snapshot**.
- Expose controlled mutation methods instead of returning internal structures directly.

Data ownership is part of the function contract, not just a memory optimization concern.

### 25.2. Cost of Real Dependencies

Calling `clock.now()`, querying a DB, sending HTTP, or reading from disk each have distinct costs and failure modes. When analyzing:

```text
T_total =
  T_logic
  + T_repository
  + T_clock
  + T_network_or_storage (if any)
```

This is a **conceptual cost breakdown**, not a fixed wall-clock formula under parallelism. Measure and analyze **actual operations** instead of treating every Python line as an identical `O(1)` step.

## 26. Common Mistakes in Function Interface Design

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Swapping same-typed parameters | Wrong business logic with no type error | Clear names, keyword-only parameters where helpful |
| Using `[]` or `{}` as default value | Calls share one mutable default object | Use `None` or a sentinel and allocate fresh inside |
| Thinking parameter rebinding changes caller's variable | Wrong predictions of state | Distinguish rebinding from mutation |
| Confusing `print` with return value | Caller receives `None` instead of data | Use `return` to hand back results |
| Missing `return` on some branch | Unexpected `None` output | Ensure every path satisfies the contract |
| Multi-field tuples hard to remember | Unpacking values in wrong positions | Use named-field records |
| Assuming type hints validate inputs at runtime | Out-of-domain data enters function | Validate at runtime at trust boundaries |
| Returning internal mutable lists | Callers mutate shared state | Define ownership; return copies or immutable data |
| Business function reads clock/DB/config directly | Behavior and tests tied to environment | Inject dependencies or pass values from outside |
| Catching all exceptions and returning success | Silent DB/network failures; fake success | Handle only understood errors; preserve accurate status |
| Trusting fake repositories to prove real DB safety | Fakes omit concurrency, transactions, network errors | Write adapter and integration tests separately |
| Injecting every service into every function | Bloated interfaces, excessive coupling | Pass only minimal needed capabilities |
| Pulling dependencies from global registry everywhere | Hidden dependencies, order-dependent tests | Wire dependencies at the composition root |
| Opening connections at module import time | Importing triggers I/O or opens resources | Defer to entrypoint/explicit lifecycle |
| Assuming DI automatically provides atomicity | Lost updates or duplicate writes still occur | Use transactions, versioning, idempotency |
| Failing to define resource lifecycles | Leaked connections, using closed objects | Whoever creates/owns resources must ensure cleanup |

## 27. Practice Exercises with Solutions

### Exercise 1 — Identify Parameters, Arguments, and Results

**Prompt:** Given:

```python
def multiply(a: int, b: int) -> int:
    return a * b


answer = multiply(6, 7)
```

Identify parameters, arguments, and return value.

**Answer:** `a` and `b` are **parameters**; `6` and `7` are **arguments**. The call returns `42`, bound to `answer`.

### Exercise 2 — Keyword Arguments

**Prompt:** Given `def span(start: int, end: int, *, inclusive: bool=False): ...`, is `span(2, 8, True)` valid? Write a valid call.

**Answer:** Invalid because `inclusive` is **keyword-only**. Call `span(2, 8, inclusive=True)` or `span(start=2, end=8, inclusive=True)`.

### Exercise 3 — The `/` Marker

**Prompt:** Given `def f(x, /, y): return x + y`, is `f(x=1,y=2)` valid?

**Answer:** No; `x` is positional-only. `f(1, y=2)` is valid and returns 3.

### Exercise 4 — Mutable Default Values

**Prompt:** What do two calls `collect("A")`, `collect("B")` produce for `def collect(x, items=[]): items.append(x); return items`?

**Answer:** The default list **is shared** across calls: both results point to the same final list containing `["A","B"]`. Fix by defaulting to `items=None` and creating a fresh list when `items is None`.

### Exercise 5 — Rebinding or Mutation?

**Prompt:** A function receives a list `items`, executes `items = items + [1]`, and returns nothing. Does the caller's original list change?

**Answer:** No. The expression builds a new list and **rebinds the local parameter name**; the caller still references the old list. To give the caller the new value, `return items` and assign it; to mutate in place, document the side effect explicitly.

### Exercise 6 — `return` vs. `print`

**Prompt:** `def show(x): print(x)`. What does `y=show(5)` receive?

**Answer:** `print` writes 5 to standard output, while `y is None`. To hand 5 back to the caller, use `return x`.

### Exercise 7 — Designing Search Results

**Prompt:** A function finding an element's position in a list must return `None` if absent. Why must 0 never be used as the "not found" signal?

**Answer:** Index **0** is a valid position for the first element. Use `int | None` or a dedicated status result type so "absent" is never confused with index 0.

### Exercise 8 — Passing a Clock

**Prompt:** A message-formatting function calls `datetime.now()` inside, making output strings unstable in tests. Suggest a fix.

**Answer:** Pass `recorded_at` as a keyword-only parameter, or pass a `Clock` with a `now()` method. Provide a fixed timestamp in tests and use the system clock at the composition root in production.

### Exercise 9 — Fake Repositories

**Prompt:** Lesson-completion logic accepts a `repository` with `get` and `save`. Why does an in-memory dict fake speed up tests yet fail to prove the real DB won't suffer lost updates?

**Answer:** A fake tests business logic without real infrastructure, latency, or setup overhead. However, it may omit **transactions, concurrency conflicts, network errors, timeouts, and DB constraints**. Separate adapter and integration tests are required.

### Exercise 10 — No-Op Case

**Prompt:** A learner already completed `logic-01` and the same request arrives again. Per Section 14's contract, should the function increment `version` or call `clock.now()`?

**Answer:** **No.** The function returns the current state without re-saving or updating the timestamp; tests can assert `save_calls` and `clock.calls` do not increase.

### Exercise 11 — Version Conflict

**Prompt:** A and B both read `version=7`, both intending to write `version=8`. After A commits first, how should B be handled?

**Answer:** The repository must **reject writing with `expected_version=7`** when the current version is already 8. If business rules allow retries, B reloads state, recomputes changes, and writes against the new version—never overwriting unconditionally.

### Exercise 12 — Choosing Abstraction Level

**Prompt:** A function only evaluates `score >= threshold`. Should we inject a repository, HTTP client, clock, and logger?

**Answer:** No. Passing `score` and `threshold` suffices unless further requirements exist. Minimal dependencies keep the function readable, testable, and reusable.

### Exercise 13 — Data vs. Capability

**Prompt:** A function must build a report for a **previously fixed timestamp**. Should it take `recorded_at` or `Clock`?

**Answer:** If the business case uses an **already-determined timestamp**, passing the `recorded_at` value directly is a simpler, cleaner interface. Only pass `Clock` when the function must **actively query time** during processing.

### Exercise 14 — Fixing Hidden Dependencies

**Prompt:** `notify(learner_id)` directly reads globals `MAILER` and `CURRENT_COURSE`. Propose a clearer signature.

**Reference answer:**

```python
from typing import Protocol


class Mailer(Protocol):
    def send(self, recipient: str, message: str) -> None:
        ...


def notify(
    learner_id: str,
    *,
    course_id: str,
    mailer: Mailer,
) -> None:
    message = f"Notification for {learner_id}, course {course_id}"
    mailer.send(learner_id, message)
```

Here `recipient` is just a learner ID for illustration; a real email system needs **valid recipient addresses, sending permissions, formatting, retries, and error handling**. The main point is passing both `course_id` and `mailer` explicitly instead of reading globals.

### Exercise 15 — Mutable State of Returned Objects

**Prompt:** A function directly returns its internal list `self._items`. The caller runs `result.clear()`. What can happen?

**Answer:** The internal list is cleared due to **aliasing**, even though the owning object provided no delete operation in its official API. Return a tuple, copy, or appropriate read interface; distinguish **snapshots** from **live views**.

### Exercise 16 — Network Errors vs. Missing Data

**Prompt:** `find_learner` returns `None` when a learner does not exist. If the DB query times out, should it return `None`?

**Answer:** Generally **no**: a timeout does not prove the record does not exist. Raise an operational error or return a distinct error status so callers can decide whether to retry, alert, or log.

## 28. Function and Module Design Checklist

Before publishing a function in a module, check:

1. Does the **function name** clearly describe the action or computed value?
2. Do **parameters** express all truly needed data and dependencies?
3. Should same-typed parameters that are easy to swap be **keyword-only**?
4. Do any **default values** create accidentally shared mutable objects?
5. Are **"omitted,"** **"provided `None`,"** and normal values distinguished when needed?
6. Are **input types and domains** documented and validated at appropriate boundaries?
7. Do all **return paths** satisfy the contract, including empty and error cases?
8. Do callers need to know if the **function mutates passed objects**?
9. Does the function implicitly read the **clock, environment variables, global state, files, network, or DB**?
10. Can a dependency be a **simple value or small callback** instead of a large service?
11. Does the business module depend on **interfaces** rather than directly importing production adapters?
12. Does the **composition root** manage resource creation and cleanup?
13. Can tests pass a **fixed clock**, **fake repository**, or **fake notifier** for repeatable assertions?
14. Do tests verify **no unnecessary side effects occur**, especially on idempotent/no-op repeats?
15. Under concurrent requests, are there **transaction/version/synchronization** mechanisms matching the contract?
16. Have we avoided confusing **passing fake tests** with **proving real DB/network adapters safe**?
17. Have we accounted for **copying, serialization, I/O, and allocation** costs?
18. Have we avoided **import-time I/O** and circular dependencies between modules?

### Quick Reference Table

| Concept | Key point |
| --- | --- |
| **Parameter** | Input placeholder name in the function definition |
| **Argument** | Value/expression supplied at the call site |
| **Positional argument** | Mapped by position |
| **Keyword argument** | Mapped by parameter name |
| **Keyword-only** | Parameters after `*`, must be passed by name |
| **Positional-only** | Parameters before `/`, must be passed by position |
| **Mutable default** | Can be shared across calls if mutated in place |
| **Return** | Hands a value back to the caller, unlike `print` |
| **Mutation** | Modifying the contents of an existing object |
| **Rebinding** | Binding a name to a different object |
| **Aliasing** | Multiple names/references pointing to the same object |
| **Dependency** | Data, behavior, or resource a component needs |
| **Dependency injection** | Supplying dependencies from outside instead of implicit lookup/creation |
| **Protocol/port** | Interface describing capabilities required by logic |
| **Adapter** | Concrete implementation of an interface via DB, file, HTTP, clock |
| **Composition root** | Where concrete implementations and their lifecycles are wired |
| **Fake** | Substitutable test implementation modeling required behavior |
| **Idempotency** | Repeating an operation produces no further state change per contract |
| **Optimistic concurrency** | Writing only if the current version matches the previously read version |

## 29. Conclusion

**Parameters** specify the data and capabilities a function needs; **return values** specify what information it hands back to the caller. A solid function contract also states **valid domains, side effects, mutable state, and error behavior**. In Python, understanding positional/keyword parameters, default values, `*args`, `**kwargs`, mutation, and rebinding prevents subtle bugs even in short functions.

**Explicit dependency passing** is the next step toward structured programs: instead of letting business logic silently hit a DB, clock, global variable, or network, we pass needed **values**, **callbacks**, or **interfaces** into functions or services. This enables fake-based testing, isolates side effects, makes runtime environments swappable, and clarifies module boundaries.

However, DI does not replace **input validation, transactions, synchronization, idempotency, resource management, or performance analysis**. Those must still be designed and verified against the system's contracts. By choosing **small, clear-intention interfaces**, returning **meaningful values**, and keeping **dependencies visible**, learners can build components that are easy to reason about, test, and scale from standalone algorithms to services running over operating systems, networks, and databases.
