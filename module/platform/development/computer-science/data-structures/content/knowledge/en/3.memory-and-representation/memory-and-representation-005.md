# Copying Data vs. Sharing the Same Storage

In a program manipulating data structures, two variables can **look at the same object** or **point to separately copied objects**. These two choices often yield identical initial values, yet can produce completely different behavior when data mutates. For example, an undo history storing a reference to the current state will fail to preserve the old state if the application continues mutating that object.

In the **Memory and Representation** chapter of the data structures course, this is foundational for understanding arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs: do they store **values**, **references**, or **shared nodes**? Does mutating one place affect another? And to obtain an independent copy, how much time and memory cost must be paid?

After this lesson, you can distinguish **reference assignment**, **shallow copy**, **deep copy**, **shared-memory views**, and **immutable structural sharing**; recognize bugs caused by sharing mutable data (*mutable aliasing*); and weigh costs when choosing a storage approach.

## 1. Distinguishing Objects, Values, and References

Consider this Python example:

```python
a = [10, 20]
b = a
c = a.copy()

assert a == b == c       # The lists contain the same values.
assert a is b            # a and b reference the EXACT SAME object.
assert a is not c        # c is a different list object.

b.append(30)
assert a == [10, 20, 30]
assert c == [10, 20]
```

In Python, the statement `b = a` **binds the name `b` to reference the object that `a` currently references**; it does not copy the list. By contrast, `a.copy()` creates a new list containing the initial elements. Because the elements here are integers, the example does not yet expose the risk of sharing mutable child objects.

| Concept | Question | In the Example |
|---|---|---|
| **Value / Content** | Do two objects have the same observable information? | `a == c` is `True` before `a` is mutated. |
| **Object Identity** (*identity*) | Do two names reference the exact same object? | `a is b` is `True`, `a is c` is `False`. |
| **Reference** (*reference*) | How do we access an existing object? | `a` and `b` both lead to one list. |
| **Copy** (*copy*) | Is an additional object created holding corresponding data? | `c = a.copy()` creates a new outer list. |

In Python, use `==` to check equality by value semantics and `is` to check object identity; do not use `is` to compare two numbers or two strings by value. The `id()` function can help observe identity while debugging, though the integer it returns is not a language-guaranteed memory address across all environments.

### Reference Diagram

```mermaid
flowchart LR
    A["Name a"] --> L1["List X: [10, 20]"]
    B["Name b"] --> L1
    C["Name c"] --> L2["List Y: [10, 20]"]
```

Arrows indicate **reference relationships**, not necessarily corresponding to raw pointers in every language or runtime. Even though lists X and Y initially share identical contents, they have distinct identities.

## 2. Mutating an Object vs. Rebinding a Variable

The following two operations are easily confused:

- **In-place mutation (*mutation*)**: modifying the state of an object currently being shared, e.g., `append`, index assignment, or modifying an attribute on a mutable object.
- **Name rebinding (*rebinding*)**: pointing a variable to a different object; other names do not automatically follow along.

```python
original = [1, 2]
alias = original

alias[0] = 99             # Mutates the shared object.
assert original == [99, 2]

alias = [7, 8]            # Rebinds alias to a different list.
assert original == [99, 2]
assert alias == [7, 8]
assert alias is not original
```

For **immutable** (*immutable*) objects, such as `int`, `str`, and `tuple` in Python, you cannot directly modify the object itself via normal operations. Expressions that look like value modification typically create or select another object and rebind the variable:

```python
text = "data"
other = text

text += "-structures"    # str is immutable: name text is bound to the resulting string.
assert other == "data"
assert text == "data-structures"
```

**Outer immutability does not imply deep immutability.** A tuple does not support reassigning a tuple slot, yet it can contain a mutable list:

```python
item = ([1, 2], "label")
item[0].append(3)
assert item == ([1, 2, 3], "label")
```

Therefore, before deciding to share an object, ask: **can this object and the child objects accessed by users be mutated?**

