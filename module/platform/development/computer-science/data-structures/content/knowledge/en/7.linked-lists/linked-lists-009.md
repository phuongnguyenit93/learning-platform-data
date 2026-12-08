# Dummy Head, Dummy Tail, and Sentinel Nodes

## 1. The Problem: Operations at the Boundaries of a Linked List

In the **Linked Lists** chapter, a list consists of **data nodes** connected by references or pointers. Unlike dynamic arrays, nodes do not have to lie contiguously in memory. When inserting or deleting, we update links rather than shifting a slice of elements as in an array.

However, if a linked list is implemented using only data nodes, operations at the **front**, **back**, and on an **empty list** easily sprout multiple distinct branches.

Example of a singly linked list without dummy nodes:

```text
head
 │
 ▼
[A|next] ──► [B|next] ──► [C|null]

Empty list:
head ──► null
```

When inserting at the front, the `head` variable may need updating. When deleting the sole element, `head` returns to `null`. With a doubly linked list, deleting the first or last node can also require checking whether the neighbor's `prev` or `next` exists.

**Dummy head**, **dummy tail**, and **sentinel nodes** are techniques that add **control nodes carrying no logical data elements** into the structure. They provide **stable anchor points** so link-update rules become simpler and easier to verify.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this technique illustrates the relationship among **invariants**, operations, time complexity, and memory. It also appears when implementing stacks, queues, hash table helpers, LRU caches, and auxiliary lists for tree or graph algorithms.

After this lesson, you should be able to explain:

1. How a dummy node differs from a **data node** and from **`head`/`tail` pointers**.
2. The invariants of a singly linked list with a dummy head, a doubly linked list with two dummy nodes, and a circular list with one sentinel.
3. How to insert/delete properly in each representation, including empty and single-element lists.
4. Benefits, limitations, memory overhead, and common mistakes.
5. When to use sentinel nodes and when a simpler representation may be chosen.

## 2. Concepts and Terminology

| Term | Role | Is it a data element? |
| --- | --- | --- |
| **Data node** | Holds the element's value and links | Yes |
| **Dummy head / head sentinel** | Always sits before the first element; provides a node before head | No |
| **Dummy tail / tail sentinel** | Always sits after the last element; marks the end point | No |
| **Sentinel** | Special node representing a boundary or termination state, at front, back, or in a ring | No |
| **`head` pointer** | Variable/reference pointing to the first data node or dummy head, by design | Not itself a node |
| **`tail` pointer** | Variable/reference pointing to the last data node or dummy tail, by design | Not itself a node |

**Dummy node** emphasizes that the node contains no logical data. **Sentinel node** emphasizes its role as a boundary marker so algorithms avoid checking many special states. In many texts, the two terms are used nearly synonymously; in this lesson, we describe each node's **specific role**.

A dummy head can **simultaneously act as a sentinel**. A dummy tail can likewise be a sentinel. A circular doubly linked list can use a **single sentinel** serving as both start and end boundary.

### Is a Dummy Node the First or Last Element?

No. If the list contains `A, B, C`:

```text
head sentinel         data nodes                  tail sentinel
     H        ──►        A ──► B ──► C       ──►       T

size = 3, not 5.
front = H.next = A, back = T.prev = C.
```

Any value stored inside a dummy node exists purely for implementation convenience; **it is never returned during traversal**, never counted in `size`, and should not be distinguished from real nodes by comparing data values. The safest distinction is **node identity** or node type/role.

## 3. Singly Linked List with a Dummy Head

### 3.1. Representation and Invariants

In a singly linked list, each node has a `next` field. Place one dummy node `H` at the front:

```text
Empty list:
head ──► [H | next=null]

List with three elements:
head ──► [H] ──► [A] ──► [B] ──► [C] ──► null
         dummy    data             data
```

Invariants:

- `head` always points to the same dummy node `H` throughout the list's lifetime.
- When empty, `H.next == null`.
- When non-empty, `H.next` points to the first data node.
- Following `next` from `H.next` to `null` encounters exactly `size` data nodes, in order.
- Node `H` is never returned as an element and never deleted by data-deletion operations.

