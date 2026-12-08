# Deque Using a Circular Array or Linked Blocks

## 1. Why Does a Deque Need a Dedicated Representation?

A **deque** (*double-ended queue*) is a data structure supporting **inserting and removing elements at both the left (front) and right (back) ends**. It extends the capabilities of a FIFO queue (add at back, remove at front) and can also act as a LIFO stack (add at back, remove at back).

For instance, a job processor may pull normal tasks from the front of the queue yet occasionally push urgent tasks to the front; a **sliding window** algorithm drops expired items from the front while adding new items at the back; an edit history may append or undo at either boundary.

If you implement a deque using a **standard dynamic array** with `insert(0, x)` and `pop(0)`, each front operation may shift `O(n)` references. The two implementations studied in this lesson overcome that weakness:

1. **Circular array** (*ring buffer*): reuses front and back slots via modulo arithmetic, avoiding shifting the whole sequence after every operation.
2. **Linked blocks** (*segmented deque*): splits data across multiple fixed-size blocks holding several elements each, linking blocks to grow at both ends without copying the entire sequence into a single larger array.

In the **Queues and Deques** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we analyze the **invariants, operations, time, and memory** of both representations. This helps select the right structure across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs.

**After this lesson, you will be able to:**

- Accurately describe deque operations and invariants.
- Implement a circular-array deque using `head`, `size`, and `capacity`, including wrap-around indexing.
- Understand capacity growth, logical position normalization, and *amortized* time analysis.
- Build a deque using doubly linked blocks, tracking active element ranges inside each block.
- Compare both representations in terms of memory, cache locality, allocations, random access, and application fit.

## 2. Abstract Specification and L/R Invariants

A deque is an **abstract data type** (*ADT*). Its specification defines **what it can do**, without prescribing which array or linked nodes must back it.

| Operation | Meaning | Logical sequence after operation |
| --- | --- | --- |
| `append(x)` / `push_right(x)` | Insert on the right | `[a, b] → [a, b, x]` |
| `appendleft(x)` / `push_left(x)` | Insert on the left | `[a, b] → [x, a, b]` |
| `pop()` / `pop_right()` | Retrieve and remove right end | `[a, b, x] → [a, b]`, returns `x` |
| `popleft()` / `pop_left()` | Retrieve and remove left end | `[x, a, b] → [a, b]`, returns `x` |
| `peekleft()`, `peekright()` | Inspect either end without removing | Sequence unchanged |
| `is_empty()`, `size()` | Check emptiness and element count | Does not alter sequence |

Every end removal/inspection must check **non-empty**. Relative order of remaining elements must be preserved unless special ordering or custom rules dictate otherwise.

Example:

```text
Initialize     []
append("B")    [B]
appendleft("A") [A, B]
append("C")    [A, B, C]
popleft()      [B, C]       returns A
pop()          [B]          returns C
```

**Logical invariant:** after every successful operation, traversing from left to right visits the exact `n` active elements—none missing, none duplicated, and no relative reordering among unremoved elements.

### How Does a Deque Differ from a Queue, Stack, and Priority Queue?

| Structure | Processing order | Permitted ends |
| --- | --- | --- |
| **Stack** | LIFO | Typically one end only |
| **Queue** | FIFO | Insert at one end, remove at the other |
| **Deque** | Determined at each insert/remove | Both ends |
| **Priority queue/heap** | By priority key | By priority, not necessarily insertion time |

A deque is **not** a structure that automatically keeps high-priority elements at the front. Calling `appendleft` means **the caller explicitly chooses** to place an element at the front. To automatically extract the minimum/maximum priority task from arbitrary submissions, a heap is usually more suitable.

## 3. Approach 1: Circular Array

### 3.1. Why Is It Called "Circular"?

A **circular array** still occupies a physical region with slots numbered `0, 1, ..., c-1`. "Circular" refers to **how indices wrap**: after slot `c-1`, the next logical position wraps back to slot `0`.

```text
Physical storage with capacity c = 5:

  Index        0    1    2    3    4
             ┌────┬────┬────┬────┬────┐
  buffer     │ C  │ ·  │ ·  │ A  │ B  │
             └────┴────┴────┴────┴────┘
                                  ↑    ↑
                                 head  |

Logical sequence: [A, B, C]

Stepping from head = 3:
    3 → 4 → 0 → 1 → 2 → 3 → ...
```

An element's **logical** index differs from its **physical** index in the buffer. The front element need not sit at slot `0`.

### 3.2. Three Core Management Variables

A dynamic circular array can maintain:

- `buffer`: storage with `capacity = c > 0` slots.
- `head`: physical index of the **first logical element**, or a conventional index when empty.
- `size = n`: count of valid elements, with `0 ≤ n ≤ c`.

When `n > 0`, the logical element at position `i` (`0 ≤ i < n`) sits at:

\[
\operatorname{physical}(i)=(head+i)\bmod c
\]

The index where a **right-end addition** writes if space exists is:

\[
tail_{\text{slot}}=(head+n)\bmod c
\]

