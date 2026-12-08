# Comparing Costs and Choosing a Stack Representation

In the **Stacks** chapter of **COMPUTER_SCIENCE_DATA_STRUCTURES**, we saw that a **stack** organizes elements under the **Last In, First Out (LIFO)** rule. However, the name "stack" specifies only **the required behavior**, not where data lives in memory or how much work each `push` and `pop` performs.

You can implement the same stack with a **fixed-size array**, **dynamic array**, **linked list**, **deque**, or an **immutable persistent linked list**. All can obey LIFO while differing in allocation count, spare memory, cache locality, worst-case single-operation latency, and ability to retain older versions.

This lesson answers three questions:

1. How do stack representations differ in **time and space costs**?
2. What **assumptions** underlie claims that "`push` and `pop` are O(1)"?
3. When should you pick each representation based on workload and real-world constraints rather than just a Big-O table?

Thinking in terms of **operation specification, invariants, time, and space** also guides choices across arrays, linked lists, queues, hash tables, trees, heaps, and graphs in other problems.

## 1. A Stack Is an Abstract Data Type, Not a Memory Layout

An **Abstract Data Type (ADT)** specifies allowed operations and observable behavior; it does not mandate a specific memory layout.

For a stack, the core operations are:

| Operation | Specification |
|---|---|
| `push(x)` | Place `x` on the **top** of the stack. |
| `pop()` | Retrieve and remove the **top** element; handle *underflow* if empty. |
| `peek()/top()` | Read the top element **without removing** it. |
| `is_empty()` | Check whether the stack holds any elements. |
| `size()` | Return the current element count; may be cached for O(1) reads. |

Example starting from an empty stack, calling `push(10)`, `push(20)`, `push(30)`:

```text
           Top
            │
            ▼
          ┌────┐
          │ 30 │  ← pop() returns 30 first
          ├────┤
          │ 20 │
          ├────┤
          │ 10 │
          └────┘
          bottom

pop() → 30, then top is 20.
```

**LIFO invariant:** if two elements `a` and `b` are pushed with `a` before `b` and neither has been removed, `b` must be removed before `a`. A stack has no standard contract for arbitrary mid-sequence insertion/deletion or indexed lookup.

### 1.1. Logical Invariants vs. Representation Invariants

We must distinguish:

- **Logical invariant:** `push`, `pop`, and `peek` obey LIFO externally.
- **Representation invariant:** internal fields and references stay mutually consistent, specific to the implementation.

Examples:

```text
Array:
    0 <= size <= capacity
    Slots [0, size) hold logical elements.
    top is slot size - 1 if size > 0.

Singly linked list:
    top_node = None when stack is empty.
    top_node.next points to the node immediately beneath top.
    Following next to None traverses the entire stack.
    If size is maintained, reachable node count equals size.
```

A program can keep valid data in memory yet violate LIFO—for example, appending to the end of an array while popping from the front. Conversely, code that passes a few test outputs may still violate internal invariants and fail later.

### 1.2. Underflow at the Bottom and Capacity Limits at the Top

**Underflow:** calling `pop` or `peek` on an empty stack. The API must define how to handle it: throw an exception, return an error status, or require callers to check `is_empty`. Never silently return `None` if `None` is also valid data, unless the contract distinguishes them clearly.

**Overflow:** trying to `push` when a fixed stack is full. A fixed-capacity stack can reject the call, return an error code, or throw an exception. A dynamically allocated stack can also fail when memory runs out; "no preset capacity limit" does not mean infinite.

## 2. Which Costs Need Comparing?

A fair comparison must specify:

- **Single-operation cost:** `push`, `pop`, `peek`, `is_empty`.
- **Sequence cost:** e.g., `n` consecutive `push` calls followed by `n` `pop` calls.
- **Worst-case:** how much work the slowest single operation can incur.
- **Amortized cost:** total cost of a valid operation sequence divided by operation count; **not** probabilistic expectation.
- **Current memory and peak memory:** element count, node count, spare slots, temporary resize buffers.
- **Runtime environment cost:** cache, allocator, garbage collector, synchronization, value vs. reference storage.

Symbols used in this lesson:

| Symbol | Meaning |
|---|---|
| `n` | Current element count or operation count in the stated context. |
| `K` | Preset maximum capacity of a fixed-size stack. |
| `capacity` | Current slot count in a dynamic-array stack's buffer. |
| `H` | Maximum stack depth during a run (*high-water mark*). |
| `S` | Data size of one element, excluding structural overhead. |

**Assumptions behind Big-O:** indexing/writing an array slot, reading/writing a reference, and checking emptiness are O(1) in the RAM model. Allocator cost is noted separately; a real allocation call is not guaranteed constant-time on every runtime.

