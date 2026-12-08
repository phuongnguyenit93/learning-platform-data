# Linear, Hierarchical, Graph, and Composite Structures

When designing a program, the question is not only **where to store data** but also **how elements relate to one another** and **which operations need to be fast**. A to-do list, a directory tree, a road map, and a cache may all hold objects, yet require very different relationships and access patterns.

This lesson belongs to the **Overview** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. Within the foundational scope covering arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, we will group structures by data relationship, identify the **invariants** to maintain, and compare **time–memory** costs to select the right structure for a problem.

## 1. The Big Picture

A **data structure** specifies how data is organized and stored to support operations such as reading, searching, inserting, deleting, and traversing. Structures can be viewed in four main groups:

| Group | Primary relationship | Representatives | Common problems |
| --- | --- | --- | --- |
| **Linear** | Elements follow a before–after order along a sequence | Arrays, linked lists; stacks and queues are operation policies commonly built on linear structures | Sequential data, action history, waiting queues |
| **Hierarchical** | Parent–child relationships starting from a root | Trees, binary search trees, heaps, tries | Directories, categorization, indexes, priority queues |
| **Graph** | A vertex can relate to many vertices, possibly forming cycles | Directed/undirected, weighted/unweighted graphs | Social networks, routes, dependency relationships |
| **Composite** | Multiple structures combined to serve multiple access goals | Adjacency lists, LRU caches, B+ tree indexes | Fast lookup while preserving order, traversing relations, range scans |

**The groups are not completely disjoint.** A tree is also a special case of a graph: if parent–child orientation is dropped, a tree is a connected acyclic graph. A heap is commonly stored in an array while obeying a binary-tree relation. A hash table (`hash map`) primarily organizes a **key → value** relationship and is not fully captured by “linear”, “hierarchical”, or “graph”; it is very often used standalone or as a component of composite structures.

### 1.1. Distinguishing Storage Structures and Operation Policies

A **stack** specifies *last in, first out* (LIFO); a **queue** specifies *first in, first out* (FIFO). These are **abstract data types** (ADTs): they describe required behavior, while implementations may use dynamic arrays, linked lists, or circular buffers. In contrast, arrays and linked lists describe more concretely how elements are arranged.

For instance, a queue using an array and repeatedly removing the front element can cost `O(n)` each time because elements must be shifted; a queue using a circular buffer or deque supports front removal in `O(1)`. **For the same ADT, different implementations can lead to different complexities.**

### 1.2. Complexity Notation

- `n`: number of elements in the structure; `V`: number of vertices and `E`: number of edges in a graph.
- `h`: height of a tree; `L`: key length, such as the number of characters looked up in a trie.
- `O(1)`: cost does not grow with data size; `O(log n)`: grows slowly; `O(n)`: grows linearly; `O(V + E)`: depends on both vertices and edges.
- **Average/expected** does not mean **worst-case**. For example, hash table lookup typically has expected `O(1)` when the hash function and collision handling are suitable, but can degrade to `O(n)`.
- **Amortized** allows some individual operations to be more expensive while keeping the total cost over many operations low; for example, appending to a dynamic array is typically `O(1)` amortized even though it occasionally reallocates and copies `O(n)` elements.

Time is only part of the choice. Structures with extra pointers, index tables, or reserved space often trade **memory** for speed. Beyond Big-O notation, you must also consider memory locality (*cache locality*), concurrency, and actual data scale.

## 2. Linear Structures: Organized Along a Sequence

In a linear structure, each element has a position in a sequence. Before–after ordering is central, though elements do not necessarily occupy contiguous memory.

### 2.1. Arrays and Dynamic Arrays

Example list of scores:

```text
Index:     0    1    2    3
Value:    [7,   9,   6,   8]
```

In the standard array model, elements are laid out contiguously by index. Hence `scores[2]` is accessed directly in `O(1)`. Dynamic arrays such as Python's `list` or Java's `ArrayList` also automatically expand capacity when needed.

**Key invariants:** indexes from `0` to `n - 1` determine the exact order and positions of elements; the count of active elements does not exceed allocated capacity. When inserting in the middle, elements after the insertion point must be shifted to preserve order.

| Dynamic array operation | Typical cost | Why? |
| --- | --- | --- |
| Read/write at valid index | `O(1)` | Computes location directly |
| Traverse or search value in unsorted array | `O(n)` | May have to inspect every element |
| Append at end | `O(1)` amortized | Occasionally expands and copies all elements |
| Insert or delete in middle/front | `O(n)` | Must shift remaining elements |

