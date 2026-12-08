# Head Pointer, Tail Pointer, and Empty List Invariants

A linked list is often described by nodes connected through a `next` field. However, many bugs occur in the **two pointers managing the entire list**: `head` (start of the list) and `tail` (end of the list), especially when the list is empty or has just been reduced to a single node. For example, after removing the last element from a queue, if you only set `head = null` and forget to set `tail = null`, the next insertion might access an invalid tail pointer or make the new node unreachable from the front of the list.

This lesson belongs to the **Linked Lists** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. Within the scope of building foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, we will describe **invariants**, correctly implement operations on singly and doubly linked lists, and analyze **time and memory** costs. The focus is on the question: in each state, where must `head` and `tail` point, and in what order should they be updated so no nodes are lost?

## 1. Nodes, List Head, and List Tail

In a **singly linked list**, each node contains data and a reference to the next node:

```text
             ┌────────────┐     ┌────────────┐     ┌────────────┐
head ──────► │ A | next ──┼────►│ B | next ──┼────►│ C | null   │
             └────────────┘     └────────────┘     └────────────┘
                                                  ▲
tail ──────────────────────────────────────────────┘
```

- **`head`:** reference to the **first node**, where list traversal begins.
- **`tail`:** reference to the **last node**, convenient for appending at the end.
- **`next`:** link from a node to the node immediately following it. For an **acyclic (non-circular)** singly linked list, `tail.next = null`.
- **`size` or `length` (if stored):** the number of nodes actually belonging to the list.

A list object only needs to store `head` to traverse all nodes. Also storing `tail` acts as an **auxiliary index to the end of the list**: trading one extra reference in memory for the ability to append a node at the end in `O(1)`, provided `tail` is always accurate.

Nodes do not need to reside contiguously in memory like elements of an array. Accessing `node.next` follows a **reference**, making it impossible to directly compute the address of the `i`-th node from `head`.

### 1.1. Which Nodes Actually Belong to the List?

In a singly linked list model **without sentinel nodes**, we adopt the convention: the nodes belonging to the list are those reachable by starting at `head` and following `next` until `null`. A node allocated by the program that has not yet been linked from `head` **does not yet belong to the list**, even though it may be held in a temporary variable.

This leads to two simultaneous requirements:

1. Every node intended to belong to the list lies on a single linked chain starting from `head`.
2. `tail` must be the exact last node **of that chain**. It is not enough for `tail` to point to "some node with `next = null`" if that node is unreachable from `head`.

## 2. Invariants of an Empty List

For a singly linked list **without a sentinel node**, the standard representation for an empty list is:

```text
head ──► null
tail ──► null
size = 0
```

**Empty invariant:**

\[
size = 0
\iff head = null
\iff tail = null.
\]

Stated in terms of practical checks:

- If `size == 0`, then **both `head` and `tail` must be `null`**.
- If `head == null`, then **`tail == null` and `size == 0`**.
- If `tail == null`, then **`head == null` and `size == 0`**.

In the empty state, you must not dereference `head.next`, `tail.next`, `head.value`, or `tail.value`: these references do not point to any node.

### 2.1. A List with Exactly One Node

```text
head ──┐
       ▼
     ┌────────────┐
     │ A | null   │
     └────────────┘
       ▲
tail ──┘

size = 1
```

When there is only one node, **`head is tail`** (both pointers refer to the same node object), and `head.next == null`. This is an important boundary: removing from the front is also removing from the back, and inserting at the front is also inserting at the back.

### 2.2. A List with Two or More Nodes

```text
head → [A] → [B] → [C] → null
                       ▲
                      tail

size = 3
```

In a normal linear singly linked list, `head` and `tail` are two distinct nodes if `size >= 2`. Starting from `head`, it must be possible to reach `tail` by following `next` links.

### 2.3. Complete Set of Invariants

| Invariant | Meaning | Violation example |
| --- | --- | --- |
| `size >= 0` | Logical node count is non-negative | List becomes empty yet `size` is still decremented |
| `size == 0 ⇔ (head == null and tail == null)` | No "ghost" head/tail pointers kept in the empty state | `head = null`, `tail` still points to old node |
| `size > 0 ⇒ head != null, tail != null` | Non-empty list must have a front and a back | `size = 1` but `tail = null` |
| `size == 1 ⇒ head is tail` | Both ends point to the same node | `tail` points to a node outside the list |
| `tail.next == null` when non-empty | Chain terminates properly without forming a loop | Forgetting to set `next` of the new node to `null` |
| Traversing `next` from `head` visits exactly `size` nodes ending at `tail` | No lost nodes, no external nodes attached, no cycles | Missing link connection or mismatched `size` |

