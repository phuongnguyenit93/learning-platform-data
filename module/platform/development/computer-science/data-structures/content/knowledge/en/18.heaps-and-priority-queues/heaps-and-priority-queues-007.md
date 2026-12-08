# Changing Keys, Removing Elements, and the Need to Track Positions

A priority queue typically retrieves the highest- or lowest-priority element very quickly. In real applications, however, an element's priority can change after it has entered the queue: a job is escalated to urgent, a route discovers a better cost, or an event is canceled before execution time. We may also need to delete a specific element sitting in the middle of the heap. These operations raise an important question: **how do we locate the exact element in the heap to update or delete it?**

A binary heap stores elements in an array and guarantees only parent–child ordering. It does not sort the entire array. Therefore, if we know only an element's value or ID without knowing its position, finding an arbitrary element can take **O(n)**. Once the position is found, repairing the structure requires traversing only one path via **sift-up** or **sift-down**, taking O(log n). To make the locating step fast as well, we must store extra position information — typically a hash table mapping a stable ID to its current index in the heap array.

This lesson belongs to the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to select appropriate structures. This lesson explains how to change keys, remove arbitrary elements, why tracking positions is needed, and how to build an indexed priority queue that keeps the position map accurate across every swap.

## 1. Learning Objectives

After this lesson, you can:

1. Recall min-heap and max-heap invariants along with the array representation of binary heaps.
2. Explain why finding an arbitrary element in a heap usually takes O(n), even though peeking the extremum is O(1).
3. Distinguish key changes that require sift-up versus sift-down.
4. Remove an element at an arbitrary position by replacing it with the last element and restoring heap order.
5. State the position-table invariant: every ID maps to the element's exact current index in the heap.
6. Implement an indexed min-heap supporting push, peek, pop, change-priority, and remove by ID.
7. Update the position table during every swap so stale indices are never retained.
8. Handle duplicate priority keys using unique IDs and clear tie-breaking rules.
9. Analyze O(log n) operation times, expected O(1) ID lookup, and O(n) auxiliary space.
10. Compare indexed heaps with `heapq`/lazy deletion and choose an approach based on workload.

## 2. Review of Binary Heaps and Ordering Invariants

### 2.1. Min-Heap

A min-heap is a complete binary tree satisfying:

> Each parent node's key is less than or equal to each child's key.

The root holds the smallest key. Nodes in different branches are not necessarily ordered relative to one another.

~~~text
                 2
               /   \
              5     3
             / \   /
            9   7 8

Level-order array: [2, 5, 3, 9, 7, 8]
~~~

Here 2 ≤ 5 and 2 ≤ 3; 5 ≤ 9 and 5 ≤ 7; 3 ≤ 8. Yet there is no requirement that 5 be smaller than 3, nor that the array be ascending.

### 2.2. Max-Heap

A max-heap reverses the relationship:

> Each parent node's key is greater than or equal to each child's key.

The root holds the largest key. Key-update and element-removal operations follow the same structure, with comparisons inverted.

### 2.3. Array Index Formulas

With a 0-based array, a node at position i has:

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor
\]

\[
left(i)=2i+1,\qquad right(i)=2i+2.
\]

Child positions exist only if their index is less than the heap size. Thanks to completeness, a heap needs no per-node left/right pointers; a single array suffices.

### 2.4. Two Invariants to Preserve

Every heap update operation must preserve:

1. **Shape invariant:** nodes occupy contiguous slots from the start of the array, corresponding to a complete binary tree.
2. **Heap-order invariant:** every parent satisfies the order relation with its children.

Inserting at the end of the array preserves the shape invariant but may break heap order along the path from the new node to the root. Removing an element in the middle requires filling the gap with the last element to preserve complete shape, then repairing heap order.

## 3. Why Can't a Heap Find an Arbitrary Element in O(log n)?

A heap guarantees only parent–child ordering. For instance, in the min-heap:

~~~text
                 2
               /   \
              5     3
             / \   /
            9   7 8
~~~

