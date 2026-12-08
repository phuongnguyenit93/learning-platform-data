# Contiguous Storage and Linked-Node Storage

> **Chapter:** Memory and Representation  
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A data structure can provide the same set of operations while being organized in memory in very different ways. For example, a sequence `[A, B, C]` can reside in three consecutive slots of a memory region, or be represented by three separate nodes connected via references. The user still sees the same order `A → B → C`, but access, insertion, deletion costs, and memory usage can differ significantly.

This lesson builds the foundation for choosing representations for **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**. The focus is on the relationship between data placement in memory, how elements are located, representation invariants, execution time, and auxiliary memory.

## 1. Distinguishing Abstract Data from Representation

An **abstract data type** (*abstract data type*, ADT) describes the observable values and permitted operations. **In-memory representation** determines how those values are stored using memory slots, indices, nodes, and references.

For instance, a queue is specified by two core operations:

- `enqueue(x)`: appends `x` to the end.
- `dequeue()`: retrieves and removes the element at the front.

A queue can be implemented using a **circular array** or a **linked list with head and tail pointers**. Both must maintain FIFO (*first in, first out*) order; there is no requirement that a queue must use a specific storage layout.

Distinguishing the following three levels avoids much confusion:

| Level | Description | Example |
|---|---|---|
| **ADT / Behavior** | Which element is returned, which operations are supported. | A queue returns the earliest added element. |
| **Logical Representation** | The fields and relationships constituting the structure. | `head`, `tail`, `size`; or an array `data` with a head index. |
| **Physical Layout** | Where the actual memory slots or objects reside; whether they are contiguous. | A sequence of contiguous slots, or node objects placed by an allocator at various locations. |

In the context of this lesson, “**contiguous storage**” (*contiguous storage*) refers to a region of slots whose positions are adjacent according to the representation under consideration. “**Linked-node storage**” (*linked-node storage*) refers to elements containing linking information to other nodes. **A linked list does not necessarily have nodes located far apart in memory addresses**, and a contiguous array of references does not imply that all referenced objects also reside contiguously.

## 2. How Does Contiguous Storage Work?

### 2.1. Locating Elements via Address Calculation

Suppose an array of a data type has a fixed size of `w` bytes per element, starting at address `base`. The element at index `i` (0-based) has the position:

```text
address(A[i]) = base + i × w
```

An illustrative example with `base = 1000` and `w = 4 byte`:

```text
Index:        0         1         2         3
Value:      [10]      [20]      [30]      [40]
Address:    1000      1004      1008      1012
             └──────── adjacent slots ─────────┘

A[2] is located at address 1000 + 2 × 4 = 1008
```

This formula explains why **indexed access** on a truly contiguous array is considered `O(1)`: there is no need to traverse preceding elements to find `A[i]`. It also allows the CPU to prefetch (*prefetch*) and use the cache effectively during sequential traversal, because elements are close together in memory addresses.

The `O(1)` conclusion assumes basic memory access has constant cost in the analysis model. Actual execution time is still affected by cache behavior, element size, memory contention, and hardware architecture.

### 2.2. Fixed-Size Arrays and Dynamic Arrays

A **fixed-size array** has `capacity = C` pre-allocated slots. Valid indices are typically `0 ≤ i < C`. If only the first `n` slots are used, we must distinguish:

- `size = n`: the number of logical elements currently in use.
- `capacity = C`: the number of slots currently available without reallocating the buffer.
- Fundamental invariant: `0 ≤ size ≤ capacity`.

A **dynamic array** (*dynamic array*) maintains a contiguous buffer but automatically expands when `size == capacity`. A typical policy is to allocate a new capacity roughly double the old one and then **copy/move** the elements or references to the new buffer:

```text
Before append(D):
size = 3, capacity = 3
[ A | B | C ]

After expansion is needed (e.g., new capacity = 6):
size = 4, capacity = 6
[ A | B | C | D | _ | _ ]
      ↑ the new buffer may reside at a different address
```

When space remains, appending at the end only requires writing one element and incrementing `size`: `O(1)`. When expansion is needed, `n` existing elements must be processed: **that specific append** can take `O(n)`.

If capacity grows exponentially (such as doubling), `n` appends starting from an empty array only incur a total of `O(n)` element copies across all expansions. Therefore, `append` has an **amortized** (*amortized*) cost of `O(1)` per insertion, even though not every single call is `O(1)` in the worst case.

