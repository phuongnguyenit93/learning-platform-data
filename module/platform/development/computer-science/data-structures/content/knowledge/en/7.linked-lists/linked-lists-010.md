# Reversing a List and Safe Link Updates

Reversing a **linked list** looks simple: changing element order from **A → B → C** to **C → B → A**. Unlike an array where cells can be swapped by index, however, a linked list represents order via **references between nodes**. If you overwrite a link before saving the remaining chain, you can lose access to many nodes, create an unwanted loop, or leave **head/tail** pointing to the wrong place.

This lesson belongs to the **Linked Lists** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The focus is on reversing singly and doubly linked lists, understanding **node and link invariants**, safe pointer updates, edge cases, object lifetimes, and time/memory complexity. These principles of preserving relationships while mutating structures also help when reading algorithms for stacks, queues, hash tables, trees, heaps, and graphs.

## 1. What Should Be Reversed: Values or Links?

Consider a singly linked list:

~~~text
head
 │
 ▼
[A | next] ──► [B | next] ──► [C | null]
~~~

Each node holds data (**value**) and a **next** reference to the following node, or **null** if it is the last node. The order of the list is determined by the path from **head** through **next** links.

There are two different ideas:

1. **Reversing values:** keep links unchanged, and swap data between nodes. This can violate requirements to preserve data identity at each node and usually requires accessing the corresponding nodes.
2. **Reversing links:** keep each node object and its inner value intact, and reverse the direction of **next** so nodes appear in reverse order when traversed from **head**.

This lesson focuses primarily on **in-place pointer reversal**.

~~~text
Before:
head ──► A ──► B ──► C ──► null

After:
head ──► C ──► B ──► A ──► null

Nodes A, B, C remain the exact same objects.
The values stored inside each node do not need to change.
~~~

When an API hands out a reference to a specific node, after reversal that reference **still points to the exact same node object**, though its logical position and successor have changed. For example, node A was formerly first and becomes last.

## 2. Specification and Invariants of a Singly Linked List

Assume the list is **non-circular**, nodes are connected by **next**, and there are no sentinel nodes in the data chain:

- If empty: **head = null**; if tail is kept, **tail = null** and **size = 0**.
- If there are *n* elements: following **next** from **head** visits exactly **n distinct nodes** before reaching **null**.
- Each data node belonging to the list holds a **unique position** in the chain; there are no cycles.
- The last node has **next = null**; if the structure stores **tail**, **tail** must point to the last node.
- If **size** is stored, reversing the list does not change **size**.

Output requirements for **reverse(head)**:

1. The resulting list contains **the exact original nodes**, neither adding nor losing any node.
2. Traversal order from the new head is the **reverse of the old order**.
3. Every node is reachable from the new head, the last node points to null, and there are no unintended loops.
4. **0-node**, **1-node**, and multi-node cases all work properly.

**Specification limit:** an acyclic list-reversal algorithm cannot be applied verbatim to a circular list. On a list with a cycle, a loop waiting for **current = null** may never terminate. You must know the list kind and invariants before operating.

## 3. The Most Important Bug: Overwriting `next` Before Saving the Path

Suppose we are currently at node B in the chain **A → B → C → D** and want to flip **B.next** to point back to A.

~~~text
Before modifying:
... ──► A ──► B ──► C ──► D ──► null
                   │
                current

Wrong update before saving next node:
    B.next = A
    current = B.next

Result:
    A ◄── B       C ──► D ──► null
    No remaining path from B to C via next.
~~~

If variable **current** is the sole access path to C, overwriting **B.next** makes the algorithm forget where node C is. Simply executing **current = current.next** after flipping will send the algorithm **backward** instead of to the unprocessed node.

To avoid losing the path, follow this exact order:

~~~text
1. following = current.next   # Save path to unprocessed portion.
2. current.next = previous    # Reverse link of current node.
3. previous = current         # Extend reversed portion.
4. current = following        # Advance into unprocessed portion.
~~~

**General principle:** before changing a reference that is currently the **only path** to part of a structure, you must **save the necessary reference** in a temporary variable or ensure a valid alternate path already exists.

## 4. Iterative Three-Pointer Algorithm

We use three variables:

- **previous**: first node of the **already reversed** portion, initially null.
- **current**: first node of the **unreversed** portion, initially the old head.
- **following**: temporary reference saving **current.next** before modifying it.

