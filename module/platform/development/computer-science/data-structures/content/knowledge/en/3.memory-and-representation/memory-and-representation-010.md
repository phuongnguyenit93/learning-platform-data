# Null Values, Sentinel Nodes, and Empty-State Conventions

A data structure must represent not only its **present elements**, but also accurately represent the situation where **no elements exist yet**. An empty array can have length 0, an empty linked list can use **head = null**, a queue may hold a **sentinel/dummy node**, and a hash table may distinguish **never-used** slots from **deleted** slots. Confusing these states can cause a program to access invalid memory, drop nodes, terminate searches prematurely, or report “not found” even when data is present.

This lesson belongs to the **Memory and Representation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The goal is understanding how to choose **empty-state conventions**, uphold **invariants**, and evaluate **time and space costs** when implementing arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Examples use Python to illustrate ideas; specific field names and data types may differ in C/C++, Java, or other languages.

## 1. “Empty” Has Multiple Meanings—Specify the Level

| Concept | Meaning | Example | Equivalent to the Other Concepts? |
| --- | --- | --- | --- |
| **Empty structure** | Logical element count equals 0 | Array **[]**, stack with **size = 0** | No. Storage may still remain allocated. |
| **Null reference** | Points to no object/node | **head = None** in a singly linked list | No. A container object can exist even when `head` is null. |
| **Null data value** | Valid data itself holds a null value, if API permits | Map storing key “K1” with value **None** | No. Having an entry with a null value differs from having no entry. |
| **Missing entry/key** | Lookup fails to find an entry | Key “K2” absent from map | No. Absent results must be encoded unambiguously against valid data. |
| **Sentinel node/value** (*sentinel*) | Special object or marker representing a boundary, not a data element | **Dummy head** node of a linked list | No. A sentinel typically **exists even when the structure is non-empty**. |
| **Deleted slot** (*tombstone*) | Position that once held an entry but was deleted; must retain info for search | **DELETED** slot in an open-addressing hash table | Differs from a never-used slot (**EMPTY**). |

For instance, an **empty dynamic array** can still retain memory for 8 elements to serve future appends: **size = 0, capacity = 8**. Saying “an empty array allocates no memory” is therefore not always true.

Similarly, a **sentinel node** can still exist when the logical list has zero elements. **Empty of data** does not necessarily mean **zero physical nodes exist**.

## 2. The Empty-State Contract

Before choosing a concrete representation, define how the API handles boundary cases:

1. **Emptiness check:** what condition equates to “no elements”? E.g., **size == 0**, **head is None**, or **sentinel.next is sentinel**.
2. **Invalid operations on an empty structure:** do **pop**, **dequeue**, **peek**, and **min** throw an error, return an optional result (*optional/result*), or use another mechanism?
3. **Valid values:** does the structure permit storing **null/None**, 0, empty strings, or values resembling an “empty marker”?
4. **State transitions:** after inserting the first element and deleting the last element, what invariants must **head**, **tail**, **size**, or sentinel links return to?
5. **Memory lifecycle:** does deleting an element release references for the garbage collector, or require manual freeing? Is buffer memory retained?

**Design rule:** an empty representation should have a **unique, testable meaning** and **never conflict with valid data**. For example, using **0** to signal “no product” breaks if 0 is a valid ID; using **None** to signal “not found” becomes ambiguous if the dictionary allows storing `None` values.

## 3. Three Common Ways to Represent Boundaries

### 3.1. Null References

A singly linked list can use:

~~~text
Empty list:                    head ──► null

List with three elements:      head ──► [A|next] ──► [B|next] ──► [C|null]
~~~

Advantage: compact representation, **no extra sentinel node needed**. Disadvantage: many operations need special branches for **head == null** or deleting the head/tail node.

A linked list may also keep **tail**. When empty, the common convention is **head = tail = null**; after deleting the last element, **tail** must never be left pointing to the detached node.

### 3.2. Size and Valid Range (`size`/`length`)

For arrays or buffers, **size** is typically the number of active logical items, while **capacity** is the number of slots usable without reallocation.

