# Implementing a Stack Using Queues and Operation Trade-Offs

In **COMPUTER_SCIENCE_DATA_STRUCTURES**, a data structure is defined not only by how elements sit in memory, but by the **operation contract** it exposes. We can simulate a **stack** using only **queue** operations, provided we actively pay the cost to convert **FIFO** ordering into **LIFO** ordering.

This lesson belongs to the **Queues and Deques** chapter and focuses on two trade-offs:

- **Costly `push`, cheap `pop`:** reorganize the queue immediately upon insertion so the newest element always sits at the front.
- **Cheap `push`, costly `pop`:** simply append new elements to the back of the queue, rotating older elements behind on removal.

We will implement both using **one queue**, examine variants using **two queues**, prove correctness via invariants, tabulate time/space complexity, compute sequence costs, and choose strategies by workload. This mindset also illuminates structures built from arrays, linked lists, hash tables, trees, heaps, and graphs.

## 1. Two Opposing Abstract Contracts: LIFO and FIFO

### 1.1. Stack

A stack obeys **LIFO — Last In, First Out**: the most recently added element is retrieved first. Common operations:

| Operation | Meaning |
|---|---|
| `push(x)` | Place `x` on **top** of the stack. |
| `pop()` | Retrieve and remove the top element. |
| `top()` or `peek()` | Read the top element without removing it. |
| `is_empty()` / `size()` | Check emptiness or element count. |

After executing:

```text
push(A)
push(B)
push(C)
```

The stack ordered from **top to bottom** is:

```text
     ┌───┐
top  │ C │  ← pop() must return C
     ├───┤
     │ B │
     ├───┤
     │ A │
     └───┘
```

Subsequent `pop()` calls return `B`, then `A`. On an empty stack, `pop()` and `top()` must have a specified contract, such as raising an exception; never silently return a value that could be valid data.

### 1.2. Queue

A queue obeys **FIFO — First In, First Out**: the earliest-arriving element is retrieved first.

| Operation | Meaning |
|---|---|
| `enqueue(x)` | Add `x` to the **rear** of the queue. |
| `dequeue()` | Retrieve and remove the element at the **front** of the queue. |
| `front()` or `peek()` | Read the front element without removing it. |
| `is_empty()` / `size()` | Check emptiness or count elements. |

Example:

```text
enqueue(A), enqueue(B), enqueue(C)

FRONT                                 REAR
 ↓                                     ↓
[A] ─────────────────► [B] ─────────► [C]

dequeue() returns A, not C.
```

Thus stacks and queues **differ in their retrieval contract**, even though both can store identical values. Simply calling `enqueue` to insert and `dequeue` to remove produces a queue, **not a stack**.

### 1.3. Problem Specification

Goal: build an object supporting `push`, `pop`, `top`, and `size` backed by one or two queues. In the main algorithms, we use strictly **queue end operations**:

- Insert at rear: `enqueue`.
- Remove at front: `dequeue`.
- Read at front: `front`.
- Query element count: `size`.

We do **not** assume the queue supports popping from the rear, indexing arbitrary positions, or deleting from the back. Using those features of a `deque` bypasses the pure-queue interface constraint.

## 2. Assumptions for Big-O Analysis

The analyses below assume a queue model where:

- Rear `enqueue` takes **O(1)** time; if backed by a dynamic array, this may be **amortized O(1)** under an appropriate growth strategy.
- Front `dequeue` and `front` take **O(1)** in a suitable implementation such as a head/tail linked list or circular buffer.
- `size` and emptiness checks run in O(1) via a maintained counter.
- Moving or passing an element between queues costs O(1) for **fixed-size values or references**, excluding deep copies of complex objects.
- `n` denotes the number of elements in the **stack at the time of the operation**; for `push`, we specify whether before or after insertion.

