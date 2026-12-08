# Iterators and Invalidation Conditions Under Structural Changes

When traversing elements in a data structure, we often want to read and process each element without caring whether data sits contiguously in an array, is scattered across linked nodes, or is organized as a tree. An **iterator** is a mechanism that decouples “stepping through elements” from how they are represented in memory. Yet what happens to an active iterator if the underlying structure undergoes insertions, deletions, replacements, or reorganizations?

That is the problem of **iterator invalidation**. Understanding it is part of the **Memory and Representation** chapter in **COMPUTER_SCIENCE_DATA_STRUCTURES**: spanning arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs—especially the interplay between structural invariants, update operations, time costs, and memory costs.

After this lesson, you will be able to:

- Distinguish iterators, pointers, references, indices, and data snapshots (*snapshot*).
- Explain why mutating a structure can cause an iterator to point wrongly, skip elements, or access invalid memory.
- Recognize common invalidation conditions for dynamic arrays, linked lists, hash tables, trees, and other containers.
- Read API contracts to determine when insertions/deletions are permitted during traversal; write safe update loops.
- Choose among **fail-fast**, **snapshot**, and **weakly consistent** mechanisms based on correctness requirements, data freshness, and cost.

## 1. What Is an Iterator and What State Does It Hold?

An **iterator** provides sequential access to elements of a collection without forcing callers to know memory layout details. An abstract interface might include:

- `iterator()`: creates an iterator positioned at the start.
- `hasNext()`: indicates whether further elements remain.
- `next()`: retrieves the next element and advances the traversal position.

Across languages, syntax varies: `for...of`, `for...in`, Python's `__iter__/__next__` protocol, or C++'s `begin()/end()` iterator pairs. At core, each maintains **cursor state** plus rules for advancing to the next element.

That state can be stored in different ways:

| Traversal Target | Typical Iterator State | Consequence When Data Mutates |
| --- | --- | --- |
| Array / dynamic array | Current index and reference to storage | Insert/delete shifts indices; reallocation can invalidate pointers/references into the old region |
| Linked list | Pointer to current node or next node | Deleting the pointed-to node leaves the pointer no longer representing a valid node |
| Search tree | Current node and rule to find in-order successor | Deleting the current node destroys it; tree rebalancing or relinking has API-specific rules |
| Hash table | Bucket index, position within bucket, or element address | Rehashing changes slot/bucket placement; deleting the pointed-to element can invalidate |
| Graph | Vertex/edge iterator, pointer into adjacency list, or algorithm queue | Adding/removing vertices or edges can reallocate containers and alter elements to visit |

**An iterator is not automatically a copy of the data.** Typically it holds a position within the live structure. Each `next()` call may read directly from that structure; thus iterator validity depends on whether the structure still upholds the conditions the iterator relies upon.

### 1.1. Easily Confused Concepts

- **Index:** a number representing position, such as `i = 3` in an array. After inserting an element before this position, `i` remains a valid number yet may point to a **different element**.
- **Pointer:** carries a memory address. When an object is freed or relocated, the old address may no longer point to a valid object.
- **Reference:** grants access to a specific object; invalidation rules for references and iterators **are not necessarily identical**.
- **Iterator:** maintains traversal state and follows a traversal protocol; internally it may use indices, pointers, a tree path, or version counters.
- **Snapshot:** a dataset or key set fixed at a point in time per contract; it may copy elements, copy only references, or use immutable/shared-memory structures.

An element object still existing in memory **does not mean** an old iterator remains valid. Conversely, an index still within array bounds **does not mean** it points to the originally intended element.

## 2. When Does Mutating a Structure Invalidate an Iterator?

Not all updates have the same effect. One must examine the **operation**, **update location**, **storage strategy**, and **specific library contract**.

### 2.1. Value Updates vs. Structural Modifications

- **Value update:** modifying data inside an existing element without changing element count or structural linkage. E.g., incrementing stock quantity for an existing map key.
- **Structural modification:** adding/removing elements, rearranging element layout, altering traversal order, or reallocating storage. E.g., deleting an array element, inserting a new key into a hash table, modifying graph edges.

