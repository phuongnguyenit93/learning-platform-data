# Costs of Access, Search, Insertion, Deletion, and Traversal

## 1. Goal: measure the right operation before choosing a structure

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build a foundation in **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**. The goal goes beyond storing data: you must understand **invariants**, **operations**, and **time and memory complexity** to choose the right structure for each problem.

In the **Specifications and Costs** chapter, the five most common operations are:

1. **Access:** retrieving an element at a known position or by a known key.
2. **Search:** locating an element matching a condition when its position is unknown.
3. **Insertion:** placing a new element or key–value pair into the structure.
4. **Deletion:** removing an element while keeping the remaining structure valid.
5. **Traversal:** visiting elements sequentially to read or process data.

Suppose a system manages one million products. If it needs the **i-th element**, an array accesses it directly; a linked list must walk through nodes. If it searches by **product_id**, a hash table is usually appropriate. If it lists **product IDs in ascending order**, a balanced search tree is advantageous. If it repeatedly extracts the **highest-priority task**, consider a heap. No single structure is best for every operation.

After this lesson, you will be able to:

- State preconditions, postconditions, and invariants for each operation.
- Distinguish **worst-case**, **expected/average**, **amortized** costs, and **auxiliary space**.
- Explain why access, search, insertion, deletion, and traversal differ on the same structure.
- Compare foundational structures based on query workload, data scale, ordering needs, and maintenance costs.

## 2. Conditions for a meaningful Big-O statement

### 2.1. Notation and cost model

| Symbol | Meaning |
| --- | --- |
| \(n\) | Current number of elements in an array, list, hash table, tree, or heap |
| \(i\) | Sequence index, 0-based |
| \(h\) | Tree height or path length from root to the target node |
| \(V, E\) | Number of vertices and edges in a graph |
| \(\deg(u)\) | Number of vertices/edges adjacent to vertex u in the chosen representation |
| \(m\) | Hash table capacity (number of slots), which may exceed n |
| \(L\) | Key length, e.g., number of characters to hash or compare |

**Time** measures how step count grows with data size; **storage memory** measures space holding the structure itself; **auxiliary space** measures temporary regions needed by an operation. For instance, scanning an array with a loop needs only O(1) auxiliary variables, whereas copying n elements needs O(n) output memory. With long string keys of length L, computing hashes or comparing keys can also depend on L; claiming O(1) lookup usually assumes constant-cost key operations.

### 2.2. Three kinds of cost to distinguish

| Kind | Definition | Example |
| --- | --- | --- |
| **Worst case** | Maximum steps for any input of size n | Value not found in an unsorted array: O(n) |
| **Average/expected** | Cost under a data distribution or assumed randomization | Hash map with a sound hash function: O(1) expected by key |
| **Amortized** | Average cost across an operation sequence even if occasional calls are expensive | Dynamic array append at end: O(1) amortized despite O(n) resizes |

**Amortized** differs from **expected**: amortized analysis spreads costs across a sequence of operations, whereas expected cost requires a probabilistic model. Thus, avoid saying "every append to a dynamic array is O(1)" or "hash table lookup is always O(1)."

### 2.3. Operation specification: preconditions, postconditions, invariants

Before analyzing, answer three questions:

1. **Preconditions:** is the structure non-empty, is the index valid, does the key exist, do we already hold a reference to the target location?
2. **Postconditions:** what value is returned, how does size change, is element order preserved?
3. **Invariants:** do link relationships, key ordering, heap property, FIFO/LIFO order, and element count remain valid?

For example, the specification for deleting at array index i is: given \(0 \le i < n\), remove the old value at i, decrement size by one, and preserve the relative order of remaining elements. This postcondition typically requires shifting elements after i; if reordering is permitted, a faster deletion technique applies.

## 3. Operation definitions must be exact

| Operation | Needs clarification | Two cases with different costs |
| --- | --- | --- |
| **Access** | By index, by key, or only peeking front/back? | Array access at index i vs. linked list access at index i |
| **Search** | By arbitrary value, unique key, or ordered condition? | Search by key in hash map vs. search by value in hash map |
| **Insert** | At front/back, index i, after a known node, or preserving order? | Dynamic array append at end vs. insert at front |
| **Delete** | Delete front/back, by index, key, or value? | Linked list delete given node pointer vs. search then delete |
| **Traverse** | Full or partial, in what order, creating a copy or not? | Inorder BST traversal by ascending key vs. hash table traversal |

