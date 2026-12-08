# Priority Queue Abstract Data Type and Priority Keys

A job-processing system often does not want to take the request that arrived first; it wants to process **the most important request or the one that needs to be handled soonest**. A CPU scheduler may prioritize processes with high priority levels, a routing system may pick the event with the nearest timestamp, and a shortest-path algorithm needs to repeatedly extract the vertex with the smallest tentative distance. The appropriate data structure for these scenarios is a **Priority Queue**.

The key point is that a priority queue is defined by **abstract behavior**: inserting an element together with a priority key, inspecting the element with the highest priority according to a chosen rule, and extracting that element. It does not mandate using a heap. **A heap is a common implementation** because it balances the costs of inserting and extracting the highest-priority element well.

This lesson belongs to the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while studying invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on **the Priority Queue ADT, priority keys, and ordering contracts**, forming the foundation for understanding heaps in subsequent lessons.

## 1. Learning Objectives

After this lesson, you can:

1. Define the **Priority Queue ADT** and distinguish it from FIFO queues and LIFO stacks.
2. Explain the role of the **priority key** and distinguish the priority key from the element's payload/data.
3. Distinguish between a **min-priority queue** and a **max-priority queue**.
4. Describe the `insert`, `peek`, and `extract` operations as well as extended operations such as `update_priority`, `remove`, or `meld`.
5. Determine how to handle **elements with equal priority**, including a FIFO stability policy.
6. State the requirements for a comparator and explain why priority keys should not mutate silently while an element is in the queue.
7. Compare implementations using unsorted arrays/lists, sorted arrays/lists, heaps, and balanced search trees.
8. Choose an appropriate structure based on the ratio of inserts, peeks, extracts, key updates, and memory requirements.
9. Recognize applications such as scheduling, event simulation, pathfinding, and top-k processing.

## 2. How Do FIFO Queues, LIFO Stacks, and Priority Queues Differ?

All three structures store a collection of elements, but they select the next element according to different rules:

| Structure | Extraction Rule | Example |
|---|---|---|
| **FIFO Queue** | First-in, first-out | Customers arriving at a counter first are served first |
| **LIFO Stack** | Last-in, first-out | Function calls or undo operations |
| **Priority Queue** | Element whose priority key ranks first by comparator | Urgent jobs are processed first |

For example, suppose three tasks are inserted in order:

```text
Insertion time:       1          2          3
Task:                 A          B          C
Priority:             5          1          3

If a smaller number means higher priority:

FIFO Queue:          A → B → C
LIFO Stack:          C → B → A
Min-Priority Queue:  B → C → A
```

A Priority Queue does not simply care which task arrived first. It cares about each element's **priority key**. The order between two elements with the same key depends on the tie-breaking policy specified by the API.

## 3. Priority Queue Is an ADT

An **Abstract Data Type (ADT)** describes the data and the operations users are permitted to perform without prescribing internal storage.

A Priority Queue is often described as a collection of entries:

```text
Entry = (priority_key, payload)

PriorityQueue:
    insert(priority_key, payload)
    peek()
    extract()
    is_empty()
    size()
```

Where:

- `priority_key`: the key used to compare priority order.
- `payload`: the data to be processed, which may be a task, graph vertex, event, object, or record.

The ADT guarantees that `peek` and `extract` return the leading entry according to the **defined priority rule**. The ADT does not require entries to reside in an array, linked list, heap, or tree.

### Basic Contract

A minimal contract might state:

1. `insert(p, item)` adds a new entry to the queue.
2. `peek()` returns the highest-priority entry without removing it.
3. `extract()` returns and removes the highest-priority entry.
4. If multiple entries share the same priority, their relative order is handled by the tie-breaking policy.
5. `is_empty()` reports whether any entries exist; `size()` returns the current entry count.

If the queue is empty, `peek`/`extract` may raise an exception, return `None`/a sentinel, or use an `Optional` result type. This is an API decision; callers must know the contract clearly.

## 4. Priority Key and Payload Are Two Different Concepts

The **priority key** determines whether an entry comes before or after another. The **payload** is the data the application wants to retrieve when the entry is selected.

For example, in a support ticketing system:

```text
priority_key = 1
payload = {
    ticket_id: "HD-204",
    customer: "Lan",
    issue: "Cannot log in"
}
```

If the convention is that smaller numbers mean higher priority, the ticket with key `1` is processed first. The customer details, ticket ID, and issue description do not need to participate in the comparison.

A payload may be a complex structure that does not support comparison operators. That is not a problem if the queue compares only priority keys. **Do not accidentally compare payloads when two priority keys are equal**, unless the API intentionally designates the payload as a secondary criterion.

### Additional Examples

| Application | Priority key | Payload |
|---|---|---|
| Task scheduling | Urgency level | Task object |
| Event simulation | Occurrence timestamp | Event to process |
| Dijkstra | Tentative distance | Graph vertex |
| Ticket system | Support priority level | Ticket contents |
| Top-k | Ranking score | Product or record |

A priority key can be a number, timestamp, multi-component tuple, or an object with a comparator. It does not have to be a simple integer.

## 5. Min-Priority Queue and Max-Priority Queue

There are two common conventions:

- **Min-Priority Queue:** the element with the smallest key is extracted first.
- **Max-Priority Queue:** the element with the largest key is extracted first.

Example:

```text
Entries:
    (priority=8, payload=A)
    (priority=2, payload=B)
    (priority=5, payload=C)

Min-PQ:
    extract() → B (2)
    next C (5), then A (8)

Max-PQ:
    extract() → A (8)
    next C (5), then B (2)
```

The phrase "high priority" does not automatically mean a larger number. In one application, level `1` may be the most urgent; in another, a score of `100` may be best. Therefore, specify the **comparison direction** right in the contract.

### Defining via a Comparator

We can define a comparison function `higher(a, b)`:

- Min-PQ: `a` has higher priority than `b` if `a.priority < b.priority`.
- Max-PQ: `a` has higher priority than `b` if `a.priority > b.priority`.

When using a general comparator, the algorithm should not assume keys are numeric. It only needs to know how to determine which entry comes first.

## 6. Core Operations

### 6.1. Insert / offer

Add an entry:

```text
insert(priority_key, payload)
```

Each insert creates a **new entry**. Two entries may carry the same payload or the same priority key; if the API allows it, they remain two separate insertions.

### 6.2. Peek / find-min / find-max

Inspect the highest-priority entry **without removing** it:

```text
entry = peek()
// The queue does not change.
```

In a min-PQ, this operation is often called `find_min`; in a max-PQ, `find_max`. `peek` is a neutral name.

### 6.3. Extract / remove-top

Retrieve and remove the highest-priority entry:

```text
entry = extract()
// The entry is no longer in the queue.
```

After extraction, the next entry becomes the element that `peek` will return.

### 6.4. Size and is_empty

- `size()` returns the current number of entries.
- `is_empty()` returns `true` when there are no entries.

These are state-management operations and do not determine priority order.

## 7. Extended Operations

Not every Priority Queue supports the following operations. They appear when an application needs to update or manage already-inserted entries.

| Operation | Meaning |
|---|---|
| `update_priority(handle, new_key)` | Change the priority key of an existing entry |
| `decrease_key(handle, new_key)` | Decrease the key in a min-PQ, usually making the entry higher priority |
| `increase_key(handle, new_key)` | Increase the key in a min-PQ, usually making the entry lower priority |
| `remove(handle)` | Remove a specific entry, not necessarily the top one |
| `contains(handle)` | Check whether an entry is still in the queue |
| `meld(other)` | Merge two priority queues into one |

The names `decrease_key`/`increase_key` describe changing the key's value, not increasing/decreasing importance in everyday speech. In a max-PQ, decreasing a number can make an element **lower priority**. Always interpret them according to the comparator.

### What Is a Handle?

If multiple entries share the same payload or priority key, passing only the payload to `update_priority` may fail to identify which entry to update. A **handle** is an identifier referencing the exact inserted entry.

A handle may be a unique ID generated by the queue, a pointer/iterator to a node in the backing structure, or an index in a position array if the structure maintains an index mapping.

The contract must specify whether a handle remains valid after `extract`, `remove`, or `meld`. An expired handle should never be used.

## 8. Priority Keys Can Be Tuples

