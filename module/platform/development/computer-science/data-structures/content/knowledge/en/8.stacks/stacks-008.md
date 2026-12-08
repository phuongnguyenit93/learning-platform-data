# Maintaining the Minimum or Maximum Value Alongside a Stack

A **stack** supports pushing an element onto the top (**push**) and popping the top element (**pop**) under the **Last In, First Out (LIFO)** rule. However, if an application also frequently asks **"what is the minimum or maximum value currently in the stack?"**, scanning all elements on every query becomes expensive. You can maintain extremum tracking **right during push/pop**, allowing fast min/max queries while preserving exact LIFO order.

This lesson belongs to the **Stacks** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We study how to design a **Min Stack**, **Max Stack**, and **Min–Max Stack**, prove their invariants, handle duplicate elements, choose auxiliary storage representations, and analyze time/space complexity. These techniques connect to arrays, dynamic arrays, linked lists, queues, hash tables, trees, heaps, and graphs: each structure optimizes a different access pattern, and choosing well depends on actual workload operations.

## 1. Specification: A Stack with Extremum Queries

For a stack holding comparable values, we typically need these operations:

| Operation | Meaning | Behavior on empty stack |
| --- | --- | --- |
| **push(x)** | Place x on top of the stack | Allowed; stack holds one element after the first push. |
| **pop()** | Retrieve and remove the most recently pushed remaining element | Must have a clear contract: throw error or return optional result. |
| **top()/peek()** | Inspect the top element without removing | No valid result when empty. |
| **get_min()** | Return the smallest value among elements currently in the stack | No minimum exists when empty. |
| **get_max()** | Return the largest value among elements currently in the stack | No maximum exists when empty. |
| **size()/is_empty()** | Return element count or check whether empty | Always defined. |

Example with stack **[5, 2, 7, 2]**, written **bottom → top**:

~~~text
               TOP
                │
               [2]        min = 2, max = 7
               [7]
               [2]
               [5]
               ───
              BOTTOM

pop() -> 2
Stack remains [5, 2, 7], min is still 2.
pop() -> 7
Stack remains [5, 2], min = 2, max = 5.
pop() -> 2
Stack remains [5], min = max = 5.
~~~

**The tricky part:** the extremum can belong to the popped element. If you keep only a single **current_min** or **current_max** variable, after removing the extremum you do not know the new extremum without information about **the elements underneath**.

## 2. Naive Approach: Scanning on Every Min/Max Query

Using a dynamic array for the stack:

~~~python
items = [5, 2, 7, 2]  # Bottom -> top.

def get_min_by_scanning(items):
    if not items:
        raise IndexError("Empty stack")
    return min(items)
~~~

This approach is easy to write and needs negligible auxiliary memory for min tracking, yet every **get_min** scans **n** elements, taking **O(n)** time. The same holds for **get_max**.

Suppose there are **n** pushes followed by **q** min queries with no pops. Scanning can cost **O(qn)** for queries alone, on top of push costs. When both q and n are large, this becomes a bottleneck.

We need an auxiliary structure that remembers **the extremum of every stack prefix after each push**. On pop, simply discard the corresponding record so the extremum of the remaining elements is always known immediately.

## 3. Core Idea: Storing the Extremum of Each Prefix

Maintain a **min stack** in parallel with the data stack:

- **values[i]** is the **(i + 1)**-th pushed element still in the stack.
- **mins[i]** is the minimum value over **values[0..i]**.
- At all times, **len(values) = len(mins)**.

Example pushing **5, 2, 7, 2, 6** in order:

~~~text
Index i:       0    1    2    3    4
values:       [5]  [2]  [7]  [2]  [6]
mins:         [5]  [2]  [2]  [2]  [2]
maxs:         [5]  [5]  [7]  [7]  [7]
                                   ▲
                             top of stacks
~~~

At the top, **mins[-1]** always equals the minimum of the entire current stack; **maxs[-1]** always equals the maximum. On pop, all three stacks drop one entry together:

~~~text
Before pop: values=[5,2,7,2,6]; mins=[5,2,2,2,2]; maxs=[5,5,7,7,7]
After pop:  values=[5,2,7,2];   mins=[5,2,2,2];   maxs=[5,5,7,7]
                                                     ▲
                                           extrema remain exact
