# Heaps and Priority Queues

A learning system receives thousands of grading requests. Some require immediate responses, while others run in the background; some have earlier deadlines than others. Putting everything into a FIFO queue processes requests by arrival order, ignoring urgency. Re-sorting the entire list on every new request is unnecessary overhead.

A **priority queue** solves the problem of managing tasks so the task with the **highest priority** under a defined rule can be extracted quickly. A **heap**, especially a **binary heap**, is a common data structure for implementing priority queues efficiently.

This lesson belongs to the **Data Structures** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity, and connecting them to operating systems, networks, databases, and real-world applications.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish a **FIFO queue** from a **priority queue**, understanding how an abstract data type (ADT) differs from its concrete implementation.
2. Explain the invariants of a **min-heap**, **max-heap**, and the **complete binary tree** shape.
3. Convert between heap node positions and backing array indices.
4. Trace **insert/push**, **peek**, **extract/pop**, **sift-up**, and **sift-down**.
5. Analyze **O(1)**, **O(log n)**, and **O(n)** bottom-up heap construction (`heapify`).
6. Write and use priority queues in Python with the **heapq** library.
7. Handle elements with **equal priority**, priority updates, and task deletion under explicit rules.
8. Select heaps for **top-k**, merging sorted sequences, shortest paths, and task scheduling.
9. Distinguish **heapsort** from a **priority queue**, understanding trade-offs in stability, RAM, and complexity.
10. Test heap correctness and protect systems against invalid inputs, inconsistent priorities, or heavy workloads.

## 2. What Is a Priority Queue?

### 2.1. Comparison with a Standard Queue

A **queue (FIFO)** removes the earliest-inserted element: **First In, First Out**. Adding A, B, C returns A, then B, then C.

A **priority queue** removes the element with the best priority according to a comparison rule, **not necessarily the earliest arrival**.

Suppose **smaller numbers mean higher urgency**:

| Arrival order | Task | Priority |
| ---: | --- | ---: |
| 1 | A: generate background report | 5 |
| 2 | B: respond to system error | 1 |
| 3 | C: send notification | 3 |
| 4 | D: handle urgent request | 0 |

FIFO takes A first. A **min-priority** queue takes D first, then B, C, A if all tasks entered the queue before extraction begins.

**Note:** if a worker is already executing a task, adding a new urgent task does not automatically pause the running task. A priority queue usually determines **which task is chosen next**, whereas preempting or interrupting running work belongs to a separate scheduler mechanism.

### 2.2. Abstract Interface of a Priority Queue

A priority queue may provide:

| Operation | Meaning |
| --- | --- |
| **insert(x, priority)** | Add an element with a priority |
| **peek()** | Inspect the highest-priority element without removing it |
| **extract() / pop()** | Retrieve and remove the highest-priority element |
| **is_empty()** | Check whether empty |
| **update_priority(id, p)** | Change priority if supported by the interface |
| **remove(id)** | Delete by identifier if supported by the interface |

The last two operations are not required in every heap library. Do not assume a structure supporting only push/pop can update or delete an arbitrary item in O(log n) without an auxiliary lookup structure.

### 2.3. Min-Priority and Max-Priority

If smaller numbers are chosen first, use a **min-priority queue**. If larger numbers are chosen first, use a **max-priority queue**.

Examples:

- **Event timeline:** the event with the earliest timestamp runs first → min-heap by timestamp.
- **Top scores:** highest score is taken first → max-heap by score.
- **Maintaining top-k highest scores:** a min-heap of size k holds the *weakest element in the top-k* at its root for easy eviction when a better candidate arrives.

**"Highest priority" is a business rule, not synonymous with largest number.** Always define comparison direction before picking min-heap or max-heap.

## 3. What a Heap Is and Is Not

A **heap** is a family of data structures maintaining a local ordering relation. The most common variant is the **binary heap**.

A binary heap must simultaneously satisfy two properties:

1. **Shape property:** it has the shape of a **complete binary tree**.
2. **Heap-order property:** a parent's value satisfies the required ordering relative to its children's values.

### 3.1. Complete Binary Tree

A **complete binary tree** has:

- Every level except possibly the last completely filled.
- Nodes on the last level filled contiguously **from left to right**.

Example seven-node tree:

~~~mermaid
flowchart TD
    A["2"] --> B["5"]
    A --> C["3"]
    B --> D["9"]
    B --> E["8"]
    C --> F["6"]
    C --> G["7"]
~~~

Adding one more node places it in the leftmost empty slot on the next level, never arbitrarily.

Completeness gives the tree height:

\[
h=\lfloor\log_2 n\rfloor
\]

for n≥1 when measuring height by edges on the longest root-to-leaf path. Thus the path from any leaf to the root has O(log n) nodes.

### 3.2. Min-Heap

In a **min-heap**, for every parent → child edge:

\[
key(parent)\le key(child).
\]

Consequence: **the root holds the smallest key** in the entire heap. Siblings or nodes across subtrees can be larger or smaller than one another; a heap **does not** require the entire array to be sorted.

A valid min-heap:

~~~text
             2
          /     \
         5       3
       /   \    / \
      9     8  6   7
~~~

Node 5 is greater than node 3 despite sitting on the left. That **does not violate** min-heap order: each parent only needs to be no greater than its direct children.

### 3.3. Max-Heap

In a **max-heap**, for every parent → child edge:

\[
key(parent)\ge key(child).
\]

The root holds the largest key. Example:

~~~text
             9
          /     \
         7       8
       /   \    / \
      2     5  6   3
~~~

### 3.4. Heap Differs from Binary Search Tree

| Property | Binary heap | Binary search tree (BST) |
| --- | --- | --- |
| Primary invariant | Parent ≤ child (min-heap) or parent ≥ child (max-heap) | Left branch smaller, right branch larger per key rule |
| Access best element | O(1) at root | Depends on BST shape; extrema sit along leftmost/rightmost branch |
| Search arbitrary key | Usually O(n) without auxiliary index | O(h), O(log n) if balanced |
| Shape | Complete binary tree | BST is not necessarily complete |
| Array storage | Very natural | Possible, though usually node/link-based |

**A heap is neither a sorted array nor a BST.** Confusing either leads to invalid reasoning about searching for arbitrary keys.

## 4. Array Representation of a Binary Heap

Because the tree is complete, a heap can be stored in an array **without parent/child pointers**. Positions are filled level by level, left to right.

With **0-based indexing**:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor\quad(i>0),
\]

\[
left(i)=2i+1,\qquad right(i)=2i+2.
\]

If a child index is ≥ n, that child **does not exist**.

The min-heap from Section 3 is stored as:

~~~text
Index:   0  1  2  3  4  5  6
Value:  [2, 5, 3, 9, 8, 6, 7]
~~~

For the node at i=2 with value 3:

