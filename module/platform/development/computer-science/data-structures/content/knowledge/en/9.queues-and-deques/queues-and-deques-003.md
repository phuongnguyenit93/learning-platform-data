# Why Removing from the Front of an Array by Shifting Incurs Linear Cost

A **queue** operates on the **FIFO — First In, First Out** principle: the element inserted earliest is retrieved first. If we use an array where the front element must always sit at index `0`, reading the front element looks very simple. However, after removing it, we usually have to **shift all remaining elements left by one position** to preserve that layout. It is this shifting that makes front removal from an array scale with the number of elements.

This lesson belongs to the **Queues and Deques** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity to choose the right structure. This lesson clarifies **why removing from the front of an array is typically `Θ(n)`**, why repeated removals can lead to `Θ(n²)`, and which queue representations avoid that cost.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a FIFO queue, a LIFO stack, and a deque allowing operations at both ends.
2. Explain precisely what happens when **removing the front of a contiguous array that must keep remaining elements starting at index `0`**.
3. Count how many elements must shift in a single removal and the total shifts across consecutive removals.
4. Distinguish `O(1)` for **reading the front element** from `Θ(n)` for **removing the front by shifting**.
5. Use a **logical front index (`head`)** and a **circular buffer** to avoid shifting.
6. Implement a fixed-capacity deque supporting `append`, `appendleft`, `pop`, and `popleft` in `O(1)`.
7. Choose among dynamic arrays, deques, circular buffers, and linked lists based on operation patterns, memory, and performance requirements.

## 2. Why Does a Queue Need Front Removal?

A FIFO queue has these core operations:

| Operation | Meaning | Example state from front to rear |
|---|---|---|
| `enqueue(x)` | Add `x` to the rear | `[A, B] → [A, B, X]` |
| `dequeue()` | Retrieve and remove the front element | `[A, B, X] → [B, X]`; returns `A` |
| `front()` / `peek()` | Inspect the front element without removing | `[A, B]` returns `A` |
| `is_empty()` | Check if empty | `[]` is empty |

A queue differs from a **stack**: a stack pushes and pops at **the same end** (LIFO); a queue adds at the rear and removes from the front (FIFO). A **deque** (*double-ended queue*) is more general: it allows adding/removing at both the front and the back.

For example, an order-processing system receives orders in order: `enqueue(A)`, `enqueue(B)`, `enqueue(C)` yields `[A, B, C]`. The first `dequeue` must return `A`, then `B`, then `C`, regardless of each order's value or priority.

When using an array to represent a queue, the performance-defining question is: **after removing `A`, must `B` and `C` be moved toward index `0`?**

## 3. Visual Illustration: Removing the Element at Index 0

Suppose an array stores five contiguous elements and `size = 5`:

```text
Before front removal:
index:      0     1     2     3     4
          ┌─────┬─────┬─────┬─────┬─────┐
array:    │  A  │  B  │  C  │  D  │  E  │
          └─────┴─────┴─────┴─────┴─────┘
           ↑ front

Remove A. If the new front element is required to sit at index 0:

          B ← 1; C ← 2; D ← 3; E ← 4

After shifting left:
index:      0     1     2     3     4
          ┌─────┬─────┬─────┬─────┬─────┐
array:    │  B  │  C  │  D  │  E  │     │
          └─────┴─────┴─────┴─────┴─────┘
           ↑ front                slot no longer holds valid data

size = 4
```

Only **one element `A` is removed**, yet **four elements `B`, `C`, `D`, `E` must change positions**. With `n` elements, in general exactly `n - 1` remaining slots must move if we require:

- Data continues to occupy a contiguous region starting at index `0`.
- Relative order of remaining elements is unchanged.
- No "gap" is allowed at the front, and no separate `head` index is maintained.

**Reading `array[0]` takes only `O(1)`.** But "removing `array[0]` and making the remaining elements fill the gap" is a different contract: it alters the placement of `n-1` elements.

## 4. Proof of Linear Cost for a Single Removal

Let `T(n)` be the number of basic steps for **removing the front and shifting left**, where `n ≥ 1` is the element count before removal. We need:

1. Read/save `array[0]` to return: a constant number of steps.
2. For each `i = 1, 2, …, n-1`, assign `array[i-1] = array[i]`: **`n-1` slot moves**.
3. Decrement `size` and handle the now-unused trailing slot: an additional constant number of steps.

