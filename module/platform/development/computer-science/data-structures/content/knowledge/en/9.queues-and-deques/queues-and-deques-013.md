# Distinguishing an Ordinary Queue from a Priority Queue

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Study invariants, operations, and time/space complexity to select the right structure for each problem.  
> **Chapter:** Queues and Deques

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **ordinary queue (FIFO queue)** from a **priority queue** based on the rule selecting the next element, not just method names.
2. Describe the contracts for **enqueue/insert**, **dequeue/extract**, **peek**, and **is_empty**, and specify what happens when multiple elements share the same priority.
3. Explain why a **deque** is not automatically a priority queue and why a **heap** is an implementation of a priority queue rather than the ADT contract itself.
4. Use **collections.deque** for FIFO and **heapq** for a priority queue stable by arrival order within the same priority level.
5. Compare storage approaches by **invariants**, **operation time**, **memory**, and practical requirements such as fairness, priority updates, or task cancellation.
6. Choose suitable structures for scenarios like order processing, job scheduling, BFS, Dijkstra's algorithm, and event simulation.

## 1. Two Queues Receive the Same Data Yet Process in Different Orders

A system receives four requests in chronological order:

| Arrival order | Request | Priority level | Meaning |
| ---: | --- | ---: | --- |
| 1 | A | 3 | Normal |
| 2 | B | 1 | Urgent |
| 3 | C | 5 | Low |
| 4 | D | 1 | Urgent |

Suppose **smaller priority numbers are more urgent**. This is a convention of this example, not a universal rule across all applications.

**If using a FIFO queue:**

~~~text
FRONT                                         REAR
 |                                              |
 v                                              v
[ A, p=3 ] -> [ B, p=1 ] -> [ C, p=5 ] -> [ D, p=1 ]

Retrieval order: A -> B -> C -> D
~~~

FIFO cares solely about **insertion time**, ignoring the number `p` attached to each item.

**If using a priority queue where smaller numbers come out first:**

~~~text
Waiting requests: A(p=3), B(p=1), C(p=5), D(p=1)

Retrieval order by priority: B/D -> A -> C
~~~

Both B and D have priority 1. If **FIFO within the same priority level** is required, the exact order is:

~~~text
B -> D -> A -> C
~~~

If **no tie-breaking rule** is specified for equal priorities, the output might be **D -> B -> A -> C**. That can still be a valid priority queue if the contract only promises returning **some highest-priority item** without guaranteeing stability.

**Central takeaway:** Both hold waiting items, yet **FIFO selects by arrival order**, whereas a **priority queue selects by priority level**. Arrival order and processing order can diverge.

## 2. An ADT Describes Behavior, Not Arrays or Heaps

An **Abstract Data Type (ADT)** specifies observable operations and outcomes. It does not mandate a specific underlying storage mechanism.

### 2.1. FIFO Queue Contract

The standard queue model is a sequence:

~~~text
Q = [q0, q1, ..., q(n-1)]

q0       : earliest-inserted element remaining in the queue
q(n-1)   : most recently inserted element
~~~

Operations:

- **enqueue(x):** Append x to the end of the sequence.
- **dequeue():** When non-empty, return and remove **q0**, the first element.
- **peek()/front():** When non-empty, return q0 **without removing**.
- **is_empty(), size():** Check state without altering order.

The FIFO contract is: **if x is enqueued before y and both remain waiting, x will be dequeued before y**.

### 2.2. Priority Queue Contract

Each item carries a **priority key**. Under a **min-priority** policy, the smallest key is retrieved first:

~~~text
P = set or multiset of (priority, value) entries

insert(value, priority)
extract_min()  -> return and remove an entry with minimum priority
peek_min()     -> inspect an entry with minimum priority without removing
~~~

Under **max-priority**, the largest key is retrieved first (**extract_max**, **peek_max**).

**"Highest priority" is an application decision.** In min-priority, 1 beats 3; in max-priority, 10 beats 3. Define comparison direction before writing code.

A priority queue can contain duplicate values or duplicate keys. On ties, a basic contract **does not guarantee FIFO**; stability must be explicitly specified and implemented if needed.

### 2.3. Similar Operation Names, Different Semantics

