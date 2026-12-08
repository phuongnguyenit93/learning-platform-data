# Preconditions, Postconditions, and Representation Invariants

> **Chapter: Specifications and Costs**  
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A correct data structure does not merely return the expected result in a few test runs. It must also preserve a valid state after **every permitted operation**. To express and verify this, we use three concepts: **precondition**, **postcondition**, and **representation invariant**.

This is the shared foundation when building arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. It helps answer two distinct questions: "Is this operation correct?" and "Under the chosen representation, how much time and memory does this operation take?"

## 1. Three layers of commitment for an operation

Suppose a queue has fixed capacity `C` and the operation `enqueue(x)` appends element `x` to the back of the queue.

| Concept | Question to answer | Example with `enqueue(x)` |
|---|---|---|
| **Precondition** `P` | What must hold **before** the call for the operation to succeed under the contract? | Queue is not full: `size < C`. |
| **Postcondition** `Q` | If the operation completes successfully, what must hold **after** the call? | New element sequence equals old sequence appended with `[x]`; existing elements keep their order. |
| **Representation invariant** `RI` | Which internal states are considered **valid** at operation boundaries? | `C > 0`, `0 ≤ head < C`, `0 ≤ size ≤ C`. |

An operation must also respect parts of the state that it **must not modify** (*frame condition*). For instance, `enqueue` must not accidentally change capacity or the order of existing elements.

The three concepts are related but do not replace one another:

- **The caller** is responsible for meeting published preconditions, or handling error results if the API allows calling in that state.
- **The implementer** is responsible for ensuring postconditions on success and preserving the representation invariant.
- **The representation invariant** is a property of internal storage, not an arbitrary restriction placed on users. An empty queue must still be a valid state.

### 1.1. Formal specification with Hoare triples

In Hoare notation, `{P} operation {Q}` states: if `P` holds initially and the operation terminates normally, then `Q` must hold upon completion. This describes *partial correctness*; proving *total correctness* also requires proving that the operation terminates.

Let `s` be the before-state, `s'` the after-state, and `A(s)` the queue's sequence of elements as viewed from the public interface. Then:

```text
{ RI(s) ∧ |A(s)| < C }
    enqueue(x)
{ RI(s') ∧ A(s') = A(s) ++ [x] ∧ capacity(s') = capacity(s) }

{ RI(s) ∧ |A(s)| > 0 }
    r = dequeue()
{ RI(s') ∧ r = first(A(s)) ∧ A(s') = rest(A(s)) }
```

Here `++` denotes sequence concatenation; `first` returns the first element and `rest` returns the remainder after removing the first element. These statements describe **observable behavior**, without imposing an array or linked-list implementation.

## 2. Preconditions: defining the valid call domain

Preconditions may involve parameters, the current state, or both.

| Structure / operation | Precondition for success | If violated |
|---|---|---|
| Array `get(i)` | `0 ≤ i < length` | Signal an index error instead of reading out of bounds. |
| Stack `pop()` | `size > 0` | Signal empty stack. |
| Bounded queue `enqueue(x)` | `size < capacity` | Signal queue full, or follow API capacity-growth policy. |
| Hash table `remove(key)` | If API only allows removing existing keys: `contains(key)` | May report not found; many APIs define removing an absent key as valid. |
| Heap `extract_min()` | `size > 0` | Signal empty heap. |
| Graph `add_edge(u, v)` | `u`, `v` are valid vertices if API does not auto-create vertices | Reject edges referencing nonexistent vertices. |

Preconditions must follow the **specific API's contract**, not be guessed mechanically from operation names. For example, a hash table might define `remove(k)` to return `false` when the key is absent. In that case, "key must exist" is **no longer** a precondition; instead, the postcondition describes both outcomes.

Similarly, there are two common ways to design `pop` on an empty stack:

1. **Contract with precondition:** require `size > 0`; the caller must ensure this condition.
2. **Contract with error branch:** allow calling in any valid state; if empty, throw an exception or return an outcome representing "no element," while specifying that the state remains unchanged.

In both designs, the empty stack state still satisfies the representation invariant. Error handling belongs to the operation's contract; it does not turn a normal data state into a corrupted internal state.

## 3. Postconditions: describing observable changes

A good postcondition specifies **return value**, **new contents**, **ordering**, **size**, and what **must remain unchanged**. For an abstract stack containing `[a, b]` where `b` is the top:

```text
Before: stack = [a, b]
push(c) succeeds  →  stack = [a, b, c]
pop() returns c   →  stack = [a, b]
```

Writing only "`push` increases `size` by 1" is **insufficient**: an implementation could increment size while losing `a`, swapping `a` and `b`, or inserting `c` in the wrong place. The postcondition must constrain the abstract sequence, for instance:

```text
push(x):   S_after = S_before ++ [x]
pop():     result = last(S_before)
           S_after = S_before without the last element
```

To clearly express "before" and "after," one can write `old_size`, `old_items` in the specification or use `s`, `s'` as above. These are values in the **reasoning model**, not necessarily copies created at runtime.

If an operation can fail, the specification should state the **postcondition of the error branch**. For a bounded `enqueue`, a consistent choice is "if full, raise `OverflowError` and leave the queue unchanged." Never assume every structure shares the same error convention.

## 4. Representation invariants: keeping internal memory meaningful

An abstract data type (*ADT*) describes values and operations from the user's perspective. A **representation** chooses concrete internal fields to store those values. The representation invariant is a predicate `RI(s)` defining which internal states are valid.

For instance, a queue stored in a circular array has three fields:

```text
data : array of C slots
head : index of the front element
size : current number of elements
```

We can define:

```text
RI(s):
    C = len(data) > 0
    0 ≤ head < C
    0 ≤ size ≤ C

A(s) = [ data[(head + i) mod C] for i = 0, 1, ..., size - 1 ]
```

`A` is the **abstraction function**: it maps `data`, `head`, and `size` to the queue sequence seen by the user. For example, with `C = 4`, `head = 3`, `size = 3`, the queue is read at slots `3, 0, 1` in order.

```text
Array index:    0    1    2    3
data:          [B]  [C]  [ ]  [A]
head = 3 → slot holding [A]

A(s) = [A, B, C]        size = 3
Next write position = (head + size) mod C = 2
```

A state with `size = 5` when `C = 4` violates `RI`, even though the array still exists in memory. Omitting the modulo when computing the next write position can also cause out-of-bounds access. Together, `RI` and `A` turn such bugs into concrete verification and proof obligations.

### 4.1. Invariants are not preconditions

For a queue, `0 ≤ size ≤ C` is an invariant: it holds even when empty or full. `size > 0` is only the success precondition of `dequeue`, while `size < C` is the success precondition of `enqueue`. We should not put `size > 0` into `RI`, because then a constructor creating an empty queue would be deemed invalid.

`RI` also differs from a **loop invariant**. A loop invariant is maintained before and after each iteration of an algorithm; a representation invariant describes valid object states at times when its interface may be observed. A method may temporarily update several fields in sequence such that `RI` does not hold mid-method, provided it restores `RI` before returning control or exposing state. If callbacks, exceptions, or concurrent threads can observe state, these boundaries must be designed even more carefully.

## 5. Complete example: bounded queue using a circular array

We pick a fixed-capacity queue to separate correctness from resizing costs. The public interface consists of `enqueue`, `dequeue`, and `len`; when full or empty, methods raise an exception and leave the queue intact.

