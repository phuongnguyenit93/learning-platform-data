# Selection and Design

## Keeping Element Identity, References, and Traversal Order Stable

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we choose among arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs based on invariants, operations, and time and memory costs. When an application holds references to elements in a structure and multiple places need to identify or traverse those elements, three additional important questions arise: does an element retain the same identity after the structure changes, do references remain valid, and is the traversal order stable?

These three questions are related but not identical. An element may preserve its logical identity even when its physical location changes. A pointer may still point to a valid memory address yet after a sort operation represent a different element. A table may store the entire dataset accurately yet return a different traversal order after inserting keys or resizing the table. Good design explicitly specifies these properties rather than leaving structure users to guess.

## 1. Distinguishing Identity, Value, and Location

An element typically has three aspects:

- **Identity:** indicates which logical object this is throughout the lifecycle defined by the application. For example: an order ID, a user ID, or a vertex ID in a graph.
- **Value:** the current data of the object, which may change over time. For example: a name, order status, or edge weight.
- **Location:** where the object is currently stored in memory or within the structure. For example: a pointer address, array index, hash table bucket, or tree node.

Do not use location as identity if the structure can move or reorder elements. For example, the element at `vector[3]` today may move to `vector[5]` after inserting a new element. If the application stores index `3` to identify a user, it may inadvertently point to a different user.

Similarly, a memory address is not a durable ID. When an object is freed, the allocator may reuse the same address for a new object. The old pointer can then become a dangling pointer, or a simple address comparison may mistake the new object for the old one.

A simple pattern is to store a stable ID inside the element:

```cpp
#include <cstdint>
#include <string>

struct User {
    std::uint64_t id;  // Logical identity, unchanged over its lifecycle.
    std::string name;  // Value that may change.
};
```

If users are moved from an array to a hash table or sorted by name, `id` still identifies the same person. Indices and addresses can change without affecting logical identity.

### 1.1. Identity Is Not Necessarily Unique Across Every Scope

An ID needs a clearly defined scope and uniqueness rule. Some IDs are unique only within a table or a session; others are globally unique. If data is merged from multiple sources, a namespace or ID-generation source should be combined to avoid collisions.

IDs also need reuse rules. If a deleted ID is immediately reissued, an old reference may inadvertently identify a new object. For long-lived objects or objects referenced by multiple components, monotonic IDs, UUIDs, or versioned handles are generally safer.

## 2. References, Pointers, Iterators, and Handles

Different ways of accessing elements do not share the same contract:

| Access Mechanism | Meaning | Primary Risk |
|---|---|---|
| Array index | Relative position in the current sequence | Insertion, deletion, sorting, or resizing makes the index point to a different element |
| Pointer | Memory address of the object | Can dangle when the object is deleted or the container reallocates; addresses can be reused |
| Language reference | Alias to an object | Does not automatically extend object lifetime; can become invalid when the object is destroyed |
| Iterator | Object used to traverse a structure | Has container- and operation-specific invalidation rules |
| Handle / ID | Indirect identifier to look up an object | Requires checking existence, matching version, and matching scope |

**Reference validity** answers whether you are still permitted to use that pointer, reference, or iterator. **Identity stability** answers whether it still represents the original logical object. The two properties can be decoupled.

For example, when sorting a `vector<User>` by swapping objects, the address at a given slot may remain valid, yet the object residing at that address may have changed. If the application relies on identity remaining tied to a specific address, sorting objects directly breaks that assumption. Instead, you can sort IDs or pointers/handles to objects stored stably.

## 3. Invalidation Rules of Common Structures

Each data structure has its own rules for which operations invalidate iterators, pointers, or references. Read the contract of the container and API being used rather than generalizing from one structure to another.

| C++ Structure | Operation | Typical Effect on References / Iterators |
|---|---|---|
| `std::vector` | Capacity growth causing reallocation | All pointers, references, and iterators to existing elements are invalidated |
| `std::vector` | `insert` without reallocation | Iterators and references at or after the insertion point are invalidated; elements before it remain valid |
| `std::vector` | `erase` | Iterators and references at or after the erased position are invalidated; preceding elements remain valid |
| `std::list` | Insert element | Iterators and references to existing elements remain valid |
| `std::list` | Erase a node | Only iterators and references to the erased node are invalidated |
| `std::map` | Insert element | Iterators and references to existing elements remain valid |
| `std::map` | Erase an element | Only iterators and references to the erased element are invalidated |
| `std::unordered_map` | Rehash | Iterators are invalidated; pointers and references to existing elements remain valid |
| `std::unordered_map` | Erase an element | Pointers, references, and iterators to the erased element are invalidated |