| Abstract operation | FIFO queue | Priority queue |
| --- | --- | --- |
| **Insert x** | Appends x at **end of arrival order** | Registers x with a **priority level** |
| **Retrieve and remove** | Takes **earliest-arriving element** | Takes **element with best priority key** |
| **Peek next element** | Inspects **FIFO front** | Inspects **top element by priority** |
| **Equal priority** | Irrelevant to ordering | Requires tie-breaker if stable order is wanted |
| **Need all elements sorted?** | No | Not required; a heap only keeps the best item at the root |
| **Can new items change removal order?** | New items always wait behind earlier items | Yes; a more urgent new item can be extracted next |

For instance, after enqueuing A then B, FIFO always serves A first no matter how urgent B is. A priority queue can serve B ahead of A if B has a better priority key.

## 3. Queue, Deque, Stack, and Priority Queue Side by Side

These structures appear similar as "containers for waiting elements," yet their **operation invariants** differ:

| Structure | Primary rule | Typical removal | Use cases |
| --- | --- | --- | --- |
| **Queue** | FIFO, first in first out | `dequeue` at front | Arrival-ordered request queues |
| **Stack** | LIFO, last in first out | `pop` at top | Undo, bracket matching, backtracking |
| **Deque** | Allows add/remove at **both ends** | `pop` left or right by choice | Sliding windows, two-ended worklists |
| **Priority queue** | By priority key | `extract-min/max` | Priority scheduling, Dijkstra |

A **deque** can act **like a queue** (append right, pop left) or **like a stack** (push and pop at the same end). Yet a deque **does not evaluate item priorities automatically**.

Likewise, a **heap** is not the definition of a priority queue. A heap is **one representation** suited for finding the highest-priority item efficiently.

~~~text
FIFO queue:      A -> B -> C          removes A
Stack:           A -> B -> C          removes C (if C is on top)
Min-priority:    A(3), B(1), C(5)     removes B
~~~

If a problem requires "later-arriving urgent items get processed first," plain FIFO or deque cannot fulfill it **without adding priority-selection logic**.

## 4. Priority Ordering Must Be Unambiguously Defined

A priority queue produces deterministic business behavior only when keys and comparators are defined clearly:

1. **Min or max?** Does the smallest or largest key come first?
2. **Are keys comparable?** Integers, timestamps, or multi-field tuples need a consistent total order/rule.
3. **What about equal keys?** Arbitrary tie-breaking, arrival order, or break ties by ID?
4. **Can priorities change?** If so, how are positions updated while preserving invariants?
5. **What about a running task?** Inserting a higher-priority task normally affects only **the next extraction**, without preempting a running task automatically.

### 4.1. Stability on Priority Ties

A **stable priority queue** preserves **FIFO order among items with identical priority**.

Suppose four tasks arrive in order:

~~~text
A(p=2), B(p=1), C(p=2), D(p=1)

Stable min-priority order:
B -> D -> A -> C
~~~

We achieve this with a composite key:

~~~text
key = (priority, arrival_sequence)

Compare left to right:
  1) smaller priority wins first
  2) if equal, smaller arrival_sequence wins
~~~

Each insertion receives a **monotonically increasing sequence number**. Among equal priorities, the earlier-arriving item always wins.

**Note:** A standard heap **does not automatically promise** arrival order on ties. Stability is an extra requirement, never assume it comes for free.

### 4.2. Multi-Criteria Priority

For example, a notification system picks:

~~~text
priority_key = (severity, deadline, arrival_sequence)
~~~

Comparison checks **severity first**, then deadline on ties, then arrival sequence. This is **lexicographic ordering**.

Field ordering is a business decision: if deadline matters more than severity, swap those fields. Never rely on tuple ordering casually if it violates domain priority rules.

## 5. Implementing FIFO with `collections.deque`

In Python, **collections.deque** supports efficient operations at both ends. To model a **FIFO queue**, standardize on:

- **append(x)** for enqueue at rear.
- **popleft()** for dequeue at front.
- **q[0]** for peek after checking non-empty.

~~~python
from collections import deque

fifo = deque()

fifo.append(("A", 3))
fifo.append(("B", 1))
fifo.append(("C", 5))
fifo.append(("D", 1))

assert fifo[0] == ("A", 3)

order = []
while fifo:
    name, priority = fifo.popleft()
    order.append(name)

assert order == ["A", "B", "C", "D"]
~~~

Priority values sit inside the tuples, yet **do not influence removal order**. On a FIFO queue, items always emerge in insertion order.

### Why Avoid `list.pop(0)` for Large Queues?

~~~python
items = []
items.append("A")
items.append("B")