**Note:** `tail_slot` is the **next free write slot**, not the index of the last element. The last element, if `n > 0`, sits at `(head+n-1) mod c`.

### 3.3. Representation Invariants

1. `capacity > 0`; `0 ≤ size ≤ capacity`.
2. `0 ≤ head < capacity`.
3. Logical elements are the exact `size` slots at `(head+i) mod capacity` for `i=0..size-1`.
4. No two distinct valid logical positions map to the same physical slot when `size ≤ capacity`.
5. Slots outside the logical sequence **must not be treated as elements**, even if leftover data happens to sit there.

Because `size` is tracked, we distinguish **empty** (`size == 0`) from **full** (`size == capacity`), even though `(head+size) mod capacity` equals `head` in **both states**.

> Some circular-queue implementations omit `size` and intentionally reserve **one unused slot** to tell empty from full. That is a different invariant. Never mix formulas across those two designs.

## 4. Operations at Both Ends of a Circular Array

Assume at least one spare slot remains. All these operations compute a few indices and read/write at most one slot.

### 4.1. Add on the Right: `append(x)`

```text
Requires: size < capacity
slot = (head + size) mod capacity
buffer[slot] = x
size = size + 1
```

No shifting of existing elements is needed. If `head + size` exceeds `capacity - 1`, modulo wraps it back to the start of the buffer.

### 4.2. Add on the Left: `appendleft(x)`

```text
Requires: size < capacity
head = (head - 1 + capacity) mod capacity
buffer[head] = x
size = size + 1
```

Because `head` updates before writing, the new element becomes the logical front. `(head-1+capacity) mod capacity` keeps the index non-negative when using unsigned integers. In Python, `(head - 1) % capacity` suffices.

### 4.3. Remove from the Left: `popleft()`

```text
Requires: size > 0
value = buffer[head]
clear reference at buffer[head] if needed
head = (head + 1) mod capacity
size = size - 1
return value
```

**No shifting** of remaining elements toward the buffer start is required: we simply advance `head` past the removed slot.

### 4.4. Remove from the Right: `pop()`

```text
Requires: size > 0
slot = (head + size - 1) mod capacity
value = buffer[slot]
clear reference at buffer[slot] if needed
size = size - 1
return value
```

The last element sits at `(head+size-1) mod capacity`, so `pop()` leaves `head` unchanged unless you choose to **reset `head = 0` when empty** for easier testing.

### 4.5. Tracing a Complete Wrap-Around

Suppose `c = 5`, `head = 3`, `size = 3`, and the logical sequence is `[A, B, C]`:

| Step | Operation | `head` | `size` | Logical sequence from left to right |
| --- | --- | ---: | ---: | --- |
| 0 | Start | 3 | 3 | `[A, B, C]` |
| 1 | `append(D)`, writes slot 1 | 3 | 4 | `[A, B, C, D]` |
| 2 | `appendleft(X)`, writes slot 2 | 2 | 5 | `[X, A, B, C, D]` |
| 3 | `popleft()`, returns X | 3 | 4 | `[A, B, C, D]` |
| 4 | `pop()`, returns D | 3 | 3 | `[A, B, C]` |

After Step 2, the **physical** buffer is:

```text
Index        0    1    2    3    4
buffer      [C,   D,   X,   A,   B]
                       ↑
                     head=2

Logical sequence: X → A → B → C → D
                  2   3   4   0   1    (physical indices)
```

This is why you cannot simply print `buffer[0:size]` to recover the logical sequence once wrapped around.

## 5. Implementing a Dynamic Circular Array in Python

This educational model uses a `list` as a **physical buffer** whose capacity the class manages explicitly. Python's `list` already handles its own allocation; the goal here is illustrating index formulas and invariants, not claiming this beats `collections.deque` in RAM usage.

```python
class CircularDeque:
    def __init__(self, initial_capacity=4):
        if initial_capacity <= 0:
            raise ValueError("capacity must be positive")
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

    def _physical(self, logical_index):
        return (self._head + logical_index) % self.capacity

    def _grow(self):
        old_capacity = self.capacity
        new_capacity = max(2, 2 * old_capacity)
        new_buffer = [None] * new_capacity

        # Copy in LOGICAL order, even if wrapped into two segments.
        for i in range(self._size):
            new_buffer[i] = self._buffer[self._physical(i)]

        self._buffer = new_buffer
        self._head = 0

    def append(self, value):
        if self._size == self.capacity:
            self._grow()
        slot = self._physical(self._size)
        self._buffer[slot] = value
        self._size += 1

    def appendleft(self, value):
        if self._size == self.capacity:
            self._grow()
        self._head = (self._head - 1) % self.capacity
        self._buffer[self._head] = value
        self._size += 1

    def popleft(self):
        if self._size == 0:
            raise IndexError("popleft from empty deque")
        value = self._buffer[self._head]
        self._buffer[self._head] = None
        self._head = (self._head + 1) % self.capacity
        self._size -= 1
        if self._size == 0:
            self._head = 0
        return value

    def pop(self):
        if self._size == 0:
            raise IndexError("pop from empty deque")
        slot = self._physical(self._size - 1)
        value = self._buffer[slot]
        self._buffer[slot] = None
        self._size -= 1
        if self._size == 0:
            self._head = 0
        return value

    def peekleft(self):
        if self._size == 0:
            raise IndexError("peekleft from empty deque")
        return self._buffer[self._head]

    def peekright(self):
        if self._size == 0:
            raise IndexError("peekright from empty deque")
        return self._buffer[self._physical(self._size - 1)]

    def __iter__(self):
        # Assumes deque is not modified during iteration.
        for i in range(self._size):
            yield self._buffer[self._physical(i)]


d = CircularDeque(2)
d.append("B")
d.appendleft("A")
d.append("C")                 # Triggers capacity growth
print(list(d))                # ['A', 'B', 'C']
print(d.peekleft(), d.peekright())  # A C
print(d.capacity)             # 4
print(d.popleft())            # A
d.appendleft("X")
print(list(d))                # ['X', 'B', 'C']
print(d.pop())                # C
print(list(d))                # ['X', 'B']
```

