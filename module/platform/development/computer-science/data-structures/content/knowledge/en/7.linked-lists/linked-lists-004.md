# Prepending, Inserting After a Node, and Appending

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time/memory complexity to choose the right structure for each problem.  
> **Chapter:** Linked Lists

## Learning Objectives

After this lesson, you can:

1. Explain the structure of a **singly linked list** and the roles of **head**, **tail**, **next**, and **size**.
2. Correctly perform three operations: **prepend**, **insert after a known node**, and **append**.
3. Safely handle **empty lists**, **single-node lists**, **inserting after the last node**, and **inserting between two nodes**.
4. Preserve **representation invariants** after each insertion, especially not losing the link chain and updating the last node properly.
5. Distinguish the **O(1) insertion cost when the node is already known** from the **O(n) cost to find the node**; compare trade-offs with dynamic arrays.

## 1. From a Sequence of Values to a Chain of Nodes

Suppose a system manages an ordered list of tasks. We need to add urgent tasks at the **front**, insert follow-up tasks **after a specific task**, or place new tasks at the **end**.

A **singly linked list** stores each element in a **node** containing:

- **value:** The element's data.
- **next:** A reference/pointer to the next node; equals **None/null** if there is no subsequent node.

The list typically keeps **head** pointing to the first node, **tail** pointing to the last node, and, if O(1) length queries are desired, a **size** variable.

~~~text
head                                        tail
  |                                           |
  v                                           v
[ A | next ] ---> [ B | next ] ---> [ C | null ]

Logical order: A, B, C
size = 3
~~~

**Nodes do not have to sit contiguously in memory.** The logical order is determined by **next** links, not by increasing memory addresses as in a contiguous array.

If only **head** is stored without **tail**, we can still traverse to the end, but appending usually requires walking node by node from the start. Keeping **tail** makes appending faster in exchange for one reference that must be kept consistent.

## 2. Representation Invariants That Must Hold Before and After Every Insertion

Let **n = size**. For a linear singly linked list with head and tail, we choose these invariants:

1. **n ≥ 0**.
2. **n = 0** if and only if **head is None** and **tail is None**.
3. If **n > 0**, both head and tail point to nodes belonging to the list.
4. Starting from head and following next must visit **exactly n nodes** before reaching None; there are no cycles.
5. For a non-empty list, **tail** is the last node reachable from head and **tail.next is None**.
6. The order of existing nodes is neither reversed nor lost when inserting; the new node appears at the position specified by the operation's contract.

Three boundary states to remember:

~~~text
EMPTY                      SINGLE NODE               MULTIPLE NODES
head = None                head ─┐                   head
tail = None                tail ─┴> [ A | None ]       |
size = 0                   size = 1                   v
                                                    [A] -> [B] -> [C] -> None
                                                                  ^
                                                                 tail
~~~

In the **single-node** case, head and tail point to the **same node object**, not two independent copies of the data.

## 3. Prepending (prepend)

**Contract:** Given value x, create a node containing x at the **front of the list**. Existing nodes remain in order behind the new node; size increases by 1.

### Non-Empty List

Initially:

~~~text
head -> [ A ] -> [ B ] -> [ C ] -> None
                                    ^
                                   tail
~~~

To insert X at the front:

1. Create **new_node** containing X, setting **new_node.next = old head**.
2. Update **head = new_node**.
3. Keep tail unchanged since the last node has not changed; increment size.

~~~text
new_node.next = old_head
          |
          v
new_node [ X ] ---> [ A ] ---> [ B ] ---> [ C ] ---> None
          ^
          |
        new head                              tail is still C
~~~

The order after insertion is **X, A, B, C**. We only need to update a few references without shifting nodes A, B, and C.

### Empty List

Initially **head = tail = None**. When inserting X:

~~~text
head ----+
         v
       [ X | None ]
         ^
tail ----+

size = 1
~~~

Since the new node is both the first and the last node, **both head and tail** must be updated. If you forget to assign tail, later **append** calls can break because the structure claims to have a first node without a last node.

### Pseudocode

~~~text
prepend(x):
    new = Node(x)
    new.next = head
    head = new
    if tail == null:
        tail = new
    size = size + 1
    return new
~~~

**Complexity:** O(1) time to update links, O(1) extra memory for **one new node**, under a constant-cost node allocation model. Total memory for the list remains O(n) for n nodes.

