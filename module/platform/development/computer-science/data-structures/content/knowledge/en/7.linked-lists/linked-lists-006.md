# Doubly Linked Lists and Bidirectional Links

## 1. Problem Statement: Why Is One Link Direction Not Enough?

A music player application maintains a playlist of songs. Users need to skip to the next track, go back to the previous track, delete the currently playing track, and move a selected track to the front of the queue. A **singly linked list** allows moving to the next node, yet given only a reference to the current node, finding the preceding node is not straightforward. A **doubly linked list** solves that limitation by having each node store links **to both the previous node and the next node**.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while analyzing **invariants, operations, and time/memory complexity** to select the right structure. This lesson belongs to the **Linked Lists** chapter and focuses on bidirectional representation, preserving invariants on insertion/deletion, and the practical limits of this structure.

After this lesson, you can:

1. Draw a doubly linked list and explain the roles of **head**, **tail**, **prev**, and **next**.
2. State, check, and preserve **bidirectional link invariants**.
3. Perform insertion, deletion, forward traversal, backward traversal, and moving a known node.
4. Explain accurately why inserting/deleting a **referenced** node is usually O(1), while **searching for a node** can be O(n).
5. Build a doubly linked list with two **sentinel** nodes to reduce boundary branches.
6. Evaluate memory costs, real-world performance, and applications such as an LRU cache or browser history.

## 2. Anatomy of a Node in a Doubly Linked List

A node typically consists of three logical components:

| Field | Role |
| --- | --- |
| **value/data** | Data stored by the node |
| **prev** | Reference to the immediately preceding node |
| **next** | Reference to the immediately following node |

Example of a list containing three values A, B, C:

~~~text
       head                            tail
         |                               |
         v                               v
null <- [ A ] <----> [ B ] <----> [ C ] -> null
         prev  next    prev  next    prev  next
~~~

By convention for a linear doubly linked list, **head.prev** is null and **tail.next** is null. If the list is empty, both head and tail can be null. If there is exactly one node, head and tail point to the **same node**.

For node B:

- **B.prev** points to A;
- **B.next** points to C;
- **A.next** points to B;
- **C.prev** points to B.

Having two link directions allows moving from A to C through B, or returning from C to A through B as well. However, **prev is not maintained automatically**: whenever changing next, the program must also update the matching prev.

### 2.1. Comparing Singly and Doubly Linked Lists

| Feature | Singly linked list | Doubly linked list |
| --- | --- | --- |
| References in each node | next | prev and next |
| Traverse from front to back | Yes | Yes |
| Traverse from back to front | Not directly, if storing only next | Yes, when tail is stored |
| Insert after known node | O(1) | O(1) |
| Insert before known node | Usually requires finding predecessor: O(n) | O(1) |
| Delete known node | Usually requires predecessor, unless special case | O(1) |
| Memory per node | Fewer references | Adds one prev reference |
| Link update complexity | Fewer links | Must keep both directions synchronized |

**Important condition:** The comparison table assumes a direct reference to the relevant node is already held. If the operation asks to delete **value X** without knowing where the node holding X resides, both structures may still need an **O(n) traversal** to find it.

## 3. Invariants of a Bidirectional Linked List

An **invariant** is a condition that must hold before and after every public operation. If an invariant is broken, traversal may loop infinitely, skip elements, or hit invalid references.

For a standard linear doubly linked list, verify:

1. If the list is **empty**: head = null, tail = null, size = 0.
2. If the list is **non-empty**: head.prev = null and tail.next = null.
3. For every adjacent pair **A.next = B**, we must have **B.prev = A**.
4. Similarly, when **B.prev = A**, we must have **A.next = B** in a valid node chain.
5. Traversing from head to tail, the actual node count must equal **size**, and each node occupies a unique position in the list.
6. Traversing backward from tail to head, the resulting order must be the **reverse** of forward traversal.
7. Deleted nodes are no longer linked in the list; a single node must not simultaneously belong to two lists using the same prev/next system.

### 3.1. Expressing Invariants Formulaically

For a node x in the list:

\[
x.next \ne null \Rightarrow x.next.prev = x
\]

and

\[
x.prev \ne null \Rightarrow x.prev.next = x.
\]

These are **local** conditions on each node. They are necessary yet not sufficient to prove everything is right: a structure can contain an **unintended cycle**, a chain disconnected from head, or a wrong size. Therefore, validating the entire structure must also track the start, the end, and the count of reachable nodes.