The rules above describe access-object validity under standard C++ containers; they do not guarantee that a still-valid iterator will observe the same order or logical value after every mutation. For instance, `std::unordered_map` iterators can be invalidated on rehash even though the element objects still exist and pointers/references to those elements remain valid.

### 3.1. Vector: Fast and Contiguous, Yet Can Move Elements

`std::vector` stores elements contiguously in memory. Indexed access is fast and sequential traversal exploits locality well. When exceeding `capacity()`, a vector typically allocates a new memory region, moves or copies elements into it, and frees the old region.

```cpp
#include <vector>

std::vector<int> values{10, 20, 30};
int* saved = &values[1];

values.push_back(40); // May reallocate if capacity is already full.

// If push_back triggers reallocation, saved is no longer valid.
```

`reserve()` can reduce the number of reallocations if an approximate size is known in advance, yet it does not make every reference permanently stable. Inserting or deleting in the middle of a vector can still shift the positions of trailing elements. If identity needs to be preserved, store IDs or add a layer of indirection.

### 3.2. Linked List: Stable Nodes, Unstable Logical Order

A linked list generally allocates each node individually. Inserting a node does not move other nodes, so iterators and references to existing nodes usually stay intact. However, deleting a node invalidates all references to that node itself.

A linked list also does not guarantee an invariant traversal order: inserting, deleting, or splicing can alter the order of nodes. An unchanged node address does not mean its position in the list has not changed.

### 3.3. Hash Table: Rehash and Traversal Order

When a hash table needs to increase its bucket count or adjust key distribution, it may **rehash**. In `std::unordered_map`, rehashing invalidates iterators, yet does not invalidate pointers and references to existing elements under the standard container contract.

This does not mean iterators should be held long-term. If you need to continue iterating after an insertion that may rehash, obtain a fresh iterator or store keys/IDs and look them up again. Hash table traversal order is guaranteed to be neither insertion order nor key order; rehashing can alter traversal order.

## 4. Designing Stable Handles

When an object must be referenced across multiple insertions, deletions, or structural reorganizations, you can use a **handle**: a small value identifying a logical slot through an internal lookup table.

### 4.1. Handles with Index and Generation

A common pattern is the pair `(slot, generation)`:

- `slot` identifies the cell in the storage table.
- `generation` identifies the version of the object currently occupying that cell.

When deleting an object, the system increments the generation before reusing the slot. Stale handles carrying an earlier generation no longer match and are rejected.

```cpp
#include <cstdint>
#include <optional>
#include <vector>

struct Handle {
    std::uint32_t slot;
    std::uint32_t generation;
};

struct Item {
    int value;
};

struct Slot {
    std::uint32_t generation = 1;
    std::optional<Item> item;
};

class ItemStore {
public:
    Item* get(Handle handle) {
        if (handle.slot >= slots_.size()) {
            return nullptr;
        }

        Slot& slot = slots_[handle.slot];
        if (!slot.item || slot.generation != handle.generation) {
            return nullptr;
        }
        return &*slot.item;
    }

private:
    std::vector<Slot> slots_;
};
```

This snippet illustrates lookup; a complete store also requires APIs to allocate/free slots, manage a free-slot list, and handle generation overflow. Handles can remain stable across `vector<Slot>` reallocations because they store an index and generation rather than an address. However, the `Item*` pointer returned by `get()` is only safe to use while the store neither reallocates nor deletes elements during the time the pointer is held. When accessing again after an operation that might mutate the store, look up the handle again.

### 4.2. When to Use Simple IDs vs. Generations

- Use immutable IDs when objects have their own domain identity and IDs are not reused within the required guarantee scope.
- Use generation-tagged handles when memory slots are reused and stale handles must be detected.
- Use owning pointers or smart pointers when object lifetimes are managed via ownership and shared references.
- Use indices when position is part of the data's meaning, such as the `i`-th element in a fixed result vector.

