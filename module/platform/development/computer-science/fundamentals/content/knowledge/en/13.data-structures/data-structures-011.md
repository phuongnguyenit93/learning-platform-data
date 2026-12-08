# Choosing Structures by Dominant Operations, Data, and Resource Limits

A submission management app holds millions of records. It needs to check whether a submission ID already exists, receive new submissions in arrival order, find the highest-priority items, and occasionally export a chronological list. Should everything live in an array? A hash table? A queue? Or an ordered tree?

No data structure is best for **every operation, every data type, and every environment**. Arrays access positions rapidly, yet inserting at the front shifts elements. Hash tables look up keys efficiently in typical cases, yet do not keep keys sorted. Heaps extract the top-priority item rapidly, yet are poorly suited to finding an arbitrary key. Ordered structures support range queries, yet incur extra maintenance cost to keep order.

Hence selecting data structures is a **workload-driven design** problem: determine which operations dominate, how large and mutable the data is, what CPU/RAM/I/O limits exist, and then make evidence-based trade-offs.

This lesson belongs to the **Data Structures** chapter of computer science fundamentals, connecting computational thinking, algorithms, complexity, and information representation with operating systems, networks, databases, and real-world problems.

## Learning Objectives

After this lesson, you can:

1. Enumerate the operations to optimize: positional access, key lookup, traversal, insert/delete, priority extraction, range queries, joining data, and membership checks.
2. Distinguish **abstract data types (ADT)** from **concrete data structure implementations**.
3. Compare dynamic arrays, linked lists, stacks, queues/deques, hash tables, balanced trees, heaps, tries, and graph representations in time and memory.
4. Properly interpret **worst-case, average/expected, and amortized** bounds along with the assumptions behind O(1) and O(log n).
5. Choose structures for a given workload without confusing **insertion order**, **key order**, **priority order**, and **chronological order**.
6. Evaluate concurrency needs, uniqueness, mutability, index-maintenance costs, and resource constraints.
7. Practice combining `dict`, `set`, `deque`, and `heapq` in Python while verifying correctness and edge cases.

## 1. First Ask: Which Operations Does the System Perform Most?

Suppose we must manage n submission records. Saying "store submissions efficiently" lacks **sufficient information**. Describe the workload:

| Operation | Example | Design question |
| --- | --- | --- |
| Key lookup | Find submission by `submission_id` | Is the key unique? How many lookups occur? |
| Membership check | Detect duplicate submission ID | Return the object or just Yes/No? |
| Insertion | Continuously ingest new submissions | Append at end or insert anywhere? |
| Delete / update | Cancel or edit submission status | Is the key, index, or node reference already known? |
| Sequential traversal | Export all submissions in a batch | Must any order be preserved? |
| Range query | Submissions within a time window | Is chronological ordering needed? |
| Priority | Fetch the highest-priority item | Do priorities change frequently? |
| Oldest item | Process in arrival order | FIFO or priority needed? |
| Grouping / aggregation | Count items by status | Can counts be accumulated instead of storing lists? |

The **dominant operation** is the one that occurs frequently, is costly, or critically impacts user experience. "Dominant" does not always mean highest count: a rare operation with a strict 10 ms deadline can drive the design.

### 1.1. Writing a Workload in Analyzable Form

Hypothetical example for a service:

- 70% of requests: lookup by submission ID.
- 20%: add a new submission.
- 8%: update status by ID.
- 2%: list by creation time.
- Scale: up to a few million records; data can grow throughout the day.
- Requirements: check duplicate IDs before processing; preserve service order where FIFO is needed.
- Constraints: bounded memory; process must restart safely.

These percentages and numbers are **illustrative assumptions**, not real system measurements. They shift the question from "which structure is fast?" to "**fast for which operations, on which data, and at what memory cost?**"

### 1.2. Separate Functional Specification from Optimization

Before measuring speed, define what **correct** output means:

- Does "take the first submission" mean **earliest arrival** or **highest priority**?
- If two records share an ID, is the **first kept**, the **last overwriting**, or an **error raised**?
- If two items share the same priority, what is the tie-breaker?
- When a record is cancelled, does it stay in the work queue?
- Can two workers pick up the same record concurrently?

**A data structure merely implements chosen rules**; it never decides domain rules on its own.

## 2. ADT and Implementation Are Two Separate Layers

An **abstract data type (ADT)** defines **operations and their semantics**, without dictating memory layout.

Examples:

- **Stack:** `push`, `pop`, `peek`; last-in, first-out (**LIFO**).
- **Queue:** `enqueue`, `dequeue`; first-in, first-out (**FIFO**).
- **Map:** `put(key,value)`, `get(key)`, `delete(key)`.
- **Set:** add, remove, check membership.
- **Priority queue:** insert with priority and extract top-priority item.

A **queue** can be implemented via a linked list, circular array, or `deque`. A **map** can be implemented via a hash table or balanced tree. They share **similar logical interfaces** yet have different resource profiles.

| Required guarantee | Suitable ADT | Candidate implementations |
| --- | --- | --- |
| Last in, first out | Stack | Dynamic array, linked list |
| First in, first out | Queue | Deque, circular array, linked list |
| Lookup by key | Map | Hash table, balanced search tree |
| No duplicate items | Set | Hash set, ordered tree set |
| Always extract highest priority | Priority queue | Binary heap, other heap structures |

**Selection rule:** start from **ADT semantics**, then choose an **implementation** matching operation frequencies and resource limits.

## 3. Pick Metrics and a Cost Model Before Comparing

Notation:

- \(n\): number of stored items.
- \(k\): number of items returned in a query result.
- \(V\), \(E\): vertices and edges of a graph.
- \(L\): length of a string key or prefix.

Complexities in this lesson assume the **abstract RAM model**, bounded-size keys, and constant cost per memory cell read/write.

### 3.1. Do Not Confuse Three Types of Guarantees

**Worst-case:** upper bound over all valid inputs within scope.

**Average or expected:** depends on data distribution, hash functions, or randomization assumptions; state assumptions explicitly.

**Amortized:** distributes rare expensive operations across a **sequence of operations**. For example, a dynamic array may copy n elements when growing; yet `append` is typically **O(1) amortized** under exponential capacity growth.