~~~

This yields the recurrence:

\[
\mathrm{mins}_{i}=\min(\mathrm{mins}_{i-1},\mathrm{values}_{i}),\qquad
\mathrm{maxs}_{i}=\max(\mathrm{maxs}_{i-1},\mathrm{values}_{i})
\]

for **i > 0**; when **i = 0**, both min and max equal the single element. In these formulas, **min/max** follow an **agreed ordering relation** for the data type, not necessarily numeric values alone.

To support **only get_min**, you only need **values + mins**. To support both min and max, add **maxs** or store all three values in a single record per push.

## 4. Complete Min–Max Stack Implementation in Python

Below is an implementation using three Python lists as parallel stacks. Every top operation is straightforward and verifiable by invariants:

~~~python
class MinMaxStack:
    def __init__(self):
        self._values = []
        self._mins = []
        self._maxs = []

    def __len__(self):
        return len(self._values)

    def is_empty(self):
        return not self._values

    def push(self, value):
        if self._values:
            next_min = min(value, self._mins[-1])
            next_max = max(value, self._maxs[-1])
        else:
            next_min = next_max = value

        self._values.append(value)
        self._mins.append(next_min)
        self._maxs.append(next_max)

    def pop(self):
        if self.is_empty():
            raise IndexError("pop from empty stack")

        self._mins.pop()
        self._maxs.pop()
        return self._values.pop()

    def top(self):
        if self.is_empty():
            raise IndexError("top of empty stack")
        return self._values[-1]

    def get_min(self):
        if self.is_empty():
            raise IndexError("min of empty stack")
        return self._mins[-1]

    def get_max(self):
        if self.is_empty():
            raise IndexError("max of empty stack")
        return self._maxs[-1]


stack = MinMaxStack()
for value in [5, 2, 7, 2, 6]:
    stack.push(value)

assert len(stack) == 5
assert stack.top() == 6
assert stack.get_min() == 2
assert stack.get_max() == 7

assert stack.pop() == 6
assert stack.get_min() == 2 and stack.get_max() == 7
assert stack.pop() == 2
assert stack.get_min() == 2 and stack.get_max() == 7
assert stack.pop() == 7
assert stack.get_min() == 2 and stack.get_max() == 5
assert stack.pop() == 2
assert stack.get_min() == stack.get_max() == 5
assert stack.pop() == 5
assert stack.is_empty()
~~~

**Why does pop not need to recompute min/max?** Because **mins[i-1]** is already the minimum of the remaining prefix after removing the element at index i. Dropping the last entry of **mins** and **maxs** leaves the right answers sitting on top.

Here, synchronizing the three stacks is the responsibility of **a single class**. Never let callers mutate **_values** directly while bypassing the two auxiliary stacks; if their lengths diverge, queries will return wrong results.

### Variant: Combining Metadata into Each Record

To avoid managing three separate lists, you can store each entry as **(value, min_so_far, max_so_far)**:

~~~python
class MinMaxStackWithRecords:
    def __init__(self):
        self._entries = []

    def push(self, value):
        if self._entries:
            _, previous_min, previous_max = self._entries[-1]
            self._entries.append((
                value,
                min(previous_min, value),
                max(previous_max, value),
            ))
        else:
            self._entries.append((value, value, value))

    def pop(self):
        if not self._entries:
            raise IndexError("Empty stack")
        return self._entries.pop()[0]

    def get_min(self):
        if not self._entries:
            raise IndexError("Empty stack")
        return self._entries[-1][1]

    def get_max(self):
        if not self._entries:
            raise IndexError("Empty stack")
        return self._entries[-1][2]
~~~

Both designs share the **same essence**: storing extrema **matching the state after each push**. Combined records prevent length mismatch across stacks; three separate lists make prefix invariants easy to visualize when learning the algorithm.

## 5. Proving Invariant Correctness by Induction

Invariant of Min–Max Stack:

> After every valid operation, **values**, **mins**, and **maxs** have the same length n. For every **0 ≤ i < n**, **mins[i]** is the smallest element in **values[0..i]**, and **maxs[i]** is the largest element in that slice.

### Initialization

A newly created stack has n = 0. All lists are empty; the invariant holds vacuously because there are no prefixes to check.

### Push

Assume the invariant holds before pushing x:

- If the stack is empty, the sole element is x, so both min and max are x.
- If the stack has n items, the min of **n + 1** items is **min(min of n items, x)**. Max follows identically.
- Appending one entry to each stack preserves **equal lengths** and sets the exact extrema for the new prefix. Older prefixes are unchanged.

Hence the invariant holds after push.

### Pop

Suppose the stack has n > 0. Pop removes the last element **values[n-1]** and the two extremum records **mins[n-1]**, **maxs[n-1]**. All prefixes **[0..i]** with i < n - 1 remain unchanged, and their corresponding extrema stay intact in the auxiliary stacks. For n = 1, all three become empty together.

Hence the invariant still holds after pop. By the invariant, whenever the stack is non-empty, the tops of **mins/maxs** are the exact extrema of all live elements.

**Key condition:** elements must enter and leave **strictly at the top via LIFO**. If an API allowed arbitrary removal from the middle, upper extremum records could become stale; a different update algorithm would be required.

## 6. Seeing Why Old Extrema Must Be Retained

Keeping only one **current_min** variable breaks down as soon as the minimum element is popped:

~~~text
push(8): stack=[8],          current_min=8
push(3): stack=[8,3],        current_min=3
push(6): stack=[8,3,6],      current_min=3
pop() -> 6: stack=[8,3],     current_min=3 (still works)
pop() -> 3: stack=[8],       current_min=? (must remember 8)
~~~

By storing the full history **mins=[8,3,3]**, after two pops **mins=[8]** remains, giving 8 immediately without scanning.

The same applies to the maximum:

~~~text
push(4): max=4
push(9): max=9
push(2): max=9
pop() -> 2: max=9
pop() -> 9: max=4
~~~

**Auxiliary state moves with stack state.** When the top element leaves the stack, the min/max record created by that push must leave too.

## 7. Duplicate Elements: An Easy Trap

Suppose you store only values that become a **strictly new minimum** in an auxiliary stack, instead of prefix mins at every depth:

~~~text
push(5)     min_stack=[5]
push(2)     min_stack=[5,2]
push(2)     if duplicate 2 is skipped, min_stack stays=[5,2]
pop() -> 2  if popping the min removes 2 from min_stack,
            min_stack=[5] even though stack holds [5,2] -> WRONG.
~~~

There are three standard ways to avoid this bug:

1. **Store prefix min at every depth:** **mins[i] = min(values[0..i])**. This is section 4's design; duplicates are handled naturally.
2. **Push an entry whenever x ≤ current min:** including ties. When popping an x equal to the top min, pop one min record.
3. **Store pairs (extremum value, remaining count):** when x equals min, increment the count; when popping x equal to min, decrement the count and drop the entry only when it reaches 0.

What matters is **accurately reflecting how many live copies equal the min/max**. Recording a minimum once and dropping it on the first matching pop loses state.

## 8. A More Compact Variant: Storing Only Minimum Milestones

If **get_min** is the only query, storing a min for **every** element can be redundant. You can maintain:

- **values**: the full data stack.
- **minima**: a stack of **strictly decreasing minimum milestones**, each carrying a count of how many times that value was pushed and not yet popped while it was the minimum.

~~~text
push in order: 8, 5, 7, 5, 3, 3, 9

values: [8, 5, 7, 5, 3, 3, 9]
minima: [(8,1), (5,2), (3,2)]

7 and 9 create no new milestone because they exceed the current min.
Two occurrences of 5 and 3 are folded into their counts.
~~~

Note that entries in **minima** represent **currently active historical minima**, not merely the set of distinct values across the whole stack. Element 8 returns as the min only after all smaller 5s and 3s above it are popped in LIFO order.

### Min Stack Implementation Counting Duplicates

