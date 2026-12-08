# Dangling References, Memory Leaks, and Unnecessary Retention

Removing an element from a data structure does not guarantee its memory is freed. Conversely, freeing an object does not make every pointer to that object disappear. These two seemingly opposite situations stem from the same root cause: **object lifetimes, ownership, and references** not being managed consistently.

This lesson belongs to the **Memory and Representation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. While building foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, we need to understand how each structure holds references, establish ownership invariants, and evaluate memory costs alongside operation time. The content focuses on three common issues: **dangling references/pointers**, **memory leaks**, and **unnecessary retention** (sometimes called *memory loitering*).

## 1. Two Foundational Concepts: Lifetime and Reachability

Before diagnosing memory bugs, distinguish:

- **Object lifetime:** the duration during which an object exists validly according to the language/runtime model. A pointer can still retain an address after the object's lifetime ends.
- **Reachability:** whether references can be followed from a set of *roots* to the object. Roots typically include global variables, static variables, active call stacks, and runtime-managed references; details depend on the environment.
- **Ownership:** which component is responsible for managing lifetime or freeing resources. This may be a program convention or supported by language/data types.
- **Usefulness:** whether the application actually still needs the object. An object can be **reachable yet no longer useful**.

Example of a reference graph in a garbage-collected (GC) program:

```text
GC root
   │
   ▼
cache ───────► entry A ─────► large payload
   │
   └─────────► entry B

temporary ──► result C    (when temporary goes out of scope and
                           no other references remain, C can
                           become unreachable)
```

A GC typically identifies which objects are **no longer reachable from roots** to reclaim; it cannot automatically know that `entry A` has lost domain value while `cache` still holds a strong reference. Conversely, in C/C++ with manual allocation, still holding an address in a variable does not prove the object at that address is still alive.

### 1.1. Three Distinct Failure Modes

| Situation | Object State | Reference State | Main Consequence |
| --- | --- | --- | --- |
| **Dangling reference** (*dangling*) | Object lifetime has ended or memory is no longer valid | Old pointer/reference still points to it | Reading/writing via the reference can cause *use-after-free*, undefined behavior in C/C++ |
| **Unmanaged memory leak** (*leak*) | Allocated memory remains unfreed | All valid means to free the memory may have been lost | Memory/resources accumulate over time |
| **Unnecessary retention** (*retention*) | Object remains alive and reachable | One or more strong references still hold it | GC cannot reclaim it even though the program no longer needs it |

**A single program can suffer from multiple issues simultaneously.** For example, a list node is removed from the structure while another object holds a dangling pointer to the freed node; elsewhere, a cache retains all historical results unboundedly.

### 1.2. Not All Used Memory Is a “Leak”

**Valid and still-needed allocations** are not leaks. Memory used for active user data, current pending queues, necessary indices, or bounded caches can be completely legitimate. Even after an object is reclaimed, the operating system does not necessarily regain memory immediately because the allocator or runtime may retain reserve pools for reuse.

Thus, ask three questions: **is the object still validly alive, does anything still point to it, and does the application still need it?** Three answers lead to three different remedies.

## 2. Dangling References and Use-After-Free

A **dangling reference** is a pointer or reference that no longer points to a valid live object. Severe bugs usually occur when the program **accesses through** that reference: *use-after-free* or *use-after-scope* (using after storage scope ends).

### 2.1. Example: Freeing While Retaining a Pointer

The following C++ snippet **intentionally illustrates a bug**; do not execute the commented access line:

```cpp
int* p = new int(42);
int* alias = p;             // Two pointers point to one object

delete p;                   // Object lifetime has ended
p = nullptr;                // Only clears access via p

// int x = *alias;           // WRONG: alias is still a dangling pointer; UB
```

`delete` does not automatically set all alias pointers (*aliases*) to `nullptr`. The address may still look “valid,” yet that memory has been returned to the allocator and may be reused. In C/C++, accessing an expired object this way causes **undefined behavior (UB)**: wrong values, data corruption, crashes, or erratic symptoms.

