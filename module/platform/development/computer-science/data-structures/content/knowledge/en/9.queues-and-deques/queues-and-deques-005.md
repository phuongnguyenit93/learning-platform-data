# Distinguishing Full and Empty States in a Circular Buffer

> **Chapter:** Queues and Deques  
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A **circular buffer** (*ring buffer*) uses an array with a finite number of slots to store data in sequence, yet instead of shifting all elements after each removal, it lets indices advance **circularly**. Upon reaching the end of the array, the index wraps back to `0`. This technique forms the foundation for implementing efficient **FIFO queues** and **double-ended queues** (*deques*).

The hardest part is not the modulo formula, but **distinguishing the empty state from the full state**. In many implementations, both states can yield `head == tail`. Relying solely on those two indices leaves the program unable to tell whether to reject a removal or reject an insertion.

This lesson builds the contract, invariants, and four common solutions: **storing an element count `size`**, **reserving one empty slot**, **using a `full` flag**, and **using monotonically increasing read/write counters**. We also examine applying them to deques, data wrapping across array boundaries, common mistakes, and time/space complexity. These concepts align with the overarching goal of `COMPUTER_SCIENCE_DATA_STRUCTURES`: selecting the right structure among arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs based on operations and invariants.

## 1. Index Conventions Before Discussing Full/Empty

Consider a buffer with `C` slots, where valid physical indices are `0,1,...,C-1`, with `C > 0`.

This lesson uses the convention:

- `head`: **index of the slot containing the next element to be removed** if the queue is non-empty.
- `tail`: **index of the slot where the next new element will be written** if the queue is not full. `tail` is the *next write index*, **not** the index of the last element.
- `size`: number of logical elements currently stored, tracked by a counter when implemented.
- `capacity = C`: number of physical slots in the array.
- `next(i) = (i + 1) mod C`: the index immediately after `i` circularly.

For a FIFO queue, the **first element in is the first element out**:

```text
enqueue(A), enqueue(B), enqueue(C)

Logical order:
front → [ A | B | C ] ← back

dequeue() → A
dequeue() → B
dequeue() → C
```

A physical layout might look like this:

```text
C = 5
Index:     0     1     2     3     4
Slot:    [ D | E | · | B | C ]
                       ↑
                      head = 3

Logical order: B → C → D → E
tail = 2 (next position to write)
size = 4
```

Even though `D` and `E` sit at the start of the array, they **come after** `B` and `C` in queue order. You cannot infer logical order merely by reading the physical array left to right.

### 1.1. Circular Index Advancement

If `C = 5`, repeatedly incrementing an index produces:

```text
0 → 1 → 2 → 3 → 4 → 0 → 1 → 2 → ...
```

Key formula:

\[
\operatorname{next}(i) = (i+1)\bmod C.
\]

With `C > 0` and `0 ≤ i < C`, the result always lies in `[0,C)`. `enqueue` typically writes at `tail` then advances `tail`; `dequeue` typically reads at `head` then advances `head`. The step count is constant, avoiding shifting remaining elements.

In some texts, `rear` or `tail` is instead defined as the **position of the current last element**. When reading another algorithm, verify its convention before copying full/empty conditions: the formulas here assume `tail = next write slot`.

## 2. Why `head` and `tail` Alone Are Not Enough

Start with a four-slot array, `head=tail=0`. The queue is empty:

```text
Index:   0     1     2     3
        [ · | · | · | · ]
          ↑
       head=tail=0
State: EMPTY
```

Insert four elements in a row:

```text
enqueue(A) → write slot 0, tail=1
enqueue(B) → write slot 1, tail=2
enqueue(C) → write slot 2, tail=3
enqueue(D) → write slot 3, tail=0

Index:   0     1     2     3
        [ A | B | C | D ]
          ↑
       head=tail=0
State: FULL
```

Both **empty** and **full** give `head == tail == 0`. Modulo arithmetic discards "how many positions have been traversed since the last check."

In other words, storing only the remainders of two counters modulo `C` cannot distinguish a logical distance of `0` from `C`:

\[
0 \bmod C = C \bmod C = 0.
\]

The program needs **an additional invariant or representation convention** to disambiguate states. This is not a minor syntax detail: a wrong check can overwrite unread elements or read from an empty queue.

## 3. Approach 1 — Store a `size` Variable: Use Every Slot

