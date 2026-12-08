# Imperative Programming and Describing State-Changing Steps

Suppose a learning platform is recording the number of lessons completed by a user. Initially, the learner has completed 3 lessons. When they mark a new lesson as completed, the system must check that the lesson belongs to the course, has not been recorded before, then update the set of completed lessons and recalculate progress. **The state before differs from the state after**, and the execution order of steps affects the outcome.

This is the characteristic perspective of **imperative programming**: describing a program through **commands to execute** to transition a system from one state to another. Instead of merely stating "the desired result," the code also specifies **which data to read, which variables to assign, how to branch, how many times to loop, and when to perform side effects**.

In the **Programming Styles** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module, this lesson builds foundations from computational thinking, logic, and data representation to execution on the operating system, network, and database. We use Python 3 for examples, while the core principles also appear in C, Java, JavaScript, Go, and many other languages.

After this lesson, you will be able to:

- Explain what **program state**, **commands**, and **state transitions** are.
- Read and write imperative code with assignments, sequences, conditionals, loops, and function calls.
- Construct an **execution trace**, state a **loop invariant**, and reason about termination and correctness.
- Distinguish **variable reassignment**, **object mutation**, **I/O side effects**, and **persistent data changes**.
- Identify risks when state-changing steps encounter exceptions, concurrent execution, or network boundaries.
- Compare the imperative style with the **declarative style** without confusing code style with storage technology or deployment architecture.

## 1. What Question Does Imperative Programming Answer?

Consider the requirement: "Compute the total minutes studied in a list of study sessions." One solution in the imperative style:

~~~python
durations = [20, 35, 15]
total = 0

for minutes in durations:
    total = total + minutes

assert total == 70
~~~

The program does not just say the result is 70. It specifies a **procedure**:

1. Create a variable `total` with value 0.
2. Take each duration one by one.
3. Update `total` with its old value plus the current duration.
4. After traversing the list, use `total` as the result.

At each step, we can ask: **what value does the variable have before this statement, and what value does it have after?**

### 1.1. The Essence Is Not the `for` Syntax

An imperative program can use `for`, `while`, assignment statements, functions, and objects. However, what distinguishes it is **describing computation as a sequence of actions operating on state**. Functions calling each other, objects holding mutable data, and file operations can all be part of this style.

**A program with an `if` statement is not automatically "purely imperative," and a program using `map` is not automatically "purely functional."** A language can support multiple styles; many applications intentionally combine them.

### 1.2. Why Is It Still Widely Used?

Imperative programming is convenient when you need to:

- Control the **order of operations** according to a procedure.
- Update state with a clear owner.
- Interact with resources and devices: files, memory, sockets, databases.
- Implement algorithms with loops, mutable data structures, or in-place update operations.
- Describe **validate–execute–handle error** steps at the application layer.

It also carries risk: when state is modified in too many places, readers struggle to know when a variable may change. Therefore, what needs to be learned is not only **writing commands**, but **controlling the process of state change**.

## 2. Abstract Model: State, Command, and Transition

At a simple level, **state** \(S\) is the set of information sufficient to determine the behavior of the next step of the program. A command \(c\) transforms the initial state into a new state:

\[
\langle c,S\rangle\longrightarrow S'.
\]

In a multi-step context, one can use:

\[
S_0\xrightarrow{c_1}S_1
\xrightarrow{c_2}S_2
\xrightarrow{c_3}\cdots\xrightarrow{c_n}S_n.
\]

This is a **model for reasoning**, not a claim that every language is implemented with literally one simple state table. An operating system and runtime may have a heap, call stack, registers, threads, files, and many other states.

### 2.1. What Does State Include?

Depending on the problem, \(S\) may contain:

| Part of state | Example | Can be changed by |
| --- | --- | --- |
| Values of local variables | `count = 3`, `index = 5` | Assignment |
| Objects in memory | List of lessons, profile dictionary | `append`, element update |
| Execution position | Next statement in a loop | Branching, calls, `return` |
| Call stack | Which function is waiting on a subcall | Function call, return |
| File state | Content, read/write position | I/O calls |
| Database state | Committed records and versions | Transactions |
| Network state | Connections, sent requests, responses | Sockets, protocols |

For a very small program, we might consider only **local variables**. But for real programs, saying "no variable is modified" is not enough to conclude "state does not change": a function can still send an HTTP request or write a file.

### 2.2. Local State and External State

~~~python
def calculate_next_count(current: int) -> int:
    return current + 1


def append_line(path: str, line: str) -> None:
    with open(path, "a", encoding="utf-8") as file:
        file.write(line + "\n")
~~~

`calculate_next_count` takes a value and computes a new value without observable side effects under its contract. `append_line` modifies **the contents of a file** outside the scope of local variables. Both can be called from an imperative program; we must distinguish **computation results** from **effects during execution**.

### 2.3. State Is Not Necessarily a Single Mutable Object

A Python variable can be reassigned to reference a new object without modifying the old object. Conversely, two variables can reference the same list and observe changes caused through the other variable.

Therefore, when modeling \(S\), we must distinguish:

- **Mapping from variable names to objects**.
- **Contents of the objects**.
- **External resources/side effects**.

This is especially important in Python, JavaScript, and Java because programs commonly work through **references to objects**.

## 3. Three Basic Control Structures

Most imperative algorithms use three fundamental ways of combining commands:

1. **Sequence:** execute step A then step B.
2. **Selection:** choose a branch based on a condition.
3. **Iteration:** repeat a block of statements based on a condition or count.

### 3.1. Sequence

~~~python
subtotal = 100
discount = 20
final_price = subtotal - discount

assert final_price == 80
~~~

A subsequent statement can read a value produced by an earlier statement. **Changing the order** does not always preserve the result.

~~~python
balance = 100
balance = balance - 30
balance = balance * 2

assert balance == 140
~~~

If we multiply by 2 first and then subtract 30, the result is 170. This is an example where **statement order is part of the semantics**.

### 3.2. Selection

~~~python
score = 78

if score >= 80:
    grade = "Excellent"
elif score >= 50:
    grade = "Pass"
else:
    grade = "Fail"

assert grade == "Pass"
~~~

With an `if/elif/else` chain, the program checks conditions in order and chooses the **first matching branch**. Overlapping conditions make order important: if `score >= 50` is checked before `score >= 80`, the "Excellent" branch may never run.

### 3.3. Iteration

~~~python
remaining = 3

while remaining > 0:
    remaining = remaining - 1

assert remaining == 0
~~~

Statements inside the loop repeat with **the state modified in the previous iteration**. If we forget to decrement `remaining`, the condition `remaining > 0` may stay true forever, leading to a non-terminating loop.

### 3.4. Functions Help Encapsulate Steps

~~~python
def completion_percentage(completed: int, total: int) -> float:
    if total <= 0:
        raise ValueError("total must be positive")
    if not 0 <= completed <= total:
        raise ValueError("completed out of range")

    ratio = completed / total
    percentage = ratio * 100
    return percentage


assert completion_percentage(3, 4) == 75.0
~~~

