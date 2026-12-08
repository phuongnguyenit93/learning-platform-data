# Implementing a Queue Using Two Stacks and Amortized Cost

A **queue** obeys **FIFO — First In, First Out**: the earliest-arriving element is retrieved first. A **stack**, conversely, obeys **LIFO — Last In, First Out**: the most recently inserted element is retrieved first. At first glance, these opposing rules make stacks seem awkward for building a queue. Yet by coordinating **two stacks** properly, we can preserve FIFO ordering while still achieving **amortized O(1) time** for enqueue, dequeue, and peek.

Interestingly, a single `dequeue()` call occasionally transfers every element from one stack to the other, costing **O(n)** on that individual call. Why is it still amortized O(1)? The answer lies in the **one-way data-flow invariant** and the fact that **each element moves between the two stacks at most once**.

This lesson belongs to the **Queues and Deques** chapter of the data structures module. Understanding dynamic arrays, stacks, invariants, time, and memory explains not only *how* to build a queue from two stacks, but *when* that design makes sense compared to a deque, circular buffer, or linked list.

After this lesson, you will be able to:

- Describe accurately what `in_stack` and `out_stack` hold.
- Explain and prove the FIFO invariant across interleaved `enqueue`, `dequeue`, and `peek` calls.
- Implement a two-stack queue in Python, including empty-queue handling.
- Distinguish **O(n) worst-case cost of a single transfer** from **amortized O(1) cost across an operation sequence**.
- Prove the amortized bound via **per-element move counting**, the **accounting method**, and a **potential function**.
- Analyze O(n) space, correctness conditions, alternative implementations, and FIFO applications such as BFS.

## 1. Queue Specification and Why One Stack Is Inconvenient

A queue provides these core operations:

| Operation | Meaning | State to preserve |
|---|---|---|
| `enqueue(x)` | Add `x` to the **rear** of the queue. | Existing waiting elements remain ahead of `x`. |
| `dequeue()` | Retrieve and remove the **front** element. | The earliest-arriving element is removed first. |
| `peek()` or `front()` | Inspect the front element **without removing it**. | Element order and count remain unchanged. |
| `is_empty()` / `len()` | Check emptiness or element count. | Does not mutate data. |

Suppose we call:

```text
enqueue(A)
enqueue(B)
enqueue(C)
```

Logically the queue is:

```text
front                                    rear
  |                                       |
  v                                       v
 [A]  --->  [B]  --->  [C]
```

Three consecutive `dequeue()` calls must return `A`, `B`, `C`.

With **one stack**, pushing `A`, `B`, `C` leaves `C` on top. Calling `pop()` returns `C` first—**violating FIFO**. One could try reaching the bottom of the stack, but a standard stack interface permits access only at the **top**. Repeatedly flipping elements to reach the bottom degrades operations to O(n).

**Two stacks** solve this by dedicating one stack to receive new elements and another stack to serve older elements. Transferring between them **reverses the order**, placing the earliest-inserted element on top of the output stack.

## 2. The Two-Stack Idea: One to Receive, One to Serve

Name them:

- **`in_stack`:** receives new elements via `push`. Its top holds the **newest** untransferred element.
- **`out_stack`:** serves `pop` for the queue's front. Its top holds the **oldest** transferred element.

Each stack is drawn in diagrams **from bottom to top**, reading left to right.

```text
After enqueue(A), enqueue(B), enqueue(C):

in_stack:   [ A | B | C ]       (C at top)
out_stack:  [           ]       (empty)

Need dequeue():
    move C: in.pop() -> out.push(C)
    move B: in.pop() -> out.push(B)
    move A: in.pop() -> out.push(A)

in_stack:   [           ]
out_stack:  [ C | B | A ]       (A at top)

out.pop() returns A — the earliest element inserted.
```

