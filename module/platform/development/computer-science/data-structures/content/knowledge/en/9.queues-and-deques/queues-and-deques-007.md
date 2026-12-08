# Resizing a Circular Queue and Reordering Elements During Copying

A **queue** is a data structure following the **First In, First Out (FIFO)** principle. When stored in a **circular array** (*ring buffer*), active elements can span **two segments at opposite ends of the physical buffer**, even though logically they form one contiguous sequence. This enables adding at the rear and removing at the front without shifting every element after each removal.

A problem arises when the buffer is **full and needs more capacity**: copying slots straight in physical address order can scramble FIFO order. This lesson belongs to the **Queues and Deques** chapter and focuses on **growing buffer capacity, copying in logical order, normalizing the front index, and updating invariants**. It is a classic example combining array representation, memory cost, amortized complexity, and data-structure correctness.

After this lesson, you will be able to:

1. Distinguish a **queue's logical order** from **slot order in a circular array**.
2. Compute physical indices using `head`, `size`, and `capacity`, including wrapped-around buffers.
3. Write a resize algorithm without losing or reordering elements; explain why `head = 0` can be set after copying.
4. Implement a dynamic queue in Python or C with allocation-failure and integer-overflow handling.
5. Extend the approach to deques, evaluating `O(n)` single-resize cost and amortized `O(1)` insertion cost.

## 1. Queue, Deque, and Why Use a Circular Buffer

A queue only allows adding at the **rear** and removing from the **front**:

~~~text
enqueue(A), enqueue(B), enqueue(C)

front                          back
  │                              │
  ▼                              ▼
[ A ]  →  [ B ]  →  [ C ]

dequeue() returns A; the next element removed is B.
~~~

A **deque** (*double-ended queue*) widens the interface: adding and removing at **both ends**. Whether single-ended or double-ended, the key requirement is preserving the logical order of remaining elements.

| Operation | FIFO Queue | Deque |
| --- | --- | --- |
| Add at back | `enqueue(x)` | `push_back(x)` |
| Remove at front | `dequeue()` | `pop_front()` |
| Add at front | Not part of standard FIFO queue API | `push_front(x)` |
| Remove at back | Not part of standard FIFO queue API | `pop_back()` |
| Inspect front/back | `front()` and optionally `back()` | `front()`, `back()` |

If a queue is stored in an ordinary array anchored at index 0, each `dequeue` may require shifting all remaining elements left, costing **`O(n)`** per front removal. A circular array avoids shifting by **moving the front index** rather than moving data.

~~~text
Linear array, inefficient approach:
[ A ][ B ][ C ][ D ]  -- remove A and shift --> [ B ][ C ][ D ][ -- ]

Circular array approach:
[ A ][ B ][ C ][ D ][ -- ]
  ^
 head=0

dequeue() returns A, head advances to 1:
[ -- ][ B ][ C ][ D ][ -- ]
        ^
       head=1

No need to copy B, C, D.
~~~

## 2. Representation and Invariants to Preserve

We choose a circular-array representation with three core fields:

- **`buffer`:** an array of `capacity` contiguous slots in memory.
- **`head`:** physical index of the front element when `size > 0`.
- **`size`:** count of stored logical elements.

**`capacity`** may be stored explicitly or read from `buffer`'s length. For clarity during explanation and dynamic growth, we refer to all four names `buffer, head, size, capacity`.

Invariants:

\[
0\le size\le capacity.
\]

When `capacity > 0`, `0 \le head < capacity` always holds. When `capacity = 0`, we adopt the convention `size = head = 0` and **never perform modulo 0**.

When `size > 0`, the `i`-th logical element (`0 ≤ i < size`) resides at:

\[
\boxed{\operatorname{physical}(i)=(head+i)\bmod capacity}
\]

The integer `i` denotes position **from the front of the queue**, not a physical address. This formula drives reading, iteration, and **order-preserving copying**.

The **rear insertion position** when space remains is:

\[
\operatorname{tail\_slot}=(head+size)\bmod capacity.
\]

This is the next free slot when `size < capacity`, not necessarily the index of the current last element. When `size > 0`, the **current last element's position** is `(head + size - 1) mod capacity`. If an implementation stores a `tail` field explicitly, define clearly whether it means **last element** or **next write slot**; those conventions differ.

### Empty, Full, and Element Count

- **Empty:** `size = 0`. Never call `front` or `dequeue` without handling underflow.
- **Full:** `size = capacity`. When capacity is nonzero, the computed `tail_slot` matches `head` even though the queue is non-empty.
- **Active data:** exactly `size` slots, starting from `head` in circular order, hold logical elements.