The function above still describes a **sequence of computations**, but creates a **contract boundary**: valid inputs, internal steps, and final result. Using functions does not remove the imperative nature; it helps **limit the scope of state and responsibility**.

## 4. Assignment: Reading the Old Value and Setting the New Value

In algorithms:

~~~python
count = count + 1
~~~

the `=` sign is **assignment**, not the mathematical assertion \(count=count+1\), which is impossible for ordinary numbers. Its meaning is:

1. Read the current value of `count`.
2. Compute that value plus 1.
3. Assign the result back to the name `count`.

If initially `count = 4`, after the statement we have `count = 5`.

### 4.1. Naming Before and After Values to Avoid Confusion

When proving correctness, one can denote:

\[
count_{\mathrm{after}}=count_{\mathrm{before}}+1.
\]

In code, `count += 1` is usually equivalent **in terms of incrementing a numeric value** to `count = count + 1`. However, for mutable types or operator overloading, `+=` may **modify the object in place**, whereas `x = x + y` may create a new object; one must understand the data type's semantics.

### 4.2. Example of Reassignment and In-Place Modification

~~~python
a = [1, 2]
b = a

a = a + [3]       # Create a new list and rebind a to it

assert a == [1, 2, 3]
assert b == [1, 2]
assert a is not b
~~~

With `list`:

~~~python
a = [1, 2]
b = a

a += [3]          # Extend the existing list

assert a == [1, 2, 3]
assert b == [1, 2, 3]
assert a is b
~~~

Both snippets leave variable `a` with list value `[1, 2, 3]`, but the **effect on `b` differs**. When reading imperative programs, ask not only "what is the new value?" but also "**which object is modified?**"

### 4.3. Expression Evaluation Order

In Python, the right-hand side expression of a standard assignment is evaluated before the result is assigned to the left-hand target. Therefore:

~~~python
x = 10
x = x * 2
assert x == 20
~~~

The second statement computes using the previous value `x=10`. For assignments with multiple targets, attributes, subscripts, or custom operators, one must also consider the evaluation rules of the **specific language**. Do not infer behavior in C, Java, or JavaScript solely from Python behavior.

## 5. Building an Execution Trace to See State Transitions

An **execution trace** records key states after each step. This is a fundamental method for understanding, testing, and debugging algorithms.

Consider the code:

~~~python
numbers = [4, -2, 7, 0]
positive_sum = 0
positive_count = 0

for value in numbers:
    if value > 0:
        positive_sum += value
        positive_count += 1
~~~

We construct a table:

| Step | `value` just read | `value > 0` | `positive_sum` after step | `positive_count` after step |
| ---: | ---: | --- | ---: | ---: |
| 0 | Not read yet | — | 0 | 0 |
| 1 | 4 | True | 4 | 1 |
| 2 | -2 | False | 4 | 1 |
| 3 | 7 | True | 11 | 2 |
| 4 | 0 | False | 11 | 2 |

Conclusion: the sum of positive numbers is 11, and there are 2 positive numbers.

### 5.1. Which State to Track Depends on the Problem

If only the sum is needed, `positive_count` does not need to exist in the algorithm. If the count is needed, it is a necessary part of state. If the input is very long, we may not need to keep the **entire history of states** in memory; we only need to keep the **current state** and selectively log traces when debugging.

### 5.2. A Bug a Trace Can Detect

~~~python
numbers = [4, -2, 7, 0]
positive_sum = 0

for value in numbers:
    positive_sum += value       # Wrong if only positive numbers should be summed
~~~

An execution trace will reveal that `-2` gets added even though the requirement is to sum only positive numbers. A state table helps compare **execution behavior** against the **desired invariant**, rather than looking only at the output of one test run.

### 5.3. Trace and Debugger

A debugger typically allows you to:

- Pause at a line (*breakpoint*).
- Inspect local variables and the call stack.
- Execute step by step (*step*).
- Observe a data structure changing before/after a statement.

Manual tracing suits small examples and proofs; debuggers and logging are better suited for large programs. Both rest on the same idea: **which state exists at which point in time?**

## 6. Loops and Invariants: Describing What Always Holds

An imperative loop modifies state repeatedly. To prove the final result, testing a few runs is not enough. We need a **loop invariant** — a proposition that is true:

1. Before the first iteration.
2. After each iteration, assuming it was true before that iteration.
3. Combined with the termination condition to deduce the postcondition.

### 6.1. Example: Summing a Sequence

~~~python
def total_of(values: list[int]) -> int:
    total = 0
    index = 0

    while index < len(values):
        total = total + values[index]
        index = index + 1

    return total


assert total_of([]) == 0
assert total_of([2, 3, 5]) == 10
assert total_of([-2, 7]) == 5
~~~

Let \(n=\operatorname{len}(values)\). Invariant at the start of each condition check:

\[
0\le index\le n,
\qquad
total=\sum_{j=0}^{index-1}values[j].
\]

The sum of the empty slice when `index=0` is defined as 0.

### 6.2. Initialization

Right before the loop, `index = 0` and `total = 0`. No elements have been processed yet, so the invariant holds.

### 6.3. Maintenance

Assume the invariant holds at the start of an iteration and `index < n`. The statements:

~~~python
total = total + values[index]
index = index + 1
~~~

add the exact next element to the sum, then increment the index. Therefore, after this step, `total` is the sum of elements from position 0 to `index-1` under the **new index**; the invariant still holds.

### 6.4. Termination

The loop stops when `index >= n`. Combined with the invariant `index <= n`, it follows that `index = n` and:

\[
total=\sum_{j=0}^{n-1}values[j].
\]

Thus the function returns the exact sum of the input elements.

### 6.5. Termination Proof

We use a **variant function**:

\[
V=n-index.
\]

Each iteration increments `index` by 1 so \(V\) decreases by 1; while the loop continues, \(V>0\). Since \(V\) is a non-negative integer, it cannot decrease forever. Hence the loop terminates for a finite list whose size is not modified during iteration.

**Note on assumptions:** if another thread modifies the list while running or code inside the loop appends elements itself, the proof must be revisited. An invariant holds only **within the stated model and preconditions**.

## 7. Preconditions, Postconditions, and Hoare Logic

A **Hoare triple** describes the relationship between a precondition, a code fragment, and a postcondition:

\[
\{P\}\ C\ \{Q\}.
\]

Meaning of **partial correctness**: if \(P\) holds and code \(C\) **terminates normally**, then \(Q\) holds. To prove **total correctness**, one must additionally prove **termination**.

### 7.1. A Simple Assignment

~~~python
x = 8
x = x + 2
~~~

We can state:

\[
\{x=8\}\quad x:=x+2\quad\{x=10\}.
\]

The `:=` notation is often used in pseudocode to **avoid confusing assignment with mathematical equality**.

### 7.2. Assignment Rule Working Backward from the Postcondition

To guarantee `x >= 10` after `x := x + 2`, the precondition needs:

\[
x+2\ge 10,
\]

that is:

\[
x\ge 8.
\]

Substituting the assigned expression into the postcondition is an important idea behind **backward reasoning for necessary conditions** (*weakest precondition* under appropriate assumptions).

