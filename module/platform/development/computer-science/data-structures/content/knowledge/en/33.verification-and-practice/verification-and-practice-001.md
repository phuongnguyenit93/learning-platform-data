# Writing Operation Specifications Before Implementing Data Structures

## 1. Why Write Specifications First?

A data structure may work correctly on a few examples yet still fail on edge cases: an empty stack, a full queue, duplicate keys in a hash map, deleting a node with two children in a BST, or resizing an array past capacity. If you start straight from code, the author often implicitly chooses semantics for these situations; callers and testers may interpret them differently.

An operation specification clarifies:

- What kinds of values the structure stores.
- Which states are considered valid.
- What inputs each operation accepts.
- What conditions must hold before the operation.
- What state must hold after the operation.
- Whether the operation mutates the structure.
- What state the structure retains when an error occurs.
- What time and space guarantees are promised.

A specification does not replace implementation. It establishes a contract usable for design, code review, testing, and comparing multiple implementations.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build a foundation across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity for selecting suitable structures. This lesson in the **Verification and Practice** chapter focuses on writing operation specifications before implementing a structure.

After this lesson, you will be able to:

1. Distinguish between ADT, interface, and implementation.
2. Write preconditions, postconditions, and invariants.
3. Define semantics for successful operations, failed operations, and no-ops.
4. Specify stacks, queues, dynamic arrays, hash maps, and BSTs.
5. Explicitly document complexity, memory, ownership, and concurrency assumptions.
6. Translate specifications into unit tests, property tests, and model-based tests.
7. Spot gaps in a vague contract before writing code.

## 2. Start from the ADT and Observable Behavior

An Abstract Data Type (ADT) describes a data type via its set of values and valid operations, without constraining internal storage.

For example, the Stack ADT provides:

- push(x): adds x to the top.
- pop(): retrieves and removes the top element.
- peek(): reads the top element without removing it.
- is_empty(): checks whether the stack is empty.

A stack can be implemented with a dynamic array or a linked list. Callers should depend only on the published semantics, not on internal nodes or capacity.

### 2.1. ADT, Interface, and Implementation

| Concept | Question Answered |
| --- | --- |
| ADT | What does the structure represent and which operations does it support? |
| Contract | Under what conditions can each operation be called and what outcome does it guarantee? |
| Interface/API | By what names, parameters, and return types do callers invoke operations? |
| Implementation | Are arrays, nodes, hash tables, or trees used internally? |

Specifications should describe observable behavior. For example, a caller can rely on `pop` returning the most recently added element not yet removed, regardless of whether the stack uses an array or a linked list.

## 3. Components of an Operation Specification

A sufficiently clear contract usually contains these items:

1. **Name and purpose:** what does the operation do?
2. **Input:** parameters, types, value domains.
3. **Precondition:** conditions the caller must ensure before calling.
4. **Postcondition:** what holds true if the operation succeeds?
5. **State transition:** how does the state change?
6. **Error semantics:** how are errors reported and what is the post-error state?
7. **Complexity:** time and space in terms of which variables?
8. **Side effects:** does it mutate inputs, write files, acquire locks, or invoke callbacks?
9. **Ownership/lifetime:** who owns returned data and may it be modified?
10. **Concurrency:** can multiple callers invoke it concurrently?

Not every operation needs ten verbose sections. However, every item affecting callers or correctness must be stated explicitly.

### 3.1. Hoare Notation

A contract can be expressed using a Hoare triple:

\[
\{P\}\ C\ \{Q\}
\]

Where P is the precondition, C is the command/operation, and Q is the postcondition. This notation emphasizes that if P holds and C terminates normally, then Q must hold.

To express the pre-operation state, use `old(S)`; the post-operation state is `new(S)`. For example, for `append(x)`:

\[
new(size)=old(size)+1
\]

\[
new(items[old(size)])=x
\]

And for every valid index i before the operation:

\[
new(items[i])=old(items[i]).
\]

This notation precisely describes which parts may change and which parts must remain unchanged.

## 4. Preconditions and Postconditions

A precondition is a condition that must hold before an operation runs. A postcondition is a condition that must hold after the operation completes successfully.

Example of division over real numbers:

\[
Pre: divisor\ne0
\]

\[
Post: result\times divisor=dividend
\]