```python
from typing import Generic, TypeVar, cast

T = TypeVar("T")


class RingQueue(Generic[T]):
    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")

        self._data: list[T | None] = [None] * capacity
        self._head = 0
        self._size = 0
        self._check_rep()

    def _check_rep(self) -> None:
        """Check structural invariants during development."""
        capacity = len(self._data)
        assert capacity > 0
        assert 0 <= self._head < capacity
        assert 0 <= self._size <= capacity

    def __len__(self) -> int:
        return self._size

    def enqueue(self, value: T) -> None:
        capacity = len(self._data)
        if self._size == capacity:
            raise OverflowError("queue is full")

        tail = (self._head + self._size) % capacity
        self._data[tail] = value
        self._size += 1
        self._check_rep()

    def dequeue(self) -> T:
        if self._size == 0:
            raise IndexError("queue is empty")

        value = self._data[self._head]
        self._data[self._head] = None  # drop reference to the removed element
        self._head = (self._head + 1) % len(self._data)
        self._size -= 1
        self._check_rep()
        return cast(T, value)
```

`cast(T, value)` here only serves the static type checker. That the dequeued element is genuinely a previously enqueued item is guaranteed by operation logic and testing, not by `cast`. The queue can still store `None` itself as a value: `size`, rather than a `None` slot, determines which slots belong to the valid element sequence.

### 5.1. Tracing a sequence of operations

With `C = 3`, starting from an empty queue:

| Operation | `head` | `size` | Abstract queue `A(s)` |
|---|---:|---:|---|
| Initialize | 0 | 0 | `[]` |
| `enqueue("A")` | 0 | 1 | `[A]` |
| `enqueue("B")` | 0 | 2 | `[A, B]` |
| `dequeue()` returns `A` | 1 | 1 | `[B]` |
| `enqueue("C")` | 1 | 2 | `[B, C]` |
| `enqueue("D")` | 1 | 3 | `[B, C, D]` |
| `dequeue()` returns `B` | 2 | 2 | `[C, D]` |

When inserting `D`, the write index is `(head + size) mod C = (1 + 2) mod 3 = 0`. Even though the index wraps back to the beginning of the array, FIFO order is preserved.

### 5.2. Invariant preservation argument

To prove a data structure always remains valid, two inductive steps are typically used:

**Base case — constructor:** `capacity > 0`, `len(data) = capacity`, `head = 0`, `size = 0`. Thus `RI` holds and `A(s) = []`.

**Inductive step — each public operation:** assume `RI` holds before the call.

- For `enqueue`, the success condition `size < C` ensures `tail = (head + size) mod C` lies in `[0, C-1]` and outside the `size` slots currently holding logical elements. Writing `value` at `tail` and incrementing `size` yields `A(s') = A(s) ++ [value]`. Because `size + 1 ≤ C` and `head` is unchanged, `RI` still holds.
- For `dequeue`, the success condition `size > 0` ensures slot `head` holds the front element. After reading that slot, advancing `head` by one modulo `C` and decrementing `size` keeps the remaining logical slots in order. Since `0 ≤ size - 1 < C` and the new `head` remains in `[0, C-1]`, `RI` is preserved.
- When full or empty, error checks happen **before modifying internal fields**, so exception branches also leave the state valid as before.

This is why "check boundaries first, update fields after" matters. A bug like computing `tail = head + size` without `% capacity` may only surface once the queue wraps around; testing only enqueue-then-dequeue without wrapping is insufficient.

### 5.3. Time and memory costs

| Operation | Time | Auxiliary space of operation | Reason |
|---|---|---|---|
| `RingQueue(capacity)` | `O(C)` | `O(C)` for backing array | Initializes `C` slots. |
| `enqueue` | `O(1)` | `O(1)` | Computes index, writes one slot, increments one variable. |
| `dequeue` | `O(1)` | `O(1)` | Reads/clears one slot, advances index, decrements one variable. |
| `len` | `O(1)` | `O(1)` | Returns `_size` field. |

