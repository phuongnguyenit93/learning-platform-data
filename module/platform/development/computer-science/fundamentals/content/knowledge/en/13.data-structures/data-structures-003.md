# Linked Lists and the Trade-off Between Access and Updates

> **Chapter:** Data Structures  
> **Focus:** How linked lists organize nodes via references, why positional access can be slow while updating links at a **known** position can be fast, and when to choose or avoid linked lists in real software.

Imagine a list of pending tasks. With a **dynamic array**, you can immediately read the element at position 500 by index. However, to insert a task at the front, many existing elements may have to shift to make room. With a **linked list**, each task resides in a node holding information about the next node: inserting at the front may only require creating a new node and updating a few references. In return, to reach the 500th task, we typically must **traverse the preceding 499 nodes**.

This is a classic trade-off in data structure design:

\[
\boxed{\text{Convenient direct access}\quad\longleftrightarrow\quad
\text{convenient local link modification}.}
\]

However, do not conclude "linked list insertions/deletions are always \(O(1)\)" or "arrays are always slow to update." **The cost of locating the position, update pattern, memory model, and execution environment** determine actual performance.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **node**, **reference/link**, **head**, **tail**, and an **empty list**.
2. Distinguish **singly**, **doubly**, and **circular** linked lists; understand each form's benefits and costs.
3. Analyze the complexity of indexed access, searching, traversal, insertion, and deletion, explicitly stating the condition "**already holding a reference to the target node/position**."
4. Implement and verify basic singly linked list operations in Python.
5. Compare linked lists against dynamic arrays in terms of time, memory, memory locality, and updates at the front, middle, and back.
6. Use **structural invariants** to avoid losing nodes, introducing unintended cycles, or corrupting tail pointers.
7. Recognize cases where a doubly linked list combined with a hash table, such as an **LRU cache**, enables fast node relocation/removal.
8. Select suitable structures for queue processing, task schedules, linked data, and real-world query workloads.

## 2. From Contiguous Arrays to Chains of Nodes

Conceptually, a **list** is an ordered sequence of elements: first element, next element, and so on. Yet there are multiple **ways to represent** this sequence.

### 2.1. Dynamic Arrays: Position Derived from Index

In the standard array model, slots storing elements or element references are laid out contiguously by index:

```text
Index:      0      1      2      3
          +------+------+------+------+
Array:    |  A   |  B   |  C   |  D   |
          +------+------+------+------+
```

With an array supporting random access, the element at index \(i\) can be located by address arithmetic in the unit-cost model, so accessing `a[i]` is typically considered \(O(1)\).

In Python, `list` is a **dynamic array storing object references**, not a linked list. This detail is critical: naming a variable `linked_list` does not turn a Python `list` object into a linked structure.

### 2.2. Linked Lists: Order Recorded via References

In a **singly linked list**, each node contains:

- **Data** (*value*): the element's value.
- **`next`**: a reference to the next node, or a special value indicating there is no next node.

We only need to hold a reference to the first node:

```text
head
 |
 v
+-----------+     +-----------+     +-----------+     +-----------+
| A | next  | --> | B | next  | --> | C | next  | --> | D | None  |
+-----------+     +-----------+     +-----------+     +-----------+
```

Nodes are **not required** to occupy contiguous memory addresses. Links only indicate which node comes next in **logical order**, without guaranteeing physical proximity in memory.

To read the \(i\)-th node from the front, the program must follow the `next` chain:

\[
\text{head}\to\text{next}\to\cdots\to\text{target node}.
\]

Therefore, indexed access typically takes \(O(i+1)\) steps in a singly linked list; at the end of the list, \(O(n)\).

### 2.3. Node, List, and Value Are Three Distinct Concepts

Suppose nodes contain `[5, 8, 5]`:

- There are **three nodes**.
- There are only **two distinct values**.
- Two nodes both holding value 5 still have distinct **node identities**.

If an operation asks to delete the **second node containing 5**, value 5 alone cannot uniquely identify the node without a positional convention or the corresponding node reference.

A linked list is a **linked structure among nodes**; it is not a set that automatically deduplicates values.

## 3. Types of Linked Lists

### 3.1. Singly Linked List

Each node has only a `next` reference:

```mermaid
flowchart LR
    H["head"] --> A["A"]
    A --> B["B"]
    B --> C["C"]
    C --> N["None"]
```

Advantages:

- Simple to implement basic operations.
- When **the node preceding the insert/delete point is already known**, only a few links need updating.
- Nodes store fewer links than doubly linked lists.

Limitations:

- Naturally traverses **forward only**.
- To find the node **before** an arbitrary node, one must typically traverse from the front unless that reference was kept.
- To delete the last node, even with `tail`, the second-to-last node is still needed to update `next`.

### 3.2. Doubly Linked List

Each node has both `prev` (previous) and `next` (next):

```text
None <- [A] <-> [B] <-> [C] -> None
         ^                     ^
        head                  tail
```

Advantages:

- Can traverse from either the front or the back.
- Given a reference to **a node belonging to the list**, that node can be deleted by linking its two neighbors in \(O(1)\).
- Convenient when a known node must be moved from its current position to the front or back.

Trade-offs:

- Each node stores an extra `prev` link, increasing memory cost.
- Each operation must maintain **bidirectional links**, making bugs easier to introduce.
- Without an auxiliary structure, **finding a node by value** is still typically \(O(n)\).

### 3.3. Circular Linked List

In a **circular linked list**, the last node points back to the first node instead of `None`:

```text
head -> [A] -> [B] -> [C]
         ^             |
         +-------------+
```

A circular list can be singly or doubly linked. It suits tasks requiring cyclic iteration over elements, such as a structured round-robin task loop.

**Note:** because there is no `None` marking the end, traversal loops must define an explicit **termination condition**, such as stopping upon returning to `head` after processing one full cycle. Using a "until `next is None`" loop on a circular list can run forever.

### 3.4. Sentinel Nodes

Some implementations use **dummy nodes** at the front, back, or both. A sentinel node does not represent a regular data element; it helps insert/delete operations avoid special cases for empty lists or boundary positions.

For example, with a doubly linked list:

```text
[HEAD_SENTINEL] <-> [A] <-> [B] <-> [TAIL_SENTINEL]
```

When deleting A or B, we always have two valid neighbor nodes to update. However, one must **exclude sentinels from user data** and always preserve bidirectional link invariants.

## 4. Complexity Table: Access Is Not Like Updates

