# Inserting and Deleting a Node in a Doubly Linked List Given a Reference

A **doubly linked list** stores elements as **nodes**, where each node knows both the node immediately before it and the node immediately after it. Thanks to these two links, once we hold a **valid reference to a node**, we can insert a new node right before or after it, or delete that node itself, using only a **constant number of link reassignments**.

The crucial point is the condition **"once we have a reference"**. Finding the target node in an arbitrary list can take `O(n)`, yet **the structural update operation once the position is known** can be `O(1)`. Separating these two parts of the cost avoids misjudging the advantages of linked lists.

This lesson belongs to the **Linked Lists** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/memory cost analysis to select the right structure. This lesson dives into **node insertion/deletion in doubly linked lists**, emphasizing pointer invariants, reference preconditions, node lifetimes, and practical costs.

## 1. Learning Objectives

After this lesson, you can:

1. Describe a node's `value`, `prev`, and `next` layout and the roles of `head` and `tail`.
2. State bidirectional link invariants and check them after every update.
3. Insert before or after a **known** node using a number of link assignments independent of `n`.
4. Delete a **known** node without having to search for its predecessor.
5. Correctly handle empty lists, single-node lists, head nodes, tail nodes, and sentinel nodes.
6. Distinguish the cost of **locating a node** from the cost of **modifying links**, and understand the limits of `O(1)` claims.
7. Recognize when a reference becomes invalid, and how to avoid double deletion or corrupting the list.

## 2. Structure and Invariants of a Doubly Linked List

A node typically has the form:

```text
┌──────────────────────────┐
│ prev │ value │ next      │
└──────────────────────────┘
```

In a three-node list `A`, `B`, `C`:

```text
head                                        tail
 ↓                                           ↓
┌───┐   next   ┌───┐   next   ┌───┐
│ A │ ───────▶ │ B │ ───────▶ │ C │
└───┘ ◀─────── └───┘ ◀─────── └───┘
          prev             prev

A.prev = null                     C.next = null
A.next = B; B.prev = A
B.next = C; C.prev = B
```

Here, `head` is the reference to the first node and `tail` is the reference to the last node. In an implementation **without sentinel nodes**, an empty list satisfies `head = tail = null`.

### Critical Invariants

Assume nodes are validly linked and the list forms no cycle along `next`:

1. For every node `x` with `x.next = y` not `null`, we must have **`y.prev is x`**.
2. For every node `x` with `x.prev = p` not `null`, we must have **`p.next is x`**.
3. If the list is non-empty: `head.prev = null` and `tail.next = null`.
4. Following `next` links from `head` must reach `tail` after exactly `size` nodes if the structure stores `size`.
5. A node must not appear twice simultaneously in the same link chain; **relinking a node already belonging to the list** must follow a dedicated move operation.

Invariants 1–2 are the foundation for `O(1)` insertion/deletion: from the current node, we find **both direct neighbors** without traversing from the start of the list.

## 3. What Does "Having a Reference" Mean?

Suppose we have a variable `node` pointing or referring to **the exact node** to operate on. That node must be:

- **Alive:** its storage has not been freed and the object's lifetime has not ended.
- **Currently belonging to the right list:** not a detached node, a node from another list, or a sentinel node forbidden from modification.
- **Having consistent links:** `prev` and `next` satisfy the structure's invariants.
- **Permitted to be modified:** no ownership rule, synchronization lock, or API restriction forbids mutation at that moment.

The reference may be a node pointer in C/C++, a node object in Python, or a valid container iterator allowing operations at a known position. A **reference to a value** is not always enough: an API may need a pointer/iterator referring to the *node* in order to access links and identify the position.

For example, if you only know "delete the value `42`" without holding a reference to the node containing that value, the list may still need an **`O(n)` sequential search**. Once the node is found, the structural deletion step is `O(1)`.

## 4. Inserting a Node Immediately After a Known Node

Suppose we want to insert a new node `X` **after `B`** in the chain `A ⇄ B ⇄ C`. Let:

- `p`: the known node, here `B`.
- `q = p.next`: the node right after `p`, here `C`.
- `x`: the new node **not yet belonging to the list**.

```text
Before:
A ◀──▶ B ◀──▶ C
        p       q

After:
A ◀──▶ B ◀──▶ X ◀──▶ C
        p       x       q
```

Updates when `q` exists:

```text
q = p.next
x.prev = p
x.next = q
p.next = x
q.prev = x
```

If `p` is the last node so `q = null`, there is no `q.prev` to update; instead we must set `tail = x`. General pseudocode for a list **without sentinels**:

```text
insert_after(list, p, x):
    require p belongs to list, x is detached
    q = p.next

    x.prev = p
    x.next = q
    p.next = x

    if q != null:
        q.prev = x
    else:
        list.tail = x

    list.size += 1
```

**Why is this correct?** Before insertion, the edge `p ↔ q` represents two matching links. After insertion, it is replaced by `p ↔ x ↔ q`. Every adjacent pair still satisfies `next.prev` and `prev.next`. If `p` was tail, `x` becomes the new tail, and `x.next = null`.

**Cost:** only a few pointer-field reads/writes, hence **`O(1)` for linking** when `p` is known. If node `x` must be **allocated**, there is additional allocation and value-initialization cost, which depends on the language, allocator, and element type; in basic models this is usually treated as constant time for fixed-size nodes.

### Important Rule on Update Order

Always **save `q = p.next` before modifying `p.next`**; overwriting `p.next` too early without saving `q` can lose the path to the rest of the list. In a program where allocation/initialization can fail, **fully prepare the new node before linking it in** to reduce the risk of leaving the list in a half-updated state.

## 5. Inserting a Node Immediately Before a Known Node

To insert `X` before node `B` in `A ⇄ B ⇄ C`, we directly read `p = B.prev`. This is the advantage of a **doubly** linked list: there is no need to go back to `head` to find the node preceding `B`.

```text
Before:
A ◀──▶ B ◀──▶ C
p       q

After:
A ◀──▶ X ◀──▶ B ◀──▶ C
p       x       q
```

Pseudocode for a sentinel-free list:

```text
insert_before(list, q, x):
    require q belongs to list, x is detached
    p = q.prev

    x.prev = p
    x.next = q
    q.prev = x

    if p != null:
        p.next = x
    else:
        list.head = x

    list.size += 1
```

When `q` was the first node, `p = null` and we must update `head = x`. Afterward `x.prev = null`; the head invariant is preserved.

**Link-update cost:** `O(1)`; the result does not depend on the current number of nodes. Neither `insert_before` nor `insert_after` needs to shift elements in bulk as when inserting into the middle of a contiguous array.

## 6. Deleting a Node Given a Reference

Suppose we need to remove `B` from `A ⇄ B ⇄ C`. Because `B` has `prev = A` and `next = C`, we connect the two neighbors directly to each other:

```text
Before:
A ◀──▶ B ◀──▶ C
        x

After:
A ◀──────────▶ C       B (detached from the list)
```

Let `x` be the node to remove, `p = x.prev`, and `q = x.next`:

```text
remove(list, x):
    require x belongs to list and x is not a sentinel
    p = x.prev
    q = x.next

    if p != null:
        p.next = q
    else:
        list.head = q

    if q != null:
        q.prev = p
    else:
        list.tail = p

    x.prev = null
    x.next = null
    list.size -= 1

    // After this step, x is detached from list.
    // Who is responsible for destroying/freeing x depends on the ownership contract.
```

For a middle node, we only change `p.next` and `q.prev`. If `x` is the first node, we update `head`; if `x` is the last node, we update `tail`. If `x` is the **only node**, both `head` and `tail` become `null`.

Note: **detaching a node from the list** and **destroying/freeing the node object** are related actions, not identical ones. In C/C++ with exclusive ownership, deletion usually frees the node after unlinking. In Python, an external variable may still reference the detached node object; memory is reclaimed only when the memory manager determines no relevant references remain.

