# Learning Roadmap from Basic to Specialized Structures

## 1. Why Do We Need a Roadmap?

A data structure is not just a way to store values in memory. Each structure maintains certain **invariants** (conditions that must hold after every operation), provides specific **operations**, and trades off **execution time**, **memory usage**, and **implementation complexity**. For the same problem, choosing a different structure can turn a frequent operation from linear to nearly constant, or cause the system to spend memory without gaining any benefit.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, the goal is to build foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, while learning to analyze invariants, operations, and time/memory complexity to select the right structure. This **Overview** chapter lays out the learning order, milestone criteria for each stage, and how to connect concepts into the ability to solve real problems.

After this lesson, you should be able to:

1. Explain why linear structures should be studied before trees, heaps, graphs, and specialized structures.
2. For any structure, state its invariants, primary operations, and time and space costs.
3. Compare options based on **data access patterns** instead of merely memorizing names or single Big-O numbers.
4. Design a practice roadmap and recognize when you are ready to move to the next topic.

## 2. Knowledge Map: Learning by Dependency

~~~mermaid
flowchart TD
    A["Foundations: memory, Big-O, invariants"] --> B["Arrays and dynamic arrays"]
    B --> C["Linked lists"]
    B --> D["Stacks and queues"]
    C --> D
    B --> E["Hash tables: maps and sets"]
    D --> F["Trees: nodes, edges, traversals"]
    F --> G["Search trees and heaps"]
    D --> H["Graphs: representations, BFS, DFS"]
    E --> H
    F --> H
    E --> I["Specialized structures"]
    G --> I
    H --> I
~~~

The diagram shows a **recommended order**, not a rigid rule: for instance, you can study hash tables before linked lists. However, once you understand sequential storage, references between nodes, removal policies, and operation costs, more complex structures become much easier to reason about.

One way to divide the learning stages:

| Stage | Core content | Competency needed before moving on |
| --- | --- | --- |
| 0. Foundations | Memory model, Big-O, invariants | Can explain why a loop or operation costs O(n) |
| 1. Linear storage | Arrays, dynamic arrays, linked lists | Can distinguish index access from node linking/deletion |
| 2. Access policies | Stacks, queues | Can use LIFO/FIFO appropriately and implement them with underlying structures |
| 3. Key-based access | Hash maps, hash sets | Can explain hash functions, collisions, and expected cost |
| 4. Hierarchical and priority data | Trees, search trees, heaps | Can traverse trees, spot degeneration, and process extreme-priority items |
| 5. General relationships | Graphs | Can represent graphs, run BFS/DFS, and evaluate O(V + E) |
| 6. Specialized and integrated | Trie, DSU, LRU, Fenwick/segment tree (extension) | Can choose structures from query types and resource constraints |

## 3. Four Questions to Keep Throughout

**1. How is the data represented?** Dynamic arrays usually store references in a contiguous region; linked lists store nodes pointing to each other; hash tables map keys to storage slots; graphs can use adjacency lists or adjacency matrices. Representation determines access cost and auxiliary memory.

**2. Which invariants must be preserved?** A stack only allows insertion/removal at the top; a queue processes in first-in, first-out order; a binary search tree has ordering rules across branches; a min-heap requires a parent's key to be no greater than its children's keys. When writing an operation, prove or test that it does not break the invariant.

**3. Which operations account for most of the real workload?** Distinguish lookup, insertion, deletion, traversal, finding the minimum element, removing the oldest item, and checking connectivity. A structure optimized for one operation can perform poorly on another.

**4. Under what conditions is complexity measured?** Distinguish worst-case, average/expected, and **amortized** costs. For example, appending to a dynamic array can cost O(n) when expanding memory, yet amortized cost across a sequence of appends is O(1). Do not forget memory cost and hidden constants on small inputs.

> Rule of thumb: whenever you learn a structure, write one sentence about its **invariant**, one table of its **operations**, one example **use case**, and one counterexample of **when not to choose it**.

## 4. Stage 0 — Foundations Before Choosing Structures