To find the element with key 7, we cannot conclude from 7 being smaller or larger than the current node that we need to follow only one branch like a BST:

- 7 is larger than 2, yet 7 could reside in either subtree.
- 7 is larger than 5, yet the heap does not tell us whether it sits in 5's left or right branch.
- A heap has no ordering rule across subtrees.

In the worst case, all elements must be checked:

\[
T_{find\ arbitrary}=O(n).
\]

By contrast, the smallest element of a min-heap is always at the root, so peek-min is O(1). This is the difference between an **extremum query** and an **identity-based lookup**.

### 3.1. Knowing the Index Changes the Cost

If the caller already knows the element is at index i:

- Read the element: O(1).
- Change key and repair heap: O(log n).
- Delete element and repair heap: O(log n).

Thus, the bottleneck is not restoring heap order; the bottleneck is **knowing the current index i**.

### 3.2. Indices Are Unstable Across Swaps

Suppose element X is at index 5. A sift-up operation may swap X with its parent at index 2 and then move it to index 0. The old index 5 no longer points to X.

Consequently, callers cannot hold onto a raw index over time if the heap mutates. We need a stable handle or a position-tracking structure updated on every swap.

## 4. Changing a Key: When to Sift-Up, When to Sift-Down?

In this section, consider a **min-heap**.

Suppose an element at position i has old key k and is changed to new key k'.

### 4.1. Decreasing a Key: Sift-Up

If k' < k, the element becomes smaller. Relationships with its children stay valid because previously:

\[
k \le key(left),\quad k \le key(right).
\]

Decreasing k only makes the element smaller relative to its children. A violation can occur with its parent, since the parent might exceed k'. We repeatedly swap the element with its parent while it is smaller than its parent until:

- It becomes the root, or
- Its parent has a key less than or equal to it.

~~~text
Before decreasing key 9 to 1:

             2
           /   \
          5     3
         / \   /
        9   7 8

Array: [2, 5, 3, 9, 7, 8]

Change 9 -> 1:

             2
           /   \
          5     3
         / \   /
        1   7 8

Sift-up: swap 1 with 5, then swap 1 with 2.

Result:

             1
           /   \
          2     3
         / \   /
        5   7 8

Array: [1, 2, 3, 5, 7, 8]
~~~

### 4.2. Increasing a Key: Sift-Down

If k' > k, the element becomes larger. Its relationship with its parent stays valid because previously parent ≤ k; increasing k only makes it larger. A violation can occur with one or both children.

We swap the element with the **smaller child** if that child is smaller than the current element. Repeat until:

- No smaller child exists, or
- The element reaches a leaf.

You must choose the smaller of the two children. Choosing the larger child can leave the swapped element still larger than the other child, leaving heap order violated.

~~~text
Before increasing root key 2 to 10:

             2
           /   \
          5     3
         / \   /
        9   7 8

Replace 2 -> 10, then sift-down:

             10
           /    \
          5      3
         / \    /
        9   7  8

Swap 10 with smaller child 3:

              3
            /   \
           5     10
          / \    /
         9   7  8

Swap 10 again with child 8:

              3
            /   \
           5     8
          / \   /
         9   7 10

Array: [3, 5, 8, 9, 7, 10]
~~~

### 4.3. The New Key May Increase or Decrease

If an API permits changing to an arbitrary value, compare the new key with the old key:

- In a min-heap, smaller new key → sift-up.
- Larger new key → sift-down.
- Unchanged key → no repair needed.

In a max-heap, the directions reverse:

- Increasing key → sift-up.
- Decreasing key → sift-down.

Do not blindly invoke both operations unconditionally. Picking the right direction keeps code easy to inspect and traverses only one path.

## 5. Deleting an Element at an Arbitrary Position

Deleting the root in a min-heap is pop-min. Deleting an element in the middle of the array must preserve tree completeness.

### 5.1. Replace-with-Last Strategy

Suppose we want to delete key 5 at index 1:

~~~text
Initial heap:

             2
           /   \
          5     3
         / \   /
        9   7 8

