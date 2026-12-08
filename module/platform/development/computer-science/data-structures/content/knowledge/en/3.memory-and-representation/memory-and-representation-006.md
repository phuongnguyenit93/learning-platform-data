# Reference Aliasing and Observable Mutations Across Multiple Places

In the **Memory and Representation** chapter of **COMPUTER_SCIENCE_DATA_STRUCTURES**, understanding how data sits in memory is just as important as knowing operation complexity. A list may be used across multiple functions, a tree node may be held by both a tree structure and a lookup table, and a job object may simultaneously appear in a queue and a hash table. When one place mutates the object, other places can **observe the exact same change**.

This phenomenon stems from **reference aliasing**: multiple names, storage slots, or access paths referencing **a single object**. This is foundational for properly building and using arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; it also helps analyze **structural invariants**, time costs, and space costs of copying or sharing data.

## 1. Mental Model: Names, References, and Objects

Consider the Python snippet:

```python
scores = [10, 20, 30]
current = scores
current.append(40)

print(scores)              # [10, 20, 30, 40]
print(current is scores)   # True
```

The statement `current = scores` does not create a new list. It binds two names to the same list object; the `append` method mutates that object. Hence, reading through either name sees four elements.

We can visualize the state **before `append`** as follows:

```text
  Variable/name                  Object in memory
  ┌─────────┐                 ┌─────────────────┐
  │ scores  │ ──────────────► │ [10, 20, 30]    │
  └─────────┘                 └─────────────────┘
                                   ▲
  ┌─────────┐                      │
  │ current │ ─────────────────────┘
  └─────────┘
```

After `current.append(40)`, both reference paths lead to the **same** list `[10, 20, 30, 40]`. This is a conceptual diagram and does not describe the exact physical placement of pointers, object headers, or buffers by a specific interpreter.

We must distinguish three things:

1. **Name or reference slot:** `scores`, `current`, an object's field, a list element, a map value, a node's `next` pointer.
2. **Object identity:** which object is being referenced; two names can lead to the same object.
3. **Object value/state:** current elements or attributes; this state can change if the object is mutable.

### 1.1. Equal Values Do Not Guarantee Same Identity

```python
a = [1, 2]
b = [1, 2]
c = a

print(a == b)   # True: equal contents.
print(a is b)   # False: two different lists.
print(a is c)   # True: the same list.

a.append(3)
print(b)        # [1, 2]: unaffected.
print(c)        # [1, 2, 3]: sees change via alias.
```

In Python, the `==` operator usually checks equality as defined by the data type, while `is` checks **same object**. The `id(obj)` function can help inspect identity while the object is alive, though its return value should not be assumed to always be a physical address: this detail depends on the Python implementation.

**Identification rule:** a change observed via another name is a sign that two access paths touch a shared mutable state. However, identical results alone do not prove shared references; two independent objects can coincidentally hold equal values.

## 2. Rebinding a Name vs. Mutating an Object

Many bugs begin by confusing **reference rebinding** (*rebinding*) with **in-place object mutation** (*mutation*).

### 2.1. Rebinding Only Changes Where the Name Points

```python
left = [1, 2]
right = left

left = [9, 8]     # Creates a new list, then rebinds name left.

print(left)       # [9, 8]
print(right)      # [1, 2]
print(left is right)  # False
```

The name `right` still holds a reference to the old list. Rebinding `left` does not modify the old list.

### 2.2. In-Place Mutation Is Visible to All Aliases

```python
left = [1, 2]
right = left

left[0] = 9       # Mutates the shared object.
right.append(3)   # Continues mutating that exact object.

print(left)       # [9, 2, 3]
print(right)      # [9, 2, 3]
```

Not just `append`: index assignment, `extend`, `clear`, `sort`, updating a `dict` value, and mutating a mutable object's field can all produce changes visible to aliases.

### 2.3. Be Careful with Compound Operators

In Python, two seemingly similar expressions can have different semantics:

```python
first = [1, 2]
alias = first

first = first + [3]     # Creates a new list and rebinds first.
print(alias)            # [1, 2]

first = alias
first += [3]            # For list, += mutates the existing list.
print(alias)            # [1, 2, 3]
```

Do not generalize the behavior of `+=` across all types: for immutable tuples, `+=` creates a new tuple and rebinds the name; for custom object types, behavior is determined by the type's methods. When inspecting code, check whether **the operation creates a new value or mutates in place**.