~~~python
class CompactMinStack:
    def __init__(self):
        self._values = []
        self._minima = []  # Each entry is [min_value, count].

    def push(self, value):
        if not self._minima or value < self._minima[-1][0]:
            self._minima.append([value, 1])
        elif value == self._minima[-1][0]:
            self._minima[-1][1] += 1

        self._values.append(value)

    def pop(self):
        if not self._values:
            raise IndexError("Empty stack")

        value = self._values.pop()
        if value == self._minima[-1][0]:
            self._minima[-1][1] -= 1
            if self._minima[-1][1] == 0:
                self._minima.pop()
        return value

    def get_min(self):
        if not self._values:
            raise IndexError("Empty stack")
        return self._minima[-1][0]


s = CompactMinStack()
for x in [8, 5, 7, 5, 3, 3, 9]:
    s.push(x)

assert s.get_min() == 3
assert s.pop() == 9 and s.get_min() == 3
assert s.pop() == 3 and s.get_min() == 3
assert s.pop() == 3 and s.get_min() == 5
assert s.pop() == 5 and s.get_min() == 5
assert s.pop() == 7 and s.get_min() == 5
assert s.pop() == 5 and s.get_min() == 8
assert s.pop() == 8
~~~

**Why is the counter correct?** Every push that introduces a new min or matches the current min is counted. Whenever a value equal to the active min is popped, its count drops by one; only when every copy of that active min is gone do we revert to the previous milestone.

**Space bound:** fewer milestones mean a smaller auxiliary stack on many inputs, yet when pushing a **strictly decreasing** sequence, every element creates a new min, so **minima** still holds n records. Thus worst-case auxiliary space remains **O(n)**. For a Max Stack, change **value < current_min** to **value > current_max** and keep strictly increasing maximum milestones.

**Comparison assumptions:** this pattern assumes **<** and **==** are consistent, form a valid total order, and values do not mutate over time. Custom objects with inconsistent comparators or equality rules can corrupt milestone records.

## 9. Choosing Among Three Extremum-Tracking Strategies

| Strategy | Auxiliary data | Push / pop / get_min | Worst-case auxiliary space | Best suited when |
| --- | --- | --- | --- | --- |
| **Parallel prefix min** | One min per element | O(1) per stack operation; amortized push/pop for dynamic arrays | O(n) | Simplicity, easy proofs, and testing are top priorities. |
| **Records `(value,min,max)`** | Extrema stored alongside each item | O(1) per operation under same assumptions | O(n) | Both min and max are needed and you want zero stack desync risk. |
| **Milestone stack with counts** | Records only new or tied active minima | O(1) per operation under same assumptions | O(n), often fewer entries on some distributions | Many elements exceed the min or many duplicate extrema occur. |
| **Scan on query** | No min history | Push/pop O(1) amortized; each get_min O(n) | O(1) | Stack is tiny or extremum queries are very rare. |

O(1) for dynamic-array structures means **O(1) amortized** for push/pop under buffer resizing; an individual capacity growth step can take O(n). With a linked-list stack maintaining a head pointer, top insertions/removals are O(1) in the RAM model, trading per-node/reference overhead.

When both **get_min** and **get_max** are common, two milestone stacks (minima and maxima) also work, provided both are updated on each push/pop. You cannot derive one extremum solely by taking the opposite extremum of the other milestone stack.

## 10. Sequence Cost Analysis

Let **n** be current element count, **m** be the number of pushes/pops, and **q** be the number of min/max queries.

### Without History

If each query scans n elements, total cost can be:

\[
T = O(m) + \sum_{j=1}^{q}O(n_j),
\]

where **nᵢ** is the stack size at the i-th query. If stack size stays near N, queries can cost **O(qN)**.

### Maintaining Min/Max Concurrently

Each push performs a constant number of comparisons against the auxiliary stack top; each pop removes one matching entry; get_min/get_max reads the top:

\[
T_{\text{min-max}}=O(m+q)
\]

assuming constant-time comparisons and top updates, with **amortized** bounds if dynamic arrays back the stacks.

**Space:** n data elements and up to O(n) extremum records. Keeping three lists holds roughly **3n container-level references/elements** in the simple model, while actual byte usage depends on object layout, spare capacity, tuples/lists, and runtime. If **mins/maxs** store references to objects already present in **values**, payload data is not duplicated; reference and record overhead still applies.