**Why assign `None` after pop:** the buffer in this example holds Python references; clearing the old slot when removing an element ensures the buffer does not keep it alive unintentionally. `None` can still be a **valid data value** because valid slots are determined by `size`, **not by slot values**.

### 5.1. Invariants After Every Operation

After `append`, `appendleft`, `pop`, or `popleft`:

1. `0 ≤ _size ≤ capacity`.
2. `0 ≤ _head < capacity`.
3. Iterating `i=0.._size-1` via `_physical(i)` produces the exact data order.
4. No bulk shifting occurs for end additions/removals when space remains.
5. Removed slots are excluded from the logical sequence.

This example **does not automatically shrink** capacity when few elements remain. Shrinking can save steady-state memory, yet requires hysteresis to avoid repeated grow–shrink cycles when `size` oscillates around a threshold.

## 6. When the Circular Array Is Full: Growing While Preserving Order

When `size == capacity`, neither end can accept another element without changing storage. A **fixed-capacity deque** rejects or overwrites per policy; a **dynamic deque** typically grows its container.

Growth steps:

1. Allocate a new region of capacity `c_{\text{new}} > c_{\text{old}}`.
2. Iterate `i = 0..n-1` and copy the `i`-th logical element from `old[(head+i) mod c_old]` to `new[i]`.
3. Switch buffer to the new region, set `head = 0`, and keep `size = n`.
4. Insert the new element using the front or back formula.

```text
Old full array (capacity = 4, head = 2):

Index:       0    1    2    3
old        [C,   D,   A,   B]
Logical:    A → B → C → D

New array (capacity = 8):

Index:       0    1    2    3    4    5    6    7
new        [A,   B,   C,   D,   ·,   ·,   ·,   ·]
head = 0, size = 4
```

**Common mistake:** copying a physical slice from `old[0]` instead of starting at `head` turns `[A, B, C, D]` into `[C, D, A, B]`, corrupting **logical order** even though every element is still present.

### 6.1. Amortized Time

If `capacity` grows by a constant factor > 1 (such as doubling), total copy work from resizing across repeated insertions at both ends amortizes over those insertions. Thus:

- Add left/right **when space remains**: `O(1)`.
- A single addition triggering resize: may cost `O(n)`.
- Add left/right **amortized** over a sequence under a sound growth policy: `O(1)`.
- Remove left/right without shrinking: `O(1)`.

Do not claim "every insertion is `O(1)`" if the implementation may copy `n` elements on resize.

### 6.2. Memory and Allocation Peak

If each physical slot takes `s` bytes and capacity is `c`, the array takes roughly `c × s` bytes, excluding headers, padding, or referenced objects.

During growth, if old and new buffers coexist temporarily, **peak container memory** is roughly:

\[
M_{\text{peak, buffers}} \approx (c_{\text{old}} + c_{\text{new}})\,s
\]

For instance, a 1,024-slot buffer doubling to 2,048 slots at 8 bytes per slot uses roughly `(1024+2048) × 8 = 24,576` bytes simultaneously during copying, whereas the new buffer alone uses `16,384` bytes afterward. This is a **model estimate** excluding external object payloads.

Some allocators can expand in place, yet copy-to-new-buffer is the cleanest model to explain and verify for a circular deque.

### 6.3. Using Bitwise AND Instead of Modulo?

If `capacity` is always a power of 2, `i % capacity` on non-negative integers is equivalent to `i & (capacity - 1)`. Some compilers or libraries optimize this expression.

**Never replace `% capacity` with `& (capacity - 1)` unless capacity is guaranteed to be a power of 2**. Favor readable code first, and measure before optimizing.

## 7. Approach 2: Deque Using Linked Blocks

A dynamic circular array requires **one large contiguous region**, and resizing may relocate all elements into a new region. An alternative is **splitting the sequence into multiple fixed- or near-fixed-size blocks**, each storing multiple elements and linked via `prev`/`next`.

