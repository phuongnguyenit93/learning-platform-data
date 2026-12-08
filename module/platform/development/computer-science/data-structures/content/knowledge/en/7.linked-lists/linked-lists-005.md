# Deleting the Head, Deleting After a Node, and Limitations When Only the Target Node Is Known

In a **singly linked list**, elements do not have to lie contiguously in memory. Each **node** contains data and a `next` link to the following node. Therefore, deletion is unlike an array: there is no need to shift elements in bulk, yet we must update **the exact link pointing to the removed node**.

This lesson belongs to the **Linked Lists** chapter of the data structures module. We will clarify three easily confused cases: **deleting the head node**, **deleting the node right after a known node**, and **deleting when given only the target node itself**. From there, we determine preconditions, invariants, operational limits, and time/memory costs. These principles also help when choosing linked lists versus arrays, stacks, queues, hash tables, trees, heaps, and graphs based on practical needs.

After this lesson, you can:

1. Describe changes to `head`, `tail`, `next`, and `size` upon deletion.
2. Perform front deletion and deletion after a known node in **O(1)**, under explicitly stated assumptions.
3. Explain why **knowing only a pointer to the node to delete** is insufficient to delete every node of a singly linked list in O(1).
4. Distinguish the trick of **copying data from the next node** from actually removing the exact node object.
5. Choose an appropriate handling strategy when external references exist, `tail/size` metadata is present, or memory deallocation is required.

## 1. Singly Linked List Model and Invariants

Consider a list containing four nodes with values A, B, C, D:

```text
head                                         tail
 │                                            │
 ▼                                            ▼
[ A | next ] ──→ [ B | next ] ──→ [ C | next ] ──→ [ D | null ]

size = 4
```

Here, **head** is the reference to the first node, **tail** is the reference to the last node (if the structure stores it), and **size** is the number of nodes reachable from head by following `next`. In an acyclic linear singly linked list, the invariants are typically:

- **Empty list:** `head = null`, `tail = null`, `size = 0`.
- **Non-empty list:** both `head` and `tail` are non-null, `size ≥ 1`.
- **Last node:** `tail.next = null`.
- **Ordered connectivity:** starting from `head`, following `next` visits exactly `size` distinct nodes and then reaches null, with no cycles.
- **Logical values and order:** deleting an element must leave all other elements in their previous order, unless the specification allows reordering.

A node can be conceptually implemented as:

```python
class Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node
```

**Distinguishing nodes and values:** two nodes can hold the same value 7 yet still be two **distinct node objects**. If external code holds a reference to a specific node, replacing data inside that node is not equivalent to deleting that exact node as requested.

### Modifying Pointers vs. Finding the Position

In a singly linked list, from node P we know `P.next`, yet normally **do not know which node points to P**. Only when holding a reference to the structure's `head`, to the **predecessor node**, or to the **link slot itself** pointing to the target can we directly update the link to the target.

| Given information | What can be done immediately | What is missing |
| --- | --- | --- |
| Authority to update `head` | Delete the head node directly | No need to search for a node before head |
| Valid node P and `P.next` | Delete the node **after P** directly | No need to search for the node before target |
| Only node X to delete | Can read `X.next` | Unknown which link points to X; hard to unlink X properly |
| `head` and target X | Traverse to find X's predecessor | Usually costs O(n) time |

## 2. Deleting the Head Node: Update `head` First

Let `delete_front()` be the operation that deletes the first node and returns its value. If the list is non-empty, it can be done in three steps:

1. Save `old_head = head` to retain the node to be removed.
2. Assign `head = old_head.next` to advance the list's front to the next node.
3. Decrement `size` by one; if `head == null`, set `tail = null`. Finally free or detach the old node per the memory management mechanism.

```text
Before:
head ──→ [ A ] ──→ [ B ] ──→ [ C ] ──→ null
tail ──────────────────────▲
size = 3

After delete_front() (returns A):
         head
          │
          ▼
         [ B ] ──→ [ C ] ──→ null
                    ▲
                   tail
size = 2

Node [ A ] is detached from the logical list.
```

The operation updates a **constant number of links/metadata**, without walking past B or C, so it takes **O(1) time** and **O(1) auxiliary memory**, assuming destroying a node/element costs constant time.

### Two Important Edge Cases

**Empty list:** there is no node to delete. The API must specify returning a "none" result, reporting an error, or raising an exception; never access `head.next` when `head` is null.