- Parent at \(\lfloor(2-1)/2\rfloor=0\), value 2.
- Left child at \(2\cdot2+1=5\), value 6.
- Right child at \(2\cdot2+2=6\), value 7.

### 4.1. Why Is Array Storage Efficient?

- No need to store two child references per node.
- Parent/child locations use simple index arithmetic.
- Data sits in a dynamic array, leveraging memory contiguity better than scattered allocated nodes.
- Appending at the end of the array preserves completeness before restoring heap order.

Exact cost depends on language and how the array stores objects. In Python, a list holds **references to objects**, so object payloads are not guaranteed contiguous in bytes.

### 4.2. Formulas If 1-Indexed

Some textbooks use 1-based arrays:

\[
parent(i)=\lfloor i/2\rfloor,\quad left(i)=2i,\quad right(i)=2i+1.
\]

**Never mix both indexing systems.** This lesson uses **0-based** indexing, matching Python lists.

## 5. Heap Invariant and Meaning of the Root Element

Core min-heap invariant:

> After every completed operation, for every non-root node, its parent's key is less than or equal to the node's key.

By transitivity:

\[
key(root)\le key(child)\le key(descendant)
\]

along every root-to-leaf path, **the root holds the minimum key**.

However, one cannot conclude the second-smallest element always sits at a fixed slot like **index 1**. In a min-heap of at least three elements it lies among the root's children, yet branches are not globally sorted.

### 5.1. Two Invariants Must Hold Together

1. **Complete shape:** When adding, the new position is the last slot; when removing, the last node replaces the root.
2. **Parent–child order:** After altering shape, repair the heap by moving one element upward or downward.

This is why heaps use dedicated **sift-up** and **sift-down** operations instead of re-sorting the whole array after every change.

## 6. Adding an Element: Push and Sift-Up

Start with min-heap:

~~~text
[2, 5, 3, 9, 8, 6, 7]
~~~

We add value **1**.

### 6.1. Step 1 — Append at the End

~~~text
[2, 5, 3, 9, 8, 6, 7, 1]
                       ^
                    index 7
~~~

Tree shape stays complete, yet 1 is smaller than its parent 9, violating min-heap order.

### 6.2. Step 2 — Compare with Parent and Swap

Parent of index 7 is index 3, value 9:

~~~text
[2, 5, 3, 1, 8, 6, 7, 9]
~~~

Value 1 is at index 3; its parent is index 1, value 5:

~~~text
[2, 1, 3, 5, 8, 6, 7, 9]
~~~

Value 1 is at index 1; its parent is index 0, value 2:

~~~text
[1, 2, 3, 5, 8, 6, 7, 9]
~~~

Value 1 reached the root; the heap is valid.

### 6.3. Sift-Up Rule

In a min-heap, after appending at the end:

1. Set i to the newly appended element's index.
2. While i>0 and key at i is **strictly less than** key at i's parent:
   - Swap the two elements.
   - Set i to parent index.
3. Stop upon reaching the root or when parent is no larger than the element.

On equal keys, **no swap is needed** under strict comparison. However, that alone **does not make the priority queue stable**, because later pop operations can reorder equal-key elements.

### 6.4. Complexity

An element travels at most the height of the heap:

\[
T_{push}(n)=O(\log n).
\]

Appending at the end of a dynamic array is typically O(1) amortized; heap repair is O(log n) worst-case. Auxiliary space for iterative sift-up is O(1), excluding array storage for the new item.

In the best case, the new item is already ≥ its parent, so sift-up uses O(1) comparisons.

## 7. Extracting the Top-Priority Element: Pop and Sift-Down

Given min-heap:

~~~text
[1, 2, 3, 5, 8, 6, 7, 9]
~~~

We want to **pop** the minimum element 1.

### 7.1. Step 1 — Remove Root, Move Last Node to Root

Extract root 1 and place last element **9** at the root:

~~~text
[9, 2, 3, 5, 8, 6, 7]
~~~

Tree stays complete, yet 9 exceeds its children 2 and 3, violating heap order.

### 7.2. Step 2 — Pick the Smaller Child to Swap

Compare 9 with children 2 and 3; pick **2**:

~~~text
[2, 9, 3, 5, 8, 6, 7]
~~~

Value 9 at index 1 has children 5 and 8; pick 5:

~~~text
[2, 5, 3, 9, 8, 6, 7]
~~~

Value 9 at index 3 has no children. Heap is valid.

### 7.3. Sift-Down Rule

1. Set i at the root or target repair position.
2. Find the child with the **smallest** key among existing left and right children.
3. If key at i is no greater than that smallest child's key, stop.
4. Otherwise swap with that child and continue from the new position.

For a **max-heap**, reverse the rule: pick the **larger child** and swap when parent is smaller than that child.

### 7.4. Complexity

- **peek/root:** O(1), provided heap is non-empty.
- **pop:** O(log n) worst case as the replacement element can travel from root to leaf.
- **Auxiliary space** of iterative sift-down: O(1).

When empty, `pop` must raise an error or return an empty indicator per contract. Python's `heapq.heappop` on an empty list raises **IndexError**.

## 8. Simulating a Binary Heap in Python

The code below implements a **min-heap for numeric keys** to reveal the internals; in real projects, prefer the standard library when only push/pop are needed.

~~~python
class MinHeap:
    def __init__(self):
        self.data = []

    def __len__(self):
        return len(self.data)

    def peek(self):
        if not self.data:
            raise IndexError("peek from empty heap")
        return self.data[0]

    def push(self, value):
        a = self.data
        a.append(value)
        i = len(a) - 1

        while i > 0:
            parent = (i - 1) // 2
            if a[parent] <= a[i]:
                break
            a[parent], a[i] = a[i], a[parent]
            i = parent

    def pop(self):
        a = self.data
        if not a:
            raise IndexError("pop from empty heap")

        result = a[0]
        last = a.pop()

        if a:
            a[0] = last
            i = 0
            n = len(a)

            while True:
                left = 2 * i + 1
                if left >= n:
                    break

                right = left + 1
                smaller = left

                if right < n and a[right] < a[left]:
                    smaller = right

                if a[i] <= a[smaller]:
                    break

                a[i], a[smaller] = a[smaller], a[i]
                i = smaller

        return result


h = MinHeap()
for x in [7, 2, 9, 1, 5, 3]:
    h.push(x)

print(h.peek())                # 1
print([h.pop() for _ in range(len(h))])
# [1, 2, 3, 5, 7, 9]
~~~

### 8.1. Edge Cases to Test

- Empty heap: peek/pop raise per contract.
- Single element: pop returns that element and leaves heap empty.
- Two elements: only left child exists; never access right child out of bounds.
- Duplicate equal values: parent equal to child does not violate invariant.
- Negative numbers and 0: valid under consistent numeric comparison.
- **NaN** or incomparable types: require explicit data policy; never feed straight into a heap as normal numeric keys.

### 8.2. Invariants and Short Proof