| Statement | Proper understanding |
| --- | --- |
| Hash table lookup is O(1) average/expected | Fast under hashing models and suitable assumptions; not worst-case for all keys |
| Dynamic array end-append is O(1) amortized | Occasional appends cost O(n) when reallocating memory |
| Balanced tree lookup is O(log n) worst case | Requires maintaining balance invariants and reasonable key-comparison costs |
| Finding an arbitrary item in a heap is O(n) | Heaps enforce only parent–child priority order, not global sorting |

### 3.2. Time Is Not the Only Resource

Beyond operation counts, consider:

- **RAM:** data, indices, pointers, intermediate objects, and caches.
- **Auxiliary space:** structures beyond input and output.
- **p95/p99 latency:** do rare operations stall the system?
- **Disk I/O:** storage page reads/writes.
- **Network:** request counts, bytes transferred, round trips.
- **Index maintenance cost** when data mutates.
- **Concurrency** and consistency across threads/processes.

An algorithm with the same Big-O but contiguous memory access can outperform one hopping across scattered regions on real CPUs. **Controlled empirical measurement** complements analysis; it does not replace complexity proofs.

## 4. Arrays and Dynamic Arrays: Strong at Positional Access and Sequential Scans

An **array** stores elements by position, usually reading the i-th element by index in **O(1)** when address access applies.

A **dynamic array** adds length mutability; when full, it allocates a larger region and copies existing data.

~~~python
scores = [70, 85, 90, 60]

first = scores[0]      # Indexed access.
scores.append(95)      # Append at end.
scores.insert(1, 75)   # Middle insert: shifts elements.
removed = scores.pop() # Remove last element.
~~~

In Python, `list` is a **dynamic array of references** to objects, neither a linked list nor a C-style contiguous primitive integer array.

| Dynamic array operation | Typical cost | Why |
| --- | --- | --- |
| Read/write valid index i | O(1) | Direct indexed access |
| Traverse all n elements | O(n) | Must visit n elements |
| Append at end | O(1) amortized | Occasional O(n) resize |
| Delete at end | O(1) amortized | Possible capacity-adjustment cost |
| Insert/delete at front or middle | O(n) worst case | Shifts remaining references |
| Search by value without index | O(n) | Scan and compare |
| Binary search on sorted array | O(log n) comparisons | Halves search space each step |

### 4.1. Why Do Arrays Suit Traversals?

References inside a Python list sit contiguously, giving **reference scanning** better memory locality than scattered node structures. Still, **the referenced objects themselves** may sit elsewhere in memory.

Do not say "all Python list items lie next to each other like C array integers." For huge numeric datasets, consider specialized typed numeric arrays.

### 4.2. Why Does Indexed Access Not Make Insertion Fast?

Inserting at index 0 of an n-element list shifts all existing elements right. The O(n) cost remains even though reading `scores[0]` is O(1).

A structure can be **great for one operation and poor for another**. Evaluate the **entire operation set**, not a single speed metric.

## 5. Linked Lists: Easy Node Linking, Slow Positional Lookup

A **linked list** consists of nodes holding values and links to the next node, and sometimes to the previous node.

~~~mermaid
flowchart LR
    A["Node A"] --> B["Node B"]
    B --> C["Node C"]
    C --> D["None"]
~~~

Core traits:

- When **already holding a reference to the target node/position**, inserting or deleting by updating links can be O(1), assuming required pointers are available.
- Finding a value or walking to **index i** usually costs O(n) by following links.
- Each node incurs extra memory for links and allocation overhead.
- Traversal can have worse cache locality than arrays.

### 5.1. Caution with "Linked List Insertion Is O(1)"

If callers supply only **position i** or a **search key**, the program may walk O(n) nodes **before** inserting. Total "locate then insert" cost is then O(n).

In a singly linked list, deleting a node generally requires its **predecessor** (barring special conditional tricks). Doubly linked lists cost an extra pointer yet support deleting a known node and bidirectional traversal cleanly.

**Do not pick a linked list solely because updates are frequent.** Know how target items are located, memory overhead, and actual access costs.

## 6. Stack, Queue, and Deque: Operation Order Is Part of the Requirement

**Stack (LIFO):** last element added is removed first. Used for undo, bracket matching, DFS, and call-stack modeling.

**Queue (FIFO):** first element added is removed first. Used for job queues, BFS, and arrival-ordered event handling.

**Deque** (*double-ended queue*): efficient add/remove at **both ends**; depending on usage, serves as stack or queue.

### 6.1. Stack Using Python List

~~~python
stack = []
stack.append("A")
stack.append("B")
assert stack.pop() == "B"
assert stack.pop() == "A"
~~~

On Python lists, `append` and `pop()` at the **end** cost O(1) amortized in standard models.

### 6.2. Queue Using Deque

~~~python
from collections import deque

waiting = deque()
waiting.append("task-A")
waiting.append("task-B")
assert waiting.popleft() == "task-A"
assert waiting.popleft() == "task-B"
~~~

With `collections.deque`, adding/removing at either end costs O(1) in standard operation models. By contrast, removing from the front via `list.pop(0)` on a Python list usually costs O(n) due to shifting references.

### 6.3. Queues in Multi-Worker Systems

An in-memory deque **does not automatically become a durable, distributed-safe work queue**. When multiple processes handle work concurrently, resolve:

- Which worker may claim a job?
- Are failed jobs redelivered?
- How are claimed-but-unfinished jobs recovered?
- Is global FIFO or per-group FIFO required?
- Must queue state survive process crashes?

These requirements may lead to **synchronized in-process queues** or **message brokers**, rather than a bare in-RAM container.

## 7. Hash-Based Maps and Sets: Lookup by Key

A **hash table** uses a hash function to organize elements by key, supporting fast lookup, insertion, and deletion under normal conditions.

In Python:

- `dict`: maps `key → value`.
- `set`: collection of unique items supporting membership checks.

~~~python
by_id = {
    "S01": {"status": "NEW"},
    "S02": {"status": "DONE"},
}

assert by_id["S01"]["status"] == "NEW"
by_id["S03"] = {"status": "NEW"}

