# Mutable Data, Immutable Data, and Program State

A learner finishes lesson `cs-02`, and the system updates the list of completed lessons. If two parts of the program hold references to that list, does updating it in one place change what the other place sees? If the program wants to save a **progress snapshot before updating**, is simply assigning the list to another variable enough? If two update requests arrive concurrently, how do we avoid losing one change?

These are questions about **mutable data**, **immutable data**, and **program state**. They directly impact algorithm correctness, testability, API design, concurrency handling, and storage. Knowing whether data **can be modified in place** or only via creating a new version helps distinguish a mathematical value from an object managed by a program.

This lesson belongs to the **Data Models** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, a curriculum building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity, while connecting concepts to how programs run on operating systems, networks, databases, and real-world problems. Examples use **Python 3.10+**, though the principles apply far beyond any single programming language.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **value**, **object**, **variable/name**, **reference**, and **program state**.
2. Explain the difference between **in-place mutation** and **name rebinding**.
3. Recognize **aliasing**: two names pointing to the same mutable object; predict the impact of mutating that object.
4. Compare **shallow copy**, **deep copy**, **immutable data**, and **version-creating updates**.
5. Model an update using a state transition function `S' = f(S, event)`, stating preconditions, postconditions, and invariants.
6. Distinguish **shallow** immutability from **deep** immutability across nested structures; understand the limits of `tuple`, `frozenset`, and `dataclass(frozen=True)`.
7. Analyze trade-offs in clarity, performance, memory, and concurrency when choosing how to store and update data.
8. Design tests that catch bugs caused by shared references, unintended input mutation, or lost updates when multiple actors work concurrently.

## 2. Value, Object, Variable, and Program State

At an introductory level, we can distinguish four concepts:

- **Value:** information such as the number 5, the string `"cs-01"`, or a set of lesson codes.
- **Object:** an entity in the language's execution model that can carry a type, identity, and data.
- **Name/variable:** a means for the program to access or reference a value/object. Exact representation depends on the language.
- **Program state:** information that can change over time and influence subsequent behavior, such as contents of data structures, variables, pointers, files, or stored records.

In Python, a name like `completed` is **bound to** an object; ordinary name assignment **does not copy** the object:

```python
completed = ["cs-01", "logic-01"]
other_name = completed

assert other_name is completed
assert other_name == completed
```

Both names reference the same list object. `is` checks **same object identity**, whereas `==` typically checks **value/content equality** as defined by the type.

### 2.1. Same Value Does Not Mean Same Object

```python
a = ["cs-01", "logic-01"]
b = ["cs-01", "logic-01"]

assert a == b       # Equal content.
assert a is not b   # Two separately created lists.
```

Do not use `is` to compare contents of strings, numbers, or lists; optimizations such as *interning* can cause certain objects to happen to share identity. In Python, the idiomatic use of `is` is checking **singletons**, especially `value is None`.

### 2.2. State Has Scope

A program can have:

| State Kind | Example | Who Observes or Updates It? |
| --- | --- | --- |
| **Local** | Temporary variable inside a function call | Current call and functions passed a reference |
| **Object** | Completed-lessons list of a progress record | Everything holding access to the same object |
| **Process-wide** | Caches, active configuration | Multiple parts within the same process |
| **Persistent** | Progress records in a database | Different requests, processes, machines |
| **Distributed** | Session state and caches across multiple services | Components updating not necessarily synchronously |

When saying "the state changed", specify **which state**, **in which scope**, and **at what time**. Mutating a Python list does not automatically mean data in the database has been updated.

## 3. Mutable and Immutable: Core Definitions

A **mutable object** allows modifying part of the contents of **that very object** after creation. An **immutable object** does not allow changing the object's own value after creation through operations supported by its type.

In Python:

| Data Type | Usually Mutable? | Notes |
| --- | --- | --- |
| `list` | Yes | Supports `append`, mutating `a[i]`, `pop`. |
| `dict` | Yes | Can add, change, remove key/value pairs. |
| `set` | Yes | Supports `add`, `remove`, `discard`. |
| `bytearray` | Yes | Individual bytes can be modified. |
| `int`, `bool`, `float` | No | Operations produce new result values/objects without mutating old numbers. |
| `str`, `bytes` | No | Cannot assign directly to character/byte positions. |
| `tuple` | Immutable in **element slots** | Elements inside can still be mutable objects. |
| `frozenset` | Cannot add/remove elements after creation | Elements must be hashable. |

Mutability is a property of **objects and operation interfaces**, not simply a property of **variable names**. A name can be rebound to another object even if the previous object was immutable.

### 3.1. In-Place Mutation

```python
completed = ["cs-01"]
alias = completed

completed.append("logic-01")

assert completed == ["cs-01", "logic-01"]
assert alias == ["cs-01", "logic-01"]
assert alias is completed
```

`append` **modifies the contents of the existing list**. Because `alias` points to the same object, observers via that name also see the new element.

### 3.2. Name Rebinding

```python
completed = ["cs-01"]
alias = completed

completed = completed + ["logic-01"]

assert completed == ["cs-01", "logic-01"]
assert alias == ["cs-01"]
assert completed is not alias
```

The expression `completed + ["logic-01"]` creates a new list, and then the name `completed` is **rebound**. The old list is not mutated by this concatenation; `alias` still points to it.

**Both snippets produce the same final value when read through `completed`, yet their impact on other names differs.** This is why a function whose "result looks right" can still cause state bugs elsewhere.

### 3.3. Immutable Does Not Mean Unchanging Name