**Major benefit:** to insert or delete the **first data node**, we already have its **predecessor**, `H`. We do not need to reassign the structure's `head` variable directly.

### 3.2. Inserting at the Front

Suppose the list is `H → A → B → null`. To insert `X` at the front:

```text
Before: H ──► A ──► B ──► null

Step 1: X.next = H.next   (X.next points to A)
Step 2: H.next = X

After:  H ──► X ──► A ──► B ──► null
```

Pseudocode:

```text
PUSH_FRONT(H, value):
    X = new Node(value)
    X.next = H.next
    H.next = X
```

Two link assignments do not depend on element count, so **front insertion takes `O(1)` time** once the node is created. For an empty list, `H.next` starts as `null` and the exact same two assignments still work.

### 3.3. Deleting the Front Node

```text
Before: H ──► A ──► B ──► null

first = H.next
H.next = first.next
reclaim/free first per language mechanism

After:  H ──► B ──► null
```

Pseudocode:

```text
POP_FRONT(H):
    if H.next == null:
        report empty list error
    first = H.next
    H.next = first.next
    first.next = null   // If detaching links of removed node is needed
    return first.value
```

**You still must check for an empty list** before deleting; a dummy node does not allow deleting a nonexistent element. It only reduces link-editing branches when elements are present.

### 3.4. Inserting/Deleting After a Known Node

If you already have a reference to the node preceding the operation site `prev`, including `prev == H`:

```text
INSERT_AFTER(prev, X):
    X.next = prev.next
    prev.next = X

REMOVE_AFTER(prev):
    if prev.next == null:
        report no data node after prev
    removed = prev.next
    prev.next = removed.next
    return removed
```

Given valid references, these link updates take `O(1)`. **However, finding `prev` by index or value may take `O(n)` time.** This is a vital distinction when comparing with dynamic arrays: having a dummy head does not make random access `O(1)`.

## 4. Dummy Tail in a Singly Linked List

We can also add a dummy tail `T`, placed after the last data node:

```text
Empty:   H ──► T ──► null

Non-empty:
         H ──► A ──► B ──► C ──► T ──► null
```

Basic invariants:

- Both `H` and `T` exist even when the list is empty.
- When empty, `H.next == T`.
- When non-empty, following `next` from `H` must eventually hit `T`, which serves as the **stop marker**, not data.
- Never return `T` as an element and never delete `T` via data deletion.

To traverse:

```text
current = H.next
while current != T:
    process current.value
    current = current.next
```

Comparing **whether the current node is `T` itself** is safer than comparing the node's contents against a "special" value. Business values like `None`, `0`, or empty strings can still be valid in data nodes.

### Does a Dummy Tail Make Back Insertion `O(1)`?

**Not automatically.** In a **singly** linked list, each node only has `next`. To insert `X` right **before `T`**, we must know the **node preceding `T`**:

```text
H ──► A ──► B ──► T
               ▲
          predecessor(T) = B
```

Without maintaining a pointer to the node before `T`, we must walk from `H` to find it, taking `O(n)`. You can keep a `last_data` variable updated consistently on insert/delete; then appending at the back can be `O(1)`, yet **deleting the last node** still requires finding its predecessor in a singly linked list unless a reference to it is already held.

Distinguish:

- **Dummy tail `T`:** a special **node** marking the end of data.
- **Tail pointer:** a **reference** usually pointing to the last data node for fast appending.
- **Doubly linked list:** every node has `prev`, so `T.prev` finds the last data node directly.

If an algorithm only needs a stable starting point and uses `null` as the endpoint, **one dummy head** suffices; do not add a dummy tail if it does not help meet a specific requirement.

## 5. Doubly Linked List with Two Sentinel Nodes

This is a very common implementation to eliminate many edge cases. Every data node has `prev` and `next`. We create a **dummy head `H`** and a **dummy tail `T`**, and link them together:

```text
Empty list:

            next
      H ──────────► T
        ◄──────────
            prev

H.next = T, T.prev = H
H.prev = null, T.next = null
```

When elements `A, B, C` are present:

```text
     next ──────────────────────────────────►
H  ⇄  A  ⇄  B  ⇄  C  ⇄  T
     ◄────────────────────────────────── prev

H, T: dummy nodes    A, B, C: data nodes
```

