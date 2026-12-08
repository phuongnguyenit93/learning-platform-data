# Capstone Exercise: From Usage Requirements to Implementation and Invariant Proofs

A real data-structure problem rarely starts with "should I use a tree or a hash table?". It usually starts with usage requirements: fast lookup, retaining most-recent order, bounded memory, supporting updates, or answering queries within a time budget. The designer's job is translating those requirements into testable operations and constraints, selecting suitable structures, designing a representation, writing invariants, and proving each operation preserves them.

This lesson ties the entire workflow together. We analyze requirements, draft an API contract, select structures, design a representation, state invariants, implement an LRU cache, reason about correctness and complexity, and test against a reference model. End-of-lesson exercises ask you to apply the exact same workflow to schedulers, graphs, indices, and other small systems.

This lesson belongs to the **Verification and Practice** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, along with invariants, operations, and time/memory complexity for selecting suitable structures. This lesson focuses on a **capstone exercise from usage requirements to implementation and invariant proofs**, linking design choices to explainable, testable correctness.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Translate product descriptions into operations, bounds, and API contracts.
2. Distinguish functional requirements, non-functional requirements, and invariants.
3. Select data structures based on hot operations, scale, and ordering requirements.
4. Design representations combining multiple structures when one alone is insufficient.
5. Write invariants covering state and internal links.
6. Use pre/post-operation reasoning to prove invariants are preserved.
7. Analyze time and memory per operation.
8. Implement an LRU cache using a hash map and doubly linked list.
9. Perform differential testing against a simple reference model.
10. Design tests for edge cases, operation sequences, and failures.
11. Recognize trade-offs among simplicity, performance, memory, and extensibility.
12. Apply the workflow to schedulers, graph indices, and integrated problems.

## 2. Workflow for Solving a Data Structure Problem

A practical eight-step workflow:

```text
Usage requirements
      |
      v
Operations + constraints + contract
      |
      v
Choose ADT / structures
      |
      v
Design representation
      |
      v
Write invariants
      |
      v
Implement operations
      |
      v
Proof + complexity analysis
      |
      v
Testing + workload benchmarking + tuning
```

Never jump straight from description to code. Without identifying which operations need speed, the chosen structure may optimize the wrong metric. Without stating invariants, code may pass simple examples yet break after updates, deletions, or resizes.

## 3. Step 1 — Turn Requirements into Operations

Read the description and extract verbs the system must support. Example requirement:

> Build a cache holding at most C items. When full, evict the least recently accessed item. Lookups must be fast.

Translate into operations:

| Operation | Meaning |
|---|---|
| `get(key)` | Return value if present; accessed item becomes most recent |
| `put(key, value)` | Insert or update; written item becomes most recent |
| `evict` | When exceeding capacity, remove the least recently used item |
| `size()` | Return current item count |

"Recently" signals an ordering requirement. "Fast lookup" suggests O(1) average lookup. "At most C items" establishes a capacity invariant.

## 4. Step 2 — Document Constraints and Assumptions

Initial requirements often omit details. List clarifying questions:

- Can capacity be 0? Is negative capacity disallowed?
- Are keys unique?
- Does `put` on an existing key replace the value and refresh recency, or create a new record?
- What does `get` return on a missing key?
- Can values be `None`/`null`?
- Can capacity change after cache creation?
- Must the cache be thread-safe?
- Does recency update on successful `get`, `put`, or failed `get` as well?
- When operations arrive concurrently, what ordering is considered valid?

For this exercise, we choose this contract:

1. Capacity is a non-negative integer fixed at initialization.
2. Keys are unique; `put` on an existing key overwrites its value.
3. Both successful `get` and `put` move the key to the front of the recency list.
4. Failed `get` leaves state unchanged.
5. If capacity is 0, `put` stores nothing.
6. The cache is not thread-safe; multi-threaded synchronization is a separate extension.
7. `get` returns `(found, value)` to distinguish missing keys from `None` values.

Writing the contract prevents tests and implementation from assuming different behaviors.

## 5. Step 3 — Identify Workload and Cost Targets

Not every operation carries equal weight. For an LRU cache, typical targets are:

| Operation | Target |
|---|---|
| `get` | O(1) average |
| `put`/`update` | O(1) average |
| evict one item | O(1) |
| `size` | O(1) |
| Memory | O(C) |

A plain list makes key lookup or middle deletion O(C). A hash map without an ordering structure makes finding the oldest item O(C). Therefore, combine two structures.

## 6. Step 4 — Choose ADT and Representation

