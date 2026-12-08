# Verification and Practice

## Empty Case, Single Element, Duplicate Keys, Index Bounds, and Full Capacity

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn how to build and choose arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs based on invariants, operations, and time and memory complexity. A data structure may work correctly on typical data yet still fail in infrequent states: empty (no elements), single element, duplicate keys, boundary access, or full capacity.

These cases are collectively called **edge cases**. They often expose bugs in initialization, size updates, head/tail pointer handling, key comparison, index calculation, and loop termination conditions. Good testing requires defining the contract of each operation, intentionally constructing boundary states, and then checking both the result and the invariants after the operation.

## 1. Start from the Structure's Contract

Before writing tests, determine what the structure must do in every situation. For example, calling `pop` on an empty stack may be designed to return `false`, return an `optional`, throw an exception, or report an error according to a specific protocol. There is no single choice that is right for every API; what matters is that the behavior is clearly specified and tested consistently.

For each operation, document:

1. Valid input conditions and the states in which the operation is allowed to run.
2. The result when the structure is empty, has a single element, has duplicate keys, or is full.
3. The state after a successful operation and after a failed operation.
4. Invariants that must be preserved, such as `size` matching the actual number of elements, `head`/`tail` being accurate, or the heap order property holding.
5. Time and memory complexity in boundary states; avoid infinite retry loops when the structure is full.

A failed operation must also have a contract. If `push` is rejected because the structure is full, does the structure preserve its existing contents? If `insert` encounters an existing key, is the old value replaced? If an index is invalid, does the API return an error or follow a normalization rule? These questions must be answered before testing.

## 2. Empty Case: Zero Elements

The empty state is often where assumptions about the first or last element break. For a structure with `n` elements, the empty state is `n = 0`; there is no valid element to access, remove, or compare.

### 2.1. Common Bugs

- Reading `array[0]` or `front()` when there are no elements.
- Calling `pop_back()` or popping the top of a stack/heap when empty.
- Dereferencing `head` or `tail` when it is `nullptr`.
- Removing the last element while forgetting to reset the head/tail pointers.
- Computing `size - 1` when `size == 0`, especially with unsigned integer types where subtraction wraps around to a very large value.
- Iterating from `0` to `n - 1` using a loop condition that easily fails when `n == 0`.

### 2.2. Contract for Operations on an Empty Structure

| Structure | Operations to Check | Behavior to Specify |
|---|---|---|
| Array / vector | Reading the first/last element, removing an element | Return an error, throw an exception, or check preconditions; never access out of bounds |
| Linked list | `front`, `back`, `remove` | Both `head` and `tail` are null; removal does not dereference a null pointer |
| Stack | `top`, `pop` | Do not pop an element when empty; the state remains empty after a failed operation |
| Queue / deque | `front`, `back`, `dequeue` | Do not read an element when empty; head/tail indices are not misused |
| Hash table | `find`, `erase` for a missing key | Lookup reports not found; erase does not decrement size |
| Search tree | `find`, `minimum`, `erase` | Root node is null; querying a non-existent key returns the appropriate status |
| Heap / priority queue | `top`, `pop` | Do not read or remove the priority element when the heap is empty |
| Graph | Traversal, getting the first vertex | Do not assume a source vertex exists; traversal result is empty |

### 2.3. Example: Empty Stack

An API can use `std::optional` to represent the absence of an element:

```cpp
#include <optional>
#include <vector>

class Stack {
public:
    void push(int value) {
        data_.push_back(value);
    }

    std::optional<int> pop() {
        if (data_.empty()) {
            return std::nullopt;
        }

        int value = data_.back();
        data_.pop_back();
        return value;
    }

private:
    std::vector<int> data_;
};
```

Tests must confirm that `pop()` on a newly created stack returns `nullopt`, leaves `size` unchanged, and causes no out-of-bounds access. Then `pop()` can be called multiple times in a row to ensure repeated failed operations remain safe.

