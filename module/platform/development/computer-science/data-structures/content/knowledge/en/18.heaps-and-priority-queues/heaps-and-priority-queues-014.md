# Ordering Among Equal-Priority Elements and Preserving Stability

A **priority queue** extracts elements based on priority, not necessarily arrival order like an ordinary FIFO queue. However, when two elements share the **same priority**, a system needs a rule to decide which element comes out first. If the requirement is that the earlier-arriving element is served first within an equal-priority group, the queue needs **stability**.

A binary heap is not inherently stable. When two elements share the same priority key, their relative order can shift across swaps during sift-up, sift-down, or heapify. The standard way to preserve stability is to attach an increasing **sequence number** to each element. The queue compares pairs `(priority, sequence)`: priority determines which group is extracted first; sequence determines order within that group.

This lesson belongs to the **Heaps and Priority Queues** chapter of the data structures module. We will define stability precisely, design composite keys for min-heaps and max-heaps, implement them in Python, handle non-comparable payloads, and analyze priority updates, cancellations, concurrency, and fairness.

## Learning Objectives

After this lesson, you can:

- Distinguish priority order from element arrival order.
- Define stability: FIFO strictly within groups of equal priority.
- Explain why standard heaps do not preserve arrival order among equal-priority elements.
- Use sequence numbers as secondary keys to form lexicographical `(priority, sequence)` keys.
- Choose the right signs and field order for min-priority queues and max-priority queues.
- Implement a stable priority queue using `heapq`.
- Understand why sequence numbers also avoid comparing payloads that lack ordering support.
- Define policies for priority updates, task cancellations, and multi-producer insertion.
- Analyze O(log n) time, O(n) space, and the fairness limits of intra-priority FIFO.

## 1. Priority Order and Arrival Order Are Different Criteria

An ordinary FIFO queue serves elements in insertion order:

~~~text
Insert:   A -> B -> C
Extract:  A -> B -> C
~~~

A priority queue picks the element with the best priority first. Suppose smaller numbers mean higher priority:

| Task | Priority | Arrival Order |
|---|---:|---:|
| A | 3 | 1 |
| B | 1 | 2 |
| C | 1 | 3 |
| D | 2 | 4 |

Extraction order by ascending priority is:

~~~text
B -> C -> D -> A
~~~

B and C share priority 1, so stability requires B (arrived earlier) to precede C. D arrived later yet has priority 2, so it is still extracted before A with priority 3.

**Stability does not mean the entire queue is FIFO.** It preserves arrival order only among elements treated as equal in priority.

### Operational Definition

A stable priority queue satisfies:

> If two elements x and y have the same priority, and x was enqueued before y, then as long as both remain in the queue, x must be extracted before y.

The clause "as long as both remain" matters: if x is canceled before extraction, y may become the next element in that group.

## 2. Standard Heaps Do Not Guarantee Stability

A binary heap only maintains parent–child relationships. In a min-heap:

\[
priority(parent)\le priority(child).
\]

If two elements have equal priority, both of the following arrangements are valid:

~~~text
Heap A:                 Heap B:

       1(A)                    1(B)
       /                       /
    1(B)                    1(A)
~~~

If a heap stores only priority and payload, sift operations can swap equal-priority elements. For example, on popping the root, the last element moves to the root and sifts down; an equal-priority element can move past another without violating heap-order.

Some runs may happen to preserve arrival order by coincidence, yet that is not a structural guarantee. If the API promises stability, arrival order must be part of the comparison key.

### Example Scenario

Insert three tasks with equal priority:

~~~python
push(5, "A")
push(5, "B")
push(5, "C")
~~~

A heap comparing only the number 5 lacks enough information to know A arrived before B and C. An auxiliary field with unique ordering is needed.

## 3. Composite Key: Priority Plus Sequence Number

On every insertion, assign an increasing sequence number:

| Element | Priority | Sequence | Comparison Key |
|---|---:|---:|---|
| A | 5 | 0 | (5, 0) |
| B | 5 | 1 | (5, 1) |
| C | 3 | 2 | (3, 2) |
| D | 5 | 3 | (5, 3) |

For a min-priority queue, tuples compare left to right:

1. Compare priority first.
2. If priorities differ, priority decides.
3. If priorities are equal, the smaller sequence comes first.

Extraction result:

~~~text
C (3, 2) -> A (5, 0) -> B (5, 1) -> D (5, 3)
~~~

The sequence number acts as a **tie-breaker**. It does not alter business priority; it only defines order within a tied group.

### Why Must Sequence Be Unique?

If two elements shared both priority and sequence, the heap might try comparing payloads next. A payload might be an object that does not support `<`, causing a `TypeError` in Python. A monotonically increasing counter ensures every insertion receives a distinct sequence over the queue's lifetime.

Some systems use other unique IDs, yet if an ID does not reflect arrival order, it creates only a deterministic order rather than FIFO. To be stable by enqueue time, the tie-breaker must reflect enqueue order.

## 4. Stable Min-Priority Queue

When smaller priority numbers are extracted first, the comparison key is:

\[
(priority,\ sequence).
\]

Sequence increases with insertion time. Example:

~~~text
Enqueue order:
A: priority 2, sequence 0
B: priority 1, sequence 1
C: priority 1, sequence 2
D: priority 2, sequence 3

Dequeue order:
B -> C -> A -> D
~~~

In Python, tuples compare left to right. Hence `(1, 1, payload_B)` precedes `(1, 2, payload_C)`, and both precede `(2, 0, payload_A)`.

When priorities are ordinary integers or floats, this is direct and easy to verify. For custom priority types, a consistent comparison rule is required; section 11 covers this further.

## 5. Stable Max-Priority Queue

When larger priority numbers are extracted first, we still want smaller sequences to come first when priorities tie.

For numeric priorities, one way to reuse a min-heap is negating the priority:

\[
(-priority,\ sequence).
\]

Example:

~~~text
Enqueue order:
A: priority 5, sequence 0
B: priority 8, sequence 1
C: priority 8, sequence 2
D: priority 3, sequence 3

Keys in min-heap:
A: (-5, 0)
B: (-8, 1)
C: (-8, 2)
D: (-3, 3)

Dequeue order:
B -> C -> A -> D
~~~

Do not negate `sequence`. Using `-sequence` causes later arrivals in a tied group to be extracted first, breaking stability.

### Key Selection Table

| Queue Type | Key Used in Internal Min-Heap | Element Extracted First |
|---|---|---|
| Min-priority queue | `(priority, sequence)` | Smallest priority; on tie, earliest arrival |
| Max-priority queue, numeric priority | `(-priority, sequence)` | Largest priority; on tie, earliest arrival |
| Min-priority queue with custom comparator | `(normalized_priority, sequence)` | By normalized order |
| Max-priority queue with custom comparator | Inverted-comparator wrapper, then increasing sequence | By inverted comparator; on tie, earliest arrival |

## 6. Python Implementation with heapq

The `heapq` module maintains a min-heap on a list. We add `sequence` to the tuple for stable ordering.

~~~python
from heapq import heappush, heappop
from itertools import count


class StablePriorityQueue:
    """Stable min-priority queue; priority is int or float."""

    def __init__(self, *, highest_first: bool = False):
        self._heap = []
        self._sequence = count()
        self._highest_first = highest_first

    def __len__(self) -> int:
        return len(self._heap)

    def __bool__(self) -> bool:
        return bool(self._heap)

    def _stored_priority(self, priority: int | float) -> int | float:
        return -priority if self._highest_first else priority

    def _original_priority(self, stored: int | float) -> int | float:
        return -stored if self._highest_first else stored

    def push(self, priority: int | float, item: object) -> None:
        stored = self._stored_priority(priority)
        sequence = next(self._sequence)
        heappush(self._heap, (stored, sequence, item))

    def peek(self) -> tuple[int | float, object]:
        if not self._heap:
            raise IndexError("peek from empty priority queue")

        stored, _, item = self._heap[0]
        return self._original_priority(stored), item

    def pop(self) -> tuple[int | float, object]:
        if not self._heap:
            raise IndexError("pop from empty priority queue")

        stored, _, item = heappop(self._heap)
        return self._original_priority(stored), item


