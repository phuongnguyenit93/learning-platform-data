# Queues, Double-Ended Queues, and Circular Buffers

When a learning platform receives grading requests, processes progress events, or dispatches notifications, both processing order and memory usage matter. The system must know **which request arrived first**, whether items may be added/removed at both ends, and what happens when requests arrive faster than they are processed. Three directly related concepts are the **queue**, **double-ended queue** (*deque*), and **circular buffer** (*ring buffer*).

A queue is an **abstract data type** describing an entry–exit rule. A deque extends operations to both ends. A circular buffer is a **fixed-capacity storage organization**, commonly used to implement a queue or deque without shifting elements after each removal. They are closely related yet **not synonymous**.

This lesson belongs to the **Data Structures** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, a curriculum building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity, while connecting concepts to operating systems, networks, databases, and real-world problems.

## 1. Learning Objectives

After this lesson, you can:

1. State precisely the **FIFO** rule, the `enqueue`, `dequeue`, and `peek` operations, and full/empty conditions.
2. Distinguish **queue** from **stack** (LIFO), **deque**, and **priority queue**.
3. Explain why `list.pop(0)` in Python can cost `O(n)`, whereas `collections.deque.popleft()` costs `O(1)` at both ends.
4. Trace a **circular buffer** using `head`, `tail`, `size`, `capacity`, and modulo arithmetic.
5. Implement a circular queue that **does not overwrite when full**, treats `None` as valid data, and preserves FIFO order.
6. Compare full-queue policies: **reject**, **block**, **drop newest**, **drop oldest**, and **grow capacity**.
7. Apply queues in **BFS**, **producer–consumer** pipelines, event handling, networking, and logging.
8. Design invariant-based tests, and analyze time, space, and limitations of each implementation.

## 2. Queue: The FIFO Rule

A **queue** is an abstract data structure supporting adding elements at the **back** (*rear/tail*) and removing elements from the **front** (*front/head*). The element that enters first leaves first: **FIFO — First In, First Out**.

Suppose three requests arrive:

```text
Arrival order: A, then B, then C

Front                          Rear
  ↓                              ↓
[ A ]  [ B ]  [ C ]
  ↑
dequeue removes A first

After dequeue: [ B ] [ C ]
```

Without prioritization, cancellation, or reordering, the queue returns `A`, then `B`, then `C`. "FIFO" describes the **relative order of elements remaining in the queue**, not an automatic promise about job completion times: an earlier task may take longer to run than a later task if executed concurrently.

### 2.1. Standard Operations

| Operation | Meaning | Mutates state? |
| --- | --- | --- |
| `enqueue(x)` | Add x to the rear of the queue | Yes |
| `dequeue()` | Get **and remove** the front element | Yes |
| `peek()/front()` | Inspect the front element without removing it | No |
| `is_empty()` | Is the queue empty? | No |
| `size()/len()` | Number of elements currently stored | No |
| `is_full()` | Is the queue full? | No; meaningful only when bounded |

The **error contract** must be defined: does calling `dequeue` or `peek` when empty throw an exception, return a special value, or wait? Does `enqueue` when full reject, wait, or overwrite? There is no single handling rule for every application.

### 2.2. FIFO Differs from LIFO

A **stack** uses **LIFO — Last In, First Out**. Adding A, B, C:

| Structure | Removal order | Principle |
| --- | --- | --- |
| Queue | A, B, C | First in, first out |
| Stack | C, B, A | Last in, first out |

A stack is typically implemented with `append` and `pop` at the same end. A queue must remove at the opposite end from where it inserts, or use a storage scheme that avoids shifting elements.

## 3. From Business Description to Data Contract

Suppose a service receives requests:

```text
request-101: grade learner A
request-102: grade learner B
request-103: grade learner C
```

With a **single worker** processing sequentially, a FIFO queue yields the job intake sequence 101 → 102 → 103. Distinguish, however:

- **Enqueue time:** when the request is accepted and added to the queue.
- **Dequeue time:** when a worker performs `dequeue`.
- **Completion time:** after the job finishes processing.

In a **multi-worker** system, job acquisition order does not necessarily match completion order. An in-memory queue also does not automatically provide **durability**, **failure retries**, **acknowledgements**, or **exactly-once delivery**. Those capabilities belong to job-processing system design, not the mathematical definition of a queue.

### 3.1. Preconditions and Postconditions

View the queue's contents as a sequence `Q = [q₀,q₁,...,qₖ₋₁]` ordered from front to rear.

```text
enqueue(x):
    Pre:  Q; capacity available if bounded.
    Post: Q' = Q appended with [x].

dequeue():
    Pre:  Q is non-empty.
    Out:  returns q₀.
    Post: Q' = [q₁, ..., qₖ₋₁].

peek():
    Pre:  Q is non-empty.
    Out:  returns q₀.
    Post: Q is unchanged.
```

This specification lets us **prove correctness** independently of whether an array, linked list, deque, or circular buffer is used internally.

## 4. Deque: Double-Ended Queue

A **deque** (pronounced roughly "deck," from *double-ended queue*) supports **adding and removing at both ends**.

```text
appendleft(x) ← [ A ] [ B ] [ C ] → append(x)
 popleft()    ← [ A ] [ B ] [ C ] → pop()
                 Left end      Right end
```

Common operations:

| Deque operation | Effect |
| --- | --- |
| `append(x)` | Add x on the right |
| `appendleft(x)` | Add x on the left |
| `pop()` | Get and remove the rightmost element |
| `popleft()` | Get and remove the leftmost element |
| `d[0]` | Inspect the leftmost element |
| `d[-1]` | Inspect the rightmost element |

A deque can act as:

- **FIFO Queue:** `append` on the right, `popleft` on the left.
- **LIFO Stack:** `append` and `pop` both on the right.
- **True double-ended structure:** an algorithm can add/remove from either side.

Deques are often used for **sliding windows**, certain graph search algorithms, and problems requiring operations at both boundaries. They are **not** priority queues: a deque does not automatically pick the highest-priority element.