A hash map supplies `key → node` links for fast lookup. A doubly linked list maintains recency order:

- Front of list: most recently used/written item (MRU).
- Back of list: least recently used item (LRU).
- Each node holds `prev` and `next`, allowing O(1) removal from anywhere in the list.

Representation:

```text
Hash map:
key A ----+
key B ----+----> node
key C ----+

Doubly linked list:
MRU <-> node B <-> node A <-> node C <-> LRU

get(B):
MRU <-> node B <-> node A <-> node C <-> LRU
  (B stays at front)

get(C):
MRU <-> node C <-> node B <-> node A <-> LRU
```

Both structures hold two views of the same item set. The hash map locates nodes; the linked list maintains order and evicts the LRU item.

## 7. Step 5 — Write Invariants Before Implementing

An invariant is a statement that must hold in every observable state. For the LRU cache:

1. Number of data nodes in the list equals number of entries in the map.
2. Every key in the map points to exactly one node in the list.
3. Every data node in the list has exactly one matching entry in the map.
4. Bidirectional links are consistent: if `x.next = y`, then `y.prev = x`; if `x.prev = y`, then `y.next = x`.
5. Sentinel `head`/`tail` always exist; `head.next` and `tail.prev` point to valid boundaries.
6. The list contains no cycles aside from deliberate sentinel structure.
7. Entry count never exceeds `capacity`.
8. List order from front to back is MRU → LRU.

Invariants 1–3 ensure map and list represent the exact same key set. Invariants 4–6 ensure link integrity. Invariant 7 enforces capacity limits. Invariant 8 defines eviction policy.

## 8. Why Use Sentinel Nodes?

Representing ends with `null` forces extra branches in insert/delete for:

- Empty list.
- Inserting at head.
- Inserting at tail.
- Removing the sole node.
- Removing a middle node.

Sentinel `head` and `tail` are dummy nodes holding no user entries. All data nodes sit strictly between both sentinels:

```text
head <-> first <-> ... <-> last <-> tail
```

An empty list has:

```text
head.next = tail
tail.prev = head
```

Inserting and unlinking nodes share the exact same pointer-update rule, cutting down edge-case branches.

## 9. Step 6 — Implement Linked List Primitives

Before writing `get`/`put`, extract two internal operations:

- `unlink(node)`: detach a node from its current position.
- `insert_after_head(node)`: place a node at the MRU position.

Pseudocode:

```text
UNLINK(x):
    x.prev.next = x.next
    x.next.prev = x.prev

INSERT_AFTER_HEAD(x):
    x.prev = head
    x.next = head.next
    head.next.prev = x
    head.next = x
```

Each primitive updates a fixed number of pointers, hence O(1). `x` must already belong to the list before `unlink`; a new node must not belong to the list before `insert`.

## 10. Implementing the LRU Cache in Python

The code below uses sentinel nodes and a hash map. Internal methods never re-invoke public APIs, avoiding redundant recency updates.

```python
class _Node:
    __slots__ = ("key", "value", "prev", "next")

    def __init__(self, key=None, value=None):
        self.key = key
        self.value = value
        self.prev = None
        self.next = None


class LRUCache:
    """LRU cache: O(1) average get/put, not thread-safe."""

    def __init__(self, capacity):
        if not isinstance(capacity, int) or isinstance(capacity, bool):
            raise TypeError("capacity must be an integer")
        if capacity < 0:
            raise ValueError("capacity must be non-negative")

        self.capacity = capacity
        self.nodes = {}
        self.head = _Node()  # sentinel MRU side
        self.tail = _Node()  # sentinel LRU side
        self.head.next = self.tail
        self.tail.prev = self.head

    def _unlink(self, node):
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None

    def _insert_after_head(self, node):
        first = self.head.next
        node.prev = self.head
        node.next = first
        first.prev = node
        self.head.next = node

    def _mark_recent(self, node):
        self._unlink(node)
        self._insert_after_head(node)

    def get(self, key):
        node = self.nodes.get(key)
        if node is None:
            return False, None
        self._mark_recent(node)
        return True, node.value

    def put(self, key, value):
        if self.capacity == 0:
            return

        node = self.nodes.get(key)
        if node is not None:
            node.value = value
            self._mark_recent(node)
            return

        node = _Node(key, value)
        self.nodes[key] = node
        self._insert_after_head(node)

        if len(self.nodes) > self.capacity:
            lru = self.tail.prev
            self._unlink(lru)
            del self.nodes[lru.key]

    def size(self):
        return len(self.nodes)

    def keys_mru_to_lru(self):
        result = []
        node = self.head.next
        while node is not self.tail:
            result.append(node.key)
            node = node.next
        return result

    def check_invariants(self):
        assert self.head.prev is None
        assert self.tail.next is None
        assert self.head.next is not None
        assert self.tail.prev is not None

        seen = set()
        visited_nodes = set()
        node = self.head
        count = 0
        while node is not self.tail:
            assert id(node) not in visited_nodes
            visited_nodes.add(id(node))
            nxt = node.next
            assert nxt is not None
            assert nxt.prev is node
            if node is not self.head:
                assert node.key not in seen
                seen.add(node.key)
                assert self.nodes.get(node.key) is node
                count += 1
            node = nxt

        assert self.tail.prev.next is self.tail
        assert count == len(self.nodes)
        assert count <= self.capacity
        assert seen == set(self.nodes)
        return True
```