## 3. First Representation: Fixed-Size Array Stack

When an upper bound `K` is known, you can allocate a buffer of `K` slots upfront. Two quantities are kept:

- `size`: current element count.
- `capacity = K`: total available slots.

The top sits at index `size - 1` when `size > 0`:

```text
size=3, capacity=6

           bottom         top
             │             │
             ▼             ▼
Buffer:    [ 7 | 4 | 9 | - | - | - ]
Index:       0   1   2   3   4   5

push(5):
Buffer:    [ 7 | 4 | 9 | 5 | - | - ]
size=4, top=5

pop() → 5:
Logical buffer: [ 7 | 4 | 9 | - | - | - ]
size=3, top=9
```

### 3.1. Algorithm and Invariants

```text
push(x):
    if size == capacity: report overflow
    buffer[size] = x
    size += 1

pop():
    if size == 0: report underflow
    size -= 1
    x = buffer[size]
    clear reference at vacated slot if needed
    return x

peek():
    if size == 0: report underflow
    return buffer[size - 1]
```

Since only a couple of slots and metadata fields are updated, **`push`, `pop`, `peek`, and `is_empty` are all O(1) worst-case in the structural-operation model**. There is never a bulk copy just because the stack grows by one item.

### 3.2. Python Example: Bounded-Capacity Stack

Using a pre-sized `list` of `K` slots illustrates a fixed-capacity stack. This is a **Python-level model**; it differs from a C array holding `K` values directly at fixed contiguous addresses.

```python
class FixedStack:
    def __init__(self, capacity: int):
        if capacity < 0:
            raise ValueError("capacity must be non-negative")
        self._buffer = [None] * capacity
        self._size = 0

    def push(self, value):
        if self._size == len(self._buffer):
            raise OverflowError("Stack is full")
        self._buffer[self._size] = value
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("pop from empty stack")
        self._size -= 1
        value = self._buffer[self._size]
        self._buffer[self._size] = None  # Drop reference from vacated slot.
        return value

    def peek(self):
        if self._size == 0:
            raise IndexError("peek from empty stack")
        return self._buffer[self._size - 1]

    def __len__(self):
        return self._size


stack = FixedStack(3)
stack.push("A")
stack.push("B")
assert stack.peek() == "B"
assert stack.pop() == "B"
assert stack.pop() == "A"
assert len(stack) == 0

stack.push("X")
stack.push("Y")
stack.push("Z")

try:
    stack.push("OVERFLOW")
except OverflowError:
    print("Capacity limit reached")
```

Setting the popped slot to `None` avoids retaining stale references to popped objects. `None` **can still be pushed validly**, because emptiness/fullness is tracked via `_size`, not slot contents.

### 3.3. Complexity and Trade-Offs

- **Initialization:** in Python with `[None] * K`, creating `K` slots takes O(K) time and space; array initialization in other languages may have different costs.
- **`push/pop/peek`:** O(1) structural work; no buffer reallocation during normal operations.
- **Reserved space:** O(K), even when holding only a few elements.
- **Limit:** the `(K+1)`-th `push` must fail or trigger an application-defined policy.

**When suitable:** embedded systems, parsers with strict nesting limits, pre-budgeted memory, or latency-critical paths avoiding reallocation pauses. Trade-off: you must determine bound `K` and the overflow policy from domain rules.

## 4. Second Representation: Dynamic-Array Stack

When `H` is unknown upfront, a **dynamic array** can grow capacity as needed. Place the top at the **end of the sequence**, using `append`-style `push` and end-removal `pop`.

```python
stack = []
stack.append(10)    # push(10)
stack.append(20)    # push(20)
stack.append(30)    # push(30)

print(stack[-1])    # peek() → 30
print(stack.pop())  # pop()  → 30
print(stack.pop())  # pop()  → 20
print(stack)        # [10]
```

In Python, `list` is a **dynamic array**, not a linked list. `append` at the end typically costs O(1) **amortized**; `pop()` at the end also fits stack operations. Never use `pop(0)` for this stack's `pop`: it removes the **bottom** element and shifts the rest in O(n), changing both semantics and complexity.

### 4.1. Why Can One `push` Take O(n)?

Suppose the buffer has `size=capacity=4`:

```text
Old buffer: [ A | B | C | D ]
                                 push(E)
                                    │
                                    ▼
New buffer: [ A | B | C | D | E | - | - | - ]
```

If a new buffer must be allocated and the four old elements copied, that specific `push(E)` costs O(n) where `n` is the existing count. Other `push` calls when spare slots remain simply write to `size` and increment the counter: O(1).

Therefore, never say **"every `push` on a dynamic array is O(1) worst-case"**. The accurate statement is O(1) **amortized** under an appropriate growth policy.

