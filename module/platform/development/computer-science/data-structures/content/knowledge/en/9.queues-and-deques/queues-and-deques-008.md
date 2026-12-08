# Double-Ended Queue (Deque) and Four Front–Back Operations

A **double-ended queue** (*deque*, commonly pronounced "deck") is a linear data structure supporting **inserting and removing elements at both the left (front) end and the right (back) end**. A traditional FIFO queue primarily adds at the back and removes at the front; a LIFO stack primarily adds and removes at the same end. A deque generalizes both models without requiring shifting all elements after every front-end operation.

This lesson belongs to the **Queues and Deques** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We progress from specifications and invariants to two implementations—using a **circular array** and a **doubly linked list**—analyze time/space trade-offs, handle empty/full edge cases, and apply deques to queues, stacks, sliding windows, and graph traversal. The goal is mastering the **four front–back operations**, understanding why they are efficient, and selecting the right structure for real workloads.

## 1. Specification: A Sequence with Two Ends

A deque stores an ordered sequence of elements:

~~~text
        LEFT END (front)                  RIGHT END (back)
                │                              │
                ▼                              ▼
             ┌─────┬─────┬─────┬─────┐
             │  A  │  B  │  C  │  D  │
             └─────┴─────┴─────┴─────┘
                ◄── logical order ──►
~~~

A deque **does not automatically sort by value** and **does not assign priorities**. The observed order is dictated solely by insertions and removals at the left and right ends. Element A is not "smallest"; it simply sits at the **left end**.

In APIs, the two ends may be called **front/back**, **head/tail**, **left/right**, or **first/last**. This lesson uses the convention:

- **Left = front = start**.
- **Right = back = end**.
- Every operation acts on **one end of the logical sequence**, regardless of which physical memory slot holds the element.

### The Four Core Operations

| Abstract operation | Python `collections.deque` | Effect on `[A, B, C]` |
| --- | --- | --- |
| **add_front(X)**: insert at left end | **appendleft(X)** | [X, A, B, C] |
| **add_back(X)**: insert at right end | **append(X)** | [A, B, C, X] |
| **remove_front()**: retrieve & remove left end | **popleft()** | Returns A; leaves [B, C] |
| **remove_back()**: retrieve & remove right end | **pop()** | Returns C; leaves [A, B] |

Two **non-mutating inspection** operations, typically called **peek_front** and **peek_back**, are also useful, though they are not among the four core mutating operations. On a non-empty deque, inspecting either end is typically O(1).

## 2. Tracing the Four Operations in an Example

Initialize an empty deque, then execute sequentially:

~~~text
Operation                  Logical sequence (left → right) Return value
────────────────────────────────────────────────────────────────────
Initialize                 []                            —
add_back(B)                [B]                           —
add_front(A)               [A, B]                        —
add_back(C)                [A, B, C]                     —
add_front(Z)               [Z, A, B, C]                  —
remove_front()             [A, B, C]                     Z
remove_back()              [A, B]                        C
remove_back()              [A]                           B
remove_front()             []                            A
~~~

Notice that **remove_front** does not mean "take the least recently added item overall": the item leaving the left end is whichever item is **currently at the leftmost position** after the entire history of updates. Once **add_front** is used, global insertion order no longer matches ordinary FIFO queue behavior.

### Python: Direct Operations

~~~python
from collections import deque

d = deque()
d.append("B")          # ["B"]
d.appendleft("A")      # ["A", "B"]
d.append("C")          # ["A", "B", "C"]
d.appendleft("Z")      # ["Z", "A", "B", "C"]

assert list(d) == ["Z", "A", "B", "C"]
assert d.popleft() == "Z"
assert d.pop() == "C"
assert list(d) == ["A", "B"]

assert d[0] == "A"      # Inspect left end.
assert d[-1] == "B"     # Inspect right end.
~~~

**Values may repeat** and may be **`None`** if the element type permits. A deque never uses element values to tell front from back; it relies on **element counts and links/indices**.

## 3. How Do Deque, Queue, and Stack Differ?

| Structure | Insert element | Retrieve/remove element | Ordering property |
| --- | --- | --- | --- |
| **Queue** | Typically at back | From front | **FIFO**: first in, first out. |
| **Stack** | At top (can choose back) | From that same top/back | **LIFO**: last in, first out. |
| **Deque** | At front **or** back | From front **or** back | Order depends on chosen operation mix; neither FIFO nor LIFO by default. |

The same deque can serve as a queue:

~~~python
from collections import deque

fifo = deque()
fifo.append("request 1")
fifo.append("request 2")
assert fifo.popleft() == "request 1"
~~~