Storing `size` **distinguishes empty from full**. An alternative design reserves one empty slot to separate states using head/tail indices alone; in that case logical capacity is `capacity - 1`, not `capacity`. Both are valid, but never mix them. This lesson uses **explicit `size`, utilizing all `capacity` slots**.

### Why Not Infer Emptiness from Blank Values in the Buffer?

`None`, `null`, or `0` can be valid user data. Likewise, a dequeued slot may still contain old bits. Therefore, **`size` and `head`**—never raw slot contents—determine which slots belong to the logical queue.

## 3. When Data Wraps Around: Two Different Orders

Consider a buffer with `capacity = 5`. First enqueue A, B, C, D, E, then dequeue A, B, C, then enqueue F, G, H:

| Step | Logical data from front to back | `head` | `size` | Physical buffer (indices 0 to 4) |
| --- | --- | ---: | ---: | --- |
| After enqueue A–E | A, B, C, D, E | 0 | 5 | [A, B, C, D, E] |
| After dequeue A, B, C | D, E | 3 | 2 | [—, —, —, D, E] |
| After enqueue F | D, E, F | 3 | 3 | [F, —, —, D, E] |
| After enqueue G | D, E, F, G | 3 | 4 | [F, G, —, D, E] |
| After enqueue H | D, E, F, G, H | 3 | 5 | [F, G, H, D, E] |

Final state:

~~~text
Physical index:    0     1     2     3     4
                 ┌─────┬─────┬─────┬─────┬─────┐
buffer:          │  F  │  G  │  H  │  D  │  E  │
                 └─────┴─────┴─────┴─────┴─────┘
                                   ▲
                                  head=3

Logical order:     D  →  E  →  F  →  G  →  H
Physical index:    3     4     0     1     2

size=5, capacity=5: buffer is full.
~~~

Logically, the front element is D, not F. Reading `buffer[0], buffer[1], ...` straight across would yield **F, G, H, D, E**, breaking FIFO order.

**The resize problem:** When adding I, we must create a larger buffer while ensuring:

1. D remains first, E second, followed by F, G, H.
2. I is added **after H**, not inserted ahead of D.
3. No element is lost or duplicated.
4. New metadata accurately reflects the new layout.

## 4. The Right Way to Grow: Copy in Logical Order

The easiest-to-prove approach **allocates a sufficiently large new buffer, copies elements in queue order, and resets `head` to 0**.

Algorithm:

~~~text
grow(minimum):
    ensure minimum > capacity or growth is required
    compute new_capacity >= minimum and new_capacity > capacity
    allocate new_buffer with new_capacity slots
    if allocation fails: preserve buffer/head/size/capacity, report failure

    for i = 0 .. size-1:
        old_index = (head + i) mod capacity
        new_buffer[i] = buffer[old_index]

    buffer = new_buffer
    capacity = new_capacity
    head = 0
    // size remains unchanged
~~~

Note on pseudocode: when `size = 0`, the loop does not execute, avoiding `mod capacity` on an old capacity of 0. Replacing the buffer must follow language memory rules: free the old buffer after successful copying and avoid retaining dangling references.

Applying this to `head = 3, size = 5, capacity = 5`, growing to 10 slots:

~~~text
old buffer:      [ F ][ G ][ H ][ D ][ E ]
old indices:       0     1     2     3     4

Copy:
  new[0] = old[(3+0)%5] = old[3] = D
  new[1] = old[(3+1)%5] = old[4] = E
  new[2] = old[(3+2)%5] = old[0] = F
  new[3] = old[(3+3)%5] = old[1] = G
  new[4] = old[(3+4)%5] = old[2] = H

new buffer:
  [ D ][ E ][ F ][ G ][ H ][ -- ][ -- ][ -- ][ -- ][ -- ]

head=0, size=5, capacity=10
~~~

Now `enqueue(I)` writes I into slot `(0+5)%10 = 5`:

~~~text
After enqueue(I):
  [ D ][ E ][ F ][ G ][ H ][ I ][ -- ][ -- ][ -- ][ -- ]
head=0, size=6, capacity=10
Logical order D → E → F → G → H → I is preserved.
~~~

**Why is setting `head = 0` valid?** Because we explicitly placed the `i`-th logical element of the old queue at `new_buffer[i]`. Afterward, the new formula `physical(i) = (0+i) mod new_capacity = i` holds for every `i` in `[0,size)`. Not every resize design is forced to reset `head` to 0, yet **normalizing** makes subsequent steps easier to reason about and test.

### Short Proof of Correctness