Example where each block holds up to `B = 4` slots:

```text
Left end                                                  Right end
   │                                                         │
   ▼                                                         ▼
┌──────────────┐       ┌──────────────┐       ┌──────────────┐
│ · │ A │ B │ C│ ◄───► │ D │ E │ F │ G│ ◄───► │ H │ I │ · │ ·│
└──────────────┘       └──────────────┘       └──────────────┘
  head_block                 middle block             tail_block

Logical sequence: [A, B, C, D, E, F, G, H, I]
```

In this simple model, each block holds a `values` array and **two half-open indices**:

- `lo`: index of the first active element in the block.
- `hi`: index immediately past the last active element in the block.
- Active elements in the block occupy `values[lo:hi]`.
- `0 ≤ lo ≤ hi ≤ B`.

Only the **leftmost and rightmost ends of the deque** gain or lose elements via the standard API. Middle blocks never shift data when growing at either end.

### 7.1. Block-Chain Invariants

1. The deque maintains references to `first_block` and `last_block`.
2. Each block has `prev`/`next` linked consistently; the first block has `prev is None`, the last block has `next is None`.
3. Within each block, active elements lie contiguously in `[lo, hi)`.
4. Traversing from `first_block` via `next` to `last_block`, and elements `lo` through `hi - 1` in each block, yields the exact logical sequence of `size` elements.
5. Interior blocks must never be empty. When an end block empties while other blocks still hold elements, unlink that empty block from the chain.
6. When the deque is empty, either keep **one empty block** ready for insertions or keep zero blocks with sentinel/`None`; stick to one convention consistently.

**Note:** linked blocks differ from a per-element linked list. Each block stores **multiple** elements, reducing allocations and pointer overhead compared to one node per element while improving spatial locality within each block.

### 7.2. Inserting and Removing at the Left End

Suppose `first_block` has `lo > 0`:

```text
APPENDLEFT(x):
    if first_block.lo == 0:
        create new block on the left (lo = hi = B)
        link new block at the front
    first_block.lo = first_block.lo - 1
    first_block.values[first_block.lo] = x
    size = size + 1
```

If the front block hits its left edge (`lo = 0`), **allocate a new block** and prepend it. The new block starts with `lo = hi = B`, then decrements `lo` to write at position `B - 1`. On `popleft`, increment `lo`; if the front block empties and a subsequent block exists, unlink it.

### 7.3. Inserting and Removing at the Right End

Symmetrically, if `last_block.hi < B`, write `x` at `values[hi]` and increment `hi`. When `hi == B`, allocate a new block on the right with `lo = hi = 0`.

`pop()` decrements `hi` and returns that element; if the rear block empties while a prior block exists, unlink it. **No shifting of the whole sequence** across blocks is needed.

### 7.4. Edge Cases to Handle

- **Empty deque:** both ends reference a single empty block or follow the designated empty state; disallow `pop`/`popleft`.
- **Single-element deque:** removing from either end must restore a valid empty state.
- **One end block full:** adding at that end allocates a new block even if the opposite end block still has spare slots.
- **Unlinking a block:** update both `prev` and `next` properly to avoid broken chains or lingering references.
- **Valid `None` values:** element counts come from `lo`, `hi`, and `size`, never from scanning for non-`None` slots.

## 8. Python Illustration of a Block-Based Deque

The code below uses a doubly linked list of blocks. For clarity and easy testing, when the deque empties, it resets to **one empty block centered in the middle**, ready for insertions in either direction.

```python
class _Block:
    __slots__ = ("values", "prev", "next", "lo", "hi")

    def __init__(self, block_size, lo, hi):
        self.values = [None] * block_size
        self.prev = None
        self.next = None
        self.lo = lo
        self.hi = hi


class BlockDeque:
    def __init__(self, block_size=8):
        if block_size < 2:
            raise ValueError("block_size must be at least 2")
        self._block_size = block_size
        self._size = 0
        self._reset_empty()

    def _reset_empty(self):
        middle = self._block_size // 2
        block = _Block(self._block_size, middle, middle)
        self._first = block
        self._last = block

    def __len__(self):
        return self._size

    def append(self, value):
        block = self._last
        if block.hi == self._block_size:
            new_block = _Block(self._block_size, 0, 0)
            block.next = new_block
            new_block.prev = block
            self._last = new_block
            block = new_block

        block.values[block.hi] = value
        block.hi += 1
        self._size += 1

    def appendleft(self, value):
        block = self._first
        if block.lo == 0:
            new_block = _Block(
                self._block_size,
                self._block_size,
                self._block_size,
            )
            new_block.next = block
            block.prev = new_block
            self._first = new_block
            block = new_block

        block.lo -= 1
        block.values[block.lo] = value
        self._size += 1

    def popleft(self):
        if self._size == 0:
            raise IndexError("popleft from empty deque")

        block = self._first
        value = block.values[block.lo]
        block.values[block.lo] = None
        block.lo += 1
        self._size -= 1

        if self._size == 0:
            self._reset_empty()
        elif block.lo == block.hi:
            next_block = block.next
            next_block.prev = None
            block.next = None
            self._first = next_block

        return value

    def pop(self):
        if self._size == 0:
            raise IndexError("pop from empty deque")

        block = self._last
        block.hi -= 1
        value = block.values[block.hi]
        block.values[block.hi] = None
        self._size -= 1

        if self._size == 0:
            self._reset_empty()
        elif block.lo == block.hi:
            prev_block = block.prev
            prev_block.next = None
            block.prev = None
            self._last = prev_block

        return value

    def __iter__(self):
        # Use only when deque is not mutated concurrently.
        block = self._first
        while block is not None:
            for i in range(block.lo, block.hi):
                yield block.values[i]
            block = block.next


d = BlockDeque(block_size=4)
d.append("A")
d.append("B")
d.append("C")          # May allocate a new block on the right
d.appendleft("X")
d.appendleft("Y")
d.appendleft("Z")      # May allocate a new block on the left
print(list(d))         # ['Z', 'Y', 'X', 'A', 'B', 'C']

print(d.popleft())     # Z
print(d.pop())         # C
print(list(d))         # ['Y', 'X', 'A', 'B']
```

