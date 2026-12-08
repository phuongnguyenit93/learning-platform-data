# Circular Singly, Circular Doubly Linked Lists, and Traversal Termination Conditions

> **Chapter:** Linked Lists  
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

In a linear linked list, the last node typically points to `null`, allowing a loop to know when to stop. A **circular linked list**, by contrast, connects the last node back to the front of the list, or back to a **sentinel** node. This makes it possible to cycle around a chain of nodes—convenient for problems such as round-robin scheduling—yet also makes it easy to cause an infinite loop if the wrong termination condition is used.

This lesson presents two common representations: **circular singly linked lists** and **circular doubly linked lists**. The focus is on how to place `head`, `tail`, or `sentinel`, define representation invariants, prove that a single traversal pass terminates, and analyze time and memory complexity. These techniques are part of the data structures foundation of `COMPUTER_SCIENCE_DATA_STRUCTURES`, alongside arrays, stacks, queues, hash tables, trees, heaps, and graphs.

## 1. From Linear Lists to Circular Lists

In a **linear singly linked list**, each node stores a value and a `next` reference to the following node. The last node has `next = null`:

```text
head
 ↓
[A] ──▶ [B] ──▶ [C] ──▶ null
```

In a **sentinel-free circular singly linked list**, the last node points back to the first node:

```text
        head
         ↓
        [A] ──▶ [B] ──▶ [C]
         ▲               │
         └───────────────┘
                          ↑
                         tail

tail.next == head
```

In a **sentinel-free circular doubly linked list**, each node has both `next` and `prev`; the two ends connect into a cycle in both directions:

```text
          next goes right →
       ┌─────────────────────────┐
       ▼                         │
      [A] ⇄ [B] ⇄ [C]            │
       │             ▲           │
       └─────────────┘           │
       ↑                         │
      head                      tail

head.prev == tail
tail.next == head
```

The diagram highlights the two boundary joints; in a circular doubly linked list, **every** adjacent pair of nodes must satisfy `u.next = v` and `v.prev = u`. The ring has no "physical endpoint" of `null` while traversing valid links.

Key distinction: the **cycle** here is *intentional by design*, not a bug. A linear list that accidentally forms a cycle violates its own invariant, whereas a valid circular list must contain the exact cycle specified by the chosen convention.

### 1.1. Four Common Representation Choices

| List kind | Where the start is tracked | How a full pass is detected |
|---|---|---|
| Circular singly, no sentinel | `head`, or `tail` with `tail.next = head` | Returning to the exact `head` node object |
| Circular doubly, no sentinel | `head` and optionally `tail` | Reaching `head` again when moving forward; or returning to `tail` when moving backward |
| Circular singly, with sentinel | A sentinel node linked inside the `next` ring | Encountering `sentinel` again |
| Circular doubly, with sentinel | A sentinel node with both `next` and `prev` | Encountering `sentinel` again in the traversal direction |

Do not treat circular singly and circular doubly linked lists as completely different **ADTs**: both can represent the same sequence of values and support insertion, deletion, and search. They differ primarily in **how nodes are linked** and the resulting operation costs.

## 2. Representation Invariants of a Circular Singly Linked List

A compact implementation can store only the `tail` pointer and a `size` counter. When the list is non-empty, `head` is derived from `tail.next`. We choose the contract:

```text
If size == 0:
    tail == null

If size > 0:
    tail != null
    head = tail.next != null

    Starting from head, stepping exactly size times via next:
      - visits exactly size distinct nodes;
      - the (size - 1)-th node is tail;
      - the node after tail is head;
      - never encounters null along the way.

General invariant: size >= 0
```

The condition "visits exactly `size` distinct nodes" ensures there is neither a shorter cycle counted wrongly nor an unlinked segment unreachable from `head` yet counted in `size`. If a node has a broken link, such as `tail.next = null` in a non-empty list, the representation is corrupted.

### 2.1. Three Boundary States