In practice, a single criterion is often insufficient. A tuple can be used as a priority key:

```text
(deadline, -business_value, insertion_sequence)
```

Under ascending lexicographical order, the system will:

1. Prioritize earlier deadlines.
2. If deadlines match, prioritize higher business value because the value is negated.
3. If still tied, the entry inserted earlier comes first.

Example:

| Priority key | Payload | Position in min-PQ |
|---|---|---|
| `(10:00, -90, 4)` | Task A | First |
| `(10:00, -90, 7)` | Task B | After A |
| `(10:05, -100, 1)` | Task C | After the 10:00 tasks |

Tuples turn multiple criteria into a single key, but the component order must match the business policy.

Not every tuple is suitable: if one component cannot be compared with the corresponding component of another entry, the comparator can fail. The payload should not be placed in the tuple just to "fill fields."

## 9. Elements with Equal Priority

A Priority Queue typically allows multiple entries with **equal priority keys**. The question then is: which entry is extracted first?

There are three common policies:

1. **Arbitrary / unspecified order:** any entry in the equal-priority group may be extracted first.
2. **FIFO stable:** the entry inserted first is extracted first within the equal-priority group.
3. **Secondary criterion tie-break:** for example, deadline, ID, or another business ordering.

### Stable Priority Queue

To guarantee FIFO order within an equal-priority group, an increasing sequence number `sequence` can be attached:

```text
effective_key = (priority_key, sequence)
```

In a min-PQ, tuples are compared in ascending order:

- A smaller priority key comes first.
- If priorities are equal, a smaller sequence (added earlier) comes first.

Example:

```text
insert(2, A)  → (2, 0, A)
insert(1, B)  → (1, 1, B)
insert(2, C)  → (2, 2, C)

extract order: B, A, C
```

**Stability is not automatic** merely because a structure is called a Priority Queue or heap. If the application needs FIFO ordering on ties, that must be included in the contract and implemented explicitly as a tie-break.

### When Updating Priority, Does the Sequence Change?

This is also an API decision:

- **Keep the original sequence:** the entry retains its earlier arrival position in the new priority group.
- **Assign a new sequence:** changing priority is treated as re-entering the group at the time of update.

The two approaches yield different results. Choose one and document it clearly in the contract.

## 10. Comparators Must Produce a Consistent Order

A Priority Queue relies on being able to compare priority keys. The comparator must be consistent and especially avoid contradictory relationships.

For standard ascending order:

- If `a < b` and `b < c`, then `a < c` (transitivity).
- A key should never be both less than itself and not less than itself in contradictory ways.
- If two keys are considered equivalent, the comparator must treat them consistently relative to other keys.

An inconsistent comparator can prevent a heap or tree from maintaining its ordering invariant. The results of `peek`/`extract` then become unreliable.

### Dangerous Example: NaN

With IEEE 754 floating-point numbers, `NaN` has no standard ordering:

```python
nan = float("nan")
print(nan < 1.0)   # False
print(nan > 1.0)   # False
print(nan == 1.0)  # False
```

If a priority key can be `NaN`, its placement must be explicitly defined (first, last, or rejected). Do not let a default comparator process it unchecked.

## 11. Do Not Silently Mutate Keys While an Entry Is in the Queue

Suppose a min-PQ contains:

```text
          2
        /   \
       5     7
```

If the element with key `7` is modified directly to `1` without notifying the queue, the internal structure may still assume `2` is the smallest element. `peek` then returns the wrong result.

Rule:

- Priority keys should be immutable while the entry resides in the queue, or
- Every change must go through `update_priority`/`decrease_key`/`increase_key` so the structure restores its position.

This is the **ordering invariant** of a Priority Queue. Changing a key without updating the structure can break the invariant even when no element is added or removed.

If a key is computed from external state (e.g., battery level, remaining time, risk score), store a snapshot or use a controlled update mechanism.

## 12. Priority Queue Does Not Decide Priority Policy Itself

The ADT only orders according to the keys provided. It does not inherently know which task is important in the real world.

Example ticketing system:

- Priority key `1`: system-wide outage.
- Priority key `2`: user cannot log in.
- Priority key `3`: routine information request.