Suppose before resizing, the logical elements are `Q[0], ..., Q[size-1]` and circular index invariants hold. At iteration `i`, we read `buffer[(head+i) mod capacity]`, which is `Q[i]`, and write it to `new_buffer[i]`. Because every `i` in `[0,size)` is copied once in ascending order, the new array contains exactly `Q[0], ..., Q[size-1]`. Setting `head = 0` and keeping `size` preserves the access invariant after resizing; FIFO is preserved.

### What Not to Do

**Wrong:** copying physical slots `old[0..capacity-1]` verbatim to the start of the new buffer, setting `head = 0`, and continuing to enqueue. In the example, the queue would start with F instead of D.

**Also potentially wrong:** calling `realloc` solely to enlarge the buffer while leaving `head` and existing slots untouched. When wrapped around, modulo under the **new capacity** shifts where leading wrap-around elements map. Existing data does not relocate automatically to match the new ring geometry.

**Wrong metadata:** copying elements contiguously into the new buffer and setting `head = 0` while forgetting to update `capacity`, or keeping an outdated `tail`. If a separate `tail_slot` field is stored, it must be updated to `size mod new_capacity` (or the appropriate index under its convention).

## 5. Optimizing Copying with Two Contiguous Segments

The logical-index loop is easy to understand and works for any element type. For simple data stored contiguously, we can identify at most **two physical segments** to copy:

~~~text
Physical order (capacity=5, head=3, size=5):

    [ F ][ G ][ H ][ D ][ E ]
    └── seg 2 ─┘   └─ seg 1 ┘

Logical order:
    [ D ][ E ] + [ F ][ G ][ H ]

new buffer:
    [ D ][ E ][ F ][ G ][ H ][ -- ] ...
~~~

Let:

\[
\begin{aligned}
first &= \min(size, capacity-head),\\
second &= size-first.
\end{aligned}
\]

When `size > 0`, `capacity > 0`, and `0 ≤ head < capacity`:

1. Copy `first` elements from `buffer[head..head+first)` to `new_buffer[0..first)`.
2. Copy `second` elements from `buffer[0..second)` to `new_buffer[first..size)`.
3. Set `head = 0`, preserve `size`, and update `buffer` and `capacity`.

In the example above, `first = min(5, 5-3) = 2` and `second = 5-2 = 3`. Two copies produce D, E, F, G, H.

**When not wrapped around:** e.g., `head = 1, size = 2, capacity = 5`, we get `first=2` and `second=0`. Only one segment copy runs; two copies are not always needed.

**When `size = 0`:** zero elements need copying; `head` can be normalized to 0. When old capacity is 0, the algorithm must also avoid computing `capacity-head` or dereferencing a null buffer pointer.

**Note on non-trivially copyable objects:** two `memcpy` calls only work for types where raw byte copying is valid, such as `int` arrays in C. In C++ or when elements manage owned resources, use proper copy/move constructors with exception and destructor safety rather than raw byte copies.

## 6. Enqueue and Dequeue After Supporting Growth

With `head` and `size`, a dynamic queue can be written as:

~~~text
enqueue(x):
    if size == capacity:
        grow(size + 1)  // may fail
    index = (head + size) mod capacity
    buffer[index] = x
    size = size + 1

dequeue():
    if size == 0: report empty error
    x = buffer[head]
    clear reference at head slot if needed
    head = (head + 1) mod capacity
    size = size - 1
    if size == 0: may set head = 0
    return x
~~~

**Critical design point:** execute `grow` **before** computing the write slot and before incrementing `size`. If memory runs out, the old queue remains intact. When `capacity = 0`, the first `enqueue` must allocate at least one slot before any modulo operation.

In practice with bounded machine integers, `head + size` can overflow before modulo if capacity is huge. An overflow-safe index helper is:

~~~text
physical(head, offset, capacity):
    // 0 <= head < capacity; 0 <= offset < capacity
    until_end = capacity - head
    if offset < until_end:
        return head + offset
    return offset - until_end
~~~

When calling this for **enqueue**, ensure `size < capacity` after growing (so `offset = size < capacity`). For reading active elements, `offset i` is always `< size ≤ capacity`. This avoids overflow hazards in C `size_t` arithmetic.

### Avoiding Data Movement on Dequeue

A standard front removal updates only `head`, `size`, and clears the popped slot reference if needed. Other elements never shift toward index 0. That is why circular arrays achieve **`O(1)` `dequeue`**.

If `buffer` holds object references (such as a Python `list`), assign `None` or an internal sentinel to the popped slot so dead objects aren't kept alive. Returning valid `None` user values works smoothly as long as **`size`** and empty exceptions govern state checks.

## 7. Self-Growing Circular Queue Implementation in Python