### 5.1. Invariants of a Two-Sentinel Doubly Linked List

1. Both `H` and `T` **always exist** and are not counted in `size`.
2. `H.prev is None` and `T.next is None` in the **non-circular representation** considered here.
3. `H.next` always exists, at minimum `T`; `T.prev` always exists, at minimum `H`.
4. For two adjacent nodes `left` and `right`: `left.next is right` and `right.prev is left`.
5. When `size == 0`: `H.next is T` and `T.prev is H`.
6. When `size > 0`: `H.next` is the first data node; `T.prev` is the last data node; walking from `H.next` to `T` encounters exactly `size` data nodes.

Thanks to these invariants, **every valid data node has two neighbors** in the structure, whether it is the first or last element. Those neighbors are sometimes sentinel nodes.

### 5.2. Inserting a Node Between Two Adjacent Nodes

Given `left.next is right` and `right.prev is left`, to insert node `X`:

```text
Before: left ⇄ right
After:  left ⇄ X ⇄ right
```

Pseudocode:

```text
INSERT_BETWEEN(left, right, X):
    require left.next == right and right.prev == left

    X.prev = left
    X.next = right
    left.next = X
    right.prev = X
```

There is no need to ask whether `left` is the last data node or `right` is the first data node. When the list is empty, inserting between `H` and `T` uses those exact four assignments.

**Front insertion:** insert between `H` and `H.next`. **Back insertion:** insert between `T.prev` and `T`. Both are `O(1)` excluding node creation cost.

### 5.3. Deleting a Known Data Node

Given a data node `X` still inside the list:

```text
Before: left ⇄ X ⇄ right
After:  left ⇄ right
```

```text
UNLINK(X):
    require X is a data node belonging to the list,
            not H or T
    left = X.prev
    right = X.next
    left.next = right
    right.prev = left
    clear X's links if needed
```

These two link updates are `O(1)` **when holding a valid reference to data node `X`**. For deletion by **value**, finding the node generally remains `O(n)`. After unlinking, decide how to destroy, free, or return the node according to the language and API.

### 5.4. Empty Check and Boundary Operations

We have:

```text
is_empty()  ⇔  H.next is T
first_node  =  H.next    (valid as data only when non-empty)
last_node   =  T.prev    (valid as data only when non-empty)
```

If `pop_front()` is called on an empty list, `H.next` is `T`. **Never pass `T` into `UNLINK`**. Having sentinels reduces link-update branches, yet the API must still check for empty operations and reject deleting sentinel nodes.

## 6. Illustrative Python Implementation: Doubly Linked List with H/T

The following example clearly shows **control nodes**, **data nodes**, invariants, and operations. The class does not handle concurrency and is not production-optimized in every aspect; its goal is precise observation of link operations.

```python
class _Node:
    __slots__ = ("value", "prev", "next", "owner")

    def __init__(self, value=None):
        self.value = value
        self.prev = None
        self.next = None
        self.owner = None  # The list currently owning this data node


class DoublyLinkedList:
    def __init__(self):
        self._head = _Node()         # Dummy head
        self._tail = _Node()         # Dummy tail
        self._head.next = self._tail
        self._tail.prev = self._head
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._head.next is self._tail

    def _insert_between(self, left, right, value):
        # Internal helper: left and right are currently adjacent nodes.
        node = _Node(value)
        node.owner = self
        node.prev = left
        node.next = right
        left.next = node
        right.prev = node
        self._size += 1
        return node

    def append(self, value):
        return self._insert_between(self._tail.prev, self._tail, value)

    def prepend(self, value):
        return self._insert_between(self._head, self._head.next, value)

    def remove_node(self, node):
        # Rejects sentinels, already-deleted nodes, and nodes of other lists.
        if not isinstance(node, _Node) or node.owner is not self:
            raise ValueError("Node does not belong to this list")

        left, right = node.prev, node.next
        left.next = right
        right.prev = left
        self._size -= 1

        # Fully detach the old node from the list.
        node.prev = None
        node.next = None
        node.owner = None
        return node.value

    def popleft(self):
        if self.is_empty():
            raise IndexError("Pop front from empty list")
        return self.remove_node(self._head.next)

    def pop(self):
        if self.is_empty():
            raise IndexError("Pop back from empty list")
        return self.remove_node(self._tail.prev)

    def __iter__(self):
        current = self._head.next
        while current is not self._tail:
            yield current.value
            current = current.next


items = DoublyLinkedList()
print(items.is_empty())     # True

a = items.append("A")
items.append("B")
items.prepend("X")
print(list(items))          # ['X', 'A', 'B']
print(len(items))           # 3

print(items.remove_node(a)) # A
print(list(items))          # ['X', 'B']
print(items.popleft())      # X
print(items.pop())          # B
print(items.is_empty())     # True
```