> **Note:** A dynamic array may change its buffer address upon expansion; code holding raw pointers into slots of the old buffer must pay special attention to pointer validity. In memory-managed languages, physical object movement also depends on the runtime, though it does not alter the logical order of the array.

### 2.3. Inserting and Deleting in the Middle of an Array

Suppose we have `[A, B, C, D]` and want to insert `X` before `C`:

```text
Before: [ A | B | C | D | _ ]
                    └── shift C, D to the right
After:  [ A | B | X | C | D ]
```

Even with spare `capacity`, elements from the insertion point to the end must still be shifted to preserve order. Inserting or deleting at the front or middle of an array is typically `O(n)`, while deleting at the end is `O(1)` if no expensive auxiliary operation is required.

Having `O(1)` indexed access **does not imply** `O(1)` insertion or deletion at that index: finding the position and rearranging the buffer contents are two separate tasks.

## 3. How Does Linked-Node Storage Work?

### 3.1. Nodes Containing Data and Links

A singly linked list (*singly linked list*) typically has:

```text
head
 ↓
[ A | next ] ───▶ [ B | next ] ───▶ [ C | null ]
    0x8000            0x1A40            0xB200
```

The mock addresses in the diagram intentionally do not increase uniformly. Each node holds a value and a reference to the next node; `head` points to the first node. To reach the element at index `i`, we must follow `next` from `head` across at most `i` links:

```text
node = head
for _ in range(i):
    node = node.next
return node.value
```

Therefore, retrieving the `i`-th element takes `O(i + 1)`, and `O(n)` in the worst case. No `base + i × w` calculation applies directly across all nodes when they are scattered in memory.

A doubly linked list (*doubly linked list*) adds a `prev` link to traverse backward and delete a known node in `O(1)`, at the cost of an extra reference per node and more links to update.

### 3.2. Insertion and Deletion by Relinking

Suppose we already have a **reference to node B** and want to insert `X` after B:

```text
Before: A ──▶ B ──▶ C
After:  A ──▶ B ──▶ X ──▶ C
```

In a singly linked list:

```text
x.next = b.next
b.next = x
```

Once `b` is identified and node `x` is ready, only a constant number of links need to be updated: **`O(1)`**, assuming node allocation has constant cost. If the input is only an index `k` or a value to search for, the traversal time to reach the preceding node must be included: the total may still be **`O(n)`**.

To delete the element immediately after B, the basic operation is `b.next = b.next.next`; however, one must handle the case where `b.next` does not exist, update `tail` if the last node is deleted, and free or drop references to the removed node according to the memory management model.

**The exact precondition for `O(1)` deletion is crucial:** in a singly linked list, knowing only the node to delete is not always sufficient; one usually needs the **preceding node**. With a doubly linked list, a known node can be unlinked directly using `prev`/`next` if the operation is permitted.

### 3.3. Head, Tail, and Link Invariants

A singly linked list may additionally store `tail` and `size` to support fast appending. Typical invariants are:

```text
size >= 0

size == 0  =>  head == null and tail == null
size > 0   =>  head != null and tail != null
                tail.next == null

Following next from head to null:
    encounters exactly size nodes, with no cycles
    the last node is tail
```

If only `head` is stored, appending requires finding the last node: `O(n)`. With a valid `tail`, appending is `O(1)`. However, in a **singly linked list**, even with `tail`, deleting the last element still typically takes `O(n)`, because we must find the node immediately preceding `tail`. One should not infer a single uniform cost for all operations merely from the term “linked list”.

## 4. Comparing Operation Costs

The following table compares an **order-maintaining dynamic array** and a **singly linked list with `head`, `tail`, and `size`**. `n` is the current number of elements; linked-list update costs assume the required reference is already available.

