# Sequential Traversal and Positional Access Cost

In the **Linked Lists** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, the key question is not only "how many elements can it store?" but also **which nodes must be visited to find the next element, the `i`-th element, or traverse the entire list?** A linked list organizes data using nodes connected by references, so its access pattern differs significantly from an array.

This lesson explains **sequential traversal**, proves why **positional access typically costs O(n)**, points out the trap of **repeated indexed access causing O(n²)**, and compares singly and doubly linked lists against dynamic arrays in terms of time, memory, and suitability by problem. These principles also inform choosing structures for stacks, queues, hash tables, trees, heaps, and graphs.

## 1. How Is a Linked List Represented?

A **singly linked list** consists of nodes. Each node stores:

- **The element's value or data**.
- **A `next` reference** to the following node, or a null value when there is no next node.

The variable `head` references the first node. Some implementations also store `tail` pointing to the last node and `size` counting the number of elements.

```text
         head
          │
          ▼
       ┌──────┬──────┐    ┌──────┬──────┐    ┌──────┬──────┐
       │  10  │ next ├───►│  20  │ next ├───►│  30  │ None │
       └──────┴──────┘    └──────┴──────┘    └──────┴──────┘
          node 0             node 1             node 2
                                                  ▲
                                                  │
                                                 tail
```

The list above has three elements, yet **the second node does not necessarily lie right after the first node in physical memory**. The `next` link tells us which node comes next. There is no simple address arithmetic from `head` to determine the `i`-th node like calculating an element's address in a contiguous array.

### 1.1. Structural Invariants

For a linear, acyclic singly linked list, we can establish these invariants:

1. If `size == 0`, then `head is None` and `tail is None`.
2. If `size > 0`, then both `head` and `tail` point to valid nodes of the list.
3. Starting at `head` and following `next` visits exactly `size` nodes before encountering `None`.
4. If `tail` exists, the final node visited during traversal is `tail` and `tail.next is None`.
5. The list does not introduce cycles on its own if the API is specified as a linear list.

Invariants help analyze the correctness of traversal algorithms. They also indicate what must be updated upon insertion/deletion: `head`, `tail`, `size`, and `next` links.

**Note on variants:** a **circular linked list** has a link pointing back to the start, so terminating on `None` is no longer appropriate. A list with a **sentinel** node may represent empty lists and termination differently. Each variant requires its own traversal rules.

## 2. Sequential Traversal: Moving from Current Node to Next Node

To read the entire list, we start at `head` and loop while a node remains:

```text
current = head
while current != None:
    process(current.value)
    current = current.next
```

In each iteration:

- Process the data of the **current node**.
- Read the `next` reference to advance to the **next node**.
- There is no need to know the numeric memory address of the next node.

For example, with the list `10 → 20 → 30`, the traversal states are:

```text
Step 1: current ─► [10] ─► [20] ─► [30] ─► None
                  read 10

Step 2:                 current
                           │
                           ▼
                  [10] ─► [20] ─► [30] ─► None
                           read 20

Step 3:                         current
                                   │
                                   ▼
                  [10] ─► [20] ─► [30] ─► None
                                   read 30

Step 4: current = None → done.
```

If the list has `n` nodes and processing each node takes O(1), traversing the entire list takes **Θ(n) time** because each node is visited once. Aside from pointer variables and counters, iterative traversal needs only **O(1) auxiliary memory**.

If `process` itself takes O(k) per node or creates data copies, the total cost must include that work. One should not assume every "list traversal" algorithm is Θ(n) if per-node work is not constant.

### 2.1. Iterative vs. Recursive Traversal

Two common approaches:

```python
def traverse_iterative(head):
    node = head
    while node is not None:
        print(node.value)
        node = node.next


def traverse_recursive(node):
    if node is None:
        return
    print(node.value)
    traverse_recursive(node.next)
```

Both visit `n` nodes in **O(n) time** when per-node processing is O(1). However:

- **Iterative:** O(1) auxiliary memory for pointer variables.
- **Recursive:** O(n) call-stack depth on a list of length `n`, which can exceed the runtime's recursion/stack limit.

For long lists or inputs of unbounded length, iteration usually offers more predictable memory usage. Recursion remains useful for expressing certain link-processing algorithms, though stack cost must be accounted for.

### 2.2. Are Sequential Traversal and Sequential Access the Same?