### 3.2. Visualizing a Broken Link

~~~text
Valid:
[ A ] --next--> [ B ] --next--> [ C ]
[ A ] <--prev-- [ B ] <--prev-- [ C ]

Broken:
A.next = B, B.next = C, yet C.prev = A.

Forward traversal A -> B -> C may still appear fine;
backward traversal C -> A skipped B.
~~~

This bug is easily hidden if tests only exercise the **next** direction. Always test both directions and boundary cases.

## 4. Bidirectional Access and Traversal

Given a reference to head, forward traversal starts at head and follows next to null. Given tail, backward traversal starts at tail and follows prev to null.

~~~text
Forward traversal:   A -> B -> C -> D
Backward traversal:  D -> C -> B -> A
~~~

Suppose there are n nodes:

- Traversing **all** nodes from either end takes O(n) time.
- Stepping from a **known node** to the next or previous node is O(1).
- Accessing the **`i`-th node** is not O(1) like an array: you must follow links. With both head and tail, you can start from the closer end, yet worst-case complexity remains **O(n)**.
- Searching for a node by **value** without a secondary index remains O(n) in the worst case.

For example, if n = 1000 and you want the node at index 990, you can start at tail and step back 9 times when tail is maintained. This reduces actual step counts without changing asymptotic order: reaching the middle of the list still takes O(n) steps.

**Distinction:** A doubly linked list is not a structure supporting fast **random access**, despite having two link directions.

## 5. Inserting a Node: Four Connections Must Be Updated

Suppose we want to insert node X **between A and B**, under the initial condition **A.next = B** and **B.prev = A**.

~~~text
Before: [ A ] <----------> [ B ]

After:  [ A ] <--> [ X ] <--> [ B ]
~~~

Operation specification:

- **Precondition:** A and B are two adjacent nodes of the same list; X is a new node not yet in the list.
- **Postcondition:** X sits right after A and before B; old nodes preserve order; size increases by 1.
- **Invariant:** A.next = X; X.prev = A; X.next = B; B.prev = X.

An intuitive link-update sequence is:

~~~text
1. X.prev = A
2. X.next = B
3. A.next = X
4. B.prev = X
5. size = size + 1
~~~

Only a fixed number of reference assignments are needed, so **inserting between two known nodes is O(1)**, independent of n. However, obtaining A/B when the problem provides only an index or value may have already cost O(n) to locate the position.

### 5.1. Inserting After a Known Node

Given pointer x to an existing node and needing to insert y right after x:

~~~text
right  = x.next
y.prev = x
y.next = right
x.next = y
if right != null:
    right.prev = y
else:
    tail = y
size = size + 1
~~~

When **x is tail**, tail must be updated. In a sentinel-free linear list, the `right = null` case must be handled separately.

### 5.2. Inserting Before a Known Node

Given pointer x to an existing node and needing to insert y right before x:

~~~text
left   = x.prev
y.next = x
y.prev = left
x.prev = y
if left != null:
    left.next = y
else:
    head = y
size = size + 1
~~~

Thanks to **prev**, there is no need to traverse from head to find the node preceding x. This is the main advantage of a doubly linked list.

### 5.3. Inserting at the Front and End

When head and tail are stored, front and back insertions can both be O(1):

- **Front insertion:** link the new node to the current head, then update head.
- **Back insertion:** link the new node to the current tail, then update tail.

However, empty lists must be handled: the new node must simultaneously become **both head and tail**. This is an easy spot to forget updating one of the two ends, leaving a list with size = 1 that cannot traverse backward.

## 6. Deleting a Known Node: O(1) Thanks to `prev` and `next`

Suppose we want to remove node X between A and B:

~~~text
Before: [ A ] <--> [ X ] <--> [ B ]

After:  [ A ] <------------> [ B ]
             [ X ] (detached)
~~~

Specification:

- **Precondition:** X is a data node currently belonging to the list.
- **Postcondition:** X no longer appears during traversal; A and B become adjacent nodes; size decreases by 1.
- **Invariant:** A.next = B and B.prev = A; head and tail updated when needed.

For interior nodes:

~~~text
left  = X.prev
right = X.next
left.next = right
right.prev = left
X.prev = null
X.next = null
size = size - 1
~~~

Deleting a middle node via four primary link updates and decrementing size is O(1). Yet when X is head or tail in a **sentinel-free** list, one side may be null and must be handled accordingly. When deleting the sole remaining node, **both head and tail** become null.