**Crucial transfer rule:** Only transfer all elements from `in_stack` to `out_stack` when **`out_stack` is empty** and `dequeue` or `peek` is needed. As long as `out_stack` still has elements, keep serving from it; **never transfer new elements early**.

For example, after removing `A`, enqueue `D`:

```text
in_stack:   [ D ]        (D just arrived)
out_stack:  [ C | B ]    (B at top, waiting ahead of D)

Current queue order: B -> C -> D.
```

If `D` were moved onto `out_stack` immediately, `D` would sit on top and get popped ahead of `B` and `C`—**breaking FIFO**. **Deferring transfers until `out` is empty** simultaneously guarantees FIFO order and minimizes element moves.

### Data-Flow Diagram

```mermaid
flowchart LR
    New["enqueue(x)"] --> In["in_stack"]
    In -->|"only when out is empty"| Out["out_stack"]
    Out --> Front["peek / dequeue"]
```

Elements flow strictly along `in_stack → out_stack → out of queue`. **Never move elements backward from `out` to `in`**. This one-way flow is the foundation of the amortized analysis.

## 3. Algorithms and the Empty Case

### Enqueue

Push immediately onto `in_stack`:

```text
enqueue(x):
    in_stack.push(x)
```

No interaction with `out_stack` and no disturbing earlier elements. Under an O(1)-`push` stack model, `enqueue` runs in **O(1) worst-case time**. If the stack uses a dynamic array, `push` is **amortized O(1)** with occasional reallocations.

### Preparing Output: `ensure_out`

```text
ensure_out():
    if out_stack is not empty:
        return

    while in_stack is not empty:
        out_stack.push(in_stack.pop())
```

If `out_stack` already holds items, do nothing. When `out` is empty, invert all of `in_stack` so the oldest item rises to the top of `out`.

### Dequeue and Peek

```text
dequeue():
    ensure_out()
    if out_stack is empty:
        raise EMPTY_QUEUE
    return out_stack.pop()

peek():
    ensure_out()
    if out_stack is empty:
        raise EMPTY_QUEUE
    return out_stack.top()
```

**Empty-queue specification:** When both stacks are empty, no element exists to `dequeue` or `peek`. APIs may raise an exception, return a sentinel, or return an `Option` type. The Python code below raises `IndexError`; never silently return an arbitrary value that could collide with valid data.

`peek` can also trigger transferring `in_stack`, even though it removes nothing. Thus the first `peek` after many enqueues may cost O(n), whereas subsequent `peek` calls while `out` remains populated read the top in O(1).

## 4. Proving the FIFO Invariant via Logical Order Representation

To verify correctness, define:

- `reverse(S)` as the sequence from **top to bottom** of stack `S` when `S` is written bottom → top.
- `A + B` as sequence concatenation.

**Core invariant:**

\[
\boxed{\operatorname{queue\_order}=\operatorname{reverse}(\text{out\_stack})+\text{in\_stack}}
\]

Here `out_stack` and `in_stack` denote sequences from **bottom to top**, while `queue_order` lists elements from **front to rear** of the queue.

Example:

```text
out_stack = [C, B]          in_stack = [D, E]

reverse(out_stack) = [B, C]

queue_order = [B, C] + [D, E] = [B, C, D, E]
               ^                        ^
             front                     rear
```

Proof that operations preserve FIFO:

1. **Initialization:** both stacks are empty, yielding an empty sequence — valid.
2. **Enqueue(x):** pushes `x` onto the end of `in_stack`, appending `x` to the end of `queue_order` — preserves FIFO.
3. **Transfer when `out` is empty:** if `in_stack` is `[A,B,C]` bottom-to-top, transferring makes `out_stack = [C,B,A]` and `in_stack` empty. `reverse(out_stack)=[A,B,C]`, leaving logical order unchanged.
4. **Dequeue:** when `out` is non-empty, `out.pop()` removes the **end of `out` bottom-to-top**, which is the **first element of `reverse(out)`** — the true front of the queue.
5. **Peek:** reads the top of `out` without modifying it, preserving logical order.

