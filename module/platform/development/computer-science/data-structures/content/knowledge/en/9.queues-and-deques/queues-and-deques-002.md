# Queue Using a Singly Linked List with Head and Tail

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Study invariants, operations, and time/space complexity to select the right structure for each problem.  
> **Chapter:** Queues and Deques

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **FIFO (First In, First Out)** rule and the contracts for **enqueue**, **dequeue**, **peek/front**, and **is_empty**.
2. Represent a queue using a **singly linked list** with two references **head** (front) and **tail** (rear), plus a **size** counter when needed.
3. Correctly update **next**, **head**, and **tail** links when inserting at the rear and removing from the front, especially in the **empty** and **single-node** states.
4. State, verify, and explain **representation invariants**, proving that operations preserve FIFO ordering.
5. Analyze why **both enqueue and dequeue are O(1)** with head and tail; distinguish this from head-only linked lists, Python lists, circular buffers, and deques.
6. Apply queues in sequential task processing and **Breadth-First Search (BFS)**, while recognizing memory overhead and limitations of singly linked implementations.

## 1. The Problem: Earlier Tasks Are Processed First

Suppose a service receives document print requests in order:

~~~text
Arrival time:           1          2          3
Request:                A          B          C

Required order:         A   ->     B   ->     C
~~~

If the service wants to respect arrival order, it needs a **queue** following the **FIFO — First In, First Out** principle. The earliest-arriving waiting element is retrieved first:

~~~text
FRONT (front/head)                             REAR (rear/tail)
       |                                            |
       v                                            v
   +-------+        +-------+        +-------+
   |   A   | -----> |   B   | -----> |   C   | -----> None
   +-------+        +-------+        +-------+
       ^                                            ^
    dequeue()                                    enqueue(D)
    removes A                                  adds after C
~~~

Upon **enqueue(D)**, the logical order becomes **A, B, C, D**. Upon **dequeue()**, **A** is returned, leaving **B, C, D**.

Core idea: **add at one end, remove at the opposite end**. This differs from a **stack** (LIFO), which adds and removes at the same top end.

## 2. Queue Is the ADT; Linked List Is the Representation

An **Abstract Data Type (ADT)** specifies what calling code is permitted to expect, without mandating a specific memory layout.

For a queue, the logical state is described by the sequence:

~~~text
Q = [q0, q1, ..., q(n-1)]

q0       : front element, enqueued earliest among remaining elements
q(n-1)   : rear element, most recently enqueued
n        : number of elements currently in the queue
~~~

Basic contract:

| Operation | Condition | Observable result | Resulting state |
| --- | --- | --- | --- |
| **enqueue(x)** | Able to accept another element | Adds x to the rear | Q' = Q followed by [x] |
| **dequeue()** | Q is non-empty | Returns q0 | Q' drops the front element |
| **peek() / front()** | Q is non-empty | Returns q0 | Q is unchanged |
| **is_empty()** | None | Returns true when n = 0 | Q is unchanged |
| **size() / len()** | None | Returns n | Q is unchanged |

When the queue is empty, **dequeue** and **peek** have no front value to return. A clear error contract is needed; the Python example in this lesson chooses **IndexError**. Fixed-capacity queues may reject enqueue when full; dynamic linked queues may fail due to out-of-memory. Those conditions do not alter the FIFO rule.

**Do not confuse:** A queue does not sort by value or priority. An important request arriving later does not automatically jump to the front if we only use FIFO.

### Why Choose a Singly Linked List?

A **node** stores data and a link to the next node:

~~~text
Node:
    value : data
    next  : next node or None
~~~

A singly linked list preserves logical order using **next** pointers/references without requiring nodes to lie contiguously in memory. For a queue, we add at **tail** and remove at **head**. Maintaining both references avoids traversing the entire list on each operation.

## 3. The Model with Head, Tail, and Size

We choose a **linear** (non-circular) list:

~~~text
head                                           tail
  |                                              |
  v                                              v
