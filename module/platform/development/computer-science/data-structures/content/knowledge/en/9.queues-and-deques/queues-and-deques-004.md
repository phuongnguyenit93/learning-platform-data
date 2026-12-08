# Circular Queues Using Arrays and Wrap-Around Indexing

Suppose a queue receives five tasks `A, B, C, D, E`. When `A` is removed, do all four remaining tasks need to shift left by one slot? **No.** If represented using a **circular array / ring buffer**, we leave the elements where they are in the array and simply advance the **queue front index** to the next slot. Upon reaching the end of the array, the index wraps back to `0`, reusing the freed slots at the beginning.

This lesson belongs to the **Queues and Deques** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. Across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, we need to understand **invariants, operations, and time/space costs** to pick the right representation. This lesson focuses on building a **FIFO** (*First In, First Out*) queue on a circular array, proving the wrap-around index formulas, properly handling empty/full states, analyzing resizing, and connecting to double-ended deques.

## 1. Why Turn an Array into a Logical Ring?

A FIFO queue has two primary operations:

- **`enqueue(x)`**: add `x` to the **rear** of the queue.
- **`dequeue()`**: retrieve the element at the **front** of the queue—the one added earliest among remaining elements.

If a queue is stored in a contiguous array with its front forced to stay at index `0`, shifting all remaining elements left after every `dequeue` makes a single front removal take **`O(n)`** time.

```text
Ordinary array, always forcing front to position 0:

Before: [A, B, C, D, _]
dequeue A
After:  [B, C, D, _, _]   ← must shift B, C, D

Circular array, keeping active slots in place:

Index:   0  1  2  3  4
Before: [A, B, C, D, _], head=0
dequeue A
After:  [_, B, C, D, _], head=1   ← only head moves
```

A circular queue uses an array as its **physical storage**, while interpreting FIFO order along a **logical index ring**. Active queue elements may span **two physical segments**: the end of the array wrapping back to the beginning. That does not alter FIFO order.

Do not confuse:

- **Circular queue** describes **how elements are stored**.
- **Queue** describes the **FIFO interface**.
- **Deque** (*double-ended queue*) allows adding and removing at **both ends**; a deque can be implemented using the same circular-array technique.
- **Overwriting ring buffer** is a full-buffer policy **different** from an ordinary FIFO queue; use it only when the problem explicitly permits dropping old data.

## 2. Four Quantities: `capacity`, `head`, `size`, and `tail`

Suppose `buffer` is an array with fixed capacity `C > 0`. We track:

- `capacity = C`: total number of slots in the physical array.
- `head`: physical index of the **first element** when non-empty; when empty, it remains a valid index for the next insertion.
- `size = n`: number of elements **currently in the queue**.
- `tail`: in this lesson, the **next free slot to write into when not full**, **computed** from `head` and `size` rather than stored as an independent variable.

Formula:

\[
\operatorname{tail}=(\operatorname{head}+\operatorname{size})\bmod C.
\]

The `i`-th element in FIFO order, for `0 <= i < size`, sits at:

\[
\operatorname{physical}(i)=(\operatorname{head}+i)\bmod C.
\]

Example with `C = 5`, `head = 3`, `size = 4`, and four logical elements `A, B, C, D`:

```text
Physical index:  0    1    2    3    4
buffer:         [C,   D,   _,   A,   B]
head=3, size=4, tail=(3+4)%5=2

FIFO order: A → B → C → D
Positions:  3   4   0   1
Next write slot when not full: 2
```

In this example, the physical array starts with `C`, yet the **front of the queue is `A` at slot 3**. Never deduce FIFO order by scanning `buffer[0]` through `buffer[C-1]`.

### 2.1. Invariants That Must Hold After Every Operation

For a circular queue without a dummy spare slot:

1. `C > 0`.
2. `0 <= head < C`.
3. `0 <= size <= C`.
4. Logical elements in FIFO order reside at `buffer[(head+i)%C]` for all `0 <= i < size`.
5. If `size > 0`, the front element is `buffer[head]` and the last element is `buffer[(head+size-1)%C]`.
6. If `size < C`, slot `buffer[(head+size)%C]` **does not belong to the set of active logical slots**, so it can be used for the next `enqueue`.

Therefore:

```text
Empty: size == 0
Full:  size == C
```

**`head == tail` by itself does not prove the queue is empty.** By `tail=(head+size)%C`, **both empty** (`size=0`) and **full** (`size=C`) satisfy `tail == head`. The `size` variable distinguishes these two states.

### 2.2. The `tail` Convention Must Be Explicit