**Single-node list:** after deletion, **both head and tail must be set to null**, with `size = 0`:

```text
Before: head, tail ──→ [ A | null ]     size = 1
After:  head = null, tail = null        size = 0
```

Forgetting to update `tail` leaves behind a **stale tail reference** even though the list is empty. Later `append` operations relying on `tail` may link onto a detached or freed node.

### Brief Specification for `delete_front`

| Component | Rule |
| --- | --- |
| Precondition for success | List is non-empty and structural invariants hold |
| Result | Value of the front node prior to deletion |
| Postcondition | Size decreases by 1; head points to the formerly second node or null |
| Invariants to preserve | Valid tail; tail.next = null; remaining list preserves order |
| Cost | O(1) time and O(1) auxiliary memory, excluding complex data destruction |

If an algorithm is only **passed a copy of the head pointer** without authority to update the caller-owned head, reassigning a local variable cannot make the caller see the new head. In C, you must **return the new head** or pass `Node **head` (a pointer to the head variable); in an object class, you can update `self.head`.

## 3. Deleting the Node After a Known Node

Given a node P **confirmed to belong to the list**, `delete_after(P)` aims to remove **P.next**, the node immediately following P.

```text
Before:

head ──→ [ A ] ──→ [ B ] ──→ [ C ] ──→ [ D ] ──→ null
                     ▲          ▲
                     P       victim=P.next

After delete_after(P), returns C:

head ──→ [ A ] ──→ [ B ] ──────────────→ [ D ] ──→ null
                     ▲
                     P
```

Steps to perform:

1. Verify P is valid and `P.next` is not null.
2. Save `victim = P.next`.
3. Update link: `P.next = victim.next`.
4. If `victim == tail`, update `tail = P`.
5. Decrement `size`; detach/free `victim` per memory rules, returning its value if the API requires.

There is no need to know **the node before P**, because we already have the `P.next` link to modify. There is no need to traverse the rest of the list. Cost is **O(1)** assuming P is already available, valid, and belongs to the right list.

**Important condition:** `P.next` must exist. If P is itself the last node, **there is no node after P to delete**. Whether P belongs to the list being operated on must also be guaranteed by a **precondition** or another verification mechanism.

### When the Deleted Node Is `tail`

```text
Before:
head ──→ [ A ] ──→ [ B ] ──→ [ C | null ]
                     ▲          ▲
                     P         tail

After delete_after(P):
head ──→ [ A ] ──→ [ B | null ]
                     ▲
                  P = tail
```

If you only update `P.next` without changing `tail`, the list viewed from head may still look right, yet tail metadata is wrong. Therefore, the O(1) complexity of deleting after a node applies **in full** only when the operation has authority to update the structure's metadata, if such metadata exists.

## 4. Sample Python Implementation: Keeping `head`, `tail`, and `size` Synchronized

The following example uses an acyclic singly linked list. `append` merely builds test data, while the two primary operations are `delete_front` and `delete_after`.

```python
class Node:
    def __init__(self, value):
        self.value = value
        self.next = None


class SinglyLinkedList:
    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def append(self, value):
        node = Node(value)
        if self.head is None:
            self.head = node
            self.tail = node
        else:
            self.tail.next = node
            self.tail = node
        self.size += 1
        return node

    def delete_front(self):
        if self.head is None:
            raise IndexError("List is empty")

        victim = self.head
        self.head = victim.next
        if self.head is None:
            self.tail = None
        self.size -= 1

        victim.next = None    # Detach the old node from the link chain
        return victim.value

    def delete_after(self, predecessor):
        # Precondition: predecessor is a node belonging to this list.
        if predecessor is None or predecessor.next is None:
            raise IndexError("No following node exists")

        victim = predecessor.next
        predecessor.next = victim.next
        if victim is self.tail:
            self.tail = predecessor
        self.size -= 1

        victim.next = None    # Detach node, avoid retaining tail via victim
        return victim.value

    def values(self):
        current = self.head
        while current is not None:
            yield current.value
            current = current.next


items = SinglyLinkedList()
for value in ["A", "B", "C", "D"]:
    items.append(value)

print(items.delete_front())       # A
print(list(items.values()))       # ['B', 'C', 'D']

print(items.delete_after(items.head))  # C
print(list(items.values()))            # ['B', 'D']

print(items.delete_after(items.head))  # D (currently tail)
print(items.tail.value, items.size)    # B 1

print(items.delete_front())            # B
print(items.head, items.tail, items.size)  # None None 0
```

