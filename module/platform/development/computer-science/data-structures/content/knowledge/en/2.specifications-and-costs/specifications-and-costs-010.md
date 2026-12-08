# Memory per Element and Allocation Overhead

## 1. Why can two `O(n)`-space structures use very different amounts of RAM?

In the **Specifications and Costs** chapter, saying a data structure uses `O(n)` memory only describes **how memory demand scales with element count**. It does not reveal how many bytes each element needs, how many spare slots are reserved, what pointers each node adds, or the overhead of allocating and freeing regions.

For example, to store `100,000` 64-bit integers:

- A **contiguous value array** needs `100,000 × 8 = 800,000` bytes for data alone, before container metadata.
- A **singly linked list** where each node holds an 8-byte value and an 8-byte `next` pointer needs at least `100,000 × 16 = 1,600,000` bytes for node fields, before per-node allocation overhead.
- A **doubly linked list** adding a `prev` pointer needs at least `100,000 × 24 = 2,400,000` bytes for node fields under the same model.

All three use `O(n)` memory, yet their constant multipliers differ sharply. In real environments, alignment padding, object headers, allocator bookkeeping, and language-level data representations can widen the gap further.

In **COMPUTER_SCIENCE_DATA_STRUCTURES**, this analysis applies across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**. Computing memory per element helps choose structures meeting invariants, operations, time goals, and RAM limits together.

**After this lesson, you should be able to:**

1. Separate payload storage from pointers, metadata, alignment, and reserved slots.
2. Estimate per-element cost for common structures under stated assumptions.
3. Explain the effects of fragmented per-node allocations, array expansion, fragmentation, and peak memory.
4. Measure and compare real memory without mistaking a container's shallow size for all referenced data.

## 2. A practical memory accounting model

Suppose a structure holds `n` active elements with capacity `c ≥ n`. An estimation model is:

\[
M_{\text{total}} \approx M_{\text{container}} + M_{\text{payload}} + M_{\text{links/index}} + M_{\text{reserved}} + M_{\text{allocator}} + M_{\text{temporary}}
\]

Where:

| Component | Meaning | Example |
| --- | --- | --- |
| `M_container` | Container management metadata | Element count, head/tail pointers, capacity, bucket array header |
| `M_payload` | Actual domain data | Integers, records, keys, and values |
| `M_links/index` | Links, indices, per-node metadata | `next`, `prev`, `left`, `right`, hash values, balance info |
| `M_reserved` | Allocated space not currently holding active elements | Unused slots in a dynamic array or hash table |
| `M_allocator` | Allocator block headers, alignment, fragmentation loss | Padding or unusable gaps |
| `M_temporary` | Memory created during operations | New array during resize, queue during BFS, sorting buffer |

This is an **accounting checklist**, not a rigid formula every runtime enforces. Avoid **double-counting**: if `M_payload` already includes a whole object, do not add its fields again in `M_links/index`; if bucket size already includes metadata, do not add that metadata twice.

Two frequently confused metrics:

- **Memory per active element:** `M_total / n` for `n > 0`. This rises with lots of spare slots or many small nodes carrying individual headers.
- **Additional memory per operation:** extra RAM required during insert, delete, expansion, or traversal. This can exceed steady-state memory.

### Assumptions about bytes and pointers

Hand calculations in this lesson use a **simplified 64-bit machine model**: an integer or pointer is 8 bytes wide, ignoring object headers, padding, and library overhead unless stated otherwise. These are **not fixed measurements** for Python, Java, C++, or all 64-bit systems. Real object sizes depend on ABI, types, pointer compression, alignment rules, compilers, allocators, and runtimes.

For example, in C, a `uint64_t` array can store values directly in contiguous 8-byte slots. In Python, a `list` generally holds **references** to objects while each `int` object carries its own memory and header; taking `n × 8` as the total RAM of a `list[int]` is inaccurate.

## 3. Per-element cost in common structures

### 3.1. Static and dynamic arrays

An array storing `n` values inline, each `s` bytes wide, has data storage:

\[
M_{\text{array-data}} = n \times s
\]

For a **dynamic array** with allocated capacity `c`, container storage is `c × s`, of which `(c - n) × s` bytes sit in unused slots. Add size, capacity, and container metadata for the total estimate.

