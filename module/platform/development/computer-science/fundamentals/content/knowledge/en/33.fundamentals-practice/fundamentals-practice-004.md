# Comparing Two Data Structures Under the Same Practical Workload

A data structure cannot be evaluated merely by asking "which one is faster?". Given the same dataset, **which operations are performed most frequently** and **how the data size changes** determine the right structure. A choice that excels at index-based access can perform poorly when repeatedly removing elements from the front.

In the **Fundamentals Practice** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, we conduct a fair comparison: using **two different data structures to solve the same problem, with the same operations and the same expected outputs**, then analyzing correctness, time, memory, and usage scenarios. This way of thinking connects algorithms, data structures, and complexity to how real programs store and process information.

This practice uses Python's **`list` (dynamic array)** and **`collections.deque` (double-ended queue)**. Both are built into the standard library, offer different interfaces, and can store an ordered sequence of requests.

## 1. Problem: Support Request Queue

Suppose a technical support system receives request tickets. Each ticket has a **unique ID** and a **short summary**. New tickets are placed at the back of the queue; agents pick up the longest-waiting pending ticket first. While waiting, a user can cancel a ticket, and operations staff can look up a ticket by ID or inspect a ticket at any position.

The default processing rule is **FIFO — First In, First Out**, after excluding canceled tickets.

| Required Operation | Name in Example | Result and State Change |
|---|---|---|
| Add new ticket | `enqueue(ticket)` | Appends ticket to the **back** of the sequence |
| Take next ticket | `dequeue()` | Removes and returns the ticket at the **front**; returns `None` if empty |
| Inspect next ticket | `peek()` | Returns the front ticket **without removing** it; returns `None` if empty |
| Lookup by ID | `find_by_id(id)` | Returns the matching ticket or `None` |
| Cancel by ID | `cancel(id)` | Removes the waiting ticket and returns `True`; returns `False` if not found |
| Inspect by position | `get_at(i)` | Returns ticket at 0-based index `i`; invalid index raises `IndexError` |
| List queue | `ids()` | Returns list of ticket IDs in current order |

**Precondition:** ticket IDs are unique among waiting tickets; the system generates IDs or checks duplicates before calling `enqueue`. In this example, `cancel` operates only on the **waiting queue**, not on tickets already picked up by an agent. If a product needs to handle duplicate IDs or cancel in-progress tickets, the contract must be extended separately.

Distinguish an **abstract data type** (ADT) from a **data structure**: FIFO is the behavioral rule of a queue; `list` and `deque` are two ways to store and implement that behavior. Producing **the same correct results** does not mean two implementations have the same cost.

## 2. The Two Structures Compared

### 2.1. `list` — Dynamic Array

A Python `list` stores a contiguous sequence of **object references**, supporting direct index access. When adding an element exceeds spare capacity, the reference buffer may be reallocated with greater capacity.

~~~python
tickets = []
tickets.append("T01")         # ["T01"]
tickets.append("T02")         # ["T01", "T02"]
first = tickets.pop(0)        # "T01"; leaves ["T02"]
~~~

In this example, `append` at the back is convenient. However, `pop(0)` must shift all remaining elements toward the front to keep indices contiguous: the element formerly at index 1 becomes index 0, and so on. Thus removing from the front costs **O(n)** when the queue holds n elements.

The main advantage of `list` is that `tickets[i]` reads an element at any index in **O(1)**. This is advantageous when business logic frequently accesses elements by position.

### 2.2. `deque` — Double-Ended Queue

`collections.deque` is designed for efficient insertion and removal at **both ends**. In common Python implementations, it uses internal blocks of storage, so `deque` should not be equated with a textbook node-by-node linked list implementation.

~~~python
from collections import deque

tickets = deque()
tickets.append("T01")         # deque(["T01"])
tickets.append("T02")         # deque(["T01", "T02"])
first = tickets.popleft()     # "T01"; leaves deque(["T02"])
~~~