first = items.pop(0)  # Correct FIFO order, yet shifts trailing items.
~~~

Python's **`list.pop(0)`** typically takes **O(n)** time due to shifting subsequent elements. **`deque.popleft()`** runs in **O(1)** at the front per deque guarantees. A **singly linked list with head/tail** or a **circular array** can also implement FIFO enqueue/dequeue in **O(1)** steps under appropriate models.

## 6. Priority Queues Do Not Strictly Require a Heap

There are multiple ways to implement a priority queue. What matters is the **contract of retrieving the best-priority item**, not a mandatory internal structure.

Assume n items under min-priority:

| Representation | Insert | Peek min | Extract min | Notes |
| --- | --- | --- | --- | --- |
| **Unsorted list** | O(1) at rear | O(n) to scan | O(n) to scan (and remove) | Fits write-heavy, rarely extracted workloads |
| **Sorted list/array** | O(n) to locate/shift | O(1) if min kept at one end | O(1) at the right end | In Python arrays, keep min at the **end** so `pop()` is O(1) |
| **Binary heap** | **O(log n)** | **O(1)** | **O(log n)** | Standard general-purpose choice |
| **Priority buckets** | Depends on bucket count and management | Depends on finding best bucket | Depends on bucket count and management | Useful when priority levels are small, discrete, and known |

In a **sorted** list, do not carelessly claim **O(1) peek and O(1) extract** while placing min at the **front of a Python list** and calling **`pop(0)`**: shifting makes `pop(0)` O(n). Storing in **descending** order with min at the **end** gives O(1) peek via `items[-1]` and O(1) removal via `items.pop()`, though **inserting in sorted position** remains O(n).

**Note on buckets:** With P fixed priority levels, you can keep one FIFO queue per level. Scanning for the best non-empty bucket costs **O(P)**; if P is a small constant, cost relative to n is constant, though multi-bucket management overhead still applies.

## 7. Binary Heap: The Common Representation for Priority Queues

A **binary min-heap** is a nearly complete binary tree, typically stored in an **array**, obeying the invariant:

> Every parent's key is **less than or equal to** its children's keys.

This guarantees the **root holds the minimum key**, without requiring the **rest of the array to be fully sorted**.

Example valid min-heap:

~~~text
            1
          /   \
         3     2
        / \   /
       9   6 5

Level-order array representation:
       [1, 3, 2, 9, 6, 5]

Every parent <= its children.
Yet 3 precedes 2 in the array: the array is NOT fully sorted.
~~~

With 0-based array indexing:

~~~text
parent(i) = (i - 1) // 2      when i > 0
left(i)   = 2*i + 1
right(i)  = 2*i + 2
~~~

Child indices are accessed only if **`< size`** of the heap.

### Inserting into a Heap

1. Place the new entry at the end of the array to preserve tree shape.
2. If its key beats its parent's key, **sift up (swap upward)**.
3. Stop when the parent–child invariant holds or the root is reached.

A binary heap's height is O(log n), so insertion takes **O(log n)** worst-case time.

### Extracting the Best-Priority Item

1. Save and return the **root** (min).
2. Move the last array element to the root and decrement size.
3. **Sift down** with the better-keyed child until the invariant is restored.

Cost is **O(log n)** worst-case. Peeking the root is **O(1)**.

### A Heap Is Not a Sorted Array

Reading the heap array sequentially **does not** yield priority order. Producing elements from best to worst requires repeatedly calling **extract-min**, mutating the heap or extracting from a copy.

Building a heap from n existing elements via **bottom-up `heapify`** takes **O(n)** time, beating n individual O(n log n) insertions when initial data is already available.

## 8. Python `heapq`: Min-Heap Priority Queue

**heapq** operates on Python lists representing **min-heaps**:

- **heapq.heappush(heap, item):** Insert and maintain heap invariant, O(log n).
- **heapq.heappop(heap):** Remove and return smallest item, O(log n), raises `IndexError` when empty.
- **heap[0]:** Peek smallest item, O(1) when non-empty.
- **heapq.heapify(heap):** Convert an existing list into a heap in-place, O(n).

Simple tuple example:

~~~python
import heapq

pending = []
heapq.heappush(pending, (3, "A"))
heapq.heappush(pending, (1, "B"))
heapq.heappush(pending, (5, "C"))
heapq.heappush(pending, (1, "D"))

assert pending[0][0] == 1