## 4. Inserting After a Known Node (insert after)

**Contract:** Given a reference **target** to a node **currently belonging to this list** and a value x, insert a node containing x **immediately after target**. The order of existing nodes remains unchanged.

Example:

~~~text
Before:
head -> [ A ] -> [ B ] -> [ C ] -> None
                  ^                  ^
                target              tail

After insert_after(B, X):
head -> [ A ] -> [ B ] -> [ X ] -> [ C ] -> None
                                           ^
                                          tail
~~~

### Pointer Update Order Is Essential

Suppose target is B, and **target.next** currently points to C. Follow this sequence:

1. Create new node X.
2. **new_node.next = target.next** — preserves the path to the remainder (C).
3. **target.next = new_node** — attaches X right after B.
4. If **target is tail**, assign **tail = new_node**; finally increment size.

~~~text
Before:     B --------> C

Steps 1, 2: B --------> C
             \       ^
              X -----+
          (X.next = C)

Step 3:     B ---> X ---> C
~~~

If you write **target.next = new_node** first and then **new_node.next = target.next**, target.next is already new_node; the result becomes **new_node.next = new_node**, creating a **self-referencing cycle**, while losing the link to C unless C was saved in a temporary variable.

An equally valid alternative order is **saving old_next = target.next first**, then linking using old_next. What matters is not the specific syntax, but **never losing the reference to the rest of the list**.

### When target Is the Last Node

~~~text
Before: head -> [ A ] -> [ B ] -> None
                         ^
                        tail

After insert_after(B, X):
        head -> [ A ] -> [ B ] -> [ X ] -> None
                                   ^
                                  new tail
~~~

If you only update **B.next** without **moving tail to X**, traversing from head may still see X, but the invariant **tail.next is None** is violated and subsequent appends will link at the wrong place.

### Can We Insert After None When the List Is Empty?

There is no node to insert **after**. Under this specification, **insert_after(None, x)** is **invalid** and raises an error; it is **not automatically** treated as prepend. To explicitly insert at the front, use **prepend** or define a different API contract clearly.

### An Often-Overlooked Precondition

**target must actually belong to the current list.** If you pass a node from another list, or a detached node, assigning next on target can mutate the wrong list while making size/tail on the called list inaccurate.

Checking whether target belongs to the list by **traversing from head** normally costs **O(n)**. Therefore, when calling **insert_after O(1)**, we implicitly assume **a valid reference to the target node is already held** and the API is allowed to trust that precondition. Finding the node or verifying membership is a separate cost.

### Pseudocode

~~~text
insert_after(target, x):
    require target != null and target belongs to this list
    new = Node(x)
    new.next = target.next
    target.next = new
    if tail == target:
        tail = new
    size = size + 1
    return new
~~~

**Complexity:** O(1) to insert **when target is already known**; O(n) if target must be found from the start by value or position.

## 5. Appending (append) When `tail` Is Present

**Contract:** Add value x after the current last element; x becomes the new last element. Size increases by 1.

### Non-Empty List

~~~text
Before: head -> [ A ] -> [ B ] -> None
                         ^
                        tail

After append(X):
        head -> [ A ] -> [ B ] -> [ X ] -> None
                                   ^
                                  new tail
~~~

Sequence:

1. Create new_node with **new_node.next = None**.
2. **tail.next = new_node** to link at the end.
3. **tail = new_node**; increment size.

If you update **tail = new_node** first and then execute **tail.next = new_node**, you are modifying the **new node's next**, not the old last node's next; this can create a self-referencing cycle and leave the new node unreachable from head. You must use the **reference to the old tail** while linking.

### Empty List

~~~text
append(X) on an empty list:
head -> [ X | None ] <- tail
size = 1
~~~

Just like prepend on an empty list, the new node must be assigned to **both head and tail**.

### Pseudocode

~~~text
append(x):
    new = Node(x)           # new.next = null
    if tail == null:
        head = new
        tail = new
    else:
        tail.next = new
        tail = new
    size = size + 1
    return new
~~~

With **tail**, append takes O(1) time to link a new node. **Without tail**, to find the last node we usually have to do:

~~~text
current = head
while current.next != null:
    current = current.next
current.next = new
~~~

If n nodes already exist, finding the end takes **O(n)**. Thus, choosing whether to maintain tail directly impacts the complexity of append.

## 6. Complete Python Example: All Three Insertions in One Structure