### 4.1. Illustration

```text
Initial:                 []
append("A"):             [A]
append("B"):             [A, B]
appendleft("X"):         [X, A, B]
pop() returns "B":       [X, A]
popleft() returns "X":   [A]
```

The order reflects **which ends the operations acted on**; it is no longer pure FIFO once `appendleft` or `pop` is used.

## 5. Python: Choose `list` or `collections.deque`?

### 5.1. Why Is `list.pop(0)` Unsuitable for Large Queues?

A Python `list` stores element references in a dynamic array. Removing from the end via `pop()` is typically `O(1)`, but removing the element at index 0:

```python
queue = ["A", "B", "C"]
first = queue.pop(0)

assert first == "A"
assert queue == ["B", "C"]
```

Subsequent elements must shift left in a contiguous array implementation, giving `pop(0)` cost `O(n)` in the remaining element count.

If n elements are repeatedly removed via `pop(0)` from a list initially of length n, total shifting work can be:

```text
(n - 1) + (n - 2) + ... + 1 = Θ(n²).
```

That does not mean `list` is always slow: `list` excels at **indexed access**, linear iteration, and `append`/`pop` at the end.

### 5.2. `collections.deque` for FIFO Queues

```python
from collections import deque

waiting = deque(["request-101", "request-102"])
waiting.append("request-103")

assert waiting[0] == "request-101"   # Peek left end.
assert waiting.popleft() == "request-101"
assert waiting.popleft() == "request-102"
assert list(waiting) == ["request-103"]

waiting.appendleft("urgent")        # Deque allows using the left end.
assert list(waiting) == ["urgent", "request-103"]
assert waiting.pop() == "request-103"
assert list(waiting) == ["urgent"]
```

In Python, `collections.deque` is designed for **`O(1)` additions/removals at both ends** under standard operation models. Indexed access **near the middle of a deque** is not guaranteed `O(1)` like `list`; Python documentation notes fast access at both ends, while middle indexing can be `O(n)`.

**Do not use `deque` just for its name.** If the primary operation is random indexed access in the middle, a list or another structure may be more appropriate.

### 5.3. Complexity Table

| Operation | `list` | `collections.deque` |
| --- | --- | --- |
| Append right (`append`) | `O(1)` amortized | `O(1)` |
| Pop right (`pop`) | `O(1)` | `O(1)` |
| Add left | `O(n)` with `insert(0,x)` | `O(1)` with `appendleft` |
| Pop left | `O(n)` with `pop(0)` | `O(1)` with `popleft` |
| Indexed access in middle | `O(1)` | Can be `O(n)` |
| Get element count (`len`) | `O(1)` | `O(1)` |

These costs consider in-memory data structure operations, excluding heavy per-element processing or extra application synchronization locks.

## 6. Bounded Deque: `maxlen` and Overwrite Policy

Python allows creating a deque with a **maximum length**:

```python
from collections import deque

recent = deque(maxlen=3)
recent.append("event-A")
recent.append("event-B")
recent.append("event-C")
recent.append("event-D")

assert list(recent) == ["event-B", "event-C", "event-D"]
```

When a bounded deque **is full**, `append` automatically **drops the element on the opposite end** (the oldest leftmost element) to make room for the new one. Similarly, `appendleft` on a full deque drops the rightmost element.

This is a **keep-most-recent-elements policy**, often useful for short histories or monitoring windows. However, if the deque holds **unprocessed payment requests**, silently dropping the oldest element can cause severe data loss.

### 6.1. `maxlen` Is Not a Backpressure Queue

- `deque(maxlen=3).append(x)` **does not wait** for free space; it evicts old elements.
- A work queue like `queue.Queue(maxsize=3)` can **block producers** when full, or raise an error if using non-blocking operations.
- Different classes named "queue" **do not** automatically share the same full policy.

Therefore, **maximum capacity** and **what happens when full** are two separate parts of the data contract.

## 7. Circular Buffer: Fixed Storage, Wrapping Indices

A **circular buffer** (also called a *ring buffer*) uses a buffer with **C fixed positions**. When an index reaches the end of the region, it **wraps back to position 0** instead of requiring elements to shift to the front.

A common circular queue model maintains:

- `capacity = C`: maximum number of slots, `C ≥ 1`.
- `head`: **position of the next element to be removed**.
- `tail`: **next free position to write a new element**.
- `size`: number of elements currently present, in range `0..C`.
- `buffer`: array of C slots storing data or empty markers.

Throughout this lesson we use the convention **head reads, tail writes, size distinguishes full/empty**. Other references may define `tail` as pointing to the **last written element**; either is fine if consistent, but **never mix two conventions** in one algorithm.

### 7.1. Modulo Wraps Indices Around

For indices in `0..C-1`:

```text
next(i) = (i + 1) % C

Example C = 5:
next(0)=1, next(1)=2, next(2)=3,
next(3)=4, next(4)=0.
```

Here `%` is the **remainder operator**. Indices never grow indefinitely; they reuse slots once older elements are dequeued.

### 7.2. Two Operations on the Ring

When **enqueuing x**, if `size < C`:

```text
buffer[tail] = x
tail = (tail + 1) % C
size = size + 1
```

When **dequeuing**, if `size > 0`:

```text
x = buffer[head]
buffer[head] = EMPTY       (clear reference if needed)
head = (head + 1) % C
size = size - 1
return x
```

When full, this example **does not overwrite**: enqueue must fail or wait according to the chosen policy. When empty, dequeue must not read stale data.

## 8. Detailed Trace of a Circular Buffer with Capacity 5

Given `C=5`, physical slots have indices `0,1,2,3,4`. The symbol `·` denotes an empty slot; the logical list is read starting from `head` in FIFO order.