order = []
while pending:
    priority, name = heapq.heappop(pending)
    order.append(name)

assert order == ["B", "D", "A", "C"]
~~~

Here B precedes D only because Python tuples compare the second field (`"B" < "D"`) on equal priorities. **That is alphabetical ordering, not an arrival-time FIFO guarantee.**

If items had different names, or payloads were non-comparable objects, `(priority, payload)` could produce unwanted tie-breaking or raise `TypeError`.

Therefore, for real tasks, supply an **explicit tie-breaker**, typically an arrival sequence counter.

## 9. Implementing a Priority Queue Stable by Arrival Time

Use a 3-tuple:

~~~text
(priority, sequence, payload)
~~~

**sequence** is a strictly increasing integer, distinct per insertion. When two entries share a priority, the smaller sequence comes out first. Because sequence numbers are unique, Python never compares payloads to break ties.

~~~python
import heapq
from itertools import count


class StableMinPriorityQueue:
    def __init__(self):
        self._heap = []
        self._sequence = count()

    def enqueue(self, value, priority):
        # Precondition: priorities must be mutually comparable.
        item = (priority, next(self._sequence), value)
        heapq.heappush(self._heap, item)

    def dequeue(self):
        if self.is_empty():
            raise IndexError("dequeue from empty priority queue")
        priority, sequence, value = heapq.heappop(self._heap)
        return value

    def peek(self):
        if self.is_empty():
            raise IndexError("peek from empty priority queue")
        return self._heap[0][2]

    def is_empty(self):
        return not self._heap

    def __len__(self):
        return len(self._heap)
~~~

### Using the Same Data from the Introduction

~~~python
pq = StableMinPriorityQueue()
pq.enqueue("A", priority=3)
pq.enqueue("B", priority=1)
pq.enqueue("C", priority=5)
pq.enqueue("D", priority=1)

assert len(pq) == 4
assert pq.peek() == "B"          # Peek without removing.
assert len(pq) == 4

order = [pq.dequeue() for _ in range(4)]
assert order == ["B", "D", "A", "C"]
assert pq.is_empty()
~~~

### Why Does FIFO Still Hold on Priority Ties?

Generated keys are:

~~~text
A -> (3, 0, "A")
B -> (1, 1, "B")
C -> (5, 2, "C")
D -> (1, 3, "D")

Compare priority field:
  B and D both tie as best with p=1.

Compare sequence field next:
  B has 1, D has 3 => B precedes D.
~~~

**Logical invariant:** At any moment, **dequeue** chooses the entry with the lexicographically smallest **(priority, sequence)** pair. This combines **priority first** with **FIFO within equal priorities**.

**Representation invariant:** **_heap** satisfies the heap property over tuple keys; each entry's sequence is generated once uniquely. Every live entry in the heap corresponds to one un-dequeued insertion.

### When Larger Numbers Mean Higher Urgency

A simple approach for numeric priorities is storing **`-priority`** in a min-heap while keeping `sequence` ascending:

~~~python
heapq.heappush(heap, (-priority, next(sequence), task))
~~~

Larger priorities yield **smaller `-priority`**, getting served first. If keys aren't negatable numbers (such as complex enums), provide an explicit comparison key rather than blindly applying unary minus.

## 10. Complexity Comparison of Both Structures

Comparing a **deque-backed FIFO queue** and a **binary-heap priority queue** with n waiting elements:

| Operation | FIFO queue (deque) | Min-priority queue (binary heap) |
| --- | --- | --- |
| **enqueue/insert** | **O(1)** at rear | **O(log n)** |
| **dequeue/extract** | **O(1)** at front | **O(log n)** |
| **peek** | **O(1)** | **O(1)** |
| **is_empty** | **O(1)** | **O(1)** |
| **size** | **O(1)** | **O(1)** |
| **Build from n existing items** | **O(n)** to insert elements | **O(n)** via bottom-up heapify |
| **Space for n items** | **O(n)** | **O(n)** |
| **Retrieval order** | Insertion order | Priority key order, tie-broken per contract |

These bounds assume O(1) priority comparisons and standard memory/allocation models. If keys are huge strings or expensive comparators, sifting cost scales by comparison cost.

**Do not assume O(log n) means "always slow."** For large n, log n grows slowly; a heap beats scanning O(n) elements on every extraction. Still, if a problem strictly needs FIFO, using a heap adds unnecessary complexity and overhead.