The code below manages its own buffer explicitly to illustrate growth mechanics; in real applications, `collections.deque` can be used when you just need queue/deque semantics without writing your own buffer.

~~~python
class RingQueue:
    def __init__(self, initial_capacity=0):
        if initial_capacity < 0:
            raise ValueError("capacity must be non-negative")
        self._buffer = [None] * initial_capacity
        self._capacity = initial_capacity
        self._head = 0
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    def _grow_to_fit(self, required):
        if required <= self._capacity:
            return

        new_capacity = max(1, self._capacity)
        while new_capacity < required:
            new_capacity *= 2

        new_buffer = [None] * new_capacity
        # Never copy self._buffer[0:self._size]!
        for i in range(self._size):
            old_index = (self._head + i) % self._capacity
            new_buffer[i] = self._buffer[old_index]

        # Commit new state only after preparation succeeds.
        self._buffer = new_buffer
        self._capacity = new_capacity
        self._head = 0

    def enqueue(self, value):
        if self._size == self._capacity:
            self._grow_to_fit(self._size + 1)
        index = (self._head + self._size) % self._capacity
        self._buffer[index] = value
        self._size += 1

    def dequeue(self):
        if self._size == 0:
            raise IndexError("dequeue from empty queue")

        index = self._head
        value = self._buffer[index]
        self._buffer[index] = None  # Drop reference from popped slot.
        self._size -= 1
        if self._size == 0:
            self._head = 0
        else:
            self._head = (index + 1) % self._capacity
        return value

    def front(self):
        if self._size == 0:
            raise IndexError("front on empty queue")
        return self._buffer[self._head]

    def to_list(self):
        return [
            self._buffer[(self._head + i) % self._capacity]
            for i in range(self._size)
        ]

    def debug_state(self):
        return self._head, self._size, self._capacity, list(self._buffer)


q = RingQueue(initial_capacity=5)
for x in "ABCDE":
    q.enqueue(x)

for _ in range(3):
    q.dequeue()            # Removes A, B, C in order.
for x in "FGH":
    q.enqueue(x)

print(q.debug_state())
# (3, 5, 5, ['F', 'G', 'H', 'D', 'E'])
print(q.to_list())         # ['D', 'E', 'F', 'G', 'H']

q.enqueue("I")            # Triggers queue growth from capacity 5 to 10.
print(q.debug_state())
# (0, 6, 10, ['D', 'E', 'F', 'G', 'H', 'I', None, None, None, None])
print(q.to_list())         # ['D', 'E', 'F', 'G', 'H', 'I']

print([q.dequeue() for _ in range(len(q))])
# ['D', 'E', 'F', 'G', 'H', 'I']
print(q.is_empty())        # True
~~~

### Explaining Choices in the Code

**1. No division by zero.** When initialized with capacity 0, the first `enqueue` invokes `_grow_to_fit(1)` before any modulo operation. In `to_list`, `range(0)` is empty so modulo 0 never executes.

**2. Copy only `size` elements.** Spare slots need not be copied since they are outside the queue's contents. Old physical indices use the **old** head and capacity before updating metadata.

**3. Normalize after copying.** `new_buffer[0..size)` holds logical elements in FIFO order, so `head` resets to 0. `size` stays unchanged; `capacity` updates to the new buffer length.

**4. Never use `None` to detect emptiness.** A real user element may be `None`. `_size` determines whether elements exist; when empty, `dequeue` and `front` raise exceptions.

**5. Allocation is not guaranteed to succeed.** In Python, `[None] * new_capacity` can raise `MemoryError`. Because the new buffer is built before reassigning object attributes, an allocation failure leaves existing data intact. This simple example does not implement multithreading or complex object lifecycle hooks.

**6. Distinguish custom structures from standard libraries.** `list.pop(0)` shifts elements in a regular list and is not equivalent to ring-buffer `dequeue`. `collections.deque` is the standard choice for fast double-ended operations; do not assume its internal representation is a single contiguous buffer.

## 8. C Implementation: Two-Segment Copy and Resetting Head to 0

This example stores `int` values in a `malloc`-managed buffer, using two `memcpy` calls to copy wrapped segments when growing. The initial reservation can request 5 slots to reproduce Section 3's wrap-around case; subsequent growths scale geometrically. If allocation fails, the existing queue state remains intact.

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    int *data;
    size_t head;
    size_t size;
    size_t capacity;
} RingQueue;

static void rq_init(RingQueue *q) {
    q->data = NULL;
    q->head = 0;
    q->size = 0;
    q->capacity = 0;
}