## 3. Single-Element Case: Head-to-Tail State Transitions

Having exactly one element frequently exposes bugs because the single element is simultaneously the first and the last element. When it is removed, the structure must return to a valid empty state.

### 3.1. Linked List

For a singly linked list with a single node:

```text
head ──┐
       v
     [A | null]
       ^
tail ──┘
```

After removing that node, both `head` and `tail` must be `nullptr`, and `size` must equal 0. If only `head` is updated while `tail` is forgotten, the next insertion may link onto a freed node. For a doubly linked list, the `prev` and `next` links of the head/tail nodes must also be updated accurately.

### 3.2. Queue and Deque

In a single-element queue, `front` and `back` point to the same element. After one dequeue, the queue must return to empty. For a circular queue, the `head` index can wrap around; empty and full states must be distinguished without confusing the two cases.

### 3.3. Trees and Heaps

- Single-node search tree: that node is the root and has no children. Deleting the root must set the root to null.
- Single-element heap: that element is both the root and a leaf. `pop` must reduce `size` to 0 and must not read non-existent left or right children.
- Deleting a node in a tree with two children is a different case from deleting the sole node; it requires separate tests because replacement by successor/predecessor involves multiple steps.

### 3.4. State Transitions to Test

Do not just insert one element and delete it. Test the full sequence of state transitions:

```text
Empty -> add A -> single element -> remove A -> empty
Empty -> add A -> add B -> multiple elements -> remove B -> single element
Single element -> add B -> multiple elements -> remove A -> single element
```

At each step, verify `size`, the result of `front`/`back`/`top`, and internal pointer or index state if verifiable via an invariant validation function.

## 4. Duplicate Keys: Define Semantics Before Testing

Duplicate keys are not always a bug. Their behavior depends on the structure type and API contract.

| Structure | Common Semantics for Duplicate Keys |
|---|---|
| Set | Stores only one copy under the key's equivalence relation; subsequent insertions typically do not increase size |
| Map / dictionary | Each key maps to one value; `insert` may reject an existing key, while `insert_or_assign` replaces the value |
| Multiset / multimap | Allows multiple elements with equivalent keys |
| Custom hash table | Must clearly choose reject, update, keep multiple values, or store a list in the bucket |
| Custom search tree | May reject duplicate keys, maintain a count, or enforce a consistent rule placing equal keys on one side |
| Heap | Multiple elements with the same priority are valid; tie-breaking order must be specified if the application cares |

### 4.1. Key Comparison Must Be Consistent

For a hash table, if `equal(a, b)` indicates that two keys are equivalent, the hash function must give them the same hash value:

\[
equal(a,b) = true \implies hash(a) = hash(b).
\]

If the two functions are inconsistent, two keys considered equal may land in different buckets, and lookup will fail to find an already stored element.

For an ordered tree, equivalence is typically defined via a comparator:

\[
equivalent(a,b) = \neg comp(a,b) \land \neg comp(b,a).
\]

Therefore, two keys do not necessarily have to satisfy `==` returning true to be considered equivalent in `std::map` or `std::set`. The comparator must form a strict weak ordering for tree operations to be meaningful.

### 4.2. Testing Duplicate Keys

Suppose a dictionary specifies that duplicate keys are rejected. With the operations:

```text
insert("user-7", "An")
insert("user-7", "Binh")
```

The test must confirm that the second call reports the key already exists, `size` remains 1, and the key's value is still `"An"`. If the API specifies updating, the result must be `size` 1 with the value becoming `"Binh"`. If the structure is a multimap, `size` must increase and querying by key must return both values according to the contract.

Do not only check the result of `find`. Also check element count, iteration count, value after update, and deletion behavior. A hash table might return the right first value yet still miscount `size` or accidentally delete an entry.

### 4.3. Duplicate Keys in a Heap