For data structures, preconditions typically describe valid indices, non-empty structures, valid key types, or valid iterators.

### 4.1. Do Not Use Preconditions to Dodge Error Handling

If an API declares `pop` may only be called when the stack is non-empty, callers must check `is_empty()` beforehand. However, if the API actually permits calling it when empty and throws `EmptyError`, then the empty state is a specified case, not a precondition violation.

Choose a clear semantics:

- **Caller obligation:** the caller must ensure the condition beforehand.
- **Checked operation:** the structure detects and returns a specified error.
- **Total operation:** every input in the type domain yields a defined result, e.g., `try_pop()` returns Empty when empty.

Do not mix these models in the same API without explanation.

## 5. Data Structure Invariants

An invariant is a condition that must hold in every valid observable state. Every operation must preserve the invariant.

Examples:

- Dynamic array: 0 <= size <= capacity.
- Stack: valid elements reside in the region from bottom to top.
- Min-heap: every parent has a key no greater than its children.
- BST: every key in the left subtree is smaller than the node's key; every key in the right subtree is larger than the node's key according to the duplicate convention.
- Hash map: every entry resides in a bucket/slot reachable via hash and equality.

### 5.1. An Invariant Is Not an Arbitrary Implementation Detail

An invariant can refer to internal representation when needed for verification, yet the public contract should focus on what callers are allowed to rely upon.

For instance, callers can rely on `size()` returning the count of stored elements. Callers should not rely on internal capacity unless the API publishes capacity.

### 5.2. Invariants Must Hold at Operation Boundaries

An operation may temporarily break internal invariants while updating, provided that intermediate state cannot be observed by other threads or callbacks. When the operation finishes or returns an error, invariants must be restored.

If the structure is shared concurrently, clarify whether intermediate states can be observed by readers.

## 6. State Transitions and Reference Models

An operation can be described via pre- and post-states:

\[
S' = Op(S, input)
\]

Where S is the initial state and S' is the state after the operation.

Stack example:

~~~text
Before: [a, b]
push(c)
After:  [a, b, c]

Before: [a, b, c]
pop() -> c
After:  [a, b]
~~~

A simple reference model can use a Python list. It does not need to be optimal; the goal is expressing semantics independently of the implementation.

~~~python
class StackModel:
    def __init__(self):
        self.items = []

    def push(self, value):
        self.items.append(value)

    def try_pop(self):
        if not self.items:
            return False, None
        return True, self.items.pop()

    def try_peek(self):
        if not self.items:
            return False, None
        return True, self.items[-1]
~~~

The model uses a `(found, value)` tuple to distinguish an empty stack from an element whose value is `None`. This is a clearer contract than using `None` as both a sentinel and a valid value.

## 7. Specifying a Stack

Choose a Stack ADT with LIFO (Last In, First Out), allowing storage of any object, including `None`.

### 7.1. State and Invariants

- Logical state is the sequence `items`.
- `size = len(items)`.
- The element at the end of the sequence is `top`.
- `size >= 0`.
- Operations do not alter the relative order of remaining elements.

### 7.2. Contract

| Operation | Precondition | Postcondition |
| --- | --- | --- |
| push(x) | None | Adds x to top; size increases by 1 |
| pop() | Stack is non-empty | Returns old top; removes top; size decreases by 1 |
| peek() | Stack is non-empty | Returns top; state unchanged |
| try_pop() | None | If empty returns (False, None); if non-empty returns (True, x) and removes x |
| size() | None | Returns element count; state unchanged |
| is_empty() | None | Returns true when size equals 0 |

### 7.3. Choosing Error Semantics

Two valid APIs have different contracts:

- `pop()` throws `EmptyStackError` when empty.
- `try_pop()` returns a result distinguishing `Empty` and `Value(x)`.

Do not use `None` as an empty signal if `None` is a valid element.

### 7.4. Tests from the Contract

~~~python
stack = StackModel()
assert stack.try_peek() == (False, None)
assert stack.try_pop() == (False, None)

stack.push("a")
stack.push(None)

assert stack.try_peek() == (True, None)
assert stack.try_pop() == (True, None)
assert stack.try_pop() == (True, "a")
assert stack.try_pop() == (False, None)
~~~