Thus, under the model where each slot move costs constant time:

\[
T(n)=a(n-1)+b \quad\text{with }a,b>0,
\]

which yields:

\[
\boxed{T(n)=\Theta(n)}.
\]

This is a **tight bound** under the stated model, not merely a loose upper bound. Under the requirement to keep the array packed from index `0`, all `n-1` remaining elements must be placed into the preceding slot addresses, so it cannot finish in a fixed number of moves as `n` grows.

### Why Is It Still Linear Even with Optimized Memory Functions?

A library or runtime may use optimized machine instructions such as block memory copy instead of an element-by-element assignment loop. That can **reduce the constant factor in practice**, yet it still shifts an amount of data proportional to `n`. If each slot holds a fixed-size pointer, the number of bytes moved still scales with `n-1`. If elements are objects whose move/copy operations are expensive, the cost can even exceed the `O(1)`-per-slot model.

**Case `n=1`:** no element needs to shift; removing the sole element takes `Θ(1)`. This does not contradict `T(n)=Θ(n)` when `n` grows asymptotically. For `n=0`, `dequeue` must signal **underflow** or return failure without reading `array[0]`.

## 5. A Simple Python Simulation

For a Python `list`, `pop(0)` returns and removes the first element while keeping subsequent elements accessible at contiguous indices starting from `0`. Hence, the cost of `pop(0)` is `O(n)` in list length, even though the shifting executes in runtime-level code.

```python
data = ["A", "B", "C", "D", "E"]

first = data.pop(0)
print(first)   # A
print(data)    # ['B', 'C', 'D', 'E']
```

To observe the shifts explicitly, we can simulate a **fixed-capacity buffer**. The following function tracks `size` as the count of valid elements:

```python
def remove_front_by_shifting(buffer, size):
    if not (0 <= size <= len(buffer)):
        raise ValueError("invalid size")
    if size == 0:
        raise IndexError("dequeue from empty buffer")

    removed = buffer[0]
    for i in range(1, size):
        buffer[i - 1] = buffer[i]   # Shift left by one slot.

    buffer[size - 1] = None        # Drop unused reference.
    return removed, size - 1


storage = ["A", "B", "C", "D", "E"]
size = 5
first, size = remove_front_by_shifting(storage, size)

print(first)             # A
print(storage)           # ['B', 'C', 'D', 'E', None]
print(storage[:size])    # ['B', 'C', 'D', 'E']
```

The `for` loop executes `size - 1` times. If `size = 5`, there are 4 left-shift assignments; if `size = 1000`, there are 999 assignments. Assigning `None` to the last slot avoids retaining a reference to an object no longer in the valid data region; it does not shrink the allocated slot count of the buffer.

In Python, a `list` typically stores **object references**; when shifting left, the runtime mainly moves reference slots rather than deep-copying every object. Even so, the number of slots processed scales with the element count.

## 6. Repeated Front Removals: Why Can It Become Θ(n²)?

Suppose a queue initially contains `n` elements with no new additions, and we remove from the front until empty. The number of elements shifted after each removal is successively:

\[
(n-1),\;(n-2),\;\ldots,\;2,\;1,\;0.
\]

Total slot moves:

\[
\begin{aligned}
M(n)
&=(n-1)+(n-2)+\cdots+1+0\\
&=\frac{n(n-1)}2\\
&=\Theta(n^2).
\end{aligned}
\]

For instance, a queue of 5 elements requires `4+3+2+1+0=10` slot moves to drain. For `n=1000`, the number of moves is:

\[
\frac{1000\times999}{2}=499\,500.
\]

Reading and returning `n` values takes `Θ(n)` total; **the `Θ(n²)` shifting dominates execution time** when `n` is large.

```python
queue = list(range(1_000))

while queue:
    queue.pop(0)  # Each call may shift nearly the entire remaining list.
```

For this specific sequence of `n` initial elements followed by `n` removals, total work is `Θ(n²)` in the packed-array model. **Not every sequence with `n` dequeues costs `Θ(n²)`**: if the queue usually holds very few elements, each shift is small. The complexity depends on **queue length at each removal**.

If `q_t` denotes the number of elements immediately before the `t`-th dequeue, total shifts across `m` removals equal:

\[
\boxed{\sum_{t=1}^{m}(q_t-1)}
\]

(counting only valid removals, `q_t \ge 1`). This formula expresses exact cost according to **actual load**.