**Why not verify that `predecessor` belongs to the list?** Checking whether an arbitrary reference lies on the chain starting from head simply requires traversing the list in **O(n)**. The code above adopts a **precondition contract**: the caller only passes a node belonging to the right list and still valid. If that is not guaranteed, the operation could modify a chain outside the list and corrupt `size/tail`.

In Python, breaking links does not necessarily free the node object immediately: a node with references from elsewhere can stay alive. In C/C++ with dynamic allocation, the program must free the deleted node properly and avoid using pointers to freed memory afterward.

## 5. Given Only the Node to Delete: Why Can't We Always Delete in O(1)?

This is the key distinction between **deleting after a node** and **deleting a given node**.

Given the list:

```text
head ──→ [ A ] ──→ [ B ] ──→ [ C ] ──→ [ D | null ]
                     ▲
              only given X=B
```

To **truly remove B from the chain**, we must make node A point to C: `A.next = C`. Yet from **only pointer X=B**, a singly linked list only tells us `B.next = C`; it **does not provide the link A.next**. Without head, predecessor, or a reverse index, we cannot find and update the link from A solely by following `next` from B.

The situation is even clearer for the **last node**:

```text
head ──→ [ A ] ──→ [ B ] ──→ [ C | null ]
                                  ▲
                             only have X=C
```

To remove C, we must set `B.next = null`. Yet C does not know who B is and `C.next` is null, so there is no next node for any replacement trick. **There is no general O(1) algorithm** to properly remove every node from a singly linked list given only a pointer to the node to delete, without access to the link pointing to it.

### Common Trick: Copy the Next Node Into the Current Node

When X is **not the last node** and the structure does not require preserving **node identity**, you may encounter this approach:

1. Take `successor = X.next`.
2. Copy successor's data into X.
3. Set `X.next = successor.next`.
4. Remove successor from the chain.

```text
Before, caller gives X=B:
head ──→ [ A ] ──→ [ B ] ──→ [ C ] ──→ [ D ] ──→ null
                     ▲          ▲
                     X       successor

After copying C's data into X and bypassing successor:
head ──→ [ A ] ──→ [ C ] ─────────────→ [ D ] ──→ null
                     ▲
              still the old node object X
```

This **deletes X's logical value by replacing it with the next node's data**, while **the physically unlinked node object is successor**, not X. With small data types, it can run in **O(1)** under tight assumptions; however, it is **not equivalent** to deleting the exact node object if other places hold references to X or successor.

Example of a function **illustrating the limitations**, suitable only for a bare singly linked list with `value`, `next` fields and no `tail/size` metadata to update:

```python
def overwrite_with_successor(node):
    """Only simulates logical value removal; requires node.next to exist."""
    if node is None or node.next is None:
        raise ValueError("Not applicable to the last node")

    successor = node.next
    node.value = successor.value
    node.next = successor.next


# Example: A -> B -> C -> D; holding a reference to B.
a, b, c, d = (Node(x) for x in ("A", "B", "C", "D"))
a.next, b.next, c.next = b, c, d
overwrite_with_successor(b)

print(a.value, a.next.value, a.next.next.value)  # A C D
print(b is a.next)  # True: old node B is still in the chain
print(c is b.next)  # False: old node C was bypassed
```

**Do not call this function on the `SinglyLinkedList` class from the previous section:** that class stores `tail` and `size`. A node reference alone is insufficient to reliably update that metadata; the trick breaks invariants without extra context. The code above also does not ensure removing all external references to successor.

### Limitations That "Copying the Next Node" Cannot Solve

| Real condition | Problem |
| --- | --- |
| X is the **last node** | `X.next = null`; no successor exists to copy from. |
| Structure stores **tail** and successor is tail | Afterward, tail still references the detached successor node; tail must be updated, yet there is no access to the list object. |
| Structure stores **size** | Node count drops, yet size metadata is not updated given only X. |
| Elsewhere holds pointers/references to X | X still exists yet its content became successor's; identity/meaning changed. |
| Elsewhere holds pointers to successor | Successor was bypassed from the chain; in C, if freed, external pointers become dangling pointers. |
| Payload owns resources or cannot be copied | Overwriting can leak, misallocate/mis-destroy, or violate object contracts. |
| Values tied to node address (ID, handle, callback, index key) | Copying value does not properly migrate external references/identities to the new node. |