`get` returns `(False, None)` on miss and `(True, value)` on hit, keeping `None` as a valid value. `keys_mru_to_lru` is an observation helper for debugging/testing, not a required production API method.

## 11. Proving `unlink` Preserves Link Invariants

Suppose prior to `unlink(x)`, `x` sits between two nodes `p` and `q`:

\[
p.next=x,\quad x.prev=p,\quad x.next=q,\quad q.prev=x.
\]

The primitive executes:

\[
p.next\leftarrow q,\qquad q.prev\leftarrow p.
\]

After the update, the two neighboring nodes connect directly:

\[
p.next=q,\qquad q.prev=p.
\]

Thus bidirectional invariants hold across the remaining list. `x` is isolated by setting `prev`/`next` to `None`. The crucial precondition is that `x` is currently in the list and `p`/`q` are valid.

## 12. Proving `insert_after_head` Preserves Link Invariants

Let `f` be the current first node, i.e., `head.next = f`. When inserting `x`:

\[
x.prev=head,\quad x.next=f,
\]

\[
f.prev=x,\quad head.next=x.
\]

After the operation:

- `head.next` points to `x` and `x.prev` points to `head`.
- `x.next` points to `f` and `f.prev` points to `x`.
- Links beyond `f` stay unchanged.

Thus bidirectional link invariants hold. If the list is empty, `f` is `tail`; the exact same formula works without a special branch.

## 13. Proving `get` Preserves Invariants and Updates Recency

Consider two cases:

**Key missing.** Map is unchanged, list is unchanged. All invariants remain preserved.

**Node `x` found.** The map already points to `x`. We call `unlink(x)` then `insert_after_head(x)`. `x` remains unique, with no map entry added or removed. The node set stays identical, node count stays identical, and the map still points to `x`. Links are maintained by both primitives. `x` becomes the first node, so recency updates accurately.

Hence `get` preserves all invariants and moves the accessed key to MRU.

## 14. Proving `put` Preserves Invariants

Three cases exist:

**Capacity is 0.** `put` returns without altering map or list. Entry count remains 0 and does not exceed capacity.

**Key already exists.** The existing node is fetched from the map. Updating `value` leaves the node set unchanged; moving it to the front uses both primitives. The map still points to that node, preserving invariants.

**New key.** Create node, add map entry, insert node at front of list. Both views add the same key. If entry count exceeds capacity, fetch `tail.prev` (the LRU node), unlink it, and delete its exact key from the map. After eviction, map and list both lose one node, returning entry count to `capacity`.

Since every branch maintains map/list correspondence, capacity, and recency, `put` preserves invariants.

## 15. Correctness of Eviction

Invariant 8 states the list runs from MRU to LRU. Hence the node immediately before `tail` is always the LRU node:

\[
LRU=tail.prev.
\]

When the cache exceeds capacity, removing `tail.prev` evicts the exact least recently used item. If the list were empty, overflow could not occur since capacity is non-negative and inserting a node only happens when `capacity > 0`.

The crux is that every successful `get` and `put` moves the node to the front. Therefore list order matches the contract's access order.

## 16. Complexity Analysis of LRU

Let `C` be capacity and `n` be current item count, with `n ≤ C`:

| Operation | Cost Component | Complexity |
|---|---|---|
| Map lookup | Hash table average | O(1) average |
| `unlink(node)` | Fixed pointer updates | O(1) |
| `insert_after_head(node)` | Fixed pointer updates | O(1) |
| `get` | Lookup + move-to-front | O(1) average |
| `put` existing key | Lookup + update + move | O(1) average |
| `put` new key | Lookup + insert + possible evict | O(1) average |
| `size` | Read map entry count | O(1) |
| `keys_mru_to_lru` | Full list traversal | O(n) |