Some references define `tail` as the **index of the last element** rather than the **next write slot**. These two conventions differ:

| Convention | When non-empty | Used for new insertion |
| --- | --- | --- |
| `tail` is next write slot (this lesson) | `tail=(head+size)%C` | Write at `tail`, then increment `size` |
| `tail` is last element index | `last=(head+size-1)%C` | Write into the slot immediately **after** `last` |

Never mix algorithms written for the first convention with a `tail` variable maintained under the second. A simple way to avoid bugs is naming them explicitly **`next_write`** for the next write index and **`last_index`** for the last element.

## 3. Wrap-Around via Modulo Arithmetic

To advance index `i` in an array of length `C`:

\[
\operatorname{next}(i)=(i+1)\bmod C.
\]

For `C=5`:

```text
0 → 1 → 2 → 3 → 4
↑               │
└───────────────┘
```

Commonly used index expressions:

```text
next(i)       = (i + 1) % C
previous(i)   = (i - 1 + C) % C
index(i)      = (head + i) % C
next_write    = (head + size) % C
last_index    = (head + size - 1) % C    # only when size > 0
```

Since `C > 0`, modulo division is well-defined. In Python, these expressions do not suffer from ordinary integer overflow. In C/C++ with fixed-width integers, compute carefully so **`head + size` does not overflow before taking modulo**, and watch out for negative numbers or unsigned types when computing `i-1`. Branching like `i == C-1 ? 0 : i+1` and `i == 0 ? C-1 : i-1` can avoid several overflow pitfalls.

### 3.1. Why Modulo Does Not Mean "Array Size Must Be a Power of Two"

Modulo works for **any** `C > 0`, such as `C=5`, `C=10`, or `C=1024`. In low-level optimizations, when `C` is a power of two and indices are non-negative unsigned integers, `i % C` can be written as `i & (C-1)`. However, **bitmasking fails for arbitrary capacities**; in foundational code, prefer clear modulo arithmetic and optimize only when genuinely needed and measured.

## 4. Tracing a Sequence of Operations with Wrap-Around

Take `C = 5`, starting from an empty queue. Let `-` denote a slot **not holding a logical element**; `tail` is the **next write slot**, even when full (though no write is permitted then).

| Step | Operation | `buffer[0..4]` | `head` | `size` | `tail` | FIFO order |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 0 | Start | `[-, -, -, -, -]` | 0 | 0 | 0 | `[]` |
| 1 | `enqueue(A)` | `[A, -, -, -, -]` | 0 | 1 | 1 | `[A]` |
| 2 | `enqueue(B)` | `[A, B, -, -, -]` | 0 | 2 | 2 | `[A, B]` |
| 3 | `enqueue(C), enqueue(D)` | `[A, B, C, D, -]` | 0 | 4 | 4 | `[A, B, C, D]` |
| 4 | `dequeue()` returns A | `[-, B, C, D, -]` | 1 | 3 | 4 | `[B, C, D]` |
| 5 | `dequeue()` returns B | `[-, -, C, D, -]` | 2 | 2 | 4 | `[C, D]` |
| 6 | `enqueue(E)` | `[-, -, C, D, E]` | 2 | 3 | 0 | `[C, D, E]` |
| 7 | `enqueue(F)` | `[F, -, C, D, E]` | 2 | 4 | 1 | `[C, D, E, F]` |
| 8 | `enqueue(G)` | `[F, G, C, D, E]` | 2 | 5 | 2 | `[C, D, E, F, G]` |
| 9 | `enqueue(H)` | **Rejected because full**, unchanged | 2 | 5 | 2 | `[C, D, E, F, G]` |
| 10 | `dequeue()` returns C | `[F, G, -, D, E]` | 3 | 4 | 2 | `[D, E, F, G]` |
| 11 | `enqueue(H)` | `[F, G, H, D, E]` | 3 | 5 | 3 | `[D, E, F, G, H]` |

Key observation at Step 6: `tail` was `4` before adding `E`. After adding, the next write slot is **`0`**, not `5`. At Step 8, `head == tail == 2`, yet the queue is **full**, not empty.

### 4.1. When the Queue Becomes Empty Again

If `D, E, F, G, H` are subsequently removed, `size` returns to `0`. `head` may hold any index from `0` to `C-1`; **it is not mandatory to reset `head=0`**. In the empty state, `tail=(head+0)%C=head`, so the next `enqueue` still writes to the right slot.

Resetting `head=0` when empty can make debugging easier to read, but the algorithm remains correct without resetting. What must stay consistent is the **index formula**, not "an empty queue must have `head=0`."