These upper bounds assume array indexing takes constant time and `_check_rep` only inspects a few fields as shown. If `_check_rep` were turned into an `O(C)` scan over the whole array called after **every** operation, the actual runtime cost of `enqueue`/`dequeue` with checks enabled would become `O(C)`. Python's `assert` can also be stripped in optimized mode (`-O`), so it must not replace mandatory API parameter checks.

## 6. Characteristic invariants of other data structures

There is no single universal invariant set for every representation. Conditions must stem from the **meaning** of the structure and the actual fields implemented.

| Structure | Example representation invariants | Operations that must preserve them |
|---|---|---|
| **Dynamic array** | `0 ≤ size ≤ capacity`, storage has at least `capacity` slots; logical elements occupy positions `0..size-1`. | `append`, `insert`, `remove`, capacity expansion. |
| **Singly linked list** | If empty then `head = null`; nodes reachable from `head` form no cycle; `size` equals reachable node count. If `tail` is stored, it must be the last node. | Insert/remove node, link or unlink. |
| **Stack** | Array-backed stack: `0 ≤ top ≤ capacity` if `top` is element count; abstract top corresponds to the last element in the active region. | `push`, `pop`. |
| **Queue** | Circular array: bounds on `head`, `size`, and modulo indexing as in the example above. | `enqueue`, `dequeue`. |
| **Hash table** | Each logical key is represented once; entries reside in buckets consistent with hash function and collision policy; `size` matches active entries. | `put`, `get`, `remove`, `rehash`. |
| **Binary Search Tree (BST)** | Acyclic; every node has valid subtrees; keys in left/right subtrees obey the ordering rule and chosen duplicate-key policy. | `insert`, `delete`, rotations during balancing. |
| **Binary heap** | Nearly complete binary tree when represented as an array; for min-heap, parent key `≤` children keys. | `insert`, `extract_min`, `heapify`. |
| **Graph** | Every edge references valid vertices; if representing an undirected graph with adjacency lists, adjacency between `u` and `v` is symmetric under the chosen storage policy. | Add/remove vertex, add/remove edge. |

**Distinguishing correctness invariants from performance conditions:** A hash table's load factor `size / capacity` is vital for maintaining performance, yet a threshold like "does not exceed 0.75" is an invariant only of a **specific implementation policy** if the code commits to auto-resizing above that threshold. A hash table with a high load factor can still store every key accurately, just with slower lookups. Likewise, a BST with valid ordering need not be balanced: on a skewed tree, search can take `O(n)` instead of `O(log n)`.

**Do not impose properties outside the contract:** A general graph is not forced to be connected or undirected, and may allow or forbid self-loops and parallel edges. Such rules become invariants only when the chosen graph variant commits to them.

## 7. A workflow for specifying and verifying correctness

When building a new data structure, proceed in the following order:

1. **Define the ADT:** which values do users observe, which operations exist, and does order matter? For example, a queue is a sequence with back-in, front-out rules.
2. **Choose a representation:** contiguous array, circular array, linked nodes, hash buckets, heap array, or adjacency lists. Document each internal field and its meaning.
3. **Write `RI` and abstraction function `A`:** which states are valid, and which ADT value does a state represent? Ensure constructors produce a valid state.
4. **Write contracts for each operation:** preconditions, success postconditions, return value, frame conditions, and error branches if any.
5. **Prove preservation:** assume `RI` before each operation and analyze every branch to show `RI` and the postcondition hold afterward. For internal loops, add loop invariants as needed.
6. **Evaluate costs:** count array accesses, pointer traversals, comparisons, allocations, and elements scanned. If a complexity bound requires extra assumptions (such as a balanced tree), record them explicitly.
7. **Model-based testing:** compare outputs against a simple trusted model, especially across interleaved operation sequences and boundary cases.

Short test example for `RingQueue`:

```python
q = RingQueue[str](3)
q.enqueue("A")
q.enqueue("B")
assert q.dequeue() == "A"
q.enqueue("C")
q.enqueue("D")  # writes into index 0 after wrapping around
assert [q.dequeue(), q.dequeue(), q.dequeue()] == ["B", "C", "D"]
assert len(q) == 0

try:
    q.dequeue()
except IndexError:
    assert len(q) == 0  # error branch leaves state unchanged
else:
    raise AssertionError("dequeue must signal an error when empty")
```

For longer tests, `collections.deque` can serve as a reference model: execute the same randomly generated sequence of enqueues/dequeues on both structures, then compare returned elements and observable sequences. Capacity-full behavior must be tested separately because the reference model may not enforce the same capacity cap as the implementation under test.

Testing reveals bugs, but does not by itself prove correctness for **all** inputs. Inductive reasoning over constructors and operations is an essential complement, particularly for pointer-heavy structures such as trees or doubly linked lists.

## 8. Common misconceptions

| Misconception | Accurate understanding and correction |
|---|---|
| "`size > 0` is a stack invariant." | An empty stack is valid; `size > 0` is a precondition for `pop` to return an element. |
| "After `insert`, `size` increasing by 1 is enough." | Must also verify the value is inserted at the right place, existing data is preserved per contract, and `RI` still holds. |
| "Invariants must hold after every single line of code." | Normally they must hold at observable boundaries; intermediate states may be temporarily invalid if safely hidden and restored before returning. |
| "A BST always searches in `O(log n)`." | The ordering invariant does not imply balance; balance invariants or input distribution assumptions are needed. |
| "Checking `assert RI` is enough to guarantee correctness." | A structural invariant can miss ordering or value bugs; postconditions and ADT behavioral tests are still needed. |
| "Adding `RI` checks at the end of a method doesn't change complexity." | If a check traverses the entire structure after every operation, the check itself can dominate execution cost. |

## 9. Practice exercises

**Exercise 1 — Bounded array stack.** A stack stores `data` with `C` slots and `size` elements, with the top element at `data[size - 1]`. Write `RI`, preconditions, and postconditions for `push(x)` and `pop()`; specify full/empty branches clearly.

**Answer hint:** `C > 0`, `0 ≤ size ≤ C`; abstract value `S = data[0:size]`. `push(x)` succeeds if `size < C`, postcondition `S' = S ++ [x]`; `pop()` succeeds if `size > 0`, returning the last element of `S` and leaving `S'` as `S` without its last element. Error branches should clearly state whether state stays unchanged.

**Exercise 2 — Linked list.** A singly linked list has `head`, `tail`, `size`. If removing the last node forgets to set `tail = null` when `size` reaches 0, which invariant is violated? Why wouldn't checking `size ≥ 0` catch it?

**Answer hint:** the empty state must have `head = tail = null`; `tail` must also point to the actual last node when non-empty. `size ≥ 0` places no constraint on links, so it is too weak.

**Exercise 3 — Hash table.** A hash table uses chaining. When increasing bucket count from `m` to `2m`, why can't we just allocate a larger bucket array and keep the old bucket indices?

**Answer hint:** a key's logical bucket typically depends on `hash(key) mod m`; changing `m` can change a key's bucket. `rehash` must redistribute entries so the invariant "every key resides in the bucket corresponding to the current table size" continues to hold. A single `rehash` typically costs `O(n)` for `n` entries.

**Exercise 4 — Invariants and complexity.** A min-heap satisfies the parent-not-greater-than-child rule, but is stored in a binary tree of arbitrary shape. Is there enough basis to conclude `extract_min` takes `O(log n)`?

**Answer hint:** not enough. The nearly complete shape property (or an equivalent height bound) is needed so the adjustment path from root to leaf has length `O(log n)`.

---

**Takeaway:** Preconditions define when an operation may be called successfully, postconditions define the results that must be achieved, and representation invariants define valid internal states. Writing all three clearly, together with the abstraction function and representation assumptions, enables both operation verification and well-grounded cost analysis.