Space is O(C): each key has one map entry and one list node; two sentinels take O(1) space. Hash map complexity is average-case; extreme hash collisions can slow lookups.

## 17. Reference Model for LRU

Python's `OrderedDict` serves as an independent oracle:

- Pick one end as MRU under a fixed convention.
- Successful `get` moves the key to the MRU end.
- `put` existing key updates value and moves the key.
- `put` new key inserts it, then evicts the LRU key if over capacity.

In this example, `OrderedDict` runs from LRU to MRU:

```python
from collections import OrderedDict


class LRUModel:
    def __init__(self, capacity):
        self.capacity = capacity
        self.items = OrderedDict()  # LRU -> MRU

    def get(self, key):
        if key not in self.items:
            return False, None
        value = self.items.pop(key)
        self.items[key] = value
        return True, value

    def put(self, key, value):
        if self.capacity == 0:
            return
        if key in self.items:
            del self.items[key]
        self.items[key] = value
        if len(self.items) > self.capacity:
            self.items.popitem(last=False)

    def keys_mru_to_lru(self):
        return list(reversed(self.items.keys()))
```

An oracle can use a standard library structure distinct from a manual linked list. The goal is comparing behavior, without requiring identical internal representations.

## 18. Differential Tests for LRU

Run the same trace on implementation and model. After each step, compare results, MRU/LRU order, size, and invariants:

```python
def run_lru_trace(capacity, trace):
    actual = LRUCache(capacity)
    expected = LRUModel(capacity)

    for step, (operation, args) in enumerate(trace):
        if operation == "put":
            actual_result = actual.put(*args)
            expected_result = expected.put(*args)
        elif operation == "get":
            actual_result = actual.get(*args)
            expected_result = expected.get(*args)
        else:
            raise ValueError(f"unknown operation: {operation}")

        assert actual_result == expected_result, step
        assert actual.keys_mru_to_lru() == expected.keys_mru_to_lru(), step
        assert actual.size() == len(expected.items), step
        assert actual.check_invariants()


trace = [
    ("put", ("A", 1)),
    ("put", ("B", 2)),
    ("get", ("A",)),
    ("put", ("C", 3)),  # B evicted as LRU
    ("get", ("B",)),
    ("put", ("A", 10)),
    ("get", ("A",)),
]

run_lru_trace(capacity=2, trace=trace)
```

Good tests check not only `get` return values, but also recency order and invariants after every step. If the wrong item is evicted and never looked up afterward, checking return values alone misses the bug.

## 19. Generating Seeded Random Traces

After manual traces, generate longer sequences:

```python
import random


def make_lru_trace(seed, operation_count, key_count=8):
    rng = random.Random(seed)
    trace = []

    for _ in range(operation_count):
        key = f"k{rng.randrange(key_count)}"
        if rng.random() < 0.55:
            trace.append(("get", (key,)))
        else:
            value = rng.randrange(-100, 101)
            trace.append(("put", (key, value)))
    return trace


random_trace = make_lru_trace(
    seed=2026,
    operation_count=2_000,
)
run_lru_trace(capacity=5, trace=random_trace)
```

On failure, record the seed and trace. Fixed seeds ensure reproducibility. Run multiple seeds in CI, and convert any discovered bug into a permanent minimal regression test.

## 20. LRU Edge Cases

| Case | What to Verify |
|---|---|
| Capacity 0 | `put` stores nothing; `get` always misses |
| Capacity 1 | `put` new key evicts old key |
| `get` missing key | Order remains unchanged |
| `get` current LRU key | Key moves to MRU |
| `put` existing key | Value updates, no duplicate node created |
| `put` new key when full | Exact LRU key is evicted |
| Value is `None` | `get` distinguishes found from missing |
| Keys equal by equality | Map recognizes equal keys per contract |
| Repeated `get` on same key | Order stays valid, no duplicated nodes |
| Negative capacity | Constructor raises `ValueError` |

Test operation sequences as well. For instance, `put A`, `put B`, `get A`, `put C` must evict B; removing `get A` changes the eviction outcome.

## 21. From Requirements to Structures: Scheduler Problem

Requirement:

> A scheduler holds jobs with priorities. Each extraction returns the job with the smallest priority; on ties, earlier-added jobs run first. Jobs can be cancelled by ID.

Operations:

- `schedule(id, priority, payload)`
- `cancel(id)`
- `pop_next()`
- `peek_next()`
- `size()`

Analysis:

- A heap retrieves minimum priority in O(log n).
- An `ID → entry` map supports lookup/cancellation by ID in O(1) average.
- Sequence numbers break ties stably.
- If the heap lacks efficient arbitrary deletion, use lazy deletion: mark the entry cancelled in map/state and discard it when it surfaces at the heap root.

Representation:

```text
Min-heap entries:
(priority, sequence, job_id, payload)

Map:
job_id -> current entry / active marker

pop_next:
pop heap until encountering an active entry
```

Key invariants: every active job has exactly one current entry recognized by the map; heap property holds on `(priority, sequence)`; stale entries are never returned to callers.

## 22. Design-Level Proof for the Scheduler

With a min-heap ordered by `(priority, sequence)`:

1. The heap root holds the minimum tuple among entries currently in the heap.
2. Sequence numbers increase monotonically so equal-priority jobs order by insertion time.
3. The map/state indicates whether an entry is active or cancelled/superseded.
4. `pop_next` discards stale entries until hitting an active entry.
5. The remaining minimum active entry under the comparator is the next job to run.

When scheduling an already-existing ID, the contract must choose between updating or rejecting. If updating pushes a new entry, mark the old entry stale so the job cannot run twice.

The trade-off of lazy deletion is accumulating stale entries in the heap. Trigger compaction/rebuilding when the stale ratio exceeds a threshold so memory does not grow unboundedly.

## 23. From Requirements to Structures: Graph Routing Problem

Requirement:

> Find the fewest-edge path from source `s` to other vertices in an unweighted graph; support adding/removing edges and querying paths.

Selection:

- Adjacency list for neighbors.
- FIFO queue for BFS.
- Parent map/array to reconstruct paths.
- Visited set/array to avoid revisiting vertices.

BFS invariants:

- Every vertex enters the queue at most once.
- When vertex `v` is first marked visited, `parent[v]` is its predecessor on a shortest path.
- The queue contains vertices in non-decreasing order of distance from `s`.

BFS runs in O(V+E) over an adjacency list. If edges carry non-negative weights, BFS no longer minimizes total weight; consider Dijkstra with a min-heap.

## 24. From Requirements to Structures: Timestamped Event Index

Requirement:

> Store events by timestamp; support querying events in `[a, b)`, adding new events, and occasionally deleting by ID.

Options:

- Append-only log + sorted index if writes are mostly time-ordered and deletes are rare.
- B-tree/ordered map if flexible range queries and updates are needed.
- `ID → record` hash map for deletion/lookup by ID.
- Min-heap if only the oldest next event is needed.

No single structure optimizes every operation. Combine an ordered timestamp index with an ID hash map, upholding the invariant that both indices reflect the exact same live record set.

## 25. Designing Cross-Structure Invariants

When a problem combines multiple structures, invariants must specify relationships across them:

| System | Cross-Structure Invariant |
|---|---|
| LRU cache | Map and linked list hold the exact same set of keys/nodes |
| Scheduler | Active map and heap entries agree; stale entries are never emitted |
| Graph index | Every edge in an adjacency list has a symmetric entry if undirected |
| Event index | ID map and timestamp index reflect the exact same live records |
| Trie + map | Terminal nodes and keyword metadata match inserted keys |
| Heap + handle map | Handles point to accurate entry indices after every swap |

Clear invariants simplify choosing update ordering. When updating two structures, decide whether intermediate states can be observed; if not, use transactions, locks, or build-then-publish to avoid half-updated states.

## 26. Three-Part Operation Proof

A correctness argument typically has three parts:

1. **Precondition:** invariants hold prior to the operation and inputs satisfy the contract.
2. **Preservation:** each update step preserves invariants or restores them before returning.
3. **Postcondition:** returned results meet requirements and invariants still hold.

Example with BST insert:

- Precondition: tree satisfies the BST ordering invariant.
- Preservation: go left when key is smaller, right when larger; attach node at the right null spot; leave other subtrees untouched.
- Postcondition: inorder stays sorted, new key appears once, all old keys remain.

If the tree stores metadata like `subtree_size`, prove metadata updates along the entire return path to the root. Proving ordering alone is insufficient.

## 27. Loop Invariants for Algorithms

For loops, state what holds before each iteration and prove:

- **Initialization:** invariant holds prior to the first iteration.
- **Maintenance:** if true before an iteration, it remains true after that iteration.
- **Termination:** at loop exit, invariant plus termination condition imply the desired result.

Example binary search for `lower_bound`:

```text
Invariant:
every index < left has a[index] < target
every index >= right has a[index] >= target

Remaining search region is [left, right).

When left == right:
left is the first index with a[index] >= target.
```

