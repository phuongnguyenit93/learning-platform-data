# Access by Position, Key, Order, and Relationship

In a program, the question “how do we retrieve data?” is often just as important as “what data do we store?”. The same set of objects may need to be accessed by **position** (the 5th element), **key** (the record with ID A17), **order** (the earliest-arriving or highest-priority job), or **relationship** (vertices connected to A, path from A to B). Each access pattern leads to different data structures and costs.

This lesson belongs to the **Overview** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module's goal is to build foundations in **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**; and to understand invariants, operations, and time and memory complexity in order to choose suitable structures. Here, we start from *access needs* and then select how to organize data.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the four access types and express problem requirements as concrete operations.
- Explain why arrays access quickly by index, hash tables look up efficiently by key, queues/heaps serve different kinds of order, and graphs represent relationships.
- Read Big-O complexity with proper conditions: average case, worst case, amortized cost, and memory cost.
- Choose one or more data structures and state the invariants to maintain during insertions, updates, and deletions.

## 2. Four Access Types Are Four Different Questions

| Access type | Typical question | Notable operations | Structures often considered |
| --- | --- | --- | --- |
| **By position** | “What is the element at index `i`?” | Get/update the `i`-th element | Array, dynamic array; linked list when mainly splicing/inserting via known nodes |
| **By key** | “Where is the object with ID `k`?” | Search, insert, update, delete by key | Hash table (map/dictionary); balanced search tree when ordered keys are needed |
| **By order** | “Which element should be processed next?” | FIFO, LIFO, min/max priority, sorted-key traversal | Queue, stack, deque, heap, search tree, sorted array |
| **By relationship** | “Who connects to A? Is there a path from A to B?” | List neighbors, check edge, traverse/pathfind | Graph via adjacency list/matrix; tree for hierarchical relationships |

**Note:** an object can belong to multiple access types at once. For instance, a lesson list has a display order, each lesson has a unique ID, and the relation “lesson A is a prerequisite of lesson B” forms a graph. Do not force every operation into a single structure merely because the data belongs to the same system.

### 2.1. From Business Requirements to Operations

Suppose a system manages 100,000 orders:

1. “Open order with ID O-2026-15”: needs **key lookup**.
2. “Display the 20th order in a given list”: needs **positional access**.
3. “Take the earliest support request”: needs **FIFO**; “handle the most urgent request”: needs **priority**.
4. “Find related orders via refund/exchange links”: needs **relationship traversal**.

These questions differ even though they share the same order record. To choose a structure, we must also specify data size, frequency of each operation, whether stable ordering is needed, and how data changes.

## 3. Positional Access: Arrays and Linked Lists

### 3.1. Arrays: Direct Access When the Index Is Known

An **array** arranges elements by positional order. For an `n`-element array with 0-based indexing, valid indexes satisfy **0 ≤ i < n**. For arrays stored contiguously in memory, the address of the `i`-th element can be computed from the base address, element size, and `i`. Consequently:

- Reading or writing the element at index `i`: **O(1)**.
- Traversing all `n` elements: **O(n)**.
- Searching for a value when its position is unknown in an unsorted array: **O(n)** worst case.
- Inserting/deleting at the front or middle: **O(n)** because remaining elements usually must be shifted.