Or serve as a stack:

~~~python
lifo = deque()
lifo.append("action 1")
lifo.append("action 2")
assert lifo.pop() == "action 2"
~~~

**The distinction lies in the API contract**, not merely the container type. If business logic mandates FIFO, expose only `enqueue`/`dequeue`; exposing all four deque operations lets callers break ordering guarantees accidentally.

## 4. Key Invariants of a Deque

For a deque holding n elements, preserve these properties:

1. **0 ≤ size ≤ capacity** when backed by a bounded buffer; unbounded deques grow capacity as needed.
2. The logical sequence contains exactly **size** elements, each appearing at one logical position per insertion (duplicate values allowed).
3. **front** is the next element returned by **remove_front**; **back** is the next element returned by **remove_back**.
4. After any insertion or removal, the relative order of **unaffected** elements remains unchanged.
5. When empty, remove/peek operations must behave deterministically; never read an old slot as valid data.
6. When storing object references, removed slots/nodes should not retain unintended strong references.

For example, starting from **[A, B, C]**, calling **add_front(X)** must yield **[X, A, B, C]**, not **[X, C, B, A]**. A, B, and C retain their existing order.

### Empty State

An API may choose to:

- **Raise an exception** on pop/popleft/peek when empty.
- **Return an optional/result type** (*Option/Maybe/Result*) representing "no element."
- **Block waiting for a new element** if it is a concurrent blocking deque.

Python's **collections.deque** raises **IndexError** for **pop/popleft** when empty. Returning **None** to mean "no item" is ambiguous whenever a deque can legitimately store **None**. For a non-throwing *try_remove*, return a success flag or dedicated result type.

## 5. Why Not Simply Use an Array and Shift Elements?

A contiguous array gives fast indexing, yet if the structure anchors logical elements at index 0:

~~~text
Array: [A][B][C][D]

add_front(X):
  must shift A, B, C, D right and write X at index 0.
  [X][A][B][C][D]

remove_front():
  take X, then shift A, B, C, D left to fill the gap.
  [A][B][C][D]
~~~

Every front operation may shift **Θ(n)** elements. Performing n calls to **remove_front** on an n-element array by shifting left incurs total moves:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

In Python, **list.insert(0, x)** and **list.pop(0)** typically cost O(n). **list.append(x)** is amortized O(1) and **list.pop()** at the end is O(1), making `list` well-suited as a stack but poor as a queue/deque with frequent front operations.

The efficient solution for a deque is **not forcing the front element to stay at physical index 0 after every operation**. One way is a **circular buffer**; another is a **doubly linked list** with front/back pointers.

## 6. Circular Array: Logical Order Need Not Start at Slot 0

Given a buffer of capacity **C**, track:

- **head**: physical index of the left-end element when size > 0.
- **size**: count of existing elements.
- **buffer**: storage of C slots.

The **i**-th logical element from the left end lies at physical index:

\[
\operatorname{physical}(i)=(head+i)\bmod C,\qquad 0\le i<size.
\]

The position to **append at the right end** is:

\[
tail_{\text{next}}=(head+size)\bmod C.
\]

When **size = 0**, we adopt **head = 0** in the sample implementation below. With **C > 0**, modulo division is always valid. Maintaining **size** distinguishes empty from full without reserving a dedicated marker slot.

### Tracing Wrap-Around Past the End of the Buffer

~~~text
C = 6

State 1:
physical index:     0    1    2    3    4    5
buffer:          [ A ][ B ][ C ][   ][   ][   ]
head=0, size=3
Logical deque: A, B, C

remove_front twice:
buffer:          [   ][   ][ C ][   ][   ][   ]
head=2, size=1
Logical deque: C

add_back(D), add_back(E), add_back(F), add_back(G):
buffer:          [ G ][   ][ C ][ D ][ E ][ F ]
head=2, size=5
Logical deque: C, D, E, F, G

Note: element G sits in slot 0 yet is at the logical RIGHT END.
~~~

In the final state, logical indices 0..4 map to **2, 3, 4, 5, 0**. This avoids shifting n elements whenever the left end advances or the right end wraps past the buffer's end.

## 7. Formulas for All Four Operations on a Circular Array

Assume **0 < C**, **0 ≤ size ≤ C**, the buffer has room when adding, and is non-empty when removing. Write **h = head**, **n = size**:

| Operation | Physical position update | Size update |
| --- | --- | --- |
| **add_front(x)** | **h ← (h − 1 + C) mod C**, then write **buffer[h] = x** | n ← n + 1 |
| **add_back(x)** | Write **buffer[(h + n) mod C] = x** | n ← n + 1 |
| **remove_front()** | Read **buffer[h]**, clear slot, then **h ← (h + 1) mod C** | n ← n − 1 |
| **remove_back()** | Read **buffer[(h + n − 1) mod C]**, clear slot | n ← n − 1 |

