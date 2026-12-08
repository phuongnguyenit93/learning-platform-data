# What Is a Data Structure and Why Do We Organize Data?

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; explore invariants, operations, and time and memory complexity to choose the right structure for a problem.  
> **Chapter:** Overview

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a **data structure** is, and distinguish between data, data structures, abstract data types, and algorithms.
2. Show why the same dataset may require different organizations depending on the operations to be performed.
3. Describe the role of **invariants** and operations such as access, search, insertion, deletion, and traversal.
4. Read basic trade-offs in **time**, **memory**, and **data ordering**, and thereby make an initial choice among arrays, linked lists, stacks, queues, hash tables, trees, heaps, or graphs.

## 1. Having Data Does Not Mean Using Data Effectively

Suppose a system manages 100,000 products. Each product has an ID, name, price, and stock status. Storing all products in a list already allows the system to **keep the information**, but the following requirements have very different characteristics:

- Display all products sequentially.
- Immediately find the product with ID **SP-1042**.
- Add a new product or remove an old product.
- Retrieve the product with the **lowest price**.
- Process restock requests in **first-come, first-served order**.
- Find products that have substitute relationships or are frequently bought together.

If products are only stored as an unindexed list, the system often has to inspect each element to find a product ID. To handle many ID lookup requests, we can additionally build a **hash table** mapping IDs to products. To continuously retrieve the highest-priority element, a **heap** can be suitable. To represent relationships among products, we can use a **graph**.

The core point: **organizing data is deciding how to access and modify data**, not just deciding where to store data. An organization that is convenient for one operation can be inconvenient for another.

## 2. What Is a Data Structure?

A **data structure** is a way of representing, laying out, and linking data elements, together with the rules and operations to access or update them. A structure typically has four aspects:

| Aspect | Question to answer | Example |
| --- | --- | --- |
| **Elements** | What information are we storing? | Product objects containing ID, name, price |
| **Organization / relationships** | How do elements relate to one another? | By position, by key, by parent–child link, by edge |
| **Operations** | What is allowed and how is it done? | Access, search, insert, delete, traverse, retrieve priority element |
| **Invariants** | What must always hold when the structure is in a valid state? | Each key in a mapping is unique; the root of a min-heap is no larger than its child nodes |

For example, the list **[10, 20, 30]** is a concrete dataset. When placed in a **dynamic array**, elements are managed by index and an element at a known position can be read quickly. When placed in a **linked list**, each node also holds a link to the next node; reaching the third element typically requires following the links.

### Distinguishing Commonly Confused Concepts

- **Data:** Values such as 10, 20, 30 or a customer record.
- **Data structure:** A way of organizing values and supporting operations, such as a dynamic array or a hash table.
- **Algorithm:** A sequence of steps that solves a task, such as finding a customer, sorting prices, or traversing the neighbors of a vertex in a graph.
- **Abstract Data Type (ADT):** Describes **behavior and public operations**, without mandating a storage representation. For instance, a stack specifies adding/removing elements at the top under the LIFO principle; a stack can be implemented using a dynamic array or a linked list.

An algorithm and a data structure usually go hand in hand: **the algorithm does the work, while the data structure determines the cost of the operations the algorithm relies on**.

## 3. Why Organize Data?

Imagine data as books in a library. If books are piled randomly in a heap, the library still owns all the books, but finding one by call number will be slow. Numbered shelves let you go straight to a position; an ID catalog supports lookup; a return queue ensures requests are served in order. In software, organizing data yields similar benefits:

1. **Reduce the number of operations to find information.** With a key index, we usually do not need to scan the entire dataset for every lookup.
2. **Make insertions and deletions fit the workflow.** Some structures insert/delete efficiently at the front or back, though not necessarily at an arbitrary position.
3. **Enforce business rules.** A stack supports undoing the most recent action; a queue serves earlier tasks first; a search tree maintains ordering; a heap keeps the priority element at the root.
4. **Represent complex relationships.** Parent–child relationships in a tree or many-to-many relationships in a graph are difficult to express naturally with a flat sequence alone.
5. **Control resources as data grows.** Organization governs memory overhead, the number of element shifts, the number of query steps, and even code maintenance complexity.

### One Dataset, Multiple Views

Consider a customer support system. A support ticket has an ID, creation timestamp, priority, and may depend on another ticket.

| Need | Structure to consider | Reason |
| --- | --- | --- |
| Retrieve ticket by ID | Hash table (map/dictionary) | Fast key lookup on average |
| Process in order of receipt | Queue | Guarantees FIFO: first in, first out |
| Retrieve urgent tickets first | Priority heap | Fast access to the element with highest priority |
| Undo the most recent change | Stack | Guarantees LIFO: last in, first out |
| Traverse interdependent tickets | Graph | Directly represents dependency relationships |