This test distinguishes an empty stack from a top element with value `None`.

## 8. Specifying a Queue

The Queue ADT uses FIFO (First In, First Out): the element added earlier is removed earlier.

### 8.1. State and Invariants

Assume the reference model is a sequence Q:

- The first element is `front`.
- The last element is `back`.
- `Enqueue` adds at `back`.
- `Dequeue` retrieves and removes `front`.
- `size = len(Q)`.

### 8.2. Contract

| Operation | Precondition | Postcondition |
| --- | --- | --- |
| enqueue(x) | None | Q' = Q with x appended at the back |
| dequeue() | Q is non-empty | Returns Q[0], Q' drops the first element |
| peek() | Q is non-empty | Returns Q[0], Q unchanged |
| is_empty() | None | Returns true when Q is empty |
| size() | None | Returns element count |

If the queue has capacity C:

- 0 <= size <= C.
- Enqueue when full must be specified: block, reject, raise, or overwrite the oldest element.
- Do not let the implementation choose semantics silently without informing callers.

### 8.3. Reference Queue

~~~python
class QueueModel:
    def __init__(self):
        self.items = []

    def enqueue(self, value):
        self.items.append(value)

    def try_dequeue(self):
        if not self.items:
            return False, None
        return True, self.items.pop(0)

    def try_peek(self):
        if not self.items:
            return False, None
        return True, self.items[0]
~~~

The model uses a `(found, value)` tuple to distinguish an empty queue from a `None` element. `pop(0)` is O(n) in a Python list; the model prioritizes clarity, not performance. A real implementation can use a ring buffer or linked list.

## 9. Specifying a Dynamic Array

A dynamic array provides a sequence indexed from 0 to `size - 1` and automatically grows capacity when needed.

### 9.1. Invariants

- 0 <= size <= capacity.
- Only positions `[0, size)` hold valid logical elements.
- Positions `[size, capacity)` do not belong to the logical sequence.
- Element order is preserved across resizes.
- If capacity is 0, then size is also 0.

### 9.2. Contract

| Operation | Precondition | Postcondition |
| --- | --- | --- |
| get(i) | 0 <= i < size | Returns element at i; state unchanged |
| set(i, x) | 0 <= i < size | Element i becomes x; size unchanged |
| append(x) | None | x at end; size increases by 1 |
| insert(i, x) | 0 <= i <= size | Inserts x at i; subsequent elements shift right |
| remove(i) | 0 <= i < size | Returns old element; subsequent elements shift left |
| pop() | size > 0 | Returns last element and decreases size |

### 9.3. Complexity Contract

- `get(i)`: O(1).
- `set(i, x)`: O(1).
- `append(x)`: O(1) amortized; O(n) on resize.
- `insert(i, x)`: O(n − i) due to element shifting.
- `remove(i)`: O(n − i) due to element shifting.
- Space: O(capacity), where capacity may exceed size.

Do not state `append()` is O(1) worst-case if the implementation can resize and copy n elements.

## 10. Specifying a Hash Map

A hash map maps keys to values. The specification must clarify equality, duplicate keys, valid keys, and observable collision handling.

### 10.1. Recommended Semantics

- Each key has at most one active value.
- `put(k, v)` inserts a new entry or replaces the value of key k.
- `get(k)` returns the value if present, or NotFound.
- `remove(k)` removes the key if present and reports the outcome.
- Keys are compared according to the API-published equality.
- Keys must have stable hashes while stored.

### 10.2. Invariants

- Every key in the map has exactly one logical entry.
- Entries are findable via the key's hash/equality.
- `size` equals the number of distinct stored keys.
- Resize/rehash neither drops nor duplicates entries.
- If a key is mutable, fields affecting equality/hash must not be modified while the key is in the map.

### 10.3. Contract

| Operation | Precondition | Postcondition |
| --- | --- | --- |
| put(k, v) | k is hashable and hash/equality are stable | Map[k] = v; size increases by 1 only if k was absent |
| get(k) | k is valid | Returns Value(v) if present, else NotFound; map unchanged |
| contains(k) | k is valid | Returns true when key exists |
| remove(k) | k is valid | If present, removes and decreases size by 1; else no-op |
| clear() | None | Map is empty, size = 0 |

### 10.4. Complexity Contract