**Scope note:** the invariants above apply to a **non-circular singly linked list without sentinels**. Circular lists or lists with sentinel nodes have different empty representations, which will be examined in section 8. Do not mechanically apply the `head == null` condition to every variant.

## 3. State Transitions: Empty, Single-Node, Multi-Node

To avoid missing edge cases, divide operations into cases based on the **number of nodes before modification**.

| Operation | Before operation | After operation | What must be updated |
| --- | --- | --- | --- |
| `append(A)` | Empty | 1 node | `head = tail = A` |
| `append(B)` | 1 node `A` | `A → B` | `A.next = B`, then `tail = B` |
| `prepend(C)` | `A → B` | `C → A → B` | `C.next = head`, `head = C` |
| `pop_front()` | `C → A → B` | `A → B` | `head = C.next`; `tail` unchanged |
| `pop_front()` | 1 node `B` | Empty | `head = tail = null` |
| `clear()` | Any | Empty | Invalidate/free nodes per ownership model; set `head = tail = null`, `size = 0` |

A visual illustration:

```text
[empty] ──append(A)──► [A] ──append(B)──► [A] → [B]
   ▲                    │                    │
   └──pop_front()───────┘                    │ pop_front() removes A
                                             ▼
                                            [B]
                                             │ pop_front() removes B
                                             ▼
                                          [empty]
```

Appending when empty is a separate branch: **you cannot call `tail.next = newNode` if `tail == null`**. Similarly, when removing the last remaining node, you must reset **both pointers** to the empty state.

## 4. Algorithms for Operations with `head` and `tail`

Set `newNode.next = null` before linking when appending at the end. The pseudocode below uses `null` to mean "no node" and only considers a linear singly linked list.

### 4.1. Append: `append(value)`

```text
newNode = Node(value, next=null)

if head == null:          # List is currently empty
    head = newNode
    tail = newNode
else:
    tail.next = newNode   # Link after the old tail
    tail = newNode        # Update the new tail

size = size + 1
```

**Linking order is critical.** In the non-empty branch, you must record the link from the old `tail` to the new node **before changing `tail`**. If you assign `tail = newNode` first and then execute `tail.next = newNode`, you will create a self-loop `newNode.next = newNode` and lose the connection from the old list.

Time complexity: **`O(1)`** per append when a valid `tail` is already maintained; one new node requires `O(1)` memory. Allocation cost may depend on the actual allocator, but in standard data structures models it is counted as a constant-time operation.

### 4.2. Prepend: `prepend(value)`

```text
newNode = Node(value, next=head)

if head == null:
    tail = newNode      # Empty case: new node is also the tail

head = newNode
size = size + 1
```

The operation only updates a few references, so it is **`O(1)`**. When the list already has nodes, `tail` **does not change**; when the list is empty, `tail` must be updated because it now has one node.

### 4.3. Remove from Front: `pop_front()`

```text
if head == null:
    report empty list error

oldHead = head
head = oldHead.next
size = size - 1

if head == null:
    tail = null         # Just removed the only node

detach oldHead from the rest and handle lifecycle if needed
return oldHead.value
```

Removing from the front is **`O(1)`**. If you forget the `if head == null: tail = null` branch, after removing the last node, `tail` may still point to a node no longer in the list. In languages with manual memory management, that pointer can also become **dangling** if the node has been freed.

### 4.4. Remove from Back: `pop_back()` on a Singly Linked List

```text
if head == null:
    report empty list error

if head == tail:         # Only one node
    oldTail = tail
    head = null
    tail = null
else:
    previous = head
    while previous.next != tail:
        previous = previous.next

    oldTail = tail
    previous.next = null
    tail = previous

size = size - 1
handle oldTail lifecycle
return oldTail.value
```

In a singly linked list, even with `tail`, we **do not immediately know the node preceding `tail`**. Therefore, removing from the back of a multi-node list must traverse from `head` to find `previous`: **`O(n)`** in the general case. Having `tail` makes **appending** fast, but **does not automatically make removing from the back** fast.