### 6.1. Why Isn't Deletion by Value Always O(1)?

These two requests **differ**:

1. "Delete **the node X I already hold a reference to**": can be O(1).
2. "Delete **the first node containing value v**": must search for v, which can be O(n), before detaching the node in O(1).

Therefore the overall deletion by value is **O(n) worst case**, unless another index structure such as a hash map from keys to nodes exists.

### 6.2. Handling a Node After Detaching

Once removed, clear X's prev/next links if memory management and API contracts permit. This helps:

- Avoid leaving old nodes pointing into other nodes and misleadingly appearing still in the list.
- Clarify the **detached node state**, helping catch accidental double deletion.
- In automatically memory-managed languages, avoid retaining unnecessary references.

In C/C++, memory deallocation, ownership, and pointer validity must be designed separately; modifying prev/next **does not automatically free** the node.

## 7. Edge Cases That Must Be Tested

| Situation | What must hold after the operation |
| --- | --- |
| Insert into empty list | Head and tail both point to the new node; prev/next empty |
| Insert before head | Head moves to new node; old head's prev points to new node |
| Insert after tail | Tail moves to new node; old tail's next points to new node |
| Delete middle node | Both neighbors point directly to each other in both directions |
| Delete head when other nodes remain | New head has prev = null |
| Delete tail when other nodes remain | New tail has next = null |
| Delete the sole node | Head = tail = null; size = 0 |
| Delete on empty list | Return error/missing-element result per interface, never access null |
| Delete a detached node | Must reject or handle intentionally; do not decrement size again |
| Move node to another list | Must detach from old list first, avoiding one node in two chains |

Some bugs only surface in a list with **exactly one element** or when inserting/deleting at **boundaries**. Testing only insertions/deletions in the middle of a long list is insufficient.

## 8. Sentinels: Reducing Special Handling for Front and Back

A popular implementation uses **two sentinel nodes**: node **HEAD** placed before all data nodes and node **TAIL** placed after all data nodes. The two sentinels **are not counted in size** and do not appear in traversal output.

~~~text
Empty list:
[HEAD] <----------------> [TAIL]
  next -------------------> |
  | <------------------- prev

With values A, B, C:
[HEAD] <--> [A] <--> [B] <--> [C] <--> [TAIL]
~~~

With two sentinels, **every data node has two neighbors** in link terms: possibly a sentinel on one or both sides. Consequently:

- **Prepending** inserts between HEAD and HEAD.next.
- **Appending** inserts between TAIL.prev and TAIL.
- **Deleting any data node** always connects its two neighbors.
- An empty list still maintains HEAD.next = TAIL and TAIL.prev = HEAD.

This reduces **`if head is null`** or **`if node is tail`** branches in insert/delete logic. In return, two sentinel nodes are needed and you must ensure **sentinels are never returned as data**.

### 8.1. Invariants of the Two-Sentinel Implementation

| Invariant | Meaning |
| --- | --- |
| HEAD.prev = null, TAIL.next = null | Outer boundaries do not connect to other data |
| HEAD.next.prev = HEAD | Backward link right after HEAD is valid |
| TAIL.prev.next = TAIL | Forward link right before TAIL is valid |
| For every data node x, x.prev.next = x and x.next.prev = x | Both directions match |
| size equals node count from HEAD.next up to before TAIL | Count reflects actual state |
| When size = 0, HEAD.next = TAIL and TAIL.prev = HEAD | No need to use null internally to represent an empty list |

Another variant is a **single circular sentinel**, where both sentinel.next and sentinel.prev point back to sentinel when empty. That also eliminates many boundary branches, though you must remember the stopping condition **returning to sentinel**, not reaching null. This lesson uses **two linear sentinels** so link steps stay easy to trace.

## 9. Python Implementation: Doubly Linked List with Two Sentinels

The following example implements **prepend, append, insert before/after node, remove node, pop front/back, move node to front**, plus bidirectional traversal. To prevent a node from joining multiple lists or being deleted twice, each node carries an **owner** attribute pointing to the current list while linked.

~~~python
class Node:
    __slots__ = ("value", "prev", "next", "owner")

    def __init__(self, value=None):
        self.value = value
        self.prev = None
        self.next = None
        self.owner = None