**Use when:** frequently accessing by position, processing data in batches, minimizing pointer overhead, and leveraging memory locality. If data is sorted, binary search can reach `O(log n)` on an array, though ordered insertion still typically takes `O(n)`.

### 2.2. Linked Lists

A singly linked list connects each node to the next node:

```text
head → [A | next] → [B | next] → [C | null]
```

A doubly linked list adds a `prev` link, allowing traversal in both directions. Nodes do not need to sit next to each other in memory.

**Key invariants:** `head` points to the first node or `null` if empty; links must form the exact chain of nodes in order without losing nodes; in a doubly linked list, `node.next.prev == node` and `node.prev.next == node` must hold for existing links.

If you **already have a pointer to the node right before the edit position**, inserting a node immediately after it takes `O(1)`; deleting the node immediately after it also takes `O(1)` in a singly linked list. However, **finding a position or an element by value is still `O(n)`**. Deleting a known node in a singly linked list usually also requires knowing its predecessor. A doubly linked list is more convenient for unlinking a node you already hold a reference to, at the cost of extra pointers and link updates.

**Use when:** frequently inserting, detaching, or moving nodes already identified. If the main requirement is fast `items[i]`, an array is usually better because a linked list must walk node by node (`O(n)`).

### 2.3. Stacks and Queues: The Difference Lies in the Removal Rule

```text
Stack (LIFO):                       Queue (FIFO):

push A → push B → push C            enqueue A → B → C
              ┌───┐                 front → [A][B][C] ← back
top →         │ C │                 dequeue returns A first
              │ B │
              │ A │
              └───┘
pop returns C first
```

With a stack, only the top is where `push`, `pop`, and `peek` operate. With a queue, elements are added at the back and removed from the front. These two rules are **behavioral invariants**: if violated, the structure no longer fulfills its LIFO/FIFO contract.

Python example:

```python
from collections import deque

# Stack: action history, LIFO
history = []
history.append("enter title")
history.append("edit description")
last_action = history.pop()       # "edit description"

# Queue: pending jobs, FIFO
jobs = deque(["job-A", "job-B"])
jobs.append("job-C")
next_job = jobs.popleft()        # "job-A"
```

With this implementation, appending/popping at the end of `list` for a stack is `O(1)` amortized; both ends of `deque` for a queue are `O(1)` per operation. **Do not use `list.pop(0)` for large queues in Python** because removing from the front of the list shifts the remaining elements, costing `O(n)`.

Typical applications:

- **Stack:** undo, function call stack, iterative depth-first search (DFS), bracket matching.
- **Queue:** handling requests in arrival order, breadth-first search (BFS), job pipeline simulation.
- **Deque:** supports insertion/removal at both ends, useful for sliding windows and certain schedulers.

## 3. Hierarchical Structures: Parent–Child Relationships

A **tree** represents nodes organized in levels. In a rooted tree, the root has no parent, every other node has exactly one parent, and the path from the root to any node is unique.

```text
             A (root)
           /         \
          B           C
        /   \
       D     E
```

Here `A` is the parent of `B` and `C`; `B` is the parent of `D` and `E`; `C`, `D`, and `E` are leaves. When measuring height by the **number of edges** on the longest path from root to leaf, the tree shown has height `h = 2`.

**General invariants:** there are no cycles in parent–child links, and no child node has two parents within the same tree. Adding an edge that creates a cycle or assigning the same node to two parents breaks the tree model; when a problem permits multiple parents, the relationship usually fits a graph better.

### 3.1. Tree Variants Solve Different Goals

| Structure | Specific invariant | Strengths | Notes |
| --- | --- | --- | --- |
| **General hierarchical tree** | Each node has at most one parent; no cycles | Represents folders, org charts, categories | Does not automatically guarantee fast value search |
| **Binary Search Tree (BST)** | Left subtree keys are smaller and right subtree keys are larger than node key, under chosen duplicate-key rule | Key-ordered search/insert/delete in `O(h)` | If completely skewed, `h = O(n)`; balanced trees keep `h = O(log n)` |
| **Binary min/max-heap** | Complete binary tree; parent has priority no greater / no smaller than children | Peek highest-priority element `O(1)`; insert/extract `O(log n)` | Does not guarantee all elements are sorted |
| **Trie** | Path from root encodes key prefix | Character-by-character key/prefix lookup, typically `O(L)` if child lookup is efficient | Can consume substantial memory for nodes and branches |