### 4.2. Proving O(1) Amortized Under Capacity Doubling

Start from an empty buffer and double capacity when full: `1, 2, 4, 8, ...`. To insert `n` elements, copying old data happens at capacities:

```text
1, 2, 4, 8, 16, ..., powers of 2 less than n
```

Total old slots copied are strictly less than `2n`:

\[
C(n)=1+2+4+\cdots<2n.
\]

Adding `n` writes for the new elements gives O(n) total work, so:

\[
\text{Amortized cost per push}
=\frac{O(n)}{n}=O(1).
\]

This result **does not rely on random inputs**. It follows from spacing out expansions across the operation sequence. One resize can still copy many items, yet large resizes occur sparsely enough to keep total work linear.

### 4.3. Why Is Growing by One Slot Poor Design?

If every full state adds one slot and reallocates/copies all existing elements, `n` pushes from empty move:

\[
0+1+2+\cdots+(n-1)=\frac{n(n-1)}2=\Theta(n^2)
\]

old elements. Amortized cost becomes Θ(n) per `push`, not O(1).

**Caveat:** this assumes resizing moves the buffer. A specific allocator might occasionally expand in place, yet you should not rely on an uncontracted optimization to claim O(1) amortized complexity.

### 4.4. `pop` and Buffer Shrinking Policies

Logically, end `pop` only decrements `size` and returns the last item: O(1). However, some implementations **shrink the buffer** when most capacity goes unused. If shrinking allocates and copies `n` live elements, **a single `pop` can also cost O(n)**.

An overly eager shrink policy—such as halving from `2K` to `K` as soon as `size=K`—can cause **oscillating resize/shrink thrashing** on alternating pushes and pops. Designs therefore use **hysteresis**: for instance, shrinking by half only when `size` falls to roughly one-quarter of capacity, keeping O(n) copy steps far apart.

With suitably separated growth and shrink thresholds, both `push` and `pop` can achieve **O(1) amortized**. Without knowing a container's shrink policy, do not claim worst-case bounds for every `pop`.

### 4.5. Dynamic-Array Memory

A dynamic array maintains `capacity >= size`. Under doubling growth, after `n>0` items are added from empty (without prior huge pops), capacity stays below roughly `2n`.

However, if the stack reached `H` items and then popped heavily **without shrinking**, the array may still hold an O(H) buffer even while `size` is tiny. During reallocation, both old and new buffers may coexist temporarily, raising **peak memory**.

**When suitable:** most general-purpose applications needing a flexibly growing stack with frequent top operations that can tolerate occasional slower resizes.

## 5. Third Representation: Singly Linked List Stack

A stack needs only the head of a singly linked list: `top_node` points to the topmost element; its `next` points to the element immediately beneath it.

```text
top_node
    │
    ▼
[30 | next] ───► [20 | next] ───► [10 | None]
     ▲
    top
```

### 5.1. Link Manipulation Operations

```text
push(x):
    new_node = Node(value=x, next=top_node)
    top_node = new_node
    size += 1

pop():
    if top_node == None: report underflow
    result = top_node.value
    top_node = top_node.next
    size -= 1
    return result

peek():
    if top_node == None: report underflow
    return top_node.value
```

There is never any shifting of all nodes to make room at the top. Assuming O(1) node allocation and O(1) pointer operations, **both `push` and `pop` take O(1) time structurally**, even in the worst case with respect to node count.

Distinguish that from **real-world allocation/deallocation**, which can have variable latency due to the allocator, memory manager, or garbage collector. Pointer-step Big-O alone does not guarantee constant wall-clock latency for `push`.

### 5.2. Python Implementation

```python
from dataclasses import dataclass


@dataclass(slots=True)
class Node:
    value: int
    next: "Node | None" = None


class LinkedStack:
    def __init__(self):
        self._top: Node | None = None
        self._size = 0

    def push(self, value: int) -> None:
        self._top = Node(value, self._top)
        self._size += 1

    def pop(self) -> int:
        if self._top is None:
            raise IndexError("pop from empty stack")

        old_top = self._top
        self._top = old_top.next
        self._size -= 1
        return old_top.value

    def peek(self) -> int:
        if self._top is None:
            raise IndexError("peek from empty stack")
        return self._top.value

    def __len__(self) -> int:
        return self._size


stack = LinkedStack()
stack.push(10)
stack.push(20)
stack.push(30)

assert stack.peek() == 30
assert stack.pop() == 30
assert stack.pop() == 20
assert stack.pop() == 10
assert len(stack) == 0
```

Here `Node` is a distinct Python object. After `pop`, if no external references hold `old_top`, the runtime's memory manager can reclaim it. If external code retained a reference to an old node, that node stays alive even after leaving the stack.

