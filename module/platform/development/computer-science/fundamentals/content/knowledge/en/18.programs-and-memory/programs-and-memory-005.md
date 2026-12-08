# Reference Sharing, Aliasing, and Mutating Data Through Multiple Names

> **Chapter:** Programs and Memory  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts with how programs operate on operating systems, networks, databases, and real-world problems.

Consider a seemingly simple situation in Python:

~~~python
scores = [8, 9]
other_name = scores
other_name.append(10)

print(scores)  # [8, 9, 10]
~~~

Why does calling `append` through `other_name` change the list seen through `scores`? There was no new `scores = ...` assignment. The answer is that **two names are referencing the same list object**. They are **aliases** of the same object, not two independent lists.

This phenomenon appears across many languages and systems: a function receives a list and modifies it, two fields of an object hold the same structure, two UI components share a state model, multiple threads share a memory region, or a cache returns a mutable object that callers can alter. Understanding **references, object identity, mutability, and data lifetime** is essential for writing correct programs and avoiding hard-to-trace bugs.

This lesson focuses on how **multiple names lead to one state**, why assigning a name differs from copying, how aliasing propagates through functions and nested structures, differences across languages, and strategies for controlling shared data.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **variable/name**, **value**, **object**, **reference**, **memory address**, and **alias** in programming models.
2. Explain why **two names can point to the same object**, while two different objects can still hold equal data.
3. Distinguish **rebinding**, **in-place mutation**, and **creating a new object**.
4. Predict outcomes of assignments, list operations, function parameters, and return values when references are shared.
5. Properly analyze differences between **shallow copy**, **deep copy**, immutable objects, and structures containing mutable elements.
6. Draw **object graphs** for nested structures and identify hidden aliases, reference cycles, and shared state.
7. Read similar scenarios in **Python, JavaScript, Java, C++, and Rust** without imposing one language's semantics onto another.
8. Understand the links between aliasing and **object lifetime, garbage collection, ownership, data races, synchronization**, and program invariants.
9. Choose design strategies such as **defensive copying, immutable data, explicit ownership, and APIs that do not expose mutable state** to reduce bugs.
10. Connect aliasing to data structures, heap/stack memory, caches, networks, databases, and real system problems.

## 2. Mental model: names, objects, and reference edges

### 2.1. A variable is not necessarily a "box containing the whole object"

In the beginner-friendly Python model, a name like `scores` is **bound** to an object. When writing:

~~~python
scores = [8, 9]
~~~

we can picture:

~~~text
Name in current scope                   Object
┌─────────────┐                       ┌────────────┐
│ scores      │ ────────────────────> │ [8, 9]     │
└─────────────┘                       └────────────┘
~~~

This is a **conceptual model**, not a byte-by-byte description of CPython. Python does not require programmers to understand the physical location of every object to explain semantics at the language level.

In some other languages or data types, a variable can hold **a value directly** inside a storage slot, such as a C integer. Therefore, do not claim "every variable in every language is a pointer" or "every variable always contains the whole object." You must examine **each language/type's value and assignment model**.

### 2.2. Two names, one object

~~~python
scores = [8, 9]
other_name = scores
~~~

Diagram after assignment:

~~~text
┌─────────────┐
│ scores      │ ──────┐
└─────────────┘       │
                      v
                   ┌──────────────┐
                   │ List [8, 9]  │
                      ^
┌─────────────┐       │
│ other_name  │ ──────┘
└─────────────┘
~~~

No new list copy is created by `other_name = scores` in the Python model. Both names reference the already existing list object. The phenomenon of **multiple access paths leading to the same object/state** is called **aliasing**.

Verification:

~~~python
a = [8, 9]
b = a

assert a is b          # Object identity.
assert a == b          # Value equality.
b.append(10)
assert a == [8, 9, 10]
~~~

When `b.append(10)` runs, Python mutates **the object `b` references**. Because `a` also references that exact object, reading through `a` sees the new state.

### 2.3. Equal values do not mean the same object

~~~python
first = [2, 4, 6]
second = [2, 4, 6]

assert first == second      # Same list contents.
assert first is not second  # Two distinct lists.

second.append(8)
assert first == [2, 4, 6]
assert second == [2, 4, 6, 8]
~~~

The two lists have equal elements under `==`, yet modifying one list **does not affect** the other because they are two separate objects.

**Identity** and **value equality** answer two distinct questions:

- **Identity:** "Is this literally *the same object*?"
- **Equality:** "Under the data type's comparison rules, are the two values equal?"

The `==` rule can be defined by the data type itself. It is not required to be byte-for-byte or recursive comparison in a single uniform way for every object.

### 2.4. Aliasing is a relationship between access paths

Aliasing does not occur only between two **simple variables**. The following access paths can also lead to one object:

~~~python
shared = {"visits": 0}
left = {"counter": shared}
right = {"counter": shared}

assert left["counter"] is right["counter"]

left["counter"]["visits"] += 1
assert right["counter"]["visits"] == 1
~~~

Graph:

~~~mermaid
flowchart LR
    L["left"] --> LD["dict: counter"]
    R["right"] --> RD["dict: counter"]
    LD --> S["shared dict: visits = 1"]
    RD --> S
~~~

`left` and `right` are **two different dictionaries**, yet **the value at key `counter`** in both dictionaries points to dictionary `shared`. Hence you cannot check only `left is not right` and conclude all nested data inside them is independent.

### 2.5. Object graph: nodes and edges

A useful representation:

- **Node:** an accessible object or state region.
- **Edge:** a reference from a variable, field, array slot, or other structure to a node.
- **Aliasing:** two distinct paths ending at **the same node**.
- **Mutation:** changing the state of a node.
- **Rebinding:** changing the edge leaving a name/slot so it leads to a different node.

The graph model does not require every object to live on the heap or every edge to be a raw machine pointer. It is a tool for **reasoning about observable behavior**, independent of many runtime details.

## 3. Rebinding and mutation: two distinct actions

### 3.1. Rebinding a name does not modify the old object

~~~python
original = [1, 2]
alias = original

alias = [7, 8]  # alias now references a different list.

assert original == [1, 2]
assert alias == [7, 8]
assert original is not alias
~~~

The statement `alias = [7, 8]` creates a new list and rebinds **the name `alias`** to that list. It **does not change the contents** of the old list, so `original` continues to see `[1,2]`.

Before:

~~~text
original ─┐
          ├────> List A: [1,2]
alias ────┘
~~~

After:

~~~text
original ──────> List A: [1,2]
alias ─────────> List B: [7,8]
~~~

### 3.2. Mutation changes the object through one access path

~~~python
original = [1, 2]
alias = original

alias[0] = 99

assert original == [99, 2]
assert original is alias
~~~

`alias[0] = 99` changes **an element inside the list object**, keeping the alias relationship intact. Every reference path to that list can then observe the change.

Operations that commonly mutate a Python list in place include `append`, `extend`, `insert`, `pop`, `remove`, `sort`, `reverse`, index assignment, and slice assignment. Some operations may return a secondary result, yet the key sign is that **the original object is modified**.

### 3.3. `+` differs from `+=` for mutable objects

~~~python
left = [1]
alias = left

left = left + [2]
assert left == [1, 2]
assert alias == [1]
assert left is not alias
~~~

For lists, `left + [2]` creates a new list; rebinding `left` **does not mutate the old list**.

However:

~~~python
left = [1]
alias = left

left += [2]
assert left == [1, 2]
assert alias == [1, 2]
assert left is alias
~~~

For **Python lists**, `+=` is implemented as in-place extension and preserves list identity. Do not generalize that `+=` **always mutates** every object: for `tuple`, `str`, or custom types, semantics may be creating a new value and rebinding the name.

### 3.4. Distinguishing `append` from variable assignment

~~~python
def append_to_local_name(values: list[int]) -> list[int]:
    values.append(10)
    return values


def assign_new_local_list(values: list[int]) -> list[int]:
    values = [10]
    return values


a = [1, 2]
append_to_local_name(a)
assert a == [1, 2, 10]

b = [1, 2]
new_b = assign_new_local_list(b)
assert b == [1, 2]
assert new_b == [10]
~~~

In the first function, `values` references the caller's list; `append` modifies it. In the second function, `values = [10]` only **rebinds the local name** inside the function without modifying the caller's name `b`.

### 3.5. One object can have multiple state representations

A mutable object does not necessarily consist of a single array of slots. For instance, an object can hold caches, hash tables, and indices. Mutation may alter those internal details; callers must rely only on **the public contract**. The core of aliasing is that **two access paths can see the same shared state**, not that both directly manipulate a specific RAM address.

## 4. Mutable and immutable: can state change through a reference?

### 4.1. Mutability is an important property of a type/object

**Mutable** describes an object whose state can change via the type's operations. **Immutable** describes an object whose logical value/state does not change after creation under its contract.

Common examples in Python:

| Type | Typical characteristic | Example |
| --- | --- | --- |
| `list` | Mutable | `a.append(x)` |
| `dict` | Mutable | `d["x"] = 1` |
| `set` | Mutable | `s.add(x)` |
| `bytearray` | Mutable | `buffer[0] = 255` |
| `tuple` | Immutable in tuple structure | Cannot assign `t[0] = ...` |
| `str` | Immutable | `s += "x"` produces a new string semantically |
| `bytes` | Immutable | Cannot assign a byte in place |
| `int` | Immutable | `n += 1` binds name to a new result |

In Python, a `tuple` cannot change element count or **replace the element reference at a position**; however, if a tuple element points to a mutable list, **that list's contents can still change**.

### 4.2. "Immutable" does not mean all related objects are deeply immutable

~~~python
inner = [1, 2]
outer = (inner, "tag")

assert outer[0] is inner
inner.append(3)

assert outer == ([1, 2, 3], "tag")
~~~

`outer` is a tuple that prevents replacing **the element at index 0** with another reference; yet the list object there remains mutable. This is the difference between:

- **Shallow immutability:** the outer structure/fields cannot change.
- **Deep immutability:** all reachable state across related components is guaranteed not to change under an appropriate model.

A type marked frozen/read-only does not automatically make all inner referenced objects immutable. Designing deep immutability requires choosing immutable element types, restricting mutable aliases, and specifying access permissions clearly.

### 4.3. Reassigning an integer does not change someone else's integer

~~~python
x = 10
y = x
y += 1

assert x == 10
assert y == 11
~~~

This differs from lists because **integer objects have no in-place increment operation under Python semantics**. `y += 1` computes a resulting integer and rebinds name `y`; it does not "modify the number 10" to turn `x` into 11.

Do not use `is` to check whether two small integers are equal. Some implementations may **intern/cache** certain immutable objects, making identity outcomes on special cases unsuitable for general reasoning; to compare **values**, use `==`.

### 4.4. How does immutability help sharing?

If two components reference a **truly immutable object**, neither component can mutate that object's logical state through the reference. This makes sharing safer with respect to **unexpected mutation**.

However, an immutable object can still:

- Hold references to mutable objects if only shallowly immutable.
- Reference external data like files, clocks, or network sources that can change.
- Have internal cache/lazy-initialization structures managed by the runtime under contract.

Thus "immutable" does not automatically guarantee **every related call is pure**, **thread-safe**, or side-effect-free. You must examine the entire access model.

### 4.5. When should immutability be preferred?

A configuration read by many functions, a published state snapshot, or a monetary value with clear rules is often well represented as an immutable object. When a change is needed, create a **new value**:

~~~python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Config:
    retries: int
    timeout_seconds: int


base = Config(retries=2, timeout_seconds=10)
updated = replace(base, retries=3)

assert base.retries == 2
assert updated.retries == 3
assert updated.timeout_seconds == 10
~~~

