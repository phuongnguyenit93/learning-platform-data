# Shallow Copy, Deep Copy, and Elements with Mutable State

## 1. Why Might Copying a Data Structure Not Isolate Its Data?

In the **Memory and Representation** chapter, an important question is: after “copying” an array, list, hash table, tree, or graph, does mutating an element in the copy modify the original?

The answer depends on **how objects are stored and referenced**:

- A container can hold **direct values** or **references to objects** elsewhere.
- Two different containers can point to **a single mutable object**.
- Shallow copy (*shallow copy*) typically creates a new container while keeping references to the old elements.
- Deep copy (*deep copy*) attempts to recursively copy referenced objects according to the rules of the language and each data type; it does not mean every resource or every object is duplicated.

If these concepts are confused, a small change can corrupt data used by another part of the program. In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this directly affects **invariants**, operation correctness, and time/space costs when choosing among arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs.

**Lesson objective:** explain the difference among reference assignment, shallow copy, and deep copy; predict which parts change when elements have mutable state; choose a copying strategy fitting data consistency requirements and costs.

## 2. Foundations: Objects, References, Identity, and Mutability

### 2.1. Variable Assignment Is Not Object Copying

Consider a Python example, where `list` is a mutable container:

```python
original = [{"name": "An", "skills": ["array"]}]
alias = original

print(alias is original)             # True: the same list
alias.append({"name": "Bình", "skills": []})
print(len(original))                 # 2
```

`alias = original` only binds **another name to the same object**. Python does not automatically create a new list merely because a new variable exists.

To analyze accurately, distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| Identity | Do two references point to the exact same object? | `a is b` |
| Value equality | Are the contents considered equal? | `a == b` |
| Mutability | Can the internal state of an object change after creation? | `list.append`, `dict.update` |
| Aliasing | Multiple access paths leading to the same object | `rows[0] is backup[0]` |

Two lists can be **equal in value** yet **different in identity**:

```python
a = [1, 2]
b = [1, 2]
print(a == b)   # True
print(a is b)   # False
```

### 2.2. Mutability Lives in Each Object, Not Only in the Outermost Container

- Typically **mutable** in Python: `list`, `dict`, `set`, and class instances with modifiable fields.
- Typically **immutable**: `int`, `float`, `str`, `bytes`, `tuple` (the tuple itself forbids replacing its slots).
- **Container immutability does not imply every inner object is immutable.** A tuple can still hold a reference to a mutable list.

```python
record = ("A", ["new"])
# record[1] = ["done"]       # TypeError: cannot assign to tuple slot
record[1].append("done")     # Valid: mutating the inner list
print(record)                # ('A', ['new', 'done'])
```

Therefore, when asking “is the copy independent?”, clarify **independent to what depth** and **which objects remain mutable**.

## 3. Shallow Copy: Creating a New Shell, Keeping Inner Links

In Python, common shallow copy mechanisms include `items.copy()`, `list(items)`, and `items[:]` for lists; `mapping.copy()` for dicts; and `copy.copy(obj)` for many data types.

Consider a list containing dicts, where each dict contains a list:

```python
original = [
    {"id": 1, "tags": ["core"]},
    {"id": 2, "tags": ["graph"]},
]
shallow = original.copy()

print(shallow is original)          # False: two different lists
print(shallow[0] is original[0])    # True: same element dict
print(shallow[0]["tags"] is original[0]["tags"])  # True

shallow.append({"id": 3, "tags": []})
print(len(original))               # 2: outer list structure modified in new copy

shallow[0]["tags"].append("hash")
print(original[0]["tags"])         # ['core', 'hash']: nested list is shared
```

Reference diagram:

```text
 original ───► List A ───┬──► Dict X ──► tags: List T
                         └──► Dict Y

 shallow  ───► List B ───┬──► Dict X ──► tags: List T
                         └──► Dict Y

 List A and List B are different.
 Dict X, Dict Y, and child elements remain shared.
```

Distinguish two easily confused actions:

```python
source = [[10], [20]]
copied = source.copy()

copied[0] = [999]                  # Replaces reference in 'copied' list
print(source[0])                  # [10]: original list element is not replaced

copied[1].append(30)              # Mutates the shared child list
print(source[1])                  # [20, 30]
```

When **reassigning a slot** (`copied[0] = ...`), we modify the outer list structure of the copy. When **calling a mutating method on a shared element** (`copied[1].append(...)`), both reference paths see the new state.

### Shallow Copy of Dicts, Stacks, and Queues

With `dict.copy()`, the outermost dict is newly created, yet **keys and values remain referenced**. For instance, `settings.copy()` is insufficient to isolate nested lists and dicts.

Stacks or queues are often implemented with lists, `deque`, or linked lists. Copying the **container** only separates the push/pop history of the two containers; it does not guarantee that mutable **tasks** or **data nodes** inside are independent.

```python
from collections import deque

task = {"job": "import", "status": "pending"}
queue_a = deque([task])
queue_b = queue_a.copy()

queue_b.popleft()["status"] = "done"
print(queue_a[0]["status"])        # done: same 'task' dict
print(len(queue_b), len(queue_a))  # 0 1: two distinct deques
```

## 4. Deep Copy: Cloning the Referenced Object Graph

In Python, `copy.deepcopy(obj)` traverses and copies child objects where their copy rules permit. For common nested data like lists and dicts, the result keeps copied mutable objects **isolated from the original**.

```python
import copy

original = [
    {"id": 1, "tags": ["core"]},
    {"id": 2, "tags": ["graph"]},
]
deep = copy.deepcopy(original)

print(deep is original)              # False
print(deep[0] is original[0])        # False
print(deep[0]["tags"] is original[0]["tags"])  # False

deep[0]["tags"].append("hash")
print(deep[0]["tags"])              # ['core', 'hash']
print(original[0]["tags"])          # ['core']
```

However, **deep copy does not necessarily create new objects for everything**. For immutable objects like numbers and strings, retaining the original object can be completely valid. For custom-defined objects, behavior depends on `__copy__`, `__deepcopy__`, and how fields are managed.

### 4.1. Do Multiple Shared References Stay Shared in the Copy?

An element can appear across multiple branches of an object graph. Python's `deepcopy` uses a memo table (*memo*) to track already-copied objects: branches pointing to the same original object typically point to **one corresponding copy**, instead of creating unrelated duplicates.

```python
import copy

shared = {"visits": 0}
source = [shared, shared]            # Two slots share one dict
cloned = copy.deepcopy(source)

print(cloned[0] is cloned[1])       # True: sharing inside copy is preserved
print(cloned[0] is shared)          # False: isolated from original object

cloned[0]["visits"] += 1
print(cloned[1]["visits"])         # 1
print(shared["visits"])            # 0
```

**Meaning:** the goal is preserving internal reference relationships within the cloned structure while isolating ordinary mutable objects from the source—not “creating a brand-new object every time a reference is encountered.”

### 4.2. Object Graphs with Cycles

Not all nested structures are trees. Circular linked lists, graphs with back-edges, or parent–child relationships can form **reference cycles**.

```python
import copy

cyclic = []
cyclic.append(cyclic)                # Element 0 points back to the list itself
cloned = copy.deepcopy(cyclic)

print(cloned is cyclic)              # False
print(cloned[0] is cloned)           # True: cycle in the copy is preserved
```

A custom recursive deep copy **without a memo table** risks infinite loops on cycles and may erroneously duplicate shared objects. Standard `copy.deepcopy` implementations handle these cases for supported containers; complex graphs or custom classes still require testing against actual object types.

### 4.3. Things That Cannot Be Deep-Copied Automatically

One cannot assume cloning an application object properly clones every external resource it manages. Open files, sockets, locks, database connections, execution threads, or memory managed by native libraries may be **uncopyable**, require special rules, or need to remain shared. In Python, certain object types raise an exception on `deepcopy`.

If an object has domain invariants or dedicated resources, design a purposeful copy function—for example, copying data fields while opening a new connection or omitting the connection from the copy. Do not treat `deepcopy` as a system backup mechanism or a consistency-guaranteeing transaction.

## 5. Elements with Mutable State in Data Structures