This classification is helpful, **not a universal definition across all APIs**. For example, mutating a sort key inside a search tree can break invariants without changing node count; changing an edge weight can alter algorithm output even though the iterator still reads data. Always verify the contract of the structure and algorithm.

### 2.2. Different Consequences of Invalidation

| Phenomenon | Example | Risk |
| --- | --- | --- |
| **Dangling pointer** | Deleting linked node under active traversal while iterator holds its address | Accessing freed memory; undefined behavior in C/C++ |
| **Position shift** | Deleting `A[i]`, shifting subsequent elements left | Index-based loops can skip elements |
| **Reallocation** | Dynamic array grows and moves to new memory | Pointers/references/iterators into old region become invalid |
| **Rehashing** | Hash table expands and redistributes buckets | Iterators tracking old bucket indices cannot proceed as before |
| **Changing traversal targets** | Adding edges during DFS/BFS | May or may not visit new edges depending on traversal; result diverges from initial assumptions |
| **Proactive error reporting** | Version-tracking iterator detects unexpected modification | Throws exception or returns error instead of continuing |

These consequences **are not equivalent**. “Invalidation” can simply mean the API offers no guarantees on results, can raise a defined exception, or can cause invalid memory access in manually managed languages.

### 2.3. Example: Deleting While Traversing an Array

Suppose an array holds:

```text
Index:   0    1    2    3
Value:  10   20   30   40
             ^
         iterator at index 1 (20)
```

If `20` is deleted, subsequent elements shift left:

```text
Index:   0    1    2
Value:  10   30   40
             ^
       index 1 is now 30
```

If the loop increments the index from `1` to `2` after deletion, it reads `40` and **skips `30`**. No dangling pointer is needed for a bug to occur: a shift in positional meaning suffices.

## 3. Typical Rule Table by Data Structure

The table below describes **common tendencies** to illustrate mechanisms. Exact rules must be checked in the API documentation for your language and container type.

| Structure | Operation | Which Iterators Can Invalidate? | Explanation |
| --- | --- | --- | --- |
| Fixed-size array | Mutate value at valid index | Position usually remains valid; rules depend on element type and contract | No storage move; observable content changes |
| Dynamic array | Insert triggering **reallocation** | Typically all iterators/pointers/references into old storage | All elements may move to different addresses |
| Dynamic array | Insert/delete mid-array **without** reallocation | Positions at or after update point usually affected | Elements shift/move; “end” position can also shift |
| Node-stable linked list | Insert node without deleting old nodes | Iterators to existing nodes usually stay valid | Old nodes retain stable addresses |
| Node-stable linked list | Delete a node | Iterators/references to the deleted node itself | Node no longer exists |
| Hash table | Insert triggering rehash | Bucket-based iterators can invalidate broadly | Bucket distribution changes |
| Hash table | Delete an element | At least iterators to the deleted element | Element no longer belongs to collection |
| Balanced search tree | Insert node / rebalance | In node-stable trees, iterators to old nodes usually stay valid | Rotations change links without destroying existing nodes |
| Balanced search tree | Delete node | At least iterators pointing to deleted node | Node may be destroyed or replaced depending on implementation |
| Array-backed heap | Push/pop then heapify | Position-based iterators still read memory, yet no longer see the same logical element; reallocation invalidates old addresses | Swaps restore heap invariant |
| Graph adjacency list | Append edge to neighbor vector or delete vertex | Iterators of affected adjacency list or vertex may be affected | Growth, index shifts, and link changes |

**Two C++ rules to distinguish clearly:**

1. `std::vector`: on insertion causing **reallocation**, all iterators, references, and pointers to elements become invalid. On insertion **without reallocation**, iterators/references at or after the insertion point invalidate; earlier positions remain guaranteed. `erase` invalidates iterators/references at or after the erased position, including old `end()`. Even non-reallocating `push_back` invalidates old `end()`.
2. `std::list`: `insert` does not invalidate iterators/references to existing elements; `erase` invalidates only iterators/references to the erased element. In `std::unordered_map`, `rehash` invalidates **iterators**, yet does not invalidate pointers/references to surviving elements; `erase` invalidates iterators/references to the erased element.