Because the fields here are immutable integers, `replace` creates a new `Config` object with no risk of modifying an inner list. If `Config` had a `list` field, `replace` would **not automatically deep-copy that list**. The cost of creating a new value can include extra allocation and copying/structural sharing depending on structure.

## 5. Reference assignment, shallow copy, and deep copy

### 5.1. Three operations for three distinct object relationships

Consider a list of lists:

~~~python
source = [[1, 2], [3, 4]]

alias = source
shallow = source.copy()

import copy
deep = copy.deepcopy(source)
~~~

Conceptual diagram:

~~~text
source ──────────┐
alias ───────────┴──> List A ──> List X [1,2]
                         └─────> List Y [3,4]

shallow ────────────> List B ──> List X [1,2]
                         └─────> List Y [3,4]

deep ───────────────> List C ──> List X' [1,2]
                         └─────> List Y' [3,4]
~~~

**Alias assignment** keeps the outer object. **Shallow copy** creates a new outer container while keeping references to the elements. **Deep copy** attempts to recursively copy components per the copying rules, creating new mutable child objects where appropriate.

### 5.2. Verifying identity and equality

~~~python
import copy

source = [[1, 2], [3, 4]]
alias = source
shallow = source.copy()
deep = copy.deepcopy(source)

assert alias is source
assert shallow == source
assert shallow is not source
assert shallow[0] is source[0]  # Still shares child list.

assert deep == source
assert deep is not source
assert deep[0] is not source[0]
assert deep[1] is not source[1]
~~~

To know whether a copy operation is sufficient, identify **the required level of independence**. If only replacing elements in the outer list, shallow copy may suffice. If modifying sublists, shallow copy may not be enough to prevent cross-alias effects.

### 5.3. Mutating the outer container vs. an inner container

~~~python
source = [[1], [2]]
shallow = source.copy()

shallow.append([3])
assert source == [[1], [2]]     # Outer container is independent.

shallow[0].append(99)
assert source == [[1, 99], [2]] # Child list remains shared.
~~~

In `shallow.append([3])`, we mutate **outer list B**, leaving outer list A unaffected. In `shallow[0].append(99)`, we mutate **the shared child list X**, so the change appears across both containers.

Identifying **the target object of mutation** is a more effective way to reason than merely memorizing "copy is copy."

### 5.4. Common shallow-copy idioms in Python

For lists:

~~~python
original = [[10], [20]]

via_slice = original[:]
via_list = list(original)
via_copy = original.copy()

for cloned in (via_slice, via_list, via_copy):
    assert cloned is not original
    assert cloned[0] is original[0]
~~~

For dictionaries, `dict.copy()` and `dict(original)` also create a **new outer dictionary** without automatically deep-copying all values. For sets, shallow copying creates a new set retaining element references per type semantics. Do not assume syntax creating a new container means "deep-copy the entire object graph."

### 5.5. Deep copy is not always right or feasible

`copy.deepcopy` in Python tracks already-copied objects to **preserve reference sharing and handle many cycles**, yet that does not mean:

- Every object type can be copied.
- Sockets, file handles, locks, processes, DB connections, or OS resources can naturally be cloned safely.
- Copying objects with complex internal state always yields the desired semantics.
- Every data type must produce a brand-new object (some immutable objects may be reused).

A class can define custom copying behavior via the appropriate protocol. For data sources and resources with special ownership, **domain-specific cloning** is often more accurate than mechanical deep-copying.

### 5.6. Deep copy and internal sharing inside the copy

Suppose the original object has two reference paths to the same child list:

~~~python
import copy

shared = [1]
root = [shared, shared]
duplicated = copy.deepcopy(root)

assert root[0] is root[1]
assert duplicated[0] is duplicated[1]
assert duplicated[0] is not shared

duplicated[0].append(2)
assert duplicated[1] == [1, 2]
assert root[0] == [1]
~~~

In this example, `deepcopy` **does not split two reference paths into two distinct child lists**. It preserves **internal sharing inside the copied graph** via its memo mechanism, while detaching the new graph from the original's child list.

If business logic wants each element to become a **separate child object even when the original shared them**, you must specify and implement **domain-level cloning** instead of assuming deep copy "breaks all aliases."

### 5.7. Time and memory cost of copying

A shallow copy of an `n`-element list must copy `n` references in the model, so it typically takes \(O(n)\) time and \(O(n)\) memory **for the outer container**.

Deep copy traverses the copied portion of the graph. If the graph has \(V\) objects and \(E\) reference edges, base cost can be modeled near \(O(V+E)\) **plus the cost of copying each object's contents**, memo lookups, and custom copy logic. Bytes allocated can be many times larger than a shallow copy.

If a structure has large objects or non-copyable resources, this is no longer a "cheap universal operation." Before deep-copying a million-row query result, ask **whether deep independence is truly required**, or whether immutable data, copying only modified parts, or transferring ownership works instead.

## 6. Hidden aliasing in nested structures and list multiplication

### 6.1. A fake matrix made by multiplying one child list

A very common mistake when trying to create a 2D matrix:

~~~python
rows = [[0] * 3] * 4
rows[0][1] = 7

assert rows == [
    [0, 7, 0],
    [0, 7, 0],
    [0, 7, 0],
    [0, 7, 0],
]
~~~

Why did editing the first row affect all four rows? The expression `[[0] * 3] * 4` creates **one child list** of three zeros, then the outer list holds **four references to that same child list**. It does not create four independent child lists.

~~~text
rows
  |
  v
Outer list [ ─┐, ─┐, ─┐, ─┐ ]
              │   │   │   │
              └───┴───┴───┴──> Shared row list [0,7,0]
~~~

### 6.2. How to create independent rows

~~~python
rows = [[0] * 3 for _ in range(4)]
rows[0][1] = 7

assert rows == [
    [0, 7, 0],
    [0, 0, 0],
    [0, 0, 0],
    [0, 0, 0],
]
assert rows[0] is not rows[1]
~~~

Here the list comprehension creates **a new child list on each iteration**. That is required when each matrix row must store separate state. Still, if elements inside a row are also mutable objects and reused, you must check the next level of sharing.

### 6.3. List multiplication is not always a bug

~~~python
values = [0] * 5
values[0] = 9

assert values == [9, 0, 0, 0, 0]
~~~

Here the elements are **immutable integers**. Multiple slots may reference the same integer 0 object in an implementation, yet `values[0] = 9` merely **replaces the reference in slot 0**, without mutating object 0.

Therefore list multiplication is a reasonable way to create multiple slots for simple immutable values. Risk appears when the repeated element is a **mutable object** and code mutates the object through one of the slots.

### 6.4. Fields of two objects can point to the same list

~~~python
from dataclasses import dataclass


@dataclass
class Report:
    title: str
    tags: list[str]


shared_tags = ["draft"]
first = Report("A", shared_tags)
second = Report("B", shared_tags)

first.tags.append("reviewed")
assert second.tags == ["draft", "reviewed"]
~~~

`first` and `second` are two distinct `Report` objects, yet their **`tags` fields** reference the same list. If each report must have independent tags, the constructor/factory must copy or always create a new list per contract.

### 6.5. Mutable default pitfalls in dataclasses and functions

A safe Python dataclass design:

~~~python
from dataclasses import dataclass, field


@dataclass
class ReportSafe:
    title: str
    tags: list[str] = field(default_factory=list)


a = ReportSafe("A")
b = ReportSafe("B")
a.tags.append("draft")

assert a.tags == ["draft"]
assert b.tags == []
assert a.tags is not b.tags
~~~

`default_factory=list` creates a new list for each instance during default initialization. It **does not deep-copy** data if the caller explicitly passes an existing list to the constructor:

~~~python
existing = ["shared"]
one = ReportSafe("A", existing)
two = ReportSafe("B", existing)

assert one.tags is two.tags
~~~

If the class must **not share the input list**, copy in a factory or `__post_init__` (while documenting that the constructor snapshots the data). This is an **API semantics decision**, not a cosmetic detail.

### 6.6. Nested dictionaries and indirect aliasing

~~~python
profile = {"preferences": {"theme": "light"}}
snapshot = profile.copy()

snapshot["preferences"]["theme"] = "dark"

assert profile["preferences"]["theme"] == "dark"
assert snapshot is not profile
assert snapshot["preferences"] is profile["preferences"]
~~~

A dictionary shallow copy is independent only at the **outer dictionary** level. When debugging nested structures, look for **the first node where two access paths converge**, not just the root identity.

### 6.7. Structures with reference cycles

~~~python
cycle = []
cycle.append(cycle)

assert cycle[0] is cycle
~~~

The graph contains a **cycle**: the list contains itself. In many structures like graphs, parent/child links, or object models, cycles occur legitimately.

When writing traversal/copy/serialization functions on object graphs, avoid infinite recursion via a **visited set**, memo, or depth limit. Operations not designed for cycles may crash or fail to serialize in a target format (e.g., standard JSON cannot directly represent circular references).

## 7. Reference sharing across function calls

### 7.1. A parameter is another access path to data

In Python, a function call binds **argument objects** to **local parameter names**; common descriptions are *call by sharing* or *pass by assignment*. It does not deep-copy an object simply because it is passed to a function.

~~~python
def add_score(items: list[int], score: int) -> None:
    items.append(score)


scores = [6, 7]
add_score(scores, 8)
assert scores == [6, 7, 8]
~~~

Upon entering `add_score`, `items` references **the same list** as `scores`. `items.append` mutates the shared list. Meanwhile, reassigning `items` inside the function affects only the function's local name, without changing `scores`'s binding.

### 7.2. A clear counterexample for rebinding inside a function

~~~python
def try_replace(items: list[int]) -> None:
    items = [100, 200]  # Only changes local name.


original = [1, 2]
try_replace(original)
assert original == [1, 2]
~~~

If you want the caller to receive a new list, **return a value** and let the caller decide to assign it:

~~~python
def replaced_copy(items: list[int]) -> list[int]:
    return [100, 200]


original = [1, 2]
original = replaced_copy(original)
assert original == [100, 200]
~~~

Parameter `items` in this function is unused for producing the fixed output; it is kept to illustrate **switching from mutate to return**. In real code, give meaningful contracts and avoid unused parameters.

### 7.3. Do not call Python "call-by-reference" in the variable-swapping sense

If Python passed **caller variables by reference to the binding slot itself**, a function could swap two caller names simply by reassigning parameters. In fact:

~~~python
def swap_locals(a, b) -> None:
    a, b = b, a


x = 1
y = 2
swap_locals(x, y)
assert (x, y) == (1, 2)
~~~

`swap_locals` only rebinds local names `a`, `b`. To swap `x`, `y` in Python, assign in the caller:

~~~python
x, y = y, x
assert (x, y) == (2, 1)
~~~

Thus saying "Python passes by reference" is only helpful if qualified as **object references**; it is easily confused with **pass-by-reference** in languages whose parameter mechanisms directly modify caller variables.

### 7.4. In-place API vs. copy-return API are two contracts

~~~python
def normalize_in_place(values: list[int]) -> None:
    for i, value in enumerate(values):
        values[i] = max(value, 0)


def normalized_copy(values: list[int]) -> list[int]:
    return [max(value, 0) for value in values]


data = [-2, 5, -1]
alias = data
normalize_in_place(data)
assert alias == [0, 5, 0]

data2 = [-2, 5, -1]
result = normalized_copy(data2)
assert data2 == [-2, 5, -1]
assert result == [0, 5, 0]
assert result is not data2
~~~

The first function mutates the shared list; the second creates a new list. **Copying is not always better**: in-place algorithms save RAM, yet require clear contracts and ownership. Callers must know whether the function is allowed to mutate its input.

### 7.5. Return values can also expose aliases

~~~python
class Store:
    def __init__(self):
        self._items = ["A", "B"]

    def get_items_unsafe(self) -> list[str]:
        return self._items  # Exposes reference to internal list.


