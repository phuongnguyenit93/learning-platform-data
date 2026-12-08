# Indexed Heaps and Reverse Mapping from Elements to Positions

## 1. Problem: Standard Heaps Do Not Quickly Locate Arbitrary Elements

A **binary heap** is well suited for retrieving the highest- or lowest-priority element. In a min-heap, the element with the smallest priority sits at the root; in a max-heap, the largest sits at the root. When backed by an array, peeking the root is fast, while inserting and extracting the root adjust a single path in the tree.

However, a standard heap does not support finding an arbitrary element by identifier in constant time. With only a heap array, locating `task-42` typically requires scanning the entire array in `O(n)`. Once found, changing its priority or deleting it also requires restoring the heap invariant.

An **indexed heap** (or *indexed priority queue*) solves this by maintaining an inverse mapping:

\[
\boxed{position[item]=index\_in\_heap}
\]

The heap array still governs priority order. The `position` table indicates which array index an element currently occupies. Whenever an element moves during a sift or swap, the mapping is updated as well.

As a result, the structure locates an element's position in expected `O(1)` time, then updates or deletes it in `O(log n)`.

Within the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson focuses on the relationship between the heap array and the reverse position map. We will establish invariants for both structures, implement priority updates and arbitrary deletions, analyze complexity, and connect this to Dijkstra's algorithm.

**After this lesson, you can:**

1. Explain why standard heaps typically require an `O(n)` scan to locate an arbitrary element.
2. Describe how `position` maps an element identifier to its current index in the heap.
3. State the heap invariant and the bidirectional invariant between the array and the index table.
4. Update the index table correctly after every swap or root replacement.
5. Implement `push`, `pop`, `remove`, `decrease_key`, `increase_key`, and `update_priority`.
6. Analyze time/space costs and common synchronization bugs.

## 2. Review of Array-Backed Binary Heaps

In a complete binary heap, nodes are stored in a contiguous array. Using 0-based indexing:

- A node at index `i` has its parent at `floor((i-1)/2)` if `i > 0`.
- Left child at `2i+1`.
- Right child at `2i+2`.

For a **min-heap**, the ordering invariant is:

\[
priority(parent)\le priority(child)
\]

for every parent–child edge. Hence the root always holds the smallest priority.

Example:

```text
Heap array:
index:       0    1    2    3    4    5
priority:   [2,   5,   4,   9,   7,   8]

              2
            /   \
           5     4
          / \   /
         9   7 8
```

The array represents a complete tree in level order. We can peek the root in `O(1)`, insert a new element and sift up, or replace the root with the last element and sift down.

### 2.1. Why Is Finding an Arbitrary Element Still Slow?

A heap guarantees only parent–child relationships. It **does not sort the entire array**. In the example above, knowing `priority=8` does not tell us whether the element lies left or right of a given node.

To find an arbitrary identifier in a heap array:

```python
def find_item_linear(heap, item_id):
    for index, entry in enumerate(heap):
        if entry[0] == item_id:
            return index
    return None
```

A linear scan takes up to `n` checks, costing `O(n)` time. For a priority queue that frequently updates or cancels tasks by ID, this becomes a bottleneck.

## 3. Representing an Indexed Heap

We maintain two structures:

1. `heap`: array of `(item_id, priority)` entries.
2. `position`: dictionary mapping `item_id` to its current index in `heap`.

Example:

```text
heap:
index       0            1            2            3
         [job-B, 3]   [job-D, 7]   [job-C, 5]   [job-A, 8]

position:
job-A → 3
job-B → 0
job-C → 2
job-D → 1
```

Here `item_id` identifies the element, whereas `priority` determines order in the heap. These two concepts must remain separate:

- `item_id` must be unique in the queue and usable as a dictionary key.
- `priority` may collide across multiple elements.
- An element can change priority without changing identity.

For instance, two jobs sharing priority `5` remain two distinct elements if their IDs differ.

### 3.1. What Is a Reverse Mapping?

If the heap array answers "which element is at index `i`?", `position` answers the inverse question: "which index is element `x` currently at?".

This is an **inverse map**:

\[
heap[i].item\_id=x\iff position[x]=i.
\]

This bidirectional mapping locates elements by ID without scanning the heap. However, it stays valid only when updated after every order change in the array.