~~~text
Initially:

previous = null     current
                       │
                       ▼
                    A ──► B ──► C ──► null

After processing A:
        A ──► null       B ──► C ──► null
        ▲                ▲
     previous         current

After processing B:
        B ──► A ──► null       C ──► null
        ▲                     ▲
     previous              current

After processing C:
        C ──► B ──► A ──► null
        ▲
     previous                current = null

new head = previous = C
~~~

Full pseudocode:

~~~text
reverse(head):
    previous = null
    current = head

    while current != null:
        following = current.next
        current.next = previous
        previous = current
        current = following

    return previous
~~~

No prior knowledge of list length is needed. Each iteration processes one node; the loop exits after passing the last node.

### Runnable Python Example

~~~python
class Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


def reverse(head):
    previous = None
    current = head

    while current is not None:
        following = current.next  # Must save before mutating.
        current.next = previous
        previous = current
        current = following

    return previous


def to_list(head):
    values = []
    current = head
    while current is not None:
        values.append(current.value)
        current = current.next
    return values


a = Node("A")
b = Node("B")
c = Node("C")
a.next = b
b.next = c

head = reverse(a)
assert head is c
assert c.next is b
assert b.next is a
assert a.next is None
assert to_list(head) == ["C", "B", "A"]
assert reverse(None) is None
~~~

Note **head = reverse(head)**: if the list is represented by a head variable, the caller must use the **new head** returned by the function. Keeping the old head variable and traversing from A will see only A because after reversal **A.next = null**.

## 5. Loop Invariant and Correctness Proof

Rather than memorizing four assignments, understand why they work via the **loop invariant**:

> Before each iteration, the original nodes already visited lie in a chain starting at **previous** in **reversed order**, ending in null. Unvisited nodes start at **current**, preserving their original order. The two segments share no nodes and together form the exact input node set.

### Initialization

Before the first iteration:

- **previous = null**, so the processed segment is empty.
- **current = old head**, so the entire list sits in the unprocessed segment.
- No node has been lost or processed twice.

Hence, the invariant holds initially.

### Maintenance

Assume the invariant holds at the start of an iteration and **current** points to node X:

1. **following = current.next** preserves the reference to the unprocessed tail after X.
2. **current.next = previous** places X in front of the reversed segment, forming a new reversed segment with one added node X.
3. **previous = current** moves the head of the reversed segment to X.
4. **current = following** moves the head of the unprocessed segment to the original next node.

After this iteration, the **reversed segment gains X**, and the unprocessed segment loses X; no node disappears and no cycle is created because the old reversed segment ends at null. The invariant is preserved.

### Termination

The input list is acyclic with finite *n* nodes, and each iteration reduces the unprocessed count by 1. After *n* iterations, **current = null**. By the invariant, **previous** leads to all nodes in reversed order, ending at null. Returning previous is correct.

This argument proves both **correctness** and **termination**. If the input has a cycle, the assumption "the unprocessed segment is finite and ends at null" no longer holds, requiring a different rule.

## 6. Step-by-Step Trace with a State Table

For input **A → B → C**, writing **reversed segment | unprocessed segment**:

| Step | previous (reversed head) | current (unprocessed head) | Both segments after iteration |
| --- | --- | --- | --- |
| Initial | null | A | **null** \| **A → B → C → null** |
| After iter 1 | A | B | **A → null** \| **B → C → null** |
| After iter 2 | B | C | **B → A → null** \| **C → null** |
| After iter 3 | C | null | **C → B → A → null** \| **null** |

Three notes when tracing:

- **following** exists only to keep the path during one iteration; it is not a persistent node field.
- After processing the first node, the **old head** now has **next = null**, so it will become the last node.
- No new data nodes are created; each step updates only one **next** link and local variables.

## 7. Empty, Single-Node, Two-Node, and Duplicate-Value Cases

| Input | Expected output | Why does the algorithm handle it? |
| --- | --- | --- |
| **null** | **null** | Never enters loop; previous stays null. |
| **A → null** | **A → null** | One iteration sets A.next = null and returns A. |
| **A → B → null** | **B → A → null** | Two iterations, no separate head/tail branches needed. |
| **A → A → B → null** | **B → A → A → null** | Reverses **nodes/links**, independent of value uniqueness. |
| **None → X → null** | **X → None → null** | None value is valid if Node allows it; termination checks **node reference current is None**, not value. |