For structures storing values with complex destructors, **`O(1)` link updates** do not mean the entire cost of destroying all resources inside the value is guaranteed to be `O(1)`.

## 7. Why Isn't a Singly Linked List Like a Doubly Linked List?

In a **singly linked list**, each node only has `next`. If we are given a **reference to node `B`** without a reference to the **preceding node `A`**, deleting `B` itself normally requires finding `A` from `head`, costing `O(n)` in the worst case.

```text
Singly linked list:
head
 ↓
A ───▶ B ───▶ C ───▶ null
        ↑
     know B, don't know A

Doubly linked list:
A ◀──▶ B ◀──▶ C
        ↑
     know B ⇒ read B.prev to get A
```

There is a trick specific to certain singly linked lists: **copy the value/content of the next node into the current node and delete the next node**. However, this trick **does not actually delete the exact referenced node object**; it changes logical identity, cannot be used when deleting the last node, and can break other references or invariants. Therefore, one should not use that trick to claim "deleting any arbitrary known node" in a singly linked list is always `O(1)`.

In a doubly linked list, `prev` adds per-node memory overhead and link-maintenance work, in exchange for supporting `O(1)` deletion of a known node directly.

## 8. Two Ways to Handle Head/Tail Nodes: Null Checks or Sentinels

In the pseudocode above, we had to check branches `p = null` and `q = null` to update `head`/`tail`. Another design uses **two sentinel nodes**:

- `head_sentinel` is a dummy node placed before the first element.
- `tail_sentinel` is a dummy node placed after the last element.
- Sentinel nodes **are not user data** and must not be deleted like ordinary nodes.

```text
Empty list:
HEAD ◀────────▶ TAIL
(dummy)          (dummy)

Populated list:
HEAD ◀──▶ A ◀──▶ B ◀──▶ C ◀──▶ TAIL
(dummy)                        (dummy)
```

With sentinels, every real data node has **two non-null neighbors**. Consequently, the same insertion/deletion logic works for the first node, middle nodes, and the last node; only their `prev`/`next` values differ.

Suppose we need to insert `x` between two adjacent nodes `left` and `right`:

```text
link_between(left, right, x):
    require left.next == right and right.prev == left
    require x is not linked into a list

    x.prev = left
    x.next = right
    left.next = x
    right.prev = x
```

For a linked data node `x`:

```text
unlink(x):
    require x is a real node in this list

    x.prev.next = x.next
    x.next.prev = x.prev
    x.prev = null
    x.next = null
```

These two core functions need no special boundary branches. `head_sentinel.next` is the first node or `tail_sentinel` if empty; `tail_sentinel.prev` is the last node or `head_sentinel` if empty. Checks for "which list does it belong to" and "has the node already been detached" still belong in the public interface layer.

## 9. Python Implementation with Sentinels and Node References

The example below illustrates **nodes carrying `prev`/`next`**, two sentinels, and rejecting operations on **detached nodes** or **nodes from another list**. The `owner` field serves as a membership marker maintained by the class, allowing `O(1)` membership verification in the example.