## 4. Invariants That Must Hold Simultaneously

An indexed heap has more than one invariant. It must maintain at least three groups of rules.

### 4.1. Heap-Order Invariant

In a min-heap, every parent has priority no greater than its children's priorities:

\[
\forall i>0,\quad priority(heap[parent(i)])\le priority(heap[i]).
\]

If two priorities match, either relative order is valid. A heap does not automatically guarantee stable ordering among equal-priority items.

### 4.2. Inverse-Mapping Invariant

For every valid index `i`:

\[
position[heap[i].item\_id]=i.
\]

And for every ID present in `position`, its index must lie within the array and point back to that exact ID:

\[
heap[position[x]].item\_id=x.
\]

### 4.3. Uniqueness and Size Invariants

- No two entries in the heap share the same `item_id`.
- Every entry in the heap has exactly one corresponding entry in `position`.
- No `position` entry points to a nonexistent element.
- `len(heap) == len(position)`.

In other words, `heap` and `position` form a one-to-one bijection between active IDs and indices `0..n-1`.

### 4.4. Combined Invariant

A heap may still satisfy priority order while `position` is wrong. In that case `peek` and `pop` might appear to work, yet `remove(item_id)` or `update_priority(item_id, ...)` will hit the wrong element.

Conversely, `position` might point accurately to every element while heap order is corrupted. Then the root is no longer guaranteed to hold the smallest priority.

**The structure is valid only when both the heap invariant and the reverse-mapping invariant hold.**

## 5. Why Not Use Priority as the Key of position?

Priority is not a stable identifier:

- Multiple elements can share the same priority.
- Priority mutates during updates.
- One element can pass through many priorities in its lifetime.

Using `position[priority] = index` causes two equal-priority elements to overwrite each other's slot. Therefore the index map must key on the **unique element ID**, not the priority value.

Example:

```text
heap:
[("email-17", 4), ("email-21", 4)]

Invalid:
position[4] = 0
position[4] = 1   # loses position of the first element

Valid:
position["email-17"] = 0
position["email-21"] = 1
```

If an application has multiple records with identical content that must all be kept, assign each record its own ID or unique handle.

## 6. Updating position When Two Elements Swap

This is the most critical operation in an indexed heap. Whenever sift-up or sift-down swaps two entries in the array, both positions must be updated in the dictionary.

### 6.1. Correct Swap

```python
def swap(heap, position, i, j):
    heap[i], heap[j] = heap[j], heap[i]
    position[heap[i][0]] = i
    position[heap[j][0]] = j
```

Execution steps:

1. Swap the two entries in the array.
2. Read the ID of the entry now at `i`, set `position[id] = i`.
3. Read the ID of the entry now at `j`, set `position[id] = j`.

You can also read IDs before swapping, provided the final result is equivalent.

### 6.2. Swap Example

Before:

```text
heap[1] = [job-D, 7]
heap[3] = [job-A, 8]

position[job-D] = 1
position[job-A] = 3
```

After swap:

```text
heap[1] = [job-A, 8]
heap[3] = [job-D, 7]

position[job-A] = 1
position[job-D] = 3
```

Swapping only the array while forgetting the dictionary leaves the heap array looking normal while corrupting the index map.

### 6.3. Route Every Swap Through One Unified Function

In implementations, use a single `_swap(i, j)` method called by all sift algorithms. Avoid swapping two array slots directly in multiple places, because one code path forgetting to update the map corrupts the structure.

## 7. Indexed Sift-Up and Sift-Down

An indexed heap uses the same adjustment logic as a plain heap, except every swap updates `position`.

### 7.1. Sift-Up

After appending an entry at the end or decreasing priority, the entry may be smaller than its parent. Swap it with its parent until the invariant is restored:

```text
SIFT_UP(i):
    while i > 0:
        p = floor((i - 1) / 2)
        if priority(heap[i]) >= priority(heap[p]):
            stop
        SWAP(i, p)
        i = p
```

### 7.2. Sift-Down

After removing the root, replacing a slot with the last entry, or increasing priority, the entry may be larger than one of its two children:

```text
SIFT_DOWN(i):
    loop:
        left = 2*i + 1
        right = 2*i + 2
        smallest = i

        if left is in array and priority(left) < priority(smallest):
            smallest = left

        if right is in array and priority(right) < priority(smallest):
            smallest = right

        if smallest == i:
            stop

        SWAP(i, smallest)
        i = smallest
```

Each iteration moves the index down one level. Complete binary heap height is `O(log n)`, so each sift takes `O(log n)`.

## 8. Inserting a New Element

To insert `(item_id, priority)`:

1. Verify the ID does not already exist.
2. Append the entry at the end of the array.
3. Record `position[item_id]` as the last index.
4. Sift-up to restore heap order.

Recording in the map before sifting up allows `_swap` to update the new element's position just like any other entry.

### 8.1. Pseudocode

```text
PUSH(item, priority):
    if item is already in position:
        raise duplicate ID error

    i = len(heap)
    append (item, priority) to heap
    position[item] = i
    SIFT_UP(i)
```

### 8.2. Example

Heap currently contains:

```text
heap = [(job-B, 3), (job-D, 7), (job-C, 5)]
position = {job-B: 0, job-D: 1, job-C: 2}
```

Insert `(job-A, 2)`:

1. Append `job-A` at index 3.
2. `position[job-A] = 3`.
3. Priority 2 is smaller than priority 7 at parent index 1, so swap.
4. Entry moves up to index 1; map is updated.
5. Priority 2 is smaller than priority 3 at the root, so swap again.

Result:

```text
heap:
0 [job-A, 2]
1 [job-B, 3]
2 [job-C, 5]
3 [job-D, 7]

position:
job-A → 0
job-B → 1
job-C → 2
job-D → 3
```

## 9. Peeking the Highest-Priority Element

In a min-heap, the element at index 0 always has the smallest priority:

```text
PEEK():
    if heap is empty:
        raise error
    return heap[0]
```

Neither the array nor the index table changes, so:

\[
T_{peek}=O(1).
\]

`peek` only reads the root; it does not delete the element. Use `pop` to retrieve and remove the highest-priority element.

## 10. Extracting the Highest-Priority Element (pop)

To pop min:

1. Save the root entry to return.
2. Pop the last entry from the array.
3. Remove the old root's ID from `position`.
4. If the array remains non-empty, place the last entry at the root and record its new position as 0.
5. Sift-down from the root.

```text
POP():
    if heap is empty:
        raise error

    result = heap[0]
    last = pop last element from heap
    delete position[result.item]

    if heap is not empty:
        heap[0] = last
        position[last.item] = 0
        SIFT_DOWN(0)

    return result
```

If the heap had only one element, the last entry was also the root. After popping, remove the ID from the map with no root replacement needed.

### 10.1. Why Update the Map Before Sift-Down?

The last entry is moved to index 0. Before sift-down starts, `position` must reflect that entry's new slot. Subsequent swaps will continue updating the map via `_swap`.

Forgetting `position[last.item] = 0` can cause a `remove(last.item)` call immediately afterward to read the wrong index.

## 11. Removing an Arbitrary Element by ID

This is where an indexed heap outperforms a plain heap.

Given `item_id`, look up:

\[
i=position[item\_id]
\]

Dictionary lookup runs in expected `O(1)` time. Then:

1. Save the entry to delete.
2. Pop the last entry from the array.
3. Delete the removed ID from `position`.
4. If index `i` is still within the array, place the last entry at `i` and update the map.
5. Compare the replacement entry with its parent: if smaller than its parent, sift-up; otherwise sift-down.

### 11.1. Why Choose Either Sift-Up or Sift-Down?

After replacing a node with the last entry:

- It may be smaller than its parent, violating the invariant upward.
- Or it may be larger than a child, violating the invariant downward.
- One of the two directions suffices because every other part of the heap was already valid before the replacement.

Choose direction by comparing against the parent:

```text
REMOVE(item):
    i = position[item]
    removed = heap[i]
    last = pop last element from heap
    delete position[item]

    if i < len(heap):
        heap[i] = last
        position[last.item] = i

        if i > 0 and priority(heap[i]) < priority(parent(i)):
            SIFT_UP(i)
        else:
            SIFT_DOWN(i)

    return removed
```

If the deleted element was at the end of the array, there is no replacement entry and no sifting is needed.

### 11.2. Example Removing a Middle Element

Before:

```text
heap:
0 [job-A, 2]
1 [job-B, 3]
2 [job-C, 5]
3 [job-D, 7]

position[job-C] = 2
```

Delete `job-C`:

- Pop last entry `[job-D, 7]`.
- Delete `position[job-C]`.
- Place `job-D` at index 2, update `position[job-D] = 2`.
- Index 2 has no children; the heap stays valid.

Result:

```text
heap:
0 [job-A, 2]
1 [job-B, 3]
2 [job-D, 7]

position:
job-A → 0
job-B → 1
job-D → 2
```

## 12. Changing an Element's Priority

Given an ID, we can look up its position in expected `O(1)`, change its priority, and restore the heap.

For a **min-heap**:

- If the new priority is smaller than the old priority, the element may need to move up: sift-up.
- If the new priority is larger than the old priority, the element may need to move down: sift-down.
- If unchanged, no adjustment is needed.

### 12.1. Decrease-Key

```text
DECREASE_KEY(item, new_priority):
    i = position[item]
    if new_priority > heap[i].priority:
        raise error
    heap[i].priority = new_priority
    SIFT_UP(i)
```

In a min-heap, a smaller priority means the element is more important. It may violate its parent relationship, yet cannot become larger than its children, so sift-up suffices.

### 12.2. Increase-Key

```text
INCREASE_KEY(item, new_priority):
    i = position[item]
    if new_priority < heap[i].priority:
        raise error
    heap[i].priority = new_priority
    SIFT_DOWN(i)
```

A larger priority can make the element larger than one of its two children, yet cannot make it smaller than its parent. Hence sift-down suffices.

### 12.3. General Update

A general API can accept a new priority and choose the direction automatically:

```text
UPDATE_PRIORITY(item, new_priority):
    i = position[item]
    old_priority = heap[i].priority
    heap[i].priority = new_priority

    if new_priority < old_priority:
        SIFT_UP(i)
    if new_priority > old_priority:
        SIFT_DOWN(i)
```

If an application uses a max-heap, the meanings of "increase" and "decrease" flip. Define clearly whether larger or smaller priority represents higher importance.

## 13. Python Implementation of Indexed Min-Heap

The following implementation uses:

- Hashable, unique item IDs.
- Priorities supporting consistent ordering comparisons.
- Duplicate priorities permitted.
- Duplicate ID policy: reject to prevent accidentally creating two indistinguishable entries.