~~~text
capacity = 5, size = 3
┌────┬────┬────┬──────────┬──────────┐
│ A  │ B  │ C  │ unused   │ unused   │
└────┴────┴────┴──────────┴──────────┘
  0    1    2       3          4

Only positions [0, size) are logical elements.
~~~

If an array permits storing **None** as a valid element, then **buffer[0] is None** is insufficient to conclude the array is empty: one must check **size**. For variable-length data, the **size** field separates “valid elements” from “reserve capacity.”

### 3.3. Sentinel / Dummy Nodes

We allocate **a special node not counted as a data element**, serving as a head/tail anchor or loop boundary. For example:

~~~text
Singly linked list with dummy head:

head/dummy ──► [S|next] ──► [A|next] ──► [B|null]
                  │
                  └── S is not an element; size = 2.

Empty list:
head/dummy ──► [S|null]             size = 0.
~~~

Node **S** always exists, giving front insertions/deletions a **preceding node** whose link can be updated. The trade-off is one extra node of memory and ensuring the sentinel is never included in traversal outputs.

In literature, **sentinel** and **dummy node** are sometimes used interchangeably; however, specific implementations may distinguish a *dummy head* (placeholder at the front) from a *circular sentinel* (a node linking to itself when empty). Always inspect the **actual invariants**, not just the name.

## 4. Why Do Sentinel Nodes Reduce Special-Case Branches?

Consider **deleting an element with key `k`** in a singly linked list. Without a dummy node, if the target sits at the front, the program must update **head**; if in the middle, it updates **previous.next**.

~~~text
Without dummy:
    delete A:  head = head.next             (front case)
    delete B:  A.next = B.next              (middle case)

With dummy:
    S ──► A ──► B ──► C
    delete A:  S.next = A.next
    delete B:  A.next = B.next
~~~

With a dummy head, deleting the first data element uses the **exact same link update** as deleting the element after any node. This usually simplifies loops and lowers the chance of forgetting the empty-list case.

A Python snippet demonstrating this:

~~~python
class Node:
    def __init__(self, value=None, next_node=None):
        self.value = value
        self.next = next_node


class SinglyLinkedList:
    def __init__(self):
        self._sentinel = Node()  # Dummy node, excluded from data.
        self._size = 0

    def prepend(self, value):
        self._sentinel.next = Node(value, self._sentinel.next)
        self._size += 1

    def remove_first(self, value):
        previous = self._sentinel
        while previous.next is not None:
            if previous.next.value == value:
                previous.next = previous.next.next
                self._size -= 1
                return True
            previous = previous.next
        return False

    def to_list(self):
        result = []
        current = self._sentinel.next
        while current is not None:
            result.append(current.value)
            current = current.next
        return result


items = SinglyLinkedList()
items.prepend(None)  # None is valid data here.
items.prepend("A")
assert items.to_list() == ["A", None]
assert items.remove_first("A")
assert items.to_list() == [None]
assert items.remove_first(None)
assert items.to_list() == []
~~~

In the example above, **None** can be a data value. The algorithm terminates based on **`next` reference == None**, while the dummy node is distinguished by **position/role**, preventing confusion between the dummy node and an element holding `None`.

**Complexity:** prepending is O(1); searching and removing by value is O(n) worst case due to traversal; relinking after locating the predecessor is O(1). A sentinel simplifies edge cases; **it does not turn search into O(1)**.

## 5. Queues with Dummy Nodes: Handling First and Last Elements Properly

A **FIFO queue** can use a singly linked list with a fixed dummy node at the front, plus a **tail** pointer referencing the last node if present. When empty, **dummy.next is None**, **tail is dummy**, and **size = 0**.

~~~text
Empty:     dummy ──next──► null
             ▲
             └── tail

With A, B: dummy ─► [A] ─► [B] ─► null
                             ▲
                             tail
~~~

Complete implementation example:

~~~python
class Node:
    def __init__(self, value=None):
        self.value = value
        self.next = None