**Model limitations:** elements live inside Python lists and each block is a separate Python object, so actual memory footprint does not match a C/C++ block deque. This implementation also lacks block-recycling *pools*, middle insert/erase APIs, fast indexing, or multi-threaded synchronization.

### 8.1. Why Are End Operations Still Fast?

- When the front/back block has room, an operation updates just one slot and one index: `O(1)`.
- When a new block is needed, it allocates a fixed-size `B`-slot block and updates a constant number of pointers. With **`B` chosen as a constant**, each end insertion/removal costs `O(1)` under standard operation and allocator models.
- In models treating block size `B` as a parameter, **initializing a new `B`-slot block** can cost `O(B)`; that does not contradict constant time once `B` is fixed by design.
- There is no **copying of all `n` elements** when adding a block. In exchange, multiple blocks incur headers, links, allocations, and partially unused end slots.

Some real-world libraries use a **block directory/index table** instead of direct `prev`/`next` links to speed up random indexing. The term *segmented deque* covers several variants; exact algorithms depend on library design.

## 9. Comparing Circular Array vs. Linked Blocks

Suppose a deque holds `n` elements, circular array capacity is `c ≥ n`, and each block holds up to `B` elements.

| Criterion | Dynamic circular array | Linked blocks |
| --- | --- | --- |
| Data layout | One contiguous container buffer | Multiple small buffers linked together |
| Add/remove at both ends | `O(1)` when space exists; amortized `O(1)` adds | Typical `O(1)` for fixed `B`, allocating blocks as needed |
| Resizing | May copy `O(n)` elements to a new buffer | Typically allocates and links a new block |
| Reserved unused memory | `c-n` empty slots, potentially large after resize | Spare slots inside end blocks plus link metadata |
| Peak memory on growth | May hold both old and new buffers simultaneously | Typically needs just one extra block plus allocator overhead |
| Cache locality | Usually good when scanning physical segments | Good within each block, less contiguous across blocks |
| Indexing by position `i` | `O(1)` via modulo | Can be `O(blocks traversed)` with only block links |
| Element addresses on growth | Resize can relocate element slots | Adding a new block leaves existing elements in place |
| Allocation frequency | Sparser with geometric capacity growth | Occurs whenever crossing block boundaries |
| Code complexity | Manage circular indices and resizing | Manage block links, `lo/hi` ranges, and block lifetimes |

**There is no universal winner.** Circular arrays have predictable locations and favor linear scanning. Block deques avoid peak full-sequence copies on growth at the cost of managing multiple blocks and links.

### 9.1. Simple Memory Modeling

If each element slot occupies `s` bytes:

- **Circular array:** `M ≈ c × s + metadata_container`.
- **Linked blocks:** `M ≈ K × (B × s + metadata_block) + metadata_container`, where `K` is the number of allocated blocks.

`metadata_block` includes `prev`, `next`, `lo`, `hi`, allocator headers, and alignment padding. In per-element linked lists, every element needs one or two pointers, yielding higher overhead for very large counts.

Never compare RAM using `n × s` alone: account for **spare capacity**, partially filled blocks, object overhead, allocator effects, and peak memory. In Python, `list` stores object references rather than inline values inside a single flat block.

### 9.2. Indexing in a Block Deque

With only `first_block/last_block` and block links, accessing the `i`-th element requires walking blocks and summing element counts. In the worst case, reaching the middle of the deque takes time linear in the number of blocks or elements.

An implementation adding a **block index table** can locate the target block faster, at the cost of extra metadata and maintaining that table as blocks come and go. **Never assume every deque supports `a[i]` in `O(1)` merely because elements sit inside sub-arrays.**

## 10. Using Python's `collections.deque`

In typical Python applications, use `collections.deque` instead of rolling your own deque just for fast front operations:

```python
from collections import deque

tasks = deque()
tasks.append("normal-1")
tasks.append("normal-2")
tasks.appendleft("urgent")

print(list(tasks))        # ['urgent', 'normal-1', 'normal-2']
print(tasks.popleft())    # urgent
print(tasks.pop())        # normal-2
print(list(tasks))        # ['normal-1']
```

In **CPython**, `collections.deque` uses linked blocks internally, though **block size, block-reuse policies, and internal details are not fixed API contracts** across Python versions or interpreters.

Key points to remember:

- `append`, `appendleft`, `pop`, `popleft` are designed for fast end operations, typically `O(1)`.
- Indexing near either end is fast, while accessing an element **in the middle** can cost `O(n)`; if random access is frequent, `list` or arrays are better candidates.
- `deque(maxlen=k)` is a **bounded-length** deque: when full, adding at one end **automatically discards an element from the opposite end**. That differs semantically from an unbounded dynamic deque.
- Individual operations on `collections.deque` provide documented thread-safety guarantees, yet **multi-step dependent sequences do not automatically form atomic transactions**. Never assume entire concurrent workflows are safe simply because they use `deque`.

### 10.1. Using a Max-Length Deque

```python
from collections import deque

recent = deque(maxlen=3)
for item in ("A", "B", "C", "D"):
    recent.append(item)

print(list(recent))       # ['B', 'C', 'D']
recent.appendleft("X")
print(list(recent))       # ['X', 'B', 'C']
```

This neatly **keeps at most the `k` most recent events** without manual eviction logic. However, if dropping old data is unacceptable, never use `maxlen` solely to cap RAM without defining the full-buffer policy.

## 11. Deque Applications in Algorithms and Systems

### 11.1. Sliding Window Maximum: Monotonic Deque

Given a sequence `values` and window length `k`, find the **maximum** in every contiguous window of length `k`.

Scanning `max` per window takes `O(nk)` time. A **monotonic deque** stores candidate **indices** under two invariants:

1. Indices in the deque increase strictly from left to right, and all belong to the current window after expiring stale indices.
2. Values at the stored indices **decrease strictly** from left to right in the implementation below.

```python
from collections import deque

def window_max(values, k):
    n = len(values)
    if not 1 <= k <= n:
        raise ValueError("Require 1 <= k <= len(values)")

    candidates = deque()  # Indices, not values.
    answer = []

    for i, value in enumerate(values):
        # Drop candidates outside the window [i-k+1, i].
        while candidates and candidates[0] <= i - k:
            candidates.popleft()

        # Trailing candidates no better than the new value.
        while candidates and values[candidates[-1]] <= value:
            candidates.pop()

        candidates.append(i)

        if i >= k - 1:
            answer.append(values[candidates[0]])

    return answer


print(window_max([2, 1, 5, 3, 4, 6], 3))  # [5, 5, 5, 6]
```

**Why is this correct?** The front index always lies in the window and holds the largest value among remaining candidates. Any trailing index with value `≤` the new `value` can never beat the new index in any future window containing both, so it can safely be discarded.

Each index is **appended at most once** and removed from the deque **at most once**, from either end. Hence total time is `O(n)` and worst-case auxiliary space is `O(k)`. This showcases the strength of a deque: the **left end** drops expired items, while the **right end** prunes dominated candidates.

### 11.2. BFS and 0–1 BFS

Unweighted-graph **BFS** uses a FIFO queue. A deque implements a queue cleanly using only `append` and `popleft`.

In **0–1 BFS** on graphs whose edge weights are strictly **0 or 1**, a deque prioritizes vertices improved via weight-0 edges using `appendleft`, and weight-1 edges using `append`:

```python
from collections import deque

def zero_one_bfs(graph, source):
    # graph[u] = [(v, weight)], weight is strictly 0 or 1.
    n = len(graph)
    if not 0 <= source < n:
        raise IndexError("Invalid source vertex")

    inf = float("inf")
    dist = [inf] * n
    dist[source] = 0
    dq = deque([source])

    while dq:
        u = dq.popleft()
        for v, weight in graph[u]:
            if weight not in (0, 1):
                raise ValueError("0-1 BFS only supports weights 0 or 1")
            new_dist = dist[u] + weight
            if new_dist < dist[v]:
                dist[v] = new_dist
                if weight == 0:
                    dq.appendleft(v)
                else:
                    dq.append(v)

    return dist


graph = [
    [(1, 0), (2, 1)],
    [(2, 0), (3, 1)],
    [(3, 1)],
    [],
]
print(zero_one_bfs(graph, 0))    # [0, 0, 0, 1]
```

In this simple version, a vertex can enter the deque multiple times as its distance improves. With 0/1 weights and proper deque operations, 0–1 BFS can achieve `O(V+E)` time on adjacency lists; production implementations should maintain distance invariants and validate inputs. **Never use 0–1 BFS for arbitrary weights**; for general non-negative weights, Dijkstra's algorithm with a priority queue is appropriate.

### 11.3. Other Use Cases