```python
class IndexedMinHeap:
    def __init__(self, entries=()):
        self.heap = []
        self.position = {}

        # Build initial array and reverse map.
        for item_id, priority in entries:
            if item_id in self.position:
                raise ValueError(f"Duplicate item id: {item_id!r}")

            self.position[item_id] = len(self.heap)
            self.heap.append([item_id, priority])

        # Heapify from the last internal node back to the root.
        for index in range(len(self.heap) // 2 - 1, -1, -1):
            self._sift_down(index)

    def __len__(self):
        return len(self.heap)

    def __contains__(self, item_id):
        return item_id in self.position

    def _swap(self, i, j):
        if i == j:
            return

        self.heap[i], self.heap[j] = self.heap[j], self.heap[i]
        self.position[self.heap[i][0]] = i
        self.position[self.heap[j][0]] = j

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2

            if not self.heap[index][1] < self.heap[parent][1]:
                break

            self._swap(index, parent)
            index = parent

    def _sift_down(self, index):
        size = len(self.heap)

        while True:
            left = 2 * index + 1
            right = 2 * index + 2
            smallest = index

            if (
                left < size
                and self.heap[left][1] < self.heap[smallest][1]
            ):
                smallest = left

            if (
                right < size
                and self.heap[right][1] < self.heap[smallest][1]
            ):
                smallest = right

            if smallest == index:
                break

            self._swap(index, smallest)
            index = smallest

    def push(self, item_id, priority):
        if item_id in self.position:
            raise ValueError(f"Duplicate item id: {item_id!r}")

        index = len(self.heap)
        self.heap.append([item_id, priority])
        self.position[item_id] = index
        self._sift_up(index)

    def peek(self):
        if not self.heap:
            raise IndexError("peek from an empty priority queue")

        item_id, priority = self.heap[0]
        return item_id, priority

    def pop(self):
        if not self.heap:
            raise IndexError("pop from an empty priority queue")

        result = self.heap[0]
        last = self.heap.pop()
        del self.position[result[0]]

        if self.heap:
            self.heap[0] = last
            self.position[last[0]] = 0
            self._sift_down(0)

        return tuple(result)

    def remove(self, item_id):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        removed = self.heap[index]
        last = self.heap.pop()
        del self.position[item_id]

        if index < len(self.heap):
            self.heap[index] = last
            self.position[last[0]] = index

            if index > 0:
                parent = (index - 1) // 2
                if self.heap[index][1] < self.heap[parent][1]:
                    self._sift_up(index)
                else:
                    self._sift_down(index)
            else:
                self._sift_down(index)

        return tuple(removed)

    def update_priority(self, item_id, new_priority):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        old_priority = self.heap[index][1]
        self.heap[index][1] = new_priority

        if new_priority < old_priority:
            self._sift_up(index)
        elif old_priority < new_priority:
            self._sift_down(index)

    def decrease_key(self, item_id, new_priority):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        if self.heap[index][1] < new_priority:
            raise ValueError("decrease_key cannot increase priority")

        self.update_priority(item_id, new_priority)

    def increase_key(self, item_id, new_priority):
        if item_id not in self.position:
            raise KeyError(item_id)

        index = self.position[item_id]
        if new_priority < self.heap[index][1]:
            raise ValueError("increase_key cannot decrease priority")

        self.update_priority(item_id, new_priority)

    def validate(self):
        if len(self.heap) != len(self.position):
            return False

        for index, (item_id, priority) in enumerate(self.heap):
            if self.position.get(item_id) != index:
                return False

            left = 2 * index + 1
            right = 2 * index + 2

            if left < len(self.heap):
                if self.heap[left][1] < priority:
                    return False

            if right < len(self.heap):
                if self.heap[right][1] < priority:
                    return False

        return True
```

`validate()` checks both groups of invariants: the reverse position of every ID and min-heap order across every parent–child edge. The method does not mutate the structure.

## 14. Tracing a Sequence of Operations

Start from an empty heap and execute:

```python
pq = IndexedMinHeap()
pq.push("A", 8)
pq.push("B", 3)
pq.push("C", 5)
pq.push("D", 7)

assert pq.validate()
print(pq.peek())  # ("B", 3)

pq.decrease_key("A", 2)
assert pq.validate()

print(pq.peek())  # ("A", 2)

removed = pq.remove("C")
assert removed == ("C", 5)
assert pq.validate()

print(pq.pop())   # ("A", 2)
assert pq.validate()
```

After four insertions, the heap may look like:

```text
index 0: [B, 3]
index 1: [D, 7]
index 2: [C, 5]
index 3: [A, 8]

position = {B: 0, D: 1, C: 2, A: 3}
```

When decreasing `A`'s priority from 8 to 2, it climbs past `D` and `B`:

```text
index 0: [A, 2]
index 1: [B, 3]
index 2: [C, 5]
index 3: [D, 7]

position = {A: 0, B: 1, C: 2, D: 3}
```

Each swap updates two entries in `position`. When removing `C`, the last element `D` fills `C`'s slot; the map is updated so `position[D]` points to its new slot.

## 15. Building a Heap from a Collection of Elements

Given `n` entries, pushing each entry via `push` totals `O(n log n)` time. Yet an indexed heap can be constructed faster:

1. Place all entries into the array and record initial positions in `position`.
2. Start from the last internal node `floor(n/2)-1`.
3. Sift-down each node in reverse order up to the root.

This is bottom-up heapify. Total heapify time is `O(n)`, not `O(n log n)`, because most nodes sit near leaves and sift only a short distance. Each swap inside sift-down still updates the map, so the final reverse map stays synchronized.

### 15.1. Why Is Bottom-Up O(n)?

Roughly `n/2` nodes are leaves or near leaves, `n/4` nodes can drop at most one level, `n/8` nodes can drop two levels, and so on. Total work is bounded by a series of the form:

\[
\frac{n}{2}\cdot0+\frac{n}{4}\cdot1+\frac{n}{8}\cdot2+\dots=O(n).
\]

Thus, when an entire batch of elements is available, building the array and heapifying is usually more efficient than pushing one element at a time.

