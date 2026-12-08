# Measuring Data Size and Identifying Basic Operations

In data structures analysis, the question "how big is the data?" must be answered **before** "how fast is the algorithm?". Next, we must identify precisely which operations the system performs: accessing elements, searching by key, inserting, deleting, traversing, extracting the top-priority item, or exploring relationships among nodes.

Data size and the operation set are the two inputs to a **cost specification**. They help compare arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs based on time, memory, and invariants that must be maintained. Merely saying "there is a lot of data" or "search must be fast" is not enough to choose an appropriate structure.

After this lesson, you will be able to:

1. Choose meaningful size variables (`n`, `m`, `V`, `E`, key length, query count), including when a problem has multiple data dimensions.
2. Distinguish logical size, storage bytes, and temporary memory allocated during operations.
3. Write specifications for inputs, outputs, preconditions, postconditions, and invariants of an operation.
4. Count basic operations to identify best, worst, amortized cases and trade-offs by usage frequency.
5. Use empirical measurements in context without confusing machine-specific numbers with asymptotic complexity.

## 1. What is data size?

**Input size** is the quantity describing the scale of data an operation must process. It may be the number of elements in an array, vertices and edges of a graph, total string length, or entries stored in a hash table. Choosing the right symbol depends on **which quantity actually changes the amount of work**.

| Problem / structure | Quantities to measure | Why does it matter? |
| --- | --- | --- |
| Array or linked list | `n`: number of elements | Sequential traversal may inspect all `n` elements. |
| Stack or queue | `n`: number of stored elements | Accessing an element at the permitted end usually avoids scanning all `n`, though memory grows with `n`. |
| Hash table | `n`: number of keys; `b`: bucket count; `L`: key length | Performance depends on load `n/b`, collisions, and hashing/comparing keys. |
| Tree | `n`: number of nodes; `h`: height | Searching or walking from root to leaf typically follows a path of at most length `h`. |
| Binary heap | `n`: number of elements | Heap height is `O(log n)`; inserting or removing root may sift along that path. |
| Graph | `V`: vertex count; `E`: edge count | Traversing all vertices and edges typically costs `O(V + E)` with adjacency lists. |
| Text string | `c`: Unicode code points; `B`: encoded byte count | Character-level and byte-level operations may process different sizes. |
| Multiple queries | `n`: stored data size; `q`: number of queries | Building an index once and answering `q` queries differs from answering a single query. |

In graphs, `V` and `E` must stay separate: two graphs may both have `1,000` vertices while one has `999` edges and the other has hundreds of thousands of edges. Their traversal and memory costs differ markedly.

Likewise, when matching two sets `A` and `B`, write `n = |A|` and `m = |B|`; writing `O(n²)` when the actual cost is `O(nm)` hides cases where the two sets differ greatly in size.

### Logical size differs from memory footprint

Logical size is the **count of objects or relationships**; physical footprint is **the number of bytes used to represent them**. For instance, one million 64-bit integers stored contiguously require about `8,000,000` bytes (*8 MB* decimal) for values alone. In structures made of objects, pointers, allocator headers, and spare capacity, actual RAM usage can be substantially higher.

We also distinguish:

- **Input data memory:** space holding the elements already provided to the problem.
- **Auxiliary space:** extra memory allocated during an operation, such as a `visited` set for BFS or a temporary array during sorting.
- **Peak memory:** the highest total memory held simultaneously at any moment, potentially including input, output, and working data.
- **Disk or serialized size:** byte size of a file/stream, not automatically equal to RAM once loaded and decoded.

Saying "the algorithm uses `O(1)` auxiliary space" **does not mean** the whole system needs only `O(1)` bytes; stored data may still occupy `O(n)`.

### An example with Unicode text

In Python, `len(s)` counts Unicode code points in a string; the UTF-8 encoded byte count may differ, and the number of perceived user characters may also differ when combining marks are present.

```python
text = "Cấu trúc dữ liệu"

code_points = len(text)
utf8_bytes = len(text.encode("utf-8"))

print("Code points:", code_points)
print("UTF-8 bytes:", utf8_bytes)
```

