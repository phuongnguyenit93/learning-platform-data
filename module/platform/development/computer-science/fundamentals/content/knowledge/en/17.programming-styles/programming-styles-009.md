# Multi-Paradigm Languages and Choosing the Right Organization

In a learning platform, a feature for "calculating course progress" can be written with a loop, encapsulated in an object, expressed as a chain of data transformations, or pushed partly into an SQL query. All of them can return the exact same result, yet differ in **how state is organized, how responsibilities are split, testability, extensibility, and interaction with external systems**.

Languages such as Python, JavaScript, and Kotlin allow combining multiple **programming styles/paradigms** within the same program. That does not mean all styles are equivalent or should be mixed arbitrarily. A small data transformation problem may need only a few pure functions; an object with state and its own invariants may suit an enrollment session; and database reads/writes require attention to transactions and consistency regardless of which code style is used.

What matters is not "which style is best," but **which style makes the rules, data, and control flow of the current problem clearest**, while avoiding unnecessary constraints as the software evolves.

This lesson belongs to the **Programming Styles** chapter of computer science fundamentals. Its content connects computational thinking, logic, algorithms, data structures, and complexity with how programs run across runtimes, operating systems, networks, and databases.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **imperative**, **procedural**, **object-oriented**, **functional**, **declarative**, and **event-driven** styles at both conceptual and implementation levels.
2. Explain why a **multi-paradigm language** does not force an entire project into one single style.
3. Implement the same learning-progress rule using a loop, a pure function, and an object with a clear contract.
4. Choose how to represent state: local variable, lifecycle-managed object, immutable value, or durable database record.
5. Distinguish **programming style** from **software architecture**, **design patterns**, **execution models**, and **data structures**.
6. Combine pure computation with I/O, events, and queries without hiding errors, side effects, or concurrency hazards.
7. Evaluate choices by correctness, readability, cohesion, coupling, testability, performance, and real change needs.
8. Recognize overuse of wrapper classes, unreadable function chains, over-generalized configs, and superficial declarativeness.

## 1. What Is a Multi-Paradigm Language?

A **programming style** is a way of organizing how a problem and its computation steps are expressed. It generally answers questions such as: does the program describe **how to do it** or **what result is wanted**; where is state modified; does logic live in procedures, functions, or objects; is processing triggered by a direct call or an event?

A **multi-paradigm language** provides syntax, data models, and mechanisms to use **multiple organizational styles** within the same language.

For example, in Python you can write:

```python
numbers = [2, 3, 5]

# Imperative: explicitly specifies steps modifying a variable.
total = 0
for n in numbers:
    total += n

# An expression calling a built-in function:
total_again = sum(numbers)

# A transformation expressed as a comprehension:
squares = [n * n for n in numbers]

print(total, total_again, squares)  # 10 10 [4, 9, 25]
```

This snippet needs no classes, even though Python supports classes. Using `sum` does not turn the whole application into "pure functional programming" either.

### 1.1. Styles Are Not Completely Separate Boxes

A method inside an object-oriented program can use a loop. An object method can be a **pure function with respect to the given state**. An event callback can invoke a function issuing a declarative SQL query.

Therefore, style labels are **useful lenses**, not necessarily mutually exclusive categories.

### 1.2. Shorter Syntax Does Not Mean Better Style

A single expression packing many transformations can be shorter yet harder to verify than three clearly named steps. Conversely, writing a class with ten methods for simple addition increases how many places readers must inspect. **The goal is clarifying computational structure**, not minimizing line count at all costs.

## 2. Map of Major Programming Styles

| Style | Focuses on | Common indicators | Strengths when appropriate | Watch out for |
| --- | --- | --- | --- | --- |
| **Imperative** | *How is it done?* | Variable assignment, `if`, `for`, `while` | Direct, clear operational flow | Scattered state, hard to trace |
| **Procedural** | Organizing steps into procedures/functions | Functions taking inputs, calling helpers | Easy task decomposition | Overly long functions, global dependencies |
| **Object-oriented (OOP)** | Entities with state and behavior | Classes, objects, methods | Groups related invariants and lifecycles | Artificial classes, deep hierarchies |
| **Functional** | Computing via functions, limiting state mutation | Pure functions, immutable values, `map`/`filter` | Easy to reason about and test | Data copying overhead, hard-to-read pipelines |
| **Declarative** | *What result/relation is wanted?* | SQL, rule expressions | Reduces specifying execution mechanics | Execution cost hidden; semantics must be clear |
| **Event-driven** | Reacting when events occur | Handlers, callbacks, queues | Suits UIs, I/O, async tasks | Hard to trace timing, duplicates, out-of-order events |

Other paradigms such as **logic programming**, **reactive programming**, **dataflow programming**, or **data-oriented programming** enrich the picture. You do not need to master every paradigm before solving core problems; what matters is recognizing **responsibilities and data flow**.

### 2.1. Style Is Not Synonymous with Language

Python supports OOP without forcing classes. JavaScript has objects, first-class functions, and an event-driven model. Java has classes alongside lambda expressions, streams, and many other organizational tools. SQL centers on relational declarations, yet DBMSs can allow procedures, triggers, and imperative extensions.

Do not claim "language X only has style Y" based solely on common examples.

## 3. Imperative Style: Describing Sequential State Changes

**Imperative programming** represents a program as operations changing state over time. We write the calculation **step by step**.

Suppose a student has required lesson IDs and completed lesson IDs. We want the **number of required lessons completed**, ignoring lessons outside the required set.

```python
required_ids = [71, 72, 73]
completed_ids = {71, 73, 99}

done = 0
for lesson_id in required_ids:
    if lesson_id in completed_ids:
        done += 1

print(done)  # 2
```

Variable `done` changes across loop iterations. For beginners, seeing each step can feel very intuitive.