If after a removal **n = 0**, resetting **head = 0** normalizes the empty state. While not required for all circular-array designs, doing so simplifies invariant checks and debugging.

**Never treat the last physical index of the array as synonymous with back.** The logical right end can sit at any slot depending on `head` and `size`.

### Full/Empty Conditions

In a design tracking `size`:

- **Empty** when **size == 0**.
- **Full** when **size == capacity**.
- Must **resize** or apply the full policy before calling add on a full deque.

In designs storing only head and tail, **head == tail** can mean either empty or full; **size**, a **flag**, or a **reserve-one-slot** convention is needed to distinguish them. Never mix formulas from different conventions in the same implementation.

## 8. Implementing a Dynamically Resizing Circular-Array Deque

The example below uses a Python list as a **fixed-length internal buffer at any given moment**. Instead of calling `list.insert(0, ...)` or `list.pop(0)`, it manages **head**, **size**, and modulo indexing directly.

~~~python
class CircularDeque:
    def __init__(self, initial_capacity=4):
        if initial_capacity < 1:
            raise ValueError("Initial capacity must be >= 1")
        self._buffer = [None] * initial_capacity
        self._head = 0
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    @property
    def capacity(self):
        return len(self._buffer)

    def _physical_index(self, logical_index):
        return (self._head + logical_index) % self.capacity

    def _grow(self):
        old_capacity = self.capacity
        new_buffer = [None] * (2 * old_capacity)
        for i in range(self._size):
            new_buffer[i] = self._buffer[self._physical_index(i)]
        self._buffer = new_buffer
        self._head = 0

    def append(self, value):
        if self._size == self.capacity:
            self._grow()
        index = self._physical_index(self._size)
        self._buffer[index] = value
        self._size += 1

    def appendleft(self, value):
        if self._size == self.capacity:
            self._grow()
        self._head = (self._head - 1) % self.capacity
        self._buffer[self._head] = value
        self._size += 1

    def popleft(self):
        if self.is_empty():
            raise IndexError("popleft from empty deque")
        value = self._buffer[self._head]
        self._buffer[self._head] = None  # Drop old reference.
        self._head = (self._head + 1) % self.capacity
        self._size -= 1
        if self.is_empty():
            self._head = 0
        return value

    def pop(self):
        if self.is_empty():
            raise IndexError("pop from empty deque")
        index = self._physical_index(self._size - 1)
        value = self._buffer[index]
        self._buffer[index] = None
        self._size -= 1
        if self.is_empty():
            self._head = 0
        return value

    def peekleft(self):
        if self.is_empty():
            raise IndexError("Deque is empty")
        return self._buffer[self._head]

    def peekright(self):
        if self.is_empty():
            raise IndexError("Deque is empty")
        return self._buffer[self._physical_index(self._size - 1)]

    def to_list(self):
        return [
            self._buffer[self._physical_index(i)]
            for i in range(self._size)
        ]


d = CircularDeque(initial_capacity=2)
d.append("B")
d.appendleft("A")
assert d.to_list() == ["A", "B"]

d.append("C")         # Full -> doubles capacity from 2 to 4.
d.appendleft("Z")
assert d.to_list() == ["Z", "A", "B", "C"]
assert d.capacity == 4
assert d.peekleft() == "Z" and d.peekright() == "C"

assert d.popleft() == "Z"
assert d.pop() == "C"
assert d.to_list() == ["A", "B"]
assert d.popleft() == "A"
assert d.pop() == "B"
assert d.is_empty()

d.append(None)        # None is valid data, not an empty marker.
assert d.popleft() is None
assert d.is_empty()
~~~

**Why must capacity growth copy in logical order?** When `head != 0`, stored elements can wrap past the end of the array. You cannot copy the physical array verbatim and arbitrarily reset `head = 0`; you must copy **buffer[(head+i) mod old_capacity]** for `i` from 0 to `size−1`.

In the example, **_grow** places all elements into **[0, size)** of the new buffer and sets `head = 0`. Both front and back insertions continue working with the exact same formulas afterward.

## 9. Cost Analysis of a Circular-Array Deque

When space remains in the buffer, every front/back operation performs a constant number of additions, modulos, slot accesses, and metadata updates:

- **add_front / add_back**: O(1) when no resize is needed.
- **remove_front / remove_back**: O(1) when not shrinking the buffer.
- **peek_front / peek_back**: O(1).
- **Iterating n elements**: O(n).
- **Copying n elements to grow capacity**: O(n) for that growth step.