Example: a dynamic array storing `100,000` 8-byte keys inline with `capacity = 125,000`:

| Item | Calculation | Result |
| --- | --- | --- |
| Slots holding keys | `100,000 × 8` | `800,000` bytes |
| Total allocated slots | `125,000 × 8` | `1,000,000` bytes |
| Reserved unused slots | `25,000 × 8` | `200,000` bytes |
| Storage cost per active element | `1,000,000 / 100,000` | `10` bytes/element |

Thus each 8-byte element effectively **carries 10 bytes of container storage** due to 25% reserve overhead in this example. In return, appending at the end avoids immediate allocation while spare slots remain.

Arrays also enjoy a practical benefit: contiguous layout typically favors CPU caching and prefetching during scans. Note that if an array holds pointers to scattered heap objects, only the **pointers** are contiguous; referenced objects need not sit adjacent.

### 3.2. Linked lists: pointers and allocation counts

A typical singly linked list node contains:

```text
┌─────────────────┬─────────────────┐
│ Value: 8 bytes  │ next: 8 bytes   │
└─────────────────┴─────────────────┘
           16 bytes of node fields
```

In a doubly linked list, each node also carries `prev`:

```text
┌─────────────────┬─────────────────┬─────────────────┐
│ prev: 8 bytes   │ Value: 8 bytes  │ next: 8 bytes   │
└─────────────────┴─────────────────┴─────────────────┘
                 24 bytes of node fields
```

These numbers are **modeled field sizes**, not final RAM usage. Each separate allocation can incur allocator headers, alignment padding, and management overhead. Nodes may also scatter across the heap, forcing pointer-chasing reads.

Linked lists excel when inserts/deletes at a known position only rewire a few links instead of shifting an entire array. Yet if you must locate the node first, search still takes `O(n)`; extra pointer memory and allocation cost pay off only when the workload genuinely benefits.

### 3.3. Stack, queue, and heap: look at *how they are implemented*

**Stack** (LIFO) and **queue** (FIFO) are abstract data types; they do not dictate a fixed memory layout:

| Structure / implementation | Container memory | Characteristic allocation and cost |
| --- | --- | --- |
| Dynamic-array stack | `O(c)` slots | Typically allocates in batches on capacity growth; end `push` is amortized `O(1)` |
| Linked-list stack | `O(n)` nodes and links | May allocate one node per `push`, unless backed by a node pool |
| Circular-array queue | `O(c)` slots | Reuses front slots after dequeue; avoids shifting elements |
| Linked-list queue | `O(n)` nodes and links | Efficient head/tail operations at the cost of many nodes and individual allocations |
| Array-backed binary heap | `O(c)` slots | Minimal link overhead; priority insert/extract typically `O(log n)` |

An array-backed binary heap avoids `left/right` pointers on each element; with 0-based indexing, children of index `i` sit at `2i + 1` and `2i + 2`. This is a **layout trade-off to save memory** while preserving the heap invariant.

> **Distinguishing two meanings of "stack" and "heap":** *stack* and *heap* here are data structures. "Call stack" and "heap memory" refer to program memory regions and allocation management. A stack data structure can live inside an array allocated on heap memory; a binary heap is purely a data organization, not a memory allocator.

### 3.4. Hash tables: the cost of empty slots

A hash table usually keeps empty space to limit collisions. Let `m` be the slot/bucket count and `n` the entry count; the **load factor** is:

\[
\alpha = \frac{n}{m}
\]

If each slot occupies `b` bytes and all slots are allocated upfront, the table occupies `m × b` bytes—roughly `b / α` bytes per stored entry. For example, assuming a bucket takes 8 bytes, `n = 1,000`, and `m = 2,000` (`α = 0.5`):

- Bucket memory: `2,000 × 8 = 16,000` bytes.
- Average bucket overhead per active entry: `16` bytes, even though one slot is only 8 bytes.
- This **excludes** status flags, associated values, key objects, metadata, and collision-chaining nodes.

With **open addressing**, higher load factors save empty slots at the cost of longer probe sequences on collisions. With **separate chaining**, beyond the bucket array, each bucket holds collision nodes/links. Both approaches can need temporary memory during **rehashing** when growing the table.

Do not assume hash tables are always "memory-expensive": under heavy key-lookup workloads, extra table memory buys `O(1)` expected lookup time; the right choice depends on load factor, key distribution, and implementation.