## 7. Two Different Invariants Lead to Two Different Complexities

The issue does not lie in the word "array" but in the **representation invariant** we impose:

**Representation A — Packed array starting at index 0.**

- The front element always sits at `data[0]`.
- The `i`-th element sits at `data[i]`.
- After `dequeue`, all remaining elements must shift to preserve the invariant.

**Representation B — Container with a logical front index.**

- The front element sits at `data[head]`.
- The `i`-th element sits at a position computed relative to `head`.
- After `dequeue`, only `head` changes; **elements do not have to shift**.

Simply changing **how the data is interpreted** reduces front removal from `Θ(n)` to `O(1)` metadata updates. This illustrates the direct link between **data-structure invariants** and **algorithmic cost**.

## 8. Solution 1: Increment the Head Index Instead of Shifting Immediately

Instead of forcing the front element to stay at index `0`, we store an index `head` marking the first active position. For example:

```text
Initially:
index:      0     1     2     3     4
          ┌─────┬─────┬─────┬─────┬─────┐
data:     │  A  │  B  │  C  │  D  │  E  │
          └─────┴─────┴─────┴─────┴─────┘
head = 0

After dequeue() → A:
index:      0     1     2     3     4
          ┌─────┬─────┬─────┬─────┬─────┐
data:     │     │  B  │  C  │  D  │  E  │
          └─────┴─────┴─────┴─────┴─────┘
                  ↑
                head = 1
```

To read the front element, access `data[head]` and increment `head` by 1. This is **`O(1)`**. However, if we only increment `head` and keep appending to the end of an ordinary array, the leading slots become **permanently unused**, and the physical array may grow even when very few live elements remain.

Therefore, this approach requires either a **policy to compact the discarded prefix** or a **wrap-around mechanism reusing front slots**.

### Batch Compaction Instead of Shifting on Every Removal

A straightforward strategy is:

1. After `dequeue`, clear the reference in the read slot and increment `head`.
2. When `head` reaches at least **half** the physical buffer length, copy the live slice into a new array and reset `head = 0`.

```python
class OffsetQueue:
    def __init__(self):
        self._data = []
        self._head = 0

    def enqueue(self, value):
        self._data.append(value)

    def dequeue(self):
        if self._head == len(self._data):
            raise IndexError("dequeue from empty queue")

        value = self._data[self._head]
        self._data[self._head] = None  # Avoid retaining unnecessary reference.
        self._head += 1

        if self._head * 2 >= len(self._data):
            self._data = self._data[self._head:]  # Batch compaction.
            self._head = 0
        return value

    def __len__(self):
        return len(self._data) - self._head


q = OffsetQueue()
for value in ("A", "B", "C"):
    q.enqueue(value)
print(q.dequeue())  # A
print(q.dequeue())  # B
print(len(q))       # 1
```

In this example, a compaction step can take `O(k)` for `k` live elements. Because compaction only happens once the discarded prefix is **at least as large as** the live portion, compaction cost can be amortized across the preceding dequeues. Under this policy, dynamic-array rear appending and threshold-based compaction yield **amortized `O(1)`** over a sequence of operations in standard models; individual calls can still take `O(n)`.

**Note:** the amortized result assumes a consistent threshold policy, constant-time slot copying, and efficient dynamic array growth. Creating a new list during compaction can also temporarily increase **peak memory**.

## 9. Solution 2: Circular Buffer

A **circular buffer** uses an array of capacity `C`, treating indices circularly: after index `C-1`, it wraps back to `0`. We store:

- `data`: array of capacity `C > 0`.
- `head`: physical index of the front element.
- `size`: count of active elements.

**Basic invariants**:

\[
0\le \mathrm{size}\le C,\qquad 0\le\mathrm{head}<C.
\]

For a logical index `i` satisfying `0 \le i < size`, the `i`-th element from the front is located at:

\[
\boxed{\mathrm{physical}(i)=(\mathrm{head}+i)\bmod C}.
\]

The next rear write position when not full is:

\[
\boxed{\mathrm{tail}=(\mathrm{head}+\mathrm{size})\bmod C}.
\]

### How Operations Work

- **Enqueue at rear:** write `data[tail] = x` then increment `size`.
- **Dequeue at front:** read `data[head]`, clear the slot reference, update `head=(head+1)\bmod C`, then decrement `size`.
- **Add at front (deque):** update `head=(head-1)\bmod C`, write at `head`, increment `size`.
- **Remove at rear (deque):** read and clear `(head+size-1)\bmod C`, decrement `size`.