If capacity **doubles when full**, resizes from 1 up to n elements copy a total bounded by the geometric series:

\[
1+2+4+\cdots < 2n.
\]

Hence, over n insertions from empty, total relocation cost from growth is O(n), making the amortized cost per insertion **O(1)**. This holds regardless of whether insertions occur on the left, right, or interleaved: each growth copies the **entire logical sequence** once.

| Operation | Typical time | Cost-spike case | Auxiliary space |
| --- | --- | --- | --- |
| Add left/right | **Amortized** O(1) | O(n) on buffer resize | O(n) temporary during growth |
| Remove left/right | O(1) without shrinking | Differs if shrinking policy is added | O(1) |
| Peek left/right | O(1) | Empty deque raises error | O(1) |
| Access item at logical index i in **this circular array** | O(1) via modulo | Does not mean every deque library gives O(1) middle access | O(1) |
| Traverse entire deque | O(n) | Memory access may wrap past end | O(1) beyond output if streamed |

**Memory:** with n active elements, the buffer requires **capacity ≥ n** slots. When doubling without shrinking, capacity reflects the **historical peak size**, not just current n. You may shrink when `size` falls below a low threshold, but **never shrink right at half capacity only to expand on the next insertion**, as oscillating add/remove operations can trigger continuous copying. Leave sufficient hysteresis between shrink and grow thresholds.

### Clearing Slots After Removal

In a buffer storing **object references**, merely decrementing `size` without setting **buffer[index] = None** leaves a logically removed element retained in the buffer, ineligible for garbage collection even if nothing else references it. That is why the implementation **clears the exact popped physical slot**.

Because the buffer is circular, the active region is not necessarily **[0, size)**. You cannot simply clear slots from **size to capacity** like a contiguous dynamic array anchored at 0; you must rely on **head**, **size**, and **modulo**.

## 10. Alternative Implementation: Doubly Linked List

With a **singly linked list**, front insertion and front removal are O(1), and rear insertion is O(1) if `tail` is maintained; however, rear removal typically requires finding the node **before tail**, costing O(n). To support **all four operations in O(1)** with node links, the standard choice is a **doubly linked list** with access to both ends.

A clean variant uses a **circular sentinel**:

~~~text
Empty deque:
          sentinel.next = sentinel
          sentinel.prev = sentinel

Deque [A, B, C]:

          sentinel ⇄ A ⇄ B ⇄ C
              ▲               │
              └───────────────┘

          front = sentinel.next (A)
          back  = sentinel.prev (C)
~~~

The sentinel node **holds no data element**. When empty, both `next` and `prev` of the sentinel point to itself. When populated, nodes form a doubly linked ring through the sentinel.

### Inserting a Node Between Two Known Nodes

~~~text
insert_between(left, right, x):
    node = new Node(x)
    node.prev = left
    node.next = right
    left.next = node
    right.prev = node
~~~

To **add left**, insert between **sentinel** and **sentinel.next**. To **add right**, insert between **sentinel.prev** and **sentinel**. When removing the front or back node, re-link its two neighbors directly.

### Python Example

~~~python
class LinkedNode:
    def __init__(self, value=None):
        self.value = value
        self.prev = None
        self.next = None


class LinkedDeque:
    def __init__(self):
        self._sentinel = LinkedNode()
        self._sentinel.prev = self._sentinel
        self._sentinel.next = self._sentinel
        self._size = 0

    def __len__(self):
        return self._size

    def _insert_between(self, left, right, value):
        node = LinkedNode(value)
        node.prev = left
        node.next = right
        left.next = node
        right.prev = node
        self._size += 1

    def appendleft(self, value):
        s = self._sentinel
        self._insert_between(s, s.next, value)

    def append(self, value):
        s = self._sentinel
        self._insert_between(s.prev, s, value)

    def _remove_node(self, node):
        s = self._sentinel
        if node is s:
            raise IndexError("Deque is empty")
        node.prev.next = node.next
        node.next.prev = node.prev
        self._size -= 1
        value = node.value
        node.prev = None
        node.next = None
        node.value = None
        return value

    def popleft(self):
        return self._remove_node(self._sentinel.next)

    def pop(self):
        return self._remove_node(self._sentinel.prev)

    def to_list(self):
        result = []
        current = self._sentinel.next
        while current is not self._sentinel:
            result.append(current.value)
            current = current.next
        return result