- `get`, `put`, `remove`: O(1) expected with well-distributed hashes.
- Worst-case can be O(n) under heavy key collisions or implementation degradation.
- Rehash can be O(n) during a single operation.
- Do not promise O(1) worst-case unless using a structure with matching guarantees.

## 11. Specifying a Binary Search Tree

A BST stores keys in order to support search, insert, delete, and traversal.

### 11.1. Duplicate Semantics Must Be Chosen

Several valid policies exist:

- Disallow duplicate keys; inserting an existing key is a no-op or updates the value.
- Each node stores one key and a multiplicity/count.
- Allow multiple nodes with the same key under a clearly specified left/right rule.

In this example we choose unique keys: inserting an existing key does not change the node count.

### 11.2. Invariants

For every node x:

- Every key in the left subtree is smaller than `x.key`.
- Every key in the right subtree is larger than `x.key`.
- No duplicate keys exist.
- Every node has at most one parent in the tree.
- An empty root represents a tree with zero elements.

### 11.3. Contract

| Operation | Precondition | Postcondition |
| --- | --- | --- |
| contains(k) | k is in the key domain | Returns true iff k exists; tree unchanged |
| insert(k) | k is valid | If absent, adds k; if present, no-op |
| delete(k) | k is valid | If present, deletes k; if absent, no-op |
| min() | Tree is non-empty | Returns smallest key; tree unchanged |
| inorder() | None | Returns keys in ascending order |

### 11.4. Complexity Contract

For height h:

- Search/insert/delete: O(h).
- Inorder traversal: O(n).
- Min: O(h).
- An unbalanced BST has worst-case h = O(n).
- A balanced BST maintains h = O(log n), at the cost of rotations/rebalancing.

Do not state BST search is always O(log n) without committing to a balancing invariant.

## 12. Specifying a Min-Heap and Priority Queue

A priority queue specifies that the element with the highest priority is extracted first. A min-heap is a common implementation when smaller keys mean higher priority.

### 12.1. Invariants

- The heap stores n elements in an array.
- For every index i > 0, `parent(i) = floor((i - 1) / 2)`.
- The key at parent is no greater than the keys at its children.
- The smallest element sits at the root when using a min-heap.

### 12.2. Contract

| Operation | Precondition | Postcondition |
| --- | --- | --- |
| push(x) | x has valid priority | Adds x and restores heap invariant |
| peek_min() | Heap is non-empty | Returns element with smallest priority; heap unchanged |
| pop_min() | Heap is non-empty | Returns and removes smallest element; heap invariant still holds |
| size() | None | Returns element count |

### 12.3. Complexity

- `peek_min()`: O(1).
- `push()`: O(log n).
- `pop_min()`: O(log n).
- Building a heap from n elements: O(n) via bottom-up heapify.
- Space: O(n).

If multiple elements share the same priority, the contract should define tie-breaking. If callers require FIFO within equal priority, the implementation must store a sequence number or equivalent mechanism.

## 13. Specifying a Graph

A graph has vertex set V and edge set E. The specification must choose directed/undirected, weighted/unweighted, and whether self-loops and parallel edges are allowed.

### 13.1. Example Contract for a Directed Simple Graph

Assume a directed, unweighted graph with no self-loops and no duplicate edges:

- `add_vertex(v)`: adds vertex if absent; if present, no-op.
- `add_edge(u, v)`: requires u and v to exist; adds edge `u -> v` if absent.
- `remove_edge(u, v)`: removes edge if present; if absent, no-op.
- `neighbors(u)`: returns the set or sequence of outgoing adjacent vertices from u.
- `has_edge(u, v)`: checks whether the edge exists.

### 13.2. Invariants

- Every edge has both source and destination in V.
- No self-loops if prohibited by contract.
- No duplicate edges if the graph is a simple graph.
- If using an adjacency list, every neighbor in a list must be a valid vertex.
- If the graph is undirected, edge u-v must appear consistently in both u's and v's adjacency lists.

### 13.3. Representation-Dependent Complexity

| Operation | Adjacency list | Adjacency matrix |
| --- | --- | --- |
| Space | O(V + E) | O(V²) |
| has_edge(u, v) | O(degree(u)) with list; O(1) expected with set | O(1) |
| neighbors(u) | O(degree(u)) | O(V) |
| Add edge | O(degree(u)) if checking duplicates in list; O(1) expected/amortized with set | O(1) |