Setting **one** pointer to `nullptr` only prevents bugs via that variable; it does not resolve remaining aliases. Checking `p != nullptr` also does not prove the object is alive.

### 2.2. Example: Returning the Address of a Local Variable

```cpp
int* wrong() {
    int local = 7;
    return &local;          // WRONG: local expires when function returns
}

int correct() {
    int local = 7;
    return local;           // Correct: returns value
}
```

The pointer returned from `wrong()` cannot be validly used after the function returns. Compiler warnings about returning a local variable's address are signals to fix the design, not bugs to ignore because “it happened to run fine.”

To share data beyond function scope, return by **value**, use an object with a clear owner, or transfer ownership via an appropriate type, rather than returning the address of an expiring variable.

### 2.3. References Invalidated When a Dynamic Array Relocates

In C++, `std::vector` may relocate storage when growing. Pointers, references, and iterators pointing into the old region are **invalidated** if storage is reallocated.

```cpp
#include <vector>

std::vector<int> values{10, 20};
int* old_first = &values[0];

values.reserve(values.capacity() + 1); // Forces reallocation

// int x = *old_first;                    // WRONG: pointer is invalidated
int safe = values[0];                    // Re-fetches element via vector
```

This is why one should distinguish an **element's logical position** from the **physical address storing the element**. Accessing by valid index after completing the operation locates the element again, though **indices can also become logically stale** when insertions/deletions shift order. For ID-based structures, unique IDs or versions (*generations*) may be needed to avoid confusing a new object with a deleted one.

### 2.4. What About Garbage-Collected Languages?

In pure managed environments like standard Java, JavaScript, or Python, a strong reference to an object keeps the object alive; the GC does not reclaim an object while it remains referenced under the runtime's rules. However:

- A **weak reference** may no longer point to a live object; check the result when reading a weak reference.
- **Off-GC resource handles** (files, sockets, native memory, FFI) can still become invalid while the wrapper object remains alive.
- An old ID or index can become a **logically stale reference**, even without causing C/C++-style dangling pointer memory errors.

Do not label every stale reference in Java/Python as “use-after-free”; identify precisely which object, resource, or identifier became invalid.

## 3. Memory Leaks: Allocating Then Losing the Ability to Reclaim

A **memory leak** in the classic manual-memory sense happens when allocated memory continues occupying resources while the program has lost all valid paths to free it.

C example:

```c
#include <stdlib.h>

void leak_example(void) {
    int *numbers = malloc(100 * sizeof *numbers);
    if (numbers == NULL) return;

    numbers[0] = 7;
    // Forgot free(numbers): when function ends, local pointer disappears.
    // Allocated heap region remains unreclaimed.
}

void correct_example(void) {
    int *numbers = malloc(100 * sizeof *numbers);
    if (numbers == NULL) return;

    numbers[0] = 7;
    free(numbers);          // Finished using, return memory exactly once
}
```

If `leak_example()` is called repeatedly and allocations succeed, leaked memory grows with the number of calls. Unlike dangling references, the issue here is **failing to free**, not accessing an already-freed object.

Another common bug is **overwriting the sole owning pointer**:

```c
#include <stdlib.h>

void overwrite_pointer_demo(void) {
    int *p = malloc(10 * sizeof *p);
    if (p == NULL) return;

    // p = malloc(20 * sizeof *p); // WRONG: loses address of 10-element region
    // Must free(p) before replacing, or manage via another owner.
    free(p);
}
```

Assigning `p = nullptr` or `p = NULL` **before freeing**, if it was the last pointer to the allocated memory, also leaks that memory.

### 3.1. Managing Ownership to Curb Leaks and Dangling References

In C++, the common pattern is **RAII** (*Resource Acquisition Is Initialization*): resources bind to an owning object's lifetime, and the destructor releases the resource when that object's lifetime ends.

```cpp
#include <memory>
#include <vector>

void process() {
    std::vector<int> data(100);             // Self-managed buffer
    auto item = std::make_unique<int>(42);  // One clear owner
    data[0] = *item;
} // data and item automatically release owned resources
```