## 3. Aliases Can Lie Deep Inside Data Structures

Sharing does not necessarily appear via two adjacent variable names. Two outwardly different structures can still point to a shared **child object**.

```python
shared = {"status": "pending"}

queue_view = [shared]
index_view = {"task-01": shared}

index_view["task-01"]["status"] = "done"

print(queue_view[0]["status"])  # done
print(queue_view[0] is index_view["task-01"])  # True
```

In a reference diagram:

```text
queue_view ──► list ──[0]─────────┐
                                  ▼
                           ┌───────────────┐
                           │ task object   │
                           │ status=done   │
                           └───────────────┘
                                  ▲
index_view ──► dict ──["task-01"]┘
```

This is a common pattern in systems:

- A **queue** holds pending task objects.
- A **hash table** maps ID → object for fast lookup.
- Possibly a **heap** or **tree** also holds references to that very object for prioritization or ordering.

An attribute change on the task becomes visible across all three structures. Yet **indexing structures may not update automatically**: if the heap is ordered by `priority` and we mutate `priority` in place, the heap may no longer satisfy the parent–child relationship. Reaching the same object does not mean all related invariants are automatically preserved.

### 3.1. Shared References vs. Copied Contents

```python
x = {"count": 1}
a = [x]
b = [{"count": 1}]

x["count"] = 2

print(a)  # [{'count': 2}]
print(b)  # [{'count': 1}]
```

Both dictionaries initially had equal values, yet `b` contains an independent object. To deduce whether a mutation propagates elsewhere, one must trace **reference paths**, not merely compare initial contents.

## 4. Shallow Copy, Deep Copy, and the Nested-List Trap

### 4.1. Shallow Copy Only Separates the Outer Shell

```python
original = [["A"], ["B"]]
shallow = original.copy()

print(shallow is original)       # False: two different outer lists.
print(shallow[0] is original[0]) # True: same first sub-list.

shallow.append(["C"])           # Only alters shallow's outer list structure.
shallow[0].append("X")          # Mutates the shared sub-list.

print(original)                 # [['A', 'X'], ['B']]
print(shallow)                  # [['A', 'X'], ['B'], ['C']]
```

Common methods like `list.copy()`, `list[:]`, `dict.copy()`, and `copy.copy(obj)` are typically **shallow copies**: they create a new container while keeping references to child objects.

Illustrative table:

| Operation | Is the Outer List a Different Object? | Are Mutable Child Objects Shared? |
|---|---|---|
| `alias = original` | No | Yes, because the entire structure is the same one. |
| `shallow = original.copy()` | Yes | Yes, for child elements whose references are retained. |
| `deep = copy.deepcopy(original)` | Normally yes | Mutable child objects can be recursively copied, depending on object types. |
| Build a brand new list from immutable values | Yes | No mutable child state to worry about for those values. |

### 4.2. Deep Copy Separates Multiple Object Layers

```python
from copy import deepcopy

original = [{"tags": ["important"]}]
deep = deepcopy(original)

deep[0]["tags"].append("reviewed")

print(original)  # [{'tags': ['important']}]
print(deep)      # [{'tags': ['important', 'reviewed']}]
```

`copy.deepcopy` uses memoization to preserve sharing and cyclic reference relationships across many object graphs, yet **cannot be treated as a promise to copy every resource**: files, sockets, OS-bound objects, and some custom classes have their own copy rules. Immutable values may also be reused rather than duplicated.

If a structure has `N` objects and `E` reference links to traverse, a general deep copy typically performs work proportional to the reachable portion of the graph: **O(N + E)** in a simple graph traversal model, plus the cost of copying each object's data. This is not a guarantee for all libraries or custom types.

### 4.3. The List-Multiplication Matrix Trap

```python
wrong = [[0] * 3] * 2
wrong[0][1] = 7

print(wrong)                   # [[0, 7, 0], [0, 7, 0]]
print(wrong[0] is wrong[1])    # True
```

Outer list multiplication repeats **references to the same row**; it does not create two independent rows.

The fix:

```python
correct = [[0] * 3 for _ in range(2)]
correct[0][1] = 7

print(correct)                 # [[0, 7, 0], [0, 0, 0]]
print(correct[0] is correct[1])  # False
```