### Knowledge to Master

- **Time complexity:** O(1), O(log n), O(n), O(n log n), O(n²) with respect to input size; know how to sum sequential operation costs and spot nested loops.
- **Space complexity:** data storage versus auxiliary memory used by the algorithm; distinguish copying data from storing references.
- **Invariants:** express in testable language, e.g., “after every dequeue, the remaining elements keep their arrival order”.
- **Operation modeling:** clearly specify inputs, outputs, preconditions, postconditions, empty cases, duplicates, and capacity overflow.

**Warm-up exercise:** Given an `n`-element sequence, estimate the cost of (a) getting the element at index `i`, (b) searching for a value whose position is unknown, (c) inserting at the front, (d) traversing all elements. Explain in terms of elements that may need to be read or shifted, rather than just writing Big-O.

**Stage checkpoint:** For each answer, you can state the **applicability condition**. For instance, O(1) index access is meaningful only when the structure supports direct mapping from index to storage location.

## 5. Stage 1 — Arrays and Linked Lists

### Arrays and Dynamic Arrays

Arrays provide direct access by index in O(1). In a **dynamic array**, the element count can grow; when capacity runs out, the program must allocate a larger buffer and copy references/elements. Inserting or deleting in the middle usually shifts subsequent elements, costing O(n).

Invariants worth checking: valid indexes lie in `[0, n)`, element order is preserved after insertion/deletion, and element count does not exceed allocated capacity. In languages with dynamic arrays such as Python, **list** is a useful example, though capacity management details are runtime-specific.

### Linked Lists

A singly linked list contains nodes with a **value** and a **reference to the next node**. In a doubly linked list, each node also holds a reference to the previous node. You can prepend at the head in O(1), yet accessing the `i`-th element typically walks `i` nodes, i.e., O(n). Inserting/deleting at an arbitrary position must also include **the time to find that position**; only when you already hold all needed node references is relinking O(1).

Invariants to verify: **head** points to the first node (or null), **tail** points to the last node if tracked, links do not accidentally form a cycle, and node count matches the declared size.

| Practice question | Dynamic array | Linked list |
| --- | --- | --- |
| Need to read `i`-th element often? | Suitable, O(1) | Unfavorable, O(n) |
| Need to traverse all elements? | O(n), usually good memory locality | O(n), must follow references |
| Need frequent front insert/delete? | Typically O(n) from shifting elements | O(1) if head is managed properly |
| Need to insert after a known node? | May require shifting O(n) elements | O(1) when holding needed references |
| Memory per element? | May have reserved spare capacity | Extra references between nodes |

**Practice:** Implement a singly linked list with insert-head, append, search, delete-head, and traverse. After each operation, check `head`/`tail`, size, empty list, and single-node cases. Then measure/count operations when prepending 10, 100, and 1,000 elements to a dynamic array versus a linked list.

**Stage checkpoint:** You can explain why “linked list insertion is O(1)” is an **incomplete statement** if you do not already hold a reference to the insertion position.

## 6. Stage 2 — Stacks and Queues: Processing Order

A **Stack** is an abstract data type operating under **LIFO** (last in, first out). Typical operations: `push`, `pop`, `peek`. A **Queue** operates under **FIFO** (first in, first out), typically with `enqueue`, `dequeue`, `front`. They describe *access policies*, while storage can use a dynamic array, linked list, or circular buffer.

| Structure | Primary invariant | Suitable scenarios |
| --- | --- | --- |
| Stack | Only the top element is removed first | Undo/redo, bracket matching, call-stack simulation |
| Queue | The earliest-entered element is removed first | Job queues, request simulation, breadth-first traversal |
| Circular queue | Front/back wrap around, accurately tracking full/empty state | Bounded-capacity buffers, data streams |

With a suitable implementation, `push`/`pop` on a stack and `enqueue`/`dequeue` on a queue are O(1); expanding a dynamic array can make a single `push` cost O(n), though amortized cost remains O(1).

Python example showing the difference between proper and improper structure operations:

~~~python
from collections import deque