```python
count = 3
count = count + 1
assert count == 4
```

No integer object 3 was mutated into 4; the name `count` was bound to a new integer value. For proving program correctness, distinguishing **changing name bindings** from **changing object contents** is very helpful.

## 4. Aliasing: Multiple Names, One Mutable Object

**Aliasing** occurs when two or more references lead to **the same object**. If that object is mutable, a modification can be observed through all related references.

```mermaid
flowchart LR
    A["completed"] --> L["List in memory"]
    B["cached_completed"] --> L
    L --> X["cs-01"]
    L --> Y["logic-01"]
```

The diagram illustrates only reference relationships, not the exact physical heap layout in every interpreter.

### 4.1. Bug with Progress Snapshots

```python
completed = ["cs-01"]
before = completed          # Does not create a copy.

completed.append("logic-01")

assert before == ["cs-01", "logic-01"]
```

The name `before` sounds like "prior state", yet it actually holds a **live reference** to the very list being mutated. If an independent snapshot of the top-level elements is needed, create an appropriate copy:

```python
completed = ["cs-01"]
before = completed.copy()

completed.append("logic-01")

assert before == ["cs-01"]
assert completed == ["cs-01", "logic-01"]
```

Whether `copy()` suffices also depends on **nested structures**, explained in a later section.

### 4.2. Reference Graphs and Ownership

In a model with many objects, references form a **graph**: an object can point to child objects, and multiple parent objects can point to the same child object.

When designing, ask:

- Who is the **logical owner** of the data structure?
- Who is allowed to **mutate** it?
- Do any readers hold **shared references**?
- Will a called function **mutate its input** or **create a new result**?
- Is an **immutable snapshot** needed or just a **live changing view**?

Answering these questions reduces bugs from hidden state dependencies.

## 5. Function Parameters and Side Effects

Python passes **object references by binding parameter names**: a function's parameter name is bound to the object provided by the call. This does not mean every assignment inside the function changes a name on the caller's side.

### 5.1. Function Mutating a Mutable Input

```python
def mark_complete_in_place(completed: list[str], lesson: str) -> None:
    if lesson not in completed:
        completed.append(lesson)


progress = ["cs-01"]
mark_complete_in_place(progress, "logic-01")
assert progress == ["cs-01", "logic-01"]
```

The function does not return a new list, yet has a **side effect** on the `progress` object held by the caller.

### 5.2. Function Creating a New Output

```python
def with_completed(completed: list[str], lesson: str) -> list[str]:
    result = completed.copy()
    if lesson not in result:
        result.append(lesson)
    return result


progress = ["cs-01"]
updated = with_completed(progress, "logic-01")
assert progress == ["cs-01"]
assert updated == ["cs-01", "logic-01"]
assert updated is not progress
```

This function creates a new result, preserving the input list at the **list level**, while still reusing **references to the elements** inside. Since the elements here are immutable strings, the design is safe enough for the case at hand.

### 5.3. Rebinding a Parameter Does Not Rebind the Caller's Name

```python
def rebind_local(items: list[int]) -> None:
    items = [9, 9]     # Only rebinds items inside function scope.


values = [1, 2]
rebind_local(values)
assert values == [1, 2]
```

Compare with `items[:] = [9,9]`: that operation **mutates the original list in place** and is observed by the caller. The two forms look similar yet carry different state contracts.

## 6. Shallow Copy and Deep Copy

A nested structure makes copying more complex. For example, a learner profile has a list of scores and contact info:

```python
student = {
    "id": "sv-01",
    "scores": [70, 85],
    "profile": {"city": "Da Nang"},
}
```

### 6.1. Shallow Copy

A shallow copy creates a **new container object** while keeping references to **existing child objects**:

```python
student = {"id": "sv-01", "scores": [70, 85]}
snapshot = student.copy()

assert snapshot is not student
assert snapshot["scores"] is student["scores"]

student["id"] = "sv-02"
assert snapshot["id"] == "sv-01"   # Top-level key is independent.

student["scores"].append(95)
assert snapshot["scores"] == [70, 85, 95]  # Child list is shared.
```

A shallow copy **is not enough** to protect a snapshot if mutable child objects continue to be updated.

### 6.2. Deep Copy

`copy.deepcopy` attempts to recursively copy child objects and handle repeated references within a single copy operation:

```python
from copy import deepcopy

student = {"id": "sv-01", "scores": [70, 85]}
snapshot = deepcopy(student)

student["scores"].append(95)

assert student["scores"] == [70, 85, 95]
assert snapshot["scores"] == [70, 85]
assert snapshot["scores"] is not student["scores"]
```

However, **not every object can or should be deep-copied**: open files, network connections, synchronization locks, and objects with custom resource management may not support deep copying or may lack the desired copy semantics. Deep copying can also consume significant memory and time.

### 6.3. Copy Strategy Selection Table

| Approach | Creates new container? | Isolates mutable children? | When to use? |
| --- | --- | --- | --- |
| `alias = original` | No | No | Intentionally sharing the same object |
| `original.copy()` | Yes, at outer level | **No** by default | Immutable elements or only outer separation needed |
| `list(original)` | Yes, creates a new list | No by default | Creating a new list from an iterable |
| `copy.deepcopy(original)` | Usually yes | Usually yes for supported types | True deep copy needed and types are understood |
| Immutable data design | Depends on structure | Cannot be mutated per API design | Safer sharing and version retention needed |

**Do not use deep copy as an automatic reflex.** First determine which structures can change, how deep nesting goes, and what level of isolation is needed.

