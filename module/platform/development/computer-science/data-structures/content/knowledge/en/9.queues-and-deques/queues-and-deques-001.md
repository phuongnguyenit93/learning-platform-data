# FIFO Abstract Data Type and Enqueue–Dequeue Operations

Imagine a service counter receiving requests: whoever arrives first is served first, and whoever arrives later stands at the end of the line. A **queue** models that exact rule in a program. The operation that adds an element to the back is called **enqueue**; the operation that retrieves and removes the element at the front is called **dequeue**. This rule is named **FIFO — First In, First Out**.

Importantly, FIFO describes the **behavior of an abstract data type (ADT)**, not a mandate for a single memory layout. We can implement a queue using a circular buffer, a linked list, a deque, or another storage structure. Each representation must guarantee the same output order, though they may differ in capacity, allocation cost, operation complexity, and concurrency support.

This lesson belongs to the **Queues and Deques** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**; emphasizing invariants, operations, and time/space complexity to select the right structure for each problem. This lesson progresses from the FIFO specification to enqueue–dequeue operations, implementations, invariant verification, and real-world applications.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish the **queue ADT** from concrete implementations and state the FIFO rule accurately.
2. Describe `enqueue`, `dequeue`, `peek/front`, `is_empty`, and `size`, including pre- and postconditions.
3. Distinguish **front/head** from **rear/back/tail**, and properly handle an empty queue or a single-element queue.
4. Trace a sequence of operations and accurately determine which element is removed at each step.
5. Implement FIFO using a **circular buffer** and a **head–tail linked list**, and state the invariants of each approach.
6. Explain why `list.pop(0)` is typically O(n), whereas `deque.popleft()` or dequeue on a circular buffer can be O(1).
7. Distinguish a FIFO queue, a **deque** (double-ended queue), a LIFO stack, and a priority queue.
8. Use a queue for **BFS** graph traversal, and recognize capacity limits and synchronization requirements in real-world systems.

## 2. What Is an ADT and What Does FIFO Guarantee?

### 2.1. An Abstract Data Type Describes Behavior

An **Abstract Data Type (ADT)** specifies what operations a program can perform and what conditions the results must satisfy. An ADT does **not** necessarily dictate that data must reside on heap memory, in an array, or in pointer-linked nodes.

For a queue, the logical state is a finite ordered sequence:

\[
Q = [x_0, x_1, \ldots, x_{n-1}]
\]

Where:

- `x_0` is at the **front**: it is the next element to be removed.
- `x_{n-1}` is at the **rear**: it is the most recently added element still in the queue.
- `n` is the current number of elements, or `size`.

For example:

~~~text
                 Remove (dequeue)
                        ^
                        |
front                   |                        rear
  |                     |                          |
  v                     |                          v
[A] ------------------> [B] ---------------------->[C]
         FIFO order: A, then B, then C

Add to rear (enqueue D):
[A] -> [B] -> [C] -> [D]
~~~

The arrows here illustrate logical order, **not necessarily `next` pointers**. When a queue is stored in a circular buffer, two logically adjacent elements may even reside at opposite ends of the memory region.

### 2.2. The FIFO Invariant

Suppose two elements A and B are added sequentially, A before B, and both remain in the same FIFO queue. **B cannot be dequeued before A** without special operations outside the FIFO interface such as direct deletion of A, reordering, or element prioritization.

A precise statement:

> Among the elements remaining in the queue, an element enqueued earlier always precedes an element enqueued later.

FIFO does **not** require element values to be increasing or decreasing. If `[7, 2, 9]` is added, the removal order is `7, 2, 9`, not `2, 7, 9`.

FIFO also does **not** mean "every job is guaranteed to finish in order." A system with multiple workers may dequeue in FIFO order while jobs complete in different durations. The ADT's FIFO property only guarantees the **order of retrieval from the queue**.

### 2.3. Step-by-Step Example

Initially the queue is empty:

~~~text
enqueue(A)      [A]
enqueue(B)      [A, B]
enqueue(C)      [A, B, C]
dequeue() -> A  [B, C]
enqueue(D)      [B, C, D]
peek() -> B     [B, C, D]   (does not remove B)
dequeue() -> B  [C, D]
dequeue() -> C  [D]
dequeue() -> D  []
~~~

At the `peek()` step, the state remains unchanged. This is an important distinction between **inspecting the front element** and **removing the front element from the queue**.

## 3. Basic Operations and Pre–Post Contracts

A queue can be described through these operations:

| Operation | Purpose | Logical state after operation |
| --- | --- | --- |
| `enqueue(x)` | Add x to the rear of the queue | `[a,b] → [a,b,x]` |
| `dequeue()` | Remove and usually return the front element | `[a,b] → [b]`, returns a |
| `peek()` or `front()` | View the front element without removing it | `[a,b] → [a,b]`, returns a |
| `is_empty()` | Check whether the queue contains no elements | Returns `True` when size = 0 |
| `size()` / `len(q)` | Get the current number of elements | Does not modify state |
| `is_full()` | Check whether capacity is exhausted | Only clearly meaningful when the queue has finite capacity |

Method names vary by language and library. In some libraries `offer` denotes attempting to add and returning a success/failure result, `poll` attempts to remove and returns an empty indicator, while `remove` or `dequeue` may throw an exception if empty. **Do not infer error-handling rules from a method's name alone**; always read the API contract.

### 3.1. Enqueue Specification

The precondition for a **logically unbounded** queue is having a valid element x. For a queue with fixed capacity C, `size < C` is also required.

If the old state is `Q = [a_0, ..., a_{n-1}]`, then after a successful addition:

\[
Q' = [a_0, ..., a_{n-1}, x],
\qquad size' = size+1.
\]

Existing elements preserve their relative order. If allocation or insertion fails, a correct implementation must have an **explicit failure policy**, typically leaving the queue unchanged rather than losing data.

### 3.2. Dequeue Specification

For a non-empty queue `Q = [a_0,a_1,\ldots,a_{n-1}]`, a successful operation returns `a_0` and produces:

\[
Q'=[a_1,\ldots,a_{n-1}],
\qquad size'=size-1.
\]

It does **not** remove the most recently added element. When the queue is empty, there is no `a_0` to retrieve; the API must specify whether it **raises an error**, returns a special value, or **waits for an element to arrive** (in a concurrent/blocking queue).

### 3.3. Peek Specification

For a non-empty queue, `peek` returns `a_0` and **does not modify** `Q`, `size`, or order.

If the queue is empty, `peek` must also have a clear policy, usually raising an error or returning an empty indicator. Returning `None` as an empty indicator is safe only if `None` cannot be a valid element value; if the queue is allowed to contain `None`, this result becomes ambiguous.

### 3.4. Checking Empty and Full

`is_empty()` must reflect `size == 0`. In a buffer bounded by C, `is_full()` is equivalent to `size == C`.

**Empty** and **full** are two distinct concepts:

- Empty queue: no elements waiting to be retrieved.
- Full queue: no reserved slots left under the current limit.
- A queue can be empty while still owning an allocated buffer.
- A dynamically growing queue may fill its current buffer while still able to allocate a larger region; a fixed-capacity queue must reject or wait.

## 4. Tracing and Verifying the FIFO Rule

Before choosing a data structure, trace a sequence of operations as a logical sequence:

| Step | Operation | Return value | Queue after step |
| --- | --- | --- | --- |
| 0 | Initialize | — | `[]` |
| 1 | `enqueue(4)` | — | `[4]` |
| 2 | `enqueue(1)` | — | `[4,1]` |
| 3 | `peek()` | `4` | `[4,1]` |
| 4 | `enqueue(7)` | — | `[4,1,7]` |
| 5 | `dequeue()` | `4` | `[1,7]` |
| 6 | `enqueue(2)` | — | `[1,7,2]` |
| 7 | `dequeue()` | `1` | `[7,2]` |
| 8 | `dequeue()` | `7` | `[2]` |
| 9 | `dequeue()` | `2` | `[]` |

The order of removed elements is **4, 1, 7, 2**. That order must not be replaced by smallest-value-first or most-recently-added-first.

One way to verify correctness at the ADT level is to compare the implementation against a **logical sequence model**: every `enqueue` appends to the right of the model, every `dequeue` pops from the left, and `peek` must return the leftmost element without mutating the model.

## 5. Why a Naive Implementation Using a Python List Can Be Slow

An intuitive implementation:

~~~python
queue = []

queue.append("A")
queue.append("B")
queue.append("C")

assert queue.pop(0) == "A"
assert queue == ["B", "C"]
~~~

The result is **FIFO-correct**. However, Python's `list` is a dynamic array of references. When `pop(0)` removes the first element, the remaining references typically have to **shift left by one slot**, so `pop(0)` costs **O(n)** in the typical/worst case with n elements.

Similarly, `list.insert(0, x)` is usually O(n) due to shifting elements. `list.append(x)` is typically amortized O(1), but that **does not make `pop(0)` O(1)**.

If there are n elements and we repeatedly pop from the front until empty:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2)
\]

is the total number of element shifts in a contiguous array model. Therefore, if a FIFO queue needs continuous enqueue/dequeue on large datasets, choose a representation that does not shift all elements on front removal.

A better approach in Python is `collections.deque`.

## 6. Implementing a FIFO Queue with collections.deque