## 5. Algorithms for Enqueue, Dequeue, and Peek

Assume `head`, `size`, and an array `buffer` of length `C` are stored.

### 5.1. Add to Rear: `enqueue(x)`

```text
enqueue(x):
    if size == C:
        signal FULL, leave queue unchanged

    write_index = (head + size) % C
    buffer[write_index] = x
    size = size + 1
```

**Operation order:** always check `size < C` before writing, because when full, `write_index == head` and writing would **overwrite the front element**. Increment `size` only after writing. Thus a successful enqueue preserves the existing FIFO order and appends `x` at the end.

### 5.2. Remove from Front: `dequeue()`

```text
dequeue():
    if size == 0:
        signal EMPTY, leave queue unchanged

    value = buffer[head]
    buffer[head] = EMPTY_SLOT   # if storing objects, drop old reference
    head = (head + 1) % C
    size = size - 1
    return value
```

When `size=1`, this returns the queue to empty without searching or shifting other elements. The old `buffer[head]` slot has its **reference cleared** if object lifecycle management warrants it, avoiding retaining large removed objects.

**Warning about `EMPTY_SLOT`:** this describes **storage slot state**, not a value returned to callers. If `None/null` is valid data, never inspect a slot holding `None` to conclude the queue is empty; always rely on `size`.

### 5.3. Inspect Front/Rear Without Removal: `front()`, `back()`

```text
front():
    if size == 0: signal EMPTY
    return buffer[head]

back():
    if size == 0: signal EMPTY
    last = (head + size - 1) % C
    return buffer[last]
```

Both read operations leave invariants and FIFO order intact. All three operations `enqueue`, `dequeue`, and `front` touch only a fixed number of slots, so they are **`O(1)`** in the RAM model under fixed capacity.

## 6. Complete Python Implementation

The code below implements a **fixed-capacity** circular queue. Policy choice: `enqueue` when full raises `OverflowError`; `dequeue` or `front/back` when empty raises `IndexError`. On error, the queue remains unchanged.

```python
class RingQueue:
    def __init__(self, capacity: int):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be a positive integer")

        self._buffer = [None] * capacity
        self._head = 0
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def capacity(self):
        return len(self._buffer)

    def is_empty(self):
        return self._size == 0

    def is_full(self):
        return self._size == self.capacity

    def _next_write(self):
        return (self._head + self._size) % self.capacity

    def enqueue(self, value):
        if self.is_full():
            raise OverflowError("queue is full")

        index = self._next_write()
        self._buffer[index] = value
        self._size += 1

    def dequeue(self):
        if self.is_empty():
            raise IndexError("cannot dequeue an empty queue")

        value = self._buffer[self._head]
        self._buffer[self._head] = None
        self._head = (self._head + 1) % self.capacity
        self._size -= 1
        return value

    def front(self):
        if self.is_empty():
            raise IndexError("no front element")
        return self._buffer[self._head]

    def back(self):
        if self.is_empty():
            raise IndexError("no rear element")
        index = (self._head + self._size - 1) % self.capacity
        return self._buffer[index]

    def to_list(self):
        """Export elements in FIFO order; takes O(n) time."""
        return [
            self._buffer[(self._head + i) % self.capacity]
            for i in range(self._size)
        ]
```

Usage example distinguishing `None` data from empty slots:

```python
q = RingQueue(3)
q.enqueue(None)             # None is a real element
q.enqueue("A")
assert q.front() is None
assert q.back() == "A"
assert q.to_list() == [None, "A"]

assert q.dequeue() is None  # Retrieve valid None element
q.enqueue("B")
q.enqueue("C")
assert q.is_full()
assert q.to_list() == ["A", "B", "C"]

try:
    q.enqueue("D")
except OverflowError:
    pass
assert q.to_list() == ["A", "B", "C"]

assert q.dequeue() == "A"
assert q.dequeue() == "B"
assert q.dequeue() == "C"
assert q.is_empty()

try:
    q.dequeue()
except IndexError:
    pass
assert q.to_list() == []
```

**Complexity of the sample code:** initializing `RingQueue(C)` takes `O(C)` time and memory to allocate `C` slots. `enqueue/dequeue/front/back/is_empty/is_full` take `O(1)` time; `to_list` builds a list of length `n`, taking `O(n)` time and auxiliary space.

Note: `self._buffer` is a Python list storing object references, not a raw byte array. Setting a popped slot to `None` prevents the queue from keeping removed objects alive for GC, though an object may still stay alive if referenced elsewhere.

### 6.1. Why Not Use `None` to Mark Empty Slots?