```python
class Node:
    __slots__ = ("value", "prev", "next", "owner")

    def __init__(self, value, owner):
        self.value = value
        self.prev = None
        self.next = None
        self.owner = owner


class DoublyLinkedList:
    def __init__(self):
        self.head = Node(None, self)  # Head sentinel.
        self.tail = Node(None, self)  # Tail sentinel.
        self.head.next = self.tail
        self.tail.prev = self.head
        self.size = 0

    def _require_member(self, node):
        if (not isinstance(node, Node)
                or node.owner is not self
                or node is self.head
                or node is self.tail):
            raise ValueError("Invalid node for this list")

    def _insert_between(self, left, right, value):
        # Called internally only when left and right are currently adjacent.
        new_node = Node(value, self)
        new_node.prev = left
        new_node.next = right
        left.next = new_node
        right.prev = new_node
        self.size += 1
        return new_node

    def append(self, value):
        return self._insert_between(self.tail.prev, self.tail, value)

    def prepend(self, value):
        return self._insert_between(self.head, self.head.next, value)

    def insert_after(self, node, value):
        self._require_member(node)
        return self._insert_between(node, node.next, value)

    def insert_before(self, node, value):
        self._require_member(node)
        return self._insert_between(node.prev, node, value)

    def remove(self, node):
        self._require_member(node)
        left = node.prev
        right = node.next

        left.next = right
        right.prev = left
        self.size -= 1

        node.prev = None
        node.next = None
        node.owner = None  # Old reference is no longer a node of the list.
        return node.value

    def values(self):
        cursor = self.head.next
        while cursor is not self.tail:
            yield cursor.value
            cursor = cursor.next


items = DoublyLinkedList()
a = items.append("A")
c = items.append("C")
b = items.insert_after(a, "B")
print(list(items.values()))   # ['A', 'B', 'C']

print(items.remove(b))        # B
print(list(items.values()))   # ['A', 'C']
print(items.size)             # 2

try:
    items.remove(b)           # Must not delete a second time.
except ValueError as error:
    print(error)              # Invalid node for this list
```

### What the Example Guarantees

- `append`, `prepend`, `insert_after`, `insert_before`, and `remove` update a **constant number of links**, hence `O(1)` in the node-operation model.
- `values()` must visit every element, taking `O(n)` for a full traversal.
- `size` is updated in `O(1)` after each change, so reading `size` requires no recounting.
- Checking `owner is self` prevents operating on detached references and most cross-list mistakes, provided callers do not manually tamper with internal node fields.
- After `remove`, node `b` may still exist in Python because variable `b` still holds a reference; however `b.owner = None`, so it is **no longer valid as a list node**.

This is **educational data structure code** with no locking for concurrent access. The `Node` and `DoublyLinkedList` classes are written in Python for observability; assigning `prev`/`next` from external code or manually editing `owner` can break invariants. A production library typically **encapsulates** internal state and defines the supported operations explicitly.

## 10. Seeing Both O(1) Costs and Often-Omitted Costs

Suppose the list has `n` nodes:

| Operation | Required reference already held? | Typical cost |
|---|---|---|
| Insert after a known node | Yes | `O(1)` link updates |
| Insert before a known node | Yes | `O(1)` link updates |
| Remove a known node itself | Yes | `O(1)` link updates |
| Insert at front when storing `head` or sentinel | Have front position | `O(1)` |
| Insert at end when storing `tail` or sentinel | Have back position | `O(1)` |
| Search for a node with value `v` from front | No | `O(n)` worst case |
| Access "`i`-th element" from front | No reference to `i`-th node | `O(n)` worst case |
| Traverse all nodes | No specific position needed | `\Theta(n)` |
| Delete all nodes and reclaim structure | Must process every node | `O(n)` traversal/destruction steps, if destroying each node is `O(1)` |
| Check membership by **traversing from head** | No owner metadata | `O(n)` |
| Check membership using **properly maintained owner** | Have owner metadata | `O(1)` |

`O(1)` conclusions on insertion/deletion **do not include** the cost of searching for a node by value if the node has not been located yet. They also assume no non-constant work arises from copying large values, allocating nodes, running destructors, or scanning to check membership.

A program repeatedly doing "find element equal to `42` then delete" may still take **`O(n)` each time** because of the search step. Yet a program that already holds handles to elements—such as when pairing with a **hash map mapping key → node**—can find a key in expected `O(1)` and then delete the node in `O(1)`; the map must stay synchronized with the list on every change, and hash map costs must be included.

## 11. Stale References, Ownership, and Freeing Nodes

When `remove(x)` finishes, we must distinguish:

1. **State in the list:** `x` is no longer part of a valid `prev`/`next` chain.
2. **Object lifetime:** does `x` still exist in memory?
3. **Ownership:** who is responsible for reclaiming or reusing `x`'s storage?