If an ordinary Python list with `pop(0)` were used for `dequeue`, front removal shifts elements and costs **O(n)**, invalidating the tables below. We will use `collections.deque` (which supports efficient double-ended operations) while restricting ourselves strictly to `append` at the back and `popleft` at the front to model the pure queue interface.

## 3. Strategy A: One Queue, Costly `push` and Cheap `pop`

**Idea:** always keep the **stack top at the front of the queue**. Then `pop` is just `dequeue`, and `top` is just `front`.

### 3.1. Invariant

Suppose stack order from top to bottom is `[s_n, s_{n-1}, ..., s_1]`. The internal queue invariant is:

```text
front → [s_n, s_(n-1), ..., s_1] → rear
          ↑
       stack top
```

The newest element always sits at **front**. To preserve this invariant on `push(x)`:

1. `enqueue(x)` at the rear of the queue.
2. Call `dequeue` followed by `enqueue` **`n` times**, where `n` is the element count *before* adding `x`.
3. After rotating all `n` older elements behind it, `x` lands at the front.

### 3.2. Step-by-Step Trace

Suppose the stack holds `A` at the bottom and `B` on top; the internal queue is `[B, A]` from front to rear.

```text
Before push(C):
front [B, A] rear

enqueue(C):
front [B, A, C] rear

Rotate 1st old item: dequeue(B), enqueue(B)
front [A, C, B] rear

Rotate 2nd old item: dequeue(A), enqueue(A)
front [C, B, A] rear

After push(C):
front [C, B, A] rear
      ↑
   stack top

pop() = dequeue() → C
Remaining: [B, A].
```

Rotating **the existing elements** reverses the logical roles of the two queue ends in this stack representation; the queue itself did not become LIFO.

### 3.3. Pseudocode

```text
push(x):
    old_size = queue.size()
    queue.enqueue(x)
    repeat old_size times:
        queue.enqueue(queue.dequeue())

pop():
    if queue.empty(): signal error
    return queue.dequeue()

top():
    if queue.empty(): signal error
    return queue.front()
```

### 3.4. Runnable Python Code

```python
from collections import deque


class StackPushCostly:
    """One FIFO queue. Stack top is always at the front of the queue."""

    def __init__(self) -> None:
        self._q = deque()

    def push(self, value) -> None:
        old_size = len(self._q)
        self._q.append(value)  # enqueue at rear.

        # Rotate each existing element from front to rear.
        for _ in range(old_size):
            self._q.append(self._q.popleft())

    def pop(self):
        if not self._q:
            raise IndexError("pop from empty stack")
        return self._q.popleft()

    def top(self):
        if not self._q:
            raise IndexError("top of empty stack")
        return self._q[0]  # Only peeks the front queue element.

    def __len__(self) -> int:
        return len(self._q)


stack = StackPushCostly()
stack.push("A")
stack.push("B")
stack.push("C")

assert stack.top() == "C"
assert stack.pop() == "C"
assert stack.pop() == "B"
assert stack.pop() == "A"
assert len(stack) == 0
```

Python's `deque` has a rear `pop()` method, yet this example deliberately **avoids using it**. `_q[0]` acts strictly as queue **front/peek**, an allowed queue operation.

### 3.5. Proof of Invariant by Induction

- **Base case:** an empty stack corresponds to an empty queue; the invariant holds. `push(A)` puts `A` in the queue with zero rotations, leaving `A` at the front.
- **Inductive hypothesis:** prior to `push(x)`, the queue from front to rear accurately reflects the stack from top to bottom.
- **Inductive step:** appending `x` at the rear and moving `n` older items from front to rear preserves their relative order while placing `x` at the front. The queue becomes `[x, s_n, ..., s_1]`, matching the new stack order.
- **Removal:** `pop` removes the front element—the stack top. Remaining items stay in top-to-bottom order.

Therefore, any valid sequence of `push/pop/top` preserves LIFO.

### 3.6. Cost of Strategy A

Assume `n` elements exist before `push`:

- One `enqueue(x)` plus `n` `dequeue/enqueue` pairs → **Θ(n + 1)** queue operations.
- `pop()` → one `dequeue` → **O(1)**.
- `top()` → one `front` → **O(1)**.
- `size()` → **O(1)**.
- **Total structural memory:** O(n) for one queue holding n items; extra space beyond the queue is O(1).

With `m` consecutive `push` calls starting from empty, total rotations of older elements equal:

\[
0 + 1 + 2 + \cdots + (m-1) = \frac{m(m-1)}{2} = \Theta(m^2).
\]

Hence, despite fast `pop`, **building a stack via many `push` calls under this strategy can take Θ(m²) time**. Do not call `push` amortized O(1) just because the underlying queue has amortized O(1) `enqueue`.

## 4. Strategy B: One Queue, Cheap `push` and Costly `pop`

**Opposite idea:** do not reorganize the queue on insertion. New elements simply enter at the rear as usual. On `pop`, rotate the first `n-1` older elements to the rear so the **newest** element reaches the front and is dequeued.

### 4.1. Invariant

The queue stores elements in **insertion order, oldest at front and newest at rear**:

```text
front → [s_1, s_2, ..., s_n] → rear
                              ↑
                           stack top
```

For `push(x)`, simply `enqueue(x)`. For `pop` when `n` elements exist:

1. Repeat `n-1` times: `enqueue(dequeue())` to move older items behind.
2. The newest item `s_n` now stands at the front.
3. `dequeue()` and return `s_n`.
4. Remaining items return to oldest → newest order.

### 4.2. Tracing a `pop`

```text
After push(A), push(B), push(C):
front [A, B, C] rear

pop():
  Move A to rear → [B, C, A]
  Move B to rear → [C, A, B]
  Remove front C → returns C

Queue remains [A, B]:
  A at front, B at rear; B is the new stack top.
```

Crucially, rotate **`n-1` items**, not `n`. Rotating `n` times returns the queue to its starting state, causing `dequeue` to take the **oldest** element and break LIFO.

### 4.3. What Does `top` Cost?

Under this invariant, the stack top sits at the **rear of the queue**, while a pure queue only provides `front` inspection. There are two choices:

**Without auxiliary state:** to read the top, cycle through `n` `dequeue/enqueue` pairs and record the last value seen. After `n` rotations the queue returns to its original order; `top` takes **O(n)** time.

**Keeping a `_top` variable:** after each `push(x)`, set `_top = x`. During `pop`, the last item rotated in the `n-1` steps becomes the new top, so update `_top` to that final moved item. When the stack empties, mark it empty. This makes `top` **O(1)** at the cost of O(1) extra space for one reference.

Trade-off: `_top` is **metadata that must stay in sync**. Forgetting to update it after `pop` causes `top` to return stale values even when the queue holds the right elements.

### 4.4. Python with `_top` Metadata

```python
from collections import deque


class StackPopCostly:
    """One FIFO queue. Stack top is the most recently added element."""

    def __init__(self) -> None:
        self._q = deque()
        self._top = None

    def push(self, value) -> None:
        self._q.append(value)
        self._top = value

    def pop(self):
        if not self._q:
            raise IndexError("pop from empty stack")

        # Rotate all elements except the newest one.
        for _ in range(len(self._q) - 1):
            moved = self._q.popleft()
            self._q.append(moved)
            self._top = moved  # Last moved element becomes the new top.

        result = self._q.popleft()

        if not self._q:
            self._top = None
        return result

    def top(self):
        if not self._q:
            raise IndexError("top of empty stack")
        return self._top

    def __len__(self) -> int:
        return len(self._q)


stack = StackPopCostly()
stack.push("A")
stack.push("B")
stack.push("C")

assert stack.top() == "C"
assert stack.pop() == "C"
assert stack.top() == "B"
assert stack.pop() == "B"
assert stack.pop() == "A"
assert len(stack) == 0
```