In the example:

- `append` and `prepend` both insert between **two adjacent nodes**, so there are no separate head/tail branches in the link-updating logic.
- `remove_node` rejects any node without matching `owner`. The two sentinel nodes have `owner = None` and thus cannot be deleted through this API.
- `remove_node(a)` runs in `O(1)` because `a` is a **direct node reference**, not a value to search for.
- `None` can be a **valid data value**, because the logic distinguishes sentinels by **identity** and `owner`, not by `value`.
- `__iter__` uses `current is not self._tail` to stop **before** the sentinel. This traversal is not designed for concurrent structural mutation while iterating; if needed, add modification-detection policies or take a snapshot.

### 6.1. Visualizing Invariants Across States

```text
Initialization:
H ⇄ T                    size = 0

append(A):
H ⇄ A ⇄ T                size = 1

append(B):
H ⇄ A ⇄ B ⇄ T            size = 2

prepend(X):
H ⇄ X ⇄ A ⇄ B ⇄ T        size = 3

remove(A):
H ⇄ X ⇄ B ⇄ T            size = 2

popleft(), pop():
H ⇄ T                    size = 0
```

Across every state, both sentinels remain and `next`/`prev` links stay symmetric. This is **invariant-driven thinking**, allowing us to prove correctness without enumerating separate branches for empty, single-element, and multi-element cases.

### 6.2. Distinguishing a List *Containing a Node* from a Reference *to a Removed Node*

In Python, after `remove_node(a)`, variable `a` may still point to the old `_Node` object; only the **node's link to the list** has been removed. In manually managed memory systems, if the node has been freed, the old reference/pointer becomes a **dangling pointer** and reusing it is a serious bug. APIs must clearly define lifetime, ownership, and node/iterator validity after deletion.

## 7. A Single Sentinel in a Circular Doubly Linked List

Instead of two nodes `H`, `T`, we can use **one sentinel node `S`** linked in a circle. This variant is especially compact in control-node count.

**Empty list:**

```text
       ┌───────────┐
       ▼           │
       S ──────────┘

S.next is S
S.prev is S
```

**List with three elements:**

```text
S ⇄ A ⇄ B ⇄ C ⇄ S    (links close into a ring at the same node S)

S.next = A     # first element
S.prev = C     # last element
C.next = S
A.prev = S
```

Invariants:

1. `S` always exists and is not counted in element count.
2. `S.next` and `S.prev` are never `None`.
3. When empty, `S.next is S` and `S.prev is S`.
4. When non-empty, traversing from `S.next` via `next` eventually returns to **`S` itself**; `prev` links must mirror `next`.

Front insertion, back insertion, and removing a known data node all use the same neighbor-splicing rule as the two-sentinel doubly linked list. For instance, **front insertion** splices between `S` and `S.next`; **back insertion** splices between `S.prev` and `S`.

Comparing the two styles:

| Criterion | Two non-circular sentinels | One circular sentinel |
| --- | --- | --- |
| Empty | `H.next is T`, `T.prev is H` | `S.next is S`, `S.prev is S` |
| Control nodes | 2 | 1 |
| Front/back | `H.next`, `T.prev` | `S.next`, `S.prev` |
| Traversal stop point | Encounter `T` | Return to `S` |
| Sentinel `next/prev` invariant | `H.prev`, `T.next` can be `None` | Both `S.next` and `S.prev` always point to a node |
| Insert/delete known node | `O(1)` | `O(1)` |