seen_ids = {"S01", "S02"}
assert "S01" in seen_ids
assert "S99" not in seen_ids
~~~

### 7.1. Why Do Hash Tables Excel at Repeated Lookups?

Given n records and m ID lookups:

- Scanning a list per search: O(mn) worst case without an index.
- Building a dict from n records: O(n) expected under suitable hashing; each lookup O(1) expected, totaling O(n + m) expected.

In return, dicts keep **hash tables and references**, consuming extra RAM. For a single lookup across a handful of items, building an index can cost **more** than a direct scan.

### 7.2. Limits of the O(1) Promise

**Average/expected** O(1) is not **unconditional worst-case** O(1):

- Keys can collide in hash buckets.
- Table resizing incurs significant occasional cost.
- Hashing and comparing long string keys depends on string length.
- Keys must fit hashing requirements; in Python, `list` cannot serve as a dict key because it is mutable and unhashable.

For keys of length L characters, do not ignore key-processing cost when L grows large.

### 7.3. Insertion Order Is Not Key Sort Order

Modern Python `dict` keeps **insertion order** by language semantics, yet **does not sort keys automatically**. `set` offers no sorted iteration order contract.

If requirements ask for "the 100 lexicographically smallest IDs" or "all IDs in range A–B," a plain hash table cannot replace an **ordered data structure** or sorting step.

### 7.4. Pairing a Dict with a Queue

A record may need both ID lookup and FIFO processing:

~~~python
from collections import deque

by_id = {}
arrival_order = deque()

by_id["S01"] = {"priority": 2}
arrival_order.append("S01")

by_id["S02"] = {"priority": 5}
arrival_order.append("S02")

next_id = arrival_order.popleft()
next_record = by_id[next_id]
assert next_id == "S01"
assert next_record["priority"] == 2
~~~

**A compound requirement may need multiple structures serving distinct operations.** Keeping them consistent is critical.

## 8. Ordered Data: Sorted Array or Balanced Tree?

Suppose beyond exact lookup we need:

- Nearest key before/after a given key.
- All orders within a time interval.
- Ascending iteration.
- Frequent insertions/deletions while keeping order.

### 8.1. Sorted Arrays

On a sorted array, **binary search** uses O(log n) comparisons to locate a key's position. Yet **middle insertion** still costs O(n) from shifting elements.

~~~python
from bisect import bisect_left, insort

keys = [10, 20, 40, 50]
position = bisect_left(keys, 30)
assert position == 2

insort(keys, 30)
assert keys == [10, 20, 30, 40, 50]
~~~

`bisect_left` finds the slot in O(log n) comparisons, while `insort` on a list costs O(n) overall due to shifting.

**Fits when:** reads/searches dominate, updates are rare, and data fits comfortably in RAM.

### 8.2. Balanced Binary Search Trees

In a binary search tree (**BST**), left subtree keys are smaller and right subtree keys are larger under a comparison rule. Yet an **unbalanced** BST can degenerate into an n-node chain, making lookup O(n).

Trees like **AVL** or **red–black trees** maintain balance invariants keeping height O(log n), achieving O(log n) worst-case lookup/insert/delete under constant-cost comparisons.

### 8.3. Ordered Trees Are Not Always Faster Than Dicts

| Requirement | Hash table | Balanced tree |
| --- | --- | --- |
| Exact key lookup | O(1) expected | O(log n) worst case |
| Add/delete by key | O(1) expected | O(log n) worst case |
| Ascending key scan | Usually requires sorting | In-order traversal O(n) |
| Key range queries | No direct efficient support | O(log n + k) for k results, with suitable structure |
| Memory | Hash slots and spare capacity | Nodes, links, and balance metadata |

No universal memory gap applies to all implementations; account for element size, object overhead, fragmentation, and allocation.

**Python note:** the standard library includes no general built-in balanced-tree sorted map with a dict-like API; if needed, choose a suitable third-party library/implementation and verify its guarantees.

## 9. Heaps and Priority Queues: Extracting the Top-Priority Item

If the common need is "fetch the **highest-priority** job," scanning the whole array for the maximum every time costs O(n).

A **binary heap** keeps a **partial** order: in a min-heap, each parent's key is ≤ its children's keys, placing the minimum at the root.

| Binary heap operation | Cost |
| --- | --- |
| Peek minimum | O(1) |
| Insert item | O(log n) worst case |
| Extract and remove minimum | O(log n) worst case |
| Build heap from n items | O(n) via heapify |
| Search by arbitrary key | O(n) without auxiliary index |
| Emit all items sorted | Typically O(n log n) via repeated pops |

In Python, `heapq` is a **min-heap**:

~~~python
from heapq import heappop, heappush

work = []
heappush(work, (2, "task-low-number"))
heappush(work, (5, "task-high-number"))
heappush(work, (1, "task-first"))

assert heappop(work) == (1, "task-first")
~~~

Here **smaller numbers are served first**. If business logic defines "larger number means higher priority," negate numeric keys or design an appropriate comparison key.

### 9.1. A Heap Is Not a Sorted List

Only the **root element** is guaranteed minimum in a min-heap. Remaining elements are not globally sorted. Never slice `heap[1:]` expecting sorted order.

### 9.2. Updating or Cancelling Priority

A simple heap cannot edit/delete an arbitrary middle item by ID in O(log n) without extra position tracking. Options:

- Maintain a **`key → heap index` map** updated on every swap.
- Use **lazy deletion**: mark old entries invalid and skip them when popped.
- Rebuild the heap in batches if update/cancel rates are high.

Lazy deletion is simple, yet invalid entries linger in the heap, **inflating RAM and pop work**. Include cleanup thresholds.

## 10. When Only Top-k Is Needed, Avoid Full Sorting

Suppose there are n submissions and we need only the **k highest scores**, with \(k\ll n\). Sorting all n items costs O(n log n) under comparison sorting.

Alternative: keep a **min-heap holding at most the k best items**.

~~~text
TOP_K(stream, k):
    heap ← empty min-heap

    FOR EACH item in stream:
        IF heap has fewer than k items:
            PUSH item into heap
        ELSE IF item is better than min item in heap:
            REPLACE heap root with item and restore heap

    SORT the k items in heap if ordered output is required
~~~