Let \(n\) be the number of elements. Consider a **dynamic array** and linked lists implemented in the standard model; cost considers only link manipulation/reference movement, excluding copying or destroying very large data objects.

| Operation | Dynamic array | Singly linked (head; tail where noted) | Doubly linked (head + tail) |
| --- | --- | --- | --- |
| Access element at index \(i\) | \(O(1)\) | \(O(n)\) worst case | \(O(n)\) worst case |
| Search by value | \(O(n)\) without index | \(O(n)\) | \(O(n)\) |
| Traverse all \(n\) elements | \(O(n)\) | \(O(n)\) | \(O(n)\) |
| Insert at **front** | \(O(n)\) if elements must shift | \(O(1)\) | \(O(1)\) |
| Insert at **back** | \(O(1)\) **amortized** | \(O(n)\) without tail; \(O(1)\) with tail | \(O(1)\) with tail |
| Insert **after a known node** | No corresponding node; middle array insert \(O(n)\) | \(O(1)\) | \(O(1)\) |
| Delete a **known node** | Middle array deletion usually \(O(n)\) | Needs **previous node**; if known, \(O(1)\) | \(O(1)\), given node and proper list management |
| Delete at **front** | \(O(n)\) due to shifting elements | \(O(1)\) | \(O(1)\) |
| Delete at **back** | \(O(1)\) | \(O(n)\) to find penultimate node | \(O(1)\) via `prev` and tail |
| Link overhead per element | Less control overhead in reference array | One `next` link per node | Two links `prev`, `next` per node |

**Key takeaway:** "insert after a known node" differs from "insert at index \(i\)." If the problem only supplies index \(i\), a linked list must **find the preceding node**: total time is typically \(O(n)\). One cannot count only the **\(O(1)\) link update** step and ignore the search cost.

The time orders in the table are properties of the **stated implementations**, not of every language or every structure called "list." For example, `collections.deque` in Python is optimized for two-end additions/removals using a block structure; it is not synonymous with a single-element-per-node singly linked list.

### 4.1. The "Find Position + Update Links" Cost

For linked lists, we can decompose:

\[
\boxed{T_{\text{operation}}=
T_{\text{find position}}+T_{\text{update links}}.}
\]

If we already hold the node preceding the insertion point, \(T_{\text{find position}}=O(1)\) since no search is needed and \(T_{\text{update links}}=O(1)\).

If we only have an index or a value to search for, \(T_{\text{find position}}\) can be \(O(n)\); total time remains \(O(n)\), even though updating links takes constant steps.

### 4.2. Why Is Appending to a Dynamic Array Usually Fast?

A dynamic array typically **reserves extra capacity** beyond its current element count. When space remains, appending at the end simply writes into an empty slot and increments length. When full, the array may have to allocate a larger region and copy existing references, making **one specific append** take \(O(n)\).

With a suitable growth policy, the total cost over many appends can be spread out to achieve **\(O(1)\) amortized**. That differs from claiming every single append is \(O(1)\) worst case.

## 5. How Operations Work on a Singly Linked List

Given the list:

```text
head -> [A] -> [B] -> [D] -> None
```

### 5.1. Insert at Front: \(O(1)\)

We want to add X at the front:

```text
Before: head -> [A] -> [B] -> [D] -> None

Step 1: new.next = head
Step 2: head = new

After:  head -> [X] -> [A] -> [B] -> [D] -> None
```

We only update the new node's reference and `head`; the number of existing nodes does not affect the number of link edits.

**Empty list:** if `head=None` beforehand, the new node is both `head` and `tail`. Forgetting to update `tail` in this case can break subsequent end-appends.

### 5.2. Insert After a Known Node: \(O(1)\)

We already have a reference to node B and want to add X after B:

```text
Before: [A] -> [B] -> [D]

new.next = B.next
B.next = new

After:  [A] -> [B] -> [X] -> [D]
```

**Assignment order matters.** If `B.next = new` is done first without saving the old link, the path to the rest of the list can be lost. Attach `new.next` to the node after B first, then update `B.next`.

If B was the last node, update `tail = new`.

### 5.3. Delete After a Known Node: \(O(1)\)

To remove C in:

```text
head -> [A] -> [B] -> [C] -> [D] -> None
```

When **already holding a reference to B**, we can do:

```text
removed = B.next       # C
B.next = removed.next  # B links directly to D
```

There is no need to shift D to another memory cell. However, if C was the last node, update `tail=B`. In manual memory management languages, also free C safely; in garbage-collected languages, avoid retaining unnecessary references.

### 5.4. Deleting a Known Node in a Singly Linked List

**Do not make the blanket statement** "given a pointer to C, deleting C is always \(O(1)\)" for a singly linked list. To link B to D, we need **B**, yet C **holds no link to B**.

There is a special trick that copies the next node's data into C and removes the next node, but this trick:

- Fails when C is the **last node**.
- Changes **node identity** and can cause bugs if external code holds references to nodes.
- Is unsuitable when copying values or operating on objects has domain-specific side effects.

In foundational lessons, the clean and verifiable way is to **keep the previous node** or use a doubly linked list when arbitrary node deletion by reference is required.

### 5.5. Lookup by Index: \(O(n)\)

```text
head -> node[0] -> node[1] -> node[2] -> ... -> node[i]
```

To reach `node[i]`, the program follows exactly \(i\) links from the front if only `head` exists. It cannot compute the memory address of the \(i\)-th node via an array address formula because nodes may be scattered.

A doubly linked list with `tail` can choose to walk from the front or back, reducing max steps to roughly \(\min(i,n-1-i)\), though worst case remains \(O(n)\).

## 6. Implementing a Singly Linked List in Python

The following example intentionally implements **nodes and links** rather than using `list` to store all data. `list` appears only in `to_list` to **export results for verification**, not as the internal structure of the linked list.

### 6.1. Defining Node and List

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(eq=False)
class Node(Generic[T]):
    value: T
    next: Node[T] | None = None