In the Python example, an external variable `x` can keep the object alive after unlinking, while `owner` is cleared to reject a second operation. In C/C++, if the list manages nodes via dynamic allocation and `remove` frees the node, **any pointer or reference to the freed node becomes invalid**; reusing it can cause **use-after-free**, and freeing it again can cause **double free**.

### Common Mistakes

| Mistake | What breaks? | How to prevent |
|---|---|---|
| Updating `p.next` only, forgetting `q.prev` | Two directions point inconsistently | Always update both links of adjacent node pairs |
| Inserting a node already in the list again | Creates repeated links or unwanted cycles | Only insert new/detached nodes; use a dedicated move operation |
| Deleting head/tail while forgetting `head`/`tail` | Boundary references become stale | Handle boundary branches or use two sentinels |
| Deleting a sentinel | Loses frame structure | Forbid sentinel deletion in public API |
| Deleting an already detached node | `prev`/`next` are no longer valid | Check membership state; invalidate handles |
| Deleting a node belonging to another list | Corrupts both lists | Check owner or enforce preconditions |
| Using a node pointer after `free`/`delete` | Use-after-free | Never reuse; design clear ownership |
| Scanning the whole list on every "delete" to locate the node | Time becomes `O(n)` | Pass the right reference/iterator; use metadata if fast verification is needed |

In systems with **node pools** or memory reuse, stale pointers are even riskier: an address can be reused for a different node. Designs requiring durable handles often use **IDs/generations** or validity checks rather than relying solely on raw addresses.

## 12. Moving a Known Node to Another Position

Insertion and deletion can be combined to **reposition** a known node without allocating a new node. For example, to move `B` right after `D`:

```text
Initially:
A ◀──▶ B ◀──▶ C ◀──▶ D

Detach B:
A ◀──▶ C ◀──▶ D       B (unlinked)

Relink after D:
A ◀──▶ C ◀──▶ D ◀──▶ B
```

If both `B` and `D` belong to the **same list** and neither is a sentinel:

1. Check `B is D`: moving a node after itself is a no-op.
2. Check if `B` is already immediately after `D`: also a no-op.
3. Detach `B` by connecting `B.prev` with `B.next`.
4. Splice `B` after `D` by updating the four links at the new position.

The number of modified pointer fields is constant, so **moving a node within the same list is `O(1)`** given two valid references. `size` does not change. Avoid inserting a node while it is still linked at its old position, as doing so easily forms cycles and drops intermediate nodes.

**Moving between two lists** requires additional rules on ownership and membership. If the structure stores `node.owner`, moving a node must update `owner` and `size` on both lists. For moving **one node**, the number of updates can still be `O(1)`; for moving **a range of many nodes**, updating `owner` on every node can take `O(k)` even though rewiring the two ends of the range takes only `O(1)`.

## 13. Application: LRU Cache and Doubly Linked Lists

A classic example needing **deletion or movement of a node given a reference** is a **Least Recently Used (LRU)** cache. The cache typically maintains:

- **A hash map:** maps `key → node` in the doubly linked list, to quickly find the node for a key.
- **A doubly linked list:** orders nodes by recency of use, e.g., front of the list is most recently used, back is least recently used.

When successfully reading an existing key:

1. Look up the corresponding node in the hash map, **expected `O(1)`** under assumptions on hash function and load factor.
2. Detach the node from its old position in the doubly linked list, **`O(1)`**.
3. Place that same node at the front of the list, **`O(1)`**.

When the cache is full and must evict an item, it takes the last node `tail.prev` (if using sentinels), removes it from the list in `O(1)`, and removes the corresponding key from the hash map in **expected `O(1)`**.