For \(k>0\) and constant-cost comparisons:

- Reading n items: O(n).
- Each item triggers at most one O(log k) heap operation.
- Sorting the final k results: O(k log k).
- Time: **O(n log k + k log k)** for general k; when k = 1, a single max variable suffices in O(n).
- Auxiliary candidate memory: **O(k)**.

**Note:** if **all items tied** at the k-th cutoff must be returned, result count can **exceed k**, requiring a separate rule. If keeping strictly k items, specify tie-breaking.

A top-k heap excels on **large streams** since all n items need not stay in RAM. Yet if the app also looks up individual submissions by ID, a dict or separate index is still needed.

## 11. Trie: Prefix Search Differs from Exact Key Lookup

A **trie** (prefix tree) organizes strings by characters or code units along key paths:

~~~text
      root
       |
       b
       |
       a
      / \
     n   t
     |
     g
~~~

This diagram encodes prefixes leading to `"ban"`, `"bang"`, and `"bat"` when end-of-key markers are set properly.

### 11.1. When Is a Trie Helpful?

- Autocompleting course codes starting with `"CS"`.
- Finding all street names sharing a typed prefix.
- Checking whether a string is a prefix of any stored key.

For a key of length L, walking trie branches takes **O(L)** unit steps before adding the cost of **emitting k matches**. Never say "prefix queries are always O(L)" if returning millions of matches.

**Practical limits:** tries allocate many nodes and links, consuming substantial RAM. For Unicode strings, decide whether branching units are **UTF-8 bytes, Unicode code points, or grapheme clusters**, plus normalization, casing, and collation rules. With just a few short keys, a sorted list + binary search can be far simpler.

## 12. Bitsets and Bloom Filters: Space-Efficient Yes/No Membership

A set over a small, known integer domain—such as IDs from 0 to \(U-1\)—can be stored as a **bitset**: one bit per ID marking presence.

Costs:

- Roughly U bits (excluding container overhead).
- Checking/setting/clearing a bit in O(1) under bit-addressable operations.
- Very compact when the key universe is dense and modest.

If IDs are scattered across a huge universe, a raw bitset wastes space; consider compressed bitmaps or other structures.

### 12.1. Bloom Filters

A **Bloom filter** is a probabilistic structure using a bit array and multiple hash functions to answer "might this item have been seen?"

For a standard **insert-only** Bloom filter with no deletions or implementation bugs:

- If it answers **"definitely not present,"** the item was truly never added.
- If it answers **"possibly present,"** check an authoritative structure because **false positives** can occur.
- There are **no false negatives** under these standard assumptions.

**Never use a Bloom filter as the sole source of truth** if a false positive could wrongly deny valid user permissions, drop events, or reject real submissions.

Bloom filters work well sitting **in front of** a database or large set to filter out queries guaranteed absent. If deletions are required, use a specialized variant (e.g., counting Bloom filter) with corresponding safety constraints.

## 13. Disjoint Set / Union–Find: Dynamic Connectivity, Not Pathfinding

In an undirected graph, when asking "are these two vertices currently in the same connected component?" under **edge additions only**, use **disjoint-set union (DSU)**.

This ADT supports:

- `find(x)`: find the representative of x's set.
- `union(x,y)`: merge two sets.
- Check same group: `find(x) == find(y)`.

With **path compression** and **union by rank/size**, amortized cost per operation is \(O(\alpha(n))\), where \(\alpha\) is the inverse Ackermann function, growing extraordinarily slowly.

### 13.1. When Not to Use DSU?

DSU **cannot return an actual path** between two vertices, does not find shortest paths, and does not efficiently support **arbitrary edge deletions** in its basic form.

If paths are needed, use BFS/DFS/Dijkstra per weights. If edges are continually added and deleted, investigate dynamic connectivity structures or periodic recomputation.

## 14. Graphs: Choosing Representations by Sparsity and Neighbor Operations

For a graph with \(V\) vertices and \(E\) edges:

- **Adjacency list** stores each vertex's neighbors.
- **Adjacency matrix** uses a \(V\times V\) table indicating direct edges.
- **Edge list** stores each vertex pair (and weight if weighted).

| Requirement | Adjacency list | Adjacency matrix | Edge list |
| --- | --- | --- | --- |
| Data memory | O(V + E) | O(V²) | O(V + E) if vertex set also stored |
| List neighbors of u | O(deg(u)) | O(V) | O(E) full scan |
| Check edge u → v | O(deg(u)) with neighbor list | O(1) | O(E) scan |
| BFS / DFS traversal | O(V + E) | O(V²) scanning rows | May need to build adjacency first |
| Fits | Sparse graphs, neighbor iteration | Dense graphs or frequent direct pair queries | Edge I/O, certain edge-oriented algorithms |

In an undirected graph, edge \(\{u,v\}\) occupies **two adjacency entries** in directed adjacency lists, yet stays **one logical edge**. In O(V + E), the factor of 2 disappears asymptotically.

### 14.1. Bidirectional Representation Example

~~~python
graph = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "D"],
    "D": ["B", "C"],
}
~~~

To check "is D reachable from A?", BFS uses a queue and visited set. For "fewest hops from A to D?", BFS works on unweighted graphs.

When edges have **varying costs** and minimum total cost is required, algorithms must account for weights; Dijkstra fits non-negative weights. **Graph storage and pathfinding algorithms are distinct yet coupled decisions.**

## 15. Databases: Indices Are Data Structures Too

When data exceeds a single process's RAM or must survive restarts, structure choices move to a **database management system**.

Example:

~~~sql
CREATE TABLE submissions (
    submission_id VARCHAR(64) PRIMARY KEY,
    student_id VARCHAR(64) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    priority INTEGER NOT NULL
);

-- Lookup by identifier key.
SELECT submission_id, priority
FROM submissions
WHERE submission_id = 'S01';

-- List chronologically, with tie-breaker.
SELECT submission_id, created_at
FROM submissions
ORDER BY created_at, submission_id;
~~~

### 15.1. Indices Serve Specific Operations

A **B-tree/B+tree** index suits many key lookups and range queries; a hash index, if supported by the DBMS, has different traits. At the I/O layer, B+trees minimize tree levels read by packing many keys per page.