This is the easiest approach to teach and verify. Store three variables `head`, `tail`, `size` alongside an array of `C` slots.

### 3.1. Invariants

\[
0 \le \text{size} \le C,\qquad
0 \le \text{head},\text{tail}<C.
\]

Under the convention that `tail` is the next write slot, we always have:

\[
\text{tail}=(\text{head}+\text{size})\bmod C.
\]

The physical slot of the `i`-th logical element from the front is:

\[
\operatorname{slot}(i)=(\text{head}+i)\bmod C,\quad
0\le i<\text{size}.
\]

Both state conditions become unambiguous:

```text
empty ⇔ size == 0
full  ⇔ size == C
```

Whenever `head == tail`, checking `size` tells us immediately:

- `size = 0`: empty;
- `size = C`: full.

Under valid states obeying the invariant above, no other case produces `head == tail`.

### 3.2. Enqueue and Dequeue

Pseudocode:

```text
enqueue(x):
    if size == C:
        signal "full"
    buffer[tail] = x
    tail = (tail + 1) mod C
    size = size + 1

dequeue():
    if size == 0:
        signal "empty"
    x = buffer[head]
    clear reference at buffer[head] if needed
    head = (head + 1) mod C
    size = size - 1
    return x
```

The **precondition** for `enqueue` is `size < C`; the postcondition appends `x` to the logical sequence and sets `size' = size + 1`. The **precondition** for `dequeue` is `size > 0`; the postcondition returns the old front element and sets `size' = size - 1`. Remaining logical elements preserve their order.

Notably, after removing the last element, `head == tail` can occur at **any physical index**. Resetting both to `0` to represent emptiness is unnecessary; doing so is strictly an optional normalization choice.

### 3.3. Tracing an Operation Sequence Across the Array Boundary

Use `C=4`. The table uses `·` for slots not holding a logical element.

| Completed operation | Buffer at indices `0..3` | `head` | `tail` | `size` | Logical FIFO sequence |
|---|---|---:|---:|---:|---|
| Initialize | `[·,·,·,·]` | 0 | 0 | 0 | `[]` |
| `enqueue(A)` | `[A,·,·,·]` | 0 | 1 | 1 | `[A]` |
| `enqueue(B)` | `[A,B,·,·]` | 0 | 2 | 2 | `[A,B]` |
| `enqueue(C)` | `[A,B,C,·]` | 0 | 3 | 3 | `[A,B,C]` |
| `enqueue(D)` | `[A,B,C,D]` | 0 | 0 | 4 | `[A,B,C,D]` |
| `dequeue() → A` | `[·,B,C,D]` | 1 | 0 | 3 | `[B,C,D]` |
| `dequeue() → B` | `[·,·,C,D]` | 2 | 0 | 2 | `[C,D]` |
| `enqueue(E)` | `[E,·,C,D]` | 2 | 1 | 3 | `[C,D,E]` |
| `enqueue(F)` | `[E,F,C,D]` | 2 | 2 | 4 | `[C,D,E,F]` |

In the last row, `head == tail == 2`, yet `size=4`, so the queue is **full**, not empty. Subsequent `dequeue()` calls must return `C, D, E, F`, not `E, F, C, D`.

This clearly demonstrates the difference between **physical slot order** and **logical data order**.

### 3.4. Case `C=1`

Storing `size` still works with a single slot:

```text
Initially: head=tail=0, size=0 → empty
Add X:     head=tail=0, size=1 → full
Remove X:  head=tail=0, size=0 → empty
```

Modulo with `C=0` causes division by zero. Require `C>0`, or add a dedicated branch for zero-slot structures.

## 4. Approach 2 — Reserve One Empty Slot: No `size` Variable Needed to Distinguish States

A common technique **forbids the buffer from using all physical slots**. Given an array of `C` slots, we store at most `C-1` elements.

Rules:

```text
empty ⇔ head == tail
full  ⇔ next(tail) == head
next(i) = (i + 1) mod C
```

When `tail` is just one slot behind `head`, we treat the buffer as **full by contract**; the remaining physically empty slot acts as a separator.

### 4.1. Illustration with Five Physical Slots

```text
C = 5
Maximum usable capacity = 4

Empty:
[ · | · | · | · | · ]
  ↑
head=tail=0

After adding A,B,C,D:
[ A | B | C | D | · ]
  ↑               ↑
head=0           tail=4

next(tail) = next(4) = 0 = head
→ FULL under the reserve-one-slot convention
```