Loop invariants turn algorithmic intuition into verifiable reasoning.

## 28. Analyzing Complexity from Representation

Do not state only ADT-level complexity. Derive bounds from the concrete representation:

| Representation | Lookup | Insert | Delete | Notes |
|---|---:|---:|---:|---|
| Unsorted array | O(n) | O(1) amortized at end | O(n) if search needed | Good for many appends, few lookups |
| Sorted array | O(log n) | O(n) | O(n) | Strong range scans |
| Hash table | O(1) average | O(1) average | O(1) average | Worst case depends on collisions |
| Balanced BST | O(log n) | O(log n) | O(log n) | Preserves order |
| Binary heap | O(1) peek | O(log n) | O(log n) pop root | Does not support efficient arbitrary key lookup |
| Linked list | O(n) | O(1) given node | O(1) given node | Cache locality is often poor |

Needing both key lookup and ordering may require two structures like LRU. Total cost is not "O(1) hash map" alone, but the sum of map + linked list steps and cross-structure invariants.

## 29. Error Handling and Operation-Level Atomicity

An operation can span multiple updates. For LRU `put` with a new key:

1. Create node.
2. Insert into map.
3. Insert into list.
4. If over capacity, unlink LRU.
5. Remove LRU from map.

If an exception occurs between steps 2 and 3, map and list fall out of sync. In real implementations, consider:

- Performing operations that can fail before mutating state.
- Preparing nodes/values first before committing.
- Using try/rollback when intermediate steps can throw.
- Keeping invariants valid at all observable points if shared.
- With locks, preventing readers from seeing intermediate states.

In our small Python example, we assume key `__hash__`/`__eq__` neither throw exceptions nor trigger reentrant callbacks. If an API accepts custom keys with complex `__hash__`/`__eq__`, define explicit exception guarantees.

## 30. Testing Requirements, Not Internal Details

Good tests verify public behavior:

- LRU evicts the oldest accessed key across `get`/`put` sequences.
- Scheduler returns lowest-priority job, breaking ties by insertion order.
- BFS returns fewest-edge distances.
- Event index returns exact records in `[a, b)`.

Invariant tests may read internal representation, yet API tests should avoid depending on field names or layout unless part of the contract. That lets you replace a linked list with another structure without rewriting behavioral tests.

## 31. Differential Testing and Property Testing

Combine three layers:

1. **Example-based:** manual examples covering key requirements.
2. **Differential:** identical operation traces on implementation and oracle.
3. **Property/invariant:** verifying relations hold after every operation.

For LRU:

- Oracle is `OrderedDict`.
- Property: `size <= capacity`.
- Property: every key in the map appears exactly once in the list.
- Property: `get` hit moves key to MRU.
- Property: `put` when full evicts LRU.

For scheduler:

- Oracle is a list sorted by `(priority, sequence)`.
- Property: `pop` never returns a cancelled job.
- Property: equal-priority jobs follow FIFO.

For graph:

- Oracle can use adjacency sets.
- Property: undirected edge `u-v` exists in both directions.
- Property: BFS distance of a newly visited neighbor is `distance[u] + 1`.

## 32. Property Testing Example for LRU

Verify invariants and the model after every operation:

```python
def test_lru_examples():
    trace = [
        ("put", ("A", 1)),
        ("put", ("B", 2)),
        ("get", ("A",)),
        ("put", ("C", 3)),
        ("get", ("B",)),
        ("get", ("A",)),
        ("put", ("A", None)),
        ("get", ("A",)),
    ]
    run_lru_trace(capacity=2, trace=trace)


def test_lru_capacity_edges():
    zero = LRUCache(0)
    zero.put("x", 1)
    assert zero.get("x") == (False, None)
    assert zero.size() == 0
    assert zero.check_invariants()

    one = LRUCache(1)
    one.put("a", 1)
    one.put("b", 2)
    assert one.get("a") == (False, None)
    assert one.get("b") == (True, 2)
    assert one.check_invariants()
```

Testing value `None` verifies `(found, value)` separates present keys from missing keys. Testing capacities 0 and 1 covers easily missed boundaries.

## 33. Deliberate Scope Simplifications

In a capstone exercise, scope can be bounded to focus on invariants:

- Thread safety omitted if concurrency is not requested.
- Persistence omitted if durability across restarts is not required.
- Dynamic resizing omitted if capacity is fixed.
- Generic comparators omitted if keys are integers.
- Distributed consistency omitted if data lives in one process.

However, document assumptions explicitly in the contract. Intentional simplification keeps solutions focused; implicit assumptions break when requirements evolve.