A heap allows elements with equal priority. If first-come-first-served ordering is required, add a sequence number as a secondary criterion. Tests should insert multiple elements with the same priority and verify whether the pop order follows the tie-breaking rule. If the contract makes no order guarantee among equal-priority elements, tests should only verify that every element is popped exactly once and overall priority order remains valid.

## 5. Index Bounds and Half-Open Intervals

For a sequence of `n` elements, valid indices are typically:

\[
0 \le i < n.
\]

Consequently:

- When `n = 0`, there is no valid index.
- When `n = 1`, the only valid index is `0`.
- When `n > 0`, the last index is `n - 1`.
- Index `n` is out of bounds, even though it is the position immediately after the last element.

A useful convention for subranges is the **half-open** interval `[left, right)`: including `left` and excluding `right`. The validity condition is:

\[
0 \le left \le right \le n.
\]

The length of the range is `right - left`. An empty range is represented when `left == right`; the range covering the entire sequence is `[0, n)`. This convention makes it easy to concatenate adjacent ranges without adding or subtracting 1 at every boundary.

### 5.1. Mandatory Boundaries

| Scenario | Values to Test | Expectation |
|---|---|---|
| Empty sequence | `n = 0`, access `0` | Rejected or reports an error per API |
| First element | `i = 0` when `n > 0` | Reads the first element accurately |
| Last element | `i = n - 1` when `n > 0` | Reads the last element accurately |
| One past the end | `i = n` | Must not be accessed as a valid element |
| Negative index | `i = -1` | Rejected if the API uses non-negative indices |
| Empty range | `[k, k)` | Returns 0 elements |
| Full-sequence range | `[0, n)` | Returns all `n` elements |
| Trailing range | `[n - 1, n)` when `n > 0` | Returns only the single last element |
| Inverted bounds | `left > right` | Reports invalid input or handles per a clear contract |
| Past-end bound | `right > n` | Rejected; never reads out of bounds |

### 5.2. Off-by-One Errors

An off-by-one error occurs when a loop condition or range boundary is shifted by one unit. For example:

```cpp
// Correct for a vector with n elements:
for (std::size_t i = 0; i < values.size(); ++i) {
    process(values[i]);
}

// Wrong: when i == values.size(), the access goes past the end.
for (std::size_t i = 0; i <= values.size(); ++i) {
    process(values[i]);
}
```

Be especially careful with unsigned types. If `values.size()` is 0, the expression `values.size() - 1` does not produce `-1`; it wraps around to a very large unsigned number. Only compute `size - 1` after confirming `size > 0`, or use an algorithm that avoids that subtraction.

### 5.3. Binary Search

Binary search often fails on termination conditions and bound updates. Using the half-open interval `[left, right)` clearly expresses the remaining search region:

```cpp
#include <vector>

// Returns the first index with a[i] >= target (lower_bound).
std::size_t lower_bound_index(const std::vector<int>& a, int target) {
    std::size_t left = 0;
    std::size_t right = a.size();

    while (left < right) {
        const std::size_t mid = left + (right - left) / 2;
        if (a[mid] < target) {
            left = mid + 1;
        } else {
            right = mid;
        }
    }
    return left;
}
```

The result can equal `a.size()` if all elements are smaller than `target`; that is the insertion position at the end, not a valid element index to read. Tests should include an empty array, a single element, a target smaller than all elements, equal to the first/last element, and larger than all elements. With duplicate data, `lower_bound` must return the first position whose value is not less than target.

## 6. Full Capacity: Specifying Behavior When Out of Space

Not all structures share the same notion of being full. Fixed-size arrays and circular queues have direct capacity limits; vectors can grow up to resource limits; hash tables must rehash or accept high load; heaps can expand their backing array.

For bounded structures, the API must choose one of the following policies:

- **Reject:** refuse the new element and report failure, keeping existing data intact.
- **Block:** wait until space becomes available, commonly used in a bounded blocking queue.
- **Overwrite:** overwrite old elements according to a specific rule, commonly seen in ring buffers retaining the newest data.
- **Grow:** allocate additional capacity, if resources and limits permit.