This invariant is stronger than tracing a three-item example: it proves correctness for **any interleaved sequence of `enqueue`, `dequeue`, and `peek`**, provided transfers happen strictly when `out` is empty.

### Why Can't We Flip Repeatedly?

Suppose `out` still holds older waiting items while `in` has newer items. Pushing newer items onto `out` places them above older ones so they would be popped too early. Moving items back from `out` to `in` to fix order lets elements bounce back and forth repeatedly, destroying the simple amortized argument.

**Both FIFO correctness and amortized complexity rely on the same rule:** every element moves from `in` to `out` **once**, never back and forth.

## 5. Complete Python Implementation

In Python, `list.append` and `list.pop()` at the end naturally model a stack. The class below uses **only end-of-list operations**, never `pop(0)` which shifts remaining elements.

```python
from __future__ import annotations

from typing import Generic, TypeVar

T = TypeVar("T")


class TwoStackQueue(Generic[T]):
    def __init__(self) -> None:
        self._in: list[T] = []
        self._out: list[T] = []

    def __len__(self) -> int:
        return len(self._in) + len(self._out)

    def is_empty(self) -> bool:
        return not self._in and not self._out

    def enqueue(self, value: T) -> None:
        self._in.append(value)

    def _ensure_out(self) -> None:
        if not self._out:
            while self._in:
                self._out.append(self._in.pop())

    def dequeue(self) -> T:
        self._ensure_out()
        if not self._out:
            raise IndexError("dequeue from empty queue")
        return self._out.pop()

    def peek(self) -> T:
        self._ensure_out()
        if not self._out:
            raise IndexError("peek from empty queue")
        return self._out[-1]


queue = TwoStackQueue[str]()

queue.enqueue("A")
queue.enqueue("B")
queue.enqueue("C")

assert len(queue) == 3
assert queue.peek() == "A"       # First peek may transfer all three elements.
assert queue.dequeue() == "A"

queue.enqueue("D")
assert queue.dequeue() == "B"    # out still holds B, C.
assert queue.dequeue() == "C"

assert queue.peek() == "D"       # Now out is empty; transfers D from in.
assert queue.dequeue() == "D"
assert queue.is_empty()

try:
    queue.dequeue()
except IndexError:
    pass
else:
    raise AssertionError("Empty queue must raise an error")
```

**Implementation traits:**

- `_in` and `_out` are **two independent stacks** holding references to enqueued objects without deep-copying them.
- `__len__` sums the tracked lengths of both lists, running in **O(1)** under Python's list model.
- `_ensure_out` transfers only when `out` is empty. End-of-list `pop` avoids the full-array shift of `pop(0)`.
- Both `peek` and `dequeue` call `_ensure_out`, though only `dequeue` removes an element.
- Enqueued objects can be mutable; FIFO governs **reference ordering**, without guaranteeing object immutability or snapshot isolation.

### Tracing State During Execution

For inputs `A,B,C,D`, the two stacks evolve as follows (top is on the right):

| Operation | `in_stack` | `out_stack` | Queue order | Output |
|---|---|---|---|---|
| Initial | `[]` | `[]` | `[]` | — |
| `enqueue(A)` | `[A]` | `[]` | `[A]` | — |
| `enqueue(B)` | `[A,B]` | `[]` | `[A,B]` | — |
| `enqueue(C)` | `[A,B,C]` | `[]` | `[A,B,C]` | — |
| `peek()` | `[]` | `[C,B,A]` | `[A,B,C]` | A |
| `dequeue()` | `[]` | `[C,B]` | `[B,C]` | A |
| `enqueue(D)` | `[D]` | `[C,B]` | `[B,C,D]` | — |
| `dequeue()` | `[D]` | `[C]` | `[C,D]` | B |
| `dequeue()` | `[D]` | `[]` | `[D]` | C |
| `dequeue()` | `[]` | `[]` | `[]` | D |