### 3.5. Trees: links and invariant metadata

A binary tree node holding an 8-byte value plus 8-byte `left` and `right` pointers needs at least 24 bytes of core fields in our model. Trees adding a `parent` pointer, height, color bit, or balance factor need more. Concrete struct layout and alignment determine real size.

Examples:

| Structure | Why extra memory is used | Trade-off |
| --- | --- | --- |
| Binary search tree | Two child links | Maintains key ordering |
| AVL / red–black tree | Links plus balancing metadata | Guarantees `O(log n)` search/insert/delete when invariants hold |
| Array-backed binary heap | Usually only array capacity reserve | Fast min/max without per-node links |

Balanced search trees support range queries and ordered traversal that plain hash tables do not offer directly. Implementation complexity and per-node metadata can be a worthwhile price when **key ordering** is mandatory.

### 3.6. Graphs: memory depends on `V`, `E`, and representation

Given `V` vertices and `E` edges:

| Representation | Asymptotic memory | Notable costs |
| --- | --- | --- |
| Adjacency list | `O(V + E)` | List header per vertex plus edge entries |
| Adjacency matrix | `O(V²)` | Allocates a cell for every vertex pair, even absent edges |
| Edge list | `O(V + E)` if vertex metadata included | Endpoint pairs; lacks direct neighbor lookup without an index |

Example **directed** graph with `V = 10,000`, `E = 30,000`:

- An adjacency matrix storing **1 bit per vertex pair** needs at least `10,000² / 8 = 12,500,000` bytes for bits alone; at **1 byte per cell**, it needs `100,000,000` bytes. Both are `O(V²)`, with very different real footprints.
- A modeled adjacency list using an 8-byte reference per edge and an 8-byte list header per vertex needs `30,000 × 8 + 10,000 × 8 = 320,000` bytes for those counted items, **excluding** container, allocator, and object overhead.

Thus sparse graphs usually favor adjacency lists. Yet when checking "is there an edge from `u` to `v`?" at high frequency, an adjacency matrix gives `O(1)` lookups if RAM allows. In undirected graphs, each edge typically appears in both endpoints' adjacency lists, totaling roughly `2E` neighbor entries.

## 4. Cost of allocation and deallocation operations

### 4.1. What can a single allocation cost?

When requesting new memory, costs beyond payload bytes can include:

1. **Allocator time:** finding a fitting block, updating metadata, synchronizing across threads if needed, and requesting OS pages when necessary.
2. **Metadata and alignment:** allocators may add block headers or round sizes up to alignment boundaries.
3. **Fragmentation:** total free RAM may suffice, yet be split into gaps unsuitable for a contiguous allocation; or allocated blocks exceed actual payload size.
4. **Memory locality:** scattered nodes can cause frequent cache misses during traversal, even when Big-O time matches an array solution.
5. **Memory manager work:** garbage collectors or reference counting add tracking and reclamation overhead.

Therefore, **allocating one large block** versus **allocating tens of thousands of small blocks** can hold identical payload bytes while differing greatly in speed, overhead bytes, and cache behavior.

### 4.2. Internal and external fragmentation

**Internal fragmentation** is unused space inside an allocated block—such as a 32-byte block holding a 25-byte object. Spare capacity in an array is also unused space, though it should be tracked separately from allocator size rounding to pinpoint causes accurately.

**External fragmentation** happens when freed regions interleave with live allocations, leaving scattered free gaps. Its severity depends on the allocator, object compaction/movement, and allocation patterns; do not assume every linked list automatically suffers severe fragmentation.

For example, creating and deleting many tiny nodes with wildly differing lifetimes can leave the allocator holding poorly utilized pages. Conversely, allocating from a **pool or arena** in blocks can cut overhead and improve locality when objects share sizes or lifetimes.

### 4.3. Pools, arenas, and batch allocation

A **pool** preallocates space for many same-sized nodes and hands them out on demand. Benefits can include fewer general-purpose allocator calls, lower per-node metadata, and predictable allocation timing. Trade-offs include holding unused pool memory and difficulty reclaiming space piecemeal under mismatched lifetimes.

An **arena** groups many objects and frees them all together at once. This fits temporary graphs or nodes built for a single processing phase and discarded wholesale, but fits poorly when short- and long-lived objects interleave selectively.