Therefore, in a public API, **never promise "O(1) deletion of any node given only that node"** without stating these limitations. In particular, this trick cannot solve **deleting the last node**.

## 6. When You Must Delete the Exact Known Node, What Should You Do?

### Approach 1: Have `head` and Traverse to Find Predecessor

With access to head, we can walk from the front until finding node P such that `P.next is target`, then invoke delete-after-P logic. If target is head itself, use `delete_front`.

```python
def delete_exact_node(items, target):
    """Delete the exact object target from SinglyLinkedList."""
    if target is None or items.head is None:
        raise ValueError("Node is not in the list")

    if items.head is target:
        return items.delete_front()

    predecessor = items.head
    while predecessor is not None and predecessor.next is not target:
        predecessor = predecessor.next

    if predecessor is None:
        raise ValueError("Node is not in the list")

    return items.delete_after(predecessor)
```

Here `is` compares **node object identity**, avoiding confusion between two nodes with equal values. Finding predecessor may walk nearly the entire list, so the operation is **O(n)** worst case; once found, updating links takes only O(1).

If target is not in the list, the scan stops at null and raises an error. You cannot count the whole deletion as O(1) just because `predecessor.next = target.next` takes constant time.

### Approach 2: Store the Predecessor or the Link Slot Pointing to Target

When an algorithm already holds `predecessor` (and target is `predecessor.next`), deleting the true target takes O(1). An API can choose to pass a **pointer to the link slot** to edit instead of passing only a pointer to the node.

In C, the following conceptual example accepts **Node \*\*link**, i.e., a pointer to the `head` variable or the preceding node's `next` field:

```c
#include <stdbool.h>
#include <stdlib.h>

typedef struct Node {
    int value;
    struct Node *next;
} Node;

bool erase_at_link(Node **link) {
    if (link == NULL || *link == NULL) {
        return false;
    }

    Node *victim = *link;
    *link = victim->next;  /* Update the exact link pointing to victim. */
    free(victim);          /* Assumes victim was allocated with malloc. */
    return true;
}

/* To delete head: erase_at_link(&head).
   To delete after P: erase_at_link(&P->next). */
```

This code illustrates the **link-rewiring mechanism**; it assumes validly allocated nodes, no external pointers used after free, and **does not manage tail/size**. If the structure has tail/size, the caller must update that metadata as in prior sections. `Node **link` provides **stronger information than just `Node *victim`**: it gives the *address of the reference currently pointing to victim*.

### Approach 3: Doubly Linked List

In a **doubly linked list**, each node has `prev` and `next`:

```text
head         prev          next                 tail
 │            ↕             ↕                    │
 ▼            ↕             ↕                    ▼
[ A ] ⇄ [ B ] ⇄ [ C ] ⇄ [ D ]
```

Given a pointer to node C belonging to the list, we can set `C.prev.next = C.next` and `C.next.prev = C.prev`, handling head/tail specially when C is at a boundary. With authority to update the owning structure and a valid node, this takes **O(1)** without searching for predecessor from the front.

In exchange, each node must store an extra `prev`, update more links, and maintain matching `next/prev` invariants. Choose a doubly linked list when the need to delete **exact nodes by handle** is frequent enough to justify the memory and management overhead.

## 7. Be Careful with Pointer Lifetimes and Memory

Deleting a node has two aspects: **detaching the node from the logical structure** and **handling the node's memory/resources**. In C/C++, a pointer to a `free`d or `delete`d node is no longer valid to dereference. In Python, an object detached from the `next` chain can still live if other references exist.

Example of front deletion in C, assuming `List` has head/tail/size and all nodes are allocated via `malloc`:

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdlib.h>

typedef struct Node {
    int value;
    struct Node *next;
} Node;

typedef struct {
    Node *head;
    Node *tail;
    size_t size;
} List;

bool pop_front(List *list, int *result) {
    if (list == NULL || result == NULL || list->head == NULL) {
        return false;
    }

    Node *victim = list->head;
    *result = victim->value;
    list->head = victim->next;
    list->size--;
    if (list->head == NULL) {
        list->tail = NULL;
    }

    free(victim);
    return true;
}