**There is no rule saying "SQL queries are always O(1)."** Cost depends on index type, data distribution, disk pages, buffer caches, query plans, concurrency, and result set size.

### 15.2. Extra Indices Are Not Free

Each additional index can:

- Increase storage usage.
- Slow down `INSERT`/`UPDATE`/`DELETE`.
- Require maintenance, rebuilds, or statistics updates.
- Cause extra disk writes on updates.

If 99% of traffic is continuous writes, creating numerous indices for rare queries can degrade the entire system.

### 15.3. Ordered Results Require `ORDER BY`

A database table never guarantees row return order merely from insertion sequence. To get "the earliest submission by creation time," specify an **explicit ordering key** (and tie-breaker), never relying on physical storage or hash order.

In-RAM complexity remains foundational, yet database work adds **I/O, transactions, locks, networking, and consistency**.

## 16. Continuously Changing Data: One Structure May Not Be Enough

A learning platform may simultaneously need:

1. Lookup submission by ID: `dict` or primary key index.
2. Detect seen IDs: `set` or unique constraint.
3. Process by arrival order: `deque` or durable queue.
4. Extract highest-priority item: `heap` or suitable index.
5. List chronologically: an ordered index or sorting step.

~~~mermaid
flowchart TD
    A["New submission"] --> B["Validate identifier and payload"]
    B --> C["Seen IDs set / unique index"]
    B --> D["ID -> record map"]
    B --> E["Arrival-order queue"]
    B --> F["Priority heap"]
    C --> G["Prevent duplicates"]
    D --> H["Lookup / update"]
    E --> I["FIFO intake"]
    F --> J["Priority intake"]
~~~

### 16.1. Multiple Indices Create Synchronization Challenges

If a record is cancelled, decide what happens across:

- The dict holding the record.
- The queue holding the record ID.
- The heap holding its old priority.
- Database indices.

Deleting only from the dict while leaving the ID in the queue causes `pop` to retrieve a **stale invalid item**. Handle this via status checks on dequeue, lazy deletion, or synchronized updates.

**Consistency is a system-wide invariant**: auxiliary structures must reflect the same record set per rules, or explicitly handle temporary divergence.

### 16.2. Read–Write Trade-Offs

To make reads very fast, we can maintain several auxiliary structures. Yet **every new record** must update all of them, raising write latency and RAM usage. When updates are heavy, consider:

- A single **source of truth**.
- Synchronous or asynchronous secondary indices with explicit contracts.
- Stale-cache detection strategies.
- Recovery policies after mid-update failures.

This goes beyond algorithm choice into **transactions, system architecture, and data correctness**.

## 17. RAM Limits: Streaming Instead of Keeping Everything

Not every task needs all n elements resident in RAM.

If the goal is merely **counting valid transactions**, keep a counter while streaming through input:

~~~python
def count_valid(records) -> int:
    count = 0
    for record in records:
        if record["valid"]:
            count += 1
    return count
~~~

For a finite stream of n records with constant-cost checks:

- Time O(n).
- Auxiliary space O(1).
- No need to materialize an n-element list if the source is an iterator/stream.

If **all valid records** must be retained, keeping k matches in RAM uses O(k) output space. Streaming each match directly to a file/queue cuts peak RAM, trading off I/O and downstream handling.

### 17.1. Exact Distinct ID Counting

To know **precisely** how many distinct IDs appear in a stream, the straightforward way keeps a `set` of seen IDs using O(u) memory for u distinct keys.

When u exceeds RAM:

- Use a **database/disk-backed** deduplication store.
- Partition inputs and process in batches if permitted.
- If an **estimate** suffices, consider probabilistic sketches like HyperLogLog with documented error bounds and assumptions.

Never silently swap exact counting for approximate counting when domain rules require **zero errors**.

### 17.2. Infinite Streams Have No "Final Result"

If data arrives endlessly, `for record in records` never terminates. Define:

- Time windows or count windows.
- Late-arrival data rules.
- Reporting watermarks and acceptable latency.
- Event uniqueness and retry semantics.

That is a different modeling problem from traversing an existing finite list.

## 18. Python Example: Combining `set`, `deque`, and Top-k Heap

Suppose we receive a list of **work tickets**, each with:

- `ticket_id`: business unique identifier.
- `priority`: integer 0 to 100; **larger number means higher priority**.
- List position represents arrival order.

Requirements:

1. **Keep the first occurrence** on duplicate IDs; skip later duplicates.
2. Collect unique IDs in **arrival order** for FIFO serving.
3. Select **at most k highest-priority tickets**; on equal priority, keep earlier arrivals.
4. Avoid sorting the entire dataset to compute top-k.

### 18.1. Complete Implementation

~~~python
from collections import deque
from dataclasses import dataclass
from heapq import heappush, heapreplace


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    priority: int


@dataclass
class WorkloadSummary:
    by_id: dict[str, Ticket]
    fifo_ids: deque[str]
    top_ids: list[str]
    duplicates_skipped: int


def analyze_tickets(
    tickets: list[Ticket], k: int
) -> WorkloadSummary:
    if type(k) is not int or k < 0:
        raise ValueError("k must be a non-negative integer")

    by_id = {}
    fifo_ids = deque()
    top_heap = []
    duplicates = 0

    for position, ticket in enumerate(tickets):
        if not isinstance(ticket, Ticket):
            raise ValueError("Each item must be a Ticket")
        if (
            type(ticket.ticket_id) is not str
            or not ticket.ticket_id.strip()
        ):
            raise ValueError("ticket_id must be a non-empty string")
        if (
            type(ticket.priority) is not int
            or not (0 <= ticket.priority <= 100)
        ):
            raise ValueError("priority must be an integer from 0 to 100")

        if ticket.ticket_id in by_id:
            duplicates += 1
            continue

        # Keep only the first record for each ID.
        by_id[ticket.ticket_id] = ticket
        fifo_ids.append(ticket.ticket_id)

        if k == 0:
            continue

        # Larger tuple = better candidate.
        # -position favors earlier tickets when priorities tie.
        rank = (ticket.priority, -position, ticket.ticket_id)

        if len(top_heap) < k:
            heappush(top_heap, rank)
        elif rank > top_heap[0]:
            heapreplace(top_heap, rank)

    # Return top-k by descending priority; ties broken by earlier arrival.
    top_ids = [
        ticket_id
        for _, _, ticket_id in sorted(top_heap, reverse=True)
    ]

    return WorkloadSummary(
        by_id=by_id,
        fifo_ids=fifo_ids,
        top_ids=top_ids,
        duplicates_skipped=duplicates,
    )