[ A | next ] ---> [ B | next ] ---> [ C | None ]
  ^                                              ^
  |                                              |
front element                                rear element

size = 3
~~~

Role of each component:

- **head:** Reference to the first node to be dequeued; **None** when empty.
- **tail:** Reference to the last node for fast enqueue; **None** when empty.
- **next:** Link from each node to the node immediately following it.
- **size:** Current number of logical nodes; keeping a counter enables O(1) length queries. Without maintaining size, counting all nodes typically requires O(n) traversal.

### Three Key States

~~~text
(1) EMPTY QUEUE
    head = None
    tail = None
    size = 0

(2) EXACTLY ONE NODE
    head --+
           v
         [ A | None ]
           ^
    tail --+
    size = 1

(3) TWO OR MORE NODES
    head -> [ A ] -> [ B ] -> [ C ] -> None
                                ^
                               tail
    size = 3
~~~

In the single-node state, **head and tail are two references to the exact same node**, not two separate nodes holding identical values.

## 4. Representation Invariants: How We Know the Queue Is Valid

Before and after any successful operation, the structure must maintain these invariants:

1. **size ≥ 0**.
2. **size = 0** if and only if **head is None** and **tail is None**.
3. If **size > 0**, both head and tail are non-None.
4. Starting from head and following next must visit **exactly size nodes** and terminate at None; there must be no cycles.
5. When non-empty, **tail is the last node reachable from head**, and **tail.next is None**.
6. The elements along the path from head to tail form the FIFO sequence; operations must not reorder waiting elements.

These invariants catch subtle bugs: a queue might still return A, B properly while **tail** points to the wrong node, causing a subsequent enqueue to lose nodes or create an unreachable branch.

In a **circular** linked list, `tail.next` may point back to `head`; that is a different representation, does **not** obey the `tail.next is None` invariant, and cannot directly reuse this lesson's pseudocode unchanged.

## 5. Enqueue: Adding a Node at the Rear

**Requirement:** Given x, create a new node containing x and place it at the rear of the queue; all existing elements preserve their order. `size` increases by exactly one.

### 5.1. Non-Empty Queue Case

Initially:

~~~text
head -> [ A ] -> [ B ] -> None
                  ^
                 tail
~~~

Adding C:

1. Create **new_node = Node(C)** with **new_node.next = None**.
2. Set **tail.next = new_node** using the **old** tail reference.
3. Set **tail = new_node**.
4. Increment size by 1.

~~~text
After enqueue(C):
head -> [ A ] -> [ B ] -> [ C ] -> None
                            ^
                         new tail
~~~

Only one **next** link at the end and the tail variable change; neither node A nor node B has to move.

### 5.2. Empty Queue Case

If **head = tail = None**, we cannot execute **tail.next = new_node** because tail holds no node.

The right operation is:

~~~text
enqueue(A) on an empty queue:

head ----+
         v
       [ A | None ]
         ^
tail ----+

size = 1
~~~

The new node is both the front and the rear, so **both head and tail** must be assigned.

### 5.3. Enqueue Pseudocode

~~~text
enqueue(x):
    new_node = Node(value=x, next=null)

    if tail == null:          # Queue is currently empty
        head = new_node
        tail = new_node
    else:
        tail.next = new_node  # Link from old tail
        tail = new_node       # Update to new tail

    size = size + 1
~~~

**Complexity:** Link updates take **O(1)** time when tail is maintained, assuming single-node allocation costs constant time; requires **O(1)** additional memory for the new node, excluding variable-sized payloads.

### 5.4. Why Does Assignment Order Matter?

Wrong:

~~~python
self._tail = new_node
self._tail.next = new_node
~~~

After the first line, **self._tail** already points to the new node. The second line makes **the new node point to itself**, leaving the old last node unlinked from the new node. This creates a self-loop and breaks the path from head.

Right:

~~~python
self._tail.next = new_node
self._tail = new_node
~~~

Alternatively, you can save **old_tail** and update through it. Core rule: **link from the old last node before reassigning tail**.