Array: [2, 5, 3, 9, 7, 8]
~~~

Procedure:

1. Save the element to delete.
2. Pop the last element of the array.
3. Place the last element at the deleted slot.
4. Remove the last slot from the array.
5. If the replacement element violates order with its parent, sift-up; otherwise check and sift-down.

Example:

~~~text
Delete 5 at index 1, move 8 into the gap:

             2
           /   \
          8     3
         / \
        9   7

Array: [2, 8, 3, 9, 7]

8 > smaller child 3, so sift-down:

             2
           /   \
          3     8
         / \
        9   7

Array: [2, 3, 8, 9, 7]
~~~

### 5.2. Why Does Choosing One Repair Direction Suffice?

Let x be the last element moved into position i, and y be the old element at position i.

Before deletion, the heap was valid, so:

\[
parent(i)\le y\le child(i)
\]

for any existing children.

- If x is smaller than the new parent, it may violate order with the parent. Then x is also smaller than y, and y was no greater than the children; hence x is no greater than the children and the needed repair direction is **sift-up**.
- If x is not smaller than the parent, the parent relation holds. Any violation can lie only with the children; the needed direction is **sift-down**.
- If i is the root, there is no parent so only sift-down is needed.
- If i is a leaf, there are no children; no sift-down may be needed.

Comparing the replacement element with its parent thus selects the single right direction.

### 5.3. Deleting Root, Leaf, and Middle Nodes

- **Delete root:** replace with last element then sift-down.
- **Delete last leaf:** simply pop from array; no heap-order repair needed.
- **Delete non-last leaf:** replace with last element and check repair direction; that slot might no longer be a leaf after replacement.
- **Delete middle node:** apply replace-with-last and repair along one path.

All cases preserve the shape invariant because after popping, the array remains contiguous and represents a complete binary tree.

## 6. Complexity Table With and Without Known Position

Let n be the number of elements in the heap.

| Operation | Without Position | With Known Current Index |
| --- | --- | --- |
| Peek extremum | O(1) | O(1) |
| Push | O(log n) | O(log n) |
| Pop extremum | O(log n) | O(log n) |
| Find arbitrary element | O(n) | O(1) to access |
| Change key | O(n) find + O(log n) repair | O(log n) |
| Delete arbitrary element | O(n) find + O(log n) repair | O(log n) |

Knowing the index lowers lookup cost from O(n) to O(1), provided the index is **current**, not a stale number saved before the heap changed.

### 6.1. What If Elements Have Stable IDs?

In applications, each element often has an unchanging ID:

- `job_id` in a scheduler.
- `vertex_id` in a shortest-path algorithm.
- `event_id` in an event queue.
- `request_id` in a request-processing system.

We can maintain:

\[
position[id]=index\_in\_heap.
\]

Given an ID, look up the index in expected O(1) via a dictionary, then update or delete in O(log n).

## 7. Indexed Priority Queue: A Heap Paired with a Position Table

An **indexed priority queue** combines:

1. A heap array storing `(priority, item_id)` pairs.
2. A hash map `position` mapping `item_id` → current index in the heap.

Example:

~~~text
heap:
index      0       1       2       3
         (2,A)   (5,B)   (3,C)   (9,D)

position:
A -> 0
B -> 1
C -> 2
D -> 3
~~~

To change C's key, look up `position[C]` to find its exact slot. If C swaps with its parent, the swap helper must update both entries in `position`.

### 7.1. Position-Table Invariant

After every public operation and during every swap step:

> For every element `heap[i]` with ID `id`, `position[id]` must equal `i`.

Stated bidirectionally:

- Every ID in the heap appears exactly once in `position`.
- For every `(id, i)` pair in `position`, `heap[i]` must hold that exact ID.

Even if the heap has duplicate priority keys, IDs must remain unique. Do not use `priority` as the key of the position table because multiple elements can share the same priority.

### 7.2. Why Update the Map on Every Swap?

Suppose the heap swaps elements at indices i and j:

~~~text
Before:
heap[i] = (5, A)      position[A] = i
heap[j] = (9, B)      position[B] = j