The example below implements a **singly linked list with head, tail, and a counter**. Each insertion operation returns a **reference to the new node** so subsequent insertions right after that node can avoid searching from the front.

~~~python
class Node:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class SinglyLinkedList:
    def __init__(self):
        self.head = None
        self.tail = None
        self._size = 0

    def __len__(self):
        return self._size

    def prepend(self, value):
        new_node = Node(value, self.head)
        self.head = new_node

        if self.tail is None:
            self.tail = new_node

        self._size += 1
        return new_node

    def insert_after(self, target, value):
        if target is None:
            raise ValueError("target must be an existing node")

        # Precondition: target belongs to THIS exact list.
        # To keep O(1), this teaching version does not traverse to verify membership.
        new_node = Node(value, target.next)
        target.next = new_node

        if self.tail is target:
            self.tail = new_node

        self._size += 1
        return new_node

    def append(self, value):
        new_node = Node(value)

        if self.tail is None:
            self.head = new_node
            self.tail = new_node
        else:
            self.tail.next = new_node
            self.tail = new_node

        self._size += 1
        return new_node

    def find_first(self, value):
        current = self.head
        while current is not None:
            if current.value == value:
                return current
            current = current.next
        return None

    def to_list(self):
        result = []
        current = self.head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result
~~~

### Using the Same List in Multiple Ways

~~~python
tasks = SinglyLinkedList()
assert len(tasks) == 0
assert tasks.head is None and tasks.tail is None

first = tasks.append("A")       # A
second = tasks.append("B")      # A -> B
tasks.prepend("START")          # START -> A -> B

third = tasks.insert_after(second, "C")
# START -> A -> B -> C; second is B (old tail).
assert tasks.tail is third

node_a = tasks.find_first("A")
tasks.insert_after(node_a, "X")
# START -> A -> X -> B -> C

assert tasks.to_list() == ["START", "A", "X", "B", "C"]
assert len(tasks) == 5
assert tasks.tail.value == "C"
assert tasks.tail.next is None
~~~

In this example, **first**, **second**, and **third** are references to node objects. They help distinguish **node identity** from **node value**: two nodes can easily hold the same value "A" while being two distinct nodes.

> **Limitation of the example:** The **head**, **tail**, **next** attributes and Node references are exposed for illustration. In a production API, consider encapsulating or using handles/iterators with clear contracts to prevent callers from manually altering links and breaking invariants. Here **insert_after** checks that target is not None but **does not** verify that target belongs to the right list; that is the caller's precondition.

### Checking Invariants When Learning and Debugging

The following snippet is only for **verification**, not a mandatory part of each insertion:

~~~python
def assert_linked_list_valid(linked):
    if len(linked) == 0:
        assert linked.head is None
        assert linked.tail is None
        return

    assert linked.head is not None
    assert linked.tail is not None

    visited = 0
    current = linked.head
    last = None

    while current is not None:
        visited += 1
        assert visited <= len(linked), "cycle or incorrect size"
        last = current
        current = current.next

    assert visited == len(linked)
    assert last is linked.tail
    assert linked.tail.next is None


assert_linked_list_valid(tasks)
~~~

Traversing to verify costs **O(n)**, yet it **does not change** the O(1) complexity of the three insertions when executed **without this check**. In practical data structures, full invariant verification is normally separated from the hot path.

## 7. Tracking Edge Cases

| State before | Operation | Head after | Tail after | Key links |
| --- | --- | --- | --- | --- |
| Empty | prepend(X) | X | X | X.next = None |
| Empty | append(X) | X | X | X.next = None |
| Only A | prepend(X) | X | A | X.next = A |
| Only A | append(X) | A | X | A.next = X |
| A → B → C | insert_after(B, X) | A | C | B.next = X, X.next = C |
| A → B → C | insert_after(C, X) | A | X | C.next = X, X.next = None |
| Empty | insert_after(None, X) | Unchanged | Unchanged | Raises error per contract |

A few points easily confused:

- **Prepending to an empty list** and **appending to an empty list** lead to the same single-node state.
- **Inserting after tail** has the same positional effect as append; both make the new node become tail.
- **Inserting after a middle node** changes neither head nor tail.
- **Prepending to a non-empty list** does not change tail.
- For every successful insertion, **size increases by exactly one**; an invalid insertion **should not mutate the list**.

## 8. Why O(1) Is Conditional: "Node Known" vs. "Must Find Node"

