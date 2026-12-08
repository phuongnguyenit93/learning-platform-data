# The Relationship Between Data Structures and Algorithms

In computer science, **data structures** and **algorithms** are two closely coupled parts of the same solution. An algorithm describes *what to do and in what order* to solve a problem; a data structure determines *how information is organized and how it can be accessed and updated*. A conceptually correct algorithm can still run slowly or use too much memory if the data is organized poorly. Conversely, an efficient data structure delivers value only when the algorithm uses the operations it supports well.

This lesson belongs to the **Overview** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training you to use **invariants** and analyze **time and memory** to pick the right structure for each problem. The focus of this lesson is understanding *why* choosing a data structure can change the correctness, implementation, and performance of an algorithm.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of data structures, algorithms, and basic operations on data.
2. Explain why the same goal can have multiple algorithms and multiple data representations.
3. Identify the **conditions and invariants** an algorithm needs a data structure to maintain.
4. Estimate algorithm cost from **operation counts** and the **complexity of each operation**.
5. Make reasoned choices among arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graph representations.

## 2. Two Concepts Forming One Solution

A **data structure** is a way of representing, arranging, and storing data, together with valid operations on that data. For example, a *stack* lets you `push` an element onto the top and `pop` the top element under the **last-in, first-out** (LIFO) principle. A *queue* lets you insert at the back and remove from the front under the **first-in, first-out** (FIFO) principle.

An **algorithm** is a finite sequence of well-defined steps that takes inputs, performs computations, and produces an output meeting the specification. For instance, binary search repeatedly eliminates half of the search range, while breadth-first search (BFS) explores vertices layer by layer according to edge distance from a starting vertex.

The two concepts answer different questions while directly influencing one another:

| Question | Data structure perspective | Algorithm perspective |
|---|---|---|
| Where does the data live? | Contiguous array, linked nodes, hash buckets, tree nodes, adjacency lists… | Which positions or nodes are visited? |
| Which operations are cheap? | Index reads, prepend, append, key lookup, fetching priority element… | How many times is each operation called? |
| What must always hold? | Sorted order, heap shape, link consistency, key storage rules… | How is that invariant initialized, preserved, and exploited? |
| What are the resource limits? | Auxiliary memory, duplicate data, contiguous vs. scattered allocation… | Total runtime and auxiliary memory required? |

For example, to check whether a student ID exists, you can scan every element in an array, run binary search on a **sorted** array, or look it up in a hash table. All three answer the existence question, but their data preparation, applicability conditions, and costs are completely different.

```mermaid
flowchart TD
    A["Problem requirements and data scale"] --> B["Operations to perform"]
    B --> C["Choose data structure"]
    C --> D["Design algorithm and invariants"]
    D --> E["Analyze correctness, time, memory"]
    E --> F{"Meets requirements?"}
    F -->|Not yet| B
    F -->|Yes| G["Implement and verify"]
```

Key point: choosing a data structure is usually done **hand in hand** with algorithm design and may be revised after cost analysis.

## 3. Data Structure Operations Determine Algorithm Cost

When analyzing complexity, you cannot just count loops. You need to know **what operation each iteration executes and how much that operation costs**.

Suppose an algorithm performs operation types `op₁`, `op₂`, …; each operation occurs `fᵢ(n)` times with cost `cᵢ(n)`. We can start with the model:

\[
T(n) \approx \sum_i f_i(n)\,c_i(n) + \text{other processing costs}.
\]

This model is not an absolute timing formula; it helps prevent the mistake of treating an array lookup and a hash table lookup as equivalent.

### Reference Table of Common Operations

| Data structure | Typical operation | Typical cost | Conditions to remember |
|---|---|---|---|
| Array / dynamic array | Read element at index | `O(1)` | Valid index provided |
| Dynamic array | Append at end | `O(1)` *amortized average* | A capacity expansion can cost `O(n)` |
| Array | Insert/delete in middle | `O(n)` | Must shift elements |
| Linked list | Insert or delete at head | `O(1)` | Holds pointer to head node; index access is typically `O(n)` |
| Stack | `push`, `pop` | `O(1)` | With common implementations; dynamic array may be amortized |
| Queue | `enqueue`, `dequeue` | `O(1)` | With deque, linked list with head/tail, or suitable circular array |
| Hash table | Lookup, insert, delete by key | `O(1)` *expected/average* | Depends on hash function, load factor, and collision handling; worst case can be `O(n)` |
| Balanced binary search tree | Search, insert, delete | `O(log n)` | Must maintain balance and ordering rules |
| Binary heap | Peek highest-priority element | `O(1)` | Guarantees priority element only at root, not full sorting |
| Binary heap | Insert, extract highest-priority element | `O(log n)` | Must restore heap invariant after changes |
| Adjacency-list graph | Traverse neighbors of `v` | `O(deg(v))` | Total representation size is `O(V + E)` for standard graphs |