A generation counter can overflow if a slot is reused extremely frequently with too narrow a counter. In high-reliability systems, choose an adequate width, define an overflow policy, and avoid reusing handles in ways that allow a stale handle to match again.

## 5. Traversal Order Is a Separate Contract

Traversal order specifies the sequence in which a structure yields elements. There are several kinds of order:

- **Storage order:** by current position in an array or current links in a list.
- **Insertion order:** by the time elements were added, if the structure deliberately tracks this information.
- **Key order:** by key comparison rules, common in search trees or `std::map`.
- **Priority order:** by highest/lowest priority key, such as a heap or priority queue.
- **Graph/tree traversal order:** by DFS, BFS, inorder, preorder, postorder, and neighbor-visitation ordering.

Do not call all of the above “natural order.” If an API does not promise an order, callers must not rely on an incidental order observed during a single run.

### 5.1. Vector and List

For a vector, traversal order is the current element order by index. Inserting in the middle shifts trailing elements; sorting changes the order. For a list, traversal follows `next` links from head to tail; inserting or splicing can alter this sequence.

If insertion order is required alongside fast key lookup, you can maintain two structures: a hash table from ID to object and a vector of IDs in insertion order. On deletion, both structures must be updated, or tombstones/compaction applied under a clear policy. Both structures must be updated as a single logical unit to prevent drift.

### 5.2. Map and unordered_map

`std::map` traverses keys according to the comparator's order. `std::unordered_map` traverses according to bucket layout and promises neither key order nor insertion order. Do not write tests that depend on the incidental order of an unordered map.

If output must be deterministic for writing files, computing checksums, displaying, or comparing across runs, extract the keys and sort them under an explicit rule:

```cpp
#include <algorithm>
#include <string>
#include <unordered_map>
#include <vector>

std::unordered_map<std::string, int> scores;
std::vector<std::string> keys;

keys.reserve(scores.size());
for (const auto& [key, value] : scores) {
    keys.push_back(key);
}
std::sort(keys.begin(), keys.end());

for (const auto& key : keys) {
    write_record(key, scores.at(key));
}
```

This example produces ascending key order. If a comparator does not define a total order or multiple values are equivalent, add a tie-breaking rule so results are truly deterministic.

### 5.3. Heap and Priority Queue

A heap guarantees only the parent-child priority relationship. It does not guarantee that all elements are stored in sorted order. Iterating over the underlying array of a heap does not produce an ascending sequence; to obtain priority order, you must repeatedly pop the top element or copy the heap and pop from the copy.

If multiple elements share the same priority and the application wants FIFO order among equals, add an insertion sequence number as a secondary tie-breaker:

```cpp
#include <cstdint>
#include <queue>
#include <vector>

struct Task {
    int priority;              // Smaller number is processed first.
    std::uint64_t sequence;    // Increases in insertion order.
    int id;
};

struct Later {
    bool operator()(const Task& a, const Task& b) const {
        if (a.priority != b.priority) {
            return a.priority > b.priority;
        }
        return a.sequence > b.sequence;
    }
};

std::priority_queue<Task, std::vector<Task>, Later> ready;
```

With this comparator, the task with the smallest `priority` sits at the top; on ties, the task with the smallest `sequence` comes first. Without a tie-breaker field, ordering among equal-priority elements is not guaranteed to be FIFO.

### 5.4. Stable Sort

`std::stable_sort` preserves the relative order of elements with equivalent comparison keys. For example, if sorting records by score, records with equal scores keep their prior relative order.

```cpp
#include <algorithm>
#include <vector>

struct Result {
    int score;
    int original_position;
};

std::stable_sort(results.begin(), results.end(),
    [](const Result& a, const Result& b) {
        return a.score > b.score;
    });
```

Stable sort only preserves relative order from the current input. If the input comes from a hash table with nondeterministic order, stable sort will not make output deterministic across runs. To obtain deterministic results, sort by a stable secondary key, such as `(descending score, ascending id)`.

## 6. Tree and Graph Traversal Order