queue = StablePriorityQueue()
queue.push(2, "A")
queue.push(1, "B")
queue.push(1, "C")
queue.push(2, "D")

assert [queue.pop() for _ in range(len(queue))] == [
    (1, "B"),
    (1, "C"),
    (2, "A"),
    (2, "D"),
]

max_queue = StablePriorityQueue(highest_first=True)
max_queue.push(5, "A")
max_queue.push(8, "B")
max_queue.push(8, "C")
max_queue.push(3, "D")

assert [max_queue.pop() for _ in range(len(max_queue))] == [
    (8, "B"),
    (8, "C"),
    (5, "A"),
    (3, "D"),
]

payload_queue = StablePriorityQueue()
payload_queue.push(4, {"name": "first"})
payload_queue.push(4, {"name": "second"})

assert [
    payload_queue.pop()[1]["name"]
    for _ in range(len(payload_queue))
] == ["first", "second"]
~~~

### Reading the Code by Comparison Order

Each heap entry is a 3-tuple:

- `stored`: original priority or negated priority.
- `sequence`: increasing sequence number.
- `item`: payload to return.

Python compares tuples left to right. If `stored` differs, it decides. If equal, the unique `sequence` decides before Python ever needs to compare `item`. Thus payloads can be strings, dictionaries, or objects without `<` defined.

The sample class accepts numeric priorities so negation makes sense for max-priority queues. For custom priority types, provide a normalized key or comparator wrapper with consistent ordering.

## 7. Non-Comparable Payloads and TypeError

A priority queue often holds business objects:

~~~python
job_a = {"name": "resize-image", "owner": "team-a"}
job_b = {"name": "send-email", "owner": "team-b"}
~~~

Dictionaries do not support `<` ordering between two payloads. If a heap stores tuples of only `(priority, item)`, two elements with equal priority force Python to compare `item` to break the tie:

~~~python
# Can raise TypeError when two priorities are equal:
# heappush(heap, (5, job_a))
# heappush(heap, (5, job_b))
~~~

A `(priority, sequence, item)` tuple avoids this issue because sequences differ. Python stops comparing at `sequence` and never inspects the payload.

### Avoid Using Payload as a Tie-Breaker

Using task name, object address, or `repr(item)` as a tie-breaker may give deterministic order, yet it does not reflect arrival order. It can also vary by data or process run. When the requirement is FIFO within each priority group, use a sequence assigned at enqueue time.

## 8. Sequence Numbers and Enqueue Timing

Sequence numbers must be assigned **right when the element is accepted into the queue**, not when it is popped or when processing begins.

~~~text
t0: enqueue A, priority 4 -> seq 0
t1: enqueue B, priority 2 -> seq 1
t2: enqueue C, priority 2 -> seq 2
t3: enqueue D, priority 4 -> seq 3

Extract by priority:
B(seq 1), C(seq 2), A(seq 0), D(seq 3)
~~~

This establishes arrival order within each priority group independently of execution timing. Assigning sequence at pop time loses enqueue order and fails to guarantee FIFO on ties.

### Defining "Arrived First" in a System

In a single-threaded process, push call order is clear. In a multi-producer system, two calls can overlap. The system must define a *linearization point*: the moment an enqueue is deemed to have occurred.

If global FIFO across producers is required, sequence assignment and heap insertion must be synchronized atomically in that order. Assigning sequences independently per worker can cause duplicate sequences or lose global ordering.

## 9. When Priority Changes After Enqueue

A queued element may have its priority updated—for example, a task nearing its deadline receives higher priority.