### 3.1. Correctness Depends on Data Assumptions

The example above implicitly assumes `required_ids` contains no duplicate IDs. If the required list were `[71,71,72]`, the count would count lesson 71 twice, violating the contract "count each lesson at most once."

If the goal is **counting distinct lesson IDs**, normalize to a set:

```python
required_ids = {71, 72, 73}
completed_ids = {71, 73, 99}

done = 0
for lesson_id in required_ids:
    if lesson_id in completed_ids:
        done += 1

print(done)  # 2
```

**Programming style alone does not guarantee data-model correctness.** A `set` structure and uniqueness contract clarify what "one lesson" means.

### 3.2. Loop Invariant

After processing the first `k` elements of the traversed collection, `done` equals the **number of elements in `completed_ids` among those processed so far**. Invariant:

- Initially true: zero elements checked, `done=0`.
- Maintained: increment by one on a completed lesson, unchanged otherwise.
- On termination: all required lessons have been checked.

Invariant thinking helps prove imperative code correct rather than testing only a few examples.

### 3.3. Imperative Does Not Always Mean External Side Effects

Mutating a **local variable** like `done` is not the same as writing to a database or mutating a caller-owned object. A function can use imperative statements internally while still returning identical results on identical inputs with no observable side effects.

## 4. Procedural Style: Splitting Work into Contracted Functions

**Procedural programming** organizes computation into procedures/functions so each unit performs one clearly named task.

```python
def count_completed_required(
    required_ids: set[int],
    completed_ids: set[int],
) -> int:
    count = 0
    for lesson_id in required_ids:
        if lesson_id in completed_ids:
            count += 1
    return count


def completion_ratio(
    required_ids: set[int],
    completed_ids: set[int],
) -> float | None:
    if not required_ids:
        return None
    count = count_completed_required(required_ids, completed_ids)
    return count / len(required_ids)


print(completion_ratio({71, 72, 73}, {71, 73}))  # 0.6666666666666666
print(completion_ratio(set(), set()))             # None
```

Here, `count_completed_required` owns **counting**, while `completion_ratio` owns the **ratio rule**. Returning `None` when there are no required lessons is this **example's convention**, not a mathematical value of `0/0`.

### 4.1. Why Not Put Everything in One Function?

When one function queries the DB, counts lessons, checks permissions, formats JSON, and sends notifications, testing the calculation without the entire external system becomes difficult.

Splitting into meaningful functions helps:

- Name algorithmic steps.
- Document preconditions and postconditions.
- Test each processing step independently.
- Swap storage mechanisms without altering calculation formulas.

Yet do not create a separate function for every `+` or `in` operator if doing so adds no meaning.

### 4.2. Procedural and Imperative Frequently Work Together

`count_completed_required` is a **procedural function** containing an **imperative loop**. That combination is completely normal, not a conflict between mutually exclusive styles.

## 5. Functional Style: Emphasizing Transformations, Limiting Shared State

**Functional programming** treats functions and function composition as core organizational tools. Many functional approaches emphasize:

- **Pure functions** where possible.
- **Immutable values** instead of mutating shared objects.
- **Higher-order functions** accepting or returning functions.
- **Expression-based data transformations**.
- **Referential transparency** in sections designed to be pure.

### 5.1. Same Problem Using Set Operations

```python
def completion_ratio_functional(
    required_ids: frozenset[int],
    completed_ids: frozenset[int],
) -> float | None:
    if not required_ids:
        return None
    return len(required_ids & completed_ids) / len(required_ids)


required = frozenset({71, 72, 73})
completed = frozenset({71, 73, 99})
print(completion_ratio_functional(required, completed))
# 0.6666666666666666
```

`frozenset` is a set that cannot add or remove elements after creation. The function does not mutate arguments, performs no I/O, and computes solely from inputs, making it easy to test and reason about.

However, **using `frozenset` does not turn the whole program pure**: callers can still read from networks or write to DBs. Purity is a property of a computation and its specific dependency environment, not a blanket label over every line in a project.

### 5.2. Higher-Order Functions with `map` and `filter`

```python
scores = [32, 74, 51, 90]


def is_passing(score: int) -> bool:
    return score >= 50


passing = list(filter(is_passing, scores))
doubled = list(map(lambda score: score * 2, passing))

print(passing)  # [74, 51, 90]
print(doubled)  # [148, 102, 180]
```

In Python, list comprehensions are often equally readable:

```python
passing = [score for score in scores if score >= 50]
doubled = [score * 2 for score in passing]
```

Both express **data transformations**, yet one should not claim `map`/`filter` is always faster or "more properly functional" for every task. Pick what reads clearly to your team and meets actual requirements.

### 5.3. Callback Side Effects Complicate Transformations

```python
events: list[int] = []


def record_and_double(value: int) -> int:
    events.append(value)  # Observable side effect.
    return value * 2
```

Passing `record_and_double` to `map` does not make it pure. The callback still mutates `events`. **Higher-order function syntax does not guarantee freedom from side effects.**

### 5.4. Trade-Offs of Immutability

If updating requires creating a new list of length `n` instead of editing an existing one, copying can cost `O(n)` time and memory. Some **persistent data structures** share structure to reduce copying, yet one should not assume standard Python `list` or `dict` provides structural sharing.

Functional style improves predictability, yet **memory usage and object allocation costs** still require analysis.

## 6. Object-Oriented Style: State, Behavior, and Invariants

**Object-oriented programming (OOP)** commonly organizes software around **objects with identity/state** and **methods** operating on that state.

Not every piece of data should become an object with methods. OOP is useful when managing an **entity with a lifecycle and invariants**.

### 6.1. Modeling a Stateful Study Session

Suppose a study session has required lessons and completed lesson IDs. Methods ensure **no lesson outside the required list is recorded**:

```python
class StudySession:
    def __init__(self, required_ids: set[int]) -> None:
        self._required = frozenset(required_ids)
        self._completed: set[int] = set()

    def complete(self, lesson_id: int) -> None:
        if lesson_id not in self._required:
            raise ValueError("Lesson does not belong to this session")
        self._completed.add(lesson_id)

    def ratio(self) -> float | None:
        if not self._required:
            return None
        return len(self._completed) / len(self._required)

    def completed_ids(self) -> frozenset[int]:
        return frozenset(self._completed)


session = StudySession({71, 72, 73})
session.complete(71)
session.complete(73)
session.complete(73)  # Set does not grow on duplicate ID.

print(session.ratio())          # 0.6666666666666666
print(session.completed_ids())  # frozenset({71, 73})
```

Here:

- `StudySession` has **state to maintain** across multiple calls.
- `complete` is a state-changing operation with a **precondition**.
- `ratio` is a read derived from current state.
- `completed_ids` returns an immutable view, preventing callers from accidentally mutating the internal set directly.

### 6.2. Underscores Are Not Security or Absolute Encapsulation

In Python, `_required` and `_completed` are **internal conventions**, not absolute access barriers. Other Python code can still touch them. Encapsulation here is a **collaboration contract**; critical authorization and persistent data rules must be enforced at the proper layers.

### 6.3. Stateful Objects Are Not Automatically Concurrency-Safe

Two tasks invoking methods on one mutable object may require synchronization depending on runtime and operations. Using classes or prefixing fields with underscores **does not create atomic guarantees for whole business sequences**.

For course enrollments requiring uniqueness across multiple processes, constraints/transactions in durable storage are still needed.

### 6.4. When Does OOP Become a Burden?

Example:

```python
class AddTwoNumbersManager:
    def execute(self, a: int, b: int) -> int:
        return a + b
```

Without state, lifecycle, swappable interfaces, or managed invariants, a simple `add(a,b)` function is easier to understand. **Wrapping math in a class does not make it more "professional."**

## 7. OOP and Functional Style Can Cooperate

A helpful combination is:

- Objects take responsibility for **managing state and invariants**.
- Pure functions take responsibility for **computing from normalized data**.

```python
def count_done(
    required: frozenset[int],
    completed: frozenset[int],
) -> int:
    return len(required & completed)


class ProgressTracker:
    def __init__(self, required: set[int]) -> None:
        self._required = frozenset(required)
        self._completed: set[int] = set()

    def complete(self, lesson_id: int) -> None:
        if lesson_id not in self._required:
            raise ValueError("Lesson does not belong to course")
        self._completed.add(lesson_id)

    def count(self) -> int:
        return count_done(self._required, frozenset(self._completed))
```

In this setup, set intersection is tested independently. The object still owns the session's lifecycle. If data later moves from memory to a database, the **counting rule** need not change.

### 7.1. OOP Does Not Require Inheritance

Having student and instructor accounts does not force a deep class hierarchy. Often, **composition** and narrow interfaces are much easier to control.

For instance, a "send notification" capability can be passed into a service object as a dependency rather than creating multiple subclasses just to switch between email and push delivery.

### 7.2. Object Invariants Differ from Persistent Data Invariants

An in-memory `ProgressTracker` rejects invalid IDs, yet when a user opens two sessions or hits multiple servers, that single object cannot coordinate all copies. **The database and its constraints remain the source of truth** for durable data.

## 8. Declarative Style: Describing Output Conditions Instead of Manual Loops

**Declarative programming** focuses on describing **conditions or relationships the result must satisfy**, while an execution engine chooses how to carry it out.

SQL is a common example: we specify **which rows and columns to return**, rather than manually writing loops to scan data pages and pick indexes.

### 8.1. Counting Completed Lessons in SQL

Suppose tables:

```sql
CREATE TABLE lesson (
    id BIGINT PRIMARY KEY,
    course_id BIGINT NOT NULL,
    required BOOLEAN NOT NULL
);

CREATE TABLE completion (
    learner_id BIGINT NOT NULL,
    lesson_id BIGINT NOT NULL,
    PRIMARY KEY (learner_id, lesson_id),
    FOREIGN KEY (lesson_id) REFERENCES lesson(id)
);
```

Here each `(learner_id, lesson_id)` pair appears at most once. To count **required lessons in course 7** and how many learner 101 completed:

```sql
SELECT
    COUNT(l.id) AS total_required,
    COUNT(c.lesson_id) AS completed_required
FROM lesson AS l
LEFT JOIN completion AS c
    ON c.lesson_id = l.id
   AND c.learner_id = 101
WHERE l.course_id = 7
  AND l.required = TRUE;
```

Here:

- `WHERE` selects required lessons in course 7.
- `LEFT JOIN` retains uncompleted required lessons.
- `c.learner_id = 101` sits inside `ON` so uncompleted lessons are not dropped.
- `COUNT(c.lesson_id)` ignores `NULL` on unmatched rows, counting completed lessons.
- The composite primary key on `completion` prevents duplicate completion records for the same learner and lesson.

When the required lesson set is empty, both counts are 0. **You cannot divide 0/0**; the business layer must decide whether to return `NULL`, no ratio, or another value.

### 8.2. SQL Does Not Eliminate Execution Cost

A short query can still:

- Scan huge numbers of rows.
- Use or bypass indexes.
- Build temporary tables and sort data.
- Wait on locks/transactions or hit disk.

**Declarative syntax does not mean constant-time execution underneath.** Inspect execution plans and run measurements appropriate to the DBMS.

### 8.3. SQL and Python Have Different Semantic Boundaries

In SQL:

- `NULL` has dedicated logic semantics, typically **three-valued logic**.
- Results without `ORDER BY` have no guaranteed order.
- `JOIN` can multiply row counts across 1:N relationships.
- Integrity and transactions belong to the storage engine, not Python loop details.