In the table, `n` is the number of elements, `V` is the number of vertices, `E` is the number of edges, and `deg(v)` is the degree (number of incident edges) of vertex `v`. These are complexities of **common implementations**, not guarantees for every language or library. For operations that must locate a node before editing in a linked list, search time must still be added to total cost.

### Example: One Membership Check Turning into `O(n²)`

Requirement: remove duplicate IDs from a list while **preserving the order of first appearance**. The direct approach stores seen IDs in a list and repeatedly checks membership:

```python
def unique_with_list(items):
    result = []
    for item in items:
        if item not in result:
            result.append(item)
    return result
```

With `n` distinct IDs, `item not in result` has to scan increasingly many elements. The total number of comparisons is approximately `0 + 1 + 2 + … + (n - 1)`, so worst-case time is **`O(n²)`**. The algorithm has only one `for` loop, but the `in` operation inside does not run in constant time.

If we only need to check whether an ID has appeared, adding a **set implemented with a hash table** changes the cost:

```python
def unique_with_set(items):
    seen = set()
    result = []

    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)

    return result

print(unique_with_set(["A12", "B05", "A12", "C09", "B05"]))
# ['A12', 'B05', 'C09']
```

Each lookup or insertion into `seen` has expected cost `O(1)`, so total time is **expected `O(n)`**; auxiliary memory is **`O(n)`** for `seen` and the output list. Elements must be usable as hash keys (in Python, they must be *hashable*). Adverse hash collisions can increase cost. The `seen` structure lets the algorithm quickly answer "have we seen this yet?", while `result` preserves input order.

This example illustrates two things: **a problem may need to combine multiple data structures**, and changing a structure to support the frequent operation properly can improve the complexity of the entire algorithm.

## 4. Algorithms Require Data Structures to Satisfy Conditions and Invariants

An **invariant** is a property that remains true at well-defined points during execution. Algorithms often rely on invariants to prove results correct; operations that modify data must preserve those properties.

Examples:

- **Sorted array:** each preceding element is no greater than the following element. This is a necessary condition for binary search to safely discard half the search interval.
- **Stack:** `pop` always retrieves the most recently pushed remaining element. This property supports matching nested brackets or simulating function calls.
- **Queue:** elements added earlier are retrieved earlier. BFS relies on FIFO order to explore vertices by distance layer.
- **Min-heap:** a parent's key is no greater than its children's keys. Thus the smallest element always sits at the root, even though the remaining elements are not fully sorted.
- **Binary search tree:** keys in the left subtree are smaller (or follow the chosen duplicate-handling convention), and keys in the right subtree are larger than the current node's key. The search algorithm relies on this to know which branch to take.

### Binary Search: An Algorithm Correct Thanks to Ordered Data

```python
def binary_search(sorted_values, target):
    left, right = 0, len(sorted_values) - 1

    while left <= right:
        mid = left + (right - left) // 2

        if sorted_values[mid] == target:
            return mid
        if sorted_values[mid] < target:
            left = mid + 1
        else:
            right = mid - 1

    return -1

print(binary_search([3, 7, 11, 18, 24, 30], 18))  # 3
```

Assume the input is sorted in non-decreasing order and supports direct index access. At the start of each iteration, one invariant is: **if `target` is in the array, at least one position containing it still lies in the interval `[left, right]`**. Comparing at `mid` allows discarding the half that cannot contain the target. The number of candidate elements drops roughly by half each step, giving `O(log n)` time and `O(1)` auxiliary memory in the iterative implementation.

If the array is **unsorted**, the reasoning for discarding half the interval is wrong, even though the code still runs. If you move the same position-based accesses onto a **linked list**, reaching the `mid`-th node typically requires walking through many nodes (`O(n)` per positioning), losing the array's `O(1)` index access advantage. This shows **the algorithm and the representation must be compatible**; counting halving steps while ignoring positioning cost leads to miscalculation.

Moreover, if every search required re-sorting an unordered array (`O(n log n)` with a suitable comparison sort), you could not call the whole procedure `O(log n)`. You must include the **data preparation cost**, especially when there is only a single query.

## 5. Same Algorithm, Different Structures: BFS on a Graph

Consider finding a path using the **fewest edges** between two points in an unweighted graph. BFS fits because it explores vertices 0 edges from the start, then 1 edge, 2 edges, … To keep this order, BFS needs a **FIFO queue**.

We can represent the graph using an **adjacency list**: each vertex has a list of vertices connected to it by an edge.