The application must decide how to assign keys. If assigned poorly, the Priority Queue still operates correctly per the comparator, but the business outcome will not match expectations.

### Starvation

If high-priority tasks arrive continuously, low-priority tasks may wait very long or never be processed. This is a **scheduling policy** issue, not an ordering bug in the Priority Queue.

Ways to mitigate starvation include aging (increasing priority over waiting time), quota sharing or round-robin across groups, using deadline/age as a secondary criterion, or capping consecutive high-priority tasks.

If aging changes the priority keys of entries already in the queue, the structure must be updated or keys designed so ordering is recomputed in a controlled manner.

## 13. Implementation with an Unsorted Array or List

Entries can be stored in insertion order without maintaining priority order internally.

| Operation | Complexity |
|---|---:|
| Insert | Amortized `O(1)` if appending |
| Peek | `O(n)` |
| Extract | `O(n)` to find the extremum, plus `O(1)` to remove using swap-with-last |

Advantages:

- Simple to implement.
- Fast entry insertion.
- Suits workloads with heavy insertions and rare extractions of the highest-priority element.

Disadvantages:

- Every peek/extract must scan to find the min/max.
- Unsuitable when repeatedly extracting the highest-priority element.

This is still a valid Priority Queue: the ADT cares about observable behavior, not whether internal data is always sorted.

## 14. Implementation with a Sorted Array or List

If entries are kept in priority order, the first or last element is always the one to retrieve.

| Operation | Typical Complexity |
|---|---:|
| Insert | `O(n)` to locate/insert and shift elements |
| Peek | `O(1)` |
| Extract | `O(1)` if taking from the appropriate end |

Advantages:

- Very fast peek and extract.
- Easy to inspect sorted state.

Disadvantages:

- Insert must shift many elements in a dynamic array or search/insert into a list.
- If insertions are frequent, cost can be high.

A linked list can insert after finding the position, yet finding the position is still `O(n)`; if the insertion position is already known, linking a new node is `O(1)`.

## 15. Implementation with a Binary Heap

A **binary heap** is a structure commonly used to implement a Priority Queue. For a min-heap:

- Each node has at most two children.
- A parent's key is no greater than its children's keys.
- The root holds the element with the smallest key.
- The tree has the shape of a **complete binary tree**: levels are full from top to bottom, and the last level is filled from left to right.

Example:

```text
             2
           /   \
          5     7
         / \   /
        9   8  10

Level-order array:
    [2, 5, 7, 9, 8, 10]
```

A heap does not keep the entire array sorted. It only guarantees that **each parent's key precedes or equals its children's keys in heap order**. In a min-heap, parent keys are at most child keys; in a max-heap, parent keys are at least child keys. Thus the root is an extremum, while other elements can occupy many valid positions.

### Typical Binary Heap Costs

| Operation | Cost |
|---|---:|
| Peek | `O(1)` |
| Insert | `O(log n)` |
| Extract min/max | `O(log n)` |
| Build heap from `n` entries | `O(n)` |
| Arbitrary payload search | `O(n)` |
| Update priority with handle/index | `O(log n)` |

A binary heap balances insert and extract well; hence it is the popular default choice for a general-purpose Priority Queue.

## 16. Implementation with a Balanced Search Tree

An AVL tree or Red–Black tree can store entries by a composite key `(priority, tie_breaker)`.

Then:

- Finding the leftmost/rightmost extremum: `O(log n)` in a balanced tree.
- Insert: `O(log n)`.
- Remove extremum: `O(log n)`.
- Update priority: delete the old entry and insert the new entry, typically `O(log n)`.
- Find/remove a specific entry: `O(log n)` if a unique identifying key exists.

Advantages:

- Supports total ordering, range queries, or in-order traversal.
- Can find successor/neighbor elements.
- Can support additional key-based operations where a binary heap is suboptimal.

Disadvantages:

- More pointers and metadata.
- Implementation constant factors are typically larger than an array-based heap.
- If only peeking/extracting extrema is needed, a tree can be more complex than necessary.

## 17. Comparison of Implementations

Assume `n` is the number of entries and ignore key comparison cost:

| Implementation | Insert | Peek extremum | Extract extremum | Update key | Notes |
|---|---:|---:|---:|---:|---|
| Unsorted array | Amortized `O(1)` | `O(n)` | `O(n)` | `O(n)` if searching for entry | Simple, fast append |
| Sorted array | `O(n)` | `O(1)` | `O(1)` | `O(n)` | Fast top reads |
| Binary heap | `O(log n)` | `O(1)` | `O(log n)` | `O(log n)` with handle | Well balanced |
| Balanced BST | `O(log n)` | `O(log n)` or `O(1)` if caching min/max | `O(log n)` | `O(log n)` | Supports full ordering |
| Bucket queue | Can be `O(1)` or depend on key range | Depends on bucket scan | Depends | Depends | Suits integer keys in a small range |

There is no single best structure for every workload. If the application inserts and extracts heavily, a binary heap is usually sensible. If inserts dominate overwhelmingly, an unsorted array can be simple and fast. If range queries are needed, a balanced tree may be worthwhile.

## 18. Priority Queue Example in Python

Python has the `heapq` module, which provides operations on a **min-heap**. The following example uses tuples `(priority, sequence, task)` to:

- Prioritize smaller numbers.
- Preserve FIFO order when two tasks have the same priority.
- Avoid requiring task objects to be comparable with one another, because `sequence` is unique.

```python
import heapq
import itertools


class StableMinPriorityQueue:
    def __init__(self):
        self._heap = []
        self._sequence = itertools.count()

    def insert(self, priority, payload):
        entry = (priority, next(self._sequence), payload)
        heapq.heappush(self._heap, entry)

    def peek(self):
        if not self._heap:
            raise IndexError("Priority Queue is empty")
        priority, sequence, payload = self._heap[0]
        return priority, payload

    def extract(self):
        if not self._heap:
            raise IndexError("Priority Queue is empty")
        priority, sequence, payload = heapq.heappop(self._heap)
        return priority, payload

    def is_empty(self):
        return not self._heap

    def size(self):
        return len(self._heap)


pq = StableMinPriorityQueue()
pq.insert(5, {"task": "A"})
pq.insert(1, {"task": "B"})
pq.insert(1, {"task": "C"})

print(pq.peek())     # (1, {"task": "B"})
print(pq.extract())  # (1, {"task": "B"})
print(pq.extract())  # (1, {"task": "C"})
print(pq.extract())  # (5, {"task": "A"})
```

### Why Does the Tuple Have a Sequence?

If only `(priority, payload)` were stored, when two priorities are equal, `heapq` would attempt to compare the payloads. If the payload is a dictionary or an object without comparison support, the program can raise `TypeError`. Adding a unique `sequence` stops comparison at the second element while establishing FIFO order for equal priorities.

This example is a **stable min-PQ**. It does not implement `update_priority` or `remove(handle)`; if those operations are needed, a handle mapping and rules for handling old entries must be added.

## 19. Priority Updates: Decrease-Key and Lazy Invalidation

Some algorithms need to change the key of an entry already inside the Priority Queue. For instance, Dijkstra finds a better path to a vertex, so that vertex's tentative distance decreases.

### Approach A — Direct Update with a Handle

If the structure tracks each entry's position, it can:

1. Locate the entry via its handle in `O(1)` (via a lookup table).
2. Replace the priority key.
3. Sift-up or sift-down to restore the heap.

In a binary heap with a `handle → index` map, this operation typically costs `O(log n)`. Whenever two elements are swapped, the index map must be updated.

### Approach B — Lazy Invalidation

With a heap that does not support direct updates, you can:

1. Create a new entry with the new priority.
2. Record the latest version for the handle.
3. Mark the old entry as stale or canceled.
4. On extract, skip stale entries until a valid entry is reached.

For example, Dijkstra can push a new `(distance, vertex)` pair whenever a shorter path is found. On pop, if the popped distance no longer matches the vertex's current best distance, discard it.

The advantage is simple code without in-place key decreases. The drawback is that the heap can hold many stale entries, increasing memory usage and pop counts. If updates occur continuously, consider compaction or a handle-based structure.

## 20. Application 1: Task Scheduling

A system has tasks:

| Task | Priority | Meaning |
|---|---:|---|
| Restore service | 1 | Urgent |
| Send report | 4 | Normal |
| Clean cache | 6 | Can be deferred |