| Operation | Physical contents [0,1,2,3,4] | head | tail | size | Logical FIFO order |
| --- | --- | ---: | ---: | ---: | --- |
| Initial | `[·,·,·,·,·]` | 0 | 0 | 0 | `[]` |
| Enqueue A | `[A,·,·,·,·]` | 0 | 1 | 1 | `[A]` |
| Enqueue B | `[A,B,·,·,·]` | 0 | 2 | 2 | `[A,B]` |
| Enqueue C | `[A,B,C,·,·]` | 0 | 3 | 3 | `[A,B,C]` |
| Dequeue A | `[·,B,C,·,·]` | 1 | 3 | 2 | `[B,C]` |
| Enqueue D | `[·,B,C,D,·]` | 1 | 4 | 3 | `[B,C,D]` |
| Enqueue E | `[·,B,C,D,E]` | 1 | 0 | 4 | `[B,C,D,E]` |
| Enqueue F | `[F,B,C,D,E]` | 1 | 1 | 5 | `[B,C,D,E,F]` |
| Dequeue B | `[F,·,C,D,E]` | 2 | 1 | 4 | `[C,D,E,F]` |
| Enqueue G | `[F,G,C,D,E]` | 2 | 2 | 5 | `[C,D,E,F,G]` |

When full, `head == tail`; when empty, `head == tail` **is also true**. Thus **looking at the two indices alone cannot distinguish full from empty** under the convention that uses all C slots.

**Key point:** A FIFO queue reads in **logical** order from `head`, **not** necessarily in ascending physical index order from 0. On the last row, physical contents are `[F,G,C,D,E]`, yet logical order is `[C,D,E,F,G]`.

### 8.1. Visual Ring Diagram

```text
C = 5, state after adding F:

        slot 0: F
    slot 4: E   slot 1: B  ← head = 1 (read B next)
    slot 3: D   slot 2: C

tail = 1 (next write slot if space opens)
size = 5 (full)

Read order: B → C → D → E → F.
```

Observe that the same physical slot indices are reused repeatedly, yet unread elements **are never overwritten** when the chosen policy is "reject when full."

## 9. Circular Queue Invariants and Short Proof

For a circular buffer with C slots and a `size` variable:

1. `C ≥ 1`.
2. `0 ≤ head < C` and `0 ≤ tail < C`.
3. `0 ≤ size ≤ C`.
4. `tail ≡ (head + size) mod C`.
5. The logical elements of the queue lie sequentially at `buffer[(head+i) % C]` for `i=0..size-1`.
6. If using an `EMPTY` marker, dequeued slots can be cleared to **avoid retaining references to old objects**.

### 9.1. Why Does `tail ≡ head + size` Hold?

Initially `head=tail=0` and `size=0`, so the relation holds. Assume it holds at a valid state.

**Enqueue when not full:** `head` is unchanged, `tail` advances by 1 modulo C, and `size` increases by 1:

```text
tail' ≡ tail + 1
      ≡ head + size + 1
      ≡ head' + size'      (mod C).
```

**Dequeue when not empty:** `tail` is unchanged, `head` advances by 1, and `size` decreases by 1:

```text
head' + size'
≡ (head + 1) + (size - 1)
≡ head + size
≡ tail'                  (mod C).
```

The relation is preserved after both operations. This is an example of a **program invariant** supporting testing and correctness proofs for data structures.

### 9.2. Why Is FIFO Preserved?

Enqueue writes immediately **after the `size` existing elements**, without changing the order of earlier elements. Dequeue reads at `head`, the **first element of the logical sequence**, and advances `head` to the next element. By induction on the number of valid operations, order is preserved.

### 9.3. Two Strategies to Distinguish Full from Empty

| Strategy | How to distinguish | Usable capacity |
| --- | --- | --- |
| **Maintain `size`** | Empty when `size=0`; full when `size=C` | C slots |
| **Leave one slot empty** | Empty when `head=tail`; full when `next(tail)=head` | C−1 slots |

Under the **leave-one-slot-empty** scheme, an array of length C can hold at most `C-1` elements. Never code the full check using the leave-one-slot rule while advertising capacity C.

Some systems use **monotonically increasing logical index counters** and take modulo only when indexing the array; such approaches carry specific requirements around counter overflow, concurrency, and read consistency.

## 10. Python Implementation: Fixed-Capacity Circular Queue

The example below has the following contract:

- `capacity` is a positive integer.
- `enqueue` on a full queue → raises `OverflowError`, **no existing element is lost**.
- `dequeue` or `peek` when empty → raises `IndexError`.
- `None` is **valid data**, because empty slots use a dedicated sentinel.
- Enqueue/dequeue/peek operations take `O(1)` time under the standard memory operation model.
- This class **is not synchronized across threads**; do not use it directly as an inter-thread queue without proper synchronization.

```python
from __future__ import annotations

from typing import Generic, TypeVar, cast

T = TypeVar("T")
_EMPTY = object()  # Dedicated sentinel, never confused with None.


class CircularQueue(Generic[T]):
    def __init__(self, capacity: int) -> None:
        if (
            isinstance(capacity, bool)
            or not isinstance(capacity, int)
            or capacity <= 0
        ):
            raise ValueError("capacity must be a positive integer")

        self._capacity = capacity
        self._buffer: list[object] = [_EMPTY] * capacity
        self._head = 0       # Next position to read.
        self._tail = 0       # Next position to write.
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        return self._size == 0

    def is_full(self) -> bool:
        return self._size == self._capacity

    def enqueue(self, item: T) -> None:
        if self.is_full():
            raise OverflowError("Queue is full")

        self._buffer[self._tail] = item
        self._tail = (self._tail + 1) % self._capacity
        self._size += 1

    def peek(self) -> T:
        if self.is_empty():
            raise IndexError("Cannot peek empty queue")
        return cast(T, self._buffer[self._head])

    def dequeue(self) -> T:
        if self.is_empty():
            raise IndexError("Cannot dequeue empty queue")

        item = cast(T, self._buffer[self._head])
        self._buffer[self._head] = _EMPTY
        self._head = (self._head + 1) % self._capacity
        self._size -= 1
        return item

    def snapshot(self) -> list[T]:
        """List of elements in logical order; cost O(size)."""
        return [
            cast(T, self._buffer[(self._head + i) % self._capacity])
            for i in range(self._size)
        ]


q: CircularQueue[str | None] = CircularQueue(3)
assert q.is_empty()

q.enqueue("A")
q.enqueue(None)
q.enqueue("C")
assert q.is_full()
assert len(q) == 3
assert q.snapshot() == ["A", None, "C"]

assert q.peek() == "A"
assert q.dequeue() == "A"
q.enqueue("D")  # Wrap around to the first slot.
assert q.snapshot() == [None, "C", "D"]

assert q.dequeue() is None
assert q.dequeue() == "C"
assert q.dequeue() == "D"
assert q.is_empty()
```