`popleft()` removes the front element in **O(1)**; the structure does not shift the entire remaining sequence. `deque` still supports `tickets[i]`, but accessing positions in the **middle of the sequence** may require traversing multiple blocks and has **O(n)** worst-case complexity. Positions near either end are usually accessed more efficiently.

**Note:** this evaluation compares **two specific Python structures**. You cannot conclude that "every array-backed structure takes O(n) to dequeue": a **circular buffer** using an array with head/tail indices can achieve amortized O(1) enqueue/dequeue if implemented appropriately.

## 3. Tracing the Same Event Sequence

Start with an empty queue. Tickets T01, T02, T03, T04 have unique IDs. Both structures must produce the exact state table below. The **leftmost** element is the ticket about to be served.

| Step | Operation | Return Value | Remaining IDs After Operation |
|---|---|---|---|
| 0 | Init | — | `[]` |
| 1 | `enqueue(T01)` | — | `[T01]` |
| 2 | `enqueue(T02)` | — | `[T01, T02]` |
| 3 | `enqueue(T03)` | — | `[T01, T02, T03]` |
| 4 | `peek()` | `T01` | `[T01, T02, T03]` |
| 5 | `find_by_id("T02")` | `T02` | `[T01, T02, T03]` |
| 6 | `cancel("T02")` | `True` | `[T01, T03]` |
| 7 | `enqueue(T04)` | — | `[T01, T03, T04]` |
| 8 | `get_at(1)` | `T03` | `[T01, T03, T04]` |
| 9 | `dequeue()` | `T01` | `[T03, T04]` |
| 10 | `dequeue()` | `T03` | `[T04]` |
| 11 | `dequeue()` | `T04` | `[]` |
| 12 | `dequeue()` | `None` | `[]` |
| 13 | `cancel("T02")` | `False` | `[]` |

This table gives us an **implementation-independent golden reference**. After step 6, T02 is canceled, so the served order is T01, T03, T04. Choosing `list` or `deque` must not alter this order.

Two properties must always hold after every operation:

1. **Ordering:** the current sequence contains exactly those tickets added and neither served nor canceled, in the order they were added.
2. **Consistent observation:** `peek()` must match the ticket returned by an immediately following `dequeue()` if no queue-mutating operation occurs in between.

These are **business-state invariants**; they can be used to verify the correctness of both implementations.

## 4. Complexity Comparison Table for the Same Operations

Let **n** be the number of tickets currently in the queue. The table assumes `find_by_id` and `cancel` scan linearly since no separate lookup index exists yet; `get_at` receives a valid index.

| Operation | `list` (dynamic array) | `deque` | Explanation |
|---|---|---|---|
| `enqueue` at back | **O(1) amortized** | **O(1)** | `list` occasionally resizes memory; `deque` is built for front/back appends |
| `dequeue` at front | **O(n)** | **O(1)** | `list.pop(0)` shifts elements; `deque.popleft()` avoids shifting the whole sequence |
| `peek` front | **O(1)** | **O(1)** | Only reads the front element |
| `find_by_id` | **O(n)** | **O(n)** | Linear scan until matching ID is found |
| `cancel` by ID | **O(n)** | **O(n)** | Must locate ticket; deleting from the middle can also take linear time |
| `get_at(i)` | **O(1)** | **O(n) worst case** | Dynamic array supports direct indexing; `deque` middle access is slower |
| `ids()` full traversal | **O(n)** | **O(n)** | Must read all n IDs to build the result list |
| `len` | **O(1)** | **O(1)** | Both structures track item count |
| Memory for n items | **O(n)** | **O(n)** | Layout and memory constants depend on implementation |

**Amortized** means an individual `append` on a `list` occasionally takes O(n) to grow storage, yet the average cost across many consecutive appends remains O(1). Do not confuse "amortized" with "worst-case O(1) on every single call".

The two operations that shift the decision most strongly are:

- If **front removals** are frequent, `deque` has the complexity advantage.
- If **random-position reads** are frequent, `list` has the complexity advantage.