Never check **current.value is None** to decide whether the end of the list has been reached, because an **existing data node** can legitimately hold the value None. The right condition checks the **node reference**.

## 8. Updating `head`, `tail`, and `size` in a List Wrapper Class

If the structure manages both **head** and **tail**, reversing links also requires updating both fields. The old head becomes the new tail, and the old tail becomes the new head.

~~~text
Before: head=A, tail=C
        A ──► B ──► C ──► null

After:  head=C, tail=A
        C ──► B ──► A ──► null
~~~

Sample code:

~~~python
class LinkedList:
    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def append(self, value):
        node = Node(value)
        if self.tail is None:
            self.head = self.tail = node
        else:
            self.tail.next = node
            self.tail = node
        self.size += 1

    def reverse(self):
        old_head = self.head
        self.head = reverse(self.head)
        self.tail = old_head
        # size does not change.


items = LinkedList()
items.reverse()
assert items.head is None and items.tail is None and items.size == 0

for value in [1, 2, 3]:
    items.append(value)
old_first = items.head
old_last = items.tail

items.reverse()
assert to_list(items.head) == [3, 2, 1]
assert items.head is old_last
assert items.tail is old_first
assert items.tail.next is None
assert items.size == 3
~~~

**Invariants to preserve:** when **size = 0**, both head and tail are null; when **size > 0**, tail must be the last node with **next = null**, and the number of nodes reachable from head must equal size.

If you update head while forgetting tail, a subsequent **append** will link to the wrong node. In the A → B → C example, if tail still points to C after reversal, an append attaches the new element after C (now the head), breaking the chain from head or corrupting order. Such bugs often surface only on **the next operation**, so test operation sequences.

## 9. Complexity of the Iterative Method

For **n** nodes:

- **Time:** O(n), since each node is visited once and each iteration performs a constant number of reference operations.
- **Auxiliary memory:** O(1), needing only previous, current, following, and a couple of local variables.
- **New data nodes:** 0; existing node objects are preserved.
- **Total link reads/writes:** O(n) overall.

This is **in-place reversal** since no auxiliary array of n elements is needed. However, linked lists still typically pay extra **next** reference memory per node compared to contiguous arrays, and sequential traversal may have worse cache locality than arrays. Big-O alone does not capture node allocation and cache costs.

**You cannot reverse an arbitrary singly linked list in O(1) time** if *n - 1* link directions must be flipped; you must at least walk the nodes to update links. What is O(1) here is **auxiliary memory**, not total time.

## 10. Recursive Reversal: Concise, Yet Uses the Call Stack

Another approach reverses the tail first and then links the old head after the following node:

~~~python
def reverse_recursive(head):
    if head is None or head.next is None:
        return head

    next_node = head.next
    new_head = reverse_recursive(next_node)
    next_node.next = head
    head.next = None
    return new_head


head = Node(1, Node(2, Node(3)))
assert to_list(reverse_recursive(head)) == [3, 2, 1]
~~~

Visualizing unwinding of calls:

~~~text
Calls: reverse(1 → 2 → 3 → null)
       reverse(2 → 3 → null)
       reverse(3 → null)          returns node 3

Back at node 2:  3.next = 2; 2.next = null
Back at node 1:  2.next = 1; 1.next = null

Result: 3 → 2 → 1 → null
~~~

**Safety point:** variable **next_node** holds the reference to the old successor. Setting **head.next = None** too early without saving that reference can lose access to the rest.

| Criterion | Three-pointer iterative | Recursive |
| --- | --- | --- |
| Time | O(n) | O(n) |
| Auxiliary memory | O(1) | O(n) call stack |
| Risk of stack overflow | Independent of recursion depth | Yes, on long lists |
| Step-by-step verification | Loop invariant | Recursive invariant and postcondition |

In Python, very long lists can hit **RecursionError**. When handling data of unpredictable size, the **iterative** version is usually the direct and more space-efficient choice.

## 11. Reversing a Doubly Linked List: Must Swap Both `next` and `prev`

Each node of a **doubly linked list** has two references:

~~~text
head                                      tail
 │                                         │
 ▼                                         ▼
null ◄── A ⇄ B ⇄ C ──► null