### 7.3. Branches Must Satisfy the Postcondition on Every Path

~~~python
def absolute_value(x: int) -> int:
    if x < 0:
        result = -x
    else:
        result = x
    return result
~~~

To prove `result >= 0`:

- If `x < 0`, `-x > 0`.
- If `x >= 0`, `result = x >= 0`.

Both branches cover all integers, so the postcondition holds. A missing branch, or a path that fails to assign `result`, breaks the proof.

### 7.4. Limits of Reasoning Over Mathematical Numbers

In Python, integers have arbitrary precision within available resources; with fixed-width integer types in other languages, overflow can alter results. With floating-point numbers, NaN and rounding can also break seemingly obvious algebraic inferences.

Proofs must correspond to the **actual numeric types**, not just mathematical symbols.

## 8. Memory, References, and Side Effects of Mutable Operations

In languages supporting mutable objects, two variables can point to **the same object**. A command updating that object can affect everywhere that holds a reference to it.

~~~python
completed = ["L1"]
alias = completed

completed.append("L2")

assert alias == ["L1", "L2"]
assert alias is completed
~~~

`alias` is not a copy; it holds the same reference to the list that `completed` points to.

### 8.1. Distinguishing Mutation from Copying

~~~python
original = ["L1"]
shallow_copy = original.copy()

original.append("L2")

assert original == ["L1", "L2"]
assert shallow_copy == ["L1"]
~~~

For the list of strings in this example, the outer copy is not altered when an element is appended to the original. However, if the elements are **nested mutable objects**, a shallow copy still shares the inner references.

~~~python
source = {"lessons": ["L1"]}
copy_outer = source.copy()

source["lessons"].append("L2")

assert copy_outer["lessons"] == ["L1", "L2"]
~~~

### 8.2. How Do Side Effects and Aliasing Relate?

A function:

~~~python
def add_completed(lessons: list[str], lesson_id: str) -> None:
    lessons.append(lesson_id)
~~~

modifies the object passed in by the caller. The caller can observe this **side effect**:

~~~python
items = ["L1"]
add_completed(items, "L2")
assert items == ["L1", "L2"]
~~~

This may be **intentional** behavior. However, if the function's name and contract lead the caller to believe it only computes and does not mutate inputs, that is an **interface design bug**, even if Python raises no syntax error.

### 8.3. Choosing Mutable or Immutable?

- **Mutable:** suitable when there is one owner responsible for updating state, efficient manipulation is needed, or the interface reflects in-place changes.
- **Immutable:** helps reduce hard-to-control aliasing, supports snapshot comparisons, and makes input/output reasoning easier.

There is no absolute choice. Creating large copies on every update can be costly in time and memory; modifying the same object from too many places can create hard-to-find bugs. **State ownership and mutation contracts** often matter more than the style name.

## 9. Local Variables, Parameters, Scope, and Global State

How understandable an imperative program is depends heavily on **who can modify which state**.

### 9.1. Local State Is Easier to Track

~~~python
def count_passing(scores: list[int]) -> int:
    count = 0
    for score in scores:
        if score >= 50:
            count += 1
    return count


assert count_passing([80, 40, 50]) == 2
~~~

`count` exists only within the scope of the call. Readers can identify every place inside the function where it is updated.

### 9.2. Mutable Global State Can Hide Dependencies

~~~python
# Example requiring caution, not a default recommendation.
completed_count = 0


def mark_completed_global():
    global completed_count
    completed_count += 1
~~~

The function takes no parameters and returns no result, yet **depends on and modifies a global variable**. If multiple parts of the application call it, predicting the state depends on the **order of calls**.

In multithreaded programs, `+= 1` is also not a synchronization mechanism with guaranteed atomicity just because it is a single line. To ensure correctness under concurrency, one needs locks, atomic updates, or environment constraints.

### 9.3. Passing State Through Parameters and Return Values

~~~python
def next_completed_count(current: int) -> int:
    return current + 1


count = 0
count = next_completed_count(count)
assert count == 1
~~~

The caller manages when to assign the new state, while the state-transition function only computes the **next value**. This combines **imperative control flow** with **pure computation functions**.

### 9.4. In Python, Passing Objects Does Not Automatically Copy Them

If a `list` is passed into a function, the function's parameter references the same object. The function can modify it in place via `append`. However, rebinding the parameter name inside the function does not rebind the caller's variable.

~~~python
def replace_local(items: list[int]) -> None:
    items = [9, 9]  # Only changes the binding of the local name


def mutate_shared(items: list[int]) -> None:
    items.append(9)


values = [1]
replace_local(values)
assert values == [1]

mutate_shared(values)
assert values == [1, 9]
~~~

This is a common source of confusion when reasoning about side effects and correctness in Python.

## 10. Running Example: Recording Completed Lessons

We build a small imperative program with explicit state. Rules:

1. Each course has a **set of valid lesson IDs**.
2. Each learner has a **set of completed IDs**.
3. Only lessons belonging to the course may be marked.
4. Marking the same lesson multiple times **does not increase the completed lesson count**.
5. Completion rate equals the number of valid completed IDs divided by the total number of IDs, if the total is positive.

### 10.1. State Specification

Let:

\[
L=\text{set of all valid lessons},\qquad
C=\text{set of completed lessons}.
\]

Invariant to preserve:

\[
C\subseteq L.
\]

The event `complete(x)` has the transition rule:

\[
C'=
\begin{cases}
C\cup\{x\}, & x\in L,\\
\text{raise an error and keep }C\text{ unchanged}, & x\notin L.
\end{cases}
\]

When \(x\in C\), the union with `{x}` still equals \(C\), so the update is **idempotent at the level of in-memory set state**.

### 10.2. Imperative Implementation

~~~python
class CourseProgress:
    def __init__(self, lesson_ids: set[str]):
        self._all_lessons = frozenset(lesson_ids)
        self._completed: set[str] = set()

    def complete(self, lesson_id: str) -> bool:
        if lesson_id not in self._all_lessons:
            raise ValueError("Lesson does not belong to the course")

        if lesson_id in self._completed:
            return False

        self._completed.add(lesson_id)
        return True

    def completed_count(self) -> int:
        return len(self._completed)

    def completion_rate(self) -> float:
        if not self._all_lessons:
            return 0.0
        return len(self._completed) / len(self._all_lessons)

    def completed_ids(self) -> frozenset[str]:
        return frozenset(self._completed)


progress = CourseProgress({"L1", "L2", "L3"})

assert progress.complete("L1") is True
assert progress.complete("L1") is False
assert progress.complete("L2") is True
assert progress.completed_ids() == frozenset({"L1", "L2"})
assert progress.completed_count() == 2
assert progress.completion_rate() == 2 / 3
~~~

### 10.3. Reading the Program as a Sequence of State Transitions