store = Store()
leaked = store.get_items_unsafe()
leaked.append("HACK")

assert store.get_items_unsafe() == ["A", "B", "HACK"]
~~~

This is **representation exposure**: the caller obtains a mutable reference to an internal structure and can modify it outside controlled operations.

If `Store` needs to control how additions/removals occur, data-returning APIs should consider **snapshots**, **appropriate read-only views**, or value types preventing callers from mutating internal state. Each approach has trade-offs and limits; returning a tuple of immutable elements can be a simple choice for this example.

### 7.6. Closures and data shared across calls

~~~python
def make_counter():
    state = {"count": 0}

    def increase():
        state["count"] += 1
        return state["count"]

    def read():
        return state["count"]

    return increase, read


inc, current = make_counter()
assert inc() == 1
assert current() == 1
assert inc() == 2
assert current() == 2
~~~

The two closure functions `increase` and `read` both access the same `state` dictionary created when `make_counter` was called. Although `state` was a local variable of a finished call, the object stays alive via **references held by the closures**.

This is a useful form of state sharing, and also demonstrates **object lifetime is not as simple as the block lifetime where the name was declared**.

### 7.7. Mutable default arguments as a persistent alias source

~~~python
def bad_append(value, bucket=[]):
    bucket.append(value)
    return bucket


first = bad_append(1)
second = bad_append(2)
assert first is second
assert second == [1, 2]
~~~

The default list is created when **the function is defined**, then reused on every call omitting `bucket`. Thus calls unexpectedly share the same object.