Calling `push(None)` is permitted since `None` is a valid Python value. Thus `top` checks **whether the queue is empty**, never testing `_top is None` to infer emptiness. This is an important API invariant.

### 4.5. Proof of Correctness

- Initially the queue and stack are empty.
- Each `push(x)` appends `x` to the rear, keeping the queue in **oldest → newest** order with `x` as the stack top.
- On `pop`, rotating the first `n-1` items to the rear preserves their relative order. The newest item `s_n` reaches the front and is dequeued. The remaining queue holds `[s_1, ..., s_{n-1}]` in order.
- `_top` updates to the last item rotated among remaining items, namely `s_{n-1}`. If none remain, the stack is marked empty.

Hence every `pop` returns the most recently pushed surviving element.

### 4.6. Cost of Strategy B

Assume `n > 0` elements before `pop`:

- `push(x)`: one `enqueue` and one metadata assignment → **O(1)** assuming O(1) queue operations.
- `pop()`: `n-1` front-to-rear transfers plus one `dequeue` → **Θ(n)**.
- `top()`: **O(1)** when storing `_top`; **O(n)** using pure FIFO calls without top metadata.
- `size()`: O(1).
- Space: O(n) for the queue, plus O(1) metadata.

Pushing `m` items and then popping all `m` items runs `pop` at sizes `m, m-1, ..., 1`:

\[
m+(m-1)+\cdots+1=\frac{m(m+1)}{2}=\Theta(m^2).
\]

Thus Strategy B **does not guarantee amortized O(1) `pop`** across multiple removals. It merely shifts work from `push` to `pop`.

## 5. Variants Using Two Queues

We can also use **two queues**, labeled `primary` and `helper`. The idea remains reordering items to emulate LIFO, except instead of rotating within one queue, items move between two queues.

In both variants, only `primary` holds the complete stack state **after each operation finishes**; `helper` returns to empty. **Swapping two queue references** is O(1); it does not copy elements.

### 5.1. Two Queues, Costly `push`

Maintain `primary` in **top → bottom** order:

```text
push(x):
    helper.enqueue(x)
    while not primary.empty():
        helper.enqueue(primary.dequeue())
    swap(primary, helper)

pop():
    if primary.empty(): signal error
    return primary.dequeue()

top():
    if primary.empty(): signal error
    return primary.front()
```

Example with `primary = [B, A]`, calling `push(C)`:

```text
helper ← [C]
Move B from primary to helper → [C, B]
Move A from primary to helper → [C, B, A]
Swap primary ↔ helper

primary = [C, B, A], helper = [].
```

`push` takes **Θ(n+1)** when `n` elements exist; `pop` and `top` are O(1). This has the same trade-off as the one-queue costly-`push` strategy.

### 5.2. Two Queues, Costly `pop`

Maintain `primary` in **bottom → top** order:

```text
push(x):
    primary.enqueue(x)

pop():
    if primary.empty(): signal error
    while primary.size() > 1:
        helper.enqueue(primary.dequeue())
    result = primary.dequeue()
    swap(primary, helper)
    return result
```

Example with `primary = [A, B, C]`. On `pop`:

```text
helper ← [A], primary = [B, C]
helper ← [A, B], primary = [C]
result ← dequeue(primary) = C
swap(primary, helper)
primary = [A, B], helper = [].
```

`push` is O(1); `pop` is Θ(n). In the basic version, `top` can cost O(n) when only queue-front reads exist. Maintaining `_top` updated to the last transferred item during `pop` brings `top` to O(1), just like the one-queue version.

### 5.3. How Do Two Queues Differ in Practice from One Queue?

- **One queue:** moves items from its own front to its own rear, leveraging FIFO rotation.
- **Two queues:** moves items into a temporary queue, then swaps roles at the end.
- **Same LIFO invariant:** one strategy prepares the top during push; the other prepares it during pop.
- **Memory cost:** logical element count remains `n`. Two queues require two container objects, and `helper` may allocate **O(n) temporary capacity** at times. Total space stays O(n), with different constant factors and peak memory.
- **Capacity limits:** if queues have fixed capacity, `helper` must be large enough to hold transferred elements; otherwise operations can fail. Never assume both queues grow without bound implicitly.