**Empty list:**

```text
size = 0
tail = null
head does not exist
```

**Single node:**

```text
size = 1
tail ──▶ [A] ──┐
          ▲     │
          └─────┘

head is tail
tail.next is tail
```

**Two or more nodes:**

```text
size = 3
tail ──▶ [C] ──▶ [A] ──▶ [B] ──┐
           ▲                  │
           └──────────────────┘
head = tail.next = A
```

The single-node state is especially important. When deleting the only element, `tail` must be set to `null`. If you only adjust `tail.next` and leave `tail` pointing to the detached node, the list may claim to be empty while retaining an invalid link.

### 2.2. Store `head` or `tail`?

If only `head` is stored, inserting at the front can be `O(1)`, but appending at the end usually requires finding the last node, costing `O(n)`. If `tail` is stored and `head = tail.next` is used, both front insertion and tail appending can be done in `O(1)`, because both the last and first nodes are immediately known. However, deleting the **last node** of a circular singly linked list usually remains `O(n)`: you need to find the node preceding `tail` to update the tail.

For a circular singly linked list, **knowing the node to delete is not always enough** to delete in `O(1)` when node identity and references must be preserved; a reference to the **predecessor node** is typically needed. This differs from a circular doubly linked list.

## 3. Representation Invariants of a Circular Doubly Linked List

For a **sentinel-free** circular doubly linked list, when non-empty we have:

```text
tail.next is head
head.prev is tail

For every node x in the list:
    x.next.prev is x
    x.prev.next is x

Following next from head through size distinct nodes
returns to head; following prev also returns to head.
```

In a single-node list `A`, both links point to itself: `A.next is A` and `A.prev is A`.

### 3.1. What Is a Sentinel Node?

A very common implementation uses **one fixed sentinel node** `S` that holds no logical user value. It is linked into the ring and acts as a traversal boundary. When the list is empty:

```text
             ┌─────────┐
             ▼         │
sentinel S: [ next, prev ]
             ▲         │
             └─────────┘

S.next is S
S.prev is S
size = 0
```

When there are three elements:

```text
S ⇄ [A] ⇄ [B] ⇄ [C] ⇄ S
↑                       ↑
└──────── same S ───────┘

S.next = A        (first node)
S.prev = C        (last node)
A.prev = S
C.next = S
```

This is a **circular doubly linked list with a sentinel**: even when the list is empty, `S.next` and `S.prev` remain valid. There is no need to check `head == null` when traversing, inserting, or deleting at boundary positions; instead, check **sentinel node identity**.

Full invariants include:

1. `S.next` and `S.prev` are never `null`.
2. If `size == 0`, both point to `S`.
3. If `size > 0`, stepping from `S.next` along `next` visits exactly `size` data nodes before returning to `S`; stepping backward along `prev` behaves symmetrically.
4. For every node in the ring, including `S`, `x.next.prev is x` and `x.prev.next is x`.
5. Do not include `S` in the logical element count; `size` counts only nodes holding user data.

**Note:** a "sentinel" is an implementation choice, not a requirement of every circular list. Sentinel-free rings are completely valid if they obey their corresponding invariants.

## 4. Traversal Termination Conditions: The Decisive Difference

In a linear list, the familiar code is:

```python
current = head
while current is not None:
    process(current)
    current = current.next
```

This snippet **cannot be used directly** on a valid circular list: if `current.next` always points to a node in the ring, `current` is never `None`. You must pick a stopping condition matching **the specific representation**.

### 4.1. Sentinel-Free Circular Singly/Doubly: Stop Upon Returning to the Start Node

For a non-empty list with `head`, to process exactly one pass from start to finish:

```python
if head is not None:
    current = head
    while True:
        process(current)
        current = current.next
        if current is head:
            break
```

The reason for using `while True` is that you must **process the first node at least once** before checking "have we returned to the start?". For a single-node list, after the first processing step `current.next is head` holds, so it stops—neither skipping the node nor looping infinitely.