Do not rewrite SQL into Python loops merely out of habit with imperative style when the DB can process the dataset in place efficiently and accurately.

## 9. Declarative Expressions Also Appear in Multi-Paradigm Languages

Declarativeness is not restricted to SQL. Many languages express **which data to select** using expressions close to business questions:

```python
scores = [
    {"learner": 101, "score": 80},
    {"learner": 102, "score": 45},
    {"learner": 103, "score": 92},
]

passing_ids = [
    row["learner"]
    for row in scores
    if row["score"] >= 50
]

print(passing_ids)  # [101, 103]
```

This expression says "take the IDs of rows with passing scores," whereas an explicit loop creates a list, checks conditions, and calls `append`.

### 9.1. Declarativeness Is a Spectrum, Not a Switch

A list comprehension still has Python's **concrete execution semantics**; it is not handed to an SQL optimizer choosing indexes. It simply emphasizes **transformation outcomes** over step-by-step update commands.

Therefore, do not slap "declarative" on code and assume the runtime automatically optimizes every computation.

### 9.2. Avoid Cramming Side Effects into Expressions

If a comprehension calls a function writing to a DB or sending email, evaluating the expression triggers multiple side effects. Short syntax can hide **effect ordering and counts**; keep such actions where responsibilities are clear, especially when failures happen midway.

## 10. Event-Driven Style: Reacting to What Happened

**Event-driven programming** organizes behavior around events such as:

- User clicks "Mark complete."
- Server receives an HTTP request.
- A timer fires.
- A queue delivers a message.
- A network socket becomes readable.

The system registers **handlers/callbacks** to respond to those event types.

### 10.1. Illustrative Model

```mermaid
flowchart LR
    A["Learner clicks Complete"] --> B["Handler validates request"]
    B --> C["Service updates results"]
    C --> D["Database"]
    C --> E["Emit LessonCompleted event on success"]
    E --> F["Consumer updates statistics"]
    E --> G["Consumer sends notification"]
```

The diagram shows **responsibility boundaries**, not automatic atomicity between DB writes and event emission. If the DB transaction commits while publishing fails, the system needs mechanisms matching consistency requirements.

### 10.2. A Simple Python Event Handler

```python
from collections.abc import Callable


handlers: dict[str, list[Callable[[dict], None]]] = {}


def subscribe(event_name: str, handler: Callable[[dict], None]) -> None:
    handlers.setdefault(event_name, []).append(handler)


def emit(event_name: str, payload: dict) -> None:
    for handler in handlers.get(event_name, []):
        handler(payload)


received: list[int] = []
subscribe(
    "lesson_completed",
    lambda event: received.append(event["lesson_id"]),
)

emit("lesson_completed", {"lesson_id": 71})
print(received)  # [71]
```

This is an **in-memory, synchronous, single-process event emitter**, not a durable message broker. If a handler raises an exception, `emit` halts there unless an error policy exists. It also does not persist, retry, or broadcast to other processes.

### 10.3. Event-Driven Does Not Always Mean Asynchronous

Here, `emit` calls handlers **immediately** in a loop. Other frameworks schedule callbacks onto an event loop, spawn tasks, or send messages to remote queues.

**Events** describe triggering and communication, whereas **asynchronous/concurrent** describes execution mechanics. They relate, yet are not identical.

## 11. Asynchrony and Concurrency: Choose by I/O, Not Syntax Taste

In a network service, tasks often spend most of their time **waiting on I/O**: connecting to DBs, reading files, calling external APIs. Asynchronous style lets one execution thread **do other work while waiting**.

### 11.1. Example with `async` and `await`

```python
import asyncio


async def load_score(learner_id: int) -> tuple[int, int]:
    # Simulates an I/O wait, not a real query.
    await asyncio.sleep(0.01)
    return learner_id, 80


async def load_many_scores(ids: list[int]) -> list[tuple[int, int]]:
    tasks = [load_score(learner_id) for learner_id in ids]
    return await asyncio.gather(*tasks)


result = asyncio.run(load_many_scores([101, 102, 103]))
print(result)  # [(101, 80), (102, 80), (103, 80)]
```

`asyncio.gather` schedules coroutines concurrently on an event loop. It **does not automatically run heavy CPU math in parallel across CPU cores**. For real async I/O, speedups depend on whether underlying drivers support non-blocking `await`.

### 11.2. Do Not Use `time.sleep` to Fake Async Operations

Inside a coroutine on an event loop, calling a **blocking** function like `time.sleep` prevents the event loop from running other tasks during the sleep. `await asyncio.sleep(...)` yields control back to the event loop.

A synchronous library still blocks even when called inside `async def`. **The `async` keyword does not magically make internal calls non-blocking.**

### 11.3. Concurrency Is Not Automatically Safe with Shared State

Two tasks updating a shared counter or DB row can hit **race conditions**. Functional style reduces some risks by avoiding shared mutable state, yet cannot solve races at external data stores.

Ensuring uniqueness and transactional integrity across processes requires mechanisms at the corresponding **database, queue, or service**.

### 11.4. When Should Processing Stay Synchronous?

For a short CLI script with minimal networking and no concurrent serving requirements, synchronous code is easier to read and debug. Switch to async only when **real I/O concurrency needs exist**, or when the application framework requires it.

## 12. Style and Data Structures: Pick the Right Representation Before Syntax

A loop can be slow because it repeatedly scans a list, not because it is "imperative." A functional expression can be fast using a set, or sluggish if it recomputes the same data repeatedly.

### 12.1. Checking Many IDs

Given `n` registered IDs and `m` query IDs:

```python
def membership_list(
    registered_ids: list[int],
    query_ids: list[int],
) -> list[bool]:
    return [item in registered_ids for item in query_ids]


def membership_set(
    registered_ids: list[int],
    query_ids: list[int],
) -> list[bool]:
    registered = set(registered_ids)
    return [item in registered for item in query_ids]
```

Under a simple cost model:

- With a list, each lookup can take `O(n)`, totaling `O(mn)`.
- With a hash set, building the set averages `O(n)` and `m` lookups average `O(m)`, totaling `O(n+m)` while using `O(n)` extra memory.

Both functions use **comprehension syntax**, yet the huge difference comes from **data structures and algorithms**.

### 12.2. Same IDs, Different Needs

| Need | Common suitable structure |
| --- | --- |
| Fast membership check | `set` |
| Preserve author-defined lesson order | Ordered `list` |
| Look up profile by ID | `dict` mapping ID to record |
| Count event occurrences | `Counter` or map from ID to frequency |
| Durable multi-user enrollment data | Join table with keys and constraints |

Choosing the wrong data structure makes **every style** produce wrong answers: using a set for enrollment attempt history loses frequencies, while using a list instead of DB uniqueness constraints fails under concurrent inserts.

## 13. Organizing State by Lifetime

A useful lens is asking **how long state lives** and **who shares access to it**.

### 13.1. Temporary State Within One Function

```python
def count_positive(values: list[int]) -> int:
    count = 0
    for value in values:
        if value > 0:
            count += 1
    return count
```

`count` lives only for that single call. A loop and local variable are clear; no dedicated lifecycle object is needed.

### 13.2. State Across Multiple Operations on One Entity

If a lesson quiz tracks sequential actions during **one attempt**, an object enforcing invariants fits well:

```python
class QuizAttempt:
    def __init__(self, question_count: int) -> None:
        if question_count < 0:
            raise ValueError("Question count cannot be negative")
        self._question_count = question_count
        self._submitted: set[int] = set()

    def submit(self, question_index: int) -> None:
        if not 0 <= question_index < self._question_count:
            raise ValueError("Invalid question index")
        self._submitted.add(question_index)

    def submitted_count(self) -> int:
        return len(self._submitted)
```

`_submitted` lives alongside the quiz attempt. Placing valid operations next to the data clarifies the invariant "do not submit out-of-range indices."

### 13.3. Shared and Persistent State

If a learner logs in from two devices, state must persist across requests and coordinate updates. **An in-memory Python object is insufficient**; a DB, transactions, row versions, or synchronization mechanisms are required.

### 13.4. Flowchart for Choosing Where State Lives

```mermaid
flowchart TD
    A["State to manage"] --> B{"Used only within one calculation?"}
    B -- "Yes" --> C["Local variable / pure function"]
    B -- "No" --> D{"Tied to one entity or session?"}
    D -- "Yes" --> E["Object with clear invariants"]
    D -- "No" --> F["Re-examine data ownership scope"]
    E --> G{"Must persist across requests/machines?"}
    G -- "Yes" --> H["Durable store and transactions"]
    G -- "No" --> I["In-session state may suffice"]
    F --> H
```

This is a thinking framework, not a rigid decision tree. An application can equally apply **pure functions to immutable records loaded from a DB** without long-lived stateful objects.

## 14. Separating Pure Computation from I/O and Side Effects

A learning app can combine styles across **clean boundaries**:

1. Receive HTTP request and verify authorization.
2. Read data from the DB.
3. Compute progress over normalized data.
4. Format JSON response.
5. Send response or persist a transactional update.

```mermaid
flowchart LR
    A["HTTP / event handler"] --> B["Repository: DB I/O"]
    B --> C["Pure domain function"]
    C --> D["JSON formatting"]
    D --> E["Response / next event"]
```

### 14.1. Pure Core

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Progress:
    completed: int
    total: int
    rate: float | None


def compute_progress(
    required: frozenset[int],
    completed: frozenset[int],
) -> Progress:
    total = len(required)
    done = len(required & completed)
    rate = None if total == 0 else done / total
    return Progress(completed=done, total=total, rate=rate)


result = compute_progress(
    frozenset({71, 72, 73}),
    frozenset({71, 73, 99}),
)
print(result)  # Progress(completed=2, total=3, rate=0.6666666666666666)
```

`compute_progress` makes no network calls, writes no DB rows, and needs no framework. Given identical input sets, it returns equivalent data.

### 14.2. Application Layer Coordinating I/O

```python
from collections.abc import Callable


def load_progress(
    learner_id: int,
    course_id: int,
    fetch_ids: Callable[[int, int], tuple[set[int], set[int]]],
) -> Progress:
    if type(learner_id) is not int or learner_id <= 0:
        raise ValueError("Invalid learner_id")
    if type(course_id) is not int or course_id <= 0:
        raise ValueError("Invalid course_id")

    required, completed = fetch_ids(learner_id, course_id)
    return compute_progress(frozenset(required), frozenset(completed))


def fake_fetch_ids(
    learner_id: int, course_id: int
) -> tuple[set[int], set[int]]:
    return {71, 72, 73}, {71, 73}


print(load_progress(101, 7, fake_fetch_ids))
```

`fetch_ids` is an injected dependency. In tests, we supply fake data; in production, we pass a DB query function.

This **does not mean** every app needs a DI container, repository framework, or complex abstractions. A narrow callback may suffice for current needs.

### 14.3. Access Permissions Are Not Part of Mathematical Computation

`load_progress` checks positive IDs, yet does not verify **whether the caller is authorized to view that learner's data**. Real APIs must authenticate and authorize before returning data. Pure functions isolate math; they **do not replace security**.

## 15. Error-Handling Styles and Result Contracts

An important organizational decision is **where errors arise and how they propagate**.

### 15.1. Exceptions for Invalid Inputs

```python
def ratio(done: int, total: int) -> float | None:
    if type(done) is not int or type(total) is not int:
        raise TypeError("Integers required")
    if not 0 <= done <= total:
        raise ValueError("Require 0 <= done <= total")
    if total == 0:
        return None
    return done / total