## 7. Shallow Immutability and Deep Immutability

A container that disallows changing **its element references** does not mean all data reachable through it is immutable.

### 7.1. A `tuple` Containing a List Still Sees Changes

```python
group = (["sv-01", "sv-02"], "course-01")
members = group[0]

members.append("sv-03")

assert group[0] == ["sv-01", "sv-02", "sv-03"]
```

We cannot assign `group[0] = [...]` because tuple slots are immutable. Yet the list object **sitting inside that slot** can still be mutated.

### 7.2. `dataclass(frozen=True)` Does Not Freeze Child Data

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Attempt:
    learner_id: str
    answers: list[str]


attempt = Attempt("sv-01", ["A", "B"])
attempt.answers.append("C")
assert attempt.answers == ["A", "B", "C"]
```

`frozen=True` prevents reassigning attributes like `attempt.answers = [...]` via normal interfaces, yet **does not turn the list inside the attribute into immutable data**. Moreover, low-level mechanisms or privileged code can bypass restrictions on some APIs; this is not a security boundary.

### 7.3. Deep Immutability Through Appropriate Types

In Python, you can choose nested structures containing only immutable values:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class AttemptSnapshot:
    learner_id: str
    answers: tuple[str, ...]


answers = ["A", "B"]
snapshot = AttemptSnapshot("sv-01", tuple(answers))
answers.append("C")

assert snapshot.answers == ("A", "B")
```

Here, `answers` is a tuple of strings (which are also immutable), so the answer state **is not altered** through references to the original list. If the tuple held another mutable object, the conclusion would have to be revisited.

**Deep immutability** is a property of **the entire reachable data graph**, not guaranteed simply by a class name or a single keyword.

## 8. `frozenset` and the Role of Sets in State

The state "completed lessons" is essentially **a set of lesson codes**, with no ordering or duplicate requirements. Therefore, `frozenset[str]` is an appropriate representation when an immutable state version is desired:

```python
completed = frozenset({"cs-01", "logic-01"})
updated = completed | {"db-01"}

assert completed == frozenset({"cs-01", "logic-01"})
assert updated == frozenset({"cs-01", "logic-01", "db-01"})
assert completed is not updated
```

Union creates a new result set object; the original set does not change. Elements of a `frozenset` must be **hashable**; in the example, lesson codes are strings, so they fit.

### 8.1. When Should a Set Not Be Used?

If the business requires:

- **Learning order:** which lesson was completed first?
- **Retry count:** how many times was each lesson submitted?
- **Historical scores:** what score was earned on each attempt?
- **Timestamps:** when was it completed?

then a single set of lesson codes **lacks sufficient data**. You may need an **event list**, a mapping from lesson code to completion details, or structured records. Choosing an immutable type does not fix **a data model missing important fields**.

### 8.2. Sets, Lists, and Records Serve Different Roles

| Problem | Potentially Suitable Representation | Reason |
| --- | --- | --- |
| Deduplicated list of completed lessons | `frozenset[str]` | Only set membership is needed |
| Chronological submission history | `tuple[AttemptEvent, ...]` or DB log | Requires order, timestamps, counts |
| Current scorecard by lesson | Mapping from lesson code to score | Requires lookup by key |
| Ordered sequence of lessons | `tuple[str, ...]` | Order is part of the semantics |
| Rapidly updated study-turn counter | Privately owned mutable object | Frequent updates, controlled scope |

## 9. State and State Transition Functions

A clear modeling approach separates:

- **Current state** `S`.
- **Event or update request** `e`.
- **State transition function** `f`.
- **New state** `S'`.

```text
S' = f(S, e)
```

Example:

```text
S = {cs-01, logic-01}
e = Complete db-01
S' = {cs-01, logic-01, db-01}
```

Instead of hiding changes inside a global list, design functions that **take a state and request and return a new state**. If the function does not read/write external data and its inputs are immutable, it can be treated as a **pure function** in a practical sense.

### 9.1. Benefits of This View

1. **Easy to reason about:** knowing S and e lets you check the exact expected S'.
2. **Easy to test:** no need to set up global state or "reset" memory between test cases.
3. **Easy to inspect history:** retains both before and after states without arbitrarily copying mutable data.
4. **Easy logical undo:** can fall back to old S if no external side effects have occurred.
5. **Easy to state invariants:** every version of state must satisfy the same business conditions.

Point to emphasize: **returning a new state does not automatically write that state to the database**. Persisting, synchronizing, and publishing results are separate steps.

### 9.2. Invariants and Pre/Postconditions

Let `R` be the set of required lessons, `C` be the set of completed lessons, and `U` be the set of all valid lesson codes in the course:

```text
Preconditions:
  - C is a set of valid lesson codes.
  - C ⊆ U.
  - e.lesson_id ∈ U.

Invariant:
  - C ⊆ U.

Postconditions when completing lesson x:
  - C' = C ∪ {x}.
  - C' ⊆ U.
  - C ⊆ C' (no completed lessons are lost).
```

Set relations make update rules precise and easier to verify than a vague sentence like "update progress properly".

## 10. End-to-End Scenario: Updating Learner Progress

We design a state model with attributes:

- `learner_id`: learner identifier.
- `course_id`: course identifier.
- `completed`: set of completed lesson codes.
- `version`: state version number, incremented after each **actual change**.

This is an **illustrative learning model**: it tracks only the set of completed lessons; it excludes scores, submission timestamps, access permissions, or other certification rules.