Big-O notations describe scaling trends as data grows, not absolute speeds across every run. Actual runtime also depends on queue length, memory allocation, cache effects, Python version, and per-ticket processing cost.

### An Illustrative Calculation

Suppose a `list` queue initially holds **10,000** tickets, followed by **1,000** consecutive `pop(0)` calls with no additions. Counting references shifted left, the first call shifts 9,999 references; the last shifts 9,000 references. The total is:

```text
9,999 + 9,998 + ... + 9,000
= 1,000 × (9,999 + 9,000) / 2
= 9,499,500 reference shifts
```

This is a **model-level shift count**, not measured seconds. With `deque.popleft()`, front removals do not trigger shifting the remaining sequence. The more frequent front removals are on long queues, the more this difference matters.

## 5. Implementing Two Versions with the Same Interface

For a fair comparison, we use the same ticket type, contract, and method names. The example below targets Python **3.10 and newer**.

~~~python
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    summary: str


class ListTicketQueue:
    def __init__(self) -> None:
        self.items: list[Ticket] = []

    def enqueue(self, ticket: Ticket) -> None:
        self.items.append(ticket)

    def dequeue(self) -> Ticket | None:
        if not self.items:
            return None
        return self.items.pop(0)

    def peek(self) -> Ticket | None:
        return self.items[0] if self.items else None

    def find_by_id(self, ticket_id: str) -> Ticket | None:
        for ticket in self.items:
            if ticket.ticket_id == ticket_id:
                return ticket
        return None

    def cancel(self, ticket_id: str) -> bool:
        for index, ticket in enumerate(self.items):
            if ticket.ticket_id == ticket_id:
                del self.items[index]
                return True
        return False

    def get_at(self, index: int) -> Ticket:
        if index < 0 or index >= len(self.items):
            raise IndexError("Index out of queue bounds")
        return self.items[index]

    def ids(self) -> list[str]:
        return [ticket.ticket_id for ticket in self.items]


class DequeTicketQueue:
    def __init__(self) -> None:
        self.items: deque[Ticket] = deque()

    def enqueue(self, ticket: Ticket) -> None:
        self.items.append(ticket)

    def dequeue(self) -> Ticket | None:
        if not self.items:
            return None
        return self.items.popleft()

    def peek(self) -> Ticket | None:
        return self.items[0] if self.items else None

    def find_by_id(self, ticket_id: str) -> Ticket | None:
        for ticket in self.items:
            if ticket.ticket_id == ticket_id:
                return ticket
        return None

    def cancel(self, ticket_id: str) -> bool:
        ticket = self.find_by_id(ticket_id)
        if ticket is None:
            return False
        self.items.remove(ticket)
        return True

    def get_at(self, index: int) -> Ticket:
        if index < 0 or index >= len(self.items):
            raise IndexError("Index out of queue bounds")
        return self.items[index]

    def ids(self) -> list[str]:
        return [ticket.ticket_id for ticket in self.items]
~~~

Notable details:

- **Do not use `pop()` in `ListTicketQueue.dequeue`:** `pop()` defaults to removing from the **back**, yielding LIFO behavior (last in, first out). To preserve FIFO on a `list`, `pop(0)` is required.
- **Do not use `deque.pop()` instead of `popleft()`:** the two ends of a `deque` have different meanings for queue order.
- **Check for emptiness before popping:** `pop(0)` on an empty list and `popleft()` on an empty deque both raise exceptions; our business contract requires returning `None`.
- **Consistent valid indices:** Python permits negative indices on both structures, but our `get_at` contract accepts only 0 through n − 1, so both implementations explicitly reject negative indices.
- **Cancel by ID:** with `deque`, `find_by_id` followed by `remove` may scan the sequence twice; total complexity remains O(n). The `list` version finds the element during a single scan and deletes at the found index.

In this example `Ticket` is immutable (`frozen=True`) so ticket fields cannot change accidentally. Both queues store **references** to tickets; `deque` does not automatically deep-copy tickets. We assume `ticket_id` is unique; neither class checks duplicates in `enqueue` yet.