class DoublyLinkedList:
    def __init__(self):
        self._head = Node()          # Head sentinel
        self._tail = Node()          # Tail sentinel
        self._head.next = self._tail
        self._tail.prev = self._head
        self._head.owner = self
        self._tail.owner = self
        self._size = 0

    def __len__(self):
        return self._size

    def _require_data_node(self, node):
        if (not isinstance(node, Node)
                or node.owner is not self
                or node is self._head
                or node is self._tail):
            raise ValueError("node does not belong to this list")

    def _link_between(self, node, left, right):
        # New node must be in detached state.
        if node.owner is not None:
            raise ValueError("node already belongs to a list")
        assert left.next is right and right.prev is left

        node.prev = left
        node.next = right
        node.owner = self
        left.next = node
        right.prev = node
        self._size += 1

    def _unlink(self, node):
        self._require_data_node(node)
        left, right = node.prev, node.next
        left.next = right
        right.prev = left

        node.prev = None
        node.next = None
        node.owner = None
        self._size -= 1

    def prepend(self, value):
        node = Node(value)
        self._link_between(node, self._head, self._head.next)
        return node

    def append(self, value):
        node = Node(value)
        self._link_between(node, self._tail.prev, self._tail)
        return node

    def insert_before(self, ref, value):
        self._require_data_node(ref)
        node = Node(value)
        self._link_between(node, ref.prev, ref)
        return node

    def insert_after(self, ref, value):
        self._require_data_node(ref)
        node = Node(value)
        self._link_between(node, ref, ref.next)
        return node

    def remove(self, node):
        self._require_data_node(node)
        value = node.value
        self._unlink(node)
        return value

    def pop_front(self):
        if self._size == 0:
            raise IndexError("list is empty")
        return self.remove(self._head.next)

    def pop_back(self):
        if self._size == 0:
            raise IndexError("list is empty")
        return self.remove(self._tail.prev)

    def move_to_front(self, node):
        self._require_data_node(node)
        if node.prev is self._head:
            return
        # Unlink the existing node and relink that exact same node.
        self._unlink(node)
        self._link_between(node, self._head, self._head.next)

    def find_first(self, value):
        current = self._head.next
        while current is not self._tail:
            if current.value == value:
                return current
            current = current.next
        return None

    def __iter__(self):
        current = self._head.next
        while current is not self._tail:
            yield current.value
            current = current.next

    def __reversed__(self):
        current = self._tail.prev
        while current is not self._head:
            yield current.value
            current = current.prev
~~~

### 9.1. Why Do These Helpers Preserve Invariants?

- **_link_between** centralizes linking a new node between two adjacent nodes, avoiding repeating four assignments across multiple branches.
- **_unlink** centralizes detaching a node; once detached, owner and both links become None.
- **_require_data_node** checks the right list and excludes sentinels, blocking direct deletion or insertion based on another list's node.
- **prepend, append, insert_before, insert_after** all use the same core linking primitive.
- **move_to_front** moves the existing node object itself rather than creating a new node; callers holding references to that node keep node identity intact.

To keep code concise and readable, the example uses **assert** for internal assumptions and does not build a multi-threaded interface. In public library software, prefer explicit error checking, clear exception contracts, and preventing external code from directly modifying prev/next/owner attributes. Leading underscores in Python field names are only a privacy convention, **not an absolute protection mechanism**.

### 9.2. Testing Operations and Bidirectional Traversal

~~~python
items = DoublyLinkedList()
assert list(items) == []
assert len(items) == 0

a = items.append("A")          # [A]
b = items.append("B")          # [A, B]
c = items.prepend("C")         # [C, A, B]
x = items.insert_after(a, "X") # [C, A, X, B]
y = items.insert_before(b, "Y")# [C, A, X, Y, B]

assert list(items) == ["C", "A", "X", "Y", "B"]
assert list(reversed(items)) == ["B", "Y", "X", "A", "C"]
assert len(items) == 5

assert items.remove(x) == "X"  # [C, A, Y, B]
items.move_to_front(b)        # [B, C, A, Y]
assert list(items) == ["B", "C", "A", "Y"]
assert items.pop_back() == "Y"
assert items.pop_front() == "B"
assert list(items) == ["C", "A"]
assert list(reversed(items)) == ["A", "C"]
assert items.find_first("A") is a

# x was detached, so deleting it a second time must be rejected:
try:
    items.remove(x)
except ValueError:
    pass
else:
    raise AssertionError("must reject already-removed node")
~~~

**Key expectation:** Reference **a** still represents node A after operations that do not delete A. The result of reversed is always the reverse of list(items); size accurately reflects data node count, excluding sentinels.