bool erase_after(List *list, Node *predecessor, int *result) {
    /* Precondition: predecessor belongs to list and is still valid. */
    if (list == NULL || result == NULL ||
        predecessor == NULL || predecessor->next == NULL) {
        return false;
    }

    Node *victim = predecessor->next;
    *result = victim->value;
    predecessor->next = victim->next;
    if (list->tail == victim) {
        list->tail = predecessor;
    }
    list->size--;

    free(victim);
    return true;
}
```

**Note:** `erase_after` does not check by itself whether predecessor belongs to list; doing so could require an O(n) traversal or a separate identity/ownership mechanism. Both functions are suitable only when nodes and the structure satisfy preconditions. Never call `free` twice on the same region, access `victim` after freeing, or use a previously held pointer to a newly deleted node.

For payloads owning separate memory (dynamically allocated strings, objects with destructors, resource-linked handles), apply the proper payload destruction/ownership-transfer policy before freeing the node. The cost of destructors or complex cleanup **is not necessarily O(1)**, even though pointer updates remain O(1).

## 8. Complexity and Preconditions Table

Let n be the number of nodes in the list; assume pointer operations and freeing a single node take constant time, excluding traversal or destroying complex payloads unless stated otherwise.

| Operation on singly linked list | Required input | Time | Auxiliary memory | Notes |
| --- | --- | --- | --- | --- |
| Delete front node | Authority to update head | **O(1)** | O(1) | Must update tail if becoming empty; decrement size. |
| Delete right after P | Valid P in list, `P.next` exists; authority to update metadata | **O(1)** | O(1) | If deleting tail, update tail = P. |
| Delete exact specified node | Have head and target | **O(n)** worst case | O(1) | Must find predecessor before relinking. |
| Delete last node given only tail | Only know tail, no predecessor | **Insufficient info to delete directly** | — | If head is held, finding predecessor takes O(n). |
| "Delete" by copying successor | Only X, `X.next` exists, no need to keep identity/metadata | Conditional **O(1)** | O(1) | Physically removes successor; inapplicable to last node or arbitrary complex payloads. |
| Delete node in doubly linked list | Valid target and authority to update owner | **O(1)** | O(1) | Must preserve both prev/next links. |

### Why Is O(1) a Conditional Conclusion?

If the business requirement is "delete task with ID T42" yet the system only stores a singly linked list in insertion order, the program still must **search for node T42**, usually O(n). Only after locating its predecessor does unlinking become O(1). With a hash table keyed by ID or a doubly linked list with handles, another design is possible, though index memory and synchronization on insert/delete must be counted.

With an n-node list, `find_predecessor` can visit nearly n nodes; the `next` updates afterward take just a few instructions. Never count only those final few instructions to claim the whole value-based deletion is O(1).

## 9. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Deleting head while forgetting empty list check | Accesses `head.next` when head is null | Check before reading head. |
| Deleting sole node without setting tail = null | Tail points to detached or freed node | After head = null, set tail = null. |
| Deleting after P when `P.next` is null | Bad access or null pointer dereference | Check existence of target node. |
| Forgetting to update tail when delete-after-P removes tail | Stale metadata; future append links astray | If `victim is tail`, set `tail = P`. |
| Decrementing size before ensuring valid node | `size` diverges from real node count | Decrement only after confirming operation can proceed. |
| Using P already deleted or from another list | Mutates wrong chain and breaks invariants | Specify and control handle lifetimes/ownership. |
| Using successor-copy trick when node identity must stay | Physically removed node is not the specified one | Use predecessor, link pointer, or doubly linked list. |
| Using pointer to victim after `free` | Use-after-free in C/C++ | Forbid old aliases and define clear ownership rules. |
| Assuming singly linked list has O(1) indexed access | Misjudges performance of finding delete site | Walking to index costs O(n); arrays have typical O(1) index access. |

### Watch Out When Multiple Threads Modify Concurrently

The algorithms above assume **one thread operates at a time**. If two threads concurrently read/write `head`, `next`, `tail`, or `size` without synchronization, invariants can break even when each function is individually correct. Concurrent or lock-free linked lists are advanced topics requiring separate proofs for atomicity, memory ordering, and node lifetimes; you cannot simply replace one pointer assignment with an atomic operation and consider it complete.

## 10. Choosing a Data Structure Based on Deletion Requirements

A singly linked list fits when algorithms work at the **front of the list**, or typically already hold the **predecessor** of the deletion site:

- **Stack using singly linked list:** `push`/`pop` at the front are usually O(1), with no capacity management like dynamic arrays.
- **Queue using singly linked list with head and tail:** dequeueing at front and enqueueing at back can both be O(1); handle transitioning to empty properly.
- **In-place filtering during traversal:** when a loop already keeps predecessor, it can delete `predecessor.next` without re-searching, provided tail/size are updated.
- **Graph adjacency lists:** a singly linked list can hold outgoing edges from a vertex; deleting an edge by ID may still require scanning the list.

If the primary need is **deleting any node supplied by handle** at an arbitrary position, consider a doubly linked list or an API returning a **handle to the preceding link**. If frequent **indexed access** is needed, arrays/dynamic arrays offer O(1) access and better memory locality; in return, deleting in the middle of an array usually shifts O(n) elements.

### Example: Filtering Out Even-Valued Nodes

Suppose we need to remove nodes with even values from the singly linked list `1 → 2 → 3 → 4 → 5`. One approach is:

1. Delete consecutive front nodes if they fail the retention condition.
2. Maintain a `predecessor` node currently remaining in the list.
3. If `predecessor.next` should be deleted, call `delete_after(predecessor)` and **keep predecessor stationary** to inspect the newly linked next node.
4. If the next node should be kept, advance `predecessor` to it.

```python
def remove_even(items):
    while items.head is not None and items.head.value % 2 == 0:
        items.delete_front()

    predecessor = items.head
    while predecessor is not None and predecessor.next is not None:
        if predecessor.next.value % 2 == 0:
            items.delete_after(predecessor)
        else:
            predecessor = predecessor.next