No policy is inherently right by default. Choose according to data requirements: a task queue should not silently overwrite old tasks; a logging buffer may prefer keeping the newest samples; a vector typically grows capacity automatically.

### 6.1. Circular Queue

A circular queue (circular buffer) uses a fixed array and wrap-around indices. An easy-to-verify implementation stores `head` and `count`; the back insertion position is at:

\[
tail = (head + count) \bmod capacity.
\]

The empty condition is `count == 0`; the full condition is `count == capacity`. Storing `count` cleanly distinguishes both states even when `head` and `tail` have the same value. If `capacity == 0`, modulo must not be performed; the constructor or insertion operation must handle this case separately.

Example contract for a bounded queue:

```text
push(x):
    if capacity == 0 or count == capacity: return FULL
    tail = (head + count) mod capacity
    buffer[tail] = x
    count = count + 1
    return OK

pop():
    if count == 0: return EMPTY
    x = buffer[head]
    head = (head + 1) mod capacity
    count = count - 1
    return x
```

Tests must cover capacity 0, capacity 1, filling to full, inserting one more time, popping after full, inserting again after popping, and wrapping around the end of the array multiple times. With capacity 1, `head` always returns to 0 after each pop/push; if the code relies solely on `head == tail` without a count or distinguishing flag, it is very easy to confuse empty with full.

### 6.2. Hash Tables and Load Thresholds

In a hash table using chaining, the element count can exceed the bucket count, though a high load factor lengthens bucket chains. In open addressing, the table needs empty slots or tombstones to handle insertions; when no suitable slot remains, it must rehash or report full.

Hash table tests must verify:

- Inserting up to the load factor threshold triggers a rehash at the right time.
- Looking up all keys before and after rehashing still returns the right values.
- Duplicate keys follow the chosen policy.
- Deletions creating tombstones do not break the probe chain for keys located after them.
- The probe loop terminates after at most the number of buckets, never looping infinitely when the table is full or contains only tombstones.
- When allocating a new table fails or exceeds limits, the structure retains a valid state per contract.

### 6.3. Vectors and Heaps

A vector distinguishes `size()` (number of existing elements) from `capacity()` (number of elements it can hold before needing reallocation). Calling `reserve(100)` does not create 100 elements; `size()` remains unchanged. Tests must verify that an element at index `size()` is not accessed simply because `capacity` is larger.

Heaps typically use a vector as their backing storage. When adding an element exceeds capacity, the vector may reallocate, but the heap must preserve the priority relation after the new element is inserted. If further allocation is impossible, the operation must have clear error behavior; `size`, the array, and the heap invariant must not fall out of sync.

## 7. Edge Case Matrix by Structure

The following table is a checklist for designing tests. Specific outcomes must follow your project's API contract.

| Structure | Empty | Single Element | Duplicate Keys / Values | Index / Position Bounds | Full Capacity |
|---|---|---|---|---|---|
| Array / vector | Do not read elements; size 0 | Index 0 valid; delete leaves empty | Duplicate values remain separate elements | `0`, `size-1`, `size`, range `[l,r)` | Distinguish size/capacity; check reallocation |
| Linked list | head and tail null | Deleting sole node sets both null | Multiple nodes with equal value retain distinct identity | Insert/delete at head, tail, and middle node | If using a fixed pool, test pool exhaustion |
| Stack | top/pop per empty contract | Pop empties the stack | Duplicate values still pop in LIFO order | Top and bottom; no access below bottom | Fixed stack rejects or reports full |
| Queue / deque | front/back/pop empty | Front and back refer to same element; pop empties | Equal elements follow FIFO | Head/tail, index wraparound | Test full, wraparound, capacity 0/1 |
| Hash table | find/erase missing key | Delete sole element | Insert/update/multi per contract; hash/equality consistent | First/last bucket, probe wraparound | Rehash or report full; bounded tombstone probe loop |
| Search tree | root null | Root is a leaf; delete root | Clear reject, count, or duplicate placement rule | Min/max, out-of-range keys, successor/predecessor | Test node/pool limit if bounded |
| Heap | top/pop per empty contract | Pop sole element | Multiple equal priorities | Root, last leaf, parent/child indices | Backing array grows or reports out of memory |
| Graph | 0 vertices, 0 edges; empty traversal | 1 isolated vertex | Parallel edges, self-loops, duplicate edges per contract | Negative/out-of-range IDs, first/last vertex | Fixed vertex/edge pool or capacity limit |

