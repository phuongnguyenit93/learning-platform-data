# Nodes and Links in a Singly Linked List

In an array, we picture elements sitting at consecutive indexed positions. A **singly linked list** organizes data differently: each element resides in a **node**, and each node holds a **link to the next node**. To reach the \(i\)-th element, we typically have to start from the first node and follow the links one by one.

The singly linked list is a classic example in the **Data Structures** course showing how **memory representation**, **invariants**, **operations**, and **complexity** relate to one another. It can implement a Stack, a Queue, or frequently changing sequences of elements, though it is not always a better replacement for an array.

After this lesson in the **Linked Lists** chapter, you can:

- Explain the roles of `Node`, the `value` field, the `next` link, and the `head` and `tail` references.
- Illustrate empty, single-node, and multi-node structures and identify the **invariants** that must be maintained.
- Traverse, search, insert at the head, insert after a node, append at the tail, remove from the head, and remove after a given node.
- Determine the **exact order of link assignments** so the rest of the list is not lost.
- Analyze when insertion/deletion is **O(1)** and when an additional **O(n)** is needed to locate the position.
- Distinguish node sharing, data copying, detached nodes, cycles, and common pointer bugs.

## 1. What Does a Node Contain?

In a minimal singly linked list, each node consists of two fields:

1. **`value` or `data`:** the value represented by the node, such as an integer, a task, or a reference to an object.
2. **`next`:** a reference to the **next node**; for the last node of a linear list, `next = None` (equivalent to `null` in some languages).

Example of a list containing three values `10, 20, 30`:

```text
head
 |
 v
+------+-----+      +------+-----+      +------+------+
|  10  |  o-------->|  20  |  o-------->|  30  | None |
+------+-----+      +------+-----+      +------+------+
                                             ^
                                            tail
```

Each rectangle is **one node**. The arrow originating from the `next` cell represents a link to the next node. Two **logically** adjacent nodes do not necessarily sit next to each other in RAM.

```mermaid
flowchart LR
    H["head"] --> A["Node(value=10)"]
    A --> B["Node(value=20)"]
    B --> C["Node(value=30)"]
    C --> N["None"]
    T["tail"] --> C
```

A node can be represented in Python as follows:

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(eq=False)
class Node(Generic[T]):
    value: T
    next: Node[T] | None = None


first = Node(10)
second = Node(20)
third = Node(30)

first.next = second
second.next = third

head = first

assert head.value == 10
assert head.next is second
assert head.next.next is third
assert third.next is None
```

Here `Node(10)` creates an object, while `first.next = second` creates a **reference link**. That statement does not copy the contents of `second`. If another object also holds a reference to `second`, both can observe the same node object.

### Why Is It Called "Singly Linked"?

Each node has only **one directional link to the next node**. From `head`, we can move in the direction:

```text
10 -> 20 -> 30 -> None
```

However, from node `30` there is no built-in reference back to node `20`. To find the **predecessor** of any node, we normally need to traverse from `head`. This is an important difference from a **doubly linked list**, where each node typically has an additional `prev` field.

## 2. Head, Tail, Size, and Representation Invariants

A list object may store:

- **`head`:** a reference to the first node, or `None` if empty.
- **`tail` (optional):** a reference to the last node, which makes appending at the end faster.
- **`size` (optional):** the number of nodes currently belonging to the list.

Basic invariants of a linear, **acyclic** singly linked list:

| Situation | Required invariant |
|---|---|
| Empty list | `head is None`; if `tail` is stored, `tail is None`; `size == 0`. |
| Single-node list | `head is tail`; `head.next is None`; `size == 1`. |
| List with at least two nodes | Both `head` and `tail` are valid; following `next` from `head` eventually reaches `tail`. |
| Last node | `tail.next is None`, if `tail` is maintained. |
| Linear list | No cycles; every node is reachable by following `next` from `head` exactly once. |
| With `size` field | `size` equals the exact number of nodes traversable from `head` before `None`. |

For a list that only stores `head`, `tail` and `size` are **not required** to exist. However, if those two fields are stored, **every operation that modifies the list must update them consistently**. A stale `tail` after deleting the last node can cause the next `append` to modify a node that no longer belongs to the list.

### Two Boundary States

```text
Empty:
head = None
tail = None
size = 0