With a min-PQ, the system takes task `1` first, then `4`, then `6`.

However, the Priority Queue only determines order by key. The system must also address:

- Can a running task be preempted?
- Are two equal-priority tasks FIFO?
- Can low-priority tasks suffer starvation?
- When deadlines change, are priority keys updated?
- Is a completed task removed from the queue?

These are scheduler and application-contract decisions.

## 21. Application 2: Event Simulation

In discrete-event simulation over time, each event has:

```text
priority_key = event_time
payload = event
```

The Priority Queue extracts the event with the smallest timestamp first:

1. Extract the earliest event.
2. Advance the simulation clock to the event time.
3. Process the event.
4. The event may schedule future events and insert them.
5. Continue extracting the earliest event.

If multiple events share the same timestamp, the system needs a tie-break rule: creation order, event type, or a sequence ID. Without a tie-break, simulation outcomes may vary across runs if equal-key ordering is unspecified.

## 22. Application 3: Dijkstra and Graph Algorithms

In Dijkstra's algorithm, each vertex has a tentative distance `dist[v]`. We must repeatedly choose the unsettled vertex with the smallest `dist`:

```text
priority_key = dist[v]
payload = v
```

A min-PQ fits because `extract_min` selects the vertex with the currently smallest distance. When a better path to a vertex is discovered, either update its priority or insert a new entry and skip the old entry when extracted.

**Important precondition:** standard Dijkstra requires non-negative edge weights. A Priority Queue does not make the algorithm correct if the weight assumption is violated; it merely provides the minimum-key extraction operation.

Another variant like A* uses key `f(v)=g(v)+h(v)` to order expansion. This illustrates that a priority key can be a value computed from multiple components.

## 23. When Should You Not Use a Priority Queue?

A Priority Queue is not the answer to every ordering requirement:

- If you strictly need the earliest-added element, use a FIFO queue.
- If you need the most-recently-added element, use a stack.
- If you need arbitrary key-based access, a hash map or search tree may fit better.
- If you need to traverse all data in sorted order repeatedly, a sorted structure can be more efficient.
- If you need the k smallest elements once, a heap of size `k` or sorting may work depending on size and workload.

A Priority Queue fits best when the application **continuously inserts entries and repeatedly extracts the extremum according to a priority rule**.

## 24. Common Mistakes and Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
|---|---|---|
| "A Priority Queue is always a heap" | The ADT does not prescribe internal structure | A heap is only one common implementation |
| "Higher priority always means a larger number" | Comparison direction is chosen by the application | Specify min-PQ or max-PQ clearly |
| "The priority key is the payload" | One determines order; the other is data to process | Separate priority and payload |
| "Equal-priority elements are always FIFO" | Stability is not guaranteed by default | Use a sequence or explicitly note no ordering guarantee |
| "The payload must be comparable" | Unnecessary if the comparator checks only priority and tie-break | Do not accidentally include payload in secondary comparisons |
| "Mutating priority directly on the object is enough" | The structure may not know to re-order it | Use update/decrease/increase key |
| "Extract only inspects the front without changing the structure" | Extract must remove the element and maintain invariants | Distinguish peek and extract |
| "The ADT guarantees every operation is `O(log n)`" | Complexity depends on the implementation | State the specific structure used |
| "A min-PQ prevents starvation automatically" | It only extracts the extremum by current key | Scheduler policy must handle aging/fairness |
| "Any comparator works" | Inconsistent ordering breaks invariants | Comparator must define a valid ordering relation |
| "Dijkstra with a PQ is always correct" | Still depends on non-negative edge weights | Maintain algorithm assumptions |

## 25. Practice Exercises

**Exercise 1 — Distinguishing ADT and implementation.** Why is it accurate to say "a binary heap implements a Priority Queue" rather than "a Priority Queue is a binary heap"?

**Hint:** An ADT describes behavior; a heap is a concrete structure realizing that behavior. Unsorted arrays or balanced trees can also implement a Priority Queue.

**Exercise 2 — Min or max?** A system assigns `1` to the most urgent incident and `5` to the least urgent task. Should it use a min-PQ or max-PQ?