A **dynamic array** (such as Python's **list**) also manages reserved capacity. Appending at the end is typically **O(1) amortized**: most appends are fast, while occasionally a larger region must be allocated and elements copied, making a single append cost **O(n)**. “Amortized” is the average cost over an entire sequence of operations, not a promise that every single append is O(1).

Example:

~~~python
scores = [7, 8, 10, 9]
assert scores[2] == 10       # Index access: O(1)

scores[1] = 9                # Update one position: O(1)
scores.append(6)             # Append at end: O(1) amortized
first = scores.pop(0)        # Delete at front: O(n), must shift elements

assert first == 7
assert scores == [9, 10, 9, 6]
~~~

An index is meaningful only relative to the **current state of the array**. After inserting an element at the front, “the 3rd element” may be a different object than before. Hence, indexes should not be used as durable object IDs.

### 3.2. Linked Lists: Convenient for Splicing When Holding a Node

A **linked list** consists of nodes and links to the next node; a doubly linked list also has a link to the previous node. Nodes do not have to sit adjacent in memory.

If you **already have a reference to the appropriate node**, changing a few links to insert or delete a node can achieve **O(1)**. However, to get the “`i`-th node” from the head, you must walk through preceding nodes: **O(n)** in the worst case. Finding a node with value `x` is also typically O(n).

Diagram example:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> null

To get C: walk from A through B to C.
To insert X after B (already holding reference to B):
[A] -> [B] -> [X] -> [C] -> null
~~~

**The condition for O(1) is critical:** “insert after node B” differs from “find the node with value B and insert after it”. The step of *finding B* can take O(n). Linked lists also require extra memory for links; node traversal can be less CPU-cache-friendly than arrays.

### 3.3. Choosing by Position vs. Editability

| Access pattern | Suggestion | Why |
| --- | --- | --- |
| Very frequent reads of the `i`-th element | Array / dynamic array | O(1) index access |
| Sequential traversal of large datasets | Arrays usually have an advantage | Contiguous memory layout, efficient iteration |
| Append at end, occasional index reads | Dynamic array | O(1) amortized append, O(1) position read |
| Frequent insert/delete **after a node with a known reference** | Linked list | Only updates links, typically O(1) |
| Continuous front removal for FIFO | Queue/deque or suitable linked list | Avoids shifting all elements as in deleting front of an array |

## 4. Key-Based Access: Hash Tables and Search Trees

### 4.1. Keys Differ from Positions

A **key** is an identifier or attribute used for lookup, such as a student ID, product SKU, or username. A key is **not** “the `k`-th position”. If a new record is inserted ahead of another record, the old record's ID must not change automatically.

A **map/dictionary** maps keys to values:

~~~python
lessons_by_id = {
    "DS-001": {"title": "Arrays", "duration": 35},
    "DS-002": {"title": "Linked Lists", "duration": 40},
}

assert lessons_by_id["DS-002"]["duration"] == 40

lessons_by_id["DS-002"]["duration"] = 45  # Update by key
lessons_by_id["DS-003"] = {"title": "Stacks", "duration": 25}

if "DS-001" in lessons_by_id:
    print(lessons_by_id["DS-001"]["title"])
~~~

With a **hash table**, a hash function determines the region to search for the key. Lookup, insertion, and deletion typically cost **O(1) expected/average**, but **O(n) worst case** under hash collisions or other adverse conditions. Hash tables also consume memory for the backing array, empty slots, and collision resolution.

For correct key lookup, the structure must define consistent **key equality** and **hash values matching equality**. In Python, **dict** keys must be hashable objects; avoid mutating fields that affect a key's hash/equality while the key is stored in the table.

### 4.2. When Ordered Keys Are Needed: Balanced Search Trees

Hash tables excel at **exact-key** queries, but on their own do not provide “smallest key” or “keys in range `[a, b]`” in sorted order.

A **binary search tree** organizes keys by the rule: keys in the left subtree are smaller than the current node, and keys in the right subtree are larger (requiring a convention for duplicates). With a **self-balancing tree** such as an AVL or red-black tree, key lookup, insertion, and deletion achieve **O(log n) worst case**; in-order traversal takes O(n), and querying `k` results in a range typically achieves O(log n + k).

Distinguish clearly:

- **Unbalanced ordinary search trees**: if skewed into a chain, height can be `n` and lookups cost O(n).
- **Balanced trees** maintain shape/height invariants via adjustments on update, trading off more complex logic and extra node/link memory.
- **Binary search on a sorted array** also looks up values in O(log n), yet inserting in sorted order can still cost O(n) due to shifting elements.

Need examples: fast product lookup by ID → consider a hash table; displaying all products priced in a range while updating continuously → consider an ordered structure like a balanced tree or a suitable sorted index.

## 5. Order-Based Access: Which “Order”?

The word “order” has at least four common meanings. You must clarify which meaning applies before choosing a structure.

| Type of order | Question | Structure / idea |
| --- | --- | --- |
| **Positional / display order** | “What is the 3rd item in the list?” | Array / dynamic array |
| **Arrival and processing order** | “Who arrived first?” or “What was added most recently?” | FIFO queue, LIFO stack |
| **Key-value sorted order** | “Keys from A to M in ascending order?” | Sorted array, balanced search tree |
| **Priority order** | “Which job has the highest priority?” | Priority queue, commonly implemented with a heap |

### 5.1. Stack (LIFO) and Queue (FIFO)

A **Stack** follows **Last In, First Out**: the most recently added element is removed first. Suits undo, call stacks, and explicit-stack DFS. With a stack backed by a dynamic array, push/pop at the end is typically O(1) amortized.

A **Queue** follows **First In, First Out**: the earliest-added element is removed first. Suits request queues, outgoing tasks, and BFS traversal. If you use a dynamic array and delete from the front, each removal can be O(n); a **deque** or circular buffer providing O(1) append-back/pop-front is more suitable.

~~~python
from collections import deque

# Stack: LIFO
undo_stack = []
undo_stack.append("enter title")
undo_stack.append("change color")
assert undo_stack.pop() == "change color"

# Queue: FIFO
pending_requests = deque()
pending_requests.append("Request A")
pending_requests.append("Request B")
assert pending_requests.popleft() == "Request A"
~~~

The **invariant** of a stack/queue lies in *the rule governing which element is removed*, not in the data type of individual objects. A queue does not automatically order requests by priority.

### 5.2. Heap and Priority Queue

A binary **min-heap** maintains the invariant: the priority key at **each parent node ≤ its child nodes**. Thus, the smallest element sits at the root, while **the remaining elements are not fully sorted in ascending order**.

For a binary min-heap with `n` elements:

- Peek smallest element: **O(1)**.
- Insert element: **O(log n)**.
- Extract and remove smallest element: **O(log n)**.
- Search for an arbitrary element by ID/value without a secondary index: **O(n)**.

Example using Python's min-heap. An increasing sequence number is included in the key so jobs with **equal priority** are retrieved in arrival order:

~~~python
from heapq import heappush, heappop
from itertools import count

sequence = count()
jobs = []

# Smaller number means higher priority.
heappush(jobs, (2, next(sequence), "Check A"))
heappush(jobs, (1, next(sequence), "Handle incident"))
heappush(jobs, (2, next(sequence), "Check B"))

assert heappop(jobs)[2] == "Handle incident"
assert heappop(jobs)[2] == "Check A"
assert heappop(jobs)[2] == "Check B"
~~~

Do not conclude “a heap allows finding any element in O(log n)”. A heap guarantees efficiency only for the **extreme element** by priority key. If you need to look up a job by ID and change its priority quickly, you may need an extra map or an indexed heap supporting key updates; when combining structures, stale entries must be handled properly.

### 5.3. Sorted Order Differs from Insertion Order

Three requirements must be distinguished:

- **Arrival history:** A, then C, then B → queue returns A, C, B.
- **Alphabetical order:** A, B, C → requires maintaining or producing a sorted order.
- **Priority:** B has level 1, A level 2, C level 3 → min-heap returns B, A, C.

A dictionary may preserve insertion order by language specification (e.g., **dict** in Python 3.7+), but that does **not** mean keys are automatically sorted in ascending order, nor does it provide priority-queue behavior like a heap.

## 6. Relationship-Based Access: Graphs and Trees

### 6.1. When Data Has Connecting Edges

When one object relates to many other objects, a **graph** model is usually more natural than a linear list. A graph consists of:

- Vertex set **V**: users, web pages, transit stations, courses...
- Edge set **E**: friendships, page links, routes, prerequisite relations...

Edges can be **directed** (A leading to B does not mean B leads to A) or **undirected** (two-way connection). Edges can also carry weights, such as travel time; path-selection algorithms must then account for weights.

An **adjacency list** stores, for each vertex `u`, the set/list of neighbors of `u`:

~~~text
A -> [B, C]
B -> [D]
C -> [D]
D -> []
~~~

For sparse graphs (few edges compared to vertices squared), an adjacency list typically saves memory: **O(V + E)**. Listing neighbors of `u` takes O(degree of `u`). If neighbors are stored in a list, checking edge `(u, v)` takes O(degree of `u`) worst case; if stored in a hash set, membership check is typically O(1) expected at the cost of extra memory.

An **adjacency matrix** is a `V × V` table where cell `[u][v]` indicates whether an edge exists. Checking an edge directly is **O(1)**, yet memory is **O(V²)** even with very few edges; listing neighbors of a vertex usually scans O(V) cells. A matrix can suit small, dense graphs or when edge checks are extremely frequent.

### 6.2. Pathfinding with BFS

On an **unweighted** graph, breadth-first search (BFS) explores vertices in increasing edge count from the starting point. A BFS using a queue and a visited set can find a **shortest path measured by number of edges**. With an adjacency list representation, complexity is **O(V + E)** time and **O(V)** extra memory for the queue, visited set, and parent table (excluding graph storage).

~~~python
from collections import deque

links = {
    "Home": ["Catalog", "Account"],
    "Catalog": ["Product"],
    "Account": ["Product"],
    "Product": ["Checkout"],
    "Checkout": [],
}

def shortest_path(graph, start, goal):
    queue = deque([start])
    parent = {start: None}  # Also used to mark visited vertices.

    while queue:
        current = queue.popleft()
        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = parent[current]
            return list(reversed(path))

        for neighbor in graph.get(current, []):
            if neighbor not in parent:
                parent[neighbor] = current
                queue.append(neighbor)

    return None

assert shortest_path(
    links, "Home", "Checkout"
) == ["Home", "Catalog", "Product", "Checkout"]
~~~

This code does not apply to the **minimum total weight path** problem merely by attaching weights to edges: BFS optimizes edge count, not total weight. For non-negative weights, Dijkstra (often using a priority queue/heap) is typically considered; the exact algorithm depends on problem constraints.

### 6.3. A Tree Is a More Strictly Structured Relationship

A **tree** also models relationships, typically parent–child, but imposes stronger constraints than a general graph: no cycles and a hierarchical layout. A connected tree of `n` vertices has `n − 1` edges; between any two vertices there is a unique simple path. A rooted tree defines parent, child, ancestor, and depth.

Examples like directories, DOM trees, syntax trees, or hierarchical catalogs suit the tree model. Multi-way friendships or road networks with cycles require general graphs. Do not confuse every “tree” with a **search tree**: a plain hierarchical tree does not automatically guarantee O(log n) key lookup.

## 7. Cost Comparison of Key Operations

The table below gives guidance at a typical structure level; conditions in the last column **are part of the complexity conclusion**.

| Structure | Relevant access/search | Notable insert/delete | Memory | Conditions or limits |
| --- | --- | --- | --- | --- |
| Array / dynamic array | By index **O(1)**; search unknown-position value **O(n)** | Append **O(1) amortized**; middle insert/delete **O(n)** | **O(n)** | Requires shifting elements on position change; append occasionally resizes |
| Linked list | Get `i`-th node **O(n)**; access node with reference **O(1)** | Insert/delete at proper node **O(1)** | **O(n)**, plus links | O(1) cost excludes finding the node |
| Hash table / map | Key lookup **O(1) expected** | Key insert/delete **O(1) expected** | **O(n)** | Worst case can be O(n); no sorted key order |
| Balanced search tree | Key lookup, lower/upper bound **O(log n)** | Insert/delete **O(log n)** | **O(n)** | Holds only if balance is maintained; returning `k` range results adds output cost |
| Stack | Peek/pop top **O(1)** | Push/pop at end **O(1) amortized** if backed by dynamic array | **O(n)** | LIFO, does not support fast arbitrary ID lookup |
| Queue / deque | Peek/pop front **O(1)** | Append back / pop front **O(1)** with deque | **O(n)** | FIFO; not sorted by priority |
| Binary min/max-heap | Peek extreme **O(1)**; arbitrary search **O(n)** | Insert / extract extreme **O(log n)** | **O(n)** | Only maintains parent–child priority relation |
| Adjacency-list graph | List neighbors **O(degree)** | BFS/DFS traversal **O(V + E)** | **O(V + E)** | Edge check cost depends on neighbor storage type |
| Adjacency-matrix graph | Check single edge **O(1)** | List neighbors **O(V)** | **O(V²)** | More reasonable when `V` is moderate or graph is dense |

Here `n` is the element count, `V` is the vertex count, and `E` is the edge count. In an undirected graph, each edge usually appears in two vertices' adjacency lists; the `O(V + E)` bound still holds. Big-O ignores constant factors, yet **does not ignore** memory usage characteristics, allocation latency, or data locality.

## 8. Combining Access Patterns in One Application

A learning application might need:

- Display lessons in designed order → **array** holding a list of IDs.
- Find a lesson by ID → **hash table** mapping ID to content.
- Process grading requests in arrival order → **queue**.
- Pick the most urgent grading job → **heap**.
- Check links between prerequisite lessons and next lessons → **graph**.

Using two indexes simultaneously does not require duplicating all data: you can keep records in one place and store **IDs or references** in secondary structures. Still, the application must ensure they stay synchronized.

Small example of access **by position and by key**:

~~~python
class LessonCatalog:
    def __init__(self):
        self.by_id = {}  # ID -> lesson content
        self.order = []  # Display order stored by ID

    def add(self, lesson_id, title):
        if lesson_id in self.by_id:
            raise ValueError("Lesson ID already exists")
        self.by_id[lesson_id] = title
        self.order.append(lesson_id)

    def get_by_id(self, lesson_id):
        return self.by_id[lesson_id]

    def get_at(self, index):
        lesson_id = self.order[index]
        return lesson_id, self.by_id[lesson_id]


catalog = LessonCatalog()
catalog.add("DS-001", "Arrays")
catalog.add("DS-002", "Linked Lists")

assert catalog.get_by_id("DS-002") == "Linked Lists"
assert catalog.get_at(0) == ("DS-001", "Arrays")
~~~

**Example invariants:**

1. Each ID in **order** must appear exactly once.
2. The set of IDs in **order** must equal the set of keys in **by_id**.
3. Each ID maps to exactly one lesson record.

When adding a lesson, both structures must be updated. If you need to delete a lesson by ID, deleting from the map is O(1) expected, **yet finding and removing the ID from the `order` array is still O(n)**. That is the price of maintaining positional order. If middle deletions occur constantly at large scale, re-evaluate the model: consider a linked structure with a node index, tombstone deletion markers, or another ordered structure, depending on required operations.

Do not create separate copies of the entire record in every structure and update them piecemeal: forgetting to update one copy can cause the same ID to display two different versions.

## 9. Choosing Structures Based on Real Workload

Consider a site with **100,000 products**, receiving many product-ID lookups every second and occasionally displaying a list sorted by price.

- If **exact ID lookup** is very frequent, an ID-keyed map is a sound foundational choice: O(1) average lookup.
- If the price-sorted list is opened rarely, you can **sort on demand**: sorting `n` records is typically O(n log n); avoids the cost of maintaining a price index after every update.
- If there are many queries like “price from `a` to `b`” and prices change continuously, consider an **ordered index**: a balanced search tree or suitable indexing mechanism, trading off update cost and memory.
- If you only need the **10 lowest-priced products** in a huge stream, a **max-heap of size `k = 10`** can keep the 10 smallest prices seen so far (heap root is the largest price in the kept group); scanning the stream takes O(n log k) time and O(k) memory without sorting all `n` elements.

There is no “fastest” structure for all operations. Even with identical O(1) or O(log n), actual cost depends on size, implementation, key distribution, stability requirements, and memory behavior.

A decision-making process:

1. **List operations**: index access, ID lookup, append, middle delete, priority retrieval, path check...
2. **Identify dominant operations**: which operations occur most often or have the tightest latency bounds?
3. **Specify exact conditions**: is sorted order needed or only arrival order; does data have cycles/weights; are duplicate keys allowed?
4. **Compare both updates and memory**: O(1) lookup is not free if every update must synchronize multiple indexes.
5. **State invariants and verify**: each ID has one unique record; queue preserves FIFO; heap preserves parent–child priority; directed/undirected graph is stored consistently.

## 10. Common Misconceptions

**Misconception 1 — “Numeric IDs mean I should use array indexes.”** ID 8,000,000 does not mean the data belongs at the 8,000,000th element. If IDs are sparse, changeable, or non-contiguous, a map is usually a more sensible organization.

**Misconception 2 — “Linked lists insert in O(1), so accessing/inserting at any position is also O(1).”** True only when you already hold a reference to the target node; finding the `i`-th node is still O(n).

**Misconception 3 — “Hash maps are always O(1).”** That is usually expected/average cost under specific assumptions; collisions and table resizing still incur costs. Plain maps do not inherently support sorted-key traversal.

**Misconception 4 — “A heap is a sorted array.”** A heap only guarantees that parent nodes are no larger (min-heap) or no smaller (max-heap) than their children. Searching for an arbitrary value in a heap is typically O(n).

**Misconception 5 — “Queues and priority queues are the same.”** A FIFO queue serves arrival order; a priority queue serves priority levels. To preserve FIFO on equal priorities, a clear tie-breaking rule such as an increasing sequence number is needed.

**Misconception 6 — “BFS always finds the shortest route.”** BFS optimizes **edge count** in unweighted graphs. When edges have differing costs, fewest edges does not necessarily mean lowest total cost.

**Misconception 7 — “One record only needs one structure.”** A system often combines maps, arrays, queues, heaps, and graphs for different queries. Every secondary index must have synchronized update rules.

## 11. Scenarios to Reason Through

**Scenario A.** An application stores millions of timestamped sensor readings, mainly appending at the end and retrieving the `i`-th element. **Hint:** dynamic array or segmented array-like structure for O(1) positional access and efficient appending; also consider memory bounds and persistent storage if data exceeds RAM.

**Scenario B.** A service receives requests with unique IDs; it must look up heavily by ID, yet also process in arrival order. **Hint:** an ID-keyed map combined with a queue of IDs. On request cancellation, define a rule to skip invalid IDs when dequeuing, or use a design supporting queue removal.

**Scenario C.** A system runs jobs whose priorities change while waiting. **Hint:** heap for extreme-priority retrieval, combined with an ID index if updates are needed. Check how changing priority preserves the heap invariant and how stale entries are handled.

**Scenario D.** A link network has 50,000 vertices, yet each vertex connects to only a few others. **Hint:** an adjacency list with O(V + E) memory is usually more suitable than an O(V²) adjacency matrix; choose list vs. set for neighbors based on how often direct edge checks occur.

**Scenario E.** Need to traverse a topic catalog in parent–child order and ask “does item X belong under branch Y?”. **Hint:** use a tree if it is truly an acyclic hierarchy; clearly define the root, parent–child links, and ancestor lookup strategy. If an item can sit under multiple parents, consider a directed graph instead of assuming a tree.

## 12. Summary

Start from the **type of question**:

- **Position** → arrays enable direct index access; linked lists help when you already hold the node to insert/delete.
- **Key** → hash tables are efficient for exact lookup on average; balanced search trees fit when sorted key order must be maintained.
- **Order** → stacks for LIFO, queues for FIFO, heaps for priority, sorted structures for range queries.
- **Relationship** → graphs represent connection networks; trees are a strictly hierarchical special case.

Good decisions come with **invariants**, **complexity assumptions**, and **real operation distributions**. When a problem needs multiple access patterns, combine structures deliberately and specify how to keep them synchronized.
