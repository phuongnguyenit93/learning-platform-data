# Static, Dynamic, Mutable, and Immutable Structures

In the **Data Structures (COMPUTER_SCIENCE_DATA_STRUCTURES)** module, choosing among arrays, linked lists, stacks, queues, hash tables, trees, heaps, or graphs does not depend only on search or insertion/deletion operations. Two other foundational questions directly shape design: **how the size of a structure can change** and **whether an already-created state can be modified in place**.

This lesson distinguishes four concepts that are often mixed up: *static*, *dynamic*, *mutable*, and *immutable*. From there, we analyze data *invariants*, time/memory costs, and scenarios for choosing the right structure.

## 1. Two Independent Axes of Classification

### 1.1. Static vs. Dynamic: Ability to Change Scale

- **Fixed-size structure (statically sized):** the number of element slots or maximum capacity of an object is determined when the object is created and does not grow automatically. To hold more, you usually must allocate another storage region or object.
- **Dynamic structure:** the number of elements can grow or shrink while the program runs. The structure can allocate/free nodes, or replace an older storage buffer with a larger one when needed.

For example, an array declared `int a[8]` in C has eight slots; even if you change individual slot values, it still has a fixed length. A linked list can add new nodes without moving existing nodes. A *dynamic array* like Python's `list` can grow in length, though when its internal buffer runs out of capacity, it may have to reallocate and copy references.

**Important distinction:** “static/dynamic” carries multiple meanings depending on context. *Static allocation* and *dynamic allocation* refer to how memory is allocated; *static array* and *dynamic array* usually refer to whether size can change. A fixed-length array can still be allocated on *heap memory*. Do not infer that “allocated on the heap” automatically means the structure is resizable; **heap memory** is also a different concept from a **heap** — the data structure used in priority queues.

### 1.2. Mutable vs. Immutable: Is the Old State Modified?

- **Mutable:** an object can be modified *in place*, such as reassigning an element, adding, or removing elements. Other references pointing to the same object will observe the changes.
- **Immutable:** after creation, the state is treated as unchanging. An “update” operation must create a **new version/value**, while the old version stays intact.

For example, Python's list `[1, 2]` supports `append(3)`; the tuple `(1, 2)` cannot reassign `tuple[0]`. However, a tuple containing a list can still show changes inside the nested list: **outer-shell** immutability does not guarantee *deep* immutability across the entire object graph.

**Static does not mean immutable; dynamic does not mean mutable.** A fixed-size array can still have its elements modified. Conversely, an immutable linked list can produce a longer version by prepending a new node pointing to the old tail.

### 1.3. Four-Case Matrix

| Structure scale | Mutable | Immutable |
|---|---|---|
| **Fixed** | `int a[8]` array in C: always eight slots, yet each slot's value can change. | Python tuple of immutable values: each tuple keeps its element count and references unchanged. |
| **Resizable** | Python `list`, Java `ArrayList`, linked list, or hash table with add/remove APIs. | Persistent linked list, immutable vector: creates versions with different element counts while keeping old versions. |

The “dynamic” quality in the immutable column describes the **lengths of versions across a sequence of operations**. Each individual immutable version does not change length after creation.

## 2. Size, Capacity, and Structural Invariants

Two measurements are very easy to confuse in array-based structures:

- **`size` / `length`:** the number of elements currently in use.
- **`capacity`:** the number of slots available immediately without reallocating the buffer.

A dynamic array typically maintains the invariant:

```text
0 <= size <= capacity
Positions [0, size) hold valid elements.
Region [size, capacity) does not belong to the logical sequence.
```

Example assuming a buffer with `capacity = 4` and `size = 3`:

```text
Index:     0     1     2     3
Buffer:  [ A ] [ B ] [ C ] [ - ]
           \___________/
            3 logical elements
```

Adding `D` simply uses the empty slot. When adding `E`, if the buffer is full, the structure must request a new buffer (e.g., capacity 8), copy the four elements, and write `E`. This is an illustrative model; **the exact capacity growth rate depends on the implementation and language**, not every `list` doubles.