`std::unique_ptr<T>` represents exclusive ownership, usually suitable for trees or structures with a single clear owner. `std::shared_ptr<T>` enables shared ownership via reference counting, yet **does not automatically resolve reference cycles**. `std::weak_ptr<T>` suits non-owning observation or back-references when callers can check whether the object is still alive.

Choosing ownership types must fit **structural invariants**, rather than blindly replacing every pointer with `shared_ptr` assuming it is safe and fast.

### 3.2. Ownership Cycles in Reference Counting

Consider two objects holding `shared_ptr`s in a cycle:

```cpp
#include <memory>

struct Node {
    std::shared_ptr<Node> other;
};

void make_cycle() {
    auto a = std::make_shared<Node>();
    auto b = std::make_shared<Node>();
    a->other = b;
    b->other = a;
} // local a and b go out of scope, yet shared_ptrs in the cycle keep each other alive
```

After the function finishes, each object remains owned by the other, so reference counts never reach `0`; destructors do not run merely because local variables vanished. **Collectors relying solely on reference counting cannot detect and reclaim such cycles automatically.**

If a “back to parent” or “observing another node” relationship should not express ownership, use `weak_ptr`:

```cpp
struct TreeNode {
    std::vector<std::unique_ptr<TreeNode>> children; // Parent owns children
    TreeNode* parent = nullptr;                     // Non-owning back-link
};
```

In the latter example, the `parent` pointer **does not own** the parent. The design must guarantee the parent remains alive whenever a child uses `parent`, or use another lifetime verification mechanism. Non-owning pointers avoid ownership cycles, yet by themselves **do not prevent dangling**.

By contrast, many tracing GCs can reclaim a group of mutually referencing objects **if the entire group is unreachable from roots**. A cycle only leaks when the lifetime mechanism cannot reclaim it or a reference path still keeps the group alive.

## 4. Unnecessary Retention in GC Programs

In GC languages, objects with no remaining strong references can generally be reclaimed when GC runs. However, if a global variable, cache, callback, or long-lived data structure still holds it, the GC considers the object **reachable**, regardless of whether business logic still needs it.

### 4.1. Unbounded Caches

```python
# Illustration: cache grows with the number of distinct keys seen
cache = {}

def load_profile(user_id):
    if user_id not in cache:
        cache[user_id] = fetch_profile_from_storage(user_id)
    return cache[user_id]
```

This function may work functionally, yet if new `user_id`s keep arriving, `cache` retains every old result. After `q` distinct keys, the hash table holds `q` entries and memory roughly scales with the total size of cached objects. Not every large `cache` is a leak; bugs arise when the **retention policy mismatches system lifetimes or limits**.

Common policies:

- **Maximum capacity:** e.g., keep at most `C` entries and evict via LRU/LFU. Note that bounding **entry count** differs from bounding **byte size** when values vary in size.
- **TTL / expiration:** discard or refresh data after an appropriate business duration.
- **Event-driven eviction:** remove when an account, session, or task finishes.
- **Weak references / weak-key maps:** suited for certain auxiliary mappings where the cache should not act as owner; does not guarantee values remain present and does not fully substitute for cache bounds.

### 4.2. Closures, Callbacks, and Listeners Retaining Object Graphs

A callback can capture references to variables in its enclosing scope. If the callback is registered on a long-lived object, objects captured by the callback can also live longer than intended:

```javascript
function mountWidget(bus, dataset) {
  const onUpdate = () => {
    console.log(dataset.length); // Closure holds reference to dataset
  };
  bus.addEventListener("update", onUpdate);

  return () => {
    bus.removeEventListener("update", onUpdate);
  };
}

const cleanup = mountWidget(bus, largeDataset);
// When the widget is no longer used:
cleanup();
```

This illustrates the principle: as long as `bus` is alive with `onUpdate` registered, it can keep the closure and `dataset` alive. At the end of the widget's lifecycle, unregister and release corresponding owning references. Timers, subscriptions, streams, observers, and async tasks likewise require clear **dispose/unsubscribe/cancel** paths.