d = LinkedDeque()
d.append("B")
d.appendleft("A")
d.append("C")
assert d.to_list() == ["A", "B", "C"]
assert d.popleft() == "A"
assert d.pop() == "C"
assert d.to_list() == ["B"]
assert d.pop() == "B"
assert len(d) == 0 and d.to_list() == []
~~~

### Doubly Linked List Invariants

For every node in the ring, including the sentinel:

\[
x.next.prev=x,\qquad x.prev.next=x.
\]

When empty, **sentinel.next is sentinel** and **sentinel.prev is sentinel**; when non-empty, **size** must equal the number of data nodes visited from `sentinel.next` up to just before `sentinel`.

All four end operations of `LinkedDeque` perform **O(1) pointer updates** without shifting n elements; every insertion **allocates a new node**. Total space is **O(n)** plus two `prev/next` references and allocator overhead per node. Compared to a circular array, node-based storage never relocates the whole sequence when growing, though traversal typically exhibits poorer cache locality.

**Note:** clearing **node.value = None** upon removal prevents any lingering reference to a detached node from retaining its payload; this is a policy choice of this sample code. If callers were permitted to hold node handles and read values after detachment, the API would specify that instead of clearing automatically.

## 11. Comparing Circular Array, Doubly Linked List, and Python `deque`

| Criterion | Custom circular array | Doubly linked list | Python `collections.deque` |
| --- | --- | --- | --- |
| Insert/remove at both ends | Amortized O(1) under exponential growth | O(1) link operations | Efficient O(1) near both ends per standard contract |
| Resizing | Occasional large buffer allocation and O(n) copy | Per-node allocation | Managed internally by library container |
| Arbitrary indexed access | O(1) in this circular-array example | O(n) | Fast near ends; middle access can be O(n) |
| Sequential traversal | Good locality across contiguous segments | Separate nodes, pointer chasing | Depends on internal block layout |
| Spare memory | May hold `capacity > size` | Pointer overhead per node | Internal block/metadata overhead |
| Capacity control | Must implement full/shrink/grow policy | Unbounded unless capped explicitly | Optional **maxlen** parameter |
| Implementation/testing | Must get `head`, `size`, modulo, resize right | Must get `prev/next` and sentinel right | Standard library API; far less error-prone |

Do not assume every language implements a deque as a single circular buffer. For example, a library may use **linked blocks of elements** to reduce full copies while keeping end operations fast. Physical layout is an implementation detail; the **abstract contract** remains four end operations.

In Python, **collections.deque** fits workloads needing frequent **appendleft/popleft**; **list** is simpler and offers O(1) indexed middle access when primarily operating at the back or indexing randomly.

## 12. Bounded-Length Deques and Full-Buffer Policies

A **fixed-capacity deque** must define what happens when inserting while full:

1. **Reject/exception:** refuse insertion; appropriate when data loss is forbidden.
2. **Block waiting for space:** used in concurrent designs/backpressure.
3. **Evict from the opposite end:** retain a sliding window of the latest items per policy.
4. **Drop elements by other business rules:** requires explicit specification; no longer standard default deque behavior.

Python supports **deque(maxlen=k)**. When full, **append on the right** automatically drops the leftmost element; **appendleft on the left** drops the rightmost element.

~~~python
from collections import deque

recent = deque(["A", "B", "C"], maxlen=3)

recent.append("D")
assert list(recent) == ["B", "C", "D"]

recent.appendleft("Z")
assert list(recent) == ["Z", "B", "C"]
~~~

This is an **intentional data-eviction policy**. It excels at keeping the latest **k** events, yet is **unsuitable** for transactional queues where every item must be processed. If business logic demands raising an error instead of automatic eviction, never use `maxlen` assuming nothing gets dropped.

**Distinction:** the maximum length declared in the API does not necessarily equal the **current internal storage capacity**. A container may retain spare block storage or use a different layout.

## 13. Application 1: Processing BFS in FIFO Order

Graph **BFS** (*breadth-first search*) needs a queue to process vertices layer by layer in edge distance. A deque acts as a queue using two operations:

- **append(vertex)**: enqueue newly discovered vertex at the back.
- **popleft()**: dequeue the longest-waiting vertex from the front.

~~~python
from collections import deque

def bfs_order(adjacency, start):
    if start not in adjacency:
        raise KeyError("Start vertex does not exist")

    visited = {start}
    waiting = deque([start])
    order = []

    while waiting:
        vertex = waiting.popleft()
        order.append(vertex)
        for neighbor in adjacency[vertex]:
            if neighbor not in visited:
                visited.add(neighbor)
                waiting.append(neighbor)

    return order


graph = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A"],
    "D": ["B"],
}
assert bfs_order(graph, "A") == ["A", "B", "C", "D"]
~~~