### 4.5. Do Not Forget Value-Based Deletion

When removing a node in the middle, we link `previous.next = current.next`. If `current` is the **last node**, we must also update `tail = previous`. If `current` is also `head`, that is the front-deletion branch; if there is only one node, both ends become `null`.

Never modify only the predecessor/successor link and leave the old `tail` dangling outside the list. After every deletion, verify that **`tail` is still reachable from `head`**.

## 5. Illustrative Python Implementation

The following example implements a singly linked list with both `head` and `tail`. In Python, `None` is the value corresponding to `null`. Public methods preserve the invariants upon completion; `validate()` can be called during development to check the entire chain.

```python
class Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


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

    def prepend(self, value):
        node = Node(value, self.head)
        if self.head is None:
            self.tail = node
        self.head = node
        self.size += 1

    def pop_front(self):
        if self.head is None:
            raise IndexError("empty list")

        old_head = self.head
        self.head = old_head.next
        self.size -= 1

        if self.head is None:
            self.tail = None

        old_head.next = None  # Detach the old node from the remaining chain
        return old_head.value

    def pop_back(self):
        if self.head is None:
            raise IndexError("empty list")

        if self.head is self.tail:
            value = self.head.value
            self.head = None
            self.tail = None
            self.size = 0
            return value

        previous = self.head
        while previous.next is not self.tail:
            previous = previous.next

        value = self.tail.value
        previous.next = None
        self.tail = previous
        self.size -= 1
        return value

    def to_list(self):
        values = []
        current = self.head
        while current is not None:
            values.append(current.value)
            current = current.next
        return values

    def validate(self):
        """Check invariants, O(n); do not call on the hot path."""
        if self.size == 0:
            assert self.head is None and self.tail is None
            return True

        assert self.size > 0
        assert self.head is not None and self.tail is not None
        assert self.tail.next is None

        count = 0
        last = None
        current = self.head
        while current is not None:
            count += 1
            assert count <= self.size, "incorrect size or cycle detected"
            last = current
            current = current.next

        assert count == self.size
        assert last is self.tail
        assert (self.head is self.tail) == (self.size == 1)
        return True


items = SinglyLinkedList()
assert items.validate()                # Empty

items.append("A")
assert items.head is items.tail        # Single node
assert items.validate()

items.append("B")
items.prepend("C")
assert items.to_list() == ["C", "A", "B"]
assert items.validate()

assert items.pop_front() == "C"
assert items.pop_back() == "B"
assert items.pop_front() == "A"
assert items.head is None and items.tail is None
assert items.size == 0
assert items.validate()                # Back to empty state
```

In the code above, `append`/`prepend`/`pop_front` update a fixed number of pointers, so the link-manipulation part is `O(1)`. `pop_back` needs to scan to the second-to-last node, so it is `O(n)` when there are multiple nodes; `to_list` and `validate` are both `O(n)`. `validate` is a development-time check tool; if called after **every** `append`, the total time for a sequence of insertions could become `O(n^2)` because each call must traverse to verify.

**On encapsulation:** the example exposes `head`, `tail`, and `next` for direct observation. In a real API, external code should be restricted from modifying links directly; all modifications must go through methods that preserve invariants.

## 6. Proving Correctness Using Invariants

The structure can be proven always valid by **induction on the number of operations**.

**Base case:** upon initialization, `head = tail = None` and `size = 0`; all empty-list invariants hold.

**Inductive step:** assume the list is valid prior to the operation.

1. **`append` when empty:** the new node has `next = null`; both `head` and `tail` are set to that node and `size` is incremented by one. Valid single-node state.
2. **`append` when non-empty:** the old `tail` is the last node and `tail.next = null`. Setting `tail.next = newNode`, updating `tail` to the new node with `next = null`, and incrementing count by one yields a chain from `head` with one added node at the end.
3. **`prepend`:** the new node points to the old `head`; after updating `head`, all old nodes remain reachable. If previously empty, `tail` is set to the new node; if non-empty, the old `tail` remains the end.
4. **`pop_front`:** advances `head` to the next node; count decreases by one. If no nodes remain, `tail = null`; if nodes remain, the old `tail` stays on the chain.
5. **`pop_back`:** with one node, sets both pointers to null; with multiple nodes, finds the second-to-last node, sets `previous.next = null`, and `tail = previous`.