### 4.3. Circular Queues: “Dequeued” Yet Old Slots Still Hold Objects

Consider a queue backed by a circular array. A `dequeue` that only advances the head index without **clearing the reference in the popped slot** leaves the object reachable through the internal array:

```text
Before dequeue:
items = [A, B, C, None], head=0, size=3

After dequeue but forgetting to clear old slot:
items = [A, B, C, None], head=1, size=2
         ↑
         A is no longer logically in the queue,
         yet the array still holds a strong reference to A.
```

In Python, clear the reference right when popping the element:

```python
class RingQueue:
    def __init__(self, capacity):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self.items = [None] * capacity
        self.head = 0
        self.size = 0

    def enqueue(self, value):
        if self.size == len(self.items):
            raise OverflowError("queue is full")
        tail = (self.head + self.size) % len(self.items)
        self.items[tail] = value
        self.size += 1

    def dequeue(self):
        if self.size == 0:
            raise IndexError("queue is empty")
        value = self.items[self.head]
        self.items[self.head] = None  # Drops strong reference in popped slot
        self.head = (self.head + 1) % len(self.items)
        self.size -= 1
        return value
```

**Structural invariant:** `0 <= size <= capacity`, tail position derives from `head + size`, and slots no longer holding logical elements should have references cleared if objects should be freed when no other owners remain. The fix keeps `enqueue/dequeue` in `O(1)` for fixed capacity.

Note: the queue still retains its **buffer array** of allocated capacity. Releasing `A` does not equate to returning the entire buffer memory immediately. These are two distinct memory concepts.

## 5. Lifetime Invariants in Data Structures

A good invariant does not just state element order—it also specifies **who may hold, use, or free each node**.

### 5.1. Linked Lists: Node Deletion and Aliases

In a doubly linked list:

```text
A <──> B <──> C
       ↑
     handle B
```

To remove `B`, update `A.next = C` and `C.prev = A`. How `B`'s memory is handled depends on the model:

- **Manual ownership in C/C++:** freeing `B` can turn any external pointer to `B` into a dangling pointer; it must not be used afterward.
- **GC languages:** if `handle B` remains alive, `B` stays alive. If `B.next` still points to `C`, retaining `B` can accidentally retain the entire trailing chain of nodes.
- **Designs with external handles:** specify whether handles become invalid after deletion, and whether version stamps (*generation*) or status checks are supported.

For a node detached from a list that might still be referenced externally, a helpful hygiene step in GC environments is clearing unused links on the detached node:

```python
# Assume node sits between two nodes in a doubly linked list.
before, after = node.prev, node.next
before.next = after
after.prev = before

node.prev = None
node.next = None    # Do not retain both branches of the list via detached node
```

The snippet assumes `node` is neither head nor tail, and both neighbors exist and belong to the same list. Head, tail, and single-element cases require dedicated handling. **Clearing links is a logical operation**, not equivalent to manually freeing the object in every language.

### 5.2. Trees: Parent–Child Ownership and Back-Links

In hierarchical trees, the common model is **parent owns children**; children may hold a back-reference to parent solely to aid traversal. If both directions own via reference counting, cycles can form. If a parent is freed while children still use raw `parent` pointers, dangling pointers can arise.

Safe strategies:

1. Establish one **primary ownership** direction (typically root/parent manages the entire subtree).
2. Make back-links **non-owning**, while guaranteeing lifetime rules or validity checks.
3. When detaching or moving a subtree, update both parent–child relationships and owner info; avoid leaving a node simultaneously “belonging to the old tree” and “belonging to the new tree” unintentionally.

On large trees, deleting a subtree's root can free **very many** objects or make them unreachable; teardown time can scale with subtree size. Include cleanup cost in analysis if the application is latency-sensitive.

### 5.3. Graphs: Edges Do Not Mean Ownership

Graphs frequently have cycles; that is a normal property of data, not automatically a bug. However, if every edge is represented by a reference-counted **owning** reference, cycles become ownership cycles keeping nodes alive forever.

One approach is a **centralized owning node store** paired with adjacency lists storing IDs or non-owning links:

```text
Graph owner:
  nodes: {id → Node}         (manages node lifetimes)
  edges: {id → [neighborId]} (represents relationships, does not own nodes)
```

When deleting node `u`, consider:

- Removing `u` from the owning store.
- Removing or invalidating all incident edges according to directed/undirected conventions.
- Updating auxiliary structures like `visited`, `distance`, `parent`, path caches, and ID tables.
- Preventing old handles/IDs from accidentally pointing to new objects if IDs are reused.

In an adjacency list, the cost of removing a node and all incident edges **depends on indexing and how many edges must be inspected**; it cannot be assumed `O(1)`. In an undirected graph, an edge `u–v` is typically stored in both `adj[u]` and `adj[v]`; deleting only one side breaks the invariant.

### 5.4. Hash Tables and LRU Caches: Synchronizing Two Structures

An LRU cache typically pairs a hash table `key → node` with a doubly linked list tracking usage order. When evicting an entry:

1. Remove the corresponding entry from the hash table.
2. Unlink the node from the doubly linked list.
3. Free or drop cache-owned references to the value, per the runtime model.

**Dual invariant:** every valid hash table entry has a matching node in the list; every node in the list has a matching map entry. Removing only from the list while keeping the map entry causes the cache to keep retaining the object; freeing the node in C++ while keeping the map pointing to it causes dangling accesses later.

Unlinking a node from a doubly linked list is `O(1)` once a valid node reference is held; hash table lookup and removal are expected `O(1)` under proper hashing assumptions. Cleanup costs for large payloads or off-heap resources can exceed basic operation models.

## 6. Comparing Incidents with Concrete Examples

| Scenario | Root Bug | Where Could It Happen? | Remediation |
| --- | --- | --- | --- |
| `free(node)` then still traverse `node.next` | Dangling pointer / use-after-free | Lists, trees, graphs in C/C++ | Define owner, disallow handle use after free, check lifetimes |
| Keep pointer into `vector` element after reallocation | Invalidated reference/iterator | C++ dynamic arrays | Re-fetch position/reference after vector mutates |
| `malloc` yet forget `free` on an error branch | Native memory leak | Custom buffers, stacks/queues/trees | Clean up on all paths; prefer RAII or automatic management |
| Two `shared_ptr`s owning each other in a cycle | Ownership cycle not reclaimed by ref-counting | Trees with parent pointers, graphs | Use clear owning edges and weak/non-owning back-references |
| Queue dequeues element yet keeps object in old slot | Unnecessary retention | Ring queues, object pools | Clear slots no longer logically part of the structure |
| Unbounded cache holds results of every query | Unbounded memory growth by key count | Hash maps, memoization, misconfigured LRU | TTL, entry/byte bounds, evict when no longer needed |
| Obsolete listener never unsubscribed | Closure retains object graph | UI, streams, event buses | Unsubscribe/dispose at end of lifecycle |

A system can consume ever-increasing RAM even when **zero native leaks** exist: all old objects stay reachable from a global `Map`. Conversely, use-after-free can strike even when RAM barely grows. Classify symptoms properly before fixing.

## 7. Diagnosis: From Symptoms to Reference Paths

When suspecting a memory bug, follow a verifiable sequence:

### Step 1. Identify Abnormally Growing Objects or Memory Regions

Track **logical element counts** in structures (nodes, cache entries, pending queue items), **allocated capacity**, **live object counts**, and **process memory** across repeated identical load cycles.

Distinguish:

- **Logical counts rise with real load:** may simply reflect growing demand.
- **Logical counts drop yet live objects remain high:** suspect retained references.
- **Heap freed objects yet RSS does not drop:** may be allocator/runtime reserve pools or fragmentation—insufficient alone to prove a leak.
- **Crashes or corrupted data after `delete/free` or reallocation:** prioritize checking for dangling pointers, use-after-free, and iterator invalidation.

### Step 2. Find Retaining Paths or Ownership Sources

