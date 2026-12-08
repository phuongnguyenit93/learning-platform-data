# Practice Implementing the Same Abstract Data Type Using Multiple Structures

In the **Verification and Practice** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we practice choosing and verifying data structures based on operation contracts, invariants, and time and memory complexity. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while helping evaluate which structure fits each problem.

An **Abstract Data Type** (*ADT*) describes what data means and which operations users may perform. An ADT does not mandate a specific internal storage layout. The same queue can be implemented using a circular array, a linked list, or two stacks. All implementations must provide identical observable behavior, even though they maintain different internal invariants and incur different costs.

This practical guide uses a queue as a running example. We specify its contract, implement three representations, analyze costs, and build differential tests to catch discrepancies. At the end, we apply the same methodology to stacks, priority queues, and sets.

## 1. Start from the ADT Contract

A queue is a data structure following the **FIFO** (*First In, First Out*) principle: elements added earlier are removed earlier. Users of a queue do not need to know whether elements reside in an array, nodes, or two stacks.

A simple contract can include:

| Operation | Meaning | Outcome |
|---|---|---|
| **enqueue(x)** | Add x to the back of the queue | No return value, or returns success status |
| **dequeue()** | Retrieve and remove the front element | Front element; signals empty if the queue has no elements |
| **peek()** | Inspect the front element without removing it | Front element; signals empty if the queue is empty |
| **isEmpty()** | Check whether the queue is empty | Boolean |
| **size()** | Count current elements | Non-negative integer |

Before writing code, decide behavior when the queue is empty. For instance, `dequeue` and `peek` can return `Option/Maybe`, throw an exception, or return a status-value pair. Never use a special value like `-1` as an empty marker if `-1` can also be a valid element.

In this lesson, we assume both retrieval operations return `Option<T>`: `Some(x)` if an element exists and `None` if empty. The queue allows duplicate elements and preserves insertion order.

The contract must also clarify:

- `peek` does not mutate the queue.
- `dequeue` decreases `size` by exactly one on success.
- `enqueue(x)` increases `size` by exactly one.
- Once empty, `isEmpty()` returns `true` and `size()` equals 0.
- If the API supports `clear()`, it resets the queue to empty.

The contract serves as the standard for comparing implementations. If each version handles empty queues or duplicate elements differently, we are no longer comparing the same ADT.

## 2. Separate the Interface from Representations

We can define a common interface:

~~~text
interface Queue<T>:
    enqueue(value: T)
    dequeue() -> Option<T>
    peek() -> Option<T>
    isEmpty() -> Boolean
    size() -> Integer
~~~

Every implementation must expose these operations. Queue callers depend only on the interface; each implementation decides how data is stored.

For example, client code can write:

~~~text
q.enqueue("A")
q.enqueue("B")
q.enqueue("C")

q.dequeue()  // Some("A")
q.peek()     // Some("B")
q.size()     // 2
~~~

This code stays unchanged whether `q` is instantiated as `CircularArrayQueue`, `LinkedQueue`, or `TwoStackQueue`.

That is a major benefit of ADTs: you can swap representations to suit a workload without forcing every call site to understand internal storage. However, if an API leaks internal nodes, array indices, or pointers, changing implementations breaks encapsulation.

## 3. Approach 1: Queue with a Circular Array

### Idea

If you use a plain array and shift every element toward the front after each `dequeue()`, removing an element can cost O(n). You avoid shifting by treating the array as a ring.

Store:

- `buffer`: storage array of size `capacity`.
- `head`: index of the front queue element.
- `count`: current number of elements.

The back index for writing a new element is computed as:

\[
tail = (head + count) \bmod capacity
\]

After removing the front element, update:

\[
head = (head + 1) \bmod capacity
\]

Tracking `count` cleanly separates an empty queue (`count = 0`) from a full queue (`count = capacity`), even when `head` and `tail` share the same index.

### Invariants

The circular array must maintain:

1. `0 <= count <= capacity`.
2. `capacity > 0`.
3. If non-empty, the front element sits at `buffer[head]`.
4. Logical queue elements occupy `count` consecutive circular slots starting from `head`.
5. `size()` always equals `count`.

### Pseudocode

~~~text
class CircularArrayQueue<T>:
    buffer = new array(capacity)
    head = 0
    count = 0

    size():
        return count

    isEmpty():
        return count == 0

    enqueue(x):
        if count == capacity:
            grow()

        tail = (head + count) mod capacity
        buffer[tail] = x
        count = count + 1

    peek():
        if count == 0:
            return None
        return Some(buffer[head])

    dequeue():
        if count == 0:
            return None

        value = buffer[head]
        buffer[head] = EMPTY_SLOT
        head = (head + 1) mod capacity
        count = count - 1

        if count == 0:
            head = 0

        return Some(value)
~~~

`EMPTY_SLOT` here is an internal marker to drop references or mark the slot vacant. If type `T` permits storing any value including `null`, empty slots must be tracked separately or managed via `count`; never confuse a valid `null` element with an empty slot.

### Growing Capacity

When the queue fills, expand capacity—typically doubling. Copy elements in logical order starting from `head` into index 0 of the new array:

~~~text
grow():
    newCapacity = max(1, capacity * 2)
    newBuffer = new array(newCapacity)

    for i from 0 to count - 1:
        oldIndex = (head + i) mod capacity
        newBuffer[i] = buffer[oldIndex]

    buffer = newBuffer
    capacity = newCapacity
    head = 0
~~~

Copying takes O(n), though it does not happen on every insertion. With exponential growth, `enqueue` costs O(1) amortized across a sequence of operations. Any individual `enqueue` that triggers a resize still costs O(n).

### State Trace Example

Suppose the array has capacity 5:

~~~text
Initially:
buffer = [ _, _, _, _, _ ]
head = 0, count = 0

enqueue(A), enqueue(B), enqueue(C):
buffer = [ A, B, C, _, _ ]
head = 0, count = 3

dequeue() returns A:
buffer = [ _, B, C, _, _ ]
head = 1, count = 2

enqueue(D), enqueue(E), enqueue(F):
buffer = [ F, B, C, D, E ]
head = 1, count = 5
Logical order: B -> C -> D -> E -> F
~~~

The physical array is not laid out left-to-right, yet logical order remains uniquely determined by `head` and `count`.

## 4. Approach 2: Queue with a Singly Linked List

### Idea

Each node holds a value and a `next` pointer. The queue maintains two pointers:

- `head`: first node, where `dequeue` removes elements.
- `tail`: last node, where `enqueue` appends new nodes.

Maintaining both pointers avoids traversing the whole list on back insertions or front removals.

### Invariants

1. Queue is empty iff `head == null` and `tail == null`.
2. When non-empty, both `head` and `tail` are non-null.
3. `tail.next == null`.
4. Following `next` from `head` reaches `tail`.
5. `size` equals the number of nodes reachable from `head`.

### Pseudocode

~~~text
class Node<T>:
    value
    next = null

class LinkedQueue<T>:
    head = null
    tail = null
    count = 0

    size():
        return count

    isEmpty():
        return head == null

    enqueue(x):
        node = new Node(x)

        if tail == null:
            head = node
            tail = node
        else:
            tail.next = node
            tail = node

        count = count + 1

    peek():
        if head == null:
            return None
        return Some(head.value)

    dequeue():
        if head == null:
            return None

        value = head.value
        oldHead = head
        head = head.next
        count = count - 1

        if head == null:
            tail = null

        release(oldHead)
        return Some(value)
~~~

`release(oldHead)` denotes ending node ownership under manual memory management; in garbage-collected languages, the node is reclaimed once unreachable.

The most error-prone spot is a single-node queue. When `dequeue` removes that node, `head` becomes `null` and `tail` must also be set to `null`. Forgetting to update `tail` causes the next `enqueue` to attach onto the old freed node or corrupt the structure.