A **mutable element** is an element whose state can change after being inserted into a structure. Examples: a user object with `score`, a job with `status`, a graph node with an adjacency list, or a key with internal attributes.

Observe what happens when the same task is stored in an array and a queue:

```python
from collections import deque
from dataclasses import dataclass

@dataclass
class Task:
    title: str
    status: str = "pending"

task = Task("Build hash table")
array = [task]
queue = deque([task])

array[0].status = "done"
print(queue[0].status)              # done
print(array[0] is queue[0])         # True
```

Whether a container has its own separate list **does not determine** element independence. To capture an independent snapshot at creation time, copy each task per desired rules or use `copy.deepcopy` when data types allow. If the goal is letting every screen see the current state of the same task, **sharing references is actually the right behavior**.

### 5.1. Not All Mutations Are Harmless: Structural Invariants

Every data structure maintains **invariants** that external operations must not break.

| Structure | What Problem Can Mutable Elements Cause? | Protection Principle |
| --- | --- | --- |
| Array, linked list | Two places reference one record so editing one affects the other | State ownership and sharing rules explicitly |
| Stack, queue | A job can change state after enqueue/push | Distinguish storing a reference to a live task vs. storing a snapshot |
| Hash table | Mutating attributes governing key hash/equality can break lookups | Use keys with stable hashes throughout their stay in the table |
| Search tree | Mutating comparison keys can break tree order | Delete and re-insert under the new key, or keep keys immutable |
| Heap | Mutating priority directly inside an element can break the heap invariant | Update via a proper operation and restore the invariant |
| Graph | Unintentionally shared adjacency lists make edges appear on multiple vertices | Create independent adjacency lists and control edge updates |

**Hash tables.** Many implementations use `hash(key)` to select a bucket and equality to compare. A key becomes invalid if its hash value changes after insertion. In Python, `list` and `dict` cannot serve as standard `dict` keys because they are unhashable; a custom class hashing on mutable fields can still introduce logic bugs.

```python
# Safe pattern: use immutable keys, mutate data in the VALUE.
students = {
    ("CS", 101): {"name": "An", "score": 7},
}
students[("CS", 101)]["score"] = 9
print(students[("CS", 101)]["score"])     # 9
```

**Heaps.** Suppose a min-heap holds elements as lists `[priority, label]`. Mutating `priority` directly does not run sift-up/sift-down steps:

```python
import heapq

jobs = [[1, "A"], [5, "B"]]
heapq.heapify(jobs)
jobs[1][0] = 0                       # Changes priority of an element lower down

print(jobs[0])                      # [1, 'A']: root is no longer the minimum
heapq.heapify(jobs)                 # Rebuilds heap when needed
print(heapq.heappop(jobs))          # [0, 'B']
```

In applications needing frequent priority updates, design a key-to-position index map alongside proper update operations, or use a **push new priority entry, skip stale entry on pop** strategy (*lazy deletion*). Never mutate an element and assume the heap rebalanced itself.

**Search trees.** If a node was placed in the left branch because its key was smaller than its parent, and later its key attribute increases past the parent, the tree does not automatically move the node to the right branch. Shallow-copying a tree can also leave nodes shared if clone only allocates the root while retaining references to children: mutating a key in one place affects both.

## 6. A Common Bug When Representing Graphs and Matrices

In Python, list multiplication **repeats references**, rather than recursively cloning elements:

```python
# Wrong if each vertex needs its own neighbor list.
adj = [[]] * 3
adj[0].append(2)
print(adj)                          # [[2], [2], [2]]
print(adj[0] is adj[1])             # True

# Correct: create three independent lists.
adj = [[] for _ in range(3)]
adj[0].append(2)
print(adj)                          # [[2], [], []]
```

Similarly, building a matrix with `[[0] * cols] * rows` causes all rows to share one list. Modifying `matrix[0][0]` alters the whole column across every row. Write `[[0 for _ in range(cols)] for _ in range(rows)]` or an equivalent comprehension.

Shallow-copying an adjacency list carries a similar risk:

```python
import copy

graph = {"A": ["B"], "B": ["A"]}
shallow_graph = graph.copy()
deep_graph = copy.deepcopy(graph)

shallow_graph["A"].append("C")
print(graph["A"])                  # ['B', 'C']: shared adjacency list

deep_graph["B"].append("D")
print(graph["B"])                  # ['A']: deep copy separates adjacency lists
```

For graphs truly represented by **linked vertex objects**, deep copying must preserve both cycles and cases where one vertex is referenced by multiple edges. A `memo` table is vital to avoid creating multiple distinct copies for the same source vertex.

## 7. Comparing Time and Memory Costs

Consider a sequential container with `n` reference slots and an object graph with `V` objects and `E` traversable links.

| Strategy | Achieved Independence | Estimated Cost | Risks / Limitations |
| --- | --- | --- | --- |
| Reference assignment (`b = a`) | Creates no new objects | `O(1)` time and extra memory for name/reference | Mutating container or shared children affects both names |
| Shallow copy of linear container | Outer container independent; elements typically shared | Usually `O(n)` time and memory for `n` references | Mutable element changes still propagate |
| Deep copy of nested structure | Can isolate copied mutable objects | Usually proportional to traversed objects and links, e.g., `O(V + E)` in typical graph models | Costs time/RAM; limited on resources and custom classes |
| Selective copy | Only chosen branches are independent | Depends on elements/branches actually copied | Requires clear rules on which branches share vs. split |
| Using immutable data | Safe sharing if no mutable state remains reachable via references | Can reduce cloning needs; creating new versions still has cost | Must design appropriate data-update paths |

**Assumptions to remember:**

- `O(n)` for shallow copy applies to linear containers copying `n` slots. An object with only a few fields can be shallow-copied in constant work; for other types, cost depends on implementation rules.
- Deep copy has no single universal Big-O for all objects. `O(V + E)` is an estimate in an object-graph traversal model with constant work per node/edge, excluding heavy custom logic or large payload copies.
- Even with `deepcopy`, actual memory does not necessarily **exactly double**: immutable objects can be reused; the object graph may hold shared regions; allocators have overhead; and original plus copy coexist at peak RAM.
- Copying does not automatically make a program **thread-safe**. If another thread mutates the source mid-copy, the resulting snapshot may not reflect a consistent point in time without synchronization.

### When Deep Copying Slows Down the System

Suppose a service holds a 100,000-node tree and `deepcopy`s the whole tree on every single-node update. Even though each update touches one node, copy work scales with the whole tree and spikes peak memory. When multiple versions of a tree must be retained, techniques like **copy-on-write**, **path copying**, or **persistent data structures** can allocate only changed parts while sharing immutable branches. In exchange, implementation, lifetime management, and ensuring shared branches are never mutated become more complex.

For small applications, `deepcopy` is often simple and reliable enough when types are supported; copy-sharing optimizations should only be considered given concrete RAM, latency, or version-count requirements.

## 8. Designing to Control Shared State

### 8.1. State Data Ownership Policies Explicitly

When designing an API or container class, answer:

1. When **inserting elements**, does the container keep the original reference or make a copy?
2. When **retrieving elements**, may the caller directly mutate the stored object?
3. When **copying the container**, is the intent a shared-data view, an independent snapshot, or a structure with immutable sharing?
4. If an element acts as a **key or priority**, who is responsible for maintaining hashes, order, and heap/tree invariants?
5. Are there **uncopyable resources** or external-bound state like files, connections, or locks?

No single policy fits every problem. A cache wants all readers to receive the same live object; a simulation runner wants each scenario to have isolated state. Copying policies must stem from correctness requirements before optimizing cost.

### 8.2. Copy Only What Needs to Change

To change one attribute of one element in a list while keeping other elements sharing references, create a new outer list and replace just that element:

```python
from dataclasses import dataclass, replace

@dataclass
class Task:
    title: str
    status: str

tasks = [Task("A", "pending"), Task("B", "pending")]
updated = tasks.copy()             # Shallow copy of outer list
updated[0] = replace(updated[0], status="done")

print(tasks[0].status)             # pending
print(updated[0].status)           # done
print(tasks[1] is updated[1])      # True: element B is shared
```