Single node:
head ----+
         |
         v
      [ 42 | None ] <---- tail
size = 1
```

Many bugs arise when code only works for lists with two or more nodes. Therefore, **empty**, **single-node**, and **multi-node** cases must be tested separately.

## 3. Traversing the List: Following Each Link

To traverse all elements, start at `head` and repeatedly follow `next`:

```python
def values_from(head: Node[int] | None) -> list[int]:
    result: list[int] = []
    current = head

    while current is not None:
        result.append(current.value)
        current = current.next

    return result


assert values_from(head) == [10, 20, 30]
```

With `n` nodes, the loop runs **n times**, so the time complexity is **Θ(n)**. The function above creates a new `result` list with `n` elements, so it uses **Θ(n) memory for the output**. If we only **print**, **count**, or process each node without storing the results, traversing with a `current` variable requires **Θ(1) auxiliary memory**.

### Indexed Access Differs from Arrays

To retrieve the node at position `i` (0-indexed), we must follow `next` exactly `i` steps from `head`, unless an auxiliary index exists:

```python
def node_at(head: Node[int] | None, index: int) -> Node[int]:
    if index < 0:
        raise IndexError("negative index")

    current = head
    for _ in range(index):
        if current is None:
            raise IndexError("index out of range")
        current = current.next

    if current is None:
        raise IndexError("index out of range")
    return current


assert node_at(head, 0).value == 10
assert node_at(head, 2).value == 30
```

The time to find the `i`-th node is **O(i+1)**, and in the worst case **O(n)**. Storing `tail` only helps access the **last node**; it does not help retrieve a middle node by index in O(1).

When compared to a dynamic array, the trade-off is clear: an array supports `a[i]` in O(1), while inserting/deleting in the middle typically requires shifting the tail in O(n); a linked list does not shift elements, but may first take O(n) to reach the target position.

## 4. Inserting at the Head of the List

To insert the value `5` into the list `10 → 20 → 30`:

1. Create a new node holding value `5`.
2. Point `new.next` to the current `head`.
3. Update `head = new`.

```text
Before:
head -> [10] -> [20] -> [30] -> None

Steps 1 and 2:
new -> [ 5 ] ------------+
                         |
head ------------------> [10] -> [20] -> [30] -> None

Step 3:
head -> [ 5 ] -> [10] -> [20] -> [30] -> None
```

Simple code:

```python
new = Node(5, head)
head = new

assert values_from(head) == [5, 10, 20, 30]
```

**Important invariant:** before changing `head`, `new.next` must preserve the link to the old first node. If we write `head = new` and only then try to connect the rest without keeping the old reference, we risk losing the path to the old nodes.

If the list is empty, `new.next` receives `None`; at this point both `head` and `tail` (if present) must point to the new node.

**Complexity:** head insertion takes **O(1) time and O(1) new memory for one node**, independent of the number of nodes `n`. There is no shifting of `n` elements as in inserting at the beginning of an array.

## 5. Inserting After a Known Node

Suppose we have `10 → 20 → 30` and **already hold a reference to the node containing 20**. To insert `25` immediately after it, we must connect the new node to the tail portion first, and only then connect the preceding node to the new node:

```text
Before:  [10] -> [20] ------------> [30] -> None
                    ^
                    p

Step 1: new = [25], new.next = p.next
Step 2: p.next = new

After:   [10] -> [20] -> [25] -> [30] -> None
```

```python
# Create a separate list for demonstration.
a = Node(10)
b = Node(20)
c = Node(30)
a.next = b
b.next = c

new_node = Node(25)
new_node.next = b.next
b.next = new_node

assert values_from(a) == [10, 20, 25, 30]
```

**Order of link assignments:** if you write `b.next = new_node` **before** setting `new_node.next = b.next`, then `b.next` has already changed; the old reference containing node `30` can be lost during linking if no other variable holds it. Wrong link loops or losing the tail portion is a very common bug.

When you **already have a valid reference to a node `p` belonging to the list**, inserting after `p` costs **O(1)**. However, if the caller only knows "insert after value 20" or "insert at index 2" without having `p`, **finding `p`** can take **O(n)**. When maintaining `tail`, if `p` was the old last node, you must update `tail = new_node`.

### What About Inserting Before a Node?

In a singly linked list, a node only holds `next`; to insert **before** node `p`, we usually need the node preceding `p` to change `previous.next`. If we only have a reference to `p` without knowing its predecessor, we usually must traverse from `head`. Therefore, "O(1) linked insertion" must always come with the condition that **the appropriate splice position is already known**.

## 6. Removing the Head and Removing After a Node

### Removing the Head Node

For a non-empty list:

1. Save the current head node in `old_head`.
2. Move `head` to `old_head.next`.
3. If the list becomes empty, set `tail = None`.
4. If needed, clear `old_head.next` to detach the removed node from the chain.

```python
old_head = head
if old_head is None:
    raise IndexError("empty list")