**You do not have to choose only one structure.** A real system may maintain multiple representations or indexes simultaneously. When doing so, every update must keep them synchronized; the trade-off is faster handling of certain request types in exchange for higher memory cost.

## 4. Common Data Structure Families

### 4.1. Array and Dynamic Array

An array stores elements by **position**. For an array supporting random access, if index `i` is known, retrieving the element at `i` typically takes **O(1)**. A dynamic array can also grow its capacity when needed.

~~~text
Index:     0     1     2     3
Value:   [ 12 |  25 |  40 |  51 ]
                   ^
              Access position 2
~~~

Dynamic arrays are suitable when you need linear traversal, index-based access, or appending at the end. On the other hand, inserting at the front or middle typically requires shifting many elements: **O(n)**. In Python, the **list** type is implemented as a dynamic array of object references; you should not assume Python objects themselves necessarily reside contiguously in memory.

### 4.2. Linked List

Each **node** contains data and one or more links to other nodes.

~~~text
head -> [12 | next] -> [25 | next] -> [40 | null]
~~~

With a singly linked list, prepending a node at the head typically takes **O(1)**. If you already hold a reference to the node preceding the edit position, linking or unlinking can take **O(1)**; however, finding the right position can still take **O(n)**. Accessing an element by index is not as fast as in an array because you must follow links. Each node also incurs extra memory for its link(s).

### 4.3. Stack and Queue

These two structures stand out for their **element removal rules**:

~~~text
Stack (LIFO)                 Queue (FIFO)
push A, B, C                 enqueue A, B, C
top -> [C]                   front -> [A] [B] [C] <- back
       [B]                   dequeue -> A first
       [A]
pop -> C first
~~~

- **Stack:** Add (`push`) and remove (`pop`) at the top; used in undo, bracket matching, and handling function calls.
- **Queue:** Add (`enqueue`) at the back and remove (`dequeue`) at the front; used in job queues and breadth-first graph traversal (BFS).

These are also two examples of **ADTs**: the LIFO/FIFO rule is what must be guaranteed, while the implementation depends on language and requirements. For example, Python can use **list** for a stack and **collections.deque** for a queue. Repeatedly calling **list.pop(0)** to simulate a queue shifts elements, resulting in **O(n)** for each removal from the front.

### 4.4. Hash Table / Map

A hash table organizes elements as **key → value**. A hash function helps determine where to store/look up a key. With suitable key distribution and collision resolution, key lookup, insertion, and deletion typically take **O(1) average**.

~~~text
"SP-1042" -> {name: "Keyboard", price: ...}
"SP-1059" -> {name: "Mouse",    price: ...}
~~~

Hash tables are very well suited for lookup by identifier, counting occurrences, and deduplicating by key. However, a hash table does not inherently guarantee that keys are **sorted in ascending order**, and memory overhead for the table/empty slots can be significant. **O(1) is only average**: hash collisions or adverse cases can make operations worse.

### 4.5. Tree

A tree represents hierarchical relationships: a **root**, **parent–child** nodes, and branches. Examples: directory systems, syntax trees, multi-level catalogs.

A **Binary Search Tree (BST)** follows a key comparison rule: keys in the left subtree are smaller than the node's key, and keys in the right subtree are larger (with a clear convention for handling equal keys). If the tree is **balanced**, key search/insertion/deletion typically takes **O(log n)**; a BST skewed into a chain can take **O(n)**.

~~~text
        40
       /  \
     20    60
    / \    / \
   10 30  50 70
~~~

The strength of a search tree is supporting key lookup **and** maintaining order for ascending traversal. That is a different requirement from exact-ID lookup with a hash table.

### 4.6. Heap and Priority Queue

A **min-heap** is a binary tree with the property: each parent node's key is no greater than its children's keys. Therefore, the smallest element sits at the root; a **max-heap** reverses this relation.

In a binary heap, inspecting the extreme element at the root is **O(1)**, while inserting an element and extracting the extreme element typically take **O(log n)**. Heaps suit schedulers, priority job management, and shortest-path algorithms. **A heap is not a fully sorted list**: searching for an arbitrary value may still require inspecting many elements.

### 4.7. Graph

A graph consists of **vertices** and **edges**, describing relationships such as routes between locations, friendships, or task dependencies. Unlike a tree, a general graph can contain cycles, and one vertex can connect to many other vertices in multiple directions.

~~~text
 A ----- B
 |       |
 |       C
  \     /
    --- D
~~~

Two common representations:

- **Adjacency list:** For each vertex, store its adjacent vertices. Usually saves memory for sparse graphs, using about **O(V + E)** memory.
- **Adjacency matrix:** Use a `V × V` table to record edges. Checking for a direct edge between two vertices can be **O(1)**, but requires **O(V²)** memory.

With an adjacency list, breadth-first search (BFS) or depth-first search (DFS) over the whole graph has complexity **O(V + E)**, where `V` is the number of vertices and `E` is the number of edges.

## 5. Invariants: The Rules That Keep Data Meaningful

A structure is useful because its operations **preserve invariants**, i.e., conditions that must remain true after each completed operation.

Examples:

- For a **stack**, each `pop` must return the most recently pushed element still in the stack.
- For a **queue**, provided elements are not canceled or reordered by other operations, `dequeue` must return the earliest-entered element still waiting.
- For a **map**, each key corresponds to at most one value at lookup time; updating an existing key can replace the old value.
- For a **min-heap**, the value at each parent node is no greater than the values at its child nodes; on insertion or deletion, the structure must adjust positions to preserve the rule.
- For a **BST**, key ordering relationships between subtrees must continue to hold after insertion/deletion.

Imagine a payment-processing queue that instead retrieves the newest ticket first: the data might not be corrupted in storage, yet **the business behavior is already wrong**. When choosing a data structure, we must understand both the **permitted operations** and the **result rules**.

## 6. Python Example: Finding a Customer Using a List vs. a Hash Table

We store four customers, each with a unique ID:

~~~python
customers = [
    {"id": "KH01", "name": "An"},
    {"id": "KH02", "name": "Bình"},
    {"id": "KH03", "name": "Chi"},
    {"id": "KH04", "name": "Dũng"},
]

# Method 1: Store in a list and search sequentially.
def find_in_list(items, customer_id):
    for customer in items:
        if customer["id"] == customer_id:
            return customer
    return None

print(find_in_list(customers, "KH03"))
# {'id': 'KH03', 'name': 'Chi'}

# Method 2: Also build an index from customer ID to record.
customers_by_id = {customer["id"]: customer for customer in customers}

print(customers_by_id.get("KH03"))
# {'id': 'KH03', 'name': 'Chi'}

# When adding a customer, update both the list and the index.
new_customer = {"id": "KH05", "name": "Hà"}
customers.append(new_customer)
customers_by_id[new_customer["id"]] = new_customer
~~~

**Analysis:**

- Searching in the list: worst case requires checking all `n` elements → **O(n)** per search.
- Building the hash table index from `n` customers: typically takes **O(n)** time and **O(n)** extra memory.
- Looking up by ID in the hash table: **O(1) average** per lookup, though O(1) is not guaranteed in every case.
- If there are `q` lookup queries after building the index, the total cost of sequential search can be **O(qn)**; with the index, the average cost is **O(n + q)**, excluding index updates.

For very small datasets or a single search, building an index may not be worthwhile. For many ID queries on a large dataset, an index is usually beneficial. Because the ID is the map key, the example assumes **each customer has a unique ID**; if duplicate IDs exist, constructing the map retains the last occurrence's value and must be handled according to business requirements.

The example also highlights a new responsibility: **two places storing the same information must always stay synchronized**. If you delete a customer from the list but forget to delete the corresponding key from the map, the data can become inconsistent.

## 7. Evaluating Cost in Time and Memory

When we say an operation has complexity **O(n)**, we are describing how the step count grows with input size `n`, **not stating exact runtime in seconds**. **O(...)** notation is typically used to express an asymptotic upper bound; in the table below, the values are typical costs under the stated assumptions.

| Structure / operation | Typical time cost | Conditions, trade-offs |
| --- | --- | --- |
| Dynamic array: index access | **O(1)** | Valid index is already known |
| Dynamic array: traverse/search arbitrary value | **O(n)** | No value index available |
| Dynamic array: append at end | **O(1) amortized** | Occasionally must reallocate and copy |
| Dynamic array: insert/delete at front or middle | **O(n)** | Typically requires shifting elements |
| Singly linked list: insert at head | **O(1)** | Already holds reference to head |
| Linked list: search by value | **O(n)** | Must traverse nodes |
| Stack: push/pop | **O(1)** | Using suitable implementation; dynamic array push may be amortized |
| Queue: enqueue/dequeue | **O(1)** | E.g., implemented with deque or linked list with head/tail |
| Hash table: lookup/insert/delete by key | **O(1) average** | Can degrade with many collisions; uses extra memory |
| Balanced BST: search/insert/delete | **O(log n)** | Can be **O(n)** if unbalanced |
| Binary min-heap: peek minimum | **O(1)** | Only extreme element at root is guaranteed |
| Binary min-heap: insert/extract minimum | **O(log n)** | Must restore heap property |
| Graph: BFS/DFS with adjacency list | **O(V + E)** | Visits vertices and edges; `V` vertices, `E` edges |