## 6. Dequeue: Removing and Returning the Front Node

**Requirement:** If the queue is non-empty, return the value of the old front element while removing that node from the queue; `size` decreases by exactly one. Remaining nodes must preserve their order.

### 6.1. At Least Two Nodes

~~~text
Before:
head -> [ A ] -> [ B ] -> [ C ] -> None
                           ^
                          tail

dequeue() returns A.

After:
head -> [ B ] -> [ C ] -> None
                  ^
                 tail
~~~

Steps:

1. Check that **head** is not None.
2. Save the **value at the old head** to return.
3. Set **head = head.next**.
4. Decrement size; if the new head is non-None, keep the old tail.
5. Remove the old front node from the structure; in manual memory management environments, handle the lifecycle of the removed node appropriately.

No list traversal is needed because head directly holds the target position.

### 6.2. Only One Node Left — The Most Critical Edge Case

~~~text
Before: head/tail -> [ A | None ], size = 1

dequeue() returns A

After:
head = None
tail = None
size = 0
~~~

Setting **head = head.next** moves head to None. However, forgetting **tail = None** leaves an invalid state:

~~~text
WRONG:
head = None
tail -> [ A | None ]    # Node A has already been removed from the queue
size = 0
~~~

A subsequent `enqueue(B)` might attach B to node A, which **no longer belongs to the queue**, while head remains None. Consequently, B becomes unreachable from head and the FIFO invariant breaks.

**Rule:** After advancing head, **if the new head is None, tail must also be set to None**.

### 6.3. Empty Queue

If head is None, there is no front element to return. Under the example contract, **dequeue() raises IndexError and leaves state unchanged**.

~~~text
dequeue():
    if head == null:
        raise EmptyQueue

    old_head = head
    value = old_head.value
    head = old_head.next
    size = size - 1

    if head == null:
        tail = null

    # In manual memory management environments,
    # free or transfer ownership of old_head per contract.
    return value
~~~

**Complexity:** O(1) operations on references and the counter, independent of the number of waiting elements. Actual object reclamation cost depends on the language and allocator.

## 7. Peek/Front, is_empty, and size

These three operations **do not mutate the structure**:

~~~text
peek():
    if head == null:
        raise EmptyQueue
    return head.value

is_empty():
    return size == 0

size():
    return n
~~~

Example:

~~~text
Q = [A, B, C]  (front -> rear)

peek()     -> returns A; Q remains [A, B, C]
peek()     -> returns A; Q remains [A, B, C]
dequeue()  -> returns A; Q becomes [B, C]
peek()     -> returns B; Q remains [B, C]
~~~

**Do not use None as an ambiguous empty signal.** If callers are allowed to **enqueue(None)**, then **peek() returning None** can be a valid result when the queue is **non-empty**. An API should choose clearly: raise an exception, return a distinct Optional/Result type, or rely on state-checking methods.

## 8. Complete Python Implementation

The following version encapsulates internal nodes and maintains **head**, **tail**, and **size**. The class does not expose node references externally; callers interact solely with **values** through the queue interface.

~~~python
class _Node:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedQueue:
    __slots__ = ("_head", "_tail", "_size")

    def __init__(self):
        self._head = None
        self._tail = None
        self._size = 0

    def enqueue(self, value):
        new_node = _Node(value)

        if self._tail is None:      # Queue is empty
            self._head = new_node
            self._tail = new_node
        else:
            self._tail.next = new_node
            self._tail = new_node

        self._size += 1

    def dequeue(self):
        if self._head is None:
            raise IndexError("dequeue from empty queue")

        old_head = self._head
        value = old_head.value
        self._head = old_head.next
        self._size -= 1

        if self._head is None:
            self._tail = None      # Removed the last node

        old_head.next = None       # Detach link from removed node
        return value

    def peek(self):
        if self._head is None:
            raise IndexError("peek from empty queue")
        return self._head.value

    def is_empty(self):
        return self._size == 0

    def __len__(self):
        return self._size

    def to_list(self):
        """For inspection/testing only; takes O(n)."""
        result = []
        current = self._head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result