If capacity grows by a factor greater than 1, the copying cost of occasional expansions is spread across many `append` calls, giving **O(1) amortized** complexity per append at the end. Yet a single call that hits an expansion can still cost **O(n)**. Conversely, inserting at the front of a dynamic array usually shifts around `n` elements, so it takes O(n) even when empty slots remain.

In a singly linked list, each node holds data and a `next` reference. Prepending at the head can be O(1) without shifting other nodes, whereas finding the `i`-th element requires following links from the head, typically O(n). This is a classic example of trading off extensibility and random access.

## 3. Mutability, Shared References, and Copies

Consider this Python snippet:

```python
items = ["A", "B"]
alias = items           # Both names point to the same list.

items[0] = "X"
items.append("C")

print(alias)            # ['X', 'B', 'C']
print(alias is items)   # True
```

Modifying `items` causes `alias` to see the new data. This is very useful when multiple components intentionally share one state; however, if code assumes `alias` is a “snapshot from an earlier point in time”, bugs can be hard to catch.

Copying the list is another option:

```python
items = [["A"], ["B"]]
snapshot = items.copy()      # Copies only the outer list.

items.append(["C"])
print(len(snapshot))         # 2: outer-level append does not affect it.

items[0].append("X")
print(snapshot[0])           # ['A', 'X']: nested object is still shared.
```

`list.copy()` creates only a **shallow copy**. If you want the old state never to be altered indirectly, inspect each nested element and choose controlled deep copying or use immutable values at every necessary level.

The same task with an immutable tuple of strings:

```python
before = ("A", "B")
after = before + ("C",)      # Creates a new tuple.

print(before)                # ('A', 'B')
print(after)                 # ('A', 'B', 'C')
print(before is after)       # False
```

`before` can still be kept as the pre-operation state. However, concatenating onto an `n`-element tuple typically allocates and copies around `n` references: **O(n) time and O(n) new memory**. “Immutable” does not automatically guarantee cheaper or faster.

Note also: assigning a different name (`x = new_value`) is **rebinding a variable/reference**, not mutating the internal state of the old object. Similarly, `const` in JavaScript prevents rebinding the *binding* but does not automatically make the referenced array or object immutable.

## 4. Persistent Immutable Structures and Structural Sharing

If all data were copied on every edit, large immutable structures would waste time and memory. Another organization is a **persistent data structure**: after an update, both the old and new versions remain usable, and unchanged parts can use **structural sharing**.

Example of an immutable singly linked list:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Node:
    value: str
    next: "Node | None" = None

old = Node("B", Node("C"))
new = Node("A", old)      # A -> B -> C; old remains B -> C.