### Cost Upon Entering the Queue

A FIFO queue preserves arrival order; a new item enters at the back without "cutting ahead" of earlier items. A priority queue may partially reorganize the heap for an urgent item, yet only along one O(log n) root-to-leaf path without sorting all items.

## 11. Invariants and Edge Cases

### FIFO Queue

- **Empty:** no front element; dequeue/peek fail per contract.
- **One element:** enqueuing more keeps the old element at the front; dequeuing the sole element returns to empty.
- **Order:** if A arrives before B and neither is removed, dequeue returns A before B.

### Priority Queue

- **Empty:** no best entry; extract/peek fail per contract.
- **One element:** that entry is trivially best; extracting returns to empty.
- **Duplicate priorities:** without a specified tie-breaker, order among equal priorities is not FIFO-guaranteed.
- **Duplicate payloads:** two insertions of the same value remain **two distinct entries**, unless the API explicitly deduplicates.
- **Key comparability:** priorities must compare consistently. In Python, mixing incomparable types like strings and integers raises `TypeError`.

### Order Does Not Depend on Raw Heap Array Layout

Suppose the internal heap array is:

~~~text
[(1,B), (3,A), (1,D), (5,C)]
~~~

Iterating the list left to right **is not the extraction order**. Only **the first slot `heap[0]`** is guaranteed to hold a best-keyed entry. Extracting subsequent items requires popping and re-heapifying.

## 12. Changing Priorities and Canceling Tasks Are Not as Simple as Dequeue

In practice, waiting tasks may become more urgent, get canceled, or have deadlines updated.

### 12.1. Why Not Mutate Priority Fields Directly Inside a Heap?

Suppose item A sits in the heap with key 5, and its priority changes to 1. Mutating an interior heap element's key directly **without running heap repair** can violate the parent–child invariant. Subsequent **`heapq.heappop`** calls will no longer guarantee returning the best item.

Options for supporting priority updates:

- **Indexed heap with handles (ID → index map):** update key then sift-up/sift-down while updating the position map on every swap. Each update takes **O(log n)**.
- **Lazy invalidation:** mark the old entry as removed, push a fresh entry with the new priority, and skip invalidated entries upon `pop`. Avoids mutating keys in place.
- **Other structures:** choose an ordered set/map, buckets, or specialized structure if operation mix demands it.

### 12.2. Considerations for Lazy Invalidation

A common pattern uses:

~~~text
entry_finder[task_id] -> currently valid entry
heap holds both valid entries and invalidated entries

update(task_id, new_priority):
    mark old entry as REMOVED (if present)
    create new entry with a new sequence
    update entry_finder
    heappush(new entry)

dequeue():
    loop heappop until finding a valid entry
    remove that entry from entry_finder
    return entry
~~~

**Complexity consequences:**

- An **update** costs O(log H) for `heappush`, where H is total physical entries in the heap.
- A single **dequeue** may discard many stale entries before finding a live one, so **each dequeue is no longer guaranteed O(log n) in live item count**.
- Heap memory can exceed live task count due to tombstones; add compaction/rebuilding if updates are frequent.

When updates are common, specify **memory retention**, latency, and tie-breaking semantics for updated items. For instance, after updating priority, does the task count as **newly arrived** at the new level? Issuing a fresh sequence number is a policy choice, not the only answer.

### 12.3. Canceling Middle Items in a FIFO Queue Also Has Cost

FIFO gives O(1) front removal, yet **canceling a specific item in the middle** by ID is not O(1) on a deque or singly linked list. It requires O(n) scanning or an auxiliary tombstone set to skip canceled items. Therefore, **choose your structure for the full operation set**, not just enqueue/dequeue.

## 13. Fairness: Priority Queues Can Cause Starvation

Suppose a queue continuously receives priority-1 tasks while task C at priority 5 waits:

~~~text
Time t0: C(p=5) enters queue.
t1: B1(p=1) arrives and is processed.
t2: B2(p=1) arrives and is processed.
t3: B3(p=1) arrives and is processed.
...
C is still never picked.
~~~

Under **strict priority scheduling**, low-priority tasks can wait indefinitely—never getting served if high-priority traffic keeps arriving. This is **starvation**.

FIFO is simple and fair by **arrival order**, though urgent requests may get stuck behind long jobs. Priority queues serve critical jobs first yet need policies to prevent unfair starvation.

### Strategies to Mitigate Starvation