In each operation, the number of arithmetic steps and modified slots is **constant**, without bulk shifting. With a **fixed-capacity** circular buffer, operations at both ends are **`O(1)` worst-case** under the `O(1)` array-access and index-arithmetic model.

### Wrap-Around Example

```text
capacity = 4

enqueue A, B, C:
index:       0     1     2     3
           ┌─────┬─────┬─────┬─────┐
buffer:    │  A  │  B  │  C  │     │
           └─────┴─────┴─────┴─────┘
head = 0; size = 3; logical = [A, B, C]

dequeue() returns A:
index:       0     1     2     3
           ┌─────┬─────┬─────┬─────┐
buffer:    │     │  B  │  C  │     │
           └─────┴─────┴─────┴─────┘
head = 1; size = 2; logical = [B, C]

enqueue D then E:
index:       0     1     2     3
           ┌─────┬─────┬─────┬─────┐
buffer:    │  E  │  B  │  C  │  D  │
           └─────┴─────┴─────┴─────┘
head = 1; size = 4; logical = [B, C, D, E]
```

When adding `E`, the tail index is `(1+3) % 4 = 0`; we **reuse freed slot 0**. Neither do we shift `B`, `C`, `D` left, nor do we allocate a new array. This is the crucial difference from a packed array always anchored at index `0`.

## 10. Implementing a Fixed-Capacity Circular Deque in Python

The following example implements all four double-ended operations. It uses `size` to distinguish **empty** from **full**, avoiding the need for a special data sentinel value.

```python
class CircularDeque:
    def __init__(self, capacity):
        if capacity <= 0:
            raise ValueError("capacity must be > 0")
        self._data = [None] * capacity
        self._head = 0
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    def is_full(self):
        return self._size == len(self._data)

    def append(self, value):
        """Add to the rear."""
        if self.is_full():
            raise OverflowError("deque is full")
        capacity = len(self._data)
        tail = (self._head + self._size) % capacity
        self._data[tail] = value
        self._size += 1

    def appendleft(self, value):
        """Add to the front."""
        if self.is_full():
            raise OverflowError("deque is full")
        capacity = len(self._data)
        self._head = (self._head - 1) % capacity
        self._data[self._head] = value
        self._size += 1

    def popleft(self):
        """Remove and return the front element."""
        if self.is_empty():
            raise IndexError("pop from empty deque")
        value = self._data[self._head]
        self._data[self._head] = None
        self._head = (self._head + 1) % len(self._data)
        self._size -= 1
        return value

    def pop(self):
        """Remove and return the rear element."""
        if self.is_empty():
            raise IndexError("pop from empty deque")
        capacity = len(self._data)
        last = (self._head + self._size - 1) % capacity
        value = self._data[last]
        self._data[last] = None
        self._size -= 1
        return value

    def to_list(self):
        """Convert to list from front to rear: O(size)."""
        capacity = len(self._data)
        return [
            self._data[(self._head + i) % capacity]
            for i in range(self._size)
        ]


dq = CircularDeque(4)
dq.append("A")
dq.append("B")
dq.append("C")
print(dq.popleft())      # A
dq.append("D")
dq.append("E")          # Wraps around to index 0.
print(dq.to_list())      # ['B', 'C', 'D', 'E']

print(dq.popleft())      # B
dq.appendleft("X")
print(dq.to_list())      # ['X', 'C', 'D', 'E']
print(dq.pop())          # E
print(dq.to_list())      # ['X', 'C', 'D']
```

**Important notes:**

1. `capacity` must be positive so `% capacity` is valid.
2. `size` is the source of truth for empty/full. If only `head` and `tail` were kept, `head == tail` could occur when both empty and full, unless a slot is reserved or an extra state flag is used.
3. After `popleft`/`pop`, the vacated slot is set to `None` so it does not hold a reference to an object no longer in the deque. `None` remains **valid as user data** because emptiness is never inferred from slot contents.
4. `to_list()` traverses `size` elements, costing `Θ(size)` time and space for the output list. Only front/rear operations are implemented in `O(1)`; no claim is made that every transformation is `O(1)`.
5. This is a **single-threaded, fixed-capacity** model. When full, `append`/`appendleft` raise an error rather than automatically resizing the buffer.