```

Here:

- Wrong types or out-of-range inputs are **contract errors**.
- A zero total is a **valid case**, represented conventionally as `None`.

Never return `0.0` for all errors just to simplify the return type: `0.0` can be misread as **actual 0% progress**.

### 15.2. Explicit Result Types

Some designs use a **sum type** like `Result[Value, Error]` to represent "success or failure" as values instead of raising exceptions. In Python this can be illustrated simply:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Ok:
    value: int


@dataclass(frozen=True)
class Err:
    message: str


def parse_nonnegative_int(text: str) -> Ok | Err:
    try:
        value = int(text)
    except ValueError:
        return Err("Not an integer")
    if value < 0:
        return Err("Cannot be negative")
    return Ok(value)
```

This merely illustrates two **success** and **error** branches. When many operations share the same contract, result types can be generalized; there is no need to build a framework just to wrap one integer parser.

### 15.3. Do Not Pick One Error Style Across the Whole System out of Habit

I/O errors may need retries; permission errors need rejection responses; validation errors need clear messages; programming bugs must be caught and fixed. Choosing exceptions vs. result values is a **contract design decision**, not just style preference.

## 16. Concurrency, Idempotency, and Transactions: Style Does Not Replace Constraints

Suppose two devices simultaneously mark lesson 71 complete for learner 101. A Python class holding a `set` deduplicates inside one process, yet cannot guarantee uniqueness across **two servers**.

### 16.1. Persistent Constraints in the DB

```sql
CREATE TABLE completion (
    learner_id BIGINT NOT NULL,
    lesson_id BIGINT NOT NULL,
    completed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (learner_id, lesson_id)
);
```

The composite primary key ensures **at most one row per learner–lesson pair** in the table, even under concurrent writes handled by the DBMS.

Yet if the domain needs to record **every study attempt**, one row per pair no longer fits. That requires an event/attempt model with its own identifiers.

### 16.2. Handlers Can Be Invoked Again

In queued event systems, messages can be redelivered after crashes or retries per system guarantees. Thus handlers need clear policies:

- Does the event carry a **unique identifier**?
- Can the operation **repeat without changing the outcome**?
- How are state writes and processing acknowledgments coordinated?
- What happens if a notification sends twice?

Handlers written in functional or OOP style can both fail if these conditions are ignored.

### 16.3. DB Transactions and Event Publishing

When the requirement is "save completion and reliably emit an event," writing:

```text
db.save_completion(...)
queue.publish("LessonCompleted", ...)
```

does not make DB and queue atomic. A common solution writes an **event record into an outbox table in the same DB transaction**, then relays it externally with proper retry handling.

This is a **distributed consistency** problem, not solved by changing a loop to `map` or moving a function into a class method.

## 17. Style and Complexity: Read the Work Beneath the Syntax

In algorithm analysis, separate **operation counts** from **code syntax**.

### 17.1. Same Result, Different Resource Usage

```python
def sum_positive_loop(numbers: list[int]) -> int:
    total = 0
    for n in numbers:
        if n > 0:
            total += n
    return total


def sum_positive_expression(numbers: list[int]) -> int:
    return sum(n for n in numbers if n > 0)
```

Under constant-cost integer operations, both scan `n` elements in `O(n)` time. The generator inside `sum(...)` avoids allocating an intermediate list of positive numbers; it still iterates and filters.

You cannot assume the functional expression is always faster; measure on the actual runtime, data size, and workload.

### 17.2. Switching to Sorting Can Change Complexity

If the goal is deduplicating IDs, using:

```python
unique_sorted = sorted(set([3, 1, 3, 2]))
print(unique_sorted)  # [1, 2, 3]
```

can incur `O(u log u)` sorting cost over `u` distinct IDs on top of building the set. If the requirement asks to preserve **first-appearance order**, this solution **breaks the contract** despite looking tidy.

### 17.3. I/O Often Matters More Than Handler Syntax

A function making 100 API or DB calls inside a loop spends far more time on I/O than an `O(n)` in-memory calculation. Converting:

```python
items = [fetch_by_id(item_id) for item_id in ids]
```

from a loop to a comprehension **does not reduce I/O count**. Fixing N+1 requires changing the **access pattern** (batch queries, joins, valid caching), not syntax.

## 18. An Application Can Combine Styles Across Different Layers

A pragmatic design might look like:

| Layer | Commonly suitable organization | Why |
| --- | --- | --- |
| Mathematical calculations | Pure functions or small procedures | Easy to test, clear input/output specs |
| Dataset rules | Set expressions or declarative queries | Focuses on relations and conditions |
| Lifecycle entities | Objects with clear invariants | Manages valid state transitions |
| HTTP / UI | Event-driven handlers/callbacks | Matches request and event flows |
| Database access | Repositories or dedicated query functions | Hides driver details, declares I/O |
| Multi-service network calls | Sync or async as needed | Manages timeouts and concurrency |
| Batch / ETL | Data pipelines, iterators, transform functions | Processes large data in batches/streams |

These are **suggestions**, not mandatory rules. A tiny CLI tool may need no repository class; a large framework may impose other constraints.

### 18.1. Do Not Let Style Blur Dependency Boundaries

If progress calculation directly imports HTTP request objects, ORM classes, and HTML builders, it couples too many layers. Separating I/O from computation core lets you:

- Change DBs with minimal impact on logic.
- Test math without spinning up a server.
- Reuse logic in CLIs or batch jobs.

### 18.2. DRY Does Not Mean Merging Everything That Looks Alike