class LinkedQueue:
    def __init__(self):
        self._dummy = Node()
        self._tail = self._dummy
        self._size = 0

    def enqueue(self, value):
        new_node = Node(value)
        self._tail.next = new_node
        self._tail = new_node
        self._size += 1

    def dequeue(self):
        first = self._dummy.next
        if first is None:
            raise IndexError("dequeue on empty queue")

        self._dummy.next = first.next
        if self._tail is first:
            # Just removed the last element: tail returns to dummy node.
            self._tail = self._dummy
        self._size -= 1
        return first.value

    def __len__(self):
        return self._size


queue = LinkedQueue()
queue.enqueue(None)  # Valid: None is payload.
queue.enqueue("B")
assert queue.dequeue() is None
assert queue.dequeue() == "B"
assert len(queue) == 0
queue.enqueue("C")   # Still works after the queue returns to empty.
assert queue.dequeue() == "C"
~~~

**Invariants that must hold after every operation:**

- **size = 0** if and only if **dummy.next is None**; in that case **tail is dummy**.
- If **size > 0**, **dummy.next** points to the first element, **tail** points to the last data element, and **tail.next is None**.
- **size** counts data nodes, excluding the dummy; data nodes form a finite chain ending at null.

If one forgets to set **tail = dummy** after deleting the last element, the next enqueue can attach the new element to **a node no longer in the queue**, rendering the element unreachable from **dummy.next**. This is a link-invariant bug, not a data-value bug.

With `tail` properly maintained, **enqueue and dequeue are both O(1)**; space is O(n) for `n` elements plus **one O(1) dummy node**. Implementations using a deque or circular array can also achieve O(1) or amortized O(1) with different memory characteristics.

## 6. Circular Sentinels in Doubly Linked Lists

For a doubly linked list, we can use a **single sentinel** whose **next and prev** references form a cycle. When empty, the sentinel points to itself:

~~~text
Empty doubly linked list:

           ┌───────────────┐
           │               │
           ▼               │
        [ SENTINEL ] ──────┘
        next = self
        prev = self

List with A, B:

        ┌───────────────────────────┐
        ▼                           │
    [ SENTINEL ] ⇄ [ A ] ⇄ [ B ] ───┘
~~~

With this representation:

- **Empty:** **sentinel.next is sentinel** and **sentinel.prev is sentinel**.
- **First element:** **sentinel.next**.
- **Last element:** **sentinel.prev**.
- **Traversal:** start at **sentinel.next**, stop when the current node **is sentinel**.
- **Insert/delete known node:** update links on both sides; works identically when inserting the first item or deleting the last item.

Pseudocode for inserting node **X** right before node **position**, where **position** may be the sentinel:

~~~text
before = position.prev
X.prev = before
X.next = position
before.next = X
position.prev = X
~~~

When the list is empty, **before = position = sentinel**, yet these four steps still form a valid one-element cycle. The fundamental invariant to preserve is:

\[
\forall x\ \text{in the cycle},\quad x.next.prev=x,\qquad x.prev.next=x.
\]

Relinking at a known position is O(1). In return, each data node keeps an extra **prev** reference, the sentinel occupies one node, and loops must check **termination by sentinel identity**. Wrong termination conditions can cause infinite loops.

Do not write **node.value == SENTINEL_VALUE** to check the stopping point if users can store that same value. With a sentinel node, check **object/reference identity**, such as **node is sentinel** in Python.

## 7. Null, Sentinels, and Trees

In standard binary trees, each node can store **left** and **right**; absent children are represented by **None**:

~~~text
       8
      / \
     3   12
    / \  / \
 null 5 null null
~~~

An **empty tree** can be represented by **root = None**. However, “a node whose key equals None” and “a branch with no node” are different cases if the API accepts `None` as a key: the absence of a child is determined by the **child reference**, not by an existing node's **key** field.

In some **red-black trees**, branches without data nodes use a **NIL sentinel**. NIL is a technical node typically colored **black** when checking color invariants; it carries no valid data key and is not counted as a real data vertex.

~~~text
           [8: BLACK]
           /        \
      [3: RED]      [12: RED]
       /    \         /    \
      NIL  NIL       NIL   NIL

NIL: sentinel node for empty leaf branches.
~~~

An implementation may share **a single NIL object** across many empty leaves, though details of NIL's **parent** pointer and deletion logic depend on algorithm design. Never assume all red-black trees share identical NIL pointer structures.