# Stack: use the end of a list as the top.
undo_stack = []
undo_stack.append("edit title")
undo_stack.append("delete line")
print(undo_stack.pop())  # "delete line" — most recent action

# Queue: use deque to remove from the front in O(1).
work_queue = deque(["request A", "request B"])
work_queue.append("request C")
print(work_queue.popleft())  # "request A" — earliest arrival
~~~

**Note:** In Python, removing the front element via **list.pop(0)** usually costs O(n) because remaining elements must be shifted. For FIFO queues, **collections.deque** is more appropriate.

**Practice:** Write a balanced-bracket checker using a stack; write a store simulator receiving and serving requests using a queue. Test empty inputs, duplicate requests, and repeated enqueue/dequeue cycles. Explain why switching LIFO to FIFO changes the results.

**Stage checkpoint:** You can distinguish an **abstract data type** (stack/queue) from the **structure used to implement it** (array, linked list, ring buffer).

## 7. Stage 3 — Hash Tables: Key-Based Access

When requirements shift from “get the `i`-th element” to “find a value by identifier”, study **hash maps** (key → value) and **hash sets** (key set). A hash table uses a hash function to pick a candidate slot and handles **collisions** when multiple keys land in the same storage bucket.

Concepts to master: hash stability for the same key, proper key equality comparison, **load factor**, **rehashing**, and collision strategies such as chaining or open addressing. The core invariant is that each key appears according to the uniqueness rule and remains findable after insertions, deletions, and rehashes.

| Operation | Typical expected cost | Conditions / warnings |
| --- | --- | --- |
| Insert or update by key | O(1) | Well-distributed hash function and controlled load factor |
| Lookup by key | O(1) | Worst case of a general hash table can be O(n) |
| Delete by key | O(1) | Must handle collisions and deleted entries properly |
| Traverse all `n` entries | O(n) | Hash tables do not guarantee sorted key order |

Example: a system looking up product details by **product_id** fits a hash map; checking whether a code has already appeared fits a hash set. If listing keys in an ascending range is required, consider a **balanced search tree** or maintain an additional ordering structure.

**Practice:** Simulate a small hash table with chaining; intentionally create two colliding keys, then test inserting, looking up, and deleting one key without losing the other. Compare O(n) list scanning against expected O(1) hash map lookup.

**Stage checkpoint:** You avoid absolute claims like “hash maps are always O(1)” and understand that a fast key-lookup structure does not naturally support finding the smallest element.

## 8. Stage 4 — Trees, Search Trees, and Heaps

### Trees: Hierarchical Organization

A tree has a **root node**, **parent/child** relationships, and no cycles when viewed as an undirected tree. In a rooted tree, depth, height, leaf, and subtree describe directory trees, nested menus, or expressions. Learn the three common DFS traversals (preorder, inorder, postorder) and level-by-level BFS traversal using a queue.

In a binary search tree (**BST**), keys in the left branch are smaller than the node's key and keys in the right branch are larger (with a clear rule for duplicates). Lookup, insertion, and deletion cost **O(h)**, where `h` is tree height:

- If the tree stays balanced, `h = O(log n)` so those operations can reach O(log n).
- If the tree degenerates into a chain, `h = O(n)` and operations can become as slow as scanning a list.

The key point is that **plain BSTs do not automatically stay balanced**. Variants like AVL or red-black trees maintain extra invariants to bound height.

### Heaps: Prioritizing Extreme Elements

A **min-heap** maintains that a parent's key is no greater than its children's keys; a **max-heap** does the reverse. Heaps are commonly implemented with arrays, where parent/child relationships are derived from indexes. They are useful when you repeatedly need the **highest-priority** job or minimum/maximum value.

| Operation on a binary heap | Time |
| --- | --- |
| Peek highest-priority element at root | O(1) |
| Insert new element | O(log n) |
| Extract and remove highest-priority element | O(log n) |
| Search for an arbitrary value | O(n) in the general case |
| Build heap from `n` elements via heapify | O(n) |