**Trade-off:** a circular sentinel reduces the number of dummy nodes and creates very symmetric invariants, yet implementers must always remember the structure **has a cycle by design**. The stopping condition `current is not S` is mandatory; traversing "until `null`" will not work.

## 8. Why Do Sentinels Make Algorithms Easier to Prove?

### 8.1. Comparing Node Deletion in a Doubly Linked List

Without sentinels, deletion usually has to distinguish front/back nodes:

```text
if X.prev == null:
    head = X.next
else:
    X.prev.next = X.next

if X.next == null:
    tail = X.prev
else:
    X.next.prev = X.prev
```

With **two sentinels**, once `X` is known to be a valid data node:

```text
X.prev.next = X.next
X.next.prev = X.prev
```

**Benefit:** fewer cases to handle during link modification. Each assignment still needs the proper order and strong preconditions: `X` must not be a sentinel, must not have been previously deleted, and must belong to the list.

### 8.2. Invariant Clauses Supporting Proofs

To prove an insertion/deletion preserves structural validity:

1. **Before operation:** every adjacent node pair satisfies `a.next is b` and `b.prev is a`; both sentinels sit at boundaries per invariants.
2. **During insertion:** create node `X` and connect it with currently adjacent `left`, `right`; update links so both directions pass through `X`.
3. **During deletion:** reconnect `left` with `right`, leaving no list traversal path passing through `X`.
4. **After operation:** links outside the modified spot remain intact; boundaries remain guarded by sentinels; `size` increases or decreases by exactly one.

This is a way to **reduce the number of edge cases to prove**. Sentinels do not automatically prevent every pointer bug, but they provide uniform preconditions and postconditions across front, middle, and back.

## 9. Do Sentinels Change Time Complexity?

Dummy nodes primarily improve **code simplicity**, **invariant consistency**, and boundary handling. They do not turn an operation requiring linear search into a constant-time operation.

Suppose the list has `n` data nodes:

| Operation | Singly linked + dummy head | Doubly linked + H/T sentinels | Notes |
| --- | --- | --- | --- |
| Read element at index `i` | `O(n)` worst case | `O(n)` worst case | Must walk through nodes; doubly can start from closer end |
| Search for a value | `O(n)` | `O(n)` | Sentinels do not provide an index |
| Insert at front | `O(1)` | `O(1)` | Front of list readily available |
| Pop front when non-empty | `O(1)` | `O(1)` | Must check empty |
| Append at end | `O(n)` without tail pointer; `O(1)` with one | `O(1)` via `T.prev` | Pointers and invariants differ |
| Remove from back | Usually `O(n)` if only last node known, not predecessor | `O(1)` | Doubly linked list has `prev` |
| Insert after a known node | `O(1)` | `O(1)` | Excludes locating the node |
| Delete a known data node | Needs predecessor, so may search `O(n)` | `O(1)` | Difference mainly due to `prev` link |
| Traverse all elements | `O(n)` | `O(n)` | Must skip sentinel nodes |

**Memory:** adding one or two sentinels adds **`O(1)` nodes per list**. Total memory remains `O(n)` for `n` data nodes, though `prev`/`next` pointers, separate allocations, and cache locality can make a doubly linked list use more RAM than a dynamic array holding the same elements.

With very many **small lists** (e.g., millions of buckets, each with a few elements), two dummy nodes per list can incur noticeable overhead. You can consider shared sentinels in purpose-built structures, index-based head/tail representations, or arrays if operations allow. **Never carelessly share a mutable sentinel node across independent lists**, as doing so will corrupt links.

## 10. Application Example: LRU Cache with Hash Table and Doubly Linked List

An **LRU (least recently used) cache** needs two capabilities:

- Fast element lookup by key.
- On access, move that element to the front of a "most recently used" list; when full, evict the last "least recently used" element.

A common design pairs a **hash table** `key → node` with a **doubly linked list** having two sentinels:

```text
Fast lookup:
hash_table[key] ──────────────► Node of key

List ordered by recency:
H ⇄ [most recently used] ⇄ ... ⇄ [least recently used] ⇄ T
```

Steps for accessing an existing key:

1. Use the hash table to find the node, **expected `O(1)`** assuming proper hash distribution.
2. **Detach the node** from its old position by linking its two neighbors, `O(1)`.
3. **Attach the node right after `H`**, `O(1)`.
4. When over capacity, take `T.prev` as the oldest node, detach it, and delete the corresponding key from the hash table.