`deque` stands for **double-ended queue** — a structure that allows adding and removing at **both ends**. To use it as a FIFO queue, we **adopt a fixed convention** of adding on the right with `append` and removing on the left with `popleft`.

~~~python
from collections import deque

q = deque()

q.append("A")       # enqueue A at rear
q.append("B")       # enqueue B at rear
q.append("C")       # enqueue C at rear

assert q[0] == "A"  # inspect front element; does not remove
assert len(q) == 3

assert q.popleft() == "A"
assert q.popleft() == "B"

q.append("D")
assert list(q) == ["C", "D"]

assert q.popleft() == "C"
assert q.popleft() == "D"
assert len(q) == 0
~~~

With Python's deque, `append` and `popleft` at both ends are designed to cost **O(1)**. `len(q)` is also O(1); inspecting the front element with `q[0]` costs O(1). Accessing an **arbitrary middle position** of a deque does not share the same O(1) advantage as indexing a dynamic array: deque is not optimized for `q[i]` at arbitrary i.

If you use:

~~~python
from collections import deque

q = deque(["A", "B"])
assert q.pop() == "B"  # Pop from the right: stack-like behavior.
assert q.popleft() == "A"
~~~

then `pop()` removes from the **rear**, not the front. This is a valid deque operation but **does not match the intended FIFO usage**. Do not confuse `deque` (the double-ended structure) with `dequeue` (the operation of removing from the front of a queue).

### 6.1. Handling an Empty Queue

In Python, `deque.popleft()` on an empty deque raises `IndexError`. On an empty queue, accessing `q[0]` also raises an error:

~~~python
from collections import deque

q = deque()

if q:
    first = q.popleft()
else:
    first = None  # Just this example's handling policy.
~~~

Note that `None` can certainly be a **valid element** enqueued into a Python deque. Therefore, in your library API, returning `None` to indicate emptiness should only be used if the contract strictly forbids `None` elements, or if an additional status flag distinguishes them.

### 6.2. maxlen Is Not a "Wait Until Space Is Available" Queue

Python's deque has an optional `maxlen` parameter. When a deque with `maxlen` is full, `append` can **automatically discard the element at the opposite end**:

~~~python
from collections import deque

recent = deque(maxlen=3)
recent.extend(["A", "B", "C"])
recent.append("D")

assert list(recent) == ["B", "C", "D"]
~~~

This behavior is suitable for a **sliding window keeping the N most recent items**, but it is **not equivalent to a bounded queue that must preserve every item or reject/wait when full**. If building a task-dispatching system that must not drop jobs, do not use `deque(maxlen=C)` without deliberately accepting an old-data eviction policy.

## 7. Implementing FIFO with a Circular Buffer

### 7.1. Why Wrapping Around Is Necessary

Suppose we have a buffer with capacity C = 5. After enqueuing three elements:

~~~text
Index:   0   1   2   3   4
       +---+---+---+---+---+
       | A | B | C |   |   |
       +---+---+---+---+---+
         ^
       front = 0, size = 3
~~~

If we dequeue A then B, the first two slots can be reused:

~~~text
Index:   0   1   2   3   4
       +---+---+---+---+---+
       |   |   | C |   |   |
       +---+---+---+---+---+
                 ^
               front = 2, size = 1
~~~

Enqueue D, E, F, G:

~~~text
Index:   0   1   2   3   4
       +---+---+---+---+---+
       | F | G | C | D | E |
       +---+---+---+---+---+

front = 2, size = 5, capacity = 5
LOGICAL order from front: C, D, E, F, G
~~~

The physical order `[F,G,C,D,E]` is **not** the FIFO order. A circular buffer uses modulo indexing to wrap from the last slot back to the first slot, avoiding shifting all elements on dequeue.

### 7.2. Invariants and Index Formulas

Maintain three pieces of state:

- `data`: array with **C slots**.
- `front`: physical index of the **front element** when non-empty.
- `size`: current number of logical elements.

Invariants:

\[
0\le size\le C,\qquad 0\le front<C,\qquad C>0.
\]

The position of the i-th logical element from the front is:

\[
\operatorname{physical}(i) = (front+i)\bmod C,
\qquad 0\le i<size.
\]

The next enqueue write position when not full is:

\[
rear_{\text{next}}=(front+size)\bmod C.
\]

When dequeuing an element, update:

\[
front'=(front+1)\bmod C,\qquad size'=size-1.
\]

A separate rear variable is unnecessary when `front`, `size`, and C are already tracked. Other implementations store both `head` and `tail` along with a count or a spare empty slot to distinguish **empty** from **full**. No single formula applies to every metadata choice.

### 7.3. Python Code Demonstrating a Fixed-Capacity Queue

The following example allows enqueuing **any Python value, including `None`**. Storing `None` in unused slots is simply a choice to clear references for early object reclamation; **`size` is what determines which slots are valid**.