## 11. What If the Circular Buffer Needs to Grow?

A practical queue/deque may need flexible capacity. When a circular buffer is full, we can allocate a larger buffer and **copy elements in logical order**, not physical index order.

Suppose old capacity is `C`, `head = h`, and `size = C`. The new array has capacity `C' > C`. The order-preserving grow operation is:

```text
grow():
    new_data = array(new_capacity)
    for i = 0 .. size-1:
        new_data[i] = old_data[(head + i) % old_capacity]
    data = new_data
    head = 0
```

In our earlier example before resizing, the physical array was `[E, B, C, D]` with `head = 1`; the logical order must be copied into `[B, C, D, E]` in the new buffer, not `[E, B, C, D]`.

A single resize copies `Θ(n)` elements and therefore costs `Θ(n)`. However, if capacity grows by a constant factor greater than `1` (e.g., doubling), the total copy cost across many insertions analyzes to **amortized `O(1)` per insertion**. Similar to dynamic arrays:

- **Fixed-capacity circular deque:** both-end operations are `O(1)` worst-case while space remains.
- **Exponentially growing circular deque:** insertions at either end are typically **amortized `O(1)`**, though individual resizes can be `Θ(n)`.
- **Front/rear removals:** require no shifting, `O(1)` if the buffer is not shrunk on each call; shrinking policies must be analyzed separately.

Do not generalize the conclusion "dynamic array `pop(0)` is `O(n)`" to **all** array-backed structures: **memory layout and update rules** determine the actual cost.

## 12. Use a Built-In Deque Instead of list.pop(0)

In Python, `collections.deque` is the direct choice whenever adding/removing frequently at both ends:

```python
from collections import deque

tasks = deque()
tasks.append("task-A")
tasks.append("task-B")
tasks.append("task-C")

print(tasks.popleft())  # task-A
tasks.append("task-D")
print(list(tasks))      # ['task-B', 'task-C', 'task-D']

tasks.appendleft("urgent")
print(tasks.pop())      # task-D
print(list(tasks))      # ['urgent', 'task-B', 'task-C']
```

`collections.deque`'s `append`, `appendleft`, `pop`, and `popleft` are designed for `O(1)` cost at both ends, unlike `list.pop(0)` which costs `O(n)`. Standard library `deque` may internally use **memory blocks or another internal layout**, not necessarily a single circular buffer like our illustrative class; what you rely on is the **API complexity contract**.

In JavaScript, `Array.prototype.shift()` generally requires re-indexing remaining elements; do not assume it is `O(1)`. In C++, `std::vector::erase(begin())` must shift trailing elements forward, so it is linear in the number of following elements; `std::deque::pop_front()` or a `std::queue` adapter over a suitable container is far more appropriate for queue operations.

### Do Not Confuse a Deque with a Singly Linked List

A **singly linked list** with `head` and `tail` also implements a FIFO queue efficiently:

- `enqueue`: link a new node after `tail`, update `tail` — `O(1)`.
- `dequeue`: detach `head`, update `head`; if removing the last node, set `tail = null` — `O(1)`.

This avoids array shifting but typically **allocates nodes individually** and adds pointer overhead, often with worse cache locality than a circular buffer. Choosing between a linked queue and a deque/circular buffer depends on data volume, allocation cost, memory budget, and address stability requirements.

## 13. Complexity Comparison Table

Assume `n` is the current element count and reading/writing a slot or handling a node takes constant time.

| Representation | Add at rear | Remove at front | Add at front | Remove at rear | Memory / notes |
|---|---|---|---|---|---|
| Packed array, always starting at `0` | Amortized `O(1)` if dynamic array | **`Θ(n)`** from shifting `n-1` slots | **`Θ(n)`** from shifting slots | Typically `O(1)` | Contiguous, fast indexed access |
| Array with `head` and threshold compaction | Amortized `O(1)` | **Amortized `O(1)`** | Not directly convenient | API-dependent | Occasional `O(n)` compaction; must manage discarded prefix |
| Fixed circular buffer | `O(1)` when not full | **`O(1)`** | `O(1)` when not full | `O(1)` | `O(C)` memory; must handle full state |
| Proportionally growing circular buffer | Amortized `O(1)` | **`O(1)`** without compaction/shrinking | Amortized `O(1)` | `O(1)` | Individual resize can be `O(n)` |
| Suitable library deque | `O(1)` per end-operation contract | **`O(1)`** | `O(1)` | `O(1)` | Do not assume middle indexing is always `O(1)` |
| Queue on singly linked list with `head` and `tail` | `O(1)` | **`O(1)`** | Can be `O(1)` at front | Rear removal typically `O(n)` | `O(n)` node and link storage |