class SinglyLinkedList(Generic[T]):
    def __init__(self) -> None:
        self.head: Node[T] | None = None
        self.tail: Node[T] | None = None
        self.size = 0

    def push_front(self, value: T) -> Node[T]:
        node = Node(value, self.head)
        self.head = node
        if self.tail is None:
            self.tail = node
        self.size += 1
        return node

    def append(self, value: T) -> Node[T]:
        node = Node(value)
        if self.tail is None:
            self.head = node
        else:
            self.tail.next = node
        self.tail = node
        self.size += 1
        return node

    def pop_front(self) -> T:
        if self.head is None:
            raise IndexError("Cannot pop from empty list")

        removed = self.head
        self.head = removed.next
        if self.head is None:
            self.tail = None
        removed.next = None
        self.size -= 1
        return removed.value

    def find_first(self, value: T) -> Node[T] | None:
        cur = self.head
        while cur is not None:
            if cur.value == value:
                return cur
            cur = cur.next
        return None

    def to_list(self) -> list[T]:
        values: list[T] = []
        cur = self.head
        while cur is not None:
            values.append(cur.value)
            cur = cur.next
        return values


ds = SinglyLinkedList[int]()
ds.append(20)
ds.push_front(10)
ds.append(30)
assert ds.to_list() == [10, 20, 30]
assert ds.size == 3
assert ds.pop_front() == 10
assert ds.to_list() == [20, 30]
```

**Design note:** `Node` uses `eq=False` so each node has an **object identity** independent of its value. Value comparison in `find_first` still works via `cur.value == value`. For mutable data or special equality rules, define equality clearly.

This snippet is an example **for a sequential flow of operations**. It lacks locks for concurrent updates, membership checks verifying a node belongs to the list, and full methods of a production container.

### 6.2. Inserting After a Node and Removing First Occurrence by Value

Two methods can be added to `SinglyLinkedList`:

```python
def insert_after(self: SinglyLinkedList[T],
                 prev: Node[T], value: T) -> Node[T]:
    """Assumes prev is a node currently belonging to this list."""
    node = Node(value, prev.next)
    prev.next = node
    if self.tail is prev:
        self.tail = node
    self.size += 1
    return node


def remove_first(self: SinglyLinkedList[T], value: T) -> bool:
    """Remove the first node whose value equals value."""
    prev: Node[T] | None = None
    cur = self.head

    while cur is not None:
        if cur.value == value:
            if prev is None:
                self.head = cur.next
            else:
                prev.next = cur.next

            if self.tail is cur:
                self.tail = prev

            cur.next = None
            self.size -= 1
            return True

        prev = cur
        cur = cur.next

    return False


# Attach both methods to the class to run standalone examples in the same file.
SinglyLinkedList.insert_after = insert_after
SinglyLinkedList.remove_first = remove_first

ds = SinglyLinkedList[int]()
ds.append(10)
giua = ds.append(20)
ds.append(30)

ds.insert_after(giua, 25)
assert ds.to_list() == [10, 20, 25, 30]
assert ds.remove_first(20) is True
assert ds.to_list() == [10, 25, 30]
assert ds.remove_first(99) is False
assert ds.size == 3
```

In complete code, place `insert_after` and `remove_first` **inside the class definition** rather than monkey-patching as illustrated. The snippet separates method bodies so learners focus on link-editing steps; dynamic method attachment is not an API design recommendation for real projects.

**Special precondition of `insert_after`:** `prev` must **belong to this exact list**. Passing a node from another list can mutate links outside this list and corrupt `size`. A production container might use owner-tagged handles, membership checks, or avoid exposing raw-node APIs.

### 6.3. Access by Index

```python
def get_at(self: SinglyLinkedList[T], index: int) -> T:
    if not (0 <= index < self.size):
        raise IndexError("Index out of bounds")

    cur = self.head
    for _ in range(index):
        assert cur is not None
        cur = cur.next

    assert cur is not None
    return cur.value


SinglyLinkedList.get_at = get_at

ds = SinglyLinkedList[int]()
for x in (4, 7, 9, 12):
    ds.append(x)
assert ds.get_at(0) == 4
assert ds.get_at(3) == 12
```

The `for` loop steps from the head across `index` links. For `index=0`, zero steps are taken; for `index=n-1`, nearly the entire list is traversed. Hence do not repeatedly call `get_at(i)` as if iterating over an array.

**An easy complexity trap:** traversing a linked list via `for i in range(n): get_at(i)` requires:

\[
0+1+2+\cdots+(n-1)=\frac{n(n-1)}2
\]

link steps, i.e., \(O(n^2)\). In contrast, walking directly with `cur = cur.next` takes only \(O(n)\).

### 6.4. Why Must `head`, `tail`, and `size` All Stay Consistent?

We can state the **invariants**:

1. If `size == 0`, then `head is None` and `tail is None`.
2. If `size > 0`, then both `head` and `tail` are valid nodes in the list.
3. If `size > 0`, then `tail.next is None` for a **non-circular** singly linked list.
4. Following `next` from `head` to `None` visits exactly `size` nodes and ends at `tail`.
5. No unintended cycles exist in a linear singly linked list.

Adding/removing a node must preserve all of these invariants. For instance, deleting the sole remaining element without setting `tail=None` makes the list appear empty from `head` while `tail` still points to the old node.

## 7. Edge Cases to Handle

| Scenario | Correct behavior and updates to watch |
| --- | --- |
| Insert into empty list | New node is both `head` and `tail`, `size=1`. |
| Insert at front of non-empty list | New node points to old `head`, update `head`. |
| Append at end with tail | `tail.next` points to new node; `tail` moves to new node. |
| Delete front element | `head` becomes `head.next`. |
| Delete sole element | Both `head` and `tail` become `None`. |
| Delete last node | Update `tail` to previous node and set `tail.next=None`. |
| Delete non-existent value | Do not change links or size; report not found. |
| Duplicate values present | Define whether to delete **first**, **last**, or **all**. |
| Access negative index or index ≥ size | Reject, or document custom convention if negative indices supported. |
| Passing a node not in the list | Must reject or enforce clear precondition. |
| Node shared between two lists | Can corrupt both structures when either modifies links. |

### 7.1. Testing Basic Operations

With `SinglyLinkedList` and the two added methods from Section 6, we can write test cases:

```python
ds = SinglyLinkedList[int]()
assert ds.to_list() == []
assert ds.size == 0
assert ds.head is None
assert ds.tail is None

ds.push_front(5)
assert ds.to_list() == [5]
assert ds.head is ds.tail

assert ds.remove_first(5) is True
assert ds.to_list() == []
assert ds.head is None and ds.tail is None

ds.append(1)
ds.append(2)
ds.append(1)
assert ds.remove_first(1) is True
assert ds.to_list() == [2, 1]
assert ds.tail is not None and ds.tail.value == 1