### 5.3. Strengths and Weaknesses

**Strengths:**

- `push/pop` never expand a contiguous buffer, avoiding bulk copies of **the entire stack** on capacity exhaustion.
- Top insertions/removals touch a constant number of references.
- No fixed upfront capacity is needed; grows until memory or app limits are reached.
- Surviving nodes do not relocate on top insertions/removals under per-node allocation.

**Weaknesses:**

- Every node needs at least a `next` reference, plus typical object headers, alignment, and allocator metadata.
- `push` normally allocates a new node; allocator/GC overhead can become significant.
- Nodes may be scattered in memory; scanning the stack suffers **pointer chasing** and more cache misses than a contiguous buffer.
- Reaching an element at depth `i` follows `next` links `i` times: O(i+1), whereas an array supports O(1) indexing. Even though deep access is **outside the standard stack ADT**, it affects algorithms that inspect full state.

**When suitable:** wide depth swings with no fixed bound, avoiding large buffer copies during `push`, managing nodes via pools, or reusing linked nodes needed elsewhere. Never pick it merely from the slogan "linked list is always O(1) while array is O(n)".

## 6. Fourth Representation: Deque and Built-In Containers

Many standard libraries provide a `deque` supporting insertion/removal at both ends. A stack simply uses the **same end** for both `push` and `pop`.

In Python:

```python
from collections import deque

stack = deque()
stack.append("A")  # push at right end.
stack.append("B")
stack.append("C")

assert stack[-1] == "C"  # peek.
assert stack.pop() == "C"
assert stack.pop() == "B"
assert list(stack) == ["A"]
```

`collections.deque` is implemented with a structure specialized for two-ended operations; **do not describe it as a singly linked list with one node per element**. Operations at both ends are designed for near-O(1) cost in typical workloads, while exact block storage, allocation, and constant factors depend on the runtime.

### 6.1. Why Not Assume Deque Is Automatically Better Than List?

Both `list.append/pop()` at the end and `deque.append/pop()` at the same end work well as stacks. They differ in:

- Reference contiguity and cache locality.
- Block allocation, spare space retention, and deallocation behavior.
- Additional API capabilities needed: deque shines when operations at both ends are needed, which a pure stack does not require.
- Practical constant factors across workloads and runtime versions.

If you only need LIFO in Python, **`list` is usually the simplest, most effective starting point**. If you also need two-ended operations per `deque`'s interface, choose `deque`. Do not generalize blindly without examining usage patterns.

**Do not confuse stacks and queues:** stacks are LIFO, queues are FIFO. Appending at one end and calling `popleft` at the other implements a **queue**, not a stack.

## 7. Fifth Representation: Persistent Immutable Stack

The representations above are **mutable**: `push` or `pop` alters an existing stack object. Sometimes we want to keep both pre- and post-operation versions—for example, undo history, backtracking, or comparing multiple execution branches.

A **persistent stack** using an **immutable** linked list creates a new version by prepending one head node while sharing the entire existing tail:

```text
version_1: top ──► [20] ──► [10] ──► None
                    ▲
                    │
version_2: top ──► [30] ───┘

Both versions share nodes [20] and [10].
```

Neither `next` nor `value` of any created node may be modified. Node immutability ensures tail sharing never alters older versions unexpectedly.

### 7.1. Immutable Python Example

```python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PersistentNode:
    value: int
    next: PersistentNode | None = None


def persistent_push(
    top: PersistentNode | None, value: int
) -> PersistentNode:
    return PersistentNode(value, top)


def persistent_pop(
    top: PersistentNode | None
) -> tuple[int, PersistentNode | None]:
    if top is None:
        raise IndexError("pop from empty stack")
    return top.value, top.next


v0 = None
v1 = persistent_push(v0, 10)
v2 = persistent_push(v1, 20)
v3 = persistent_push(v2, 30)

removed, after_pop = persistent_pop(v3)
assert removed == 30
assert after_pop is v2
assert v3.value == 30     # v3 still exists, unmodified.
assert v2.value == 20
```

Each `persistent_push` creates **one node** linked to the old `top`: O(1) time and O(1) extra space under the O(1) node-allocation model. `persistent_pop` returns a reference to the existing tail: O(1) structural work. Many versions share nodes without copying the whole stack.

**Caveat on "immutability":** `frozen=True` prevents reassigning `value/next` on `PersistentNode` per dataclass rules, yet if `value` points to a mutable object, that object's internals can still mutate. The example uses immutable integers to avoid that hazard.

### 7.2. What Are the Trade-Offs?