After swap:
heap[i] = (9, B)      position[B] = i
heap[j] = (5, A)      position[A] = j
~~~

If you swap inside the array while forgetting to update `position`, the next key update by ID A or B will modify the wrong element. This bug is often hard to spot because the heap array itself may still look valid after the swap while the position table is corrupted.

### 7.3. Never Store Raw Indices in Callers

Callers should retain a stable `item_id` or handle, then ask the heap for the current position. If a caller stores a raw integer index from earlier, any swap can cause that index to point to an entirely different element.

A handle can be a unique business ID or an opaque token issued by the heap. What matters is that the handle does not change as elements move within the array.

## 8. Implementing an Indexed Min-Heap in Python

The code below implements a min-heap with:

- Unique string IDs.
- Integer priorities.
- A `position` table updated on every swap.
- Support for push, peek-min, pop-min, priority change, and removal by ID.
- When two priorities match, ID acts as a secondary tie-breaker to establish a deterministic total order by ID value.

### 8.1. IndexedMinHeap Class

~~~python
class IndexedMinHeap:
    def __init__(self):
        self.heap = []       # list[(priority, item_id)]
        self.position = {}   # item_id -> current array index

    def __len__(self):
        return len(self.heap)

    def __contains__(self, item_id):
        return item_id in self.position

    def _swap(self, i, j):
        if i == j:
            return

        self.heap[i], self.heap[j] = self.heap[j], self.heap[i]

        # Update positions of both swapped elements.
        self.position[self.heap[i][1]] = i
        self.position[self.heap[j][1]] = j

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2

            if self.heap[parent] <= self.heap[index]:
                break

            self._swap(parent, index)
            index = parent

    def _sift_down(self, index):
        size = len(self.heap)

        while True:
            left = 2 * index + 1
            right = left + 1
            smallest = index

            if left < size and self.heap[left] < self.heap[smallest]:
                smallest = left

            if right < size and self.heap[right] < self.heap[smallest]:
                smallest = right

            if smallest == index:
                break

            self._swap(index, smallest)
            index = smallest

    def push(self, item_id, priority):
        if item_id in self.position:
            raise ValueError("item_id already exists")

        index = len(self.heap)
        self.heap.append((priority, item_id))
        self.position[item_id] = index
        self._sift_up(index)

    def peek_min(self):
        if not self.heap:
            raise IndexError("peek from empty heap")

        return self.heap[0]

    def _remove_at(self, index):
        removed = self.heap[index]
        last = self.heap.pop()

        del self.position[removed[1]]

        if index < len(self.heap):
            self.heap[index] = last
            self.position[last[1]] = index

            if index > 0:
                parent = (index - 1) // 2
                if self.heap[index] < self.heap[parent]:
                    self._sift_up(index)
                else:
                    self._sift_down(index)
            else:
                self._sift_down(index)

        return removed

    def pop_min(self):
        if not self.heap:
            raise IndexError("pop from empty heap")

        return self._remove_at(0)

    def change_priority(self, item_id, new_priority):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        old_entry = self.heap[index]
        new_entry = (new_priority, item_id)

        if new_entry == old_entry:
            return

        self.heap[index] = new_entry

        if new_entry < old_entry:
            self._sift_up(index)
        else:
            self._sift_down(index)

    def remove(self, item_id):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        return self._remove_at(index)

    def validate(self):
        """Verify heap order and bidirectional position mapping."""
        if len(self.heap) != len(self.position):
            return False

        for index, entry in enumerate(self.heap):
            priority, item_id = entry

            if self.position.get(item_id) != index:
                return False

            left = 2 * index + 1
            right = left + 1

            if left < len(self.heap) and self.heap[index] > self.heap[left]:
                return False

            if right < len(self.heap) and self.heap[index] > self.heap[right]:
                return False

        return True
~~~

### 8.2. Key-Change and Removal Example

~~~python
pq = IndexedMinHeap()

