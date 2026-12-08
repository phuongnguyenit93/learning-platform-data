# The Role of Data Distribution and Real Operation Sequences

In data structures analysis, asking "does this operation take O(1), O(log n), or O(n)?" is a starting point, not the whole answer. Two programs both using a hash table, storing one million items, and running one hundred thousand operations can still differ sharply in runtime, memory, and latency. The reason lies in **the shape of the data**, **how accesses are distributed**, **the order in which operations arrive**, and **how the structure's state evolves**.

This lesson belongs to the **Specifications and Costs** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. Using arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, we explore how to connect operation specifications with time/memory analysis to pick structures suited to real-world problems.

## 1. Operation specifications come before choosing a structure

A **specification** states what a structure must do and which conditions must always hold. **Cost analysis** determines how much work those tasks require under explicit assumptions.

For instance, for a product catalog, "search for a product" is not yet clear enough. We must know whether we search **by exact SKU**, **by price range**, or **by insertion order**. A hash table fits exact-key access; a balanced search tree supports both key lookup and ordered queries; an array fits positional access and sequential scans.

Key questions to lock down:

1. **Operation mix:** lookups, inserts, deletes, updates, traversals, range queries, min/max extraction, front/back access, relationship checks…?
2. **Invariants:** are keys unique; must order be preserved; must a tree stay balanced; does a heap enforce priority rules?
3. **Scale and scope:** how many items *n*, how many queries *q*, how many vertices *V* and edges *E*?
4. **Distribution and history:** are keys heavily duplicated; do values arrive sorted or random; are accesses concentrated on a few items or spread evenly; do inserts and deletes occur in batches or interleaved?
5. **Performance goals:** optimize total time, per-operation latency, tail/maximum latency, peak memory, or stability under adversarial data?

A complex probabilistic model is not always necessary. Counting operation frequencies, data sizes over time, and prominent data traits often eliminates unsuitable candidates quickly.

## 2. Distinguishing four cost concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Worst case** | How bad can a single operation get across allowed states/inputs? | Hash table lookup can reach O(n) under heavy collisions, depending on collision handling. |
| **Expected case** | What happens on average under the stated random model? | Hash table lookup is O(1) expected when hashing distributes well and load factor is controlled. |
| **Amortized** | Across **the whole sequence** of operations, do cheap calls offset occasional costly ones? | Appending to a dynamic array is O(1) amortized under geometric capacity growth. |
| **Observed cost** | On real data, code, and hardware, what are actual latency and memory? | Contiguous arrays generally benefit from better memory locality than linked lists when scanning. |

Three common pitfalls:

- **O(1) amortized does not mean O(1) every time.** Growing a dynamic array can still copy O(n) elements on one call.
- **O(1) expected is not a guarantee for every key.** Expected bounds hold only under stated hashing and data/randomization assumptions.
- **Equal operation counts do not guarantee equal runtimes.** Insertion position, current size, memory locality, and implementation details all alter actual cost.

Suppose a sequence has *m* operations. If the cost of the *i*-th operation when the structure is in state *Sᵢ* is *cᵢ*, then:

\[
T_{\text{total}}=\sum_{i=1}^{m}c_i(S_i,\text{input}_i),\qquad
\overline{T}=\frac{T_{\text{total}}}{m}.
\]

This expresses total sequence cost; it is **not** a claim that every operation costs the same. For memory as well, inspect **peak usage over time**, plus allocated capacity not yet freed.

## 3. What does "data distribution" include?

In practice, separate **the distribution of stored items** from **the distribution of access requests**.

### 3.1. Distribution of stored data

- **Order:** ascending, descending, random, or grouped by an attribute. For an unbalanced binary search tree, **insertion order** matters more than knowing the key set alone.
- **Duplication:** one million records across only one thousand distinct keys? Clarify whether the structure permits duplicate keys, overwrites values, or counts frequencies.
- **Spread / domain:** contiguous IDs, sparse IDs, short/long strings, skewed weight distributions… all impact encoding, footprint, and comparison/hashing cost.
- **Relationship shape:** in graphs, edge counts and vertex degree distributions dictate per-vertex work when scanning adjacency lists.
- **Churn / volatility:** steady count, monotonic growth, or frequent growth and shrinkage shape allocation and reclamation needs.

### 3.2. Distribution of accesses