head = old_head.next
old_head.next = None

assert values_from(head) == [10, 20, 30]
```

This code snippet uses the `head` state after the example inserting `5` in section 4; thus removing the head returns the list to `10 → 20 → 30`.

**Complexity:** O(1) time; only a few references are changed. Note that the number of nodes **actually freed** and the timing of memory reclamation depend on the language/runtime as well as any other references still holding the removed node.

### Removing the Node Immediately After a Known Node

Suppose we already have a reference `p` to the node containing `20` in `10 → 20 → 25 → 30`, and want to remove node `25`:

```text
Before:  [10] -> [20] -> [25] -> [30] -> None
                    p      doomed

After:   [10] -> [20] --------> [30] -> None
```

```python
a = Node(10)
p = Node(20)
doomed = Node(25)
last = Node(30)

a.next = p
p.next = doomed
doomed.next = last

removed = p.next
if removed is None:
    raise IndexError("no node after p")

p.next = removed.next
removed.next = None  # Detach the node from the chain starting at a.

assert values_from(a) == [10, 20, 30]
assert removed.value == 25
```

Only a few assignments are needed, so it is **O(1)** if `p` is known. If the removed node is `tail`, we must set `tail = p`. If we only know the node to remove without knowing its **predecessor**, a singly linked list generally requires traversing from the beginning to find the predecessor, taking O(n).

**Precondition:** `remove_after(p)` is only valid when `p` actually belongs to the list and `p.next` is not `None`. A reference pointing to a node of another list can corrupt the structure if the API does not control node ownership.

## 7. Complete Implementation: Singly Linked List with Head, Tail, and Size

The example below uses Python 3.10+, implements the basic operations, and maintains all three invariants `head`, `tail`, and `size`. To demonstrate O(1) operations after a known node, the class allows finding/obtaining a reference to a node. In production code, **nodes should be encapsulated internally**, or a mechanism should validate that a node belongs to the list so callers cannot arbitrarily modify `next`.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(eq=False)
class _Node(Generic[T]):
    value: T
    next: _Node[T] | None = None


class SinglyLinkedList(Generic[T]):
    def __init__(self) -> None:
        self._head: _Node[T] | None = None
        self._tail: _Node[T] | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def prepend(self, value: T) -> None:
        new = _Node(value, self._head)
        if self._head is None:
            self._tail = new
        self._head = new
        self._size += 1

    def append(self, value: T) -> None:
        new = _Node(value)
        if self._tail is None:
            self._head = new
        else:
            self._tail.next = new
        self._tail = new
        self._size += 1

    def pop_front(self) -> T:
        first = self._head
        if first is None:
            raise IndexError("pop from empty list")

        self._head = first.next
        if self._head is None:
            self._tail = None
        self._size -= 1
        first.next = None
        return first.value

    def find_node(self, value: T) -> _Node[T] | None:
        current = self._head
        while current is not None:
            if current.value == value:
                return current
            current = current.next
        return None

    def insert_after(self, node: _Node[T], value: T) -> None:
        # Precondition: node actually belongs to this exact list.
        new = _Node(value, node.next)
        node.next = new
        if self._tail is node:
            self._tail = new
        self._size += 1

    def remove_after(self, node: _Node[T]) -> T:
        # Precondition: node actually belongs to this exact list.
        removed = node.next
        if removed is None:
            raise IndexError("no node after the given node")
        node.next = removed.next
        if self._tail is removed:
            self._tail = node
        self._size -= 1
        removed.next = None
        return removed.value

    def to_list(self) -> list[T]:
        result: list[T] = []
        current = self._head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result


lst = SinglyLinkedList[str]()
assert len(lst) == 0

lst.append("B")
lst.prepend("A")
lst.append("D")
assert lst.to_list() == ["A", "B", "D"]

b = lst.find_node("B")
assert b is not None
lst.insert_after(b, "C")
assert lst.to_list() == ["A", "B", "C", "D"]

assert lst.remove_after(b) == "C"
assert lst.pop_front() == "A"
assert lst.to_list() == ["B", "D"]
assert len(lst) == 2

assert lst.pop_front() == "B"
assert lst.pop_front() == "D"
assert len(lst) == 0
assert lst.to_list() == []
```

