# Differential Testing Against a Simple Reference Model

When implementing a data structure from scratch, a hard question is how to be sure every operation is correct. A dynamic array may pass small examples yet fail on resize; a hash table may look up keys before collisions occur yet drop keys after deletion; a heap may return the right first element yet violate ordering after multiple pushes and pops. **Differential testing against a reference model** solves this by running the exact same operation sequence on two systems: the structure under test and a simple model with trustworthy behavior.

The reference model usually uses built-in structures or straightforward algorithms, even if slower. For example, testing a stack can use a Python list; a queue can use `deque`; a hash map can use `dict`; a priority queue can use a sorted list; a disjoint set can use a collection of sets. After each operation, we compare the observable results and logical states of both sides. If they differ, the operation sequence has exposed a bug.

This lesson belongs to the **Verification and Practice** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, along with invariants, operations, and time/space complexity for selecting suitable structures. This lesson focuses on **differential testing against a simple reference model**, covering oracles, operation traces, model-based testing, invariant checking, seeded random generation, failure shrinking, and method limitations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain differential testing and the role of a reference model/oracle.
2. Choose simple reference models for stacks, queues, maps, heaps, trees, and disjoint sets.
3. Specify operation contracts before writing tests.
4. Create a shared operation trace for both the implementation and the model.
5. Compare return values, exceptions, and post-operation states after every step.
6. Generate random operation sequences reproducible via seeds.
7. Combine differential testing with invariants and metamorphic testing.
8. Distinguish implementation bugs from semantic differences between two APIs.
9. Shrink operation traces to produce minimal failing test cases.
10. Design independent oracles to avoid repeating the same algorithmic bug.
11. Recognize limitations of random testing and reference models.
12. Organize regression tests so discovered bugs never return.

## 2. What Is a Reference Model?

A reference model is a simple implementation used to determine expected results. It acts as an **oracle**: given the same inputs and operation sequence, the oracle specifies correct behavior per the chosen contract.

For example, when testing a custom min-heap, the reference model can be a list kept sorted after every insertion. When extracting the minimum, the model pops the front element. This is slower than a heap, yet easy to read and verify.

```text
                Same operation trace
                         |
                +--------+--------+
                |                 |
                v                 v
        Implementation       Reference model
      (structure under test) (simple oracle)
                |                 |
                v                 v
        Result + state       Result + state
                |                 |
                +--------+--------+
                         |
                         v
                  Step-by-step compare
                    /         \
                 Equal       Different
                   |             |
                Continue     Record trace
```

A model does not need high performance. It needs:

- Semantics matching the contract of the structure under test.
- Enough simplicity to be trusted and easily reviewed.
- A representation independent of the main implementation.
- Observable state or outcomes suitable for comparison.

## 3. Implementation and Oracle Must Be Independent

If both sides use the same algorithm, helpers, or boundary logic, a design flaw can appear in both and tests will still pass.

Examples:

| Implementation Under Test | Simple Reference Model |
|---|---|
| Dynamic array managing capacity manually | Python list |
| Linked queue | `collections.deque` |
| Open-addressing hash table | `dict` |
| Binary heap | Always-sorted list |
| Binary search tree | Sorted list with binary search |
| Disjoint set / Union-Find | List of disjoint sets |
| Trie | Set of inserted strings |
| Graph adjacency structure | Set of vertex/edge pairs |

The oracle can use a completely different structure from the implementation. For instance, do not test a heap with a second heap using the same algorithm; using a sorted list is far more independent.

## 4. Start from the Operation Contract

Before writing an oracle, define the exact API and semantics. Identical operation names can follow different conventions:

- Does popping an empty stack raise an exception or return a sentinel?
- Does the queue allow `null`/`None` values?
- Does deleting a missing key from a map return `false`, `None`, or raise an exception?
- Does a heap allow duplicate elements?
- Does the comparator define a stable order when two elements tie?
- May an iterator continue after the structure is mutated?

You cannot conclude an implementation is buggy if the model and implementation follow different contracts. Write the contract first, then make both sides obey the same conventions.

## 5. Compare Three Outcome Layers

A thorough comparison should inspect:

1. **Return value:** the value or status returned by the operation.
2. **Exception:** did an invalid operation throw the expected error type?
3. **Observable state:** after the operation, do logical contents match?

Comparing return values alone is insufficient. For example, a hash table might return the right value for a newly inserted key while accidentally dropping another key due to a collision. Inspecting the entire key/value set after each step catches that early.

There is no need to compare raw internal bytes, capacity, or memory layout. Two structures can represent the same logical state in different ways.

## 6. Operation Traces

An operation trace is a sequence of operations represented as data. Example for a stack:

```text
[
  ("push", 4),
  ("push", 9),
  ("peek",),
  ("pop",),
  ("push", 2),
  ("pop",),
  ("pop",)
]
```

This trace runs on both the real stack and the list model. If they diverge at step 6, we know the bug occurs after a specific sequence rather than guessing from a final outcome.

Traces can be saved as JSON or text for replay. In randomized tests, always record the seed and full trace on failure.

## 7. Compare After Every Operation

Suppose both sides start empty. For each operation:

1. Invoke the operation on the implementation.
2. Invoke the corresponding operation on the oracle.
3. Normalize return values or exceptions.
4. Compare both outcomes.
5. Compare observable states.
6. Check the implementation's internal invariants.

Step-by-step comparison catches bugs close to where they occur. Comparing only after 10,000 operations means the state may have been corrupt long ago, obscuring the offending call.

## 8. Reference Model for a Stack

A stack follows LIFO: the last element pushed is popped first. A Python list serves as a model:

```python
class StackModel:
    def __init__(self):
        self.items = []

    def push(self, value):
        self.items.append(value)

    def pop(self):
        if not self.items:
            raise IndexError("pop from empty stack")
        return self.items.pop()

    def peek(self):
        if not self.items:
            raise IndexError("peek from empty stack")
        return self.items[-1]

    def snapshot(self):
        return tuple(reversed(self.items))
```

The model uses a list operating at the end. It does not simulate capacity, resizing, or node storage.

## 9. Reference Model for a Queue

A queue follows FIFO: the first element inserted is removed first. Use `deque` as an oracle:

```python
from collections import deque


class QueueModel:
    def __init__(self):
        self.items = deque()

    def enqueue(self, value):
        self.items.append(value)

    def dequeue(self):
        if not self.items:
            raise IndexError("dequeue from empty queue")
        return self.items.popleft()

    def front(self):
        if not self.items:
            raise IndexError("front from empty queue")
        return self.items[0]

    def snapshot(self):
        return tuple(self.items)
```

`deque` fits well because both ends have clear operations. If the implementation under test is a circular buffer or linked queue, two independent representations uncover wrap-around, `head`/`tail`, and empty-queue bugs.

## 10. Reference Model for a Map

A map associates keys with values. `dict` works as an oracle for a custom hash table:

```python
class MapModel:
    def __init__(self):
        self.data = {}

    def put(self, key, value):
        existed = key in self.data
        old_value = self.data.get(key)
        self.data[key] = value
        return existed, old_value

    def get(self, key):
        if key not in self.data:
            return False, None
        return True, self.data[key]

    def delete(self, key):
        if key not in self.data:
            return False
        del self.data[key]
        return True

    def snapshot(self):
        return dict(self.data)
```

This example defines `get` to return `(found, value)`, distinguishing a missing key from a key mapped to `None`. If the real API uses a sentinel or exception, adapters must normalize both sides to identical semantics.

## 11. Reference Model for a Min-Heap

A list kept in ascending order is a simple oracle for a min-heap:

```python
from bisect import insort


class MinHeapModel:
    def __init__(self):
        self.items = []

    def push(self, value):
        insort(self.items, value)

    def peek(self):
        if not self.items:
            raise IndexError("peek from empty heap")
        return self.items[0]

    def pop(self):
        if not self.items:
            raise IndexError("pop from empty heap")
        return self.items.pop(0)

    def snapshot(self):
        return tuple(self.items)
```

Inserting into a sorted list costs O(n), and popping from the front also costs O(n). That is acceptable in small-data tests. The goal is a readable oracle verifying whether the heap returns minimums in the right order.

## 12. Reference Model for a Search Tree

For a BST with distinct keys, a sorted list is a reference model:

- Insert: binary search for position, then insert into the list.
- Contains: binary search.
- Delete: find key and remove from the list.
- Minimum/maximum: read first/last element.
- Rank: `lower_bound` position.
- `Select(i)`: read element at index `i`.

A sorted list takes O(n) on insert/delete due to shifting, yet is far simpler than tree pointers, rotations, and metadata. When testing balanced BSTs, AVL, or Red-Black Trees, the oracle need not replicate balancing.

## 13. Reference Model for Disjoint Set Union

For Union-Find, a simple model is a list of disjoint sets:

```text
Initially:
{0} {1} {2} {3} {4}

union(0, 2):
{0, 2} {1} {3} {4}

union(1, 3):
{0, 2} {1, 3} {4}

union(2, 3):
{0, 1, 2, 3} {4}
```

The oracle locates the sets containing `u` and `v`; if distinct, it merges them. `find(u) == find(v)` in the implementation must correspond to `u` and `v` sitting in the same set in the oracle. This model is O(n) per operation but effortless to verify.

## 14. Adapters: Bridging Different APIs into One Harness

The implementation and oracle may differ in method names or return conventions. An adapter translates them to a shared test interface:

```text
Operation trace
      |
      v
  Test adapter
   /       \
  v         v
SUT API   Model API
  |         |
  +----+----+
       |
       v
  Normalize outcome
       |
       v
  Compare result/state
```

Adapters should only convert interfaces and outcome representations. Never re-implement the structure's algorithm inside an adapter, or the oracle loses independence.

## 15. Normalizing Return Values and Exceptions

An operation can return a value or throw an exception. Normalize outcomes into two forms:

- `("return", value)`
- `("raise", exception_type)`

When comparing exceptions, typically match only the exception type required by contract. Comparing exact message strings can tie tests tightly to runtime wording. If the API promises a specific error code, compare the error code.

For example, both stacks must raise `IndexError` when popping empty. If the implementation returns `None` while the oracle raises `IndexError`, that is a contract mismatch and the test must fail.

## 16. A General Differential Harness

A harness takes both objects, a trace, and two state observers:

```python
from copy import deepcopy


def capture(call):
    try:
        return ("return", call())
    except Exception as error:
        return ("raise", type(error))


def compare_trace(
    implementation,
    model,
    trace,
    observe_implementation,
    observe_model,
):
    for step, (method_name, args) in enumerate(trace):
        # Each side receives a copy so an argument-mutating operation
        # does not alter the input the other side is about to receive.
        actual_args = deepcopy(args)
        expected_args = deepcopy(args)
        actual = capture(
            lambda: getattr(implementation, method_name)(*actual_args)
        )
        expected = capture(
            lambda: getattr(model, method_name)(*expected_args)
        )

        if actual != expected:
            raise AssertionError(
                f"step {step}: {method_name}{args}; "
                f"actual={actual!r}, expected={expected!r}"
            )

        actual_state = observe_implementation(implementation)
        expected_state = observe_model(model)
        if actual_state != expected_state:
            raise AssertionError(
                f"state mismatch at step {step}: "
                f"operation={method_name}{args}; "
                f"actual={actual_state!r}, expected={expected_state!r}"
            )
```

`capture` enables comparing both returns and exceptions. If an operation throws, state is still observed afterward; this catches bugs where an operation fails after partially corrupting the structure.

In production tests, catch only contract-allowed exceptions. Avoid catching `BaseException`, which can swallow `KeyboardInterrupt` or `SystemExit`.

## 17. Running a Trace on a Stack

For the harness to work, the implementation needs matching operation names and an observer reading the stack top-to-bottom. Use a linked stack as the implementation and a Python list as the oracle so representations remain independent:

```python
class _StackNode:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedStack:
    def __init__(self):
        self._head = None
        self._size = 0

    def push(self, value):
        self._head = _StackNode(value, self._head)
        self._size += 1

    def pop(self):
        if self._head is None:
            raise IndexError("pop from empty stack")
        value = self._head.value
        self._head = self._head.next
        self._size -= 1
        return value

    def peek(self):
        if self._head is None:
            raise IndexError("peek from empty stack")
        return self._head.value

    def __iter__(self):
        node = self._head
        while node is not None:
            yield node.value
            node = node.next


def observe_stack(stack):
    return tuple(stack)


def observe_stack_model(model):
    return model.snapshot()


trace = [
    ("push", (4,)),
    ("push", (9,)),
    ("peek", ()),
    ("pop", ()),
    ("push", (2,)),
    ("pop", ()),
    ("pop", ()),
    ("pop", ()),  # both sides must raise IndexError and keep empty state
]

compare_trace(
    LinkedStack(),
    StackModel(),
    trace,
    observe_stack,
    observe_stack_model,
)
```