**Two common pitfalls:** after `enqueue(D)`, do not move `D` onto `out` before `B` and `C` are drained; when both stacks are empty, `peek/dequeue` must not attempt to `pop`.

## 6. Per-Operation Cost: A Single Call Can Be O(n)

Suppose `n` elements wait in `in_stack` while `out_stack` is empty.

- `enqueue(x)`: one push onto `in`, **O(1)** under an O(1)-push stack model.
- `dequeue()`: transfers `n` elements (one `pop` from `in` and one `push` onto `out` each), then pops from `out`. Total roughly **2n + 1 stack operations**, taking **Θ(n)** time for this call.
- `peek()` in the same situation: transfers `n` elements and reads top, also **Θ(n)**.
- `dequeue()/peek()` when `out` is non-empty: just one `pop/top` on `out`, **O(1)**.
- `is_empty()` and `len()`: **O(1)** if both stacks maintain O(1) size/empty checks.

Distinguishing **single-call worst case** from **sequence amortized cost**:

| Operation | Worst-case single call | Amortized cost over a sequence |
|---|---:|---:|
| `enqueue` | O(1) with O(1) push; O(n) if dynamic array reallocates on that call | **O(1)** |
| `dequeue` on non-empty queue | **O(n)** when transferring all of `in` to `out` | **O(1)** |
| `peek` on non-empty queue | **O(n)** when transfer is triggered | **O(1)** |
| `len` / `is_empty` | **O(1)** | **O(1)** |
| Draining an n-element queue via n dequeues | O(n) for the whole sequence | Amortized O(1) per element |

Here `n` is the queue size before the operation. **Amortized** cost does not promise every individual call finishes in constant time; it guarantees the **total time** of any sequence of operations is bounded by a constant multiple of the operation count under appropriate stack cost assumptions.

## 7. Amortized Proof by Counting Per-Element Moves

Consider any sequence of `m` valid `enqueue`, `dequeue`, and `peek` calls containing `N` `enqueue` calls.

Every enqueued element follows the path:

```text
enqueue -> push onto in -> pop from in -> push onto out -> pop from out
                1               2               3               4
```

**Each move type happens at most once per element**, because items never return from `out` to `in`.

Hence, across `N` enqueued elements:

- Exactly **N pushes onto `in`**.
- **At most N pops from `in`** for transfers.
- **At most N pushes onto `out`** during transfers.
- **At most N pops from `out`** on successful dequeues.
- Each `peek` adds only O(1) top-inspection work beyond any transfer already counted above.

Total push/pop operations handling all elements are **at most 4N**, plus O(m) checks or peeks. Therefore:

\[
T(m)=O(N+m)=O(m),\qquad N\le m.
\]

With constant minimum per-call overhead, total work is **Θ(m)** in the unit-cost model for `m` valid calls. Thus:

\[
\boxed{\text{Amortized cost of enqueue, dequeue, and peek is }O(1).}
\]

This proof requires no assumptions of fixed queue length, random input, or specific enqueue/dequeue frequencies. It holds for **any interleaved operation order** so long as the one-way transfer rule is respected.

### Counterexample to Flawed Reasoning

After `N` enqueues, the first dequeue transfers `N` elements in Θ(N) time. Multiplying that Θ(N) by **N dequeues** gives an O(N²) upper bound that is **far too loose**: the subsequent `N-1` dequeues pop straight from `out` without transferring `N` items again. Amortized analysis accounts for the fact that **operations in a sequence are not independent**.

## 8. Accounting Method: Prepaying Transfer Costs

Imagine each enqueued element carries **credits** sufficient for its lifecycle:

1. Spend 1 unit immediately to `push` onto `in`.
2. Save 1 unit to pay for `pop` from `in` during transfer.
3. Save 1 unit to pay for `push` onto `out` during transfer.
4. On `dequeue`, pay 1 unit for `pop` from `out`.