Table entries exclude deep-copy costs or complex per-element destructors. For dynamic arrays, capacity growth/shrink policies also affect **amortized** and worst-case per-operation time.

A common mistake is taking "dynamic array rear `append` is **amortized `O(1)`**" and inferring that every insertion/deletion anywhere in the array is `O(1)`. **Exponential resizing only amortizes reallocation cost**; it does not eliminate shifting `n-1` elements when removing from the front of a packed array.

## 14. Memory and Correctness Implications

Front removal via shifting carries consequences beyond time complexity:

**References, indices, and iterators.** If an element stood at index `i` before front removal, it typically moves to `i-1` afterward. Any saved index may no longer point to the intended logical element. In libraries like C++ `std::vector`, `erase` also imposes **iterator/reference invalidation** rules at and after the erased position; follow the API contract and never reuse invalidated references.

**Object lifetime.** Shifting may invoke per-element assignment or move operations; removed elements must be destroyed or released according to language rules. In reference-holding arrays, leaving a stale reference in a slot outside `size` can prevent objects from being reclaimed as expected unless that slot is cleared.

**Cache locality.** Contiguous arrays enable fast sequential scans via CPU caching. Nevertheless, frequent front removal still incurs shifting work. A circular buffer also uses physically contiguous memory, though the logical sequence may split across the wrap-around boundary; those two physical segments can still be processed efficiently slice by slice.

**Capacity and bounds.** For a fixed circular buffer, `enqueue` must define a policy when full: raise an error, block, or drop data per explicit design. Never silently overwrite old elements unless the interface specifies an **overwriting ring buffer**.

**Concurrency.** Updating `head` and `size` in a few statements **does not make a structure thread-safe**. With multiple producers/consumers, proper synchronization, memory ordering, and contention-handling primitives are required. The single-threaded circular buffer in Section 10 cannot be used directly as a lock-free queue.

## 15. When to Use an Array and When to Use a Deque

Choose according to your **primary access pattern**:

- If you need **random access by index** and rarely remove from the front, an array/dynamic array remains appropriate; an occasional `O(n)` front removal may be negligible.
- If the program continually **adds at the rear and removes from the front** like a task queue, a `deque` or circular buffer is usually better, avoiding shifting after every `dequeue`.
- If you need **insertion/removal at both ends**, a deque models the ADT better than a packed array.
- If the maximum element count is known, a fixed-capacity circular buffer avoids reallocations and offers predictable front/rear update timing in the array model.
- If element count varies and needs to grow, a dynamic deque or proportionally growing circular buffer can provide amortized `O(1)` insertions; monitor peak memory during growth.
- If **stable element addresses** across operations are required, examine node-based structures and library reference-validity guarantees rather than assuming every deque keeps element addresses stable.

### When You Don't Need to Switch Immediately

If a queue never holds more than a handful of elements or front removals are rare, `list.pop(0)` may be simple, readable, and fast enough. Asymptotic complexity does not replace benchmarking. But when a queue can grow to tens of thousands of elements and `dequeue` runs continuously, **shifting nearly the whole array each time is a clear signal to change representation**.

## 16. Pitfalls to Avoid

1. **"Deleting one element is always `O(1)`."** False; keeping an array packed makes front removal shift `n-1` slots.
2. **"Reading `array[0]` is `O(1)`, so `pop(0)` is also `O(1)`."** The two operations have different postconditions.
3. **"A dynamic array has amortized `O(1)` `append`, so front removal is also amortized `O(1)`."** Capacity growth does not remove the shifting cost on front deletion.
4. **"A circular buffer must shift elements when head reaches the end."** False; modulo arithmetic wraps back to index `0` and reuses empty slots.
5. **"Only head and tail are enough to tell empty from full."** Not necessarily: when all `C` slots are usable, `head == tail` happens in both states; you need `size`/a flag or a designated empty slot.
6. **"A deque always accesses every index in `O(1)`."** Do not assume this across every deque type or language; check the API contract.
7. **"Using an optimized C loop makes shifting `n` elements `O(1)`."** Constant-factor optimization does not change how data volume scales with `n`.
8. **"No shifting means no memory cost."** A circular buffer still occupies capacity `C`, may reallocate when growing, and must clear references in popped slots.