**Benefit:** traversal or balancing steps can check NIL's color under a unified convention. **Trade-off:** one must enforce that NIL is not a data node and never dereference its key field as if it were an ordinary node.

In a **binary search tree (BST)**, empty or missing-branch cases must be checked during search/insert/delete. In balanced trees, choosing **None** vs. **NIL** is an implementation design detail; O(log n) search/insert/delete (when balanced) stems from **height invariants**, not merely from using a sentinel.

## 8. Arrays, Stacks, Circular Queues, and Heaps: Emptiness via Size

Array-backed structures most reliably detect emptiness using the **logical element count**.

| Structure | Common Empty Convention | Precondition Before Reading/Popping |
| --- | --- | --- |
| Dynamic array | **size = 0**, possibly **capacity > 0** | **0 ≤ index < size**. |
| Array-based stack | **size = 0**; top position if any is **size - 1** | **size > 0** before **peek/pop**. |
| Circular array queue | **size = 0**, plus **head** and **tail** update rule | **size > 0** before **dequeue/peek**; full when **size = capacity** under this convention. |
| Binary heap | **size = 0**, no data root node | **size > 0** before peeking/extracting extreme. |

Example of an array-backed stack with **capacity = 4**:

~~~text
Initially:       size=0     [ ? | ? | ? | ? ]
After push(None):size=1     [None| ? | ? | ? ]
After push("A"): size=2     [None| A | ? | ? ]
Top is now at position size - 1 = 1.
~~~

The **?** denotes unused slots or don't-care contents. In languages that permit it, both **None** and 0 can be valid elements; one cannot use **buffer[top] is None** to detect an empty stack.

### Circular Queues and Ambiguity Between Empty and Full

If storing only two indices **head** (pop position) and **tail** (next push position), in a circular array implementation **head == tail** can occur both when **empty** and when **full**. There are three common conventions:

1. **Track `size`:** empty when **size == 0**, full when **size == capacity**.
2. **Leave one slot empty:** empty when **head == tail**; full when **(tail + 1) % capacity == head**. With array **capacity = C**, at most **C - 1** elements fit.
3. **Use an extra status flag:** distinguish full/empty when both indices are equal.

Never mix these conventions within one implementation. For example, leaving one slot empty while advertising capacity as **C** elements makes the API inconsistent with actual storage.

### Heaps and the “Empty Root Node”

Binary heaps typically store elements in an array. When the heap is empty, **size = 0**; “root” does not point to any data element. Index 0 is the root **only when size > 0**. Pre-allocating an array of capacity 100 does not mean the heap contains 100 nodes.

Heaps can store equal values; priority values like “infinity” or “negative infinity” are sometimes used in **algorithm proofs or specialized implementations**, yet should not serve as empty markers if the data domain could contain those values.

## 9. Hash Tables: Empty Slots and Deleted Slots Are Not Identical

In **separate chaining** hash tables, each bucket can be an empty list. An **empty** bucket means it currently holds no entries; it can still be represented by null, an empty list, or a dummy-headed list.

In **open addressing** hash tables, especially with linear probing, each slot typically needs **at least three states**:

| State | Meaning | Can It Immediately Terminate a Failed Search? |
| --- | --- | --- |
| **EMPTY** | Slot has never been filled in the current probe chain, per algorithm rules | **Yes**, when encountering EMPTY during probing under proper invariants. |
| **OCCUPIED** | Slot contains a currently valid entry | Only succeeds if the key matches. |
| **DELETED** (*tombstone*) | Slot was deleted; may have lain along the probe path to another entry | **No**; probing must continue. |

Suppose keys **A**, **B**, and **C** all hash initially to slot 2 under linear probing:

~~~text
Index:           0       1       2       3       4       5
Before delete: EMPTY   EMPTY   [A]     [B]     [C]     EMPTY
After delete B:EMPTY   EMPTY   [A]   DELETED   [C]     EMPTY

Search C: check 2 (A), 3 (DELETED), 4 (C) -> found.
~~~

If slot 3 were marked **EMPTY** immediately upon deleting B without restoring probe chain validity, the algorithm could stop at slot 3 and report **C absent** even though C sits at slot 4. Tombstones protect the **probe-path invariant**.