### 10.1. Data Type Definition

```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class CourseProgress:
    learner_id: str
    course_id: str
    completed: frozenset[str]
    version: int = 0


def complete_lesson(
    progress: CourseProgress,
    catalog: frozenset[str],
    lesson_id: str,
) -> CourseProgress:
    """Return a new progress version without mutating progress."""
    if not isinstance(progress, CourseProgress):
        raise TypeError("progress must be CourseProgress")
    if not isinstance(catalog, frozenset):
        raise TypeError("catalog must be frozenset")
    if (
        not isinstance(lesson_id, str)
        or not lesson_id
        or lesson_id not in catalog
    ):
        raise ValueError("lesson_id does not belong to course")
    if not progress.completed <= catalog:
        raise ValueError("completed contains invalid lesson code")
    if isinstance(progress.version, bool) or progress.version < 0:
        raise ValueError("version must be non-negative")

    if lesson_id in progress.completed:
        return progress  # Repeated request, state unchanged.

    new_completed = progress.completed | {lesson_id}
    return replace(
        progress,
        completed=new_completed,
        version=progress.version + 1,
    )


catalog = frozenset({"cs-01", "cs-02", "logic-01"})
before = CourseProgress(
    learner_id="sv-01",
    course_id="cs-fundamentals",
    completed=frozenset({"cs-01"}),
)

after = complete_lesson(before, catalog, "logic-01")

assert before.completed == frozenset({"cs-01"})
assert before.version == 0
assert after.completed == frozenset({"cs-01", "logic-01"})
assert after.version == 1
assert after is not before
assert complete_lesson(after, catalog, "logic-01") is after
```

`CourseProgress` uses `frozen=True`, and `completed` is a `frozenset` containing immutable strings. Under normal operations, the completed-lessons set on `before` itself cannot be mutated. `replace` creates a new object version.

**Careful with inputs:** the example checks several common conditions yet is not a comprehensive validator for all data types and identifiers. In real production systems, validate all fields, catalog-course relationships, version limits, and data consistency before saving.

### 10.2. State Transition Table

| Prior State | Event | Next State | Version |
| --- | --- | --- | --- |
| `{cs-01}` | Complete `logic-01` | `{cs-01, logic-01}` | 0 → 1 |
| `{cs-01, logic-01}` | Complete `logic-01` again | Unchanged | 1 → 1 |
| `{cs-01, logic-01}` | Complete `cs-02` | `{cs-01, logic-01, cs-02}` | 1 → 2 |
| Any | Complete code outside catalog | Raises error, no valid version created | Unchanged |

Here, completing the same lesson is designed to be **state-idempotent**: repeating the same event does not expand the completed set or bump the version again.

### 10.3. Old States Can Be Retained

```python
first = CourseProgress(
    "sv-01", "cs-fundamentals", frozenset({"cs-01"})
)
second = complete_lesson(first, catalog, "logic-01")
third = complete_lesson(second, catalog, "cs-02")

assert first.completed == frozenset({"cs-01"})
assert second.completed == frozenset({"cs-01", "logic-01"})
assert third.completed == catalog
assert (first.version, second.version, third.version) == (0, 1, 2)
```

Within a single-process program, `first`, `second`, and `third` can be held simultaneously for comparison. They are **different state values**, not three mutations of the same list.

### 10.4. A System Still Needs Time Boundaries

If the catalog changes between two completions, a lesson code might no longer belong to the course. A pure function operates accurately only against **the passed-in catalog**; it does not know whether that catalog was the version in effect at the event's timestamp.

When policies change, attach a **curriculum version** or effective timestamp to the data. The invariant `completed ⊆ catalog` may need adjustment if history of lessons removed from the catalog must be preserved.

## 11. Comparing In-Place Updates and Version-Creating Updates

The same requirement "mark a lesson completed" can be implemented in two styles.

### 11.1. Mutable Style

```python
class MutableProgress:
    def __init__(self, completed: set[str]) -> None:
        self.completed = set(completed)

    def complete(self, lesson: str) -> None:
        self.completed.add(lesson)


progress = MutableProgress({"cs-01"})
observer = progress
progress.complete("logic-01")
assert observer.completed == {"cs-01", "logic-01"}
```

`self.completed = set(completed)` makes a copy of the input set to reduce coupling to the caller-owned object. Still, `progress` remains a mutable object; every name pointing to it observes updates from `complete`.

### 11.2. Immutable Style

```python
old = frozenset({"cs-01"})
new = old | {"logic-01"}

assert old == frozenset({"cs-01"})
assert new == frozenset({"cs-01", "logic-01"})
```

An update becomes an operation creating a **new value**. Readers holding `old` will not see accidental changes from `new`.

### 11.3. Neither Choice Is Best in All Situations

| Requirement | Well-Managed Mutability | Immutability / Versioning |
| --- | --- | --- |
| Updating large batches of elements in a private structure | Usually fewer allocations | May incur version-creation overhead |
| Keeping snapshots for before/after comparison | Requires copying at the right depth | More natural if deeply immutable |
| Passing data across many functions | Needs clear contract on mutation rights | Reduces risk of mutation by receivers |
| Concurrency | Needs locks, isolation, or suitable mechanisms | Reduces contention for **reads**, yet still must synchronize publishing new versions |
| Debugging and testing | Must track where and when mutations happen | Input and output states are clearer |
| Memory / performance | Advantageous in some models | Can leverage **structural sharing** if persistent structures are used |