This shows you cannot conclude “once iterators invalidate, all references also invalidate” or “since element addresses remain valid, iterators can keep traversing.” `std::deque` has more intricate rules depending on front, back, or middle insert/erase; consult exact operation specs rather than generalizing from arrays or linked lists.

## 4. Iterators and Structure Invariants

### 4.1. Dynamic Arrays: Capacity, Addresses, and Logical Elements

Dynamic arrays typically uphold the invariant `0 <= size <= capacity`. When capacity runs out, `append` may allocate a new array, move/copy elements, and free the old region:

```text
Before expansion:
  region A: [8][5][ ][ ]  size=2, capacity=4
                ↑
         pointer into region A

When expansion is needed:
  region B: [8][5][3][7][ ][ ][ ][ ]
  region A: no longer valid

Pointers into region A do not automatically move to region B.
```

In memory-managed languages, compilers or runtimes may hide physical addresses, yet **logical invalidation still occurs**: indices shift, iterators can hit version errors, or loops observe a different set of elements. Using garbage collection does not redefine traversal contracts.

### 4.2. Linked Lists: Node Stability Does Not Mean Arbitrary Deletion

A singly linked list has the form `A -> B -> C -> D`. An iterator pointing to node `B` can safely continue when inserting `X` after `C`, provided existing nodes are not destroyed and the API guarantees node stability. However, deleting `B` renders its address unusable.

In singly linked lists, deleting a node requires knowing its predecessor or using a dedicated delete API. In doubly linked lists, iterators can move in both directions, yet deleting the current node still requires **obtaining the next valid position per contract** before advancing.

### 4.3. Hash Tables: Rehashing vs. Deleting One Element

Hash tables distribute entries into buckets by hash code. As load grows, bucket count may increase via **rehashing**. Although old key–value pairs remain present, bucket placement and traversal order can change completely.

For instance, an iterator saving `bucketIndex = 2` and slot 2 inside that bucket sees buckets double; the element in bucket 2 may relocate elsewhere. Continuing from the old index no longer represents the proper “next element” in the new state.

Some APIs keep **node references** stable across rehashes while invalidating iterators. Others manage element addresses differently. Evaluate three separate guarantees: **iterators**, **references/pointers**, and **traversal order**.

### 4.4. Trees and Heaps: Stable Addresses vs. Element Order

A node-based balanced search tree may rotate after insertion while keeping existing nodes' addresses intact. An iterator pointing to a specific node can then remain valid if the API promises so. Still, **deleting the currently visited node** invalidates it; whether keys may be edited depends on search-order invariants.

Binary heaps are commonly array-backed. After insertion or root extraction, `sift-up`/`sift-down` swaps elements across positions. An index `i` is no longer guaranteed to hold the **same logical element**. This is why many priority queues only expose push and peek/pop-top operations, **not** public iterators with stable-order semantics.

### 4.5. Graphs: Memory Safety Does Not Guarantee Algorithmic Correctness

Consider BFS traversing vertex `A`'s adjacency list. If another thread adds edge `A -> Z`, three distinct questions arise:

1. Is the adjacency list's iterator still valid?
2. Does BFS see the newly added edge?
3. Even if the program does not crash, is the BFS result still accurate for **the graph at start time**?

In dynamic graph algorithms, specify the **graph snapshot/version** being queried or the policy for concurrent edits. Memory safety alone only answers question one.

## 5. Three Traversal Contracts When Data Can Change

Libraries choose different strategies to define behavior when updates occur alongside traversal.