assert ds.remove_first(1) is True
assert ds.to_list() == [2]
assert ds.tail is ds.head
```

This is **illustrative test code**, not a claim of tests executed in a project. In practice, also test invariants after long operation sequences and invalid inputs.

### 7.2. Checking Invariants with a Verification Function

```python
def kiem_tra_bat_bien(ds: SinglyLinkedList[T]) -> None:
    if ds.size == 0:
        assert ds.head is None and ds.tail is None
        return

    assert ds.head is not None and ds.tail is not None
    assert ds.tail.next is None

    da_tham: set[int] = set()
    dem = 0
    cur = ds.head
    last: Node[T] | None = None

    while cur is not None:
        identity = id(cur)
        assert identity not in da_tham, "Cycle detected"
        da_tham.add(identity)
        dem += 1
        last = cur
        cur = cur.next

    assert dem == ds.size
    assert last is ds.tail
```

In Python, `id(cur)` distinguishes **object identities** during checks while nodes remain alive via references. This function takes \(O(n)\) time and \(O(n)\) space for the visited set, suitable for testing/debugging, **not** necessarily to run after every operation in production.

## 8. Reversing a List: A Pointer-Manipulation Example

Given list:

```text
A -> B -> C -> None
```

we want:

```text
C -> B -> A -> None
```

We use three references:

- `prev`: the reversed portion so far.
- `cur`: the current node being processed.
- `next_node`: saves the next node **before modifying `cur.next`**.

```python
def reverse(self: SinglyLinkedList[T]) -> None:
    prev: Node[T] | None = None
    cur = self.head
    self.tail = self.head

    while cur is not None:
        next_node = cur.next
        cur.next = prev
        prev = cur
        cur = next_node

    self.head = prev


SinglyLinkedList.reverse = reverse

ds = SinglyLinkedList[int]()
for value in (10, 20, 30):
    ds.append(value)
ds.reverse()
assert ds.to_list() == [30, 20, 10]
assert ds.head is not None and ds.head.value == 30
assert ds.tail is not None and ds.tail.value == 10
kiem_tra_bat_bien(ds)
```

### 8.1. Proving Correctness via Loop Invariant

At the start of each iteration:

1. The chain starting at `prev` contains the processed nodes, **linked in reverse order** relative to the original order.
2. The chain starting at `cur` contains the **unprocessed** nodes, keeping their original order.
3. The two chains share no nodes and together comprise all original nodes.

Each iteration takes one node from the front of the unprocessed part and redirects its link to stand at the front of the reversed part. When `cur is None`, no unprocessed nodes remain; `prev` is the head of the completely reversed chain.

Each node is processed once, so time is \(O(n)\). The method keeps a fixed number of **control references**, so auxiliary space is \(O(1)\) in the link-manipulation model. It does not allocate copies of the nodes.

### 8.2. A Wrong Assignment Order Can Lose the List

If we write:

```python
# WRONG if next node is not saved first:
# cur.next = prev
# cur = cur.next
```

after setting `cur.next = prev`, the link to the unvisited part has been overwritten. `cur = cur.next` then moves **backward into the already-processed part**, not forward to the old next node. Hence `next_node = cur.next` must be saved **before changing the link**.

This is a classic example of how a data structure can achieve good time complexity yet **requires careful invariant management**.

## 9. Doubly Linked Lists: Deleting a Known Node in \(O(1)\)

With two links per node:

```text
prev <-> [node] <-> next
```

To remove `node`, connect its two neighbors together:

```text
node.prev.next = node.next
node.next.prev = node.prev
```

This is the **core idea** and requires special handling when a neighbor is absent if sentinels are not used.

### 9.1. Pseudocode with Two Sentinel Nodes

Suppose a doubly linked list has `head_sentinel`, `tail_sentinel`, and all data nodes always lie between the two sentinels. To remove a known data node:

```text
REMOVE(node):
    require node is a data node belonging to the list
    left  = node.prev
    right = node.next
    left.next  = right
    right.prev = left
    node.prev = None
    node.next = None
    size -= 1
```

Because both sentinels sit at the boundaries, `left` and `right` are valid whenever `node` is a data node currently in the list. The number of link reads/writes is constant, so deletion **once you hold the node** is \(O(1)\).

However, **finding a node by value** still takes \(O(n)\). Having `prev` does not magically create a value lookup table.

### 9.2. Keeping Bidirectional Links Consistent

For two consecutive nodes A and B:

\[
A.next=B\quad\Longleftrightarrow\quad B.prev=A
\]

in a standard doubly linked list, aside from special rules at sentinels or circular boundaries.

If deleting B updates `A.next` while forgetting `C.prev`, forward traversal may look right while backward traversal breaks. Therefore bidirectional invariants must be verified, not only `to_list` walking from the front.

### 9.3. Inserting Before a Known Node

With sentinels, inserting X before B:

```text
left = B.prev
X.prev = left
X.next = B
left.next = X
B.prev = X
```

This takes \(O(1)\) because B is already known. **If only the 1000th position index is known**, finding B still typically takes \(O(n)\).

## 10. Cycle Detection with Two Pointers

In a **non-circular** singly linked list, the last node must have `next=None`. Yet due to update bugs or node-merging mistakes, a list can develop a cycle:

```text
head -> [A] -> [B] -> [C] -> [D]
                ^             |
                +-------------+
```

If traversing with:

```python
# Unsafe when the list contains a cycle:
# while cur is not None:
#     cur = cur.next
```

the loop will never terminate if the path from `head` enters the cycle.

### 10.1. Floyd's "Tortoise and Hare" Algorithm

Maintain two references:

- `slow` advances **one link** per iteration.
- `fast` advances **two links** per iteration.

If a cycle exists, the two pointers eventually meet. If no cycle exists, `fast` reaches the end.

```python
def co_chu_trinh(head: Node[T] | None) -> bool:
    slow = head
    fast = head

    while fast is not None and fast.next is not None:
        assert slow is not None
        slow = slow.next
        fast = fast.next.next

        if slow is fast:
            return True

    return False


a = Node(1)
b = Node(2)
c = Node(3)
a.next = b
b.next = c