~~~python
def append_fresh(value, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(value)
    return bucket


assert append_fresh(1) == [1]
assert append_fresh(2) == [2]
~~~

Using `None` as the default value solves "want a fresh list when the argument is omitted." It does not prevent sharing if callers deliberately pass the same list repeatedly; that belongs to **ownership and mutation contracts**.

## 8. Identity, equality, hashing, and stability when data changes

### 8.1. Two different questions when comparing

In Python, `is` compares **identity** and `==` compares **equality per type**:

~~~python
left = {"x": [1, 2]}
right = {"x": [1, 2]}
alias = left

assert left == right
assert left is not right
assert alias is left
~~~

Do not use `is` to compare strings or numbers just because they may be interned/cached in certain cases. Using `is None` makes sense when asking whether a value is the singleton `None`; use `==` to ask whether **two values are equal per the type's rules**.

### 8.2. Custom objects can define equality

~~~python
from dataclasses import dataclass


@dataclass
class Point:
    x: int
    y: int


p1 = Point(2, 3)
p2 = Point(2, 3)

assert p1 == p2
assert p1 is not p2
~~~

The `Point`s differ in identity yet are equal in value under the comparison generated by `dataclass`. Conversely, for a type that does not define field-based equality, `==` may fall back to default identity. There is no universal definition that "`==` always compares contents recursively" for every type.

### 8.3. Hash table keys must be handled carefully

A hash-based dictionary or set must maintain **the relationship between hash and equality**: if two keys compare equal, their hashes must match appropriately. Mutable types like `list` and `dict` are not normally hashable in Python, so they cannot be used directly as keys:

~~~python
lookup = {}
try:
    lookup[[1, 2]] = "value"
except TypeError:
    pass  # list is unhashable.
else:
    raise AssertionError("Expected TypeError")
~~~

A tuple **can** be used as a key when all its elements are hashable. A tuple containing a mutable list is not hashable in this way:

~~~python
valid = {(1, 2): "ok"}
assert valid[(1, 2)] == "ok"

try:
    hash(([1, 2],))
except TypeError:
    pass
else:
    raise AssertionError("Tuple containing list is unhashable")
~~~

### 8.4. Mutable objects whose hash depends on mutable state cause bugs

A class defining `__hash__` using a mutable field can cause serious problems if the object is used as a key and then mutated. The example below **deliberately demonstrates a flawed design**:

~~~python
class MutableKey:
    def __init__(self, value: int):
        self.value = value

    def __hash__(self) -> int:
        return hash(self.value)

    def __eq__(self, other) -> bool:
        return (
            isinstance(other, MutableKey)
            and self.value == other.value
        )


key = MutableKey(1)
mapping = {key: "record"}
key.value = 2  # Breaks stable hash assumption while acting as key.
~~~

After mutating `value`, the key's hash can change while the dictionary placed it in a bucket based on its old hash. Lookups may no longer behave as expected. Never treat the specific result of one lookup as a "guarantee" of how hash tables handle objects violating the contract.

**Rule:** if equality and hash depend on state, that state must remain **stable while the object acts as a key**, or use a separate **immutable identifier key** rather than the mutable object directly.

### 8.5. Object identity is not a business identifier

`id(obj)` in Python returns an integer representing identity **during the object's lifetime**, not a stable business identifier for storing in a database. In CPython this number often relates to an address, yet **do not rely on that as a language specification**. Once an object's lifetime ends, an identity value can be reused.

If you need to identify an order, account, or record across processes and restarts, use a **system-defined, persisted ID**, not `id(obj)` or machine pointer addresses.

### 8.6. Value equality may not be enough to assert independence

~~~python
first = [[1], [2]]
second = first.copy()
assert first == second
assert first is not second
assert first[0] is second[0]
~~~

The two roots differ in identity and are equal in value, yet the first child list is still shared. To test independence after a copy, check **the exact data layer the program intends to mutate**, not only the root.

## 9. Reference graphs, object lifetime, and memory

### 9.1. A name leaving scope does not make the object disappear

~~~python
def build_list() -> list[int]:
    temporary = [1, 2, 3]
    return temporary


result = build_list()
assert result == [1, 2, 3]
~~~

When the function finishes, local name `temporary` no longer exists in that scope, yet **the list object** remains accessible via `result`. Object lifetime depends on **remaining references to it** and the runtime's memory model, not simply when the first declaring scope ends.

### 9.2. Scope, lifetime, and reachability

Three concepts:

- **Scope:** the region of code where a name/variable can be accessed directly per language rules.
- **Lifetime:** the time span during which an object/storage exists under the resource management model.
- **Reachability:** whether an object can be reached by following references from the set of **roots**.

In runtimes with a tracing garbage collector, objects no longer reachable from appropriate roots become candidates for collection. Roots may include stacks, registers, globals, or runtime structures, depending on the implementation.

**Do not claim that simply assigning `x = None` returns physical memory to the OS immediately.** Garbage collectors, reference counting, allocators, and the OS each have their own policies. An object may no longer be used by the application while its memory is kept by the runtime for reuse.

### 9.3. An object kept alive by an indirect reference

~~~python
def make_reader():
    data = {"items": [10, 20]}

    def reader():
        return data["items"][0]

    return reader


get_first = make_reader()
assert get_first() == 10
~~~

`data` is no longer a local name in an active `make_reader` frame, yet the closure `reader` holds an appropriate reference to access it. The intuition "the function returned, so all data inside must be destroyed" is false.

### 9.4. Cycles and garbage collection

~~~python
a = []
b = []
a.append(b)
b.append(a)

assert a[0] is b
assert b[0] is a
~~~

The two lists form a cycle. If no references from roots remain to them, a **tracing garbage collector with cycle handling** can reclaim the whole group. A system relying on **pure reference counting** without cycle collection may fail to reclaim self-referential groups if counts never reach 0.

CPython uses reference counting combined with a garbage collector handling many cycle cases; other runtimes have different algorithms, schedules, and policies. **Cycles do not inevitably mean memory leaks**, though they can be problematic in some management models or when objects stay unintentionally reachable.

### 9.5. Stack and heap: physical model vs. logical graph

A common diagram:

~~~text
Stack frame / execution region:
    local names, parameters, temporaries
                |
                v
Heap / allocation region:
    list objects, dict objects, custom objects
~~~

This diagram is useful for many programs, yet **is not a law that every object lives on the heap and every variable lives on the stack**. Compilers may keep values in registers, inline objects, or place storage based on escape analysis; managed runtimes have their own organization. Aliasing reasoning should rely on **reference semantics and access permissions**, without over-inferring from a hypothetical physical layout.

In C++ or Rust, objects can have **automatic storage duration**, sitting in a typical stack region while pointers or references point into it. Returning a pointer/reference to an expired object is a severe bug, even if the physical address has not been overwritten yet.

### 9.6. Dangling references and use-after-free

In manually memory-managed languages, a pointer can continue holding an address value after the object has been destroyed:

~~~cpp
// C++ bug example: DO NOT run as it has undefined behavior.
int* bad_pointer() {
    int local = 42;
    return &local;  // Returns address of automatic variable whose lifetime will end.
}
~~~

When `bad_pointer` finishes, `local` is no longer alive. Dereferencing the returned pointer is invalid. The same bug occurs if two aliases point to heap memory and one alias **frees the region** while the other alias is still used.

Python/Java with automatic memory management prevent many dangling pointer bugs in ordinary code, yet **do not eliminate aliasing logic bugs**, reference retention leaks, GC costs, or risks in native extensions/FFI.

### 9.7. Memory reuse does not make two objects the same

An allocator can reuse the address of a destroyed object for a later object. That does not mean the two objects **have the same identity simultaneously**, nor can the old address serve as a permanent handle.

In systems with object pools, generation counters or versioned IDs help detect **slot reuse**. This resembles the *ABA* problem in concurrency: observing the same location or value again after intermediate changes does not mean state never changed.

## 10. APIs and ownership: who is permitted to modify data?

### 10.1. Documenting reference usage contracts

An API accepting mutable data should answer:

1. Does the function **read without modifying** the input, or can it mutate?
2. If it mutates, does it alter **the outer structure**, **child objects**, or both?
3. Is the return value a **copy**, a **view**, or an **alias** of the input?
4. Does the caller still have permission to mutate after passing the object?
5. Does the function retain a reference to use **after the call finishes**?
6. Is concurrent access supported, or is external synchronization required?
7. Who is responsible for managing **lifetime** and resources?

Not all seven points belong in a tiny helper's docstring; yet for interfaces shared across modules, these are crucial commitments.

### 10.2. Returning a snapshot instead of exposing an internal list

~~~python
class StudentRegistry:
    def __init__(self):
        self._names: list[str] = []

    def register(self, name: str) -> None:
        if not name:
            raise ValueError("Tên không được trống")
        self._names.append(name)

    def names_snapshot(self) -> tuple[str, ...]:
        return tuple(self._names)


registry = StudentRegistry()
registry.register("An")
snapshot = registry.names_snapshot()

registry.register("Bình")
assert snapshot == ("An",)
assert registry.names_snapshot() == ("An", "Bình")
~~~

`names_snapshot` builds a new tuple holding **immutable strings** at call time, unaffected when the internal list is appended to later. For **mutable objects** instead of strings, a tuple protects only the **outer structure** rather than creating a deep snapshot of child state.

### 10.3. Returning a view: avoids copying yet keeps a live link

A **view** can provide access to managed data without copying all of it. Benefits: lower RAM and immediate visibility when the source changes. Trade-off: callers may see unexpected changes or face invalidation rules when backing storage changes.

For example, Python's `memoryview` creates a view into a buffer region:

~~~python
data = bytearray(b"abc")
view = memoryview(data)

view[1] = ord("Z")
assert data == bytearray(b"aZc")

view.release()
~~~

This is **buffer sharing**, not copying. Operations resizing the `bytearray` while an active view exists may be restricted by the runtime; you must obey the buffer protocol contract. Never treat a view as an independent array keeping an old byte copy.

### 10.4. Defensive copying when accepting input data

~~~python
class Playlist:
    def __init__(self, songs: list[str]):
        self._songs = list(songs)  # Copies outer list structure.

    def titles(self) -> tuple[str, ...]:
        return tuple(self._songs)


external = ["A", "B"]
playlist = Playlist(external)
external.append("C")

assert playlist.titles() == ("A", "B")
~~~

Copying in the constructor prevents the caller from modifying **the input list** after initialization and altering Playlist's internal list. The example is safe because elements are immutable strings. If elements were mutable song objects, copying the outer list would not stop the caller from mutating fields of shared song objects.

### 10.5. Ownership transfer: avoiding copying by changing authority

An API may specify that **the caller transfers ownership** of an object to the receiving component and must no longer use or mutate the old object. Technically, Python does not prevent the caller from continuing to keep a reference like this:

~~~python
items = [1, 2]
queue = []
queue.append(items)
items.append(3)  # Python allows this, even if a transfer contract forbids it.
~~~

Therefore, in languages without compile-time ownership checks, ownership transfer relies mainly on **documentation, API types, copying, or runtime checks**. In Rust, the ownership and borrow-checking system can **enforce many restrictions on post-move use and mutable aliasing at compile time**.

### 10.6. Immutability and structural sharing

Copying all data after every change can be too expensive. **Persistent/immutable data structures** can reuse unchanged parts of the old structure:

~~~text
Version 1: Root1 → A → B → C
                    \
                     D

Version 2: Root2 → A' → B' → C'    (changed branch)
                      \
                       D           (unchanged branch shared)
~~~

**Structural sharing** shares *immutable* nodes across multiple versions. Because shared nodes are never mutated, two versions can coexist without unintended cross-mutation effects.

This differs from sharing a **mutable list** and letting both versions edit it. Persistent data structures often carry metadata and different operational costs; they may do more allocations yet copy far less data than a full deep copy.

### 10.7. Copy-on-write: copying only when a write is about to happen

**Copy-on-write (COW)** allows multiple parties to share a data region **until one needs to write**. At that point, the system makes a separate copy per rules and applies the mutation, keeping other parties' data unchanged.

This is a **managed strategy**, not an automatic property of Python assignment. COW can be implemented at the library level, data-structure level, or OS virtual memory level. Users must still understand **what gets copied** (whole object, page, tree node), **when copying occurs**, and peak cost.

COW cuts copies on read-heavy workloads, yet if many parties write to many different regions, copy counts and tracking overhead can be high. Choice depends on read/write distribution and consistency requirements.

## 11. JavaScript and Java: sharing objects despite "pass-by-value"

### 11.1. JavaScript: `const` locks the binding, not the object

~~~javascript
const values = [1, 2];
const alias = values;

alias.push(3);
console.log(values); // [1, 2, 3]

// values = [7, 8]; // TypeError: cannot reassign a const binding.
~~~

In JavaScript, `const` prevents **rebinding** the name `values`, yet **does not make the referenced array or object immutable**. Both `values.push` and `alias.push` can mutate the same array.

With `let`, you can rebind:

~~~javascript
let first = { count: 1 };
const second = first;

first = { count: 9 };
second.count += 1;

console.log(first.count);  // 9
console.log(second.count); // 2
~~~

After rebinding, `first` points to the new object while `second` continues pointing to the old object. Mutating via `second` does not alter `first`'s new object.

### 11.2. JavaScript: primitives and objects have different sharing rules

Primitive values such as `number`, `boolean`, `string`, `bigint`, `symbol`, `null`, and `undefined` do not have internal state-mutating operations like an arbitrary object or array.

~~~javascript
let x = 10;
let y = x;
y += 1;
console.log(x, y); // 10, 11

const a = { score: 10 };
const b = a;
b.score += 1;
console.log(a.score); // 11
~~~

The common phrase "JavaScript passes objects by reference" easily misleads people into thinking a function can **rebind the caller's binding**. More accurately, when passing an object, **a reference value to the object** is passed under the language model; the function can mutate the object yet cannot rebind the caller's variable merely by reassigning the parameter.

~~~javascript
function replaceLocal(input) {
  input = { score: 0 };
}

const state = { score: 5 };
replaceLocal(state);
console.log(state.score); // 5
~~~

### 11.3. Spread and `Object.assign` are shallow copies

~~~javascript
const original = {
  name: "A",
  options: { theme: "light" }
};

const copied = { ...original };
copied.name = "B";
copied.options.theme = "dark";

console.log(original.name);          // "A"
console.log(original.options.theme); // "dark"
console.log(copied.options === original.options); // true
~~~

Object spread creates a new outer object, yet field `options` still points to the same nested object. With array spread `[...items]`, object elements also share references.

`Object.assign({}, original)` likewise **copies top-level own enumerable properties** under its rules without recursively cloning child objects. Note that getters, property descriptors, and prototypes can make object copying behavior subtler than a simple JSON diagram.

### 11.4. `Object.freeze` and `structuredClone`

~~~javascript
const frozen = Object.freeze({
  flags: { debug: false }
});

// frozen.flags = { debug: true }; // Invalid under freeze policy.
frozen.flags.debug = true;        // Nested object is not frozen automatically.
console.log(frozen.flags.debug);  // true
~~~

`Object.freeze` normally freezes only the **outer object at one level**, without recursively making nested objects deeply immutable. For modules needing deeply immutable data, use **appropriate recursive freezing, persistent data structures, or data type design**.

In JavaScript environments supporting **`structuredClone`**, many supported data types—including many cyclic graphs—can be deep-cloned:

~~~javascript
const original = {
  profile: { name: "A" },
  scores: [1, 2]
};

const cloned = structuredClone(original);
cloned.profile.name = "B";

console.log(original.profile.name); // "A"
console.log(cloned.profile.name);   // "B"
~~~

`structuredClone` **cannot clone everything** such as functions, certain specialized objects, or host resources, and can use **transfer** semantics for transferable types where the original becomes unusable in the old way. Do not treat it as a tool for cloning any arbitrary type or replacing a serialization contract.

### 11.5. Java: reference assignment and object mutation

Java distinguishes **primitive values** and **reference values**. With arrays:

~~~java
public class ArrayAlias {
    static void setFirst(int[] values) {
        values[0] = 99;
    }

    static void replaceLocal(int[] values) {
        values = new int[] {7, 8};
    }

    public static void main(String[] args) {
        int[] a = {1, 2};
        int[] b = a;

        setFirst(b);
        assert a[0] == 99;

        replaceLocal(b);
        assert a.length == 2;
        assert a[0] == 99;
    }
}
~~~

`a` and `b` hold **the same reference value** pointing to the array object. `setFirst` mutates the array; `replaceLocal` only reassigns parameter variable `values` inside the method.

Java is strictly **pass-by-value**: both primitive values and **object reference values** are passed into parameters by value. It **does not allow** directly rebinding a caller's variable by reassigning a parameter.

### 11.6. Java: `==` and `equals`

~~~java
import java.util.ArrayList;
import java.util.List;

public class EqualityExample {
    public static void main(String[] args) {
        List<Integer> a = new ArrayList<>(List.of(1, 2));
        List<Integer> b = new ArrayList<>(List.of(1, 2));
        List<Integer> alias = a;

        assert a.equals(b); // List contents equal.
        assert a != b;      // Two distinct objects.
        assert a == alias;  // Same object reference.
    }
}
~~~

`==` on two references in Java checks whether they are **the same object**; `equals` is a method types can implement to compare **values**. For primitive numbers such as `int`, `==` compares numeric values per type rules.

### 11.7. Java collections: an unmodifiable view is not a deep snapshot

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class ViewExample {
    public static void main(String[] args) {
        ArrayList<String> mutable = new ArrayList<>();
        mutable.add("A");

        List<String> view =
            Collections.unmodifiableList(mutable);

        mutable.add("B");
        assert view.size() == 2;
        // view.add("C") throws UnsupportedOperationException.
    }
}
~~~

`unmodifiableList` here is a **view preventing mutation through the view**, yet the backing `mutable` source can still change and the view reflects those changes. This is a critical difference between **disallowing edits through an interface** and **an immutable snapshot independent of its source**.

`List.copyOf` can produce an unmodifiable list that does not reflect structural changes from the source under standard usage, yet still holds **references to the elements**: if an element is a mutable object, its state can still change via external aliases. Do not confuse an **unmodifiable** list with a **deeply immutable object graph**.

### 11.8. Do not infer identical semantics from similar syntax

| Scenario | Python | JavaScript | Java |
| --- | --- | --- | --- |
| Assigning two names to one list/array object | Two names reference the same list | Two bindings reference the same array | Two reference variables point to the same array |
| Reassigning a parameter inside a function | Does not modify caller's binding | Does not modify caller's binding | Does not modify caller's variable |
| Modifying a field/element via parameter | Caller sees mutation if same object | Caller sees mutation if same object | Caller sees mutation if same object |
| Common immutable types | `int`, `str`, outer `tuple` | Primitive values | `String` is immutable |
| Shallow copy | `list.copy()`, `dict.copy()` | Spread/`Object.assign` | Array `clone()` or collection copy APIs |
| General deep copy | `copy.deepcopy` for supported types | `structuredClone` for supported types | No single universal deep-copy for all objects |

Although all involve "assigning references," **object types, APIs, equality, copying, and memory management** differ. The universal lesson is to trace **which object is being mutated** and **all paths leading to it**.

## 12. C and C++: references, pointers, values, and lifetimes

### 12.1. Value assignment for numeric types and C++ references

~~~cpp
int a = 10;
int b = a;
b = 20;
// a is still 10, b is 20.

int& alias = a;
alias = 30;
// a is now 30.
~~~

In the first example, `b` is a separate `int` variable holding a copy of `a`'s value; assigning `b` does not change `a`. In the second example, `alias` is a **reference** bound to `a`; assigning through `alias` modifies `a` itself.

In C++, an ordinary reference cannot be **reseated** to another object via assignment after binding. `alias = b` means assigning **b's value into a**, not retargeting `alias` to reference `b`.

### 12.2. Pointers can change which object they point to

~~~cpp
int a = 10;
int b = 20;

int* p = &a;
*p = 11;
// a == 11.

p = &b;
*p = 21;
// b == 21, while a remains 11.
~~~

`p` holds an address/pointer to a suitable object. `*p` accesses the object `p` points to. Assigning `p = &b` changes **the pointer value**; assigning `*p = 21` mutates **the target object**. The two operations correspond to rebinding vs. mutation, subject to C++ rules on lifetime, types, and aliasing.

### 12.3. Pass by value and pass by reference in C++

~~~cpp
#include <vector>

void modify_copy(std::vector<int> values) {
    values.push_back(9);
}

void modify_original(std::vector<int>& values) {
    values.push_back(9);
}

void read_only(const std::vector<int>& values) {
    // values.push_back(9); // Disallowed through const reference.
    (void)values.size();
}

int main() {
    std::vector<int> data = {1, 2};
    modify_copy(data);
    // data is still {1, 2}.
    modify_original(data);
    // data becomes {1, 2, 9}.
    read_only(data);
}
~~~

`std::vector<int> values` (**pass by value**) creates a separate parameter vector under value semantics; copying a vector of `int`s creates independent element contents. `std::vector<int>&` is **pass by reference**, able to mutate the original vector. `const std::vector<int>&` prevents mutating the vector **through that reference**, yet does not eliminate writable aliases elsewhere.

### 12.4. A `const` view may not protect the child graph

~~~cpp
#include <memory>
#include <vector>

void inspect(
    const std::vector<std::shared_ptr<int>>& values
) {
    // Cannot push_back into vector via const reference.
    *values[0] = 42; // Still able to mutate the int pointed to by shared_ptr.
}
~~~

Here `const` applies to the **vector container**, whereas each `shared_ptr<int>` element can access a mutable `int` via dereference. Thus this is not **deep const** over the whole reference graph.

If you want to protect the target data through that pointer, consider `shared_ptr<const int>` or suitable value/ownership structures. Even when one access path is read-only, another mutable alias can still alter the object subject to synchronization and lifetime rules.

### 12.5. Copying a vector with smart-pointer elements

~~~cpp
#include <memory>
#include <vector>

auto ptr = std::make_shared<int>(5);
std::vector<std::shared_ptr<int>> first = {ptr};
auto second = first;

*second[0] = 8;
// *first[0] is also 8.
~~~

`second` is a **separate vector object**, yet each copied `shared_ptr` still co-manages **the target int object**. Therefore "copying a vector" **does not mean deep-copying all pointed-to objects**. With `std::vector<std::vector<int>>`, value-semantic copying copies the child vectors and their `int` values; element type determines sharing level.

### 12.6. Aliasing and compiler optimization

In low-level code, the compiler wants to know whether two pointers can point to overlapping memory. If aliasing is possible, writing through one pointer can change data read through the other, forcing the compiler to be conservative about keeping values in registers or reordering operations.

C/C++ aliasing, memory, and optimization rules are intricate; never force the compiler to assume two pointers are independent when they can actually alias. Violating language rules can cause **undefined behavior**, making a program "seem to work" in debug builds yet break under optimization.

What learners must remember here is not every clause of the standard, but that **aliasing affects the validity of compiler transformations**, not only whether mutations are visible in application code.

### 12.7. Reallocation invalidates internal pointers

~~~cpp
#include <vector>

std::vector<int> v = {10, 20};
int* first_address = &v[0];

const auto old_capacity = v.capacity();
v.reserve(old_capacity + 1);

// Do not dereference first_address anymore: reserve caused reallocation.
int* current_address = &v[0];
(void)current_address;
~~~

When `std::vector` reallocates, pointers/references/iterators to elements in the old region are **invalidated**. The logical value `v[0]` is still 10, yet **the old access path** is no longer valid. Using it can cause undefined behavior.

Do not confuse **the logical object still existing** with **the old physical address still being valid**. This is an interaction bug among aliasing, data structures, and lifetime management.

### 12.8. Raw pointers, shared ownership, and unique ownership

Several C++ strategies:

- **Direct values:** copy/move per type, suited for data with simple ownership.
- **`T*` raw pointers:** access path only; the pointer type itself **does not express who owns** and frees the object.
- **`std::unique_ptr<T>`:** expresses exclusive ownership at the smart-pointer level; ownership transfers via move.
- **`std::shared_ptr<T>`:** multiple owners share keeping the object alive via reference counting, yet **does not synchronize writes to the target object**.

If using `shared_ptr` to share a mutable object across threads, you need synchronization for **the object's internal state**. Thread-safe reference counting of the control block per contract does not mean every field of the object is protected.

## 13. Rust: ownership and borrowing clarify mutable aliasing

### 13.1. Why does Rust care about aliasing?

Rust designs **ownership and borrowing** to catch many lifetime and invalid mutable access bugs in safe code. A fundamental principle:

- You can have multiple **shared references `&T`** for reading within a valid scope.
- Or a **mutable reference `&mut T`** for a data region, with exclusive access rules while that borrow is active.

This is the conceptual model. Exact rules involving lifetimes, reborrowing, interior mutability, and `unsafe` code can be more nuanced.

### 13.2. Read borrows and write borrows

~~~rust
fn main() {
    let mut values = vec![1, 2];

    let first_read = &values;
    let second_read = &values;
    assert_eq!(first_read.len(), second_read.len());

    // After the last use of the shared borrows above:
    let writer = &mut values;
    writer.push(3);
    assert_eq!(values, vec![1, 2, 3]);
}
~~~

Safe Rust permits multiple concurrent read references when valid. When exclusive mutation is needed, the borrow checker enforces constraints preventing holding an active read reference while modifying the same data incompatibly.

### 13.3. An example rejected by Rust at compile time

~~~rust
// Illustrative code INVALID under borrow rules.
// fn main() {
//     let mut values = vec![1, 2];
//     let read = &values;
//     let write = &mut values;   // Conflicting mutable borrow.
//     write.push(3);
//     println!("{:?}", read);    // Read borrow is still needed.
// }
~~~

Unlike languages that let callers mutate objects via any alias until logic breaks, safe Rust code can **reject invalid reference usage patterns before running**.

### 13.4. Move is not like copying a reference

~~~rust
fn main() {
    let original = vec![1, 2];
    let moved = original; // Transfers ownership.
    assert_eq!(moved, vec![1, 2]);
    // original can no longer be used after move.
}
~~~

Because `Vec<T>` does not implement `Copy`, `let moved = original` **transfers ownership** rather than deep-copying elements or creating two owners freely accessing the same vector.

To obtain an independent vector:

~~~rust
fn main() {
    let original = vec![1, 2];
    let cloned = original.clone();
    assert_eq!(original, cloned);
}
~~~

`Vec<i32>::clone()` creates a vector storing separate `i32` values under clone semantics. However, for a vector containing `Rc<RefCell<T>>` or shared smart pointers, element `clone` may **increase the shared owner count**, rather than deep-cloning `T`.

### 13.5. Rust still has controlled mutable sharing

Rust does not forbid all shared state:

- `Rc<T>` enables **single-threaded shared ownership**.
- `RefCell<T>` enables interior mutability with borrow checks **at runtime**.
- `Arc<T>` shares ownership with reference counting suitable for multithreaded contexts.
- `Mutex<T>` or `RwLock<T>` guards concurrent mutable access when used properly.

Example:

~~~rust
use std::cell::RefCell;
use std::rc::Rc;

fn main() {
    let shared = Rc::new(RefCell::new(vec![1]));
    let alias = Rc::clone(&shared);

    alias.borrow_mut().push(2);
    assert_eq!(*shared.borrow(), vec![1, 2]);
}
~~~

`Rc::clone` does not deep-copy the vector; it creates a new owner referencing the shared `RefCell`. `RefCell` enforces borrow rules **at runtime** and can panic if violated. `Rc<RefCell<T>>` is not suitable for sharing across threads; use synchronized structures like `Arc<Mutex<T>>` when needed.

### 13.6. Benefits and costs of explicit ownership

Controlling aliasing helps both compiler and author reason clearly:

- Who may modify the object at which time?
- Which objects must remain alive while a reference is used?
- Can data be moved without copying?
- Can it be shared safely across tasks?

In return, authors must model ownership, lifetimes, and cases needing interior mutability. **Rust does not eliminate all logic bugs**, yet provides language mechanisms to restrict invalid mutable aliasing in safe code.

## 14. Sharing data across threads and tasks: aliasing becomes a concurrency problem

### 14.1. A mutable object shared across two threads

Suppose two threads update a counter initialized to 0:

~~~text
counter.value = 0
Thread A wants counter += 1
Thread B wants counter += 1
~~~

At the logical "read – compute – write" level, this can happen:

| Step | Thread A | Thread B | Stored value |
| --- | --- | --- | ---: |
| 1 | Read 0 | — | 0 |
| 2 | — | Read 0 | 0 |
| 3 | Compute 0+1 | — | 0 |
| 4 | — | Compute 0+1 | 0 |
| 5 | Write 1 | — | 1 |
| 6 | — | Write 1 | 1 |

The result is **1 instead of 2**: one increment was lost, known as a **lost update**. Both access paths lead to one mutable state, yet operations are not guaranteed atomic under the illustrated schedule.

In real machine code, compilers, CPUs, memory models, and runtimes can make situations even more complex than this table. This is an **interleaving model to explain one kind of race**, not a promise of exact execution schedules in every language.

### 14.2. Data races and race conditions are not identical

A **race condition** is a bug/behavior depending on the timing or ordering of concurrent events in an uncontrolled way. A **data race** has a technical definition per the language's memory model; typically involving conflicting accesses to the same memory location without required synchronization.

In C++, a **data race** on an ordinary object can cause **undefined behavior**, not just "occasionally off by 1." In a system with a mutex guarding each individual read/write while still separating check from update, there may be no cell-level data race yet still a **logical race condition** between the two steps.

Hence locking individual getters/setters may fail to protect a business invariant like "check stock available then deduct stock" unless the two steps are **combined inside one synchronized region/transaction**.

### 14.3. Synchronization clarifies mutation rights

Java example illustrating a counter:

~~~java
public class SafeCounter {
    private int value = 0;

    public synchronized void increment() {
        value += 1;
    }

    public synchronized int get() {
        return value;
    }
}
~~~

When all accesses to `value` go through properly synchronized methods on the same monitor, `increment` calls do not lose updates as in the table above and carry the visibility guarantees of the Java Memory Model.

However, if a thread checks `if (counter.get() < limit)` and then calls `counter.increment()`, another thread can interleave between the two calls. To maintain an invariant **never exceeding `limit`**, you need an operation `incrementIfBelow(limit)` checking and updating **within the same synchronized block**.

### 14.4. Python: locks for shared state

~~~python
from threading import Lock


class Counter:
    def __init__(self):
        self._value = 0
        self._lock = Lock()

    def increase(self) -> None:
        with self._lock:
            self._value += 1

    def read(self) -> int:
        with self._lock:
            return self._value
~~~

`Lock` makes the object's synchronization rule explicit: operations through these two methods protect `_value` using the same lock. The condition is that **all accesses to the protected state obey the rule**.

Do not rely on the assumption "Python has a GIL, so every `x += 1` statement on a shared object is atomic." GIL details differ by implementation/version/configuration; high-level steps, native libraries, and GIL-releasing operations can behave unpredictably. Synchronization must rely on **concurrency contracts**, not runtime luck.

### 14.5. Async tasks can also share aliases

Even within a single thread, two `async` tasks can interleave at `await`. Illustrative model:

~~~python
# Python asyncio pseudocode for reasoning, not running parallel OS threads.
async def add_one(state, pause):
    old = state["count"]
    await pause()
    state["count"] = old + 1
~~~

If two tasks both read `old=0` before each `await`, upon resuming both may write 1, losing an update. Manage shared state via an **async lock**, actor/message queue, or by grouping read–modify–write without suspension points per the task model.

Do not assume "no threads" means **no concurrency or logic races**. The real question is **whether another operation can inspect/modify state between steps**.

### 14.6. CPU memory visibility and operation ordering

On multicore systems, compilers and CPUs may reorder or delay certain operations under the memory model. One thread writing `ready=True` and another thread reading `ready` does not automatically guarantee seeing related data properly if using unsynchronized variables under language rules.

Mechanisms such as **mutexes, atomic operations, memory barriers, and channels** establish observable ordering / happens-before relationships under the language model. Atomic additions alone do not protect a **multi-field invariant**; a transaction or broader lock scope may be required.

### 14.7. Immutability and ownership reduce mutable sharing

Common strategies:

1. **Immutable data:** multiple parties read the same snapshot; nobody mutates it.
2. **Single writer:** only one component owns write rights; others send messages.
3. **Thread/task confinement:** each task keeps private state without arbitrarily sharing mutable objects.
4. **Copy/snapshot:** pass an independent copy to a task that needs to mutate.
5. **Lock/transaction:** all mutations on shared state go through a synchronized interface.
6. **Atomic data types:** use when operations and contracts match the atomicity provided.

No strategy is always cheapest. Large copies cost RAM, locks can cause contention/deadlocks, persistent immutable structures carry metadata and allocation overhead, and a single writer can bottleneck. Choose based on **correctness, throughput, and latency limits**.

### 14.8. Shared ownership does not automatically mean thread-safe

A C++ `shared_ptr` or Rust `Arc<T>` helps **manage an object's lifetime** across multiple owners. That is different from protecting every write to the **target data**. An object kept safely alive can still be corrupted by concurrent writes from multiple threads.

Therefore distinguish three questions:

| Question | Example mechanisms |
| --- | --- |
| Does the object stay alive while users remain? | Ownership, reference counting, GC |
| Who is allowed to mutate the object? | Mutable borrow, encapsulation, single writer |
| When multiple tasks access it, what are ordering/visibility? | Mutexes, atomics, transactions, message passing |

A correct program must answer **all relevant questions**, not just wrap things in a smart pointer.

## 15. Connecting aliasing to data structures, OS, networks, and databases

### 15.1. Two collections can contain the same business object

Suppose a student management system maintains:

~~~python
students_by_id = {}
students_in_class = []

student = {"id": "S01", "grade": 7}
students_by_id[student["id"]] = student
students_in_class.append(student)

students_by_id["S01"]["grade"] = 9
assert students_in_class[0]["grade"] == 9
~~~

The dictionary and list are two separate collections, yet both hold **a reference to the same student dictionary**. Changing a grade via one index appears through the other.

This can be a **useful design** when everywhere should see the same state. It becomes a bug when one component assumes it made an independent snapshot. If you need grade history over time, store **versioned immutable records** or contractual copies rather than relying on one continually mutated mutable object.

### 15.2. Multi-view data structures

A collection of objects may simultaneously be indexed by:

- `by_id[id]` for fast lookup.
- `by_category[category]` for grouping.
- `recent_items` for displaying recent entries.

If these structures hold references to the same object, changing a field such as `status` becomes visible in all three places. Yet if an **index key** depends on a mutated field — e.g., category changing from A to B — secondary collections may **not automatically update their indexing placement**.

Aliasing shares **the current object**, yet does not automatically maintain **consistency across all indexes**. The author must update indexes, keep one canonical store and rebuild views, or design a mutation interface that preserves invariants.

### 15.3. Shared memory within one process vs. across processes

Two variables in the same process can point to one heap object. However, **two ordinary processes have separate virtual address spaces**, so the same numeric address does not mean they see **the same shared object**.

For processes to truly share memory regions, the OS can provide **shared memory**, memory-mapped files in shared mode, or IPC mechanisms. With shared memory, parties can see byte modifications in the shared region, yet must specify **synchronization**, data layout, permissions, and lifetime.

Some operating systems use **copy-on-write** after `fork`: parent and child initially share physical pages, and when one writes, the system can allocate a private page. This is sharing at **the memory-page layer**, unlike two Python variables aliasing the same object.

### 15.4. Memory-mapped files and views

With a file mapped into memory, one or more views can point to the file's contents depending on the mapping mode:

- **Shared mapping:** changes may be shared/reflected per OS rules.
- **Private/COW mapping:** changes may create private copies and not write back to the file the way shared mappings do.

Do not infer from `mmap` that all mutations are immediately persisted durably. Consider mapping mode, flush/fsync, filesystem, synchronization, and I/O failures. Here aliasing connects directly to **access permissions and durability**.

### 15.5. Sending data over a network creates a copy/serialization boundary

Suppose two objects in the same process point to one list. When an object is **serialized to JSON**, sent over HTTP, and parsed on another machine, the receiver normally constructs a **new object graph** from the transmitted data. It has no live reference into the sender's RAM.

~~~python
import json

original = {"items": [1, 2]}
wire = json.dumps(original)
received = json.loads(wire)

assert received == original
assert received is not original
assert received["items"] is not original["items"]

received["items"].append(3)
assert original["items"] == [1, 2]
~~~

**Serialization** converts data into a storable or transmittable representation; not all alias relationships and cycles are preserved. Standard JSON, for instance, has no arbitrary object-reference or circular syntax; if a graph must preserve identity, the format/protocol needs explicit ID/reference rules.

### 15.6. Do not equate object aliases with two DB rows sharing a key

Two ORM objects with the same **primary key** may be:

1. Two **distinct instances** in RAM representing one data row.
2. One instance reused via a session's **identity map**.
3. Two snapshots read at different times or transactions.

Semantics depend on the ORM, session, and tracking policies. **Same DB key** does not prove **same in-RAM object identity**; conversely, two references to the same ORM object do not prove the DB data is committed or still up to date.

An ORM cache or identity map can leave multiple callers referencing the same mutable object, making changes in one place visible elsewhere before DB writes even occur. You must understand **dirty tracking, flush, commit, rollback, and transaction isolation** in your system.

### 15.7. Caching mutable data and logical "cache poisoning"

~~~python
cache = {"u1": {"roles": ["reader"]}}

def get_user_unsafe(user_id: str):
    return cache[user_id]


user = get_user_unsafe("u1")
user["roles"].append("admin")

assert cache["u1"]["roles"] == ["reader", "admin"]
~~~

This example illustrates a **reference-sharing bug**: an API returns the cached mutable dictionary directly, and the caller mutates cached data. This is **not a secure authorization mechanism** and caches must never be trusted for permission decisions if callers can freely mutate cached objects.

Better designs include **immutable snapshots**, permission-checked update APIs, caches holding immutable data, or clear read-only projections. If a component is allowed to mutate a cache, cache invalidation and synchronization with the source of truth must be part of the contract.

### 15.8. UI state and shared mutable models

In a UI application, two components may both receive a `settings` object. If one component mutates that object directly, the other may see changed values yet **the framework might not detect the change to re-render** if change detection relies on identity or immutability rules.

Conceptual example:

~~~javascript
const state = { theme: "light", options: { compact: false } };
const next = { ...state, theme: "dark" };

console.log(next !== state);               // true
console.log(next.options === state.options); // true
~~~

Creating a new outer object helps some UI mechanisms detect changes at that level, while `options` remains shared. To update `options.compact` under an immutable model, you must create new objects along **the changed branch**, or use a library supporting immutable updates.

This illustrates why aliasing connects directly to **state management, memoization, caching, and change detection**, not merely a stray `append` bug.

### 15.9. Network packets and zero-copy buffers

High-performance networking systems can avoid copying bytes repeatedly by passing **views/references to the same buffer** across processing layers. **Zero-copy** techniques can save CPU and memory bandwidth, yet raise requirements on:

- **Lifetime:** the buffer must stay alive while the receiver uses it.
- **Ownership:** who is permitted to write to or reuse the buffer?
- **Synchronization:** when can the buffer be handed to the next task?
- **Security:** data from a prior request must not leak to another user when a buffer is reused.

Not every "zero-copy" API eliminates all copies at every layer; actual cost and copy count depend on OS, driver, protocol, and hardware. **Saving copies through reference sharing is a conditional trade-off**, not free.

## 16. Aliasing in algorithm design: correctness and cost

### 16.1. A function can work on distinct inputs yet fail under aliasing

Consider a function writing two results into two lists:

~~~python
def write_results(left: list[int], right: list[int]) -> None:
    left.append(10)
    right.append(20)


first = []
second = []
write_results(first, second)
assert first == [10]
assert second == [20]
~~~

If the caller passes **the same list** for both arguments:

~~~python
shared = []
write_results(shared, shared)
assert shared == [10, 20]
~~~

The function has no syntax error, yet the postcondition "left only receives 10 and right only receives 20" no longer holds as it did for two independent lists. In API design, you must decide:

- **Allow aliasing:** document the behavior when the same object is passed multiple times.
- **Forbid aliasing via precondition:** check or document the constraint.
- **Copy data:** create independent result buffers at some cost.
- **Change API style:** return new data instead of accepting two buffers to mutate.

Argument independence is **an assumption that must be stated**, not something automatically true because two parameters have different names.

### 16.2. Cases where aliasing can be checked and rejected

~~~python
def append_separately(
    left: list[int],
    right: list[int],
) -> None:
    if left is right:
        raise ValueError("Hai danh sách phải là hai đối tượng khác nhau")
    left.append(10)
    right.append(20)


a, b = [], []
append_separately(a, b)
assert (a, b) == ([10], [20])
~~~

Checking `left is right` catches only **identical root lists**, not shared **child objects** inside two nested structures. To guard a deep invariant, you may need a stronger contract or data representations disallowing unwanted mutable aliasing.

### 16.3. A filter function can mutate inputs unexpectedly

~~~python
def only_positive_in_place(values: list[int]) -> None:
    values[:] = [x for x in values if x > 0]


data = [-2, 4, -1, 5]
alias = data
only_positive_in_place(data)

assert data == [4, 5]
assert alias == [4, 5]
assert alias is data
~~~

Slice assignment `values[:] = ...` **replaces the contents of the existing list**, so every alias to the list sees the result. Meanwhile:

~~~python
data = [-2, 4, -1, 5]
alias = data
data = [x for x in data if x > 0]

assert data == [4, 5]
assert alias == [-2, 4, -1, 5]
~~~

The list comprehension creates a new list and rebinds `data`. Both approaches produce **the same values when read through `data`**, yet have different identity, mutation, and aliasing contracts.

### 16.4. Tracing mutation along graph paths

When analyzing code with aliases:

1. **List the mutable objects** created.
2. Draw **edges from names or container slots** to objects.
3. For assignments, identify **which edge changes**.
4. For mutations, identify **which node is modified**.
5. Follow all paths leading to that node to see **who observes it**.
6. If copying occurs, identify **to what depth it copies**.
7. Check object lifetimes and synchronization rules if multiple tasks exist.

Example:

~~~python
p = [[1], [2]]
q = p[:]
r = q[0]

q[1] = [9]
r.append(7)
~~~

Analysis:

- `p` and `q` are two distinct outer lists because `p[:]` creates a shallow copy.
- `r`, `p[0]`, and `q[0]` point to the same first child list.
- `q[1] = [9]` updates slot 1 of outer list `q`, leaving `p[1]` untouched.
- `r.append(7)` mutates the shared child list, so `p[0]` and `q[0]` both become `[1,7]`.

Verification:

~~~python
assert p == [[1, 7], [2]]
assert q == [[1, 7], [9]]
assert r is p[0] is q[0]
~~~

### 16.5. Complexity of aliasing, copying, and mutation

| Operation | Typical model cost | Aliasing meaning |
| --- | --- | --- |
| Binding another name to an object | \(O(1)\) | Adds a reference path, no deep copy |
| Assigning a list slot | \(O(1)\) | Updates reference at that slot, does not mutate old object |
| `append` to a dynamic array | Amortized \(O(1)\) under geometric growth | All aliases to the same list see the change |
| Shallow copy of an `n`-slot list | \(O(n)\) | New root, element references are shared |
| Deep copy of a graph | Depends on object/edge count and clone cost | Attempts to build a new graph per copy rules |
| Building a tuple from an `n`-element list | \(O(n)\) | Outer container immutable, elements may remain mutable |
| Serializing `n` bytes of data | Depends on representation size and algorithm | Transfers **values** across boundaries, does not preserve original pointers |
| COW when multiple readers only read | Can avoid initial copying | Requires copy-on-write and lifetime management |
| Mutex around updates | Adds synchronization overhead | Protects shared state, can cause contention |

In this table, \(O(1)\) for assigning a reference assumes the RAM model and constant reference size. Copying an object can run custom logic, trigger I/O, or incur content-dependent work. You cannot infer real cost from method names alone.

### 16.6. In-place saves RAM yet alters the contract

An in-place transformation can use less memory than creating a copy:

~~~python
def multiply_in_place(values: list[int], factor: int) -> None:
    for i in range(len(values)):
        values[i] *= factor


def multiplied_copy(values: list[int], factor: int) -> list[int]:
    return [x * factor for x in values]
~~~

Both take \(O(n)\) time in the unit-cost model for `n` elements; `multiplied_copy` allocates an extra `n`-slot list, whereas `multiply_in_place` avoids the result list. Still, in Python integers are immutable; multiplication creates **new numeric values** and can allocate new objects, so do not claim "in-place allocates zero bytes."

Moreover, mutated results appear across all aliases to the original list; in code with caches or multiple components, the **correctness** cost of a design is not measured by RAM alone.

### 16.7. Loop invariants and mutation authority

When a function mutates a list, proving correctness requires stating which state can change. For instance, scaling each element by `k`:

\[
\text{After i iterations: } 
\begin{cases}
\texttt{values}[j]=k\cdot\texttt{old}[j],&0\le j<i,\\
\texttt{values}[j]=\texttt{old}[j],&i\le j<n.
\end{cases}
\]

This is an **illustrative invariant** provided `old[j]` means the initial values and no other agent interleaves modifications. If another thread mutates the list concurrently, the precondition "no concurrent modification" no longer holds and the proof breaks.

**Aliasing affects proof assumptions**, because an object can be modified through an access path unknown to the current function unless mutation rights are controlled.

### 16.8. Pure functions and local reasoning

A function that accepts inputs and produces new results without modifying shared state is usually easier to test:

~~~python
def update_score_copy(
    records: tuple[tuple[str, int], ...],
    student_id: str,
    new_score: int,
) -> tuple[tuple[str, int], ...]:
    return tuple(
        (id_, new_score if id_ == student_id else score)
        for id_, score in records
    )


old = (("S01", 7), ("S02", 8))
new = update_score_copy(old, "S01", 9)
assert old == (("S01", 7), ("S02", 8))
assert new == (("S01", 9), ("S02", 8))
~~~

Inputs here are tuples of immutable strings and integers, so the new result cannot be affected by mutation of mutable child objects. The price is constructing a new tuple in \(O(n)\) for `n` records. For very large datasets, consider persistent maps/trees to reduce partial-update cost, or manage mutation centrally rather than copying everything.

### 16.9. Choosing according to problem constraints

If you need a fast pass over a large list called once with no other holders, in-place processing may be reasonable. If data is shared across UI, caches, and multiple threads, snapshots or immutable data reduce risk. If the structure is a cyclic graph, deep copying must account for identity, lifetime, and external objects.

**There is no universal best strategy of "always copy" or "always share."** The right choice is an **ownership/mutation contract** matched to data kind, concurrency, RAM, latency, and maintainability.

## 17. Common misconceptions and design errors

### 17.1. Quick distinction table

| Misconception | Why is it wrong or incomplete? | Accurate understanding |
| --- | --- | --- |
| "Two differently named variables always store two independent pieces of data." | Both can reference the same object. | Check reference paths, do not infer from names. |
| "Assigning `b = a` copies the list." | In Python, it binds another name to the same list. | Copy deliberately if a new container is needed. |
| "Two lists that are `==` are the same object." | Equality can hold while identity differs. | Distinguish `==` from `is`. |
| "If two lists satisfy `is not`, all child objects are independent too." | Shallow copy creates a new root while sharing children. | Check every path that will be mutated. |
| "Assigning `x = [...]` mutates `x`'s previous list." | Rebinding a name to a new list does not mutate the old list. | Rebinding differs from mutation. |
| "`+=` always creates a new object." | For Python lists, `+=` mutates the list in place. | Semantics depend on type and operator protocol. |
| "`+=` always mutates." | For tuples, strings, or some custom types, it may create a new value. | Do not generalize one type to all types. |
| "An immutable tuple means elements inside are also immutable." | A tuple can contain a mutable list. | Distinguish shallow and deep immutability. |
| "A repeated integer list `[0]*n` has the same bug as a matrix." | Integers are immutable; assigning one slot does not mutate shared 0. | The big risk is repeating **mutable elements**. |
| "`[[0]*m]*n` creates `n` distinct rows." | It repeats references to the same row list. | Use a comprehension to create each row fresh. |
| "`list.copy()` deep-copies everything." | It only creates a new outer container. | Mutable element objects remain shared. |
| "`deepcopy` removes all aliases inside the copy." | Memoization can keep two paths pointing to one new object. | Deep copy preserves suitable graph structure. |
| "`deepcopy` works on every resource." | Files/sockets/locks have separate lifetimes and semantics. | Use domain-specific copying or ownership transfer. |
| "Local variables cannot share state outside." | They can reference objects retained by callers/closures. | Name scope differs from object lifetime and reachability. |
| "Reassigning a parameter in Python changes the caller's binding." | It only binds the function's local name. | To update caller values, return a result or mutate per contract. |
| "Java passes objects by reference to the caller's variable." | Java passes **reference values** by value. | Object mutation is shared; reassigning parameter does not change caller. |
| "JavaScript `const` makes objects immutable." | `const` only prevents rebinding the variable. | Objects can still be mutable unless constrained otherwise. |
| "JavaScript object/array spread is a deep copy." | Copies top level; nested objects keep references. | Use an appropriate cloning rule if deep independence is needed. |
| "`Object.freeze` freezes the entire object graph." | Freeze does not automatically recurse into child objects. | Choose a deliberate deep-immutability mechanism/type. |
| "Copying `std::vector<T>` deep-copies what `T` pointers point to." | Copying pointers/smart pointers can keep target objects shared. | Type `T` dictates copy semantics. |
| "`const vector<shared_ptr<T>>&` forbids mutating `T`." | You can mutate target objects through `shared_ptr<T>`. | Const on the container does not become deep const. |
| "Old C++ pointers remain valid after reallocation." | Vectors can move storage regions. | Obey iterator/reference invalidation rules. |
| "`shared_ptr` means state is thread-safe." | It manages ownership, not protection of `T`'s fields. | Synchronize mutations to target state. |
| "Rust forbids sharing objects." | Rust supports shared borrows, `Rc`/`Arc`, and controlled interior mutability. | Rust enforces mutable aliasing/lifetime rules under specific rules. |
| "A single increment on a shared variable is always atomic." | It can involve read–compute–write and interleave. | Use atomics, locks, or suitable transactions. |
| "Python has a GIL, so all business list/dict mutations are safe." | Multi-step atomic contracts cannot be inferred from the GIL. | Synchronize according to invariants being protected. |
| "Two processes with address `0x1000` share the same object." | Virtual address spaces can be separate. | OS shared memory/IPC is needed for real sharing. |
| "Sending an object via JSON sends a RAM reference." | Serialization produces bytes; receivers construct new objects. | Distinguish value copies from live shared objects. |
| "Same DB key means same object in RAM." | May be two distinct ORM instances/snapshots. | Distinguish object identity, row identity, and transactions. |
| "Deleting the last name makes the OS return RAM immediately." | GC/allocator have policies and indirect references may remain. | Distinguish reachability, collection, and returning RAM. |
| "Sharing more saves memory, so it's always better." | Increases risk of unexpected mutation, sync overhead, and coupling. | Balance copy cost against correctness and ownership. |

### 17.2. Warning signs in code review

Code snippets worth inspecting closely:

~~~python
# 1. Directly returning an internal list:
def get_items(self):
    return self._items

# 2. Shallow copying yet mutating a child object:
cloned = original.copy()
cloned["settings"]["enabled"] = False

# 3. Multiple rows sharing one list:
grid = [[None] * width] * height

# 4. Mutable default parameter:
def register(item, cache=[]):
    cache.append(item)

# 5. A function mutates data while its name suggests read-only:
def calculate_report(records):
    records.sort()
    return len(records)
~~~

Not every case is automatically a bug: some APIs deliberately return **live views**, some functions deliberately mutate in place, and some structures need shared data. The problem is **missing contracts, missing tests, and users assuming different semantics from reality**.

### 17.3. Checklist for diagnosing alias bugs

When values change "for no apparent reason," check in order:

1. **Which objects were created?** Mark every new mutable object.
2. **Which names point to which objects?** Trace assignments, returns, object fields, and list/dict entries.
3. **Was there a shallow copy?** Are nested objects still shared?
4. **Which target does the mutation hit?** `append`, index assignment, field update, or view edit.
5. **Is rebinding confusing the reader?** `x = x + y` differs from `x += y` for lists.
6. **Is an object retained via closure, cache, global, or default argument?**
7. **Have any resources/access paths expired?** Especially in C/C++ and FFI.
8. **Are multiple threads, tasks, or requests using the same state?**
9. **Is there a serialize/snapshot/DB boundary breaking or changing identity?**
10. **Does the contract clearly state who can mutate and when data may change?**

When reasoning gets difficult, shrink the problem to a tiny program and **draw the object graph** at each step. That usually exposes confusion among identity, equality, copying, and mutation.

### 17.4. Helpful diagnostic checks that do not replace design

In Python, `is` checks whether two names point to the same object; `id` can help debug identity within an object's lifetime; profiling tools help check what keeps objects alive. However:

- `id` **is not a durable address** for DB storage or network transfer.
- `sys.getsizeof` usually measures only shallow size of one object without summing all referenced objects.
- A large reference graph can have multiple paths to one object; summing along every path can **double-count**.
- Logging an object with `repr` or `print` may hide identity, lifetime, or owner count.

Measurements support observation; **contracts and memory models** govern what is permitted.

### 17.5. Distinguishing aliasing bugs from algorithm bugs

An algorithm can fail because:

- The formula is wrong even when all objects are independent.
- Unintended mutation corrupts intermediate data.
- Shallow copying leaves data cross-linked.
- Stale cache results or multiple threads corrupt shared state.
- An object/memory region was destroyed while a reference remained in use.

Accurate diagnosis yields the right fix. Sprinkling `deepcopy` everywhere won't fix a wrong formula; adding a lock won't fix a dangling reference; using an outer tuple won't stop mutating a child list.

## 18. Practice exercises, self-check questions, and conclusion

### Exercise 1 — Distinguish alias, mutation, and rebinding

**Problem:** Without running the code, predict `a`, `b`, `c` after each step:

~~~python
a = [1, 2]
b = a
c = a.copy()

b.append(3)
c[0] = 9
a = [7]
~~~

**Answer and explanation:**

- After `b = a`: `a` and `b` alias **list A**; `c` is a new **list B** with the same values.
- After `b.append(3)`: list A is `[1,2,3]`, so both `a` and `b` see it; `c` stays `[1,2]`.
- After `c[0]=9`: list B is `[9,2]`; `a`/`b` are unchanged.
- After `a=[7]`: name `a` points to a new **list C**; `b` continues pointing to list A.

Result:

~~~python
assert a == [7]
assert b == [1, 2, 3]
assert c == [9, 2]
assert a is not b
~~~

**Skill:** change reference edges only on name assignment; mutation changes only the target object's state.

### Exercise 2 — Nested shallow copy bug

**Problem:** Predict the result:

~~~python
source = {"profile": {"city": "Hanoi"}, "active": True}
copy1 = source.copy()
copy1["active"] = False
copy1["profile"]["city"] = "Hue"
~~~

**Answer:**

~~~python
assert source["active"] is True
assert copy1["active"] is False
assert source["profile"]["city"] == "Hue"
assert copy1["profile"] is source["profile"]
~~~

`active` is a value in the outer dictionary assigned independently per object; `profile` still points to the shared child dictionary. To change `city` without affecting the source, copy **that branch**:

~~~python
copy2 = {
    **source,
    "profile": {**source["profile"], "city": "Da Nang"}
}
assert source["profile"]["city"] == "Hue"
assert copy2["profile"]["city"] == "Da Nang"
~~~

This is structural copying for a known shape, not a general deep copy of arbitrary nested objects.

### Exercise 3 — Create an independent 3×4 grid

**Problem:** Create three rows and four columns initialized to 0 in Python. Modifying one cell must not affect other rows.

**Answer:**

~~~python
matrix = [[0] * 4 for _ in range(3)]
matrix[0][2] = 5

assert matrix == [
    [0, 0, 5, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0],
]
assert matrix[0] is not matrix[1]
~~~

**Why avoid `[[0]*4]*3`?** It repeats **references to the same child list**, so mutating a cell shows up across all row paths.

### Exercise 4 — Does a function mutate its parameter?

**Problem:** Predict both cases:

~~~python
def f(items):
    items += [10]


def g(items):
    items = items + [10]


a = [1]
f(a)

b = [1]
g(b)
~~~

**Answer:** `a` is `[1,10]` because `+=` on a Python list mutates in place. `b` stays `[1]` because `items + [10]` creates a new list and only local binding `items` is rebound. Do not generalize this conclusion to all types: operator `+=` can have different semantics.

### Exercise 5 — Explain identity vs. equality

**Problem:** Write two lists `x`, `y` such that `x == y` is `True` yet `x is y` is `False`. Then create `z` as an alias of `x` and prove mutating `z` changes `x` without changing `y`.

**Answer:**

~~~python
x = [1, 2]
y = [1, 2]
z = x

assert x == y and x is not y
assert z is x

z.append(3)
assert x == [1, 2, 3]
assert y == [1, 2]
~~~

**Extension:** with custom equality on a class, two objects can compare equal by selected fields while still having separate internal state. Never use `==` as an alias test.

### Exercise 6 — Deep copy yet aliases remain inside the copy

**Problem:** Given `shared=[0]` and `root=[shared,shared]`, run `clone=copy.deepcopy(root)`. Then mutate `clone[0]`. Predict `clone[1]` and `root[0]`.

**Answer:**

~~~python
import copy

shared = [0]
root = [shared, shared]
clone = copy.deepcopy(root)

clone[0].append(9)
assert clone[1] == [0, 9]
assert root[0] == [0]
assert clone[0] is clone[1]
assert clone[0] is not root[0]
~~~

Deep copy here creates **a new child list** while keeping both reference paths **pointing to that new child list inside the copy**. Thus "deep" does not mean "every path gets a separate object."

### Exercise 7 — API returning internal data

**Problem:** A class `Configuration` has field `_settings: dict[str, str]`. Method `get_settings()` directly returns `self._settings`. What invariant can a caller break? Propose an alternative API.

**Hint:** if every value must belong to a valid set, the caller can directly assign an invalid value; mutation bypasses validation methods. A simple option with immutable `str`:

~~~python
class Configuration:
    def __init__(self):
        self._settings = {"mode": "safe"}

    def settings_snapshot(self) -> dict[str, str]:
        return self._settings.copy()

    def set_mode(self, value: str) -> None:
        if value not in ("safe", "fast"):
            raise ValueError("mode không hợp lệ")
        self._settings["mode"] = value


config = Configuration()
copy_settings = config.settings_snapshot()
copy_settings["mode"] = "invalid"

assert config.settings_snapshot()["mode"] == "safe"
~~~

Copying the outer dictionary suffices here because values are immutable strings. If values were mutable lists/dicts, you would need a deeper snapshot or an appropriate immutable type.

### Exercise 8 — JavaScript `const` and shallow copy

**Problem:** Predict:

~~~javascript
const a = { profile: { name: "A" } };
const b = { ...a };
b.profile.name = "B";
console.log(a.profile.name);
~~~

**Answer:** prints `"B"`. Spread creates a new object `b`, yet `b.profile` and `a.profile` reference the same child object. `const` does not freeze object contents. To copy the `profile` object separately, you can create `{ ...a, profile: { ...a.profile } }` for the illustrated structure.

### Exercise 9 — Java: references passed by value

**Problem:** Two Java methods receive `int[] data`. Method A runs `data[0]=7`. Method B runs `data=new int[]{7}`. Given caller array `{1}`, which method changes the caller's array?

**Answer:** Method A mutates the **shared array**, so the caller sees element 0 become 7. Method B only reassigns its local parameter variable to a new array, so the caller still sees `{1}`. In Java, **reference values are passed by value**, without passing permission to rebind the caller's variable.

### Exercise 10 — C++: vector copy and `shared_ptr` copy

**Problem:** Predict:

~~~cpp
std::vector<int> a = {1};
auto b = a;
b[0] = 9;

auto p = std::make_shared<int>(1);
auto q = p;
*q = 9;
~~~

**Answer:** after copying the vector of ints, `a[0]` remains 1 and `b[0]` is 9. However, `p` and `q` are two smart pointers co-owning the same `int` object, so `*p` and `*q` are both 9. Copy cost, lifetime, and behavior depend on **element type**, not just the collection name.

### Exercise 11 — Rust: move or clone?

**Problem:** With `let a = vec![1,2]; let b = a;`, is `println!("{:?}", a)` afterward valid? What should you do to have two independent vectors?

**Answer:** `Vec` is not `Copy`, so `b=a` **transfers ownership**; `a` can no longer be used as a valid owner after the move. To keep both vectors, use `let b = a.clone();` when the element type has suitable clone semantics. For `Rc`, `clone` increases shared ownership rather than deep-copying the inner object.

### Exercise 12 — Lost updates across multiple tasks

**Problem:** Two workers both read counter 5, then each writes the read value plus 1. What can the final result be, and what is required to ensure exactly two increments occur?

**Answer:** if both read 5 before writing, each writes 6 so the final result is **6 instead of 7**. To guarantee correctness, use an **atomic increment**, a mutex covering the entire read–modify–write sequence, or a transaction with suitable concurrency control in storage. Synchronizing read and write separately is insufficient for a cumulative invariant.

### Exercise 13 — Why doesn't JSON share RAM identity?

**Problem:** A Python object containing a list is sent as JSON to another service. The receiving service parses the JSON and mutates the list. Does the original list in the sending process automatically change?

**Answer:** no, not from standard JSON operations. The receiver constructs **new objects** from bytes; there are no live pointers into the sender's RAM. Synchronizing changes requires an **intentional update protocol** over the network, DB, or shared storage. Standard JSON also lacks arbitrary reference syntax to preserve in-graph aliases.

### Exercise 14 — Same DB row but different objects

**Problem:** Two transactions read the same user row from a DB at two times. Should you use `object_a is object_b` (or an equivalent reference comparison) to conclude they represent the same business record?

**Answer:** no. Sharing a **primary key** is a domain-level record identity; objects in RAM can be instantiated separately per session/transaction. Nor can you conclude a RAM object holds the latest data just because it shares an ID. You must check **ORM identity maps, snapshots, transaction isolation, and freshness**.

### Exercise 15 — Multi-level alias graph

**Problem:** Given:

~~~python
child = {"n": 1}
a = [child]
b = [child]
c = b.copy()

a[0]["n"] = 2
c.append({"n": 3})
b[0] = {"n": 9}
~~~

Find the final values and remaining identity relationships.

**Answer:**

~~~python
assert a == [{"n": 2}]
assert b == [{"n": 9}]
assert c == [{"n": 2}, {"n": 3}]
assert a[0] is c[0]
assert b[0] is not a[0]
~~~

Initially `a[0]`, `b[0]`, and `c[0]` all point to `child`. Mutating through `a[0]` updates `child` for all three. Then `c.append` adds an object to outer `c`. Finally `b[0] = ...` **replaces the reference edge at slot 0 of `b`**, leaving old `child`, `a`, and `c` unchanged.

### Exercise 16 — Choosing copy, COW, or shared mutable state?

**Problem:** A service handles a 100,000-key configuration. There are 1,000 read-only requests/second and a few updates per minute. Two requirements: readers must see a consistent configuration; updates must not lose data. Propose a design choice.

**Hint:** prefer **immutable snapshots** or **copy-on-write/structural sharing**, switching the reference to the new configuration version under suitable synchronization. In-flight readers keep using the valid old version; new requests receive the new snapshot. You do not need to deep-copy all 100,000 keys per request. Updates must be **coordinated atomically** per requirements; if sourced from a DB, transaction, versioning, and cache invalidation rules are needed.

You cannot claim a method is fastest without measuring **changed key counts, data structures, peak RAM, GC, and synchronization overhead**.

### 18.1. Self-check questions

**1. What is aliasing?**  
Multiple access paths leading to the same object/state region, so mutation via one path is observable via another.

**2. Are two `==` objects necessarily aliases?**  
No. Equality compares values per type rules; identity checks for the same object.

**3. How does rebinding differ from mutation?**  
Rebinding changes the link between a name and an object; mutation changes the state of the referenced object.

**4. Does shallow copy create a new outer object?**  
Yes in the illustrated container copy operations, yet it may continue sharing child objects.

**5. Is deep copy valid for every resource?**  
No. It depends on object type, ownership, cycles, external state, and custom copy implementations.

**6. Is a tuple containing a list completely immutable?**  
The tuple cannot change the element reference at an index, yet the pointed-to list remains mutable.

**7. Why is `[[0]*3]*4` bug-prone?**  
Because all four slots of the outer list hold references to the same mutable row list.

**8. Does reassigning a Python parameter rebind the caller's variable?**  
No. Assignment only changes the local binding; mutating a shared object affects data the caller sees.

**9. Is Java pass-by-value or pass-by-reference?**  
Under Java's parameter semantics, **pass-by-value**, even when the value passed is an object reference.

**10. Does `const` in JavaScript make an array immutable?**  
No. It prevents rebinding the variable, not mutating the array.

**11. How does C++ `std::vector` reallocation affect old pointers?**  
Pointers/references/iterators to elements in the old region are invalidated per the container contract.

**12. Does Rust forbid sharing data?**  
No. It controls ownership, borrows, and safe mechanisms for mutable sharing under explicit rules.

**13. If a smart pointer shares ownership, is state automatically thread-safe?**  
No. Managing lifetime and synchronizing mutations are two distinct problems.

**14. Do two processes exchanging JSON share a RAM object?**  
Normally no. Serialization/deserialization creates a data representation and new objects on the receiving side.

**15. Why is a cache returning mutable objects bug-prone?**  
Callers can mutate cached data outside update APIs, altering what other readers of the same object see.

**16. When is copying necessary?**  
When state independence, snapshots, trust boundaries, or avoiding side effects are required; choose the right depth and accept the cost.

### 18.2. 7-step workflow for designing shared data

1. **Define which data is mutable** and which invariants must hold.
2. **Draw reference paths** from variables, parameters, fields, and collections to objects.
3. **Assign write authority:** who can mutate, through which API, and when.
4. **Decide independence boundaries:** intentional aliasing, shallow copy, deep copy, immutable snapshot, COW, or ownership move.
5. **Handle lifetimes:** ensure objects/resources remain alive and views/pointers stay valid during use.
6. **Handle concurrency:** if multiple workers access it, pick locks, atomics, transactions, actors, or immutable snapshots.
7. **Test and measure costs:** test identity/equality/mutation and edge cases; measure RAM, copy time, P99, and shared object counts where relevant.

### 18.3. Conclusion

**Reference sharing** enables multiple parts of a program to work on **the same object** without copying all data. Two different names can be **aliases**; thus **mutating the object through one name** can appear when reading through the other. Conversely, **rebinding a name** does not mutate the old object. This is the foundational distinction among **identity, equality, rebinding, and mutation**.

Sharing does not stop at the root object: **shallow copy** creates a new container while potentially keeping child objects shared; **deep copy** recursively copies per rules and can preserve internal aliasing inside the copy; **immutable data** makes sharing safer against mutation; and **ownership and synchronization** control modification rights across multiple accessors.

In real programs, aliasing connects directly to **algorithm complexity and copy costs**, **memory lifetimes and GC**, **pointers and borrow checking**, **multiple threads/tasks**, **caches**, **network buffers**, **databases**, and **application state snapshots**. Understanding an aliasing bug is not just memorizing Python's `is` or `copy()`, but knowing **who holds an access path to which state region, who is allowed to mutate it, and when changes become observable**.

Whenever decomposing a problem, designing an API, or optimizing a program, ask: **"Is this a shared object or an independent copy? Does this operation change a name or change data? Who else can see the change?"** Answering those three questions clearly is a crucial step toward writing **correct, testable, maintainable, and safely scalable** software.