After reversal:
null ◄── C ⇄ B ⇄ A ──► null
         ▲         ▲
        head      tail
~~~

To reverse, at **each node** we must **swap next and prev**, then advance to the next node **along the original direction**. After swapping, the original **next** direction now resides in **prev**.

~~~python
class DoublyNode:
    def __init__(self, value):
        self.value = value
        self.prev = None
        self.next = None


class DoublyLinkedList:
    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def append(self, value):
        node = DoublyNode(value)
        node.prev = self.tail
        if self.tail is None:
            self.head = node
        else:
            self.tail.next = node
        self.tail = node
        self.size += 1

    def reverse(self):
        current = self.head
        while current is not None:
            current.next, current.prev = current.prev, current.next
            current = current.prev  # new prev is the old next.
        self.head, self.tail = self.tail, self.head

    def forward_values(self):
        result = []
        current = self.head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result


items = DoublyLinkedList()
for value in ["A", "B", "C"]:
    items.append(value)

items.reverse()
assert items.forward_values() == ["C", "B", "A"]
assert items.head.prev is None
assert items.tail.next is None
assert items.head.next.prev is items.head
assert items.size == 3
~~~

After every operation, a doubly linked list must maintain:

\[
x.next=y \Rightarrow y.prev=x,\qquad
x.prev=y \Rightarrow y.next=x
\]

for adjacent pairs in the list, along with **head.prev = null** and **tail.next = null** when not using circular sentinels. Reversal still takes **O(n) time, O(1) auxiliary memory**.

**Avoid bugs:** do not flip only next while forgetting prev; do not forget to swap head/tail at the end; do not advance with **current.next** after swapping the two links.

## 12. Sentinel Lists and Circular Lists

Some lists use **sentinel/dummy nodes** to reduce head/tail branches. A reversal specification must clarify whether dummy nodes belong to the data range being reversed.

### Singly Linked List with Dummy Head and Null End

If **dummy.next** points to the first element, we **do not reverse dummy itself as a data node**:

~~~text
dummy ──► A ──► B ──► C ──► null

dummy ──► C ──► B ──► A ──► null
~~~

The update code only needs:

~~~python
dummy.next = reverse(dummy.next)
~~~

If the structure also stores tail, tail must be updated as in section 8. If the list is empty (**dummy.next is None**), calling reverse on None is still safe.

### Circular Singly Linked List with Sentinel

With a sentinel **S** and data nodes forming the ring **S → A → B → C → S**, the stopping condition is **current is S**, not **current is None**. We can reverse the data nodes while keeping the sentinel as the anchor:

~~~python
def reverse_circular_with_sentinel(sentinel):
    previous = sentinel
    current = sentinel.next

    while current is not sentinel:
        following = current.next
        current.next = previous
        previous = current
        current = following

    sentinel.next = previous
~~~

Assume the input has **a valid sentinel** and a single ring passing through the data nodes back to the sentinel:

~~~text
Before: S ──► A ──► B ──► C ──► S
After:  S ──► C ──► B ──► A ──► S
~~~

If empty (**S.next is S**), the loop does not run and **S.next** stays S. This reversal takes O(n) time and O(1) auxiliary memory. If tail or size are also stored, they must be maintained accordingly. **Do not apply this method to sentinel-free rings or lists with accidental cycles**; specify boundaries and inputs separately.

### Circular Doubly Linked List with Sentinel

A doubly linked sentinel maintains both **S.next** and **S.prev**, pointing to S when empty. Reversing the ring requires swapping **next/prev of every participating node, including the sentinel**, while advancing along the old direction. Forgetting to swap the sentinel's links breaks the **x.next.prev is x** and **x.prev.next is x** invariants.

## 13. Reversing a Segment: Safely Handling Preceding and Following Boundaries

Many problems only ask to reverse positions from **left** to **right**, 1-indexed and inclusive at both ends. Example:

~~~text
Initially: 1 ──► 2 ──► 3 ──► 4 ──► 5 ──► null
Reverse [2,4]:
Result:    1 ──► 4 ──► 3 ──► 2 ──► 5 ──► null
~~~

This is not reversing the entire list. We must preserve the link from the **part before the segment** into the new segment head, and from the **new segment tail** to the **part after the segment**.