Each case preserves the set of invariants; therefore by induction, after **any valid sequence of operations**, the list never enters a half-empty state or loses nodes.

This explanation assumes operations are single-threaded or synchronized, and each allocation succeeds or raises an error before mutating the structure. If multi-threaded or if exceptions occur mid-update across multiple steps, synchronization rules and state recovery guarantees must be added.

## 7. Comparing Storing One End vs. Both Ends

| Operation | Storing `head` only | Storing `head` + `tail` | Notes |
| --- | --- | --- | --- |
| Check empty | `O(1)` | `O(1)` | `head == null` |
| Peek first node | `O(1)` | `O(1)` | Valid only when non-empty |
| Peek last node | `O(n)` if searching needed | `O(1)` | `tail` is an index to the end |
| Insert at front | `O(1)` | `O(1)` | Update `tail` if previously empty |
| Insert at back | `O(n)` when traversal needed | `O(1)` | Condition: `tail` is accurate |
| Remove from front | `O(1)` | `O(1)` | Set `tail = null` when removing last node |
| Remove from back | `O(n)` | `O(n)` | Singly linked list lacks backward link to penultimate node |
| Search by value | `O(n)` | `O(n)` | `tail` does not replace a hash table/search index |
| Metadata memory | `O(1)` | `O(1)` | Adds one `tail` reference; `n` nodes still cost `O(n)` |

Storing `tail` is especially useful when the structure is used as a **queue**: appending at the back (*enqueue*) and removing from the front (*dequeue*) are both `O(1)` in a singly linked model with constant-time node allocation. Conversely, a **stack** that only pushes and pops at the front (LIFO) typically does not need `tail`; `head` alone suffices for `O(1)` `push/pop`.

## 8. Doubly Linked Lists, Circular Lists, and Sentinels

There is no single "empty" representation applicable to every variant. When changing the model, you must **redefine the invariants** accordingly.

### 8.1. Doubly Linked List

Each node has both `prev` and `next`:

```text
null ← [A] ⇄ [B] ⇄ [C] → null
         ▲             ▲
        head          tail
```

Invariants of a linear doubly linked list without sentinels:

- Empty: `head = tail = null`, `size = 0`.
- Single node: `head is tail`, with `head.prev = null` and `tail.next = null`.
- Non-empty: `head.prev = null`, `tail.next = null`.
- For every adjacent pair of nodes `u, v`, if `u.next is v` then `v.prev is u`, and vice versa.

Thanks to `tail.prev`, removing from the back can be done in **`O(1)`**:

```text
if tail == null:
    report empty list error

oldTail = tail
tail = oldTail.prev

if tail == null:
    head = null               # Just removed the only node
else:
    tail.next = null

oldTail.prev = null
oldTail.next = null
size = size - 1
```

In return, each node needs an additional `prev` reference, and mid-list insertions/deletions must update **both directions**. In complexity terms, this is still `O(n)` memory for `n` nodes, though with a larger memory constant than a singly linked list.

### 8.2. Circular Linked List

In a **circular singly linked list without sentinels**, the last node points back to the first:

```text
head → [A] → [B] → [C]
        ▲             │
        └─────────────┘
                     tail
```

If there are no nodes, we can still adopt the convention `head = tail = null`. However, **when non-empty**, the invariant must be `tail.next is head`, **not** `tail.next == null`. With a single node, `head is tail` and `head.next is head`.

Because following `next` never encounters `null`, traversal loops must stop upon returning to `head` or after counting `size` nodes. Using a linear list's `while current != null` loop here will loop infinitely on a valid circular list.

### 8.3. Sentinel / Dummy Node

Some implementations keep **a dummy node at the front** even when the list is empty. In a singly linked list model using a head sentinel and a tail pointer:

```text
Empty:
head ──► [SENTINEL | next=null]
tail ───────────────────┘  (tail is head)
size = 0
```

Here `head` is never `null`. The empty invariant **becomes** `head.next == null`, `tail is head`, and `size == 0`. When elements exist, `head` still points to the sentinel, `head.next` points to the **first data node**, and `tail` points to the last data node.

Another doubly linked list design uses **two sentinels (head and tail)**, such that when empty, `head.next is tail` and `tail.prev is head`. Sentinels reduce boundary branches in certain insertions/deletions, but you cannot directly apply the `head == null` or `head is tail` rules of a sentinel-free model.