A variant placing the condition at the top of the loop body:

```python
if head is not None:
    current = head
    first = True
    while first or current is not head:
        first = False
        process(current)
        current = current.next
```

This variant emulates the `do-while` pattern in languages with that syntax. Checking `current is not head` **alone** at the top of the loop fails when initialized with `current = head`: the loop will run zero times.

### 4.2. Circular Doubly Linked List with Sentinel: Stop Upon Reaching the Sentinel

With sentinel `S`:

```python
current = sentinel.next
while current is not sentinel:
    process(current)
    current = current.next
```

- **Empty:** `sentinel.next is sentinel`; loop executes 0 times.
- **One element:** processes one node, then `current` returns to `sentinel`.
- **Multiple elements:** processes data nodes in order from `S.next` to `S.prev`, then stops before `S`.

Backward traversal is identical, just swapping the two fields:

```python
current = sentinel.prev
while current is not sentinel:
    process(current)
    current = current.prev
```

**Never** process `sentinel` as a data element. It is a structural boundary, even if the sentinel node itself has a `value` field or uses `None` as a placeholder value.

### 4.3. Traverse Exactly `size` Steps

If a `size` variable is accurately maintained:

```python
current = head  # assumes size > 0 and head is valid
for _ in range(size):
    process(current)
    current = current.next

assert current is head  # verify invariant after one full cycle
```

Advantage: the iteration count is bounded by `size`, handy when exactly `n` nodes must be traversed. However, **an incorrect `size` cannot fix a broken structure**: undercounting skips nodes; overcounting processes nodes multiple times. When relying on a counter to traverse, ensure the `size` invariant matches the actual number of nodes in the ring.

If the list is empty and `head = None`, `range(0)` never accesses `current`, so it is safe. Yet if `size > 0` while `head = None`, that indicates a corrupted structure.

### 4.4. Termination Condition Selection Table

| Representation | Starting point | Correct stopping condition | Common buggy condition |
|---|---|---|---|
| Sentinel-free ring, empty | `head is None` | Skip traversal | Forcing access to `head.value` |
| Sentinel-free ring, non-empty | `head` | Stop **after** current wraps back to `head` | `while node is not head` right at the start |
| Ring with sentinel | `sentinel.next` | `node is sentinel` | `node is None` |
| Doubly ring with sentinel, reverse | `sentinel.prev` | `node is sentinel` | `node.prev is None` |
| Count-based traversal | `head` or `sentinel.next` | After `size` nodes, check expected endpoint | Using `capacity` or an unrelated step count |

Checking `node.next is head` **before processing node** is also error-prone: exiting at the last node may **skip processing the last node**. When choosing a "next node is head" check, structure the processing order so every node is processed exactly once.

## 5. Python Example: Circular Singly Linked List Storing Only `tail`

The code below illustrates a class with `append`, `popleft`, `len`, and single-pass traversal. Each node's `next` reference links to **the node object itself**, so termination checks use `is`, not value equality.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Iterator, TypeVar

T = TypeVar("T")


@dataclass(eq=False, slots=True)
class SNode(Generic[T]):
    value: T
    next: SNode[T] | None = None


class CircularSinglyList(Generic[T]):
    def __init__(self) -> None:
        self._tail: SNode[T] | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def append(self, value: T) -> None:
        new_node = SNode(value)

        if self._tail is None:         # from empty to 1 element
            new_node.next = new_node
        else:
            new_node.next = self._tail.next
            self._tail.next = new_node

        self._tail = new_node
        self._size += 1

    def popleft(self) -> T:
        tail = self._tail
        if tail is None:
            raise IndexError("list is empty")

        head = tail.next
        assert head is not None

        if head is tail:              # only one node
            self._tail = None
        else:
            tail.next = head.next    # unlink head from the ring

        head.next = None             # detach removed node
        self._size -= 1
        return head.value

    def __iter__(self) -> Iterator[T]:
        tail = self._tail
        if tail is None:
            return

        head = tail.next
        assert head is not None
        current = head

        while True:
            yield current.value
            current = current.next
            assert current is not None
            if current is head:       # after exactly one loop
                break