~~~

### Using the Queue

~~~python
q = LinkedQueue()
assert q.is_empty()
assert len(q) == 0

q.enqueue("A")
q.enqueue("B")
q.enqueue("C")
assert q.to_list() == ["A", "B", "C"]
assert q.peek() == "A"
assert len(q) == 3

assert q.dequeue() == "A"
assert q.dequeue() == "B"
assert q.peek() == "C"
assert q.dequeue() == "C"

assert q.is_empty()
assert len(q) == 0

q.enqueue("D")               # Re-enqueue after draining completely
assert q.to_list() == ["D"]
assert q.dequeue() == "D"
assert q.is_empty()
~~~

In **dequeue**, the line **old_head.next = None** ensures the detached node no longer links to the remaining chain. Since **old_head** is an internal node and calling code retains no reference to it, this line is unnecessary to preserve FIFO in a single-threaded example; it clearly expresses node detachment. In manually managed memory languages, a dedicated node destruction/deallocation policy is required. Do not treat assigning None as immediate automatic deallocation across all runtimes.

**Limitation:** This example is **not safe for concurrent multi-threaded access** without synchronization. The correctness of single-threaded assignments does not imply the queue satisfies a thread-safe contract.

## 9. Tracing Mixed Operations

A good verification habit is recording **head**, **tail**, and **size** after each operation. Example starting from an empty queue:

| Step | Operation | Return value | Sequence from head to tail | head | tail | size |
| ---: | --- | --- | --- | --- | --- | ---: |
| 0 | Initialize | — | [] | None | None | 0 |
| 1 | enqueue(10) | — | [10] | 10 | 10 | 1 |
| 2 | enqueue(20) | — | [10, 20] | 10 | 20 | 2 |
| 3 | peek() | 10 | [10, 20] | 10 | 20 | 2 |
| 4 | dequeue() | 10 | [20] | 20 | 20 | 1 |
| 5 | enqueue(30) | — | [20, 30] | 20 | 30 | 2 |
| 6 | dequeue() | 20 | [30] | 30 | 30 | 1 |
| 7 | dequeue() | 30 | [] | None | None | 0 |
| 8 | enqueue(40) | — | [40] | 40 | 40 | 1 |

In this table, the head/tail columns show the **value stored in the referenced node** for readability; in the actual implementation, head/tail hold **node references**, not just the numbers 10/20/30/40. If two nodes share the same value, they must still be distinguished by **node identity**.

### Critical State Transitions

~~~text
EMPTY  --enqueue(A)-->  ONE NODE  --enqueue(B)-->  MANY NODES
  ^                       |                        |
  |                       | dequeue()              | dequeue()
  +-----------------------+                        v
                                            ONE OR MORE NODES
~~~

Bugs most commonly occur on **empty ↔ one-node** transitions because they affect both references simultaneously.

## 10. Checking Invariants with a Standalone Function

During study or testing, we can traverse the entire queue and verify the actual node count:

~~~python
def assert_queue_valid(q):
    assert q._size >= 0

    if q._size == 0:
        assert q._head is None
        assert q._tail is None
        return

    assert q._head is not None
    assert q._tail is not None
    assert q._tail.next is None

    current = q._head
    last = None
    count = 0

    while current is not None:
        count += 1
        assert count <= q._size, "cycle or wrong size"
        last = current
        current = current.next

    assert count == q._size
    assert last is q._tail
~~~

This function is strictly for **invariant testing**, so it intentionally reads internal fields. Because it traverses n nodes, checking costs **O(n)**; do not embed it inside every enqueue/dequeue and still claim the methods run in O(1) time.

### Edge-Case Test Suite