## 6. Complexity Comparison Table

Let `n` denote current element count right before the operation. The table assumes queues support `enqueue/dequeue/front/size` in O(1), while underlying allocation latencies depend on implementation.

| Stack implemented via queues | `push` | `pop` | `top` | Space |
|---|---:|---:|---:|---:|
| **One queue, rotate on `push`** | O(n+1) | O(1) | O(1) | O(n), plus O(1) control state |
| **One queue, rotate on `pop`; with `_top`** | O(1) | O(n) | O(1) | O(n), plus O(1) metadata |
| **One queue, rotate on `pop`; without `_top`** | O(1) | O(n) | O(n) with pure FIFO front only | O(n) |
| **Two queues, transfer on `push`** | O(n+1) | O(1) | O(1) | O(n) total; helper may need O(n) |
| **Two queues, transfer on `pop`; with `_top`** | O(1) | O(n) | O(1) | O(n) total; helper may need O(n) |
| **Stack built directly with dynamic array or deque** | Typically amortized O(1) or O(1) by design | Typically O(1) at rear | O(1) | O(n) |

**Key point:** calling `deque.append` and `deque.pop` directly at the **same end** is a very efficient idiomatic stack in Python. However, that **uses the double-ended access of a deque**, not an implementation restricted to FIFO queue operations. This exercise explores emulating one abstract interface via another and the resulting cost.

"O(1) `enqueue`" in the model can mean **amortized** O(1) for dynamic-array queues; it does not mean every runtime insertion avoids reallocation. If the backing queue used `list.pop(0)`, `dequeue` would be O(n), pushing total cost even higher than the table.

## 7. Total Cost by Workload

Neither "costly `push`" nor "costly `pop`" dominates across all workloads. Check **which operation occurs more frequently and how large the stack typically gets**.

### 7.1. Sequence Analysis

Let `P` be the number of `push` calls, `R` the number of `pop` calls, and `N` the maximum stack size during the sequence. Under the model above:

- **Rotate on `push`:** total cost is bounded by O(PN + R), excluding `top` when `top` is O(1).
- **Rotate on `pop`:** total cost is bounded by O(P + RN), excluding `top` when `_top` metadata is kept.

These bounds use peak `N` for quick comparison, not as tight predictions for every sequence. A tighter sum sums sizes immediately before **each actual call**:

```text
Push-costly:
T ≈ Σ (size_before_each_push + 1) + O(number_of_pops)

Pop-costly:
T ≈ O(number_of_pushes) + Σ size_before_each_pop
```

If `size` stays small, either works well enough. If one operation type predominantly runs when the stack is huge, shifting cost to the other operation can save substantial work.

### 7.2. Many Pushes, Very Few Pops

Suppose `m` consecutive pushes from empty, followed by just one `pop`:

- **Push-costly:** the `i`-th `push` rotates `i-1` older elements; total Θ(m²).
- **Pop-costly:** `m` pushes take O(m) total, one `pop` takes O(m); total O(m).

For **write-heavy, rarely popped** workloads, keeping `push` cheap makes sense when forced to use only queues.

### 7.3. Push Many, Then Pop Everything

Suppose pushing `m` items then calling `pop` `m` times:

- **Push-costly:** building the stack costs Θ(m²); removals cost O(m).
- **Pop-costly:** insertions cost O(m); removals cost `m+(m-1)+...+1` = Θ(m²).

Both incur **Θ(m²) total cost** here, differing only in **when the work occurs**. Choose based on which code path needs fast response time.

### 7.4. Why We Cannot Simply Claim Amortized O(1)