Suppose a list has **n** nodes and we are asked to "insert X after the element with value 50."

Two distinct steps:

1. **Find the first node containing 50:** Starting from head, inspect each node until found. Worst case **O(n)**; may not be found.
2. **Insert X after the found node:** Only update a couple of links, **O(1)**.

Thus, the **total time** for "search by value then insert" in the worst case is **O(n)**.

~~~python
target = tasks.find_first("B")  # May be O(n)
if target is not None:
    tasks.insert_after(target, "after-B")  # O(1) when target is valid
~~~

If you already hold a reference to the exact node B (such as **second** in the previous example), you skip the search step. However, the program must ensure that reference does not point to a node already deleted or moved to another list.

### Duplicate Values and Target Node Identity

~~~text
head -> [A] -> [B] -> [A] -> None
          ^             ^
       node A1       node A2
~~~

The command "insert after value A" is **ambiguous** if the specification does not say whether to choose the first A, the last A, or a node specified by identity. The **insert_after(node, x)** API is clearer: it references a **specific node**. If an API accepts a value, it must specify how search matches are chosen.

### Inserting After a Known Node vs. Inserting at an Index Position

To insert after **the element at index i** in a singly linked list with only head, we usually must traverse to the i-th node; cost **O(i + 1)**, worst case **O(n)**. Conversely, with a dynamic array, accessing the element at index i is O(1), yet **inserting in the middle of the array** usually shifts trailing elements, costing O(n).

Therefore, the conclusion "linked lists insert faster than arrays" only holds under **specific assumptions about the known position and the work required**.

## 9. Comparison of Insertion Costs

Assume a **singly linked list with head, tail, and size**, and constant-cost node allocation in the algorithmic model.

| Operation | Linked list with tail | Linked list with head only | Standard dynamic array |
| --- | --- | --- | --- |
| Prepend | **O(1)** | **O(1)** | **O(n)** due to shifting |
| Insert after a **known node** | **O(1)** | **O(1)** | No linked nodes; insert after **known index** is usually O(n) due to shifting |
| Append | **O(1)** | **O(n)** if scanning to end | **Amortized O(1)**; single resize can be O(n) |
| Find node by value | **O(n)** | **O(n)** | **O(n)** via linear search |
| Get element at index i | **O(n)** worst case | **O(n)** | **O(1)** |
| Memory for n elements | **O(n)**; each node has next and allocation cost | **O(n)** | **O(n)**; may reserve capacity larger than size |

**Actual runtime** is also affected by allocating many nodes, cache locality, pointer overhead, and payload representation. Contiguous arrays often have an edge in random access or sequential traversal; linked lists have an edge when needing to **relink known nodes** without shifting the whole sequence.

### Insertion and Memory

Each insertion in a linked list normally needs to allocate **one new node**, consisting of the payload and at least one **next** reference. On platforms with alignment and padding, the actual node size can exceed the sum of payload bytes. There is also allocator or runtime overhead; therefore, **O(1) memory for one insertion** does not mean the actual byte cost is as small as an array element.

## 10. Common Bugs When Modifying Links

### Bug 1 — Dropping the Trailing Portion

~~~python
# Wrong: old target.next is overwritten before being saved.
target.next = new_node
new_node.next = target.next  # Now points to new_node itself!
~~~

**Consequence:** Creates a self-loop at the new node; subsequent nodes may become unreachable from head.

**Correct:**

~~~python
new_node.next = target.next
target.next = new_node
~~~

### Bug 2 — Forgetting to Update tail

If target is tail and we insert after target without executing **tail = new_node**, then **tail** still points to a node that is no longer the end. Traversal from head and return values might appear fine temporarily, yet the invariant is broken; subsequent appends usually lead to bugs.

**Fix:** In insert_after, after linking, check **if self.tail is target** and update tail.

### Bug 3 — Updating Only head When Inserting Into an Empty List

~~~text
After buggy prepend(X):
head -> X -> None
tail = None
~~~

**Fix:** When the list is initially empty, assign **head = tail = new_node**.

### Bug 4 — Advancing tail Too Early During append

~~~python
# Wrong for a non-empty list:
self.tail = new_node
self.tail.next = new_node  # Self-pointing, not linked to old tail.
~~~

**Correct:** Use the old tail to link **self.tail.next = new_node**, and only then **self.tail = new_node**.

### Bug 5 — Forgetting to Increment size