~~~python
class RingQueue:
    def __init__(self, capacity):
        if not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")

        self._data = [None] * capacity
        self._front = 0
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    def is_full(self):
        return self._size == len(self._data)

    def enqueue(self, value):
        if self.is_full():
            raise OverflowError("Queue is full")

        capacity = len(self._data)
        rear = (self._front + self._size) % capacity
        self._data[rear] = value
        self._size += 1

    def peek(self):
        if self.is_empty():
            raise IndexError("Cannot peek an empty queue")
        return self._data[self._front]

    def dequeue(self):
        if self.is_empty():
            raise IndexError("Cannot dequeue an empty queue")

        value = self._data[self._front]
        self._data[self._front] = None
        self._front = (self._front + 1) % len(self._data)
        self._size -= 1
        return value

    def snapshot(self):
        """For illustration only: copies logical state in O(size)."""
        capacity = len(self._data)
        return [
            self._data[(self._front + i) % capacity]
            for i in range(self._size)
        ]


q = RingQueue(3)

q.enqueue("A")
q.enqueue("B")
q.enqueue("C")
assert q.is_full()

assert q.dequeue() == "A"
q.enqueue("D")  # D is written into the newly freed slot at the start of the buffer.

assert q.snapshot() == ["B", "C", "D"]
assert q.peek() == "B"

assert q.dequeue() == "B"
assert q.dequeue() == "C"
assert q.dequeue() == "D"
assert q.is_empty()

q.enqueue(None)
assert q.peek() is None
assert q.dequeue() is None
~~~

Characteristics:

- `enqueue`: **O(1)** for a fixed buffer of capacity C when space is available.
- `dequeue`: **O(1)** when elements exist.
- `peek`, `is_empty`, `is_full`, `len`: **O(1)**.
- `snapshot`: **O(n)** time and **O(n)** space for copying n elements; not a core ADT operation.
- Buffer memory: **O(C)**, allocated at initialization.
- When full, this example **raises OverflowError**; it does not automatically grow or silently overwrite data.

If a dynamically resizable queue is needed, we can allocate a larger buffer, copy elements in **logical order starting from front**, and set `front=0`. With an exponential capacity growth policy, repeated insertions cost **amortized O(1)**, though a **single resize** can still be O(n). Distinguish that from the fixed buffer above, where every successful operation takes O(1) steps without resizing.

### 7.4. Proof of FIFO for a Circular Buffer

The key invariant is that elements at logical positions `i = 0,1,...,size-1` preserve the enqueue order of the remaining elements.

- Initially `size=0`, so the invariant holds vacuously.
- On enqueue, the new element is written at `(front+size)%C`, after all existing logical elements. Existing elements do not move; their order does not change.
- On dequeue, `data[front]` (logical element 0) is returned, and front is incremented modulo C. The remaining logical sequence is the old sequence minus its first element.
- Modulo only transforms **physical positions**, not logical order.

Hence both operations preserve the FIFO rule. No element shifting is needed after dequeue because **front advances**, rather than moving every slot's contents.

## 8. Implementing FIFO with a Head–Tail Linked List

Another approach is linking nodes together with two references:

- `head` points to the **first node** (the next element to be removed).
- `tail` points to the **last node** (where new nodes are attached).
- `size` counts the number of nodes on the linked path from head to tail.

~~~text
head                              tail
 |                                  |
 v                                  v
[A | next] -> [B | next] -> [C | None]
~~~

Enqueue attaches a new node after tail; dequeue removes head and advances head to `head.next`. No shifting of the sequence is needed.

### 8.1. Python Code

~~~python
class Node:
    def __init__(self, value):
        self.value = value
        self.next = None


class LinkedQueue:
    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def is_empty(self):
        return self.size == 0

    def enqueue(self, value):
        node = Node(value)

        if self.tail is None:
            self.head = node
            self.tail = node
        else:
            self.tail.next = node
            self.tail = node

        self.size += 1

    def peek(self):
        if self.head is None:
            raise IndexError("Queue is empty")
        return self.head.value

    def dequeue(self):
        if self.head is None:
            raise IndexError("Queue is empty")

        old_head = self.head
        self.head = old_head.next

        if self.head is None:
            self.tail = None

        old_head.next = None  # Detach the removed node's link.
        self.size -= 1
        return old_head.value


q = LinkedQueue()
q.enqueue("A")
q.enqueue("B")
assert q.peek() == "A"
assert q.dequeue() == "A"
assert q.dequeue() == "B"
assert q.is_empty()
assert q.head is None and q.tail is None

q.enqueue("C")
assert q.dequeue() == "C"
assert q.size == 0
~~~

### 8.2. Important Invariants

For a linear singly linked list:

1. **Empty queue** if and only if `head is None`, `tail is None`, `size == 0`.
2. **Non-empty queue**: both head and tail point to valid nodes; following `next` from head to tail must visit exactly `size` nodes.
3. `tail.next is None`: the link path **terminates** at tail with no cycles.
4. Nodes appear in the exact enqueue order of waiting elements.
5. After dequeuing the last element, **both head and tail** must be set to None. Updating only head can leave a stale tail that corrupts the next enqueue.

With tail available, enqueue does not need to traverse from head to the end, so it can be O(1) assuming single-node allocation takes constant time. If **only head is stored** and each insertion must traverse to the last node, enqueue becomes **O(n)**.

### 8.3. Trade-Offs vs. Circular Buffer

A linked list does not require a contiguous buffer of fixed capacity, but each node needs storage for its data and `next` field. Nodes may be scattered in memory, causing allocation overhead and non-contiguous memory access.

A circular buffer requires a contiguous buffer and a defined capacity, but can improve memory locality and avoid allocating a new node on every enqueue. Which approach to choose depends on capacity bounds, allocation frequency, memory overhead, and actual usage patterns.

## 9. Deque: Adding and Removing at Both Ends

A **deque** is a double-ended ADT. Unlike a pure FIFO queue, a deque typically supports **four** primary mutating operations:

| Operation | Result on `[A,B,C]` | Python deque example |
| --- | --- | --- |
| Add left | `[X,A,B,C]` | `appendleft("X")` |
| Add right | `[A,B,C,X]` | `append("X")` |
| Remove left | Returns A, leaves `[B,C]` | `popleft()` |
| Remove right | Returns C, leaves `[A,B]` | `pop()` |

~~~python
from collections import deque

d = deque(["A", "B", "C"])
d.appendleft("X")
d.append("Y")

assert list(d) == ["X", "A", "B", "C", "Y"]
assert d.pop() == "Y"
assert d.popleft() == "X"
assert list(d) == ["A", "B", "C"]
~~~

A deque **does not enforce** a FIFO rule if callers freely remove from both ends. It is a **more flexible** tool. When enqueuing on the right and dequeuing on the left (or enqueuing left and dequeuing right), a deque implements FIFO properly. When adding and removing at **the same end**, it can serve as a LIFO stack.

Python's deque supports adding/removing at both ends in O(1) time, making it suitable for queues and for **sliding window** problems where elements are continuously removed from the front and added at the rear.

Some deques are stored using blocks, circular arrays, or doubly linked lists; **the ADT does not mandate** a single internal representation.

## 10. How a FIFO Queue Differs from a LIFO Stack and a Priority Queue

All three data types provide insertion/removal operations, but their criterion for the **next element** differs.

| Structure | Next element removed | Example insertion order A, B, C |
| --- | --- | --- |
| **FIFO queue** | Earliest inserted element still in the queue | `A, B, C` |
| **LIFO stack** | Most recently inserted element | `C, B, A` |
| **Priority queue** | Element with highest priority under the defined order | Depends on priority, not necessarily A |
| **Deque** | Determined by which end is popped | Can be FIFO or LIFO depending on usage |

A **priority queue** is commonly implemented using a **heap**, but a priority heap does not automatically preserve FIFO order among equal-priority elements unless the structure uses a stability rule, such as `(priority, sequence_number)` pairs. Do not substitute a priority queue for a FIFO queue when arrival order must be strictly preserved.

A FIFO queue also does not inherently support O(1) lookup by key; if you need to "find the request with ID X," you may need an auxiliary hash table or secondary index. Arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs solve **different access patterns** and are not interchangeable merely because they all hold data.

## 11. FIFO in BFS: Level-by-Level Traversal

**BFS (Breadth-First Search)** explores a graph by edge distance from the starting vertex. A FIFO queue is an essential component ensuring that vertices discovered earlier are processed earlier, yielding **distance-layer** order when all edges have equal weight or when counting hops.

Suppose:

~~~text
      A
     / \
    B   C
    |  / \
    D     E

Both B and C are discovered from A.
D and E are discovered at further steps.
~~~

An **adjacency list** graph representation:

~~~python
from collections import deque


def bfs(graph, start):
    if start not in graph:
        raise KeyError("Start vertex does not exist")

    visited = {start}
    queue = deque([start])
    order = []

    while queue:
        vertex = queue.popleft()
        order.append(vertex)

        for neighbor in graph[vertex]:
            if neighbor not in visited:
                visited.add(neighbor)  # Mark immediately upon enqueue.
                queue.append(neighbor)

    return order


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D", "E"],
    "D": [],
    "E": [],
}

assert bfs(graph, "A") == ["A", "B", "C", "D", "E"]
~~~