~~~python
def check_linked_queue():
    q = LinkedQueue()
    assert_queue_valid(q)

    # Empty: both read/remove operations fail without mutating state.
    for action in (q.dequeue, q.peek):
        try:
            action()
        except IndexError:
            pass
        else:
            raise AssertionError("Expected IndexError on empty queue")
    assert_queue_valid(q)

    # Single node: head and tail must reference the exact same node.
    q.enqueue("only")
    assert q._head is q._tail
    assert q.peek() == "only"
    assert_queue_valid(q)

    assert q.dequeue() == "only"
    assert q._head is None and q._tail is None
    assert_queue_valid(q)

    # Can re-enqueue after completely emptying.
    for x in (1, 2, 3):
        q.enqueue(x)
        assert_queue_valid(q)

    assert [q.dequeue(), q.dequeue(), q.dequeue()] == [1, 2, 3]
    assert_queue_valid(q)

    # None can be valid data; not confused with empty state.
    q.enqueue(None)
    assert not q.is_empty()
    assert q.peek() is None
    assert q.dequeue() is None
    assert q.is_empty()
    assert_queue_valid(q)


check_linked_queue()
~~~

These cases—**empty**, **single node**, **many nodes**, **drain then refill**, and **`None` values**—catch most head/tail update bugs and sentinel mistakes.

## 11. Short Proof That the Implementation Preserves FIFO

Suppose the queue is initially valid and represents the abstract sequence **Q = [q0, ..., q(n-1)]**.

### Case enqueue(x)

- If Q is empty, `new_node` is assigned to both head and tail, producing the sequence **[x]**. The invariant holds because there is a single node with **next = None**.
- If Q is non-empty, we set **old_tail.next = new_node** and then **tail = new_node**. Starting from head still traverses all previous nodes in order before reaching x. The new sequence is **Q followed by [x]**.

No old node is removed or reordered. Thus a later-arriving element never overtakes an earlier-arriving element.

### Case dequeue()

- If Q is empty, the method raises an error and leaves the structure unchanged.
- If Q has at least two elements, **q0** is returned, head advances to q1, and tail remains unchanged. The new sequence is **[q1, ..., q(n-1)]**.
- If Q has only one element, q0 is returned and both head and tail become None, yielding an empty queue.

Thus **dequeue always retrieves the element enqueued earliest among elements not yet removed**. That is the definition of FIFO.

### Case peek()

When non-empty, peek returns **head.value = q0** without modifying links or size, so it preserves FIFO order.

The operations maintain the logical sequence and invariants starting from the empty state; by induction, any valid sequence of operations produces exact queue ADT behavior.

## 12. Complexity Analysis

With n elements, assuming each node allocation is O(1) in the algorithmic model:

| Operation | Linked queue with head + tail | Linked queue with head only |
| --- | --- | --- |
| **enqueue(x)** | **O(1)** | **O(n)** if searching for the last node |
| **dequeue()** | **O(1)** | **O(1)** |
| **peek()** | **O(1)** | **O(1)** |
| **is_empty()** | **O(1)** | **O(1)** |
| **size()** | **O(1)** with counter | **O(1)** with counter; otherwise O(n) traversal |
| Full traversal | **O(n)** | **O(n)** |
| Space for n nodes | **O(n)** | **O(n)** |

### Why Does Tail Turn Enqueue from O(n) into O(1)?

If only **head** is known, appending X after the last node requires:

~~~text
current = head
while current.next != null:
    current = current.next
current.next = Node(X)
~~~

We must walk the nodes to locate the end. Keeping **tail** gives immediate access to the last node, so only **tail.next = new_node** and **tail = new_node** are needed.

**Trade-off:** An extra tail reference makes enqueue fast, at the cost of maintaining an additional invariant, especially when dequeue removes the final node.

### O(1) in the Model Does Not Mean Constant Wall-Clock Latency

An enqueue may invoke the allocator to request new memory. Allocation and object-management latency vary by OS and runtime; therefore, O(1) refers to the **number of link updates and assumed allocation cost**.

Additionally, each node typically stores payload, a **next** pointer, padding, and allocator metadata. Nodes may be scattered in memory, giving full queue traversal worse locality than a contiguous array.