A linked list does not automatically know its node count if it only has head and next. If a **size** variable exists, every successful insertion must increment it **exactly once**, including on empty lists and after tail.

### Bug 6 — Using a Node from Another List

If a node from list A is passed into **list B.insert_after**, a version trusting preconditions may attach the new node into A while incrementing **B's size**. This is why a public API may need **handles tied to the right container**, or membership verification before inserting (trading off time cost).

### Bug 7 — Confusing Insert After a Node with Insert Before a Node

In a **singly** linked list, if you only hold a reference to node B without a reference to the node before B, inserting **before B** is generally not the same as inserting **after B**. To link A → X → B, you must modify **A.next**, so you usually need the predecessor or must find it from head.

## 11. Short Proof That All Three Insertions Preserve Invariants

Assume prior to the operation the list is valid, has n nodes, and has no cycles.

**Prepend:** The new node points to the old head. Since the new node was not part of the old chain, adding it at the front introduces no cycles; starting from the new head traverses n + 1 nodes then reaches None. If the list was empty, both head and tail become the new node. If non-empty, the old tail remains the last node.

**Insert after:** The new node first points to target's successor, and then target points to the new node. The new node is spliced exactly once onto the path head → ... → tail. If target was tail, tail updates to the new node; otherwise tail does not change. Given that target belongs to the list and the new node was not previously linked, the new chain has n + 1 nodes and no cycles.

**Append:** If the list is empty, the new node becomes both head and tail. If non-empty, the old tail points to the new node, the new node points to None, and tail updates to the new node. All old nodes remain reachable from head in their previous order; total node count is n + 1.

In all three cases, incrementing size from n to **n + 1** matches the actual number of nodes. Because these insertions **do not traverse the list** once appropriate head/tail/target references are available, updating links is O(1).

## 12. Extensions: Doubly Linked Lists and Dummy Nodes

### 12.1. When Nodes Have Both `prev` and `next`

A **doubly linked list** maintains links to both the previous node and the next node:

~~~text
None <- [ A ] <-> [ B ] <-> [ C ] -> None
          ^                    ^
         head                 tail
~~~

Inserting X after B must update **both directions**, not just next:

~~~text
old_next = B.next
X.prev = B
X.next = old_next
B.next = X
if old_next != null:
    old_next.prev = X
else:
    tail = X
~~~

Similarly, prepending must update **old head.prev** if an old head exists. Complexity remains O(1) when the target node is known, though with an extra prev pointer, more updates, and bidirectional invariants (**a.next.prev is a** across corresponding links).

### 12.2. Dummy / Sentinel Head Node

Some implementations use a **dummy node at the front** to reduce empty-list branches. The dummy node is **not a data element**, so size must count only real nodes.

~~~text
dummy -> [ A ] -> [ B ] -> None
           ^              ^
     first data node   real tail
~~~

With a sentinel, inserting after dummy is equivalent to inserting at the start of the data sequence. However, if tail exists, the case with zero real elements must still be handled properly. This lesson uses the **sentinel-free** version to highlight head/tail state transitions.

### 12.3. Circular Lists Have a Different Specification

In a **circular linked list**, the last node may point back to head instead of None. In that case, this lesson's invariant **tail.next is None** **no longer holds**; if choosing a circular structure, you must redefine termination detection and link updates for insertions. Do not mechanically apply linear list pseudocode to circular lists.

## 13. Examples of Choosing Structures by Operations to Optimize

### Scenario A — Task Queue

A FIFO queue needs **appending at the end** and **removing from the front**:

~~~text
enqueue(x)  -> append(x) at tail
dequeue()   -> remove head, move head to head.next
~~~

With a singly linked list having **head and tail**, both operations can be O(1), provided that removing the last element sets **tail = None**. However, a **deque** or **circular array** is also often a strong candidate due to locality and memory overhead.

### Scenario B — Inserting a Step After the Currently Running Task

If the system already holds a **reference to the exact current task node**, it can call **insert_after(current_node, extra_task)** in O(1). If only the task ID is known and the node must be searched, total time can be O(n).

### Scenario C — List Primarily Accessed by Index

If the i-th element is constantly needed, a singly linked list typically must traverse from head at O(i + 1) cost. A **dynamic array** may fit better because it supports O(1) random access and cache-friendly contiguous traversal.