A dynamic array growing geometrically gets amortized O(1) `append` because O(n) copies grow **increasingly sparse**. In both queue-based stack strategies above, repeatedly invoking the costly operation while the stack is large forces O(n) transfers **every single time**.

For example, `m` consecutive pushes in the push-costly strategy total Θ(m²), averaging Θ(m) per call—**not amortized O(1)**. Never inherit the backing queue's complexity directly onto the emulated stack interface.

## 8. Correctness on Edge Cases

### 8.1. Empty Stack

Both `StackPushCostly` and `StackPopCostly` must handle:

- `size() == 0`.
- `pop()` on empty stack: raise error per contract.
- `top()` on empty stack: raise error per contract.

Never assume `dequeue` on an empty queue returns a special sentinel unless the API specifies it. The Python examples consistently raise `IndexError`.

### 8.2. Single Element

With a one-element queue:

- **Push-costly:** that element sits at front; `pop` removes it directly.
- **Pop-costly:** `range(n-1)` runs `n-1 = 0` iterations; `pop` removes it directly and marks empty.

This is a key test case to catch off-by-one bugs in rotation loops.

### 8.3. Duplicate Values

Calling `push(7)` three times places three distinct **occurrences** of 7 on the stack. Two pops returning 7 must leave the third 7 intact. Rotation algorithms depend on **position and insertion order**, never on distinctness of values.

### 8.4. `None` Values or Mutable Objects

A stack element can be `None` or a mutable object. Never use `None` to signal empty without checking `size`. When rotating Python objects through a queue, these algorithms transfer **references**, not deep snapshots:

```python
task = {"state": "waiting"}
stack = StackPushCostly()
stack.push(task)

task["state"] = "ready"
assert stack.top()["state"] == "ready"
```

If an application needs state captured at push time, copy or freeze values explicitly. LIFO governs **retrieval order**, not immutability of element contents.

### 8.5. Concurrency and Mid-Operation Errors

Rotation/transfer loops preserve invariants only at the **end of a complete operation**. If two threads invoke `push/pop` concurrently on a shared stack without synchronization, operations can interleave and corrupt order; a thread-safe backing queue alone does not make multi-step rotation atomic.

If an `enqueue` can fail mid-transfer due to out-of-memory or full bounded queues, the implementation must define recovery so intermediate corrupted state is never exposed. These illustrative snippets do not provide production exception-safety or atomicity guarantees.

## 9. Behavioral Test Harness in Python

We can drive both implementations with identical sequences and verify against a Python `list` acting directly as a reference stack. This is an **illustrative test**, not a substitute for invariant proofs.

```python
def check_stack(StackClass):
    s = StackClass()
    reference = []

    assert len(s) == 0

    for x in ("A", None, "B", "B", 42):
        s.push(x)
        reference.append(x)
        assert s.top() == reference[-1]
        assert len(s) == len(reference)

    while reference:
        assert s.top() == reference[-1]
        assert s.pop() == reference.pop()
        assert len(s) == len(reference)

    try:
        s.pop()
        assert False, "Must raise error when popping empty stack"
    except IndexError:
        pass

    try:
        s.top()
        assert False, "Must raise error when topping empty stack"
    except IndexError:
        pass


check_stack(StackPushCostly)
check_stack(StackPopCostly)
```

Test coverage includes empty stack, single element, `None`, duplicates, and reverse-insertion removal. Extended tests should generate randomized **valid** `push/pop/top` sequences, verify invariants after every step, and benchmark larger sizes.

## 10. When to Use Which Implementation

### 10.1. Exercises in Interfaces and Invariants

Implementing a stack with queues is an excellent **ADT (abstract data type)** exercise: one LIFO contract realized through multiple internal representations. It builds practice in:

- Formulating invariants relating internal queue state to abstract stack state.
- Proving operations preserve invariants by induction.
- Analyzing time not just per single queue operation, but by **how many queue operations execute**.
- Choosing trade-offs by workload: `push`-heavy vs. `pop`-heavy.