Assuming a valid adjacency list and marking each vertex **immediately when enqueued**, each vertex is enqueued and dequeued at most once. BFS on an adjacency list runs in **O(V + E)** time and **O(V)** space for `visited` and the queue, excluding the graph itself.

**Why not use Python `list.pop(0)`?** On long queues, `pop(0)` shifts remaining elements, making it O(n). A deque keeps front removal efficient without per-vertex array shifting.

## 14. Application 2: 0–1 Priority Queue Using Both Ends

In **0–1 BFS**, graph edges have weights strictly **0 or 1**. A deque prioritizes paths increasing cost by **0** ahead of paths increasing cost by **1**:

- When finding a shorter path over a weight-**0** edge, push the vertex to the **left front** via **appendleft**.
- When finding a shorter path over a weight-**1** edge, push the vertex to the **right back** via **append**.
- Always **popleft** the next candidate to process.

~~~text
Processing u with dist[u] = d:

u --0--> v:  dist[v] may become d       -> appendleft(v)
u --1--> w:  dist[w] may become d + 1   -> append(w)

The deque prioritizes closer candidates first,
without needing a general min-heap for just two weights 0/1.
~~~

An example handling stale entries by storing associated distances:

~~~python
from collections import deque

def zero_one_bfs(adj, source):
    if source not in adj:
        raise KeyError("Source vertex does not exist")

    dist = {vertex: float("inf") for vertex in adj}
    dist[source] = 0
    pending = deque([(source, 0)])

    while pending:
        vertex, known_distance = pending.popleft()
        if known_distance != dist[vertex]:
            continue  # Stale entry superseded by a better path.

        for neighbor, weight in adj[vertex]:
            if weight not in (0, 1):
                raise ValueError("0-1 BFS only supports weights 0 or 1")
            candidate = known_distance + weight
            if candidate < dist[neighbor]:
                dist[neighbor] = candidate
                if weight == 0:
                    pending.appendleft((neighbor, candidate))
                else:
                    pending.append((neighbor, candidate))
    return dist


weighted = {
    "A": [("B", 1), ("C", 0)],
    "B": [("D", 0)],
    "C": [("B", 0), ("D", 1)],
    "D": [],
}
assert zero_one_bfs(weighted, "A")["D"] == 0
~~~

In this example, path **A → C → B → D** has total weight 0. A deque works because there are only two edge-cost tiers; for arbitrary non-negative weights, **Dijkstra's algorithm with a priority queue/heap** is the general choice.

**The 0–1 BFS invariant** differs from an ordinary FIFO queue: `appendleft` deliberately places lower-distance candidates at the front. Thus the deque no longer operates strictly first-come, first-served.

## 15. Application 3: Sliding Window Maximum Using a Monotonic Deque

Given an array **a** and a contiguous window of **k** elements, find the **maximum value** in each window.

Example:

~~~text
a = [1, 3, -1, -3, 5, 3, 6, 7], k = 3

[ 1,  3, -1] -> 3
[ 3, -1, -3] -> 3
[-1, -3,  5] -> 5
[-3,  5,  3] -> 5
[ 5,  3,  6] -> 6
[ 3,  6,  7] -> 7

Result: [3, 3, 5, 5, 6, 7]
~~~

Computing **max(a[i:i+k])** independently per window can take O(nk) time. A **monotonic deque** stores **indices** of candidates whose values are **decreasing from left to right**.

For each new **right** index:

1. **popleft** indices outside the window: **index ≤ right − k**.
2. **pop** from the right end any candidates whose values are **≤ a[right]**, since the newer item is both greater/equal and appears later, meaning older candidates can never be the maximum of any future window containing the new item.
3. **append(right)**.
4. Once at least k items have been seen, the maximum is **a[dq[0]]**.

~~~python
from collections import deque

def sliding_window_max(a, k):
    if not (1 <= k <= len(a)):
        raise ValueError("invalid k")

    candidates = deque()  # Stores indices, not values.
    result = []

    for right, value in enumerate(a):
        # Drop positions that slid out of the window.
        while candidates and candidates[0] <= right - k:
            candidates.popleft()

        # Keep candidate values strictly decreasing from left to right.
        while candidates and a[candidates[-1]] <= value:
            candidates.pop()

        candidates.append(right)

        if right >= k - 1:
            result.append(a[candidates[0]])

    return result


nums = [1, 3, -1, -3, 5, 3, 6, 7]
assert sliding_window_max(nums, 3) == [3, 3, 5, 5, 6, 7]
~~~

### Why Is Total Time Still O(n) Despite the While Loops?