pq.push("job-A", 8)
pq.push("job-B", 3)
pq.push("job-C", 5)
pq.push("job-D", 10)

assert pq.validate()
assert pq.peek_min() == (3, "job-B")

# job-A becomes more urgent: priority drops from 8 to 2.
pq.change_priority("job-A", 2)

assert pq.validate()
assert pq.peek_min() == (2, "job-A")

# Delete job-C even though it is not at the root.
removed = pq.remove("job-C")

assert removed == (5, "job-C")
assert "job-C" not in pq
assert pq.validate()

assert pq.pop_min() == (2, "job-A")
assert pq.pop_min() == (3, "job-B")
assert pq.pop_min() == (10, "job-D")
assert len(pq) == 0
~~~

This example illustrates that callers only need to retain IDs. Actual positions change across sift operations, while the `position` table always points to the current slot.

### 8.3. Priority-Increase Case

~~~python
pq = IndexedMinHeap()
pq.push("A", 1)
pq.push("B", 4)
pq.push("C", 2)
pq.push("D", 8)
pq.push("E", 6)

# A is no longer highest priority: increase priority from 1 to 9.
pq.change_priority("A", 9)

assert pq.validate()
assert pq.peek_min() == (2, "C")
~~~

Because this is a min-heap and A's priority increased, A must sift-down. Calling sift-up would leave the heap violating order with its children.

### 8.4. Checking After Each Operation

In practice, `validate` can be called in tests or debugging after every operation:

~~~python
pq.push("new-job", 7)
assert pq.validate()

pq.change_priority("new-job", 0)
assert pq.validate()

pq.remove("job-B")
assert pq.validate()
~~~

The validator runs in O(n), so avoid calling it after every operation on hot production paths where high performance is needed. It is valuable for catching map-update and heap-order bugs during development.

## 9. Proof of Operation Correctness

### 9.1. Sift-Up

Assume the heap is valid before changing a key. When the key at i decreases, relationships with children remain valid because the element only became smaller. Its relationship with its parent may be violated.

On each swap with the parent:

- The rising element ends up no smaller than its new parent above once the stopping condition holds.
- The node pushed down to the child position remains no smaller than its old parent's parent/children because before the swap it was the parent of a smaller element.
- Subtrees outside the path are unchanged internally.

Upon stopping at the root or when `parent ≤ element`, all relationships along the path are restored; off-path branches are unchanged.

### 9.2. Sift-Down

When the key at i increases, the relationship with its parent stays valid. Only relationships with children can be violated.

Pick the smaller child and swap:

- The promoted node has the smaller key of the two children, so it is no larger than the remaining child.
- The pushed-down node continues being compared with children at the next level.
- Subtrees off the path are unchanged.

When no smaller child remains, heap order is restored.

### 9.3. Arbitrary Removal

Deleting at i and moving the last element into i preserves complete tree shape because only the last array slot is dropped.

The replacement element can violate order either with its parent or with its children:

- If smaller than its parent, sift-up repairs upward.
- If not smaller than its parent, the parent relation holds; any violation lies with children and sift-down repairs downward.

Only one direction is ever needed. Every swap updates `position`, so after repair finishes, both heap order and the position table are accurate.

### 9.4. Position Invariant

Initially, `push` appends at the end and records the corresponding position. Every swap exchanges two elements and writes back both positions. Deletion removes the ID from the map; if the last element replaces the deleted slot, the replacement ID's map entry is updated to its new index.

By induction across operations, for every ID currently in the heap, `position[id]` is always that element's exact index.

## 10. Duplicate Priority Keys and Element Identity

Priorities can collide—for example, two jobs sharing priority 5. That does not make them the same element.

### 10.1. Do Not Use Priority as the Position Key

If `position` were:

~~~python
position[priority] = index
~~~

then a second element with the same priority would overwrite the first element's position. Deleting or updating one element could hit the wrong element.

The position table must use a **unique ID**, never a potentially duplicate priority.

### 10.2. ID as Tie-Breaker

In the implementation in section 8, each entry is a tuple:

~~~python
(priority, item_id)
~~~