**Note on using `cast`:** `cast` only informs static type checkers that a slot holds an element of type T. It **does not** perform runtime type checking. Safety relies on the invariant: `peek` and `dequeue` only read logical slots that currently contain data.

### 10.1. Why Clear the Slot After Dequeuing?

In Python, retaining a reference inside `_buffer` can keep a large object **from being freed**, even after `size` decreases. The line `self._buffer[self._head] = _EMPTY` drops the lingering reference in that slot. This is object lifetime management and does not change FIFO order.

If a system must **securely erase sensitive data from memory**, merely replacing a reference with a sentinel **does not guarantee wiping old bytes** across all allocator layers; dedicated secret-handling mechanisms are required.

### 10.2. Boundary Tests Worth Running

```python
def raises_error(action, expected_type: type[Exception]) -> bool:
    try:
        action()
    except expected_type:
        return True
    return False


one: CircularQueue[int] = CircularQueue(1)
assert raises_error(one.dequeue, IndexError)
assert raises_error(one.peek, IndexError)

one.enqueue(7)
assert one.is_full()
assert raises_error(lambda: one.enqueue(8), OverflowError)
assert one.snapshot() == [7]    # Failed enqueue does not overwrite.
assert one.dequeue() == 7

one.enqueue(9)
assert one.peek() == 9
assert one.dequeue() == 9
assert one.is_empty()

assert raises_error(lambda: CircularQueue(0), ValueError)
assert raises_error(lambda: CircularQueue(True), ValueError)
```

These tests verify capacity 1, empty, full, and **slot reuse**. The capacity-1 case is particularly illuminating: after a single add or remove, both `head` and `tail` can point to 0 while `size` alone distinguishes the state.

## 11. Circular Deque: Extending Operations to Both Ends

A circular buffer can also implement a **bounded deque**. Choose the convention storing `head` and `size`, deriving the rear write index as `(head+size) mod C`.

State transitions:

| Operation | Read/write index | Update rule |
| --- | --- | --- |
| `push_back(x)` | `(head+size) % C` | Write x; increment size |
| `push_front(x)` | `(head-1) % C` | Decrement head; write x; increment size |
| `pop_front()` | `head` | Read/clear; increment head; decrement size |
| `pop_back()` | `(head+size-1) % C` | Read/clear; decrement size |

All these operations can run in **`O(1)`** with a fixed buffer and proper full/empty checks. When `size=C`, apply the full policy before adding; when `size=0`, reject removal.

### 11.1. Example with `collections.deque`

```python
from collections import deque

d = deque(["B", "C"])
d.appendleft("A")
d.append("D")

assert list(d) == ["A", "B", "C", "D"]
assert d.pop() == "D"
assert d.popleft() == "A"
assert list(d) == ["B", "C"]
```

This snippet uses the library deque to observe the API easily. It **does not** imply `collections.deque` is implemented as a single circular array; it is simply a structure **offering a double-ended interface**. Internal memory layout is a runtime implementation detail.

### 11.2. When to Use Deque Instead of Queue?

If a problem strictly needs FIFO, a narrower queue interface reduces the chance of calling the wrong operation. If active adding/removing at both ends is needed, choose a deque:

- **Sliding window** processing.
- Algorithms maintaining a monotonic sequence of candidates.
- **0–1 BFS**, pushing weight-0 transitions to the front and weight-1 transitions to the back per the algorithm's rule.
- Storing short activity history with `maxlen` when dropping old items is acceptable.

Never use a deque as a general-purpose priority queue: when multiple priority levels exist and the highest/lowest priority item must be chosen, a **heap** or specialized structure is needed.

## 12. Full-Queue Policies: A Business Decision

With fixed capacity C, **being full** is a normal condition whenever arrival rate exceeds processing rate. How it is handled can matter more than the modulo formula itself.

| Policy | When full | Pros | Risks / suitable scenarios |
| --- | --- | --- | --- |
| **Reject / fail fast** | Reject new item, report error | No accepted items lost; failures visible | Callers must handle retries or failures |
| **Block / wait** | Wait until space opens | Creates **backpressure**, prevents unbounded memory | Can raise latency or deadlock if poorly designed |
| **Drop newest** | Discard incoming item | Preserves older pending data | Loses recent events; count dropped events |
| **Drop oldest / overwrite** | Discard oldest item to keep new one | Fits telemetry, "last N events" | Loses old data; unfit when every job must run |
| **Grow capacity** | Expand storage region | Fewer rejections during short spikes | Memory can grow unboundedly without a cap |

### 12.1. Differing Requirements Examples

- **UI log of the 100 most recent alerts**: overwriting the oldest may be exactly what is wanted.
- **Orders or payment transactions**: must not silently delete pending transactions; need reliable delivery, durable storage, and load handling.
- **Real-time video frames**: sometimes dropping old frames lowers latency better than processing a huge backlog.
- **Grading requests**: may reject new arrivals with an error or enqueue to a durable queue; policy depends on SLAs and domain rules.

**There is no mandatory rule that "a circular buffer automatically overwrites."** Circular buffer describes **how slots are arranged**, whereas overwriting or rejecting is an **operational policy**.