For trees, inorder, preorder, postorder, and level-order are distinct traversal rules. A binary search tree can yield ascending key order via inorder traversal, yet if the structure is mutated or violates search invariants, the output no longer carries that meaning.

For graphs, BFS and DFS depend on the order in which adjacent vertices are examined. If adjacency lists are vectors, order typically reflects current edge insertion order. If adjacency lists are built from hash tables, order can vary by bucket or rehash. Two runs of the same algorithm can produce different visitation orders even for the same vertex and edge sets.

To make traversal order deterministic:

1. Use stable vertex IDs.
2. Sort adjacency lists by ID or a documented comparator.
3. Explicitly specify tie-handling when multiple vertices are at the same level or multiple paths reach a vertex.
4. Do not depend on memory addresses or bucket order to decide the next branch.

Sorting adjacency lists has a cost. If vertex `u` has `deg(u)` neighbors, sorting all adjacency lists takes `O(Σ deg(u) log deg(u))` in total. You can pay this cost when building the graph so subsequent traversals have a stable order.

## 7. Iterating While the Structure Is Modified

An iterator is typically designed to traverse a specific state of a structure. If you simultaneously iterate and insert, erase, or sort, the iterator can be invalidated or traversal logic may skip or repeat elements.

For vectors, the pattern for erasing elements via an iterator uses the iterator returned by `erase`:

```cpp
for (auto it = values.begin(); it != values.end();) {
    if (should_remove(*it)) {
        it = values.erase(it);
    } else {
        ++it;
    }
}
```

After `erase`, do not increment the old iterator because it has been invalidated; use the next iterator returned by `erase`. However, erasing many elements in the middle of a vector can cost `O(n)` per shift, leading to `O(n²)` total time in the worst case. With a list, erasing a node is typically `O(1)` once a valid iterator is held.

If an update modifies many elements or changes order, a clearer approach is:

1. Traverse the current structure and collect IDs requiring modification.
2. Finish the traversal loop.
3. Look up each ID and perform the update or deletion.

This avoids holding iterators across operations that could invalidate them. The added cost is memory for the ID list and re-lookup work.

### 7.1. Snapshot and Live View

A **live view** reflects the structure's current state. If the structure changes while a caller is iterating, results can shift or iterators can become invalid per the contract.

A **snapshot** captures state at a point in time. Callers traverse the snapshot unaffected by subsequent updates to the original structure. A snapshot may be a full copy, an ID-only copy, or an immutable version sharing data. Clearly specify whether the snapshot deep-copies objects or copies only pointers/IDs.

Snapshots yield consistent reports and avoid mid-traversal mutation issues, yet can cost `O(n)` time and memory if copying everything. Persistent data structures or copy-on-write techniques can share unchanged segments to reduce cost.

## 8. References and Ordering in Concurrent Environments

Even when a container preserves valid iterators in a sequential program, having one thread read while another modifies still requires synchronization. Container invalidation rules do not substitute for data race rules or thread-safety guarantees.

For example, one thread holds `int& ref = values[0]` while another thread calls `push_back`, causing the vector to reallocate. The reference can become invalid; if the reading thread continues using it, the program exhibits undefined behavior. Even without reallocation, one thread writing an element while another reads without synchronization creates a data race.

Common design approaches:

- Protect both the container and the scope of reference usage with the same mutex or read-write lock.
- Return value copies if callers do not need to mutate the original object.
- Return an ID/handle and look it up under a lock whenever access is needed.
- Use immutable snapshots for multiple readers and publish new versions via synchronization primitives.
- Use smart pointers or pin/lease mechanisms if object lifetimes must span multiple operations.

A stable ID does not automatically guarantee an object is still alive, and a valid handle does not automatically guarantee safe concurrent access. Lifetime, synchronization, and identity are three contracts that must be designed together.

## 9. Designing Clear APIs

A good API states clearly what callers are allowed to keep after a method returns. For example:

| API Shape | Contract to Document |
|---|---|
| `get(id) -> T*` | Until when is the pointer valid? Which operations can delete or move the object? Must a lock be held? |
| `find(key) -> iterator` | Which insert, erase, rehash, or resize operations invalidate the iterator? |
| `get(id) -> optional<T>` | Is the returned value a copy or a view? Does modifying the copy update the original object? |
| `handle(id) -> Handle` | Can handles be reused? How are stale handles detected? |
| `snapshot() -> Snapshot` | What point in time does the snapshot reflect? Is data deep-copied or immutably shared? |
| `for_each(callback)` | Does the callback run inside or outside the lock? May the callback modify the structure? |