In garbage-collected or managed languages, the runtime or standard library may already employ similar techniques; do not write a custom allocator before profiling a real bottleneck.

## 5. Buffer expansion: fast on average, yet with memory peaks

A dynamic array normally allocates **more slots than currently used**. When capacity runs out, it allocates a larger buffer, copies or moves elements over, and frees the old buffer.

```mermaid
flowchart TD
    A[Append an element] --> B{Free slot available?}
    B -->|Yes| C[Write to next slot]
    B -->|No| D[Allocate larger buffer]
    D --> E[Copy or move elements]
    E --> F[Reclaim old buffer]
    F --> C
```

Appending when space remains is typically `O(1)`; an expansion step can take `O(n)` to move `n` elements. When capacity grows by a fixed factor strictly greater than 1, expansion work spreads across the operation sequence, making **append `O(1)` amortized**. This does not mean every append takes the same number of steps.

With an old buffer of `c_old` slots and a new buffer of `c_new` slots, resizing often holds both buffers concurrently for a moment:

\[
M_{\text{peak-storage}} \approx (c_{old} + c_{new}) \times s
\]

For example, an array of 8-byte values filling `100,000` slots and growing to `150,000` slots:

| Phase | Allocated storage |
| --- | --- |
| Before resize | `100,000 × 8 = 800,000` bytes |
| After resize, old buffer freed | `150,000 × 8 = 1,200,000` bytes |
| Peak while both coexist during copy | `(100,000 + 150,000) × 8 = 2,000,000` bytes |

This counts only **peak buffer storage for the two arrays**, excluding headers, pointed-to objects, or other buffers. Some libraries or allocators can extend blocks in place; others must relocate the whole buffer. Never assume concurrent duplication always happens or never happens.

### Choosing a capacity growth factor

| Strategy | Potential benefit | Potential cost |
| --- | --- | --- |
| Fixed-increment growth | Few spare slots at small sizes | Excessive reallocations and copies at large element counts |
| Moderate factor, e.g., `1.5×` | Balances slack space and expansion count | Still incurs copies and peak RAM spikes on resize |
| Aggressive factor, e.g., `2×` | Fewer expansions across many workloads | Holds substantial unused capacity right after expansion |
| Known target with `reserve` | Avoids expansions during bulk loading | Wastes memory if estimated size is way too high |

Actual growth factors and formulas are **implementation details** of each container. Also, shrinking capacity after deletions can trigger repeated reallocations if shrink thresholds are overly eager.

## 6. Measuring memory in real programs

### 6.1. Distinguishing *shallow* and *deep* measurements

- **Shallow size**: direct memory of an object/container itself, usually including its array of references, without counting all objects it points to.
- **Deep/retained size**: cost of the object plus associated referenced data under a clear ownership rule. Avoid double-counting objects shared by multiple containers.
- **Peak memory**: maximum memory observed over a window; crucial during hash table building, resizing, or temporary indexing.
- **RSS / process memory**: OS-level resident memory of the process; includes runtime and unrelated data not visible in per-object inspections.

Credible measurements must specify **language, runtime/version, architecture, element size, and data types**, using identical workloads across candidates.

### 6.2. Python example: observing `list` storage growth

In CPython, `sys.getsizeof()` reports the direct size of a `list` object, including its internal reference array, **without adding the sizes of the `int` objects** inside:

```python
import sys

values = []
previous_size = sys.getsizeof(values)

for number in range(1, 101):
    values.append(number)
    current_size = sys.getsizeof(values)
    if current_size != previous_size:
        print(f"count={len(values):3d}; shallow_bytes={current_size}")
        previous_size = current_size

print("Final shallow size:", sys.getsizeof(values))
```

You will typically see size grow in **steps** rather than by a fixed increment per append, due to runtime overallocation policies. Never hardcode exact byte counts because they vary across Python versions and platforms.

To observe allocations during a Python code block, use `tracemalloc`:

```python
import sys
import tracemalloc

def measure(builder):
    tracemalloc.start()
    data = builder()
    current, peak = tracemalloc.get_traced_memory()
    shallow = sys.getsizeof(data)
    tracemalloc.stop()
    return {"shallow_bytes": shallow, "current_bytes": current, "peak_bytes": peak}

print("list:", measure(lambda: list(range(10_000))))
print("set: ", measure(lambda: set(range(10_000))))
```