- **Uniform:** every item has roughly equal probability of being queried.
- **Skewed:** a tiny group of keys receives heavy reads or updates; commonly called **hot keys**.
- **Temporal locality:** recently accessed items are likely to be accessed again soon.
- **Spatial locality:** after accessing index *i*, code often accesses index *i + 1*.
- **Correlated:** viewing one product may trigger lookups of related products in a graph.

**Important note:** queries concentrating on a single hot key **do not automatically increase hash collisions**. Collisions occur when **different keys** map to the same slot/bucket. High query frequency on one key can affect caching, lock contention, or data-region heat, which must be evaluated separately.

## 4. How distributions affect each structure

| Structure | Notable data/operation pattern | Cost consequence |
| --- | --- | --- |
| **Array, dynamic array** | Indexed reads, sequential scans; front/middle inserts/deletes; batched growth | Indexed access O(1); middle insert/delete typically O(n); end append O(1) amortized with suitable growth policy. |
| **Linked list** | Whether node reference is already held vs. searching from head; frequent head/tail edits | Insert after known node O(1) in singly linked list; positional lookup typically O(n). Tail append O(1) if tail reference maintained. |
| **Stack** | Consecutive pushes before pops; maximum depth | Push/pop O(1) or O(1) amortized depending on implementation; memory depends on peak depth and allocated capacity. |
| **Queue/deque** | Continuous streams vs. bursty traffic; maximum queue length | Enqueue/dequeue O(1) or O(1) amortized with suitable deque/circular buffer; array queues shifting on front removal can take O(n). |
| **Hash table** | Hash quality, duplicate keys, load factor, collisions, table expansions | Lookup/insert/delete typically O(1) expected under standard assumptions; can hit O(n) adversely, and resizing causes latency spikes. |
| **Search tree** | Insertion order, balance state, range-query mix | Unbalanced BST can reach O(n) height; balanced trees keep O(log n) height and support ordered queries. |
| **Heap** | Incoming priority pattern, extraction count, queue size | Binary heap peeks min/max in O(1), inserts/extracts in O(log n) worst case; priority values affect actual swap counts. |
| **Graph** | Edge count, per-vertex degree, density, edge-check vs. neighbor-scan mix | Adjacency lists use O(V + E) memory; full-graph BFS/DFS is O(V + E); single-vertex work scales with vertex degree. |

**Memory costs and invariants** also vary by choice: linked-list nodes add pointers; hash tables reserve spare buckets; balanced trees store balance metadata; heaps enforce priority invariants; graphs choose between adjacency lists and matrices. Complexities in the table reflect standard models and do not replace checking concrete APIs.

## 5. Case 1: same key set, different insertion orders into a tree

Suppose we insert keys **1, 2, 3, 4, 5** into an **unbalanced binary search tree (BST)** once each.

~~~text
Insert in order 1, 2, 3, 4, 5:

1
 \
  2
   \
    3
     \
      4
       \
        5

The tree degenerates into a long chain.
~~~

Nothing is strange about the key set itself; **ascending insertion order** produces the tall tree. Whenever each new key exceeds all prior keys, the *k*-th insertion walks past *k − 1* nodes. For *n* keys, total comparisons in this model are:

\[
0+1+2+\cdots+(n-1)=\frac{n(n-1)}{2}=\Theta(n^2).
\]

For example, with **10,000** keys inserted in ascending order, this yields roughly **49,995,000** comparisons against existing nodes. Shuffling or random insertion yields a shallower tree, yet an unbalanced BST **still cannot guarantee** O(log n) height in the worst case.

With **AVL** or **red–black trees**, rebalancing keeps height O(log n), giving every search/insert/delete an O(log n) upper bound under key comparisons; inserting *n* items totals O(n log n).

**Lesson:** when input naturally arrives in ascending order (sequential IDs, event timestamps), insertion order is a critical input property. If you need range queries or sorted traversal, choose a balanced tree rather than relying on an unbalanced BST.

## 6. Case 2: data with hot keys and choosing a lookup strategy

Suppose a store has **100,000 products** and runs **1,000** exact lookups by SKU. Two options:

**A.** Store an unsorted list; each lookup scans from the front until finding the SKU.

**B.** Build a dictionary/hash table mapping **SKU → product**, then look up by SKU.

If queried products sit roughly uniformly across positions and all queries succeed, each scan averages around **50,000** checks. One thousand scans mean roughly **50 million** checks. With a well-behaved hash table, building takes O(n) expected and **1,000** lookups add roughly O(1,000) expected.