## 16. Time and Space Complexity

Let `n` be the number of elements currently in the indexed heap.

| Operation | Plain Heap Without Map | Indexed Heap |
| --- | ---: | ---: |
| Peek min (`peek`) | `O(1)` | `O(1)` |
| Extract min (`pop`) | `O(log n)` | `O(log n)` |
| Insert (`push`) | `O(log n)` | `O(log n)` |
| Lookup by ID | `O(n)` | `O(1)` expected |
| Change priority by ID | Search `O(n)` + sift `O(log n)` | `O(log n)` |
| Remove by ID | Search `O(n)` + sift `O(log n)` | `O(log n)` |
| Build heap from batch | `O(n)` heapify | `O(n)` heapify and build map |

Dictionaries typically offer expected `O(1)` lookup, not a strict worst-case guarantee in every scenario. After finding the index, sifting traverses at most the heap height `O(log n)`.

### 16.1. Memory

An indexed heap stores:

- Heap array: `O(n)`.
- `position` dictionary: `O(n)`.
- Each entry holds an ID and priority.

Total space is `O(n)`, with a larger constant factor than a plain heap because each element requires a hash map entry. Dictionaries also incur bucket, hash, and allocation overhead.

### 16.2. Map Update Cost

Each swap performs a constant number of dictionary writes: two IDs are updated. A sift takes at most `O(log n)` swaps, so map overhead does not alter the asymptotic complexity class of the operation.

If a `position` array is used instead of a dictionary, lookups can be faster and tighter when IDs are integers in a small contiguous range. If IDs are sparse or arbitrary, a dictionary is more flexible.

## 17. Application: Dijkstra with Decrease-Key

Dijkstra's algorithm finds shortest paths from a source vertex in graphs with non-negative edge weights. It needs to prioritize processing the vertex with the smallest tentative distance.

If using a plain heap without an index map, whenever a better path is discovered to a vertex already in the priority queue, we have a few options:

- Scan the heap to locate the vertex and update it, taking `O(n)`.
- Push a new entry and skip the old entry on pop, creating *stale entries*.

An indexed min-heap supports `decrease_key(vertex, new_distance)` directly:

```python
def dijkstra(graph, source):
    import math

    distance = {source: 0}
    queue = IndexedMinHeap([(source, 0)])
    settled = set()

    while len(queue) > 0:
        vertex, current_distance = queue.pop()

        if vertex in settled:
            continue
        settled.add(vertex)

        for neighbor, weight in graph[vertex]:
            if weight < 0:
                raise ValueError("Dijkstra requires non-negative weights")
            if neighbor in settled:
                continue

            candidate = current_distance + weight
            old_distance = distance.get(neighbor, math.inf)

            if candidate < old_distance:
                distance[neighbor] = candidate

                if neighbor in queue:
                    queue.decrease_key(neighbor, candidate)
                else:
                    queue.push(neighbor, candidate)

    return distance
```

Each unsettled vertex has at most one active entry in the queue. When a better distance is found, `position` locates the vertex to lower its priority without scanning the heap.

The illustration assumes the graph is represented as an adjacency list and all edge weights are non-negative. To reconstruct paths, also store `predecessor[neighbor] = vertex` when updating distances.

### 17.1. Comparison with Lazy Deletion

A common way to implement Dijkstra pushes a new entry whenever a better distance is found. On pop, if the popped priority no longer equals the current distance, the stale entry is skipped.

| Approach | Advantages | Trade-offs |
| --- | --- | --- |
| Plain heap + lazy deletion | Simple code, no position map needed | Can accumulate many stale entries, larger heap |
| Indexed heap + decrease-key | One active entry per ID, direct updates | Must maintain accurate map after every swap |

Not every priority queue library provides decrease-key. When an indexed heap is unavailable, lazy deletion is a practical and valid choice.

## 18. Design Choices and Limitations

### 18.1. IDs Must Be Stable

`position` uses IDs as keys. If an ID mutates after insertion, the dictionary does not automatically know to re-key it. Therefore:

- Use immutable IDs for the entire duration an element resides in the heap.
- Do not use priority as the ID.
- If a record has a mutable business key, use a separate stable handle.

### 18.2. IDs Must Be Hashable