One technique places a **dummy** node before head and repeatedly **pulls the node right after the segment tail** to the front of the segment:

~~~python
def reverse_between(head, left, right):
    """Reverse positions [left, right] (1-based, inclusive).

    Raises ValueError on invalid range;
    IndexError if right exceeds list length.
    Assumes the input list is acyclic.
    """
    if left < 1 or right < left:
        raise ValueError("Invalid reversal range")

    # Verify enough nodes exist first to avoid partial edits before failing.
    probe = head
    for _ in range(right):
        if probe is None:
            raise IndexError("right exceeds length")
        probe = probe.next

    if left == right:
        return head

    dummy = Node(None, head)
    before = dummy
    for _ in range(left - 1):
        before = before.next

    tail_of_segment = before.next
    for _ in range(right - left):
        moved = tail_of_segment.next
        tail_of_segment.next = moved.next
        moved.next = before.next
        before.next = moved

    return dummy.next


head = Node(1, Node(2, Node(3, Node(4, Node(5)))))
head = reverse_between(head, 2, 4)
assert to_list(head) == [1, 4, 3, 2, 5]
~~~

**Why is `before` needed?** It holds the node immediately preceding the segment to reverse. When **left = 1**, the dummy node plays the role of before, letting the exact same logic handle changing head without a separate branch.

**Why keep `tail_of_segment`?** It is the old head of the segment, which gradually becomes the **tail of the reversed segment**. On each iteration, the element right after the segment tail is moved to the front of the segment, while the tail stays connected to the remaining elements.

**Safety on bad arguments:** the **probe** loop runs before mutating any links, so if **right** exceeds the length, the function errors out without changing the list. For valid arguments, total time is O(n) worst case, auxiliary memory is O(1) aside from **one temporary dummy node**. When returning, do not include dummy in the data chain.

If the class stores **tail**, reversing a segment ending at the last element can change tail; update it according to the post-operation list. Never keep the old tail merely because head did not change.

## 14. When Input May Have Cycles, Run Cycle Detection Before Reversing

A list designed to be **acyclic** that accidentally links backward **C.next → B** has no terminating null:

~~~text
A ──► B ──► C
       ▲     │
       └─────┘
~~~