Thus we charge **3 amortized units per enqueue** and **1 amortized unit per dequeue**. `peek` pays O(1) to inspect the top, while any triggered transfer is already **prepaid** by the elements sitting in `in`.

When transferring `k` elements, those `k` elements hold **2k unused credit units**, exactly covering `k` pops from `in` and `k` pushes onto `out`. No work is ever "borrowed" from future un-enqueued elements.

This is strictly an **accounting proof technique**, not actual counters stored on elements in code. What matters is that credit stays non-negative and the amortized charge per operation is constant.

## 9. Potential Method: Case-by-Case Proof

We can formalize this using a **potential function**. Assuming stack `push/pop/top` each cost 1 unit, define:

\[
\Phi=2\cdot|\text{in\_stack}|.
\]

This represents "owed transfer work" since each item in `in` may later require one pop and one push. Potential is always non-negative, and initially on an empty queue \(\Phi_0=0\).

Define amortized cost:

\[
\widehat{c}=c_{\text{actual}}+\Phi_{\text{after}}-\Phi_{\text{before}}.
\]

### Enqueue(x)

One push onto `in` has actual cost `1`; `in`'s size increases by `1`, so \(\Delta\Phi=2\):

\[
\widehat{c}_{\text{enqueue}}=1+2=3.
\]

### Dequeue When `out` Is Non-Empty

Pop directly from `out`, actual cost `1`; `in` does not change, \(\Delta\Phi=0\):

\[
\widehat{c}_{\text{dequeue}}=1.
\]

### Dequeue When `out` Is Empty and `in` Holds k Elements

Requires `k` pops from `in`, `k` pushes onto `out`, and 1 pop from `out`. Actual cost is `2k+1`. Afterward `in` is empty, so potential drops by `2k`:

\[
\widehat{c}_{\text{dequeue}}=(2k+1)-2k=1.
\]

### Peek

If `out` is non-empty, just read top: actual cost `1`, potential unchanged. If `out` is empty and `in` holds `k` elements, transfer takes `2k` stack operations plus `1` top read; potential drops by `2k`, giving:

\[
\widehat{c}_{\text{peek}}=(2k+1)-2k=1.
\]

When the queue is empty, a check-and-error call costs O(1) with zero transfers.

Every call's amortized cost is **bounded by a constant** under the unit-cost stack model. Summing across `m` calls:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\widehat{c}_i+\Phi_0-\Phi_m
\le 3m,
\]

since \(\Phi_0=0\) and \(\Phi_m\ge0\), ignoring small constant condition-check overheads folded into each call. Total work is therefore **O(m)**.

**Proof assumptions:** `\Phi` models **moves between two stacks** whose primitive operations take constant time. If stacks use **dynamic arrays**, `append` itself may reallocate and is **amortized** O(1), not worst-case O(1). Composing two levels of amortized analysis still yields amortized O(1) for the queue under sound growth policies, yet "1 unit per push" is an **abstract model**, not the real-time latency spike of a Python list.

## 10. Memory and Overhead Accounting

The queue keeps each waiting element in **exactly one of the two stacks**, never both simultaneously:

\[
|\text{queue}|=|\text{in\_stack}|+|\text{out\_stack}|.
\]

With `n` waiting elements, total **logically used** reference slots across both stacks equal `n`, or **Θ(n)**. **Physically allocated** slots can be larger because dynamic arrays keep spare capacity; bounding space by current `n` requires specifying a shrink policy. Management variables (two stack references, local pointers, loop indices) take **O(1)** space outside element storage.

| Aspect | Cost / note |
|---|---|
| Adding one element | Increases used reference slots by 1; does not deep-copy object. |
| Transferring k elements | Does not increase logical element count; each moves from `in` to `out`. |
| Dynamic array spare capacity | Python lists may retain `capacity > length`; physical allocation can exceed logical slot count. |
| Peak memory during transfer | `out` may allocate or hold spare capacity; asymptotic size remains O(n). |
| Mutable objects | Both stacks store references to enqueued objects; external mutations remain visible upon dequeue. |
| Clearing or destroying the queue | Releasing/decrementing references for many objects may not be O(1). |