The `insert_after` and `remove_after` methods intentionally have a **precondition** that the passed node belongs to the list. The example does not check membership on every call because scanning to verify would add O(n) time. When designing a public API, you can choose between two designs: **completely hide nodes** and allow insertion/deletion via indices or strictly ruled iterators, or manage handles/ownership to guarantee validity.

### Checking Invariants After Every Operation

For the class above, a full check for use during testing can:

1. If `_size == 0`, confirm `_head is None` and `_tail is None`.
2. If `_size > 0`, confirm both `_head` and `_tail` are not `None`.
3. Traverse from `_head`, count nodes, and verify there are no cycles.
4. Confirm the last node before `None` is `_tail`, `_tail.next is None`, and the count equals `_size`.

A full check takes **O(n)** time and can use an O(n) visited set if straightforward cycle detection is needed. You should not invoke this full check **inside every O(1) operation** if you want to preserve that operation's performance guarantee; it can be enabled during debugging or in appropriate test suites.

## 8. Complexity Table: Know Which Node Is Known Before Acting

Assume the list has `n` nodes, and each reference assignment and fixed-size element comparison counts as O(1). For value-based searches, if comparisons have their own cost, that must be added.

| Operation | Storing `head` only | Storing `head` and `tail` | Condition / explanation |
|---|---:|---:|---|
| Check emptiness | O(1) | O(1) | `head is None`. |
| Read front value | O(1) | O(1) | If list is non-empty. |
| Insert at front | O(1) | O(1) | Create new node and update `head`. |
| Remove from front | O(1) | O(1) | Update `head`; update `tail` if empty. |
| Append at end | O(n) | **O(1)** | With `tail`, link directly to the last node. |
| Read back value | O(n) | **O(1)** | With `tail`, access directly. |
| Remove from end | O(n) | O(n) | Must find the **node before tail** in a singly linked list. |
| Insert after known node | O(1) | O(1) | Known node must belong to list; update tail if needed. |
| Remove right after known node | O(1) | O(1) | Predecessor is known, successor exists; update tail if needed. |
| Search by value | O(n) | O(n) | Must traverse sequentially in the worst case. |
| Get `i`-th element | O(i+1), at most O(n) | O(i+1), at most O(n) | No direct address calculation by index. |
| Full traversal | Θ(n) | Θ(n) | Each node is visited once. |
| Get `len` | O(n) if `size` not stored | O(n) if `size` not stored | If `size` is also maintained, reading the count is O(1). |

**Memory:** each node stores the data or value reference **plus a `next` link**. A list of `n` nodes requires **Θ(n)** memory to hold nodes and links, not counting the data the values point to. One insertion allocates one node in O(1); traversing with one current variable uses O(1) auxiliary memory. Converting the entire list into a new array requires Θ(n) memory for the result.

Allocating each node individually can cause **fragmentation** and worse CPU cache locality than an array storing elements contiguously. Therefore, even though inserting after a known node is O(1), **actual runtime** is not necessarily always faster than an array-based approach.

## 9. Links Are References: Be Careful When Sharing or Detaching Nodes

### Two Variables Pointing to the Same Node

```python
shared = Node("X")
alias = shared

alias.value = "Y"
assert shared.value == "Y"
assert alias is shared
```

`alias = shared` does not create a copy of the node. This makes connecting nodes cheap, but it means modifying `value` or `next` through one reference can change the structure observed by another reference.

### Two Lists Sharing the Same Tail Portion

```text
A_head -> [A] --+
                +--> [X] --> [Y] --> None
B_head -> [B] --+
```