### Costs

- `enqueue`: O(1).
- `dequeue`: O(1).
- `peek`: O(1).
- `size`: O(1) if `count` is maintained.
- Memory: O(n) for n nodes, plus pointer and allocator metadata overhead.

The advantage is never copying all data during growth. The downside is per-node allocation, extra pointer memory, and potentially poorer cache locality.

## 5. Approach 3: Queue with Two Stacks

### Idea

A stack follows LIFO (*Last In, First Out*). Two stacks can implement FIFO behavior:

- `input`: receives all new elements via `push`.
- `output`: serves the oldest elements via `pop`.

While `output` has elements, pop directly from `output`. Only when `output` is empty do we transfer all elements from `input` to `output`. Transferring reverses order once, placing the earliest inserted element on top of `output`.

### Pseudocode

~~~text
class TwoStackQueue<T>:
    input = new Stack<T>()
    output = new Stack<T>()

    size():
        return input.size() + output.size()

    isEmpty():
        return input.isEmpty() and output.isEmpty()

    enqueue(x):
        input.push(x)

    refillOutput():
        if output.isEmpty():
            while not input.isEmpty():
                output.push(input.pop())

    peek():
        refillOutput()

        if output.isEmpty():
            return None

        return Some(output.top())

    dequeue():
        refillOutput()

        if output.isEmpty():
            return None

        return Some(output.pop())
~~~

The guard `if output.isEmpty()` is essential. Transferring elements on every `dequeue` call would break ordering or add needless cost.

### Example

~~~text
enqueue(A), enqueue(B), enqueue(C)

input:  [A, B, C]   (C on top)
output: []

First dequeue:
transfer C, B, A from input to output

input:  []
output: [C, B, A]  (A on top)

dequeue() -> A
dequeue() -> B

enqueue(D):
input:  [D]
output: [C]

dequeue() -> C

Next dequeue:
output is empty, so transfer D to output
dequeue() -> D
~~~

The queue still yields A, B, C, D in exact insertion order.

### Amortized Cost

`enqueue` is always O(1). A single `dequeue` can take O(n) if it must move n elements from `input` to `output`. However, each element is only ever:

1. Pushed onto `input` once.
2. Popped from `input` and pushed onto `output` at most once.
3. Popped from `output` once.

Thus, over m queue operations, total stack operations are proportional to the elements inserted and removed. Amortized cost per `dequeue` is O(1), even though worst-case cost for an individual call is O(n).

This highlights a crucial distinction between **worst-case per operation** and **amortized complexity**. If an application needs strict per-operation latency bounds, a bulk transfer can trigger a latency spike. If the goal is overall throughput across an operation sequence, amortized cost is usually the right metric.

## 6. Comparing the Three Queue Implementations

| Criterion | Circular Array | Linked List | Two Stacks |
|---|---|---|---|
| `enqueue` | O(1) amortized; occasional O(n) on grow | O(1) | O(1) |
| `dequeue` | O(1) | O(1) | O(1) amortized; occasional O(n) on refill |
| `peek` | O(1) | O(1) | O(1) amortized due to possible refill |
| Memory | O(capacity), may hold slack space | O(n), per-node overhead | O(n), stored across two stacks |
| Allocations | On each array growth | Typically per node | Depends on stack implementation |
| Cache locality | Usually good | Can be poor due to scattered nodes | Depends on stack; array stacks are usually good |
| Per-op latency | Spikes on expansion | Relatively smooth, though allocates | Spikes on stack transfer |
| Best fit | Dynamic-size queues with frequent FIFO ops | Flexible size while avoiding array copies | Building a queue from stacks, accepting amortized spikes |

No implementation wins across every criterion. Circular arrays are usually best for raw performance and locality. Linked lists help avoid resizing when node overhead is acceptable. Two stacks are pedagogically valuable and handy when stacks already exist, provided transfer spikes are understood.

## 7. Testing the Same Contract with a Reference Model