**Push:** Before adding, the heap is valid. Appending at the end can only violate heap order along the path from the new element to the root. Sift-up repairs each violated parent–child pair and stops once order holds; other branches remain untouched.

**Pop:** Before extracting, the root is the minimum element. Moving the last node to the root preserves completeness; subtrees remain ordered. Sift-down moves the replacement down into its valid spot, restoring parent–child order.

Correctness does not rely on the whole array being sorted, but on **local invariants** combined with completeness.

## 9. Building a Heap from an Array: Why Is Heapify O(n)?

Suppose we have n elements in an array and want to turn it into a heap.

Two approaches:

1. **Repeated push:** n pushes, upper-bounded by O(n log n) time.
2. **Bottom-up heapify:** start at the last internal node and sift-down backward toward the root; total time **O(n)**.

### 9.1. Bottom-Up Algorithm

Every leaf is already a valid one-node heap. Under 0-based indexing, nodes with children occupy indices:

\[
0,1,\ldots,\lfloor n/2\rfloor-1.
\]

Iterate backward from \(\lfloor n/2\rfloor-1\) down to 0, calling sift-down at each node. Upon reaching node i, its child subtrees are already valid heaps.

Python library example:

~~~python
import heapq

a = [9, 4, 7, 1, 3, 8, 2]
heapq.heapify(a)

print(a[0])  # 1
# Do not assume the entire list a is sorted ascending.
~~~

### 9.2. Why Not O(n log n)?

At first glance, there are O(n) nodes and each sift-down takes at most O(log n), making O(n log n) a **valid yet loose upper bound**. Tighter analysis:

- Roughly half the nodes are **leaves**, needing zero sift-downs.
- Roughly one-quarter of nodes sit at most one level above leaves.
- Roughly one-eighth sit at most two levels above leaves.
- Very few nodes near the root can travel many levels down.

Total work is bounded by an expression of the form:

\[
T(n)\le Cn\sum_{h=0}^{\infty}\frac{h}{2^{h+1}}.
\]

The series converges to a constant, so:

\[
\boxed{T_{heapify}(n)=O(n).}
\]

With bounded-size key comparisons, building a heap of n items also has lower bound Ω(n) in this model, commonly written **Θ(n)**.

### 9.3. Do Not Confuse Heapify with Sort

**heapify(a)** puts `a` into a state satisfying the heap invariant. It **does not sort all elements in the array**.

To extract all elements in ascending order requires calling **heappop** n times, totaling O(n log n). That is a different task.

## 10. Using `heapq` in Python

The standard library **heapq** provides min-heap operations directly on a **list**.

~~~python
import heapq

h = []

heapq.heappush(h, 5)
heapq.heappush(h, 2)
heapq.heappush(h, 8)
heapq.heappush(h, 1)

print(h[0])                  # 1
print(heapq.heappop(h))      # 1
print(heapq.heappop(h))      # 2
print(len(h))                # 2
~~~

### 10.1. Common Operations

| Function / operation | Meaning | Typical time |
| --- | --- | --- |
| **heapq.heapify(h)** | Transform list into a min-heap in place | O(n) |
| **heapq.heappush(h, x)** | Add x | O(log n) |
| **heapq.heappop(h)** | Extract smallest element | O(log n) |
| **h[0]** | Inspect smallest element if h non-empty | O(1) |
| **heapq.heappushpop(h, x)** | Push x then pop smallest in one combined call | O(log n) worst case |
| **heapq.heapreplace(h, x)** | Pop old smallest then push x | O(log n), requires non-empty heap |
| **heapq.nsmallest(k, items)** | Return k smallest items | Depends on k and implementation |
| **heapq.nlargest(k, items)** | Return k largest items | Depends on k and implementation |

**heappushpop** and **heapreplace** differ:

- `heappushpop(h, x)` returns the **smallest element after adding x**; x itself may be returned, leaving the old heap intact.
- `heapreplace(h, x)` always returns the **old root**, then inserts x; x may be smaller than the value returned.

Example:

~~~python
h1 = [3, 5, 7]
heapq.heapify(h1)
print(heapq.heappushpop(h1, 1))  # 1
print(h1[0])                     # 3

h2 = [3, 5, 7]
heapq.heapify(h2)
print(heapq.heapreplace(h2, 1))  # 3
print(h2[0])                     # 1
~~~

Do not call `heapreplace` on an empty heap: it raises `IndexError`.

### 10.2. Is There a Built-In Max-Heap?

A common technique for numeric keys is pushing **negated values**:

~~~python
import heapq

scores = [72, 95, 81]
max_heap = []

for score in scores:
    heapq.heappush(max_heap, -score)

print(-heapq.heappop(max_heap))  # 95
print(-heapq.heappop(max_heap))  # 81
~~~

Negation only works for **numeric keys with valid negation**; it cannot apply directly to strings or arbitrary objects. For complex data, construct an appropriate comparison key or use a max-heap API if verified available in your specific Python runtime version.

## 11. Storing Multi-Field Records in a Heap

Tasks are rarely just a bare number:

~~~text
task_id: "grading-17"
priority: 2
created_at: "..."
payload: {...}
~~~

A common pattern is pushing **tuples**, as Python compares tuples lexicographically: compare the first field, then the next on ties.

~~~python
import heapq

heap = []
heapq.heappush(heap, (3, "notify"))
heapq.heappush(heap, (1, "urgent"))
heapq.heappush(heap, (2, "grade"))

while heap:
    priority, name = heapq.heappop(heap)
    print(priority, name)

# 1 urgent
# 2 grade
# 3 notify
~~~

Here **smaller priority numbers are processed first**. If two tasks share the same priority, Python compares **name** lexicographically, so output **does not reflect insertion time**.

### 11.1. The Tie-Breaking Problem

Suppose we push:

~~~python
heapq.heappush(heap, (1, {"task": "A"}))
heapq.heappush(heap, (1, {"task": "B"}))
~~~

Both items share priority 1; when comparing ties reaches the dictionary, Python 3 does not define `<` between two dicts. This raises **TypeError**. Failing mid-operation can even leave the heap list unreliable to reuse without inspection.

Never depend on payloads happening to be comparable. Better practice is **separating comparison keys from payload** and adding a unique tie-breaker key.

## 12. Stability: Using an Arrival-Order Counter

**A heap does not automatically guarantee FIFO among equal-priority items.** To serve equal-priority tasks in insertion order, include an **arrival sequence number** in the tuple key.

~~~python
import heapq
from itertools import count

sequence = count()
queue = []

def add_task(task, priority):
    heapq.heappush(
        queue,
        (priority, next(sequence), task)
    )

add_task({"name": "A"}, 2)
add_task({"name": "B"}, 1)
add_task({"name": "C"}, 2)
add_task({"name": "D"}, 1)

while queue:
    priority, order, task = heapq.heappop(queue)
    print(priority, order, task["name"])

# 1 1 B
# 1 3 D
# 2 0 A
# 2 2 C
~~~