### 12.2. What Is Backpressure?

**Backpressure** is a mechanism allowing a slow consumer to cause a producer to **slow down or pause** rather than letting pending work grow without bound.

A queue of bounded capacity C whose `put` blocks when full enables local backpressure. However, if callers keep spawning thousands of asynchronous tasks blocked on `put` without a limit, memory can still grow in **tasks waiting outside the queue**. Capacity limits must be designed across the **entire pipeline** of production–queuing–processing.

## 13. Queues and BFS on Graphs

**Breadth-First Search (BFS)** uses a queue to explore vertices in increasing order of edge count from a starting vertex, when all edges have equal cost.

Consider an undirected graph with edges `A–B`, `A–C`, `B–D`, `C–E`:

```mermaid
graph TD
    A((A)) --- B((B))
    A --- C((C))
    B --- D((D))
    C --- E((E))
```

Traversing neighbors in the order shown:

| Step | Popped from queue | Unvisited neighbors added | Queue after step |
| --- | --- | --- | --- |
| Init | — | A | `[A]` |
| 1 | A | B, C | `[B,C]` |
| 2 | B | D | `[C,D]` |
| 3 | C | E | `[D,E]` |
| 4 | D | None | `[E]` |
| 5 | E | None | `[]` |

The visit order is `A,B,C,D,E`. Vertices are discovered by **distance layer**: A at layer 0; B, C at layer 1; D, E at layer 2.

### 13.1. Python Implementation

```python
from collections import deque

graph: dict[str, tuple[str, ...]] = {
    "A": ("B", "C"),
    "B": ("A", "D"),
    "C": ("A", "E"),
    "D": ("B",),
    "E": ("C",),
}


def bfs_order(
    adjacency: dict[str, tuple[str, ...]],
    source: str,
) -> list[str]:
    if source not in adjacency:
        raise ValueError("source not in graph")

    visited = {source}
    waiting = deque([source])
    order: list[str] = []

    while waiting:
        node = waiting.popleft()
        order.append(node)
        for neighbor in adjacency[node]:
            if neighbor not in visited:
                visited.add(neighbor)  # Mark upon enqueue.
                waiting.append(neighbor)
    return order


assert bfs_order(graph, "A") == ["A", "B", "C", "D", "E"]
```

**Why is a FIFO queue needed?** Vertices discovered at layer k enter the queue before vertices of layer k+1, so BFS processes layer by layer. Replacing `popleft` with `pop` on the same end as `append` switches to stack mechanics and produces DFS behavior, no longer guaranteeing shortest paths by edge count.

### 13.2. BFS Complexity

With **adjacency lists** and marking each vertex upon enqueue, each vertex enters the queue at most once; each edge is examined a constant number of times. Time is **`O(|V|+|E|)`**, and space for `visited`, `waiting`, and output is bounded by `O(|V|)`.

Using `list.pop(0)` can incur significant shifting overhead. With `deque.popleft()`, removing from the front does not shift a long array.

## 14. Producer–Consumer: Queues Between Creators and Processors

The **producer–consumer** pattern has one or more components generating work (*producers*) and one or more components processing it (*consumers*).

```mermaid
flowchart LR
    P1["Producer A"] --> Q["Bounded queue C"]
    P2["Producer B"] --> Q
    Q --> W1["Consumer 1"]
    Q --> W2["Consumer 2"]
```

Queues decouple timing directly: a producer can submit a task even if consumers cannot process it immediately. Yet with **finite capacity**, producers must contend with the full-queue policy.

### 14.1. Using `queue.Queue` in Python

`queue.Queue` is designed for **communication between threads** within a single process; it uses internal locks/conditions to coordinate `put` and `get`.

```python
from queue import Queue
from threading import Thread

STOP = object()
work: Queue[object] = Queue(maxsize=3)


def worker() -> None:
    while True:
        job = work.get()       # Wait for an item.
        try:
            if job is STOP:
                return
            print("Processing:", job)
        finally:
            work.task_done()   # Confirm one get has completed.


thread = Thread(target=worker)
thread.start()

for job in ["request-101", "request-102", "request-103"]:
    work.put(job)              # May block if queue is full.

work.put(STOP)                 # Signal consumer to stop.
work.join()                    # Wait until all retrieved items call task_done().
thread.join()
```

In this single-consumer example, requests are retrieved in FIFO order. `STOP` is a **dedicated sentinel object**, avoiding confusion with valid jobs. `task_done()` must match each item fetched with `get()`; calling it too few times leaves `join()` hanging forever, and calling it too many times raises an error.

This example assumes `print` raises no unrecoverable errors. In real products, if a consumer throws an exception and dies with unfinished work, producers may block or the system may hang. Design **error handling, retries, monitoring, and graceful shutdown**.

### 14.2. APIs to Distinguish

| Python structure | Primary purpose | When empty/full |
| --- | --- | --- |
| `collections.deque` | Efficient two-end operations | `popleft/pop` on empty raises `IndexError`; `maxlen` may drop opposite end |
| `queue.Queue` | Producer–consumer coordination across threads | `put/get` block by default; `put_nowait/get_nowait` raise `Full/Empty` |
| `asyncio.Queue` | Coordinating **coroutines in one event loop** | `await put/get` waits as needed; not thread-safe by default |
| Custom `CircularQueue` | Learning ring-buffer invariants, complexity | We chose raising errors when full/empty; **not thread-safe** |

Never treat `qsize()`, `empty()`, or `full()` on a concurrent queue as an **atomic guarantee** that the next call will succeed: state can change immediately after the check. Use `put`/`get` with timeouts or catch exceptions per the API.

## 15. Circular Buffers in Networks, Devices, and Streaming Data

Ring buffers excel when data arrives in small chunks and repeatedly allocating/shifting a large array is undesirable.

### 15.1. Send/Receive Data Buffers