In GC runtimes, use heap snapshots/profilers (when available) to trace paths from **GC root → retaining object → retained object**. In C/C++, tools like **AddressSanitizer** help catch invalid memory accesses, while **LeakSanitizer** or suitable leak checkers help find unreclaimed allocations. Exact tooling and support depend on compiler, platform, and build configuration.

Inspect specifically:

- Static/global maps or lists, registries, caches, pools, dead-letter queues.
- Uncancelled listeners, timers, closures, callbacks, and subscriptions.
- Bidirectional links in trees/lists/graphs.
- External handles outside structures that may still point to deleted nodes.
- Buffers/arrays that grew capacity without shrinking or clearing stale entries.

### Step 3. Cross-Check Against Invariants and Lifetime Policies

Ask: “After **remove/dequeue/evict/close** completes, which references **must disappear**? Who else may hold the data? Does any error path skip cleanup?”

Reproduce on a small repeatable sequence:

```text
create 10_000 objects
insert into structure
remove / dequeue / evict all
release external handles
inspect reachable objects or native allocations
repeat a few cycles
```

Only expect an object to become **eligible for reclamation** once no valid owner needs it. With GC, collection may be deferred; when evaluating via profiler, respect runtime collection mechanics rather than demanding instant memory drops.

### Step 4. Fix the Ownership Model, Then Re-Measure

Fix the root cause: adjust ownership rules, clear old references, cancel subscriptions, bound caches, or refine APIs to curb use of invalidated handles. After fixing, verify **both behavior** and **memory growth rate across multiple cycles**; a single short run rarely proves a leak is gone.

## 8. Time, Memory, and Design Trade-Offs

Holding or releasing references is itself an operation of the data structure. Analytical models should include cleanup costs when significant:

| Design | Typical Time | Memory and Consequences |
| --- | --- | --- |
| Ring queue `dequeue` clearing old slot | `O(1)` | Avoids retaining dequeued values via array; still uses `O(C)` buffer for capacity `C` |
| Doubly linked list removing known node | `O(1)` link updates | Does not resolve external handles; payload may stay alive under other owners |
| LRU cache `get/put/evict` with map + doubly linked list | Expected `O(1)` structural updates in suitable hash model | Uses `O(C)` entries with bound `C`; byte footprint depends on payloads |
| Graph deleting node and incident edges | Depends on representation/indexing; may scan many edges | Must clean both edges and auxiliary indices to avoid retaining stale nodes or IDs |
| `vector` reallocation | `O(n)` for moving `n` elements | Old pointers/iterators invalidated; capacity growth can raise peak memory |
| Reclaiming a `k`-node subtree | May require `O(k)` node/resource destruction work | Frees `O(k)` nodes if no other owners remain and collection runs properly |

**Big-O bounds do not replace lifetime policies.** An `O(1)` operation can leak if a reference is missed; a structure strictly using `O(n)` theoretical space can still grow unboundedly if `n` is the **total objects ever processed** rather than active objects.

In latency-sensitive systems, note that reclaiming a huge object graph or running GC can introduce pauses. Never assume “unlinking one pointer is `O(1)`” implies **all accompanying resource destruction** is also `O(1)`.

## 9. Integrated Example: Task Queue System

Suppose a learning platform accepts grading requests and uses:

1. A **circular queue** to hold pending tasks.
2. A **hash map** `jobId → Job` for status lookup.
3. A **cache** to hold recent results.
4. A **dependency graph** to determine which tasks can only run after others.

When a task `J` finishes, the program must clearly decide:

- The queue slot holding `J` must have its reference cleared after `dequeue`.
- The map entry may transition from “running” to “completed,” yet needs an **expiration or deletion policy** unless the map is meant to keep every Job forever.
- The result cache needs bounds by entry count, TTL, or byte budget.
- Obsolete dependency edges must be pruned per graph rules; avoid keeping `J` alive through other nodes.
- If a native worker holds a pointer/handle to `J`, do not free `J` before the worker stops using it; if tasks can be cancelled, distinguish **logical cancellation** from **memory release**.

A system-wide invariant can be stated as:

> Every active task has a defined owner; finished tasks are retained only by structures with explicit retention policies; all access paths after release are invalidated or safely checked.

This invariant connects **operation correctness** with **memory bounds**. Checking only the queue's FIFO order while omitting reference clearing after `dequeue` may yield correct functional results while silently wasting RAM.

## 10. Misconceptions to Avoid

1. **“A non-`NULL` pointer means the object is alive.”** False: pointers can dangle after `free/delete` or reallocation.
2. **“Setting `p = nullptr` prevents leaks and dangling pointers.”** False: doing so before `delete` can lose the free path; doing so after `delete` does not update other alias pointers.
3. **“GC cleans up every object the application stops using.”** False: GC relies on reachability, not guessing business intent; objects kept by caches/listeners stay alive.
4. **“A graph with cycles is a leak.”** False: cycles are normal data relationships. Leaks depend on ownership/reclamation mechanisms and reference paths from roots.
5. **“Removing a node from a list frees all data in the node.”** Not guaranteed: external handles may exist or the node may still hold other references.
6. **“Process RAM not dropping means a leak.”** Insufficient evidence: GC, allocators, reserve pools, and fragmentation make process metrics differ from live object counts.
7. **“Weak references are always the best way to fix leaks.”** False: weak references do not keep objects alive; misusing them can make data vanish prematurely. For caches needing guaranteed presence, capacity bounds and eviction rules are usually clearer.
8. **“`O(1)` deletion means cleanup is always `O(1)`.”** False: destructors, cleanup, and reclaiming entire subtrees can incur work proportional to data size.

## 11. Self-Check

**Question 1.** A C++ linked list deletes node `B` via `delete`, yet a `cursor` variable in another function still holds `B`'s address. What is the issue?

*Hint:* `cursor` is a dangling pointer. Reading `cursor->next` can cause use-after-free. Design APIs/ownership so callers never use handles after node deletion.

**Question 2.** A Python cache holds 200,000 objects in a global dictionary; those objects are no longer needed, yet the dictionary retains them. Is this a dangling reference?

*Hint:* No. The objects are alive and strongly referenced; this is **retention**, which may be called a logical leak if data accumulates unintentionally.

**Question 3.** A circular array of capacity `1,000` has just dequeued all elements (`size=0`), yet `items` still holds references to large objects. What should be fixed?

*Hint:* When popping an element, set the old slot to `None`/`null` (or clear the equivalent reference) while maintaining `head`/`size`. This allows objects with no other owners to become eligible for reclamation.

**Question 4.** A C++ tree uses `shared_ptr` for both `parent` and `children`. Why might releasing the `root` variable fail to clean up the tree?

*Hint:* Nodes can keep each other alive in ownership cycles. Use primary parent → child ownership and non-owning back-links (like `weak_ptr`, or raw pointers only under strict lifetime guarantees) to break cycles.

**Question 5.** A queue logically holds only 20 tasks, yet process RSS remains high after processing 100,000 tasks. Can we conclude there is a leak?

*Hint:* Not yet. Compare `size`, `capacity`, live objects, reference paths, and how the runtime/allocator retains memory. High RSS may come from reserve buffers, retention, or the allocator not returning RAM to the OS.

## 12. Key Takeaways

- **Dangling:** the reference remains while the object/memory is expired; never access through a dangling pointer.
- **Memory leak:** resources are allocated yet never reclaimed per lifecycle; native systems need clear owners and cleanup paths.
- **Unnecessary retention:** objects remain reachable from an owner despite no longer being useful; GC does not infer business intent to drop references.
- **Ownership and reachability are separate questions:** links in lists, trees, or graphs are not automatically ownership links.
- **Reference invariants must be preserved after every operation:** `insert`, `remove`, `dequeue`, `evict`, `resize`, and `destroy`.
- **Space complexity must account for retained data and reclamation policies**, not merely visible element counts.

When designing or fixing a data structure, establish **who owns each object, when objects expire, which references stay valid after each update, and what conditions permit memory reclamation**. Answering those four questions consistently prevents both memory-safety bugs and silent RAM growth in long-running programs.