Tuples compare by:

1. **priority** ascending;
2. **sequence** ascending on priority ties;
3. **task** is never compared because sequence is unique within the queue.

This achieves **priority first, FIFO among equal-priority items** by arrival order.

### 12.1. Distinguishing Stability from Determinism

- **Tie stability:** preserves arrival order within the queue.
- **Determinism:** identical event sequences and rules yield identical results.
- **Business correctness:** may also require deadlines, job types, or custom scheduling rules.

In distributed systems, arrival order on two machines may differ. A local counter records only **receipt order within a single queue**, not a global causal order across all events.

## 13. Changing Priority and Deleting Tasks: Where Heaps Get Tricky

Suppose a task at priority 5 is promoted to priority 1 so the queue picks it sooner.

**`heapq` provides no direct decrease-key by task ID** or arbitrary O(log n) deletion. Why?

- A heap tracks element indices in its array, yet **has no built-in mapping from task ID to current heap index**.
- Finding an arbitrary task by scanning the array costs O(n).
- Once the index is known, updating the key and running sift-up/sift-down works, provided every swap also updates the ID → index map.

### 13.1. Approach 1 — Indexed Heap

Maintain an auxiliary dictionary:

~~~text
task_id -> heap_index
~~~

Whenever two heap items swap, update both indices in the dictionary. This supports:

- Locating a task in expected O(1).
- Updating priority and sifting up or down in O(log n).
- Removing a task by swapping with the last slot and repairing in O(log n).

However, implementation is more complex and must maintain the invariant that **the dictionary always matches actual heap indices**.

### 13.2. Approach 2 — Lazy Deletion

An easy strategy with `heapq` **does not search/remove the old entry immediately**. On priority change:

1. Push a **new entry** onto the heap.
2. Update a dictionary tracking which entry is **currently valid** for each task ID.
3. On pop, discard stale entries.
4. Return only currently valid entries.

~~~python
import heapq
from itertools import count

class UpdatablePriorityQueue:
    def __init__(self):
        self.heap = []
        self.current = {}  # task_id -> (priority, sequence)
        self.sequence = count()

    def add_or_update(self, task_id, priority):
        order = next(self.sequence)
        self.current[task_id] = (priority, order)
        heapq.heappush(self.heap, (priority, order, task_id))

    def remove(self, task_id):
        # Average O(1); old entry stays in heap until popped.
        return self.current.pop(task_id, None) is not None

    def pop(self):
        while self.heap:
            priority, order, task_id = heapq.heappop(self.heap)
            if self.current.get(task_id) == (priority, order):
                del self.current[task_id]
                return task_id, priority
        raise IndexError("pop from empty priority queue")

    def __len__(self):
        # Active task count, not total entries in heap.
        return len(self.current)


q = UpdatablePriorityQueue()
q.add_or_update("A", 5)
q.add_or_update("B", 2)
q.add_or_update("A", 1)

print(q.pop())  # ('A', 1)
print(q.pop())  # ('B', 2)
print(len(q))   # 0
~~~

### 13.3. Trade-Offs of Lazy Deletion

Pros:

- No need to update indices on every swap.
- Each add/update calls `heappush` in O(log m), where m is **total entries in the heap**, including stale ones.
- Each stale entry is skipped at most once on pop, so skipping work amortizes across an operation sequence.

Cons:

- **The heap may accumulate many stale entries**, far outnumbering active tasks.
- A single `pop` might discard many stale entries, so **worst-case O(log n) for an individual pop is not guaranteed** if n counts active tasks only.
- Without pops or under heavy updates, memory can grow substantially.

For long-running services, consider **rebuilding the heap from active entries** at a threshold, or using an indexed heap if updates are continual. Rebuilding costs O(m) in inspected entries, yet caps heap bloat.

## 14. The Top-k Problem: Why Use a Min-Heap for Highest Scores?

Suppose there are n submissions and we only want the **k highest-scoring submissions**. Sorting all n records costs O(n log n), even when only k items are output.

One solution maintains a **min-heap of size k**:

1. Insert the first k candidates into the heap.
2. The heap root is the **weakest candidate currently in the top-k**.
3. For each new candidate, if it beats the root, replace the root with the new candidate.
4. After scanning everything, the heap holds the k best candidates per the defined rule.
5. If descending output is required, sort or pop those final k items.

### 14.1. Python Code with Tie-Breaking

Requirement: higher score is better; on score ties, **earlier arrivals** come first. Assume each record has a valid numeric **score**.

~~~python
import heapq

def top_k(records, k):
    if type(k) is not int or k < 0:
        raise ValueError("k must be a non-negative integer")
    if k == 0:
        return []

    heap = []

    for index, record in enumerate(records):
        score = record["score"]

        # Better key is (larger score, smaller index).
        # In a min-heap, the weakest candidate has the smallest tuple.
        entry = (score, -index, record)

        if len(heap) < k:
            heapq.heappush(heap, entry)
        elif entry[:2] > heap[0][:2]:
            heapq.heapreplace(heap, entry)

    # Return descending score, breaking ties by ascending original index.
    return [
        entry[2]
        for entry in sorted(heap, key=lambda e: (-e[0], -e[1]))
    ]


records = [
    {"id": "A", "score": 8},
    {"id": "B", "score": 9},
    {"id": "C", "score": 9},
    {"id": "D", "score": 7},
]

print([x["id"] for x in top_k(records, 2)])
# ['B', 'C']
~~~

The key \((score,-index)\) favors higher scores; on ties, earlier arrivals have larger \(-index\) and are retained first. The **unique index** also prevents Python from comparing payload dictionaries when numeric scores tie.

### 14.2. Cost Analysis

For n elements and k>0:

- Heap space is **O(min(k,n))**.
- Each candidate once the heap has k items takes at most O(log k) to replace the root.
- Scanning cost is typically **O(n log k)** worst case when n≥k.
- Sorting the final k results for ordered output costs **O(k log k)**.

Total time can be written:

\[
T(n,k)=O(n\log(k+1)+k\log(k+1)).
\]

When k is small relative to n, memory and work are much lower than sorting all items. When k approaches n, gains shrink; `sorted` or another selection algorithm may fit better.

### 14.3. Define "Top-k" on Ties

At least two policies exist:

1. **Return exactly k records:** requires a tie-breaker such as timestamp or ID.
2. **Return all records tied at the k-th rank:** output count can **exceed k**, so a fixed size-k heap alone cannot retain every tied item.

These policies differ in both outputs and memory cost. One cannot pick the exact data structure until "top-k" tie semantics are defined.

## 15. Heapsort: Sorting Completely with a Heap

Heaps also power **heapsort**.

To sort an array ascending using an **in-place max-heap**:

1. Turn the array into a max-heap.
2. Swap the root (largest element) with the last element of the unsorted prefix.
3. Shrink the effective heap size by one.
4. Sift-down from the root to restore the heap.
5. Repeat until no unsorted prefix remains.