An effective way to verify multiple implementations is using a simple, trustworthy **reference model**. For a queue, a sequential array or list in the test suite works well. Every command runs on both the queue under test and the model; outcomes must match.

Example command sequence:

~~~text
enqueue(10)
enqueue(20)
peek()
dequeue()
enqueue(30)
dequeue()
dequeue()
dequeue()
~~~

Expected outcomes:

~~~text
peek()    -> Some(10)
dequeue() -> Some(10)
dequeue() -> Some(20)
dequeue() -> Some(30)
dequeue() -> None
size()    -> 0
~~~

A generic test helper:

~~~text
runSequence(queue, reference, commands):
    for command in commands:
        actual = apply(queue, command)
        expected = apply(reference, command)

        assert actual == expected
        assert queue.size() == reference.size()
        assert queue.isEmpty() == reference.isEmpty()
~~~

Do not check return values alone. After each operation, check observable state such as `size()` and `isEmpty()`. For implementations whose internals are accessible in tests, also check representation-specific invariants.

## 8. Edge Cases to Test

A strong test suite must cover common failure points:

1. Calling `dequeue()` on an empty queue.
2. Calling `peek()` on an empty queue.
3. Enqueuing one element and immediately dequeuing it.
4. Enqueuing many elements and draining all in FIFO order.
5. Enqueuing duplicate elements.
6. Storing special values like 0, negative numbers, or `null` if permitted by the type.
7. Enqueuing after the queue has returned to empty.
8. For circular arrays, driving `head` past the end of the array and continuing to enqueue to test wrap-around.
9. For circular arrays, triggering `grow` while data wraps across the end and start of the buffer.
10. For linked lists, removing the last node and enqueuing again to verify both `head` and `tail`.
11. For two stacks, enqueuing several items, transferring part to `output`, then enqueuing new items into `input`.
12. Calling `size()` repeatedly across states to catch counter drift.

A short sequence that catches circular-array bugs:

~~~text
enqueue(A), enqueue(B), enqueue(C)
dequeue() -> A
enqueue(D), enqueue(E)
dequeue() -> B
enqueue(F)
dequeue() -> C
dequeue() -> D
dequeue() -> E
dequeue() -> F
~~~

With a small buffer capacity, this forces write indices past the end of the array, exposing `tail` calculation or `head` update bugs.

## 9. Randomized Testing and Property-Based Testing

After verifying fixed examples, generate thousands of random operation sequences. Each step picks from `enqueue`, `dequeue`, `peek`, `size`, and `isEmpty`. The implementation's output must match the reference model at every step.

Properties that must hold:

- `dequeue()` returns the earliest added unremoved element.
- `peek()` returns the same element `dequeue()` would remove, without mutating state.
- `size()` equals successful enqueues minus successful dequeues.
- `isEmpty()` is true iff `size() == 0`.
- When empty, `dequeue()` and `peek()` obey the defined empty contract.
- Enqueuing `x1, x2, ..., xn` then dequeuing n times must return `x1, x2, ..., xn`.

Pseudocode for random sequences:

~~~text
for seed in testSeeds:
    q = implementation()
    model = referenceQueue()

    repeat many times:
        command = randomCommand()

        actual = apply(q, command)
        expected = apply(model, command)

        assert actual == expected
        assert q.size() == model.size()
        assert q.isEmpty() == model.isEmpty()
~~~

Save the seed and command sequence on failure so the bug is reproducible. When a random test catches a bug, shrink the sequence to the smallest reproducing example; a wrap-around bug often needs just a handful of enqueues and dequeues.

## 10. Applying the Approach to Other ADTs

The exact same methodology applies to stacks, priority queues, and sets/maps.

### Stack: Dynamic Array vs. Linked List

The stack contract covers `push`, `pop`, `top`, `isEmpty`, and `size`. Both dynamic arrays and linked lists implement top push/pop in O(1) amortized or O(1) respectively. Arrays offer cache locality; linked lists avoid resizing while allocating per node.