**Note:** Stacks and queues may be implemented with arrays, yet their abstract interfaces do not commit to accessing the i-th element. When analyzing data structures, do not conflate capabilities of the **underlying storage** with operations exposed by the **ADT**.

## 4. Dynamic array: O(1) access, typically O(n) middle insert/delete

In an array, an element's address is computed from its index, so reading the i-th element is O(1) when i is valid. When data is unsorted, finding an arbitrary value x may scan all n elements: O(n) worst case.

### 4.1. Counting elements shifted

When inserting at index i while **preserving order**, \(n-i\) elements must shift right. When deleting at i, \(n-i-1\) elements must shift left. If i is near the front, the number of shifted elements is proportional to n.

~~~text
Insert X at i = 2:
Before: [A, B, C, D, E]
               C  D  E   <- elements shifted right
After:  [A, B, X, C, D, E]

Delete at i = 1:
Before: [A, B, C, D, E]
            C  D  E      <- elements shifted left
After:  [A, C, D, E]
~~~

| Operation on dynamic array | Time cost | Condition |
| --- | --- | --- |
| Read element at index i | O(1) | Valid index |
| Search by value, unsorted sequence | O(n) worst case | May check every element |
| Append at end | O(1) amortized | Occasional O(n) expansion and copy |
| Insert at front/middle | O(n) worst case | Must shift elements to preserve order |
| Delete at end | O(1) typically | Excluding special reclamation work |
| Delete at front/middle | O(n) worst case | Must shift elements to preserve order |
| Full traversal | O(n) | Reads n elements |
| Storage memory | O(n) | May reserve spare capacity |

If the array is **sorted**, binary search can run in O(log n), yet order-preserving insert/delete still usually takes O(n) due to shifting. If **order does not need to be preserved**, deleting at a known index i can overwrite slot i with the last element and decrement size in O(1). That is a **different specification** because order changes.

~~~python
values = ["A", "B", "C", "D", "E"]
values.insert(2, "X")  # O(n): shifts C, D, E
print(values)          # ['A', 'B', 'X', 'C', 'D', 'E']

values.pop(1)          # O(n): shifts elements after index 1
print(values)          # ['A', 'X', 'C', 'D', 'E']

values.append("F")     # O(1) amortized
last = values.pop()    # Typically O(1)
~~~

In CPython, **list** is a dynamic array of object references. In-place insert/delete can use O(1) auxiliary space if capacity suffices, whereas copying the array takes O(n) auxiliary space. Arrays generally enjoy strong **memory locality** during sequential scans; practical constant factors can beat linked lists even though both traverse in O(n).

## 5. Linked list: fast when the target node is already known

A **singly linked list** stores each node with a value and a reference to the next node; a **doubly linked list** adds a reference to the previous node. Given only **head**, you cannot jump straight to the i-th node: you must follow links, so indexed access or value search is O(n) worst case.

~~~text
head
 |
 v
[A | next] ---> [B | next] ---> [C | null]
~~~

If **you already hold a pointer to B**, inserting X after B only updates a few links: set X.next to the node after B, then set B.next to X. That is O(1). Yet if the task is "find the node with value B and insert," the search step alone can take O(n). When **deleting node B in a singly linked list**, you need the node preceding B; holding only a reference to B does not let you delete B in O(1) in general. With a doubly linked list, you can link predecessor and successor in O(1) once the target node is known.

| Operation on linked list | Cost | Assumption |
| --- | --- | --- |
| Access i-th element | O(n) worst case | No secondary index |
| Search by value | O(n) worst case | Traverse from head |
| Insert at head | O(1) | Have head |
| Insert after known node | O(1) | Already hold direct node reference |
| Append at tail | O(1) with tail; O(n) if tail must be found | Maintain tail accurately |
| Delete at head | O(1) | Update head and tail when list becomes empty |
| Delete node in doubly linked list | O(1) | Node known; update prev/next, head/tail properly |
| Delete by value/index | O(n) worst case | Must locate position |
| Full traversal | O(n) | Walk node chain |
| Storage memory | O(n) | Each node carries extra references |