## 34. Capstone Exercise A — LRU Cache

**Problem:** Build a cache of capacity `C` supporting O(1) average `get`/`put`, evicting the least recently accessed key. Values may be `None`.

Deliverables:

1. List contracts for capacity, `get` miss, duplicate `put`, and recency.
2. Choose hash map + doubly linked list; explain each structure's role.
3. Write at least six invariants covering map, list, links, and capacity.
4. Implement `get`, `put`, `unlink`, and move-to-front.
5. Prove `get` and `put` preserve invariants.
6. Analyze average/worst-case lookup and memory.
7. Write differential tests against `OrderedDict`.
8. Test capacities 0/1, duplicate keys, `None` values, and eviction sequences.

**Hint:** Use sentinel `head`/`tail` to cut boundary branches. Never use a Python `list` for arbitrary key removal since that costs O(n).

## 35. Capstone Exercise B — Cancellable Scheduler

**Problem:** A scheduler returns the lowest-priority job first; on equal priority, earlier-added jobs run first. Support cancellation by job ID and priority updates.

Deliverables:

1. Define contract when scheduling an already-existing ID.
2. Choose min-heap, sequence numbers, and an `ID → state` map.
3. Write invariants for the heap property and active-job uniqueness.
4. Choose eager deletion or lazy deletion; state trade-offs.
5. Prove `pop_next` never returns stale/cancelled jobs.
6. Analyze O(log n) schedule/pop and O(1) average ID lookup.
7. Design an oracle using a list sorted by `(priority, sequence)`.
8. Test tied priorities, repeated cancels, priority updates, and a heap holding only stale entries.

**Hint:** With lazy deletion, map/state identifies live entries. When popping the heap, discard non-active entries. Rebuild periodically if stale entries grow excessive.

## 36. Capstone Exercise C — Shortest Path in Graphs

**Problem:** Given a graph with non-negative weights, support finding the lowest-cost path from source `s` to target `t`.

Deliverables:

1. Specify directed vs. undirected, and whether self-loops/parallel edges are allowed.
2. Choose adjacency list and min-heap.
3. Write invariants for distances and processed vertex state.
4. Describe relaxation and parent-update conditions.
5. Prove that upon popping the valid minimum-distance vertex, its distance is already optimal under non-negative weights.
6. Analyze O((V+E) log V) for binary heap + adjacency list (noting duplicate heap entries in the standard bound).
7. Use Bellman–Ford or Floyd–Warshall as an oracle on small graphs.
8. Test zero-weight edges, multiple equal-cost paths, unreachable vertices, and parallel edges.

**Hint:** BFS optimizes edge count only on unweighted graphs. For non-negative weights, use Dijkstra; for negative weights, use another algorithm and check for negative cycles.

## 37. Capstone Exercise D — Timestamped Event Index

**Problem:** Store events with unique IDs and timestamps. Support ID lookup, timestamp range queries, and event deletion.

Deliverables:

1. List operations and expected workload.
2. Choose `ID → record` hash map and `timestamp → IDs` ordered index.
3. Write the invariant that both indices reflect the exact same live events.
4. Specify handling of multiple events sharing a timestamp.
5. Prove insert/delete updates both indices consistently.
6. Analyze O(1) average ID lookup and O(log n + k) range query with an ordered tree.
7. Design an oracle using `dict` + sorted list.
8. Test duplicate timestamps, deleting missing IDs, empty ranges, and timestamp updates.

**Hint:** If a timestamp changes, remove the old entry from the ordered index before inserting the new one. Half-finished updates leave both indices out of sync.

## 38. Capstone Exercise E — Sliding-Window Counter

**Problem:** Track event counts within the last 60 seconds. Events arrive in non-decreasing timestamp order. Support adding events and querying count in O(1) amortized.

Deliverables:

1. Clarify whether timestamps can tie and handle monotonic clocks.
2. Choose a deque storing timestamps or a bucketed ring buffer.
3. Write the invariant that all retained timestamps fall inside the valid window.
4. On every add/query, evict expired timestamps from the front of the deque.
5. Prove every event is added once and evicted at most once.
6. Analyze O(1) amortized per operation and O(m) memory for `m` events inside the window.
7. Test tied timestamps, large time jumps, and queries with zero events.

**Hint:** If events can arrive out of order, a plain deque needs redesigning or timestamp-ordered storage.

## 39. Capstone Exercise F — Autocomplete with a Trie

**Problem:** Store a word set and return all words matching prefix `p`. Support insert and delete.