items = CircularSinglyList[str]()
assert list(items) == []

items.append("A")
assert list(items) == ["A"]         # single self-pointing node
items.append("B")
items.append("C")
assert list(items) == ["A", "B", "C"]

assert items.popleft() == "A"
assert list(items) == ["B", "C"]
assert items.popleft() == "B"
assert items.popleft() == "C"
assert list(items) == []
assert len(items) == 0
```

**Explanation of the update order on append:**

1. If `tail` already exists, set `new_node.next = tail.next` so the new node points to the **old head**.
2. Set `tail.next = new_node` to connect the old tail to the new node.
3. Update `tail = new_node` to designate the new tail.
4. Increment `size` after the structure is properly linked.

Omitting step 1 breaks the ring. Mistakenly setting `new_node.next = None` breaks `tail.next is head`. On front deletion, if more than one node remains, advance `tail.next` past the old head; with one node, reset `tail` to `None`.

**Cost:** `append` and `popleft` are `O(1)` in the number of elements, assuming `O(1)` node allocation. `len` is `O(1)` because `_size` is stored. A full traversal takes `O(n)` and uses `O(1)` auxiliary memory, excluding storage for output if the caller converts it to `list(items)`.

This code is for learning and assumes **no structural mutation while an iterator is traversing**. Inserting or removing nodes mid-iteration can change the start node and ring links; a dedicated iterator policy is needed (forbidding mutation, version checks, or snapshotting the ring at the start).

## 6. Python Example: Circular Doubly Linked List with Sentinel

For a circular doubly linked list with a sentinel, appending at the back and popping from the front can both use **one doubly-linking rule** that also applies when empty. The difference is that the sentinel node always exists, even with zero logical elements.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Iterator, TypeVar, cast

T = TypeVar("T")


@dataclass(eq=False, slots=True)
class DNode(Generic[T]):
    value: T | None
    prev: DNode[T] | None = None
    next: DNode[T] | None = None


class CircularDoublyList(Generic[T]):
    def __init__(self) -> None:
        self._sentinel: DNode[T] = DNode(None)
        self._sentinel.prev = self._sentinel
        self._sentinel.next = self._sentinel
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def append(self, value: T) -> None:
        s = self._sentinel
        old_tail = s.prev
        assert old_tail is not None

        new_node = DNode(value, prev=old_tail, next=s)
        old_tail.next = new_node
        s.prev = new_node
        self._size += 1

    def popleft(self) -> T:
        s = self._sentinel
        first = s.next
        assert first is not None

        if first is s:
            raise IndexError("list is empty")

        second = first.next
        assert second is not None
        s.next = second
        second.prev = s        # if 1 node, second is s
        self._size -= 1

        first.prev = None      # detach node from the ring
        first.next = None
        return cast(T, first.value)

    def __iter__(self) -> Iterator[T]:
        s = self._sentinel
        current = s.next
        while current is not s:
            assert current is not None
            yield cast(T, current.value)
            current = current.next

    def reversed_values(self) -> Iterator[T]:
        s = self._sentinel
        current = s.prev
        while current is not s:
            assert current is not None
            yield cast(T, current.value)
            current = current.prev


ring = CircularDoublyList[str]()
assert list(ring) == []

ring.append("A")
ring.append("B")
ring.append("C")
assert list(ring) == ["A", "B", "C"]
assert list(ring.reversed_values()) == ["C", "B", "A"]

assert ring.popleft() == "A"
assert list(ring) == ["B", "C"]
assert ring.popleft() == "B"
assert ring.popleft() == "C"
assert list(ring) == []
assert len(ring) == 0
```