If the queue permits storing `None`, both slots **holding real `None` data** and unused slots physically hold `None`. This **does not violate any invariant** because active positions are tracked by `head` and `size`. Specifically:

```text
capacity=3, head=0, size=1
buffer=[None, None, None]

Logically: queue = [None] (exactly one element)
You cannot conclude emptiness by counting non-None slots.
```

This is why **structural metadata must stay separate from user data**. Also avoid using `dequeue() -> None` to indicate emptiness if `None` is a valid element; raise an exception or return a `Result`/tuple `(success, value)`.

## 7. Proof of Correctness via Invariants and Induction

We show that after every valid operation, FIFO order and all indices remain correct.

**Base case:** upon initialization, `head=0`, `size=0`, `C>0`. There are no logical elements; `0<=head<C`, `0<=size<=C`, and the position formula all hold.

**Step `enqueue(x)` when not full:** assume before the operation the logical elements are `Q=[q0,q1,...,q(n-1)]`, stored respectively at `(head+i)%C` for `0<=i<n`. Since `n<C`, slot `(head+n)%C` does not collide with any existing logical element: the remainders `(head+i)%C` for `i=0..n` are distinct whenever there are at most `C` values. Writing `x` there and incrementing `size` yields `[q0,...,q(n-1),x]` without altering older elements.

**Step `dequeue()` when non-empty:** the front element sits at `buffer[head]`, so the returned value is `q0`. After advancing `head` by one modulo `C` and decrementing `size`, the new `j`-th logical element sits at:

\[
((head+1)+j)\bmod C
= (head+(j+1))\bmod C.
\]

That is precisely the previous position of `q(j+1)`. Hence the new queue is `[q1,q2,...]` as FIFO requires. If only one element existed, the new `size` is `0` and the queue is validly empty.

**Error steps:** if `enqueue` hits full or `dequeue` hits empty, checks happen before mutation, leaving contents and indices unchanged. Thus invariants continue to hold.

By induction, any valid sequence of `enqueue/dequeue` operations preserves **FIFO order**, **capacity bounds**, and the **circular address formula**.

### 7.1. Invariants Often Under-Tested

Checking only `size<=C` is **not enough**. An implementation can track `size` properly while writing to the wrong index and returning elements out of order. Development tests should compare the **entire logical sequence from front to rear** against a reference model, not merely check element counts.

In production code, do not scan the entire queue to check invariants after every insertion: doing so turns an `O(1)` `enqueue` into `O(n)` if checking time is counted.

## 8. Three Ways to Distinguish Empty and Full States

Different circular buffer implementations can use different metadata, provided they **state the contract accurately**.

### 8.1. Approach A: `head + size` (This Lesson)

Store `head`, `size`, `C`, and compute `next_write=(head+size)%C`.

```text
Empty ⇔ size == 0
Full  ⇔ size == C
```

Pros: utilizes **all `C` slots**; element count is always directly known; low risk of two pointers drifting out of sync since `tail` is not stored separately. Cons: must compute `tail` from `head+size` and maintain `size` accurately.

### 8.2. Approach B: Store `head`, `tail`, and `size`

`head` is the read slot, `tail` is the next write slot:

```text
enqueue(x): buffer[tail] = x; tail = (tail+1)%C; size++
dequeue():  value = buffer[head]; head = (head+1)%C; size--
```

Still uses `size==0` for empty and `size==C` for full. Since `tail` is updated independently, there is an additional invariant `tail == (head+size)%C`. Forgetting to update `tail` on one branch may produce bugs only after several wrap-arounds.

### 8.3. Approach C: Intentionally Reserve One Empty Slot

A classic technique stores only **two indices** `head` (read slot) and `tail` (next write slot), adopting the convention to **always leave one slot unused**:

```text
Empty ⇔ head == tail
Full  ⇔ (tail+1)%N == head
```

With a physical array of length `N`, this holds at most **`N-1` elements**. To store up to `C` elements, you must allocate **`N=C+1` slots**. Pros: empty/full is distinguished purely by the two pointers; trade-off: one slot goes unused, and `size` must be computed via modulo difference if needed.

| Representation | Extra metadata | Max logical capacity | Empty / full conditions |
| --- | --- | --- | --- |
| `head + size` | Two numbers `head, size` | `C` on `C` slots | `size=0` / `size=C` |
| `head + tail + size` | Three numbers | `C` on `C` slots | `size=0` / `size=C` |
| One spare slot | Two numbers `head, tail` | `N-1` on `N` slots | `head=tail` / `next(tail)=head` |