## 6. Verifying Results of Both Structures on the Same Scenario

We can turn the trace table from Section 3 directly into assertions for both versions. The code below **continues** from the definitions in Section 5:

~~~python
def run_scenario(queue_class: type) -> list[str]:
    queue = queue_class()

    t01 = Ticket("T01", "Cannot log in")
    t02 = Ticket("T02", "Need password reset")
    t03 = Ticket("T03", "Not receiving email")
    t04 = Ticket("T04", "Need transaction history")

    assert queue.dequeue() is None
    queue.enqueue(t01)
    queue.enqueue(t02)
    queue.enqueue(t03)

    assert queue.peek() == t01
    assert queue.find_by_id("T02") == t02
    assert queue.cancel("T02") is True

    queue.enqueue(t04)
    assert queue.ids() == ["T01", "T03", "T04"]
    assert queue.get_at(1) == t03

    served = []
    served.append(queue.dequeue().ticket_id)  # T01
    served.append(queue.dequeue().ticket_id)  # T03
    served.append(queue.dequeue().ticket_id)  # T04

    assert queue.dequeue() is None
    assert queue.peek() is None
    assert queue.cancel("T02") is False
    assert queue.ids() == []
    return served


expected = ["T01", "T03", "T04"]

assert run_scenario(ListTicketQueue) == expected
assert run_scenario(DequeTicketQueue) == expected
~~~

Both expected result sequences equal `["T01", "T03", "T04"]`. This is **behavioral testing**: it demonstrates that both versions satisfy the chosen steps on success, not that they have equal runtimes or are bug-free on all inputs.

Additional common failure points to test:

| Test Case | Expected Result for Both |
|---|---|
| Empty queue: `peek()`, `dequeue()` | Both return `None` |
| Single-ticket queue: `dequeue()` | Returns that ticket; queue becomes empty |
| Cancel front, middle, or back ticket | Exact ticket removed; order of remaining tickets preserved |
| Cancel non-existent ID | Returns `False`; state unchanged |
| Lookup non-existent ID | Returns `None`; state unchanged |
| `get_at(0)` when non-empty | Returns front element |
| `get_at(-1)`, `get_at(n)` | Both raise `IndexError` per chosen contract |
| Enqueue then cancel a ticket | Queue returns to state prior to adding that ticket |
| Multiple consecutive tickets | Served order matches insertion order, minus canceled tickets |

A stronger test generates many small valid command sequences, feeds them to **both** versions, and compares return values and `ids()` after each step. However, two versions sharing the same bug could still agree; keep an **independent behavioral specification** like the Section 3 table and FIFO invariants.

## 7. Choosing a Structure Based on Practical Operation Mix

Suppose over a time window there are **100,000 operations** on the queue. The numbers below are **hypothetical scenarios for analysis**, not measurements from a live system.

| Scenario | Dominant Operation Mix | Expected Bottleneck | Suitable Choice |
|---|---|---|---|
| A. Continuous call-center intake | 45% back enqueue, 45% front dequeue; 10% peek/find | `list.pop(0)` costs O(n) as queue grows | **`deque`** |
| B. Position-based viewer & editor | 80% `get_at(i)`, 15% back enqueue, 5% front dequeue | Middle access on `deque` costs O(n) | **`list`** |
| C. Frequent cancellation by ID | 60% `find_by_id` or `cancel`; 40% enqueue/dequeue | Both versions scan linearly in O(n) | **Revisit indexing strategy**, switching `list` to `deque` alone is insufficient |

Operation proportions are **not the whole story**. You also need to know:

- **How large does n typically get?** O(n) front removal on a tiny 1-element list differs greatly from hundreds of thousands of elements.
- **Which operations lie on the critical path?** If taking the next ticket must respond fast, prioritize lowering `dequeue` cost.
- **How frequent are ID lookup and cancellation?** When lookup by ID dominates, a `dict` index enables fast average lookup, yet **maintaining order and deleting from the queue still require careful design**. Adding a `dict` without changing deletion does not automatically make `deque.remove` O(1).
- **Memory and runtime environment:** both require O(n) memory for references, though memory overhead, fragmentation, cache locality, and Python version can affect real results.