Choose one of two semantics:

1. **Keep original arrival time:** the element keeps its old sequence. If it returns to a priority group, it sits according to its original enqueue position.
2. **Treat update as a new enqueue:** assign a new sequence. In the new priority group, the element sits behind elements already waiting at that level.

Neither choice is universally right for every system. Schedulers, retry queues, and interactive tasks may need different policies. The API contract should state this clearly.

### Why Not Mutate a Tuple Inside the Heap?

Mutating priority or sequence directly without restoring heap-order can leave the element in the wrong spot. A heap does not automatically detect key mutations.

Common approaches:

- Remove the old entry and insert the new entry via a supported API.
- Use an indexed heap to locate and update the element, then sift.
- Use lazy invalidation: mark old entries stale, insert a new entry, and skip stale entries on pop.

With lazy invalidation, manage stale-entry memory and periodically rebuild the heap if tombstones accumulate.

## 10. Canceling Elements and Lazy Invalidation

Plain heaps cannot locate an arbitrary payload quickly to delete it; search can take O(n). A common technique is **lazy invalidation**:

- Each task has one current active entry.
- On cancel or update, mark the old entry as removed.
- If updating, insert a new entry with a sequence per the chosen policy.
- On pop, skip entries marked removed.

Example illustrating the idea:

~~~python
from heapq import heappush, heappop
from itertools import count

REMOVED = object()


class MutableStableQueue:
    def __init__(self):
        self._heap = []
        self._entries = {}
        self._sequence = count()

    def add_or_update(self, task_id, priority, item):
        old = self._entries.pop(task_id, None)
        if old is not None:
            old[2] = REMOVED

        entry = [priority, next(self._sequence), item, task_id]
        self._entries[task_id] = entry
        heappush(self._heap, entry)

    def cancel(self, task_id):
        entry = self._entries.pop(task_id, None)
        if entry is not None:
            entry[2] = REMOVED
            return True
        return False

    def pop(self):
        while self._heap:
            priority, sequence, item, task_id = heappop(self._heap)

            if item is REMOVED:
                continue

            current = self._entries.get(task_id)
            if current is None or current[1] != sequence:
                continue

            del self._entries[task_id]
            return priority, item

        raise IndexError("pop from empty priority queue")
~~~

This example illustrates "update is a new enqueue" semantics: the new entry receives a fresh sequence. It assumes `task_id` is unique and hashable; in production code, use a clear entry type, avoid comparing item/tombstone fields, and add compaction when stale entries grow too numerous.

### Note on Mutable Entry Ordering

In the example, entries are lists `[priority, sequence, item, task_id]`. If the first two fields match, Python would proceed to compare `item`; this does not happen when `sequence` is unique. In systems that restore counters from persistent storage, ensure sequences never collide within the same priority domain and heap. Even safer: keep a strictly monotonic counter or a unique ID tie-breaker.

## 11. Comparators and the Meaning of "Equal Priority"

With integers, two priorities are equal when `a == b`. Custom priority types may define ordering via a comparator. Then "equal priority" means **equivalent under the comparator**, not necessarily identical objects or representations.

For example, two labels may differ yet map to the same rank:

~~~python
priority_rank = {
    "urgent": 0,
    "high": 1,
    "normal": 2,
    "low": 3,
}
~~~

We can use rank as the first field and sequence as the second field:

~~~python
queue.push(priority_rank["high"], job_a)
queue.push(priority_rank["high"], job_b)
~~~

Ensure comparisons are consistent (a strict weak ordering or appropriate total order). Values like `NaN` can break expected ordering behavior; do not insert them into a heap without normalizing first.

### Stability Does Not Replace a Comparator

`sequence` breaks ties only after two priorities are deemed equivalent. It does not fix a non-transitive comparator or one that changes while elements are in the heap. If priority rules change over time, update or rebuild the queue under the new contract.

## 12. Stability and Fairness