## 8. Specific Edge Cases for Trees and Graphs

### 8.1. Search Trees

Beyond empty and single-node trees, deletion in a search tree has three main cases:

1. Leaf node: simply remove the link from its parent.
2. Node with one child: connect the parent directly to the child.
3. Node with two children: replace with the successor or predecessor, then delete the replacement node.

Tests should cover deleting the root in all three cases, deleting a non-existent key, deleting duplicate keys per policy, and finding min/max when the tree has only one node. After each operation, perform an inorder traversal to verify key order and call the invariant checker if the tree is balanced.

### 8.2. Graphs

For graphs, distinguish:

- Empty graph: no vertices and no edges; BFS/DFS must not assume a default source vertex.
- Single isolated vertex: one vertex and no edges; traversal from that vertex returns exactly one vertex.
- Self-loop: an edge from a vertex to itself; must specify whether allowed.
- Parallel edges: multiple edges connecting the same pair of vertices; simple graphs usually reject them, multigraphs allow them.
- Duplicate edges: adding the same edge multiple times may be ignored or create multiple edges depending on the contract.
- Non-existent vertex: adding an edge with an out-of-range ID must be rejected or handled per API, never accessing an adjacency list array out of bounds.

For an undirected graph, adding an edge `(u, v)` typically updates the adjacency lists of both `u` and `v`. If `u == v` is a self-loop, determine how to store it so the edge is not unintentionally counted twice. Tests must confirm edge counts and adjacency lists match the convention.

## 9. Designing a Systematic Test Suite

There is no need to write a separate test for every combination if many combinations share the same root cause. You can partition by state and operation:

### 9.1. State Transition Tests

A sequence of operations can uncover bugs that isolated tests miss:

```text
1. Create a new structure.
2. Verify it is empty.
3. Attempt retrieval/deletion operations while empty.
4. Insert one element A.
5. Verify the single-element state.
6. Insert element B or a duplicate key.
7. Verify size and duplicate rules.
8. Fill the structure to capacity if bounded.
9. Attempt insertion while full and verify existing data.
10. Remove elements until empty.
11. Insert again to verify the structure is reusable.
```

### 9.2. Differential Testing Against a Simple Model

For complex structures, use a simple reference model to compare after every operation. For example:

- A custom queue compared against a vector or deque in tests.
- A custom stack compared against a vector.
- A custom hash table compared against a standard map/dictionary using the same duplicate-key policy.
- A heap compared against a sorted sequence or multiset.
- A search tree compared against a standard key set and verified via inorder traversal.
- A graph compared against a vertex/edge set model, then comparing BFS/DFS using the same ordering rules.

After each random operation, compare results, `size`, and invariants. On mismatch, record the seed and operation sequence so the bug is reproducible.

### 9.3. Property-Based Testing

Instead of checking only a few fixed inputs, property-based testing generates many operation sequences and checks invariants that must always hold. For example:

- Stack: popped elements come out in the reverse order of pushes.
- Queue: dequeued elements come out in the order of enqueues.
- Set: adding an existing key does not increase the element count.
- Map: each key has at most one value per the update policy.
- Min-heap: after each operation, the root element is no greater than its children.
- Search tree: inorder traversal is non-decreasing if the tree permits equivalent keys per the chosen rule.
- Graph: every vertex in BFS/DFS output belongs to the graph and does not appear repeatedly if visited tracking is correct.