assert co_chu_trinh(a) is False
c.next = b
assert co_chu_trinh(a) is True
c.next = None  # Restore linear chain.
```

### 10.2. Why Do the Two Pointers Meet?

Once both have entered the same cycle of length \(k\), each iteration moves `fast` **one relative position** ahead of `slow` modulo \(k\). Their positional difference steps through values modulo \(k\), so after finitely many iterations they land on the same node.

If there is no cycle, `fast` cannot traverse finitely many nodes forever without hitting `None`.

**Cost:** \(O(n)\) time in the number of nodes reachable before/within the cycle and \(O(1)\) auxiliary space. The method needs no `visited` set, saving memory compared to using a hash table of node identities.

**Note:** an **intentionally circular** linked list will be reported as having a cycle—that is not a bug. Whether it is valid depends on the **specification of the structure being checked**.

## 11. LRU Cache: Why Combine a Doubly Linked List with a Hash Table?

**LRU** (*Least Recently Used*) is an eviction policy that removes the **least recently accessed** item when a cache reaches its capacity limit.

A cache must support:

1. `get(key)`: look up value by key; if found, mark the item as most recently used.
2. `put(key,value)`: add or update an item; mark it as newly used.
3. When full, evict the item **unused for the longest time**.

With only a linked list, **lookup by key** costs \(O(n)\). With only a hash table, **identifying the least recently used item** does not happen in \(O(1)\) without also tracking recency order. Combining both structures solves the two halves of the problem.

### 11.1. Complementary Two-Structure Model

```text
Hash table:
  "A" -> node(A)
  "B" -> node(B)
  "C" -> node(C)

Doubly linked list from least recent to most recent:
  HEAD <-> [B] <-> [A] <-> [C] <-> TAIL
            ^                    ^
       least recent         most recent
```

- The hash table maps `key → node` for expected \(O(1)\) node lookup.
- The doubly linked list lets us **unlink a known node** and **attach it at the back** in \(O(1)\).
- The node right after the head sentinel is the **least recently used** item.

When A is accessed, the program unlinks A from its old spot and attaches it next to the tail sentinel. When D is inserted at full capacity, B is unlinked from the front and key B is deleted from the hash table.

### 11.2. An Illustrative Implementation

The example uses string keys and string values; `None` only represents **key absent**, so we do not use `None` as a valid data value.

```python
from __future__ import annotations

from dataclasses import dataclass


@dataclass(eq=False)
class Entry:
    key: str | None
    value: str | None
    prev: Entry | None = None
    next: Entry | None = None


class LRUCache:
    def __init__(self, capacity: int) -> None:
        if capacity < 0:
            raise ValueError("capacity must be non-negative")

        self.capacity = capacity
        self.nodes: dict[str, Entry] = {}
        self.left = Entry(None, None)   # Least-recent sentinel.
        self.right = Entry(None, None)  # Most-recent sentinel.
        self.left.next = self.right
        self.right.prev = self.left

    def _unlink(self, node: Entry) -> None:
        a, b = node.prev, node.next
        assert a is not None and b is not None
        a.next = b
        b.prev = a
        node.prev = None
        node.next = None

    def _append_recent(self, node: Entry) -> None:
        last = self.right.prev
        assert last is not None
        node.prev = last
        node.next = self.right
        last.next = node
        self.right.prev = node

    def get(self, key: str) -> str | None:
        node = self.nodes.get(key)
        if node is None:
            return None
        self._unlink(node)
        self._append_recent(node)
        return node.value

    def put(self, key: str, value: str) -> None:
        if self.capacity == 0:
            return

        old = self.nodes.get(key)
        if old is not None:
            old.value = value
            self._unlink(old)
            self._append_recent(old)
            return

        node = Entry(key, value)
        self.nodes[key] = node
        self._append_recent(node)

        if len(self.nodes) > self.capacity:
            victim = self.left.next
            assert victim is not None and victim is not self.right
            assert victim.key is not None
            self._unlink(victim)
            del self.nodes[victim.key]


cache = LRUCache(2)
cache.put("A", "alpha")
cache.put("B", "beta")
assert cache.get("A") == "alpha"  # A is now most recently used.
cache.put("C", "gamma")           # Evict B.
assert cache.get("B") is None
assert cache.get("A") == "alpha"
assert cache.get("C") == "gamma"

empty_cache = LRUCache(0)
empty_cache.put("A", "alpha")
assert empty_cache.get("A") is None
```

### 11.3. Time and Space Analysis

Under standard hash table assumptions:

| LRU operation | Node lookup | Link move/remove | Total cost |
| --- | --- | --- | --- |
| `get` existing key | \(O(1)\) expected | \(O(1)\) | \(O(1)\) expected |
| `get` missing key | \(O(1)\) expected | None needed | \(O(1)\) expected |
| `put` existing key | \(O(1)\) expected | \(O(1)\) | \(O(1)\) expected |
| `put` new key when full | \(O(1)\) expected | \(O(1)\) | \(O(1)\) expected |

With at most \(c\) entries, both the hash table and doubly linked list need \(O(c)\) memory for metadata and references, excluding actual value sizes.

This example shows that linked list benefits often emerge when the structure is **paired** with a fast way to locate nodes. Without the hash table, finding an LRU key still takes \(O(n)\).

### 11.4. Limitations of the Cache Example

The code above illustrates **sequential** LRU logic using string values. Real systems may also need:

- Concurrency protection via synchronization mechanisms.
- Time-based expiration policies (*TTL*).
- Limits by **byte size**, not just entry count.
- Error handling when loading data and updating the cache.
- Avoiding retaining sensitive data longer than policy permits.
- Distinguishing a cache miss from a valid `None` value if storing `None` is allowed.

In Python, `collections.OrderedDict` or a dedicated caching library is usually more practical than rolling a custom doubly linked list. The goal here is explaining **why combining structures yields efficient operations**, not recommending building a production cache from a short example.

## 12. Stacks, Queues, and Linked Lists

Linked lists can serve as the **backing implementation** for multiple *abstract data types (ADT)*.

### 12.1. Stack — LIFO

The stack ADT typically provides:

- `push(x)`: place an element on top.
- `pop()`: remove and return the top element.

Using the head node as the top of a singly linked list makes both `push_front` and `pop_front` \(O(1)\).

```text
top/head -> [C] -> [B] -> [A] -> None
push(D)
top/head -> [D] -> [C] -> [B] -> [A] -> None
```

However, a **dynamic array** is also an efficient stack implementation: appending/popping at the end is typically \(O(1)\) amortized with good memory locality. There is no mandatory reason to use a linked list for every stack.

### 12.2. Queue — FIFO

The queue ADT typically provides:

- `enqueue(x)`: add to the back.
- `dequeue()`: remove from the front.

With a singly linked list maintaining **both `head` and `tail`**, both operations are \(O(1)\) in the standard model.

```text
head -> [A] -> [B] -> [C] -> None
                            ^
                           tail