A program reading from a socket may use a fixed memory buffer: new bytes are written at `tail`, and the decoder reads from `head`. As `head`/`tail` wrap around, a single message can **straddle the end–start boundary** of the physical array.

Example 8-byte buffer:

```text
Physical index: 0 1 2 3 4 5 6 7
Data:           D E · · · A B C
                    ↑   ...   ↑

Logical order: A B C D E
```

A message-reading algorithm **must not assume** all logical data sits in one contiguous slice of memory. It may need to handle **two contiguous spans**: from `head` to the end of the array, then from the start of the array to `tail`.

### 15.2. Capacity Units Must Be Explicit

`capacity=1024` could mean:

- 1,024 **elements** (each element an object).
- 1,024 **bytes**.
- 1,024 variable-sized **messages**.

These three interpretations have different memory costs. A queue holding 1,024 large Python objects **does not** consume 1,024 bytes. When modeling resource limits, specify **the unit** and **the size of referenced data**.

### 15.3. Overrun and Underrun

- **Overrun/overflow:** producer attempts to write when buffer is full; without proper policy, data is lost or unauthorized overwriting occurs.
- **Underrun/underflow:** consumer attempts to read when buffer is empty; must wait, report starvation, or handle empty state.

For example, real-time audio may encounter underrun when samples are not ready for playback. An overloaded event logger may encounter overrun and must accurately count dropped events.

## 16. Concurrency: A Sequential Ring Buffer Is Not Automatically Thread-Safe

`CircularQueue` in Section 10 was proven for **sequential** operations. In multi-threaded environments, two producers reading stale `tail` and `size` before writing can drop elements or break invariants.

```text
Producer A reads tail = 2.
Producer B also reads tail = 2.
A writes A into buffer[2].
B writes B into buffer[2].

An element is unintentionally overwritten.
```

Checking `size < capacity` and performing "write–advance tail–increment size" **do not become atomic** merely because each statement looks simple.

### 16.1. Safe Strategies

| Model | Approach |
| --- | --- |
| Single producer, single consumer (*SPSC*) | Specialized ring buffer can use indices and proper memory synchronization |
| Multiple producers, multiple consumers (*MPMC*) | Requires stronger concurrency algorithms: locks, condition variables, or proper atomics/sequences |
| Multi-threaded Python needing a work queue | Usually prefer `queue.Queue` or built-in synchronized structures |
| Multiple coroutines in `asyncio` | Prefer `asyncio.Queue` within the same event loop |
| Multiple processes/services | Needs IPC, a message broker, or durable delivery mechanisms per requirements |

**Never declare a ring buffer "lock-free"** merely because no lock appears in the code. Lock-free design requires rigorously defining reader/writer models, atomic operations, memory ordering, index wrap-around/overflow, and progress guarantees.

### 16.2. Individual Operations Differ from Multi-Step Transactions

Even if a runtime provides some level of protection for individual `append`/`popleft` calls on a deque, the sequence:

```python
if queue:
    item = queue.popleft()
```

**is not an atomic transaction**: another thread can remove the element between the check and `popleft`. When safe waiting or conditional retrieval is needed, use appropriate concurrent coordination APIs rather than inferring safety from adjacent statements.

## 17. Queues in Distributed Systems: What Are FIFO's Limits?

Within a single process, a FIFO queue orders items by **when `enqueue` was actually accepted**. In distributed systems, messages sent across a network can arrive **out of send order**, and parallel workers can finish in a different order than dequeued.

Issues requiring separate specification:

- **Ordering scope:** system-wide FIFO, per-account, or only per-partition?
- **Acceptance point:** when producer calls the API, when broker persists durably, or when consumer acknowledges?
- **Retries after failure:** if the same event arrives again, does the consumer require **idempotency**?
- **Durability:** does data survive process crashes or server restarts?
- **Completion order:** is strict sequential execution required, or may multiple workers run concurrently?

**An in-memory queue structure does not guarantee "exactly-once processing" for external services.** ACK, transaction, retry, and deduplication mechanisms must be designed and verified independently.

### 17.1. Learning Progress Example

If two events:

```text
E1: record starting lesson cs-01
E2: record completing lesson cs-01
```

are processed out of order, "in progress" could overwrite "completed." Solutions may require **sequence numbers**, per-learner ordered processing, version checks, or monotonic state transitions that only advance forward.

This is an **event semantics** problem layered atop the queue. Switching from `list` to `deque` does not solve domain consistency.

## 18. Testing a Circular Queue Against a Reference Model

A strong way to test a custom implementation is comparing it against a **simple trusted reference model**. For a circular queue with capacity C and reject-when-full policy, the model can be an unbounded `collections.deque` that **only appends when length is below C**.

### 18.1. Testing a Fixed Operation Sequence

```python
from collections import deque

def verify_circular_queue() -> None:
    capacity = 4
    subject: CircularQueue[int | None] = CircularQueue(capacity)
    model: deque[int | None] = deque()

    actions = [
        ("put", 10), ("put", None), ("put", 20),
        ("get", None), ("put", 30), ("put", 40),
        ("get", None), ("get", None), ("put", 50),
        ("get", None), ("get", None), ("get", None),
    ]

    for action, value in actions:
        if action == "put":
            if len(model) < capacity:
                subject.enqueue(value)
                model.append(value)
            else:
                assert raises_error(
                    lambda: subject.enqueue(value), OverflowError
                )
        elif model:
            assert subject.dequeue() == model.popleft()
        else:
            assert raises_error(subject.dequeue, IndexError)

        assert len(subject) == len(model)
        assert subject.snapshot() == list(model)
        assert subject.is_empty() == (len(model) == 0)
        assert subject.is_full() == (len(model) == capacity)

verify_circular_queue()
```

This code assumes `CircularQueue` and `raises_error` from Section 10 are defined. Every step must maintain alignment between the **implemented queue** and the **model's logical list**.

### 18.2. Invariants to Test