FIFO within equal-priority groups prevents an element from being overtaken by newer arrivals of the same priority. However, it **does not guarantee fairness across different priority levels**.

For example:

- Tasks of priority 1 are always extracted before priority 5.
- If new priority-1 tasks keep arriving continuously, a priority-5 task may wait very long.
- `sequence` only orders tasks of equal priority; it never boosts the priority of a long-waiting task.

Some systems use **aging**: increasing priority with wait time to prevent starvation. Aging mutates priority over time, so keys in the heap must be updated or a structure suited to dynamic priorities must be used. You cannot merely add sequence numbers and consider fairness solved.

### Distinct Properties

| Property | Question Answered |
|---|---|
| Priority ordering | Which priority group is served first? |
| Stability | Within the same group, who arrived first gets served first? |
| Fairness | Do groups/tasks receive reasonable service opportunities per policy? |
| Starvation freedom | Is a task guaranteed not to wait forever? |
| Determinism | Do identical inputs and enqueue orders yield identical extraction orders? |

A stable priority queue typically improves determinism within tied groups, yet does not guarantee starvation freedom on its own.

## 13. Time and Space Complexity

With `n` active entries, the heap has height O(log n). Sequence numbers add one comparison field without changing asymptotic complexity.

| Operation | Complexity | Notes |
|---|---:|---|
| Assign sequence | Amortized O(1) | Monotonic counter |
| Push | O(log n) | Sift-up by composite key |
| Peek | O(1) | Read root entry |
| Pop | O(log n) | Sift-down by composite key |
| Find arbitrary task | O(n) without index | Heap does not index arbitrary payloads |
| Cancel via lazy invalidation | Expected O(1) with dictionary | Old entry stays until popped/compacted |
| Pop skipping tombstones | May pop multiple entries | Amortized cost depends on stale-entry count |
| Memory | O(n) entries | Adds sequence and metadata |

With a `task_id → entry` dictionary, lookup/cancel can be expected O(1), though the heap may contain tombstones. When stale entries grow too large, rebuilding the heap from live entries takes O(n) and can be triggered by a threshold.

### Sequence Number Cost

`sequence` is an increasing integer. In Python, integers have arbitrary precision and do not overflow fixed-width bounds; in languages with fixed-width integers, guard against overflow. Never let sequence numbers wrap around and collide with live entries in the same comparison group.

## 14. Common Mistakes

1. **Assuming heaps are inherently stable:** heaps only maintain heap-order, not FIFO on equal priorities.
2. **Using priority alone as the key:** lacks arrival-order information.
3. **Putting sequence before priority:** arrival order would override priority levels.
4. **Negating both priority and sequence in a max-heap:** later arrivals would win ties.
5. **Using payload as tie-breaker:** payloads may be incomparable or fail to reflect FIFO.
6. **Assigning sequence at pop time:** loses original enqueue order.
7. **Using per-producer local sequences:** can collide or fail to establish global order.
8. **Mutating priority in place inside a heap:** breaks heap-order without sifting/rebuilding.
9. **Not defining update semantics:** keeping old sequence vs. assigning new sequence gives different results.
10. **Canceling an entry yet returning it later:** requires tombstones or physical deletion with heap repair.
11. **Letting tombstones accumulate without bound:** requires threshold-based compaction/rebuild.
12. **Confusing stability with fairness:** intra-group FIFO does not prevent cross-group starvation.
13. **Not normalizing comparators:** equivalent priorities must be identified consistently.
14. **Ignoring NaN or unorderable values:** can cause unintended heap ordering.
15. **Failing to synchronize sequence assignment and push:** multiple threads can generate orders mismatching the system's recognized enqueue point.

## 15. Self-Check Exercises

Use the following tasks for questions 1–5:

| Task | Priority | Enqueue Order |
|---|---:|---:|
| A | 3 | 0 |
| B | 1 | 1 |
| C | 1 | 2 |
| D | 2 | 3 |
| E | 1 | 4 |
| F | 3 | 5 |