In this lesson, **sequential traversal** means following `next` to inspect each node in link order, holding the current node each step and advancing. If, right after visiting node `i`, we want node `i+1`, advancing to `current.next` is **O(1)**.

This **differs** from asking "give me node `i+1`" when the program **no longer holds the current pointer** and only keeps `head`. In that case, it may have to restart from the beginning and walk past many nodes. This is the exact distinction between the two cost models.

## 3. Positional Access: Why Isn't `get(i)` O(1)?

Suppose a singly linked list has `n` nodes and only stores `head`. To retrieve the element at index `i` (0-based), the algorithm normally does:

1. Set `current = head`.
2. Follow `next` exactly `i` times.
3. Return the data at `current`.

```python
def get_at(head, index: int):
    if index < 0:
        raise IndexError("Negative index is not supported")

    node = head
    for _ in range(index):
        if node is None:
            raise IndexError("Index out of range")
        node = node.next

    if node is None:
        raise IndexError("Index out of range")
    return node.value
```

Each step following `next` takes O(1) in the pointer model. Reaching index `i` requires about `i` steps; including value retrieval, **O(i + 1)** time for a valid index.

- `get(0)`: read from `head`, **O(1)**.
- `get(1)`: follow one link, **O(1)**.
- `get(n/2)`: walk about half the list, **Θ(n)**.
- `get(n-1)`: if walking from `head`, traverse `n-1` links, **Θ(n)**.

Therefore, the general characterization of random access by index in a **singly linked list without an auxiliary index** is **O(n) worst case**, even though a few indices near the front are accessed quickly.

### 3.1. A Single `get(i)` Is Not the Same as "Many `get`s"

If an algorithm only needs the element at index 4 of a 100,000-node list, the number of steps from `head` is a constant around 4, fast under **O(i+1)** complexity. However, if the accessed index can be anywhere in the list and grows with `n`, the worst case remains O(n).

When evaluating an API, clearly state the **inputs to complexity**: total length `n`, position `i`, which pointers are already available, and whether an auxiliary index exists.

### 3.2. Why Does an Array Access by Index in O(1)?

In a **contiguous array** model with fixed cell size `w`, an element's address is computed directly:

```text
address(a[i]) = base_address + i * w
```

There is no need to read elements 0 through `i-1` sequentially. Consequently, accessing a valid index takes **O(1)** time in the RAM model, regardless of whether `i` is near the start or the end.

With a linked list, there is no guarantee that the `i`-th node resides at `base + i*w`. To learn where the next node is, the program must read the link stored **inside the current node**. Thus, accessing "the element at position 80,000" usually cannot jump straight there when only `head` is kept.

Note that Python's `list` is a **dynamic array of references**, not a linked list. Although both types are casually called "list" in conversation, the complexities of `python_list[i]` and `linked_list.get(i)` differ drastically.

## 4. Python Example: Implementing a Singly Linked List

To see the mechanics clearly, let us implement a minimal singly linked list with `head`, `tail`, and `size`. The example handles integers only, does not support negative indices, and uses neither sentinels nor circular links.

```python
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterator


@dataclass(slots=True)
class Node:
    value: int
    next: Node | None = None


class SinglyLinkedList:
    def __init__(self) -> None:
        self.head: Node | None = None
        self.tail: Node | None = None
        self.size = 0

    def append(self, value: int) -> None:
        new_node = Node(value)

        if self.tail is None:
            self.head = new_node
        else:
            self.tail.next = new_node

        self.tail = new_node
        self.size += 1

    def get(self, index: int) -> int:
        if not 0 <= index < self.size:
            raise IndexError("Index out of range")

        current = self.head
        for _ in range(index):
            assert current is not None
            current = current.next

        assert current is not None
        return current.value

    def __iter__(self) -> Iterator[int]:
        current = self.head
        while current is not None:
            yield current.value
            current = current.next

    def __len__(self) -> int:
        return self.size


items = SinglyLinkedList()
for value in [10, 20, 30, 40]:
    items.append(value)

print(items.get(0))      # 10
print(items.get(3))      # 40
print(list(items))       # [10, 20, 30, 40]
print(sum(items))        # 100
print(len(items))        # 4
```

This structure illustrates two access patterns:

- `get(i)` **starts at head** and follows `next` to position `i`: O(i+1).
- `for value in items` **continues from the current node** to the next node: O(n) total to traverse everything.