**Invariants:** head is the first node or null; tail is the last node if tracked; tail.next is null; if doubly linked, prev/next pointers are consistent; size matches actual node count.

**Example:** An LRU cache typically pairs a hash map with a doubly linked list. The hash map finds a node by key in **O(1) expected**, and the doubly linked list moves that known node to the front in **O(1)**. With a linked list alone, looking up a node by key would still be O(n). You must count **the entire operation path**, not just the pointer update.

## 6. Stack and queue: LIFO/FIFO ordering constraints

A **Stack** enforces **LIFO**: last in, first out, via push, pop, peek. A **Queue** enforces **FIFO**: first in, first out, via enqueue, dequeue, front.

| Structure | Core operations | Cost with suitable implementation |
| --- | --- | --- |
| Stack using dynamic array | Push, pop, peek at end | O(1) amortized for push; O(1) for pop/peek typically |
| Stack using linked list | Push, pop, peek at head | O(1) |
| Queue using deque or circular array | Enqueue at back, dequeue/front at front | O(1), or O(1) amortized if resizing occurs |
| Queue using singly linked list with head/tail | Insert at tail, remove at head | O(1) |

Common pitfall: a queue built on a dynamic array using front deletion like **list.pop(0)** can take O(n) per dequeue because remaining elements shift. Across n removals, total work can reach O(n²). Using **collections.deque** in Python handles front removal without shifting the whole sequence.

~~~python
from collections import deque

undo = []
undo.append("create")         # Push
undo.append("edit")           # Push
assert undo.pop() == "edit"   # LIFO

jobs = deque(["A", "B"])
jobs.append("C")              # Enqueue
assert jobs.popleft() == "A"  # FIFO
~~~

Searching for an arbitrary element inside a stack or queue is **not a core ADT operation**. Scanning the underlying storage typically costs O(n). If lookups by job ID are frequent, add an auxiliary index and account for its maintenance cost.

## 7. Hash table: O(1) expected key access

A **hash map** stores key–value pairs; a **hash set** stores unique keys. A hash function maps a key to a candidate slot. When multiple keys land in the same region, the implementation resolves **collisions** via chaining or open addressing. With a well-managed **load factor \(\alpha=n/m\)**, key search/insert/delete is typically **O(1) expected**.

Conditions to keep in mind:

- Heavy collisions can turn an individual lookup into **O(n) worst case** in a general hash table.
- Expanding and **rehashing** can take O(n) for **a single insertion**, even when a sequence of insertions achieves good amortized cost.
- Searching **by value**, rather than by key, generally requires an O(n) scan.
- Iterating over n entries takes at least O(n); implementations scanning all **m buckets** can take O(m).
- Iterating a hash table **does not by default produce keys in sorted order**; sorting n keys can take an extra O(n log n).
- Long string keys or expensive key comparisons increase hashing/comparison cost.

| Operation | Reference time | Notes |
| --- | --- | --- |
| Access/search by key | O(1) expected | Worst case can be O(n) |
| Insert or update by key | O(1) expected, with expansion costs amortized in common implementations | Single rehash is O(n) |
| Delete by key | O(1) expected | Must handle collisions and tombstones/deleted slots properly |
| Search by value | O(n) | No reverse index |
| Full-table traversal | O(n) typically; can be O(m) | Does not automatically guarantee sorted order |
| Storage memory | O(n) with controlled load factor | Includes empty slots and metadata |

~~~python
stock = {"sp-101": 12, "sp-205": 3}
stock["sp-300"] = 8     # Insert by key
stock["sp-101"] = 11    # Update
quantity = stock.get("sp-205")  # Lookup
del stock["sp-300"]     # Delete by key

for product_id, amount in stock.items():
    print(product_id, amount)
~~~

Some libraries preserve **insertion order** when iterating a hash map, but **insertion order is not ascending key order**. Always check the library's contract rather than assuming from the structure's name.

## 8. Trees: search/insert/delete depend on height

A **general tree** captures parent–child relationships. Without search rules or secondary indices, finding an arbitrary value can take O(n).