- **Aging:** boost an item's effective priority the longer it waits. Define the time formula and update mechanism carefully.
- **Multi-level queues:** allocate processing shares across levels by weights or round-robin rather than always draining the highest tier exclusively.
- **Cap urgent admissions:** restrict high-priority tiers by explicit rules or quotas.
- **Deadlines or quotas:** choose keys reflecting service-level deadlines rather than purely static urgency.

**Real-world system note:** A priority queue only picks **the next waiting job**. Interrupting an already-running task to switch immediately to a newly arrived urgent task requires **preemption** and execution-state management, which a standalone priority queue does not provide.

## 14. Applications: BFS Needs FIFO, Dijkstra Needs Distance Priority

Both graph algorithms maintain pending vertices, yet **selection order** determines correctness.

### 14.1. BFS with a FIFO Queue

In an **unweighted** graph, BFS expands vertices by **hop count** from the source. FIFO ensures closer layers are processed before farther ones.

~~~python
from collections import deque


def bfs_hops(graph, start):
    hops = {start: 0}
    pending = deque([start])

    while pending:
        u = pending.popleft()
        for v in graph.get(u, []):
            if v not in hops:
                hops[v] = hops[u] + 1
                pending.append(v)

    return hops


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}
assert bfs_hops(graph, "A") == {"A": 0, "B": 1, "C": 1, "D": 2}
~~~

With V vertices, E edges, an adjacency list, and average O(1) dictionary/set lookups, BFS runs in **O(V + E)** time and **O(V)** auxiliary space.

### 14.2. Dijkstra's Algorithm with a Priority Queue

In a graph with **non-negative edge weights**, Dijkstra repeatedly extracts the vertex with the **smallest tentative distance**. That is **min-priority**, not FIFO.

Consider:

~~~text
A --(10)--> B
|
(1)
v
C --(1)--> B
~~~

Path A → B has **1 edge** with total weight 10. Path A → C → B has **2 edges** with total weight **2**, which is shorter by weight.

Hop-based BFS fails to minimize total weight here. Dijkstra must enqueue candidates keyed by **best known distance** in a priority queue.

~~~python
import heapq


def dijkstra(graph, start):
    distances = {start: 0}
    pending = [(0, start)]  # (distance, vertex)

    while pending:
        distance, u = heapq.heappop(pending)

        # Skip stale entries superseded by a shorter path.
        if distance != distances[u]:
            continue

        for v, weight in graph.get(u, []):
            if weight < 0:
                raise ValueError("Dijkstra requires nonnegative weights")
            candidate = distance + weight

            if v not in distances or candidate < distances[v]:
                distances[v] = candidate
                heapq.heappush(pending, (candidate, v))

    return distances


weighted = {
    "A": [("B", 10), ("C", 1)],
    "B": [],
    "C": [("B", 1)],
}
assert dijkstra(weighted, "A") == {"A": 0, "B": 2, "C": 1}
~~~

This snippet uses **lazy deletion**: a vertex can have multiple entries in the heap, and stale distances are skipped upon `pop`. Vertices here are strings, so tuples compare cleanly on distance ties. For general non-comparable payloads, add **sequence** tie-breakers as in Section 9.

With this lazy-heap variant, a standard general bound is **O((V + E) log(V + E))** as heap entries scale with distance relaxations, and auxiliary space can reach **O(V + E)**. With decrease-key support, textbook Dijkstra cites **O((V + E) log V)**. Exact bounds depend on implementation and graph assumptions.

**Critical precondition:** Standard Dijkstra **is not guaranteed correct** with negative edge weights. A priority queue cannot rescue an algorithm applied outside its preconditions.

## 15. Application: Time-Ordered Event Simulation

A discrete-event simulator schedules events:

~~~text
Event A occurs at t=12
Event B occurs at t= 5
Event C occurs at t= 9
~~~

If all sit in the pending collection having been created in order A, B, C:

- **FIFO:** processes A, then B, then C — **violates chronological order**.
- **Min-priority queue keyed by timestamp:** processes B (t=5), C (t=9), A (t=12).

~~~python
events = StableMinPriorityQueue()
events.enqueue("A", priority=12)
events.enqueue("B", priority=5)
events.enqueue("C", priority=9)

assert [events.dequeue() for _ in range(3)] == ["B", "C", "A"]
~~~