Traces can be hand-written or auto-generated. Use the same adapter across runs to ensure identical observation ordering. For mutable arguments that cannot be deep-copied, construct two independent inputs via a factory; never pass the same mutable object to both sides if an operation might modify it.

## 18. Generating Reproducible Random Traces

Random testing explores operation combinations hard to cover manually. Always use a fixed seed when running tests:

```python
import random


def make_stack_trace(seed, operation_count):
    rng = random.Random(seed)
    trace = []

    for _ in range(operation_count):
        if rng.random() < 0.6:
            trace.append(("push", (rng.randint(-20, 20),)))
        else:
            trace.append(("pop", ()))
    return trace


trace = make_stack_trace(seed=2026, operation_count=500)
```

Seeds reproduce the exact failing sequence. Never rely on global random state shared across tests, as test execution order could alter generated data.

## 19. Model-Based Testing: State-Aware Generation

Model-based testing uses the oracle's state to decide which operation to generate next. For instance:

- If stack is empty, push or test pop to verify the exception.
- If queue is non-empty, dequeue or check front.
- If map contains keys, update or delete an existing key.
- If heap is non-empty, pop; if empty, try pop to check contract.

Conditional generation produces meaningful valid sequences while still allowing intentional invalid edge calls. The oracle is the source of truth for current state; do not inspect internal implementation state to guide trace generation.

## 20. Covering Boundary States

Tests should include both common and boundary sequences:

| Structure | States to Test |
|---|---|
| Dynamic array | Empty, capacity 0/1, full, resize, shrink, insert head/tail |
| Linked list | Empty, single node, delete head/tail, delete sole node |
| Stack | Empty pop/peek, many pushes, pop down to empty |
| Queue/deque | Wrap-around, full, empty, interleaved enqueue/dequeue |
| Hash table | Collisions, tombstones, resize, duplicate keys, delete missing key |
| BST | Min/max key, leaf node, one child, two children |
| Heap | Duplicate elements, increase/decrease key, pop down to empty |
| Union-Find | Union same component, repeated union, unconnected elements |
| Trie | Empty string, prefixes, duplicate strings, boundary characters |

Random testing may miss resizing at exact capacities or deliberate collisions. Combine hand-crafted boundary traces with random traces.

## 21. Checking Invariants Alongside the Oracle

The oracle answers "does the result match the model?". Invariants answer "is the internal structure still valid?". Both checks complement each other.

Examples:

- Dynamic array: `0 <= size <= capacity`; all logical elements reside in valid bounds.
- Linked list: counted nodes equal `size`; `tail.next` is null.
- Stack: `size` matches element count; pop order is LIFO.
- Circular queue: `head`/`tail`/`size` are consistent and uninitialized slots are never read.
- Hash table: every live key is reachable via its probe sequence.
- BST: inorder traversal strictly increases when keys are unique.
- Heap: parent <= child in a min-heap.
- Union-Find: `find(u) == find(v)` iff the oracle places them in the same group.

A structure can answer a few queries right yet already violate an invariant that surfaces only later. Checking invariants after every step catches bugs early.

## 22. Comparing Order and Contents Per Semantics

Not every structure guarantees traversal order:

- For an unordered map, compare key/value mappings, not iteration order.
- For a set, compare sets of elements, not order.
- For an ordered map or BST, compare order if the API promises it.
- For a heap, do not compare the internal array directly; compare min/pop sequence or heap property.
- For an unordered adjacency graph, compare edge sets; if edge order matters, compare lists.

Over-strict comparisons create false failures; overly loose checks miss bugs. Pick observations matching the public contract.

## 23. Duplicates and Equality

Structures handle duplicates differently:

- Sets discard duplicates.
- Multisets preserve occurrence counts.
- Maps overwrite values for existing keys.
- Priority queues typically permit multiple elements with equal priority.
- BSTs may reject duplicates, count multiplicity, or place duplicates on one side.

The oracle must use matching semantics. If a heap permits duplicates, the sorted-list model must retain every occurrence. If a map overwrites keys, the oracle must not add a second entry for the same key.

For custom objects, distinguish equality from identity. If the API uses value equality, the oracle compares by equality; if the API tracks nodes by identity, tests must check identity where appropriate.

## 24. Metamorphic Testing

Sometimes exact output for a large input is hard to compute, yet relationships across multiple runs must hold. Those are **metamorphic relations**.

Examples:

- Pushing x then immediately popping must return x with no intervening operations.
- Enqueuing x then immediately dequeuing must return x if the queue was empty beforehand.
- Calling `union(u, v)` twice yields the same partition as calling it once.
- Inserting an existing key into a set twice does not increase size on the second insert.
- Sorting an already sorted sequence leaves it unchanged.
- Popping an entire heap yields a non-decreasing sequence.
- Reversing twice restores the original order.

Metamorphic tests do not replace oracles; they add an independent angle, especially helpful when an oracle is hard to construct.

## 25. Shrinking Traces on Failure

A random trace may span thousands of operations. Upon finding a mismatch, the goal is finding the shortest sequence still reproducing the bug:

1. Save the seed, trace, and first diverging step.
2. Try removing a chunk of operations.
3. Re-run from a fresh state; if the error persists, keep the shorter trace.
4. Repeat with smaller chunks.
5. Simplify input values, e.g., large numbers to 0, 1, or -1.
6. Retain the minimal trace and add it as a fixed regression test.

This process is called shrinking or delta debugging. Property-testing frameworks often shrink command lists and values automatically. In a custom harness, you can drop slices iteratively and retest.

## 26. Example: Collision Bug in a Hash Table

Suppose an open-addressing hash table deletes via tombstones. A short trace:

```text
put(A, 10)
put(B, 20)      # A and B collide
delete(A)
get(B)
```

The right outcome for `get(B)` is still 20. If the implementation halts probing immediately upon hitting a deleted slot, it reports B missing. The `dict` oracle keeps B, so differential testing catches the bug.

This shows a bug invisible in simple insert/get checks; it requires collision, then deletion, then lookup.

## 27. Example: Wrap-Around Bug in a Circular Queue

A circular queue typically uses a buffer of size C with indices wrapping back to zero at the end:

\[
next(i)=(i+1)\bmod C.
\]

Traces should force `head`/`tail` past the buffer end:

```text
enqueue(A)
enqueue(B)
enqueue(C)
dequeue()       # takes A
enqueue(D)      # writes at start of buffer
dequeue()       # B
dequeue()       # C
dequeue()       # D
```

A buggy implementation might overwrite an unpopped element or miscompute `size` when `head == tail`. A `deque` oracle supplies the exact FIFO order for comparison.

## 28. Example: Heap and Multiset Verification

For a heap, checking only the next popped element is insufficient. Verify:

- All pushed-but-unpopped elements remain present.
- No extra or missing elements exist.
- Consecutive pops produce non-decreasing order.
- Peek does not mutate the heap.

Compare multisets using `Counter` or a sorted list. Do not compare a heap's raw internal array directly against a sorted list, as their layouts differ.

## 29. Checking a Search Tree via Multiple Observations

For a BST, comparing with a sorted list checks results of:

- `contains(key)`
- `insert(key)`
- `delete(key)`
- `minimum`/`maximum`
- `rank(key)`
- `select(index)`
- `range(low, high)`

Additionally, verify invariants via inorder traversal. If the API tracks subtree sizes, verify metadata by recounting nodes bottom-up. A tree with valid order yet stale metadata can return wrong `rank`/`select` results.

## 30. Checking a Graph with a Simple Edge Model

A graph can be modeled as a set of edges:

```python
class GraphModel:
    def __init__(self, directed=False):
        self.directed = directed
        self.edges = set()

    def add_edge(self, source, target):
        self.edges.add((source, target))
        if not self.directed:
            self.edges.add((target, source))

    def has_edge(self, source, target):
        return (source, target) in self.edges

    def remove_edge(self, source, target):
        self.edges.discard((source, target))
        if not self.directed:
            self.edges.discard((target, source))

    def snapshot(self):
        return set(self.edges)
```