### 11.1. Why Is FIFO Important?

- Initially the queue holds A.
- When A is dequeued, B and C are enqueued.
- Because of FIFO, B and C are processed **before** D and E, which are discovered later.
- Vertex D is discovered while inspecting B and marked immediately upon enqueue; when inspecting C, D is not enqueued again.

**BFS invariant:** before each step, the queue contains discovered-but-unprocessed vertices in order of discovery; a vertex is enqueued only once if marked when enqueued. Vertices at fewer edges away cannot be overtaken during dequeue by vertices discovered in later layers.

For a graph represented as an adjacency list, BFS runs in **O(V+E)** time and **O(V)** space for visited, the queue, and the output, assuming O(1) queue operations and expected O(1) set lookup/insertion. Here V is the number of vertices and E is the number of edges. The order of vertices **within the same layer** depends on neighbor order in the adjacency list; BFS does not enforce a unique ordering among equidistant vertices.

### 11.2. What Happens If You Use a Stack?

If you replace the FIFO queue with a LIFO stack for pending vertices, you move toward **DFS** or another traversal order, losing the level-by-level guarantee of BFS. The difference lies in the **next-element retrieval contract**, not just storage.

## 12. Bounded Queues and the Producer–Consumer Problem

In real-world systems, the work creator (**producer**) may enqueue faster than the work processor (**consumer**) can keep up.

If a queue grows unboundedly, the backlog can increase continuously and put pressure on RAM. A **bounded queue** with explicit capacity C caps the amount of queued data, forcing the system to choose a behavior when full:

1. **Reject immediately:** raise an error or return `False` if enqueue fails.
2. **Wait until space is available:** the producer blocks until a consumer removes an item.
3. **Timeout:** wait up to a specified duration before reporting failure.
4. **Drop or overwrite data:** appropriate only when business requirements allow it, such as keeping the N most recent samples; cannot be applied by default to tasks that must all be processed.

These policies are part of the **interface contract**, not an automatic consequence of the word FIFO.

### 12.1. Python's queue.Queue for Multiple Threads

`queue.Queue` in the Python standard library provides synchronized operations for inter-thread data exchange:

~~~python
from queue import Queue, Empty, Full

q = Queue(maxsize=2)

q.put("A")
q.put("B")

try:
    q.put_nowait("C")
except Full:
    pass  # Queue has reached its limit.

assert q.get_nowait() == "A"
q.task_done()

assert q.get_nowait() == "B"
q.task_done()

try:
    q.get_nowait()
except Empty:
    pass

q.join()  # No tasks remain without task_done().
~~~

**Distinguish three concepts:**

- `Queue.put`: adds a task to the queue; may block if full.
- `Queue.get`: retrieves a task; may block if empty.
- `Queue.task_done`: signals that a retrieved task has **finished processing**; `join` tracks unfinished task counts, not merely the number of items currently inside the queue.

FIFO determines the order of **removal from the queue**. It does **not** guarantee that workers finish processing in order when multiple workers run concurrently. Furthermore, when multiple producers call `put` concurrently, wall-clock call timing does not necessarily establish a business-desired "global clock order"; the system must define how successful insertions are serialized.

Do not casually replace `queue.Queue` with a shared deque lacking synchronization design when coordinated actions like "check empty then pop," "check capacity then append," condition waiting, or task lifecycle tracking are needed.

### 12.2. Backpressure and Latency

**Backpressure** is the mechanism of throttling data generation when downstream processing cannot keep up. A bounded queue can help implement backpressure by blocking, rejecting, or throttling producers.

However, a finite queue does not speed up consumers by itself. If the long-term arrival rate exceeds the long-term processing rate, the system still must scale processing capacity, throttle/shed input load, or change processing policy. FIFO guarantees retrieval order, **not** a maximum latency bound for individual tasks.

## 13. Invariants and Edge Cases

### 13.1. States to Test

| Scenario | Correct requirement |
| --- | --- |
| Newly initialized queue | `size == 0`, `is_empty() == True` |
| Enqueue one element | `front == rear` in terms of pointing to the same logical element; `size == 1` |
| Peek one element | Returns correct value without decrementing size |
| Dequeue last element | Size returns to 0; head/tail or indices updated consistently |
| Dequeue when empty | Applies documented error/wait/sentinel policy; never reads garbage slots |
| Enqueue into full buffer | Rejects/waits or resizes per contract; never writes out of bounds |
| Multiple enqueue/dequeue wrap-arounds | FIFO order preserved after modulo indices wrap back to buffer start |
| Duplicate values | Each enqueue remains distinct; duplicates are not automatically collapsed |
| Enqueue `None` if allowed | Not confused with empty state |
| Multiple producers/consumers | Properly synchronized; no lost or double-processed items from race conditions |