## 13. Comparison with Arrays, Circular Arrays, and Deques

Different representations can obey the same **FIFO** rule while differing in memory overhead and operation speed.

| Representation | Add to rear | Remove from front | Characteristics |
| --- | --- | --- | --- |
| **Python list** with `append(x)`, `pop(0)` | Amortized O(1) | **O(n)** due to element shifting | Simple, but unsuitable for frequent front removal |
| **Singly linked list with head + tail** | **O(1)** | **O(1)** | One node/allocation per element; pointer overhead |
| **Circular array** | Typically O(1), O(n) on resize | Typically O(1) | Uses contiguous slots; requires managing head/tail indices and capacity |
| **Python's `collections.deque`** | **O(1)** at both ends | **O(1)** at both ends | Suitable for queue/deque; internal layout is a library detail |

In standard Python:

~~~python
from collections import deque

q = deque()
q.append("A")         # Enqueue at rear.
q.append("B")
assert q[0] == "A"    # Inspect front; check emptiness before using.
assert q.popleft() == "A"
assert q.popleft() == "B"
~~~

A **deque** supports insertion/removal at both ends, broader than the FIFO queue contract. When using it as a queue, callers can standardize on **append on the right and popleft on the left**.

**Do not conclude that a linked queue is always fastest** simply because both enqueue and dequeue are O(1). A circular buffer or optimized deque can reduce per-element allocations and achieve better cache locality. Actual performance should be measured on representative workloads.

## 14. How Does a Singly Linked Queue Differ from a Deque?

A **deque (double-ended queue)** supports **insertion and removal at both front and rear**:

~~~text
                DEQUE
     add/remove                      add/remove
       <---- [ A ] [ B ] [ C ] ---->
           front               rear
~~~

A **singly linked list with only head/tail** supports:

- **Add at front:** O(1), if exposed in the API.
- **Add at rear:** O(1), via tail.
- **Remove from front:** O(1), via head.
- **Remove from rear:** **typically O(n)**, because moving tail to its predecessor requires finding the node **whose next points to tail**; singly linked lists do not store `prev` links.

Therefore, **having both head and tail does not automatically make a singly linked list an O(1)-everywhere deque**. To efficiently support all four operations at both ends, consider a **doubly linked list** or a **circular array**.

This also illustrates structure selection: do not rely solely on the name "queue," but identify the exact **set of operations** your application needs.

## 15. Application: BFS Using a FIFO Queue

**Breadth-First Search (BFS)** on a graph uses a queue to process vertices in discovery order. In an **unweighted graph**, BFS finds the shortest distance by **edge count** from the start vertex to every reachable vertex.

### Graph Example

~~~text
        A
       / \
      B   C
     /     \
    D       E

Queue order:
enqueue(A)
dequeue(A), enqueue(B), enqueue(C)
dequeue(B), enqueue(D)
dequeue(C), enqueue(E)
...
~~~

Vertices B and C enter the queue before D and E; thanks to FIFO, BFS processes closer distance layers before farther ones.

### Python Code Using LinkedQueue

~~~python
def bfs_distances(graph, start):
    distances = {start: 0}
    pending = LinkedQueue()
    pending.enqueue(start)

    while not pending.is_empty():
        vertex = pending.dequeue()

        for neighbor in graph.get(vertex, []):
            if neighbor not in distances:
                distances[neighbor] = distances[vertex] + 1
                pending.enqueue(neighbor)

    return distances


graph = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "E"],
    "D": ["B"],
    "E": ["C"],
}
assert bfs_distances(graph, "A") == {
    "A": 0, "B": 1, "C": 1, "D": 2, "E": 2
}
~~~

**Why mark upon enqueue?** As soon as a vertex is first discovered, we record its distance and enqueue it. Other edges leading to the same vertex will not enqueue it again. Each vertex is enqueued and dequeued at most once.