In applications like scoreboards, adjacency matrices, or game grids, this trap causes updating one row to alter multiple rows. For a matrix of `r` rows and `c` columns, the wrong outer-list multiplication only creates **one** row of `c` elements and repeats `r` references (O(c + r) time and reference slots created); the comprehension creates `r` independent rows totaling `r × c` cells (O(r × c) time and memory). They differ in both reference structure and cost.

## 5. Passing Objects to Functions: Internal Mutations Can Leak Outward

Python passes **object references via parameters**: on a function call, the parameter name inside the function is bound to the exact object that the argument expression evaluates to. This differs from the idea that every argument gets a content copy.

```python
def add_item(items):
    items.append("new")  # Mutates the list passed by caller.

def replace_local(items):
    items = ["other"]     # Only rebinds the local name.

tasks = ["old"]
add_item(tasks)
print(tasks)               # ['old', 'new']

replace_local(tasks)
print(tasks)               # ['old', 'new']
```

The call itself does not copy the list. If a function promises not to mutate input data, it must **honor that contract**, e.g., by creating a new copy before modifying or working only with immutable values.

### 5.1. Mutable Default Argument Trap

```python
def collect_bad(item, bucket=[]):
    bucket.append(item)
    return bucket

print(collect_bad("A"))    # ['A']
print(collect_bad("B"))    # ['A', 'B']: shares the default list.
```

The default value `[]` is created when the function is defined and reused across calls that omit `bucket`. Each subsequent call mutates the same object.

A clearer way to write it:

```python
def collect(item, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(item)
    return bucket

print(collect("A"))        # ['A']
print(collect("B"))        # ['B']
```

Note: if a caller **explicitly passes** an existing list as `bucket`, `collect` above still mutates that list. That is an API contract to document, not an automatic bug.

## 6. Mutability, Immutability, and Safe Sharing Levels

A **mutable object** can have its state modified in place, making new values visible to all aliases. An **immutable object** cannot have its own state modified after creation; having multiple names reference it is usually easier to reason about because its state cannot be directly mutated.

```python
a = (1, 2)
b = a

a = a + (3,)    # Creates a new tuple and rebinds a.

print(a)        # (1, 2, 3)
print(b)        # (1, 2)
```

However, **outer immutability does not guarantee deep immutability**:

```python
outer = ({"count": 0},)
mirror = outer

outer[0]["count"] += 1

print(mirror[0]["count"])  # 1
print(outer is mirror)     # True
```

We did not change the tuple's element reference, yet the dictionary inside the tuple remains mutable and shared. The right question is: **is there any reference path allowing mutation of state observed by another component?**

Similarly, marking a data class `frozen` via a library mechanism may block reassigning fields of the class, without necessarily blocking mutation of mutable objects held in those fields. When a completely stable snapshot is required, inspect the entire related object graph.

## 7. Aliasing in Specific Data Structures

### 7.1. Arrays and Dynamic Arrays

In many languages, array variables or elements may directly hold values or references depending on the data type. In Python `list`, elements are object references. Therefore:

```python
record = {"score": 10}
array = [record]
backup_array = array[:]       # New outer list, record is still shared.

record["score"] = 11
print(backup_array[0]["score"])  # 11
```

When a dynamic array needs to expand its storage, the implementation may reallocate the **buffer of references** and move them to the new region; this does not deep-copy the referenced objects. Do not confuse replacing the container's buffer with cloning child objects.

### 7.2. Linked Lists: Sharing the Same Tail Node

```python
from dataclasses import dataclass

@dataclass
class Node:
    value: int
    next: "Node | None" = None

shared_tail = Node(30)
list_a = Node(10, shared_tail)
list_b = Node(20, shared_tail)

shared_tail.value = 99
print(list_a.next.value)   # 99
print(list_b.next.value)   # 99
print(list_a.next is list_b.next)  # True
```

The two head nodes `10` and `20` lead to the **same** tail node. This example shows how structural sharing reuses memory; if nodes are mutable, modifying the tail affects both lists.

```text
list_a ──► [10 | next] ──┐
                         ▼
                       [30 | ∅]  ← later mutated to [99 | ∅]
                         ▲
list_b ──► [20 | next] ──┘
```

If a linked list shares nodes while delete or `next`-update operations are not designed for sharing, it can corrupt the path of another structure. Conversely, **persistent immutable linked lists** allow multiple versions to share tails safely because no one mutates old nodes.