This model fits simple unweighted graphs without parallel edges. If the graph supports multigraphs, self-loops, edge IDs, or weights, extend the oracle to preserve those semantics fully.

## 31. Testing Failing Operations and State Preservation

A failed operation must usually leave state unchanged:

- Popping an empty stack does not make size negative.
- Deleting a missing key does not affect other keys.
- Inserting invalid data leaves no half-built nodes behind.
- Out-of-bounds indices do not shift elements.
- Unioning an invalid vertex obeys the contract without merging unrelated components.

In the harness, after comparing exceptions, keep comparing state. This catches "throws an exception after partially mutating state" bugs.

## 32. Testing Snapshots, Iterators, and Versions

Some structures return iterators or snapshots. Contracts must specify:

- Is the iterator fail-fast when the structure mutates?
- Does the iterator have snapshot semantics or live-read semantics?
- Do old snapshots stay intact after updates?
- May an iterator be used after node deletion or resource close?

A reference model can retain a copy of state at snapshot creation time. Then mutate both implementation and model; the old snapshot iterator must still yield identical contents if snapshot semantics are required.

Never compare using an invalidated iterator. First clarify post-mutation iterator behavior per API documentation.

## 33. Oracle Complexity

Oracles are typically slower than target implementations:

| Structure | Target Implementation | Simple Oracle |
|---|---|---|
| Stack | O(1) push/pop | List append/pop O(1) amortized |
| Circular queue | O(1) enqueue/dequeue | Deque O(1) at both ends |
| Hash table | O(1) average | Dict O(1) average |
| Heap | O(log n) push/pop | Sorted list O(n) |
| Balanced BST | O(log n) lookup/update | Sorted list insert/delete O(n) |
| Union-Find | Near O(1) amortized | Group scan O(n) |

This is fine if tests use small and medium sizes. Never use slow oracles to benchmark performance. Separate correctness testing from performance testing.

## 34. Limitations and Risks of Differential Testing

Differential testing is powerful but does not prove total correctness:

- Oracles can also contain bugs.
- Both sides might misread the contract identically.
- Random generators can miss rare states.
- Adapters can normalize incorrectly and mask discrepancies.
- State comparisons may overlook an unobservable invariant.
- Passing on small inputs proves neither complexity bounds nor memory safety.
- Sequential tests do not prove thread safety.

Mitigate risks using independent oracles, reviewed fixed examples, invariants, metamorphic relations, fuzzing, boundary tests, and separate stress tests.

## 35. Organizing Regression Tests

Whenever a bug is discovered:

1. Shrink the trace to a minimal case.
2. Name the test after the violated invariant.
3. Record fixed inputs/seeds.
4. Keep the test fast and independent.
5. Never delete the test after fixing the bug.

Example test names:

```text
test_hash_table_lookup_survives_tombstone_before_collision
test_circular_queue_wraparound_preserves_fifo
test_heap_pop_returns_all_duplicates
test_bst_delete_two_children_preserves_rank
test_union_same_component_is_idempotent
```

A strong regression suite documents historical system bugs rather than merely listing method names.

## 36. Common Pitfalls When Writing Oracles

| Mistake | Consequence | Right Approach |
|---|---|---|
| Oracle uses same algorithm as SUT | Both can share the same bug | Use an independent representation |
| Compare only final outcome | Hard to locate failing step | Compare after every operation |
| Unspecified empty/error semantics | False failures or missed bugs | Write contract first |
| Compare unguaranteed iteration order | False failures | Compare per set/map semantics |
| Ignore duplicates | Wrong size or occurrence counts | Pick set/multiset/map per contract |
| Skip state check after exception | Misses partial mutations | Compare state even when operations fail |
| Unseeded randomness | Non-reproducible failures | Log seed and trace |
| Unshrunk long traces | Hard debugging | Delta debugging/shrinking |
| Overly heavy oracle | Slow tests | Keep test data small, oracle direct |
| Random tests only | Misses rare boundaries | Add targeted boundary tests |
| Using correctness tests for timing | Misleading performance conclusions | Separate benchmarks |
| Concluding thread-safety from sequential tests | Misses data races | Dedicated stress/concurrency tests |