### 13.2. Why Must a Linked Implementation Update Both Head and Tail?

Consider a linked queue with a single node `A`:

~~~text
head -> [A | None] <- tail
size = 1
~~~

After `dequeue()`, if you only set `head = None` while leaving `tail` pointing to A, the next enqueue of B may attach B to the old A, which is **no longer reachable from head**. This is a linking bug that breaks the invariant.

The fix is to set **`head = tail = None`** when the queue becomes empty. With a circular buffer, there are no such node pointers, but you must ensure `0 ≤ size ≤ capacity` and that modulo formulas always select the right logical element.

### 13.3. Why Use Size and Capacity to Distinguish Full from Empty?

A circular array tracking only `head` and `tail` without size can hit `head == tail` in both **empty** and **full** states, depending on convention. Common solutions include:

- Storing an explicit `size` variable, as in our example.
- Keeping one slot always empty so `head == tail` exclusively means empty.
- Storing an extra `full` flag or equivalent metadata.

Choose one convention and maintain it across all insertion and removal branches. An off-by-one wrap-around bug can break FIFO ordering even when many simple initial tests pass.

## 14. Comparison Table of Implementation Choices

| Representation | Enqueue at rear | Dequeue at front | Peek front | Memory & trade-offs |
| --- | --- | --- | --- | --- |
| Python `list` with `append`/`pop(0)` | **Amortized O(1)** | **O(n)** | **O(1)** | Simple, but shifts n−1 elements on front removal |
| Fixed-capacity circular buffer | **O(1)** when not full | **O(1)** | **O(1)** | **O(C)** preallocated region; requires full policy |
| Resizable circular buffer | **Amortized O(1)** | **O(1)** without shrinking | **O(1)** | Occasional O(n) growth copy; holds spare capacity |
| Linked list with head and tail | **O(1)** under simple node model | **O(1)** | **O(1)** | **O(n)** nodes and pointers; frequent allocations, worse cache locality |
| Python `collections.deque` | **O(1)** via append | **O(1)** via popleft | **O(1)** at front | Double-ended support; not optimized for middle random access |
| Python `queue.Queue` | Depends on synchronization and full state | Depends on synchronization and empty state | API-specific rules | Built for inter-thread exchange; blocking/timeout, no O(1) wait-time guarantee |

C is capacity and n is the number of elements currently in the queue. The O(1) bounds for basic implementations assume constant-time reference reads/writes and simple node allocations. For blocking multi-threaded queues, **wait time** due to contention and producer/consumer speed mismatch can be large or unbounded; do not conflate it with data-structure mutation complexity.

**Note:** linked lists do not provide O(1) indexed lookup, and deques do not replace hash tables when key-based lookup is needed. Structure selection must follow the dominant operations of the problem.

## 15. Common Misconceptions

**"FIFO means the smallest element comes out first."** No. FIFO depends on **enqueue order**; retrieving extrema is the goal of a priority queue or heap.

**"A queue always uses a linked list."** No. Queue is an ADT; circular arrays, deques, or linked lists can all implement it properly.

**"Python list append is fast, so pop(0) must be fast too."** No. `pop(0)` shifts elements and is typically O(n).

**"A circular buffer runs out of space after a few dequeues when tail reaches the end of the array."** No, if modulo arithmetic is used properly, freed front slots are reused.

**"If a circular buffer physically stores `[F,G,C,D,E]`, F must be dequeued first."** No. Logical order starts at `front`, which may yield `C,D,E,F,G`.

**"Peek and dequeue are equivalent."** Peek only reads the front element without modifying the queue; dequeue must remove it.

**"Dequeue is deque."** Dequeue is a **verb/operation to remove an element**; deque is a **double-ended queue**, a two-ended data structure.

**"A deque is always FIFO."** A deque can be used for FIFO or LIFO; you must stay consistent about which ends are used for insertion and removal.

**"Returning None for an empty queue is safe for every element type."** No, because `None` itself can be enqueued. Use exceptions, a success flag, or a dedicated sentinel type depending on the contract.

**"A bounded deque(maxlen=N) will wait when full."** In Python's deque, `maxlen` causes **eviction at the opposite end** upon insertion; it is not a blocking queue.

**"Queue FIFO guarantees jobs finish in FIFO order."** With multiple workers, completion order can differ due to varying processing times.

**"Storing only head is enough for a linked queue with O(1) enqueue."** Without tail or another end reference, finding the insertion point may require an O(n) traversal.

## 16. Practice Exercises with Answers

### Exercise 1 — Tracing Queue State

Initially `Q=[]`. Execute sequentially: `enqueue(3)`, `enqueue(8)`, `enqueue(1)`, `dequeue()`, `enqueue(5)`, `peek()`, `dequeue()`. What do the two dequeues return and what remains in the queue?