Two rules both using threshold 50 might belong to separate policies: course passing and scholarship eligibility. If the scholarship threshold later changes, sharing one constant breaks one of them.

Reuse only when shared parts have **shared semantics and shared reasons to change**, not merely matching syntax.

## 19. Avoid Forcing One Design Pattern onto Everything

### 19.1. Too Many Classes for Simple Math

```text
IProgressCalculator
  -> ProgressCalculatorFactory
     -> DefaultProgressCalculator
        -> ProgressCalculatorAdapter
           -> performs division
```

If a project needs one stable formula with no real variants, extra classes make finding the logic harder than one function with a clear contract.

### 19.2. Overusing Transformation Chains

A pipeline nesting ten `map`, `filter`, and `reduce` calls can be harder to understand than named intermediate variables or a couple of loops. Functional style should not optimize line count over readability.

### 19.3. Overusing Inheritance

Building deep class trees for every combination of user role or course type tightly couples policies. **Composition** or data-driven roles/permissions often fit better.

### 19.4. Overusing Events for Immediate-Response Operations

If callers need an immediate validation answer, routing through multiple event queues and waiting for replies complicates control flow unnecessarily. Event-driven design shines when reactions are **genuinely decoupled in time or responsibility**, not as a replacement for synchronous function calls.

### 19.5. Overusing "Declarative" Configs to Hide Everything

Overly complex configuration files or dynamic rule engines can be harder to debug than ordinary code. When a task is basically a clear sequence of steps, functions and loops fit better than inventing a custom DSL.

## 20. Distinguishing Style, Architecture, and Execution Models

Related concepts answering different questions:

| Concept | Core question | Example |
| --- | --- | --- |
| **Programming style** | How is logic expressed and organized? | Procedural, OOP, functional |
| **Design pattern** | How is a recurring structural problem solved? | Strategy, Observer, Adapter |
| **Software architecture** | What are major components and dependencies? | Layered, hexagonal, event-driven architecture |
| **Execution model** | How does work run at runtime? | Threads, processes, event loops, async |
| **Data structure** | How is state represented and accessed? | Lists, sets, maps, trees |
| **Data model** | What do entities, relations, and constraints mean? | Student, course, enrollment tables |

An **event-driven architecture** can have OOP consumers using pure functions for calculations and declarative SQL to persist data.

### 20.1. No Style Replaces Proving Correctness

Regardless of style, problems still require:

1. Input/output specifications.
2. Edge-case handling.
3. Invariants and termination arguments for loops/recursion.
4. Integrity checks for shared state.
5. Appropriate testing and cost measurement.

Style helps **organize code and evidence**, not serve as proof of correctness by itself.

## 21. Process for Choosing Styles for a Task

### Step 1 — Identify Inputs, Outputs, and Side Effects

Write a one-sentence summary of inputs and return values; list whether the task writes files, hits networks, mutates objects, or updates DBs. If no long-lived state is needed, start with a simple function.

### Step 2 — Separate Data Transformations from Lifecycle Management

Data transformations fit pure functions or procedures. Entities holding state and invariants across multiple operations suit object models.

### Step 3 — Identify the Source of Truth

When data must stay consistent across requests, place integrity at the proper data store. Never mistake an in-memory class or set for distributed transactions.

### Step 4 — Leverage Built-in Capabilities

When the DB can query datasets cleanly in SQL, avoid pulling every row into Python to filter manually. When runtimes offer built-in iterators and functions, avoid inventing custom rule languages.

### Step 5 — Evaluate Complexity and Testability

Favor organization that teammates can:

- Read contracts for without opening dozens of files.
- Test for both normal and edge cases.
- Trace data and errors through.
- Measure for CPU, memory, and I/O counts.

### Step 6 — Refactor When Evidence of Change Appears

When two parts genuinely evolve under one rule, extract the shared piece. When real variants emerge, consider Strategy, callbacks, or interfaces. Avoid speculative layers built just because "we might need them someday."

### Condensed Decision Flowchart

```mermaid
flowchart TD
    A["Task to solve"] --> B{"Has I/O or durable state?"}
    B -- "No" --> C["Pure function / clear procedure"]
    B -- "Yes" --> D["Separate I/O and transaction layer"]
    C --> E{"Entity state across multiple operations?"}
    D --> E
    E -- "Yes" --> F["Consider object with invariants"]
    E -- "No" --> G["Keep simple functions/values"]
    F --> H{"Large data processable in DB?"}
    G --> H
    H -- "Yes" --> I["Consider declarative SQL"]
    H -- "No" --> J["Algorithm on suitable data structures"]
    I --> K["Test, measure cost, and manage errors"]
    J --> K
```

This diagram is not meant to cover every project; it reminds us that **choosing a style follows understanding the problem and data**.

## 22. Practice Exercises and Suggested Answers

### Exercise 1 — Identifying Styles

Given four descriptions:

1. Use a `for` loop to accumulate monetary totals.
2. Define a `ShoppingCart` class with `add_item` and `total` methods.
3. Write `SELECT SUM(amount) FROM payment ...`.
4. Register a handler for `PaymentCompleted` events.

Classify each primary style.

**Answer:** (1) imperative; (2) OOP; (3) declarative; (4) event-driven. A real program can combine all four.

### Exercise 2 — Procedural vs. Pure Functions

A function averaging a list of integers only reads the list, returns a float, and writes nothing outside. If internally it uses a loop and variable `sum_value`, can it be considered a pure function?

**Answer:** Yes, if output depends solely on input values and no observable side effects occur. **Pure functions are not required to be single expressions or use `map`/`reduce`.**

### Exercise 3 — Empty Cases

A progress function returns `None` when there are no required lessons. If a developer refactors it to `return done/max(total,1)`, what does it return for `total=0`, and does it preserve the contract?