### Tuning for Latency Constraints

For systems needing low per-operation latency, distinguish **O(1) extremum queries** from **O(1) amortized dynamic-array append**. Buffer reallocation can cost O(n). Pre-allocating capacity, using node structures, or selecting specialized storage can help cap tail latency. Conversely, linked lists incur per-node allocations and poorer memory locality.

## 11. Why Can't a Heap Replace a Min Stack on Its Own?

A **min-heap** supports O(1) minimum inspection and O(log n) insertion/extract-min, yet a **stack pop** must remove the **most recently pushed element**, not the smallest element. Using a min-heap alone breaks LIFO semantics.

For example:

~~~text
Push in order: 5, 1, 8

Stack must pop() -> 8.
Min-heap extracts min -> 1.
~~~

You could maintain both a stack and a heap to support richer queries, yet a LIFO pop would have to delete that specific entry from the heap. Arbitrary heap deletion typically needs **auxiliary index maps**, lazy deletion, or another structure—adding complexity and maintenance overhead.

Similarly, a **balanced search tree** supports min/max and keyed deletion in O(log n), whereas a Min–Max Stack restricts updates to the **top**, letting us exploit prefix history for O(1) get_min/get_max.

Thus the right structure depends on the **full operation contract**, not get_min in isolation.

## 12. Application: Computing Queue Minimum Using Two Min Stacks

A **FIFO queue** differs from a stack in removal order. Still, you can build a queue from **two stacks**, each tracking its own min history:

- **in_stack** receives new elements via push.
- **out_stack** holds the oldest element on top for dequeue.
- When **out_stack** is empty on dequeue, transfer all elements from in_stack to out_stack via pop/push. Reversing order once puts the earliest arrival on top of out_stack.
- Queue minimum is **min(min of in_stack, min of out_stack)** when both are non-empty; if one side is empty, take the min of the non-empty side.

~~~text
enqueue(4), enqueue(2), enqueue(7):
in_stack:  [4, 2, 7]   (bottom -> top)
out_stack: []
queue:     4, 2, 7

On dequeue, transfer:
in_stack:  []
out_stack: [7, 2, 4]   (top = 4)

dequeue() -> 4
out_stack: [7, 2]
queue:     2, 7
get_min() -> 2
~~~

Implementation using **MinMaxStack** from section 4 (needing only **get_min**):

~~~python
class MinQueue:
    def __init__(self):
        self._incoming = MinMaxStack()
        self._outgoing = MinMaxStack()

    def enqueue(self, value):
        self._incoming.push(value)

    def _transfer_if_needed(self):
        if self._outgoing.is_empty():
            while not self._incoming.is_empty():
                self._outgoing.push(self._incoming.pop())

    def dequeue(self):
        self._transfer_if_needed()
        if self._outgoing.is_empty():
            raise IndexError("Empty queue")
        return self._outgoing.pop()

    def get_min(self):
        if self._incoming.is_empty():
            return self._outgoing.get_min()
        if self._outgoing.is_empty():
            return self._incoming.get_min()
        return min(self._incoming.get_min(), self._outgoing.get_min())


queue = MinQueue()
queue.enqueue(4)
queue.enqueue(2)
queue.enqueue(7)
assert queue.get_min() == 2
assert queue.dequeue() == 4
assert queue.get_min() == 2
queue.enqueue(1)
assert queue.get_min() == 1
assert queue.dequeue() == 2
assert queue.dequeue() == 7
assert queue.get_min() == 1
assert queue.dequeue() == 1
~~~

**Cost:** each element enters incoming once, moves to outgoing at most once, and is popped once. Therefore **enqueue/dequeue are O(1) amortized**, even though an individual transfer can take O(n); **get_min is O(1)** since each stack's min is read at the top. Total space is **O(n)** for n live elements plus extremum metadata.

This illustrates **composing complex structures from smaller invariants**: each stack tracks its own min, and the queue simply combines the minima of the two groups.

## 13. When Should You Not Use a Min Stack?