A **Binary Search Tree (BST)** maintains the rule: every key in the left subtree is smaller than the node's key; every key in the right subtree is larger, with a consistent rule for duplicate keys. Search, insert, and delete by key follow one root-to-node path, costing **O(h)** where h is tree height.

| BST operation | Balanced BST | Degenerate BST |
| --- | --- | --- |
| Search key | O(log n) | O(n) |
| Insert key | O(log n) | O(n) |
| Delete key | O(log n) | O(n) |
| Traverse n nodes | O(n) | O(n) |
| Storage memory | O(n) | O(n) |

Inserting keys 10, 20, 30, 40, 50 sequentially into an unbalanced BST can form a right-skewed chain with h = O(n). **AVL** and **red–black trees** maintain balance invariants to keep h = O(log n), at the cost of rebalancing work during updates.

### 8.1. Tree traversal costs and auxiliary space

- **Preorder:** root → left → right.
- **Inorder:** left → root → right; on a valid BST, yields keys in ascending order.
- **Postorder:** left → right → root.
- **Level-order:** layer by layer from top to bottom, using a queue.

Traversing all n nodes takes **O(n) time**. Depth-first traversals use a stack or recursion with **O(h) auxiliary space**. Level-order traversal with a queue uses **O(w) auxiliary space**, where w is the maximum level width. Materializing a list of all outputs occupies O(n) for the output itself.

Finding the minimum or maximum key in a BST typically walks down the left/right spine in O(h). Finding the **k-th ranked element** is not automatically O(log n); doing so usually requires maintaining subtree sizes or suitable metadata.

## 9. Heap: selecting priority items, not searching arbitrary items

A **binary min-heap** maintains the invariant that each parent's key is no larger than its children's keys; a max-heap reverses the inequality. Heaps are usually stored in arrays, yet **are not fully sorted arrays**.

| Binary heap operation | Time | Reason |
| --- | --- | --- |
| Peek extremum at root | O(1) | Root is always the top-priority element |
| Insert element | O(log n) | Sifts up from new slot toward root |
| Extract and remove root | O(log n) | Restores invariant across levels |
| Search arbitrary element by value | O(n) worst case | Lacks BST search ordering |
| Delete arbitrary element | O(n) search + O(log n) fix | If index known in indexed heap, fix is O(log n) |
| Traverse all elements | O(n) | Array storage order is not sorted order |
| Memory | O(n) | Usually array-backed |

Scheduler example: a heap works well for fetching the highest-priority job. If the scheduler must also update status by an arbitrary **job_id**, a plain heap may require an O(n) scan. You can pair a hash map from ID to heap index—updating indices on every swap—or insert updated versions and ignore stale entries upon extraction.

## 10. Graphs: distinguishing edge checks from vertex traversals

A graph has **V vertices and E edges**. Two common representations are:

- **Adjacency list:** stores neighbors per vertex, O(V + E) memory, suited for sparse graphs.
- **Adjacency matrix:** a V × V table indicating edge presence, O(V²) memory, suited for fast specific-edge checks.

For graphs, "access" often means **checking edge u → v**, while "traversal" visits reachable vertices and edges. The table below assumes vertices are pre-indexed, adjacency lists use **plain lists** (no secondary hash set), and considers a directed edge:

| Operation | Adjacency list | Adjacency matrix |
| --- | --- | --- |
| Check edge u → v | O(deg(u)) worst case | O(1) |
| Add edge u → v | O(1) amortized if appended without duplicate check | O(1) |
| Remove edge u → v | O(deg(u)) to locate/remove | O(1) |
| List neighbors of u | O(deg(u)) | O(V) to scan row u |
| Full-graph BFS/DFS | O(V + E) | O(V²) |
| Representation memory | O(V + E) | O(V²) |

If neighbors are stored in hash sets instead of lists, edge checks on adjacency lists can become **O(1) expected**, trading extra memory. In an **undirected** graph, adding or removing an edge typically updates both endpoints. Adding or removing **vertices** is more involved than updating edges because it may affect many relationships or require re-indexing; costs cannot be copied blindly.

### 10.1. Why is BFS/DFS O(V + E) with adjacency lists?