| Operation | Dynamic Array | Singly Linked List | Conditions and Rationale |
|---|---|---|---|
| Access element at index `i` | `O(1)` | `O(n)` worst case | Array computes position directly; list must follow `next`. |
| Traverse all `n` elements | `O(n)` | `O(n)` | Same number of elements read, but different cache behavior. |
| Search value in unsorted sequence | `O(n)` | `O(n)` | Worst case must inspect every element. |
| Insert at front | `O(n)` | `O(1)` | Array must shift elements; list updates `head`. |
| Append at end | `O(1)` amortized, `O(n)` on expansion | `O(1)` | List has `tail`; array may need to reallocate buffer. |
| Insert **after a known position** | `O(n)` worst case | `O(1)` | Array shifts tail; list updates links. |
| Insert at **index `k`** | `O(n)` worst case | `O(n)` worst case | List must also find the node before `k`. |
| Delete at front | `O(n)` | `O(1)` | Array shifts left; list advances `head`. |
| Delete at end | `O(1)` when not shrinking buffer | `O(n)` worst case | Singly list must find the node before `tail`. |
| Delete **after a known node** | `O(n)` worst case | `O(1)` | Can bypass the next node in the list. |
| Memory to store `n` elements | `O(n)` overall; may have `capacity - n` unused slots | `O(n)` overall; adds `next` field/metadata per node | Memory constant factors can differ widely. |

**How to read the table:** Two operations both rated `O(n)` can still differ substantially in actual runtime. A complexity table by itself does not describe memory locality, fragmentation, or allocation overhead. Likewise, the fact that a linked list inserts after a known node in `O(1)` does not mean “inserting at an arbitrary position” is always `O(1)`.

If using a **doubly linked list** and already holding the node to delete, unlinking the node can be `O(1)`; if the node must first be located by key or index, the total operation may still be `O(n)`.

## 5. Practical Performance: Cache, Allocation, and Memory Overhead

### 5.1. Memory Locality (*Locality*)

CPU caches typically transfer data in **cache lines**, not necessarily fetching just a single element each time. When elements are stored contiguously:

- Sequential reads can utilize multiple elements within the same cache line.
- Hardware prefetchers can predict sequential access patterns.
- Fewer accesses to scattered memory locations are needed for the same sequence of values.

Conversely, a linked list may need to fetch `next` of the current node **before knowing the address of the following node** (*pointer chasing*). If nodes are scattered across memory, each traversal step can incur additional cache misses and latency. Thus, even though both are `O(n)` traversals, a contiguous array of integers is often much faster than a list of individually allocated nodes.

This is a performance trend, **not a theorem that every array is always faster than every linked list**. Actual results depend on data types, the allocator, access patterns, and the runtime environment.

### 5.2. Allocation Overhead and Fragmentation

A **contiguous region** requires enough suitable space for the buffer. A dynamic array occasionally reallocates a large region when growing, which can make a single append slower than usual. Reserved unused capacity consumes memory, in exchange for fewer allocations.

**Linked nodes** are typically allocated individually, reducing the need for one large contiguous region for the entire sequence, but each node may incur:

- A `next` reference (and `prev` for doubly linked lists).
- Object and allocator metadata/alignment overhead.
- Potential memory fragmentation or scattering, degrading locality.

On a 64-bit pointer system, **one pointer field** typically takes 8 bytes, but one must not deduce that “each node only costs an extra 8 bytes”. Actual size depends on the value type, alignment, runtime, allocator, and object layout.

### 5.3. References and Objects in Python

Distinguish the algorithmic model from language-specific details:

```python
numbers = [10, 20, 30]  # list: sequence of references, not a raw 32-bit int array

from array import array
packed = array("i", [10, 20, 30])  # contiguous region of C signed int elements

print(numbers[1])        # 20
print(packed[1])         # 20
print(packed.itemsize)   # bytes per 'i' element on this machine
```

In **CPython**, the slots of a `list` are stored as a contiguous array of references; the `int` objects themselves may reside elsewhere. `array.array`, on the other hand, stores the corresponding numeric values directly in a contiguous buffer according to the chosen element type. The size of type `"i"` should be checked via `itemsize` rather than assuming it is 4 bytes in every environment.

For linked lists implemented with Python objects, `next` references link those objects together; this representation mirrors the node model, but Python object overhead is not equivalent to a small C `struct`. Therefore, do not compare bytes per element across languages using a single fixed number.

## 6. Practical Example: A Queue with Linked Nodes

To see clearly when relinking gives `O(1)`, let us implement a queue using a singly linked list with `head`, `tail`, and `size`. This data type imposes no maximum capacity; each successful insertion creates a node.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(slots=True)
class Node(Generic[T]):
    value: T
    next: Node[T] | None = None