enqueue(D):
head -> [A] -> [B] -> [C] -> [D] -> None

dequeue():
head -> [B] -> [C] -> [D] -> None
```

If **`tail` is not kept**, `enqueue` may have to traverse \(O(n)\) to find the end. If using Python `list.pop(0)`, the program typically shifts remaining elements, failing to match the complexity of a well-implemented queue.

In real Python code, `collections.deque` is usually the right choice for FIFO because it supports efficient two-end additions/removals without manually managing node references.

### 12.3. ADT Differs from Implementation

**Stack** and **queue** specify the **operations and ordering rules** provided, without mandating a particular memory structure. A queue can be implemented with a linked list, an array-backed circular buffer, or another optimized structure.

This is a key design lesson: first define the **operation interface**, then select a representation with matching cost characteristics.

## 13. Memory and Real-World Performance Trade-Offs

Big-O reasoning tells us much about asymptotic growth as \(n\) becomes large, but is insufficient to decide every case.

### 13.1. Per-Node Overhead

In an idealized model, each singly linked node holds a value and one link; a doubly linked node adds `prev`. In real environments, each node object may also carry:

- Runtime-managed object metadata.
- Address *alignment* requirements.
- Allocation and deallocation costs.
- Memory for references and hash structures when paired.

Thus with many small elements, a linked list can consume **more memory than** a contiguous array. Nor should one claim every node always costs "8 pointer bytes" in every environment: reference size depends on architecture and representation.

### 13.2. Memory Locality (*Cache Locality*)

When traversing an array, consecutive slots lie close together in memory. The CPU can leverage block loading and access prediction.

With a linked list, the next node may sit far away in memory and **its address is only known after reading the current node**. This phenomenon is called **pointer chasing** and can incur frequent memory stalls.

Consequently, even though traversing an array and traversing a linked list are both \(O(n)\), **actual runtime can differ substantially**.

```text
Array:
  slot 0 | slot 1 | slot 2 | slot 3 | slot 4   (nearby locations)

Linked:
  node A (region 1) --> node B (region 9) --> node C (region 3)