This class allows a bidirectional list to keep `S.next = S.prev = S` when empty; `append` and `popleft` preserve both forward and backward links. The sentinel's `None` value is merely an ignored field on the sentinel node. Even if type `T` permits `None`, the code distinguishes the sentinel by **node identity**, not by `value is None`. `cast(T, ...)` serves static type checking only.

Both `__iter__` and `reversed_values` stop immediately upon reaching the **sentinel object**. If empty, the starting node is the sentinel itself, so nothing is processed.

### 6.1. Deleting a Known Node in a Circular Doubly Linked List

Given a node `x` **currently belonging to the list** (and not the sentinel), removing it can be expressed as:

```text
left  = x.prev
right = x.next

left.next = right
right.prev = left

x.prev = null
x.next = null
size -= 1
```

Either `left` or `right` (or both) may be the sentinel. Thus this formula handles front deletion, back deletion, and deleting the sole element when inputs are valid and updates are accurate. When deleting the last remaining element, both sentinel links point back to the sentinel itself.

**Important precondition:** `x` must be a data node belonging to the list—not the sentinel, not an already deleted node, and not a node from another list. Without node ownership verification, handle-based deletion can corrupt the structure. Searching for `x` by index or value still incurs `O(n)` in the worst case.

## 7. Proving That a Traversal Pass Terminates

Simply writing a loop that works on three nodes is not enough to guarantee it always halts. We must rely on **representation invariants** and a finite progress measure.

### 7.1. Sentinel-Free: Exactly `n` Nodes Then Return to Start

Assume the list has `n > 0` nodes and satisfies the invariant: following `next` from `head` visits `n` distinct nodes in order before returning to `head`.

On iteration `k` (0-indexed), `current` points to the `k`-th node in the ring. After processing it, `current = current.next`:

- For `k < n-1`, the pointer has not returned to `head`; the loop continues.
- For `k = n-1`, the pointer returns to `head`; `current is head` becomes true and the loop exits.

Hence the loop runs **exactly `n` times** and processes each node once. For `n = 1`, it processes the single node and stops. For `n = 0`, the empty check skips traversal.

This guarantees termination only if **the structure is genuinely valid**. If a programming bug causes the `next` path to fall into a different cycle not containing `head`, a "wait until returning to head" loop will run forever. Therefore the proof requires the invariant "returns to `head` after exactly `n` steps," rather than merely "the list has a cycle."

### 7.2. With Sentinel: Encountering the Sentinel Again

For a circular doubly linked list with sentinel `S` and `n` data nodes, the invariant guarantees:

```text
S.next → node 1 → ... → node n → S
```

Traversal begins at `S.next`, processes the `n` data nodes sequentially, and stops before processing `S`. If `n = 0`, `S.next is S` immediately and the loop does not run. Backward traversal via `prev` relies on the symmetric invariant.

### 7.3. Loop Invariant and Corrupted Structure Case

A useful loop invariant is: "Before each processing step, `current` is the next unprocessed data node in the current pass; already-processed nodes form a contiguous prefix from the starting point." Combined with the representation invariant, this proves neither omissions nor duplicate processing occur.

During development, you can **enforce a step bound** to catch corrupted data:

```python
current = head
for _ in range(size):
    assert current is not None
    process(current)
    current = current.next
assert current is head
```

This bounds the iteration count when `size` is finite, though the conclusion "exactly one full pass" holds only if `size` is maintained accurately. If the structure is broken, `assert` catches certain inconsistencies; it does not replace designing the right link-update order. In Python, `assert` can also be disabled in optimized mode, so do not use it as mandatory public parameter validation.

## 8. Safe Link Updates in Circular Lists

### 8.1. Inserting Between Two Nodes of a Circular Doubly Linked List

Suppose we have two adjacent nodes `left` and `right`, with `left.next is right` and `right.prev is left`. To insert a new node `x` between them:

```text
Before:
left ⇄ right

Step 1:
x.prev = left
x.next = right

Step 2:
left.next = x
right.prev = x

After:
left ⇄ x ⇄ right
```

