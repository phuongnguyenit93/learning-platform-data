# Terminology Map: Element, Node, Link, Key, and Index

When studying data structures, the same object may be called an **element** in an array, reside inside a **node** of a linked list, be looked up via a **key** in a hash table, or relate to another object via a **link** in a graph. These words denote different roles; using them interchangeably leads to misunderstandings about access, updates, and complexity evaluation.

This lesson belongs to the **Overview** section of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The aim is to build foundations for reading, designing, and choosing arrays, linked lists, stacks, queues, hash tables, and graphs. Beyond definitions, we will connect each term to operations, invariants, and time/memory costs.

## 1. Overview: Five Different Questions

| Term | Answers the question | Typical example | Thing to remember |
| --- | --- | --- | --- |
| **Element** | Which data belongs to the collection? | The number 20 in array `[10, 20, 30]` | Refers to stored data or an item of a collection; does not specify memory layout. |
| **Node** | Which unit represents a position/object in a structure? | A node holding value 20 and a reference to the next node | A node can contain data alongside structural metadata like references. |
| **Link / Edge** | How do nodes connect to one another? | The **next** reference in a list; edge `A → B` in a graph | Can be a reference in an implementation or a logical relation in a model. |
| **Key** | Based on which identifier do we look up an item? | Product ID `"SP-02"` in a hash table | Keys identify/look up items; they are not automatically positions. |
| **Index** | At what position does an item lie, or what auxiliary structure leads to it? | Position 1 in an array; a lookup index in a database | Meaning depends on context: sequence position differs from an indexing structure. |

One way to remember is to split them into three layers:

- **Data:** the element or value being managed.
- **Organization and relationships:** nodes together with links forming the shape of the structure.
- **Access:** an index locates by position; a key locates by identifier. One structure can use both.

These are **conceptual roles**, not five always-separate kinds of objects. For instance, an entry in a hash table may be called an element of the table, contain a key–value pair, and be implemented as a node in a collision-resolution list.

## 2. Element: What Is Being Stored?

An **element** is a data item belonging to a collection of items. Depending on the structure, an element can be a number, string, object, key–value pair, or reference to an object.

~~~text
Scores array:
Index       0    1    2
           ┌────┬────┬────┐
Element    │ 10 │ 20 │ 30 │
           └────┴────┴────┘
~~~

In the figure, **20 is an element** and **1 is the index** of the slot currently holding 20 (under 0-based convention). If an array contains two elements equal to 20, the two occurrences are still two distinct element positions; **value equality does not mean the same position**.

The term “element” also appears in other structures:

- For a **stack**, the element at the top is the item removed first under *last in, first out* (LIFO).
- For a **queue**, the element at the front is the item removed first under *first in, first out* (FIFO).
- For a **hash table**, an entry can be viewed as an element of the set of key–value pairs.
- For a **graph**, “element” is generic; when speaking precisely about structure, **vertex/node** and **edge** are usually used.

Key point: knowing a value is an “element” is not enough to infer how fast it can be found. Accessing the *i*-th element of an array is typically O(1), whereas finding an element with **value** equal to 20 in an unsorted array usually requires an O(n) scan.

## 3. Node: Structural Unit Holding Data and Relationships

A **node** is a building unit used to represent structures such as linked lists, trees, or graphs. In a singly linked list, a node typically holds two components:

1. **value/data:** the value or object to store.
2. **next:** a reference to the next node, or null/empty if at the end.

~~~text
head
 │
 ▼
┌───────────┐      ┌───────────┐      ┌───────────┐
│ value: A  │      │ value: B  │      │ value: C  │
│ next: ────┼─────►│ next: ────┼─────►│ next: ∅   │
└───────────┘      └───────────┘      └───────────┘
~~~

The figure above has **three nodes**. A, B, and C are the **element values** held by the nodes; the arrows are links. The variable **head** points to the first node, and is not a new element.

Do not equate a **node** with its **value**: two distinct nodes can still hold the same value A. Replacing a node or changing links alters the shape of the list even when values inside the nodes stay unchanged.

The node concept also varies by structure type:

- **Doubly linked list:** a node can have both **prev** and **next**.
- **Tree:** a node can hold references to child nodes and sometimes a parent node; the top node is called the **root**.
- **Graph:** a node is usually called a **vertex**. A vertex can be identified by an ID and connected via an adjacency list or adjacency matrix; an object with a **next** field is not required.

Thus, “a node has a `next` field” describes **one linked-list implementation**, not a universal definition of every node.

## 4. Link: Connection Between Nodes

In a **linked list**, a link is typically a **reference/pointer** stored inside a node. It allows stepping from the current node to another node.

~~~text
Singly linked list:  A ──next──► B ──next──► C
Doubly linked list:  A ◄──────► B ◄──────► C
Directed graph:      A ───────► B
Undirected graph:    A ──────── B
~~~