/* Precondition: 0 <= head < capacity, offset < capacity. */
static size_t rq_physical(size_t head,
                          size_t offset,
                          size_t capacity) {
    size_t to_end = capacity - head;
    if (offset < to_end) {
        return head + offset;
    }
    return offset - to_end;
}

static bool rq_reserve(RingQueue *q, size_t minimum) {
    if (minimum <= q->capacity) {
        return true;
    }

    const size_t limit = SIZE_MAX / sizeof *q->data;
    if (minimum > limit) {
        return false;
    }

    size_t next = q->capacity;
    if (next == 0) {
        next = minimum < 4 ? 4 : minimum;
        if (next > limit) {
            next = limit;
        }
    }
    while (next < minimum) {
        next = (next > limit / 2) ? limit : next * 2;
    }

    int *new_data = malloc(next * sizeof *q->data);
    if (new_data == NULL) {
        return false; /* Existing data remains intact. */
    }

    /* Copy in logical order, at most two physical segments. */
    if (q->size != 0) {
        size_t to_end = q->capacity - q->head;
        size_t first = q->size < to_end ? q->size : to_end;
        size_t second = q->size - first;

        if (first != 0) {
            memcpy(new_data, q->data + q->head,
                   first * sizeof *q->data);
        }
        if (second != 0) {
            memcpy(new_data + first, q->data,
                   second * sizeof *q->data);
        }
    }

    free(q->data);
    q->data = new_data;
    q->capacity = next;
    q->head = 0;
    /* q->size remains unchanged. */
    return true;
}

static bool rq_enqueue(RingQueue *q, int value) {
    if (q->size == q->capacity) {
        if (q->size == SIZE_MAX ||
            !rq_reserve(q, q->size + 1)) {
            return false;
        }
    }

    size_t slot = rq_physical(q->head, q->size, q->capacity);
    q->data[slot] = value;
    q->size += 1;
    return true;
}

static bool rq_dequeue(RingQueue *q, int *out) {
    if (out == NULL || q->size == 0) {
        return false;
    }

    *out = q->data[q->head];
    q->size -= 1;
    if (q->size == 0) {
        q->head = 0;
    } else {
        q->head = (q->head == q->capacity - 1) ? 0 : q->head + 1;
    }
    return true;
}

static void rq_destroy(RingQueue *q) {
    free(q->data);
    q->data = NULL;
    q->head = 0;
    q->size = 0;
    q->capacity = 0;
}

int main(void) {
    RingQueue q;
    rq_init(&q);

    if (!rq_reserve(&q, 5)) {
        return EXIT_FAILURE;
    }
    for (int ch = 'A'; ch <= 'E'; ++ch) {
        if (!rq_enqueue(&q, ch)) {
            rq_destroy(&q);
            return EXIT_FAILURE;
        }
    }

    int removed;
    for (int i = 0; i < 3; ++i) {
        rq_dequeue(&q, &removed); /* Removes A, B, C in order. */
    }
    for (int ch = 'F'; ch <= 'H'; ++ch) {
        if (!rq_enqueue(&q, ch)) {
            rq_destroy(&q);
            return EXIT_FAILURE;
        }
    }

    printf("before: head=%zu, size=%zu, cap=%zu\n",
           q.head, q.size, q.capacity);

    if (!rq_enqueue(&q, 'I')) {
        rq_destroy(&q);
        return EXIT_FAILURE;
    }
    printf("after: head=%zu, size=%zu, cap=%zu\n",
           q.head, q.size, q.capacity);

    while (rq_dequeue(&q, &removed)) {
        printf("%c ", removed);
    }
    printf("\n");
    rq_destroy(&q);
    return EXIT_SUCCESS;
}
~~~

Expected output:

~~~text
before: head=3, size=5, cap=5
after: head=0, size=6, cap=10
D E F G H I
~~~

### Why Does the C Example Use `malloc` and `memcpy` Instead of `realloc`?

When data is wrapped around, merely enlarging the memory block **does not place data in the new logical order**. `malloc` allocates a clean region to copy and normalize; once copying succeeds, the old buffer is freed. This is easy to verify for correctness, though both buffers coexist temporarily during resizing.

`memcpy` is valid here because the buffer stores plain `int` values with no destructors or special ownership semantics. In C++ with resource-managing objects, raw byte duplication is semantically wrong; proper copy/move operations and exception handling must be used.

`rq_physical` avoids overflowing `head + offset` in `size_t` by checking the **remaining distance from `head` to the end of the buffer**. It is invoked only when `capacity > 0` and `offset < capacity`; `rq_enqueue` guarantees this by growing before writing.

This is a single-threaded illustration: queue pointers are assumed valid, no concurrent operations occur, and hard real-time latency or complex payloads are not handled.