The links `x.prev` and `x.next` are prepared before splicing the new node into the ring. Reversing the order or forgetting the backward link can leave a state where forward and backward traversals disagree. In sequential code, intermediate states across multiple assignments should remain hidden until the operation finishes; with exceptions, callbacks, or multiple threads, mechanisms must prevent invalid intermediate states from being observed.

### 8.2. Common Bug with Circular Singly Linked Lists

Suppose we need to insert `X` after node `B` in the ring `A → B → C → A`. Correct order:

```text
X.next = B.next
B.next = X
```

If reversed:

```text
B.next = X
X.next = B.next
```

then `X.next` ends up pointing to `X` itself; a **sub-cycle** appears and the path to the original ring is lost. A traversal waiting to return to `head = A` will then never return to the start.

### 8.3. Deletion and Traversal Start Point

If you delete `head` itself in a sentinel-free list, `head` or `tail.next` must be updated before using the new starting point. If an iterator saved the old `head` and that node is deleted, checking "return to the exact original `head`" is no longer valid.

In a pass that **simultaneously processes and deletes**, establish clear rules: save `next` before unlinking a node, handle updates when deleting the head/tail, and do not base the stopping boundary on a node no longer in the list. For introductory work, the safest rule is **do not mutate the structure while traversing**, unless the iterator API provides a dedicated removal operation and precisely specifies iterator validity.

## 9. Time and Memory Complexity

The table assumes a node can be allocated in `O(1)`; `n` is the number of nodes; circular singly stores `tail`, and circular doubly uses a sentinel with direct access to front/back nodes. Locating a node by **value or index** is accounted for separately from link editing.

| Operation | Circular singly with `tail` | Circular doubly with sentinel | Reason |
|---|---|---|---|
| Peek first element | `O(1)` | `O(1)` | `tail.next` or `sentinel.next` |
| Peek last element | `O(1)` | `O(1)` | `tail` or `sentinel.prev` |
| Insert at front | `O(1)` | `O(1)` | Fixed number of link updates |
| Append at end | `O(1)` | `O(1)` | Last node already known |
| Remove from front | `O(1)` | `O(1)` | Update ring front |
| Remove from back | `O(n)` worst case | `O(1)` | Circular singly must find node before tail |
| Insert after known node | `O(1)` | `O(1)` | Can splice in place |
| Delete known node | Often needs **predecessor** | `O(1)` for valid node | Doubly has `prev` |
| Search by value | `O(n)` | `O(n)` | Traverse nodes to compare |
| Access `i`-th element | `O(n)` worst case | `O(n)` worst case | No direct address calculation like arrays |
| Traverse all `n` nodes | `O(n)` | `O(n)` | Process each node once |
| Length when maintaining `size` | `O(1)` | `O(1)` | Return updated counter field |
| Total memory | `O(n)` | `O(n)` | Nodes + links; doubly adds `prev` and sentinel |

When removing the back of a circular singly list with **only one node**, the operation is `O(1)`; the `O(n)` bound in the table is the worst case with many nodes. If circular singly is given a pointer to the **node preceding tail**, one deletion can be fast, though keeping that pointer valid across all operations becomes an additional design requirement.

**Memory:** each node of a circular singly linked list typically holds one `next` reference; circular doubly adds `prev`. A sentinel adds only `O(1)` memory, while circular doubly overall costs one extra link per node compared to circular singly. Both can exhibit worse cache locality than arrays since nodes are usually allocated individually.

**"Circular" does not automatically mean faster:** circularity models wrap-around and simplifies some edge cases. It **does not turn** indexed access from `O(n)` into `O(1)` and does not by itself speed up value search.

## 10. When Should You Use a Circular List?

### 10.1. Round-Robin Scheduling

For example, tasks `A, B, C` must be serviced in turn, returning from `C` back to `A`. A linked ring models this directly:

```text
A → B → C
↑       │
└───────┘

visit order: A, B, C, A, B, C, ...
```

In **continuous cyclic processing**, **not stopping** upon returning to the start may be intentional. However, if the requirement is "process **one round** of current tasks," you must stop upon returning to the starting node or after `size` tasks. Separating these two intents in the contract prevents accidental infinite loops.

If the number of tasks changes during processing, decide whether new tasks participate **in the current round** or only in the next round, and how to handle deleting the starting task. This is a scheduler contract issue, not just choosing `while`.

### 10.2. Circular Queues and Alternative Structures

A FIFO queue does not have to be implemented with a circular linked list. A **circular array** with `head` and `tail` (or `head` and `size`) indices also supports `O(1)` enqueue/dequeue with fixed capacity and typically better contiguous memory utilization.

Circular lists can be useful when many direct operations on stored nodes are required. If you primarily need `enqueue/dequeue`, compare against circular arrays and deque buffers before choosing.

### 10.3. Object Management Lists and Caches

A circular doubly linked list with a sentinel is convenient when a manager holds node handles and needs to move nodes, delete nodes, or insert at either end. This mechanism also relates to doubly linked lists in LRU caches.

If the input is a **key** rather than a handle, the node still must be found first. Pairing with a hash map `key → node` provides expected `O(1)` key lookup followed by `O(1)` relinking. Do not count only the relinking step and claim the entire key-based operation is `O(1)` while ignoring the lookup.

### 10.4. Circular Lists vs. Cyclic Graphs

A valid circular list has deterministic links forming **a single cycle** through all data nodes in order. Cyclic graphs are more general: a vertex can have multiple incoming/outgoing edges and multiple distinct cycles. Therefore, a circular list's traversal stopping rule ("return to `head`") cannot be applied verbatim to BFS/DFS on an arbitrary graph; graphs generally require a `visited` set or marking scheme to avoid revisiting vertices.

## 11. Traversal Bugs and How to Spot Them

| Bug | Consequence | Fix |
|---|---|---|
| Using `while current is not None` in a valid circular list | Never sees `None`; risks infinite loop | Stop upon returning to start node or reaching sentinel |
| Setting `current = head` then `while current is not head` | Processes zero nodes | Process at least once before checking return to start |
| Exiting when `current.next is head` **before** processing last node | Skips the last node | Reorder processing/check or stop after `current = current.next` |
| Comparing `current.value == head.value` to stop | Duplicate values can cause early exit | Compare node identity: `current is head` |
| Using `value is None` to detect sentinel | Data nodes may store `None`; confuses data with sentinel | Compare node identity: `current is sentinel` |
| Forgetting empty check on sentinel-free ring | Accesses `head.next` on `None` | Handle `head is None` first |
| Forgetting to update `tail` after deleting last remaining node | `head/tail/size` lose consistency | Branch separately for 0, 1, and multiple nodes |
| Forgetting to update `prev` or `next` in circular doubly | Forward/backward traversals disagree, cycle breaks | Preserve `x.next.prev is x` and `x.prev.next is x` |
| Traversing by `size` when `size` is wrong | Skips nodes or processes repeatedly | Verify `size` matches node count and returns to start |
| Deleting or changing `head` while using old `head` as stop point | May never encounter start node again | Use proper iterator API or avoid mutating while traversing |
| Assuming cycle detection proves a valid traversal path | A cycle may exclude nodes or miss `head` | Check full representation invariants, not just cycle presence |

**Distinguish from Floyd's algorithm (tortoise and hare):** Floyd's is typically used to **detect whether a cycle exists** in a list whose structure is unknown. When implementing a circular list by contract, we **already know** the required cycle shape; the task is to **traverse exactly one pass and preserve invariants**. Floyd's does not replace `head`/`sentinel`-based termination conditions, nor does it prove all nodes in the list lie in a valid ring.

## 12. Practice Questions and Hints