| Actual requirement | Structure to consider | Reason |
| --- | --- | --- |
| Only **push/pop at top**, frequent min/max queries | Min–Max Stack | Fits LIFO, O(1) min/max under the assumptions above. |
| **Delete an arbitrary element** from the set, query min/max | Balanced BST, indexed heap, or multiset | No longer LIFO; prefix min history is insufficient. |
| **Pop and return the minimum element itself** | Min-heap | Primary removal is by priority, not insertion time. |
| **Query min in a sliding window** dropping oldest items | Monotonic deque or two-Min-Stack queue | Window evicts from the front in FIFO order, not LIFO pop. |
| Query min only once or twice on a small stack | Direct scan | Avoids metadata/maintenance overhead depending on workload. |
| Query min/max across multiple immutable stack versions | Persistent stack storing min/max per node | Versions share immutable tails and read extrema at the head. |

A **monotonic stack** is a different structure despite the similar name. A monotonic stack typically **discards elements no longer useful** under an ordering relation to find nearest greater/smaller elements or process sequences. A **Min Stack** must **retain every element** because pop must still return exact data in LIFO order. Dropping non-min elements just to save space alters the specification.

## 14. Variant: Immutable Persistent Stack with Per-Node Extrema

When multiple versions must coexist, each immutable node can store **value**, **min_so_far**, **max_so_far**, and **next**. Push creates a **new node pointing to the old head**; pop returns **head.next** as a new stack version without mutating existing nodes.

~~~text
Version S1:    head ─► [5|min=5|max=5] ─► null

Version S2:    head ─► [2|min=2|max=5] ─┐
                                        ▼
                              [5|min=5|max=5] ─► null

Version S3:    head ─► [7|min=2|max=7] ─┐
                                        ▼
                              [2|min=2|max=5] ─► [5|min=5|max=5] ─► null
~~~

Versions share tail nodes. This is a **persistent stack**, useful when algorithms retain snapshots or branching history without copying the entire stack.

~~~python
from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class StackNode:
    value: int
    min_so_far: int
    max_so_far: int
    next: Optional["StackNode"] = None


def push_version(head, value):
    if head is None:
        return StackNode(value, value, value)
    return StackNode(
        value,
        min(value, head.min_so_far),
        max(value, head.max_so_far),
        head,
    )


s0 = None
s1 = push_version(s0, 5)
s2 = push_version(s1, 2)
s3 = push_version(s2, 7)

assert s1.min_so_far == 5
assert s2.min_so_far == 2
assert s3.min_so_far == 2 and s3.max_so_far == 7
assert s3.next is s2
assert s2.next is s1
~~~

**Cost:** each push allocates one node in O(1), pop takes head.next in O(1), and reading min/max at head takes O(1). Total space along a history of n pushes is O(n); multiple versions share immutable tails without copying the whole stack on each new version. For end-to-end immutability, **payloads must also be immutable or properly copied**, since an object referenced by multiple versions could otherwise be mutated.

## 15. Value-Domain and Comparison Pitfalls

An extremum algorithm with flawless pointer logic can still fail if **"smallest/largest" is ill-defined**.

### Negative Numbers, Zero, and Duplicates

These require no special handling as long as the comparison operators form a total order:

~~~python
s = MinMaxStack()
for x in [0, -3, -3, 10, 0]:
    s.push(x)

assert s.get_min() == -3
assert s.get_max() == 10
assert s.pop() == 0
assert s.pop() == 10
assert s.get_min() == -3
assert s.get_max() == 0
~~~

Never initialize min to **0** or max to **0** as a fixed sentinel: if all values are positive or all negative, results will be wrong. On an empty stack, **report that no extremum exists** rather than returning an arbitrary "very large/small" guess.

### NaN and Incomparable Values

Under IEEE 754 floating point, **NaN** violates normal comparison rules: **NaN < x** and **NaN > x** are both false, and even **NaN == NaN** is false. If NaN is permitted, min/max results can depend on API implementation details and argument order.

Explicitly pick a policy: **reject NaN**, ignore NaN under a custom rule, or define a **total ordering** assigning NaN a fixed position. For incomparable objects, Python may raise **TypeError**; never assume a Min Stack works on arbitrary types out of the box.