Python dictionaries require hashable keys with stable hash and equality. Integers, strings, and tuples of hashable elements usually fit. Mutable lists or dicts cannot serve as keys directly.

If an ID is unhashable, you can:

- Generate a separate integer ID.
- Use object identity with clear lifecycle management.
- Use another mapping structure suited to the identifier type.

### 18.3. Priorities Must Have Consistent Ordering

Sift-up and sift-down rely on priority comparisons. If priorities are incomparable or the comparator changes between calls, the heap can lose its invariant.

With floating-point numbers, watch out for `NaN`: `<` and `>` involving `NaN` do not establish normal ordering. Reject or normalize such values before putting them into the heap.

### 18.4. Duplicate Priorities and Stable Order

A heap does not automatically guarantee FIFO order among elements with the same priority. If stability is needed, use a composite priority:

\[
(priority,\ sequence\_number).
\]

`sequence_number` increases monotonically with insertion time. On equal priorities, the element inserted earlier takes precedence. The ID remains the key of `position`; the priority tuple is used only for comparison.

### 18.5. Do Not Allow Direct External Array Edits

If callers directly mutate `heap[i]` or move entries without calling `_swap`, the position map breaks. In real API design, keep `heap` and `position` internal and expose mutations only through controlled methods.

## 19. Common Mistakes

### Mistake 1 — Updating Only the Array on Swap

The array may still obey heap order while the map points to wrong positions. Subsequent ID-based operations risk mutating the wrong entry.

### Mistake 2 — Using Priority as the Map Key

Priorities can collide and change. The map must key on a unique element ID.

### Mistake 3 — Forgetting to Update Position After Replacing the Root

After `pop`, the last entry moves to the root. Set `position[last.item_id] = 0` before sifting down.

### Mistake 4 — Deleting ID from Map Too Late or Never

After `pop` or `remove`, the removed ID must vanish from the map. If left behind, the map can point to an out-of-bounds index or a different element.

### Mistake 5 — Not Updating the Replacement Entry's Position on Remove

When moving the last element into a deleted slot, record the last element's new position before sifting.

### Mistake 6 — Always Sifting Down After Remove

The replacement entry can be smaller than its parent. In that case, sift-up is required. Pick direction by comparing against the parent; if not smaller than the parent, sift-down.

### Mistake 7 — Always Sifting Up After Priority Update

In a min-heap, increasing priority can make an entry larger than its children, requiring sift-down. Only decreasing priority requires sift-up.

### Mistake 8 — Allowing Duplicate IDs

Two entries with the same ID cannot both be represented accurately by a single dictionary entry. Reject duplicate IDs or generate distinct handles per entry.

### Mistake 9 — Failing to Distinguish Element Identity from Priority

An element is the object being managed; priority is the attribute determining order. Updating priority must not alter element identity.

### Mistake 10 — Assuming Dictionaries Are Strictly O(1) Always

Hash map lookups are expected `O(1)`. Under worst-case collisions or expensive hashing, times can be higher.

### Mistake 11 — Mutating the Heap Externally

Any direct edits to the array can break both heap order and the reverse map. Use the structure's API.

### Mistake 12 — Ignoring Empty or Single-Element Heap Cases

`peek` and `pop` must define empty behavior. `pop` and `remove` must handle the case where the deleted element is also the last entry.

## 20. Checking Invariants and Testing

A useful validator should check:

1. `len(heap) == len(position)`.
2. For every index `i`, `position[heap[i].item_id] == i`.
3. No duplicate IDs in the heap.
4. No child has smaller priority than its parent in a min-heap.
5. No map entry points outside the array.

We can test using a sequence of operations:

```python
pq = IndexedMinHeap()

pq.push("A", 8)
pq.push("B", 3)
pq.push("C", 5)
assert pq.validate()

pq.decrease_key("A", 1)
assert pq.validate()

pq.increase_key("B", 9)
assert pq.validate()

pq.remove("C")
assert pq.validate()

assert pq.pop() == ("A", 1)
assert pq.validate()
assert len(pq) == 1
```

### 20.1. Reference-Model Testing

For small datasets, results can be cross-checked against a simpler model:

- Store elements in a standard dictionary `item_id → priority`.
- On each `peek` or `pop`, find the minimum priority by scanning the dictionary.
- Compare outputs against the indexed heap.
- Call `validate()` after every operation.