This is safe only if domain rules **permit sharing element B** and remaining fields of element A hold no mutable references needing isolation. `dataclasses.replace` creates a new instance from the provided fields and existing fields; it is **not a deep copy** of nested fields.

### 8.3. Avoid Mutable Default Parameters and Accidentally Shared Caches

```python
# Avoid: the same default list persists across calls.
def add_bad(item, bucket=[]):
    bucket.append(item)
    return bucket

print(add_bad("A"))                # ['A']
print(add_bad("B"))                # ['A', 'B']

# Prefer: create a new list on each call if none is passed.
def add_good(item, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(item)
    return bucket

print(add_good("A"))               # ['A']
print(add_good("B"))               # ['B']
```

The root cause of this bug resembles aliasing in nested structures: multiple calls inadvertently share a single mutable object.

## 9. Process for Choosing a Copying Approach

| Requirement | Typically Suitable Approach | What to Verify |
| --- | --- | --- |
| Only add/remove slots in a separate container; elements may be shared | Shallow copy | No unintended mutations to shared element fields |
| Modify nested data while leaving source untouched | Deep copy or selective copy | Cycles, shared objects, resources, custom classes |
| Share live task status across queue, cache, and UI | Intentional reference sharing | Who may mutate; synchronization under concurrent access |
| Need many versions of large data with small edits | Immutable structures, path copying, or copy-on-write | Rules against mutating shared branches |
| Elements act as keys, priorities, or sort values | Keep those fields immutable or use structure update APIs | Stable hashes, valid heap/tree invariants after updates |

A sound decision typically follows this order:

1. **Determine required independence.** Must only the outer container differ, or must nested objects differ too?
2. **Locate where state can mutate.** Reference diagrams expose access paths leading to the same object.
3. **Check structural invariants.** For hashes, trees, and heaps, never mutate keys/priorities in ways that leave the structure inconsistent.
4. **Estimate costs.** Count slots, objects, and links to copy; check peak memory, latency, and lifetimes.
5. **Test edge cases.** Duplicate references to the same element, empty containers, cyclic graphs, resource-holding elements, and back-to-back updates.

## 10. Self-Check Exercises

**Exercise 1 — Predict the Output:**

```python
import copy

a = [{"scores": [1, 2]}]
b = a
c = a.copy()
d = copy.deepcopy(a)

c[0]["scores"].append(3)
d[0]["scores"].append(4)
print(a[0]["scores"])
print(b is a, c is a, d[0] is a[0])
```

Explain each line in terms of reference relationships. **Self-check hint:** the two `append` calls affect different sub-lists; `b` is merely another name for `a`.

**Exercise 2 — Graphs:** Given `adj = [[]] * 4`. After `adj[2].append(3)`, how many distinct adjacency lists exist in memory? Rewrite `adj` creation so each vertex has its own list.

**Exercise 3 — Hashing and Heaps:** Explain why (a) mutating an attribute used to compute the hash of a key currently in a hash table, and (b) mutating the priority field of an element currently in a heap can both break structural invariants. Propose a valid update method for each case.

**Exercise 4 — Cyclic Graphs:** Create a self-referencing list, apply `copy.deepcopy`, and verify that the copy is not the original list while its self-referencing element points to the copy itself. Why do recursive clone routines without `memo` struggle here?

**Exercise 5 — Choosing a Solution:** A system has 50,000 records, each consisting of an immutable ID and a mutable history list. It needs to generate a report and append temporary notes to histories in the report without altering source data. Is shallow-copying the entire record list sufficient? Is there an approach that copies fewer objects than `deepcopy`ing everything if only 100 records need edits?

## 11. Takeaways

**Reference assignment** creates another access path to the same object; **shallow copy** creates a new container layer while generally retaining shared elements; **deep copy** creates recursive copies of supported data and typically preserves sharing/cycles within the object graph. When elements are **mutable**, check who else references them—especially if their attributes govern ordering or placement in hash tables, trees, or heaps. Copying choices must satisfy correctness requirements first, then balance time, memory, and implementation complexity.