Each index is **appended once**. It can be **popped** from the right or **popleft**ed upon expiring, yet once it leaves the deque it **never returns**. Thus total removals never exceed n; the entire algorithm runs in **O(n)** time with **O(k)** auxiliary space for the deque (excluding output).

This is a textbook example where **all four end-operations pay off**: adding new elements on the right, evicting weaker candidates on the right, dropping expired indices on the left, and reading the maximum on the left.

**Note:** a monotonic deque does not retain **every element** in the window. It maintains a **candidate set with its own invariant**; you cannot swap in a plain FIFO queue and expect O(1) max queries without extra metadata.

## 16. Application 4: Reading from Both Ends and Checking Symmetry

A simple use case is **comparing the first and last elements** of a sequence and discarding both. For example, checking whether a token sequence is symmetric:

~~~python
from collections import deque

def is_symmetric(tokens):
    work = deque(tokens)
    while len(work) > 1:
        if work.popleft() != work.pop():
            return False
    return True


assert is_symmetric(["A", "B", "C", "B", "A"])
assert not is_symmetric(["A", "B", "C"])
assert is_symmetric([])
~~~

This function takes **O(n) time and O(n) space** because it builds a deque from the input, then pops from both ends. If the source is already an array with O(1) indexing, two **left/right** pointers perform the same check in **O(1) auxiliary space** without allocating a deque.

For **displayed Unicode strings**, "character symmetry" requires clarifying whether comparison operates on bytes, code points, or grapheme clusters. The example checks **symmetry of the supplied tokens**, without handling Unicode normalization.

## 17. Typical Implementation and Usage Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Using **list.pop(0)** for large queues | Shifts many elements; can cost O(n) per step | Use `deque` or a suitable circular buffer. |
| Confusing **front** with physical index 0 | Returns wrong element once `head` moves | Track **head** and apply modulo mapping. |
| Confusing **back** with last physical buffer slot | Reads wrong slot when data wraps around | Use **(head + size − 1) mod capacity**. |
| Forgetting to increment/decrement `size` | Empty/full checks or next write slot break | Enforce invariant **0 ≤ size ≤ capacity**. |
| Failing to copy in logical order on capacity growth | Sequence reverses or scrambles after resize | Copy for `i` from 0 to `size−1`; set new `head = 0`. |
| Forgetting to clear popped slot | Retains references to removed objects | Clear the exact popped physical slot. |
| Treating **head == tail** as always empty | Confuses empty with full | Consistently use `size`/flag or a reserve-one-slot convention. |
| Forgetting to update **prev** in a doubly linked list | Breaks subsequent front/back removals | Verify bidirectional links after every mutation. |
| Including sentinel in returned data | Corrupted traversal or fake items when empty | Stop iteration at sentinel; exclude sentinel from `size`. |
| Using **maxlen** without understanding eviction | Drops items that should have been processed | Use auto-eviction only when business rules allow it. |
| Assuming a deque finds min/max in O(1) just because it has two ends | Confuses end access with value queries | Use a monotonic deque/metadata or priority structure per spec. |
| Assuming multi-step operations are concurrently safe | State changes between check and mutation | Read API thread-safety contract; add synchronization if needed. |

## 18. Testing the Four Operations and Invariants

To test a custom deque, compare it against a **plain list as a reference model**. Even though the list is O(n) on the left end, it is simple and ideal as a test oracle:

~~~python
def check_deque(operations):
    actual = CircularDeque(initial_capacity=2)
    reference = []

    for operation in operations:
        action = operation[0]

        if action == "add_front":
            actual.appendleft(operation[1])
            reference.insert(0, operation[1])
        elif action == "add_back":
            actual.append(operation[1])
            reference.append(operation[1])
        elif action == "remove_front":
            if reference:
                assert actual.popleft() == reference.pop(0)
        elif action == "remove_back":
            if reference:
                assert actual.pop() == reference.pop()
        else:
            raise ValueError("Unsupported operation")

        assert len(actual) == len(reference)
        assert actual.to_list() == reference
        assert actual.is_empty() == (len(reference) == 0)


check_deque([
    ("add_back", "A"),
    ("add_front", "B"),
    ("add_back", "C"),
    ("add_front", "D"),   # May trigger resize.
    ("remove_front",),
    ("add_back", None),   # None payload is valid.
    ("remove_back",),
    ("remove_front",),
    ("add_front", "Z"),
    ("remove_back",),
    ("remove_front",),
    ("remove_back",),
])
~~~

**Essential test cases:**