Complexity specifications must state the representation or assumed conditions. You cannot assign a single complexity to the graph ADT if the implementation has not been decided.

## 14. Error Semantics and Failure Atomicity

An operation can fail due to invalid input, empty/full structure, out-of-memory, or I/O errors. The specification must state the post-error state.

### 14.1. Three Guarantee Levels

- **No guarantee:** post-error state is unspecified; use only if the API genuinely requires it and callers accept the risk.
- **Basic guarantee:** invariants still hold, though partial changes may have occurred.
- **Strong guarantee:** if the operation fails, logical state remains unchanged from before the operation.

Example of inserting into a dynamic array:

1. Allocate a new buffer.
2. Copy existing elements and insert the new element into the new buffer.
3. Swap the active pointer only after all steps succeed.

This achieves the strong guarantee provided allocation/copying causes no side effects outside the new buffer.

### 14.2. Exception Safety

If the API uses exceptions, document:

- Which exceptions may be thrown.
- Trigger conditions.
- Structure state after an exception.
- Which inputs/iterators remain valid.

Never leave callers guessing whether a throwing operation inserted half the data.

### 14.3. No-Op Is Also Semantics

If deleting a missing key is a no-op, the contract should state that size and contents remain unchanged. If inserting a duplicate updates the value, state that explicitly. A no-op does not forbid the implementation from allocating or updating metadata, but observable logical state must stay accurate.

## 15. Specifying Iterators and Invalidation

Iterators allow traversing a structure. Mutating operations can invalidate iterators.

For example, the contract should state:

- Does the iterator traverse in a defined order?
- Is mutating the structure during iteration allowed?
- Does insert invalidate iterators?
- Does resizing a dynamic array invalidate old iterators?
- What continuation rules apply when removing the current node?
- Is the iterator a snapshot or a live view?

### 15.1. Examples

| Structure | Mutations That Commonly Invalidate |
| --- | --- |
| Dynamic array | Resizing can invalidate all pointers/references to the old buffer |
| Linked list | Deleting a node can invalidate an iterator pointing to that exact node |
| Hash map | Rehashing can invalidate bucket-order iterators |
| B+-tree | Splits/merges can affect cursors without a stable protocol |
| Persistent tree | Iterators bound to a snapshot root remain stable while the root lives |

This is implementation-dependent behavior. The contract must state it explicitly rather than inferring it from the structure's name.

## 16. Ownership, Aliasing, and Lifetime

The specification must clarify who owns objects passed in or returned.

### 16.1. Copy or Keep a Reference?

When calling `put(key, value)`, a hash map can:

- Keep a reference to `value`.
- Shallow-copy `value`.
- Deep-copy `value`.
- Transfer ownership to the map under an ownership-aware API.

Each choice creates different semantics if the caller mutates `value` after `put`.

### 16.2. Aliasing

~~~python
value = {"tags": ["red"]}
mapping = {"item": value}

value["tags"].append("large")
assert mapping["item"]["tags"] == ["red", "large"]
~~~

The map sees the mutation because `value` is a shared mutable object. If the contract promises an independent snapshot, the implementation must copy or require immutable payloads.

### 16.3. Return Values

If `get()` returns an internal mutable reference, callers can modify data without going through `put()`. An API may:

- Return an immutable view.
- Return a copy.
- Return a mutable reference and explicitly document that callers may mutate it.
- Provide an update callback/transaction to control mutation.

### 16.4. Lifetime

Iterators, views, or references may depend on the container remaining alive. The contract must specify whether callers may retain references after remove, resize, or destruction.

## 17. Concurrency Contract

A data structure is not automatically thread-safe just because individual operations look simple.

Common semantic levels:

- **Not thread-safe:** callers synchronize all concurrent accesses themselves.
- **Thread-safe operations:** each individual operation is atomic per contract.
- **Linearizable:** each concurrent operation appears to occur at a single point in time between invocation and response.
- **Snapshot iteration:** iterators traverse a stable snapshot, unseen to changes made after snapshot creation.
- **Weakly consistent iteration:** iterators may observe some concurrent modifications under published rules.

### 17.1. Atomic Operations Are Not Transactions