With an **adjacency list**, BFS on a graph of V vertices and E edges takes **O(V + E)** time assuming average O(1) hash lookups for **distances**. The queue and visited/distance map require **O(V)** auxiliary space; the queue alone holds at most O(V) vertices.

**Comparison with a stack:** Replacing the queue with a stack produces **Depth-First Search (DFS)** behavior, no longer guaranteeing layer-by-layer traversal for shortest hop distances as BFS does.

## 16. Common Mistakes When Implementing a Linked Queue

### Mistake 1 — Updating Only Head When Enqueuing Into an Empty Queue

~~~python
# Wrong:
if self._head is None:
    self._head = new_node
# self._tail remains None.
~~~

The queue now holds data, yet tail does not point to the last node. The next enqueue cannot use tail properly. **Set both head and tail = new_node** when initially empty.

### Mistake 2 — Forgetting to Clear Tail After Dequeuing the Last Node

~~~python
# Wrong:
self._head = self._head.next
# If head becomes None while tail still holds the old node, the invariant is broken.
~~~

**Fix:** If the new head is None, set **tail = None**.

### Mistake 3 — Advancing Tail Before Linking

~~~python
# Wrong:
self._tail = new_node
self._tail.next = new_node
~~~

The new node points to itself; the path from head may exclude the new node. **Link the old tail to the new node first**.

### Mistake 4 — Removing from Tail Instead of Head

If you insert at tail and also remove from tail, the behavior becomes LIFO (most recent element first). Moreover, in a singly linked list, deleting tail generally requires finding its predecessor. **FIFO must dequeue at head**.

### Mistake 5 — Forgetting to Increment/Decrement Size

A successful enqueue **increments size by 1**; a successful dequeue **decrements size by 1**. `peek` leaves size unchanged. A counter bug can cause **is_empty** to lie even when head/tail are valid.

### Mistake 6 — Reading the Value After Losing the Front Node Reference

~~~python
# Conceptually wrong if old_head is no longer saved:
self._head = self._head.next
# Now there is no direct access to the old front node to return its value.
~~~

Always **save old_head or old_head.value first**, then advance head.

### Mistake 7 — Creating a Cycle or Mislinking an Old Node

If **tail.next** is no longer None after enqueue, or a node's `next` points back to an earlier node, **to_list** can loop forever. Use step-bounded invariant checks to detect this bug.

### Mistake 8 — Using None as an Ambiguous Sentinel

When `None` is valid data, dequeue cannot both return `None` to signal empty and return `None` for a real element without a way to tell them apart. Choose an unambiguous error contract.

### Mistake 9 — Assuming a Basic Queue Is Concurrent

A queue shared across threads or async tasks requires synchronization, waiting, capacity limits, and shutdown rules. The `LinkedQueue` in this lesson is strictly for **sequential environments**, with no thread-safe or lock-free guarantees.

## 17. Design Checklist for Building a Queue

**Step 1 — Confirm operations and ordering.** Is it strictly **add at rear, remove at front** per FIFO? Do you need peek, size, or double-ended deque operations?

**Step 2 — Define the empty state.** When **size = 0**, both head and tail must be None. Specify clearly how dequeue/peek fail.

**Step 3 — Define the single-node state.** Head and tail must point to the same node, and that node has `next = None`.

**Step 4 — Write assignments in a safe order.** Enqueue links **old_tail.next** before updating tail; dequeue saves the old head's value before advancing head, and clears tail if the queue becomes empty.

**Step 5 — Update the counter.** Increment/decrement size exactly once on every successful branch.

**Step 6 — Verify invariants after operation sequences.** Specifically test **enqueue → drain completely → enqueue again**; verify length, `tail.next`, FIFO order, and absence of cycles.

**Step 7 — Check operation costs.** If O(1) enqueue and dequeue are required, avoid introducing O(n) traversals into hot paths. If O(1) rear removal is needed, a singly linked list may not fit.