## 37. Practice Exercises

**Exercise 1 — Choosing an Oracle.** Which structure makes a good oracle for a circular queue?

**Hint:** `collections.deque`.

**Exercise 2 — Choosing an Oracle.** Which simple structure checks a min-heap?

**Hint:** A sorted list, inserting via `bisect.insort` and popping from the front.

**Exercise 3 — Contract.** Why agree on pop behavior on an empty stack before comparing?

**Hint:** If one returns a sentinel and the other throws an exception, their semantics differ; a shared contract is required.

**Exercise 4 — Trace.** Craft a short trace exposing a tombstone bug in an open-addressing hash table.

**Hint:** Insert two colliding keys, delete the first, look up the second.

**Exercise 5 — State.** Why compare state after every operation instead of only at the end?

**Hint:** A bug may occur early yet only corrupt return values on later operations.

**Exercise 6 — Random Seed.** How does a fixed seed help?

**Hint:** Reproduces the exact operation sequence that triggered the failure.

**Exercise 7 — Invariant.** State the min-heap invariant.

**Hint:** Each parent node is no greater than its child nodes.

**Exercise 8 — Duplicates.** Why must a heap oracle retain duplicate elements?

**Hint:** Priority queues typically allow the same value to appear multiple times.

**Exercise 9 — Shrinking.** A 1,000-operation trace fails a test. What is the first step to find a smaller case?

**Hint:** Try removing chunks of operations and re-running to see if the failure persists.

**Exercise 10 — Metamorphic.** What relation must hold if `push(x)` is immediately followed by `pop()` with no intervening operations?

**Hint:** `pop()` must return `x`.

**Exercise 11 — Limitations.** Why does sequential differential testing not prove thread safety?

**Hint:** It creates no thread interleavings and checks no data races.

**Exercise 12 — Regression.** Once a queue wrap-around bug is found, what should be saved?

**Hint:** The minimal trace as a fixed test to prevent the bug from returning.

## 38. Differential Testing Checklist

Before finalizing a test suite, verify:

1. **Contract:** are operation and error semantics clear?
2. **Oracle:** is the model simple and independent?
3. **Adapter:** does API translation preserve semantics?
4. **Trace:** does the exact same operation sequence run on both sides?
5. **Outcome:** are both return values and exceptions compared?
6. **State:** is observable state compared after each step?
7. **Invariant:** are implementation-specific invariants checked?
8. **Boundary:** are empty, singleton, duplicate, full, and resize cases covered?
9. **Random:** are seeds and traces reproducible?
10. **Model-based:** are operations generated based on oracle state?
11. **Metamorphic:** are independent relations checked?
12. **Shrinking:** is there a way to minimize failing traces?
13. **Regression:** have past bugs become fixed tests?
14. **Semantics:** do ordering, equality, and duplicates match the contract?
15. **Performance:** are correctness tests separated from benchmarks?
16. **Concurrency:** are dedicated stress tests present if used multi-threaded?
17. **Reproducibility:** are seed, input, version, and first failing step logged?
18. **Oracle review:** are there independent tests verifying the oracle itself?

## 39. Summary

**Differential testing against a reference model verifies a data structure by running the same operation trace on the implementation and a simple, independent oracle.** A stack can be tested against a list, a queue against `deque`, a map against `dict`, a heap against a sorted list, a BST against a sorted list, and Union-Find against a list of disjoint sets. After each operation, compare outcomes, exceptions, and logical states, while checking the structure's own invariants.

Seeded random traces explore unpredictable sequences and reproduce bugs. Model-based testing generates operations guided by oracle state; metamorphic testing adds independent relations; shrinking condenses long traces into minimal regression cases. Oracles must remain simple and independent, yet obey the exact API contract.

Differential testing does not replace reviews, proofs, benchmarks, or concurrency stress tests. It excels at finding multi-operation interaction bugs—such as collision followed by deletion, wrap-around, resizing, or metadata updates—that isolated examples routinely miss. **A trustworthy reference model turns expected behavior into something automatically comparable at every step.**