```python
from collections import deque

def shortest_path_unweighted(graph, start, goal):
    queue = deque([start])
    parent = {start: None}  # Also marks discovered vertices.

    while queue:
        current = queue.popleft()

        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = parent[current]
            return path[::-1]

        for neighbor in graph.get(current, []):
            if neighbor not in parent:
                parent[neighbor] = current
                queue.append(neighbor)

    return None  # No path exists from start to goal.


graph = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "D"],
    "D": ["B", "C", "E"],
    "E": ["D"],
}

print(shortest_path_unweighted(graph, "A", "E"))
# ['A', 'B', 'D', 'E']
```

**Why is it correct?** Each vertex is marked when placed into the queue, so it is never enqueued multiple times. Vertices are dequeued in non-decreasing order of edge count from `start`. When `goal` is reached, the `parent` chain reconstructs a path with the minimum number of edges. If multiple shortest paths exist, neighbor listing order determines which path is returned.

**Cost with an adjacency list:** each vertex is enqueued at most once and each edge is inspected a constant number of times, so time is **`O(V + E)`**, and auxiliary memory for the queue and `parent` is **`O(V)`**; the graph representation itself takes **`O(V + E)`**.

If we still run BFS but use a **`V × V` adjacency matrix**, finding a vertex's neighbors typically scans an entire row of `V` cells. Exploring up to `V` vertices takes **`O(V²)`** time and the matrix requires **`O(V²)`** memory. A matrix helps when you must quickly ask "is there a direct edge between `u` and `v`?", while an adjacency list is usually more economical for sparse graphs and neighbor iteration.

**Queue choice matters too:** in Python, `collections.deque.popleft()` is `O(1)`; using `list.pop(0)` shifts the remaining elements (`O(k)` when the list has `k` elements), which can sharply increase total BFS runtime. Replacing the queue with a stack turns the traversal into something close to DFS: it may still find a path, but **does not guarantee the fewest edges** like BFS.

Note: when edges have different weights, plain BFS does not guarantee the path with **minimum total weight**. A shortest-path problem with non-negative weights typically uses Dijkstra's algorithm and can use a **heap-based priority queue** to pick the next vertex to process.

## 6. Data Structures Can Lead to Different Algorithm Designs

Suppose a system continuously receives new jobs and must retrieve the **highest-priority** job at each moment (by convention, a smaller priority number means more urgent):

- **Unsorted array:** appending a job at the end is fast, but fetching the highest-priority job requires scanning up to `O(n)` elements.
- **Always-sorted array:** the highest-priority job is immediately known, but inserting in the middle can require shifting `O(n)` elements.
- **Min-heap:** both adding a job and extracting the highest-priority job take `O(log n)`, while peeking at the top job takes `O(1)`.

Illustration using Python's `heapq`:

```python
import heapq
from itertools import count

def jobs_in_priority_order(jobs):
    heap = []
    sequence = count()  # Preserves arrival order when priorities tie.

    for priority, job_name in jobs:
        heapq.heappush(heap, (priority, next(sequence), job_name))

    while heap:
        _, _, job_name = heapq.heappop(heap)
        yield job_name


jobs = [(2, "Send report"), (1, "Handle incident"), (2, "Sync data")]
print(list(jobs_in_priority_order(jobs)))
# ['Handle incident', 'Send report', 'Sync data']
```

The snippet performs `n` insertions and `n` extractions from the heap, totaling **`O(n log n)`** time and `O(n)` memory. The heap's advantage is clearest when jobs are **inserted and extracted interleaved** in a running system. If all jobs are known upfront and only need to be output once, sorting once also achieves `O(n log n)`; do not assume a heap is always better than sorting. If the goal is to build a heap from an existing list, `heapify` can construct the heap in `O(n)` time.

Here the invariant **parent priority is no greater than child priority** allows the algorithm to avoid re-sorting all data after every insertion or extraction. The data organization itself creates an efficient processing strategy.

## 7. Two-Way View: Choosing a Structure for an Algorithm, Choosing an Algorithm for a Structure

| Problem need | Often sensible choice | What does the algorithm leverage? | Considerations |
|---|---|---|---|
| Frequent access to `i`-th element | Array | `O(1)` random access | Middle insert/delete can be `O(n)` |
| Continuous insert/delete at front of a sequence | Linked list | `O(1)` link update at head | Lookup by index or value is `O(n)` |
| Check expression with nested brackets | Stack | Matches closing bracket with nearest unmatched opening bracket | Must handle empty stack, closing order, and leftover elements |
| Process in arrival order | Queue | FIFO | Choose an implementation with efficient front removal |
| Look up a key in a large set | Hash table | Expected `O(1)` key lookup | Memory and hash collisions; no natural value-based key order |
| Maintain ordered keys, range queries | Balanced search tree | `O(log n)` search/insert/delete; ordered traversal | Must maintain balance and ordering invariants |
| Continuously fetch smallest/largest item | Heap | Highest-priority element at root | Does not support finding arbitrary elements in `O(log n)` without an added index |
| Traverse sparse connectivity relations | Adjacency-list graph | Efficient neighbor iteration | Checking existence of a single edge depends on neighbor storage |