With exponential growth **and shrinking when occupancy drops low enough**, total storage stays bounded by O(n) for `n` current elements (modulo minimum capacity). If arrays **never shrink**, retained capacity depends on the historical maximum size rather than current `n`. Moreover, **peak memory** can spike during reallocations, and object data pointed to by references is not counted as just a single reference slot.

### Do Not Equate Amortized O(1) with Constant Latency

If a million items sit in `in`, the first `dequeue` must transfer all one million items. A **hard real-time** application with strict per-call deadlines may reject that latency spike even though total sequence work stays linear.

Advanced queue designs with **incrementally scheduled transfers** or persistent data structures achieve better worst-case bounds in certain models, yet they rely on **different invariants and scheduling**, not this basic two-stack algorithm.

## 11. Another Two-Stack Variant: Front-Loading Cost onto Enqueue

We can also implement a queue using a **main stack whose top is the queue's front** and a helper stack:

```text
enqueue(x):
    move all main -> temp
    main.push(x)
    move all temp -> main

dequeue():
    return main.pop()
```

Suppose `main` keeps the oldest element on top. Every `enqueue` moves `n` elements to `temp` and back, taking **O(n)** time for `n` elements, while `dequeue` is a single pop in **O(1)**. This is **FIFO-correct**, yet fails to achieve amortized O(1) for **all enqueues** in an insertion-heavy sequence because older items get moved repeatedly.

For instance, enqueuing 1 through N into a growing queue gives total moves under enqueue-costly design:

\[
0+2+4+\cdots+2(N-1)=N(N-1)=\Theta(N^2).
\]

By contrast, this lesson's **lazy transfer algorithm** leaves items in `in` until `out` is empty, and **never moves items back to `in`**. Thus the same sequence of N enqueues performs only N pushes onto `in`, and future transfers move each item at most once.

**Design lesson:** both are "two stacks implementing a queue," yet **the transfer rule dictates complexity**. Never claim amortized O(1) without checking whether elements can be moved repeatedly.

## 12. Comparison with Deques, Circular Arrays, and Linked Lists

A **deque** (*double-ended queue*) supports insertion/removal at **both ends**, whereas a basic FIFO queue needs only rear insertion and front removal.

| Representation | Enqueue at rear | Dequeue at front | Indexed access | Notes |
|---|---|---|---|---|
| **Two stacks, lazy transfer** | Amortized O(1) | Amortized O(1); single-call worst-case O(n) | Not natively efficient | Great for proving amortized bounds; can have latency spikes. |
| **Circular buffer** | O(1) when slots remain; amortized with geometric growth | O(1) without complex shrinking | O(1) via circular index in contiguous buffer | Tracks front/rear without moving the whole tail on dequeue. |
| **Singly linked list with head and tail** | O(1) | O(1) | O(n) | Allocates or manages a node per element. |
| **Python standard library `deque`** | Rear `append` O(1) | Front `popleft` O(1) | Middle indexing not optimized like `list` | Supports both ends; usually the direct choice for FIFO. |
| **Python `list` with `append` and `pop(0)`** | Amortized O(1) | **O(n)** from shifting trailing elements | O(1) | Unsuitable for frequent front removals. |

In Python, the standard choice for a FIFO queue is `collections.deque`:

```python
from collections import deque

q = deque(["A", "B"])
q.append("C")
assert q.popleft() == "A"
assert q.popleft() == "B"
assert q.popleft() == "C"
assert not q
```

Why still learn the two-stack implementation? Because it trains **interface adaptation**, **invariant design**, and **amortized proofs**—skills directly applicable to dynamic arrays, heaps, hash tables, and batched-transition data structures.