Another technique uses **monotonically increasing read/write counters**, taking modulo when indexing into the array. Then `write_count - read_count` gives the element count if counters do not overflow or are handled properly. This is useful in certain concurrent ring buffers, though it brings requirements on **counter wrap-around, synchronization, and memory ordering**; it does not automatically make an ordinary queue lock-free.

## 9. Growing a Circular Array Without Breaking FIFO Order

A **self-growing** circular queue must preserve logical order even when data splits across two physical segments. This is a common bug if you naively copy `buffer[0:C]` into the new array and set `head=0`.

Suppose:

```text
Old: capacity=5, head=3, size=5
Index:   0  1  2  3  4
buffer: [C, D, E, A, B]

Logical order: [A, B, C, D, E]
```

When growing to `newC=10`, you must **copy in logical order**:

```text
New:
Index:   0  1  2  3  4  5  6  7  8  9
buffer: [A, B, C, D, E, -, -, -, -, -]
head=0, size=5, tail=5
```

Pseudocode:

```text
grow():
    oldC = capacity
    newC = oldC * 2
    newBuffer = array(newC)

    for i = 0 .. size-1:
        newBuffer[i] = buffer[(head + i) % oldC]

    buffer = newBuffer
    capacity = newC
    head = 0
    # size stays unchanged
```

Afterward, `enqueue(x)` writes normally at `tail=size`. The copy loop takes **`O(n)`** time for `n` elements and requires `O(newC)` temporary extra memory during allocation. However, if the array doubles whenever full, total elements copied across `m` consecutive insertions are bounded linearly in `m` (geometric series `1+2+4+...<2m`), giving **`enqueue` an amortized cost of `O(1)`** under the constant-cost-element model.

Key distinctions:

- **Fixed-capacity queue:** `enqueue/dequeue` take **`O(1)` per operation** in index/link steps, though `enqueue` may reject when full.
- **Dynamically growing queue:** `enqueue` is typically **amortized `O(1)`**, while individual resize steps can take **`O(n)`**.
- **Memory:** a dynamic array keeps `capacity >= size`; it does not always occupy only `O(size)` bytes immediately after a series of removals unless a shrinking policy is applied.

### 9.1. Shrinking Capacity

Do not halve capacity **immediately when `size=C/2`** only to double again upon adding one more element: operations hovering around the threshold can trigger **repeated grow/shrink thrashing**.

A common policy doubles when full and halves only when element count drops to roughly **one quarter of capacity**, while maintaining a **minimum capacity**. On resize, elements must still be copied in FIFO order with `head=0`. This supports good amortized bounds across mixed insert/remove sequences, though empty edge cases, memory budgets, and object cleanup costs must be handled properly.

### 9.2. Never Retain Old Physical Pointers After Reallocation

If implemented over `std::vector` in C++, resizing may relocate memory. Old pointers/iterators into `buffer[i]` become **invalidated**. Even without reallocation, a physical index `i` can be reused for a **different logical element** after wrap-around. If an application needs stable handles, introduce a separate ID/handle layer with lifecycle checks; **never use circular indices as long-lived IDs**.

## 10. Extending to a Deque: Adding and Removing at Both Ends

A **deque** (pronounced like "deck") uses the same circular array to support four operations:

- `push_back(x)`: add at rear, like `enqueue`.
- `pop_front()`: remove from front, like `dequeue`.
- `push_front(x)`: add at front.
- `pop_back()`: remove from rear.

With `head` as the front element's position and `size` as element count, the two new operations are:

```text
push_front(x):
    if size == C: signal FULL
    head = (head - 1 + C) % C
    buffer[head] = x
    size = size + 1

pop_back():
    if size == 0: signal EMPTY
    last = (head + size - 1) % C
    value = buffer[last]
    buffer[last] = EMPTY_SLOT
    size = size - 1
    return value
```

Example with `C=4`, `head=0`, `size=0`:

```text
push_front(A):
  head=3, size=1, buffer=[_, _, _, A], FIFO=[A]

push_back(B):
  head=3, size=2, buffer=[B, _, _, A], FIFO=[A, B]

push_front(C):
  head=2, size=3, buffer=[B, _, C, A], FIFO=[C, A, B]

pop_back():
  returns B; head=2, size=2, buffer=[_, _, C, A], FIFO=[C, A]
```

In a fixed-capacity circular deque, **all four end operations run in `O(1)`**, without shifting the entire array. In return, accessing or inserting/deleting in the **middle** of a deque can still move many elements, so do not infer that every operation is `O(1)`.