```

This diagram is illustrative; allocators can sometimes place nodes nearby, and linked structures are not always completely scattered.

### 13.3. Allocation and Deallocation

Adding a node may require a new object allocation. In manual memory management languages, ensure:

- No leaks of unlinked nodes.
- No use-after-free pointers.
- No double-freeing the same node.
- No corrupted links if an operation fails midway.

In garbage-collected languages like Python, many memory safety bugs are handled by the runtime, yet **reference cycles, retaining references too long, and object memory overhead** can still affect the system.

### 13.4. Arrays Also Have Efficient Update Patterns

If many elements are appended at the end, dynamic arrays fit well. If deleting an element from a list **without needing to preserve order**, the **swap-with-last-and-pop** trick avoids shifting \(O(n)\) elements, provided the target position is known and reordering is permitted.

However, that trick is **invalid** when element order is part of the specification. Once again, **complexity must be tied to the business invariants that must hold**.

## 14. Connections to Operating Systems, Networks, and Databases

### 14.1. Operating Systems: Task Lists and Local Linking

In operating systems, many object collections require insertion/removal and traversal: tasks, buffers, waiting resources, or items in memory policies.

Link-based structures can fit when:

- Nodes already have distinct identities and are directly referenced.
- Nodes must frequently be unlinked or moved between lists.
- Local update cost matters more than indexed access.

Some designs use an **intrusive linked list**: link fields live directly inside the managed object rather than allocating a separate wrapper node per element. This can reduce allocation overhead and improve data layout, though it demands careful management of lifetimes, list membership, and pointers.

Do not claim every OS uses a single linked list for its scheduler: actual structures vary by scheduling policy and system version, using balanced trees, heaps, queues, or combinations of structures.

### 14.2. Networks: Buffer Chains and Packet Data

In networking, a single message's data may span **multiple buffers**. A chain of references to those buffers enables per-chunk manipulation without always copying all bytes into one large array.

Yet there is a difference between:

- **Splitting into multiple linked buffers.**
- **A per-byte linked list.**

Creating a separate node for **every byte** typically carries huge overhead. Many systems choose **block/chunk** structures to reduce node count and preserve memory locality.

When transmitting over a network, in-memory representation also does not dictate wire byte order. Protocols must define explicit **serialization formats** and size limits.

### 14.3. Databases: B+ Tree Leaves Can Link Together

Many DBMSs use **B-tree/B+ tree** index structures. Many B+ tree implementations link leaf nodes to the next leaf to support range scans once a starting point is found.

Here:

- The index hierarchy **locates the starting key or position**.
- Links between leaves enable **sequential forward traversal**.

This is an example of combining **structured access** with **linked traversal**, rather than storing an entire database's rows as a singly linked list.

Range queries perform well because leaf pages typically hold **multiple records**, not a single value per node as in textbook linked list examples.

### 14.4. Caches and Buffer Pools

The LRU cache in Section 11 shows that the hash table handles **fast lookup**, while the doubly linked list **maintains usage order**.

For a cache to be correct, beyond link edits it also needs origin consistency policies, capacity limits, and concurrency handling when multiple threads request the same key. A fast structure does not guarantee cached results remain consistent with the authoritative source.

## 15. Correctness Under Multiple Threads and Concurrent Mutations

The singly linked list in Section 6 assumes sequential operations. When **two threads** update the list concurrently, interleaved reference updates can lose a node or leave intermediate broken state.

Suppose two threads call `push_front(X)` and `push_front(Y)`, both reading `head=A` before updating:

```text
Thread X: X.next = A
Thread Y: Y.next = A
Thread X: head = X
Thread Y: head = Y
```

Afterward `head=Y`, and X is no longer reachable from `head`. An insertion suffered a **lost update**.

For safety, systems may need:

- **Locks** protecting structural updates.
- Purpose-built concurrent data structures.
- Memory ordering and atomic operations if using lock-free techniques.
- Lifetime management rules so a node is not freed while another thread uses it.

In lock-free algorithms, issues like the **ABA problem** and **safe memory reclamation** make implementation far harder than single-threaded code. Never take a textbook `push_front` example into multi-threaded code assuming it is thread-safe.

### 15.1. References or Iterators After Deletion

If external code holds a reference to a node, deleting that node from the list **does not immediately make the reference vanish**. In Python, the object stays alive while referenced; yet it is **no longer a member of the list**.

An API like `insert_after(node, value)` must specify behavior when given a **detached node**. Without checks, it could mutate links on a detached chain while incrementing the main list's `size`.

Container libraries across languages have their own rules on **iterator validity**; do not extrapolate Python examples to all languages.

## 16. A Design Case: A Task List Requiring Frequent Updates

Suppose an application manages a task list:

- Displays 100,000 tasks in order.
- Allows selecting the \(i\)-th task on screen.
- Supports adding tasks at the front or back.
- Allows dragging and dropping a selected task to another position.

Someone might propose a linked list because "drag-and-drop is an \(O(1)\) link change." Let's examine the questions carefully:

### 16.1. If the UI Is Index-Based

A user selects "row 54,321." If the structure only has `head`, the program must walk from the front to that row. Finding the source/target position can be \(O(n)\).

If the UI requires **continuous scrolling and random access**, a dynamic array or indexed structure may be far more convenient.

### 16.2. If the UI Holds Node Handles

Suppose each task has a unique ID and the app maintains a hash table `task_id → node` into a doubly linked list. When a user drags an **already-identified** task after another **already-identified** task, unlinking and re-attaching the node can take \(O(1)\) expected time for handle lookup plus link edits.

However, one must still:

- Keep the hash table synchronized on additions/deletions.
- Prevent use of stale handles.
- Define ordering when two drag-and-drop requests occur concurrently.
- Provide fast pagination, positional lookup, and rendering.

A doubly linked list **does not automatically provide** fast "row \(i\)" lookup without an auxiliary order-statistic structure.

### 16.3. Conclusion for the Case

If the workload is dominated by index-based reads, a pure linked list is usually **not** the first choice. If the workload is dominated by relocating already-handled nodes and high-frequency order edits, a doubly linked list paired with a lookup table can be attractive.

The final decision must rest on **actual access and update patterns**, memory limits, and benchmarks—not a single \(O(1)\) cell in a theory table.

## 17. Common Mistakes

| Claim or mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| "Middle insertion in a linked list is always \(O(1)\)." | Finding the middle node by index/value can be \(O(n)\). | Separate **finding** cost from **link-editing** cost. |
| "A doubly linked list reads the \(i\)-th element in \(O(1)\)." | Having `prev` does not grant random access. | Walk from front/back or pick an indexed structure. |
| "Having `tail` makes deleting the end of a singly linked list \(O(1)\)." | The node **before `tail`** is still needed. | Use a doubly linked list or maintain extra state. |
| "Just updating `prev.next` completes deletion." | Can forget `tail`, `size`, or reverse links. | Write invariants and test edge cases. |
| "Python `list` is a linked list." | Standard Python `list` is a dynamic array. | Choose `list`, `deque`, or a custom structure per need. |
| "Every `append` to an array is \(O(1)\) worst case." | Capacity expansion may copy elements. | Distinguish amortized average from worst case. |
| "Two \(O(n)\) traversals run at the same speed." | Memory locality and allocation overhead differ. | Measure with realistic sizes and workloads. |
| "Holding a node reference always makes deletion safe." | Node may belong to another list or already be detached. | Verify ownership and handle validity. |
| "Checking `next is None` always terminates traversal." | Circular lists or buggy cycles have no `None`. | Specify list type and termination conditions. |
| "Custom linked lists are always faster than library containers." | Libraries optimize memory, allocation, and edge cases. | Prefer standard containers and benchmark when needed. |
| "Updating a few pointers is automatically thread-safe." | Interleaved updates can drop nodes. | Use locks or specialized concurrent structures. |
| "Removing from a list means all references to the node disappear." | External handles may still exist. | Manage lifetimes, iterator validity, and object ownership. |

## 18. Practice Exercises and Suggested Answers

### Exercise 1 — Counting Access Steps

A singly linked list has 1,000 nodes, keeping only `head`. To access the node at index 999 (0-based), how many `next` links must be traversed?

**Answer:** 999 links. Cost is \(O(n)\) worst case. If all elements must be read, traverse once continuously from `head` rather than calling indexed lookup per element.

### Exercise 2 — Inserting at Front and Back

Start with an empty list. Execute:

```text
append(10)
push_front(5)
append(20)
pop_front()
```

Write the state of `head`, `tail`, and `size` after each operation.

**Suggested answer:**

| Operation | Sequence of values | head | tail | size |
| --- | --- | --- | --- | ---: |
| Initial | `[]` | `None` | `None` | 0 |
| `append(10)` | `[10]` | 10 | 10 | 1 |
| `push_front(5)` | `[5,10]` | 5 | 10 | 2 |
| `append(20)` | `[5,10,20]` | 5 | 20 | 3 |
| `pop_front()` | `[10,20]` | 10 | 20 | 2 |

Values in the `head`/`tail` columns show **node values** for readability, not replacements for node references.

### Exercise 3 — Finding the Bug in Insertion

Consider:

```python
def chen_sai(prev, node):
    prev.next = node
    node.next = prev.next