Do not jump to **immutable is always faster** or **mutable is always dangerous**. Safety depends on **ownership and sharing**, while performance depends on data size, structure type, update frequency, and copying cost.

## 12. Invariants and Algorithms: How to Reason About Correctness

Mathematically, a state transition can be described as:

```text
new_state = transition(old_state, event)
```

To prove correctness, distinguish:

- **Precondition** `P(S,e)`: when is the transition allowed to run?
- **Postcondition** `Q(S,S',e)`: what must the new result satisfy?
- **Invariant** `I(S)`: what must hold true in every valid state?

Example for learning progress:

```text
I(S): S.completed ⊆ catalog

P(S,e): e.lesson_id ∈ catalog

Q(S,S',e):
  S'.completed = S.completed ∪ {e.lesson_id}
  S'.version = S.version + 1 if e.lesson_id was not in S.completed
  S'.version = S.version if the event did not change state
  S is not mutated
```

### 12.1. Proving Invariant Preservation

Assume `S.completed ⊆ catalog` and `e.lesson_id ∈ catalog`. Then:

```text
S'.completed = S.completed ∪ {e.lesson_id}
```

Every element of `S'.completed` either already belonged to `S.completed` (hence belongs to `catalog`), or is `e.lesson_id` itself (which also belongs to `catalog`). Thus `S'.completed ⊆ catalog`.

This argument shows **a single state transition** preserves the condition. By induction over a sequence of events, if the initial state is valid and every event satisfies the preconditions, every resulting state is also valid.

### 12.2. Program Invariants Differ from Immutable Data

Distinguish two senses of "invariant/immutable":

1. **Immutable data:** an object cannot be modified in place through its interface.
2. **Program invariant:** a **property that always holds** across states, even though the state itself can be updated.

For example, the `completed` set is an immutable `frozenset`, while the statement `completed ⊆ catalog` is a **logical invariant**. They are related yet not synonymous.

## 13. Persistent Structures and Structural Sharing

A **persistent data structure** keeps older versions accessible after a new version is created. "Persistent" here does not mean "written to disk": it refers to **multiple versions of a data structure**.

### 13.1. Full Copying

For a list/set of `n` elements, creating a copy and adding one element typically takes `Θ(n)` time and memory to allocate the new container (assuming element size is handled as references).

```python
before = frozenset(range(1000))
after = before | {1000}
assert len(before) == 1000
assert len(after) == 1001
```

`frozenset` guarantees not mutating the old set; it does not promise that creating a new set is always `O(1)`.

### 13.2. Structural Sharing

Some specialized persistent structures, such as **tries** or **immutable balanced trees**, can create a new version by copying **only the nodes along the affected path**, while unchanged branches are **shared**.

```text
Old version:  root_old -> branch A, branch B
New version:  root_new -> branch A, branch B'

Branch A is shared provided its nodes cannot be mutated in place.
```

With a suitable structure, an update can cost `O(log n)` instead of copying everything, though this **is not guaranteed for every immutable structure**. Check the algorithm, representation, and actual cost.

### 13.3. Copy-on-Write

**Copy-on-write (COW)** defers copying until shared data needs to be modified. This mechanism can be used at various layers, from data structures to operating systems and filesystems.

In the logical model, COW provides a shareable view for reading, then protects the old version when a write happens. Specific implementations vary; do not assume every Python assignment or `copy()` performs automatic COW.

## 14. A Read-Only View Is Not Necessarily a Snapshot

A subtle case: Python has `types.MappingProxyType` to provide a **read-only interface** over a mutable mapping.

```python
from types import MappingProxyType

scores = {"cs-01": 80}
read_only_view = MappingProxyType(scores)

assert read_only_view["cs-01"] == 80

scores["cs-01"] = 95
assert read_only_view["cs-01"] == 95
```

A holder of `read_only_view` cannot use the proxy interface to assign `read_only_view["cs-01"] = 100`, yet **the underlying `scores` source can still change**. A proxy is a **live read-only view**, **not an immutable snapshot**.

### 14.1. Three Concepts Not to Equate

| Concept | What Is Guaranteed | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| **Read-only interface** | Users of that interface cannot mutate through that API | The underlying data source does not change |
| **Independent copy** | Copied parts are not mutated via the original object | Immutability of the copy, or isolation of all child data |
| **Deeply immutable value** | No valid path exists to mutate that state's contents via reachable references | Durable storage, authorization, or cryptographic security |

When required to "give readers a snapshot", ensure the snapshot **does not change over time** within the contract's scope, rather than merely forbidding one assignment syntax.

## 15. Equality, Hashing, and Keys in Sets/Dictionaries

In Python, `set` elements and `dict` keys must be **hashable**. Under the hash contract, equal objects must have compatible hash values, and an object's hash used as a key must stay stable while stored.

```python
valid_keys = {("sv-01", "cs-01"), ("sv-02", "cs-01")}
assert ("sv-01", "cs-01") in valid_keys

frozen_key = frozenset({"cs-01", "logic-01"})
lookup = {frozen_key: "completed"}
assert lookup[frozen_key] == "completed"
```

A `list` is **unhashable** by default because its contents can change:

```python
try:
    invalid = {[1, 2]}
except TypeError:
    invalid = None

assert invalid is None
```

Converting to a `tuple` is not sufficient if **an element inside the tuple is unhashable**:

```python
good = (1, 2)
assert isinstance(hash(good), int)

not_hashable = ([1, 2], 3)
try:
    hash(not_hashable)
except TypeError:
    pass  # Tuple containing a list is not hashable.
```