## 9. Applying the Same Resizing Approach to a Deque

A deque supports operations at **both front and back**, so `head` can move in two directions:

- `push_back(x)`: write at `physical(size)` when space exists, then increment `size` — same as enqueue.
- `pop_front()`: read `buffer[head]` and advance `head` circularly — same as dequeue.
- `push_front(x)`: first **decrement `head` circularly**, write `x` into the new `head` slot, then increment `size`.
- `pop_back()`: read element at `physical(size-1)` and decrement `size`; `head` need not change if elements remain.

All removals check **empty** first, and all additions check **full** first. When full, both `push_back` and `push_front` can call the same `grow` routine to **copy from logical front to logical back**, reset `head` to 0, and proceed with the insertion at the corresponding end.

~~~text
Logical deque: [ A, B, C ], full in a 3-slot buffer.
Want push_front(Z):

1. Grow, copy A, B, C into new[0..3), head=0:
   [ A ][ B ][ C ][ -- ][ -- ][ -- ]
     ^
    head

2. Move head backward one slot circularly, to 5:
   [ A ][ B ][ C ][ -- ][ -- ][ Z ]
                                 ^
                                head

Logical deque: Z, A, B, C.
~~~

Interesting detail: after `push_front`, data **wraps around again** right after being normalized during `grow`. This is **completely valid**. Normalization is merely a convenient intermediate state for copying; subsequent circular operations can place `head` at any valid index.

### Python: Extending `RingQueue` into a Deque

This snippet builds on `RingQueue` from Section 7 as an educational reuse, not as a requirement to use inheritance in production code.

~~~python
class RingDeque(RingQueue):
    def push_back(self, value):
        self.enqueue(value)

    def pop_front(self):
        return self.dequeue()

    def push_front(self, value):
        if self._size == self._capacity:
            self._grow_to_fit(self._size + 1)
        self._head = (self._head - 1) % self._capacity
        self._buffer[self._head] = value
        self._size += 1

    def pop_back(self):
        if self._size == 0:
            raise IndexError("pop_back from empty deque")
        index = (self._head + self._size - 1) % self._capacity
        value = self._buffer[index]
        self._buffer[index] = None
        self._size -= 1
        if self._size == 0:
            self._head = 0
        return value


d = RingDeque(initial_capacity=3)
d.push_back("B")
d.push_front("A")
d.push_back("C")
print(d.to_list())        # ['A', 'B', 'C']

d.push_front("Z")        # Grows 3 -> 6, then wraps head to the last slot.
print(d.to_list())        # ['Z', 'A', 'B', 'C']
print(d.debug_state()[0])  # 5

print(d.pop_back())       # C
print(d.pop_front())      # Z
print(d.to_list())        # ['A', 'B']
~~~

Real libraries may use different method names like `appendleft` and `popleft`. What matters is that each operation places values at the true **logical front or back**, never equating the physical start of the array with the logical front of the deque.

## 10. Cost Analysis: O(n) Resize, Amortized O(1) Insertion

Let `n = size` before the operation; assume copying/moving a single element costs O(1) and capacity grows by a **constant factor greater than 1**, such as doubling.

| Operation | Time | Auxiliary space | Reason |
| --- | --- | --- | --- |
| `enqueue` when slot available | **O(1)** | O(1) | Compute free slot, write element, increment size. |
| `dequeue` when non-empty | **O(1)** | O(1) | Read slot, advance head, decrement size. |
| Deque `push_front` or `pop_back` without grow | **O(1)** | O(1) | Update one index and one slot. |
| Full resize by copying | **O(n)** | **O(n)** while holding new buffer | Copy n elements in logical order, then swap buffers. |
| Single `enqueue`/`push_front` triggering grow | **O(n)** worst case | O(n) temporary | Includes copying n elements. |
| Single addition across long sequence with geometric growth | **Amortized O(1)** | Structure retains O(capacity) slots | Resizes become sparser as capacity grows. |
| Traversing/exporting whole queue in FIFO order | **Θ(n)** | O(1) extra if streamed per element | Must visit n logical elements. |
| Searching for a value without secondary index | **O(n)** worst case | O(1) | Queues do not natively support keyed lookup. |

### Amortization Argument

Suppose capacity starts at 1 and doubles whenever full. Across a sequence of N insertions, resizes copy roughly:

\[
1+2+4+8+\cdots<2N
\]

elements in total. Adding N writes for the newly inserted elements, total insertion work is **O(N)**, yielding **amortized O(1) per insertion**. Deque front insertions share the same bound because non-growing steps modify only one slot and `head`.

This argument requires **geometric growth without continuous shrinking**. If growing added only one slot each time and copied all n elements, total copied elements over N insertions would be:

\[
1+2+\cdots+(N-1)=\Theta(N^2),
\]

losing amortized O(1).

### Spare Capacity and Peak Memory

After growing from 5 to 10 slots and writing the 6th element, the queue uses six slots and holds four empty slots for future growth. Geometric growth trades memory overhead to reduce reallocation frequency.

During growth, **both the old and new buffers exist simultaneously** until copying completes. Peak memory can hold two regions, requiring O(n) extra element slots temporarily. After many dequeues without shrinking, `capacity` can remain large even when `size` is small; therefore retained memory is accurately described as **O(capacity)**, not always O(current size).

### What About Shrinking the Buffer?

A dynamic queue may expose `shrink_to_fit` or automatically shrink when elements drop well below capacity. When shrinking, **you must still copy in logical order**, never assuming physical elements start at index 0.

Never shrink after **every** removal or right at half capacity: alternating add/remove operations around a threshold can trigger **grow/shrink thrashing**, inflating total cost. Separating growth and shrink thresholds—for instance, shrinking only when `size ≤ capacity/4` by an appropriate factor—prevents oscillation; however, proving amortized bounds with both growth and shrinkage requires analyzing the **exact policy**.

### Caching and Locality

With an array storing values directly, elements sit near each other in memory. When wrapped around, logical elements span **two physical segments**, yet each segment remains contiguous, allowing sequential scans and segment copies to utilize cache lines effectively. After growing and normalizing, all n elements lie in one contiguous segment from index 0, ideal for linear scanning.

Compared to linked-list queues, the trade-off involves locality and metadata: linked lists avoid copying a large buffer during growth, yet must allocate and manage individual nodes, store `next` pointers, and often incur scattered memory accesses. Choose based on complexity, memory budget, operation frequency, and whether stable node addresses are required.

## 11. Testing Invariants and Common Mistakes

A thorough test suite checks beyond initialization with `head = 0`. It forces data to **wrap around** and then **grow while wrapped**. Scenarios to cover:

| Scenario | Representative state | Required guarantee |
| --- | --- | --- |
| Empty queue with no buffer | size = 0, capacity = 0 | First enqueue allocates buffer; dequeue handles empty. |
| Full without wrapping | head = 0, size = capacity | After grow, order is unchanged. |
| Not full and wrapped | head near end, size < capacity | Subsequent enqueue/dequeue cross boundary properly. |
| Full and wrapped | head != 0, size = capacity | Grow copies from head then wraps to old buffer start. |
| Single element left | size = 1, any valid head | Dequeue returns right item and transitions to empty. |
| Completely drained | size = 0, capacity > 0 | Can reset head = 0 and reuse buffer. |
| Element is `None` or `0` | Value matches "empty marker" | Valid item is never confused with empty state. |
| New allocation fails | Full, grow fails | No data loss; metadata unchanged. |
| Explicit reserve capacity | size preserved | No phantom elements created; order preserved. |
| Deque front-add right after grow | head moves from 0 to end of new buffer | Logical order remains right even when wrapped again. |

### Comparing Against a Reference Model

A simple logical sequence serves well as a test oracle: enqueue appends to the end, dequeue pops from the front; after each step compare `queue.to_list()` to the reference sequence and verify:

\[
0\le size\le capacity,\qquad
\operatorname{logical}(i)=buffer[(head+i)\bmod capacity].
\]

In Python, `collections.deque` also works as a reference model for double-ended operations as long as both use the same empty-handling rule. Randomized testing over long sequences catches bugs that only appear after many wrap-arounds. Behavioral testing complements—never replaces—invariant audits and memory-management review in C.

### Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Copying `buffer[0..size)` when head != 0 | Drops or scrambles FIFO order | Copy via `(head+i) mod old_capacity`. |
| Copying two segments in swapped order | Logical front segment ends up at the back | Copy from head to end first, then from start of old buffer. |
| Increasing capacity without relocating wrapped data | New modulo indices no longer match data | Normalize into new buffer or rearrange via a proven algorithm. |
| Resetting head to 0 before reading old buffer | Loses old logical starting offset | Commit head/capacity only after copy succeeds. |
| Modifying size during grow without enqueueing | Creates "phantom" logical elements | Grow updates only buffer/capacity/head; enqueue updates size. |
| Computing modulo when capacity = 0 | Division by zero | Allocate at least one slot before index arithmetic. |
| Using `head == tail` alone for empty/full without convention | Ambiguous states | Store `size` or use a documented sentinel slot. |
| Confusing `tail` as next write slot vs. last element | Peek or enqueue off by one | Pick and stick to one `tail` convention. |
| Using `None` slot value as empty marker | Cannot store valid `None` data | Track `size` and indices; check empty before access. |
| Forgetting to clear reference after dequeue | Retains objects longer than needed | Clear popped physical slot when storing references. |
| Reusing pointers into a replaced buffer | Use-after-free or wrong element access | Keep only logical indices/valid handles; recompute addresses. |