## 3. Three Operations: Sharing, Shallow Copy, Deep Copy

### 3.1. Sharing Objects (Aliasing)

```python
scores = {"An": 8}
shared = scores
shared["An"] = 9

assert scores["An"] == 9
assert shared is scores
```

Both names reference the same dictionary. Assigning a new name typically costs **O(1)** time and adds only one reference, **O(1)** auxiliary memory; it does not duplicate the entire dictionary. In return, anyone permitted to mutate the dictionary can alter the results observed by other users.

### 3.2. Shallow Copy (*Shallow Copy*)

A shallow copy creates a new **outer container**, while inner elements still reference the old objects. In Python, `list.copy()`, `list(a)`, `a[:]`, `dict.copy()`, and `copy.copy()` typically produce shallow copies of the respective containers.

```python
matrix = [[1, 2], [3, 4]]
shallow = matrix.copy()

assert shallow is not matrix
assert shallow[0] is matrix[0]   # Sub-lists remain shared.

shallow.append([5, 6])
assert len(matrix) == 2          # Outer container changes are independent.

shallow[0][0] = 99
assert matrix[0][0] == 99        # But child elements are affected.
```

```mermaid
flowchart TB
    O["matrix: outer list A"] --> X["Sub-list X: [1, 2]"]
    O --> Y["Sub-list Y: [3, 4]"]
    P["shallow: outer list B"] --> X
    P --> Y
```

After a shallow copy, A and B are two separate containers; X and Y remain the exact same child objects. Mutating X through B causes A to also see X changed.

### 3.3. Deep Copy (*Deep Copy*)

A deep copy attempts to **recursively copy inner objects** to isolate mutable parts. In Python, use `copy.deepcopy`:

```python
from copy import deepcopy

matrix = [[1, 2], [3, 4]]
deep = deepcopy(matrix)

assert deep is not matrix
assert deep[0] is not matrix[0]

deep[0][0] = 99
assert matrix[0][0] == 1
assert deep[0][0] == 99
```

However, “deep copy” does not mean every byte or every object must be unconditionally duplicated. In Python, immutable objects may be reused; some external-process resources like files, sockets, connections, or custom objects cannot or should not be copied in the usual way. Programmer-defined classes can specify custom copy behavior; one must read the specific data type's contract.

| Operation | Outer Container | Mutable Child Objects | Changes Visible in Original? |
|---|---|---|---|
| `b = a` | **Exact same** object | Shared | Yes, when mutated at any level of the same object. |
| `b = a.copy()` for list/dict | **New** outer object | Usually still shared | No when mutating only the outer container; **yes** if mutating shared child objects. |
| `b = deepcopy(a)` | **New** outer object | Usually recursively copies mutable parts | Usually no across isolated child objects; depends on types and copy rules. |

### Note: Deep Copy Must Handle Reference Graphs, Not Just Trees

Nested data can contain **repeated references** or **cycles**:

```python
from copy import deepcopy

node = []
node.append(node)              # Self-referencing list.
clone = deepcopy(node)

assert clone is not node
assert clone[0] is clone       # The cycle is preserved in the copy.
```

A proper deep copy implementation must track visited objects, typically via a mapping table **original object → copied object**. This avoids infinite loops on cycles and preserves the fact that two references pointed to the same object in the original. Python's `copy.deepcopy` uses such a memoization mechanism; writing a naive recursive copy function easily breaks on cyclic graphs.

## 4. Memory-Sharing “Views” and Physical Copies

Some APIs allow creating a **view** over existing memory without copying elements. A view can have its own bounds, indices, or shape while still accessing **shared storage**.

In Python, `memoryview` over a `bytearray` is a standard library example:

```python
buffer = bytearray(b"abcd")
view = memoryview(buffer)[1:3]  # View into two bytes at positions 1, 2.

view[0] = ord("X")
assert buffer == bytearray(b"aXcd")

snapshot = bytes(view)         # Creates new immutable bytes from the two current bytes.
buffer[2] = ord("Y")

assert bytes(view) == b"XY"    # View sees the new data.
assert snapshot == b"Xc"       # Copy retains the old data.
```