class LinkedQueue(Generic[T]):
    def __init__(self) -> None:
        self._head: Node[T] | None = None
        self._tail: Node[T] | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def enqueue(self, value: T) -> None:
        new_node = Node(value)
        if self._tail is None:
            self._head = new_node
        else:
            self._tail.next = new_node

        self._tail = new_node
        self._size += 1

    def dequeue(self) -> T:
        if self._head is None:
            raise IndexError("queue is empty")

        old_head = self._head
        self._head = old_head.next
        if self._head is None:
            self._tail = None

        self._size -= 1
        return old_head.value


q = LinkedQueue[str]()
q.enqueue("A")
q.enqueue("B")
q.enqueue("C")
assert len(q) == 3
assert q.dequeue() == "A"
assert q.dequeue() == "B"
q.enqueue("D")
assert [q.dequeue(), q.dequeue()] == ["C", "D"]
assert len(q) == 0
```

The code above uses Python 3.10+ syntax (with `dataclass(slots=True)`). Removing the head node only updates `head`, and sets `tail = None` if the queue becomes empty. There is no step that shifts all remaining elements.

### 6.1. Tracing the Representation Before and After

```text
Initially: head = null, tail = null, size = 0

enqueue(A):
    head ──▶ [A | null] ◀── tail, size = 1

enqueue(B):
    head ──▶ [A | next] ──▶ [B | null] ◀── tail, size = 2

dequeue() returns A:
    head ──▶ [B | null] ◀── tail, size = 1

dequeue() returns B:
    head = null, tail = null, size = 0
```

**The invariant to maintain** is: `size = 0` if and only if `head = tail = None`; when non-empty, the nodes reachable from `head` to `tail` form an acyclic chain of exactly `size` nodes, and `tail.next = None`.

**Postcondition of `enqueue(x)`:** the resulting abstract queue sequence equals the previous sequence with `[x]` appended. **Postcondition of `dequeue()` when non-empty:** returns the old front element, and the resulting sequence equals the old sequence without its first element. When empty, the operation raises `IndexError` without modifying state.

**Cost:** `enqueue` and `dequeue` are `O(1)` in the number of elements `n`, assuming allocating one node has constant cost; `len` is `O(1)`. Memory for storing `n` node contents is `O(n)`, plus link and object overhead.

The code serves as an illustration and does not perform an invariant check by traversing the entire chain. If an `O(n)` check function were added at the end of **every** operation, the runtime cost of operations with checking enabled would also rise to `O(n)`.

## 7. Modeling Memory Changes and Failure Cases

### 7.1. Link Update Order

To insert `X` after `B`, the safe sequence is:

```text
new.next = B.next
B.next = new
```

If done in reverse order:

```text
B.next = new
new.next = B.next
```

then the second line can make `new.next` point to `new` itself, creating a cycle and losing the path to the rest of the list. A tiny mistake in assignment order can break the **acyclic invariant** and cause traversal loops to hang.

With a doubly linked list, inserting or removing a node also requires keeping both `prev` and `next` synchronized. With a dynamic array, instead of links, common bugs are off-by-one indices, shifting in the wrong direction, or forgetting to update `size` on insertion/deletion.

### 7.2. Object Lifetime and Valid Links

In manually memory-managed languages (such as C), freeing a node while another node still references its address creates the risk of a **dangling pointer** (*dangling pointer*) and accessing invalid memory. Forgetting to free unused nodes can cause memory leaks.

In garbage-collected languages, object lifetimes are managed automatically, but broken links still corrupt the structure: an unintended cycle can prevent traversal from terminating; a retained reference can keep an object alive. **Structural correctness** must be distinguished from **memory lifetime management**.

### 7.3. Stability Under Capacity Changes

In a dynamic array, when the buffer must be reallocated, the physical locations of slots can change. In a linked list, inserting a node in the middle usually does not require moving the contents of existing nodes. However, this does not mean all physical object addresses remain fixed in every runtime (for instance, runtimes with compacting/moving collectors).

For held iterators, references, or pointers, one must follow the **validity rules** of the specific language and container; do not deduce from an abstract diagram that every iterator remains valid after a structural modification.

## 8. Choosing a Representation for Each Problem

### 8.1. Stack and Queue

- **Stack:** a dynamic array supports `push`/`pop` at the end efficiently; a singly linked list can also push/pop at the front in `O(1)`. Arrays usually have better locality; lists do not need to grow a large contiguous buffer.
- **Queue:** removing from the front of a naive array typically shifts `O(n)` elements, but a **circular array** with `head`/`tail` indices handles `enqueue`/`dequeue` in `O(1)`, just like a linked queue with `head` and `tail`. Concluding “an array-based queue always has `O(n)` dequeue” is false because it overlooks circular arrays.
- A fixed-capacity circular array queue fits when memory bounds are needed and per-insertion node allocation should be avoided. A linked queue fits when the element count varies and should not depend on a fixed capacity, within available memory limits.

### 8.2. Heaps and Search Trees

- A **binary heap** is typically represented by an array: the node at index `i` has children at `2i + 1` and `2i + 2` (0-based), and parent at `(i - 1) // 2` for `i > 0`. The near-complete shape of a heap eliminates child pointers; heapify operations typically traverse `O(log n)` height.
- A **binary search tree (BST)** typically uses nodes with `left` and `right` links because branch shapes change with insertions/deletions and are not necessarily near-complete. Additional fields like `parent`, height, or color are added depending on the variant. A BST only achieves `O(log n)` worst-case search with proper balancing conditions; using linked nodes does not automatically grant that bound.
- Trees can also be implemented using indices into an array or node pool; a “tree” is a logical parent–child relationship and does not require each node to be an independent heap allocation.