~~~text
Initial max-heap:    [9, 7, 8, 2, 5, 6, 3]
Extract root 9:      [3, 7, 8, 2, 5, 6 | 9]
Repair left heap:    [8, 7, 6, 2, 5, 3 | 9]
Extract root 8:      [... | 8, 9]
...
Final:               [2, 3, 5, 6, 7, 8, 9]
~~~

The bar **|** separates the active heap from the sorted suffix placed into final ascending positions.

### 15.1. Complexity

- Bottom-up max-heap construction: O(n).
- n−1 root extractions and heap repairs: O(n log n).
- Total time: **O(n log n)** even in the worst case.
- A **truly in-place** heapsort uses **O(1) auxiliary space** for iterative swapping/sift-down.

Implementing sort by **copying into a heap and repeatedly popping into a new output list** uses **O(n)** auxiliary space. Distinguish in-place heapsort from using a priority queue as an intermediate buffer.

### 15.2. Is Heapsort Stable?

**Standard in-place heapsort is not stable**: equal-key records can change relative order when roots swap with trailing elements.

If stability matters, you can:

- Pick a stable sorting algorithm (such as merge sort with stable merging).
- Attach the **original index** as a secondary key, accounting for the extra index storage or representation cost.

Stable sorting is a **business requirement**, not an inherent property of heaps.

## 16. Application: Dijkstra and Shortest Paths

In a directed or undirected graph with **non-negative edge weights**, **Dijkstra's algorithm** computes shortest distances from a source vertex to all reachable vertices.

The priority queue stores candidates:

~~~text
(tentative distance, vertex)
~~~

Each step extracts the candidate with the **smallest distance** to process next.

### 16.1. Example

~~~mermaid
flowchart LR
    A["A"] -->|4| B["B"]
    A -->|1| C["C"]
    C -->|2| B
    B -->|1| D["D"]
    C -->|7| D
~~~

Distances:

- A → C = 1.
- A → C → B = 1 + 2 = 3, shorter than A → B = 4.
- A → C → B → D = 1 + 2 + 1 = 4, shorter than A → C → D = 8.

### 16.2. Python Code with `heapq`

~~~python
import heapq
from math import inf

def dijkstra(graph, source):
    # graph[u] = list of (v, weight), with weight >= 0.
    distances = {source: 0}
    heap = [(0, source)]

    while heap:
        dist_u, u = heapq.heappop(heap)

        # Skip stale entry: a shorter distance was already found.
        if dist_u != distances.get(u, inf):
            continue

        for v, weight in graph.get(u, []):
            if weight < 0:
                raise ValueError("Dijkstra requires non-negative weights")

            candidate = dist_u + weight
            if candidate < distances.get(v, inf):
                distances[v] = candidate
                heapq.heappush(heap, (candidate, v))

    return distances


graph = {
    "A": [("B", 4), ("C", 1)],
    "B": [("D", 1)],
    "C": [("B", 2), ("D", 7)],
    "D": [],
}

print(dijkstra(graph, "A"))
# {'A': 0, 'B': 3, 'C': 1, 'D': 4}
~~~

This snippet uses **lazy duplicate entries**: when a shorter distance is discovered, we push a fresh entry rather than hunting down the old one for decrease-key. When popping an old entry, we compare against `distances` and skip it.

**Example assumptions:** finite numeric weights with valid comparison, and no negative edges in the explored portion. For software requiring whole-graph validation upfront, validate all input edges beforehand rather than only edges reached during traversal.

### 16.3. Why Are Non-Negative Weights Essential?

Dijkstra relies on the property that when the unvisited vertex with minimum tentative distance is selected under non-negative weights, no path through remaining unprocessed vertices can reduce its distance later in the standard correctness proof.

With negative edges, that guarantee breaks. Use an algorithm like Bellman–Ford when negative weights are allowed and negative cycles must be handled appropriately.

### 16.4. Complexity

With adjacency lists, **V** vertices, and **E** edges, each distance relaxation can push a new entry. The heap may hold stale entries, bounded by O(E) updates.

A clean upper bound for the lazy-heap version is:

\[
O((V+E)\log(V+E))
\]

time in the unit-comparison model, and **O(V+E)** worst-case auxiliary space (for heap and `distances`). On standard simple graphs, this is often simplified to O((V+E)log V), since \(\log E=O(\log V)\) when E is polynomially bounded in V.

If using a structure supporting decrease-key directly, cost bounds can differ.

## 17. Application: Merging k Sorted Sequences

Suppose you have k log files, each already sorted ascending by timestamp. You need a single merged timestamp-ordered stream without loading everything into RAM.

**Idea:** hold the **current front element** of each stream in a min-heap. Repeatedly extract the smallest element, emit it, and pull the next element from whichever stream supplied it.

### 17.1. Example

~~~text
Stream A: 1, 4, 9
Stream B: 2, 5, 8
Stream C: 3, 6, 7

Output: 1, 2, 3, 4, 5, 6, 7, 8, 9
~~~

### 17.2. Python Code

~~~python
import heapq

def merge_sorted_streams(streams):
    iterators = [iter(stream) for stream in streams]
    heap = []

    for stream_id, iterator in enumerate(iterators):
        value = next(iterator, None)
        if value is not None:
            heapq.heappush(heap, (value, stream_id))

    while heap:
        value, stream_id = heapq.heappop(heap)
        yield value

        next_value = next(iterators[stream_id], None)
        if next_value is not None:
            heapq.heappush(heap, (next_value, stream_id))


streams = [
    [1, 4, 9],
    [2, 5, 8],
    [3, 6, 7],
]
print(list(merge_sorted_streams(streams)))
# [1, 2, 3, 4, 5, 6, 7, 8, 9]
~~~

This snippet assumes **`None` is not a valid data element**, as `None` signals stream exhaustion. If streams can yield `None`, use a **unique sentinel object** to separate "stream exhausted" from "valid `None` value."

### 17.3. Complexity

With N total elements across k non-empty streams:

- Heap holds at most k entries.
- Each element is popped once and mostly replaced by a successor.
- Time: **O(N log k)** when k≥2.
- Auxiliary space for heap and iterators: **O(k)**, excluding buffers held by input sources.

When sources are **file iterators**, we merge without holding all N elements in RAM. However, collecting all outputs into a **list** (like the `print` line above) adds O(N) memory. In streaming systems, consume the generator lazily and write incrementally to keep the memory advantage.

## 18. Application: Event Scheduling and Operating Systems

### 18.1. Timestamp-Driven Event Processor

A discrete-event simulator can store:

~~~text
(timestamp, sequence, event)
~~~

A min-heap picks the event with the smallest timestamp; on equal timestamps, `sequence` ensures deterministic execution order.

Example:

~~~python
import heapq
from itertools import count

seq = count()
events = []