In a **graph**, the corresponding relationship is properly called an **edge**. An edge can be directed or undirected, and can carry a weight (e.g., travel time from A to B). An edge is a **relationship in the model**; edge storage may use an adjacency list, a set of vertex pairs, or a matrix, so it is not necessarily a physical pointer.

Links determine what can be traversed directly. If you already hold a reference to a node in a singly linked list, you can step to the next node via **next**; however, reaching the *k*-th node from **head** usually requires following links, taking O(k), up to O(n).

### Link Invariants

An **invariant** is a condition that must be preserved so the structure stays valid after every operation. Examples:

- In an **acyclic** singly linked list, links from **head** must lead to a chain of nodes ending with **next = null**.
- When inserting node X between A and B, ensure **A.next → X** and **X.next → B**. Missing either one can break the chain or lose access to B.
- In a doubly linked list, if **A.next = B** then generally **B.prev = A** must hold.
- In a graph explicitly managing a vertex set, edge endpoints must be valid vertices according to that graph's rules.

Structures such as circular lists or cyclic graphs **intentionally contain cycles**; the invariant “must reach a null node” does not apply to them. Always state the structure type before checking invariants.

## 5. Key: Identifier Used for Lookup

A **key** is a value used to identify and look up an entry in a mapping (*map/dictionary*). Each key is unique **within a given map** under that map's key-comparison rule; corresponding values may repeat.

~~~text
Map: product ID  ──► stock
     "SP-01"     ──► 10
     "SP-02"     ──►  5
     "SP-03"     ──► 10

Key: "SP-02"        Value: 5
~~~

In the example, **"SP-02" is the key** and **5 is the value**. Value 10 appearing twice is valid because it is attached to two distinct keys.

In a **hash table**, a hash function turns the key into a hash code, from which the implementation determines a slot or **bucket** to locate the entry. Two different keys **can land in the same bucket**; this is called a *hash collision*. The hash table still distinguishes them using key equality and collision resolution.

~~~text
Key "SP-01" ─► hash function ─► bucket 2 ─► compare key ─► value 10
Key "SP-02" ─► hash function ─► bucket 5 ─► compare key ─► value  5
~~~

Do not infer that **key = hash code = bucket index**: those are three different things. The key is identifying data supplied by the program; the hash code is a computed result; the bucket index is an internal organizational detail of a hash table implementation.

Practical notes:

- A key generally needs to stay stable while used for lookup. In hash-based structures, mutating parts of a key involved in hashing/equality after insertion can break retrievability.
- Storing the same key again in a map usually **updates/replaces** the old value depending on the API; it does not create two independent entries with the same key.
- A **primary key** in a database and a **key** in a map share the idea of identification, though each system has its own rules and constraints.

## 6. Index: Position or Search-Supporting Structure

The word **index** has at least three distinct usages to tell apart.

### 6.1. Positional Index in an Array / Sequence

For an array using 0-based indexing:

~~~text
Value:      [  A  ,  B  ,  C  ]
Index:         0     1     2
~~~

**Index 1** means “the second position”, not “the element with ID 1”. Inserting an element at the front of the sequence shifts subsequent positions:

~~~text
Before insert:   [A, B, C]      B is at index 1
After insert:    [X, A, B, C]   B is at index 2
~~~

Direct positional access allows arrays to typically read/write items at valid indexes in O(1). However, inserting/deleting in the middle of a dynamic array usually requires shifting items, costing O(n). Most popular languages start at 0, though you should not assume every API does.

### 6.2. Bucket Index Inside a Hash Table

A hash table implementation may use a **bucket index** to locate the storage region for an entry. This index depends on table capacity and internal layout; when the table resizes and redistributes entries, a key's bucket can change **even though the key itself is unchanged**. Application code should normally rely only on the key-lookup API.

### 6.3. Lookup Index in a Database

In databases, “creating an index on the product ID column” usually means **building an auxiliary structure** (such as a B+ tree) to speed up queries in suitable cases. It is not synonymous with fetching the *i*-th element of an array. Auxiliary indexes consume extra memory and incur maintenance cost when data changes.

**Rule of thumb:** “which item in order?” usually refers to a **positional index**; “which item has this ID?” refers to a **key**; “which structure enables fast search?” may refer to a **search index**.

## 7. A Running Example: Managing Products

Suppose a store manages products with **SKU**, **name**, and **stock count**. The same data can appear in multiple structures:

~~~python
products = [
    {"sku": "SP-01", "name": "Pen", "stock": 10},
    {"sku": "SP-02", "name": "Notebook", "stock": 5},
]

# Array/list: index 1 locates the second element.
second_product = products[1]
assert second_product["sku"] == "SP-02"

# Dictionary (typically implemented via hash table):
# SKU serves as the key, and the product object serves as the value.
by_sku = {product["sku"]: product for product in products}
notebook = by_sku["SP-02"]
assert notebook["name"] == "Notebook"

# Singly linked list: node holds data and next reference.
class Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node