Keeping `tail` allows `append` to add at the end in **O(1)** time once the new node is allocated, avoiding traversal to the end. However, **keeping `tail` alone does not make `get(i)` O(1)** for all positions: singly links point forward only, and intermediate nodes must still be walked from a suitable starting point.

`len(items)` is O(1) in this example because the implementation maintains `size`. Without storing the size, counting length requires traversing all `n` nodes: O(n). This illustrates how **additionally maintained metadata** can speed up an operation in exchange for keeping that metadata accurate on every structural mutation.

## 5. Major Trap: Looping `get(i)` Escalates Cost to O(n²)

Suppose we need to sum the `n` elements of the list.

### 5.1. Inefficient Approach: Accessing Each Index from the Start

```python
def slow_sum(items: SinglyLinkedList) -> int:
    total = 0
    for i in range(len(items)):
        total += items.get(i)
    return total
```

Each call to `get(i)` restarts from `head`:

```text
get(0): 0 steps along next
get(1): 1 step
get(2): 2 steps
get(3): 3 steps
...
get(n-1): n-1 steps
```

The total number of `next` steps is:

\[
0 + 1 + 2 + \cdots + (n-1)
= \frac{n(n-1)}{2}
= \Theta(n^2).
\]

Adding `n` reads and additions does not change the growth order: this summation takes **Θ(n²) time**, even though the intended task is simply "read each element exactly once."

### 5.2. Proper Approach: Single-Pass Traversal

```python
def fast_sum(items: SinglyLinkedList) -> int:
    total = 0
    for value in items:
        total += value
    return total
```

The loop uses `__iter__` to retain `current` across steps. Each link is traversed once, taking **Θ(n) time** and **O(1) auxiliary memory** aside from the iterator object and `total` variable.

For a list of 10,000 elements, `slow_sum` executes roughly **49,995,000** `next` steps, whereas `fast_sum` only walks through **10,000** nodes. This compares step counts in the algorithmic model, **not benchmark milliseconds**; actual runtime also depends on per-step overhead, memory, and runtime behavior.

### 5.3. Lesson at the API Level

Writing:

```python
for i in range(len(linked_list)):
    process(linked_list.get(i))
```

looks just like array code, yet on a linked list it can turn a single-pass O(n) algorithm into O(n²). When working with structures that only support efficient sequential access, use an **iterator**, a **cursor**, or directly hold the current node pointer:

```python
node = linked_list.head
while node is not None:
    process(node.value)
    node = node.next
```

Indexed access is not "wrong"; it simply needs to be used when its cost matches the frequency and range of indices.

## 6. Doubly Linked Lists: Faster Near the End, Yet Still Not an Array

A **doubly linked list** has two links in each node:

- `prev`: the previous node.
- `next`: the next node.

If `head` and `tail` are maintained, we can traverse forward or backward:

```text
head                                                    tail
 │                                                        │
 ▼                                                        ▼
None ← [10] ⇄ [20] ⇄ [30] ⇄ [40] ⇄ [50] → None
```

To retrieve the element at index `i` in a list of `n` nodes, we can choose:

- Walk from `head` if `i` is closer to the start.
- Walk from `tail` if `i` is closer to the end.

The number of steps required is roughly:

\[
\min(i,\ n-1-i)
\]

in a bidirectional traversal model. Including reading the node, the time is **O(1 + min(i, n-1-i))**. Positions near either end are accessed in O(1); however, middle positions still take Θ(n), so **random access by index remains O(n) in the worst case**.

For example, with `n=101` and `i=99`, starting from `tail` takes only one `prev` step. Yet with `i=50`, even choosing the better direction still takes 50 steps.

### 6.1. A Singly Linked List with `tail` Also Differs from a Doubly Linked List

If a singly linked list has `tail`, reading the **last node's value** directly can be O(1). But `tail` has no `prev`, so you cannot step back to the second-to-last node without keeping an auxiliary pointer. Finding the **node right before tail** usually requires walking from `head`, taking O(n).

In a doubly linked list, `tail.prev` lets you move to the node right before tail in O(1), provided `prev` links are valid. The trade-off is **one extra reference per node**, extra link updates on insertion/deletion, and more state to keep consistent.

### 6.2. Additional Invariants of a Doubly Linked List

A linear doubly linked list must maintain, for every adjacent pair of nodes:

```text
If node.next = next_node then next_node.prev = node.
If node.prev = prev_node then prev_node.next = node.

head.prev = None
tail.next = None
```

If you forget to update `prev` when inserting a node, forward traversal may still work while backward traversal breaks. This is an example showing that **increasing access capability** leads to **higher invariant maintenance cost**.

## 7. Operation Cost Table

The table uses `n` for the number of elements and `i` for a valid 0-based position. Assume the singly linked list has `head` and `tail`, and the doubly linked list has both `head`/`tail`. Internal costs of value processing, node allocation, or synchronization are excluded unless noted.

| Operation | Dynamic array | Singly linked | Doubly linked |
|---|---:|---:|---:|
| Read element at index `i` | **O(1)** | **O(i+1)** if from head | **O(1 + min(i, n-1-i))** |
| Random access by index, worst case | O(1) | O(n) | O(n) |
| Read first node when head exists | O(1) | O(1) | O(1) |
| Read last node when tail/size exists | O(1) | O(1) if tail is kept | O(1) if tail is kept |
| Move to next node given current node | O(1) to increment index | O(1) via next | O(1) via next |
| Move to previous node given current node | O(1) if prior index known | No prev link; usually must search | O(1) via prev |
| Full traversal from start | **O(n)** | **O(n)** | **O(n)** |
| Compute length | O(1) if size stored | O(1) if size stored; else O(n) | Same |
| Insert at front | O(n) if preserving element order | O(1) | O(1) |
| Append at end | Amortized O(1) with proper capacity policy | O(1) if tail is kept | O(1) if tail is kept |
| Insert **after known node** | O(n) to shift elements when needed | O(1) | O(1) |
| Delete **known node**, no extra info | O(n) if order must be kept | May be O(n) to find predecessor | O(1) if known in list with valid prev/next |
| Search for a value without secondary index | O(n) if unsorted | O(n) | O(n) |

Important caveat of the table: for singly linked lists, **deleting the node after a known node** is O(1), but if given only a pointer to the node to delete without its predecessor, you cannot generally delete it in O(1), especially for the last node. Tricks that copy the value from the next node change node identity or data and do not apply to all API contracts.

Conversely, the doubly linked list column states O(1) when **the exact node to delete is already known** and its links to the list are validly maintained. **Finding that node from a key** may still take O(n).

## 8. Where You Start Determines the Cost

The complexity of a linked list operation depends on the **references already available**:

| What you have | What you want to do | Typical cost |
|---|---|---|
| Only `head` | Read the `i`-th node | O(i+1). |
| `current` | Read the next node | O(1). |
| `tail` of a singly linked list | Read the last node | O(1). |
| Only `tail` of a singly linked list | Read the second-to-last node | Usually O(n), must walk from `head`. |
| `tail` of a doubly linked list | Read the second-to-last node | O(1), via `tail.prev`. |
| Node `before` of a singly linked list | Delete `before.next` | O(1) if it exists, updating tail/size accordingly. |
| Only a target key | Find the node holding the key | O(n) without a secondary index. |
| An ID → node map | Locate node by ID | Expected O(1) with a proper hash table, at the cost of memory and map maintenance. |

For example, the statement "inserting into a linked list is O(1)" needs the qualifiers **where it inserts, which node is known, and whether the position must be searched**. If you want to insert at index `i` with only `head`, it takes O(i) time to walk to the node before that position, then O(1) to rewire links. The total is **O(i+1)**, or O(n) worst case.

Similarly, deleting a specific value may take O(n) to find the node and its predecessor, even though rewiring links afterward is only O(1).

## 9. Why Do Linked Lists Usually Lag Behind Arrays on Random Access?

### 9.1. Pointer Chasing Cost

In a contiguous array, the CPU can quickly compute the location of the element to read. Elements sit close together in memory, allowing **cache** and **prefetching** mechanisms to work effectively in many cases.

A linked list typically allocates nodes individually at non-contiguous locations. To know where to read the next node, the program must read `current.next` from the current node. If the next node's data is not yet in cache, execution can stall on memory accesses.

Thus, even though **sequential traversal** is O(n) for both arrays and linked lists, **actual constant factors** can differ markedly. Across many workloads, traversing a contiguous array benefits from memory locality.

This should not be treated as an absolute law in all cases: performance also depends on the allocator, node size, cache hierarchy, access paths, data size, and implementation. Big-O does not directly model cache-miss counts.