### Mutable Values and Ordering Keys

Suppose an object has a **priority** field and the program mutates priority after pushing. If min was computed using the old priority, stored min records are no longer guaranteed accurate.

You can store an **immutable priority/snapshot key** in each record, or forbid mutating comparison-relevant fields while the object is on the stack. If priorities must be updated arbitrarily, you may need a key-updatable structure like an indexed heap, depending on the specification.

### Cost of Comparisons

Claiming **O(1) per push/get_min** assumes comparing values takes O(1). If a comparison scans a string of length L or computes an expensive key, push cost can be O(L) or higher. For large objects, consider **computing and caching the comparison key once** at push time, provided that key never mutates.

## 16. Memory Cleanup, Empty Stacks, and Consistency

A Min–Max Stack can be backed by a dynamic array or linked list. Both must uphold **reference invariants**:

- If **values** has n items, **mins/maxs** in the parallel design also have n items.
- On **pop**, remove the corresponding entry from both the data stack and auxiliary data; do not let an auxiliary stack keep retaining objects no longer in the stack.
- If using a **manually managed buffer with capacity > size**, slots outside the logical range should not hold stale references to removed items. With standard Python lists, **list.pop** already handles container slots; you cannot and need not access "spare slots" at the Python list level.
- On **clear**, empty both the data stack and all auxiliary stacks; merely setting **size = 0** in a manual class while leaving references inside the buffer can keep objects alive unnecessarily.

**None** can be valid stack data if the API permits it, yet **min(None, 3)** is undefined under Python 3's default comparisons. Choose an appropriate value domain and comparator. Never use **None** both as valid stack data and as an "empty stack" sentinel from **pop** without a way to distinguish them.

### Errors Mid-Update

In **MinMaxStack**, **min/max** checks happen **before** appending to the lists, so incomparable-value errors occur before state mutates. Still, in environments with memory allocation failures or other exceptions, three separate appends do not form an atomic transaction. Combining data into **one record `(value,min,max)`** makes consistency easier to preserve; systems needing strict exception safety need rollback/transactional design per language capabilities.

If multiple threads call push/pop/get_min on a mutable Min–Max Stack, one thread can observe half-updated auxiliary stacks. Operations are thread-safe only with **proper synchronization** or an explicitly concurrent implementation.

## 17. Verifying Correctness via Operation Sequences

To test a Min–Max Stack, compare against a **simple reference model** using a plain Python list. Scanning for min/max inside the test oracle is fine in O(n), because the goal is validating the optimized implementation's outputs.

~~~python
def check_stack_with_reference(operations):
    reference = []
    actual = MinMaxStack()

    for operation in operations:
        if operation[0] == "push":
            value = operation[1]
            reference.append(value)
            actual.push(value)
        elif operation[0] == "pop":
            if reference:
                assert actual.pop() == reference.pop()
        else:
            raise ValueError("Invalid operation")

        assert len(actual) == len(reference)
        assert actual.is_empty() == (not reference)
        if reference:
            assert actual.top() == reference[-1]
            assert actual.get_min() == min(reference)
            assert actual.get_max() == max(reference)


check_stack_with_reference([
    ("push", 4),
    ("push", 1),
    ("push", 1),
    ("push", 8),
    ("pop",),
    ("pop",),
    ("push", -2),
    ("pop",),
    ("pop",),
    ("pop",),
    ("push", 0),
])
~~~

Additional sequences to test:

1. **Empty → push one value → pop → empty:** get_min/get_max must raise an error when empty.
2. **Duplicate equal values:** push 2, 2, 2 then pop one by one; min stays 2 until the final pop.
3. **Strictly increasing:** push 1, 2, 3, 4; min is always 1 and max decreases on pops.
4. **Strictly decreasing:** push 4, 3, 2, 1; min rises again after each pop, while max stays 4 while non-empty.
5. **Interleaved negatives, positives, and 0:** checks both extrema.
6. **Long mixed push/pop sequences:** compare against the reference model after every step.

### Useful Properties

In every non-empty state, results must satisfy:

\[
\mathrm{getMin}(S)\le x\le\mathrm{getMax}(S)
\quad\text{for all elements }x\in S.
\]

When calling **push(x)**, the new min cannot exceed the old min, and the new max cannot be less than the old max. On **pop**, min can only stay the same or **increase**, while max can only stay the same or **decrease**. These monotonicity properties catch extremum-update bugs early.

## 18. Typical Bugs and How to Avoid Them

| Bug | Cause | Fix |
| --- | --- | --- |
| get_min scans the entire stack | Stores values only, no history | Use a parallel prefix-min stack or milestone stack. |
| After popping min, min fails to update | Keeps only one current_min variable | Store extrema of earlier states. |
| Popping one of two equal minima makes min jump wrongly | Skips duplicate extrema in history | Store full prefix minima or track duplicate counts. |
| Stacks diverge in length | A push/pop updates values only | Encapsulate updates in one class, assert invariants, or combine into one record. |
| get_min on empty stack returns a dummy value | Undefined underflow handling | Use an explicit error or optional return type. |
| Initializing min to 0 | Wrong assumption about value domain | Initialize min/max from the first pushed element. |
| Using default min on NaN or incomparable objects | No valid total order | Specify value domain and comparison rules. |
| Mutating comparison key after push | History holds stale min/max info | Store immutable key snapshot or use a key-updatable structure. |
| Assuming min-heap equals Min Stack | Confuses LIFO with priority | Choose by pop semantics. |
| Thinking auxiliary stack makes push slower than O(1) due to two appends | Confuses constant factor with asymptotic growth | O(1) amortized with dynamic arrays; also note buffer expansions. |
| Removing data while auxiliary stack still holds references | Cleanup not synchronized | Remove metadata entry on pop/clear. |

## 19. Workflow for Designing a Min/Max Stack

When a problem calls for a stack with extremum queries:

1. **Lock down the contract:** are push/pop only at the top? Need min, max, or both? Return indices/elements or just extremum values?
2. **Identify the value domain:** integers, floats with NaN, strings, objects ordered by priority? Are comparisons consistent and what do they cost?
3. **Choose a representation:** dynamic array, linked list, or persistent stack; optionally fold extrema into each record.
4. **State the invariant:** each state holds the exact min/max of remaining items; if using parallel stacks, lengths must stay synchronized.
5. **Design push first:** compute new extrema from **prior extrema and new value**, then store the record.
6. **Design pop:** remove the newest element along with its state's extremum record; handle underflow explicitly.
7. **Test duplicates and boundaries:** repeated min values, emptying the stack, pushing again afterward, increasing and decreasing sequences.
8. **Evaluate total cost:** pushes/pops, query counts, metadata space, resizing policy, and latency constraints.

### Self-Check Questions

1. After **push(6), push(2), push(5), push(2), pop(), pop()**, what should get_min and get_max return? Why?
2. Why is a single **current_min** variable insufficient to guarantee O(1) get_min after pops?
3. State and prove the invariant of **mins[i]** in the parallel-stack implementation.
4. If you only store a new min when strictly smaller than the old min, what bug appears on duplicate pushes? How do you fix it?
5. For a strictly decreasing push sequence of 100,000 elements, does a milestone min stack save O(n) auxiliary space in the worst case?
6. Why can't a min-heap returning the smallest element replace **LIFO pop**?
7. In the queue built from two Min Stacks, why does transferring all elements from incoming to outgoing still give **O(1) amortized dequeue**?
8. If an object mutates its priority field while inside the stack, are precomputed min records still reliable?
9. Can a dynamic-array Min–Max Stack have **O(1) get_min** yet an **O(n) single push**? Explain.
10. When should you prefer direct scanning over maintaining min/max history?

**Takeaways:** extrema can be updated from **the previous extremum and the newly pushed element**; on pop, restore the prior state's extrema from saved metadata. Maintaining **prefix min/max** or **duplicate-aware extremum milestones** enables **O(1) get_min/get_max** while keeping push/pop O(1) under the stack model (usually **O(1) amortized** with dynamic arrays). Always preserve LIFO, synchronization invariants between data and metadata, and a well-defined value domain to ensure accurate results.