**BSTs and heaps are not interchangeable just because both are binary trees.** A BST has a left/right branch ordering condition for key search. A min-heap only ensures a parent's key is no greater than its children's keys, placing the minimum at the root; finding an arbitrary element in a heap can still take `O(n)`.

Example min-heap stored in an array:

```text
            2
          /   \
         5     3
        / \   /
       9   7 8

Array: [2, 5, 3, 9, 7, 8]
```

With 0-based indexing, the node at `i` has its left child at `2*i + 1` and right child at `2*i + 2` when those indexes exist. This heap uses `O(n)` memory, peeks the minimum at the root in `O(1)`, and inserts or extracts the minimum in `O(log n)`; building a heap from an array via bottom-up `heapify` can achieve `O(n)`.

### 3.2. Tree Traversal and Cost

Depth-first search (DFS) follows a branch before moving to another; for binary trees, common variants are **preorder**, **inorder**, and **postorder**. Breadth-first search (BFS / level-order) proceeds level by level from top to bottom, usually using a queue.

If each node is visited once, total tree traversal time is `O(n)`. Recursive DFS uses the call stack along depth, requiring up to `O(h)` auxiliary memory; BFS can hold an entire level in the queue, needing up to `O(n)` auxiliary memory in the worst case. Thus, both traversals take `O(n)` time yet have different memory behaviors.

**Example of choosing a tree:** a directory structure with root, subdirectories, and child files is a natural hierarchy. However, if a document belongs to multiple independent groups or has cross-references, a single-parent model can no longer express all the information.

## 4. Graphs: Relationship Networks That Need Not Be Hierarchical

A **graph** consists of a vertex set `V` and an edge set `E`. Edges represent relationships between vertices. Unlike a tree, a vertex can connect to many vertices, multiple paths may exist between two vertices, and cycles can occur.

Example of two-way path relationships:

```text
    A ─── B
    │     │
    C ─── D

E = {A-B, A-C, B-D, C-D}
```

Several properties must be decided **before** choosing a storage representation:

- **Directed or undirected:** `A → B` does not necessarily allow `B → A`; two-way roads allow both.
- **Weighted or unweighted:** edges may carry costs such as distance, time, or price.
- **Cyclic or acyclic:** road networks often have cycles; directed acyclic graphs (DAGs) fit dependencies and execution ordering.
- **Sparse or dense:** if the edge count is small relative to `V²`, the graph is sparse; if many vertex pairs have edges, the graph is dense. This property strongly affects representation choice.

### 4.1. Adjacency List and Adjacency Matrix

Two common representations:

**Adjacency list** stores the neighbors of each vertex:

```text
A: [B, C]
B: [A, D]
C: [A, D]
D: [B, C]
```

**Adjacency matrix** stores a cell for each vertex pair; `1` indicates an edge:

```text
    A B C D
A   0 1 1 0
B   1 0 0 1
C   1 0 0 1
D   0 1 1 0
```

| Criterion | Adjacency list | Adjacency matrix |
| --- | --- | --- |
| Memory | `O(V + E)` | `O(V²)` |
| List neighbors of `u` | `O(deg(u))` | `O(V)` |
| Check edge `u → v` | `O(deg(u))` when stored as list; expected `O(1)` if using hash set | `O(1)` |
| Best suited for | Sparse graphs, frequent neighbor iteration | Dense graphs, fast pair-edge checks needed |

In an undirected graph, each edge typically appears **twice** in the adjacency list (`u` contains `v`, `v` contains `u`) and the adjacency matrix is symmetric. In a directed graph, only edges in the given direction are recorded. This is a **representation invariant** to preserve when updating data.

### 4.2. Traversing and Pathfinding on Graphs

**BFS** uses a queue and traverses by edge distance from the start vertex. On an **unweighted** graph (or when all edges have equal cost), BFS finds a path with the **fewest edges**. **DFS** uses a stack or recursion and suits exploring connected components, detecting cycles, and supporting topological sorting on a DAG.

Because graphs can contain cycles, traversals must record visited vertices to prevent infinite loops. Below is BFS returning a shortest path by edge count:

```python
from collections import deque

def shortest_path_unweighted(graph, start, goal):
    queue = deque([start])
    previous = {start: None}  # Marks visited and stores predecessor

    while queue:
        current = queue.popleft()
        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = previous[current]
            return list(reversed(path))

        for neighbor in graph.get(current, []):
            if neighbor not in previous:
                previous[neighbor] = current
                queue.append(neighbor)

    return None  # No path exists

graph = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "D"],
    "D": ["B", "C"],
}

print(shortest_path_unweighted(graph, "A", "D"))
# ['A', 'B', 'D']
```