### 9.2. Per-Node Memory Overhead

An array stores elements or element references in a single buffer. A linked list needs at least one `next` link per node, and a doubly linked list typically needs both `next` and `prev`. If each node is allocated separately, there is also object-management and allocator overhead.

For `n` elements:

- Dynamic array: **O(n)** data memory, plus spare slots from `capacity`.
- Singly linked list: **O(n)** data memory plus `next` pointers.
- Doubly linked list: **O(n)** data memory plus two kinds of pointers.

All three are **O(n)** in asymptotic space, yet their constant factors and memory layouts differ. A linked list does not automatically save memory merely because it lacks a dynamic array's spare `capacity`.

### 9.3. Time and Memory of a Single Query

A `get(i)` query on a singly linked list does not copy the list, so **auxiliary memory is O(1)** when traversing iteratively. Its main drawback is **O(i+1) time** and poor memory locality, not allocating O(i) extra memory.

If recursion is used instead to find the `i`-th element, O(i) stack memory can be incurred. Auxiliary space complexity depends on **how the access algorithm is implemented**, not just the data structure type.

## 10. Common Mistakes in Traversal and Access

### 10.1. Wrong Stopping Condition or Missing the Last Node

For a linear singly linked list, the standard loop is:

```python
node = head
while node is not None:
    use(node.value)
    node = node.next
```

Using `while node.next is not None` skips the last node and also crashes when the list is empty (`node is None`). Always check **whether the current node exists**, and only then read `node.value` or `node.next`.

### 10.2. Failing to Update Pointers on Deletion

If you delete a middle node, its predecessor must point past it to its successor. If you delete the first node, `head` must change; if you delete the last node, `tail` must change; when the list becomes empty, both `head` and `tail` must be handled. Forgetting any of these steps can cause iterators to traverse wrongly, lose nodes, or hit invalid references.

### 10.3. Traversing While Modifying Links

If a loop deletes the current node and then reads `current.next`, you must know whether the deletion alters or invalidates that link. A common technique is to **save `next_node` before changing links**, then continue from the saved reference, provided this aligns with the API and node ownership.

```text
next_node = current.next
remove_current_using_known_links(...)
current = next_node
```

This is pseudocode illustrating operation order; in multi-threaded implementations, memory safety and synchronization must also be addressed. For library iterators, rules on mutating the structure during traversal depend on the API; some iterators fail fast, while others only permit mutation through the iterator itself.

### 10.4. Failing to Detect Cycles

If a `next` link accidentally creates a loop, traversing under `node is not None` may never terminate:

```text
A → B → C
    ▲   │
    └───┘
```