A pure FIFO queue only allows **add at rear, remove from front**. Using `push_front` to jump urgent jobs ahead means data no longer follows arrival-time FIFO; that is a **scheduling policy change** and must be documented explicitly.

## 11. Complexity Comparison with Other Structures

Let `n` be the current element count and `C` the array capacity. The table assumes standard models without heavy payload copying or multi-threaded synchronization.

| Structure | Add at rear | Remove at front | Peek front | Structural space | Notes |
| --- | --- | --- | --- | --- | --- |
| Ordinary array, shift left after front removal | Amortized `O(1)` if dynamic | `O(n)` | `O(1)` | `O(C)` | Slow due to element shifting |
| Fixed circular array with `head,size` | `O(1)` or reject when full | `O(1)` | `O(1)` | `O(C)` | Contiguous layout; manages wrap-around indices |
| Doubling circular array | Amortized `O(1)`, worst-case `O(n)` | `O(1)` if not shrinking | `O(1)` | `O(C)` | Must copy in logical order on resize |
| Singly linked list with `head,tail` | `O(1)` | `O(1)` | `O(1)` | `O(n)` | Per-node pointer overhead and allocation |
| Fixed circular-array deque | `O(1)` | `O(1)` | `O(1)` | `O(C)` | Supports insertion/removal at both ends |

Circular arrays typically offer better **memory locality** than linked lists because array slots sit adjacent in memory; linked lists follow pointers across potentially scattered heap nodes. However, a circular queue **does not guarantee all logical elements lie in a single contiguous physical slice**; when wrapped around, they occupy two segments. Some batch algorithms can process **up to two contiguous spans** instead of copying the entire queue.

In Python, `list.pop(0)` shifts remaining references and is typically **`O(n)`**. When an application needs a queue/deque, the standard library provides `collections.deque` with efficient `append`, `appendleft`, `pop`, and `popleft` at both ends. Do not assume every `deque` implementation uses the exact same single circular buffer layout as this lesson.

## 12. Real-World Applications and Full-Queue Policies

### 12.1. BFS on Graphs

Breadth-First Search (*BFS*) relies on FIFO:

```text
enqueue(start)
while queue is not empty:
    u = dequeue()
    for each unvisited neighbor v of u:
        mark v as visited
        enqueue(v)
```

A circular queue fits well because rear enqueue and front dequeue are both `O(1)`. For a graph of `V` vertices, marking upon enqueue prevents **duplicate insertions**, bounding queued vertices by `V`. With a fixed queue, capacity must cover the problem bound; if no bound is known upfront, use a dynamically growing queue or an explicit error policy. BFS itself runs in **`O(V+E)`** with an adjacency list and `O(1)` queue operations.

### 12.2. Event Queues, Data Streams, and Network Packets

A producer enqueues events at the rear; a consumer dequeues from the front. Circular buffers allow buffer reuse without per-event allocations. However, a finite-capacity queue must define its full policy:

| Policy | Behavior | Use case |
| --- | --- | --- |
| **Reject insertion** | Return `Full`/raise exception; keep existing data | Tasks must never be silently dropped |
| **Backpressure / wait** | Producer pauses or waits until a slot opens | Pipelines capable of throttling upstream |
| **Drop newest** | Reject incoming event; clearly report data loss | Telemetry where sample loss is acceptable |
| **Overwrite oldest** | Evict front element to make room for new data | Retaining "latest K samples," ring logs |
| **Grow capacity** | Allocate a larger array when needed | Bursty load with available RAM budget |

**Overwriting when full is not lossless FIFO `enqueue`.** If you want to keep the `C` most recent samples, state explicitly that the operation evicts the oldest sample and updates `head` and `size` per contract. In grading or payment systems, silently dropping tasks is normally unacceptable.

### 12.3. Ring Buffers and Batch Processing

When reading multiple elements at once, the logical sequence of a ring buffer may split across:

```text
physical buffer: [D, E, -, A, B, C]
head=3, size=5, C=6
FIFO: [A, B, C, D, E]

Segment 1: buffer[3:6] = [A, B, C]
Segment 2: buffer[0:2] = [D, E]
```

Here, the first segment has `min(size, C-head) = min(5,3)=3` elements; the second has `size-3=2` elements. Designing an API that returns at most two slices (*spans*) avoids copying into a contiguous temporary array. However, if an `enqueue/dequeue/resize` occurs while a client holds a span into the buffer, pointers or logical boundaries can become invalid; span lifetimes must be clearly specified.

## 13. Circular Arrays Are Not Automatically Thread-Safe