### 9.3. Invariant Checker Method for Development

In exercises, you can add the following method to **DoublyLinkedList** to catch many link bugs and size mismatches:

~~~python
def validate(self):
    assert self._head.prev is None
    assert self._tail.next is None

    # Traverse forward and check backward links.
    current = self._head
    count_forward = 0
    while current is not self._tail:
        nxt = current.next
        assert nxt is not None
        assert nxt.prev is current
        current = nxt
        if current is not self._tail:
            assert current.owner is self
            count_forward += 1
            assert count_forward <= self._size

    # Traverse backward and check forward links.
    current = self._tail
    count_backward = 0
    while current is not self._head:
        previous = current.prev
        assert previous is not None
        assert previous.next is current
        current = previous
        if current is not self._head:
            assert current.owner is self
            count_backward += 1
            assert count_backward <= self._size

    assert count_forward == count_backward == self._size
~~~

This is **method code** to place inside the class definition, not a standalone function for arbitrary objects. It traverses the entire list and thus takes **O(n)** time, suitable for development-time checks or running tests—**do not call it after every operation on a performance-sensitive path**.

The checker relies on assumptions about head/tail nodes and link paths. For code exposed to unauthorized external edits or corrupted memory, stronger cycle/validity detection may be needed. Never treat assert as a substitute for API input validation.

## 10. Complexity Table: Including the Position-Finding Step

With n nodes and two sentinels, assuming creating/destroying a node and assigning references are O(1):

| Operation | Time | Condition |
| --- | --- | --- |
| Peek first/last element | O(1) | Have head/tail; list is non-empty |
| Insert at front or back | O(1) | Direct pointers to sentinels/front/back |
| Delete front or back | O(1) | List is non-empty |
| Insert before/after known node | O(1) | Valid reference to a node in the list |
| Delete known node | O(1) | Valid reference; not already deleted |
| Move known node to front/back | O(1) | Just unlink and relink |
| Step to next or previous node | O(1) | Already hold current node |
| Find node by value | O(n) worst case | No secondary index |
| Get `i`-th node | O(n) worst case | Walk from closer end via links |
| Insert/delete by index | O(n) worst case | Usually must locate position first |
| Traverse all nodes in one direction | O(n) | Each node visited once |
| Memory for n nodes | O(n) | Each node adds prev, next, and metadata |

These O(1) conclusions apply only to **linked-structure work once the position is held**. If deep-copying a large value, updating external indices, or comparing long keys is required, total real cost includes that work as well.

### 10.1. Why Doesn't Bidirectional Linking Make Search O(log n)?

In arrays, indexed access is O(1) because slot locations can be computed directly. In a doubly linked list, despite having prev and next, reaching an arbitrary node still requires **following links one by one**. There is no rule like a balanced search tree allowing half the candidate set to be discarded after each comparison. Thus, a doubly linked list **does not automatically support O(log n) binary search** the way an array or BST does.

### 10.2. Operation Auxiliary Memory vs. Structure Memory

Linking/unlinking a known node typically keeps only a few temporary references: **O(1) auxiliary memory**. Forward traversal with one current variable likewise uses O(1) auxiliary memory. Creating an output list of all values during traversal needs O(n) memory for the **output**. A structure storing n nodes uses O(n) memory with a higher **per-node reference cost** than a singly linked list.

## 11. Classic Application: LRU Cache

**LRU (Least Recently Used)** is a policy that evicts the **least recently used** item when a cache is full. We need these operations:

1. Quickly look up an item by key.
2. When reading/writing that item, move it to the front of a **most recently used** list.
3. When the cache exceeds capacity, delete the last node in the list, which is the **oldest** item.

Using only a doubly linked list, finding an item by key remains O(n). The solution usually combines:

- **Hash map:** maps keys to **node references** inside the list; expected O(1) lookup.
- **Doubly linked list:** deletes/moves a known node in O(1), prepends and pops back in O(1).

~~~mermaid
flowchart LR
    K["Key lookup"] --> H["Hash map: key → node"]
    H --> D["Node in doubly linked list"]
    D --> M["Move to front: most recently used"]
    E["Cache full"] --> T["Unlink last node: least recently used"]
    T --> R["Delete corresponding key from hash map"]
~~~

### 11.1. Illustrative LRU Code Using the Class from Section 9