- `0 ≤ size ≤ capacity`.
- `0 ≤ head, tail < capacity`.
- `tail == (head + size) % capacity`.
- `snapshot()` returns elements in exact FIFO order.
- Failed `enqueue` when full **does not alter** state.
- Failed `dequeue` when empty **does not alter** state.
- `None` values in data **are not confused** with empty slots.
- After hundreds of wrapping enqueues/dequeues, no elements are lost or reordered.
- With `capacity=1`, full/empty distinction stays accurate.

### 18.3. Seeded Randomized Testing

Beyond fixed cases, `random.Random(seed)` can generate many operation sequences compared against the model. **Recording the seed** on failure aids reproduction; one or a few seeds do not formally prove correctness for all sequences. For large scales or concurrent structures, add load testing, multi-threaded testing, and specialized verification tools as needed.

## 19. Complexity and Data Structure Choice

Let `n` be current element count and `C` be circular array capacity.

| Structure | Add back | Remove front | Remove back | Add front | Queue memory |
| --- | --- | --- | --- | --- | --- |
| Python `list` | `O(1)` amortized | `O(n)` | `O(1)` | `O(n)` | `O(n)` |
| `collections.deque` | `O(1)` | `O(1)` | `O(1)` | `O(1)` | `O(n)` |
| C-slot circular queue | `O(1)` | `O(1)` | Not supported in Section 10 queue class | Not supported | `O(C)` |
| C-slot circular deque | `O(1)` | `O(1)` | `O(1)` | `O(1)` | `O(C)` |
| Singly linked list with head/tail | `O(1)` | `O(1)` | Typically `O(n)` | `O(1)` | `O(n)` |

**The `O(C)` memory of a ring buffer** may be allocated upfront even while the queue is empty. Thus if an app rarely holds many items yet C is huge, pre-allocated space carries a cost. Conversely, pre-allocation helps cap max usage and avoid frequent allocations during streaming.

### 19.1. Do Not Confuse Total Cost with Single-Operation Cost

If `enqueue` and `dequeue` on a ring buffer are both `O(1)`, a valid sequence of `m` operations takes **`O(m)`** total time, excluding external data processing. Meanwhile, if every list dequeue shifts `Θ(n)` remaining elements, m operations can cost vastly more.

### 19.2. Buffer Limits and Rates

Suppose producers generate on average `λ` items/sec and consumers process on average `μ` items/sec:

- If `λ > μ` over a sustained period, a finite queue will tend to **fill up** unless load is shed or items dropped.
- Even when `λ < μ` on average, **traffic bursts** can temporarily fill the buffer.
- Wait times also depend on **arrival distributions, service times, worker counts, and priority policies**; SLAs cannot be inferred from `λ` and `μ` alone.

**Larger capacity does not fix sustained overload**; it merely delays the point where the system must reject, block, or drop data.

## 20. Common Mistakes

| Mistake | Why wrong or dangerous? | Fix |
| --- | --- | --- |
| Using `list.pop(0)` for large queues | Must shift elements, `O(n)` per front removal | Use `deque.popleft()` or a suitable structure |
| Treating queue and deque as identical | Deques allow operations at both ends | Define API per requirements |
| Assuming every ring buffer auto-overwrites | Overwriting is a **policy**, not an inherent requirement | Choose an explicit full policy |
| Relying solely on `head == tail` | In C-slot designs, both empty and full satisfy it | Use `size` or leave-one-slot-empty |
| Forgetting modulo when advancing indices | Out-of-bounds array access | `(index + 1) % capacity` |
| Omitting empty check | May return stale or uninitialized slots | Check `size == 0` |
| Using `None` as empty sentinel when `None` is valid data | Cannot distinguish data from empty slot | Use a dedicated sentinel and `size` |
| Not clearing dequeued slot references | Old objects may stay pinned in memory | Clear slot upon dequeue when appropriate |
| Reading physical array at indices 0..C-1 | Logical order starts at `head` and may wrap | Read at `(head+i)%C` |
| Using `deque(maxlen)` for tasks that must not be lost | New appends silently drop old tasks | Use backpressure or durable queues |
| Assuming FIFO queue guarantees completion order | Multiple consumers take varying durations | Clarify scope of order guarantees |
| Using sequential ring buffer across threads lock-free | Index/`size` updates are non-atomic | Use synchronized structures or proven concurrent algorithms |
| Treating `qsize() > 0` as guaranteeing `get_nowait` succeeds | State changes between check and operation | Call `get` per contract, catch `Empty` |
| Treating an in-RAM queue as a durable message broker | Lacks retry, persistence, ACK guarantees | Design delivery and persistence separately |

## 21. Practice Exercises with Answers

### Exercise 1 — Identifying FIFO vs. LIFO

**Problem:** Push A, B, C into an empty queue and remove twice. What are the two results? What if using a stack?

**Answer:** A FIFO queue returns **A, B**, leaving C. A LIFO stack returns **C, B**, leaving A.

### Exercise 2 — Tracing Deque

**Problem:** Start with an empty deque, run `append(2)`, `appendleft(1)`, `append(3)`, `pop()`, `appendleft(0)`. What are the final contents from left to right?

**Answer:** `[0,1,2]`. `pop()` removes 3 from the right end.

### Exercise 3 — Circular Buffer and Modulo

**Problem:** Buffer has `C=5`, `head=3`, `tail=1`, `size=3`. Which physical slots hold elements in logical order?

**Answer:** `3,4,0` via `(head+i)%5` for `i=0,1,2`. Check relation: `(3+3)%5=1=tail`.

### Exercise 4 — Free Space After Dequeue

**Problem:** Buffer `C=4` is full with `head=2,tail=2,size=4`. After one `dequeue` and one `enqueue(X)`, what are head, tail, and size?

**Answer:** Dequeue: `head=3,tail=2,size=3`. Enqueue: writes at slot 2, `tail=3,size=4`; final state `head=3,tail=3,size=4` (full). Logical order is the three remaining old elements followed by X.

### Exercise 5 — Full or Empty?