### 8.3. Hash Tables and Graphs

- An **open addressing hash table** (*open addressing*) typically uses a single array of buckets/slots for probing; locality can be good, but empty slots, deleted slots, and load factor must be managed. **Separate chaining** stores multiple elements per bucket using chains or other containers; each chain may use linked nodes, dynamic arrays, or another structure.
- **Graphs:** “adjacency list” (*adjacency list*) means each vertex stores its set of adjacent vertices or edges. This set **can be a dynamic array** or a linked list; the word “list” in “adjacency list” does not mandate a linked list. If scanning a vertex's neighbors is frequent, an array of adjacent vertices often benefits from locality.
- For very large graphs where most time is spent scanning edges, compressed representations such as **CSR (Compressed Sparse Row)** store offsets and neighbor indices in contiguous arrays; in exchange, dynamic edge insertion/deletion is typically more complex or expensive.

### 8.4. Typical Scenarios

| Practical Need | Typically Suitable Representation | Rationale |
|---|---|---|
| Frequent random reads of the `i`-th element | Array / dynamic array | `O(1)` indexed access, good locality. |
| Storing millions of numeric values for sequential scans | Contiguous numeric buffer, fixed-type array | Minimizes per-element reference/object overhead. |
| Frequent front insertions/deletions without indexed access | Linked list, or optimized deque | Avoids `O(n)` shifting of a simple array. |
| Maintaining a bounded queue | Circular array | `O(1)` FIFO, pre-allocated memory. |
| Removing/moving an item given a node reference, e.g., in an LRU cache | Doubly linked list combined with hash table | Hash table locates node by key, doubly linked list detaches/attaches node in expected `O(1)` per contract. |
| Need a binary-heap priority queue | Dynamic array | Parent–child relationships expressed via indices, minimal pointer overhead. |
| Many neighbor traversals on a mostly static graph | Array-based adjacency list, or CSR | Fast scanning, concentrated data. |

**Selection criteria:** which operations occur most frequently, whether indexed lookup is required, whether node references are already held or must be searched from the start, resize frequency, memory constraints, and how critical cache performance is. One should also weigh invariant maintenance, error handling, and implementation complexity.

## 9. Analyzing a Design Decision

Suppose an application collects `n` temperature samples over time. Every second a value is appended; every minute all data is scanned to compute statistics; occasionally the user requests the `k`-th value.

1. **Desired behavior:** `append`, sequential traversal, and indexed access. No middle insertion/deletion needed.
2. **Dynamic array evaluation:** amortized `O(1)` `append`; `O(1)` `k`-th access; `O(n)` traversal with good locality.
3. **Linked list evaluation:** appending at the end is `O(1)` if `tail` is kept, but `k`-th access is `O(n)`; many scattered nodes increase allocation overhead and can cause cache misses during scans.
4. **Choice:** use a dynamic array; if samples are homogeneous numbers and memory savings matter, consider a fixed-type array or contiguous numeric buffer.