In exchange, Option B requires **memory for the index structure** and maintenance on SKU additions, deletions, or edits. If querying **only once**, building a hash table may not pay off; a single scan suffices. This shows why **operation counts and order** belong in the decision.

### What if 90% of queries ask for the same SKU?

Under skewed access, linear-scan checks depend on **where the hot SKU sits** in the list. Moving hot items toward the front can lower the average, yet reordering adds overhead and may violate original-order requirements. A hash table still handles collisions based on **distinct keys and the hash function**, not simply because one SKU is queried heavily.

In multi-threaded systems, a hot key can also cause **update contention** when many requests mutate the same record. That is a concurrency and synchronization concern, not solved merely by swapping data structures.

## 7. Case 3: operation sequences revealing amortized costs

Dynamic arrays typically grow capacity geometrically (e.g., doubling) when full. During an expansion, they allocate a new buffer and copy old items:

~~~text
Items | Previous capacity | On next append
  1   |         1         | expand to 2
  2   |         2         | expand to 4
  4   |         4         | expand to 8
  8   |         8         | expand to 16
~~~

Starting from capacity 1 and doubling when full, across **n** end appends, total items copied during expansions follow:

\[
1+2+4+\cdots < 2n.
\]

Plus **n** writes for the new elements, total cost is O(n), i.e., **O(1) amortized per append**, even though one individual expansion costs O(n).

This depends on **the growth policy**. If an array reallocated and copied everything after **every** append, a sequence of **n** appends could take Θ(n²). Conversely, with geometric growth, if per-append latency spikes must be avoided, preallocate capacity upfront or pick another structure when strict peak latency matters.

### Push/pop sequences and peak memory

Consider two programs both executing **50,000 pushes** and **50,000 pops** on a stack:

~~~text
Sequence A: push × 50,000, then pop × 50,000
            Maximum depth = 50,000 elements.

Sequence B: repeat 50,000 times { push; pop; }
            Maximum depth = 1 element.
~~~

Both sequences have the same operation counts, yet **maximum live element counts** differ dramatically. In a dynamically allocated stack, **reserved** memory can also remain large after a spike depending on shrink policy; distinguish allocated capacity from live items.

A similar situation happens in **queues**: if requests arrive faster than they are processed for a period, queue length can surge even though enqueue and dequeue are O(1). Monitor **peak queue length**, wait latency, and burst handling.

## 8. Case 4: sparse graphs, dense graphs, and high-degree hubs

Suppose a graph has *V* vertices and *E* edges. With **adjacency lists**, each vertex stores a list/set of neighbors:

~~~text
A: [B, C, D, E]    ← A has degree 4
B: [A]
C: [A]
D: [A]
E: [A]
~~~

Here listing A's neighbors takes Θ(4), whereas B's takes Θ(1). In large graphs, a few **hub vertices** can have huge degrees, causing variable per-vertex query latency even while full-graph BFS/DFS keeps an O(V + E) upper bound with adjacency lists and visited tracking.

| Common question | Adjacency list | Adjacency matrix |
| --- | --- | --- |
| Memory | O(V + E) | O(V²) |
| Check edge **u → v** | O(deg(u)) if neighbor list unindexed; can be O(1) expected with neighbor hash sets | O(1) |
| List all neighbors of **u** | O(deg(u)) | O(V) |
| Full-graph BFS/DFS | O(V + E) | O(V²) |

These figures assume direct vertex lookup and standard neighbor list/set operations. For **sparse** graphs (*E* small relative to *V²*), adjacency lists save memory. For **dense** graphs with frequent pair checks and enough RAM, an adjacency matrix can fit well.

Degree distribution also affects parallel work partitioning: if 90% of edges attach to a handful of hubs, splitting **vertices** evenly across threads may leave **edge work** badly unbalanced. Measure edge counts traversed and actual worker load.

## 9. Case 5: priorities, ties, and ordering in a heap

A **binary min-heap** preserves the invariant: **a parent's priority is no greater than its children's**. Because its shape is a nearly complete binary tree typically stored in an array, heap height is O(log n).

- **peek** lowest-priority-value item: O(1).
- **push** an item: O(log n) worst case.
- **pop** lowest-priority-value item: O(log n) worst case.
- **heapify** from *n* items: O(n) via bottom-up construction.