If a problem genuinely needs **insertion/removal at both ends**, this two-stack structure provides only a **FIFO queue**, not a **general deque**. Supporting both ends requires extra operations, rebalancing logic, and its own proof—or simply choosing a proper deque.

## 13. Application: Breadth-First Search (BFS)

**Breadth-First Search (BFS)** uses a queue to process vertices in discovery order. After dequeuing a vertex, unvisited neighbors are enqueued at the back. This relies on **FIFO** to explore unweighted graphs layer by layer in edge distance.

```python
def bfs(graph: dict[str, list[str]], start: str) -> list[str]:
    visited = {start}
    order: list[str] = []
    queue = TwoStackQueue[str]()
    queue.enqueue(start)

    while not queue.is_empty():
        current = queue.dequeue()
        order.append(current)

        for neighbor in graph.get(current, []):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.enqueue(neighbor)

    return order


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": []
}

assert bfs(graph, "A") == ["A", "B", "C", "D"]
```

With an **adjacency list**, `V` vertices, and `E` edges, BFS performs O(V) successful queue operations and inspects adjacency entries O(E) times total. Since enqueue/dequeue are **amortized O(1)**, total queue management takes O(V) and overall BFS runs in **O(V+E)** assuming expected O(1) `visited` lookups (under a suitable hash-table model).

Replacing the queue with Python's `list.pop(0)` repeatedly shifts elements and degrades queue operations on wide graphs. Thus **data structure choice directly impacts overall algorithmic complexity**, even when the graph traversal steps stay identical.

## 14. Common Mistakes and Limitations

1. **Transferring immediately on every new enqueue:** when `out` still holds old elements, new elements land on top of `out` and break FIFO.
2. **Moving elements back from `out` to `in` repeatedly:** an element can bounce back and forth, degrading long sequences to O(n²).
3. **Confusing which end is stack top:** Python list `[A,B,C]` uses the right end as top, so after transferring, `out=[C,B,A]` and `out[-1]=A`.
4. **Looking only at one dequeue's worst case:** concluding incorrectly that every dequeue costs O(n).
5. **Confusing amortized bounds with probabilistic expectation:** the move-counting proof holds deterministically for every sequence, needing no random distributions.
6. **Calling `pop(0)` inside a stack:** that is not a top pop and costs O(n) on a Python list.
7. **Failing to handle an empty queue:** `peek` and `dequeue` need an explicit contract when empty.
8. **Transferring individual items from `in` while `out` is non-empty:** breaks the `reverse(out)+in` invariant and scrambles order.
9. **Assuming two stacks form a deque:** this algorithm only gives FIFO, not `appendleft` or `popright`.
10. **Ignoring dynamic allocation spikes:** `list.append` can incur an O(n) resize call even though it is amortized O(1).
11. **Ignoring latency bounds:** a single dequeue/peek can transfer many items, violating tight real-time constraints.
12. **Assuming objects are deep-copied during transfers:** moving references does not isolate mutable element state.
13. **Skipping synchronization under multithreading:** separate mutations on two stacks do not form an atomic/linearizable queue operation across threads.
14. **Omitting downstream task cost:** the queue handles ordering, while executing dequeued tasks, copying payloads, or external queries must be accounted for separately.

## 15. Self-Check Exercises

**Question 1.** Start with an empty queue. Execute `enqueue(1), enqueue(2), enqueue(3), dequeue(), enqueue(4), peek(), dequeue(), dequeue(), dequeue()`. Record each dequeue/peek return value and both stacks after every transfer.

**Question 2.** Suppose `out_stack=[7,5,3]` and `in_stack=[8,9]` (written bottom to top). What is the logical queue order from front to rear? What does the next `dequeue` return?

**Question 3.** Why must we transfer from `in_stack` to `out_stack` **only when `out` is empty**? Give an example showing how transferring early breaks FIFO.