values = SinglyLinkedList()
for x in [1, 2, 3, 4, 5]:
    values.append(x)
remove_even(values)
print(list(values.values()))  # [1, 3, 5]
print(values.size)            # 3
```

The entire filter visits each node a bounded number of times, so it takes **O(n) time** and **O(1) auxiliary memory** (excluding payload handling), even though each deletion after a known node is O(1). This illustrates distinguishing **the cost of one unlink operation** from **the overall algorithm cost**.

## 11. Self-Check Exercises

**Exercise 1 — Front deletion on a singly linked list.** List `A → B → C` has head=A, tail=C, size=3. After `delete_front()`, what must the variables and result be?

*Answer:* Returns A; head=B, tail=C, size=2; remaining chain B → C.

**Exercise 2 — Deleting the sole node.** A list contains only A with head=tail=A and size=1. After deleting the front, may we keep tail=A?

*Answer:* No. Both must be set to head=tail=null, size=0.

**Exercise 3 — Deleting after a node.** Given `A → B → C → D`, tail=D, `P=B`. Which node does `delete_after(P)` remove, and what is the cost when P is already known?

*Answer:* Removes C, links B → D, tail remains D; O(1) time to update links and metadata.

**Exercise 4 — Deleting after P when that node is tail.** Given `A → B → C`, P=B and tail=C. What must be updated after deletion?

*Answer:* B.next=null, tail=B, size decrements by one; head remains A.

**Exercise 5 — Having only pointer X to the last node.** Why can't X itself be deleted in O(1) from a singly linked list without head, predecessor, or a link pointing to X?

*Answer:* The preceding node's next field must be modified, yet X provides no backward link and also has no successor to copy from.

**Exercise 6 — Spotting the misleading trick.** Given X=B in `A → B → C → D`, with external references to both B and C. After copying C into B and physically removing node C, was object B actually deleted?

*Answer:* No. Old node B remains in the list holding C's data; old node C was detached. External references can observe unexpected results.

**Exercise 7 — Cost comparison.** Why is `delete_after(P)` O(1), yet "delete the node with value 42" on an unindexed singly linked list usually O(n)?

*Answer:* Deleting after P already receives the link to modify. Finding the node preceding the node with 42 requires traversing to the right location, O(n) worst case.

**Exercise 8 — Choosing a structure.** A system frequently needs to delete an arbitrary node given an exact handle while preserving identities of remaining nodes. Should it use a singly linked list with the successor-copy trick or a doubly linked list?

*Answer Hint:* A doubly linked list is usually better because `prev` lets you unlink the exact node object in O(1), given authority to update head/tail/size; you must accept extra memory for backward links.

---

**Takeaway:** Deleting the head of a singly linked list is **O(1)** when `head` can be updated; deleting the node right after P is also **O(1)** when P is a valid known node and `tail/size` can be updated. Having **only a pointer to the node to delete** cannot properly unlink every node in O(1), especially the **last node**. The trick of copying data from the next node is only a conditional workaround that can break identity, ownership, or metadata. Always inspect **available inputs**, **invariants**, and **reference lifetimes** before concluding operation costs.