BFS uses a **queue**, while DFS uses a **stack** or recursion. By marking each visited vertex, every vertex is processed at most once and all adjacency lists are scanned with total length proportional to E (or 2E in undirected graphs storing symmetric edges). Hence traversing the **entire graph** takes O(V + E). Starting from one vertex and exploring only reachable components can be bounded more tightly by reachable vertices and edges.

~~~python
from collections import deque

def bfs(graph, source):
    visited = {source}
    pending = deque([source])
    order = []

    while pending:
        vertex = pending.popleft()
        order.append(vertex)
        for neighbor in graph.get(vertex, []):
            if neighbor not in visited:
                visited.add(neighbor)
                pending.append(neighbor)
    return order

graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}
print(bfs(graph, "A"))  # ['A', 'B', 'C', 'D']
~~~

BFS auxiliary memory—the **visited** set, queue, and result list—can reach O(V); the input adjacency-list graph occupies O(V + E). With an adjacency matrix, each visited vertex scans V slots to find neighbors, so full traversal typically costs O(V²).

## 11. Comparison table across the five operations

**How to read:** Each cell holds only under the **assumptions** in the final column; not every structure gives "access" or "search" the same meaning. **Not part of ADT** means the abstract interface does not commit to that operation, even if a concrete implementation might expose it.

| Structure | Access | Search | Insert | Delete | Traverse | Assumptions |
| --- | --- | --- | --- | --- | --- | --- |
| Dynamic array | O(1) by index | O(n) by value | O(1) amortized end; O(n) middle | O(1) end; O(n) middle | O(n) | Order preserved on middle insert/delete |
| Singly linked list | O(n) by index | O(n) | O(1) at head/after known node | O(1) at head/node with known prev; O(n) search then delete | O(n) | Required references already held |
| Stack | O(1) peek top | Not part of ADT | O(1) amortized push via dynamic array | O(1) pop top | O(n) if allowed | Strictly LIFO operations |
| Queue | O(1) peek front | Not part of ADT | O(1) enqueue via deque | O(1) dequeue via deque | O(n) if allowed | Strictly FIFO operations |
| Hash map | O(1) expected by key | O(1) expected by key; O(n) by value | O(1) expected/amortized | O(1) expected | O(n) typically | Sound hash function and managed load factor |
| Balanced BST | O(log n) by key | O(log n) by key | O(log n) | O(log n) | O(n) | Balance invariant maintained |
| Binary heap | O(1) peek extremum | O(n) arbitrary search | O(log n) | O(log n) extract root; arbitrary search+delete O(n) | O(n) | Not totally sorted |
| Adjacency-list graph | O(deg(u)) edge check | O(V + E) full graph exploration | O(1) amortized edge add without duplicate check | O(deg(u)) edge removal | O(V + E) | Neighbors stored as lists |

In an **array**, indexed access and value search are distinct operations. In a **BST** or **hash map**, key access and key search are nearly identical. In a **stack**, "insert" means pushing only at the permitted top; in a **graph**, "insert" could mean adding a vertex or an edge. Therefore, never select a structure merely by comparing numbers in a table without agreeing on the specification.

## 12. Computing cost under a realistic workload

If an application generates multiple operation types, total cost can be modeled as:

\[
T_{\text{total}}\approx
q_a T_a + q_s T_s + q_i T_i + q_d T_d + q_t T_t
\]

Where each \(q\) is the **count** of access, search, insert, delete, or traversal calls, and each \(T\) is the **cost per call**. This is a comparative model, not wall-clock seconds. Also include index construction, maintenance, and memory if the application maintains multiple structures together.

### Scenario A — Frequent indexed access and scans

A data analytics tool continually reads records at index i, scans sequentially, and rarely inserts in the middle. A **dynamic array** fits well due to O(1) access, O(n) traversal, and memory locality. A linked list could turn every i-th element read into O(n).

### Scenario B — Lookup by identifier

A warehouse holds 100,000 products and looks up **product_id** heavily every day. A **hash map** offers O(1) expected key lookup, outperforming an O(n) linear scan under proper assumptions. If range queries on keys are needed, consider a **balanced search tree** or a secondary index.

### Scenario C — Always extracting the most urgent job

Thousands of jobs arrive continuously, and the system must pick the highest-priority job. A **heap** peeks the root in O(1) and inserts/extracts in O(log n). When status lookups by **job_id** are also needed, pair it with a hash map. When jobs have dependencies, use a graph structure and appropriate algorithms.