| Strategy | Behavior When Structure Changes | Benefit | Limitation / Cost |
| --- | --- | --- | --- |
| **Fail-fast** | Detects unauthorized modification and errors out, typically via a version counter | Catches contract-violating loops early | Does not guarantee catching all races or ensuring thread safety |
| **Snapshot** | Traverses a consistent image of elements at a fixed point in time | Stable output despite later updates | Full copy can cost `O(n)` time/memory; shallow snapshots do not freeze referenced objects' contents |
| **Weakly consistent** | Continues despite updates; may or may not observe newer changes | Useful for concurrent structures prioritizing throughput | Does not automatically guarantee an atomic snapshot, fixed order, or seeing every change |

### 5.1. Fail-Fast and Modification Counters

A simple design attaches a `modCount` field to each container. Iterators save `expectedModCount` on creation. Every `next()` compares the two values:

```text
Container:
  items
  modCount = 0

iterator():
  return Iterator(index=0, expectedModCount=modCount)

insertOrErase(...):
  modify structure
  modCount += 1

Iterator.next():
  if expectedModCount != container.modCount:
      throw ConcurrentModificationError
  if index >= container.size:
      throw StopIteration
  value = container.items[index]
  index += 1
  return value
```

This is **pseudocode for a design**, not a universal API. It shows how mutations outside the iterator are caught on the next read. If an API provides `iterator.remove()`, that method updates both container and the iterator's expected version, allowing contracted removal of the last returned element.

Version checks typically add only `O(1)` work per step. However, in multithreaded settings, comparing version counters **without proper synchronization** can miss updates; fail-fast is a best-effort bug detector, **never a substitute for locks, atomics, or concurrency control**.

### 5.2. Snapshot: Clarify What Is Captured

`snapshot = list(collection)` creates a shallow copy of elements in many Python scenarios. The new list structure stays unchanged when the original container adds/removes items, yet if elements are mutable objects, **mutations to element contents** can still show through shared references.

Snapshots may take different forms:

- **Shallow key/element copy:** stabilizes the set of elements traversed, not necessarily each element's deep state.
- **Deep copy:** freezes more nested contents at higher cost and isn't always feasible.
- **Versioned / immutable structural snapshots:** multiple iterators can share most old nodes; requires versioning and memory management rules.

Saying “the iterator is a snapshot” is therefore incomplete: clarify whether it freezes **membership, values, order, or the entire object graph**.

### 5.3. Weakly Consistent Traversal and Concurrent Edits

Some concurrent structures permit iteration while other threads add/remove elements. The iterator proceeds without raising `ConcurrentModificationError`, yet offers no guarantee on whether newly added or deleted elements appear unless documented by the API. This fits statistics, monitoring, or near-real-time views.

When requiring **exact point-in-time reporting**, use a consistent snapshot, locking around read/update regions, or proper versioning/transactions; weakly consistent iterators alone do not suffice.

## 6. Practical Examples by Language

### 6.1. Python: Looping Over a `list` Can Skip Elements

The following example does **not** create a copy of `numbers`:

```python
numbers = [10, 20, 30, 40]

for value in numbers:
    if value == 20:
        numbers.remove(value)

print(numbers)  # [10, 30, 40]
```

During iteration, after deleting `20`, the next position may land on `40`, skipping `30`. This example illustrates one concrete outcome; mutating a list mid-loop can skip, repeat, or yield unpredictable results depending on the mutation.

**Safe approach when filtering: build a new result then replace after the loop.**

```python
numbers = [10, 20, 30, 40]
filtered = [value for value in numbers if value != 20]
numbers[:] = filtered
assert numbers == [10, 30, 40]
```

This filtering step takes `O(n)` time and auxiliary memory; slice assignment `numbers[:]` preserves the same list object so other holders of references to that list see the updated contents. However, **iterators created earlier still have no continuation guarantees after the mutation**.

### 6.2. Python: `dict`/`set` Have Different Rules from `list`

With standard Python `dict` and `set` iterators, changing size mid-iteration can raise `RuntimeError`. Example:

```python
counts = {"A": 0, "B": 3, "C": 0}

# Iterate over a snapshot of the key list.
for key in list(counts):
    if counts[key] == 0:
        del counts[key]

assert counts == {"B": 3}
```