~~~python
class LRUCache:
    def __init__(self, capacity):
        if not isinstance(capacity, int) or capacity < 0:
            raise ValueError("capacity must be non-negative")
        self.capacity = capacity
        self.order = DoublyLinkedList()  # Front: most recently used
        self.by_key = {}                 # key -> Node

    def get(self, key, default=None):
        node = self.by_key.get(key)
        if node is None:
            return default
        self.order.move_to_front(node)
        return node.value[1]            # (key, value)

    def put(self, key, value):
        if self.capacity == 0:
            return

        if key in self.by_key:
            node = self.by_key[key]
            node.value = (key, value)   # Update value, keep key
            self.order.move_to_front(node)
            return

        node = self.order.prepend((key, value))
        self.by_key[key] = node
        if len(self.order) > self.capacity:
            old_key, _ = self.order.pop_back()
            del self.by_key[old_key]


cache = LRUCache(2)
cache.put("A", 10)                # [A]
cache.put("B", 20)                # [B, A]
assert cache.get("A") == 10      # [A, B]
cache.put("C", 30)                # [C, A], evicts B
assert cache.get("B") is None
assert cache.get("C") == 30
~~~

Here the **front of the list** represents the most recently used entry; the **back of the list** is the entry evicted upon overflow. Assuming keys have proper hash/equality and hash map operations are expected O(1), **get/put achieve expected O(1)** in cache size because all link operations are O(1).

**LRU invariants:** Every key in by_key must have exactly one data node in order; node count equals entry count; order in the list reflects recency; capacity is respected after every put. Forgetting to update the hash map when evicting the last node leaves the map holding a **reference to a node no longer in the list**. That is a structural-integration bug, not merely a linked list bug.

### 11.2. Limitations of the Example

The example prioritizes illustrating the structure and does not address concurrency, TTL policies, persistence, or hashing/equality errors. By default **get** returns None for missing keys, so if None is also a valid value, callers need a clear convention to distinguish cache misses (e.g., a dedicated sentinel object).

## 12. Weighing Against Dynamic Arrays and Built-In Containers

| Workload | Dynamic array | Singly linked | Doubly linked |
| --- | --- | --- | --- |
| Heavy indexed element access | Usually best: O(1) | O(n) | O(n) |
| Sequential scan over large data | Memory locality is usually good | May jump across nodes | May jump across nodes |
| Frequent back append | Amortized O(1) | O(1) with tail | O(1) with tail |
| Delete middle node given node | Usually O(n) shifting elements | Needs predecessor | O(1) |
| Insert before known node | Usually requires shifting | Needs searching predecessor | O(1) |
| Bidirectional traversal | Possible via indices | Not direct with single next | Yes via prev/next |
| Memory per element | Usually less overhead | Adds next | Adds prev and next |

### 12.1. O(1) Does Not Always Mean Faster in Practice

Dynamic arrays typically place elements close together, favoring **CPU caches** and predictable sequential access. Doubly linked lists store scattered nodes, must read prev/next, and can incur per-node allocation costs. Consequently, **even though inserting/deleting a known node is O(1)**, a program using a doubly linked list may run slower than a vector on real data if most time is spent traversing or searching.

Conversely, when an application already holds **node references** and must continually pull interior nodes out and reinsert them, a doubly linked list avoids O(n) array shifts. Compare based on **operation frequencies** and measurements, not a single cell in a Big-O table.

### 12.2. Standard Libraries May Already Provide Suitable Solutions

- **C++ std::list:** doubly linked list container; provides bidirectional iterators, insert/erase at valid iterators, and **splice** to transfer nodes without copying elements in supported cases. Has **no** O(1) random access via index operator.
- **Java LinkedList:** implements List and Deque interfaces; supports front/back add/remove, yet fetching by index still walks links and is not O(1).
- **Python collections.deque:** very well suited for front/back add/remove; however do not equate deque's interface or internals with a doubly linked list capable of inserting/deleting **an arbitrary node via reference**.

Many queue/stack problems only need two-ended operations without managing prev/next nodes directly; in such cases, using a **deque** or standard container is simpler and easier to maintain than hand-rolling a linked list.

## 13. Node Ownership and Memory Safety

### 13.1. Deleted Nodes and Remaining References

In Python, removing a node from a list does not make variable **a** holding a reference to that node object vanish. The class in section 9 sets **owner = None** and clears prev/next to mark it detached. If callers try to remove it again, the API must reject it.

In C/C++, once **a node is freed**, any pointer or iterator pointing into that memory becomes **dangling**. Dereferencing them is dangerous. Pointer-based algorithms must clearly specify **who is responsible for freeing** and **when a reference expires**.