heapq.heappush(events, (10, next(seq), "send_email"))
heapq.heappush(events, (3, next(seq), "retry_job"))
heapq.heappush(events, (3, next(seq), "refresh_cache"))

while events:
    timestamp, order, event = heapq.heappop(events)
    print(timestamp, event)

# 3 retry_job
# 3 refresh_cache
# 10 send_email
~~~

### 18.2. Schedulers and Priority Queues

An OS or runtime may use a priority structure inside its scheduler, yet a **complete scheduling policy** also covers:

- Can a running job be preempted?
- Can low-priority tasks suffer **starvation**?
- Are there CPU quotas per task or group?
- Are there deadlines and estimated runtimes?
- Can a task block on I/O or lock contention?
- Are there multiple CPU cores, multiple workers, or dynamic priorities?

**A heap solves selecting the highest-priority waiting element.** It does not automatically provide fairness, multi-core scheduling, resource control, or preemption of running tasks.

### 18.3. Starvation and Aging

If high-priority tasks keep arriving continuously, low-priority tasks may wait forever. Some systems apply **aging**: gradually boosting the priority of long-waiting tasks.

However, if priorities change over time, the heap must be **updated or rebuilt** accordingly. One cannot mutate a priority field inside an object without repairing the heap and expect the heap-order invariant to survive.

A solid policy specifies **fairness**, **maximum wait bounds if any**, **SLAs**, and scheduling overhead.

## 19. Application: Processing Tasks from Networks and Databases

A service ingesting requests from multiple sources can dispatch work via a priority queue:

~~~text
API / message broker
         |
         v
  Validate / authorize
         |
         v
   Priority queue
         |
         v
      Workers
         |
         v
   DB / Storage
~~~

### 19.1. Business Questions to Clarify

- Does **smaller number** or **larger number** mean higher priority?
- On ties, FIFO or by creation time/ID?
- Can waiting tasks have their **priority updated**?
- How are cancelled or expired tasks handled?
- Are there queue size limits and backpressure?
- If a worker crashes, how are in-flight tasks re-queued?
- Is global ordering needed across multiple machines?
- Must the queue be persisted durably across process restarts?

An in-RAM heap **is not automatically a durable queue**. If the process exits, in-memory items vanish. Systems require persistent storage, acknowledgements, retries, and deduplication where business rules demand them.

### 19.2. Priority Order Does Not Mean Completion Order

Even if task A is dequeued before B, A may finish after B if:

- Multiple workers run concurrently.
- A waits longer on network/disk I/O.
- B is smaller or has fewer dependencies.
- A retries after a failure.

Distinguish **selection order to start work** from **completion order**. A priority queue does not enforce completion order across parallel tasks.

### 19.3. Protecting Resources

A service can overload even though heap operations are O(log n), because:

- n grows huge, exhausting RAM.
- Task execution takes far longer than push/pop.
- Payloads are large; entries pin heavy data in memory.
- Frequent priority updates bloat a lazy-deletion heap with stale entries.
- Producers submit faster than workers drain.

Apply **bounded queues**, **backpressure**, **queue depth and wait latency metrics**, and proper persistence and error handling.

## 20. Concurrency: `heapq` vs. `PriorityQueue`

In Python, **`heapq`** is a module of functions operating on plain lists; it **provides no synchronization for multiple threads mutating the heap concurrently**.

When multiple threads push/pop on a shared queue within one process, use **`queue.PriorityQueue`**, which includes locking for queue operations.

~~~python
from queue import PriorityQueue
from itertools import count

q = PriorityQueue()
seq = count()

q.put((2, next(seq), "background"))
q.put((1, next(seq), "urgent"))
q.put((2, next(seq), "notify"))

print(q.get())  # (1, 1, 'urgent')
print(q.get())  # (2, 0, 'background')
print(q.get())  # (2, 2, 'notify')
~~~

### 20.1. What `PriorityQueue` Does Not Automatically Guarantee

- Does not turn end-to-end task execution into an atomic transaction.
- Does not guarantee **completion in priority order** across multiple consumers.
- Does not synchronize data across multiple processes or machines.
- Does not automatically handle task failures, retries, or durability.
- Does not enforce fairness across priority tiers.

A **thread-safe queue** solves only **concurrent access to the queue structure itself**. System correctness still depends on domain contracts and operations outside the queue.

### 20.2. Comparison Keys Must Still Be Valid

`PriorityQueue` can still fail comparing tuples or payloads if key fields lack a consistent total order. A sequence counter avoids directly comparing payloads on priority ties.

## 21. When Is a Heap a Good Choice and When Not?

| Structure | Peek top priority | Insert | Extract top priority | Find / delete arbitrary item | Characteristics |
| --- | --- | --- | --- | --- | --- |
| **Unsorted array** | O(n) scan | O(1) amortized at end | O(n) to scan and remove | O(n) search | Fast insert, slow extract-min |
| **Sorted array** | O(1) if extremum at front/end | O(n) to find and shift | O(1) at end; O(n) if front pop shifts | O(log n) search + O(n) shift | Convenient full sorted traversal |
| **Binary heap** | O(1) | O(log n) | O(log n) | O(n) search without extra index | Balanced push/pop |
| **Balanced search tree** | O(log n) without auxiliary min pointer | O(log n) | O(log n) | O(log n) with key lookup | Supports key lookup and sorted scans |
| **Hash map** | No natural priority order | O(1) average | Does not support direct min | O(1) average by key | Fast lookup by identity |

**This table describes typical implementations**, not guarantees for every library. A sorted array keeping **min at the end** can pop min in O(1), yet inserting a new item still shifts O(n). State sort direction and extremum placement when evaluating.

### 21.1. Heaps Fit When

- New items are frequently added.
- The **current best element** is frequently extracted.
- Full sorting of all elements after every edit is unnecessary.
- O(log n) cost for insert/extract is acceptable.
- Stored item count is bounded or controlled.

### 21.2. Heaps Do Not Automatically Solve When

- You must check quickly if an ID exists in the queue without an extra index.
- You repeatedly need the 17th-ranked element.
- You need O(log n) arbitrary deletion by ID without maintaining positions.
- You want to iterate all items in ascending order without popping or copying.
- You want strict FIFO with no priority—a deque is simpler.
- You need a durable, distributed, transactional queue—additional system infrastructure is required.

## 22. Heap Variants and Lesson Scope

### 22.1. d-ary Heap

A heap can have **d children per node** instead of two. For constant d > 1:

- Height is roughly \(O(\log_d n)\).
- Sift-up crosses fewer levels.
- Sift-down inspects more children per level, increasing comparisons with d.

This is a useful trade-off in certain priority queue designs, though optimal d depends on implementation and workload.

### 22.2. Binomial and Fibonacci Heaps

Advanced heaps support operations like **merge (meld)** or **decrease-key** with different theoretical guarantees.