With an adjacency list, BFS and DFS both take `O(V + E)` time when traversing the entire graph, and use up to `O(V)` auxiliary memory for the visited set/traversal structure. In the example, the `previous` dictionary both marks visited vertices and stores path-reconstruction info. Neighbor order can cause BFS to select **a different shortest path** when multiple answers share the same edge count.

**Do not apply BFS shortest-path conclusions to arbitrarily weighted graphs.** With non-negative weights, a common choice is Dijkstra combining an adjacency list with a min-heap priority queue; with a binary heap, a common implementation has complexity `O((V + E) log V)` under standard assumptions. Negative edge weights require different algorithms or additional conditions.

## 5. Composite Structures: Combining Multiple Strengths

Many problems require two or more properties simultaneously, such as “fast lookup by ID” **and** “know which item has gone unused longest”. A single structure may not satisfy both goals well. In that case, we combine multiple structures while **keeping them synchronized through shared invariants**.

| Combination | Components | Goal of the combination |
| --- | --- | --- |
| **Adjacency list** | Array/map of vertices + list or set of adjacent vertices | Look up neighbors and traverse sparse graphs without creating a `V²` matrix |
| **LRU cache** | Hash table + doubly linked list | Look up item by key and update most-recently-used position in expected `O(1)` |
| **Dijkstra** | Graph stored as adjacency list + min-heap + distance table | Traverse edges while always picking the vertex with smallest tentative distance |
| **Trie with child map** | Prefix tree + hash table at nodes | Follow characters without preallocating a large array for every possible character |
| **B+ tree** | Multi-way balanced search tree + links between leaf nodes | Key lookup and ordered range data scans |

### 5.1. Example: LRU Cache

Suppose a cache holds at most **3** items and must evict the **Least Recently Used** item:

```text
put(A), put(B), put(C)  →  C ↔ B ↔ A
get(A)                 →  A ↔ C ↔ B
put(D)                 →  D ↔ A ↔ C   (evict B)

                         ↑ most recent       ↑ oldest
```

Using only a hash table lets us look up items by key quickly, but does not immediately tell us which item was least recently used. Using only a linked list updates order quickly when holding a node, but requires scanning node by node to find a key. Combining both:

1. **Hash table** stores `key → reference to node` in the list.
2. **Doubly linked list** orders nodes by usage time; head is newest, tail is oldest.
3. When `get(key)` succeeds, find the node via the hash table, then detach and move it to the head.
4. When inserting beyond capacity, remove the tail node and simultaneously delete its key from the hash table.

**Dual invariants:** every key in the hash table must point to exactly one node currently in the list; every node in the list must have a corresponding hash table entry; node positions reflect usage order. Updating only one of the two components can cause the cache to return evicted data or evict the wrong item.

Hash table lookup is expected `O(1)`, and moving/detaching a known node in a doubly linked list is `O(1)`, so `get` and `put` in a standard LRU cache are **expected `O(1)`**, with `O(capacity)` memory for both the hash table and nodes/links.

### 5.2. Combining Does Not Automatically Make Everything Faster

Every additional index must be updated whenever data changes. For instance, using a min-heap to pick the highest-priority task is convenient, yet if you also need to delete an **arbitrary** task by ID, a plain heap cannot locate that task's position in `O(1)`. You can add an `ID → heap index` map or use lazy deletion; both introduce new invariants to maintain.

Design rule: **only combine when operation requirements truly demand it**, and document which data is duplicated, which component is the source of truth, and which updates must happen together.

## 6. Comparing Complexities to Choose

The table below describes typical operations. Values depend on the assumptions stated in each row; they are not performance guarantees across every library or implementation.

| Structure / implementation | Strongest operations | Disadvantages or conditions | Memory |
| --- | --- | --- | --- |
| **Dynamic array** | Index access `O(1)`; append `O(1)` amortized | Unsorted value search `O(n)`; middle insert/delete `O(n)` | `O(n)` elements plus reserved capacity |
| **Linked list** | Insert/unlink after known node `O(1)`; with doubly linked list, unlink known node `O(1)` | Search by value or position `O(n)` | `O(n)` nodes and pointers |
| **Properly implemented stack / queue** | `push/pop` or `enqueue/dequeue` `O(1)` amortized/`O(1)` | Not optimized for arbitrary access | `O(n)` |
| **Hash table** | Key lookup/insert/delete expected `O(1)` | Worst case can be `O(n)`; does not maintain sorted key order | `O(n)` on average based on item count and table capacity |
| **Balanced BST** | Search/insert/delete `O(log n)` | Unbalanced BST can degrade to `O(n)` | `O(n)` |
| **Binary min-/max-heap** | Peek top `O(1)`; insert/extract top `O(log n)` | Arbitrary element search `O(n)` | `O(n)` |
| **Graph – adjacency list** | BFS/DFS traversal `O(V + E)`; efficient neighbor listing | Edge check with plain list `O(deg(u))` | `O(V + E)` |
| **Graph – adjacency matrix** | Edge check `O(1)` | List neighbors `O(V)`; wastes space on sparse graphs | `O(V²)` |