Deliverables:

1. Specify alphabet, case sensitivity, and Unicode normalization.
2. Choose a trie with `char → child` maps.
3. Write the invariant: root-to-terminal paths represent exactly the stored words.
4. Insert marks terminal; delete clears terminal and prunes nodes lacking children/terminal flags.
5. Prove delete never removes prefixes still belonging to other words.
6. Analyze O(|p|) lookup and O(|p| + output traversal) enumeration.
7. Use a word `set` as oracle.
8. Test words that are prefixes of other words, duplicate inserts, empty strings, and Unicode.

**Hint:** Never delete a node merely because it was the terminal of the deleted word; that node may still sit along another word's prefix.

## 40. Complete Solution Presentation Template

For each exercise, structure your write-up as:

1. **Requirements:** restate the problem concisely with operations.
2. **Contract:** input/output, errors, duplicates, ordering, and assumptions.
3. **Workload:** hot operations, data scale, and limits.
4. **Selection:** chosen ADT/structures and why alternatives fit less well.
5. **Representation:** fields/nodes/indices and their relationships.
6. **Invariants:** list assertions that must hold pre/post-operation.
7. **Algorithms:** pseudocode or code for every operation.
8. **Correctness:** preconditions, invariant preservation, postconditions.
9. **Complexity:** time and space in explicit variables.
10. **Tests:** examples, boundaries, differential, randomized, and regression tests.
11. **Trade-offs:** weaknesses and when to switch designs.

## 41. Common Mistakes in Capstone Solutions

| Mistake | Consequence | Fix |
|---|---|---|
| Picking structures before listing operations | Optimizes the wrong workload | Write an operation table first |
| Omitting duplicate/null/error contracts | Ambiguous API and broken tests | Lock semantics before coding |
| Forcing one structure for all operations | A critical operation becomes O(n) | Combine indices/structures when needed |
| Skipping invariants | Hard to catch corrupted state | List invariants before implementation |
| Proving only the happy path | Empty/full/delete bugs go unchecked | Partition cases per contract |
| Proving only ordering | Metadata or secondary indices drift | Prove every invariant |
| Forgetting intermediate states | Readers observe half-updated structures | Transactions, locks, or atomic publish |
| Writing O(1) without average/worst | Hides collisions or resizes | State assumptions and amortized bounds |
| Testing single operations in isolation | Misses interaction bugs | Use operation traces |
| Oracle shares the same algorithm | Both fail identically | Pick an independent model |
| Ignoring memory bounds | Snapshots/stale entries grow unboundedly | Define retention and cleanup policies |
| Omitting limitations | Callers misapply to wrong workloads | Document when the structure is unsuitable |

## 42. Pre-Submission Checklist

Verify:

1. **Requirements:** turned descriptions into concrete operations?
2. **Constraints:** stated scale, latency, memory, and concurrency?
3. **Contract:** defined duplicates, nulls, errors, and ordering?
4. **ADT:** do chosen structures satisfy hot operations?
5. **Representation:** does every field/node/index have a clear role?
6. **Invariants:** covered state and cross-structure relationships?
7. **Initialization:** does the empty state satisfy invariants?
8. **Mutation:** does every operation preserve invariants?
9. **Failure:** do failed operations leave valid state?
10. **Correctness:** provided precondition/preservation/postcondition reasoning?
11. **Complexity:** separated average, worst-case, and amortized?
12. **Space:** accounted for nodes, indices, metadata, and snapshots?
13. **Examples:** included representative traces?
14. **Boundary:** covered empty, singleton, full, duplicate, and missing cases?
15. **Oracle:** built an independent reference model?
16. **Random:** included seeds and reproducibility?
17. **Regression:** converted discovered bugs into fixed tests?
18. **Trade-offs:** stated when another structure is preferable?

## 43. Summary

**Solving a data structure problem well means progressing from usage requirements to contracts, representation, invariants, implementation, proofs, and testing.** Requirements determine operations; workloads dictate which costs to optimize; representation defines invariants; invariants guide implementation and correctness proofs.

The LRU cache shows why combining a hash map and doubly linked list works: one locates nodes, the other maintains recency. Schedulers combine a heap, map, and sequence numbers; graph routing combines adjacency lists, a queue or heap, and a parent map; event indices combine a hash map with an ordered index. Every combination introduces cross-structure invariants that must hold after every operation.

Present solutions with explicit contracts, concrete invariants, per-operation proofs, and trace-based tests. **When you can explain why state always stays valid and cross-verify behavior against an oracle, a design advances from working code to a trustworthy structure.**