A data structure can also be **implemented using multiple mechanisms**. A stack can be backed by a dynamic array or a linked list; a queue can be backed by a circular array or a linked list. LIFO/FIFO rules belong to the **abstract data type (ADT)**, whereas memory footprint, allocation overhead, and concrete operations depend on the **implementation**. When analyzing an algorithm, you need to know both the operation interface and the actual cost of the implementation in use.

Similarly, one structure can serve multiple algorithms: on an array, you can do linear search, binary search if sorted, use two pointers, or sort prior to querying. Thus, there is no simple rule like “problem X always uses structure Y” without examining constraints and operation frequencies.

## 8. Choosing for a Real Problem

Suppose we must design a product-SKU management feature that includes fast SKU lookup, occasional display in ascending SKU order, and frequent additions of new products. Walk through these steps:

**Step 1 — Pin down exact requirements.** How many elements are in the data? What are the frequencies of lookup, insertion, deletion, and ordered listing? Must insertion order be preserved? Can keys be duplicated? Saying “fast search” is not enough to choose a structure.

**Step 2 — List the operations dominating cost.** If there are millions of SKU lookups but only a few ordered listings, a hash table can be the primary structure; when ordered display is needed, extract and sort the keys, paying that cost only when performing the task. If queries frequently ask for SKUs within a continuous range, a balanced search tree or ordered index may fit better.

**Step 3 — Establish invariants and correctness conditions.** Must SKUs be unique or are duplicates allowed? On insertion or deletion, what must the structure maintain? Can data be modified during traversal? An algorithm is only correct when these preconditions hold.

**Step 4 — Compute the cost of the *entire workflow*.** Do not count only a single operation's time: add structure construction time, operation counts, updates after changes, and memory. For `q` searches among `n` values, linear scan takes up to `O(qn)`; sorting an array once then running binary search takes `O(n log n + q log n)` if data does not change; building a hash table and querying typically has total expected cost `O(n + q)` while requiring `O(n)` extra memory. These expressions are models under the stated assumptions.

**Step 5 — Verify on representative data.** Test empty cases, single elements, many duplicate keys, pre-sorted or reverse-sorted data, high load, and large sizes. Measure time and memory with the actual libraries, language, and hardware used; asymptotic complexity does not reflect all cache, allocation, and constant-factor costs.

### Pitfalls to Avoid

1. **“One loop means `O(n)`.”** A search, insertion, or deletion inside the loop may itself cost `O(n)`.
2. **“Hash tables are always `O(1)` fast.”** That is expected cost for suitable operations and assumptions; worst case is not guaranteed, and ordered key queries like those on ordered trees are not supported.
3. **“Using the structure with the fastest operation is best.”** You must weigh the operation mix, construction cost, memory, data characteristics, and implementation simplicity.
4. **“Having the right algorithm is enough.”** Binary search on unsorted data, or BFS on differently weighted edges to find minimum total weight, can produce wrong answers.
5. **“The data structure's Big-O is the program's Big-O.”** Final complexity is the total cost of the operations the algorithm actually executes.

## 9. Practice Applying It Yourself

Try explaining verbally, then check the suggested answers:

**Scenario A.** An application needs to check whether each promo code has been used thousands of times per second, with no requirement to iterate codes in ascending order. **Hint:** a hash table for the set of used codes suits frequent existence lookups; consider memory, key validity, and persistence requirements separately.

**Scenario B.** You want to find a route with the fewest transfer stops in a connected network, where moving from one station to an adjacent station counts as one step. **Hint:** represent the graph with an adjacency list and use BFS with a queue; keep a visited-tracking structure to avoid infinite loops.

**Scenario C.** A processor continuously receives new events and must pick the most urgent event. **Hint:** a heap / priority queue supports insertion and priority extraction in `O(log n)` each; if two events have equal priority, a clear tie-breaking rule is needed.

**Scenario D.** A system holds 100 records but searches only once, while the data is unsorted. Must you sort to use binary search? **Hint:** not necessarily; an `O(n)` linear scan is usually more sensible than paying an `O(n log n)` sort cost for a single query.

## 10. Conclusion

**Data structures define operations and invariants; algorithms organize those operations into a correct solution.** To evaluate performance, count the number of operations, the cost of each operation, data preparation time, and auxiliary memory. When choosing a structure, start from the problem's needs: index lookup, existence check, positional update, maintaining order, FIFO/LIFO processing, retrieving priority items, or traversing graph relationships.

More important than memorizing a Big-O table is being able to answer three questions: **Which invariants does the algorithm require? What operations does the chosen structure support and at what cost? Do those costs fit the actual data and usage frequencies?** Answering these forms the foundation for studying each data structure in depth and designing efficient algorithms.