| Event | State before \(C\) | Check | State after \(C'\) | Result |
| --- | --- | --- | --- | --- |
| `complete("L1")` | `{}` | L1 in L, not completed | `{"L1"}` | `True` |
| `complete("L1")` | `{"L1"}` | L1 already completed | `{"L1"}` | `False` |
| `complete("L2")` | `{"L1"}` | L2 in L, not completed | `{"L1","L2"}` | `True` |
| `complete("L9")` | `{"L1","L2"}` | L9 not in L | Unchanged | `ValueError` |

The return semantics are specified as:

- `True`: the state actually gained a newly completed ID.
- `False`: the lesson is valid but was already completed.
- `ValueError`: the ID is outside the allowed set of lessons.

These are **three distinct outcomes**. One should not turn every case into `True` merely because the program did not crash at runtime.

### 10.4. Preserving the Invariant

Assume initially \(C\subseteq L\). When `complete(x)` is called:

- If \(x\notin L\), the function rejects before updating, so \(C'=C\subseteq L\).
- If \(x\in C\), no modification occurs, so the invariant holds.
- If \(x\in L\setminus C\), `add(x)` produces \(C'=C\cup\{x\}\subseteq L\).

Thus every valid call preserves the ID-set invariant.

### 10.5. Limitations of the Example

The object above represents **in-RAM state of a single process**. It does not yet address:

- Authenticating which learner has permission to mark completion.
- Concurrency across multiple requests or multiple processes.
- Persisting progress durably to a database.
- Tracking history and completion timestamps.
- Cases where the list of lessons changes after progress is created.

One should not conclude that an invariant inside a Python object is enough to guarantee a **system-wide** invariant. Crossing storage boundaries requires dedicated data mechanisms.

## 11. Procedures, Functions, and Commands: Managing Side Effects

An imperative program is often divided into **procedures** or functions. Some functions primarily **compute values**, while others primarily **perform actions**.

### 11.1. Pure Computation Function

~~~python
def completed_percentage(completed: int, total: int) -> float:
    if total <= 0:
        raise ValueError("total must be positive")
    return completed / total * 100
~~~

For valid inputs, the function does not write files, modify a database, or mutate caller objects. This makes it easy to test with input–output pairs.

### 11.2. State-Changing Procedure

~~~python
def append_completion_event(
    events: list[tuple[str, str]],
    learner_id: str,
    lesson_id: str,
) -> None:
    events.append((learner_id, lesson_id))


events = []
append_completion_event(events, "learner-1", "L1")
assert events == [("learner-1", "L1")]
~~~

This procedure has a side effect on the passed-in list. Side effects are **not inherently bad**; they need to be **named, specified, and bounded**.

### 11.3. Command–Query Separation

A useful design principle distinguishes:

- **Query:** asks about state without changing it under the contract.
- **Command:** requests a state change, declaring its effects.

For example, `completed_count()` is a query; `complete(lesson_id)` is a command. In real applications, a query may still produce **technical effects** such as logging or cache updates; what matters is that the contract **does not change observable business state** unintentionally.

### 11.4. A Command Can Both Change State and Return Information

`list.pop()` both removes an element and returns the removed element. Thus "a command must never return a value" is an optional design rule, **not a mandatory definition of imperative programming**.

What matters is that the function's name and documentation clearly state its **inputs, result, and effects**.

## 12. Finite State and State-Transition Commands

Some business objects have a **finite set of states**. For example, a lesson might be:

~~~text
DRAFT --publish--> PUBLISHED --archive--> ARCHIVED
~~~

Instead of using three Boolean flags `is_draft`, `is_published`, and `is_archived`, the model can use **one state variable**.

### 12.1. State-Transition Table

| Current state | Command/event | Next state | Valid? |
| --- | --- | --- | --- |
| `DRAFT` | `publish` | `PUBLISHED` | Yes |
| `PUBLISHED` | `archive` | `ARCHIVED` | Yes |
| `DRAFT` | `archive` | — | No per example rules |
| `ARCHIVED` | `publish` | — | No per example rules |

### 12.2. Implementation Using Enum

~~~python
from enum import Enum


class LessonStatus(Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


def next_status(
    current: LessonStatus,
    action: str,
) -> LessonStatus:
    if current is LessonStatus.DRAFT and action == "publish":
        return LessonStatus.PUBLISHED
    if current is LessonStatus.PUBLISHED and action == "archive":
        return LessonStatus.ARCHIVED
    raise ValueError("Invalid state transition")


assert next_status(
    LessonStatus.DRAFT, "publish"
) is LessonStatus.PUBLISHED
~~~

`next_status` computes the next state **without persisting data itself**. The caller can use it in an imperative command sequence:

~~~python
status = LessonStatus.DRAFT
status = next_status(status, "publish")
assert status is LessonStatus.PUBLISHED
~~~

This is an example combining a **pure state-transition model** with **imperative assignment**.

### 12.3. A Finite State Machine Is Not All Program State

A lesson status with three choices is finite. However, the program also holds IDs, timestamps, progress counts, files, memory, and service states. A finite state machine model usually **abstracts away details unrelated to transition rules**.

That abstraction helps prove **one cannot transition from ARCHIVED to DRAFT** under the specified table, but does not by itself prove data was committed to the database or notifications were successfully sent.

## 13. Recursion and Iteration: Two Ways to Describe a Process

In an imperative program, a problem can use **iteration** or **recursive function calls**.

### 13.1. Factorial with Iteration

~~~python
def factorial_iterative(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    result = 1
    for value in range(2, n + 1):
        result *= value
    return result


assert factorial_iterative(0) == 1
assert factorial_iterative(5) == 120
~~~

In each iteration, `result` is updated. The invariant after processing numbers from 2 to `k` is `result = k!`. The loop terminates after a finite number of values in `range`.

### 13.2. Factorial with Recursion

~~~python
def factorial_recursive(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n <= 1:
        return 1
    return n * factorial_recursive(n - 1)


assert factorial_recursive(5) == 120
~~~

Recursion works through **nested calls**. The runtime typically uses the call stack to store the context needed to return. In Python, recursion depth is limited; for large \(n\), the iterative version usually avoids call-frame limits, although computing \(n!\) still requires increasingly large integers.

### 13.3. Recursion Does Not Automatically Belong to One Style

Recursion is used in both imperative and functional programming. Recursive syntax itself **does not determine the style**. What must be examined is:

- Does the function mutate external state?
- Is the problem described as value transformation or a sequence of commands?
- Are calls and side effects arranged in an explicit order?

Each approach has advantages depending on correctness, performance, readability, and runtime constraints.

## 14. In-Place Update Algorithms: Swap and Sort Examples

A common characteristic of imperative programming is **modifying data structures directly** rather than always creating new results.

### 14.1. Swapping Two Positions

~~~python
values = [7, 3]
values[0], values[1] = values[1], values[0]

assert values == [3, 7]
~~~

Python supports multi-target assignment so we can swap without an explicit temporary variable. In conceptual pseudocode:

~~~text
temp := values[0]
values[0] := values[1]
values[1] := temp
~~~

The commands make the intermediate state explicit. If we wrote:

~~~text
values[0] := values[1]
values[1] := values[0]
~~~

the old value of `values[0]` would already be lost when the second statement executes.

### 14.2. Insertion Sort Example

~~~python
def insertion_sort_in_place(values: list[int]) -> None:
    for i in range(1, len(values)):
        key = values[i]
        j = i - 1

        while j >= 0 and values[j] > key:
            values[j + 1] = values[j]
            j -= 1

        values[j + 1] = key


data = [5, 2, 4, 1]
insertion_sort_in_place(data)
assert data == [1, 2, 4, 5]
~~~

This algorithm modifies the **input list itself**:

1. The processed prefix is maintained in non-decreasing order.
2. Take the new element `key`.
3. Shift elements greater than `key` to the right.
4. Place `key` into its proper position.

### 14.3. Outer Loop Invariant

Before iteration `i`, the prefix `values[0:i]` is already sorted in non-decreasing order and contains the exact original elements belonging to that prefix (as a multiset). The inner loop inserts `values[i]` into the prefix without losing elements, so the prefix of length `i+1` remains sorted. When `i = len(values)`, the entire list is properly ordered.

### 14.4. Cost and Side Effects

Insertion sort has:

- Worst-case time \(O(n^2)\) due to repeated element shifts.
- Best-case time \(\Theta(n)\) on an already sorted sequence.
- Auxiliary space \(O(1)\) under a model of a few temporary variables, **excluding memory holding the input data**.

If another caller holds a reference to the same list, they will see the list reordered. If the contract requires **not mutating the input**, we must copy before sorting or use a function that produces a new result.

## 15. Imperative Programming and Declarative Programming

**Imperative** expresses more detail about **how to execute**, while **declarative** generally emphasizes the **desired result or relationship**, letting the system choose part of the execution strategy.

### 15.1. Same Problem, Two Ways of Expressing It

Imperative:

~~~python
scores = [45, 88, 73, 30]
passed = []

for score in scores:
    if score >= 50:
        passed.append(score)

assert passed == [88, 73]
~~~

Expressed as a single expression:

~~~python
scores = [45, 88, 73, 30]
passed = [score for score in scores if score >= 50]

assert passed == [88, 73]
~~~

Both run in Python; the second form expresses the **desired result of filtering** more concisely. However, a list comprehension still has a deterministic evaluation order in Python and can call functions with side effects. One should not label code "purely declarative" based solely on brackets or line count.

### 15.2. Comparison with SQL

Imperative over a list:

~~~python
passed_ids = []
for learner in learners:
    if learner["score"] >= 50:
        passed_ids.append(learner["id"])
~~~

SQL query:

~~~sql
SELECT learner_id
FROM learner_scores
WHERE score >= 50;
~~~

SQL states the **selection condition for the data**. The DBMS can choose an access path based on indexes, statistics, and execution plans. The Python code describes a **specific loop** over data already in memory.

SQL does not eliminate state changes: `INSERT`, `UPDATE`, and `DELETE` clearly modify the database; the difference lies in **how row sets and relations are specified**, while the DBMS chooses many execution details.

### 15.3. Do Not Confuse Style with Quality

| Criterion | Explicit-step imperative style | Descriptive / expression style |
| --- | --- | --- |
| Visibility of update order | Usually direct | Can be less direct |
| Expressing simple filters and transforms | Can take multiple lines | Usually concise |
| Preserving immutable input | Must be designed intentionally | Often convenient if APIs return new data |
| Step-by-step I/O control | Direct | Still requires an execution mechanism |
| Optimization by the system | Depends on compiler/runtime | Some DSLs/SQL allow greater optimization freedom |
| Readability | Depends on coding style and complexity | Depends on conciseness and familiarity |

There is no conclusion that "declarative is always better" or "imperative is always faster." One must compare **semantics, data, cost, and maintenance needs**.

## 16. Side Effects and the Operating System Boundary

Imperative commands do not only act on variables. When a program opens a file or uses a socket, it interacts with **resources managed by the operating system**.

### 16.1. Reading and Writing Files

~~~python
def save_completion_log(path: str, line: str) -> None:
    with open(path, "a", encoding="utf-8") as file:
        file.write(line + "\n")
~~~

Under the typical contract:

1. Open the file in append mode.
2. Write one line.
3. Close the file via the context manager upon exiting the block.

However, `write` can fail: missing permissions, disk full, device error, or process termination. For critical data, one must also consider **buffering, flush, fsync**, and durability guarantees as required. Returning from `write` does not by itself prove data will survive every power failure or hardware fault.

### 16.2. Scope-Based Resource Management

~~~python
def read_notes(path: str) -> str:
    with open(path, encoding="utf-8") as file:
        return file.read()
~~~

`with` manages resource lifecycles without manually writing multiple `close()` branches. This is a way to control **side effects that must complete upon leaving a scope**.

### 16.3. Out-of-Process State Cannot Be Reasoned About Using Local Variables

A program can set `sent = True` immediately after calling a message-send function. However:

- The send function may only have **queued the message into a local buffer**.
- The server may have received it without persisting it.
- The response may indicate receipt before business processing.
- A timeout may occur after the server already executed the operation.

Therefore, one must specify precisely what **"sent," "received," "committed," and "business-completed"** mean in each protocol.

## 17. Databases: Persistent State Changes Under Transactions

In a course management application, the statement:

~~~python
course["remaining_seats"] -= 1
~~~

only updates an object in **process memory**. If the data lives in a database, the program must also perform a write operation:

~~~sql
UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE course_id = :course_id
  AND remaining_seats > 0;
~~~

The condition in `WHERE` prevents `remaining_seats` from becoming negative when the update is executed by the database with appropriate concurrency mechanisms. The application must check the **number of updated rows** and handle creating the enrollment record within a suitable **transaction**.

### 17.1. A Workflow Can Fail Mid-Way

~~~text
1. Check preconditions
2. Reserve a seat
3. Create enrollment record
4. Write EnrollmentCreated event
5. Send email
~~~

If step 3 fails after step 2 committed separately, the system may lose a seat without an enrollment. If step 5 fails, a completed enrollment should not necessarily be deleted.

Correct command order **in code** does not automatically create **atomicity across all steps**. One must choose:

- **Database transactions** for updates that can be enclosed in the same transaction.
- **Transactional outbox** when an event must be recorded with the transaction and published afterward.
- **Idempotency/reconciliation/compensation** for operations outside transaction boundaries.

### 17.2. Check-Then-Write Can Be Unsafe

~~~text
Request A reads seats=1
Request B reads seats=1
Request A sees a seat available
Request B sees a seat available
Request A enrolls
Request B enrolls
~~~

If two requests act on stale snapshots and both write without constraints, total enrollments can exceed capacity. This is a form of **TOCTOU (time-of-check to time-of-use)**: the condition was true when read, but not necessarily true when acted upon.

Solutions involve **transaction isolation**, conditional updates, unique constraints, and appropriate locking — not merely adding an `if` in Python code.

### 17.3. Viewing SQL as Contracted State Transformation

SQL `UPDATE` describes the **set of rows to modify**. The database decides the access plan and detailed execution order according to transaction semantics. This combines the **declarative style of queries** with **persistent state changes**.

Important observation: **"declarative programming" does not mean "stateless."**

## 18. Concurrency: Individually Correct Steps Can Fail When Interleaved

A single-threaded program can be reasoned about along one sequential order of commands. However, when there are **multiple threads/processes**, steps on the same data can **interleave**.

### 18.1. Lost Update

Suppose `counter = 0`. Two tasks both want to increment by 1:

~~~text
Task A reads counter=0
Task B reads counter=0
Task A computes 0+1
Task B computes 0+1
Task A writes counter=1
Task B writes counter=1
~~~

The result is 1, even though two increments were requested. This is a **lost update**.

A single-line expression `counter += 1` does not automatically guarantee an atomic update under system requirements. One must consider runtime semantics, synchronization mechanisms, shared memory, and process boundaries. One should not rely on implementation details like a Python version's GIL to prove general multithreaded safety.

### 18.2. Keeping the Update Region Atomic

~~~python
import threading

class SafeCounter:
    def __init__(self):
        self._value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:
            self._value += 1

    def get(self) -> int:
        with self._lock:
            return self._value
~~~

For threads sharing **the same `SafeCounter` instance within one process**, the lock protects the read–modify–write region under the lock's contract. It does not synchronize data across **separate processes** or other machines.

### 18.3. Consequences of Reordering

Two commands **commute** if swapping their order does not change the observable result under the specification.

For example, updating two independent variables:

~~~python
x = 1
y = 2
x += 1
y += 1
~~~

Without hidden dependencies or side effects, swapping the order of the two increments preserves the final result. However, the two statements:

~~~python
x = x + 1
y = x * 2
~~~

have a data dependency, so changing their order changes `y`.

In concurrent systems, identifying which operations are **independent, commutative, or strictly ordered** is a key step in choosing locks, transactions, or messaging mechanisms.

## 19. Distributed Systems: There Is No Simple "Instantaneous Global State"

When a use case spans **multiple network services**, the steps are no longer commands in a single shared memory space.

~~~text
Enrollment Service
   |
   | create enrollment
   v
Enrollment Database
   |
   | EnrollmentCreated event
   v
Message Broker
   |
   | deliver to consumer
   v
Notification Service
   |
   | send notification
   v
Email Provider
~~~

Part of the system may have already changed state while another part has not yet received the information.

### 19.1. Imperative Code Does Not Mean Instant Global Execution

Code in a service might look like:

~~~text
save_enrollment()
publish_event()
~~~

Yet after `save_enrollment`, the service could crash before `publish_event`. Then the data is written while the message is never emitted. Conversely, if the event is published and the commit fails, consumers may process an event that does not correspond to persisted data.

**Transactional outbox** is a way to place writing business data and **recording the intent to emit an event** in the same transaction, then publish the event asynchronously.

### 19.2. Retries and Safe Idempotency

A message `LessonCompleted(learner-1, L1)` may be sent or received multiple times. If the handler only does:

~~~text
completed_count := completed_count + 1
~~~

then duplicate processing inflates progress incorrectly. If the model stores the **set of completed lesson IDs** and the insert operation ensures **no duplicate records** for the relevant key pair, repeated processing may leave the business outcome unchanged.

However, system-wide idempotency also depends on:

- Event identification keys and processing scope.
- Unique constraints or processed-event records.
- Atomicity between saving state and recording processed markers.
- Behavior of side effects outside the database, such as sending emails.

One should not treat `set.add` on an in-RAM object as guaranteeing safe deduplication across restarts or multiple machines.

### 19.3. Indeterminate State After a Timeout

If a client requests an enrollment write and receives a timeout, the server **may have already committed** while the response was lost. Thus "no response received" does not imply "no state change occurred."

The design needs **result lookup**, **idempotency keys**, or **reconciliation**, rather than blindly retrying operations with side effects.

## 20. Exceptions, Errors, and Correctness During State Transitions

An imperative command may fail to terminate normally:

- `IndexError` when accessing outside a list.
- `ValueError` when an input is out of domain.
- `OSError` when file writing fails.
- Timeout or connection errors when calling a service.

If an error occurs after some steps have already updated state, we must know **which changes actually occurred**.

### 20.1. Partial Modification

~~~python
def update_both_counters(state: dict[str, int]) -> None:
    state["completed"] += 1
    state["certificates"] += 1
~~~

The snippet assumes both keys exist with suitable values. If `"certificates"` does not exist, the second statement raises `KeyError` **after `"completed"` was already incremented**. The program may be left in an inconsistent state under business invariants.

### 20.2. Validate Before Mutating When Possible

~~~python
def update_both_counters(state: dict[str, int]) -> None:
    if "completed" not in state or "certificates" not in state:
        raise ValueError("Missing required fields")

    new_completed = state["completed"] + 1
    new_certificates = state["certificates"] + 1

    state["completed"] = new_completed
    state["certificates"] = new_certificates
~~~

This version **reduces** the chance of a missing-key error occurring after the first update step. However, it **does not turn two dict assignments into an atomic transaction**, nor does it protect against every exception, custom object, or concurrent access. For critical invariants, an appropriate state model and update mechanism must be used.

### 20.3. Resource Cleanup

~~~python
def load_first_line(path: str) -> str:
    with open(path, encoding="utf-8") as file:
        return file.readline()
~~~

A context manager expresses **mandatory cleanup steps** even when the execution path hits an exception. For other resources, `try/finally` can be used. Avoid using `finally: return ...` because it can swallow a propagating exception.

### 20.4. Success Paths and Failure Paths Are Both Parts of the Specification

For a `register()` operation, one should distinguish:

~~~text
SUCCESS:
  Enrollment committed.

BUSINESS_REJECTED:
  Ineligible or full, no enrollment created.

INFRASTRUCTURE_FAILURE:
  Could not complete due to infrastructure; side effects must be determined.

UNKNOWN_AFTER_TIMEOUT:
  Unknown whether the operation committed.
~~~

If a function returns `True` as soon as the **request was sent**, callers may misinterpret it as **enrollment succeeded**. Specifications must state the exact **state milestone** confirmed by the result.

## 21. Computational Cost: Counting State-Changing Operations

In algorithm analysis, an imperative program is often viewed as a sequence of reads, comparisons, assignments, updates, and data structure operations.

### 21.1. A Linear Loop

~~~python
def count_even(values: list[int]) -> int:
    count = 0
    for value in values:
        if value % 2 == 0:
            count += 1
    return count
~~~

With \(n\) elements and assuming machine-word integer operations cost \(O(1)\), each element is processed once:

\[
T(n)=\Theta(n),\qquad S_{\mathrm{aux}}(n)=O(1).
\]

If integers have very large bit widths, the mathematical cost of `%` must be accounted for; constant cost per element is only a cost-model assumption.

### 21.2. Two Nested Loops

~~~python
def count_equal_pairs(values: list[int]) -> int:
    pairs = 0
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if values[i] == values[j]:
                pairs += 1
    return pairs
~~~

The number of pairs is:

\[
\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

If element comparison is constant time and list indexing is \(O(1)\), the algorithm takes \(\Theta(n^2)\) time and \(O(1)\) auxiliary memory beyond the input data.

### 21.3. In-Place Updates Are Not Necessarily \(O(1)\)

| Python operation | Typical cost | Notes |
| --- | --- | --- |
| `values[i] = x` | \(O(1)\) | For valid list index |
| `values.append(x)` | \(O(1)\) amortized | Occasionally resizes array |
| `values.insert(0, x)` | \(O(n)\) | Must shift references |
| `values.pop()` | Usually \(O(1)\) | Removes last element |
| `values.pop(0)` | \(O(n)\) | Shifts remaining elements |
| `key in some_set` | Expected usually \(O(1)\) | Depends on hashing, key size, and data |
| `list(values)` | \(O(n)\) | Shallow copy of outer structure |

One line of code can be expensive: **counting lines does not replace analyzing step counts and data operations**.

### 21.4. State Memory and History Memory

A loop can maintain **one accumulated state in \(O(1)\)** without storing all previous states. Conversely, recording full snapshots after every step over an array of length \(n\) can grow memory very rapidly.

Tracing for debugging and storing history for Undo are **different requirements** from the memory needed to compute the final result.

## 22. Testing Imperative Programs via State Transitions

A good test suite verifies not only **return values**, but also **post-operation state** and **states that must never occur**.

### 22.1. Before/After Checks on `CourseProgress`

~~~python
progress = CourseProgress({"L1", "L2"})

assert progress.completed_count() == 0
assert progress.complete("L1") is True
assert progress.completed_count() == 1

assert progress.complete("L1") is False
assert progress.completed_count() == 1

try:
    progress.complete("UNKNOWN")
except ValueError:
    pass
else:
    raise AssertionError("Must reject invalid lesson")

assert progress.completed_ids() == frozenset({"L1"})
~~~

The test verifies that **a failed command must not increase the completed lesson count** under the illustrative class's contract.

### 22.2. Testing Command Sequences, Not Just Single Commands

Many bugs appear only after **a sequence** of operations:

~~~text
complete(L1)
complete(L1)
complete(L2)
complete(UNKNOWN)
query_progress()
~~~

If the rule is that each lesson counts only once and invalid IDs are not added, the final result must keep \(C=\{L1,L2\}\). State-sequence tests are crucial for **workflows, protocols, and mutable data structures**.

### 22.3. Testing Invariants as Properties

For any sequence of valid IDs, we can check:

\[
C\subseteq L,\qquad
0\le |C|\le |L|.
\]

If \(L\ne\varnothing\):

\[
0\le \operatorname{completion\_rate}\le1.
\]

That is **property-based testing** at the conceptual level: generating many action sequences and checking invariants after each step. Generators do not replace general proofs, but help uncover state sequences hard to spot with a few manual examples.

### 22.4. Concurrency Testing Differs from Single-Threaded Testing

`CourseProgress` being correct in a single-threaded process under its model assumptions does not prove safety under two concurrent requests:

- Two tasks can check that an **ID does not yet exist** simultaneously.
- Operations can interleave when state is shared.
- Multiple processes can hold **two different in-RAM progress copies**.

Claiming system-wide safety requires testing and designing for **actual shared memory, database transactions, or distributed protocols**.

### 22.5. Testing Error-Prone Boundaries

For loops or state transitions, test:

- Empty input, single element, multiple elements.
- Values equal to, just below, and just above thresholds.
- Commands repeated multiple times.
- Invalid commands in initial and final states.
- Exceptions after several update steps.
- Timeouts when remote operations may have committed.

A test suite can execute every `if` branch yet still miss **the order of update steps** or **an error path after mutating data**.

## 23. Thinking Errors and Anti-Patterns in Imperative Programming

| Common error | Example | Consequence | Correct way of thinking |
| --- | --- | --- | --- |
| Confusing assignment with equality | `x = x + 1` read as an equation | Hard to trace state | Distinguish before and after values |
| Forgetting to update loop condition | `while count < 10` with unchanged `count` | Non-terminating loop | Identify a decreasing or progressing variant |
| Using mutable globals everywhere | Function silently increments `global_count` | Output depends on call order | Limit state ownership |
| Confusing reference binding with copying | `b = a` on a list | Modifying `a` changes `b` | Distinguish names, references, and objects |
| Mutating inputs without declaring it | `sort_in_place(values)` called as pure | Unexpected side effects | Name clearly and state postconditions |
| Updating multiple variables without preserving invariants | Increment count then fail before writing event | Inconsistent state | Design transactions or atomic transitions |
| Reordering statements with data dependencies | Writing `y=x*2` before incrementing x | Wrong result | Analyze data dependencies |
| Mixing business logic with I/O | Scoring function sends emails itself | Hard to test and recover | Separate computation from side-effect execution |
| Checking only final results | Not checking illegal intermediate states | Misses workflow bugs | Use invariants and sequence tests |
| Believing `if seats>0` protects concurrency | Two requests grab the last seat | Overbooking capacity | Atomic conditional updates |
| Believing timeout means no write occurred | Retry creates two enrollments | Duplicate side effects | Idempotency, state reconciliation |
| Assuming imperative code is always fast | Using `insert(0)` in a loop | Poor complexity | Analyze actual operations |
| Assuming declarative code never changes state | `UPDATE` in SQL | Misunderstood side effects | Distinguish expression style from effects |

### 23.1. How to Improve a State-Heavy Function

When encountering a long function with many assignments and I/O calls:

1. List **which states it reads and may modify**.
2. Write preconditions, outputs, and failure paths.
3. Extract **pure computations** where possible.
4. Confine mutable updates within a **single ownership scope**.
5. Group steps that must succeed together into a transaction or appropriate compensation mechanism.
6. Push logging, email, and external APIs to clear I/O boundaries.
7. Write tests covering both **state-transition sequences** and invariants.
8. Measure performance after ensuring correct behavior.

Refactoring must not simultaneously and arbitrarily alter **business rules, effect ordering, and storage technology** without regression tests. In imperative programs, **the order of side effects** is itself part of observable behavior.

## 24. Guided Practice Exercises

### Exercise 1 — Tracing a Variable

**Prompt:** Starting from `x = 4`, execute `x += 3`, `x *= 2`, `x -= 5`. Result?

**Solution hint:** 4 → 7 → 14 → 9. Order matters: multiplying before adding yields a different result.

### Exercise 2 — Assignment and Equality

**Prompt:** Why is `count = count + 1` valid in Python but cannot be treated as an arithmetic equation?

**Solution hint:** `=` is **assignment**. The right-hand side reads the old value, adds 1, and assigns the new value to the name `count`. Mathematical notation should use `count_after = count_before + 1`.

### Exercise 3 — Sequence of Two Statements

**Prompt:** With `x=5, y=0`, compare:

~~~python
x += 1
y = x * 2
~~~

and:

~~~python
y = x * 2
x += 1
~~~

**Solution hint:** the first yields `x=6, y=12`; the second yields `x=6, y=10`. The value of `y` depends on **when `x`'s state is read**.

### Exercise 4 — Summing with a Loop

**Prompt:** Write a function to sum even numbers in a list using one `for` loop.

**Solution hint:**

~~~python
def sum_even(values: list[int]) -> int:
    total = 0
    for value in values:
        if value % 2 == 0:
            total += value
    return total

assert sum_even([1, 2, 4, 5]) == 6
~~~

Invariant: after processing a prefix, `total` equals the sum of **even numbers in that prefix**.

### Exercise 5 — Prefix Sum Invariant

**Prompt:** For `total_of` in section 6, state the invariant when `index=i`.

**Solution hint:** `total` equals the sum of `values[0]` through `values[i-1]` and \(0\le i\le n\). When the loop stops at \(i=n\), the sum covers the entire list.

### Exercise 6 — Proving Termination

**Prompt:** Why does the loop `while remaining > 0: remaining -= 1` terminate if `remaining` is initially a non-negative integer?

**Solution hint:** choose the variant `remaining`, a non-negative integer; each iteration it decreases by 1 and cannot decrease indefinitely within non-negative integers. If initially 0, the loop does not run.

### Exercise 7 — Aliasing

**Prompt:** After:

~~~python
a = [1]
b = a
a.append(2)
a = [9]
~~~

What are the values of `a` and `b`?

**Solution hint:** `a == [9]`, `b == [1, 2]`. `append` modifies the list shared with `b`; the subsequent assignment only rebinds `a` to a new list.

### Exercise 8 — Idempotency of Marking Completion

**Prompt:** In the `CourseProgress` example, why does calling `complete("L1")` twice not increment the completed count twice?

**Solution hint:** state is a **set of IDs**; adding an already-present ID leaves the set unchanged. The function also checks whether the ID already exists before `add`. This is object-level idempotency, **not sufficient** across multiple processes/databases.

### Exercise 9 — Distinguishing State Mutation from Returning Values

**Prompt:** `next_status(current, action)` returns a new `LessonStatus` without modifying data itself. Can it be used in an imperative program?

**Solution hint:** yes. The caller writes `status = next_status(status, "publish")`; pure state calculation is combined with **imperative assignment** where state is owned.

### Exercise 10 — Error Between Two Updates

**Prompt:** A function increments `state["completed"]` before accessing `state["certificates"]`. What happens if the second key does not exist?

**Solution hint:** it can raise `KeyError` after the first field has already incremented, leaving a **partial modification**. Input validation and an invariant-preserving update mechanism are needed; validation beforehand alone does not create atomicity under concurrency.

### Exercise 11 — Loops and Complexity

**Prompt:** What is the complexity of a function counting all equal pairs using two loops with `i<j`?

**Solution hint:** the number of pairs is \(n(n-1)/2\), so time is \(\Theta(n^2)\) assuming \(O(1)\) equality checks. Auxiliary memory can be \(O(1)\) if only a counter is kept.

### Exercise 12 — Imperative or Declarative?

**Prompt:** Compare a `for` loop filtering scores greater than 50 with the query `SELECT ... WHERE score > 50`.

**Solution hint:** the `for` loop specifies concrete steps for reading and appending results; the SQL query describes the **data selection condition**, letting the DBMS choose an execution plan. Both can produce the same result set if data and semantics match properly.

### Exercise 13 — Concurrency and Incrementing a Counter

**Prompt:** Two tasks both read `counter=0` and both write `counter=1`. Why is the result wrong when two increments were needed?

**Solution hint:** **lost update** due to two interleaved read–modify–write operations. Synchronization or atomic updates at the authoritative store are required. Adding 1 in a single line of code does not solve the issue.

### Exercise 14 — Enrolling in a Full Course

**Prompt:** Why does `if seats > 0: seats -= 1` across two processes not guarantee staying within capacity?

**Solution hint:** each process may check a stale snapshot. Constraints and conditional updates **at the database** are required, checking updated row counts and handling enrollment creation in an appropriate transaction.

### Exercise 15 — Timeout After a Write Operation

**Prompt:** A client receives no response after calling an enrollment creation API. Can it conclude the enrollment does not exist?

**Solution hint:** no. The server may have committed and lost the response. An idempotency key, lookup, or reconciliation per contract is required instead of blindly retrying.

### Exercise 16 — Preserving Contracts During Refactoring

**Prompt:** A function both calculates scores and sends emails. After splitting, the email is sent **before** the result is committed to the database. What problem can arise?

**Solution hint:** learners could receive completion emails even if the score-saving transaction subsequently fails. One must establish the right notification milestone and reliable mechanisms such as a transactional outbox if needed; splitting functions does not automatically create transaction guarantees.

### Exercise 17 — Proving a State Transition

**Prompt:** If \(C\subseteq L\), and `complete(x)` only adds \(x\) when \(x\in L\), prove the resulting state remains a subset of \(L\).

**Solution hint:** if \(x\in L\), \(C'=C\cup\{x\}\subseteq L\). If \(x\notin L\), the function rejects and \(C'=C\subseteq L\). Therefore the invariant is preserved.

### Exercise 18 — Analyzing Order Dependencies

**Prompt:** When can two commands updating two different variables be reordered without changing the result?

**Solution hint:** when there are no read–write dependencies, no overlapping or order-observed side effects under the specification, and no exceptions or concurrent interactions that alter the outcome. One must examine **observable behavior**, not just whether variable names differ.

## 25. Mindset Checklist When Writing Imperative Programs

~~~text
[ ] I know which parts belong to program state.
[ ] I distinguish variable names, mutable objects, and external resources.
[ ] I know which state each command reads and which state it writes.
[ ] I have determined whether command ordering is mandatory.
[ ] I do not confuse assignment with mathematical equality.
[ ] I understand when += can mutate an object in place.
[ ] I control the scope and ownership of mutable state.
[ ] I have preconditions and postconditions for key functions.
[ ] I can state a loop invariant when a proof is needed.
[ ] I have a reason guaranteeing that loops terminate.
[ ] I have considered empty inputs, edge cases, and invalid data.
[ ] I distinguish queries from commands and explicitly state side effects.
[ ] I do not mutate inputs outside the declared contract.
[ ] I check state after both success and failure.
[ ] I do not assume multiple assignments form an atomic transaction.
[ ] I have a concurrency policy if multiple threads modify data.
[ ] I do not confuse RAM state with committed database data.
[ ] I do not treat a timeout as proof that no side effect occurred.
[ ] I test command sequences and invariants, not only final values.
[ ] I analyze complexity by operations, not by line count.
[ ] I combine other styles when they make the specification clearer.
~~~

**Conclusion:** Imperative programming is a way of expressing computation through **ordered steps that change state**. The three foundational tools are **sequence, selection, and iteration**; assignments, functions, mutable objects, and I/O allow building programs that perform real-world work. To understand an algorithm, trace **before–after states**, state **invariants**, prove **termination**, and verify **correctness along all valid paths**.

When connected to the operating system, network, and database, an "assign value" step in code is no longer enough to describe all effects: data can be shared, updated concurrently, partially written, or already committed before a timeout arrives. Therefore, reliable imperative design requires **clear state ownership, contracted side-effect boundaries, appropriate transactions or synchronization, and testing over state-transition sequences**. Understanding these deeply helps us choose and combine programming styles to fit the problem — rather than just picking a style with fewer lines.
