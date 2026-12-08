# Comparing Allocation, CPU Cache, and Data Shifting Costs Against Arrays

In the **Linked Lists** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we saw that both arrays and linked lists can represent a sequence of elements. However, the two structures are laid out differently in memory, so even when they share the same Big-O complexity for certain operations, they can still differ dramatically in actual runtime and memory usage.

This lesson compares three core cost categories:

1. **Memory allocation and deallocation:** arrays use one contiguous storage buffer; linked lists typically allocate many individual nodes.
2. **CPU cache and data locality:** how elements sit in memory affects reading/traversal speed.
3. **Data shifting on updates:** arrays typically must shift elements to preserve order; linked lists typically only update a few links once the position is known.

From there, we learn to distinguish the costs of **finding the position**, **allocation**, **mutating structure**, and **traversing data**, connecting to dynamic arrays, stacks, queues, hash tables, trees, heaps, and graphs to pick the right structure based on operations and time/memory constraints.

## 1. Two Ways to Represent a Sequence of Elements

Given the logical sequence `[10, 20, 30, 40]`.

### 1.1. Arrays Store Cells in Contiguous Order

For an array holding fixed-size elements of size `w`, cells are placed back-to-back in memory:

```text
Symbolic addresses:  base   base+w base+2w base+3w
Indices:              0       1       2       3
                    ┌──────┬──────┬──────┬──────┐
                    │  10  │  20  │  30  │  40  │
                    └──────┴──────┴──────┴──────┘
```

The address of the `i`-th element can be computed by formula:

\[
\operatorname{address}(a[i]) = \operatorname{base} + i \cdot w.
\]

Therefore, reading or writing `a[i]` at a valid index takes **O(1)** time in the random-access model. When traversing `a[0], a[1], a[2], ...`, the program typically accesses nearby memory locations.

**Caveat of the diagram:** the example shows an array **storing fixed-size values inline**. In Python, `list` is a dynamic array holding **object references**; reference slots are managed contiguously, yet the objects they point to can sit scattered in memory. Hence "contiguous array" does not always mean **all data inside every object** lies contiguously.

### 1.2. Linked Lists Connect Nodes via References

A singly linked list consists of nodes. Each node holds a value and a reference to the next node:

```text
        head
         │
         ▼
       ┌──────┬──────┐       ┌──────┬──────┐       ┌──────┬──────┐
       │ 10   │ next ├──────►│ 20   │ next ├──────►│ 30   │ next ├──┐
       └──────┴──────┘       └──────┴──────┘       └──────┴──────┘  │
          0x1000                0x9000                0x3000        │
                                                                    ▼
                                                                   None
```

The addresses in the diagram are purely **hypothetical examples** showing that nodes need not sit next to one another. Going from `10` to `20` requires reading `10`'s `next` field rather than adding an offset by index.

When implementing a doubly linked list, each node typically has both `prev` and `next`. This supports moving in both directions once holding a pointer to the current node, yet increases link memory and the number of pointers to update.

### 1.3. Key Invariants of Both Structures

| Structure | Condition that must always hold after public operations |
|---|---|
| Dynamic array | `0 <= size <= capacity`; logical elements lie in `[0, size)`; no reads/writes beyond allocated buffer. |
| Linear singly linked list | Following `next` from `head` visits exactly the nodes in the list and ends at `None`; if keeping `tail`, `tail.next is None`; if keeping `size`, visited node count equals `size`. |
| Linear doubly linked list | In addition to the above, adjacent node pairs must have consistent `next/prev` relations; `head.prev` and `tail.next` are `None` in sentinel-free variants. |

An **invariant** is a structural truth condition, not synonymous with an *immutable* object. A mutable linked list must still maintain every invariant whenever inserting, deleting, or changing links.

## 2. Comparing Initial Allocation Costs

### 2.1. Arrays: Allocating a Contiguous Buffer

If `n` elements are known ahead of time, an array can request memory for `n` slots in one allocation. With that buffer, elements sit side by side and need no `next` pointer fields.

Distinguish carefully:

- **Requesting one memory region** is not automatically O(1) in every environment. The allocator has its own bookkeeping; if `n` slots must be initialized, initialization can take O(n).
- **Populating `n` elements** always requires reading/writing or receiving `n` elements' data, so total work is at least Ω(n).
- **Fixed arrays** do not grow capacity automatically; if capacity is exceeded, the application must reject additions or allocate a new buffer.
- **Dynamic arrays** manage `size` and `capacity`; they can keep spare slots to avoid reallocating on every `append`.

If an array stores values inline and each value is `w` bytes, a buffer of `capacity` slots occupies roughly `capacity × w` bytes of data, excluding metadata and alignment requirements. In a reference array like Python's `list`, `w` is the size of one reference slot, while target objects have their own memory.