If nodes `X` and `Y` are mutable, modifying `X.next` through one list affects the path of the other list. With **immutable structures**, tail sharing can save memory; update operations should create new nodes rather than mutating shared nodes. Sharing mutable nodes across multiple lists also makes determining **node ownership** difficult.

For the mutable `SinglyLinkedList` class in section 7, you should not let the same node participate in multiple lists and then use standard insert/remove methods, because each list maintains its own `_tail`/`_size` fields that could become inconsistent.

### Detaching Nodes and Memory Reclamation

When removing node `p`, changing links so there is no longer a path from `head` to `p` only **detaches the node from the list**. If external code still holds a reference to `p`, the node object may still exist. In environments requiring manual memory management, you must ensure timely deallocation and avoid using freed references; in garbage-collected environments, the actual reclamation timing depends on the runtime.

## 10. Cycles: A Bug Breaking the Linear Singly Linked List Invariant

A valid linear singly linked list ends with `None`. If a node accidentally points back to an earlier node, we have a **cycle**:

```text
head -> [10] -> [20] -> [30]
                ^        |
                +--------+
```

A loop like `while current is not None` will **never terminate** if run on a list with a cycle. Therefore, when node data can be modified from multiple places or received from untrusted sources, cycle detection may be needed.

### Fast/Slow Two-Pointer Algorithm (Floyd's)

Use `slow` advancing one link at a time, and `fast` advancing two links at a time:

```python
def has_cycle(head: Node[int] | None) -> bool:
    slow = head
    fast = head

    while fast is not None and fast.next is not None:
        assert slow is not None
        slow = slow.next
        fast = fast.next.next
        if slow is fast:
            return True

    return False


a = Node(10)
b = Node(20)
c = Node(30)
a.next = b
b.next = c

assert not has_cycle(a)

c.next = b
assert has_cycle(a)
c.next = None  # Restore the linear list.
```

If there is a cycle, the two pointers will eventually meet; if not, the fast pointer will hit `None`. The algorithm uses **O(n) time** and **O(1) auxiliary memory**, where `n` is the number of distinct nodes reachable from `head`. You must compare **identity** (`is` in Python) because two different nodes can hold equal values; checking `slow.value == fast.value` does not detect cycles properly.

**Do not confuse with a circular linked list:** that is a type of structure that **intentionally** has a loop. If you choose a circular representation, the invariants and loop termination conditions must be designed differently rather than waiting for `None`.

## 11. When to Use a Singly Linked List?

| Need | Dynamic array | Singly linked list |
|---|---|---|
| Frequent access to the `i`-th element | **Good:** O(1) | **Disadvantage:** O(n) worst case. |
| Repeated sequential traversal | Usually has good memory locality | O(n), but must follow links that may be scattered in memory. |
| Very frequent front insertion/deletion | Order-preserving front insert/remove is usually O(n) | **Good:** O(1) with `head`. |
| Frequent append at the end | Amortized O(1) | O(1) if `tail` is maintained. |
| Insert/delete right after a known node | Array usually has to shift trailing elements | **Good:** O(1) when holding a valid node reference. |
| Find node by index then insert | O(n) to shift elements on mid-insertion | O(n) to find position, O(1) to splice node. |
| Memory efficiency per element | Low overhead if stored contiguously | Each node adds `next`, metadata, and allocation overhead. |
| Use as a Stack | `append`/`pop` at end fits well | `prepend`/`pop_front` are both O(1). |
| Use as a FIFO Queue | Needs circular array/deque to avoid front shifting | `append` with tail and `pop_front` with head are both O(1). |

**Example applications:** a singly linked list can be used for a **Stack** (top at head), a **Queue** (with both head and tail), item lists where nodes are held via iterators/handles, or **chaining** in some hash table collision-handling implementations. However, in many real-world applications, a dynamic array or standard library deque is often more convenient and faster thanks to optimized memory management, caching, and APIs.

Do not choose a linked list solely because you heard "insertion/deletion is O(1)". The first question is: **do we already have a reference to the node or predecessor to modify?** If we have to search for the position every time, the entire operation can be O(n).

## 12. Common Mistakes