For example, Fibonacci heaps achieve **O(1) amortized** decrease-key in suitable theoretical models, yet implementation and constant factors are more complex than binary heaps.

Never assume a structure with better asymptotic Big-O on one operation always runs faster on real workloads. For typical push/pop workloads, binary heaps are usually simpler and faster.

### 22.3. Heap Memory Differs from Binary Heaps

The word **heap** also appears in **heap memory**: the region for dynamic memory allocation in runtimes. **Heap memory and the heap data structure are unrelated concepts.**

Same name, different meanings:

- **Heap data structure:** maintains priority order via parent–child relations.
- **Heap memory:** dynamic storage pool for objects, managed by various allocator algorithms and internal structures.

Never confuse the two when reading OS or runtime documentation.

## 23. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming a heap array is fully sorted | Wrong search or iteration | Rely only on root extremum and parent–child invariant |
| Forgetting completeness | Breaks height analysis | Append at end; replace root with last node on pop |
| Mixing 0-based and 1-based formulas | Wrong parent/child access | Use one indexing convention consistently |
| Comparing only left child in sift-down | Misses smaller right child | Pick the child with best priority key |
| Popping empty heap unchecked | Unexpected IndexError | Define empty-heap contract |
| Assuming heaps are stable by default | Equal-priority tasks reorder | Add sequence/tie-breaker |
| Using dict as second tuple field | TypeError on priority ties | Use `(priority, unique_order, payload)` |
| Mutating priority in place inside heap | Breaks heap-order invariant | Use proper update/sift or lazy deletion |
| Lazy deletion without clearing stale entries | RAM grows despite few active tasks | Rebuild and set limits |
| Using max-heap to track top-k largest | Hard to evict weakest of the k | Typically use a size-k min-heap |
| Sharing `heapq` across threads without locks | Race conditions | Synchronize or use `PriorityQueue` |
| Running Dijkstra with negative edges | Incorrect paths | Validate weights; pick suitable algorithm |
| Ignoring task and I/O costs | Fast heap, slow service | Measure end-to-end and control resources |
| Using float NaN as priority | Breaks comparison ordering | Reject or normalize values |
| Assuming priority dictates completion order | Parallel tasks finish out of order | Separate dequeue order from completion |
| Omitting original order on top-k ties | Nondeterministic/unclear results | Specify explicit tie-breaker |

## 24. Testing Heaps by Invariant and Behavior

A thorough test suite checks **not only ascending pop outputs**, but also completeness and parent–child order after operation sequences.

### 24.1. Min-Heap Verification Function

~~~python
def is_min_heap(a):
    n = len(a)
    for i in range(n):
        left = 2 * i + 1
        right = 2 * i + 2

        if left < n and a[i] > a[left]:
            return False
        if right < n and a[i] > a[right]:
            return False

    return True


print(is_min_heap([1, 2, 3, 5, 8, 6, 7]))  # True
print(is_min_heap([5, 1, 3]))              # False
~~~

Because the array stores nodes contiguously level by level, completeness is encoded in the representation; the function checks the **heap-order property**. It assumes keys support proper comparisons.

### 24.2. Cross-Checking Against `sorted` on Small Sets

~~~python
import heapq

samples = [
    [],
    [5],
    [2, 2, 2],
    [9, -1, 3, 0, -7],
    list(range(20, -1, -1)),
]

for values in samples:
    heap = values[:]
    heapq.heapify(heap)

    assert is_min_heap(heap)
    popped = [heapq.heappop(heap) for _ in range(len(heap))]

    assert popped == sorted(values)

print("All sample heap checks passed")
~~~

Comparing against `sorted` tests **repeatedly extracting the minimum**. For priority queues with payloads and tie-breakers, also test **ties**, **cancellations**, **updates**, and **stale entries**.

### 24.3. Testing Correctness and Resources

Include cases for:

- Empty, single-element, and two-element heaps.
- Already ascending, descending, and random arrays.
- Many duplicate keys; negative numbers and 0.
- Interleaved push/pop sequences; draining completely then reusing.
- Updating the same task ID multiple times.
- Deleting a task whose old entries remain in the heap.
- Large element counts, monitoring memory growth.
- Producers outpacing consumers; full queues.
- Invalid priorities or incomparable values.

Finite tests catch bugs, while push/pop invariant arguments explain **why the structure stays valid for any valid sequence**, not just tested samples.

## 25. Practice Exercises

### Exercise 1 — Priority Queue or FIFO?

A system receives A(priority=4), B(priority=1), C(priority=3), D(priority=1) in order A, B, C, D. Suppose **smaller numbers are served first**, and all arrive before popping begins.

1. What order does FIFO give?
2. In what priority-group order does a priority queue return them?
3. If FIFO is required among equal-priority tasks, what is the exact order?

### Exercise 2 — Checking Min-Heap Validity

Which arrays are valid min-heaps?

~~~text
A = [1, 4, 2, 8, 7, 3]
B = [1, 5, 2, 3, 7, 4]
C = [2, 3, 4, 5, 8, 7]
~~~

Explain using parent–child relations, not whether the whole sequence is sorted.

### Exercise 3 — Parent and Child Indices

In a 0-based heap with n=11, at what indices are the parent, left child, and right child of node i=4? Are both child indices valid?

### Exercise 4 — Sift-Up

Initial min-heap:

~~~text
[2, 5, 3, 9, 8, 6, 7]
~~~

Push 1. Record the array after each swap until valid.

### Exercise 5 — Sift-Down

Given min-heap:

~~~text
[1, 2, 3, 5, 8, 6, 7, 9]
~~~

Execute pop. What value is returned? After moving the last node to the root, what are the repair steps?

### Exercise 6 — Complexity

State Big-O time for: peek, push, pop, bottom-up heapify, n sequential pushes, and n pops after building the heap.

### Exercise 7 — Why Is Heapify Not O(n log n)?

Explain why calling sift-down on roughly n/2 nodes does not cost n log n under tight analysis, even though each sift-down has an O(log n) upper bound.

### Exercise 8 — Tuples and Stability

Why can a priority queue storing `(priority, payload)` error when two priorities tie and payloads are incomparable? How does an arrival counter solve this?

### Exercise 9 — Lazy Deletion

Task X is added with priority 5, then updated to priority 1 by pushing a new entry. Why cannot every popped entry be treated as live? With 10,000 updates and few pops, what happens to heap memory?

### Exercise 10 — Top-k

Scores:

~~~text
A=8, B=9, C=7, D=10, E=9
~~~

Find top-3, breaking ties in favor of earlier arrivals. What is the result? Why use a **size-3 min-heap** rather than a max-heap of all n elements?

### Exercise 11 — Dijkstra

A graph has edge A→B weight 4, A→C weight 1, C→B weight 2, B→D weight 1, C→D weight 7. What are shortest distances from A to B, C, D? Why does an entry for B with distance 4 become stale?

### Exercise 12 — Merge k Streams

