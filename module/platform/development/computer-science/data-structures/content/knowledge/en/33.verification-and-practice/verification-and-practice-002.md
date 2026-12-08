# Checking Invariants After Every Mutating Operation

A data structure may answer a current query correctly yet already contain a bug that surfaces only on a subsequent operation. For example, a circular queue might return the right front element even when `head` is off by one; the bug only appears when the buffer fills up and must overwrite or expand. The way to catch this early is to define the structure's **invariants** and re-check them after every state-mutating operation.

An invariant is a condition that must hold in every valid steady state. A correct mutating operation must start from a state satisfying the invariants, meet its preconditions, perform its changes, and finish in a state that continues to satisfy the invariants. A checker should verify the actual structure from links, storage slots, and metadata rather than trusting counters that the mutating operation itself just updated.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to read invariants and evaluate time and memory complexity to select suitable structures. Invariant checking directly connects these two skills: you must know what the structure must preserve, which operations can break those conditions, and whether verification cost fits the development stage.

## 1. Invariants, Preconditions, and Postconditions

Describe a mutating operation using three parts:

- **Precondition:** condition that must hold before calling the operation.
- **Postcondition:** outcome the operation must guarantee upon completion.
- **Invariant:** condition that must hold for every steady state of the structure.

Stack example:

~~~text
push(x):
    precondition: stack is in a valid state
    postcondition: new size = old size + 1
                  new top contains x
    invariant: size >= 0
               size = number of nodes reachable from top
~~~

For a valid operation, we want to establish:

~~~text
I(S) AND Pre(S, input)
    => operation(S, input) returns S'
       AND I(S')
       AND Post(S, input, S')
~~~

Where I is the invariant predicate, S is the pre-state, and S' is the post-state. Invariant checking verifies `I(S')`; postcondition checking verifies whether the operation has the intended meaning. The two are related, not interchangeable.

### 1.1. Structural vs. Semantic Invariants

**Structural invariants** describe how data is organized:

- Valid element count does not exceed array capacity.
- In a doubly linked list, `next` and `prev` must point back to each other.
- In a min-heap, parent keys are no greater than child keys.
- In a search tree, left-branch keys are smaller than the node's key under the chosen duplicate rule.

**Semantic invariants** describe the meaning of the data:

- A queue holds exactly the enqueued-but-not-yet-dequeued elements in FIFO order.
- A map contains no two logically duplicate keys.
- An undirected graph has symmetric edges in its adjacency lists.
- An older persistent version remains unchanged after creating a new version.

A structure can pass link checks yet still be semantically wrong. For instance, a doubly linked list might have all pointers consistent while element order was reversed by a splice operation. Therefore, verify both shape and contents.

### 1.2. Checking at Steady States

A multi-step update algorithm may temporarily break invariants while running. For example, when detaching a node from one list and linking it into another, some pointers may not update simultaneously. That is not necessarily a bug if intermediate states cannot be observed and the operation always restores invariants before returning.

Checking rules:

1. Call the checker before the operation to confirm the input state.
2. Execute the full mutating operation.
3. Only after the operation completes, call the checker on the new state.
4. If the operation fails, verify the structure remains valid under the defined error policy.

In concurrent structures, a checker must not traverse a structure mid-mutation without a lock or consistent snapshot. Otherwise, the checker itself may read an intermediate state and report false errors.

## 2. Designing a Good Invariant Checker

A reliable checker should be as independent of the update logic as possible. If `insert` and `validate` share the same buggy position-calculation helper, both can agree on the same wrong result.

### 2.1. Checking from Underlying Data

Prefer recomputing facts from the base structure:

- Count reachable nodes and compare with `size`.
- Scan occupied slots and compare with `count`.
- Recompute parent-child relationships instead of trusting height metadata.
- Verify every edge from both endpoints instead of trusting `degree`.
- For tree aggregates, recompute from leaves or children to compare against stored node values.

The checker does not necessarily need an entirely different algorithm, but it should avoid relying on the same derived state that may have been updated incorrectly.

### 2.2. Checking Bounds and Uniqueness

A checker should detect:

- Out-of-bounds pointers or indices.
- Revisited nodes when the structure must be acyclic.
- Two logical positions referencing the same node when sharing is disallowed.
- Missing or duplicated elements.
- Negative, out-of-range, or content-mismatched metadata.

In structures with valid sharing like persistent trees, a node having multiple parents across different versions is not an error. The checker must know whether its scope is a single version or the entire version graph.

### 2.3. Reporting Diagnosable Errors

A useful checker should report which condition failed and where:

~~~text
InvariantViolation:
    structure = DoublyLinkedList
    node_id = 17
    condition = node.next.prev == node
    observed = node.next.prev points to node 12
~~~

Concrete diagnostics help pinpoint the very first operation that corrupted the structure. Returning just `false` is rarely enough when a failure occurs inside a sequence of thousands of operations.

## 3. Invariants of a Dynamic Array

A dynamic array stores logical elements in a contiguous region and may hold extra capacity for efficient appending.

Let:

- **size:** number of current logical elements.
- **capacity:** number of allocated slots.
- **data:** memory region holding the slots.

Core invariants:

1. 0 <= size <= capacity.
2. Positions `0` through `size - 1` hold valid elements.
3. Logical reads do not access positions from `size` onward.
4. If capacity is 0, `data` must be in the empty state per implementation convention.
5. Every logical element appears exactly once in the exact right order.

### 3.1. Checks After Append

After `append(x)`:

- `size` increases by exactly 1.
- The element at old `size` equals x.
- Prior elements keep their order and values.
- If a resize occurred, new capacity is at least `size` and old data was copied completely.

Structural checker:

~~~text
validate_dynamic_array(a):
    assert 0 <= a.size
    assert a.size <= a.capacity

    if a.capacity == 0:
        assert a.data is EMPTY
    else:
        assert length_of_allocation(a.data) >= a.capacity

    for i in 0 .. a.size - 1:
        assert slot_is_initialized(a.data, i)
~~~

In languages with manual memory management, `slot_is_initialized` must rely on valid initialization metadata; never read an uninitialized slot directly just to inspect it.

### 3.2. Checks After Insert and Delete

For insert at index i, the precondition is `0 <= i <= size`. Afterward:

- `size` increases by 1.
- The new element resides at i.
- Old elements before i keep their positions.
- Old elements from i onward shift right by exactly one position.

For delete at i, the precondition is `0 <= i < size`. Afterward:

- `size` decreases by 1.
- The element previously at i is removed.
- Elements after i shift left by exactly one position.
- No logical elements are lost other than the deleted one.

Checking `size <= capacity` alone does not prove insert/delete correctness. You must compare contents against a reference model or verify ordering postconditions.

## 4. Invariants of a Linked List

### 4.1. Singly Linked List

For a singly linked list with `head`, `tail`, and `size`:

1. If `size == 0`, both `head` and `tail` are null.
2. If `size > 0`, both `head` and `tail` are non-null.
3. `tail` is the last node reachable from `head`.
4. `tail.next` equals null.
5. The number of nodes reachable from `head` to the end equals `size`.
6. There are no cycles if the structure is defined as a linear list.

A checker should detect cycles before counting infinitely. You can use Floyd's tortoise-and-hare algorithm or a visited-address set.

~~~text
validate_singly_list(list):
    if list.size == 0:
        assert list.head == null
        assert list.tail == null
        return

    assert list.head != null
    assert list.tail != null
    assert list.tail.next == null
    assert no_cycle_from(list.head)

    count = 0
    node = list.head
    last = null
    while node != null:
        count = count + 1
        last = node
        node = node.next

    assert count == list.size
    assert last == list.tail
~~~

### 4.2. Doubly Linked List

In addition to the above, each link pair must be symmetric:

- If `x.next = y`, then `y.prev = x`.
- If `x.prev = y`, then `y.next = x`.
- `head.prev = null`.
- `tail.next = null`.

~~~text
validate_doubly_list(list):
    assert (list.size == 0) == (list.head == null)
    assert (list.size == 0) == (list.tail == null)

    if list.size == 0:
        return

    assert list.head.prev == null
    assert list.tail.next == null
    assert no_cycle_from(list.head)

    count = 0
    previous = null
    node = list.head

    while node != null:
        assert node.prev == previous
        if node.next != null:
            assert node.next.prev == node

        previous = node
        node = node.next
        count = count + 1

    assert previous == list.tail
    assert count == list.size
~~~

A checker traversing from `head` detects `next`/`prev` errors. You can also traverse backward from `tail` to catch cases where `tail` is not on the same chain or reverse links are broken.

### 4.3. Checking Splice and Split Operations

Splice, split, and remove operations mutate multiple pointers. After each operation, check:

- No node belongs to two independent lists simultaneously, unless sharing is permitted.
- Each list's `size` equals its actual node count.
- Each list's `head`/`tail` are accurate.
- Transferred nodes retain their relative order.
- Removed nodes are no longer referenced by the list.

If an operation moves nodes between two lists, check both structures afterward; checking only the source list can miss a node dropped from both.

## 5. Invariants of Stacks and Queues

### 5.1. Stack

For a stack implemented with a linked list:

- `top` is the first node.
- `size` equals the number of nodes reachable from `top`.
- `pop` removes only the `top` node.
- `push` places the new node before the old `top`.

For a stack implemented with an array:

- 0 <= size <= capacity.
- The top element sits at index `size - 1` when non-empty.
- `pop` decrements `size` by exactly one and returns the former top element.

The key semantic postcondition is LIFO. A checker can compare a sequence of pops after a sequence of pushes against the reversed order of pushed values.

### 5.2. Circular Queue

A circular queue typically has:

- `buffer`: array of size `capacity`.
- `head`: index of the first element.
- `size`: number of logical elements.

When `capacity > 0`:

1. 0 <= head < capacity.
2. 0 <= size <= capacity.
3. The k-th logical element resides at `(head + k) mod capacity` for `0 <= k < size`.
4. `front` is the 0-th logical element.
5. `back` is the `(size - 1)`-th logical element when non-empty.

~~~text
validate_ring_queue(q):
    if q.capacity == 0:
        assert q.size == 0
        assert q.head == 0
        return

    assert 0 <= q.head < q.capacity
    assert 0 <= q.size <= q.capacity

    for k in 0 .. q.size - 1:
        index = (q.head + k) mod q.capacity
        assert slot_is_initialized(q.buffer, index)

    if q.size == 0:
        assert q.front_is_empty()
    else:
        assert q.front() == q.buffer[q.head]
        back_index = (q.head + q.size - 1) mod q.capacity
        assert q.back() == q.buffer[back_index]
~~~

If an implementation uses two indices `head`/`tail` without `size`, clearly define how empty and full are distinguished: reserving one empty slot, using a counter, or using a separate flag. The checker must reflect that exact convention.

The `capacity == 0` branch in the example assumes an unallocated queue sets `head = 0`. If your implementation uses a different sentinel, adjust the condition to its actual convention.

### 5.3. Checking FIFO

Checking `head`, `size`, and indices is not enough to prove FIFO. Use a simple reference model such as a standard list or queue:

1. Generate an enqueue/dequeue sequence.
2. Execute the same operations on the queue under test and the model.
3. Compare dequeue results, `front`, `size`, and emptiness after each step.

Checking after every operation pinpoints the exact enqueue or dequeue that first broke ordering.

## 6. Invariants of a Hash Table

Hash tables handle collisions in different ways. The checker must match the implementation.

### 6.1. Chaining

For every bucket:

- Every key in the bucket must hash to that bucket under the hash function and current capacity.
- No logically duplicate keys exist if the map/set disallows duplicates.
- Total entries across all buckets equal `count`.
- Each entry appears only once.
- If buckets use linked lists, node chains have no cycles.
- Load factor is computed from `count` and bucket count, not taken from an unverified cached value.

~~~text
validate_chained_hash_table(t):
    if t.bucket_count == 0:
        assert t.count == 0
        return

    total = 0
    seen_keys = empty_set()

    for bucket_index in 0 .. t.bucket_count - 1:
        if t.buckets[bucket_index].uses_linked_nodes:
            assert no_cycle_from(t.buckets[bucket_index].head)
        for entry in t.buckets[bucket_index]:
            assert hash(entry.key) mod t.bucket_count == bucket_index
            assert entry.key not in seen_keys
            add entry.key to seen_keys
            total = total + 1

    assert total == t.count
    if t.caches_load_factor:
        assert abs(t.load_factor - total / t.bucket_count) <= EPSILON
~~~

If the implementation allows an empty table with `bucket_count == 0`, handle that case before division. Load factor is floating-point, so if cached, compare within an appropriate tolerance or compare integer numerators/denominators rather than demanding exact floating-point equality. If the hash function uses a seed or state, the checker must use the exact configuration applied to the table. On resize, all entries must be redistributed for the new capacity.

### 6.2. Open Addressing

Open addressing typically has three slot states:

- `EMPTY`: never held an entry in the current probe chain.
- `OCCUPIED`: currently holds an entry.
- `DELETED`: tombstone; entry was deleted, yet the slot must keep a marker so searches continue probing.

Invariants:

1. `count` equals the number of `OCCUPIED` slots.
2. Each logical key appears at most once.
3. Every `OCCUPIED` entry can be found via its exact probe sequence.
4. Along the probe path from the initial index to the entry's slot, no `EMPTY` slot blocks it.
5. `DELETED` is not treated as `EMPTY` during search.
6. The tombstone counter matches the number of `DELETED` slots if maintained.

A checker can re-run lookup along the probe sequence for every `OCCUPIED` entry and verify it lands on the exact slot. Do not check `hash(key) mod capacity == slot` alone, since open addressing allows entries to sit at subsequent probe positions.

### 6.3. Checks After Insert, Delete, and Resize

After insert:

- `count` increases by exactly one if the key did not exist.
- If the key already existed in a map, the value updates without increasing `count`.
- Lookup returns the new value accurately.

After delete:

- `count` decreases by exactly one if the key existed.
- Lookup reports the deleted key is not found.
- Keys located after the tombstone in the same probe sequence remain reachable.

After resize/rehash:

- All existing keys remain accessible.
- No keys are duplicated or lost.
- All slots follow the probe sequence for the new capacity.
- `count` and tombstone count are recomputed accurately.

## 7. Invariants of Search Trees

For a BST with distinct keys and the rule left-smaller, right-larger:

1. Every key in the left subtree is smaller than the node's key.
2. Every key in the right subtree is larger than the node's key.
3. No cycles exist.
4. Each node has only one parent in a standard tree.
5. If parent pointers are stored, parent/child links must be symmetric.
6. If `size` or `height` is stored, metadata must match the actual subtrees.

### 7.1. Checking Order with Bounded Intervals

Comparing a node only with its two direct children is insufficient. A deep node can violate an ancestor's bound while still respecting its direct parent.

Example:

~~~text
       10
      /  \
     5    20
         /
        7
~~~

Node 7 is smaller than 20, satisfying its parent link, yet it sits in 10's right subtree and violates the BST property.

The checker passes inherited bounds and a `visited` set to detect cycles or a node attached in two places within the same tree:

~~~text
validate_bst(node, lower, upper, visited):
    if node == null:
        return 0

    assert node not in visited
    add node to visited
    assert lower is null or lower < node.key
    assert upper is null or node.key < upper

    left_count = validate_bst(node.left, lower, node.key, visited)
    right_count = validate_bst(node.right, node.key, upper, visited)

    actual_count = 1 + left_count + right_count
    assert node.subtree_size == actual_count
    return actual_count
~~~

If duplicates are allowed, define the rule consistently: duplicates always go left, always go right, or store multiplicity at the node. The checker must replace strict comparisons with that exact rule.

When invoking the checker from the root, initialize `visited` as an empty set. For trees that can degenerate very deeply, use an explicit stack instead of recursion to avoid call-stack overflow; `visited` still catches cycles and invalidly shared nodes.

### 7.2. AVL and Red-Black Trees

For AVL trees:

- Height stored at each node must match the height recomputed from its two subtrees.
- `abs(height(left) - height(right)) <= 1`.
- BST ordering must still hold.

For Red-Black trees:

- The root is black.
- A red node has no red children.
- Every path from a node to NIL leaves has the same black height.
- The NIL sentinel follows the implementation's color and link conventions.
- BST ordering must still hold.

The checker must compute black height independently per path; checking only for no consecutive red nodes is insufficient.

### 7.3. Checks After Rotation

Rotations change several links without altering inorder sequence. After each rotation in debug mode:

- Check parent/child links.
- Check for absence of cycles.
- Check that inorder traversal still increases per the key rule.
- Check height, size, or color per tree type.

If you check only after a full insert/delete, a rotation bug may be masked by a subsequent step. While developing balancing algorithms, checking immediately after each primitive rotation isolates bugs much better.

## 8. Invariants of a Heap

For an array-backed min-heap:

- Elements lie in `[0, size)`.
- For every `i > 0`, the parent key at `(i - 1) // 2` is no greater than the key at `i`.
- `size` does not exceed `capacity`.
- The smallest element sits at the root when the heap is non-empty.

~~~text
validate_min_heap(h):
    assert 0 <= h.size <= h.capacity

    for child in 1 .. h.size - 1:
        parent = (child - 1) // 2
        assert h.data[parent] <= h.data[child]
~~~

After insert, the new element must be sifted up to a valid spot. After extract-min, the last element moves to the root and sifts down. A post-operation heap-order checker verifies parent-child relations; postcondition checks must verify the returned value is the former minimum.

For heaps with handles or an index map to update/delete arbitrary elements, add invariants tying handles, array positions, and the auxiliary map together. Valid heap order can still return the wrong handle if the index map drifts out of sync.

## 9. Invariants of Union-Find

Disjoint Set Union (Union-Find) uses a `parent` array and optionally `rank` or `size`:

1. Every index has a valid parent in `[0, n)`.
2. Parent links form rooted trees with no cycles.
3. A root satisfies `parent[root] = root`.
4. If `size` is stored at roots, it equals the element count in that component.
5. If `rank` is stored, it follows the increment rule when merging two equal-rank trees; it need not equal actual height after path compression.
6. Every element has a unique representative root.

A checker can find every element's root without path compression, tally counts per root, and compare against stored root sizes. Do not call a path-compressing `find()` inside a checker if the goal is observing state without mutating it. With union by rank, paths have length O(log n), so a naive check costs O(n log n); a checker using memoization after verifying acyclicity can compute all roots in O(n).

After `union(a, b)`:

- If the two elements were in different components, component count decreases by one.
- If already in the same component, component count stays unchanged.
- All elements from both prior components share the same root after union.
- New component size equals the sum of the two old sizes if size is tracked.

## 10. Invariants of Graphs

Graphs must clearly specify directed vs. undirected, weighted vs. unweighted, and whether self-loops and parallel edges are permitted.

### 10.1. Adjacency List

For a graph with n vertices:

- Each vertex is identified within a valid domain.
- Every edge destination must be an existing vertex.
- If undirected, edge u-v appears in both u's and v's lists per storage convention.
- If simple, no duplicate edges and no self-loops if prohibited by spec.
- If `degree` is stored, it must match actual incident edge count.

For directed graphs, edge u-v does not require edge v-u. The checker must avoid enforcing symmetry erroneously.

### 10.2. Adjacency Matrix

For an `n × n` matrix:

- Row and column counts both equal n.
- Each cell accurately represents edge state per convention.
- For undirected graphs, the matrix must be symmetric.
- If self-loops are disallowed, the diagonal must equal 0 or the no-edge sentinel.
- Weights must lie in the valid domain; distinguish no-edge from a weight-0 edge.

### 10.3. Checks After Add/Remove Edge

After adding an edge:

- Edge count increases per the single-count or double-count convention in undirected graphs.
- The edge is discoverable from the appropriate endpoint(s).
- No duplicate edge is created if disallowed.
- Degrees of involved vertices update accurately.

After removing an edge:

- The edge no longer appears.
- Other edges remain intact.
- Degrees decrease appropriately.
- For undirected graphs, both symmetric records are removed.

## 11. Invariants of Persistent Structures

Persistent structures keep multiple versions coexisting. Beyond per-version internal invariants, verify sharing invariants:

1. Each version has a well-defined root.
2. Published nodes are never mutated in place.
3. Updates allocate new nodes along the modified region and share unchanged regions per rule.
4. Reading an old version after an update still returns the old result.
5. Node reclamation occurs only when no version or reader still references it.

An important test pattern:

~~~text
old_snapshot = structure.snapshot()
old_value = query(old_snapshot, key)

new_version = update(old_snapshot, key, new_value)

assert query(old_snapshot, key) == old_value
assert query(new_version, key) == new_value
assert validate(old_snapshot)
assert validate(new_version)
~~~

If nested values are mutable, clarify whether snapshots guarantee deep immutability or only structural immutability. The checker must verify the exact chosen contract.

## 12. Checking After Every Operation in a Sequence

A bug is often hard to reproduce if you only check the final state. In a 500-step sequence, step 37 might corrupt metadata while step 120 triggers a crash.

Checking pattern:

~~~text
assert_valid(structure)

for operation in operations:
    expected = reference_model.apply(operation)
    actual = structure.apply(operation)

    assert actual == expected
    assert_valid(structure)
    assert structure.logical_contents() == reference_model.contents()
~~~

A checker after every operation identifies the first failing point. Comparing with a reference model verifies operation meaning, while the invariant checker verifies internal structure.

### 12.1. Pre- and Post-Checks

In debug/test mode, you can use:

~~~text
apply_checked(structure, operation):
    validate(structure)
    before = reference_model.snapshot()

    try:
        result = operation(structure)
    except ExpectedError:
        assert_valid(structure)
        assert structure.logical_contents() == before
        raise

    validate(structure)
    return result
~~~

Comparing against the pre-error state holds only if the API promises failed operations do not mutate the structure. If the API allows partial updates before raising an error, the contract must describe that state explicitly; ideally, use transactions or rollback to avoid half-finished states.

### 12.2. Do Not Test Only Successful Operations

Also test:

- Popping an empty stack.
- Dequeuing an empty queue.
- Deleting a missing key.
- Inserting at a negative index or past `size`.
- Adding an edge with an invalid vertex.
- Updating a node not belonging to the tree.
- Resizing on allocation failure if the environment can simulate it.

After errors, check invariants and state per contract. An operation rejecting invalid input must still leave the structure in a valid state.

## 13. Property-Based Testing and Operation Sequence Generation

Property-based testing generates many inputs and operation sequences instead of relying on a few hand-written examples. Each step executes an intentionally valid or invalid operation, then checks properties.

Stack example:

~~~text
generate sequence of:
    push(random_value)
    pop()
    peek()

after every operation:
    assert_valid(stack)
    assert stack.contents == reference_stack.contents
~~~

For queues, generate enqueue/dequeue; for hash tables, generate put/get/delete; for trees, generate insert/search/delete; for heaps, generate push/pop-min.

### 13.1. Generating Boundary Data

Uniform random distributions can miss critical cases. Increase the probability of:

- Empty structures and single-element structures.
- Capacity exactly equal to `size`.
- First and last indices.
- Duplicate keys or equal values.
- Heavy hash collisions.
- Skewed trees when unbalanced.
- Circular queue wrap-around.
- Alternating insert and delete sequences.
- Sizes near split, merge, or resize thresholds.

### 13.2. Shrinking to Find the Shortest Sequence

When a 1,000-operation sequence breaks an invariant, a property-based framework can remove operations and simplify values to find a smaller sequence that still reproduces the bug.

For example, a queue bug occurs only after:

~~~text
enqueue(A)
enqueue(B)
dequeue()
enqueue(C)
enqueue(D)
dequeue()
~~~

A minimal sequence is far easier to read and turn into a regression test than a long log. Once a bug is found, save the seed and operation sequence so it does not vanish on future runs.

## 14. Differential Testing and Reference Models

Differential testing runs the same operations on two implementations:

- The structure under test, potentially optimized and complex.
- A simple, trustworthy reference model.

Examples:

| Structure Under Test | Simple Reference Model |
|---|---|
| Dynamic array | Standard list |
| Stack | List with push/pop at the end |
| Circular queue | List with append/pop at the front |
| Hash table | Standard map |
| BST / AVL | Set or sorted list of keys |
| Heap | List with scan-based min extraction |
| Union-Find | Component labels recomputed via DFS/BFS on small graphs |
| Graph adjacency | Standard edge set |

The reference model may be slower, yet easy to verify. For small test-generated data, that cost is usually acceptable.

Never use the same code path or internal helpers of the structure under test to compute reference outcomes; if the same bug sits in both, comparison will miss it.

## 15. Metamorphic Testing

Sometimes the exact output for a large input is hard to know. Metamorphic testing checks relationships between outcomes of related runs.

Examples:

- If x was initially absent from a set, inserting x then deleting x must restore the original set.
- If a queue was initially empty, enqueuing a sequence then dequeuing all must return that exact sequence.
- In a unique-key BST, if a key was initially absent, inserting then deleting it must restore the key set.
- Repeatedly extracting min from a heap must yield a non-decreasing sequence.
- If an edge did not exist and parallel edges are disallowed, adding then removing that edge must restore the original edge set.
- Creating a snapshot then updating a new version must not alter query results on the old snapshot.
- Resizing a hash table must not alter the set of key-value pairs.

Relations must account for duplicates, ordering, and error policies. For instance, inserting/deleting a key in a multiset must restore its original multiplicity, not just membership.

## 16. Where Should Checkers Run?

Not every production update should run an O(n) checker. Choose checking intensity by environment:

| Environment | Appropriate Checking | Goal |
|---|---|---|
| Local development | Check before/after every mutation | Catch bugs right at the offending operation |
| Unit tests | Check every step in tests and compare with model | Cover edge cases |
| Property-based tests | Generate long sequences, check every step, shrink on failure | Uncover unpredictable operation interactions |
| Integration tests | Check invariants at module or transaction boundaries | Catch drift across components |
| Production debug builds | Sampling or threshold-based checking | Gather signals without slowing every request |
| Standard production | Monitor cheap metrics and run targeted periodic checks | Detect degradation while bounding overhead |

Cheap invariants can run in production after every operation, such as `size <= capacity`. Checkers scanning entire trees or hash tables usually belong in debug, tests, background jobs, or sampled checks.

Do not strip all checks in production. Input validation, array bounds, overflow checks, ownership checks, and guards against data corruption should stay according to system safety needs.

## 17. Cost of Invariant Checkers

Let n be the number of elements:

| Checker | Typical Cost | Notes |
|---|---:|---|
| Dynamic array: size/capacity | O(1) | Does not verify all contents |
| Dynamic array: all logical slots initialized | O(n) | Requires safe metadata to inspect |
| Linked list: node count and cycle detection | O(n) | Floyd's uses O(1) extra space |
| Doubly linked list: bidirectional check | O(n) | Verifies back links and head/tail |
| Circular queue: indices and size | O(1) | Full logical slot verification costs O(size) |
| Hash table: slot count and probe verification | O(capacity + n) | May require re-running lookups |
| BST: ordering and metadata | O(n) | Full tree traversal |
| Heap: parent-child relation | O(n) | Single scan over nodes |
| Union-Find: parent/rank and size | O(n log n) walking chains without compression; O(n) memoizing roots after cycle check | Can recompute components independently |
| Graph: check all edges | O(V + E) | Undirected graphs require symmetry checks |

Checkers can take O(n) extra memory if storing visited nodes or keys. Floyd's algorithm detects list cycles in O(1) extra space without immediately naming the first repeated node. Choose based on required diagnostics.

## 18. Checking Invariants in Concurrent Structures

A checker running concurrently with mutations can read fields at different points in time. For example, a writer updates `next` before updating `prev`; a checker reading between those steps sees a mismatch even though the writer has not finished.

Safe ways to check:

- Hold the same lock protecting the structure throughout validation.
- Validate an immutable snapshot.
- Pause mutations in a test harness to obtain a quiescent state.
- Use a version counter/seqlock: read version before and after; if a write is in progress or version changed, discard and retry under a safe protocol.

A version counter is only part of a protocol. In languages where data races are undefined behavior, concurrently reading non-atomic fields remains invalid. Use language-supported synchronization primitives.

With lock-free structures, a checker must never arbitrarily dereference nodes that could be reclaimed. Use hazard pointers, epochs, or lifetime-protection mechanisms just like a real reader.

## 19. Example Workflow: Checking a BST After Insert and Delete

Assume a BST stores unique keys and maintains `subtree_size` at each node. We maintain two components:

- `validate_bst(root)`: checks order, acyclicity, parent pointers if stored, and `subtree_size`.
- `reference_set`: standard set holding logical keys.

When calling the checker from the root, initialize `visited` as an empty set. If the BST does not store `subtree_size`, omit the corresponding metadata assertion.

In this example, `validate_bst(root)` is a wrapper; it invokes the recursive function from earlier with unbounded lower/upper limits and an empty `visited` set.

~~~text
insert_checked(tree, reference_set, key):
    assert validate_bst(tree.root)

    tree.insert(key)
    reference_set.add(key)

    assert validate_bst(tree.root)
    assert inorder(tree.root) == sorted(reference_set)
    assert tree.size == reference_set.size

delete_checked(tree, reference_set, key):
    assert validate_bst(tree.root)

    expected_found = key in reference_set
    result = tree.delete(key)

    if expected_found:
        reference_set.remove(key)

    assert result == expected_found
    assert validate_bst(tree.root)
    assert inorder(tree.root) == sorted(reference_set)
    assert tree.size == reference_set.size
~~~

If insert or delete performs rotations, invoke a local checker after each rotation in debug mode. A full-tree check after the operation remains necessary to verify global metadata and ordering.

For large trees, O(n) validation after every operation slows down tests. Use small trees in property tests, local checks in rotation unit tests, and periodic full-tree checks in integration tests.

## 20. Design Checklist Before Writing a Checker

For each structure, document:

1. What is the logical state being represented?
2. Which metadata fields are stored and which can be recomputed?
3. What conditions must hold in every steady state?
4. What conditions hold only after an operation completes?
5. What are the preconditions of each operation?
6. When an operation fails, is the state preserved?
7. Is there aliasing or node sharing across multiple structures or versions?
8. How independent can the checker be from the update code?
9. What are the time and space costs of the checker?
10. Does the checker run in debug, tests, production, or multiple environments at varying levels?

Write invariants as testable statements. "Balanced tree" is too vague; state exact maximum height difference, how height metadata is computed, and the duplicate rule.

## 21. Common Mistakes in Verification

### Checking Only the Final State

A bug can be masked by later operations or manifest many steps later. Check after every mutation in tests to pinpoint the first failing step.

### Checking Only Metadata

If `size` and `count` are both updated wrong in matching ways, they agree with each other while disagreeing with actual node count. Recompute from underlying data.

### Checking Locally While Ignoring Global Bounds

A BST node can satisfy its immediate parent yet violate an ancestor bound. Checkers must pass lower/upper bounds or verify inorder.

### Reusing Buggy Update Logic Inside the Checker

If validator and updater share a buggy index calculation, both approve a corrupted state. Use a reference model or independent computation.

### Ignoring Post-Exception State

An operation failing on invalid input or failed allocation may still leave orphaned nodes, wrong counts, or half-updated links. Verify failure-atomicity contracts.

### Observing a Structure While It Is Being Written

This yields false positives or causes data races. Use locks, snapshots, or safe versioning protocols.

### Ignoring Pointer Lifetimes

A checker traversing freed nodes can cause worse crashes than the bug it seeks. Protect memory reclamation before inspecting nodes.

### Putting Full Checkers on Hot Paths

An O(n) scan after every O(log n) insert turns test or production cost into O(n) per operation. Tier your checks and measure overhead.

## 22. Self-Check Exercises

### Exercise 1

A doubly linked list has `head`, `tail`, and `size`. List at least five invariants to check.

**Answer:** Empty iff `head`/`tail` are both null; non-empty has both non-null; `head.prev` is null; `tail.next` is null; `next.prev` and `prev.next` are symmetric; no cycles in a linear list; reachable node count equals `size`; last node traversed from `head` is `tail`.

### Exercise 2

A BST has node 10, right child 20, and 20's left child is 7. Why is checking parent-child pairs insufficient?

**Answer:** 7 is smaller than parent 20 yet lies in 10's right subtree, violating global bounds. The checker must pass ancestor lower/upper bounds or check that inorder increases under the duplicate rule.

### Exercise 3

In an open-addressing hash table, why must a tombstone not be treated like an `EMPTY` slot?

**Answer:** A key may lie past the tombstone along the probe sequence. If lookup stops at a tombstone as if it were `EMPTY`, that key becomes unreachable even though it is still in the table.

### Exercise 4

A circular queue has capacity 8, `head = 6`, `size = 4`. Which slots hold logical elements?

**Answer:** Positions `(6 + k) mod 8` for `k = 0, 1, 2, 3`, i.e., slots 6, 7, 0, 1 in FIFO order.

### Exercise 5

A heap satisfies parent <= child after insert. Does that alone prove insert produced the right state?

**Answer:** No. You must also check `size` increased properly, the new element was added once, no old elements were lost, and the post-operation structure represents the exact input multiset. On extract-min, verify the returned value is the prior minimum.

### Exercise 6

Why must an undirected-graph checker verify edges appear in both adjacency lists?

**Answer:** Adjacency lists typically store each edge u-v in both u and v. If present on only one side, the structure loses symmetry and traversals can return wrong results.

### Exercise 7

An insert operation throws an exception after linking a new node but before incrementing `size`. What should be checked?

**Answer:** Check invariants immediately after the error: does node count match `size`, are `head`/`tail` and links valid, did logical contents change? If the contract requires failure atomicity, state must match pre-operation state; otherwise, a valid contract state must be restored.

### Exercise 8

Why can running an O(n) checker after every operation be unsuitable in production?

**Answer:** Over m operations, cost can reach O(mn) if structure size is around n. Use cheap O(1) checks on hot paths, full checkers in tests/debug, or periodic/sampled checks.

## 23. Takeaways

Invariants describe conditions that must hold in every valid steady state. Every mutating operation must preserve invariants, satisfy postconditions, and follow an explicit failure policy. A good checker verifies from underlying data, catches broken links, cycles, missing/duplicate elements, and mismatched metadata; it stays independent enough from update logic to avoid repeating the same bug.

Check after every operation in debug and tests, combining invariant checkers with reference models, property-based testing, differential testing, and metamorphic testing. Define precise invariants for arrays, lists, stacks, queues, hash tables, trees, heaps, Union-Find, and graphs. For concurrent or persistent structures, inspect consistent snapshots and protect node lifetimes. Choose checking levels by O(1), O(n), or O(V + E) cost to catch bugs early while keeping runtime overhead appropriate.