Python compares tuples lexicographically:

1. Compare `priority`.
2. If equal, compare `item_id`.

This creates a total order provided `item_id` is comparable. It does not guarantee FIFO order among equal-priority elements; it defines a secondary ordering by ID.

If FIFO order on equal priorities is required, use the tuple:

~~~text
(priority, insertion_sequence, item_id)
~~~

`sequence` increases on each push; `item_id` is still used for locating and deleting. Never reuse sequences in a way that disrupts desired ordering.

### 10.3. Data Values Can Duplicate

If two tasks carry identical payloads, they can still receive distinct IDs:

~~~text
("task-101", priority=4, payload="send-email")
("task-205", priority=4, payload="send-email")
~~~

ID represents task identity; payload is the content. Separating these two concepts lets you update or remove a single task without deleting all entries sharing the same value.

## 11. Handles, Index Maps, and Position-Tracking Strategies

There are several ways to maintain references to elements inside a heap.

### 11.1. Caller Passes Index

Callers can pass the current index into update/remove. This is simple yet error-prone:

- Indices go stale after swaps.
- Callers must be notified whenever elements move.
- A stale index can point to a completely different element.

Use this only if the structure manages indices and callers follow a strict update protocol.

### 11.2. Hash Map ID → Index

This is the indexed heap approach:

- Stable ID.
- Expected O(1) position lookup.
- Every swap updates two entries.
- Update/remove finishes in O(log n).

In exchange, it requires O(n) auxiliary space for the map and strict invariant maintenance.

### 11.3. Handle Object

An API can return a handle on push:

~~~python
handle = queue.push(priority=5, payload=job)
queue.change_priority(handle, 1)
queue.remove(handle)
~~~

A handle can hold an internal ID or opaque token. Callers do not need to know indices. Inside, the queue can still use a position map.

If handles are reused after deletion, add a generation/version number so stale handles do not accidentally reference a newer element in the same slot.

### 11.4. List of Indices for Duplicate Keys

If an API requires locating by a non-unique key, a map can map keys to sets of indices. However, whenever elements swap, every secondary index structure must be updated. Picking a specific element within a duplicate group also requires clear rules.

In most applications, unique IDs are simpler and safer than using priorities or payloads as identifiers.

## 12. Using heapq in Python: Lazy Deletion

The `heapq` library provides heap operations on lists, but has no built-in API to quickly locate an arbitrary item and change its priority in place.

A practical pattern is **lazy deletion**:

1. Keep an `active` dictionary mapping ID to its current active version.
2. When changing priority, record the new version in `active` and push a new entry into the heap.
3. The old entry stays in the heap but becomes stale because it no longer matches `active`.
4. On pop, skip stale entries until reaching a current entry.
5. On deletion, remove the ID from `active`; old entries will be skipped when popped.

### 12.1. Lazy Invalidation Example

~~~python
import heapq
import itertools


class LazyPriorityQueue:
    def __init__(self):
        self.heap = []
        self.active = {}
        self.sequence = itertools.count()

    def add_or_update(self, item_id, priority):
        version = next(self.sequence)
        entry = (priority, version, item_id)

        self.active[item_id] = entry
        heapq.heappush(self.heap, entry)

    def remove(self, item_id):
        if item_id not in self.active:
            raise KeyError(item_id)

        del self.active[item_id]

    def pop_min(self):
        while self.heap:
            entry = heapq.heappop(self.heap)
            priority, version, item_id = entry

            if self.active.get(item_id) == entry:
                del self.active[item_id]
                return priority, item_id

        raise IndexError("pop from empty priority queue")
~~~

`sequence` gives tuples deterministic order even when priorities match; `item_id` does not even need to break ties when sequences already differ.

### 12.2. Pros and Cons

| Approach | Advantages | Limitations |
| --- | --- | --- |
| Indexed heap | O(log n) update/remove after ID lookup; heap contains only live elements | Must update map on every swap |
| Lazy deletion | Short code; uses `heapq` directly; no in-heap repositioning | Stale entries occupy memory and are skipped on pop |
| Linear search then repair | Easy to implement | O(n) update/remove due to linear search |
| Dedicated handle structure | Clean caller API | Depends on library and handle semantics |