**Problem:** In a design using all `C` slots, is `head == tail` enough to conclude the queue is empty?

**Answer:** **No.** It could be `size=0` (empty) or `size=C` (full). Must use `size`, an extra flag/bit, or change conventions (leave one slot empty).

### Exercise 6 — Leaving One Slot Empty

**Problem:** A ring buffer has an 8-slot physical array, stores no `size`, and defines full as `(tail+1)%8 == head`. What is the maximum number of elements it can store?

**Answer:** At most **7** elements; one slot must remain empty to distinguish full from empty.

### Exercise 7 — Complexity

**Problem:** Why can removing n elements sequentially via `list.pop(0)` cost `Θ(n²)`, whereas `deque.popleft()` costs `Θ(n)` total?

**Answer:** Each `pop(0)` shifts roughly the remaining elements, totaling `(n-1)+...+1=Θ(n²)`. `deque.popleft()` takes `O(1)` per call, so n calls cost `O(n)` and at least `Ω(n)` for n calls, yielding `Θ(n)`.

### Exercise 8 — Does `maxlen` Lose Data?

**Problem:** `d=deque(["A","B","C"],maxlen=3)`. After `d.append("D")`, what is the result? Should this be used to hold pending payment transactions?

**Answer:** `["B","C","D"]`; A is dropped. Do not silently use this mechanism for transactions requiring guaranteed processing.

### Exercise 9 — Choosing a Queue Type for Multiple Threads

**Problem:** One thread ingests events, one processes them; ingestion must block when 20 requests are queued. What should be used in Python?

**Answer:** Usually `queue.Queue(maxsize=20)` with `put`/`get`, completion tracking, and error handling. A `collections.deque(maxlen=20)` violates the contract because it silently drops older events.

### Exercise 10 — BFS and Structure Change

**Problem:** In BFS, if `waiting.popleft()` is changed to `waiting.pop()` while still appending at the back, what can change?

**Answer:** Retrieval order becomes LIFO like a stack. The algorithm can explore deeply along one branch first, losing BFS layer-by-layer traversal and shortest-edge-count path guarantees in general.

### Exercise 11 — Full Policies

**Problem:** A dashboard needs only the 100 latest events, whereas an invoicing service must never drop an accepted invoice. Which policies should be chosen?

**Answer:** The dashboard can use **drop-oldest/overwrite** with limit 100. The invoicing service requires **durable storage**, rejecting or applying **backpressure** before accepting beyond capacity; never silently overwrite tasks.

### Exercise 12 — Reading Data Wrapping Across Boundary

**Problem:** Buffer has `C=8,head=6,size=5`. Which slots hold logical data, and why can they not always be read as one contiguous slice?

**Answer:** Slots `6,7,0,1,2`. They wrap from the end of the array back to the start, requiring two physical slices `[6,8)` and `[0,3)` to read everything in order.

### Exercise 13 — Checking the Invariant

**Problem:** A circular queue has `C=6,head=4,tail=1,size=4`. Is this state valid under `tail=(head+size)%C`?

**Answer:** No, because `(4+4)%6=2`, which differs from `tail=1`. At least one index or `size` is inconsistent with the chosen storage convention.

## 22. Process for Choosing a Structure for a System

Before selecting a queue, deque, or ring buffer, clarify step by step:

1. **Access discipline:** FIFO, LIFO, both ends, or priority?
2. **Capacity:** dynamic or bounded C? Does C count items, bytes, or messages?
3. **When full:** block, fail, drop newest, drop oldest, or grow?
4. **When empty:** raise error, return empty indicator, or wait for data?
5. **Actors:** single thread, multiple threads, coroutines, multiple processes, or multiple services?
6. **Ordering guarantees:** enqueue, dequeue, processing, or completion order? Partitioning needed?
7. **Durability:** may a crash lose the queue? Need persistence/recovery of tasks?
8. **Cost:** which operations dominate, is middle indexed access needed, what is allocation overhead?
9. **Invariants and tests:** are head/tail/size consistent, does full behavior avoid unlawful data loss?
10. **Operational observability:** are queue depth, wait latency, rejections/drops, and arrival/processing rates monitored?

### Final Reference Table

| Concept | Core meaning |
| --- | --- |
| **Queue** | FIFO: add at back, remove at front |
| **Stack** | LIFO: add and remove at the same end |
| **Deque** | Can add/remove at both ends |
| **Circular buffer** | Fixed array, indices wrap to front via modulo |
| **head** | Next logical element read position in this lesson's convention |
| **tail** | Next write position in this lesson's convention |
| **size** | Element count; distinguishes full from empty |
| **FIFO invariant** | Removal order matches acceptance order into the queue |
| **Overflow / underflow** | Adding when full / removing when empty |
| **Backpressure** | Throttling producers when consumers fall behind |
| **`collections.deque`** | Efficient two-ended API in Python |
| **`queue.Queue`** | Thread-safe queue coordination |
| **BFS** | Uses FIFO to traverse by distance layer |
| **SPSC / MPMC** | Single producer–consumer / multiple producers–consumers |

## 23. Conclusion

A **queue** defines the **FIFO rule**: elements accepted first are retrieved first. A **deque** widens the interface to operate at **both ends**. A **circular buffer** is a bounded storage implementation using wrapping `head` and `tail` indices to avoid shifting data upon enqueue/dequeue; it can back either a queue or a deque depending on the API.

Correctness of a circular queue rests on invariants such as `0 ≤ size ≤ capacity`, `tail ≡ head+size (mod capacity)`, and reading logical order starting from `head`. Alongside code correctness, a real system must specify **full policies**, concurrency safety, durability, and ordering scope. A fast ring buffer does not mean all data is guaranteed to be processed, nor does it automatically constitute a distributed message queue.

By clearly separating **abstract interfaces, storage layout, error contracts, and system semantics**, learners can pick the right tool for BFS, job processing, network buffers, streaming data, and many problems balancing order and resource limits.