- **Recent event history:** a bounded `deque(maxlen)` automatically discards the oldest events.
- **Double-ended task queues:** routine jobs append on the right, immediate-priority jobs push on the left, when business policy permits.
- **Bidirectional search:** certain algorithms add/remove at both ends to manage search frontiers.
- **Special-order undo/redo:** a deque helps when mutating both ends, though for simple undo a single stack is usually simpler and easier to keep invariant-safe.

Just because a deque supports both ends does not mean every problem needs one. Choose based on the **dominant access pattern**, not simply because an API offers more methods.

## 12. Common Mistakes and How to Prevent Them

### Mistake 1 — Confusing `tail_slot` with the Last Element

In a circular array, `(head+size) mod capacity` is the **next write slot** when not full. The actual last element lies at `(head+size-1) mod capacity`. Mixing these up reads an empty slot or overwrites an element.

### Mistake 2 — Failing to Distinguish Empty from Full

With only `head` and `tail` and neither `size` nor a reserved slot, both states yield `head == tail`. Pick **one clear invariant** to tell them apart.

### Mistake 3 — Copying the Physical Buffer Instead of Logical Sequence on Resize

When `head != 0`, the logical sequence can span two physical segments. Copy in order `(head+i) mod capacity` and reset `head=0`.

### Mistake 4 — Not Handling an Empty Deque

`pop` and `popleft` on an empty deque require an explicit error or failure return. Never read a stale buffer slot as valid data.

### Mistake 5 — Using `None` as the Valid-Slot Criterion

`None` can be real user data. **`size` and indices** determine which elements belong to the deque. Setting popped slots to `None` is strictly container reference cleanup in Python.

### Mistake 6 — Unlinking a Block Without Maintaining Both Directions

In a block deque, when the front block empties and is removed, set `next_block.prev = None`; when the rear block empties, set `prev_block.next = None`. Forgetting either link leaves dangling blocks or corrupts invariants.

### Mistake 7 — Forgetting to Restore a Valid Empty State

After removing the final element, `first_block` and `last_block` must obey the same convention, such as pointing to one centered empty block. Never leave one end pointing to a discarded block and the other elsewhere.

### Mistake 8 — Assuming Every Deque Supports Fast Middle Indexing

A block deque linked without a directory table may walk multiple blocks to reach a middle element. Never generalize `O(1)` at **both ends** to `O(1)` at **all indices**.

### Mistake 9 — Confusing Time Cost with Peak Memory

A circular array uses `O(c)` container space, yet during resizing it may hold both old and new buffers simultaneously. A block deque avoids a full-sequence copy on growth, yet incurs multiple block headers/allocations.

### Mistake 10 — Mistaking a Deque for a Thread-Safe or Lock-Free Structure

Any deque is **not automatically safe for concurrent multi-threaded updates**. Read the library's API contract or design proper synchronization; never infer concurrency safety from L/R properties.

## 13. Testing Invariants of Both Implementations

### 13.1. Core Operation Test Suite

For both representations, verify:

1. Empty initialization: `len(d) == 0`, both `pop` and `popleft` handle emptiness.
2. Add one item on left and right; remove from both ends.
3. Multiple `appendleft` calls causing `head` to wrap past slot `0` in a circular array.
4. Repeated `popleft` then `append` reusing freed physical slots.
5. Add when circular array is full: resize must preserve **exact logical order**.
6. Cross left/right block boundaries: allocate new block, unlink empty block, update bidirectional links.
7. Interleave adds/removals down to empty, then refill.
8. Insert `None` and duplicate values; never confuse with empty slots.

### 13.2. Verifying Results Against a Reference Model

When developing a custom deque, test against a **plain list as an oracle** executing the same operations. Even if `list.insert(0, ...)` is slow, it is ideal in small tests to verify logical state after every step.

```python
def assert_deque_matches(d, expected):
    assert list(d) == expected
    assert len(d) == len(expected)


for deque_type in (CircularDeque, BlockDeque):
    d = deque_type()
    expected = []

    for x in (1, 2, 3, 4, 5, 6):
        d.append(x)
        expected.append(x)
        assert_deque_matches(d, expected)

    for x in (-1, -2, -3):
        d.appendleft(x)
        expected.insert(0, x)
        assert_deque_matches(d, expected)

    while expected:
        if len(expected) % 2:
            assert d.popleft() == expected.pop(0)
        else:
            assert d.pop() == expected.pop()
        assert_deque_matches(d, expected)

    d.append(None)
    assert_deque_matches(d, [None])
    assert d.pop() is None
    assert_deque_matches(d, [])
```

This test assumes both classes from earlier sections **are defined in the same program**. It is an illustrative test; production code should add reproducible seeded randomized tests, allocation-failure scenarios, stress tests, and concurrent-modification policies if supported.

### 13.3. Bugs Caught by Invariant Checks

For **`CircularDeque`**, after every operation:

\[
0 \le size \le capacity,\qquad 0\le head < capacity.
\]

For every valid `i`, `buffer[(head+i) mod capacity]` matches the `i`-th logical element.