The Python example in Section 6 assumes sequential usage or external synchronization. If multiple threads invoke `enqueue/dequeue` concurrently, `head`, `size`, and `buffer` slots can interleave reads and writes:

```text
capacity=1, size=0

Producer P1: checks not full
Producer P2: checks not full
P1 and P2 both write to the same slot and update size
→ data loss or broken invariants
```

Implementing a **concurrent queue** requires dedicated design:

- **Locks/mutexes** guarding both condition checks and state updates together; condition variables and timeouts/cancellation can support blocking when full/empty.
- For **SPSC** (*single producer, single consumer*), specialized algorithms use atomic head/tail indices with strict publication, reading, and *memory ordering* rules.
- For **MPSC/MPMC**, multiple producers/consumers contending for slots and slot-reuse must be handled carefully; simply replacing `int` with atomics does not make an algorithm correct.

**`is_empty()` followed by `dequeue()` are two separate operations**: between them, another thread may drain the queue. For atomic behavior, a `try_dequeue()` API must check and remove within the **same synchronization scope**. Never assume a ring buffer is lock-free or thread-safe just because it uses modulo indexing.

## 14. Common Mistakes and How to Avoid Them

1. **Forgetting modulo:** when `head=C-1`, incrementing `head++` to `C` goes out of bounds; wrap back to `0`.
2. **Confusing `tail` as last element vs. next write slot:** mismatched formulas cause overwrites or skipped slots.
3. **Treating `head==tail` as empty without checking convention:** in representations using all `C` slots, that condition also holds when full.
4. **Failing to check full before inserting:** the next `enqueue` can overwrite the still-valid front element, causing data loss.
5. **Failing to check empty before removing:** reading an unpopulated slot or returning stale data.
6. **Forgetting to clear references in dequeued slots:** logically removed elements remain retained in the buffer unnecessarily.
7. **Using `None/null` as proof of an empty slot:** wrong if `None/null` is valid data; rely on `head, size`, or valid metadata.
8. **Copying the physical array directly on resize without normalizing order:** setting `head=0` after copying `[0..C)` scrambles FIFO order when wrapped around.
9. **Forgetting to update `size` or `tail`:** subsequent insertions/removals write to wrong slots even if the current operation appears to succeed.
10. **Forcing `head=0` when empty:** unnecessary; doing so can mask wrap-around indexing misunderstandings.
11. **Using `& (C-1)` when `C` is not a power of two:** not equivalent to general modulo.
12. **Assuming dynamically growing queues are `O(1)` worst-case:** resizing must copy `O(n)` elements.
13. **Assuming pre-operation checks are enough under multithreading:** vulnerable to *check-then-act races* without synchronization.
14. **Confusing physical index with stable identity:** `buffer[i]` gets reused for different logical objects over time.

## 15. Testing Critical Boundaries

A circular queue implementation should be tested on **empty, single-element, full, immediate wrap-around, repeated wrap-around, and resize** (if supported). In particular, `C=1` exposes bugs where `head` and the write position coincide.

| Scenario | Expectation |
| --- | --- |
| Empty queue, call `dequeue/front/back` | Signal `EMPTY`, leave indices unchanged |
| `C=1` queue, add one element | Full; formula yields `head == tail` yet one element exists |
| Full queue, call `enqueue` | Signal `FULL`, preserve FIFO and metadata |
| Dequeue a few times then enqueue | Reuses leading slots without shifting array |
| Enqueue valid `None` value | `size` still increments, `dequeue` returns `None` as data |
| Drain completely then re-enqueue | Does not get stuck at non-zero indices |
| Many add/remove cycles | `to_list()` order matches reference FIFO |
| Resize when `head != 0` and data wraps | Copies in logical order, sets `head=0` |

### 15.1. Testing Against a Reference Model

This snippet continues using the `RingQueue` class from Section 6:

```python
from collections import deque

q = RingQueue(3)
reference = deque()

operations = [
    ("put", "A"),
    ("put", "B"),
    ("get", None),
    ("put", "C"),
    ("put", "D"),  # Wraps to slot 0 and becomes full
    ("get", None),
    ("put", "E"),
    ("get", None),
    ("get", None),
    ("get", None),
]

for action, value in operations:
    if action == "put":
        assert len(reference) < q.capacity
        q.enqueue(value)
        reference.append(value)
    else:
        assert len(reference) > 0
        assert q.dequeue() == reference.popleft()

    assert len(q) == len(reference)
    assert q.to_list() == list(reference)

assert q.is_empty()
```