Even if a map provides individually thread-safe `get()` and `put()`, the sequence:

~~~text
if get(key) is absent:
    put(key, value)
~~~

can still be executed concurrently by two threads that both observe `absent`. Atomic check-and-insert requires an API like `put_if_absent` or a transaction/lock wrapping the whole sequence.

### 17.2. Ordering Guarantees

If multiple threads enqueue concurrently, a queue must define what order is guaranteed. FIFO usually applies to the linearized enqueue order, not necessarily the order in which callers began invoking the function.

## 18. Complexity Must State Conditions Explicitly

A complexity contract should specify:

- Input variables: n elements, h height, V vertices, E edges, capacity C?
- Average, expected, amortized, or worst-case?
- Does it assume well-distributed hashes?
- Does it assume a balanced tree?
- Does it include resize/rehash/compaction?
- Does it include allocation and I/O?
- Is space auxiliary space or total memory?

### 18.1. Four Distinct Notations

| Notation | Meaning |
| --- | --- |
| O(1) worst-case | Every operation in the model is bounded by a constant |
| O(1) expected | Expectation under probabilistic assumptions |
| O(1) amortized | Average over an operation sequence; an individual operation can be expensive |
| O(1) average | Average over an assumed input distribution; distribution must be stated |

### 18.2. Examples

- Dynamic array append: O(1) amortized, O(n) worst-case on resize.
- Hash map lookup: O(1) expected with good hash; O(n) worst-case.
- BST lookup: O(h); O(log n) if balanced, O(n) if skewed.
- Heap push/pop: O(log n) worst-case for binary heap.

Never use the word "fast" in place of a complexity contract.

## 19. From Specification to Tests

A specification is useful when each clause translates into executable tests. One workflow:

1. List operations and success cases.
2. List edge cases: empty, full, size 1, duplicates, first/last index.
3. Check postconditions after each operation.
4. Check invariants after every state transition.
5. Check state invariance after read-only or no-op operations.
6. Check state after exceptions.
7. Verify complexity via separate benchmarks; never use unit tests to prove Big-O.

### 19.1. Table-Driven Unit Tests

For each operation, build a table:

| Input/State | Expected Result | Post-State |
| --- | --- | --- |
| pop on empty stack | Empty result or exception per API | Remains empty |
| push one element | Success | size = 1, top is that element |
| push None then pop | Returns Value(None) | Stack empty |
| enqueue A then B | Success | Front A, back B |
| dequeue empty queue | Empty result or exception | Remains empty |

### 19.2. Testing Invariants

Invariants should be checked after every operation in a test, not only at the end of a sequence. If an invariant breaks at step 10 and is accidentally repaired at step 20, an end-only check might miss the intermediate bug.

## 20. Property-Based Testing

Unit tests check chosen examples. Property-based testing generates many inputs or operation sequences to uncover unconsidered cases.

Example properties for a stack:

- After `push(x)`, size increases by exactly 1.
- If stack is non-empty, `pop` returns the most recently pushed element not yet popped.
- `peek` changes neither size nor order.
- Popping all elements returns the exact reverse of the push order.

Example properties for a dynamic array:

- `get(i)` returns the same value as a model list at i.
- After `append(x)`, size increases by 1 and the last element is x.
- After `insert(i, x)`, element x is at i and prior elements keep their order.
- After `remove(i)`, the result matches the model list after deleting i.

### 20.1. Example with Hypothesis

~~~python
from hypothesis import given, strategies as st


@given(st.lists(st.integers()))
def test_stack_lifo(values):
    stack = StackModel()
    for value in values:
        stack.push(value)

    popped = []
    while True:
        found, value = stack.try_pop()
        if not found:
            break
        popped.append(value)

    assert popped == list(reversed(values))
    assert stack.try_pop() == (False, None)
~~~

This property verifies LIFO across varied sequences, including empty lists. In a real project, implement an adapter or `StackModel` for the implementation under test.

### 20.2. Generating Operation Sequences

For stateful structures, generate sequences such as:

~~~text
push(4), push(7), peek(), pop(), push(2), pop(), pop()
~~~

After each operation, run the same operation on both the implementation and the reference model, then compare results and states. This approach is called model-based testing.

## 21. Differential Testing