**Element addresses can be invalidated on growth:** once the old buffer is freed in C, any pointers into it become dangling. Never retain direct pointers to slots across operations that may grow unless the API guarantees pointer stability.

## 12. Practice Exercises and Application Questions

### Exercise 1 — Identifying Logical Order

A queue has `capacity=6, head=4, size=5`, and physical buffer:

~~~text
index:    0    1    2    3    4    5
buffer:  [C]  [D]  [E]  [--] [A]  [B]
~~~

List the dequeue order and find `tail_slot` before any new insertion.

**Answer:** physical indices in logical order are `4, 5, 0, 1, 2`, so dequeue returns **A, B, C, D, E**. Next write slot is `(4+5) mod 6 = 3`.

### Exercise 2 — Copying During Growth

Continuing Exercise 1, grow `capacity` to 12 using the normalization algorithm. Write the first five slots in the new buffer, new `head`, and new `size`.

**Answer:** the new buffer starts with **[A, B, C, D, E]**, `head=0`, `size=5`, `capacity=12`. Element count never changes solely from resizing.

### Exercise 3 — Computing Segment Sizes

A queue has `capacity=8, head=6, size=5`. Compute `first` and `second` for two-segment copying.

**Answer:** `first=min(5,8-6)=2`; `second=5-2=3`. Copy 2 slots from index 6 and 3 slots from index 0.

### Exercise 4 — Why Direct `memcpy` Is Wrong

Queue `capacity=5, head=3, size=5` has physical buffer **[F, G, H, D, E]**. If you allocate a 10-slot buffer, copy those five physical slots to indices 0–4, and set `head=0`, what becomes the front element?

**Answer:** **F**, whereas the true front element must be **D**. Copy segment D, E first, then F, G, H.

### Exercise 5 — Complexity

Why is normal enqueue `O(1)` and a single grow-triggering enqueue `O(n)`, yet N enqueues with capacity doubling still take `O(N)` total time?

**Answer hint:** copy sizes are roughly `1, 2, 4, 8, ...`, summing to less than a constant multiple of N; N new writes also take O(N).

### Exercise 6 — Handling Empty and `None`

In a Python queue allowing `enqueue(None)`, why can't you test `buffer[head] is None` to conclude the queue is empty? What should you check?

**Answer:** `None` can be valid data; check `size == 0`. When pop/dequeue fails, the API should signal an explicit error state rather than returning a value that collides with user data.

### Exercise 7 — Deque After Growth

A deque holds **[A, B, C]**, `size=capacity=3`, and `push_front(Z)` is called. After growing to 6, normalizing `head=0`, and inserting at front, what are `head` and the logical order?

**Answer:** `head` becomes **5**; the buffer holds A, B, C at indices 0, 1, 2 and Z at index 5; logical order is **Z, A, B, C**.

### Exercise 8 — Choosing a Representation

A service uses a queue for many processing requests. Enqueue/dequeue frequency is high, request volume fluctuates over time, and FIFO order is mandatory. Should it use an ordinary array with front-popping, a dynamic ring buffer, or another structure?

**Answer hint:** a **dynamic ring buffer** or library queue/deque with efficient double-ended operations is usually suitable, because dequeue only advances `head` in O(1) and growth copies only occasionally. Account for memory caps, out-of-memory/full policies, and concurrency needs. Plain `list.pop(0)` shifts O(n) elements.

### Exercise 9 — Critiquing `realloc`

Why is simply enlarging the physical buffer with `realloc`, keeping data and `head` in place, **insufficient** to preserve queue correctness if wrapped around previously?

**Answer:** `(head+i) mod capacity` uses the new capacity; positions past the old buffer's end no longer wrap to index 0 at the same point. Data in the leading segment of the old buffer has not been moved to its corresponding slots in the new layout.

---

**Key Takeaways:** **Physical order is not necessarily FIFO order** in a circular queue. When growing, **iterate from `head` in logical order**, copy exactly `size` elements into the new buffer, and optionally **set `head = 0`**. The two segments to copy have lengths `min(size, capacity-head)` and the remainder. Preserve the invariant **`0 ≤ size ≤ capacity`**, handle empty/full and allocation failures properly, and distinguish **O(n) for a single resize** from **amortized O(1) across a sequence of insertions**.