Avoid returning internal references without specifying their lifetime. If a callback runs while holding a lock, the callback should not re-enter APIs that might acquire the same lock or perform slow I/O. If a callback runs outside the lock, clarify whether data passed to it remains alive and stable.

Traversal order must also be part of the contract. You can commit to key order, insertion order, priority order, or no guaranteed order. If order is not guaranteed, callers must sort explicitly when deterministic output is required.

## 10. Costs and Choices

| Goal | Commonly Suitable Approach | Cost / Trade-off |
|---|---|---|
| Fast indexed access and sequential traversal | Vector or contiguous array | Middle insert/delete shifts elements; reallocation invalidates references |
| Keep node references while inserting elsewhere | List or stable node pool | Pointer memory overhead, poor locality; deleting a node still invalidates references to it |
| Lookup by stable ID | Hash table from ID to handle or object | Requires managing IDs, deletions, generations, and rehashing |
| Deterministic key traversal | Ordered tree or sorting keys before traversal | Typically `O(log n)` ops for balanced trees or `O(n log n)` when sorting |
| Priority processing with FIFO tie-breaking | Heap with sequence number | Must store tie-breaker; heap does not yield full sorted order on direct iteration |
| Deterministic graph traversal | Adjacency lists sorted by stable IDs | Sorting cost when building or updating edges |
| Consistent traversal during updates | Snapshot or immutable versions | Memory, copying, or version-management overhead |

No single structure optimizes every operation, preserves every reference, and maintains every order simultaneously. You may need to combine stable object storage with lookup indexes and an ID list for display order. In that case, define which structure is the source of truth and how secondary indexes are updated to prevent drift.

## 11. Common Design Mistakes

1. **Using indices as long-lived IDs:** inserts or deletes shift element positions, causing old indices to identify the wrong object.
2. **Holding pointers across reallocations:** vectors can move all elements to a new memory region.
3. **Assuming iterators and pointers share the same rules:** `unordered_map` rehashing invalidates iterators without invalidating pointers/references to existing elements.
4. **Assuming hash map order is insertion order:** hash table traversal order is not guaranteed to be insertion order.
5. **Assuming a heap is sorted:** a heap only guarantees parent-child ordering; obtaining total order requires popping or sorting a copy.
6. **Using stable sort to make output deterministic from nondeterministic input:** stable sort preserves existing relative order, even when that input order itself is unstable.
7. **Returning a reference and deleting the object:** callers may continue using a dangling reference.
8. **Reusing IDs without versioning:** stale handles can erroneously point to new objects.
9. **Traversing and mutating without rules:** iterators can become invalidated or loops can skip elements.
10. **Confusing reference stability with thread safety:** a valid reference does not mean concurrent reads/writes are safe without synchronization.

## 12. Selection Process

When designing a data structure where multiple components reference and traverse elements, answer sequentially:

1. What is the logical identity of an element? Over what scope are IDs unique, and can they be reused?
2. Do callers need to hold indices, pointers, references, iterators, or handles? How long do references live?
3. Which insert, delete, sort, resize, or rehash operations invalidate which reference types?
4. Which traversal order is required: insertion order, key order, priority order, or algorithmic order?
5. If deterministic order across runs is needed, is there a stable tie-breaker?
6. Are snapshots needed to traverse while data continues changing?
7. Can multiple threads update concurrently? What locks, immutable versions, or lifetime-management mechanisms are needed?
8. Are memory, re-lookup, sorting, and secondary-index update costs acceptable?

Good design keeps logical identity separate from physical location, clearly documents reference lifetime rules, and explicitly specifies traversal order. Vectors, lists, hash tables, trees, and heaps each have distinct strengths, yet each provides different contracts for invalidation and ordering. When an API expresses those contracts clearly, callers can choose the right structure, avoid dangling references, prevent misidentifying elements, and produce deterministic traversal outputs when the problem requires them.