Therefore, when comparing or hashing string keys, clarify whether keys are assumed to have fixed length or whether key-processing cost is included. Calling `len(text.encode("utf-8"))` itself scans the string and builds encoded bytes; it is not a free byte measurement in time or memory.

## 2. Choose size variables to match the operation

There is no single fixed `n` for every algorithm. **Name variables after the data the operation actually accesses**, and state definitions clearly before using Big-O notation.

Consider a task management system with:

- `n = 50,000` tasks stored by ID.
- `E = 120,000` dependency edges between tasks; treating each task as a vertex gives `V = n`.
- `q = 10,000` lookups by task ID in one session.
- `k`: length of an ID to hash or compare.

Depending on the operation, the relevant parameter changes:

| Operation | Relevant size | Do not confuse with |
| --- | --- | --- |
| Search by ID in an unsorted array | `n` | `E`: dependency count does not affect scanning the ID array. |
| Lookup in a hash table | `n`, table capacity, key length `k` | Saying `O(1)` without stating key-hashing/comparison assumptions. |
| Traversing dependent tasks with BFS | `V`, `E` | Counting only `V` and ignoring edge count. |
| Processing all queries with linear search | `q`, `n` | Counting only the cost of a single query. |
| Traversing one tree branch | `h` or actual nodes visited | Assuming every tree operation is `O(n)`. |

Total cost for `q` linear searches can be `O(qn)` in the worst case. If replaced by a lookup index, sum **index construction cost** and **per-query cost** before concluding which approach fits better.

### Collecting real data measurements

With an adjacency-list representation of a directed graph, vertex and edge counts can be measured as follows:

```python
outgoing = {
    "T1": ["T2", "T3"],
    "T2": ["T4"],
    "T3": ["T4"],
    "T4": [],
}

V = len(outgoing)                        # 4 vertices
E = sum(len(neighbors) for neighbors in outgoing.values())  # 4 edges

print(f"V={V}, E={E}")
```

The snippet assumes **each vertex has exactly one key** in `outgoing`, every edge endpoint appears in the key set, and each neighbor entry represents one edge. For an undirected graph storing every edge at both endpoints, the sum of adjacency list lengths equals `2E` unless a different convention is used; do not directly treat it as the undirected edge count.

`len(outgoing)` reads the size stored on the `dict` object, normally `O(1)` in Python. `sum(...)` iterates through each vertex's list to sum lengths, so computing `E` performs `O(V)` list-length reads (under Python's list layout). The measured value and **the cost to measure it** are distinct concepts.

## 3. Identifying basic operations

An **operation** is an action requested of the data structure by a user or algorithm. A *logical specification* describes inputs and outputs; a concrete *implementation* determines the mechanism and cost.

| Group | Typical operations | Questions to clarify |
| --- | --- | --- |
| Access | `get(i)` | Is `i` valid? Is random access required? |
| Search | `find(value)`, `get_by_key(key)` | Return the first match, all matches, or signal not found? |
| Insert | `append(value)`, `insert(i, value)` | Insert where? What if a key duplicates? |
| Delete | `remove(value)`, `delete(key)` | Delete one or all duplicates? How to handle an absent item? |
| Update | `set(i, value)`, `update_priority(id, p)` | Does updating break ordering or indices? |
| Traverse | `iterate()`, `filter(predicate)` | Need every element, and in what order? |
| Stack | `push(x)`, `pop()`, `peek()` | Must last-in, first-out (LIFO) be guaranteed? |
| Queue | `enqueue(x)`, `dequeue()`, `front()` | Must first-in, first-out (FIFO) be guaranteed? |
| Priority | `find_min()`, `extract_min()`, `decrease_key()` | Extremum by which criterion? Must priorities be modifiable? |
| Tree / graph | `children(node)`, `neighbors(v)`, `reachable(u, v)` | Are relations directed? Can cycles exist? |

Avoid simply writing "fast search." For any operation, specify at least:

1. **Inputs:** parameters, types, and value domains.
2. **Outputs:** returned value, index, boolean, result set, or exception.
3. **Preconditions:** what must hold prior to calling.
4. **Postconditions:** what must hold after succeeding.
5. **Invariants:** what must remain true across every update.
6. **Frequency and constraints:** how often the operation runs, plus time and RAM budgets.