Three sorted streams are `[1,4,9]`, `[2,5,8]`, and `[3,6,7]`. List initial heap entries, merged output order, and complexity in N total items and k streams.

### Exercise 13 — Heapsort and Space

What are worst-case time and typical auxiliary space of in-place max-heap heapsort? If copying the array and popping into a result list, does auxiliary space stay the same? Is standard heapsort stable?

### Exercise 14 — Task Queue Design

A grading service has urgent tasks, background tasks, cancellations, priority updates, and multiple workers. List at least six requirements to specify before choosing structures and implementation; distinguish task selection priority from completion order.

### Exercise 15 — Comparing Structures

For n tasks, the system primarily **inserts** and **extracts the highest-priority task**. Compare unsorted array, sorted array, binary heap, and balanced search tree. When is a heap better, and when might a structure supporting arbitrary key lookup/deletion help?

## 26. Suggested Solutions

**Exercise 1.** FIFO: A, B, C, D. By priority: priority-1 group first, then 3, then 4. With FIFO among equal priorities, order is **B, D, C, A**.

**Exercise 2.** A is valid: parent 1 ≤ 4,2; parent 4 ≤ 8,7; parent 2 ≤ 3. B is invalid because 5 at index 1 exceeds child 3 at index 3. C is valid because every parent is ≤ its children. Valid arrays need not be globally sorted.

**Exercise 3.** Parent \(\lfloor(4-1)/2\rfloor=1\); left child 9, right child 10. Both are valid since both are < n=11.

**Exercise 4.** Append at end: `[2,5,3,9,8,6,7,1]`. Swap with 9: `[2,5,3,1,8,6,7,9]`. Swap with 5: `[2,1,3,5,8,6,7,9]`. Swap with 2: **`[1,2,3,5,8,6,7,9]`**.

**Exercise 5.** Pop returns **1**. Place 9 at root: `[9,2,3,5,8,6,7]`; swap with 2: `[2,9,3,5,8,6,7]`; swap with 5: **`[2,5,3,9,8,6,7]`**.

**Exercise 6.** Peek O(1); push O(log n); pop O(log n); bottom-up heapify O(n); n pushes O(n log n); n pops O(n log n) worst case.

**Exercise 7.** Most nodes sit near leaves; very few near the root can sift down many levels. Summing costs by node height is bounded by \(n\sum_{h\ge0}h/2^{h+1}=O(n)\).

**Exercise 8.** When priorities tie, tuple comparison moves to payloads; incomparable payloads (like dicts) raise an error. Using **`(priority, unique_sequence, payload)`** breaks ties via sequence and preserves arrival order.

**Exercise 9.** The priority-5 entry is stale; without checking validity, it would run as a duplicate task or corrupt scheduling. Many updates create many stale entries, growing heap memory to O(number of updates) rather than O(active tasks). Prune on pop or rebuild by policy.

**Exercise 10.** Top-3: **D(10), B(9), E(9)**. A size-k min-heap keeps the weakest top-k candidate at its root so higher scores easily evict it. Space is O(k) instead of storing all n entries in a full heap.

**Exercise 11.** A→C=1; A→C→B=3; A→C→B→D=4. The entry for B at dist 4 came from edge A→B; later dist 3 via C is found, so when the dist-4 entry is popped it must be skipped as stale.

**Exercise 12.** Initially push `(1,A)`, `(2,B)`, `(3,C)`. Output **1,2,3,4,5,6,7,8,9**. Time O(N log k), auxiliary space O(k), excluding storing full output if materialized into a list.

**Exercise 13.** In-place heapsort has worst-case time O(n log n) and O(1) auxiliary space with iterative sift-down. Copying and building an output list makes auxiliary space O(n). Standard in-place heapsort is **not stable**.

**Exercise 14.** Clarify: smaller or larger number means higher priority; tie-breaking; deadlines; cancellation/update semantics; worker count; RAM and queue limits; persistence; error/retry handling; authorization; fairness policy; whether global determinism is required. Priority queues govern **which task starts**, not guaranteeing tasks **finish in the same order** across multiple workers or varying I/O.

**Exercise 15.** Unsorted arrays have O(1) amortized append yet O(n) min extraction; sorted arrays usually insert in O(n); heaps give O(log n) insert/extract-min and O(1) peek; balanced trees give O(log n) insert/search/delete by key when locatable. Heaps fit when mainly needing the **current best element**, whereas frequent lookup/deletion by ID favors an **indexed heap** or indexed search structure.

## 27. Self-Check List

Before using a heap or designing a priority queue:

- [ ] Defined **priority direction**: smaller number first or larger number first?
- [ ] Separated **priority queue ADT** from **binary heap implementation**?
- [ ] Maintained both **complete tree shape** and **parent–child order**?
- [ ] Used matching parent/child formulas for **0-based arrays**?
- [ ] Push appends at end and sifts up; pop replaces root with last node and sifts down?
- [ ] Defined behavior on empty heap?
- [ ] Distinguished heaps from **BSTs** and sorted arrays?
- [ ] Used **O(n) `heapify`** when initializing from an existing large array?
- [ ] Needed **FIFO among equal keys**, and added a sequence tie-breaker?
- [ ] Could payloads be incomparable types?
- [ ] Could priorities contain None/NaN or incompatible types?
- [ ] Need priority updates or deletions by ID?
- [ ] If using lazy deletion, are **stale entries** and RAM controlled?
- [ ] For top-k, clarified **exact k vs. including ties**?
- [ ] For Dijkstra, enforced **non-negative weights** and skipped stale entries?
- [ ] For stream merging, separated end-of-stream sentinel from valid data?
- [ ] For multi-threaded queues, used proper synchronization?
- [ ] For distributed systems, accounted for durability, retries, and consistency?
- [ ] Analyzed time/space in **n, k, V, E** and task processing costs?
- [ ] Tested heap invariants, edge cases, and large inputs?

## 28. Summary

A **priority queue** is an abstract data type managing items by **priority order** rather than strictly arrival order. A **binary heap** implements it efficiently through two invariants: **complete binary tree** shape and **parent–child** min-heap or max-heap order.

With an array-backed binary heap, **peek** at the root is O(1), **push/pop** are O(log n) worst case, and **bottom-up heapify** builds a heap from an array in O(n). A heap does not sort all elements and does not automatically preserve stability among equal-priority tasks. Priority updates or deletions by identifier require extra mechanisms such as **indexed heaps** or **lazy deletion**.

Classic applications include **top-k**, **heapsort**, **Dijkstra's algorithm**, **merging sorted streams**, **event simulators**, and **task scheduling**. Yet in real systems, fairness, completion order, concurrency contention, RAM limits, untrusted data, durability, and network latency must also be weighed.

The essential question is: **"How fast must I extract the top-priority item, must I arbitrarily update or delete items, and what business rules govern ties?"** Answering these clearly leads to the right structure, accurate cost analysis, and verifiable systems.