If a fifth element were allowed, `tail` would land on `head` and become indistinguishable from empty. Hence the "full" check **must execute before** writing.

### 4.2. Pseudocode

```text
enqueue(x):
    if (tail + 1) mod C == head:
        signal "full"
    buffer[tail] = x
    tail = (tail + 1) mod C

dequeue():
    if head == tail:
        signal "empty"
    x = buffer[head]
    clear old reference if needed
    head = (head + 1) mod C
    return x
```

Because `size` is not stored, if you need the length from the two indices in a valid sequential model, compute:

\[
\text{size}=(\text{tail}-\text{head}+C)\bmod C.
\]

This formula yields values from `0` to `C-1`; it **never equals `C`**, consistent with reserving one slot.

**Usage requirement:** generally requires `C≥2` to hold at least one element. With `C=1`, the structure can represent empty, but maximum logical capacity is 0.

### 4.3. Pros and Cons

Pros:

- Only `head` and `tail` are needed to determine state in a standard sequential model.
- Empty/full checks are concise and efficient for fixed capacities.
- Fits certain data-stream buffers or producer–consumer rings well.

Cons:

- **One usable slot is sacrificed.** To hold up to `K` elements, allocate at least `K+1` physical slots.
- Readers can easily confuse physical `capacity` with maximum element count.
- Multi-threaded safety **does not arise automatically** from omitting `size`; proper memory synchronization is still required.

Naming fields `physical_capacity` and `usable_capacity` helps avoid ambiguity: under this convention, `usable_capacity = physical_capacity - 1`.

## 5. Approach 3 — Use a `full` Flag to Separate Coincident Indices

The third approach stores a boolean `full` alongside `head` and `tail`, allowing all `C` slots to be used.

State invariants:

```text
empty ⇔ (head == tail) AND (full == False)
full  ⇔ full == True

In valid states:
full == True ⇒ head == tail
If head != tail ⇒ neither empty nor full
```

A more symmetric check can be written:

```text
is_full()  = (head == tail) and full
is_empty() = (head == tail) and not full
```

Note that in a valid algorithm, after every operation `full=True` only occurs when `head==tail`. Never allow a state where `full=True` while the two indices differ.

### 5.1. Flag Update Order

Pseudocode:

```text
enqueue(x):
    if full:
        signal "full"
    buffer[tail] = x
    tail = (tail + 1) mod C
    full = (tail == head)

dequeue():
    if head == tail AND not full:
        signal "empty"
    x = buffer[head]
    clear old reference if needed
    head = (head + 1) mod C
    full = False
    return x
```

After every successful removal, the structure is guaranteed **no longer full**, so setting `full=False` is valid. After every successful insertion, if `tail` catches up to `head`, it just filled the last slot and became full.

When empty, `head==tail` and `full=False`. When full, `head==tail` and `full=True`. For `C=1`, this method still distinguishes both states.

### 5.2. Trade-Offs

- Wastes no slots.
- Needs no element counter if the API does not frequently query length.
- Requires consistently updating `full` **after every enqueue/dequeue**; missing one branch breaks conditions.
- If `O(1)` length queries are needed, either maintain an extra counter or compute from indices and flag: when `full=True`, `size=C`; otherwise `size=(tail-head+C) mod C`.

Both a `size` variable and a `full` flag use only `O(1)` metadata memory. Prefer the simpler option matching your API contract rather than assuming one is universally "fastest" in every environment.

## 6. Approach 4 — Monotonic Read/Write Counters: Preserving Logical Distance

Instead of storing indices already reduced modulo `C`, we can store two **logical counters**:

- `read_count`: total number of elements successfully removed.
- `write_count`: total number of elements successfully inserted.

In a **non-overflowing** integer model:

\[
\text{size} = \text{write_count}-\text{read_count}.
\]

Read and write positions in the array:

\[
\text{head}=\text{read_count}\bmod C,\quad
\text{tail}=\text{write_count}\bmod C.
\]

Conditions:

```text
empty ⇔ write_count == read_count
full  ⇔ write_count - read_count == C

Invariant:
0 ≤ write_count - read_count ≤ C
```

With `C=4`, after writing 8 elements and reading 4:

```text
write_count = 8
read_count  = 4
head = 4 mod 4 = 0
tail = 8 mod 4 = 0

write_count - read_count = 4 = C → FULL
```

If `write_count=read_count=8`, both modulo indices are still 0, yet the difference is 0 → **EMPTY**.

### 6.1. Integer Overflow and Counter Subtraction

In real programs, counters use finite-width integers that can **wrap around on overflow**. You cannot simply subtract signed integers across overflow and assume the result holds.

An unsigned-counter design can subtract modulo the integer width, provided you **prove the bounds** (e.g., `C` is smaller than the distinguishable range of the difference), handle wrap-around consistently, and enforce synchronization under multithreading. Never copy a counter-difference trick from a lock-free ring buffer without those constraints.

Monotonic counters are also useful for event ordering or throughput monitoring, though physical indexing still applies `mod C` on array access.

## 7. Comparison of the Four Strategies

| Strategy | Empty when | Full when | Max elements | Extra metadata | Key considerations |
|---|---|---|---|---|---|
| **`size` variable** | `size=0` | `size=C` | `C` | One counter | Maintain `0≤size≤C` and `tail=(head+size) mod C` |
| **Reserve one slot** | `head=tail` | `next(tail)=head` | `C-1` | No `size`/flag needed | Must distinguish physical vs. logical capacity |
| **`full` flag** | `head=tail` and `not full` | `full=True` | `C` | One boolean | Must update flag after every operation |
| **Monotonic counters** | `write=read` | `write-read=C` | `C` | Two logical counters | Must handle overflow and synchronization properly |

There is no single absolute winner. For a single-threaded queue with a `len()` API, `size` is usually clearest. For a small fixed buffer, sacrificing one slot can simplify checks. When code already tracks read/write counts, monotonic counters fit naturally. Lock-free multi-threaded structures additionally require proofs of **memory ordering, atomicity, and slot ownership**; the table above only classifies state detection.

## 8. Complete Python Example: Circular Queue Using `size`

This example uses a Python list as the slot array along with `head`, `tail`, and `size`. To allow `None` as a valid user element, it uses a **private sentinel** to represent an empty slot.

Written for Python 3.10+:

```python
from __future__ import annotations

from typing import Generic, Iterator, TypeVar, cast

T = TypeVar("T")
_EMPTY = object()


class RingQueue(Generic[T]):
    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._slots: list[object] = [_EMPTY] * capacity
        self._head = 0
        self._tail = 0
        self._size = 0

    @property
    def capacity(self) -> int:
        return len(self._slots)

    def __len__(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        return self._size == 0

    def is_full(self) -> bool:
        return self._size == self.capacity

    def enqueue(self, value: T) -> None:
        if self.is_full():
            raise OverflowError("ring queue is full")

        self._slots[self._tail] = value
        self._tail = (self._tail + 1) % self.capacity
        self._size += 1

    def dequeue(self) -> T:
        if self.is_empty():
            raise IndexError("ring queue is empty")

        value = self._slots[self._head]
        assert value is not _EMPTY

        # Do not retain a reference to the removed element.
        self._slots[self._head] = _EMPTY
        self._head = (self._head + 1) % self.capacity
        self._size -= 1
        return cast(T, value)

    def peek(self) -> T:
        if self.is_empty():
            raise IndexError("ring queue is empty")
        value = self._slots[self._head]
        assert value is not _EMPTY
        return cast(T, value)

    def __iter__(self) -> Iterator[T]:
        # Do not mutate the structure while iterating.
        for offset in range(self._size):
            index = (self._head + offset) % self.capacity
            value = self._slots[index]
            assert value is not _EMPTY
            yield cast(T, value)

    def check_invariants(self) -> None:
        c = self.capacity
        assert 0 < c
        assert 0 <= self._head < c
        assert 0 <= self._tail < c
        assert 0 <= self._size <= c
        assert self._tail == (self._head + self._size) % c


q = RingQueue[str | None](4)
assert q.is_empty()
q.enqueue("A")
q.enqueue("B")
q.enqueue("C")
q.enqueue("D")

assert q.is_full()
assert len(q) == 4
assert list(q) == ["A", "B", "C", "D"]
q.check_invariants()

try:
    q.enqueue("E")
except OverflowError:
    pass
else:
    raise AssertionError("must reject enqueue when full")

assert q.dequeue() == "A"
assert q.dequeue() == "B"
q.enqueue("E")
q.enqueue("F")

assert q.is_full()
assert list(q) == ["C", "D", "E", "F"]
q.check_invariants()

assert [q.dequeue() for _ in range(4)] == [
    "C", "D", "E", "F"
]
assert q.is_empty()
q.check_invariants()

# Capacity = 1 still works.
single = RingQueue[str | None](1)
single.enqueue(None)
assert single.is_full()
assert single.peek() is None
assert single.dequeue() is None
assert single.is_empty()
```