- Keeping `m` versions across edits can retain many nodes no longer in the latest version. Total memory depends on **distinct still-referenced nodes**, not just the depth of one current stack.
- Traversing to depth `i` remains O(i+1), with no O(1) random access.
- Using an immutable **tuple** via `old + (x,)` copies O(n) references per append, turning `n` pushes into Θ(n²). That **does not** share the O(1)-per-operation behavior of a persistent linked stack.
- In multithreaded code, immutable snapshots are easier to share, yet updating the variable holding the "current version" still requires proper synchronization/consistency; immutability alone does not solve every concurrency issue.

**When suitable:** version history, undo, backtracking, or read-heavy branching LIFO states.

## 8. Complexity Summary Table

Table assumptions:

- `n` is stack depth right before the operation; `K` is fixed stack capacity.
- **Dynamic array** grows capacity geometrically and shrinks with suitable hysteresis; many implementations retain the buffer without shrinking.
- **Linked stack** has the top node ready, and one node allocation/deallocation counts as O(1) in the abstract model; real allocator/GC latency is unguaranteed.
- **Persistent linked stack** creates/retains versions via node sharing; table excludes costs of user objects stored inside.
- **Deque** provides efficient same-end insertion/removal, such as standard `collections.deque`.

| Operation / property | Fixed array | Dynamic array | Linked stack | Deque | Persistent linked stack |
|---|---|---|---|---|---|
| Normal `push` | O(1) | O(1) amortized | O(1) link ops | O(1) under two-ended model | O(1) new version/node |
| Worst-case `push` | O(1), or report full | O(n) when resizing | O(1) node ops, allocator unguaranteed | Depends on block allocation | O(1) node ops, allocator unguaranteed |
| `pop` | O(1) | O(1) amortized; can be O(n) on shrink | O(1) link ops | O(1) under two-ended model | O(1) returns tail version |
| `peek` | O(1) | O(1) | O(1) | O(1) | O(1) if version non-empty |
| `is_empty` | O(1) | O(1) | O(1) | O(1) | O(1) |
| Build from `n` pushes | Θ(n) if `K` suffices, excl. alloc/init | Θ(n) total with good growth factor | Θ(n) under node-alloc model | Typically Θ(n) total under suitable model | Θ(n) for `n` nodes |
| Current stack space | O(K) | O(capacity), often O(H) if peak was `H` | O(n) nodes and references | O(n) plus spare block capacity | O(distinct nodes still referenced across versions) |
| Access depth `i` (beyond ADT) | O(1) by index | O(1) by index | O(i+1) | Representation-dependent; not primary goal | O(i+1) |
| Key trait | Bounded and pre-budgeted | Compact, flexible, usually good locality | No buffer copy on growth | Handy when both ends are needed | Retains history, immutable tail sharing |

O(1) table entries do not prove **wall-clock latency in seconds is bounded by a constant** on every system. Allocators, garbage collectors, and synchronization can introduce pauses absent from abstract pointer-step models.

### 8.1. A Stack with O(1) Top Operations Still Has O(n) Activities

- **Traversing or copying** the entire stack: O(n).
- **Searching for a value** without an auxiliary index: O(n).
- **Validating all elements**: O(n).
- **Freeing all `n` elements**: can take O(n) work to free each node or update references/GC.
- **Converting between representations**: normally O(n) to read and rebuild `n` elements.

Never infer from O(1) `push/pop` that every stack-related API is O(1).

## 9. Comparing Memory and CPU Cache Utilization

### 9.1. Contiguous Arrays and Locality

An array-backed stack stores elements or **reference slots** in a contiguous buffer. End `push/pop` accesses adjacent slots; scanning top-to-bottom reads indices sequentially. This typically exploits **spatial locality** and CPU caches effectively.

```text
Array buffer:
bottom                              top
 │                                    │
 ▼                                    ▼
[A][B][C][D][E][F][G][H] [spare slots...]
                                 ↑
                    push/pop mostly at the end
```

If an array stores small values directly by value, data is very compact. In Python `list`, the buffer stores contiguous references while target objects may lie scattered; cache locality does not automatically extend into object bodies.

### 9.2. Linked Stacks and Pointer Chasing

Every linked-stack node stores a `next` reference. Nodes can be allocated far apart, so traversing the stack must read the reference inside each node to discover the next node's address. That **pointer chasing** can increase cache misses.

When only doing `push/pop` at the top, a linked stack does not traverse many nodes, so full-list pointer chasing **does not** dominate every workload. Conversely, if you frequently scan or filter the whole stack, arrays can hold a clear advantage.

A **memory pool** can place many nodes in nearby blocks, reducing fragmentation and allocator overhead; even then, a linked stack still stores and follows `next`.

### 9.3. Illustrative Byte Model

Assume an 8-byte pointer machine where an integer fits directly in 8 bytes, **ignoring metadata and alignment**:

| Representation | Approximate space |
|---|---|
| Fixed array capacity `K` | `8K` bytes of slot data. |
| Dynamic array capacity `c` | `8c` bytes of slot data; `c` may exceed `n`. |
| Singly linked stack | `n × (8-byte value + 8-byte next) = 16n` bytes minimum node data in model. |
| Persistent linked stack | Same per node; total follows **distinct retained nodes** across versions, not a single stack. |

These are **not** actual sizes of Python `list`, `Node`, or Java objects. In object-managed languages, headers, GC, alignment, and allocators make nodes far larger; in reference arrays, out-of-buffer object storage also counts.

Asymptotic space may be O(n) across designs, yet constant factors and **peak memory** differ. When a dynamic array allocates a new buffer, old and new buffers temporarily coexist; when a linked stack creates many nodes, metadata and node-management overhead grow.

### 9.4. Reference Sharing and Side Effects

Two stacks can hold references to the **same mutable object**:

```python
task = {"status": "waiting"}

array_stack = [task]
another_stack = [task]

task["status"] = "done"
assert array_stack[-1]["status"] == "done"
assert another_stack[-1]["status"] == "done"
```

Although the two **containers** are distinct, the underlying object is shared. Copying a `list` or switching to a linked stack does not automatically create independent snapshots of nested objects.

If a stack stores state for undo, distinguish **storing mutable object references** from **storing immutable state or controlled copies**. Correct LIFO does not stop history entries from being mutated from elsewhere.

## 10. Choosing by Full-Lifecycle Cost

Suppose an application performs:

- `P` pushes.
- `R` pops.
- `T` peeks.
- Maximum depth `H`.

Total time can be modeled as:

\[
T_{\text{total}}
=T_{\text{init}}+\sum_{i=1}^{P}T_{\text{push},i}
+\sum_{j=1}^{R}T_{\text{pop},j}
+\sum_{k=1}^{T}T_{\text{peek},k}
+T_{\text{other}}.
\]

Here `T_other` can include traversal, copying, representation conversion, logging, synchronization, or resource cleanup. Memory must be evaluated **separately** from time.

With top-only operations and matching allocation models:

- **Fixed array:** O(P + R + T) operation time, provided `K >= H` is allocated upfront and overflow has a policy.
- **Geometrically growing dynamic array:** cumulative `push/pop/peek` cost is typically O(P + R + T), assuming sensible buffer shrinking and normal access patterns. Individual `push/pop` calls can still pause for resizes.
- **Linked stack:** O(P + R + T) link steps, though each `push` typically allocates a node and allocator/GC plus node overhead count outside the pointer model.
- **Persistent linked stack:** each update yields a new version and may keep historical nodes; memory analysis depends on live versions/nodes, not `H` alone.

**No single option wins every workload.** Differences show up in hard bounds, worst-case latency, created node counts, peak memory, history retention, and library APIs.

## 11. Concrete Selection Scenarios

### 11.1. Expression and Bracket Parsers

A bracket checker stores opening brackets encountered earlier and matches closing brackets in LIFO order. Needed stack capacity equals **maximum nesting depth**, not necessarily total text length.

For text of length `L`, a single pass takes O(L) time, with at most O(H) items on the stack (`H <= L`):

```python
def balanced_brackets(text: str) -> bool:
    pairs = {")": "(", "]": "[", "}": "{"}
    openings = set(pairs.values())
    stack = []

    for char in text:
        if char in openings:
            stack.append(char)
        elif char in pairs:
            if not stack or stack.pop() != pairs[char]:
                return False

    return not stack


assert balanced_brackets("{a[(b+c)]}") is True
assert balanced_brackets("([)]") is False
assert balanced_brackets("(()") is False
```

Here Python `list` is a clean choice leveraging end `append/pop`. If the app accepts untrusted input and must bound resources, enforce a depth cap and reject when `H` exceeds the limit.

### 11.2. Graph DFS: Explicit Stack Instead of Recursion

**Depth-first search (DFS)** can use the program's **call stack** or an explicitly managed stack.

```python
def dfs_iterative(graph: dict[str, list[str]], start: str) -> list[str]:
    visited = {start}
    stack = [start]
    result = []

    while stack:
        vertex = stack.pop()
        result.append(vertex)

        for neighbor in graph.get(vertex, []):
            if neighbor not in visited:
                visited.add(neighbor)
                stack.append(neighbor)

    return result


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}
order = dfs_iterative(graph, "A")
assert set(order) == {"A", "B", "C", "D"}
```

Under adjacency lists, this visits each vertex at most once and inspects edges when visiting vertices: **O(V + E)** time; `visited` and the stack use O(V) auxiliary space in total. Exact visitation order depends on neighbor order and push order.