**New insertions** may reuse a DELETED slot, but must continue checking per the probing strategy to prevent **duplicate keys** if the key already exists further down. When many tombstones accumulate, probing slows down; **rehashing** or another cleanup mechanism may be needed.

Some variants handle deletion via **cluster shifting** instead of tombstones; either choice must ensure probe chains stay valid. This detail is an **internal representation**, not a data value that a map API should expose.

### “No Key” Differs from “Key with Value None”

~~~python
inventory = {"SP-01": None}

assert "SP-01" in inventory       # Key exists.
assert "SP-02" not in inventory   # Key does not exist.

assert inventory.get("SP-01") is None
assert inventory.get("SP-02") is None
# Both get results look identical, yet key existence differs.

# When needing to distinguish both states in a single lookup:
MISSING = object()
result = inventory.get("SP-02", MISSING)
assert result is MISSING
~~~

**MISSING = object()** is a distinct *sentinel value*, compared using **is** (object identity). Using **None** as the default “not found” marker here would conflate the two states. In other APIs, **Option/Maybe/Result** types, a **found** flag paired with a value, or distinct errors solve the same ambiguity semantically.

## 10. Graphs: No Vertices, No Edges, and No Neighbors

In graphs, distinguish three levels of emptiness:

1. **Empty graph:** vertex set **V = ∅**, hence edge set **E = ∅**.
2. **Graph with vertices but no edges:** **V ≠ ∅, E = ∅**; every vertex is isolated.
3. **A vertex with no neighbors:** that vertex's adjacency set is empty, while other vertices may still have edges.

~~~text
Graph G1: V = {},        E = {}           (no vertices)
Graph G2: V = {A, B},    E = {}           (two isolated vertices)
Graph G3: V = {A, B, C}, E = {(A, B)}     (C has no neighbors)
~~~

In an **adjacency list**, recording **C: []** means “C is a known vertex with zero neighbors.” **Absence of key C** in the adjacency dictionary can mean “C is not a vertex of the graph,” if that convention is chosen. Do not blindly write **get(C, [])** and treat both situations identically if the algorithm must distinguish nonexistent vertices from isolated vertices.

~~~python
adjacency = {"A": ["B"], "B": [], "C": []}

assert "C" in adjacency and adjacency["C"] == []
assert "D" not in adjacency

def neighbors(vertex):
    if vertex not in adjacency:
        raise KeyError(f"Vertex {vertex} does not exist")
    return adjacency[vertex]
~~~

In an **adjacency matrix**, 0 or `False` commonly denotes **no edge** in unweighted graphs, whereas in **weighted graphs**, a weight of **0 can be a valid edge**. One must then use a presence bit/flag, a special value **outside the valid weight domain**, or an **Optional** type to separate “no edge” from “zero-weight edge.”

In BFS/DFS, an **empty queue/stack** signals the algorithm finished processing pending vertices. That **does not mean the graph is empty**; the algorithm may simply have finished traversing one connected component of a graph with unvisited vertices remaining.

## 11. Choosing an Empty-State Convention: Practical Criteria

| Criterion | Null Reference | Size / Flag Based | Sentinel Node |
| --- | --- | --- | --- |
| **Fixed memory** | Needs no dummy node | May need counters/flags | Usually adds one node or special object |
| **Simplifying edge operations** | Usually needs branches when front/back is empty | Good for arrays, buffers, heaps | Good for link updates at front/back |
| **Supporting valid null data** | Possible if checking **node reference** rather than value | Yes, using range **[0, size)** | Yes, if sentinel is distinguished by **identity/position** |
| **Common risks** | Null dereference, forgetting `head`/`tail` updates | `size` mismatch, confusing full/empty, accessing invalid slots | Counting sentinel, infinite loops, breaking circular links |
| **Impact on Big-O** | Depends on operation and structure | Depends on operation and structure | Usually reduces conditional branches, leaves growth order unchanged |

Memory evaluation should include **metadata**: **head/tail** pointers, **size**, **capacity**, sentinel nodes, bucket state flags, and child references. For example, in a tiny linked list with one element, adding a sentinel creates noticeable relative overhead; with millions of elements, **one** sentinel's overhead is negligible compared to per-node references.