```

The goal is to insert `node` after `prev` while keeping all existing nodes. Where is the bug?

**Answer:** After `prev.next = node`, `prev.next` is already `node`. The next line sets `node.next = node`, creating a self-loop and losing the link to the rest of the list. Correct version:

```python
node.next = prev.next
prev.next = node
```

Assumes `node` is a fresh node not yet in any list. If it already resides in another or the same list, unlinking and extra checks are required.

### Exercise 4 — Deleting the Tail of a Singly Linked List

List: `A → B → C → None`, with `head=A` and `tail=C`.

Why can we not just use `tail=C` to delete C by editing `tail` once while keeping the list valid?

**Answer:** We need the node before C, which is B, to set `B.next=None` and `tail=B`. A singly linked list has no `prev` link in C. Without a reference to B, we must walk from the front, costing \(O(n)\).

### Exercise 5 — Choosing a Structure for a Queue

A system ingests and processes jobs in FIFO order, needing only back `enqueue` and front `dequeue`. Compare:

1. Dynamic array with `pop(0)`.
2. Singly linked list with head + tail.
3. `collections.deque` in Python.

**Hint:** (1) may shift \(O(n)\) elements per front removal. (2) provides two \(O(1)\) operations if head/tail are updated properly. (3) is usually the practical Python choice, optimizing both-end additions/removals. Custom linked lists should only be written for learning, specialized structural control, or proven performance needs.

### Exercise 6 — Reversing a List

Given `1 → 2 → 3 → 4 → None`. Describe `prev` and `cur` after the first two iterations of the link-reversal algorithm.

**Answer:**

- Before iteration 1: `prev=None`, `cur=1`.
- After iteration 1: `prev` heads `1→None`, `cur=2`.
- After iteration 2: `prev` heads `2→1→None`, `cur=3`.

The next node must be saved before modifying `cur.next`.

### Exercise 7 — Doubly Linked List and Deleting a Known Node

Given `A ↔ B ↔ C`, holding a reference to B. List the links that must be updated to remove B.

**Answer:** Set `A.next=C` and `C.prev=A`; if using sentinels or a node-managed interface, also update B's state and `size`. Cost is \(O(1)\) because B and its links are already held.

### Exercise 8 — LRU Cache of Capacity 2

An initially empty cache executes:

```text
put(A,1)
put(B,2)
get(A)
put(C,3)
```

Which entry is evicted and why?

**Answer:** B is evicted. After `get(A)`, A is the most recently used entry; B is the least recent. When C is added past capacity, the LRU policy evicts B. A hash table is needed to locate entries and a doubly linked list to manage recency order quickly.

### Exercise 9 — Search Cost Plus Insertion Cost

An element must be inserted after position 500 in a 10,000-node singly linked list. The program holds only `head` and the position index, not a node handle. Is the time \(O(1)\) or \(O(n)\)?

**Answer:** Locating the node by index requires walking through many links, so in general it is \(O(n)\) in the list size/requested position. **At the fixed position 500 specifically**, treating 500 as a constant independent of \(n\), the step count is constant for all sufficiently large lists; however, when analyzing insertion at an **input index that can scale with \(n\)**, worst-case complexity is \(O(n)\). Editing two links once the node is found remains \(O(1)\).

### Exercise 10 — Detecting Link Cycles

A tail node accidentally points back to a middle node. Explain:

1. Why traversing until `None` may never terminate?
2. How Floyd's tortoise-and-hare algorithm detects it?
3. What to do if a circular list is **by intentional design**?

**Hint:** (1) The chain never encounters `None`. (2) Two pointers stepping by 1 and 2 will meet inside the cycle. (3) Traverse using one full cycle or node count, rather than treating every cycle as an error.

### Exercise 11 — Choosing for a Display Data Table

An app displays 100,000 rows, scrolls to arbitrary indices, rarely inserts in the middle, and frequently appends at the end. Should a linked list be chosen solely because node add/remove is \(O(1)\)?

**Hint:** Not necessarily. Indexed access and end appends are operations dynamic arrays excel at: \(O(1)\) access, \(O(1)\) amortized append, good memory locality. Choose by actual workload patterns rather than one convenient linked-list operation.

### Exercise 12 — Invariant When Deleting the Sole Element

A list has exactly one node X: `head=tail=X`, `size=1`. When deleting the front, which fields must change?

**Answer:** `head=None`, `tail=None`, `size=0`. Changing only `head` while leaving `tail=X` violates the empty-list invariant.

## 19. Decision Process: Linked List or Dynamic Array?

When choosing a structure for a problem, answer:

1. **What is the primary operation?** Indexed access, traversal, two-end add/remove, key lookup, or insert after a known node?
2. **Do you already hold a reference to the target node?** If not, the cost of locating the node may dominate.
3. **Must absolute order be preserved?** If not, certain array deletions can be very fast.
4. **Can you maintain extra `tail` or hash tables?** Auxiliary structures speed operations but increase maintenance cost.
5. **What are the data sizes and types?** For small data, object overhead and memory locality may matter more than Big-O order.
6. **Are there concurrent operations?** Basic nodes are not automatically safe under multi-threaded updates.
7. **Does the language provide a suitable standard structure?** Prefer reliable standard libraries unless there is a specific reason not to.
8. **Have invariants and edge cases been verified?** Especially empty list, single node, front/back, cycles, and foreign nodes.
9. **Has it been measured under realistic conditions?** Compare time, allocations, memory, and primary operation latency.

### 19.1. Quick Selection Table

| Prominent need | Structure usually worth considering |
| --- | --- |
| Frequent random access `a[i]` | Array or dynamic array. |
| Sequential traversal of very many elements | Arrays usually have memory locality advantages. |
| FIFO add/remove at front and back | Deque or singly linked list with head/tail. |
| Insert/delete around a known node preserving order | Doubly or singly linked list depending on whether predecessor is needed. |
| Key access while maintaining usage order | Hash table + doubly linked list, e.g., LRU. |
| Many key-order or range queries | Ordered structures, such as balanced trees or suitable indices. |
| Storing data mainly for columnar analytics | Structures/formats optimized for scans and batching, not necessarily linked lists. |

**Note:** this table is a design guide, not a substitute for analyzing the interface, correctness constraints, and specific resources of the application.

## 20. Summary

A linked list represents an ordered sequence via **nodes holding values and references**, rather than relying on contiguous array slot positions:

- **Singly linked lists** keep a `next` link, convenient for front insert/delete and insert/delete **after a known node**; indexed lookup or finding predecessors typically requires traversal.
- **Doubly linked lists** additionally keep `prev`, allowing relocation or deletion of **a known node** in \(O(1)\), at the cost of extra memory and maintaining both link directions.
- **Circular lists** suit certain cyclic workflows but need explicit termination rules; unintended cycles in linear lists can be detected with Floyd's two-pointer algorithm.
- **Dynamic arrays** generally excel at \(O(1)\) indexed access, sequential traversal, and \(O(1)\) amortized end-append. Linked lists are not automatically faster due to allocation overhead, metadata, and scattered memory access.
- **Performance depends on operation and preconditions:** \(O(1)\) link editing **does not mean** inserting at an arbitrary index is \(O(1)\) if finding the position takes \(O(n)\).
- **Combining structures** often matters more than picking a single structure: hash table + doubly linked list enables an LRU cache to achieve both fast lookup and fast recency management.

Whenever facing a problem involving reordering elements, ask three questions: **"Do I need to immediately read the \(i\)-th element?", "Do I already know the exact target node or must I search for it?", and "Is the cost of maintaining links, memory, and consistency worthwhile compared to a dynamic array?"** Answering these three questions accurately lets you choose data structures based on the nature of the problem rather than a slogan that "linked lists update fast."