**Selection takeaway:** Do not decide solely from the phrase "linked list insertion is O(1)." Determine **how the target position is supplied**, whether searching is frequent, and whether per-node memory overhead is acceptable.

## 14. Self-Review Checklist for an Insertion Operation

Before concluding your code is correct, check:

1. **Initial state:** Is the list empty or already populated? Do head, tail, and size currently match?
2. **Insertion location:** Front, after a specific node, or end? If inserting after, is target valid and part of the list?
3. **Old path:** Is the reference to the remaining chain preserved before overwriting next?
4. **New ends:** Do head or tail need updating? Especially when inserting into an empty list or after tail.
5. **Size:** Is size incremented exactly once in every successful branch?
6. **Invariants:** Starting from head, does it traverse exactly size nodes to None? Is tail.next None? Are there any cycles?
7. **Cost:** Did an operation claimed to be O(1) accidentally traverse the whole list? If target must be searched, was that cost counted separately?

A small test dataset catches most bugs:

~~~text
[]
[A]
[A, B]
[A, B, C]
~~~

Try prepend, append, and insert_after on a middle node and on tail in turn; after each step verify logical order, head, tail, and size. For insert_after on an empty list or invalid target, ensure the error contract is enforced consistently.

## 15. Self-Check

**Question 1.** Given the list A → B → C, after **prepend(X)**, which nodes do head and tail point to? What is the new order?

**Question 2.** Why must prepending to an empty list assign **both head and tail** to the new node?

**Question 3.** Given A → B → C, insert X after B. Write the two critical next assignments in the right order.

**Question 4.** Given A → B → C and tail = C, after **insert_after(C, X)**, which node must tail point to? If you forget to update it, which invariant breaks?

**Question 5.** Why is append with tail O(1), while append with only head is usually O(n)?

**Question 6.** If you must insert X after the element with value 42 without knowing which node holds 42, what is the worst-case time? Why?

**Question 7.** A list has two distinct nodes both holding "A". Is the command "insert after A" clear enough? Propose a better specification.

**Question 8.** What is wrong with this code?

~~~python
target.next = new_node
new_node.next = target.next
~~~

**Question 9.** After appending to an empty list, the author sets head = new_node but forgets tail. Which subsequent operation could expose the bug?

**Question 10.** Using a singly linked list with head, tail, and size, describe the invariants to verify after each successful insertion.

**Question 11.** Compare inserting after a known node in a linked list with inserting after a known index in a dynamic array: which structure usually has to shift elements?

**Question 12.** In a doubly linked list, inserting X after B while forgetting to update **C.prev** when old B.next was C causes what inconsistency?

<details>
<summary>Answer Hints</summary>

1. Order **X → A → B → C**; head = X, tail remains = C.
2. Because there is only one node, that node is simultaneously the front and the back. If tail remained None, the invariant is violated.
3. **new_node.next = B.next** then **B.next = new_node**.
4. Tail must be X; if it stays C, then **tail.next** points to X rather than None, and tail is no longer the last node.
5. With tail, linking at the end takes a few assignments; with only head, you must walk through the nodes to reach the last node.
6. **O(n)** if searching linearly from head, then O(1) to insert after the found node.
7. It is unclear which node A is meant. Pass a **specific node reference** or specify "after the first node with value A."
8. After the first assignment, target.next is already new_node. The second assignment makes **new_node.next point to itself**, losing the link to the trailing part.
9. A subsequent **append** or **insert_after** the last node can hit and corrupt the structure; an invariant checker also catches it immediately.
10. **size increases by 1**, head/tail are consistent with the node count, walking from head visits size nodes without cycles, the last node is tail, and **tail.next is None**.
11. A dynamic array usually shifts elements after the insertion index, costing O(n); a linked list with a known node only updates links in O(1).
12. The **next** links from B to X to C may still work, yet **prev** from C still points to B instead of X, breaking bidirectional invariants.

</details>

## Takeaways

**Prepending, inserting after a known node, and appending** in a singly linked list with **head/tail** can all be done with **O(1)** link operations. The crucial condition is **already knowing the exact target node** for insert_after, and **having tail** for append; if the node must be searched, total cost can become **O(n)**.

The order of updating **next**, handling empty lists, and updating **head/tail/size** determine structural correctness. Always preserve the invariant "walk from head through exactly size nodes to None, with tail as the last node." When choosing a linked list over a dynamic array, weigh access cost, operation time, pointers per node, and memory locality together.