### 7.3. Stacks and Queues: Must Pushed Elements Be Copied?

This depends on specification and implementation. For example, with Python's `deque`:

```python
from collections import deque

task = {"status": "queued"}
queue = deque()
queue.append(task)

task["status"] = "cancelled"
print(queue[0]["status"])       # cancelled
```

`queue.append(task)` stores a reference to the dictionary; it does not take a snapshot. If the system contract requires the job's state **at enqueue time**, one may need to store an immutable value, a controlled copy, or a separate snapshot.

Stacks, queues, and deques can faithfully preserve **LIFO/FIFO** ordering rules while inner values still change due to external aliases. **Operation-order invariants** do not guarantee element immutability.

### 7.4. Hash Tables: Mutating Values vs. Mutating Keys Are Two Different Things

```python
item = {"stock": 5}
by_sku = {"SKU-01": item}

item["stock"] = 4
print(by_sku["SKU-01"]["stock"])  # 4
```

This is object sharing in dictionary **values**, which is usually valid if the application intentionally shares state. However, **keys** must remain hashable with consistent equality and hash functions while inside the table; mutating attributes that determine hash or equality of a key object can break lookups.

Python dictionaries reject lists directly as keys because lists are unhashable. However, custom classes can define hashes based on mutable fields; when using such objects as keys, design carefully.

### 7.5. Trees, Heaps, and Graphs

**Trees:** a node can be held by a `root` variable and by a `node_by_id` table for fast lookup. Mutating node contents via the table becomes visible through the tree. Mutating a key field used for search order without executing proper tree update operations can break the **search invariant** even while all references remain valid.

**Heaps:** if a heap stores mutable objects and compares by a `priority` field, mutating `priority` from elsewhere does not automatically trigger `sift-up`/`sift-down`. A subsequent extraction of the highest-priority element may return results in the wrong order. Rather than arbitrary mutation, use a priority-update API, or insert a new entry and mark the old entry invalid if the implementation supports it.

**Graphs:** a vertex may be referenced by multiple edges or adjacency lists. Mutating vertex attributes can show up everywhere holding that vertex object. If an edge is represented by **two separate records** in two adjacency lists of an undirected graph, mutating one record does not automatically update the other. One must know whether the specific representation shares an edge object or stores two copies of edge information.

General takeaway: **aliasing is a property of memory representation; an invariant is a logical condition of the structure**. An operation can accurately update a shared object while still breaking invariants of surrounding index tables, trees, or heaps.

## 8. Reference Paths and Cycles

Not every structure has only one path from a root to an object. Graphs can contain multiple paths and **cycles**:

```python
node = []
node.append(node)

print(node[0] is node)  # True
```

The list `node` holds a reference to itself. A recursive traversal algorithm that does not check visited vertices/objects can loop forever or overflow the call stack.

In graph structures, a `visited` set using appropriate **vertex identity or ID** is usually required to avoid revisiting. For objects with mutable contents, also distinguish stable vertex IDs from mutable attribute values.

General deep-copy routines need a mechanism to memoize already-copied objects to avoid infinite recursion and, where supported, preserve relationships where multiple references point to one object.

## 9. Share Data to Save Memory or Copy to Avoid Side Effects?

### 9.1. Benefits of Sharing

- **Fewer copies:** multiple structures hold references to the same object instead of duplicating entire contents.
- **Single source of shared state:** valid updates via one access path are visible from other places.
- **Low-data updates:** modifying a field on a shared object can take only O(1), provided indices or auxiliary structures do not need updates.
- **Building persistent structures:** immutable versions share most unchanged nodes while retaining older versions.

### 9.2. Risks of Sharing

- Functions mutating arguments surprise callers.
- A shallow copy looks like a snapshot yet child elements continue changing.
- Auxiliary organizations like heaps/trees/indices lose invariants when objects are mutated “behind the structure's back.”
- Data crossing an API boundary may be mutated uncontrollably by callers.
- In concurrent code, multiple threads reading/writing shared state can cause **race conditions** without synchronization.

Aliasing itself **does not imply a race condition**: in sequential programs, mutations are observable without concurrency issues. When multiple threads/tasks interleave, examine the language/runtime's consistency and synchronization rules; simply having shared references does not guarantee operations are atomic or observed in the intended order.