- Empty deque → add one item left/right → remove from same or opposite end → empty again.
- Insert **C + 1** items consecutively to force capacity growth.
- Advance **head** across the last slot back to 0 multiple times.
- Mix **appendleft**, **append**, **popleft**, **pop** so the logical sequence wraps around repeatedly.
- Insert **None**, `0`, and duplicates; never mistake them for "empty slots."
- For sentinel-based deques: verify **sentinel.next.prev is sentinel**, **sentinel.prev.next is sentinel**, and accurate size after removing the last element.
- For bounded deques: test full state under the **exact business policy** and verify which item is kept vs. dropped.

Do not verify state after just **one operation**. A corrupted head/tail update may stay hidden initially and surface only after several interleaved insertions and removals.

## 19. When to Choose a Deque Over Other Structures

| Workload | Candidate choice | Reason |
| --- | --- | --- |
| Insert and remove only at the back | **Dynamic array/stack** | Simpler API, efficient back access. |
| Only enqueue on right and dequeue on left | **Queue**, often backed by deque | Preserves FIFO; hides the other two operations. |
| Frequent insertions and removals at **both ends** | **Deque** | Efficient four front/back operations. |
| Random indexed access in the middle | **Array/dynamic array** | Typically O(1) at any index; Python deque is poor for frequent middle indexing. |
| Insert/delete at an arbitrary node **given its reference** | **Doubly linked list** | Re-linking nodes is O(1), though locating the node may still be O(n). |
| Retrieve element with **min/max priority** | **Heap/priority queue** | Operates by priority, not sequence ends. |
| Exact lookup by key | **Hash table** | Expected O(1) key lookup under suitable assumptions. |
| Level-order graph traversal | **Queue/deque + visited** | Tracks exploration order while the graph holds edge relations. |
| Sliding-window max/min | **Monotonic deque** | Maintains extrema candidates from both ends in O(n) total time. |

A deque does not replace every linear structure. If you need **frequent middle access**, a deque offers no clear advantage; for **keyed queries**, hash tables or trees fit better; for **priority extrema**, heaps or dual-extrema structures fit better.

## 20. Design Process for a Deque Problem

1. **Lock down the contract:** are all four operations needed, or just queue/stack? Are peek, iteration, indexing, or length bounds needed?
2. **Define the two ends:** what do front/left and back/right mean? Is there a special ordering policy like monotonic deque or 0–1 BFS?
3. **Specify empty/full behavior:** raise error, return optional result, block, or evict old items? Never leave it implicit.
4. **Choose representation:** circular array for cache locality and indexing; doubly linked list for per-node allocation and end links; standard library when custom code isn't required.
5. **Write invariants:** `size/head/capacity` and modulo formulas, or `prev/next/sentinel` in a doubly linked list.
6. **Verify reference cleanup and lifetimes:** on removal, popped items should not remain retained by spare buffer slots or detached nodes.
7. **Analyze costs:** O(1) at both ends, **amortized O(1)** on resize; memory by `n/capacity` and growth spikes.
8. **Test operation sequences:** empty → one item → empty, crossing buffer boundaries, resizing mid-`appendleft`, duplicates, and bounded policies.

### Self-Check Questions

1. What are the four core mutating operations of a deque? Which end does each affect, and what does it return?
2. Why is a deque not automatically a FIFO queue if the application uses **appendleft**?
3. Starting with logical deque [A, B, C], what do **appendleft(X)**, **pop()**, **popleft()** return in sequence, and what remains?
4. In a circular buffer of capacity 8, **head = 6**, **size = 4**. Which physical indices hold the four logical elements? Where does the next right-side insertion go?
5. Why can growing capacity by copying the physical buffer verbatim and setting `head = 0` scramble the order?
6. Why can insertions at both ends be **amortized O(1)** even though an occasional resize copies O(n) elements?
7. In a singly linked list with head/tail, why is **remove_back** typically O(n)? What does adding `prev` improve?
8. When a deque using **maxlen** is full, which item does **append** discard? Which business scenarios forbid using this mechanism?
9. Does a monotonic deque store **values or indices** in the sliding-window example? Why is the total number of `pop/popleft` operations still O(n)?
10. When can a deque replace a queue, and when should a heap be used instead of a deque?

**Key Takeaways:** A deque models a **sequence accessible at both ends**, with four operations: **add left, add right, remove left, remove right**. A circular array uses **head, size, and modulo** to update both ends without shifting all data; a doubly linked list uses **prev/next and head/tail or a sentinel** to link and unlink nodes at both ends. Both approaches achieve O(1) per end operation under suitable models (resizing array additions are amortized O(1)). Choose a deque when workloads truly require both ends, and always uphold **logical order, empty/full handling, link invariants, and element lifetimes**.