Differential testing compares two independent implementations or the implementation under test against a simple model.

Examples:

- Custom dynamic array vs. Python list.
- Custom hash map vs. dict.
- BST vs. sorted set/list model.
- Custom priority queue vs. heapq.
- Graph adjacency structure vs. edge set.

The reference model is usually slower but easy to trust. You do not use the model in production; it acts as an oracle to verify semantics.

### 21.1. Beware of Shared Bugs Between Implementations

If both the implementation and the model share the same complex algorithm, they can fail identically. Models should be as independent and simple as possible.

## 22. Mutation Testing and Coverage

Mutation testing intentionally injects small faults into code to see if tests catch them:

- Changing `index < size` to `index <= size`.
- Flipping min-heap comparisons to max-heap.
- Omitting the size update on remove.
- Using the wrong condition in BST duplicate rules.
- Failing to rehash an entry when resizing a hash map.

If tests still pass, the contract or test suite may be too weak.

Coverage measures executed code, not proven correctness. 100% line coverage can still miss duplicate semantics, exception safety, or iterator invalidation.

## 23. Reviewing Specifications Before Coding

Review checklist:

- Do operation names accurately describe behavior?
- Are input and output types/domains explicit?
- Are duplicates and equality defined?
- Do empty/full/boundary cases have concrete semantics?
- Are preconditions and postconditions verifiable?
- Do invariants cover all valid states?
- Are no-ops described?
- Do exceptions guarantee post-error state?
- Does complexity specify expected/amortized/worst-case?
- Does space account for metadata/capacity?
- Are ownership, aliasing, and lifetime clear?
- Is iterator invalidation documented?
- Are concurrency semantics explicit?
- Does each clause have a corresponding test?

## 24. Mini Project: Specifying and Verifying a Bounded Queue

**Context:** A fixed-capacity queue used in a producer-consumer pipeline. The queue must not grow automatically; when full, enqueue must report failure without overwriting existing elements.

### 24.1. Contract

State:

- Buffer of capacity C > 0.
- `head` is the next read position.
- `tail` is the next write position.
- `size` lies in `[0, C]`.

Invariants:

- 0 <= size <= C.
- `head` and `tail` always lie in `[0, C)`.
- Queue is empty when `size = 0`.
- Queue is full when `size = C`.
- Logical elements are read in FIFO order, even across buffer wrap-around.

Operations:

| Operation | Precondition | Postcondition |
| --- | --- | --- |
| try_enqueue(x) | None | If size < C, adds x and returns true; if full, returns false and state unchanged |
| try_dequeue() | None | If empty returns (false, None); else returns (true, value) and decreases size |
| peek() | None | Returns found/value pair, state unchanged |
| size() | None | Returns current size |
| is_full() | None | Returns true iff size = C |

### 24.2. Complexity

- `try_enqueue`: O(1) worst-case.
- `try_dequeue`: O(1) worst-case.
- `peek`, `size`, `is_full`: O(1).
- Space: O(C).

### 24.3. Test Cases

1. Newly created queue has size 0 and is empty.
2. Dequeue when empty returns false and leaves state unchanged.
3. Enqueue C elements succeeds.
4. Enqueuing element C+1 returns false and does not overwrite.
5. Dequeue returns elements in exact FIFO order.
6. Enqueue after dequeue works across wrap-around.
7. `None` payloads remain distinguishable from an empty queue.
8. Run random sequences and compare with a `collections.deque` model.

### 24.4. Completion Criteria

The project is complete when the contract is reviewed, every invariant has tests, random sequences never diverge from the model, the queue never overwrites when full, and complexity matches the ring buffer implementation.

## 25. Practice Exercises and Hints

### Exercise 1 — ADT

What does an ADT describe?

**Hint:** The behavior and operations of a data type, independent of implementation.

### Exercise 2 — Precondition

What kind of condition is "index must lie in [0, size) when calling get(i)"?

**Hint:** Precondition.

### Exercise 3 — Postcondition

What kind of condition is "after append(x), size increases by one and the last element is x"?

**Hint:** Postcondition.

### Exercise 4 — Invariant

What is the condition `0 <= size <= capacity` of a dynamic array?

**Hint:** Invariant.

### Exercise 5 — Stack

Which principle does a stack use?