sample = [
    Ticket("T01", 30),
    Ticket("T02", 80),
    Ticket("T03", 80),
    Ticket("T02", 99),  # Duplicate ID: skip this occurrence.
    Ticket("T04", 95),
    Ticket("T05", 10),
]

result = analyze_tickets(sample, k=2)

print(list(result.fifo_ids))
# ['T01', 'T02', 'T03', 'T04', 'T05']
print(result.top_ids)
# ['T04', 'T02']
print(result.duplicates_skipped)
# 1
print(result.by_id["T02"].priority)
# 80, not 99: first record was kept.
~~~

This example is **for learner practice**, not verified test output from a project environment.

### 18.2. Why Use Three Structures?

| Structure | Role | Guarantee needed |
| --- | --- | --- |
| `by_id` (dict) | Lookup and duplicate detection by ID | Expected O(1) lookup |
| `fifo_ids` (deque) | Keep arrival order of unique IDs | O(1) append back and pop front |
| `top_heap` (min-heap) | Retain k best candidates | O(log k) insert/replace weakest |

No single structure here replaces the other two. They work together because **outputs require multiple distinct access patterns**.

### 18.3. Proving Correctness via Invariant

After processing the first i items:

1. `by_id` holds **exactly the first record** for each ID seen in that prefix.
2. `fifo_ids` holds **distinct IDs** in first-appearance order.
3. `duplicates` equals the number of prefix items skipped due to prior occurrence.
4. `top_heap` holds **up to k best unique tickets seen so far**, ranked by `(priority, -position)`.

**Initialization:** before processing any items, all structures are empty and duplicates equal 0, so all invariants hold.

**Maintenance:** duplicate tickets increment `duplicates` without altering unique sets; invariants hold. New tickets enter map and deque; then top-k checks apply. If the heap holds fewer than k items, push. If full and the new ticket **beats the weakest item**, replace root; otherwise leave unchanged. Thus `top_heap` always holds the best candidates of the prefix.

**Termination:** after n items, invariants hold for the full input. Sorting at most k final candidates only **orders the presentation** without altering the selected set.

### 18.4. Complexity

Let n be input ticket count and u be distinct ID count, \(u\le n\). Assuming bounded ID string lengths with constant-cost expected hashing:

- Processing each ticket and checking duplicates: O(n) expected.
- Each unique ticket may perform a heap op in O(log k) for \(k>1\).
- Sorting remaining heap items: O(k log k) when full; more accurately with \(h=\min(k,u)\), final sort costs O(h log h).
- Memory for `by_id` and `fifo_ids`: O(u).
- Memory for `top_heap`: O(h).

Total time can be stated safely as **O(n + u log(max(2,k)) + h log(max(2,h))) expected** in this model; auxiliary memory for the structures is **O(u + h)**, excluding the input list.

If only **top-k** were needed without `by_id` or FIFO, streaming with an O(k) heap works—though **exact deduplication** would still require storing seen keys or relying on a deduplicated upstream source.

## 19. Testing Specifications and Edge Cases

A chosen structure can be fast yet still wrong due to **ordering**, **duplicate keys**, **unsynchronized updates**, or **empty inputs**.

### 19.1. Test Cases to Include

| Test case | Expected result to check |
| --- | --- |
| Empty list | Empty map, empty deque, empty top-k, duplicates = 0 |
| k = 0 | Empty top-k, yet map and FIFO still populated |
| k larger than unique ID count | All unique IDs returned in top-k |
| Two tickets with equal priority | Earlier ticket comes first |
| Duplicate ID with higher priority | First record preserved per spec |
| Priorities 0 and 100 | Accepted |
| Negative priority or > 100 | Error raised |
| Empty or whitespace ID | Error raised |
| Negative or wrong-type k | Error raised before scanning |
| Very large dataset | Evaluate RAM of dict/deque and heap |

### 19.2. Illustrative Assertions

These checks continue from Section 18 definitions:

~~~python
assert list(result.fifo_ids) == [
    "T01", "T02", "T03", "T04", "T05"
]
assert result.top_ids == ["T04", "T02"]
assert result.duplicates_skipped == 1

empty = analyze_tickets([], k=3)
assert empty.by_id == {}
assert list(empty.fifo_ids) == []
assert empty.top_ids == []
assert empty.duplicates_skipped == 0

no_top = analyze_tickets([Ticket("A", 10)], k=0)
assert no_top.top_ids == []
assert list(no_top.fifo_ids) == ["A"]

ties = analyze_tickets(
    [Ticket("A", 50), Ticket("B", 50), Ticket("C", 50)],
    k=2,
)
assert ties.top_ids == ["A", "B"]

large_k = analyze_tickets(
    [Ticket("A", 5), Ticket("B", 9)],
    k=10,
)
assert large_k.top_ids == ["B", "A"]

try:
    analyze_tickets([Ticket("A", -1)], k=2)
except ValueError:
    pass
else:
    raise AssertionError("Must reject negative priority")
~~~

These test snippets express **expected behavior**, not a report that they were executed. Real systems also need concurrency, heavy-load, crash-recovery, and state-update tests.

### 19.3. Property Testing

Beyond fixed examples, test properties on randomly generated data:

- `len(by_id) == len(fifo_ids)`.
- No ID appears twice in `fifo_ids`.
- Kept records plus skipped duplicates equals n.
- `len(top_ids) == min(k, len(by_id))`.
- Every `top_id` exists in `by_id`.
- `top_ids` is ordered by descending priority, breaking ties by first appearance.
- No skipped duplicate ever **overwrites** the existing ID's priority.

These properties derive directly from **algorithm invariants**, making them far stronger than checking one single fixed output.

## 20. Quick Selection Table by Dominant Operation