### When Requirements Conflict

If you simultaneously need efficient FIFO, arbitrary-index access, and fast cancellation by ID, optimizing everything with only a `list` or only a `deque` is difficult. A larger design might combine a queue with an ID map, or mark canceled tickets and skip them upon dequeue (**lazy deletion**). Lazy deletion requires cleanup rules for stale tickets and memory management, so it must be evaluated separately.

The scope of this lesson remains **comparing the two selected structures**. Hybrid solutions are an extension path when requirements exceed the strengths of either alone.

## 8. Empirical Measurement Without Confusing It with Theory

Once **identical behavior** is confirmed, you can measure dequeue cost with the same size and operation count. Data preparation must lie **outside** the timed interval so ticket creation cost does not pollute the comparison.

~~~python
from time import perf_counter


def measure_dequeues(queue_class: type, n: int, times: int) -> float:
    queue = queue_class()
    for i in range(n):
        queue.enqueue(Ticket(f"T{i}", "demo"))

    start = perf_counter()
    for _ in range(times):
        queue.dequeue()
    return perf_counter() - start


n = 10_000
times = 3_000

for cls in (ListTicketQueue, DequeTicketQueue):
    elapsed = measure_dequeues(cls, n, times)
    print(cls.__name__, f"{elapsed:.6f} s")
~~~

**How to interpret results:**

1. Both structures are initialized with the same n tickets and undergo the same number of dequeues; only the dequeue loop is inside the measured span.
2. Repeat measurements multiple times in the same environment, vary n, and compare trends; a very small single measurement is noisy.
3. Do not derive a fixed speed number from Big-O. O(1) and O(n) do not specify exact runtime in seconds.
4. When applying measurements to a real application, weigh lookup/cancel cost, data volume, concurrent load, and memory constraints. Those factors can change the decision.

For example, if increasing n causes `list.pop(0)` duration to grow with queue length, that matches the O(n) analysis. `deque.popleft()` cost is typically steadier for the same measurement, though practical stability must still be confirmed with measured data.

## 9. Common Comparison Mistakes

**Mistake 1 — Changing behavior and concluding a structure is faster.** Using `list.pop()` from the back against `deque.popleft()` from the front may look fast, but it turns FIFO into LIFO. Performance comparisons are valid only when **the business contract is identical**.

**Mistake 2 — Testing only multi-ticket queues.** Failing to test an empty queue can let `dequeue` raise an exception instead of returning `None`; omitting a single-ticket queue lets index-boundary bugs slip through.

**Mistake 3 — Calling every `deque` operation O(1).** Operations at both ends are fast, but ID lookup, arbitrary deletion, and middle indexing can still be O(n).

**Mistake 4 — Assuming adding a `dict` makes all operations O(1).** A lookup map enables fast average keyed lookup, but it does not automatically solve FIFO ordering and physical removal from an ordered sequence.

**Mistake 5 — Concluding from a single measurement.** Differences of a few microseconds can be noise from the environment; do not skip structural analysis, scaling n, and repeated trials.

**Mistake 6 — Ignoring duplicates or invalid inputs.** If the same ticket ID is added twice, should `cancel(id)` remove one or all? This lesson specifies unique IDs; real applications must validate or define a different policy.

## 10. Practice Exercises

### Exercise 1 — Command Sequence Analysis

Starting with an empty queue, execute in order: `enqueue(A)`, `enqueue(B)`, `enqueue(C)`, `dequeue()`, `enqueue(D)`, `cancel(C)`, `peek()`, `dequeue()`. Build a state table after each step and state what **the two dequeue calls** return. Must both implementations produce the same answer?

### Exercise 2 — Shifting Operation Proportions