Priority distribution affects **actual comparison and swap counts**, without altering the O(log n) worst-case bound of binary heap push/pop. When multiple items share the same priority, a standard heap **does not guarantee arrival-order stability**. To break ties FIFO among equal priorities, attach a **monotonically increasing sequence number**:

~~~python
import heapq
from itertools import count

pending = []
sequence = count()

def enqueue(priority, task):
    heapq.heappush(pending, (priority, next(sequence), task))

def dequeue():
    priority, _, task = heapq.heappop(pending)
    return priority, task

enqueue(2, "send invoice")
enqueue(1, "handle error")
enqueue(2, "save report")

assert dequeue() == (1, "handle error")
assert dequeue() == (2, "send invoice")
assert dequeue() == (2, "save report")
~~~

Here the sequence counter guarantees stability **among equal-priority items** while avoiding direct comparisons between **task** objects. If strict arrival order is all you need, a plain queue suffices; when priority extraction is needed, a heap pays off even though extraction is costlier than a queue.

## 10. Operation sequences and invariants must be evaluated together

Structure selection also depends on how one operation affects subsequent operations.

| Operation sequence | What changes after each step? | Structures to consider |
| --- | --- | --- |
| Append then repeated random indexed access | Positions stay stable when appending only at end | Array / dynamic array. |
| Continuous inserts and deletes at front | Plain arrays must shift elements | Linked list with head; deque if both ends are used. |
| Repeated ID lookups, rare mutations | Build index once, query many times | Hash table/map; add an ordered structure if range queries are needed. |
| Sequential insertion of time-increasing keys | Unbalanced BST risks skewing | Balanced tree or other structure matching query spec. |
| Priorities mutate while waiting | Heap must restore invariant and locate items to adjust keys directly | Indexed heap with position tracking, or push updated entries and skip stale ones on pop per policy. |
| Delete vertices/edges then query connectivity | Adjacency lists/matrices must reflect updates; old visited sets go stale | Graph model supporting required mutations and queries. |

For example, repeatedly reading the *k*-th item of a linked list turns positional lookups into an O(n) bottleneck despite fast inserts. Switching to an array makes front insertion O(n). No single structure optimizes everything if the specification demands conflicting capabilities.

In a **circular-array queue**, invariants can include: **head** points to the valid front item, **size** counts active items, and slot indices wrap modulo capacity. Dequeuing merely advances **head** without shifting elements. By contrast, a contiguous-array queue that shifts every remaining element on each dequeue pays O(n) per front removal as the queue grows. Two implementations of the same "queue" name can have completely different costs.

## 11. From job description to a real workload profile

Before choosing a structure, draft a minimal **workload profile**:

| Metric to observe | Measurement or question | Why it matters |
| --- | --- | --- |
| Operation mix | What % are get, insert, delete, scan, min/max? | Dominant operations drive total runtime. |
| Size over time | Average *n*, max *n*, growth/shrink frequency | Predicts RAM, expansions, tree/heap depth. |
| Duplicates & distinct keys | How many total entries vs. distinct keys? | Guides map, multimap, set, or frequency counting. |
| Hot-key concentration | What share of queries hits the top 1%, 5%, 10% keys? | Reveals skew, caching benefit, and lock contention. |
| Insertion order | Ascending, chronological, batched, or random? | Explains tree skew, resizing, and batch spikes. |
| Positional distribution | Are edits at front, middle, or back? | Separates array, linked list, and deque. |
| Graph shape | *V*, *E*, degree distribution, density | Guides edge storage and reveals hub latency. |
| Latency and memory | Median, p95/p99, max, allocations, peak RAM | Exposes resize pauses and rare costly calls. |

The short Python script below **summarizes a request distribution**, without pretending to benchmark a structure's speed:

~~~python
from collections import Counter

# Each event is (operation, key).
events = [
    ("put", "SP-01"),
    ("put", "SP-02"),
    ("get", "SP-01"),
    ("get", "SP-01"),
    ("get", "SP-02"),
    ("delete", "SP-02"),
    ("get", "SP-01"),
]

counts = Counter(op for op, key in events)
lookups = Counter(key for op, key in events if op == "get")
lookup_total = sum(lookups.values())

hot_key = lookups.most_common(1)
hot_share = (
    hot_key[0][1] / lookup_total
    if lookup_total else 0.0
)