Lazy deletion works well when updates are moderate or implementing an indexed heap is not worth the overhead. If one ID is updated repeatedly without being popped, the heap can accumulate many stale entries. A rebuild/compaction strategy may be needed once the stale ratio exceeds a threshold.

### 12.3. Avoid Tuples Comparing Payloads

In Python, if a heap entry is `(priority, payload)` and two priorities are equal, `heapq` will attempt to compare `payload`. If `payload` does not support ordering, `TypeError` can be raised.

Add a unique `sequence` or comparable ID to the tuple so entries always have deterministic ordering; never let comparison fall through to an arbitrary payload object.

## 13. Common Implementation Mistakes

**Mistake 1 — Thinking a heap finds arbitrary elements in O(log n).** A heap lacks a global order invariant; without knowing position, search takes O(n).

**Mistake 2 — Always sifting up after changing a key.** In a min-heap, increasing priority needs sift-down; choose direction by comparing the new key against the old key.

**Mistake 3 — Always sifting down after changing a key.** Decreasing priority can violate parent order and requires sift-up.

**Mistake 4 — Picking left child by default during sift-down.** Pick the smaller of the two children so the relationship with the other child holds after swapping.

**Mistake 5 — Deleting a middle element with `list.remove` and skipping repair.** Value-based deletion can take O(n), and direct removal breaks shape/heap order if not replaced by the last element and repaired.

**Mistake 6 — Replacing with the last element without repairing heap order.** The replacement element can violate order with its parent or children.

**Mistake 7 — Updating only one side of the position map.** After swapping, update positions for both IDs.

**Mistake 8 — Not removing the ID from the map on pop/remove.** The map retains orphaned entries; future updates may access invalid indices.

**Mistake 9 — Using priority as the identifier.** Duplicate priorities are normal; each element needs a separate ID.

**Mistake 10 — Letting callers hold raw indices.** Indices shift after sifts; retain stable handles and look up current positions.

**Mistake 11 — Allowing the same ID to appear twice.** A map can map one ID to only one position; push must reject existing IDs or define clear replacement semantics.

**Mistake 12 — Lazy deletion failing to filter stale entries.** If pop returns stale entries, the queue may execute a canceled or outdated task.

**Mistake 13 — Missing a tie-breaker.** Equal-priority entries can cause the runtime to compare non-orderable payloads.

**Mistake 14 — Not testing the position table.** Heap order can be valid while the map is broken; test both invariants independently.

## 14. Testing Edge Cases

For an indexed heap, test:

| Scenario | Expected Outcome |
| --- | --- |
| Peek/pop empty heap | Raises clear error |
| Push existing ID | Rejected or follows documented update semantics |
| Update missing ID | Raises `KeyError` |
| Remove missing ID | Raises `KeyError` |
| Update decreasing priority | Element can sift up multiple levels |
| Update increasing priority | Element can sift down multiple levels |
| Update keeping same priority | Heap and map unchanged |
| Remove root | Replace with last and sift-down |
| Remove last leaf | Just pop and delete from map |
| Remove middle node | Replace with last, pick repair direction |
| Multiple items sharing priority | Still addressed individually by ID |
| Single remaining element | Pop clears both heap and map |

An additional test snippet:

~~~python
pq = IndexedMinHeap()

pq.push("only", 4)
assert pq.peek_min() == (4, "only")
assert pq.remove("only") == (4, "only")
assert len(pq) == 0
assert pq.position == {}
assert pq.validate()

pq.push("same-A", 7)
pq.push("same-B", 7)
assert pq.validate()
assert pq.remove("same-B") == (7, "same-B")
assert pq.validate()

pq.change_priority("same-A", 7)  # Key unchanged.
assert pq.validate()
~~~

In larger tests, generate random sequences of push, update, remove, and pop; after each operation, verify:

- Heap order.
- Position map matches array.
- Set of IDs in heap equals set of active IDs.
- Pop-min outputs are non-decreasing by priority (and tie-breaker if any).

## 15. Complexity and Memory

For an indexed min-heap of n elements:

| Operation | Cost |
| --- | --- |
| Peek min | O(1) |
| Push | O(log n) |
| Pop min | O(log n) |
| Position lookup by ID | O(1) expected |
| Change priority by ID | O(log n) expected overall |
| Remove by ID | O(log n) expected overall |
| Full validate | O(n) |
| Heap memory | O(n) |
| Position map memory | O(n) |

Dictionary ID lookup is O(1) expected; sifting traverses at most heap height O(log n). Thus update/remove by ID is O(log n) expected overall, under standard hashing and equality assumptions for IDs.

Without a map or handle, locating an ID in the array is O(n), keeping arbitrary update/remove O(n) overall even though repair is O(log n).

## 16. When Is an Indexed Heap Needed?

An indexed heap shines when elements frequently change priority or get canceled before reaching the front of the queue:

- **Dijkstra:** when a better path to a vertex is found, decrease distance and move the vertex closer to the heap root. An indexed heap supports decrease-key by vertex ID.
- **Job scheduling:** raise or lower job priority based on state; cancel specific jobs by job ID.
- **Event simulation:** reschedule timestamps or cancel events by event ID.
- **Retry systems:** a task changes its retry timestamp; must find that exact task in the queue.
- **Request management:** update priorities or cancel queued requests.

If the application only inserts elements and repeatedly extracts extrema, a standard heap suffices. If updates/removals by ID occur often, the position-table overhead is usually worth trading for O(log n) operations.

## 17. Choosing an Implementation Strategy

Before choosing a plain heap, indexed heap, or lazy deletion, answer:

1. **Do priorities need to update after push?** If not, a plain heap is enough.
2. **Do non-root elements need deletion?** If yes, track positions or accept O(n) search.
3. **Does every element have a unique ID?** If not, assign dedicated IDs/handles.
4. **Can callers keep stable handles?** Prefer handles over raw indices.
5. **How frequent are updates/removals?** Frequent arbitrary operations favor an indexed heap.
6. **Are stale entries acceptable?** If yes, lazy deletion with `heapq` may be simpler.
7. **How are duplicate priorities handled?** Pick a tie-breaker by ID or sequence.
8. **Is FIFO order required on ties?** If yes, include insertion sequence in the comparison key.
9. **Where is the position table updated?** Every swap must route through one shared helper that updates the map.
10. **How are invariants verified?** Test both heap order and the position map after every operation.

Selection guidelines:

- **Plain heap:** mainly push and extremum pop.
- **Indexed heap:** need O(log n) update/remove by ID.
- **Lazy deletion:** leverage `heapq` and tolerate stale entries skipped on pop.
- **Linear search:** suitable only for tiny data or rare updates/removals where simplicity outweighs speed.

## 18. Summary

Binary heaps excel at extracting extrema, yet they do not sort all elements. Therefore, **knowing positions** is crucial whenever keys change or arbitrary elements are removed:

- In a min-heap, decreasing a key requires **sift-up**; increasing a key requires **sift-down**. Max-heaps invert both rules.
- Deleting an element at position i replaces it with the last element, pops the array, and selects sift-up or sift-down to restore heap order.
- Without knowing the position, finding an arbitrary element can cost O(n), even though repair is only O(log n).
- An indexed heap maintains an **ID → current index** hash map. Every swap must update both positions; consequently change/remove by ID runs in O(log n) expected overall time.
- IDs must be unique even when multiple elements share a priority. Define tie-breakers if the application requires stable order.
- Lazy deletion with `heapq` is a simpler alternative when stale entries sitting in the heap until skipped are acceptable.

When designing a priority queue, decide upfront whether entries need mid-flight updates or cancellations. If so, pick an appropriate identification and position-tracking mechanism; a heap with valid key order yet a broken position table can still update the wrong element and corrupt the entire queue.