With the NumPy library (if used by an application), many *basic slicing* operations create views sharing memory, whereas *advanced indexing* typically creates a copy; `array.copy()` explicitly requests new data. Because rules vary across libraries and operations, consult documentation or use memory-sharing inspection APIs (such as `numpy.shares_memory`), rather than concluding every slicing expression returns a view.

**Crucial distinction:** slicing `a[1:3]` on a **Python list** creates a new outer list, not a view of the list; however, if elements are mutable objects, element references are still shared. With `memoryview`, the underlying byte data is genuinely shared. While a view holds `bytearray`'s memory, certain operations that resize `bytearray` may be blocked with `BufferError` to prevent invalidating the view.

### Validity of Underlying Storage

In languages permitting references, pointers, or views tied to manually managed memory lifetimes, one must ensure **the original memory remains alive** and is not reallocated in a way that invalidates the view. For instance, in C++, operations changing `std::vector` capacity can invalidate iterators, references, and views pointing to old elements. Memory-managed languages like Python avoid many common “dangling pointer” cases, yet still have specific rules around retaining memory, locking sizes, and synchronizing access.

## 5. Time and Space Costs: When Are They Paid?

Suppose the original structure has `n` direct references and a total of `K` objects/data fields to traverse during a deep copy.

| Approach | Cost to Create New Instance (Typical Model) | Additional New Memory | Characteristics |
|---|---|---|---|
| **Assign another reference** | O(1) | O(1) for the new reference | Fast and frugal, yet shares all mutable mutations. |
| **Shallow copy of `n`-element list** | Θ(n) | Θ(n) reference slots, **no** child cloning | Isolates add/remove operations at the outer layer. |
| **Shallow copy of `n`-entry dict** | O(n) typical | O(n) for new entry table; keys/values typically shared | Must consider implementation details and table sizing. |
| **Deep copy of object graph** | Usually O(K) if each field/edge visited constant times | O(K) if copied portion has size K; plus stack and memo table | Can be expensive; K depends on entire underlying object graph, not just `n`. |
| **Memory view** | Usually O(1) to create view descriptor | Usually O(1) metadata | Mutating through view can mutate original region; complex views depend on API. |
| **Copy-on-write** | Usually O(1) to create shared handle | O(1) before writing | First write needing separation may copy O(n) data. |
| **Immutable structure sharing branches** | Depends on update path, e.g. O(log n) for balanced tree | Allocates new nodes along update path, e.g. O(log n) | Preserves old versions by sharing unchanged branches. |

These complexities are **generalized models**, not guarantees for every library. With deep copy, a custom copy method can perform extra work; hashing, comparisons, allocations, and external objects can alter costs. Auxiliary space must clarify **whether the result object is counted**: the table here **counts newly allocated storage** in additional memory.

RAM savings from sharing depend on **the number of genuinely unique objects stored**, plus reference management overhead, metadata, fragmentation, and reclaimability. One cannot simply conclude that two variables pointing to one list use “exactly half the memory.”

### Amortized Latency and Unexpected Costs

- **Dynamic arrays** may grow capacity on `append`: many O(1) appends, while one expansion moves/copies O(n) **element references**. This does not necessarily deep-copy the elements.
- **Hash tables** redistribute entries upon resizing; new hash slots must be processed, without implicitly deep-copying keys and values.
- **Copy-on-write** can defer costs to the first write; one must know the copy granularity: whole buffer, memory pages, or only nodes on an update path.
- **Deep copy** pays costs immediately upon creation, even for data never subsequently modified; the benefit is avoiding unintended shared interactions.

## 6. Impact on Data Structures in the Course

### Arrays, Stacks, and Queues

In Python, a `list` can store **references to objects**. Copying the list creates a new reference container, without necessarily copying each referenced object.