Do not compare only a single Big-O number: identify **which operations happen most**, **what scale is realistic**, **whether ordering is required**, **how much memory is acceptable**, and **whether worst-case bounds matter**. For example, a list of a few dozen elements can use a simple array more effectively than a complex pointer-based structure, even though array middle insertion costs `O(n)`.

## 7. From Problem Requirements to the Right Structure

You can make decisions using four questions in order:

1. **What is the data relationship?** An ordered sequence, a single-parent hierarchy, a multi-relation network, or a key–value mapping?
2. **What are the dominant operations?** Position access, append, remove front, lookup by ID, get highest priority, pathfinding, or range scan?
3. **Which invariants must hold?** LIFO/FIFO, acyclic parent–child, BST ordering, heap property, undirected edge symmetry, or map–list synchronization?
4. **Which trade-offs are acceptable?** Average vs. worst-case time, pointer/index memory, update cost, and implementation complexity?

Consider a **learning platform** with lessons, learners, and background jobs:

| Need | Suggested structure | Explanation |
| --- | --- | --- |
| Display lessons in order within a chapter | Dynamic array | Fast sequential iteration and index-based element access |
| Organize chapter → section → lesson with each item under one parent | Tree | Clearly expresses hierarchical structure |
| Express “learn A before B” where one lesson has multiple prerequisites | Directed graph; DAG if dependency cycles are disallowed | Prerequisite relations can merge multiple branches, no longer forming a tree |
| Look up lesson info by lesson ID | Hash table | Expected `O(1)` lookup by key |
| Process incoming grading requests to the server sequentially | Queue | Preserves FIFO order of pending jobs |
| Pick the task with the earliest scheduled runtime | Min-heap / priority queue | Smallest priority at top; insert and extract top in `O(log n)` |
| Keep recently accessed lessons fast to retrieve | LRU cache (map + doubly linked list) | Supports fast lookup and eviction of least recently used items |

The important lesson of this example is that **a single system may need multiple structures**, each solving a specific relationship or operation group. A single structure for all data is rarely a good decision.

## 8. Common Misconceptions

1. **“Linear structures always have contiguous memory.”** False: arrays are usually contiguous, while linked lists use nodes connected by references.
2. **“Every tree searches in `O(log n)`.”** False: general hierarchical trees have no ordering condition; a skewed BST can have height `O(n)`; only balanced BSTs keep search paths at `O(log n)`.
3. **“A heap is a sorted array.”** False: a heap only guarantees priority ordering between parent and children; it does not guarantee the entire array is sorted.
4. **“Using a hash table is always `O(1)`.”** False: that is typically expected cost, depending on the hash function, load factor, and collisions; worst case can be `O(n)`.
5. **“BFS always finds the cheapest path.”** False: BFS optimizes edge count on unweighted graphs or equal-cost edges; varying weights require choosing an appropriate algorithm.
6. **“Adding a secondary index comes for free.”** False: every index costs memory, requires consistent updates, and can complicate write operations.
7. **“A node with two parents is still an ordinary tree.”** False in the basic rooted-tree model; multi-parent relationships require a graph model or specialized representation.

## 9. Key Takeaways

- **Linear** focuses on element ordering; arrays optimize index access, linked lists ease link edits at known nodes, and stacks/queues constrain insertion and removal.
- **Hierarchical** focuses on parent–child relationships; BSTs use ordering for key search, heaps use priority to retrieve the top item, and general trees simply model structure.
- **Graphs** describe general relationships, including multiple paths and cycles; storing via adjacency list or adjacency matrix must match sparsity/density and query patterns.
- **Composite** structures satisfy multiple requirements by combining structures; benefits stay reliable only when all invariants across components are maintained.

When encountering a new problem, describe the data relationships, list operations to optimize, identify invariants, and estimate both time and memory. That is the basis for choosing a data structure with sound reasoning rather than by familiar name.