**A heap is not a sorted list**: only the parent/child relation is guaranteed. Also do not confuse a heap (the data structure) with the *heap* memory region in program memory management.

Python priority queue example:

~~~python
import heapq

# Smaller priority number means the job is processed earlier.
# sequence breaks ties among jobs with equal priority.
tasks = []
heapq.heappush(tasks, (2, 0, "compile report"))
heapq.heappush(tasks, (1, 1, "restore service"))
heapq.heappush(tasks, (2, 2, "send notification"))

while tasks:
    priority, sequence, name = heapq.heappop(tasks)
    print(priority, sequence, name)
~~~

**Practice:** Represent a small directory tree and write preorder/postorder traversals; implement a basic BST and feed ascending inputs to observe degeneration; use a heap to retrieve the `k` smallest elements. Explain why a FIFO queue and a priority heap yield different results.

**Stage checkpoint:** You can connect **invariant → height or root position → operation complexity**, and distinguish search trees (ordered key access) from heaps (efficient extreme retrieval).

## 9. Stage 5 — Graphs: Relationships Beyond Simple Hierarchies

A **graph** consists of a vertex set `V` and an edge set `E`. Edges can be directed/undirected and weighted/unweighted. When an object has many peer connections or data can form cycles (social networks, shipping routes, task dependencies), a graph models it more naturally than a tree.

Two common representations:

| Representation | Memory | When suitable |
| --- | --- | --- |
| Adjacency list | O(V + E) | Sparse graphs; need to iterate neighbors |
| Adjacency matrix | O(V²) | Dense graphs or need O(1) edge checks between two vertices |

**BFS (Breadth-First Search)** uses a queue and explores layer by layer; on **unweighted** graphs, BFS gives the fewest edges from the source vertex to reachable vertices. **DFS (Depth-First Search)** uses an explicit stack or the call stack, suited for exploring connected components, cycles, and traversal orders. With an adjacency list, both BFS and DFS take O(V + E) complexity for a full-graph traversal.

The example below combines a **hash map** to store the adjacency list, a **hash map** to record distances, and a **queue** for BFS:

~~~python
from collections import deque

def min_hops(graph, start):
    """Return the minimum number of edges from start to each reachable vertex."""
    distance = {start: 0}
    queue = deque([start])

    while queue:
        vertex = queue.popleft()
        for neighbor in graph.get(vertex, []):
            if neighbor not in distance:
                distance[neighbor] = distance[vertex] + 1
                queue.append(neighbor)
    return distance

graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}
print(min_hops(graph, "A"))  # {'A': 0, 'B': 1, 'C': 1, 'D': 2}
~~~

Because each vertex is enqueued at most once, the algorithm runs in O(V + E) for the visited portion of the graph and uses O(V) auxiliary memory; the initial adjacency list uses O(V + E) memory. **If edges have varying weights**, BFS no longer guarantees the path with the minimum *total weight*; that is when you need appropriate shortest-path algorithms, potentially using a heap-based priority queue.

**Practice:** From a list of course prerequisites, build a directed graph; print vertices reachable from a course via BFS/DFS; add cycle detection. Compare adjacency lists and adjacency matrices for a graph with 1,000 vertices and only a few thousand edges.

**Stage checkpoint:** You clearly identify `V` and `E`, explain why a **visited** set is required, and distinguish “fewest edges” from “minimum total weight”.

## 10. Stage 6 — Specialized Structures: Learn by Query Type

After mastering foundational structures, expand **when the problem truly requires it**. The structures below are follow-on branches, not topics to memorize from day one.

| Prominent need | Suggested structure | Idea and typical cost |
| --- | --- | --- |
| Prefix word search, autocomplete | Trie | Follows characters of a key, typically O(L) for a key of length `L`; extra node/branch overhead |
| Merge groups and query whether two items share a group | Disjoint Set Union (DSU) | Union/find with path compression and union by rank/size: O(α(n)) amortized per operation |
| Size-bounded cache evicting least recently used item | LRU cache | Combines hash map and doubly linked list for expected O(1) get/put/evict |
| Point updates and frequent prefix sums | Fenwick tree | Prefix-sum query and point update O(log n), memory O(n) |
| Point updates and range queries with suitable merge operation | Segment tree | Range/point query or update depending on variant; typically O(log n) for range query and point update, memory O(n) |
| Ordered key lookup and range queries | Balanced search tree | Search/insert/delete O(log n); listing `k` elements in a range can be O(log n + k) |