```python
events = [{"name": "click", "count": 1}]
stack_snapshot = events.copy()  # Shallow copy of the container.

events.append({"name": "hover", "count": 1})
assert len(stack_snapshot) == 1

events[0]["count"] = 2
assert stack_snapshot[0]["count"] == 2  # Event object is shared.
```

If each element is a genuinely immutable record, sharing element references saves memory while remaining safe against content mutation. If elements are mutable, a shallow snapshot only protects the **outer container shape**, not internal state. The same holds for queues: cloning the queue container does not automatically isolate mutable jobs inside.

### Linked Lists and Tail Sharing

With **immutable nodes**, two linked lists can have different head nodes while sharing a common tail:

```mermaid
flowchart LR
    A["Head A: 1"] --> C["Shared node: 3"]
    B["Head B: 2"] --> C
    C --> D["Shared node: 4"]
    D --> N["None"]
```

A new list can be created by prepending **one head node** pointing to the old list: typically O(1) time and O(1) new memory, while versions share the entire tail. This is an example of **structural sharing** in persistent data structures (*persistent data structures*).

Conversely, if nodes are allowed to mutate `next` or `value`, modifying a shared node affects both lists. For safe sharing, nodes exposed across multiple versions must usually be treated as **immutable**, and “modifying” operations must allocate new nodes along the modified path.

### Trees, Heaps, and Hash Tables

- **Immutable trees:** updating a leaf can allocate new nodes along the root-to-leaf path while keeping remaining subtrees intact. For a balanced tree of height O(log n), an update may need only O(log n) new nodes instead of copying the whole O(n) tree. Rebalancing can add a few operations/nodes by design.
- **Binary heap using a mutable array:** shallow-copying the element array makes the array structure (element slots) independent; however, if elements are mutable objects, child objects can still be shared. Changing an object's priority key outside the heap API can break the **heap invariant** without re-sifting.
- **Hash map:** a shallow copy gets its own entry table; if values are lists/dictionaries, they typically remain shared. In particular, **never mutate attributes used for hashing or key equality** while a key resides in a hash table, as doing so can break lookup assumptions.

### Graphs: Copying Nodes and Edges Must Preserve Relationships

A graph can have cycles and multiple edges pointing to the same vertex. Copying is not merely creating new vertex records: edges must be rebuilt so copied vertices point to the corresponding **copied counterparts**, while preserving cases where multiple edges point to the same vertex.

With an adjacency list representation like `dict[int, list[int]]`, copying each neighbor list isolates the entire mutable structure across both levels when vertex IDs are immutable integers:

```python
adjacency = {
    1: [2, 3],
    2: [1],
    3: [1],
}

shallow = adjacency.copy()
shallow[1].append(4)
assert adjacency[1] == [2, 3, 4]  # Adjacency list is still shared.

independent = {u: neighbors.copy()
               for u, neighbors in adjacency.items()}
independent[1].append(5)
assert adjacency[1] == [2, 3, 4]  # This time neighbor lists are also separated.
```

In this example, building `independent` visits every vertex and every adjacency entry, typically taking **O(V + E)** time and new memory. If neighbors are **mutable vertex objects**, full isolation still requires copying and rewiring the entire object graph, not just copying lists.

## 7. Practical Scenario: Snapshots for Undo

Suppose an application maintains state:

```python
state = {
    "players": [
        {"name": "Lan", "score": 0},
        {"name": "Minh", "score": 0},
    ]
}
```

If saving `history.append(state)`, history only holds a **reference** to `state`. If saving `history.append(state.copy())`, the outer dictionary is new, yet the `players` list and each player dictionary remain shared.

```python
history = []
history.append(state.copy())

state["players"][0]["score"] = 10

assert history[0]["players"][0]["score"] == 10
# This is a logic bug if history must preserve score == 0.
```

A clear option for small, copyable data is a **deep snapshot before editing**:

```python
from copy import deepcopy

state = {
    "players": [
        {"name": "Lan", "score": 0},
        {"name": "Minh", "score": 0},
    ]
}
history = [deepcopy(state)]

state["players"][0]["score"] = 10

assert history[0]["players"][0]["score"] == 0
assert state["players"][0]["score"] == 10
```

In exchange, each deep snapshot may traverse and reallocate many objects. For `m` snapshots of state size `n`, full copying can cost **O(mn)** memory and snapshot construction time, assuming each state has size Θ(n). For large applications, consider:

- **Reversible operation log:** record operations and info needed to undo, instead of snapshotting entire state.
- **Immutable structures with structural sharing:** new versions allocate only affected nodes; old versions remain readable.
- **Controlled copy-on-write:** share data until modification is needed; separation cost depends on written regions.

These solutions require deliberate design to maintain **invariants** and prevent accidental mutation of shared data.

## 8. Choosing Sharing or Copying by API Contract

Before letting a function return or accept a mutable structure, clarify **ownership** (*ownership*) and **mutation permissions**:

| Question | If Sharing Is Desired | If Isolation Is Desired |
|---|---|---|
| May a function mutate its input? | State clearly that the function mutates in place. | Avoid mutation or create a copy before mutating. |
| Does the return value expose internal storage? | Provide a view/read-only interface with a clear contract. | Return a copy at the appropriate data depth. |
| Does the data have mutable sub-elements? | Guarantee immutability/no mutation, or manage synchronization. | Copy down to the **exact level** needing isolation, or use immutable objects. |
| Are multiple concurrent versions needed? | Structural sharing on immutable structures. | Deep copy if data is small and independent snapshots are needed. |
| Which operations are latency-sensitive? | Consider deferred cost of copy-on-write. | Pay copy cost ahead of access time, if appropriate. |

### Example: Preventing Exposure of Internal State

```python
class TaskStore:
    def __init__(self) -> None:
        self._tasks: list[dict[str, object]] = []

    def add(self, task: dict[str, object]) -> None:
        from copy import deepcopy
        self._tasks.append(deepcopy(task))

    def snapshot(self) -> list[dict[str, object]]:
        from copy import deepcopy
        return deepcopy(self._tasks)
```

`TaskStore` here proactively **copies on input and on output** to prevent callers from directly mutating stored dictionaries. This is an easy-to-understand choice, though it carries a cost. In real systems, specify which value types are accepted: `deepcopy` may be unsuitable for external resources, objects with custom copy rules, or massive object graphs.

When copy costs are too high, APIs can return read-only views, immutable objects, summary values (containing only needed fields), or controlled update operations. **No single strategy fits all cases.**

### Shared Data and Concurrency

When two threads or tasks can concurrently update the same object, aliasing also creates risks of **race conditions** or inconsistent intermediate states, depending on language and execution model. Sharing **genuinely immutable data** simplifies read access; sharing mutable data requires synchronization mechanisms, isolated write regions, or clear ownership handoff models. Copying before processing is another way to reduce shared state, though one must verify whether the **snapshot is captured consistently** while other tasks are writing.

## 9. Process for Diagnosing Data-Sharing Bugs

When a change “unexpectedly propagates elsewhere,” trace these steps:

1. **Identify the mutated object:** which variable names are merely aliases, and which hold copies? In Python, check identity with `is` at each nesting level.
2. **Check mutation vs. rebinding:** `append`, element assignment, and attribute edits affect the object; `x = new_value` only rebinds `x`.
3. **Determine copy depth:** does the outer container copy still reference shared dictionaries, lists, or nodes?
4. **Read view and memory-lifetime contracts:** does data share a buffer, get reallocated, or get mutated via another access path?
5. **Choose an appropriate isolation boundary:** copy specific sub-lists, deep-copy the whole structure, switch to immutable types, or route updates through a controlled API.
6. **Evaluate costs and test edge cases:** large data, multiple references to one node, cycles, concurrent writes, or mutating keys tied to structural invariants.