A few deliberate details:

1. **Check before writing/reading:** never overwrite a live element when full, and never read when empty.
2. **Removed slots are reset to `_EMPTY`:** if a slot held a large object, clearing the reference prevents holding onto it unnecessarily. This is resource hygiene and does not alter the logical FIFO sequence.
3. **Never use `None` to detect emptiness:** `None` is a valid user element in this example.
4. **Iterate using `size` and modulo:** observed order stays FIFO-correct even when elements wrap past the array end.
5. **`_tail` is always the next write position**, even when full; when full, writing is rejected and `_tail` must not be treated as an empty slot.
6. **No concurrency guarantees:** this class uses no locks or synchronization primitives; do not treat it as safe for concurrent `enqueue/dequeue` across multiple threads.

`check_invariants` verifies relationships among indices and the counter. It does not inspect slot liveness slot-by-slot; a more thorough test suite can verify that every active logical position is not `_EMPTY` and every inactive slot has had its reference cleared per convention.

## 9. Deque: Same Full/Empty Problem, Plus Both Directions

A **deque** (*double-ended queue*) allows adding and removing at **both front and rear**. It can use the exact same circular buffer and full/empty strategies.

Keeping the same conventions:

- `head` is the front element's index.
- `tail` is the index **immediately after the last element**.
- `size` is the logical element count.
- `0 ≤ size ≤ C` and `tail = (head + size) mod C`.

Four operations in the `size`-based representation:

### 9.1. Add at Rear — `push_back(x)`

```text
If size == C: signal full

buffer[tail] = x
tail = (tail + 1) mod C
size += 1
```

### 9.2. Remove at Front — `pop_front()`

```text
If size == 0: signal empty

x = buffer[head]
clear buffer[head] if needed
head = (head + 1) mod C
size -= 1
return x
```

These two are standard FIFO queue operations.

### 9.3. Add at Front — `push_front(x)`

```text
If size == C: signal full

head = (head - 1 + C) mod C
buffer[head] = x
size += 1
```

Notice we must **decrement `head` before writing** to create the new front element. If `head=0`, the new front index is `C-1`.

### 9.4. Remove at Rear — `pop_back()`

```text
If size == 0: signal empty

tail = (tail - 1 + C) mod C
x = buffer[tail]
clear buffer[tail] if needed
size -= 1
return x
```

We must **decrement `tail` before reading** because `tail` initially points to the slot **after** the last element.

### 9.5. Verification with a Small Example

With `C=4`:

```text
Start:         []          head=0, tail=0, size=0
push_front(A): [A]         head=3, tail=0, size=1
push_back(B):  [A,B]       head=3, tail=1, size=2
push_front(C): [C,A,B]     head=2, tail=1, size=3
push_back(D):  [C,A,B,D]   head=2, tail=2, size=4 (full)
pop_back():    [C,A,B]     head=2, tail=1, size=3
pop_front():   [A,B]       head=3, tail=1, size=2
```

When full, `head=tail=2`. After `pop_back()`, `tail` moves back to 1; after `pop_front()`, `head` advances from 2 to 3. The invariant `tail=(head+size) mod C` holds at every line.

In a fixed-capacity deque with constant-cost data, all four end operations take `O(1)` time under the RAM model. Inserting or deleting at an **arbitrary middle position** still shifts multiple elements and does not automatically become `O(1)` just because it is a deque.