**Before writing code, choose one model and stay consistent.** Mixing sentinel-list invariants with algorithms written for sentinel-free lists immediately causes bugs in the empty case.

## 9. Common Bugs and How to Spot Them

### 9.1. Forgetting to Update `tail` After Removing the Only Node

```text
Before: head ─► [A | null] ◄─ tail, size=1
Wrong:  head = null; size=0; tail still points to A
Right:  head = null; tail = null; size=0
```

If a subsequent insertion only checks `tail != null` and links `tail.next = B`, `B` will be unreachable from `head`. In manual memory management systems, if `A` has been freed, `tail` can become a *dangling pointer*.

### 9.2. Updating `tail` Too Early When Appending

```text
Wrong:
    tail = newNode
    tail.next = newNode  # Self-loop, not linked from old tail

Right:
    oldTail.next = newNode
    tail = newNode
```

In the empty-list branch, both head and tail roles must be assigned to the new node. In the non-empty branch, the reference to the old tail must not be lost before linking.

### 9.3. Removing the Last Element While Keeping `tail` Pointing to the Detached Node

If you delete the last element by setting `previous.next = null` without updating `tail = previous`, `tail` is no longer reachable from `head`. Checking `tail.next == null` is **not sufficient** to catch this bug; you must traverse from `head` and verify that the last node encountered is `tail`.

### 9.4. Confusing Two Types of Comparison

- `head is tail` or comparing **node/pointer identity**: can be used to tell whether a sentinel-free, non-circular list has exactly one node.
- `head.value == tail.value`: only compares **data values**, saying nothing about the node count. Two distinct nodes can hold the same value.

For instance, the list `[5] → [5]` has `head.value == tail.value`, yet `head` and `tail` are two different nodes.

### 9.5. Using Links of a Removed Node

After detaching a node from the list, external references may still hold that node. In garbage-collected languages, the node is not necessarily reclaimed while other references remain; in C/C++, accessing a pointer to `free/delete`d memory can cause *use-after-free*. Deallocation rules must match ownership and lifetime, rather than relying solely on `size` having decreased.

### 9.6. Mid-Operation Updates in Multi-Threaded Environments

For example, `append` on a non-empty list requires two steps: `oldTail.next = newNode` and `tail = newNode`. If another thread observes the list between those two steps without synchronization, it may see a transient state violating invariants. The simple list in this lesson is **not thread-safe** if multiple threads read/write concurrently; locks or dedicated verified concurrent algorithms are required.

## 10. Verification and Memory Evaluation

An invariant verification function for use during development:

1. If `size == 0`, verify both `head` and `tail` equal `null`.
2. If `size > 0`, verify both pointers are non-`null` and `tail.next == null`.
3. Traverse from `head`, counting nodes, ensuring the visited count does not exceed `size` (to detect cycles or count mismatches early).
4. Ensure the traversal meets **exactly `size` nodes** and the final node is `tail`.
5. If `size == 1`, verify `head is tail`; if `size >= 2`, verify they are distinct.

The cost of a full check is **`O(n)` time, `O(1)` auxiliary memory** if using only a counter and a traversal pointer. Do not put it on the hot path if you want to keep `append` at `O(1)`.

### 10.1. Memory Cost of `head` and `tail`

Assume each node holds a value and a `next` reference; the list adds two references `head` and `tail`, and a `size` counter. For `n` nodes:

- List object metadata: **`O(1)`**.
- Total space storing nodes and references: **`O(n)`**.
- Adding `tail` only increases the metadata constant, without changing overall asymptotic complexity.

In GC languages like Python, when `head` is set to `None` and no strong references to the nodes remain, they become eligible for collection. In manually allocated C/C++, setting `head = tail = nullptr` **does not automatically `delete` the nodes**: losing the path to them before freeing can cause memory leaks. When calling `clear` on a list owning native nodes, you must traverse and free each node or use appropriate ownership/RAII mechanisms; the cleanup work may take **`O(n)`**.

Even in GC runtimes, setting two pointers to `None` is `O(1)` in terms of structure reference updates, but **you should not conclude that the total cost of resource reclamation is always `O(1)`**; object reclamation work may happen immediately or later depending on the runtime.