### 13.2. Ownership vs. Navigation Links

**prev/next** only describe paths through the list; they **are not necessarily memory-ownership relations**. In C++, you can use standard containers to avoid manual node management, or design ownership using RAII and appropriate owning/non-owning pointers. Carelessly making both prev and next strong owning references in reference-counted models risks **ownership cycles** preventing memory reclamation.

In systems needing address stability, also distinguish:

- Adding/removing **other nodes** generally does not relocate existing nodes in a node-allocated doubly linked list.
- Yet deleting **the node itself** invalidates logical references to that node, or makes them invalid after deallocation.
- Libraries may define specific iterator rules; follow the API rather than assuming every iterator lives forever.

### 13.3. Avoid Unsynchronized Concurrent Modifications

Linking/unlinking involves **multiple assignments**. They are not automatically an atomic transaction. If two threads edit prev/next concurrently without synchronization, one thread may see links **half-updated** or overwrite the other's updates.

In concurrent environments, proper locking or synchronization is required; this Python example makes no thread-safety claim. You should also avoid mutating the structure while iterating with a standard iterator unless the interface explicitly defines it; doing so can skip nodes, repeat elements, or use detached nodes.

## 14. Common Implementation Bugs and How to Spot Them

**Bug 1 — Updating next only, forgetting prev.** Forward traversal may work while backward traversal breaks. **Fix:** centralize linking in helpers and check both directions.

**Bug 2 — Forgetting to update head or tail.** Front/back deletion can leave pointers pointing to old nodes. **Fix:** write dedicated tests for empty, single-node, and boundary cases; consider sentinels.

**Bug 3 — Decrementing size twice or re-deleting an already-deleted node.** **Fix:** mark nodes detached and verify ownership before deleting.

**Bug 4 — Placing one node into two lists simultaneously.** Each node has only one prev/next pair, so re-inserting without detaching from the old list breaks the old structure. **Fix:** enforce ownership/handles and an explicit node-transfer procedure.

**Bug 5 — Confusing "delete known node O(1)" with "delete arbitrary value O(1)."** **Fix:** separate O(n) position search from O(1) link rewiring; if lookups are frequent, consider adding a hash map.

**Bug 6 — Traversing until null in a circular sentinel list.** Can loop infinitely. **Fix:** stick to one convention and the matching termination condition; with two sentinels as in the example, stop at **_tail** or **_head** respectively.

**Bug 7 — Not checking iterators/references after deletion.** **Fix:** specify clearly when a node leaves the list and forbid using stale handles to mutate the structure.

**Bug 8 — Misestimating memory.** Counting only value data while ignoring prev/next references, object metadata, and allocator overhead. **Fix:** analyze both stored memory and memory accesses during traversal.

## 15. Mini Project: Song History with a Currently Playing Node

**Context:** A music player keeps a playlist in playback order with a reference to the currently playing node. Users need to:

1. Skip to the next song or go back to the previous song.
2. Insert a song right after the currently playing song.
3. Remove a selected song when the UI holds a reference to its node.
4. Move a known song to the front of the list.
5. List songs in forward and reverse order.

### 15.1. Specification

- Each song has an ID and display data; one ID may appear multiple times in the playlist if allowed by business rules.
- One node stores **one occurrence** of a song in the list; two distinct nodes may share an ID if duplicates are allowed.
- Current is a reference to the currently playing data node, or None when the list is empty.
- When current is deleted, pick a clear policy: move to the next node, or if none exists to the previous node, or finally None.

### 15.2. Implementation Roadmap

**Step 1:** Use the DoublyLinkedList class from section 9. Add methods to inspect the **next node** and **previous node** given a valid reference, without ever exposing sentinels externally.

**Step 2:** Add inserting a song after current via **insert_after**. If the playlist is empty, insert with **append** and set current to the newly created node.

**Step 3:** Implement removing a selected song. Before calling **remove**, determine the new current position if the node being removed is current. Avoid reading prev/next from a node **after it has been detached**.

**Step 4:** Support **move_to_front** without changing the node object. Verify the no-op case when the node is already at the front.

**Step 5:** Verify element count, forward/reverse order, and invariants after mixed sequences of insertions, deletions, and moves.

**Analysis:** Moving to the next/previous song given current is O(1). Inserting after current and removing a selected node via reference are also O(1). If the user enters an **ID** to search for a song, lookup in the playlist is usually O(n), unless you maintain a secondary index and properly handle duplicate IDs.