**Question 4.** After 100 consecutive enqueues with no prior dequeues or peeks, how many push/pop operations can the first `dequeue` perform to transfer data? Does that contradict amortized O(1)?

**Question 5.** Prove that in lazy transfer, each element is popped from `in` at most once and pushed onto `out` at most once. Deduce the total complexity for `m` queue operations.

**Question 6.** Under potential \(\Phi=2|\text{in\_stack}|\), if a `dequeue()` sees `out` empty and `in` holding `k=6` elements, what are its actual cost and amortized cost (counting 1 unit per push/pop)?

**Question 7.** An alternative two-stack design moves all items from the main stack to a helper stack on every enqueue, pushes the new item, and moves them back. After `N` consecutive enqueues, what order of magnitude of element moves can occur?

**Question 8.** Why is `collections.deque` usually preferred for practical FIFO queues in Python? What is the pedagogical value of the two-stack algorithm?

**Question 9.** When using a two-stack queue in adjacency-list BFS, why doesn't queue overhead exceed O(V+E) under standard hash-table assumptions?

**Question 10.** If an application needs **worst-case O(1) per dequeue**, should it directly use this lazy-transfer two-stack implementation? Explain briefly.

### Answer Hints

1. First `dequeue` returns **1**, `peek` returns **2**, remaining `dequeue` calls return **2, 3, 4**. After three enqueues, `in=[1,2,3]`; first dequeue transfers to `out=[3,2,1]` and pops 1. After `enqueue(4)`, `in=[4]` and `out=[3,2]`; `peek` returns 2 without transferring. Pop 2, then 3, finally transfer 4 to pop 4.
2. `reverse([7,5,3])+[8,9]=[3,5,7,8,9]`. Next `dequeue` returns **3**.
3. Because `out` holds earlier-arriving items. E.g., `out=[C,B]` (B on top), `in=[D]`; moving D onto `out` immediately would serve D before B and C.
4. **100 pops from `in` + 100 pushes onto `out` + 1 pop from `out`**, roughly **201 stack operations**. No contradiction: each element transfers at most once across the entire sequence, keeping total work O(m).
5. Every element follows `in → out → out of queue` and never returns to `in`. Total transfers never exceed total enqueues; adding pushes, pops, and checks across `m` calls gives **O(m)**, i.e., amortized O(1).
6. Actual cost `2·6+1=13`; potential drops by `12`, so amortized cost is `13-12=1`.
7. Each insertion moves roughly `2n` existing items, totaling `2(0+1+\cdots+(N-1))=\Theta(N^2)`; enqueues under that design are not amortized O(1).
8. `deque` provides efficient end operations and a clean standard API. Two stacks excel for teaching **invariants**, **representation shifts**, and **amortized analysis**.
9. Each vertex is enqueued at most once thanks to `visited`. That yields O(V) queue calls at amortized O(1) each, so queue work is O(V); scanning adjacency lists takes O(E), totaling O(V+E) under expected O(1) set checks.
10. **Do not rely on this version for O(1) worst-case per dequeue**: a single call can transfer Θ(n) elements. Use a circular buffer with suitable capacity bounds or a de-amortized/real-time queue structure.

## Key Takeaways

**Two stacks can implement a FIFO queue** by using `in_stack` for new items and `out_stack` for serving old items, **flipping all of `in` onto `out` strictly when `out` is empty**. The ordering invariant is:

\[
\boxed{\operatorname{queue\_order}=\operatorname{reverse}(\text{out\_stack})+\text{in\_stack}}
\]

Even though a single `dequeue` or `peek` can cost **Θ(n)** when transferring, **each element moves from `in` to `out` at most once**, bounding `m` operations to **O(m)** total work and **amortized O(1)** per operation.

When selecting a structure in practice, weigh **worst-case latency, double-ended needs, memory, concurrency, and available APIs**. A `deque` or circular buffer is simpler for everyday queues, while two stacks shine as a model for invariant proofs and amortized analysis.