The standard iterative algorithm can enter an infinite loop or rewrite links in ways that no longer satisfy the specification. You can use the **fast/slow two-pointer algorithm** (*Floyd's cycle detection*) to check:

~~~python
def has_cycle(head):
    slow = head
    fast = head

    while fast is not None and fast.next is not None:
        slow = slow.next
        fast = fast.next.next
        if slow is fast:
            return True
    return False


def reverse_checked(head):
    if has_cycle(head):
        raise ValueError("List contains a cycle")
    return reverse(head)
~~~

Cycle detection takes **O(n) time** and **O(1) auxiliary memory** on finite acyclic lists, or prefix + cycle length when cyclic. For untrusted inputs, checking beforehand prevents hangs or structural corruption. If the "acyclic" invariant is already enforced by the class and all its operations, checking on every reversal may be unnecessary.

**Distinguish carefully:** an **intentionally circular** list with a sentinel is a different data type where the cycle is a normal invariant. **has_cycle** will find a cycle in that type; do not treat that result as an error if the API defines a circular list.

## 15. Node Sharing, Object Lifetimes, and Concurrent Operations

Link reversal **directly mutates node objects**. When other software components also hold references to those nodes, the consequences must be understood.

### Aliasing: Multiple Names Pointing to One Node

~~~python
first = Node("A", Node("B", Node("C")))
saved_second = first.next
new_head = reverse(first)

assert saved_second.value == "B"
assert saved_second.next is first   # B now points to A.
assert new_head.value == "C"
~~~

A caller holding **saved_second** has no guarantee it stays the second node from a fixed head once the list mutates. If **two lists share the same nodes**, reversing one side in place can also break the other side's path. Therefore mutable collection types usually require clear **node ownership and sharing** policies.

In manually memory-managed languages, after rewiring links, watch who owns deallocation and whether dangling references remain. In garbage-collected languages, unlinking a node from a list does not guarantee immediate reclamation; another variable, cache, or iterator may still hold a reference.

### Do Not Reverse In Place on Concurrently Modified Lists Without Synchronization

During reversal, there are moments when two segments point in opposite directions; another reading or writing thread may observe a **transient intermediate state** and produce wrong results. For structures shared across threads, design proper **synchronization**, versioning, or immutable data models. The three-pointer algorithm itself provides no concurrency safety.

### If the List Is Immutable

A **persistent/immutable** list forbids modifying **next** of old nodes. To build a reversed sequence while preserving the input structure, create **new nodes** for the result:

~~~python
def reversed_copy(head):
    result = None
    current = head
    while current is not None:
        result = Node(current.value, result)
        current = current.next
    return result


original = Node(1, Node(2, Node(3)))
copied = reversed_copy(original)
assert to_list(original) == [1, 2, 3]
assert to_list(copied) == [3, 2, 1]
assert copied is not original
~~~

This method takes **O(n) time and O(n) memory for new nodes**. The **values inside nodes** may still be references to the same mutable objects; for complete independence at the nested data level, consider deep copying or immutable value types.

## 16. Testing Correctness via Properties

List reversal lends itself well to **property-based thinking**: rather than checking only one output, specify invariants that must always hold.

### Properties to Verify

1. **Right order:** traversed values after reversal equal the original values in reverse order.
2. **Preserve node set:** each original node appears exactly once, with no new data nodes allocated during in-place reversal.
3. **Acyclic:** the reversed list still ends at null if the input is an acyclic list type.
4. **Double reversal restores:** reverse(reverse(head)) returns the exact same nodes in the original order.
5. **Valid metadata:** size is unchanged; head, tail, and prev/next links (if any) reflect the new state.
6. **Edge cases:** empty list, one node, two nodes, None values, duplicate values, and long lists.

Sample test snippet using functions from earlier sections:

~~~python
def collect_nodes(head):
    nodes = []
    seen = set()
    current = head
    while current is not None:
        ident = id(current)
        assert ident not in seen, "Cycle detected"
        seen.add(ident)
        nodes.append(current)
        current = current.next
    return nodes


def make_list(values):
    head = None
    for value in reversed(values):
        head = Node(value, head)
    return head


for values in [[], [1], [1, 2], [1, 1, None, 3], list(range(100))]:
    head = make_list(values)
    before = collect_nodes(head)
    reversed_head = reverse(head)
    after = collect_nodes(reversed_head)

    assert [node.value for node in after] == list(reversed(values))
    assert after == before[::-1]  # Compare node identities in order.
    assert len(after) == len(before)

    restored = reverse(reversed_head)
    assert collect_nodes(restored) == before
~~~

**Note on test complexity:** **collect_nodes** uses an identity set and takes O(n) memory to detect cycles in the test suite. That does not alter the fact that iterative **reverse** itself uses only O(1) auxiliary memory.

### Testing Sequences of Operations

Besides **reverse** alone, test sequences like these on the list class itself:

~~~text
empty -> reverse -> append(A) -> reverse -> pop

append(A) -> append(B) -> append(C)
-> reverse -> append(D) -> reverse -> pop

append(A) -> append(B) -> append(C)
-> reverse_between(1, 2) -> reverse_between(2, 3)

for doubly linked lists:
append(A) -> append(B) -> reverse
-> traverse from head and reverse-traverse from tail
~~~

These sequences easily catch **un-updated tail**, asymmetric **prev/next** links, or mislinked front/back elements even when a standalone reverse call appears to work.

## 17. Common Bugs and How to Avoid Them

| Bug | Cause | Fix |
| --- | --- | --- |
| Unreachable trailing nodes | Assigning **current.next = previous** before saving old next | Save **following = current.next** before mutating. |
| List appears to have only one node via old head | Caller forgot to update head variable | Assign **head = reverse(head)** or update **self.head**. |
| Append after reverse links wrongly | **tail** still points to old last node, now the new head | Set **tail = old_head** after reversing. |
| Infinite loop | Applying acyclic algorithm to a cycle | Check spec, detect cycles, or use the matching circular algorithm. |
| Corrupted prev/next in doubly linked list | Updating only **next**, forgetting **prev** | Swap both and verify bidirectional invariants. |
| Range reversal loses front/back | Failing to keep **before** node and trailing link | Use a dummy node and preserve both segment boundaries. |
| Right values but wrong nodes | Swapping data instead of reversing links | Verify **node identity**, not only value sequences. |
| Stack overflow on long lists | Using linear recursion | Prefer iterative algorithm with O(1) auxiliary memory. |
| Data node with None value treated as end | Checking value instead of reference | Stop at **current is None** for null-terminated lists. |
| Node-sharing lists corrupted | Mutating nodes shared across multiple structures | Define ownership, copy when independence is needed. |
| Threads observe intermediate state | In-place mutable reversal without sync | Add synchronization boundaries or use immutable structures/versions. |

## 18. Connections to Other Data Structures

- **Arrays and dynamic arrays:** elements can be reversed by swapping at symmetric indices, usually O(n) time and O(1) auxiliary memory. With linked lists, there is no O(1) random indexed access, so flipping **link directions** is usually the direct approach.
- **Stack:** when a stack is backed by a linked list, reversing links changes the order of elements returned by pop. This alters **LIFO semantics** for existing data; do so only if the specification allows it.
- **Queue:** a queue maintains both head and tail for efficient enqueue/dequeue. Reversing the node chain without updating tail/head breaks the queue, and reversing a queue typically contradicts its initial FIFO order.
- **Hash table:** collision handling by chaining can link multiple entries in a bucket. Reversing bucket order does not by itself alter key–value pairs, provided no nodes are lost and bucket search/insert/delete rules are preserved.
- **Tree:** reversing a linked list path differs from swapping a tree's **left/right** children. Swapping left/right creates a mirror tree that does not necessarily preserve BST invariants.
- **Heap:** heap invariants depend on priority relations between parent and child; arbitrarily reversing node order or the heap array can break the invariant.
- **Graph:** reversing a directed edge changes the relationship between two vertices, unlike reversing a whole linear linked list order; graphs can have multiple cycles and multiple paths.

The common thread is: **before updating links, clearly define which invariants must hold and which object owns those relationships**.

## 19. Practical Workflow When Writing a Reversal Operation

1. **Identify the list type:** singly, doubly, circular, with or without sentinels; are head/tail/size kept; can nodes be shared?
2. **Lock down postconditions:** in-place link reversal or new copy; must per-node values stay intact; who are the new head/tail?
3. **Draw minimal diagrams:** trace **A → B → C**, then check empty and single-node cases.
4. **Save access paths before mutating:** in singly linked lists, always save **following = current.next** before pointing current.next to previous.
5. **Verify via invariants:** reversed and unprocessed segments must combine into the exact node set without lost nodes or cycles.
6. **Update metadata:** head, tail, size, and prev/next relations per spec; keep size unchanged if no nodes are added/removed.
7. **Test follow-up operations:** append, pop, insert, delete, or backward traversal after reversal to expose latent link bugs.
8. **Evaluate cost:** iterative full reversal of a singly linked list is O(n) time, O(1) auxiliary memory; note separately if variants add recursion, dummy nodes, allocation, or cycle checks.

### Self-Check Questions

1. Why must **following = current.next** be saved before **current.next = previous**? What happens if the two statements are swapped?
2. What is the invariant of **previous** and **current** at the start of each reversal iteration?
3. Given **A → B → C → D**, after two loop iterations, which nodes do previous and current point to, and what do the two segments look like?
4. Why does **reverse(None)** return None without needing a special branch?
5. If a structure stores **tail**, what is the new tail after reversal? Why might forgetting tail only surface on the next append?
6. How does reversing a doubly linked list differ from a singly linked list? After swapping next/prev, which field should be followed to reach the next node in the old order?
7. Why does recursion use O(n) auxiliary memory even though it creates no new data nodes?
8. For a circular singly linked list with a sentinel, what must the loop termination condition be when reversing? Can `current = null` be used?
9. Why might reversing **values** not be equivalent to reversing **links** when callers hold references to nodes?
10. To reverse positions [2, 4] in a five-element list, which boundaries must be preserved to reconnect the preceding and following parts?

**Takeaway:** when reversing a linked list, the most critical rule is **preserving the path to unprocessed nodes**. For a non-circular singly linked list, the sequence **save next → flip next → advance previous → advance current** reverses all links in **O(n) time and O(1) auxiliary memory**. A reversal is correct only when **all nodes remain**, **order is reversed**, **head/tail are valid**, and **link invariants** are preserved. Variants like doubly linked lists, circular lists, sentinels, and range reversal all require adapting operations to the actual structure.