```mermaid
flowchart TD
    A["Request key"] --> B{"Key in hash map?"}
    B -->|"Yes"| C["Get node reference"]
    C --> D["Detach node from old position"]
    D --> E["Attach node to front of doubly linked list"]
    B -->|"No"| F["Create data and new node"]
    F --> G["Add to front and update hash map"]
    G --> H{"Over capacity?"}
    H -->|"Yes"| I["Delete last node and matching hash entry"]
    H -->|"No"| J["Done"]
    E --> J
    I --> J
```

The lesson here is **combining two data structures with complementary strengths**. A doubly linked list by itself does not find keys quickly, and a hash map by itself does not maintain LRU ordering with simple link updates. Holding references from the hash map to the exact nodes allows common operations to achieve **expected `O(1)` time**. If strict memory bounds matter, hash map metadata, two pointers per node, and key/value storage must also be counted.

## 14. C++ `std::list`: Iterators Are Known Positions

In the C++ standard library, `std::list<T>` is a doubly linked list. Calling `insert` and `erase` **at an already-held valid iterator** has `O(1)` complexity for a single element.

```cpp
#include <iostream>
#include <list>

int main() {
    std::list<int> numbers{10, 20, 30};

    auto it = numbers.begin();
    ++it;                          // it points to element 20.

    auto inserted = numbers.insert(it, 15); // Insert 15 before 20.
    auto following = numbers.erase(it);     // Erase 20, returns iterator to 30.

    // DO NOT use it after erase: iterator is invalidated.
    std::cout << *inserted << " " << *following << '\n'; // 15 30

    for (int value : numbers) {
        std::cout << value << " "; // 10 15 30
    }
}
```

Here, incrementing the iterator `++it` merely illustrates obtaining the second position in a small example. In a long list, if you have to **traverse to obtain an iterator to the target position**, locating the position still takes `O(n)` time.

In `std::list`, inserting an element generally **does not invalidate iterators/references to existing elements**; erasing an element invalidates iterators/references **to the erased element itself**. Do not reuse `it` after `erase(it)`. `erase` returns an iterator to the following element to make continuing traversal convenient.

Some libraries support `splice`, allowing nodes to be transferred between positions without copying values. However, `splice`'s complexity rules depend on the overload and relationship between lists, so read the specific API contract rather than assuming every range transfer is `O(1)`.

## 15. Concurrency and Atomicity of Link Updates

The insertion/deletion operations just learned perform **multiple pointer writes**. In a single-threaded program, steps can run sequentially in exact order; in a multi-threaded program, however, another thread can observe a **half-updated state** without synchronization.

For instance, when deleting `B` from `A ⇄ B ⇄ C`, the first thread may have written `A.next = C` before writing `C.prev = A`. A second thread walking backward links at that instant would see an inconsistent structure.

Therefore, **`O(1)` in pointer assignments does not mean the operation is atomic or thread-safe**. If multiple threads operate concurrently, locks or concurrent algorithms with dedicated protection and memory reclamation mechanisms are needed. For lock-free lists, node lifetime safety can also require techniques like hazard pointers or epoch-based reclamation; ordinary pseudocode cannot simply be applied.

## 16. Verification Checklist When Writing Insertion/Deletion

When implementing a new doubly linked list, you can verify in order:

1. **Define the contract:** does the operation take a node reference or a value to search? Is the node guaranteed to belong to the right list?
2. **Choose the boundary model:** `head`/`tail` with `null`, or two sentinels?
3. **Save neighbors before editing:** capture `p = x.prev` and `q = x.next` so links are not lost.
4. **Update both directions:** after insertion/deletion, ensure for every adjacent pair `a.next = b` that `b.prev = a`.
5. **Update metadata:** `size`, `head`, `tail`, and `owner` if present.
6. **Specify lifetime:** is the removed node freed, transferred in ownership, or only detached from the list?
7. **Account for true cost:** separate locating time, value allocation/destruction, and link-update time.
8. **Test edge cases:** empty list, single node, insert before head, insert after tail, delete head/tail, double delete, node from another list.

### Some Testable Invariants

For a list **using two sentinels**:

- `head.prev is None` and `tail.next is None`.
- `head.next.prev is head` and `tail.prev.next is tail`.
- Traversing from `head.next` via `next` reaches `tail` after exactly `size` data nodes.
- For every data node `node`, both `node.prev.next is node` and `node.next.prev is node` hold.
- After `remove(node)` succeeds, `node.owner` is no longer the old list (if owner metadata is used), and a second deletion is rejected.

Checking the **entire list** after every update costs `O(n)`; this is very useful during development and debugging, though if executed after **every operation in production**, you can no longer call the overall operation `O(1)`. Analysis must include all verification work actually executed.

## 17. Applied Exercises

**Exercise 1 — Middle insertion.** List `A ⇄ B ⇄ C`; you already hold reference `p` to `B`. Write the values of the four links that must be updated when inserting a new node `X` after `B`.

**Hint:** Save `q = B.next` (i.e., `C`), set `X.prev = B`, `X.next = C`, `B.next = X`, and `C.prev = X`.

**Exercise 2 — Insert before head.** A sentinel-free list currently has `head = tail = A`. Insert `X` before `A`: what become `head`, `tail`, and the link fields?

**Hint:** `X.prev = null`, `X.next = A`, `A.prev = X`, `head = X`; `tail` stays `A`, `A.next = null`.

**Exercise 3 — Delete the only node.** In a sentinel-free list, only node `N` exists. After `remove(N)`, what must `head` and `tail` equal?

**Hint:** Both become `null`, `size` drops from 1 to 0; `N` must be unlinked and its lifetime handled per contract.

**Exercise 4 — Complexity comparison.** There are `n` nodes and you must delete a node containing key `k`. (a) Only `head` is held; (b) a handle to the exact node is already held; (c) a hash map `key → node` is available. Analyze the cost.

**Hint:** (a) search `O(n)` then unlink `O(1)`, total `O(n)`. (b) unlink `O(1)`. (c) hash map lookup **expected `O(1)`** and unlink `O(1)`, while updating the hash map per contract.

**Exercise 5 — Spot the bug.** The snippet below deletes middle node `x`:

```text
x.prev.next = x.next
// forgot to update x.next.prev
```

**Hint:** Traversing via `next` may skip `x`, but the node on the right still keeps `prev` pointing back to `x`; the bidirectional invariant is broken. Must update `x.next.prev = x.prev`.

**Exercise 6 — Stale reference.** `remove(x)` succeeded; another component still holds `x`. May that component continue calling `insert_after(x, v)`?

**Hint:** No. `x` is no longer a valid node in the list; under manual memory management, it may have been freed. In Python, the object may still live, yet `owner`/links have been cleared. A fresh valid handle or a clearly designed re-attachment protocol for detached nodes is required.

**Exercise 7 — Frequent move-to-front.** An application frequently moves accessed nodes to the front of a list. Why is a doubly linked list paired with a hash map better than using only a singly linked list?

**Hint:** The hash map yields the node reference in **expected `O(1)`**, and the doubly linked list reveals both neighbors so detaching/attaching is `O(1)`. With a singly linked list, knowing only the node without its predecessor may force searching again for the preceding node.

## 18. Summary

**A doubly linked list trades one extra `prev` link per node to support efficient bidirectional updates.** When holding a valid reference to the target node, inserting before/after or deleting a node needs only a **constant number of link assignments**, giving an **`O(1)` update cost** in the standard model.

That complexity carries **preconditions**: the node must be alive, belong to the right list, have valid links, and require no traversal to locate. When only a search value is known, total time can still be `O(n)`. After the operation, maintain `next.prev` and `prev.next` invariants, properly handle `head`/`tail` or sentinels, update `size`, and clearly define the lifetime of the removed node.

Mastering these conditions helps you not only implement doubly linked lists accurately, but also understand why they suit **LRU caches, node queues, and structures needing movement at known positions**, as well as when **dynamic arrays, hash tables, or other structures** are a more sensible choice.