When two events share the same timestamp, **sequence** preserves submission order. If the application requires a different tie-breaker—such as processing "cancel" before "execute"—encode that explicitly in the priority key rather than relying blindly on insertion order.

## 16. When to Choose FIFO vs. Priority Queue

### Choose FIFO When:

- Arrival order is paramount: first come, first served.
- Newer items should never "cut in line" ahead of waiting ones.
- Simple design and O(1) enqueue/dequeue with an appropriate backing structure are preferred.
- The algorithm requires layer-by-layer expansion like unweighted BFS.

### Choose a Priority Queue When:

- Items with the best key must go first regardless of arrival time.
- Scheduling depends on urgency, deadlines, tentative distances, or event timestamps.
- O(log n) insert/extract with a binary heap is acceptable.
- Tie-breaking, fairness, and priority-update/cancellation policies are well-defined.

### When Neither Alone Suffices

Systems may combine **multiple FIFO queues, one per priority tier**, or round-robin scheduling with quotas. If operations at both ends are needed arbitrarily, a **deque** fits better. If both min and max must be extracted simultaneously, consider a **double-ended priority queue** or dual-extremum structure.

**Deciding question:** "Which element must run next—by **arrival time** or by **priority key**?" Answer that before choosing storage.

## 17. Common Misconceptions and Mistakes

1. **"A priority queue still serves in arrival order."** False. It selects by priority key; FIFO applies to ties only when stability is explicitly implemented.
2. **"A heap is a sorted list."** Wrong. A heap enforces only the parent–child property with the extremum at the root, not full array sorting.
3. **"Using a deque gives you a priority queue."** Wrong. A deque offers two-ended access; it never selects by priority keys.
4. **"Higher priority numbers always go first."** False. Min-priority vs. max-priority is an application choice.
5. **"`heapq` automatically preserves arrival order on equal priorities."** False. With `(priority, name)`, ties break by `name`; non-comparable payloads raise errors.
6. **"Inserting a high-priority item preempts running work."** False. Preemption requires separate scheduler and execution control.
7. **"Extracting min from a heap is O(1) because min is at `heap[0]`."** Only **peek is O(1)**; **`pop`** must restore the heap in O(log n).
8. **"You can mutate an item's priority inside a heap without repairing it."** Unsafe; breaks the heap invariant.
9. **"Dijkstra is just BFS with a heap instead of a deque."** Incomplete. Dijkstra relaxes weighted edges under non-negative weights; swapping structures without matching algorithm logic and preconditions fails.
10. **"A priority queue is always fairer than FIFO."** False. Strict priority can starve low-priority tasks indefinitely.
11. **"Identical payloads collapse into one item."** Not necessarily. A multiset-style priority queue keeps each enqueue distinct and extracts all copies.
12. **"O(1) dequeue means O(1) task execution."** False. Retrieving an item from the queue is separate from **executing** that task.

## 18. Minimal Test Suite to Verify the Contract

Useful edge cases:

- **Empty queue:** peek/dequeue must error or fail explicitly; never return non-existent data.
- **Single item:** peek leaves size unchanged; dequeue returns that item and leaves empty.
- **Duplicate priorities:** a stable priority queue preserves arrival order among equal priorities.
- **Late urgent arrival:** a priority queue can promote it ahead; FIFO must not reorder.
- **Duplicate payloads:** two distinct insertions survive and extract twice.
- **Order and count:** every successful enqueue increments size by 1; every successful dequeue decrements by 1.

~~~python
def verify_stable_priority_queue():
    pq = StableMinPriorityQueue()
    assert pq.is_empty()

    for operation in (pq.peek, pq.dequeue):
        try:
            operation()
        except IndexError:
            pass
        else:
            raise AssertionError("Expected IndexError for empty queue")

    payload = {"id": 1}  # dicts cannot be compared with < against other dicts.
    pq.enqueue(payload, 2)
    pq.enqueue({"id": 2}, 2)
    pq.enqueue({"id": 3}, 1)
    assert len(pq) == 3

    assert pq.peek() == {"id": 3}
    assert len(pq) == 3
    assert pq.dequeue() == {"id": 3}
    assert pq.dequeue() == {"id": 1}
    assert pq.dequeue() == {"id": 2}
    assert pq.is_empty()


verify_stable_priority_queue()
~~~

Using **`dict`** payloads proves that the **`sequence`** field avoids comparing payloads lacking natural ordering. These tests verify the illustrative class's contract; they **do not replace** load testing, allocation failure tests, unusual key comparisons, or concurrency testing in production systems.