**Question 1.** With a stable min-priority queue, what is the dequeue order?

**Question 2.** If only priority is stored without sequence, why can't we guarantee B, C, E are extracted in that exact order?

**Question 3.** With a max-priority queue, what is the dequeue order while still preserving FIFO within equal-priority groups?

**Question 4.** For a max-priority queue backed by an internal min-heap, what should the composite key be? Why isn't `sequence` negated?

**Question 5.** If C is canceled before the queue begins popping, what is the remaining extraction order?

**Question 6.** Payloads are dictionaries and two tasks share the same priority. Why can `(priority, payload)` fail in Python? How does `sequence` solve this?

**Question 7.** A task is enqueued with priority 5, then updated to priority 2. State two valid sequence semantics and their effect when another priority-2 task is already waiting.

**Question 8.** Why must sequence assignment and push be synchronized in a multi-producer queue if global FIFO is required?

**Question 9.** Does stability guarantee a low-priority task will not suffer starvation? Explain.

**Question 10.** When using lazy invalidation to cancel tasks, why can the heap become larger than the active task count? What mitigation is needed?

**Question 11.** If a comparator treats two priorities as equivalent despite different representations, at which step should `sequence` be used?

**Question 12.** Compare push/pop complexity of a stable heap vs. a plain heap. Does adding `sequence` change the asymptotic complexity class?

### Answer Hints

1. **B → C → E → D → A → F**. Increasing priority; within priority 1 are B, C, E in arrival order; within priority 3 is A before F.
2. Heaps only preserve parent–child ordering by priority; equal elements can swap across sift-up/sift-down so FIFO is not guaranteed.
3. **A → F → D → B → C → E**. Priority 3 before 2 before 1; within each group preserve increasing sequence.
4. Use `(-priority, sequence)`. Negate priority so larger values rank earlier in the min-heap; keep sequence positive so earlier arrivals win ties.
5. **B → E → D → A → F**. C is removed from the queue; relative order of remaining entries is unchanged.
6. Python tries comparing dictionaries on equal priority and raises `TypeError` because dicts do not support `<`. Unique `sequence` decides before reaching the payload.
7. Keep the old sequence to preserve original arrival position, or assign a new sequence to treat the update as a fresh enqueue behind waiting priority-2 tasks.
8. Without atomic linearization of sequence assignment and push, a producer could acquire an earlier sequence yet insert later, making sequence order diverge from API-recognized enqueue order.
9. No. FIFO applies only within equal priority; low-priority tasks can still be bypassed indefinitely by arriving high-priority tasks. Aging or another fairness policy may be needed.
10. Canceled entries stay in the heap until popped as tombstones. Use periodic compaction/rebuild or an indexed heap for physical removal.
11. After the comparator determines two priorities are equivalent, `sequence` serves as the secondary tie-breaker; never let `sequence` replace the comparator.
12. Both are O(log n) for push/pop and O(1) for peek. Sequence adds only one constant-time comparison and one metadata field, leaving asymptotic complexity unchanged.

## Key Takeaways

Heaps do not automatically preserve arrival order among elements with equal priority. To build a **stable priority queue**, attach an increasing sequence number at enqueue time and compare composite keys. Use `(priority, sequence)` for min-priority queues, and `(-priority, sequence)` for numeric max-priority queues built on a min-heap. Sequence always increases with arrival order and is never negated.

Stability guarantees **FIFO within equal-priority groups**; priority still determines which group is extracted first. A unique sequence also prevents comparing unorderable payloads inside Python tuples. If priorities mutate, define whether to retain the old sequence or issue a new one; if canceling via lazy invalidation, skip tombstones and manage memory.

Push/pop remain O(log n), peek O(1), and memory O(n) for stored entries. In multi-producer systems, synchronize sequence assignment and enqueue if global FIFO is required. Do not confuse stability with fairness: a stable queue can still starve low-priority tasks indefinitely unless aging or anti-starvation mechanisms are in place.