`list(counts)` captures the **keys** prior to the loop (`O(n)` auxiliary memory). If a program only updates **values of existing keys**, that normally leaves `dict` size unchanged and follows different rules than adding/deleting keys. Do not generalize “not growing size” into an absolute guarantee for all variants and update operations: follow the library contract.

### 6.3. C++: Using the Iterator Returned by `erase`

In `std::vector`, iterators at and after the erased position become invalid. After `erase(it)`, reusing old `it` violates the contract; capture the valid iterator returned by `erase`.

```cpp
#include <vector>

int main() {
    std::vector<int> values{1, 2, 3, 4, 5, 6};

    for (auto it = values.begin(); it != values.end();) {
        if (*it % 2 == 0) {
            it = values.erase(it); // iterator to next element
        } else {
            ++it;
        }
    }
    // values = {1, 3, 5}
}
```

Per-element `erase` on `vector` can shift trailing elements and cost `O(n)` per removal; to delete many elements, batching via `std::erase_if` (C++20) or `remove_if` + `erase` reduces shifting costs. **Being iterator-safe** does not automatically mean time-optimal.

For `std::list`, a similar loop can use `erase` to advance to the next node without invalidating iterators to remaining nodes. For `std::unordered_map`, if a loop deletes the current element, `erase(it)` likewise returns the next valid iterator; however, **insertions can trigger rehash**, so never insert arbitrarily inside the loop while holding old iterators.

### 6.4. C++: Holding References Across Dynamic Array Growth

```cpp
std::vector<int> values;
values.push_back(10);
int& first = values[0];

values.push_back(20); // may trigger reallocation
// Do not use first anymore if push_back reallocated.
```

To prevent reallocation across a known number of appends, `reserve` can pre-allocate sufficient capacity before obtaining iterators/references; however, `reserve` **itself can reallocate**, and once reserved capacity is exceeded, the risk returns. Alternatives include storing keys or indices and re-looking up elements per contract, or choosing a container with suitable node-stability guarantees.

## 7. Safe Updates During Traversal: Choosing a Strategy by Requirement

| Requirement | Approach | Advantage | Caveat |
| --- | --- | --- | --- |
| Delete elements matching a predicate | Filter into a new sequence, then replace storage | Clear, avoids positional skips | Can need `O(n)` extra memory; for arrays, copying/shifting has cost |
| Delete inside loop with API support | Use `iterator.remove()` or `erase` return value | No need to re-locate elements after each delete | Must obey exact container contract and check time cost |
| Need only initial key set | Snapshot `list(keys)` then iterate | Initial key set/order fixed at snapshot level | Values mapped to keys can still change |
| Need consistent result across entire graph | Versioned snapshot or locking | Algorithm operates on a single defined version | Cost of versioning, retaining memory, or locking |
| Need near-real-time reads on concurrent structure | API-guaranteed weakly consistent iterator | Avoids long read locks in some designs | Additions/deletions may be observed inconsistently |
| Need to avoid dynamic array reallocation | Reserve capacity before creating iterators | Reduces invalidation from growth | Does not prevent middle insert/delete invalidation or exceeding reserved capacity |

### 7.1. Pre-Edit Verification Checklist

1. **Identify what the iterator represents.** Does it track a node address, index, key, bucket, or data version?
2. **List every update operation**, including functions called indirectly inside the loop body: insert/delete, sort, grow, rehash, or key edits.
3. **Read the invalidation rules for the exact container and operation.** Never apply `list` rules to `vector` or vice versa.
4. **Clarify required semantics:** merely avoiding crashes, visiting every initial element exactly once, or observing newly inserted elements too?
5. **Select a mechanism:** iterator-aware erase, post-loop filtering, snapshot, locking, or versioning.
6. **Analyze costs:** snapshots, element shifting, reallocation, locks, and version retention can alter time and memory drastically.
7. **Test edge cases:** empty collection, deleting head/tail, deleting consecutive elements, updates triggering reallocation/rehash, and concurrent updates if supported.