## 10. Typical Mistakes and How to Fix Them

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| `empty ⇔ head == tail` and `full ⇔ head == tail` using all `C` slots | Both states produce identical indices; insufficient info | Add `size` or a `full` flag, use monotonic counters, or reserve one slot |
| Checking `head == tail` for empty when tracking `size` | When full, `head == tail` can also hold | Check `size == 0` |
| Using `next(tail) == head` for a `size`-based buffer using all `C` slots | Mixes up reserve-one-slot's full check with counting | With a counter, check `size == C` |
| Allocating `C` slots while expecting to store `C` elements under reserve-one-slot | That strategy holds only `C-1` elements | Allocate `C+1` slots or switch strategy |
| Advancing index with `(i+1) % size` | `size` can be 0 or vary; the physical ring wraps by `C` | Use `% capacity` |
| Reading `buffer[0]` through `buffer[size-1]` to dump the queue | After wrap-around, logical order starts at `head` | Read `buffer[(head+i) % C]` |
| Reading `buffer[tail]` for the last element | `tail` is the **next write slot**, which may hold no element | Read `buffer[(tail-1+C) % C]` after checking non-empty |
| Not clearing old references after dequeue | Can retain objects no longer belonging to the queue | Write sentinel or internal empty value into the popped slot |
| Treating a `None` data value as an empty queue marker | `None` can be valid user data | Track state independently of stored values |
| Modifying `head/tail` before checking full/empty | Can corrupt state or overwrite elements | Check preconditions first, then update |
| Subtracting `write_count-read_count` on signed integers across overflow | May yield wrong results or undefined behavior depending on language | Specify counter types, bounds, and overflow handling |
| Multiple producers/consumers mutating indices without synchronization | Race conditions, reading unpublished data, lost elements | Use locks, thread-safe queues, or proven lock-free algorithms |

### 10.1. Off-by-One Errors and Negative Modulo

Some languages handle modulo with negative operands differently from Python. The mathematical formula `(head-1+C) mod C` guarantees a result in `0` to `C-1` whenever `0 ≤ head < C` and `C>0`.

For instance:

```text
head = 0, C = 5
head - 1 = -1                  (not a valid index)
(head - 1 + C) mod C = 4       (last index, valid)
```

Do not index arrays with negative numbers relying on language-specific behavior (like Python) expecting it to match general circular modulo logic across languages.

### 10.2. Mixing Up Used Size and Capacity

Under the `size`-based approach:

```text
size = 0, capacity = 8  → empty
size = 8, capacity = 8  → full
```

Under the reserve-one-slot approach:

```text
physical_capacity = 8
usable_capacity   = 7

Maximum logical elements = 7
```

When using a **dynamic** queue or deque, also distinguish active element count from current slot count; upon resizing, all modulo formulas must switch to the **new** capacity after reordering elements properly.

## 11. When a Circular Buffer Needs to Grow

A circular buffer does not have to stay fixed. Some **dynamic deques** or **dynamic queues** resize when full instead of raising an error. This must preserve logical order while changing the physical index mapping.

Suppose:

```text
Old: C=4, head=2, tail=2, size=4
buffer = [E, F, C, D]
Logical order = [C, D, E, F]
```

To grow to `new_capacity=8`, you must not simply copy `buffer[0..3]` and set `head=0`: that turns the order into `[E,F,C,D]`, violating FIFO.

The right algorithm copies in **logical order**:

```text
for i from 0 to size-1:
    new_buffer[i] = old_buffer[(head + i) mod old_capacity]

old_buffer = new_buffer
head = 0
tail = size
capacity = new_capacity
```

Result:

```text
new_buffer = [C, D, E, F, ·, ·, ·, ·]
head = 0
tail = 4
size = 4
capacity = 8
```

Subsequent `enqueue/dequeue` operations continue preserving FIFO.

### 11.1. Cost of Resizing

- Adding/removing when space remains: `O(1)` time.
- Growing when full by copying `n` elements: `O(n)` time and possibly `O(n)` temporary auxiliary space.
- With exponential growth and a sound resizing policy, `enqueue` has **amortized `O(1)`** cost.
- Reallocating by **adding just one slot each time** can make total copy cost `Θ(n²)` over `n` additions from empty.

When shrinking a buffer, ensure `new_capacity ≥ size` for full-slot strategies or `new_capacity ≥ size+1` for reserve-one-slot strategies. Shrinking too aggressively near thresholds can cause costly oscillation.

## 12. Time and Space Complexity

Assume a circular buffer of `C` slots with constant-time per-slot operations. If `size` is stored:

| Operation | Fixed circular buffer | Explanation |
|---|---|---|
| Check `is_empty` / `is_full` | `O(1)` | Compare counter, flag, or indices |
| `enqueue` when not full | `O(1)` | Write one slot, advance index |
| `dequeue` when non-empty | `O(1)` | Read one slot, advance index |
| `peek` front/rear | `O(1)` | Read at `head` or slot immediately before `tail` |
| Deque `push_front` / `push_back` | `O(1)` | Write at either end |
| Deque `pop_front` / `pop_back` | `O(1)` | Remove from either end |
| Read `i`-th logical element | `O(1)` if exposed by API | Map `(head+i) mod C` |
| Traverse all active elements | `O(size)` | Must visit each element |
| Copy for resizing | `O(size)` | Reorder in logical sequence |
| Slot storage space | `O(C)` | Preallocated capacity, even when empty |
| Extra metadata | `O(1)` | A few index, count, or flag variables |

For a queue backed by a **linked list** with `head` and `tail`, rear insertion and front removal also typically achieve `O(1)` when structured properly. However, circular buffers avoid per-node allocations and offer better memory locality. Trade-off: a fixed circular queue requires a clear full policy or a resizing mechanism.

**Queue vs. stack:** a queue removes the oldest item (FIFO), whereas a stack removes the newest item (LIFO). A **deque** supports both ends and can serve as either depending on usage. A **heap** retrieves by priority order rather than arrival order. These differences govern choosing the right structure for each problem.

## 13. Concurrent Access: Distinguishing State Alone Does Not Prevent Races

In a producer–consumer system, one thread may add data while another removes it. Even when full/empty conditions are completely correct **in a single-threaded run**, multiple threads can observe inconsistent state or access a slot before its data is properly published.

For example, a producer might write data into `buffer[tail]` and then update `tail`. The consumer must not observe the new `tail` before seeing the new data; this involves **memory ordering** and atomic variables in lock-free designs.

Furthermore:

- With **multiple producers**, two threads may pick the same `tail` and overwrite each other without slot-claiming coordination.
- With **multiple consumers**, two threads may read/remove the same element.
- Using a non-atomic `size` variable, an ordinary `full` flag, or plain index comparisons **does not** make a queue thread-safe.
- Lock-free algorithms can also suffer from the *ABA* problem or slot-generation sequencing issues, requiring sequence numbers or specialized protocols.

When concurrency is needed, pick a queue designed for the specific model—**SPSC** (single producer–single consumer), **MPSC**, **SPMC**, or **MPMC**—or use locks and condition variables with clear contracts. Never claim a single-threaded implementation is lock-free simply because it wraps around with two indices.

A buffer may also adopt an **overwrite-oldest-when-full** policy (common for event histories). In that case, `enqueue` when full does not error out, instead inserting the new item while dropping the oldest. That is a **different contract**: clearly document data loss, `head` updates, and full-state semantics after overwriting.

## 14. Testing Edge Cases

Circular buffer bugs rarely show up when adding just three items to a large array. They surface at full capacity, complete drainage, or when wrapping across `C-1 → 0`.

| Scenario | Expectation for fixed queue with `size` |
|---|---|
| Newly initialized `C>0` | `size=0`, `head=tail`, `is_empty=True` |
| Add exactly `C` elements | `size=C`, `is_full=True`, `head=tail` |
| Add `(C+1)`-th element | Signal full; no overwrite and no state change |
| Remove exactly `C` elements | Return in FIFO order; `size=0` |
| Remove when empty | Signal empty; no state change |
| Interleave adds/removals past array end | Logical order preserved and modulo stays valid |
| `C=1` | Distinguishes full/empty using `size` or flag |
| Add valid `None` value | Never confused with empty state |
| Deque `push_front` when `head=0` | Index wraps to `C-1` |
| Deque `pop_back` when `tail=0` | Reads element at `C-1` |
| Resize while wrapped around | Copies in logical order, not physical slot order |

A practical verification technique is building a **reference model** from a simple sequence and comparing after every small step:

```text
For each operation in the test sequence:
    - execute on the ring buffer
    - execute on the reference sequence
    - compare return value and remaining element order
    - verify 0 <= size <= capacity
    - verify tail == (head + size) mod capacity
```

For dequeue, the returned value must match the **front element** of the reference model. For enqueue when full, it must obey the published policy—either signal an error or overwrite—never switching behavior unpredictably.

## 15. Practice Exercises and Hints