You have a very long queue. In the next 10,000 operations, 9,000 are front dequeues and 1,000 are back enqueues. Choose `list` or `deque` and justify using the complexity table. Then suppose the application shifts to 9,000 `get_at` calls in the middle and only 1,000 back enqueues: does your choice change?

### Exercise 3 — Spotting a FIFO Bug

A programmer writes:

~~~python
pending = ["A", "B", "C"]
next_ticket = pending.pop()
~~~

State what `next_ticket` is, why it violates FIFO, and fix it in one line while still using `list`. If switching to `deque`, which method should be used?

### Exercise 4 — Specifying Edge Cases

Write at least six independent test cases for `cancel`, `dequeue`, and `get_at`, covering empty queue, single element, not found, canceling a middle ticket, negative index, and index equal to element count. For each case, state initial state, operation, expected return value, and final state.

### Exercise 5 — Extending Design Thinking

New requirement: 70% of operations look up by ticket ID, 20% cancel by ID, 10% FIFO. Why does merely replacing `list` with `deque` fail to address the main cost? Suggest a hybrid data structure approach and at least one risk that must be handled.

### Solution Hints

**Exercise 1:** States are `[A]`, `[A,B]`, `[A,B,C]`, `[B,C]`, `[B,C,D]`, `[B,D]`, `[B,D]`, `[D]`. The two `dequeue()` calls return **A** and **B**; `peek()` returns B without removing it. Both structures must yield the same results.

**Exercise 2:** For a long queue with many front removals, choose **`deque`** because `popleft()` is O(1) while `list.pop(0)` is O(n). When most operations are middle index reads, `list` is more suitable because `list[i]` is O(1) while `deque` middle access can be O(n).

**Exercise 3:** `pending.pop()` returns **C**, the most recently arrived element, violating FIFO. With `list`, use `pending.pop(0)`; with `deque`, use `pending.popleft()`. Before calling directly, check for emptiness if the contract specifies returning `None`.

**Exercise 4:** Six example cases: (1) empty/`dequeue()` → `None`, remains empty; (2) `[A]`/`dequeue()` → A, leaves `[]`; (3) `[A]`/`cancel("Z")` → `False`, remains `[A]`; (4) `[A,B,C]`/`cancel("B")` → `True`, leaves `[A,C]`; (5) `[A]`/`get_at(-1)` → `IndexError`, state unchanged; (6) `[A,B]`/`get_at(2)` → `IndexError`, state unchanged.

**Exercise 5:** Both structures scan in O(n) to search by ID. You can pair an **ID → ticket lookup map** for fast average ID lookup with a queue preserving service order. One risk is that when canceling by ID, data in the map and elements still inside the queue can go out of sync; the design needs deletion rules or cancellation markers skipped during dequeue.

## 11. Checklist Before Choosing a Data Structure

| Question | What Is Needed |
|---|---|
| Do both versions share the same contract? | Identical inputs, outputs, empty handling, errors, and ordering rules |
| Which operations occur most often? | Proportions of enqueue, dequeue, ID lookup, cancel, and positional reads |
| Has n been characterized? | Small, medium, large scale, and peak-load scenarios |
| Have per-operation costs been analyzed? | Big-O table noting amortized average case and worst case |
| Has behavior been tested? | Same scenario, same FIFO outputs, including empty and edge cases |
| Measured in a suitable environment? | If performance matters, repeated measurements with representative volume and data |
| Does any O(n) operation run too frequently? | If so, evaluate supplementary indexes or another structure |
| Are assumptions documented? | Unique ticket IDs, cancellation handling, valid indices, and service order |

**Practice conclusion:** for workloads serving items in arrival order with frequent front removals, **`deque` is usually better suited than `list`**. For workloads dominated by positional lookups, **`list` has a clear advantage**. The method matters more than the structure name: **define the contract → specify the same operations → trace results → analyze Big-O → test edge cases → measure on realistic workloads**. This approach carries over directly when comparing arrays vs. linked lists, hash tables vs. search trees, or queues vs. priority queues.