Also understand **object lifetimes**. After deleting a node, if references remain from `tail`, temporary variables, secondary indices, or callbacks, the node may not be freed by the garbage collector. In manually managed languages, accessing a freed node's reference can cause severe bugs. Updating **link invariants** must therefore pair with proper memory management.

## 12. Common Bugs and Prevention

| Bug | Cause | Remedy |
| --- | --- | --- |
| **pop** on empty stack still reads **buffer[-1]** | Using negative or stale index without checking `size` | Check **size > 0**; define empty behavior explicitly. |
| Removing last queue element yet **tail** keeps old node | Forgetting transition back to empty state | Enforce **size = 0 ⇒ tail = appropriate dummy/head**. |
| Traversing circular sentinel list never terminates | Checking null instead of checking return to sentinel | Stop via **current is sentinel**. |
| Counting dummy node as data | Starting traversal at sentinel and including dummy value | Start at **sentinel.next**, end at sentinel/null per list type. |
| Lookup returning `None` misread as “key absent” | Value domain allows `None` | Use **containsKey**, found flag, two-level Optional, or dedicated sentinel. |
| Marking deleted open-addressing slot as EMPTY | Breaks probe chain for subsequent keys | Use **DELETED** or deletion algorithms restoring probe invariants. |
| Weight-0 edge treated as no edge | Using 0 as empty marker in weighted matrix | Separate **has_edge** from weight or use Optional. |
| Circular queue reports empty when full | Using **head == tail** without extra size/flag | Consistently pick one full/empty convention. |
| Reading NIL node as a key-bearing node | Confusing technical sentinel with data node | Never treat NIL as an element; check reference/identity. |

## 13. Verifying Invariants with Short Operation Sequences

You do not need millions of items to uncover empty-representation bugs. **Very short operation sequences** often expose them faster:

~~~text
Case A (linked list/queue):
  init empty -> add A -> remove A -> add B -> get B
  Check: head/tail/sentinel/size must stay consistent at every step.

Case B (stack/array):
  init empty -> push None -> pop None -> pop again
  Check: None is valid data, final pop handles underflow properly.

Case C (open-addressing hash table):
  insert colliding keys -> delete key mid-probe-chain
  -> lookup key at end of chain -> insert new key
  Check: lookup does not stop early at tombstone, no duplicate keys created.

Case D (doubly linked list with circular sentinel):
  empty -> insert one node -> delete that node -> traverse
  Check: sentinel.next and sentinel.prev both return to sentinel.

Case E (graph):
  no vertices -> add isolated vertex A -> add edge A-B
  -> remove edge -> remove vertex
  Check: distinguish nonexistent vertex, isolated vertex, and absent edge.
~~~

When writing tests, verify both **observable outputs** (element order, return values, empty errors) and **internal invariants** (`size`, `head`/`tail`, bidirectional links, slot states). A “passing” result on the current step is insufficient if the structure was left corrupted and only fails on the subsequent operation.

### Self-Check Questions

1. Is an array with **size = 0, capacity = 16** empty? Does it necessarily use zero memory?
2. Why does storing **None** as valid data break a check like “a node with value None means empty”?
3. In a queue with a dummy head, what must happen to **tail** after deleting the last data element?
4. Can a doubly linked list with a circular sentinel use **next = null** as its traversal stopping condition?
5. Why must an open-addressing hash table distinguish **DELETED** from **EMPTY**?
6. Is a graph with three vertices and zero edges the same as a graph with no vertices?
7. If an edge has weight 0, what bug occurs in a matrix using 0 to denote “no edge”?
8. Does a sentinel node reduce search-by-value complexity from O(n) to O(1)?

**Takeaway:** “Empty” is **a logical state**, whereas null, `size = 0`, sentinels, and tombstones are **concrete representation conventions** serving different purposes. Good design explicitly defines the **valid value domain**, **invariants transitioning between empty and non-empty states**, and **time and space costs**. A consistent convention keeps the structure correct at boundary cases and easy to analyze, test, and extend.