Conversely, if the application maintains a list of running tasks where each task already holds a **direct reference to its own node**, and frequently needs to pull a node out of the middle or move it to the front, a doubly linked list may be appropriate. If only a task ID is known, an auxiliary lookup structure (such as a hash table) is needed to avoid an `O(n)` search step.

## 10. Common Misconceptions

| Misleading Claim | Accurate Understanding |
|---|---|
| “Arrays have adjacent elements so all objects are adjacent too.” | In reference arrays like CPython's `list`, **the reference slots** are adjacent; the pointed-to objects may reside elsewhere. |
| “Linked lists insert/delete anywhere in `O(1)`.” | Only true when the appropriate node or predecessor is already in hand; finding the position can be `O(n)`. |
| “Dynamic array `append` is always `O(1)`.” | `O(1)` **amortized** under exponential growth; an expansion step can be `O(n)`. |
| “Two traversals both being `O(n)` means they run at the same speed.” | Cache locality, allocation, and object overhead make constant factors differ significantly. |
| “An array-based queue has `O(n)` dequeue.” | A circular array advances a head index instead of shifting all elements, achieving `O(1)` when implemented properly. |
| “With `tail`, a singly linked list deletes the last node in `O(1)`.” | Finding the node before `tail` is still needed, typically `O(n)` without a backward link. |
| “Graph adjacency list means every vertex uses a linked list.” | An adjacency list is a model holding neighbors; it can use arrays, linked lists, or CSR. |
| “Changing a link in a node does not affect other nodes.” | Wrong update order can drop the rest of the list, create a cycle, or invalidate `head`/`tail`. |

## 11. Practice Questions and Hints

**Exercise 1 — Address Calculation.** An array of fixed 8-byte values starts at `base = 4096`. What is the address of the element at index `7`? How many preceding elements must this operation traverse?

*Hint:* `4096 + 7 × 8 = 4152`; no preceding elements need to be traversed, so indexed access is `O(1)`.

**Exercise 2 — Mid-Sequence Access.** With `n = 100000`, the system needs to randomly read the `k`-th element thousands of times per second. Why is a dynamic array usually more suitable than a linked list, even when both can hold all the data?

*Hint:* An array computes the position directly in `O(1)`; a linked list walks from `head` to `k` in `O(k)` and may incur many scattered memory accesses.

**Exercise 3 — Deleting the End of a List.** Given a singly linked list with `head` and `tail`, can the last node be deleted in `O(1)` using only these two references? What changes if we switch to a doubly linked list?

*Hint:* A standard singly linked list still must find the node before `tail`: `O(n)`. A doubly linked list can use `tail.prev` to unlink the tail in `O(1)`, provided the backward link invariant is maintained.

**Exercise 4 — Memory and Operations.** A team claims they should always use a linked list because “it doesn't need a large array allocation and inserts are very fast.” Give a counterexample with a concrete workload.

*Hint:* Append-only log data with full scans and indexed reads; a dynamic array usually has better locality and random access, while `append` remains amortized `O(1)`.

**Exercise 5 — Preserving Invariants.** After `dequeue()` removes the sole element of a linked queue, a developer only sets `head = None` and decrements `size = 0`, forgetting to set `tail = None`. State which invariant is violated and one bug that can happen on the next `enqueue`.

*Hint:* The empty state requires `head = tail = None`. If `tail` still points to the old node, `enqueue` may attach the new node after a node no longer in the queue, leaving `head` empty and losing reachability to the new element.

**Exercise 6 — Heaps.** Why does a binary heap typically save links compared to a general binary tree? When is parent–child index calculation effective?

*Hint:* A binary heap has a near-complete shape; level-order numbering lets parent/child indices be computed via formulas without storing separate `left`/`right` pointers per node.

---

**Key Takeaway:** Contiguous storage trades shifting or buffer reallocation costs for `O(1)` indexed access and good memory locality; linked-node storage trades extra references, allocations, and sequential access for fast relinking **once the appropriate position is in hand**. Choose a representation based on actual operations, structural invariants, and both time and memory costs—rather than by the data structure's name alone.