**Connection to trees:** tree DFS can also use an explicit stack to avoid deep recursion limits. Still, the traversal stack does not replace the tree structure; it only tracks upcoming nodes.

**Distinguishing from queues:** replacing end `pop()` with dequeuing from a queue shifts toward breadth-first search (BFS) when enqueue/visited rules match. Choosing LIFO vs. FIFO changes traversal order and semantics.

### 11.3. Undo/Redo Applications

Each action can push an **inverse command** or **snapshot** onto an undo stack. On undo, `pop` retrieves the latest action; a second stack can hold undone actions for redo.

If a snapshot is a shared mutable object, external mutations corrupt history. When multi-branch history or immutable snapshots are required, a **persistent linked stack** is worth considering.

Remember: each version holding distinct referenced structures increases memory, especially with long histories. Capping undo steps or adding periodic checkpoints/compaction may be needed per specification.

### 11.4. Embedded or Latency-Bounded Processing

If **maximum depth `H` is known and reliable**, a fixed array with capacity `K >= H` avoids buffer resizes during operation. That aids memory budgeting and predictable latency. Define overflow handling explicitly; never silently write past the buffer.

A linked stack backed by a fixed-size node pool is another option, though the pool also has a limit requiring out-of-nodes handling. Never assert that general dynamic allocation always has strictly bounded wall-clock time.

### 11.5. Very Large Stacks with Few Deep Scans

If a stack only performs `push/pop` at the top and can grow large, dynamic arrays typically offer low per-element overhead, good locality, and simple APIs. Linked stacks avoid copying the full buffer on growth while paying node and allocator costs; measure total work and RAM under realistic loads.

If data once peaked at `H` and then shrank drastically, check the dynamic array's capacity-retention policy; live RAM may reflect peak depth rather than current depth.

### 11.6. When Operations Outside LIFO Are Needed

If the app frequently **accesses middle items, searches by key, or removes arbitrary elements**, a pure stack may not be the right ADT.

- Need lookup by ID: consider a **hash table** as an auxiliary index.
- Need the **highest-priority** item instead of the newest: use a **heap/priority queue**.
- Need arrival-order insertion at back and removal at front: use a **queue**, typically a deque or ring buffer.
- Need sorted key order and range queries: consider a **balanced search tree** or sorted array.
- Need edges/relations between items: a **graph** is the underlying data model; a stack is merely an auxiliary traversal tool.

Select the structure for the **required operation interface**, instead of forcing a stack to serve non-LIFO queries.

## 12. Representation Decision Checklist

Before picking, ask:

1. **Do you need LIFO only, or indexed/keyed access too?** If LIFO only, a simple stack usually suffices.
2. **Is `H` known reliably?** If a trustworthy bound exists, consider a fixed array.
3. **Is worst-case `push` latency constrained?** If sudden O(n) copies are unacceptable, do not rely on unrestrained dynamic resizing.
4. **Can you afford per-node allocation overhead?** Linked stacks avoid buffer copies yet incur node/allocator overhead.
5. **Is the whole stack scanned often?** Contiguous arrays typically exploit cache better.
6. **Are undo, branching, or snapshots required?** Tail-sharing persistent stacks may fit; account for all live versions.
7. **Is peak memory tightly constrained?** Weigh spare capacity, resize copies, node overhead, and unshrunk capacity after heavy `pop`.
8. **What containers does the language/library provide?** In Python, `list` usually fits LIFO stacks; `deque` helps when two-ended access is needed.
9. **Is there concurrent access?** Choose proper synchronization/ownership; ordinary stacks do not make multi-step concurrent operations atomic.
10. **What do real benchmarks show?** Test with representative depth and `push/pop` distributions instead of guessing from an O(1) label.

## 13. Misconceptions That Cause Bugs

- **"A stack must be a linked list."** False. A stack is a LIFO ADT implementable in many ways.
- **"An array stack has O(n) `push`."** Not when spare slots exist. Geometrically growing dynamic arrays have O(1) amortized `push`; O(n) happens only on resizes.
- **"A linked-list stack is always faster than an array."** Not necessarily. Node allocation, cache misses, and pointer overhead can make linked stacks slower on many workloads.
- **"Dynamic arrays have unlimited memory."** False. Every buffer is bounded by resources and allocation policies.
- **"A linked stack can never fail due to being full."** False. Even without fixed capacity, it can run out of memory or exhaust a node pool.
- **"`pop(0)` and `pop()` both implement a stack equally."** False. `pop(0)` takes from the front of a list and can cost O(n), whereas `pop()` takes from the end.
- **"O(1) amortized means no slow operations."** False. An individual growth or shrink step can cost O(n).
- **"A fixed array uses only as many slots as currently occupied."** False. It reserves O(K) space upfront even when `size` is much smaller.
- **"Deleting the top node immediately returns RAM to the OS."** Not always; it depends on the allocator, GC, and remaining references.
- **"Copying a stack container creates a deep snapshot."** No. Mutable objects stored by reference remain shared.
- **"A persistent stack makes a full copy on every `push`."** Not with tail-sharing immutable linked nodes. Concatenating flat tuples, however, does copy.
- **"Iterative stack DFS always visits in the exact same order as recursive DFS."** Not guaranteed if neighbor push/read order differs; complexity and reachable vertex set can still match.