Here sentinels ensure "move to front" and "evict back" share the exact same formula even when the cache contains only one element. **Total lookup and update time is typically expected `O(1)`**, though still subject to hash table assumptions and memory allocation/management costs.

This design also illustrates combining two structures: the hash table provides **key-based access**, while the doubly linked list provides **reordering given a known node**. Using only a list forces `O(n)` key lookup; using only a hash table provides no convenient LRU ordering.

## 11. Common Mistakes to Avoid

### 11.1. Treating Sentinels as Real Data

A buggy loop may process `H`/`T` as elements, corrupting `size` or returning a bogus value. Always traverse from `H.next` up to **before `T`**, or from `S.next` up to **before `S`** in a circular list.

### 11.2. Deleting a Sentinel When the List Is Empty

In a two-sentinel doubly linked list, when empty `H.next is T`. If `pop_front` blindly calls `UNLINK(H.next)`, it accidentally deletes `T`. Always check `is_empty()` before popping; node deletion functions should also guard boundaries.

### 11.3. Confusing a Dummy Tail with a Pointer to the Last Data Node

Node `T` is a **marker**. In a singly linked list, inserting before `T` still requires knowing the predecessor; in a doubly linked list, you can read `T.prev`. Do not deduce `O(1)` tail deletion merely from "having a dummy tail."

### 11.4. Wrong Order of Link Assignments

Modifying `left.next` before saving a reference to `right`, or forgetting to update `right.prev`, can break the list or create inconsistent bidirectional links. Save necessary references first, update both directions, and check invariants.

### 11.5. Distinguishing Nodes by a Special Value

Suppose the sentinel has `value = None`. A data element might also hold `None`. Checking `node.value is None` to decide when to stop causes premature termination; check **`node is sentinel`**.

### 11.6. Reusing a Deleted Node or a Node from Another List

After unlinking a node, the old pointer can become invalid or point to a node no longer in the structure. If inserting/deleting through a node-accepting API, manage **ownership**, node state, and preconditions. This is especially crucial in C/C++ and manually memory-managed code.

### 11.7. Traversing a Circular List with `current != null`

In a circular sentinel list, there is typically **no `null` on the traversal path**. The loop must stop upon returning to the **sentinel**, or it may loop infinitely.

### 11.8. Ignoring Concurrent Operations

Sentinels are a **representation technique**, not a synchronization lock. Two threads mutating concurrently can lose link updates or observe intermediate states. If concurrent access is needed, select an appropriate locking strategy or concurrent data structure.

## 12. How to Verify Invariants During Development

For a two-sentinel doubly linked list, you can design a checker function (suitable for tests or debug mode):

```text
CHECK_LIST(H, T, size):
    assert H.prev == null
    assert T.next == null
    assert H.next != null
    assert T.prev != null

    count = 0
    previous = H
    current = H.next

    while current != T:
        assert current != null
        assert current.prev == previous
        assert previous.next == current
        count = count + 1
        assert count <= size   // Catch cycles/size errors within bound
        previous = current
        current = current.next

    assert previous.next == T
    assert T.prev == previous
    assert count == size
```

This checker costs **`O(n)`** when the structure is valid. Do not run the full check after every `O(1)` operation on a performance-critical path unless debugging overhead is acceptable. If data is severely corrupted or references are invalid, low-level runtimes may fault before raising an `assert` message.

**Test scenarios to include:**

1. Initialize empty, call `is_empty()`, iterate the empty list, and attempt `pop`/`popleft`.
2. Add a single element via `append` and via `prepend`; check both `H.next` and `T.prev`.
3. Add multiple elements, delete front, middle, and back nodes, returning to an empty list.
4. Insert and delete `None` values: sentinels remain identified by identity.
5. Delete the same node twice, delete a node from another list, and attempt to delete a sentinel: all must be rejected.
6. For circular lists, check `S.next is S` and `S.prev is S` when empty, and traverse all `size` elements before returning to `S`.

## 13. Choosing the Right Design for Your Problem