### 7.2. API Design Rules for Iterators

When building a custom container, document clearly:

- Does the iterator capture a fixed version or read live state?
- Which operations invalidate iterators, references, and pointers? Is there a difference between value updates and structural modifications?
- May the currently traversed element be deleted? If so, via which method and how is the next position obtained?
- When the container is destroyed, transferred, moved, copied, or reallocated, do old iterators stay valid?
- In multithreaded environments, what guarantees exist for synchronization, update visibility, and traversal order?
- What are the costs of constructing an iterator, calling `next()`, full traversal, and creating a snapshot?

A good API gives users **a testable contract**, rather than relying on “this loop happened to work on my current machine.”

## 8. Self-Check Exercises

**Exercise 1 — Shifting Indices.** A list `[1, 2, 3, 4, 5]` is traversed by increasing index. At `i = 1`, the program deletes element `2` and then increments `i`. Which element is skipped? Describe how to fix it to visit every remaining element once.

**Exercise 2 — Dynamic Arrays and Capacity.** A `std::vector` has `size = capacity = 8`. You take `auto it = v.begin()`, then call `v.push_back(x)`. Explain why `it` must not be used afterward; if `capacity` had been `16`, which rule changes?

**Exercise 3 — Linked Lists.** An iterator is at node `B` in `A -> B -> C`. Analyze two operations: (a) inserting node `X` after `C`; (b) deleting node `B`. Under a node-stable list API, can the iterator to `B` continue being used in each case?

**Exercise 4 — Hash Tables.** An `unordered_map` increases its bucket count via rehash. Distinguish the fate of iterators vs. references to surviving elements in C++ and explain why they must not be treated as the same guarantee.

**Exercise 5 — Graph Traversal Under Mutation.** BFS begins at `A` on a graph that another thread may update. Identify at least three distinct properties that must be specified if BFS output must match the graph at start time.

**Exercise 6 — Choosing a Strategy.** A service needs to scan all pending requests for a consistent report while other threads keep adding/deleting requests. Choose fail-fast, weakly consistent, or snapshot/versioned synchronization? Explain the choice and potential costs.

<details>
<summary>Answer Key</summary>

1. After deleting `2`, the sequence is `[1, 3, 4, 5]`; incrementing `i` from `1` to `2` skips `3`. When deleting at the current index, do not increment `i` on that turn; or filter into a new sequence outside traversal.
2. `size = capacity` forces `push_back` to reallocate storage for the extra element, invalidating old iterators. If `capacity = 16` without reallocation, iterators to elements before the appended end remain valid, while old `end()` invalidates.
3. (a) Iterator to `B` stays valid if the API guarantees insertion does not destroy old nodes. (b) No: deleting `B` itself invalidates the iterator pointing to it.
4. `rehash` invalidates `std::unordered_map` iterators while references/pointers to surviving elements remain guaranteed valid; iterators depend on bucket traversal state, whereas elements can retain stable node addresses.
5. Specify the graph version, protect data from invalidation or use a snapshot, and ensure traversed vertex/edge lists belong to that same version. Also define the policy for updates arriving after start time.
6. Only a consistent snapshot, or proper locking/transactional versioning, satisfies point-in-time reporting. Weakly consistent can miss or observe mixed-time edits; fail-fast only detects some modifications and forces retries. Account for snapshot memory, synchronization cost, and version retention time.

</details>

## 9. Key Takeaways

**An iterator is a contract between traversal state and underlying storage.** Insertions, deletions, or memory reorganizations can create dangling pointers, shift index meanings, invalidate bucket positions, or reorder elements. Safety depends on **container type, update operation, and API rules**—never infer it from the word “iterator” alone.

Across arrays, linked lists, hash tables, trees, heaps, and graphs, distinguish three questions: **is the traversal position still valid, does it still represent the same element, and does the algorithm output still match the intended data version?** When updates during traversal are required, use API-supported removal methods, post-loop filtering, snapshots, or proper synchronization, and evaluate the added time and memory costs.