## 14. Self-Check

**Question 1.** Is a stack a specific memory structure or an ADT?

**Answer:** A stack is an **ADT** specifying LIFO behavior. It can be implemented with a fixed array, dynamic array, linked list, or other suitable container.

**Question 2.** A fixed-array stack with capacity `K=5` currently holds three elements. What does pushing the fourth element cost, and is reallocation needed?

**Answer:** O(1) structural operations; two spare slots already exist in the buffer, so no reallocation is needed.

**Question 3.** Why does a doubling dynamic-array stack have O(1) amortized `push` yet occasional O(n) calls?

**Answer:** When full, it must allocate a larger buffer and copy O(n) existing items. Doubling milestones 1, 2, 4, 8, ... keep total copies across `n` pushes to O(n), giving O(1) amortized.

**Question 4.** If a dynamic-array stack grows capacity by exactly one slot and copies all old items on every resize, what is the total cost of `n` pushes?

**Answer:** `0 + 1 + \dots + (n-1) = n(n-1)/2 = Θ(n²)` copies; O(1) amortized no longer holds under that model.

**Question 5.** Does `push` on a linked stack need to traverse from `top` to the bottom?

**Answer:** No. Creating a new node with `next` pointing to old `top` and updating `top` takes O(1) pointer work, assuming O(1) node allocation.

**Question 6.** Why can a linked stack use more memory than an array when storing `n` small integers?

**Answer:** Each node must store `next`, plus typical headers, padding, and allocator metadata. Arrays store slots contiguously, though dynamic arrays can hold spare capacity.

**Question 7.** In Python, which operation fits a LIFO stack backed by `list`: `pop()` or `pop(0)`?

**Answer:** `pop()`, paired with `append` to operate at the same end (the end of the list). `pop(0)` removes the bottom when appending at the end and can shift O(n) elements.

**Question 8.** When an app must retain every prior version of a stack for backtracking, which representation is worth considering?

**Answer:** A persistent stack using tail-sharing immutable nodes; each `push` creates one node and each `pop` returns a reference to the old tail. Account for memory across all retained versions.

**Question 9.** A dynamic array once held 100,000 elements and now holds 10. Is current memory usage guaranteed to be O(10)?

**Answer:** No. If the buffer does not shrink on `pop`, capacity can still reflect the earlier peak; retained memory can be O(H) with `H=100,000`. Know the container's shrink policy.

**Question 10.** A system cannot tolerate `push` latency spikes from reallocation and has a verified maximum depth. Which representations should be considered?

**Answer:** A fixed array with sufficient capacity or a pre-allocated node pool; both need overflow/exhaustion specs and real latency measurements.

**Question 11.** Why doesn't O(1) `push/pop` imply every operation on a stack is O(1)?

**Answer:** Traversing, searching for a value, copying the whole stack, or freeing `n` nodes can take O(n). Complexity applies to specific operations.

**Question 12.** When should you not use a stack to choose the next item?

**Answer:** When the rule is not LIFO: FIFO needs a queue; highest priority needs a heap/priority queue; key lookup needs a hash table or tree as needed. A stack fits only when the newest item is genuinely the next one to process.

## Takeaways

- **A stack is a LIFO ADT; representation choice does not change the `push/pop/peek` contract.** However, it determines memory cost, allocations, locality, and worst-case latency.
- **Fixed arrays** offer O(1) top operations in the model, O(K) pre-reserved space, and explicit overflow bounds.
- **Dynamic arrays** are a sensible default when flexible growth is needed: O(1) amortized `push/pop` under good capacity policies, with occasional O(n) resizes.
- **Linked stacks** touch only a few links per `push/pop` and avoid full-buffer copies on growth, trading per-node overhead, allocator costs, and cache locality.
- **Deques** are convenient library containers; **persistent linked stacks** retain old versions via immutable node sharing.
- **Choose by specification and workload**: peak depth, RAM limits, worst-case latency, reference stability, access patterns, snapshot needs, and non-LIFO operations. Evaluate both **time** and **space**, rather than merely writing "O(1)" in a table.