| Requirement | Design worth considering | Why |
| --- | --- | --- |
| Singly linked, frequent front insert/delete | One dummy head | Fewer `head` update branches, cost of one control node |
| Singly linked, need clear stop marker | Dummy head and optionally dummy tail | Traverse to marker by identity, though predecessor is still needed for insert/delete |
| Doubly linked, frequent both-end insert/delete | Two sentinels `H/T` | Front/back always have neighbors, shared link-update formula |
| Circular doubly linked, want one common marker | One self-pointing sentinel `S` when empty | Symmetric invariants and one fewer control node |
| Frequent indexed access | Dynamic array | Usually `O(1)` for indexed reads, good memory locality |
| Only append back and pop front (FIFO) | Circular queue / deque | Avoids per-node allocation overhead with an appropriate representation |
| Key lookup and `O(1)` node repositioning | Hash table + doubly linked list with sentinels | Combines key lookup with node reordering |

There is no single best representation for every case. Sentinels trade **one or two auxiliary nodes and rules to protect them** for more uniform invariants. For millions of tiny lists, auxiliary node cost can matter; for update-heavy algorithms with many edge cases, the simplicity and correctness gains are often worthwhile.

## 14. Self-Check Exercises

**Exercise 1 — Identifying roles.** Consider `H → A → B → T` in a singly linked list. Which nodes are counted in `size`? How does `T` differ from a `tail` pointer holding the address of `B`?

**Exercise 2 — Empty list.** Write the `next` and `prev` equalities when a two-sentinel doubly linked list is empty. Explain why `pop_front` must not call `UNLINK(H.next)` without checking emptiness first.

**Exercise 3 — Tracing operations.** Start with `H ⇄ T`, then execute `append(3)`, `prepend(2)`, `append(5)`, delete the node containing `3`, and `pop()`. Draw the structure after each operation and compute the corresponding `size`.

**Exercise 4 — Complexity.** Why is `remove_node(X)` in a doubly linked list with `prev` `O(1)` when `X` is known, whereas `remove_value(v)` can still require `O(n)`? Using a singly linked list with only a dummy head, what changes?

**Exercise 5 — Circular single sentinel.** Given node `S` with `S.next = S.prev = S` when empty, write pseudocode to append node `X` at the end. What is the correct stopping condition to traverse all elements?

**Exercise 6 — Accidental sharing bug.** Two independent lists share **the exact same `S` object** as a circular sentinel and both modify `S.next` and `S.prev`. Why can operations on the first list corrupt the second list?

**Exercise 7 — LRU design.** A cache uses a hash table for `key → node` lookups and a doubly linked list to track recency order. State the steps when accessing an existing key, the steps when capacity is exceeded, and the role of `H/T` in each step.

**Exercise 8 — Trade-off analysis.** A system creates millions of lists, each typically holding 0 to 2 elements. Compare using two sentinels against using small arrays or sentinel-free lists in terms of RAM, allocation count, operation simplicity, and complexity to maintain.

### Hints to Check Selected Exercises

- **Exercise 1:** only `A` and `B` are data, `size = 2`; `T` is a fixed dummy node at the end, whereas `tail` pointing to `B` is merely a reference to the last data node.
- **Exercise 2:** `H.next is T`, `T.prev is H`; in the non-circular variant `H.prev is None` and `T.next is None`. Never unlink `T` when empty.
- **Exercise 4:** `UNLINK` modifies a fixed number of links; searching by value must traverse in the worst case. A singly linked list needs the **predecessor** to detach a node without breaking links.
- **Exercise 5:** insert `X` between `S.prev` and `S`; traverse from `S.next` and stop when `current is S`.

## 15. Takeaways

**A dummy head** creates a node before the first element; **a dummy tail** creates an endpoint marker; **a sentinel node** uses a special node to represent boundaries and unify update rules. In a doubly linked list with two sentinels, every valid data node has both `prev` and `next`, so inserting or deleting at the front, middle, or back uses the same neighbor-splicing formula. A circular doubly linked list can use **a single self-pointing sentinel when empty**. These auxiliary nodes clarify invariants but do not by themselves speed up value search; choosing a structure still depends on **operation patterns, memory overhead, allocation counts, and program correctness**.