head = Node(products[0], Node(products[1]))
assert head.next.value["sku"] == "SP-02"

# Recommendation graph: edge SP-01 -> SP-02 means
# when viewing SP-01, the system can recommend SP-02.
recommendations = {
    "SP-01": ["SP-02"],
    "SP-02": [],
}
~~~

Mapping each term in the example:

| Question | Answer | Role |
| --- | --- | --- |
| What is the second product object in **products**? | The object with SKU `"SP-02"` | **Element** of the list |
| Why can we read **products[1]**? | **1** identifies the second position | **Index** of the list |
| What does **head.next** point to? | The second node, holding object `"SP-02"` | **Node** and **link** |
| Why can we look up **by_sku["SP-02"]**? | String `"SP-02"` identifies the entry in the dictionary | **Key** |
| What does **recommendations["SP-01"]** containing `"SP-02"` mean? | There is a directed recommendation relation from SP-01 to SP-02 | **Edge** in the graph; SKUs are vertex IDs |

Note: in this Python example, **products** and **by_sku** share references to the same product objects. If you insert or delete a product in **products**, the dictionary **does not automatically add or remove the corresponding key**; the program must maintain synchronization if both are used for access. This is an application-level invariant.

## 8. Terms Related to Operations and Complexity

Even when the task is “find an element”, cost depends on the **access path**:

| Structure and task | Information used for access | Typical time complexity | Explanation |
| --- | --- | --- | --- |
| Array: read element at position *i* | **Index** | O(1) | Directly addressable when index is valid. |
| Unsorted array: find value *x* | **Element value** | O(n) | May need to compare every element. |
| Dynamic array: insert/delete in middle | **Index** | O(n) | Usually must shift elements after the affected position. |
| Singly linked list: find *i*-th node from start | **next link** | O(n) | Must step sequentially from **head**. |
| Linked list: insert after a **known** node | **Node reference** | O(1) | Only changes a few links; excludes time to find the node. |
| Hash table: look up value by key | **Key** | O(1) average/expected; can be O(n) worst case | Depends on hash distribution, collisions, and implementation. |
| Adjacency-list graph: full BFS/DFS traversal | **Vertices and edges** | O(V + E) | Each vertex/edge is processed a finite number of times; `V` vertices, `E` edges. |

The benchmarks above describe **common implementations and assumptions**, not guarantees for every library. Memory complexity matters too: arrays store data by position, linked lists usually need an extra reference per node, hash tables usually need spare capacity to manage buckets, and graphs can store edges via adjacency lists in O(V + E) or an adjacency matrix in O(V²).

Stacks and queues primarily describe **operation rules**: a stack has **push/pop** at the top; a queue has **enqueue/dequeue** at back/front. They can be implemented using arrays or linked lists, so “element” remains the data, while “node” or “front/back index” depends on the implementation.

## 9. Misconceptions to Avoid

| Misleading statement | Correct understanding |
| --- | --- |
| “A node is the value.” | A node is a structural unit; the value is the data held by the node. |
| “Every element has a node.” | Ordinary arrays manage elements by position; no separate node object is required. |
| “A key is an index.” | A key identifies an entry; a positional index locates an item in a sequence. A hash table may use a bucket index **internally**. |
| “Two equal hash codes mean the same key.” | Hash collisions can occur between two different keys; key equality must still be checked. |
| “Graph edges are always pointers.” | An edge is a logical relationship; storage can be an adjacency list, adjacency matrix, or another structure. |
| “Lookup by key and search by value have the same complexity.” | Key lookup in a hash table is typically O(1) average; value search in an unsorted array is typically O(n). |
| “Inserting one element does not affect old indexes.” | Inserting/deleting in a sequence can shift the indexes of many elements. |

## 10. Using Terminology Correctly When Solving Problems

When reading or designing a data structure, ask four questions in turn:

1. **What data needs to be stored?** Those are the values/elements: numbers, student records, products, or events.
2. **How are items organized and connected?** Are there nodes and links like a list/tree, or vertices and edges like a graph? Which invariants must be maintained?
3. **What information do we have for access?** If you know position *i*, use an index; if you know ID/SKU, use a key; if following relationships, traverse links/edges.
4. **Which operations happen frequently?** Positional access, key lookup, middle insertion, front/back removal, or relationship traversal? Then compare time and memory.

For example: “get the **third** student in the list” leans toward **index**; “get the student **with ID SV123**” leans toward **key**; “find all friends reachable from SV123” involves **graph vertices and edges**; “insert after the held node” involves **nodes and links**. Using exact terminology is the first step toward picking the right structure.

**Takeaways:** *Element* tells **what** is stored; *node* and *link* describe **how structural units connect**; *key* tells **which identifier** is used for lookup; *index* indicates **a position in a sequence** or **a lookup-supporting structure** depending on context. Always tie terminology to concrete operations and invariants instead of treating these terms as synonyms.