**Step 8 — Evaluate memory and real workload.** For very large queues, many small nodes can incur allocation overhead and cache misses; circular buffers or deques may be preferable. If arrivals outpace processing, add bounding, backpressure, or eviction per application contract.

## 18. Self-Check

**Question 1.** What is FIFO? If you execute enqueue(A), enqueue(B), enqueue(C), in what order will three successful dequeues return elements?

**Question 2.** On an empty queue, after enqueue(X), where must head and tail point? What is size?

**Question 3.** Why is enqueue O(1) with tail, whereas enqueue on a head-only list is typically O(n)?

**Question 4.** Given queue [A, B, C], after peek(), dequeue(), enqueue(D), what are the state and return values?

**Question 5.** When dequeuing the sole element, why must both head and tail be updated to None?

**Question 6.** If enqueue executes **tail = new_node** first and then **tail.next = new_node**, how does the structure break?

**Question 7.** With size = 0 while tail still points to a node, which invariant is violated? When can the bug surface?

**Question 8.** A queue holds one element with value None. How is it distinguished from an empty queue under this lesson's API?

**Question 9.** What is the dequeue complexity of a FIFO queue using a Python list with **append** and **pop(0)**? Why?

**Question 10.** Having both head and tail in a singly linked list automatically makes rear removal O(1)—true or false?

**Question 11.** In BFS on an unweighted graph, why does using a FIFO queue find shortest distances by edge count?

**Question 12.** Why does running an O(n) full invariant check inside every enqueue alter the actual complexity of the method?

**Question 13.** Write the sequence of states after enqueue(1), enqueue(2), dequeue(), enqueue(3), dequeue(), dequeue().

**Question 14.** A queue serves requests from multiple threads. Can the LinkedQueue from Section 8 be used unchanged as a thread-safe queue? Why or why not?

<details>
<summary>Answer Hints</summary>

1. **First In, First Out**; return order is **A, B, C**.
2. Head and tail both point to **node X**, `X.next = None`; `size = 1`.
3. With tail, the last node is known immediately for linking; with only head, you must traverse from front to end.
4. `peek()` returns A and leaves [A, B, C]; `dequeue()` returns A, leaving [B, C]; `enqueue(D)` produces **[B, C, D]**.
5. Because when emptied, the queue must satisfy **head = tail = None**. A stale tail breaks the invariant and can cause the next enqueue to link in the wrong place.
6. The new tail points to `new_node` and then sets `new_node.next = new_node`, creating a self-loop disconnected from the old tail.
7. Violates **size = 0 iff head = tail = None**; may cause errors on the next enqueue.
8. **is_empty()** distinguishes states; dequeue/peek on empty raise **IndexError**, whereas holding None returns **None** as a valid element.
9. **O(n)** because remaining elements must shift to remove index 0 of the list.
10. False; removing tail and updating tail to its predecessor usually requires finding the node before tail, taking O(n).
11. FIFO processes vertices in increasing order of depth from the source, so the first discovery of a vertex yields the minimum number of edges in an unweighted graph.
12. Each enqueue executes a traversal over all n nodes, making total method time O(n) even though the pointer update itself is O(1).
13. **[1] → [1, 2] → [2] → [2, 3] → [3] → []**; the three dequeues return 1, 2, 3 in order.
14. No. Updates to head/tail/next/size can interleave and violate invariants without proper synchronization and a concurrent queue contract.

</details>

## Key Takeaways

A **FIFO queue implemented with a singly linked list having head and tail** supports **enqueue at tail** and **dequeue at head** in **O(1)** link operations under the algorithmic model. **Head** identifies the next element to retrieve, **tail** allows appending new elements without traversing the entire list, and **size** tracks the logical element count.

The most critical detail is preserving **invariants across transitions between empty, one-node, and multi-node states**: when adding to an empty queue, set `head = tail = new_node`; when removing the last node, reset both head and tail to None. A singly linked queue does not automatically offer the full O(1) capability of a double-ended deque. Choose your representation based on the **required operation set**, FIFO correctness, memory cost, and time complexity of the problem.