**Do not use data whose contents affect `__hash__` and still mutate those contents while the object serves as a key.** For custom classes, inconsistent `__eq__` and `__hash__` definitions can cause erratic lookups; follow the language's contract.

## 16. Shared State and Concurrency

Immutability reduces bugs from **reading an object mid-mutation**, yet **does not automatically solve** multiple actors concurrently computing new versions and racing to publish results.

### 16.1. Lost Update Phenomenon

Suppose two requests read the same state:

```text
Initial: C = {cs-01}, version = 0

Request A reads version 0, computes C_A = {cs-01, logic-01}.
Request B reads version 0, computes C_B = {cs-01, db-01}.

A writes C_A to the shared record.
B writes C_B to the shared record.

Final result: {cs-01, db-01}
=> A's logic-01 change is lost.
```

Even though `C_A` and `C_B` are two completely immutable `frozenset`s, the operation of **choosing which version is committed as the official state** still needs synchronization.

### 16.2. Version Checking on Write

One approach is **optimistic concurrency control**: a record carries a `version` number; allow writing only if the current version still matches the version the updater read.

Illustrative SQL example, where `:new_completed` is a payload encoded appropriately for the DBMS:

```sql
UPDATE course_progress
SET completed_payload = :new_completed,
    version = :new_version
WHERE learner_id = :learner_id
  AND course_id = :course_id
  AND version = :expected_version;
```

After the statement, the application must check **how many rows were actually updated**. If it is 0 because another update intervened, it must **reread the new state, reapply the request, and retry writing per policy**. Without this check, incrementing a version field in a Python object does not prevent lost updates.

In real systems, also pay attention to **transactions**, isolation levels, atomicity, unique constraints, idempotency, and network error handling.

### 16.3. A Multi-Step Operation Is Not Automatically Atomic

```text
Read counter
Compute counter + 1
Write counter
```

Two threads can both read the old value and both write the exact same result. Switching from a list to a tuple or from a dict to a frozen dataclass **does not** make this sequence of operations atomic.

Depending on the environment, you may need a `Lock`, a sequential event queue, database transactions, atomic update operations, or an actor model. Never rely on assumptions that a runtime's memory manager or GIL will automatically protect a multi-step read-modify-write sequence.

## 17. Events, Logs, and Derived State

Instead of storing only the final state, an application can store a **sequence of events** (*event log*):

```text
Event 1: Completed cs-01
Event 2: Completed logic-01
Event 3: Completed db-01
```

The current state can be computed by **folding/reducing** events through a state transition function:

```text
S0 = initial state
S1 = apply(S0, event1)
S2 = apply(S1, event2)
S3 = apply(S2, event3)
```

### 17.1. Minimal Implementation

```python
def replay(
    initial: frozenset[str],
    events: tuple[str, ...],
) -> frozenset[str]:
    state = initial
    for lesson_id in events:
        state = state | {lesson_id}
    return state


events = ("cs-01", "logic-01", "cs-01", "db-01")
state = replay(frozenset(), events)

assert state == frozenset({"cs-01", "logic-01", "db-01"})
```

In this model, the same lesson appearing multiple times still yields only one element in the completed set. However, if the application needs to count **how many times a lesson was attempted**, folding with a set as above **loses information**, requiring a different transition function and state structure.

### 17.2. Event Sourcing Is Not Simply Saving a Tuple

A real event-storing system must also handle:

- Event **ordering** and identity.
- Checking duplicate events or network redeliveries.
- Format versions and rules for interpreting historical events.
- Access control and sensitive data inside logs.
- **Atomicity** between saving events and publishing state.
- Creating **snapshots** to avoid replaying the entire history on every query.

The tuple example above only illustrates the state-transition idea. It does not automatically provide the guarantees of a production event-sourcing system.

## 18. Performance, Memory, and Architectural Choices

### 18.1. Operation Costs

| Operation or Design | Typical Cost | Conditions |
| --- | --- | --- |
| `list.append(x)` | Amortized `O(1)` | May occasionally require resizing capacity |
| `set.add(x)` | Average `O(1)` | Appropriate hash table and hashing |
| `x in set` | Average `O(1)` | Not a guarantee for all edge cases |
| `list.copy()` | `O(n)` | Copies outer-level element references |
| `set.copy()` | `O(n)` | Creates a new set container |
| `copy.deepcopy(obj)` | Depends on object graph | Can be very large or unsupported |
| `frozenset_union` creating new set | Usually at least proportional to result size | Not a guaranteed `O(1)` update |
| Balanced-tree persistent structures | Usually `O(log n)` for updates | Depends on structure and assumptions |

If updating 10,000 elements one by one by **copying the entire set** each time, total copying work can become quadratic in the number of updates when size grows steadily.

Within an internal scope with **exclusive ownership**, updates can be accumulated using a mutable `set` and then **frozen once** upon publishing:

```python
def collect_completed(events: list[str]) -> frozenset[str]:
    working: set[str] = set()
    for lesson in events:
        working.add(lesson)
    return frozenset(working)


assert collect_completed(["a", "b", "a"]) == frozenset({"a", "b"})
```

This is a useful pattern: **locally mutable while building, immutable at the publishing boundary**.

### 18.2. Do Not Measure Memory Simply by Variable Count

Two names pointing to one list do not mean the list data is stored twice; conversely, making 1,000 copies can substantially increase memory usage. With immutable structures using branch sharing, many versions can **share** most of their internal data.

When measuring memory, distinguish:

- Newly allocated objects.
- Objects kept alive by references.
- Data shared across versions.
- Persistent storage and caches at the DB/OS layer.

Profiling can supplement analysis, though results depend on the interpreter and runtime environment.

## 19. Testing Mutable and Immutable Data

A good test suite checks not only **the returned result**, but also **whether inputs were mutated**, **whether old states remained intact**, and **whether invariants hold**.

### 19.1. Core Tests

| Scenario | What to Verify |
| --- | --- |
| Assign alias then mutate container | Alias observes the change if same object |
| Create two containers with identical content | `==` can be true, `is` false |
| Shallow copy nested data | Outer container separated, child data may be shared |
| Deep copy supported cases | Mutable child data is separated |
| Immutable state update | Old version unchanged, new version correct |
| Repeat completion request for same lesson | No duplicate growth if spec requires idempotency |
| Lesson code outside catalog | Rejected per contract |
| Two concurrent requests from one version | Neither update is lost when publishing state |

### 19.2. Property-Style Testing

For the `complete_lesson` function in section 10:

```python
# Assume CourseProgress, complete_lesson, and catalog are defined
# as in the example in section 10.

base = CourseProgress(
    learner_id="sv-01",
    course_id="cs-fundamentals",
    completed=frozenset({"cs-01"}),
)

new_state = complete_lesson(base, catalog, "logic-01")

# Preserve identity fields and do not erase prior progress.
assert new_state.learner_id == base.learner_id
assert new_state.course_id == base.course_id
assert base.completed <= new_state.completed
assert new_state.completed <= catalog
assert "logic-01" in new_state.completed

# Input state was not mutated.
assert base.completed == frozenset({"cs-01"})
assert base.version == 0

# Completing an already-completed lesson leaves content and version unchanged.
repeat = complete_lesson(new_state, catalog, "logic-01")
assert repeat is new_state
```

**Note:** this is an **in-process** functional test. It does not prove that writing results to the database is **atomic** or **free from lost updates**. Those requirements need integration tests and checks of synchronization/transaction mechanisms.

### 19.3. Counterexample Test Case

A buggy "snapshot" function:

```python
def bad_snapshot(values: list[int]) -> list[int]:
    return values


numbers = [1, 2]
saved = bad_snapshot(numbers)
numbers.append(3)
assert saved == [1, 2, 3]  # Exposes bug: the "snapshot" changed.
```

A valid snapshot for a **flat list of integers** can be `tuple(values)` or `values.copy()`. If the list contains mutable objects, those objects must also be accounted for.

## 20. Common Misconceptions and How to Avoid Them

| Misconception | Why Is It Incorrect? | How to Handle |
| --- | --- | --- |
| Assigning `backup = original` makes a copy | Both names may reference the same object | Use an appropriate copy or immutable state |
| `a == b` means `a is b` | Content equality differs from identical identity | Use `==` for content, `is` for identity/singletons |
| `tuple` is always deeply immutable | Tuple elements can be lists | Inspect all child data |
| `dataclass(frozen=True)` freezes inner lists | It primarily forbids attribute reassignment | Use tuples/frozensets/immutable child records |
| `copy()` creates a deep snapshot | Shallow copies still share child objects | Analyze nesting depth and mutation rights |
| `deepcopy` solves everything | Can be costly or unsuitable for external resources | Design clear data types and ownership |
| Read-only view is a snapshot | A proxy can reflect source mutations | Use genuinely immutable state versions |
| `frozenset` preserves order and counts | Sets store only distinct elements | Use event sequences or mappings if needed |
| Immutability automatically solves race conditions | Two actors can still overwrite each other's versions | Use synchronization/versioning/transactions |
| Creating a new version writes to DB | In-memory state is not durably published | Separate transition function and write step |
| All immutable updates are `O(1)` | Copying whole containers can take `O(n)` | Choose persistent structures or batching |
| Immutability guarantees security | Immutable objects do not replace authorization/crypto | Design access control and security separately |

## 21. Practice Exercises with Answers

### Exercise 1 — Mutate in Place or Rebind?

**Problem:**

```python
a = [1, 2]
b = a
a += [3]
c = a
a = a + [4]
```

What are the values of `a`, `b`, `c`, and are `a is b` and `b is c` true or false?

**Answer:** `a += [3]` for a `list` is an in-place update, so at that point `a` and `b` both reference `[1,2,3]`. `c=a` also points to the same list. `a = a + [4]` creates a new list and rebinds `a`. Finally `a=[1,2,3,4]`, `b=[1,2,3]`, `c=[1,2,3]`; `a is b` is false, `b is c` is true.

### Exercise 2 — Shallow Copy

**Problem:**

```python
old = {"scores": [7, 8]}
new = old.copy()
new["scores"].append(9)
```

What does `old["scores"]` equal and why?

**Answer:** It equals `[7,8,9]` because `dict.copy()` creates a new dict yet both dicts still reference **the same child list**. To get an independent snapshot, make an appropriate copy of the list or represent scores as a tuple.

### Exercise 3 — Is a Tuple Really "Frozen"?

**Problem:** `x=([1,2], "A")`. Can `x[0]` be replaced with another list? Can 3 be appended to `x[0]`?

**Answer:** You cannot assign `x[0]=...` because tuples forbid changing slot bindings. However, `x[0].append(3)` works because the first element is a mutable list.

### Exercise 4 — Writing a Pure Function

**Problem:** Write a function taking a `completed` set and `lesson_id`, returning a new state that includes that lesson while leaving the old set unchanged.

**Reference answer:**