## 17. Practice Exercises

**Exercise 1 — Single Removal.** An array contains `[8, 4, 1, 7, 5, 3]` and must keep data starting at index `0` after front removal. How many elements must shift? What is the logical array afterward?

**Hint:** `6-1=5` elements must shift. Logical result is `[4,1,7,5,3]`.

**Exercise 2 — Draining Completely.** An array contains `n=100` elements. If you repeatedly call `pop(0)` until empty, what is the total number of slot shifts?

**Hint:** `99+98+\cdots+1+0=100\times99/2=4\,950` shifts.

**Exercise 3 — Offsets.** A circular buffer has `capacity=5`, `head=3`, `size=4`. What are the physical indices of the four logical elements in order? What is the next `append` position (if space remains)?

**Hint:** Positions are `3,4,0,1`. Next append position is `(3+4)%5=2`.

**Exercise 4 — Wrapping Around.** Using the capacity-4 deque in Section 10, after appending `A,B,C`, popping `A`, then appending `D,E`, write down `head`, `size`, and the physical array at indices `0..3`.

**Hint:** `head=1`, `size=4`, physical buffer `[E,B,C,D]`; logical order `[B,C,D,E]`.

**Exercise 5 — Why Not Just Increment Head Forever?** A list-backed queue only increments `head` on dequeue and never reuses old slots or compacts. After enqueuing one million items and dequeuing nearly all of them, what problem arises?

**Hint:** The physical buffer length stays huge despite few live elements; if old slot references aren't cleared, objects may stay retained needlessly. Batch compaction or a circular buffer is needed.

**Exercise 6 — Choosing a Structure.** A system continually enqueues tasks at the rear and processes the first task, peaking at `50\,000` queued tasks. Why is `deque.popleft()` better suited than `list.pop(0)`?

**Hint:** `list.pop(0)` shifts nearly all reference slots on every dequeue, taking `Θ(n)` on a long queue. `deque.popleft()` is designed for `O(1)` front removal.

**Exercise 7 — Precise Reasoning.** Two programs both use "arrays": program A removes the front by shifting left, while program B uses circular indexing. Why is knowing "both use arrays" insufficient to conclude they share the same `dequeue` complexity?

**Hint:** Cost depends on representation invariants. A keeps the front locked at index `0` and must shift other elements; B tracks `head` and advances the logical front without moving all data.

## 18. Checklist When Building a Queue/Deque

1. **Semantics:** which element is removed first? FIFO or double-ended operations?
2. **Front position:** fixed at index `0` or tracked with a logical `head`?
3. **Invariants:** is `0≤size≤capacity` enforced, and is the logical-to-physical mapping consistent?
4. **Actual cost:** are `n-1` elements being shifted on every front removal?
5. **Empty/full:** how does the structure signal underflow/overflow?
6. **Wrap-around:** are indices computed with modulo while enforcing `capacity>0`?
7. **Lifetimes:** after popping an element, does the vacated slot retain an unnecessary reference?
8. **Resizing:** when growing, are elements copied in **logical order**, and is peak memory accounted for?
9. **Concurrency:** do queue operations require locks or dedicated concurrent primitives?
10. **Testing:** have empty, one-element, full, multi-wrap, and interleaved add/remove sequences been tested?

## 19. Summary

In a contiguous array that must **keep remaining elements starting at index `0`**, removing the front element forces **`n-1` elements to shift left**. Consequently, the operation has **`Θ(n)` cost**; sequentially removing all `n` initial elements causes **`n(n-1)/2 = Θ(n²)` total moves**. Reading the front element in `O(1)` by no means implies removing it while keeping the array packed is also `O(1)`.

To handle a FIFO queue efficiently, we **change the representation**: maintain a logical `head` index, compact the buffer in batches, or use a **circular buffer / deque** so the front advances via index arithmetic rather than shifting the array. With fixed capacity, circular buffer front/rear operations can achieve **`O(1)` worst-case**; with exponential growth, insertions are typically **amortized `O(1)`**.

The key lesson is: **complexity comes not only from whether you use an array or a linked list, but from the storage invariants and work required to maintain them after each mutation**. That principle guides choosing the right data structure for task pipelines, event queues, and applications that frequently insert at one end and remove at the other.