**Hint:** LIFO.

### Exercise 6 — Queue

Which principle does a queue use?

**Hint:** FIFO.

### Exercise 7 — Empty Semantics

Why can returning `None` when popping an empty stack be ambiguous?

**Hint:** `None` could be a valid stored element.

### Exercise 8 — Bounded Queue

Which behaviors must the contract specify when a queue is full?

**Hint:** Block, reject, raise, or overwrite.

### Exercise 9 — Dynamic Array

Why is `append` O(1) amortized yet potentially O(n) worst-case?

**Hint:** Resizing requires allocating and copying elements.

### Exercise 10 — Hash Map

Why can mutable keys break hash map invariants?

**Hint:** Changing hash/equality leaves the entry in the wrong bucket relative to lookup.

### Exercise 11 — BST

Without a balancing guarantee, what is worst-case search complexity?

**Hint:** O(n).

### Exercise 12 — Heap

In a binary min-heap, where is the smallest element located?

**Hint:** The root.

### Exercise 13 — Graph

What must a graph specification decide about self-loops and parallel edges?

**Hint:** Whether they are allowed or not.

### Exercise 14 — Exception Safety

What does the strong guarantee mean?

**Hint:** If the operation fails, logical state remains unchanged.

### Exercise 15 — Iterator

Why can resizing a dynamic array invalidate iterators?

**Hint:** The buffer may be reallocated at a different memory address.

### Exercise 16 — Ownership

If a map stores a reference to a mutable dictionary and the caller modifies that dictionary, what happens?

**Hint:** The map sees the change through the alias.

### Exercise 17 — Concurrency

Do individually thread-safe `get` and `put` operations make check-and-insert atomic?

**Hint:** No; an atomic operation or transaction wrapping the entire sequence is required.

### Exercise 18 — Complexity

Does O(1) amortized mean every individual operation is O(1)?

**Hint:** No; a single operation can take O(n).

### Exercise 19 — Property Testing

Which property verifies LIFO?

**Hint:** Popping all elements must return the reverse order of the push sequence.

### Exercise 20 — Model-Based Testing

Why should a reference model be simple and independent?

**Hint:** To reduce the chance that both the implementation and the oracle share the same bug.

## 26. Checklist and Summary

Before implementing a data structure, verify:

1. **ADT:** what are the public behavior and set of operations?
2. **Input/output:** are types and value domains clear?
3. **Precondition:** what must callers ensure?
4. **Postcondition:** what holds on success?
5. **Invariant:** what must every valid state satisfy?
6. **State transition:** how do operations change state?
7. **Boundary:** empty, full, zero, one, duplicates, and invalid indices?
8. **Errors:** exceptions/results and post-error state?
9. **No-op:** what do operations on missing/duplicate keys mean?
10. **Complexity:** expected, amortized, or worst-case?
11. **Space:** auxiliary, capacity, metadata, and retained objects?
12. **Ownership:** copy or share inputs/outputs?
13. **Lifetime:** when do references/iterators remain valid?
14. **Concurrency:** not thread-safe, atomic, or linearizable?
15. **Testing:** unit, property, differential, and model-based tests?
16. **Review:** does every clause have at least one verification check?

### Key Takeaways

- Writing contracts before coding exposes ambiguous semantics early.
- ADT describes behavior; implementation decides storage.
- Preconditions are obligations before the operation; postconditions are guarantees after the operation.
- Invariants must be preserved across every state transition.
- Empty/full, duplicate, no-op, and exception semantics must be published.
- Complexity must distinguish expected, amortized, and worst-case.
- Ownership, aliasing, iterator lifetime, and concurrency affect correctness.
- Reference models enable independent verification of implementations.
- Property-based and model-based testing uncover hard-to-predict operation sequences.
- High coverage does not replace contract verification.

**Conclusion:** Operation specifications form the contract between a data structure and its callers. Before choosing an array, linked list, hash map, heap, tree, or graph representation, define valid states, preconditions, postconditions, invariants, error semantics, and complexity. A clear contract allows multiple implementations to substitute for one another while keeping consistent behavior, and provides the foundation for unit tests, property-based testing, and systematic reviews. Writing specifications up front does not slow down implementation: it cuts down time spent guessing intent and fixing edge-case bugs.