1. **Losing the old head node:** assigning `head = new` before saving the new node's link to the old head.
2. **Wrong insertion order:** assigning `previous.next = new` and then reading `previous.next` to connect the tail portion, creating wrong links.
3. **Forgetting to update tail:** inserting after tail or removing the last node while keeping the old tail.
4. **Bug in the single-node case:** removing the last remaining head without setting tail to `None`.
5. **Forgetting to decrement/increment size:** linking succeeds but `len` reports the wrong count.
6. **Using a node from another list:** inserting/removing after a node from a different list makes head/tail/size inconsistent.
7. **Confusing nodes and values:** two nodes with equal `value` are still two distinct nodes; you must compare **identity** when checking links.
8. **Creating an accidental cycle:** `next` points back to an already-visited node, causing traversal to `None` to hang.
9. **Assuming tail makes removing the end O(1):** a singly linked list still has no backward link to find the node before tail.
10. **Confusing O(1) when node is known with O(1) to find the node:** access by index or value still usually takes O(n).
11. **Using recursion to traverse very long lists:** recursive traversal can consume O(n) stack space and exceed recursion limits; a loop uses O(1) auxiliary memory.
12. **Assuming nodes are contiguous:** linked lists carry no guarantee of contiguous node layout in memory like an array.

## 13. Self-Check Exercises

**Question 1.** Draw the list `head → 4 → 7 → 9 → None`. To insert `6` after the node containing `4`, which links must be changed and in what order?

**Question 2.** A singly linked list contains a single node. After calling `pop_front()`, what values must `head`, `tail`, and `size` have? Why?

**Question 3.** A list has `n` nodes and only stores head. Compare the complexity of (a) prepending, (b) appending, and (c) getting element `n-1`.

**Question 4.** If you already hold a reference to the node before the node to be removed, what is the deletion cost? If you only know the value of the node to be removed, what additional cost must be counted?

**Question 5.** Why does having `tail` still usually require traversal when deleting the **last node**? Which kind of list can help access the node before tail directly?

**Question 6.** Suppose `a.next = b`, `b.next = c`, `c.next = b`. How many distinct nodes are reachable from `a`? Will a `while p is not None` traversal loop terminate?

**Question 7.** Two lists share a mutable tail node `X`. What happens if one side modifies `X.next`? When can tail sharing be safe?

**Question 8.** For a list with head, tail, and size, state 4 invariants to check after appending at the end or removing from the front.

### Answer Hints

1. Create `new.value = 6`; set `new.next` to point to the old node `7`; then set `node4.next = new`. Result: `4 → 6 → 7 → 9`. The tail must be connected first so node `7` is not lost.
2. Both `head` and `tail` are `None`, `size = 0`. If tail still pointed to the old node, the next append could link incorrectly.
3. (a) **O(1)**, (b) **O(n)** because you must walk to the end if tail is not kept, (c) **O(n)** because indexed access must follow links from the start.
4. With the predecessor node: **O(1)** to bypass the next node. If only the value is known: **O(n)** in the worst case to find the node and its predecessor, not counting complex value comparison costs.
5. Tail only points to the last node and does not tell you the preceding node in a singly linked list. A **doubly linked list** has `prev` links so it can access the node before tail directly, provided invariants are maintained.
6. There are **3 distinct nodes**: `a`, `b`, `c`. Because `b → c → b` is a cycle, a traversal loop waiting for `None` will not terminate.
7. Both paths are affected by changes to `X.next`. Sharing is safer when shared nodes are **immutable**, or modifications are coordinated by a clear ownership/update protocol.
8. Examples: `0 ≤ size`; size equals the number of nodes traversable from head; `size = 0` if and only if head and tail are both `None`; if non-empty, tail is the last node with `tail.next is None`; the path from head to tail forms no cycle.

## Takeaways

A **node** in a singly linked list holds **a value and a `next` link**, while `head` is the entry point to the entire list; `tail` and `size` are additional metadata that can speed up certain operations but must be maintained consistently.

- **Traversal, value search, indexed access:** typically O(n).
- **Front insertion/deletion:** O(1).
- **Insertion/deletion after a valid known node:** O(1) for the link-rewiring step.
- **Tail append:** O(1) if tail is kept, O(n) if traversing from head.
- **Tail removal:** typically O(n) even when keeping tail because the second-to-last node is needed.

Separate the **cost of locating the right position** from the **cost of updating links**, preserve invariants across empty/single-node/multi-node cases, and choose a structure based on the operations that are actually frequent along with time and memory costs.