### 10.2. Read/Pop-Heavy Systems Needing Fast Response

If pushes occur at modest sizes while `pop` and `top` run frequently and demand fast response, **costly `push`, O(1) `pop`** makes sense under the queue-only constraint, front-loading work onto writes.

However, if a stack holds hundreds of thousands of elements and each push rotates the entire queue, `push` becomes a bottleneck. Evaluate size **at the time of each operation**, not just total call counts.

### 10.3. Write-Heavy, Rarely Popped Systems

If `push` is frequent and `pop` is rare, **O(1) `push`, O(n) `pop`** fits better. If `top` is also called often, keeping `_top` metadata gives O(1) top inspection, provided `pop` updates it properly.

### 10.4. When Direct Structures Are Allowed

In most real-world applications without an artificial FIFO-queue-only restriction, implement stacks directly using:

- **Dynamic array:** append at back, pop at back, read top at last index; amortized O(1) appends under sound capacity strategies.
- **Singly linked list:** push/pop at `head` by updating pointers, typically O(1) under simple node allocation models.
- **Deque:** if API permits operating on **the same end** (`append/pop`), it serves as a convenient stack.

Python example:

```python
from collections import deque

stack = deque()
stack.append("A")  # Push onto top.
stack.append("B")
assert stack[-1] == "B"
assert stack.pop() == "B"  # Pop from the exact same end.
```

That is a **stack built with a deque**, not the stack-using-**FIFO-queue-interface** problem: two distinct requirements. Never pay an unnecessary O(n) trade-off when a direct structure already satisfies the contract and system constraints.

### 10.5. Connections to Other Data Structures

- **Arrays and dynamic arrays:** capacity policies yield amortized O(1) `append`, yet do not remove the O(n) element-rotation cost of queue-emulated stacks.
- **Linked lists:** a queue with `head/tail` gives O(1) enqueue/dequeue; a stack built directly with a linked list pushes/pops at `head` in O(1).
- **Hash tables:** fast key lookup does not create LIFO ordering; if both key lookup and stack ordering are needed, maintain a secondary index and cross-structure invariants.
- **Trees and heaps:** key ordering or priority is not **insertion-time** ordering. A heap pops the highest-priority item, not the newest; a search tree orders by keys.
- **Graphs:** DFS typically uses a stack for deep exploration and backtracking, while BFS uses a queue for level-order exploration. Swapping stack for queue without emulating LIFO **changes the algorithm**, not just the storage.

## 11. Common Mistakes

1. **Using a queue directly and calling it a stack.** Setting `push = enqueue` and `pop = dequeue` yields FIFO, not LIFO.
2. **Rotating the wrong number of times.** Costly-`push` must rotate `old_size` existing items; costly-`pop` must rotate `n-1` items.
3. **Mixing up front and rear.** Keeping top at front makes `pop` fast; keeping top at rear makes `push` fast but forces `pop` to rotate data.
4. **Forgetting the cost of `top`.** Pure FIFO queues usually have `front`, not `back`. In costly-`pop`, O(1) `top` requires extra metadata or a wider interface.
5. **Tracking `_top` but forgetting to update it on `pop`.** `pop` may remain LIFO-correct while `top` returns stale values.
6. **Using `list.pop(0)` and assuming O(1).** Python lists shift elements on index-0 removal; use a queue supporting efficient front removal.
7. **Assigning the backing queue's complexity to the stack.** One stack `push` may perform thousands of `enqueue/dequeue` calls.
8. **Calling the costly operation amortized O(1).** Repeated `push` or `pop` calls can total Θ(n²), offering no such amortized bound.
9. **Forgetting empty or single-element cases.** Off-by-one loop bounds can pop the wrong element or dequeue from an empty queue.
10. **Confusing deque with a FIFO-only queue.** A deque permits both ends; calling rear `pop` goes beyond pure FIFO queue operations.
11. **Ignoring helper queue memory.** Two queues can require space for nearly all `n` items in `helper`; although O(n) overall, bounded capacity must be handled.
12. **Ignoring atomicity.** Multi-step rotations are unsafe under concurrent calls or mid-operation failures.