**Hint:** Min-PQ, because the smallest key is extracted first.

**Exercise 3 — Priority and payload.** Given entry `(priority=2, payload={"task":"backup"})`, which part does the comparator use?

**Hint:** Priority key `2`; the payload is only returned on peek/extract.

**Exercise 4 — Tie-breaking.** Three entries with priority `4` are added in order A, B, C. What must be added to get FIFO order within this group?

**Hint:** An increasing sequence and comparison on `(priority, sequence)`.

**Exercise 5 — Comparator.** Why does a comparator that yields `a<b`, `b<c`, yet `a` not less than `c` cause problems?

**Hint:** It violates transitivity; the structure cannot maintain a consistent ordering.

**Exercise 6 — Unsorted array.** If a workload has one million inserts and only one extract, which implementation is worth considering?

**Hint:** Unsorted array: amortized `O(1)` insert, paying the `O(n)` scan cost only once on extract.

**Exercise 7 — Sorted array.** If inserts are rare while peeking/extracting the extremum happens continuously, what advantage does a sorted array have?

**Hint:** Peek and extract at the appropriate end can be `O(1)`, at the trade-off of `O(n)` insert.

**Exercise 8 — Binary heap.** Why is peeking a min-heap `O(1)` while extract-min is `O(log n)`?

**Hint:** The root already holds the minimum; extract must move the last element to the root and sift-down to restore the heap.

**Exercise 9 — Handle.** If two tasks share the same payload and priority, why can `update_priority(payload, p)` be ambiguous?

**Hint:** It cannot identify the specific entry; use a unique handle/ID.

**Exercise 10 — Dijkstra.** When a shorter path to a vertex is found, why might decrease-key or inserting a new entry be needed?

**Hint:** `dist[v]` changed; the entry's position must reflect the new key. If decrease-key is unsupported, use lazy duplicates and skip old entries.

**Exercise 11 — Starvation.** Why might a low-priority task never be extracted?

**Hint:** High-priority tasks keep being added; the scheduler needs aging, quotas, or a fairness policy.

**Exercise 12 — Choosing a structure.** An application needs frequent insert, peek-min, and extract-min with many entries. Why is a binary heap a sensible choice?

**Hint:** `O(log n)` insert and extract, `O(1)` peek, compact array layout, and no need to maintain full sorted order like a sorted array.

## 26. Priority Queue Design Checklist

Before choosing an implementation, determine:

1. **Priority goal:** extract the smallest or largest key?
2. **Priority key:** what data type and comparator?
3. **Payload:** is it cleanly separated from the priority key?
4. **Tie-breaking:** arbitrary, FIFO, or secondary criterion for equal priorities?
5. **Stability on update:** does changing priority keep the old sequence?
6. **Operations:** only insert/peek/extract, or also update, remove, meld?
7. **Handles:** is a stable identifier needed per entry?
8. **Mutable keys:** how to prevent priority from mutating silently?
9. **Empty behavior:** what do peek/extract return on an empty queue?
10. **Workload:** ratio of insert, peek, extract, update, and peak entry count?
11. **Implementation:** unsorted array, sorted array, heap, balanced tree, or bucket?
12. **Fairness:** is there starvation risk and is aging/quota needed?
13. **Complexity:** are we stating the complexity of the ADT or of a specific implementation?

## 27. Summary

**A Priority Queue is an ADT storing entries consisting of a priority key and payload, supporting insertion, inspecting the highest-priority element, and extracting it.** A min-PQ extracts the smallest key; a max-PQ extracts the largest key. Comparison direction, tie handling, stability, and empty-queue behavior must all be specified clearly.

**Priority key is not synonymous with payload**: the key determines order, while the payload is the data the application needs back. The comparator must be consistent, and an entry's key must not be mutated silently while it resides in the queue. When updates are required, use controlled operations and appropriate handles.

The ADT does not mandate a heap. Unsorted arrays have fast insert; sorted arrays have fast peek/extract; binary heaps balance `O(log n)` insert, `O(1)` peek, and `O(log n)` extract; balanced search trees additionally support ordered queries. **Choose the implementation based on actual workload and contract**, and remember that priority policy and fairness belong to the application while the Priority Queue enforces the defined ordering.