**Answer:** Returns `0.0` when `done=0`, changing meaning from "undefined" to "0%." That is a **contract change**, not merely a style change.

### Exercise 4 — When Are Objects Needed?

A Celsius-to-Fahrenheit converter is stateless. A quiz attempt must store answered questions and forbid submitting invalid question indices. Which suits a stateful object better?

**Answer:** The quiz attempt, because it has a lifecycle and invariants across operations. Temperature conversion needs only a function with clear inputs/outputs.

### Exercise 5 — SQL and COUNT

When counting completed required lessons with `LEFT JOIN`, why use `COUNT(c.lesson_id)` instead of `COUNT(*)` to get 0 when none are completed?

**Answer:** `LEFT JOIN` still emits a joined row with `NULL`s on the `c` side for unmatched lessons; `COUNT(*)` counts that row, while `COUNT(c.lesson_id)` skips `NULL`.

### Exercise 6 — Sets and Occurrence Counts

Input contains three completion events for lesson 71 and one for lesson 72. If the requirement asks for "distinct completed lessons," does a set fit? If it asks for "how many times the learner clicked complete," is a set enough?

**Answer:** A set fits distinct lessons; it is **insufficient** for event counts because frequencies and timestamps are lost.

### Exercise 7 — Event-Driven and Async

An `emit` function loops over registered handlers and calls them sequentially. Is this system event-driven? Is it automatically asynchronous?

**Answer:** It is event-driven because behavior triggers via events/handlers, yet **not automatically async**. This code executes synchronously.

### Exercise 8 — Async Does Not Change CPU Work

A program computes huge Fibonacci numbers via a CPU loop wrapped in `async def`. Does that automatically parallelize computation across multiple cores?

**Answer:** No. `async def` does not turn CPU loops into multi-core parallel tasks. Use suitable parallel execution mechanisms if needed.

### Exercise 9 — Style vs. Algorithm

Two functions both use comprehensions, yet Function A searches a list per ID while Function B builds a set then looks up. With `n` records and `m` lookups, what are their model costs?

**Answer:** A can cost `O(mn)`; B averages `O(n+m)` under good hashing at `O(n)` memory cost. The difference comes from data structures, not comprehension syntax.

### Exercise 10 — Can Objects Guarantee System-Wide Uniqueness?

Two servers both create a `StudySession` for one learner and both record lesson 71 complete. Why is the `set` inside each object insufficient to forbid two DB records?

**Answer:** Both sessions hold separate in-memory state. Constraints/transactions at the durable data store and concurrent write handling are required.

### Exercise 11 — Avoiding Premature Abstraction

An application has one percentage formula, yet the team proposes `IProgressFactory` plus six speculative subclasses. Which questions evaluate this?

**Hint:** How many real variants exist, do they share one contract, do they change together or separately, and do extra classes simplify tests/maintenance? A small function likely fits better.

### Exercise 12 — Error Handling

`ratio(done,total)` returns `None` for `total=0`, yet raises `ValueError` for `done>total`. Why not merge both into `0.0`?

**Answer:** One is valid data lacking a denominator; the other breaks business rules. Merging prevents callers from distinguishing **missing denominator** from **invalid data**.

### Exercise 13 — Reading a Declarative Query

Does `SELECT ... FROM lesson LEFT JOIN completion ... WHERE ...` automatically guarantee fast execution? What tools/observations are needed at scale?

**Answer:** No. Inspect query plans, indexes, row counts, execution times, I/O counts, and verify join/filter correctness.

### Exercise 14 — Comprehensive Synthesis Problem

Design "mark complete and update progress" serving both web requests and batch imports. Name at least three responsibility parts and suitable styles.

**Hint:** HTTP/event handlers parse requests and authenticate; a service function coordinates the write transaction; a pure function calculates progress on ID sets; SQL or a repository queries data; optional analytics events decouple downstream tasks. More important than style names are **contracts and I/O boundaries**.

## 23. Checklist Before Choosing or Combining Styles

1. **Problem:** are inputs, outputs, state, and side effects clearly described?
2. **Data:** have suitable lists, sets, maps, trees, or relational tables been selected?
3. **Processing unit:** is a small procedural function enough, or is a lifecycle-managed object needed?
4. **Purity:** can calculation be separated from I/O for easier testing?
5. **Invariants:** if using objects, do methods protect valid state?
6. **Declarativeness:** can data querying/filtering be expressed cleanly in SQL or data expressions?
7. **Events:** is there a genuine need for time-decoupled reactions or multiple consumers?
8. **Async:** is there substantial I/O waiting with non-blocking library support?
9. **Concurrency:** how are shared state and durable data synchronized?
10. **Error contracts:** are empty/absent values distinguished from invalid inputs?
11. **Dependencies:** do modules avoid pulling HTTP/DB objects into computation functions?
12. **Reuse:** do shared pieces share actual meaning and reasons to change?
13. **Complexity:** have passes, memory copies, I/O counts, and N+1 queries been evaluated?
14. **Testing:** are outputs, invariants, edge cases, concurrency, and I/O errors tested?
15. **Readability:** can teammates trace data and side effects without navigating hidden layers?
16. **Compatibility:** do chosen styles and libraries fit the project's runtime version, OS, and tooling?
17. **Real need:** are we solving today's problem or building a framework for hypothetical variants?

**Remember:** a **multi-paradigm language** lets you organize programs in many ways; it is not a mandate to force every function into objects, functional pipelines, or event buses. **Imperative** clarifies steps; **procedural** divides work; **object-oriented** manages state and invariants; **functional** controls transformations and side effects; **declarative** focuses on result conditions; **event-driven** fits triggers and decoupled tasks. Choose based on **data, state lifecycles, I/O, correctness requirements, complexity, and testability**, combining styles whenever doing so makes software clearer and more reliable.