## 16. Practice Exercises with Hints

### Exercise 1 — Completing the Links

Given A.next = B, B.prev = A, and wanting to place X between A and B. Write all assignments needed to make the bidirectional links valid. If you only set A.next = X and forget B.prev = X, what goes wrong in backward traversal?

*Hint:* X.prev = A; X.next = B; A.next = X; B.prev = X. Without the final assignment, B still points back to A and skips X.

### Exercise 2 — A List with Exactly One Node

A sentinel-free linear list contains only node K. State the values of head, tail, K.prev, K.next before deleting K, and head, tail, size afterward.

*Hint:* Initially head = tail = K; both prev and next of K are null. Afterward, head = tail = null and size = 0.

### Exercise 3 — Which Operations Are Truly O(1)?

For an n-node doubly linked list, compare the complexity of: deleting a node given a reference; deleting a node with value v given only v; finding the `i`-th node; inserting after tail; traversing backward over all nodes.

*Hint:* O(1), O(n), O(n), O(1), O(n) respectively when no secondary index exists.

### Exercise 4 — Fixing Bugs in Pseudocode

A student writes deletion of X as:

~~~text
X.prev.next = X.next
X.next = null
size = size - 1
~~~

Point out the potential bugs and fix them for middle X, tail X, and head X.

*Hint:* Missing update to the next node's prev link, missing boundary handling, and incomplete cleanup of detached node pointers. With two sentinels, a single unified unlink helper can be used.

### Exercise 5 — Invariant Testing

Add a validate method to the Python implementation. Create operation sequences: insert into empty; insert front/back; delete front/back; delete middle element; move known node; attempt to delete a node from another list. Verify element counts and reversed order.

*Hint:* Do not only check list(items); compare **list(reversed(items))** with the reversed result, and compare size against actual element count.

### Exercise 6 — LRU Design

A cache has capacity = 3. Execute in sequence: put(A), put(B), put(C), get(A), put(D). Record the key order from most recently used to least recently used after each step and identify the evicted key.

*Hint:* After three puts: [C, B, A]; get(A) yields [A, C, B]; put(D) yields [D, A, C] and evicts B.

### Exercise 7 — Comparing with Dynamic Arrays

One application stores 200,000 elements, constantly reads by index, and occasionally appends at the end. A second application holds node references that must continually move between front and back. Choose the primary structure for each application and explain in terms of complexity, memory, and cache locality.

*Hint:* Random-access workloads usually fit dynamic arrays; workloads moving known nodes usually fit doubly linked lists, possibly paired with a hash map for fast node lookup.

### Exercise 8 — Ownership and Iterators

Suppose a C++ program holds an iterator to node X in `std::list`. After erasing X, can it continue dereferencing that iterator? Why does an iterator to an un-erased node Y typically remain valid when only other nodes are inserted?

*Hint:* The iterator to the erased element is invalidated; node-based storage avoids relocating other nodes. Always verify the container's exact iterator contract.

## 17. Checklist and Summary

Before using or implementing a doubly linked list, check:

1. **Representation convention:** head/tail with null, or sentinels? Circular or linear?
2. **Invariants:** are prev/next links symmetric; head/tail accurate; size reflects node count?
3. **Edge cases:** handled empty, single-node, front, back, and middle insert/delete?
4. **Operation spec:** is the target node already provided, or only a value/index to search?
5. **Cost:** added O(n) search time when required, instead of looking only at O(1) linking?
6. **Node lifetime:** can double deletion, cross-list node misuse, or dereferencing freed nodes happen?
7. **Use case:** do you need random access, chronological order, or frequent node movement?
8. **Memory:** do two-reference overhead and per-node allocation fit system limits?
9. **Testing:** tested both forward/backward traversal and checked invariants after sequences of operations?
10. **Alternatives:** could vector, deque, or standard library containers replace manual pointer management?

**Conclusion:** Doubly linked lists use **prev and next** to traverse bidirectionally and support **O(1) insertion, deletion, and movement of known nodes**. In exchange, the structure consumes more memory per node, has more link invariants to maintain, and **lacks O(1) indexed access**. Designing with **sentinels**, link/unlink helpers, and bidirectional validation reduces bugs; paired with a hash map, it forms an efficient foundation for structures like **LRU caches**. Choose to use it based on real operations, position-finding costs, and application memory characteristics.