A few important concepts:

- **O(1):** Step count does not grow with `n` under the model being considered.
- **O(log n):** Input size grows many times over while step count increases slowly, as in searching a balanced search tree.
- **O(n):** May need to examine a large fraction of the elements.
- **O(n log n), O(n²):** Commonly seen in certain sorting algorithms and pairwise processing, not the default cost of every structure.
- **Average, worst-case, and amortized** are three different perspectives. For instance, appending to a dynamic array is usually fast but occasionally must expand storage; over a long sequence of operations, the amortized average cost remains O(1).

Complexity does not tell the whole performance story. In practice, there are also **auxiliary memory**, memory contiguity, allocation overhead, cache friendliness, data characteristics, and the cost of keeping multiple structures synchronized. Therefore, choose based on the **most frequent operations** and benchmark with representative data when performance truly matters.

## 8. Process for Choosing a Data Structure for a New Problem

**Step 1 — Identify the dominant operations.** Does the problem read by index, look up by key, insert in the middle, retrieve the newest item, retrieve the earliest item, retrieve an extreme value, or traverse relationships?

**Step 2 — Clarify the rules that must hold.** Is sorting needed? Are duplicate keys allowed? Is FIFO/LIFO order mandatory? Are there parent–child relationships, many-to-many relationships, or cyclic dependencies?

**Step 3 — Estimate scale and frequency.** How large is `n`? Read-heavy or write-heavy? Is an extra O(n) memory index worth trading off to save time across thousands of queries?

**Step 4 — Compare time and memory.** Do not only ask which structure searches fastest, but also which updates easily, traverses in the right order, and uses acceptable memory.

**Step 5 — Choose an implementation and verify invariants.** For example, a queue implemented with a deque has a different cost from a queue implemented with a list repeatedly popping from the front. Verify behavior with empty cases, single-element cases, duplicate keys, repeated insertions/deletions, and large datasets.

For example, building a task intake component:

- If all tasks are processed in arrival order, a **queue** is the direct choice.
- If tasks have urgency levels and the most urgent task is always taken next, use a **priority queue** implemented with a heap.
- If tasks must also be looked up/edited quickly by ID, maintain an additional **map by ID** and design a mechanism to keep it consistent with the queue/heap.

### Pitfalls to Avoid

1. **“Arrays have O(1) access, so finding any element is O(1).”** False: knowing a position is different from knowing a value; searching for an unindexed value is typically O(n).
2. **“Hash tables are always O(1).”** False: O(1) is the typical average under suitable assumptions; collisions and adverse cases can slow them down.
3. **“Linked lists insert anywhere in O(1).”** Incomplete: you must already hold a reference to the right position; finding the position can be O(n).
4. **“A heap has all elements sorted.”** False: a heap only guarantees the priority relation between parent and children.
5. **“Just pick the fastest structure.”** There is no fastest structure for every operation. You must also weigh memory, ordering rules, and maintenance cost.

## 9. Self-Check

**Question 1.** An application needs to read the `i`-th element of a sequence by index millions of times. Which structure is a simple, suitable candidate?

**Question 2.** A system stores 500,000 accounts and frequently queries exact matches by unique account ID. Why should a map be considered in addition to a list?

**Question 3.** Which principles fit an “Undo most recent action” feature and a document print queue, respectively?

**Question 4.** A scheduler always wants to pick the job with the highest priority. Why might a heap be better suited than scanning the entire list each time?

**Question 5.** If adding a hash table index for fast lookup, what costs and constraints must the system account for?

<details>
<summary>Answer hints</summary>

1. **Array / dynamic array**, because accessing by a known index is typically O(1).
2. Sequential lookup can be O(n) each time; an ID map can achieve O(1) average per lookup after building the index, trading off memory and maintenance work.
3. **Stack (LIFO)** for undo, **queue (FIFO)** for the print queue.
4. A heap exposes the priority element at the root (O(1) peek, typically O(log n) extraction); scanning a list to find the extreme value is typically O(n) each time.
5. Additional memory, index construction time, handling duplicate keys/collisions, and synchronizing insertions, deletions, and updates across representations.

</details>

## Takeaways

**A data structure is a way of arranging data so that a set of operations becomes correct and reasonably priced.** To make good choices, start with “what does the system need to do with the data, and how often?”, then cross-check **invariants**, **time**, and **memory**. Subsequent lessons will go deeper into each structure, its implementation, and how to analyze operation complexity.