**Exercise 1 — Coincident Indices.** A circular queue has `C=6` and uses all slots. Given `head=tail=3`, can you conclude from these two indices alone whether the queue is full or empty? What else is needed?

*Hint:* No; either `size=0` or `size=6` could hold. You need `size`, a status flag, logical counters, or a reserve-one-slot convention.

**Exercise 2 — Tracing Wrap-Around.** Given `C=4`, `head=tail=0`, `size=0`, add `A,B,C,D`, remove two front elements, then add `E,F`. Find the final `head`, `tail`, `size`, FIFO sequence, and physical array.

*Hint:* `head=2`, `tail=2`, `size=4`; FIFO `[C,D,E,F]`; physical slots `[E,F,C,D]`.

**Exercise 3 — Reserve One Slot.** A circular buffer has `C=8` physical slots under the reserve-one-slot strategy. What is the maximum number of elements? When `head=3`, what value of `tail` indicates full?

*Hint:* At most 7 elements; full when `(tail+1) mod 8=3`, so `tail=2`.

**Exercise 4 — Full Flag.** A queue has `head=tail=2` and `full=False`. After inserting `C` elements, the indices coincide again. What value must the flag have? After removing one element, how does the flag change?

*Hint:* `full=True` when occupying the last slot; after a successful `dequeue`, set `full=False`.

**Exercise 5 — Monotonic Counters.** Given `C=5`, `write_count=13`, `read_count=9`, how many elements are in the queue, and what are `head` and `tail`? Is the queue full?

*Hint:* `size=4`; `head=9 mod 5=4`, `tail=13 mod 5=3`. Not full since `size<5`.

**Exercise 6 — Deque.** An empty buffer `C=5` has `head=tail=0`. Execute `push_front(A)`, `push_back(B)`, `push_front(C)`. Write the logical sequence and `head/tail/size`.

*Hint:* Sequence `[C,A,B]`; `head=3`, `tail=1`, `size=3`. Check `(3+3) mod 5=1`.

**Exercise 7 — Fixing Modulo Bug.** An implementation computes `head = (head+1) % size` in `dequeue`. Why can this fail even when `size>0` at the start?

*Hint:* `size` changes over the queue's lifetime; modulo must use physical slot count `capacity`. With `size=1`, the expression always yields 0 regardless of the previous position.

**Exercise 8 — Growing When Wrapped Around.** A buffer `C=4` has `head=3`, `size=3`, logical sequence `[X,Y,Z]`. Describe how to copy into a new buffer with `C'=8`, and find `head'` and `tail'`.

*Hint:* Copy from old slots `3,0,1` into new slots `0,1,2`; set `head'=0`, `tail'=3`, `size'=3`.

**Exercise 9 — Concurrent Access.** One thread adds and one thread removes on a circular queue sharing plain `head/tail/size` variables. Why is checking `size<C` before writing insufficient for safety?

*Hint:* Checks and updates can interleave, allowing data or indices to be observed in an inconsistent state; proper synchronization or a proven concurrent algorithm is required.

**Exercise 10 — Full Policy.** A logger with capacity 100 wants to always retain the **100 newest events**. How does this differ from a FIFO queue that rejects `enqueue` when full? What must the contract disclose?

*Hint:* Adding a new event to a full buffer must evict the oldest event; intentional data loss occurs, so `head` must advance and `size=100` must hold afterward.

**Exercise 11 — Choosing a Structure.** A BFS graph traversal uses a queue where the maximum vertex count is known to be `V`, and each vertex is enqueued at most once. What capacity fixed ring buffer avoids unexpected overflow?

*Hint:* Reserve `V` **usable** slots if each vertex is enqueued at most once and vertices are finite. Under reserve-one-slot, allocate at least `V+1` physical slots. BFS also needs a `visited` set to avoid duplicate insertions.

---

**Key Point:** In a circular buffer capable of using all `C` slots, `head==tail` is **insufficient** to distinguish full from empty. You can store `size`, use a `full` flag, or use read/write counters; if you want to rely purely on `head/tail`, **reserve one empty slot**, trading capacity down to `C-1` elements. Always define `head` as the next read slot and `tail` as the next write slot, check full/empty **before** mutating, and compute modulo by **physical capacity**. For deques, the formulas extend to both ends while preserving `tail=(head+size) mod C` in the counter-based strategy.