## 10. Strategies for Controlling Aliasing

| Strategy | How It Works | Cost / Limitation |
|---|---|---|
| **Ownership rules** | Only one component may mutate the object; others receive read-only references or access through an API. | Requires API discipline or language-level access checks. |
| **Shallow copy** | Separates outer container via `copy()`, slicing, or appropriate container constructors. | Copying `n` references is typically O(n) time/space; child objects remain shared. |
| **Deep copy** | Clones nested parts needing isolation from the source. | Typically costs time and memory proportional to object graph size; limitations on some resources/classes. |
| **Deeply immutable values** | Share only objects whose entire relevant state cannot be mutated. | Updates require creating a new value/version; depending on structure, can cost O(n) or less. |
| **Copy-on-write** | Multiple places share the original, copying only modified parts upon update. | Requires a mechanism to detect/intercept direct writes to shared data; arbitrary shallow copy alone won't suffice. |
| **Persistent structures** | Updates produce a new version sharing old immutable branches. | Update, access, and memory costs depend on structure type; retaining many versions keeps many nodes alive. |
| **Encapsulated update operations** | Mutate only through the structure's methods, updating all indices and preserving invariants simultaneously. | Requires proper API design and error/synchronization handling. |

### 10.1. Example: Updating via New Versions

With data represented as tuples of immutable values, explicitly creating a new version leaves old state untouched:

```python
history_v1 = ("queued", "running")
history_v2 = history_v1 + ("done",)

assert history_v1 == ("queued", "running")
assert history_v2 == ("queued", "running", "done")
```

In this example, concatenating tuples creates a new tuple holding references: time and auxiliary space are both O(n), where `n` is the resulting tuple length. A persistent immutable tree/vector can achieve O(log n) path copying in suitable implementations; do not assume the same for tuples.

### 10.2. Encapsulating Edits to Maintain Multiple Structures

Suppose a task with `id` and `priority` is stored in a lookup table and a heap. A safe design exposes an operation such as:

```text
update_priority(task_id, new_priority):
    1. Locate the exact task via the ID index.
    2. Update the priority entry via the mechanism supported by the heap.
    3. Restore the heap invariant and ID → position index.
    4. Only after completion expose the new state externally.
```

This is **pseudocode describing a contract**, not a runnable Python function. Another implementation might insert a new priority record and mark the old record invalid. The key point is **never allowing direct mutation of ordering keys via an external alias outside the API**.

## 11. Comparing Memory and Update Costs

Let `n` be the number of elements in a flat container, `N` the number of reachable objects, and `E` the number of reference links in the object graph. The following complexities represent common models, not guarantees for every data type:

| Operation | Time | Extra Memory | What Do Other Aliases Observe? |
|---|---:|---:|---|
| Create alias name `b = a` | O(1) | O(1) for reference | Same object; in-place mutation via one name appears via the other. |
| Rebind name `a = new_value` | O(1) for binding, excluding creating `new_value` | O(1) for binding | Other names still point to the old object. |
| Mutate a list element by index | O(1) | O(1) | All aliases of the list see the new element. |
| Shallow copy list `a.copy()` | O(n) | O(n) for new list | Does not share outer list, though child objects may be shared. |
| General graph deep copy | Typically O(N + E), plus object data cost | Proportional to copied portion | Isolated mutable objects can be mutated independently, depending on copy policy. |
| Create new tuple from old by concatenation | O(n) | O(n) | Old tuple unchanged, though mutable child objects if any may still be shared. |
| Prepend to persistent linked list | O(1) | O(1) for new head node | Old tail safely shared if nodes are immutable. |
| Update one node in balanced persistent tree via path copying | O(log n) | O(log n) new nodes | Old version preserved, unchanged branches can be shared. |

Time cost is not the sole criterion. Deep copying isolates state yet increases memory; sharing references saves memory yet demands strict mutation contracts. A sound representation balances performance with invariant correctness.

## 12. Real-World Scenarios

### Scenario A: Order Management Application

`by_id` is a hash table holding order objects; `pending` is a queue holding orders awaiting processing. Both hold references to each order. When a feature sets `status = "cancelled"` via `by_id`, the queue reader can see the cancelled status; however, **the order remains in the queue** unless removed. Design decision: check status when dequeuing, or simultaneously update queue management rules.

### Scenario B: Creating a Draft Work Schedule