### Specification example: `insert_unique(id, task)`

Suppose `tasks_by_id` is a hash table storing tasks by ID:

| Component | Specification |
| --- | --- |
| Inputs | `id`: non-empty string; `task`: task record. |
| Precondition | Table is in a valid state, `id` is valid under application rules. |
| Success result | Inserts one task and returns confirmation. |
| Failure case | If `id` already exists, signals duplicate key and leaves the table unchanged. |
| Postcondition | `tasks_by_id[id]` refers to the new task; entry count increases by one on success. |
| Invariant | Each ID maps to at most one task; records remain retrievable by ID. |

With a sound hash table and a well-managed load factor, duplicate checking and insertion typically have **expected cost `O(1)` in element count** when key hashing/comparison is treated as constant time. If key length is unbounded, key-processing time must be included; severe collisions can also increase cost.

## 4. Counting basic operations to estimate time

Complexity analysis begins by choosing a **unit operation**: comparing two keys, reading an element, assigning a reference, inspecting an edge, or swapping two values. Then count how many times that operation executes as a function of input size.

Example: finding the first occurrence of `target` in an unsorted array:

```python
def find_first(values, target):
    comparisons = 0

    for index, value in enumerate(values):
        comparisons += 1
        if value == target:
            return index, comparisons

    return -1, comparisons


print(find_first([7, 4, 9, 2, 5], 7))   # (0, 1)
print(find_first([7, 4, 9, 2, 5], 2))   # (3, 4)
print(find_first([7, 4, 9, 2, 5], 8))   # (-1, 5)
print(find_first([], 8))                # (-1, 0)
```

Let `n = len(values)`, treating each equality comparison as `O(1)`:

| Scenario | Number of `==` comparisons | Conclusion |
| --- | --- | --- |
| First element matches, `n > 0` | `1` | Best case `Θ(1)`. |
| Element at index `i` (0-indexed) | `i + 1` | Depends on element position. |
| No matching element | `n` | Worst case `Θ(n)`. |
| Element appears once, uniformly positioned, guaranteed found | Average `(n + 1)/2` | Average `Θ(n)` under stated distribution. |

Counting comparisons excludes loop-control overhead, yet suffices to reveal scaling behavior. When values are long strings or complex comparable objects, a single `==` **may no longer be `O(1)`**; a variable representing value size must be added.

### From operation counts to Big-O and Big-Theta

- `O(f(n))` is an **asymptotic upper bound**: cost grows no faster than a constant multiple of `f(n)` past some threshold.
- `Ω(f(n))` is an **asymptotic lower bound**.
- `Θ(f(n))` is an **asymptotically tight bound**, when upper and lower bounds share the same order.

For example, if a traversal performs `3n + 5` basic operations, total operations are `Θ(n)`. Do not conclude that two `O(n)` programs necessarily run at the same speed: constant factors, data types, memory layout, language, and hardware still govern actual runtime.

### Worst case, average case, and amortized cost differ

**Worst case** considers the input forcing the most work at a given size. **Average case** requires an input or query distribution assumption; without a distribution, claiming "average `O(1)`" lacks basis. **Amortized** divides the total cost of a *sequence of operations* by the number of operations, requiring no probability distribution.

For instance, appending to a dynamic array usually costs `O(1)`, though an expansion step may copy `n` elements and cost `O(n)` on that call. With a capacity growth factor strictly greater than 1, the **amortized cost per append** over a long sequence of appends is `O(1)`.

## 5. Same operation, different costs across structures

The table below uses `n` for element count, `h` for tree height, and `V`/`E` for vertex/edge counts. These are typical costs **under the stated implementation assumptions**, not guarantees across every variant.