present = set()
peak_distinct_keys = 0
for op, key in events:
    if op == "put":
        present.add(key)
    elif op == "delete":
        present.discard(key)
    peak_distinct_keys = max(peak_distinct_keys, len(present))

print("Operation counts:", counts)
print("Hottest key share of gets:", hot_share)
print("Peak distinct keys present:", peak_distinct_keys)
~~~

This code assumes **put** creates or updates a unique key and **delete** removes a key if present. For duplicate-key records or multimaps, adjust the counting logic to match the specification. In production systems, also track element shifts, key comparisons, rehashes, tree heights, queue depths, and degrees of traversed vertices.

### Test matrix to avoid biased conclusions

Never benchmark solely on one randomly shuffled array. Test at least the workload patterns **relevant to your application**:

| Data shape | Operation sequence | What to check |
| --- | --- | --- |
| Ascending keys vs. shuffled keys | Sequential insert, then search and delete | Does a BST skew? Does a balanced tree hold bounds? |
| Well-spread keys vs. collision-prone keys | Keyed get/put | How does the hash table handle collisions and growth? |
| Uniform access vs. hot-key access | Repeated get/update bursts | Impact on wall-clock time, caching, and contention under concurrency. |
| Steady size vs. bursty growth | Continuous appends, interleaved insert/delete | Latency spikes, allocated RAM, and shrink behavior. |
| Sparse graph vs. hub-heavy graph | List neighbors, check edges, BFS | Degree-driven cost and edge-storage trade-offs. |
| Many tied priorities | Priority enqueue/dequeue | Tie-breaking order and priority-update costs against spec? |

**Keep benchmarks fair:** compare sequences producing identical observable outcomes, account explicitly for index-build cost, run large enough inputs to trigger costly paths, and measure both time and memory. Separate **initialization**, **steady-state**, and **teardown** phases; p99 latency often matters more than mean latency in latency-sensitive services.

## 12. Process for selecting a structure from distributions and operation sequences

Suppose a problem stores millions of events, frequently asks "what is the event with this ID?", occasionally asks for "all events in this time window," and receives events in bursts:

1. **Lock down the specification:** are IDs unique? Is chronological order needed? Are updates/deletes supported?
2. **Measure the workload:** how many ID queries, how many range queries, batch sizes, maximum entries?
3. **List candidates:** hash table by ID for exact lookups; balanced tree or sorted array by timestamp for range queries; one structure alone may not serve both well.
4. **Estimate total cost:** index construction and maintenance + queries + allocations + memory. If maintaining two structures together, enforce the invariant that **an event is added/removed consistently in both**.
5. **Test on representative sequences:** ascending keys, hot-key reads, large write bursts, sizes crossing resize thresholds; check both mean and spike latency.
6. **Choose by real goals:** favor stability under hard latency bounds; favor fast key lookup if it dominates load; favor compact layouts if RAM is tight.

A concise decision guide:

~~~text
Known position & heavy random reads?          ──► Array
Frequent insert/delete after a known node?    ──► Linked list
Last-in, first-out retrieval?                 ──► Stack
First-in, first-out retrieval?                ──► Queue/deque
Frequent exact-key lookups?                   ──► Hash table
Ordered/range queries with continuous edits?  ──► Balanced search tree
Extracting highest/lowest priority item?      ──► Heap
Traversing relationships among objects?       ──► Graph
~~~

This diagram is a **directional heuristic**, not a substitute for specification and benchmarking; real problems often combine multiple structures.

## 13. Self-check questions

1. Two programs both execute 100,000 pushes and pops. Why can their peak memory differ enormously?
2. Why does an unbalanced BST perform differently on the exact same keys `1..10,000` when insertion order changes?
3. A single SKU receives 80% of all lookups. Is that enough to conclude the hash table suffers heavy collisions? Why or why not?
4. How can appending to a dynamic array have **one O(n) call** while still achieving **O(1) amortized** cost?
5. If most queries list neighbors in a sparse graph, which edge storage should you consider? When does an adjacency matrix merit consideration?
6. If 1% of requests take 100 ms due to rehashing or buffer growth while the rest take under 1 ms, does average latency fully capture user experience?

**Key point to remember:** a data structure's cost is a joint property of **structure + implementation + input distribution + operation sequence + measurement objective**. Big-O bounds clarify limits and scaling trends; data distribution, operation order, invariants, and empirical measurements determine which structure fits a concrete problem best.