The notation **α(n)** is the inverse Ackermann function, which grows extremely slowly. For a trie, O(L) cost depends on how edges/characters are managed; total memory can be large because prefix nodes are stored. For a segment tree, the merge operation and update mode must be specified to state complexity accurately.

**An integrated example:** Build a job scheduler. Initially, a FIFO queue handles arrival order. When jobs gain urgency levels, use a heap to fetch the highest priority. When fast status lookup by ID is needed, add a hash map. When jobs depend on each other, represent dependencies as a graph and check for cycles. If caching results for at most `k` items, consider LRU. Every change comes from a **new requirement**, not because a later structure is “more advanced” than an earlier one.

## 11. Quick Reference Table for Problem Solving

Let `n` be the element count, `h` tree height, and `V`/`E` vertex/edge counts. Costs in the table are for **one typical operation** under stated conditions; they are not guarantees across all implementations.

| Structure | Strongest operations | Limitations to remember | Baseline memory |
| --- | --- | --- | --- |
| Dynamic array | Index access O(1); append O(1) amortized | Middle insert/delete O(n) | O(n), may include slack capacity |
| Linked list | Insert head O(1); splice/delete at identified node O(1) with needed links | Finding position O(n); pointer overhead | O(n) |
| Stack | Push/pop O(1) on suitable implementation | Access limited to top via LIFO interface | O(n) |
| Queue | Enqueue/dequeue O(1) on suitable deque/ring buffer | Not optimized for arbitrary element search | O(n) |
| Hash map / set | Key search/insert/delete O(1) expected | Collisions; no default sorted order | O(n) |
| Balanced BST | Search/insert/delete O(log n) | Must maintain balance; many references | O(n) |
| Binary heap | Peek extreme O(1); extract/insert O(log n) | Arbitrary search O(n); not fully sorted | O(n) |
| Adjacency-list graph | BFS/DFS traversal O(V + E) | Query cost depends on algorithm run on graph | O(V + E) |

Do not apply the table mechanically. For example, a system requiring positional access will favor arrays; a system needing ID lookup will typically favor hash tables; a system needing the highest-priority item will favor heaps; many-to-many relationships may demand graphs.

### Five-Step Decision Process

1. **Identify data and primary operations:** record count, read/write ratio, index/key access, order, or relationships.
2. **Set constraints:** response time, memory, whether range queries are needed, whether expected-case cost is acceptable.
3. **Draft 2–3 options:** compare complexity for *actually frequent* operations, including construction or update costs.
4. **Check invariants and edge cases:** empty, single element, duplicate keys, ascending data, collisions, cycles, continuous updates.
5. **Measure on representative data:** Big-O guides scalability, while hidden constants, memory locality, and library implementations also affect real speed.

## 12. Suggested 8-Week Study Schedule

The schedule below is for learners already comfortable with syntax and loops in a programming language. Duration can be scaled up/down; **meeting practice criteria** matters more than day counts.

| Week | Focus | Self-check deliverable |
| --- | --- | --- |
| 1 | Big-O, memory, invariants; arrays and dynamic arrays | Cost analysis for 4 sequence operations; benchmark arrays with large data |
| 2 | Singly/doubly linked lists | Self-implementation testing head/tail, empty, single node, and middle deletion |
| 3 | Stack, queue, deque, circular queue | Bracket validator and queue simulator |
| 4 | Hash map, set, hash functions, and collisions | Small hash table with collision handling; frequency counter |
| 5 | Trees, traversals, BSTs, and balancing | Tree traversals, search, and BST degeneration scenario |
| 6 | Heaps and priority queues | Priority-based task processor; explain cost of each operation |
| 7 | Graph representations, BFS, DFS | Relationship graph and minimum-hop query on an unweighted graph |
| 8 | Integration and trying one specialized structure | Mini project with design decisions, edge-case tests, and performance benchmarks |