In a linear list, **acyclicity** should be treated as an invariant. When checking potentially corrupted linked data, the fast/slow two-pointer algorithm (*Floyd's cycle detection*) can detect a cycle in O(n) time and O(1) memory:

```python
def has_cycle(head: Node | None) -> bool:
    slow = head
    fast = head

    while fast is not None and fast.next is not None:
        assert slow is not None
        slow = slow.next
        fast = fast.next.next

        if slow is fast:
            return True

    return False
```

For a valid acyclic list, `fast` reaches the end. If a cycle exists, `fast` eventually catches up to `slow` at some node. **Do not apply `None`-termination checks to intentionally circular lists**; circular lists must traverse by element count, sentinel node, or returning to the start.

## 11. Ways to Improve Positional Access

You cannot turn a plain singly linked list holding only `next` into an array with O(1) random access via a free minor tweak. Several strategies help optimize specific access patterns:

### 11.1. Maintain a Cursor or Iterator

If you frequently read consecutive elements in increasing order, keep a `current` pointer between operations so advancing to the next node takes O(1). Example: stepping through tasks in a queue or elements in a linked list.

**Condition:** the cursor must remain valid when the structure changes. If a node is removed or insertions/deletions occur around it, handling rules must be clearly defined.

### 11.2. Store `head`/`tail`/`size`

Maintaining `tail` allows O(1) reading and appending at the end in a singly linked list. Maintaining `size` allows O(1) length queries and early out-of-bounds index checks. However, this **does not provide O(1) access to an arbitrary `i`**.

Every insertion/deletion must update the metadata to preserve invariants; making one operation faster means taking on extra state-maintenance responsibility.

### 11.3. Use a Doubly Linked List When Backward Traversal Is Needed

If the workload frequently operates on both ends or steps back to the previously visited node, `prev` allows O(1) backward movement given the current node. The cost is an extra pointer and link-maintenance work. Accessing the middle of the list remains O(n) in the worst case.

### 11.4. Add a Secondary Index When Accessing by Key

If each node has a stable ID, you can maintain a **hash map ID → node**. Finding a node by ID will typically take expected O(1) under suitable conditions, though the map must be updated on insertions/deletions and incurs O(n) extra memory.

This **does not mean accessing by sequential index `i` becomes O(1)**. When inserting/deleting in the middle, the positional indices of many subsequent elements shift. If a map stores `index → node`, updating indices can cost O(n); that design is not automatically better.

### 11.5. Choose Another Structure If Random Access Is Frequent

If the primary requirement is `get(i)`, consider a **dynamic array**. If you need both key-ordered operations and frequent insertions/deletions, consider a **balanced search tree** or a specialized structure storing subtree sizes (*order-statistics tree*) to access by rank in O(log n), when properly maintained.

**Skip lists** and structures with skip pointers can also shorten searches by key or position with appropriate indices; performance depends on the implementation. Do not attribute an O(log n) bound to an ordinary linked list when it lacks extra indexing information.

## 12. Real-World Applications and Choosing Structures

### 12.1. Task Processing Queue

A queue implemented with a singly linked list having `head` and `tail` can enqueue tasks at the tail and dequeue from the head in **O(1)** per operation without needing random indexed access. Here the advantage of the linked structure lies in **updating only a few pointers**, without traversing all elements.

If the system also needs to look up any task by ID, an auxiliary hash map can locate it. Synchronization costs between the hash map and queue when deleting or completing tasks must be included.

### 12.2. Music Playlist with a Selected Node

When the application holds a reference to the current song, moving to the next song only takes `current.next`: O(1). Using a doubly linked list, going back to the previous song takes `current.prev`: O(1).

However, if the user jumps directly to song 5,000 without an index, the program may have to traverse many nodes. If jumping by sequence number is very common, a dynamic array may be more suitable.

### 12.3. Storing 100,000 Sensor Samples Then Analyzing All of Them

If the application repeatedly scans from start to end to compute sums, averages, or filters, both dynamic arrays and linked lists have O(n) traversal time. Arrays generally have advantages in memory locality and lower storage overhead. If inserting/deleting nodes at positions where pointers are already held is a critical requirement, a linked list may be worth considering.

Do not pick a linked list just for "O(1) insert/delete" without examining **how positions are found** and **the frequency of indexed access**.

### 12.4. Adjacency Lists in Graphs

In a graph's **adjacency list** representation, each vertex's neighbors are stored as a collection/sequence. If a linked list stores each neighbor list, iterating all neighbors of vertex `v` takes O(deg(v)). Yet checking whether edge `v → u` exists can cost O(deg(v)) without a key-based index.

If the neighbor list uses a dynamic array, iteration is also O(deg(v)), typically with different locality. Using a **hash set** makes checking neighbor `u` typically expected O(1), at the cost of hash table management. Choosing the neighbor structure depends on sparsity/density and common operations.

### 12.5. Connections to Stacks, Heaps, and Trees

- **Stack:** `push`/`pop` strictly at the front of a singly linked list can be O(1). No arbitrary positional reads are needed.
- **Heap:** a binary heap is normally stored in an array to quickly compute parent/child indices: `parent(i)`, `2i+1`, `2i+2`; an ordinary linear linked list offers no comparable advantage for indexed access.
- **Tree:** tree nodes also connect via references, yet from the root there can be multiple branches. Searching a key in a balanced search tree can be O(log n), unlike stepping one `next` at a time in a linear list. Complexity depends on the tree's shape and invariants.
- **Hash table:** may use linked lists in buckets to resolve collisions via chaining. Searching within a bucket via links is still linear traversal over bucket length; good hash distribution is required for fast expected lookup.

Structures using links do not automatically share the same Big-O: branching factor, extra indices, and invariants determine access paths.

## 13. Analysis Checklist Before Using a Linked List

When designing an operation or choosing a structure for an application, ask:

1. **What do the inputs provide?** `head`, `tail`, a reference to the current node, an index `i`, or a key/ID?
2. **How many links must be followed?** One `next` step is O(1); reaching a distant position from `head` can be O(n).
3. **How often does the operation occur?** A single O(n) `get(i)` may be acceptable; `n` calls to `get(i)` in a loop can become O(n²).
4. **Must order and metadata be preserved?** On insertion/deletion, which of `head`, `tail`, `size`, `prev`, and secondary indices must be updated?
5. **What are the time and memory complexities?** Distinguish reaching the node, processing the node, allocation, and stack memory if using recursion.
6. **What is the actual access pattern?** Continuous forward traversal, indexed jumps, backward traversal, lookup by ID, or repeated edits at known positions?
7. **Would another structure fit better?** Compare dynamic arrays, deques, hash tables, trees, heaps, or graphs based on the actual required operations, not by name.

## 14. Self-Check

**Question 1.** A singly linked list has 1,000 nodes and only keeps `head`. How many `next` steps does accessing element index 900 take under the standard algorithm?

**Answer:** About **900 steps** from `head` to the node at index 900. Complexity is O(i+1), i.e., O(n) if `i` can scale with `n`.

**Question 2.** Why is traversing `n` nodes via `current = current.next` O(n), whereas calling `get(0), get(1), ..., get(n-1)` can be Θ(n²)?

**Answer:** Traversal keeps the current pointer and crosses each link once. Each `get(i)` restarts from `head`, creating a total of `0 + 1 + ... + (n-1) = Θ(n²)` link steps.

**Question 3.** A doubly linked list has `head` and `tail`. Is accessing the middle position O(1)?

**Answer:** No. You can pick the closer end, but the middle position is still Θ(n) nodes away from both ends. Worst-case random access remains O(n).

**Question 4.** Does keeping `tail` in a singly linked list make all `get(i)` calls O(1)?

**Answer:** No. `tail` enables O(1) reading/appending at the end in an appropriate implementation, but it does not provide direct links to every position or backward traversal.

**Question 5.** Why are `for value in python_list` and `for value in linked_list` both O(n) yet potentially different in real runtime?

**Answer:** Both read `n` elements, but `python_list` uses a contiguous buffer of references, which is generally favorable for memory locality. A linked list must chase pointers to nodes that may be scattered, introducing overhead and cache misses.

**Question 6.** In a singly linked list, you already have a reference to node `before`. Must deleting `before.next` always be O(n)?

**Answer:** No, if `before.next` exists and the API permits relinking, you can point `before.next` to the following node and update `tail`/`size` in O(1). If **`before` is not yet known**, finding the predecessor can be O(n).

**Question 7.** A doubly linked list has inconsistent `prev` pointers. If forward traversal still works, is the structure considered valid?

**Answer:** No. Doubly linked list invariants require matching bidirectional links. Backward traversal or node deletion algorithms can fail even when forward traversal has not yet surfaced the bug.

**Question 8.** A system frequently needs to read an arbitrary element `i`, but rarely inserts/deletes in the middle of the sequence. Is a dynamic array or an ordinary linked list more suitable?

**Answer:** A **dynamic array** is typically preferred because indexed access is O(1), whereas a linked list must walk O(n) in the worst case. Memory, capacity limits, and other operations should still be considered.

**Question 9.** If recursion is used to traverse 100,000 nodes, is auxiliary memory still O(1) like a loop?

**Answer:** No. Recursion can hold O(n) call frames, and the runtime may limit stack depth. Iterative traversal with a `current` variable requires only O(1) auxiliary memory.

## Takeaways

- **Sequential traversal** of a linked list via `next` takes **O(n)** time for `n` nodes; holding the current node makes advancing to the next node **O(1)**.
- **Indexed access** `i` from `head` in a singly linked list takes **O(i+1)**, hence **O(n) worst case**; a doubly linked list only shortens the walk by picking the closer end and does not give O(1) random access.
- **Avoid an index loop calling `get(i)` to scan the entire list** when each `get` restarts from the front: total steps can reach **Θ(n²)**. Use an iterator or cursor for a single pass.
- Operation cost depends on the **references already held**: `head`, `tail`, current node, or predecessor. "O(1) insert/delete" holds only when the proper location is already identified and invariants are maintained.
- Compare linked lists against dynamic arrays, stacks, queues, hash tables, trees, heaps, and graphs by **actual access patterns**, invariant maintenance, and **both time and memory**.