| Structure | Basic operation | Typical cost | Conditions / notes |
| --- | --- | --- | --- |
| Dynamic array | Indexed access | `O(1)` | Valid index; address computed directly. |
| Dynamic array | Insert/delete in middle | `O(n)` | Must shift trailing elements. |
| Dynamic array | Append at end | `O(1)` amortized | Single reallocation may be `O(n)`. |
| Linked list | Insert/delete at known node | `O(1)` | Necessary references held; locating prior position may be `O(n)`. |
| Linked list | Access `i`-th element | `O(n)` worst case | Must walk links sequentially. |
| Stack | `push`, `pop`, `peek` | `O(1)` typically | Proper implementation (dynamic array: amortized for `push`). |
| Queue | `enqueue`, `dequeue` | `O(1)` typically | With deque/suitable linked list; deleting front of dynamic array can be `O(n)`. |
| Hash table | Search, insert, delete key | `O(1)` expected | Assumes constant-cost key hashing/comparison, load/collision control. |
| Binary search tree | Search, insert, delete | `O(h)` | Balanced: `h = O(log n)`; degenerate: `h = O(n)`. |
| Binary heap | Peek root | `O(1)` | Only extremum sits at root; no total ordering. |
| Binary heap | Insert, extract root | `O(log n)` | Restores heap order along tree height. |
| Graph with adjacency list | BFS/DFS from a vertex | `O(V + E)` upper bound | Actual work scales with **reachable** vertices/edges. |
| Graph with adjacency matrix | Check edge `(u, v)` | `O(1)` | Matrix requires `O(V²)` memory. |

Notice: even "deleting an element" differs across contracts—"delete at index `i`" in an array, "delete a node given its pointer" in a linked list, and "delete by key" in a hash table are three distinct operation contracts. To compare fairly, align **provided inputs** and **required postconditions**. Comparing an option handed a node reference against one that must search for it skews the comparison.

### Graph time and memory analysis

A simple directed graph with `V` vertices has at most `V(V - 1)` edges if self-loops are disallowed. Thus, `E` can grow up to `V²` order:

- **Adjacency list:** stores lists of neighbors, `O(V + E)` memory; full-graph BFS/DFS takes `O(V + E)` time.
- **Adjacency matrix:** stores a `V × V` table, `O(V²)` memory; checking edge `[u][v]` is `O(1)`, while listing one vertex's neighbors typically scans `V` entries.

With `V = 10,000`, the matrix has `100,000,000` cells. A compact representation using one byte per cell needs about `100 MB` for cells alone; real matrix types and runtimes may require more, or bit-packing may use less. Never deduce exact program bytes solely from Big-O.

## 6. Accounting for operation frequency and index construction cost

To select a data structure, estimate a **workload**: counts of reads, inserts, deletes, traversals, updates, and which query types consume the most resources.

Suppose there are `n` records and `q` lookup queries by ID, treating key processing as constant cost:

| Approach | Data preparation | One lookup | Total cost for `q` lookups |
| --- | --- | --- | --- |
| Scan unsorted array | No separate index built | `O(n)` worst case | `O(qn)` |
| Sort array then binary search | `O(n log n)` to sort | `O(log n)` | `O(n log n + q log n)` |
| Build hash table by ID | `O(n)` expected | `O(1)` expected | `O(n + q)` expected |

These totals assume **data does not change while answering queries**. Under frequent inserts/deletes, add the cost of updating the sorted array or index, plus auxiliary memory and invariant maintenance. For very small datasets, scanning an array may stay simpler and faster in practice despite larger Big-O.

A readable workload specification might look like:

```text
Stored data:             n = 50,000 tasks
Lookup by ID:            10,000 times/session
Insert or delete:        100 times/session
Traverse all tasks:      10 times/session
Dependency queries:      200 times/session
Correctness needs:       Unique IDs; acyclic dependency graph
Constraints:             Memory budget, response latency must be measured empirically
```

From this, we might favor a hash table for ID lookups, adjacency lists for dependencies, a heap for top-priority tasks, and an array for sequential scans. Maintaining multiple structures simultaneously introduces **update synchronization**; a stale index can yield wrong answers even when each individual structure looks valid.

## 7. Measuring real programs without misreading results

Asymptotic analysis predicts scaling trends; empirical measurement verifies behavior on a concrete machine, dataset, and implementation. When benchmarking, report **data size**, **operation type**, **iteration count**, **environment**, and how measurements were aggregated.

### Measuring time

The example below uses `timeit.repeat` to time a linear search function. Multiple repetitions reduce noise from very short calls; spread across runs should still be inspected.