Each week should have three practice rounds:

- **Understand:** draw memory/link diagrams and explain invariants aloud.
- **Build:** implement at least the core operations yourself without relying entirely on libraries.
- **Verify:** craft edge cases, count operations, or measure as input size grows, comparing against Big-O predictions.

For learners going deeper, spend additional time on balanced trees, DSU, tries, segment trees, and combining structures inside algorithms. These topics pay off once you know how to analyze which query types need optimization.

## 13. Capstone Practice: Task Management Service

**Problem statement:** A service receives tasks with a **unique ID**, **priority**, **arrival timestamp**, and a list of **dependency tasks**. Users need to check status by ID, select the highest-priority ready task, and detect invalid dependency relationships.

Build the exercise step by step:

1. Store tasks in a dynamic array, read all tasks, and compute total count; note the cost of linear scanning by ID.
2. Add a hash map mapping **job_id → record** for ID lookup/status updates; define rules for duplicate IDs.
3. Add a queue if FIFO execution is needed, then replace with a heap when priorities apply. For tasks sharing the same priority, use an increasing arrival sequence index to process stably in arrival order.
4. Use a directed graph to represent “A must finish before B”; detect cycles before scheduling, and enqueue only tasks whose dependencies are all satisfied.
5. Write a test suite for an empty system, duplicate task IDs, two equal-priority tasks, a dependency on a non-existent ID, and an `A → B → A` cycle.

**Mandatory design question:** When a task changes priority, how do you update the heap so stale entries are not processed? One approach pushes a newly versioned entry onto the heap and skips stale entries on pop; another maintains an indexed structure for key updates. Evaluate the cost and complexity of each choice.

**Completion criteria:** You can describe the roles of arrays, hash maps, queues/heaps, and graphs within one design; state invariants for each structure, costs of primary operations, worst cases, and memory costs. The program passes all stated edge cases.

## 14. Common Misconceptions

- **“Later structures are always better than earlier ones.”** False: arrays are usually simpler, save memory, and access by index faster than linked lists; specialized structures carry their own maintenance costs.
- **“Linked lists insert/delete anywhere in O(1).”** True only at an identified position with all needed references; finding the position can take O(n).
- **“Hash maps guarantee O(1) lookup in all cases.”** That is usually expected/average cost, depending on collision handling and load.
- **“Any search tree gives O(log n).”** Height must be bounded; a skewed BST can be O(n).
- **“A heap holds sorted elements.”** A heap only preserves parent/child priority; arbitrary elements do not have a full sorted order.
- **“BFS finds the shortest path for every graph.”** BFS gives fewest edges on unweighted graphs; weighted graphs require other algorithm choices.
- **“Memorizing a Big-O table is enough.”** Insufficient: you must know invariants, query patterns, update costs, memory, and the bounds of conclusions.

## 15. Self-Assessment Before Moving to Advanced Topics

Answer on your own without looking up tables:

1. Why do arrays access by index in O(1) while linked lists typically take O(n)? When is a linked list still worth choosing?
2. When can a stack and a queue use the same underlying storage structure yet produce different behaviors?
3. Why is a hash map efficient for ID lookup yet cannot directly replace a balanced search tree for key range queries?
4. Why can a BST become slow when keys are inserted in ascending order? What problem does a heap solve, and what does it not solve?
5. On a graph with `V` vertices and `E` edges, why is BFS on an adjacency list O(V + E), and why must visited vertices be marked?
6. An LRU cache must support lookup and moving an entry to the front in average O(1) time. Why do an array alone or a hash map alone fall short of solving both requirements completely?

You are ready when you can **construct your own examples**, **state and verify invariants**, **explain complexity by operation**, and **defend a structural choice** against an alternative. That is the core skill for progressing from basic data structures to specialized structures and the algorithms built on them.