## 19. Self-Check

**Question 1.** How do an ordinary queue and a priority queue differ in selecting which element to dequeue?

**Question 2.** A(p=3), B(p=1), C(p=5), D(p=1) arrive in order. Write the removal order for FIFO and for a **stable** min-priority queue.

**Question 3.** If B and D share the same priority in a priority queue without a stability guarantee, must B always precede D?

**Question 4.** Why isn't a **deque** automatically a priority queue, even though it can add/remove at both ends?

**Question 5.** State the parent–child invariant of a **binary min-heap**. Must the heap array be fully sorted in ascending order?

**Question 6.** With n items, what are insert, peek, and extract-min times for a binary heap? Why isn't extract-min O(1)?

**Question 7.** In Python, adding **`sequence`** to `(priority, sequence, payload)` solves which two issues?

**Question 8.** What is the complexity drawback of implementing a FIFO queue using a Python list with **`append(x)`** and **`pop(0)`**?

**Question 9.** A priority queue holds 1,000 tasks while high-priority tasks keep arriving nonstop. What can happen to low-priority tasks, and how can this risk be reduced?

**Question 10.** Why does **BFS** use a FIFO queue for shortest hop distances, while **Dijkstra** uses a min-priority queue for non-negative weights?

**Question 11.** A task is currently running. Does inserting a more urgent task into the priority queue automatically interrupt the running task?

**Question 12.** When updating a heap item's priority, why shouldn't you overwrite its key in place and immediately call `heappop`?

**Question 13.** Given priorities 4, 2, 8, 1, 3, in what order does a min-priority queue extract them? A FIFO queue?

**Question 14.** Name a workload where an unsorted list can beat a heap for a priority queue, and explain why.

**Question 15.** In an event simulator, an earlier-created event has timestamp t=20 while a later-created event has t=5. Should you pick FIFO or a time-keyed min-priority queue? Why?

<details>
<summary>Answer Hints</summary>

1. FIFO picks the **earliest-arriving** waiting item; a priority queue picks the item with the **best priority key** under its min/max policy.
2. FIFO: **A, B, C, D**. Stable min-priority: **B, D, A, C**.
3. **No**. Without a chronological tie-breaking rule, equal-priority items can be extracted in another order.
4. A deque supports operations at both ends as directed by the caller; it has no contract to pick the best key across the whole collection.
5. Parent key **≤ child keys**. The whole heap array need not be ascending; only the root is guaranteed minimal.
6. Insert **O(log n)**, peek **O(1)**, extract-min **O(log n)**. After removing the root, the last element moves to the root and sifts down to restore the heap.
7. Preserves **FIFO on priority ties** and prevents Python from trying to compare non-orderable **payloads**.
8. **`pop(0)`** is typically **O(n)** due to shifting remaining items; `deque.popleft()` is O(1).
9. Low-priority tasks can suffer **starvation**. Mitigate with **aging**, quotas, multi-level queues, or fair scheduling shares.
10. BFS expands by edge-count layers; Dijkstra selects the minimum tentative weighted distance to handle non-negative edge weights properly.
11. **No**. A priority queue only governs the next selection; interrupting active execution requires separate **preemption** logic.
12. Mutating in place can break the parent–child invariant; repair via sift-up/down, or push a fresh entry while tombstoning the old one.
13. Min-priority: **1, 2, 3, 4, 8**. FIFO: **4, 2, 8, 1, 3**.
14. If insertions occur massively while min extractions almost never run, O(1) append to an unsorted list can pay off, paying O(n) only on rare extractions.
15. **Min-priority queue** keyed by event timestamp, so t=5 runs before t=20. Arrival-time FIFO fails to preserve chronological event times.

</details>

## Key Takeaways

An **ordinary queue** obeys **FIFO**, selecting the earliest-arriving element. A **priority queue** selects by **priority key**; whether equal-priority items follow arrival order depends on an explicit **stability contract**. A **deque** provides double-ended operations, while a **binary heap** is a common priority-queue implementation—not synonymous with the ADT itself.

With proper representations, FIFO enqueue/dequeue can run in **O(1)**; binary heap insert/extract-min typically run in **O(log n)** with **O(1)** peek-min. Choosing the right structure starts from the **required processing order**, followed by invariants, memory cost, latency, tie handling, priority updates, and system fairness.