## 11. Applications: Queues, Stacks, and Task Queues

Suppose a learning platform uses a singly linked queue to process grading requests in arrival order:

```text
Initially:
head = tail = null

enqueue(job-A):
head ──┐
       ▼
     [job-A | null]
       ▲
tail ──┘

enqueue(job-B):
head → [job-A] → [job-B | null] ← tail

dequeue():
head → [job-B | null] ← tail

dequeue():
head = tail = null
```

Here `enqueue` appends after `tail` and `dequeue` removes from `head`. Both operations are **`O(1)`** with a singly linked list storing both `head` and `tail`. The transition from one task down to empty is the most critical boundary condition of `dequeue`.

In a stack, the rule is last-in, first-out: `push` inserts at the **head** and `pop` removes from the **head**. `tail` is not needed for these two primary operations; if `tail` is still maintained, it must be updated in the empty/single-node states according to the same invariants.

When a system needs fast task lookup by ID, a linked list only offers `O(n)` linear search. You can combine it with a **hash map** `id → node`, though then deletions must update both the hash map and the list. That is another secondary invariant, not solved merely by having `head` and `tail`.

## 12. Practice Exercises with Hints

**Exercise 1.** A list is initially empty. Perform `append(10)`, `append(20)`, `prepend(5)`, `pop_front()`, `pop_front()`, `pop_front()` in sequence. After each step, write down `head`, `tail`, and `size`.

*Hint:* `[] → [10] → [10,20] → [5,10,20] → [10,20] → [20] → []`. When only `[20]` remains, `head is tail`; after the last removal, both are `null`.

**Exercise 2.** Why is `tail = node; tail.next = node` not a valid way to append a new node to a non-empty list?

*Hint:* It fails to update `next` of the **old last node** and also creates a self-loop on the new node. You must link from the old tail first, then update `tail`.

**Exercise 3.** If a singly linked list has both `head` and `tail`, is `pop_back` guaranteed to be `O(1)`?

*Hint:* No. To update `tail`, you need the second-to-last node. A singly linked list does not store `prev`, so you usually have to walk from `head`, taking `O(n)`.

**Exercise 4.** A queue just removed its only element: `head = null`, `size = 0`, yet `tail` still points to the old node. Identify the broken invariants and a bug that could occur on the next `enqueue`.

*Hint:* Both the empty invariant and `tail` reachability are broken. If the code links via `tail.next`, the new node becomes unreachable from `head`, or accesses a dangling pointer if the old node was freed.

**Exercise 5.** Compare the empty conditions of (a) a sentinel-free singly linked list, (b) a singly linked list with a head sentinel and `tail=head` when empty, and (c) a sentinel-free circular singly linked list.

*Hint:* (a) `head=tail=null`; (b) `head` points to the sentinel, `head.next=null`, `tail=head`; (c) can be `head=tail=null` when empty, but when non-empty `tail.next=head`.

**Exercise 6.** Write a `validate()` method for a singly linked list using `head, tail, size`. Why must the method verify that **the last node reached by traversal is `tail`**, rather than just checking `tail.next == null`?

*Hint:* A wrong `tail` could still be an isolated node with `next == null`. Traversing from `head` detects a `tail` not on the chain, lost nodes, and `size` mismatches.

## 13. Key Takeaways

- For a **non-circular, sentinel-free singly linked list**, the empty state has `head = tail = null` and `size = 0`; the single-node state has `head is tail` and `tail.next = null`.
- `head` is the **start of the traversal path**; `tail` is an **index to the last node**. When non-empty, the last node reachable from `head` must be `tail`.
- **`append`** links from the old `tail` before updating `tail`; when empty, sets both `head` and `tail` to the new node.
- **`pop_front`** must reset `tail` to `null` if the removed front node was the last node.
- Storing `tail` enables **`O(1)`** appending, but **does not enable `O(1)` tail removal** in a singly linked list; a doubly linked list with `prev` is needed for that.
- **Sentinels and circular lists have different empty and termination invariants**; always determine the variant before applying `null` conditions.

Whenever writing any linked list operation, test the three cases—**empty**, **single-node**, and **multi-node**—and check `head`, `tail`, the link chain from start to end, and `size` simultaneously. This is a simple yet effective invariant-based approach to keep lists correct, avoid losing nodes, and clarify the cost of each operation.