### Common Misconceptions

- **“`b = a` creates a copy.”** In Python, when `a` references a list/dict, the statement only assigns the same reference.
- **“`a.copy()` is safe for all nested data.”** Shallow copy does not separate mutable child objects.
- **“Deep copy always duplicates files, sockets, OS locks...”** Many off-heap resources have special semantics; they require dedicated copying contracts.
- **“Copying makes programs faster because nothing is shared.”** Copying takes time and memory; its primary benefit is state isolation or optimizing specific usage patterns.
- **“Sharing an object means only one place has access.”** Many aliases can exist; observation and mutation scopes must be specified.
- **“A view is the same as a sliced list.”** Python list slicing creates a new container; `memoryview` or many NumPy slicing operations can share underlying data.
- **“Making the outer object immutable is enough.”** Mutable child objects can still cause observable state to change.
- **“Dynamic array reallocation deep-copies all elements.”** Typically an array of references moves/copies the references, without recursively duplicating every object.
- **“Sharing structures with mutable nodes is always safe.”** Requires rules prohibiting mutating shared nodes, or update designs that allocate new nodes only.

## 10. Self-Check

**Question 1.** After the following snippet, what are the contents of `a`, `b`, and `c`? Why?

```python
a = [[1], [2]]
b = a
c = a.copy()
b[0].append(3)
c.append([4])
```

**Question 2.** Why is `snapshot = state.copy()` insufficient to preserve `state = {"items": [{"id": 1, "count": 0}]}` before `state["items"][0]["count"] += 1`?

**Question 3.** When creating 100 versions of an immutable linked list, each prepending one element onto the previous version, why can structural sharing save memory compared to deep-copying every version?

**Question 4.** A buffer has a shared view. One function mutates bytes through the view; another reads the original buffer. What must be specified in the API? How do the cost of creating a view and copying `n` bytes differ?

**Question 5.** A graph contains a cycle `A → B → A` and two edges pointing to B. Why must a deep copy algorithm remember already-copied objects?

**Question 6.** A binary heap contains mutable `Job` objects compared by their `priority` field. External code mutates `job.priority` without calling the heap's update API. What is the risk, and how does reference sharing contribute?

### Reference Answers

1. `a` and `b` are both `[[1, 3], [2]]`; `c` is `[[1, 3], [2], [4]]`. `b` shares the container with `a`. `c` has a new outer container yet still shares the `[1, 3]` sub-list.
2. `copy()` only separates the outer dictionary; the `items` list and item dictionary remain shared. Modifying `count` appears in the snapshot too. Mutable data must be copied deeply enough, e.g., `deepcopy`.
3. Prepending a new head node can point to the existing **immutable tail** at O(1) cost per addition; copying entire versions duplicates many old nodes. Across 100 versions derived from a list of length `n`, tail sharing avoids creating roughly 100 times `n` base nodes.
4. The API must specify that the view shares storage and whether writes are allowed or read-only, while managing buffer lifetime and access synchronization if applicable. Creating a view is typically O(1) metadata; copying `n` bytes is typically Θ(n) time and Θ(n) new memory.
5. Without an original → copy mapping table, the algorithm can loop infinitely along the cycle and create multiple distinct copies for the same vertex B. Memoization preserves exact connectivity and sharing.
6. The **heap invariant** can be broken because the element's position has not been re-sifted according to the new priority key. When the heap and external code share references to a mutable `Job`, mutating outside the heap alters the value the heap compares on. Use immutable keys, route updates through the API, or update and restore heap order properly.

## Takeaways

**Reference assignment** is cheap yet shares state; **shallow copy** only separates the outer container; **deep copy** separates multiple layers of mutable objects at higher cost; **views** share underlying storage; **structural sharing** allows multiple immutable data versions to share unchanged nodes. To choose correctly, clarify **who owns the data, who may mutate it, which parts must be isolated, and what time/memory costs are acceptable**.