This table is a **starting point**, not a substitute for workload analysis. Conclusions depend on concrete implementations and stated assumptions.

| Most important operation | Structure to consider | Why | Caution |
| --- | --- | --- | --- |
| Frequent indexed reads | Array / dynamic array | O(1) access, good scans | Front/middle insert/delete O(n) |
| End appends and sequential scans | Dynamic array | O(1) amortized append, O(n) scan | Resizing and spare capacity |
| Insert/delete at known node | Linked list | Link updates can be O(1) | Finding node still O(n); pointer cost |
| Last in, first out | Stack | Simple LIFO | No key lookup |
| First in, first out | Queue / deque | FIFO, fast two-end ops | Concurrency/durability need extra mechanisms |
| Lookup/update by ID | Hash map | O(1) expected | RAM cost, no key order |
| Membership check in set | Hash set | O(1) expected membership | Hashable keys; collisions |
| Key range queries | Balanced tree, B-tree index | Preserves order, O(log n + k) in model | Updates, pointers, and I/O |
| Read-heavy, rarely updated data | Sorted array + binary search | O(log n) lookup, contiguous scans | O(n) insert; must keep sorted |
| Extract highest-priority item | Heap | O(1) peek, O(log n) push/pop | Hard to edit/delete by ID without index |
| Top-k largest values | Size-k min-heap | O(n log k) time, O(k) candidates | Tie-breaking and duplicate handling |
| String prefix search | Trie / prefix index | Lookup by prefix length | Node memory, Unicode, output count |
| Small integer domain key set | Bitset | Compact, fast bit ops | Unfit for huge sparse domains |
| Quickly filter absent keys | Bloom filter + authoritative store | Saves unnecessary lookups | False positives; never replace exact check |
| Merge connected components under edge adds | DSU / Union–Find | Near-constant amortized union/find | No paths; no arbitrary edge deletion |
| Traverse sparse graph neighbors | Adjacency list | O(V + E) memory, great BFS/DFS | Must keep edge directions right |
| Check edges on dense graph | Adjacency matrix | O(1) vertex-pair lookup | O(V²) memory |

### 20.1. Can Two or Three Structures Serve the Same Data?

Yes. Yet account for:

\[
\text{Total cost} =
\text{initialization}+
\text{updating all indices}+
\text{queries}+
\text{storage}+
\text{sync/recovery}.
\]

This expression is a **conceptual model**, not a single unit you can sum directly without converting into time, memory, or operational cost. With multiple metrics, build a separate **trade-off table** rather than adding milliseconds to megabytes.

## 21. A Repeatable Decision Process

~~~mermaid
flowchart TD
    A["Specify data and correctness criteria"] --> B["List operations, frequencies, latencies"]
    B --> C["Set RAM, CPU, I/O, concurrency limits"]
    C --> D["Pick 2-3 candidate structures/architectures"]
    D --> E["Analyze best/worst/average/amortized"]
    E --> F["Build minimal implementation and test correctness"]
    F --> G["Measure on representative and adversarial data"]
    G --> H{"Meets constraints?"}
    H -- "Yes" --> I["Select, monitor, and document assumptions"]
    H -- "No" --> J["Change structure, index, or architecture"]
    J --> D
~~~

### Step 1 — Define Data and Operations

Specify key types, lengths, uniqueness, record counts, read/write ratios, delete/update patterns, required ordering, and durability.

### Step 2 — Choose Priority Metrics

Examples:

- ID lookup below a target latency threshold.
- Staying within process RAM limits.
- Ensuring jobs survive worker restarts.
- Reporting in business-correct chronological order.

Never optimize one metric while breaking another **mandatory** metric.

### Step 3 — Verify Fit by Operation

For each candidate, tabulate lookup, insert, delete, scan, memory, and worst-case costs; explicitly note assumptions: balanced structure, well-distributed hash, sorted data, or immutable inputs.

### Step 4 — Implement and Verify Correctness

Verify first:

- Correctness on empty, duplicate, invalid-type, and update inputs.
- FIFO / priority / tie-breaking order.
- Consistency when multiple structures track the same key.

Only then compare speed. A fast approach that drops records or breaks order is not a good choice.

### Step 5 — Measure on Realistic Input Ranges

Measure across multiple scales, up to expected peak load. Test inputs should include random keys, duplicate keys, long strings, varied read/write mixes, and datasets larger than CPU cache.

A single benchmark does not prove complexity. Use analysis to predict growth order, and benchmarks to measure **constants, latency distributions, and system behavior**.

## 22. Common Mistakes When Choosing Data Structures

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Just use `dict` for O(1)" | Lacks key sort order and uses extra RAM | Check range queries, ordering, and data |
| "Just use a linked list for O(1) insert" | Ignores O(n) position lookup | Check whether node reference is already held |
| "Python `list` is a linked list" | Mispredicts access/insert costs | Remember `list` is a reference dynamic array |
| "A heap is always sorted" | Reads wrong items past the root | Rely only on heap priority invariant |
| "A queue makes all workers strictly FIFO" | Breaks in concurrent/distributed systems | Specify ordering, acks, retries, and durability |
| "O(1) means every call takes the same time" | Ignores resize/collisions/GC | Specify amortized, average, or worst case |
| "Maps preserve insertion order so they support key ranges" | Returns wrong business order | Use ordered indices or sorting |
| "Use a Bloom filter to prove presence" | False positives lose or corrupt data | Verify against an authoritative store |
| "Adding any index is always good" | Slows writes and bloats storage | Balance read–write trade-offs per workload |
| "Top-k requires sorting everything" | Wastes time and RAM when k is small | Consider a k-element heap |
| "Exact deduplication needs no state" | Risks duplicates or false drops | Use sets/indices/DB or explicitly allow approximation |
| "Data structures handle concurrency on their own" | Race conditions, lost or duplicate work | Design locks/transactions/queues properly |
| "Same Big-O means same speed" | Ignores caches, overhead, and I/O | Measure in realistic environments |
| "Fastest structure is best structure" | Blows RAM, fails recovery, or breaks order | Respect all mandatory constraints |

## 23. Self-Practice Exercises

### Exercise 1 — Choosing by Operation