The reference model is slower yet transparent and great for catching map-update bugs.

### 20.2. Edge Cases to Test

- Inserting into an empty heap.
- Popping the sole element.
- Removing the last element.
- Removing the root.
- Removing a middle element requiring sift-up.
- Removing a middle element requiring sift-down.
- Decreasing a leaf's priority all the way to the root.
- Increasing the root's priority deep downward.
- Inserting two different IDs with the same priority.
- Attempting to insert an existing ID and confirming rejection.
- Attempting to update or remove a nonexistent ID.

## 21. Self-Check Exercises

**Exercise 1 — Reverse map.** The heap array holds `[("A", 2), ("B", 5), ("C", 4)]`. Write the correct `position` table.

**Exercise 2 — Swap.** Swap entries at indices 1 and 2. Which array slots and which two `position` entries must change?

**Exercise 3 — Duplicate priorities.** Two elements `task-1` and `task-2` share priority 4. Why can `position[4]` not represent both properly?

**Exercise 4 — Decrease-key.** An element at index 6 decreases priority from 20 to 1. Which nodes must it compare against during sift-up?

**Exercise 5 — Increase-key.** A root element increases priority from 2 to 15. How does it compare with its left and right children during sift-down?

**Exercise 6 — Remove.** Delete the element at index 3 in an 8-element heap. Where does the last entry move? After replacing, when do we sift-up vs. sift-down?

**Exercise 7 — Pop.** A heap has exactly one element. Why must pop code avoid assigning the last entry back to `heap[0]` after popping?

**Exercise 8 — Complexity.** Compare the time to delete an ID in a plain heap versus an indexed heap.

**Exercise 9 — Build heap.** Why is bottom-up heapify `O(n)` even though a single sift-down can take `O(log n)`?

**Exercise 10 — Dijkstra.** When finding a better path to a vertex already in the queue, which operation does an indexed heap use? Why is no array scan needed?

**Exercise 11 — IDs.** A system wants to store two records with identical content. Can the content itself serve as the ID? Propose an identification scheme.

**Exercise 12 — Validator.** Name two cases where heap order is valid yet the indexed heap is broken because of the reverse map.

### Selected Answer Hints

- **Exercise 1:** `{"A": 0, "B": 1, "C": 2}`.
- **Exercise 2:** swap the two array entries; update `position` for the ID at index 1 and the ID at index 2 to their new slots.
- **Exercise 3:** one dictionary key holds only one value; the two elements would overwrite each other's slot.
- **Exercise 4:** compare sequentially with its parent at index `floor((i-1)/2)`, continuing up the parent path until no longer smaller than parent or reaching the root.
- **Exercise 5:** at each step pick the child with smaller priority; swap if the current entry's priority exceeds the smallest child.
- **Exercise 6:** the entry at the last index (7) moves to index 3; if smaller than its parent, sift-up; otherwise sift-down.
- **Exercise 7:** after popping, the array is empty; index 0 no longer exists to assign into.
- **Exercise 8:** a plain heap needs `O(n)` to find the ID then `O(log n)` to repair; an indexed heap looks up the ID in expected `O(1)` then repairs in `O(log n)`.
- **Exercise 9:** most nodes are near the leaves so sifts are very short; total steps across levels sum linearly.
- **Exercise 10:** `decrease_key(vertex, candidate)`; the position map directly supplies the vertex's index.
- **Exercise 11:** use a distinct unique ID such as a UUID or record sequence number; identical content does not mean the same element.
- **Exercise 12:** swapping in the array while forgetting to update `position`; or placing the last entry into a deleted slot without recording its new index.

## 22. Key Takeaways

An indexed heap combines a **heap array** with a **reverse mapping `position[item_id] = index`**. The array preserves the priority invariant; the map locates elements by ID in expected `O(1)`. Every swap, root replacement, or deletion replacement must update the map in sync. Consequently, `peek` is `O(1)`, while `push`, `pop`, `remove`, and `update_priority` are `O(log n)`; extra space is `O(n)` for the dictionary. IDs must be unique, stable, and hashable; priorities may collide yet must compare consistently. This structure is especially helpful when decrease-key or cancellation by ID is needed, as in Dijkstra's algorithm and task queues.