### 9.4. Invariant Checks

You can build a `validate()` helper used only in tests or debug builds. For example:

| Structure | Invariants to Check |
|---|---|
| Vector / dynamic array | `0 <= size <= capacity`; range `[0, size)` holds valid elements |
| Linked list | Counted nodes equal `size`; `head`/`tail` accurate; `tail.next` is null; doubly linked list has consistent back links |
| Stack | `size` matches element count; `top` matches last element per LIFO |
| Circular queue | `0 <= count <= capacity`; indices are within valid bounds when `capacity > 0`; pops follow FIFO |
| Hash table | Every key is found on lookup; entry count matches `size`; tombstones do not break probe sequences |
| Tree | Key ordering, parent-child links, and height/balance metadata are updated accurately |
| Heap | Parent-child priority relation holds at every node |
| Graph | All edge endpoints exist; bidirectional representation is consistent for undirected graphs |

## 10. Techniques for Finding Boundary Bugs

- **Boundary value analysis:** test values just below, right at, and just above boundaries. For arrays, test `-1`, `0`, `n-1`, `n`; for capacity, test `0`, `1`, `capacity-1`, `capacity`, `capacity+1`.
- **Equivalence partitioning:** divide inputs into groups with the same behavior, such as new keys, existing keys, missing keys, valid indices, and invalid indices.
- **Mutation sequences:** test consecutive operations, especially insert then delete, delete the last element then insert again, rehash then lookup, or pop to empty then push again.
- **Fuzzing:** generate random or structured inputs to find operation sequences that break invariants. Save the seed and failing input.
- **Sanitizers:** AddressSanitizer helps detect many memory access bugs; UndefinedBehaviorSanitizer helps catch some forms of undefined behavior; appropriate tools depend on language and platform.
- **Coverage:** check whether branches handling empty, single-element, duplicate, full, and invalid index cases were executed. High coverage does not replace checking correct results.

## 11. Common Mistakes

1. **Testing only normal data:** bugs often hide in transitions from 0 to 1, from 1 back to 0, or at capacity limits.
2. **Leaving empty behavior unspecified:** each method handles it differently, making safe usage difficult for callers.
3. **Confusing `size` with `capacity`:** reserved memory is not valid elements to access.
4. **Failing to define duplicate-key policy:** tests expect one behavior while the implementation does another.
5. **Using `==` instead of comparator equivalence:** can break ordered-tree tests with custom key types.
6. **Using unsigned subtraction on empty states:** `size - 1` can wrap around.
7. **Leaving hash table probe loops unbounded:** a full table or one containing only tombstones can cause an infinite loop.
8. **Failing to distinguish empty and full in a circular queue:** equal head and tail indices can represent both states.
9. **Not checking state after failed operations:** rejecting an insert must not lose old elements or mis-increment size.
10. **Testing only outputs:** a structure can return one right answer while corrupting internal links or invariants.

## 12. Practical Checklist

Before considering a data structure reliable, verify:

- [ ] Newly created state and all operations on an empty structure.
- [ ] Single-element state and removing the last element.
- [ ] Multiple elements with equal values or equivalent keys.
- [ ] Insert/update/reject/multi policy for duplicate keys.
- [ ] First index, last index, one past the end, negative index, and empty/full-range slices.
- [ ] Capacity equal to 0, 1, exact full, and over capacity.
- [ ] Failed operations leave the structure in a valid state.
- [ ] Invariants are checked after sequences of operations.
- [ ] Differential tests against a reference model or property-based tests.
- [ ] Failures are reproducible using specific seeds and inputs.

Empty cases, single elements, duplicate keys, index bounds, and full capacity are small tests with high bug-finding power. When the contract is clearly defined, each edge case becomes a reproducible and verifiable state. Combining state transition tests, invariant checks, and differential testing against simple models ensures that arrays, lists, stacks, queues, hash tables, trees, heaps, and graphs remain correct even at boundaries that normal data rarely reaches.