`tracemalloc` captures only allocations tracked by Python's allocator tracer within the measurement scope; **it is not equivalent to the whole process's resident RAM**. `sys.getsizeof` and `tracemalloc` measure different things, so do not sum their outputs to compute total memory.

For fair comparisons, run multiple trials on equivalent inputs, record both steady-state and peak allocations, and note whether the new structure merely references pre-existing objects.

## 7. Selection scenarios: when bytes and time both matter

**Scenario A — Storing millions of IDs with frequent indexed reads.** If IDs have fixed width, a contiguous value array or specialized container saves RAM and speeds up scans. Linked lists add pointers and per-node allocations; O(1) insert/delete at known nodes rarely offsets that cost here.

**Scenario B — Very fast key lookup.** Hash tables reserve empty slots and may rehash, yet deliver `O(1)` expected lookup. Under rapid key growth, account for **peak memory during expansion**. If sorted key order is mandatory, a balanced search tree may fit better despite node pointers and metadata.

**Scenario C — Continuous task queue.** A circular-array queue reuses slots as items dequeue, avoiding per-item node allocations in typical designs. If **priority order** rather than FIFO is required, an array-backed binary heap fits well with `O(log n)` insert/extract.

**Scenario D — Traversing a large, sparse graph.** Adjacency lists scale memory as `V + E` and support efficient BFS/DFS. Still, account for `visited`, queue/stack, and temporary indices, which can take `O(V)` extra space. Total RAM planning must include all of them.

### Pre-selection checklist

1. **Invariants and operations:** need indexed access, key lookup, FIFO/LIFO, min/max, sorted order, or edge traversal?
2. **Element layout:** inline values or object references? Are objects shared across containers?
3. **Real scale:** what are max element count `n`, capacity `c`, vertices `V`, edges `E`, load factor `α`?
4. **Per-element overhead:** how many pointers, headers, status flags, and alignment bytes per node/bucket?
5. **Allocation pattern:** batch allocation or per-node? Are there resizes, rehashes, copies, or retained pool slack?
6. **System limits:** do both steady-state RAM and **peak RAM** fit? Could allocator overhead, cache misses, or GC hurt latency?
7. **Re-measure:** benchmark with representative data and workloads before premature optimization.

## 8. Mistakes to avoid

- **Reading `O(n)` as `n` bytes:** asymptotic notation hides bytes per element.
- **Confusing capacity with size:** an array with `size = 100` may have allocated far more than 100 slots.
- **Counting only payload:** forgetting links, headers, padding, empty buckets, and tree balance metadata.
- **Assuming one object means one allocation:** containers allocate in batches, objects share memory, or runtimes optimize allocations.
- **Ignoring peak memory:** a structure may fit steady-state RAM yet crash during resize or rehash.
- **Using `sys.getsizeof(list)` as total RAM of `list[int]`:** shallow size omits referenced objects.
- **Optimizing solely for bytes:** a tiny structure with slow access or brittle invariant maintenance may harm the overall system.

## 9. Knowledge check

1. Under a model where values and pointers are both 8 bytes, how many field bytes at minimum does a doubly linked list node holding a value, `prev`, and `next` have? Why is that not actual runtime memory cost?
2. A dynamic array has `size = 80,000`, `capacity = 100,000`, and 8 bytes per slot. Compute total container bytes, unused reserved bytes, and container bytes per active element.
3. A hash table has `n = 600` and `m = 1,200`. What is load factor `α`? How can increasing `α` affect memory and lookups?
4. When a 10,000-slot array fills and allocates a new 15,000-slot buffer, why can peak RAM exceed post-resize memory?
5. A team uses Python `list[int]` and wants total RAM used. Why is `sys.getsizeof(list)` insufficient? What observations should be combined?
6. For sparse graphs, adjacency lists usually save RAM over adjacency matrices. When might an adjacency matrix still be reasonable?

**Key point to remember:** evaluating data structure memory must progress from **payload bytes**, to **per-element management overhead**, **reserved capacity**, **allocation costs**, and **peak memory** during operations. Combine those estimates with invariants, operation timing, and empirical measurements to make sound structure choices.