A feature uses `copy()` to create a schedule draft consisting of a list of shifts. The new shift list is a different list, yet each shift remains a shared dictionary. Changing a start time in the draft accidentally alters the main schedule. Design decision: copy mutable shifts, represent shifts as immutable values, or apply a dedicated versioning mechanism.

### Scenario C: Graph Algorithms

Two traversal paths reach the same vertex object. If `visited = True` is marked directly on the vertex object, another traversal sharing the graph sees the visited mark and skips vertices that need processing. Design decision: keep a separate `visited` set per run, use stable vertex IDs, or define explicit reset and synchronization rules.

### Scenario D: Leaderboards and Heaps

A player object resides in a hash table by ID and in a heap by score. Mutating score via the hash table makes the new score value appear in the heap yet **does not relocate the object's position in heap order**. Design decision: only modify scores through an API that maintains the heap, or build an index suitable for frequent score updates.

## 13. How to Trace Aliasing Bugs

When a value “changes on its own” in an unexpected place, inspect in sequence:

1. **Identify the actual object that changed.** Record its type and identity within the relevant scope; in Python, use `is` on two suspected reference paths.
2. **Trace paths pointing to the object.** Variable names, list elements, dict values, object fields, linked list `next`, tree nodes, graph edges.
3. **Find in-place mutation operations.** E.g., `append`, `sort`, index assignment, dictionary updates, field edits, changing `next`.
4. **Distinguish rebinding from mutation.** `x = new_list` only changes `x`'s binding; `x[:] = values` mutates the existing list.
5. **Inspect shallow copies.** Ask which child elements remain shared.
6. **Check dependent invariants.** After mutating an object, are heaps, trees, indices, and hash tables still valid?
7. **Fix at the right boundary.** Copy, make data immutable, or enforce updates through a controlled API; add tests covering two shared reference paths.

A simple testing technique is intentionally creating two aliases and performing updates through one path; if the other path's behavior violates the intended contract, the design needs adjustment.

## 14. Self-Check

**Question 1.** Given `a = [1, 2]` and `b = a`. After `a = [3]`, what does `b` contain?

**Answer:** `b` is still `[1, 2]` because `a` was rebound to a new reference, leaving the old list object unmutated.

**Question 2.** With `a = [[1], [2]]`, `b = a[:]`, after `b[0].append(5)`, what is `a`?

**Answer:** `[[1, 5], [2]]` because `b` is a shallow copy; both outer lists retain references to the same first sub-list.

**Question 3.** Why is `[[0] * 3] * 2` not a safe way to create two independent rows in Python?

**Answer:** Both row slots point to the same sub-list. Modifying an element of the first row makes the second row reflect the same change. Use a comprehension to create each row anew.

**Question 4.** An object is referenced in both a hash table and a heap. Why can changing `priority` by directly mutating the object be dangerous?

**Answer:** All aliases see the new value, yet the heap does not automatically re-sort when an object is mutated outside the heap mechanism. The priority order invariant can break.

**Question 5.** Is a tuple containing a dictionary completely immutable?

**Answer:** No. The tuple disallows replacing its elements, yet the referenced dictionary inside can still be mutated. This is the difference between outer-shell immutability and deep immutability.

**Question 6.** Why can two immutable linked lists share the same tail without copying everything?

**Answer:** Because tail nodes cannot be mutated, both versions can point to them while preserving historical values. Prepending a new head node only takes O(1) time and one new node.

**Question 7.** Does sharing an object between two functions imply a data race (*data race*) occurs?

**Answer:** No. Reference sharing only creates the ability to access shared state. A race involves interleaved/concurrent operations lacking proper synchronization; the issue depends on the language's execution model.

## Takeaways

- **Reference aliasing** occurs when multiple names or access paths lead to the **same object**; in-place mutations of a mutable object are observable from all aliases.
- **Reference rebinding** changes one pointer path; **mutation** alters the state of the shared object.
- **Shallow copies** separate the outer container while usually retaining references to child objects; **deep copies** require considering copy policies and object-graph costs.
- In hash tables, heaps, trees, and graphs, **updating a shared object does not automatically guarantee the invariants of surrounding indices and structures**.
- Sharing saves memory; copies, immutability, ownership, and controlled API updates manage side effects. Always evaluate **correctness**, **time complexity**, and **memory** according to the problem's needs.