## 12. Self-Check

**Question 1.** Queue `[B, A]` (front → rear) represents a stack with `B` on top. Under the costly-`push` strategy, what is the queue order after `push(C)`?

**Answer:** `[C, B, A]`. Append `C` at the rear, then rotate the two existing items `B` and `A` to the rear, bringing `C` to the front.

**Question 2.** Why does `pop` in the costly-`push` strategy take only O(1)?

**Answer:** The invariant keeps the newest element at the queue's `front`. `dequeue` from the front returns the stack top directly in O(1) under the backing queue assumptions.

**Question 3.** The costly-`pop` strategy holds queue `[A, B, C, D]` with front on the left. When calling `pop`, how many elements rotate and what is returned?

**Answer:** Rotate the first **3** elements (`A, B, C`) to the rear; `D` reaches the front and is dequeued. `[A, B, C]` remains.

**Question 4.** Using a pure FIFO queue with O(1) `push` and O(n) `pop`, is `top` automatically O(1)?

**Answer:** No. The top sits at the rear of the queue in this strategy, while a pure queue API only peeks the front. Maintaining a `_top` variable updated on `push/pop` achieves O(1) `top`.

**Question 5.** With `m` consecutive `push` calls from an empty stack, why can costly-`push` take Θ(m²)?

**Answer:** The `i`-th `push` rotates `i-1` elements; total moves equal `0+1+\cdots+(m-1)=m(m-1)/2=Θ(m²)`.

**Question 6.** With `m` pushes followed by `m` pops, what is the total time of the costly-`pop` strategy?

**Answer:** O(m) for insertions plus Θ(m²) for removals at sizes decreasing from `m` down to 1; total Θ(m²).

**Question 7.** If Python code uses `list.pop(0)` instead of `deque.popleft()`, does the complexity table still hold?

**Answer:** No. Front removal on a Python list shifts remaining items in O(n), changing both backing queue cost and the emulated stack's complexity.

**Question 8.** Why don't two queues automatically make both `push` and `pop` O(1) in the two strategies studied?

**Answer:** They only offload reordering into a helper queue. One of the two operations must still transfer multiple elements to enforce LIFO. This applies to the **strategies presented here**, not a theorem ruling out structures with extra metadata or different primitives.

**Question 9.** Why do BFS and DFS typically use a queue and a stack respectively?

**Answer:** A FIFO queue processes vertices in arrival order, matching BFS layer-by-layer traversal; a LIFO stack retrieves the newest state, matching DFS deep exploration and backtracking. Changing the retrieval discipline alters traversal order and algorithm behavior.

**Question 10.** When should you implement a stack directly with a deque instead of emulating it with FIFO queues?

**Answer:** Whenever the problem does not forbid non-FIFO end operations. `deque.append/pop` at the same end implements LIFO naturally without O(n) element rotations.

## Key Takeaways

- **Stack = LIFO**, while **queue = FIFO**. Simulating a stack using only queues requires rearranging elements or maintaining auxiliary state.
- With **one queue or two queues**, you can pick **O(n) `push`, O(1) `pop`, O(1) `top`** by placing the stack top at the queue's front on every push.
- Or pick **O(1) `push`, O(n) `pop`** by preserving insertion order and rotating/transferring `n-1` items before removing the top. `top` can be O(1) if `_top` metadata is maintained accurately.
- **Total cost depends on operation sequences**: repeatedly running the costly operation at large sizes leads to Θ(m²); never conflate the backing queue's amortized cost with the emulated stack's cost.
- When unconstrained by an artificial interface, consider **dynamic arrays, linked lists, or direct deques** for efficient stack operations, alongside invariants, memory, errors, and concurrency.