```python
from timeit import repeat


def contains_linear(values, target):
    return target in values


data = list(range(10_000))
target = -1  # absent from list -> forces full scan

samples = repeat(
    lambda: contains_linear(data, target),
    repeat=5,
    number=100,
)

seconds_per_search = min(samples) / 100
print(f"Time per search: {seconds_per_search:.6f} seconds")
```

Printed numbers depend on machine, Python version, system load, and input data. `min(samples)` serves as a low-noise reference across trials, **not a guarantee** for every run. For operations with side effects, reinitialize data appropriately between trials rather than measuring operations on an already mutated structure against fresh data.

### Measuring size and memory

```python
import sys

values = list(range(1_000))
print("Element count:", len(values))
print("Shallow size of list (bytes):", sys.getsizeof(values))
```

`sys.getsizeof(values)` reports only the **shallow size of the list object** under the active Python implementation; it does not sum the sizes of referenced element objects. To estimate total or peak memory, use environment-appropriate profiling tools and clear accounting methods—such as memory allocation trackers, profilers, or process memory metrics. In particular, never naively sum `getsizeof` across every reference path, as shared objects can be double-counted.

### Rules for meaningful experiments

1. Test multiple input sizes, such as `n = 1,000`, `10,000`, `100,000`; never infer growth rates from a single data point.
2. Use inputs reflecting best, worst, and typical application cases—e.g., found at front, at end, and absent.
3. When comparing two structures, keep operation semantics and input data consistent; report build/conversion time if the application incurs it.
4. Measure both time and memory; a faster lookup structure may consume substantially more RAM.
5. Interpret against assumptions: measured seconds are empirical observations, whereas `O`, `Ω`, `Θ` describe asymptotics under an analytical model.

## 8. Process for specifying size and operations before implementing

Use the following template when analyzing a data structures problem:

| Step | Action | Expected artifact |
| --- | --- | --- |
| 1. Model the data | Identify entities, keys, types, relationships, duplicates, and bounds | Exact definition of data to store. |
| 2. Measure scale | Assign `n`, `m`, `V`, `E`, key length, query counts in context | Size table, upper bounds, and growth expectations. |
| 3. List operations | Document inputs, outputs, edge cases, frequencies | List of supported operations. |
| 4. State invariants | Write rules that must hold before/after updates | Correctness verification criteria. |
| 5. Analyze costs | Count unit operations; assess time and memory | Complexity estimates by size variable, with assumptions. |
| 6. Compare and measure | Select structure, experiment with sample workloads | Design rationale and verified limits. |

### Self-check exercises

**Exercise 1 — Choosing size variables.** A system has `2,000` users, `50,000` follow relationships, and `10,000` queries asking "who follows user X?". Assign variables for users, relationships, and queries. Can one variable `n` represent all of them?  
*Hint:* distinguish `V`, `E`, `q`; neighbor lookup cost depends on graph storage.

**Exercise 2 — Counting operations.** Use `find_first` to locate `6` in `[9, 4, 6, 7, 6]`. What index and comparison count are returned? What if searching for `1`?  
*Answer:* `(2, 3)` for `6`; `(-1, 5)` for `1`.

**Exercise 3 — Hidden cost.** A program has `n` string keys, each up to `k` bytes long, and must build a hash table. Why shouldn't total time casually be written as `O(n)` if hashing must read every byte of every key?  
*Hint:* when each key has length `Θ(k)`, initial hashing alone can take `Θ(nk)` time if each byte takes constant work.

**Exercise 4 — Matching operations.** Two solutions both advertise "`O(1)` deletion": one takes a direct reference to a linked-list node, while the other takes only the value to delete. Can they be compared directly?  
*Hint:* you must include the cost of locating the node by value if the input does not supply a position or reference.

**Exercise 5 — Memory.** An algorithm receives an `n`-element array and uses only a few counter variables. How can it have `O(1)` auxiliary space while still requiring `O(n)` memory for the input data?  
*Hint:* distinguish pre-existing input memory from extra memory newly allocated by the operation.

---

**Takeaway:** Before stating that an operation takes `O(1)`, `O(log n)`, or `O(n)`, state clearly **what `n` measures**, **what the operation receives and must do**, **which assumptions apply**, **which invariants must hold**, and **whether you are counting time or which category of memory**. That is the foundation for selecting and evaluating data structures by verifiable criteria.