**Answer:** The first dequeue returns 3; after adding 5, peek returns 8 without removing it; the second dequeue returns 8. Final state: **`[1,5]`**.

### Exercise 2 — Distinguishing FIFO and LIFO

Insert in order A, B, C. If using a FIFO queue, what is the removal order? If using a LIFO stack, what is the removal order?

**Answer:** FIFO: **A, B, C**. LIFO: **C, B, A**.

### Exercise 3 — Why Is pop(0) Expensive?

A Python list has 100,000 elements, and each front removal uses `pop(0)`. Why is this operation typically not O(1)? Name an alternative.

**Hint:** trailing references must shift left. Use `collections.deque` with `popleft()` or a circular array managing its own front index.

### Exercise 4 — Circular Buffer Wrapping Around

Buffer C = 4, `front=0`, `size=0`. Enqueue A, B, C; dequeue A; enqueue D then E. State the final `front`, `size`, physical slots, and FIFO order.

**Answer:** After dequeuing A, `front=1`, `size=2`. Enqueue D at index 3; E wraps into index 0. Final state: `front=1`, `size=4`, physical slots `[E,B,C,D]`, and **logical order `[B,C,D,E]`**.

### Exercise 5 — Duplicate Values in a Queue

Add `[7,7,2]` then dequeue twice. Should a duplicate 7 be automatically skipped?

**Answer:** No. A queue stores **each enqueue** as a separate element unless the problem defines a deduplication rule outside the ADT. Both dequeues return 7, leaving `[2]`.

### Exercise 6 — Linked Queue Update Bug

A LinkedQueue has a single node A as both head and tail. After dequeuing A, the code sets `head=None` but forgets `tail=None`. What bug can happen on the next enqueue?

**Answer:** Tail still points to the node that left the queue; the next enqueue may attach to the stale node and disconnect the structure from head. Both head and tail must be reset when size hits 0.

### Exercise 7 — Why Does BFS Need a Queue?

Given `A:[B,C]`, `B:[D]`, `C:[E]`, and D, E having no neighbors, in what order does BFS from A process vertices if B is listed before C? What changes if the queue is replaced by a stack?

**Answer:** With FIFO and the given neighbor order, the BFS order is **A, B, C, D, E**. A LIFO stack may dive deep into one branch before processing the rest of the current layer, losing the level-by-level BFS guarantee.

### Exercise 8 — Bounded Queue When Full

A queue of capacity 2 already holds A and B. A producer wants to enqueue C. Name three reasonable policies that **do not silently drop A or B**.

**Hint:** reject C and return an error; wait until a consumer dequeues; or wait with a timeout then report failure. Overwriting A is valid only if the application **deliberately chooses an eviction policy**, which does not satisfy preserving every job.

### Exercise 9 — Peek When None Is Valid

A queue allows enqueuing `None`. Why is an API where `dequeue()` returns `None` to signal emptiness ambiguous? Propose a fix.

**Answer:** You cannot distinguish removing a valid `None` element from an empty queue. You can raise `IndexError`, return `(success, value)`, or use a dedicated private sentinel that cannot be a valid element.

### Exercise 10 — Using a Deque as a Stack or Queue

Given `d=deque()`; call `d.append("A")`, `d.append("B")`. How does removing with `popleft()` differ from `pop()`?

**Answer:** `popleft()` returns A — FIFO under right-append/left-pop convention. `pop()` returns B — LIFO under right-append/right-pop convention.

## 17. Summary

**FIFO** is the ordering contract of the queue ADT: **the element added earlier is retrieved first** among elements still in the queue. Common operations are `enqueue` (add to rear), `dequeue` (remove and return front), `peek` (inspect front), `is_empty`, and `size`. A good queue specifies behavior when empty, when full, and when operations fail.

There are multiple ways to implement the same contract:

- **Circular buffer:** uses `front`, `size`, and modulo capacity to reuse slots, giving O(1) enqueue/dequeue when fixed and non-full. With proportional resizing, amortized O(1) analysis applies.
- **Linked list with head/tail:** O(1) rear insertion and front removal under the node-operation model, at the cost of link memory and per-node allocation.
- **Deque:** supports insertion/removal at both ends; when consistently using `append` and `popleft`, it implements FIFO efficiently, though it can also serve LIFO.
- **Concurrent/blocking queue:** can support blocking, timeouts, and task tracking; FIFO alone does not guarantee **completion** order across multiple workers.

When designing, ask: **do I need FIFO or priority**, **is capacity bounded**, **are there multiple producers/consumers**, **how tightly must latency and memory be controlled**, and **are rear additions or front removals most frequent**. The answers determine whether to use a circular buffer, linked queue, deque, or another specialized structure.