**Exercise 1 — One-node ring.** A circular singly linked list has only node `A`. What is `tail.next`? If using a loop that stops after returning to `head`, how many times is `A` processed?

*Hint:* `tail.next is tail`; `head is tail`. `A` must be processed **exactly once**, and only then check whether we returned to the start.

**Exercise 2 — Wrong stopping condition.** Given `A → B → C → A` and:

```python
current = head
while current is not head:
    print(current.value)
    current = current.next
```

Why is there no output? Fix it using the `while True` pattern.

*Hint:* On the very first check, `current is head`, so the condition is false. Move `print` and the `next` step before the "returned to head" comparison.

**Exercise 3 — Empty sentinel.** For a circular doubly linked list with sentinel `S` and no data, where must `S.next` and `S.prev` point? How many times does `while current is not S` run when `current = S.next`?

*Hint:* Both links point to `S`; the loop runs **0 times**.

**Exercise 4 — Append to circular singly.** List `A → B → C → A` has `tail = C`. Describe the steps to append node `D` and state the values of `tail` and `tail.next` afterward.

*Hint:* `D.next = A`, `C.next = D`, `tail = D`; then `tail.next = A`.

**Exercise 5 — Delete the only node.** A circular singly linked list stores `tail` and `size`, currently holding only node `A`. Which fields must be updated on front deletion? What goes wrong if `tail` is left pointing to the deleted node?

*Hint:* Set `tail = None` and `size = 0`. Leaving `tail` set violates the empty invariant and can cause the next append to link onto the removed node.

**Exercise 6 — Bidirectional traversal.** Given `S ⇄ A ⇄ B ⇄ C ⇄ S`, write the sequence of nodes processed when traversing from `S.next` along `next`, and from `S.prev` along `prev`. Which node acts as the stopping condition?

*Hint:* Forward: `A,B,C`; backward: `C,B,A`. Both stop **before processing `S`**.

**Exercise 7 — Middle deletion.** In a circular doubly linked list, you hold a reference to node `B` in `S ⇄ A ⇄ B ⇄ C ⇄ S`. Why can deleting `B` be `O(1)`? If you are only told "delete the element at index 1," is the whole operation still always `O(1)`?

*Hint:* Knowing node `B`, we can set `A.next = C` and `C.prev = A`. If we must locate the node by index, traversal can take `O(n)` in the worst case.

**Exercise 8 — Corrupted cycle.** A ring should be `A → B → C → A`, but due to a buggy assignment `B.next = B`. What happens when traversing from `head = A` with the condition "stop upon returning to `A`"? Which invariant is violated?

*Hint:* After `A`, it loops forever at `B` and never returns to `A`. The invariant "visit `size` distinct nodes and return to `head`" is broken.

**Exercise 9 — Choosing a structure.** A program only needs FIFO enqueue/dequeue on at most 1,024 elements, with very few middle insertions or deletions. Why might a **circular array** outperform a circular linked list?

*Hint:* Both achieve `O(1)` for enqueue/dequeue, yet a circular array pre-allocates a buffer and usually provides better memory locality without per-node allocations.

**Exercise 10 — Infinite cycling vs. single pass.** In a round-robin system, when is it right to continuously follow `next` without **stopping** upon returning to the starting node? When must you stop?

*Hint:* Run continuously when the contract is an active scheduler running until a stop signal. If the goal is merely "process each current task once," stop after exactly one round (or a fixed step count).

---

**Key Points:** A circular singly linked list connects `tail.next` to `head`; a circular doubly linked list also maintains symmetric `prev` links and often uses a sentinel to simplify the empty case and both-end operations. Traversal stopping conditions must rely on **returning to the exact starting node**, **reaching the exact sentinel**, or **completing `size` steps under accurate invariants**. Never use `null` to terminate a valid ring. Choose a representation based on insertion/deletion patterns, backward traversal needs, indexed access costs, memory, and ability to keep links consistent.