### Scenario D — Traversing dependency networks

A system has many services and dependency links, needing to trace all affected services when one fails. A **graph** models many-to-many relationships. Adjacency lists save memory when E is small compared to V²; BFS/DFS explores the affected subgraph proportionally to actually visited vertices and edges.

## 13. Practice: counting work rather than only watching the clock

Timing on small datasets can be noisy due to runtime, allocation, and cache effects. Start by **counting shifted elements** on array insert/delete:

~~~python
def moved_when_insert(n, i):
    """Number of elements shifted when inserting at i."""
    assert 0 <= i <= n
    return n - i

def moved_when_delete(n, i):
    """Number of elements shifted when deleting at i."""
    assert 0 <= i < n
    return n - i - 1

for n in (10, 100, 1000):
    print(
        n,
        moved_when_insert(n, 0),  # Insert at front: n shifts
        moved_when_insert(n, n),  # Append at end: 0 shifts
        moved_when_delete(n, 0),  # Delete at front: n - 1 shifts
    )
~~~

When n grows 10×, shifting work for front insert/delete grows roughly 10×. That gives an intuitive grasp of O(n). The snippet counts only **element shifts**, excluding occasional dynamic-array reallocations. Try changing the requirement to "delete without preserving order" and explain why shift count drops to a constant.

## 14. Applied exercises

**Exercise 1 — Distinguishing access and search.** On an unsorted n-element array, compare: reading at index 7; finding value 7; inserting at index 7; deleting the last element; traversing all elements. *Answer hint:* O(1), O(n) worst case, O(n) worst case, O(1) typically, and O(n).

**Exercise 2 — Linked list with/without tail.** Compare appending at the end with a tail pointer, appending with only head, deleting head, and deleting tail in a singly linked list. *Hint:* O(1), O(n), O(1), O(n) if lacking a pointer to the node right before tail.

**Exercise 3 — Queue.** Why can processing n FIFO requests by deleting from the front of a Python list perform much worse than using deque? *Hint:* shifting large numbers of elements after each front removal.

**Exercise 4 — Hash, BST, or heap?** Choose the primary structure for: (a) looking up records by ID; (b) iterating keys in ascending order and range filtering; (c) repeatedly fetching the highest-priority task. *Hint:* hash map, balanced BST, heap.

**Exercise 5 — Graph.** With V = 5,000 vertices and E = 8,000 edges, compare adjacency list vs. adjacency matrix memory, neighbor listing cost, and BFS traversal. *Hint:* O(V + E) vs. O(V²) memory; BFS takes O(V + E) with adjacency lists and O(V²) with an adjacency matrix for full traversal.

**Exercise 6 — Amortized cost.** A single append at the end of a dynamic array can copy n elements. Why can we still say append costs O(1) amortized over a sequence of n appends under a suitable growth policy? *Hint:* total elements copied across the whole sequence is O(n) under geometric growth, even though a single call can be O(n).

## 15. Cost evaluation checklist

1. **Are the operations agreed upon?** Indexed access differs from key lookup; deleting by value differs from deleting given a node pointer.
2. **Must the position be found before inserting/deleting?** Never overlook search cost in a linked list or heap.
3. **Must order be preserved?** This determines whether elements must shift or an ordered index is needed.
4. **Are we stating worst-case, expected, or amortized cost?** State explicitly for dynamic arrays and hash tables.
5. **What are storage and auxiliary memory costs?** Consider empty slots, pointers, recursion stack, O(V²) matrices, and copied outputs.
6. **What adversarial data cases exist?** Skewed BST, hash collisions, dense graphs, very long keys, heavy update loads.
7. **Are there auxiliary structures to synchronize?** Pairing a hash map with a heap, linked list, tree, or graph adds index maintenance cost.
8. **Do invariants still hold after operations?** Attractive complexity means nothing if BST order, links, heap property, or element counts break.

**Conclusion:** The complexity of **access, search, insertion, deletion, and traversal** must always be tied to **specification**, **structure and implementation**, **cost category**, and **memory usage**. Big-O tables are tools for reasoning and predicting scalability; final choices should rest on real query patterns, operation frequencies, invariants, and resource constraints.