For **`BlockDeque`**, walking from `first_block` via `next` must reach `last_block` without cycles; `prev/next` links are symmetric, and the sum of `hi-lo` across blocks equals `size`. No empty interior blocks may exist when `size > 0`.

Full invariant verification can take `O(n)` or `O(K)` in block count, making it suitable for debug/test suites rather than every hot-path operation.

## 14. Process for Selecting a Representation

1. **Lock down required operations:** FIFO only, LIFO only, both ends, or genuine random indexing / priority?
2. **Inspect capacity and fluctuation:** is `n` nearly fixed or wildly varying? Hard limit or dynamically growing?
3. **Evaluate peak memory:** circular array resizing may require two buffers temporarily; block deques add metadata and per-block allocations.
4. **Evaluate locality:** sequential scans benefit from contiguous buffers; block deques retain locality within each block.
5. **Determine acceptable complexity:** end operations are typically `O(1)` or amortized `O(1)`, while middle access and resizing behave differently.
6. **Control invariants:** circular arrays require modulo and full/empty checks; block deques require bidirectional links and per-block active ranges.
7. **Prefer the standard library when suitable:** in Python use `collections.deque`; build your own only for study or measured specialized needs.

**Selection takeaway:** use a **circular array** for compact design, strong cache locality, easy logical indexing, and acceptable resizing; use **linked blocks** when growing at both ends without relocating existing elements and accepting block management overhead; use **another structure** if priority ordering, keyed lookup, or frequent middle mutations are central.

## 15. Self-Check Exercises

**Exercise 1 — Index Mapping.** A circular array has `capacity = 7`, `head = 5`, `size = 4`, logical elements `[A, B, C, D]`. Find each element's physical index, the write slot for `append(E)`, and `head` after `appendleft(X)` (each evaluated independently from the initial state).

**Exercise 2 — Distinguishing Full and Empty.** Why is comparing `head == tail_slot` insufficient when both are computed modulo `capacity`? Name two ways to distinguish the two states.

**Exercise 3 — Order-Preserving Resize.** A buffer has `capacity = 4` and physical contents `[C, D, A, B]`, with `head = 2`, `size = 4`. Sketch the normalized capacity-8 buffer; explain why copying `buffer[0:4]` verbatim is wrong.

**Exercise 4 — Tracking Blocks.** In a block deque with `B = 4`, the front block has `lo = 0` and the rear block has `hi = 4`. On `appendleft(X)` followed by `append(Y)`, which blocks are allocated? What are their initial `lo/hi` indices?

**Exercise 5 — Empty Invariant.** In `BlockDeque`, what must happen when `pop()` removes the final element? Why isn't decrementing `size` alone sufficient?

**Exercise 6 — Complexity Analysis.** Compare `list.pop(0)`, `CircularDeque.popleft()`, and `BlockDeque.popleft()` in time, allocations, and memory locality. State the assumption that `B` is constant.

**Exercise 7 — Sliding Window.** Given `values = [2, 1, 5, 3, 4, 6]` and `k = 3`, write the window maxima and explain why each index is added and removed at most once.

**Exercise 8 — Choosing a Structure.** System 1 processes jobs FIFO, System 2 automatically picks the highest-priority job, and System 3 pushes urgent jobs straight to the front. Match queue, heap/priority queue, or deque to each and state its ordering invariant.

**Exercise 9 — Memory Trade-Offs.** With `n = 100,000` elements, a circular array has `capacity = 131,072` slots at 8 bytes per slot. Compute container bytes and spare slots. For a block deque with `B = 64`, list the memory components needed before concluding which uses less RAM.

### Selected Answer Hints

- **Exercise 1:** `A, B, C, D` sit at slots `5, 6, 0, 1`. `append(E)` writes slot `2`; `appendleft(X)` from the initial state sets `head = 4`. These are **two independent operations from the initial state**, not sequential steps.
- **Exercise 2:** store `size` in `[0, capacity]`, or reserve one empty slot and define full when the tail's next position meets head.
- **Exercise 3:** new array holds `[A, B, C, D, ·, ·, ·, ·]`, `head = 0`, `size = 4`.
- **Exercise 7:** output `[5, 5, 5, 6]`; indices leave when expired or dominated by a better newer value and never re-enter.
- **Exercise 9:** `131,072 × 8 = 1,048,576` container bytes, `31,072` spare slots; for linked blocks, include block count, empty slots per end block, `prev/next` pointers, `lo/hi`, object headers, and allocator overhead.

## 16. Key Takeaways

A **deque** supports inserting and removing at **both ends**. A **circular array** tracks `head`, `size`, and `capacity`, mapping logical index `i` to `(head+i) mod capacity` so end operations require no bulk shifting; when full, resizing copies `O(n)` elements yet insertions remain amortized `O(1)` under a sound growth policy. A **linked-block deque** stores multiple elements per block and links blocks at either end to avoid full-sequence copies on growth, trading off link management and allocation overhead. Select based on **invariants, operation patterns, peak memory, indexing needs, and implementation complexity**, not merely the structure's name.