An application reads the i-th score in a score list millions of times, appending new scores only at the end. Do you choose a **dynamic array** or **linked list** as the main structure? Explain positional access and append costs.

### Exercise 2 — FIFO and LIFO

Jobs A, B, C arrive in that order. State removal orders under a stack and a queue. Which fits processing submissions in arrival order?

### Exercise 3 — Repeated Lookups

There are n = 100,000 IDs and m = 50,000 queries asking "does this ID exist?" Compare scanning a list per query against building a set first and querying it. State set build cost and hash lookup assumptions.

### Exercise 4 — Ordered or Unordered?

You must return all orders created between two timestamps. Why is a hash map keyed by ID insufficient directly for this range query? Propose a suitable ordered index.

### Exercise 5 — Binary Search and Insertion Cost

A numeric list is kept sorted. Finding a number takes O(log n) comparisons. If thousands of new numbers are inserted into the middle of a Python list every minute, what becomes the bottleneck? Suggest an alternative structure.

### Exercise 6 — Top-k

Among n = 1,000,000 scores, only the top 10 are needed. Compare sorting everything against a size-10 min-heap in time order and candidate memory. If ties occur, how do tie-breaking rules affect the result?

### Exercise 7 — Heaps and State Updates

A ticket with priority 20 enters a heap and later changes to 80. Why does editing the record in a dict alone fail to fix heap order? Describe two ways to handle this and the risk of lazy deletion.

### Exercise 8 — Graphs

A network has V = 10,000 vertices and E = 20,000 edges. Compare memory order of an adjacency list vs. an adjacency matrix. When traversing all reachable vertices, which representation usually fits better?

### Exercise 9 — Tries and Unicode

A Vietnamese name autocomplete system uses a trie. Which character units and normalization rules should be specified so visually identical accented strings are not handled inconsistently?

### Exercise 10 — Bloom Filters

A Bloom filter reports "possibly present" for an order ID. Can you conclude the order definitely exists? If it reports "definitely not present," what can you conclude under standard Bloom filter assumptions?

### Exercise 11 — Counting Distinct IDs

A stream carries 100 million events with only 5 million distinct IDs. Why does exact counting with a set require memory proportional to distinct IDs? If RAM is insufficient, what options exist and when is approximation acceptable?

### Exercise 12 — Tracing the Python Example

Given `sample` and `analyze_tickets(sample, k=2)` in Section 18, trace:

1. Which ID is skipped as a duplicate?
2. What is the FIFO order?
3. Which two tickets are in top-k?
4. Why does T02 keep priority 80 rather than changing to 99?
5. If k = 0, what results must still be computed?

*Check answers:* the second `T02` ticket is skipped; FIFO is `T01, T02, T03, T04, T05`; top-2 are `T04, T02`; first record is retained; when k = 0, map, deque, and duplicate count are still computed.

### Exercise 13 — Combining Multiple Structures

Design a document management system needing: lookup by ID, FIFO processing, listing documents created within a time range, and fetching the 20 highest-priority documents. Choose dedicated structures or indices and state the **consistency invariant** when deleting a document.

### Exercise 14 — Data Source Durability

Why do an in-memory Python deque and dict fail to guarantee data survives server restarts? If zero submissions may be lost across multiple workers, what components/guarantees must be added?

### Exercise 15 — Evaluating Structures by Cost

Tabulate two options:

- A: store everything in a list, scan for IDs, fast end-append.
- B: keep a list for order and a dict for ID lookup.

If every insert must update both, compare total cost as lookup count rises, and explain how to handle partial failure if one structure updates while the other fails.

## 24. Checklist When Choosing Data Structures

1. **What is the input?** Key types, values, item count n, key length, vertex/edge counts?
2. **What is the dominant operation?** Positional lookup, key lookup, range query, insert/delete, priority, or FIFO?
3. **What order is needed?** Insertion order, timestamp, ascending key, priority, or global order?
4. **Must results be exact or can they be approximate?** Would a Bloom filter fit?
5. **What complexity guarantee applies?** Worst-case, average/expected, or amortized?
6. **Is there an index build cost?** Are there enough queries to pay it off?
7. **Are updates or deletions frequent?** Will a read-optimized index become write-expensive?
8. **What is the RAM budget?** Accounted for input, output, caches, pointers, heap, and stack?
9. **Must data persist long-term?** Need a database, snapshots, WAL, or durable queue?
10. **Are there multiple threads/workers?** Need locks, transactions, acks, idempotency, or unique constraints?
11. **If using multiple auxiliary structures, what is the consistency invariant?** Is there a stale-entry strategy?
12. **Does data change over time?** Are indices updated/rebuilt properly?
13. **Tested empty, duplicate, tied-priority, and adversarial inputs?**
14. **Do benchmarks share the same functional contract across sizes and target environments?**
15. **Was the choice driven by mandatory constraints rather than a single Big-O row?**

## Key Takeaways

- **Data structure selection starts from operations and specifications**, not from a structure name that "sounds fast."
- **Dynamic arrays** excel at indexed access and end appends; **linked lists** help when editing links at a known node, yet perform poorly on random access.
- **Stacks/queues/deques** enforce LIFO/FIFO ordering; **hash maps/sets** provide fast average/expected key lookup and membership checks.
- **Ordered structures** like balanced trees/B-trees fit range queries; **heaps** fit priority/top-k tasks, yet do not support arbitrary key lookups like maps.
- **Tries**, **bitsets**, **Bloom filters**, **DSU**, and **graph representations** serve specialized operations; know their boundaries to avoid misuse.
- **O(1) expected**, **O(1) amortized**, and **O(1) worst-case** are distinct statements. Never extrapolate a small-data benchmark into a universal guarantee.
- **Multiple structures can work together** to serve multiple operations, at the price of extra RAM, update cost, and consistency invariants.
- When data lives across **operating systems, networks, databases, and multi-worker systems**, durability, concurrency, I/O, and business correctness matter just as much as asymptotic complexity.

**Self-check question:** A service currently uses a list to store 10 million records, yet needs thousands of ID lookups per second, extraction of the highest-priority item, and strict adherence to a RAM cap. Which operations and measurements would you specify first, which candidate structures would you choose, and how would you prove your optimization never drops, duplicates, or misorders records?