The stack invariant is that the next popped element is the most recently pushed unremoved element. Tests should cover interleaved pushes and pops, popping an empty stack, and duplicate values.

### Priority Queue: Sorted Array vs. Binary Heap

A priority queue returns the highest- or lowest-priority element depending on contract.

- A sorted array retrieves the top-priority element in O(1), yet insertion usually costs O(n).
- A binary heap inserts and extracts the top-priority element in O(log n), peeking the top in O(1).

If a workload mostly inserts and extracts once, an unsorted array can also make sense: O(1) insert, O(n) find-and-extract. One ADT supports multiple representations with distinct trade-offs.

### Set: List, Hash Table, and Tree

A set stores unique elements. Its contract usually includes `add`, `remove`, `contains`, and `size`.

- A linear list is simple to implement with O(n) `contains`.
- A hash table offers O(1) expected `contains`.
- A balanced search tree offers O(log n) `contains` and ordered traversal.

When comparing, check uniqueness: adding an existing element must not increment `size` if the contract specifies no duplicates. For trees, verify traversal order; for hash tables, never assume stable iteration order unless guaranteed by the API.

## 11. Interpreting Measurements and Choosing a Representation

Only after all implementations pass the same test suite should you compare performance. Use identical data, identical operation sequences, and identical runtime environments. Measure enqueue-heavy, dequeue-heavy, peek-heavy, and mixed workloads separately.

Useful metrics:

- Median and p95/p99 latency per operation.
- Overall throughput.
- Peak memory and memory per element.
- Allocation and deallocation counts.
- Circular array growth count.
- Number of elements moved during two-stack refills.

Do not measure only total duration of a short sequence. A circular array can pause on `grow` while speeding through most operations; a two-stack queue can hit an expensive `dequeue` on refill; a linked list pays per-node allocation yet keeps per-operation latency steadier.

Choose by workload:

- Known bounded capacity and steady latency needed: a fixed circular array fits well.
- Variable size and sequential access desired: a growable circular array usually works best.
- Stable nodes or unknown size with head/tail operations: a linked list can fit.
- Building a queue atop existing stacks: two stacks are clean, provided O(n) refill spikes are acceptable.

## 12. Checklist When Implementing One ADT Multiple Ways

Before signing off on an implementation, verify:

- [ ] All versions follow the exact same operation contract.
- [ ] Empty handling and special values are standardized.
- [ ] Each representation has explicitly written invariants.
- [ ] Every mutating operation preserves invariants upon completion.
- [ ] Single-element cases and empty-to-non-empty transitions are tested.
- [ ] Wrap-around, expansion, or stack-transfer cases are tested.
- [ ] All versions run through the same test suite and reference model.
- [ ] Random tests save seeds to reproduce failures.
- [ ] Benchmarks use representative workloads and measure both time and memory.
- [ ] Final choices state concrete trade-offs instead of citing Big-O alone.

## 13. Self-Check

1. What does an ADT describe, and why should it not depend on storage layout?
2. Why do array-backed queues typically use circular arrays instead of shifting elements after each `dequeue`?
3. Which invariant distinguishes an empty queue from a full queue in a `count`-based circular array?
4. Why must `tail = null` be set when dequeuing the final node in a linked queue?
5. Why does a two-stack queue transfer elements only when the `output` stack is empty?
6. Distinguish the O(n) worst-case of a single `dequeue` from the O(1) amortized cost of a two-stack queue.
7. Write a short operation sequence capable of catching a circular-array wrap-around bug.
8. How can a reference model test multiple implementations of the same contract?
9. If a queue requires strict per-operation latency bounds, what could make a dynamic array or two-stack queue unsuitable?
10. Pick another ADT and propose two representations, their invariants, and a shared test suite for them.

Practicing multiple implementations of the same ADT separates user-facing behavior from internal data storage. Holding the contract and test suite fixed lets you compare representations fairly, understand trade-offs, and choose based on workload rather than intuition.