### 2.2. Linked Lists: Allocating Per Node

In a simple implementation, each element insertion creates a new **node**:

```text
allocate Node(value=10, next=None)
allocate Node(value=20, next=None)
allocate Node(value=30, next=None)
link nodes in order
```

If creating `n` nodes via `n` separate allocation requests, the total number of **allocations** is `n`, compared to one buffer request for an array with known sufficient capacity. In an algorithmic model assuming O(1) per node allocation, total list construction work is O(n); however, the **cost factor** can be large because each allocation involves allocator metadata, alignment, bounds bookkeeping, and per-node lifetime management.

Not every linked list must call the system allocator once per node: **arenas**, **object pools**, or batch node allocators can place nodes near one another and cut overhead. Therefore, do not claim every linked list executes exactly `n` syscalls or `n` direct OS memory requests. Language-level object allocations are typically served by a runtime-level allocator.

### 2.3. Dynamic Array Capacity Growth: Occasional Reallocation

Suppose a dynamic array currently has `size = capacity = 4`. Adding a fifth element when the implementation doubles capacity to 8 triggers:

```text
Old buffer:     [A B C D]                   size=4, capacity=4
                    │
       allocate 8-slot buffer
                    ▼
New buffer:     [A B C D E - - -]           size=5, capacity=8
```

If a new buffer must be allocated and the four existing elements copied, **that particular `append` costs O(n)** where `n` is the pre-growth size, rather than O(1) as when spare capacity exists. Yet when capacity grows by a constant factor greater than 1, total copying work across `n` `append`s starting from empty is **O(n)**, yielding **amortized O(1)** `append`.

When doubling starting from capacity 1, the number of old elements copied across expansions is:

\[
1+2+4+\cdots < 2n.
\]

By contrast, if **whenever full, capacity only increases by one slot and everything is copied**, total copying work is:

\[
0+1+2+\cdots+(n-1)=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Thus, allocation differences between dynamic arrays and linked lists depend on the **array's capacity-growth policy** and the **list's node-management mechanism**—never slap a blanket label like "arrays always allocate slowly" or "lists always allocate fast."

## 3. CPU Cache: Why Storage Layout Matters

The **CPU cache** is fast memory helping the processor reuse recently read data or data near the accessed address. Caches typically load memory in **cache lines**, each spanning a contiguous range of addresses; exact line size depends on architecture.

**Terminology note:** "CPU cache" in this section refers to **hardware cache**. It differs from a dynamic array's **spare capacity**: capacity holds unused slots for future elements, whereas CPU cache holds copies of data brought close to the processor by hardware.

### 3.1. Spatial Locality

When traversing a contiguous array, reading `a[i]` and then `a[i+1]` normally accesses nearby locations. One cache line containing `a[i]` may already hold subsequent elements. Therefore, consecutive reads can hit data already loaded into cache.

```text
Contiguous array:
Increasing addresses ─────────────────────────►

Cache line X          Cache line Y
┌──────────────────┐  ┌──────────────────┐
│ a[0] a[1] a[2]  │  │ a[3] a[4] a[5]  │
└──────────────────┘  └──────────────────┘
   ↑   ↑   ↑             ↑   ↑   ↑
   multiple reads can share the same cache line
```

How many elements fit in one cache line varies with element size and alignment. The diagram illustrates the concept and does not assume every machine fits three elements per line.

### 3.2. Pointer Chasing in Linked Lists

With a linked list, finding the address of the next node requires reading the current node's `next` field:

```text
Read node A
   │
   └─ read A.next → learn address of B
                       │
                       └─ read B.next → learn address of C
                                          │
                                          └─ ...
```

If nodes are scattered, each node can fall into a different cache line. Fetching the next node has a **data dependency** on reading the previous node's pointer, making hardware prediction and simple sequential prefetching harder than with arrays.

Two common phenomena:

- **Cache miss:** needed node data is absent from the active cache level and must be fetched from slower memory.
- **Pointer chasing:** each step depends on the pointer from the previous step, limiting parallel independent memory reads.

Both arrays and linked lists take **O(n)** logical steps to traverse `n` elements when each element/node takes O(1) work. Across many workloads, however, array traversal is noticeably faster due to cache utilization and sequential memory access.

### 3.3. Temporal Locality

**Temporal locality** is the reuse of recently accessed data. Linked lists can benefit from this too: if operations stay at `head`, the first few nodes may remain hot in cache, making front push/pop fast.

Likewise, a huge array accessed randomly can suffer high cache-miss rates despite contiguous layout. **Actual access patterns** govern locality, not the data structure name alone.

### 3.4. Cases Requiring Caution

- **Arrays of pointers:** the pointer buffer is contiguous, yet pointed-to objects may be scattered; locality advantage depends on whether work inspects pointers or dereferences deep into objects.
- **Linked lists using memory pools:** nodes can sit close together, reducing cache misses and allocation overhead.
- **Large nodes:** if each node embeds a large payload, payload read cost can dominate the cost of reading `next`.
- **Access patterns:** if repeatedly inserting into the middle after a known pointer, array shifting costs can outweigh array cache advantages during traversal.
- **Other factors:** TLB, memory paging, prefetchers, working-set size, compiler optimizations, and allocator behavior also affect empirical results.

Consequently, **Big-O alone cannot determine absolute speed**. When two approaches share O(n) traversal complexity, evaluate locality and benchmark on representative workloads.

## 4. Data Shifting When Inserting in the Middle

Suppose we have the logical sequence `[10, 20, 30, 40]` and want to insert `25` between `20` and `30`.

### 4.1. Array: Must Make Room for the New Element

To preserve element order, the array must shift elements after the insertion point to the right:

```text
Before: [10 20 30 40 -]
Insert 25 at index 2:
                ┌─ shift 40 to slot 4
             ┌──┴─ shift 30 to slot 3
After:  [10 20 25 30 40]
```

If the array already has enough capacity, inserting at index `i` in a sequence of length `n` typically shifts `n - i` elements. Inserting at the front can shift all `n` elements; appending at the end shifts zero old elements.

\[
T_{\text{insert-array}}(n,i)=O(n-i+1),
\]

where the `1` term counts writing the new element. Worst case is **O(n)** even when **no reallocation occurs**.

If the buffer is full, allocating a new buffer and copying data is also needed. The cost of that growth-triggering insertion remains O(n) in a flat-buffer model, yet there are **two distinct causes** to separate: reallocation and element positioning.

### 4.2. Linked List: Redirecting Paths Between Nodes

Suppose we already hold pointer `before` to the node containing `20`. Insert new node `25` after it:

```text
Before:
[10] ──► [20] ──────────────► [30] ──► [40]
           ▲
         before

Create node new=[25] with new.next = before.next:
                            ┌───────┐
                            ▼       │
[10] ──► [20]             [25] ───► [30] ──► [40]

Set before.next = new:
[10] ──► [20] ──► [25] ──► [30] ──► [40]
```

When **`before` is already known** and allocating one node counts as O(1), we only create one node and update a **constant** number of links: **O(1)** time and **O(1)** additional memory for the new node.

However, if asked to "insert at index `i`" while holding only `head`, you must **traverse from the start to node `i-1`**: O(i). The total index-based operation remains O(i + 1), or O(n) in the worst case.

**O(1) link-rewiring cost holds only when the exact position is already known.** Without `before`, do not omit the search cost.

### 4.3. Front Insertion and Back Append

| Operation | Dynamic array | Singly linked list |
|---|---|---|
| Insert at front, preserving order | O(n) due to shifting `n` elements. | O(1): create new node pointing to old `head` and update `head`. |
| Append at back | Amortized O(1) with geometric growth; single resize O(n). | O(1) if maintaining `tail` and O(1) node allocation; without `tail`, O(n) traversal to find end. |
| Insert after a known node/position | O(n) worst case to preserve order. | O(1) if holding a pointer to the preceding node. |
| Insert by index without node pointer | O(n) to shift elements; O(1) position access. | O(n) to traverse to position; O(1) link update afterward. |

In the linked-list append case, individual node allocations can still carry noticeable runtime cost and make strict worst-case latency harder to guarantee if the allocator lacks bounded latency.

## 5. Deleting Elements: Shifting Arrays vs. Rewiring Links

### 5.1. Deleting from an Array While Preserving Order

Deleting `20` from `[10, 20, 30, 40]`:

```text
Before: [10 20 30 40]
Delete index 1:
                  ┌── shift 30 to index 1
                     shift 40 to index 2
After:  [10 30 40]
```

Trailing elements must shift left. For an array of `n` elements, deleting at index `i` while preserving remaining order typically shifts `n-i-1` elements: **O(n)** worst case; deleting at the back is usually O(1).

### 5.2. Deleting from a Linked List Given the Preceding Node

Given `before` pointing to `10`, to delete node `20`:

```text
Before:
[10] ──► [20] ──► [30] ──► [40]
  ▲
before

Execute before.next = before.next.next

After:
[10] ──────────► [30] ──► [40]
```

Bypassing a node in a link chain usually edits O(1) references. However:

- In a **singly** linked list, if you **only have a pointer to the node to delete** without its predecessor, you cannot generally delete every node in O(1), especially the last node.
- In a **doubly** linked list, if you have a pointer to the node to delete with valid `prev/next` links, you can splice its two neighbors in O(1).
- If only a **value or ID** to delete is known without the node itself, finding it in an ordinary linked list can take O(n).
- If a node is referenced from elsewhere, unlinking it from the list does not automatically make all aliases "forget" the node; memory lifetimes depend on the language and resource management model.

### 5.3. Unordered Arrays Can Delete in O(1)

There is a major exception in this comparison: if **element order does not matter**, an array can also delete quickly when **the index is already known**.

```python
def remove_unordered(a: list[int], i: int) -> int:
    if not 0 <= i < len(a):
        raise IndexError("Invalid index")

    removed = a[i]
    a[i] = a[-1]   # Move the last element into slot i.
    a.pop()        # Remove the last slot.
    return removed

values = [10, 20, 30, 40]
print(remove_unordered(values, 1))  # 20
print(values)                       # [10, 40, 30]
```

This "swap-with-last" deletion is **O(1)** once the index is known; it **does not preserve positional order**. If the application keeps an ID → index table, it must update the index of the element just moved into the vacated slot.

Thus, the claim "array deletion is always O(n), linked list deletion is always O(1)" lacks conditions. Always ask **whether order may change, whether the position is already known, and which secondary structures must stay updated**.

## 6. Python Examples: Updating Links and Shifting Elements

### 6.1. Minimal Singly Linked List

The example uses nodes and `head/tail` pointers; link-modifying methods require `previous` to actually belong to the list and not be shared in ways that break invariants.

```python
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterator


@dataclass(slots=True)
class Node:
    value: int
    next: Node | None = None


class LinkedList:
    def __init__(self) -> None:
        self.head: Node | None = None
        self.tail: Node | None = None
        self.size = 0

    def append(self, value: int) -> Node:
        new_node = Node(value)
        if self.tail is None:
            self.head = new_node
        else:
            self.tail.next = new_node
        self.tail = new_node
        self.size += 1
        return new_node

    def insert_after(self, previous: Node, value: int) -> Node:
        new_node = Node(value, previous.next)
        previous.next = new_node
        if self.tail is previous:
            self.tail = new_node
        self.size += 1
        return new_node

    def delete_after(self, previous: Node) -> int:
        victim = previous.next
        if victim is None:
            raise IndexError("No following node")
        previous.next = victim.next
        if self.tail is victim:
            self.tail = previous
        self.size -= 1
        victim.next = None
        return victim.value

    def __iter__(self) -> Iterator[int]:
        node = self.head
        while node is not None:
            yield node.value
            node = node.next


linked = LinkedList()
first = linked.append(10)
linked.append(30)
linked.append(40)

middle = linked.insert_after(first, 20)
assert list(linked) == [10, 20, 30, 40]
assert linked.size == 4

assert linked.delete_after(first) == 20
assert list(linked) == [10, 30, 40]
assert linked.size == 3
```

`insert_after` and `delete_after` only update a few links without touching nodes `30` and `40`. Production applications additionally need node ownership rules, reference validation, and handling for front deletion, back deletion, empty lists, cycles, and concurrency if applicable. This is a minimal implementation illustrating cost.

### 6.2. Arrays and the Number of Slots Shifted

For an array of `n` elements, the number of slots shifted when inserting or deleting at index `i` can be calculated directly:

```python
def shifts_to_insert(n: int, i: int) -> int:
    if not 0 <= i <= n:
        raise ValueError("Invalid insertion index")
    return n - i


def shifts_to_delete(n: int, i: int) -> int:
    if not 0 <= i < n:
        raise ValueError("Invalid deletion index")
    return n - i - 1


assert shifts_to_insert(4, 2) == 2  # Shift the last two elements.
assert shifts_to_delete(4, 1) == 2  # Shift the remaining two elements.
assert shifts_to_insert(4, 4) == 0  # Append at end shifts none.
assert shifts_to_delete(4, 3) == 0  # Remove at end shifts none.
```

This is a **model counting shifted slots** in a contiguous buffer when preserving order, not a CPU timing benchmark. Low-level memory block moves can be heavily optimized, yet the number of moved elements still grows linearly with slice length.

### 6.3. Real API Operations Can Differ from "O(1) on Paper"

In the linked list example, we held pointer `first` beforehand. If the problem only provides `value = 20` and asks "delete the node containing 20," we must **traverse to find its predecessor**. Then total cost is no longer O(1).

Similarly, an array can be paired with a **hash table ID → index** for fast index lookup; yet if insertions/deletions shift elements, many indices must be updated. System-wide cost must include secondary indices and their invariants.

## 7. Operation-by-Operation Time Comparison Table

Notation: `n` is element count; `i` is index; singly linked list has `head` and `tail`; doubly linked list also has `prev`. Update costs "at known node" exclude locating the node. Dynamic arrays assume an appropriate geometric capacity-growth policy.

| Operation | Dynamic array | Singly linked | Doubly linked |
|---|---:|---:|---:|
| Build `n` elements when count known upfront | Θ(n) to create/write slots | Θ(n) to create and link nodes (assuming O(1) node alloc) | Similar, more links |
| Traverse all `n` elements | Θ(n), typically good locality | Θ(n), must chase pointers | Θ(n), can traverse forward/backward |
| Read element at arbitrary index | O(1) | O(n) worst case | O(n) worst case |
| Append at end | Amortized O(1), single resize O(n) | O(1) when keeping tail | O(1) when keeping tail |
| Prepend at front, preserving order | O(n) | O(1) | O(1) |
| Insert mid-list when **appropriate site already known** | O(n) worst case due to shifting slots | O(1) given predecessor | O(1) given suitable node |
| Delete mid-list while preserving order | O(n) worst case | O(1) given predecessor | O(1) given node to delete |
| Delete by index without node pointer | O(n) preserving order; O(1) swap-with-last if reordering allowed | O(n) to walk to position | O(n) worst case |
| Search value in unsorted sequence | O(n) | O(n) | O(n) |
| Read stored head / tail | O(1) | O(1) | O(1) |

**Warning on time bounds:** node allocation, garbage collection, and synchronization costs do not have constant-time guarantees in every runtime. The table describes standard structural operation models under the stated assumptions; actual runtime should be measured.

### 7.1. One O(n) vs. Many Summing to O(n²)

If you repeatedly insert at the front of an array growing from 0 to `n` elements and shift all existing elements each time, total shifted slots equal:

\[
0 + 1 + 2 + \dots + (n-1) = \Theta(n^2).
\]

With a singly linked list, prepending only creates a new node, sets `new.next = head`, and updates `head`; under O(1) node allocation, `n` front insertions total **Θ(n)**.

However, if you repeatedly insert at **position `i` found by walking from head**, the total grows differently. If each insertion walks near the end, traversing `1 + 2 + \dots + (n-1)` nodes is also **Θ(n²)**. A linked list's advantage lies in **updating links once the position is identified**, not in every ordinal insertion.

## 8. Memory: Quantitative Comparison with a Model

Space complexity for both arrays and linked lists is normally **O(n)**, yet actual byte usage can differ substantially.

For illustration, assume:

- `n` elements, each value stored **inline** in 8 bytes.
- 8-byte pointers.
- A singly linked list node holds 8-byte `value` and 8-byte `next`.
- A doubly linked list node holds 8-byte `value`, 8-byte `prev`, and 8-byte `next`.
- Temporarily **ignoring** padding, object headers, allocator/GC overhead, container metadata, and allocation overhead.

Then:

| Representation | Bytes per element/node in model | Total for `n` elements |
|---|---:|---:|
| Array with `capacity = n` | 8 bytes / element | `8n` bytes |
| Dynamic array with `capacity < 2n` | 8 bytes / slot | `< 16n` bytes for buffer |
| Singly linked list | 8 bytes value + 8 bytes `next` | `16n` bytes |
| Doubly linked list | 8 bytes value + 16 bytes links | `24n` bytes |

Example for `n = 100,000`:

- Exact-sized array: roughly **800,000 bytes** of data.
- Dynamic array with capacity under twice size: under **1,600,000 bytes** for buffer.
- Singly linked list: at least roughly **1,600,000 bytes** for nodes in the model.
- Doubly linked list: at least roughly **2,400,000 bytes** for nodes in the model.

**These are hypothetical model numbers, not exact sizes of Python `list`, Java `LinkedList`, or C++ `std::list`.** On object-managed runtimes, each node or value may be a separate object with headers, alignment, and allocator fees; arrays may hold references instead of inline values. Exact factors must be measured for specific element types and runtimes.

### 8.1. Spare Capacity of Dynamic Arrays

Dynamic arrays typically keep `capacity > size` for fast appending. Spare slots consume RAM yet reduce expansions and copies. Under standard doubling growth, once populated:

\[
n \le capacity < 2n.
\]

Hence, the active buffer still uses **O(n)** memory despite unused slots. Linked lists have no global spare `capacity` like that, yet each added node brings pointer and allocation overhead.

### 8.2. Peak Memory During Array Reallocation

During expansion, an array may temporarily hold **both the old buffer and the new buffer**. If old capacity is `c` and new capacity is `2c`, roughly `3c` buffer slots can coexist during copying before the old buffer is freed.

A linked list adding one node normally requests only that node's memory. However, an allocator may retain blocks, fragment memory, or delay returning memory after node deletion. Therefore, **peak memory** cannot be deduced naively from a linked list's current logical size.

### 8.3. Fragmentation and Allocation Overhead

Many small individual node allocations can cause:

- **External fragmentation** in certain allocators: free memory exists in total, yet gaps are poorly sized for new requests.
- **Per-allocation metadata/alignment padding**, causing a node holding a few data bytes to consume many actual bytes.
- **Lifecycle management cost** across nodes: garbage collection, freeing, scanning reclaimed objects.
- **Potential increase in cache/TLB misses** if nodes lie scattered.

Conversely, a large array requires a **contiguous address range** large enough for the buffer. If no suitable address range exists or memory limits block allocation, resizing can fail. Allocating a large buffer does not mean the OS always needs contiguous physical pages; a contiguous virtual address range can map to multiple distinct physical pages.

### 8.4. When Do Object Pools Help Linked Lists?

A **pool** allocates many nodes from large blocks and reuses deleted nodes, cutting calls to the general allocator and potentially improving node proximity. However, pools require extra logic for free-list management, block deallocation, pointer lifetimes, and concurrency safety if needed.

A pooled linked list can approach arrays in locality, yet it still normally must **read `next`** to find the following node; it does not gain O(1) index address arithmetic like arrays.

## 9. Reference Stability When Moving Data

In systems where multiple components hold element references, **does updating the container change physical locations or element identities?** is an important question.

### 9.1. Dynamic Arrays and Element Addresses

In arrays storing values inline like C++ `std::vector<T>`, when the buffer reallocates, elements can be moved to a new region. Pointers, references, and iterators to elements in the old buffer can **be invalidated** per container rules.

Mid-array insertion or deletion can also invalidate iterators/references at certain positions per container contract. When writing C++, consult the invalidation rules of the exact container and operation; never assume all references remain valid.

Conversely, in Python's `list`, the buffer holds **object references**. Growing the internal array does not deep-copy the pointed-to objects:

```python
record = {"score": 10}
items = [record]

alias = record
items.extend({"score": i} for i in range(100))

alias["score"] = 99
print(items[0]["score"])  # 99
```

Referenced objects can remain the exact same objects. Yet **indices** or list positions can change upon insertion/deletion, so a separate ID → index table still needs updating.

### 9.2. Linked Lists and Node Identity

Inserting a new node into the middle of a linked list generally **does not move existing nodes**. Old nodes' addresses can remain unchanged under an independent-node allocation model. This helps when other components store pointers to nodes.

However:

- Deleting a node can render pointers to the **deleted node** invalid, especially in manually memory-managed languages.
- If a node object still has external references, it may keep living yet no longer belong to the list; never assume "holding a reference" implies "the node is still in the list."
- If nodes are shared across multiple mutable lists, editing `next` can affect multiple paths simultaneously. Clear ownership and invariant rules are needed.

Therefore, **avoiding data shifting** is a specific benefit of linked lists, though it does not replace safe lifetime and node-ownership design.

## 10. Real Runtime Cost: Big-O and Constant Factors

Suppose a task simply **traverses sequentially and sums** `n` integers:

- Contiguous value array: Θ(n) logical operations.
- Linked list: Θ(n) logical operations, plus reading `next` at every node.

Asymptotically, both are Θ(n). Yet real execution can differ because:

1. Arrays can pack multiple values into fewer cache lines.
2. CPUs can prefetch strided sequential accesses.
3. Linked lists typically must read a pointer to know the next read address.
4. Nodes have larger overhead than raw payloads, increasing total memory pulled into cache.
5. Heavy per-element computation can mask access differences.

Complexity does not automatically model cache effects, paging, allocators, or compiler optimizations. Engineering decisions should rest on **operation specifications** and **controlled measurements**; never assert fixed speedup ratios across all hardware.

### 10.1. What Should Measurements Observe?

A useful benchmark should measure separately:

- **Construction time:** allocating/initializing all `n` elements.
- **Traversal time:** reading or processing the same dataset in both structures.
- **Insertion/deletion time:** distinguishing known position vs. searched position, front/middle/back, order-preserving or not.
- **Allocated and peak memory:** RAM for payloads, nodes, spare capacity, temporary buffers, and allocator overhead.
- **Cache-miss rates or hardware counters:** if using an appropriate profiler; do not guess them from runtime alone.
- **Worst-case update latency:** watch array reallocations if real-time bounds apply.

Repeat measurements, use representative data, and isolate setup cost from the operation loop under test. Do not compare a pure-Python implementation against a C-optimized library and attribute the difference to the data structures themselves.

## 11. Scenarios for Choosing a Structure

### 11.1. Repeatedly Scanning Millions of Numbers

A system stores a set of numbers and repeatedly traverses all of them for statistics. A contiguous array is usually a strong choice thanks to **O(n) traversal**, low per-element overhead, and good locality. A linked list is also O(n) yet adds node, allocator, and pointer-chasing overhead without clear benefit.

If values are also needed by index `i`, arrays offer O(1) random access whereas linked lists can require O(n) traversal.

### 11.2. Task Queue with Back Enqueue and Front Dequeue

A queue typically enqueues at the tail and dequeues from the head, without needing mid-sequence indexed access. A singly linked list with `head` and `tail` supports both operations in O(1) under suitable node allocation.

However, a **circular array (ring buffer)** or buffer-backed deque can also achieve O(1) per operation under appropriate conditions and often uses cache well. If a hard capacity limit is needed, a fixed ring buffer avoids allocations after initialization. Do not conclude linked lists are always optimal merely because a queue operates at both ends.

### 11.3. Playlist with a Current-Song Node

An application directly holds the current-song node. Moving to the next or previous song in a doubly linked list only follows `next/prev`, O(1); inserting/deleting right next to the current node can also be O(1). If users frequently jump to song 10,000 by index, a dynamic array has the edge.

If most operations are sequential traversal and inserting beside a cursor, weigh link-update convenience against node overhead and locality.

### 11.4. Task List Needing Deletion by ID

With only a linked list and an ID, locating the node can take O(n). Adding a hash table ID → node makes lookup by ID typically expected O(1), at the cost of maintaining the map on inserts/deletes and extra memory.

An unordered array paired with an ID → index hash table using **swap-with-last** can also delete by ID in expected O(1) in a suitable model, updating the moved element's index. In that case, linked lists' mid-deletion advantage is no longer obvious.

### 11.5. Sparse Graphs with Many Adjacency Lists

In sparse graphs, adjacency lists can be implemented using dynamic arrays or linked lists for each vertex's neighbors. Iterating all neighbors takes O(deg(v)); arrays usually win on locality. Linked lists can fit if edges must frequently be added/removed **at known node handles** without shifting remaining neighbors. If edges must be searched by ID, search cost still applies.

Some algorithms also need fast edge lookup by vertex pair; then hash sets or other representations may make more sense, trading memory and maintenance cost.

### 11.6. Heaps and Trees

**Binary heaps** are typically stored in arrays so child indices `2i+1`, `2i+2` can be computed from `i`; O(1) indexed access enables restoring heap invariants along parent/child paths. Linear linked lists do not support these indexed jumps efficiently.

**Balanced search trees** store linked nodes yet exploit search invariants and O(log n) height for O(log n) key lookup. Therefore, you cannot deduce from "uses pointers" that trees share ordinary linked lists' O(n) search cost: **structural shape and invariants** dictate access paths.

### 11.7. Stacks and Front/Back Operations

A stack only requires LIFO semantics and can be backed by either a dynamic array or a linked list. Both offer O(1) `push/pop` under suitable conditions; dynamic arrays are typically **amortized** O(1) at the back, while linked lists are typically O(1) for front link updates assuming O(1) node allocation.

When `n` can grow very large and operations are continuous, compare memory, allocator behavior, array resize latency, and locality rather than Big-O alone.

## 12. A Brief Decision Table

| Prominent requirement | Usually worth trying first | Primary reason |
|---|---|---|
| Very frequent indexed reads and sequential scans | **Dynamic array** | O(1) indexed access and good locality. |
| Many tail appends, few middle edits | **Dynamic array** | Amortized O(1) append, fewer separate allocations. |
| Repeated insert/delete after a node **already referenced** | **Linked list** | O(1) link updates without shifting remaining nodes. |
| Front insert/delete while preserving element order | **Linked list** or **deque** | Avoids shifting the whole sequence as in a flat array front insert. |
| Continuous back append and front pop | **Ring buffer/deque** or linked queue | Both can be O(1) with proper design; decide by memory bounds and overhead. |
| Delete by ID without needing order | **Array + index hash table**, or workload-specific structure | Uses swap-with-last to avoid shifting tail; must update secondary index. |
| Low memory overhead for many small elements | **Array storing values inline** | No per-element `next/prev` pointers needed. |
| Keep node positions stable across nearby inserts/deletes | **Linked list with ownership management** | Unremoved nodes need not move. |

This table is a starting point for analysis. Properties like cache locality, memory factors, and allocator cost depend on the specific environment; verify on real data.

## 13. Common Mistakes

1. **"Linked lists insert/delete in O(1) everywhere."** True only when already holding the right node pointer and satisfying preconditions. Locating a node by key/index is usually O(n).
2. **"Arrays must always reallocate on insertion."** If capacity remains, arrays need no new buffer; middle insertion may still **shift elements**.
3. **"Arrays always delete in O(n)."** Back deletion is O(1); swap-with-last deletion by index is also O(1) when order need not be preserved.
4. **"Linked lists always save memory."** Every node carries pointers, padding, and potential allocation overhead; O(n) does not tell you the constant factor.
5. **"Arrays are always faster for every operation because of cache."** Locality gains can be overwhelmed by O(n) element shifting on middle insertions/deletions.
6. **"Both structures traverse in O(n), so their speeds are equal."** Big-O ignores cache misses, pointer chasing, node metadata, and prefetching.
7. **"Linked lists always make one OS allocation per node."** Allocators/pools can manage many nodes within shared blocks.
8. **"Reference arrays keep every object contiguous."** Python's `list` stores references contiguously; pointed-to objects can reside elsewhere.
9. **"All references to array elements stay valid after reallocation."** This depends on language and container; C++ `vector` has invalidation rules that must be obeyed.
10. **"Once a node is deleted, all references to it vanish everywhere."** A node may retain external aliases or become an invalid pointer after free; data lifetimes must be designed explicitly.
11. **"Keeping `tail` makes indexed access on linked lists O(1)."** Tail helps back operations, yet provides no addresses for intermediate nodes.
12. **"Measuring total time alone reveals the cause."** Separate construction, traversal, reallocation, element shifting, locating positions, and memory usage.

## 14. Self-Check

**Question 1.** Both structures hold one million numbers. Why does array traversal usually hold an advantage over a linked list even though both are O(n)?

**Answer:** Arrays usually keep data or reference slots contiguous, leveraging spatial locality and prefetching better. Linked lists must read `next` and nodes may be scattered, increasing pointer chasing and cache misses. Actual results depend on element storage and environment.

**Question 2.** A dynamic array has `size = 6`, `capacity = 10`. Does inserting a value at index 2 while preserving order require reallocation? Does it require shifting data?

**Answer:** No reallocation is needed since the buffer has spare room. However, `6 - 2 = 4` existing elements must shift right to make room, costing O(n) worst case.

**Question 3.** A singly linked list already holds pointer `before` to the node right before the insertion site. Why can insertion be O(1)?

**Answer:** Creating a new node and updating `new.next`, `before.next`, and related metadata needs only a constant number of link operations. This assumes O(1) node allocation and a valid `before`.

**Question 4.** If only a value to delete is known in a linked list, can we claim deletion is O(1)?

**Answer:** No. We may have to traverse to find the value and its predecessor in O(n), before updating links in O(1).

**Question 5.** An array does not need to preserve positional order. The index to delete is already known. Is there an O(1) deletion method?

**Answer:** Yes. Move the last element into the deleted slot and pop the last element. However, you must accept order changing and update any secondary indices.

**Question 6.** In an 8-byte value and 8-byte pointer model, what is the minimum byte size of a singly linked list node before counting other overhead?

**Answer:** Roughly 16 bytes, consisting of 8 bytes for value and 8 bytes for the `next` pointer. Actual size can be higher due to padding and allocator overhead.

**Question 7.** Does doubling capacity make every single array growth O(1)?

**Answer:** No. An individual resize may copy O(n) elements. Yet total copying across `n` appends from empty is O(n), making append **amortized** O(1).

**Question 8.** Why can a linked list using an object pool utilize cache better than one using scattered allocations?

**Answer:** A pool can place multiple nodes within nearby blocks, reducing address distances and the number of cache lines/memory pages accessed. However, following `next` remains pointer chasing, and gains depend on access patterns.

**Question 9.** Why must C++ `std::vector` pointer validity be watched upon growth, whereas Python `list` holding objects is understood differently?

**Answer:** Vector can move **inline stored values** to a new buffer, invalidating pointers/iterators per container rules. Python `list` stores **references to objects**; swapping the reference buffer does not deep-copy or move those objects, though indexed positions can change.

**Question 10.** A system processes a very long queue needing back enqueue and front dequeue, without mid-list element lookup. Must it use a linked list?

**Answer:** No. A well-designed ring buffer or deque can also achieve O(1) both-end operations, often with good locality. Decide based on capacity bounds, allocation counts, latency, and actual memory.

## Takeaways

- **Arrays** use contiguous buffers, support O(1) indexed access, and typically utilize CPU cache well; dynamic arrays may reallocate when out of capacity.
- **Linked lists** use nodes connected by references, incurring allocation and pointer overhead, yet can **insert/delete in O(1) when the proper node is already known** without shifting remaining nodes.
- **Data shifting** in order-preserving array edits and **following links** to locate positions in linked lists are **two different cost sources**; count both carefully.
- **Big-O does not tell the whole performance story:** locality/cache, pointer chasing, allocators, spare capacity, and peak memory can decide the practical winner.
- Always start from **operation specs, invariants, element types, how positions are located, read/write frequencies, and time/memory limits**; measure on representative workloads before concluding which structure fits best.