This model comparison checks **logical order and element count** after every step. For deeper testing, generate random `enqueue/dequeue` sequences, track full/empty conditions, and compare against `collections.deque`. Avoid calling `to_list()` on hot paths in production: it is an `O(n)` traversal meant for testing and inspection.

## 16. Self-Practice Exercises

**Exercise 1.** A circular array has `C=6`, `head=4`, `size=3`, and FIFO `[A,B,C]`. Find the physical position of each element and the `tail` index.

*Hint:* Positions of `A, B, C` are `4,5,0` respectively; `tail=(4+3)%6=1`. The next element will be written at slot `1` if not full.

**Exercise 2.** With `C=3`, an empty queue has `head=2`. Perform `enqueue(10)`, `enqueue(20)`, `dequeue()`, `enqueue(30)`. Record `head`, `size`, `tail`, and FIFO after each step.

*Hint:* Initially `(h,n,t)=(2,0,2)`. After two additions, FIFO `[10,20]`; after dequeue, `head=0, size=1`, leaving `[20]`; after adding `30`, FIFO `[20,30]`, `head=0, size=2, tail=2`.

**Exercise 3.** Why is `head==tail` insufficient to tell whether a queue is empty under `tail=(head+size)%C`?

*Hint:* Because both `size=0` and `size=C` yield `tail=head`. Use `size` or a "reserve one slot" design with its own full condition.

**Exercise 4.** A circular queue has `C=5`, `head=3`, `size=4`, FIFO `[A,B,C,D]`. When growing to `C=10`, why can't you copy `buffer[0:5]` to `newBuffer[0:5]` and set `head=0`?

*Hint:* The old physical array can be `[C,D,_,A,B]`; linear copying puts `C,D` ahead of `A,B`, breaking FIFO. Must copy `old[(head+i)%oldC]` into `new[i]`.

**Exercise 5.** Write `push_front` and `pop_back` for a deque with `head,size,C`, noting empty/full checks and reference clearing on removal.

*Hint:* Front addition decrements `head` modulo `C` then writes; rear removal reads `(head+size-1)%C`, clears that slot, then decrements `size`.

**Exercise 6.** System A needs to keep at most the `100` **most recent** sensor readings, allowing old readings to be dropped. System B processes payments and must preserve **every** job. Should both systems use the same full-buffer policy?

*Hint:* No. The sensor buffer can overwrite old samples per contract. The payment system must reject/wait/grow or persist durably to avoid silently losing tasks.

**Exercise 7.** Suppose a dynamic circular queue doubles capacity when full. Why is `enqueue` amortized `O(1)` rather than `O(1)` worst-case? How does its copy cost differ from a fixed queue?

*Hint:* A single capacity increase copies `n` elements in **FIFO order**, taking `O(n)`. However, total copies across `m` insertions are bounded by the geometric sum `O(m)`. A fixed queue never resizes, so index operations are `O(1)` or return full.

**Exercise 8.** Give a short operation sequence that catches forgetting modulo, one that catches forgetting the full check, and one that catches forgetting reference clearing upon removal.

*Hint:* Use `C=1` or `2` and perform several `enqueue/dequeue` cycles; attempt another `enqueue` when full; inspect internal slots for lingering object references after the queue is empty. In GC environments, ensure no external references remain during testing.

## 17. Key Takeaways

- A **FIFO queue** retrieves elements **first in, first out**; a circular array changes physical placement, not logical order.
- Using `head` and `size` with `C>0`: logical element `i` is at `(head+i)%C`; the next write position is `(head+size)%C`.
- **Invariants:** `0<=head<C`, `0<=size<=C`; empty when `size=0`, full when `size=C`.
- On `dequeue`, **do not shift the array**: read `buffer[head]`, clear the old reference, advance `head` to the next slot, and decrement `size`.
- On `enqueue`, check not-full **before writing**; `head==tail` alone does not distinguish full from empty when using all `C` slots.
- Fixed circular queues support **`O(1)`** rear enqueue and front dequeue; doubling dynamic queues achieve **amortized `O(1)`** for additions with occasional **`O(n)`** resizes.
- A **deque** extends the same idea to add/remove at **both ends** in `O(1)`; middle insertions/deletions do not automatically become `O(1)`.
- Full-buffer policies, reference lifetimes, thread synchronization, and resizing behavior are **part of the specification**, not minor implementation details.

When implementing a circular queue, test the three boundary states—**empty, one element, full**—immediately, then run enough operations so **indices cross the end of the array and wrap back to the start**. If position formulas, FIFO order, and empty/full conditions remain intact across those cases, you have a solid foundation for using circular queues in BFS, task scheduling, streaming, and deques.