```python
def add_complete(
    completed: frozenset[str], lesson_id: str
) -> frozenset[str]:
    return completed | {lesson_id}


before = frozenset({"cs-01"})
after = add_complete(before, "db-01")
assert before == frozenset({"cs-01"})
assert after == frozenset({"cs-01", "db-01"})
```

The function assumes the lesson code was validated in another layer; if arbitrary codes are disallowed, add catalog validation.

### Exercise 5 — Proving an Invariant

**Problem:** Given `C ⊆ U` and `x ∈ U`. Prove `C ∪ {x} ⊆ U`.

**Answer:** Any element of `C ∪ {x}` either belongs to `C` or equals `x`. If it belongs to `C`, it belongs to `U` because `C ⊆ U`; if it equals `x`, it belongs to `U` by assumption. Therefore every element of the new set belongs to `U`.

### Exercise 6 — Concurrent Lost Update

**Problem:** Two requests both read `version=4`; one adds A, the other adds B. If both overwrite the entire set, what can happen?

**Answer:** The later write can **erase from the official state** the result of the earlier write, even though both computed accurately on the state they read. A **compare-and-swap** mechanism, atomic update, or suitable transaction is needed; upon version conflict, reread and reapply the operation.

### Exercise 7 — Choosing a Data Structure

**Problem:** An application needs to know how many times a learner attempted each lesson and the score history of each attempt. Is a `frozenset` of lesson codes enough?

**Answer:** No. It only tells whether a lesson belongs to the set, losing order and occurrence counts. Attempt history or a mapping to lists/event sequences must be stored, with appropriate state rules and immutability level.

### Exercise 8 — Update Performance

**Problem:** Why can making a full copy of a set on every added lesson become expensive across 100,000 updates? Is there a way to use mutability while producing an immutable result?

**Answer:** As the set grows, each copy can iterate over thousands to hundreds of thousands of elements, causing total work to approach quadratic cost. One can use a local mutable `set` to accumulate updates, then construct a `frozenset` when publishing the state. If multiple versions must be kept, consider branch-sharing persistent structures.

### Exercise 9 — Read-Only View

**Problem:** A `MappingProxyType` is created from a dict `settings`. The proxy recipient cannot mutate it directly; does that mean the values observed through the proxy will never change?

**Answer:** No. A proxy is a **live view** into the original dict; if the dict owner mutates a value, the proxy also sees the new value. For a snapshot, create an appropriate data version and control the underlying source.

### Exercise 10 — Data Versioning

**Problem:** State `S0` has `version=7`. Two requests A and B both compute new states from `S0`. A SQL statement writes only if the current version equals 7. If A writes successfully bumping it to 8, what should happen when B attempts to write?

**Answer:** B must receive a **conflict** result (zero records updated with `version=7`), and must not be treated as a successful write. B can read version 8 and recompute from the new state, or apply an appropriate conflict-resolution policy.

## 22. State Model Selection Process

When designing a data structure for a feature, check:

1. **Data meaning:** is this a set, ordered list, record, mapping, or event history?
2. **Who owns it:** a function, an object, a process, or multiple services?
3. **Who may update it:** are references shared?
4. **Is a snapshot needed:** shallow copy, deep copy, immutable value, or persistent structure?
5. **Is data nested:** is the outer container type enough to protect the inside?
6. **State transitions:** how are inputs, events, outputs, and errors defined?
7. **Logical invariants:** what property must always hold after each transition?
8. **Concurrency:** can multi-actor updates lose data? Who publishes the official version?
9. **Cost:** update frequency, element count, number of versions to keep, memory, and time?
10. **Testing:** do tests cover old snapshots, aliasing, duplicate events, and version conflicts?

### Quick Reference Table

| Concept | Key Takeaway |
| --- | --- |
| Mutation | Modifying the contents of an existing object. |
| Rebinding | Binding a name to a different object. |
| Aliasing | Multiple references pointing to the same object. |
| Shallow copy | Copies outer container, usually shares child elements. |
| Deep copy | Recursively copies when types support it, with cost and limits. |
| Immutable object | Cannot be mutated in place via its type interface. |
| Deep immutability | No reachable part of the structure can be mutated via valid reference paths. |
| Pure transition | Computes a new state from state and event without changing external data. |
| Persistent structure | Keeps older versions accessible when creating new versions. |
| Structural sharing | New versions reuse unchanged immutable branches. |
| Program invariant | Proposition that must hold in every valid state. |
| Lost update | A change overwritten by a change computed from an older version. |
| Optimistic concurrency | Writes only when the read version matches the current version. |

## 23. Conclusion

**Mutable data** allows modifying an object in place; **immutable data** requires creating a new value or version whenever contents need to change. Both have roles in program design. What matters is distinguishing **names**, **objects**, **references**, **values**, and **state**, because the same update operation can affect the rest of the system very differently.

Examples with `list`, `dict`, `tuple`, `frozenset`, and `dataclass(frozen=True)` show that immutability is not merely "no assignment statement"; one must examine **child data and shared references**. Designing a transition function `S' = f(S,e)` clarifies invariants, eases testing, and protects older versions, yet **does not automatically solve durable persistence or concurrent updates**. Those require transactions, version management, and proper consistency mechanisms.

A practical guiding principle is **to use controlled mutability within private ownership, publish data through clear interfaces and contracts, and prefer immutable versions when sharing or storing snapshots**. By evaluating correctness, data structures, performance, and multi-actor state together, learners build a solid foundation for writing software that is easier to reason about and less error-prone.