assert old.value == "B"
assert new.next is old    # Both versions share the entire old tail.
```

In this example, prepending to the new list takes **O(1) time and O(1) extra memory**, since only one node is created. No old node is modified. When replacing a node deep inside a singly linked list, you typically must recreate the path leading to that node, costing O(k) if the node is at position `k` from the head.

The same idea applies to some balanced trees, persistent vectors, and trie-based hash maps: the new version copies the nodes along the update path while sharing the remaining branches. In a **balanced tree** of height O(log n), an update may require O(log n) new nodes instead of copying all `n` elements. Exact cost depends on the structure, operation, and implementation.

Distinguish two adjectives:

- **Immutable:** a version's state is not modified in place.
- **Persistent:** earlier versions remain accessible after creating a new version, usually using structural sharing for efficiency.

A tuple is immutable, yet concatenating two tuples in Python does not automatically provide structural sharing like the persistent linked list above.

## 5. Comparing Complexity and Memory Cost

The table below assumes standard implementations, where `n` is the current number of elements. O(1) or O(log n) values for update operations are stated alongside their corresponding conditions.

| Structure and operation | Time | Extra memory per operation | Notes |
|---|---:|---:|---|
| Fixed array: read/write element at valid index | O(1) | O(1) | Does not auto-grow slots; writing at index applies only if mutable. |
| Mutable dynamic array: read by index | O(1) | O(1) | Contiguous buffer supports random access. |
| Mutable dynamic array: append at end | O(1) amortized; O(n) on resize | O(1) normally; O(n) during resize | May keep capacity larger than size to avoid constant reallocation. |
| Mutable dynamic array: insert/delete at front or middle | O(n) | O(1) auxiliary when not resizing | Must shift many elements. |
| Mutable singly linked list: insert/delete at head | O(1) | O(1) on insert, excluding allocator overhead | Access by index is O(n). |
| Flat immutable tuple: create new version by concat/replace one slot | O(n) | O(n) | Allocates new storage for references. |
| Persistent singly linked list: prepend at head | O(1) | O(1) | Shares old tail; keeping old versions long-term retains referenced nodes in memory. |
| Persistent balanced search tree: update by key | O(log n) | O(log n) | Assumes balanced tree and path copying; actual cost depends on implementation. |

From the table, we cannot conclude “dynamic is always better than static” or “immutable is always slower than mutable”. Access patterns, insertions/deletions, historical snapshots, data layout, and update frequency determine which structure fits.

### 5.1. Costs Outside Big-O

- **Memory locality:** array elements usually sit close together in memory, utilizing CPU cache well; linked list nodes can be scattered and require extra pointers.
- **Fragmentation and allocation:** allocating many small nodes or many new versions adds allocator and garbage-collector overhead (if present).
- **Slack capacity:** dynamic arrays may retain `capacity - size` unused slots to make appending faster.
- **Retained references:** persistent structures share nodes efficiently, yet holding onto many old versions also prevents freeing nodes they still reference.
- **Predictability:** a fixed buffer usually provides clear capacity bounds; a dynamic array can incur an expensive reallocation latency spike on a specific operation.
- **Concurrency:** immutable objects prevent bugs caused by multiple threads mutating the same object, though they do not by themselves solve synchronization when multiple threads decide which new version is the current one.

## 6. Data Invariant Is Not Object Immutability

In English, “invariant” and “immutable” address two different things (and in Vietnamese they share similar wording, which makes them easy to confuse):

- **Invariant:** a condition that must hold at specific points of an algorithm, typically before and after every public operation.
- **Immutability:** an object's state does not change after creation.

A **mutable** structure can and must maintain **invariants**. For example, in a queue implemented with a circular array of capacity `C`, the invariant can be `0 <= size <= C` and the next insertion slot is given by `(head + size) % C`. The `enqueue` operation mutates `size` and stored elements, yet must leave those conditions true upon completion.

Some common invariants when studying data structures:

| Structure | Example invariant to preserve |
|---|---|
| Dynamic array | `0 <= size <= capacity`; active slots lie within valid bounds. |
| Singly linked list | `head` pointer leads to the proper chain of nodes, and the last node has `next = None` if not using a sentinel/circular layout. |
| Stack | `pop` retrieves the most recently pushed element among those not yet removed (LIFO). |
| Queue | `dequeue` retrieves the earliest enqueued remaining element (FIFO). |
| Hash table | Keys are looked up at the slot or collision chain matching the hash rule and collision-resolution strategy. |
| Binary search tree | Every key in the left subtree is smaller than the node and every key in the right subtree is larger, with a clearly defined duplicate-key policy. |
| Binary min-heap | Parent value is no greater than each child's value; tree satisfies near-completeness when represented as an array. |
| Graph | Edge storage must align with directed vs. undirected choice; if storing undirected edges in two adjacency lists, edge `u—v` appears from both sides. |

A mutable API operation may go through intermediate steps where an invariant temporarily does not hold; what is essential is restoring the invariant before returning control to the caller, or using synchronization when the object is shared concurrently.

## 7. Choosing Organization Through Practical Problems

### 7.1. Buffer of the Last 60 Sensor Readings

The system only needs at most the 60 most recent samples. A **fixed-capacity, mutable circular buffer** usually fits well: overwrite the oldest slot when full, O(1) update time, clear memory bound. You do not necessarily want a dynamic list growing indefinitely over time.

### 7.2. Service Request Queue

The number of pending requests fluctuates with traffic. A **dynamic, mutable queue** can append at the back and remove from the front efficiently, e.g., implemented with a deque or a linked list with head/tail pointers. Picking a dynamic array and deleting the front element by shifting the whole sequence can cause O(n) per removal.

If the system needs to cap queued work for load control, a **fixed-capacity queue** can also be the right design; when full, it must have a clear policy to reject, wait, or drop items.

### 7.3. Undo in an Editor

Each edit needs to preserve older versions for `undo`/`redo`. A **persistent immutable structure** fits when versions share most of their content: editing a branch creates new nodes along the path while reusing the rest. If using only mutable arrays, you must record an operation log or create separate copies to preserve old states. Storing full snapshots every time can cost O(n) memory per version.

### 7.4. Frequently Changing Relationship Graph

An application frequently adding/removing vertices and edges can use a **mutable adjacency list** for fast edits and minimal copying. If the system must process multiple consistent snapshots in parallel at different timestamps, an immutable graph or snapshot/versioning mechanism may be more appropriate; in return, evaluate version maintenance and memory reclamation costs.

### 7.5. Read-Heavy, Rarely Updated Lookup Table

A lookup table built once and serving millions of reads can use an **immutable** representation so callers cannot accidentally mutate shared data. Whether to store it contiguously, in a hash table, or in a tree is then chosen from operations: index access, key lookup, ordered traversal, or range queries. “Immutability” is a decision about state, not a substitute for choosing the lookup structure.

## 8. Decision-Making Process

When facing a new problem, answer in order:

1. **Is an element-count bound known?** If the bound is fixed and small, check fixed-buffer options first. If element count varies or is unbounded, consider dynamic structures.
2. **Index access or where do insertions/deletions happen?** Arrays are usually good for random access; linked lists are good for certain pointer updates when positions are known; queues, stacks, heaps, hash tables, trees, and graphs address different query patterns.
3. **Do old versions need to be kept?** If undo, state diffing, snapshot sharing, or controllable concurrency is needed, consider immutable/persistent organization.
4. **Who holds references to the data?** If multiple components hold references to a mutable object, clearly define mutation ownership, copying mechanisms, and synchronization.
5. **Which cost matters most?** Compare average time, worst-case time, auxiliary memory, reallocation latency spikes, cache utilization, and codebase complexity.
6. **Which invariants must be preserved?** Write down conditions on `size`, links, ordering, keys, trees, or edges before implementing operations that modify the structure.

Do not use labels like “static”, “dynamic”, “mutable”, or “immutable” as answers in place of measurement. They are two classification axes that help narrow choices, while correctness and performance depend on actual operations.

## 9. Self-Check

**Question 1.** A 100-slot array is created at runtime and values at each slot can be reassigned. Is it necessarily a dynamic structure?

**Answer:** No. If its length is always 100 slots, it is fixed in size even though allocated at runtime; reassigning elements indicates it is mutable.

**Question 2.** Why can a single `append` to a dynamic array be O(n), while we still say appending at the end is O(1) amortized?

**Answer:** Buffer expansion may have to copy `n` elements. When capacity grows under a suitable strategy, those rare copies are spread across many appends, making the amortized average cost O(1).

**Question 3.** Is a Python tuple containing `([1, 2],)` completely immutable?

**Answer:** The tuple does not allow replacing the reference in its first slot, yet the list it references can be mutated. That is shallow immutability; the nested object remains mutable.

**Question 4.** In an immutable linked list, does prepending a node at the head force copying all old nodes?

**Answer:** No. The new node can point to the old head and share the entire tail, taking O(1) time and extra memory. Updating a node deep inside, however, may require copying the path to that node.

**Question 5.** Does “a Queue preserves the FIFO rule” mean a queue is an immutable object?

**Answer:** No. FIFO is a behavioral **invariant** of the queue structure. A mutable queue can still enqueue and dequeue elements while maintaining the FIFO rule.

## Takeaways

- **Static/dynamic** answers: *how can scale or element capacity change?*
- **Mutable/immutable** answers: *can a version's state be modified in place?*
- **Invariant** is a true condition that operations must preserve, even on mutable structures.
- **Persistent data structures** let you keep old versions; structural sharing reduces the cost of creating new versions in many cases.
- Choose structures based on operations to optimize, memory constraints, and state-management needs, then verify with complexity analysis and appropriate benchmarks.
